"""The one layer between you and an AI. It passes your keys to the program, and what the program draws to you.
Nothing else belongs here. The extras (extras.py) are asked through a Guard: your keys go on if one fails.
An exception or repeated stall turns that part off. The tab gets a ⚠, and `leet check` tells you why."""
import fcntl, os, pty, re, select, signal, struct, sys, termios, threading, time, traceback, tty

FAULTS = os.path.expanduser("~/.cache/leet-blocks/faults")
SHELL_TIME = 0.5                                            # tmux gets this share; the relay inside it gets the rest
SUSPEND = (b"\x1a", b"\x1b[122;5u")                        # Ctrl Z
PASTE, END = b"\x1b[200~", b"\x1b[201~"
RETURN = re.compile(rb"\r|\x1b\[13u")
CUT = 0.05                                                 # seconds for the rest of a cut-off paste code: your own Esc looks like one and must not wait
FOCUS = re.compile(rb"\x1b\[[IO]")                         # you came to this terminal, or left it
NAME = re.compile(rb"\x1b\][02];(?!\xe2\x9a\xa0)")           # a new name for the tab starts, without a ⚠ yet
LOST = {"box": "Paperclip and select all are off", "watch": "Undo and alerts are off", "undo": "Undo is not working"}

def note(part, e):
    """A line for leet check: where and what kind, never what you typed."""
    try:
        at = traceback.extract_tb(e.__traceback__)[-1:]
        where = f"{os.path.basename(at[0].filename)} line {at[0].lineno}" if at else "?"
        with open(FAULTS, "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M')}\t{part}\t{type(e).__name__} in {where}\n")
    except OSError:
        pass

class Slow(BaseException):
    """An extra took too long. Not an Exception, so that the extra can't catch it by accident."""

class Guard:
    def __init__(self, limit=1):
        self.limit, self.bad, self.slow, self.part, self.deadline = limit, {}, {}, "", 0
        signal.signal(signal.SIGALRM, self.late)
        threading.excepthook = lambda a: self.fault("in the background", a.exc_value)     # else Python writes it over your screen

    def start(self, seconds=None):
        self.deadline = time.monotonic() + (seconds or self.limit)

    def load(self, part, f, seconds):
        for _ in range(2):                                 # no object to call later if the first cold import timed out
            self.start(seconds)
            obj = self.ask(part, f)
            if obj is not None or self.off(part):
                return obj

    def late(self, *_):
        if self.part:
            raise Slow(self.part)

    def off(self, part):
        return part in self.bad

    def ask(self, part, f, *a, other=None):
        """All parts spend the same second. A nested call keeps its caller's alarm."""
        left = self.deadline - time.monotonic()
        if self.off(part) or left <= 0:
            return other
        parent, self.part = self.part, part
        try:
            try:
                if not parent:
                    signal.setitimer(signal.ITIMER_REAL, left)
                return f(*a)
            finally:
                if not parent:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                self.part = parent
        except Slow as e:
            self.part = parent                             # the alarm may ring in the lines just above
            if e.args == (part,):
                self.fault(part, e)
            if parent:                                     # no time left for the caller either
                raise
            return other
        except Exception as e:
            self.fault(part, e)
            return other

    def copy(self, f, *a):
        """Only the undo copy may spend two more seconds before Return goes on."""
        at = time.monotonic()
        signal.setitimer(signal.ITIMER_REAL, 2 + self.deadline - at)
        try:
            return f(*a)
        finally:
            now = time.monotonic()
            self.deadline += min(2, now - at)
            signal.setitimer(signal.ITIMER_REAL, max(0.001, self.deadline - now))      # 0 would mean no limit

    def fault(self, part, e):
        note(part, e)
        if isinstance(e, Slow):
            now = time.monotonic()
            last, self.slow[part] = self.slow.get(part), now
            if last is None or now - last > 600:
                return
        self.bad[part] = True

def prompt_end(d):
    """Where the Return that sends a prompt ends, or 0. Several are a paste of lines; after Esc (Alt) or a \\ it is a new line."""
    found = [] if d.startswith(PASTE) else list(RETURN.finditer(d))
    return found[0].end() if len(found) == 1 and not d[:found[0].start()].endswith((b"\x1b", b"\\")) else 0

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

class Relay:
    def __init__(self, command, to="", host=""):
        self.command, self.to, self.host = command, to, host
        self.modes, self.wait, self.left = {}, b"", b""    # what the program switched on; keys still to pass on; what an extra has not dealt with yet
        self.open, self.held = b"", b""                    # the unfinished code at the end of the program's output; what we want to say after it
        shell = "/" + os.environ.get("LEET_SOCKET", "leet") + "," in os.environ.get("TMUX", "")
        self.guard, self.extras, self.watch = Guard(1 - SHELL_TIME if shell else 1), None, None
        self.keys, self.turn = b"", threading.RLock()      # keys the program has no room for yet; one thread at a time

    def write(self, d):
        if self.guard.bad and b"\x1b]" in d:               # an extra is off: every name of the tab says so
            d = NAME.sub(b"\\g<0>" + "⚠ ".encode(), d)
        while d:
            d = d[os.write(1, d):]

    def out(self, d):
        """Something of ours. In the middle of one of the program's codes it would break that code: then it waits."""
        if self.open:
            self.held += d
        else:
            self.write(d)

    def lost(self, part):
        """Say on the tab what is off, until the tab gets its next name."""
        if part == "undo":
            self.guard.bad[part] = True
        why = LOST.get(part, "An extra is off")
        if part == "box" and not getattr(self.watch, "hook", False):
            why = "Without hooks, undo is off. " + why
        self.out(f"\x1b]2;{why}: leet check\x07".encode())

    def send(self, d):
        """Keys, to the program. What it has no room for waits, and we go on reading what it draws: else a long paste could
        make both wait for each other for ever."""
        with self.turn:
            self.keys += d
        self.flush()
        while self.keys and threading.current_thread() is not threading.main_thread():      # run() does this for the main one
            select.select([], [self.fd], [], 1)
            self.flush()

    def flush(self):
        with self.turn:
            try:
                while self.keys:
                    self.keys = self.keys[os.write(self.fd, self.keys[:65536]):]
            except BlockingIOError:
                pass
            except OSError:                                # the program has ended
                self.keys = b""

    def size(self, *_):
        s = fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8)
        self.h, self.w = struct.unpack("HHHH", s)[:2]
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, s)

    def load(self):
        for part, module, name in (("box", "extras", "Extras"), ("watch", "watch", "Watch")):
            obj = self.guard.load(part, lambda: getattr(__import__(module), name)(self), 3)
            setattr(self, "extras" if part == "box" else part, obj)
            if self.guard.off(part):
                self.lost(part)

    def ask(self, part, name, *a, other=None):
        obj = self.extras if part == "box" else self.watch
        if not obj or self.guard.off(part):
            return other
        try:
            return self.guard.ask(part, lambda: getattr(obj, name)(*a), other=other)
        finally:
            if self.guard.off(part) and part in LOST:
                self.lost(part)
                if part == "watch" and not obj.claude:     # don't leave an old state in the lists
                    self.guard.ask("leave", obj.leave)

    def drawn(self, d):
        """What the program draws."""
        for m in re.finditer(rb"\x1b\[\?([\d;]+)([hl])", d):
            for n in m[1].split(b";"):
                if n and int(n) not in (2026, 6):
                    self.modes[int(n)] = m[2] == b"h"
        d = self.ask("watch", "filter", d, other=d)
        self.write(d)
        t = self.open + d
        at = unfinished(t)
        self.open = b"" if at < 0 else t[at:] if len(t) - at < 200 else t[at:at + 2] + t[-1:]
        if self.held and not self.open:
            mine, self.held = self.held, b""
            self.write(mine)
        if b"\x1b[?1004l" in d:
            self.out(b"\x1b[?1004h")
        self.ask("box", "drawn", d)

    def typed(self, d):
        """What you typed."""
        if d.startswith(PASTE):
            n = len(d) - len(PASTE) - (len(END) if d.endswith(END) else 0)
            self.ask("watch", "heard", b" " * n)           # count the typing without acting on its contents
        else:
            heard = self.ask("watch", "heard", d, other=False)
            if heard is False and self.watch and not self.guard.off("watch") and prompt_end(FOCUS.sub(b"", d)):
                if self.watch.local and not self.watch.hook and self.watch.set.get("snapshots", "on") == "on":
                    self.lost("undo")                      # the key budget ran out before the copy
            if not self.modes.get(1004):                   # the program didn't ask when you come and go
                d = FOCUS.sub(b"", d)
        while d:
            self.left = d
            now = self.ask("box", "typed", d)
            if isinstance(now, tuple):                     # the prefix goes first, with the alarm off
                prefix, d = now
                if prefix:
                    self.send(prefix)
                continue
            d = self.left if now is None else now
            if d in SUSPEND and not self.to and not self.host:
                self.suspend()
            else:
                self.send(d)
            break

    def suspend(self):
        """Ctrl Z: step aside for the shell; fg comes back."""
        self.out(b"\x1b[?1004l\x1b[<u" + b"".join(b"\x1b[?%dl" % m for m, on in self.modes.items() if on and m not in (7, 25)) + b"\x1b[?25h\r\n")
        termios.tcsetattr(0, termios.TCSADRAIN, self.old)
        os.kill(os.getpid(), signal.SIGSTOP)
        tty.setraw(0, termios.TCSANOW)
        self.out(b"".join(b"\x1b[?%d%s" % (m, b"h" if on else b"l") for m, on in self.modes.items()) + b"\x1b[?1004h\x1b[>1u")
        s = fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8)   # a change of size makes it draw everything again
        h, w, x, y = struct.unpack("HHHH", s)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", h, max(1, w - 1), x, y))
        time.sleep(0.1)
        self.size()

    def cut(self, n, _):
        """The window was closed, or the computer is shutting down."""
        self.closed = True
        try:
            os.kill(self.pid, n)
        except OSError:
            pass
        sys.exit(128 + n)

    def run(self, launch):
        size = fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8)
        self.old = termios.tcgetattr(0)
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            fcntl.ioctl(0, termios.TIOCSWINSZ, size)
            termios.tcsetattr(0, termios.TCSANOW, self.old)
            os.environ["LEET_WRAP"] = f"{os.getppid()} {os.ttyname(0)}"
            launch(os.environ["LEET_WRAP"])
            try:
                os.execvp(self.command[0], self.command)
            except OSError as e:
                print(f"{self.command[0]}: {e.strerror}")
                os._exit(127)
        os.set_blocking(self.fd, False)
        self.size()
        signal.signal(signal.SIGWINCH, self.size)
        self.closed = False
        for s in (signal.SIGHUP, signal.SIGTERM):
            signal.signal(s, self.cut)
        try:
            tty.setraw(0, termios.TCSANOW)
            self.load()
            self.out(b"\x1b[?1004h")                       # tell us when you come and go
            pending, until = b"", 0
            self.guard.start()
            while True:
                if not pending and not self.wait and not select.select([0], [], [], 0)[0]:     # a queued key already spent time in the last turn
                    self.guard.start()
                self.ask("watch", "tick")
                rest = self.ask("box", "rest", other=1)
                if pending:
                    rest = min(rest, max(0, until - time.monotonic()))
                also = [self.extras.clicks] if self.extras and self.extras.clicks is not None and not self.guard.off("box") else []
                idle = time.monotonic()
                ready, room, _ = select.select([0, self.fd] + also, [self.fd] if self.keys else [], [], 0 if self.wait else rest)
                self.guard.deadline += time.monotonic() - idle   # waiting for I/O is not time spent by an extra
                if pending and not self.wait and 0 not in ready and time.monotonic() >= until:
                    self.typed(pending)
                    pending = b""
                if room:
                    self.flush()
                    if not ready and not self.wait:
                        continue
                if not ready and not self.wait:
                    self.ask("box", "quiet")
                    continue
                if also and also[0] in ready:
                    self.ask("box", "clicked")
                if self.fd in ready:
                    try:
                        d = os.read(self.fd, 65536)
                    except BlockingIOError:
                        continue
                    except OSError:
                        break
                    if not d:
                        break
                    self.drawn(d)
                if 0 in ready or self.wait:
                    d, self.wait = self.wait, b""
                    if 0 in ready:
                        d += os.read(0, 65536)
                        if not d:
                            break
                    d, pending = pending + d, b""
                    while d:
                        at = d.find(PASTE)
                        if at == 0:
                            end = d.find(END)
                            at = end + len(END) if end >= 0 else 0
                        elif at < 0:                       # the opening code may straddle two reads
                            esc = d.rfind(b"\x1b", -len(PASTE))
                            at = esc if esc >= 0 and PASTE.startswith(d[esc:]) else len(d)
                        if not at:
                            pending, until = d, time.monotonic() + (1 if d.startswith(PASTE) else CUT)
                            break
                        at = prompt_end(d[:at]) or at      # Return and the next key in one go: first the copy, then that key
                        self.typed(d[:at])
                        d = d[at:]
        finally:
            try:
                termios.tcsetattr(0, termios.TCSANOW, self.old)
            finally:
                if self.closed:                            # save even if the terminal is already gone
                    self.guard.start()
                    self.ask("end", "ended", False)
            if self.open:                                  # it stopped halfway: close that code
                self.open = b""
                self.write(b"\x1b\\")
            self.out(b"\x1b[?1004l")
            self.guard.start()
            self.ask("box", "region", False)
            self.ask("leave", "leave")
        code = os.waitpid(self.pid, 0)[1]
        self.guard.start()
        self.ask("end", "ended", os.WIFEXITED(code) and os.WEXITSTATUS(code) in (0, 1, 130))
        return os.WEXITSTATUS(code) if os.WIFEXITED(code) else 128 + os.WTERMSIG(code)
