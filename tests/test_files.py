"""The folder page: what it does on the disk (disk.py), and the page itself in a pretend terminal (folders.py)."""
import errno, os, shutil, stat, subprocess, sys, tempfile, unittest, urllib.parse
from unittest import mock
import common, probe
import disk

ODD = ["-rf", "it's \"quoted\"", "two\nlines", "tab\there", "\x1b[31mred", "é ü 你好 🙂", " space ", "a;b $(c) `d`", "%41", "*"]

class Disk(unittest.TestCase):
    """A home folder with some things in it. The Trash is Linux's, in that home: nothing reaches the real one."""
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp(prefix="leet-test"))
        self.addCleanup(shutil.rmtree, self.home, True)
        for p in (mock.patch.dict(os.environ, HOME=self.home, XDG_DATA_HOME=""), mock.patch.object(sys, "platform", "linux")):
            p.start(); self.addCleanup(p.stop)
        self.at = self.home + "/Projects/one"
        os.makedirs(self.at)
        self.files = self.home + "/.local/share/Trash/files/"
        self.info = self.home + "/.local/share/Trash/info/"
    def put(self, name, words="words"):
        path = os.path.join(self.at, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(words)
        return path
    def read(self, path):
        with open(path) as f:
            return f.read()
    def no(self, says, what, *a):
        with self.assertRaises(disk.Refused) as e:
            what(*a)
        self.assertIn(says, str(e.exception))

class Make(Disk):
    def test_make(self):
        self.assertEqual(disk.make(self.at, "docs/a.md", "file"), "docs/a.md")
        self.assertEqual(disk.make(self.at, "docs/more/", "folder"), "docs/more")
        self.assertEqual(disk.look(self.at + "/docs"), [(True, "more"), (False, "a.md")])
    def test_no(self):
        self.put("a")
        for name, kind in (("../x", "file"), ("/x", "file"), ("~x", "file"), ("a//b", "file"), (".", "folder"), ("x/", "file"), (".git/x", "file"), ("a", "file"), ("a", "folder"), ("a/b", "file")):
            self.assertRaises(disk.Refused, disk.make, self.at, name, kind)
        self.assertEqual(self.read(self.at + "/a"), "words"); self.assertEqual(os.listdir(self.at), ["a"])
        self.no("not there any more", disk.make, self.at + "/gone", "x", "file")
        self.assertFalse(os.path.exists(self.at + "/gone"))

class Rename(Disk):
    def test_and_back(self):
        for path in (self.put("a"), os.path.dirname(self.put("docs/x"))):
            back = disk.rename(path, "b")
            self.assertEqual(back, (self.at + "/b", path)); self.assertFalse(os.path.exists(path))
            disk.put_back(*back)
            self.assertTrue(os.path.exists(path)); self.assertFalse(os.path.exists(self.at + "/b"))
    def test_never_over_something(self):
        a, b = self.put("a", "mine"), self.put("b", "yours")
        os.mkdir(self.at + "/empty"); os.mkdir(self.at + "/other"); os.symlink("nowhere", self.at + "/broken")
        for taken in ("b", "empty", "broken"):
            self.no("already something", disk.rename, a, taken)
        self.no("already something", disk.rename, self.at + "/other", "empty")
        self.assertEqual((self.read(a), self.read(b)), ("mine", "yours"))
        back = disk.rename(a, "c")
        self.put("a", "new")
        self.no("already something", disk.put_back, *back)
        self.assertEqual((self.read(a), self.read(self.at + "/c")), ("new", "mine"))
    def test_came_at_the_last_moment(self):
        """Nothing looks first and moves later: the move itself must refuse."""
        a, b = self.put("a", "mine"), self.put("b", "yours")
        with mock.patch.object(os.path, "exists", return_value=False), mock.patch.object(os.path, "lexists", return_value=False):
            self.assertRaises(FileExistsError, disk.move, a, b)
            self.assertRaises(FileExistsError, disk.move_plainly, a, b)
        self.assertEqual((self.read(a), self.read(b)), ("mine", "yours"))
    def test_capitals_only(self):
        for path in (self.put("readme"), os.path.dirname(self.put("docs/x"))):
            name = os.path.basename(path)
            for move in (disk.move, disk.move_plainly):
                with mock.patch.object(disk, "move", move if move == disk.move else lambda a, b: os.rename(a, b) if disk.only_letters(a, b) else move(a, b)):
                    back = disk.rename(path, name.upper())
                    self.assertIn(name.upper(), os.listdir(self.at)); self.assertNotIn(name, os.listdir(self.at))
                    disk.put_back(*back)
                    self.assertIn(name, os.listdir(self.at))
    def test_two_names_of_one_file(self):
        a = self.put("a"); os.link(a, self.at + "/b")
        self.no("already something", disk.rename, a, "b")
        self.assertEqual(sorted(os.listdir(self.at)), ["a", "b"])
        with mock.patch.object(disk, "same", return_value=True), mock.patch.object(os, "listdir", return_value=["a", "A"]):      # a and A, on a disk that keeps them apart
            self.assertFalse(disk.only_letters(a, self.at + "/A"))
    def test_names(self):
        a = self.put("a")
        for name in ("", ".", "..", "x/y", "/x", ".git", ".GIT"):
            self.assertRaises(disk.Refused, disk.rename, a, name)
        self.no("too long", disk.rename, a, "x" * 300)
        for name in ODD:
            back = disk.rename(a, name)
            self.assertEqual(os.listdir(self.at), [disk.clean(name).strip()]); disk.put_back(*back)
            odd = self.put(name)
            back = disk.rename(odd, "plain")
            disk.put_back(*back); self.assertTrue(os.path.lexists(odd)); os.unlink(odd)
    def test_link(self):
        self.put("docs/x"); os.symlink("docs", self.at + "/link")
        for move in (disk.move, disk.move_plainly):
            with mock.patch.object(disk, "move", move):
                back = disk.rename(self.at + "/link", "other")
                self.assertEqual(os.readlink(self.at + "/other"), "docs"); self.assertTrue(os.path.exists(self.at + "/docs/x"))
                disk.put_back(*back)
    def test_gone_and_protected(self):
        self.no("not there any more", disk.rename, self.at + "/gone", "x")
        self.no("not there any more", disk.rename, self.at + "/no/such", "x")
        self.no("not there any more", disk.trash, self.at + "/gone")
        a = self.put("shut/a"); os.chmod(self.at + "/shut", 0o500); self.addCleanup(os.chmod, self.at + "/shut", 0o700)
        self.no("no permission", disk.rename, a, "b"); self.no("no permission", disk.trash, a)
        self.assertTrue(os.path.exists(a))
        self.assertEqual(os.listdir(self.info) if os.path.exists(self.info) else [], [])
    def test_other_disks(self):
        """A disk that knows no safe move, as /mnt/d in WSL, and one that has no second names either."""
        a, b, d = self.put("a"), self.put("b"), os.path.dirname(self.put("docs/x"))
        disk.move_plainly(a, self.at + "/c"); disk.move_plainly(d, self.at + "/e")
        self.assertEqual(sorted(os.listdir(self.at)), ["b", "c", "e"])
        self.assertRaises(FileExistsError, disk.move_plainly, self.at + "/e", b)
        with mock.patch.object(os, "link", side_effect=OSError(errno.EPERM, "no")):
            self.assertRaises(FileExistsError, disk.move_plainly, b, self.at + "/c")
            disk.move_plainly(b, self.at + "/z"); disk.move_plainly(self.at + "/z", b)
            with mock.patch.object(os, "rename", side_effect=OSError(errno.EIO, "no")):      # it fails: our empty file goes again
                self.assertRaises(OSError, disk.move_plainly, b, self.at + "/z")
        self.assertEqual(sorted(os.listdir(self.at)), ["b", "c", "e"]); self.assertEqual(self.read(b), "words")
        real = os.rename                                   # a Windows disk: no folder takes the place of another
        def windows(x, y):
            if os.path.lexists(y): raise OSError(errno.EACCES, "no")
            real(x, y)
        with mock.patch.object(os, "rename", windows):
            disk.move_plainly(self.at + "/e", self.at + "/f")
        self.assertEqual(sorted(os.listdir(self.at)), ["b", "c", "f"])

class Refuse(Disk):
    def test_refused(self):
        for d in ("Library", "Documents", "projects2", ".ssh", "Projects/one/.git/hooks"):
            os.makedirs(f"{self.home}/{d}", exist_ok=True)
        for path in ("/", "/usr", self.home, os.path.dirname(self.home), self.home + "/Projects", self.home + "/Library", self.home + "/Documents", self.home + "/.ssh",
                     self.at + "/.git", self.at + "/.git/hooks", self.at + "/../../Library"):
            self.assertTrue(disk.refusal(path), path)
            self.assertRaises(disk.Refused, disk.rename, path, "x"); self.assertRaises(disk.Refused, disk.trash, path)
            self.assertTrue(os.path.exists(path), path)
        for path in (self.home + "/projects2", self.at, self.put("Library")):
            self.assertEqual(disk.refusal(path), "", path)
    def test_through_a_link(self):
        """A link to your home may go. What you reach through it is refused as if you came the straight way."""
        os.symlink(self.home, self.at + "/link"); os.makedirs(self.home + "/Library")
        self.assertTrue(disk.refusal(self.at + "/link/Library"))
        disk.trash(self.at + "/link")
        self.assertTrue(os.path.isdir(self.at)); self.assertFalse(os.path.lexists(self.at + "/link"))
    def test_home_is_a_link(self):
        os.symlink(self.home, self.at + "/way")
        with mock.patch.dict(os.environ, HOME=self.at + "/way"):
            for path in (self.home, self.at + "/way", self.home + "/Projects"):
                self.assertTrue(disk.refusal(path), path)

class Count(Disk):
    def test_inside(self):
        self.assertEqual(disk.inside(self.at), (0, True, False))
        self.put("a"); self.put("docs/x"); os.symlink(self.home, self.at + "/link")
        self.assertEqual(disk.inside(self.at), (4, True, False))
        self.put("docs/deep/.git/config")
        self.assertEqual(disk.inside(self.at), (6, True, True))      # .git counts as one
        self.assertEqual(disk.inside(self.at + "/link"), (0, True, False)); self.assertEqual(disk.inside(self.at + "/a"), (0, True, False))
        with mock.patch.object(disk, "MANY", 2):
            self.assertEqual(disk.inside(self.at)[:2], (2, False))
    def test_look(self):
        self.put(".git/x"); self.put("b"); self.put("Docs/x"); os.symlink("round", self.at + "/round")
        self.assertEqual(disk.look(self.at), [(True, "Docs"), (False, "b"), (False, "round")])

class LinuxTrash(Disk):
    def test_and_back(self):
        os.symlink("docs", self.at + "/link")
        for path in [self.put("a.txt"), os.path.dirname(self.put("docs/x")), self.at + "/link"] + [self.put(n) for n in ODD]:
            back = disk.trash(path)
            self.assertFalse(os.path.lexists(path)); self.assertTrue(os.path.lexists(back[0]))
            with open(back[2]) as f:
                head, where, day = f.read().splitlines()
            self.assertEqual((head, urllib.parse.unquote(where[5:])), ("[Trash Info]", path)); self.assertRegex(day, r"^DeletionDate=\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")
            self.assertEqual(os.path.basename(back[2]), os.path.basename(back[0]) + ".trashinfo")
            disk.put_back(*back)
            self.assertTrue(os.path.lexists(path)); self.assertEqual((os.listdir(self.files), os.listdir(self.info)), ([], []))
        self.assertEqual(stat.S_IMODE(os.stat(self.files + "..").st_mode), 0o700)
    def test_same_name_again(self):
        for n in range(3):
            disk.trash(self.put("a.txt", str(n)))
        self.assertEqual({n: self.read(self.files + n) for n in os.listdir(self.files)}, {"a.txt": "0", "a 2.txt": "1", "a 3.txt": "2"})
        os.unlink(self.info + "a.txt.trashinfo")           # a thing without its note must not be written over
        disk.trash(self.put("a.txt", "3"))
        self.assertEqual(self.read(self.files + "a.txt"), "0"); self.assertEqual(self.read(self.files + "a 4.txt"), "3")
        self.assertFalse(os.path.exists(self.info + "a.txt.trashinfo"))
    def test_long_name(self):
        path = self.put("é" * 120 + ".txt")
        back = disk.trash(path); disk.put_back(*back)
        self.assertTrue(os.path.exists(path))
    def test_back_never_over_something(self):
        path = self.put("a", "old"); back = disk.trash(path); self.put("a", "new")
        self.no("already something", disk.put_back, *back)
        self.assertEqual((self.read(path), self.read(back[0])), ("new", "old")); self.assertTrue(os.path.exists(back[2]))
        os.unlink(path); os.rmdir(self.at)
        self.no("folder it was in is gone", disk.put_back, *back)
    def test_own_place(self):
        with mock.patch.dict(os.environ, XDG_DATA_HOME=self.home + "/data"):
            self.assertTrue(disk.trash(self.put("a"))[0].startswith(self.home + "/data/Trash/files/"))
    def other_disk(self):
        """As if Projects were another disk: nothing can be moved between it and the rest."""
        top, real = self.home + "/Projects", disk.move
        def move(a, b):
            if a.startswith(top + "/") != b.startswith(top + "/"): raise OSError(errno.EXDEV, "other disk")
            real(a, b)
        for p in (mock.patch.object(disk, "move", move), mock.patch.object(disk, "top_of", lambda _: top)):
            p.start(); self.addCleanup(p.stop)
        return top, "%s/.Trash-%d" % (top, os.getuid())
    def test_other_disk(self):
        top, there = self.other_disk()
        path = self.put("a b"); back = disk.trash(path)
        self.assertEqual(back[0], there + "/files/a b"); self.assertIn("\nPath=one/a%20b\n", self.read(back[2])); self.assertEqual(os.listdir(self.info), [])
        disk.put_back(*back); self.assertTrue(os.path.exists(path))
        os.mkdir(top + "/.Trash"); os.chmod(top + "/.Trash", 0o1777)      # one for everyone, made by the system
        self.assertEqual(disk.trash(path)[0], "%s/.Trash/%d/files/a b" % (top, os.getuid()))
    def test_other_disk_not_safe(self):
        top, there = self.other_disk()
        os.mkdir(self.home + "/else"); os.symlink(self.home + "/else", there)      # a trap: a link to elsewhere
        path = self.put("a")
        self.no("was not deleted", disk.trash, path)
        self.assertTrue(os.path.exists(path)); self.assertEqual(os.listdir(self.home + "/else"), [])

class MacTrash(Disk):
    def test_answers(self):
        """What is made of the Mac's answer, without asking it."""
        path = self.put("-a \"b\"\n")
        def said(out, code=0):
            return mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], code, out.encode()))
        with mock.patch.object(sys, "platform", "darwin"):
            with said('[true,"/x/.Trash/a 2"]') as run:
                self.assertEqual(disk.trash(path), ("/x/.Trash/a 2", path))
                self.assertEqual(run.call_args[0][0][-1], path); self.assertNotIn(path, disk.MAC)
            with said('[false,"No Trash\\u001b here."]'):
                self.no("Nothing was deleted. No Trash  here.", disk.trash, path)
            with said("", -11):
                self.no("gave no answer", disk.trash, path)
    @unittest.skipUnless(sys.platform == "darwin", "a Mac's Trash")
    def test_real(self):
        """The real Trash, once, with a link: it goes itself, and not the folder it points to."""
        self.put("docs/x"); path = self.at + "/leet-test é '\"🙂 %d" % os.getpid(); os.symlink("docs", path)
        now, was = disk.mac_trash(path)
        try:
            self.assertFalse(os.path.lexists(path)); self.assertTrue(os.path.exists(self.at + "/docs/x")); self.assertIn("leet-test", now)
        finally:
            disk.put_back(now, was)
        self.assertEqual(os.readlink(path), "docs"); self.assertFalse(os.path.lexists(now))

class Pages(unittest.TestCase):
    """leet projects, clicked and typed in a pretend terminal. It takes itself for Linux, so its Trash is in the pretend home."""
    RUN = "import sys; sys.path.insert(0, sys.argv.pop(1)); sys.platform = 'linux'; sys.argv = ['blocks.py', 'projects']; import blocks; blocks.main()"
    def page(self, w=100, h=28, touch=False):
        home = probe.Home(settings="theme steel\nlook steel-dark\nmotion off\n"); h_ = home.__enter__(); self.addCleanup(home.__exit__)
        one = h_.at + "/Projects/one"
        os.makedirs(one + "/docs"); subprocess.run(["git", "init", "-q", one], env=h_.env)
        h_.put("Projects/one/notes.md", "words"); h_.put("Projects/one/docs/x", "")
        env = {**h_.env, **({"LEET_TOUCH": "1"} if touch else {})}; env.pop("XDG_DATA_HOME", None)
        t = probe.Terminal([probe.PY, "-c", self.RUN, probe.BLOCKS], env, w, h, one); self.addCleanup(t.close)
        self.t, self.one = t, one
        self.click("+ New", "one")
        self.see("notes.md")
        return t, one
    def text(self):
        return "\n".join(self.t.rows())
    def see(self, words, there=True):
        self.assertTrue(self.t.until(lambda: (words in self.text()) == there), (words, there, self.text()))
    def click(self, words, row=""):
        """Click these words, in the line that also has row in it."""
        def find():
            return next(((r.find(words), y) for y, r in enumerate(self.t.rows()) if words in r and row in r), None)
        at = self.t.until(find)
        self.assertTrue(at, (words, row, self.text()))
        probe.click(self.t, at[0] + 1, at[1])
    def test_rename(self):
        t, one = self.page()
        self.click("Rename", "notes.md"); self.see("New name for notes.md")
        t.send(b"\x15" + "-é it's.md".encode() + b"\r"); self.see("Renamed to -é it's.md")
        self.assertEqual(sorted(os.listdir(one)), ["-é it's.md", ".git", "docs"])
        self.click("Undo rename"); self.see("Put back: notes.md"); self.see("Undo", False)
        with open(one + "/notes.md") as f:
            self.assertEqual(f.read(), "words")
        self.click("Rename", "notes.md"); self.see("New name for"); t.send(b"\x15docs\r"); self.see("already something called docs")
        self.assertTrue(os.path.exists(one + "/notes.md"))
        self.click("Rename", "notes.md"); self.see("New name for"); t.send(b"\x1b"); self.see("New name for", False)
        self.assertTrue(os.path.exists(one + "/notes.md"))
    def test_delete(self):
        t, one = self.page()
        self.click("Delete", "docs"); self.see("Delete the folder docs and the one thing in it?"); self.see("Trash")
        self.click("Keep it"); self.see("Keep it", False); self.assertTrue(os.path.exists(one + "/docs/x"))
        self.click("Delete", "docs"); self.click("Move it to the Trash"); self.see("In the Trash: docs")
        self.assertFalse(os.path.exists(one + "/docs"))
        self.click("Undo delete"); self.see("Put back: docs"); self.assertTrue(os.path.exists(one + "/docs/x"))
        self.click("Delete", "notes.md"); self.see("Move it"); os.unlink(one + "/notes.md")
        self.click("Move it"); self.see("notes.md is not there any more"); self.assertIsNone(t.p.poll())
    def test_project_and_places(self):
        """A project says what happens to its chats. Projects itself stays. Undo while you are in the renamed folder goes with it."""
        t, one = self.page()
        self.click("↑ Up"); self.see("In  ~/Projects ")
        self.click("Delete", "one"); self.see("There is a project here"); self.click("Keep it")
        self.click("Rename", "one"); self.see("New name for"); t.send(b"\x15two\r"); self.see("There is a project here"); self.click("Rename it"); self.see("Renamed to two")
        self.click("▸ two"); self.see("~/Projects/two"); self.click("Undo rename"); self.see("~/Projects/one"); self.assertTrue(os.path.exists(one + "/notes.md"))
        self.click("↑ Up"); self.see("In  ~/Projects "); self.click("↑ Up"); self.see("In  ~ ")
        self.click("Delete", "Projects"); self.see("need the folder Projects"); self.assertTrue(os.path.exists(one))
    def test_make_and_leave(self):
        t, one = self.page()
        self.click("+ New file"); self.see("Name of the new file in one"); t.send(b"docs/new.md\r"); self.see("Made the file docs/new.md")
        self.assertTrue(os.path.exists(one + "/docs/new.md"))
        for leave in (b"\x1b", b"q", None):
            t.send(leave) if leave else self.click("‹ Projects")
            self.see("Your projects."); self.click("+ New", "one"); self.see("notes.md")
        self.click("Close"); self.assertTrue(t.until(lambda: t.p.poll() is not None))
    def test_folder_goes_away(self):
        t, one = self.page()
        self.click("▸ docs"); self.see("one/docs"); shutil.rmtree(one)
        self.click("+ New file"); self.see("Name of"); t.send(b"x\r"); self.see("In  ~/Projects "); self.assertIsNone(t.p.poll()); self.assertFalse(os.path.exists(one))
    def test_narrow_and_touch(self):
        for w, h, touch in ((40, 20, False), (40, 40, False), (40, 30, True), (26, 24, False), (26, 40, True)):
            with self.subTest(w=w, h=h, touch=touch):
                self.page_small(w, h, touch)
    def page_small(self, w, h, touch):
        t, one = self.page(w, h, touch)
        long = one + "/" + "a very long name " * 6 + "\x1b[31m\n🙂.md"
        with open(long, "w"): pass
        self.click("▸ docs"); self.see("one/docs"); self.click("↑ Up"); self.see("a ver"); self.see("notes.md")
        self.assertEqual([r for r in t.rows() if len(r) > w], [])
        y = next(y for y, r in enumerate(t.rows()) if "a ver" in r)
        y += "Delete" not in t.rows()[y]
        probe.click(t, t.rows()[y].find("Delete") + 1, y); self.see("Move it"); self.click("Move it"); self.see("In the Trash: a ver")
        self.assertEqual(sum("a ver" in r for r in t.rows()), 1, self.text())      # only that message
        self.assertFalse(os.path.exists(long)); self.assertTrue(os.path.exists(one + "/notes.md"))
        self.click("↑ Up"); self.click("↑ Up"); self.see("Projects")
        y = next(y for y, r in enumerate(t.rows()) if "▸ Projects" in r); y += "Rename" not in t.rows()[y]
        probe.click(t, t.rows()[y].find("Rename") + 1, y); self.see("programs"); self.click("OK"); self.see("programs", False)      # too long for one line, so it is a question

if __name__ == "__main__":
    unittest.main()
