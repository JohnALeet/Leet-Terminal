"""The chats that Claude keeps on this computer: what one is about, and the command that goes on with it."""
import glob, json, os, shlex, sys
from base import HOME
from programs import tab

def chat_command(id_, copy=False):
    return "claude --resume " + shlex.quote(id_) + " --fork-session" * copy

def this_chat(id_):
    """leet chat, typed inside Claude as ! leet chat: a copy of that chat in a new tab."""
    id_ = id_ or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    found = glob.glob(HOME + f"/.claude/projects/*/{glob.escape(id_)}.jsonl") if id_ else []
    if id_ and not found:                                  # Claude saves a chat only after its first message
        sys.exit("This chat has nothing to copy yet. Send Claude a message first, then type:  ! leet chat")
    if not found:
        sys.exit("Type this inside a Claude chat:  ! leet chat")
    folder = (chat(found[0]) or ("", os.getcwd()))[1]
    command = chat_command(id_, copy=True)
    if tab(command, folder):
        print("A copy of this chat is open in a new tab. The two go on separately from here.")
    else:
        print(f"This terminal has no tabs I can open. In a new one, type:\n  cd {shlex.quote(folder)} && {command}")

def chat(path):
    """(title, folder it ran in) of a saved Claude chat, from its start and end only."""
    name = folder = first = ""
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        f.seek(0)
        head = f.read(300_000)
        f.seek(max(0, size - 400_000))
        tail = f.read()
    for l in head.split(b"\n"):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        if d.get("entrypoint", "cli") not in ("cli", "claude-vscode", "claude-desktop"):   # started by a program
            return None
        folder = folder or d.get("cwd", "")
        c = d["message"].get("content") if d.get("type") == "user" and not d.get("isMeta") and isinstance(d.get("message"), dict) else None
        c = next((p.get("text") for p in c if isinstance(p, dict) and p.get("type") == "text"), "") if isinstance(c, list) else c
        if isinstance(c, str) and c and not first and c[0] != "<":
            first = c.strip().split("\n")[0]
    for kind in (b'"customTitle":', b'"aiTitle":'):         # the last one is the newest
        i = max(tail.rfind(kind), -1)
        text = tail if i >= 0 else head
        i = text.rfind(kind)
        if i >= 0:
            try:
                name = json.JSONDecoder().raw_decode(text[i + len(kind):].decode("utf-8", "ignore").lstrip())[0]
                break
            except ValueError:
                pass
    return (name or first, folder) if (name or first) and folder else None
