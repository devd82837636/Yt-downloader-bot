import logging

from pyrogram.errors import FloodWait, MessageNotModified
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

log = logging.getLogger(__name__)


async def safe_edit(msg, text, reply_markup=None):
    try:
        await msg.edit_text(text, reply_markup=reply_markup)
    except MessageNotModified:
        pass
    except FloodWait:
        pass
    except Exception as e:
        log.debug("edit failed: %s", e)


async def _no_preview(fn, *args, **kw):
    """Link preview band karke bhejo. Naya parameter pehle, purane library versions ke liye fallback."""
    try:
        from pyrogram.types import LinkPreviewOptions
        return await fn(*args, link_preview_options=LinkPreviewOptions(is_disabled=True), **kw)
    except (TypeError, ImportError):
        pass
    try:
        return await fn(*args, disable_web_page_preview=True, **kw)
    except TypeError:
        return await fn(*args, **kw)


async def reply_nopreview(message, text, **kw):
    return await _no_preview(message.reply_text, text, **kw)


async def send_nopreview(client, chat_id, text, **kw):
    return await _no_preview(client.send_message, chat_id, text, **kw)


def premium_markup(lang="hi"):
    from bot.i18n import t
    return InlineKeyboardMarkup([[InlineKeyboardButton(t(lang, "btn_premium"), callback_data="pm:menu")]])
