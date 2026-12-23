from html import escape

from pyrogram import filters
from pyrogram.types import InlineKeyboardButton as B
from pyrogram.types import InlineKeyboardMarkup as M

from bot import config, state
from bot import database as db
from bot.client import app
from bot.i18n import LANGS, t
from bot.services.limits import is_prem
from bot.utils import ratelimit
from bot.utils.access import blocked_key, blocked_text, ensure_user
from bot.utils.helpers import utcnow
from bot.utils.logchan import log_event
from bot.utils.tg import reply_nopreview, safe_edit


# ------------------------------------------------------------------ referral
@app.on_message(filters.command("referral") & filters.private)
async def referral_cmd(client, message):
    u = message.from_user
    user, _ = await ensure_user(u)
    lang = user.get("lang", "hi")
    await message.reply_text(referral_text(user, u.id))


def referral_text(user, uid):
    count = user.get("ref_count", 0)
    left = config.REF_PER_REWARD - (count % config.REF_PER_REWARD)
    link = f"https://t.me/{state.bot_username}?start=ref_{uid}"
    return t(user.get("lang", "hi"), "ref_text", per=config.REF_PER_REWARD, days=config.REF_REWARD_DAYS,
             link=link, count=count, left=left)


# -------------------------------------------------------------------- redeem
@app.on_message(filters.command("redeem") & filters.private)
async def redeem_cmd(client, message):
    u = message.from_user
    user, _ = await ensure_user(u)
    lang = user.get("lang", "hi")
    if blocked_key(user, u.id):
        return await message.reply_text(blocked_text(user, u.id))
    if len(message.command) != 2:
        return await message.reply_text(t(lang, "redeem_usage"))
    ok, wait, _ = ratelimit.check(u.id, "redeem", limit=5, window=600, block=600)
    if not ok:
        return await message.reply_text(t(lang, "redeem_wait", s=wait))
    doc = await db.redeem_code(message.command[1], u.id)
    if not doc:
        return await message.reply_text(t(lang, "redeem_bad"))
    until = await db.add_premium(u.id, doc["days"])
    await message.reply_text(t(lang, "redeem_ok", days=doc["days"], until=f"{until:%d-%m-%Y %H:%M}"))
    await log_event(client, f"🎟 Code redeem: <code>{u.id}</code> • {doc['code']} • {doc['days']} din")


# -------------------------------------------------------------------- coupon
@app.on_message(filters.command("coupon") & filters.private)
async def coupon_cmd(client, message):
    u = message.from_user
    user, _ = await ensure_user(u)
    lang = user.get("lang", "hi")
    if len(message.command) == 1:
        cur = user.get("active_coupon")
        if not cur:
            return await message.reply_text(t(lang, "coupon_none") + "\n" + t(lang, "coupon_usage"))
        c = await db.get_coupon(cur)
        if not c:
            return await message.reply_text(t(lang, "coupon_none"))
        return await message.reply_text(t(lang, "coupon_cur", code=cur, pct=c["percent"]))
    arg = message.command[1].strip().upper()
    if arg == "OFF":
        await db.set_active_coupon(u.id, None)
        return await message.reply_text(t(lang, "coupon_off"))
    ok, wait, _ = ratelimit.check(u.id, "coupon", limit=8, window=600, block=600)
    if not ok:
        return await message.reply_text(t(lang, "redeem_wait", s=wait))
    c, err = await db.validate_coupon(arg, u.id)
    if err:
        return await message.reply_text(t(lang, err))
    await db.set_active_coupon(u.id, c["code"])
    await message.reply_text(t(lang, "coupon_ok", code=c["code"], pct=c["percent"]))


# ------------------------------------------------------------------- history
def _hist_markup(lang):
    return M([[B(t(lang, "hist_clear"), callback_data="hs:clear")]])


@app.on_message(filters.command("history") & filters.private)
async def history_cmd(client, message):
    user, _ = await ensure_user(message.from_user)
    lang = user.get("lang", "hi")
    rows = await db.get_history(message.from_user.id)
    if not rows:
        return await message.reply_text(t(lang, "hist_empty"))
    lines = [t(lang, "hist_title")]
    for i, h in enumerate(rows, 1):
        title = escape((h.get("title") or h["platform"])[:50])
        lines.append(f"{i}. <a href=\"{escape(h['url'])}\">{title}</a> • {h['platform']} • {h['time']:%d %b}")
    await reply_nopreview(message, "\n".join(lines), reply_markup=_hist_markup(lang))


@app.on_callback_query(filters.regex(r"^hs:clear$"))
async def history_clear(client, cq):
    user = await db.get_user(cq.from_user.id) or {}
    lang = user.get("lang", "hi")
    await db.clear_history(cq.from_user.id)
    await cq.answer(t(lang, "hist_cleared"))
    await safe_edit(cq.message, t(lang, "hist_empty"))


# ------------------------------------------------------------------ settings
_QUALITIES_PREM = [0, 360, 480, 720, 1080, 1440, 2160]
_MODES = ["ask", "video", "audio"]


def _settings_view(user):
    lang = user.get("lang", "hi")
    mode = user.get("pref_mode", "ask")
    q = user.get("pref_quality", 0)
    qlabel = t(lang, "best") if not q else f"{q}p"
    cap = t(lang, "on") if user.get("caption_on", True) else t(lang, "off")
    rows = [
        [B(t(lang, "st_lang", v=LANGS.get(lang, lang)), callback_data="st:lang")],
        [B(t(lang, "st_mode", v=t(lang, f"mode_{mode}")), callback_data="st:mode")],
        [B(t(lang, "st_quality", v=qlabel), callback_data="st:q")],
        [B(t(lang, "st_caption", v=cap), callback_data="st:cap")],
        [B(t(lang, "mn_back"), callback_data="mn:home")],
    ]
    return t(lang, "settings_title"), M(rows)


@app.on_message(filters.command("settings") & filters.private)
async def settings_cmd(client, message):
    user, _ = await ensure_user(message.from_user)
    text, markup = _settings_view(user)
    await message.reply_text(text, reply_markup=markup)


@app.on_callback_query(filters.regex(r"^st:(lang|mode|q|cap)$"))
async def settings_cb(client, cq):
    uid = cq.from_user.id
    user = await db.get_user(uid)
    if not user:
        return await cq.answer()
    what = cq.data.split(":")[1]
    if what == "lang":
        langs = list(LANGS)
        new = langs[(langs.index(user.get("lang", "hi")) + 1) % len(langs)]
        await db.set_user_field(uid, "lang", new)
        user["lang"] = new
    elif what == "mode":
        cur = user.get("pref_mode", "ask")
        new = _MODES[(_MODES.index(cur) + 1) % len(_MODES)] if cur in _MODES else "ask"
        await db.set_user_field(uid, "pref_mode", new)
        user["pref_mode"] = new
    elif what == "q":
        cap_h = 2160 if is_prem(user) else config.FREE["max_height"]  # owner badal sakta hai
        opts = [v for v in _QUALITIES_PREM if v <= cap_h]
        cur = user.get("pref_quality", 0)
        new = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else 0
        await db.set_user_field(uid, "pref_quality", new)
        user["pref_quality"] = new
    else:
        new = not user.get("caption_on", True)
        await db.set_user_field(uid, "caption_on", new)
        user["caption_on"] = new
    await cq.answer()
    text, markup = _settings_view(user)
    await safe_edit(cq.message, text, markup)
