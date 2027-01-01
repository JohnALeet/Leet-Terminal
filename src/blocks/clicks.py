"""The mouse in a Leet Terminal window on Linux and Windows: the x of each block, which turns red under the pointer, and the
buttons in the top line. tmux before 3.7 can't tell where in that line you clicked. The rest goes on to tmux."""
import re, time

MOUSE = re.compile(rb"\x1b\[<(\d+);(\d+);(\d+)([Mm])")
# The buttons that tmux.conf draws in the blocks at the top (where @buttons is set). Keep the words the same there.
WIDE, SMALL = " menu   + terminal   widgets  ", " menu   +   bar  "

def end(right, version):
    """The last column of a block's top line. tmux before 3.6 leaves two columns free there."""
    m = re.search(r"(\d+)\.(\d+)", version)
    return int(right) - 2 * bool(m and (int(m[1]), int(m[2])) < (3, 6))

class Clicks:
    def __init__(self, ask, session, leet, page):
        self.ask, self.session, self.leet, self.page = ask, session, leet, page
        self.panes, self.looked, self.hot = [], 0, None    # where each x is, since when; the red one
        self.closing = self.down = self.taken = None       # pressed and not yet let go: an x, a place, a button

    def keys(self, d):
        return MOUSE.sub(lambda m: b"" if self.mouse(int(m[1]), int(m[2]), int(m[3]), m[4] == b"M") else m[0], d)

    def x_at(self, x, y, age):
        """The block whose x is at this place (counted from 1), if any."""
        if time.time() - self.looked > age:
            self.panes = [l.split() for l in self.ask("list-panes", "-t", self.session, "-F", "#{pane_id} #{pane_right} #{pane_top} #{window_zoomed_flag} #{pane_active} #{version}").splitlines()]
            self.looked = time.time()
        for p, right, top, zoomed, active, version in self.panes:
            if (zoomed == "0" or active == "1") and y == int(top) and end(right, version) - 3 <= x <= end(right, version) + 1:
                return p

    def button(self, x, y):
        """(the block's tty, what leet does) for the button at this place, or None."""
        for l in self.ask("list-panes", "-t", self.session, "-F", "#{pane_right} #{pane_top} #{pane_width} #{pane_at_top} #{window_zoomed_flag} #{pane_active} #{version} #{pane_tty} #{pane_title}").splitlines():
            right, top, wide, first, zoomed, on, version, tty_, title = l.split(" ", 8)
            if title == "widgets" or y != int(top) or (on if zoomed == "1" else first) != "1" or int(wide) < 24:
                continue
            words = WIDE if int(wide) >= 62 else SMALL
            at = x - (end(right, version) - 1 - len(words))         # the x has the last three columns
            for m in re.finditer(r" (menu|\+(?: terminal)?|widgets|bar) ", words):
                if m.start() <= at < m.end():
                    return tty_, {"menu": "back", "+": "terminal", "+ terminal": "terminal"}.get(m[1], "bar")

    def mouse(self, b, x, y, press):
        """One thing the mouse did; True if tmux should not see it."""
        if b == 0 and press:
            self.taken = self.button(x, y)
            if self.taken:
                self.leet(*self.taken)
                return True
            p = self.x_at(x, y, 0)
            if p:
                self.closing = p
                return True
            self.down = (x, y)
        elif b == 0 and self.taken:                        # let go of one of those buttons
            self.taken = None
            return True
        elif b == 0 and self.closing:                      # let go on the same x: close
            p, self.closing = self.closing, None
            if self.x_at(x, y, 0) == p:
                self.ask("kill-pane", "-t", p)
                self.hot, self.looked = None, 0
            return True
        elif b == 0 and self.down == (x, y):               # a plain click, not a drag
            self.page.click(x, y)
        elif b == 35:                                      # only moving
            p = self.x_at(x, y, 1)
            if p != self.hot:
                if self.hot: self.ask("set-option", "-pu", "-t", self.hot, "@hot")
                if p: self.ask("set-option", "-p", "-t", p, "@hot", "1")
                self.hot = p
            self.page.point(x, y)
        return False
