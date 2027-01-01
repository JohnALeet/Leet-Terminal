#!/usr/bin/env python3
"""Runs a program in this terminal, with the extras of Leet Terminal around it: the paperclip, select all,
undo, recovery, alerts, names on tabs, and files dropped into a program on another computer.

  wrap.py COMMAND ...                 a program on this computer
  wrap.py --to NAME COMMAND ...       run COMMAND unchanged in remote mode for NAME
  wrap.py --ssh HOST COMMAND ...      any other computer

relay.py passes the keys on. extras.py runs the text box and watch.py follows the chat. In simple mode (leet toggle simple), and with
NO_WRAP=1 before the command, the program runs by itself with nothing in between.
"""
import os, sys

def simple():
    try:
        with open(os.path.expanduser("~/.config/ghostty/leet-settings"), encoding="utf-8") as f:
            on = False
            for line in f:
                pair = line.strip().split(None, 1)
                if len(pair) == 2 and pair[0] == "simple":
                    on = pair[1] == "on"
            return on
    except (OSError, ValueError):
        return False

def inside():
    """Is this terminal already the inner one of another wrap.py? A new tab may inherit the mark, but not that terminal."""
    pid, _, at = os.environ.get("LEET_WRAP", "").partition(" ")
    try:
        return bool(at) and at == os.ttyname(0) and os.kill(int(pid), 0) is None
    except (OSError, ValueError):
        return False

def main():
    a, to, host = sys.argv[1:], "", ""
    if a[:1] == ["--to"] and a[1:]:
        to, a = a[1], a[2:]
    elif a[:1] == ["--ssh"] and a[1:]:
        host, a = a[1], a[2:]
    if not a or a[0] in ("--to", "--ssh"):
        sys.exit(__doc__.strip())
    terminal = sys.stdin.isatty() and sys.stdout.isatty() and not os.environ.get("NO_WRAP") and not inside()
    os.environ.pop("LEET_CHAT", None)                       # a new pane may inherit the old pane's environment
    outer = os.ttyname(0) if terminal and not to and not host and os.path.basename(a[0]) == "claude" else ""
    def launch(wrap=""):
        if outer:
            try:
                import states
                states.launch(outer, wrap)
            except Exception:                              # damaged hooks must not prevent the chat starting
                pass
    if terminal and not simple():
        try:
            from relay import Relay
        except Exception:                                  # our file is damaged: the program runs by itself
            Relay = None
        if Relay:
            sys.exit(Relay(a, to, host).run(launch))
    if outer:
        os.environ.pop("LEET_WRAP", None)
        launch()
    try:
        os.execvp(a[0], a)
    except OSError as e:
        sys.exit(f"{a[0]}: {e.strerror}")

if __name__ == "__main__":
    main()
