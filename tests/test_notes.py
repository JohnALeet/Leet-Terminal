"""notes.py: what you wrote must never be lost, also not between two computers."""
import importlib.util, json, os, queue, shutil, subprocess, sys, threading, time, unittest
from unittest import mock
import common, probe

class Markdown(unittest.TestCase):
    def test_markdown_checkbox(self):
        from note_markdown import render
        rows = render("- [ ] **one**\n- [x] two", 20)
        self.assertEqual([("".join(s for s, style in line), box, src) for line, box, src in rows], [("□ one", 0, 0), ("■ two", 1, 1)])

class Editing(unittest.TestCase):
    def test_editor_continues_list(self):
        from note_editor import Editor
        ed = Editor("- [x] done"); ed.key("enter", 30, 5)
        self.assertEqual(ed.text(), "- [x] done\n- [ ] ")
        ed.key("ctrl-z", 30, 5); self.assertEqual(ed.text(), "- [x] done")

class Notes(unittest.TestCase):
    def setUp(self):
        h = probe.Home(); self.home = h.__enter__().at; self.addCleanup(h.__exit__)
        env = mock.patch.dict(os.environ, HOME=self.home); env.start(); self.addCleanup(env.stop)
    def computer(self, name, old=False, **notes):
        path = common.SRC + "/blocks/notes.py"
        if old:
            path = self.home + "/old-notes.py"
            if not os.path.exists(path):
                r = subprocess.run(["git", "show", "4ed1aa0:src/blocks/notes.py"], cwd=common.SRC, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                if r.returncode: self.skipTest("the older version is not in this copy")
                code = r.stdout
                with open(path, "wb") as f: f.write(code)
        with mock.patch.dict(os.environ, NOTES_DIR=f"{self.home}/{name}/Notes", NOTES_STATE=f"{self.home}/{name}/state"):
            s = importlib.util.spec_from_file_location("notes_" + name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
        os.makedirs(m.ROOT)
        for n, words in notes.items(): m.write(n + ".md", words)
        return m
    def exchange(self, hub, peer, serve=None):
        """As over ssh. Returns what stopped it, if anything did."""
        to_peer, to_hub, bad = queue.Queue(), queue.Queue(), []
        def side(f, get, put, other):
            try: f(get, put)
            except (OSError, ValueError) as e: bad.append(e); other.put("")
        t = threading.Thread(target=side, args=(peer.peer, to_peer.get, to_hub.put, to_hub)); t.start(); side(serve or hub.hub, to_hub.get, to_peer.put, to_peer); t.join()
        return bad
    def both(self):
        a, b = self.computer("a", One="1", Two="2"), self.computer("b"); self.assertEqual(self.exchange(a, b), []); self.assertEqual(sorted(b.paths()), ["One.md", "Two.md"])
        return a, b

    def pairs(self):
        for old in ("neither", "hub", "peer"):
            for who in ("hub", "peer"):
                for n in range(3):
                    key = f"{old}-{who}-{n}"
                    a, b = self.computer(key + "a", old == "hub"), self.computer(key + "b", old == "peer")
                    for i in range(n): a.write(f"Work/{i}.md", str(i))
                    self.assertEqual(self.exchange(a, b), [])
                    yield old, who, n, a, b, a if who == "hub" else b

    def test_exchange(self):
        a, b = self.both(); b.write("One.md", "1b"); b.remove("Two.md"); a.write("Three.md", "3")
        self.assertEqual(self.exchange(a, b), [])
        for m in (a, b): self.assertEqual((sorted(m.paths()), m.read("One.md")), (["One.md", "Three.md"], "1b"))
    def test_lost_folder(self):
        """The main computer's folder is gone: the other keeps its notes, and the next exchange brings them back."""
        a, b = self.both(); os.rename(a.ROOT, a.ROOT + "-away")
        self.exchange(a, b); self.assertEqual(sorted(b.paths()), ["One.md", "Two.md"])
        self.exchange(a, b); self.assertEqual(sorted(a.paths()), ["One.md", "Two.md"])
    def test_recreated_folder(self):
        for old, who, n, a, b, m in self.pairs():
            with self.subTest(old=old, lost=who, n=n):
                words = {p: m.read(p) for p in m.paths()}
                os.rename(m.ROOT, m.ROOT + "-away"); m.sections(); m.write("New.md", "new")
                bad = self.exchange(a, b)
                if old == "peer" and who == "hub":         # this peer cannot resend
                    self.assertTrue(bad); self.assertEqual({p: b.read(p) for p in b.paths()}, words); self.assertEqual(a.read("New.md"), "new")
                else:
                    self.assertEqual(bad, []); words["New.md"] = "new"
                    for side in (a, b): self.assertEqual({p: side.read(p) for p in side.paths()}, words)

    def test_recreated_name(self):
        for old, who, n, a, b, m in self.pairs():
            if n != 1: continue
            with self.subTest(old=old, lost=who):
                other = b if who == "hub" else a
                p = "Work/0.md"; os.rename(m.ROOT, m.ROOT + "-away")
                m.write(p, "new" if who == "peer" else "0")
                if who == "hub": other.write(p, "edit")
                texts = {m.read(p), other.read(p)}; bad = self.exchange(a, b)
                if who == "hub" and old == "peer": self.assertTrue(bad)
                else:
                    self.assertEqual(bad, [])
                    for side in (a, b): self.assertEqual({side.read(q) for q in side.paths()}, texts)

    def test_folder_changed_at_snapshot(self):
        for who in ("hub", "peer"):
            a, b = self.computer(who + "a", One="1"), self.computer(who + "b")
            self.assertEqual(self.exchange(a, b), []); m = a if who == "hub" else b
            if who == "hub": b.remove("One.md")
            snapshot = m.snapshot
            def replace():
                os.rename(m.ROOT, m.ROOT + "-away"); m.sections(); m.snapshot = snapshot
                if who == "hub": m.write("One.md", "1")
                return snapshot()
            with mock.patch.object(m, "snapshot", replace): self.assertTrue(self.exchange(a, b))
            self.assertEqual(a.read("One.md"), "1"); self.assertEqual(self.exchange(a, b), []); self.assertEqual(b.read("One.md"), "1")

    def test_remembered_folder(self):
        a, b = self.both()
        for m, name, key in ((a, "notes-root.json", "last"), (b, "last-exchange.json", "root")):
            with open(m.STATE + "/" + name) as f: self.assertEqual(json.load(f)[key], m.folder_id())
            self.assertEqual(sorted(os.listdir(m.ROOT)), ["One.md", "Two.md"])

    def test_reused_number(self):
        """Linux gives a new folder the number of the one just removed."""
        for lost in (0, 1):
            pair = [self.computer(f"{x}{lost}", **{"One": "1", "Two": "2"} if x == "a" else {}) for x in "ab"]; m = pair[lost]
            self.assertEqual(self.exchange(*pair), []); time.sleep(1.1); shutil.rmtree(m.ROOT); m.write("New.md", "new")
            self.assertEqual(self.exchange(*pair), [])
            for x in pair: self.assertEqual(sorted(x.paths()), ["New.md", "One.md", "Two.md"])

    def test_first_hub_resend(self):
        a, b = self.both(); os.rename(a.ROOT, a.ROOT + "-away"); a.write("New.md", "new")
        if os.path.isdir(a.STATE): shutil.rmtree(a.STATE)  # upgrade: no remembered folder yet
        self.assertEqual(self.exchange(a, b), [])
        for m in (a, b): self.assertEqual(sorted(m.paths()), ["New.md", "One.md", "Two.md"])

    def test_resend_from_each_peer(self):
        a, b = self.both(); c = self.computer("c"); self.assertEqual(self.exchange(a, c), [])
        os.rename(a.ROOT, a.ROOT + "-away"); a.sections(); b.remove("One.md")
        for peer in (b, c, b): self.assertEqual(self.exchange(a, peer), [])
        for m in (a, b, c): self.assertEqual(sorted(m.paths()), ["One.md", "Two.md"])

    def test_old_peer_after_recovery(self):
        a, b = self.both(); c = self.computer("c", old=True); self.assertEqual(self.exchange(a, c), [])
        os.rename(a.ROOT, a.ROOT + "-away"); b.remove("One.md"); self.assertEqual(self.exchange(a, b), [])
        self.assertTrue(self.exchange(a, c)); self.assertEqual(c.read("One.md"), "1")

    def test_sync_lost_single_note(self):
        a, b = self.computer("a", One="1"), self.computer("b")
        self.assertEqual(self.exchange(a, b), []); os.rename(a.ROOT, a.ROOT + "-away")
        with open(self.home + "/.config/ghostty/notes-computers", "w") as f:
            f.write("b\n")
        with mock.patch.object(a, "talk", lambda cmd, side: not self.exchange(a, b, side)):
            self.assertEqual(a.sync(), {"b": True}); self.assertEqual(b.paths(), ["One.md"])
            self.assertEqual(a.sync(), {"b": True}); self.assertEqual(a.read("One.md"), "1")

    def test_delete_the_last_note(self):
        a, b = self.computer("a", One="1"), self.computer("b")
        a.set_default("never"); self.assertEqual(self.exchange(a, b), []); a.remove("One.md")
        for _ in range(2):
            self.assertEqual(self.exchange(a, b), []); self.assertEqual([a.paths(), b.paths()], [[], []])
        self.assertEqual(b.read(b.DEFAULT), "never\n")

    def test_old_exchange(self):
        a, b = self.computer("a", One="1"), self.computer("b")
        reply = []; a.hub(lambda: '{"changes": {"One.md": [null, "edit", 5]}, "name": "old"}', reply.append)
        self.assertEqual(len(reply), 1); self.assertEqual(json.loads(reply[0])["files"]["One (from old).md"], ["edit", 5])
        request = []; b.peer(lambda: json.dumps({"files": a.snapshot()}), request.append)
        self.assertEqual(len(request), 1); self.assertEqual(json.loads(request[0])["changes"], {}); self.assertEqual(b.read("One.md"), "1")

    def test_old_hub_empty_reply(self):
        a, b = self.computer("a", One="1"), self.computer("b")
        self.assertEqual(self.exchange(a, b), [])
        with self.assertRaises(ValueError):
            b.peer(lambda: '{"files": {}}', lambda s: None)
        self.assertEqual(b.read("One.md"), "1")
        self.assertEqual(self.exchange(a, b), [])

    @unittest.skipIf(os.geteuid() == 0, "root can read everything")
    def test_unreadable(self):
        for who in (0, 1):
            a, b = self.both(); os.chmod((a, b)[who].ROOT + "/One.md", 0)
            self.assertTrue(self.exchange(a, b)); self.assertEqual([sorted(m.paths()) for m in (a, b)], [["One.md", "Two.md"]] * 2); shutil.rmtree(self.home)
    @unittest.skipIf(os.geteuid() == 0, "root can read everything")
    def test_unsearchable_section(self):
        for old, who, n, a, b, m in self.pairs():
            if who == old: continue                        # the old program hides this error
            with self.subTest(old=old, unreadable=who, n=n):
                folder = m.ROOT + "/Work"; os.makedirs(folder, exist_ok=True)
                os.symlink("gone", folder + "/link.md"); self.assertEqual(len(m.paths()), n); os.unlink(folder + "/link.md")
                os.chmod(folder, 0o444 if n else 0)        # list names but cannot stat them, or cannot list at all
                try:
                    self.assertRaises(PermissionError, m.paths); self.assertTrue(self.exchange(a, b))
                finally: os.chmod(folder, 0o755)
                for side in (a, b): self.assertEqual(sorted(side.read(p) for p in side.paths()), [str(i) for i in range(n)])

    def test_changed_during_exchange(self):
        for old, who, n, a, b, local in self.pairs():
            if who == old: continue
            with self.subTest(old=old, changed=who, n=n):
                p, other = "Work/0.md", b if who == "hub" else a
                if n == 2: other.remove(p)                 # two: remove, one: overwrite, zero: create
                else: other.write(p, "remote")
                if who == "peer" and n == 1: local.write(p, "draft")
                late = "0" if who == "peer" and n == 1 else "late"
                snapshot = local.snapshot
                def edit():
                    mine = snapshot(); local.snapshot = snapshot; local.write(p, late); return mine
                with mock.patch.object(local, "snapshot", edit): self.exchange(a, b)
                self.assertEqual(local.read(p), late); self.assertEqual(self.exchange(a, b), [])
                for m in (a, b):
                    texts = {m.read(q) for q in m.paths()}; self.assertIn(late, texts)
                    if n != 2: self.assertIn("remote", texts)
                    if who == "peer" and n == 1: self.assertIn("draft", texts)

    def test_new_note_at_rename_destination(self):
        a, b = self.both(); os.rename(a.ROOT + "/One.md", a.ROOT + "/ONE.md"); a.write("ONE.md", "remote")
        snapshot = b.snapshot
        def replace():
            mine = snapshot(); b.remove("One.md"); b.write("ONE.md", "1"); return mine
        with mock.patch.object(b, "snapshot", replace): self.assertEqual(self.exchange(a, b), [])
        self.assertEqual(b.read("ONE.md"), "1"); self.assertEqual(self.exchange(a, b), [])
        for m in (a, b): self.assertEqual({m.read(p) for p in m.paths()}, {"1", "2", "remote"})

    def test_new_conflict_name_taken(self):
        a, b = self.both(); p = "One.md"; a.write(p, "here"); b.write(p, "there")
        free = a.free
        def take(*args):
            q = free(*args); a.write(q, "late"); return q
        with mock.patch.object(a, "free", take): self.exchange(a, b)
        self.assertEqual(self.exchange(a, b), [])
        for m in (a, b): self.assertEqual({m.read(q) for q in m.paths()}, {"here", "there", "late", "2"})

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
