"""MediaFire aur Dropbox ke public file links (free, bina login)."""
import base64
import html
import os
import re
from urllib.parse import parse_qsl, unquote, urlencode, urlparse, urlunparse
from urllib.request import Request, urlopen

from bot.services import snapchat
from bot.services.sites import SiteError, check_public

_BUTTON = re.compile(r"<a\b[^>]*id=[\"']downloadButton[\"'][^>]*>", re.I)


def host_of(url: str):
    if snapchat._host_in(url, ("mediafire.com",)):
        return "MediaFire"
    if snapchat._host_in(url, ("dropbox.com",)):
        return "Dropbox"
    return None


def dropbox_direct(url: str) -> str:
    p = urlparse(url)
    if p.path.startswith(("/scl/fo/", "/sh/")):
        raise SiteError("Dropbox folder link", "err_folder")
    if not p.path.startswith(("/s/", "/scl/fi/")):
        raise SiteError("Unsupported URL", "err_unsupported")
    query = [(k, v) for k, v in parse_qsl(p.query) if k not in ("dl", "raw")]
    return urlunparse(p._replace(scheme="https", query=urlencode(query + [("dl", "1")])))


def mediafire_link(page: str) -> str:
    tag = _BUTTON.search(page)
    if tag:
        attrs = {m[0].lower(): html.unescape(m[1] or m[2]) for m in snapchat._ATTR.findall(tag.group(0))}
        scrambled = attrs.get("data-scrambled-url")
        if scrambled:
            try:
                return base64.b64decode(scrambled).decode()
            except ValueError:
                pass
        if attrs.get("href", "").startswith("https://"):
            return attrs["href"]
    raise SiteError("MediaFire download button nahi mila (file hata di gayi, password ya captcha)")


def safe_name(name: str) -> str:
    name = os.path.basename(name.replace("\\", "/"))
    name = re.sub(r"[\x00-\x1f<>:\"|?*]", "_", name).strip(" .")
    root, ext = os.path.splitext(name)
    return (root[:80] + ext[:12]) or "file"


def _filename(resp) -> str:
    cd = resp.headers.get("Content-Disposition") or ""
    m = re.search(r"filename\*\s*=\s*UTF-8''([^;]+)", cd, re.I)
    if m:
        return safe_name(unquote(m.group(1)))
    m = re.search(r'filename\s*=\s*"?([^";]+)', cd, re.I)
    if m:
        return safe_name(m.group(1))
    return safe_name(unquote(urlparse(resp.geturl()).path.rsplit("/", 1)[-1]))


def _open(url):
    check_public(url)
    return urlopen(Request(url, headers={"User-Agent": snapchat.HEADERS["User-Agent"]}), timeout=30)


def open_file(url: str):
    """(response, filename, size). Response band karna caller ka kaam."""
    if host_of(url) == "MediaFire":
        if urlparse(url).path.startswith("/folder/"):
            raise SiteError("MediaFire folder link", "err_folder")
        resp = _open(url)
        if "text/html" in (resp.headers.get("Content-Type") or ""):
            with resp:
                page = resp.read(snapchat.PAGE_LIMIT).decode("utf-8", "ignore")
            resp = _open(mediafire_link(page))
    else:
        resp = _open(dropbox_direct(url))
    ctype = resp.headers.get("Content-Type") or ""
    attached = "attachment" in (resp.headers.get("Content-Disposition") or "").lower()
    if "text/html" in ctype and not attached:
        resp.close()
        raise SiteError("File page mili, file nahi (private/password ya link hata diya)", "err_private")
    return resp, _filename(resp), int(resp.headers.get("Content-Length") or 0)


def info(url: str) -> dict:
    resp, name, size = open_file(url)
    resp.close()
    return {"title": name, "size": size or None}


def download(url: str, workdir: str, max_size: int, hook):
    resp, name, size = open_file(url)
    with resp:
        path = os.path.join(workdir, name)
        done = 0
        # pehle hi pata ho ki badi hai to download shuru mat karo
        hook({"status": "downloading", "filename": name, "downloaded_bytes": size if size > max_size else 0,
              "total_bytes": size})
        with open(path, "wb") as out:
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                hook({"status": "downloading", "filename": name, "downloaded_bytes": done,
                      "total_bytes": size})
    if not done or (size and done < size):
        raise SiteError("File adhuri download hui")
    return path
