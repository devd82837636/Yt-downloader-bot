"""Cookies expire hone ka alert: lagatar login/bot-check errors par admin ko batao."""
import os
import time

from bot import config
from bot.utils.notify import notify_admin

FAILS = {}


async def record_fail(client, platform: str):
    FAILS[platform] = FAILS.get(platform, 0) + 1
    n = FAILS[platform]
    if n >= config.AUTH_FAIL_THRESHOLD:
        await notify_admin(
            client,
            f"🍪 <b>Cookies check karo!</b>\n{platform} par lagatar <b>{n}</b> baar login/bot-check error aaya. "
            "Shayad cookies expire ho gayi hain, nayi cookies.txt Render me daalo.",
            key=f"cookies:{platform}", cooldown=6 * 3600,
        )


def record_ok(platform: str):
    FAILS[platform] = 0


def cookie_age_days():
    path = config.COOKIES_PATH
    if path and os.path.isfile(path):
        return (time.time() - os.path.getmtime(path)) / 86400
    return None
