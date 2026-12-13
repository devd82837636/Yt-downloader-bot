"""
Snapchat public video (Spotlight) nikalna -- free, bina login.
yt-dlp ka Snapchat extractor abhi toota hua hai (issue #18052), isliye page se
video link khud padhte hain. Download phir bhi yt-dlp hi karta hai.
"""
import hashlib
import html
import json
import re
from urllib.parse import urlparse
from urllib.request import Request, urlopen

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/140.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
PAGE_LIMIT = 5 * 1024 * 1024

_LD_JSON = re.compile(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", re.S | re.I)
_META = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_VIDEO_TAG = re.compile(r"""<(?:video|source)\b[^>]*?\ssrc\s*=\s*["']([^"']+)["']""", re.I)


class SnapchatError(Exception):
    pass


def _host_in(url: str, domains) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in domains)


def is_snapchat(url: str) -> bool:
    return _host_in(url, ("snapchat.com",))


def _is_media(url) -> bool:
    """Sirf Snapchat ke apne CDN ka https link (kisi aur server par request nahi)."""
    return (isinstance(url, str) and url.startswith("https://")
            and _host_in(url, ("sc-cdn.net", "snapchat.com")))


def _walk(node):
    if isinstance(node, dict):
        yield node
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            yield from _walk(child)


def _metas(page: str) -> dict:
    out = {}
    for tag in _META.findall(page):
        attrs = {m[0].lower(): html.unescape(m[1] or m[2]) for m in _ATTR.findall(tag)}
        key = attrs.get("property") or attrs.get("name")
        if key and attrs.get("content"):
            out.setdefault(key.lower(), attrs["content"])
    return out


def parse_page(page: str, url: str) -> dict:
    """HTML se yt-dlp jaisa info dict. Video na mile to SnapchatError."""
    media = title = thumb = None
    duration = 0

    for block in _LD_JSON.findall(page):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        for node in _walk(data):
            if not media and _is_media(node.get("contentUrl")) and "Video" in str(node.get("@type")):
                media = node["contentUrl"]
                title = node.get("name") or node.get("description")
                t = node.get("thumbnailUrl")
                thumb = t[0] if isinstance(t, list) and t else t
                m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?",
                                 str(node.get("duration") or ""))
                if m:
                    h, mi, s = (float(x or 0) for x in m.groups())
                    duration = int(h * 3600 + mi * 60 + s)

    metas = _metas(page)
    if not media:
        candidates = [metas.get(k) for k in ("og:video:secure_url", "og:video", "og:video:url",
                                             "twitter:player:stream")]
        candidates += [html.unescape(u) for u in _VIDEO_TAG.findall(page)]
        media = next((c for c in candidates if _is_media(c)), None)
    if not media:
        raise SnapchatError("Snapchat page par public video nahi mila")

    path = urlparse(url).path.rstrip("/")
    vid = re.sub(r"\W", "", path.rsplit("/", 1)[-1])
    # poora path hash: alag links ka cache aapas me mix na ho
    vid = f"{vid[:30]}-{hashlib.sha1(path.encode()).hexdigest()[:10]}"
    return {
        "id": vid,
        "title": str(title or metas.get("og:title") or "Snapchat video")[:200],
        # CDN link me sahi extension nahi hoti, isliye mp4 khud set karte hain
        "ext": "mp4",
        "url": media,
        "duration": duration,
        "thumbnail": thumb or metas.get("og:image"),
        "extractor": "snapchat",
        "extractor_key": "Snapchat",
        "webpage_url": url,
        "http_headers": {"User-Agent": HEADERS["User-Agent"]},
    }


def extract(url: str) -> dict:
    """Blocking call -- executor thread se chalao."""
    with urlopen(Request(url, headers=HEADERS), timeout=20) as resp:
        final = resp.geturl()  # share links (/t/...) redirect hote hain
        if not is_snapchat(final):
            raise SnapchatError("Snapchat link kisi aur site par redirect hua")
        page = resp.read(PAGE_LIMIT).decode("utf-8", "ignore")
    return parse_page(page, final)
