"""Beside Claude, never between you and it: Claude runs this itself (its hooks) when you send a prompt,
when it asks you something, and when it is done. If it fails, Claude goes on as if it wasn't there.

  beside.py              one of those moments; Claude tells which on standard input
  beside.py on | off     put these hooks in Claude's settings, or take them out
  beside.py meter on BACKUP | meter off     likewise for the usage line"""
import json, os, subprocess, sys, time

HOME = os.path.expanduser("~")
SETTINGS = HOME + "/.claude/settings.json"
PY = ("/usr/bin/python3", "python3")
COMMANDS = tuple(p + " ~/.local/share/leet-blocks/beside.py" for p in PY)
METERS = tuple(p + " ~/.local/bin/ai-usage statusline" for p in (*PY, "/data/data/com.termux/files/usr/bin/python3"))
USE = 0 if os.access(PY[0], os.X_OK) else 1
MOMENTS = {"SessionStart": "startup|resume|clear", "UserPromptSubmit": "", "Notification": "permission_prompt|elicitation_dialog", "Stop": "", "StopFailure": ""}

def ours(h):
    return isinstance(h, dict) and h.get("type") == "command" and h.get("command") in COMMANDS

def installed(d=None):
    """How many of the moments Claude tells us about."""
    try:
        if d is None:
            with open(SETTINGS, encoding="utf-8") as f:
                d = json.load(f)
        return 0 if d.get("disableAllHooks") else sum(any(any(map(ours, g.get("hooks", []))) and g.get("matcher", "") == matcher for g in (d.get("hooks") or {}).get(m, [])) for m, matcher in MOMENTS.items())
    except (OSError, ValueError, AttributeError, TypeError):
        return 0

def hook_settings(d, want):
    hooks = d.get("hooks", {})
    if not isinstance(hooks, dict): raise ValueError("hooks must be an object")
    new = {}
    places = tuple(MOMENTS.items()) + (("SessionStart", "startup|resume"),)   # the old startup matcher
    for m, groups in hooks.items():
        kept = []
        if not isinstance(groups, list): raise ValueError(m + " must be a list")
        for g in groups:
            if not isinstance(g, dict) or not isinstance(g.get("hooks", []), list): raise ValueError("invalid hook group in " + m)
            if (m, g.get("matcher", "")) in places:
                before = g.get("hooks", [])
                left = [h for h in before if not ours(h)]   # yours may stand in one group with ours
                if before and not left: continue
                if before != left: g = {**g, "hooks": left}
            kept.append(g)
        if kept or not groups: new[m] = kept
    if want:
        for m, matcher in MOMENTS.items():
            new.setdefault(m, []).append({**({"matcher": matcher} if matcher else {}), "hooks": [{"type": "command", "command": COMMANDS[USE], "timeout": 10}]})
    if new: d["hooks"] = new
    elif hooks: del d["hooks"]

def install(want, meter=False, keep=""):
    """Change just our hooks or usage line. Says what is wrong, or an empty string."""
    from base import locked, replace_file
    at = os.path.realpath(SETTINGS)                        # leave the link pointing to the same place
    try:
        if not want:
            try: os.stat(at)
            except FileNotFoundError: return ""
        with locked(at + ".leet-lock"):
            try:
                with open(at, "rb") as f: words, mode = f.read(), os.fstat(f.fileno()).st_mode
            except FileNotFoundError:
                words, mode = None, 0o600
            old = json.loads(words.decode()) if words and words.strip() else {}
            if not isinstance(old, dict): raise ValueError("settings must be an object")
            new = old.copy()
            if not meter: hook_settings(new, want)
            elif want: new.setdefault("statusLine", {"type": "command", "command": METERS[USE], "refreshInterval": 30})
            elif isinstance(new.get("statusLine"), dict) and new["statusLine"].get("command") in METERS: del new["statusLine"]
            if new != old:
                if words is not None and (keep or not meter):
                    if keep: os.makedirs(keep, exist_ok=True)
                    replace_file(keep + "/claude-settings.json" if keep else at + ".before-leet", words, mode)
                replace_file(at, (json.dumps(new, indent=2, ensure_ascii=False) + "\n").encode(), mode)
    except (OSError, ValueError) as e:
        return f"Claude's settings were left alone: {e}"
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
UNDO_FAILED = "Leet Terminal could not remember your files before this prompt, so leet undo can't take it back. To see why: leet check"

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
    with states.pane(tty, optional=state == "working" and bool(words)) as d:
        if d is None:                                       # a copy too many does no harm, a missing one does
            try:
                p = moments.remember(set_, folder, words)
                if p and p.poll() != 0:
                    SAID["systemMessage"] = UNDO_FAILED if p.returncode is not None else "Leet Terminal could not confirm an undo copy before this prompt."
            except Exception as e:
                from relay import note
                note("undo", e)
                SAID["systemMessage"] = UNDO_FAILED
            return ""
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
            SAID["systemMessage"] = UNDO_FAILED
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
    if sys.argv[1:] == ["meter", "off"] or sys.argv[1:3] == ["meter", "on"] and len(sys.argv) == 4:
        sys.exit(install(sys.argv[2] == "on", True, *sys.argv[3:]) or None)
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
