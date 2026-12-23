"""/platform: kisi platform ko bot se on/off karo (admins)."""
from pyrogram import filters
from pyrogram.types import InlineKeyboardButton as B
from pyrogram.types import InlineKeyboardMarkup as M

from bot import state
from bot import database as db
from bot.client import app
from bot.utils.filters_ext import admin_only
from bot.utils.helpers import PLATFORM_EMOJI, PLATFORM_HOSTS
from bot.utils.logchan import log_event
from bot.utils.tg import safe_edit

NAMES = list(PLATFORM_HOSTS) + ["other"]
TITLE = ("🔌 <b>Platforms</b>\nButton dabake on/off karo. ✅ chalu • 🚫 band\n"
         "<i>other = list ke bahar ki saari websites. Admins band platform bhi test kar sakte hain.</i>")


def _markup():
    buttons = [B(f"{'🚫' if n in state.disabled else '✅'} {PLATFORM_EMOJI.get(n, '')} {n}",
                 callback_data=f"pf:{n}") for n in NAMES]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    return M(rows + [[B("⬅️ Panel", callback_data="ap:home")]])


async def _set(client, name, off, admin_id):
    await db.set_platform(name, off)
    (state.disabled.add if off else state.disabled.discard)(name)
    await log_event(client, f"🔌 {name} {'OFF' if off else 'ON'} (by {admin_id})")


@app.on_message(filters.command("platform") & admin_only)
async def platform_cmd(client, message):
    a = [x.lower() for x in message.command[1:]]
    if len(a) == 2 and a[0] in ("on", "off") and a[1] in NAMES:
        await _set(client, a[1], a[0] == "off", message.from_user.id)
    elif a:
        return await message.reply_text("Use: <code>/platform</code> ya <code>/platform off youtube</code>")
    await message.reply_text(TITLE, reply_markup=_markup())


@app.on_callback_query(filters.regex(r"^pf:"))
async def platform_cb(client, cq):
    name = cq.data.split(":", 1)[1]
    if not state.is_admin(cq.from_user.id) or name not in NAMES:
        return await cq.answer("Sirf admin.", show_alert=True)
    off = name not in state.disabled
    await _set(client, name, off, cq.from_user.id)
    await cq.answer(f"{name}: {'OFF' if off else 'ON'}")
    await safe_edit(cq.message, TITLE, _markup())
