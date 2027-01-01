"""The chats each AI keeps, newest first."""
import glob, json, os, re, shlex, shutil, time
import saved
from base import HOME

TAIL = 400_000

# ---- what each AI keeps. Every reader gives (time, AI, title, folder, last prompts, command), newest first.

def usable(folder):
    return not folder.startswith(HOME + "/.cache/") and bool(folder) and os.path.isdir(folder) and not re.match(r"(/private)?/(tmp|var/folders)/", folder)

def newest(pattern):
    found = []
    for p in glob.glob(pattern):
        try:
            found.append((os.path.getmtime(p), p))
        except OSError:
            pass
    return sorted(found, reverse=True)

def rows_at_end(path, pick):
    """The last things you said. A long answer may fill the end of the file, so look further back if needed."""
    said = []
    for much in (TAIL, 12 * TAIL):
        with open(path, "rb") as f:
            size = f.seek(0, 2)
            f.seek(max(0, size - much))
            for l in f.read().split(b"\n"):
                if b'"user"' in l and len(l) < 200_000:
                    try:
                        said.append(pick(json.loads(l)))
                    except (ValueError, AttributeError):
                        pass
        said = [s for s in said if s and s[0] != "<"]
        if said or size <= much:
            break
    return said[-3:]

def words(content):
    if isinstance(content, list):
        content = " ".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return content.strip() if isinstance(content, str) else ""

def claude(n):
    if not shutil.which("claude"):
        return
    for t, p in newest(HOME + "/.claude/projects/*/*.jsonl"):
        try:
            known = saved.chat(p)
            if not known or not usable(known[1]):
                continue
            said = rows_at_end(p, lambda d: words((d.get("message") or {}).get("content")) if d.get("type") == "user" and not d.get("isMeta") else "")
        except (OSError, ValueError, TypeError, AttributeError):
            continue                                       # a damaged chat: still show the others
        busy = time.time() - t < 120                       # perhaps still open: go on in a copy, as resume does
        yield t, "Claude", known[0], known[1], said, saved.chat_command(os.path.basename(p)[:-6], copy=busy)

def kiro(n):
    if not shutil.which("kiro-cli"):
        return
    for t, p in newest(HOME + "/.kiro/sessions/*/sess_*/session.json"):
        try:
            d = json.load(open(p))
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or not d.get("id"):
            continue
        folder, title = (d.get("workspacePaths") or [""])[0], d.get("title") or ""
        if d.get("parentSessionId") or title.startswith("Subagent") or not usable(folder):
            continue
        try:
            said = rows_at_end(os.path.dirname(p) + "/messages.jsonl", lambda r: words((r.get("payload") or {}).get("content")) if (r.get("payload") or {}).get("type") == "user" else "")
        except OSError:
            continue                                       # nothing was ever said in it
        yield t, "Kiro", title, folder, said, "kiro-cli chat --resume-id " + shlex.quote(d["id"])

def codex(n):
    db = HOME + "/.codex/state_5.sqlite"
    if not shutil.which("codex") or not os.path.exists(db):
        return
    import sqlite3
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=0.3)
    for id_, t, title, folder, first in c.execute("select id, updated_at, title, cwd, first_user_message from threads where archived = 0 order by updated_at desc limit 40"):
        if usable(folder):
            yield t, "Codex", title or first, folder, [first or title], "codex resume " + shlex.quote(id_)

def gemini(n):
    exe = shutil.which("gemini")
    if not exe:
        return
    try:                                                   # going back into a chat came with 0.20
        v = json.load(open(os.path.dirname(os.path.dirname(os.path.realpath(exe))) + "/package.json"))["version"]
        if tuple(map(int, v.split(".")[:2])) < (0, 20):
            return
    except (OSError, ValueError, KeyError):
        return
    for t, p in newest(HOME + "/.gemini/tmp/*/chats/session-*.json"):
        try:
            d, folder = json.load(open(p)), open(os.path.dirname(os.path.dirname(p)) + "/.project_root").read().strip()
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or not d.get("sessionId"):
            continue
        said = [words(m.get("content")) for m in d.get("messages", []) if m.get("type") == "user"]
        if said and usable(folder):
            yield t, "Gemini", said[0], folder, said[-3:], "gemini --resume " + shlex.quote(d["sessionId"])

KNOWN = {}
def sessions(n):
    if n not in KNOWN:                                     # the page asks twice
        KNOWN[n] = read_sessions(n)
    return list(KNOWN[n])

def read_sessions(n):
    found = []
    for reader in (claude, kiro, codex, gemini):
        try:
            for i, row in enumerate(reader(n)):
                found.append(row)
                if i + 1 >= n:
                    break
        except Exception:                                  # one AI changed its files: still show the others
            pass
    found.sort(key=lambda r: r[0], reverse=True)
    last = {}                                              # the latest chat with each AI used in the last two weeks has a place
    for r in found:
        if r[0] > time.time() - 14 * 86400:
            last.setdefault(r[1], r)
    keep = list(last.values())[:n]
    keep += [r for r in found if r not in keep][:n - len(keep)]
    return sorted(keep, key=lambda r: r[0], reverse=True)

def ident(command):
    return re.sub(r"[^\w-]", "", next((w for w in shlex.split(command)[1:] if re.fullmatch(r"[\w-]*\d[\w-]{6,}", w)), command)[-64:])

def count(s):
    try:
        return max(5, min(10, int(s.get("recent-count", 9))))       # three rows of three
    except ValueError:
        return 9

def saved_summary(path):
    """Claude's own words on what a chat was for, written when you left it. The newest one."""
    for much in (TAIL, 12 * TAIL):
        with open(path, "rb") as f:
            size = f.seek(0, 2)
            f.seek(max(0, size - much))
            d = f.read()
        i = d.rfind(b'"subtype":"away_summary"')
        if i >= 0:
            line = d[d.rfind(b"\n", 0, i) + 1:(d.find(b"\n", i) + 1 or len(d) + 1) - 1]
            try:
                return json.loads(line).get("content", "")
            except ValueError:
                return ""
        if size <= much:
            break
    return ""

def about(ai, title, folder, id_):
    """What this chat was for, in a sentence or two: never your own prompts."""
    from projects import project
    from ui import clean
    text = ""
    if ai == "Claude":
        for p in glob.glob(f"{HOME}/.claude/projects/*/{glob.escape(id_)}.jsonl"):
            try:
                text = saved_summary(p)
            except OSError:
                pass
    text = re.sub(r"\s+", " ", clean(text or project(folder))).strip()
    text = re.sub(r"\s*(\(disable recaps.*|Waiting on you.*)$", "", text, flags=re.I)
    return re.sub(r"^We(?:'re| are) (\w)", lambda m: m[1].upper(), text)
