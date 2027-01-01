"""The frames and mouse actions of the widget bar, with a clock driven by its input."""
import contextlib, hashlib, io, os, pty, sys, termios, unittest
from select import select
from types import SimpleNamespace
from unittest import mock
from common import SRC
import probe, states, toolbar, widgets


def mouse(button, row, kind="M", col=3):
    return f"\x1b[<{button};{col};{row}{kind}"


class Replay:
    def __init__(self, events, rows, look="steel", pixels=False):
        self.events = iter(events + ["q"])
        self.rows, self.look, self.pixels = rows, look, pixels
        self.clock = 12.0
        self.output = io.StringIO()
        self.open = mock.Mock()
        self.save = mock.Mock()

    def select(self, *_):
        event = next(self.events)
        delay, data = event if isinstance(event, tuple) else (0.03, event)
        self.clock += delay
        self.data = data.encode()
        return ([0] if data else [], [], [])

    def play(self):
        """Use a private terminal. Nothing opens a real block or installs a signal handler."""
        with probe.Home() as home, contextlib.ExitStack() as stack:
            master, slave = pty.openpty()
            saved = os.dup(0)
            for fd in (master, slave, saved):
                stack.callback(os.close, fd)
            stack.callback(os.dup2, saved, 0)
            os.dup2(slave, 0)
            pipe = os.pipe()
            for fd in pipe:
                stack.callback(os.close, fd)
            patch = stack.enter_context
            palette = SimpleNamespace(GHOST=(84, 98, 110), GLOW=(85, 98, 110), FRAMES={}, now=lambda: "pixel-dark",
                                      stamp=lambda: 1, minimal=lambda: self.look == "steel", effective=lambda s: s, recolor=lambda s: s)
            settings = {"widget-effect": "auto" if self.look == "styled" else "none"}
            style = dict(fills=[], border="soft", letters="steady", light=False, base=(2, 3, 4), a=(30, 40, 50), b=(80, 70, 60), top=0.5,
                         line=((10, 20, 30), (40, 50, 60), (70, 80, 90)), dim=(20, 20, 20), white=(255, 255, 255),
                         text=(200, 220, 190), icon=(120, 170, 40), other=(140, 30, 40))
            patch(mock.patch.dict(os.environ, {**home.env, "LEET_AGAIN": "1"}))
            patch(mock.patch.multiple(toolbar, HOME=home.at, SELF=SRC + "/bin/leet", SETTINGS=home.at + "/absent", reloaded=lambda: 0,
                                      bar_pages=lambda: [["agents", "files"], ["git"]], nerd=lambda: True, settings=lambda: settings,
                                      themes=lambda: palette, winsize=lambda _: (self.rows, 13, 130, self.rows * 20), tab_terminals=lambda _: [],
                                      keep_closer=lambda: None, open_block=self.open, save_setting=self.save))
            patch(mock.patch.object(widgets, "style", lambda: style))
            patch(mock.patch.object(states, "waiting", lambda: (1, 2)))
            patch(mock.patch.object(sys, "platform", "darwin" if self.pixels else "linux"))
            patch(mock.patch.object(sys, "stdout", self.output))
            patch(mock.patch.object(toolbar.time, "time", lambda: self.clock))
            patch(mock.patch.object(toolbar.signal, "signal")); patch(mock.patch.object(toolbar.signal, "set_wakeup_fd"))
            patch(mock.patch.object(toolbar.select, "select", self.select))
            patch(mock.patch.multiple(os, pipe=lambda: pipe, read=lambda *_: self.data))
            self.me = os.ttyname(0)
            self.original = termios.tcgetattr(0)
            try:
                toolbar.bar()
            finally:
                select([0], [], [], 0)  # Darwin clears its transient PENDIN flag when asked about input.
                self.after = termios.tcgetattr(0)
        return self.output.getvalue()


class Toolbar(unittest.TestCase):
    def test_frames(self):
        # Each digest covers the complete writes, including cursor moves, colour resets and repeated-frame suppression.
        frames = {
            "steel": ("983babba6799d1284e47328d", "e38af1eb79bef78906ee43f3", "6a74c50f413bbfb75aebeac8", "e4ab017d5e89d12693f02abb"),
            "glass": ("dfdd72717c8a36eda8ddc018", "70e16318e007026663d1fec3", "f441a75df01c331139ac8eef", "208f00cd272a296cb86c8c21"),
            "styled": ("dfdd72717c8a36eda8ddc018", "70e16318e007026663d1fec3", "58bd5b22a3951a430dd9c7ed", "19882714ee0e116fd1ce0623"),
        }
        for look, frozen in frames.items():
            for p, rows in enumerate((3, 6, 9, 15), 1):
                with self.subTest(look=look, pitch=p):
                    events = [mouse(35, 1), mouse(0, 1), mouse(0, 1, "m"), mouse(0, 1), mouse(32, p + 1), "\x1b"]
                    replay = Replay(events, rows, look)
                    replay.open.side_effect = OSError("no block")
                    frame = replay.play()
                    self.assertIn("no block", frame)
                    self.assertEqual("● ○" in frame, p == 4)
                    self.assertEqual(hashlib.sha256(frame.encode()).hexdigest()[:24], frozen[p - 1])

    def test_cell_and_pixel_clicks(self):
        for pixels in (False, True):
            row, col = (95, 25) if pixels else (5, 3)
            down, up = mouse(0, row, col=col), mouse(0, row, "m", col)
            replay = Replay([down + up, down + up, (1, down + up)], 15, pixels=pixels)
            replay.play()
            self.assertEqual(replay.open.call_args_list, [mock.call("files", replay.me, "")] * 2)

    def test_drop_and_cancel(self):
        for end, saved in (([mouse(0, 5, "m")], True), ([mouse(32, 1), mouse(0, 1, "m")], False),
                           (["\x1b"], False), ([mouse(0, 5, "m", 1)], False), ([mouse(35, 5)], False)):
            replay = Replay([mouse(0, 1), mouse(32, 5)] + end + [mouse(0, 1) + mouse(0, 1, "m")], 15)
            replay.play()
            self.assertEqual(replay.save.call_args_list, [mock.call("bar", "files agents | git")] if saved else [])
            replay.open.assert_called_once_with("files" if saved else "agents", replay.me, "")

    def test_rest_on_more_and_back(self):
        # A timeout, without another mouse movement, must turn the page.
        first = [mouse(0, 1), mouse(32, 9), (0.5, "")]
        for rest, order in (([mouse(32, 1), mouse(0, 1, "m")], "files | agents git"),
                            ([mouse(32, 5), mouse(32, 9), (0.5, ""), mouse(0, 5, "m")], "files agents | git")):
            replay = Replay(first + rest, 18)
            replay.play()
            replay.save.assert_called_once_with("bar", order)
            replay.open.assert_not_called()

    def test_modes_after_setup_and_last_write_failures(self):
        for marker in ("\x1b[?1049h", "\x1b[?1049l"):
            with self.subTest(marker=marker):
                replay = Replay([], 15)
                def write(text):
                    if marker in text:
                        self.assertNotEqual(termios.tcgetattr(0), replay.original)
                        raise OSError("write failed")
                    return len(text)
                replay.output.write = write
                with self.assertRaisesRegex(OSError, "write failed"):
                    replay.play()
                self.assertEqual(replay.after, replay.original)

    def test_modes_after_setraw_raises(self):
        replay = Replay([], 15)
        raw = toolbar.tty.setraw
        def fail(fd):
            raw(fd)
            raise OSError("setraw failed")
        with mock.patch.object(toolbar.tty, "setraw", fail), self.assertRaisesRegex(OSError, "setraw failed"):
            replay.play()
        self.assertEqual(replay.after, replay.original)

    def test_new_page_from_a_short_bar(self):
        for keep in (False, True):
            order = toolbar.Pages([["agents"], ["files"]])
            save = mock.Mock()
            order.take("agents")
            self.assertEqual(order.shown(0), ["more"])
            order.turn(1)
            self.assertEqual(order.shown(1), ["back", "new page"])
            order.turn(1)
            self.assertEqual(order.shown(2), ["agents", "back"])
            order.drop(keep, save)
            if keep:
                self.assertEqual((order.pages, order.at), ([["files"], ["agents"]], 1))
                save.assert_called_once_with("bar", "files | agents")
            else:
                self.assertEqual((order.pages, order.at), ([["agents"], ["files"]], 0))
                save.assert_not_called()
