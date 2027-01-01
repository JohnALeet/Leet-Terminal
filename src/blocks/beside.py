"""Beside Claude, never between you and it: in simple mode Claude runs this itself (its hooks) when you send a prompt,
when it asks you something, and when it is done. If it fails, Claude goes on as if it wasn't there.

  beside.py              one of those moments; Claude tells which on standard input
  beside.py on | off     put these hooks in Claude's settings, or take them out: leet toggle simple does it"""
import json, os, shutil, subprocess, sys, time

HOME = os.path.expanduser("~")
SETTINGS = os.path.realpath(HOME + "/.claude/settings.json")
ME = "leet-blocks/beside.py"
MOMENTS = {"SessionStart": "startup|resume", "UserPromptSubmit": "", "Notification": "permission_prompt|elicitation_dialog", "Stop": "", "StopFailure": ""}

def ours(group):
    return any(ME in str(h.get("command", "")) for h in group.get("hooks", []) if isinstance(h, dict)) if isinstance(group, dict) else False

def installed(d=None):
    """How many of the moments Claude tells us about."""
    try:
        d = d or json.load(open(SETTINGS))
        return sum(any(map(ours, (d.get("hooks") or {}).get(m) or [])) for m in MOMENTS)
    except (OSError, ValueError, AttributeError, TypeError):
        return 0

def install(want):
    """Our hooks in Claude's settings, or out of them; everything else there stays. Says what is wrong, or ""."""
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            words = f.read()
        d = json.loads(words) if words.strip() else {}
        if not isinstance(d, dict) or not isinstance(d.get("hooks", {}), dict) or not all(isinstance(g, list) for g in d.get("hooks", {}).values()):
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
        py = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else "python3"
        for m, which in MOMENTS.items():
            hooks.setdefault(m, []).append({**({"matcher": which} if which else {}), "hooks": [{"type": "command", "command": f"{py} ~/.local/share/{ME}", "timeout": 10}]})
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

def chat():
    """The chat that called us: what Claude keeps about it, and its terminal. None if it has none, or if extras.py looks after it."""
    rows = subprocess.run(["ps", "-axo", "pid=,ppid=,tty=,command="], stdout=subprocess.PIPE, timeout=5).stdout.decode("utf-8", "replace")
    ps = {f[0]: f[1:] for f in (l.split(None, 3) for l in rows.splitlines()) if len(f) == 4}
    pid = str(os.getppid())
    while pid in ps and pid not in ("0", "1"):
        up, tty, _ = ps[pid]
        try:
            with open(f"{HOME}/.claude/sessions/{pid}.json") as f:
                c = {**json.load(f), "tty": "/dev/" + tty}
        except (OSError, ValueError):                      # a shell between Claude and us
            pid = up
            continue
        looked_after = "leet-blocks/wrap.py" in ps.get(up, ["", "", ""])[2]
        return None if looked_after or "?" in tty or c.get("kind", "interactive") != "interactive" else c

SAID = {}                                                  # what Claude is told to do: ring the terminal, show you a line

def moment(told):
    import base, moments, states
    c = chat()
    if not c:
        return ""
    what, set_, tty, folder = told.get("hook_event_name"), base.settings(), c["tty"], c.get("cwd") or told.get("cwd") or os.getcwd()
    if what == "SessionStart":
        moments.remember(set_, folder, "When you started Claude", "start")
        return ""
    words = (told.get("prompt") or "").strip()
    if what == "UserPromptSubmit" and (not words or words[0] == "/" and " " not in words):
        return ""
    was = states.read(states.DIR + os.path.basename(tty))
    state = {"UserPromptSubmit": "working", "Notification": "waiting"}.get(what, "done")
    name, topic = moments.project(folder), c.get("name") or ""
    quick = state == "done" and was.get("state") == "working" and time.time() - was.get("t", 0) < 8      # you are still looking at it
    states.save(tty, pid=c["pid"], app="Claude", project=name, topic=topic, folder=folder, state=state, t=time.time(), seen=state == "working" or quick)
    if state == "working":
        moments.remember(set_, folder, words)
    if state != "done":                                    # when it asks you something, Claude sends an alert of its own
        return ""
    moments.finished(set_, folder, tty)
    if undo_failed(was.get("t", 0)):
        SAID["systemMessage"] = ("Leet Terminal could not remember your files before this prompt, so leet undo can't take it back. To see why: leet check")
    if quick:
        return ""
    if sys.platform == "darwin":
        moments.quietly(sys.executable, os.path.realpath(__file__), "seen", tty)
    return moments.alert(set_, "Claude", name, topic, state)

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
