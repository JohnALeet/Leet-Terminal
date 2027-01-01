"""leet resume: your chats with every AI, to go on with."""
import glob, os, time
from base import HOME
from page import Page
from programs import tab
from saved import chat, chat_command
from ui import cut, ago, TEXT, DIM, AMBER

class Resume(Page):
    title, every = "Your Claude chats, newest first. Click one to open it in a tab.", 30
    known, words = {}, ""

    def load(self):
        rows = []
        for p in glob.glob(HOME + "/.claude/projects/*/*.jsonl"):
            try:
                rows.append((os.path.getmtime(p), p))
            except OSError:
                pass
        self.rows = []
        for t, p in sorted(rows, reverse=True)[:150]:
            if p not in self.known or self.known[p][0] != t:
                try:
                    self.known[p] = (t, chat(p))
                except OSError:
                    continue
            if self.known[p][1]:
                self.rows.append((t, p) + self.known[p][1])

    def buttons(self):
        return [("+ New chat", "new"), ("Search", "search")] + [("Show all", "all")] * bool(self.words)

    def lines(self, w):
        rows = [r for r in self.rows if all(x in (r[2] + " " + r[3]).lower() for x in self.words.lower().split())]
        out_ = []
        import recent
        stars = recent.pinned()
        rows.sort(key=lambda r: os.path.basename(r[1])[:-6] not in stars)      # pinned ones first
        for t, p, name, folder in rows:
            star = os.path.basename(p)[:-6] in stars
            place = folder.replace(HOME, "~", 1) + ("" if os.path.isdir(folder) else " (folder is gone)")
            out_ += [([("★ " if star else "☆ ", AMBER if star else DIM, ("pin", p, folder, name, t)), (cut(name, w - 24), "1;" + TEXT, ("go", p, folder)), ("   unpin" if star else "   pin to the start list", DIM, ("pin", p, folder, name, t))], None), ([(cut(f"{ago(t)}  ·  {place}", w), DIM)], ("go", p, folder)), ([], None)]
        return out_ or [([("No chats found.", DIM)], None)]

    def do(self, a):
        if a == "new":
            if not tab("claude", os.getcwd()):
                self.after = ("claude", None)
            else:
                self.after = ()
        elif a == "search":
            self.words, self.top = self.ui.ask("Chats with these words in their title or folder", self.words) or "", 0
        elif a == "all":
            self.words = ""
        elif a[0] == "pin":
            import recent
            try:
                on = recent.pin("Claude", a[3], a[2], chat_command(os.path.basename(a[1])[:-6]), a[4])
            except OSError as e:
                return self.say(str(e))
            self.say("Pinned: it stays on the list in every new terminal." if on else "No longer pinned.")
        elif not os.path.isdir(a[2]):
            self.say("Its folder is gone, so Claude can't open it.")
        else:
            how = 1
            if time.time() - os.path.getmtime(a[1]) < 120:
                how = self.ui.choose("This chat was used a moment ago. Is it still open?", [("Yes, open a copy of it", 2), ("No, go on with it", 1)])
            if how:
                command = chat_command(os.path.basename(a[1])[:-6], copy=how == 2)
                self.after = () if tab(command, a[2]) else (command, a[2])
