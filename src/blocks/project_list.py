"""leet projects: the page with your projects. What it knows about them is in projects.py."""
import os, sys, time
import snap, themes
from base import HOME
from opener import folder_now, leet
from page import Page
from projects import BLOCKS, open_project, projects, visit
from ui import width, cut, ago, GREEN, TEXT, DIM, BOLD

class Projects(Page):
    title, every, words, open_ = "Your projects. Click one to open it with its layout.", 30, "", None

    def load(self):
        self.rows = projects()
        self.kept = themes.projects(display=True)
        here = snap.root(folder_now())
        self.here = here if here and os.path.isdir(here) else ""
        if self.here and not any(p == self.here for _, p in self.rows):
            self.rows.insert(0, (time.time(), self.here))

    def buttons(self):
        return [("+ New file or folder", ("in", ""))]

    def lines(self, w):
        rows = []
        for t, p in sorted(self.rows, key=lambda r: r[1] != self.here):
            k = self.kept.get(p, {})
            on = p == self.open_
            has = [dict(BLOCKS).get(b, b) for b in k.get("blocks", [])]
            note = "  you are here  " if p == self.here and w >= 50 else "  "      # in a narrow block the name needs the room; green says it too
            rows.append(([(cut(os.path.basename(p).replace("_", " "), w - 18 - width(note)), "1;" + (GREEN if p == self.here else TEXT)), (note, DIM), ("Set up" if not on else "Done", DIM, ("set", p)), ("+ New", DIM, ("in", p))], ("go", p)))
            rows.append(([(cut("  " + ago(t) + ("  ·  opens " + ", ".join(has) if has else "") + ("  ·  its own look" if k.get("look") else ""), w), DIM)], ("go", p)))
            if on:
                rows += [([], None), ([("  Opens with   ", BOLD)] + [(("● " if b in k.get("blocks", []) else "") + n, GREEN if b in k.get("blocks", []) else TEXT, ("block", p, b)) for b, n in BLOCKS], None)]
                if "web" in k.get("blocks", []):
                    rows.append(([("  Web page     ", BOLD), (k.get("web") or "choose the address", TEXT, ("web", p))], None))
                own = bool(k.get("look"))
                rows.append(([("  Look         ", BOLD), (("" if own else "● ") + "The same as everywhere", TEXT if own else GREEN, ("look", p, False)), (("● " if own else "") + "Its own", GREEN if own else TEXT, ("look", p, True))], None))
                rows.append(([("               " + ("While you are in this project, leet theme and Settings change only its look." if own else "Its own starts with what you see now, and you change it from there."), DIM)], None))
            rows.append(([], None))
        return rows or [([("No projects yet. Every folder in ~/Projects is one.", DIM)], None)]

    def do(self, a):
        if a[0] == "in":
            usual = HOME + "/Projects"
            return self.browse(a[1] or (usual if os.path.isdir(usual) else self.here or HOME))
        k = self.kept.get(a[1], {})
        if a[0] == "set":
            self.open_ = None if self.open_ == a[1] else a[1]
        elif a[0] in ("block", "web"):
            if a[0] == "block":
                new = dict(blocks=[b for b, _ in BLOCKS if (b in k.get("blocks", [])) != (b == a[2])] or None)
            else:
                url = self.ui.ask("Address of the page, such as localhost:3000", k.get("web", ""))
                if url is None:
                    return
                new = dict(web=url.strip() or None)
            try:
                themes.save_project(a[1], **new)
            except themes.ProjectError as e:
                return self.say(str(e))
        elif a[0] == "look":
            said = leet("_own", "on" if a[2] else "off", a[1])
            self.say(said or ("It has its own look now. Every other project stays as it is." if a[2] else "It looks the same as everywhere again."))
        else:
            return self.go(a[1])
        self.kept = themes.projects(display=True)

    def browse(self, folder):
        """Its files and folders, on a page of their own. Then back to this list, unless that page was closed."""
        import folders
        page = folders.Folder(self.ui, folder)
        if page.run() is None:
            self.after = ()
            return
        self.load()
        if not page.at:                                    # it could not be opened
            self.say(page.said)

    def go(self, p):
        visit(p)
        if open_project(p):
            self.after = ()
        else:
            self.after = ("exec zsh" if sys.platform == "darwin" else "exec bash", p)
