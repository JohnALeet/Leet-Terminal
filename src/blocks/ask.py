"""One short question to whichever AI is on this computer. The choice is in settings (Helper AI)."""
import os, re, shutil, subprocess, sys

HELPERS = [("claude", "Claude", ["claude", "-p", "--model", "haiku", "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence"], True),
           ("gemini", "Gemini", ["gemini", "-p"], False),
           ("codex", "Codex", ["codex", "exec", "--skip-git-repo-check", "--sandbox", "read-only"], False),
           ("kiro-cli", "Kiro", ["kiro-cli", "chat", "--no-interactive", "--trust-tools="], False),
           ("qwen", "Qwen", ["qwen"], True)]

def have():
    return [h for h in HELPERS if shutil.which(h[0])]

def helper(prefer=""):
    """The AI you chose, or the one you are working with, or the first there is."""
    try:
        s = re.search(r"(?m)^helper (\S+)", open(os.path.expanduser("~/.config/ghostty/leet-settings")).read())
        chosen = s[1] if s else ""
    except OSError:
        chosen = ""
    all_ = have()
    return next((h for want in (chosen, prefer) for h in all_ if want and want in (h[0], h[1])), all_[0] if all_ else None)

def small(prompt, prefer="", wait=90):
    """Its answer, or "" if none came."""
    h = helper(prefer)
    if not h:
        return ""
    folder = os.path.expanduser("~/.cache/leet-blocks/ask")  # an empty folder: it has nothing to look into
    os.makedirs(folder, exist_ok=True)
    try:
        p = subprocess.run(h[2] + ([] if h[3] else [prompt]), input=prompt if h[3] else None, stdin=None if h[3] else subprocess.DEVNULL, capture_output=True, text=True, timeout=wait, cwd=folder)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    said = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|[\x00-\x08\x0b-\x1f\x7f]", "", p.stdout if p.returncode == 0 else "")
    return re.sub(r"(?m)^> ", "", said).strip()
