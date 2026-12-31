"""leet and its parts, the themes, and the lists of effects and wallpapers."""
import ast, glob, os, subprocess, unittest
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
