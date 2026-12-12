from bot import config, state
from bot.database import is_premium


def is_prem(user) -> bool:
    """Premium user ya admin (admins ko Premium jaisi sab suvidha)."""
    return bool(user) and (is_premium(user) or state.is_admin(user["_id"]))


def get_limits(user) -> dict:
    return config.PREMIUM if is_prem(user) else config.FREE


def remaining(user):
    """(yt_left, other_left) -- None ka matlab unlimited."""
    lim = get_limits(user)
    yt = None if lim["yt_per_day"] is None else max(lim["yt_per_day"] - user.get("yt_count", 0), 0)
    other = None if lim["other_per_day"] is None else max(lim["other_per_day"] - user.get("other_count", 0), 0)
    return yt, other


def check_quota(user, is_yt: bool):
    """(ok, i18n_key, cap). Free user ki daily limit check."""
    lim = get_limits(user)
    cap = lim["yt_per_day"] if is_yt else lim["other_per_day"]
    if cap is None:
        return True, None, None
    used = user.get("yt_count" if is_yt else "other_count", 0)
    if used >= cap:
        return False, ("quota_yt" if is_yt else "quota_other"), cap
    return True, None, cap
