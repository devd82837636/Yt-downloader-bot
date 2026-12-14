import asyncio
import logging
import os
import shutil
import uuid
from html import escape

from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot import config, state
from bot import database as db
from bot.i18n import t
from bot.services import choice, downloader, health, uploader
from bot.services.cleanup import temp_workdir
from bot.services.downloader import JobCancelled, SizeLimitExceeded, UserError, is_cancelled
from bot.utils import linkutil
from bot.utils.helpers import detect_platform
from bot.utils.notify import notify_admin
from bot.utils.tg import premium_markup, safe_edit

log = logging.getLogger(__name__)


# ------------------------------------------------------------------ helpers
def new_job_id() -> str:
    return uuid.uuid4().hex[:8]


def cancel_markup(job):
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(t(job["lang"], "btn_cancel"), callback_data=f"cx:{job['id']}")]]
    )


def result_markup(job):
    """Bheji gayi file ke neeche wale buttons."""
    row = []
    if job["mode"] != "f" and str(job.get("url", "")).startswith("http"):
        row.append(InlineKeyboardButton(t(job["lang"], "btn_source"), url=job["url"]))
    if state.bot_username:
        row.append(InlineKeyboardButton(
            t(job["lang"], "btn_share"), url=f"https://t.me/share/url?url=https://t.me/{state.bot_username}"))
    return InlineKeyboardMarkup([row]) if row else None


def _caption(job) -> str:
    """Title + (Free users ke liye promo line). Premium ke caption me promo nahi."""
    parts = []
    if job.get("caption_on", True) and job.get("title"):
        parts.append(f"{'📁' if job.get('mode') == 'f' else '🎬'} {escape(job['title'].strip())[:300]}")
    if not job["premium"]:
        footer = config.PROMO_TEXT or (f"🤖 @{state.bot_username}" if state.bot_username else "")
        if footer:
            parts.append(escape(footer) if not config.PROMO_TEXT else config.PROMO_TEXT)
    return "\n\n".join(parts)[:1000]


def _too_big(job):
    if job["premium"]:
        return t(job["lang"], "too_big_prem"), None
    return t(job["lang"], "too_big_free", size=job["lim"]["size_label"]), premium_markup(job["lang"])


def _check_disk(est):
    free = shutil.disk_usage(config.DOWNLOAD_DIR).free
    need = int(est * 2.2) if est else 300 * config.MB
    if free < need:
        raise UserError("err_disk")


async def _delete_quiet(msg):
    try:
        await msg.delete()
    except Exception:
        pass


def _raise_if_cancelled(job):
    if is_cancelled(job):
        raise JobCancelled()


# -------------------------------------------------------------------- queue
def position(job) -> int:
    mine = state.WAIT_ORDER.get(job["id"])
    if mine is None:
        return 0
    return sum(1 for k in state.WAIT_ORDER.values() if k < mine) + 1


def queued_text(job) -> str:
    prio = t(job["lang"], "prio_line") if job["premium"] else ""
    return t(job["lang"], "queued", pos=position(job), prio=prio)


def submit(job):
    """Job ko priority queue me daalo (Premium pehle)."""
    state.seq += 1
    prio = job["lim"]["priority"]
    job["stage"] = "queued"
    job["cancelled"] = False
    state.WAIT_ORDER[job["id"]] = (prio, state.seq)
    state.WAIT_JOBS[job["id"]] = job
    state.JOBS[job["user_id"]] = job
    state.JOBS_BY_ID[job["id"]] = job
    state.queue.put_nowait((prio, state.seq, job))


async def cancel_queued(job):
    """Queue me khade job ko turant cancel."""
    state.WAIT_ORDER.pop(job["id"], None)
    state.WAIT_JOBS.pop(job["id"], None)
    if state.JOBS.get(job["user_id"]) is job:
        state.JOBS.pop(job["user_id"], None)
        state.ACTIVE_USERS.discard(job["user_id"])
    state.JOBS_BY_ID.pop(job["id"], None)
    await safe_edit(job["status"], t(job["lang"], "cancelled"))


async def _refresh_positions():
    for job in list(state.WAIT_JOBS.values()):
        pos = position(job)
        if pos and pos != job.get("last_pos"):
            job["last_pos"] = pos
            await safe_edit(job["status"], queued_text(job), cancel_markup(job))


async def worker(client):
    """Queue se job uthakar chalata hai. Premium (priority 0) pehle."""
    while True:
        _, _, job = await state.queue.get()
        try:
            state.WAIT_ORDER.pop(job["id"], None)
            state.WAIT_JOBS.pop(job["id"], None)
            if job.get("cancelled"):
                continue
            job["stage"] = "running"
            state.RUNNING += 1
            state.spawn(_refresh_positions())
            try:
                await run_job(client, job)
            finally:
                state.RUNNING -= 1
        except Exception:
            log.exception("worker error")
        finally:
            state.queue.task_done()
            if state.JOBS.get(job["user_id"]) is job:
                state.JOBS.pop(job["user_id"], None)
                state.ACTIVE_USERS.discard(job["user_id"])
            state.JOBS_BY_ID.pop(job["id"], None)


# ------------------------------------------------------------------- cache
async def _try_cache(client, job) -> bool:
    """Same media pehle upload ho chuka ho to file_id se turant bhej do (disk/net use nahi)."""
    if job["mode"] not in ("v", "a"):
        return False
    key = f"{job['base']}|{job['mode']}|{job['q']}"
    doc = await db.get_cached(key)
    if not doc or (doc.get("size") or 0) > job["lim"]["max_size"]:
        return False
    cap = _caption(job) or None
    chat = job["chat_id"]
    buttons = result_markup(job)
    try:
        ft = doc["ftype"]
        if ft == "video":
            await client.send_video(chat, doc["file_id"], caption=cap, supports_streaming=True, reply_markup=buttons)
        elif ft == "audio":
            await client.send_audio(chat, doc["file_id"], caption=cap, reply_markup=buttons)
        else:
            await client.send_document(chat, doc["file_id"], caption=cap, reply_markup=buttons)
    except Exception:
        await db.delete_cached(key)
        return False
    return True


async def _after_success(job):
    await db.increment_usage(job["user_id"], job["is_yt"])
    await db.add_history(job["user_id"], job.get("title"), job["url"], job["platform"], job["mode"], job["q"])
    await db.bump_daily(job["platform"], job["mode"])
    health.record_ok(job["platform"])


# --------------------------------------------------------------- one item
async def _process_item(client, job):
    """Ek link ka poora kaam: cache -> download -> upload -> temp file delete."""
    uid, lang, lim = job["user_id"], job["lang"], job["lim"]
    status = job["status"]
    markup = cancel_markup(job["parent"] if job.get("parent") else job)
    prefix = job.get("prefix", "")
    ctx = {"status": status, "job": job, "markup": markup, "lang": lang, "prefix": prefix}

    async def edit(text):
        await safe_edit(status, prefix + text, markup)

    _raise_if_cancelled(job)
    if await _try_cache(client, job):
        await _after_success(job)
        return

    est = job.get("est_size") or 0
    heavy = est > config.HEAVY_SIZE
    if heavy:
        await state.heavy_lock.acquire()
    try:
        await edit(t(lang, "starting"))
        loop = asyncio.get_running_loop()
        mode = job["mode"]
        # --- sab kuch temp folder ke andar; with-block khatam = file delete ---
        with temp_workdir(uid) as workdir:
            _check_disk(est)
            if mode == "f":
                prog = downloader.Progress(loop, edit, lim["max_size"], job, lang)
                path = await downloader.download_file(job["url"], workdir, lim["max_size"], prog)
                _raise_if_cancelled(job)
                await edit(t(lang, "up_title"))
                await client.send_document(
                    job["chat_id"], path, caption=_caption(job) or None, reply_markup=result_markup(job),
                    progress=uploader.make_upload_progress(client, ctx))
                _raise_if_cancelled(job)
            elif mode == "i":
                files = await downloader.download_images(job["url"], workdir, lim["max_size"])
                _raise_if_cancelled(job)
                await edit(t(lang, "up_title"))
                await uploader.send_images(client, job["chat_id"], files, _caption(job) or None, ctx, workdir)
            elif mode in ("t", "s"):
                files = await downloader.download_extra(job["url"], workdir, mode)
                _raise_if_cancelled(job)
                await edit(t(lang, "up_title"))
                await uploader.send_extra(client, job["chat_id"], files, _caption(job) or None, mode)
            else:
                prog = downloader.Progress(loop, edit, lim["max_size"], job, lang)
                path = await downloader.download_media(
                    job["url"], workdir, mode, job["q"], job["vertical"], lim["max_size"], prog)
                _raise_if_cancelled(job)
                if os.path.getsize(path) > lim["max_size"]:
                    raise SizeLimitExceeded()
                await edit(t(lang, "up_title"))
                msg = await uploader.send_media(
                    client, job["chat_id"], path, mode=mode, caption=_caption(job) or None,
                    ctx=ctx, workdir=workdir, title=job.get("title"),
                    markup=result_markup(job))
                info = uploader.media_info(msg) if msg else None
                if info:
                    ftype, file_id, size = info
                    await db.set_cached(f"{job['base']}|{mode}|{job['q']}",
                                        {"ftype": ftype, "file_id": file_id, "size": size})
        # yahan tak file delete ho chuki hoti hai
    finally:
        if heavy:
            state.heavy_lock.release()
    await _after_success(job)


# -------------------------------------------------------------------- batch
async def _run_batch(client, job):
    lang = job["lang"]
    urls = job["urls"]
    n = len(urls)
    ok = fail = 0
    for i, raw in enumerate(urls, 1):
        _raise_if_cancelled(job)
        prefix = t(lang, "batch_item", i=i, n=n)
        await safe_edit(job["status"], prefix + t(lang, "analyzing"), cancel_markup(job))
        try:
            url = await linkutil.normalize(raw)
            platform = detect_platform(url)
            if platform in state.disabled and not state.is_admin(job["user_id"]):
                raise UserError("err_platform_off")
            data = await downloader.analyze(url, platform)
            pick = choice.auto_choice(job["user"], data, job["lim"], job["premium"], force=True)
            if not pick:
                raise UserError("err_generic")
            mode, q = pick
            item = dict(job)
            item.update({
                "parent": job, "prefix": prefix, "url": url, "platform": platform,
                "is_yt": platform == "youtube", "mode": mode, "q": q,
                "vertical": data.get("vertical", False), "base": data.get("base", ""),
                "title": data.get("title"), "est_size": None, "kind": "single",
            })
            await _process_item(client, item)
            ok += 1
        except JobCancelled:
            raise
        except Exception as e:
            log.warning("batch item failed (%s): %s", raw, e)
            fail += 1
    await safe_edit(job["status"], t(lang, "batch_done", ok=ok, fail=fail))


# ---------------------------------------------------------------------- run
async def run_job(client, job):
    lang, status = job["lang"], job["status"]
    try:
        if job["kind"] == "batch":
            await _run_batch(client, job)
        else:
            await _process_item(client, job)
            await _delete_quiet(status)
    except JobCancelled:
        await safe_edit(status, t(lang, "cancelled"))
    except SizeLimitExceeded:
        text, markup = _too_big(job)
        await safe_edit(status, text, markup)
    except UserError as e:
        await safe_edit(status, t(lang, str(e)))
    except Exception as e:
        if is_cancelled(job):
            await safe_edit(status, t(lang, "cancelled"))
            return
        log.exception("Job failed: %s", job.get("url"))
        low = str(e).lower()
        if "max-filesize" in low or "larger than" in low:
            text, markup = _too_big(job)
            await safe_edit(status, text, markup)
            return
        key, notify = downloader.friendly_error(e)
        await safe_edit(status, t(lang, key))
        if downloader.is_auth_error(e):
            await health.record_fail(client, job["platform"])
        if notify:
            await notify_admin(
                client,
                f"⚠️ <b>Download error</b>\nURL: {escape(job['url'])}\nError: {escape(str(e)[:400])}",
                key=f"dlerr:{key}:{job['platform']}",
            )
