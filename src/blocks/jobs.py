#!/usr/bin/env python3
"""The job queue: work for Claude that starts by itself when your limit has room, one job at a time.

  leet queue                    the page: type a job, then Return
  leet queue add "WORDS"        a job for the project you are in
     --look                     it may only read and answer, not change files
     --reset                    keep it for after the next reset, even if there is room now
  leet queue list|now N|stop N|again N|delete N|open N       the same by typing (N from the list)
  leet queue pause|go           start nothing new; go on

A job may read and change files in its project. Anything else that would normally ask you is refused, and the
job then says what it needed. "leet undo" puts its changes back. The computer has to be awake.
Kept in ~/.config/ghostty/jobs.json."""
import contextlib, fcntl, json, os, re, shlex, shutil, signal, sqlite3, subprocess, sys, time, uuid
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

HOME = os.path.expanduser("~")
FILE = HOME + "/.config/ghostty/jobs.json"
LOGS = HOME + "/.local/state/leet-terminal/jobs/"
FULL, WEEK = 80, 95                                        # percent: above this a job waits for the reset
RULES = ("You are working unattended from a job queue: nobody can answer questions. Make sensible choices and say which. "
         "Never push, publish, send, buy or delete anything unless the job asks for exactly that. If something you need is refused, "
         "do the rest and say what is missing. End with a summary of at most five short lines: what you did, what you checked, what is left.")

def read():
    try:
        with open(FILE, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("items"), list):
            return d
        raise ValueError("not a job list")
    except FileNotFoundError:
        return {"items": []}

@contextlib.contextmanager
def change():
    """Read, change and write as one step. A file that cannot be read stops this, and stays as it is."""
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        d = read()
        yield d
        with open(os.open(FILE + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(FILE + ".new", FILE)

def edit(id_, **new):
    with change() as d:
        for i in d["items"]:
            if i["id"] == id_:
                i.update(new)

def get(id_):
    return next((i for i in read()["items"] if i["id"] == id_), None)

def born(pid):
    """When a program started. After a restart another one may have its number, but not this."""
    with contextlib.suppress(OSError, IndexError):         # Linux; its ps works the time out, and can be a second off
        with open(f"/proc/{pid}/stat") as f, open("/proc/sys/kernel/random/boot_id") as boot:
            return boot.read().strip() + " " + f.read().rsplit(")", 1)[1].split()[19]
    p = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C", "TZ": "UTC"})
    return p.stdout.strip()

def alive(i):
    """Is the program of this job still there?"""
    try:
        os.kill(i["pid"], 0)
        return i.get("born") in (None, born(i["pid"]))     # None: it began before we wrote that down
    except (OSError, KeyError, TypeError):
        return False

# ------------------------------------------------------------- is there room?
def limits(d=None):
    """{"five_hour": (percent, resets at), "seven_day": ...}, the newest that any chat or job was told."""
    d, found = d or read(), {}
    try:
        db = sqlite3.connect(f"file:{HOME}/.cache/ai-usage/usage.db?mode=ro", uri=True, timeout=1)
        for n, pct, resets, t in db.execute("select name, pct, resets, t from now"):
            found[n] = (t, pct, resets)
        db.close()
    except sqlite3.Error:
        pass
    for n, (t, pct, resets) in (d.get("limits") or {}).items():
        if t > found.get(n, (0,))[0]:
            found[n] = (t, pct, resets)
    return {n: (pct, resets) if resets > time.time() else (0, 0) for n, (_, pct, resets) in found.items()}

def wait_until(job, d=None):
    """When this job may start: 0 is now."""
    if job.get("now"):
        return 0
    l, until = limits(d), job.get("after", 0)
    if job.get("reset"):                                   # after the next reset; until a chat says when that is, it waits
        resets = l.get("five_hour", (0, 0))[1]
        if not resets:
            return float("inf")
        until = max(until, resets + 60)
    for n, most in (("five_hour", FULL), ("seven_day", WEEK)):
        pct, resets = l.get(n, (0, 0))
        if pct >= most:
            until = max(until, resets + 60)
    return until if until > time.time() else 0

def clock(t):
    s = time.strftime("%H:%M", time.localtime(t))
    return s if time.strftime("%j", time.localtime(t)) == time.strftime("%j") else time.strftime("%a ", time.localtime(t)) + s

def says(i, d=None):
    """Its state in a few words."""
    if i["state"] == "waiting":
        if (d or {}).get("paused"):
            return "paused"
        t = wait_until(i, d)
        if t == float("inf"):
            return "waits for the next reset, its time is not known yet"
        return f"waits for room, starts {clock(t)}" if t else "next"
    return {"running": "working now", "done": "done", "needs": "needs you", "failed": "did not work", "stopped": "stopped"}[i["state"]]

# ------------------------------------------------------------- adding
def add(text, folder, look=False, reset=False):
    text = text.strip()
    if not text or not folder or not os.path.isdir(folder):
        return None
    resets = limits().get("five_hour", (0, 0))[1] if reset else 0
    item = dict(id=uuid.uuid4().hex[:12], text=text, folder=folder, look=look, after=resets + 60 if resets else 0, reset=reset and not resets, state="waiting", made=time.time(), session="", said="", ended=0)
    with change() as d:
        d["items"].append(item)
    wake()
    return item

def wake():
    """Start the worker if there is work and it isn't there. Also from every new terminal, so a restart loses nothing."""
    try:
        d = read()
    except (OSError, ValueError):
        return
    if d.get("paused") or not any(i["state"] in ("waiting", "running") for i in d["items"]) or not shutil.which("claude"):
        return
    subprocess.Popen([sys.executable, os.path.realpath(__file__), "_work"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, cwd=HOME)

def turn(id_, before, **new):
    """Change a job only if it is in one of these states now. Returns it as it was, or None."""
    with change() as d:
        i = next((i for i in d["items"] if i["id"] == id_ and i["state"] in before), None)
        was = dict(i) if i else None
        i and i.update(new)
    return was

def stop(i):
    """Returns what to say if there was nothing to stop."""
    i = turn(i["id"], ("running", "waiting"), state="stopped", ended=time.time())
    if not i:
        return "It is not working or waiting, so there is nothing to stop."
    if i["state"] == "running" and alive(i):
        with contextlib.suppress(OSError):
            if os.getpgid(i["pid"]) == i["pid"]:           # it leads its own group: only ours
                os.killpg(i["pid"], signal.SIGTERM)

def again(i, now=False):
    if not turn(i["id"], ("waiting", "done", "needs", "failed", "stopped"), state="waiting", now=now, after=0, reset=False, ended=0):
        return "It is working already."
    wake()

# ------------------------------------------------------------- the worker
def work():
    os.makedirs(LOGS, mode=0o700, exist_ok=True)
    lock = open(LOGS + "worker.lock", "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return                                             # there is one already
    with change() as d:                                    # the computer was restarted in the middle of these
        for i in d["items"]:
            if i["state"] == "running" and not alive(i):
                i.update(state="waiting", now=False)
    if sys.platform == "darwin":                           # on the charger the Mac stays awake for the queue; on battery it may sleep
        subprocess.Popen(["/usr/bin/caffeinate", "-s", "-w", str(os.getpid())], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while True:
        d = read()
        resets = limits(d).get("five_hour", (0, 0))[1]
        if resets and any(i.get("reset") for i in d["items"]):      # now it is known: keep it, for then it is past
            with change() as d:
                for i in d["items"]:
                    if i.pop("reset", False):
                        i["after"] = max(i.get("after", 0), resets + 60)
        todo = [i for i in d["items"] if i["state"] == "waiting"]
        if d.get("paused") or not todo:
            return
        ready = [i for i in todo if not wait_until(i, d)]
        if ready:
            run(next((i for i in ready if i.get("now")), ready[0]))
        else:
            time.sleep(15)

def run(i):
    folder, env = i["folder"], {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE") and k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LEET_TTY")}
    if not os.path.isdir(folder):
        return edit(i["id"], state="failed", said="Its folder is gone.", ended=time.time())
    go_on = bool(i["session"])
    session = i["session"] or str(uuid.uuid4())
    a = ["claude", "-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "plan" if i.get("look") else "acceptEdits", "--append-system-prompt", RULES]
    a += ["--resume", session] if go_on else ["--session-id", session, "--name", "Job: " + " ".join(i["text"].split())[:50]]
    words = "You were interrupted. Go on with the job where you stopped: " + i["text"] if go_on else i["text"]
    if not i.get("look"):                                  # so that leet undo can put everything back
        try:
            p = subprocess.run([sys.executable, os.path.dirname(os.path.realpath(__file__)) + "/snap.py", "take", folder, "Job: " + " ".join(i["text"].split())[:200]], capture_output=True, text=True, timeout=120)
            no = (p.stderr.strip() or "no reason given") if p.returncode else ""
        except (OSError, subprocess.SubprocessError) as e:
            no = str(e)
        if no:
            if turn(i["id"], ("waiting",), state="failed", said="Not started, because you could not undo it: your files could not be remembered. " + no[-300:], ended=time.time()):
                alert(i, "failed")
            return
    end, told, saw = {}, {}, False
    with open(LOGS + i["id"] + ".log", "a") as log:
        p = subprocess.Popen(a, cwd=folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, start_new_session=True)
        since = born(p.pid)
        with change() as d:                                # it may have been stopped or deleted this very moment
            mine = next((x for x in d["items"] if x["id"] == i["id"] and x["state"] == "waiting"), None)
            if mine:
                mine.update(state="running", pid=p.pid, born=since, now=False, began=time.time())
        if not mine:
            os.killpg(p.pid, signal.SIGTERM)
        if sys.platform == "darwin":
            subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(p.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with contextlib.suppress(OSError):
            p.stdin.write(words); p.stdin.close()
        for line in p.stdout:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("type") == "assistant" and not saw:   # from here on there is a chat to go back into
                saw = True
                edit(i["id"], session=session)
            elif e.get("type") == "rate_limit_event":
                told = e.get("rate_limit_info") or {}
                note(told)
            elif e.get("type") == "result":
                end = e
        p.wait()
    now = get(i["id"])
    if not now or now["state"] != "running":               # stopped or deleted by you
        return
    said = str(end.get("result") or "").strip()[-3000:]
    full = told.get("status") == "rejected" or end.get("is_error") and re.search(r"(usage|session|weekly|hour) limit|limit reached", said, re.I)
    if full:                                               # it comes back by itself after the reset
        return edit(i["id"], state="waiting", after=(told.get("resetsAt") or time.time() + 1800) + 60)
    refused = sorted({(x.get("tool_name", "") + ": " + str((x.get("tool_input") or {}).get("command") or (x.get("tool_input") or {}).get("file_path") or ""))[:120].rstrip(": ")
                      for x in end.get("permission_denials") or [] if x.get("tool_name") != "ExitPlanMode"})
    state = "failed" if not end or end.get("is_error") else "needs" if refused else "done"
    edit(i["id"], state=state, said=said or ("Claude stopped without an answer. Its messages: " + LOGS + i["id"] + ".log" if state == "failed" else ""), refused=refused, ended=time.time())
    alert(i, state)

def alert(i, state):
    if sys.platform == "darwin":
        title = {"done": "Job done", "needs": "A job needs you", "failed": "A job did not work"}[state] + ": " + os.path.basename(i["folder"])
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(["/usr/bin/osascript", "-e", "on run a\ndisplay notification (item 2 of a) with title (item 1 of a)\nend run", title, " ".join(i["text"].split())[:120]], capture_output=True, timeout=10)

def note(info):
    """Keep what Claude says about the limits."""
    new = {n: (time.time(), w["utilization"] * 100, w["resetsAt"]) for n, w in (info.get("unifiedWindows") or {}).items()
           if n in ("five_hour", "seven_day") and w.get("utilization") is not None and w.get("resetsAt")}
    if new:
        with change() as d:
            d["limits"] = {**(d.get("limits") or {}), **new}

def back(i):
    return "claude --resume " + shlex.quote(i["session"])

# ------------------------------------------------------------- the page
def page():
    import textwrap, programs, projects, wishes
    from attach import Attach
    from ui import ago
    from ui import cut, clean, GREEN, TEXT, DIM, AMBER

    class Queue(Attach):
        title, every, words, folder, look, reset = "Job queue: Claude does these when your limit has room", 3, "", None, False, False

        def load(self):
            import opener
            if self.folder is None:
                self.folder = wishes.project_of(opener.folder_now())
            try:
                self.data, self.bad = read(), ""
            except (OSError, ValueError) as e:
                self.data, self.bad = {"items": []}, f"The list could not be read ({e}). It is kept as it is: {FILE}"
            self.items = self.data["items"]

        def typed(self, e):
            if e[0] in ("text", "paste"):
                self.words += e[1].replace("\r", "\n")
            elif e == ("key", "backspace") and self.words:
                self.words = self.words[:-1]
            elif e in (("key", "ctrl-u"), ("key", "esc")) and self.words:
                self.words = ""
            elif e == ("key", "enter") and self.words.strip():
                if not self.folder:
                    self.do(("for",))
                try:
                    if self.folder and add(self.words, self.folder, self.look, self.reset):
                        self.words, self.top = "", 0
                        self.load()
                        self.say("In the queue. You can close this page.")
                except (OSError, ValueError) as e:
                    self.say(f"Not added: the list could not be read or written ({e}).")
            else:
                return False
            return True

        def buttons(self):
            return [("Go on" if self.data.get("paused") else "Pause", "pause")] + [("Clear finished", "clear")] * any(i["state"] == "done" for i in self.items)

        def lines(self, w):
            typed = cut(" ".join(self.words.split("\n"))[-(w - 8):], w - 7) + "▏" if self.words else "type a job, then Return"
            when = [("  ", DIM), ("after the next reset" if self.reset else "when there is room", GREEN, ("reset",))]
            rows = [([("New  ", "1;" + GREEN), (typed, TEXT if self.words else DIM)], None),
                    ([("     in ", DIM), (wishes.name(self.folder) if self.folder else "choose a project", GREEN, ("for",)), ("  ", DIM), ("only look" if self.look else "may change files", GREEN, ("look",))] + when * (w >= 66), None)]
            if w < 66:
                rows.append(([("  ", DIM)] + when, None))
            l = limits(self.data)
            if l:
                pct, resets = l.get("five_hour", (0, 0))
                rows.append(([(cut(f"     Session limit: {pct:.0f}% used" + (f", resets {clock(resets)}" if resets else "") + f" · week: {l.get('seven_day', (0, 0))[0]:.0f}%", w), DIM)], None))
            rows.append(([], None))
            if self.bad:
                return rows + [([(x, AMBER)], None) for x in textwrap.wrap(self.bad, w)]
            order = {"needs": 0, "failed": 0, "running": 1, "waiting": 2, "stopped": 3, "done": 3}
            for i in sorted(self.items, key=lambda i: (order[i["state"]], -i["ended"] if i["state"] in ("done", "stopped") else i["made"])):
                state = i["state"]
                click = ("open", i["id"]) if i["session"] and state != "running" else None
                colour = AMBER if state in ("needs", "failed") else GREEN if state in ("running", "done") else DIM
                text = textwrap.wrap(" ".join(clean(i["text"]).split()), max(10, w - 5)) or [""]
                rows += [([({"running": "▶ ", "done": "✓ ", "waiting": "○ ", "stopped": "■ "}.get(state, "! "), colour), (text[0], TEXT)], click)]
                rows += [([("  " + x, TEXT)], click) for x in text[1:4]]
                about = says(i, self.data) + " · " + wishes.name(i["folder"]) + (" · only looks" if i.get("look") else "") + (" · " + ago(i["ended"]) if i["ended"] else "")
                acts = {"waiting": [("start now", ("now", i["id"]))], "running": [("stop", ("stop", i["id"]))]}.get(state, [("again", ("again", i["id"]))] if state != "done" else [])
                rows.append(([("  " + cut(about, max(8, w - 21)) + "  ", colour)] + [(n, DIM, a) for n, a in acts] + [("×", DIM, ("drop", i["id"]))] * (state != "running"), None))
                if i.get("refused") and state == "needs":
                    rows += [([("  It was not allowed: " + cut(clean(x), w - 24), AMBER)], click) for x in i["refused"][:3]]
                if i["said"] and state != "waiting":
                    rows += [([("  " + x, DIM)], click) for part in clean(i["said"]).split("\n") for x in textwrap.wrap(part, max(10, w - 4))][:8]
                if click:
                    rows.append(([("  Click to go on with it in Claude", DIM)], click))
                rows.append(([], None))
            return rows if self.items else rows + [([("Nothing here yet. Jobs start one at a time; this computer has to be awake.", DIM)], None)]

        def do(self, a):
            try:
                self.act(a)
            except (OSError, ValueError) as e:
                self.load()
                self.say(f"Not done: the list could not be read or written ({e}).")

        def act(self, a):
            if a == "pause":
                with change() as d:
                    d["paused"] = not d.get("paused")
                wake()
            elif a == "clear":
                with change() as d:
                    d["items"] = [i for i in d["items"] if i["state"] != "done"]
            elif a[0] == "for":
                found = [p for _, p in projects.projects()[:12]]
                self.folder = self.ui.choose("Which project is it for?", [(wishes.name(p), p) for p in found]) or self.folder
            elif a[0] in ("look", "reset"):
                setattr(self, a[0], not getattr(self, a[0]))
            else:
                i = get(a[1])
                if not i:
                    return self.load()
                if a[0] == "open":
                    self.after = () if programs.tab(back(i), i["folder"]) else (back(i), i["folder"])
                    return
                no = {"now": lambda: again(i, True), "again": lambda: again(i), "stop": lambda: stop(i), "drop": lambda: drop(i)}[a[0]]()
                no and self.say(no)
            self.load()

    return Queue

def drop(i):
    with change() as d:
        if any(x["id"] == i["id"] and x["state"] == "running" for x in d["items"]):      # it may have begun this very moment
            return "It is working now. Stop it first."
        d["items"] = [x for x in d["items"] if x["id"] != i["id"]]

# ------------------------------------------------------------- by typing
def main(a):
    what = a[0] if a else "list"
    if what == "_wake":
        return wake()
    if what == "_work":
        return work()
    if what in ("-h", "--help", "help"):
        return print(__doc__)
    if what == "add":
        import wishes
        text = " ".join(x for x in a[1:] if x not in ("--look", "--reset"))
        folder = wishes.project_of(os.getcwd())
        if not text.strip():
            sys.exit('Write it like this:  leet queue add "Write tests for the menu"')
        if not folder:
            sys.exit("Which project? Go into its folder first (cd), or use the page:  leet queue")
        i = add(text, folder, "--look" in a, "--reset" in a)
        return print(f"In the queue for {os.path.basename(folder)}: {says(i, read())}. See it with:  leet queue")
    if what in ("pause", "go"):
        with change() as d:
            d["paused"] = what == "pause"
        wake()
        return print("Paused. A job that is working finishes." if what == "pause" else "The queue goes on.")
    d = read()
    rows = d["items"]
    if what in ("now", "stop", "again", "delete", "open"):
        try:
            i = rows[int(a[1]) - 1] if int(a[1]) > 0 else None
        except (ValueError, IndexError):
            i = None
        if not i:
            sys.exit("Which one? Give its number from:  leet queue list")
        if what == "open":
            if not i["session"]:
                sys.exit("It has not started yet.")
            os.chdir(i["folder"])
            if sys.platform != "darwin":
                import programs
                programs.become(back(i))
            os.execvp("claude", shlex.split(back(i)))
        if what == "delete" and i["state"] == "running":
            sys.exit("It is working. Stop it first:  leet queue stop " + a[1])
        no = {"now": lambda: again(i, True), "again": lambda: again(i), "stop": lambda: stop(i), "delete": lambda: drop(i)}[what]()
        if no:
            sys.exit(no)
        return print(f"{what}: {' '.join(i['text'].split())[:80]}")
    if not rows:
        return print('The queue is empty. Add a job:  leet queue add "WORDS"')
    for n, i in enumerate(rows, 1):
        print(f"{n:3} {says(i, d):<12} {os.path.basename(i['folder'])}: {' '.join(i['text'].split())[:90]}")

if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except ValueError as e:
        sys.exit(f"The list could not be read ({e}). It is kept as it is: {FILE}")
