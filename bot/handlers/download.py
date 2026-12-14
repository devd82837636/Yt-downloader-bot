import logging
import time
import uuid
from html import escape

from pyrogram import filters
from pyrogram.types import InlineKeyboardButton as B
from pyrogram.types import InlineKeyboardMarkup as M

from bot import config, state
from bot import database as db
from bot.client import app
from bot.i18n import t
from bot.services import choice, downloader, fsub, health, jobs
from bot.services.limits import check_quota, get_limits, is_prem
from bot.utils import linkutil, ratelimit
from bot.utils.access import blocked_text, ensure_user
from bot.utils.helpers import (PLATFORM_EMOJI, detect_platform, extract_url, extract_urls,
                               format_duration, format_size)
from bot.utils.notify import notify_admin
from bot.utils.tg import premium_markup, safe_edit

log = logging.getLogger(__name__)


def _prune_pending():
    now = time.time()
    for tok in [k for k, p in state.PENDING.items() if now - p["time"] > config.PENDING_TTL]:
        state.PENDING.pop(tok, None)


def _platform_off(uid, platform):
    """Admin ne band kiya ho (admins khud test kar sakte hain)."""
    return platform in state.disabled and not state.is_admin(uid)


def build_choice(user, data, token, platform):
    lang = user.get("lang", "hi")
    lim = get_limits(user)
    prem = is_prem(user)
    emoji = PLATFORM_EMOJI.get(platform, "🌐")
    title = escape((data.get("title") or "Media")[:150])
    q_cap = f"{lim['max_height']}p" if lim["max_height"] else t(lang, "best")

    lines = [f"{emoji} <b>{title}</b>"]
    if data.get("duration"):
        lines.append(f"⏱ {format_duration(data['duration'])}")
    lines.append(t(lang, "choice_plan", name=lim["name"], q=q_cap, size=lim["size_label"]))

    rows = []
    if data["kind"] == "images":
        lines.append(t(lang, "images_found", n=data["count"]))
        rows.append([B(t(lang, "btn_images", n=data["count"]), callback_data=f"dl:{token}:i:0")])
    elif data["kind"] == "file":
        size = data.get("size")
        lock = choice.lock_code(0, size, lim, prem)
        label = t(lang, "btn_file") + (f" • {format_size(size)}" if size else "")
        rows.append([B(("🔒 " if lock else "") + label,
                       callback_data=f"lk:{lock}" if lock else f"dl:{token}:f:0")])
    else:
        lines.append(t(lang, "choice_ask"))
        row = []
        for opt in data["options"]:
            q, size = opt["q"], opt["size"]
            label = f"{q}p" if q else "Video"
            if size:
                label += f" • {format_size(size)}"
            lock = choice.lock_code(q, size, lim, prem)
            if lock:
                btn = B("🔒 " + label, callback_data=f"lk:{lock}")
            else:
                btn = B("🎬 " + label, callback_data=f"dl:{token}:v:{q}")
            row.append(btn)
            if len(row) == 2:
                rows.append(row)
                row = []
        if row:
            rows.append(row)
        asize = data.get("audio_size")
        alabel = t(lang, "btn_audio") + (f" • ~{format_size(asize)}" if asize else "")
        alock = choice.lock_code(0, asize, lim, prem)
        rows.append([B(("🔒 " if alock else "") + alabel,
                       callback_data=f"lk:{alock}" if alock else f"dl:{token}:a:0")])
        extra = []
        if data.get("has_thumb"):
            extra.append(B(("" if prem else "🔒 ") + t(lang, "btn_thumb"),
                           callback_data=f"dl:{token}:t:0" if prem else "lk:p"))
        if data.get("has_subs"):
            extra.append(B(("" if prem else "🔒 ") + t(lang, "btn_subs"),
                           callback_data=f"dl:{token}:s:0" if prem else "lk:p"))
        if extra:
            rows.append(extra)
    rows.append([B(t(lang, "btn_close"), callback_data=f"cl:{token}")])
    return "\n".join(lines), M(rows)


async def launch(client, user, p, mode, q, status):
    """
    Download job queue me daalo. Galti ho to (i18n_key, kwargs) wapas, warna None.
    Callback aur auto-settings dono yahi use karte hain.
    """
    uid = user["_id"]
    lang = user.get("lang", "hi")
    lim = get_limits(user)
    prem = is_prem(user)
    data = p["data"]

    if _platform_off(uid, p["platform"]):
        return "err_platform_off", {}
    if uid in state.ACTIVE_USERS:
        return "active_job", {}
    ok, qkey, cap = check_quota(user, p["is_yt"])
    if not ok:
        return "quota_alert", {}
    if mode in ("t", "s") and not prem:
        return "lock_p", {}

    if mode == "a":
        est, q = data.get("audio_size"), 0
    elif mode == "v":
        est = next((o["size"] for o in data.get("options", []) if o["q"] == q), None)
    elif mode == "f":
        est, q = data.get("size"), 0
    else:
        est, q = None, 0
    lock = choice.lock_code(q if mode == "v" else 0, est if mode in ("v", "a", "f") else None, lim, prem)
    if lock:
        return f"lock_{lock}", {"size": config.FREE["size_label"]}
    if state.queue.qsize() >= config.QUEUE_MAX:
        return "busy", {}

    job = {
        "id": jobs.new_job_id(), "kind": "single", "user_id": uid, "chat_id": p["chat_id"],
        "url": p["url"], "platform": p["platform"], "is_yt": p["is_yt"], "mode": mode, "q": q,
        "vertical": data.get("vertical", False), "base": data.get("base", ""),
        "title": data.get("title"), "est_size": est, "lim": lim, "premium": prem, "lang": lang,
        "caption_on": user.get("caption_on", True), "status": status,
    }
    state.ACTIVE_USERS.add(uid)
    jobs.submit(job)
    busy = state.RUNNING >= config.MAX_CONCURRENT_DOWNLOADS
    text = jobs.queued_text(job) if busy else t(lang, "request_received")
    await safe_edit(status, text, jobs.cancel_markup(job))
    return None, {}


async def process_url(client, chat_id, user, url):
    """Link aane par: fsub -> normalize -> quota -> analyze -> (auto) download ya quality buttons."""
    uid = user["_id"]
    lang = user.get("lang", "hi")
    if uid in state.ACTIVE_USERS:
        return await client.send_message(chat_id, t(lang, "active_job"))

    if not is_prem(user):
        missing = await fsub.missing_channels(client, uid)
        if missing:
            state.FSUB_PENDING[uid] = url
            return await client.send_message(
                chat_id, t(lang, "gate_text"), reply_markup=fsub.gate_markup(missing, lang))

    status = await client.send_message(chat_id, t(lang, "analyzing"))
    url = await linkutil.normalize(url)
    platform = detect_platform(url)
    is_yt = platform == "youtube"
    if _platform_off(uid, platform):
        return await safe_edit(status, t(lang, "err_platform_off"))
    ok, qkey, cap = check_quota(user, is_yt)
    if not ok:
        return await safe_edit(status, t(lang, qkey, cap=cap), premium_markup(lang))

    try:
        data = await downloader.analyze(url, platform)
    except Exception as e:
        key, notify = downloader.friendly_error(e)
        await safe_edit(status, t(lang, key))
        if downloader.is_auth_error(e):
            await health.record_fail(client, platform)
        if notify:
            await notify_admin(
                client,
                f"⚠️ <b>Analyze error</b>\nURL: {escape(url)}\nError: {escape(str(e)[:400])}",
                key=f"an:{key}:{platform}",
            )
        return

    _prune_pending()
    p = {"user_id": uid, "chat_id": chat_id, "url": url, "platform": platform,
         "is_yt": is_yt, "data": data, "time": time.time()}

    # settings me default set hai to menu skip
    pick = choice.auto_choice(user, data, get_limits(user), is_prem(user))
    if pick:
        err, kw = await launch(client, user, p, pick[0], pick[1], status)
        if err is None:
            return
        # auto choice fail (lock/limit) to menu dikha do

    token = uuid.uuid4().hex[:10]
    state.PENDING[token] = p
    text, markup = build_choice(user, data, token, platform)
    await safe_edit(status, text, markup)


async def process_batch(client, chat_id, user, urls):
    """Premium: kai links ek saath (settings ya best allowed quality se)."""
    uid = user["_id"]
    lang = user.get("lang", "hi")
    if uid in state.ACTIVE_USERS:
        return await client.send_message(chat_id, t(lang, "active_job"))
    if state.queue.qsize() >= config.QUEUE_MAX:
        return await client.send_message(chat_id, t(lang, "busy"))
    if len(urls) > config.BATCH_MAX:
        await client.send_message(chat_id, t(lang, "batch_limit", n=config.BATCH_MAX))
        urls = urls[:config.BATCH_MAX]
    status = await client.send_message(chat_id, t(lang, "batch_start", n=len(urls)))
    job = {
        "id": jobs.new_job_id(), "kind": "batch", "user_id": uid, "chat_id": chat_id,
        "urls": urls, "url": urls[0], "platform": "batch", "is_yt": False, "mode": "v", "q": 0,
        "lim": get_limits(user), "premium": True, "lang": lang, "user": user,
        "caption_on": user.get("caption_on", True), "status": status,
    }
    state.ACTIVE_USERS.add(uid)
    jobs.submit(job)
    await safe_edit(status, t(lang, "batch_start", n=len(urls)), jobs.cancel_markup(job))


async def _entry(client, message, text):
    """Private text / group /dl ka common raasta."""
    u = message.from_user
    user, _ = await ensure_user(u)
    lang = user.get("lang", "hi")
    blocked = blocked_text(user, u.id)
    if blocked:
        return await message.reply_text(blocked)
    if not state.is_admin(u.id):
        ok, wait, _ = ratelimit.check(u.id)
        if not ok:
            return await message.reply_text(t(lang, "spam", s=wait))
    urls = extract_urls(text)
    if not urls:
        return await message.reply_text(t(lang, "send_link"))
    if len(urls) > 1:
        if is_prem(user):
            return await process_batch(client, message.chat.id, user, urls)
        await message.reply_text(t(lang, "batch_free"))
    await process_url(client, message.chat.id, user, urls[0])


@app.on_message(filters.private & filters.text & ~filters.regex(r"^/"))
async def on_text(client, message):
    await _entry(client, message, message.text)


@app.on_message(filters.group & filters.command(["dl", "download"]))
async def on_group_dl(client, message):
    if not message.from_user:
        return
    text = " ".join(message.command[1:])
    if not extract_url(text) and message.reply_to_message:
        text = message.reply_to_message.text or message.reply_to_message.caption or ""
    if not extract_url(text):
        user, _ = await ensure_user(message.from_user)
        return await message.reply_text(t(user.get("lang", "hi"), "group_usage"))
    await _entry(client, message, text)


# ----------------------------------------------------------------- callbacks
@app.on_callback_query(filters.regex(r"^lk:"))
async def on_locked(client, cq):
    user = await db.get_user(cq.from_user.id) or {}
    code = cq.data.split(":")[1]
    await cq.answer(t(user.get("lang", "hi"), f"lock_{code}", size=config.FREE["size_label"]), show_alert=True)


@app.on_callback_query(filters.regex(r"^dl:"))
async def on_download(client, cq):
    uid = cq.from_user.id
    user = await db.get_user_fresh(uid)
    lang = (user or {}).get("lang", "hi")
    try:
        _, token, mode, q = cq.data.split(":")
        q = int(q)
        if mode not in ("v", "a", "i", "f", "t", "s"):
            raise ValueError
    except ValueError:
        return await cq.answer(t(lang, "bad_req"), show_alert=True)
    if not user:
        return await cq.answer(t(lang, "req_expired"), show_alert=True)

    p = state.PENDING.get(token)
    if not p or p["user_id"] != uid:
        return await cq.answer(t(lang, "req_expired"), show_alert=True)
    blocked = blocked_text(user, uid)
    if blocked:
        return await cq.answer(blocked[:190], show_alert=True)
    if not state.is_admin(uid):
        ok, wait, _ = ratelimit.check(uid)
        if not ok:
            return await cq.answer(t(lang, "spam", s=wait), show_alert=True)

    err, kw = await launch(client, user, p, mode, q, cq.message)
    if err:
        return await cq.answer(t(lang, err, **kw), show_alert=True)
    state.PENDING.pop(token, None)
    await cq.answer()


@app.on_callback_query(filters.regex(r"^cx:"))
async def on_cancel(client, cq):
    uid = cq.from_user.id
    user = await db.get_user(uid) or {}
    lang = user.get("lang", "hi")
    job = state.JOBS_BY_ID.get(cq.data.split(":", 1)[1])
    if not job:
        return await cq.answer(t(lang, "cancel_none"), show_alert=True)
    if uid != job["user_id"] and not state.is_admin(uid):
        return await cq.answer(t(lang, "cancel_denied"), show_alert=True)
    job["cancelled"] = True
    if job.get("stage") == "queued":
        await jobs.cancel_queued(job)
    await cq.answer(t(job["lang"], "cancelling"))
