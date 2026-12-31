"""leet-shell and tmux.conf: the blocks on Linux and Windows. A tmux of its own, in a folder of its own."""
import shutil, subprocess, unittest
import common, probe

@unittest.skipUnless(shutil.which("tmux"), "tmux isn't installed")
class Shell(unittest.TestCase):
    def test_keys_and_buttons(self):
        self.assertEqual(probe.check_shell(common.SHELL, common.TOOLS, common.CONF), [])

    def buttons(self, w):
        """tmux.conf draws the buttons and leet-shell knows by itself where they are: the two must agree."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            t = probe.shell(h, w=w)
            try:
                top = t.rows()[0]
                self.assertIn(" menu ", top)
                for word, does in ((" menu ", "back"), (" + terminal ", "terminal"), (" +  ", "terminal"), (" widgets ", "bar"), (" bar ", "bar")):
                    at = top.rfind(word)
                    for x in {at, at + len(word.rstrip()) - 1} if at >= 0 else ():
                        was = len(h.read("asked"))
                        probe.click(t, x, 0)
                        self.assertTrue(t.until(lambda: h.read("asked")[was:].decode().split() == [does], 3), (word, x, h.read("asked")[was:], top))
            finally:
                t.close()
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
        """Other words on a button in tmux.conf than leet-shell looks for: the check must say so."""
        with probe.Home() as h:
            h.put("tmux.conf", open(common.CONF).read().replace(" widgets #[default]", " tools #[default]"))
            said = probe.check_shell(common.SHELL, common.TOOLS, h.at + "/tmux.conf")
        self.assertTrue([x for x in said if "widgets" in x], said)

    def test_broken_extras(self):
        """The buttons, Cmd A and what it does once a second all fail: the window stays, and keys arrive."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            p = h.at + "/.local/bin/leet-shell"
            with open(p) as f:
                words = f.read()
            bad = "def bad(*a): raise KeyError\non_mouse = keep_bar = refit = colours = dropped = bad\nkeep_bar.__name__ = 'keep_bar'\n"
            with open(p, "w") as f:
                f.write(words.replace('if __name__ == "__main__":', bad + 'if __name__ == "__main__":'))
            t = probe.shell(h)
            try:
                t.send(b"exec %s far.py got\r" % probe.PY.encode())
                self.assertTrue(t.until(lambda: h.read("got"), 5))
                probe.click(t, 5, 5)
                self.assertEqual(probe.press(t, h, probe.KEYS), [])
                self.assertIsNone(t.p.poll())
                self.assertIn(b"KeyError", h.read(".cache/leet-blocks/faults"))
            finally:
                t.close()

    def test_closed_window(self):
        """The window goes away: tmux must not stay behind."""
        with probe.Home(common.SHELL, common.TOOLS, common.CONF) as h:
            t = probe.shell(h)
            t.close()
            self.assertEqual(probe.panes(h), [])

class Parts(unittest.TestCase):
    """The parts of leet-shell that need no window."""
    @classmethod
    def setUpClass(cls):
        cls.s = common.load(common.SHELL, "leet_shell")
    def test_new_key_codes(self):
        for new, old in ((b"\x1b[27;3;98~", b"\x1bb"), (b"\x1b[98;3u", b"\x1bb"), (b"\x1b[114;4u", b"\x1bR"), (b"\x1b[116;7u", b"\x1b\x14"), (b"\x1b[13;2u", b"\x1b[13;2u"), (b"abc", b"abc")):
            self.assertEqual(self.s.older(new), old, new)
    def test_signs_cut_in_two(self):
        d = "a ⏺ b ⚠ c é 你".encode()
        for k in range(len(d) + 1):
            self.assertEqual(self.s.plain(d[:k]) + self.s.plain(d[k:]), "a ● b ▲ c é 你".encode(), k)
    def test_words_match_tmux(self):
        conf = open(common.CONF).read()
        for word in ("menu", "+ terminal", "widgets", "+", "bar"):
            self.assertIn(f" {word} #[default]", conf)

if __name__ == "__main__":
    unittest.main()
