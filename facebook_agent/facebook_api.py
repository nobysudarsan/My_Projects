"""Facebook Graph API client."""
import requests
from typing import Optional
from . import config


def _get(endpoint: str, params: dict = None) -> dict:
    params = params or {}
    params["access_token"] = config.FB_PAGE_ACCESS_TOKEN
    resp = requests.get(f"{config.FB_BASE_URL}/{endpoint}", params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def _post(endpoint: str, data: dict = None, params: dict = None) -> dict:
    params = params or {}
    params["access_token"] = config.FB_PAGE_ACCESS_TOKEN
    data = data or {}
    resp = requests.post(
        f"{config.FB_BASE_URL}/{endpoint}", params=params, json=data, timeout=30
    )
    resp.raise_for_status()
    return resp.json()


def _post_multipart(endpoint: str, data: dict = None, files: dict = None, params: dict = None) -> dict:
    params = params or {}
    params["access_token"] = config.FB_PAGE_ACCESS_TOKEN
    resp = requests.post(
        f"{config.FB_BASE_URL}/{endpoint}", params=params, data=data or {}, files=files, timeout=60
    )
    resp.raise_for_status()
    return resp.json()


# ── Publishing ────────────────────────────────────────────────────────────────

def publish_post(message: str, link: Optional[str] = None) -> dict:
    """Publish an immediate post to the Facebook page."""
    data = {"message": message}
    if link:
        data["link"] = link
    return _post(f"{config.FB_PAGE_ID}/feed", data=data)


def publish_photo_post(message: str, image_url: Optional[str] = None, image_path: Optional[str] = None) -> dict:
    """Publish a photo post. Provide either an image_url or a local image_path."""
    if image_url:
        return _post(f"{config.FB_PAGE_ID}/photos", data={"message": message, "url": image_url})
    elif image_path:
        with open(image_path, "rb") as f:
            return _post_multipart(
                f"{config.FB_PAGE_ID}/photos",
                data={"message": message},
                files={"source": (image_path, f, "image/jpeg")},
            )
    else:
        raise ValueError("Either image_url or image_path must be provided.")


def publish_scheduled_post(message: str, scheduled_unix_ts: int, link: Optional[str] = None) -> dict:
    """Schedule a post to go live at a future Unix timestamp."""
    data = {
        "message": message,
        "published": False,
        "scheduled_publish_time": scheduled_unix_ts,
    }
    if link:
        data["link"] = link
    return _post(f"{config.FB_PAGE_ID}/feed", data=data)


# ── Comments / Replies ───────────────────────────────────────────────────────

def get_post_comments(post_id: str, limit: int = 25) -> dict:
    """Fetch recent comments on a specific post."""
    return _get(
        f"{post_id}/comments",
        params={"fields": "id,message,from,created_time", "limit": limit},
    )


def reply_to_comment(comment_id: str, message: str) -> dict:
    """Reply to a comment."""
    return _post(f"{comment_id}/comments", data={"message": message})


def get_page_posts(limit: int = 10) -> dict:
    """Fetch recent page posts."""
    return _get(
        f"{config.FB_PAGE_ID}/posts",
        params={"fields": "id,message,created_time,full_picture", "limit": limit},
    )


# ── Inbox / Messages ─────────────────────────────────────────────────────────

def get_conversations(limit: int = 10) -> dict:
    """Fetch recent inbox conversations."""
    return _get(
        f"{config.FB_PAGE_ID}/conversations",
        params={"fields": "id,snippet,updated_time,participants", "limit": limit},
    )


def get_messages_in_conversation(conversation_id: str, limit: int = 10) -> dict:
    """Fetch messages in a specific conversation."""
    return _get(
        f"{conversation_id}/messages",
        params={"fields": "id,message,from,created_time", "limit": limit},
    )


def reply_to_message(recipient_id: str, message: str) -> dict:
    """Send a message to a conversation participant."""
    return _post(
        f"{config.FB_PAGE_ID}/messages",
        data={
            "recipient": {"id": recipient_id},
            "message": {"text": message},
            "messaging_type": "RESPONSE",
        },
    )


# ── Analytics ────────────────────────────────────────────────────────────────

PAGE_METRICS = [
    "page_impressions",
    "page_engaged_users",
    "page_fans",
    "page_fan_adds",
    "page_views_total",
    "page_post_engagements",
]

POST_METRICS = [
    "post_impressions",
    "post_engaged_users",
    "post_reactions_by_type_total",
    "post_clicks",
]


def get_page_insights(period: str = "week") -> dict:
    """Get page-level analytics. period: day | week | days_28"""
    return _get(
        f"{config.FB_PAGE_ID}/insights",
        params={
            "metric": ",".join(PAGE_METRICS),
            "period": period,
        },
    )


def get_post_insights(post_id: str) -> dict:
    """Get engagement analytics for a specific post."""
    return _get(
        f"{post_id}/insights",
        params={"metric": ",".join(POST_METRICS)},
    )
