#!/usr/bin/env python3
"""Brings Leet Terminal on your other computers up to date with this one, with a way back.
  leet update --dry [NAME...]    what would change, and nothing more
  leet update [NAME...]          do it: all of them, or only these
  leet update back NAME          put a computer back as it was before its last update
  leet update look [NAME...]     make the others look like this one: theme, wallpapers, text box, tool bar
  leet update look back NAME     give a computer its own look back
Which computers: ~/.config/ghostty/leet-computers. Each one keeps its own settings, notes, paths and keys you changed;
only "look" copies settings, and only those of the look."""
import base64, glob, hashlib, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile, threading, time

HOME = os.path.expanduser("~")
G, B = HOME + "/.config/ghostty/", HOME + "/.local/share/leet-blocks/"
LIST = G + "leet-computers"
NEVER = re.compile(r"(?!)")                                  # names it must never touch, such as r"work|server"
TEST = os.environ.get("LEET_UPDATE_TEST", "")               # tests: a folder with a pretend home for each computer

class Refused(Exception): pass
class Away(Exception): pass

KINDS = ("mac", "linux", "wsl", "windows", "phone")
RC, START = G + "linux/bashrc-add", G + "linux/leet-start.zsh"       # what bash and zsh load over there
OWN = ".config/ghostty/leet.bash", ".config/ghostty/leet-start.zsh", ".config/ghostty/leet-linux.conf"      # where install.sh puts those, and Ghostty's settings

def computers():
    rows = []
    try:
        for l in open(LIST):
            p = [x.strip() for x in l.split("|")]
            if len(p) == 3 and not l.startswith("#"):
                rows.append(tuple(p))
    except OSError:
        pass
    return rows

def ssh_config(host):
    r = subprocess.run(["ssh", "-G", host], capture_output=True, text=True, timeout=10)
    return dict(l.split(" ", 1) for l in r.stdout.splitlines() if " " in l)

def allowed(name, host):
    """Raises Refused for a computer that this command must leave alone."""
    if NEVER.search(name) or NEVER.search(host):
        raise Refused(f"{name}: never touched by this command")
    c = ssh_config(host)
    there = c.get("hostname", "")
    if not there or NEVER.search(there):
        raise Refused(f"{name}: that is a server this command never touches")
    if c.get("proxyjump", "none") != "none" or c.get("proxycommand", "none") != "none" or there in ("localhost", "127.0.0.1", "::1"):
        raise Refused(f"{name}: it is reached through another computer, so this command leaves it alone")

# ---------------------------------------------------------------- what is sent
def text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()

def tree(kind, gone=None):
    """{path under the home folder: (file here, may it run?)}. Backgrounds are apart: they are many.
    gone: a list that gets the files this kind needs and that aren't here."""
    t = {}
    def add(there, here, run=False, must=True):
        if os.path.isfile(here):
            t[there] = (here, run)
        elif must and gone is not None:
            gone.append(here)
    def folder(there, here):
        for d, ds, fs in os.walk(here):
            ds[:] = [x for x in ds if x not in ("__pycache__", "node_modules", "state", "attached") and "before" not in x]
            for f in fs:
                if ".before" not in f and not f.endswith((".pyc", ".log", ".bak")) and f != ".DS_Store":
                    p = os.path.join(d, f)
                    add(there + "/" + os.path.relpath(p, here), p, os.access(p, os.X_OK))
    for p in glob.glob(B + "*.py") + [B + f for f in ("above.applescript", "slash.txt", "slash.zsh", "slash.bash")]:
        add(".local/share/leet-blocks/" + os.path.basename(p), p, os.access(p, os.X_OK))
    if kind == "phone":
        return t
    add(".local/bin/leet", HOME + "/.local/bin/leet", True)
    add(".local/bin/ai-usage", HOME + "/.local/bin/ai-usage", True)
    add(".local/bin/crossover", HOME + "/.local/bin/crossover", True, False)
    for f in ("web.mjs", "halo.glsl", "leet-keys", "SHORTCUTS.md", "themes/Leet Dark"):
        add(".config/ghostty/" + f, G + f, must=f != "SHORTCUTS.md")
    for d in ("btop", "yazi"):
        folder(".config/ghostty/" + d, G + d)
    folder(".claude/skills/hover-explain", HOME + "/.claude/skills/hover-explain")
    if kind == "mac":
        for f in ("attach.zsh", "extras.zsh", "tools.zsh", "leet.zsh", "leet.conf", "quick-conda.zsh"):
            add(".config/ghostty/" + f, G + f, must=f != "quick-conda.zsh")
        for f in ["agents.swift", "drop.swift"] + [f"closer/{os.path.basename(p)}" for p in helper_files() or ["main.swift"]]:
            add(".config/ghostty/closer/" + f, G + "closer/" + f)
        add(".local/bin/leet-picture", HOME + "/.local/bin/leet-picture", True, False)
    else:
        for f in ("config.ghostty", "tmux.conf", "halo-linux.glsl", "shader_now.py"):
            add(".config/ghostty/" + f, G + "linux/" + f)
        add(".config/ghostty/leet-keys-linux", G + "leet-keys-linux")
        for f, n in (("leet-shell", "leet-shell"), ("tools", "tools"), ("ghostty-leet", "ghostty-leet"), ("usage", "usage")):
            add(".local/bin/" + n, G + "linux/" + f, True, n in ("leet-shell", "tools"))
        if gone is not None:
            gone += [f for f in (RC, START) if not os.path.isfile(f)]
    return t

def ready_for(kind):
    """Stops, also in a dry run, when this computer doesn't have what that kind needs."""
    known_kind(kind)
    if kind == "phone" and not os.path.isfile(G + "termux/pack"):
        raise RuntimeError("a phone is updated on the phone itself: in its Leet-Terminal folder, git pull and then ./install.sh. You can take it out of the list")
    if kind == "windows" and not glob.glob(G + "windows/*"):
        raise RuntimeError("Leet Terminal runs in the Ubuntu on that computer: write wsl instead of windows in the list")
    if kind == "mac" and not shutil.which("swiftc"):
        raise RuntimeError("a Mac's helpers can only be built on a Mac with Apple's command line tools (xcode-select --install). Or, on that Mac: git pull and then ./install.sh")
    gone = []
    tree(kind, gone)
    if gone:
        raise RuntimeError("nothing can be sent. Missing on this computer: " + ", ".join(p.replace(HOME, "~") for p in gone[:4]) + (f" and {len(gone) - 4} more" if len(gone) > 4 else "") + ". To get them: git pull in your Leet-Terminal folder, then ./install.sh")

def known_kind(kind):
    if kind not in KINDS:
        raise RuntimeError(f"its kind is “{kind}” in ~/.config/ghostty/leet-computers; it can be " + ", ".join(KINDS))

def body(there, here, facts):
    """The file as that computer needs it: its own home folder and programs."""
    b = open(here, "rb").read()
    try:
        s = b.decode()
    except UnicodeDecodeError:
        return b
    s = s.replace(HOME + "/", facts["home"] + "/")
    return s.encode()

def version():
    """The same letters on two computers mean the same Leet Terminal."""
    h = hashlib.sha256()
    for kind in ("mac", "wsl"):
        for there, (here, _) in sorted(tree(kind).items()):
            h.update(there.encode() + b"\0" + open(here, "rb").read())
    for p in (RC, START):
        h.update(open(p, "rb").read() if os.path.isfile(p) else b"")
    return h.hexdigest()[:12]

def pictures(kind):
    """{path under backgrounds/: file}"""
    P, out = G + "backgrounds/", {}
    if kind == "phone":
        return out
    for pat in ("*.png", "*.jpg", "*.txt", "*.py") + (("moving/*.webp",) if kind == "mac" else ("shader/*.glsl",)):
        for p in glob.glob(P + pat):
            if os.path.basename(p) != "now.txt":
                out[os.path.relpath(p, P)] = p
    return out

# ---------------------------------------------------------------- what runs over there (Python 3.8 or newer)
THERE = r'''
import base64, glob, hashlib, json, os, re, shutil, subprocess, sys, tarfile, time
HOME = os.path.expanduser("~"); os.chdir(HOME)
UNDO, IN = HOME + "/.config/leet-undo/", HOME + "/.cache/leet-update/"
VERSION = ".config/ghostty/leet-version"
RENAMED = [(".local/share/wave-blocks", ".local/share/leet-blocks"), (".cache/wave-blocks", ".cache/leet-blocks")] \
    + [(".local/bin/wave" + x, ".local/bin/leet" + x) for x in ("", "-closer", "-agents", "-drop", "-picture", "-shell")] + [(".local/bin/ghostty-wave", ".local/bin/ghostty-leet")] \
    + [(".config/ghostty/" + a, ".config/ghostty/" + b) for a, b in (("wave.conf", "leet.conf"), ("wave.zsh", "leet.zsh"), ("wave-settings", "leet-settings"), ("wave-keys", "leet-keys"), ("themes/Wave Dark", "themes/Leet Dark"))]
APP = "Library/Application Support/com.mitchellh.ghostty/config.ghostty"
AGENTS = "Library/LaunchAgents/local.%s-picture.plist"
ONE = ".config/ghostty/closer/closer.swift"               # the Mac helper when it was one file; now it is a folder
def sha(p):
    try: return hashlib.sha256(open(p, "rb").read()).hexdigest()
    except OSError: return ""
def read(p):
    try: return open(p, encoding="utf-8").read()
    except OSError: return ""
def write(p, s):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True); mode = os.stat(p).st_mode if os.path.exists(p) else None
    with open(p + ".new", "w", encoding="utf-8") as f: f.write(s)
    if mode: os.chmod(p + ".new", mode)
    os.replace(p + ".new", os.path.realpath(p))
def known():
    try: return json.loads(read(VERSION))
    except ValueError: return {}
def facts(a):
    out = dict(home=HOME, python=list(sys.version_info[:3]), arch=os.uname().machine, system=os.uname().sysname, version=known().get("version", ""), brew=not A.get("test") and os.path.exists("/opt/homebrew/bin/btop"),
               undo=sorted(os.path.basename(p) for p in glob.glob(UNDO + "*.json")), old=[o for o, _ in RENAMED if os.path.exists(o) and not os.path.islink(o)], files={}, pictures={})
    old = {n: o for o, n in RENAMED}
    for p in a["files"]:
        q = p if os.path.exists(p) else p.replace("leet-blocks", "wave-blocks", 1) if "leet-blocks/" in p else old.get(p, p)
        out["files"][p] = sha(q)
    for p in a["pictures"]:
        try: out["pictures"][p] = os.path.getsize(".config/ghostty/backgrounds/" + p)
        except OSError: pass
    out["keys"] = known().get("keys", ""); out["here"] = read(".config/ghostty/here").strip()
    out["own"] = [p for p, f in ((".config/ghostty/leet.bash", ".bashrc"), (".config/ghostty/leet-start.zsh", ".zshrc")) if re.search(r"(?m)^[^#\n]*" + re.escape(p[8:]), read(f))]
    if a["kind"] == "mac":
        out["app"] = os.path.isdir("/Applications/Ghostty.app")
    return out
def part(a):
    os.makedirs(IN, mode=0o700, exist_ok=True); p = IN + a["name"]
    with open(p, "wb" if a["first"] else "ab") as f: f.write(base64.b64decode(a["data"]))
    return dict(sha=sha(p) if a["last"] else "")
def keep(paths, stamp):
    """The undo archive: everything that is about to change, and a list of what was not there before."""
    os.makedirs(UNDO, mode=0o700, exist_ok=True)
    there = [p for p in paths if os.path.lexists(p)]
    def skip(t): return None if re.search(r"(^|/)(state|attached|__pycache__)(/|$)", t.name) else t
    with tarfile.open(UNDO + stamp + ".tgz", "w:gz") as z:
        for p in there: z.add(p, filter=skip)
    with tarfile.open(UNDO + stamp + ".tgz") as z: n = len(z.getnames())
    with open(UNDO + stamp + ".json", "w") as f: json.dump(dict(paths=paths, there=there, kind=KIND), f)
    return n
def shell_file(p, new):
    """Our lines in .zshrc or .bashrc, under the new name. Everything else in it stays."""
    s = read(p)
    if not s: return
    t = s.replace("ghostty/wave.zsh", "ghostty/leet.zsh").replace("# Wave-style widget keys", "# Leet Terminal's keys").replace("local/share/wave-blocks", "local/share/leet-blocks")
    m = re.search(r"(?m)^# (?:Wave|Leet Terminal)-style blocks", t)
    end = m and re.search(r"(?m)^# End of Leet Terminal-style blocks\n?", t[m.start():])
    if new and m: t = t[:m.start()] + new.lstrip("\n") + (t[m.start() + end.end():] if end else "")      # what you wrote below ours stays
    if t != s: write(p, t)
def apply(a):
    stamp, said, bad = a["stamp"], [], []
    blocks = ".local/share/leet-blocks"
    single = [p for p in a["files"] if not p.startswith((blocks, ".claude/skills/hover-explain", ".config/ghostty/btop/", ".config/ghostty/yazi/"))]
    paths = sorted(set(single + [x for pair in RENAMED if not pair[0].startswith(".cache") for x in pair] + [blocks, ".claude/settings.json", ".claude/skills/hover-explain", ".config/ghostty/btop", ".config/ghostty/yazi", ".zshrc", ".bashrc", VERSION, ".local/bin/agents"]
        + [".local/bin/" + n for n in ("attach", "changes", "computers", "resume", "notes")] + glob.glob(".config/ghostty/halo-*.glsl") + [".config/ghostty/" + n for n in ("theme-now.conf", "background.conf", "colours.zsh", "accent")]
        + [".config/ghostty/backgrounds/" + n for n in a["lists"]] + ([APP, ONE, AGENTS % "wave", AGENTS % "leet"] if KIND == "mac" else [".config/xdg-terminals.list"] if KIND in ("linux", "wsl") else [".local/bin/tools", ".local/bin/crossover", ".config/ghostty/tmux.conf", ".termux/termux.properties"])))
    said.append("undo archive: %d files, %s" % (keep(paths, stamp), stamp))
    for o, n in RENAMED:
        if os.path.exists(o) and not os.path.islink(o) and not os.path.lexists(n):
            os.rename(o, n); os.symlink(os.path.join(HOME, n), o)
        elif os.path.exists(o) and not os.path.islink(o) and os.path.isfile(o) and os.path.isfile(n):       # both: the new one counts, the old one is in the archive
            os.unlink(o); os.symlink(os.path.join(HOME, n), o)
    if a["keep_keys"]: a["files"].pop(".config/ghostty/leet-keys", None)
    with tarfile.open(IN + "files.tgz") as z:
        for m in z.getmembers():
            if not m.isfile() or m.name.startswith("/") or ".." in m.name.split("/"): raise SystemExit("bad archive: " + m.name)
            p = m.name
            if a["keep_keys"] and p == ".config/ghostty/leet-keys": p += ".new"
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p + ".new-file", "wb") as f: shutil.copyfileobj(z.extractfile(m), f)
            os.chmod(p + ".new-file", 0o755 if m.mode & 0o100 else 0o644); os.replace(p + ".new-file", p)
    if KIND == "mac" and os.path.exists(ONE): os.unlink(ONE)       # it is in the archive
    if a["keep_keys"]: said.append("you changed the keys there, so they stay; ours are beside them in leet-keys.new")
    os.makedirs(".local/bin", exist_ok=True)
    if KIND != "phone":
        for n, f in (("attach", "blocks.py"), ("changes", "blocks.py"), ("computers", "blocks.py"), ("resume", "blocks.py"), ("notes", "notes.py")):
            p = ".local/bin/" + n
            if os.path.islink(p): os.unlink(p)
            if not os.path.lexists(p): os.symlink("../share/leet-blocks/" + f, p)
        for f in ("blocks.py", "notes.py"): os.chmod(blocks + "/" + f, 0o755)
    s = read(".local/bin/agents")
    if s and "wave-blocks" in s and len(s) < 400: write(".local/bin/agents", s.replace("wave-blocks", "leet-blocks"))
    shell_file(".zshrc", ""); shell_file(".bashrc", a.get("bashrc", ""))
    if KIND == "mac":
        s = read(APP)
        if "ghostty/wave.conf" in s: write(APP, s.replace("ghostty/wave.conf", "ghostty/leet.conf"))
        elif "ghostty/leet.conf" not in s: write(APP, s + "\nconfig-file = %s/.config/ghostty/leet.conf\n" % HOME)
        o, n = AGENTS % "wave", AGENTS % "leet"
        if os.path.exists(o) and not os.path.exists(n):
            write(n, read(o).replace("local.wave-picture", "local.leet-picture").replace("/bin/wave-picture", "/bin/leet-picture"))
            if not TEST:
                u = "gui/%d" % os.getuid()
                subprocess.run(["launchctl", "bootout", u + "/local.wave-picture"], capture_output=True)
                os.unlink(o)
                if subprocess.run(["launchctl", "bootstrap", u, HOME + "/" + n], capture_output=True).returncode: said.append("the wallpaper helper starts at the next sign-in")
            else: os.unlink(o)
        if not TEST and os.path.exists(IN + "leet-default"):
            os.chmod(IN + "leet-default", 0o755); r = subprocess.run([IN + "leet-default"], capture_output=True, text=True, timeout=30)
            said.append(r.stdout.strip() or "the default terminal could not be set: in Ghostty's menu, choose Make Ghostty the Default Terminal")
    elif KIND in ("linux", "wsl"):
        write(".config/xdg-terminals.list", "com.mitchellh.ghostty.desktop\n" + "".join(l + "\n" for l in read(".config/xdg-terminals.list").split("\n") if l and "ghostty" not in l))
    if KIND in ("linux", "wsl") and not TEST and shutil.which("tmux"):       # a tmux that runs keeps its old keys until it reads them again
        subprocess.run(["tmux", "-L", "leet", "source-file", HOME + "/.config/ghostty/tmux.conf"], capture_output=True, timeout=20)
    if KIND != "phone":                                    # there Claude runs in a Linux of its own, without these files' Python
        r = subprocess.run([sys.executable, blocks + "/beside.py", "on"], capture_output=True, text=True)
        if r.returncode: bad.append(r.stderr.strip() or "Claude's hooks could not be added")
    return dict(check(a, said, bad), said=said)
def check(a, said, bad):
    import ast
    for p, h in a["files"].items():
        if sha(p) != h: bad.append("not the same as here: " + p)
        if p.endswith(".py") or p in (".local/bin/leet", ".local/bin/ai-usage"):
            try: ast.parse(read(p))
            except SyntaxError as e: bad.append("this computer's Python cannot read %s, line %s" % (p, e.lineno))
    for o, n in RENAMED:
        if os.path.islink(o) and not os.path.exists(o): bad.append("a link leads nowhere: " + o)
    if KIND != "phone" and not bad:
        r = subprocess.run([sys.executable, ".local/bin/leet", "theme"], capture_output=True, text=True, timeout=60)
        if r.returncode: bad.append("leet does not start: " + (r.stderr or r.stdout).strip()[-300:])
    return dict(bad=bad)
def finish(a):
    """The last step: only a computer that has everything gets the version."""
    if KIND != "phone" and not TEST:                       # not before: on a new computer the lists of wallpapers came only now
        r = subprocess.run([sys.executable, ".local/bin/leet", "theme", "again"], capture_output=True, text=True, timeout=60)
        if r.returncode: return dict(said=[], bad=["the colours could not be written: " + (r.stderr or r.stdout).strip()[-200:]])
    write(VERSION, json.dumps(dict(version=a["version"], when=time.strftime("%Y-%m-%d %H:%M"), undo=a["stamp"], keys=a["keys"])))
    return dict(said=["version " + a["version"]], bad=[] if known().get("version") == a["version"] else ["the version could not be written"])
def unpack(a):
    n = 0
    with tarfile.open(IN + a["name"]) as z:
        for m in z.getmembers():
            if not m.isfile() or m.name.startswith("/") or ".." in m.name.split("/"): raise SystemExit("bad archive: " + m.name)
            p = ".config/ghostty/backgrounds/" + m.name; os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p + ".new", "wb") as f: shutil.copyfileobj(z.extractfile(m), f)
            os.replace(p + ".new", p); n += 1
    os.unlink(IN + a["name"]); return dict(n=n)
def header(a):
    """Before the phone's own installer: our old lines in .bashrc under the new name, so that it finds them."""
    s = read(".bashrc"); t = s.replace("# Wave-style blocks", "# Leet Terminal-style blocks")
    if t != s: write(".bashrc", t)
    return {}
def back(a):
    all_ = sorted(glob.glob(UNDO + "*.json"))
    if not all_: return dict(bad=["there is no undo archive here"])
    name = os.path.basename(all_[-1])[:-5]; m = json.load(open(all_[-1])); aside = UNDO + name + "-replaced/"
    ready = UNDO + name + "-ready/"; shutil.rmtree(ready, True); os.makedirs(ready, mode=0o700)
    with tarfile.open(UNDO + name + ".tgz") as z:          # all of it beside the rest first: only then begin. It is our own archive, and its links to your home folder are right
        z.extractall(ready, **(dict(filter="fully_trusted") if hasattr(tarfile, "fully_trusted_filter") else {}))
    for p in m["paths"]:
        if os.path.lexists(p):
            os.makedirs(os.path.dirname(aside + p) or ".", exist_ok=True); shutil.move(p, aside + p)
    for p in m["paths"]:
        if os.path.lexists(ready + p):
            os.makedirs(os.path.dirname(p) or ".", exist_ok=True); shutil.move(ready + p, p)
    shutil.rmtree(ready, True)
    for new, old in ((".local/share/leet-blocks", ".local/share/wave-blocks"),):                 # what notes remember is newer than the archive
        src, dst = aside + new, next((x for x in (new, old) if os.path.isdir(x) and not os.path.islink(x)), "")
        for d in ("state", "attached"):
            if dst and os.path.isdir(src + "/" + d) and not os.path.exists(dst + "/" + d): shutil.copytree(src + "/" + d, dst + "/" + d)
    if m["kind"] == "mac" and not TEST:
        u = "gui/%d" % os.getuid()
        for n in ("wave", "leet"):
            subprocess.run(["launchctl", "bootout", u + "/local.%s-picture" % n], capture_output=True)
            if os.path.exists(AGENTS % n): subprocess.run(["launchctl", "bootstrap", u, HOME + "/" + AGENTS % n], capture_output=True)
    os.rename(UNDO + name + ".json", UNDO + name + ".used")
    return dict(said=["put back as it was before " + name, "what was replaced is kept in ~/.config/leet-undo/" + name + "-replaced"], bad=[])
NOW, MINE = ".config/ghostty/backgrounds/now.txt", ".config/ghostty/leet-look-before.json"
TIMERS = ".config/systemd/user/"
def look(a):
    """The look of the main computer. What was here is kept once, so that "back" gives this computer's own look."""
    if KIND == "phone":                                    # Termux can't show wallpaper behind text: its list has the pictures
        flag, want = ".config/ghostty/pixel", a["look"].get("theme", "steel") != "silk"
        if not os.path.exists(MINE): write(MINE, json.dumps(dict(pixel=os.path.exists(flag))))
        if want: write(flag, "")
        elif os.path.exists(flag): os.unlink(flag)
        return dict(said=["the list has the %s pictures" % ("pixel" if want else "soft")], bad=[])
    return wear(a["look"], a["skipped"], a["keys"], True)
def wear(new, skipped, keys, keep=False):
    with edit_settings() as old:
        if keep and not os.path.exists(MINE):
            m = re.search(r"(?m)^skipped (-?\d+)", read(NOW))
            write(MINE, json.dumps(dict(look={k: old[k] for k in keys if k in old}, skipped=int(m[1]) if m else 0)))
        for k in keys: old.pop(k, None)
        old.update(new)
    if read(NOW): write(NOW, re.sub(r"(?m)^skipped .*", "skipped %d" % skipped, read(NOW)))
    bad = []
    if not TEST:
        for t in glob.glob(TIMERS + "*-background.timer"):  # Linux: look at the clock as often as the wallpaper may change
            write(t + ".d/often.conf", "[Timer]\nOnCalendar=\nOnCalendar=*:0/5\n")
            for c in (["daemon-reload"], ["restart", os.path.basename(t)]): subprocess.run(["systemctl", "--user"] + c, capture_output=True, timeout=30)
        r = subprocess.run([sys.executable, ".local/bin/leet", "theme", "again"], capture_output=True, text=True, timeout=60)
        if r.returncode: bad.append("the look could not be applied: " + (r.stderr or r.stdout).strip()[-200:])
    return dict(said=["theme %s %s, wallpaper %s" % (new.get("theme", "steel"), new.get("theme-mode", "dark"), (read(NOW).split() or ["-"])[0])], bad=bad)
def look_back(a):
    if not os.path.exists(MINE): return dict(said=[], bad=["it still has its own look"])
    m = json.loads(read(MINE))
    if KIND == "phone":
        if m["pixel"]: write(".config/ghostty/pixel", "")
        elif os.path.exists(".config/ghostty/pixel"): os.unlink(".config/ghostty/pixel")
        r = dict(said=["its own pictures are back"], bad=[])
    else: r = wear(m["look"], m["skipped"], a["keys"])
    if not r["bad"]: os.unlink(MINE)
    return r
A = json.loads(base64.b64decode(ASKED)); KIND, TEST = A["kind"], A.get("test")
print("\nLEET>" + json.dumps(globals()[A["do"]](A)))
'''

# ---------------------------------------------------------------- Windows, in PowerShell
WINDOWS = r'''
$ErrorActionPreference='Stop'; $A=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($ASKED)) | ConvertFrom-Json
$L=$env:LOCALAPPDATA; $old="$L\GhosttyWave"; $new="$L\LeetTerminal"; $undo="$L\leet-undo"; $utf=New-Object Text.UTF8Encoding $false; $said=@(); $bad=@()
$wt=@("$L\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json","$L\Packages\Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe\LocalState\settings.json")
$lnk="$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Ghostty.lnk"
$keys=@(@('Environment','Path'),@('Software\Microsoft\Command Processor','AutoRun'),@('Console\%%Startup','DelegationConsole'),@('Console\%%Startup','DelegationTerminal'))
function Get-Raw($k){ $r=[Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($k[0]); if(!$r){return $null}; $v=$r.GetValue($k[1],$null,'DoNotExpandEnvironmentNames'); if($v -eq $null){return $null}; return @{v=$v;t=[string]$r.GetValueKind($k[1])} }
function Set-Raw($k,$v,$t){ $r=[Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($k[0]); if($v -eq $null){ $r.DeleteValue($k[1],$false) } else { $r.SetValue($k[1],$v,[Microsoft.Win32.RegistryValueKind]$t) } }
function Sha($p){ if(Test-Path $p){ (Get-FileHash $p -Algorithm SHA256).Hash.ToLower() } else { '' } }
$root=$(if(Test-Path $new){$new}else{$old})
if($A.do -eq 'facts'){
  $f=@{}; foreach($n in $A.files){ $f[$n]=Sha "$root\bin\$n" }; $v=''; if(Test-Path "$root\version.txt"){ $v=(Get-Content "$root\version.txt" -Raw).Trim() }
  $d=Get-Raw $keys[3]; $r=@{home=$env:USERPROFILE;kind='windows';version=$v;files=$f;renamed=(Test-Path $new);terminal=$(if($d){$d.v}else{''});undo=@(Get-ChildItem $undo -Directory -ErrorAction SilentlyContinue | ForEach-Object Name)}
}
elseif($A.do -eq 'apply'){
  $u="$undo\$($A.stamp)"; [void](New-Item -ItemType Directory -Force $u); Copy-Item "$root\bin" "$u\bin" -Recurse -Force; if(Test-Path "$root\src"){Copy-Item "$root\src" "$u\src" -Recurse -Force}
  $i=0; foreach($w in $wt){ if(Test-Path $w){ Copy-Item $w "$u\terminal$i.json" }; $i++ }; if(Test-Path $lnk){ Copy-Item $lnk "$u\Ghostty.lnk" }
  $reg=@(); foreach($k in $keys){ $x=Get-Raw $k; $reg+=@{k=$k;v=$(if($x){$x.v}else{$null});t=$(if($x){$x.t}else{'String'})} }; [IO.File]::WriteAllText("$u\registry.json",($reg|ConvertTo-Json -Depth 4),$utf); $said+="undo copy: $($A.stamp)"
  if((Test-Path $old) -and !(Test-Path $new)){ try{ Rename-Item $old $new; [void](New-Item -ItemType Junction -Path $old -Target $new) }catch{ Copy-Item $old $new -Recurse -Force; $said+='the old folder is in use, so it stays beside the new one' } }
  foreach($f in $A.data.PSObject.Properties){ $b=[Convert]::FromBase64String($f.Value); $p=$(if($f.Name -like '*.cs'){"$new\src\$($f.Name)"}else{"$new\bin\$($f.Name)"}); $was=Sha $p; [IO.File]::WriteAllBytes($p,$b)
    $exe=$f.Name -replace '\.cs$','.exe'; if($f.Name -like '*.cs' -and ($was -ne (Sha $p) -or !(Test-Path "$new\bin\$exe"))){ $c="$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"; $o=& $c /nologo /out:"$new\src\new-$exe" $p 2>&1; if($LASTEXITCODE){ $bad+="$($f.Name): $o" } else { try{ Move-Item "$new\src\new-$exe" "$new\bin\$exe" -Force }catch{ $said+="$exe is in use; it changes at the next update" } } } }
  foreach($k in $keys[0..1]){ $x=Get-Raw $k; if($x -and $x.v -match 'GhosttyWave'){ Set-Raw $k ($x.v -replace 'GhosttyWave','LeetTerminal') $x.t } }
  foreach($w in $wt){ if(Test-Path $w){ $s=[IO.File]::ReadAllText($w); $t=$s.Replace('.local/bin/wave-shell','.local/bin/leet-shell').Replace('GhosttyWave','LeetTerminal'); $m=[regex]::Match($t,'"guid"\s*:\s*"(\{[^"]+\})"[^{}]*"name"\s*:\s*"Leet Terminal"'); if($m.Success){ $t=[regex]::Replace($t,'("defaultProfile"\s*:\s*")[^"]*','${1}'+$m.Groups[1].Value) }; if($t -ne $s){ [IO.File]::WriteAllText($w,$t,$utf) } } }
  if(Test-Path $wt[0]){ $d=Get-Raw $keys[3]; if(!$d -or $d.v -match '^\{0{8}-'){ Set-Raw $keys[2] '{2EACA947-7F5F-4CFA-BA87-8F7FBEEFBE69}' 'String'; Set-Raw $keys[3] '{E12CFF52-A866-4C77-9A90-F570A7AA2C6B}' 'String'; $said+='Windows Terminal, with the Leet Terminal profile, is now the default' } }
  if(Test-Path $lnk){ $q=(New-Object -ComObject WScript.Shell).CreateShortcut($lnk); if($q.Arguments -match 'ghostty-wave' -or $q.IconLocation -match 'GhosttyWave'){ $q.Arguments=$q.Arguments -replace 'ghostty-wave','ghostty-leet'; $q.IconLocation=$q.IconLocation -replace 'GhosttyWave','LeetTerminal'; $q.Save() } }
  foreach($f in $A.files.PSObject.Properties){ $p=$(if($f.Name -like '*.cs'){"$new\src\$($f.Name)"}else{"$new\bin\$($f.Name)"}); if((Sha $p) -ne $f.Value){ $bad+="not the same as here: $($f.Name)" } }
  if(!$bad){ [IO.File]::WriteAllText("$new\version.txt",$A.version,$utf); $said+="version $($A.version)" }; $r=@{said=$said;bad=$bad}
}
elseif($A.do -eq 'look'){
  [void](New-Item -ItemType Directory -Force $new); $pic="$new\wallpaper-$($A.picture -replace '[^\w.-]','')"; [IO.File]::WriteAllBytes($pic,[Convert]::FromBase64String($A.data)); $i=0
  foreach($w in $wt){ if(Test-Path $w){ $s=[IO.File]::ReadAllText($w); $keep="$new\look-before-$i.json"
    $t=[regex]::Replace($s,'\s*"backgroundImage(Opacity|StretchMode)?"\s*:\s*("[^"]*"|[\d.]+)\s*,(?=[^{}]*"colorScheme"\s*:\s*"Leet")','')
    $put='"backgroundImage": '+($pic|ConvertTo-Json)+', "backgroundImageOpacity": '+$A.strength+', "backgroundImageStretchMode": "uniformToFill", "colorScheme": "Leet"'
    $t=[regex]::Replace($t,'"colorScheme"\s*:\s*"Leet"',[Text.RegularExpressions.MatchEvaluator]{param($m) $put})
    $t=[regex]::Replace($t,'\{[^{}]*"name"\s*:\s*"Leet"[^{}]*\}',[Text.RegularExpressions.MatchEvaluator]{param($m) $x=$m.Value; foreach($c in $A.colours.PSObject.Properties){ $x=[regex]::Replace($x,'("'+$c.Name+'"\s*:\s*)"[^"]*"','${1}"'+$c.Value+'"') }; $x})
    try{ $j=$t|ConvertFrom-Json; $ok=[bool]($j.profiles.list | Where-Object { $_.colorScheme -eq 'Leet' -and $_.backgroundImage -eq $pic }) }catch{ $ok=$false }
    if($ok){ if(!(Test-Path $keep)){ Copy-Item $w $keep }; [IO.File]::WriteAllText($w,$t,$utf); $said+="Windows Terminal $(if($i){'Preview '})has the wallpaper $($A.picture)" } else { $bad+="no Leet Terminal profile in $(Split-Path (Split-Path (Split-Path $w)) -Leaf)" } }; $i++ }
  Get-ChildItem "$new\wallpaper-*" | Where-Object { $_.FullName -ne $pic } | Remove-Item -ErrorAction SilentlyContinue; $r=@{said=$said;bad=$bad}
}
elseif($A.do -eq 'look_back'){
  $i=0; foreach($w in $wt){ $keep="$new\look-before-$i.json"; if(Test-Path $keep){ Copy-Item $keep $w -Force; Remove-Item $keep; $said+='its own look is back' }; $i++ }; if(!$said){ $bad+='it still has its own look' }; $r=@{said=$said;bad=$bad}
}
elseif($A.do -eq 'back'){
  $u=Get-ChildItem $undo -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path "$($_.FullName)\registry.json" } | Sort-Object Name | Select-Object -Last 1
  if(!$u){ $r=@{said=@();bad=@('there is no undo copy here')} } else { $u=$u.FullName; Copy-Item "$u\bin\*" "$root\bin" -Recurse -Force -ErrorAction Continue; if(Test-Path "$u\src"){Copy-Item "$u\src\*" "$root\src" -Recurse -Force}
    $i=0; foreach($w in $wt){ if(Test-Path "$u\terminal$i.json"){ Copy-Item "$u\terminal$i.json" $w -Force }; $i++ }; if(Test-Path "$u\Ghostty.lnk"){ Copy-Item "$u\Ghostty.lnk" $lnk -Force }
    foreach($x in (Get-Content "$u\registry.json" -Raw | ConvertFrom-Json)){ Set-Raw $x.k $x.v $x.t }; Remove-Item "$root\version.txt" -ErrorAction SilentlyContinue; Rename-Item "$u\registry.json" 'registry.used'; $r=@{said=@("put back as it was before $(Split-Path $u -Leaf)");bad=@()} }
}
"`nLEET>"+($r|ConvertTo-Json -Depth 5 -Compress)
'''

def call(name, host, kind, do, wait=120, /, **more):
    """Ask that computer to do one step. The program goes in through ssh; nothing is installed for it."""
    asked = base64.b64encode(json.dumps(dict(do=do, kind=kind, test=bool(TEST), **more)).encode()).decode()
    env = None
    known_kind(kind)
    if kind == "windows":
        if TEST:
            raise Away("the pretend computers have no Windows")
        # as a file: Windows' PowerShell hangs when more than about 8 KB comes through the connection's input
        cmd = ["powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .leet-update.ps1 & del .leet-update.ps1"]
        program = f"$ASKED='{asked}'\n" + WINDOWS + "\n"
    else:
        cmd = [{"mac": "/usr/bin/python3 -", "linux": "python3 -", "phone": "python -", "wsl": "wsl -d Ubuntu --cd ~ -- python3 -"}[kind]]
        # The other computer may still have the old settings writer. Send this one with the look.
        shared = text(os.path.join(os.path.dirname(__file__), "base.py")) if do in ("look", "look_back") and kind != "phone" else ""
        program = shared + f"\nASKED = {asked!r}\n" + THERE
    if TEST:
        full, env = ["/usr/bin/python3", "-"], {"HOME": os.path.join(TEST, name), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}
    else:
        allowed(name, host)                                # asked again at every step: no way round it
        full = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=10", host] + cmd
    try:
        if kind == "windows":
            import tempfile
            with tempfile.NamedTemporaryFile(suffix=".ps1") as t:
                t.write(program.encode("utf-8-sig")); t.flush()      # the mark at the start tells PowerShell it is UTF-8
                r = subprocess.run(["scp", "-q", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", t.name, host + ":.leet-update.ps1"], capture_output=True, timeout=60)
            if r.returncode:
                raise Away((r.stderr.decode("utf-8", "replace").strip().split("\n") or [""])[-1][:160] or "it does not answer")
            program = ""
        r = subprocess.run(full, input=program.encode(), capture_output=True, timeout=wait, env=env)
    except subprocess.TimeoutExpired:
        raise Away("no answer in time")
    text_ = r.stdout.decode("utf-8", "replace")
    i = text_.rfind("LEET>")
    if i < 0:
        why = [l for l in (r.stderr.decode("utf-8", "replace") + text_).strip().split("\n") if l.strip()]
        if r.returncode == 255 and not TEST:
            raise Away((why or ["it does not answer"])[-1][:160])
        raise RuntimeError("\n".join(why[-4:])[:600] or "it stopped without a word")
    return json.loads(text_[i + 5:].strip().split("\n")[0])

def send(name, host, kind, label, data):
    size, want = 6_000_000, hashlib.sha256(data).hexdigest()
    parts = [data[i:i + size] for i in range(0, len(data), size)] or [b""]
    for i, p in enumerate(parts):
        r = call(name, host, kind, "part", 300, name=label, first=i == 0, last=i == len(parts) - 1, data=base64.b64encode(p).decode())
    if r["sha"] != want:
        raise RuntimeError("the files arrived damaged; nothing was changed")

def pack(entries):
    """entries: [(path there, bytes, may it run?)]"""
    f = io.BytesIO()
    with tarfile.open(fileobj=f, mode="w:gz") as z:
        for p, b, run in entries:
            i = tarfile.TarInfo(p)
            i.size, i.mode, i.mtime = len(b), 0o755 if run else 0o644, int(time.time())
            z.addfile(i, io.BytesIO(b))
    return f.getvalue()

DEFAULT = """import Foundation
import CoreServices
let id = "com.mitchellh.ghostty" as CFString, kinds = ["public.unix-executable", "com.apple.terminal.shell-script"], roles = LSRolesMask.shell
let now = LSCopyDefaultRoleHandlerForContentType(kinds[0] as CFString, roles)?.takeRetainedValue() as String? ?? ""
if now.lowercased() == "com.mitchellh.ghostty" { print("Leet Terminal (Ghostty) is already the default terminal") }
else if LSSetDefaultRoleHandlerForContentType(kinds[0] as CFString, roles, id) == 0 { _ = LSSetDefaultRoleHandlerForContentType(kinds[1] as CFString, roles, id); print("Leet Terminal (Ghostty) is now the default terminal") }
"""

def helper_files():
    """leet-closer is one program made of these."""
    return sorted(glob.glob(G + "closer/closer/*.swift"))

def helpers(arch, say):
    """The Mac helpers, built here for that Mac's processor."""
    d, out, jobs = tempfile.mkdtemp(prefix="leet-build"), {}, []
    with open(d + "/default.swift", "w") as f:
        f.write(DEFAULT)
    for n, src in (("leet-closer", helper_files()), ("leet-agents", [G + "closer/agents.swift"]), ("leet-drop", [G + "closer/drop.swift"]), ("leet-default", [d + "/default.swift"])):
        jobs.append((n, subprocess.Popen(["swiftc", "-O", "-wmo", "-target", f"{arch}-apple-macos14.0", *src, "-o", f"{d}/{n}"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)))
    for n, p in jobs:
        err = p.communicate()[1].decode("utf-8", "replace")
        if p.returncode:
            raise RuntimeError(f"{n} could not be built: " + next((l for l in err.split("\n") if "error:" in l), err[-200:]))
        out[n] = open(f"{d}/{n}", "rb").read()
        os.unlink(f"{d}/{n}")
    os.unlink(d + "/default.swift")
    os.rmdir(d)
    return out

def update(name, host, kind, say, dry=False, ver=""):
    if not TEST:
        allowed(name, host)
    ready_for(kind)
    if kind == "windows":
        files = {os.path.basename(p): open(p, "rb").read() for p in glob.glob(G + "windows/*") if ".before" not in p}
        there = call(name, host, kind, "facts", 40, files=[f for f in files if not f.endswith(".cs")])
        diff = [f for f, b in files.items() if f.endswith(".cs") and not there["renamed"] or not f.endswith(".cs") and there["files"].get(f) != hashlib.sha256(b).hexdigest()]
        say(f"{len(diff)} of {len(files)} commands differ" + ("" if there["renamed"] else "; the folder GhosttyWave becomes LeetTerminal") + ("; Windows Terminal becomes the default terminal" if there["terminal"][:9] in ("", "{00000000"[:9]) else ""))
        if dry:
            return True
        r = call(name, host, kind, "apply", 120, stamp=time.strftime("%Y%m%d-%H%M%S"), version=ver, data={f: base64.b64encode(b).decode() for f, b in files.items()}, files={f: hashlib.sha256(b).hexdigest() for f, b in files.items()})
        return report(r, say)
    files, pics = tree(kind), pictures(kind)
    there = call(name, host, kind, "facts", 60, files=list(files) + list(OWN), pictures=list(pics))
    if kind in ("linux", "wsl") and there["own"]:          # it was set up with install.sh, which has these under other names
        files.update({p: (f, False) for p, f in zip(OWN, (RC, START)) if p in there["own"]})
        if there["files"].get(OWN[2]):
            files[OWN[2]] = files.pop(".config/ghostty/config.ghostty")
    there["kind"] = kind
    if there["python"] < [3, 8]:
        raise RuntimeError("its Python is too old (3.8 is needed)")
    ready = {p: body(p, f, there) for p, (f, _) in files.items()}
    hashes = {p: hashlib.sha256(b).hexdigest() for p, b in ready.items()}
    keys = ".config/ghostty/leet-keys"
    mine = bool(there["files"].get(keys)) and there["files"][keys] not in (hashes.get(keys), there["keys"])
    diff = [p for p in ready if there["files"].get(p) != hashes[p] and not (mine and p == keys)]
    lists = [p for p in pics if p.endswith(".txt")]
    more = [p for p, f in pics.items() if p.endswith((".txt", ".py")) or there["pictures"].get(p) != os.path.getsize(f)]
    big = sum(os.path.getsize(pics[p]) for p in more)
    say(f"{len(diff)} of {len(ready)} files differ, {len([p for p in more if p not in lists])} wallpaper files to send ({big // 1_000_000} MB)" + (f"; {len(there['old'])} old names become links" if there["old"] else "") + ("; you changed its keys, so those stay" if mine else ""))
    if dry:
        return True
    stamp = time.strftime("%Y%m%d-%H%M%S")
    entries = [(p, b, files[p][1]) for p, b in ready.items()]
    if kind == "mac":
        built = helpers(there["arch"], say)
        send(name, host, kind, "leet-default", built.pop("leet-default"))
        entries += [(".local/bin/" + n, b, True) for n, b in built.items()]
        hashes.update({".local/bin/" + n: hashlib.sha256(b).hexdigest() for n, b in built.items()})
    send(name, host, kind, "files.tgz", pack(entries))
    rc = {"linux": RC, "wsl": RC}.get(kind)
    ask = dict(stamp=stamp, version=ver, files=hashes, keep_keys=mine, keys=hashes.get(keys, "") if not mine else there["keys"], lists=more, bashrc=text(rc) if rc else "")
    r = call(name, host, kind, "apply", 180, **ask)
    if kind == "phone" and not r["bad"]:
        call(name, host, kind, "header")
        script = subprocess.run([G + "termux/pack"], capture_output=True, timeout=60).stdout
        if TEST:
            say("the phone's own installer is not run in a test")
        else:
            p = subprocess.run(["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host, "f=~/.leet-installer; cat > $f && bash $f; r=$?; rm -f $f; exit $r"], input=script, capture_output=True, timeout=300)
            if p.returncode:
                r["bad"].append("the phone's installer stopped: " + p.stderr.decode("utf-8", "replace").strip()[-300:])
    ok = report(r, say)
    if ok:                                                 # after the undo archive, which holds every picture this replaces
        group, size, groups = [], 0, []
        for p in sorted(more):
            group.append(p)
            size += os.path.getsize(pics[p])
            if size > 20_000_000:
                groups.append(group)
                group, size = [], 0
        for g in groups + [group] * bool(group):               # in bundles of about 20 MB
            if not [p for p in g if p not in lists]:
                continue
            send(name, host, kind, "pictures.tgz", pack([(p, open(pics[p], "rb").read(), False) for p in g if p not in lists]))
            call(name, host, kind, "unpack", 120, name="pictures.tgz")
        if lists:                                          # last, when every picture they name is there
            send(name, host, kind, "lists.tgz", pack([(p, open(pics[p], "rb").read(), False) for p in lists]))
            call(name, host, kind, "unpack", 60, name="lists.tgz")
        ok = report(call(name, host, kind, "finish", version=ver, stamp=stamp, keys=ask["keys"]), say)
    return ok

def look(name, host, kind, say, back=False):
    """This computer's look for another one. The wallpaper's order comes from the clock, so they show the same one."""
    if not TEST:
        allowed(name, host)
    sys.path.insert(0, B)
    import base, themes
    keys = [k for k in themes.KEPT if k != "pictures-before"] + ["wallpaper-every", "motion", "ticker", "effects", "menu"]
    if back:
        return report(call(name, host, kind, "look_back", keys=keys), say)
    s, now = base.settings(), text(G + "backgrounds/now.txt").split()
    more = dict(look={k: s[k] for k in keys if k in s}, keys=keys, skipped=int(now[now.index("skipped") + 1]))
    if kind == "windows":                                  # one still wallpaper: this Windows can't change it by itself
        c = dict(l.split(" = ", 1) for l in text(G + "theme-now.conf").split("\n") if " = " in l)
        more = dict(picture=now[0], strength=float(now[1]), data=base64.b64encode(open(G + "backgrounds/" + now[0], "rb").read()).decode(),
                    colours={"background": c["background"], "foreground": c["foreground"], "cursorColor": c["cursor-color"], "selectionBackground": c["selection-background"]})
    return report(call(name, host, kind, "look", **more), say)

def report(r, say):
    for l in r.get("said") or []:
        say(l)
    for l in r.get("bad") or []:
        say("PROBLEM: " + l)
    return not r.get("bad")

def version_of(name, host, kind, wait=12):
    """For the health check: ("ok", version) or ("away" | "refused" | "error", why)."""
    try:
        return "ok", call(name, host, kind, "facts", wait, files=[], pictures=[]).get("version", "")
    except Refused as e:
        return "refused", str(e)
    except Away as e:
        return "away", str(e)
    except Exception as e:
        return "error", str(e)[:200]

def main(a):
    dry, a = "--dry" in a, [x for x in a if x != "--dry"]
    if a[:1] in (["-h"], ["--help"], ["help"]):
        return print(__doc__)
    try:
        here = open(G + "here").read().strip()
    except OSError:
        here = "mac"
    if here not in ("mac", "") and not TEST:
        sys.exit("Run this on the main computer: it holds the copy that the others get.")
    looks = a[:1] == ["look"]
    a = a[1:] if looks else a
    if looks and dry:
        return print("This copies the look of this computer: theme, wallpapers, text box and tool bar. Each computer keeps its own to go back to.")
    way_back = a[:1] == ["back"]
    if way_back and dry:
        sys.exit("Going back can't be tried first. Without --dry it puts that computer's last version back, and keeps what it replaces.")
    a = a[1:] if way_back else a
    rows = computers()
    if not rows:
        return print("No other computers are listed, so there is nothing to update.\nList them in ~/.config/ghostty/leet-computers, one on each line:   name | ssh name | kind   (kind: " + ", ".join(KINDS) + ")\nThis computer itself: git pull in your Leet-Terminal folder, then ./install.sh")
    wrong = [n for n in a if n not in [r[0] for r in rows]]
    if wrong or way_back and len(a) != 1:
        sys.exit((f"Not in the list: {', '.join(wrong)}. " if wrong else "Say which computer: leet update back NAME. ") + "There are: " + ", ".join(r[0] for r in rows))
    lock, ver, fine = threading.Lock(), version(), {}
    def one(row):
        name, host, kind = row
        def say(s):
            with lock:
                print(f"  {name:<9} {s}", flush=True)
        try:
            if looks:
                fine[name] = look(name, host, kind, say, way_back)
            elif way_back:
                if not TEST:
                    allowed(name, host)
                fine[name] = report(call(name, host, kind, "back", 180), say)
            else:
                fine[name] = update(name, host, kind, say, dry, ver)
        except Refused as e:
            say(f"REFUSED. {e}"); fine[name] = False
        except Away as e:
            say(f"skipped, it does not answer: {e}"); fine[name] = None
        except Exception as e:
            say(f"PROBLEM: {e}"); fine[name] = False
    print(f"Leet Terminal {ver}" + (": what would change. Nothing is changed now." if dry else ""))
    jobs = [threading.Thread(target=one, args=(r,)) for r in rows if not a or r[0] in a]
    for j in jobs: j.start()
    for j in jobs: j.join()
    away, bad = [n for n, f in fine.items() if f is None], [n for n, f in fine.items() if f is False]
    if not dry and not way_back and any(fine.values()):
        print("\n  New tabs there have it at once. To go back:  leet update " + "look " * looks + "back NAME")
    if away: print(f"  Not done, because it did not answer: {', '.join(away)}. Turn it on and run this again.")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main(sys.argv[1:])
