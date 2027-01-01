"""leet review: what an AI changed, piece by piece; and leet undo, the same page, starting with the list of prompts."""
import difflib, os, textwrap, threading
import snap
from opener import folder_now
from page import Page
from projects import changed_projects
from ui import width, cut, clean, ago, GREEN, TEXT, DIM, AMBER, RED

class Review(Page):
    title, every = "What an AI changed", 3
    picked, kept, asked, at, others = None, None, None, 0, None

    def load(self):
        if self.asked is None:
            self.asked, self.kept, self.view = folder_now(), {}, {}
        try:
            self.s = snap.Snap(self.asked)
            self.snaps = self.remembered()
        except OSError:                                    # your home folder, for example: choose a project
            self.s, self.snaps, self.files, self.title = None, [], [], "What an AI changed"
            self.look_elsewhere()
            return
        self.title = "What changed in " + os.path.basename(self.s.top)
        if self.at and not any(x[0] == self.at for x in self.snaps):
            self.at = 0
        if not self.at:                                    # the last prompt
            try:                                           # the newest prompt after which something is different
                self.at = self.s.newest_change() or 0
            except OSError:
                pass
            self.at = self.at or next((x[0] for x in self.snaps if x[3] == "commit"), self.snaps[0][0] if self.snaps else 0)
        self.refresh()
        if not self.files:
            self.look_elsewhere()

    def remembered(self):
        """The snapshots and your last commit, newest first."""
        last = self.s.commit()                             # chats from before this was here: what changed since your last commit
        return sorted(self.s.list() + [last] * bool(last), key=lambda x: -x[1])

    def look_elsewhere(self):
        """Other projects with changes, looked up beside the page."""
        if self.others is None:
            self.others = []
            def go():
                try:
                    self.others = changed_projects(self.s.top if self.s else "")
                except Exception:
                    pass
                self.looked = True
            self.looked = False
            threading.Thread(target=go, daemon=True).start()

    def elsewhere(self, w):
        if self.others is None:
            return []
        if not self.others:
            return [([], None), ([("Looking in your other projects…" if not self.looked else "None of your other projects has changes either.", DIM)], None)]
        return [([], None), ([("Changes in your other projects", "1;" + GREEN)], None)] + [
            ([("▸ ", DIM), (cut(os.path.basename(top), max(12, w - 40)), "1;" + TEXT), (f"   {n} file{'s' * (n != 1)} not committed   {ago(t) if t else ''}", DIM)], ("project", top)) for top, n, t in self.others[:12]]

    def refresh(self):
        self.files = []
        if self.at:
            try:
                self.files = [f for f in self.s.changed(self.at) if self.kept.get(f[1]) != self.stamp(f[1])]
            except OSError as e:
                self.say(str(e))

    def stamp(self, file):
        try:
            st = os.lstat(os.path.join(self.s.top, file))
            return st.st_mtime_ns, st.st_size
        except OSError:
            return 0

    def buttons(self):
        if not self.snaps:
            return []
        more_ = [("Another project…", "projects")]
        return [("Undo all of it", "undo-all", AMBER), ("Keep all", "keep-all")] * bool(self.files) + [("Another prompt…", "since")] + more_

    def lines(self, w):
        if not self.snaps:
            return [([("This terminal is not in a project. Choose one:" if not self.s else "Nothing is remembered in this project yet.", TEXT)], None)] + self.elsewhere(w)
        x = next(x for x in self.snaps if x[0] == self.at)
        rows = [([("Since your last commit  " if x[3] == "commit" else "Since  ", DIM), (cut(x[2].replace("\n", " ") or "you remembered it", w - 40 if x[3] == "commit" else w - 22), "1;" + TEXT), (f"   {ago(x[1])}", DIM)], None), ([], None)]
        if not self.files:
            rows.append(([("No files changed since then." if not self.kept else "Nothing left to look at.", TEXT)], None))
            rows.append(([("Files that the project's git ignores are not followed.", DIM)], None))
            rows += self.elsewhere(w)
        say = {"A": ("new", GREEN), "M": ("changed", AMBER), "D": ("deleted", RED)}
        for how, f in self.files:
            word, colour = say.get(how, ("changed", AMBER))
            on = f == self.picked
            rows.append(([("▾ " if on else "▸ ", DIM), (cut(f, max(12, w - 34)), "1;" + (GREEN if on else TEXT)), (f"  {word}  ", colour), ("Keep", GREEN, ("keep", f)), ("Undo", AMBER, ("undo", f))], ("pick", f)))
            if on:
                rows += self.diff(f, w)
        return rows

    def words(self, data):
        if data is None:
            return []
        return None if b"\0" in data[:8000] else [clean(l.expandtabs(4)) for l in data.decode("utf-8", "replace").splitlines()]

    def diff(self, f, w):
        key = (f, self.stamp(f), w, self.at)
        if key not in self.view:
            self.view = {key: self.make(f, w)}
        return self.view[key]

    def make(self, f, w):
        """Before on the left, now on the right. In a narrow block one under the other."""
        path = os.path.join(self.s.top, f)
        try:
            now = open(path, "rb").read() if os.path.isfile(path) else None
        except OSError:
            now = None
        a, b = self.words(self.s.text(self.at, f)), self.words(now)
        if a is None or b is None:
            return [([("   This is not text, so its contents are not shown.", DIM)], None), ([], None)]
        rows, side = [], w >= 90
        half = (w - 13) // 2 if side else w - 8
        if side:
            rows.append(([("     " + "Before".ljust(half + 2), DIM), ("     Now", DIM)], None))
        red, green = "38;2;240;160;150;48;2;62;26;26", "38;2;170;235;160;48;2;24;54;28"
        def cell(n, text, style):
            text = cut(text, half)
            return [(f"{n:>4} " if n else "     ", DIM), (text + " " * (half - width(text)), style)]
        for group in difflib.SequenceMatcher(None, a, b, autojunk=len(a) + len(b) > 4000).get_grouped_opcodes(2):
            for op, i, i2, j, j2 in group:
                if op == "equal":
                    for k in range(i2 - i):
                        rows.append((cell(i + k + 1, a[i + k], DIM) + ([("  ", DIM)] + cell(j + k + 1, b[j + k], DIM) if side else []), None))
                elif side:
                    for k in range(max(i2 - i, j2 - j)):
                        rows.append((cell(i + k + 1, a[i + k], red) if i + k < i2 else cell(0, "", DIM), None))
                        rows[-1][0].extend([("  ", DIM)] + (cell(j + k + 1, b[j + k], green) if j + k < j2 else cell(0, "", DIM)))
                else:
                    rows += [(cell(k + 1, "- " + a[k], red), None) for k in range(i, i2)] + [(cell(k + 1, "+ " + b[k], green), None) for k in range(j, j2)]
            rows.append(([("     ⋯", DIM)], None))
            if len(rows) > 3000:
                rows.append(([("     The rest is too long to show here.", DIM)], None))
                break
        return rows + [([], None)]

    def undo(self, files):
        what = f"{len(files)} files" if len(files) > 1 else files[0]
        kind, late = next(x[3:] for x in self.snaps if x[0] == self.at)
        when = "in this copy" if late else "in your last commit" if kind == "commit" else "before that prompt"
        warn = f"This copy {snap.LATE}.\n" if late else ""
        if self.ui.choose(f"{warn}Put {what} back as it was {when}?\nThis also takes back changes you or another AI made there since. You can undo this too.", [("Put back", 1), ("Leave it", 0)]) != 1:
            return
        try:
            _, did = self.s.restore(self.at, files)
            self.say(f"Put back: {len(did)} file" + "s" * (len(did) != 1) + ". Changed your mind? Another prompt… → Before you put files back.")
        except OSError as e:
            self.say(str(e))
        self.snaps = self.remembered()
        if not any(x[0] == self.at for x in self.snaps):   # you committed meanwhile
            return self.load()
        self.refresh()

    def do(self, a):
        if a == "since":
            w = Since(self.ui, self.snaps)
            w.run()
            if w.chosen:
                self.at, self.picked, self.kept, self.top = w.chosen, None, {}, 0
                self.refresh()
        elif a == "projects":
            self.others = None
            self.look_elsewhere()
            w = Elsewhere(self.ui, self)
            w.run()
            if w.chosen:
                self.do(("project", w.chosen))
        elif a[0] == "project":
            self.asked, self.at, self.picked, self.kept, self.view, self.top, self.others = a[1], 0, None, {}, {}, 0, None
            self.load()
        elif a == "undo-all":
            self.undo([f for _, f in self.files])
        elif a == "keep-all":
            self.kept.update({f: self.stamp(f) for _, f in self.files})
            self.refresh()
        elif a[0] == "pick":
            self.picked = None if a[1] == self.picked else a[1]
        elif a[0] == "keep":
            self.kept[a[1]] = self.stamp(a[1])
            self.refresh()
        elif a[0] == "undo":
            self.undo([a[1]])

class Elsewhere(Page):
    title, every, chosen = "Choose a project", 1, None
    def __init__(self, ui, of):
        self.of = of
        super().__init__(ui)
    def lines(self, w):
        return self.of.elsewhere(w)[1:]
    def do(self, a):
        self.chosen, self.after = a[1], ()

class Since(Page):
    title, every, chosen = "See what changed since…", 9999, None
    def __init__(self, ui, snaps):
        self.snaps = snaps
        super().__init__(ui)
    def lines(self, w):
        rows = []
        for id_, t, words, kind, late in self.snaps[:300]:
            rows += [([("↶ " if kind == "undo" else "❯ " if kind == "prompt" else "● " if kind == "commit" else "• ", AMBER if kind == "undo" else GREEN), (cut(words.replace("\n", " "), w - 20), TEXT), (f"   {ago(t)}", DIM)], ("at", id_))]
            if late:
                rows.extend(([("  " + line, AMBER)], ("at", id_)) for line in textwrap.wrap(snap.LATE, max(1, w - 2)))
        return rows
    def do(self, a):
        self.chosen, self.after = a[1], ()

class Undo(Review):
    """The same page, starting with the list of prompts."""
    def load(self):
        first = self.asked is None
        super().load()
        if first and self.snaps:
            self.do("since")
