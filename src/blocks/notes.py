#!/usr/bin/env python3
"""Notes: one Markdown file for each note, one folder for each section, in ~/Notes.

  notes                                 open them
  notes list [SECTION]                  every note, with its deletion date if it has one
  notes show NOTE                       print a note
  notes new TITLE [--in SECTION] [--delete-after TIME] [TEXT]
  notes add NOTE TEXT                   add text to the end of a note
  notes search WORDS                    find notes that hold all these words
  notes move NOTE SECTION               put it in another section ("" for none)
  notes delete-after NOTE TIME          delete it by itself later, or: never
  notes default TIME                    the same for every new note (starts as never)
  notes delete NOTE                     delete it now, on every computer
  notes sync                            exchange notes with the other computers now

NOTE is a title, or part of one, or Section/Title. TEXT can also come from a pipe.
TIME is never, "1 day", "2 weeks", "1 month", "1 year", or a date such as 2027-02-01.
"""
import calendar, datetime, fcntl, hashlib, json, os, re, shutil, signal, subprocess, sys, textwrap, time, unicodedata
from ui import PHONE as KEYS_BELOW, UI, width, wide, cut, clean, GREEN, TEXT, DIM, BOLD, AMBER, RED, BLUE, TILE, TILE_ON, PICKED

SIDE, PAGE, PICK, OVER = "48;2;20;26;22", "48;2;14;18;16", "48;2;36;62;40", "48;2;29;37;31"
LINE = "38;2;48;60;50"
COLORS = ["38;2;110;214;88", "38;2;104;176;240", "38;2;236;190;92", "38;2;226;128;168", "38;2;172;142;240", "38;2;86;206;190", "38;2;240;146;96"]
HOME = os.path.expanduser("~")
ROOT = os.environ.get("NOTES_DIR", HOME + "/Notes")
STATE = os.environ.get("NOTES_STATE", HOME + "/.local/share/leet-blocks/state")
DEFAULT = ".default-delete"                                # holds "never" or a length of time
SELF = os.path.realpath(__file__)
TIMES = ["never", "1 day", "1 week", "1 month", "3 months", "1 year"]

# ------------------------------------------------------------------ files

def safe(path):
    """Only Title.md, Section/Title.md and the default setting are ever read or written."""
    parts = path.split("/")
    return path == DEFAULT or (len(parts) < 3 and path.endswith(".md") and not re.search(r"[\x00-\x1f\\]", path)
                               and all(p and p[0] != "." for p in parts))

def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8", errors="replace", newline="") as f:
        return f.read()

def write(path, text, mtime=None):
    full = place(path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    new = os.path.join(os.path.dirname(full), f".new-{os.getpid()}")
    with open(new, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    if mtime:
        os.utime(new, (mtime, mtime))
    if os.path.exists(full):                               # one that only you may read stays so
        shutil.copymode(full, new)
    os.replace(new, full)

def place(path):
    """Where a note is. Never behind a link: those files are no notes."""
    if section(path) and os.path.islink(os.path.join(ROOT, section(path))):
        raise OSError(f"{section(path)} is a link, so it is left alone")
    return os.path.join(ROOT, path)

def remove(path, tidy_up=False):
    os.remove(place(path))
    if tidy_up and section(path):                          # deleted elsewhere: an empty section goes too
        try:
            os.rmdir(os.path.join(ROOT, section(path)))
        except OSError:
            pass

def paths():
    out = []
    for folder in [""] + sections():
        for n in os.listdir(os.path.join(ROOT, folder)):
            p = f"{folder}/{n}" if folder else n
            if n.endswith(".md") and safe(p) and os.path.isfile(os.path.join(ROOT, p)):
                out.append(p)
    return out

def sections():
    os.makedirs(ROOT, exist_ok=True)
    return sorted((n for n in os.listdir(ROOT) if n[0] != "." and os.path.isdir(os.path.join(ROOT, n)) and not os.path.islink(os.path.join(ROOT, n))), key=str.lower)      # a link leads to files that are no notes

def title(path):
    return os.path.basename(path)[:-3]

def section(path):
    return os.path.dirname(path)

def name_ok(s):
    s = unicodedata.normalize("NFC", re.sub(r"\s+", " ", re.sub(r'[\x00-\x1f\x7f/\\:*?"<>|]', " ", s))).strip(" .")
    while len(s.encode()) > 180:
        s = s[:-1]
    return s

def free(folder, name):
    """A path no note uses yet. Upper and lower case count as the same, as on a Mac."""
    used, n, k = {p.lower() for p in paths()}, name, 2
    while (f"{folder}/{n}.md" if folder else f"{n}.md").lower() in used:
        n, k = f"{name} {k}", k + 1
    return f"{folder}/{n}.md" if folder else f"{n}.md"

def split(text):
    """A note's deletion date (or None) and its words. The date is kept in a small header."""
    m = re.match(r"---\n((?:[\w-]+:.*\n)*)---\n?", text)
    d = m and re.search(r"^delete-after: *(\d{4}-\d\d-\d\d) *$", m[1], re.M)
    try:
        day = datetime.date(*map(int, d[1].split("-"))) if d else None
    except ValueError:
        day = None
    return day, text[m.end():] if day else text

def join(day, body):
    return (f"---\ndelete-after: {day}\n---\n" if day else "") + body

def parse_time(s, today=None):
    """"2 weeks" or a date -> the last day the note is kept. "never" -> None."""
    today = today or datetime.date.today()
    s = re.sub(r"^(after|in|on|for) ", "", s.strip().lower())
    if s in ("never", "no", "off", "none", "keep"):
        return None
    m = re.match(r"(\d{4})-(\d\d?)-(\d\d?)$", s)
    if m:
        day = datetime.date(*map(int, m.groups()))         # ValueError if there is no such day
        if day < today:
            raise ValueError("that day has passed")
        return day
    m = re.match(r"(an?|\d{1,4})? *(d|day|w|week|m|month|y|year)s?$", s)
    if not m:
        raise ValueError(f"not a time: {s}. Try 2 weeks, 1 month, 2027-02-01 or never")
    n, u = 1 if m[1] in (None, "a", "an") else int(m[1]), m[2][0]
    if n < 1:
        raise ValueError("use 1 or more")
    if u in "dw":
        return today + datetime.timedelta(days=n * (7 if u == "w" else 1))
    months = today.year * 12 + today.month - 1 + n * (12 if u == "y" else 1)
    y, mo = divmod(months, 12)
    return datetime.date(y, mo + 1, min(today.day, calendar.monthrange(y, mo + 1)[1]))

def default():
    try:
        s = read(DEFAULT).strip()
        parse_time(s)
        return s
    except (OSError, ValueError):
        return "never"

def set_default(s):
    parse_time(s)
    if re.match(r"\d{4}-", s):
        raise ValueError("a length of time, such as 1 month, or never")
    write(DEFAULT, s.strip().lower() + "\n")

def day_text(day):
    return f"{day:%b} {day.day}" + (f", {day.year}" if day.year != datetime.date.today().year else "")

def tidy():
    """Delete the notes whose last day has passed."""
    gone = []
    for p in paths():
        try:
            day, _ = split(read(p))
            if day and datetime.date.today() > day:
                remove(p)
                gone.append(p)
        except OSError:
            pass
    return gone

def create(name, folder="", body="", when=None):
    day = parse_time(default() if when is None else when)
    folder = next((s for s in sections() if s.lower() == name_ok(folder).lower()), name_ok(folder))
    p = free(folder, name_ok(name) or f"Note {datetime.datetime.now():%b %d %H.%M}")
    write(p, join(day, body))
    return p

def set_day(p, day):
    write(p, join(day, split(read(p))[1]))

def move(p, folder, name=None):
    folder, name = name_ok(folder), name_ok(name or title(p))
    folder = next((s for s in sections() if s.lower() == folder.lower()), folder)
    to = f"{folder}/{name}.md" if folder else f"{name}.md"
    if to == p:
        return p
    if to.lower() != p.lower():
        to = free(folder, name)
    if folder:
        os.makedirs(os.path.join(ROOT, folder), exist_ok=True)
    os.rename(os.path.join(ROOT, p), os.path.join(ROOT, to))
    return to

def recase(old, new):
    """The same note, its name or section written in other capitals. On a Mac both are one file, so nothing may be deleted."""
    a, b = section(old), section(new)
    if a != b and a in sections() and b not in sections():
        os.rename(os.path.join(ROOT, a), os.path.join(ROOT, b))
        old = f"{b}/{os.path.basename(old)}"
    if old != new:
        os.rename(os.path.join(ROOT, old), os.path.join(ROOT, new))

def rename_section(s, to):
    """The whole folder, or its notes into a section that is there already. Returns {note: where it is now}."""
    have, notes = next((x for x in sections() if x != s and x.lower() == to.lower()), None), [p for p in paths() if section(p) == s]
    if not have and to:
        os.rename(os.path.join(ROOT, s), os.path.join(ROOT, to))
        return {p: f"{to}/{os.path.basename(p)}" for p in notes}
    now = {p: move(p, have or "") for p in notes}
    try:
        if os.listdir(os.path.join(ROOT, s)) == [".DS_Store"]:
            os.remove(os.path.join(ROOT, s, ".DS_Store"))
        os.rmdir(os.path.join(ROOT, s))
    except OSError:
        pass                                               # something that is not a note is in it
    return now

def find(want):
    all_, w = paths(), want.lower().strip()
    w = w[:-3] if w.endswith(".md") else w
    for test in (lambda p: p[:-3].lower() == w, lambda p: title(p).lower() == w, lambda p: w in p[:-3].lower()):
        hit = [p for p in all_ if test(p)]
        if len(hit) == 1:
            return hit[0]
        if hit:
            sys.exit("notes: more than one note matches:\n" + "\n".join("  " + p[:-3] for p in sorted(hit)))
    sys.exit(f"notes: no note matches {want}. See: notes list")

def search(words):
    ws, out = words.lower().split(), []
    for p in paths():
        try:
            text = split(read(p))[1]
        except OSError:
            continue
        if all(w in (p[:-3] + "\n" + text).lower() for w in ws):
            out.append((p, next((l.strip() for l in text.split("\n") if any(w in l.lower() for w in ws)), "")))
    return sorted(out, key=lambda r: r[0].lower())

# ------------------------------------------------------------------- sync
# The MacBook Air keeps the main copy. Each other computer remembers what every note
# was at the last exchange, so the Air can tell who changed what. When both sides
# changed a note, both versions are kept.

def digest(text):
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()[:24]

def here():
    try:
        return open(HOME + "/.config/ghostty/here").read().strip()
    except OSError:
        return ""

def snapshot():
    out = {}
    for p in paths() + [DEFAULT]:
        try:
            out[p] = [read(p), os.path.getmtime(os.path.join(ROOT, p))]
        except FileNotFoundError:                          # any other fault stops the exchange: a note we can't read is not a deleted one
            pass
    return out

def hub(get, put):
    """The Air's side: take the other computer's changes, then send back everything."""
    m = json.loads(get())
    ch = m["changes"]
    for p in [p for p, c in ch.items() if c[1] is None and safe(p)]:      # gone, and there again in other capitals: a new name
        q = next((q for q, c in ch.items() if q != p and c[1] is not None and q.lower() == p.lower() and safe(q)), None)
        if q:
            ch[q][0] = ch.pop(p)[0]
            if p in paths() and q not in paths():
                recase(p, q)
    now = snapshot()
    for p, (base, text, mtime) in m["changes"].items():
        if not safe(p):
            continue
        same = next((q for q in now if q.lower() == p.lower()), p)      # Linux allows both Note and note
        have = digest(now[same][0]) if same in now else None
        if have == (digest(text) if text is not None else None):
            continue
        if have == base:
            if text is None:
                remove(same, True)
            else:
                write(p, text, mtime)
        elif text is None:                                 # deleted there, changed here: keep it
            continue
        elif have is None:                                 # changed there, deleted here: keep it
            write(p, text, mtime)
        elif p != DEFAULT:
            write(free(section(p), f"{title(p)} (from {name_ok(m['name']) or 'another computer'})"), text, mtime)
    tidy()
    put(json.dumps({"files": snapshot()}))

def peer(get, put):
    """The other computer's side."""
    file = STATE + "/last-exchange.json"
    try:
        base = json.load(open(file))
    except (OSError, ValueError):
        base = {}
    if not os.path.isdir(ROOT):                            # a lost folder is not a wish to delete everything
        base = {}
    mine = snapshot()
    changes = {p: [base.get(p), t, m] for p, (t, m) in mine.items() if base.get(p) != digest(t)}
    changes.update({p: [h, None, 0] for p, h in base.items() if p not in mine})
    put(json.dumps({"name": here(), "changes": changes}))
    files, new = json.loads(get())["files"], {}
    if len(mine) > 1 and not any(p.endswith(".md") for p in files):      # the other side lost its whole folder: keep ours, and send it all next time
        os.path.exists(file) and os.unlink(file)
        return
    for p in [p for p in mine if p not in files]:          # the same note in other capitals
        q = next((q for q in files if q.lower() == p.lower() and safe(q)), None)
        if q and q not in mine:
            if p in paths() and q not in paths():
                recase(p, q)
            mine[q] = mine.pop(p)
            if p in base:
                base[q] = base.pop(p)
    for p, (text, mtime) in files.items():
        if not safe(p):
            continue
        try:
            now = read(p)
        except OSError:
            now = None
        if now != (mine[p][0] if p in mine else None):     # written to while we were talking: next time
            if p in mine and text == mine[p][0]:
                new[p] = digest(text)
            elif p in base:
                new[p] = base[p]
            continue
        if now != text:
            write(p, text, mtime)
        new[p] = digest(text)
    for p in mine:
        if p not in files:
            try:
                if read(p) == mine[p][0]:
                    remove(p, True)
            except OSError:
                pass
    os.makedirs(STATE, exist_ok=True)
    with open(file + ".new", "w") as f:
        json.dump(new, f)
    os.replace(file + ".new", file)

SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=3"]
THERE = "python3 .local/share/leet-blocks/notes.py "

def talk(command, side):
    """Run the other computer's half through ssh and ours here."""
    p = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    def put(s):
        p.stdin.write(s + "\n")
        p.stdin.flush()
    try:
        side(p.stdout.readline, put)
        p.stdin.close()
        return p.wait(20) == 0
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        p.kill()
        return False

def sync(wait=False):
    """Returns {computer: did it work}. Quietly does nothing if another exchange is running."""
    if os.environ.get("NOTES_DIR"):
        return {}
    os.makedirs(STATE, exist_ok=True)
    with open(STATE + "/lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except OSError:
            return {}
        tidy()
        try:                                               # names from ~/.ssh/config, one on each line; notes must be installed there too
            hosts = open(os.path.expanduser("~/.config/ghostty/notes-computers")).read().split()
        except OSError:
            hosts = []
        return {h: talk(SSH + [h, THERE + "_peer"], hub) for h in hosts}

def answer(side):
    """Called over ssh by the other computer."""
    os.makedirs(STATE, exist_ok=True)
    with open(STATE + "/lock-answer", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        def put(s):
            sys.stdout.write(s + "\n")
            sys.stdout.flush()
        side(sys.stdin.readline, put)

def sync_soon():
    if os.environ.get("NOTES_DIR"):                        # a test folder stays here
        return
    subprocess.Popen([sys.executable, SELF, "sync", "-q"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)

# --------------------------------------------------------------- markdown

CHECK = re.compile(r"(\s*[-*+] )\[([ xX])\] ?(.*)")

def spans(text, style=TEXT):
    """[(words, style)] for bold, italic, code and links."""
    out, at = [], 0
    for m in re.finditer(r"`([^`]+)`|\*\*(.+?)\*\*|__(.+?)__|~~(.+?)~~|(?<![\w*])\*([^\s*](?:[^*]*[^\s*])?)\*(?![\w*])|(?<!\w)_([^_\s](?:[^_]*[^_\s])?)_(?!\w)|\[([^\]]+)\]\(([^)\s]+)\)|https?://[^\s)>]+", text):
        if m.start() > at:
            out.append((text[at:m.start()], style))
        code, b1, b2, gone, i1, i2, label, url = m.groups()
        if code: out.append((code, f"{AMBER};{TILE}"))
        elif b1 or b2: out += spans(b1 or b2, "1;" + BOLD)
        elif gone: out.append((gone, "9;" + DIM))
        elif i1 or i2: out += spans(i1 or i2, "3;" + style)
        elif label: out += [(label, "4;" + BLUE), (f" ({url})", DIM)] if label != url else [(url, "4;" + BLUE)]
        else: out.append((m[0], "4;" + BLUE))
        at = m.end()
    return out + ([(text[at:], style)] if at < len(text) else [])

def flow(parts, room, first="", rest="", mark=GREEN):
    """Wrap styled words to the room there is. Each line is [(words, style)]."""
    lines, line, used = [], [(first, mark)], width(first)
    empty = True
    for text, style in parts:
        for word in re.findall(r"\s+|[^\s]+", text):
            while word:
                if used + width(word) <= room:
                    if not (empty and word.isspace() and lines):
                        line.append((word, style)); used += width(word); empty = empty and word.isspace()
                    word = ""
                elif word.isspace():
                    word = ""
                    lines.append(line); line, used, empty = [(rest, mark)], width(rest), True
                elif not empty:
                    lines.append(line); line, used, empty = [(rest, mark)], width(rest), True
                else:                                      # longer than a whole line
                    k = 1
                    while k < len(word) and used + width(word[:k + 1]) <= room:
                        k += 1
                    line.append((word[:k], style)); word = word[k:]
                    lines.append(line); line, used, empty = [(rest, mark)], width(rest), True
    return lines + [line]

def render(body, room):
    """[(line, number of the source line if it is a checkbox, number of the source line)]"""
    out, code, src = [], False, []
    for n, l in enumerate(body.split("\n")):
        src += [n - 1] * (len(out) - len(src))
        l = l.replace("\t", "    ").rstrip()
        if re.match(r"\s*(```|~~~)", l):
            code = not code
            continue
        if code:
            out += [([("  ", ""), (part + " " * max(0, room - 2 - width(part)), f"{AMBER};{TILE}")], None)
                    for part in [l[i:i + max(1, room - 2)] for i in range(0, len(l) or 1, max(1, room - 2))]]
            continue
        h, c = re.match(r"(#{1,6})\s+(.*)", l), CHECK.match(l)
        b, q = re.match(r"(\s*)([-*+]|\d+[.)])\s+(.*)", l), re.match(r"\s*>\s?(.*)", l)
        if h:
            if out and any(s.strip() for s, _ in out[-1][0]):
                out.append(([], None))
            out += [(x, None) for x in flow(spans(h[2], "1;" + (GREEN if len(h[1]) < 3 else BOLD)), room)]
        elif re.match(r"\s*([-*_])\s*(\1\s*){2,}$", l):
            out.append(([("─" * room, LINE)], None))
        elif c:
            pad, on = " " * min(8, len(c[1]) - 2), c[2] != " "
            parts = spans(c[3], "9;" + DIM if on else TEXT)
            for x in flow(parts, room, pad + ("■ " if on else "□ "), pad + "  ", DIM if on else GREEN):
                out.append((x, n))
        elif b:
            pad = " " * min(12, len(b[1])) + ("• " if b[2] in "-*+" else b[2] + " ")
            out += [(x, None) for x in flow(spans(b[3]), room, pad, " " * width(pad))]
        elif q:
            out += [(x, None) for x in flow(spans(q[1], "3;" + TEXT), room, "▌ ", "▌ ")]
        else:
            out += [(x, None) for x in flow(spans(l), room)]
    src += [body.count("\n")] * (len(out) - len(src))
    return [(l, box, n) for (l, box), n in zip(out, src)]

def styles(l):
    """The style of each letter of a line while it is being written: marks are dim, words look finished."""
    h, c = re.match(r"#{1,6} ", l), CHECK.match(l)
    out = ["1;" + (GREEN if h and h.end() < 4 else BOLD) if h else "9;" + DIM if c and c[2] != " " else TEXT] * len(l)
    m = h or re.match(r"\s*([-*+] \[[ xX]\]|[-*+]|\d+[.)]|>)(?= |$)", l)
    if m:
        out[:m.end()] = [DIM if h or c and c[2] != " " else GREEN] * m.end()
    for m in re.finditer(r"`[^`]+`|\*\*.+?\*\*|https?://[^\s)>]+", l):
        a, b = m.span()
        k = 2 if m[0][0] == "*" else 1 if m[0][0] == "`" else 0
        out[a:b] = [DIM] * k + [AMBER if k == 1 else "1;" + BOLD if k else "4;" + BLUE] * (b - a - 2 * k) + [DIM] * k
    return out

# ----------------------------------------------------------------- editor

class Editor:
    """Plain Markdown, wrapped at words, with the cursor where you click."""
    def __init__(self, text):
        self.lines, self.r, self.c = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ").split("\n"), 0, 0
        self.r = len(self.lines) - 1
        self.c = len(self.lines[-1])
        self.whole = False                                 # everything is selected
        self.undo, self.redo, self.kind, self.goal, self.top = [], [], None, None, 0

    def text(self):
        return "\n".join(self.lines)

    def keep(self, kind):
        """Remember this state for Undo. Typing in one go is one step."""
        if kind != self.kind or kind == "other":
            self.undo = self.undo[-199:] + [(self.lines[:], self.r, self.c)]
        self.kind, self.redo = kind, []

    def back(self, a, b):
        if a:
            b.append((self.lines[:], self.r, self.c))
            self.lines, self.r, self.c = a.pop()
            self.kind = None

    def insert(self, s, kind="other"):
        self.keep(kind)
        l = self.lines[self.r]
        new = (l[:self.c] + s).split("\n")
        tail, self.c = l[self.c:], len(new[-1])
        new[-1] += tail
        self.lines[self.r:self.r + 1] = new
        self.r += len(new) - 1

    def cut(self, r, c):
        """Remove from (r, c) up to the cursor."""
        self.lines[r:self.r + 1] = [self.lines[r][:c] + self.lines[self.r][self.c:]]
        self.r, self.c = r, c

    def rows(self, room):
        """[(line, start, end)] as they appear on the screen."""
        out = []
        for r, l in enumerate(self.lines):
            start, used, space, i = 0, 0, 0, 0
            while i < len(l):
                n = wide(l[i])
                if used + n > room and i > start:
                    end = space if space > start else i
                    out.append((r, start, end))
                    start = i = end
                    used = 0
                    continue
                used += n
                i += 1
                if l[i - 1] == " ":
                    space = i
            out.append((r, start, len(l)))
        return out

    def where(self, rows):
        return max(i for i, (r, a, _) in enumerate(rows) if r == self.r and a <= self.c)

    def column(self, r, a, b, x):
        """The place in the text at x cells from the left of a row."""
        l, c = self.lines[r], a
        while c < b and x >= wide(l[c]):
            x -= wide(l[c])
            c += 1
        return c - (c == b and b < len(l) and c > a)

    def key(self, k, room, high):
        l, rows = self.lines[self.r], self.rows(room)
        i = self.where(rows)
        if k not in ("up", "down", "pageup", "pagedown"):
            self.goal = None
        if k == "enter":
            m = re.match(r"(\s*)(?:([-*+] )(\[[ xX]\] )?|(\d+)([.)] ))", l)
            if m and self.c == len(l) and not l[m.end():].strip():   # an empty item ends the list
                self.keep("other")
                self.lines[self.r], self.c = "", 0
            else:
                more = m and self.c >= m.end() and m[1] + ((m[2] + ("[ ] " if m[3] else "")) if m[2] else f"{int(m[4]) + 1}{m[5]}") or ""
                self.insert("\n" + more)
        elif k == "tab":
            self.keep("other")
            self.lines[self.r], self.c = "  " + l, self.c + 2
        elif k == "backtab":
            n = min(2, len(l) - len(l.lstrip(" ")))
            self.keep("other")
            self.lines[self.r], self.c = l[n:], max(0, self.c - n)
        elif k == "backspace" and (self.c or self.r):
            self.keep("erase")
            self.cut(*((self.r, self.c - 1) if self.c else (self.r - 1, len(self.lines[self.r - 1]))))
        elif k in ("wordback", "ctrl-w") and self.c:
            self.keep("other")
            self.cut(self.r, len(re.sub(r"\S+\s*$|\s+$", "", l[:self.c])))
        elif k == "ctrl-u" and self.c:
            self.keep("other")
            self.cut(self.r, 0)
        elif k == "delete" and (self.c < len(l) or self.r + 1 < len(self.lines)):
            self.keep("erase")
            c, r = self.c, self.r
            self.r, self.c = (r, c + 1) if c < len(l) else (r + 1, 0)
            self.cut(r, c)
        elif k == "ctrl-z":
            self.back(self.undo, self.redo)
        elif k == "ctrl-y":
            self.back(self.redo, self.undo)
        elif k == "left" and (self.c or self.r):
            self.r, self.c = (self.r, self.c - 1) if self.c else (self.r - 1, len(self.lines[self.r - 1]))
        elif k == "right" and (self.c < len(l) or self.r + 1 < len(self.lines)):
            self.r, self.c = (self.r, self.c + 1) if self.c < len(l) else (self.r + 1, 0)
        elif k == "wordleft":
            self.c = len(re.sub(r"\S+\s*$|\s+$", "", l[:self.c]))
        elif k == "wordright":
            self.c += re.match(r"\s*\S*", l[self.c:]).end()
        elif k in ("home", "ctrl-a"):
            self.c = rows[i][1]
        elif k in ("end", "ctrl-e"):
            self.c = self.column(*rows[i], 10 ** 6)
        elif k in ("up", "down", "pageup", "pagedown"):
            if self.goal is None:
                self.goal = width(l[rows[i][1]:self.c])
            j = max(0, min(len(rows) - 1, i + {"up": -1, "down": 1, "pageup": -high, "pagedown": high}[k]))
            self.r, self.c = rows[j][0], self.column(*rows[j], self.goal)
        if k not in ("backspace", "delete"):
            self.kind = None

    def mark(self, start):
        """Turn the current line into a heading, a list item or a checkbox, or back."""
        self.keep("other")
        l = self.lines[self.r]
        old = re.match(r"\s*(#{1,6} |[-*+] \[[ xX]\] |[-*+] )?", l)[0]
        new = "" if old == start else start
        self.lines[self.r] = new + l[len(old):]
        self.c = max(len(new), self.c + len(new) - len(old))

    def bold(self):
        """The word at the cursor in bold; between words, a place to type bold words."""
        self.keep("other")
        l = self.lines[self.r]
        w = next((m for m in re.finditer(r"[^\s*]+", l) if m.start() <= self.c <= m.end()), None)
        a, b = w.span() if w else (self.c, self.c)
        if w and l[:a].endswith("**") and l[b:].startswith("**"):
            self.lines[self.r], self.c = l[:a - 2] + l[a:b] + l[b + 2:], self.c - 2
        else:
            self.lines[self.r], self.c = l[:a] + "**" + l[a:b] + "**" + l[b:], self.c + 2

# ----------------------------------------------------------------- screen

WELCOME = ["Nothing here yet.", "", "+ New makes a note.", "A section keeps one subject", "together, like Math or Ideas."]

def ago(t):
    a = age(t)
    return "just now" if a == "now" else a + " ago" if a[0].isdigit() else a

def age(t):
    s = max(0, time.time() - t)
    if s < 60: return "now"
    if s < 3600: return f"{int(s // 60)}m"
    if s < 86400: return f"{int(s // 3600)}h"
    if s < 7 * 86400: return f"{int(s // 86400)}d"
    return day_text(datetime.date.fromtimestamp(t))

class App:
    def __init__(self, ui):
        self.ui, self.sel, self.pane, self.ed = ui, None, "list", None
        self.shut, self.words, self.top, self.scroll = set(), "", 0, 0
        self.said, self.said_at, self.looked, self.synced, self.follow = "", 0, 0, time.time(), False
        self.cache, self.finding, self.colors = {}, False, {}

    def say(self, s):
        self.said, self.said_at = s, time.time()

    # ---- the notes on disk
    def look(self, now=False):
        if not now and time.time() - self.looked < 0.4:
            return
        self.looked, fresh = time.time(), {}
        for p in paths():
            try:
                st = os.stat(os.path.join(ROOT, p))
                key = (st.st_mtime_ns, st.st_size)
                old = self.cache.get(p)
                if old and old[0] == key:
                    fresh[p] = old
                else:
                    day, body = split(read(p))
                    first = next((re.sub(r"^[\s#>*+-]+(\[[ xX]\])?\s*|[*`_]{1,2}", "", l) for l in body.split("\n") if l.strip()), "")
                    fresh[p] = (key, day, body, first)
            except OSError:
                pass
        self.cache = fresh
        if self.sel not in fresh and not self.ed:
            self.sel = None
            self.pane = "list"
        if self.sel is None and fresh and not self.ed:
            self.sel = max(fresh, key=lambda p: fresh[p][0][0])

    def rows(self):
        """What the list shows: ("section", name, how many) and ("note", path, words under it)."""
        new = lambda ps: sorted(ps, key=lambda p: -self.cache[p][0][0])
        if self.words:
            return [("note", p, s) for p, s in search(self.words) if p in self.cache]
        out = [("note", p, self.cache[p][3]) for p in new([p for p in self.cache if not section(p)])]
        for s in sections():
            mine = new([p for p in self.cache if section(p) == s])
            out.append(("section", s, len(mine)))
            if s not in self.shut:
                out += [("note", p, self.cache[p][3]) for p in mine]
        return out

    # ---- drawing
    def single(self):
        """One thing at a time: the list or a note."""
        return self.ui.touch or self.ui.w < 70

    def left(self):
        return max(27, min(38, self.ui.w * 36 // 100))

    def draw(self):
        ui = self.ui
        ui.frame()
        if self.single():
            note = self.pane == "note" or self.ed
            ui.fill(0, 0, ui.w, ui.h, PAGE if note else SIDE)
            (self.draw_note if note else self.draw_list)(0, ui.w)
        else:
            left = self.left()
            ui.fill(0, 0, left, ui.h, SIDE)
            ui.fill(left, 0, ui.w - left, ui.h, PAGE)
            self.draw_list(0, left)
            self.draw_note(left, ui.w - left)
        if self.said and time.time() - self.said_at < 4:
            text = f"  {cut(self.said, ui.w - 6)}  "
            ui.put(ui.w - width(text) - (0 if ui.touch else 2), 0 if ui.touch else ui.h - 2, text, f"1;{BOLD};{TILE_ON}")
        ui.flush()

    def color(self, folder):
        """Each section keeps its own colour."""
        if folder not in self.colors:                      # and no two are alike while there are colours left
            self.colors, used = {"": DIM}, set()
            for s in sections():
                i = int(digest(s.lower()), 16) % len(COLORS)
                while i in used and len(used) < len(COLORS):
                    i = (i + 1) % len(COLORS)
                used.add(i)
                self.colors[s] = COLORS[i]
        return self.colors.get(folder, DIM)

    def default_label(self):
        d = default()
        return "New notes: " + ("never deleted" if d == "never" else "deleted after " + d)

    def draw_list(self, x, w):
        ui, t = self.ui, self.ui.touch
        ui.put(x + 2, 1, "Notes", "1;" + BOLD)
        if t:
            many = f"{len(self.cache)} note{'s' * (len(self.cache) != 1)}"
            ui.put(x + w - width(many) - 2, 1, many, DIM)
        else:
            ui.button(x + w - 8, 1, "+ New", "new")
        # the search field: the list narrows while you type
        ui.fill(x + 2, 3, w - 4, 1, TILE)
        if self.words or self.finding:
            end = ui.put(x + 3, 3, self.words[-(w - 11):], TEXT)
            if self.finding:
                ui.cursor = (end, 3)
        else:
            ui.put(x + 3, 3, "Search", DIM)
        ui.hit(x, 2, w, "search", 3 if t else 2)
        if self.words or self.finding:
            ui.put(x + w - 5, 3, " × ", "1;" + AMBER)
            ui.hit(x + w - 6, 2, 6, "clear", 3 if t else 2)
        y, rows, lines = 5, self.rows(), []
        if t:
            end = ui.h - 4
            ui.bar([("+ New note", "new"), ("Search", "search"), ("More", "more")])
        else:
            end = ui.h - 4
            ui.put(x + 2, ui.h - 3, "◷", GREEN)
            ui.link(x + 4, ui.h - 3, cut(self.default_label(), w - 5), "default")
            ui.link(x + 2, ui.h - 2, "+ New section", "newsection")
            ui.link(x + w - 7, ui.h - 2, "Close", "quit")
        for i, r in enumerate(rows):
            if r[0] == "section" and i and not (t and rows[i - 1][0] == "note"):
                lines.append((None, 0))
            lines += [(i, k) for k in range(3 if t else 2 if self.words and r[0] == "note" else 1)]
            if r[0] == "section" and t:
                lines.pop()
        high = max(1, end - y)
        if self.follow:                                    # keep the chosen note in view after a key
            at = [k for k, (i, _) in enumerate(lines) if i is not None and rows[i][:2] == ("note", self.sel)]
            if at:
                self.top = max(min(self.top, at[0]), at[-1] - high + 1)
            self.follow = False
        self.top = max(0, min(self.top, len(lines) - high))
        if not rows:
            for k, l in enumerate(["Nothing found."] if self.words else WELCOME):
                ui.put(x + 3, y + 1 + k, l, TEXT if k == 0 else DIM, w - 4)
        for r, (i, k) in enumerate(lines[self.top:self.top + high], y):
            if i is None:
                continue
            kind, name, extra = rows[i]
            if kind == "section":
                if k == 0:
                    over = ui.over(x, r, w)
                    ui.put(x + 2, r, "●" if name not in self.shut else "○", self.color(name))
                    ui.put(x + 4, r, name, "1;" + (BOLD if over else TEXT), w - 14)
                    ui.put(x + w - 8, r, f"{extra:>2}", DIM)
                    ui.put(x + w - 4, r, "+", "1;" + (GREEN if over or t else DIM))
                ui.hit(x, r, w - 6, ("fold", name))
                ui.hit(x + w - 6, r, 6, ("new", name))
                continue
            folder, day = section(name), self.cache[name][1]
            on, over = name == self.sel and not t, ui.over(x, r - k, w, 2 if self.words else 1) and not t
            note = f"◷ {day_text(day)}" if day else age(self.cache[name][0][0] / 1e9)
            label = title(name) + (f"  {folder}" if self.words and folder else "")
            if t:                                          # a card, with its section's colour on the edge
                if k < 2:
                    ui.fill(x + 1, r, w - 2, 1, TILE)
                    ui.put(x + 1, r, "▎", self.color(folder))
                if k == 0:
                    ui.put(x + 3, r, label, "1;" + BOLD, w - width(note) - 7)
                    ui.put(x + w - width(note) - 2, r, note, AMBER if day else DIM)
                elif k == 1:
                    ui.put(x + 3, r, extra or "Empty", DIM, w - 6)
            else:
                pad = 4
                if on or over:
                    ui.fill(x + 1, r, w - 2, 1, PICK if on else OVER)
                if on:
                    ui.put(x + 1, r, "▎", self.color(folder) if folder else GREEN)
                if k == 0:
                    ui.put(x + pad, r, label, "1;" + BOLD if on else TEXT, w - pad - width(note) - 4)
                    ui.put(x + w - width(note) - 2, r, note, AMBER if day else DIM)
                else:
                    ui.put(x + pad, r, extra, DIM, w - pad - 2)
            ui.hit(x, r, w, ("open", name))

    def frame_note(self, x, w):
        """What reading and writing share, so that no word moves when you start to write.
        Returns where the text goes: left edge, first line, end, width."""
        ui, t = self.ui, self.ui.touch
        pad = 2 if t or w < 50 else 4
        ui.put(x + pad, 1, title(self.sel), "1;" + BOLD, w - 2 * pad - (0 if t else 18))
        ui.put(x + pad, 3, "─" * (w - 2 * pad), LINE)
        return x + pad, 5, ui.h - (4 if t else 1), max(4, min(w - 2 * pad, 88))

    def draw_note(self, x, w):
        ui, t, p = self.ui, self.ui.touch, self.sel
        if self.ed:
            return self.draw_editor(x, w)
        if not p or p not in self.cache:
            for k, l in enumerate(["Choose a note on the left,", "or press + New."] if self.cache else ["Your notes appear here."]):
                ui.put(x + max(2, (w - width(l)) // 2), ui.h // 2 - 1 + k, l, DIM, w - 2)
            return
        key, day, body, _ = self.cache[p]
        left, y, end, room = self.frame_note(x, w)
        folder = section(p)
        at = left
        if folder:
            at = ui.put(at, 2, "● ", self.color(folder))
            at = ui.put(at, 2, folder, TEXT, 20) + 2
        boxes = [CHECK.match(l) for l in body.split("\n")]
        boxes = [b[2] != " " for b in boxes if b]
        for l in [f"{sum(boxes)} of {len(boxes)} done"] * bool(boxes) + ["edited " + ago(key[0] / 1e9)]:
            if at + width(l) < x + w - (20 if not t else 2):
                at = ui.put(at, 2, l, DIM) + 2
        after = day_text(day) if day else "never"
        if t:
            ui.bar([("‹ Back", "back"), ("Edit", "edit"), ("◷ " + (after if day else "Timer"), "when", AMBER if day else GREEN), ("More", "notemore")])
        else:
            if self.single():
                ui.link(left, 0, "‹ Notes", "back", GREEN)
            r = ui.w - (2 if w < 50 else 4)
            ui.button(r - 6, 1, "More", "notemore", DIM)
            ui.button(r - 13, 1, "Edit", "edit")
            label = f"◷ Delete after: {after}"
            if at + width(label) > r:
                label = f"◷ {after}"
            ui.link(r - width(label) - 1, 2, label, "when", AMBER if day else DIM)
        lines = render(body, room)
        while lines and not any(s.strip() for s, _ in lines[-1][0]):
            lines.pop()
        high = max(1, end - y)
        self.scroll = max(0, min(self.scroll, len(lines) - high + (2 if len(lines) > high else 0)))
        ui.hit(x, y, w, "editend", high)
        if not lines:
            ui.put(left, y, f"{'Tap' if t else 'Click'} here to write.", DIM)
        for r, (parts, box, n) in enumerate(lines[self.scroll:self.scroll + high], y):
            at = left
            ui.hit(x, r, w, ("check", box) if box is not None else ("editat", n))
            for s, style in parts:
                at = ui.put(at, r, s, style)
        if len(lines) > high:                              # where you are in a long note
            size = max(1, high * high // len(lines))
            pos = min(high - size, (high - size) * self.scroll // max(1, len(lines) - high))
            for k in range(size):
                ui.put(x + w - 1, y + pos + k, "▐", LINE)

    def draw_editor(self, x, w):
        ui, t, ed = self.ui, self.ui.touch, self.ed
        left, y, end, room = self.frame_note(x, w)
        if t:
            ui.put(left, 2, "No keyboard? Tap its key below." if KEYS_BELOW else "Saves by itself", DIM)
            ui.bar([("Done", "done"), ("H", "mark# "), ("•", "mark- "), ("□", "mark- [ ] "), ("B", "bold"), ("↶", "undo")])
        else:
            r = ui.w - (2 if w < 50 else 4)
            ui.button(r - 6, 1, "Done", "done")
            state = "saving…" if ed.dirty else "saved"
            ui.put(r - 8 - width(state), 1, state, DIM)
            at = left
            for label, action in [("Heading", "mark# "), ("• List", "mark- "), ("□ Checkbox", "mark- [ ] "), ("Bold", "bold"), ("Undo", "undo")]:
                if at + width(label) + 2 <= x + w:
                    at = ui.link(at, 2, label, action, TEXT)
        high = max(1, end - y)
        ed.room, ed.high, ed.at = room, high, (left, y)
        rows = ed.rows(room)
        i = ed.where(rows)
        if ed.follow:
            ed.top = max(min(ed.top, i), i - high + 1)
            ed.follow = False
        ed.top = max(0, min(ed.top, len(rows) - 1))
        for r, (n, a, b) in enumerate(rows[ed.top:ed.top + high], y):
            l, at = ed.lines[n], left
            for ch, style in zip(l[a:b], styles(l)[a:b]):
                at = ui.put(at, r, ch, style + (";" + PICKED if ed.whole else ""))
        ui.hit(x, y, w, "caret", high)
        if ed.top <= i < ed.top + high:
            r, a, _ = rows[i]
            ui.cursor = (min(ui.w - 1, left + width(ed.lines[r][a:ed.c])), y + i - ed.top)

    # ---- doing
    def edit(self):
        if not self.sel:
            return
        disk = read(self.sel)
        day, body = split(disk)
        self.ed = Editor(body)
        self.ed.day, self.ed.disk, self.ed.dirty, self.ed.changed, self.ed.follow = day, disk, False, 0, True
        self.pane = "note"

    def save(self):
        ed = self.ed
        if not ed or not ed.dirty:
            return
        try:
            now = read(self.sel)
        except OSError:
            now = None                                     # deleted elsewhere meanwhile: these words stay
        if now not in (None, ed.disk):
            day, body = split(now)
            if body == split(ed.disk)[1]:                  # only its deletion date changed
                ed.day = day
            else:                                          # changed elsewhere too: keep both
                self.sel = free(section(self.sel), title(self.sel) + " (my edit)")
                self.say("Also changed elsewhere, so both are kept")
        ed.disk = join(ed.day, ed.text())
        write(self.sel, ed.disk)
        ed.dirty = False
        self.look(True)

    def done(self):
        self.save()
        self.ed, self.scroll = None, 0
        sync_soon()

    def leave(self):
        """Stop editing before doing something else."""
        if self.ed:
            self.done()

    def make(self, folder=None):
        self.leave()
        if folder is None:
            folder = section(self.sel) if self.sel and not self.ui.touch else ""
        name = self.ui.ask(f"New note in {folder}" if folder else "New note: its name")
        if name is None:
            return
        self.sel, self.words = create(name, folder), ""
        self.shut.discard(folder)
        self.look(True)
        self.follow = True
        self.edit()

    def new_section(self):
        name = name_ok(self.ui.ask("Name of the new section, like Math or Ideas") or "")
        if name:
            have = next((s for s in sections() if s.lower() == name.lower()), name)
            os.makedirs(os.path.join(ROOT, have), exist_ok=True)
            self.shut.discard(have)
            return have

    def when(self, question, now, dates=True):
        """Ask for a time. Returns its text, or None."""
        pick = self.ui.choose(question, [(("Never" if x == "never" else f"After {x}") + ("  (now)" if x == now else ""), x) for x in TIMES] + [("Another time" + (" or date" if dates else "") + "…", "other")])
        while pick == "other":
            s = self.ui.ask("Delete after", hint="like 2 weeks" + (" or 2027-02-01" if dates else ""))
            if not s:
                return None
            try:
                parse_time(s)
                if dates or not re.match(r"\d{4}-", s):
                    return s
                self.say("Use a length of time, like 2 weeks")
            except (ValueError, OverflowError) as e:
                self.say(str(e))
                question = "Not understood. Like 2 weeks" + (", or 2027-02-01" if dates else "")
                pick = self.ui.choose(question, [("Try again", "other"), ("Cancel", None)])
        return pick

    def do(self, a):
        ui, p = self.ui, self.sel
        if a is None:
            return
        if isinstance(a, tuple):
            a, arg = a
            if a == "open":
                self.leave()
                self.sel, self.pane, self.scroll = arg, "note", 0
            elif a == "fold":
                self.shut ^= {arg}
            elif a == "new":
                self.make(arg)
            elif a == "editat":
                self.edit()
                self.ed.r = min(arg, len(self.ed.lines) - 1)
                self.ed.c = len(self.ed.lines[self.ed.r])
            elif a == "check":
                day, body = split(read(p))
                ls = body.split("\n")
                m = CHECK.match(ls[arg]) if arg < len(ls) else None
                if m:
                    ls[arg] = ls[arg][:m.start(2)] + (" " if m[2] != " " else "x") + ls[arg][m.end(2):]
                    write(p, join(day, "\n".join(ls)))
                    self.look(True)
                    self.synced = time.time() - 55         # send it soon, with any others
        elif a == "quit":
            self.leave()
            return True
        elif a == "new":
            self.make()
        elif a == "more":
            pick = ui.choose("Notes", [("New section", "newsection"), (self.default_label(), "default"), ("Rename or remove a section", "sections"), ("Exchange with my computers now", "sync"), ("Close", "quit")])
            return self.do(pick)
        elif a == "newsection":
            self.leave()
            self.new_section()
        elif a == "sections":
            self.leave()
            s = ui.choose("Which section?", [(s, s) for s in sections()]) if sections() else None
            what = s and ui.choose(s, [("Rename", "rename"), ("Remove the section, keep its notes", "remove")])
            to = name_ok(ui.ask("New name", s) or "") if what == "rename" else ""
            have = to and next((x for x in sections() if x != s and x.lower() == to.lower()), None)
            if have and ui.choose(f"There is a section “{have}” already.", [(f"Put the notes of “{s}” into it", 1), ("Cancel", 0)]) != 1:
                return
            if what and (to or what == "remove") and to != s:
                try:
                    now = rename_section(s, to)
                    self.sel = now.get(self.sel, self.sel)
                    if os.path.isdir(os.path.join(ROOT, s)) and (have or not to):
                        self.say(f"“{s}” stays: it holds files that are not notes")
                except OSError as e:
                    self.say(f"Not renamed: {e.strerror}")
                self.look(True)
                sync_soon()
        elif a == "sync":
            sync_soon()
            self.say("Exchanging…")
        elif a == "search":
            self.leave()
            self.finding, self.pane, self.top = True, "list", 0
        elif a == "clear":
            self.words, self.top, self.finding = "", 0, False
        elif a == "editend":
            self.edit()
        elif a == "default":
            pick = self.when("Delete every new note by itself?", default(), False)
            if pick:
                set_default(pick)
                self.say(self.default_label())
                sync_soon()
        elif a == "back":
            self.pane = "list"
        elif a == "edit":
            self.edit()
        elif a == "done":
            self.done()
        elif a == "undo":
            self.ed.back(self.ed.undo, self.ed.redo)
            self.touched()
        elif a == "bold":
            self.ed.bold()
            self.touched()
        elif isinstance(a, str) and a.startswith("mark"):
            self.ed.mark(a[4:])
            self.touched()
        elif p and a == "when":
            pick = self.when("Delete this note by itself?", "never" if not self.cache[p][1] else "")
            if pick:
                set_day(p, parse_time(pick))
                self.look(True)
                day = self.cache[p][1]
                self.say("Deleted after " + day_text(day) if day else "Kept until you delete it")
                sync_soon()
        elif p and a == "notemore":
            return self.do(ui.choose(title(p), [("Rename", "rename"), ("Move to a section", "move"), ("Delete now", "delete")]))
        elif p and a == "rename":
            s = ui.ask("New name", title(p))
            if s and name_ok(s):
                self.sel = move(p, section(p), s)
                self.look(True)
                sync_soon()
        elif p and a == "move":
            to = ui.choose("Move to", [(s, s) for s in sections() if s != section(p)] + [("No section", "")] * bool(section(p)) + [("New section…", None)] )
            if to is None and ui.last_choice is not None:
                to = self.new_section()
            if to is not None:
                self.sel = move(p, to)
                self.look(True)
                sync_soon()
        elif p and a == "delete":
            if ui.choose(f"Delete “{cut(title(p), 24)}” everywhere?", [("Keep it", 0), ("Delete it", 1)]):
                remove(p)
                self.sel, self.pane = None, "list"
                self.look(True)
                sync_soon()

    def touched(self):
        self.ed.dirty, self.ed.changed, self.ed.follow = True, time.time(), True

    def on_edit(self, e):
        ed = self.ed
        if e == ("key", "selectall"):
            ed.whole = bool(ed.text())
            self.ui.copy(ed.text())
            return
        if ed.whole and e[0] in ("text", "paste", "key"):
            ed.whole = False
            if e[0] != "key" or e[1] in ("backspace", "delete"):
                ed.keep("other")
                ed.lines, ed.r, ed.c = [""], 0, 0
                self.touched()
                if e[0] == "key":
                    return
        if e[0] == "text":
            ed.insert(e[1], "type")
            self.touched()
        elif e[0] == "paste":
            ed.insert(clean_paste(e[1]))
            self.touched()
        elif e[0] == "wheel":
            ed.top += e[1]
        elif e[0] == "key":
            if e[1] in ("esc", "ctrl-s", "ctrl-q"):
                self.done()
            elif e[1] == "ctrl-b":
                self.do("bold")
            else:
                old = (ed.lines[:], ed.r)
                ed.key(e[1], ed.room, ed.high)
                ed.follow = True
                if ed.lines != old[0]:
                    self.touched()

    def run(self):
        ui = self.ui
        try:
            while True:
                self.look()
                self.draw()
                e = ui.event(0.5)
                if self.ed and self.ed.dirty and time.time() - self.ed.changed > 1:
                    self.save()
                if time.time() - self.synced > 60:
                    self.synced = time.time()
                    sync_soon()
                if self.ed and not self.ed.dirty:          # changed on another computer, or by Claude
                    try:
                        now = read(self.sel)
                    except OSError:
                        now = self.ed.disk
                    if now != self.ed.disk:
                        r, c, top = self.ed.r, self.ed.c, self.ed.top
                        self.edit()
                        self.ed.r = min(r, len(self.ed.lines) - 1)
                        self.ed.c, self.ed.top, self.ed.follow = min(c, len(self.ed.lines[self.ed.r])), top, False
                if e[0] == "click":
                    a = ui.clicked(e)
                    if a == "caret":
                        ed, (x, y) = self.ed, self.ed.at
                        ed.whole = False
                        rows = ed.rows(ed.room)
                        n, s, b = rows[min(len(rows) - 1, ed.top + max(0, e[2] - y))]
                        ed.r, ed.c, ed.kind, ed.goal = n, ed.column(n, s, b, max(0, e[1] - x)), None, None
                    else:
                        self.finding = False
                        if self.do(a):
                            return
                elif self.ed:
                    if e[0] != "wheel" or self.single() or e[2] >= self.left():
                        self.on_edit(e)
                    else:
                        self.top += e[1]
                elif e[0] == "wheel":
                    if self.pane == "list" and (ui.touch or ui.w < 70) or not (ui.touch or ui.w < 70) and e[2] < self.left():
                        self.top += e[1]
                    else:
                        self.scroll += e[1]
                elif self.finding and e[0] in ("key", "text", "paste"):
                    self.on_find(e)
                elif e[0] in ("key", "text"):
                    if self.on_view(e[1]):
                        return
        finally:
            self.save()
            sync_soon()

    def on_find(self, e):
        k = e[1]
        if e[0] != "key":
            self.words, self.top = self.words + k.replace("\n", " "), 0
        elif k in ("esc", "ctrl-c"):
            self.do("clear")
        elif k == "backspace":
            self.words = self.words[:-1]
        elif k in ("ctrl-u", "wordback", "ctrl-w"):
            self.words = "" if k == "ctrl-u" else re.sub(r"\S+\s*$", "", self.words)
        elif k in ("up", "down"):
            self.on_view(k)
        elif k == "enter":
            found = [r[1] for r in self.rows() if r[0] == "note"]
            self.finding = False
            if found and self.words:
                self.do(("open", self.sel if self.sel in found and not self.single() else found[0]))

    def on_view(self, k):
        single = self.single()
        if k in ("q", "ctrl-c", "ctrl-q"):
            return True
        if k == "esc":
            if self.words and self.pane == "list":
                self.words = ""
            self.pane = "list"
        elif k in ("up", "down") and (self.pane == "list" or not single):
            notes = [r[1] for r in self.rows() if r[0] == "note"]
            if notes:
                i = notes.index(self.sel) + (1 if k == "down" else -1) if self.sel in notes else 0
                self.sel, self.scroll, self.follow = notes[max(0, min(len(notes) - 1, i))], 0, True
        elif k in ("up", "down", "pageup", "pagedown", " "):
            self.scroll += {"up": -1, "down": 1, "pageup": -20}.get(k, 20)
        elif k == "enter":
            if self.pane == "list" and single:
                self.pane = "note"
            else:
                self.edit()
        else:
            self.do({"n": "new", "s": "newsection", "/": "search", "e": "edit", "d": "delete", "t": "when", "r": "rename", "m": "move"}.get(k))

def clean_paste(s):
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", s.replace("\t", "    "))

def open_app():
    os.makedirs(ROOT, exist_ok=True)
    tidy()
    sync_soon()
    with UI("notes") as ui:
        app = App(ui)
        first = os.environ.pop("NOTES_FIRST", "")              # opened from "find anything"
        if first:
            app.look(True)
            app.sel = first if first in app.cache else app.sel
        app.run()

# --------------------------------------------------------------- commands

def main():
    args = sys.argv[1:]
    cmd = args.pop(0) if args else ""
    def flag(name):
        if name in args:
            i = args.index(name)
            if i + 1 >= len(args):
                sys.exit(f"notes: {name} needs a value")
            v = args[i + 1]
            del args[i:i + 2]
            return v
    def need(n, use):
        if len(args) < n:
            sys.exit(f"Use: notes {use}")
    def words(rest):
        return " ".join(rest) if rest else "" if sys.stdin.isatty() else sys.stdin.read().rstrip("\n")
    changed = True
    if cmd == "":
        if sys.stdin.isatty() and sys.stdout.isatty():
            return open_app()
        cmd = "list"
    if cmd == "_hub":
        return answer(hub)
    if cmd == "_peer":
        return answer(peer)
    if cmd in ("list", "show", "search"):
        tidy()
    if cmd == "list":
        changed = False
        for p in sorted((p for p in paths() if not args or section(p).lower() == " ".join(args).lower()), key=str.lower):
            day = split(read(p))[0]
            print(p[:-3] + (f"   (deleted after {day})" if day else ""))
    elif cmd == "show":
        need(1, "show NOTE")
        changed = False
        print(read(find(" ".join(args))).rstrip("\n"))
    elif cmd == "search":
        need(1, "search WORDS")
        changed = False
        for p, l in search(" ".join(args)):
            print(f"{p[:-3]}: {cut(clean(l), 100)}")
    elif cmd == "new":
        folder, when = flag("--in") or "", flag("--delete-after")
        need(1, "new TITLE [--in SECTION] [--delete-after TIME] [TEXT]")
        text = words(args[1:])
        p = create(args[0], folder, text + "\n" if text else "", when)
        day = split(read(p))[0]
        print(f"Made: {p[:-3]}" + (f" (deleted after {day})" if day else ""))
    elif cmd == "add":
        need(1, "add NOTE TEXT")
        p, text = find(args[0]), words(args[1:])
        os.makedirs(STATE, exist_ok=True)
        with open(STATE + "/lock-add", "w") as lock:       # several AIs may add to one note at once
            fcntl.flock(lock, fcntl.LOCK_EX)
            old = read(p)
            write(p, old + ("" if not old or old.endswith("\n") else "\n") + text + "\n")
        print(f"Added to: {p[:-3]}")
    elif cmd == "move":
        need(2, "move NOTE SECTION")
        print("Now: " + move(find(args[0]), args[1])[:-3])
    elif cmd == "delete-after":
        need(2, "delete-after NOTE TIME")
        p, day = find(args[0]), parse_time(" ".join(args[1:]))
        set_day(p, day)
        print(f"{p[:-3]}: " + (f"deleted after {day}" if day else "never deleted by itself"))
    elif cmd == "default":
        if args:
            set_default(" ".join(args))
        changed = bool(args)
        print("New notes: " + ("never deleted by themselves" if default() == "never" else "deleted after " + default()))
    elif cmd == "delete":
        need(1, "delete NOTE")
        p = find(" ".join(args))
        remove(p)
        print(f"Deleted: {p[:-3]}")
    elif cmd == "sync":
        changed = False
        for name, ok in sync(args != ["-q"]).items():
            if args != ["-q"]:
                print(f"{name:<18}{'up to date' if ok else 'not reachable now'}")
    else:
        changed = False
        print(__doc__.strip())
        sys.exit(0 if cmd in ("help", "-h", "--help") else 1)
    if changed and not os.environ.get("NOTES_DIR"):
        sync_soon()

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, OverflowError) as e:
        sys.exit(f"notes: {e}")
    except KeyboardInterrupt:
        pass
