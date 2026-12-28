#!/usr/bin/env python3
"""The last chats, with any AI, at the top of a new terminal. Each is a little window that
says what it was for; a click goes back into it, and its × takes it off the list. Called by tools.zsh:

  recent.py COLUMNS ROWS MAPFILE    draws the list; MAPFILE gets "row first-col last-col command"
Settings (leet recent on|off|5..10) are kept in ~/.config/ghostty/leet-settings.
"""
import contextlib, glob, hashlib, json, os, re, shlex, shutil, sys, time
import blocks
from ui import cut, width, clean, recolor
from themes import FRAME, HOT, PROJECT

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
TAIL = 400_000
G, S, D, B, O = "\x1b[1;38;2;110;214;88m", "\x1b[38;2;176;188;176m", "\x1b[38;2;140;152;140m", "\x1b[1;38;2;240;245;238m", "\x1b[0m"
AMBER = "\x1b[38;2;245;196;70m"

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

# ---- projects: every folder you work in, and the last chat in each

ROOTS = ("Projects", "Developer", "Code", "code", "src", "repos", "Documents/GitHub", "Documents/Projects")
def home_of(folder):
    """The project a folder belongs to: the top of its repository, and for a second copy (a worktree) the first one."""
    at = os.path.realpath(folder)
    while at not in ("/", os.path.realpath(HOME)):
        g = os.path.join(at, ".git")
        if os.path.isfile(g):
            try:
                m = re.match(r"gitdir: (.+)/\.git/worktrees/", open(g).read())
            except OSError:
                m = None
            return m[1] if m and os.path.isdir(m[1]) else at
        if os.path.isdir(g) or os.path.basename(os.path.dirname(at)) in ("Projects", "Developer", "Code", "repos"):
            return at
        at = os.path.dirname(at)
    return os.path.realpath(folder)

def scan():
    """Every project on this computer, whether or not an AI has been in it."""
    found = {}
    for r in ROOTS:
        try:
            for e in os.scandir(os.path.join(HOME, r)):
                if e.is_dir() and e.name[0] != "." and usable(e.path):
                    found.setdefault(home_of(e.path))
        except OSError:
            pass
    try:
        for e in os.scandir(HOME):                         # repositories kept right in the home folder
            if e.is_dir() and e.name[0] != "." and os.path.isdir(e.path + "/.git"):
                found.setdefault(os.path.realpath(e.path))
    except OSError:
        pass
    return [f for f in found if not f.endswith((".bak", ".old", "-backup"))]

def touched(folder):
    """When something last happened in it."""
    t = 0
    for n in ("", "/.git/HEAD", "/.git/index", "/.git/logs/HEAD"):
        try:
            t = max(t, os.path.getmtime(folder + n))
        except OSError:
            pass
    return t

def pid(folder):
    return "project-" + hashlib.md5(folder.encode()).hexdigest()[:10]

def starter(folder):
    """A project without a chat: a click starts one."""
    ai = next((c for c in ("claude", "kiro-cli", "codex", "gemini") if shutil.which(c)), "")
    return ai or "tools"

CHATS = {}                                                 # {folder: how many chats}, for the foot of a project's card
def by_project(rows):
    """One row for each project: its newest chat, or none yet. Newest first."""
    out = {}
    for r in rows:
        k = home_of(r[3])
        CHATS[k] = CHATS.get(k, 0) + 1
        out.setdefault(k, r)
    for f in scan():
        out.setdefault(f, (touched(f), "", "No AI chat here yet", f, [], starter(f)))
    return sorted(out.items(), key=lambda kv: (kv[1][1] == "", -kv[1][0]))

def here():
    """The project this terminal was opened in; "" for the home folder and for a folder of projects."""
    f = os.path.realpath(os.getcwd())
    if f == os.path.realpath(HOME) or not usable(f) or f in [os.path.realpath(os.path.join(HOME, r)) for r in ROOTS] or not f.startswith(os.path.realpath(HOME) + "/"):
        return ""
    return home_of(f)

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

HIDDEN = HOME + "/.cache/leet-blocks/recent-hidden.txt"     # chats you took off the list; the chats themselves stay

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

def pin(ai, title, folder, command, t, id_=""):
    """Pin a chat, or let it go if it is pinned. Returns whether it is pinned now."""
    all_, id_ = pinned(), id_ or ident(command)
    if all_.pop(id_, None) is None:
        all_[id_] = {"ai": ai, "title": title, "folder": folder, "command": command.replace(" --fork-session", ""), "t": t}
    with open(PINNED + ".new", "w") as f:
        json.dump(all_, f, indent=1)
    os.replace(PINNED + ".new", PINNED)
    return id_ in all_

def toggle(id_):
    """The star on a chat in the list."""
    if id_.startswith("project-"):
        if id_ in pinned():
            all_ = pinned(); del all_[id_]
            json.dump(all_, open(PINNED, "w"), indent=1)
            return False
        r = next((r for k, r in by_project(sessions(150)) if pid(k) == id_), None)
        return bool(r) and pin(r[1], r[2], r[3], r[5], r[0], id_)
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
        return dict(l.strip().split(" ", 1) for l in open(HOME + "/.config/ghostty/leet-settings") if " " in l.strip() and l[0] != "#")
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

def tested(folder):
    """ · ✓ tests, for a project where the finish check is on."""
    if not folder:
        return ""
    import finish
    return {"pass": " · ✓ tests", "fail": " · ✗ tests", "long": " · ✗ tests"}.get(finish.read(finish.file(os.path.realpath(folder))).get("state"), "")

PLACE, TOTAL, FOLDERS = [""], [0], {}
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
        place = here()
        all_ = sessions(150)
        fresh = [r for r in all_ if home_of(r[3]) == place] if place else []
        PLACE[0] = place if fresh else ""
        if not fresh:                                      # every project, each with its newest chat
            groups = [(k, r) for k, r in by_project(all_) if pid(k) not in off]
            fresh = [r for _, r in groups]
            FOLDERS.update({id(r): k for k, r in groups})
            TOTAL[0] = len(groups)
        else:
            stars = {k: p for k, p in stars.items() if home_of(p["folder"]) == place}
            TOTAL[0] = len(fresh)
        found = [next((r for r in fresh if k in (ident(r[5]), pid(FOLDERS.get(id(r), "")))), (p["t"], p["ai"], p["title"], p["folder"], [], p["command"])) for k, p in stars.items() if os.path.isdir(p["folder"])][:n]
        rest = [r for r in fresh if ident(r[5]) not in off]
        newest_ = rest[0] if rest and settings().get("last-first", "on") == "on" else None      # what you worked on last is always top left
        if newest_:
            found = [newest_] + [r for r in found if ident(r[5]) != ident(newest_[5])][:n - 1]
        found += [r for r in rest if ident(r[5]) not in stars and r is not newest_ and not any(r is x for x in found)][:n - len(found)]
    if not found:
        return "", 0, []
    each = min(cols // across, 74)
    if PLACE[0]:
        title = f"{B}{clean(os.path.basename(PLACE[0])).replace('_', ' ')}: its chats{O}  "
        lines, hits = [title + f"{G}All projects{O}  {D}click one to open it   ☆ keeps it here   × takes it off{O}"], []
        a = width(re.sub(r"\x1b\[[0-9;]*m", "", title))
        hits.append((0, a + 1, a + 12, "cd ~ && tools"))
        hot += [f"G 0 {a + 1} {a + 12} allp", f"H allp 0 {a + 1} \x1b[1;38;2;%d;%d;%dmAll projects{O}" % FRAME, f"C allp 0 {a + 1} {G}All projects{O}"]
    else:
        more_ = TOTAL[0] - len(found)
        lines, hits = [f"{B}Your projects{O}  {D}click one to go on with it   ☆ keeps it here   × takes it off" + (f"   {more_} more: leet projects" if more_ > 0 else "") + O], []
    for i in range(0, len(found), across):
        five = [""] * high
        for j, (t, ai, title, folder, said, command) in enumerate(found[i:i + across]):
            left, w = j * each, each - 5                     # w: letters that fit inside
            mark = PROJECT[int(hashlib.md5(folder.encode()).hexdigest()[:4], 16) % len(PROJECT)]
            c = "\x1b[38;2;%d;%d;%dm" % mark
            ink = "\x1b[1;38;2;%d;%d;%dm" % tuple(v + (255 - v) // 3 for v in mark)      # the name keeps still
            whole = FOLDERS.get(id(found[i + j]), "")         # a card for a project, not for one chat
            place = "Home" if (whole or folder) == HOME else os.path.basename(whole or folder)
            id_ = pid(whole) if whole else ident(command)
            star = id_ in stars or ident(command) in stars
            if PLACE[0]:                                     # all are one project: the chat gives the name
                place = title
            name = cut(clean(place).replace("_", " "), w - 11)
            body = ([] if PLACE[0] else [(B, cut(clean(title), w))]) + [(S, l) for l in wrap(about(ai, title, folder, id_), w, words_ + bool(PLACE[0]))]
            def window(lit):
                """Its five rows; under the mouse the frame is thick and says what a click does."""
                a, h, v, b, d, e = "┏━┃┓┗┛" if lit else "╭─│╮╰╯"
                c_ = "\x1b[1;38;2;%d;%d;%dm" % FRAME if lit else c
                foot = cut("▶ click to open" if lit else (f"{ai} · {blocks.ago(t)}" + (f" · {CHATS[whole]} chats" if CHATS.get(whole, 0) > 1 else "") + tested(whole) if ai else f"last change {blocks.ago(t)} · click to start a chat") + (" · your last session" if i + j == 0 and settings().get("last-first", "on") == "on" else ""), w - 2)
                yield f"{c_}{a}{h} {O}{c_ if lit else ink}{name}{O}{c_} " + h * (w - width(name) - 7) + f" {AMBER if star else S}{'★' if star else '☆'}{O}  {S}×{O}{c_} {b}{O} "
                for style, text in body:
                    yield f"{c_}{v}{O} {style}{text}{O}{' ' * (w - width(text))} {c_}{v}{O} "
                yield f"{c_}{d}{h} {G if lit else D}{foot}{O}{c_} " + h * (w - width(foot) - 1) + f"{e}{O} "
            row, group = len(lines), f"c{len(lines)}.{j}"
            for k, text in enumerate(window(False)):
                five[k] += text
                hot.append(f"C {group} {row + k} {left + 1} {text}")
            hot.extend(f"H {group} {row + k} {left + 1} {text}" for k, text in enumerate(window(True)))
            CARDS.append((group, row, high, left, mark, (t, ai, title, folder, said, command)))
            at = left + w - 1                                # the star's column; the × is three further on
            for x, sign, on, does in ((at, "★" if star else "☆", "1;38;2;20;20;20;48;2;245;196;70", "pin"), (at + 3, "×", "1;38;2;255;255;255;48;2;200;50;45", "hide")):
                hits.append((row, x - 1, x + 1, f"leet recent {does} {id_}"))
                cold = f"\x1b[0m {AMBER if star and does == 'pin' else S}{sign}{O} "
                hot += [f"G {row} {x - 1} {x + 1} {group}{does}", f"H {group}{does} {row} {x - 1} \x1b[{on}m {sign} {O}", f"C {group}{does} {row} {x - 1} {cold}"]
            hot += [f"G {row + k} {left + 1} {left + w + 4} {group}" for k in range(high)]
            for k in range(high):
                hits.append((len(lines) + k, left + 1, left + w + 4, f"cd {shlex.quote(folder)} && {command}"))
        lines += five
    return "\n".join(l.rstrip() for l in lines) + "\n", len(lines), hits

ICONS = dict(claude="\uf0d0", gemini="\uf005", codex="\uf121", qwen="\uf2db", comfy="\uf03d", swarm="\uf0e8", usage="\uf0e4", desktop="\uf108", duet="\uf0ec", chatgpt="\uf086", mac="\uf109", alien="\uf11b", linux="\uf17c", phone="\uf10b",
    send="\uf1d8", math="\uf1ec", leet="\uf0c9", files="\uf07b", web="\uf0ac", browser="\uf14e", sysinfo="\uf201", processes="\uf0ca", notes="\uf249", attach="\uf0c6", resume="\uf1da", computers="\uf0e8", git="\uf126", changes="\uf126", agents="\uf0c0", find="\uf002", recover="\uf01e", projects="\uf07c",
    summary="\uf0f6", review="\uf0db", undo="\uf0e2", prompts="\uf02e", handover="\uf064", keys="\uf11c", fast="\uf0e7", reading="\uf02d", settings="\uf013", layout="\uf009", theme="\uf1fc", recent="\uf017", picture="\uf03e", tools="\uf0ad")
ICONS.update({"all tools": "\uf067", "fewer": "\uf068", "today": "\uf073", "last": "\uf04a", "requests": "\uf046", "queue": "\uf0ae", "check": "\uf0f0", "update": "\uf0ed", "kiro-cli": "\uf120", "kiro app": "\uf135", "wave app": "\uf2d0"})

def cut_off(cols, hot):
    """At the very top, only when it is needed: the chats that were cut off, each a click away."""
    import recover
    try:
        rows = recover.lost()
    except Exception:                                      # never keep the start page from opening
        return "", 0, []
    if not rows or cols < 40:
        return "", 0, []
    w, lines, hits = min(cols, 222 if cols >= 132 else 148) - 6, [], []
    c, ink = "\x1b[38;2;245;176;66m", "\x1b[1;38;2;255;214;130m"
    title = "Cut off: go straight back in"
    lines.append(f"{c}╭─ {O}{ink}{title}{O}{c} " + "─" * max(0, w - width(title) - 1) + f"╮{O}")
    def line(k, text, plain_, command, off_=""):
        y, x = len(lines), 3
        lines.append(f"{c}│{O} {text}{O}{' ' * max(0, w - width(plain_))} {c}│{O}")
        hits.append((y, x, x + w - (4 if off_ else 0), command))
        hot.extend([f"G {y} {x} {x + w - (4 if off_ else 0)} r{k}", f"H r{k} {y} {x} \x1b[0;1;38;2;20;20;20;48;2;245;196;70m{plain_[:-1] if off_ else plain_}{O}", f"C r{k} {y} {x} {text}{O}"])
        if off_:
            hits.append((y, x + w - 2, x + w, off_))
    for k, d in enumerate(rows[:3]):
        what = " ".join(clean(d.get("draft") or d.get("asked") or d.get("title") or "").split())
        head = f"↻ {os.path.basename(d['folder']).replace('_', ' ')} · {d['app']} · {blocks.ago(d['t'])}  "
        more = "not sent yet: " if d.get("draft") else "last: "
        body = cut(more + "“" + what + "”", max(8, w - width(head) - 3))
        plain_ = head + body + " " * max(1, w - width(head) - width(body) - 1) + "×"
        line(k, f"{AMBER}{head}{O}{S}{body}{O}{' ' * max(1, w - width(head) - width(body) - 1)}{S}×", plain_, f"leet recover {recover.key(d)}", f"leet recover off {recover.key(d)}")
    if len(rows) > 1:
        t = f"↻ All {len(rows)}, each in its own tab"
        line("all", f"{AMBER}{t}", t, "leet recover all")
    says = "Your last words wait in the text box. Nothing is sent until you press Return."
    lines.append(f"{c}╰─ {D}{cut(says, w - 3)}{O}{c} " + "─" * max(0, w - width(cut(says, w - 3)) - 1) + f"╯{O}")
    return "\n".join(lines) + "\n", len(lines), hits

def go_on(cols, hot):
    """The Continue button, over the whole width: your last chat that isn't open now, and what comes next in it."""
    import brief, recover
    try:
        place, open_ = here(), recover.claudes()
        rows = [r for r in sessions(150) if r[5] and ident(r[5]) not in open_]
        r = next((r for r in rows if place and home_of(r[3]) == place), None) or (rows[0] if rows else None)
        if not r or cols < 40:
            return "", 0, []
        t, ai, title, folder, said, command = r
        facts = brief.of(r)
        if facts.get("next", "").startswith("Not written down"):
            facts = {}
    except Exception:                                      # never keep the start page from opening
        return "", 0, []
    w = min(cols, 222 if cols >= 132 else 148) - 6
    name = "Home" if home_of(folder) == HOME else os.path.basename(home_of(folder)).replace("_", " ")
    head = cut(f"▶ Continue: {clean(name)}", w - 3)
    what = cut(f"Next: {clean(facts['next'])}" if facts.get("next") else clean(title), w)
    foot = cut(f"{ai} · {blocks.ago(t)}" + (f" · {clean(title)}" if facts.get("next") else ""), w - 3)
    def look(lit):
        a, h, v, b, d, e = "┏━┃┓┗┛" if lit else "╭─│╮╰╯"
        c = f"{O}\x1b[1;38;2;%d;%d;%dm" % FRAME if lit else f"{O}\x1b[38;2;110;214;88m"
        return [f"{c}{a}{h} {G}{head}{c} " + h * max(0, w - width(head) - 1) + f"{b}{O}",
                f"{c}{v}{O} {B if lit else S}{what}{O}{' ' * max(0, w - width(what))} {c}{v}{O}",
                f"{c}{d}{h} {G if lit else D}{'click to go on with it' if lit else foot}{c} " + h * max(0, w - width("click to go on with it" if lit else foot) - 1) + f"{e}{O}"]
    for y, (cold, lit) in enumerate(zip(look(False), look(True))):
        hot += [f"G {y} 1 {w + 4} goon", f"H goon {y} 1 {lit}", f"C goon {y} 1 {cold}"]
    return "\n".join(look(False)) + "\n", 3, [(y, 1, w + 4, f"cd {shlex.quote(folder)} && {command}") for y in range(3)]

CARDS = []                                                 # the chats drawn: (group, row, height, column, colour, chat)

def cards(text, shift, cols, hot):
    """While the mouse is on a chat: a card below it (or above, near the bottom) with what the project is, where you
    left off, what is next and why it matters. When the mouse leaves, the rows under the card are written again."""
    import brief
    base = text.rstrip("\n").split("\n")
    for group, row, high, left, mark, chat in CARDS:
        w = min(cols - 6, 104)
        left = min(left, max(0, cols - w - 5))
        facts = brief.of(chat)
        c = "\x1b[0;38;2;%d;%d;%d;48;2;22;28;24m" % FRAME
        ink, soft, name = "\x1b[0;38;2;226;234;224;48;2;22;28;24m", "\x1b[0;38;2;150;164;152;48;2;22;28;24m", "\x1b[0;1;38;2;110;214;88;48;2;22;28;24m"
        out = [f"{c}╭─ {name}{cut(clean(chat[2]), w - 3)}{c} " + "─" * max(0, w - width(cut(clean(chat[2]), w - 3)) - 1) + "╮"]
        for label, key in brief.PARTS:
            if not facts[key]:
                continue
            for k, l in enumerate([x for x in wrap(facts[key], w - 20, 2) if x]):
                out.append(f"{c}│ {name}{label if k == 0 else '':<20}{ink}{l}{' ' * (w - 20 - width(l))}{c} │")
        foot = f"{chat[1]} · {blocks.ago(chat[0])} · click to go on with it"
        out.append(f"{c}╰─ {soft}{foot}{c} " + "─" * max(0, w - width(foot) - 1) + "╯")
        y = row + shift + high
        if y + len(out) > len(base):
            y = row + shift - len(out) if row + shift >= len(out) else max(0, len(base) - len(out))
        for k, l in enumerate(out[:len(base) - y]):
            hot.append(f"H {group} {y + k} {left + 1} {l}{O}")
        for k in range(len(out[:len(base) - y])):
            hot.append(f"C {group} {y + k} 1 {base[y + k]}{O}\x1b[K")

def menu(items, cols, first, hot, fancy):
    """The tools, in frames like the chats above: a frame for each group, a rounded button for each tool. What a
    tool does shows at the bottom of its frame while the mouse is on it. items: ["# Group", "name|about|command", ...]"""
    ends = lambda c: ("opens the app" if c.startswith("open -a") else "opens beside this block; what is here stays" if c.startswith("leet ") and c not in ("leet recover", "leet browser", "leet recent", "leet theme", "leet fast", "leet last", "leet bar", "leet check", "leet update") else "shows here" if c.startswith("tools") else "runs here, in this block")
    groups = []
    for i in items:
        if i.startswith("# "):
            groups.append((i[2:], []))
        elif groups:
            groups[-1][1].append(i.split("|", 2))
    groups = [g for g in groups if g[1]]
    across = 3 if cols >= 132 else 2 if cols >= 76 else 1
    each = min(cols // across, 74)
    if each < 24:
        return "", 0, []
    left_cap, right_cap = ("\ue0b6", "\ue0b4") if fancy else (" ", " ")
    pill, bg = max(width(n) for _, g in groups for n, _, _ in g) + (6 if fancy else 4), (34, 46, 40)
    lines, hits, back = [], [], "48;2;%d;%d;%d" % bg
    def button(name, lit):
        colour = HOT if lit else bg
        cap = "\x1b[0;38;2;%d;%d;%dm" % colour
        inner = "\x1b[0;1;38;2;17;17;17;48;2;%d;%d;%dm" % HOT if lit else "\x1b[0;1;38;2;214;226;212;" + back + "m"
        icon = (ICONS.get(name, "\uf111") + " ") if fancy else ""
        mark = "" if lit or not fancy else "\x1b[0;38;2;110;214;88;" + back + "m"
        return f"{cap}{left_cap}{mark}{inner if lit else ''}{icon}{inner}{name:<{pill - 3 - width(icon)}}{cap}{right_cap}{O}"
    for i in range(0, len(groups), across):
        row = groups[i:i + across]
        each = min(cols // across, 74) * (across if len(row) == 1 else 1)       # one alone takes the whole width
        fit = max(1, (each - 5) // (pill + 24))            # a button and a few words on what it does
        cell = (each - 5) // fit
        high = max(-(-len(g) // fit) for _, g in row)
        block = [""] * (high + 2)
        for j, (title, g) in enumerate(row):
            left, w = j * each, each - 5
            mark = PROJECT[(i + j + 3) % len(PROJECT)]
            c, ink = "\x1b[38;2;%d;%d;%dm" % mark, "\x1b[1;38;2;%d;%d;%dm" % tuple(v + (255 - v) // 3 for v in mark)
            top = f"{c}╭─ {O}{ink}{title}{O}{c} " + "─" * (w - width(title) - 1) + f"╮{O} "
            foot = lambda says="": f"{c}╰─ {O}{G}{says}{O}{c} " + "─" * (w - width(says) - 1) + f"╯{O} " if says else f"{c}╰" + "─" * (w + 2) + f"╯{O} "
            block[0] += top
            for r in range(high):
                here = g[r * fit:(r + 1) * fit]
                short = [cut(a.split(" -- ")[0], cell - pill - 1) for _, a, _ in here]
                body = "".join(button(n, False) + f" {S}{a}{O}" + " " * (cell - pill - width(a)) for (n, _, _), a in zip(here, short))
                block[r + 1] += f"{c}│{O} {body}{' ' * (w - cell * len(here))} {c}│{O} "
                for k, (name, about, command) in enumerate(here):
                    y, x = first + len(lines) + r + 1, left + 3 + k * cell
                    key, last = f"t{y}.{x}", first + len(lines) + high + 1
                    wide, says = pill - 1 + width(short[k]), about.split(" -- ")[-1] + ": " + ends(command)
                    hits.append((y, x, x + wide, command))
                    hot += [f"G {y} {x} {x + wide} {key}", f"H {key} {y} {x} {button(name, True)}", f"C {key} {y} {x} {button(name, False)}",
                            f"H {key} {last} {left + 1} {foot('▶ ' + cut(says, w - 6))}", f"C {key} {last} {left + 1} {foot()}"]
            block[-1] += foot()
        lines += block
    return "\n".join(l.rstrip() for l in lines) + "\n", len(lines), hits

def bare(cols, room, items, hot):
    """The steel theme's page: words and space. Your last chat, a line for each project, the tools as plain words.
    What the mouse is on turns bright, and says more; nothing else moves."""
    import brief, recover
    W_ = min(cols, 112)
    lines, hits, pad = [], [], "  "
    edge = "\x1b[38;2;150;175;195m"
    def row(parts, key="", command="", lit=None):
        """parts: [(style, words)]. With a command the whole line is a button; lit is how it looks under the mouse."""
        y, text = len(lines), "".join(a + b + O for a, b in parts)
        lines.append(pad + text)
        if command:
            hits.append((y, 1, W_ - 8, command))
            hot.append(f"G {y} 1 {W_ - 8} {key}")
            hot.append(f"H {key} {y} 1 {edge}▎{O} " + "".join(a + b + O for a, b in (lit or parts)))
            hot.append(f"C {key} {y} 1 {pad}{text}")
    def fit(text, w):
        t = cut(clean(text), w)
        return t + " " * (w - width(t))
    ago = lambda t: re.sub(r" minutes?", " min", re.sub(r" hours?", " hr", blocks.ago(t)))
    items = [i for i in items if not i.startswith("# ")] if len([i for i in items if i.startswith("# ")]) < 2 else items
    names = [i.split("|", 2) for i in items if not i.startswith("# ")]
    # ---- the tools need this many rows: they come first, the projects get what is left
    cell = max([width(n) for n, _, _ in names] or [8]) + 3
    per = max(1, (W_ - 4) // cell)
    groups = []
    for i in items:
        if i.startswith("# "):
            groups.append((i[2:], []))
        else:
            if not groups:
                groups.append(("", []))
            groups[-1][1].append(i.split("|", 2))
    groups = [g for g in groups if g[1]]
    need = sum(-(-len(g) // per) + bool(t) for t, g in groups) + 1
    left = room - need
    place, off, stars, open_ = here(), hidden(), pinned(), recover.claudes()
    all_ = sessions(150)
    mine = [r for r in all_ if place and home_of(r[3]) == place]
    if mine:
        rows = [(None, r) for r in mine if ident(r[5]) not in off]
    else:
        rows = [(k, r) for k, r in by_project(all_) if pid(k) not in off]
    rows.sort(key=lambda kr: not (pid(kr[0]) in stars if kr[0] else ident(kr[1][5]) in stars))
    if left >= 6 and settings().get("continue", "on") == "on":
        r = next((r for r in (mine or all_) if ident(r[5]) not in open_), None)
        if r:
            facts = brief.of(r)
            next_ = "" if facts["next"].startswith("Not written down") else facts["next"]
            name = "Home" if home_of(r[3]) == HOME else os.path.basename(home_of(r[3])).replace("_", " ")
            go = f"cd {shlex.quote(r[3])} && {r[5]}"
            lines.append("")
            a, b = cut(clean(name), max(8, min(30, W_ - 38))), cut(clean(next_ or r[2]), max(10, W_ - 16))
            row([(S, "Continue  "), (B, a), (D, f"   {r[1]}, {ago(r[0])}")], "goon", go, [(B, "Continue  " + a), (S, f"   {r[1]}, {ago(r[0])}")])
            row([(D, "          "), (S, b)], "goon", go, [(D, "          "), (B, b)])
            left -= 4
        lines.append("")
    n = min(count(settings()), max(0, left - 2), len(rows))
    if n > 0 and settings().get("recent", "on") == "on":
        wide = min(26, max(14, W_ // 4))
        if mine:                                           # one project's chats, and the way back to all projects
            name = cut(clean(os.path.basename(place)).replace("_", " "), 40)
            row([(B, name), (D, "   all projects")], "allp", "cd ~ && tools", [(B, name), (S, "   all projects")])
            n = min(n, max(1, left - 3))
        for k, r in rows[:n]:
            t, ai, title, folder, said, command = r
            id_ = pid(k) if k else ident(command)
            star = id_ in stars
            name = title if not k else "Home" if k == HOME else os.path.basename(k).replace("_", " ")
            w1 = wide if k else W_ - 32
            w2 = W_ - 12 - wide - 20 if k else 0
            says = title if ai else "no chat yet"
            more_ = ""
            if k and ai and w2 > 12:
                nx = brief.of(r)["next"]
                more_ = "" if nx.startswith("Not written down") else "Next: " + nx
            foot = fit(f"{ai}, {ago(t)}" if ai else ago(t), 18)
            y = len(lines)
            body = [(S, fit(name, w1) + " ")] + ([(D, fit(says, w2) + " ")] if w2 > 12 else [])
            on = [(B, fit(name, w1) + " ")] + ([(S, fit(more_ or says, w2) + " ")] if w2 > 12 else [])
            row(body + [(D, foot)], f"p{y}", f"cd {shlex.quote(folder)} && {command}", on + [(S, foot)])
            at = 3 + sum(width(b) for _, b in body) + 18 + 1
            if at + 5 < cols:                                # its star and × show only as much as they must
                lines[-1] += f" {(AMBER if star else D)}{'★' if star else '☆'}{O}  {D}×{O}"
                hits[-1] = (y, 1, at - 1, hits[-1][3])
                hot[-3] = f"G {y} 1 {at - 1} p{y}"
                for x, sign, does, c in ((at + 1, "★" if star else "☆", "pin", AMBER if star else D), (at + 4, "×", "hide", D)):
                    hits.append((y, x - 1, x + 1, f"leet recent {does} {id_}"))
                    hot.extend([f"G {y} {x - 1} {x + 1} p{y}{does}", f"H p{y}{does} {y} {x} {B}{sign}{O}", f"C p{y}{does} {y} {x} {c}{sign}{O}"])
        lines.append("")
    # ---- the tools; what one does shows on the line below them
    says_at = len(lines) + need - 1
    for t, g in groups:
        if t and len(groups) > 1:
            lines.append(f"{pad}{D}{t}{O}")
        for i in range(0, len(g), per):
            y, text = len(lines), pad
            for j, (name, about_, command) in enumerate(g[i:i + per]):
                x, key = 3 + j * cell, f"t{y}.{j}"
                text += f"{S}{name}{O}" + " " * (cell - width(name))
                about_ = cut(about_.split(" -- ")[-1], W_ - 4)
                hits.append((y, x, x + width(name), command))
                hot += [f"G {y} {x} {x + width(name)} {key}", f"H {key} {y} {x} {B}\x1b[4m{name}{O}", f"C {key} {y} {x} {S}{name}{O}",
                        f"H {key} {says_at} 3 {D}{about_}{O}", f"C {key} {says_at} 1 \x1b[K"]
            lines.append(text)
    while len(lines) <= says_at and groups:
        lines.append("")
    return "\n".join(l.rstrip() for l in lines) + "\n", len(lines), hits

def main():
    cols, room, where = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    items = [l for l in sys.stdin.read().split("\n") if l] if len(sys.argv) > 4 else []       # the tools, from tools.zsh
    fancy = os.environ.get("TERM_PROGRAM") == "ghostty"
    need = menu(items, cols, 0, [], fancy)[1] if items else 0
    hot, out, rows, hits = [], "", 0, []
    top, high, above = cut_off(cols, hot)
    import themes
    if themes.minimal() and cols >= 40 and items:
        late = []
        try:
            out, rows, hits = bare(cols, room - high, items, late)
        except Exception:                                  # then the other page: never keep the start page from opening
            rows = 0
        if rows:
            for l in late:
                kind, a, b = l.split(" ", 2)
                hot.append(f"G {int(a) + high} {b}" if kind == "G" else f"{kind} {a} {int(b.split(' ', 1)[0]) + high} {b.split(' ', 1)[1]}")
            return finish_page(where, top + out, rows + high, above + [(y + high, a, b, c) for y, a, b, c in hits], hot)
        out, rows, hits = "", 0, []
    if not high and room - need >= 3 and settings().get("continue", "on") == "on":
        top, high, above = go_on(cols, hot)
    with contextlib.suppress(Exception):                   # jobs that were waiting when the computer was restarted
        import jobs
        jobs.wake()
    if settings().get("recent", "on") == "on":
        late = []
        out, rows, hits = draw(cols, max(0, room - need - high), late)
        for l in late:                                     # everything below moves down by the rows of "cut off"
            kind, a, b = l.split(" ", 2)
            hot.append(f"G {int(a) + high} {b}" if kind == "G" else f"{kind} {a} {int(b.split(' ', 1)[0]) + high} {b.split(' ', 1)[1]}")
    out, rows, hits = top + out, rows + high, above + [(y + high, a, b, c) for y, a, b, c in hits]
    if items:
        more, n, h = menu(items, cols, rows, hot, fancy)
        out, rows, hits = out + more, rows + n, hits + h
    if CARDS and settings().get("context", "on") == "on":
        try:
            cards(out, high, cols, hot)
            if settings().get("context-ai", "on") == "on" and settings().get("fast") != "on":
                import subprocess                          # the AI's words, for the next time
                subprocess.Popen([sys.executable, HERE + "/brief.py", "fill"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except Exception:                                  # the page itself matters more
            pass
    finish_page(where, out, rows, hits, hot)

def finish_page(where, out, rows, hits, hot):
    with open(where, "w") as f:
        f.write(f"{rows}\n" + "".join("%d %d %d %s\n" % h for h in hits))
    with open(where + ".hot", "w") as f:
        f.write("".join(recolor(l) + "\n" for l in hot))
    sys.stdout.write(recolor(out))

if __name__ == "__main__":
    main()
