"""A page to walk through your folders, and to make, rename and delete what is in them. The work on the disk is in disk.py."""
import os
import disk
from base import HOME
from disk import shown
from page import Page
from ui import width, cut, GREEN, TEXT, DIM

MOST = 500                                                 # rows; more would make the page slow

class Folder(Page):
    title, every = "Click a folder to go into it. Make, rename or delete things here.", 30
    at, inside, fresh, word, last = "", [], "", "", None   # where you are, what it holds, what you just changed, a word beside it, how to undo it

    def __init__(self, ui, at):
        self.start = at
        super().__init__(ui)

    def load(self):
        """What is here now. If this folder went away meanwhile: the nearest one above it."""
        if not self.at:
            if not self.go(self.start):
                self.after = ()
            return
        at = self.at
        while not self.go(at) and at != "/":
            at = os.path.dirname(at)

    def go(self, folder):
        """Go into a folder. False if it can't be read."""
        try:
            found = disk.look(folder)
        except disk.Refused as e:
            self.say(str(e))
            return False
        if folder != self.at:
            self.top, self.fresh = 0, ""
        self.at, self.inside = folder, found
        return True

    def typed(self, e):
        if e in (("key", "esc"), ("text", "q")):           # back to the page that opened this one
            self.after = ()
        return self.after is not None

    def buttons(self):
        up = [("↑ Up", ("in", os.path.dirname(self.at)))] if self.at not in (HOME, "/") else []
        undo = [("Undo " + self.last[0], ("undo",))] if self.last else []
        return [("‹ Projects", ("leave",), DIM)] + up + [("+ New file", ("new", "file")), ("+ New folder", ("new", "folder"))] + undo

    def lines(self, w):
        here = shown(self.at.replace(HOME, "~", 1) if (self.at + "/").startswith(HOME + "/") else self.at)
        while width(here) > w - 4 and len(here) > 2:       # the end of a long path says the most
            here = "…" + here[2:]
        rows, some = [([("In  ", DIM), (here, "1;" + GREEN)], None), ([], None)], self.inside[:MOST]
        names = [shown(n) for _, n in some]
        tight = w < 32                                     # no room beside the name: the buttons go below it
        room = max(4, w - 3 if tight else min(w - 21, max(map(width, names), default=0) + 6))      # one column for all buttons
        for (folder, name), words in zip(some, names):
            path, new = os.path.join(self.at, name), name == self.fresh
            tail = "  " + self.word if new and self.word else ""
            words = cut(words, room - width(tail))
            parts = [("▸ " if folder else "  ", GREEN), (words, GREEN if new else TEXT if folder else DIM), (tail, GREEN)]
            both = [("Rename", ("rename", path), DIM), ("Delete", ("delete", path), DIM)]
            small = [(label, style, action) for label, action, style in both]
            go = ("in", path) if folder else None
            if tight:
                rows += [(parts, go), ([("  ", DIM)] + small, None)]
            else:
                rows.append((parts + [(" " * (room - width(words + tail) + 1), DIM)] + small, go))
            rows += [([], None)] * self.ui.touch
        if len(self.inside) > MOST:
            rows.append(([(f"  and {len(self.inside) - MOST} more", DIM)], None))
        return rows + [([("This folder is empty.", DIM)], None)] * (not self.inside)

    def do(self, a):
        try:
            {"in": self.enter, "leave": self.leave, "new": self.make, "rename": self.rename, "delete": self.delete, "undo": self.undo}[a[0]](*a[1:])
        except disk.Refused as e:
            self.load()                                    # it may be gone, so look again
            self.tell(str(e))

    def enter(self, folder):
        self.go(folder) or self.load()                     # not there any more? Then this list is old too

    def leave(self):
        self.after = ()

    def tell(self, words):
        """In the bottom line if it fits there, or else as a question with one answer."""
        if width(words) <= self.ui.w - 2:
            self.say(words)
        else:
            self.ui.choose(words, [("OK", 0)])

    def show(self, name, word, said):
        """Look again after a change, with this name in sight."""
        self.load()
        self.fresh, self.word = name, word
        row = next((i for i, f in enumerate(self.inside[:MOST]) if f[1] == name), 0)
        self.top = max(0, row * (1 + self.ui.touch + (self.ui.w - 3 < 32)) - 3)
        self.say(said)

    # ---- what the buttons do
    def make(self, kind):
        name = self.ui.ask(f"Name of the new {kind} in {shown(os.path.basename(self.at)) or '/'}")
        if name:
            name = disk.make(self.at, name, kind)
            self.show(name.split("/")[0], "new", f"Made the {kind} {name}.")

    def rename(self, path):
        disk.allowed(path)
        old = shown(os.path.basename(path))
        name = self.ui.ask("New name for " + old, old)
        if not name or name == old.strip():
            return
        note = self.chats(disk.inside(path), "after this")
        if note and not self.ui.choose(f"Rename {self.brief(old)} to {self.brief(shown(name))}?{note}", [("Rename it", 1), ("Keep the name", 0)]):
            return
        back = disk.rename(path, name)
        if back[0] == back[1]:
            return
        self.last = ("rename", back)
        name = os.path.basename(back[0])
        self.show(name, "", f"Renamed to {shown(name)}.")

    def delete(self, path):
        disk.allowed(path)
        name, link = self.brief(shown(os.path.basename(path))), os.path.islink(path)
        folder = os.path.isdir(path) and not link
        found = disk.inside(path) if folder else (0, True, False)
        count = f"{found[0]:,}" if found[1] else f"more than {found[0]:,}"
        what = f"the folder {name} and the {count} things in it" if found[0] > 1 or not found[1] else f"the folder {name} and the one thing in it" if found[0] else f"the empty folder {name}" if folder else name
        note = "\nOnly the link goes. What it points to stays." if link else "\nIt goes to the Trash." + self.chats(found, "while it is in the Trash")
        if self.ui.choose(f"Delete {what}?{note}", [("Move it to the Trash", 1), ("Keep it", 0)]):
            self.last = ("delete", disk.trash(path))
            self.show("", "", f"In the Trash: {name}")

    def undo(self):
        now, was, *note = self.last[1]
        disk.put_back(now, was, *note)
        self.last = None
        if (self.at + "/").startswith(now + "/"):          # you are in the folder that got its old name back
            self.at = was + self.at[len(now):]
        name = os.path.basename(was)
        self.show(name if self.at == os.path.dirname(was) else "", "", f"Put back: {shown(name)}")

    def brief(self, name):
        return cut(name, 40)

    def chats(self, found, when):
        """A warning for projects. When not all of it was looked at, there may be one."""
        _, all_, project = found
        if project or not all_:
            return ("\nThere is a project here." if project else "\nThere may be a project in it.") + f" Chats belong to the folder's path, so its chats won't open from here {when}."
        return ""
