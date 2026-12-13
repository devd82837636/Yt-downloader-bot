import asyncio
import logging

from aiohttp import web
from pyrogram import idle
from pyrogram.types import BotCommand

from bot import config, database, state
from bot.client import app
from bot.services.cleanup import cleanup_all, prepare_cookies
from bot.services.jobs import worker
from bot.services.scheduler import scheduler_loop

# handlers import karna zaroori hai (decorators yahin register hote hain)
from bot.handlers import admin, download, fsub, premium, start, user_features  # noqa: F401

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
        await app.set_bot_commands([
            BotCommand("start", "Start / शुरू"),
            BotCommand("myplan", "My plan & limit"),
            BotCommand("premium", "Premium plans"),
            BotCommand("settings", "Settings"),
            BotCommand("history", "Recent downloads"),
            BotCommand("referral", "Invite & earn Premium"),
            BotCommand("redeem", "Redeem code"),
            BotCommand("coupon", "Apply coupon"),
            BotCommand("help", "Help"),
            BotCommand("terms", "Terms of use"),
            BotCommand("privacy", "Privacy"),
            BotCommand("report", "Report / feedback"),
        ])
    except Exception as e:
        log.warning("set_bot_commands failed: %s", e)

    for _ in range(config.MAX_CONCURRENT_DOWNLOADS):
        state.spawn(worker(app))
    sched = asyncio.create_task(scheduler_loop(app))
    log.info("Bot started as @%s", state.bot_username)
    log.info("Admin IDs: %s", sorted(state.admin_ids()))
    if not config.ADMIN_ID:
        log.warning("ADMIN_ID set nahi hai! Admin commands kaam nahi karenge.")
    await idle()
    sched.cancel()
    await app.stop()


if __name__ == "__main__":
    asyncio.run(main())
