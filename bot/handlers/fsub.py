import logging

from pyrogram import filters

from bot import database as db
from bot import state
from bot.client import app
from bot.i18n import t
from bot.services import fsub
from bot.utils.tg import safe_edit

log = logging.getLogger(__name__)


@app.on_chat_join_request()
async def on_join_request(client, req):
    """Force-sub channel me kisi ne join request dali -> record kar lo (accept nahi karte)."""
    try:
        if await db.is_fsub_chat(req.chat.id):
            await db.save_join_request(req.from_user.id, req.chat.id)
    except Exception as e:
        log.warning("join request save failed: %s", e)


@app.on_callback_query(filters.regex(r"^fsub:verify$"))
async def on_verify(client, cq):
    from bot.handlers.download import process_url

    uid = cq.from_user.id
    user = await db.get_user_fresh(uid) or {}
    lang = user.get("lang", "hi")
    missing = await fsub.missing_channels(client, uid, use_cache=False)
    if missing:
        await cq.answer(t(lang, "verify_fail"), show_alert=True)
        await safe_edit(cq.message, t(lang, "gate_text"), fsub.gate_markup(missing, lang))
        return

    await cq.answer(t(lang, "verify_ok"))
    url = state.FSUB_PENDING.pop(uid, None)
    if url:
        try:
            await cq.message.delete()
        except Exception:
            pass
        await process_url(client, cq.message.chat.id, user, url)
    else:
        await safe_edit(cq.message, t(lang, "verify_done"))
