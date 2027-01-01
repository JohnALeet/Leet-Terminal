"""The blocks in a tab: which there are, opening and closing them, their places and sizes, and the way back to the menu.
On a Mac it asks Ghostty through AppleScript; on Linux the same functions ask tmux (the part under sys.platform)."""
import contextlib, fcntl, math, os, re, shlex, shutil, signal, struct, subprocess, sys, termios, time, urllib.parse
from base import *
from looks import *

CONF = HOME + "/.config/ghostty/btop/"
BAR_TITLE = "widgets"
BAR_COLS = 13
WIDGETS = [  # name, Nerd Font icon
    ("menu", "\uf015"),
    ("today", "\uf073"), ("terminal", "\uf120"), ("files", "\uf07b"), ("web", "\uf0ac"),
    ("sysinfo", "\uf201"), ("ai", "\uf0d0"), ("attach", "\uf0c6"),
    ("usage", "\uf0e4"), ("agents", "\uf0c0"),
    ("resume", "\uf1da"), ("notes", "\uf249"),
    ("more", "\uf141"),
]
MORE = [  # what "more" shows in place of the buttons above
    ("computers", "\uf109"),
    ("processes", "\uf0ca"), ("git", "\uf126"), ("picture", "\uf03e"),
    ("find", "\uf002"), ("projects", "\uf07c"), ("review", "\uf0db"), ("prompts", "\uf02e"),
    ("settings", "\uf013"), ("back", "\uf053"),
]

def hidden():
    """Buttons that are not on the bar. Choose them in settings."""
    return settings().get("bar-hidden", "picture").split()

def bar_pages():
    """The pages of the bar, as you arranged them by dragging: [[name, ...], ...]"""
    off = hidden()
    first = [[n for n, _ in WIDGETS if n != "more" and n not in off], [n for n, _ in MORE if n != "back" and n not in off]]
    known, seen, pages = {n for p in first for n in p}, set(), []
    for part in settings().get("bar", "").split("|"):
        page = [n for n in part.split() if n in known and not (n in seen or seen.add(n))]
        if page:
            pages.append(page)
    if not pages:
        return first
    new = [n for p in first for n in p if n not in seen]   # buttons added since you arranged it
    if "menu" in new:                                      # the way back is always easy to find
        new.remove("menu")
        pages[0].insert(0, "menu")
    pages[-1] += new
    return pages

def run_in_shell(cmd, title):
    # A login shell, so Homebrew and ~/.local/bin are on the PATH.
    return "/bin/zsh -lic " + shlex.quote(f"printf '\\e]2;{title}\\a'; {cmd}")

PAGES = ("summary", "today", "requests", "queue", "check", "find", "review", "undo", "prompts", "handover", "projects", "keys")   # each is a file of its own; blocks.py knows them
COMMANDS = {
    "files": run_in_shell("YAZI_CONFIG_HOME=~/.config/ghostty/yazi yazi", "files"),
    "sysinfo": program("btop") + " -c " + CONF + "sysinfo.conf",
    "processes": program("btop") + " -c " + CONF + "processes.conf",
    "ai": run_in_shell("claude", "ai"),
    "usage": PY + " " + shlex.quote(HOME + "/.local/bin/ai-usage"),
    "notes": PY + " " + shlex.quote(HOME + "/.local/bin/notes"),
    **{n: PY + " " + shlex.quote(HOME + "/.local/share/leet-blocks/blocks.py") + " " + n
       for n in ("attach", "resume", "computers", "git", "settings", "layout", "agents", *PAGES)},
    "web": program("node") + " " + shlex.quote(HOME + "/.config/ghostty/web.mjs"),
    "bar": PY + " " + shlex.quote(SELF) + " _bar",
}

# btop draws nothing but an error in a block smaller than this (columns, rows).
NEEDS = {"sysinfo": (62, 25), "processes": (46, 17)}

def ghostty_app(my_tty=""):
    """Where AppleScript finds the blocks. Ghostty.app and Leet Terminal.app have one id, and with both running
    'application id' may ask the one with no windows: then every button fails. Ask the copy that holds this
    terminal, or the most terminals. Looked up each time, so a copy that has quit is never started again."""
    try:
        rows = [l.split(None, 3) for l in subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,tty=,comm="], capture_output=True,
                                                          text=True, timeout=3).stdout.splitlines()]
    except (OSError, subprocess.SubprocessError):
        return ""
    rows = [r for r in rows if len(r) == 4]
    apps = {r[0]: r[3][:-len("/Contents/MacOS/ghostty")] for r in rows if r[3].endswith(".app/Contents/MacOS/ghostty")}
    if len(apps) < 2:
        return ""
    if not my_tty:
        try:
            my_tty = os.environ.get("LEET_TTY") or os.ttyname(0)
        except OSError:
            my_tty = ""
    held = {p: [r[2] for r in rows if r[1] == p] for p in apps}
    best = max(apps, key=lambda p: ("/dev/" + my_tty.replace("/dev/", "") in ["/dev/" + t for t in held[p]], len(held[p])))
    return apps[best] if held[best] else ""

def ghostty(script, my_tty=""):
    app = ghostty_app(my_tty)
    return script.replace('application id "com.mitchellh.ghostty"', 'application "' + app.replace('"', '') + '"') if app else script

def osa(script, *args):
    script = ghostty(script)
    for _ in range(3):
        r = subprocess.run(["/usr/bin/osascript", "-", *args], input=script,
                           capture_output=True, text=True)
        if "Invalid index" not in r.stderr:   # a block closed while we were looking
            break
        time.sleep(0.3)
    if r.returncode:
        raise RuntimeError(r.stderr.strip())
    return r.stdout.strip()

def tab_terminals(my_tty):
    """[(id, tty, title, folder)] for every block in the tab that holds my_tty."""
    out = osa('''on run argv
      set sep to character id 9 -- "tab" means a Ghostty tab in here
      tell application id "com.mitchellh.ghostty"
        repeat with w in windows
          repeat with t in tabs of w
            if (tty of terminals of t) contains (item 1 of argv) then
              set out to ""
              repeat with x in terminals of t
                set out to out & (id of x) & sep & (tty of x) & sep & (name of x) & sep & (working directory of x) & linefeed
              end repeat
              return out
            end if
          end repeat
        end repeat
      end tell
      return ""
    end run''', my_tty)
    return [(l.split("\t") + [""] * 4)[:4] for l in out.splitlines() if l]

def winsize(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            return struct.unpack("HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8))
        finally:
            os.close(fd)
    except OSError:
        return (0, 0, 0, 0)

# ---------------------------------------------------------------- the shape of a tab

PLACES = ["auto", "left", "right", "top", "bottom", "top-left", "top-right", "bottom-left", "bottom-right"]
OPEN = HOME + "/.cache/leet-blocks/open/"                 # which block is which: a file for each, named by its id

def layout(name):
    """(place, percent, locked) that you chose for a block."""
    part = (settings().get("place-" + name, "") + " auto 50 -").split()
    place = part[0] if part[0] in PLACES else "auto"
    size = int(part[1]) if part[1].isdigit() else 50
    return place, max(20, min(80, size)), "locked" in part[2:3] and place != "auto"

def save_layout(name, place, size, locked):
    save_setting("place-" + name, f"{place} {max(20, min(80, size))} {'locked' if locked and place != 'auto' else 'free'}")

def locked_blocks():
    """Locked blocks, halves first and corners after them, so that a corner is cut from what is left."""
    names = [n for n, _ in WIDGETS + MORE if n in COMMANDS and layout(n)[2]]
    return sorted(names, key=lambda n: "-" in layout(n)[0])

def side(place, box, area):
    """Which way to divide a block so that the new one ends up at this place."""
    if "-" not in place:
        return place
    up, across = place.split("-")
    return up if box[3] / area[3] >= box[2] / area[2] * 0.75 else across

def pick(place, boxes, area):
    """The id of the block to divide. boxes: {id: (x, y, width, height)}, area: around all of them."""
    x, y, w, h = area
    px = x if "left" in place else x + w if "right" in place else None
    py = y if "top" in place else y + h if "bottom" in place else None
    def misses(b):                                          # how far it is from that edge or corner
        return (min(abs(b[0] - px), abs(b[0] + b[2] - px)) if px is not None else 0) + (min(abs(b[1] - py), abs(b[1] + b[3] - py)) if py is not None else 0)
    near = [i for i, b in boxes.items() if misses(b) < max(w, h) * 0.05 + 40]
    return max(near or boxes, key=lambda i: boxes[i][2] * boxes[i][3])

def around(boxes):
    x, y = min(b[0] for b in boxes.values()), min(b[1] for b in boxes.values())
    return x, y, max(b[0] + b[2] for b in boxes.values()) - x, max(b[1] + b[3] for b in boxes.values()) - y

def places(terms):
    """{id: (x, y, width, height)}. Ghostty lists the blocks in order but not where they are;
    their sizes fit together in only one way."""
    import functools
    sizes = [winsize(t[1])[2:4] for t in terms]
    near = lambda a, b: abs(a - b) <= 120
    @functools.lru_cache(None)
    def fits(i, j):
        """Every shape blocks i to j can make together: (width, height, where cut, way, first part, second part)"""
        if j - i == 1:
            return [(*sizes[i], 0, "", None, None)]
        found = []
        for k in range(i + 1, j):
            for a in fits(i, k):
                for b in fits(k, j):
                    if near(a[1], b[1]):
                        found.append((a[0] + b[0], max(a[1], b[1]), k, "right", a, b))
                    if near(a[0], b[0]):
                        found.append((max(a[0], b[0]), a[1] + b[1], k, "down", a, b))
        return found[:40]
    out = {}
    def walk(shape, i, x, y):
        w, h, k, way, a, b = shape
        if not a:
            out[terms[i][0]] = (x, y, w, h)
            return
        walk(a, i, x, y)
        walk(b, k, x + a[0] * (way == "right"), y + a[1] * (way == "down"))
    whole = fits(0, len(terms)) if 0 < len(terms) <= 12 else []
    if whole:                                              # if two fit, a window is wider than it is high
        walk(min(whole, key=lambda s: abs(math.log(max(1, s[0]) / max(1, s[1]) / 1.6))), 0, 0, 0)
    return out

def remember(ident, name):
    try:
        os.makedirs(OPEN, exist_ok=True)
        for old in os.scandir(OPEN):
            if time.time() - old.stat().st_mtime > 14 * 86400:
                os.remove(old.path)
        with open(OPEN + ident.replace("/", "_"), "w") as f:
            f.write(name)
    except OSError:
        pass

def opened_as(ident):
    try:
        return open(OPEN + ident.replace("/", "_")).read()
    except OSError:
        return ""

def room_left(cols, rows):
    """What the first block of a new tab will measure once the bar and the locked blocks are open."""
    if settings().get("start", "on") == "on":
        cols -= BAR_COLS + 1
    boxes = {"main": (0, 0, cols, rows)}
    for name in locked_blocks():
        place, size, _ = layout(name)
        area = around(boxes)
        way = side(place, boxes["main"], area)
        x, y, w, h = boxes["main"]
        if way in ("left", "right"):
            new = min(int(area[2] * size / 100), int(w * 0.8))
            boxes[name] = (x if way == "left" else x + w - new, y, new, h)
            boxes["main"] = (x + new * (way == "left"), y, w - new - 1, h)
        else:
            new = min(int(area[3] * size / 100), int(h * 0.8))
            boxes[name] = (x, y if way == "top" else y + h - new, w, new)
            boxes["main"] = (x, y + new * (way == "top"), w, h - new - 1)
    return boxes["main"][2], boxes["main"][3]

def resize(ident, tty_, way, want):
    """Move the edge of a new block until it measures this many pixels."""
    k = 2 if way in ("left", "right") else 3
    grow = {"right": "left", "left": "right", "top": "down", "bottom": "up"}[way]
    less = {"left": "right", "right": "left", "up": "down", "down": "up"}[grow]
    for _ in range(9):
        now = winsize(tty_)[k]
        if not now or abs(now - want) < 24:
            return
        act(ident, f"resize_split:{grow if want > now else less},{max(4, int(abs(want - now) / 2))}")
        time.sleep(0.12)

def split(target, direction, command="", folder="", font=0):
    return osa('''on run argv
      tell application id "com.mitchellh.ghostty"
        set cfg to new surface configuration
        if item 3 of argv is not "" then set command of cfg to item 3 of argv
        if item 4 of argv is not "" then set initial working directory of cfg to item 4 of argv
        if item 5 of argv is not "0" then set font size of cfg to (item 5 of argv) as real
        repeat with x in terminals
          if (id of x) is (item 1 of argv) then
            if item 2 of argv is "right" then
              set n to split x direction right with configuration cfg
            else if item 2 of argv is "left" then
              set n to split x direction left with configuration cfg
            else if item 2 of argv is "top" then
              set n to split x direction up with configuration cfg
            else
              set n to split x direction down with configuration cfg
            end if
            return id of n
          end if
        end repeat
      end tell
    end run''', target, direction, command, folder, str(font))

def act(target, action):
    osa('''on run argv
      tell application id "com.mitchellh.ghostty"
        repeat with x in terminals
          if (id of x) is (item 1 of argv) then
            perform action (item 2 of argv) on x
            return
          end if
        end repeat
      end tell
    end run''', target, action)

def close(target):
    # Not close_surface: that asks for confirmation while a program runs.
    osa('''on run argv
      tell application id "com.mitchellh.ghostty"
        repeat with x in terminals
          if (id of x) is (item 1 of argv) then
            close x
            return
          end if
        end repeat
      end tell
    end run''', target)

def run_block():
    """Run a block's program, then close the block. Ghostty would otherwise
    leave it open, waiting for a key."""
    name, args = sys.argv[2], sys.argv[3:]
    me, start = os.ttyname(0), time.time()
    signal.signal(signal.SIGINT, lambda *_: None)   # Ctrl C is for the program
    try:
        code = subprocess.call(shlex.split(COMMANDS[name]) + args)
    except FileNotFoundError as e:
        print(f"\n  {e.filename} is not installed.")
        code = 127
    if sys.platform != "darwin":                           # an interactive shell keeps the terminal: take it back
        signal.signal(signal.SIGTTOU, signal.SIG_IGN)
        os.tcsetpgrp(0, os.getpgrp())
    usual = (129, 130, 143, -1, -2, -15) + (1,) * (name == "ai")      # stopped by you, or by closing the window
    if code and (time.time() - start < 5 or code not in usual and (name != "computers" or code == 255)):      # there it is the last word of the other computer's shell
        print(f"\n  {name} stopped with an error ({code}). Press Return to close.")
        sys.stdin.readline()
    for t in tab_terminals(me):
        if t[1] == me:
            close(t[0])

IN_BLOCK = ("Google Chrome", "Brave Browser", "Microsoft Edge", "Chromium")   # these can draw a page inside a block
OWN_WINDOW = ("Safari", "Firefox", "Arc", "Vivaldi", "Opera", "Zen", "DuckDuckGo", "Orion")

LINUX_BROWSERS = {"Google Chrome": ("google-chrome", "google-chrome-stable"), "Chromium": ("chromium", "chromium-browser"), "Brave Browser": ("brave-browser",), "Microsoft Edge": ("microsoft-edge",)}      # web.mjs has the same list
RUNDLL = "/mnt/c/Windows/System32/rundll32.exe"
def shows_pages():
    """Can this terminal show a web page in a block? Ghostty can; Windows Terminal can't."""
    return sys.platform == "darwin" or bool(os.environ.get("GHOSTTY_RESOURCES_DIR"))

def nerd():
    """Does this terminal's font have the icons?"""
    return shows_pages() or bool(os.environ.get("LEET_ICONS")) or settings().get("icons") == "on"

def blocks_here(my_tty):
    """The blocks of this tab; none outside Leet Terminal."""
    try:
        return tab_terminals(my_tty)
    except (RuntimeError, OSError):
        if sys.platform == "darwin":
            raise
        return []

def outside(name, my_tty, arg):
    """Not in Leet Terminal's blocks: the page opens right here."""
    if os.environ.get("LEET_TTY") or not os.isatty(0) or name not in COMMANDS:
        sys.exit("leet: that opens beside a block of Leet Terminal. Start it with: leet-shell")
    subprocess.call(shlex.split(COMMANDS[name]) + [arg] * bool(arg))

def address(words):
    """What was typed, as an address: a site, something on this network, or words to search for."""
    if "://" in words:
        return words
    if re.match(r"(localhost|\d{1,3}(\.\d{1,3}){3}|\[[\da-fA-F:]+\])([/:?#]|$)", words):
        return "http://" + words                           # your own programs seldom have https
    return "https://" + words if re.match(r"[\w-]+(\.[\w-]+)+([/:?#]|$)", words) else "https://www.google.com/search?q=" + urllib.parse.quote(words)

def choose_browser(want=""):
    if sys.platform == "linux" and not shows_pages():
        return print("Web pages open in " + ("Windows' own browser" if os.path.exists(RUNDLL) else "this computer's own browser") + ": this terminal can't show them in a block.")
    have = [b for b in IN_BLOCK + OWN_WINDOW if os.path.isdir(f"/Applications/{b}.app")] if sys.platform == "darwin" else [b for b, names in LINUX_BROWSERS.items() if any(map(shutil.which, names))]
    if not have:
        sys.exit("leet: no browser found that can show a page in a block. Install one of: " + ", ".join(LINUX_BROWSERS))
    now = settings().get("browser", "Google Chrome")
    if not want:
        print("\n  Which browser should Leet Terminal use?\n")
        for i, b in enumerate(have, 1):
            print(f"  \x1b[32m{i}\x1b[0m  {b:<16}{'pages open inside a block' if b in IN_BLOCK else 'pages open in its own window'}{'   (now)' if b == now else ''}")
        want = input("\n  Number, or Return to keep it: ").strip()
        if not want:
            return
    pick = have[int(want) - 1] if want.isdigit() and 1 <= int(want) <= len(have) else next((b for b in have if want.lower() in b.lower()), None)
    if not pick:
        sys.exit(f"leet: no installed browser matches {want}. Installed: {', '.join(have)}")
    save_setting("browser", pick)
    print(f"  Leet Terminal now uses {pick}. " + ("New web blocks will use it." if pick in IN_BLOCK else "The web button opens its own window."))

def solo(my_tty):
    """Is this a new window or tab that should get the widget bar?"""
    return (settings().get("start", "on") == "on" or bool(locked_blocks())) and len(tab_terminals(my_tty)) == 1

def settle(my_tty):
    """Wait until the bar has opened and this block has stopped changing size."""
    begin = since = time.time(); full = size = winsize(my_tty)[1]
    while time.time() - begin < 6 and (time.time() - since < 0.7 or (size == full and time.time() - begin < 3)):
        time.sleep(0.05)
        if winsize(my_tty)[1] != size:
            size, since = winsize(my_tty)[1], time.time()

def helper_runs():
    """The helper's part that has the paperclip and its window. The other parts may run without it."""
    return subprocess.run(["/usr/bin/pgrep", "-q", "-U", str(os.getuid()), "-f", "bin/leet-closer --part buttons"]).returncode == 0

def put(target, *paths):
    """Type the names of files into a terminal, and go back to it."""
    sys.path.insert(0, os.path.expanduser("~/.local/share/leet-blocks"))
    from extras import written
    osa("""on run argv
      tell application id "com.mitchellh.ghostty"
        repeat with x in terminals
          if (id of x) is (item 1 of argv) then
            input text (item 2 of argv) to x
            focus x
            return
          end if
        end repeat
      end tell
    end run""", target, written(list(paths)))

@contextlib.contextmanager
def turn(seconds=6, what=".turn"):
    """One page is opened at a time: a click may be noticed twice. Let go as soon as it is open, for the bar never
    ends; and never wait for long, so that nothing that hangs can take every button with it."""
    os.makedirs(OPEN, exist_ok=True)
    with open(OPEN + what, "w") as lock:
        end, mine = time.time() + seconds, False
        while time.time() < end and not mine:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                mine = True
            except OSError:
                time.sleep(0.05)
        yield mine

def open_block(name, my_tty, arg=""):
    with turn() if name in ("attach",) + PAGES else contextlib.nullcontext():
        return open_now(name, my_tty, arg)

def open_now(name, my_tty, arg=""):
    if name == "picture":
        background(1)
        if unseen() and sys.stdout.isatty():
            print("Another wallpaper." + unseen())
        return
    name = {"connect": "computers"}.get(name, name)
    browser = settings().get("browser", "Google Chrome")
    if name == "web" and not shows_pages():
        show = [RUNDLL, "url.dll,FileProtocolHandler"] if os.path.exists(RUNDLL) else ["xdg-open"]
        if not shutil.which(show[0]):
            sys.exit("leet: no browser found here")
        subprocess.Popen(show + [address(arg) if arg else "https://www.google.com"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return
    if sys.platform == "linux":
        if not blocks_here(my_tty):
            return outside(name, my_tty, arg)
    if name == "web" and sys.platform == "darwin" and browser not in IN_BLOCK:
        subprocess.run(["/usr/bin/open", "-a", browser] + [address(arg)] * bool(arg), check=False)
        return
    keep_closer()
    if name in ("attach",) + PAGES:                        # one at a time: a click may be noticed twice
        there = next((t[0] for t in tab_terminals(my_tty) if opened_as(t[0]) == name), None)
        if there:
            focus(there)
            return
    terms = tab_terminals(my_tty)
    blocks = [t for t in terms if not is_bar(t)]
    here = [t for t in blocks if t[1] == my_tty]
    if name in ("attach",) + PAGES:                        # it goes to the block you were typing in
        here = [t for t in blocks if t[0] == arg] or here
    place, size, locked = layout(name)
    mine = {t[0]: opened_as(t[0]) for t in blocks}
    if locked and name in mine.values():                   # it has its fixed place already: go there
        focus(next(i for i, n in mine.items() if n == name))
        return
    free = [t for t in blocks if not (mine[t[0]] and layout(mine[t[0]])[2])]   # locked blocks are never divided
    if here and here[0] not in free and free:
        here = []
    # From the bar: divide the biggest block, as Leet Terminal's tiling does.
    def area(t):
        _, _, x, y = winsize(t[1])
        return x * y
    target = here[0] if here else max(free or blocks, key=area) if blocks else terms[0]
    boxes = places(terms) if place != "auto" else {}
    boxes = {i: b for i, b in boxes.items() if i in mine}
    way = whole = None
    if boxes:
        whole = around(boxes)
        may = {t[0]: boxes[t[0]] for t in free if t[0] in boxes} or boxes
        spot = pick(place, may, whole)
        target = next(t for t in blocks if t[0] == spot)
        way = side(place, boxes[spot], whole)
    if name in ("attach",) + PAGES:
        arg = target[0]
    if name == "attach" and sys.platform == "darwin" and not os.environ.get("LEET_ATTACH") and helper_runs():
        spot = os.path.expanduser("~/.cache/leet-blocks/attach-now")       # the helper opens its window: no new terminal
        with open(spot + ".new", "w") as f:
            f.write(arg)
        os.replace(spot + ".new", spot)
        return
    rows, cols, x, y = winsize(target[1])
    right = x >= y if not way else way in ("left", "right")
    share = min(0.8, (whole[2] if right else whole[3]) * size / 100 / max(1, x if right else y)) if way else 0.5
    font = 0
    if name in NEEDS and cols and sys.platform == "linux":
        # tmux has one text size, so choose the side that fits, or show less.
        w, h = NEEDS[name]
        fits = {True: cols // 2 - 1 >= w and rows >= h, False: cols >= w and rows // 2 - 1 >= h}
        if not way and not fits[right] and fits[not right]:
            right = not right
        elif not fits[right] and name == "sysinfo":
            right, arg = cols // 2 - 1 >= 62, "-p 3"        # processor and network only
    elif name in NEEDS and cols:
        # Shrink the text just enough for btop to fit the half it will get.
        c, r = (cols * share - 1, rows) if right else (cols, rows * share - 1)
        scale = min(1, c / NEEDS[name][0], r / NEEDS[name][1])
        if scale < 1:
            font = max(6, int(font_size() * scale))
    command = ""
    if name in COMMANDS:
        command = " ".join(map(shlex.quote, ["/usr/bin/python3", SELF, "_run", name] + (arg.split() if name in NEEDS else [arg] * bool(arg))))
    exact = {}
    if way and sys.platform == "linux":                    # tmux: at once in its size, or the bar pays for it
        exact["cells"] = max(3, int(min((whole[2] if right else whole[3]) * size / 100, (x if right else y) * 0.8)) // (10 if right else 21))
    new = split(target[0], way or ("right" if right else "down"), command,
                target[3] or next((t[3] for t in blocks if t[3]), HOME), font, **exact)
    if new:
        remember(new, name)
    if way and new and not exact:
        for _ in range(20):                                # until the new block has a size
            t = next((t for t in tab_terminals(my_tty) if t[0] == new), None)
            if t and winsize(t[1])[2]:
                resize(new, t[1], way, int((whole[2] if right else whole[3]) * size / 100))
                break
            time.sleep(0.1)
    return new

def focus(target):
    osa('''on run argv
      tell application id "com.mitchellh.ghostty"
        repeat with x in terminals
          if (id of x) is (item 1 of argv) then
            focus x
            return
          end if
        end repeat
      end tell
    end run''', target)

def start(my_tty):
    """A new tab: the widget bar, then the blocks you locked in place."""
    if sys.platform == "linux":
        return start_linux(my_tty)
    first = next((t[0] for t in tab_terminals(my_tty) if t[1] == my_tty), None)
    if settings().get("start", "on") == "on":
        toggle_bar(my_tty)
        settle(my_tty)
    for name in locked_blocks():
        open_block(name, my_tty)
    if first and locked_blocks():
        focus(first)

def start_linux(my_tty):
    """The same in tmux, which may ask twice for one tab: what is there already stays, and you stay where you are."""
    terms = blocks_here(my_tty)
    if not terms:
        return
    window = tmux("display-message", "-p", "-t", terms[0][0], "#{window_id} #{window_width}").split()
    with turn(6, f".start{os.getuid()}{window[0]}") as mine:
        terms = blocks_here(my_tty)
        if not mine or not terms:
            return
        here = next((t[0] for t in terms if t[1] == my_tty), terms[0][0])
        if settings().get("start", "on") == "on" and int(window[1]) >= 70 and not any(is_bar(t) for t in terms):
            toggle_bar(my_tty)
        for name in locked_blocks():
            if name not in [opened_as(t[0]) for t in blocks_here(my_tty)]:
                with contextlib.suppress(RuntimeError):    # no room for it here
                    open_block(name, my_tty)
                    focus(here)

def font_size():
    r = subprocess.run(["/Applications/Ghostty.app/Contents/MacOS/ghostty", "+show-config"],
                       capture_output=True, text=True)
    m = re.search(r"^font-size = ([\d.]+)", r.stdout, re.M)
    return float(m[1]) if m else 13

def keep_closer():
    """Start the helper that draws the x on each block, if it has stopped."""
    try:
        if subprocess.run(["/usr/bin/pgrep", "-x", "leet-closer"], stdout=subprocess.DEVNULL).returncode:
            subprocess.Popen([HOME + "/.local/bin/leet-closer"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass

if sys.platform == "linux":
    TMUX = [shutil.which("tmux") or "/usr/bin/tmux", "-L", "leet"]
    for k, v in COMMANDS.items():
        COMMANDS[k] = v.replace("/opt/homebrew/bin/", "/usr/bin/").replace("/bin/zsh -lic", "/bin/bash -lic")
    COMMANDS["ai"] = "/bin/bash -lic " + shlex.quote("printf '\\e]2;ai\\a'; if type -P claude >/dev/null; then /usr/bin/python3 ~/.local/share/leet-blocks/wrap.py claude; else claude; fi")      # in its helper, as attach.zsh does on a Mac
    COMMANDS["web"] = "node " + shlex.quote(HOME + "/.config/ghostty/web.mjs")
    for k in ("sysinfo", "processes"):                     # some btop versions have no -c: give it a folder of its own
        COMMANDS[k] = "/bin/sh -c " + shlex.quote(f'd=$HOME/.cache/leet-blocks/btop-{k}; mkdir -p "$d/btop"; cp {shlex.quote(CONF + k + ".conf")} "$d/btop/btop.conf"; exec env XDG_CONFIG_HOME="$d" btop "$@"') + " btop"

    def tmux(*args):
        r = subprocess.run(TMUX + list(args), capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr.strip())
        return r.stdout.rstrip("\n")

    def tab_terminals(my_tty):
        f = "#{window_id}\t#{pane_id}\t#{pane_tty}\t#{pane_title}\t#{pane_current_path}"
        all_ = [l.split("\t") for l in tmux("list-panes", "-a", "-F", f).splitlines()]
        mine = {p[0] for p in all_ if p[2] == my_tty}
        return [p[1:5] for p in all_ if p[0] in mine]

    _winsize = winsize
    def winsize(path):
        r, c, x, y = _winsize(path)
        return (r, c, x or c * 10, y or r * 21)          # tmux may not know the pixels

    def focus(target):
        tmux("select-pane", "-t", target)

    def places(terms):
        rows = [l.split() for l in tmux("list-panes", "-a", "-F", "#{pane_id} #{pane_left} #{pane_top} #{pane_width} #{pane_height}").splitlines()]
        ids = {t[0] for t in terms}
        return {i: (int(a) * 10, int(b) * 21, int(c) * 10, int(d) * 21) for i, a, b, c, d in rows if i in ids}

    def resize(ident, tty_, way, want):
        tmux("resize-pane", "-t", ident, "-x" if way in ("left", "right") else "-y", str(want // (10 if way in ("left", "right") else 21)))

    def split(target, direction, command="", folder="", font=0, cells=0):
        return tmux("split-window", "-h" if direction in ("left", "right") else "-v", *(["-b"] if direction in ("left", "top") else []), "-t", target, *(["-l", str(cells)] if cells else []),
                    *(["-c", folder] if folder else []), "-P", "-F", "#{pane_id}", *([command] if command else []))

    def act(target, action):
        if action.startswith("resize_split"):
            tmux("resize-pane", "-t", target, "-x", str(BAR_COLS))
        # goto_split:left, the bar handing back the focus: here it never had it

    server = []
    def place_of(ident):
        """tmux counts its blocks from 0 again each time it starts: an old note must not be taken for a new block."""
        server or server.append(tmux("display-message", "-p", "#{pid}"))
        return f"{server[0]}-{ident}"
    _remember, _opened_as = remember, opened_as
    def remember(ident, name):
        _remember(place_of(ident), name)
    def opened_as(ident):
        return _opened_as(place_of(ident))

    def settle(my_tty):
        time.sleep(0.4)                                    # tmux gives every block its size at once

    def close(target):
        tmux("kill-pane", "-t", target)

    def keep_closer():                                    # tmux itself draws the x
        pass

# ---------------------------------------------------------------- back to the main menu

READY = HOME + "/.cache/leet-blocks/menu/"          # a file for each terminal whose shell knows the way (attach.zsh)

def front(tty_):
    """What has the terminal now: [(pid, parent, command)], without the shell. None if the shell waits for you to type."""
    rows = [l.split(None, 4) for l in subprocess.run(["/bin/ps", "-t", tty_.replace("/dev/", ""), "-o", "pid=,ppid=,pgid=,tpgid=,command="],
                                                     capture_output=True, text=True).stdout.splitlines()]
    rows = [r for r in rows if len(r) == 5 and r[2] == r[3]]
    shell = [r for r in rows if re.match(r"-?(/\S*/)?(zsh|bash)( |$)", r[4])]
    if rows and len(shell) == len(rows) and all(re.fullmatch(r"-?(/\S*/)?(zsh|bash)( -\w*[il]\w*)*", r[4]) and " -lic" not in r[4] for r in rows):
        return None
    return [(int(r[0]), int(r[1]), r[4]) for r in rows if r not in shell]

def show_menu(term):
    """Ask the shell in this block for the main menu. False if it is an older one that doesn't know how."""
    if sys.platform == "linux":
        tmux("send-keys", "-t", term[0], "C-u")
        tmux("send-keys", "-t", term[0], " cd; clear; ~/.local/bin/tools", "Enter")
        return True
    name = os.path.basename(term[1])
    try:
        if not os.path.exists(READY + name):
            return False
        f = os.open(HOME + "/.cache/leet-blocks/clicks/" + name, os.O_WRONLY | os.O_NONBLOCK)
        os.write(f, b"menu\n")
        os.close(f)
        return True
    except OSError:
        return False

def menu_tab(target):
    """The main menu in a tab of its own: what runs here goes on."""
    if sys.platform == "linux":
        tmux("new-window", "-t", tmux("display-message", "-p", "-t", target, "#{session_name}") + ":", "-c", HOME)
        return
    osa('''on run argv
      tell application id "com.mitchellh.ghostty"
        set cfg to new surface configuration
        set initial working directory of cfg to item 1 of argv
        new tab in front window with configuration cfg
      end tell
    end run''', HOME)

def end_program(tty_):
    """Ask what runs in this terminal to stop, in the ordinary way, and wait for its shell. True once that is back."""
    rows = front(tty_) or []
    wraps = {p for p, _, c in rows if "wrap.py" in c}        # it passes everything on to the program inside it
    if wraps:
        out = subprocess.run(["/bin/ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout
        rows = [(int(p), int(q), "") for p, q in (l.split() for l in out.splitlines()) if int(q) in wraps]
    for p, _, _ in rows:
        with contextlib.suppress(OSError):
            os.kill(p, signal.SIGTERM)
    for _ in range(80):
        time.sleep(0.1)
        if front(tty_) is None:
            return True
    return False

def back_to_menu(my_tty, how=""):
    """how: "" asks if a program is running, "tab" leaves it and opens a new tab, "close" stops it."""
    terms = blocks_here(my_tty)
    if not terms:
        sys.exit("leet: the main menu is inside Leet Terminal. Start it with: leet-shell")
    blocks = [t for t in terms if not is_bar(t)]
    mine = next((t for t in blocks if t[1] == my_tty), None)
    if not mine and sys.platform == "linux":                 # from the bar: the block you came from
        last = tmux("list-panes", "-t", terms[0][0], "-F", "#{pane_id} #{pane_last}").splitlines()
        mine = next((t for t in blocks if t[0] + " 1" in last), None)
    mine = mine or max(blocks, key=lambda t: winsize(t[1])[2] * winsize(t[1])[3], default=None)
    if not mine:
        return menu_tab(terms[0][0])
    if not os.environ.get("LEET_TTY") and mine[1] == my_tty:    # typed at its prompt: the shell is back in a moment
        return show_menu(mine) or menu_tab(mine[0])
    busy = front(mine[1])
    if busy is None:
        if show_menu(mine):
            focus(mine[0])
            return
        return menu_tab(mine[0])
    if any("/leet _run " in c for _, _, c in busy):           # a page such as notes: the menu goes to the shell beside it
        beside = next((t for t in blocks if t is not mine and front(t[1]) is None and (sys.platform == "linux" or os.path.exists(READY + os.path.basename(t[1])))), None)
        if beside and show_menu(beside):
            focus(beside[0])
            return
        return menu_tab(mine[0])
    if not how:
        return ask_menu(mine, busy)
    if how == "tab":
        return menu_tab(mine[0])
    if not end_program(mine[1]):
        sys.exit("leet: it is still running, so it was left open")
    time.sleep(0.3)
    if show_menu(mine):
        focus(mine[0])
    else:
        menu_tab(mine[0])

def ask_menu(mine, busy):
    """Something runs in this terminal. Nothing is stopped unless you choose that."""
    themes()
    import states
    now = next((d for d in states.all_() if d.get("tty") == mine[1]), {})
    words = [c.split() for _, _, c in busy if "wrap.py" not in c]
    name = now.get("app") or (os.path.basename(words[0][0]) if words else "A program")
    name = {"claude": "Claude"}.get(name, name)
    ai = bool(now) or name in ("Claude", "kiro-cli", "gemini", "codex")
    head = f"{name} is {'still working' if now.get('state') == 'working' else 'open'} in this terminal."
    lost = ("This stops the work it is doing. " if now.get("state") == "working" else "") + ("The chat itself is saved." if ai else "Anything not saved in it is lost.")
    if sys.platform == "linux":
        client = tmux("list-clients", "-t", tmux("display-message", "-p", "-t", mine[0], "#{session_name}"), "-F", "#{client_name}").split("\n")[0]
        if not client:
            return menu_tab(mine[0])
        again = f"LEET_TTY={shlex.quote(mine[1])} {shlex.quote(SELF)} back "
        tmux("display-menu", "-M", "-O", "-c", client,      # without both it closes as soon as the mouse moves
             "-t", mine[0], "-x", "C", "-y", "C", "-T", " " + head + " ",
             "Keep it open, menu in a new tab", "k", "run-shell -b " + shlex.quote(again + "tab"),
             "Close it. " + lost, "c", "run-shell -b " + shlex.quote(again + "close"), "", "Cancel", "q", "")
        return
    with turn(0.3, ".menu") as first:
        if not first:                                         # the question is open already
            return
        r = subprocess.run(["/usr/bin/osascript", "-e", '''on run argv
          activate
          return button returned of (display dialog (item 1 of argv) with title "Back to the main menu" buttons {"Cancel", "Close it", "Keep it open"} default button 3 cancel button 1)
        end run''', f"{head}\n\nKeep it open: the main menu opens in a new tab.\n\nClose it: this terminal goes back to the main menu. {lost}"], capture_output=True, text=True)
    choice = r.stdout.strip()
    if choice:
        back_to_menu(mine[1], "close" if choice == "Close it" else "tab")

def is_bar(term):
    ident, tty_, title = term[:3]
    if opened_as(ident) == "bar":
        return True
    # Bars opened before registration still run our exact command on their tty.
    if title == BAR_TITLE and any(re.fullmatch(r"(?:/\S*/)?(?:python(?:3(?:\.\d+)?)?|Python) " + re.escape(SELF) + " _bar", cmd) for _, _, cmd in front(tty_) or []):
        remember(ident, "bar")
        return True
    return False

def toggle_bar(my_tty):
    terms = blocks_here(my_tty)
    if not terms:
        sys.exit("leet: the widget bar opens inside Leet Terminal. Start it with: leet-shell")
    bar = next((t for t in terms if is_bar(t)), None)
    if bar:
        close(bar[0])
        return
    if sys.platform == "linux":                            # tmux can put it beside all the blocks
        new = tmux("split-window", "-d", "-h", "-f", "-l", str(BAR_COLS), "-t", terms[0][0], "-P", "-F", "#{pane_id}", COMMANDS["bar"])
        remember(new, "bar")
        tmux("select-pane", "-t", new, "-T", BAR_TITLE)    # known as the bar at once, also to a second one that asks
        return
    # Ghostty can only divide one block: take the tallest, and of equals the current one.
    best = max(terms, key=lambda t: (winsize(t[1])[3] // 40, t[1] == my_tty))
    new = split(best[0], "right", COMMANDS["bar"])
    if new:
        remember(new, "bar")
    # The bar shrinks itself, then hands the focus back.

def connect():                                            # older form of the computers block
    hosts = []
    try:
        for line in open(HOME + "/.ssh/config"):
            m = re.match(r"\s*Host\s+(.+)", line, re.I)
            if m:
                hosts += [h for h in m[1].split() if not re.search(r"[*?!]", h)]
    except FileNotFoundError:
        pass
    print("\n  Connect to\n")
    for i, h in enumerate(hosts, 1):
        print(f"  \x1b[32m{i}\x1b[0m  {h}")
    a = input("\n  Number, or user@host: ").strip()
    if a.isdigit() and 1 <= int(a) <= len(hosts):
        a = hosts[int(a) - 1]
    if a and not a.startswith("-"):
        os.execvp("/usr/bin/ssh", ["ssh", a])
