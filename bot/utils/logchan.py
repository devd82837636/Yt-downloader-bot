import logging

from bot import config
from bot.utils.tg import send_nopreview

log = logging.getLogger(__name__)


async def log_event(client, text: str):
    """Private log channel me event bhejo (LOG_CHANNEL set ho tabhi)."""
    if not config.LOG_CHANNEL:
        return
    try:
        await send_nopreview(client, config.LOG_CHANNEL, text[:4000])
    except Exception as e:
        log.warning("log_event failed: %s", e)
