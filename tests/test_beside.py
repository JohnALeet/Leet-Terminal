"""beside.py: what happens beside Claude in either mode. A stand-in for Claude runs our hooks just as it does: from its settings, without a terminal."""
import fcntl, glob, json, os, shutil, subprocess, sys, unittest
from unittest import mock
import common, beside, probe, states

STAND_IN = r"""import json, os, subprocess, sys, time, tty
tty.setraw(0)
os.makedirs(os.path.expanduser("~/.claude/sessions"), exist_ok=True)
def says(status, kind="interactive"):
    with open(os.path.expanduser("~/.claude/sessions/%d.json" % os.getpid()), "w") as f: json.dump(dict(pid=os.getpid(), sessionId=str(os.getpid()), cwd=os.getcwd(), name="A topic", status=status, kind=kind), f)
says("busy", os.environ.get("KIND", "interactive"))
hooks = json.load(open(os.path.expanduser("~/.claude/settings.json")))["hooks"]
out = open(os.path.expanduser("~/said"), "a")
print("READY", flush=True)
while True:
    l = b""
    while not l.endswith((b"\n", b"\r")):
        l += os.read(0, 1)
        if l in (b"None||", b"UserPromptSubmit|busy|"): os.write(1, b"PREFIX")
    what, status, words = l.decode().strip().split("|")
    if what == "Draw":
        for piece in words.split(","): os.write(1, bytes.fromhex(piece)); time.sleep(.04)
        continue
    status and says(status)
    for g in hooks.get(what, []):
        for h in g["hooks"]:
            r = subprocess.run(h["command"], shell=True, input=json.dumps(dict(hook_event_name=what, prompt=words, session_id=str(os.getpid()), cwd=os.getcwd())).encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
            if r.stdout: os.write(1, json.loads(r.stdout).get("terminalSequence", "").encode())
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
    def test_old_termux_meter(self):
        cmd = "/data/data/com.termux/files/usr/bin/python3 ~/.local/bin/ai-usage statusline"
        for suffix in ("", " | mine"):
            settings = {"statusLine": {"type": "command", "command": cmd + suffix}}
            h = self.at(json.dumps(settings)); self.assertEqual(beside.install(False, meter=True), "")
            self.assertEqual(json.loads(h.read(".claude/settings.json")), settings if suffix else {})
    def test_yours_beside_ours(self):
        """Your own hook may stand in one group with ours."""
        h = self.at("{}"); beside.install(True); d = json.loads(h.read(".claude/settings.json"))
        d["hooks"]["Stop"][0]["hooks"].append(self.MINE["hooks"]["Stop"][0]["hooks"][0]); h.put(".claude/settings.json", json.dumps(d))
        beside.install(False); self.assertEqual(json.loads(h.read(".claude/settings.json")), {"hooks": {"Stop": self.MINE["hooks"]["Stop"]}})
    def test_hooks_only_where_we_put_them(self):
        cmd = beside.COMMANDS[0]
        group = {"hooks": [{"type": "command", "command": cmd}]}
        mine = {"hooks": {"PreToolUse": [group], "SessionStart": [{**group, "matcher": "compact"}],
                          "Stop": [{"hooks": [{"type": "command", "command": cmd + " && echo mine"}]}]}}
        h = self.at(json.dumps(mine))
        self.assertEqual(beside.install(True), ""); self.assertEqual(beside.install(False), "")
        self.assertEqual(json.loads(h.read(".claude/settings.json")), mine)
    def test_links(self):
        """Never through a link into some other file; and settings that are a link themselves stay one."""
        h = self.at("{}"); h.put("other", "precious"); h.put("kept.json", "{}"); os.symlink(h.at + "/other", h.at + "/kept.json.new")
        os.unlink(beside.SETTINGS); os.symlink(h.at + "/kept.json", beside.SETTINGS)
        beside.install(True); self.assertEqual(h.read("other"), b"precious"); self.assertTrue(os.path.islink(beside.SETTINGS)); self.assertEqual(beside.installed(), len(beside.MOMENTS))
    def test_none_yet(self):
        self.at("{}"); os.unlink(beside.SETTINGS)
        self.assertEqual(beside.install(False), ""); self.assertFalse(os.path.exists(beside.SETTINGS))
        self.assertEqual(beside.install(True), ""); self.assertEqual(beside.installed(), len(beside.MOMENTS))
    def test_empty_file(self):
        for words in ("", " \n"):
            self.at(words); self.assertEqual(beside.install(True), ""); self.assertEqual(beside.installed(), len(beside.MOMENTS))
    def test_damaged_file_is_left_alone(self):
        for words in ('{"model": ', "[]", '{"hooks": []}', '{"hooks": {"Stop": {}}}'):
            h = self.at(words)
            self.assertIn("left alone", beside.install(True)); self.assertEqual(h.read(".claude/settings.json").decode(), words)

    def test_check_both_modes(self):
        h = self.at(json.dumps(self.MINE)); cache = h.at + "/.cache/leet-blocks/"
        with mock.patch.dict(os.environ, HOME=h.at):
            import states, check
        for simple in (False, True):
            L = mock.Mock(); L.settings.return_value = {"simple": "on" if simple else "off"}
            o = dict(leet=L, quick=True, fix=False)
            with mock.patch.object(check, "C", cache), mock.patch.object(states, "DIR", cache + "state/"), mock.patch.object(probe, "layers", return_value=[]), mock.patch.object(probe, "check_wrap", return_value=[]):
                report = lambda: str(list(check.layers(o)))
                self.assertIn("undo, status and alerts are off" if simple else "hooks", report())
                o["fix"] = True; report(); self.assertEqual(beside.installed(), len(beside.MOMENTS))
                with states.pane("/dev/test") as d: d.update(pid=os.getpid(), wrap="", state="", hook=False)
                self.assertIn("has not run its hooks", report())
                with states.pane("/dev/test") as d: d["hook"] = True
                self.assertNotIn("has not run its hooks", report())
                h.put(".claude/settings.json", json.dumps({**json.loads(h.read(".claude/settings.json")), "disableAllHooks": True}))
                self.assertIn("disabled", report()); self.assertTrue(json.loads(h.read(".claude/settings.json"))["disableAllHooks"])
                h.put(".claude/settings.json", json.dumps(self.MINE))
    def test_toggle_keeps_hooks(self):
        h = self.at(json.dumps(self.MINE))
        for _ in range(2):
            subprocess.run([probe.PY, common.SRC + "/bin/leet", "toggle", "simple"], env=h.env, check=True, stdout=subprocess.PIPE)
            self.assertEqual(beside.installed(), len(beside.MOMENTS))

class Moments(unittest.TestCase):
    def start(self, settings="simple on\n", env={}, damage="", launch=True):
        h = probe.Home(settings=settings); h.__enter__(); self.addCleanup(h.__exit__)
        if damage:
            os.unlink(h.at + "/.local/share/leet-blocks"); shutil.copytree(probe.BLOCKS, h.at + "/.local/share/leet-blocks")
            with open(h.at + "/.local/share/leet-blocks/" + damage, "a") as f: f.write("\nthis is not Python\n")
        h.put("claude", "#!" + probe.PY + "\n" + STAND_IN, 0o755); os.makedirs(h.at + "/shop")
        subprocess.run(["git", "init", "-q", h.at + "/shop"], check=True); h.put("shop/a.txt", "one\n"); h.put("shop/b.txt", "keep\n")
        subprocess.run([sys.executable, probe.BLOCKS + "/beside.py", "on"], env=h.env, check=True)
        t = probe.Terminal(([probe.PY, probe.BLOCKS + "/wrap.py"] if launch else []) + [h.at + "/claude"], {**h.env, **env}, cwd=h.at + "/shop"); self.addCleanup(t.close)
        self.assertTrue(t.until(lambda: b"READY" in t.got))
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

    def copies(self, h):
        return json.loads(self.ask(h, f"import snap, json; print(json.dumps(snap.Snap({h.at + '/shop'!r}).list()))"))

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
    def test_two_wrapped(self):
        h, t = self.start(settings="")
        w = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", h.at + "/claude", "--resume"], h.env, cwd=h.at + "/shop"); self.addCleanup(w.close)
        self.assertTrue(w.until(lambda: b"READY" in w.got))
        status = lambda: {r["pid"]: r for p in glob.glob(h.at + "/.cache/leet-blocks/state/*") for r in [json.loads(h.read(os.path.relpath(p, h.at)))]}
        for pane in (t, w): self.tell(h, pane, "SessionStart", "idle")
        for pane, words in ((t, "first"), (w, "another"), (t, "queued")):
            self.tell(h, pane, "UserPromptSubmit", "busy", words)
            self.assertEqual(status()[pane.p.pid]["state"], "working")
        self.assertTrue(t.until(lambda: "🔵".encode() in t.got))
        self.tell(h, w, "Notification", "waiting"); self.assertNotIn(b"needs an answer", w.read(.2) + w.got)
        t.send(b"\x1b[O"); t.read(.15)
        self.tell(h, t, "Notification", "waiting"); self.assertTrue(t.until(lambda: b"needs an answer" in t.got))
        self.tell(h, t, "Notification", "waiting"); t.read(.15); self.assertEqual(t.got.count(b"needs an answer"), 1)
        self.tell(h, t, "Stop", "idle"); self.assertEqual((status()[t.p.pid]["state"], status()[w.p.pid]["state"]), ("done", "waiting"))
        listed = self.copies(h)
        self.assertCountEqual([x[2] for x in listed], ["When you started Claude"] * 2 + ["first", "another", "queued"])
        journal = lambda: json.loads(h.read(f".local/state/leet-terminal/open/{t.p.pid}.json"))
        self.assertTrue(t.until(lambda: journal()["asked"] == "queued")); self.assertEqual(journal()["draft"], "")
        self.assertNotIn(b"133;A;", t.got)                 # Claude refuses this code from a hook: Return makes the mark
        t.send(b"words"); t.read(.2); t.send(b"\r"); self.assertTrue(t.until(lambda: t.got.count(b"133;A;") == 1))
    def test_receipt_needs_a_copy(self):
        import moments, watch
        with probe.Home() as h, mock.patch.object(states, "DIR", h.at + "/state/"):
            w = watch.Watch.__new__(watch.Watch)
            w.claude, w.local, w.tty, w.set, w.folder, w.book = True, True, "/dev/test", {}, h.at, {}
            w.core, w.mark, w.turn = mock.Mock(), mock.Mock(), mock.Mock()
            for result in ("off", 1, None, 0):              # disabled, failed, still copying, copied
                w.core.guard.copy.return_value = None if result == "off" else mock.Mock(**{"poll.return_value": result})
                w.sent("same words")
                with states.pane(w.tty) as d:
                    self.assertEqual(d.get("copied", []), [moments.receipt("same words")] if result == 0 else [])

    def test_busy_prompt_lock(self, **how):
        h, t = self.start(**how)
        fd = os.open(h.at + "/.cache/leet-blocks/state", os.O_RDONLY); self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        self.tell(h, t, "UserPromptSubmit", "busy", "before the change")
        self.assertEqual(self.said, {})
        self.assertIn("before the change", [x[2] for x in self.copies(h)])

    def test_busy_prompt_lock_wrapped(self):
        self.test_busy_prompt_lock(settings="")

    def test_busy_prompt_lock_failure(self):
        h, t = self.start()
        os.makedirs(h.at + "/.local/state/leet-terminal", exist_ok=True); h.put(".local/state/leet-terminal/snaps", "no folder")
        fd = os.open(h.at + "/.cache/leet-blocks/state", os.O_RDONLY); self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        self.tell(h, t, "UserPromptSubmit", "busy", "a prompt")
        self.assertIn("could not remember", self.said.get("systemMessage", ""))
        self.assertIn(b"\tundo\t", h.read(".cache/leet-blocks/faults"))

    def test_busy_prompt_lock_copy_unconfirmed(self):
        h, t = self.start()
        h.broken("beside.py", "")                      # load moments from this home beside the script
        h.broken("moments.py", "def remember(*a): return quietly(base.PY, '-c', 'import time; time.sleep(0.2); exit(1)')")
        fd = os.open(h.at + "/.cache/leet-blocks/state", os.O_RDONLY); self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        self.tell(h, t, "UserPromptSubmit", "busy", "a prompt")
        self.assertIn("undo", self.said.get("systemMessage", ""))

    def test_handoff_on_return(self):
        h, t = self.start(settings="")
        # The watch can read these last letters on Return, before the first hook has run.
        t.send(b"UserPromptSubmit|busy|"); self.assertTrue(t.until(lambda: b"PREFIX" in t.got)); t.send(b"same words\r")
        self.assertTrue(t.until(lambda: h.read("said")))
        self.tell(h, t, "UserPromptSubmit", "busy", "same words")
        self.tell(h, t, "UserPromptSubmit", "busy", "/clear"); self.tell(h, t, "SessionStart", "idle")
        self.tell(h, t, "UserPromptSubmit", "busy", "after clear")
        listed = self.copies(h)
        self.assertCountEqual([x[2] for x in listed if x[3] == "prompt"], ["same words", "same words", "after clear"])
    def test_hook_sends_notice(self):
        h, t = self.start(settings="snapshots off\n")
        self.tell(h, t, "SessionStart", "idle"); t.send(b"\x1b[O"); t.read(.1)
        self.assertIn("needs an answer", self.tell(h, t, "Notification", "waiting"))
        t.send(b"Draw||1b,5d3737373b6e6f746966793b,6e61746976653b616c65727407\n")
        t.read(.3); self.assertNotIn(b"native;alert", t.got); self.assertEqual(t.got.count(b"needs an answer"), 1)
    def test_queued_at_handoff(self):
        h, t = self.start(settings="")
        for words in ("first queued", "second queued"):
            t.got = b""; t.send(b"None||"); self.assertTrue(t.until(lambda: b"PREFIX" in t.got)); t.send(words.encode() + b"\r"); t.read(.2)
        for words in ("first queued", "second queued", "second queued"):
            self.tell(h, t, "UserPromptSubmit", "busy", words)
        listed = self.copies(h)
        # Never one too few. One more is right where a copy took over two seconds: then the hook makes its own (test_receipt_needs_a_copy).
        for words, want in (("first queued", 1), ("second queued", 2)):
            self.assertIn(sum(x[2] == words and x[3] == "prompt" for x in listed), (want, want + 1))
    def test_outside_leet(self):
        h, t = self.start(launch=False); self.tell(h, t, "UserPromptSubmit", "busy", "not ours")
        self.assertFalse(glob.glob(h.at + "/.cache/leet-blocks/state/*"))
    def test_read_on_agents_page(self):
        """That page knows a terminal as ttys003 or pts/3. The chat must go on having undo and alerts after you looked at it there."""
        h, t = self.start(settings=""); self.tell(h, t, "UserPromptSubmit", "busy", "one"); t.send(b"\x1b[O"); t.read(.2); self.tell(h, t, "Notification", "waiting")      # it asks, and you are elsewhere
        self.ask(h, "import glob, json, states; [states.see(ttys=[json.load(open(p))['tty'][5:]], answered=True) for p in glob.glob(states.DIR + '*')]")
        self.tell(h, t, "UserPromptSubmit", "busy", "two"); self.assertIn("two", [x[2] for x in self.copies(h)])
    def test_without_a_person(self):
        h, t = self.start(env={"KIND": "sdk"})
        self.assertEqual(self.tell(h, t, "UserPromptSubmit", "", "a prompt"), "")
    def test_launch_under_lock(self):
        for simple in (True, False):
            with self.subTest(simple=simple), probe.Home(settings="simple on\n" if simple else "") as h:
                folder = h.at + "/.cache/leet-blocks/state"
                os.mkdir(folder); fd = os.open(folder, os.O_RDONLY)
                h.put("claude", f"#!{probe.PY}\nimport os\nprint('STARTED', os.getenv('LEET_CHAT', 'alone'))\n", 0o755)
                fcntl.flock(fd, fcntl.LOCK_EX)
                t = probe.Terminal([probe.PY, probe.BLOCKS + "/wrap.py", h.at + "/claude"], h.env, cwd=h.at)
                try:
                    self.assertTrue(t.until(lambda: b"STARTED alone" in t.got, 6), t.got)
                    self.assertEqual(os.listdir(folder), [])
                finally:
                    os.close(fd); t.close()
    def test_interrupted_pane(self):
        import relay, time
        with probe.Home() as h, mock.patch.object(states, "DIR", h.at + "/state/"), mock.patch.object(relay, "FAULTS", h.at + "/faults"):
            def stalled():
                with states.pane("tty1") as d:
                    d["seen"] = True
                    time.sleep(1)
            guard = relay.Guard(.05); guard.start(); guard.ask("watch", stalled)
            self.assertEqual(os.listdir(states.DIR), [])
            with states.pane("tty1") as d:                  # a fresh fd can take the interrupted writer's lock
                self.assertEqual(d, {})
            self.assertFalse(guard.off("watch"))
    def test_invitation(self):
        with probe.Home() as h, mock.patch.object(states, "DIR", h.at + "/state/"), mock.patch.object(beside, "HOME", h.at):
            child, outer = os.getppid(), "/dev/outer"
            env = dict(LEET_CHAT=f"{child} {outer}", LEET_WRAP="123 /dev/inner")
            with states.pane(outer) as d: d.update(child=child, wrap=env["LEET_WRAP"])
            with mock.patch.dict(os.environ, env), mock.patch.object(beside.subprocess, "run", side_effect=AssertionError("unexpected ps")):
                self.assertEqual(beside.chat({})["tty"], outer)
                self.assertIsNone(beside.chat({"agent_id": "helper"}))
                for key, wrong in (("LEET_WRAP", "124 /dev/inner"), ("LEET_WRAP", "123 /dev/other"), ("LEET_CHAT", f"{child} ?"), ("LEET_CHAT", f"{child + 1} {outer}")):
                    with mock.patch.dict(os.environ, {key: wrong}): self.assertIsNone(beside.chat({}))
    def test_damaged(self):
        for part in ("moments.py", "states.py"):
            h, t = self.start(damage=part)
            self.assertEqual(self.tell(h, t, "UserPromptSubmit", "busy", "a prompt"), "")

if __name__ == "__main__":
    unittest.main()
