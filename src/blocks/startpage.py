"""The start page in a new block on Linux and Windows (src/linux/tools draws it): its buttons light up under the pointer, a
click does what they say, and it is drawn again when its block has another size."""
import collections, os, re, shlex, time

HOME = os.path.expanduser("~")
LIST = HOME + "/.cache/leet-blocks/list/"                  # for each block: where the buttons are, and what they do
FIELDS = "#{pane_id} #{pane_tty} #{pane_left} #{pane_right} #{pane_top} #{pane_bottom} #{pane_current_command} #{pane_active} #{window_zoomed_flag} #{pane_in_mode} #{scroll_position}"
AGAIN = "\x1b[9103~"                                       # bash draws the page again (leet.bash)
BESIDE = re.compile(r"leet (?!recover|browser|recent|theme|fast|check|update|last|continue)")
OWN = "leet files web sysinfo processes usage attach notes resume computers git agents settings picture find projects summary review undo prompts handover keys today requests check".split()

def hits(p, ending=""):
    try:
        with open(LIST + p[1:] + ending) as f:
            return f.read().split("\n")
    except OSError:
        return []

class Page:
    def __init__(self, ask, session, leet):
        self.ask, self.session, self.leet = ask, session, leet
        self.at, self.panes, self.base, self.lit = 0, [], {}, None      # when we looked; the blocks; where the page is in each; the button that is lit
        self.sizes, self.settling, self.asked, self.changes = {}, {}, {}, []
        try:
            with open(HOME + "/.local/bin/tools") as f:
                self.tools = dict(re.findall(r'^row (\S+)\s+"(.*)"', f.read(), re.M))
        except OSError:
            self.tools = {}                                # no list to click on; the rest works

    def look(self):
        self.at, self.base = time.time(), {}
        self.panes = [(l.split(" ") + ["0"])[:11] for l in self.ask("list-panes", "-t", self.session, "-F", FIELDS).splitlines()]

    def under(self, x, y):
        """The block with bash under the mouse: (pane, its tty, left, top, bottom, is it scrolled, how far), or None."""
        for p, tty_, left, right, top, bottom, running, active, zoomed, mode, back in self.panes:
            if (zoomed != "1" or active != "0") and int(left) < x <= int(right) + 1 and int(top) < y <= int(bottom) + 1:
                return (p, tty_, int(left), int(top), int(bottom), mode != "0", int(back or 0)) if running == "bash" else None

    def place(self, x, y, back_too=False):
        """The start page under the mouse: (pane, its tty, row and column in the page, its first row, rows of the block), or None. back_too: also while you are scrolled back."""
        block = self.under(x, y)
        if not block or block[5] and not back_too:
            return None
        p, tty_, left, top, bottom, mode, back = block
        up, high = back if mode else 0, bottom - top
        if p not in self.base:                             # where the page is on the screen now: most of its lines agree on that
            page = hits(p, ".text")
            if not page:
                return None
            places = collections.defaultdict(list)
            for i, l in enumerate(page):
                if l.strip():
                    places[l.rstrip()].append(i)
            votes = collections.Counter(r - i for r, l in enumerate(self.ask("capture-pane", "-p", "-t", p, "-S", str(-up), "-E", str(high - up)).split("\n")) for i in places.get(l.rstrip(), []))
            best = votes.most_common(1)
            self.base[p] = best[0][0] if best and best[0][1] >= 3 else None
        base = self.base[p]
        return None if base is None else (p, tty_, y - 1 - top - base, x - left, base, high + 1)

    def point(self, x, y):
        """The mouse is here."""
        if time.time() - self.at > 0.7:
            self.look()
        self.light(self.place(x, y))

    def light(self, at):
        """The button under the mouse lights up, and says what it does."""
        now = None
        if at:
            p, tty_, row, col, base, high = at
            for l in hits(p, ".hot"):
                if l[:2] == "G ":
                    _, r, a, b, name = l.split(" ", 4)
                    if int(r) == row and int(a) <= col <= int(b):
                        now = (p, tty_, name, base, high)
                        break
        if now == self.lit:
            return
        for one, kind in ((self.lit, "C"), (now, "H")):
            if one:
                p, tty_, name, base, high = one
                out = ""
                for l in hits(p, ".hot"):
                    if l.startswith(f"{kind} {name} "):
                        _, _, r, a, text = l.split(" ", 4)
                        if 0 <= int(r) + base < high:
                            out += f"\x1b[{int(r) + base + 1};{a}H{text}"
                try:
                    f = os.open(tty_, os.O_WRONLY | os.O_NOCTTY | os.O_NONBLOCK)
                    os.write(f, ("\x1b7" + out + "\x1b8").encode())
                    os.close(f)
                except OSError:
                    pass
        self.lit = now

    def click(self, x, y):
        """Do what the button that was clicked says."""
        if self.lit:
            self.light(None)
        self.look()
        at, block = self.place(x, y, True), self.under(x, y)
        if at:
            self.press(*at[:4])
        elif block:
            self.name(x, y, *block)

    def press(self, p, tty_, row, col):
        for l in hits(p)[1:]:
            r, a, b, command = (l.split(" ", 3) + ["", "", "", ""])[:4]
            if not command or int(r) != row or not int(a) <= col <= int(b):
                continue
            self.ask("send-keys", "-t", p, "-X", "cancel")      # scrolled back: down to the prompt again
            if re.match(r"leet (recent (hide|pin)|recover off) ", command):
                self.changes.append((p, self.leet(tty_, *shlex.split(command)[1:])))
            elif BESIDE.match(command):
                self.leet(tty_, *shlex.split(command)[1:])
            else:
                self.type(p, " clear; ~/.local/bin/" + command if command.startswith("tools") else command)
            return

    def type(self, p, words):
        self.ask("send-keys", "-t", p, "C-e", "C-u")       # Ctrl U takes out what is before the cursor, so go to the end first
        self.ask("send-keys", "-t", p, "-l", words)
        self.ask("send-keys", "-t", p, "Enter")

    def name(self, x, y, p, tty_, left, top, _, mode, back):
        """The plain list of tools, where the page could not be drawn: the name that was clicked is read from the screen."""
        row, col = y - 1 - top - back, x - 1 - left
        line = self.ask("capture-pane", "-p", "-t", p, "-S", str(row), "-E", str(row)).rstrip("\n")
        cut = re.match(r"\s*↻ .*\[([\w-]{4,})\]\s*$", line)      # a chat that was cut off: go back into it
        name = None
        if not cut:
            short = line.split() and all(w.lstrip("/") in self.tools for w in line.split())
            for n, does in self.tools.items():
                m = re.search(rf"(?:^| )/?{re.escape(n)}(?= |$)" if short else rf"(?:^| )/?{re.escape(n)} +{re.escape(does[:12])}", line)
                if m and m.start() <= col < m.start() + (11 if short else 38):
                    name = n
                    break
            else:
                return
        if mode:
            self.ask("send-keys", "-t", p, "-X", "cancel")
        if name in OWN:
            self.leet(tty_, *{"leet": ["bar"], "picture": ["background", "next"]}.get(name, [name]))
        else:
            self.type(p, "leet recover " + cut[1] if cut else {"recover": "leet recover last"}.get(name, name))

    def again(self):
        """All pages have to be drawn again."""
        self.sizes = dict.fromkeys(self.sizes, "")
        self.settling.clear()

    def refit(self):
        """The page is drawn for another size than its block has now: draw it again, or its lines wrap and no click fits."""
        for p, job in self.changes[:]:                    # redraw a live page after pin or hide finishes
            if job.poll() is not None:
                self.changes.remove((p, job))
                self.sizes[p] = ""
        for l in self.ask("list-panes", "-s", "-t", self.session, "-F", "#{pane_id} #{pane_width}x#{pane_height} #{pane_current_command}").splitlines():
            p, size, running = l.split(" ", 2)
            if running == "bash" and os.path.exists(LIST + p[1:] + ".live"):
                drawn = "\n".join(hits(p, ".size")) or size
                if self.sizes.get(p) == "" or drawn != size and self.asked.get(p) != size:
                    if self.settling.get(p) != size:       # tmux tells the shell a little later: draw at the next look, once the size stays
                        self.settling[p] = size
                        continue
                    self.ask("send-keys", "-t", p, "-l", AGAIN)
                    self.asked[p], self.at, self.lit = size, 0, None
                elif drawn == size:
                    self.asked.pop(p, None)
            self.settling.pop(p, None)
            self.sizes[p] = size
