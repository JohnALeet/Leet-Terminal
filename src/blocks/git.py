"""leet git: what changed in a project, commits, branches."""
import os, re, subprocess, sys, threading, time
from base import HOME
from page import Page
from programs import out
from projects import projects, visit
from ui import width, cut, ago, GREEN, TEXT, DIM, BOLD, AMBER, RED, BLUE

class Git(Page):
    every, root, view, picked, tab, states, fetched = 5, None, None, None, "changes", {}, 0

    def git(self, *a, wait=20, root=None):
        return out("git", "-c", "color.ui=false", "-c", "core.quotepath=false", *a, cwd=root or self.root, wait=wait)

    def load(self):
        if self.root is None:
            ok, top = out("git", "rev-parse", "--show-toplevel")
            self.root, self.recent = top if ok else "", projects(git=True)
            self.root and visit(self.root)
        if not self.root:
            self.title, self.found = "Your projects, last worked on first", projects(git=True)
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
            self.recent = projects(git=True)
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
