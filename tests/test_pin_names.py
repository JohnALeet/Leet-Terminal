"""Two windows editing their pins or agent names, in a pretend home."""
import json, os, subprocess, threading, unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock
import common, probe

class PinNames(unittest.TestCase):
    def setUp(self):
        home = probe.Home()
        self.h = home.__enter__(); self.addCleanup(home.__exit__, None, None, None)
        self.patch(mock.patch.dict(os.environ, self.h.env))
        import recent, states
        self.pins, self.names = ".config/ghostty/recent-pinned.json", ".config/ghostty/agent-names.json"
        for module, key, path in ((recent, "PINNED", self.pins), (states, "NAMES", self.names), (states, "DIR", "state/"), (recent, "HOME", "")):
            self.patch(mock.patch.object(module, key, self.h.at + "/" + path))
        self.card = dict(ai="Claude", title="One", folder=self.h.at, command="claude --resume 12345678", t=1)

    def patch(self, patch):
        patch.start(); self.addCleanup(patch.stop)

    def pin(self):
        import recent
        return recent.pin("Claude", "One", self.h.at, self.card["command"] + " --fork-session", 1)

    def test_damaged_pins_draw(self):
        import recent
        for words in ("[]", "{", '{"a": 1}'):
            self.h.put(self.pins, words); self.assertEqual(recent.pinned(), {}); self.assertEqual(self.h.read(self.pins), words.encode())

    def test_waiting_writer_reads_latest_file(self):
        import base, recent, states
        # The first window changes the file while the second is waiting for the same lock.
        lock = base.locked
        for file, before, after, edit in (
                (self.pins, {"other": self.card}, {"other": self.card, "12345678": self.card}, self.pin),
                (self.pins, {"other": self.card, "project-one": self.card}, {"other": self.card}, lambda: recent.toggle("project-one")),
                (self.names, {"other": "Second"}, {"other": "Second", "one": "First"}, lambda: states.rename("one", "First"))):
            with self.subTest(file=file, after=after), ThreadPoolExecutor(1) as pool:
                path = self.h.at + "/" + file
                self.h.put(file, "{}", 0o640)
                waiting = threading.Event()
                def enter(p):
                    self.assertEqual(p, path + ".lock"); waiting.set(); return lock(p)
                with lock(path + ".lock"), mock.patch.object(base, "locked", enter):
                    done = pool.submit(edit)
                    self.assertTrue(waiting.wait(1), "writer did not take the file lock")
                    self.h.put(file, json.dumps(before), 0o640)
                    old = os.stat(path)
                done.result()
                self.assertEqual(json.loads(self.h.read(file)), after)
                self.assertNotEqual(old.st_ino, os.stat(path).st_ino)
                self.assertEqual(os.stat(path).st_mode & 0o777, 0o640)

    def test_new_files_and_removals(self):
        import recent, states
        self.assertTrue(self.pin()); self.assertIs(recent.toggle("12345678"), False)
        states.rename("one", "First"); states.rename("one", "")
        for file in (self.pins, self.names):
            self.assertEqual(json.loads(self.h.read(file)), {})
            self.assertEqual(os.stat(self.h.at + "/" + file).st_mode & 0o777, 0o600)

    def test_toggle_finds_projects_and_chats(self):
        import projects, recent, recent_sessions
        row = (1, "Claude", "One", self.h.at, [], self.card["command"])
        with mock.patch.object(recent_sessions, "sessions", return_value=[row]), mock.patch.object(projects, "by_project", return_value=[(self.h.at, row)]):
            for key in (projects.pid(self.h.at), "12345678"):
                self.assertIs(recent.toggle(key), True)
                self.assertEqual(json.loads(self.h.read(self.pins)), {key: self.card})
                self.assertIs(recent.toggle(key), False)

    def test_wrap_name_changes_with_chat_name(self):
        import agents, base, states
        who = dict(chat="one", parent="", ttys=["mocktty"])
        with mock.patch.object(states, "all_", return_value=[dict(tty="mocktty", pid=42)]), mock.patch.object(base, "replace_file", wraps=base.replace_file) as replace:
            agents.rename(who, "First")
            self.assertEqual(json.loads(self.h.read(self.names)), {"one": "First", "wrap-42": "First"})
            self.assertEqual(replace.call_count, 1)

    def test_gone_preserves_damage_and_reports(self):
        import contextlib, io, states
        self.h.put(self.names, "{"); os.mkdir(states.DIR); self.h.put("state/mocktty", "{}")
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            states.gone("mocktty")
        self.assertFalse(os.path.exists(states.DIR + "mocktty")); self.assertEqual(self.h.read(self.names), b"{")
        self.assertIn("agent-names.json", said.getvalue())

    def test_damage_reported_on_resume_and_agents_pages(self):
        import agents, resume, states
        page = resume.Resume.__new__(resume.Resume)
        with mock.patch.object(states, "all_", return_value=[]):
            for file, wrong in ((self.pins, '{"one": {}}'), (self.names, '{"one": 5}')):
                for bad in ("{", "[]", wrong):
                    with self.subTest(file=file, bad=bad):
                        self.h.put(file, bad)
                        if file == self.pins:
                            page.do(("pin", "12345678.jsonl", self.h.at, "One", 1)); said = page.said
                        else:
                            said = agents.rename(dict(chat="one", parent="parent", ttys=[]), "First")
                        self.assertEqual(self.h.read(file), bad.encode())
                        self.assertIn(os.path.basename(file), said)

    def test_damaged_project_unpin_reports_on_cli(self):
        self.h.put(self.pins, "{")
        p = subprocess.run([probe.PY, common.SRC + "/bin/leet", "recent", "pin", "project-one"], cwd=self.h.at, env=self.h.env,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertNotEqual(p.returncode, 0); self.assertIn(b"recent-pinned.json", p.stderr)
        self.assertNotIn(b"Traceback", p.stderr); self.assertEqual(self.h.read(self.pins), b"{")
