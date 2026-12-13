import asyncio
import json
import os
import time

from pyrogram.types import InputMediaPhoto

from bot import config
from bot.i18n import t
from bot.services.downloader import AUDIO_EXTS, VIDEO_EXTS, JobCancelled, is_cancelled
from bot.utils.helpers import format_size, progress_bar
from bot.utils.tg import safe_edit

PHOTO_EXTS = {"jpg", "jpeg", "png", "webp"}


def make_upload_progress(client, ctx):
    """
    ctx: dict(status, job, markup, lang, prefix). Cancel dabne par upload rok deta hai.
    (Plain async function, kyunki pyrogram callable-object ko await nahi karta.)
    """
    state = {"last": 0.0}

    async def cb(current, total):
        if is_cancelled(ctx["job"]):
            stop = getattr(client, "stop_transmission", None)
            if stop:
                stop()
            return
        now = time.time()
        if now - state["last"] < 4 and current < total:
            return
        state["last"] = now
        pct = int(current * 100 / total) if total else 0
        text = (f"{ctx.get('prefix', '')}{t(ctx['lang'], 'up_title')}\n"
                f"{progress_bar(pct)} {pct}%\n📦 {format_size(current)} / {format_size(total)}")
        await safe_edit(ctx["status"], text, ctx.get("markup"))

    return cb


async def probe(path: str) -> dict:
    meta = {"duration": 0, "width": 0, "height": 0}
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", "-show_format", path,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        )
        out, _ = await asyncio.wait_for(proc.communicate(), 30)
        data = json.loads(out or b"{}")
        meta["duration"] = int(float((data.get("format") or {}).get("duration") or 0))
        for s in data.get("streams", []):
            if s.get("codec_type") == "video":
                meta["width"] = int(s.get("width") or 0)
                meta["height"] = int(s.get("height") or 0)
                break
    except Exception:
        pass
    return meta


async def make_thumb(path: str, workdir: str):
    out = os.path.join(workdir, "thumb.jpg")
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y", "-ss", "1", "-i", path, "-frames:v", "1", "-vf", "scale=320:-2", out,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
        )
        await asyncio.wait_for(proc.wait(), 30)
    except Exception:
        return None
    return out if os.path.exists(out) and os.path.getsize(out) > 0 else None


async def _send_video(client, chat_id, path, caption, meta, thumb, progress, markup=None):
    kw = {"supports_streaming": True, "progress": progress}
    if markup:
        kw["reply_markup"] = markup
    if caption:
        kw["caption"] = caption
    if meta["duration"]:
        kw["duration"] = meta["duration"]
    if meta["width"] and meta["height"]:
        kw["width"], kw["height"] = meta["width"], meta["height"]
    if thumb:
        for name in ("thumb", "thumbnail"):
            try:
                return await client.send_video(chat_id, path, **kw, **{name: thumb})
            except TypeError:
                continue
    return await client.send_video(chat_id, path, **kw)


async def send_media(client, chat_id, path, *, mode, caption, ctx, workdir, title=None, markup=None):
    """Ek video/audio file bhejta hai. Video fail ho to document ke roop me."""
    progress = make_upload_progress(client, ctx)
    ext = path.rsplit(".", 1)[-1].lower()
    meta = await probe(path)
    msg = None
    extra = {"reply_markup": markup} if markup else {}
    if mode == "a" or ext in AUDIO_EXTS:
        kw = {"progress": progress, **extra}
        if caption:
            kw["caption"] = caption
        if title:
            kw["title"] = title[:60]
        if meta["duration"]:
            kw["duration"] = meta["duration"]
        msg = await client.send_audio(chat_id, path, **kw)
    else:
        if ext in VIDEO_EXTS:
            thumb = await make_thumb(path, workdir)
            try:
                msg = await _send_video(client, chat_id, path, caption, meta, thumb, progress, markup)
            except Exception:
                if is_cancelled(ctx["job"]):
                    raise JobCancelled()
                msg = None
        if msg is None and not is_cancelled(ctx["job"]):
            kw = {"progress": progress, **extra}
            if caption:
                kw["caption"] = caption
            msg = await client.send_document(chat_id, path, **kw)
    if is_cancelled(ctx["job"]):
        raise JobCancelled()  # pyrogram stop_transmission par None lautata hai
    return msg


async def send_images(client, chat_id, files, caption, ctx, workdir):
    photos, others = [], []
    for p in files:
        ext = p.rsplit(".", 1)[-1].lower()
        if ext in PHOTO_EXTS and os.path.getsize(p) <= 10 * config.MB:
            photos.append(p)
        else:
            others.append(p)

    used_caption = False
    for i in range(0, len(photos), 10):
        if is_cancelled(ctx["job"]):
            raise JobCancelled()
        chunk = photos[i:i + 10]
        cap = None if used_caption else (caption or None)
        if len(chunk) == 1:
            try:
                await client.send_photo(chat_id, chunk[0], caption=cap)
            except Exception:
                await client.send_document(chat_id, chunk[0], caption=cap)
        else:
            media = [InputMediaPhoto(p, caption=cap if idx == 0 else None) for idx, p in enumerate(chunk)]
            try:
                await client.send_media_group(chat_id, media)
            except Exception:
                for idx, p in enumerate(chunk):
                    await client.send_document(chat_id, p, caption=cap if idx == 0 else None)
        used_caption = True

    for p in others:
        if is_cancelled(ctx["job"]):
            raise JobCancelled()
        cap = None if used_caption else (caption or None)
        ext = p.rsplit(".", 1)[-1].lower()
        if ext in VIDEO_EXTS:
            await send_media(client, chat_id, p, mode="v", caption=cap, ctx=ctx, workdir=workdir)
        else:
            await client.send_document(chat_id, p, caption=cap)
        used_caption = True


async def send_extra(client, chat_id, files, caption, mode):
    """Thumbnail (photo) ya subtitles (documents)."""
    first = True
    for p in files:
        cap = caption if first else None
        first = False
        if mode == "t":
            try:
                await client.send_photo(chat_id, p, caption=cap)
                continue
            except Exception:
                pass
        await client.send_document(chat_id, p, caption=cap)


def media_info(msg):
    """(ftype, file_id, size) -- cache ke liye."""
    for attr, ftype in (("video", "video"), ("audio", "audio"), ("document", "document"), ("animation", "document")):
        m = getattr(msg, attr, None)
        if m:
            return ftype, m.file_id, getattr(m, "file_size", 0) or 0
    return None
