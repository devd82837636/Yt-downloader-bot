import logging
import time

from bot import config
from bot.utils.tg import send_nopreview

log = logging.getLogger(__name__)
_last = {}


async def notify_admin(client, text: str, key: str = None, cooldown: int = 600):
    """Admin ko Telegram pe alert (same alert 10 min me ek hi baar)."""
    if not config.ADMIN_ID:
        return
    k = key or text[:80]
    now = time.time()
    if now - _last.get(k, 0) < cooldown:
        return
    _last[k] = now
    try:
        await send_nopreview(client, config.ADMIN_ID, text[:4000])
    except Exception as e:
        log.warning("notify_admin failed: %s", e)
