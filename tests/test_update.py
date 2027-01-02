"""update.py: what runs on your other computers. Here on a pretend one."""
import base64, json, os, shutil, subprocess, sys, tempfile, unittest
import common, update

class There(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp(prefix="leet-test")); self.addCleanup(shutil.rmtree, self.home, True)
    def put(self, name, words):
        os.makedirs(os.path.dirname(f"{self.home}/{name}") or ".", exist_ok=True)
        with open(f"{self.home}/{name}", "w") as f: f.write(words)
    def read(self, name):
        with open(f"{self.home}/{name}") as f: return f.read()
    def run_there(self, code):
        """The part that goes to that computer, and then these lines."""
        asked = base64.b64encode(json.dumps(dict(do="known_", kind="linux", test=True)).encode()).decode()
        r = subprocess.run([sys.executable, "-"], input=(f"ASKED = {asked!r}\n" + update.THERE.replace('print("\\nLEET>"', code + '\n0 and print("\\nLEET>"')).encode(), env={"HOME": self.home, "PATH": "/usr/bin:/bin"}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(r.returncode, 0, r.stdout.decode()); return r.stdout.decode()
    def test_back(self):
        """All is as it was, with its links to your home folder; what came since is kept beside it."""
        self.put("a/one", "old"); self.put("rc", "old"); os.symlink(self.home + "/a", self.home + "/link")
        self.run_there('keep(["a", "rc", "link", "new"], "1")')
        self.put("a/one", "new"); self.put("a/two", "new"); self.put("rc", "new"); self.put("new", "new"); os.unlink(self.home + "/link")
        self.run_there("back(A)")
        self.assertEqual((self.read("a/one"), self.read("rc"), os.readlink(self.home + "/link")), ("old", "old", self.home + "/a"))
        self.assertEqual([os.path.exists(f"{self.home}/{n}") for n in ("a/two", "new", ".config/leet-undo/1-ready")], [False] * 3); self.assertEqual(self.read(".config/leet-undo/1-replaced/a/two"), "new")
    def test_updates_claude_hooks(self):
        before = '{"model":"mine","hooks":{"Stop":[{"hooks":[{"command":"mine"}]}]}}'
        self.put(".claude/settings.json", before)
        for f in ("blocks", "notes"): self.put(".local/share/leet-blocks/" + f + ".py", "")
        for f in ("beside.py", "base.py"): shutil.copyfile(common.SRC + "/blocks/" + f, self.home + "/.local/share/leet-blocks/" + f)
        self.put(".local/bin/leet", "")
        self.run_there('os.makedirs(IN); tarfile.open(IN + "files.tgz", "w:gz").close(); assert not apply(dict(stamp="1", files={}, lists=[], keep_keys=False))["bad"]')
        hooks = json.loads(self.read(".claude/settings.json"))["hooks"]
        self.assertEqual(hooks["Stop"][0]["hooks"], [{"command": "mine"}]); self.assertIn("UserPromptSubmit", hooks)
        self.run_there('back(A)'); self.assertEqual(self.read(".claude/settings.json"), before)
    def test_new_computer(self):
        """It gets its theme when the lists of wallpapers are there, which is after the files; and the version only if that worked."""
        for f in ("blocks", "notes", "beside"): self.put(".local/share/leet-blocks/" + f + ".py", "")
        lists = ".config/ghostty/backgrounds/pictures.txt"
        self.put(".local/bin/leet", f"#!{sys.executable}\nimport sys\nif sys.argv[1:] == ['theme', 'again']: open('{lists}'); open('themed', 'w')\n"); os.chmod(self.home + "/.local/bin/leet", 0o755)
        apply = 'TEST = False; os.makedirs(IN, exist_ok=True); tarfile.open(IN + "files.tgz", "w:gz").close(); shutil.which = lambda *_: None; r = apply(dict(stamp="1", files={}, lists=[], keep_keys=False)); assert not r["bad"], r'
        finish = 'TEST = False; r = finish(dict(stamp="1", version="v", keys=""));'
        self.run_there(apply); self.run_there(finish + 'assert "pictures.txt" in r["bad"][0] and not known().get("version"), r')
        self.put(lists, ""); self.run_there(finish + 'assert not r["bad"] and known()["version"] == "v", r'); self.assertTrue(os.path.exists(self.home + "/themed"))
    def test_back_damaged(self):
        """The archive can't be read to its end: then nothing has changed."""
        self.put("rc", "old" * 9999); self.run_there('keep(["rc"], "1")'); self.put("rc", "new"); p = self.home + "/.config/leet-undo/1.tgz"
        os.truncate(p, os.path.getsize(p) // 2)
        self.run_there("try: back(A)\nexcept Exception: pass"); self.assertEqual(self.read("rc"), "new")
    def test_shell_file(self):
        """What you wrote above and below our lines stays."""
        with open(common.SRC + "/linux/leet.bash") as f: ours = f.read()
        self.put("rc", "mine=1\n" + ours.replace("why()", "old()") + "mine=2\n"); self.put("ours", ours)
        for _ in range(2):
            self.run_there('shell_file("rc", read("ours"))'); self.assertEqual(self.read("rc"), "mine=1\n" + ours + "mine=2\n")

if __name__ == "__main__":
    unittest.main()
