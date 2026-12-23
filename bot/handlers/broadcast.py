"""/broadcast (preview ke saath) aur /scheduled."""
from datetime import timedelta
from html import escape

from pyrogram import filters
from pyrogram.types import InlineKeyboardButton as B
from pyrogram.types import InlineKeyboardMarkup as M

from bot import database as db
from bot import state
from bot.client import app
from bot.services import broadcaster as bc
from bot.utils.filters_ext import admin_only
from bot.utils.helpers import utcnow
from bot.utils.logchan import log_event
from bot.utils.tg import safe_edit

HELP = ("📣 <b>Broadcast</b>\n\n<code>/broadcast Aapka message</code>\nya kisi message/photo ko reply karke "
        "<code>/broadcast</code>\n\n<b>Link button</b> (aakhri lines me):\n<code>Join karo | https://t.me/channel</code>\n\n"
        "<b>Apna time</b> (IST): <code>/broadcast at 18:30 message</code> ya "
        "<code>/broadcast at 2026-12-20 10:00 message</code>\n\nBhejne se pehle preview aata hai. /scheduled se list dekho.")


def _ist(at):
    return f"{at + bc.IST_OFFSET:%d-%m-%Y %H:%M} IST"


async def _view(doc):
    bid = doc["_id"]
    count = len(await db.broadcast_ids(doc["target"]))
    text = f"📣 <b>Broadcast ready</b> (upar preview)\n👥 {bc.TARGETS[doc['target']]}: <b>{count}</b>"
    if doc.get("at"):
        text += f"\n⏰ Chuna hua time: <b>{_ist(doc['at'])}</b>"
    rows = [[B(("✅ " if doc["target"] == k else "") + v, callback_data=f"bc:{bid}:t-{k}")
             for k, v in bc.TARGETS.items()]]
    if doc.get("at"):
        rows.append([B("⏰ Is time par schedule karo", callback_data=f"bc:{bid}:at")])
    else:
        rows.append([B("🚀 Abhi bhejo", callback_data=f"bc:{bid}:now")])
        rows.append([B("⏰ 1 ghante me", callback_data=f"bc:{bid}:h1"),
                     B("⏰ 6 ghante me", callback_data=f"bc:{bid}:h6"),
                     B("⏰ Kal 10 AM", callback_data=f"bc:{bid}:tm")])
    rows.append([B("❌ Cancel", callback_data=f"bc:{bid}:x")])
    return text, M(rows)


def _tomorrow_10():
    day = (utcnow() + bc.IST_OFFSET + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    return day - bc.IST_OFFSET


@app.on_message(filters.command("broadcast") & admin_only)
async def broadcast_cmd(client, message):
    if message.caption is not None:
        return await message.reply_text("📎 Photo/video bhejne ke liye pehle wo bhejo, phir us par reply karke /broadcast likho.")
    src = message.reply_to_message
    parts = (message.text or "").split(None, 1)
    try:
        at, body, buttons = bc.parse(parts[1] if len(parts) > 1 else "")
    except ValueError:
        return await message.reply_text("❌ Time galat ya beet chuka hai. Example: <code>at 18:30</code>")
    if not src and not body:
        return await message.reply_text(HELP)
    if src and body:
        return await message.reply_text("❌ Reply wale broadcast me alag text nahi likhte, sirf time aur buttons.")
    doc = await bc.create(message.from_user.id, message.chat.id, src.id if src else None,
                          None if src else body, buttons, at)
    try:
        await bc.deliver(client, doc, message.chat.id, await bc.reply_markup_for(client, doc))  # preview
    except Exception as e:
        return await message.reply_text(f"❌ Preview nahi bana (HTML/button check karo): {escape(str(e)[:300])}")
    text, markup = await _view(doc)
    await message.reply_text(text, reply_markup=markup)


@app.on_callback_query(filters.regex(r"^bc:"))
async def broadcast_cb(client, cq):
    if not state.is_admin(cq.from_user.id):
        return await cq.answer("Sirf admin.", show_alert=True)
    _, bid, act = cq.data.split(":")
    if act == "stop":
        if await db.move_broadcast(bid, ("scheduled",), {"status": "cancelled"}):
            await cq.answer("Schedule cancel ho gaya.")
        elif await db.move_broadcast(bid, ("sending",), {"status": "cancelling"}):
            await cq.answer("Rok raha hoon...")
        else:
            return await cq.answer("Ye pehle hi khatam ho chuka.", show_alert=True)
        return await safe_edit(cq.message, "🛑 Broadcast roka gaya.")

    if act.startswith("t-") and act[2:] in bc.TARGETS:
        doc = await db.move_broadcast(bid, ("draft",), {"target": act[2:]})
        if not doc:
            return await cq.answer("Ye draft ab active nahi.", show_alert=True)
        await cq.answer()
        return await safe_edit(cq.message, *await _view(doc))

    if act == "x":
        await db.move_broadcast(bid, ("draft",), {"status": "cancelled"})
        await cq.answer()
        return await safe_edit(cq.message, "❌ Broadcast cancel.")

    draft = await db.get_broadcast(bid)
    times = {"h1": utcnow() + timedelta(hours=1), "h6": utcnow() + timedelta(hours=6),
             "tm": _tomorrow_10(), "at": (draft or {}).get("at")}
    if act == "at" and draft and draft.get("at") and draft["at"] <= utcnow():
        return await cq.answer("Ye time nikal chuka. Naya /broadcast banao.", show_alert=True)
    if act == "now":
        fields = {"status": "sending"}
    elif times.get(act):
        fields = {"status": "scheduled", "at": times[act]}
    else:
        return await cq.answer("Galat request.", show_alert=True)
    doc = await db.move_broadcast(bid, ("draft",), fields)  # atomic: double click se do baar nahi
    if not doc:
        return await cq.answer("Ye pehle hi bhej/schedule ho chuka.", show_alert=True)
    await cq.answer()
    stop = M([[B("🛑 Roko", callback_data=f"bc:{bid}:stop")]])
    if act == "now":
        await safe_edit(cq.message, "📣 Broadcast ja raha hai...", stop)
        state.spawn(bc.run(client, doc))
    else:
        await safe_edit(cq.message, f"⏰ Schedule ho gaya: <b>{_ist(doc['at'])}</b>\n/scheduled", stop)
    await log_event(client, f"📣 Broadcast {'shuru' if act == 'now' else 'schedule'} by {cq.from_user.id}")


@app.on_message(filters.command("scheduled") & admin_only)
async def scheduled_cmd(client, message):
    docs = await db.open_broadcasts()
    if not docs:
        return await message.reply_text("✅ Koi scheduled ya chalta hua broadcast nahi.")
    for d in docs:
        when = "abhi ja raha hai" if d["status"] == "sending" else _ist(d["at"])
        what = escape((d.get("text") or "(reply wala message)")[:80])
        await message.reply_text(f"📣 {when} • {bc.TARGETS[d['target']]}\n{what}",
                                 reply_markup=M([[B("🛑 Roko", callback_data=f"bc:{d['_id']}:stop")]]))
