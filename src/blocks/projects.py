"""Your projects: which there are, when you last worked on them, and opening one with its layout. The page is project_list.py."""
import glob, hashlib, json, os, re, shlex, shutil, subprocess, time
import snap, themes
from ais import AIS
from base import HOME
from programs import tab
from recent_sessions import sessions, usable

PROJECTS = HOME + "/.cache/leet-blocks/projects.json"      # {folder: when you last opened it here}

ROOTS = ("Projects", "Developer", "Code", "code", "src", "repos", "Documents/GitHub", "Documents/Projects")
def home_of(folder):
    """The project a folder belongs to: the top of its repository, and for a second copy (a worktree) the first one."""
    at = os.path.realpath(folder)
    while at not in ("/", os.path.realpath(HOME)):
        g = os.path.join(at, ".git")
        if os.path.isfile(g):
            try:
                m = re.match(r"gitdir: (.+)/\.git/worktrees/", open(g).read())
            except OSError:
                m = None
            return m[1] if m and os.path.isdir(m[1]) else at
        if os.path.isdir(g) or os.path.basename(os.path.dirname(at)) in ("Projects", "Developer", "Code", "repos"):
            return at
        at = os.path.dirname(at)
    return os.path.realpath(folder)

def scan():
    """Every project on this computer, whether or not an AI has been in it."""
    found, there = {}, os.listdir(HOME)
    for r in ROOTS:
        if r.split("/")[0] not in there:                   # a Mac would also open code as Code
            continue
        try:
            for e in os.scandir(os.path.join(HOME, r)):
                if e.is_dir() and e.name[0] != "." and usable(e.path):
                    found.setdefault(home_of(e.path))
        except OSError:
            pass
    try:
        for e in os.scandir(HOME):                         # repositories kept right in the home folder
            if e.is_dir() and e.name[0] != "." and os.path.isdir(e.path + "/.git"):
                found.setdefault(os.path.realpath(e.path))
    except OSError:
        pass
    return [f for f in found if not f.endswith((".bak", ".old", "-backup"))]

def touched(folder):
    """When something last happened in it."""
    t = 0
    for n in ("", "/.git/HEAD", "/.git/index", "/.git/logs/HEAD"):
        try:
            t = max(t, os.path.getmtime(folder + n))
        except OSError:
            pass
    return t

def pid(folder):
    return "project-" + hashlib.md5(folder.encode()).hexdigest()[:10]

def starter(folder):
    """A project without a chat: a click starts one."""
    ai = next((c for c in ("claude", "kiro-cli", "codex", "gemini") if shutil.which(c)), "")
    return ai or "tools"

CHATS = {}                                                 # {folder: how many chats}, for the foot of a project's card
def by_project(rows):
    """One row for each project: its newest chat, or none yet. Newest first."""
    out = {}
    for r in rows:
        k = home_of(r[3])
        CHATS[k] = CHATS.get(k, 0) + 1
        out.setdefault(k, r)
    for f in scan():
        out.setdefault(f, (touched(f), "", "No AI chat here yet", f, [], starter(f)))
    return sorted(out.items(), key=lambda kv: (kv[1][1] == "", -kv[1][0]))

def here():
    """The project this terminal was opened in; "" for the home folder and for a folder of projects."""
    f = os.path.realpath(os.getcwd())
    if f == os.path.realpath(HOME) or not usable(f) or f in [os.path.realpath(os.path.join(HOME, r)) for r in ROOTS] or not f.startswith(os.path.realpath(HOME) + "/"):
        return ""
    return home_of(f)

def project(folder):
    """The first plain sentence of the project's README or CLAUDE.md, or else what kind of files it holds."""
    if os.path.realpath(folder) == os.path.realpath(HOME):
        return "Your home folder: work on the computer itself, not one project."
    for name in ("README.md", "readme.md", "CLAUDE.md", "AGENTS.md", "README.txt", "README"):
        try:
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
                text = f.read(8000)
        except OSError:
            continue
        text = re.sub(r"\A---\n.*?\n---\n|```.*?```|<!--.*?-->|<[^>]+>", "", text, flags=re.S)
        for part in re.split(r"\n\s*\n", text):
            part = part.strip()
            if not part or re.match(r"[#>|!\[*+-]|\d+\.|={3}", part):
                continue
            part = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", re.sub(r"[*_`]{1,3}", "", part))
            if len(part) > 25:
                return re.sub(r"\s+", " ", part)
    try:
        ends = [os.path.splitext(n)[1][1:].lower() for n in os.listdir(folder) if n[0] != "."]
    except OSError:
        return ""
    kinds = {"py": "Python", "js": "JavaScript", "ts": "TypeScript", "tsx": "TypeScript", "swift": "Swift", "java": "Java", "c": "C", "cpp": "C++", "rs": "Rust", "go": "Go", "html": "web pages", "ipynb": "notebooks", "lean": "Lean proofs", "pdf": "PDFs", "tf": "Terraform", "hs": "Haskell", "scm": "Scheme"}
    have = [kinds[e] for e in sorted(set(ends), key=ends.count, reverse=True) if e in kinds][:2]
    return f"A folder of {' and '.join(have)}." if have else ""

def visited():
    try:
        with open(PROJECTS) as f:
            return {p: t for p, t in json.load(f).items() if usable(p)}      # not one that is gone, or a temporary one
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
    usual = [p for p in glob.glob(HOME + "/[Pp]rojects/*") if os.path.isdir(p)]      # also a link to a folder elsewhere, under the name it has here
    usual += [p for p in (os.path.dirname(g) for g in glob.glob(HOME + "/[Pp]rojects/*/*/.git") + glob.glob(HOME + "/*/.git")) if os.path.realpath(p) not in map(os.path.realpath, usual)]
    real = {os.path.realpath(p) for p in usual}
    for root in usual + [p for p in scan() if os.path.realpath(p) not in real]:
        g = root + "/.git"
        if os.path.isfile(g):                              # a second copy of a project keeps its record elsewhere
            try:
                g = os.path.join(root, open(g).read().split("gitdir:", 1)[1].strip())
            except (OSError, IndexError):
                pass
        saw(root, max((os.path.getmtime(f) for f in (g + "/logs/HEAD", g + "/index", g + "/HEAD") if os.path.exists(f)), default=0) or touched(root))
    names = {re.sub(r"[^A-Za-z0-9]", "-", p): root for root in found for p in (os.path.realpath(root), root)}
    for d in glob.glob(HOME + "/.claude/projects/*"):      # Claude keeps a folder for each project, named after its path
        root = names.get(os.path.basename(d))
        if root:
            saw(root, max((os.path.getmtime(f) for f in glob.glob(d + "/*.jsonl")), default=0))
    return sorted(((t, p) for p, t in found.items() if not git or os.path.exists(p + "/.git")), reverse=True)

def changed_projects(but=""):
    """[(folder, files not committed, when)] of every project where something changed, the newest first."""
    from concurrent.futures import ThreadPoolExecutor
    folders = {os.path.realpath(p) for p in scan()} | {os.path.realpath(r[3]) for r in sessions(60)}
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
    try:
        k = themes.projects().get(p, {})
    except themes.ProjectError:
        return False                                       # open the folder in a shell, without starting an AI
    want, first = list(k.get("blocks", ["ai"])), ":"
    if "ai" in want:
        want.remove("ai")
        import states
        open_now = {d["folder"] for d in states.all_()}
        last = next((r for r in sessions(10) if r[3] == p), None) if p not in open_now else None
        first = last[5] if last else "claude" if shutil.which("claude") else next((c for e, _, _, c in AIS if shutil.which(e)), ":")
    want = [b + (" " + k["web"] if b == "web" and k.get("web") else "") for b in want]
    return tab(first, p, " ".join(shlex.quote(b) for b in want))
