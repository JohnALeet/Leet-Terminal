#!/usr/bin/env python3
"""Runs a program in this terminal and adds two things to it:
Cmd A selects just the text you are typing, and a file dropped or pasted into a program
on another computer is copied there first.

  wrap.py COMMAND ...                 a program on this computer
  wrap.py --ssh HOST COMMAND ...      any other computer
"""
import base64, fcntl, glob, json, os, pty, re, select, shlex, shutil, signal, struct, subprocess, sys, tarfile, termios, threading, time, tty
import textbox

HOME = os.path.expanduser("~")
ALL = (b"\x1b[9005~", b"\x1b[97;9u")                       # Cmd A
SUSPEND = (b"\x1a", b"\x1b[122;5u")
PASTE = re.compile(rb"\x1b\[200~(.*?)\x1b\[201~", re.S)

def quote(p):
    return re.sub(r"([^\w@%+=:,./~\-\u0080-\U0010ffff])", r"\\\1", p)

def dropped(text):
    """The files meant by pasted or dropped text, or None if it is anything else."""
    t = text.strip()
    if not t or len(t) > 20000 or "\n" in t and not t.startswith(("/", "'", "file:")):
        return None
    if os.path.isabs(t) and os.path.exists(t):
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
        self.screen, self.above, self.clicks = None, False, None     # above: the last click was outside the text box

    def out(self, d):
        while d:
            d = d[os.write(1, d):]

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
        cut = d.rfind(b"\x1b", max(0, len(d) - 32))        # half a code at the end waits for the rest
        whole = d if cut < 0 or re.match(rb"\x1b(\[[\d;:?<>=]*[ -/]*[@-~]|\][^\x07\x1b]*(\x07|\x1b\\)|[^\[\]])", d[cut:]) else d[:cut]
        self.tail = d[len(whole):]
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

    def on_arrow(self, col, row):
        """Is this the little arrow at the start of the text box?"""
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
            subprocess.Popen([HOME + "/.local/bin/wave", "attach"], stdin=0, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=False)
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
            c = (d.get("message") or {}).get("content") if d.get("type") in ("user", "assistant") and not d.get("isMeta") and not d.get("isSidechain") else None
            text = c if isinstance(c, str) else "\n\n".join(p.get("text", "") for p in c or [] if isinstance(p, dict) and p.get("type") == "text")
            if text.strip() and not text.lstrip().startswith(("<system-reminder>", "<task-notification>", "<command-", "<local-command")):
                said.append(("❯ " if d["type"] == "user" else "") + text.strip())
        if said:
            subprocess.run(["/usr/bin/pbcopy"], input="\n\n".join(said).encode(), env={**os.environ, "LC_CTYPE": "UTF-8"})

    def cursor(self):
        """Ask the terminal where the cursor is. Anything typed meanwhile is kept."""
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
        found = textbox.find(s.rows, s.y)
        if not found:                                      # the program may keep the cursor elsewhere: look for its box
            for y in range(len(s.rows) - 1, max(-1, len(s.rows) - self.h), -1):
                t = "".join(c for c, _ in s.rows[y])
                if re.match(r"\s*[│┃]?\s*❯[ \u00a0]", t) and y and textbox.RULE.match("".join(c for c, _ in s.rows[y - 1])):
                    found = textbox.find(s.rows, y)
                    break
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
        press = re.search(rb"\x1b\[<0;(\d+);(\d+)M", d)
        if self.eaten and re.search(rb"\x1b\[<0;\d+;\d+m", d):   # the end of a click on the arrow
            self.eaten = False
            d = re.sub(rb"\x1b\[<0;\d+;\d+m", b"", d, count=1)
        if press and self.on_arrow(int(press[1]) - 1, int(press[2]) - 1):
            self.attach()
            rest = d[:press.start()] + d[press.end():]
            self.eaten = not re.search(rb"\x1b\[<0;\d+;\d+m", rest)
            return re.sub(rb"\x1b\[<0;\d+;\d+m", b"", rest, count=1)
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
        self.out(b"\x1b[<u" + b"".join(b"\x1b[?%dl" % m for m, on in self.modes.items() if on and m not in (7, 25)) + b"\x1b[?25h\r\n")
        termios.tcsetattr(0, termios.TCSADRAIN, self.old)
        os.kill(os.getpid(), signal.SIGSTOP)
        tty.setraw(0)
        self.out(b"".join(b"\x1b[?%d%s" % (m, b"h" if on else b"l") for m, on in self.modes.items()) + b"\x1b[>1u")
        s = fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8)   # a change of size makes it draw everything again
        h, w, x, y = struct.unpack("HHHH", s)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", h, max(1, w - 1), x, y))
        time.sleep(0.1)
        self.size()

    def run(self):
        size = fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8)
        self.old = termios.tcgetattr(0)
        pid, self.fd = pty.fork()
        self.pid = pid
        if pid == 0:
            fcntl.ioctl(0, termios.TIOCSWINSZ, size)
            termios.tcsetattr(0, termios.TCSANOW, self.old)
            try:
                os.execvp(self.command[0], self.command)
            except OSError as e:
                print(f"{self.command[0]}: {e.strerror}")
                os._exit(127)
        self.size()
        signal.signal(signal.SIGWINCH, self.size)
        for s in (signal.SIGHUP, signal.SIGTERM):
            signal.signal(s, lambda n, _: (os.kill(pid, n), sys.exit(128 + n)))
        tty.setraw(0)
        self.clicks = click_pipe()
        try:
            while True:
                watch = [0, self.fd] + ([self.clicks] if self.clicks is not None else [])
                try:
                    ready = select.select(watch, [], [], 0 if self.wait else 0.3 if len(self.tail) > 64 else None)[0]
                except InterruptedError:
                    continue
                if not ready and not self.wait:
                    self.follow()                          # a quiet moment
                    continue
                if self.clicks in ready:
                    try:                                   # from wave-closer: x y width height scale
                        n = [float(v) for v in os.read(self.clicks, 200).decode().strip().split("\n")[-1].split()]
                        high = struct.unpack("HHHH", fcntl.ioctl(0, termios.TIOCGWINSZ, b"\0" * 8))[3]
                        if not any(self.modes.get(m) for m in (1000, 1002, 1003)) and high:
                            self.click(int((n[1] * n[4] - max(0, n[3] * n[4] - high) / 2) / (high / self.h)))
                    except (ValueError, IndexError, OSError):
                        pass
                if self.fd in ready:
                    try:
                        d = os.read(self.fd, 65536)
                    except OSError:
                        break
                    if not d:
                        break
                    if self.sel and len(d) > 0:            # keep the words marked if they were drawn over
                        self.out(d + textbox.paint(*self.sel).encode() if b"\x1b[?2026l" in d or len(d) < 4000 else d)
                    else:
                        self.out(d)
                    self.tail = (self.tail + d)[-1_500_000:]
                    if b"\x1b[?" in d:
                        for m in re.finditer(rb"\x1b\[\?([\d;]+)([hl])", d):
                            for n in m[1].split(b";"):
                                if n and int(n) not in (2026, 6):
                                    self.modes[int(n)] = m[2] == b"h"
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
        finally:
            self.region(False)
            termios.tcsetattr(0, termios.TCSADRAIN, self.old)
        code = os.waitpid(pid, 0)[1]
        return os.WEXITSTATUS(code) if os.WIFEXITED(code) else 128 + os.WTERMSIG(code)

def click_pipe():
    """Where wave-closer tells this terminal about clicks (Macs)."""
    if sys.platform != "darwin" or os.environ.get("TERM_PROGRAM") != "ghostty":
        return None
    p = HOME + "/.cache/wave-blocks/clicks/" + os.path.basename(os.ttyname(0))
    try:
        os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
        if not os.path.exists(p):
            os.mkfifo(p, 0o600)
        return os.open(p, os.O_RDWR | os.O_NONBLOCK)
    except OSError:
        return None

def main():
    a, to, host = sys.argv[1:], "", ""
    if a[:1] == ["--to"]:
        to, a = a[1], a[2:]
    elif a[:1] == ["--ssh"]:
        host, a = a[1], a[2:]
    if not a:
        sys.exit(__doc__.strip())
    if not (sys.stdin.isatty() and sys.stdout.isatty()) or os.environ.get("NO_WRAP"):
        os.execvp(a[0], a)
    sys.exit(Wrap(a, to, host).run())

if __name__ == "__main__":
    main()
