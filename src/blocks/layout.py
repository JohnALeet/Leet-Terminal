"""leet layout: where each block opens in a tab."""
from settings import Settings
from ui import width, cut, GREEN, TEXT, DIM, BOLD, AMBER

class Layout(Settings):
    """Pick a block in the list, then click where it should open on the little screen."""
    title, chosen = "Shape of your tabs", "web"
    AT = {"top-left": (0, 0), "top": (1, 0), "top-right": (2, 0), "left": (0, 1), "auto": (1, 1), "right": (2, 1), "bottom-left": (0, 2), "bottom": (1, 2), "bottom-right": (2, 2)}

    def buttons(self):
        return [("Undo all: every block automatic", "clear")]

    def names(self):
        return [n for n, _ in self.leet.WIDGETS + self.leet.MORE if n in self.leet.COMMANDS]

    def screen(self, w):
        """The new tab as it will look, drawn small: locked blocks, and the chosen one in green."""
        W, wide, high = self.leet, min(w - 2, 54), 13
        area, main, boxes = (0, 0, wide, high), (0, 0, wide, high), {}
        order = W.locked_blocks() + [self.chosen] * (self.chosen not in W.locked_blocks() and W.layout(self.chosen)[0] != "auto")
        for n in order:
            place, size, _ = W.layout(n)
            way, (x, y, a, b) = W.side(place, main, area), main
            if way in ("left", "right"):
                new = max(5, min(a - 5, round(wide * size / 100)))
                boxes[n], main = (x if way == "left" else x + a - new, y, new, b), (x + new * (way == "left"), y, a - new, b)
            else:
                new = max(3, min(b - 3, round(high * size / 100)))
                boxes[n], main = (x, y if way == "top" else y + b - new, a, new), (x, y + new * (way == "top"), a, b - new)
        boxes[""] = main
        cells = [[(" ", DIM)] * wide for _ in range(high)]
        for n, (x, y, a, b) in boxes.items():
            style = GREEN if n == self.chosen else AMBER if n else DIM
            for i in range(a):
                for j in range(b):
                    edge = "╭" if (i, j) == (0, 0) else "╮" if (i, j) == (a - 1, 0) else "╰" if (i, j) == (0, b - 1) else "╯" if (i, j) == (a - 1, b - 1) else "─" if j in (0, b - 1) else "│" if i in (0, a - 1) else " "
                    cells[y + j][x + i] = (edge, style)
            label = cut((n + (" (locked)" if W.layout(n)[2] else "")) if n else "your terminal", a - 2)
            for i, ch in enumerate(label):
                cells[y + b // 2][x + (a - len(label)) // 2 + i] = (ch, "1;" + style)
        out_, zone = [], {v: k for k, v in self.AT.items()}
        for j, row in enumerate(cells):                    # nine zones to click on
            parts, cuts = [(" ", DIM)], [0, wide // 3, wide * 2 // 3, wide]
            out_.append((parts + [(ch, st) for ch, st in row], ("zone", tuple(cuts), zone, j * 3 // high)))
        return out_

    def lines(self, w):
        W, rows = self.leet, []
        place, size, locked = W.layout(self.chosen)
        rows.append(([("1  Choose a block:", "1;" + BOLD)], None))
        line, used = [], 0
        for n in self.names():
            p, s_, l = W.layout(n)
            label = n + (" ⚿" if l else "")
            if used and used + width(label) + 3 > w:
                rows.append((line, None))
                line, used = [], 0
            line.append((label, BOLD if n == self.chosen else GREEN if p != "auto" else TEXT, ("block", n)))
            used += width(label) + 3
        rows += [(line, None), ([], None), ([(f"2  Click where {self.chosen} should open. The middle means automatic.", "1;" + BOLD)], None)]
        rows += self.screen(w) + [([], None)]
        where = "opens in the biggest free space" if place == "auto" else f"opens at the {place.replace('-', ' ')}"
        rows += [([("3  Size and lock:  ", "1;" + BOLD), (f"{self.chosen} {where}", TEXT)], None)]
        if place != "auto":
            rows += [([("−", GREEN, ("size", -5)), (f" {size}% ", "1;" + TEXT), ("+", GREEN, ("size", 5)), ("  ", TEXT)] + [(f"{n}%", BOLD if n == size else TEXT, ("exact", n)) for n in (25, 33, 50, 66, 75)], None),
                     ([("● Locked" if locked else "○ Lock it here", AMBER if locked else GREEN, ("lock",)), ("  Locked: opens in every new tab, and other blocks never cut into it.", DIM)], None)]
        rows += [([], None), ([("Changes count from the next block or tab you open.", DIM)], None)]
        return rows

    def do(self, a):
        W = self.leet
        place, size, locked = W.layout(self.chosen)
        if a == "clear":
            if self.ui.choose("Make every block automatic, with no locks?", [("Yes", 1), ("No", 0)]):
                for n in self.names():
                    W.settings().get("place-" + n) and W.save_layout(n, "auto", 50, False)
        elif a[0] == "block":
            self.chosen = a[1]
        elif a[0] == "zone":
            x = self.ui.mouse[0] - 2
            third = 0 if x < a[1][1] else 1 if x < a[1][2] else 2
            W.save_layout(self.chosen, a[2][(third, a[3])], size, locked)
        elif a[0] in ("size", "exact"):
            W.save_layout(self.chosen, place, size + a[1] if a[0] == "size" else a[1], locked)
        elif a[0] == "lock":
            W.save_layout(self.chosen, place, size, not locked)
