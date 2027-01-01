"""The widget bar: the narrow column of buttons. Clicks, dragging a button, its pages, and what moves on it."""
import contextlib, math, os, re, select, signal, subprocess, sys, termios, time, tty
from base import HOME, SELF, SETTINGS, reloaded, save_setting, settings
from looks import themes
from tabs import BAR_COLS, BAR_TITLE, MORE, WIDGETS, act, bar_pages, close, ghostty, is_bar, keep_closer, nerd, open_block, remember, tab_terminals, winsize
import toolbar_draw

FRAME, mix = toolbar_draw.FRAME, toolbar_draw.mix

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
    """The rows of a steel button, with colours and corners for this terminal."""
    colour = (240, 190, 90) if lifted else themes().GLOW if lit else themes().GHOST
    corners = "\U0001fba2\U0001fba1" if sys.platform == "darwin" else "╮╰"
    return toolbar_draw.steel(name, calls, wide, p, lit, lifted, nav, colour, corners)

class Pages:
    """The button order, including a move that has not yet been saved."""
    def __init__(self, pages):
        self.pages, self.at = pages, 0
        self.held, self.slot, self.before = None, 0, None

    @property
    def current(self):
        return self.pages[self.at]

    def shown(self, room):
        names = list(self.current)
        if self.held:
            names.insert(self.slot, self.held)
        nav = ["back"] if self.at else []
        if self.at < len(self.pages) - 1:
            nav.append("more")
        elif self.held and self.current:
            nav.append("new page")
        # Even the shortest bar keeps the way to the next page.
        return names[:max(0, max(1, room) - len(nav))] + nav

    def turn(self, step):
        if self.at + step == len(self.pages):
            self.pages.append([])
        self.at = max(0, self.at + step)
        self.slot = min(self.slot, len(self.current))

    def take(self, name):
        self.before = ([list(p) for p in self.pages], self.at)
        self.slot = self.current.index(name)
        self.current.pop(self.slot)
        self.held = name

    def drop(self, keep, save):
        if keep:
            here = self.current
            here.insert(self.slot, self.held)
            self.pages = [p for p in self.pages if p]
            self.at = next(i for i, p in enumerate(self.pages) if p is here)
            if self.pages != self.before[0]:
                save("bar", " | ".join(" ".join(p) for p in self.pages))
        else:
            self.pages, self.at = self.before
        self.held = self.before = None

class Bar:
    """One terminal, its mouse and the times at which it needs attention."""
    def __init__(self):
        self.me, self.look = os.ttyname(0), themes()
        self.hover, self.grab, self.note = None, None, ""
        self.typing, self.spy, self.spied = "", None, 0
        self.nav_since, self.nav_armed, self.off_since = 0, True, 0
        self.dirty, self.pressed, self.opened = True, 0, 0
        self.checked = self.helped = self.painted = self.stamp = 0
        self.need, self.need_checked = 0, 0
        self.unseen, self.sight_checked, self.light_time = False, 0, 3.0
        self.calm, self.motion_checked, self.saver = False, 0, False
        self.last, self.style, self.style_checked, self.bare = None, None, 0, False

    def out(self, text):
        sys.stdout.write(self.look.recolor(text))
        sys.stdout.flush()

    def start(self):
        self.born = os.path.getmtime(SELF), reloaded()
        if nerd():
            self.icons = dict(WIDGETS + MORE)
        else:
            self.icons = {name: "" for name, _ in WIDGETS + MORE}
            self.icons["new page"] = ""
        self.order = Pages(bar_pages())
        self.look_at = time.time() + 2
        signal.signal(signal.SIGWINCH, self.resized)
        self.wake, woken = os.pipe()  # A resize must end the wait for input.
        for fd in (self.wake, woken):
            os.set_blocking(fd, False)
        signal.set_wakeup_fd(woken, warn_on_full_buffer=False)
        self.touched = time.time()
        try:
            if not os.environ.pop("LEET_AGAIN", ""):
                time.sleep(0.3)
                self.shrink()
        except Exception as e:
            self.note = str(e)

    def resized(self, *_):
        self.dirty, self.look_at = True, time.time() + 0.6

    def needless(self):
        """Close a lone bar, or the extra bar if two opened together."""
        try:
            terms = tab_terminals(self.me)
        except Exception:
            return False
        bars = [t[1] for t in terms if t[1] == self.me or is_bar(t)]
        return bool(terms) and (len(bars) == len(terms) or min(bars) != self.me)

    def shrink(self):
        ident = next(t[0] for t in tab_terminals(self.me) if t[1] == self.me)
        for _ in range(6):
            _, cols, width, _ = winsize(self.me)
            if cols <= BAR_COLS + 1 or not cols:
                break
            # The split counts points or pixels. Halve the distance and check again.
            act(ident, f"resize_split:right,{max(4, int((cols - BAR_COLS) * width / cols / 2))}")
            time.sleep(0.15)
        act(ident, "goto_split:left")

    def shown(self):
        return self.order.shown(winsize(self.me)[0])

    def pitch(self):
        rows = winsize(self.me)[0]
        if rows >= 4 * len(self.shown()) + 1:
            return 4
        if rows >= 3 * len(self.shown()):
            return 3
        return 2 if rows >= 2 * len(self.shown()) else 1

    def waiting(self):
        if time.time() - self.need_checked > 1.5:
            self.need_checked = time.time()
            with contextlib.suppress(Exception):
                import states
                self.need = len(states.waiting())
        return self.need

    def resting(self):
        """Let the light rest when another tab or app is in front."""
        if time.time() - self.sight_checked > 0.4:
            self.sight_checked = time.time()
            try:
                with open(HOME + "/.cache/leet-blocks/in-sight") as f:
                    self.unseen = self.me not in f.read().split()
            except OSError:
                self.unseen = False
        return self.unseen and time.time() - self.touched > 0.4

    def still(self):
        if time.time() - self.motion_checked > 1:
            s = settings()
            self.calm = s.get("motion", "on") == "off" or s.get("saver") == "on"
            self.motion_checked = time.time()
            self.saver = s.get("saver") == "on"
        return self.calm

    def draw(self, whole=False):
        rows, cols, _, _ = winsize(self.me)
        p, real = self.pitch(), time.time()
        now = self.light_time = 3.0 if self.still() else self.light_time if self.resting() else real
        wide = max(3, min(cols, 24))
        left = (cols - wide) // 2 + 1
        span = wide + p * len(self.shown())
        light = (now * 13) % (span * 1.0 + 26) - 8
        text = "\x1b[0m\x1b[2J" if whole else ""
        if real - self.style_checked > 3:
            themes()
            import widgets
            s = themes().effective(settings())
            self.style = None if s.get("widget-effect") == "none" else widgets.style()
            self.style_checked = real
            self.bare = self.look.minimal() and all(s.get(k, "auto") in ("auto", "-", "none") for k in ("widget-effect", "widget-border"))
            if self.bare:
                self.style = None
        styled = self.style is not None and p > 2
        for i, name in enumerate(self.shown()):
            icon = self.icons.get(name, "\uf067")
            calls = self.waiting() if name == "agents" else 0
            on = i == self.hover
            down = on and real - self.pressed < 0.15
            lifted = name == self.order.held
            nav = name in ("back", "more", "new page")
            lit = on and (not self.order.held or nav)
            button = toolbar_draw.Button(name, icon, calls, i, wide, p, left, lit, down, lifted)
            if styled:
                text += toolbar_draw.styled(button, self.style, now)
            elif self.bare:
                lines = plate(name, calls, wide, p, lit, lifted, nav)
                text += "".join(f"\x1b[0m{button.cursor(y)}{line}\x1b[0m" for y, line in enumerate(lines))
            else:
                ring = self.look.FRAMES.get(self.look.now().split("-")[0], FRAME) if p > 2 and not lifted else FRAME
                text += toolbar_draw.glass(button, now, light, ring, nav)
        if len(self.order.pages) > 1 and rows > len(self.shown()) * p + 1:
            dots = " ".join("●" if i == self.order.at else "○" for i in range(len(self.order.pages)))
            text += f"\x1b[{len(self.shown()) * p + 1};1H\x1b[0;38;2;120;140;120m{dots.center(cols)[:cols]}"
        if self.note:
            text += f"\x1b[{len(self.shown()) * p + 2};1H\x1b[0;31m{self.note[:cols * 3]}"
        if (text, self.look.stamp()) != self.last:
            self.last = text, self.look.stamp()
            text = "\x1b[?2026h" + text + "\x1b[0m\x1b[?2026l"
            if styled:  # The styled buttons already have the wallpaper's colours.
                sys.stdout.write(text)
                sys.stdout.flush()
            else:
                self.out(text)

    def turn(self, step):
        self.order.turn(step)
        self.dirty = True

    def drop(self, keep):
        self.order.drop(keep, save_setting)
        self.grab, self.dirty = None, True

    def refresh(self, now):
        """Look for a newer program or a button order saved in another window."""
        self.checked = now
        if now - self.helped > (60 if self.saver else 30 if self.resting() else 5):
            self.helped = now
            keep_closer()
        try:
            changed = os.path.getmtime(SETTINGS)
        except OSError:
            changed = 0
        if self.born != (os.path.getmtime(SELF), reloaded()) and not self.order.held and not self.grab:
            self.out("\x1b[?1016l\x1b[?1003l\x1b[?1006l\x1b[?1049l")
            termios.tcsetattr(0, termios.TCSADRAIN, self.old)
            os.environ["LEET_AGAIN"] = "1"                 # it has its size and place already
            os.execv(sys.executable, [sys.executable, SELF] + sys.argv[1:])
        if changed != self.stamp and not self.order.held and not self.grab:
            self.stamp = changed
            if bar_pages() != self.order.pages:
                self.order.pages, self.order.at, self.hover = bar_pages(), 0, None
                self.dirty = True

    def tick(self):
        """Paint and poll what is due, then say how long input can wait, or None to close."""
        if self.look_at and time.time() > self.look_at and not self.order.held:
            self.look_at = 0
            if self.needless():                            # closed through Ghostty, or it keeps an empty window open
                close(next(t[0] for t in tab_terminals(self.me) if t[1] == self.me))
                return None
        if self.dirty:
            self.dirty = False
            self.draw(True)
            self.painted = time.time()
        elif time.time() - self.painted > 3 or not self.resting():      # nothing moves while it rests, but the number of waiting chats may
            self.draw()
            self.painted = time.time()
        now = time.time()
        if self.order.held and self.nav_since and now - self.nav_since > 0.45:
            name = self.shown()[self.hover] if self.hover is not None and self.hover < len(self.shown()) else ""
            self.nav_since, self.nav_armed = 0, False  # Once, until the pointer leaves the button.
            if name in ("back", "more", "new page"):
                self.turn(-1 if name == "back" else 1)
        if self.order.held and self.off_since and now - self.off_since > 0.35:
            self.off_since = now + 1.0                     # over the terminal: another page back if you stay there
            if self.order.at:
                self.turn(-1)
        if now - self.checked > 5 or now - self.checked > 0.5 and reloaded() != self.born[1]:
            self.refresh(now)
        # 14 pictures a second. When the light stands still: a look now and then, and at once when you use it.
        if self.order.held or now - self.touched < 0.4 or not self.still() and not self.resting():
            return 0.07
        if not self.still():
            return 0.5
        return 0.3 if self.look_at else 5 if self.saver else 1.5

    def read_focus(self, **wait):
        seen = self.spy.communicate(**wait)[0].decode().split("\t")
        if seen[-1].strip() != self.me:
            self.typing = seen[0]
        self.spy = None

    def click(self, i):
        try:
            name = self.shown()[i]
            if name in ("more", "back"):
                self.turn(1 if name == "more" else -1)
                self.hover = None
            elif time.time() - self.opened > 0.5:  # Ignore a second click queued while the first opened the block.
                if name in ("attach", "menu") and self.spy:
                    self.read_focus(timeout=5)
                if name == "menu":
                    was = next((t[1] for t in tab_terminals(self.me) if t[0] == self.typing), self.me)
                    subprocess.Popen([sys.executable, SELF, "back"], env={**os.environ, "LEET_TTY": was}, start_new_session=True,
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                else:
                    open_block(name, self.me, self.typing if name == "attach" else "")
            self.note = ""
        except Exception as e:
            self.note = str(e)
        self.dirty, self.opened = True, time.time()

    def mouse(self, button, col, row, kind):
        if self.pixels:                                    # Ghostty tells the place in pixels, also left of the bar during a drag
            rows, cols, px, py = winsize(self.me)
            col = math.floor(col * cols / max(1, px)) + 1
            row = math.floor(row * rows / max(1, py)) + 1
        off = col < 1 if self.pixels else col <= 1
        spot = (row - 1) // self.pitch()
        i = self.hover = spot if 0 <= spot < len(self.shown()) and not off else None
        if button == 0 and kind == "M":
            self.grab = self.shown()[i] if i is not None else None
        if button == 35 and (self.order.held or self.grab):  # The release happened outside the bar.
            if self.order.held:
                self.drop(False)
            self.grab = None
        if button == 32 and self.grab in self.icons and self.grab not in ("back", "more") and not self.order.held:
            if off or i is None or self.shown()[i] != self.grab:
                self.order.take(self.grab)
                self.nav_since, self.nav_armed, self.off_since = 0, True, 0
                self.dirty = True
        if self.order.held and button == 32:
            self.off_since = (self.off_since or time.time()) if off else 0
            name = self.shown()[i] if i is not None else ""
            if name in ("back", "more", "new page"):
                self.nav_since = (self.nav_since or time.time()) if self.nav_armed else 0
            else:
                self.nav_since, self.nav_armed = 0, True
                if not off:
                    slot = max(0, min(spot, len(self.order.current)))
                    if slot != self.order.slot:
                        self.order.slot, self.dirty = slot, True
            return
        if self.order.held and button == 0 and kind == "m":
            self.drop(not off)
            return
        if button == 0 and kind == "M":
            self.pressed = time.time()
            self.draw()
        same = i is not None and self.grab == self.shown()[i]
        if kind == "m":
            self.grab = None
            if button == 0 and same:
                self.click(i)

    def run(self):
        if sys.platform == "linux":  # leet-shell can start the bar without toggle_bar.
            with contextlib.suppress(OSError, RuntimeError, StopIteration):
                remember(next(t[0] for t in tab_terminals(self.me) if t[1] == self.me), "bar")
        self.out(f"\x1b]2;{BAR_TITLE}\x07")
        self.old = termios.tcgetattr(0)
        try:
            tty.setraw(0)
            self.pixels = sys.platform == "darwin"
            self.out("\x1b[?1049h\x1b[?25l\x1b[?1003h\x1b[?1006h" + "\x1b[?1016h" * self.pixels)
            self.start()
            while True:
                rest = self.tick()
                if rest is None:
                    break
                ready = select.select([0, self.wake], [], [], rest)[0]
                if self.wake in ready:
                    with contextlib.suppress(BlockingIOError):
                        os.read(self.wake, 512)
                if 0 not in ready:
                    continue
                self.touched = time.time()
                data = os.read(0, 4096).decode("utf-8", "ignore")
                if self.order.held and data == "\x1b":
                    self.drop(False)
                    continue
                if data in ("q", "\x03"):
                    return
                if self.spy and self.spy.poll() is not None:
                    self.read_focus()
                if sys.platform == "darwin" and not self.spy and not self.order.held and time.time() - self.spied > 1 and "\x1b[<35" in data:
                    self.spied = time.time()
                    args = ["/usr/bin/osascript", "-e", ghostty(FOCUSED, self.me), self.me]
                    self.spy = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                for b, col, row, kind in re.findall(r"\x1b\[<(\d+);(-?\d+);(-?\d+)([Mm])", data):
                    self.mouse(int(b), int(col), int(row), kind)
        finally:
            try:
                self.out("\x1b[?1016l\x1b[?1003l\x1b[?1006l\x1b[?25h\x1b[?1049l")
            finally:
                termios.tcsetattr(0, termios.TCSADRAIN, self.old)

def bar():
    Bar().run()
