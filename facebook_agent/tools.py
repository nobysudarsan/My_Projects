"""
Claude tool definitions and their executor functions.
Each tool_def is a dict passed to the Claude API.
Each executor takes tool.input and returns a string result.
"""
import json
from datetime import datetime, timezone
from typing import Optional

from . import facebook_api as fb
from . import scheduler as sched


# ── Tool definitions ──────────────────────────────────────────────────────────

TOOL_DEFS = [
    {
        "name": "publish_post",
        "description": "Publish a post to the Facebook page immediately.",
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "The post text."},
                "link": {"type": "string", "description": "Optional URL to attach."},
            },
            "required": ["message"],
        },
    },
    {
        "name": "publish_photo_post",
        "description": "Publish a photo post to the Facebook page. Provide either a public image URL or a local file path.",
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "The caption for the photo post."},
                "image_url": {"type": "string", "description": "A public URL of the image to post."},
                "image_path": {"type": "string", "description": "Absolute local file path to an image to upload."},
            },
            "required": ["message"],
        },
    },
    {
        "name": "schedule_post",
        "description": (
            "Schedule a Facebook post for a future date/time. "
            "Provide run_at as an ISO 8601 UTC datetime string, e.g. '2025-04-01T10:00:00Z'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "The post text."},
                "run_at": {
                    "type": "string",
                    "description": "ISO 8601 UTC datetime when to publish, e.g. '2025-04-01T14:00:00Z'.",
                },
                "link": {"type": "string", "description": "Optional URL to attach."},
            },
            "required": ["message", "run_at"],
        },
    },
    {
        "name": "list_scheduled_posts",
        "description": "List all pending (not yet published) scheduled posts.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "cancel_scheduled_post",
        "description": "Cancel a pending scheduled post by its ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "post_id": {"type": "integer", "description": "The scheduled post ID."}
            },
            "required": ["post_id"],
        },
    },
    {
        "name": "get_page_posts",
        "description": "Fetch the most recent posts on the Facebook page.",
        "input_schema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "How many posts to fetch (default 10).",
                }
            },
            "required": [],
        },
    },
    {
        "name": "get_post_comments",
        "description": "Fetch recent comments on a specific Facebook post.",
        "input_schema": {
            "type": "object",
            "properties": {
                "post_id": {"type": "string", "description": "The post ID."},
                "limit": {"type": "integer", "description": "Max comments to fetch (default 25)."},
            },
            "required": ["post_id"],
        },
    },
    {
        "name": "reply_to_comment",
        "description": "Reply to a specific comment on a Facebook post.",
        "input_schema": {
            "type": "object",
            "properties": {
                "comment_id": {"type": "string", "description": "The comment ID."},
                "message": {"type": "string", "description": "The reply text."},
            },
            "required": ["comment_id", "message"],
        },
    },
    {
        "name": "get_inbox_conversations",
        "description": "Fetch recent Facebook Page inbox conversations (DMs).",
        "input_schema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Max conversations (default 10)."}
            },
            "required": [],
        },
    },
    {
        "name": "get_conversation_messages",
        "description": "Fetch messages in a specific inbox conversation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "conversation_id": {"type": "string"},
                "limit": {"type": "integer", "description": "Max messages (default 10)."},
            },
            "required": ["conversation_id"],
        },
    },
    {
        "name": "reply_to_message",
        "description": "Send a reply message to an inbox conversation participant.",
        "input_schema": {
            "type": "object",
            "properties": {
                "recipient_id": {
                    "type": "string",
                    "description": "The PSID (Page-Scoped User ID) of the recipient.",
                },
                "message": {"type": "string", "description": "The reply text."},
            },
            "required": ["recipient_id", "message"],
        },
    },
    {
        "name": "get_page_analytics",
        "description": "Get page-level analytics (impressions, fans, engagement, etc.).",
        "input_schema": {
            "type": "object",
            "properties": {
                "period": {
                    "type": "string",
                    "enum": ["day", "week", "days_28"],
                    "description": "Time period for the metrics (default: week).",
                }
            },
            "required": [],
        },
    },
    {
        "name": "get_post_analytics",
        "description": "Get engagement analytics (impressions, clicks, reactions) for a specific post.",
        "input_schema": {
            "type": "object",
            "properties": {
                "post_id": {"type": "string", "description": "The post ID."}
            },
            "required": ["post_id"],
        },
    },
]


# ── Executors ─────────────────────────────────────────────────────────────────

def execute_tool(name: str, inp: dict) -> str:
    try:
        result = _dispatch(name, inp)
        return json.dumps(result, default=str)
    except Exception as exc:
        return json.dumps({"error": str(exc)})


def _dispatch(name: str, inp: dict):
    if name == "publish_post":
        return fb.publish_post(inp["message"], inp.get("link"))

    if name == "publish_photo_post":
        return fb.publish_photo_post(inp["message"], inp.get("image_url"), inp.get("image_path"))

    if name == "schedule_post":
        run_at = datetime.fromisoformat(inp["run_at"].replace("Z", "+00:00"))
        post_id = sched.schedule_post(inp["message"], run_at, inp.get("link"))
        sched.add_to_scheduler(post_id, inp["message"], run_at, inp.get("link"))
        return {"scheduled_post_id": post_id, "run_at": run_at.isoformat()}

    if name == "list_scheduled_posts":
        return sched.list_pending()

    if name == "cancel_scheduled_post":
        ok = sched.cancel_post(inp["post_id"])
        return {"cancelled": ok}

    if name == "get_page_posts":
        return fb.get_page_posts(inp.get("limit", 10))

    if name == "get_post_comments":
        return fb.get_post_comments(inp["post_id"], inp.get("limit", 25))

    if name == "reply_to_comment":
        return fb.reply_to_comment(inp["comment_id"], inp["message"])

    if name == "get_inbox_conversations":
        return fb.get_conversations(inp.get("limit", 10))

    if name == "get_conversation_messages":
        return fb.get_messages_in_conversation(inp["conversation_id"], inp.get("limit", 10))

    if name == "reply_to_message":
        return fb.reply_to_message(inp["recipient_id"], inp["message"])

    if name == "get_page_analytics":
        return fb.get_page_insights(inp.get("period", "week"))

    if name == "get_post_analytics":
        return fb.get_post_insights(inp["post_id"])

    raise ValueError(f"Unknown tool: {name}")
