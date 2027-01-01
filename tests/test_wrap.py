"""wrap.py: every key you type in an AI goes through it, and everything the AI draws."""
import json, os, random, re, shutil, subprocess, threading, time, types, unittest, unittest.mock
from contextlib import closing
import common, extras, probe, relay, watch

OURS = re.compile(rb"\x1b\[\?1004[hl]|\x1b\]12;[^\x07]*\x07|\x1b\]112\x07|\x1b\[6n|\x1b\]2;[^\x07]*\x07")       # what wrap.py adds itself: focus, the cursor's colour, the tab's name
QUIET = "snapshots off\ntab-names off\nalerts off\n"
BOX = "─" * 60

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
            at = time.time(); os.write(t.fd, b"\x1b"); t.until(lambda: b"STOPPED" in t.got, 3); t.close()
        self.assertIn(b"STOPPED", t.got); self.assertLess(time.time() - at, 0.5)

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

class Undo(unittest.TestCase):
    def test_copy_comes_first(self):
        """An AI that changes a file the moment you press Return: undo still has it as it was."""
        import snap
        with probe.Home(settings="tab-names off\nalerts off\n") as h:
            top = os.path.realpath(h.at) + "/shop"; subprocess.run(["git", "init", "-q", top], check=True); h.put("shop/a.txt", "before")
            page = f"{BOX}\r\n❯ change it now please\r\n{BOX}\r\n\x1b[2A\x1b[23G"
            h.put("claude", f"#!{probe.PY}\nimport os, tty\ntty.setraw(0); os.write(1, {page!r}.encode())\nwhile b'\\r' not in os.read(0, 99): pass\nopen('a.txt', 'w').write('after'); os.write(1, b'CHANGED')\nos.read(0, 9)\n")
            os.chmod(h.at + "/claude", 0o755)
            t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", h.at + "/claude"], h.env, cwd=top)
            try:
                self.assertTrue(t.until(lambda: b"please" in t.got)); t.read(0.3)
                t.send(b"\r"); self.assertTrue(t.until(lambda: b"CHANGED" in t.got))
            finally:
                t.close()
            with unittest.mock.patch.object(snap, "STORE", h.at + "/.local/state/leet-terminal/snaps/"):
                s = snap.Snap(top); at = next(x for x in s.list() if x[3] == "prompt")
                self.assertEqual((at[2], s.text(at[0], "a.txt")), ("change it now please", b"before"))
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
        for select, want in ((drag, drag + b"\x1b[D" * 5 + b"\x7f" * 3), (b"\x1b[9005~", b"\x0b\x0b\x15\x15")):
            with probe.Home(settings=QUIET) as h:
                t = probe.wrapped(h, [page])
                try:
                    t.send(select + paste)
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
    def test_cannot_load(self):
        notes, got = self.broken("this is not Python", settings="snapshots off\n")
        self.assertIn("box", notes); self.assertIn(b"\x1b]2;", got); self.assertIn(b"python3", got)
        notes, got = self.broken("import no_such_file", file="watch.py", page=("words\r\n" + BOX + "\r\n❯ hi\r\n" + BOX + "\r\n\x1b[2A").encode(), keys=(b"\x1b[9005~",), lost=b"\x1b[9005~")
        self.assertIn("watch", notes); self.assertIn(b"\x1b]52;c;", got)
    def test_the_core_itself_is_damaged(self):
        self.broken("this is not Python", file="relay.py")
    def test_hangs(self):
        notes, _ = self.broken("def bad(*a):\n    while True:\n        try: time.sleep(9)\n        except Exception: pass\nExtras.typed = bad", wait=8)
        self.assertIn("Slow", notes)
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
