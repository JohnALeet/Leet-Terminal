"""Editing a note."""
import re
from ui import width, wide

class Editor:
    """Plain Markdown, wrapped at words, with the cursor where you click."""
    def __init__(self, text):
        self.lines, self.r, self.c = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ").split("\n"), 0, 0
        self.r = len(self.lines) - 1
        self.c = len(self.lines[-1])
        self.whole = False                                 # everything is selected
        self.undo, self.redo, self.kind, self.goal, self.top = [], [], None, None, 0

    def text(self):
        return "\n".join(self.lines)

    def keep(self, kind):
        """Remember this state for Undo. Typing in one go is one step."""
        if kind != self.kind or kind == "other":
            self.undo = self.undo[-199:] + [(self.lines[:], self.r, self.c)]
        self.kind, self.redo = kind, []

    def back(self, a, b):
        if a:
            b.append((self.lines[:], self.r, self.c))
            self.lines, self.r, self.c = a.pop()
            self.kind = None

    def insert(self, s, kind="other"):
        self.keep(kind)
        l = self.lines[self.r]
        new = (l[:self.c] + s).split("\n")
        tail, self.c = l[self.c:], len(new[-1])
        new[-1] += tail
        self.lines[self.r:self.r + 1] = new
        self.r += len(new) - 1

    def cut(self, r, c):
        """Remove from (r, c) up to the cursor."""
        self.lines[r:self.r + 1] = [self.lines[r][:c] + self.lines[self.r][self.c:]]
        self.r, self.c = r, c

    def rows(self, room):
        """[(line, start, end)] as they appear on the screen."""
        out = []
        for r, l in enumerate(self.lines):
            start, used, space, i = 0, 0, 0, 0
            while i < len(l):
                n = wide(l[i])
                if used + n > room and i > start:
                    end = space if space > start else i
                    out.append((r, start, end))
                    start = i = end
                    used = 0
                    continue
                used += n
                i += 1
                if l[i - 1] == " ":
                    space = i
            out.append((r, start, len(l)))
        return out

    def where(self, rows):
        return max(i for i, (r, a, _) in enumerate(rows) if r == self.r and a <= self.c)

    def column(self, r, a, b, x):
        """The place in the text at x cells from the left of a row."""
        l, c = self.lines[r], a
        while c < b and x >= wide(l[c]):
            x -= wide(l[c])
            c += 1
        return c - (c == b and b < len(l) and c > a)

    def key(self, k, room, high):
        l, rows = self.lines[self.r], self.rows(room)
        i = self.where(rows)
        if k not in ("up", "down", "pageup", "pagedown"):
            self.goal = None
        if k == "enter":
            m = re.match(r"(\s*)(?:([-*+] )(\[[ xX]\] )?|(\d+)([.)] ))", l)
            if m and self.c == len(l) and not l[m.end():].strip():   # an empty item ends the list
                self.keep("other")
                self.lines[self.r], self.c = "", 0
            else:
                more = m and self.c >= m.end() and m[1] + ((m[2] + ("[ ] " if m[3] else "")) if m[2] else f"{int(m[4]) + 1}{m[5]}") or ""
                self.insert("\n" + more)
        elif k == "tab":
            self.keep("other")
            self.lines[self.r], self.c = "  " + l, self.c + 2
        elif k == "backtab":
            n = min(2, len(l) - len(l.lstrip(" ")))
            self.keep("other")
            self.lines[self.r], self.c = l[n:], max(0, self.c - n)
        elif k == "backspace" and (self.c or self.r):
            self.keep("erase")
            self.cut(*((self.r, self.c - 1) if self.c else (self.r - 1, len(self.lines[self.r - 1]))))
        elif k in ("wordback", "ctrl-w") and self.c:
            self.keep("other")
            self.cut(self.r, len(re.sub(r"\S+\s*$|\s+$", "", l[:self.c])))
        elif k == "ctrl-u" and self.c:
            self.keep("other")
            self.cut(self.r, 0)
        elif k == "delete" and (self.c < len(l) or self.r + 1 < len(self.lines)):
            self.keep("erase")
            c, r = self.c, self.r
            self.r, self.c = (r, c + 1) if c < len(l) else (r + 1, 0)
            self.cut(r, c)
        elif k == "ctrl-z":
            self.back(self.undo, self.redo)
        elif k == "ctrl-y":
            self.back(self.redo, self.undo)
        elif k == "left" and (self.c or self.r):
            self.r, self.c = (self.r, self.c - 1) if self.c else (self.r - 1, len(self.lines[self.r - 1]))
        elif k == "right" and (self.c < len(l) or self.r + 1 < len(self.lines)):
            self.r, self.c = (self.r, self.c + 1) if self.c < len(l) else (self.r + 1, 0)
        elif k == "wordleft":
            self.c = len(re.sub(r"\S+\s*$|\s+$", "", l[:self.c]))
        elif k == "wordright":
            self.c += re.match(r"\s*\S*", l[self.c:]).end()
        elif k in ("home", "ctrl-a"):
            self.c = rows[i][1]
        elif k in ("end", "ctrl-e"):
            self.c = self.column(*rows[i], 10 ** 6)
        elif k in ("up", "down", "pageup", "pagedown"):
            if self.goal is None:
                self.goal = width(l[rows[i][1]:self.c])
            j = max(0, min(len(rows) - 1, i + {"up": -1, "down": 1, "pageup": -high, "pagedown": high}[k]))
            self.r, self.c = rows[j][0], self.column(*rows[j], self.goal)
        if k not in ("backspace", "delete"):
            self.kind = None

    def mark(self, start):
        """Turn the current line into a heading, a list item or a checkbox, or back."""
        self.keep("other")
        l = self.lines[self.r]
        old = re.match(r"\s*(#{1,6} |[-*+] \[[ xX]\] |[-*+] )?", l)[0]
        new = "" if old == start else start
        self.lines[self.r] = new + l[len(old):]
        self.c = max(len(new), self.c + len(new) - len(old))

    def bold(self):
        """The word at the cursor in bold; between words, a place to type bold words."""
        self.keep("other")
        l = self.lines[self.r]
        w = next((m for m in re.finditer(r"[^\s*]+", l) if m.start() <= self.c <= m.end()), None)
        a, b = w.span() if w else (self.c, self.c)
        if w and l[:a].endswith("**") and l[b:].startswith("**"):
            self.lines[self.r], self.c = l[:a - 2] + l[a:b] + l[b + 2:], self.c - 2
        else:
            self.lines[self.r], self.c = l[:a] + "**" + l[a:b] + "**" + l[b:], self.c + 2
