"""leet layout: where each block opens in a tab."""
from settings import Settings
from ui import width, cut, GREEN, TEXT, DIM, BOLD, AMBER

def split_size(total, remaining, percent, minimum):
    if remaining <= minimum:                               # keep some space for the terminal, even in a crowded preview
        return remaining // 2
    return max(minimum, min(remaining - minimum, round(total * percent / 100)))

class Layout(Settings):
    """Pick a block in the list, then click where it should open on the little screen."""
    title, chosen = "Shape of your tabs", "web"
    AT = {"top-left": (0, 0), "top": (1, 0), "top-right": (2, 0),
          "left": (0, 1), "auto": (1, 1), "right": (2, 1),
          "bottom-left": (0, 2), "bottom": (1, 2), "bottom-right": (2, 2)}

    def buttons(self):
        return [("Undo all: every block automatic", "clear")]

    def names(self):
        return [n for n, _ in self.leet.WIDGETS + self.leet.MORE if n in self.leet.COMMANDS]

    def boxes(self, wide, high):
        """Carve the locked blocks and the chosen block out of the free space."""
        if not wide:
            return
        area = main = (0, 0, wide, high)
        order = self.leet.locked_blocks()
        if self.chosen not in order and self.leet.layout(self.chosen)[0] != "auto":
            order = order + [self.chosen]
        for name in order:
            place, size, locked = self.leet.layout(name)
            side = self.leet.side(place, main, area)
            x, y, cols, rows = main
            if side in ("left", "right"):
                take = split_size(wide, cols, size, 5)
                box = (x if side == "left" else x + cols - take, y, take, rows)
                main = (x + take if side == "left" else x, y, cols - take, rows)
            else:
                take = split_size(high, rows, size, 3)
                box = (x, y if side == "top" else y + rows - take, cols, take)
                main = (x, y + take if side == "top" else y, cols, rows - take)
            if take:
                yield name, box, locked
        yield "", main, False

    def screen(self, w):
        """The new tab as it will look, drawn small: locked blocks, and the chosen one in green."""
        wide, high = max(0, min(w - 2, 54)), 13
        cells = [[(" ", DIM)] * wide for _ in range(high)]
        for name, (x, y, cols, rows), locked in self.boxes(wide, high):
            style = GREEN if name == self.chosen else AMBER if name else DIM
            for j in range(rows):
                left, fill, right = "╭─╮" if j == 0 else "╰─╯" if j == rows - 1 else "│ │"
                line = (left + fill * (cols - 2) + right)[:cols]
                cells[y + j][x:x + cols] = [(ch, style) for ch in line]
            label = cut((name or "your terminal") + (" (locked)" if locked else ""), cols - 2)
            start = x + (cols - len(label)) // 2
            cells[y + rows // 2][start:start + len(label)] = [(ch, "1;" + style) for ch in label]
        zones = {point: place for place, point in self.AT.items()}
        cuts = (0, wide // 3, wide * 2 // 3, wide)
        return [([(" ", DIM)] + row, ("zone", cuts, zones, j * 3 // high)) for j, row in enumerate(cells)]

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
            sizes = [("−", GREEN, ("size", -5)), (f" {size}% ", "1;" + TEXT), ("+", GREEN, ("size", 5)), ("  ", TEXT)]
            sizes += [(f"{n}%", BOLD if n == size else TEXT, ("exact", n)) for n in (25, 33, 50, 66, 75)]
            lock = ("● Locked" if locked else "○ Lock it here", AMBER if locked else GREEN, ("lock",))
            rows += [(sizes, None), ([lock, ("  Locked: opens in every new tab, and other blocks never cut into it.", DIM)], None)]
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
