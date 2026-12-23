"""/find: user dhundho aur card ke buttons se manage karo."""
import uuid
from datetime import timedelta
from html import escape

from pyrogram import filters
from pyrogram.types import InlineKeyboardButton as B
from pyrogram.types import InlineKeyboardMarkup as M

from bot import database as db
from bot import state
from bot.client import app
from bot.i18n import t
from bot.utils.access import blocked_text
from bot.utils.filters_ext import admin_only
from bot.utils.helpers import format_remaining, utcnow
from bot.utils.logchan import log_event
from bot.utils.tg import safe_edit

ACTIONS = {"p7": "7 din Premium dena", "p30": "30 din Premium dena", "rm": "Premium hatana",
           "b1": "1 din ka ban", "bp": "Permanent ban", "ub": "Unban"}
CONFIRMS = {}  # token -> (uid, action); ek hi baar chalta hai


def _card(user):
    uid = user["_id"]
    plan = "Free"
    if db.is_premium(user):
        plan = f"Premium ({format_remaining(user['premium_until'] - utcnow())} baki)"
    ban = "Nahi"
    if user.get("banned"):
        ban = "Permanent" if not user.get("ban_until") else f"{user['ban_until']:%d-%m %H:%M} UTC tak"
        if user.get("ban_reason"):
            ban += f" • {escape(user['ban_reason'])}"
    text = (f"👤 <b>{escape(user.get('first_name') or '-')}</b> @{escape(user.get('username') or '-')}\n"
            f"🆔 <code>{uid}</code>\n💎 Plan: {plan}\n🚫 Ban: {ban}\n"
            f"⬇️ Aaj: YT {user.get('yt_count', 0)}, other {user.get('other_count', 0)}\n"
            f"👥 Referrals: {user.get('ref_count', 0)}")

    def b(label, act):
        return B(label, callback_data=f"uc:{uid}:{act}")
    return text, M([[b("+7 din", "p7"), b("+30 din", "p30")], [b("Premium hatao", "rm")],
                    [b("Ban 1 din", "b1"), b("Ban permanent", "bp")], [b("Unban", "ub"), b("🔄 Refresh", "see")]])


@app.on_message(filters.command("find") & admin_only)
async def find_cmd(client, message):
    parts = message.text.split(None, 1)
    if len(parts) < 2:
        return await message.reply_text("Use: <code>/find @username</code>, <code>/find naam</code> ya <code>/find 12345</code>")
    rows = await db.find_users(parts[1])
    if not rows:
        return await message.reply_text("❌ Koi user nahi mila (sirf bot start karne wale milte hain).")
    if len(rows) == 1:
        text, markup = _card(rows[0])
        return await message.reply_text(text, reply_markup=markup)
    buttons = [[B(f"{(u.get('first_name') or '-')[:20]} @{u.get('username') or '-'} • {u['_id']}",
                  callback_data=f"uc:{u['_id']}:see")] for u in rows]
    await message.reply_text("🔎 <b>Kaunsa user?</b> (max 10)", reply_markup=M(buttons))


async def _apply(client, uid, act):
    """Action chalao. Wapas chhota result text."""
    if act in ("p7", "p30"):
        days = int(act[1:])
        await db.add_premium(uid, days)
        user = await db.get_user(uid) or {}
        try:
            await client.send_message(uid, t(user.get("lang", "hi"), "premium_given", days=days))
        except Exception:
            pass
    elif act == "rm":
        await db.remove_premium(uid)
    elif act in ("b1", "bp"):
        if state.is_admin(uid):
            return "Admin ko ban nahi kar sakte."
        await db.set_banned(uid, True, utcnow() + timedelta(days=1) if act == "b1" else None)
        user = await db.get_user(uid) or {}
        try:
            await client.send_message(uid, blocked_text(user, uid))
        except Exception:
            pass
    else:
        await db.set_banned(uid, False)
    return "Ho gaya."


@app.on_callback_query(filters.regex(r"^uc:"))
async def user_cb(client, cq):
    if not state.is_admin(cq.from_user.id):
        return await cq.answer("Sirf admin.", show_alert=True)
    _, uid, act = cq.data.split(":", 2)
    note = None
    if act.startswith("y-"):
        item = CONFIRMS.pop(act[2:], None)
        if not item or item[0] != int(uid):
            return await cq.answer("Expire ho gaya, dobara dabao.", show_alert=True)
        note = await _apply(client, item[0], item[1])
        await log_event(client, f"👮 {ACTIONS[item[1]]}: <code>{uid}</code> by {cq.from_user.id}")
    elif act in ACTIONS:
        token = uuid.uuid4().hex[:8]
        CONFIRMS[token] = (int(uid), act)
        await cq.answer()
        return await safe_edit(cq.message, f"❓ <code>{uid}</code> — <b>{ACTIONS[act]}</b>. Pakka?",
                               M([[B("✅ Haan", callback_data=f"uc:{uid}:y-{token}"),
                                   B("❌ Nahi", callback_data=f"uc:{uid}:see")]]))
    user = await db.get_user_fresh(int(uid))
    if not user:
        return await cq.answer("User DB me nahi mila.", show_alert=True)
    await cq.answer(note)
    await safe_edit(cq.message, *_card(user))
