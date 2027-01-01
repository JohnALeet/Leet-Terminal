"""What every part of leet needs: your settings, and where things are."""
import fcntl, os, sys

HOME = os.path.expanduser("~")
SELF = os.path.realpath(HOME + "/.local/bin/leet")
PY = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable

def program(name):
    """Where Homebrew, or you, put this program."""
    places = ("/opt/homebrew/bin/", "/usr/local/bin/", HOME + "/.local/bin/")
    return next((d + name for d in places if os.path.exists(d + name)), places[0] + name)

SETTINGS = HOME + "/.config/ghostty/leet-settings"     # "browser NAME" and "start on|off"; web.mjs reads it too

def settings():
    try:
        return dict(l.strip().split(" ", 1) for l in open(SETTINGS) if " " in l.strip() and l[0] != "#")
    except FileNotFoundError:
        return {}

def save_setting(name, value):
    save_settings({name: value})

def save_settings(more):
    os.makedirs(os.path.dirname(RELOAD), mode=0o700, exist_ok=True)
    with open(RELOAD + ".settings", "w") as lock:          # two windows at once: one after the other
        fcntl.flock(lock, fcntl.LOCK_EX)
        new = {**settings(), **more}
        with open(SETTINGS + ".new", "w") as f:
            f.write("# Leet Terminal's settings. Change them with: leet browser, leet start on|off\n" + "".join(f"{k} {v}\n" for k, v in new.items() if v is not None))      # None: as if it was never set
        os.replace(SETTINGS + ".new", SETTINGS)

RELOAD = HOME + "/.cache/leet-blocks/reload"             # the bar, the pages and the shells start afresh when this file changes

def reloaded():
    try:
        return os.stat(RELOAD).st_mtime_ns
    except OSError:
        return 0

def my_tty():
    if sys.platform == "linux" and not os.environ.get("LEET_TTY") and not os.isatty(0):
        return ""                                          # in a pipe or a script
    return os.environ.get("LEET_TTY") or os.ttyname(0)      # tmux keys have no terminal
