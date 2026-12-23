"""Premium price aur Free limits jo owner bot se badal sakta hai (DB settings.overrides)."""
import copy

from bot import config
from bot import database as db

DEFAULT_PLANS = copy.deepcopy(config.PLANS)
DEFAULT_FREE = dict(config.FREE)
QUALITIES = (360, 480, 720, 1080, 1440, 2160)
MAX_PLANS = 8
# naam -> (FREE ki key, min, max)
LIMITS = {"size": ("max_size", 1, 2000), "quality": ("max_height", 360, 2160),
          "yt": ("yt_per_day", 0, 1000), "other": ("other_per_day", 0, 1000)}


def _num(v, lo, hi):
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def valid_value(name: str, value) -> bool:
    if name == "quality":
        return value in QUALITIES
    _, lo, hi = LIMITS[name]
    return _num(value, lo, hi)


def valid_plan(days, upi, stars) -> bool:
    return _num(days, 1, 3650) and _num(upi, 1, 100000) and _num(stars, 1, 100000)


def size_label(mb: int) -> str:
    return f"{mb / 1000:g} GB" if mb >= 1000 else f"{mb} MB"


def apply(overrides):
    """config.PLANS / config.FREE ko naye dict se badlo. Galat values chhod di jati hain."""
    overrides = overrides if isinstance(overrides, dict) else {}
    plans = {}
    raw = overrides.get("plans")
    for days, price in (raw.items() if isinstance(raw, dict) else ()):
        try:
            d, upi, stars = int(days), price["upi"], price["stars"]
        except (ValueError, KeyError, TypeError):
            continue
        if valid_plan(d, upi, stars):
            plans[d] = {"upi": upi, "stars": stars}
    config.PLANS = plans or copy.deepcopy(DEFAULT_PLANS)

    free = dict(DEFAULT_FREE)
    raw = overrides.get("free")
    for name, value in (raw.items() if isinstance(raw, dict) else ()):
        if name not in LIMITS or not valid_value(name, value):
            continue
        if name == "size":
            free["max_size"], free["size_label"] = value * config.MB, size_label(value)
        else:
            free[LIMITS[name][0]] = value
    config.FREE = free


async def _current() -> dict:
    return dict((await db.get_settings()).get("overrides") or {})


async def _save(overrides: dict):
    await db.update_settings(overrides=overrides)
    apply(overrides)


def _plans_doc() -> dict:
    return {str(d): dict(p) for d, p in config.PLANS.items()}


async def set_plan(days: int, upi: int, stars: int) -> bool:
    if not valid_plan(days, upi, stars) or (days not in config.PLANS and len(config.PLANS) >= MAX_PLANS):
        return False
    o = await _current()
    o["plans"] = {**_plans_doc(), str(days): {"upi": upi, "stars": stars}}
    await _save(o)
    return True


async def delete_plan(days: int) -> bool:
    if days not in config.PLANS or len(config.PLANS) == 1:
        return False
    o = await _current()
    o["plans"] = {k: v for k, v in _plans_doc().items() if k != str(days)}
    await _save(o)
    return True


async def set_limit(name: str, value: int) -> bool:
    if name not in LIMITS or not valid_value(name, value):
        return False
    o = await _current()
    o["free"] = {**(o.get("free") or {}), name: value}
    await _save(o)
    return True


async def reset():
    await _save({})


def summary() -> str:
    f = config.FREE
    plans = "\n".join(f"• {d} din — ₹{p['upi']} / {p['stars']}⭐" for d, p in sorted(config.PLANS.items()))
    return ("💰 <b>Price aur limits</b>\n\n<b>Premium plans</b>\n" + plans +
            f"\n\n<b>Free plan</b>\n• File size: {f['size_label']}\n• Quality: {f['max_height']}p\n"
            f"• YouTube roz: {f['yt_per_day']}\n• Dusre platform roz: {f['other_per_day']}\n\n"
            "<b>Badalne ke liye (sirf owner)</b>\n"
            "<code>/setplan 30 99 250</code> — din, ₹, stars\n<code>/delplan 90</code>\n"
            "<code>/setlimit size 500</code> — MB (max 2000)\n<code>/setlimit quality 1080</code>\n"
            "<code>/setlimit yt 3</code> • <code>/setlimit other 10</code>\n<code>/resetlimits</code> — default wapas")
