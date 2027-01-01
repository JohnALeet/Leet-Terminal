"""The Agents page."""
import os, re, subprocess, sys, threading, time
from agents import HOME, WORK, WAIT, DONE, SEEN, LOOK, OTHER_LOOK, NOWHERE, agents, ideas, looked, options, rename, report, run, show, stop, take, tell, went

def page():
    from page import Page
    from programs import BIN, tab
    from saved import chat_command
    from ui import ago, cut, width
    from ui import GREEN, TEXT, DIM, BOLD, AMBER, RED, BLUE, TILE, PANEL, PHONE
    fancy = not PHONE
    CODE, CODE_BACK = "38;2;200;222;190", "48;2;24;30;27"
    COLOURS = {WORK: GREEN, WAIT: AMBER, DONE: BLUE, SEEN: AMBER}

    def badge(ai):
        icon, c, short = LOOK.get(ai, OTHER_LOOK)
        return f" {icon if fancy else short} {ai} ", "1;38;2;16;20;18;48;2;%d;%d;%d" % c

    INLINE = re.compile(r"(`+)(.+?)\1|\*\*(.+?)\*\*|__(.+?)__|(?<![\w*])\*(?!\s)([^*\n]+?)\*(?![\w*])|!?\[([^\]]*)\]\(([^)\s]+)[^)]*\)|(https?://[^\s)>\]]+)")
    def spans(s, style=TEXT):
        """[(words, style, link)]"""
        got, at = [], 0
        for m in INLINE.finditer(s):
            got.append((s[at:m.start()], style, None))
            at = m.end()
            if m[2]: got.append((m[2], CODE + ";" + CODE_BACK, None))
            elif m[3] or m[4]: got += [(a, "1;" + b if not b.startswith("1;") else b, l) for a, b, l in spans(m[3] or m[4], BOLD if style == TEXT else style)]
            elif m[5]: got += [(a, "3;" + b, l) for a, b, l in spans(m[5], style)]
            elif m[7]: got.append((m[6] or m[7], "4;" + BLUE, m[7]))
            else: got.append((m[8], "4;" + BLUE, m[8]))
        return [g for g in got + [(s[at:], style, None)] if g[0]]

    def wrap(parts, w):
        """Rows of [(words, style)] no wider than w, and the first link in each. Long words are broken, never cut."""
        rows, row, used, link, w = [], [], 0, None, max(4, w)
        for text, style, l in parts:
            for word in re.findall(r"\s+|\S+", text):
                if word.isspace():
                    word = " "
                    if not used:
                        continue
                while word:
                    if used + width(word) <= w:
                        row.append((word, style)); used += width(word); link = link or l
                        break
                    if word == " " or used and (width(word) <= w or used > w * 2 // 3):
                        rows.append((row, link)); row, used, link = [], 0, None
                        if word == " ":
                            break
                        continue
                    n = 0
                    while n < len(word) and used + width(word[:n + 1]) <= w:
                        n += 1
                    row.append((word[:max(1, n)], style)); word = word[max(1, n):]; link = link or l
                    rows.append((row, link)); row, used, link = [], 0, None
        return rows + [(row, link)] if row or not rows else rows

    def markdown(text, w):
        """Page rows [(parts, action)] for a Markdown text."""
        out, code = [], None
        def add(parts, w_, lead=(), hang=None):
            for k, (row, link) in enumerate(wrap(parts, w_)):
                out.append((list(lead if k == 0 else (hang if hang is not None else [(" " * sum(width(a) for a, _ in lead), "")])) + row, ("link", link) if link else None))
        def space():
            if out and out[-1][0]:
                out.append(([], None))
        lines, i = text.replace("\t", "    ").split("\n"), 0
        while i < len(lines):
            l = lines[i]
            i += 1
            fence = re.match(r"\s*(`{3,}|~{3,})\s*(\w*)", l)
            if code is not None:
                if fence and fence[1][0] == code[0]:
                    code = None
                    out.append(([(" " * w, CODE_BACK)], None)); space()
                    continue
                rest = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", l)
                while True:                                # code keeps its spaces; a long line goes on below
                    n = len(rest)
                    while width(rest[:n]) > w - 2:
                        n -= 1
                    n = max(n, 1)
                    out.append(([(" " + rest[:n] + " " * max(0, w - 1 - width(rest[:n])), CODE + ";" + CODE_BACK)], None))
                    rest = rest[n:]
                    if not rest:
                        break
                    rest = "  " + rest if w > 12 else rest
                continue
            if fence:
                space(); code = fence[1]
                out.append(([(cut(" " + fence[2], w).ljust(w), DIM + ";" + CODE_BACK)], None))
                continue
            if "|" in l and i < len(lines) and re.fullmatch(r"\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-+:?\s*)*\|?\s*", lines[i]):
                cells = lambda s: [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", re.sub(r"^\s*\||\|\s*$", "", s))]
                head, body = cells(l), []
                i += 1
                while i < len(lines) and "|" in lines[i]:
                    body.append(cells(lines[i])); i += 1
                n = len(head)
                body = [(b + [""] * n)[:n] for b in body]
                plain = lambda s: sum(width(a) for a, _, _ in spans(s))
                need = [max([plain(r[k]) for r in [head] + body] + [3]) for k in range(n)]
                room = w - 3 * (n - 1)
                space()
                if room >= 9 * n or sum(need) <= room:
                    size = need[:]
                    while sum(size) > room:
                        size[size.index(max(size))] -= 1
                    for q, r in enumerate([head] + body):
                        made = [wrap(spans(c, "1;" + GREEN if q == 0 else TEXT), size[k]) for k, c in enumerate(r)]
                        for y in range(max(map(len, made))):
                            parts, link = [], None
                            for k, m in enumerate(made):
                                row, l_ = m[y] if y < len(m) else ([], None)
                                link = link or l_
                                parts += row + [(" " * (size[k] - sum(width(a) for a, _ in row)), "")] + ([(" │ ", DIM)] if k < n - 1 else [])
                            out.append((parts, ("link", link) if link else None))
                        out.append(([("─┼─".join("─" * v for v in size), DIM if q == 0 else "38;2;58;68;60")], None)) if q < len(body) else None
                else:                                      # too narrow for columns: each row as a little list
                    for r in body:
                        for h, c in zip(head, r):
                            c and add([(h + ": ", "1;" + GREEN, None)] + spans(c), w)
                        space()
                space()
                continue
            m = re.match(r"\s{0,3}(#{1,6})\s+(.*?)\s*#*$", l)
            if m:
                space()
                add(spans(m[2], "1;" + (GREEN if len(m[1]) < 3 else BOLD)), w)
                if len(m[1]) < 3:
                    out.append(([("─" * min(w, max(8, width(m[2]))), DIM)], None))
                continue
            if re.fullmatch(r"\s*([-*_])(\s*\1){2,}\s*", l):
                space(); out.append(([("─" * w, DIM)], None)); space()
                continue
            m = re.match(r"(\s*)([-*+]|\d{1,3}[.)])\s+(.*)", l)
            if m:
                deep = min(len(m[1]) // 2, 4) * 2
                sign, rest = m[2] if m[2][0].isdigit() else "•" if deep == 0 else "◦", m[3]
                box = re.match(r"\[([ xX])\]\s+(.*)", rest)
                if box:
                    sign, rest = "☑" if box[1] != " " else "☐", box[2]
                add(spans(rest), w - deep - width(sign) - 1, [(" " * deep, ""), (sign + " ", "1;" + GREEN)])
                continue
            m = re.match(r"\s*>\s?(.*)", l)
            if m:
                add(spans(m[1], DIM), w - 2, [("▎ ", GREEN)], [("▎ ", GREEN)])
                continue
            if not l.strip():
                space()
                continue
            while i < len(lines) and lines[i].strip() and not l.endswith("  ") and not re.match(r"\s*([-*+]\s|\d{1,3}[.)]\s|#{1,6}\s|>|`{3}|~{3}|\|)", lines[i]) and "|" not in lines[i]:
                l += " " + lines[i].strip(); i += 1        # lines of one paragraph
            add(spans(l.strip()), w)
        while out and not out[-1][0]:
            out.pop()
        return out

    class Agents(Page):
        """Every AI at work here: what it does, whether it needs you, and ways to direct it."""
        title, every, only = "Agents", 3, None
        view, chat, text, at, words, extra = "", None, "", 0, "", []    # view: "", tell or read
        drafts, thinking, made, whole, looking, laid, talk = {}, False, None, False, False, None, None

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
                return [("‹ All agents", "back"), ("Go to it", ("open", a))] + ([("What it said", ("read", a))] if self.view == "tell" else [("Last answer" if self.whole else "Whole chat", "whole")] * bool(a["chat"] and not a["parent"])) + self.tools(a)
            need = sum(map(self.needs, self.rows))
            return [("All" if self.only else "● All", "all"), (("● " if self.only == "now" else "") + "At work", "now"), (("● " if self.only == "need" else "") + f"Need you ({need})", "need")] + [("Float over other windows", "float")] * (sys.platform == "darwin")

        def tools(self, a):
            return [("Rename", ("name", a))] + [("Change AI…", ("change", a))] * (not a["parent"] and a["kind"] != "run") + [("Stop", ("stop", a), RED)] * (a["state"] == WORK)

        def head(self, r, w, pad=""):
            """Its sign, name and state; then what, where and when."""
            label, style = badge(r["ai"])
            if r["parent"]:
                label = label.rstrip() + " helper "
            colour, state = COLOURS.get(r["state"], DIM), r["state"]
            if len(pad) + width(label) + width(state) + 4 > w:
                label = label[:3] + " "
            room = w - len(pad) - width(label) - width(state) - 5
            rows = [[(pad, ""), (label, style), (" ", ""), (cut(r["name"], room), "1;" + TEXT), ("  ● " + state, colour)]] if room >= 14 else [[(pad, ""), (label, style), ("  ● " + state, colour)], [(pad, ""), (cut(r["name"], w - len(pad)), "1;" + TEXT)]]
            what = " · ".join(x for x in (r["model"], os.path.basename(r["folder"]), "for the chat above" if r["parent"] and not self.view else "", ago(r["time"]), "" if r["app"] in ("", "Ghostty", "tmux") else "in " + r["app"]) if x)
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
                for name, text, style in (("Now: ", r["doing"], TEXT), ("For you: ", r["review"], AMBER), ("", r["tests"], RED if "✗" in r["tests"] else GREEN), ("Said: ", r["said"], TEXT)):
                    if text:
                        got = wrap(spans(name + text, style), w - len(pad) - 2)
                        for k, (row, _) in enumerate(got[:2]):
                            out.append(([(pad + "  ", "")] + row + ([(" …", DIM)] if k == 1 and len(got) > 2 else []), ("read", r)))
                if r["files"]:
                    out.append(([(pad + "  Changed: ", DIM), (cut(", ".join(map(os.path.basename, r["files"][-6:])), w - len(pad) - 12), BLUE)], ("files", r)))
                row, used = [(pad + "  ", "")], len(pad) + 2
                for label, action, *c in [("Go to it", ("open", r)), ("Tell it…", ("tell", r)), ("Read", ("read", r))] + self.tools(r):
                    if used + width(label) + 3 > w and len(row) > 1:
                        out.append((row, None)); row, used = [(pad + "  ", "")], len(pad) + 2
                    row.append((label, (c or [GREEN])[0], action)); used += width(label) + 3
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

        def inside(self, w):
            a, w = self.chat, min(w, 110)
            out = [(r, None) for r in self.head(a, w)] + [([], None)]
            for name, text, style in (("Now: ", a["doing"], TEXT), ("For you: ", a["review"], AMBER), ("", a["tests"], RED if "✗" in a["tests"] else GREEN)):
                if text:
                    out += [(row, None) for row, _ in wrap(spans(name + text, style), w)]
            if out[-1][0]:
                out.append(([], None))
            if self.view == "tell":
                out.append(([("Click one to send it, press its number, or write your own below.", DIM)], None))
                for n, o in enumerate(self.choices(), 1):
                    for k, (row, _) in enumerate(wrap([(o[0], "1;" + (RED if o[1] == "stop" else TEXT), None)] + ([(" → " + o[2], DIM, None)] if o[1] == "say" and o[2].rstrip(".") != o[0] else []), w - 4)):
                        out.append(([(f"{n if n < 10 else ' '}  " if k == 0 else "   ", GREEN)] + row, ("take", o)))
                if self.thinking:
                    out.append(([("   An AI is thinking of more…", DIM)], None))
                out += [([("✎  Write my own…", "1;" + GREEN)], ("own",)), ([], None)]
                if self.words:
                    out += [([("It last said", "1;" + GREEN)], None)] + self.laid_out(w)
                return out
            if self.whole:
                return out + self.whole_chat(w)
            return out + (self.laid_out(w) if self.words else [([("It has said nothing yet." if a["chat"] or a["path"] else f"{a['ai']} does not save what it says where this page can read it. Go to it to see.", DIM)], None)]) + [([], None), ([("— the end —", DIM)], None)]

        def draw(self):
            if not self.view:
                return Page.draw(self)
            ui = self.ui
            ui.frame()
            real, w, closed = ui.h, ui.w, self.chat["state"] == "closed"
            # below: some of the options as buttons, then the box
            box = min(5, max(1, len(self.boxed(w - 6)))) + 2
            opts, rows, used = [], 1, 1
            if self.view == "read" and real > 16:
                for o in self.choices():
                    n = min(width(cut(o[0], 34)) + 3, w - 2)
                    if used + n > w:
                        rows, used = rows + 1, 1
                    if rows > (2 if real < 30 else 3):
                        rows -= 1
                        break
                    opts.append(o); used += n
            high = box + (rows * (3 if ui.touch else 1) + 1 if opts else 0)
            self.title = "Tell it something" if self.view == "tell" else "The whole chat" if self.whole else "Its last answer"
            self.top_part(high)
            y = ui.h - high
            if opts:
                ui.fill(0, y, w, high - box, "")
                ui.put(0, y, "─" * w, "38;2;58;68;60")
                ui.buttons(1, y + 1, [(cut(o[0], 34), ("take", o), RED if o[1] == "stop" else GREEN) for o in opts])
            y = ui.h - box
            ui.fill(0, y, w, box, PANEL)
            label = "It is closed" if closed else "Reply" + (" through its chat" if self.chat["parent"] else "") + (" (instead of choosing an answer)" if self.chat["state"] in (WAIT, SEEN) else "")
            ui.put(1, y, cut(label, w - 28), "1;" + GREEN + ";" + PANEL)
            hint = "Return sends, Esc goes back"
            w > 60 and ui.put(w - width(hint) - 1, y, hint, DIM + ";" + PANEL)
            lines, (cx, cy) = self.boxed(w - 6), self.caret
            first = max(0, cy - (box - 3))
            for k in range(box - 2):
                ui.put(1, y + 1 + k, " " * (w - 2), TILE)
                ui.put(2, y + 1 + k, ("❯ " if k + first == 0 else "  ") + (lines[k + first] if k + first < len(lines) else ""), TEXT + ";" + TILE)
            ui.hit(1, y + 1, w - 2, ("own",), box - 2)
            if self.text:
                ui.button(max(1, w - 8), y + box - 1, "Send", "send")
            else:
                ui.put(4, y + 1, cut("Write here", w - 8), DIM + ";" + TILE)
            if self.said and time.time() - self.said_at < 9:
                ui.put(1, y + box - 1, cut(self.said, w - 11), AMBER + ";" + PANEL)
            if not closed:
                ui.cursor = (min(4 + cx, w - 2), y + 1 + cy - first)
            ui.flush()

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
            self.words = report(a)
            self.text = self.drafts.get(a["id"], "")
            self.at = len(self.text)
            if view == "read" or a["state"] == DONE:
                looked(a)
            if view == "tell" and a["state"] not in (WAIT, SEEN, WORK) and not self.extra and not self.thinking:
                self.thinking = True
                def think():
                    try:
                        got = ideas(a, self.words)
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

        def do(self, a):
            if a in ("all", "now", "need"):
                self.only = None if a == "all" else a
            elif a == "back":
                self.drafts = {**self.drafts, self.chat["id"]: self.text}
                self.view, self.chat, self.text, self.top, self.title, self.extra = "", None, "", 0, "Agents", []
            elif a == "whole":
                self.whole, self.top = not self.whole, 10 ** 6 if not self.whole else 0
            elif a == "float":
                run(BIN + "leet", "agents-panel")
            elif a == "send":
                self.busy("Sending…")
                said = tell(self.chat, self.text)
                if said == "Sent":
                    self.text, self.at = "", 0
                    self.drafts = {**self.drafts, self.chat["id"]: ""}
                self.after_sending(self.chat, said)
            elif a[0] == "own":
                self.say("Type your message, then press Return.")
            elif a[0] == "take":
                self.busy("Sending…")
                self.after_sending(self.chat, take(self.chat, a[1]))
            elif a[0] in ("tell", "read"):
                self.enter(a[0], a[1])
            elif a[0] == "link":
                if re.match(r"https?://", a[1]):
                    subprocess.Popen([BIN + "leet", "web", a[1]], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
                said = show(a[1])
                if said == NOWHERE and a[1]["ai"] == "Claude Code" and not a[1]["parent"] and self.ui.choose("This chat has no terminal here. Open it in a new tab?", [("Open a copy in a new tab", 1), ("Not now", 0)]):
                    said = "Opened in a new tab" if tab(chat_command(a[1]["id"], copy=True), a[1]["folder"]) else "This terminal has no tabs of its own"
                self.say(said)
                self.refresh()

        def change(self, a):
            """Another model, or another AI that takes the work over."""
            import ais, handover, shutil
            from recent_sessions import ident, sessions
            me = a["ai"].replace(" Code", "")
            others_ = [(f"{name}: takes the work over in a new tab", ("ai", i)) for i, (exe, name, firm, _) in enumerate(ais.AIS) if name != me and shutil.which(exe)]
            models = [(f"{n}: the same chat, another Claude model", ("model", n.lower())) for n in ("Opus", "Sonnet", "Haiku")] if me == "Claude" and a["state"] not in (WAIT, SEEN) else []
            pick = self.ui.choose("Who should do this?", others_ + models)
            if not pick:
                return
            if pick[0] == "model":
                return self.after_sending(a, tell(a, "/model " + pick[1]))
            row = next((r for r in sessions(40) if a["chat"] and ident(r[5]) == a["chat"]), None) or (a["time"], me, a["name"], a["folder"], [], chat_command(a["chat"]) if me == "Claude" else a["ai"].lower())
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

    return Agents
