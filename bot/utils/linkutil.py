import logging
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import aiohttp

log = logging.getLogger(__name__)

TRACK_PARAMS = {
    "igshid", "igsh", "fbclid", "gclid", "si", "feature", "pp", "ref",
    "ref_src", "ref_url", "mibextid", "share_id",
}
SHORT_HOSTS = {
    "pin.it", "t.co", "vm.tiktok.com", "vt.tiktok.com", "bit.ly", "tinyurl.com",
    "fb.me", "instagr.am",
}
_TWITTER = ("twitter.com", "x.com")


def clean_url(url: str) -> str:
    """Tracking parameters aur fragment hata do (cache bhi behtar kaam karta hai)."""
    try:
        p = urlparse(url)
    except ValueError:
        return url
    host = (p.hostname or "").lower()
    is_tw = host in _TWITTER or host.endswith(".x.com") or host.endswith(".twitter.com")
    keep = []
    for k, v in parse_qsl(p.query, keep_blank_values=True):
        kl = k.lower()
        if kl.startswith("utm_") or kl in TRACK_PARAMS:
            continue
        if is_tw and kl in ("s", "t"):
            continue
        keep.append((k, v))
    return urlunparse(p._replace(query=urlencode(keep), fragment=""))


async def expand(url: str) -> str:
    """Short links (pin.it, t.co, vm.tiktok.com ...) ko asli URL me kholo."""
    host = (urlparse(url).hostname or "").lower()
    if host not in SHORT_HOSTS:
        return url
    try:
        timeout = aiohttp.ClientTimeout(total=8)
        async with aiohttp.ClientSession(timeout=timeout, headers={"User-Agent": "curl/8.4.0"}) as s:
            async with s.get(url, allow_redirects=True) as resp:
                return str(resp.url)
    except Exception as e:
        log.debug("expand failed for %s: %s", url, e)
        return url


async def normalize(url: str) -> str:
    return clean_url(await expand(clean_url(url)))
