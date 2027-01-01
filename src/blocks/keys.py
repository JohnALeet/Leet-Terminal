"""leet keys: the shortcut keys, from the file leet-keys."""
import os, re, sys
from base import HOME
from opener import later
from page import Page
from programs import out
from ui import cut, short, GREEN, TEXT, DIM, BOLD

G = HOME + "/.config/ghostty/"
KEYS = G + ("leet-keys-linux" if sys.platform == "linux" and os.path.exists(G + "leet-keys-linux") else "leet-keys")

def keys():
    """[(heading, key as shown, command or "", what it does)]"""
    found, head = [], ""
    names = {"cmd": "Cmd", "opt": "Option", "shift": "Shift", "ctrl": "Ctrl", "up": "↑", "down": "↓", "f2": "F2", "alt": "Alt", "arrows": "arrows"}
    try:
        for l in open(KEYS):
            l = l.strip()
            if l.startswith("# "):
                head = l[2:]
            m = re.match(r"(\S+) = (.*?) \| (.+)", l)
            if m:
                found.append((head, " ".join(names.get(k, k.upper()) for k in m[1].split("+")), "" if m[2] == "-" else m[2], m[3]))
    except OSError:
        pass
    return found

class Keys(Page):
    title, every = "Shortcut keys. Click one to do it; the grey ones only work as keys.", 5
    def load(self):
        self.rows = keys()
    def buttons(self):
        return [("Change them", "edit")]
    def lines(self, w):
        rows, head, two = [], "", w >= 96
        for h, key, command, what in self.rows:
            if h != head:
                rows += [([], None)] * bool(head) + [([(h, "1;" + BOLD)], None)]
                head = h
            rows.append(([(f"  {key:<20}", GREEN if command else DIM), (cut(what, w - 22), TEXT if command else DIM)], ("leet", command) if command else None))
        return rows
    def do(self, a):
        if a == "edit":
            out("/usr/bin/open", "-t", KEYS) if sys.platform == "darwin" else self.say("They are in " + short(KEYS))
        else:
            later(*a[1].split())
            self.after = ()
