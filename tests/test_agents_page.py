"""What the Agents page shows and does, without a terminal or a live AI."""
import os, sys, unittest
from contextlib import ExitStack
from unittest import mock
import common, probe

class AgentsPage(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        home = self.stack.enter_context(probe.Home())
        self.stack.enter_context(mock.patch.dict(os.environ, home.env, clear=True))
        import blocks, ui
        kind = blocks.page("agents")
        self.module = sys.modules[kind.__module__]
        self.chat = dict(id="A", chat="A", name="Bookshop", ai="Kiro", state="working", kind="chat", parent="", model="",
                         doing="", review="", tests="", said="", files=[], folder=home.at + "/shop", app="", path="", time=10 ** 12)
        self.helper = dict(self.chat, id="B", parent="A", state="needs you", name="Book list", files=[common.SRC + "/blocks/agents.py"])
        self.stub("agents", return_value=[self.chat, self.helper])
        self.report = self.stub("report", side_effect=lambda a: "answer " + a["id"])
        self.looked = self.stub("looked")
        self.choice = ("Continue", "say", "Go on.")
        self.stub("options", return_value=[self.choice])
        self.ui = ui
        self.page = kind(None)

    def stub(self, name, **values):
        return self.stack.enter_context(mock.patch.object(self.module, name, **values))

    def test_filters_rows_and_actions(self):
        p, a, b = self.page, self.chat, self.helper
        self.assertEqual(p.buttons()[:3], [("● All", "all"), ("At work", "now"), ("Need you (1)", "need")])
        p.do("need")
        rows = p.lines(78)
        self.assertEqual(rows[0][1], ("read", b))
        self.assertIn(("Book list", "1;" + self.ui.TEXT), rows[0][0])
        self.assertIn(([("     Changed: ", self.ui.DIM), ("agents.py", self.ui.BLUE)], ("files", b)), rows)
        self.assertFalse(any(action == ("read", a) for _, action in rows))
        p.do("now")
        rows = p.lines(78)
        self.assertIn(("Stop", self.ui.RED, ("stop", a)), [part for row, _ in rows for part in row])
        self.assertFalse(any(action == ("read", b) for _, action in rows))

    def test_answer_blocks_and_links(self):
        ui, p = self.ui, self.page
        self.report.side_effect = None
        self.report.return_value = "# Start\n> **bold** *soft*\n- [x] [docs](https://a)\n---\n```py\n  hi\x07\n```\nTwo\nlines"
        p.do(("read", self.chat))
        rows = p.lines(16)
        self.assertEqual([(''.join(word for word, _ in parts), action) for parts, action in rows[-14:]], [
            ("Start", None), ("────────", None), ("▎ bold soft", None), ("☑ docs", ("link", "https://a")), ("", None),
            ("─" * 16, None), ("", None), (" py".ljust(16), None), ("   hi".ljust(16), None), (" " * 16, None), ("", None),
            ("Two lines", None), ("", None), ("— the end —", None)])
        parts = [part for row, _ in rows for part in row]
        for part in (("Start", "1;" + ui.GREEN), ("bold", "1;" + ui.DIM), ("soft", "3;" + ui.DIM), ("docs", "4;" + ui.BLUE)):
            self.assertIn(part, parts)
        self.looked.assert_called_once_with(self.chat)
        with mock.patch("subprocess.Popen") as launch:
            p.do(("link", "note.md")); launch.assert_not_called()
            self.assertEqual(p.said, "note.md")
            p.do(("link", "https://a"))
            self.assertEqual(launch.call_args[0][0][-2:], ["web", "https://a"])

    def test_table_in_columns_and_labels(self):
        p, ui = self.page, self.ui
        self.report.side_effect = None
        self.report.return_value = "| Key | Value |\n| --- | --- |\n| a\\|b | [doc](https://b) |\n| c | |"
        p.do(("read", self.chat))
        def table(w):
            return [("".join(word for word, _ in parts), action) for parts, action in p.laid_out(w)]
        self.assertEqual(table(40), [("Key │ Value", None), ("────┼──────", None), ("a|b │ doc  ", ("link", "https://b")),
                                     ("────┼──────", None), ("c   │      ", None)])
        self.assertEqual(p.laid_out(40)[0][0][0], ("Key", "1;" + ui.GREEN))
        self.assertEqual(table(10), [("Key: a|b", None), ("Value: doc", ("link", "https://b")), ("", None), ("Key: c", None)])

    def test_each_page_owns_its_drafts_and_suggestions(self):
        other = type(self.page)(None)
        self.page.drafts["A"] = "unsent"
        self.page.extra.append(self.choice)
        self.assertEqual((other.drafts, other.extra), ({}, []))

    def test_deferred_suggestions_keep_their_answer(self):
        p, a, b = self.page, self.chat, self.helper
        a["state"] = "finished"
        ideas = self.stub("ideas", return_value=[self.choice])
        with mock.patch.object(self.module.threading, "Thread") as worker:
            p.do(("tell", a))
            worker.return_value.start.assert_called_once_with()
            p.do(("read", b))
            self.assertEqual((p.words, p.thinking), ("answer B", True))
            worker.call_args[1]["target"]()
        ideas.assert_called_once_with(a, "answer A")
        self.assertEqual((p.extra, p.thinking), ([], False))

    def test_whole_chat_and_reply_choices(self):
        p, a = self.page, self.chat
        p.do(("read", a))
        self.assertIn(("Whole chat", "whole"), p.buttons())
        with mock.patch("ais.talk", return_value=[(True, "Question"), (False, "Reply")]) as talk:
            p.do("whole")
            self.assertEqual(p.top, 10 ** 6)
            self.assertEqual(["".join(s for s, _ in row) for row, _ in p.lines(60)[-6:]], ["You", "Question", "", "Kiro", "Reply", ""])
            self.assertIn(("Last answer", "whole"), p.buttons())
            p.lines(60); talk.assert_called_once_with("Kiro", "A")
        p.do("whole"); self.assertEqual(p.top, 0)
        p.do(("tell", a))
        options = [("".join(s for s, _ in row), action) for row, action in p.lines(60) if action]
        self.assertEqual(options, [("1  Continue → Go on.", ("take", self.choice)), ("✎  Write my own…", ("own",))])
        self.assertIn(("What it said", ("read", a)), p.buttons())

    def test_draft_paste_and_caret(self):
        p = self.page
        p.do(("tell", self.chat))
        p.typed(("paste", "a界\nx")); p.typed(("key", "left")); p.typed(("text", "!"))
        self.assertEqual((p.text, p.at, p.boxed(4), p.caret), ("a界 !x", 4, ["a界 ", "!x"], (1, 1)))
        p.typed(("key", "esc")); p.do(("read", self.helper))
        self.assertEqual(p.text, "")
        p.do("back"); p.do(("tell", self.chat))
        self.assertEqual((p.text, p.at), ("a界 !x", 5))

    def test_draw_and_send(self):
        p, chat = self.page, self.helper
        with mock.patch.dict(os.environ, COLUMNS="80", LINES="24"), mock.patch.object(self.ui.UI, "flush"):
            p.ui = self.ui.UI("agents")
            p.do(("read", chat)); p.typed(("text", "hello")); p.draw()
            actions = [hit[-1] for hit in p.ui.hits]
            self.assertEqual(p.ui.cursor, (9, 22))
            for action in ("send", ("own",), ("take", self.choice), "back"):
                self.assertIn(action, actions)
            tell = self.stub("tell", side_effect=["Could not send", "Sent"])
            p.typed(("key", "enter"))
            self.assertEqual((p.said, p.text, p.at), ("Could not send", "hello", 5))
            p.do("back"); p.do(("tell", chat))
            self.assertEqual(p.text, "hello")
            p.do("send")
            self.assertEqual((p.said, p.text, p.at, p.drafts[chat["id"]]), ("Sent", "", 0, ""))
            self.assertEqual(tell.call_args_list, [mock.call(chat, "hello")] * 2)
            take = self.stub("take", return_value="Answered")
            p.typed(("text", "1"))
            take.assert_called_once_with(chat, self.choice)
            self.assertEqual(p.said, "Answered")
