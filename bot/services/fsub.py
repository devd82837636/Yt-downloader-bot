import logging
import time

from pyrogram.enums import ChatMemberStatus
from pyrogram.errors import UserNotParticipant
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot import config
from bot import database as db
from bot.i18n import t
from bot.utils.notify import notify_admin

log = logging.getLogger(__name__)

_OK = {}  # user_id -> cache expiry (sirf pass hone ka result cache hota hai)

_MEMBER = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER}

async def _is_member(client, chat_id, user_id) -> bool:
    try:
        m = await client.get_chat_member(chat_id, user_id)
    except UserNotParticipant:
        return False
    if m.status in _MEMBER:
        return True
    if m.status == ChatMemberStatus.RESTRICTED:
        return bool(getattr(m, "is_member", True))
    return False  # LEFT / BANNED


async def missing_channels(client, user_id: int, use_cache: bool = True):
    """User ne jo channels abhi tak join/request nahi kiye unki list."""
    if use_cache and _OK.get(user_id, 0) > time.time():
        return []
    missing = []
    for ch in await db.list_fsub():
        try:
            if await _is_member(client, ch["chat_id"], user_id):
                continue
            if ch["mode"] == "request" and await db.has_join_request(user_id, ch["chat_id"]):
                continue
            missing.append(ch)
        except Exception as e:
            # bot admin nahi / channel galat -> user ko block mat karo, admin ko batao
            log.warning("fsub check failed for %s: %s", ch["chat_id"], e)
            await notify_admin(
                client,
                f"⚠️ Force-sub check fail: <b>{ch.get('title')}</b> (<code>{ch['chat_id']}</code>)\n"
                "Bot us channel me admin hai? Error: " + str(e)[:200],
                key=f"fsub:{ch['chat_id']}",
            )
    if not missing:
        _OK[user_id] = time.time() + config.FSUB_CACHE_SECONDS
    return missing


def gate_markup(missing, lang="hi"):
    rows = []
    for ch in missing:
        if ch["mode"] == "request":
            label = f"🔔 {ch['title']} (Request)"
        else:
            label = f"📢 {ch['title']}"
        rows.append([InlineKeyboardButton(label, url=ch["invite_link"])])
    rows.append([InlineKeyboardButton(t(lang, "btn_verify"), callback_data="fsub:verify")])
    return InlineKeyboardMarkup(rows)


async def add_channel(client, ref, mode: str):
    """Channel jodo. Bot ko us channel me admin hona chahiye."""
    chat = await client.get_chat(ref)
    me = await client.get_chat_member(chat.id, "me")
    if me.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
        raise ValueError("Bot us channel/group me admin nahi hai (invite users permission ke saath admin banao).")
    if mode == "request":
        link = (await client.create_chat_invite_link(
            chat.id, name="ForceSub", creates_join_request=True)).invite_link
    elif chat.username:
        link = f"https://t.me/{chat.username}"
    else:
        link = (await client.create_chat_invite_link(chat.id, name="ForceSub")).invite_link
    await db.add_fsub(chat.id, chat.title or str(chat.id), mode, link)
    return chat
