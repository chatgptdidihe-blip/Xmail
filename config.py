import os
from dotenv import load_dotenv
load_dotenv()
from config import (
    TOKEN, ADMIN_IDS, ADMIN_PIN, ALLOWED_DOMAINS,
    IMAP_HOST, IMAP_USER, IMAP_PASS, MAX_PER_MINUTE, POLL_SEC   # <-- add POLL_SEC
)

# Telegram
TOKEN = os.getenv("BOT_TOKEN", "7461836713:AAHs9rEeySFRVaAFwZF2gHmXP6ZBkdpIF8g")
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "7798101905").split(",") if x.strip().isdigit()]
ADMIN_PIN = os.getenv("ADMIN_PIN", "740528")

# IMAP
IMAP_HOST = os.getenv("IMAP_HOST", "imap.hostinger.com")
IMAP_USER = os.getenv("IMAP_USER", "fakemail@india-fix.store")
IMAP_PASS = os.getenv("IMAP_PASS", "Naresh#123@1234")

# App
ALLOWED_DOMAINS = [d.strip().lower() for d in os.getenv("ALLOWED_DOMAINS", "india-fix.store").split(",") if d.strip()]
POLL_SEC = int(os.getenv("POLL_SEC", "5"))
MAX_PER_MINUTE = int(os.getenv("MAX_PER_MINUTE", "20"))
INBOX_TTL_HOURS = int(os.getenv("INBOX_TTL_HOURS", "48"))
