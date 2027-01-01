"""leet and its parts, the themes, and the lists of effects and wallpapers."""
import ast, glob, json, os, subprocess, unittest
from unittest import mock
import common, effects, probe, textbox, themes

class Pixel(unittest.TestCase):
    def test_short_list(self):
        self.assertLessEqual(len(effects.PIXEL), 60)
        self.assertEqual(len(set(effects.PIXEL)), len(effects.PIXEL))
        self.assertEqual(set(effects.PIXEL) - set(effects.ALL), set())
    def test_only_pixel_is_short(self):
        for theme in themes.MODES:
            self.assertEqual(themes.offered({"theme": theme}), effects.PIXEL if theme == "pixel" else list(effects.ALL), theme)
    def test_steel_keeps_its_own(self):
        self.assertEqual({b[1] for b in themes.BOXES.values()} - {None} - set(effects.ALL), set())
    def test_chosen(self):
        gone = next(n for n in effects.ALL if n not in effects.PIXEL)
        for want in ("auto", "surprise", "horror", gone):
            got = themes.chosen({"theme": "pixel", "textbox-effect": want})
            self.assertTrue(got); self.assertEqual(set(got) - set(effects.PIXEL), set(), want)
        self.assertEqual(themes.chosen({"theme": "leet", "textbox-effect": gone}), [gone])
    def test_every_kind_of_wallpaper_has_one(self):
        for kind, names in effects.SUIT.items():
            self.assertTrue(set(names) & set(effects.PIXEL), kind)

class Away(unittest.TestCase):
    def test_list_while_the_other_sleeps(self):
        """A phone shows the last list it got, says how old it is, and keeps it if the next one doesn't arrive whole."""
        import away
        with probe.Home() as h, mock.patch.object(away, "KEPT", h.at + "/kept/away.json"), mock.patch.object(away.sys, "argv", ["blocks.py", "away", "Mac", "git", "own", "again"]):
            page = away.Away(None); words = lambda: " ".join(w for row, _ in page.lines(60) for w, *_ in row)
            self.assertIn("No list yet", words())
            for out, fails in ((b'{"chats": [], "projects": [[5, "Star Map", ""]], "jobs": []}', False), (b'{"chats": [', True), (b"", True), (b"[]", True)):
                with mock.patch.object(away.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, out, b"")):
                    if fails:
                        self.assertRaises((ValueError, TypeError), away.fetch, "x")
                    else:
                        away.fetch("x")
            page.load(); self.assertIn("Star Map", words()); self.assertIn("asleep", page.title); self.assertEqual(os.stat(away.KEPT).st_mode & 0o777, 0o600)
            page.do("again"); self.assertEqual(page.after, ("again", None))
    def test_the_list(self):
        """Only names and times: nothing that was said."""
        import away, jobs, projects, recent
        with mock.patch.object(recent, "sessions", lambda n: [(1, "Claude", "Tides", "/x/Tide Tables", ["SECRET"], "claude --resume 1")]), mock.patch.object(projects, "projects", lambda: [(2, "/x/Star Map")]), mock.patch.dict(os.environ), \
             mock.patch.object(jobs, "read", lambda: {"items": [dict(text="a job", folder="/x/Shop", state="done", made=3, ended=4, said="SECRET")]}):
            got = away.give()
        self.assertEqual(got, {"chats": [(1, "Tides", "Claude · Tide Tables")], "projects": [(2, "Star Map", "")], "jobs": [(4, "a job", "done · Shop")]})

class TwoClicks(unittest.TestCase):
    def test_one_block(self):
        """A double click on the widget bar opens one block, also when opening it is slow; a later click opens another."""
        code = """import sys, time; sys.path.insert(0, sys.argv[1]); import toolbar as t
def opens(name, *_): open(sys.argv[2], "a").write(name + "\\n"); time.sleep(.4)
t.open_block, t.keep_closer, t.tab_terminals = opens, lambda: None, lambda *_: []
t.bar()"""
        with probe.Home() as h:
            t = probe.Terminal([probe.PY, "-c", code, probe.BLOCKS, h.at + "/out"], {**h.env, "LEET_AGAIN": "1"}, 14, 60, h.at)
            count = lambda: len(h.read("out").split()) if os.path.exists(h.at + "/out") else 0
            self.assertTrue(t.until(lambda: any("files" in r for r in t.rows()), 10))
            y = next(i for i, r in enumerate(t.rows()) if "files" in r)
            at = (55, y * 21 + 10) if b"\x1b[?1016h" in t.got else (5, y)      # some bars count in pixels
            probe.click(t, *at); probe.click(t, *at); t.read(1.5)
            self.assertEqual(count(), 1)
            probe.click(t, *at); t.read(1)
            self.assertEqual(count(), 2)
            t.close()

class Plates(unittest.TestCase):
    def test_names_of_ais_can_be_read(self):
        """The name of every AI stands out from its plate, in every look."""
        import agents, re
        light = lambda c: sum(k * ((v / 255 / 12.92) if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4) for k, v in zip((0.2126, 0.7152, 0.0722), c))
        for look in themes.LOOKS:
            with mock.patch.object(themes, "now", lambda: look), mock.patch.object(themes, "_seen", [0, look, None]), mock.patch.object(themes, "_made", {}):
                for ai, (_, c, _) in agents.LOOK.items():
                    words, plate = [tuple(map(int, x)) for x in re.findall(r"[34]8;2;(\d+);(\d+);(\d+)", themes.recolor("\x1b[1;38;2;16;20;18;48;2;%d;%d;%dm" % c))]
                    a, b = sorted((light(words), light(plate)))
                    self.assertGreater((b + 0.05) / (a + 0.05), 3, (look, ai))

class Small(unittest.TestCase):
    def test_kinds(self):
        import looks
        self.assertEqual(looks.kinds(n for n in ["dragon.jpg", "steel-dark-room.jpg"]), ["fantasy", "steel"])
    def test_settings_from_two_windows(self):
        with probe.Home() as h:
            p = [subprocess.Popen(["/usr/bin/python3", "-c", f"import sys; sys.dont_write_bytecode = True; sys.path.insert(0, {probe.BLOCKS!r}); import base\nfor k in range(60): base.save_setting('{n}-%d' % k, '1')"], env=h.env) for n in "ab"]
            self.assertEqual([x.wait() for x in p], [0, 0]); self.assertEqual(sum(l[1:2] == b"-" for l in h.read(".config/ghostty/leet-settings").splitlines()), 120)
    def test_huge_numbers(self):
        s = textbox.Screen(80, 24); s.feed("\x1b[999999999@\x1b[999999999X\x1b[999999999L"); self.assertLess(sum(map(len, s.rows)) + len(s.rows), 5000)
    def test_line_break_in_a_folder(self):
        import recent
        with probe.Home() as h, mock.patch("sys.stdout"):
            recent.finish_page(h.at + "/hits", "", 1, [(1, 2, 9, "cd 'a\n1 2 9 evil'"), (2, 2, 9, "cd b")], [])
            self.assertEqual(h.read("hits"), b"1\n2 2 9 cd b\n")
    def test_why_hides_keys(self):
        import why
        self.assertEqual(why.hide("API_KEY=abc deploy --password: x1"), "API_KEY=(hidden) deploy --password: (hidden)")
    def test_looking_runs_nothing(self):
        import finish
        with probe.Home() as h:
            h.put("pytest.ini", ""); h.put("pytest.py", f"open({h.at + '/ran'!r}, 'w')")
            finish.lacks("python3 -m pytest -q", h.at); self.assertFalse(os.path.exists(h.at + "/ran"))
    def test_delete_a_running_job(self):
        import contextlib, jobs
        d = {"items": [{"id": "a", "state": "running"}, {"id": "b", "state": "done"}]}
        with mock.patch.object(jobs, "change", lambda: contextlib.nullcontext(d)):
            self.assertIn("Stop it first", jobs.drop({"id": "a"})); self.assertIsNone(jobs.drop({"id": "b"})); self.assertEqual([i["id"] for i in d["items"]], ["a"])

class Jobs(unittest.TestCase):
    def test_no_copy_no_job(self):
        """If the files could not be remembered, the job doesn't start and says why."""
        import contextlib, jobs
        d = {"items": [{"id": "a", "state": "waiting", "folder": "/", "text": "x", "session": ""}]}
        with mock.patch.object(jobs, "change", lambda: contextlib.nullcontext(d)), mock.patch.object(jobs.subprocess, "Popen") as began, mock.patch.object(jobs, "alert"), \
             mock.patch.object(jobs.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "the disk is full")):
            jobs.run(dict(d["items"][0])); began.assert_not_called()
        self.assertEqual(d["items"][0]["state"], "failed"); self.assertIn("the disk is full", d["items"][0]["said"])
    def test_another_program_with_its_number(self):
        """After a restart the number of an old job may belong to another program: that one is left alone."""
        import contextlib, jobs
        p = subprocess.Popen(["sleep", "30"], start_new_session=True); self.addCleanup(p.wait); self.addCleanup(p.kill)
        job = {"id": "a", "state": "running", "pid": p.pid, "born": jobs.born(p.pid)}
        self.assertTrue(job["born"]); self.assertTrue(jobs.alive(job)); self.assertFalse(jobs.alive({**job, "born": "before"})); self.assertFalse(jobs.alive({"id": "a"}))
        for born, ends in (("before", False), (job["born"], True)):
            with mock.patch.object(jobs, "change", lambda: contextlib.nullcontext({"items": [{**job, "born": born}]})), mock.patch.object(jobs.os, "killpg") as end:
                jobs.stop(job); self.assertEqual(end.called, ends)

class Private(unittest.TestCase):
    def test_names_stay_here(self):
        """Names you marked as private reach no other AI: not in the words, the names of files, the title or what the project is."""
        import ask, brief, recent, snap, summary, themes
        with probe.Home() as h:
            os.makedirs(h.at + "/shop/in"); h.put("projects.json", json.dumps({h.at + "/shop": {"private": ["Smith"]}, h.at + "/other": {"private": ["zzz"]}}))
            with mock.patch.object(themes, "PROJECTS", h.at + "/projects.json"):
                self.assertEqual([themes.private(h.at + f) for f in ("/shop", "/shop/in", "/shopping", "")], [["Smith"], ["Smith"], [], []])
                said, talk = [], [(True, "Fix the menu"), (False, "Done. Smith too."), (False, "The menu works.")]
                small = lambda q, **k: said.append(q) or ""
                row = (1, "Kiro", "About Smith", h.at + "/shop", ["Fix the menu"], "kiro-cli chat --resume-id x")
                with mock.patch.object(ask, "small", small), mock.patch.object(ask, "helper", lambda *a: ("claude", "Claude")), mock.patch.object(recent, "project", lambda f: "The shop of Smith"), \
                     mock.patch("ais.talk", lambda *a: talk), mock.patch.object(summary, "talk", lambda *a: talk), mock.patch.object(snap, "Snap") as s:
                    s.return_value.list.return_value = [("i", 1, "", "prompt")]; s.return_value.changed.return_value = [("M", "Smith.txt"), ("M", "menu.txt")]
                    page = summary.Summary.__new__(summary.Summary); page.row = row; page.find(); brief.write(row)
        self.assertEqual(len(said), 2); self.assertNotIn("Smith", "".join(said)); self.assertIn("menu.txt", said[0]); self.assertIn("The menu works.", said[1])
        self.assertEqual(page.files, "Smith.txt, menu.txt")      # you see them all

class Answers(unittest.TestCase):
    def test_only_the_question_you_saw(self):
        """A yes for one question never answers the next."""
        import agents
        a, pressed = dict(id="a", kind="chat", state=agents.WAIT, parent="", path="x", app="", tty="t"), []
        ask = lambda n: mock.patch.object(agents, "pending", lambda p: {"id": n, "name": "Bash", "input": {"command": "ls"}})
        with mock.patch.object(agents, "find", lambda i: a), mock.patch.object(agents, "press", lambda a, k: pressed.append(k) or True), mock.patch.object(agents, "looked", lambda *a: 0):
            with ask("one"):
                yes, no = agents.options(a)[:2]
            with ask("two"):
                self.assertIn("Look again", agents.take(a, yes)); self.assertEqual(pressed, [])
            with ask("one"):
                agents.take(a, yes); agents.take(a, no); self.assertEqual(pressed, ["1", "escape"])

class Projects(unittest.TestCase):
    def test_every_folder(self):
        """A new folder in ~/Projects is in the list at once, with or without git. The Git page has only those with git."""
        import projects, recent
        with probe.Home() as h, mock.patch.object(projects, "HOME", h.at), mock.patch.object(recent, "HOME", h.at), mock.patch.object(projects, "PROJECTS", h.at + "/seen"), mock.patch.object(recent, "usable", os.path.isdir):
            self.assertEqual(projects.projects(), [])
            for n in ("with/.git", "new one", ".hidden", "devices/clock"): os.makedirs(f"{h.at}/Projects/{n}")
            h.put("Projects/with/.git/HEAD", ""); h.put("Projects/a file", ""); os.symlink("devices/clock", h.at + "/Projects/clock")
            h.put("seen", '{"/no/such/folder": 5}')
            self.assertEqual({os.path.basename(p) for t, p in projects.projects() if t > 0}, {"with", "new one", "devices", "clock"})
            self.assertEqual([os.path.basename(p) for _, p in projects.projects(git=True)], ["with"])

class Lists(unittest.TestCase):
    def test_wallpapers_are_there(self):
        there = common.SRC + "/ghostty/backgrounds/"
        for f in glob.glob(there + "pictures*.txt"):
            for l in open(f):
                if l.strip() and l[0] != "#":
                    self.assertTrue(os.path.exists(there + l.split()[0]), (f, l))

class Parts(unittest.TestCase):
    """leet is five files. Each must start, on a Mac and on Linux, and know every name it uses."""
    def names(self, platform):
        code = r'''
import builtins, dis, importlib.machinery, importlib.util, sys, types
sys.dont_write_bytecode = True; sys.platform = sys.argv[1]
def codes(c):
    yield c
    for k in c.co_consts:
        if isinstance(k, types.CodeType): yield from codes(k)
l = importlib.machinery.SourceFileLoader("leet_", sys.argv[2]); m = importlib.util.module_from_spec(importlib.util.spec_from_loader("leet_", l)); l.exec_module(m)
import base, looks, tabs, toolbar
for x, p in ((m, sys.argv[2]), *((y, y.__file__) for y in (base, looks, tabs, toolbar))):
    for c in codes(compile(open(p).read(), p, "exec")):
        for i in dis.get_instructions(c):
            if i.opname in ("LOAD_GLOBAL", "LOAD_NAME") and i.argval not in vars(m) and i.argval not in vars(x) and not hasattr(builtins, i.argval):
                print(c.co_name, i.argval)
'''
        with probe.Home() as h:
            r = subprocess.run([probe.PY, "-c", code, platform, common.SRC + "/bin/leet"], env=h.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            return r.returncode, r.stdout.decode()
    def test_linux(self):
        self.assertEqual(self.names("linux"), (0, ""))
    def test_mac(self):                                    # only the tmux part may be missing there
        code, said = self.names("darwin")
        self.assertEqual(code, 0, said)
        with open(common.SRC + "/blocks/tabs.py") as f:
            part = next(n for n in ast.parse(f.read()).body if isinstance(n, ast.If) and "linux" in ast.dump(n.test) and len(n.body) > 5)
        theirs = {n.name for n in ast.walk(part) if isinstance(n, ast.FunctionDef)} | {n.id for n in ast.walk(part) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        self.assertEqual([l for l in said.splitlines() if l.split()[1] not in theirs], [])

    def leet(self, h, *words):
        r = subprocess.run([probe.PY, common.SRC + "/bin/leet", *words], env={**h.env, "LEET_CHECKING": "1"}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r.returncode, r.stdout.decode()
    def test_commands(self):
        with probe.Home(settings="theme steel\n") as h:
            os.makedirs(h.at + "/.config/ghostty/backgrounds")
            for f in glob.glob(common.SRC + "/ghostty/backgrounds/*"):
                os.symlink(f, h.at + "/.config/ghostty/backgrounds/" + os.path.basename(f))
            for f in ("halo.glsl", "leet-keys"):
                os.symlink(common.SRC + "/ghostty/" + f, h.at + "/.config/ghostty/" + f)
            os.symlink(common.SRC + "/linux/shader_now.py", h.at + "/.config/ghostty/shader_now.py"); os.symlink(common.SRC + "/linux/halo-linux.glsl", h.at + "/.config/ghostty/halo-linux.glsl")
            for words, code, says in ((("help",), 0, "leet theme"), (("nonsense",), 1, "no command"), (("glow", "80"), 0, "80 %"), (("glow", "x"), 1, "doesn't know"), (("start", "off"), 0, "without"),
                                      (("textbox", "effect", "julia"), 0, "julia"), (("toggle", "alerts"), 0, "off"), (("fast",), 0, "Fast mode"), (("kind",), 0, "The kinds")):
                got = self.leet(h, *words)
                self.assertEqual(got[0], code, (words, got)); self.assertIn(says, got[1], words)
            h.put(".config/ghostty/leet-settings", "theme pixel\n")
            self.assertIn("short list", self.leet(h, "textbox", "effect", "julia")[1])
            self.assertIn("snake-game", self.leet(h, "textbox")[1])

class Bar(unittest.TestCase):
    def test_draws_and_turns_its_page(self):
        with probe.Home(settings="theme steel\nlook steel-dark\nmotion off\n") as h:
            t = probe.Terminal([probe.PY, common.SRC + "/bin/leet", "_bar"], h.env, 13, 50, h.at)
            try:
                page = lambda: "\n".join(t.rows())
                self.assertTrue(t.until(lambda: "terminal" in page() and "more" in page()), page())
                y = next(i for i, r in enumerate(t.rows()) if "more" in r)
                pixels = b"\x1b[?1016h" in t.got             # a Mac: Ghostty tells the place in pixels
                at = (60, y * 21 + 10) if pixels else (6, y + 1)
                for d in (b"\x1b[<35;%d;%dM", b"\x1b[<0;%d;%dM", b"\x1b[<0;%d;%dm"):
                    t.send(d % at); t.read(0.2)
                self.assertTrue(t.until(lambda: "settings" in page()), page())
                self.assertIsNone(t.p.poll())
            finally:
                t.close()

class Box(unittest.TestCase):
    """The words you type, found on a screen."""
    RULE = "─" * 40
    def screen(self, *lines, w=40, h=12):
        s = textbox.Screen(w, h); s.feed("\r\n".join(lines))
        return s
    def words(self, s, y):
        return textbox.joined(textbox.found_box(s.rows, y, s.h), s.w)
    def test_find(self):
        s = self.screen("old words", self.RULE, "❯ hello there", self.RULE, "  ? for shortcuts")
        self.assertEqual(self.words(s, 2), "hello there")
        self.assertEqual(self.words(s, 4), "hello there")      # the cursor is somewhere else
        self.assertEqual(self.words(self.screen("a", self.RULE, "❯ ", self.RULE), 2), "")
        self.assertEqual(self.words(self.screen("just", "words"), 1), "")
        self.assertEqual(self.words(self.screen("$ ls -l"), 0), "ls -l")
    def test_two_lines(self):
        s = self.screen(self.RULE, "❯ one", "  two", self.RULE)
        self.assertEqual(self.words(s, 1), "one\ntwo")
    def test_place_and_keys(self):
        s = self.screen(self.RULE, "❯ 你好 ab", self.RULE)
        found = textbox.find(s.rows, 1)
        self.assertEqual([textbox.index(found, 40, 1, x) for x in (2, 4, 6, 7, 30)], [0, 1, 2, 3, 5])
        self.assertEqual(textbox.replacing(5, 1, 3, 5), "\x1b[D\x1b[D\x7f\x7f")

if __name__ == "__main__":
    unittest.main()
