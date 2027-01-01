"""Which layer did it? Runs the real wrap.py, and the real leet-shell with tmux, in a pretend terminal with a home folder
of their own, and compares what goes in with what comes out. leet check and the tests both use this.

A key goes: your terminal > leet-shell > tmux > wrap.py > the AI. (On a Mac: Ghostty > wrap.py > the AI.)
To leave a layer out:  NO_WRAP=1 claude   starts an AI without wrap.py;   LEET_PLAIN=1 bash   a shell without leet-shell and tmux."""
import fcntl, json, os, pty, select, shutil, struct, subprocess, sys, tempfile, termios, time
import textbox

PY = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable
BLOCKS = os.path.dirname(os.path.abspath(__file__))
SOCKET = "leet-try"                                        # never the tmux that has your blocks

# Takes the terminal as its own, as a real window does, and becomes the program.
OWN = "import fcntl, os, sys, termios; fcntl.ioctl(0, termios.TIOCSCTTY, 0); os.execvp(sys.argv[1], sys.argv[1:])"
# The program at the far end. It writes what it was told to (argv 2: pieces, as JSON), and keeps every byte that reaches it (argv 1).
FAR = """import json, os, sys, time, tty
tty.setraw(0)
for piece in json.load(open(sys.argv[2])) if len(sys.argv) > 2 else []:
    os.write(1, bytes.fromhex(piece)); time.sleep(0.004)
f = open(sys.argv[1], "ab", 0); f.write(b"@")
while True:
    d = os.read(0, 65536)
    if not d or d == b"\\x04": sys.exit(7)
    f.write(d)
"""
# In place of leet: it notes what it was asked to do. As the bar, it has the bar's name and stays.
LEET = """#!%s
import os, sys, time
open(os.path.expanduser("~/asked"), "a").write(" ".join(sys.argv[1:]) + "\\n")
if sys.argv[1:] == ["_bar"]:
    print("\\033]2;widgets\\007", end="", flush=True); time.sleep(600)
""" % PY

KEYS = {"letters": b"hello", "accents": "é ü ñ".encode(), "Chinese and emoji": "你好 🙂".encode(), "Ctrl C": b"\x03", "Tab": b"\t", "Backspace": b"\x7f", "Return": b"\r",
        "arrows": b"\x1b[A\x1b[B\x1b[C\x1b[D", "Delete": b"\x1b[3~"}
ONLY_WRAP = {"Alt B": b"\x1bb", "Shift Return": b"\x1b[13;2u", "Shift Tab": b"\x1b[Z", "a paste": b"\x1b[200~two\nlines\x1b[201~", "a click": b"\x1b[<0;9;4M\x1b[<0;9;4m", "the wheel": b"\x1b[<64;9;4M"}

class Terminal:
    """A window with a program in it."""
    def __init__(self, command, env, w=120, h=36, cwd=None):
        self.w, self.h, self.got = w, h, b""
        self.fd, inner = pty.openpty()
        self.size(w, h)
        self.p = subprocess.Popen([PY, "-c", OWN, *command], stdin=inner, stdout=inner, stderr=inner, env=env, cwd=cwd, start_new_session=True)
        os.close(inner)
    def size(self, w, h):
        self.w, self.h = w, h
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", h, w, w * 10, h * 21))
    def read(self, wait=0.05):
        """What came in the meantime. A question for the cursor's place gets an answer, as from a real terminal."""
        end, new = time.time() + wait, b""
        while time.time() < end and select.select([self.fd], [], [], max(0, end - time.time()))[0]:
            try:
                d = os.read(self.fd, 65536)
            except OSError:
                break
            if not d:
                break
            new += d
            if b"\x1b[6n" in d:
                s = self.screen(new)
                os.write(self.fd, b"\x1b[%d;%dR" % (s.y - s.top() + 1, s.x + 1))
        self.got += new
        return new
    def send(self, d):
        while d:
            self.read(0)
            if select.select([], [self.fd], [], 5)[1]:
                d = d[os.write(self.fd, d[:512]):]
            else:
                raise OSError("the terminal takes no more keys")
    def until(self, true, wait=8):
        """Go on until this is so. Returns what it was at last."""
        end = time.time() + wait
        while time.time() < end:
            self.read(0.04)
            now = true()
            if now:
                return now
        return true()
    def screen(self, more=b""):
        s = textbox.Screen(self.w, self.h)
        s.rows = [[] for _ in range(self.h)]
        s.feed((self.got + more).decode("utf-8", "replace"))
        return s
    def rows(self):
        s = self.screen()
        return ["".join(c for c, _ in r) for r in s.rows[s.top():]]
    def close(self):
        if self.p.poll() is None:
            self.p.terminate()
            if self.until(lambda: self.p.poll() is not None, 3) is False:      # reading on: it waits until its last words are out
                self.p.kill(); self.p.wait()
        os.close(self.fd)

class Home:
    """A home folder for one test. with Home(...) as h"""
    def __init__(self, shell="", tools="", conf="", settings="snapshots off\nstart on\n"):
        self.shell, self.tools, self.conf, self.settings = shell, tools, conf, settings
    def __enter__(self):
        self.at = os.path.realpath(tempfile.mkdtemp(prefix="leet", dir="/tmp" if os.access("/tmp", os.W_OK) else None))       # short: tmux allows no long names
        for d in (".local/bin", ".local/share", ".config/ghostty", ".cache/leet-blocks"):
            os.makedirs(f"{self.at}/{d}")
        os.symlink(BLOCKS, self.at + "/.local/share/leet-blocks")
        self.put(".local/bin/leet", LEET, 0o755); self.put("far.py", FAR); self.put(".config/ghostty/leet-settings", self.settings)
        for src, dst in ((self.shell, ".local/bin/leet-shell"), (self.tools, ".local/bin/tools"), (self.conf, ".config/ghostty/tmux.conf")):
            src and shutil.copy(src, f"{self.at}/{dst}")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("LEET", "TMUX", "GHOSTTY", "WT_", "TERM_PROGRAM", "NO_WRAP", "CLAUDE"))}
        self.env.update(HOME=self.at, TMUX_TMPDIR=self.at, LEET_SOCKET=SOCKET, TERM="xterm-256color", LC_ALL="C.UTF-8" if sys.platform == "linux" else "en_US.UTF-8", PYTHONDONTWRITEBYTECODE="1", BASH_SILENCE_DEPRECATION_WARNING="1", HISTFILE="/dev/null")
        return self
    def put(self, name, words, mode=0o644):
        with open(f"{self.at}/{name}", "w") as f:
            f.write(words)
        os.chmod(f"{self.at}/{name}", mode)
    def broken(self, file, words):
        """Our copy of this part, with a fault in it: `bad` is a function that fails."""
        parts = self.at + "/.local/share/leet-blocks"
        if os.path.islink(parts):
            os.unlink(parts); os.mkdir(parts)
            for f in os.listdir(BLOCKS):
                os.symlink(f"{BLOCKS}/{f}", f"{parts}/{f}")
        os.path.lexists(f"{parts}/{file}") and os.unlink(f"{parts}/{file}")
        with open(f"{BLOCKS}/{file}") as f:
            self.put(f".local/share/leet-blocks/{file}", f.read() + "\ndef bad(*_): raise KeyError\n" + words + "\n")
    def read(self, name):
        try:
            with open(f"{self.at}/{name}", "rb") as f:
                return f.read()
        except OSError:
            return b""
    def __exit__(self, *_):
        if self.shell:
            subprocess.run(["tmux", "-L", SOCKET, "kill-server"], env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        shutil.rmtree(self.at, ignore_errors=True)

def press(t, h, keys):
    """Send each of these, and say which ones did not reach the far end as they were."""
    bad = []
    for name, d in keys.items():
        was = len(h.read("got"))
        t.send(d)
        t.until(lambda: len(h.read("got")) >= was + len(d), 3)
        t.read(0.03)
        came = h.read("got")[was:]
        if came != d:
            bad.append((name, d, came))
    return bad

def wrapped(h, pieces=(), w=120, height=36):
    """A terminal with wrap.py and the far program in it, ready for keys."""
    h.put("say", json.dumps([p.hex() for p in pieces]))
    t = Terminal([PY, BLOCKS + "/wrap.py", PY, h.at + "/far.py", h.at + "/got", h.at + "/say"], h.env, w, height, h.at)
    if not t.until(lambda: h.read("got")):
        said = t.got.decode("utf-8", "replace").strip()[-200:]
        t.close()
        raise OSError("wrap.py did not start its program: " + said)
    return t

def shell(h, w=120, height=36):
    """A terminal with leet-shell in it: tmux, one block and the bar."""
    t = Terminal([PY, h.at + "/.local/bin/leet-shell"], h.env, w, height, h.at)
    if not t.until(lambda: any(" × " in r for r in t.rows()) and (w < 70 or b"_bar" in h.read("asked")), 12):      # a narrow window has no bar
        said = " / ".join(r.strip() for r in t.rows() if r.strip())[-200:]
        t.close()
        raise OSError("leet-shell did not draw its blocks: " + said)
    t.read(0.4)
    return t

def tmux(h, *a):
    return subprocess.run(["tmux", "-L", SOCKET, *a], env=h.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode()

def panes(h):
    return [l.split(" ", 1) for l in tmux(h, "list-panes", "-a", "-F", "#{pane_id} #{pane_title}").splitlines()]

def click(t, x, y, button=0):
    """x and y are counted from 0."""
    t.send(b"\x1b[<%d;%d;%dM" % (button, x + 1, y + 1)); t.send(b"\x1b[<%d;%d;%dm" % (button, x + 1, y + 1))

def show(d):
    return repr(d)[2:-1][:40] or "nothing"

def check_wrap():
    """[what is wrong], through wrap.py alone"""
    with Home() as h:
        t = wrapped(h, [b"\x1b[31mred\x1b[0m \x1b]8;;http://a\x07link", b"\x1b]8;;\x07 done"])
        try:
            bad = [f"{name} arrives as {show(came)} in place of {show(d)}" for name, d, came in press(t, h, {**KEYS, **ONLY_WRAP})]
            if b"\x1b[31mred\x1b[0m \x1b]8;;http://a\x07link\x1b]8;;\x07 done" not in t.got:
                bad.append("what a program writes comes out changed")
        finally:
            t.close()
    return bad

def check_shell(program, tools, conf):
    """[what is wrong], through leet-shell and tmux"""
    bad = []
    with Home(program, tools, conf) as h:
        t = shell(h)
        try:
            t.until(lambda: b"background" in h.read("asked"), 5)     # the wallpaper comes by itself, after the start
            top = t.rows()[0]
            for word, does in ((" menu ", "back"), (" + terminal ", "terminal"), (" widgets ", "bar")):
                at = top.rfind(word)
                was = len(h.read("asked"))
                if at < 0:
                    bad.append(f"tmux doesn't draw the button{word.rstrip()}")
                    continue
                click(t, at + 2, 0)
                if not t.until(lambda: h.read("asked")[was:].decode().split() == [does], 3):
                    bad.append(f"a click on{word.rstrip()} does nothing")
            t.send(b"exec %s far.py got\r" % PY.encode())
            if not t.until(lambda: h.read("got"), 5):
                return bad + ["a command typed in a block doesn't run"]
            bad += [f"{name} arrives as {show(came)} in place of {show(d)}" for name, d, came in press(t, h, KEYS)]
            n, x = len(panes(h)), t.rows()[0].find(" × ")
            click(t, x + 1, 0)
            if not t.until(lambda: len(panes(h)) < n, 4):
                bad.append("a click on the × doesn't close its block")
        finally:
            t.close()
    return bad

def layers():
    """What a key goes through in this terminal, from the outside in."""
    e, out = os.environ, []
    if e.get("WT_SESSION"): out.append("Windows Terminal")
    elif e.get("WAVETERM") or e.get("TERM_PROGRAM") == "waveterm": out.append("Wave")
    elif e.get("GHOSTTY_RESOURCES_DIR") or e.get("TERM_PROGRAM") == "ghostty": out.append("Ghostty")
    elif e.get("TERM_PROGRAM") not in (None, "tmux"): out.append(e["TERM_PROGRAM"])
    else: out.append("your terminal")
    if e.get("SSH_CONNECTION"): out.append("ssh")
    if e.get("WSL_DISTRO_NAME"): out.append("WSL")
    if e.get("TMUX"): out += ["leet-shell", "tmux"] if "/leet," in e["TMUX"] else ["tmux"]
    import wrap
    return out + ["the AI"] if wrap.simple() else out + ["relay.py", "the AI"]
