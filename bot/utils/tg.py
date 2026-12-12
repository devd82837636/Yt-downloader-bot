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


def premium_markup(lang="hi"):
    from bot.i18n import t
    return InlineKeyboardMarkup([[InlineKeyboardButton(t(lang, "btn_premium"), callback_data="pm:menu")]])
