"""The widget bar: the narrow column of buttons. Clicks, dragging a button, its pages, and what moves on it."""
import collections, contextlib, math, os, re, select, signal, subprocess, sys, termios, time, tty
from base import *
from looks import *
from tabs import *

FRAME = ((110, 214, 88), (64, 224, 190), (92, 150, 255), (190, 120, 255), (64, 224, 190))   # colours round a button's frame

def mix(a, b, k):
    k = max(0, min(1, k))
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))

FOCUSED = '''on run argv
  tell application id "com.mitchellh.ghostty"
    repeat with w in windows
      set t to selected tab of w
      if (tty of terminals of t) contains (item 1 of argv) then
        set f to focused terminal of t
        return (id of f) & character id 9 & (tty of f)
      end if
    end repeat
  end tell
end run'''

def plate(name, calls, wide, p, lit, lifted, nav):
    """A steel button on the bar, p rows high: a faint plate with two opposite corners cut off, that catch a little light."""
    ink = (240, 190, 90) if lifted or calls else (245, 247, 250) if lit else (120, 130, 140) if nav else (178, 188, 196)
    line = "38;2;240;190;90" if lifted else "38;2;%d;%d;%d" % (themes().GLOW if lit else themes().GHOST)
    cut = "38;2;240;190;90" if lifted else "38;2;245;247;250" if lit else "38;2;120;140;155"
    text = (name + (f"  {calls}" if calls else ""))[:max(1, wide - 4)]
    word = f"\x1b[0;{'1;' if lit else ''}38;2;{ink[0]};{ink[1]};{ink[2]}m{text:<{max(1, wide - 4)}}"
    middle = f"\x1b[0;{line}m│ {word}\x1b[0;{line}m │"
    if p < 3:                                              # no room for a whole plate: its two sides
        return [middle] + [" " * wide] * (p - 1)
    flat = "─" * (wide - 2)                                # the cut corners are drawn from the middle of one side to the next
    a, b = ("\U0001fba2", "\U0001fba1") if sys.platform == "darwin" else "╮╰"      # Windows' fonts lack the first two
    return [f"\x1b[0;{line}m╭{flat}\x1b[{cut}m{a}", middle, f"\x1b[0;{cut}m{b}\x1b[{line}m{flat}╯"] + [" " * wide] * (p - 3)

def bar():
    me = os.ttyname(0)
    look = themes()
    out = lambda s: (sys.stdout.write(look.recolor(s)), sys.stdout.flush())
    if sys.platform == "linux":                           # leet-shell can start this bar without toggle_bar
        with contextlib.suppress(OSError, RuntimeError, StopIteration):
            remember(next(t[0] for t in tab_terminals(me) if t[1] == me), "bar")
    out(f"\x1b]2;{BAR_TITLE}\x07")
    old = termios.tcgetattr(0)
    tty.setraw(0)
    # Ghostty can tell the place in pixels (1016), also left of the bar while a button is held.
    pixels = sys.platform == "darwin"
    out("\x1b[?1049h\x1b[?25l\x1b[?1003h\x1b[?1006h" + "\x1b[?1016h" * pixels)
    hover, note, checked, born = None, "", 0, (os.path.getmtime(SELF), reloaded())
    typing, spy, spied = "", None, 0                         # the block in use before the mouse came to the bar
    dirty, pressed, opened = [True], [0], 0                  # opened: when the last click was dealt with
    icons = dict(WIDGETS + MORE) if nerd() else collections.defaultdict(str, {n: "" for n, _ in WIDGETS + MORE + [("new page", "")]})
    pages, at, stamp = bar_pages(), [0], [0]
    grab = None                                              # the button that was pressed, before it moves
    held, before, slot = None, None, 0                       # the button being dragged, the pages before that, its place
    nav_since, nav_armed, off_since = 0, True, 0

    def shown():
        """The buttons on this page: yours, then the ones that turn the page."""
        names = list(pages[at[0]])
        if held:
            names.insert(min(slot, len(names)), held)
        nav = ["back"] * (at[0] > 0)
        if at[0] < len(pages) - 1:
            nav.append("more")
        elif held and pages[at[0]]:
            nav.append("new page")
        names = names[:max(0, max(1, winsize(me)[0]) - len(nav))]      # a very short block: what fits, and always the way on
        return [(n, icons.get(n, "\uf067")) for n in names + nav]

    def turn(step):
        """Another page, while dragging or not."""
        nonlocal slot
        if at[0] + step == len(pages):
            pages.append([])
        at[0] = max(0, at[0] + step)
        slot = min(slot, len(pages[at[0]]))
        dirty[0] = True

    def drop(keep):
        """Let go of the button: here, or back where it came from."""
        nonlocal pages, held, before
        if keep:
            pages[at[0]].insert(min(slot, len(pages[at[0]])), held)
            here = pages[at[0]]
            pages = [p for p in pages if p]
            at[0] = next(i for i, p in enumerate(pages) if p is here)
            if pages != before[0]:
                save_setting("bar", " | ".join(" ".join(p) for p in pages))
        else:
            pages, at[0] = before
        held = before = None
        dirty[0] = True
    look_at = [time.time() + 2]                              # when to check whether this bar still has a use
    def resized(*_):
        dirty[0], look_at[0] = True, time.time() + 0.6
    signal.signal(signal.SIGWINCH, resized)
    wake, woken = os.pipe()                                  # a new size ends the wait below at once
    for f in (wake, woken):
        os.set_blocking(f, False)
    signal.set_wakeup_fd(woken, warn_on_full_buffer=False)
    touched, helped, painted = time.time(), 0, 0                         # the last key or mouse movement; when the helper was looked at

    def needless():
        """The last block closed, or another bar opened in this tab at the same moment."""
        try:
            terms = tab_terminals(me)
        except Exception:
            return False
        bars = [t[1] for t in terms if t[1] == me or is_bar(t)]
        return bool(terms) and (len(bars) == len(terms) or min(bars) != me)

    def pitch():
        rows = winsize(me)[0]                                # short block: smaller buttons
        return 4 if rows >= 4 * len(shown()) + 1 else 3 if rows >= 3 * len(shown()) else 2 if rows >= 2 * len(shown()) else 1

    need = [0, 0]                                            # how many chats need you, and when that was looked at
    def waiting():
        if time.time() - need[1] > 1.5:
            need[1] = time.time()
            with contextlib.suppress(Exception):
                import states
                need[0] = len(states.waiting())
        return need[0]

    unseen = [False, 0, 3.0]                                 # another tab or app is in front; when that was looked at; where the light stopped
    def resting():
        """leet-closer lists the terminals of the tab you are using. In all others the light waits, to save power."""
        if time.time() - unseen[1] > 0.4:
            unseen[1] = time.time()
            try:
                unseen[0] = me not in open(HOME + "/.cache/leet-blocks/in-sight").read().split()
            except OSError:
                unseen[0] = False
        return unseen[0] and time.time() - touched > 0.4
    calm = [False, 0, False]                                 # fast mode: the light stands still; and maximum saving
    def still():
        if time.time() - calm[1] > 1:
            s = settings()
            calm[:] = "off" == s.get("motion", "on") or s.get("saver") == "on", time.time(), s.get("saver") == "on"
        return calm[0]

    last, dress, bare = [None], [None, 0], [False]
    def draw(whole=False):
        """The buttons, with a band of light rolling down across them."""
        rows, cols, _, _ = winsize(me)
        p, real = pitch(), time.time()
        now = unseen[2] = 3.0 if still() else unseen[2] if resting() else real
        wide = max(3, min(cols, 24))
        left = (cols - wide) // 2 + 1
        span = wide + p * len(shown())
        light = (now * 13) % (span * 1.0 + 26) - 8            # the slow wave over everything
        quick = (now * 20) % (wide + 16) - 4                    # a faster one on the button under the mouse
        s = "\x1b[0m\x1b[2J" if whole else ""
        if real - dress[1] > 3:                              # the wallpaper or a setting may have changed
            themes()
            import widgets
            s_ = themes().effective(settings())
            plain = s_.get("widget-effect") == "none"
            dress[:] = None if plain else widgets.style(), real
            bare[0] = look.minimal() and all(s_.get(k, "auto") in ("auto", "-", "none") for k in ("widget-effect", "widget-border"))
            if bare[0]:
                dress[0] = None
        styled = dress[0] is not None and p > 2                # "leet widgets effect none": the plain ones below
        for i, (name, icon) in enumerate(shown()):
            calls = waiting() if name == "agents" else 0         # its number, in amber
            on, top = i == hover, 1 + i * p
            down = on and real - pressed[0] < 0.15
            lifted = name == held
            nav = name in ("back", "more", "new page")
            lit = on and (not held or nav)
            if styled:                                         # its frame and what moves in it come from widgets.py
                import widgets
                words = (f"{icon} {calls}" if calls else icon, name) if p > 3 else (f"{icon} {name}" + (f" {calls}" if calls else ""),)
                for y, line in enumerate(widgets.button(dress[0], i, words, wide, p, now % 100000, lit, down, bool(calls), lifted)):
                    s += f"\x1b[{top + y};{left}H{line}"
                continue
            if bare[0]:                                         # steel: a word on a faint plate
                for y, line in enumerate(plate(name, calls, wide, p, lit, lifted, nav)):
                    s += f"\x1b[0m\x1b[{top + y};{left}H{line}\x1b[0m"
                continue
            def tile(x):                                        # the glass inside the frame
                if lifted:                                      # the one you are moving
                    return mix((120, 82, 18), (240, 190, 90), math.exp(-((x - quick) / 2.6) ** 2) * 0.4)
                if not lit:
                    return mix((22, 29, 26), (30, 40, 36), x / wide)
                k = math.exp(-((x - quick) / 2.6) ** 2) * 0.5
                return mix((40, 92, 40) if down else (34, 84, 44), (170, 240, 140), k + 0.12 * (1 - x / wide))
            if p > 2:                                           # the frame: its colours turn slowly and a spark runs round it
                around = 2 * (wide + p) - 4
                def frame(x, y):
                    place = x if y == 0 else wide - 1 + y if x == wide - 1 else 2 * wide + p - 3 - x if y == p - 1 else around - y
                    if lifted:
                        base = mix((255, 176, 46), (255, 232, 150), 0.5 + 0.5 * math.sin(6.2832 * place / around + now * 5))
                    else:
                        ring = look.FRAMES.get(look.now().split("-")[0], FRAME)
                        turn_ = (place / around + now * 0.05 + i * 0.09) % 1 * len(ring)
                        base = mix(ring[int(turn_)], ring[(int(turn_) + 1) % len(ring)], turn_ % 1)
                        base = mix((16, 22, 20), base, 1 if lit else 0.35 if nav else 0.6)
                    behind = ((now * (1.1 if lit else 0.28) + i * 0.37) % 1 * around - place) % around   # how long ago the spark was here
                    return ";".join(map(str, mix(base, (240, 255, 235), 0.95 * math.exp(-behind / (3.5 if lit else 2.2)))))
                side = "┃" if lit or lifted else "│"
                edge = "┏━┓┗━┛" if down else "╭━╮╰━╯" if lit or lifted else "╭─╮╰─╯"
                for y in (0, p - 1):
                    a, mid, b = edge[:3] if y == 0 else edge[3:]
                    s += f"\x1b[{top + y};{left}H\x1b[0m" + "".join(f"\x1b[38;2;{frame(x, y)}m{a if x == 0 else b if x == wide - 1 else mid}" for x in range(wide))
            for k, text in enumerate((f"{icon} {calls}" if calls else icon, name) if p > 3 else (f"{icon} {name}" + (f" {calls}" if calls else ""),)):
                y, start = top + (p > 2) + k, (wide - len(text)) // 2 if p > 2 else 0
                s += f"\x1b[{y};{left}H\x1b[0m"
                for x in range(wide):
                    if p > 2 and x in (0, wide - 1):
                        s += f"\x1b[0;38;2;{frame(x, 1 + k)}m{side}"
                        continue
                    ch = text[x - start] if 0 <= x - start < len(text) else " "
                    if p > 2 or lit or lifted:
                        s += f"\x1b[48;2;{';'.join(map(str, tile(x)))}m"
                    if ch != " ":
                        base = (255, 250, 235) if lifted else (245, 255, 240) if lit else (110, 214, 88) if k == 0 and x == start else (196, 212, 194)
                        if calls:
                            base = (255, 190, 60)
                        d = x + (y - 1) * 1.0
                        glow = math.exp(-((d - light) / 2.4) ** 2)
                        s += f"\x1b[1;38;2;{';'.join(map(str, mix(base, (255, 255, 225), glow)))}m"
                    s += ch
                s += "\x1b[0m"
        if len(pages) > 1 and rows > len(shown()) * p + 1:       # which page this is
            dots = " ".join("●" if i == at[0] else "○" for i in range(len(pages)))
            s += f"\x1b[{len(shown()) * p + 1};1H\x1b[0;38;2;120;140;120m{dots.center(cols)[:cols]}"
        if note:
            s += f"\x1b[{len(shown()) * p + 2};1H\x1b[0;31m{note[:cols * 3]}"
        if (s, look.stamp()) != last[0]:                       # the same words in another theme are new too
            last[0] = s, look.stamp()
            s = "\x1b[?2026h" + s + "\x1b[0m\x1b[?2026l"
            if styled:                                         # these have the wallpaper's colours already
                sys.stdout.write(s); sys.stdout.flush()
            else:
                out(s)

    def shrink():
        ident = next(t[0] for t in tab_terminals(me) if t[1] == me)
        for _ in range(6):
            _, cols, x, _ = winsize(me)
            if cols <= BAR_COLS + 1 or not cols:
                break
            # resize_split counts screen points or pixels; halve to be safe, then repeat.
            act(ident, f"resize_split:right,{max(4, int((cols - BAR_COLS) * x / cols / 2))}")
            time.sleep(0.15)
        act(ident, "goto_split:left")

    try:
        try:
            if not os.environ.pop("LEET_AGAIN", ""):
                time.sleep(0.3)
                shrink()
        except Exception as e:
            note = str(e)
        while True:
            if look_at[0] and time.time() > look_at[0] and not held:
                look_at[0] = 0
                if needless():                                 # through Ghostty, or it keeps an empty window open
                    close(next(t[0] for t in tab_terminals(me) if t[1] == me))
                    break
            if dirty[0]:
                dirty[0] = False
                draw(True)
                painted = time.time()
            elif time.time() - painted > 3 or not resting():     # nothing moves while it rests; the number of waiting chats may
                draw()
                painted = time.time()
            now = time.time()
            if held and nav_since and now - nav_since > 0.45:   # resting on back or more turns the page
                name = shown()[hover][0] if hover is not None and hover < len(shown()) else ""
                nav_since, nav_armed = 0, False                 # once, until the pointer has left the button
                if name in ("back", "more", "new page"):
                    turn(-1 if name == "back" else 1)
            if held and off_since and now - off_since > 0.35:   # over the terminal: one page back
                off_since = now + 1.0                           # and another, if you stay there
                if at[0]:
                    turn(-1)
            if now - checked > 5 or now - checked > 0.5 and reloaded() != born[1]:
                checked = now
                if now - helped > (60 if calm[2] else 30 if resting() else 5):
                    helped = now
                    keep_closer()
                try:                                            # arranged in another window?
                    changed = os.path.getmtime(SETTINGS)
                except OSError:
                    changed = 0
                if born != (os.path.getmtime(SELF), reloaded()) and not held and not grab:      # a newer Leet Terminal, or leet reload: be that one
                    out("\x1b[?1016l\x1b[?1003l\x1b[?1006l\x1b[?1049l")
                    termios.tcsetattr(0, termios.TCSADRAIN, old)
                    os.environ["LEET_AGAIN"] = "1"            # it has its size and place already
                    os.execv(sys.executable, [sys.executable, SELF] + sys.argv[1:])
                if changed != stamp[0] and not held and not grab:
                    stamp[0] = changed
                    if bar_pages() != pages:
                        pages, at[0], hover = bar_pages(), 0, None
                        dirty[0] = True
            # 14 pictures a second; when the light stands still, one look now and then, and at once when you use it
            rest = 0.07 if held or now - touched < 0.4 or not still() and not resting() else 0.5 if not still() else 0.3 if look_at[0] else 5 if calm[2] else 1.5
            ready = select.select([0, wake], [], [], rest)[0]
            if wake in ready:
                with contextlib.suppress(BlockingIOError):
                    os.read(wake, 512)
            if 0 not in ready:
                continue
            touched = time.time()
            data = os.read(0, 4096).decode("utf-8", "ignore")
            if held and data == "\x1b":                        # Esc: put it back
                drop(False)
                grab = None
                continue
            if data in ("q", "\x03"):
                return
            if spy and spy.poll() is not None:
                seen = spy.communicate()[0].decode().split("\t")
                typing, spy = seen[0] if seen[-1].strip() != me else typing, None
            if sys.platform == "darwin" and not spy and not held and time.time() - spied > 1 and "\x1b[<35" in data:
                spied = time.time()
                spy = subprocess.Popen(["/usr/bin/osascript", "-e", ghostty(FOCUSED, me), me], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            for b, col, row, kind in re.findall(r"\x1b\[<(\d+);(-?\d+);(-?\d+)([Mm])", data):
                b, col, row = int(b), int(col), int(row)
                if pixels:
                    high, wide_, px, py = winsize(me)
                    col, row = math.floor(col * wide_ / max(1, px)) + 1, math.floor(row * high / max(1, py)) + 1
                off = col < 1 if pixels else col <= 1               # left of the bar: over the terminal
                spot = (row - 1) // pitch()
                i = spot if 0 <= spot < len(shown()) and not off else None
                if i != hover:
                    hover = i
                if b == 0 and kind == "M":
                    grab = shown()[i][0] if i is not None else None
                if b == 35 and (held or grab):                      # the release happened where we could not see it
                    if held:
                        drop(False)
                    grab = None
                if b == 32 and grab in icons and grab not in ("back", "more") and not held and (off or i is None or shown()[i][0] != grab):
                    before = ([list(p) for p in pages], at[0])
                    slot = pages[at[0]].index(grab)
                    pages[at[0]].remove(grab)
                    held, nav_since, nav_armed, off_since = grab, 0, True, 0
                    dirty[0] = True
                if held and b == 32:
                    off_since = (off_since or time.time()) if off else 0
                    name = shown()[i][0] if i is not None else ""
                    if name in ("back", "more", "new page"):
                        nav_since = (nav_since or time.time()) if nav_armed else 0
                    else:
                        nav_since, nav_armed = 0, True
                        if not off:
                            new = max(0, min(spot, len(pages[at[0]])))
                            if new != slot:
                                slot, dirty[0] = new, True
                    continue
                if held and b == 0 and kind == "m":
                    drop(not off)
                    grab = None
                    continue
                if b == 0 and kind == "M":
                    pressed[0] = time.time()
                    draw()
                same, grab = i is not None and grab == shown()[i][0], None if kind == "m" else grab
                if b == 0 and kind == "m" and same:
                    try:
                        name = shown()[i][0]
                        if name in ("more", "back"):
                            turn(1 if name == "more" else -1)
                            hover = None
                        elif time.time() - opened > 0.5:       # not the second half of a double click, which waited while the first one opened it
                            if name in ("attach", "menu") and spy:
                                seen = spy.communicate(timeout=5)[0].decode().split("\t")
                                typing, spy = seen[0] if seen[-1].strip() != me else typing, None
                            if name == "menu":                 # apart: it may ask something, and the bar goes on
                                was = next((t[1] for t in tab_terminals(me) if t[0] == typing), me)
                                subprocess.Popen([sys.executable, SELF, "back"], env={**os.environ, "LEET_TTY": was}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                            else:
                                open_block(name, me, typing if name == "attach" else "")
                        note = ""
                    except Exception as e:
                        note = str(e)
                    dirty[0], opened = True, time.time()
    finally:
        out("\x1b[?1016l\x1b[?1003l\x1b[?1006l\x1b[?25h\x1b[?1049l")
        termios.tcsetattr(0, termios.TCSADRAIN, old)
