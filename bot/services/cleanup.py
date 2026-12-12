import os
import shutil
from contextlib import contextmanager
from uuid import uuid4

from bot import config, state


def cleanup_all():
    """Bot start hote hi purane bache hue temp folders saaf."""
    shutil.rmtree(config.DOWNLOAD_DIR, ignore_errors=True)
    os.makedirs(config.DOWNLOAD_DIR, exist_ok=True)


def prepare_cookies():
    """
    Render ki Secret File read-only hoti hai aur yt-dlp cookie file me wapas
    likhne ki koshish karta hai, isliye writable jagah copy karte hain.
    """
    src = config.COOKIES_PATH
    if src and os.path.isfile(src):
        dst = "/tmp/cookies.txt"
        shutil.copyfile(src, dst)
        state.cookies_path = dst
    else:
        state.cookies_path = None


@contextmanager
def temp_workdir(user_id: int):
    """
    Har download ka alag folder. Upload ho ya fail ho, with-block khatam
    hote hi folder (aur andar ki file) turant delete.
    """
    path = os.path.join(config.DOWNLOAD_DIR, f"{user_id}_{uuid4().hex[:8]}")
    os.makedirs(path, exist_ok=True)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)
