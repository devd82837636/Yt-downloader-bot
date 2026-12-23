import asyncio
import logging
import shutil

from aiohttp import web
from pyrogram import idle
from pyrogram.types import BotCommand

from bot import config, database, state
from bot.client import app
from bot.menu import USER_COMMANDS
from bot.services import broadcaster
from bot.services import pricing
from bot.services.cleanup import cleanup_all, prepare_cookies
from bot.services.jobs import worker
from bot.services.scheduler import scheduler_loop

# handlers import karna zaroori hai (decorators yahin register hote hain)
from bot.handlers import (admin, broadcast, download, fsub, menu_buttons, panel,  # noqa: F401
                          platforms, premium, restore, start, user_features, users_admin)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s: %(message)s")
log = logging.getLogger("main")


async def start_health_server():
    """Render ko open port chahiye + UptimeRobot isi URL ko ping karega."""

    async def ok(_):
        return web.Response(text="Bot is running")

    server = web.Application()
    server.router.add_get("/", ok)
    runner = web.AppRunner(server)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", config.PORT).start()


async def load_settings():
    s = await database.get_settings()
    state.maintenance = bool(s.get("maintenance"))
    state.maintenance_msg = s.get("maintenance_msg", "")
    state.sudo = set(s.get("sudo", []))
    state.disabled = set(s.get("disabled_platforms", []))
    pricing.apply(s.get("overrides"))


async def main():
    state.init()
    cleanup_all()
    prepare_cookies()
    await database.init_indexes()
    await load_settings()
    await start_health_server()
    await app.start()

    me = await app.get_me()
    state.bot_username = me.username or ""
    try:
        await app.set_bot_commands(USER_COMMANDS)
    except Exception as e:
        log.warning("set_bot_commands failed: %s", e)
    for aid in state.admin_ids():
        await admin.apply_admin_menu(app, aid, USER_COMMANDS)

    for _ in range(config.MAX_CONCURRENT_DOWNLOADS):
        state.spawn(worker(app))
    sched = asyncio.create_task(scheduler_loop(app))
    state.spawn(broadcaster.loop(app))
    log.info("Bot started as @%s", state.bot_username)
    log.info("Version %s | Admin IDs: %s", config.BOT_VERSION, sorted(state.admin_ids()))
    if shutil.which("deno"):
        log.info("JS runtime (deno) mil gaya: YouTube formats poore chalenge")
    else:
        log.warning("Deno NAHI mila! YouTube ke kuch formats/quality kaam nahi karenge. Dockerfile check karo.")
    if not config.ADMIN_ID:
        log.warning("ADMIN_ID set nahi hai! Admin commands kaam nahi karenge.")
    await idle()
    sched.cancel()
    await app.stop()


if __name__ == "__main__":
    asyncio.run(main())
