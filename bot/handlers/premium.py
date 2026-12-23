import io
import logging
from html import escape
from urllib.parse import quote

from pyrogram import filters
from pyrogram.types import InlineKeyboardButton as B
from pyrogram.types import InlineKeyboardMarkup as M

from bot import config, state
from bot import database as db
from bot.client import app
from bot.i18n import t
from bot.utils.helpers import format_remaining, utcnow
from bot.utils.logchan import log_event
from bot.utils.notify import notify_admin
from bot.utils.tg import safe_edit

log = logging.getLogger(__name__)

try:
    from pyrogram.types import LabeledPrice
except ImportError:  # purana pyrogram: Stars support nahi
    LabeledPrice = None


# ----------------------------------------------------------------- prices
async def effective_prices(user, days):
    """(upi, stars, percent, coupon_code) -- active coupon ka discount laga ke."""
    plan = config.PLANS[days]
    pct, code = 0, None
    cp = user.get("active_coupon")
    if cp:
        c, err = await db.validate_coupon(cp, user["_id"])
        if c:
            pct, code = c["percent"], c["code"]
    upi = max(1, round(plan["upi"] * (100 - pct) / 100))
    stars = max(1, round(plan["stars"] * (100 - pct) / 100))
    return upi, stars, pct, code


def _price_html(orig, now_):
    return f"<s>{orig}</s> <b>{now_}</b>" if now_ != orig else f"<b>{now_}</b>"


async def _plans_text(user) -> str:
    lang = user.get("lang", "hi")
    lines = [t(lang, "prem_title")]
    if db.is_premium(user):
        lines.append(t(lang, "prem_active", t=format_remaining(user["premium_until"] - utcnow())))
    lines.append(t(lang, "prem_perks"))
    pct_shown = 0
    for d, p in sorted(config.PLANS.items()):
        upi, stars, pct, _ = await effective_prices(user, d)
        pct_shown = pct
        lines.append(f"• <b>{d} {t(lang, 'prem_days')}</b> — ₹{_price_html(p['upi'], upi)} (UPI) / "
                     f"{_price_html(p['stars'], stars)}⭐ (Stars)")
    if pct_shown:
        lines.append(t(lang, "prem_coupon", code=user.get("active_coupon"), pct=pct_shown))
    lines.append(t(lang, "prem_choose"))
    return "\n".join(lines)


async def _plans_markup(user) -> M:
    rows = []
    for d, p in sorted(config.PLANS.items()):
        upi, stars, _, _ = await effective_prices(user, d)
        rows.append([B(f"💎 {d} {t(user.get('lang', 'hi'), 'prem_days')} — ₹{upi} / {stars}⭐",
                       callback_data=f"pm:plan:{d}")])
    return M(rows)


async def _send_menu(client, chat_id, user):
    await client.send_message(chat_id, await _plans_text(user), reply_markup=await _plans_markup(user))


@app.on_message(filters.command("premium") & filters.private)
async def premium_cmd(client, message):
    u = message.from_user
    await db.upsert_user(u.id, u.username, u.first_name)
    user = await db.get_user(u.id)
    await _send_menu(client, message.chat.id, user)


@app.on_callback_query(filters.regex(r"^pm:menu$"))
async def pm_menu(client, cq):
    await cq.answer()
    user = await db.get_user(cq.from_user.id)
    if user:
        await _send_menu(client, cq.message.chat.id, user)


@app.on_callback_query(filters.regex(r"^pm:back$"))
async def pm_back(client, cq):
    await cq.answer()
    user = await db.get_user(cq.from_user.id)
    if user:
        await safe_edit(cq.message, await _plans_text(user), await _plans_markup(user))


@app.on_callback_query(filters.regex(r"^pm:plan:\d+$"))
async def pm_plan(client, cq):
    user = await db.get_user(cq.from_user.id) or {}
    lang = user.get("lang", "hi")
    days = int(cq.data.split(":")[2])
    if days not in config.PLANS:
        return await cq.answer(t(lang, "pm_no_plan"), show_alert=True)
    await cq.answer()
    upi, stars, _, _ = await effective_prices(user, days)
    rows = [
        [B(f"📲 UPI — ₹{upi}", callback_data=f"pm:upi:{days}")],
        [B(f"⭐ Telegram Stars — {stars}", callback_data=f"pm:stars:{days}")],
        [B(t(lang, "pm_back"), callback_data="pm:back")],
    ]
    await safe_edit(cq.message, t(lang, "pm_pay_title", days=days), M(rows))


# -------------------------------------------------------------------- UPI
def _make_qr(amount: int):
    try:
        import qrcode
        uri = (f"upi://pay?pa={quote(config.UPI_ID)}&pn={quote(config.PAYEE_NAME)}"
               f"&am={amount}&cu=INR&tn={quote('Premium')}")
        bio = io.BytesIO()
        qrcode.make(uri).save(bio, format="PNG")
        bio.seek(0)
        bio.name = "upi.png"
        return bio
    except Exception as e:
        log.warning("QR generate failed: %s", e)
        return None


@app.on_callback_query(filters.regex(r"^pm:upi:\d+$"))
async def pm_upi(client, cq):
    uid = cq.from_user.id
    user = await db.get_user(uid) or {}
    lang = user.get("lang", "hi")
    days = int(cq.data.split(":")[2])
    if days not in config.PLANS:
        return await cq.answer(t(lang, "pm_no_plan"), show_alert=True)
    if not config.UPI_ID:
        return await cq.answer(t(lang, "pm_upi_off"), show_alert=True)
    if await db.has_pending(uid):
        return await cq.answer(t(lang, "pm_wait"), show_alert=True)
    await cq.answer()

    amount, _, pct, code = await effective_prices(user, days)
    original = config.PLANS[days]["upi"]
    await db.replace_awaiting(uid, days, amount, coupon=code, original=original)
    disc = f" (<s>₹{original}</s>, {pct}% off)" if pct else ""
    caption = t(lang, "pm_upi_caption", days=days, amount=amount, disc=disc,
                upi=escape(config.UPI_ID), h=config.AWAITING_EXPIRE_HOURS)
    qr = _make_qr(amount)
    chat_id = cq.message.chat.id
    if qr:
        await client.send_photo(chat_id, qr, caption=caption)
    else:
        await client.send_message(chat_id, caption)


async def send_review_card(client, pay, to_ids=None):
    """UPI payment ka screenshot sab admins ko Approve/Reject buttons ke saath."""
    user = await db.get_user(pay["user_id"]) or {}
    uname = f"@{user['username']}" if user.get("username") else "-"
    extra = f"\n🎟 Coupon: {pay['coupon']}" if pay.get("coupon") else ""
    caption = (
        "💰 <b>Naya UPI payment</b>\n"
        f"👤 {escape(user.get('first_name') or '-')} ({uname}) • <code>{pay['user_id']}</code>\n"
        f"📦 {pay['plan_days']} din • ₹{pay['amount']}{extra}\n"
        f"🆔 <code>{pay['_id']}</code>"
    )
    markup = M([[
        B("✅ Approve", callback_data=f"pa:{pay['_id']}"),
        B("❌ Reject", callback_data=f"pr:{pay['_id']}"),
    ]])
    fid = pay.get("screenshot_file_id")
    if not fid:
        return caption
    for aid in (to_ids or state.admin_ids()):
        try:
            if pay.get("is_photo", True):
                await client.send_photo(aid, fid, caption=caption, reply_markup=markup)
            else:
                await client.send_document(aid, fid, caption=caption, reply_markup=markup)
        except Exception as e:
            log.warning("review card to %s failed: %s", aid, e)
    return caption


@app.on_message(filters.private & (filters.photo | filters.document) & ~filters.regex(r"^/"))
async def on_screenshot(client, message):
    is_photo = bool(message.photo)
    media = message.photo if is_photo else message.document
    if not is_photo and not (getattr(media, "mime_type", "") or "").startswith("image/"):
        return
    uid = message.from_user.id
    user = await db.get_user(uid) or {}
    lang = user.get("lang", "hi")
    pay = await db.get_awaiting(uid)
    if not pay:
        return await message.reply_text(t(lang, "pm_no_awaiting"))
    if await db.screenshot_used(media.file_unique_id):
        return await message.reply_text(t(lang, "pm_dup"))
    updated = await db.submit_screenshot(pay["_id"], media.file_unique_id, media.file_id, is_photo)
    if not updated:
        return await message.reply_text(t(lang, "pm_err"))
    await message.reply_text(t(lang, "pm_shot_ok"))
    try:
        caption = await send_review_card(client, updated)
        await log_event(client, "📥 " + caption)
    except Exception as e:
        log.exception("review card failed")
        await notify_admin(client, f"⚠️ Payment review card nahi ja paya: {e}", key="reviewcard")


def _receipt(lang, doc, until, amount_text, method):
    coupon = ""
    if doc.get("coupon"):
        pct = 0
        if doc.get("original_amount"):
            pct = round(100 - doc["amount"] * 100 / doc["original_amount"])
        coupon = t(lang, "receipt_coupon", code=doc["coupon"], pct=pct)
    return t(lang, "receipt", id=str(doc["_id"])[-8:].upper(), days=doc["plan_days"],
             amount=amount_text, coupon=coupon, method=method,
             date=f"{utcnow():%d-%m-%Y %H:%M}", until=f"{until:%d-%m-%Y %H:%M}")


@app.on_callback_query(filters.regex(r"^p[ar]:"))
async def on_review(client, cq):
    if not state.is_admin(cq.from_user.id):
        return await cq.answer("Not allowed", show_alert=True)
    action, pid = cq.data.split(":", 1)
    approve = action == "pa"
    doc = await db.transition_payment(pid, "pending", "approved" if approve else "rejected")
    if not doc:
        return await cq.answer("Ye payment pehle hi process ho chuki hai.", show_alert=True)

    uid = doc["user_id"]
    user = await db.get_user(uid) or {}
    lang = user.get("lang", "hi")
    if approve:
        until = await db.add_premium(uid, doc["plan_days"])
        if doc.get("coupon"):
            await db.consume_coupon(doc["coupon"], uid)
            await db.set_active_coupon(uid, None)
        user_msg = _receipt(lang, doc, until, f"₹{doc['amount']}", "UPI")
        verdict = f"✅ APPROVED by {cq.from_user.id}"
        await log_event(client, f"✅ UPI approve: <code>{uid}</code> • {doc['plan_days']} din • ₹{doc['amount']}")
    else:
        user_msg = t(lang, "rejected")
        verdict = f"❌ REJECTED by {cq.from_user.id}"
        await log_event(client, f"❌ UPI reject: <code>{uid}</code> • ₹{doc['amount']}")
    try:
        await client.send_message(uid, user_msg)
    except Exception:
        verdict += " (user ko message nahi gaya)"

    old = cq.message.caption.html if cq.message.caption else ""
    try:
        await cq.message.edit_caption(f"{old}\n\n<b>{verdict}</b>", reply_markup=None)
    except Exception:
        pass
    await cq.answer(verdict[:190])


# ------------------------------------------------------------------ Stars
@app.on_callback_query(filters.regex(r"^pm:stars:\d+$"))
async def pm_stars(client, cq):
    uid = cq.from_user.id
    user = await db.get_user(uid) or {}
    lang = user.get("lang", "hi")
    days = int(cq.data.split(":")[2])
    if days not in config.PLANS:
        return await cq.answer(t(lang, "pm_no_plan"), show_alert=True)
    if LabeledPrice is None or not hasattr(client, "send_invoice"):
        return await cq.answer(t(lang, "pm_stars_off"), show_alert=True)
    await cq.answer()
    _, stars, _, code = await effective_prices(user, days)
    try:
        await client.send_invoice(
            chat_id=cq.message.chat.id,
            title=f"Premium {days} {t(lang, 'prem_days')}",
            description=t(lang, "pm_invoice_desc", days=days),
            payload=f"stars:{uid}:{days}:{code or ''}",
            currency="XTR",
            prices=[LabeledPrice(label=f"Premium {days}", amount=stars)],
            provider_token="",
        )
    except Exception as e:
        log.exception("send_invoice failed")
        await client.send_message(cq.message.chat.id, t(lang, "pm_invoice_fail"))
        await notify_admin(client, f"⚠️ Stars invoice error: {escape(str(e)[:300])}", key="stars_invoice")


async def invoice_is_current(query) -> bool:
    """Purana invoice (price/plan badalne se pehle ka) pay na ho. Check na ho paye to rokte nahi."""
    try:
        payload = getattr(query, "invoice_payload", None) or getattr(query, "payload", None) or ""
        amount = getattr(query, "total_amount", None)
        parts = str(payload).split(":")
        if len(parts) != 4 or parts[0] != "stars" or amount is None:
            return True
        days = int(parts[2])
        if days not in config.PLANS:
            return False
        user = await db.get_user(int(parts[1])) or {"_id": int(parts[1])}
        _, stars, _, _ = await effective_prices(user, days)
        return amount == stars
    except Exception:
        log.exception("invoice check failed")
        return True


if hasattr(app, "on_pre_checkout_query"):
    @app.on_pre_checkout_query()
    async def on_pre_checkout(client, query):
        try:
            if await invoice_is_current(query):
                await query.answer(success=True)
            else:
                await query.answer(success=False, error_message="Price badal gaya. /premium se naya invoice lo.")
        except Exception as e:
            log.warning("pre_checkout answer failed: %s", e)

if hasattr(filters, "successful_payment"):
    @app.on_message(filters.successful_payment)
    async def on_paid(client, message):
        sp = message.successful_payment
        parts = (getattr(sp, "invoice_payload", "") or "").split(":")
        uid = message.from_user.id
        if not (len(parts) == 4 and parts[0] == "stars" and parts[1] == str(uid) and parts[2].isdigit()):
            return
        days = int(parts[2])
        code = parts[3] or None
        charge = getattr(sp, "telegram_payment_charge_id", None)
        if charge and await db.stars_charge_exists(charge):
            return
        user = await db.get_user(uid) or {}
        lang = user.get("lang", "hi")
        until = await db.add_premium(uid, days)
        stars = getattr(sp, "total_amount", 0)
        original = config.PLANS.get(days, {}).get("stars")
        doc = await db.create_payment(uid, "stars", days, stars, "approved", currency="XTR",
                                      charge_id=charge, coupon=code, original_amount=original)
        if code:
            await db.consume_coupon(code, uid)
            await db.set_active_coupon(uid, None)
        await message.reply_text(_receipt(lang, doc, until, f"{stars}⭐", "Telegram Stars"))
        await notify_admin(client, f"⭐ Stars payment: <code>{uid}</code> • {days} din • {stars}⭐",
                           key=f"stars:{charge}", cooldown=0)
        await log_event(client, f"⭐ Stars payment: <code>{uid}</code> • {days} din • {stars}⭐")
