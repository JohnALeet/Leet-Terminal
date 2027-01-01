"""The extras of a Leet Terminal window on Linux and Windows: files dragged in from Windows, clicks, select all, plain
signs, the theme's colours, the bar's width, and the blocks you locked in place. leet-shell asks them, and does without any that fails.
None of them may stand between you and tmux: they answer, leet-shell passes on. What tmux can do itself is in tmux.conf."""
import os, re, shlex, subprocess
import base, clicks, startpage, textbox

HOME = os.path.expanduser("~")
CONF = HOME + "/.config/ghostty/"

def leet(tty_, *what):
    """Run leet for the block that has this terminal."""
    return subprocess.Popen([HOME + "/.local/bin/leet", *what], env={**os.environ, "LEET_TTY": tty_},
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

class Extras:
    """keys: what each makes of what you type. drawing: of what tmux draws. often: once a second, and after a new size. last: said when it all ends."""
    def __init__(self, ask, session, out):
        self.ask, self.session, self.out, self.theme = ask, session, out, 0
        page = self.page = startpage.Page(ask, session, leet)
        self.plain = not os.environ.get("GHOSTTY_RESOURCES_DIR") and os.environ.get("TERM") != "xterm-ghostty"      # it knows nothing of the theme; Ghostty reads that itself
        self.keys = {"dropped files": dropped, "clicks": clicks.Clicks(ask, session, leet, page).keys, "select all": textbox.InTmux(ask, session, out).keys}
        self.drawing = {"signs": Signs().drawn} if os.environ.get("WT_SESSION") else {}
        self.drawing["pointer"] = lambda d: d.replace(b"\x1b[?1003l", b"").replace(b"\x1b[?1000l", b"")      # tmux doesn't ask where the pointer is, but the lights need it
        self.often = {"wallpaper": self.wallpaper, "the bar's width": self.keep_bar, "colours": self.colours, "start page": page.refit}
        try:
            if any(k.startswith("place-") and v.endswith(" locked") for k, v in base.settings().items()):
                self.often = {"locked blocks": self.locked, **self.often}
        except (OSError, UnicodeError):
            pass
        self.last = b"\x1b]104\x1b\\\x1b]110\x1b\\\x1b]111\x1b\\\x1b]112\x1b\\" * self.plain
        out(b"\x1b[?1003h\x1b[?1006h" + b"\x1b[?1036h" * bool(os.environ.get("XTERM_VERSION")))      # xterm: Alt B as Esc b, not as a letter with an accent

    def wallpaper(self):
        del self.often["wallpaper"]
        leet("", "background")

    def locked(self):
        """The blocks you locked in place, once, as soon as there is a block. New tabs get them from tmux.conf."""
        tty_ = self.ask("display-message", "-p", "-t", self.session, "#{pane_tty}").strip()
        if tty_:
            del self.often["locked blocks"]
            leet(tty_, "_start")

    def keep_bar(self):
        """tmux shares a new width between the blocks, which stretches the bar or squashes it until it takes no clicks: 13 columns again."""
        for l in self.ask("list-panes", "-s", "-t", self.session, "-F", "#{pane_id} #{window_panes} #{window_width} #{window_zoomed_flag} #{pane_width} #{pane_title}").splitlines():
            p, n, wide, zoomed, now, title = l.split(" ", 5)
            if title == "widgets" and int(n) > 1 and int(wide) >= 40 and zoomed == "0" and now != "13":
                self.ask("resize-pane", "-t", p, "-x", "13")

    def colours(self):
        """The theme's colours for this terminal, if they changed."""
        try:
            t = os.stat(CONF + "theme-now.conf").st_mtime_ns
            if t == self.theme:
                return
            with open(CONF + "theme-now.conf") as f:
                words = f.read()
        except OSError:
            return
        first, self.theme = not self.theme, t
        if not first:                                      # and the start pages are drawn again: their words have colours of their own
            self.page.again()
            self.ask("source-file", "-q", CONF + "theme-tmux.conf")
        if self.plain:
            rgb = lambda c: f"rgb:{c[:2]}/{c[2:4]}/{c[4:]}"
            out = "".join(f"\x1b]{n};{rgb(m[1])}\x1b\\" for n, key in ((10, "foreground"), (11, "background"), (12, "cursor-color")) for m in [re.search(rf"(?m)^{key} = #(\w{{6}})", words)] if m)
            out += "".join(f"\x1b]4;{i};{rgb(c)}\x1b\\" for i, c in re.findall(r"(?m)^palette = (\d+)=#(\w{6})", words))
            self.out(out.encode())

class Signs:
    """Windows shows these signs as coloured pictures, too wide for their place: plain ones of the same meaning."""
    PLAIN = {a.encode(): b.encode() for a, b in zip("⏺✳⏸⏹▶◀✔✖⚠☑✴❇◼◻⏩⏪", "●✱‖■►◄✓✕▲✓✶✱■□»«")}
    SIGN = re.compile(b"(" + b"|".join(PLAIN) + rb")(?!\xef\xb8\x8f)")
    rest = b""
    def drawn(self, d):
        d, self.rest = self.rest + d, b""
        for k in (1, 2):                                   # a sign cut in two: wait for the rest
            if len(d) >= k and d[-k] >= 0xe0:
                d, self.rest = d[:-k], d[-k:]
                break
        return self.SIGN.sub(lambda m: self.PLAIN[m[1]], d)

DROP = re.compile(rb"(\x1b\[200~)?((?:[\"']?[A-Za-z]:\\[^\"'\r\n]+[\"']? ?)+)(\x1b\[201~)?")
def dropped(d):
    """Files dragged in from Windows arrive as C:\\...: the programs here need /mnt/c/..."""
    m = DROP.fullmatch(d)
    if not m or not os.path.isdir("/mnt/c/Windows"):
        return d
    found = re.findall(r"\"([^\"]+)\"|'([^']+)'|([A-Za-z]:\\.+?)(?= [A-Za-z]:\\| [\"']|\s*$)", m[2].decode("utf-8", "replace"))
    paths = ["/mnt/" + p[0].lower() + p[2:].replace("\\", "/") for p in (a or b or c for a, b, c in found)]
    if not paths or not all(map(os.path.exists, paths)):
        return d
    return (m[1] or b"") + (" ".join(map(shlex.quote, paths)) + " ").encode() + (m[3] or b"")
