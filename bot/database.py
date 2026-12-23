import re
import secrets
from datetime import timedelta

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ReturnDocument

from bot import config
from bot.utils.helpers import today_ist, utcnow

_client = AsyncIOMotorClient(config.MONGO_URI)
db = _client[config.DB_NAME]
users = db["users"]
payments = db["payments"]
fsub_channels = db["fsub_channels"]
join_requests = db["join_requests"]
cache_col = db["cache"]
settings_col = db["settings"]
history_col = db["history"]
daily_col = db["daily"]
codes_col = db["codes"]
coupons_col = db["coupons"]
coupon_uses = db["coupon_uses"]
broadcasts = db["broadcasts"]


async def init_indexes():
    await users.create_index("premium_until")
    await payments.create_index([("user_id", 1), ("status", 1)])
    await join_requests.create_index([("user_id", 1), ("chat_id", 1)], unique=True)
    await cache_col.create_index("key", unique=True)
    await fsub_channels.create_index("chat_id", unique=True)
    await history_col.create_index([("user_id", 1), ("time", -1)])
    await codes_col.create_index("code", unique=True)
    await coupons_col.create_index("code", unique=True)
    await coupon_uses.create_index([("code", 1), ("user_id", 1)], unique=True)


# ------------------------------------------------------------------ users
def _insert_defaults(skip=()) -> dict:
    """Sirf pehli baar user banne par set hone wali fields."""
    d = {
        "joined": utcnow(),
        "yt_count": 0,
        "other_count": 0,
        "last_reset": today_ist(),
        "banned": False,
        "lang": "hi",
        "pref_mode": "ask",
        "pref_quality": 0,
        "caption_on": True,
        "ref_count": 0,
    }
    return {k: v for k, v in d.items() if k not in skip}


async def upsert_user(user_id: int, username, first_name) -> bool:
    """User banao/update karo. True = ye user pehli baar bana."""
    res = await users.update_one(
        {"_id": user_id},
        {
            "$set": {"username": username, "first_name": first_name},
            "$setOnInsert": _insert_defaults(),
        },
        upsert=True,
    )
    return res.upserted_id is not None


async def get_user(user_id: int):
    return await users.find_one({"_id": user_id})


async def get_user_fresh(user_id: int):
    """User laata hai; naya din shuru hua ho to daily counters reset."""
    user = await users.find_one({"_id": user_id})
    today = today_ist()
    if user and user.get("last_reset") != today:
        reset = {"yt_count": 0, "other_count": 0, "last_reset": today}
        await users.update_one({"_id": user_id}, {"$set": reset})
        user.update(reset)
    return user


async def set_user_field(user_id: int, field: str, value):
    await users.update_one({"_id": user_id}, {"$set": {field: value}})


def is_premium(user) -> bool:
    until = user.get("premium_until") if user else None
    return bool(until and until > utcnow())


async def add_premium(user_id: int, days: int):
    """Premium do (active ho to extend). User DB me na ho to bhi chalega."""
    user = await users.find_one({"_id": user_id})
    base = utcnow()
    if user and user.get("premium_until") and user["premium_until"] > base:
        base = user["premium_until"]
    until = base + timedelta(days=days)
    await users.update_one(
        {"_id": user_id},
        {
            "$set": {
                "premium_until": until,
                "reminded_2d": False,
                "reminded_1h": False,
                "expired_notified": False,
            },
            "$setOnInsert": _insert_defaults(),
        },
        upsert=True,
    )
    return until


async def remove_premium(user_id: int) -> bool:
    res = await users.update_one(
        {"_id": user_id},
        {
            "$unset": {"premium_until": ""},
            "$set": {"reminded_2d": False, "reminded_1h": False, "expired_notified": True},
        },
    )
    return res.matched_count > 0


async def set_banned(user_id: int, banned: bool, until=None, reason: str = ""):
    """until None = permanent."""
    fields, unset = {"banned": banned}, {}
    for key, value in (("ban_until", until if banned else None), ("ban_reason", reason if banned else "")):
        if value:
            fields[key] = value
        else:
            unset[key] = ""
    update = {"$set": fields, "$setOnInsert": _insert_defaults(skip=("banned",))}
    if unset:
        update["$unset"] = unset
    await users.update_one({"_id": user_id}, update, upsert=True)


async def lift_expired_bans() -> list:
    """Temporary ban ka time poora -> unban. Unban hue users wapas."""
    q = {"banned": True, "ban_until": {"$lte": utcnow()}}
    done = [u async for u in users.find(q)]
    for u in done:
        await users.update_one({"_id": u["_id"], **q},
                               {"$set": {"banned": False}, "$unset": {"ban_until": "", "ban_reason": ""}})
    return done


async def set_platform(name: str, off: bool):
    op = "$addToSet" if off else "$pull"
    await settings_col.update_one({"_id": "bot"}, {op: {"disabled_platforms": name}}, upsert=True)


async def increment_usage(user_id: int, is_youtube: bool):
    field = "yt_count" if is_youtube else "other_count"
    await users.update_one({"_id": user_id}, {"$inc": {field: 1}})



async def register_referral(new_user_id: int, referrer_id: int):
    """
    Naya user referrer ke link se aaya. Referrer ka updated doc wapas (ya None).
    Ek user sirf ek hi baar kisi ka referral ban sakta hai.
    """
    if not await users.find_one({"_id": referrer_id}, {"_id": 1}):
        return None
    res = await users.update_one(
        {"_id": new_user_id, "referred_by": {"$exists": False}},
        {"$set": {"referred_by": referrer_id}},
    )
    if res.modified_count == 0:
        return None
    return await users.find_one_and_update(
        {"_id": referrer_id}, {"$inc": {"ref_count": 1}}, return_document=ReturnDocument.AFTER
    )


async def set_active_coupon(user_id: int, code):
    if code:
        await users.update_one({"_id": user_id}, {"$set": {"active_coupon": code}})
    else:
        await users.update_one({"_id": user_id}, {"$unset": {"active_coupon": ""}})


# ---------------------------------------------------------------- settings
async def get_settings() -> dict:
    return await settings_col.find_one({"_id": "bot"}) or {}


async def update_settings(**fields):
    await settings_col.update_one({"_id": "bot"}, {"$set": fields}, upsert=True)


async def add_sudo(user_id: int):
    await settings_col.update_one({"_id": "bot"}, {"$addToSet": {"sudo": user_id}}, upsert=True)


async def remove_sudo(user_id: int):
    await settings_col.update_one({"_id": "bot"}, {"$pull": {"sudo": user_id}}, upsert=True)


# ----------------------------------------------------------------- history
async def add_history(user_id, title, url, platform, mode, q):
    await history_col.insert_one({
        "user_id": user_id, "title": (title or "")[:150], "url": url,
        "platform": platform, "mode": mode, "q": q, "time": utcnow(),
    })
    old = [d["_id"] async for d in
           history_col.find({"user_id": user_id}).sort("time", -1).skip(config.HISTORY_MAX)]
    if old:
        await history_col.delete_many({"_id": {"$in": old}})


async def get_history(user_id):
    return [d async for d in
            history_col.find({"user_id": user_id}).sort("time", -1).limit(config.HISTORY_MAX)]


async def clear_history(user_id):
    await history_col.delete_many({"user_id": user_id})


# ------------------------------------------------------------ daily / stats
async def bump_daily(platform: str, mode: str):
    await daily_col.update_one(
        {"_id": today_ist()},
        {"$inc": {"downloads": 1, f"by_platform.{platform}": 1, f"by_mode.{mode}": 1}},
        upsert=True,
    )


async def get_daily(date_str: str) -> dict:
    return await daily_col.find_one({"_id": date_str}) or {}


async def get_stats():
    now = utcnow()
    total = await users.count_documents({})
    premium = await users.count_documents({"premium_until": {"$gt": now}})
    banned = await users.count_documents({"banned": True})
    pipeline = [
        {"$match": {"status": "approved"}},
        {"$group": {"_id": "$method", "total": {"$sum": "$amount"}, "count": {"$sum": 1}}},
    ]
    earnings = {d["_id"]: d async for d in payments.aggregate(pipeline)}
    return {"total": total, "premium": premium, "banned": banned, "earnings": earnings}


async def report_numbers(since):
    """Daily report ke liye: naye users, expire hone wale, pichle 24h ki kamai, pending."""
    now = utcnow()
    new_users = await users.count_documents({"joined": {"$gte": since}})
    expiring = await users.count_documents(
        {"premium_until": {"$gt": now, "$lte": now + timedelta(days=3)}})
    pipeline = [
        {"$match": {"status": "approved", "$or": [
            {"resolved": {"$gte": since}},
            {"resolved": {"$exists": False}, "created": {"$gte": since}},
        ]}},
        {"$group": {"_id": "$method", "total": {"$sum": "$amount"}, "count": {"$sum": 1}}},
    ]
    earnings = {d["_id"]: d async for d in payments.aggregate(pipeline)}
    pending = await payments.count_documents({"status": "pending"})
    return {"new_users": new_users, "expiring": expiring, "earnings": earnings, "pending": pending}


# --------------------------------------------------------------- scheduler
async def users_expired_unnotified():
    now = utcnow()
    q = {"premium_until": {"$lte": now, "$gt": now - timedelta(days=1)},
         "expired_notified": {"$ne": True}}
    return [u async for u in users.find(q)]


async def mark_expired_notified(user_id):
    await users.update_one({"_id": user_id}, {"$set": {"expired_notified": True}})


async def expire_awaiting(hours: int) -> int:
    res = await payments.delete_many({
        "status": "awaiting_screenshot",
        "created": {"$lt": utcnow() - timedelta(hours=hours)},
    })
    return res.deleted_count


async def pending_older_than(hours: int) -> int:
    return await payments.count_documents({
        "status": "pending",
        "submitted": {"$lt": utcnow() - timedelta(hours=hours)},
    })


# --------------------------------------------------------------- payments
async def create_payment(user_id, method, days, amount, status, **extra):
    doc = {
        "user_id": user_id,
        "method": method,
        "plan_days": days,
        "amount": amount,
        "status": status,
        "created": utcnow(),
        **extra,
    }
    res = await payments.insert_one(doc)
    doc["_id"] = res.inserted_id
    return doc


async def replace_awaiting(user_id, days, amount, coupon=None, original=None):
    await payments.delete_many({"user_id": user_id, "status": "awaiting_screenshot"})
    return await create_payment(
        user_id, "upi", days, amount, "awaiting_screenshot",
        currency="INR", coupon=coupon, original_amount=original,
    )


async def get_awaiting(user_id):
    return await payments.find_one(
        {"user_id": user_id, "status": "awaiting_screenshot"}, sort=[("created", -1)]
    )


async def has_pending(user_id):
    return await payments.find_one({"user_id": user_id, "status": "pending"})


async def screenshot_used(unique_id):
    return await payments.find_one(
        {"screenshot_id": unique_id, "status": {"$in": ["pending", "approved"]}}
    )


async def submit_screenshot(payment_id, unique_id, file_id, is_photo):
    return await payments.find_one_and_update(
        {"_id": payment_id, "status": "awaiting_screenshot"},
        {"$set": {
            "status": "pending",
            "screenshot_id": unique_id,
            "screenshot_file_id": file_id,
            "is_photo": is_photo,
            "submitted": utcnow(),
        }},
        return_document=ReturnDocument.AFTER,
    )


async def transition_payment(payment_id: str, from_status: str, to_status: str):
    """Atomic: sirf tab badlega jab status from_status ho (double-click safe)."""
    try:
        oid = ObjectId(payment_id)
    except Exception:
        return None
    return await payments.find_one_and_update(
        {"_id": oid, "status": from_status},
        {"$set": {"status": to_status, "resolved": utcnow()}},
        return_document=ReturnDocument.AFTER,
    )


async def list_pending(limit=10):
    return [d async for d in payments.find({"status": "pending"}).sort("created", 1).limit(limit)]


async def stars_charge_exists(charge_id) -> bool:
    return bool(await payments.find_one({"charge_id": charge_id}))


# ------------------------------------------------------------- force-sub
async def add_fsub(chat_id, title, mode, invite_link):
    await fsub_channels.update_one(
        {"chat_id": chat_id},
        {
            "$set": {"title": title, "mode": mode, "invite_link": invite_link},
            "$setOnInsert": {"added": utcnow()},
        },
        upsert=True,
    )


async def remove_fsub(chat_id) -> bool:
    res = await fsub_channels.delete_one({"chat_id": chat_id})
    return res.deleted_count > 0


async def list_fsub():
    return [c async for c in fsub_channels.find({}).sort("added", 1)]


async def is_fsub_chat(chat_id) -> bool:
    return bool(await fsub_channels.find_one({"chat_id": chat_id}))


async def save_join_request(user_id, chat_id):
    await join_requests.update_one(
        {"user_id": user_id, "chat_id": chat_id},
        {"$set": {"time": utcnow()}},
        upsert=True,
    )


async def has_join_request(user_id, chat_id) -> bool:
    return bool(await join_requests.find_one({"user_id": user_id, "chat_id": chat_id}))


# ------------------------------------------------------------------ cache
async def get_cached(key):
    return await cache_col.find_one({"key": key})


async def set_cached(key, data: dict):
    await cache_col.update_one(
        {"key": key}, {"$set": {**data, "key": key, "time": utcnow()}}, upsert=True
    )


async def delete_cached(key):
    await cache_col.delete_one({"key": key})


# ------------------------------------------------------------ redeem codes
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _new_code() -> str:
    raw = "".join(secrets.choice(_ALPHABET) for _ in range(10))
    return f"{raw[:5]}-{raw[5:]}"


async def create_codes(days: int, count: int, max_uses: int = 1):
    out = []
    for _ in range(count):
        code = _new_code()
        await codes_col.insert_one({
            "code": code, "days": days, "max_uses": max_uses,
            "used_by": [], "created": utcnow(),
        })
        out.append(code)
    return out


async def redeem_code(code: str, user_id: int):
    """Atomic redeem. Valid ho to code ka doc wapas, warna None."""
    return await codes_col.find_one_and_update(
        {
            "code": code.strip().upper(),
            "used_by": {"$ne": user_id},
            "$expr": {"$lt": [{"$size": "$used_by"}, "$max_uses"]},
        },
        {"$push": {"used_by": user_id}},
        return_document=ReturnDocument.AFTER,
    )


async def list_codes(limit=30):
    return [c async for c in codes_col.find({}).sort("created", -1).limit(limit)]


async def delete_code(code: str) -> bool:
    res = await codes_col.delete_one({"code": code.strip().upper()})
    return res.deleted_count > 0


# ---------------------------------------------------------------- coupons
async def create_coupon(code: str, percent: int, max_uses: int):
    await coupons_col.update_one(
        {"code": code},
        {"$set": {"percent": percent, "max_uses": max_uses, "active": True},
         "$setOnInsert": {"used": 0, "created": utcnow()}},
        upsert=True,
    )


async def get_coupon(code: str):
    return await coupons_col.find_one({"code": code.strip().upper()})


async def list_coupons():
    return [c async for c in coupons_col.find({}).sort("created", -1)]


async def delete_coupon(code: str) -> bool:
    res = await coupons_col.delete_one({"code": code.strip().upper()})
    return res.deleted_count > 0


async def validate_coupon(code: str, user_id: int):
    """(coupon_doc, error_key). error_key None = valid."""
    c = await get_coupon(code)
    if not c or not c.get("active", True):
        return None, "coupon_invalid"
    if c.get("used", 0) >= c.get("max_uses", 0):
        return None, "coupon_used_up"
    if await coupon_uses.find_one({"code": c["code"], "user_id": user_id}):
        return None, "coupon_already"
    return c, None


async def consume_coupon(code: str, user_id: int) -> bool:
    """Payment poori hone par coupon use mark karo."""
    try:
        await coupon_uses.insert_one({"code": code, "user_id": user_id, "time": utcnow()})
    except Exception:
        return False  # pehle hi use ho chuka
    await coupons_col.update_one({"code": code}, {"$inc": {"used": 1}})
    return True


# ----------------------------------------------------------------- backup
async def export_all() -> dict:
    out = {}
    for name in ("users", "payments", "fsub_channels", "settings", "codes", "coupons",
                 "coupon_uses", "daily"):
        out[name] = [d async for d in db[name].find({})]
    return out


# ------------------------------------------------------------ user search
async def find_users(query: str, limit: int = 10) -> list:
    q = (query or "").strip().lstrip("@")
    if not q:
        return []
    if q.isdigit():
        user = await users.find_one({"_id": int(q)})
        return [user] if user else []
    exact = {"$regex": f"^{re.escape(q)}$", "$options": "i"}
    user = await users.find_one({"username": exact})
    if user:
        return [user]
    part = {"$regex": re.escape(q[:40]), "$options": "i"}
    cur = users.find({"$or": [{"username": part}, {"first_name": part}]}).limit(limit)
    return [u async for u in cur]


# -------------------------------------------------------------- broadcast
async def add_broadcast(doc: dict):
    await broadcasts.insert_one(doc)


async def get_broadcast(bid: str):
    return await broadcasts.find_one({"_id": bid})


async def move_broadcast(bid: str, from_status: tuple, fields: dict):
    """Atomic: sirf tab badle jab status from_status me ho."""
    return await broadcasts.find_one_and_update(
        {"_id": bid, "status": {"$in": list(from_status)}}, {"$set": fields},
        return_document=ReturnDocument.AFTER)


async def claim_due_broadcast():
    return await broadcasts.find_one_and_update(
        {"status": "scheduled", "at": {"$lte": utcnow()}}, {"$set": {"status": "sending"}},
        return_document=ReturnDocument.AFTER)


async def interrupt_broadcasts() -> list:
    q = {"status": {"$in": ["sending", "cancelling"]}}
    docs = [d async for d in broadcasts.find(q)]
    if docs:
        await broadcasts.update_many(q, {"$set": {"status": "interrupted"}})
    return docs


async def open_broadcasts() -> list:
    cur = broadcasts.find({"status": {"$in": ["scheduled", "sending"]}}).sort("at", 1).limit(10)
    return [d async for d in cur]


async def broadcast_ids(target: str) -> list:
    q = {"banned": {"$ne": True}}
    if target == "premium":
        q["premium_until"] = {"$gt": utcnow()}
    elif target == "free":
        q["$or"] = [{"premium_until": {"$exists": False}}, {"premium_until": {"$lte": utcnow()}}]
    return [u["_id"] async for u in users.find(q, {"_id": 1})]
