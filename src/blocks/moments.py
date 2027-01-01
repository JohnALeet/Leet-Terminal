"""What Leet Terminal does at the moments that matter in a chat: you send a prompt, the AI asks you something, it is done.
Two parts come here, never both for one chat: extras.py (normal mode, any AI) and beside.py (simple mode, Claude)."""
import contextlib, os, re, subprocess, sys
import base, states

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST = {"review-auto": "off"}                             # the rest is on until you turn it off

def on(set_, name):
    return set_.get(name, FIRST.get(name, "on")) == "on"

def quietly(*command, **env):
    """Start something that nobody waits for."""
    return subprocess.Popen(command, env={**os.environ, **env}, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def project(folder):
    """The name of the project a folder is in."""
    p = folder
    while p not in ("/", base.HOME, ""):
        if os.path.exists(p + "/.git"):
            return os.path.basename(p)
        p = os.path.dirname(p)
    return "Home" if folder == base.HOME else os.path.basename(folder) or "/"

def remember(set_, folder, words, kind="prompt"):
    """The project's files as they are now, so that you can undo what comes next. The program that does it ends with 1 if it could not.
    Your prompt waits until they are remembered, for the AI may change one at once; but never longer than two seconds."""
    if on(set_, "snapshots"):
        code = """import sys; sys.path.insert(0, sys.argv[1]); sys.dont_write_bytecode = True
import relay, snap
try: snap.root(sys.argv[2]) and snap.Snap(sys.argv[2]).take(sys.argv[3], sys.argv[4])
except Exception as e: relay.note("undo", e); sys.exit(1)"""
        p = quietly(base.PY, "-c", code, HERE, folder, words, kind)
        if kind == "prompt":
            with contextlib.suppress(subprocess.TimeoutExpired):
                p.wait(2)
        return p

def finished(set_, folder, tty):
    """The project's tests, and the review, if you turned them on."""
    quietly(base.PY, HERE + "/finish.py", "_after", folder)
    if on(set_, "review-auto"):
        quietly(base.HOME + "/.local/bin/leet", "review", "--if-changed", LEET_TTY=tty)

def alert(set_, app, name, topic, state):
    """The code for a notification of the terminal's own."""
    if not on(set_, "alerts"):
        return ""
    says = "needs an answer from you" if state == "waiting" else "has finished" if app == "Claude" else "has finished, or asks you something"
    clean = lambda s: re.sub(r"[\x00-\x1f\x7f;]+", " ", s)
    return f"\x1b]777;notify;{clean(name)};{app} {says}{': ' + clean(topic) if topic else ''}\x07"
