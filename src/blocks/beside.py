"""Beside Claude, never between you and it: Claude runs this itself (its hooks) when you send a prompt,
when it asks you something, and when it is done. If it fails, Claude goes on as if it wasn't there.

  beside.py              one of those moments; Claude tells which on standard input
  beside.py on | off     put these hooks in Claude's settings, or take them out"""
import json, os, shutil, subprocess, sys, time

HOME = os.path.expanduser("~")
SETTINGS = os.path.realpath(HOME + "/.claude/settings.json")
ME = "leet-blocks/beside.py"
COMMANDS = tuple(p + " ~/.local/share/" + ME for p in ("/usr/bin/python3", "python3"))
MOMENTS = {"SessionStart": "startup|resume|clear", "UserPromptSubmit": "", "Notification": "permission_prompt|elicitation_dialog", "Stop": "", "StopFailure": ""}

def ours(group):
    return isinstance(group, dict) and any(isinstance(h, dict) and h.get("command") in COMMANDS for h in group.get("hooks", []))

def installed(d=None):
    """How many of the moments Claude tells us about."""
    try:
        if d is None:
            with open(SETTINGS, encoding="utf-8") as f:
                d = json.load(f)
        return 0 if d.get("disableAllHooks") else sum(any(ours(g) and g.get("matcher", "") == matcher for g in (d.get("hooks") or {}).get(m, [])) for m, matcher in MOMENTS.items())
    except (OSError, ValueError, AttributeError, TypeError):
        return 0

def install(want):
    """Our hooks in Claude's settings, or out of them; everything else there stays. Says what is wrong, or ""."""
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            words = f.read()
        d = json.loads(words) if words.strip() else {}
        if not isinstance(d, dict) or not isinstance(d.get("hooks", {}), dict) or not all(isinstance(g, list) and all(isinstance(v, dict) and isinstance(v.get("hooks", []), list) for v in g) for g in d.get("hooks", {}).values()):
            raise ValueError("it isn't written the way I know")
    except FileNotFoundError:
        if not want:
            return ""
        words, d = "", {}
    except (OSError, ValueError) as e:
        return f"Claude's settings were left alone: {e}"
    others = lambda g: {**g, "hooks": [h for h in g["hooks"] if not ours({"hooks": [h]})]} if ours(g) else g      # yours may stand in one group with ours
    hooks = {m: [o for o in map(others, groups) if o.get("hooks") or o in groups] for m, groups in d.get("hooks", {}).items()}
    hooks = {m: g for m, g in hooks.items() if g or not any(map(ours, d["hooks"][m]))}
    if want:
        command = COMMANDS[0 if os.path.exists("/usr/bin/python3") else 1]
        for m, which in MOMENTS.items():
            hooks.setdefault(m, []).append({**({"matcher": which} if which else {}), "hooks": [{"type": "command", "command": command, "timeout": 10}]})
    new = {**d, "hooks": hooks}
    if not hooks:
        new.pop("hooks")
    if new == d:
        return ""
    try:
        at = os.path.realpath(SETTINGS)                    # it may be a link to where you keep your settings
        os.makedirs(os.path.dirname(at), exist_ok=True)
        for p in (at + ".new", at + ".before-leet"):       # never through a link, into some other file
            os.path.islink(p) and os.unlink(p)
        if words:
            shutil.copy2(at, at + ".before-leet")
        with open(at + ".new", "w", encoding="utf-8") as f:
            f.write(json.dumps(new, indent=2, ensure_ascii=False) + "\n")
        if words:
            shutil.copymode(at, at + ".new")
        os.replace(at + ".new", at)
    except OSError as e:
        return f"Claude's settings could not be changed: {e}"
    return ""

def chat(told):
    """Match the launch record, not just a tty inherited by a new tab or a nested Claude."""
    import states
    child, _, tty = os.environ.get("LEET_CHAT", "").partition(" ")
    if not child.isdecimal() or not tty.startswith("/dev/") or told.get("agent_id") or told.get("agent_type"):
        return
    pid = int(child)
    d = states.read(states.DIR + os.path.basename(tty))
    if d.get("child") != pid or d.get("tty") != tty or d.get("wrap") != os.environ.get("LEET_WRAP", ""):
        return
    c = states.read(f"{HOME}/.claude/sessions/{pid}.json")
    if c.get("kind", "interactive") != "interactive" or c.get("pid", pid) != pid:
        return
    # The hook may have a shell parent and no tty of its own. Never scan the machine's processes.
    parent = os.getppid()
    while parent != pid:
        row = subprocess.run(["ps", "-p", str(parent), "-o", "ppid=,comm="], capture_output=True, text=True, timeout=1).stdout.strip().split(None, 1)
        if len(row) != 2 or os.path.basename(row[1]) not in ("sh", "bash", "zsh", "dash"):
            return
        parent = int(row[0])
    return {**c, "pid": pid, "tty": tty, "wrap": d["wrap"]}

SAID = {}                                                  # what Claude is told to do: ring the terminal, show you a line

def moment(told):
    import base, moments, states
    what = told.get("hook_event_name")
    c = chat(told) if what in MOMENTS else None
    if not c:
        return ""
    set_, tty, wrap = base.settings(), c["tty"], c["wrap"]
    folder = told.get("cwd") or c.get("cwd") or os.getcwd()
    name, topic = moments.project(folder), c.get("name") or ""
    words, bell, now = moments.prompt(told.get("prompt")), "", time.time()
    state = {"SessionStart": "", "UserPromptSubmit": "working", "Notification": "waiting"}.get(what, "done")
    with states.pane(tty) as d:
        if d.get("child") != c["pid"] or not d.get("hook") and what not in ("SessionStart", "UserPromptSubmit"):
            return ""
        first = not d.get("hook")
        d.update(hook=True, id=told.get("session_id") or c.get("sessionId", ""))
        copied = False
        if what == "SessionStart" and not first:
            d.pop("copied", None)
        if state == "working" and words and d.get("copied"):
            pending, receipt = d["copied"], moments.receipt(words)
            # Return may precede SessionStart. Only a receipt for these words pays for this prompt.
            if receipt in pending:
                copied = True
                d["copied"] = pending[pending.index(receipt) + 1:]
        if state == "working" and not words:
            return ""
        was, since = d.get("state"), d.get("t", 0)
        if state == "waiting":
            request = c.get("statusUpdatedAt") or told.get("message", "")
            if was == state and d.get("request") == request:
                return ""
            d["request"] = request
        quick = state == "done" and was == "working" and now - since < 8
        focused = wrap and d.get("focused", True)
        d.update(project=name, topic=topic, folder=folder, state=state, t=now, seen=bool(state == "working" or focused or quick))
        if what == "SessionStart":
            start = not first or not d.get("started")
            d["started"] = True
        elif state == "working" and wrap:
            d.update(asked=words[:20000], prompt=d.get("prompt", 0) + 1, submitted=now)
        elif state in ("waiting", "done") and not focused and not quick and (wrap or state == "done"):
            bell = moments.alert(set_, "Claude", name, topic, state)
        if wrap and bell:
            d["bell"] = bell                                # let this one through the relay's filter
    if what == "SessionStart" and start:
        moments.remember(set_, folder, "When you started Claude", "start")
    if state == "working" and not copied:
        moments.remember(set_, folder, words)
    if state == "done":
        moments.finished(set_, folder, tty)
        if undo_failed(since):
            SAID["systemMessage"] = "Leet Terminal could not remember your files before this prompt, so leet undo can't take it back. To see why: leet check"
        if not wrap and not quick and sys.platform == "darwin" and os.environ.get("TERM_PROGRAM") == "ghostty":
            moments.quietly(sys.executable, os.path.realpath(__file__), "seen", tty)
    return bell

def undo_failed(since):
    """Did a snapshot fail in this turn? moments.py leaves a line about it."""
    from relay import FAULTS
    try:
        with open(FAULTS) as f:
            last = [l for l in f.read().splitlines() if "\tundo\t" in l][-1:]
    except OSError:
        return False
    return bool(last) and since > 0 and last[0][:16] >= time.strftime("%Y-%m-%d %H:%M", time.localtime(since))

def seen(tty):
    """Is this the terminal you are looking at? Then its answer doesn't have to call you."""
    import states
    ask = 'if application id "com.mitchellh.ghostty" is frontmost then tell application id "com.mitchellh.ghostty" to return tty of focused terminal of selected tab of front window'
    r = subprocess.run(["/usr/bin/osascript", "-e", ask], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8)
    if r.stdout.decode().strip() == tty:
        states.see(ttys=[tty])

def main():
    if sys.argv[1:] in (["on"], ["off"]):
        sys.exit(install(sys.argv[1] == "on") or None)
    if sys.argv[1:2] == ["seen"]:
        return seen(sys.argv[2])
    try:
        SAID["terminalSequence"] = moment(json.load(sys.stdin))
    except Exception:                                      # Claude must never notice
        return
    say = {k: v for k, v in SAID.items() if v}
    if say:
        print(json.dumps(say))

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
