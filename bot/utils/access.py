from bot import database as db
from bot import state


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
        return "banned"
    if state.maintenance:
        return "maint"
    return None
