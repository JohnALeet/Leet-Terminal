"""leet find: anything, from one line."""
import glob, os, re, shlex, sys, threading
import themes
from attach import Attach
from base import HOME
from keys import keys
from opener import later
from programs import out, tab
from projects import open_project, projects, visit
from prompts import Prompts
from ui import width, cut, clean, ago, short, GREEN, TEXT, DIM, AMBER, BLUE

class Find(Attach):
    title, every = "Find anything", 9999
    at, files, words, stamp, looking, said_for, said_there = 0, [], "", 0, False, None, []

    def load(self):
        import recent_sessions
        self.target = sys.argv[2] if len(sys.argv) > 2 else ""
        self.chosen, self.found, self.asked = (), [], 0
        self.things = []
        for head, key, command, what in keys():
            if command and command != "find":
                self.things.append(("Do", what, key, ("leet", command)))
        for name in sorted("files web sysinfo processes usage agents resume computers notes git layout attach".split()):
            self.things.append(("Do", {"resume": "All Claude chats", "sysinfo": "Processor, memory, network", "processes": "Running programs", "usage": "Claude limits and tokens", "layout": "Shape of your tabs", "web": "Web page in a block", "files": "Browse files", "git": "Git: changes, commit, push", "computers": "Your other computers", "notes": "Your notes", "attach": "Attach files", "agents": "AI agents at work"}[name], name, ("leet", name)))
        s = themes.settings()
        for n in sorted(k[6:] for k, v in s.items() if k.startswith("saved-") and v != "-"):
            self.things += [("Do", f"Theme: {n} (yours)", "", ("leet", "theme " + n)), ("Do", f"Try {n} for a minute", "goes back by itself", ("leet", "theme try " + n))]
        for n in ("sci-fi", "warhammer", "fantasy", "horror", "old-west", "neon-80s", "art", "places", "all"):
            self.things.append(("Do", f"Wallpapers: {n.replace('-', ' ')}" + " only" * (n != "all"), "", ("leet", "wallpapers " + n)))
        for t in ("pixel", "clean", "leet", "steel"):
            self.things.append(("Do", f"Theme: {t}", "", ("leet", "theme " + t)))
        if themes.minimal():
            for n, v in themes.BOXES.items():
                self.things.append(("Do", f"Text box: {n}", v[3], ("leet", "box " + n)))
        threading.Thread(target=self.gather, args=(recent_sessions,), daemon=True).start()

    def gather(self, recent):
        """Slower things, while you already type."""
        more = [("Project", os.path.basename(p), short(p), ("project", p)) for _, p in projects()]
        self.things = self.things + more
        for find in (self.papers, lambda: self.talks(recent), self.typed_before, self.all_said):
            try:                                           # one that fails does not keep the others away
                self.things = self.things + (find() or [])
            except Exception:
                pass
        self.stamp += 1

    def papers(self):
        more = []
        for p in glob.glob(HOME + "/Notes/**/*.md", recursive=True):
            more.append(("Note", os.path.basename(p)[:-3], os.path.basename(os.path.dirname(p)), ("note", p)))
        for p in glob.glob(Prompts.DIR + "*.md"):
            more.append(("Prompt", os.path.basename(p)[:-3], cut(open(p, encoding="utf-8", errors="replace").read().replace("\n", " "), 80), ("prompt", p)))
        return more

    def talks(self, recent):
        return [("Chat", clean(r[2]), f"{r[1]} · {os.path.basename(r[3])} · {ago(r[0])}", ("run", r[5], r[3])) for r in recent.sessions(60)]

    def typed_before(self):
        hist, seen, all_ = [], set(), []
        for n in (".bash_history", ".zsh_history"):        # the last of these comes first
            try:
                all_ += open(f"{HOME}/{n}", encoding="utf-8", errors="replace").read().split("\n")[-4000:]
            except OSError:
                pass
        for l in reversed(all_):
            l = re.sub(r"^: \d+:\d+;", "", l).strip()
            if 2 < len(l) < 200 and l not in seen and not re.match(r"#\d+$", l) and not re.search(r"(?i)key|token|secret|passw", l):
                seen.add(l)
                hist.append(("Command", clean(l), "typed before", ("type", l)))
        return hist[:1500]

    def all_said(self):
        import chats                                       # everything said in every chat
        chats.fill()
        self.said_for = None

    def results(self):
        each = self.words.lower().split()
        if not each:
            return [t for t in self.things if t[0] == "Do"][:8] + [t for t in self.things if t[0] == "Project"][:5] + [t for t in self.things if t[0] == "Chat"][:6]
        order = ["Do", "Project", "Chat", "Note", "Prompt", "File", "Command"]
        hits = [t for t in self.things if all(x in (t[1] + " " + t[2]).lower() for x in each)]
        hits.sort(key=lambda t: (not t[1].lower().startswith(each[0]), not all(x in t[1].lower() for x in each), order.index(t[0])))
        few, count = [], {}
        for t in hits:
            count[t[0]] = count.get(t[0], 0) + 1
            if count[t[0]] <= 6:
                few.append(t)
        if len(self.words.strip()) > 2 and self.said_for != self.words:
            self.said_for = self.words
            try:
                import chats
                had = {t[3][1] for t in few if t[0] == "Chat"}
                self.said_there = [("Said", clean(re.sub("[\x01\x02]", "", f["line"])), f"{clean(f['title'])[:40]} · {os.path.basename(f['folder'])} · {f['ai']} · {ago(f['t'])}", ("run", f["command"], f["folder"])) for f in chats.search(self.words, 8) if f["command"] not in had]
            except Exception:                              # no index yet
                self.said_there = []
        few += self.said_there if len(self.words.strip()) > 2 else []
        files = [("File", os.path.basename(p), place, ("file", p)) for _, p, place in self.found[:25]]
        return few + files

    def typed(self, e):
        if e[0] == "key" and e[1] in ("up", "down"):
            self.at = max(0, min(len(self.shown) - 1, self.at + (1 if e[1] == "down" else -1)))
        elif e == ("key", "enter"):
            if self.shown:
                self.do(self.shown[self.at][3])
        elif e[0] in ("text", "paste") or e == ("key", "backspace") or e == ("key", "ctrl-u"):
            self.at = 0
            return super().typed(e)
        elif e == ("key", "esc") and self.words:
            self.at = 0
            self.search("")
        else:
            return False
        return True

    def buttons(self):
        return []

    def lines(self, w):
        self.shown = self.results()
        self.at = max(0, min(self.at, len(self.shown) - 1))
        rows = [([("❯ ", "1;" + GREEN), (self.words + "▏" if self.words else "type a few letters", "1;" + TEXT if self.words else DIM)], None), ([], None)]
        colours = {"Do": GREEN, "Project": AMBER, "Chat": BLUE, "Said": BLUE, "Note": AMBER, "Prompt": GREEN, "File": DIM, "Command": DIM}
        for i, (kind, name, more, action) in enumerate(self.shown):
            on = i == self.at
            name = cut(name, max(10, w - 34 - 16 * (kind == "Said")))
            row = [("▸ " if on else "  ", GREEN), (f"{kind:<9}", colours[kind]), (name, "1;" + (GREEN if on else TEXT)), ("   " + cut(more, max(0, w - width(name) - 15)), DIM)]
            if kind == "File":
                row = row[:3] + [("  ", DIM), ("attach", DIM, ("give", action[1])), (cut(more, max(0, w - width(name) - 25)), DIM)]
            rows.append((row, action))
        if self.words and not self.shown:
            rows.append(([("Looking…" if self.looking else "Nothing found.", DIM)], None))
        return rows + [([], None), ([("↑ ↓ choose   Return open   Esc clear or close", DIM)], None)]

    def do(self, a):
        if a[0] == "leet":
            later(*a[1].split())
            self.after = ()
        elif a[0] == "project":
            visit(a[1])
            self.after = () if open_project(a[1]) else ("exec zsh" if sys.platform == "darwin" else "exec bash", a[1])
        elif a[0] == "run":
            self.after = () if tab(a[1], a[2]) else (a[1], a[2])
        elif a[0] == "note":
            self.after = ("NOTES_FIRST=" + shlex.quote(os.path.relpath(a[1], HOME + "/Notes")) + " notes", None)
        elif a[0] == "prompt":
            Attach.give(self, [], open(a[1], encoding="utf-8").read().strip())
        elif a[0] == "type":
            Attach.give(self, [], a[1])
        elif a[0] == "file":
            out("/usr/bin/open" if sys.platform == "darwin" else "xdg-open", a[1])
            self.after = ()
        elif a[0] == "give":
            Attach.give(self, [a[1]])
