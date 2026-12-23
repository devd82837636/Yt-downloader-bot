"""Broadcast: draft -> preview -> abhi ya schedule. DB me rehta hai, restart me gum nahi hota."""
import asyncio
import logging
import re
import uuid
from datetime import timedelta

from pyrogram.errors import FloodWait
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot import database as db
from bot.utils.helpers import utcnow

log = logging.getLogger(__name__)

IST_OFFSET = timedelta(hours=5, minutes=30)
TARGETS = {"all": "Sab users", "free": "Sirf Free", "premium": "Sirf Premium"}
_BUTTON = re.compile(r"^(.{1,40}?)\s*\|\s*((?:https?|tg)://\S+)$")
_AT = re.compile(r"^at\s+(?:(\d{4}-\d{2}-\d{2})\s+)?(\d{1,2}:\d{2})(?:\s+|$)", re.I)
MAX_BUTTONS = 6
LOOP_SECONDS = 30


def parse(text: str, now=None):
    """(utc_time ya None, body, buttons). Galat/beeta hua time -> ValueError."""
    from datetime import datetime
    now = now or utcnow()
    text = (text or "").strip()
    at = None
    m = _AT.match(text)
    if m:
        day = m.group(1) or (now + IST_OFFSET).strftime("%Y-%m-%d")
        at = datetime.strptime(f"{day} {m.group(2)}", "%Y-%m-%d %H:%M") - IST_OFFSET
        if at <= now:
            if m.group(1):
                raise ValueError("past")
            at += timedelta(days=1)  # sirf time diya aur nikal gaya -> kal
        text = text[m.end():].strip()
    lines, buttons = text.split("\n") if text else [], []
    while lines and len(buttons) < MAX_BUTTONS:
        b = _BUTTON.match(lines[-1].strip())
        if not b:
            break
        buttons.insert(0, [b.group(1).strip(), b.group(2)])
        lines.pop()
    return at, "\n".join(lines).strip(), buttons


def markup(buttons):
    if not buttons:
        return None
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, url=url)] for label, url in buttons])


async def create(admin_id, chat_id, message_id, text, buttons, at=None) -> dict:
    doc = {"_id": uuid.uuid4().hex[:10], "admin": admin_id, "chat_id": chat_id, "message_id": message_id,
           "text": text, "buttons": buttons, "target": "all", "status": "draft", "at": at,
           "created": utcnow()}
    await db.add_broadcast(doc)
    return doc


async def reply_markup_for(client, doc):
    """Apne buttons; warna reply wale original message ke buttons (copy_message unhe hata deta hai)."""
    if doc.get("buttons"):
        return markup(doc["buttons"])
    if doc.get("message_id"):
        try:
            src = await client.get_messages(doc["chat_id"], doc["message_id"])
            if getattr(src.reply_markup, "inline_keyboard", None):
                return src.reply_markup
        except Exception as e:
            log.warning("broadcast source read failed: %s", e)
    return None


async def deliver(client, doc, user_id, buttons_markup=None):
    kw = {}
    if buttons_markup:
        kw["reply_markup"] = buttons_markup
    if doc.get("message_id"):
        await client.copy_message(user_id, doc["chat_id"], doc["message_id"], **kw)
    else:
        await client.send_message(user_id, doc["text"], **kw)


async def run(client, doc):
    """doc pehle se 'sending' me claim ho chuka ho."""
    bid = doc["_id"]
    ok = fail = 0
    stopped = False
    try:
        ids = await db.broadcast_ids(doc["target"])
        kb = await reply_markup_for(client, doc)
        for i, uid in enumerate(ids):
            if i % 20 == 0:
                cur = await db.get_broadcast(bid)
                if not cur or cur["status"] != "sending":  # roka gaya ya naye instance ne band kiya
                    stopped = True
                    break
            try:
                try:
                    await deliver(client, doc, uid, kb)
                except FloodWait as e:
                    await asyncio.sleep(e.value + 1)
                    await deliver(client, doc, uid, kb)
                ok += 1
            except Exception:
                fail += 1
            await asyncio.sleep(0.05)
    except Exception:
        log.exception("broadcast %s failed", bid)
        stopped = True
    await db.move_broadcast(bid, ("sending", "cancelling"),
                            {"status": "stopped" if stopped else "done", "ok": ok, "fail": fail})
    try:
        await client.send_message(
            doc["admin"], f"📣 Broadcast {'ruk gaya' if stopped else 'khatam'}.\n✅ Gaya: {ok}\n❌ Fail: {fail}")
    except Exception:
        pass


async def loop(client):
    """Bot start par adhure broadcast band karo, phir schedule wale bhejo."""
    try:
        for doc in await db.interrupt_broadcasts():
            # dobara nahi bhejte, warna aadhe users ko do baar message jata
            await client.send_message(
                doc["admin"], "⚠️ Bot restart se ek broadcast adhura reh gaya. Dobara bhejna ho to naya banao.")
    except Exception:
        log.exception("broadcast recovery failed")
    while True:
        try:
            doc = await db.claim_due_broadcast()
            if doc:
                await run(client, doc)
                continue
        except Exception:
            log.exception("broadcast loop failed")
        await asyncio.sleep(LOOP_SECONDS)
