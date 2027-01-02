"""The layout preview, opening folder, Projects and saved chats, without opening a terminal."""
import json, os, shlex, subprocess, sys, unittest
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest import mock
import common, base, layout, probe, project_list, projects, saved, states, tabs, themes

class Started(unittest.TestCase):
    def test_finds_your_ai(self):
        """A tool bar starts pages with a short PATH; they said there was no AI on this computer."""
        with probe.Home() as h:
            h.put(".local/bin/claude", "", 0o755)
            code = "import sys; sys.path.insert(0, sys.argv.pop(1)); import ask, blocks; blocks.page = lambda _: sys.exit(print([a[0] for a in ask.have()])); blocks.main()"
            r = subprocess.run([sys.executable, "-c", code, probe.BLOCKS, "today"], env={**h.env, "PATH": "/usr/bin:/bin"}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            self.assertIn("'claude'", r.stdout)

class LayoutPreview(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.home = stack.enter_context(probe.Home())
        self.settings = ".config/ghostty/leet-settings"
        stack.enter_context(mock.patch.multiple(base, SETTINGS=self.home.at + "/" + self.settings, RELOAD=self.home.at + "/reload"))
        self.page = layout.Layout.__new__(layout.Layout)
        self.page.ui, self.page.leet = SimpleNamespace(), tabs

    def test_preview_and_zone_clicks(self):
        self.home.put(self.settings, "place-web left 50 locked\n")
        places = (("top-left", "top", "top-right"), ("left", "auto", "right"), ("bottom-left", "bottom", "bottom-right"))
        for window, wide, middle, right in ((25, 23, 7, 15), (100, 54, 18, 36)):
            rows = self.page.screen(window)
            self.assertEqual(len(rows), 13)
            left = round(wide / 2)
            top = [(" ", layout.DIM)]
            for cols, style in ((left, layout.GREEN), (wide - left, layout.DIM)):
                top.extend((ch, style) for ch in "╭" + "─" * (cols - 2) + "╮")
            self.assertEqual(rows[0][0], top)
            if window == 100:
                words = "".join(ch for ch, style in rows[6][0])
                self.assertIn("web (locked)", words)
                self.assertIn("your terminal", words)
            with mock.patch.object(tabs, "save_layout") as save:
                for y, (parts, action) in enumerate(rows):
                    self.assertEqual(len(parts), wide + 1)
                    for x in (0, middle - 1, middle, right - 1, right, wide - 1):
                        self.page.ui.mouse = (x + 2, y)    # page margin, then the preview margin
                        self.page.do(action)
                        place = places[0 if y < 5 else 1 if y < 9 else 2][0 if x < middle else 1 if x < right else 2]
                        save.assert_called_with("web", place, 50, True)

    def test_crowded_preview_can_still_unlock_a_block(self):
        names = ("files", "web", "notes")
        for side in ("top", "bottom", "left", "right", "top-right"):
            for window in (2, 16, 100):
                with self.subTest(side=side, window=window):
                    settings = "".join(f"place-{name} {side} 80 locked\n" for name in names)
                    self.home.put(self.settings, settings)
                    self.page.chosen = names[-1]
                    rows = self.page.lines(window)
                    preview = [parts for parts, action in rows if action and action[0] == "zone"]
                    self.assertEqual([len(parts) for parts in preview], [1 + min(window - 2, 54)] * 13)
                    unlock = next(part[2] for parts, _ in rows for part in parts if part[0] == "● Locked")
                    self.assertEqual(self.home.read(self.settings), settings.encode())
                    self.page.do(unlock)
                    self.assertEqual([tabs.layout(n) for n in names], [(side, 80, True), (side, 80, True), (side, 80, False)])

class OpeningFolder(unittest.TestCase):
    def test_known_tty_and_mac_working_directory(self):
        with probe.Home() as home:
            folder = home.at + "/work"
            os.mkdir(folder)
            records = [dict(tty="/dev/other", folder=home.at), dict(tty="/dev/test", folder=folder)]
            with mock.patch.object(states, "all_", return_value=records), mock.patch.object(sys, "argv", ["blocks", "projects", "pane"]):
                for platform in ("linux", "darwin"):
                    opener = common.load(common.SRC + "/blocks/opener.py", "opener")
                    with mock.patch.object(sys, "platform", platform), mock.patch.object(opener, "out", return_value=(True, "/dev/test")) as lookup:
                        self.assertEqual(opener.folder_now(), folder)
                        self.assertEqual(lookup.call_args[0][0], "/usr/bin/osascript" if platform == "darwin" else "tmux")
                opener = common.load(common.SRC + "/blocks/opener.py", "opener")
                with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(opener, "out", side_effect=[(False, ""), (True, home.at)]):
                    self.assertEqual(opener.folder_now(), home.at)

    def test_empty_tty_does_not_match_a_record(self):
        with probe.Home() as home, ExitStack() as stack:
            recorded, working = home.at + "/record", home.at + "/window"
            os.mkdir(recorded)
            os.mkdir(working)
            opener = common.load(common.SRC + "/blocks/opener.py", "opener")
            stack.enter_context(mock.patch.object(states, "all_", return_value=[dict(tty="", folder=recorded)]))
            stack.enter_context(mock.patch.object(os, "getcwd", return_value=home.at))
            stack.enter_context(mock.patch.object(sys, "platform", "darwin"))
            with mock.patch.object(sys, "argv", ["blocks", "projects"]):
                self.assertEqual(opener.folder_now(), home.at)
            with mock.patch.object(sys, "argv", ["blocks", "projects", "pane"]), mock.patch.object(opener, "out", return_value=(True, working)):
                self.assertEqual(opener.folder_now(), working)

class Projects(unittest.TestCase):
    def test_click_with_damaged_settings(self):
        with probe.Home() as home, ExitStack() as stack:
            folder = home.at + "/Projects/Shop"
            os.makedirs(folder)
            home.put("settings.json", "{")
            stack.enter_context(mock.patch.object(themes, "PROJECTS", home.at + "/settings.json"))
            stack.enter_context(mock.patch.multiple(projects, HOME=home.at, PROJECTS=home.at + "/visits.json"))
            stack.enter_context(mock.patch.object(project_list, "folder_now", return_value=folder))
            tab = stack.enter_context(mock.patch.object(projects, "tab"))
            page = project_list.Projects(None)
            action = next(a for _, a in page.lines(60) if a == ("go", folder))
            page.do(action)
            tab.assert_not_called()
            self.assertEqual(page.after, ("exec zsh" if sys.platform == "darwin" else "exec bash", folder))

class Saved(unittest.TestCase):
    def test_last_complete_title_and_folder(self):
        with probe.Home() as home:
            prompt = json.dumps(dict(type="user", cwd=home.at, message={"content": "first prompt"}))
            for key in ("customTitle", "aiTitle"):
                titles = [json.dumps({key: name}) for name in ("First title", 'Shop: "café"')]
                for separate in (False, True):
                    with self.subTest(key=key, separate=separate):
                        lines = [prompt, *titles]
                        if separate:                       # the previous title is only in the head of this file
                            lines.append(json.dumps({"padding": "x" * 710_000}))
                        if key == "customTitle":
                            lines.append('{"aiTitle":"Automatic title"}')
                        lines.append('{"' + key + '":"unfinished')
                        home.put("chat.jsonl", "\n".join(lines))
                        self.assertEqual(saved.chat(home.at + "/chat.jsonl"), ('Shop: "café"', home.at))

    def test_resume_and_copy_commands(self):
        with probe.Home() as home, mock.patch.object(saved, "HOME", home.at):
            ident = "June's chat"
            os.makedirs(home.at + "/.claude/projects/shop")
            home.put(".claude/projects/shop/" + ident + ".jsonl", '{"customTitle":"Shop","cwd":"/shop"}\n')
            resume = ["claude", "--resume", ident]
            self.assertEqual(shlex.split(saved.chat_command(ident)), resume)
            with mock.patch.object(saved, "tab", return_value=True) as tab, redirect_stdout(StringIO()):
                saved.this_chat(ident)
            command, folder = tab.call_args[0]
            self.assertEqual((shlex.split(command), folder), (resume + ["--fork-session"], "/shop"))
