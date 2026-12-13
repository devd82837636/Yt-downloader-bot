import asyncio
import importlib.metadata
from html import escape
import logging
import os
import re
import shutil
import time

import yt_dlp

from bot import config, state
from bot.i18n import t
from bot.services import files, sites, snapchat
from bot.utils.helpers import format_size, format_speed, progress_bar

log = logging.getLogger(__name__)

STD_QUALITIES = [240, 360, 480, 720, 1080, 1440, 2160]
VIDEO_EXTS = {"mp4", "mkv", "webm", "mov", "m4v"}
AUDIO_EXTS = {"mp3", "m4a", "opus", "ogg", "aac", "wav", "flac"}
IMAGE_EXTS = {"jpg", "jpeg", "png", "webp", "gif"}
MAX_IMAGES = 20

_ANSI = re.compile(r"\x1b\[[0-9;]*m")


class UserError(Exception):
    """Jis error ka i18n key (ya seedha text) user ko dikhana hai."""


class JobCancelled(Exception):
    """User ne Cancel dabaya."""


_CancelBase = getattr(yt_dlp.utils, "DownloadCancelled", Exception)


class SizeLimitExceeded(_CancelBase):
    """Download limit se badi ho gayi."""


class _CancelledByUser(_CancelBase):
    """yt-dlp hook se download rokne ke liye."""


# ------------------------------------------------------------------ yt-dlp
YT_FALLBACK_CLIENTS = ["tv", "web_safari", "mweb", "android_vr"]
YT_CHECK_CLIENTS = ["default", "tv", "web_safari", "mweb", "android_vr", "ios", "web_embedded"]


def _yt_clients(client=None):
    """client: None = bot ki yaad/config; 'default' = koi override nahi; warna us client ko."""
    if client == "default":
        return None
    if client:
        return [client]
    if state.yt_client:
        return [state.yt_client]
    return config.YT_PLAYER_CLIENTS or None


def _base_opts(client=None) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "playlist_items": "1",
        "retries": 3,
        "socket_timeout": 30,
        "geo_bypass": True,
    }
    if state.cookies_path:
        opts["cookiefile"] = state.cookies_path
    clients = _yt_clients(client)
    if clients:
        opts["extractor_args"] = {"youtube": {"player_client": clients}}
    return opts


def _custom(url: str):
    """Jin sites ka video link hum khud nikalte hain."""
    if snapchat.is_snapchat(url):
        return snapchat
    if sites.site_of(url):
        return sites
    return None


def _extract(url: str, client=None):
    if files.host_of(url):
        return {"title": files.info(url)["title"], "extractor_key": files.host_of(url), "formats": []}
    if _custom(url):
        return _custom(url).extract(url)
    with yt_dlp.YoutubeDL(_base_opts(client)) as ydl:
        return ydl.extract_info(url, download=False)


async def fetch_info(url: str, client=None):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _extract, url, client)


def _retryable(e: Exception) -> bool:
    """Kya dusra YouTube client try karne se fayda ho sakta hai (block/extract fail)."""
    s = _ANSI.sub("", str(e)).lower()
    return is_auth_error(e) or any(x in s for x in ("player response", "http error 403", "http error 429", "po token"))


async def _fetch_youtube(url: str):
    """
    YouTube: pehle yaad rakha hua client, phir default, phir fallback clients.
    Jo chal jaye use yaad rakhta hai (download bhi usi se hoga).
    """
    order = [state.yt_client] if state.yt_client else []
    order += ["default"] + [c for c in YT_FALLBACK_CLIENTS if c not in order]
    last = None
    for c in order:
        try:
            info = await asyncio.wait_for(fetch_info(url, c), 30)
            if c == "default":
                state.yt_client = None
            else:
                state.yt_client = c
            return info
        except asyncio.TimeoutError as e:
            last = e
        except Exception as e:
            last = e
            if not _retryable(e):
                raise
    raise last


# ----------------------------------------------------------- diagnostics
def _cookie_report() -> str:
    path = state.cookies_path
    if not path or not os.path.isfile(path):
        return "🍪 Cookies: <b>set nahi hain</b> (COOKIES_PATH khali ya file nahi mili)"
    names, n = set(), 0
    for line in open(path, encoding="utf-8", errors="ignore"):
        line = line.rstrip("\n")
        if line.startswith("#HttpOnly_"):
            line = line[len("#HttpOnly_"):]
        elif line.startswith("#") or not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) >= 7 and "youtube.com" in parts[0]:
            n += 1
            names.add(parts[5])
    login = bool(names & {"LOGIN_INFO", "__Secure-3PSID", "__Secure-1PSID", "SAPISID", "SID"})
    src = config.COOKIES_PATH
    age = (time.time() - os.path.getmtime(src)) / 86400 if src and os.path.isfile(src) else None
    return (f"🍪 Cookies: <b>{n}</b> youtube.com cookies • login cookies: <b>{'Haan' if login else 'NAHI (logged-in nahi lag rahi)'}</b>"
            + (f" • file {age:.0f} din purani" if age is not None else ""))


async def env_report() -> str:
    try:
        from yt_dlp.version import __version__ as ytv
    except Exception:
        ytv = "?"
    try:
        ejs = importlib.metadata.version("yt-dlp-ejs")
    except Exception:
        ejs = "NAHI mila"
    deno = shutil.which("deno")
    deno_v = "NAHI mila"
    if deno:
        try:
            proc = await asyncio.create_subprocess_exec(
                deno, "--version", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
            out, _ = await asyncio.wait_for(proc.communicate(), 10)
            deno_v = out.decode().splitlines()[0]
        except Exception:
            deno_v = "mila (version nahi padh paya)"
    return (f"🧪 <b>YouTube diagnose</b>\nyt-dlp: <code>{ytv}</code> • yt-dlp-ejs: <code>{ejs}</code>\n"
            f"Deno: <code>{deno_v}</code>\n{_cookie_report()}\n"
            f"Yaad rakha client: <code>{state.yt_client or config.YT_PLAYER_CLIENTS or 'default'}</code>")


def _short(e) -> str:
    s = _ANSI.sub("", str(e)).replace("\n", " ")
    return (s[:170] + "…") if len(s) > 170 else s


def _check_sync(url, client):
    with yt_dlp.YoutubeDL(_base_opts(client)) as ydl:
        info = ydl.extract_info(url, download=False)
    fmts = info.get("formats") or []
    heights = [f.get("height") for f in fmts if f.get("height")]
    return len(fmts), (max(heights) if heights else 0)


async def link_report(url: str) -> str:
    """Kisi bhi link par yt-dlp aur gallery-dl ka asli result (admin diagnose)."""
    from bot.utils import linkutil
    from bot.utils.helpers import detect_platform
    url = await linkutil.normalize(url)
    platform = detect_platform(url)
    lines = [f"🔗 <code>{escape(url)}</code>\nPlatform: <b>{platform}</b>\n"]
    try:
        info = await asyncio.wait_for(
            _fetch_youtube(url) if platform == "youtube" else fetch_info(url), 90)
        if info.get("_type") == "playlist":
            entries = [e for e in (info.get("entries") or []) if e]
            info = entries[0] if entries else info
        lines.append(f"✅ yt-dlp: <b>{escape(str(info.get('extractor_key') or '?'))}</b> • "
                     f"{len(info.get('formats') or [])} formats • {escape((info.get('title') or '')[:60])}")
    except Exception as e:
        lines.append(f"❌ yt-dlp: {escape(_short(e))}")
    try:
        code, out, err = await _run(_gd_base() + ["-g", "--range", "1-5", url], 60)
        n = len([ln for ln in out.splitlines() if ln.strip().startswith("http")])
        if n:
            lines.append(f"✅ gallery-dl: {n} direct link(s) mile")
        else:
            tail = escape(_short(err.strip().splitlines()[-1] if err.strip() else "kuch nahi mila"))
            lines.append(f"❌ gallery-dl (exit {code}): {tail}")
    except FileNotFoundError:
        lines.append("❌ gallery-dl install nahi hai")
    except UserError:
        lines.append("❌ gallery-dl: timeout")
    return "\n".join(lines)


async def check_clients(url: str, clients=None):
    """Har YouTube client ko alag try karo: [(client, ok, detail)]"""
    loop = asyncio.get_running_loop()
    out = []
    for c in clients or YT_CHECK_CLIENTS:
        try:
            n, h = await asyncio.wait_for(loop.run_in_executor(None, _check_sync, url, c), 45)
            out.append((c, n > 0, f"{n} formats, max {h}p" if n else "koi format nahi mila"))
        except asyncio.TimeoutError:
            out.append((c, False, "timeout (45s)"))
        except Exception as e:
            out.append((c, False, _short(e)))
    return out


def _q(f) -> int:
    w, h = f.get("width"), f.get("height")
    if w and h:
        return min(w, h)
    return h or w or 0


def _size(f, duration) -> int:
    s = f.get("filesize") or f.get("filesize_approx")
    if s:
        return int(s)
    tbr = f.get("tbr")
    if tbr and duration:
        return int(tbr * 125 * duration)
    return 0


def _estimate(vids, auds, q, duration):
    cands = [f for f in vids if _q(f) <= q + 8]
    if not cands:
        return None
    best = max(cands, key=lambda f: (_q(f), f.get("tbr") or 0))
    size = _size(best, duration)
    if best.get("acodec") == "none" and auds:
        a = max(auds, key=lambda f: f.get("abr") or f.get("tbr") or 0)
        size += _size(a, duration)
    return size or None


def summarize(info: dict) -> dict:
    duration = int(info.get("duration") or 0)
    fmts = [
        f for f in (info.get("formats") or [])
        if f.get("ext") != "mhtml" and f.get("protocol") != "mhtml"
    ]
    vids = [f for f in fmts if f.get("vcodec") != "none" and _q(f)]
    auds = [f for f in fmts if f.get("vcodec") == "none" and f.get("acodec") != "none"]
    unknown_video = [f for f in fmts if f.get("vcodec") != "none" and not _q(f)]

    audio_only = (not vids and not unknown_video and bool(auds)) or (
        not fmts and info.get("ext") in AUDIO_EXTS
    )

    options, vertical = [], False
    if vids:
        top = max(vids, key=_q)
        vertical = (top.get("height") or 0) > (top.get("width") or 10 ** 9)
        maxq = _q(top)
        # sirf wahi quality buttons jinke liye source me sach me format maujood hai
        quals, prev = [], 0
        for s in STD_QUALITIES:
            if any(prev + 8 < _q(f) <= s + 8 for f in vids):
                quals.append(s)
            prev = s
        if maxq > STD_QUALITIES[-1] + 8:
            quals.append(maxq)
        for qv in quals:
            options.append({"q": qv, "size": _estimate(vids, auds, qv, duration)})
    elif not audio_only:
        size = info.get("filesize") or info.get("filesize_approx") or 0
        options.append({"q": 0, "size": int(size) or None})

    return {
        "kind": "video",
        "title": info.get("title") or "Media",
        "duration": duration,
        "options": options,
        "audio_size": int(192000 / 8 * duration) if duration else None,
        "vertical": vertical,
        "audio_only": audio_only,
        "has_subs": bool(info.get("subtitles") or info.get("automatic_captions")),
        "has_thumb": bool(info.get("thumbnail") or info.get("thumbnails")),
        "base": f"{info.get('extractor_key') or 'x'}:{info.get('id') or info.get('webpage_url') or ''}",
    }


async def analyze(url: str, platform: str) -> dict:
    """Link check: video mila to 'video' dict, nahi to images (gallery-dl) try karta hai."""
    first_error = None
    if files.host_of(url):
        data = await asyncio.get_running_loop().run_in_executor(None, files.info, url)
        return {"kind": "file", "title": data["title"], "size": data["size"], "duration": 0, "base": f"file:{url}"}
    try:
        info = await (_fetch_youtube(url) if platform == "youtube" else fetch_info(url))
        if info.get("_type") == "playlist":
            if platform == "youtube":
                raise UserError("err_playlist")
            entries = [e for e in (info.get("entries") or []) if e]
            if not entries:
                raise UserError("err_empty")
            info = entries[0]
        if info.get("is_live"):
            raise UserError("err_live")
        return summarize(info)
    except UserError:
        raise
    except Exception as e:
        first_error = e

    if platform != "youtube":
        try:
            n = await gallery_count(url)
        except Exception:
            n = 0
        if n > 0:
            return {"kind": "images", "count": n, "title": "Images / Photos", "duration": 0,
                    "base": f"gd:{url}"}
    raise first_error


# --------------------------------------------------------------- download
def is_cancelled(job) -> bool:
    return bool(job.get("cancelled") or (job.get("parent") and job["parent"].get("cancelled")))


class Progress:
    """yt-dlp ka progress hook (thread me chalta hai)."""

    def __init__(self, loop, edit_cb, max_size, job, lang):
        self.loop = loop
        self.edit_cb = edit_cb
        self.max_size = max_size
        self.job = job
        self.lang = lang
        self.files = {}
        self.last = 0.0

    def __call__(self, d):
        if is_cancelled(self.job):
            raise _CancelledByUser()
        status = d.get("status")
        name = d.get("filename") or ""
        if status == "downloading":
            done_file = d.get("downloaded_bytes") or 0
            self.files[name] = done_file
            if self.max_size and sum(self.files.values()) > self.max_size:
                raise SizeLimitExceeded()
            now = time.time()
            if now - self.last < 4:
                return
            self.last = now
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            pct = int(done_file * 100 / total) if total else 0
            text = (
                f"{t(self.lang, 'dl_title')}\n"
                f"{progress_bar(pct)} {pct}%\n"
                f"📦 {format_size(done_file)} / {format_size(total)}"
            )
            if d.get("speed"):
                text += f"\n⚡ {format_speed(d['speed'])}"
            asyncio.run_coroutine_threadsafe(self.edit_cb(text), self.loop)
        elif status == "finished":
            self.files[name] = d.get("total_bytes") or d.get("downloaded_bytes") or self.files.get(name, 0)


def _selector(q: int, vertical: bool) -> str:
    if not q:
        return "bv*+ba/b"
    dim = "width" if vertical else "height"
    return (
        f"bv*[{dim}<={q}][ext=mp4]+ba[ext=m4a]/bv*[{dim}<={q}]+ba/"
        f"b[{dim}<={q}][ext=mp4]/b[{dim}<={q}]"
    )


def _download_sync(url, workdir, mode, q, vertical, max_size, hook):
    opts = _base_opts()
    opts.update({
        "outtmpl": os.path.join(workdir, "%(id).60s.%(ext)s"),
        "progress_hooks": [hook],
        "concurrent_fragment_downloads": 2,
        "merge_output_format": "mp4",
    })
    if mode == "a":
        opts["format"] = "ba/b"
        opts["postprocessors"] = [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
        ]
    else:
        opts["format"] = _selector(q, vertical)
    with yt_dlp.YoutubeDL(opts) as ydl:
        if _custom(url):
            return ydl.process_ie_result(_custom(url).extract(url), download=True)
        return ydl.extract_info(url, download=True)


def _find_output(workdir: str, mode: str):
    exts = AUDIO_EXTS if mode == "a" else VIDEO_EXTS
    files = [
        os.path.join(workdir, f) for f in os.listdir(workdir)
        if f.rsplit(".", 1)[-1].lower() in exts
    ]
    return max(files, key=os.path.getsize) if files else None


async def download_media(url, workdir, mode, q, vertical, max_size, progress):
    loop = asyncio.get_running_loop()
    try:
        await loop.run_in_executor(
            None, _download_sync, url, workdir, mode, q, vertical, max_size, progress
        )
    except _CancelledByUser:
        raise JobCancelled()
    except yt_dlp.utils.DownloadError as e:
        inner = getattr(e, "exc_info", None)
        if inner and len(inner) > 1:
            if isinstance(inner[1], SizeLimitExceeded):
                raise SizeLimitExceeded()
            if isinstance(inner[1], _CancelledByUser):
                raise JobCancelled()
        raise
    path = _find_output(workdir, mode)
    if not path:
        raise UserError("err_nofile")
    return path


async def download_file(url, workdir, max_size, progress):
    """MediaFire / Dropbox: file jaisi hai waisi."""
    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(None, files.download, url, workdir, max_size, progress)
    except _CancelledByUser:
        raise JobCancelled()


# ------------------------------------------------- thumbnail / subtitles
def _extra_sync(url, workdir, mode):
    opts = _base_opts()
    opts.update({
        "skip_download": True,
        "outtmpl": os.path.join(workdir, "%(id).60s.%(ext)s"),
    })
    if mode == "t":
        opts.update({"writethumbnail": True, "convert_thumbnails": "jpg"})
    else:
        opts.update({
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["en.*", "hi.*"],
            "subtitlesformat": "srt/vtt/best",
            "postprocessors": [{"key": "FFmpegSubtitlesConvertor", "format": "srt"}],
        })
    with yt_dlp.YoutubeDL(opts) as ydl:
        if _custom(url):
            ydl.process_ie_result(_custom(url).extract(url), download=True)
        else:
            ydl.extract_info(url, download=True)


async def download_extra(url: str, workdir: str, mode: str):
    """mode 't' = thumbnail (jpg), 's' = subtitles (srt). Files ki list."""
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, _extra_sync, url, workdir, mode)
    exts = IMAGE_EXTS if mode == "t" else {"srt", "vtt"}
    files = sorted(
        os.path.join(workdir, f) for f in os.listdir(workdir)
        if f.rsplit(".", 1)[-1].lower() in exts
    )[:6]
    if not files:
        raise UserError("err_nothumb" if mode == "t" else "err_nosubs")
    return files


# ------------------------------------------------------------- gallery-dl
def _gd_base():
    cmd = ["gallery-dl"]
    if state.cookies_path:
        cmd += ["--cookies", state.cookies_path]
    return cmd


async def _run(cmd, timeout):
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise UserError("err_timeout")
    return proc.returncode, out.decode("utf-8", "ignore"), err.decode("utf-8", "ignore")


async def gallery_count(url: str) -> int:
    try:
        _, out, _ = await _run(_gd_base() + ["-g", "--range", f"1-{MAX_IMAGES}", url], 60)
    except FileNotFoundError:
        return 0
    return len([ln for ln in out.splitlines() if ln.strip().startswith("http")])


async def download_images(url: str, workdir: str, max_size: int):
    await _run(_gd_base() + ["-D", workdir, "--range", f"1-{MAX_IMAGES}", url], 240)
    allowed = IMAGE_EXTS | VIDEO_EXTS
    files = sorted(
        os.path.join(workdir, f) for f in os.listdir(workdir)
        if f.rsplit(".", 1)[-1].lower() in allowed and os.path.getsize(os.path.join(workdir, f)) > 0
    )
    if not files:
        raise UserError("err_noimg")
    if sum(os.path.getsize(f) for f in files) > max_size:
        raise SizeLimitExceeded()
    return files


# ------------------------------------------------------------ error text
def is_auth_error(e: Exception) -> bool:
    s = _ANSI.sub("", str(e)).lower()
    return any(x in s for x in ("not a bot", "sign in to confirm", "login required", "cookies",
                                "rate-limit", "empty media", "player response"))


def friendly_error(e: Exception):
    """(i18n key, admin ko batana hai ya nahi)"""
    if isinstance(e, UserError):
        return str(e), False
    if isinstance(e, sites.SiteError) and e.key:
        return e.key, False
    s = _ANSI.sub("", str(e)).lower()
    if "not a bot" in s or "sign in to confirm" in s or "player response" in s:
        return "err_youtube", True
    if "private" in s:
        return "err_private", False
    if "unsupported url" in s:
        return "err_unsupported", False
    if "login" in s or "cookies" in s or "rate-limit" in s or "empty media" in s:
        return "err_login", True
    if "unavailable" in s or "removed" in s or "deleted" in s or "does not exist" in s or "404" in s:
        return "err_unavailable", False
    if "geo" in s or "country" in s:
        return "err_geo", False
    return "err_generic", True
