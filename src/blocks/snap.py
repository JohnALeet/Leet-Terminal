#!/usr/bin/env python3
"""Remembers a project as it was before each prompt to an AI, so its changes can be looked at and undone.

  snap.py take FOLDER [WORDS]     remember it now
  snap.py list FOLDER             what is remembered, newest first
  snap.py changed FOLDER [ID]     files changed since then (the newest one without ID)
  snap.py restore FOLDER ID [FILE ...]   put files back as they were; all changed ones without FILE

It lies in a store of its own (~/.local/state/leet-terminal), never in the project's git. What the project's
.gitignore leaves out is not remembered, nor are files over 20 MB. Kept for 14 days, on this computer only."""
import contextlib, fcntl, hashlib, json, os, re, shutil, subprocess, sys, time

HOME = os.path.expanduser("~")
STORE = HOME + "/.local/state/leet-terminal/snaps/"
DAYS, BIG, MANY = 14, 20_000_000, 40_000
REAL = "/Library/Developer/CommandLineTools/usr/bin/git"   # Apple's own /usr/bin/git only looks for this one, which takes as long as its work
GIT = REAL if shutil.which("git") == "/usr/bin/git" and os.path.exists(REAL) else "git"

LATE = "finished late; may include changes from this prompt"

class NoProject(OSError): pass

def root(folder):
    """The project a folder is in, or None where nothing should be remembered, such as your whole home folder."""
    folder = os.path.realpath(folder)
    p = subprocess.run([GIT, "-C", folder, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    top = os.path.realpath(p.stdout.strip()) if p.returncode == 0 and p.stdout.strip() else folder
    home = os.path.realpath(HOME)
    if home == top or home.startswith(top.rstrip("/") + "/") or top == "/":
        return None
    if os.path.dirname(top) == home and not os.path.exists(top + "/.git"):
        return None                                        # Downloads, Documents, Projects: not one project
    if not os.path.exists(top + "/.git") and not top.startswith(home + "/"):
        return None
    return top

class Snap:
    def __init__(self, folder):
        self.top = root(folder)
        if not self.top:
            raise NoProject("This folder is not one project, so nothing is remembered here.")
        self.dir = STORE + os.path.basename(self.top)[:30] + "-" + hashlib.sha1(self.top.encode()).hexdigest()[:10]
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_DIR=self.dir, GIT_WORK_TREE=self.top, GIT_LITERAL_PATHSPECS="1", GIT_TERMINAL_PROMPT="0",
                        GIT_AUTHOR_NAME="snap", GIT_AUTHOR_EMAIL="snap@localhost", GIT_COMMITTER_NAME="snap", GIT_COMMITTER_EMAIL="snap@localhost")

        # To compare with your own commits it may read the project's objects, but never leans on them to remember something.
        p = subprocess.run([GIT, "-C", self.top, "rev-parse", "--git-path", "objects", "--git-path", "info/exclude"], capture_output=True, text=True)
        objects, self.exclude = [os.path.join(self.top, l) for l in p.stdout.splitlines()] if p.returncode == 0 else ("", "")
        self.both = {**self.env, **({"GIT_ALTERNATE_OBJECT_DIRECTORIES": os.path.realpath(objects)} if objects else {})}

    def commit(self):
        """Your last commit in the project itself, as list() gives things, or None."""
        p = subprocess.run([GIT, "-C", self.top, "log", "-1", "--format=%H %ct %s"], capture_output=True, text=True)
        if p.returncode or not p.stdout.strip():
            return None
        id_, t, words = (p.stdout.strip() + " ").split(" ", 2)
        return id_, float(t), words.strip(), "commit", False

    def newest_change(self):
        """The newest prompt since which something is different now, or None."""
        if not os.path.exists(self.dir + "/HEAD"):
            return None
        with self.alone():
            now = self.tree()
        for l in self.git("for-each-ref", "--sort=-refname", "--format=%(objectname) %(tree) %(contents:subject)", "refs/snaps").decode("utf-8", "replace").splitlines():
            id_, tree, note = (l + "  ").split(" ", 2)
            if tree != now and '"kind": "undo"' not in note:
                return id_
        return None

    def git(self, *a, data=None, ok=False, both=False):
        p = subprocess.run([GIT, "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", "-c", "core.fsmonitor=false", "-c", "core.quotepath=false", "-c", "gc.auto=0", *a],
                           cwd=self.top, env=self.both if both else self.env, input=data, capture_output=True)
        if p.returncode and not ok:
            raise OSError(p.stderr.decode("utf-8", "replace").strip()[-300:] or "git failed")
        return p.stdout

    @contextlib.contextmanager
    def alone(self):
        """One at a time: several agents may work in the same project."""
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        with open(self.dir + ".lock", "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            if not os.path.exists(self.dir + "/HEAD"):
                self.git("init", "-q")
                os.makedirs(self.dir + "/info", exist_ok=True)
                with open(self.dir + "/info/attributes", "w") as g:      # every file exactly as it is
                    g.write("* -filter -text -ident -eol -working-tree-encoding\n")
            yield

    def tree(self):
        """Everything as it is now; the name git gives it."""
        rules = ""
        with contextlib.suppress(OSError):
            rules = open(self.exclude).read()
        write = lambda extra=(): open(self.dir + "/info/exclude", "w").write(rules + "\nnode_modules/\n__pycache__/\n.venv/\n.DS_Store\n" + "".join("/" + re.sub(r"([\\*?\[\]!# ])", r"\\\1", p) + "\n" for p in extra))
        write()
        names = [os.fsdecode(n) for n in self.git("ls-files", "-o", "-m", "--exclude-standard", "-z").split(b"\0") if n]
        if len(names) > MANY:
            raise OSError("This project has too many files to remember.")
        now_ignored = [n for n in self.git("ls-files", "-c", "-i", "--exclude-standard", "-z").split(b"\0") if n]
        for i in range(0, len(now_ignored), 500):          # they came into .gitignore later: from then on we don't keep them either
            self.git("rm", "-q", "-f", "--cached", "--ignore-unmatch", "--", *now_ignored[i:i + 500])
        large = []
        for n in names:
            with contextlib.suppress(OSError):
                if os.lstat(os.path.join(self.top, n)).st_size > BIG:
                    large.append(n)
        if large:
            write(large)
            self.git("rm", "-q", "-f", "--cached", "--ignore-unmatch", "--", *large)      # -f: also one that has just grown
        self.git("add", "-A", "--ignore-errors", ".", ok=True)           # a file that cannot be read is left out
        self.read_at = time.clock_gettime(time.CLOCK_MONOTONIC)     # write-tree and commit-tree do not read the files again
        return self.git("write-tree").decode().strip()

    def keep(self, tree, words, kind, late=False):
        note = {"words": words[:400], "kind": kind}
        if late: note["late"] = True
        c = self.git("commit-tree", tree, data=json.dumps(note).encode()).decode().strip()
        self.git("update-ref", f"refs/snaps/{time.time_ns()}", c)
        return c

    def take(self, words="", kind="prompt", deadline=0):
        with self.alone():
            tree = self.tree()
            c = self.keep(tree, words, kind, deadline and self.read_at > deadline)
        if kind == "start":
            self.tidy()
        return c

    def tidy(self):
        mark = self.dir + "/tidied"
        if not os.path.isfile(self.dir + "/HEAD") or os.path.exists(mark) and time.time() - os.path.getmtime(mark) < 86400:
            return
        open(mark, "w").close()
        old = [r for r in self.git("for-each-ref", "--format=%(refname)", "refs/snaps").decode().split() if int(r.rsplit("/", 1)[1]) < time.time_ns() - DAYS * 86400 * 10**9]
        for r in old:
            self.git("update-ref", "-d", r)
        if old:
            self.git("gc", "-q", "--prune=1.day.ago", ok=True)     # a prompt may still be saving new objects

    def list(self):
        """[(id, when, words, kind, late)], newest first."""
        if not os.path.exists(self.dir + "/HEAD"):
            return []
        found = []
        for l in self.git("for-each-ref", "--sort=-refname", "--format=%(refname) %(objectname) %(contents:subject)", "refs/snaps").decode("utf-8", "replace").splitlines():
            ref, id_, note = l.split(" ", 2)
            try:
                note = json.loads(note)
            except ValueError:
                note = {}
            found.append((id_, int(ref.rsplit("/", 1)[1]) / 1e9, note.get("words", ""), note.get("kind", "prompt"), note.get("late", False)))
        return found

    def changed(self, id_, until=None):
        """[(A|M|D, file)] between then and now: added, modified or deleted since."""
        if until is None:
            with self.alone():
                until = self.tree()
        p = self.git("diff-tree", "-r", "-z", "--no-renames", "--name-status", id_, until, both=True).split(b"\0")
        return [(a.decode()[0], os.fsdecode(b)) for a, b in zip(p[::2], p[1::2])]

    def text(self, id_, file):
        """A file as it was then, or None if there was none."""
        p = subprocess.run([GIT, "cat-file", "blob", f"{id_}:{file}"], cwd=self.top, env=self.both, capture_output=True)
        return p.stdout if p.returncode == 0 else None

    def restore(self, id_, files=None):
        """Put files back as they were then. How it is now is remembered first, so this can be undone too."""
        with self.alone():
            now = self.keep(self.tree(), "Before you put files back", "undo")
        did, left = [], []
        for how, file in self.changed(id_, now):
            if files is not None and file not in files:
                continue
            path = os.path.join(self.top, file)
            if os.path.realpath(os.path.dirname(path)) != os.path.normpath(os.path.dirname(path)):
                raise OSError(f"{file} lies behind a link, so it was left alone.")
            if how == "A":
                if self.git("ls-tree", now, "--", file):       # only if there is a copy of it
                    os.unlink(path)
                    up = os.path.dirname(path)
                    with contextlib.suppress(OSError):
                        while up != self.top:                  # folders that are empty now
                            os.rmdir(up)
                            up = os.path.dirname(up)
            elif how == "D" and os.path.lexists(path):     # it is there, but too large to remember or ignored: we have no copy of it
                left.append(file)
                continue
            else:
                self.git("restore", "--source", id_, "--worktree", "--", file, both=True)
            did.append(file)
        if left:
            raise OSError(f"Left alone, because there is no copy of how it is now: {', '.join(left[:3])}. " + (f"Put back: {len(did)} more." if did else "Nothing else was changed."))
        return now, did

def main():
    a = sys.argv[1:]
    if a[:1] in (["_remember"], ["_tidy"]):
        try:
            s = Snap(a[1])
            if a[0] == "_tidy": s.tidy()
            else: s.take(a[2], a[3], float(a[4]))
        except NoProject:                                  # skipping the home folder is not a failed copy
            pass
        except Exception as e:
            from relay import note
            note("undo" if a[0] == "_remember" else "snapshot cleanup", e); sys.exit(1)
        return
    if len(a) < 2 or a[0] not in ("take", "list", "changed", "restore"):
        sys.exit(__doc__)
    try:
        s = Snap(a[1])
        if a[0] == "take":
            s.take(" ".join(a[2:]))
        elif a[0] == "list":
            for id_, t, words, kind, late in s.list():
                print(id_[:10], time.strftime("%a %H:%M", time.localtime(t)), words.replace("\n", " ")[:90] + ("   " + LATE if late else ""))
        elif a[0] == "changed":
            all_ = s.list()
            for how, f in s.changed(a[2] if len(a) > 2 else all_[0][0]) if all_ or len(a) > 2 else []:
                print({"A": "new    ", "M": "changed", "D": "deleted"}.get(how, how), f)
        else:
            print("Put back:", *s.restore(a[2], a[3:] or None)[1], sep="\n  ")
    except OSError as e:
        sys.exit(str(e))

if __name__ == "__main__":
    main()
