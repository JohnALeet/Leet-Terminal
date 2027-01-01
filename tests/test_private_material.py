"""Only what may leave the project reaches an AI. The helper and new tab are stand-ins."""
import json, os, unittest
from unittest import mock
import common, probe, themes

class PrivateMaterial(unittest.TestCase):
    def setUp(self):
        home = probe.Home()
        self.h = home.__enter__(); self.addCleanup(home.__exit__, None, None, None)
        self.folder = self.h.at + "/Smith_tools"
        os.mkdir(self.folder)
        self.row = (1, "Kiro", "Menu", self.folder, ["Fix the menu"], "kiro-cli chat --resume-id 12345678")
        for patch in (mock.patch.dict(os.environ, HOME=self.h.at), mock.patch.object(themes, "PROJECTS", self.h.at + "/projects.json")):
            patch.start(); self.addCleanup(patch.stop)
        self.settings(["Smith"])

    def settings(self, words):
        self.h.put("projects.json", json.dumps({self.h.at: {"private": words}}))

    def test_handover_rechecks_after_confirmation(self):
        import handover
        with mock.patch.object(handover, "tab", return_value=False) as tab, mock.patch.object(handover, "talk", return_value=[]), mock.patch.object(handover, "out", return_value=(False, "")):
            for result in ("changed", "unreadable", "same"):
                with self.subTest(result=result):
                    self.settings(["Smith"]); tab.reset_mock()
                    ui = mock.Mock(); page = handover.Handover.__new__(handover.Handover)
                    page.ui, page.busy, page.after = ui, mock.Mock(), None
                    page.do(("chat", self.row))
                    def confirm(*args):
                        if result == "changed": self.settings(["Smith", "menu"])
                        if result == "unreadable": self.h.put("projects.json", "{")
                        return 1
                    ui.choose.side_effect = confirm
                    page.do(("to", 0)); ui.choose.assert_called_once()
                    if result == "same":
                        tab.assert_called_once(); self.assertEqual(page.after, tab.call_args[0])
                        self.assertIn("Fix the menu", page.text)
                    else:
                        tab.assert_not_called(); self.assertIsNone(page.after); self.assertIsNone(page.chat)

    def test_handover_folder(self):
        import handover
        page = handover.Handover.__new__(handover.Handover)
        with mock.patch.object(handover, "talk", return_value=[]), mock.patch.object(handover, "out", return_value=(False, "")):
            for words, label in [([], self.folder), (["Smith"], "this project")]:
                text = page.make(self.row, words)
                self.assertIn("Folder: " + label + "\n", text); self.assertIn("Fix the menu", text)
                if words: self.assertNotIn("Smith", text)

    def test_today_project(self):
        import today
        day = mock.Mock(a=1, projects=[dict(name="Smith tools", folder=self.folder, chats=[], commits=[], files=[], cut=[], open=[], loose=1)])
        helper = ("claude", "Claude")
        with mock.patch.object(today, "HOME", self.h.at), mock.patch.object(today.ask, "helper", return_value=helper), mock.patch.object(today, "git", return_value=""):
            for words, label in [([], "Smith tools"), (["Smith"], "this project"), (["Smith_tools"], "this project")]:
                self.settings(words); text = today.material(day, helper)
                self.assertIn('<project name="' + label + '">', text); self.assertIn("1 file(s)", text)

    def test_today_last_helper_counts(self):
        """Another AI's words go only to a helper you chose yourself, and the last line of the settings is the one that counts."""
        import today
        day = mock.Mock(a=1, projects=[dict(name="Shop", folder=self.folder, commits=[], files=[], cut=[], open=[], loose=0, chats=[dict(ai="Codex", title="T", talk=[(1, True, "codex words")])])])
        self.settings([])
        with mock.patch.object(today, "git", return_value=""), mock.patch.object(today.ask, "helper", return_value=("claude", "Claude")):
            for last, goes in (("auto", False), ("claude", True)):
                with mock.patch("base.SETTINGS", self.h.at + "/chosen"):
                    self.h.put("chosen", f"helper claude\nhelper {last}\n"); self.assertEqual("codex words" in today.material(day, ("claude", "Claude")), goes)
            with mock.patch.object(today, "settings", side_effect=PermissionError): self.assertNotIn("codex words", today.material(day, ("claude", "Claude")))

    def test_two_spellings(self):
        for a, b in (("Caf\u00e9", "Cafe\u0301"), ("Cafe\u0301", "Caf\u00e9")): self.assertTrue(themes.mentions(f"Update {a}-contract.md", ["Other", b]))
        self.assertFalse(themes.mentions("Cafe", ["Caf\u00e9"])); self.assertFalse(themes.mentions("words", []))

    def test_handover_hard_names(self):
        import handover, subprocess
        subprocess.run(["git", "init", "-q", self.folder], check=True); self.h.put("Smith_tools/客户-contract.md", "x"); self.h.put("Smith_tools/menu.md", "x")
        for name in ('Acme "North"-contract.md', "Cafe\u0301-contract.md"): self.h.put("Smith_tools/" + name, "x")
        page = handover.Handover.__new__(handover.Handover)
        with mock.patch.object(handover, "talk", return_value=[]):
            text = page.make(self.row, ["Smith_tools/", "客户", 'Acme "North"', "Caf\u00e9"])
        self.assertIn("menu.md", text); self.assertNotIn("contract", text); self.assertNotIn("Smith", text)

    def test_why_privacy_lost_while_reading(self):
        import why
        def screen(): self.h.put("projects.json", "{"); return "words"
        with mock.patch.dict(os.environ, WHY_COMMAND="build"), mock.patch.object(os, "getcwd", return_value=self.folder), \
             mock.patch.object(why, "screen", screen), mock.patch.object(why.ask, "helper", return_value=("claude", "Claude")), mock.patch.object(why.ask, "small", return_value="") as send:
            why.main(); send.assert_not_called()

    def test_brief_project(self):
        import ais, ask, brief
        with mock.patch.object(ais, "talk", return_value=[]), mock.patch.object(ask, "small", return_value="") as send:
            for words, label in [([], "Smith_tools"), (["Smith"], "this project")]:
                self.settings(words); brief.write(self.row); text = send.call_args[0][0]
                self.assertIn("<project>" + label + ":", text); self.assertIn("Fix the menu", text)
                if words: self.assertNotIn("Smith", text)

    def test_why_excludes_private_lines(self):
        import why
        command = "build Smith private-argument\ncheck-menu"
        screen = "earlier output\n" + command + "\nSmith private-error " + "x" * 6100 + "\nmenu failed token=abcd\nwhy"
        with mock.patch.dict(os.environ, WHY_COMMAND=command, WHY_STATUS="1"), mock.patch.object(os, "getcwd", return_value=self.folder), \
             mock.patch.object(why, "screen", return_value=screen), mock.patch.object(why.ask, "helper", return_value=("claude", "Claude")), mock.patch.object(why.ask, "small", return_value="") as send:
            why.main(); text = send.call_args[0][0]
            for left_out in ("Smith", "private-argument", "private-error", "xxxx", "earlier output", "abcd"):
                self.assertNotIn(left_out, text)
            for kept in ("check-menu", "Folder: this project", "menu failed token=(hidden)", "Exit code: 1"):
                self.assertIn(kept, text)

    def test_why_unreadable_settings(self):
        import why
        self.h.put("projects.json", "{")
        with mock.patch.dict(os.environ, WHY_COMMAND="build"), mock.patch.object(os, "getcwd", return_value=self.folder), \
             mock.patch.object(why, "screen", return_value=""), mock.patch.object(why.ask, "helper", return_value=("claude", "Claude")), mock.patch.object(why.ask, "small", return_value="") as send:
            why.main(); send.assert_not_called()
