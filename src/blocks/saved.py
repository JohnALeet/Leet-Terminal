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
    folder = first = ""
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        f.seek(0)
        head = f.read(300_000)
        f.seek(max(0, size - 400_000))
        tail = f.read()
    for line in head.split(b"\n"):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict):
            continue
        if entry.get("entrypoint", "cli") not in ("cli", "claude-vscode", "claude-desktop"):   # started by a program
            return None
        folder = folder or entry.get("cwd", "")
        message = entry.get("message")
        if first or entry.get("type") != "user" or entry.get("isMeta") or not isinstance(message, dict):
            continue
        content = message.get("content")
        if isinstance(content, list):
            content = next((part.get("text") for part in content if isinstance(part, dict) and part.get("type") == "text"), "")
        if isinstance(content, str) and content and content[0] != "<":
            first = content.strip().split("\n")[0]
    if not folder:
        return None
    for key in (b'"customTitle":', b'"aiTitle":'):
        for chunk in (tail, head):
            end = len(chunk)
            while (start := chunk.rfind(key, 0, end)) >= 0:
                value = chunk[start + len(key):end].decode("utf-8", "ignore").lstrip()
                try:
                    title = json.JSONDecoder().raw_decode(value)[0] or first
                except ValueError:
                    end = start                            # the last title may still be coming in
                    continue
                return (title, folder) if title else None
    return (first, folder) if first else None
