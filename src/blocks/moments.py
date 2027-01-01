"""What Leet Terminal does at the moments that matter in a chat: you send a prompt, the AI asks you something, it is done.
Two parts come here, never both for one chat: watch.py (the fallback) and beside.py (local Claude)."""
import contextlib, hashlib, os, re, subprocess, time
import base, states

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST = {"review-auto": "off"}                             # the rest is on until you turn it off

def prompt(words):
    words = (words or "").strip()
    return "" if words.startswith("/") and " " not in words else words

def receipt(words):
    return hashlib.sha256(words.encode()).hexdigest() if words else ""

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
        deadline = time.clock_gettime(time.CLOCK_MONOTONIC) + 2 if kind == "prompt" else 0
        p = quietly(base.PY, "-B", HERE + "/snap.py", "_remember", folder, words, kind, str(deadline))
        if deadline:
            with contextlib.suppress(subprocess.TimeoutExpired):
                p.wait(max(0, deadline - time.clock_gettime(time.CLOCK_MONOTONIC)))
        return p

def finished(set_, folder, tty):
    """Clean up old copies. Run the project's tests and open the review if you turned them on."""
    if on(set_, "snapshots"):                              # a chat can stay open for weeks
        quietly(base.PY, "-B", HERE + "/snap.py", "_tidy", folder)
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
