#!/usr/bin/env python3
"""Searches everything said in every chat, with any AI on this computer.

  leet search WORDS           the chats where all these words were said, the best first
  leet search "exact words"   put quotation marks inside the quotes for words side by side: '"login page"'

The index is ~/.local/state/leet-terminal/chats.db. Only you can read it, and it never leaves this computer.
A chat that its AI deletes disappears here too."""
import contextlib, fcntl, glob, json, os, re, shlex, shutil, sqlite3, sys, time

HOME = os.path.expanduser("~")
DB = HOME + "/.local/state/leet-terminal/chats.db"
SKIP = ("<", "Caveat: ", "[Request interrupted", "This session is being continued from a previous conversation")

def words(c):
    if isinstance(c, list):
        c = "\n".join(p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") in ("text", "input_text", "output_text"))
    return c.strip() if isinstance(c, str) else ""

def when(s):
    """Any of the times these programs write, as seconds."""
    if isinstance(s, (int, float)):
        return s / 1000 if s > 1e11 else float(s)
    with contextlib.suppress(ValueError, TypeError):
        import datetime
        return datetime.datetime.fromisoformat(re.sub(r"\.\d+", "", s).replace("Z", "+00:00")).timestamp()
    return 0

# ---- one line of each AI's file: (you?, words, when)
def claude(d):
    if d.get("type") in ("user", "assistant") and not d.get("isMeta") and not d.get("isSidechain") and not d.get("isCompactSummary"):
        return d["type"] == "user", words((d.get("message") or {}).get("content")), when(d.get("timestamp"))

def kiro(d):
    p = d.get("payload") or {}
    if p.get("type") in ("user", "assistant"):
        return p["type"] == "user", words(p.get("content")), when(d.get("timestamp") or p.get("timestamp"))

def codex(d):
    p = d.get("payload") or {}
    if d.get("type") == "response_item" and p.get("type") == "message" and p.get("role") in ("user", "assistant"):
        return p["role"] == "user", words(p.get("content")), when(d.get("timestamp"))

def files():
    """[(AI, its file, id)]"""
    for p in glob.glob(HOME + "/.claude/projects/*/*.jsonl"):
        yield "Claude", p, os.path.basename(p)[:-6]
    for p in glob.glob(HOME + "/.kiro/sessions/*/sess_*/messages.jsonl"):
        yield "Kiro", p, os.path.basename(os.path.dirname(p))
    for p in glob.glob(HOME + "/.codex/sessions/**/*.jsonl", recursive=True):
        m = re.search(r"([0-9a-f]{8}-[0-9a-f-]{27})\.jsonl$", p)
        if m:
            yield "Codex", p, m[1]
    for p in glob.glob(HOME + "/.gemini/tmp/*/chats/session-*.json"):
        yield "Gemini", p, ""

READ = {"Claude": claude, "Kiro": kiro, "Codex": codex}

def about(ai, path, id_):
    """(title, folder, id) as the AI itself keeps them."""
    if ai == "Claude":
        import blocks
        return (*(blocks.chat(path) or ("", "")), id_)
    if ai == "Kiro":
        d = json.load(open(os.path.dirname(path) + "/session.json"))
        if d.get("parentSessionId") or (d.get("title") or "").startswith("Subagent"):
            return "", "", ""
        return d.get("title") or "", (d.get("workspacePaths") or [""])[0], d.get("id", id_)
    if ai == "Codex":
        d = json.loads(open(path, encoding="utf-8", errors="replace").readline())
        return "", (d.get("payload") or {}).get("cwd", ""), id_
    return "", "", id_

def damaged(e):
    """Is this index broken? (Busy or full is another error.) Then it goes: everything in it comes from the chats themselves."""
    if type(e) is not sqlite3.DatabaseError:
        return False
    for end in ("", "-wal", "-shm", "-journal"):
        with contextlib.suppress(OSError):
            os.unlink(DB + end)
    return True

def open_():
    try:
        return open_it()
    except sqlite3.DatabaseError as e:
        if not damaged(e):
            raise
        return open_it()

def open_it():
    os.makedirs(os.path.dirname(DB), mode=0o700, exist_ok=True)
    os.close(os.open(DB, os.O_CREAT | os.O_RDWR, 0o600))
    os.chmod(DB, 0o600)
    db = sqlite3.connect(DB, timeout=10)
    if db.execute("pragma user_version").fetchone()[0] != 1:
        db.executescript("""drop table if exists chat; drop table if exists say;
            create table chat(n integer primary key, path text unique, ai text, id text, title text, folder text, t real, read integer, stamp real);
            create virtual table say using fts5(words, chat unindexed, me unindexed, t unindexed, tokenize="unicode61 remove_diacritics 2");
            pragma user_version = 1;""")
    return db

def fill(budget=60):
    """Read what was said since the last time. Safe to run from several terminals at once."""
    try:
        return fill_it(budget)
    except sqlite3.DatabaseError as e:
        if not damaged(e):
            raise
        return fill_it(budget)

def fill_it(budget):
    db = open_()
    with open(DB + ".lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return db                                      # another one is at it
        end, there = time.time() + budget, set()
        known = {p: (n, r, s) for n, p, r, s in db.execute("select n, path, read, stamp from chat")}
        def age(f):
            with contextlib.suppress(OSError):
                return os.path.getmtime(f[1])
            return 0
        for ai, path, id_ in sorted(files(), key=age, reverse=True):
            there.add(path)
            try:
                st = os.stat(path)
                n, read, stamp = known.get(path, (None, 0, 0))
                if stamp == st.st_mtime or time.time() > end:
                    continue
                if st.st_size < read or ai == "Gemini":    # written anew
                    db.execute("delete from say where chat = ?", (n,))
                    read = 0
                said, title, folder = [], "", ""
                if ai == "Gemini":
                    d = json.load(open(path))
                    id_ = d.get("sessionId", "")
                    said = [(m.get("type") == "user", words(m.get("content")), when(m.get("timestamp"))) for m in d.get("messages", []) if m.get("type") in ("user", "gemini")]
                    with contextlib.suppress(OSError):
                        folder = open(os.path.dirname(os.path.dirname(path)) + "/.project_root").read().strip()
                    read = st.st_size
                else:
                    with open(path, "rb") as f:
                        f.seek(read)
                        for l in f:
                            if not l.endswith(b"\n"):      # still being written
                                break
                            read += len(l)
                            if len(l) > 3_000_000 or b'"user"' not in l and b'"assistant"' not in l:
                                continue
                            with contextlib.suppress(ValueError, AttributeError, KeyError, TypeError):
                                x = READ[ai](json.loads(l))
                                if x and x[1]:
                                    said.append(x)
                    title, folder, id_ = about(ai, path, id_)
                said = [x for x in said if x[1] and not x[1].startswith(SKIP)]
                old = db.execute("select title, t from chat where n = ?", (n,)).fetchone() if n else None
                title = title or (old or [""])[0] or next((" ".join(w.split())[:90] for me, w, _ in said if me), "")
                last = max([t for _, _, t in said] + [(old or [0, 0])[1] or 0]) or st.st_mtime
                if n:
                    db.execute("update chat set id=?, title=?, folder=?, t=?, read=?, stamp=? where n=?", (id_, title, folder, last, read, st.st_mtime, n))
                else:
                    n = db.execute("insert into chat(path, ai, id, title, folder, t, read, stamp) values(?,?,?,?,?,?,?,?)", (path, ai, id_, title, folder, last, read, st.st_mtime)).lastrowid
                db.executemany("insert into say values(?,?,?,?)", [(w[:20000], n, int(me), t or last) for me, w, t in said])
                db.commit()
            except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error) as e:
                if type(e) is sqlite3.DatabaseError:
                    raise
                db.rollback()
        for path, (n, _, _) in known.items():
            if path not in there:
                db.execute("delete from say where chat = ?", (n,)); db.execute("delete from chat where n = ?", (n,))
        db.commit()
    return db

def ask(text):
    """What you typed, for the index: every word must be there; the last may be unfinished; "words in quotes" stay together."""
    parts = [a or b for a, b in re.findall(r'"([^"]+)"|(\S+)', text)]
    parts = [p for p in (" ".join(re.findall(r"\w+", p)) for p in parts) if p]
    return " AND ".join(f'"{p}"*' for p in parts)

def command(ai, id_):
    if ai == "Claude":
        import blocks
        return blocks.chat_command(id_)
    return {"Kiro": "kiro-cli chat --resume-id ", "Codex": "codex resume ", "Gemini": "gemini --resume "}[ai] + shlex.quote(id_)

def search(text, most=20, db=None, again=True):
    """[dict(ai, id, title, folder, t, me, line, times, command)], one for each chat: what you said counts more, and newer first among equals."""
    q = ask(text)
    if not q:
        return []
    db = db or open_()
    found, now = {}, time.time()
    try:
        rows = db.execute("select chat, me, t, snippet(say, 0, char(1), char(2), '…', 14), bm25(say) from say where say match ? order by rank limit 600", (q,)).fetchall()
    except sqlite3.Error as e:
        if again and damaged(e):
            return search(text, most, fill(), False)
        return []
    for n, me, t, line, rank in rows:
        score = -rank * (1.5 if me else 1) + 3 / (1 + (now - (t or 0)) / 86400 / 14)
        if n not in found or score > found[n]["score"]:
            found[n] = dict(score=score, me=bool(me), at=t, line=" ".join(line.split()), times=found.get(n, {}).get("times", 0))
        found[n]["times"] += 1
    parts = q.split(" AND ")
    if len(found) < 5 and len(parts) > 1:                  # the words in different places of one chat
        sets = [{r[0] for r in db.execute("select distinct chat from say where say match ?", (p,))} for p in parts]
        for n in set.intersection(*sets) - set(found):
            me, t, line = db.execute("select me, t, snippet(say, 0, char(1), char(2), '…', 14) from say where say match ? and chat = ? order by rank limit 1", (" OR ".join(parts), n)).fetchone()
            found[n] = dict(score=-5 + 3 / (1 + (now - (t or 0)) / 86400 / 14), me=bool(me), at=t, line=" ".join(line.split()), times=1)
    out = []
    for n, f in sorted(found.items(), key=lambda kv: -(kv[1]["score"] + min(5, kv[1]["times"]) * .3)):
        r = db.execute("select ai, id, title, folder, t from chat where n = ?", (n,)).fetchone()
        if r and r[1] and os.path.isdir(r[3] or "/nowhere"):
            out.append({**f, "ai": r[0], "id": r[1], "title": r[2], "folder": r[3], "t": f["at"] or r[4], "command": command(r[0], r[1])})
        if len(out) >= most:
            break
    return out

def main(a):
    if not a or a[0] in ("-h", "--help"):
        return print(__doc__)
    import blocks
    from ui import clean, cut
    if not os.path.exists(DB) and sys.stderr.isatty():
        print("Reading your chats for the first time…", file=sys.stderr)
    found = search(" ".join(a), 12, fill())
    if not found:
        return print("No chat has those words. Try fewer, or another word.")
    w = min(110, shutil.get_terminal_size((100, 20)).columns)
    tty = sys.stdout.isatty()
    c = lambda code, s: f"\x1b[{code}m{s}\x1b[0m" if tty else s
    for i, f in enumerate(found, 1):
        line = clean(f["line"].replace("\x01", "⟦").replace("\x02", "⟧"))
        print(f"{c('1;32', f'{i:>2}')} {c('1', cut(clean(f['title']), w - 40))}  {c('2', os.path.basename(f['folder']) + ' · ' + f['ai'] + ' · ' + blocks.ago(f['t']))}")
        print("   " + ("you: " if f["me"] else f["ai"] + ": ") + re.sub("⟦(.*?)⟧", lambda m: c("1;33", m[1]), line))
    if not (tty and sys.stdin.isatty()):
        return
    try:
        n = input("\nWhich one do you want to go back into? Its number, or Return for none: ").strip()
    except (EOFError, KeyboardInterrupt):
        return print()
    if n.isdigit() and 0 < int(n) <= len(found):
        f = found[int(n) - 1]
        os.chdir(f["folder"])
        if sys.platform != "darwin":
            blocks.become(f["command"])
        shell = os.environ.get("SHELL", "/bin/bash")
        os.execv(shell, [shell, "-lic", f["command"]])

if __name__ == "__main__":
    main(sys.argv[1:])
