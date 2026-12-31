#!/usr/bin/env python3
"""Runs a program in this terminal and adds two things to it:
Cmd A selects just the text you are typing, and a file dropped or pasted into a program
on another computer is copied there first.

  wrap.py COMMAND ...                 a program on this computer
  wrap.py --ssh HOST COMMAND ...      any other computer
"""
import base64, fcntl, glob, json, os, pty, re, select, shlex, shutil, signal, struct, subprocess, sys, tarfile, termios, threading, time, tty
import recover, states, textbox

HOME = os.path.expanduser("~")
ALL = (b"\x1b[9005~", b"\x1b[97;9u")                       # Cmd A
UNREAD = HOME + "/.cache/leet-blocks/box-unread"           # a line for each time the words in Claude's box could not be read
SUSPEND = (b"\x1a", b"\x1b[122;5u")
TITLE = re.compile(rb"\x1b\][02];([^\x07\x1b]*)(?:\x07|\x1b\\)")
NOTICE = re.compile(rb"\x1b\](?:777;notify;|9;(?!4;))[^\x07\x1b]*(?:\x07|\x1b\\)")   # the program's own alerts; ours take their place
DOTS = {"working": "🔵 ", "waiting": "🟠 ", "done": "🟢 "}
STRING = re.compile(rb"\x1b[_P^X\]]")
def unfinished(d):
    """Where a code starts that this output breaks off in the middle of (a picture is one long code), or -1."""
    at = max(d.rfind(b"\x1b" + c) for c in (b"_", b"P", b"^", b"X", b"]"))
    if at >= 0 and not re.search(rb"\x1b\\|\x07" if d[at + 1:at + 2] == b"]" else rb"\x1b\\", d[at + 2:]):
        return at
    at = d.rfind(b"\x1b", max(0, len(d) - 64))
    if at >= 0 and not re.match(rb"\x1b(\[[\d;:?<>=]*[ -/]*[@-~]|[^\[])", d[at:]):
        return at
    for k in (1, 2, 3):                                    # a letter of several bytes
        c = d[-k] if len(d) >= k else 0
        if c >= 0xc0:
            return len(d) - k if k < (2 if c < 0xe0 else 3 if c < 0xf0 else 4) else -1
        if c < 0x80:
            break
    return -1
PASTE = re.compile(rb"\x1b\[200~(.*?)\x1b\[201~", re.S)

def settings():
    try:
        return dict(l.strip().split(" ", 1) for l in open(HOME + "/.config/ghostty/leet-settings") if " " in l.strip() and l[0] != "#")
    except OSError:
        return {}

def project(folder):
    """The name of the project a folder is in."""
    p = folder
    while p not in ("/", HOME, ""):
        if os.path.exists(p + "/.git"):
            return os.path.basename(p)
        p = os.path.dirname(p)
    return "Home" if folder == HOME else os.path.basename(folder) or "/"

class Watch:
    """Follows what the AI in this terminal is doing: names the tab, tells you when it needs you, and
    remembers the project's files before each prompt."""
    def __init__(self, w):
        self.w, self.tty, self.folder = w, os.ttyname(0), os.getcwd()
        self.app = {"claude": "Claude", "kiro-cli": "Kiro", "gemini": "Gemini", "codex": "Codex"}.get(os.path.basename(w.command[0]), os.path.basename(w.command[0]))
        self.name, self.topic = project(self.folder), ""
        self.state, self.since, self.seen, self.focused, self.shown = "", time.time(), True, True, None
        self.last_out, self.looked, self.set, self.stamp = time.time(), 0, settings(), 0
        self.local = not w.to and not w.host
        self.book = dict(pid=os.getpid(), app=self.app, folder=self.folder, tty=self.tty, command=" ".join(shlex.quote(c) for c in w.command), started=time.time(), asked="", draft="", id="", state="", t=time.time())
        self.count = 0                                     # letters typed since the last Return
        self.booked, self.typed, self.ready = None, 0, os.environ.pop("LEET_DRAFT", "")
        self.mine = ""
        self.snap("When you started " + self.app, "start")

    def on(self, name, first="on"):
        return self.set.get(name, first) == "on"

    def snap(self, words, kind="prompt"):
        if self.local and self.on("snapshots"):
            code = "import sys; sys.path.insert(0, sys.argv[1]); sys.dont_write_bytecode = True\nimport snap\ntry: snap.Snap(sys.argv[2]).take(sys.argv[3], sys.argv[4])\nexcept OSError: pass"
            subprocess.Popen(["/usr/bin/python3", "-c", code, os.path.dirname(os.path.abspath(__file__)), self.folder, words, kind], start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def sent(self, words):
        """You pressed Return with words in the text box."""
        words = words.strip()
        if not words or words[0] == "/" and " " not in words:
            return
        self.book.update(asked=words[:20000], draft="")
        if not self.w.modes.get(1049):                     # it writes down the page: a mark, so that Cmd up and down jump between prompts
            self.w.out(b"\x1b]133;A;redraw=0;aid=leet\x07")
        self.snap(words)
        self.turn("working")

    def readable(self, words):
        """Return was pressed after typing: could we read the words? leet check tells when that fails time after time,
        because then an update of Claude draws its text box in a new way."""
        typed, self.count = self.count, 0
        if self.app != "Claude" or not self.local or typed < 12 and not words:
            return
        try:
            if words:
                os.path.exists(UNREAD) and os.unlink(UNREAD)
            else:
                with open(UNREAD, "a") as f:
                    f.write(time.strftime("%Y-%m-%d %H:%M\n"))
        except OSError:
            pass

    def title(self):
        if not self.on("tab-names"):
            return b""
        name = self.mine or self.name + (" · " + self.topic if self.topic else "" if self.name == self.app else " · " + self.app)
        return ("\x1b]2;" + DOTS.get(self.state if self.state != "done" or not self.seen else "", "") + name + "\x07").encode()

    def filter(self, d):
        """What the program writes, with our name on the tab and without its own alerts."""
        if b"\x1b]" not in d:
            return d
        if self.on("alerts"):
            d = NOTICE.sub(b"", d)
        if self.on("tab-names"):
            def named(m):
                t = re.sub(r"^[^\w(]+", "", m[1].decode("utf-8", "replace")).strip()
                self.topic = "" if not t or t.lower() in (self.app.lower(), self.name.lower(), "claude code", "kiro-cli") else t if len(t) <= 32 else t[:31] + "…"
                return self.title()
            d = TITLE.sub(named, d)
        return d

    def look(self):
        """You are looking at this terminal."""
        if not self.seen:
            self.seen = True
            self.save()

    def turn(self, state):
        if state == self.state:
            return
        long, self.state, self.since = time.time() - self.since, state, time.time()
        self.seen = state == "working" or self.focused
        self.save()
        if state in ("waiting", "done") and not self.focused and self.on("alerts") and (state == "waiting" or long > 8):
            says = "needs an answer from you" if state == "waiting" else "has finished" if self.app == "Claude" else "has finished, or asks you something"
            clean = lambda s: re.sub(r"[\x00-\x1f\x7f;]+", " ", s)
            self.w.out(f"\x1b]777;notify;{clean(self.name)};{self.app} {says}{': ' + clean(self.topic) if self.topic else ''}\x07".encode())
        if state == "done" and self.local:                 # the project's tests, if you turned them on
            subprocess.Popen(["/usr/bin/python3", os.path.dirname(os.path.abspath(__file__)) + "/finish.py", "_after", self.folder], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if state == "done" and self.on("review-auto", "off") and self.local:
            subprocess.Popen([HOME + "/.local/bin/leet", "review", "--if-changed"], env={**os.environ, "LEET_TTY": self.tty}, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def save(self):
        states.save(self.tty, pid=os.getpid(), app=self.app, project=self.name, topic=self.topic, folder=self.folder, state=self.state, t=self.since, seen=self.seen)
        self.w.out(self.title())

    def journal(self, now):
        """Kept until the chat ends normally: if it is cut off, recover.py knows where you were."""
        if not self.local:
            return
        if self.ready and now - self.last_out > 1.2 and now - self.book["started"] > 2 or self.typed and now - self.typed > 0.7:
            try:
                found, s = self.w.box()
                y = textbox.cursor_row(s.rows, s.y, s.h)
                if self.ready and textbox.there(s.rows, y) and not self.w.menu(s, y):      # back after an interruption: your words, not sent
                    text = json.load(open(self.ready))
                    os.unlink(self.ready)
                    self.ready = ""
                    self.w.send(b"\x1b[200~" + re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text).encode() + b"\x1b[201~")
                    self.typed = now
                elif self.typed:
                    self.typed = 0
                    self.book["draft"] = textbox.joined(found, self.w.w).strip()[:20000] if found else ""
            except (OSError, ValueError, IndexError):
                self.ready, self.typed = "", 0
        if self.ready and now - self.book["started"] > 120:
            self.ready = ""
        if self.app == "Claude" and not self.book["id"]:
            try:
                self.book["id"] = json.load(open(f"{HOME}/.claude/sessions/{self.w.pid}.json")).get("sessionId", "")
            except (OSError, ValueError):
                pass
        self.book["state"] = self.state
        if {**self.book, "t": 0} != self.booked:
            self.book["t"] = now
            self.booked = {**self.book, "t": 0}
            recover.write(f"{recover.DIR}{os.getpid()}.json", self.book)

    def ended(self, normally):
        if normally:
            recover.done(os.getpid())
        elif self.local:
            recover.write(f"{recover.DIR}{os.getpid()}.json", {**self.book, "state": self.state, "closed": True})

    def tick(self):
        """Once a second."""
        now = time.time()
        if now - self.looked < 1:
            return
        self.looked = now
        if not self.seen and states.was_seen(self.tty):    # you read or answered it on the agents page
            self.look()
        mine = (lambda n: n.get(f"wrap-{os.getpid()}") or n.get(self.book["id"], ""))(states.names())
        if mine != self.mine:                              # the name you gave it there
            self.mine = mine
            self.save()
        try:
            t = os.stat(HOME + "/.config/ghostty/leet-settings").st_mtime_ns
            if t != self.stamp:
                self.stamp, self.set = t, settings()
        except OSError:
            pass
        if self.shown is None:
            self.shown = True
            self.save()
        self.journal(now)
        if self.app == "Claude" and self.local:            # it says so itself
            try:
                s = json.load(open(f"{HOME}/.claude/sessions/{self.w.pid}.json")).get("status")
            except (OSError, ValueError):
                return
            if s == "busy":
                self.turn("working")
            elif s == "waiting":
                self.turn("waiting")
            elif self.state in ("working", "waiting") and now - self.since > 2:
                self.turn("done")
        elif self.state == "working" and now - self.last_out > 5:      # other AIs keep something moving while they work
            self.turn("done")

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

class Wrap:
    def __init__(self, command, to="", host=""):
        self.to, self.host, self.command = to, host, command
        self.tail, self.modes, self.sel, self.wait = b"", {}, None, b""
        self.eaten = False                                 # a click on the arrow, whose release is still to come
        self.part, self.from_ = None, None                 # words you marked in the text box with the mouse; where the mouse went down
        self.open, self.held = b"", b""                    # the unfinished code at the end of the program's output; what we want to say after it
        self.screen, self.above, self.clicks = None, False, None     # above: the last click was outside the text box

    def write(self, d):
        while d:
            d = d[os.write(1, d):]

    def out(self, d):
        """Something of ours. In the middle of one of the program's codes it would break that code, and the rest of it would show as text: then it waits."""
        if self.open:
            self.held += d
        else:
            self.write(d)

    def program(self, d):
        """What the program writes."""
        self.write(d)
        t = self.open + d
        at = unfinished(t)
        self.open = b"" if at < 0 else t[at:] if len(t) - at < 200 else t[at:at + 2] + t[-1:]
        if self.held and not self.open:
            d, self.held = self.held, b""
            self.write(d)

    def send(self, d):
        while d:
            d = d[os.write(self.fd, d):]

    def size(self, *_):
        s = fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8)
        self.h, self.w = struct.unpack("HHHH", s)[:2]
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, s)
        self.sel = None
        if self.screen and (self.screen.w, self.screen.h) != (self.w, self.h):
            self.screen.w, self.screen.h = self.w, self.h

    def follow(self):
        """Bring our copy of the screen up to date."""
        if not self.screen:
            self.screen = textbox.Screen(self.w, self.h)
        s, d = self.screen, self.tail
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

    def typed(self):
        """The words in the text box."""
        try:
            s = self.follow()
            found = textbox.found_box(s.rows, s.y, self.h)
            return textbox.joined(found, self.w) if found else ""
        except Exception:                                  # never in the way of the Return itself
            return ""

    def region(self, above):
        if above != self.above:
            self.above = above
            self.out((textbox.GREY if above else textbox.GREEN).encode())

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
        return bool(self.watch) and self.watch.app == "Claude" and not first < y <= last

    def mark(self, start, end):
        """You dragged the mouse from one place (column, row) to another. In the text box, what you type next takes its place."""
        self.part = None
        found, s = self.box()
        a, b = (textbox.index(found, self.w, r + s.top(), c) for c, r in sorted((start, end), key=lambda p: (p[1], p[0])))
        if a is not None and b is not None and b > a:
            self.part = (a, b, textbox.joined(found, self.w))

    def replace(self, d):
        """The keys that take the marked words away, if this is typing, a paste or Backspace."""
        (a, b, words), self.part = self.part, None
        delete = d in (b"\x7f", b"\x08", b"\x1b[3~", b"\x1b[127u")
        if not delete and not (d[0] >= 32 and d[0] != 127 or d.startswith(b"\x1b[200~")):
            return d
        found, s = self.box()
        if textbox.joined(found, self.w) != words:
            return d
        at = self.cursor()
        y = textbox.cursor_row(s.rows, s.y, s.h)
        here = textbox.index(found, self.w, y if y != s.y else s.y, s.x if y == s.y else 10 ** 6) if at else None
        if here is None:
            return d
        self.send(textbox.replacing(len(words), a, b, here).encode())
        time.sleep(0.04)
        return b"" if delete else d

    def on_arrow(self, col, row):
        """Is this the little arrow at the start of the text box?"""
        if sys.platform == "darwin" and os.environ.get("TERM_PROGRAM") == "ghostty":
            return False                                   # there it is a button of its own (closer.swift), not the arrow
        if col > 3 or self.to or self.host:                # a program on another computer: its files are there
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
            self.out(b"\x07")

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
            a = json.load(open(f"{HOME}/.claude/sessions/{self.pid}.json"))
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
        if self.open:
            return None
        self.out(b"\x1b[6n")
        got, end = b"", time.time() + 0.6
        while time.time() < end:
            if select.select([0], [], [], 0.1)[0]:
                got += os.read(0, 4096)
                m = re.search(rb"\x1b\[(\d+);(\d+)R", got)
                if m:
                    self.wait += got[:m.start()] + got[m.end():]
                    return int(m[1]) - 1, int(m[2]) - 1
        self.wait += got
        return None

    def select_all(self):
        s = self.follow()
        at = self.cursor()
        if not at:
            return
        found = textbox.found_box(s.rows, s.y, self.h)
        if not found:
            return
        self.sel = (found, s.y - at[0])                    # where our copy of the screen lies on the real one
        copy = base64.b64encode(textbox.joined(found, self.w).encode()).decode()
        self.out((textbox.paint(*self.sel) + f"\x1b]52;c;{copy}\x07").encode())

    def keys(self, d):
        """What the user typed. Returns what the program should get."""
        for k in ALL:
            if k in d:
                a, b = d.split(k, 1)
                self.send(self.keys(a)) if a else None
                if self.above:
                    self.select_above()
                elif not self.sel:
                    self.select_all()
                return self.keys(b) if b else b""
        if b"\x1b[I" in d or b"\x1b[O" in d:               # this terminal came to the front, or left it
            self.watch.focused = d.rfind(b"\x1b[I") > d.rfind(b"\x1b[O")
            if self.watch.focused:
                self.watch.look()
                self.look_of_project()
            if not self.modes.get(1004):
                d = d.replace(b"\x1b[I", b"").replace(b"\x1b[O", b"")
        elif d and not d.startswith(b"\x1b[<35;"):
            self.watch.focused = self.watch.focused or not states.told(self.watch.tty)   # typed by the agents page, not here
            self.watch.look()
        if d in (b"\r", b"\x1b[13u") and self.watch.state != "waiting":
            words = self.typed()
            self.watch.readable(words)
            self.watch.sent(words)
        elif d and d[0] >= 32 and d[0] != 127:
            self.watch.count += len(d)
        press = re.search(rb"\x1b\[<0;(\d+);(\d+)M", d)
        if self.eaten and re.search(rb"\x1b\[<0;\d+;\d+m", d):   # the end of a click on the arrow
            self.eaten = False
            d = re.sub(rb"\x1b\[<0;\d+;\d+m", b"", d, count=1)
        if press and self.on_arrow(int(press[1]) - 1, int(press[2]) - 1):
            self.attach()
            rest = d[:press.start()] + d[press.end():]
            self.eaten = not re.search(rb"\x1b\[<0;\d+;\d+m", rest)
            return re.sub(rb"\x1b\[<0;\d+;\d+m", b"", rest, count=1)
        for m in re.finditer(rb"\x1b\[<0;(\d+);(\d+)([Mm])", d):    # dragging, in a program that follows the mouse
            at = (int(m[1]) - 1, int(m[2]) - 1)
            if m[3] == b"M":
                self.part, self.from_ = None, at
            elif self.from_ and self.from_ != at:
                self.mark(self.from_, (at[0] + 1, at[1]) if at > self.from_ else at)
                self.from_ = None
        if self.part and d and not re.fullmatch(rb"(?:\x1b\[<\d+;\d+;\d+[Mm]|\x1b\[[IO])+", d):
            d = self.replace(d)
            if not d:
                return d
        if press:
            self.click(int(press[2]) - 1)
        elif d and (d[0] >= 32 and d[0] != 127 or d.startswith(b"\x1b[200~")):
            self.region(False)                             # typing goes to the box
        if self.sel and d and not re.fullmatch(rb"(?:\x1b\[<(?:3[2-9]|6\d);\d+;\d+[Mm]|\x1b\[[IO])+", d):
            found, up = self.sel
            self.sel = None
            self.out(textbox.paint(found, up, on=False).encode())
            if d in (b"\x7f", b"\x08", b"\x1b[3~", b"\x18", b"\x1b[127u"):
                return textbox.clearing(found).encode()
            if d[0] >= 32 and d[0] != 127 or d.startswith(b"\x1b[200~"):
                self.send(textbox.clearing(found).encode())
                time.sleep(0.03)
        if self.to or self.host:
            m = PASTE.search(d)
            text = m[1] if m else d if len(d) > 3 and d[:1] in b"/'" else b""
            files = dropped(text.decode("utf-8", "replace")) if text else None
            if files:
                self.send(d[:m.start()] if m else b"")
                threading.Thread(target=self.carry, args=(files, bool(m)), daemon=True).start()
                return d[m.end():] if m else b""
        elif d in SUSPEND:
            self.suspend()
            return b""
        return d

    def look_of_project(self):
        """A project may have a look of its own."""
        try:
            looks = open(HOME + "/.cache/leet-blocks/project-looks").read().split("\n")
        except OSError:
            return
        if any(looks):
            subprocess.Popen([HOME + "/.local/bin/leet", "_in", self.watch.folder], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def carry(self, files, marked):
        try:
            text = written(upload(self.to, self.host, files), self.to)
        except Exception as e:
            self.out(b"\x07")
            text = f"(not copied: {str(e)[:80]}) "
        t = text.encode()
        self.send(b"\x1b[200~" + t + b"\x1b[201~" if marked else t)

    def suspend(self):
        """Ctrl Z: step aside for the shell; fg comes back."""
        self.out(b"\x1b[?1004l\x1b[<u" + b"".join(b"\x1b[?%dl" % m for m, on in self.modes.items() if on and m not in (7, 25)) + b"\x1b[?25h\r\n")
        termios.tcsetattr(0, termios.TCSADRAIN, self.old)
        os.kill(os.getpid(), signal.SIGSTOP)
        tty.setraw(0)
        self.out(b"".join(b"\x1b[?%d%s" % (m, b"h" if on else b"l") for m, on in self.modes.items()) + b"\x1b[?1004h\x1b[>1u")
        s = fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8)   # a change of size makes it draw everything again
        h, w, x, y = struct.unpack("HHHH", s)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", h, max(1, w - 1), x, y))
        time.sleep(0.1)
        self.size()

    def cut(self, n, _):
        """The window was closed, or the computer is shutting down."""
        if getattr(self, "watch", None):
            self.watch.ended(False)
        try:
            os.kill(self.pid, n)
        except OSError:
            pass
        sys.exit(128 + n)

    def run(self):
        size = fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8)
        self.old = termios.tcgetattr(0)
        pid, self.fd = pty.fork()
        self.pid = pid
        if pid == 0:
            fcntl.ioctl(0, termios.TIOCSWINSZ, size)
            termios.tcsetattr(0, termios.TCSANOW, self.old)
            os.environ["LEET_WRAP"] = f"{os.getppid()} {os.ttyname(0)}"
            try:
                os.execvp(self.command[0], self.command)
            except OSError as e:
                print(f"{self.command[0]}: {e.strerror}")
                os._exit(127)
        self.size()
        signal.signal(signal.SIGWINCH, self.size)
        for s in (signal.SIGHUP, signal.SIGTERM):
            signal.signal(s, self.cut)
        tty.setraw(0)
        self.clicks = click_pipe()
        self.watch, followed = Watch(self), 0
        self.out(b"\x1b[?1004h")                           # tell us when you come and go
        try:
            while True:
                self.watch.tick()
                if 64 < len(self.tail) < 20000 and time.time() - followed > 1:
                    followed = time.time()                 # something small keeps moving, so there is no quiet moment
                    self.follow()
                watch = [0, self.fd] + ([self.clicks] if self.clicks is not None else [])
                try:
                    ready = select.select(watch, [], [], 0 if self.wait else 0.3 if len(self.tail) > 64 else 1)[0]
                except InterruptedError:
                    continue
                if not ready and not self.wait:
                    if len(self.tail) > 64:
                        self.follow()                      # a quiet moment
                    continue
                if self.clicks in ready:
                    try:                                   # from leet-closer: x y width height scale
                        n = [float(v) for v in os.read(self.clicks, 200).decode().strip().split("\n")[-1].split()]
                        high = struct.unpack("HHHH", fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8))[3]
                        if not any(self.modes.get(m) for m in (1000, 1002, 1003)) and high:
                            row = lambda y: int((y * n[4] - max(0, n[3] * n[4] - high) / 2) / (high / self.h))
                            wide = struct.unpack("HHHH", fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8))[2] or n[2] * n[4]
                            col = lambda x: int((x * n[4] - max(0, n[2] * n[4] - wide) / 2) / (wide / self.w) + 0.5)
                            if len(n) == 7:
                                self.mark((col(n[0]), row(n[1])), (col(n[5]), row(n[6])))
                            else:
                                self.part = None
                                self.click(row(n[1]))
                    except (ValueError, IndexError, OSError):
                        pass
                if self.fd in ready:
                    try:
                        d = os.read(self.fd, 65536)
                    except OSError:
                        break
                    if not d:
                        break
                    if len(d) > 8:
                        self.watch.last_out = time.time()
                    d = self.watch.filter(d)
                    self.program(d)
                    if self.sel and (b"\x1b[?2026l" in d or len(d) < 4000):      # keep the words marked if they were drawn over
                        self.out(textbox.paint(*self.sel).encode())
                    self.tail += d
                    if len(self.tail) > 1_500_000:         # too much to follow: go on from the next whole code
                        cut = self.tail.find(b"\x1b", len(self.tail) - 1_000_000)
                        self.tail = self.tail[cut + 2 * (self.tail[cut:cut + 2] == b"\x1b\\"):] if cut >= 0 else b""
                    if b"\x1b[?" in d:
                        for m in re.finditer(rb"\x1b\[\?([\d;]+)([hl])", d):
                            for n in m[1].split(b";"):
                                if n and int(n) not in (2026, 6):
                                    self.modes[int(n)] = m[2] == b"h"
                                    if n == b"1004" and m[2] == b"l":
                                        self.out(b"\x1b[?1004h")
                if 0 in ready or self.wait:
                    d, self.wait = self.wait, b""
                    if 0 in ready:
                        d += os.read(0, 65536)
                        if not d:
                            break
                    while b"\x1b[200~" in d and b"\x1b[201~" not in d.rsplit(b"\x1b[200~", 1)[1] and select.select([0], [], [], 1)[0]:
                        d += os.read(0, 65536)             # the rest of a long paste
                    d = self.keys(d)
                    if d:
                        self.send(d)
                        self.watch.typed = time.time()
        finally:
            if self.open:                                  # it stopped halfway: close that code
                self.open = b""
                self.write(b"\x1b\\")
            self.out(b"\x1b[?1004l")
            states.gone(self.watch.tty)
            self.region(False)
            termios.tcsetattr(0, termios.TCSADRAIN, self.old)
        code = os.waitpid(pid, 0)[1]
        self.watch.ended(os.WIFEXITED(code) and os.WEXITSTATUS(code) in (0, 1, 130) and self.watch.state != "working")
        return os.WEXITSTATUS(code) if os.WIFEXITED(code) else 128 + os.WTERMSIG(code)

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

def inside():
    """Is this terminal already the inner one of another wrap.py? A new tab may inherit the mark, but not that terminal."""
    pid, _, at = os.environ.get("LEET_WRAP", "").partition(" ")
    return bool(at) and at == os.ttyname(0) and recover.alive(pid)

def main():
    a, to, host = sys.argv[1:], "", ""
    if a[:1] == ["--to"] and a[1:]:
        to, a = a[1], a[2:]
    elif a[:1] == ["--ssh"] and a[1:]:
        host, a = a[1], a[2:]
    if not a or a[0] in ("--to", "--ssh"):
        sys.exit(__doc__.strip())
    if not (sys.stdin.isatty() and sys.stdout.isatty()) or os.environ.get("NO_WRAP") or inside():
        os.execvp(a[0], a)
    sys.exit(Wrap(a, to, host).run())

if __name__ == "__main__":
    main()
