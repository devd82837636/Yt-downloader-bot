"""/restore (sirf owner): file check -> preview -> confirm -> pehle current backup -> restore."""
import asyncio
import logging
import os
import tempfile
import time
import uuid
from html import escape

from pyrogram import filters
from pyrogram.types import InlineKeyboardButton as B
from pyrogram.types import InlineKeyboardMarkup as M

from bot import config, state
from bot import database as db
from bot.client import app
from bot.services import backup, pricing
from bot.utils.filters_ext import owner_only
from bot.utils.logchan import log_event
from bot.utils.tg import safe_edit

log = logging.getLogger(__name__)

TTL = 600
PENDING = {}  # token -> {"data", "time"}
_lock = asyncio.Lock()


def _buttons(token):
    return M([
        [B("✅ Sirf missing data jodo", callback_data=f"rs:{token}:add")],
        [B("⚠️ Overwrite bhi karo", callback_data=f"rs:{token}:ask")],
        [B("❌ Cancel", callback_data=f"rs:{token}:no")],
    ])


# group=-1: payment screenshot wale handler se pehle chale
@app.on_message(filters.command("restore") & owner_only, group=-1)
async def restore_cmd(client, message):
    try:
        await _start(client, message)
    except Exception:
        log.exception("restore command failed")
    finally:
        message.stop_propagation()


async def _start(client, message):
    src = message if message.document else message.reply_to_message
    doc = getattr(src, "document", None)
    if not doc:
        return await message.reply_text("Use: backup file (<code>.json.gz</code>) par reply karke <code>/restore</code>")
    if not (doc.file_name or "").endswith(".json.gz") or (doc.file_size or 0) > backup.MAX_FILE:
        return await message.reply_text("❌ Sirf <code>.json.gz</code> backup file (max 20 MB).")
    note = await message.reply_text("🔎 File check ho rahi hai...")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "restore.json.gz")
            await client.download_media(src, file_name=path)
            data = backup.load(path)
        summary = await backup.preview(data)
    except backup.BadBackup as e:
        return await note.edit_text(f"❌ Restore nahi ho sakta: {escape(str(e))}\nKuch bhi badla nahi gaya.")
    except Exception as e:
        log.exception("restore check failed")
        return await note.edit_text(f"❌ File check fail: {escape(str(e)[:200])}\nKuch bhi badla nahi gaya.")
    PENDING.clear()  # ek time pe ek hi restore
    token = uuid.uuid4().hex[:10]
    PENDING[token] = {"data": data, "time": time.time()}
    await note.edit_text(
        f"♻️ <b>Restore preview</b>\n\n{summary}\n\n"
        "<b>Sirf missing jodo</b> (safe): jo records DB me nahi hain wahi judenge (naye bane khali users ka chalu premium bhi wapas).\n"
        "<b>Overwrite</b>: maujooda records bhi backup se badlenge.\n"
        "Dono me kuch delete nahi hota. 10 minute me chuno.",
        reply_markup=_buttons(token))


@app.on_callback_query(filters.regex(r"^rs:"))
async def restore_cb(client, cq):
    if not config.ADMIN_ID or cq.from_user.id != config.ADMIN_ID:
        return await cq.answer("Sirf owner.", show_alert=True)
    _, token, action = cq.data.split(":")
    item = PENDING.get(token)
    if not item or time.time() - item["time"] > TTL:
        PENDING.pop(token, None)
        return await cq.answer("Expire ho gaya. /restore dobara karo.", show_alert=True)
    if action == "no":
        PENDING.pop(token, None)
        await cq.answer()
        return await safe_edit(cq.message, "❌ Restore cancel. Kuch nahi badla.")
    if action == "ask":
        await cq.answer()
        return await safe_edit(
            cq.message,
            "⚠️ <b>Pakka overwrite karna hai?</b>\nBackup ke baad users ki settings/counters me jo badla, "
            "wo purana ho sakta hai. Premium kam nahi hoga aur ban nahi hatega.",
            M([[B("Haan, overwrite karo", callback_data=f"rs:{token}:over")],
               [B("❌ Cancel", callback_data=f"rs:{token}:no")]]))
    if action not in ("add", "over") or _lock.locked():
        return await cq.answer("Ek restore pehle se chal raha hai." if _lock.locked() else "Galat request.",
                               show_alert=True)
    PENDING.pop(token, None)  # double click se dobara na chale
    await cq.answer()
    async with _lock:
        await _run(client, cq, item["data"], action == "over")


async def _run(client, cq, data, overwrite):
    await safe_edit(cq.message, "💾 Pehle current data ka backup le raha hoon...")
    try:
        path, counts = await backup.make_backup("before_restore")
        try:
            await client.send_document(cq.message.chat.id, path,
                                       caption=f"🛟 Restore se pehle ka data\n{counts}")
        finally:
            backup.remove_backup(path)
    except Exception as e:
        log.exception("pre-restore backup failed")
        return await safe_edit(cq.message, f"❌ Safety backup nahi bana, isliye restore roka. {escape(str(e)[:200])}")

    was_on = state.maintenance
    state.maintenance = True  # restore ke time users kuch na likhen
    try:
        await safe_edit(cq.message, "♻️ Restore chal raha hai...")
        result = await backup.restore(data, overwrite)
        settings = await db.get_settings()
        state.disabled = set(settings.get("disabled_platforms", []))
        pricing.apply(settings.get("overrides"))
    except Exception as e:
        log.exception("restore failed")
        return await safe_edit(
            cq.message, f"❌ Restore beech me ruka: {escape(str(e)[:200])}\nUpar wali before_restore file sambhal ke rakho.")
    finally:
        state.maintenance = was_on
    lines = [f"• <b>{k}</b>: +{a} jude, {c} badle" + (f", {f} fail" if f else "")
             for k, (a, c, f) in result.items() if a or c or f]
    await safe_edit(cq.message, "✅ <b>Restore ho gaya</b>\n\n" + ("\n".join(lines) or "Kuch naya nahi tha."))
    await log_event(client, f"♻️ Database restore ({'overwrite' if overwrite else 'missing only'}) by owner")
