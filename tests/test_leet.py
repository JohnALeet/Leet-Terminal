"""leet and its parts, the themes, and the lists of effects and wallpapers."""
import ast, fcntl, glob, json, os, shutil, subprocess, unittest
from unittest import mock
import common, effects, probe, textbox, themes

class Pixel(unittest.TestCase):
    def test_short_list(self):
        self.assertLessEqual(len(effects.PIXEL), 60)
        self.assertEqual(len(set(effects.PIXEL)), len(effects.PIXEL))
        self.assertEqual(set(effects.PIXEL) - set(effects.ALL), set())
    def test_only_pixel_is_short(self):
        for theme in themes.MODES:
            self.assertEqual(themes.offered({"theme": theme}), effects.PIXEL if theme == "pixel" else list(effects.ALL), theme)
    def test_steel_keeps_its_own(self):
        self.assertEqual({b[1] for b in themes.BOXES.values()} - {None} - set(effects.ALL), set())
    def test_chosen(self):
        gone = next(n for n in effects.ALL if n not in effects.PIXEL)
        for want in ("auto", "surprise", "horror", gone):
            got = themes.chosen({"theme": "pixel", "textbox-effect": want})
            self.assertTrue(got); self.assertEqual(set(got) - set(effects.PIXEL), set(), want)
        self.assertEqual(themes.chosen({"theme": "leet", "textbox-effect": gone}), [gone])
    def test_every_kind_of_wallpaper_has_one(self):
        for kind, names in effects.SUIT.items():
            self.assertTrue(set(names) & set(effects.PIXEL), kind)

class Away(unittest.TestCase):
    def test_list_while_the_other_sleeps(self):
        """A phone shows the last list it got, says how old it is, and keeps it if the next one doesn't arrive whole."""
        import away
        with probe.Home() as h, mock.patch.object(away, "KEPT", h.at + "/kept/away.json"), mock.patch.object(away.sys, "argv", ["blocks.py", "away", "Mac", "git", "own", "again"]):
            page = away.Away(None); words = lambda: " ".join(w for row, _ in page.lines(60) for w, *_ in row)
            self.assertIn("No list yet", words())
            for out, fails in ((b'{"chats": [], "projects": [[5, "Star Map", ""]], "jobs": []}', False), (b'{"chats": [', True), (b"", True), (b"[]", True)):
                with mock.patch.object(away.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, out, b"")):
                    if fails:
                        self.assertRaises((ValueError, TypeError), away.fetch, "x")
                    else:
                        away.fetch("x")
            page.load(); self.assertIn("Star Map", words()); self.assertIn("asleep", page.title); self.assertEqual(os.stat(away.KEPT).st_mode & 0o777, 0o600)
            page.do("again"); self.assertEqual(page.after, ("again", None))
    def test_the_list(self):
        """Only names and times: nothing that was said."""
        import away, jobs, projects, recent_sessions
        with mock.patch.object(recent_sessions, "sessions", lambda n: [(1, "Claude", "Tides", "/x/Tide Tables", ["SECRET"], "claude --resume 1")]), mock.patch.object(projects, "projects", lambda: [(2, "/x/Star Map")]), mock.patch.dict(os.environ), \
             mock.patch.object(jobs, "read", lambda: {"items": [dict(text="a job", folder="/x/Shop", state="done", made=3, ended=4, said="SECRET")]}):
            got = away.give()
        self.assertEqual(got, {"chats": [(1, "Tides", "Claude · Tide Tables")], "projects": [(2, "Star Map", "")], "jobs": [(4, "a job", "done · Shop")]})

class TwoClicks(unittest.TestCase):
    def test_one_block(self):
        """A double click on the widget bar opens one block, also when opening it is slow; a later click opens another."""
        code = """import sys, time; sys.path.insert(0, sys.argv[1]); import toolbar as t
def opens(name, *_): open(sys.argv[2], "a").write(name + "\\n"); time.sleep(.4)
t.open_block, t.keep_closer, t.tab_terminals = opens, lambda: None, lambda *_: []
t.bar()"""
        with probe.Home() as h:
            t = probe.Terminal([probe.PY, "-c", code, probe.BLOCKS, h.at + "/out"], {**h.env, "LEET_AGAIN": "1"}, 14, 60, h.at)
            count = lambda: len(h.read("out").split()) if os.path.exists(h.at + "/out") else 0
            self.assertTrue(t.until(lambda: any("files" in r for r in t.rows()), 10))
            y = next(i for i, r in enumerate(t.rows()) if "files" in r)
            at = (55, y * 21 + 10) if b"\x1b[?1016h" in t.got else (5, y)      # some bars count in pixels
            probe.click(t, *at); probe.click(t, *at); t.read(1.5)
            self.assertEqual(count(), 1)
            probe.click(t, *at); t.read(1)
            self.assertEqual(count(), 2)
            t.close()

class Windows(unittest.TestCase):
    def test_icon(self):
        """Windows Terminal shows the Leet icon beside the profile's name."""
        import windows
        with probe.Home() as h, mock.patch.object(windows, "G", h.at + "/"), mock.patch.object(windows, "WHERE", h.at + "/where"), mock.patch.object(windows, "of_windows", lambda p: "W:" + p):
            os.mkdir(h.at + "/f"); h.put("where", h.at + "/f\nUbuntu\n"); h.put("leet-icon.png", "picture")
            h.put("theme-now.conf", "".join(f"{k} = #111111\n" for k in ("background", "foreground", "cursor-color", "selection-background")))
            self.assertTrue(windows.put("", "0")); self.assertEqual(h.read("f/leet-icon.png"), b"picture")
            self.assertEqual(json.loads(h.read("f/leet-terminal.json"))["profiles"][0]["icon"], f"W:{h.at}/f/leet-icon.png")

class HelperRefused(unittest.TestCase):
    def test_what_to_do(self):
        """The helper works with Ghostty's permission: nobody can find a line of its own in the settings."""
        import check
        with probe.Home() as h, mock.patch.multiple(check, MAC=True, HOME=h.at, BIN=h.at + "/", G=h.at + "/", run=lambda *a, **k: (0, "")):
            h.put("leet-closer", ""); os.makedirs(h.at + "/Library/Logs"); h.put("Library/Logs/leet-closer.log", "[2] started by pid 1\n[2] stopped: no Accessibility permission\n")
            (level, what, todo), = check.helper({"fix": False})
            self.assertEqual(level, check.BAD); self.assertIn("refused", what); self.assertTrue(todo.startswith("Open a new tab in Ghostty")); self.assertNotIn("leet-closer", todo)

class Plates(unittest.TestCase):
    def test_names_of_ais_can_be_read(self):
        """The name of every AI stands out from its plate, in every look."""
        import agents, re
        light = lambda c: sum(k * ((v / 255 / 12.92) if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4) for k, v in zip((0.2126, 0.7152, 0.0722), c))
        for look in themes.LOOKS:
            with mock.patch.object(themes, "now", lambda: look), mock.patch.object(themes, "_seen", [0, look, None]), mock.patch.object(themes, "_made", {}):
                for ai, (_, c, _) in agents.LOOK.items():
                    words, plate = [tuple(map(int, x)) for x in re.findall(r"[34]8;2;(\d+);(\d+);(\d+)", themes.recolor("\x1b[1;38;2;16;20;18;48;2;%d;%d;%dm" % c))]
                    a, b = sorted((light(words), light(plate)))
                    self.assertGreater((b + 0.05) / (a + 0.05), 3, (look, ai))

class Small(unittest.TestCase):
    def test_kinds(self):
        import looks
        self.assertEqual(looks.kinds(n for n in ["dragon.jpg", "steel-dark-room.jpg"]), ["fantasy", "steel"])
    def test_settings_from_two_windows(self):
        with probe.Home() as h:
            p = [subprocess.Popen(["/usr/bin/python3", "-c", f"import sys; sys.dont_write_bytecode = True; sys.path.insert(0, {probe.BLOCKS!r}); import base\nfor k in range(60): base.save_setting('{n}-%d' % k, '1')"], env=h.env) for n in "ab"]
            self.assertEqual([x.wait() for x in p], [0, 0]); self.assertEqual(sum(l[1:2] == b"-" for l in h.read(".config/ghostty/leet-settings").splitlines()), 120)
    def test_settings_readers(self):
        with probe.Home(settings="  # my settings\n browser   My Browser  \nglow\nbrowser\n") as h:
            code = "import base, themes, recent; assert all(m.settings() == {'browser':'My Browser'} for m in (base, themes, recent)); assert ('glow', '') in base.setting_pairs()"
            subprocess.run([probe.PY, "-c", code], env={**h.env, "PYTHONPATH": probe.BLOCKS}, check=True)
    def test_settings_save_after_bare_name(self):
        with probe.Home(settings="browser Old\nbrowser My Browser\nbrowser\n") as h:
            code = "import base; base.save_setting('start', 'off'); assert base.settings() == {'browser':'My Browser', 'start':'off'}"
            subprocess.run([probe.PY, "-c", code], cwd=probe.BLOCKS, env=h.env, check=True)
    def test_settings_helper(self):
        with probe.Home(settings="helper claude\n  helper\tgemini\nhelper\n") as h:
            code = "import ask; ask.have = lambda: ask.HELPERS; assert ask.helper('codex')[0] == 'gemini'"
            subprocess.run([probe.PY, "-c", code], cwd=probe.BLOCKS, env=h.env, check=True)
    def test_settings_wrap_simple(self):
        with probe.Home() as h:
            for words, want in (("simple on\nsimple off\n", False), ("simple off\n simple\ton \nsimple\n", True)):
                h.put(".config/ghostty/leet-settings", words)
                code = f"import sys; sys.modules['base'] = None; import wrap; assert wrap.simple() == {want}"
                subprocess.run([probe.PY, "-c", code], cwd=probe.BLOCKS, env=h.env, check=True)
    def while_saving(self, h, code, words):
        with open(h.at + "/.cache/leet-blocks/reload.settings", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with subprocess.Popen([probe.PY, "-c", code], env={**h.env, "PYTHONPATH": probe.BLOCKS}) as p:
                try:
                    with self.assertRaises(subprocess.TimeoutExpired): p.wait(timeout=0.5)
                    h.put(".config/ghostty/leet-settings", words)
                finally:
                    fcntl.flock(lock, fcntl.LOCK_UN)
                self.assertEqual(p.wait(timeout=5), 0)
    def test_settings_repair(self):
        with probe.Home(settings="glow\n") as h:
            self.while_saving(h, """import check
class Leet:
    SWITCHES = {}; BOXES = TONES = (); all_effects = lambda _: ()
list(check.settings(dict(leet=Leet, fix=True)))""", "glow 80\nglow\nnotes on\n")
            self.assertEqual(h.read(".config/ghostty/leet-settings").splitlines()[-2:], [b"glow 80", b"notes on"])
    def test_look_waits_for_settings(self):
        with probe.Home(settings="theme old\n") as h:
            code = "import update; update.TEST = %r; update.call('', '', 'linux', 'look', look={'theme':'new'}, skipped=0, keys=['theme'])" % h.at
            self.while_saving(h, code, "theme mine\nnotes on\n")
            self.assertEqual(json.loads(h.read(".config/ghostty/leet-look-before.json"))["look"], {"theme":"mine"})
            self.assertEqual(h.read(".config/ghostty/leet-settings").splitlines()[-2:], [b"notes on", b"theme new"])
    def test_huge_numbers(self):
        s = textbox.Screen(80, 24); s.feed("\x1b[999999999@\x1b[999999999X\x1b[999999999L"); self.assertLess(sum(map(len, s.rows)) + len(s.rows), 5000)
    def test_line_break_in_a_folder(self):
        import recent
        with probe.Home() as h, mock.patch("sys.stdout"):
            recent.finish_page(h.at + "/hits", "", 1, [(1, 2, 9, "cd 'a\n1 2 9 evil'"), (2, 2, 9, "cd b")], [])
            self.assertEqual(h.read("hits"), b"1\n2 2 9 cd b\n")
    def test_why_hides_keys(self):
        import why
        self.assertEqual(why.hide("API_KEY=abc deploy --password: x1"), "API_KEY=(hidden) deploy --password: (hidden)")
    def test_looking_runs_nothing(self):
        import finish
        with probe.Home() as h:
            h.put("pytest.ini", ""); h.put("pytest.py", f"open({h.at + '/ran'!r}, 'w')")
            finish.lacks("python3 -m pytest -q", h.at); self.assertFalse(os.path.exists(h.at + "/ran"))
    def test_delete_a_running_job(self):
        import contextlib, jobs
        d = {"items": [{"id": "a", "state": "running"}, {"id": "b", "state": "done"}]}
        with mock.patch.object(jobs, "change", lambda: contextlib.nullcontext(d)):
            self.assertIn("Stop it first", jobs.drop({"id": "a"})); self.assertIsNone(jobs.drop({"id": "b"})); self.assertEqual([i["id"] for i in d["items"]], ["a"])

class Installer(unittest.TestCase):
    p = ".claude/settings.json"
    def setUp(self):
        h = self.h = probe.Home(); h.__enter__(); self.addCleanup(h.__exit__)
        os.unlink(h.at + "/.local/share/leet-blocks")     # install a copy, never over the source
        os.mkdir(h.at + "/.claude"); h.put("kept.json", '{"model":"mine"}', 0o600)
        os.symlink("../kept.json", h.at + "/" + self.p)
        for name, says in (("launchctl", "exit 0"), ("uname", "echo Linux")):
            h.put(".local/bin/" + name, "#!/bin/sh\n" + says + "\n", 0o755)
        self.env = {**h.env, "PATH": h.at + "/.local/bin:/usr/bin:/bin", "TMPDIR": h.at, "SHELL": "/bin/zsh", "WSL_DISTRO_NAME": "", "TERMUX_VERSION": ""}
    def script(self, name, *args):
        return subprocess.check_output(["/bin/bash", name, *args], cwd=common.SRC + "/..", env=self.env, stderr=subprocess.STDOUT)
    def test_old_install(self):
        h = self.h
        old = subprocess.run(["git", "show", "4ed1aa0:install.sh"], cwd=common.SRC, capture_output=True, text=True)
        if old.returncode: self.skipTest("old installer not in this checkout")
        h.put("old.sh", old.stdout)
        src = subprocess.check_output(["git", "archive", "4ed1aa0", "src"], cwd=common.SRC + "/..")
        subprocess.run(["tar", "-xf", "-"], cwd=h.at, input=src, check=True)
        h.put("src/bin/leet", "#!/usr/bin/python3\n", 0o755)   # don't apply a theme to the desktop
        self.script(h.at + "/old.sh")
        self.assertIn("statusLine", json.loads(h.read(self.p)))
        self.assertIn(b"leet.bash", h.read(".bashrc")); self.assertIn(b"leet-linux.conf", h.read(".config/ghostty/config"))
        os.chmod(h.at + "/kept.json", 0o600)                 # older installers could reset this permission
        self.script("uninstall.sh")
        self.assertTrue(os.path.islink(h.at + "/" + self.p)); self.assertEqual(os.stat(h.at + "/kept.json").st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(h.read(self.p)), {"model":"mine"})
        self.assertEqual(h.read(".bashrc") + h.read(".config/ghostty/config"), b"")
        self.assertEqual(h.read(".zshrc"), b'export PATH="$HOME/.local/bin:$PATH"\n')
    def test_first_look(self):
        """A new user starts with Steel and the Leet icon. What you chose yourself stays, and uninstalling gives Ghostty its icon back."""
        h, icon = self.h, ".local/share/icons/hicolor/%s/apps/com.mitchellh.ghostty.png"
        shutil.copytree(common.SRC, h.at + "/src"); shutil.copy(common.SRC + "/../install.sh", h.at)
        h.put("src/bin/leet", "#!/usr/bin/python3\nimport os, sys\nopen(os.path.expanduser('~/asked'), 'a').write(' '.join(sys.argv[1:]) + '\\n')\n", 0o755)      # don't apply a theme to the desktop
        ours = lambda n: open(f"{common.SRC}/{n}", "rb").read()
        os.unlink(h.at + "/.config/ghostty/leet-settings"); self.script(h.at + "/install.sh")
        self.assertEqual(h.read("asked"), b"theme steel dark\n")
        self.assertEqual([h.read(icon % n) for n in ("32x32", "512x512", "512x512@2")], [ours("icons/32.png"), ours("icons/512.png"), ours("icons/1024.png")])
        self.assertEqual(h.read(".config/ghostty/leet-icon.png"), ours("icons/256.png"))
        h.put(".config/ghostty/leet-settings", "theme pixel\n"); self.script(h.at + "/install.sh")
        self.assertEqual(h.read("asked"), b"theme steel dark\ntheme again\n"); self.assertIn(b"theme pixel", h.read(".config/ghostty/leet-settings"))
        h.put(icon % "32x32", "mine"); self.script("uninstall.sh")
        self.assertEqual(h.read(icon % "32x32"), b"mine"); self.assertFalse(os.path.exists(h.at + "/" + icon % "512x512"))
    def test_no_settings(self):
        """No settings, or damaged ones: the pages are in Steel, not in another theme."""
        import themes
        for words, look in ((None, "steel-dark"), ("look nonsense\n", "steel-dark"), ("theme clean\ntheme-mode light\n", "clean-light"), ("look pixel-dark\n", "pixel-dark")):
            p = self.h.at + "/settings"
            if words: self.h.put("settings", words)
            with mock.patch.object(themes, "SETTINGS", p), mock.patch.object(themes, "settings", lambda: dict(l.split() for l in (words or "").splitlines())), mock.patch.object(themes, "_seen", [None, "", None]):
                self.assertEqual(themes.now(), look, words)
    def test_settings_install(self):
        h = self.h
        self.script("install.sh", "--tools"); self.script("install.sh", "--tools")
        self.assertEqual(os.stat(h.at + "/" + self.p).st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(h.read(self.p))["statusLine"]["command"], probe.PY + " ~/.local/bin/ai-usage statusline")
        self.script("uninstall.sh")
        self.assertTrue(os.path.islink(h.at + "/" + self.p)); self.assertEqual(os.stat(h.at + "/kept.json").st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(h.read("kept.json")), {"model":"mine"})
        cmd = "python3 ~/.local/bin/ai-usage statusline"
        custom = {"statusLine": {"type": "command", "command": cmd + " | my-meter"}}
        h.put(self.p, json.dumps(custom), 0o600); self.script("install.sh", "--tools"); self.script("uninstall.sh")
        self.assertEqual(json.loads(h.read(self.p)), custom)
        h.put(self.p, json.dumps({"statusLine": {"type": "command", "command": cmd, "refreshInterval": 60}}), 0o600)
        with open(h.at + "/" + self.p) as before:           # an open reader still has the whole old file
            self.script("uninstall.sh"); self.assertEqual(json.load(before)["statusLine"]["refreshInterval"], 60)
        self.assertEqual(json.loads(h.read(self.p)), {})
    def test_exact_startup_lines(self):
        h = self.h; shell = '[ -f ~/.config/ghostty/wave.zsh ] && source ~/.config/ghostty/wave.zsh'
        yours = shell + " && echo mine"; h.put(".zshrc", shell + "\n" + yours)
        config = "Library/Application Support/com.mitchellh.ghostty/config.ghostty"; os.makedirs(os.path.dirname(h.at + "/" + config))
        own = "config-file = " + h.at + "/.config/ghostty/wave.conf\n"
        custom = "config-file = /my/ghostty/leet.conf\n# " + own
        h.put("private", own + custom, 0o600); os.symlink(h.at + "/private", h.at + "/" + config)
        with open(h.at + "/private") as before:
            self.script("uninstall.sh"); self.assertEqual(before.read(), own + custom)
        self.assertEqual(h.read(config).decode(), custom); self.assertEqual(h.read(".zshrc").decode(), yours)
        self.assertTrue(os.path.islink(h.at + "/" + config)); self.assertEqual(os.stat(h.at + "/private").st_mode & 0o777, 0o600)
    def test_cleanup_failure(self):
        h = self.h; h.put(self.p, "not json", 0o600)
        plist = "Library/LaunchAgents/local.leet-terminal-update.plist"
        os.makedirs(os.path.dirname(h.at + "/" + plist)); h.put(plist, "old updater")
        with self.assertRaises(subprocess.CalledProcessError) as failed: self.script("uninstall.sh")
        self.assertEqual(failed.exception.returncode, 1); self.assertIn(b"Claude", failed.exception.output.splitlines()[-1])
        self.assertEqual(h.read(self.p), b"not json"); self.assertFalse(os.path.exists(h.at + "/" + plist))

class Jobs(unittest.TestCase):
    def test_no_copy_no_job(self):
        """If the files could not be remembered, the job doesn't start and says why."""
        import contextlib, jobs
        d = {"items": [{"id": "a", "state": "waiting", "folder": "/", "text": "x", "session": ""}]}
        with mock.patch.object(jobs, "change", lambda: contextlib.nullcontext(d)), mock.patch.object(jobs.subprocess, "Popen") as began, mock.patch.object(jobs, "alert"), \
             mock.patch.object(jobs.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "the disk is full")):
            jobs.run(dict(d["items"][0])); began.assert_not_called()
        self.assertEqual(d["items"][0]["state"], "failed"); self.assertIn("the disk is full", d["items"][0]["said"])
    def test_another_program_with_its_number(self):
        """After a restart the number of an old job may belong to another program: that one is left alone."""
        import contextlib, jobs
        p = subprocess.Popen(["sleep", "30"], start_new_session=True); self.addCleanup(p.wait); self.addCleanup(p.kill)
        job = {"id": "a", "state": "running", "pid": p.pid, "born": jobs.born(p.pid)}
        self.assertTrue(job["born"]); self.assertTrue(jobs.alive(job)); self.assertFalse(jobs.alive({**job, "born": "before"})); self.assertFalse(jobs.alive({"id": "a"}))
        for born, ends in (("before", False), (job["born"], True)):
            with mock.patch.object(jobs, "change", lambda: contextlib.nullcontext({"items": [{**job, "born": born}]})), mock.patch.object(jobs.os, "killpg") as end:
                jobs.stop(job); self.assertEqual(end.called, ends)

class Private(unittest.TestCase):
    def test_project_file(self):
        with probe.Home() as h, mock.patch.dict(os.environ, HOME=h.at), mock.patch.object(themes, "PROJECTS", h.at + "/projects.json"), mock.patch.object(themes, "ACTIVE", h.at + "/active"):
            import check
            self.assertEqual(themes.private(h.at), []); themes.save_project(h.at, private=["draft"])
            self.assertEqual(themes.private(h.at), ["draft"]); h.put("active", h.at)
            def read(p, *args, **kw):
                if p == themes.PROJECTS and denied:
                    raise PermissionError(p)
                return open(p, *args, **kw)
            for data, denied in [("{}", True), ("{", False), ("[]", False)] + [(json.dumps({h.at: entry}), False) for entry in
                    (None, {"privates": ["word"]}, {"private": "word"}, {"private": [5]}, {"web": []}, {"blocks": [1]}, {"look": {"theme": []}})]:
                with self.subTest(data=data), mock.patch.object(themes, "open", read, create=True):
                    h.put("projects.json", data)
                    self.assertEqual(themes.effective({"theme": "steel"}), {"theme": "steel"})
                    with self.assertRaisesRegex(RuntimeError, "projects.json"):
                        themes.private(h.at)
                    with self.assertRaisesRegex(RuntimeError, "projects.json"):
                        themes.save_project(h.at, blocks=["files"])
                    self.assertEqual(h.read("projects.json"), data.encode())
                    self.assertTrue(any(level == check.BAD and themes.PROJECTS in words for level, words, _ in check.settings({"leet": mock.MagicMock(), "fix": True})))

    def test_damaged_privacy_stops_requests(self):
        import agents, ais, ask, brief, datetime, handover, projects, recent_sessions, snap, summary, today
        with probe.Home() as h, mock.patch.object(themes, "PROJECTS", h.at + "/projects.json"), mock.patch.object(ask, "small", return_value="") as send, \
             mock.patch.object(ask, "helper", return_value=("claude", "Claude")), mock.patch.object(agents, "more_settings", return_value={}), \
             mock.patch.object(handover, "tab") as tab, mock.patch.object(handover, "talk", return_value=[]), mock.patch.object(recent_sessions, "about", return_value=""), \
             mock.patch.object(projects, "project", return_value=""), mock.patch.object(ais, "talk", return_value=[]), mock.patch.object(summary, "talk", return_value=[]), \
             mock.patch.object(snap, "Snap"), mock.patch.object(today, "HOME", h.at), mock.patch.object(today, "KEEP", h.at + "/kept/"):
            h.put("projects.json", "{"); row = (1, "Claude", "title", h.at, ["my draft"], "claude --resume x")
            with self.subTest(sender="brief"):
                brief.write(row); send.assert_not_called()
            with self.subTest(sender="suggested replies"):
                send.reset_mock(); agents.ideas({"folder": h.at, "ai": "Claude Code"}, "answer"); send.assert_not_called()
            with self.subTest(sender="summary"):
                send.reset_mock(); page = summary.Summary.__new__(summary.Summary); page.row = row; page.find(); send.assert_not_called()
            with self.subTest(sender="day"):
                send.reset_mock(); day = mock.Mock(day=datetime.date.today(), projects=[dict(folder=h.at, name="Home folder", chats=[], files=[], commits=[], cut=[], open=[], loose=0)])
                today.think(day); send.assert_not_called()
            with self.subTest(sender="handover"):
                page = handover.Handover.__new__(handover.Handover); page.busy = mock.Mock(); page.ui = mock.Mock(); page.ui.choose.return_value = 1; page.after = None
                page.do(("chat", row)); page.do(("to", 0)); tab.assert_not_called(); self.assertIsNone(page.after)
                h.put("projects.json", "{}"); page.do(("chat", row)); self.assertEqual(page.chat, row)
                h.put("projects.json", "{"); page.do(("to", 0)); tab.assert_not_called(); self.assertIsNone(page.after)

    def test_two_project_writers(self):
        with probe.Home() as h:
            code = "import sys; sys.path.insert(0, sys.argv[1]); import themes\nfor n in range(40): themes.save_project('/' + sys.argv[2] + str(n), private=['draft'])"
            ps = [subprocess.Popen([probe.PY, "-c", code, probe.BLOCKS, side], env=h.env) for side in "ab"]
            self.assertEqual([p.wait() for p in ps], [0, 0]); self.assertEqual(len(json.loads(h.read(".config/ghostty/projects.json"))), 80)

    def test_names_stay_here(self):
        """Names you marked as private reach no other AI: not in the words, the names of files, the title or what the project is."""
        import ask, brief, projects, snap, summary, themes
        with probe.Home() as h:
            os.makedirs(h.at + "/shop/in"); h.put("projects.json", json.dumps({h.at + "/shop": {"private": ["Smith"]}, h.at + "/other": {"private": ["zzz"]}}))
            with mock.patch.object(themes, "PROJECTS", h.at + "/projects.json"):
                self.assertEqual([themes.private(h.at + f) for f in ("/shop", "/shop/in", "/shopping", "")], [["Smith"], ["Smith"], [], []])
                said, talk = [], [(True, "Fix the menu"), (False, "Done. Smith too."), (False, "The menu works.")]
                small = lambda q, **k: said.append(q) or ""
                row = (1, "Kiro", "About Smith", h.at + "/shop", ["Fix the menu"], "kiro-cli chat --resume-id x")
                with mock.patch.object(ask, "small", small), mock.patch.object(ask, "helper", lambda *a: ("claude", "Claude")), mock.patch.object(projects, "project", lambda f: "The shop of Smith"), \
                     mock.patch("ais.talk", lambda *a: talk), mock.patch.object(summary, "talk", lambda *a: talk), mock.patch.object(snap, "Snap") as s:
                    s.return_value.list.return_value = [("i", 1, "", "prompt")]; s.return_value.changed.return_value = [("M", "Smith.txt"), ("M", "menu.txt")]
                    page = summary.Summary.__new__(summary.Summary); page.row = row; page.find(); brief.write(row)
        self.assertEqual(len(said), 2); self.assertNotIn("Smith", "".join(said)); self.assertIn("menu.txt", said[0]); self.assertIn("The menu works.", said[1])
        self.assertEqual(page.files, "Smith.txt, menu.txt")      # you see them all

class Answers(unittest.TestCase):
    def test_next_waiting_chat(self):
        import agents
        with mock.patch.object(agents.states, "waiting") as waiting, mock.patch.object(agents, "show", return_value="Opened") as show:
            waiting.return_value = []
            self.assertEqual(agents.go(), "Nothing needs you"); show.assert_not_called()
            waiting.return_value = [dict(tty="/dev/pts/4", project="Shop", state="waiting"), dict(state="done")]
            self.assertEqual(agents.go(), "Shop: needs an answer   (1 more)"); show.assert_called_once_with({"tty": "pts/4"})

    def test_only_the_question_you_saw(self):
        """A yes for one question never answers the next."""
        import agents
        a, pressed = dict(id="a", kind="chat", state=agents.WAIT, parent="", path="x", app="", tty="t"), []
        ask = lambda n: mock.patch.object(agents, "pending", lambda p: {"id": n, "name": "Bash", "input": {"command": "ls"}})
        with mock.patch.object(agents, "find", lambda i: a), mock.patch.object(agents, "press", lambda a, k: pressed.append(k) or True), mock.patch.object(agents, "looked", lambda *a: 0):
            with ask("one"):
                yes, no = agents.options(a)[:2]
            with ask("two"):
                self.assertIn("Look again", agents.take(a, yes)); self.assertEqual(pressed, [])
            with ask("one"):
                agents.take(a, yes); agents.take(a, no); self.assertEqual(pressed, ["1", "escape"])

class Projects(unittest.TestCase):
    def test_every_folder(self):
        """A new folder in ~/Projects is in the list at once, with or without git. The Git page has only those with git."""
        import projects
        with probe.Home() as h, mock.patch.object(projects, "HOME", h.at), mock.patch.object(projects, "PROJECTS", h.at + "/seen"), mock.patch.object(projects, "usable", os.path.isdir):
            self.assertEqual(projects.projects(), [])
            for n in ("with/.git", "new one", ".hidden", "devices/clock"): os.makedirs(f"{h.at}/Projects/{n}")
            h.put("Projects/with/.git/HEAD", ""); h.put("Projects/a file", ""); os.symlink("devices/clock", h.at + "/Projects/clock")
            h.put("seen", '{"/no/such/folder": 5}')
            self.assertEqual({os.path.basename(p) for t, p in projects.projects() if t > 0}, {"with", "new one", "devices", "clock"})
            self.assertEqual([os.path.basename(p) for _, p in projects.projects(git=True)], ["with"])

class Lists(unittest.TestCase):
    def test_simple_mode_feature(self):
        with open(common.SRC + "/../docs/FEATURES.md") as f:
            row = next(l for l in f if "`leet toggle simple`" in l)
        for word in ("Linux", "Windows", "leet-shell", "tmux"):
            self.assertIn(word, row)
    def test_wallpapers_are_there(self):
        there = common.SRC + "/ghostty/backgrounds/"
        for f in glob.glob(there + "pictures*.txt"):
            for l in open(f):
                if l.strip() and l[0] != "#":
                    self.assertTrue(os.path.exists(there + l.split()[0]), (f, l))

class Parts(unittest.TestCase):
    """leet is five files. Each must start, on a Mac and on Linux, and know every name it uses."""
    def names(self, platform):
        code = r'''
import builtins, dis, importlib.machinery, importlib.util, sys, types
sys.dont_write_bytecode = True; sys.platform = sys.argv[1]
def codes(c):
    yield c
    for k in c.co_consts:
        if isinstance(k, types.CodeType): yield from codes(k)
l = importlib.machinery.SourceFileLoader("leet_", sys.argv[2]); m = importlib.util.module_from_spec(importlib.util.spec_from_loader("leet_", l)); l.exec_module(m)
import base, looks, tabs, toolbar
for x, p in ((m, sys.argv[2]), *((y, y.__file__) for y in (base, looks, tabs, toolbar))):
    for c in codes(compile(open(p).read(), p, "exec")):
        for i in dis.get_instructions(c):
            if i.opname in ("LOAD_GLOBAL", "LOAD_NAME") and i.argval not in vars(m) and i.argval not in vars(x) and not hasattr(builtins, i.argval):
                print(c.co_name, i.argval)
'''
        with probe.Home() as h:
            r = subprocess.run([probe.PY, "-c", code, platform, common.SRC + "/bin/leet"], env=h.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            return r.returncode, r.stdout.decode()
    def test_linux(self):
        self.assertEqual(self.names("linux"), (0, ""))
    def test_mac(self):                                    # only the tmux part may be missing there
        code, said = self.names("darwin")
        self.assertEqual(code, 0, said)
        with open(common.SRC + "/blocks/tabs.py") as f:
            part = next(n for n in ast.parse(f.read()).body if isinstance(n, ast.If) and "linux" in ast.dump(n.test) and len(n.body) > 5)
        theirs = {n.name for n in ast.walk(part) if isinstance(n, ast.FunctionDef)} | {n.id for n in ast.walk(part) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        self.assertEqual([l for l in said.splitlines() if l.split()[1] not in theirs], [])

    def leet(self, h, *words):
        r = subprocess.run([probe.PY, common.SRC + "/bin/leet", *words], env={**h.env, "LEET_CHECKING": "1"}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r.returncode, r.stdout.decode()
    def test_version(self):
        with probe.Home() as h:
            self.assertEqual(self.leet(h, "--version"), (0, "1.0\n"))
    def test_commands(self):
        with probe.Home(settings="theme steel\n") as h:
            os.makedirs(h.at + "/.config/ghostty/backgrounds")
            for f in glob.glob(common.SRC + "/ghostty/backgrounds/*"):
                os.symlink(f, h.at + "/.config/ghostty/backgrounds/" + os.path.basename(f))
            for f in ("halo.glsl", "leet-keys"):
                os.symlink(common.SRC + "/ghostty/" + f, h.at + "/.config/ghostty/" + f)
            os.symlink(common.SRC + "/linux/shader_now.py", h.at + "/.config/ghostty/shader_now.py"); os.symlink(common.SRC + "/linux/halo-linux.glsl", h.at + "/.config/ghostty/halo-linux.glsl")
            for words, code, says in ((("help",), 0, "leet theme"), (("nonsense",), 1, "no command"), (("glow", "80"), 0, "80 %"), (("glow", "x"), 1, "doesn't know"), (("start", "off"), 0, "without"),
                                      (("textbox", "effect", "julia"), 0, "julia"), (("toggle", "alerts"), 0, "off"), (("fast",), 0, "Fast mode"), (("kind",), 0, "The kinds")):
                got = self.leet(h, *words)
                self.assertEqual(got[0], code, (words, got)); self.assertIn(says, got[1], words)
            h.put(".config/ghostty/leet-settings", "theme pixel\n")
            self.assertIn("short list", self.leet(h, "textbox", "effect", "julia")[1])
            self.assertIn("snake-game", self.leet(h, "textbox")[1])

class Bar(unittest.TestCase):
    def test_toggle_only_our_bar(self):
        import tabs
        terms = [("other", "/dev/a", "widgets"), ("ours", "/dev/b", "widgets")]
        with mock.patch.object(tabs, "blocks_here", return_value=terms), mock.patch.object(tabs, "close") as close, mock.patch.object(tabs, "remember") as remember, mock.patch.object(tabs, "front") as front, mock.patch.object(tabs, "opened_as") as opened:
            opened.side_effect = lambda i: "bar" if i == "ours" else ""
            front.return_value = [(1, 2, "echo " + tabs.COMMANDS["bar"])]
            tabs.toggle_bar("/dev/a"); close.assert_called_once_with("ours")
            opened.side_effect = None; opened.return_value = ""; close.reset_mock()
            front.side_effect = [None, [(1, 2, tabs.PY + " " + tabs.SELF + " _bar")]]
            tabs.toggle_bar("/dev/a"); remember.assert_called_once_with("ours", "bar"); close.assert_called_once_with("ours")
    def test_draws_and_turns_its_page(self):
        with probe.Home(settings="theme steel\nlook steel-dark\nmotion off\n") as h:
            t = probe.Terminal([probe.PY, common.SRC + "/bin/leet", "_bar"], h.env, 13, 50, h.at)
            try:
                page = lambda: "\n".join(t.rows())
                self.assertTrue(t.until(lambda: "terminal" in page() and "more" in page()), page())
                y = next(i for i, r in enumerate(t.rows()) if "more" in r)
                pixels = b"\x1b[?1016h" in t.got             # a Mac: Ghostty tells the place in pixels
                at = (60, y * 21 + 10) if pixels else (6, y + 1)
                for d in (b"\x1b[<35;%d;%dM", b"\x1b[<0;%d;%dM", b"\x1b[<0;%d;%dm"):
                    t.send(d % at); t.read(0.2)
                self.assertTrue(t.until(lambda: "settings" in page()), page())
                self.assertIsNone(t.p.poll())
            finally:
                t.close()

class Box(unittest.TestCase):
    """The words you type, found on a screen."""
    RULE = "─" * 40
    def screen(self, *lines, w=40, h=12):
        s = textbox.Screen(w, h); s.feed("\r\n".join(lines))
        return s
    def words(self, s, y):
        return textbox.joined(textbox.found_box(s.rows, y, s.h), s.w)
    def test_find(self):
        s = self.screen("old words", self.RULE, "❯ hello there", self.RULE, "  ? for shortcuts")
        self.assertEqual(self.words(s, 2), "hello there")
        self.assertEqual(self.words(s, 4), "hello there")      # the cursor is somewhere else
        self.assertEqual(self.words(self.screen("a", self.RULE, "❯ ", self.RULE), 2), "")
        self.assertEqual(self.words(self.screen("just", "words"), 1), "")
        self.assertEqual(self.words(self.screen("$ ls -l"), 0), "ls -l")
    def test_two_lines(self):
        s = self.screen(self.RULE, "❯ one", "  two", self.RULE)
        self.assertEqual(self.words(s, 1), "one\ntwo")
    def test_place_and_keys(self):
        s = self.screen(self.RULE, "❯ 你好 ab", self.RULE)
        found = textbox.find(s.rows, 1)
        self.assertEqual([textbox.index(found, 40, 1, x) for x in (2, 4, 6, 7, 30)], [0, 1, 2, 3, 5])
        self.assertEqual(textbox.replacing(5, 1, 3, 5), "\x1b[D\x1b[D\x7f\x7f")

if __name__ == "__main__":
    unittest.main()
