"""leet prompts: words you use often."""
import glob, os, re, sys
import snap
from attach import Attach
from keys import G
from opener import folder_now
from ui import cut, GREEN, TEXT, DIM

MARK = " ↵ "                                               # a new line, in a question of one line

def one_line(s):
    return s.replace("\n", MARK)

def many_lines(s):
    return re.sub(" ?↵ ?", "\n", s).strip()

class Prompts(Attach):
    title, every, words, said_words = "Your saved prompts. Click one to put it in your text box.", 30, "", ""
    DIR = G + "prompts/"
    FIRST = {"Explain simply": "Explain what you just did in plain words, as if I had never seen this project. Say what to look at first.",
             "Check your work": "Check your last change for mistakes: read it again, run the tests, and tell me what you did not test.",
             "Plan first": "Before you change anything, give me a short plan and the files you would touch. Then wait for my answer."}

    def load(self):
        self.target = sys.argv[2] if len(sys.argv) > 2 else ""
        if not os.path.isdir(self.DIR):
            os.makedirs(self.DIR, mode=0o700)
            for n, t in self.FIRST.items():
                self.write(n, t)
        rows = []
        for p in glob.glob(self.DIR + "*.md"):
            try:
                rows.append((os.path.getmtime(p), p, open(p, encoding="utf-8").read().strip()))
            except OSError:
                pass
        self.rows = sorted(rows, reverse=True)

    def named(self, name):
        return re.sub(r"[/\x00-\x1f:]+", " ", name).strip()[:80].lstrip(".") or "Prompt"

    def write(self, name, text):
        name = self.named(name)
        with open(self.DIR + name + ".md", "w", encoding="utf-8") as f:
            f.write(text + "\n")

    def buttons(self):
        import states
        return [("+ New", "new"), ("Save my last prompt", "last")]

    def search(self, words):
        self.words, self.top = words, 0
        self.found = [(t, p) for t, p, s in self.rows if all(x in (p[len(self.DIR):] + " " + s).lower() for x in words.lower().split())]
        self.chosen = ()

    def give(self, paths, text=""):
        path = paths[0] if paths else ""
        text = text or next((s for _, p, s in self.rows if p == path), "")
        os.utime(path) if path else None                   # the ones you use come first
        super().give([], text)

    def lines(self, w):
        self.search(self.words) if self.words else None
        rows = [([("Search  ", "1;" + GREEN), ((self.words + "▏") if self.words else "just type", TEXT if self.words else DIM)], None), ([], None)]
        for t, p, s in self.rows:
            if self.words and (t, p) not in self.found:
                continue
            rows += [([(cut(os.path.basename(p)[:-3], w - 18), "1;" + GREEN), ("  ", DIM), ("edit", DIM, ("edit", p)), ("×", DIM, ("drop", p))], ("give", p)), ([("  " + cut(s.replace("\n", " "), w - 2), TEXT)], ("give", p)), ([], None)]
        return rows if len(rows) > 2 else rows + [([("None yet. + New makes one.", DIM)], None)]

    def last(self):
        """What you last asked in the chat this was opened from."""
        try:
            return next((x[2] for x in snap.Snap(folder_now()).list() if x[3] == "prompt"), "")
        except OSError:
            return ""

    def do(self, a):
        if a in ("new", "last"):
            text = many_lines(self.ui.ask("The prompt (↵ is a new line)" if a == "last" else "The prompt", one_line(self.last()) if a == "last" else "") or "")
            name = text and self.ui.ask("A short name for it", " ".join(text.split()[:5]))
            if name and os.path.exists(self.DIR + self.named(name) + ".md"):
                how = self.ui.choose(f"You already have a prompt “{self.named(name)}”.", [("Keep both", 1), ("Replace the old one", 2), ("Cancel", 0)])
                k = 2
                while how == 1 and os.path.exists(f"{self.DIR}{self.named(name)[:76]} {k}.md"):
                    k += 1
                name = f"{self.named(name)[:76]} {k}" if how == 1 else name if how == 2 else ""
            if name:
                self.write(name, text)
                self.load()
        elif a[0] == "edit":
            old = next(s for _, p, s in self.rows if p == a[1])
            text = many_lines(self.ui.ask("The prompt (↵ is a new line)", one_line(old)) or "")
            if text and text != old:
                self.write(os.path.basename(a[1])[:-3], text)
                self.load()
        elif a[0] == "drop":
            if self.ui.choose(f"Delete the saved prompt “{os.path.basename(a[1])[:-3]}”?", [("Delete", 1), ("Keep it", 0)]) == 1:
                os.unlink(a[1])
                self.load()
        elif a[0] == "give":
            self.give([a[1]])
