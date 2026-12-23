"""/admin: button wala panel. Price/limit commands bhi yahin."""
from html import escape

from pyrogram import filters
from pyrogram.types import InlineKeyboardButton as B
from pyrogram.types import InlineKeyboardMarkup as M

from bot import config, state
from bot import database as db
from bot.client import app
from bot.handlers import admin, broadcast, platforms
from bot.handlers.premium import send_review_card
from bot.services import pricing
from bot.utils.filters_ext import admin_only, owner_only
from bot.utils.logchan import log_event
from bot.utils.tg import safe_edit

TITLE = "👮 <b>Admin Panel</b>\nButton chuno. Saare commands: /adminhelp"
BACK = [B("⬅️ Panel", callback_data="ap:home")]


def _is_owner(uid):
    return bool(config.ADMIN_ID) and uid == config.ADMIN_ID


def home_markup(uid):
    def b(label, what):
        return B(label, callback_data=f"ap:{what}")
    rows = [[b("📊 Stats", "stats"), b("💰 Pending", "pending")],
            [b("🔎 Users", "users"), b("📣 Broadcast", "bc")],
            [b("🔌 Platforms", "plat"), b("🏷 Price & limits", "price")],
            [b("🎟 Codes", "codes"), b("🏷 Coupons", "coupons")],
            [b("📢 Force-sub", "fsub"), b(f"🛠 Maintenance: {'ON' if state.maintenance else 'OFF'}", "mt")]]
    if _is_owner(uid):
        rows.append([b("💾 Backup", "backup")])
    return M(rows)


@app.on_message(filters.command("admin") & admin_only)
async def panel_cmd(client, message):
    await message.reply_text(TITLE, reply_markup=home_markup(message.from_user.id))


async def _text_for(what):
    if what == "stats":
        return await admin.stats_text()
    if what == "users":
        return ("🔎 <b>User search</b>\n<code>/find @username</code>\n<code>/find naam</code>\n<code>/find 12345</code>\n\n"
                "Card par Premium aur ban ke button milenge.")
    if what == "bc":
        return broadcast.HELP
    if what == "price":
        return pricing.summary()
    if what == "codes":
        rows = await db.list_codes(30)
        return "🎟 <b>Codes</b>\n" + ("\n".join(
            f"<code>{c['code']}</code> • {c['days']} din • {len(c.get('used_by', []))}/{c['max_uses']}" for c in rows)
            or "Koi nahi.") + "\n\n/gencode &lt;days&gt; [count] [max_uses]\n/delcode CODE"
    if what == "coupons":
        rows = await db.list_coupons()
        return "🏷 <b>Coupons</b>\n" + ("\n".join(
            f"<code>{c['code']}</code> • {c['percent']}% • {c.get('used', 0)}/{c['max_uses']}" for c in rows[:30])
            or "Koi nahi.") + "\n\n/addcoupon CODE percent max_uses\n/delcoupon CODE"
    if what == "fsub":
        rows = await db.list_fsub()
        return "📢 <b>Force-sub</b>\n" + ("\n".join(
            f"• {escape(c['title'])} • <code>{c['chat_id']}</code> • {c['mode']}" for c in rows)
            or "Koi channel nahi.") + "\n\n/addfsub &lt;chat_id&gt; &lt;join|request&gt;\n/removefsub &lt;chat_id&gt;"
    return None


@app.on_callback_query(filters.regex(r"^ap:"))
async def panel_cb(client, cq):
    uid = cq.from_user.id
    if not state.is_admin(uid):
        return await cq.answer("Sirf admin.", show_alert=True)
    what = cq.data.split(":", 1)[1]
    if what == "home":
        await cq.answer()
        return await safe_edit(cq.message, TITLE, home_markup(uid))
    if what == "plat":
        await cq.answer()
        return await safe_edit(cq.message, platforms.TITLE, platforms._markup())
    if what == "pending":
        docs = await db.list_pending(10)
        await cq.answer("Koi pending nahi." if not docs else None, show_alert=not docs)
        for d in docs:
            await send_review_card(client, d, to_ids=[uid])
        return
    if what == "backup":
        if not _is_owner(uid):
            return await cq.answer("Sirf owner.", show_alert=True)
        await cq.answer("Backup ban raha hai...")
        return await admin.send_backup(client, cq.message.chat.id)
    if what == "mt":
        await cq.answer()
        word = "band" if state.maintenance else "chalu"
        return await safe_edit(cq.message, f"🛠 Maintenance <b>{word}</b> karna hai?",
                               M([[B("✅ Haan", callback_data=f"ap:mt-{'off' if state.maintenance else 'on'}")], BACK]))
    if what in ("mt-on", "mt-off"):
        on = what == "mt-on"
        state.maintenance, state.maintenance_msg = on, ""
        await db.update_settings(maintenance=on, maintenance_msg="")
        await log_event(client, f"🛠 Maintenance {'ON' if on else 'OFF'} (by {uid})")
        await cq.answer("Ho gaya.")
        return await safe_edit(cq.message, TITLE, home_markup(uid))
    text = await _text_for(what)
    if text is None:
        return await cq.answer()
    await cq.answer()
    await safe_edit(cq.message, text[:4000], M([BACK]))


# ------------------------------------------------------------ price / limits
@app.on_message(filters.command("limits") & admin_only)
async def limits_cmd(client, message):
    await message.reply_text(pricing.summary())


async def _changed(client, message, ok, bad_text):
    if not ok:
        return await message.reply_text(bad_text)
    await message.reply_text("✅ Ho gaya.\n\n" + pricing.summary())
    await log_event(client, f"💰 Price/limit change: <code>{escape(message.text)}</code>")


def _ints(args):
    return [int(a) for a in args] if args and all(a.isdigit() and len(a) < 8 for a in args) else None


@app.on_message(filters.command("setplan") & owner_only)
async def setplan_cmd(client, message):
    v = _ints(message.command[1:])
    ok = bool(v) and len(v) == 3 and await pricing.set_plan(*v)
    await _changed(client, message, ok, "Use: <code>/setplan din rupaye stars</code> (max 8 plans)")


@app.on_message(filters.command("delplan") & owner_only)
async def delplan_cmd(client, message):
    v = _ints(message.command[1:])
    ok = bool(v) and len(v) == 1 and await pricing.delete_plan(v[0])
    await _changed(client, message, ok, "Use: <code>/delplan din</code> (aakhri plan nahi hat sakta)")


@app.on_message(filters.command("setlimit") & owner_only)
async def setlimit_cmd(client, message):
    a = message.command[1:]
    v = _ints(a[1:])
    ok = len(a) == 2 and bool(v) and await pricing.set_limit(a[0].lower(), v[0])
    await _changed(client, message, ok,
                   "Use: <code>/setlimit size|quality|yt|other value</code>\nquality: 360/480/720/1080/1440/2160")


@app.on_message(filters.command("resetlimits") & owner_only)
async def resetlimits_cmd(client, message):
    await pricing.reset()
    await _changed(client, message, True, "")
