"""snap.py: undo puts files back, and never costs you one."""
import fcntl, os, shlex, shutil, subprocess, time, unittest
from unittest import mock
import common, moments, probe, review, snap

class Undo(unittest.TestCase):
    def setUp(self):
        self.h = h = probe.Home(); h.__enter__(); self.addCleanup(h.__exit__)
        env = mock.patch.dict(os.environ, h.env); env.start(); self.addCleanup(env.stop)
        self.top = h.at + "/shop"; p = mock.patch.object(snap, "STORE", h.at + "/.local/state/leet-terminal/snaps/"); p.start(); self.addCleanup(p.stop)
        subprocess.run(["git", "init", "-q", self.top], check=True); self.s = snap.Snap(self.top)
    def put(self, name, words):
        with open(f"{self.top}/{name}", "w") as f: f.write(words)
    def read(self, name):
        with open(f"{self.top}/{name}") as f: return f.read()
    def test_grown(self):
        """It is too large to remember as it is now: then undo leaves it, and does the rest."""
        self.put("big", "a"); self.put("small", "a"); at = self.s.take("one")
        with mock.patch.object(snap, "BIG", 1000):
            self.put("big", "b" * 2000); self.put("small", "b")
            with self.assertRaisesRegex(OSError, "Left alone.*big.*1 more"): self.s.restore(at)
        self.assertEqual((len(self.read("big")), self.read("small")), (2000, "a"))
    def test_ignored_later(self):
        self.put(".env", ""); self.put("[a]*.txt", "x"); self.put("keep", "x"); self.s.take("one")
        self.put(".gitignore", ".env\n\\[a\\]*\n"); self.put(".env", "KEY=secret"); at = self.s.take("two")
        self.assertEqual([self.s.text(at, n) for n in (".env", "[a]*.txt", "keep")], [None, None, b"x"])
    def test_ignored_is_left(self):
        self.put(".env", "old"); at = self.s.take("one"); self.put(".gitignore", ".env\n"); self.put(".env", "KEY=secret")
        self.assertRaises(OSError, self.s.restore, at, [".env"]); self.assertEqual(self.read(".env"), "KEY=secret")

    def test_prompt_worker(self):
        """The worker looks up the root once. A slow read still makes a usable copy."""
        git = shlex.quote(shutil.which("git"))
        self.h.put(".local/bin/git", '#!/bin/sh\ncase " $* " in *" --show-toplevel "*) echo root >> "$HOME/roots";; *" add "*) sleep 2.1;; esac\nexec ' + git + ' "$@"\n', 0o755)
        self.put("a", "kept")
        with mock.patch.dict(os.environ, PATH=self.h.at + "/.local/bin:" + os.environ["PATH"]):
            self.assertEqual(moments.remember({}, self.top, "slow read").wait(10), 0)
        self.assertEqual(self.h.read("roots"), b"root\n")
        row, = self.s.list()
        self.assertEqual((row[2:], self.s.text(row[0], "a")), (("slow read", "prompt", True), b"kept"))
        self.assertEqual(moments.remember({}, self.h.at, "not a project").wait(5), 0)
        self.assertEqual(self.h.read(".cache/leet-blocks/faults"), b"")

    def test_budget_includes_launch(self):
        with mock.patch.object(moments, "quietly") as launch, mock.patch.object(time, "clock_gettime", side_effect=[10, 10.5]):
            p = moments.remember({}, self.top, "go")
        self.assertIs(p, launch.return_value); p.wait.assert_called_once_with(1.5)

    def test_slow_write_tree(self):
        """Only git add reads project files. Writing the tree and commit can finish later."""
        clock, git = [10], self.s.git
        def run(*args, **kw):
            if args[0] == "write-tree": clock[0] = 20
            return git(*args, **kw)
        with mock.patch.object(self.s, "git", run), mock.patch.object(time, "clock_gettime", lambda _: clock[0]):
            self.s.take("just in time", deadline=10)
        self.assertEqual(self.s.list()[0][2:], ("just in time", "prompt", False))

    def test_retention(self):
        old = int((time.time() - 16 * 86400) * 1e9)
        for event in ("start", "finished"):
            with self.subTest(event=event):
                with mock.patch.object(time, "time_ns", return_value=old):
                    at = self.s.take("long ago " + event)
                mark = self.s.dir + "/tidied"
                if os.path.exists(mark): os.utime(mark, (1, 1))
                keep = self.s.take("a prompt today")
                self.assertIn(at, [x[0] for x in self.s.list()])
                if event == "start":
                    tidy = self.s.tidy
                    def unlocked():                         # a prompt can start while old copies are being removed
                        with open(self.s.dir + ".lock") as lock:
                            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); tidy()
                    with mock.patch.object(self.s, "tidy", unlocked): self.s.take("another chat", "start")
                else:
                    workers, quietly = [], moments.quietly
                    with mock.patch.object(moments, "quietly", lambda *a, **kw: workers.append(quietly(*a, **kw))):
                        moments.finished({}, self.top, "")
                    for p in workers: self.assertEqual(p.wait(10), 0)
                kept = [x[0] for x in self.s.list()]
                self.assertNotIn(at, kept); self.assertIn(keep, kept)

    def test_late_warning(self):
        warning = "finished late; may include changes from this prompt"
        self.put("a", "old"); before = self.s.take("old note")
        self.put("a", "late"); late = self.s.take("late note", deadline=1)
        rows = self.s.list()
        view = review.Review.__new__(review.Review); view.snaps, view.ui = rows, mock.Mock()
        picker = review.Since(view.ui, rows).lines(34)
        for at, phrase in ((before, "before that prompt"), (late, warning)):
            label = " ".join("".join(p[0] for p in parts).strip() for parts, action in picker if action == ("at", at))
            self.assertEqual(warning in label, at == late)
            self.assertTrue(all(sum(len(p[0]) for p in parts) <= 34 for parts, _ in picker))
            view.at = at; view.undo(["a"])
            question = view.ui.choose.call_args[0][0]
            self.assertIn(phrase, question); self.assertEqual("before that prompt" in question, at == before)
        lines = subprocess.check_output([probe.PY, probe.BLOCKS + "/snap.py", "list", self.top], text=True).splitlines()
        self.assertEqual([warning in l for l in lines], [True, False])
        self.s.restore(before); self.assertEqual(self.read("a"), "old")

if __name__ == "__main__":
    unittest.main()
