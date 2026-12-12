import logging

from bot import config

log = logging.getLogger(__name__)


async def log_event(client, text: str):
    """Private log channel me event bhejo (LOG_CHANNEL set ho tabhi)."""
    if not config.LOG_CHANNEL:
        return
    try:
        await client.send_message(config.LOG_CHANNEL, text[:4000], disable_web_page_preview=True)
    except Exception as e:
        log.warning("log_event failed: %s", e)
