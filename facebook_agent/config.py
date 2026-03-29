import os
from dotenv import load_dotenv

load_dotenv()

# Facebook Graph API
FB_PAGE_ACCESS_TOKEN = os.getenv("FB_PAGE_ACCESS_TOKEN")
FB_PAGE_ID = os.getenv("FB_PAGE_ID")
FB_API_VERSION = os.getenv("FB_API_VERSION", "v21.0")
FB_BASE_URL = f"https://graph.facebook.com/{FB_API_VERSION}"

# Anthropic
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Scheduling
SCHEDULE_DB_PATH = os.getenv("SCHEDULE_DB_PATH", "scheduled_posts.db")
