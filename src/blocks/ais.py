"""The AIs that Leet knows, and what was said in a chat with one."""
import glob, json
from base import HOME

AIS = [("claude", "Claude", "Anthropic", "claude"), ("kiro-cli", "Kiro", "Amazon", "kiro-cli chat"), ("gemini", "Gemini", "Google", "gemini -i"), ("codex", "Codex", "OpenAI", "codex"), ("qwen", "Qwen", "", "qwen")]

def talk(ai, id_):
    """Everything said in a chat: [(you?, words)]"""
    import recent
    said = []
    if ai == "Claude":
        paths, pick = glob.glob(f"{HOME}/.claude/projects/*/{glob.escape(id_)}.jsonl"), lambda d: (d.get("type"), (d.get("message") or {}).get("content")) if not d.get("isMeta") and not d.get("isSidechain") else (None, None)
    elif ai == "Kiro":
        paths, pick = glob.glob(f"{HOME}/.kiro/sessions/*/{glob.escape(id_)}/messages.jsonl") + glob.glob(f"{HOME}/.kiro/sessions/*/sess_{glob.escape(id_)}/messages.jsonl"), lambda d: ((d.get("payload") or {}).get("type"), (d.get("payload") or {}).get("content")) if (d.get("payload") or {}).get("operationType") != "Reasoning" else (None, None)
    elif ai == "Gemini":
        for p in glob.glob(HOME + "/.gemini/tmp/*/chats/session-*.json"):
            try:
                d = json.load(open(p))
            except (OSError, ValueError):
                continue
            if d.get("sessionId") == id_:
                return [(m.get("type") == "user", recent.words(m.get("content"))) for m in d.get("messages", []) if m.get("type") in ("user", "gemini") and recent.words(m.get("content"))]
        return []
    elif ai == "Codex":
        paths, pick = glob.glob(f"{HOME}/.codex/sessions/**/*{glob.escape(id_)}.jsonl", recursive=True), lambda d: (d["payload"].get("role"), [{"type": "text", "text": p.get("text", "")} for p in d["payload"].get("content") or [] if isinstance(p, dict)]) if d.get("type") == "response_item" and d["payload"].get("type") == "message" else (None, None)
    else:
        return []
    for l in open(paths[0], encoding="utf-8", errors="replace") if paths else []:
        try:
            who, content = pick(json.loads(l))
        except (ValueError, AttributeError, KeyError, TypeError):
            continue
        text = recent.words(content) if who in ("user", "assistant") else ""
        if text and not text.startswith("<"):
            said.append((who == "user", text))
    return said
