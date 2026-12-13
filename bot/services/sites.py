"""
Threads, ShareChat, Moj, Josh, CapCut: public page se video link nikalna (free, bina login).
Page ka structure badle to sirf yahi file theek karni hogi.
"""
import hashlib
import html
import ipaddress
import json
import re
import socket
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from bot.services import snapchat

SITES = {
    "Threads": ("threads.com", "threads.net"),
    "ShareChat": ("sharechat.com",),
    "Moj": ("mojapp.in",),
    "Josh": ("myjosh.in",),
    "CapCut": ("capcut.com", "capcut.net"),
}
_JSON_URL = re.compile(
    r'"(?:contentUrl|video_url|videoUrl|playUrl|playAddr|mp4Url|compressedVideoUrl)"\s*:\s*"(https:[^"]+)"')
_VERSIONS = re.compile(r'"video_versions"\s*:\s*\[\s*\{[^\]]*?"url"\s*:\s*"(https:[^"]+)"')


class SiteError(Exception):
    """key = user ko dikhane wala i18n message (optional)."""

    def __init__(self, message, key=None):
        super().__init__(message)
        self.key = key


def site_of(url: str):
    for name, domains in SITES.items():
        if snapchat._host_in(url, domains):
            return name
    return None


def check_public(url: str):
    """https ho aur public IP par jaye (server ke andar ke address block)."""
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname:
        raise SiteError("Unsafe media link")
    for info in socket.getaddrinfo(p.hostname, p.port or 443, proto=socket.IPPROTO_TCP):
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise SiteError("Unsafe media link")


def page_url(url: str) -> str:
    """Threads post ke liye official embed page (isme video seedha hota hai)."""
    if site_of(url) == "Threads":
        m = re.search(r"/(@[^/]+/post/[\w-]+|t/[\w-]+)", urlparse(url).path)
        if not m:
            raise SiteError("Unsupported URL: Threads post ka link bhejo", "err_unsupported")
        return f"https://www.threads.com/{m.group(1)}/embed"
    return url


def _unescape(raw: str) -> str:
    try:
        return html.unescape(json.loads(f'"{raw}"'))
    except ValueError:
        return ""


def _ok(u) -> bool:
    return (isinstance(u, str) and u.startswith("https://")
            and not urlparse(u).path.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".html", ".js")))


def find_video(page: str):
    """(media_url, title, thumbnail). Sabse bharosemand source pehle."""
    metas = snapchat._metas(page)
    title, thumb = metas.get("og:title"), metas.get("og:image")
    for block in snapchat._LD_JSON.findall(page):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        for node in snapchat._walk(data):
            if "Video" in str(node.get("@type")) and _ok(node.get("contentUrl")):
                return node["contentUrl"], node.get("name") or title, thumb
    candidates = [metas.get(k) for k in ("og:video:secure_url", "og:video", "og:video:url",
                                         "twitter:player:stream")]
    candidates += [html.unescape(u) for u in snapchat._VIDEO_TAG.findall(page)]
    candidates += [_unescape(u) for u in _VERSIONS.findall(page) + _JSON_URL.findall(page)]
    media = next((c for c in candidates if _ok(c)), None)
    return media, title, thumb


def parse_page(page: str, url: str) -> dict:
    name = site_of(url)
    media, title, thumb = find_video(page)
    if not media:
        raise SiteError(f"{name} page par public video nahi mila (photo post ya login wala ho sakta hai)")
    path = urlparse(url).path.rstrip("/")
    slug = re.sub(r"\W", "", path.rsplit("/", 1)[-1])[:30]
    return {
        "id": f"{slug}-{hashlib.sha1((path + '?' + urlparse(url).query).encode()).hexdigest()[:10]}",
        "title": str(title or f"{name} video")[:200],
        "ext": "mp4",
        "url": media,
        "protocol": "m3u8_native" if ".m3u8" in urlparse(media).path else "https",
        "thumbnail": thumb,
        "extractor": name.lower(),
        "extractor_key": name,
        "webpage_url": url,
        "http_headers": {"User-Agent": snapchat.HEADERS["User-Agent"], "Referer": url},
    }


def extract(url: str) -> dict:
    """Blocking call -- executor thread se chalao."""
    name = site_of(url)
    target = page_url(url)
    with urlopen(Request(target, headers=snapchat.HEADERS), timeout=20) as resp:
        final = resp.geturl()  # short/share links redirect hote hain
        if site_of(final) != name:
            raise SiteError(f"{name} link kisi aur site par redirect hua")
        page = resp.read(snapchat.PAGE_LIMIT).decode("utf-8", "ignore")
    info = parse_page(page, url if name == "Threads" else final)
    check_public(info["url"])
    return info
