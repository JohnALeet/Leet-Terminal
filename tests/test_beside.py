"""beside.py: what happens beside Claude in simple mode. A stand-in for Claude runs our hooks just as it does: from its settings, without a terminal."""
import json, os, shutil, subprocess, sys, unittest
import common, beside, probe

STAND_IN = r"""import json, os, subprocess, sys, tty
tty.setraw(0)
os.makedirs(os.path.expanduser("~/.claude/sessions"), exist_ok=True)
def says(status, kind="interactive"):
    with open(os.path.expanduser("~/.claude/sessions/%d.json" % os.getpid()), "w") as f: json.dump(dict(pid=os.getpid(), sessionId="x", cwd=os.getcwd(), name="A topic", status=status, kind=kind), f)
says("busy", os.environ.get("KIND", "interactive"))
hooks = json.load(open(os.path.expanduser("~/.claude/settings.json")))["hooks"]
out = open(os.path.expanduser("~/said"), "a")
for l in sys.stdin.buffer:
    what, status, words = l.decode().strip().split("|")
    status and says(status)
    for g in hooks.get(what, []):
        for h in g["hooks"]:
            r = subprocess.run(h["command"], shell=True, input=json.dumps(dict(hook_event_name=what, prompt=words, cwd=os.getcwd())).encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
            out.write(json.dumps([what, r.returncode, r.stdout.decode(), r.stderr.decode()]) + "\n"); out.flush()
"""
class Settings(unittest.TestCase):
    MINE = {"model": "x", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "~/mine.sh"}]}], "PreToolUse": []}, "é": "你"}
    def at(self, words):
        h = probe.Home(); h.__enter__(); self.addCleanup(h.__exit__)
        os.makedirs(h.at + "/.claude"); h.put(".claude/settings.json", words, 0o600)
        was, beside.SETTINGS = beside.SETTINGS, h.at + "/.claude/settings.json"
        self.addCleanup(setattr, beside, "SETTINGS", was)
        return h
    def test_in_and_out(self):
        h = self.at(json.dumps(self.MINE))
        now = lambda: json.loads(h.read(".claude/settings.json"))
        for _ in range(2):                                 # twice is the same as once
            self.assertEqual(beside.install(True), ""); self.assertEqual(beside.installed(), len(beside.MOMENTS))
            self.assertEqual(now()["hooks"]["Stop"][0], self.MINE["hooks"]["Stop"][0]); self.assertEqual(len(now()["hooks"]["Stop"]), 2)
        self.assertEqual(os.stat(beside.SETTINGS).st_mode & 0o777, 0o600)
        self.assertEqual(beside.install(False), ""); self.assertEqual(now(), self.MINE); self.assertEqual(beside.installed(), 0)
    def test_yours_beside_ours(self):
        """Your own hook may stand in one group with ours."""
        h = self.at("{}"); beside.install(True); d = json.loads(h.read(".claude/settings.json"))
        d["hooks"]["Stop"][0]["hooks"].append(self.MINE["hooks"]["Stop"][0]["hooks"][0]); h.put(".claude/settings.json", json.dumps(d))
        beside.install(False); self.assertEqual(json.loads(h.read(".claude/settings.json")), {"hooks": {"Stop": self.MINE["hooks"]["Stop"]}})
    def test_links(self):
        """Never through a link into some other file; and settings that are a link themselves stay one."""
        h = self.at("{}"); h.put("other", "precious"); h.put("kept.json", "{}"); os.symlink(h.at + "/other", h.at + "/kept.json.new")
        os.unlink(beside.SETTINGS); os.symlink(h.at + "/kept.json", beside.SETTINGS)
        beside.install(True); self.assertEqual(h.read("other"), b"precious"); self.assertTrue(os.path.islink(beside.SETTINGS)); self.assertEqual(beside.installed(), len(beside.MOMENTS))
    def test_none_yet(self):
        h = self.at("{}"); os.unlink(beside.SETTINGS)
        self.assertEqual(beside.install(False), ""); self.assertFalse(os.path.exists(beside.SETTINGS))
        self.assertEqual(beside.install(True), ""); self.assertEqual(beside.installed(), len(beside.MOMENTS))
    def test_damaged_file_is_left_alone(self):
        for words in ('{"model": ', "[]", '{"hooks": []}', '{"hooks": {"Stop": {}}}'):
            h = self.at(words)
            self.assertIn("left alone", beside.install(True)); self.assertEqual(h.read(".claude/settings.json").decode(), words)

class Moments(unittest.TestCase):
    def start(self, settings="simple on\n", env={}, damage=""):
        h = probe.Home(settings=settings); h.__enter__(); self.addCleanup(h.__exit__)
        if damage:
            os.unlink(h.at + "/.local/share/leet-blocks"); shutil.copytree(probe.BLOCKS, h.at + "/.local/share/leet-blocks")
            with open(h.at + "/.local/share/leet-blocks/" + damage, "a") as f: f.write("\nthis is not Python\n")
        h.put("claude.py", STAND_IN); os.makedirs(h.at + "/shop")
        subprocess.run(["git", "init", "-q", h.at + "/shop"], check=True); h.put("shop/a.txt", "one\n"); h.put("shop/b.txt", "keep\n")
        subprocess.run([sys.executable, probe.BLOCKS + "/beside.py", "on"], env=h.env, check=True)
        t = probe.Terminal([probe.PY, h.at + "/claude.py"], {**h.env, **env}, cwd=h.at + "/shop"); self.addCleanup(t.close)
        self.assertTrue(t.until(lambda: os.path.isdir(h.at + "/.claude/sessions") and os.listdir(h.at + "/.claude/sessions")))
        return h, t
    def tell(self, h, t, what, status="", words=""):
        n = len(h.read("said").splitlines())
        t.send(f"{what}|{status}|{words}\n".encode())
        self.assertTrue(t.until(lambda: len(h.read("said").splitlines()) > n, 12), t.got[-300:])
        what_, code, out, err = json.loads(h.read("said").splitlines()[-1])
        self.assertEqual((what_, code, err), (what, 0, ""))      # Claude must never notice a fault
        self.said = json.loads(out) if out else {}
        return self.said.get("terminalSequence", "")
    def ask(self, h, code):
        r = subprocess.run([sys.executable, "-c", "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, %r)\n" % probe.BLOCKS + code], env=h.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r.stdout.decode().strip()

    def test_undo(self):
        """You send a prompt, the AI changes, adds and deletes files, and you put it all back."""
        h, t = self.start()
        self.assertEqual(self.tell(h, t, "UserPromptSubmit", "busy", "break everything please"), "")      # words of ours would reach Claude
        listed = lambda: self.ask(h, f"import snap; print(snap.Snap({h.at + '/shop'!r}).list())")
        self.assertTrue(t.until(lambda: "break everything" in listed(), 8), listed())
        h.put("shop/a.txt", "two\n"); h.put("shop/new.txt", "x"); os.unlink(h.at + "/shop/b.txt")
        self.ask(h, f"import snap; s = snap.Snap({h.at + '/shop'!r}); s.restore(s.list()[0][0])")
        self.assertEqual((h.read("shop/a.txt"), h.read("shop/b.txt"), os.path.exists(h.at + "/shop/new.txt")), (b"one\n", b"keep\n", False))
    def test_undo_fails(self):
        """Undo can't stop without a word: Claude shows a line when it is done."""
        h, t = self.start(); store = h.at + "/.local/state/leet-terminal/snaps"
        os.makedirs(os.path.dirname(store), exist_ok=True); h.put(".local/state/leet-terminal/snaps", "no folder")
        self.tell(h, t, "UserPromptSubmit", "busy", "a prompt"); self.assertEqual(self.said, {})
        self.assertTrue(t.until(lambda: b"undo" in h.read(".cache/leet-blocks/faults"), 8))
        self.tell(h, t, "Stop", "idle"); self.assertIn("could not remember", self.said["systemMessage"])
    def test_alerts(self):
        h, t = self.start(); need = lambda: self.ask(h, "import states; print([d['state'] for d in states.waiting()])")
        self.tell(h, t, "UserPromptSubmit", "busy", "a prompt"); self.assertEqual(need(), "[]")
        self.assertEqual(self.tell(h, t, "Notification", "waiting"), ""); self.assertEqual(need(), "['waiting']")      # Claude's own alert is enough
        t.send(b"None|busy|\n"); t.read(0.4); self.assertEqual(need(), "[]")      # you answered
        self.assertEqual(self.tell(h, t, "Stop", "idle"), "\x1b]777;notify;shop;Claude has finished: A topic\x07"); self.assertEqual(need(), "['done']")
    def test_switched_off(self):
        h, t = self.start(settings="simple on\nalerts off\ntab-names off\nsnapshots off\n")
        self.assertEqual(self.tell(h, t, "UserPromptSubmit", "busy", "a prompt"), ""); self.assertEqual(self.tell(h, t, "Stop", "idle"), "")
        t.read(0.5); self.assertFalse(os.path.exists(h.at + "/.local/state/leet-terminal/snaps"))
    def test_never_twice(self):
        """Inside wrap.py the extras do this already."""
        h, t = self.start(settings="snapshots off\n")
        w = probe.Terminal([probe.PY, h.at + "/.local/share/leet-blocks/wrap.py", probe.PY, h.at + "/claude.py"], h.env, cwd=h.at + "/shop"); self.addCleanup(w.close)
        self.assertTrue(w.until(lambda: len(os.listdir(h.at + "/.claude/sessions")) > 1, 20))
        self.assertEqual(self.tell(h, w, "UserPromptSubmit", "busy", "a prompt"), "")
    def test_without_a_person(self):
        h, t = self.start(env={"KIND": "sdk"})
        self.assertEqual(self.tell(h, t, "UserPromptSubmit", "", "a prompt"), "")
    def test_damaged(self):
        for part in ("moments.py", "states.py"):
            h, t = self.start(damage=part)
            self.assertEqual(self.tell(h, t, "UserPromptSubmit", "busy", "a prompt"), "")

if __name__ == "__main__":
    unittest.main()
