"""
Network Device Scanner
Finds and identifies all devices on your local network.
Run with: python network_scan.py
"""

import subprocess
import socket
import concurrent.futures
import ipaddress
import platform
import re
import sys

# ── Get local IP ──────────────────────────────────────────────────────────────

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return None

# ── Ping ──────────────────────────────────────────────────────────────────────

def ping(ip):
    cmd = ['ping', '-n', '1', '-w', '500', str(ip)]
    try:
        r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return result.returncode == 0
    except Exception:
        return False

def ping_win(ip):
    try:
        r = subprocess.run(
            ['ping', '-n', '1', '-w', '600', str(ip)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return r.returncode == 0
    except Exception:
        return False

# ── ARP ───────────────────────────────────────────────────────────────────────

def get_arp_table():
    macs = {}
    try:
        out = subprocess.check_output(['arp', '-a'], text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            ip_m  = re.search(r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})', line)
            mac_m = re.search(r'([0-9a-fA-F]{2}[:\-][0-9a-fA-F]{2}[:\-][0-9a-fA-F]{2}'
                               r'[:\-][0-9a-fA-F]{2}[:\-][0-9a-fA-F]{2}[:\-][0-9a-fA-F]{2})', line)
            if ip_m and mac_m:
                macs[ip_m.group(1)] = mac_m.group(1).upper().replace('-', ':')
    except Exception:
        pass
    return macs

# ── Name resolution methods ───────────────────────────────────────────────────

def dns_name(ip):
    """Standard reverse DNS lookup."""
    try:
        name = socket.gethostbyaddr(ip)[0]
        if name and name != ip:
            return name
    except Exception:
        pass
    return ''

def netbios_name(ip):
    """Query NetBIOS name (Windows/Samba devices)."""
    try:
        out = subprocess.check_output(
            ['nbtstat', '-A', ip],
            text=True, stderr=subprocess.DEVNULL, timeout=3
        )
        for line in out.splitlines():
            # Look for lines like:   MYPC           <00>  UNIQUE
            m = re.match(r'\s+(\S+)\s+<00>\s+UNIQUE', line)
            if m:
                return m.group(1).strip()
    except Exception:
        pass
    return ''

def mdns_name(ip):
    """Try mDNS .local lookup via socket."""
    try:
        # Construct .local reverse lookup name
        parts = ip.split('.')
        rev = '.'.join(reversed(parts)) + '.in-addr.arpa'
        name = socket.gethostbyaddr(ip)[0]
        if '.local' in name:
            return name
    except Exception:
        pass
    return ''

def http_title(ip):
    """Try HTTP/HTTPS on port 80/443/8080 to grab device info."""
    import urllib.request
    for port in [80, 8080, 443]:
        scheme = 'https' if port == 443 else 'http'
        try:
            url = f'{scheme}://{ip}:{port}/'
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=1) as resp:
                html = resp.read(2000).decode('utf-8', errors='ignore')
                m = re.search(r'<title[^>]*>(.*?)</title>', html, re.IGNORECASE | re.DOTALL)
                if m:
                    title = m.group(1).strip()[:50]
                    if title:
                        return f'[Web: {title}]'
        except Exception:
            pass
    return ''

def probe_ports(ip):
    """Check open ports to guess device type."""
    common = {
        22:   'SSH',
        23:   'Telnet',
        80:   'HTTP',
        443:  'HTTPS',
        445:  'Windows/SMB',
        548:  'Apple/AFP',
        554:  'Camera/RTSP',
        631:  'Printer/IPP',
        1883: 'IoT/MQTT',
        3389: 'Remote Desktop',
        5000: 'Smart TV/Synology',
        5353: 'mDNS',
        7547: 'Router/TR-069',
        8080: 'HTTP-Alt',
        8443: 'HTTPS-Alt',
        9100: 'Printer',
    }
    open_ports = []
    for port, label in common.items():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.4)
            if s.connect_ex((ip, port)) == 0:
                open_ports.append(label)
            s.close()
        except Exception:
            pass
    return open_ports

def guess_device_type(open_ports, mac):
    """Infer device type from open ports."""
    ports_str = ' '.join(open_ports)
    if 'Camera/RTSP' in ports_str:
        return 'IP Camera'
    if 'Printer' in ports_str or 'Printer/IPP' in ports_str:
        return 'Printer'
    if 'Apple/AFP' in ports_str:
        return 'Apple Device'
    if 'Windows/SMB' in ports_str or 'Remote Desktop' in ports_str:
        return 'Windows PC'
    if 'SSH' in ports_str and 'IoT/MQTT' in ports_str:
        return 'IoT Device'
    if 'Smart TV/Synology' in ports_str:
        return 'Smart TV / NAS'
    if 'Router/TR-069' in ports_str:
        return 'Router'
    if 'SSH' in ports_str:
        return 'Linux/Raspberry Pi'
    if mac and mac.startswith('FF:FF'):
        return 'Broadcast'
    return ''

# ── Full device info ──────────────────────────────────────────────────────────

def identify(ip, local_ip, arp):
    mac = arp.get(ip, 'N/A')

    # Try all name methods
    name = (dns_name(ip) or netbios_name(ip) or mdns_name(ip) or '').strip()

    # Port scan
    open_ports = probe_ports(ip)
    device_type = guess_device_type(open_ports, mac)

    # HTTP title as fallback name
    web = ''
    if not name and ('' in open_ports or 'HTTP' in open_ports or 'HTTP-Alt' in open_ports):
        web = http_title(ip)

    label = name or web or device_type or 'Unknown'
    if ip == local_ip:
        label = socket.gethostname() + ' (YOU)'

    return {
        'ip': ip,
        'mac': mac,
        'name': label,
        'ports': open_ports,
    }

# ── Main ──────────────────────────────────────────────────────────────────────

def scan():
    local_ip = get_local_ip()
    if not local_ip:
        print('Could not determine local IP.'); return

    network = local_ip.rsplit('.', 1)[0] + '.0/24'
    all_hosts = list(ipaddress.IPv4Network(network, strict=False).hosts())

    print(f"\n{'='*65}")
    print(f"  Network Device Scanner")
    print(f"{'='*65}")
    print(f"  Your IP  : {local_ip}")
    print(f"  Scanning : {network}  ({len(all_hosts)} addresses)")
    print(f"{'='*65}")
    print("  Step 1/3 - Pinging all hosts...", flush=True)

    with concurrent.futures.ThreadPoolExecutor(max_workers=150) as pool:
        results = list(pool.map(ping_win, all_hosts))

    live_ips = [str(ip) for ip, alive in zip(all_hosts, results) if alive]

    # Add ARP-only devices
    arp = get_arp_table()
    prefix = local_ip.rsplit('.', 1)[0]
    for ip in arp:
        if ip.startswith(prefix) and ip not in live_ips and not ip.endswith('.255'):
            live_ips.append(ip)

    # Always include self
    if local_ip not in live_ips:
        live_ips.append(local_ip)

    live_ips = sorted(set(live_ips), key=lambda x: int(x.split('.')[-1]))
    # Remove broadcast
    live_ips = [ip for ip in live_ips if not ip.endswith('.255')]

    print(f"  Step 2/3 - Found {len(live_ips)} host(s), identifying devices...", flush=True)

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
        devices = list(pool.map(lambda ip: identify(ip, local_ip, arp), live_ips))

    print(f"  Step 3/3 - Done.\n")

    print(f"  {'#':<4} {'IP Address':<17} {'MAC Address':<20} {'Device Name / Type'}")
    print(f"  {'-'*3} {'-'*16} {'-'*19} {'-'*35}")

    for i, d in enumerate(devices, 1):
        ports_hint = ''
        if d['ports']:
            ports_hint = f"  [{', '.join(d['ports'][:3])}{'...' if len(d['ports'])>3 else ''}]"
        print(f"  {i:<4} {d['ip']:<17} {d['mac']:<20} {d['name']}{ports_hint}")

    print(f"\n{'='*65}\n")

if __name__ == '__main__':
    scan()
