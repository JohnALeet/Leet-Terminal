"""The block that a page was opened from: which terminal it is, in which folder, and leet commands for it."""
import os, subprocess, sys
from programs import BIN, out

def leet(*a):
    """Run a leet command for the block this one was opened from."""
    env = {**os.environ}
    t = target_tty()
    if t:
        env["LEET_TTY"] = t
    p = subprocess.run([BIN + "leet", *a], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return (p.stdout or p.stderr).strip()

def later(*a):
    """The same, a moment after this block has closed."""
    env = {**os.environ, **({"LEET_TTY": target_tty()} if target_tty() else {})}
    subprocess.Popen(["/bin/sh", "-c", 'sleep 0.5; exec "$@"', "sh", BIN + "leet", *a], env=env, start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

_target = []

def target_tty():
    if not _target:
        t, id_ = "", sys.argv[2] if len(sys.argv) > 2 else ""
        if id_ and sys.platform == "darwin":
            ok, t = out("/usr/bin/osascript", "-e", """on run argv
              tell application id "com.mitchellh.ghostty"
                repeat with x in terminals
                  if (id of x) is (item 1 of argv) then return tty of x
                end repeat
              end tell
              return ""
            end run""", id_)
            t = t if ok else ""
        elif id_:
            ok, t = out("tmux", "-L", "leet", "display-message", "-p", "-t", id_, "#{pane_tty}")
            t = t if ok else ""
        _target.append(t if t.startswith("/dev/") else "")
    return _target[0]

def folder_now():
    """The folder of the AI in the block this one was opened from, or else this one's."""
    tty = target_tty()
    if tty:
        import states
        for record in states.all_():
            if record.get("tty") == tty and os.path.isdir(record.get("folder", "")):
                return record["folder"]
    if len(sys.argv) > 2 and sys.platform == "darwin":
        ok, at = out("/usr/bin/osascript", "-e", 'on run argv\ntell application id "com.mitchellh.ghostty"\nrepeat with x in terminals\n'
                     'if (id of x) is (item 1 of argv) then return working directory of x\nend repeat\nend tell\nreturn ""\nend run', sys.argv[2])
        if ok and os.path.isdir(at.strip()):
            return at.strip()
    return os.getcwd()
