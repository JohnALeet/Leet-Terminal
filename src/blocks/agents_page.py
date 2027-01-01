"""The Agents page."""
import os, re, subprocess, sys, threading, time
from agents import HOME, WORK, WAIT, DONE, SEEN, LOOK, OTHER_LOOK, NOWHERE
from agents import agents, ideas, looked, options, rename, report, run, show, stop, take, tell, went
from agents_markdown import markdown, spans, wrap
from page import Page
from programs import BIN, tab
from saved import chat_command
from ui import ago, cut, width
from ui import GREEN, TEXT, DIM, BOLD, AMBER, RED, BLUE, TILE, PANEL, PHONE

COLOURS = {WORK: GREEN, WAIT: AMBER, DONE: BLUE, SEEN: AMBER}

def badge(ai):
    icon, c, short = LOOK.get(ai, OTHER_LOOK)
    return f" {short if PHONE else icon} {ai} ", "1;38;2;16;20;18;48;2;%d;%d;%d" % c

def status(chat):
    tests = chat["tests"]
    return (("Now: ", chat["doing"], TEXT), ("For you: ", chat["review"], AMBER), ("", tests, RED if "✗" in tests else GREEN))

class Agents(Page):
    """Every AI at work here: what it does, whether it needs you, and ways to direct it."""
    title, every = "Agents", 3

    def __init__(self, ui):
        self.only, self.view, self.chat = None, "", None
        self.text, self.at, self.words = "", 0, ""
        self.drafts, self.extra, self.made = {}, [], None
        self.thinking, self.whole, self.looking = False, False, False
        self.laid, self.talk = None, None
        super().__init__(ui)

    def load(self):
        """The page's own clock comes here. It looks in the background, so that typing never waits."""
        if not hasattr(self, "rows"):
            self.rows = agents()
        elif not self.looking:
            self.looking = True
            def go():
                try:
                    self.refresh()
                finally:
                    self.looking = False
            threading.Thread(target=go, daemon=True).start()

    def refresh(self):
        self.rows = agents()
        chat = self.chat
        if chat:
            now = next((r for r in self.rows if r["id"] == chat["id"]), None)
            changed = now and (now["time"] != chat["time"] or now["state"] != chat["state"])
            if self.chat is not chat:                  # you went somewhere else meanwhile
                return
            self.chat = now or {**chat, "state": "closed", "doing": "", "review": ""}
            if changed:
                self.words, self.made = report(self.chat), None
                if now["state"] == DONE:               # it is on the screen: you see it
                    looked(now)

    def needs(self, r): return r["state"] == WAIT or bool(r["review"])

    def buttons(self):
        if self.view:
            a = self.chat
            row = [("‹ All agents", "back"), ("Go to it", ("open", a))]
            if self.view == "tell":
                row.append(("What it said", ("read", a)))
            elif a["chat"] and not a["parent"]:
                row.append(("Last answer" if self.whole else "Whole chat", "whole"))
            return row + self.tools(a)
        need = sum(map(self.needs, self.rows))
        row = [("All" if self.only else "● All", "all"), (("● " if self.only == "now" else "") + "At work", "now"),
               (("● " if self.only == "need" else "") + f"Need you ({need})", "need")]
        if sys.platform == "darwin":
            row.append(("Float over other windows", "float"))
        return row

    def tools(self, a):
        row = [("Rename", ("name", a))]
        if not a["parent"] and a["kind"] != "run":
            row.append(("Change AI…", ("change", a)))
        if a["state"] == WORK:
            row.append(("Stop", ("stop", a), RED))
        return row

    def head(self, r, w, pad=""):
        """Its sign, name and state; then what, where and when."""
        label, style = badge(r["ai"])
        if r["parent"]:
            label = label.rstrip() + " helper "
        colour, state = COLOURS.get(r["state"], DIM), r["state"]
        if len(pad) + width(label) + width(state) + 4 > w:
            label = label[:3] + " "
        room = w - len(pad) - width(label) - width(state) - 5
        row = [(pad, ""), (label, style)]
        dot = ("  ● " + state, colour)
        if room >= 14:
            rows = [row + [(" ", ""), (cut(r["name"], room), "1;" + TEXT), dot]]
        else:
            rows = [row + [dot], [(pad, ""), (cut(r["name"], w - len(pad)), "1;" + TEXT)]]
        helper = "for the chat above" if r["parent"] and not self.view else ""
        app = "" if r["app"] in ("", "Ghostty", "tmux") else "in " + r["app"]
        what = " · ".join(filter(None, (r["model"], os.path.basename(r["folder"]), helper, ago(r["time"]), app)))
        return rows + [[(pad, ""), (cut(what, w - len(pad)), DIM)]]

    def lines(self, w):
        if self.view:
            return self.inside(w)
        out = []
        for r in self.rows:
            if self.only == "now" and r["state"] != WORK or self.only == "need" and not self.needs(r):
                continue
            pad = "   " if r["parent"] else ""
            out += [(row, ("read", r)) for row in self.head(r, w, pad)]
            for name, text, style in status(r) + (("Said: ", r["said"], TEXT),):
                if text:
                    got = wrap(spans(name + text, style), w - len(pad) - 2)
                    for k, (row, _) in enumerate(got[:2]):
                        out.append(([(pad + "  ", "")] + row + ([(" …", DIM)] if k == 1 and len(got) > 2 else []), ("read", r)))
            if r["files"]:
                files = ", ".join(map(os.path.basename, r["files"][-6:]))
                out.append(([(pad + "  Changed: ", DIM), (cut(files, w - len(pad) - 12), BLUE)], ("files", r)))
            row, used = [(pad + "  ", "")], len(pad) + 2
            actions = [("Go to it", ("open", r)), ("Tell it…", ("tell", r)), ("Read", ("read", r))] + self.tools(r)
            for label, action, *colour in actions:
                if used + width(label) + 3 > w and len(row) > 1:
                    out.append((row, None)); row, used = [(pad + "  ", "")], len(pad) + 2
                row.append((label, colour[0] if colour else GREEN, action)); used += width(label) + 3
            out += [(row, None), ([], None)]
        return out or [([("No AI is running here now." if not self.rows else "None like that now.", DIM)], None)]

    # ---- one agent: its answer, what you could say, and a box to write in
    def choices(self):
        if self.chat["state"] == "closed":
            return []
        if self.made is None:
            self.made = options(self.chat, self.words)
        return self.made + (self.extra if self.chat["state"] not in (WAIT, SEEN) else [])

    def laid_out(self, w):
        """Its answer as rows, worked out once for each width."""
        if not self.laid or self.laid[0] != (self.words, w):
            self.laid = (self.words, w), markdown(self.words, w)
        return self.laid[1]

    def whole_chat(self, w):
        key = (self.chat["id"], self.chat["time"], w)
        if not self.talk or self.talk[0] != key:
            import ais
            out = []
            for me, said in ais.talk(self.chat["ai"].replace(" Code", ""), self.chat["chat"])[-40:]:
                out += [([("You" if me else self.chat["ai"], "1;" + (AMBER if me else GREEN))], None)] + markdown(said, w) + [([], None)]
            self.talk = key, out
        return self.talk[1]

    def tell_rows(self, w):
        out = [([("Click one to send it, press its number, or write your own below.", DIM)], None)]
        for n, option in enumerate(self.choices(), 1):
            label, kind, message = option
            parts = [(label, "1;" + (RED if kind == "stop" else TEXT), None)]
            if kind == "say" and message.rstrip(".") != label:
                parts.append((" → " + message, DIM, None))
            number = f"{n}  " if n < 10 else "   "
            for k, (row, _) in enumerate(wrap(parts, w - 4)):
                out.append(([(number if k == 0 else "   ", GREEN)] + row, ("take", option)))
        if self.thinking:
            out.append(([("   An AI is thinking of more…", DIM)], None))
        out += [([("✎  Write my own…", "1;" + GREEN)], ("own",)), ([], None)]
        if self.words:
            out += [([("It last said", "1;" + GREEN)], None)] + self.laid_out(w)
        return out

    def inside(self, w):
        a, w = self.chat, min(w, 110)
        out = [(r, None) for r in self.head(a, w)] + [([], None)]
        for name, text, style in status(a):
            if text:
                out.extend((row, None) for row, _ in wrap(spans(name + text, style), w))
        if out[-1][0]:
            out.append(([], None))
        if self.view == "tell":
            return out + self.tell_rows(w)
        if self.whole:
            return out + self.whole_chat(w)
        if self.words:
            out += self.laid_out(w)
        else:
            reason = "It has said nothing yet."
            if not (a["chat"] or a["path"]):
                reason = f"{a['ai']} does not save what it says where this page can read it. Go to it to see."
            out.append(([(reason, DIM)], None))
        return out + [([], None), ([("— the end —", DIM)], None)]

    def reply_buttons(self, w, height):
        """The suggestions that fit above the reply box, and the height to reserve."""
        buttons, rows, used = [], 1, 1
        if self.view == "read" and height > 16:
            for option in self.choices():
                label = cut(option[0], 34)
                size = min(width(label) + 3, w - 2)
                if used + size > w:
                    rows, used = rows + 1, 1
                if rows > (2 if height < 30 else 3):
                    rows -= 1
                    break
                buttons.append((label, ("take", option), RED if option[1] == "stop" else GREEN))
                used += size
        return buttons, rows * (3 if self.ui.touch else 1) + 1 if buttons else 0

    def draw(self):
        if not self.view:
            return Page.draw(self)
        ui = self.ui
        ui.frame()
        w, closed = ui.w, self.chat["state"] == "closed"
        box = min(5, max(1, len(self.boxed(w - 6)))) + 2
        buttons, extra = self.reply_buttons(w, ui.h)
        self.title = "Tell it something" if self.view == "tell" else "The whole chat" if self.whole else "Its last answer"
        self.top_part(box + extra)
        if buttons:
            y = ui.h - box - extra
            ui.fill(0, y, w, extra, "")
            ui.put(0, y, "─" * w, "38;2;58;68;60")
            ui.buttons(1, y + 1, buttons)
        self.reply_box(w, box, closed)
        ui.flush()

    def reply_box(self, w, box, closed):
        ui = self.ui
        y = ui.h - box
        ui.fill(0, y, w, box, PANEL)
        label = "It is closed" if closed else "Reply"
        if not closed:
            if self.chat["parent"]:
                label += " through its chat"
            if self.chat["state"] in (WAIT, SEEN):
                label += " (instead of choosing an answer)"
        ui.put(1, y, cut(label, w - 28), "1;" + GREEN + ";" + PANEL)
        if w > 60:
            hint = "Return sends, Esc goes back"
            ui.put(w - width(hint) - 1, y, hint, DIM + ";" + PANEL)
        lines, (cx, cy) = self.boxed(w - 6), self.caret
        first = max(0, cy - (box - 3))
        for k in range(box - 2):
            ui.put(1, y + 1 + k, " " * (w - 2), TILE)
            prompt = "❯ " if k + first == 0 else "  "
            ui.put(2, y + 1 + k, prompt + (lines[k + first] if k + first < len(lines) else ""), TEXT + ";" + TILE)
        ui.hit(1, y + 1, w - 2, ("own",), box - 2)
        if self.text:
            ui.button(max(1, w - 8), y + box - 1, "Send", "send")
        else:
            ui.put(4, y + 1, cut("Write here", w - 8), DIM + ";" + TILE)
        if self.said and time.time() - self.said_at < 9:
            ui.put(1, y + box - 1, cut(self.said, w - 11), AMBER + ";" + PANEL)
        if not closed:
            ui.cursor = (min(4 + cx, w - 2), y + 1 + cy - first)

    def top_part(self, high):
        """The heading, buttons and text above the box."""
        ui = self.ui
        ui.frame()
        ui.put(1, 0, self.title, "1;" + BOLD, ui.w - 2)
        y = ui.buttons(1, 1, self.buttons() + [("Close", "quit", DIM)]) + 1
        lines, room = self.lines(ui.w - 3), max(1, ui.h - y - high)
        self.top = max(0, min(self.top, len(lines) - room))
        for r, (parts, action) in enumerate(lines[self.top:self.top + room], y):
            over = action is not None and ui.over(0, r, ui.w)
            if over:
                ui.put(0, r, " " * ui.w, TILE)
            x = 1
            for words, style in parts:
                x = ui.put(x, r, words, style + (";" + TILE if over and "48;2" not in style else ""))
            if action is not None:
                ui.hits.insert(0, (0, r, ui.w, r + 1, action))
        if len(lines) > room:                          # where you are in it
            size = max(1, room * room // len(lines))
            at = (room - size) * self.top // max(1, len(lines) - room)
            for k in range(room):
                ui.put(ui.w - 1, y + k, "┃" if at <= k < at + size else "│", GREEN if at <= k < at + size else "38;2;58;68;60")

    def boxed(self, w):
        """Your words in lines of the box; self.caret is where the next letter goes."""
        lines, w, self.caret = [""], max(4, w), (0, 0)
        for i, ch in enumerate(self.text):
            if i == self.at:
                self.caret = (width(lines[-1]), len(lines) - 1)
            if width(lines[-1] + ch) > w:
                lines.append("")
                if i == self.at:
                    self.caret = (0, len(lines) - 1)
            lines[-1] += ch
        if self.at >= len(self.text):
            self.caret = (width(lines[-1]), len(lines) - 1)
        return lines

    def typed(self, e):
        if not self.view or e[0] not in ("text", "paste", "key"):
            return False
        t, i = self.text, self.at
        if e[0] == "text" and not t and self.view == "tell" and e[1].isdigit() and 0 < int(e[1]) <= min(9, len(self.choices())):
            self.do(("take", self.choices()[int(e[1]) - 1]))
        elif e[0] in ("text", "paste"):
            new = e[1].replace("\n", " ")
            self.text, self.at = t[:i] + new + t[i:], i + len(new)
        elif e[1] == "enter":
            t.strip() and self.do("send")
        elif e[1] in ("esc", "ctrl-c"):
            self.do("back")
        elif e[1] in ("up", "down", "pageup", "pagedown"):
            self.top += {"up": -1, "down": 1, "pageup": -10}.get(e[1], 10)
        elif e[1] == "backspace" and i:
            self.text, self.at = t[:i - 1] + t[i:], i - 1
        elif e[1] == "delete":
            self.text = t[:i] + t[i + 1:]
        elif e[1] == "ctrl-u":
            self.text, self.at = t[i:], 0
        elif e[1] in ("wordleft", "wordback"):
            j = len(re.sub(r"\S*\s*$", "", t[:i]))
            self.text, self.at = (t[:j] + t[i:] if e[1] == "wordback" else t), j
        elif e[1] == "wordright":
            self.at = i + len(re.match(r"\s*\S*", t[i:])[0])
        else:
            self.at = {"left": max(0, i - 1), "right": min(len(t), i + 1), "home": 0, "end": len(t), "selectall": len(t)}.get(e[1], i)
        return True

    def enter(self, view, a):
        if self.chat and self.chat["id"] != a["id"]:
            self.extra = []
        self.view, self.chat, self.top, self.made, self.whole = view, a, 0, None, False
        self.words = answer = report(a)
        self.text = self.drafts.get(a["id"], "")
        self.at = len(self.text)
        if view == "read" or a["state"] == DONE:
            looked(a)
        if view == "tell" and a["state"] not in (WAIT, SEEN, WORK) and not self.extra and not self.thinking:
            self.thinking = True
            def think():
                try:
                    got = ideas(a, answer)
                except Exception:
                    got = []
                if self.chat and self.chat["id"] == a["id"]:
                    self.extra = got
                self.thinking = False
            threading.Thread(target=think, daemon=True).start()

    def after_sending(self, a, said):
        """Say what came of it, once that is known."""
        self.say(said)
        if said == "Sent" and not a["parent"]:
            before = time.time() * 1000 - 3000
            threading.Thread(target=lambda: self.say(went(a, before)), daemon=True).start()
        self.refresh()

    def send(self):
        self.busy("Sending…")
        said = tell(self.chat, self.text)
        if said == "Sent":
            self.text, self.at = "", 0
            self.drafts[self.chat["id"]] = ""
        self.after_sending(self.chat, said)

    def open_chat(self, chat):
        said = show(chat)
        if said == NOWHERE and chat["ai"] == "Claude Code" and not chat["parent"]:
            choices = [("Open a copy in a new tab", 1), ("Not now", 0)]
            if self.ui.choose("This chat has no terminal here. Open it in a new tab?", choices):
                opened = tab(chat_command(chat["id"], copy=True), chat["folder"])
                said = "Opened in a new tab" if opened else "This terminal has no tabs of its own"
        self.say(said)
        self.refresh()

    def do(self, a):
        if a in ("all", "now", "need"):
            self.only = None if a == "all" else a
        elif a == "back":
            self.drafts[self.chat["id"]] = self.text
            self.view, self.chat, self.text, self.top, self.title, self.extra = "", None, "", 0, "Agents", []
        elif a == "whole":
            self.whole = not self.whole
            self.top = 10 ** 6 if self.whole else 0
        elif a == "float":
            run(BIN + "leet", "agents-panel")
        elif a == "send":
            self.send()
        elif a[0] == "own":
            self.say("Type your message, then press Return.")
        elif a[0] == "take":
            self.busy("Sending…")
            self.after_sending(self.chat, take(self.chat, a[1]))
        elif a[0] in ("tell", "read"):
            self.enter(a[0], a[1])
        elif a[0] == "link":
            if re.match(r"https?://", a[1]):
                subprocess.Popen([BIN + "leet", "web", a[1]], start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                self.say(a[1])
        elif a[0] == "name":
            new = self.ui.ask("Its name", a[1]["name"], "Return keeps it. Empty: its own name again")
            if new is not None:
                self.say(rename(a[1], new))
                self.refresh()
        elif a[0] == "change":
            self.change(a[1])
        elif a[0] == "stop":
            if self.ui.choose(f"Stop {a[1]['name']}? The chat stays.", [("Stop it", 1), ("Let it work", 0)]):
                self.say(stop(a[1]))
        elif a[0] == "files":
            self.ui.choose("It changed", [(f.replace(HOME, "~"), 0) for f in a[1]["files"][-20:]])
        elif a[0] == "open":
            self.open_chat(a[1])

    def change(self, a):
        """Another model, or another AI that takes the work over."""
        import ais, handover, shutil
        from recent_sessions import ident, sessions
        me = a["ai"].replace(" Code", "")
        choices = [(f"{name}: takes the work over in a new tab", ("ai", i)) for i, (exe, name, _, _) in enumerate(ais.AIS)
                   if name != me and shutil.which(exe)]
        if me == "Claude" and a["state"] not in (WAIT, SEEN):
            choices.extend((f"{n}: the same chat, another Claude model", ("model", n.lower())) for n in ("Opus", "Sonnet", "Haiku"))
        pick = self.ui.choose("Who should do this?", choices)
        if not pick:
            return
        if pick[0] == "model":
            return self.after_sending(a, tell(a, "/model " + pick[1]))
        row = next((r for r in sessions(40) if a["chat"] and ident(r[5]) == a["chat"]), None)
        if not row:
            command = chat_command(a["chat"]) if me == "Claude" else a["ai"].lower()
            row = a["time"], me, a["name"], a["folder"], [], command
        h = handover.Handover(self.ui)                     # it shows what will be told, and asks before anything leaves
        h.do(("chat", row))
        h.draw()
        h.do(("to", pick[1]))
        if h.after is None:
            h.run()
        if h.after:
            self.after = h.after
        elif h.after == ():
            self.say("It has the work now, in a new tab. The old chat is still open.")
