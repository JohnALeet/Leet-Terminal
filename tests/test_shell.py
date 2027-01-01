"""Shell clicks in zsh, and the blocks on Linux and Windows. Each test has its own terminal and home."""
import contextlib, glob, os, re, select, shutil, time, unittest
import common, clicks, probe, shell

class Queue(unittest.TestCase):
    def starts(self, shell, args, rc, source):
        with probe.Home(settings="recent off\nstart off\n") as h:
            h.put(".config/ghostty/jobs.json", '{"items":[{"state":"waiting","id":"j","folder":"' + h.at + '/gone"}]}')
            h.put(".local/bin/claude", "#!/bin/sh\nexit 1\n", 0o755); h.put(".local/bin/tools", "#!/bin/sh\nexit 0\n", 0o755)
            h.put(rc, 'source "$STARTUP"\n' + ("_tools_draw() { :; }\n" if shell == "zsh" else ""))
            env = {**h.env, "PATH": h.at + "/.local/bin:" + h.env["PATH"], "STARTUP": common.SRC + source, "ZDOTDIR": h.at, "LEET_PLAIN": "1"}
            t = probe.Terminal([shell, *args], env, cwd=h.at)
            try:
                self.assertTrue(t.until(lambda: b"Its folder is gone." in h.read(".config/ghostty/jobs.json"), 3), t.got)
            finally:
                t.send(b"exit\n"); t.close()

    def test_linux_queue_startup(self):
        self.starts("bash", ["--noprofile", "--rcfile", ".bashrc", "-O", "extglob", "-i"], ".bashrc", "/linux/leet.bash")

    @unittest.skipUnless(shutil.which("zsh"), "zsh isn't installed")
    def test_mac_queue_startup(self):
        self.starts("zsh", ["-d"], ".zshrc", "/ghostty/tools.zsh")

@unittest.skipUnless(shutil.which("zsh"), "zsh isn't installed")
class Zsh(unittest.TestCase):
    def click(self, pieces, want, drag=b"", replay=False):
        with probe.Home() as h:
            h.put(".zshrc", r'''bindkey -e
source "$ATTACH"
_dragged() { print -rn -- "$*" >drag }
_observed() { _clicked "$@"; print -rn -- "$BUFFER" >done }
zle -N _observed; zle -F -w $_click_fd _observed
_save() { print -rn -- "$BUFFER" >got }
zle -N _save; bindkey '^G' _save; bindkey '\e[D' backward-char
bindkey -s '\e[8;' '!'
PROMPT='READY> '
''')
            t = probe.Terminal(["zsh", "-d"], {**h.env, "ZDOTDIR": h.at, "TERM_PROGRAM": "ghostty", "ATTACH": common.SRC + "/ghostty/attach.zsh"}, cwd=h.at)
            try:
                self.assertTrue(t.until(lambda: b"READY>" in t.got and b"\x1b[?2004h" in t.got), t.got)
                with open(glob.glob(h.at + "/.cache/leet-blocks/clicks/*")[0], "w") as pipe:
                    pipe.write("10 20 1200 756 1 30 40\n")
                # Read the query ourselves: probe normally sends its own cursor reply.
                out = b""
                while b"\x1b[16t\x1b[6n" not in out:
                    self.assertTrue(select.select([t.fd], [], [], 2)[0], out); out += os.read(t.fd, 4096)
                end = time.monotonic() + 1.35
                for d in pieces:
                    t.send(d); time.sleep(0.03)
                self.assertTrue(t.until(lambda: os.path.isfile(h.at + "/done"), end - time.monotonic()), t.got)
                if replay:                      # wake zle, then save after it processes the queued keys
                    t.send(b"\x05"); t.read(0.1); t.send(b"\x07")
                    self.assertTrue(t.until(lambda: os.path.isfile(h.at + "/got"), 1))
                self.assertEqual(h.read("got" if replay else "done"), want.encode(), t.got)
                self.assertEqual(h.read("drag"), drag)
            finally:
                t.p.kill(); t.close()

    def test_click_keeps_keys(self):
        self.click([b"aR\x1b[6;2", b"1;10tbR\xc3", b"\xa9x\x1b[Dy\x1b[8;", b"12R"], "aRbRéyx", b"8 12 21 10", True)

    def test_click_printable(self):
        self.click([b"aR\xc3", b"\xa9\x1b[8;12R!\x1b[6;21;10t"], "aRé!", b"8 12 21 10")

    def test_click_missing_cell_size(self):
        self.click([b"ab\x1b[3;11Rx"], "abx")

    def test_click_missing_reply(self):
        self.click([b"ab\x1b[6;21;10t\x1b[8;"], "ab!", replay=True)      # even the unfinished reply is a key

    def menu_reply(self, event, keys, want, action=b""):
        with probe.Home() as h:
            h.put(".zshrc", r'''bindkey -e
_TOOLS_SHOWN=$TTY
source "$SRC/ghostty/attach.zsh"; source "$SRC/ghostty/tools.zsh"
_tools_rows=3 _tools_live=1
_tools_press() { print -rn -- "$*" >action }; _tools_light() { print -rn -- light >action }
_save() { print -rn -- "$BUFFER" >got }; zle -N _save; bindkey '^G' _save
bindkey -s R '!'; bindkey -s '\e[8;' '?'; bindkey '\e[D' backward-char
PROMPT='READY> '
''')
            t = probe.Terminal(["zsh", "-d"], {**h.env, "ZDOTDIR": h.at, "SRC": common.SRC}, cwd=h.at)
            try:
                self.assertTrue(t.until(lambda: b"READY>" in t.got and b"\x1b[?2004h" in t.got), t.got)
                t.send(b"\x1b[<" + event)
                out = b""                       # answer the query instead of letting probe answer it
                while b"\x1b[6n" not in out:
                    self.assertTrue(select.select([t.fd], [], [], 2)[0], out); out += os.read(t.fd, 4096)
                t.send(keys + b"\x07")
                self.assertTrue(t.until(lambda: os.path.isfile(h.at + "/got"), 1.5), t.got)
                self.assertEqual(h.read("got"), want.encode()); self.assertEqual(h.read("action"), action)
            finally:
                t.p.kill(); t.close()

    def test_menu_cursor_reply(self):
        self.menu_reply(b"0;7;17m", b"\xc3\xa9R\x1b[16;12Rx", "é!x", b"4 7")

    def test_menu_cursor_timeout(self):
        for event in (b"0;7;17m", b"35;7;17M"):       # don't press or light up a button at a guessed row
            with self.subTest(event=event):
                self.menu_reply(event, b"ab\x1b[D\x1b[8;", "a?b")

class ShellInput(unittest.TestCase):
    @contextlib.contextmanager
    def window(self, settings=b"", early=b"", extras="raise KeyError"):
        with probe.Home() as h:
            with open(h.at + "/.config/ghostty/leet-settings", "wb") as f:
                f.write(settings)
            h.broken("shell.py", extras)                  # just the relay, with a tmux that keeps drawing
            h.put(".local/bin/tmux", f"#!{probe.PY}\n" + '''import os, select, sys, termios, tty
if 'new-session' not in sys.argv: sys.exit()
tty.setraw(0, termios.TCSANOW)
print('BAR' if 'split-window' in sys.argv else 'PLAIN', flush=True)
with open('got', 'ab', 0) as f:
    while True:
        if select.select([0], [], [], .005)[0]: f.write(os.read(0, 4096))
        os.write(1, b'.')
''', 0o755)
            cmd = [probe.PY, common.SHELL]
            if early:                                 # leave the line queued before leet-shell starts
                cmd = [probe.PY, "-c", "import os, select, sys; select.select([0], [], []); os.execv(sys.argv[1], sys.argv[1:])", *cmd]
            t = probe.Terminal(cmd, h.env, cwd=h.at)
            try:
                if early: t.send(early)
                self.assertTrue(t.until(lambda: b'BAR' in t.got or b'PLAIN' in t.got, 2), t.got)
                yield h, t
            finally:
                t.close()

    def test_startup_typeahead(self):
        with self.window(early=b"early\n") as (h, t):
            self.assertTrue(t.until(lambda: h.read("got") == b"early\n", .5), h.read("got"))

    def test_old_tmux(self):
        """It would show an error and eat every key: say so, and leave the shell that asked."""
        for says, runs in (("tmux 3.2a", False), ("tmux 3.3a", False), ("tmux 3.4", True), ("tmux next-3.6", True), ("tmux master", True)):
            with self.subTest(says=says), probe.Home() as h:
                h.put(".local/bin/tmux", f'#!/bin/sh\n[ "$1" = -V ] && echo "{says}" || echo RUNS\n', 0o755)
                t = probe.Terminal([probe.PY, common.SHELL], h.env, cwd=h.at)
                try: self.assertTrue(t.until(lambda: (b"RUNS" if runs else b"3.4 or newer") in t.got, 5), t.got); self.assertEqual(b"RUNS" in t.got, runs)
                finally: t.close()

    def test_half_mouse_during_draws(self):
        with self.window() as (h, t):
            t.send(b"a\x1b[<0;")
            self.assertTrue(t.until(lambda: h.read("got") == b"a\x1b[<0;", .3), h.read("got"))

    def test_mouse_rest_is_here(self):
        """A slow moment between the halves of a click must not tear it."""
        slow = """import time
class Extras:
    drawing, often, last, n = {}, {}, b"", 0
    def __init__(self, *a): self.keys = {"slow": self.slow}
    def slow(self, d):
        self.n += 1
        if self.n == 1: time.sleep(.1)
        with open("seen", "ab") as f: f.write(d + b"|")
        return d"""
        with self.window(extras=slow) as (h, t):
            t.send(b"x\x1b[<0;5"); time.sleep(.03); t.send(b";0M")
            self.assertTrue(t.until(lambda: h.read("seen").endswith(b"M|"), 2), h.read("seen")); self.assertEqual(h.read("seen"), b"x|\x1b[<0;5;0M|")

    def test_mouse_before_newline(self):
        with self.window() as (h, t):
            keys = b"a\x1b[<0;\n"
            t.send(keys)
            self.assertTrue(t.until(lambda: h.read("got") == keys, .3), h.read("got"))

    def test_bar_start_setting(self):
        for settings, want in ((b"start off\nstart on\n", b"BAR"), (b"  start\toff  \n", b"PLAIN")):
            with self.subTest(settings=settings), self.window(settings) as (h, t):
                self.assertIn(want, t.got)

    def test_unreadable_start_setting(self):
        with self.window(b"\xff\n") as (h, t):
            self.assertIn(b"BAR", t.got)

@unittest.skipUnless(shutil.which("tmux"), "tmux isn't installed")
class Shell(unittest.TestCase):
    def test_keys_and_buttons(self):
        self.assertEqual(probe.check_shell(common.SHELL, common.TOOLS, common.CONF), [])

    def buttons(self, w):
        """tmux.conf draws the buttons and clicks.py knows by itself where they are: the two must agree."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            t = probe.shell(h, w=w)
            try:
                top = t.rows()[0]
                self.assertIn(" menu ", top)
                self.assertTrue(t.until(lambda: b"background" in h.read("asked"), 5))      # the wallpaper comes by itself, after the start
                for word, does in ((" menu ", "back"), (" + terminal ", "terminal"), (" +  ", "terminal"), (" widgets ", "bar"), (" bar ", "bar")):
                    at = top.rfind(word)
                    for x in {at, at + len(word.rstrip()) - 1} if at >= 0 else ():
                        was = len(h.read("asked"))
                        probe.click(t, x, 0)
                        self.assertTrue(t.until(lambda: h.read("asked")[was:].decode().split() == [does], 3), (word, x, h.read("asked")[was:], top))
            finally:
                t.close()
    def test_long_title(self):
        """A long name, such as a computer's, is cut before it covers a button."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            h.put(".config/ghostty/leet-settings", "start off\n")
            for w in (62, 63, 66):
                t = probe.shell(h, w=w)
                try:
                    pane = probe.panes(h)[0][0]; probe.tmux(h, "select-pane", "-t", pane, "-T", "a-very-long-name-of-a-computer-somewhere")
                    self.assertTrue(t.until(lambda: " a-very" in t.rows()[0], 3), t.rows()[0]); self.assertIn(clicks.WIDE, t.rows()[0], w)
                finally: t.close()

    def test_buttons_56_wide(self): self.buttons(56)
    def test_buttons_74_wide(self): self.buttons(74)
    def test_buttons_77_wide(self): self.buttons(77)
    def test_buttons_90_wide(self): self.buttons(90)
    def test_buttons_140_wide(self): self.buttons(140)

    def test_start_page(self):
        """A click on a tool's name in the list at the top of a terminal opens it."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            t = probe.shell(h)
            try:
                t.send(b"export _TOOLS_SHOWN=1; ~/.local/bin/tools\r")
                self.assertTrue(t.until(lambda: any("notes" in r for r in t.rows()[1:]))); t.read(0.5)
                rows = t.rows()
                y, x = next((y, r.index("notes")) for y, r in enumerate(rows) if y and "notes" in r)
                was = len(h.read("asked"))
                probe.click(t, x + 1, y)
                self.assertTrue(t.until(lambda: b"notes" in h.read("asked")[was:], 3), (h.read("asked"), "\n".join(rows)))
            finally:
                t.close()

    def test_split_mouse_code(self):
        """A click that arrives in two pieces is still a click."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            t = probe.shell(h)
            try:
                x, n = t.rows()[0].find(" × ") + 2, len(probe.panes(h))
                t.send(b"\x1b[<0;%d" % x); t.read(0.01); t.send(b";1M\x1b[<0;%d;1m" % x)
                self.assertTrue(t.until(lambda: len(probe.panes(h)) < n, 4))
            finally:
                t.close()

    def test_x_let_go_elsewhere(self):
        """Pressed on the x, let go beside it: nothing is closed."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            t = probe.shell(h)
            try:
                x, n = t.rows()[0].find(" × ") + 2, len(probe.panes(h))
                t.send(b"\x1b[<0;%d;1M" % x); t.read(0.1); t.send(b"\x1b[<0;20;9m"); t.read(0.5)
                self.assertEqual(len(probe.panes(h)), n)
            finally:
                t.close()

    def test_wrap_inside(self):
        """All layers at once: leet-shell, tmux and wrap.py."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF, "snapshots off\n") as h:
            h.put("say", "[]")
            t = probe.shell(h)
            try:
                t.send(b"exec %s .local/share/leet-blocks/wrap.py %s far.py got say\r" % ((probe.PY.encode(),) * 2))
                self.assertTrue(t.until(lambda: h.read("got")))
                self.assertEqual(probe.press(t, h, probe.KEYS), [])
            finally:
                t.close()

    def test_a_fault_is_found(self):
        """Other words on a button in tmux.conf than clicks.py looks for: the check must say so."""
        with probe.Home() as h:
            h.put("tmux.conf", open(common.CONF).read().replace(" widgets #[default]", " tools #[default]"))
            said = probe.check_shell(common.SHELL, common.TOOLS, h.at + "/tmux.conf")
        self.assertTrue([x for x in said if "widgets" in x], said)

    def test_broken_extras(self):
        """The buttons, Cmd A and what it does once a second all fail: the window stays, and keys arrive."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            h.broken("clicks.py", "Clicks.mouse = bad")
            h.broken("startpage.py", "Page.refit = bad")
            h.broken("shell.py", "Extras.keep_bar = Extras.colours = dropped = bad")
            t = probe.shell(h)
            try:
                t.send(b"exec %s far.py got\r" % probe.PY.encode())
                self.assertTrue(t.until(lambda: h.read("got"), 5))
                probe.click(t, 5, 5)
                self.assertEqual(probe.press(t, h, probe.KEYS), [])
                self.assertIsNone(t.p.poll())
                faults = h.read(".cache/leet-blocks/faults").decode()
                for part in ("clicks", "start page", "the bar's width", "colours", "dropped files"):
                    self.assertIn(f"\t{part}\tKeyError", faults)
            finally:
                t.close()

    def test_key_budget(self):
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            h.broken("shell.py", "import time\ntime.sleep(1.1)  # cold import\ndef dropped(d):\n    if d == b'one': time.sleep(.30); return d.upper()\n    return d\ndef keys(self, d):\n    if d == b'ONE': time.sleep(.30)\n    return b'two!' if d == b'two' else d\nclicks.Clicks.keys = keys")
            t = probe.shell(h)
            try:
                t.send(b"exec %s far.py got\r" % probe.PY.encode()); self.assertTrue(t.until(lambda: h.read("got")))
                t.send(b"one"); self.assertTrue(t.until(lambda: h.read("got") == b"@ONE", .8))
                t.send(b"two"); self.assertTrue(t.until(lambda: h.read("got") == b"@ONEtwo!", .4))
                self.assertEqual(h.read(".cache/leet-blocks/faults").count(b"\tSlow"), 1)
            finally:
                t.close()

    def test_stacked_budget(self):
        """Even with a slow extra on each side of tmux, one key waits only once."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            h.broken("shell.py", "import time\ndef dropped(d):\n    if d == b'one': time.sleep(3)\n    return d")
            h.broken("extras.py", "def typed(self, d):\n    if d == b'one': time.sleep(3)\n    return d\nExtras.typed = typed")
            t = probe.shell(h)
            try:
                t.send(b"PYTHONPATH=.local/share/leet-blocks exec %s -c 'import wrap; wrap.main()' %s far.py got\r" % ((probe.PY.encode(),) * 2))
                self.assertTrue(t.until(lambda: h.read("got"))); t.send(b"one")
                self.assertTrue(t.until(lambda: h.read("got") == b"@one", 1.25))
                self.assertEqual([l.split(b"\t")[1] for l in h.read(".cache/leet-blocks/faults").splitlines()], [b"dropped files", b"box"])
                t.send(b"two"); self.assertTrue(t.until(lambda: h.read("got") == b"@onetwo", .4))
            finally:
                t.close()

    def test_wallpaper_can_wait(self):
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            h.put(".local/bin/leet", probe.LEET + "\nif sys.argv[1:] == ['background']:\n    end = time.monotonic() + 5\n    while time.monotonic() < end and not os.path.exists(os.path.expanduser('~/release')): time.sleep(.05)\n", 0o755)
            t = probe.Terminal([probe.PY, h.at + "/.local/bin/leet-shell"], h.env, cwd=h.at)
            try:
                self.assertTrue(t.until(lambda: b"background" in h.read("asked")))
                self.assertTrue(t.until(lambda: b"_bar" in h.read("asked"), 2))
            finally:
                h.put("release", ""); t.close()

    def test_restore_before_cleanup(self):
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            h.put(".local/bin/tmux", f"#!{probe.PY}\nimport os, sys, termios\nif 'kill-session' in sys.argv:\n    open(os.path.expanduser('~/restored'), 'w').write(str(bool(termios.tcgetattr(0)[3] & termios.ICANON)))\nos.execv({shutil.which('tmux')!r}, sys.argv)\n", 0o755)
            t = probe.shell(h); t.close()
            self.assertEqual(h.read("restored"), b"True")

    def test_no_extras_at_all(self):
        """The extras can't even be loaded: keys arrive, and the window closes as it should."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            h.broken("shell.py", "raise KeyError")
            t = probe.shell(h)
            t.send(b"exec %s far.py got\r" % probe.PY.encode())
            self.assertTrue(t.until(lambda: h.read("got"), 5))
            self.assertEqual(probe.press(t, h, probe.KEYS), [])
            self.assertIn(b"\tstart\tKeyError", h.read(".cache/leet-blocks/faults"))
            t.close()
            self.assertEqual(probe.panes(h), [])

    def test_alt_keys(self):
        """Alt B as other terminals send it, as programs with exact keys get it, and as Ghostty's settings send it. Also while you are scrolled back."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            t = probe.shell(h)
            self.assertTrue(t.until(lambda: b"background" in h.read("asked"), 5))      # the wallpaper comes by itself, after the start
            def does(d, words):
                was = len(h.read("asked"))
                t.send(d)
                self.assertTrue(t.until(lambda: h.read("asked")[was:].decode().strip() == words, 3), (d, h.read("asked")[was:]))
            try:
                for d, words in ((b"\x1bb", "bar"), (b"\x1b[27;3;98~", "bar"), (b"\x1b[98;3u", "bar"), (b"\x1b[9003~", "bar"), (b"\x1b[27;4;73~", "next"), (b"\x1bO", "projects"), (b"\x1bR", "review"), (b"\x1b;", "prompts"), (b"\x1b\x1a", "undo"),
                                 (b"\x1b\x13", "toggle fast"), (b"\x1br", "reload"), (b"\x1b\x1d", "background next")):
                    does(d, words)
                t.send(b"\x1b[<64;9;9M"); t.read(0.3)
                for d, words in ((b"\x1bb", "bar"), (b"\x1bR", "review"), (b"\x1br", "reload"), (b"\x1b\x02", "toggle prompt-buttons")):
                    does(d, words)
            finally:
                t.close()

    def test_two_terminals(self):
        """A window in Ghostty beside one in another terminal, with the same tmux: a key runs leet as in its own terminal."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            h.put(".local/bin/leet", probe.LEET.replace('" ".join(sys.argv[1:])', '" ".join(sys.argv[1:] + ["in", os.environ.get("GHOSTTY_RESOURCES_DIR", "another")])'), 0o755)
            one = probe.shell(h, 60)
            h.env["GHOSTTY_RESOURCES_DIR"] = "/ghostty"
            two = probe.shell(h, 60)
            try:
                self.assertTrue(two.until(lambda: h.read("asked").count(b"background") == 2, 5))      # both wallpapers
                for t, where in ((one, "another"), (two, "/ghostty")):
                    was = len(h.read("asked"))
                    t.send(b"\x1b\x13")
                    self.assertTrue(t.until(lambda: h.read("asked")[was:].decode() == f"toggle fast in {where}\n", 3), h.read("asked")[was:])
            finally:
                one.close(); two.close()

    def test_locked_blocks(self):
        """Blocks that you locked in place are asked for once, when the window opens."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF, "start on\nplace-notes right 40 locked\n") as h:
            t = probe.shell(h)
            try:
                t.until(lambda: b"_start" in h.read("asked"), 4); t.read(2.2)
                self.assertEqual(h.read("asked").decode().split().count("_start"), 1)
            finally:
                t.close()

    def test_bar_keeps_its_width(self):
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            t = probe.shell(h)
            wide = lambda: [l.split()[0] for l in probe.tmux(h, "list-panes", "-F", "#{pane_width} #{pane_title}").splitlines() if l.endswith(" widgets")]
            try:
                for w, want in ((200, "13"), (90, "13"), (45, "13")):
                    t.size(w, 36)
                    self.assertTrue(t.until(lambda: probe.tmux(h, "display-message", "-p", "#{window_width}").strip() == str(w) and wide() == [want], 3), (w, wide()))
            finally:
                t.close()

    def test_closed_window(self):
        """The window goes away: tmux must not stay behind."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            t = probe.shell(h)
            t.close()
            self.assertEqual(probe.panes(h), [])

class Parts(unittest.TestCase):
    """The parts of the extras that need no window."""
    def test_signs_cut_in_two(self):
        d = "a ⏺ b ⚠ c é 你".encode()
        for k in range(len(d) + 1):
            s = shell.Signs()
            self.assertEqual(s.drawn(d[:k]) + s.drawn(d[k:]), "a ● b ▲ c é 你".encode(), k)
    def test_pin_redraws_after_exit(self):
        from unittest import mock
        import startpage
        with probe.Home() as h, mock.patch.object(startpage, "LIST", h.at + "/"), mock.patch.object(startpage, "HOME", h.at):
            h.put("1.live", "")
            for command in ("recent pin", "recent hide", "recover off"):
                h.put("1", f"page\n0 1 4 leet {command} abc\n")
                ask, leet = mock.Mock(return_value="%1 80x24 bash"), mock.Mock()
                leet.return_value.poll.return_value = None
                page = startpage.Page(ask, "test", leet); page.press("%1", "/dev/test", 0, 2)
                leet.assert_called_once_with("/dev/test", *command.split(), "abc")
                redraw = mock.call("send-keys", "-t", "%1", "-l", startpage.AGAIN)
                page.refit(); self.assertNotIn(redraw, ask.call_args_list)
                leet.return_value.poll.return_value = 0
                page.refit(); page.refit(); self.assertEqual(ask.call_args_list.count(redraw), 1)
    def test_words_match_tmux(self):
        conf = open(common.CONF).read()
        for word in clicks.WIDE.split("  ") + clicks.SMALL.split("  "):
            word.strip() and self.assertIn(f" {word.strip()} #[default]", conf)
    def test_no_key_is_shadowed(self):
        """tmux's own keys for scrolling back would take Alt B before we get it: tmux.conf must take each of those away."""
        with open(common.CONF) as f:
            conf = f.read()
        ours, away = set(re.findall(r"(?m)^bind -n (\S*M-\S+)", conf)), set(re.findall(r"(?m)^unbind -q -T copy-mode (\S+)", conf))
        taken = {"M-R", "M-b", "M-l", "M-m", "M-r", "M-v", "M-w", "M-x", "M-f", "M-<", "M->", "M-Up", "M-Down", "C-M-b", "C-M-f", "C-M-Up", "C-M-Down"}      # of tmux 3.4 to 3.8
        self.assertEqual(ours & taken, away)

if __name__ == "__main__":
    unittest.main()
