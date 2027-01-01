"""notes.py: what you wrote must never be lost, also not between two computers."""
import importlib.util, os, queue, shutil, subprocess, sys, tempfile, threading, unittest
from unittest import mock
import common

class Notes(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp(prefix="leet-test")); self.addCleanup(shutil.rmtree, self.home, True)
    def computer(self, name, **notes):
        with mock.patch.dict(os.environ, NOTES_DIR=f"{self.home}/{name}/Notes", NOTES_STATE=f"{self.home}/{name}/state"):
            s = importlib.util.spec_from_file_location("notes_" + name, common.SRC + "/blocks/notes.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
        os.makedirs(m.ROOT)
        for n, words in notes.items(): m.write(n + ".md", words)
        return m
    def exchange(self, hub, peer):
        """As over ssh. Returns what stopped it, if anything did."""
        to_peer, to_hub, bad = queue.Queue(), queue.Queue(), []
        def side(f, get, put, other):
            try: f(get, put)
            except (OSError, ValueError) as e: bad.append(e); other.put("")
        t = threading.Thread(target=side, args=(peer.peer, to_peer.get, to_hub.put, to_hub)); t.start(); side(hub.hub, to_hub.get, to_peer.put, to_peer); t.join()
        return bad
    def both(self):
        a, b = self.computer("a", One="1", Two="2"), self.computer("b"); self.assertEqual(self.exchange(a, b), []); self.assertEqual(sorted(b.paths()), ["One.md", "Two.md"])
        return a, b

    def test_exchange(self):
        a, b = self.both(); b.write("One.md", "1b"); b.remove("Two.md"); a.write("Three.md", "3")
        self.assertEqual(self.exchange(a, b), [])
        for m in (a, b): self.assertEqual((sorted(m.paths()), m.read("One.md")), (["One.md", "Three.md"], "1b"))
    def test_lost_folder(self):
        """The main computer's folder is gone: the other keeps its notes, and the next exchange brings them back."""
        a, b = self.both(); os.rename(a.ROOT, a.ROOT + "-away")
        self.exchange(a, b); self.assertEqual(sorted(b.paths()), ["One.md", "Two.md"])
        self.exchange(a, b); self.assertEqual(sorted(a.paths()), ["One.md", "Two.md"])
    @unittest.skipIf(os.geteuid() == 0, "root can read everything")
    def test_unreadable(self):
        for who in (0, 1):
            a, b = self.both(); os.chmod((a, b)[who].ROOT + "/One.md", 0)
            self.assertTrue(self.exchange(a, b)); self.assertEqual([sorted(m.paths()) for m in (a, b)], [["One.md", "Two.md"]] * 2); shutil.rmtree(self.home)
    def test_links(self):
        """A link to another folder: its files are no notes."""
        a = self.computer("a"); os.makedirs(self.home + "/project"); open(self.home + "/project/README.md", "w").close(); os.symlink(self.home + "/project", a.ROOT + "/Work")
        self.assertEqual(a.paths(), [])
        for f in (lambda: a.remove("Work/README.md"), lambda: a.write("Work/new.md", "x")): self.assertRaises(OSError, f)
        self.assertEqual(os.listdir(self.home + "/project"), ["README.md"])
    def test_private(self):
        a = self.computer("a", One="1"); os.chmod(a.ROOT + "/One.md", 0o600); a.write("One.md", "2"); self.assertEqual(os.stat(a.ROOT + "/One.md").st_mode & 0o777, 0o600)
    def test_add_at_once(self):
        a = self.computer("a", One=""); env = {**os.environ, "HOME": self.home, "NOTES_DIR": a.ROOT, "NOTES_STATE": a.STATE}
        p = [subprocess.Popen([sys.executable, "-B", common.SRC + "/blocks/notes.py", "add", "One", f"line{i}"], env=env, stdout=subprocess.DEVNULL) for i in range(8)]
        self.assertEqual([x.wait() for x in p], [0] * 8); self.assertEqual(len(a.read("One.md").split()), 8)

if __name__ == "__main__":
    unittest.main()
