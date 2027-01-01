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
        from recent_sessions import sessions
        self.folder = folder_now()
        rows = sessions(12)
        self.rows = sorted(rows, key=lambda r: r[3] != self.folder)   # this project's first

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

    def make(self, r, secret):
        """The folder, what was asked, the last answers and the files changed. Made on this computer, without any AI."""
        from recent_sessions import about, ident
        t, ai, title, folder, said, command = r
        all_ = talk(ai, ident(command)) or [(True, s) for s in said]
        keep = [x for x in all_ if not themes.mentions(x[1], secret)]
        self.left_out = len(all_) - len(keep)
        trim = lambda s, n: s if len(s) <= n else s[:n * 2 // 3] + " […] " + s[-n // 3:]
        parts = [f"You are taking over work from another AI ({ai}). Here is what you need to know.", f"Folder: {themes.project_label(folder, secret)}"] + [f"The chat was called: {title}"] * (not themes.mentions(title, secret))
        text = about(ai, title, folder, ident(command))
        if text and not themes.mentions(text, secret):
            parts.append(f"What it was about: {text}")
        asked = [s for me, s in keep if me]
        if asked:
            parts.append("What I asked, oldest first:\n" + "\n".join("- " + trim(" ".join(s.split()), 600) for s in asked[:1] + asked[1:][-7:]))
        answers = [s for me, s in keep if not me]
        if answers:
            parts.append("Its last answers:\n" + "\n---\n".join(trim(s, 2500) for s in answers[-2:]))
        ok, s = out("git", "-C", folder, "status", "--short", "-z")      # -z: the names as they are, without quotes
        if ok and s:
            parts.append("Files changed and not committed yet:\n" + "\n".join(l for l in s.split("\0")[:40] if l and not themes.mentions(l, secret)))
        parts.append("First look at the files yourself. Then tell me in a few sentences where the work stands and what you would do next, and wait for my answer.")
        return "\n\n".join(parts)

    def exclusions(self, chat, recheck=False):
        try:
            secret = themes.private(chat[3])
            if not recheck or secret == self.secret:
                return secret
            why = "Project privacy settings changed. Choose the chat again."
        except themes.ProjectError as e:
            why = str(e)
        self.chat = None
        self.say(why)

    def do(self, a):
        if a == "back":
            self.chat, self.top, self.title = None, 0, Handover.title
        elif a[0] == "chat":
            secret = self.exclusions(a[1])
            if secret is None:
                return
            self.busy("Reading the chat…")
            self.said, self.text, self.secret = "", self.make(a[1], secret), secret
            self.chat, self.top, self.title = a[1], 0, f"Hand over “{cut(clean(a[1][2]), 40)}”"
        elif a[0] == "to":
            if not self.chat or self.exclusions(self.chat, recheck=True) is None:
                return
            exe, name, firm, command = AIS[a[1]]
            if firm:
                if self.ui.choose(f"Send the text below to {name} ({firm})?\nIt opens in a new tab in {short(self.chat[3])}.", [("Send", 1), ("Not now", 0)]) != 1:
                    return
                if self.exclusions(self.chat, recheck=True) is None:
                    return
            line = f"{command} {shlex.quote(self.text)}"
            if tab(line, self.chat[3]):
                self.after = ()
            else:
                self.after = (line, self.chat[3])
