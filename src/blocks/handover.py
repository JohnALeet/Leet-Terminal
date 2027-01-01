"""leet handover: give a chat to another AI. It shows what will be told, and asks you first."""
import os, shlex, shutil
import themes
from ais import AIS, talk
from opener import folder_now
from page import Page
from programs import out, tab
from ui import cut, clean, ago, short, GREEN, TEXT, DIM, BOLD, AMBER

class Handover(Page):
    title, every, chat = "Hand a chat to another AI. Which chat?", 9999, None

    def load(self):
        import recent
        self.folder = folder_now()
        rows = recent.sessions(12)
        self.rows = sorted(rows, key=lambda r: r[3] != self.folder)   # this project's first
        self.private = themes.projects()

    def buttons(self):
        return [("‹ Another chat", "back")] * bool(self.chat)

    def lines(self, w):
        if not self.chat:
            rows = []
            for r in self.rows:
                rows += [([(cut(clean(r[2]), w), "1;" + TEXT)], ("chat", r)), ([(cut(f"{r[1]} · {os.path.basename(r[3])} · {ago(r[0])}", w), DIM)], ("chat", r)), ([], None)]
            return rows or [([("No chats found.", DIM)], None)]
        to = [(name + (" (stays on your computers)" if not firm else ""), GREEN, ("to", i)) for i, (exe, name, firm, _) in enumerate(AIS) if shutil.which(exe) and name != self.chat[1]]
        if not to:
            return [([("There is no other AI on this computer to hand it to.", AMBER)], None), ([("It works with " + ", ".join(a[1] for a in AIS if a[1] != self.chat[1]) + ", once one of them is installed.", DIM)], None)]
        rows = [([("To  ", "1;" + BOLD)] + to, None), ([], None)]
        if self.left_out:
            rows += [([(f"{self.left_out} parts that mention private folders of this project were left out.", AMBER)], None)]
        rows += [([("This is what it will be told. Nothing is sent until you choose.", DIM)], None), ([], None)]
        import textwrap
        for l in self.text.split("\n"):
            rows += [([(x, TEXT)], None) for x in textwrap.wrap(clean(l), max(20, w)) or [""]]
        return rows

    def make(self, r):
        """The folder, what was asked, the last answers and the files changed. Made on this computer, without any AI."""
        import recent
        t, ai, title, folder, said, command = r
        secret = [p for f, v in self.private.items() if (folder + "/").startswith(f + "/") for p in v.get("private", [])]
        all_ = talk(ai, recent.ident(command)) or [(True, s) for s in said]
        keep = [x for x in all_ if not any(p in x[1] for p in secret)]
        self.left_out = len(all_) - len(keep)
        trim = lambda s, n: s if len(s) <= n else s[:n * 2 // 3] + " […] " + s[-n // 3:]
        parts = [f"You are taking over work from another AI ({ai}). Here is what you need to know.", f"Folder: {folder}", f"The chat was called: {title}"]
        about = recent.about(ai, title, folder, recent.ident(command))
        if about and not any(p in about for p in secret):
            parts.append(f"What it was about: {about}")
        asked = [s for me, s in keep if me]
        if asked:
            parts.append("What I asked, oldest first:\n" + "\n".join("- " + trim(" ".join(s.split()), 600) for s in asked[:1] + asked[1:][-7:]))
        answers = [s for me, s in keep if not me]
        if answers:
            parts.append("Its last answers:\n" + "\n---\n".join(trim(s, 2500) for s in answers[-2:]))
        ok, s = out("git", "-C", folder, "status", "--short")
        if ok and s:
            parts.append("Files changed and not committed yet:\n" + "\n".join(l for l in s.split("\n")[:40] if not any(p in l for p in secret)))
        parts.append("First look at the files yourself. Then tell me in a few sentences where the work stands and what you would do next, and wait for my answer.")
        return "\n\n".join(parts)

    def do(self, a):
        if a == "back":
            self.chat, self.top, self.title = None, 0, Handover.title
        elif a[0] == "chat":
            self.busy("Reading the chat…")
            self.said, self.text = "", self.make(a[1])
            self.chat, self.top, self.title = a[1], 0, f"Hand over “{cut(clean(a[1][2]), 40)}”"
        elif a[0] == "to":
            exe, name, firm, command = AIS[a[1]]
            if firm and self.ui.choose(f"Send the text below to {name} ({firm})?\nIt opens in a new tab in {short(self.chat[3])}.", [("Send", 1), ("Not now", 0)]) != 1:
                return
            line = f"{command} {shlex.quote(self.text)}"
            if tab(line, self.chat[3]):
                self.after = ()
            else:
                self.after = (line, self.chat[3])
