"""wrap.py: every key you type in an AI goes through it, and everything the AI draws."""
import json, os, random, re, select, shutil, subprocess, threading, time, types, unittest, unittest.mock
from contextlib import closing
import common, extras, probe, relay, watch

OURS = re.compile(rb"\x1b\[\?1004[hl]|\x1b\]12;[^\x07]*\x07|\x1b\]112\x07|\x1b\[6n|\x1b\]2;[^\x07]*\x07")       # what wrap.py adds itself: focus, the cursor's colour, the tab's name
QUIET = "snapshots off\ntab-names off\nalerts off\n"
BOX = "─" * 60

def faulty(h):
    return probe.Terminal([probe.PY, "-c", "import wrap; wrap.main()", probe.PY, "far.py", "got"],
                          {**h.env, "PYTHONPATH": h.at + "/.local/share/leet-blocks"}, cwd=h.at)

class Whole(unittest.TestCase):
    """Half a code must never be taken for a whole one: ours would land in the middle of it."""
    def test_every_cut(self):
        for code in (b"\x1b[31m", b"\x1b[?2026h", b"\x1b]2;name\x07", b"\x1b]8;;http://a\x1b\\", b"\x1b_Gf=32;AAAA\x1b\\", b"\x1bPq#0\x1b\\", "é".encode(), "你".encode(), "🙂".encode()):
            self.assertEqual(relay.unfinished(b"words" + code), -1, code)
            for k in range(1, len(code)):
                self.assertEqual(relay.unfinished(b"words" + code[:k]), 5, (code, k))
    def test_words(self):
        self.assertEqual(relay.unfinished(b"plain words"), -1)
        self.assertEqual(relay.unfinished(b""), -1)

class Dropped(unittest.TestCase):
    def test_files(self):
        with probe.Home() as h:
            h.put("a b.txt", ""); h.put("c.txt", "")
            a, c = h.at + "/a b.txt", h.at + "/c.txt"
            self.assertEqual(extras.dropped(a), [a])
            self.assertEqual(extras.dropped(extras.written([a, c])), [a, c])
            self.assertEqual(extras.dropped("file://" + a.replace(" ", "%20")), [a])
            for words in ("", "hello", "/no/such/file", "/", c + " and words", "it's"):
                self.assertIsNone(extras.dropped(words), words)

    def test_to_arguments(self):
        args = ["", "two words", "*", "--ssh", "a'b", "é"]
        with probe.Home(settings=QUIET) as h:
            wrap = [probe.PY, probe.BLOCKS + "/wrap.py"]
            code = "import json, sys; json.dump(sys.argv[1:], open('args', 'w'))"
            with closing(probe.Terminal(wrap + ["--to", "other", probe.PY, "-c", code, *args], h.env, cwd=h.at)) as t:
                self.assertTrue(t.until(lambda: h.read("args")))
                self.assertEqual(json.loads(h.read("args")), args)
            usage = subprocess.run(wrap, env=h.env, capture_output=True)
            self.assertIn(b"--to NAME COMMAND", usage.stderr)

    def test_remote_paste(self):
        with probe.Home(settings=QUIET) as h:
            name = "a\x1b[I b"; h.put(name, "attached")
            h.put(".local/bin/ssh", f"#!{probe.PY}\nimport sys\nsys.stdin.buffer.read(); print('/there')\n", 0o755)
            h.env["PATH"] = h.at + "/.local/bin:" + h.env["PATH"]
            t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", "--ssh", "pretend", probe.PY, "far.py", "got"], h.env, cwd=h.at)
            try:
                self.assertTrue(t.until(lambda: h.read("got") == b"@"))
                t.send(b"\x1b[200~" + os.fsencode(h.at + "/" + name) + b"\x1b[201~")
                self.assertTrue(t.until(lambda: h.read("got").endswith(b"\x1b[201~")))
                self.assertRegex(h.read("got"), rb"^@\x1b\[200~/there/attached/[^/]+/" + re.escape(extras.written([name]).encode()) + rb"\x1b\[201~$")
            finally:
                t.close()

class Keys(unittest.TestCase):
    def test_esc_at_once(self):
        """Esc stops an AI: it may look like the start of a paste, but must not wait for the rest of one."""
        code = "import os,tty; tty.setraw(0); os.write(1, b'READY'); os.read(0, 9); os.write(1, b'STOPPED')"
        with probe.Home() as h:
            t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", probe.PY, "-c", code], h.env, cwd=h.at)
            t.until(lambda: b"READY" in t.got, 10); t.read(0.5)
            at = time.monotonic(); os.write(t.fd, b"\x1b"); stopped = t.until(lambda: b"STOPPED" in t.got, 3)
            took = time.monotonic() - at
            t.close()
        self.assertTrue(stopped); self.assertLess(took, 0.5)

    def test_pending_esc_keeps_budget(self):
        with probe.Home(settings=QUIET) as h:
            h.broken("extras.py", "def typed(self, d):\n    if d == b'a': self.core.guard.deadline = 0\n    return b'fresh' if d == b'\\x1b' else d\nExtras.typed = typed")
            with closing(faulty(h)) as t:
                self.assertTrue(t.until(lambda: h.read("got") and b"\x1b[?1004h" in t.got))
                t.send(b"a\x1b"); self.assertTrue(t.until(lambda: len(h.read("got")) > 2))
                self.assertEqual(h.read("got"), b"@a\x1b")

    def test_all_arrive(self):
        self.assertEqual(probe.check_wrap(), [])

    def test_paste_while_it_draws(self):
        """A program that draws while you paste: each could wait for the other for ever."""
        for size, out in ((20000, 8000), (200000, 1000)):
            paste = b"\x1b[200~" + b"a" * size + b"\x1b[O\x1b[201~"
            with probe.Home(settings=QUIET) as h:
                h.put("p.py", f"import os, time, tty\ntty.setraw(0); os.write(1, b'ready'); d = bytearray()\nwhile not d.endswith(b'\\x1b[201~'):\n    d.extend(os.read(0, 1024)); os.write(1, b'x' * {out}); time.sleep(0.001)\nopen('got', 'wb').write(d); os.write(1, b'ALL')\nos.read(0, 1)")
                t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", probe.PY, h.at + "/p.py"], h.env, cwd=h.at)
                try:
                    self.assertTrue(t.until(lambda: b"ready" in t.got))
                    threading.Thread(target=t.send, args=(paste,), daemon=True).start()
                    self.assertTrue(t.until(lambda: b"ALL" in t.got, 20), size)
                    self.assertEqual(h.read("got"), paste)
                finally:
                    t.close()
    def test_paste_and_keys(self):
        page = f"{BOX}\r\n❯ hello\r\n{BOX}\r\n\x1b[2A\x1b[8G".encode()
        paste = b"\x1b[200~\xff\x1b[I\x1b[<0;1;2M\x1b[<0;1;2m\x1b[9005~\r\x1b[201~"
        with probe.Home(settings=QUIET) as h:
            h.put(".cache/leet-blocks/project-looks", "on")
            with closing(probe.wrapped(h, [page])) as t:
                t.send(paste)
                book = f".local/state/leet-terminal/open/{t.p.pid}.json"
                self.assertTrue(t.until(lambda: json.loads(h.read(book) or b"{}").get("draft") == "hello", 4))
                t.send(b"x\x1b[O" + paste + paste + b"\r")
                self.assertTrue(t.until(lambda: h.read("got").endswith(b"\r")))
                self.assertEqual(h.read("got"), b"@" + paste + b"x" + paste * 2 + b"\r")
                self.assertEqual(h.read("asked"), b"")          # neither a focus change nor an attach click
                self.assertEqual(t.got.count(b"aid=leet"), 1)   # Watch saw just the Return after the paste

    def test_paste_idle_while_drawing(self):
        with probe.Home(settings=QUIET) as h:
            h.put("far.py", probe.FAR + "    os.write(1, b'drawn')\n")
            with closing(probe.wrapped(h)) as t:
                t.send(b"x\x1b[200~one")
                self.assertTrue(t.until(lambda: b"drawn" in t.got, 0.8))
                t.read(0.6); t.send(b"\x1b[O"); t.read(0.6)
                self.assertEqual(h.read("got"), b"@x")          # over a second in total, but not idle yet
                self.assertTrue(t.until(lambda: h.read("got") == b"@x\x1b[200~one\x1b[O", 1))
                t.send(b"\x1b[Oy"); self.assertTrue(t.until(lambda: h.read("got") == b"@x\x1b[200~one\x1b[Oy"))

    def test_paste_delimiter_cuts(self):
        start, end, got = b"\x1b[200~", b"\x1b[201~", b"@"
        slow = "import sys; sys.path.insert(0, sys.argv[1]); sys.argv[1:2] = []; import relay, wrap; relay.CUT = 5; wrap.main()"      # so that a busy computer can't be too late
        with probe.Home(settings=QUIET) as h:
            h.put("say", "[]")
            with closing(probe.Terminal([probe.PY, "-c", slow, probe.BLOCKS, probe.PY, h.at + "/far.py", h.at + "/got", h.at + "/say"], h.env, cwd=h.at)) as t:
                self.assertTrue(t.until(lambda: h.read("got")))
                for k in range(1, len(start)):
                    t.send(b"a" + start[:k])
                    self.assertTrue(t.until(lambda: h.read("got") == got + b"a"), k)
                    t.send(start[k:] + b"\x1b[O" + end[:k]); t.read(0.08)
                    self.assertEqual(h.read("got"), got + b"a", k)
                    t.send(end[k:] + b"b"); got += b"a" + start + b"\x1b[O" + end + b"b"
                    self.assertTrue(t.until(lambda: h.read("got") == got), k)

    def test_letter_and_return_together(self):
        for d, want in ((b"\r", ["hell"]), (b"o\r", ["hello"]), (b"\\\r", []), (b"\x1b[200~a\r", []), (b"o", [])):
            sent, guard = [], types.SimpleNamespace(off=lambda p: False)
            w = watch.Watch.__new__(watch.Watch)
            w.core = types.SimpleNamespace(guard=guard, ask=lambda *a, **kw: "hell")
            w.hook, w.claude, w.focused, w.look, w.state, w.sent, w.readable, w.count = False, False, True, lambda: None, "", sent.append, lambda w: None, 0
            w.heard(d); self.assertEqual(sent, want, d)
    def test_name_with_codes(self):
        w = watch.Watch.__new__(watch.Watch); w.set, w.mine, w.name, w.topic, w.app, w.state, w.seen = {}, "", "a\x07\x1b[31mb", "", "Claude", "", False
        self.assertEqual(w.title(), b"\x1b]2;a [31mb \xc2\xb7 Claude\x07")
    def test_name_given(self):
        """A program that only leads to another computer is called after what opens there, not "python"."""
        with probe.Home() as h:
            t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", probe.PY, "-c", "print('READY')"], {**h.env, "LEET_NAME": "Projects"}, cwd=h.at)
            t.until(lambda: b"READY" in t.got, 10); t.close()
        self.assertIn(b"\x1b]2;Projects\x07", t.got)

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

class Prompt(unittest.TestCase):
    def test_which_return_sends(self):
        for d, at in ((b"\r", 1), (b"hello\rX", 6), (b"\x7f\r", 2), (b"\x1b[13uX", 5), (b"a\rb\rc\r", 0), (b"a\\\rb\rc", 0), (b"\x1b\r", 0), (b"a\\\r", 0), (b"words", 0), (relay.PASTE + b"a\r", 0)):
            self.assertEqual(relay.prompt_end(d), at, d)

class Undo(unittest.TestCase):
    def test_copy_before_next_key(self):
        for keys in (b"\rX", b"\x7f\rX", b"\x1b[13uX"):
            with self.subTest(keys=keys): self.test_copy_comes_first(keys)
    def test_copy_comes_first(self, keys=b"\r"):
        """An AI that changes a file the moment you press Return: undo still has it as it was."""
        import snap
        with probe.Home(settings="tab-names off\nalerts off\n") as h:
            top = os.path.realpath(h.at) + "/shop"; subprocess.run(["git", "init", "-q", top], check=True); h.put("shop/a.txt", "before")
            page = f"{BOX}\r\n❯ change it now please\r\n{BOX}\r\n\x1b[2A\x1b[23G"
            h.put("claude", f"#!{probe.PY}\nimport os, re, tty\ntty.setraw(0); os.write(1, {page!r}.encode())\nwhile not re.search(b'\\r|13u', os.read(0, 99)): pass\nopen('a.txt', 'w').write('after'); os.write(1, b'CHANGED')\nos.read(0, 9)\n")
            os.chmod(h.at + "/claude", 0o755)
            t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", h.at + "/claude"], h.env, cwd=top)
            try:
                self.assertTrue(t.until(lambda: b"please" in t.got)); t.read(0.3)
                t.send(keys); self.assertTrue(t.until(lambda: b"CHANGED" in t.got))
            finally:
                t.close()
            with unittest.mock.patch.object(snap, "STORE", h.at + "/.local/state/leet-terminal/snaps/"):
                s = snap.Snap(top); at = next(x for x in s.list() if x[3] == "prompt")
                self.assertEqual((at[2], s.text(at[0], "a.txt")), ("change it now please", b"before"))
    def test_return_after_spent_budget(self):
        for slow, key in (("typed", b"\r"), ("typed", b"\r\x1b[O"), ("typed_words", b"\x1b[13u")):
            with self.subTest(slow=slow, key=key), probe.Home(settings="snapshots on\n") as h:
                h.broken("extras.py", "def spend(self, *a): self.core.guard.deadline = 0; return a[0] if a else 'prompt'\nExtras." + slow + " = spend")
                if slow == "typed_words":
                    h.broken("watch.py", "old = Watch.sync\ndef sync(self): old(self); self.core.guard.deadline = 0\nWatch.sync = sync")
                h.broken("moments.py", "def remember(*a):\n    if a[-1] == 'prompt': open('copied', 'w').close()")
                with closing(faulty(h)) as t:
                    self.assertTrue(t.until(lambda: h.read("got") and b"\x1b[?1004h" in t.got))
                    t.send(relay.PASTE + b"text" + relay.END + key)
                    self.assertTrue(t.until(lambda: h.read("got").endswith(relay.FOCUS.sub(b"", key))))
                    self.assertTrue(os.path.exists(h.at + "/copied") or b"Undo is not working" in t.got, t.got)

    def test_return_budget(self):
        """Only the copy gets extra time. Return and the following keys still reach the AI in order."""
        with probe.Home(settings="snapshots on\n") as h:
            h.broken("watch.py", "def remember(*a):\n    if a[-1] == 'prompt': time.sleep(1.95); open('copied', 'w').close()\nmoments.remember = remember")
            h.broken("extras.py", "def words(self): time.sleep(.55); return 'prompt'\nExtras.typed_words = words\nExtras.typed = lambda self, d: (d == b'\\r' and time.sleep(.8), d)[1]")
            h.put("far.py", probe.FAR.replace("f.write(d)", "f.write(d if os.path.exists('copied') else b'EARLY')"))
            with closing(faulty(h)) as t:
                self.assertTrue(t.until(lambda: b"\x1b[?1004h" in t.got and h.read("got"))); t.send(b"\r")
                self.assertTrue(t.until(lambda: h.read("got") == b"@\r", 3.1), h.read("got"))
                self.assertIn(b"\tbox\tSlow", h.read(".cache/leet-blocks/faults"))
                t.send(b"z"); self.assertTrue(t.until(lambda: h.read("got") == b"@\rz", .4))
    def test_never_long(self):
        """Something keeps the copy busy: your prompt goes on after two seconds."""
        import moments
        p = subprocess.Popen(["sleep", "9"]); self.addCleanup(p.wait); self.addCleanup(p.kill); t = time.time()
        with unittest.mock.patch.object(moments, "quietly", lambda *a: p):
            self.assertIs(moments.remember({}, "/", "x"), p)
        self.assertLess(time.time() - t, 2.8)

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

    def test_paste_over_selection(self):
        page = f"{BOX}\r\n❯ delete me\r\n{BOX}\r\n\x1b[2A\x1b[12G".encode()
        paste = b"\x1b[200~new\x1b[<0;1;2M\x1b[9005~\x1b[201~"
        drag = b"\x1b[<0;4;2M\x1b[<0;6;2m"
        for selected, want in ((drag, drag + b"\x1b[D" * 5 + b"\x7f" * 3), (b"\x1b[9005~", b"\x0b\x0b\x15\x15")):
            with probe.Home(settings=QUIET) as h:
                t = probe.wrapped(h, [page])
                try:
                    t.send(selected + paste)
                    self.assertTrue(t.until(lambda: h.read("got").endswith(b"\x1b[201~")))
                    self.assertEqual(h.read("got"), b"@" + want + paste)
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

class Broken(unittest.TestCase):
    """The extras may fail, hang or be missing. Keys and drawing go on."""
    KEYS = (b"a", b"\x1b[A", b"words", b"\x1b[<0;3;3M", b"\x1b[<0;3;3m", b"\r", b"more", "é你".encode(), b"\x03")
    def broken(self, damage, keys=KEYS, file="extras.py", settings=QUIET, lost=b"", wait=3, page=b"the page"):
        """wrap.py with this added to one of its files. Returns the notes about it and what was drawn."""
        with probe.Home(settings=settings) as h:
            shutil.copytree(probe.BLOCKS, h.at + "/blocks")
            with open(h.at + "/blocks/" + file, "a") as f:
                f.write("\n" + damage + "\n")
            h.put("say", json.dumps([page.hex()]))
            t = probe.Terminal([probe.PY, h.at + "/blocks/wrap.py", probe.PY, h.at + "/far.py", h.at + "/got", h.at + "/say"], h.env, cwd=h.at)
            try:
                self.assertTrue(t.until(lambda: h.read("got") and page in t.got), t.got[-300:])
                for k in keys:
                    t.send(k); t.read(0.08)
                want = b"@" + b"".join(keys).replace(lost, b"") if lost else b"@" + b"".join(keys)
                t.until(lambda: len(h.read("got")) >= len(want), wait)
                "Extras.quiet" in damage and t.read(1.5)       # that one is only asked when nothing happens
                self.assertEqual(h.read("got"), want)
                self.assertNotIn(b"Traceback", t.got)
                t.send(b"\x04")
                self.assertTrue(t.until(lambda: t.p.poll() is not None)); self.assertEqual(t.p.returncode, 7)
                return h.read(".cache/leet-blocks/faults").decode(), t.got
            finally:
                t.close()

    def one(self, name):
        box = name in ("rest", "quiet", "drawn", "typed")
        notes, got = self.broken(f"def bad(*a): raise KeyError('secret')\n{'Extras' if box else 'Watch'}.{name} = bad", file="extras.py" if box else "watch.py")
        self.assertIn("KeyError", notes); self.assertNotIn("secret", notes)
        self.assertEqual(len(notes.splitlines()), 1, notes)              # off after the first time
        if name not in ("leave", "ended"):                               # those come when it is over
            self.assertEqual(got.count("are off: leet check".encode()), 1)
    def test_key_budget(self):
        """Cmd A asks for the cursor. Time spent in watch counts, and keys read during the query come next."""
        with probe.Home(settings=QUIET) as h:
            h.broken("watch.py", "time.sleep(1.1)  # cold import\nheard = Watch.heard\ndef slow(self, d):\n    if d.startswith(b'one'): time.sleep(0.7)\n    heard(self, d)\nWatch.heard = slow")
            with closing(faulty(h)) as t:
                self.assertTrue(t.until(lambda: b"\x1b[?1004h" in t.got and h.read("got")))
                t.send(b"one\x1b[9005~two")
                # Don't answer the cursor query as probe.read would.
                at = time.monotonic()
                query = b""
                while b"\x1b[6n" not in query:
                    self.assertTrue(select.select([t.fd], [], [], 1.2)[0], query)
                    query += os.read(t.fd, 4096)
                t.send(b"three")
                while h.read("got") != b"@onetwothree" and time.monotonic() - at < 2:
                    time.sleep(0.01)
                self.assertLess(time.monotonic() - at, 1.22)
                self.assertEqual(h.read("got"), b"@onetwothree")
                t.send(b"\x1b[9005~four")
                self.assertTrue(t.until(lambda: h.read("got") == b"@onetwothreefour", 0.4))
                self.assertEqual(h.read(".cache/leet-blocks/faults").count(b"\tbox\tSlow"), 1)
                self.assertNotIn(b"undo is off", t.got.lower())

    def test_typing_during_drawing(self):
        """A key arriving while an extra reads the screen does not have another second to spend."""
        with probe.Home(settings=QUIET) as h:
            h.put("far.py", probe.FAR.replace('while True:', 'os.write(1, b"drawing")\nwhile True:'))
            h.broken("extras.py", "def drawn(self, d):\n    if b'drawing' in d: open('looking', 'w').close(); time.sleep(.7)\nExtras.drawn = drawn\nExtras.typed = lambda self, d: (time.sleep(.8), d)[1]")
            with closing(faulty(h)) as t:
                self.assertTrue(t.until(lambda: os.path.exists(h.at + "/looking"))); t.send(b"x")
                self.assertTrue(t.until(lambda: h.read("got") == b"@x", 1.22))
                self.assertIn(b"\tbox\tSlow", h.read(".cache/leet-blocks/faults"))

    def test_nested_budget(self):
        with probe.Home(settings=QUIET) as h:
            h.broken("watch.py", "def heard(self, d):\n    if d == b'x':\n        time.sleep(.6)\n        self.core.ask('box', 'typed_words')\n        time.sleep(.7)\nWatch.heard = heard")
            h.broken("extras.py", "import time\nExtras.typed_words = lambda *_: time.sleep(.7)")
            with closing(faulty(h)) as t:
                self.assertTrue(t.until(lambda: b"\x1b[?1004h" in t.got and h.read("got"))); t.send(b"x")
                self.assertTrue(t.until(lambda: h.read("got") == b"@x", 1.22))
                self.assertEqual([l.split(b"\t")[1] for l in h.read(".cache/leet-blocks/faults").splitlines()], [b"box"])

    def test_slow_load(self):
        with probe.Home(settings=QUIET) as h:
            h.broken("extras.py", "if not os.path.exists('tried'):\n    open('tried', 'w').close(); time.sleep(5)\nExtras.typed = lambda self, d: d.upper()")
            with closing(faulty(h)) as t:
                self.assertTrue(t.until(lambda: b"\x1b[?1004h" in t.got and h.read("got"))); t.send(b"a")
                self.assertTrue(t.until(lambda: h.read("got") == b"@A", .5), h.read("got"))
                self.assertEqual(h.read(".cache/leet-blocks/faults").count(b"\tbox\tSlow"), 1)
    def test_cannot_load(self):
        notes, got = self.broken("this is not Python", settings="snapshots off\n")
        self.assertIn("box", notes); self.assertIn(b"undo", got.lower()); self.assertIn(b"\x1b]2;", got); self.assertIn(b"python3", got)
        notes, got = self.broken("import no_such_file", file="watch.py", page=("words\r\n" + BOX + "\r\n❯ hi\r\n" + BOX + "\r\n\x1b[2A").encode(), keys=(b"\x1b[9005~",), lost=b"\x1b[9005~")
        self.assertIn("watch", notes); self.assertIn(b"\x1b]52;c;", got)
    def test_prompt_box_fault(self):
        notes, got = self.broken("def broken(self): raise ValueError\nExtras.follow = broken", keys=(b"\r", b"next"))
        self.assertIn("\tbox\tValueError", notes); self.assertIn(b"undo is off", got.lower())
    def test_the_core_itself_is_damaged(self):
        self.broken("this is not Python", file="relay.py")
    def test_hangs(self):
        with probe.Home(settings=QUIET) as h:
            h.broken("extras.py", "def hang(*_): time.sleep(9)\nExtras.typed = hang")
            with closing(faulty(h)) as t:
                self.assertTrue(t.until(lambda: b"\x1b[?1004h" in t.got and h.read("got")))
                want = b"@"
                for n, d in enumerate((b"one", "é".encode(), b"\x1b[A")):
                    t.send(d); want += d
                    self.assertTrue(t.until(lambda: h.read("got") == want, 1.3 if n < 2 else .4))
                    self.assertEqual(h.read(".cache/leet-blocks/faults").count(b"\tbox\tSlow"), min(n + 1, 2))
                self.assertIn(b"undo is off", t.got.lower())

    def test_slow_window(self):
        with unittest.mock.patch.object(relay, "note"), unittest.mock.patch.object(relay.time, "monotonic", side_effect=[10, 611, 1210]):
            guard = relay.Guard()
            for off in (False, False, True):
                guard.fault("watch", relay.Slow())
                self.assertEqual(guard.off("watch"), off)
    def test_halfway(self):
        """It fails after it passed on some of the keys: none may come twice, none may be lost."""
        notes, _ = self.broken("def bad(*a): raise ValueError\nExtras.select_all = bad", keys=(b"before\x1b[9005~after", b"x"), lost=b"\x1b[9005~")
        self.assertIn("ValueError", notes)
    def test_in_the_background(self):
        notes, _ = self.broken("def bad(*a): raise OSError\ndef typed(self, d):\n    threading.Thread(target=bad).start()\n    return d\nExtras.typed = typed")
        self.assertIn("background", notes)

for _n in ("rest", "quiet", "drawn", "tick", "filter", "heard", "typed", "leave", "ended"):
    setattr(Broken, "test_" + _n, lambda self, n=_n: self.one(n))

class Mark(unittest.TestCase):
    """The name on the tab tells you that something is off."""
    def chat(self, extra="", settings="tab-names off\nalerts off\nreview-auto off\n", store=True):
        """An AI that names its tab each time you press a key, in a project."""
        h = probe.Home(settings=settings); h.__enter__(); self.addCleanup(h.__exit__)
        shutil.copytree(probe.BLOCKS, h.at + "/blocks")
        with open(h.at + "/blocks/watch.py", "a") as f:
            f.write("\n" + extra + "\n")
        h.put("ai.py", "import os, tty\ntty.setraw(0)\nos.write(1, b'ready')\nwhile os.read(0, 9): os.write(1, b'\\x1b]0;its name\\x07')\n")
        subprocess.run(["git", "init", "-q", h.at + "/shop"], check=True); h.put("shop/a.txt", "one\n")
        os.makedirs(h.at + "/.local/state/leet-terminal", exist_ok=True)
        store or h.put(".local/state/leet-terminal/snaps", "a file where the folder should be")
        t = probe.Terminal([probe.PY, h.at + "/blocks/wrap.py", probe.PY, h.at + "/ai.py"], h.env, cwd=h.at + "/shop"); self.addCleanup(t.close)
        self.assertTrue(t.until(lambda: b"ready" in t.got, 30))
        return h, t
    def name(self, t):
        t.got = b""; t.send(b"a"); self.assertTrue(t.until(lambda: b"its name\x07" in t.got, 30))
        return re.search(rb"\x1b\][02];([^\x07]*its name)\x07", t.got)[1].decode()
    def test_all_well(self):
        h, t = self.chat()
        self.assertEqual(self.name(t), "its name"); self.assertEqual(h.read(".cache/leet-blocks/faults"), b"")
    def test_extra_off(self):
        h, t = self.chat("def bad(*a): raise KeyError\nWatch.tick = bad")
        self.assertTrue(t.until(lambda: "⚠ Undo and alerts are off".encode() in t.got, 30)); self.assertEqual(self.name(t), "⚠ its name")
    def test_undo_fails_and_works_again(self):
        h, t = self.chat("old = Watch.heard\nWatch.heard = lambda self, d: (d == b'z' and self.snap('again'), old(self, d))[1]", store=False)
        self.assertTrue(t.until(lambda: "⚠ Undo is not working".encode() in t.got, 30), t.got); self.assertEqual(self.name(t), "⚠ its name")
        self.assertIn(b"\tundo\t", h.read(".cache/leet-blocks/faults"))
        os.unlink(h.at + "/.local/state/leet-terminal/snaps"); t.send(b"z")
        self.assertTrue(t.until(lambda: self.name(t) == "its name", 30))

class Simple(unittest.TestCase):
    def test_nothing_between(self):
        with probe.Home(settings=QUIET + "simple on\n") as h:
            h.put("who.py", "import os\nprint('parent', os.getppid(), flush=True)\nos.read(0, 1)\n")
            t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", probe.PY, h.at + "/who.py"], h.env, cwd=h.at)
            try:
                self.assertTrue(t.until(lambda: b"parent" in t.got))
                self.assertEqual(t.got.split(), [b"parent", b"%d" % os.getpid()])      # nothing added, and no program of ours in between
            finally:
                t.close()

class Life(unittest.TestCase):
    def test_closed_during_load(self):
        import termios
        with probe.Home(settings=QUIET) as h:
            h.broken("extras.py", "open('loading', 'w').close(); time.sleep(30)")
            with closing(faulty(h)) as t:
                old = termios.tcgetattr(t.fd)
                self.assertTrue(t.until(lambda: os.path.exists(h.at + "/loading")))
                t.p.terminate(); self.assertTrue(t.until(lambda: t.p.poll() is not None))
                self.assertEqual(termios.tcgetattr(t.fd), old)

    def test_restore_before_signal_cleanup(self):
        with probe.Home(settings=QUIET) as h:
            h.broken("watch.py", "import termios\ndef ended(*a): open('canonical', 'w').write(str(bool(termios.tcgetattr(0)[3] & termios.ICANON)))\nWatch.ended = ended")
            with closing(faulty(h)) as t:
                self.assertTrue(t.until(lambda: h.read("got") and b"\x1b[?1004h" in t.got))
                t.p.terminate(); self.assertTrue(t.until(lambda: t.p.poll() is not None))
                self.assertEqual(h.read("canonical"), b"True")

    def test_restore_before_cleanup(self):
        with probe.Home(settings=QUIET) as h:
            h.broken("extras.py", "def region(self, above): open('canonical', 'w').write(str(bool(termios.tcgetattr(0)[3] & termios.ICANON)))\nExtras.region = region")
            with closing(faulty(h)) as t:
                self.assertTrue(t.until(lambda: h.read("got") and b"\x1b[?1004h" in t.got))
                t.send(b"\x04"); self.assertTrue(t.until(lambda: t.p.poll() is not None))
                self.assertEqual(h.read("canonical"), b"True")

    def test_relay_typeahead(self):
        with probe.Home(settings=QUIET) as h:
            # Pause immediately before entering raw mode, both at startup and at fg.
            h.broken("relay.py", "raw = tty.setraw\ndef pause(*a):\n    os.write(1, b'RAW'); select.select([0], [], []); raw(*a)\ntty.setraw = pause\nkill = os.kill\nos.kill = lambda pid, sig: None if sig == signal.SIGSTOP else kill(pid, sig)")
            with closing(faulty(h)) as t:
                for n in (1, 2):
                    self.assertTrue(t.until(lambda: t.got.count(b'RAW') == n and h.read('got')))
                    t.send(b"early\n"); self.assertTrue(t.until(lambda: h.read("got") == b"@" + b"early\n" * n, .5))
                    if n == 1: t.send(b"\x1a")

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
