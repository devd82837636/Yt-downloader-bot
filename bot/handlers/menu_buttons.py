"""Main menu ke inline buttons: ek hi message edit hota hai."""
from html import escape

from pyrogram import filters
from pyrogram.types import InlineKeyboardButton as B
from pyrogram.types import InlineKeyboardMarkup as M

from bot import config, state
from bot import database as db
from bot.client import app
from bot.handlers.premium import _plans_markup, _plans_text
from bot.handlers.start import help_text, plan_text
from bot.handlers.user_features import _settings_view, referral_text
from bot.i18n import t
from bot.utils.access import blocked_key
from bot.utils.tg import safe_edit


def home_markup(lang):
    def btn(key, data):
        return B(t(lang, key), callback_data=data)
    return M([
        [btn("mn_sites", "mn:sites"), btn("mn_help", "mn:help")],
        [btn("mn_plan", "mn:plan"), btn("mn_premium", "mn:premium")],
        [btn("mn_settings", "mn:settings"), btn("mn_ref", "mn:ref")],
    ])


def back_markup(lang):
    return M([[B(t(lang, "mn_back"), callback_data="mn:home")]])


@app.on_callback_query(filters.regex(r"^mn:"))
async def on_menu(client, cq):
    uid = cq.from_user.id
    user = await db.get_user_fresh(uid)
    if not user:
        return await cq.answer()
    lang = user.get("lang", "hi")
    if blocked_key(user, uid) == "banned":
        return await cq.answer(t(lang, "banned"), show_alert=True)
    await cq.answer()
    what = cq.data.split(":", 1)[1]
    markup = back_markup(lang)
    if what == "sites":
        text = t(lang, "supported")
    elif what == "help":
        text = help_text(lang)
    elif what == "plan":
        text = plan_text(user)
    elif what == "ref":
        text = referral_text(user, uid)
    elif what == "settings":
        text, markup = _settings_view(user)
    elif what == "premium":
        text = await _plans_text(user)
        markup = M((await _plans_markup(user)).inline_keyboard
                   + back_markup(lang).inline_keyboard)
    else:
        text = t(lang, "welcome", name=escape(cq.from_user.first_name or "dost"))
        markup = home_markup(lang)
    await safe_edit(cq.message, text, markup)


@app.on_callback_query(filters.regex(r"^cl:"))
async def on_close(client, cq):
    token = cq.data.split(":", 1)[1]
    p = state.PENDING.get(token)
    if p and p["user_id"] != cq.from_user.id:
        user = await db.get_user(cq.from_user.id) or {}
        return await cq.answer(t(user.get("lang", "hi"), "cancel_denied"), show_alert=True)
    if not p:  # purana/expired menu: group me kisi aur ka ho sakta hai
        return await cq.answer()
    state.PENDING.pop(token, None)
    await cq.answer()
    try:
        await cq.message.delete()
    except Exception:
        pass
