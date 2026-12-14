from html import escape

from pyrogram import filters

from bot import config, state
from bot import database as db
from bot.client import app
from bot.i18n import t
from bot.services.limits import get_limits, is_prem, remaining
from bot.utils import ratelimit
from bot.utils.access import blocked_key, blocked_text, ensure_user
from bot.utils.helpers import format_remaining, utcnow
from bot.utils.logchan import log_event
from bot.utils.notify import notify_admin
from bot.utils.tg import reply_nopreview


def _lang(user):
    return (user or {}).get("lang", "hi")


def help_text(lang):
    f = config.FREE
    return t(lang, "help", free_size=f["size_label"], free_h=f["max_height"],
             yt=f["yt_per_day"], other=f["other_per_day"], batch=config.BATCH_MAX)


def plan_text(user):
    lang = _lang(user)
    lim = get_limits(user)
    yt_left, other_left = remaining(user)
    unl = t(lang, "unlimited")
    lines = [t(lang, "plan_title", name=lim["name"])]
    if db.is_premium(user):
        lines.append(t(lang, "time_left", t=format_remaining(user["premium_until"] - utcnow())))
    lines.append(t(lang, "max_file", v=lim["size_label"]))
    lines.append(t(lang, "max_q", v=f"{lim['max_height']}p" if lim["max_height"] else t(lang, "best")))
    lines.append(t(lang, "yt_left", v=unl if yt_left is None else yt_left))
    lines.append(t(lang, "other_left", v=unl if other_left is None else other_left))
    if not is_prem(user):
        lines.append(t(lang, "upgrade_hint"))
    return "\n".join(lines)


async def _handle_referral(client, new_user_id: int, referrer_id: int):
    ref = await db.register_referral(new_user_id, referrer_id)
    if not ref:
        return
    count = ref.get("ref_count", 0)
    lang = _lang(ref)
    try:
        await client.send_message(referrer_id, t(lang, "ref_joined", count=count))
    except Exception:
        pass
    if count % config.REF_PER_REWARD == 0:
        await db.add_premium(referrer_id, config.REF_REWARD_DAYS)
        try:
            await client.send_message(referrer_id, t(lang, "ref_reward", days=config.REF_REWARD_DAYS))
        except Exception:
            pass
        await log_event(client, f"🎁 Referral reward: <code>{referrer_id}</code> ko {config.REF_REWARD_DAYS} din Premium ({count} referrals)")


@app.on_message(filters.command("start") & filters.private)
async def start_cmd(client, message):
    u = message.from_user
    user, created = await ensure_user(u)
    if created:
        uname = f"@{u.username}" if u.username else "-"
        await log_event(client, f"🆕 Naya user: {escape(u.first_name or '-')} ({uname}) <code>{u.id}</code>")
        if len(message.command) > 1 and message.command[1].startswith("ref_"):
            rid = message.command[1][4:]
            if rid.isdigit() and int(rid) != u.id:
                await _handle_referral(client, u.id, int(rid))
    key = blocked_key(user, u.id)
    if key == "banned":
        return await message.reply_text(blocked_text(user, u.id))
    from bot.handlers.menu_buttons import home_markup
    await message.reply_text(t(_lang(user), "welcome", name=escape(u.first_name or "dost")),
                             reply_markup=home_markup(_lang(user)))


@app.on_message(filters.command("help") & filters.private)
async def help_cmd(client, message):
    user, _ = await ensure_user(message.from_user)
    await message.reply_text(help_text(_lang(user)))


@app.on_message(filters.command("myplan") & filters.private)
async def myplan_cmd(client, message):
    user, _ = await ensure_user(message.from_user)
    lang = _lang(user)
    key = blocked_key(user, message.from_user.id)
    if key == "banned":
        return await message.reply_text(blocked_text(user, message.from_user.id))
    await message.reply_text(plan_text(user))


@app.on_message(filters.command("terms") & filters.private)
async def terms_cmd(client, message):
    user, _ = await ensure_user(message.from_user)
    lang = _lang(user)
    support = t(lang, "support_line", c=config.SUPPORT_CONTACT) if config.SUPPORT_CONTACT else ""
    await message.reply_text(t(lang, "terms", support=support))


@app.on_message(filters.command("privacy") & filters.private)
async def privacy_cmd(client, message):
    user, _ = await ensure_user(message.from_user)
    await message.reply_text(t(_lang(user), "privacy", n=config.HISTORY_MAX))


@app.on_message(filters.command("report") & filters.private)
async def report_cmd(client, message):
    user, _ = await ensure_user(message.from_user)
    lang = _lang(user)
    parts = message.text.split(None, 1)
    if len(parts) < 2:
        return await message.reply_text(t(lang, "report_usage"))
    ok, wait, _ = ratelimit.check(message.from_user.id, "report", limit=3, window=3600, block=3600)
    if not ok:
        return await message.reply_text(t(lang, "spam", s=wait))
    u = message.from_user
    uname = f"@{u.username}" if u.username else "-"
    text = (f"📩 <b>User report</b>\n👤 {escape(u.first_name or '-')} ({uname}) • <code>{u.id}</code>\n\n"
            f"{escape(parts[1][:1500])}")
    for aid in state.admin_ids():
        try:
            await client.send_message(aid, text)
        except Exception:
            pass
    await log_event(client, text)
    await message.reply_text(t(lang, "report_sent"))


@app.on_message(filters.command(["whoami", "id"]) & filters.private)
async def whoami_cmd(client, message):
    """Diagnostic: bot aapko admin maan raha hai ya nahi."""
    u = message.from_user
    await message.reply_text(
        f"🆔 Aapka Telegram ID: <code>{u.id}</code>\n"
        f"👮 Bot ke hisaab se Admin: <b>{'Haan' if state.is_admin(u.id) else 'Nahi'}</b>\n"
        f"⚙️ ADMIN_ID env set hai: <b>{'Haan' if config.ADMIN_ID else 'Nahi'}</b>\n"
        f"🏷 Bot version: <code>{config.BOT_VERSION}</code>\n\n"
        "Agar 'Nahi' aaye to Render me ADMIN_ID ko upar wale ID se same karo."
    )


@app.on_message(filters.command(["supported", "sites", "platforms"]) & filters.private)
async def supported_cmd(client, message):
    user, _ = await ensure_user(message.from_user)
    await reply_nopreview(message, t(_lang(user), "supported"))
