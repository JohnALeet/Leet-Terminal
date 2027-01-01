"""The text box around an AI: selecting words, attaching files and sending them to another computer."""
import base64, fcntl, glob, json, os, re, select, shlex, struct, subprocess, sys, tarfile, termios, threading, time
import textbox
from relay import END, PASTE, unfinished

HOME = os.path.expanduser("~")
ALL = (b"\x1b[9005~", b"\x1b[97;9u")                       # Cmd A
SELECT_ALL = re.compile(b"|".join(re.escape(k) for k in ALL))

def quote(p):
    return re.sub(r"([^\w@%+=:,./~\-\u0080-\U0010ffff])", r"\\\1", p)

def dropped(text):
    """The files meant by pasted or dropped text, or None if it is anything else."""
    t = text.strip()
    if not t or len(t) > 20000 or "\n" in t and not t.startswith(("/", "'", "file:")):
        return None
    if os.path.isabs(t) and t != "/" and os.path.exists(t):
        return [t]
    try:
        parts = shlex.split(t)
    except ValueError:
        return None
    if parts and all(p.startswith("file:///") for p in parts):
        import urllib.parse
        parts = [urllib.parse.unquote(p[7:]) for p in parts]
    return parts if parts and all(os.path.isabs(p) and p != "/" and os.path.exists(p) for p in parts) else None

def upload(to, host, files):
    """Copy files to another computer. Returns their paths there."""
    folder = "attached/" + time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid() % 1000}"
    command, home = ["ssh", "-o", "BatchMode=yes", host, f"mkdir -p {folder} && tar -xf - -C {folder} && pwd"], None
    p = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    names = []
    try:
        with tarfile.open(fileobj=p.stdin, mode="w|") as t:
            for f in files:
                name, k = os.path.basename(os.path.abspath(f)), 2
                while name in names:                       # two files of the same name
                    name, k = f"{k}-{os.path.basename(os.path.abspath(f))}", k + 1
                names.append(name)
                t.add(f, arcname=name)
        p.stdin.close()
    except BrokenPipeError:
        pass
    said = p.stdout.read().decode("utf-8", "replace").strip().split("\n")[-1]
    if p.wait():
        raise OSError("the other computer did not take it")
    home = home or said
    return [f"{home}/{folder}/{n}" for n in names]

def written(paths, to=""):
    """Paths as a terminal expects them, with a space after."""
    return " ".join(quote(p) for p in paths) + " "

class Extras:
    def __init__(self, core):
        self.core = core
        self.tail, self.sel, self.followed = b"", None, 0  # what was drawn since we last looked; the words Cmd A marked
        self.eaten = False                                 # a click on the arrow, whose release is still to come
        self.part, self.from_ = None, None                 # words you marked in the text box with the mouse; where the mouse went down
        self.screen, self.above, self.clicks = None, False, click_pipe()     # above: the last click was outside the text box

    # What relay.py asks, about the text box
    def rest(self):
        """How long may relay.py wait for something to happen?"""
        if 64 < len(self.tail) < 20000 and time.time() - self.followed > 1:
            self.followed = time.time()                    # something small keeps moving, so there is no quiet moment
            self.follow()
        return 0.3 if len(self.tail) > 64 else 1

    def quiet(self):
        if len(self.tail) > 64:
            self.follow()

    def drawn(self, d):
        if self.screen and (self.screen.w, self.screen.h) != (self.core.w, self.core.h):
            self.sel = None                                # another size: the marked words are somewhere else now
        if self.sel and (b"\x1b[?2026l" in d or len(d) < 4000):      # keep the words marked if they were drawn over
            self.core.out(textbox.paint(*self.sel).encode())
        self.tail += d
        if len(self.tail) > 1_500_000:                     # too much to follow: go on from the next whole code
            cut = self.tail.find(b"\x1b", len(self.tail) - 1_000_000)
            self.tail = self.tail[cut + 2 * (self.tail[cut:cut + 2] == b"\x1b\\"):] if cut >= 0 else b""

    def clicked(self):
        """From leet-closer: x y width height scale"""
        try:
            n = [float(v) for v in os.read(self.clicks, 200).decode().strip().split("\n")[-1].split()]
            high = struct.unpack("HHHH", fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8))[3]
            if not any(self.core.modes.get(m) for m in (1000, 1002, 1003)) and high:
                row = lambda y: int((y * n[4] - max(0, n[3] * n[4] - high) / 2) / (high / self.core.h))
                wide = struct.unpack("HHHH", fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8))[2] or n[2] * n[4]
                col = lambda x: int((x * n[4] - max(0, n[2] * n[4] - wide) / 2) / (wide / self.core.w) + 0.5)
                if len(n) == 7:
                    self.mark((col(n[0]), row(n[1])), (col(n[5]), row(n[6])))
                else:
                    self.part = None
                    self.click(row(n[1]))
        except (ValueError, IndexError, OSError):
            pass

    def follow(self):
        """Bring our copy of the screen up to date."""
        if not self.screen:
            self.screen = textbox.Screen(self.core.w, self.core.h)
        s, d = self.screen, self.tail
        if (s.w, s.h) != (self.core.w, self.core.h):
            s.w, s.h, self.sel = self.core.w, self.core.h, None
        cut = unfinished(d)                                # half a code at the end waits for the rest
        whole = d if cut < 0 else d[:cut]
        self.tail = d[len(whole):]
        whole = re.sub(rb"\x1b[_P^X].*?\x1b\\", b"", whole, flags=re.S)      # pictures are not words
        try:
            text = whole.decode()
        except UnicodeDecodeError as e:
            if len(whole) - e.start < 4:
                self.tail, whole = whole[e.start:] + self.tail, whole[:e.start]
            text = whole.decode("utf-8", "replace")
        s.feed(text)
        extra = len(s.rows) - s.h - 300
        if extra > 200:
            del s.rows[:extra]
            s.y -= extra
        return s

    def draft(self, ready, typed):
        found, s = self.box()
        y = textbox.cursor_row(s.rows, s.y, s.h)
        if ready and textbox.there(s.rows, y) and not self.menu(s, y):      # back after an interruption: your words, not sent
            text = json.load(open(ready))
            os.unlink(ready)
            self.core.send(b"\x1b[200~" + re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text).encode() + b"\x1b[201~")
            return "", time.time(), None
        elif typed:
            return ready, 0, textbox.joined(found, self.core.w).strip()[:20000] if found else ""
        return ready, typed, None

    def typed_words(self):
        """The words in the text box."""
        s = self.follow()
        found = textbox.found_box(s.rows, s.y, self.core.h)
        return textbox.joined(found, self.core.w) if found else ""

    def region(self, above):
        if above != self.above:
            self.above = above
            self.core.out((textbox.GREY if above else textbox.GREEN).encode())

    def click(self, row):
        """A click on this row of the screen: in the text box, or above or below it?"""
        s = self.follow()
        y = textbox.cursor_row(s.rows, s.y, s.h)
        first, last, _ = textbox.area(s.rows, y)
        self.region(not first <= row + s.top() <= last)

    def box(self):
        """The text box: its rows, and how far down our copy of the screen starts."""
        s = self.follow()
        y = textbox.cursor_row(s.rows, s.y, s.h)
        if self.menu(s, y):
            return [], s
        return textbox.find(s.rows, y), s

    def menu(self, s, y):
        """Claude's own text box lies between two lines. Without them, its arrow marks a choice in a list: No, exit."""
        first, last, _ = textbox.area(s.rows, y)
        return os.path.basename(self.core.command[0]) == "claude" and not first < y <= last

    def mark(self, start, end):
        """You dragged the mouse from one place (column, row) to another. In the text box, what you type next takes its place."""
        self.part = None
        found, s = self.box()
        a, b = (textbox.index(found, self.core.w, r + s.top(), c) for c, r in sorted((start, end), key=lambda p: (p[1], p[0])))
        if a is not None and b is not None and b > a:
            self.part = (a, b, textbox.joined(found, self.core.w))

    def replace(self, d):
        """The keys that take the marked words away, if this is typing, a paste or Backspace."""
        (a, b, words), self.part = self.part, None
        delete = d in (b"\x7f", b"\x08", b"\x1b[3~", b"\x1b[127u")
        if not delete and not (d[0] >= 32 and d[0] != 127 or d.startswith(b"\x1b[200~")):
            return b"", d
        found, s = self.box()
        if textbox.joined(found, self.core.w) != words:
            return b"", d
        at = self.cursor()
        y = textbox.cursor_row(s.rows, s.y, s.h)
        here = textbox.index(found, self.core.w, y if y != s.y else s.y, s.x if y == s.y else 10 ** 6) if at else None
        if here is None:
            return b"", d
        return textbox.replacing(len(words), a, b, here).encode(), b"" if delete else d

    def on_arrow(self, col, row):
        """Is this the little arrow at the start of the text box?"""
        if sys.platform == "darwin" and os.environ.get("TERM_PROGRAM") == "ghostty":
            return False                                   # there it is a button of its own (closer/clips.swift), not the arrow
        if col > 3 or self.core.to or self.core.host:                # a program on another computer: its files are there
            return False
        s = self.follow()
        first, last, _ = textbox.area(s.rows, textbox.cursor_row(s.rows, s.y, s.h))
        y = row + s.top()
        line = "".join(c for c, _ in s.rows[y]) if y < len(s.rows) else ""
        at = re.match(r"\s*[│┃|]?\s*[❯›]", line)
        return bool(first < y <= last and at and abs(col - at.end() + 1) <= 1)

    def attach(self):
        """Open the attach block beside this one; it types the paths here."""
        try:
            subprocess.Popen([HOME + "/.local/bin/leet", "attach"], stdin=0, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=False)
        except OSError:
            self.core.out(b"\x07")

    def select_above(self):
        """Select everything but the text box, with Ghostty's own selection."""
        s = self.follow()
        over = textbox.area(s.rows, textbox.cursor_row(s.rows, s.y, s.h))[2]
        low = max((r for r, cells in enumerate(s.rows) if any(c.strip() for c, _ in cells)), default=0)
        if sys.platform == "darwin" and over >= 0:
            subprocess.Popen(["/usr/bin/osascript", os.path.dirname(os.path.abspath(__file__)) + "/above.applescript", os.ttyname(0), str(max(0, low - over))],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            threading.Timer(0.8, self.whole_chat).start()

    def whole_chat(self):
        """Claude keeps only a screenful in the terminal. Copy all of the chat, not just what shows."""
        try:
            a = json.load(open(f"{HOME}/.claude/sessions/{self.core.pid}.json"))
            path = glob.glob(f"{HOME}/.claude/projects/*/{glob.escape(a['sessionId'])}.jsonl")[0]
        except (OSError, ValueError, KeyError, IndexError):
            return                                         # another program: what shows was copied
        said = []
        for l in open(path, encoding="utf-8", errors="replace"):
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            c = (d.get("message") or {}).get("content") if d.get("type") in ("user", "assistant") and not d.get("isMeta") and not d.get("isSidechain") else None
            text = c if isinstance(c, str) else "\n\n".join(p.get("text", "") for p in c or [] if isinstance(p, dict) and p.get("type") == "text")
            if text.strip() and not text.lstrip().startswith(("<system-reminder>", "<task-notification>", "<command-", "<local-command")):
                said.append(("❯ " if d["type"] == "user" else "") + text.strip())
        if said:
            subprocess.run(["/usr/bin/pbcopy"], input="\n\n".join(said).encode(), env={**os.environ, "LC_CTYPE": "UTF-8"})

    def cursor(self):
        """Ask the terminal where the cursor is. Anything typed meanwhile is kept."""
        if self.core.open:
            return None
        self.core.out(b"\x1b[6n")
        got, end = b"", time.time() + 0.6
        try:
            while time.time() < end:
                if select.select([0], [], [], 0.1)[0]:
                    got += os.read(0, 4096)
                    m = re.search(rb"\x1b\[(\d+);(\d+)R", got)
                    if m:
                        got = got[:m.start()] + got[m.end():]
                        return int(m[1]) - 1, int(m[2]) - 1
        finally:
            self.core.wait += got

    def select_all(self):
        s = self.follow()
        at = self.cursor()
        if not at:
            return
        found = textbox.found_box(s.rows, s.y, self.core.h)
        if not found:
            return
        self.sel = (found, s.y - at[0])                    # where our copy of the screen lies on the real one
        copy = base64.b64encode(textbox.joined(found, self.core.w).encode()).decode()
        self.core.out((textbox.paint(*self.sel) + f"\x1b]52;c;{copy}\x07").encode())

    def typed(self, d):
        """Keys to send, or (keys, remaining input) when delivery must precede the next action."""
        paste = d.startswith(PASTE)
        keys = b"" if paste else d                         # only real keys can be clicks or shortcuts
        shortcut = SELECT_ALL.search(keys)
        if shortcut:
            if shortcut.start():                           # deliver the prefix before looking at the selection
                prefix, rest = self.typed(d[:shortcut.start()]), d[shortcut.start():]
                if isinstance(prefix, tuple):              # an edit before a file drop also needs delivery first
                    sent, more = prefix
                    return sent, more + rest
                return prefix, rest
            rest = d[shortcut.end():]
            self.core.left = rest                          # even if selecting fails, don't replay Cmd A
            if self.above:
                self.select_above()
            elif not self.sel:
                self.select_all()
            return b"", rest
        press = re.search(rb"\x1b\[<0;(\d+);(\d+)M", keys)
        if self.eaten and re.search(rb"\x1b\[<0;\d+;\d+m", keys):   # the end of a click on the arrow
            self.eaten = False
            keys = d = re.sub(rb"\x1b\[<0;\d+;\d+m", b"", d, count=1)
        if press and self.on_arrow(int(press[1]) - 1, int(press[2]) - 1):
            self.attach()
            rest = d[:press.start()] + d[press.end():]
            self.eaten = not re.search(rb"\x1b\[<0;\d+;\d+m", rest)
            return re.sub(rb"\x1b\[<0;\d+;\d+m", b"", rest, count=1)
        for m in re.finditer(rb"\x1b\[<0;(\d+);(\d+)([Mm])", keys):    # dragging, in a program that follows the mouse
            at = (int(m[1]) - 1, int(m[2]) - 1)
            if m[3] == b"M":
                self.part, self.from_ = None, at
            elif self.from_ and self.from_ != at:
                self.mark(self.from_, (at[0] + 1, at[1]) if at > self.from_ else at)
                self.from_ = None
        before = b""
        if self.part and d and not re.fullmatch(rb"(?:\x1b\[<\d+;\d+;\d+[Mm]|\x1b\[[IO])+", d):
            before, d = self.replace(d)
            if not d:
                return before
        typing = d and (d[0] >= 32 and d[0] != 127 or paste)
        if press:
            self.click(int(press[2]) - 1)
        elif typing:
            self.region(False)                             # typing goes to the box
        if self.sel and d and not re.fullmatch(rb"(?:\x1b\[<(?:3[2-9]|6\d);\d+;\d+[Mm]|\x1b\[[IO])+", d):
            found, up = self.sel
            self.sel = None
            self.core.out(textbox.paint(found, up, on=False).encode())
            if d in (b"\x7f", b"\x08", b"\x1b[3~", b"\x18", b"\x1b[127u"):
                return before + textbox.clearing(found).encode()
            if typing:
                before += textbox.clearing(found).encode()
        if self.core.to or self.core.host:
            marked = paste and d.endswith(END)
            text = d[len(PASTE):-len(END)] if marked else d if len(d) > 3 and d[:1] in b"/'" else b""
            files = dropped(text.decode("utf-8", "replace")) if text else None
            if files:
                if before:
                    return before, d                       # clear now, even if copying the files takes a while
                threading.Thread(target=self.carry, args=(files, marked), daemon=True).start()
                return b""
        return before + d

    def carry(self, files, marked):
        try:
            text = written(upload(self.core.to, self.core.host, files), self.core.to)
        except Exception as e:
            self.core.out(b"\x07")
            text = f"(not copied: {str(e)[:80]}) "
        t = text.encode()
        self.core.send(b"\x1b[200~" + t + b"\x1b[201~" if marked else t)

def click_pipe():
    """Where leet-closer tells this terminal about clicks (Macs)."""
    if sys.platform != "darwin" or os.environ.get("TERM_PROGRAM") != "ghostty":
        return None
    p = HOME + "/.cache/leet-blocks/clicks/" + os.path.basename(os.ttyname(0))
    try:
        os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
        if not os.path.exists(p):
            os.mkfifo(p, 0o600)
        return os.open(p, os.O_RDWR | os.O_NONBLOCK)
    except OSError:
        return None
