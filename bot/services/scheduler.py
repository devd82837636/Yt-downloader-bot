"""Background kaam (har REMINDER_CHECK_SECONDS me): reminders, expiry, payment cleanup, daily report."""
import asyncio
import logging
import time
from datetime import datetime, timedelta

from bot import config, state
from bot import database as db
from bot.i18n import t
from bot.services import backup, health
from bot.utils import ratelimit
from bot.utils.helpers import IST, format_remaining, today_ist, utcnow
from bot.utils.logchan import log_event
from bot.utils.notify import notify_admin

log = logging.getLogger(__name__)

_last_pending_alert = 0.0


async def _send(app, user, key, **kw):
    lang = user.get("lang", "hi")
    try:
        await app.send_message(user["_id"], t(lang, key, **kw))
    except Exception as e:  # user ne bot block kiya ho etc.
        log.warning("scheduler send failed for %s: %s", user["_id"], e)


async def _premium_reminders(app):
    now = utcnow()
    q1 = {
        "premium_until": {"$gt": now, "$lte": now + timedelta(hours=1)},
        "reminded_1h": {"$ne": True},
    }
    async for u in db.users.find(q1):
        await _send(app, u, "remind_1h", t=format_remaining(u["premium_until"] - now))
        # 1h wala gaya, to 2-din wala dobara nahi jana chahiye
        await db.users.update_one({"_id": u["_id"]}, {"$set": {"reminded_1h": True, "reminded_2d": True}})

    q2 = {
        "premium_until": {"$gt": now + timedelta(hours=1), "$lte": now + timedelta(days=2)},
        "reminded_2d": {"$ne": True},
    }
    async for u in db.users.find(q2):
        await _send(app, u, "remind_2d", t=format_remaining(u["premium_until"] - now))
        await db.users.update_one({"_id": u["_id"]}, {"$set": {"reminded_2d": True}})


async def _premium_expired(app):
    for u in await db.users_expired_unnotified():
        await _send(app, u, "expired")
        await db.mark_expired_notified(u["_id"])


async def _payment_cleanup(app):
    global _last_pending_alert
    n = await db.expire_awaiting(config.AWAITING_EXPIRE_HOURS)
    if n:
        log.info("Expired %s awaiting UPI requests", n)
    old = await db.pending_older_than(config.PENDING_REMIND_AFTER_HOURS)
    if old and time.time() - _last_pending_alert > config.PENDING_REMIND_COOLDOWN:
        _last_pending_alert = time.time()
        for aid in state.admin_ids():
            try:
                await app.send_message(aid, f"⏰ <b>{old} UPI payment{'s' if old > 1 else ''} approve hone ka intezar kar rahi hain.</b>\n/pending dekho.")
            except Exception:
                pass


async def _daily_report(app):
    now_ist = datetime.now(IST)
    if now_ist.hour != config.DAILY_REPORT_HOUR:
        return
    s = await db.get_settings()
    today = today_ist()
    if s.get("last_daily") == today:
        return
    await db.update_settings(last_daily=today)  # pehle mark, taaki double na jaye

    yesterday = (now_ist - timedelta(days=1)).strftime("%Y-%m-%d")
    d = await db.get_daily(yesterday)
    stats = await db.get_stats()
    nums = await db.report_numbers(utcnow() - timedelta(hours=24))
    by_p = d.get("by_platform", {})
    top = ", ".join(f"{k}: {v}" for k, v in sorted(by_p.items(), key=lambda x: -x[1])[:5]) or "-"
    earn = nums["earnings"]
    upi = earn.get("upi", {"total": 0, "count": 0})
    stars = earn.get("stars", {"total": 0, "count": 0})
    age = health.cookie_age_days()
    cookie_line = ""
    if age is not None:
        warn = " ⚠️ refresh karo!" if age >= config.COOKIE_WARN_DAYS else ""
        cookie_line = f"\n🍪 Cookies ki umar: {age:.0f} din{warn}"
    text = (
        f"📅 <b>Daily report — {yesterday}</b>\n\n"
        f"⬇️ Downloads: <b>{d.get('downloads', 0)}</b>\nTop platforms: {top}\n"
        f"🆕 Naye users (24h): <b>{nums['new_users']}</b>\n"
        f"👥 Total users: <b>{stats['total']}</b> • 💎 Active premium: <b>{stats['premium']}</b>\n"
        f"⏳ 3 din me expire: <b>{nums['expiring']}</b>\n"
        f"💰 Kamai (24h): ₹{upi['total']} ({upi['count']}) + {stars['total']}⭐ ({stars['count']})\n"
        f"🕒 Pending payments: <b>{nums['pending']}</b>{cookie_line}"
    )
    for aid in state.admin_ids():
        try:
            await app.send_message(aid, text)
        except Exception:
            pass
    await log_event(app, text)


async def _auto_backup(app):
    """Roz ek backup owner ko (BACKUP_CHAT set ho to wahan). Restart se chhoota ho to baad me le leta hai."""
    now_ist = datetime.now(IST)
    target = config.BACKUP_CHAT or config.ADMIN_ID
    if not target or now_ist.hour < config.BACKUP_HOUR:
        return
    today = today_ist()
    if (await db.get_settings()).get("last_backup") == today:
        return
    try:
        path, counts = await backup.make_backup("auto_backup")
        try:
            await app.send_document(target, path, caption=f"💾 Daily backup — {today}\n{counts}")
        finally:
            backup.remove_backup(path)
    except Exception as e:
        await notify_admin(app, f"⚠️ Auto backup fail: {str(e)[:200]}", key="autobackup", cooldown=6 * 3600)
        raise
    await db.update_settings(last_backup=today)  # safal hone par hi mark


async def _lift_bans(app):
    for u in await db.lift_expired_bans():
        await _send(app, u, "unbanned")


async def scheduler_loop(app):
    while True:
        for step in (_premium_reminders, _premium_expired, _payment_cleanup, _daily_report,
                     _lift_bans, _auto_backup):
            try:
                await step(app)
            except Exception:
                log.exception("scheduler step %s failed", step.__name__)
        ratelimit.prune()
        await asyncio.sleep(config.REMINDER_CHECK_SECONDS)
