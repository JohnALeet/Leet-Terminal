"""Finds the text you are typing on a terminal's screen, for "select all"."""
import re, threading, unicodedata

MARK = re.compile(r"^(?:.*?(?:❯|›|>>>|[$%#>]))[ \u00a0]")
RULE = re.compile(r"^\s*[╭╰┌└]?[─━╌▔▁]{12,}.*$")

def wide(ch):
    return 0 if unicodedata.combining(ch) else 2 if unicodedata.east_asian_width(ch) in "WF" else 1

class Screen:
    """Just enough of a terminal to know what is on it. Rows are lists of (letter, is it dim)."""
    def __init__(self, w, h):
        self.w, self.h, self.rows, self.x, self.y, self.dim, self.saved = w, h, [[]], 0, 0, False, (0, 0)
        self.absolute = False

    def top(self):
        return max(0, len(self.rows) - self.h)

    def row(self, y):
        while len(self.rows) <= y:
            self.rows.append([])
        return self.rows[y]

    def feed(self, data):
        for m in re.finditer(r"\x1b\[([?<>=]?)([\d;:]*)([ -/]*)([@-~])|\x1b[\]P_^X].*?(?:\x07|\x1b\\)|\x1b[()][0-9A-Za-z]|\x1b(.)|([\r\n\b\t])|([^\x00-\x1f\x7f]+)", data, re.S):
            private, args, mid, end, esc, ctl, text = m.groups()
            if text:
                for ch in text:
                    n = wide(ch)
                    if not n:
                        continue
                    if self.x + n > self.w:
                        self.x, self.y = 0, self.y + 1
                    r = self.row(self.y)
                    r += [(" ", False)] * (self.x + n - len(r))
                    r[self.x] = (ch, self.dim)
                    if n == 2:
                        r[self.x + 1] = ("", self.dim)
                    self.x += n
            elif ctl:
                if ctl == "\r": self.x = 0
                elif ctl == "\n": self.y += 1; self.row(self.y)
                elif ctl == "\b": self.x = max(0, self.x - 1)
                else: self.x = min(self.w - 1, self.x // 8 * 8 + 8)
            elif esc:
                if esc == "7": self.saved = (self.x, self.y)
                elif esc == "8": self.x, self.y = self.saved
                elif esc == "M": self.y = max(0, self.y - 1)
            elif end and not mid:
                self.csi(private, args, end)

    def csi(self, private, args, end):
        a = [int(v.split(":")[0] or 0) for v in args.split(";")] if args else [0]
        n = min(max(1, a[0]), 1000)                        # no screen is larger; a huge number would fill the memory
        if private:
            if private == "?" and 1049 in a and end in "hl":
                self.rows, self.x, self.y = [[]], 0, 0
            return
        if end == "m":
            i = 0
            while i < len(a):
                if a[i] in (38, 48, 58):
                    i += 3 if a[i + 1:i + 2] == [5] else 5
                    continue
                self.dim = True if a[i] == 2 else False if a[i] in (0, 22) else self.dim
                i += 1
        elif end in "AF": self.y = max(self.top(), self.y - n)
        elif end in "BE": self.y = min(self.top() + self.h - 1, self.y + n); self.row(self.y)
        elif end == "C": self.x = min(self.w - 1, self.x + n)
        elif end == "D": self.x = max(0, self.x - n)
        elif end in "G`": self.x = min(self.w, n) - 1
        elif end in "Hfd":
            self.y = self.top() + min(self.h, n) - 1
            self.row(self.y)
            if end != "d":
                self.x = min(self.w, max(1, a[1] if len(a) > 1 else 1)) - 1
        elif end == "K":
            r = self.row(self.y)
            if a[0] == 0: del r[self.x:]
            elif a[0] == 2: r.clear()
            else: r[:self.x + 1] = [(" ", False)] * min(len(r), self.x + 1)
        elif end == "J":
            if a[0] == 0:
                del self.row(self.y)[self.x:]
                for r in self.rows[self.y + 1:]: r.clear()
            elif a[0] in (2, 3):
                self.rows, self.y = [[] for _ in range(self.h)], self.y - self.top()
        elif end == "P": del self.row(self.y)[self.x:self.x + n]
        elif end == "@": self.row(self.y)[self.x:self.x] = [(" ", False)] * n
        elif end == "X": self.row(self.y)[self.x:self.x + n] = [(" ", False)] * n
        elif end == "L": self.rows[self.y:self.y] = [[] for _ in range(n)]
        elif end == "M": del self.rows[self.y:self.y + n]; self.row(self.y)
        if end in "EF": self.x = 0

def find(rows, y):
    """[(row, column, words)] of the text box or command line that the cursor (row y) is in."""
    line = lambda r: "".join(c or "" for c, _ in rows[r])
    if not 0 <= y < len(rows):
        return []
    a = next((r for r in range(y - 1, max(-1, y - 60), -1) if RULE.match(line(r))), None)
    b = next((r for r in range(y, min(len(rows), y + 60)) if RULE.match(line(r))), None)
    out = []
    if a is not None and b is not None and a < y < b and re.match(r"\s*[│┃|]?\s*[❯›>!]", line(a + 1)):
        left = re.match(r"\s*[│┃|]?\s*[❯›>!][ \u00a0]?", line(a + 1)).end()
        for r in range(a + 1, b):
            cells = rows[r][left:]
            while cells and (cells[-1][0] in " │┃|" or cells[-1][0] == ""): cells = cells[:-1]
            out.append((r, left, cells))
    else:
        first = y
        while first and len(rows[first - 1]) and rows[first - 1][-1][0] not in ("", " ") and len(rows[first - 1]) >= max(map(len, rows)) and not MARK.match(line(first)):
            first -= 1                                     # a long command goes on over several rows
        m = MARK.match(line(first))
        if not m:
            return []
        out = [(r, m.end() if r == first else 0, rows[r][m.end() if r == first else 0:]) for r in range(first, y + 1)]
        while out and out[-1][2] and out[-1][2][-1][0] == " ":
            out[-1] = (out[-1][0], out[-1][1], out[-1][2][:-1])
    written = [c for _, _, cells in out for c in cells if c[0].strip()]
    if not written or all(d for _, d in written):          # empty, or only the grey example
        return []
    return [(r, x, "".join(c for c, _ in cells)) for r, x, cells in out]

def found_box(rows, y, h):
    """find(), or if a program keeps the cursor elsewhere, the lowest box on the screen."""
    found = find(rows, y)
    line = lambda r: "".join(c or "" for c, _ in rows[r])
    for r in range(len(rows) - 1, max(0, len(rows) - h), -1) if not found else ():
        if re.match(r"\s*[│┃]?\s*❯[ \u00a0]", line(r)) and RULE.match(line(r - 1)):
            return find(rows, r)
    return found

def area(rows, y):
    """(first row, last row, last row of what lies above it) of the box or command line the cursor (row y) is in."""
    line = lambda r: "".join(c or "" for c, _ in rows[r])
    a = next((r for r in range(min(y, len(rows)) - 1, max(-1, y - 60), -1) if RULE.match(line(r))), None)
    b = next((r for r in range(y, min(len(rows), y + 60)) if RULE.match(line(r))), None)
    if a is not None and b is not None and re.match(r"\s*[│┃|]?\s*[❯›>!]", line(a + 1)):
        return a, b, a - 1
    found = find(rows, y)
    top = found[0][0] if found else y
    return top, y, top - 1

def there(rows, y):
    """Is there a text box or command line at this row, also an empty one? A list to choose from is not one."""
    first, last, _ = area(rows, y)
    at = first + 1 if first < last else y
    t = "".join(c or "" for c, _ in rows[at]) if 0 <= at < len(rows) else ""
    return bool(re.match(r"\s*[│┃|]?\s*[❯›>](?:[ \u00a0]|$)(?!\s*\d+[.)])", t))

def cursor_row(rows, y, h):
    """The row of the text box: the cursor's, or if a program keeps the cursor elsewhere, the lowest box's."""
    line = lambda r: "".join(c or "" for c, _ in rows[r])
    if y < len(rows) and (MARK.match(line(y)) or area(rows, y)[0] < y):
        return y
    for r in range(len(rows) - 1, max(0, len(rows) - h), -1):
        if re.match(r"\s*[│┃]?\s*❯[ \u00a0]", line(r)) and RULE.match(line(r - 1)):
            return r
    return y

def own_colour():
    """The theme's cursor colour, with two bits that tell the shader which of its effects this terminal shows."""
    import os, re
    try:
        r, g, b = map(int, open(os.path.expanduser("~/.config/ghostty/accent")).read().split())
        n = int(re.search(r"(\d+)$", os.ttyname(1))[1]) % 4
        return "\x1b]12;#%02x%02x%02x\x07" % (r, g, (b & 240) + n * 4)
    except (OSError, ValueError, TypeError):
        return "\x1b]112\x07"
GREY, GREEN = "\x1b]12;#7c867d\x07", own_colour()      # the cursor's colour tells the shader where you are

def joined(found, w):
    """The words as they were typed: rows broken only by the edge of the box become one line."""
    out = ""
    for i, (r, x, t) in enumerate(found):
        if i:
            before, word = found[i - 1], (t.split(" ") or [""])[0]
            full = before[1] + len(before[2]) + 1 + len(word) >= w - 2 and word
            out += (" " if full and before[1] else "" if full else "\n")
        out += t
    return out

def index(found, w, y, x):
    """The letter of joined(found) at a place on the screen, or None outside the box."""
    if not found or not found[0][0] <= y <= found[-1][0]:
        return None
    n = next(i for i, (r, _, _) in enumerate(found) if r == y)
    before = joined(found[:n + 1], w)
    r, left, t = found[n]
    cells = 0
    for i, ch in enumerate(t):                             # wide letters take two columns
        if cells + wide(ch) / 2 > x - left:
            return len(before) - len(t) + i
        cells += wide(ch)
    return len(before)

def replacing(length, a, b, at):
    """Keys that take away the letters from a to b, with the cursor now at letter "at"."""
    return ("\x1b[C" * (b - at) if b > at else "\x1b[D" * (at - b)) + "\x7f" * (b - a)

def paint(found, up=0, left=0, on=True):
    """Bytes that show the words as selected, or as they were."""
    s = "\x1b7" + ("\x1b[0;38;2;255;255;255;48;2;48;98;160m" if on else "\x1b[0m")
    return s + "".join(f"\x1b[{r - up + 1};{x + left + 1}H{t}" for r, x, t in found) + "\x1b[0m\x1b8"

def clearing(found):
    """Keys that empty the box wherever the cursor is in it."""
    n = 2 * len(found)
    return "\x0b" * n + "\x15" * n

class InTmux:
    """Select all for the tmux block in use. Sits where leet-shell passes on the keys."""
    KEYS = re.compile(rb"\x1b\[9005~|\x1b\[97;9u|\x1b\[97;3u|\x1b\[27;3;97~|\x1ba(?![\w])")     # Cmd A, and Alt A in the ways that terminals write it

    def __init__(self, ask, session, out):
        self.ask, self.session, self.out, self.sel, self.above = ask, session, out, None, False

    def look(self):
        """The block in use: its id, place, size, screen and the row of its text box."""
        f = "#{pane_id} #{pane_left} #{pane_top} #{pane_width} #{pane_height} #{cursor_y} #{pane_in_mode} #{cursor_flag}"
        pane, *n = self.ask("display", "-p", "-t", self.session, f).split()
        left, top, w, h, y, mode, shown = map(int, n)
        s = Screen(w + 1, h + 1)
        s.feed("\r\n".join(self.ask("capture-pane", "-e", "-p", "-t", pane).split("\n")[:h]))
        return pane, left, top, w, h, s, cursor_row(s.rows, y, h), mode, shown

    def region(self, above):
        if above != self.above:
            self.above = above
            self.out((GREY if above else GREEN).encode())

    def click(self, x, y):
        pane, left, top, w, h, s, row, mode, shown = self.look()
        if left <= x < left + w and top <= y < top + h and shown and not mode:
            first, last, _ = area(s.rows, row)
            self.region(not first <= y - top <= last)
        else:
            self.region(False)

    def select_above(self):
        """Everything but the text box, with tmux's own selection."""
        pane, left, top, w, h, s, row, mode, _ = self.look()
        over = area(s.rows, row)[2]
        x = lambda *a: self.ask("send-keys", "-t", pane, "-X", *a)
        self.ask("copy-mode", "-t", pane)
        x("history-top"); x("start-of-line"); x("begin-selection"); x("history-bottom")
        x("bottom-line")
        if h - 1 - over > 0:
            x("-N", str(h - 1 - over), "cursor-up")
        x("end-of-line"); x("copy-pipe-no-clear")

    def start(self):
        import base64
        f = "#{pane_id} #{pane_left} #{pane_top} #{pane_width} #{pane_height} #{cursor_y} #{pane_in_mode} #{pane_title}"
        pane, left, top, w, h, y, mode, title = self.ask("display", "-p", "-t", self.session, f).rstrip("\n").split(" ", 7)
        if title == "notes":                               # it has its own
            self.ask("send-keys", "-t", pane, "-l", "\x1b[9005~")
            return
        if mode != "0":
            return
        s = Screen(int(w) + 1, int(h) + 1)
        s.feed("\r\n".join(self.ask("capture-pane", "-e", "-p", "-t", pane).split("\n")[:int(h)]))
        found = found_box(s.rows, int(y), int(h))
        if found:
            self.sel = (found, -int(top), int(left))
            copy = base64.b64encode(joined(found, int(w)).encode()).decode()
            self.out((paint(*self.sel) + f"\x1b]52;c;{copy}\x07").encode())

    def keys(self, d):
        m = self.KEYS.search(d)
        if m:
            before = self.keys(d[:m.start()]) if m.start() else b""
            if self.above:
                self.select_above()
            elif not self.sel:
                self.start()
            return before + (self.keys(d[m.end():]) if d[m.end():] else b"")
        press = re.search(rb"\x1b\[<0;(\d+);(\d+)M", d)
        if press:
            threading.Timer(0.15, self.click, (int(press[1]) - 1, int(press[2]) - 1)).start()   # once tmux has moved there
        elif d and (d[0] >= 32 and d[0] != 127 or d.startswith(b"\x1b[200~")):
            if self.above:
                self.region(False)
                if self.ask("display", "-p", "-t", self.session, "#{pane_in_mode}").strip() == "1":
                    self.ask("send-keys", "-t", self.session, "-X", "cancel")
        if self.sel and d and not re.fullmatch(rb"(?:\x1b\[<(?:3[2-9]|6\d);\d+;\d+[Mm]|\x1b\[[IO])+", d):
            found = self.sel[0]
            self.out(paint(*self.sel, on=False).encode())
            self.sel = None
            if d in (b"\x7f", b"\x08", b"\x1b[3~", b"\x18"):
                return clearing(found).encode()
            if d[0] >= 32 and d[0] != 127 or d.startswith(b"\x1b[200~"):
                return clearing(found).encode() + d
        return d
