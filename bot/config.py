import os

from dotenv import load_dotenv

load_dotenv()

# ---------- Environment ----------
API_ID = int(os.getenv("API_ID", "0") or 0)
API_HASH = os.getenv("API_HASH", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
MONGO_URI = os.getenv("MONGO_URI", "")
DB_NAME = os.getenv("DB_NAME", "downloader_bot")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or 0)
UPI_ID = os.getenv("UPI_ID", "")
PAYEE_NAME = os.getenv("PAYEE_NAME", "Downloader Bot")
COOKIES_PATH = os.getenv("COOKIES_PATH", "")
PORT = int(os.getenv("PORT", "10000") or 10000)  # Render PORT khud set karta hai
DOWNLOAD_DIR = os.getenv("DOWNLOAD_DIR", "/tmp/downloads")
LOG_CHANNEL = int(os.getenv("LOG_CHANNEL", "0") or 0)          # private log channel ka ID (optional)
SUPPORT_CONTACT = os.getenv("SUPPORT_CONTACT", "")              # jaise @yourusername (terms me dikhega)
PROMO_TEXT = os.getenv("PROMO_TEXT", "")                        # Free users ke caption ki last line


def _ids(raw: str):
    return [int(x) for x in raw.replace(" ", "").split(",") if x.lstrip("-").isdigit()]


SUDO_IDS = _ids(os.getenv("SUDO_IDS", ""))                      # extra admins (comma separated)

BOT_VERSION = "2026-12-14-r10"
# YouTube player clients ko zabardasti set karna ho to (comma separated), jaise: tv,web_safari
YT_PLAYER_CLIENTS = [c.strip() for c in os.getenv("YT_PLAYER_CLIENTS", "").split(",") if c.strip()]

# ---------- Limits ----------
MB = 1024 * 1024
GB = 1024 * MB

FREE = {
    "name": "Free",
    "max_size": 250 * MB,
    "size_label": "250 MB",
    "max_height": 720,
    "yt_per_day": 2,
    "other_per_day": 5,
    "priority": 1,
}
PREMIUM = {
    "name": "Premium",
    "max_size": 2000 * MB,   # Telegram ki upload limit ~2 GB
    "size_label": "2 GB",
    "max_height": None,      # no cap
    "yt_per_day": None,      # unlimited
    "other_per_day": None,   # unlimited
    "priority": 0,           # queue me pehle
}

# ---------- Premium plans (days: price) -- yahin se rates badal sakte ho ----------
PLANS = {
    7:  {"upi": 29,  "stars": 75},
    30: {"upi": 79,  "stars": 200},
    90: {"upi": 199, "stars": 500},
}

# ---------- Force subscribe ----------
FSUB_MAX_CHANNELS = 4
FSUB_CACHE_SECONDS = 300

# ---------- Queue / server ----------
MAX_CONCURRENT_DOWNLOADS = int(os.getenv("MAX_CONCURRENT_DOWNLOADS", "2") or 2)
QUEUE_MAX = int(os.getenv("QUEUE_MAX", "15") or 15)
HEAVY_SIZE = 500 * MB      # isse badi file ek time pe sirf 1
PENDING_TTL = 900          # quality-select request 15 min tak valid

# ---------- Background jobs ----------
REMINDER_CHECK_SECONDS = 300

# ---------- Extra features ----------
BATCH_MAX = 10                  # premium: ek saath max links
HISTORY_MAX = 10
REF_PER_REWARD = 3              # itne referrals par reward
REF_REWARD_DAYS = 2             # reward = itne din premium
AWAITING_EXPIRE_HOURS = 24      # screenshot na bhejne wali UPI request expire
PENDING_REMIND_AFTER_HOURS = 1  # approve na hui payment ka admin reminder
PENDING_REMIND_COOLDOWN = 3 * 3600
DAILY_REPORT_HOUR = 9           # IST
BACKUP_CHAT = int(os.getenv("BACKUP_CHAT", "0") or 0)  # sirf aapka private channel; khali = owner ko
BACKUP_HOUR = int(os.getenv("BACKUP_HOUR", "3") or 3)  # IST, roz auto backup
SPAM_MAX = 5                    # itni requests ...
SPAM_WINDOW = 10                # ... itne seconds me
SPAM_BLOCK = 60                 # to itne seconds block
COOKIE_WARN_DAYS = 25
AUTH_FAIL_THRESHOLD = 3         # lagatar itne login/bot-check error par admin alert
