#!/usr/bin/env python3
"""Is everything in Leet Terminal working?
  leet check            test every button, key, page, wallpaper and computer: about 20 seconds
  leet check --quick    only this computer, without the slow parts
  leet check --fix      also mend what is safe to mend: links, file rights, the helper, and a setting that Leet can't start with
Nothing of yours is opened, typed or changed by a check. Pages are drawn in a closed box: no network, no writing, no AI."""
import ast, glob, json, os, plistlib, re, shlex, shutil, stat, struct, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor

HOME = os.path.expanduser("~")
G, B, BIN, C = HOME + "/.config/ghostty/", HOME + "/.local/share/leet-blocks/", HOME + "/.local/bin/", HOME + "/.cache/leet-blocks/"
P, MAC = G + "backgrounds/", sys.platform == "darwin"
PY = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable
GHOSTTY = "/Applications/Ghostty.app/Contents/MacOS/ghostty" if MAC else "ghostty"
OK, WARN, BAD = "ok", "warn", "bad"
AGAIN = "In your Leet-Terminal folder: git pull, then ./install.sh"
sys.dont_write_bytecode = True
sys.path.insert(0, B)

def run(*a, wait=15, env=None, cwd=None, words=None):
    """(return code, what it printed). Never with a terminal, so it can't draw on yours."""
    try:
        r = subprocess.run(a, **({"stdin": subprocess.DEVNULL} if words is None else {"input": words}), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=wait, env=env, cwd=cwd, start_new_session=True)
        return r.returncode, r.stdout.decode("utf-8", "replace").strip()
    except subprocess.TimeoutExpired:
        return 124, "it took longer than %d seconds" % wait
    except OSError as e:
        return 127, str(e)

def read(p):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ""

def few(names, n=4):
    names = list(names)
    return ", ".join(names[:n]) + (f" and {len(names) - n} more" if len(names) > n else "")

# ---------------------------------------------------------------- what leet understands
def program():
    """leet itself, as a module, and the names of its commands, read from its own text."""
    from importlib.machinery import SourceFileLoader
    from importlib.util import module_from_spec, spec_from_loader
    spec = spec_from_loader("leet_program", SourceFileLoader("leet_program", BIN + "leet"))
    m = module_from_spec(spec)
    spec.loader.exec_module(m)
    names = {}
    for f in [n for p in (BIN + "leet", B + "looks.py") for n in ast.parse(read(p)).body if isinstance(n, ast.FunctionDef) and n.name in ("main", "toggle", "glow")]:
        got = names.setdefault(f.name, set())
        for c in ast.walk(f):
            if isinstance(c, ast.Compare) and isinstance(c.left, ast.Name) and c.left.id in ("cmd", "what", "way"):
                got |= {x.value for r in c.comparators for x in ast.walk(r) if isinstance(x, ast.Constant) and isinstance(x.value, str)}
    m.known = names.get("main", set()) | set(m.COMMANDS)
    m.toggles = names.get("toggle", set()) | set(m.SWITCHES)
    m.glows = names.get("glow", set()) | {"up", "down"}
    return m

def understood(L, words):
    """What is wrong with this leet command, or ""."""
    w = words + ["", ""]
    if w[0] not in L.known:
        return f"leet has no command “{w[0]}”"
    if w[0] == "toggle" and w[1] not in L.toggles:
        return f"“{w[1]}” can't be turned on or off"
    if w[0] == "glow" and w[1] not in L.glows:
        return f"glow doesn't know “{w[1]}”"
    if w[0] == "kind" and w[1] not in L.KINDS:
        return f"there is no kind of wallpaper “{w[1]}”"
    if w[0] == "background" and w[1] not in ("next", "previous", ""):
        return f"background doesn't know “{w[1]}”"
    return ""

# ---------------------------------------------------------------- the checks: each yields (level, words, what to do)
def scripts(o):
    files = sorted(set(glob.glob(B + "*.py") + [BIN + n for n in ("leet", "ai-usage", "crossover", "leet-picture", "agents", "leet-shell", "tools")] + glob.glob(B + "*.bash") + glob.glob(G + "*.bash") + glob.glob(G + "*.zsh") + glob.glob(G + "*.sh") + [G + "web.mjs"] + glob.glob(G + "linux/*") + glob.glob(G + "termux/*") + glob.glob(G + "closer/**/*.swift", recursive=True)))
    files = [f for f in files if os.path.isfile(f) and ".before" not in f]
    def one(f):
        first = read(f)[:80].split("\n")[0]
        if f.endswith(".py") or "python" in first:
            try:
                ast.parse(read(f))
                ast.parse(read(f), feature_version=(3, 8))
            except SyntaxError as e:
                return f, f"line {e.lineno}: {e.msg}"
            return f, ""
        cmd = ["zsh", "-n", f] if f.endswith(".zsh") or "zsh" in first else ["node", "--check", f] if f.endswith(".mjs") else ["swiftc", "-parse", f] if f.endswith(".swift") else ["bash", "-n", f] if first.startswith("#!") and "sh" in first or f.endswith((".sh",) if MAC else (".sh", ".bash", "/bashrc-add")) else None      # the bash of a Mac is too old for those
        if not cmd or not shutil.which(cmd[0]) or cmd[0] == "swiftc" and o["quick"]:
            return f, None
        code, said = run(*cmd, wait=20)
        return f, "" if code == 0 else (said.split("\n") or ["?"])[0][:160]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(one, files))
    for f, e in got:
        if e:
            yield BAD, f"{f.replace(HOME, '~')} can't be read by the computer: {e}", "Ask Claude to mend this file, or put its last good copy back"
    if not [1 for _, e in got if e]:
        yield OK, f"{len([1 for _, e in got if e is not None])} scripts are in order", ""

def menu(o):
    L = o["leet"]
    if MAC:
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "_TOOLS_SHOWN")}
        env.update(TERM="dumb", TERM_PROGRAM="ghostty")
        ask = 'print -r -- "@@LIST"; print -rl -- $_tools_list; print -r -- "@@MAIN"; print -rl -- $_tools_main; print -r -- "@@WORDS"; local i w; for i in $_tools_list; do [[ $i == \\#* ]] && continue; for w in ${(z)i##*\\|}; do whence -w -- $w; break; done; done'
        code, said = run("/bin/zsh", "-lic", ask, wait=30, env=env)
        parts = re.split(r"@@(?:LIST|MAIN|WORDS)\n?", said)
        if len(parts) < 4:
            yield BAD, "The list of tools could not be read: " + said[-160:], "Open a new tab and look for a red message at its top"
            return
        rows, main_, found = parts[1].split("\n"), parts[2].split(), dict(l.rsplit(": ", 1) for l in parts[3].split("\n") if ": " in l)
    else:
        return
    broken, n, names = [], 0, {r.split("|")[0] for r in rows}
    for r in rows:
        if r.startswith("#") or r.count("|") < 2:
            continue
        name, command = r.split("|")[0], r.split("|")[-1]
        words, n = shlex.split(command), n + 1
        why = ""
        if words[0] == "leet":
            why = understood(L, words[1:])
        elif words[:2] == ["open", "-a"]:
            why = "" if any(os.path.isdir(f"{d}/{words[2]}.app") for d in ("/Applications", HOME + "/Applications", "/System/Applications")) else f"the app {words[2]} isn't on this Mac"
        elif words[:2] == ["make", "-C"]:
            why = "" if os.path.isfile(os.path.expanduser(words[2]) + "/Makefile") else f"{words[2]} has no Makefile"
        elif found.get(words[0], "none") == "none":
            why = f"the program {words[0]} isn't installed"
        if why:
            broken.append((name, why))
    for name, why in broken:
        yield BAD, f"Button “{name}”: {why}", "Take it out of ~/.config/ghostty/tools.zsh, or ask Claude to make it work"
    dead = [m for m in main_ if m not in names]
    if dead:
        yield WARN, f"The short list names tools that aren't there: {few(dead)}", "Harmless: they are left out until they are installed"
    if not broken:
        yield OK, f"All {n} buttons in the tools list lead somewhere", ""

def keys(o):
    L, seen, bad, n = o["leet"], {}, 0, 0
    codes = set(re.findall(r'"([^"]+|\\\\)": kVK_', read(G + "closer/closer/keys.swift")))
    file = "leet-keys" if MAC else "leet-keys-linux"       # there it is a list to look at: the keys are set in tmux.conf
    for l in read(G + file).split("\n"):
        m = re.match(r"(\S+) = (.*?) \| (.+)", l)
        if not m:
            if l.strip() and not l.startswith("#"):
                bad += 1
                yield BAD, f"This line in the keys file isn't understood: {l[:60]}", "Write it as: cmd+p = find | What it does"
            continue
        key, command, about = m.groups()
        n += 1
        if key in seen:
            bad += 1
            yield BAD, f"{key} is there twice: “{seen[key]}” and “{about}”", f"Only one can work. Give one of them another key in ~/.config/ghostty/{file}"
        seen.setdefault(key, about)
        if command == "-":
            continue
        why = understood(L, command.split())
        if not why and MAC and codes and key.split("+")[-1].replace("\\", "\\\\") not in codes:
            why = "the helper doesn't know this key"
        if why:
            bad += 1
            yield BAD, f"Key {key} ({about}): {why}", f"Change its line in ~/.config/ghostty/{file}"
    if n and not bad:
        yield OK, f"All {n} keys lead to a real command", ""
    elif not n:
        yield BAD, f"The keys file {file} is empty or missing", "Run: leet update back, or ask Claude" if MAC else AGAIN

CHILD = r'''
import io, os, sys, threading, time
sys.dont_write_bytecode = True
B, name, size = sys.argv[1], sys.argv[2], sys.argv[3]
os.environ["COLUMNS"], os.environ["LINES"] = size.split("x")
sys.path.insert(0, B); sys.argv = ["blocks.py", name]
real = sys.stdout; sys.stdout = got = io.StringIO()
def end(words):
    real.write("\n@@" + words); real.flush(); os._exit(0)
import builtins, shutil                                   # writing goes nowhere: the page thinks that it worked
opened = builtins.open
def pretend(p, mode="r", *a, **k):
    if set(mode) & set("wax+") and not str(p).startswith((os.environ["TMPDIR"], "/dev/")): return io.BytesIO() if "b" in mode else io.StringIO()
    return opened(p, mode, *a, **k)
builtins.open = pretend
for m, names in ((os, "replace rename unlink remove mkdir makedirs symlink chmod utime rmdir"), (shutil, "rmtree copy copy2 copyfile move")):
    for f in names.split():
        def quiet(*a, _f=getattr(m, f), **k):
            try: return _f(*a, **k)
            except OSError: pass
        setattr(m, f, quiet)
import ui, blocks, page
ui.UI.__enter__ = lambda self: self
ui.UI.__exit__ = lambda self, *a: False
def once(self):
    self.draw(); shown = "".join(c for r in self.ui.cells for c, _ in r).strip()
    self.lines(self.ui.w - 3); self.buttons()
    end("ok" if len(shown) > 5 else "it is empty")
page.Page.run = once
try:
    blocks.main(); end("it did not draw")
except SystemExit as e: end("it stopped: %s" % e)
except BaseException as e:
    import traceback
    t = traceback.extract_tb(e.__traceback__)[-1]
    end("%s: %s (%s line %d)" % (type(e).__name__, e, os.path.basename(t.filename), t.lineno))
'''
BOX = """(version 1)(allow default)(deny network*)(deny appleevent-send)
(deny file-write*)(allow file-write* (literal "/dev/null") (literal "/dev/tty") (subpath "%s"))
(deny process-exec (literal "/usr/bin/osascript") (literal "/usr/bin/open") (regex #"/(claude|gemini|codex|kiro-cli|ssh|qwen)$") (regex #"/claude/versions/"))"""

# Linux has no such box, so Python itself refuses there: writing outside the temporary folder, the network, and every program but a few that only look.
GUARD = r'''
def _guard():
    import os, sqlite3, sys
    tmp, look = os.environ["TMPDIR"], {"git", "ps", "df", "uname", "uptime", "free", "nproc", "id", "locale", "tmux"}
    reads = {"display-message", "display", "list-panes", "list-windows", "list-sessions", "list-clients", "show-options", "show", "capture-pane", "has-session"}
    changes = {"os.rename", "os.remove", "os.mkdir", "os.rmdir", "os.chmod", "os.chown", "os.link", "os.symlink", "os.truncate", "os.utime"}
    never = {"socket.connect", "socket.sendto", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.kill", "os.killpg", "signal.pthread_kill", "pty.spawn", "ctypes.dlopen"}
    mine = lambda p: isinstance(p, int) or os.path.abspath(os.fsdecode(p)).startswith((tmp, "/dev/null", "/dev/tty"))
    def hook(what, a):
        no = what in never
        if what == "open":
            no = bool(a[2] and a[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)) and a[0] is not None and not mine(a[0])
        elif what in changes:
            no = not mine(a[1] if what in ("os.link", "os.symlink") else a[0])
        elif what == "subprocess.Popen":
            words = [os.fsdecode(w) for w in a[1]] if not isinstance(a[1], (str, bytes)) else ["sh"]
            name = os.path.basename(words[0])
            no = name not in look or name == "tmux" and not reads & set(words[1:6])
        elif what == "sqlite3.connect":
            no = str(a[0]) != ":memory:" and "mode=ro" not in str(a[0])
        if no:
            raise PermissionError(1, "not while it is being checked", str(a[0])[:80] if a else what)
    was = sqlite3.connect
    def connect(p, *a, **k):
        if str(p) == ":memory:" or str(p).startswith("file:"): return was(p, *a, **k)
        from urllib.parse import quote
        return was("file:" + quote(os.path.abspath(p)) + "?mode=ro", *a, **{**k, "uri": True})
    sqlite3.connect = connect
    sys.addaudithook(hook)
_guard()
'''

def boxed(code, *args, wait=20):
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="leet-check"))
    try:
        env = {**os.environ, "TMPDIR": tmp, "PYTHONDONTWRITEBYTECODE": "1", "LEET_CHECKING": "1", "GIT_OPTIONAL_LOCKS": "0"}
        for k in ("LEET_TTY", "TMUX"):
            env.pop(k, None)
        box = ["/usr/bin/sandbox-exec", "-p", BOX % tmp] if MAC else []
        if not MAC:
            env["TMUX_TMPDIR"] = tmp                       # no tmux of yours is there
        return run(*box, PY, "-c", code if MAC else GUARD + code, *args, wait=wait, env=env)[1]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def pages(o):
    names = sorted(n for n, c in o["leet"].COMMANDS.items() if "blocks.py" in str(c))
    jobs = [(n, s) for n in names for s in (("100x30",) if o["quick"] else ("100x30", "42x44"))]
    def one(j):
        said = boxed(CHILD, B, *j)
        return j, said.rsplit("@@", 1)[1] if "@@" in said else said.strip().split("\n")[-1][-200:] or "no answer"
    with ThreadPoolExecutor(4) as pool:
        got = dict(pool.map(one, jobs))
    bad = {n: next(got[j] for j in jobs if j[0] == n and got[j] != "ok") for n in names if any(got[j] != "ok" for j in jobs if j[0] == n)}
    for n, why in bad.items():
        yield BAD, f"The page “{n}” doesn't open: {why}", f"Try: leet {n}   and show Claude this line"
    if not bad:
        yield OK, f"All {len(names)} pages open and draw" + ("" if o["quick"] else ", wide and narrow"), ""

def linux(o):
    """What opens Leet Terminal on Linux and Windows: tmux, its settings, leet-shell, and the line in .bashrc or .zshrc."""
    if MAC or "com.termux" in HOME:
        return
    bad, mended = 0, 0
    if not shutil.which("tmux"):
        bad += 1
        yield BAD, "tmux isn't installed, so Leet Terminal can't open", "Run: sudo apt install tmux   (or your system's way)"
    elif not read(G + "tmux.conf"):
        bad += 1
        yield BAD, "The settings for tmux are missing: ~/.config/ghostty/tmux.conf", AGAIN
    else:                                                  # a tmux of our own, in a folder of its own: yours isn't touched
        tmp = tempfile.mkdtemp(prefix="leet-check")
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        env.update(TMUX_TMPDIR=tmp, TERM="xterm-256color")
        try:
            code, said = run("tmux", "-L", "check", "-f", "/dev/null", "new-session", "-d", "-x", "80", "-y", "24", "sleep 20", env=env)
            if code:
                bad += 1
                yield BAD, "tmux doesn't start: " + said.split("\n")[-1][:160], "Show Claude this line"
            else:
                code, said = run("tmux", "-L", "check", "source-file", G + "tmux.conf", env=env)
                if code or said:
                    bad += 1
                    yield BAD, "tmux doesn't accept its settings: " + said.replace(HOME, "~").split("\n")[0][:200], AGAIN + ". Leet needs tmux 3.4 or newer; you have " + run("tmux", "-V")[1]
        finally:
            run("tmux", "-L", "check", "kill-server", env=env)
            shutil.rmtree(tmp, ignore_errors=True)
    for n in ("leet-shell", "tools"):
        p = BIN + n
        if not os.path.isfile(p):
            bad += 1
            yield BAD, f"The program {n} isn't there", AGAIN
        elif not read(p).strip():
            bad += 1
            yield BAD, f"The program {n} is empty or can't be read", AGAIN
        elif not os.access(p, os.X_OK):
            if o["fix"]:
                os.chmod(p, 0o755)
                mended += 1
            else:
                bad += 1
                yield BAD, f"The program {n} may not run", "Run: leet check --fix"
    shell = os.path.basename(os.environ.get("SHELL") or "bash")
    if not re.search(r"(?m)^[^#\n]*ghostty/leet\.bash|^# (?:Leet Terminal|Wave)-style blocks", read(HOME + "/.bashrc")):
        bad += 1
        yield BAD, "Your ~/.bashrc doesn't load Leet Terminal, so terminals and blocks open without it", AGAIN
    elif re.search(r"(?m)^[^#\n]*ghostty/leet\.bash", read(HOME + "/.bashrc")) and not read(G + "leet.bash").strip():
        bad += 1
        yield BAD, "~/.config/ghostty/leet.bash is missing or empty, so terminals open without Leet Terminal", AGAIN
    if shell == "zsh" and not (re.search(r"(?m)^[^#\n]*ghostty/leet-start\.zsh", read(HOME + "/.zshrc")) and read(G + "leet-start.zsh").strip()):
        bad += 1
        yield BAD, "You use zsh, and your ~/.zshrc doesn't start Leet Terminal", AGAIN
    for n, what, how in (("btop", "the system info and processes blocks", "sudo apt install btop"), ("node", "web pages in a block", "sudo apt install nodejs"), ("yazi", "the files block", "see yazi-rs.github.io/docs/installation")):
        if not shutil.which(n):
            yield WARN, f"{n} isn't installed; {what} need it", "Only if you want it: " + how
    if not bad:
        yield OK, "tmux, leet-shell and the start line are in order" + (f" ({mended} mended)" if mended else ""), ""

def layers(o):
    """What a key goes through on its way to the AI. Each layer is tried by itself, so that you know which one to blame."""
    import probe
    yield OK, "A key goes through " + ", ".join(probe.layers()), ""
    bad = []
    for name, test in [("wrap.py", probe.check_wrap)] + [("leet-shell or tmux", lambda: probe.check_shell(BIN + "leet-shell", BIN + "tools", G + "tmux.conf"))] * (not MAC and not o["quick"] and "com.termux" not in HOME and bool(shutil.which("tmux"))):
        try:
            wrong = test()
        except OSError as e:
            wrong = [str(e)]
        bad += wrong
        if wrong:
            yield BAD, f"The fault is in {name}: " + "; ".join(wrong)[:300], "Until it is mended:  NO_WRAP=1 claude   starts Claude without that layer" if name == "wrap.py" else "Until it is mended:  LEET_PLAIN=1 bash   gives a shell without that layer"
        else:
            yield OK, f"Keys and drawing pass through {name} unchanged" + (", and its buttons work" if name != "wrap.py" else ""), ""
    week = time.strftime("%Y-%m-%d", time.localtime(time.time() - 7 * 86400))
    faults = [l.split("\t") for l in read(C + "faults").strip().split("\n") if l.count("\t") == 2 and l[:10] >= week]
    if faults:
        when, part, what = faults[-1]
        yield WARN, f"{len(faults)} time{'s' * (len(faults) > 1)} in the last 7 days an extra failed and was left out; your keys went on. The last: {part}, {what}, {when}", "Show Claude this line. To do without the extras in an AI: leet toggle simple"
    import beside, states
    simple = o.get("leet") and o["leet"].settings().get("simple") == "on"
    off = " In simple mode, undo, status and alerts are off."
    if states.read(beside.SETTINGS).get("disableAllHooks"):
        yield WARN, "Claude's settings have disabled hooks." + (off if simple else " The watch is the fallback."), "Your setting was left alone"
    elif beside.installed() != len(beside.MOMENTS):
        if o["fix"] and not beside.install(True):
            yield OK, "Claude's hooks are in order again", ""
        else:
            yield WARN, "Claude's hooks are missing or incomplete." + (off if simple else " The watch is the fallback."), "Run: leet check --fix"
    if any(d.get("wrap") == "" and not d.get("hook") for d in states.all_()):
        yield WARN, "An open simple-mode Claude has not run its hooks; its undo, status and alerts are off", "Check Claude's hook permissions, then start a new chat"
    missed = read(C + "box-unread").strip().split("\n")
    if len(missed) >= 3:
        yield WARN, f"The words in Claude's text box could not be read {len(missed)} times in a row, last on {missed[-1]}. An update of Claude may draw it in a new way", "Without working hooks, undo and recovery may miss those prompts. Show Claude this line"
    if o["quick"]:
        return
    now = {n: re.sub(r"^\D*", "", said.split("\n")[0]).split(" ")[0] for n, code, said in ((n, *run(p, *a, wait=8)) for n, p, a in (("tmux", shutil.which("tmux"), ("-V",)), ("Claude", shutil.which("claude"), ("--version",))) if p) if not code}
    try:
        was = json.loads(read(C + "versions.json") or "{}")
    except ValueError:
        was = {}
    new = [f"{n} went from {was[n]} to {v}" for n, v in now.items() if was.get(n, v) != v]
    if new and not bad:
        yield OK, " and ".join(new) + " since the last check, and everything above still works with it", ""
    elif new:
        yield WARN, " and ".join(new) + " since the last check that went well: that is the likely cause", "Show Claude this line"
    if not bad and now != was:                             # only a check that went well is remembered
        os.makedirs(C, exist_ok=True)
        with open(C + "versions.json", "w") as f:
            json.dump(now, f)

def ghostty(o):
    if not MAC and not shutil.which(GHOSTTY):               # Windows Terminal or another one: Ghostty isn't needed
        return
    code, said = run(GHOSTTY, "+validate-config", wait=20)
    if code:
        yield BAD, "Ghostty doesn't accept its settings file: " + said.split("\n")[0][:200], "Ask Claude to look at ~/.config/ghostty/leet.conf"
    conf = run(GHOSTTY, "+show-config", wait=20)[1]
    gone = [p for p in re.findall(r"(?m)^(?:custom-shader|background-image|config-file) = \??\"?([^\"\n]+)", conf) if p.startswith("/") and not os.path.exists(p)]
    for p in gone:
        yield BAD, f"Ghostty should load {p.replace(HOME, '~')}, which isn't there", "Run: leet theme again"
    if MAC and HOME + "/.config/ghostty/leet.conf" not in "".join(read(HOME + "/Library/Application Support/com.mitchellh.ghostty/config" + x) for x in ("", ".ghostty")):
        yield BAD, "Ghostty doesn't load Leet Terminal's own settings", "Ask Claude to add the line config-file = ~/.config/ghostty/leet.conf"
    if not code and not gone:
        yield OK, "Ghostty accepts its settings", ""

def helper(o):
    """The program that draws the x, the title bar buttons and the running line, and listens for keys."""
    if not MAC:
        return
    exe, src = BIN + "leet-closer", glob.glob(G + "closer/closer/*.swift")
    if not os.path.exists(exe):
        yield BAD, "The helper isn't installed, so keys and the x don't work", "Run: leet update back, or ask Claude to build it"
        return
    code, said = run("/bin/ps", "-axo", "pid=,etime=,args=")
    rows = [l.split(None, 2) for l in said.split("\n") if re.search(r"/(leet|wave)-closer$", l)]
    fresh = os.path.getmtime(exe)
    behind = any(os.path.getmtime(p) > fresh + 1 for p in src)
    if behind:
        yield WARN, "The helper is older than its source: the newest changes aren't in it", "Ask Claude to build and install the helper"
    if not rows:
        log = read(HOME + "/Library/Logs/leet-closer.log").strip().split("\n")[-1]
        if "no Accessibility" in log:
            # It has no line of its own there: macOS counts it as Ghostty, if Ghostty started it. An update may have tried from outside.
            yield BAD, "The helper isn't running: macOS refused it the last time it started", "Open a new tab in Ghostty and check again. If this stays: System Settings, Privacy & Security, Accessibility, turn on Ghostty"
        elif o["fix"]:
            subprocess.Popen([exe], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            yield OK, "The helper had stopped. It is started again", ""
        else:
            yield BAD, "The helper isn't running: keys, the x and the running line don't work", "Open a new tab, or run: leet check --fix"
        return
    def seconds(e):
        d, _, t = e.rpartition("-")
        s = 0
        for x in t.split(":"):
            s = s * 60 + int(x)
        return s + int(d or 0) * 86400
    off = [p for p in ("wallpaper", "buttons") if f"-closer --part {p}\n" not in said + "\n"]      # programs of their own
    old = min(seconds(r[1]) for r in rows) > time.time() - fresh + 30
    if old and o["fix"]:
        os.utime(exe)                                      # it sees this, stops by itself, and the next prompt starts the new one
        yield OK, "The helper was an old one. It changes to the new one in half a minute", ""
    elif old:
        yield WARN, "The helper that is running is older than the installed one", "Press Enter in a terminal and wait half a minute, or run: leet check --fix"
    elif off:
        yield WARN, f"Part of the helper isn't running: {few(off)}. The keys go on without it", "Run: leet reload   (why it stopped is in ~/Library/Logs/leet-closer.log)"
    else:
        yield OK, "The helper is running" + ("" if behind else ", up to date,") + " and has the Accessibility permission", ""

def clicks(o):
    """The pipes that carry a click from the helper to the line you are typing, one for each terminal."""
    if not MAC:
        return
    d = C + "clicks/"
    wrong = [f for f in (os.listdir(d) if os.path.isdir(d) else []) if not stat.S_ISFIFO(os.lstat(d + f).st_mode)]
    if wrong:
        yield BAD, f"Clicks can't reach {few(wrong)}: something else has that name", f"Delete {d.replace(HOME, '~')}{wrong[0]} and open a new tab"
    code, said = run("/bin/ps", "-axo", "pid=,ppid=,tty=,args=")
    rows = {r[0]: r for r in (l.split(None, 3) for l in said.split("\n")) if len(r) == 4}
    def from_ghostty(r):
        for _ in range(6):
            r = rows.get(r[1])
            if not r:
                return False
            if re.search(r"/MacOS/ghostty( |$)", r[3]):
                return True
        return False
    # shells that wait for you to type: not those that were started to run one command
    front = {r[2] for r in rows.values() if re.fullmatch(r"-?(/bin/)?zsh( -(l|i|il|li))?", r[3]) and r[2].startswith("tty") and from_ghostty(r)}
    none = sorted(t for t in front if not os.path.exists(d + t))
    if none:
        yield WARN, f"{len(none)} of {len(front)} open terminals don't take clicks in the line you type ({few(none)})", "They were opened before the last change: open a new tab"
    elif not wrong:
        yield OK, f"Clicks reach all {len(front)} open terminals", ""

def arrow(o):
    """The paperclip where you type: clips.swift works out its row from the words on the screen."""
    if not MAC:
        return
    rule = "─" * 60
    cases = [("Claude's box", ["words", "", rule, "❯ hello", rule, "  ? for shortcuts"], "3"), ("an empty box", ["words", rule, "❯", rule, ""], "2"), ("a box of two lines", ["❯ an old message", rule, "❯ one", "  two", rule], "2"),
             ("a shell", ["some words", "❯ ls", "file", "❯ "], "3"), ("a question with answers", ["Go on?", "❯ 1. Yes", "  2. No"], "none"), ("no box", ["words", "more"], "none")]
    bad = [n for n, lines, row in cases if run(HOME + "/.local/bin/leet-closer", "--rows", "40", words="\n".join(lines).encode())[1].strip() != row]
    if bad:
        yield BAD, "The paperclip isn't put in the right place for " + few(bad), "Use Cmd U to attach, and show Claude this line"
    else:
        used = "attach: " in read(HOME + "/Library/Logs/leet-closer.log")
        yield OK, "The paperclip finds the text box in 6 pretend screens" + ("; you have attached with it" if used else "; not used yet"), ""

def settings(o):
    L = o["leet"]
    import base, themes, widgets
    try:
        themes.projects()
    except themes.ProjectError as e:
        yield BAD, str(e), "Restore this file before sharing project text with an AI"
    onoff, last, bad, crash = {"on", "off"}, {}, 0, []
    allowed = {**{k: onoff for k in L.SWITCHES}, "start": onoff, "fast": onoff | {"battery", "never"}, "fast-auto": {"off", "battery", "never"}, "fast-ask": onoff, "saver": onoff, "motion": onoff, "tabs": onoff, "tab-buttons": onoff, "context-ai": onoff, "quick-shell": onoff, "fast-now": onoff, "menu": {"simple", "full"},
               "theme": set(themes.MODES), "theme-mode": {"dark", "light", "auto"}, "textbox": set(L.BOXES + L.TONES), "box-theme": {"auto", *themes.BOXES}, "box-shape": {"auto", *themes.SHAPES}, "textbox-effect": set(L.all_effects(True)), "look": set(themes.LOOKS), "helper-speed": {"normal", "slow"},
               **{key: set(names) | {"auto", "surprise"} | (set(widgets.FILLS) | {"none"} if what == "effect" else set()) for what, (key, names) in widgets.WHAT.items()}}
    number = {"recent-count": (5, 10), "wallpaper-every": (1, 10080), "glow": (0, 130)}
    try:
        pairs = base.setting_pairs()
    except (OSError, ValueError) as e:
        yield BAD, f"Could not read {base.SETTINGS}: {e}", "Check the file before changing settings"
        return
    for k, v in pairs:
        why = ""
        if k in last:
            why = "is there twice"
        last[k] = v
        if k in number and not re.fullmatch(r"-?\d+", v):     # Leet counts with it
            crash.append((k, v))
            continue
        if v in ("", "-"):
            pass
        elif k in allowed and v not in allowed[k]:
            why = f"can't be “{v}”; it can be " + ", ".join(sorted(allowed[k]))
        elif k in number and not (v.isdigit() and number[k][0] <= int(v) <= number[k][1]):
            why = f"can't be “{v}”; it goes from {number[k][0]} to {number[k][1]}"
        elif k == "pictures" and [x for x in v.split(",") if x not in L.KINDS]:
            why = "names a kind of wallpaper that isn't there: " + few(x for x in v.split(",") if x not in L.KINDS)
        elif k == "pin" and not os.path.exists(P + v):
            why = f"keeps a wallpaper that isn't there: {v}"
        elif k == "browser" and MAC and not any(os.path.isdir(f"{d}/{v}.app") for d in ("/Applications", HOME + "/Applications", "/System/Applications", "/System/Cryptexes/App/System/Applications")):
            why = f"names a browser that isn't on this Mac: {v}"
        if why:
            bad += 1
            yield WARN, f"Your setting “{k}” {why}", "Choose it again on the settings page: leet settings"
    if crash and o["fix"]:
        with base.edit_settings(drop=crash):               # only the bad values that are still there
            pass
        yield OK, "Taken out, so they are as at first again: " + few(f"{k} {v}".strip() for k, v in crash), ""
    else:
        for k, v in crash:
            bad += 1
            yield BAD, f"Your setting “{k}” is “{v}”, and it must be a number: leet can stop with an error", "Run: leet check --fix"
    if not bad:
        yield OK, f"Your {len(last) - len(crash)} settings are all valid", ""

def whole(path):
    """Is this picture complete? Looks at its start and end only."""
    try:
        with open(path, "rb") as f:
            a = f.read(12)
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 12))
            z = f.read()
    except OSError:
        return False
    if a[:4] == b"RIFF":
        return struct.unpack("<I", a[4:8])[0] + 8 <= size
    if a[:3] == b"\xff\xd8\xff":                             # a JPG
        return z[-2:] == b"\xff\xd9"
    return a[:8] == b"\x89PNG\r\n\x1a\n" and z[4:8] == b"IEND"

def wallpapers(o):
    lists, used, bad = sorted(glob.glob(P + "pictures*.txt")), {}, 0
    for f in lists:
        for l in read(f).split("\n"):
            w = l.split()
            if not w or l[0] == "#":
                continue
            try:
                good = len(w) == 2 and 0 < float(w[1]) <= 1
            except ValueError:
                good = False
            if not good:
                bad += 1
                yield BAD, f"A line in {os.path.basename(f)} isn't understood: {l[:50]}", "It should be: NAME.png 0.40"
            else:
                used[w[0]] = f
    column = lambda f: {l.split()[0] for l in read(P + f).split("\n") if l.strip() and l[0] != "#"}
    moves = set(re.findall(r"(?m)^([\w-]+)(?:\.png|\.jpg)?:", read(P + "motion.txt")))
    hues, effects = column("hues.txt"), column("effects.txt")
    base = lambda n: n.rsplit(".", 1)[0]
    still = [n for n in used if base(n) not in moves and not os.path.exists(P + "moving/" + base(n) + ".webp")]
    tests = [(BAD, "aren't there or are damaged", [n for n in used if not whole(P + n)], "Take them out of the list, or ask Claude to draw them again"),
             (WARN, "have no hue, so the text box can't take their colour", [n for n in used if n not in hues], "Run: python3 ~/.config/ghostty/backgrounds/hues.py"),
             (WARN, "have no effect of their own", [n for n in used if n not in effects and n not in still], "Add a line NAME.png fire to ~/.config/ghostty/backgrounds/effects.txt")]
    if MAC and os.path.isdir(P + "moving"):                 # the moving wallpapers are an extra download: ./install.sh --moving
        tests.append((BAD, "should move, but their moving version is missing or damaged", [n for n in used if base(n) in moves and not whole(P + "moving/" + base(n) + ".webp")], "Run ./install.sh --moving again in the Leet-Terminal folder"))
    for level, words, names, todo in tests:
        if names:
            bad += 1
            yield level, f"{len(names)} wallpapers {words}: {few(sorted(names))}", todo
    if not used:
        yield BAD, "There are no wallpapers in the lists", "Ask Claude to look at ~/.config/ghostty/backgrounds"
    elif not bad:
        yield OK, f"{len(used)} wallpapers are complete; {len(used) - len(still)} move and {len(still)} stand still on purpose", ""
    plist = HOME + "/Library/LaunchAgents/local.leet-picture.plist"      # only where Wave Terminal shows the same picture
    if MAC and os.path.exists(plist):
        try:
            with open(plist, "rb") as f:
                target = plistlib.load(f)["ProgramArguments"]
            there = all(os.path.exists(x) for x in target if x.startswith("/"))
        except Exception:
            there = False
        if not there or run("/bin/launchctl", "print", f"gui/{os.getuid()}/local.leet-picture")[0]:
            yield BAD, "The part that shares the wallpaper with Wave Terminal isn't loaded", f"Run: launchctl bootstrap gui/{os.getuid()} {plist.replace(HOME, '~')}"

def ais(o):
    import base, states
    try:
        base.read_records(states.KEEP, states.valid_mark)
    except OSError as e:
        yield WARN, str(e), "Repair the chat marks to remember which chats you have seen"
    known = (("claude", "Claude"), ("codex", "Codex"), ("gemini", "Gemini"), ("kiro-cli", "Kiro"))
    path = os.environ.get("PATH", "") + ":" + BIN + ":/opt/homebrew/bin:/usr/local/bin"
    have = [(shutil.which(c, path=path), n) for c, n in known if shutil.which(c, path=path)]
    if not have:
        yield BAD, "No AI is installed", "Install Claude Code: claude.com/claude-code"
        return
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda h: (h[1], *run(h[0], "--version", wait=12, env={**os.environ, "PATH": path})), have))
    for n, code, said in got:
        if code:
            yield WARN, f"{n} is installed but doesn't start: {(said.split(chr(10)) or [''])[-1][:120]}", "Start it once by hand, or install it again"
    good = [n for n, code, _ in got if not code]
    if good:
        yield OK, "These AIs start: " + ", ".join(good), ""

def notes(o):
    n = len(glob.glob(HOME + "/Notes/**/*.md", recursive=True))
    if not os.path.isdir(HOME + "/Notes"):
        yield WARN, "You have no notes yet", "The notes button, or: notes new \"A title\" \"some words\""
        return
    if "notes-computers" in read(B + "notes.py") and not read(G + "notes-computers").strip():      # nobody to share them with
        yield OK, f"{n} notes, on this computer only", ""
        return
    f = B + "state/last-sync.txt"
    days = (time.time() - os.path.getmtime(f)) / 86400 if os.path.exists(f) else 99
    now = {re.split(r"\s{2,}", l)[0]: l for l in read(f).split("\n") if l.strip()}     # the newest line of each computer
    rows = [l for l in now.values() if "up to date" not in l]
    if days > 3:
        yield WARN, "Your notes were not copied to the other computers " + (f"for {int(days)} days" if days < 99 else "yet"), "Run: notes sync"
    elif rows:
        yield WARN, "At the last copy of your notes, not all computers took part: " + few(re.split(r"\s{2,}", l)[0] for l in rows), "Turn that computer on and run: notes sync"
    else:
        yield OK, f"{n} notes, the same on all your computers", ""

def journals(o):
    """What brings a chat back after an interruption."""
    files = glob.glob(HOME + "/.local/state/leet-terminal/open/*.json")
    broken = []
    for f in files:
        try:
            json.loads(read(f))
        except ValueError:
            broken.append(os.path.basename(f))
    said = boxed("import os,sys; sys.dont_write_bytecode=True; os.unlink=lambda *a,**k:None; sys.path.insert(0,sys.argv[1]); sys.argv=['recover.py']; import recover; print('@@%d' % len(recover.lost()))", B)
    if "@@" not in said:
        yield BAD, "Going back into a cut off chat doesn't work: " + said.strip().split("\n")[-1][-160:], "Show Claude this line. Your chats are safe: leet resume"
    elif broken:
        yield WARN, f"{len(broken)} records of open chats can't be read", "Harmless: those chats are still under leet resume"
    else:
        n = int(said.rsplit("@@", 1)[1])
        yield OK, "Cut off chats can be recovered" + (f" ({n} waiting: leet recover)" if n else ""), ""

def links(o):
    """The commands' own files: may they run, and do the old names still lead to the new ones?"""
    bad, mended = [], 0
    for n in ["leet", "ai-usage"] + ["leet-closer", "leet-agents", "leet-drop"] * MAC:
        p = BIN + n
        if not os.path.exists(p):
            bad.append((BAD, f"The program {n} isn't there", "Ask Claude to put it back"))
        elif not os.access(p, os.X_OK):
            if o["fix"]:
                os.chmod(p, 0o755)
                mended += 1
            else:
                bad.append((BAD, f"The program {n} may not run", "Run: leet check --fix"))
    for n, f in (("attach", "blocks.py"), ("changes", "blocks.py"), ("computers", "blocks.py"), ("resume", "blocks.py"), ("notes", "notes.py")):
        p = BIN + n
        if os.path.exists(p):
            continue
        if o["fix"]:
            if os.path.islink(p):
                os.unlink(p)
            os.symlink("../share/leet-blocks/" + f, p)
            mended += 1
        else:
            bad.append((BAD, f"The command {n} leads nowhere", "Run: leet check --fix"))
    yield from bad
    if not bad:
        yield OK, "The programs are in place" + (f" ({mended} mended)" if mended else ""), ""

def others(o):
    """Your other computers."""
    import update
    rows, mine = update.computers(), update.version()
    if not rows or o["quick"] or not MAC:
        return
    with ThreadPoolExecutor(len(rows)) as pool:
        got = list(pool.map(lambda r: (r[0], *update.version_of(*r, 14)), rows))
    for name, state, words in got:
        if state == "ok" and words == mine:
            yield OK, f"{name}: reachable, the same version as here", ""
        elif state == "ok":
            yield WARN, f"{name}: reachable, " + ("but with an older version" if words else "but not updated by leet update yet"), f"Run: leet update {name}"
        elif state == "away":
            yield WARN, f"{name}: no answer ({words[-70:]})", "Turn it on, with Tailscale connected" + (" and Termux open (run: sshd)" if name == "phone" else "")
        else:
            yield BAD, f"{name}: {words[-140:]}", "Show Claude this line"

def search(o):
    """Can words said in chats be found again?"""
    import chats, sqlite3
    try:
        sqlite3.connect(":memory:").execute("create virtual table t using fts5(a)")
    except sqlite3.Error:
        yield WARN, "This Python can't search chats (its SQLite lacks FTS5)", "Everything else works without it"
        return
    if not os.path.exists(chats.DB):
        yield OK, "Chat search is ready; it reads your chats the first time you use it", ""
        return
    n = chats.open_().execute("select count(*) from chat").fetchone()[0]
    yield (OK, f"Words can be found in {n} chats", "") if os.stat(chats.DB).st_mode & 0o77 == 0 else (BAD, "Other people on this computer could read the chat index", "Run: leet search test")

def tests(o):
    """The finish check: do the projects you turned it on for still exist?"""
    import finish
    d = finish.read(finish.CHOSEN)
    gone = [p for p in d if not os.path.isdir(p)]
    if gone:
        yield WARN, "The finish check is on for a project that isn't there: " + few(map(os.path.basename, gone)), "Harmless. Take it out of ~/.config/ghostty/finish-checks.json"
    elif d:
        yield OK, "The finish check is on for " + few(map(os.path.basename, d)), ""

CHECKS = (("Layers", layers), ("Search", search), ("Tests", tests), ("Buttons", menu), ("Keys", keys), ("Pages", pages), ("Programs", links), ("Scripts", scripts), ("Linux", linux), ("Ghostty", ghostty), ("Helper", helper), ("Clicks", clicks), ("Paperclip", arrow),
          ("Settings", settings), ("Wallpapers", wallpapers), ("AIs", ais), ("Notes", notes), ("Recover", journals), ("Computers", others))

def check(quick=False, fix=False, tell=lambda name: None):
    """[(heading, [(level, words, what to do)])]"""
    o = dict(quick=quick, fix=fix)
    try:
        o["leet"] = program()
    except Exception as e:
        return [("leet", [(BAD, f"leet itself doesn't start: {type(e).__name__}: {e}", "Put its last good copy back, or show Claude this line")])]
    def one(c):
        try:
            got = list(c[1](o))
        except Exception as e:                             # a check that breaks is told too, not hidden
            t = e.__traceback__
            while t.tb_next:
                t = t.tb_next
            got = [(WARN, f"This could not be tested: {type(e).__name__}: {e} (line {t.tb_lineno})", "Show Claude this line")]
        tell(c[0])
        return c[0], got
    with ThreadPoolExecutor(6) as pool:
        return [r for r in pool.map(one, CHECKS) if r[1]]

def count(got):
    n = [sum(1 for _, rows in got for r in rows if r[0] == level) for level in (BAD, WARN, OK)]
    return n, ("Everything works." if not n[0] + n[1] else f"{n[0]} broken, {n[1]} to look at, {n[2]} fine.")

try:
    from page import Page
    from ui import GREEN, AMBER, DIM, TEXT, BOLD, RED
except Exception:                                          # blocks.py itself is broken: the text version still works
    Page = object

class Check(Page):
    """The same, as a page in a block."""
    title, every = "Is everything working?", 10 ** 9
    def load(self):
        self.start(False)
    def start(self, fix):
        if getattr(self, "busy_now", False):
            return
        self.busy_now, self.got, self.done, self.fixing = True, [], [], fix
        if os.environ.get("LEET_CHECKING"):               # this page is being tested itself
            return
        def work():
            self.got = check(fix=fix, tell=self.done.append)
            self.busy_now = False
        threading.Thread(target=work, daemon=True).start()
    def buttons(self):
        return [] if self.busy_now else [("Test again", "again"), ("Mend what is safe", "fix"), ("Update computers", "update")]
    def lines(self, w):
        import textwrap
        if self.busy_now:
            return [([(f"Testing: {len(self.done)} of {len(CHECKS)} done", AMBER)], None)] + [([("  ✓ ", GREEN), (n, DIM)], None) for n in self.done]
        n, words = count(self.got)
        out = [([(words, RED if n[0] else AMBER if n[1] else GREEN)], None), ([], None)]
        mark = {OK: ("● ", GREEN), WARN: ("▲ ", AMBER), BAD: ("✕ ", RED)}
        rows = sorted(((r, h) for h, rs in self.got for r in rs), key=lambda x: (BAD, WARN, OK).index(x[0][0]))
        for (level, words, todo), head in rows:
            for i, l in enumerate(textwrap.wrap(f"{head}: {words}", max(20, w - 3)) or [""]):
                out.append(([mark[level] if not i else ("  ", TEXT), (l, TEXT if level == OK else BOLD)], None))
            for i, l in enumerate(textwrap.wrap(todo, max(20, w - 5))):
                out.append(([("  → " if not i else "    ", AMBER), (l, DIM)], None))
        return out
    def do(self, a):
        if a == "update":
            self.after = (BIN + "leet update --dry; echo; echo 'To do it: leet update'; exec $SHELL -l", HOME)
        else:
            self.start(a == "fix")

def main(a):
    if [x for x in a if x not in ("--quick", "--fix")]:
        return print(__doc__)
    tty_, t = sys.stdout.isatty(), time.time()
    paint = (lambda c, s: f"\x1b[{c}m{s}\x1b[0m") if tty_ else (lambda c, s: s)
    done = []
    def tell(name):
        done.append(name)
        if tty_:
            print(f"\r\x1b[KTesting… {len(done)} of {len(CHECKS)}", end="", flush=True)
    got = check("--quick" in a, "--fix" in a, tell)
    if tty_:
        print("\r\x1b[K", end="")
    mark = {OK: paint("32", "✓"), WARN: paint("33", "▲"), BAD: paint("31", "✕")}
    for head, rows in got:
        for i, (level, words, todo) in enumerate(rows):
            print(f"{mark[level]} {head if not i else '':<13} {words}")
            if todo:
                print(" " * 16 + paint("2", "→ " + todo))
    n, words = count(got)
    print("\n" + paint("31" if n[0] else "33" if n[1] else "32", words) + f"  ({time.time() - t:.0f} seconds)")
    sys.exit(1 if n[0] else 0)

if __name__ == "__main__":
    main(sys.argv[1:])
