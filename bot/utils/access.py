from html import escape

from bot import database as db
from bot import state
from bot.i18n import t
from bot.utils.helpers import format_remaining, utcnow


async def ensure_user(tg_user):
    """User ko DB me banao/update karo. (user_doc, naya_user_hai)"""
    created = await db.upsert_user(tg_user.id, tg_user.username, tg_user.first_name)
    user = await db.get_user_fresh(tg_user.id)
    return user, created


def blocked_key(user, user_id):
    """i18n key agar user ko rokna hai (ban / maintenance), warna None. Admins ko chhoot."""
    if state.is_admin(user_id):
        return None
    if user.get("banned"):
        until = user.get("ban_until")
        if not until or until > utcnow():
            return "banned"
    if state.maintenance:
        return "maint"
    return None


def blocked_text(user, user_id):
    """User ko dikhane wala poora message (ban ki wajah/time ke saath), ya None."""
    key = blocked_key(user, user_id)
    if not key:
        return None
    lang = user.get("lang", "hi")
    text = t(lang, key, msg=escape(state.maintenance_msg))
    if key == "banned":
        if user.get("ban_reason"):
            text += "\n" + t(lang, "ban_reason", r=escape(user["ban_reason"]))
        if user.get("ban_until"):
            text += "\n" + t(lang, "ban_until", t=format_remaining(user["ban_until"] - utcnow()))
    return text
