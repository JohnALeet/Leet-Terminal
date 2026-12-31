"""wrap.py: every key you type in an AI goes through it, and everything the AI draws."""
import json, os, random, re, signal, time, unittest
import common, probe, wrap

OURS = re.compile(rb"\x1b\[\?1004[hl]|\x1b\]12;[^\x07]*\x07|\x1b\]112\x07|\x1b\[6n|\x1b\]2;[^\x07]*\x07")       # what wrap.py adds itself: focus, the cursor's colour, the tab's name
QUIET = "snapshots off\ntab-names off\nalerts off\n"
BOX = "─" * 60

class Whole(unittest.TestCase):
    """Half a code must never be taken for a whole one: ours would land in the middle of it."""
    def test_every_cut(self):
        for code in (b"\x1b[31m", b"\x1b[?2026h", b"\x1b]2;name\x07", b"\x1b]8;;http://a\x1b\\", b"\x1b_Gf=32;AAAA\x1b\\", b"\x1bPq#0\x1b\\", "é".encode(), "你".encode(), "🙂".encode()):
            self.assertEqual(wrap.unfinished(b"words" + code), -1, code)
            for k in range(1, len(code)):
                self.assertEqual(wrap.unfinished(b"words" + code[:k]), 5, (code, k))
    def test_words(self):
        self.assertEqual(wrap.unfinished(b"plain words"), -1)
        self.assertEqual(wrap.unfinished(b""), -1)

class Dropped(unittest.TestCase):
    def test_files(self):
        with probe.Home() as h:
            h.put("a b.txt", ""); h.put("c.txt", "")
            a, c = h.at + "/a b.txt", h.at + "/c.txt"
            self.assertEqual(wrap.dropped(a), [a])
            self.assertEqual(wrap.dropped(wrap.written([a, c])), [a, c])
            self.assertEqual(wrap.dropped("file://" + a.replace(" ", "%20")), [a])
            for words in ("", "hello", "/no/such/file", "/", c + " and words", "it's"):
                self.assertIsNone(wrap.dropped(words), words)

class Keys(unittest.TestCase):
    def test_all_arrive(self):
        self.assertEqual(probe.check_wrap(), [])

    def test_long_paste(self):
        d = b"\x1b[200~" + "".join(random.Random(1).choice("abc é你\n") for _ in range(60000)).encode() + b"\x1b[201~"
        with probe.Home(settings=QUIET) as h:
            t = probe.wrapped(h)
            try:
                t.send(d)
                t.until(lambda: len(h.read("got")) > len(d), 20)
                self.assertEqual(h.read("got")[1:], d)
            finally:
                t.close()

    def test_fast_typing(self):
        """Many small pieces, as when a key is held down."""
        d = b"".join(b"%d " % i for i in range(1500))
        with probe.Home(settings=QUIET) as h:
            t = probe.wrapped(h)
            try:
                for i in range(0, len(d), 3):
                    t.send(d[i:i + 3])
                t.until(lambda: len(h.read("got")) > len(d), 20)
                self.assertEqual(h.read("got")[1:], d)
            finally:
                t.close()

    def test_focus_stays_here(self):
        """The terminal says when you come and go. The program hears it only if it asked."""
        for asked in (False, True):
            with probe.Home(settings=QUIET) as h:
                t = probe.wrapped(h, [b"\x1b[?1004h"] if asked else [])
                try:
                    t.send(b"\x1b[O"); t.read(0.2); t.send(b"\x1b[I"); t.read(0.2); t.send(b"x")
                    t.until(lambda: h.read("got").endswith(b"x"))
                    self.assertEqual(h.read("got"), b"@\x1b[O\x1b[Ix" if asked else b"@x")
                finally:
                    t.close()

class Drawing(unittest.TestCase):
    def through(self, pieces, settings=QUIET):
        with probe.Home(settings=settings) as h:
            t = probe.wrapped(h, pieces)
            try:
                t.read(0.3)
                return t.got
            finally:
                t.close()

    def test_unchanged(self):
        r = random.Random(7)
        codes = [b"\x1b[31m", b"\x1b[0m", b"\x1b[3;9H", b"\x1b[2K", b"\r\n", "é你🙂".encode(), b"words and more ", b"\x1b]8;;http://a\x1b\\link\x1b]8;;\x1b\\", b"\x1b_Ga=T;AAAA\x1b\\", b"\x1b[38;2;1;2;3m", b"\x1b[?2026h", b"\x1b[?2026l", b"\x1b]9;4;1;50\x07"]
        d = b"".join(r.choice(codes) for _ in range(900))
        pieces, i = [], 0
        while i < len(d):                                  # cut anywhere, as a busy computer does
            n = r.randint(1, 90)
            pieces.append(d[i:i + n]); i += n
        self.assertEqual(OURS.sub(b"", self.through(pieces)), d)

    def test_ours_never_inside_a_code(self):
        """A click above the text box gives the cursor another colour. If that comes while a picture is on its way, it must wait."""
        page = f"words\r\n{BOX}\r\n❯ hi\r\n{BOX}\r\n\x1b[2A\x1b[5G".encode()
        picture = b"\x1b_G" + b"A" * 3000 + b"\x1b\\"
        with probe.Home(settings=QUIET) as h:
            h.put("say", json.dumps([page.hex()] + [picture[i:i + 11].hex() for i in range(0, len(picture), 11)]))
            t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", probe.PY, "far.py", "got", "say"], h.env, cwd=h.at)
            try:
                self.assertTrue(t.until(lambda: b"AAAA" in t.got))
                t.send(b"\x1b[<0;2;1M\x1b[<0;2;1m")
                t.until(lambda: h.read("got").endswith(b"m")); t.read(0.2)
                self.assertIn(b"\x1b]12;#7c867d\x07", t.got)     # ours came
                self.assertIn(picture, t.got)                   # and not inside the picture
            finally:
                t.close()

    def test_names_and_alerts(self):
        got = self.through([b"\x1b]2;A new topic\x07", b"\x1b]777;notify;a;b\x07", b"\x1b]9;hello\x07", b"\x1b]9;4;1;20\x07end"], "snapshots off\n")
        self.assertIn(b"A new topic", got)
        self.assertNotIn(b"notify", got); self.assertNotIn(b"9;hello", got)
        self.assertIn(b"\x1b]9;4;1;20\x07", got)           # how far it is: that stays

class Box(unittest.TestCase):
    """Your own words in Claude's text box, found on the screen."""
    def test_select_all_then_type(self):
        page = f"some words\r\n{BOX}\r\n❯ delete me\r\n{BOX}\r\n\x1b[2A\x1b[12G".encode()
        with probe.Home(settings=QUIET) as h:
            t = probe.wrapped(h, [page])
            try:
                t.read(0.3); t.send(b"\x1b[9005~"); t.read(1.0)
                self.assertIn(b"\x1b]52;c;ZGVsZXRlIG1l\x07", t.got)      # "delete me", copied
                t.send(b"n")
                t.until(lambda: h.read("got").endswith(b"n"))
                self.assertEqual(h.read("got"), b"@" + b"\x0b\x0b\x15\x15" + b"n")
            finally:
                t.close()

class Unread(unittest.TestCase):
    """If an update of Claude draws its box in a new way, leet check must be able to tell."""
    def test_told_and_forgotten(self):
        with probe.Home(settings=QUIET) as h:
            h.put("claude", "#!%s\n%s" % (probe.PY, probe.FAR), 0o755)      # not the real one: wrap.py goes by the program's name
            for page, told in ((b"a new kind of box", True), (f"{BOX}\r\n❯ words that you typed\r\n{BOX}\r\n\x1b[2A\x1b[24G".encode(), False)):
                h.put("say", '["%s"]' % page.hex())
                t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", h.at + "/claude", "got", "say"], h.env, cwd=h.at)
                try:
                    self.assertTrue(t.until(lambda: h.read("got").endswith(b"@")), t.got[-300:]); t.read(0.3)
                    t.send(b"words that you typed"); t.read(0.2); t.send(b"\r")
                    self.assertTrue(t.until(lambda: h.read("got").endswith(b"\r"))); t.read(0.2)
                    self.assertEqual(bool(h.read(".cache/leet-blocks/box-unread")), told)
                finally:
                    t.close()

class Life(unittest.TestCase):
    def test_exit_code(self):
        with probe.Home(settings=QUIET) as h:
            t = probe.wrapped(h)
            t.send(b"\x04")
            t.until(lambda: t.p.poll() is not None)
            self.assertEqual(t.p.returncode, 7)
            self.assertTrue(t.got.rstrip().endswith(b"\x07") or b"\x1b[?1004l" in t.got)
            t.close()

    def test_new_size(self):
        with probe.Home(settings=QUIET) as h:
            h.put("size.py", "import os, signal, time\nf = lambda *_: open('size', 'w').write('%d %d' % os.get_terminal_size(0))\nsignal.signal(signal.SIGWINCH, f); f()\nwhile True: time.sleep(0.1)\n")
            t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", probe.PY, h.at + "/size.py"], h.env, 100, 30, h.at)
            try:
                self.assertTrue(t.until(lambda: h.read("size") == b"100 30"))
                t.size(71, 22)
                self.assertTrue(t.until(lambda: h.read("size") == b"71 22"), h.read("size"))
            finally:
                t.close()

    def test_left_out(self):
        """NO_WRAP=1 must start the program alone: the way to rule this layer out."""
        with probe.Home(settings=QUIET) as h:
            h.env["NO_WRAP"] = "1"
            t = probe.wrapped(h, [b"alone"])
            try:
                t.read(0.3)
                self.assertEqual(t.got, b"alone")
            finally:
                t.close()

if __name__ == "__main__":
    unittest.main()
