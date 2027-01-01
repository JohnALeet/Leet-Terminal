"""Chats that were cut off, and how to go back into them.
wrap.py keeps a small journal for each open chat, with any AI: the folder, the last prompt, and the words you had
typed but not sent. A chat that ends normally removes its journal, so what is left was cut off: a crash, a closed
window, a restart. For chats with Claude that ran without wrap.py, the chat's own file says if it stopped halfway.
  leet recover          the list          leet recover ID    go back into it here          leet recover all    each in a tab"""
import glob, json, os, re, shlex, sys, time
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
HOME = os.path.expanduser("~")
DIR = HOME + "/.local/state/leet-terminal/open/"
OFF = HOME + "/.local/state/leet-terminal/recovered.json"      # {id: when you went back into it, or took it off}
DAYS = 7

def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (ProcessLookupError, ValueError, TypeError):
        return False
    except PermissionError:
        return True

def write(path, d):
    try:
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        fd = os.open(path + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)      # it holds your words: for you alone
        with os.fdopen(fd, "w") as f:
            json.dump(d, f)
        os.replace(path + ".new", path)
    except OSError:
        pass

def done(pid):
    try:
        os.unlink(f"{DIR}{pid}.json")
    except OSError:
        pass

def off():
    try:
        return json.load(open(OFF))
    except (OSError, ValueError):
        return {}

def dismiss(id_):
    write(OFF, {**{k: t for k, t in off().items() if t > time.time() - 30 * 86400}, id_: time.time()})
    for p in glob.glob(DIR + "*.json"):
        try:
            d = json.load(open(p))
            if key(d) == id_ and not alive(d.get("pid")):
                os.unlink(p)
        except (OSError, ValueError):
            pass

def key(d):
    return d.get("id") or f"p{d.get('pid')}"

def halfway(path):
    """Did this chat with Claude stop in the middle of an answer?"""
    from recent_sessions import words
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 300000))
            rows = f.read().split(b"\n")
    except OSError:
        return False
    for l in reversed(rows):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if not isinstance(d, dict) or d.get("type") not in ("user", "assistant") or d.get("isSidechain") or d.get("isMeta"):
            continue
        m = d.get("message") or {}
        if d["type"] == "assistant":
            c = m.get("content")
            return m.get("stop_reason") == "tool_use" or isinstance(c, list) and bool(c) and c[-1].get("type") == "tool_use"
        text = words(m.get("content")) or json.dumps(m.get("content"))[:400]
        return not re.search(r"interrupted by user|<local-command|<command-name>", text)
    return False

def claudes():
    """Which chats with Claude are open now."""
    ids = set()
    for p in glob.glob(HOME + "/.claude/sessions/*.json"):
        try:
            d = json.load(open(p))
        except (OSError, ValueError):
            continue
        if alive(d.get("pid")):
            ids.add(d.get("sessionId"))
    return ids

def lost(rows=None):
    """[{id, app, title, folder, asked, draft, t, command}]: what was cut off, newest first."""
    from recent_sessions import ident, sessions
    rows = sessions(12) if rows is None else rows
    now, gone, open_, found = time.time(), off(), claudes(), {}
    busy = set()                                            # (app, folder) of the chats that are open
    journals = []
    for p in glob.glob(DIR + "*.json"):
        try:
            d = json.load(open(p))
        except (OSError, ValueError):
            continue
        if alive(d.get("pid")):
            busy.add((d.get("app"), d.get("folder")))
            open_.add(d.get("id"))
        elif now - d.get("t", 0) > DAYS * 86400:
            os.unlink(p)
        else:
            journals.append(d)
    for d in journals:
        if d.get("closed") and d.get("state") not in ("working", "waiting") and not d.get("draft"):
            continue                                       # you closed the window when nothing was going on
        if not d.get("asked") and not d.get("draft"):
            continue
        row = next((r for r in rows if d.get("id") and ident(r[5]) == d["id"]), None) or (None if d.get("id") else next((r for r in rows if r[1] == d.get("app") and r[3] == d.get("folder") and r[0] >= d.get("started", 0) - 5), None))
        if row and not d.get("id"):
            d["id"] = ident(row[5])
        d["title"] = row[2] if row else d.get("asked") or d.get("draft")
        d["command"] = plain(row[5]) if row else d.get("command", "")
        if d.get("folder") and os.path.isdir(d["folder"]) and d["command"]:
            found[key(d)] = d
    for t, ai, title, folder, said, command in rows:
        id_ = ident(command)
        if ai == "Claude" and id_ not in found and id_ not in open_ and now - t < DAYS * 86400:
            path = next(iter(glob.glob(f"{HOME}/.claude/projects/*/{glob.escape(id_)}.jsonl")), "")
            if path and now - t > 20 and halfway(path):
                found[id_] = dict(id=id_, app=ai, title=title, folder=folder, asked=said[-1] if said else "", draft="", t=t, command=plain(command))
    return sorted((d for k, d in found.items() if k not in open_ and d.get("t", 0) > gone.get(k, 0)), key=lambda d: -d.get("t", 0))

def plain(command):
    """The chat itself, not a copy of it: nobody else has it open."""
    return re.sub(r" --fork-session\b", "", command)

def words_for(d):
    """What waits in the text box when you are back. It is not sent."""
    if d.get("draft"):
        return d["draft"]
    return "We were cut off. First check what was finished and what was left halfway. Do not repeat what is already done. Then go on with my last request."

def back(d):
    """The command that opens it, with your words ready in the text box."""
    p = f"{HOME}/.local/state/leet-terminal/draft-{re.sub(r'[^A-Za-z0-9-]', '', key(d))}"
    write(p, words_for(d))
    return f"cd {shlex.quote(d['folder'])} && LEET_DRAFT={shlex.quote(p)} /usr/bin/python3 {shlex.quote(HOME + '/.local/share/leet-blocks/wrap.py')} {d['command']}"

def main(a):
    rows = lost()
    what = a[0] if a else ""
    if what == "off" and a[1:]:
        return dismiss(a[1])
    if what == "go" and not rows:                          # leet continue: nothing was cut off, so the last chat that isn't open
        import programs
        from recent_sessions import ident, sessions
        open_ = claudes()
        r = next((r for r in sessions(150) if r[5] and ident(r[5]) not in open_), None)
        if r:
            print(f"Back in: {r[2][:60]}", flush=True)
            programs.become(r[5], r[3])
    if not rows:
        return print("Nothing was cut off. Your chats are under: leet resume")
    if what in ("all", "tabs"):
        import programs
        for d in rows if what == "all" else [r for r in rows if key(r) in a[1:]]:
            c = back(d)
            if not programs.tab(c, d["folder"]):
                return print("This terminal has no tabs of its own. Go back into one with: leet recover " + key(d))
            dismiss(key(d))
        return print(f"Opened {len(rows)} in tabs. Your words wait in each text box; press Return to send them.")
    d = rows[0] if what in ("last", "1", "go") else next((r for r in rows if key(r).startswith(what)), None) if what else None
    if d:
        c = back(d)
        dismiss(key(d))
        os.chdir(d["folder"])
        os.execv("/bin/sh", ["sh", "-c", c])
    for d in rows:
        print(f"  {key(d)[:8]}  {d['app']:<7} {os.path.basename(d['folder'])}: {' '.join((d.get('asked') or d.get('title') or '').split())[:70]}" + ("   + words you had not sent" if d.get("draft") else ""))
    print("\n  leet recover last     go back into the newest here\n  leet recover all      each in its own tab")

if __name__ == "__main__":
    main(sys.argv[1:])
