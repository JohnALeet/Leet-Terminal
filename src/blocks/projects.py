"""Your projects: which there are, when you last worked on them, and opening one with its layout. The page is project_list.py."""
import glob, json, os, re, shlex, shutil, subprocess, time
import snap, themes
from ais import AIS
from base import HOME
from programs import tab

PROJECTS = HOME + "/.cache/leet-blocks/projects.json"      # {folder: when you last opened it here}

def visited():
    import recent
    try:
        with open(PROJECTS) as f:
            return {p: t for p, t in json.load(f).items() if recent.usable(p)}      # not one that is gone, or a temporary one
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

def projects(git=False):
    """[(when you last worked on it, folder)], newest first: opened here, changed, or talked about with an AI. Every folder in
    ~/Projects is one, from the moment you make it. git: only those with git, for the page that needs it."""
    found = dict(visited())
    def saw(root, t):
        found[root] = max(found.get(root, 0), t)
    import recent
    usual = [p for p in glob.glob(HOME + "/[Pp]rojects/*") if os.path.isdir(p)]      # also a link to a folder elsewhere, under the name it has here
    usual += [p for p in (os.path.dirname(g) for g in glob.glob(HOME + "/[Pp]rojects/*/*/.git") + glob.glob(HOME + "/*/.git")) if os.path.realpath(p) not in map(os.path.realpath, usual)]
    real = {os.path.realpath(p) for p in usual}
    for root in usual + [p for p in recent.scan() if os.path.realpath(p) not in real]:
        g = root + "/.git"
        if os.path.isfile(g):                              # a second copy of a project keeps its record elsewhere
            try:
                g = os.path.join(root, open(g).read().split("gitdir:", 1)[1].strip())
            except (OSError, IndexError):
                pass
        saw(root, max((os.path.getmtime(f) for f in (g + "/logs/HEAD", g + "/index", g + "/HEAD") if os.path.exists(f)), default=0) or recent.touched(root))
    names = {re.sub(r"[^A-Za-z0-9]", "-", p): root for root in found for p in (os.path.realpath(root), root)}
    for d in glob.glob(HOME + "/.claude/projects/*"):      # Claude keeps a folder for each project, named after its path
        root = names.get(os.path.basename(d))
        if root:
            saw(root, max((os.path.getmtime(f) for f in glob.glob(d + "/*.jsonl")), default=0))
    return sorted(((t, p) for p, t in found.items() if not git or os.path.exists(p + "/.git")), reverse=True)

def changed_projects(but=""):
    """[(folder, files not committed, when)] of every project where something changed, the newest first."""
    import recent
    from concurrent.futures import ThreadPoolExecutor
    folders = {os.path.realpath(p) for p in recent.scan()} | {os.path.realpath(r[3]) for r in recent.sessions(60)}
    tops = {t for t in map(snap.root, folders) if t and t != but}
    def look(top):
        p = subprocess.run(["git", "-C", top, "status", "--porcelain", "-z", "--no-renames"], capture_output=True, stdin=subprocess.DEVNULL)
        names = [os.fsdecode(n[3:]) for n in p.stdout.split(b"\0") if len(n) > 3]
        when = 0
        for n in names[:200]:
            try:
                when = max(when, os.lstat(os.path.join(top, n)).st_mtime)
            except OSError:
                pass
        return top, len(names), when
    with ThreadPoolExecutor(8) as pool:
        return sorted((x for x in pool.map(look, tops) if x[1]), key=lambda x: -x[2])

BLOCKS = [("ai", "chat"), ("files", "files"), ("git", "git"), ("review", "review"), ("web", "web page"), ("notes", "notes"), ("terminal", "terminal")]

def open_project(p):
    """A new tab with the project's layout. The chat goes on where it was."""
    k = themes.projects().get(p, {})
    want, first = list(k.get("blocks", ["ai"])), ":"
    if "ai" in want:
        want.remove("ai")
        import recent, states
        open_now = {d["folder"] for d in states.all_()}
        last = next((r for r in recent.sessions(10) if r[3] == p), None) if p not in open_now else None
        first = last[5] if last else "claude" if shutil.which("claude") else next((c for e, _, _, c in AIS if shutil.which(e)), ":")
    want = [b + (" " + k["web"] if b == "web" and k.get("web") else "") for b in want]
    return tab(first, p, " ".join(shlex.quote(b) for b in want))
