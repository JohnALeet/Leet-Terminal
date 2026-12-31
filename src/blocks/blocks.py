#!/usr/bin/env python3
"""Leet Terminal's clickable blocks: resume, computers, git, settings. Started by leet."""
import glob, json, os, re, shlex, shutil, socket, subprocess, sys, threading, time
from ui import UI, width, cut, GREEN, TEXT, DIM, BOLD, AMBER, RED, BLUE, TILE, TILE_ON

HOME = os.path.expanduser("~")
BIN = HOME + "/.local/bin/"
WRAP = "python3 " + HOME + "/.local/share/leet-blocks/wrap.py "

def ghostty_app():
    """Ghostty.app and Leet Terminal.app have one id, and with both running 'application id' may ask the one with no
    windows. The copy that holds this terminal, or the most terminals; "" while only one runs. As in leet."""
    try:
        rows = [r for r in (l.split(None, 3) for l in subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,tty=,comm="], capture_output=True,
                text=True, timeout=3).stdout.splitlines()) if len(r) == 4]
        mine = os.environ.get("LEET_TTY") or (os.ttyname(0) if os.isatty(0) else "")
    except (OSError, subprocess.SubprocessError):
        return ""
    apps = {r[0]: r[3][:-len("/Contents/MacOS/ghostty")] for r in rows if r[3].endswith(".app/Contents/MacOS/ghostty")}
    if len(apps) < 2:
        return ""
    held = {p: ["/dev/" + r[2] for r in rows if r[1] == p] for p in apps}
    best = max(apps, key=lambda p: (mine in held[p], len(held[p])))
    return apps[best] if held[best] else ""

def out(*args, cwd=None, wait=20):
    """(worked, what it printed)"""
    if args and args[0] == "/usr/bin/osascript" and any('application id "com.mitchellh.ghostty"' in a for a in args):
        app = ghostty_app()
        if app:
            args = tuple(a.replace('application id "com.mitchellh.ghostty"', 'application "' + app.replace('"', '') + '"') for a in args)
    try:
        r = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=wait,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"})
        return r.returncode == 0, r.stdout.decode("utf-8", "replace").rstrip("\n")
    except subprocess.TimeoutExpired:
        return False, "It took too long and was stopped."
    except OSError as e:
        return False, str(e)

def become(command, folder=None):
    """Hand the block over to a command, run by a login shell so its tools are found."""
    if folder:
        os.chdir(folder)
    if sys.platform == "darwin":
        os.execv("/bin/zsh", ["zsh", "-lic", command])
    os.execvp("bash", ["bash", "-ic", wrapped(command)])

def wrapped(command):
    """For bash: an AI runs inside wrap.py, as attach.zsh does it on a Mac. Once: where .bashrc has a function for it, that one."""
    m = re.match(r"(?:\w+=\S* +)*(claude|kiro-cli|gemini|codex|aider|opencode|goose|copilot|cursor-agent|qwen)(?![^\s;&|])", command)
    if not m or sys.platform == "darwin" or "com.termux" in os.environ.get("PREFIX", ""):
        return command
    return f"declare -F {m[1]} >/dev/null || function {m[1]} {{ {WRAP}{m[1]} \"$@\"; }}; {command}"

def tab(command, folder, blocks=""):
    """Run a command in a new tab, with these blocks beside it. False where this terminal has no tabs of its own."""
    if os.environ.get("SSH_CONNECTION"):
        return False
    if sys.platform == "darwin" and os.environ.get("TERM_PROGRAM") == "ghostty":
        # With the widget bar, if new tabs have it; a normal shell once the program ends.
        more = f"; leet _blocks {blocks}" if blocks else ""
        inner = f"( {{ leet _solo 2>/dev/null && leet _start{more} }} <$TTY >/dev/null 2>&1 & ); {command}; exec /bin/zsh -l"
        return out("/usr/bin/osascript", "-e", """on run argv
            tell application id "com.mitchellh.ghostty"
              set cfg to new surface configuration
              set command of cfg to item 1 of argv
              set initial working directory of cfg to item 2 of argv
              if (count of windows) is 0 then
                new window with configuration cfg
              else
                new tab in front window with configuration cfg
              end if
            end tell
          end run""", "/bin/zsh -lic " + shlex.quote(inner), folder)[0]
    if os.environ.get("TMUX") and "/leet," in os.environ["TMUX"]:
        more = f'( {shlex.quote(BIN + "leet")} _blocks {blocks} <"$(tty)" >/dev/null 2>&1 & ); ' if blocks else ""      # the bar comes from a tmux hook
        return out("tmux", "-L", "leet", "new-window", "-c", folder, "exec bash -ic " + shlex.quote(more + wrapped(command) + "; exec bash"))[0]
    return False

def chat_command(id_, copy=False):
    return "claude --resume " + shlex.quote(id_) + " --fork-session" * copy

def this_chat(id_):
    """leet chat, typed inside Claude as ! leet chat: a copy of that chat in a new tab."""
    id_ = id_ or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    found = glob.glob(HOME + f"/.claude/projects/*/{glob.escape(id_)}.jsonl") if id_ else []
    if id_ and not found:                                  # Claude saves a chat only after its first message
        sys.exit("This chat has nothing to copy yet. Send Claude a message first, then type:  ! leet chat")
    if not found:
        sys.exit("Type this inside a Claude chat:  ! leet chat")
    folder = (chat(found[0]) or ("", os.getcwd()))[1]
    command = chat_command(id_, copy=True)
    if tab(command, folder):
        print("A copy of this chat is open in a new tab. The two go on separately from here.")
    else:
        print(f"This terminal has no tabs I can open. In a new one, type:\n  cd {shlex.quote(folder)} && {command}")

class Again(Exception):
    """leet reload: this page starts afresh."""

def reloaded():
    try:
        return os.stat(HOME + "/.cache/leet-blocks/reload").st_mtime_ns
    except OSError:
        return 0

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

def ago(t):
    s = max(0, time.time() - t)
    for n, unit in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if s >= n:
            return f"{int(s // n)} {unit}{'s' if s >= 2 * n else ''} ago"
    return "just now"

# ---------------------------------------------------------------- resume

def chat(path):
    """(title, folder it ran in) of a saved Claude chat, from its start and end only."""
    name = folder = first = ""
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        f.seek(0)
        head = f.read(300_000)
        f.seek(max(0, size - 400_000))
        tail = f.read()
    for l in head.split(b"\n"):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        if d.get("entrypoint", "cli") not in ("cli", "claude-vscode", "claude-desktop"):   # started by a program
            return None
        folder = folder or d.get("cwd", "")
        c = d["message"].get("content") if d.get("type") == "user" and not d.get("isMeta") and isinstance(d.get("message"), dict) else None
        c = next((p.get("text") for p in c if isinstance(p, dict) and p.get("type") == "text"), "") if isinstance(c, list) else c
        if isinstance(c, str) and c and not first and c[0] != "<":
            first = c.strip().split("\n")[0]
    for kind in (b'"customTitle":', b'"aiTitle":'):         # the last one is the newest
        i = max(tail.rfind(kind), -1)
        text = tail if i >= 0 else head
        i = text.rfind(kind)
        if i >= 0:
            try:
                name = json.JSONDecoder().raw_decode(text[i + len(kind):].decode("utf-8", "ignore").lstrip())[0]
                break
            except ValueError:
                pass
    return (name or first, folder) if (name or first) and folder else None

class Resume(Page):
    title, every = "Your Claude chats, newest first. Click one to open it in a tab.", 30
    known, words = {}, ""

    def load(self):
        rows = []
        for p in glob.glob(HOME + "/.claude/projects/*/*.jsonl"):
            try:
                rows.append((os.path.getmtime(p), p))
            except OSError:
                pass
        self.rows = []
        for t, p in sorted(rows, reverse=True)[:150]:
            if p not in self.known or self.known[p][0] != t:
                try:
                    self.known[p] = (t, chat(p))
                except OSError:
                    continue
            if self.known[p][1]:
                self.rows.append((t, p) + self.known[p][1])

    def buttons(self):
        return [("+ New chat", "new"), ("Search", "search")] + [("Show all", "all")] * bool(self.words)

    def lines(self, w):
        rows = [r for r in self.rows if all(x in (r[2] + " " + r[3]).lower() for x in self.words.lower().split())]
        out_ = []
        import recent
        stars = recent.pinned()
        rows.sort(key=lambda r: os.path.basename(r[1])[:-6] not in stars)      # pinned ones first
        for t, p, name, folder in rows:
            star = os.path.basename(p)[:-6] in stars
            place = folder.replace(HOME, "~", 1) + ("" if os.path.isdir(folder) else " (folder is gone)")
            out_ += [([("★ " if star else "☆ ", AMBER if star else DIM, ("pin", p, folder, name, t)), (cut(name, w - 24), "1;" + TEXT, ("go", p, folder)), ("   unpin" if star else "   pin to the start list", DIM, ("pin", p, folder, name, t))], None), ([(cut(f"{ago(t)}  ·  {place}", w), DIM)], ("go", p, folder)), ([], None)]
        return out_ or [([("No chats found.", DIM)], None)]

    def do(self, a):
        if a == "new":
            if not tab("claude", os.getcwd()):
                self.after = ("claude", None)
            else:
                self.after = ()
        elif a == "search":
            self.words, self.top = self.ui.ask("Chats with these words in their title or folder", self.words) or "", 0
        elif a == "all":
            self.words = ""
        elif a[0] == "pin":
            import recent
            on = recent.pin("Claude", a[3], a[2], chat_command(os.path.basename(a[1])[:-6]), a[4])
            self.say("Pinned: it stays on the list in every new terminal." if on else "No longer pinned.")
        elif not os.path.isdir(a[2]):
            self.say("Its folder is gone, so Claude can't open it.")
        else:
            how = 1
            if time.time() - os.path.getmtime(a[1]) < 120:
                how = self.ui.choose("This chat was used a moment ago. Is it still open?", [("Yes, open a copy of it", 2), ("No, go on with it", 1)])
            if how:
                command = chat_command(os.path.basename(a[1])[:-6], copy=how == 2)
                self.after = () if tab(command, a[2]) else (command, a[2])

# ------------------------------------------------------------- computers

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

# ------------------------------------------------------------------- git

PROJECTS = HOME + "/.cache/leet-blocks/projects.json"      # {folder: when you last opened it here}

def visited():
    try:
        with open(PROJECTS) as f:
            return {p: t for p, t in json.load(f).items() if os.path.exists(p + "/.git")}
    except (OSError, ValueError, AttributeError):
        return {}

def visit(root):
    try:
        all_ = {**visited(), root: time.time()}
        os.makedirs(os.path.dirname(PROJECTS), exist_ok=True)
        with open(PROJECTS + ".new", "w") as f:
            json.dump(dict(sorted(all_.items(), key=lambda x: -x[1])[:60]), f)
        os.replace(PROJECTS + ".new", PROJECTS)
    except OSError:
        pass

def projects():
    """[(when you last worked on it, folder)], newest first: opened here, changed or committed in git, or talked about with an AI."""
    found = dict(visited())
    def saw(root, t):
        found[root] = max(found.get(root, 0), t)
    import recent
    usual = [os.path.dirname(g) for g in glob.glob(HOME + "/[Pp]rojects/*/.git") + glob.glob(HOME + "/[Pp]rojects/*/*/.git") + glob.glob(HOME + "/*/.git")]
    real = {os.path.realpath(p) for p in usual}
    for root in usual + [p for p in recent.scan() if os.path.realpath(p) not in real and os.path.exists(p + "/.git")]:
        g = root + "/.git"
        if os.path.isfile(g):                              # a second copy of a project keeps its record elsewhere
            try:
                g = os.path.join(root, open(g).read().split("gitdir:", 1)[1].strip())
            except (OSError, IndexError):
                pass
        saw(root, max((os.path.getmtime(f) for f in (g + "/logs/HEAD", g + "/index", g + "/HEAD") if os.path.exists(f)), default=0))
    names = {re.sub(r"[^A-Za-z0-9]", "-", root): root for root in found}
    for d in glob.glob(HOME + "/.claude/projects/*"):      # Claude keeps a folder for each project, named after its path
        root = names.get(os.path.basename(d))
        if root:
            saw(root, max((os.path.getmtime(f) for f in glob.glob(d + "/*.jsonl")), default=0))
    return sorted(((t, p) for p, t in found.items()), reverse=True)

class Git(Page):
    every, root, view, picked, tab, states, fetched = 5, None, None, None, "changes", {}, 0

    def git(self, *a, wait=20, root=None):
        return out("git", "-c", "color.ui=false", "-c", "core.quotepath=false", *a, cwd=root or self.root, wait=wait)

    def load(self):
        if self.root is None:
            ok, top = out("git", "rev-parse", "--show-toplevel")
            self.root, self.recent = top if ok else "", projects()
            self.root and visit(self.root)
        if not self.root:
            self.title, self.found = "Your projects, last worked on first", projects()
            if not getattr(self, "asking", False):
                self.asking = True
                threading.Thread(target=self.look, args=([p for _, p in self.found[:40]],), daemon=True).start()
            return
        if time.time() - self.fetched > 300:               # is there something new on the server? asked quietly
            self.fetched = time.time()
            threading.Thread(target=self.git, args=("fetch", "--quiet"), kwargs={"wait": 40, "root": self.root}, daemon=True).start()
        ok, s = self.git("status", "--porcelain=v2", "--branch", "-z")
        if not ok:
            self.say(s.split("\n")[0])
            self.files, self.branch, self.ahead, self.behind, self.counts, self.last, self.picked, self.seen = [], "", 0, 0, {}, [], set(), set()
            self.title = os.path.basename(self.root)
            return
        head, files, parts = {}, [], s.split("\0")
        while parts:
            p = parts.pop(0)
            if p.startswith("# branch."):
                k, _, v = p[9:].partition(" ")
                head[k] = v
            elif p[:2] in ("1 ", "2 "):
                f = p.split(" ", 8 if p[0] == "1" else 9)
                old = parts.pop(0) if p[0] == "2" else None
                files.append((f[-1], f[1], old))
            elif p[:2] == "u ":
                files.append((p.split(" ", 10)[-1], "UU", None))
            elif p[:2] == "? ":
                files.append((p[2:], "??", None))
        self.files = files
        self.branch = head.get("head", "")
        self.ahead, self.behind = ([abs(int(n)) for n in head["ab"].split()] if "ab" in head else (None, 0))
        if self.picked is None:
            self.picked, self.seen = set(), set()
        for f, how, _ in files:                            # new files are left out until you tick them
            if f not in self.seen:
                self.seen.add(f)
                if how != "??":
                    self.picked.add(f)
        self.counts = {}                                   # lines added and removed in each file
        ok, s = self.git("diff", "HEAD", "--numstat", "-z", "--no-renames")
        for l in s.split("\0") if ok else []:
            f = l.split("\t")
            if len(f) == 3:
                self.counts[f[2]] = (f[0], f[1])
        self.last = [l.split("\x1f") for l in self.git("log", "-80", "--format=%h%x1f%ct%x1f%an%x1f%s")[1].split("\n") if l.count("\x1f") == 3]
        far = "not on the server yet" if self.ahead is None else ", ".join([f"↑ {self.ahead} to push"] * bool(self.ahead) + [f"↓ {self.behind} to pull"] * bool(self.behind)) or "✓ up to date"
        self.title = f"{os.path.basename(self.root)}  ⎇ {self.branch}  {far}"

    def look(self, roots):
        """What each project is waiting for, one by one, while the list is already shown."""
        for r in roots:
            ok, s = self.git("status", "--porcelain=v2", "--branch", root=r, wait=8)
            if ok:
                l = s.split("\n")
                ab = next((x.split()[2:] for x in l if x.startswith("# branch.ab")), ["+0", "-0"])
                self.states[r] = (next((x[14:] for x in l if x.startswith("# branch.head")), ""), sum(1 for x in l if x and x[0] != "#"), int(ab[0]), -int(ab[1]))
        self.asking = False

    def buttons(self):
        if not self.root:
            return []
        if self.view is not None:
            return [("‹ Back", "back")]
        n = len([f for f in self.files if f[0] in self.picked])
        tabs = [((f"Changes {len(self.files)}" if self.files else "Changes"), "changes"), ("History", "log"), ("Branches", "branches")]
        row = [(label, a, BOLD if a == {"changes": "changes", "log": "log", "branches": "branches"}[self.tab] else DIM) for label, a in tabs]
        return row + [(f"✓ Commit {n}", "commit", GREEN if n else DIM), ("↑ Push" + (f" {self.ahead}" if self.ahead else ""), "push", GREEN if self.ahead or self.ahead is None else DIM),
                      ("↓ Pull" + (f" {self.behind}" if self.behind else ""), "pull", GREEN if self.behind else DIM), ("Web page", "web", DIM)]

    def lines(self, w):
        if not self.root:
            rows = []
            for t, f in self.found:
                branch, changed, up, down = self.states.get(f, ("", 0, 0, 0))
                note = [(f"  {changed} changed", AMBER)] * bool(changed) + [(f"  ↑{up}", GREEN)] * bool(up) + [(f"  ↓{down}", BLUE)] * bool(down)
                rows += [([(cut(os.path.basename(f), w // 2), "1;" + TEXT), ("  " + branch, DIM)] + note, ("root", f)),
                         ([(cut(f"{ago(t)}  ·  {f.replace(HOME, '~', 1)}", w), DIM)], ("root", f)), ([], None)]
            return rows or [([("No projects found.", DIM)], None)]
        if self.view is not None:
            def look(l):
                if l[:3] in ("+++", "---") or re.match(r"diff|index|new file|deleted file|similarity|rename", l):
                    return DIM
                return GREEN + ";48;2;22;48;26" if l[:1] == "+" else RED + ";48;2;58;26;26" if l[:1] == "-" else AMBER if l[:2] == "@@" else TEXT
            return [([(cut(l.replace("\t", "    "), w), look(l))], None) for l in self.view]
        chips, used = [("Projects ", DIM)], 9              # the ones you worked on last, one click away
        for _, p in self.recent[:8]:
            name = cut(os.path.basename(p), 22)
            if used + width(name) + 14 > w:
                break
            chips.append((name, BOLD if p == self.root else DIM, ("root", p)))
            used += width(name) + 3
        rows = [(chips + [("All…", GREEN, "other")], None), ([], None)]
        if self.tab == "log":
            for h, t, who, text in self.last:
                tail = f"  {ago(int(t))}"
                rows.append(([(h + " ", AMBER), (cut(text, max(8, w - width(tail) - len(h) - 1)), TEXT), (tail, DIM)], ("show", h)))
            return rows + [([("No commits yet.", DIM)], None)] * (not self.last)
        if self.tab == "branches":
            rows.append(([("+ New branch", GREEN, "new-branch")], None))
            rows.append(([], None))
            ok, s = self.git("for-each-ref", "--sort=-committerdate", "--count=60", "--format=%(refname:short)%1f%(committerdate:unix)%1f%(contents:subject)", "refs/heads")
            for name, t, text in [l.split("\x1f") for l in s.split("\n") if l.count("\x1f") == 2] if ok else []:
                here = name == self.branch
                rows.append(([("● " if here else "○ ", GREEN if here else DIM), (cut(name, w // 2) + "  ", "1;" + TEXT), (cut(f"{ago(int(t or 0))}  {text}", max(6, w - min(width(name), w // 2) - 5)), DIM)], None if here else ("switch", name)))
            return rows
        if not self.files:
            rows += [([("✓ Everything is committed.", GREEN)], None), ([], None), ([("Last commits", "1;" + BOLD)], None)]
            return rows + [([(h + " ", AMBER), (cut(text, max(8, w - 24)), TEXT), (f"  {ago(int(t))}", DIM)], ("show", h)) for h, t, _, text in self.last[:6]]
        what = {"M": "changed", "A": "added", "D": "deleted", "R": "renamed", "?": "new", "U": "conflict", "T": "changed", "C": "copied"}
        rows.append(([("All", GREEN, "all"), ("None", GREEN, "none"), ("  Tick what to commit. Click a name to see what changed.", DIM)], None))
        for f, how, _ in self.files:
            on = f in self.picked
            k = "U" if "U" in how else how.replace(".", "")[-1:]
            plus, minus = self.counts.get(f, ("", ""))
            folder, name = os.path.split(f)
            tail = (f"  +{plus}" if plus not in ("", "0", "-") else ""), (f" −{minus}" if minus not in ("", "0", "-") else "")
            room = max(8, w - 15 - len(tail[0]) - len(tail[1]))
            rows.append(([(" ■ " if on else " □ ", GREEN if on else DIM, ("tick", f)), (f"{what.get(k, how):<9}", RED if k in "UD" else GREEN if k in "A?" else AMBER), (cut(name, room), "1;" + TEXT)]
                         + [(cut("  " + folder, max(0, room - width(name))), DIM)] * bool(folder and room - width(name) > 4) + [(tail[0], GREEN), (tail[1], RED)], ("diff", f, how)))
            rows += [([], None)] * self.ui.touch
        return rows

    def do(self, a):
        if a == "back":
            self.view, self.top = None, 0
        elif a == "other":
            self.root, self.top = "", 0
            self.load()
        elif a in ("log", "changes", "branches"):
            self.tab, self.top = a, 0
        elif a == "all":
            self.picked = {f for f, _, _ in self.files}
        elif a == "none":
            self.picked = set()
        elif a == "web":
            ok, url = self.git("remote", "get-url", "origin")
            m = re.match(r"(?:https?://(?:[^@/]*@)?|ssh://git@|git@)([^/:]+)[/:](.+?)(?:\.git)?/?$", url) if ok else None
            if not m:
                return self.say("This project has no page on the web.")
            subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", f"https://{m[1]}/{m[2]}"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif a == "new-branch":
            name = re.sub(r"\s+", "-", self.ui.ask("Name of the new branch") or "")
            if name:
                ok, s = self.git("switch", "-c", name)
                self.say(f"You are now on {name}. Your changes came along." if ok else s.split("\n")[-1])
                self.load()
        elif a[0] == "switch":
            ok, s = self.git("switch", a[1], wait=60)      # git refuses if that would lose a change
            self.say(f"You are now on {a[1]}." if ok else "Commit first: these changes would be lost." if "overwritten" in s else s.split("\n")[-1])
            self.load()
        elif a[0] == "show":
            self.view, self.top = self.git("show", "--stat", "--patch", "--date=format:%d %b %Y %H:%M", "--format=%s%n%n%b%n%an, %ad", a[1])[1].split("\n")[:5000], 0
        elif a == "pull":
            self.busy("Pulling…")
            self.say(self.git("pull", "--ff-only", wait=120)[1].split("\n")[-1])
            self.load()
        elif a == "push":
            if self.ahead == 0:
                return self.say("Everything is already pushed.")
            args = [] if self.ahead is not None else ["-u", "origin", self.branch]
            if not self.ui.choose(f"Push {self.branch} of {os.path.basename(self.root)}?", [("Push", 1), ("Not now", 0)]):
                return
            self.busy("Pushing…")
            ok, s = self.git("push", *args, wait=300)
            self.say("Pushed." if ok else s.split("\n")[-1])
            self.load()
        elif a == "commit":
            self.load()
            files = [f for f in self.files if f[0] in self.picked]
            if not files:
                return self.say("Tick at least one file first.")
            if any("U" in how for _, how, _ in files):
                return self.say("Settle the conflicts first.")
            text = self.ui.ask(f"What did you change? ({len(files)} files)")
            if not text:
                return
            self.busy("Committing…")
            names = [f for f, _, _ in files] + [old for _, _, old in files if old]
            new = [f for f, how, _ in files if how == "??"]
            ok, s = self.git("--literal-pathspecs", "add", "--", *new) if new else (True, "")
            if ok:                                         # only the ticked files, whatever else is staged
                ok, s = self.git("--literal-pathspecs", "commit", "-m", text, "--only", "--", *names, wait=600)
            self.say(f"Committed: {text}" if ok else next((l for l in reversed(s.split("\n")) if l.strip()), "It was not committed"))
            if not ok and s.count("\n"):
                self.view, self.top = s.split("\n"), 0
            self.load()
        elif a[0] == "root":
            self.root, self.picked, self.top, self.tab, self.fetched = a[1], None, 0, "changes", 0
            visit(self.root)
            self.recent = projects()
            self.load()
        elif a[0] == "tick":
            self.picked ^= {a[1]}
        elif a[0] == "diff":
            if a[2] == "??":
                try:
                    with open(os.path.join(self.root, a[1]), encoding="utf-8", errors="replace") as f:
                        self.view = ["+" + l for l in f.read(200_000).split("\n")]
                except OSError as e:
                    return self.say(e.strerror)
            else:
                self.view = self.git("--literal-pathspecs", "diff", "HEAD", "--", a[1])[1].split("\n")
            self.top = 0

# ---------------------------------------------------------------- attach

KEPT = HOME + "/.local/share/leet-blocks/attached/"        # pictures and text that had no file of their own
WSL = os.path.isdir("/mnt/c/Windows")
PHONE = "com.termux" in os.environ.get("PREFIX", "")
WIN = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
TMUX = ["tmux", "-L", "leet"]

def powershell(script, wait=600):
    r = subprocess.run([WIN, "-NoProfile", "-STA", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + script], cwd="/mnt/c/Users",
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=wait)
    return r.stdout.decode("utf-8", "replace").replace("\r", "").strip()

def linux_path(p):
    return out("wslpath", "-u", p)[1]

def new_file(kind):
    os.makedirs(KEPT, exist_ok=True)
    return KEPT + time.strftime(f"%Y-%m-%d-%H%M%S.{kind}")

class Attach(Page):
    title, every = "Attach anything on this computer", 20
    words, found, looking, chosen, asked = "", [], False, (), 0

    def typed(self, e):
        """Typing searches at once; no need to click anything first."""
        if e[0] in ("text", "paste"):
            self.search(self.words + e[1].replace("\n", " "))
        elif e == ("key", "backspace") and self.words:
            self.search(self.words[:-1])
        elif e in (("key", "ctrl-u"), ("key", "esc")) and self.words:
            self.search("")
        elif e == ("key", "enter") and self.chosen:
            self.give(list(self.chosen))
        elif e == ("key", "enter") and self.words and self.found:
            self.give([self.found[0][1]])
        else:
            return False
        return True

    def search(self, words):
        self.words, self.top, self.asked = words, 0, self.asked + 1
        self.found, self.looking = [] if not words.strip() else self.found, bool(words.strip())
        if self.looking:
            threading.Thread(target=self.look, args=(words.strip(), self.asked), daemon=True).start()

    def look(self, words, me):
        time.sleep(0.2)                                    # wait for the next letter
        if me != self.asked:
            return
        paths, full = [], os.path.expanduser(words)
        if words[0] in "/~":                               # a place: what is in it, hidden files too
            folder, start = os.path.split(full)
            try:
                paths = [os.path.join(folder, n) for n in os.listdir(folder or "/") if n.lower().startswith(start.lower())]
            except OSError:
                pass
        elif sys.platform == "darwin":                     # Spotlight: every disk it knows, names first, then words inside files
            each = [w.replace("\\", "").replace('"', "").replace("*", "") for w in words.split()]
            by_name = " && ".join(f'kMDItemFSName == "*{w}*"cd' for w in each if w)
            inside = " && ".join(f'kMDItemTextContent == "{w}*"cd' for w in each if w)
            for query in (by_name, inside):
                if query and me == self.asked and len(paths) < 60:
                    ok, s = out("/usr/bin/mdfind", query, wait=8)
                    paths += s.split("\n")[:4000] if ok else []
        else:
            tests = [t for w in words.split() for t in ("-iname", f"*{w}*")]
            ok, s = out("find", HOME, "-not", "-path", "*/.*", "-not", "-path", "*/node_modules/*", *tests, wait=15)
            paths = s.split("\n") if ok else []
        first, rows = words.lower().split()[0], []
        for p in dict.fromkeys(paths):
            try:
                t = os.stat(p).st_mtime
            except OSError:
                continue
            name = os.path.basename(p).lower()
            dull = "/Library/" in p or p.startswith(("/Applications/", "/usr/", "/System/")) or "/node_modules/" in p or "/." in p and words[0] not in "/~"
            rows.append(((dull, first not in name, not name.startswith(first), -t), t, p))
        if me == self.asked:
            rows.sort()
            self.found, self.looking = [(t, p, os.path.dirname(p).replace(HOME, "~", 1)) for _, t, p in rows[:200]], False

    def load(self):
        self.target = sys.argv[2] if len(sys.argv) > 2 else ""
        if sys.platform == "darwin":
            places = ["~/Downloads", "~/Desktop", "~/Pictures"]
        elif WSL:
            import glob as g
            places = [p for u in g.glob("/mnt/c/Users/*/Downloads") for b in [os.path.dirname(u)] for p in (u, b + "/Desktop", b + "/OneDrive/Desktop", b + "/OneDrive/Pictures", b + "/OneDrive/Pictures/Screenshots", b + "/Pictures/Screenshots")]
        else:
            places = ["~/downloads", "~/Downloads", "/sdcard/Download", "/sdcard/DCIM/Camera", "/sdcard/DCIM/Screenshots", "/sdcard/Pictures/Screenshots", "/sdcard/Pictures"]
        found = {}
        for p in [os.path.expanduser(p) for p in places] + [KEPT]:
            try:
                for e in os.scandir(p):
                    if e.name[0] != "." and e.name.lower() != "desktop.ini" and not e.name.endswith((".crdownload", ".part", ".lnk")):
                        found[os.path.realpath(e.path)] = (e.stat().st_mtime, e.path, os.path.basename(p.rstrip("/")))
            except OSError:
                pass
        self.recent = sorted(found.values(), reverse=True)[:40]

    def buttons(self):
        if PHONE:
            return [("Clipboard text", "paste"), ("A note", "note")] + [("Allow photos", "storage")] * (not os.access("/sdcard/Download", os.R_OK))
        native = sys.platform == "darwin" or WSL
        return [(f"Attach {len(self.chosen)} chosen", "chosen", BOLD)] * bool(self.chosen) + [("Files…", "files"), ("Folder…", "folder"), ("Screenshot", "shot"), ("Clipboard", "clip")] * native + [("A note", "note"), ("Another block", "block")]

    def lines(self, w):
        rows = [([("Search  ", "1;" + GREEN), ((self.words or "just type: a name, words inside a file, or a folder like ~/") + ("▏" if self.words else ""), "1;" + TEXT if self.words else DIM)], None), ([], None)]
        if not self.words.strip():
            rows.append(([("Recent files. Click one to attach it, or + to choose several.", DIM)], None))
        elif not self.found:
            rows.append(([("Looking…" if self.looking else "Nothing found. Files… opens the normal Mac window." if sys.platform == "darwin" else "Nothing found.", DIM)], None))
        for t, p, place in self.found if self.words.strip() else self.recent:
            tail = f"{place}  {ago(t)}"
            folder, on = os.path.isdir(p), p in self.chosen
            tail = cut(tail, max(12, w // 2))
            name = cut(os.path.basename(p) + ("/" if folder else ""), max(10, w - width(tail) - 7 - 9 * folder))
            if self.ui.touch:
                rows += [([(cut(name, w), "1;" + TEXT)], ("give", p)), ([(tail, DIM)], ("give", p)), ([], None)]
            else:
                rows.append(([("✓" if on else "+", GREEN if on else DIM, ("tick", p)), (name + " ", "1;" + GREEN if on else TEXT)] + [("look in", DIM, ("into", p))] * folder
                             + [(" " * max(1, w - width(name) - width(tail) - 6 - 10 * folder), TEXT), (tail, DIM)], ("give", p)))
        return rows

    def give(self, paths, text=""):
        """Put the paths where the user was typing, then close."""
        from wrap import written
        text = text or written(paths)
        if os.environ.get("LEET_OUT"):                     # typed at a prompt: the shell puts it there
            with open(os.environ["LEET_OUT"], "w") as f:
                f.write(text)
        elif self.target and sys.platform == "darwin":
            out("/usr/bin/osascript", "-e", """on run argv
                tell application id "com.mitchellh.ghostty"
                  repeat with x in terminals
                    if (id of x) is (item 1 of argv) then
                      input text (item 2 of argv) to x
                      focus x
                      return
                    end if
                  end repeat
                end tell
              end run""", self.target, text)
        elif self.target or os.environ.get("TMUX"):
            pane = self.target or os.environ["TMUX_PANE"]
            subprocess.run(TMUX + ["set-buffer", "-b", "attach", "--", text])
            # A moment later, so that a program started from this very prompt has ended.
            subprocess.Popen(["sh", "-c", f"sleep 0.3; tmux -L leet paste-buffer -p -d -b attach -t '{pane}'; tmux -L leet select-pane -t '{pane}'"], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            self.ui.copy(text)
            self.ui.choose("Copied. Paste it where you need it.", [("OK", 1)])
        self.after = ()

    def do(self, a):
        mac = sys.platform == "darwin"
        if a[0] == "give":
            return self.give(list(self.chosen) + [a[1]] * (a[1] not in self.chosen))
        if a[0] == "tick":
            self.chosen = tuple(p for p in self.chosen if p != a[1]) if a[1] in self.chosen else self.chosen + (a[1],)
            return
        if a[0] == "into":
            return self.search(a[1].replace(HOME, "~", 1) + "/")
        if a == "chosen":
            return self.give(list(self.chosen))
        self.busy({"files": "Choose in the window that opened.", "folder": "Choose in the window that opened.", "shot": "Drag over what you want. Esc cancels."}.get(a, ""))
        paths = []
        if a in ("files", "folder") and mac:
            what = "choose file with prompt \"Attach\" with multiple selections allowed" if a == "files" else "choose folder with prompt \"Attach\" with multiple selections allowed"
            ok, s = out("/usr/bin/osascript", "-e", f"tell current application to activate", "-e", f"set o to \"\"\nrepeat with f in ({what})\nset o to o & POSIX path of f & linefeed\nend repeat\nreturn o", wait=900)
            paths = [p for p in s.split("\n") if p] if ok else []
        elif a in ("files", "folder"):
            s = powershell("Add-Type -AssemblyName System.Windows.Forms; $o=New-Object Windows.Forms.Form -Property @{TopMost=$true}; " + (
                "$d=New-Object Windows.Forms.OpenFileDialog; $d.Multiselect=$true; if($d.ShowDialog($o) -eq 'OK'){$d.FileNames}" if a == "files" else
                "$d=New-Object Windows.Forms.FolderBrowserDialog; if($d.ShowDialog($o) -eq 'OK'){$d.SelectedPath}"))
            paths = [linux_path(p) for p in s.split("\n") if p]
        elif a == "shot" and mac:
            f = new_file("png")
            out("/usr/sbin/screencapture", "-i", f, wait=300)
            paths = [f]
        elif a == "shot":
            # what was copied stays until there is a new picture; the number changes with everything that is copied
            got = powershell("Add-Type -AssemblyName System.Windows.Forms; $w=Add-Type -PassThru -Namespace L -Name C -MemberDefinition '[System.Runtime.InteropServices.DllImport(\"user32.dll\")] public static extern uint GetClipboardSequenceNumber();'; "
                             "$was=$w::GetClipboardSequenceNumber(); Start-Process ms-screenclip:; $n=0; while($n -lt 120 -and -not ($w::GetClipboardSequenceNumber() -ne $was -and [Windows.Forms.Clipboard]::ContainsImage())){Start-Sleep -Milliseconds 500; $n++}; if($n -lt 120){'NEW'}")
            paths = self.clipboard() if got == "NEW" else []
        elif a == "clip":
            paths = self.clipboard()
        elif a == "paste":
            s = self.ui.ask("Hold here and choose Paste")
            if s:
                return self.give([], s + " ")
        elif a == "storage":
            subprocess.run(["termux-setup-storage"], stdin=subprocess.DEVNULL)
            return self.say("Allow it in the window that opens, then come back.")
        elif a == "note":
            import notes
            all_ = sorted(notes.paths(), key=str.lower)
            p = self.ui.choose("Which note?", [(p[:-3], p) for p in all_]) if all_ else self.say("You have no notes yet.")
            paths = [os.path.join(notes.ROOT, p)] if p else []
        elif a == "block":
            paths = self.block()
        paths = [p for p in paths if os.path.exists(p)]
        if paths:
            self.give(paths)
        elif not self.said:
            self.say("Nothing was chosen.")

    def clipboard(self):
        """What was copied: files as they are, a picture or words as a new file."""
        if sys.platform == "darwin":
            ok, s = out("/usr/bin/osascript", "-l", "JavaScript", "-e", """ObjC.import('AppKit'); const p=$.NSPasteboard.generalPasteboard;
                const u=p.readObjectsForClassesOptions($([$.NSURL]),$({NSPasteboardURLReadingFileURLsOnlyKey:true})); let o=[];
                if(!u.isNil()) for(let i=0;i<u.count;i++) o.push(ObjC.unwrap(u.objectAtIndex(i).path)); o.join('\\n')""")
            if ok and s:
                return s.split("\n")
            f = new_file("png")
            ok, _ = out("/usr/bin/osascript", "-l", "JavaScript", "-e", """ObjC.import('AppKit'); function run(a){const p=$.NSPasteboard.generalPasteboard; const i=$.NSImage.alloc.initWithPasteboard(p);
                if(i.isNil()) throw 'none'; const r=$.NSBitmapImageRep.imageRepWithData(i.TIFFRepresentation); r.representationUsingTypeProperties(4,$({})).writeToFileAtomically(a[0],true)}""", f)
            if ok and os.path.exists(f):
                return [f]
            text = subprocess.run(["/usr/bin/pbpaste"], stdout=subprocess.PIPE, env={**os.environ, "LC_ALL": "en_US.UTF-8"}).stdout.decode("utf-8", "replace")
        else:
            f = new_file("png")
            win = out("wslpath", "-w", os.path.dirname(f))[1].replace("'", "''") + "\\" + os.path.basename(f)
            s = powershell("Add-Type -AssemblyName System.Windows.Forms,System.Drawing; $c=[Windows.Forms.Clipboard]; if($c::ContainsFileDropList()){$c::GetFileDropList()} elseif($c::ContainsImage()){$c::GetImage().Save('" + win + "'); 'IMAGE'} elseif($c::ContainsText()){'TEXT'; $c::GetText()}", 30)
            if s == "IMAGE":
                return [f]
            if not s.startswith("TEXT\n"):
                return [linux_path(p) for p in s.split("\n") if p]
            text = s[5:]
        if not text.strip():
            self.say("The clipboard is empty.")
            return []
        f = new_file("txt")
        with open(f, "w") as o:
            o.write(text)
        return [f]

    def block(self):
        """The words on another block, saved as a file."""
        f = new_file("txt")
        if sys.platform == "darwin":
            ok, s = out("/usr/bin/osascript", "-e", """on run argv
                tell application id "com.mitchellh.ghostty"
                  set o to ""
                  repeat with t in terminals of selected tab of front window
                    set o to o & (id of t) & character id 9 & (name of t) & linefeed
                  end repeat
                  return o
                end tell
              end run""")
            panes = [l.split("\t", 1) for l in s.split("\n") if "\t" in l] if ok else []
        else:
            s = out(*TMUX, "list-panes", "-t", self.target or os.environ.get("TMUX_PANE", ""), "-F", "#{pane_id}\t#{pane_title}")[1]
            panes = [l.split("\t", 1) for l in s.split("\n") if "\t" in l]
        panes = [p for p in panes if p[1] not in ("widgets", "attach")]
        pick = self.ui.choose("Which block's words?", [(name or "terminal", i) for i, name in panes]) if panes else self.say("There is no other block.")
        if not pick:
            return []
        if sys.platform == "darwin":
            old = subprocess.run(["/usr/bin/pbpaste"], stdout=subprocess.PIPE).stdout
            out("/usr/bin/osascript", "-e", """on run argv
                tell application id "com.mitchellh.ghostty"
                  repeat with x in terminals
                    if (id of x) is (item 1 of argv) then perform action "write_screen_file:copy" on x
                  end repeat
                end tell
              end run""", pick)
            time.sleep(0.3)
            path = subprocess.run(["/usr/bin/pbpaste"], stdout=subprocess.PIPE).stdout.decode().strip()
            subprocess.run(["/usr/bin/pbcopy"], input=old)
            if not path.startswith("/") or not os.path.isfile(path):
                return []
            shutil.copyfile(path, f)
        else:
            with open(f, "w") as o:
                o.write(out(*TMUX, "capture-pane", "-p", "-J", "-S", "-2000", "-t", pick)[1].rstrip() + "\n")
        return [f]

# -------------------------------------------------------------- settings

class Settings(Page):
    title, all_, effects_ = "Settings", False, False
    MAIN = ("Text box theme", "Theme", "The bar's buttons", "Light or dark", "Fast mode", "Tell me when", "A new wallpaper", "Colour scheme", "What moves", "Kinds of wallpaper", "Wallpaper strength", "Wallpaper", "How many chats", "Menus", "Helper AI", "Web browser")

    def load(self):
        import importlib.machinery, importlib.util
        l = importlib.machinery.SourceFileLoader("wave_settings", BIN + "leet")
        m = importlib.util.module_from_spec(importlib.util.spec_from_loader("wave_settings", l))
        sys.dont_write_bytecode = True
        l.exec_module(m)
        self.leet = m

    def lines(self, w):
        import notes
        W, s, rows = self.leet, self.leet.settings(), []
        full = s.get("menu", "simple") == "full" or self.all_
        drawn = getattr(W.themes(), "shown", lambda: True)()     # does this terminal draw wallpapers and effects?
        pictures = drawn or WSL and os.path.exists(os.path.dirname(os.path.abspath(__file__)) + "/windows.py")
        unseen = (() if drawn else ("The text box's shape", "What moves")) + (() if pictures else ("A new wallpaper", "Kinds of wallpaper", "Wallpaper"))
        if unseen:
            import textwrap
            rows += [([(l, AMBER)], None) for l in textwrap.wrap("This terminal can't draw " + ("text box effects" if pictures else "wallpapers or text box effects") + ", so those choices are left out. Ghostty can.", w)] + [([], None)]
        def group(name, about, choices):
            from ui import local
            if name.startswith(unseen):
                return
            name, about = local(name), local(about)
            if not full and not name.startswith(self.MAIN):    # simple mode: the rest is one click away
                return
            rows.append(([(name, "1;" + BOLD)], None))
            rows.append(([(cut(about, w), DIM)], None))
            line, used = [], 0
            for label, action, on in choices:
                if used and used + width(label) + 5 > w:
                    rows.append((line, None))
                    line, used = [], 0
                line.append((("● " if on else "") + label, GREEN if on else TEXT, action))
                used += width(label) + 3 + 2 * on
            rows.extend([(line, None), ([], None)])
        group("Menus", "Simple: the main tools and settings, the rest one click away. Full: everything at once.", [(n.capitalize(), ("menu", n), n == s.get("menu", "simple")) for n in ("simple", "full")])
        have, now = [b for b in W.IN_BLOCK + W.OWN_WINDOW if os.path.isdir(f"/Applications/{b}.app")], s.get("browser", "Google Chrome")
        have and group("Web browser", "Shows pages inside a block." if now in W.IN_BLOCK else "Opens its own window. Chrome, Brave, Edge and Chromium can show pages in a block.", [(b, ("browser", b), b == now) for b in have])
        on = s.get("start", "on")
        group("Widget bar in every new window", "Takes effect in the next window or tab.", [("On", ("start", "on"), on == "on"), ("Off", ("start", "off"), on != "on")])
        if sys.platform == "darwin":
            t, b = s.get("tabs", "on"), s.get("tab-buttons", "on")
            group("Tabs: right-click a tab for a menu", "Turns the widget bar on or off, opens or renames a tab. Option with the click: Ghostty's own menu.", [("On", ("tabs", "on"), t == "on"), ("Off", ("tabs", "off"), t != "on")])
            group("Buttons on the title bar", "+ opens a tab, the other one shows or hides the widget bar.", [("On", ("tab-buttons", "on"), b == "on" and t == "on"), ("Off", ("tab-buttons", "off"), b != "on" or t != "on")])
        th, tm = s.get("theme", "steel"), s.get("theme-mode", "dark")
        group("Theme", "Pixel: pixel art. Clean: calm. Leet: falling code. Steel: minimal, steel gray, quiet.", [(n.capitalize(), ("theme", n), n == th) for n in ("pixel", "clean", "leet", "steel")])
        folder = W.themes().active()
        if folder:
            rows.insert(-1, ([(f"You are in {os.path.basename(folder)}, which has its own look: changes here count only for it.", AMBER)], None))
        s = {**s, **{k: v for k, v in W.themes().effective(s).items() if k in W.themes().KEPT}}
        group("Light or dark", "Auto follows the Mac. Leet is always dark.", [(n.capitalize(), ("theme", n), n == tm) for n in ("dark", "light", "auto")])
        mine = sorted(k[6:] for k, v in s.items() if k.startswith("saved-") and v != "-")
        group("Your saved looks", "Keeps the theme, light or dark, and the wallpaper you see now.", [("+ Save what I have now", ("theme", "save"), False)] + [(n, ("theme", n), False) for n in mine] + [(f"× {n}", ("theme", "forget", n), False) for n in mine])
        group("Try a look for a minute", "It goes back by itself, unless you choose it in that time.", [(n, ("theme", "try", n), False) for n in mine + ["steel", "clean", "leet", "pixel"]])
        fm, parts = s.get("fast", "off"), W.fast_parts(s)
        group("Fast mode (Cmd Option S)", "Quicker, and easier on the battery. It turns on by itself under 20% battery, or whenever you unplug, or never.", [(n, ("fast", v), v == fm) for n, v in (("On", "on"), ("When battery is low", "off"), ("When unplugged", "battery"), ("Never", "never"))])
        group("How much it saves", "Most: a plain look, and everything rests until you use it.", [("Normal", ("fast", "normal"), "saver" not in parts), ("Most", ("fast", "saver") if "saver" not in parts else ("fast", "again"), "saver" in parts)])
        ask = s.get("fast-ask", "on")
        group("Ask when I unplug", "A small window that offers fast mode.", [(n, ("fast", "ask", v), v == ask) for n, v in (("On", "on"), ("Off", "off"))])
        group("What fast mode turns down", "Click to choose. ● is turned down while fast mode is on, and comes back afterwards.", [(x[0], ("fast", p), p in parts) for p, x in W.FAST.items()])
        for p, x in W.FAST.items():
            full and rows.insert(-1, ([(cut(f"  {x[0]}: {x[1]}", w), DIM)], None))
        group("Reading mode (Cmd Option R)", "Hides the wallpaper, the borders and the bar.", [("On", ("toggle", "reading", "on"), s.get("reading") == "on"), ("Off", ("toggle", "reading", "off"), s.get("reading") != "on")])
        for key, name, about in (("alerts", "Tell me when an AI needs me", "A Mac notification; click it to go to that chat. Also a number on the agents button. Cmd Shift I goes there."),
                                 ("last-first", "Your last session is always top left", "In the list of a new terminal, before the ones you keep with a star."),
                                 ("tab-names", "Names on tabs", "The project, with a dot: blue is working, orange needs you, green has finished."),
                                 ("snapshots", "Remember files before each prompt", "So you can look at what an AI changed, and undo it. Kept 14 days on this computer only."),
                                 ("review-auto", "Open the review when an AI has changed files", "Otherwise Cmd Shift R opens it."),
                                 ("errors", "Marks on failed and slow commands", "Type why after a failed one and an AI explains it."),
                                 ("simple", "Simple mode: nothing between you and an AI", "For AIs you start from now on. No paperclip, select all, snapshots for undo, alerts or unsent words back."),
                                 ("ticker", "The running line of keys", "Under the usage meter in Claude, and in the usage block.")):
            v = s.get(key, W.SWITCHES[key][1])
            group(name, about, [("On", (key, "on"), v == "on"), ("Off", (key, "off"), v != "on")])
        import ask
        group("A new wallpaper every…", "In random order; none comes back before you have seen them all. Cmd Option ] shows the next one now, Cmd Option Q keeps the one you see.", [(n, ("wallpaper-every", m), s.get("wallpaper-every", "120") == m) for m, n in W.CHANGES.items()])
        sch = s.get("scheme", "auto")
        group("Colour scheme", "Wallpaper: the cursor, buttons, frames and lines take the colours of each new wallpaper. Theme: always the theme's own.", [("Wallpaper", ("scheme", "auto"), sch == "auto"), ("Theme", ("scheme", "theme"), sch != "auto")])
        fx = s.get("textbox-effect", "auto")
        T = W.themes()
        if T.choose(s).startswith("steel"):
            b, (name_, shape_, _, tone_) = s.get("box-theme", "auto"), T.box(s)
            group("Text box theme (Cmd Option E: the next)", f"Now: {name_}, {T.BOXES[name_][3]}. Auto: what suits the wallpaper.", [(n.capitalize(), ("box-theme", n), n == b) for n in ("auto", *T.BOXES)])
            group("The text box's shape", f"Auto: the theme's own. Now: {shape_}, {T.SHAPES[shape_]}.", [(n.capitalize(), ("box-shape", n), n == s.get("box-shape", "auto")) for n in ("auto", *T.SHAPES)])
        nice, shown = lambda n: n.replace("-", " ").capitalize(), ", ".join(W.themes().chosen(s)).replace("-", " ") or "nothing"
        group("What moves in the text box (Cmd Option E: the next)", f"Auto: what suits the wallpaper, another one in each terminal. Now: {shown}.", [(n, ("textbox-effect", k), k == fx) for n, k in (("Auto", "auto"), ("Surprise me", "surprise"), ("Nothing", "none"))])
        for g, names in W.effects().items():
            if full or fx in names or self.effects_:
                group(f"What moves: {g}", "Choose one for every terminal, or a changing one from this group.", [("Any of these", ("textbox-effect", g.lower().replace(" ", "-")), fx == g.lower().replace(" ", "-"))] + [(nice(n), ("textbox-effect", n), n == fx) for n in names])
        if drawn and not (full or self.effects_):
            rows[-1:] = [([(f"See all {sum(map(len, W.effects().values()))} effects", GREEN, ("effects",))], None), ([], None)]
        box = s.get("textbox", "auto")
        group("The text box's colours", "Auto: the colours of the wallpaper you see.", [(n.capitalize(), ("textbox", n), n == box) for n in W.BOXES[:1] + (W.TONES if T.choose(s).startswith("steel") else ()) + W.BOXES[1:]])
        import widgets
        now_ = widgets.style()
        for what, name, about in (("effect", "The bar's buttons: what moves", "Auto: what suits the wallpaper. Now: " + (", ".join(now_["fills"]) or "nothing") + "."),
                                  ("border", "The bar's buttons: borders", f"Auto: what suits the wallpaper. Now: {now_['border']}."),
                                  ("colour", "The bar's buttons: colours", "Auto: the wallpaper's own colours."),
                                  ("letters", "The bar's buttons: letters", f"Now: {now_['letters']}.")):
            key, every = widgets.WHAT[what]
            v = s.get(key, "auto")
            v = "auto" if v == "-" else v
            few_ = [("Auto", (key, "auto"), v == "auto"), ("Surprise me", (key, "surprise"), v == "surprise")] + ([("Plain", (key, "none"), v == "none")] if what == "effect" else [])
            names_ = list(widgets.FILLS) + (sorted(every) if full or self.effects_ else []) if what == "effect" else sorted(every)
            if what in ("effect", "border", "colour") or full:
                group(name, about, few_ + [(n[0].upper() + n[1:], (key, n), n == v) for n in names_])
        if ask.have():
            who = ask.helper()
            group("Helper AI", "Answers the short questions: why, and Summary. Auto: the AI you are working with.", [("Auto", ("helper", "auto"), s.get("helper", "auto") == "auto")] + [(h[1], ("helper", h[0]), s.get("helper") == h[0]) for h in ask.have()])
        c, ai = s.get("context", "on"), s.get("context-ai", "on")
        group("Explaining cards in Claude", "Point at a prompt, a file or a highlighted word to see what it is. Click it for more.", [("On", ("context", "on"), c == "on"), ("Off", ("context", "off"), c != "on")])
        group("Let a small Claude model write the explanations", "One short question after each answer; it uses a little of your Claude limit. Off: only what your computer can tell.", [("On", ("context-ai", "on"), ai == "on" and c == "on"), ("Off", ("context-ai", "off"), ai != "on" or c != "on")])
        pb = s.get("prompt-buttons", "on")
        group("Buttons under your last prompt in Claude", "Stop, steer, go on, edit or delete it.", [("On", ("prompt-buttons", "on"), pb == "on"), ("Off", ("prompt-buttons", "off"), pb != "on")])
        rec, many = s.get("recent", "on"), s.get("recent-count", "9")
        group("Your last chats in every new terminal", "With any AI, and what each was for. Click one to go back into it; × takes it off the list.", [("On", ("recent", "on"), rec == "on"), ("Off", ("recent", "off"), rec != "on"), ("Bring back the ones I took off", ("unhide",), False)])
        group("How many chats", "Fewer are shown when the window is small.", [(str(n), ("recent-count", str(n)), str(n) == many) for n in range(5, 11)])
        group("Blocks: where they open, how big, and locks", "For example the browser always on the right half, or processes always bottom left.", [("Choose the shape", ("layout",), False)])
        off, all_ = W.hidden(), [n for n, _ in W.WIDGETS + W.MORE if n not in ("more", "back")]
        group("Buttons on the widget bar", "Click to add or remove one. On the bar, drag them to move them; hold one over the terminal to go back a page. (picture shows the next wallpaper.)",
              [(n, ("button", n), n not in off) for n in all_] + [("↺ First order", ("bar", ""), False)])
        there, some = W.kinds(l.split()[0] for l in open(W.BG_DIR + W.themed()["pictures"]) if l.strip() and l[0] != "#"), W.chosen_kinds(s)
        if there:
            group("Kinds of wallpaper in this theme", "Choose one or more. Cmd Option K goes through them.", [("All", ("kind", ""), not some)] + [(k.capitalize(), ("kind", k), k in some) for k in there])
        k = s.get("wallpaper", "normal")
        group("Wallpaper", W.background()[:-4].replace("-", " "), [("‹ Previous", ("skip", -1), False), ("Next ›", ("skip", 1), False)])
        group("Wallpaper strength", "How clearly it shows behind the words.", [(n.capitalize(), ("wallpaper", n), n == k) for n in W.STRENGTH])
        d = notes.default()
        group("Delete new notes by themselves", "Each note's ◷ button changes that one note.", [(("Never" if t == "never" else "After " + t), ("notes", t), t == d) for t in notes.TIMES + ([] if d in notes.TIMES else [d])])
        if not full:
            rows.append(([("Show all settings", GREEN, ("all",))], None))
        return rows

    def do(self, a):
        if a[0] == "all":
            self.all_ = True
        elif a[0] == "effects":
            self.effects_ = True
        elif a[0] == "layout":
            Layout(self.ui).run()
        elif a[0] == "button":
            off = set(self.leet.hidden()) ^ {a[1]}
            self.leet.save_setting("bar-hidden", " ".join(sorted(off)) or "none")
        elif a[0] == "theme":
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()):
                self.leet.theme(list(a[1:]))
        elif a[0] == "toggle":
            if self.leet.settings().get(a[1], "off") != a[2]:
                self.leet.toggle(a[1])
        elif a[0] == "kind":
            on = set(self.leet.chosen_kinds(self.leet.themes().effective(self.leet.settings()))) ^ {a[1]} if a[1] else set()
            self.leet.save_look("pictures", ",".join(k for k in self.leet.KINDS if k in on) or "-")
            self.leet.save_look("pin", "-")
            self.leet.background()
        elif a[0] == "fast":
            self.say(self.leet.fast(*a[1:]))
        elif a[0].startswith("widget-"):
            self.leet.save_look(*a)
        elif a[0] == "box-theme":
            self.leet.set_box(a[1])
        elif a[0] in ("textbox", "textbox-effect", "scheme", "box-shape"):
            self.leet.save_look(*a)
            self.leet.themes().apply(self.leet.save_setting)
        elif a[0] == "wallpaper":
            self.leet.save_look(*a)
            self.leet.background()
        elif a[0] == "unhide":
            import recent
            recent.hide("")
            self.say("They are back in the next new terminal.")
        elif a[0] == "skip":
            self.leet.background(a[1])
        elif a[0] == "notes":
            import notes
            notes.set_default(a[1])
            notes.sync_soon()
        else:
            self.leet.save_setting(*a)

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

class Agents(Page):
    """Every AI at work here: what it does, whether it needs you, and ways to direct it."""
    title, every, only = "Agents", 3, None

    def load(self):
        import agents
        self.a, self.rows = agents, agents.agents()

    def buttons(self):
        need = sum(r["state"] == "needs you" or bool(r["review"]) for r in self.rows)
        return [("All" if self.only else "● All", "all"), (("● " if self.only == "now" else "") + "At work", "now"), (("● " if self.only == "need" else "") + f"Need you ({need})", "need")] + [("Float over other windows", "float")] * (sys.platform == "darwin")

    def lines(self, w):
        out_ = []
        for r in self.rows:
            if self.only == "now" and r["state"] != "working" or self.only == "need" and not (r["review"] or r["state"] == "needs you"):
                continue
            pad = "    " if r["parent"] else ""
            colour = {"working": GREEN, "needs you": AMBER, "finished": BLUE}.get(r["state"], DIM)
            out_.append(([(pad + "● ", colour), (cut(r["name"], w - len(pad) - 16), "1;" + TEXT, ("open", r)), ("  " + r["state"], colour)], None))
            what = " · ".join(x for x in ("helper of the chat above" if r["parent"] else r["ai"], r["model"], os.path.basename(r["folder"]) if not r["parent"] else "", ago(r["time"])) if x)
            out_.append(([(pad + "  " + cut(what, w - len(pad) - 2), DIM)], None))
            for name, text, style in (("Now: ", r["doing"], TEXT), ("For you: ", r["review"], AMBER), ("Said: ", r["said"], TEXT)):
                if text:
                    out_.append(([(pad + "  " + name, colour), (cut(text, w - len(pad) - len(name) - 2), style)], None))
            if r["files"]:
                out_.append(([(pad + "  Changed: ", DIM), (cut(", ".join(map(os.path.basename, r["files"][-6:])), w - len(pad) - 12), BLUE, ("files", r))], None))
            out_.append(([(pad + "  ", ""), ("Go to it", GREEN, ("open", r)), ("Tell it…", GREEN, ("tell", r)), ("Read", GREEN, ("read", r))] + [("Stop", RED, ("stop", r))] * (r["state"] == "working") + [("Model…", GREEN, ("model", r))] * (r["ai"] == "Claude Code" and not r["parent"]), None))
            out_.append(([], None))
        return out_ or [([("No AI is running here now." if not self.rows else "None like that now.", DIM)], None)]

    def do(self, a):
        if a in ("all", "now", "need"):
            self.only = None if a == "all" else a
        elif a == "float":
            out(BIN + "leet", "agents-panel")
        elif a[0] == "tell":
            words = self.ui.ask(f"Tell {a[1]['name']}", hint="Return sends it")
            words and self.say(self.a.tell(a[1], words))
        elif a[0] == "model":
            m = self.ui.choose("Which model should it use from now on?", [(n, n.lower()) for n in ("Opus", "Sonnet", "Haiku")])
            m and self.say(self.a.tell(a[1], "/model " + m))
        elif a[0] == "stop":
            if self.ui.choose(f"Stop {a[1]['name']}? The chat stays.", [("Stop it", 1), ("Let it work", 0)]):
                self.say(self.a.stop(a[1]))
        elif a[0] == "read":
            self.ui.choose(a[1]["said"] or "It has said nothing yet.", [("Close", 0)])
        elif a[0] == "files":
            self.ui.choose("\n".join(f.replace(HOME, "~") for f in a[1]["files"][-20:]), [("Close", 0)])
        else:
            self.say(self.a.show(a[1]))

def main():
    name = os.path.basename(sys.argv[0])                   # also installed as resume, computers and changes
    name = sys.argv[1] if name == "blocks.py" else name
    if name == "chat":
        return this_chat("".join(sys.argv[2:3]))
    import more
    import agents, check, jobs, today, wishes
    kind = {**more.PAGES, "today": today.Today, "requests": wishes.page(), "queue": jobs.page(), "check": check.Check, "resume": Resume, "computers": Computers, "git": Git, "changes": Git, "attach": Attach, "settings": Settings, "layout": Layout, "agents": agents.page()}[name]
    me, again = os.path.abspath(sys.argv[0]), False
    with UI(name) as ui:
        try:
            after = kind(ui).run()
        except Exception as e:
            if type(e).__name__ != "Again":                 # its class is there twice when this file is the program itself
                raise
            again = True
    if again:
        os.execv(sys.executable, [sys.executable, me] + sys.argv[1:])
    if after:
        become(*after)

if __name__ == "__main__":
    main()
