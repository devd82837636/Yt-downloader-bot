"""Quality lock aur auto-choice ka pure logic (settings ke hisaab se)."""


def lock_code(q, size, lim, prem):
    """None = allowed, warna 'q' (quality), 's' (size free), 't' (Telegram limit)."""
    if lim["max_height"] and q and q > lim["max_height"]:
        return "q"
    if size and size > lim["max_size"]:
        return "t" if prem else "s"
    return None


def auto_choice(user, data, lim, prem, force=False):
    """
    User ki settings ke hisaab se seedha (mode, q) chuno, warna None (menu dikhao).
    force=True (batch): settings 'ask' ho tab bhi best allowed video chuno.
    """
    pm = user.get("pref_mode", "ask")
    if pm == "ask" and not force:
        return None
    if data["kind"] == "images":
        return ("i", 0)
    if data["kind"] == "file":
        return ("f", 0) if lock_code(0, data.get("size"), lim, prem) is None else None

    audio_ok = lock_code(0, data.get("audio_size"), lim, prem) is None
    if pm == "audio":
        return ("a", 0) if audio_ok else None

    opts = [o for o in data.get("options", []) if lock_code(o["q"], o["size"], lim, prem) is None]
    pq = user.get("pref_quality", 0) or 0
    if pq:
        within = [o for o in opts if o["q"] == 0 or o["q"] <= pq]
        opts = within or opts
    if opts:
        return ("v", max(opts, key=lambda o: o["q"])["q"])
    if data.get("audio_only") and audio_ok:
        return ("a", 0)
    return None
