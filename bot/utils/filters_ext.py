from pyrogram import filters

from bot import config, state


async def _admin(_, __, update):
    u = getattr(update, "from_user", None)
    return bool(u and state.is_admin(u.id))


async def _owner(_, __, update):
    u = getattr(update, "from_user", None)
    return bool(u and config.ADMIN_ID and u.id == config.ADMIN_ID)


is_admin_f = filters.create(_admin)
is_owner_f = filters.create(_owner)

admin_only = is_admin_f & filters.private
owner_only = is_owner_f & filters.private
