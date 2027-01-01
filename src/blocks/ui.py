"""A small toolkit for clickable terminal blocks: buttons, questions, menus.
Used by notes.py and every page (page.py). Plain Python 3.8, nothing to install."""
import codecs, os, re, select, shutil, signal, sys, termios, textwrap, time, tty, unicodedata
try:
    from themes import recolor, stamp
except ImportError:                                      # a computer without the themes
    recolor, stamp = lambda s: s, lambda: None

GREEN, TEXT, DIM, BOLD = "38;2;110;214;88", "38;2;222;230;220", "38;2;150;164;150", "1;38;2;245;255;240"
AMBER, RED, BLUE = "38;2;236;190;92", "38;2;240;112;100", "38;2;120;180;240"
TILE, TILE_ON, PANEL = "48;2;36;45;38", "48;2;52;122;48", "48;2;27;33;29"
PICKED = "48;2;48;98;160"                                # selected words
PHONE = "com.termux" in os.environ.get("PREFIX", "") or bool(os.environ.get("LEET_TOUCH"))
KEYS = {"A": "up", "B": "down", "C": "right", "D": "left", "H": "home", "F": "end", "Z": "backtab",
        "3~": "delete", "5~": "pageup", "6~": "pagedown", "9005~": "selectall", "1~": "home", "4~": "end"}
CTRL = {"\r": "enter", "\n": "enter", "\t": "tab", "\x7f": "backspace", "\x08": "backspace", "\x1b": "esc"}

HOME = os.path.expanduser("~")
KEYBOARD = "No keyboard? Tap its key below."

def wide(ch):
    if ch < "\u0300":
        return 1
    if unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in "WF" else 1

def width(s):
    return sum(map(wide, s))

def clean(s):
    """No control characters: text from a file must never steer the terminal."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", s.replace("\t", "    "))

def ago(t):
    s = max(0, time.time() - t)
    for n, unit in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if s >= n:
            return f"{int(s // n)} {unit}{'s' if s >= 2 * n else ''} ago"
    return "just now"

def short(p):
    return p.replace(HOME, "~", 1)

def local(s):
    """The keys and words of this computer: on Windows and Linux, Alt stands in for Cmd."""
    if sys.platform == "darwin":
        return s
    for a, b in (("Cmd Option", "Ctrl Alt"), ("Cmd", "Alt"), ("Auto follows the Mac.", "Auto is dark here."), ("A Mac notification; click it to go to that chat.", "A notification.")):
        s = s.replace(a, b)
    return s

def ground(style):
    """The background part of a style."""
    i = style.find("48;2;")
    return ";".join(style[i:].split(";")[:5]) if i >= 0 else ""

def cut(s, n):
    if width(s) <= n:
        return s
    out = ""
    for ch in s:
        if width(out + ch) > n - 1:
            break
        out += ch
    return out + "…" if n > 0 else ""

class UI:
    def __init__(self, title):
        self.title, self.buf, self.mouse, self.last, self.look = title, "", (-1, -1), None, None
        self.decode = codecs.getincrementaldecoder("utf-8")("ignore").decode
        self.resized, self.down = True, (-9, -9)
        self.frame()

    def __enter__(self):
        try:
            self.old = termios.tcgetattr(0)
        except termios.error:                              # from a pipe or a script
            sys.exit("This page needs a terminal: run it in one, without a pipe.")
        tty.setraw(0)
        signal.signal(signal.SIGWINCH, lambda *_: setattr(self, "resized", True))
        for s in (signal.SIGHUP, signal.SIGTERM):          # the block was closed: leave in good order
            signal.signal(s, lambda *_: sys.exit(0))
        self.out(f"\x1b]2;{self.title}\x07\x1b[?1049h\x1b[?25l\x1b[?1003h\x1b[?1006h\x1b[?2004h")
        return self

    def __exit__(self, *_):
        try:
            self.out("\x1b[0m\x1b[?2004l\x1b[?1003l\x1b[?1006l\x1b[?25h\x1b[?1049l")
            termios.tcsetattr(0, termios.TCSAFLUSH, self.old)
        except (OSError, termios.error):
            pass

    def out(self, s):
        sys.stdout.write(recolor(s))
        sys.stdout.flush()

    # ---- drawing
    def frame(self):
        self.w, self.h = shutil.get_terminal_size() if not sys.stdout.isatty() else os.get_terminal_size(1)
        self.cells = [[(" ", "")] * self.w for _ in range(self.h)]
        self.hits, self.cursor = [], None
        self.touch = PHONE or (self.w < 62 and self.h >= 30)      # room for fingers: tall buttons and rows

    def put(self, x, y, text, style=TEXT, room=None):
        first = x
        for ch in clean(cut(text, room) if room is not None else text):
            n = wide(ch)
            if n == 0 and x > first and 0 <= y < self.h and unicodedata.category(ch) != "Cf" and not "\ufe00" <= ch <= "\ufe0f":
                at = x - 1 if self.cells[y][x - 1][0] else x - 2      # an accent of its own: it goes with the letter before it
                self.cells[y][at] = (self.cells[y][at][0] + ch, self.cells[y][at][1])
            if n == 0 or not (0 <= y < self.h) or x < 0 or x + n > self.w:
                continue
            if "48;2" not in style:                         # no background of its own: keep the one that is there
                style = (style + ";" + ground(self.cells[y][x][1])).strip(";")
            self.cells[y][x] = (ch, style)
            if n == 2:
                self.cells[y][x + 1] = ("", style)
            x += n
        return x

    def hit(self, x, y, w, action, h=1):
        self.hits.append((x, y, x + w, y + h, action))

    def over(self, x, y, w, h=1):
        return x <= self.mouse[0] < x + w and y <= self.mouse[1] < y + h

    def button(self, x, y, label, action, color=GREEN, tall=False):
        n = width(label) + 2
        on = self.over(x, y, n, 3 if tall else 1)
        tile = TILE_ON if on else TILE
        if tall:                                           # three lines high, with soft corners
            self.put(x, y, "▄" * n, tile[1:].replace("8;2", "38;2", 1))
            self.put(x, y + 2, "▀" * n, tile[1:].replace("8;2", "38;2", 1))
        self.put(x, y + tall, f" {label} ", f"1;{BOLD if on else color};{tile}")
        self.hit(x, y, n, action, 3 if tall else 1)
        return x + n + 1

    def buttons(self, x, y, items, right=None):
        """A row of buttons that continues on the next line when it is full. Returns the next free line."""
        start, right, high = x, right or self.w, 3 if self.touch else 1
        for label, action, *color in items:
            if x > start and x + width(label) + 2 > right:
                x, y = start, y + high
            x = self.button(x, y, label, action, *(color or [GREEN]), tall=self.touch)
        return y + high

    def fill(self, x, y, w, h, back):
        for r in range(max(0, y), min(self.h, y + h)):
            for c in range(max(0, x), min(self.w, x + w)):
                self.cells[r][c] = (" ", back)

    def link(self, x, y, label, action, color=DIM):
        """A quiet button: words only, until the mouse is on it."""
        n = width(label)
        self.put(x, y, label, "1;" + BOLD if self.over(x - 1, y, n + 2) else color)
        self.hit(x - 1, y, n + 2, action)
        return x + n + 3

    def bar(self, items):
        """Large buttons side by side along the bottom, for a thumb."""
        y, n = self.h - 3, len(items)
        for i, (label, action, *color) in enumerate(items):
            a, b = self.w * i // n, self.w * (i + 1) // n
            self.fill(a, y, b - a - (i < n - 1), 3, TILE)
            label = cut(label, b - a - 1)
            self.put(a + (b - a - 1 - width(label)) // 2, y + 1, label, "1;" + (color or [GREEN])[0])
            self.hit(a, y, b - a, action, 3)

    def box(self, x, y, w, h):
        for r in range(y, min(self.h, y + h)):
            self.put(x, r, " " * w, PANEL)

    def flush(self):
        s, lines, look = "", [], stamp()
        if look != self.look:                              # another theme: lines that say the same have other colours now
            self.look, self.last = look, None
        if self.resized or not self.last or len(self.last) != self.h:
            s, self.last, self.resized = "\x1b[0m\x1b[2J", [None] * self.h, False
        for y, row in enumerate(self.cells):
            l, now = "", None
            for ch, style in row:
                if style != now:
                    l += f"\x1b[0;{style}m" if style else "\x1b[0m"
                    now = style
                l += ch
            lines.append(l)
            if l != self.last[y]:
                s += f"\x1b[{y + 1};1H{l}"
        self.last = lines
        c = f"\x1b[0m\x1b[{self.cursor[1] + 1};{self.cursor[0] + 1}H\x1b[?25h" if self.cursor else "\x1b[0m\x1b[?25l"
        if s or c != getattr(self, "caret", ""):
            self.caret = c
            self.out("\x1b[?2026h\x1b[?7l" + s + "\x1b[?7h" + c + "\x1b[?2026l")

    # ---- input: ("key", name) ("text", s) ("paste", s) ("click", x, y) ("wheel", n, x, y) ("move",) ("tick",)
    def event(self, wait=0.5):
        while True:
            e = self.parse()
            if e:
                return e
            if self.resized:
                return ("tick",)
            try:
                ready = select.select([0], [], [], 0.04 if self.buf else wait)[0]
            except InterruptedError:
                continue
            if ready:
                data = os.read(0, 65536)
                if not data:
                    sys.exit(0)
                self.buf += self.decode(data)
            elif self.buf.startswith("\x1b[200~"):
                continue                                   # the rest of a paste is on its way
            elif self.buf:
                self.buf = self.buf[1:]                    # a lone Escape
                return ("key", "esc")
            else:
                return ("tick",)

    def parse(self):
        b = self.buf
        if not b:
            return None
        if b[0] != "\x1b":
            if b[0] in CTRL:
                self.buf = b[1:]
                return ("key", CTRL[b[0]])
            if b[0] < " ":
                self.buf = b[1:]
                return ("key", "ctrl-" + chr(ord(b[0]) + 96))
            t = re.match(r"[^\x00-\x1f\x7f]+", b)[0]
            self.buf = b[len(t):]
            return ("text", t)
        m = re.match(r"\x1b\[200~(.*?)\x1b\[201~", b, re.S)
        if m:
            self.buf = b[m.end():]
            return ("paste", m[1].replace("\r\n", "\n").replace("\r", "\n"))
        if b.startswith("\x1b[200~"):
            return None
        m = re.match(r"\x1b\[<(\d+);(\d+);(\d+)([Mm])", b)
        if m:
            self.buf = b[m.end():]
            k, x, y = int(m[1]), int(m[2]) - 1, int(m[3]) - 1
            self.mouse = (x, y)
            if k in (64, 65):
                self.mouse = (-1, -1) if self.touch else self.mouse
                n = 1 if self.touch else 3                 # a swipe sends one step for each line the finger moves
                return ("wheel", -n if k == 64 else n, x, y)
            if k == 0 and m[4] == "M":
                self.down = (x, y)
            if k == 0 and m[4] == "m" and max(abs(x - self.down[0]), abs(y - self.down[1])) < 2:   # not a drag
                if self.touch:                             # a finger does not hover
                    self.mouse = (-1, -1)
                return ("click", x, y)
            return ("move",)
        m = re.match(r"\x1b(?:\[|O)([\d;]*)([A-Za-z~])", b)
        if m:
            self.buf = b[m.end():]
            n, _, mod = m[1].partition(";")
            name = KEYS.get(m[2] if m[2] != "~" else n + "~", "")
            if mod in ("3", "5") and name in ("left", "right"):
                name = "word" + name
            return ("key", name)
        if len(b) > 1 and b[1] not in "[O":
            self.buf = b[2:]
            return ("key", {"a": "selectall", "b": "wordleft", "f": "wordright", "\x7f": "wordback"}.get(b[1], ""))
        return None

    def clicked(self, e):
        """The action of the button under a click."""
        for x, y, x2, y2, action in reversed(self.hits):
            if x <= e[1] < x2 and y <= e[2] < y2:
                return action

    def copy(self, text):
        import base64, subprocess, sys
        if text and sys.platform == "darwin":
            subprocess.run(["/usr/bin/pbcopy"], input=text.encode(), env={**os.environ, "LC_ALL": "en_US.UTF-8"})
        elif text:
            self.out(f"\x1b]52;c;{base64.b64encode(text.encode()).decode()}\x07")

    # ---- questions, drawn over what is on the screen
    def over_screen(self):
        self.saved = [r[:] for r in self.cells]
        return [[(ch, ("38;2;84;94;84;" + ground(st)).strip(";")) for ch, st in r] for r in self.cells]

    def ask(self, question, text="", hint="Return to accept, Esc to cancel"):
        """A line of text, or None."""
        back, at, whole = self.over_screen(), len(text), False
        while True:
            self.frame()
            if len(back) == self.h and len(back[0]) == self.w:
                self.cells = [r[:] for r in back]
            w = min(self.w, 64)
            x, y = (self.w - w) // 2, max(0, self.h // 2 - 3)
            t = self.touch
            self.box(x, y, w, 9 if t else 6)
            self.put(x + 2, y + 1, question, f"{BOLD};{PANEL}", w - 4)
            first = max(0, at - (w - 6))
            self.put(x + 2, y + 2, " " * (w - 4), TILE)
            end = self.put(x + 2, y + 2, text[first:at], f"{TEXT};{PICKED if whole else TILE}", w - 4)
            self.put(end, y + 2, text[at:], f"{TEXT};{TILE}", max(0, x + w - 2 - end))
            self.cursor = (min(end, self.w - 1), min(y + 2, self.h - 1))
            n = self.button(x + 2, y + 4, "  OK  " if t else "OK", "ok", tall=t)
            n = self.button(n, y + 4, "Cancel", "cancel", DIM, tall=t)
            if t:
                self.put(x + 2, y + 7, KEYBOARD if PHONE else hint, f"{DIM};{PANEL}", w - 4)
            else:
                self.put(n, y + 4, hint, f"{DIM};{PANEL}", max(0, x + w - n - 1))
            self.flush()
            e = self.event()
            a = self.clicked(e) if e[0] == "click" else None
            if whole and (e[0] in ("text", "paste") or e in (("key", "backspace"), ("key", "delete"))):
                text, at = "", 0
            whole = whole and e[0] in ("move", "tick")
            if e == ("key", "selectall"):
                whole, at = bool(text), len(text)
                self.copy(text)
            elif e[0] in ("text", "paste"):
                new = e[1].replace("\n", " ")
                text, at = text[:at] + new + text[at:], at + len(new)
            elif a == "ok" or e == ("key", "enter"):
                return text.strip()
            elif a == "cancel" or e in (("key", "esc"), ("key", "ctrl-c")):
                return None
            elif e[0] == "key":
                k = e[1]
                if k == "backspace" and at:
                    text, at = text[:at - 1] + text[at:], at - 1
                elif k == "ctrl-u":
                    text, at = text[at:], 0
                elif k == "delete":
                    text = text[:at] + text[at + 1:]
                at = {"left": max(0, at - 1), "right": min(len(text), at + 1), "home": 0, "end": len(text)}.get(k, at)

    def choose(self, question, options):
        """Click one of [(label, value)], or press its number. None if cancelled (last_choice too)."""
        self.last_choice = None
        back, pick, top = self.over_screen(), 0, 0
        while True:
            self.frame()
            if len(back) == self.h and len(back[0]) == self.w:
                self.cells = [r[:] for r in back]
            w = min(self.w, max([width(l) for l in question.split("\n")] + [width(l) + 5 for l, _ in options]) + 6)
            high = 1
            if self.touch:                                 # taller choices, if they fit
                w, high = min(self.w, max(w, 40)), 3 if len(options) * 3 + 5 <= self.h else 2
            asks = [x for l in question.split("\n") for x in textwrap.wrap(clean(l), max(10, w - 4)) or [""]]
            asks = asks[:max(1, self.h - 4 - min(len(options), 3) * high)]      # the choices always have room
            down = len(asks) - 1
            show = max(1, min(len(options), (self.h - 5 - down) // high))
            top = max(min(top, pick), pick - show + 1)
            x, y = (self.w - w) // 2, max(0, (self.h - show * high - 5 - down) // 2)
            self.box(x, y, w, show * high + 4 + down)
            for i, l in enumerate(asks):
                self.put(x + 2, y + 1 + i, l, f"{BOLD if not i else TEXT};{PANEL}", w - 4)
            for i in range(top, top + show):
                r = y + 3 + down + (i - top) * high
                if self.over(x + 1, r, w - 2, high):
                    pick = i
                on = i == pick and not self.touch
                back_ = TILE_ON if on else TILE if self.touch and i % 2 == 0 else PANEL
                for k in range(high):
                    self.put(x + 1, r + k, " " * (w - 2), back_)
                r += high // 2 if high == 3 else 0
                self.put(x + 2, r, str(i + 1) if i < 9 else " ", f"{GREEN if not on else BOLD};{back_}")
                self.put(x + 5, r, options[i][0], f"{BOLD if on else TEXT};{back_}", w - 7)
                self.hit(x + 1, r - (high == 3), w - 2, i, high)
            self.flush()
            e = self.event()
            if e[0] == "click":
                a = self.clicked(e)
                self.last_choice = a
                return options[a][1] if a is not None else None
            if e in (("key", "esc"), ("key", "ctrl-c")) or e == ("text", "q"):
                return None
            if e == ("key", "enter"):
                self.last_choice = pick
                return options[pick][1]
            if e[0] == "text" and e[1].isdigit() and 1 <= int(e[1]) <= min(9, len(options)):
                self.last_choice = int(e[1]) - 1
                return options[self.last_choice][1]
            step = {"up": -1, "down": 1}.get(e[1], 0) if e[0] == "key" else (1 if e[1] > 0 else -1) if e[0] == "wheel" else 0
            if step:
                pick, self.mouse = max(0, min(len(options) - 1, pick + step)), (-1, -1)
