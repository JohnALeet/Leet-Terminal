"""Recovery and reporting for the request list in a pretend home."""
import contextlib, datetime, io, json, os, tempfile, unittest
from pathlib import Path
from unittest import mock
import common, wishes

class Wishes(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory(); self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.file, self.backup = self.home / "requests.json", self.home / "requests.json.bak"
        env = mock.patch.dict(os.environ, HOME=home.name); env.start(); self.addCleanup(env.stop)
        patch = mock.patch.object(wishes, "FILE", str(self.file))
        patch.start(); self.addCleanup(patch.stop)

    def test_bad_gone_recovers_valid_backup(self):
        bad = '{ "items": [], "gone": null }\n'
        self.file.write_text(bad)
        self.backup.write_text('{"items": [{"text": "earlier"}]}')  # old lists had no gone
        added = wishes.add("new")
        self.assertEqual(json.loads(self.file.read_bytes()), {"items": [{"text": "earlier"}, added], "gone": []})
        saved, = self.home.glob("requests.json.damaged-*")
        self.assertEqual(saved.read_bytes(), bad.encode())

    def test_wrong_shaped_backup_starts_fresh(self):
        bad = '{ "items": '
        for backup in ([], {"gone": []}, {"items": "x"}, {"items": [], "gone": "x"}):
            with self.subTest(backup=backup):
                self.file.write_text(bad)
                self.backup.write_text(json.dumps(backup))
                added = wishes.add("keep this")
                self.assertEqual(wishes.read(), {"items": [added], "gone": []})
                self.assertTrue(any(f.read_bytes() == bad.encode() for f in self.home.glob("requests.json.damaged-*")))

    def test_only_missing_requests_mean_empty(self):
        self.backup.write_text('{"items":[{"text":"old"}]}')
        self.assertEqual(wishes.open_(), [])
        os.symlink("missing-target", wishes.FILE)
        with self.assertRaises(OSError):
            wishes.open_()
        os.unlink(wishes.FILE); os.mkdir(wishes.FILE)
        with self.assertRaises(OSError):
            wishes.open_()
        os.rmdir(wishes.FILE); self.file.write_text("{")
        with self.assertRaises(ValueError):
            wishes.open_()

    def test_today_still_loads_with_unreadable_requests(self):
        import today
        day = today.Day(datetime.date(2020, 1, 1))
        folder = str(self.home / "shop")
        self.file.write_text("{")
        with mock.patch.multiple(today, HOME=str(self.home), commits=lambda *args: [("h", day.a, "A finished change")]), \
             mock.patch.object(today.projects, "scan", return_value=[]), mock.patch.object(wishes, "project_of", return_value=folder), \
             mock.patch.object(day, "changed", return_value=[("M", "part.py")]):
            day.project(folder); day.read()
        words = " ".join(text for row, _ in today.facts(day, 80) for text, *_ in row)
        self.assertIn("Requests could not be read", words)
        self.assertIn("A finished change", words); self.assertIn("part.py", words)
        self.assertEqual(day.step, ""); self.assertEqual(self.file.read_bytes(), b"{")

    def test_saved_request_survives_failed_count(self):
        out = io.StringIO()
        with mock.patch.object(wishes, "read", side_effect=[wishes.read(), PermissionError()]), contextlib.redirect_stdout(out):
            wishes.main(["ask", "--general", "keep this"])
        self.assertIn("Written down for general", out.getvalue())
        self.assertNotIn("0 open", out.getvalue()); self.assertIn("could not be read", out.getvalue())
        self.assertEqual([i["text"] for i in wishes.open_()], ["keep this"])
