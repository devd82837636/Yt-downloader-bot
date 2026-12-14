"""Runtime shared state (memory me, restart pe reset)."""
import asyncio

from bot import config

bot_username = ""
cookies_path = None
yt_client = None           # jo YouTube player client pichli baar chala tha (auto-yaad)

maintenance = False
maintenance_msg = ""
sudo = set()               # DB se load hone wale extra admins
disabled = set()           # admin ne jo platforms band kiye

ACTIVE_USERS = set()       # jinke job chal rahe hain / queue me hain
PENDING = {}               # token -> quality select karne ka pending request
FSUB_PENDING = {}          # user_id -> force-sub verify ke baad chalane wala link
TASKS = set()

queue = None               # PriorityQueue: (priority, seq, job)
heavy_lock = None
seq = 0
RUNNING = 0
WAIT_ORDER = {}            # job_id -> (priority, seq)
WAIT_JOBS = {}             # job_id -> job (queue me)
JOBS = {}                  # user_id -> job
JOBS_BY_ID = {}            # job_id -> job


def init():
    global queue, heavy_lock
    queue = asyncio.PriorityQueue()
    heavy_lock = asyncio.Lock()


def spawn(coro):
    task = asyncio.create_task(coro)
    TASKS.add(task)
    task.add_done_callback(TASKS.discard)
    return task


def admin_ids() -> set:
    ids = set(sudo) | set(config.SUDO_IDS)
    if config.ADMIN_ID:
        ids.add(config.ADMIN_ID)
    return ids


def is_admin(user_id) -> bool:
    return user_id in admin_ids()
