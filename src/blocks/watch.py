"""Names, recovery and the fallback for chats that do not report their own prompts and status."""
import json, os, re, shlex, subprocess, time
import base, moments, recover, states
from relay import FOCUS, prompt_end

HOME = base.HOME
UNREAD = HOME + "/.cache/leet-blocks/box-unread"           # a line for each time the words in Claude's box could not be read
TITLE = re.compile(rb"\x1b\][02];([^\x07\x1b]*)(?:\x07|\x1b\\)")
NOTICE = re.compile(rb"\x1b\](?:777;notify;|9;(?!4;))[^\x07\x1b]*(?:\x07|\x1b\\)")   # the program's own alerts; ours take their place
DOTS = {"working": "🔵 ", "waiting": "🟠 ", "done": "🟢 "}

class Watch:
    """Follows what the AI in this terminal is doing: names the tab, tells you when it needs you, and
    remembers the project's files before each prompt."""
    def __init__(self, core):
        self.core, self.tty, self.folder = core, os.ttyname(0), os.getcwd()
        label = os.environ.pop("LEET_NAME", "")            # what opened here, where the program only leads to another computer
        self.app = label or {"claude": "Claude", "kiro-cli": "Kiro", "gemini": "Gemini", "codex": "Codex"}.get(os.path.basename(core.command[0]), os.path.basename(core.command[0]))
        self.name, self.topic = label or moments.project(self.folder), ""
        self.state, self.since, self.seen, self.focused, self.shown = "", time.time(), True, True, None
        self.last_out, self.looked, self.set, self.stamp = time.time(), 0, base.settings(), 0
        self.local = not core.to and not core.host
        self.book = dict(pid=os.getpid(), app=self.app, folder=self.folder, tty=self.tty, command=" ".join(shlex.quote(c) for c in core.command), started=time.time(), asked="", draft="", id="", state="", t=time.time())
        self.count = 0                                     # letters typed since the last Return
        self.booked, self.typed, self.ready = None, 0, os.environ.pop("LEET_DRAFT", "")
        self.mine, self.taking = "", None
        self.claude = self.local and os.path.basename(core.command[0]) == "claude"
        self.hook, self.prompt, self.notice = False, 0, b""
        if self.claude:
            with states.pane(self.tty) as d:
                if d.get("pid") != os.getpid():
                    d.clear()
                start = not d.get("started") and not d.get("hook")
                d.update(pid=os.getpid(), started=True)
        if not self.claude or start:
            self.snap("When you started " + self.app, "start")

    def snap(self, words, kind="prompt"):
        if self.local:
            args = self.set, self.folder, words, kind
            self.taking = self.core.guard.copy(moments.remember, *args) if kind == "prompt" else moments.remember(*args)

    def taken(self):
        """Did the last snapshot work? If not, the tab says so until one does."""
        if self.taking and self.taking.poll() is not None:
            failed, self.taking = self.taking.returncode, None
            if failed:
                self.core.lost("undo")
            elif self.core.guard.bad.pop("undo", 0):
                self.core.out(self.title())

    def sent(self, words):
        words = moments.prompt(words)
        if self.claude:
            with states.pane(self.tty) as d:
                if d.get("hook"):
                    return
        if words:
            self.book.update(asked=words[:20000], draft="")
            self.mark()
            self.snap(words)
            if self.claude and self.taking and self.taking.poll() == 0:
                # Return has not reached Claude yet. Its hook need not repeat this copy.
                with states.pane(self.tty) as d:
                    d["copied"] = d.get("copied", []) + [moments.receipt(words)]
            self.turn("working")

    def mark(self):
        """So that Cmd up and down jump between prompts. Claude refuses this code from a hook."""
        if not self.core.modes.get(1049):                  # it writes down the page
            self.core.out(b"\x1b]133;A;redraw=0;aid=leet\x07")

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
        if not moments.on(self.set, "tab-names"):
            return b""
        name = self.mine or self.name + (" · " + self.topic if self.topic else "" if self.name == self.app else " · " + self.app)
        name = re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", name)      # a folder's name may hold codes for the terminal
        return ("\x1b]2;" + DOTS.get(self.state if self.state != "done" or not self.seen else "", "") + name + "\x07").encode()

    def filter(self, d):
        """What the program writes, with our name on the tab and without its own alerts."""
        if len(d) > 8:
            self.last_out = time.time()
        if self.notice:
            d, self.notice = self.notice + d, b""
        if self.claude or moments.on(self.set, "alerts"):
            # A notification may cross two reads. Leave other output streaming, including pictures.
            at = d.rfind(b"\x1b]")
            if at >= 0:
                tail = d[at:]
                if any(p.startswith(tail) or tail.startswith(p) for p in (b"\x1b]777;notify;", b"\x1b]9;")) and b"\x07" not in tail and b"\x1b\\" not in tail:
                    d, self.notice = d[:at], tail if len(tail) < 65536 else tail[:16] + tail[-1:]
            if not self.notice and d.endswith(b"\x1b"):
                d, self.notice = d[:-1], b"\x1b"
            if b"\x1b]" in d:
                d = NOTICE.sub(self.allowed, d)
        if b"\x1b]" not in d:
            return d
        if moments.on(self.set, "tab-names"):
            def named(m):
                t = re.sub(r"^[^\w(]+", "", m[1].decode("utf-8", "replace")).strip()
                self.topic = "" if not t or t.lower() in (self.app.lower(), self.name.lower(), "claude code", "kiro-cli") else t if len(t) <= 32 else t[:31] + "…"
                return self.title()
            d = TITLE.sub(named, d)
        return d

    def allowed(self, m):
        """Only the hook's own terminalSequence may pass, once, while the pane is away."""
        if self.claude:
            with states.pane(self.tty) as d:
                if d.get("bell", "").encode() == m[0]:
                    del d["bell"]
                    if not self.focused:
                        return m[0]
        return b""

    def look(self):
        """You are looking at this terminal."""
        if not self.seen:
            self.seen = True
            if self.hook:
                states.see(ttys=[self.tty])
                self.core.out(self.title())
            else:
                self.save()

    def turn(self, state):
        if state == self.state:
            return
        long, self.state, self.since = time.time() - self.since, state, time.time()
        self.seen = state == "working" or self.focused
        if not self.save():
            return
        if state in ("waiting", "done") and not self.focused and (state == "waiting" or long > 8):
            self.core.out(moments.alert(self.set, self.app, self.name, self.topic, state).encode())
        if state == "done" and self.local:
            moments.finished(self.set, self.folder, self.tty)

    def save(self):
        with states.pane(self.tty) as d:
            if d.get("pid") != os.getpid():
                d.clear()
            if self.claude and d.get("hook"):
                return False
            if self.claude and self.state in ("waiting", "done"):
                d.pop("copied", None)
            d.update(pid=os.getpid(), app=self.app, project=self.name, topic=self.topic, folder=self.folder, state=self.state, t=self.since, seen=self.seen)
        self.core.out(self.title())
        return True

    def sync(self):
        """Mirror the hook on the tab and in recovery. Only the hook decides when to notify."""
        if not self.claude:
            return
        with states.pane(self.tty) as d:
            if not d.get("hook") or d.get("pid") != os.getpid():
                return
            old = self.title()
            self.hook, self.state, self.seen = True, d["state"], d.get("seen", True)
            if d.get("id"):
                self.book["id"] = d["id"]
            if self.prompt != d.get("prompt", 0):
                self.prompt = d["prompt"]
                if self.typed <= d["submitted"]:
                    self.typed = 0
                self.book.update(asked=d["asked"], draft="")
        if self.title() != old:
            self.core.out(self.title())

    def journal(self, now):
        """Kept until the chat ends normally: if it is cut off, recover.py knows where you were."""
        if not self.local:
            return
        if self.ready and now - self.last_out > 1.2 and now - self.book["started"] > 2 or self.typed and now - self.typed > 0.7:
            try:
                self.ready, self.typed, draft = self.core.ask("box", "draft", self.ready, self.typed, other=("", 0, None))
                if draft is not None:
                    self.book["draft"] = draft
            except (OSError, ValueError, IndexError):
                self.ready, self.typed = "", 0
        if self.ready and now - self.book["started"] > 120:
            self.ready = ""
        if self.claude and not self.book["id"]:
            try:
                self.book["id"] = json.load(open(f"{HOME}/.claude/sessions/{self.core.pid}.json")).get("sessionId", "")
            except (OSError, ValueError):
                pass
        self.book["state"] = self.state
        if {**self.book, "t": 0} != self.booked:
            self.book["t"] = now
            self.booked = {**self.book, "t": 0}
            recover.write(f"{recover.DIR}{os.getpid()}.json", self.book)

    def ended(self, normally):
        self.sync()
        if normally and self.state != "working":
            recover.done(os.getpid())
        elif self.local:
            recover.write(f"{recover.DIR}{os.getpid()}.json", {**self.book, "state": self.state, "closed": True})

    def tick(self):
        """Once a second."""
        now = time.time()
        if now - self.looked < 1:
            return
        self.looked = now
        self.sync()
        if not self.hook and not self.seen and states.was_seen(self.tty):    # you read or answered it on the agents page
            self.look()
        mine = (lambda n: n.get(f"wrap-{os.getpid()}") or n.get(self.book["id"], ""))(states.names())
        if mine != self.mine:                              # the name you gave it there
            self.mine = mine
            self.core.out(self.title())
        try:
            t = os.stat(HOME + "/.config/ghostty/leet-settings").st_mtime_ns
            if t != self.stamp:
                self.stamp, self.set = t, base.settings()
        except OSError:
            pass
        if self.shown is None:
            self.shown = True
            self.save()
        self.taken()
        self.journal(now)
        if self.hook:
            return
        if self.claude:
            try:
                s = json.load(open(f"{HOME}/.claude/sessions/{self.core.pid}.json")).get("status")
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

    def heard(self, d):
        """You typed this, or came to this terminal, or left it."""
        if FOCUS.search(d):
            self.focused = d.rfind(b"\x1b[I") > d.rfind(b"\x1b[O")
            if self.claude:
                with states.pane(self.tty) as p:
                    p["focused"] = self.focused
                    if self.focused:
                        p.pop("bell", None)
                        if p.get("hook"):                  # the new request may be newer than our last tick
                            p["seen"] = True
            if self.focused:
                self.look()
                self.look_of_project()
            d = FOCUS.sub(b"", d)
        elif not d.startswith(b"\x1b[<35;"):
            if not self.claude:
                self.focused = self.focused or not states.told(self.tty)   # typed by the agents page, not here
            if self.focused:
                self.look()
        if not d:
            return
        self.typed = time.time()
        fast = re.fullmatch(rb"([^\x00-\x1f\x7f]*[^\x00-\x1f\x7f\\])\r", d)      # the last letters and Return in one go (not \ Return: that is a new line)
        returned = prompt_end(d) == len(d)
        if returned:
            self.sync()                                    # the hook may have spoken since the last tick
        if returned and self.state != "waiting":
            if self.hook:
                if self.count or fast:
                    self.count = 0
                    self.mark()
                return
            words = self.core.ask("box", "typed_words")
            if words is None and not fast:
                return False
            words = (words or "") + (fast[1].decode("utf-8", "replace") if fast else "")
            if not self.core.guard.off("box"):
                self.readable(words)
            self.sent(words)
        elif d[0] >= 32 and d[0] != 127:
            self.count += len(d)

    def leave(self):
        self.sync()
        states.gone(self.tty)

    def look_of_project(self):
        """A project may have a look of its own."""
        try:
            looks = open(HOME + "/.cache/leet-blocks/project-looks").read().split("\n")
        except OSError:
            return
        if any(looks):
            subprocess.Popen([HOME + "/.local/bin/leet", "_in", self.folder], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
