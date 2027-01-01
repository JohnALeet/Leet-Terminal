"""snap.py: undo puts files back, and never costs you one."""
import os, shutil, subprocess, tempfile, unittest
from unittest import mock
import common, snap

class Undo(unittest.TestCase):
    def setUp(self):
        home = os.path.realpath(tempfile.mkdtemp(prefix="leet-test")); self.addCleanup(shutil.rmtree, home, True)
        self.top = home + "/shop"; os.makedirs(self.top); p = mock.patch.object(snap, "STORE", home + "/snaps/"); p.start(); self.addCleanup(p.stop)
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

if __name__ == "__main__":
    unittest.main()
