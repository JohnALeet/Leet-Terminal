"""What every clickable page has: a heading, a row of buttons and a list that scrolls. ui.py draws it."""
import time
from base import reloaded
from ui import width, DIM, BOLD, AMBER, TILE

class Again(Exception):
    """leet reload: this page starts afresh."""

class Page:
    """A heading, a row of buttons and a list that scrolls."""
    title, every = "", 60
    def __init__(self, ui):
        self.ui, self.top, self.said, self.said_at, self.after = ui, 0, "", 0, None
        self.load()

    def load(self): pass
    def buttons(self): return []
    def lines(self, w): return []                          # [(parts, action)], parts are [(words, style)]
    def typed(self, e): return False                       # a page may take the keys itself
    def say(self, s): self.said, self.said_at = s, time.time()

    def draw(self):
        ui = self.ui
        ui.frame()
        ui.put(1, 0, self.title, "1;" + BOLD, ui.w - 2)
        row, t = self.buttons() + [("Close", "quit", DIM)], ui.touch
        if t:                                              # big buttons at the bottom, near the thumb
            use, high = 0, 3
            for label, *_ in row:
                if use and use + width(label) + 3 > ui.w:
                    use, high = 0, high + 3
                use += width(label) + 3
            ui.buttons(1, ui.h - high, row)
            y, lines, high = 2, self.lines(ui.w - 3), max(1, ui.h - high - 3)
        else:
            y = ui.buttons(1, 1, row) + 1
            lines, high = self.lines(ui.w - 3), max(1, ui.h - y - 1)
        self.top = max(0, min(self.top, len(lines) - high))
        shown = lines[self.top:self.top + high]
        for r, (parts, action) in enumerate(shown, y):
            x, over = 1, action is not None and ui.over(0, r, ui.w)
            if over:
                ui.put(0, r, " " * ui.w, TILE)
            for part in parts:
                if len(part) == 3:                         # a small button inside a line
                    if t:                                  # a finger may land a line above or below
                        ui.hits.insert(0, (x, r - 1, x + width(part[0]) + 2, r + 2, part[2]))
                    x = ui.button(x, r, part[0], part[2], part[1])
                else:
                    x = ui.put(x, r, part[0], part[1] + (";" + TILE if over else ""))
            if action is not None:
                spare = t and r - y + 1 < len(shown) and shown[r - y + 1] == ([], None)
                ui.hits.insert(0, (0, r, ui.w, r + 1 + bool(spare), action))
        if self.said and time.time() - self.said_at < 8:
            ui.put(1, 1 if t else ui.h - 1, self.said, AMBER, ui.w - 2)
        ui.flush()

    def busy(self, s):
        self.say(s)
        self.draw()

    def run(self):
        """Returns the command that should take over the block, if any."""
        loaded, stamp, wrote = time.time(), reloaded(), False
        while self.after is None:
            self.draw()
            e = self.ui.event(0.5)
            wrote = wrote or e[0] in ("text", "paste")        # words you typed here are not thrown away
            if reloaded() != stamp and not wrote and e[0] not in ("click", "drag"):
                raise Again
            if self.typed(e):
                continue
            if time.time() - loaded > self.every:
                self.load()
                loaded = time.time()
            if e[0] == "wheel":
                self.top += e[1]
            elif e in (("text", "q"), ("key", "esc"), ("key", "ctrl-c")):
                return
            elif e[0] == "key" and e[1] in ("up", "down", "pageup", "pagedown"):
                self.top += {"up": -1, "down": 1, "pageup": -10}.get(e[1], 10)
            elif e[0] == "click":
                a = self.ui.clicked(e)
                if a == "quit":
                    return
                if a is not None:
                    self.do(a)
        return self.after
