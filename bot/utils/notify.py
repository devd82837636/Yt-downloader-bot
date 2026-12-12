import logging
import time

from bot import config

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
        await client.send_message(config.ADMIN_ID, text[:4000], disable_web_page_preview=True)
    except Exception as e:
        log.warning("notify_admin failed: %s", e)
