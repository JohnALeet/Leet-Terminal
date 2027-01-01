#!/usr/bin/env python3
"""The last chats, with any AI, at the top of a new terminal. Each is a little window that
says what it was for; a click goes back into it, and its × takes it off the list. Called by tools.zsh:

  recent.py COLUMNS ROWS MAPFILE    draws the list; MAPFILE gets "row first-col last-col command"
Settings (leet recent on|off|5..10) are kept in ~/.config/ghostty/leet-settings.
"""
import glob, hashlib, json, os, re, shlex, sys
import base
from base import settings
import projects, recent_sessions, saved
from ui import ago, cut, width, clean, recolor
from themes import FRAME, HOT, PROJECT

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
G, S, D, B, O = "\x1b[1;38;2;110;214;88m", "\x1b[38;2;176;188;176m", "\x1b[38;2;140;152;140m", "\x1b[1;38;2;240;245;238m", "\x1b[0m"
AMBER = "\x1b[38;2;245;196;70m"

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
            return {k: p for k, p in json.load(f).items() if valid_pin(p)}
    except (OSError, ValueError, AttributeError):          # damaged: the chats without pins; a change of a pin says what is wrong
        return {}

def valid_pin(p):
    return (isinstance(p, dict) and all(isinstance(p.get(k), str) for k in ("ai", "title", "folder", "command"))
            and type(p.get("t")) in (int, float))

def card(ai, title, folder, command, t):
    return {"ai": ai, "title": title, "folder": folder, "command": command.replace(" --fork-session", ""), "t": t}

def pin(ai, title, folder, command, t, id_=""):
    """Pin a chat, or let it go if it is pinned. Returns whether it is pinned now."""
    id_ = id_ or recent_sessions.ident(command)
    with base.edit_records(PINNED, valid_pin) as pins:
        if pins.pop(id_, None) is not None:
            return False
        pins[id_] = card(ai, title, folder, command, t)
        return True

def toggle(id_):
    """The star on a chat in the list."""
    with base.edit_records(PINNED, valid_pin) as pins:
        if pins.pop(id_, None) is not None:
            return False
        if id_.startswith("project-"):
            r = next((r for k, r in projects.by_project(recent_sessions.sessions(150)) if projects.pid(k) == id_), None)
        else:
            for p in glob.glob(f"{HOME}/.claude/projects/*/{glob.escape(id_)}.jsonl"):
                title, folder = saved.chat(p) or ("", "")
                pins[id_] = card("Claude", title, folder, saved.chat_command(id_), os.path.getmtime(p))
                return True
            r = next((r for r in recent_sessions.sessions(10) if recent_sessions.ident(r[5]) == id_), None)
        if r:
            pins[id_] = card(r[1], r[2], r[3], r[5], r[0])
        return bool(r)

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
def quiet():
    """The steel theme: a faint frame, the same one under the mouse, and the names. None in the other themes."""
    import themes
    return tuple("\x1b[%s38;2;%d;%d;%dm" % (b, *c) for b, c in (("", themes.GHOST), ("", themes.GLOW), ("1;", (200, 212, 222)))) if themes.minimal() else None

def draw(cols, room, hot):
    """(text, rows used, [(row, first column, last column, command)]). Each chat is a little window.
    hot gets how each part looks under the mouse and without it, for tools.zsh."""
    across = 3 if cols >= 132 else 2 if cols >= 76 else 1
    words_, high = 2, 5
    n = min(recent_sessions.count(settings()), max(0, (room - 1) // high) * across)
    off = hidden()
    stars = pinned()
    found = []
    if n > 0 and cols >= 34:
        place = projects.here()
        all_ = recent_sessions.sessions(150)
        fresh = [r for r in all_ if projects.home_of(r[3]) == place] if place else []
        PLACE[0] = place if fresh else ""
        if not fresh:                                      # every project, each with its newest chat
            groups = [(k, r) for k, r in projects.by_project(all_) if projects.pid(k) not in off]
            fresh = [r for _, r in groups]
            FOLDERS.update({id(r): k for k, r in groups})
            TOTAL[0] = len(groups)
        else:
            stars = {k: p for k, p in stars.items() if projects.home_of(p["folder"]) == place}
            TOTAL[0] = len(fresh)
        found = [next((r for r in fresh if k in (recent_sessions.ident(r[5]), projects.pid(FOLDERS.get(id(r), "")))), (p["t"], p["ai"], p["title"], p["folder"], [], p["command"])) for k, p in stars.items() if os.path.isdir(p["folder"])][:n]
        rest = [r for r in fresh if recent_sessions.ident(r[5]) not in off]
        newest_ = rest[0] if rest and settings().get("last-first", "on") == "on" else None      # what you worked on last is always top left
        if newest_:
            found = [newest_] + [r for r in found if recent_sessions.ident(r[5]) != recent_sessions.ident(newest_[5])][:n - 1]
        found += [r for r in rest if recent_sessions.ident(r[5]) not in stars and r is not newest_ and not any(r is x for x in found)][:n - len(found)]
    if not found:
        return "", 0, []
    each = min(cols // across, 74)
    ghost = quiet()
    if PLACE[0]:
        title = f"{B}{clean(os.path.basename(PLACE[0])).replace('_', ' ')}: its chats{O}  "
        title = f"{B}{cut(clean(os.path.basename(PLACE[0])).replace(chr(95), chr(32)) + ': its chats', max(8, cols - 16))}{O}  "
        hint = "click one to open it   ☆ keeps it here   × takes it off"
        lines, hits = [title + f"{G}All projects{O}" + (f"  {D}{hint}{O}" if width(re.sub(r"\x1b\[[0-9;]*m", "", title)) + 14 + width(hint) < cols else "")], []
        a = width(re.sub(r"\x1b\[[0-9;]*m", "", title))
        hits.append((0, a + 1, a + 12, "cd ~ && tools"))
        hot += [f"G 0 {a + 1} {a + 12} allp", f"H allp 0 {a + 1} \x1b[1;38;2;%d;%d;%dmAll projects{O}" % FRAME, f"C allp 0 {a + 1} {G}All projects{O}"]
    else:
        more_ = TOTAL[0] - len(found)
        says, end = "Your projects  ", f"{more_} more: /projects" if more_ > 0 else ""      # one row only: a second one would move every button
        for t_ in ("click one to go on with it   ", "☆ keeps it here   × takes it off   "):
            says += t_ if width(says + t_ + end) < cols else ""
        says = cut(says + end, cols - 1)
        lines, hits = [f"{B}{says[:13]}{O}{D}{says[13:]}{O}"], []
    for i in range(0, len(found), across):
        five = [""] * high
        for j, (t, ai, title, folder, said, command) in enumerate(found[i:i + across]):
            left, w = j * each, each - 5                     # w: letters that fit inside
            mark = PROJECT[int(hashlib.md5(folder.encode()).hexdigest()[:4], 16) % len(PROJECT)]
            c = "\x1b[38;2;%d;%d;%dm" % mark
            ink = "\x1b[1;38;2;%d;%d;%dm" % tuple(v + (255 - v) // 3 for v in mark)      # the name keeps still
            if ghost:                                        # steel: every frame the same faint line, the names bright
                c, ink = ghost[0], ghost[2]
            whole = FOLDERS.get(id(found[i + j]), "")         # a card for a project, not for one chat
            place = "Home" if (whole or folder) == HOME else os.path.basename(whole or folder)
            id_ = projects.pid(whole) if whole else recent_sessions.ident(command)
            star = id_ in stars or recent_sessions.ident(command) in stars
            if PLACE[0]:                                     # all are one project: the chat gives the name
                place = title
            name = cut(clean(place).replace("_", " "), w - 11)
            body = ([] if PLACE[0] else [(B, cut(clean(title), w))]) + [(S, l) for l in wrap(recent_sessions.about(ai, title, folder, id_), w, words_ + bool(PLACE[0]))]
            def window(lit):
                """Its five rows; under the mouse the frame is thick and says what a click does."""
                a, h, v, b, d, e = "┏━┃┓┗┛" if lit and not ghost else "╭─│╮╰╯"
                c_ = (ghost[1] if ghost else "\x1b[1;38;2;%d;%d;%dm" % FRAME) if lit else c
                foot = cut("▶ click to open" if lit else (f"{ai} · {ago(t)}" + (f" · {projects.CHATS[whole]} chats" if projects.CHATS.get(whole, 0) > 1 else "") + tested(whole) if ai else f"last change {ago(t)} · click to start a chat") + (" · your last session" if i + j == 0 and settings().get("last-first", "on") == "on" else ""), w - 2)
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
        head = f"↻ {os.path.basename(d['folder']).replace('_', ' ')} · {d['app']} · {ago(d['t'])}  "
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
        place, open_ = projects.here(), recover.claudes()
        rows = [r for r in recent_sessions.sessions(150) if r[5] and recent_sessions.ident(r[5]) not in open_]
        r = next((r for r in rows if place and projects.home_of(r[3]) == place), None) or (rows[0] if rows else None)
        if not r or cols < 40:
            return "", 0, []
        t, ai, title, folder, said, command = r
        facts = brief.of(r)
        if facts.get("next", "").startswith("Not written down"):
            facts = {}
    except Exception:                                      # never keep the start page from opening
        return "", 0, []
    w = min(cols, 222 if cols >= 132 else 148) - 6
    name = "Home" if projects.home_of(folder) == HOME else os.path.basename(projects.home_of(folder)).replace("_", " ")
    head = cut(f"▶ Continue: {clean(name)}", w - 3)
    what = cut(f"Next: {clean(facts['next'])}" if facts.get("next") else clean(title), w)
    foot = cut(f"{ai} · {ago(t)}" + (f" · {clean(title)}" if facts.get("next") else ""), w - 3)
    ghost = quiet()
    def look(lit):
        a, h, v, b, d, e = "┏━┃┓┗┛" if lit and not ghost else "╭─│╮╰╯"
        c = O + ghost[1 if lit else 0] if ghost else f"{O}\x1b[1;38;2;%d;%d;%dm" % FRAME if lit else f"{O}\x1b[38;2;110;214;88m"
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
        foot = f"{chat[1]} · {ago(chat[0])} · click to go on with it"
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
    pill, bg = max(width(n) for _, g in groups for n, _, _ in g) + (7 if fancy else 5), (34, 46, 40)
    lines, hits, back = [], [], "48;2;%d;%d;%d" % bg
    def button(name, lit):
        colour = HOT if lit else bg
        cap = "\x1b[0;38;2;%d;%d;%dm" % colour
        inner = "\x1b[0;1;38;2;17;17;17;48;2;%d;%d;%dm" % HOT if lit else "\x1b[0;1;38;2;214;226;212;" + back + "m"
        icon = (ICONS.get(name, "\uf111") + " ") if fancy else ""
        mark = "" if lit or not fancy else "\x1b[0;38;2;110;214;88;" + back + "m"
        return f"{cap}{left_cap}{mark}{inner if lit else ''}{icon}{inner}{'/' + name:<{pill - 3 - width(icon)}}{cap}{right_cap}{O}"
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
            if quiet():
                c, _, ink = quiet()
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

def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__.strip())
    cols, room, where = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    items = [l for l in sys.stdin.read().split("\n") if l] if len(sys.argv) > 4 else []       # the tools, from tools.zsh
    fancy = os.environ.get("TERM_PROGRAM") == "ghostty" or bool(os.environ.get("LEET_ICONS")) or sys.platform == "linux" and settings().get("icons") == "on"      # LEET_ICONS: a terminal with a Nerd Font
    need = menu(items, cols, 0, [], fancy)[1] if items else 0
    hot, out, rows, hits = [], "", 0, []
    top, high, above = cut_off(cols, hot)
    if not high and room - need >= 3 and settings().get("continue", "on") == "on":
        top, high, above = go_on(cols, hot)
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
    late_cards(out, high, cols, hot)
    finish_page(where, out, rows, hits, hot)

def late_cards(out, high, cols, hot):
    """What a project button says beside it when you point at it."""
    if CARDS and settings().get("context", "on") == "on":
        try:
            cards(out, high, cols, hot)
            if settings().get("context-ai", "on") == "on" and settings().get("fast") != "on":
                import subprocess                          # the AI's words, for the next time
                subprocess.Popen([sys.executable, HERE + "/brief.py", "fill"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except Exception:                                  # the page itself matters more
            pass

def finish_page(where, out, rows, hits, hot):
    hits = [h for h in hits if not re.search(r"[\r\n]", h[3])]      # one line each: a folder with a line break in its name gets no button
    with open(where, "w") as f:
        f.write(f"{rows}\n" + "".join("%d %d %d %s\n" % h for h in hits))
    with open(where + ".hot", "w") as f:
        f.write("".join(recolor(l) + "\n" for l in hot))
    sys.stdout.write(recolor(out))

if __name__ == "__main__":
    main()
