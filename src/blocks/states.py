"""What each AI in a terminal is doing: working, waiting for you, or finished. watch.py or beside.py writes it,
a small file for each terminal; the bar, the alerts and "leet next" read it."""
import contextlib, fcntl, glob, json, os, sys, time
import base

HOME = os.path.expanduser("~")
DIR = HOME + "/.cache/leet-blocks/state/"

KEEP = HOME + "/.cache/leet-blocks/agents.json"            # what you have looked at and answered, by chat
NAMES = HOME + "/.config/ghostty/agent-names.json"         # the names you gave to chats
TOLD = HOME + "/.cache/leet-blocks/told/"

def read(path):
    try:
        with open(path) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}

def write(path, d):
    try:
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        new = f"{path}.{os.getpid()}"
        with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(d, f)
        os.replace(new, path)
    except OSError:
        pass

@contextlib.contextmanager
def pane(tty, optional=False):
    """Change a pane's record without losing a hook or a focus change arriving at the same time."""
    tty = tty if tty.startswith("/dev/") else "/dev/" + tty    # the agents page says ttys003: the chat's hooks know it by its whole name
    os.makedirs(DIR, mode=0o700, exist_ok=True)
    fd = os.open(DIR, os.O_RDONLY)
    try:
        until = time.monotonic() + 0.25                    # a stuck status writer must not keep Claude from starting
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= until:
                    if optional:
                        yield None
                        return
                    raise
                time.sleep(0.01)
        path = DIR + os.path.basename(tty)
        old = read(path)
        d = old.copy()
        yield d
        if d != old:
            write(path, {**d, "tty": tty})
    finally:
        os.close(fd)

def launch(tty, wrap=""):
    """Only the Claude that Leet execs inherits this invitation. Its hook's stdin is a pipe."""
    pid = os.getpid()
    owner = int(wrap.split()[0]) if wrap else pid
    with pane(tty) as d:
        if d.get("pid") != owner:
            d.clear()
        d.update(pid=owner, child=pid, wrap=wrap, app="Claude", folder=os.getcwd())
        d.setdefault("state", "")
    os.environ["LEET_CHAT"] = f"{pid} {tty}"

def valid_mark(mark):
    return isinstance(mark, dict) and all(isinstance(t, (int, float)) for t in (mark.get("seen"), mark.get("answered", 0)))

def marks():
    """What you looked at and answered, by chat. A damaged file counts for nothing here; leet check names it."""
    try:
        return base.read_records(KEEP, valid_mark)[0]
    except OSError:
        return {}

def see(ids=(), ttys=(), answered=False):
    """You looked at these chats, or answered them: they stop asking for you, here and on the widget bar."""
    if ids:
        with contextlib.suppress(OSError), base.edit_records(KEEP, valid_mark) as kept:
            now = time.time()
            for chat in ids:
                kept[chat] = {**kept.get(chat, {}), "seen": now}
                if answered:
                    kept[chat]["answered"] = now
            for chat in list(kept):
                if kept[chat]["seen"] <= now - 14 * 86400:
                    del kept[chat]
    for t in ttys:
        with pane(t) as d:
            if d:
                d["seen"] = True

def was_seen(tty):
    """For wrap.py: was this terminal looked at from somewhere else, such as the agents page?"""
    return bool(read(DIR + os.path.basename(tty)).get("seen"))

def tell(tty):
    """Words are about to be typed there by a program, not by you at that terminal."""
    write(TOLD + os.path.basename(tty), {"t": time.time()})

def told(tty):
    return time.time() - read(TOLD + os.path.basename(tty)).get("t", 0) < 3

def names():
    return read(NAMES)

def rename(id_, name, *also):
    with base.edit_records(NAMES, lambda v: isinstance(v, str)) as names_:
        for key in (id_, *also):
            if name:
                names_[key] = name
            else:
                names_.pop(key, None)

def gone(tty):
    try:
        rename(f"wrap-{os.getpid()}", "")
    except OSError as e:
        print(e, file=sys.stderr)
    try:
        os.unlink(DIR + os.path.basename(tty))
    except OSError:
        pass

def all_():
    found = []
    for p in glob.glob(DIR + "*"):
        try:
            d = json.load(open(p))
            os.kill(d["pid"], 0)
            found.append(d)
        except ProcessLookupError:
            os.unlink(p)
        except (OSError, ValueError, KeyError):
            pass
    return found

def still(d):
    """Does Claude itself still say that it waits? You may have answered since. (Its number is in the file only if nothing is in between.)"""
    return d.get("state") != "waiting" or read(f"{HOME}/.claude/sessions/{d.get('child', d['pid'])}.json").get("status", "waiting") == "waiting"

def waiting():
    """The ones that need you, the longest wait first: they asked something, or finished and you have not looked."""
    return sorted((d for d in all_() if not d.get("seen") and d.get("state") in ("waiting", "done") and still(d)), key=lambda d: (d["state"] != "waiting", d.get("t", 0)))
