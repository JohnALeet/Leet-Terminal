"""Chat marks and pane alerts share no failure state."""
import json, os, tempfile, threading, unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest import mock
import common

class States(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory(); self.addCleanup(home.cleanup)
        self.home, self.marks = home.name, Path(home.name, "agents.json")
        env = mock.patch.dict(os.environ, HOME=self.home); env.start(); self.addCleanup(env.stop)
        import states
        patch = mock.patch.multiple(states, KEEP=str(self.marks), DIR=self.home + "/state/", TOLD=self.home + "/told/")
        patch.start(); self.addCleanup(patch.stop)

    def test_mark_waits_for_other_writer_before_pruning(self):
        import base, states
        now = 2000000
        self.marks.write_text(json.dumps({"old": {"seen": now - 14 * 86400}, "second": {"seen": now - 1, "answered": 7}}))
        self.marks.chmod(0o640)
        waiting, lock = threading.Event(), base.locked
        def enter(path):
            self.assertEqual(path, states.KEEP + ".lock")
            waiting.set(); return lock(path)
        with ThreadPoolExecutor(1) as pool, mock.patch.object(states.time, "time", return_value=now):
            with base.edit_records(states.KEEP, lambda v: isinstance(v, dict)) as first, mock.patch.object(base, "locked", enter):
                second = pool.submit(states.see, ["second"])
                second.add_done_callback(lambda _: waiting.set())  # an unlocked writer can finish too soon
                self.assertTrue(waiting.wait(10), "the second writer did not start")
                first["first"] = {"seen": now, "answered": now}
            second.result()
        self.assertEqual(json.loads(self.marks.read_bytes()), {"first": {"seen": now, "answered": now}, "second": {"seen": now, "answered": 7}})
        self.assertEqual(os.stat(states.KEEP).st_mode & 0o777, 0o640)

    def test_bad_marks_do_not_stop_send_or_pane_alerts(self):
        import agents, states
        chat = dict(id="mine", pid=os.getpid(), parent="", kind="chat", state=agents.REST, tty="test")
        for bad in ('{ "mine":', '[]', '{"mine": [2]}', '{"mine": {"seen": 3, "answered": "no"}}'):
            with self.subTest(bad=bad), mock.patch.object(agents, "ghostty", return_value=True) as send:
                self.marks.write_text(bad)
                with states.pane("test") as pane:
                    pane.update(pid=os.getpid(), state="done", seen=False)
                self.assertEqual(len(states.waiting()), 1)
                self.assertEqual(agents.tell(chat, "yes"), "Sent")
                send.assert_called_once(); self.assertEqual(states.waiting(), [])
                self.assertTrue(states.was_seen("/dev/test"))
                self.assertEqual(self.marks.read_bytes(), bad.encode())

    def test_waiting_chat_still_shows_with_bad_marks(self):
        import agents
        os.mkdir(self.home + "/sessions")
        pid = os.getpid()
        Path(self.home, "sessions/test.json").write_text(json.dumps(dict(pid=pid, sessionId="mine", status="waiting", name="Shop")))
        with mock.patch.object(agents, "CLAUDE", self.home):
            for bad in ('{"mine": []}', '{"mine": {"seen": "yesterday"}}', '{"mine": {"seen": 2, "answered": "no"}}'):
                with self.subTest(bad=bad):
                    self.marks.write_text(bad)
                    chat, = agents.claude({pid: (1, "test", "claude")})
                    self.assertEqual((chat["name"], chat["state"]), ("Shop", agents.WAIT))
                    self.assertEqual(self.marks.read_bytes(), bad.encode())

    def test_check_names_only_damaged_marks(self):
        import check, states
        with mock.patch.object(check.shutil, "which", return_value=None):
            for words in (None, '{"mine":{"seen":42}}', '{', '[]', '{"mine": {"seen": "now"}}'):
                with self.subTest(words=words):
                    if words is not None:
                        self.marks.write_text(words)
                    warnings = [message for level, message, _ in check.ais({}) if level != check.OK]
                    self.assertEqual(any("agents.json" in s for s in warnings), words not in (None, '{"mine":{"seen":42}}'))
                    if words is None:
                        self.assertFalse(self.marks.exists())
                    else:
                        self.assertEqual(self.marks.read_bytes(), words.encode())
            self.assertFalse(os.path.exists(states.KEEP + ".lock"))  # checking needs no writer
