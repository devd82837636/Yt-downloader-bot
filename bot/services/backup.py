"""
Database backup aur restore.
Restore ke safety rules:
  * poori file pehle check hoti hai; ek bhi galti ho to kuch nahi likha jata
  * restore kabhi koi record delete nahi karta
  * payments aur coupon_uses sirf jude jate hain, badle nahi jate (double approve / reuse na ho)
  * overwrite bhi premium kam nahi karta, ban nahi hatata, used codes ko wapas fresh nahi karta
  * sudo admins aur maintenance state restore nahi hoti
"""
import gzip
import os
import tempfile
from datetime import datetime

from bson import ObjectId, json_util

from bot import database as db
from bot.utils.helpers import utcnow

COLLECTIONS = ("users", "payments", "fsub_channels", "settings", "codes", "coupons",
               "coupon_uses", "daily")
# unique pehchan (inke alawa sab _id se)
KEYS = {"fsub_channels": ("chat_id",), "codes": ("code",), "coupons": ("code",),
        "coupon_uses": ("code", "user_id")}
INSERT_ONLY = {"payments", "coupon_uses"}
SKIP_SETTINGS = {"_id", "sudo", "maintenance", "maintenance_msg", "last_daily", "last_backup"}
MAX_FILE = 20 * 1024 * 1024
MAX_UNPACKED = 100 * 1024 * 1024


class BadBackup(Exception):
    pass


async def make_backup(tag: str = "backup"):
    """(path, counts). File bhejne ke baad remove_backup() chalao."""
    data = await db.export_all()
    path = os.path.join(tempfile.mkdtemp(prefix="bk_"), f"{tag}_{datetime.now():%Y%m%d_%H%M%S}.json.gz")
    raw = json_util.dumps(data).encode("utf-8")
    with gzip.open(path, "wb") as f:
        f.write(raw)
    counts = ", ".join(f"{k}: {len(v)}" for k, v in data.items())
    if os.path.getsize(path) > MAX_FILE or len(raw) > MAX_UNPACKED:
        counts += "\n⚠️ Ye file /restore ki size limit se badi hai. Developer se limit badhwao."
    return path, counts


def remove_backup(path: str):
    try:
        os.remove(path)
        os.rmdir(os.path.dirname(path))
    except OSError:
        pass


# ------------------------------------------------------------------ check
def _no_operators(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if str(k).startswith("$") or "." in str(k):
                raise BadBackup(f"Galat field naam: {str(k)[:30]}")
            _no_operators(v)
    elif isinstance(node, list):
        for v in node:
            _no_operators(v)


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _text(v):
    return isinstance(v, str) and bool(v)


RULES = {
    "users": {"_id": _int},
    "payments": {"user_id": _int, "status": _text, "method": _text},
    "fsub_channels": {"chat_id": _int, "mode": _text},
    "settings": {"_id": lambda v: v == "bot"},
    "codes": {"code": _text, "days": _int, "max_uses": _int, "used_by": lambda v: isinstance(v, list)},
    "coupons": {"code": _text, "percent": lambda v: _int(v) and 1 <= v <= 100, "max_uses": _int},
    "coupon_uses": {"code": _text, "user_id": _int},
    "daily": {"_id": _text},
}


def key_of(name: str, doc: dict):
    return tuple(doc.get(k) for k in KEYS.get(name, ("_id",)))


def validate(data) -> dict:
    if not isinstance(data, dict) or "users" not in data:
        raise BadBackup("Ye is bot ki backup file nahi lagti (users nahi mile)")
    unknown = set(data) - set(COLLECTIONS)
    if unknown:
        raise BadBackup(f"Anjaan hissa file me: {', '.join(sorted(map(str, unknown)))[:80]}")
    for name, docs in data.items():
        if not isinstance(docs, list):
            raise BadBackup(f"{name}: list honi chahiye")
        seen = set()
        for i, doc in enumerate(docs, 1):
            if not isinstance(doc, dict) or not isinstance(doc.get("_id"), (int, str, ObjectId)):
                raise BadBackup(f"{name} #{i}: record kharab hai")
            _no_operators(doc)
            for field, ok in RULES[name].items():
                if not ok(doc.get(field)):
                    raise BadBackup(f"{name} #{i}: '{field}' galat hai")
            for field in ("premium_until", "ban_until", "joined") if name == "users" else ():
                if not isinstance(doc.get(field, datetime.min), datetime):
                    raise BadBackup(f"users #{i}: {field} date nahi hai")
            if name == "settings":
                off = doc.get("disabled_platforms", [])
                if not isinstance(off, list) or not all(isinstance(x, str) for x in off):
                    raise BadBackup("settings: disabled_platforms galat hai")
            k = key_of(name, doc)
            if k in seen:
                raise BadBackup(f"{name} #{i}: duplicate record")
            seen.add(k)
    return data


def load(path: str) -> dict:
    if os.path.getsize(path) > MAX_FILE:
        raise BadBackup("File 20 MB se badi hai")
    try:
        with gzip.open(path, "rb") as f:
            raw = f.read(MAX_UNPACKED + 1)
        if len(raw) > MAX_UNPACKED:
            raise BadBackup("File khulne par bahut badi hai")
        opts = json_util.JSONOptions(tz_aware=False)  # bot naive UTC dates use karta hai
        data = json_util.loads(raw.decode("utf-8"), json_options=opts)
    except BadBackup:
        raise
    except Exception as e:
        raise BadBackup(f"File padhi nahi gayi ({type(e).__name__})")
    return validate(data)


# ---------------------------------------------------------------- restore
async def _existing(name: str) -> dict:
    """{pehchan: _id} -- DB me jo pehle se hai."""
    fields = {k: 1 for k in KEYS.get(name, ("_id",))}
    return {key_of(name, d): d["_id"] async for d in db.db[name].find({}, fields)}


async def preview(data: dict) -> str:
    lines = []
    for name in COLLECTIONS:
        docs = data.get(name) or []
        if not docs:
            continue
        have = await _existing(name)
        new = sum(1 for d in docs if key_of(name, d) not in have)
        lines.append(f"• <b>{name}</b>: {len(docs)} file me • {new} naye • {len(docs) - new} pehle se")
    return "\n".join(lines) or "File khali hai."


BAN_FIELDS = ("banned", "ban_until", "ban_reason")
PREMIUM_FLAGS = ("reminded_2d", "reminded_1h", "expired_notified")


def overwrite_update(name: str, old: dict, new: dict) -> dict:
    """
    Atomic update (beech me payment/ban ho to bhi mite nahi):
    premium aur coupon count sirf badhte hain, used codes jude rehte hain, ban kabhi nahi hatta.
    """
    fields = {k: v for k, v in new.items() if k != "_id"}
    update = {}
    if name == "users":
        until = fields.pop("premium_until", None)
        if until:
            update["$max"] = {"premium_until": until}
        # reminder flags usi ke, jiska premium time chalega
        if not until or (old.get("premium_until") and old["premium_until"] >= until):
            for k in PREMIUM_FLAGS:
                fields.pop(k, None)
        if not new.get("banned") or old.get("banned"):
            for k in BAN_FIELDS:
                fields.pop(k, None)
    elif name == "codes":
        used = fields.pop("used_by", None)
        if used:
            update["$addToSet"] = {"used_by": {"$each": used}}
    elif name == "coupons":
        used = fields.pop("used", None)
        if used is not None:
            update["$max"] = {"used": used}
    if fields:
        update["$set"] = fields
    return update


async def _bring_back_premium(coll, doc) -> bool:
    """
    Data udne ke baad user dobara /start kare to naya khali record banta hai. Uska chalu premium wapas do.
    Admin ne jiska premium hataya (expired_notified) ya jiska khud khatam hua, use nahi chhedte.
    """
    until = doc.get("premium_until")
    if not until or until <= utcnow():
        return False
    res = await coll.update_one(
        {"_id": doc["_id"], "premium_until": {"$exists": False}, "expired_notified": {"$ne": True}},
        {"$set": {"premium_until": until, **{k: doc[k] for k in PREMIUM_FLAGS if k in doc}}})
    return res.modified_count > 0


async def _restore_settings(docs, overwrite: bool):
    if not docs:
        return 0, 0
    current = await db.get_settings()
    fields = {k: v for k, v in docs[0].items()
              if k not in SKIP_SETTINGS and (overwrite or k not in current)}
    if not fields:
        return 0, 0
    await db.update_settings(**fields)
    return (0, 1) if current else (1, 0)


async def restore(data: dict, overwrite: bool = False) -> dict:
    """{naam: (jode, badle, fail)}"""
    result = {}
    for name in COLLECTIONS:
        docs = data.get(name) or []
        if name == "settings":
            result[name] = (*await _restore_settings(docs, overwrite), 0)
            continue
        coll = db.db[name]
        have = await _existing(name)
        added = changed = failed = 0
        for doc in docs:
            k = key_of(name, doc)
            try:
                if k not in have:
                    flt = dict(zip(KEYS.get(name, ("_id",)), k))
                    res = await coll.update_one(flt, {"$setOnInsert": doc}, upsert=True)
                    added += 1 if res.upserted_id is not None else 0
                elif overwrite and name not in INSERT_ONLY:
                    old = await coll.find_one({"_id": have[k]})
                    update = overwrite_update(name, old, doc)
                    if update:
                        await coll.update_one({"_id": have[k]}, update)
                        changed += 1
                elif name == "users" and await _bring_back_premium(coll, doc):
                    changed += 1
            except Exception:
                failed += 1
        result[name] = (added, changed, failed)
    return result
