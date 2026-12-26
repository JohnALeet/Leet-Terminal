#!/usr/bin/env python3
"""The AI agents at work on this computer, whichever AI they are: what each is for, what it is
doing, whether it needs you, and ways to direct it.

  agents.py                    a list
  agents.py json               the same for other programs (the floating panel reads this)
  agents.py open ID            go to its terminal
  agents.py tell ID WORDS      type a message to it and send it
  agents.py stop ID            press Esc there: it stops what it is doing, the chat stays
Claude tells most: its state, and each helper it started. Of other AIs only what they save is known."""
import glob, json, os, re, subprocess, sys, time
HOME = os.path.expanduser("~")
CLAUDE = HOME + "/.claude"
WORK, WAIT, DONE, REST = "working", "needs you", "finished", "resting"

def run(*a, wait=8):
    try:
        return subprocess.run(a, capture_output=True, text=True, timeout=wait).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""

def processes():
    """{pid: (parent, terminal, command)}"""
    found = {}
    for l in run("ps", "-axo", "pid=,ppid=,tty=,command=").splitlines():
        p = l.split(None, 3)
        if len(p) == 4 and p[0].isdigit():
            found[int(p[0])] = (int(p[1]), p[2] if p[2] not in ("??", "?") else "", p[3])
    return found

def end_of(path, much=200_000):
    try:
        with open(path, "rb") as f:
            size = f.seek(0, 2)
            f.seek(max(0, size - much))
            lines = f.read().split(b"\n")
        return lines[1 if size > much else 0:]
    except OSError:
        return []

def tidy(s, n=220):
    s = re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", re.sub(r"[*_`#]{1,3}", "", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n - 1] + "…"

def last_steps(path):
    """(what it does now, its last words, the model, files it changed, has it ended its turn?)"""
    now = words = model = ""
    files, ended = [], False
    for l in end_of(path):
        if b'"assistant"' not in l and b'"user"' not in l:
            continue
        try:
            d = json.loads(l)
        except ValueError:
            continue
        m = d.get("message") or {}
        if d.get("type") == "user":
            ended = False
        if d.get("type") != "assistant":
            continue
        model = m.get("model") or model
        ended = m.get("stop_reason") == "end_turn"
        for c in m.get("content") or []:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "text" and c.get("text", "").strip():
                words = c["text"]
            elif c.get("type") == "tool_use":
                i = c.get("input") or {}
                file = i.get("file_path") or i.get("notebook_path")
                if c.get("name") in ("Edit", "Write", "NotebookEdit") and file and file not in files:
                    files.append(file)
                now = i.get("description") or (f"{c.get('name')} {os.path.basename(file)}" if file else i.get("query") or i.get("pattern") or c.get("name", ""))
    return tidy(now), tidy(words, 600), model, files, ended

def name_of(model):
    m = re.match(r"claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?!\d)", model or "")
    return f"{m[1].capitalize()} {m[2]}{'.' + m[3] if m[3] else ''}" if m else model or ""

def claude(ps):
    for f in glob.glob(CLAUDE + "/sessions/*.json"):
        try:
            s = json.load(open(f))
            pid, id_, folder = s["pid"], s["sessionId"], s.get("cwd", "")
        except (OSError, ValueError, KeyError):
            continue
        if pid not in ps or s.get("kind", "interactive") != "interactive":
            continue
        path = next(iter(glob.glob(f"{CLAUDE}/projects/*/{glob.escape(id_)}.jsonl")), "")
        now, words, model, files, ended = last_steps(path) if path else ("", "", "", [], True)
        st = s.get("status")
        state = WORK if st == "busy" else WAIT if st == "waiting" else REST
        seen = max(s.get("statusUpdatedAt", 0) / 1000, os.path.getmtime(path) if path else 0)
        yield dict(id=id_, ai="Claude Code", kind="chat", model=name_of(model), name=tidy(s.get("name") or "New chat", 80), folder=folder, tty=ps[pid][1], pid=pid,
                   state=state, doing=now if state == WORK else "A command is still running in the background" if st == "shell" else "", said=words, review=tidy(s.get("waitingFor", "")) if state == WAIT else "", files=files, time=seen, parent="")
        for meta in glob.glob(f"{path[:-6]}/subagents/agent-*.meta.json") if path else []:
            log = meta[:-10] + ".jsonl"
            try:
                m, t = json.load(open(meta)), os.path.getmtime(log)
            except (OSError, ValueError):
                continue
            if time.time() - t > 86400:
                continue
            now, words, model, files, ended = last_steps(log)
            quiet = time.time() - t
            state = DONE if ended and quiet > 5 else WORK if quiet < 900 else REST
            yield dict(id=os.path.basename(meta)[6:-10], ai="Claude Code", kind="helper", model=name_of(model or m.get("model")), name=tidy(m.get("description") or m.get("agentType"), 80), folder=folder,
                       tty=ps[pid][1], pid=pid, state=state, doing=now if state == WORK else "", said=words, review="Read its report" if state == DONE and quiet < 3600 else "", files=files, time=t, parent=id_)

OTHERS = [("Kiro", r"(?:^|/)kiro-cli(?: |$)"), ("Codex", r"(?:^|/)codex(?: |$)(?!.*(?:app-server|features\.))"), ("Gemini", r"(?:^|/)gemini(?: |$)"), ("Aider", r"(?:^|/)aider(?: |$)"),
          ("OpenCode", r"(?:^|/)opencode(?: |$)"), ("Qwen", r"(?:^|/)qwen(?: |$)|ollama run"), ("Goose", r"(?:^|/)goose(?: |$)")]
def others(ps):
    """Any other AI with a terminal of its own. Busy is judged by whether it is using the processor."""
    seen = set()
    for pid, (parent, tty, command) in sorted(ps.items()):
        if not tty or tty in seen or "wrap.py" in command:
            continue
        ai = next((n for n, r in OTHERS if re.search(r, command[:300])), None)
        if not ai:
            continue
        seen.add(tty)
        folder = ""
        for l in run("lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn", wait=3).splitlines():
            folder = l[1:] if l[:1] == "n" else folder
        family = [str(pid)] + [str(k) for k, v in ps.items() if v[0] == pid]
        load = sum(float(x) for x in run("ps", "-o", "%cpu=", "-p", ",".join(family)).split() or [0])
        name, said, t = "", "", time.time()
        if ai == "Kiro":
            try:
                import recent
                r = next((r for r in recent.kiro(3) if r[3] == folder), None)
                if r:
                    t, name, said = r[0], r[2], ""
            except Exception:
                pass
        model = re.search(r"--model[ =](\S+)", command)
        yield dict(id=f"{ai.lower()}-{pid}", ai=ai, kind="chat", model=model[1] if model else "", name=tidy(name or f"{ai} in {os.path.basename(folder) or 'a terminal'}", 80), folder=folder, tty=tty, pid=pid,
                   state=WORK if load > 8 else REST, doing="", said=said, review="", files=[], time=t, parent="")

def agents():
    ps = processes()
    all_ = list(claude(ps)) + list(others(ps))
    order = {WAIT: 0, WORK: 1, DONE: 2, REST: 3}
    chats = sorted((a for a in all_ if not a["parent"]), key=lambda a: (min([order[a["state"]]] + [order[h["state"]] for h in all_ if h["parent"] == a["id"]]), -a["time"]))
    out = []
    for c in chats:
        out += [c] + sorted((h for h in all_ if h["parent"] == c["id"]), key=lambda h: (order[h["state"]], -h["time"]))
    return out

def find(id_):
    a = next((a for a in agents() if a["id"] == id_), None)
    if not a:
        raise OSError("It has stopped")
    return a

FIND = """tell application "Ghostty"
  repeat with x in terminals
    if (tty of x) is (item 1 of argv) then
      %s
      return "ok"
    end if
  end repeat
end tell
return "no"
"""
def ghostty(tty, does, *more):
    if sys.platform != "darwin":
        return False
    return run("/usr/bin/osascript", "-e", "on run argv\n" + FIND % does + "end run", "/dev/" + tty, *more).strip() == "ok"

def tmux_pane(tty):
    return next((l.split()[0] for l in run("tmux", "-L", "wave", "list-panes", "-a", "-F", "#{pane_id} #{pane_tty}").splitlines() if l.split()[1:] == ["/dev/" + tty]), None)

ELSEWHERE = "Its terminal is not in Ghostty, so go there yourself"
def show(a):
    if ghostty(a["tty"], "focus x"):
        run("/usr/bin/open", "-a", "Ghostty")
        return "Opened"
    pane = tmux_pane(a["tty"])
    if pane:
        run("tmux", "-L", "wave", "select-window", "-t", pane); run("tmux", "-L", "wave", "select-pane", "-t", pane)
        return "Opened"
    return ELSEWHERE

def tell(a, words):
    """Type it in the agent's own terminal. A helper is reached through the chat that started it."""
    words = re.sub(r"[\x00-\x1f\x7f]+", " ", words).strip()
    if not words:
        return "Nothing to send"
    if a["parent"]:
        words = f'Pass this on to your helper "{a["name"]}" ({a["id"]}): {words}'
    if ghostty(a["tty"], "input text (item 2 of argv) to x\n      delay 0.3\n      send key \"enter\" to x", words):
        return "Sent"
    pane = tmux_pane(a["tty"])
    if pane:
        run("tmux", "-L", "wave", "send-keys", "-t", pane, "-l", words); time.sleep(0.3); run("tmux", "-L", "wave", "send-keys", "-t", pane, "Enter")
        return "Sent"
    return ELSEWHERE

def stop(a):
    if a["parent"]:
        return tell({**a, "parent": ""}, f'Stop your helper "{a["name"]}" ({a["id"]}) now.')
    if ghostty(a["tty"], 'send key "escape" to x'):
        return "Asked it to stop"
    pane = tmux_pane(a["tty"])
    return (run("tmux", "-L", "wave", "send-keys", "-t", pane, "Escape"), "Asked it to stop")[1] if pane else ELSEWHERE

def main():
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    sys.dont_write_bytecode = True
    a = sys.argv[1:]
    if a[:1] == ["json"]:
        print(json.dumps(agents()))
    elif len(a) > 1 and a[0] in ("open", "tell", "stop"):
        try:
            who = find(a[1])
            print({"open": show, "stop": stop}[a[0]](who) if a[0] != "tell" else tell(who, " ".join(a[2:])))
        except OSError as e:
            sys.exit(str(e))
    else:
        for x in agents():
            print(f"{'  ' if x['parent'] else ''}{x['state']:<10} {x['name']}  ({x['ai']}{', ' + x['model'] if x['model'] else ''})  {x['doing'] or x['review']}")

if __name__ == "__main__":
    main()
