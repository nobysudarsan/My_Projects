"""SQLite-backed post scheduler + APScheduler runner."""
import sqlite3
import json
from datetime import datetime, timezone
from typing import Optional
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger

from . import config
from .facebook_api import publish_post


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.SCHEDULE_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scheduled_posts (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                message   TEXT NOT NULL,
                link      TEXT,
                run_at    TEXT NOT NULL,
                status    TEXT NOT NULL DEFAULT 'pending',
                result    TEXT,
                created   TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )


def schedule_post(message: str, run_at: datetime, link: Optional[str] = None) -> int:
    """Store a post to be published at run_at (UTC). Returns row id."""
    with _conn() as conn:
        cur = conn.execute(
            "INSERT INTO scheduled_posts (message, link, run_at) VALUES (?, ?, ?)",
            (message, link, run_at.isoformat()),
        )
        return cur.lastrowid


def list_pending() -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM scheduled_posts WHERE status = 'pending' ORDER BY run_at"
        ).fetchall()
    return [dict(r) for r in rows]


def cancel_post(post_id: int) -> bool:
    with _conn() as conn:
        cur = conn.execute(
            "UPDATE scheduled_posts SET status = 'cancelled' WHERE id = ? AND status = 'pending'",
            (post_id,),
        )
    return cur.rowcount > 0


def _mark(post_id: int, status: str, result: Optional[str] = None) -> None:
    with _conn() as conn:
        conn.execute(
            "UPDATE scheduled_posts SET status = ?, result = ? WHERE id = ?",
            (status, result, post_id),
        )


def _publish_job(post_id: int, message: str, link: Optional[str]) -> None:
    try:
        result = publish_post(message, link)
        _mark(post_id, "published", json.dumps(result))
        print(f"[scheduler] Post {post_id} published → {result}")
    except Exception as exc:
        _mark(post_id, "failed", str(exc))
        print(f"[scheduler] Post {post_id} failed: {exc}")


# Global scheduler instance
_scheduler: Optional[BackgroundScheduler] = None


def start_scheduler() -> BackgroundScheduler:
    """Start the background scheduler and load pending posts from the DB."""
    global _scheduler
    init_db()
    _scheduler = BackgroundScheduler(timezone="UTC")

    # Re-register any pending posts that survived a restart
    now = datetime.now(timezone.utc)
    for row in list_pending():
        run_at = datetime.fromisoformat(row["run_at"]).replace(tzinfo=timezone.utc)
        if run_at <= now:
            # Missed — publish immediately
            _publish_job(row["id"], row["message"], row["link"])
        else:
            _scheduler.add_job(
                _publish_job,
                trigger=DateTrigger(run_date=run_at),
                args=[row["id"], row["message"], row["link"]],
                id=f"post_{row['id']}",
            )

    _scheduler.start()
    return _scheduler


def add_to_scheduler(post_id: int, message: str, run_at: datetime, link: Optional[str] = None) -> None:
    """Register a post with the running scheduler."""
    if _scheduler is None:
        return
    _scheduler.add_job(
        _publish_job,
        trigger=DateTrigger(run_date=run_at),
        args=[post_id, message, link],
        id=f"post_{post_id}",
    )


def stop_scheduler() -> None:
    if _scheduler:
        _scheduler.shutdown(wait=False)
