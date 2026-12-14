import asyncio
from html import escape
import logging
import os
import re
import sys
from datetime import timedelta

from pyrogram import filters
from pyrogram.errors import FloodWait
from pyrogram.types import BotCommand, BotCommandScopeChat

from bot import config, state
from bot import database as db
from bot.client import app
from bot.handlers.premium import send_review_card
from bot.i18n import t
from bot.menu import USER_COMMANDS
from bot.services import backup, downloader, fsub
from bot.utils.access import blocked_text
from bot.utils.filters_ext import admin_only, owner_only
from bot.utils.helpers import extract_url, format_remaining, utcnow
from bot.utils.logchan import log_event

log = logging.getLogger(__name__)


def _id_arg(args, idx=1):
    if len(args) > idx and args[idx].lstrip("-").isdigit():
        return int(args[idx])
    return None


ADMIN_HELP = (
    "👮 <b>Admin Panel</b>\n"
    "<i>Ye saare commands sirf admins ke liye hain (private chat me).</i>\n\n"

    "💎 <b>Premium</b>\n"
    "/addpremium &lt;user_id&gt; &lt;days&gt; — kisi ko bhi premium do\n"
    "/removepremium &lt;user_id&gt; — premium hatao\n"
    "/checkuser &lt;user_id&gt; — plan, usage, referrals dekho\n"
    "/pending — approve hone wali UPI payments\n\n"

    "👥 <b>Users</b>\n"
    "/stats — users, premium, kamai, queue\n"
    "/ban &lt;user_id&gt; [30m|2h|7d] [wajah] — ban (time na do to permanent)\n"
    "/unban &lt;user_id&gt; — unban karo\n"
    "/broadcast &lt;text&gt; — sabko message (ya kisi message ko reply karke)\n\n"

    "🎟 <b>Redeem codes</b>\n"
    "/gencode &lt;days&gt; [count] [max_uses] — codes banao\n"
    "/codes — codes ki list\n"
    "/delcode &lt;CODE&gt; — code hatao\n\n"

    "🏷 <b>Coupons (discount)</b>\n"
    "/addcoupon &lt;CODE&gt; &lt;percent&gt; &lt;max_uses&gt; — coupon banao\n"
    "/coupons — coupons ki list\n"
    "/delcoupon &lt;CODE&gt; — coupon hatao\n\n"

    "📢 <b>Force-subscribe</b>\n"
    "/addfsub &lt;chat_id|@username&gt; &lt;join|request&gt; — channel jodo\n"
    "/removefsub &lt;chat_id&gt; — channel hatao\n"
    "/listfsub — channels ki list\n\n"

    "🛠 <b>Bot</b>\n"
    "/maintenance on [message] — maintenance chalu\n"
    "/maintenance off — maintenance band\n"
    "/platform — platforms on/off\n"
    "/whoami — apna ID, admin status, bot version\n"
    "/ytcheck &lt;youtube_url&gt; [client] — YouTube kyun fail ho raha hai, diagnose\n"
    "/linkcheck &lt;url&gt; — kisi bhi link ka asli error (yt-dlp + gallery-dl)\n\n"

    "🔑 <b>Sirf Owner</b>\n"
    "/addsudo &lt;user_id&gt; — naya admin banao\n"
    "/delsudo &lt;user_id&gt; — admin hatao\n"
    "/sudolist — sab admins\n"
    "/updateytdlp [force] — yt-dlp update + restart\n"
    "/backup — MongoDB backup file\n"
    "/restore — backup file par reply karke data wapas lao"
)

ADMIN_MENU = [
    BotCommand("admin", "Admin panel (sare commands)"),
    BotCommand("stats", "Bot stats"),
    BotCommand("pending", "Pending UPI payments"),
    BotCommand("addpremium", "Premium do (id, days)"),
    BotCommand("removepremium", "Premium hatao"),
    BotCommand("checkuser", "User ki details"),
    BotCommand("ban", "User ban"),
    BotCommand("unban", "User unban"),
    BotCommand("broadcast", "Sabko message"),
    BotCommand("gencode", "Redeem codes banao"),
    BotCommand("codes", "Codes list"),
    BotCommand("addcoupon", "Coupon banao"),
    BotCommand("coupons", "Coupons list"),
    BotCommand("addfsub", "Force-sub channel jodo"),
    BotCommand("listfsub", "Force-sub list"),
    BotCommand("maintenance", "Maintenance on/off"),
    BotCommand("platform", "Platforms on/off"),
    BotCommand("ytcheck", "YouTube diagnose"),
    BotCommand("linkcheck", "Kisi link ka diagnose"),
]


async def apply_admin_menu(client, user_id: int, user_commands):
    """Admin ke '/' menu me user commands + admin commands dikhao."""
    try:
        await client.set_bot_commands(
            list(ADMIN_MENU) + list(user_commands), scope=BotCommandScopeChat(user_id))
    except Exception as e:
        log.warning("admin menu set failed for %s: %s", user_id, e)


@app.on_message(filters.command(["admin", "adminhelp"]) & admin_only)
async def admin_cmd(client, message):
    await message.reply_text(ADMIN_HELP)


# ---------------------------------------------------------------- premium
@app.on_message(filters.command("addpremium") & admin_only)
async def addpremium_cmd(client, message):
    a = message.command
    user_id = _id_arg(a, 1)
    if len(a) != 3 or user_id is None or not a[2].isdigit():
        return await message.reply_text("Use: <code>/addpremium &lt;user_id&gt; &lt;days&gt;</code>")
    days = int(a[2])
    until = await db.add_premium(user_id, days)
    user = await db.get_user(user_id) or {}
    note = ""
    try:
        await client.send_message(user_id, t(user.get("lang", "hi"), "premium_given", days=days))
    except Exception:
        note = "\n⚠️ User ko message nahi ja paya (usne bot start nahi kiya ya block kiya)."
    await message.reply_text(
        f"✅ <code>{user_id}</code> ko {days} din ka premium diya.\n"
        f"Expiry (UTC): <code>{until:%Y-%m-%d %H:%M}</code>{note}"
    )
    await log_event(client, f"💎 Admin {message.from_user.id} ne <code>{user_id}</code> ko {days} din premium diya")


@app.on_message(filters.command("removepremium") & admin_only)
async def removepremium_cmd(client, message):
    user_id = _id_arg(message.command)
    if user_id is None:
        return await message.reply_text("Use: <code>/removepremium &lt;user_id&gt;</code>")
    ok = await db.remove_premium(user_id)
    await message.reply_text("✅ Premium hata diya." if ok else "❌ User DB me nahi mila.")


@app.on_message(filters.command("checkuser") & admin_only)
async def checkuser_cmd(client, message):
    user_id = _id_arg(message.command)
    if user_id is None:
        return await message.reply_text("Use: <code>/checkuser &lt;user_id&gt;</code>")
    user = await db.get_user_fresh(user_id)
    if not user:
        return await message.reply_text("❌ User DB me nahi mila.")
    plan = "Free"
    if db.is_premium(user):
        plan = f"Premium ({format_remaining(user['premium_until'] - utcnow())} baki)"
    await message.reply_text(
        f"👤 <code>{user['_id']}</code> @{user.get('username') or '-'}\n"
        f"Plan: <b>{plan}</b> • Lang: {user.get('lang', 'hi')}\n"
        f"Aaj YT: {user.get('yt_count', 0)} | Other: {user.get('other_count', 0)}\n"
        f"Referrals: {user.get('ref_count', 0)} • Banned: {user.get('banned', False)}"
        + (f"\nBan khatam (UTC): {user['ban_until']:%d-%m-%Y %H:%M}" if user.get("ban_until") else "")
        + (f"\nWajah: {escape(user['ban_reason'])}" if user.get("ban_reason") else "")
    )


@app.on_message(filters.command("pending") & admin_only)
async def pending_cmd(client, message):
    docs = await db.list_pending(10)
    if not docs:
        return await message.reply_text("✅ Koi pending payment nahi hai.")
    for d in docs:
        await send_review_card(client, d, to_ids=[message.from_user.id])


@app.on_message(filters.command("stats") & admin_only)
async def stats_cmd(client, message):
    s = await db.get_stats()
    upi = s["earnings"].get("upi", {"total": 0, "count": 0})
    stars = s["earnings"].get("stars", {"total": 0, "count": 0})
    await message.reply_text(
        "📊 <b>Bot stats</b>\n\n"
        f"👥 Total users: <b>{s['total']}</b>\n"
        f"💎 Active premium: <b>{s['premium']}</b>\n"
        f"🚫 Banned: <b>{s['banned']}</b>\n\n"
        f"💰 UPI: ₹{upi['total']} ({upi['count']} payments)\n"
        f"⭐ Stars: {stars['total']} ({stars['count']} payments)\n\n"
        f"⚙️ Queue me: {state.queue.qsize()} | Running: {state.RUNNING} | Active users: {len(state.ACTIVE_USERS)}\n"
        f"🛠 Maintenance: {'ON' if state.maintenance else 'OFF'}"
    )


# -------------------------------------------------------------------- ban
def _parse_ban(text: str):
    """'7d spam kiya' -> (timedelta, 'spam kiya'). Time na ho to (None, text). Galat time -> ValueError."""
    parts = text.split(None, 1)
    if not parts or not parts[0][0].isdigit():
        return None, text.strip()
    m = re.fullmatch(r"([1-9]\d{0,3})([mhd])", parts[0].lower())
    if not m:
        raise ValueError(parts[0])
    unit = {"m": "minutes", "h": "hours", "d": "days"}[m.group(2)]
    return timedelta(**{unit: int(m.group(1))}), parts[1].strip() if len(parts) > 1 else ""


@app.on_message(filters.command("ban") & admin_only)
async def ban_cmd(client, message):
    parts = message.text.split(None, 2)
    user_id = _id_arg(message.command)
    if user_id is None:
        return await message.reply_text("Use: <code>/ban &lt;user_id&gt; [30m|2h|7d] [wajah]</code>")
    if state.is_admin(user_id):
        return await message.reply_text("❌ Admin ko ban nahi kar sakte.")
    try:
        span, reason = _parse_ban(parts[2] if len(parts) > 2 else "")
    except ValueError:
        return await message.reply_text("❌ Time galat hai. <code>30m</code>, <code>2h</code> ya <code>7d</code> likho. "
                                        "Ban nahi lagaya.")
    reason = reason[:200]
    until = utcnow() + span if span else None
    await db.set_banned(user_id, True, until, reason)
    user = await db.get_user(user_id) or {}
    try:
        await client.send_message(user_id, blocked_text(user, user_id))
    except Exception:
        pass
    how = format_remaining(span) if span else "permanent"
    await message.reply_text(f"🚫 <code>{user_id}</code> ban ho gaya ({how})."
                             + (f"\nWajah: {escape(reason)}" if reason else ""))
    await log_event(client, f"🚫 Ban <code>{user_id}</code> ({how}) by {message.from_user.id}")


@app.on_message(filters.command("unban") & admin_only)
async def unban_cmd(client, message):
    user_id = _id_arg(message.command)
    if user_id is None:
        return await message.reply_text("Use: <code>/unban &lt;user_id&gt;</code>")
    await db.set_banned(user_id, False)
    await message.reply_text(f"✅ <code>{user_id}</code> unban ho gaya.")


# -------------------------------------------------------------- broadcast
async def _do_broadcast(client, admin_msg, src, text):
    ids = await db.all_user_ids()
    ok = fail = 0
    for uid in ids:
        try:
            try:
                if src:
                    await src.copy(uid)
                else:
                    await client.send_message(uid, text)
            except FloodWait as e:
                await asyncio.sleep(e.value + 1)
                if src:
                    await src.copy(uid)
                else:
                    await client.send_message(uid, text)
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)
    await admin_msg.reply_text(f"📣 Broadcast khatam.\n✅ Gaya: {ok}\n❌ Fail: {fail}")


@app.on_message(filters.command("broadcast") & admin_only)
async def broadcast_cmd(client, message):
    src = message.reply_to_message
    parts = message.text.split(None, 1)
    text = parts[1] if len(parts) > 1 else None
    if not src and not text:
        return await message.reply_text(
            "Use: <code>/broadcast text</code> ya kisi message ko reply karke <code>/broadcast</code>")
    await message.reply_text("📣 Broadcast shuru ho gaya...")
    state.spawn(_do_broadcast(client, message, src, text))


# ---------------------------------------------------------------- codes
@app.on_message(filters.command("gencode") & admin_only)
async def gencode_cmd(client, message):
    a = message.command
    if len(a) < 2 or not a[1].isdigit() or int(a[1]) < 1:
        return await message.reply_text("Use: <code>/gencode &lt;days&gt; [count=1] [max_uses=1]</code>")
    days = int(a[1])
    count = min(int(a[2]), 50) if len(a) > 2 and a[2].isdigit() and int(a[2]) > 0 else 1
    max_uses = int(a[3]) if len(a) > 3 and a[3].isdigit() and int(a[3]) > 0 else 1
    codes = await db.create_codes(days, count, max_uses)
    body = "\n".join(f"<code>{c}</code>" for c in codes)
    await message.reply_text(f"🎟 <b>{count} code(s)</b> • {days} din • har code {max_uses} baar use hoga\n\n{body}\n\n"
                             "User ko bolo: <code>/redeem CODE</code>")


@app.on_message(filters.command("codes") & admin_only)
async def codes_cmd(client, message):
    rows = await db.list_codes(30)
    if not rows:
        return await message.reply_text("Koi code nahi hai.")
    lines = ["🎟 <b>Codes (latest 30)</b>\n"]
    for c in rows:
        lines.append(f"<code>{c['code']}</code> • {c['days']} din • {len(c.get('used_by', []))}/{c['max_uses']} use")
    await message.reply_text("\n".join(lines))


@app.on_message(filters.command("delcode") & admin_only)
async def delcode_cmd(client, message):
    if len(message.command) != 2:
        return await message.reply_text("Use: <code>/delcode CODE</code>")
    ok = await db.delete_code(message.command[1])
    await message.reply_text("✅ Code hata diya." if ok else "❌ Code nahi mila.")


# -------------------------------------------------------------- coupons
@app.on_message(filters.command("addcoupon") & admin_only)
async def addcoupon_cmd(client, message):
    a = message.command
    if len(a) != 4 or not a[2].isdigit() or not a[3].isdigit() or not 1 <= int(a[2]) <= 100 or int(a[3]) < 1:
        return await message.reply_text("Use: <code>/addcoupon CODE percent(1-100) max_uses</code>")
    code = a[1].strip().upper()
    await db.create_coupon(code, int(a[2]), int(a[3]))
    await message.reply_text(f"✅ Coupon <code>{code}</code>: {a[2]}% off • max {a[3]} uses")


@app.on_message(filters.command("coupons") & admin_only)
async def coupons_cmd(client, message):
    rows = await db.list_coupons()
    if not rows:
        return await message.reply_text("Koi coupon nahi hai.")
    lines = ["🎟 <b>Coupons</b>\n"]
    for c in rows:
        lines.append(f"<code>{c['code']}</code> • {c['percent']}% • {c.get('used', 0)}/{c['max_uses']} use")
    await message.reply_text("\n".join(lines))


@app.on_message(filters.command("delcoupon") & admin_only)
async def delcoupon_cmd(client, message):
    if len(message.command) != 2:
        return await message.reply_text("Use: <code>/delcoupon CODE</code>")
    ok = await db.delete_coupon(message.command[1])
    await message.reply_text("✅ Coupon hata diya." if ok else "❌ Coupon nahi mila.")


# ------------------------------------------------------------ maintenance
@app.on_message(filters.command("maintenance") & admin_only)
async def maintenance_cmd(client, message):
    parts = message.text.split(None, 2)
    if len(parts) < 2 or parts[1].lower() not in ("on", "off"):
        return await message.reply_text("Use: <code>/maintenance on [message]</code> ya <code>/maintenance off</code>")
    on = parts[1].lower() == "on"
    msg = parts[2] if on and len(parts) > 2 else ""
    state.maintenance, state.maintenance_msg = on, msg
    await db.update_settings(maintenance=on, maintenance_msg=msg)
    await message.reply_text(f"🛠 Maintenance mode: <b>{'ON' if on else 'OFF'}</b>")
    await log_event(client, f"🛠 Maintenance {'ON' if on else 'OFF'} (by {message.from_user.id})")


# ---------------------------------------------------------------- ytcheck
@app.on_message(filters.command("ytcheck") & admin_only)
async def ytcheck_cmd(client, message):
    a = message.command
    if len(a) < 2 or not extract_url(a[1]):
        return await message.reply_text("Use: <code>/ytcheck &lt;youtube_url&gt; [client]</code>\nJaise: <code>/ytcheck https://youtu.be/xxxx</code>")
    url = extract_url(a[1])
    clients = [a[2]] if len(a) > 2 else None
    note = await message.reply_text("🔎 YouTube check chal raha hai (1-3 minute lag sakte hain)...")
    env = await downloader.env_report()
    results = await downloader.check_clients(url, clients)
    lines = [env, "", "<b>Player clients ka result</b>"]
    for c, ok, info in results:
        lines.append(f"{'✅' if ok else '❌'} <code>{escape(c)}</code> — {escape(info)}")
    good = [c for c, ok, _ in results if ok and c != "default"]
    if good:
        lines.append(f"\n💡 Ye clients chal rahe hain. Bot khud inhe try karta hai; zabardasti set karna ho to Render env me "
                     f"<code>YT_PLAYER_CLIENTS={','.join(good[:3])}</code> daalo.")
    elif any(ok for _, ok, _ in results):
        lines.append("\n✅ Default client chal raha hai.")
    else:
        lines.append("\n⚠️ Koi bhi client nahi chala. Cookies (login wali) daalo ya ghar ke IP se download wala option dekho.")
    await note.edit_text("\n".join(lines)[:3900])


@app.on_message(filters.command("linkcheck") & admin_only)
async def linkcheck_cmd(client, message):
    a = message.command
    url = extract_url(a[1]) if len(a) > 1 else None
    if not url:
        return await message.reply_text("Use: <code>/linkcheck &lt;url&gt;</code>")
    note = await message.reply_text("🔎 Link check ho raha hai...")
    await note.edit_text((await downloader.link_report(url))[:3900])


# ------------------------------------------------------------- force-sub
@app.on_message(filters.command("addfsub") & admin_only)
async def addfsub_cmd(client, message):
    a = message.command
    if len(a) != 3 or a[2] not in ("join", "request"):
        return await message.reply_text(
            "Use: <code>/addfsub &lt;chat_id|@username&gt; &lt;join|request&gt;</code>")
    channels = await db.list_fsub()
    ref = int(a[1]) if a[1].lstrip("-").isdigit() else a[1]
    if len(channels) >= config.FSUB_MAX_CHANNELS and not any(c["chat_id"] == ref for c in channels):
        return await message.reply_text(f"❌ Max {config.FSUB_MAX_CHANNELS} channels hi jod sakte ho.")
    try:
        chat = await fsub.add_channel(client, ref, a[2])
    except Exception as e:
        return await message.reply_text(f"❌ Add nahi hua: {e}")
    await message.reply_text(f"✅ <b>{chat.title}</b> (<code>{chat.id}</code>) force-sub me add hua • mode: <b>{a[2]}</b>")


@app.on_message(filters.command("removefsub") & admin_only)
async def removefsub_cmd(client, message):
    chat_id = _id_arg(message.command)
    if chat_id is None:
        return await message.reply_text("Use: <code>/removefsub &lt;chat_id&gt;</code>")
    ok = await db.remove_fsub(chat_id)
    await message.reply_text("✅ Hata diya." if ok else "❌ Ye chat_id list me nahi hai.")


@app.on_message(filters.command("listfsub") & admin_only)
async def listfsub_cmd(client, message):
    channels = await db.list_fsub()
    if not channels:
        return await message.reply_text("Koi force-sub channel nahi hai.")
    lines = ["📢 <b>Force-sub channels</b>\n"]
    for c in channels:
        lines.append(f"• {c['title']} • <code>{c['chat_id']}</code> • <b>{c['mode']}</b>")
    await message.reply_text("\n".join(lines))


# -------------------------------------------------- owner-only: sudo/update/backup
@app.on_message(filters.command("addsudo") & owner_only)
async def addsudo_cmd(client, message):
    user_id = _id_arg(message.command)
    if user_id is None:
        return await message.reply_text("Use: <code>/addsudo &lt;user_id&gt;</code>")
    await db.add_sudo(user_id)
    state.sudo.add(user_id)
    await apply_admin_menu(client, user_id, USER_COMMANDS)
    await message.reply_text(f"✅ <code>{user_id}</code> ab admin (sudo) hai. Unhe /admin bhejne ko bolo.")


@app.on_message(filters.command("delsudo") & owner_only)
async def delsudo_cmd(client, message):
    user_id = _id_arg(message.command)
    if user_id is None:
        return await message.reply_text("Use: <code>/delsudo &lt;user_id&gt;</code>")
    await db.remove_sudo(user_id)
    state.sudo.discard(user_id)
    await message.reply_text(f"✅ <code>{user_id}</code> ko sudo se hata diya.")


@app.on_message(filters.command("sudolist") & owner_only)
async def sudolist_cmd(client, message):
    ids = sorted(state.admin_ids())
    await message.reply_text("👮 <b>Admins</b>\n" + "\n".join(
        f"• <code>{i}</code>{' (owner)' if i == config.ADMIN_ID else ''}" for i in ids))


async def _py(code: str) -> str:
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-c", code,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out, _ = await proc.communicate()
    return out.decode().strip()


@app.on_message(filters.command("updateytdlp") & owner_only)
async def updateytdlp_cmd(client, message):
    force = len(message.command) > 1 and message.command[1].lower() == "force"
    if state.ACTIVE_USERS and not force:
        return await message.reply_text(
            f"⏳ Abhi {len(state.ACTIVE_USERS)} user ke download chal rahe hain. "
            "Khatam hone par try karo ya <code>/updateytdlp force</code>.")
    note = await message.reply_text("🔄 yt-dlp / gallery-dl update ho raha hai...")
    ver = "import yt_dlp.version as v;print(v.__version__)"
    before = await _py(ver)
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "pip", "install", "-U", "--no-cache-dir", "yt-dlp[default]", "gallery-dl",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    out, _ = await asyncio.wait_for(proc.communicate(), 300)
    if proc.returncode != 0:
        return await note.edit_text("❌ Update fail:\n<code>" + out.decode()[-600:] + "</code>")
    after = await _py(ver)
    if before == after:
        return await note.edit_text(f"✅ yt-dlp pehle se latest hai: <code>{after}</code>")
    await note.edit_text(f"✅ yt-dlp: <code>{before}</code> → <code>{after}</code>\n♻️ Bot restart ho raha hai...")
    await log_event(client, f"🔄 yt-dlp updated {before} → {after}")
    await asyncio.sleep(1)
    try:
        await client.stop()
    except Exception:
        pass
    os.execv(sys.executable, [sys.executable, "-m", "bot.main"])


@app.on_message(filters.command("backup") & owner_only)
async def backup_cmd(client, message):
    note = await message.reply_text("💾 Backup ban raha hai...")
    path = None
    try:
        path, counts = await backup.make_backup()
        await client.send_document(
            message.chat.id, path, caption=f"💾 MongoDB backup\n{counts}\n\nWapas lane ke liye is file par /restore reply karo.")
        await note.delete()
    except Exception as e:
        await note.edit_text(f"❌ Backup fail: {escape(str(e)[:300])}")
    finally:
        if path:
            backup.remove_backup(path)
