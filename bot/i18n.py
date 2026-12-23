"""User-facing text: Hinglish ('hi') aur English ('en'). Admin messages Hinglish hi rehte hain."""

from bot import config

DEFAULT_LANG = "hi"
LANGS = {"hi": "🇮🇳 Hinglish", "en": "🇬🇧 English"}

S = {
"hi": {
 "err_platform_off": "🚫 Ye platform abhi bot me band hai. Baad me try karo.",
 "ban_reason": "Wajah: {r}",
 "ban_until": "⏳ Ban {t} me khatam hoga.",
 "unbanned": "✅ Aapka ban khatam ho gaya. Ab bot use kar sakte ho.",
 "btn_file": "📁 File download",
 "btn_close": "✖️ Band karo",
 "btn_source": "🔗 Original",
 "btn_share": "📤 Bot share karo",
 "mn_sites": "🌐 Sites",
 "mn_help": "❓ Help",
 "mn_plan": "📋 Mera plan",
 "mn_premium": "💎 Premium",
 "mn_settings": "⚙️ Settings",
 "mn_ref": "🎁 Refer & Earn",
 "mn_back": "⬅️ Menu",
 "err_folder": "📁 Folder link support nahi hai. Kisi ek file ka link bhejo.",

 "supported": ("🌐 <b>Supported platforms</b>\n\n▶️ <b>YouTube</b> — videos, Shorts, music\n📸 <b>Instagram</b> — Reels, posts, photos\n"
               "📘 <b>Facebook</b> — videos, Reels\n🐦 <b>X (Twitter)</b> — videos, GIFs, photos\n🎵 <b>TikTok</b> — videos\n"
               "📌 <b>Pinterest</b> — videos, images\n👽 <b>Reddit</b> — videos, images\n"
               "🎬 <b>Vimeo, Dailymotion, Twitch</b> (clips/VOD), <b>Bilibili</b>\n🎧 <b>SoundCloud, Bandcamp</b> — audio\n"
               "🖼 <b>Tumblr, Imgur, Streamable</b>\n👻 <b>Snapchat</b> — Spotlight videos\n🧪 <b>Naye (beta):</b> Threads, ShareChat, Moj, Josh, CapCut videos • MediaFire, Dropbox files\n➕ Aur <b>1000+ websites</b> jinke link se video/audio seedha download ho sakta hai.\n\n"
               "<b>Kya milega:</b> Video (quality chun ke), MP3 audio, aur images.\n\n"
               "⚠️ <b>Dhyan do</b>\n• Private ya login wale posts download nahi hote.\n"
               "• DRM wale platforms (Netflix, Prime Video, Hotstar, Spotify) support nahi hain.\n"
               "• Kabhi kabhi koi platform limit/block laga deta hai, tab thodi der baad try karo.\n\nBas link bhejo 👇"),
 "banned": "🚫 Aap is bot se ban hain.",
 "maint": "🛠 <b>Bot abhi maintenance me hai.</b>\n{msg}\nThodi der baad try karo.",
 "spam": "⏳ Bahut tez requests! {s} second ruko.",
 "send_link": "🔗 Koi supported link bhejo (Instagram, YouTube, Facebook, X, TikTok, Pinterest...).",
 "welcome": ("👋 <b>Namaste {name}!</b>\n\nMujhe koi bhi link bhejo (Instagram, Facebook, YouTube, X, TikTok, "
             "Pinterest aur bhi) aur main video, audio ya image download kar dunga.\n\n"
             "📌 /myplan - plan aur aaj ki limit\n💎 /premium - Premium (2GB, unlimited)\n"
             "⚙️ /settings - default quality, language\n🌐 /supported - kaun kaun si sites chalti hain\n🎁 /referral - dosto ko bulao, free Premium pao\n"
             "❓ /help - madad\n\n<i>Bot use karke aap /terms se agree karte ho.</i>"),
 "help": ("<b>Kaise use karein</b>\n\n1. Koi bhi supported link bhejo\n2. Video quality / MP3 / Images chuno\n"
          "3. File aa jayegi 🎉\n\n<b>Free:</b> {free_size} tak, {free_h}p tak, roz {yt} YouTube + {other} dusre platform files.\n"
          "<b>Premium:</b> 2 GB tak, best quality, unlimited, batch download (ek saath {batch} links), "
          "subtitles/thumbnail, priority queue.\n\n"
          "<b>Commands</b>\n/myplan /premium /settings /history /referral /redeem /coupon /supported /terms /privacy /report\n\n"
          "<b>Group me:</b> <code>/dl &lt;link&gt;</code>"),
 "terms": ("📜 <b>Terms of Use</b>\n\n• Ye bot sirf personal use ke liye hai. Sirf wahi content download karo jiska aapko "
           "haq hai ya jo copyright-free hai.\n• Copyrighted ya illegal content ke misuse ki zimmedari user ki hai.\n"
           "• Bot ka misuse karne par bina notice ban kiya ja sakta hai.\n• Premium ka paisa refund nahi hota "
           "(technical galti ko chhodkar).\n• Copyright/takedown request ke liye /report use karo{support}."),
 "privacy": ("🔒 <b>Privacy</b>\n\n• Hum sirf aapka Telegram ID, username, plan aur download history (last {n}) rakhte hain.\n"
             "• Aapki downloaded files bot ke server par save nahi hoti, upload hote hi delete ho jati hain.\n"
             "• Payment screenshots sirf verification ke liye admin ko jate hain.\n• History /history se dekho, "
             "saaf karne ke liye history ke neeche 🗑 button dabao."),
 "support_line": "\nSupport: {c}",
 "report_usage": "Use: <code>/report aapka message</code> (problem, copyright/takedown request, feedback).",
 "report_sent": "✅ Aapki report admin ko bhej di gayi hai. Shukriya!",
 "plan_title": "📋 <b>Aapka plan: {name}</b>\n",
 "time_left": "⏳ Baki time: <b>{t}</b>",
 "max_file": "📦 Max file: <b>{v}</b>",
 "max_q": "🎞 Max quality: <b>{v}</b>",
 "yt_left": "▶️ YouTube aaj bacha: <b>{v}</b>",
 "other_left": "🌐 Dusre platform aaj bacha: <b>{v}</b>",
 "upgrade_hint": "\n💎 Upgrade ke liye /premium",
 "unlimited": "Unlimited",
 "best": "Best",
 "active_job": "⏳ Aapka ek download pehle se chal raha hai. Khatam hone ka intezar karo ya ❌ Cancel dabao.",
 "quota_yt": "⛔ <b>Aaj ki Free limit khatam</b> ({cap} YouTube videos).\n\nKal dobara aao, ya Premium lekar unlimited downloads karo 👇",
 "quota_other": "⛔ <b>Aaj ki Free limit khatam</b> ({cap} files, dusre platforms).\n\nKal dobara aao, ya Premium lekar unlimited downloads karo 👇",
 "quota_alert": "⛔ Aaj ki Free limit khatam. /premium se unlimited lo.",
 "btn_premium": "💎 Premium lo",
 "btn_cancel": "❌ Cancel",
 "btn_verify": "✅ Verify",
 "analyzing": "🔍 Link check ho raha hai...",
 "gate_text": ("⚠️ <b>Bot use karne ke liye pehle ye channels join karo</b>\n\n📢 = seedha join karo\n"
               "🔔 (Request) = bas <i>Request to Join</i> dabao, approval ki zarurat nahi\n\nPhir <b>✅ Verify</b> dabao."),
 "verify_fail": "❌ Abhi kuch channels baaki hain.",
 "verify_ok": "✅ Verify ho gaya!",
 "verify_done": "✅ <b>Verify ho gaya!</b> Ab apna link bhejo.",
 "choice_plan": "📋 Plan: <b>{name}</b> ({q} • {size})",
 "choice_ask": "\nKya download karna hai? 👇",
 "images_found": "\n🖼 {n} image/media mili.",
 "btn_images": "🖼 Download ({n})",
 "btn_audio": "🎵 MP3 Audio",
 "btn_thumb": "🖼 Thumbnail",
 "btn_subs": "📝 Subtitles",
 "lock_q": "🔒 Free plan me max {free_h}p milti hai. Isse upar ki quality ke liye Premium lo: /premium",
 "lock_s": "🔒 Free plan me {size} tak ki file hi milti hai. Badi files ke liye Premium lo: /premium",
 "lock_t": "❌ Ye file Telegram ki 2 GB limit se badi hai, bheji nahi ja sakti.",
 "lock_p": "🔒 Ye Premium feature hai. Dekho: /premium",
 "req_expired": "⌛ Ye request expire ho gayi. Link dobara bhejo.",
 "bad_req": "Galat request.",
 "busy": "🚧 Server abhi busy hai, thodi der baad try karo.",
 "request_received": "⏳ Request mil gayi...",
 "queued": "⏳ <b>Queue me ho</b>\n📍 Aapka number: <b>{pos}</b>{prio}\nNumber aate hi apne aap shuru ho jayega.",
 "prio_line": "\n⚡ Premium priority",
 "starting": "⏳ Shuru ho raha hai...",
 "dl_title": "⬇️ <b>Download ho raha hai...</b>",
 "up_title": "📤 <b>Upload ho raha hai...</b>",
 "cancelled": "❌ Download cancel kar diya gaya.",
 "cancelling": "Cancel ho raha hai...",
 "cancel_none": "Ye job ab active nahi hai.",
 "cancel_denied": "Ye aapka job nahi hai.",
 "too_big_free": "📦 File Free limit ({size}) se badi hai.\nBadi files (2 GB tak) ke liye Premium lo 👇",
 "too_big_prem": "📦 File Telegram ki 2 GB limit se badi hai, isliye bheji nahi ja sakti.",
 "err_playlist": "📃 Playlist support nahi hai. Kisi ek video ka link bhejo.",
 "err_live": "🔴 Live stream download nahi ho sakti.",
 "err_empty": "❌ Is link me kuch download karne layak nahi mila.",
 "err_nofile": "❌ File download nahi ho payi (size limit ya platform restriction ho sakti hai).",
 "err_timeout": "⏱ Link process hone me bahut der lag rahi hai, thodi der baad try karo.",
 "err_youtube": "⚠️ YouTube abhi server ko block kar raha hai. Thodi der baad try karo, admin ko bata diya gaya hai.",
 "err_private": "🔒 Ye content private hai, download nahi ho sakta.",
 "err_unsupported": "❌ Ye link supported nahi hai.",
 "err_login": "🔐 Is platform ko login chahiye ya limit lag gayi hai. Thodi der baad try karo, admin ko bata diya gaya hai.",
 "err_unavailable": "❌ Ye video/post available nahi hai ya hata diya gaya hai.",
 "err_geo": "🌍 Ye content is region me available nahi hai.",
 "err_generic": "❌ Is link se download nahi ho paya. Link check karke dobara try karo.",
 "err_noimg": "❌ Is link se image nahi mili (post private ho sakta hai ya login/cookies chahiye).",
 "err_disk": "⚠️ Server par abhi storage kam hai. Thodi der baad dobara try karo.",
 "err_nosubs": "❌ Is video ke subtitles available nahi hain.",
 "err_nothumb": "❌ Is link ka thumbnail nahi mila.",
 "batch_free": "ℹ️ Batch download (ek saath kai links) sirf Premium me hai. Abhi sirf pehla link process ho raha hai.",
 "batch_limit": "ℹ️ Ek saath max {n} links process honge, baaki chhod diye.",
 "batch_start": "📦 <b>Batch shuru</b>: {n} links",
 "batch_item": "📦 <b>Batch {i}/{n}</b>\n",
 "batch_done": "✅ <b>Batch complete</b>\nSafal: {ok} • Fail: {fail}",
 "group_usage": "ℹ️ Use: <code>/dl &lt;link&gt;</code> ya kisi link wale message ko reply karke <code>/dl</code>",
 # premium
 "prem_active": "✅ Aapka Premium chalu hai ({t} baki). Naya plan lene par time add ho jayega.\n",
 "prem_title": "💎 <b>Premium Plans</b>\n",
 "prem_perks": "✅ 2 GB tak file\n✅ Best quality (1080p/4K)\n✅ Unlimited downloads\n✅ Batch download, subtitles, thumbnail\n✅ Priority queue\n✅ Force-join nahi\n✅ Caption me promo nahi\n",
 "prem_coupon": "\n🎟 Coupon <b>{code}</b> laga hai: <b>{pct}% off</b>",
 "prem_choose": "\nPlan chuno 👇",
 "prem_days": "din",
 "pm_pay_title": "💎 <b>{days} din Premium</b>\n\nPayment ka tarika chuno:",
 "pm_back": "⬅️ Back",
 "pm_no_plan": "Ye plan available nahi.",
 "pm_upi_off": "UPI abhi available nahi hai.",
 "pm_wait": "⏳ Aapki ek payment abhi verify ho rahi hai. Pehle uska result aane do.",
 "pm_upi_caption": ("📲 <b>UPI Payment</b>\n\nPlan: <b>{days} din</b>\nAmount: <b>₹{amount}</b>{disc}\nUPI ID: <code>{upi}</code>\n\n"
                    "1️⃣ QR scan karo ya upar wali UPI ID pe <b>exact ₹{amount}</b> bhejo\n"
                    "2️⃣ Payment ke baad <b>screenshot</b> (UTR/Transaction ID dikhna chahiye) yahin bhejo\n\n"
                    "Admin verify karke Premium activate kar dega ✅\n<i>Ye request {h} ghante me expire ho jayegi.</i>"),
 "pm_shot_ok": "✅ <b>Screenshot mil gaya!</b>\nVerify hote hi Premium active ho jayega aur aapko message aa jayega.",
 "pm_no_awaiting": "ℹ️ Pehle /premium se plan aur UPI chuno, phir screenshot bhejo.",
 "pm_dup": "⚠️ Ye screenshot pehle hi use ho chuka hai. Apna naya payment screenshot bhejo.",
 "pm_err": "⚠️ Kuch galat hua, /premium se dobara shuru karo.",
 "pm_stars_off": "Stars payment abhi available nahi hai. UPI use karo.",
 "pm_invoice_fail": "❌ Stars invoice nahi ban paya. UPI se try karo.",
 "pm_invoice_desc": "{days} din ka Premium: 2GB files, best quality, unlimited downloads.",
 "rejected": "❌ <b>Aapki payment verify nahi ho payi.</b>\nAgar aapne payment kiya hai to sahi screenshot ke saath /premium se dobara try karo.",
 "receipt": ("🧾 <b>Payment Receipt</b>\n\nID: <code>{id}</code>\nPlan: <b>{days} din Premium</b>\nPaid: <b>{amount}</b>{coupon}\n"
             "Method: {method}\nDate: {date} UTC\nExpiry: <b>{until} UTC</b>\n\n🎉 Premium active hai! Details: /myplan"),
 "receipt_coupon": "\nCoupon: {code} ({pct}% off)",
 "premium_given": "🎉 <b>Premium active ho gaya!</b>\n\n{days} din add hue. Details: /myplan",
 "remind_1h": "⏰ <b>Premium khatam hone wala hai!</b>\n\nSirf <b>{t}</b> bache hain.\nRenew karne ke liye /premium bhejo.",
 "remind_2d": "🔔 <b>Premium reminder</b>\n\nAapka Premium <b>{t}</b> me khatam hoga.\nRenew karne ke liye /premium bhejo.",
 "expired": "⌛ <b>Aapka Premium khatam ho gaya.</b>\n\nAb aap Free plan par ho ({free_h}p, {free_size}, daily limit).\nPhir se Premium lene ke liye /premium bhejo 💎",
 # referral / redeem / coupon
 "ref_text": ("🎁 <b>Referral</b>\n\nApna link dosto ko bhejo. Har <b>{per} naye dost</b> ke join karne par aapko "
              "<b>{days} din Premium free</b>!\n\n🔗 <code>{link}</code>\n\n👥 Total referrals: <b>{count}</b>\n"
              "Agle reward tak: <b>{left}</b> aur"),
 "ref_joined": "👥 Aapke link se ek naya dost judaa! Total referrals: <b>{count}</b>",
 "ref_reward": "🎉 <b>Referral reward!</b> {days} din Premium aapko mil gaya. /myplan dekho.",
 "redeem_usage": "Use: <code>/redeem CODE</code>",
 "redeem_bad": "❌ Ye code galat hai, use ho chuka hai ya expire hai.",
 "redeem_ok": "🎉 <b>Code redeem ho gaya!</b> {days} din Premium add hue.\nExpiry: <b>{until} UTC</b>\nDetails: /myplan",
 "redeem_wait": "⏳ Bahut zyada galat koshish. {s} second baad try karo.",
 "coupon_usage": "Use: <code>/coupon CODE</code> (hatane ke liye <code>/coupon off</code>)",
 "coupon_ok": "✅ Coupon <b>{code}</b> laga: <b>{pct}% off</b>. Ab /premium kholo, prices me discount dikhega.",
 "coupon_off": "✅ Coupon hata diya.",
 "coupon_none": "ℹ️ Abhi koi coupon nahi laga hai.",
 "coupon_cur": "🎟 Abhi laga coupon: <b>{code}</b> ({pct}% off)",
 "coupon_invalid": "❌ Coupon galat hai.",
 "coupon_used_up": "❌ Is coupon ki limit khatam ho gayi.",
 "coupon_already": "❌ Aap ye coupon pehle use kar chuke ho.",
 # settings / history
 "settings_title": "⚙️ <b>Settings</b>\n\nYe aapke har download par apply hoga. 'Ask' rakhoge to har baar menu aayega.",
 "st_lang": "🌐 Language: {v}",
 "st_mode": "🎞 Default: {v}",
 "st_quality": "📺 Quality: {v}",
 "st_caption": "💬 Caption: {v}",
 "mode_ask": "Poochho",
 "mode_video": "Video",
 "mode_audio": "Audio",
 "on": "ON",
 "off": "OFF",
 "hist_title": "🕘 <b>Last downloads</b>\n",
 "hist_empty": "🕘 Abhi koi history nahi hai.",
 "hist_clear": "🗑 History saaf karo",
 "hist_cleared": "✅ History saaf ho gayi.",
},
"en": {
 "err_platform_off": "🚫 This platform is currently turned off in the bot. Please try later.",
 "ban_reason": "Reason: {r}",
 "ban_until": "⏳ Ban ends in {t}.",
 "unbanned": "✅ Your ban has ended. You can use the bot again.",
 "btn_file": "📁 Download file",
 "btn_close": "✖️ Close",
 "btn_source": "🔗 Original",
 "btn_share": "📤 Share bot",
 "mn_sites": "🌐 Sites",
 "mn_help": "❓ Help",
 "mn_plan": "📋 My plan",
 "mn_premium": "💎 Premium",
 "mn_settings": "⚙️ Settings",
 "mn_ref": "🎁 Refer & Earn",
 "mn_back": "⬅️ Menu",
 "err_folder": "📁 Folder links aren't supported. Send a single file link.",

 "supported": ("🌐 <b>Supported platforms</b>\n\n▶️ <b>YouTube</b> — videos, Shorts, music\n📸 <b>Instagram</b> — Reels, posts, photos\n"
               "📘 <b>Facebook</b> — videos, Reels\n🐦 <b>X (Twitter)</b> — videos, GIFs, photos\n🎵 <b>TikTok</b> — videos\n"
               "📌 <b>Pinterest</b> — videos, images\n👽 <b>Reddit</b> — videos, images\n"
               "🎬 <b>Vimeo, Dailymotion, Twitch</b> (clips/VOD), <b>Bilibili</b>\n🎧 <b>SoundCloud, Bandcamp</b> — audio\n"
               "🖼 <b>Tumblr, Imgur, Streamable</b>\n👻 <b>Snapchat</b> — Spotlight videos\n🧪 <b>New (beta):</b> Threads, ShareChat, Moj, Josh, CapCut videos • MediaFire, Dropbox files\n➕ Plus <b>1000+ more websites</b> where a video/audio link can be downloaded directly.\n\n"
               "<b>What you get:</b> video (pick the quality), MP3 audio, and images.\n\n"
               "⚠️ <b>Please note</b>\n• Private or login-only posts can't be downloaded.\n"
               "• DRM-protected platforms (Netflix, Prime Video, Hotstar, Spotify) are not supported.\n"
               "• A platform may sometimes rate-limit or block; try again after a while.\n\nJust send a link 👇"),
 "banned": "🚫 You are banned from this bot.",
 "maint": "🛠 <b>The bot is under maintenance.</b>\n{msg}\nPlease try again later.",
 "spam": "⏳ Too many requests! Wait {s} seconds.",
 "send_link": "🔗 Send a supported link (Instagram, YouTube, Facebook, X, TikTok, Pinterest...).",
 "welcome": ("👋 <b>Hello {name}!</b>\n\nSend me any link (Instagram, Facebook, YouTube, X, TikTok, Pinterest and more) "
             "and I'll download the video, audio or images for you.\n\n"
             "📌 /myplan - your plan & today's limit\n💎 /premium - Premium (2GB, unlimited)\n"
             "⚙️ /settings - default quality, language\n🌐 /supported - supported websites\n🎁 /referral - invite friends, get free Premium\n"
             "❓ /help - help\n\n<i>By using this bot you agree to /terms.</i>"),
 "help": ("<b>How to use</b>\n\n1. Send any supported link\n2. Pick video quality / MP3 / images\n3. Get your file 🎉\n\n"
          "<b>Free:</b> up to {free_size}, up to {free_h}p, {yt} YouTube + {other} other-platform files per day.\n"
          "<b>Premium:</b> up to 2 GB, best quality, unlimited, batch download ({batch} links at once), "
          "subtitles/thumbnail, priority queue.\n\n"
          "<b>Commands</b>\n/myplan /premium /settings /history /referral /redeem /coupon /supported /terms /privacy /report\n\n"
          "<b>In groups:</b> <code>/dl &lt;link&gt;</code>"),
 "terms": ("📜 <b>Terms of Use</b>\n\n• This bot is for personal use only. Download only content you have the right to "
           "or that is copyright-free.\n• Users are responsible for any misuse of copyrighted or illegal content.\n"
           "• Misuse may lead to a ban without notice.\n• Premium payments are non-refundable (except technical errors).\n"
           "• For copyright/takedown requests use /report{support}."),
 "privacy": ("🔒 <b>Privacy</b>\n\n• We store only your Telegram ID, username, plan and download history (last {n}).\n"
             "• Downloaded files are not kept on our server; they are deleted right after upload.\n"
             "• Payment screenshots go to the admin only for verification.\n• See /history; clear it with the 🗑 button below it."),
 "support_line": "\nSupport: {c}",
 "report_usage": "Use: <code>/report your message</code> (problem, copyright/takedown request, feedback).",
 "report_sent": "✅ Your report has been sent to the admin. Thank you!",
 "plan_title": "📋 <b>Your plan: {name}</b>\n",
 "time_left": "⏳ Time left: <b>{t}</b>",
 "max_file": "📦 Max file: <b>{v}</b>",
 "max_q": "🎞 Max quality: <b>{v}</b>",
 "yt_left": "▶️ YouTube left today: <b>{v}</b>",
 "other_left": "🌐 Other platforms left today: <b>{v}</b>",
 "upgrade_hint": "\n💎 Upgrade with /premium",
 "unlimited": "Unlimited",
 "best": "Best",
 "active_job": "⏳ You already have a download running. Wait for it or press ❌ Cancel.",
 "quota_yt": "⛔ <b>Today's Free limit reached</b> ({cap} YouTube videos).\n\nCome back tomorrow, or go Premium for unlimited downloads 👇",
 "quota_other": "⛔ <b>Today's Free limit reached</b> ({cap} files, other platforms).\n\nCome back tomorrow, or go Premium for unlimited downloads 👇",
 "quota_alert": "⛔ Today's Free limit is over. Get unlimited with /premium.",
 "btn_premium": "💎 Get Premium",
 "btn_cancel": "❌ Cancel",
 "btn_verify": "✅ Verify",
 "analyzing": "🔍 Checking the link...",
 "gate_text": ("⚠️ <b>Join these channels first to use the bot</b>\n\n📢 = join directly\n"
               "🔔 (Request) = just tap <i>Request to Join</i>, no approval needed\n\nThen tap <b>✅ Verify</b>."),
 "verify_fail": "❌ Some channels are still pending.",
 "verify_ok": "✅ Verified!",
 "verify_done": "✅ <b>Verified!</b> Now send your link.",
 "choice_plan": "📋 Plan: <b>{name}</b> ({q} • {size})",
 "choice_ask": "\nWhat do you want to download? 👇",
 "images_found": "\n🖼 Found {n} image/media.",
 "btn_images": "🖼 Download ({n})",
 "btn_audio": "🎵 MP3 Audio",
 "btn_thumb": "🖼 Thumbnail",
 "btn_subs": "📝 Subtitles",
 "lock_q": "🔒 Free plan allows up to {free_h}p. Get Premium for higher quality: /premium",
 "lock_s": "🔒 Free plan allows files up to {size}. Get Premium for bigger files: /premium",
 "lock_t": "❌ This file is bigger than Telegram's 2 GB limit and can't be sent.",
 "lock_p": "🔒 This is a Premium feature. See /premium",
 "req_expired": "⌛ This request has expired. Please send the link again.",
 "bad_req": "Invalid request.",
 "busy": "🚧 Server is busy right now, please try again shortly.",
 "request_received": "⏳ Request received...",
 "queued": "⏳ <b>You're in the queue</b>\n📍 Your position: <b>{pos}</b>{prio}\nIt will start automatically.",
 "prio_line": "\n⚡ Premium priority",
 "starting": "⏳ Starting...",
 "dl_title": "⬇️ <b>Downloading...</b>",
 "up_title": "📤 <b>Uploading...</b>",
 "cancelled": "❌ Download cancelled.",
 "cancelling": "Cancelling...",
 "cancel_none": "This job is no longer active.",
 "cancel_denied": "This is not your job.",
 "too_big_free": "📦 File is bigger than the Free limit ({size}).\nGet Premium for bigger files (up to 2 GB) 👇",
 "too_big_prem": "📦 File is bigger than Telegram's 2 GB limit, so it can't be sent.",
 "err_playlist": "📃 Playlists are not supported. Send a single video link.",
 "err_live": "🔴 Live streams can't be downloaded.",
 "err_empty": "❌ Nothing downloadable found at this link.",
 "err_nofile": "❌ Couldn't download the file (size limit or platform restriction).",
 "err_timeout": "⏱ The link is taking too long to process, please try later.",
 "err_youtube": "⚠️ YouTube is blocking the server right now. Try again later; the admin has been informed.",
 "err_private": "🔒 This content is private and can't be downloaded.",
 "err_unsupported": "❌ This link is not supported.",
 "err_login": "🔐 This platform needs login or a limit was hit. Try again later; the admin has been informed.",
 "err_unavailable": "❌ This video/post is unavailable or was removed.",
 "err_geo": "🌍 This content isn't available in this region.",
 "err_generic": "❌ Couldn't download from this link. Check the link and try again.",
 "err_noimg": "❌ No image found at this link (it may be private or need login/cookies).",
 "err_disk": "⚠️ The server is low on storage right now. Please try again later.",
 "err_nosubs": "❌ No subtitles available for this video.",
 "err_nothumb": "❌ No thumbnail found for this link.",
 "batch_free": "ℹ️ Batch download (many links at once) is a Premium feature. Processing only the first link now.",
 "batch_limit": "ℹ️ Max {n} links are processed at once; the rest were skipped.",
 "batch_start": "📦 <b>Batch started</b>: {n} links",
 "batch_item": "📦 <b>Batch {i}/{n}</b>\n",
 "batch_done": "✅ <b>Batch complete</b>\nSuccess: {ok} • Failed: {fail}",
 "group_usage": "ℹ️ Use: <code>/dl &lt;link&gt;</code> or reply to a message with a link using <code>/dl</code>",
 "prem_active": "✅ Your Premium is active ({t} left). A new plan adds to your time.\n",
 "prem_title": "💎 <b>Premium Plans</b>\n",
 "prem_perks": "✅ Files up to 2 GB\n✅ Best quality (1080p/4K)\n✅ Unlimited downloads\n✅ Batch download, subtitles, thumbnail\n✅ Priority queue\n✅ No force-join\n✅ No promo in captions\n",
 "prem_coupon": "\n🎟 Coupon <b>{code}</b> applied: <b>{pct}% off</b>",
 "prem_choose": "\nChoose a plan 👇",
 "prem_days": "days",
 "pm_pay_title": "💎 <b>{days} days Premium</b>\n\nChoose a payment method:",
 "pm_back": "⬅️ Back",
 "pm_no_plan": "This plan is not available.",
 "pm_upi_off": "UPI is not available right now.",
 "pm_wait": "⏳ One of your payments is being verified. Wait for its result first.",
 "pm_upi_caption": ("📲 <b>UPI Payment</b>\n\nPlan: <b>{days} days</b>\nAmount: <b>₹{amount}</b>{disc}\nUPI ID: <code>{upi}</code>\n\n"
                    "1️⃣ Scan the QR or send <b>exactly ₹{amount}</b> to the UPI ID above\n"
                    "2️⃣ After paying, send the <b>screenshot</b> (UTR/Transaction ID visible) here\n\n"
                    "The admin will verify and activate Premium ✅\n<i>This request expires in {h} hours.</i>"),
 "pm_shot_ok": "✅ <b>Screenshot received!</b>\nPremium will be activated as soon as it's verified, and you'll get a message.",
 "pm_no_awaiting": "ℹ️ First choose a plan and UPI via /premium, then send the screenshot.",
 "pm_dup": "⚠️ This screenshot was already used. Send your new payment screenshot.",
 "pm_err": "⚠️ Something went wrong, start again with /premium.",
 "pm_stars_off": "Stars payment isn't available right now. Please use UPI.",
 "pm_invoice_fail": "❌ Couldn't create the Stars invoice. Try UPI.",
 "pm_invoice_desc": "{days} days of Premium: 2GB files, best quality, unlimited downloads.",
 "rejected": "❌ <b>Your payment could not be verified.</b>\nIf you did pay, try again via /premium with the correct screenshot.",
 "receipt": ("🧾 <b>Payment Receipt</b>\n\nID: <code>{id}</code>\nPlan: <b>{days} days Premium</b>\nPaid: <b>{amount}</b>{coupon}\n"
             "Method: {method}\nDate: {date} UTC\nExpiry: <b>{until} UTC</b>\n\n🎉 Premium is active! Details: /myplan"),
 "receipt_coupon": "\nCoupon: {code} ({pct}% off)",
 "premium_given": "🎉 <b>Premium activated!</b>\n\n{days} days added. Details: /myplan",
 "remind_1h": "⏰ <b>Your Premium is about to end!</b>\n\nOnly <b>{t}</b> left.\nRenew with /premium.",
 "remind_2d": "🔔 <b>Premium reminder</b>\n\nYour Premium ends in <b>{t}</b>.\nRenew with /premium.",
 "expired": "⌛ <b>Your Premium has ended.</b>\n\nYou're now on the Free plan ({free_h}p, {free_size}, daily limit).\nGet Premium again with /premium 💎",
 "ref_text": ("🎁 <b>Referral</b>\n\nShare your link with friends. For every <b>{per} new friends</b> who join you get "
              "<b>{days} days of Premium free</b>!\n\n🔗 <code>{link}</code>\n\n👥 Total referrals: <b>{count}</b>\n"
              "Until next reward: <b>{left}</b> more"),
 "ref_joined": "👥 A new friend joined with your link! Total referrals: <b>{count}</b>",
 "ref_reward": "🎉 <b>Referral reward!</b> You got {days} days of Premium. Check /myplan.",
 "redeem_usage": "Use: <code>/redeem CODE</code>",
 "redeem_bad": "❌ This code is invalid, already used or expired.",
 "redeem_ok": "🎉 <b>Code redeemed!</b> {days} days of Premium added.\nExpiry: <b>{until} UTC</b>\nDetails: /myplan",
 "redeem_wait": "⏳ Too many wrong attempts. Try again in {s} seconds.",
 "coupon_usage": "Use: <code>/coupon CODE</code> (to remove: <code>/coupon off</code>)",
 "coupon_ok": "✅ Coupon <b>{code}</b> applied: <b>{pct}% off</b>. Open /premium to see discounted prices.",
 "coupon_off": "✅ Coupon removed.",
 "coupon_none": "ℹ️ No coupon applied right now.",
 "coupon_cur": "🎟 Current coupon: <b>{code}</b> ({pct}% off)",
 "coupon_invalid": "❌ Invalid coupon.",
 "coupon_used_up": "❌ This coupon has reached its usage limit.",
 "coupon_already": "❌ You have already used this coupon.",
 "settings_title": "⚙️ <b>Settings</b>\n\nThese apply to every download. Keep 'Ask' to get the menu each time.",
 "st_lang": "🌐 Language: {v}",
 "st_mode": "🎞 Default: {v}",
 "st_quality": "📺 Quality: {v}",
 "st_caption": "💬 Caption: {v}",
 "mode_ask": "Ask",
 "mode_video": "Video",
 "mode_audio": "Audio",
 "on": "ON",
 "off": "OFF",
 "hist_title": "🕘 <b>Recent downloads</b>\n",
 "hist_empty": "🕘 No history yet.",
 "hist_clear": "🗑 Clear history",
 "hist_cleared": "✅ History cleared.",
},
}


def t(lang, key, **kw):
    """Text lao. Key na mile to key hi wapas (isi se UserError me raw text bhi chal jata hai)."""
    s = S.get(lang, S[DEFAULT_LANG]).get(key)
    if s is None:
        s = S[DEFAULT_LANG].get(key)
    if s is None:
        return key
    if "{free_" in s:  # owner bot se badal sakta hai, isliye abhi ki value
        kw.setdefault("free_h", config.FREE["max_height"])
        kw.setdefault("free_size", config.FREE["size_label"])
    if kw:
        try:
            return s.format(**kw)
        except (KeyError, IndexError):
            return s
    return s
