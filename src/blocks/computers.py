"""leet computers: your other computers, and what you can do there."""
import os, re, shlex, socket, sys, threading
from base import HOME
from page import Page
from programs import BIN, WRAP, out
from ui import GREEN, TEXT, DIM, RED

class Computers(Page):
    title, every = "Computers", 20
    NAMES, AT = [], {}                                     # every computer in ~/.ssh/config is listed
    state = None

    def load(self):
        if self.state is None:
            self.state = {}
            try:
                self.me = open(HOME + "/.config/ghostty/here").read().strip()
            except OSError:
                self.me = ""
            known = {s for _, _, s in self.NAMES} | {n for n, _, _ in self.NAMES}
            try:
                hosts = [h for l in open(HOME + "/.ssh/config") for m in [re.match(r"\s*Host\s+(.+)", l, re.I)] if m for h in m[1].split()]
            except OSError:
                hosts = []
            self.rows = [r for r in self.NAMES if r[0] != self.me] + [(h, h, h) for h in hosts if h not in known and not re.search(r"[*?!]", h) and h[0] != "-"]
        for name, _, host in self.rows:
            threading.Thread(target=self.probe, args=(name, host), daemon=True).start()

    def probe(self, name, host):
        addr = self.AT.get(name)
        if not addr:
            conf = dict(l.split(" ", 1) for l in out("ssh", "-G", host)[1].split("\n") if " " in l)
            if "proxyjump" in conf or "proxycommand" in conf:  # behind another computer: only ssh can tell
                self.state[name] = out("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=6", host, "true", wait=15)[0]
                return
            addr = (conf.get("hostname", host), int(conf.get("port", 22)))
        try:
            socket.create_connection(addr, 4).close()
            self.state[name] = True
        except OSError:
            self.state[name] = False

    def buttons(self):
        return [("Check again", "again"), ("Other address", "other")]

    def lines(self, w):
        out_ = []
        for name, label, _ in self.rows:
            on = self.state.get(name)
            out_.append(([("● ", GREEN if on else DIM if on is None else RED), (label, "1;" + TEXT if on else DIM), ("   " + ("on" if on else "checking" if on is None else "off or asleep"), DIM)], ("open", name)))
            out_.append(([("  ", ""), ("Open", GREEN if on else DIM, ("open", name))] + [("Send a file", GREEN if on else DIM, ("send", name))] * (name in [n for n, _, _ in self.NAMES]), None))
            out_.append(([], None))
        return out_

    def do(self, a):
        if a == "again":
            self.state.clear()
            self.load()
        elif a == "other":
            to = self.ui.ask("Address, like user@computer")
            if to and to[0] != "-":
                self.after = (WRAP + "--ssh " + shlex.quote(to) + " ssh " + shlex.quote(to), None)
        elif a[0] == "open":
            ours = a[1] in [n for n, _, _ in self.NAMES]
            self.after = ((BIN if ours else f"{WRAP}--ssh {shlex.quote(a[1])} ssh ") + shlex.quote(a[1]), None)
        elif a[0] == "send":
            s = self.ui.ask(f"Drag files here to send them to {a[1]}", hint="then Return")
            try:
                files = [os.path.expanduser(f) for f in shlex.split(s or "")]
            except ValueError:
                files = [s]
            if s and os.path.exists(os.path.expanduser(s)):
                files = [os.path.expanduser(s)]
            gone = [f for f in files if not os.path.exists(f)]
            if gone:
                self.say(f"No such file: {gone[0]}")
            elif files:
                self.busy("Sending…")
                ok, text = out(sys.executable, BIN + "send", *files, a[1], wait=3600)
                self.say((text.split("\n") or [""])[-1] or ("Sent" if ok else "It was not sent"))
