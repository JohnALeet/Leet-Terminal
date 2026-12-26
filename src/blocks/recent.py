#!/usr/bin/env python3
"""The last chats, with any AI, at the top of a new terminal. Each is a little window that
says what it was for; a click goes back into it, and its × takes it off the list. Called by tools.zsh:

  recent.py COLUMNS ROWS MAPFILE    draws the list; MAPFILE gets "row first-col last-col command"
Settings (wave recent on|off|5..10) are kept in ~/.config/ghostty/wave-settings.
"""
import glob, hashlib, json, os, re, shlex, shutil, sys, time
import blocks
from ui import cut, width, clean, recolor
from themes import FRAME, PROJECT

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
TAIL = 400_000
G, S, D, B, O = "\x1b[1;38;2;110;214;88m", "\x1b[38;2;176;188;176m", "\x1b[38;2;140;152;140m", "\x1b[1;38;2;240;245;238m", "\x1b[0m"
AMBER = "\x1b[38;2;245;196;70m"

# ---- what each AI keeps. Every reader gives (time, AI, title, folder, last prompts, command), newest first.

def usable(folder):
    return bool(folder) and os.path.isdir(folder) and not re.match(r"(/private)?/(tmp|var/folders)/", folder)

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
        known = blocks.chat(p)
        if not known or not usable(known[1]):
            continue
        said = rows_at_end(p, lambda d: words((d.get("message") or {}).get("content")) if d.get("type") == "user" and not d.get("isMeta") else "")
        busy = time.time() - t < 120                       # perhaps still open: go on in a copy, as resume does
        yield t, "Claude", known[0], known[1], said, blocks.chat_command(os.path.basename(p)[:-6], copy=busy)

def kiro(n):
    if not shutil.which("kiro-cli"):
        return
    for t, p in newest(HOME + "/.kiro/sessions/*/sess_*/session.json"):
        try:
            d = json.load(open(p))
        except (OSError, ValueError):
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
        said = [words(m.get("content")) for m in d.get("messages", []) if m.get("type") == "user"]
        if said and usable(folder):
            yield t, "Gemini", said[0], folder, said[-3:], "gemini --resume " + shlex.quote(d["sessionId"])

def sessions(n):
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

# ---- what was it about?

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

def project(folder):
    """The first plain sentence of the project's README or CLAUDE.md, or else what kind of files it holds."""
    if os.path.realpath(folder) == os.path.realpath(HOME):
        return "Your home folder: work on the computer itself, not one project."
    for name in ("README.md", "readme.md", "CLAUDE.md", "AGENTS.md", "README.txt", "README"):
        try:
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
                text = f.read(8000)
        except OSError:
            continue
        text = re.sub(r"\A---\n.*?\n---\n|```.*?```|<!--.*?-->|<[^>]+>", "", text, flags=re.S)
        for part in re.split(r"\n\s*\n", text):
            part = part.strip()
            if not part or re.match(r"[#>|!\[*+-]|\d+\.|={3}", part):
                continue
            part = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", re.sub(r"[*_`]{1,3}", "", part))
            if len(part) > 25:
                return re.sub(r"\s+", " ", part)
    try:
        ends = [os.path.splitext(n)[1][1:].lower() for n in os.listdir(folder) if n[0] != "."]
    except OSError:
        return ""
    kinds = {"py": "Python", "js": "JavaScript", "ts": "TypeScript", "tsx": "TypeScript", "swift": "Swift", "java": "Java", "c": "C", "cpp": "C++", "rs": "Rust", "go": "Go", "html": "web pages", "ipynb": "notebooks", "lean": "Lean proofs", "pdf": "PDFs", "tf": "Terraform", "hs": "Haskell", "scm": "Scheme"}
    have = [kinds[e] for e in sorted(set(ends), key=ends.count, reverse=True) if e in kinds][:2]
    return f"A folder of {' and '.join(have)}." if have else ""

def about(ai, title, folder, id_):
    """What this chat was for, in a sentence or two: never your own prompts."""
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

# ---- drawing

HIDDEN = HOME + "/.cache/wave-blocks/recent-hidden.txt"     # chats you took off the list; the chats themselves stay

def hidden():
    try:
        return set(open(HIDDEN).read().split())
    except OSError:
        return set()

def hide(id_):
    """Take a chat off the list, or with "" put all of them back."""
    os.makedirs(os.path.dirname(HIDDEN), exist_ok=True)
    keep = (hidden() | {id_}) if id_ else set()
    with open(HIDDEN, "w") as f:
        f.write("".join(k + "\n" for k in sorted(keep)))

PINNED = HOME + "/.config/ghostty/recent-pinned.json"       # chats you keep on the list, however old

def pinned():
    try:
        with open(PINNED) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

def pin(ai, title, folder, command, t):
    """Pin a chat, or let it go if it is pinned. Returns whether it is pinned now."""
    all_, id_ = pinned(), ident(command)
    if all_.pop(id_, None) is None:
        all_[id_] = {"ai": ai, "title": title, "folder": folder, "command": command.replace(" --fork-session", ""), "t": t}
    with open(PINNED + ".new", "w") as f:
        json.dump(all_, f, indent=1)
    os.replace(PINNED + ".new", PINNED)
    return id_ in all_

def toggle(id_):
    """The star on a chat in the list."""
    for p in [] if id_ in pinned() else glob.glob(f"{HOME}/.claude/projects/*/{glob.escape(id_)}.jsonl"):
        title, folder = blocks.chat(p) or ("", "")         # a Claude chat: its file is named after it
        return pin("Claude", title, folder, blocks.chat_command(id_), os.path.getmtime(p))
    for r in [(p["t"], p["ai"], p["title"], p["folder"], [], p["command"]) for k, p in pinned().items() if k == id_] or sessions(10):
        if ident(r[5]) == id_:
            return pin(r[1], r[2], r[3], r[5], r[0])

def ident(command):
    return re.sub(r"[^\w-]", "", next((w for w in shlex.split(command)[1:] if re.fullmatch(r"[\w-]*\d[\w-]{6,}", w)), command)[-64:])

def settings():
    try:
        return dict(l.strip().split(" ", 1) for l in open(HOME + "/.config/ghostty/wave-settings") if " " in l.strip() and l[0] != "#")
    except OSError:
        return {}

def count(s):
    try:
        return max(5, min(10, int(s.get("recent-count", 8))))
    except ValueError:
        return 8

def wrap(text, w, lines):
    """Text on at most so many lines; the last one ends in … if there was more."""
    out, line = [], ""
    for word in text.split():
        if line and width(line) + 1 + width(word) > w:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    out.append(line)
    if len(out) > lines:
        out = out[:lines - 1] + [cut(" ".join(out[lines - 1:]), w)]
    return [cut(l, w) for l in out] + [""] * (lines - len(out))

def draw(cols, room, hot):
    """(text, rows used, [(row, first column, last column, command)]). Each chat is a little window.
    hot gets how each part looks under the mouse and without it, for tools.zsh."""
    across = 3 if cols >= 132 else 2 if cols >= 76 else 1
    words_, high = 2, 5
    n = min(count(settings()), max(0, (room - 1) // high) * across)
    off = hidden()
    stars = pinned()
    found = []
    if n > 0 and cols >= 34:
        fresh = sessions(n + len(off) + len(stars))
        found = [next((r for r in fresh if ident(r[5]) == k), (p["t"], p["ai"], p["title"], p["folder"], [], p["command"])) for k, p in stars.items() if os.path.isdir(p["folder"])][:n]
        found += [r for r in fresh if ident(r[5]) not in off and ident(r[5]) not in stars][:n - len(found)]
    if not found:
        return "", 0, []
    each = min(cols // across, 74)
    lines, hits = [f"{B}Go back to{O}  {D}click one to open it   ☆ keeps it here   × takes it off{O}"], []
    for i in range(0, len(found), across):
        five = [""] * high
        for j, (t, ai, title, folder, said, command) in enumerate(found[i:i + across]):
            left, w = j * each, each - 5                     # w: letters that fit inside
            mark = PROJECT[int(hashlib.md5(folder.encode()).hexdigest()[:4], 16) % len(PROJECT)]
            c = "\x1b[38;2;%d;%d;%dm" % mark
            ink = "\x1b[1;38;2;%d;%d;%dm" % tuple(v + (255 - v) // 3 for v in mark)      # the name keeps still
            place = "Home" if folder == HOME else os.path.basename(folder)
            id_ = ident(command)
            star = id_ in stars
            name = cut(clean(place).replace("_", " "), w - 11)
            body = [(B, cut(clean(title), w))] + [(S, l) for l in wrap(about(ai, title, folder, id_), w, words_)]
            def window(lit):
                """Its five rows; under the mouse the frame is thick and says what a click does."""
                a, h, v, b, d, e = "┏━┃┓┗┛" if lit else "╭─│╮╰╯"
                c_ = "\x1b[1;38;2;%d;%d;%dm" % FRAME if lit else c
                foot = cut("▶ click to open" if lit else f"{ai} · {blocks.ago(t)}", w - 2)
                yield f"{c_}{a}{h} {O}{c_ if lit else ink}{name}{O}{c_} " + h * (w - width(name) - 7) + f" {AMBER if star else S}{'★' if star else '☆'}{O}  {S}×{O}{c_} {b}{O} "
                for style, text in body:
                    yield f"{c_}{v}{O} {style}{text}{O}{' ' * (w - width(text))} {c_}{v}{O} "
                yield f"{c_}{d}{h} {G if lit else D}{foot}{O}{c_} " + h * (w - width(foot) - 1) + f"{e}{O} "
            row, group = len(lines), f"c{len(lines)}.{j}"
            for k, text in enumerate(window(False)):
                five[k] += text
                hot.append(f"C {group} {row + k} {left + 1} {text}")
            hot.extend(f"H {group} {row + k} {left + 1} {text}" for k, text in enumerate(window(True)))
            at = left + w - 1                                # the star's column; the × is three further on
            for x, sign, on, does in ((at, "★" if star else "☆", "1;38;2;20;20;20;48;2;245;196;70", "pin"), (at + 3, "×", "1;38;2;255;255;255;48;2;200;50;45", "hide")):
                hits.append((row, x - 1, x + 1, f"wave recent {does} {id_}"))
                cold = f"\x1b[0m {AMBER if star and does == 'pin' else S}{sign}{O} "
                hot += [f"G {row} {x - 1} {x + 1} {group}{does}", f"H {group}{does} {row} {x - 1} \x1b[{on}m {sign} {O}", f"C {group}{does} {row} {x - 1} {cold}"]
            hot += [f"G {row + k} {left + 1} {left + w + 4} {group}" for k in range(high)]
            for k in range(high):
                hits.append((len(lines) + k, left + 1, left + w + 4, f"cd {shlex.quote(folder)} && {command}"))
        lines += five
    return "\n".join(l.rstrip() for l in lines) + "\n", len(lines), hits

def main():
    cols, room, where = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    if settings().get("recent", "on") != "on":
        return
    hot = []
    out, rows, hits = draw(cols, room, hot)
    with open(where, "w") as f:
        f.write(f"{rows}\n" + "".join("%d %d %d %s\n" % h for h in hits))
    with open(where + ".hot", "w") as f:
        f.write("".join(recolor(l) + "\n" for l in hot))
    sys.stdout.write(recolor(out))

if __name__ == "__main__":
    main()
