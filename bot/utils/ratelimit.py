import time
from collections import defaultdict, deque

from bot import config

_hits = defaultdict(deque)
_blocked = {}


def check(user_id, bucket="req", limit=None, window=None, block=None):
    """(allowed, wait_seconds, newly_blocked). Anti-spam / brute-force rok."""
    limit = limit or config.SPAM_MAX
    window = window or config.SPAM_WINDOW
    block = block or config.SPAM_BLOCK
    key = (user_id, bucket)
    now = time.time()
    until = _blocked.get(key, 0)
    if until > now:
        return False, int(until - now) + 1, False
    dq = _hits[key]
    while dq and now - dq[0] > window:
        dq.popleft()
    dq.append(now)
    if len(dq) > limit:
        _blocked[key] = now + block
        dq.clear()
        return False, block, True
    return True, 0, False


def prune():
    now = time.time()
    for k in [k for k, v in _blocked.items() if v <= now]:
        _blocked.pop(k, None)
    for k in [k for k, dq in _hits.items() if not dq or now - dq[-1] > 3600]:
        _hits.pop(k, None)
