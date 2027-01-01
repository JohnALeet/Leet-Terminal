#!/usr/bin/env python3
"""The finish check: when an AI says it is done, the project's own tests run, and its card says pass or fail.

  leet tests                 what is set for this project, and the last result
  leet tests on [COMMAND]    run this each time an AI finishes here after changing files; without COMMAND, the suggested one
  leet tests off             stop doing that
  leet tests run             run them now

Nothing runs until you turn it on for a project. The tests are the project's own programs, and an AI may have
changed them: turn it on only where you let the AI run things anyway. It stops after 10 minutes and rests in fast mode."""
import contextlib, fcntl, functools, hashlib, json, os, re, shlex, signal, subprocess, sys, time

HOME = os.path.expanduser("~")
CHOSEN = HOME + "/.config/ghostty/finish-checks.json"      # {project: the command you agreed to}
KEEP = HOME + "/.local/state/leet-terminal/checks/"
LONG = 600

def read(p):
    try:
        with open(p) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}

def write(p, d):
    os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
    new = f"{p}.{os.getpid()}"
    with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(d, f, indent=1)
    os.replace(new, p)

@functools.lru_cache(None)
def place(folder):
    """(the folder to test in, the project it counts as): a second copy of a project uses the first one's choice."""
    import recent, snap
    top = snap.root(folder)
    return (top, recent.home_of(top)) if top else (None, None)

def suggest(top):
    """The test command this project seems to have, or ""."""
    def text(n):
        try:
            with open(os.path.join(top, n), encoding="utf-8", errors="replace") as f:
                return f.read(300_000)
        except OSError:
            return ""
    if re.search(r"(?m)^test\s*:(?!=)", text("Makefile") or text("makefile")):
        return "make test"
    with contextlib.suppress(ValueError, AttributeError):
        t = json.loads(text("package.json") or "{}").get("scripts", {}).get("test", "")
        if t and "no test specified" not in t:
            return "npm test"
    here = lambda *n: any(os.path.exists(os.path.join(top, x)) for x in n)
    if here("Cargo.toml"): return "cargo test"
    if here("go.mod"): return "go test ./..."
    if here("Package.swift"): return "swift test"
    if here("pytest.ini", "conftest.py", "tests/conftest.py") or "[tool.pytest" in text("pyproject.toml"):
        return "python3 -m pytest -q"
    for d in ("tests", "test"):
        with contextlib.suppress(OSError):
            if any(re.fullmatch(r"test_.*\.py|.*_test\.py", n) for n in os.listdir(os.path.join(top, d))):
                return "python3 -m pytest -q"
    return ""

def lacks(command, top):
    """What is missing to run these tests, or ""."""
    return missing(command, top, int(time.time() / 20))    # a page asks again and again

@functools.lru_cache(64)
def missing(command, top, _):
    m = re.search(r"(\S*python[\d.]*) -m pytest", command)
    with contextlib.suppress(OSError):
        # Not in the project's folder: a pytest.py there would run, and you have only looked
        if not m or not subprocess.run([os.path.join(top, m[1]) if "/" in m[1] else m[1], "-c", "import pytest"], cwd="/", stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            return ""
        return "pytest is not installed, so these tests can't run. Install it (Ubuntu, Debian, Kali: sudo apt install python3-pytest), or say how to run them:  leet tests on COMMAND"
    return ""

def chosen(project):
    return read(CHOSEN).get(project, "")

def choose(project, command):
    d = read(CHOSEN)
    if command:
        d[project] = command
    else:
        d.pop(project, None)
    write(CHOSEN, d)

def file(top):
    return KEEP + hashlib.sha1(top.encode()).hexdigest()[:16] + ".json"

def result(folder):
    """The last result in this folder: dict(state, t, took, command, tail) or {}. state: running, pass, fail, long."""
    top, _ = place(folder)
    d = read(file(top)) if top else {}
    if d.get("state") == "running":
        try:
            os.kill(d["pid"], 0)
        except (OSError, KeyError):
            return {}                                      # it was cut off
    return d

def says(d):
    """In a few words."""
    if not d:
        return ""
    from ui import ago
    took = f" in {d['took']} s" if d.get("took", 0) >= 1 else ""
    return {"running": "Its tests are running…", "pass": f"✓ Tests pass{took} · {ago(d['t'])}", "fail": f"✗ Tests fail · {ago(d['t'])}",
            "long": "✗ The tests took over 10 minutes and were stopped", "lacks": "The tests can't run: pytest is not installed"}.get(d.get("state"), "")

def run(folder, show=False):
    """Run the project's tests. One at a time in a folder; its result is kept for the cards."""
    top, project = place(folder)
    command = chosen(project) if top else ""
    if not command:
        return {}
    os.makedirs(KEEP, mode=0o700, exist_ok=True)
    with open(file(top) + ".lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return result(folder)
        t = time.time()
        write(file(top), dict(state="running", t=t, pid=os.getpid(), command=command))
        shell = os.environ.get("SHELL") or "/bin/bash"
        log = file(top)[:-5] + ".log"
        with open(os.open(log, os.O_RDWR | os.O_CREAT | os.O_TRUNC, 0o600), "w+b") as f:
            p = subprocess.Popen(["nice", "-n", "10", shell, "-lc", command], cwd=top, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=True,
                                 env={**{k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "LEET_", "TMUX"))}, "CI": "1"})
            try:
                code = p.wait(LONG)
                state = "pass" if code == 0 else "fail"
            except BaseException as e:
                with contextlib.suppress(OSError):
                    os.killpg(p.pid, signal.SIGKILL)
                p.wait()
                code, state = -1, "long"
                if not isinstance(e, subprocess.TimeoutExpired):
                    os.unlink(file(top))
                    raise
            size = f.seek(0, 2); f.seek(max(0, size - 6000))
            tail = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", f.read().decode("utf-8", "replace")).replace("\r", "\n")[-4000:]
        d = dict(state=state, code=code, t=time.time(), took=round(time.time() - t), command=command, tail=tail.strip())
        write(file(top), d)
        return d

def after(folder):
    """An AI has finished here: test, if you turned it on and something is different from the last test."""
    import recent, snap
    if recent.settings().get("fast-now") == "on":
        return
    top, project = place(folder)
    if not top or not chosen(project):
        return
    s = snap.Snap(top)
    before = next((x for x in s.list() if x[3] in ("prompt", "start")), None)
    if before and not s.changed(before[0]):
        return
    if lacks(chosen(project), top):                        # that is no failed test
        return write(file(top), dict(state="lacks", t=time.time(), command=chosen(project)))
    if not before and not subprocess.run(["git", "-C", top, "status", "--porcelain"], capture_output=True).stdout.strip():
        return
    run(folder)

def options(folder):
    """What an agent's page can offer: [(label, what, more)]"""
    top, project = place(folder)
    if not top:
        return []
    have, d = chosen(project), result(folder)
    out = []
    if d.get("state") in ("fail", "long"):
        out.append(("Fix the failing tests", "say", f"The tests fail ({d['command']}). Find the cause, fix the code and not the test unless the test is wrong, and run them again. The end of their output: " + " ".join(d.get("tail", "").split())[-900:]))
    if have:
        return out + [("Run the tests now", "tests", "run"), ("Stop testing by itself", "tests", "off")]
    s = suggest(top)
    s = "" if s and lacks(s, top) else s
    return out + ([(f"Test each time it finishes: {s}", "tests", s)] if s else [])

def do(folder, what):
    """One of those."""
    top, project = place(folder)
    if what == "off":
        choose(project, "")
        return "The tests no longer run by themselves here"
    no = lacks(chosen(project) if what == "run" else what, top)
    if no:
        return no
    if what != "run":
        choose(project, what)
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "_run", top], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return "The tests are running" if what == "run" else f"From now on {what} runs each time an AI finishes here. The first time is now"

def main(a):
    if a[:1] in (["_after"], ["_run"]) and not a[1:]:
        sys.exit("Which folder?")
    if a[:1] == ["_after"]:
        with contextlib.suppress(OSError):
            after(a[1])
        return
    if a[:1] == ["_run"]:
        run(a[1])
        return
    top, project = place(os.getcwd())
    if a[:1] in (["-h"], ["--help"], ["help"]):
        return print(__doc__)
    if not top:
        sys.exit("Go into a project's folder first.")
    name, have = os.path.basename(project), chosen(project)
    if a[:1] == ["on"]:
        command = " ".join(a[1:]) or suggest(top)
        if not command:
            sys.exit("I see no tests here. Say how to run them:  leet tests on COMMAND")
        if lacks(command, top):
            sys.exit(lacks(command, top))
        choose(project, command)
        print(f"Each time an AI finishes in {name} after changing files, this runs:  {command}\nStop it with:  leet tests off")
    elif a[:1] == ["off"]:
        choose(project, "")
        print(f"The tests of {name} no longer run by themselves.")
    elif a[:1] == ["run"]:
        if not have:
            sys.exit("First say which tests:  leet tests on" + (f"    (that would run: {suggest(top)})" if suggest(top) else " COMMAND"))
        if lacks(have, top):
            sys.exit(lacks(have, top))
        print(f"Running {have} …", flush=True)
        d = run(top)
        print("\n".join(d.get("tail", "").split("\n")[-25:]) + f"\n\n{says(d)}")
        sys.exit(d.get("state") != "pass")
    else:
        s = suggest(top)
        print(f"{name}: " + (f"{have} runs each time an AI finishes." if have else f"off. Turn it on with:  leet tests on    (runs {s})" if s else "no tests found. If there are some:  leet tests on COMMAND"))
        d = result(top)
        if d:
            print(says(d))

if __name__ == "__main__":
    main(sys.argv[1:])
