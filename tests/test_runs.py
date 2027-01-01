"""runs.py: AIs that work in the background, and their place in the agents list."""
import json, os, shutil, subprocess, tempfile, unittest
from unittest import mock
import common, agents, relay, runs

ASTRA = "kiro-cli chat --no-interactive --model gpt-6.2-astra --trust-tools=fs_read Review this"

class Runs(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp(prefix="leet-test"))
        self.addCleanup(shutil.rmtree, self.home, True)
        for patch in (mock.patch.multiple(runs, HOME=self.home, folder=lambda pid: self.home + "/shop"),
                      mock.patch.object(relay, "FAULTS", self.home + "/faults"),
                      mock.patch.object(agents, "FAILED", set()),
                      mock.patch.multiple(agents.states, NAMES=self.home + "/names", DIR=self.home + "/state/")):
            patch.start(); self.addCleanup(patch.stop)
    def kiro(self, pid, chat, title):
        """What Kiro itself keeps about an open chat."""
        for path, d in ((f"session-leases/{chat}.lease", dict(pid=pid + 1, parentPid=pid)), (f"sessions/x/{chat}/session.json", dict(id=chat, title=title, modelId="gpt-6.2-astra", workspacePaths=["/shop"]))):
            os.makedirs(os.path.dirname(f"{self.home}/.kiro/{path}"), exist_ok=True)
            with open(f"{self.home}/.kiro/{path}", "w") as f: json.dump(d, f)

    def test_which(self):
        for command, ai in ((ASTRA, "Kiro"), ("/opt/bin/codex exec fix it", "Codex"), ("node /usr/bin/gemini -p hello", "Gemini"), ("/usr/bin/python3 /usr/bin/aider --message hi", "Aider"),
                            ("kiro-cli chat", ""), ("codex", ""), ("gemini", ""), ("/bin/zsh -c kiro-cli chat --no-interactive hi", ""), ("/Applications/Kiro.app/Contents/MacOS/Kiro", ""), ("codex -c a=b app-server", ""), ("vim kiro-cli --no-interactive", "")):
            self.assertEqual(runs.which(command), ai, command)
    def test_several_at_once(self):
        """Each has its own chat, and stands under the one that started it, through the scripts in between."""
        self.kiro(20, "sess_a", "Review the menu"); self.kiro(30, "sess_b", "Review the tests")
        ps = {5: (1, "ttys001", "claude"), 10: (5, "", "/bin/zsh go.sh"), 20: (10, "", ASTRA), 30: (10, "", ASTRA), 31: (30, "", ASTRA)}
        self.assertEqual([(r["pid"], r["chat"], r["title"], r["parent"], r["folder"]) for r in runs.find(ps, {5: "mine"})], [(20, "sess_a", "Review the menu", "mine", "/shop"), (30, "sess_b", "Review the tests", "mine", "/shop")])
    def test_not_ours(self):
        """Leet's own short questions to an AI are no agents. One that a script started has no chat above it."""
        ps = {20: (1, "", ASTRA)}
        self.assertEqual([(r["parent"], r["model"]) for r in runs.find(ps, {})], [("", "gpt-6.2-astra")])
        with mock.patch.object(runs, "folder", lambda pid: self.home + "/.cache/leet-blocks/ask"):
            self.assertEqual(runs.find(ps, {}), [])
    def test_damaged_notes(self):
        self.kiro(20, "sess_a", "x")
        for p in ("session-leases/sess_a.lease", "session-leases/sess_0.lease"):
            with open(f"{self.home}/.kiro/{p}", "w") as f: f.write("[1")
        self.assertEqual(runs.find({20: (1, "", ASTRA)}, {})[0]["chat"], "")

    def listed(self, **more):
        chat = dict(id="mine", ai="Claude Code", kind="chat", model="", name="Shop", folder="", tty="ttys001", ttys=["ttys001"], app="", chat="mine", path="", pid=5, state=agents.REST, doing="", said="", review="", files=[], time=1, parent="")
        ps = {5: (1, "ttys001", "claude"), 20: (5, "", ASTRA)}
        with mock.patch.multiple(agents, processes=lambda: ps, claude=lambda ps: [chat], **more):
            return agents.agents()
    def test_in_the_list(self):
        chat, run = self.listed()
        self.assertEqual((run["ai"], run["model"], run["state"], run["parent"]), ("Kiro", "GPT 6.2 Astra", agents.WORK, "mine"))
    def test_a_fault_leaves_the_rest(self):
        with mock.patch.object(runs, "find", side_effect=KeyError("x")):
            for _ in range(3): self.assertEqual([a["id"] for a in self.listed()], ["mine"])
        with open(relay.FAULTS) as f: self.assertEqual(len(f.readlines()), 1)      # said once, not at every look
    def test_messages(self):
        """It can't read: the chat above gets the words. Without one nothing is typed anywhere."""
        run = {**self.listed()[1], "pid": os.getpid()}; typed = []
        with mock.patch.multiple(agents, ghostty=lambda a, does, *w: typed.append((a["tty"], w[0])) or True, looked=lambda *a: None), mock.patch.object(agents.states, "tell"):
            self.assertEqual(agents.stop(run), "Sent")
            self.assertEqual((typed[0][0], f"process {os.getpid()}" in typed[0][1], typed[0][1].endswith("stop it now.")), ("ttys001", True, True))
            self.assertEqual(agents.tell({**run, "parent": ""}, "hello"), agents.ALONE); self.assertEqual(len(typed), 1)
            p = subprocess.Popen(["true"]); p.wait()           # it has ended: a shell would run the words
            self.assertIn("stopped", agents.tell({**run, "pid": p.pid}, "ls")); self.assertEqual(len(typed), 1)
            self.assertEqual(agents.options({**run, "parent": ""}), [])

class Isolation(unittest.TestCase):
    def test_listing_leaves_outside_panes_alone(self):
        with tempfile.TemporaryDirectory() as outside:
            sentinel = os.path.join(outside, "old-pane")
            with open(sentinel, "w") as f:
                json.dump({"pid": 123}, f)
            with mock.patch.object(agents.states, "DIR", outside + "/"), mock.patch.object(os, "kill", side_effect=ProcessLookupError):
                runs_test = Runs("test_in_the_list")
                runs_test.setUp()
                try:
                    runs_test.listed()
                finally:
                    runs_test.doCleanups()
            self.assertTrue(os.path.isfile(sentinel), "listing removed a pane outside the test home")

if __name__ == "__main__":
    unittest.main()
