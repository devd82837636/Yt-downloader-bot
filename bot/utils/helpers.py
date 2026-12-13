import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

IST = timezone(timedelta(hours=5, minutes=30))

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)

PLATFORM_HOSTS = {
    "youtube": ("youtube.com", "youtu.be", "youtube-nocookie.com"),
    "instagram": ("instagram.com", "instagr.am"),
    "facebook": ("facebook.com", "fb.watch", "fb.com"),
    "twitter": ("twitter.com", "x.com", "t.co"),
    "tiktok": ("tiktok.com",),
    "pinterest": ("pinterest.com", "pin.it"),
    "reddit": ("reddit.com", "redd.it"),
    "snapchat": ("snapchat.com",),
    "threads": ("threads.com", "threads.net"),
    "sharechat": ("sharechat.com",),
    "moj": ("mojapp.in",),
    "josh": ("myjosh.in",),
    "capcut": ("capcut.com", "capcut.net"),
    "mediafire": ("mediafire.com",),
    "dropbox": ("dropbox.com",),
}

PLATFORM_EMOJI = {
    "youtube": "▶️", "instagram": "📸", "facebook": "📘", "twitter": "🐦",
    "tiktok": "🎵", "pinterest": "📌", "reddit": "👽", "snapchat": "👻", "other": "🌐",
    "threads": "🧵", "sharechat": "🟠", "moj": "🎬", "josh": "🔥", "capcut": "✂️",
    "mediafire": "📁", "dropbox": "📦",
}


def utcnow() -> datetime:
    """Naive UTC datetime (MongoDB naive UTC datetimes deta hai)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def today_ist() -> str:
    """Daily limits IST midnight pe reset hongi."""
    return datetime.now(IST).strftime("%Y-%m-%d")


def extract_url(text):
    m = URL_RE.search(text or "")
    return m.group(0).rstrip(").,]") if m else None


def extract_urls(text):
    """Message me jitne links hain (duplicate hata ke, order same)."""
    seen, out = set(), []
    for m in URL_RE.findall(text or ""):
        u = m.rstrip(").,]")
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def detect_platform(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    for name, hosts in PLATFORM_HOSTS.items():
        for h in hosts:
            if host == h or host.endswith("." + h):
                return name
    if "pinterest." in host:
        return "pinterest"
    return "other"


def format_remaining(td: timedelta) -> str:
    seconds = max(int(td.total_seconds()), 0)
    days = seconds // 86400
    hours = (seconds % 86400) // 3600
    minutes = (seconds % 3600) // 60
    if days >= 1:
        return f"{days} din {hours} ghante"
    if hours >= 1:
        return f"{hours} ghante {minutes} minute"
    return f"{minutes} minute"


def format_size(num_bytes) -> str:
    if not num_bytes:
        return "?"
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") else f"{size:.1f} {unit}"
        size /= 1024


def format_speed(bps) -> str:
    return f"{format_size(bps)}/s"


def format_duration(seconds) -> str:
    seconds = int(seconds or 0)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def progress_bar(pct: int, width: int = 10) -> str:
    pct = max(0, min(100, pct))
    filled = pct * width // 100
    return "█" * filled + "░" * (width - filled)
