"""AIs at work in the background: an AI or a script gave them one job, and they end when it is done. They have no text box,
so you can't type to them. This finds them and says what is known; agents.py shows them under the chat that started them."""
import glob, json, os, re, subprocess
from base import HOME

# (the AI, its program, how you tell that it got one job)
ONE_JOB = [("Kiro", "kiro-cli", r" --no-interactive\b"), ("Codex", "codex", r" exec\b"), ("Gemini", "gemini", r" (-p|--prompt)\b"), ("Qwen", "qwen", r" (-p|--prompt)\b"), ("Aider", "aider", r" (-m|--message)\b"),
           ("OpenCode", "opencode", r" run\b"), ("Goose", "goose", r" run\b"), ("Copilot", "copilot", r" (-p|--prompt)\b"), ("Cursor", "cursor-agent", r" (-p|--print)\b")]

def which(command):
    """The AI that this command gives one job, or ""."""
    start = r"(?:\S*/)?(?:(?:node|bun|python[\d.]*) (?:-\S+ )*)?(?:\S*/)?"
    return next((ai for ai, name, job in ONE_JOB if re.match(start + re.escape(name) + r"(?:\.js)? ", command) and re.search(job, command[:300])), "")

def kiro(pid):
    """{chat, folder, title, model} of the Kiro chat in this process. Kiro keeps a note of it while the chat is open."""
    for p in glob.glob(HOME + "/.kiro/session-leases/*.lease"):
        try:
            with open(p) as f:
                note = json.load(f)
            if pid not in (note.get("pid"), note.get("parentPid")):
                continue
            chat = os.path.basename(p)[:-6]
            with open(glob.glob(f"{HOME}/.kiro/sessions/*/{glob.escape(chat)}/session.json")[0]) as f:
                d = json.load(f)
            return dict(chat=chat, folder=(d.get("workspacePaths") or [""])[0], title=d.get("title") or "", model=d.get("modelId") or "")
        except (OSError, ValueError, IndexError, AttributeError):
            continue
    return {}

def folder(pid):
    try:
        said = subprocess.run(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return next((l[1:] for l in said.splitlines() if l[:1] == "n"), "")

def find(ps, chats):
    """[{pid, ai, parent, chat, folder, title, model}]. ps: {pid: (parent, terminal, command)}; chats: {pid: id} of the chats you have open."""
    jobs, out = {pid: ai for pid, (_, _, command) in ps.items() for ai in [which(command)] if ai}, []
    for pid, ai in sorted(jobs.items()):
        up, seen = ps[pid][0], {pid}
        while up in ps and up not in chats and up not in jobs and up not in seen:
            seen.add(up)
            up = ps[up][0]
        if up in jobs:                                     # the same one: a program that starts itself again
            continue
        d = {**dict(chat="", folder="", title="", model=""), **(kiro(pid) if ai == "Kiro" else {})}
        d["folder"] = d["folder"] or folder(pid)
        if (d["folder"] + "/").startswith(HOME + "/.cache/"):      # Leet's own short questions (ask.py)
            continue
        model = re.search(r" (?:--model|-m)[ =](\S+)", ps[pid][2][:300]) if ai != "Aider" else None
        out.append(dict(d, pid=pid, ai=ai, parent=chats.get(up, ""), model=d["model"] or (model[1] if model else "")))
    return out
