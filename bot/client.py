from pyrogram import Client, enums

from bot import config

app = Client(
    "downloader_bot",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    bot_token=config.BOT_TOKEN,
    parse_mode=enums.ParseMode.HTML,
    in_memory=True,   # Render ki disk temporary hai, session file nahi banegi
    workers=16,       # lambe kaam background tasks me hain, phir bhi safe side
)
