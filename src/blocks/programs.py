"""Other programs: run one and read its answer, become one, or open one in a new tab."""
import os, re, shlex, subprocess, sys
from base import HOME

BIN = HOME + "/.local/bin/"
WRAP = "python3 " + HOME + "/.local/share/leet-blocks/wrap.py "

def ghostty_app():
    """Ghostty.app and Leet Terminal.app have one id, and with both running 'application id' may ask the one with no
    windows. The copy that holds this terminal, or the most terminals; "" while only one runs. As in leet."""
    try:
        rows = [r for r in (l.split(None, 3) for l in subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,tty=,comm="], capture_output=True,
                text=True, timeout=3).stdout.splitlines()) if len(r) == 4]
        mine = os.environ.get("LEET_TTY") or (os.ttyname(0) if os.isatty(0) else "")
    except (OSError, subprocess.SubprocessError):
        return ""
    apps = {r[0]: r[3][:-len("/Contents/MacOS/ghostty")] for r in rows if r[3].endswith(".app/Contents/MacOS/ghostty")}
    if len(apps) < 2:
        return ""
    held = {p: ["/dev/" + r[2] for r in rows if r[1] == p] for p in apps}
    best = max(apps, key=lambda p: (mine in held[p], len(held[p])))
    return apps[best] if held[best] else ""

def out(*args, cwd=None, wait=20):
    """(worked, what it printed)"""
    if args and args[0] == "/usr/bin/osascript" and any('application id "com.mitchellh.ghostty"' in a for a in args):
        app = ghostty_app()
        if app:
            args = tuple(a.replace('application id "com.mitchellh.ghostty"', 'application "' + app.replace('"', '') + '"') for a in args)
    try:
        r = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=wait,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"})
        return r.returncode == 0, r.stdout.decode("utf-8", "replace").rstrip("\n")
    except subprocess.TimeoutExpired:
        return False, "It took too long and was stopped."
    except OSError as e:
        return False, str(e)

def become(command, folder=None):
    """Hand the block over to a command, run by a login shell so its tools are found."""
    if folder:
        os.chdir(folder)
    if sys.platform == "darwin":
        os.execv("/bin/zsh", ["zsh", "-lic", command])
    os.execvp("bash", ["bash", "-ic", wrapped(command)])

def wrapped(command):
    """For bash: an AI runs inside wrap.py, as attach.zsh does it on a Mac. Once: where .bashrc has a function for it, that one."""
    m = re.match(r"(?:\w+=\S* +)*(claude|kiro-cli|gemini|codex|aider|opencode|goose|copilot|cursor-agent|qwen)(?![^\s;&|])", command)
    if not m or sys.platform == "darwin" or "com.termux" in os.environ.get("PREFIX", ""):
        return command
    return f"declare -F {m[1]} >/dev/null || function {m[1]} {{ {WRAP}{m[1]} \"$@\"; }}; {command}"

def tab(command, folder, blocks=""):
    """Run a command in a new tab, with these blocks beside it. False where this terminal has no tabs of its own."""
    if os.environ.get("SSH_CONNECTION"):
        return False
    if sys.platform == "darwin" and os.environ.get("TERM_PROGRAM") == "ghostty":
        # With the widget bar, if new tabs have it; a normal shell once the program ends.
        more = f"; leet _blocks {blocks}" if blocks else ""
        inner = f"( {{ leet _solo 2>/dev/null && leet _start{more} }} <$TTY >/dev/null 2>&1 & ); {command}; exec /bin/zsh -l"
        return out("/usr/bin/osascript", "-e", """on run argv
            tell application id "com.mitchellh.ghostty"
              set cfg to new surface configuration
              set command of cfg to item 1 of argv
              set initial working directory of cfg to item 2 of argv
              if (count of windows) is 0 then
                new window with configuration cfg
              else
                new tab in front window with configuration cfg
              end if
            end tell
          end run""", "/bin/zsh -lic " + shlex.quote(inner), folder)[0]
    if os.environ.get("TMUX") and "/leet," in os.environ["TMUX"]:
        more = f'( {shlex.quote(BIN + "leet")} _blocks {blocks} <"$(tty)" >/dev/null 2>&1 & ); ' if blocks else ""      # the bar comes from a tmux hook
        return out("tmux", "-L", "leet", "new-window", "-c", folder, "exec bash -ic " + shlex.quote(more + wrapped(command) + "; exec bash"))[0]
    return False
