"""What every part of leet needs: your settings, and where things are."""
import contextlib, fcntl, json, os, sys, tempfile

HOME = os.path.expanduser("~")
SELF = os.path.realpath(HOME + "/.local/bin/leet")
PY = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable

def find_programs():
    """A tool bar, or ssh, starts us with a short PATH: the AIs and Homebrew's programs are in these folders."""
    have = os.environ.get("PATH", os.defpath).split(":")
    os.environ["PATH"] = ":".join(have + [d for d in (HOME + "/.local/bin", "/opt/homebrew/bin", "/usr/local/bin") if d not in have])

def program(name):
    """Where Homebrew, or you, put this program."""
    places = ("/opt/homebrew/bin/", "/usr/local/bin/", HOME + "/.local/bin/")
    return next((d + name for d in places if os.path.exists(d + name)), places[0] + name)

SETTINGS = HOME + "/.config/ghostty/leet-settings"     # "browser NAME" and "start on|off"; web.mjs reads it too

def setting_pairs():
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            pairs = []
            for line in map(str.strip, f):
                if line and not line.startswith("#"):
                    key, *value = line.split(None, 1)
                    pairs.append((key, "".join(value)))
            return pairs
    except FileNotFoundError:
        return []

def settings():
    return {k: v for k, v in setting_pairs() if v}

def replace_file(path, data, mode):
    """Readers see the old file or the whole new one, with the same permissions."""
    f = tempfile.NamedTemporaryFile(dir=os.path.dirname(path), delete=False)
    try:
        with f:
            f.write(data); f.flush(); os.fchmod(f.fileno(), mode & 0o7777)
        os.replace(f.name, path)
    finally:
        if os.path.exists(f.name): os.unlink(f.name)

@contextlib.contextmanager
def locked(path):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path, "a") as lock:                         # two windows at once: one after the other
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield

def read_records(path, valid):
    """Read a record file and its permissions; only a missing file starts empty."""
    try:
        with open(path, encoding="utf-8") as f:
            records, mode = json.load(f), os.fstat(f.fileno()).st_mode
        if not isinstance(records, dict) or not all(valid(v) for v in records.values()):
            raise ValueError("unexpected contents")
        return records, mode
    except FileNotFoundError:
        if os.path.islink(path):
            raise OSError(f"{path} is a broken link; it was left alone")
        return {}, 0o600
    except (ValueError, OSError, RecursionError) as e:
        raise OSError(f"{os.path.basename(path)} was left alone: {e}") from e

@contextlib.contextmanager
def edit_records(path, valid):
    """Change a JSON object without losing another window's edit or replacing a damaged file."""
    with locked(path + ".lock"):
        records, mode = read_records(path, valid)
        new = records.copy()
        yield new
        if new != records:
            replace_file(os.path.realpath(path), json.dumps(new, indent=1).encode(), mode)

@contextlib.contextmanager
def edit_settings(drop=()):
    with locked(RELOAD + ".settings"):
        pairs = setting_pairs()
        new = dict(p for p in pairs if p[1] and p not in drop)
        before = new.copy()
        yield new
        if new == before and not any(p in drop for p in pairs):
            return
        path = os.path.realpath(SETTINGS)
        words = "# Leet Terminal's settings. Change them with: leet settings\n" + "".join(f"{k} {v}\n" for k, v in new.items() if v is not None)
        replace_file(path, words.encode(), os.stat(path).st_mode if os.path.exists(path) else 0o600)

def save_setting(name, value):
    save_settings({name: value})

def save_settings(more):
    with edit_settings() as new:
        new.update(more)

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
