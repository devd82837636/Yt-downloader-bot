"""Telegram ke '/' menu me dikhne wale commands."""
from pyrogram.types import BotCommand

USER_COMMANDS = [
    BotCommand("start", "Start / शुरू"),
    BotCommand("myplan", "My plan & limit"),
    BotCommand("premium", "Premium plans"),
    BotCommand("settings", "Settings"),
    BotCommand("history", "Recent downloads"),
    BotCommand("referral", "Invite & earn Premium"),
    BotCommand("redeem", "Redeem code"),
    BotCommand("coupon", "Apply coupon"),
    BotCommand("supported", "Supported websites"),
    BotCommand("help", "Help"),
    BotCommand("terms", "Terms of use"),
    BotCommand("privacy", "Privacy"),
    BotCommand("report", "Report / feedback"),
]
