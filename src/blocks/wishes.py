#!/usr/bin/env python3
"""Your request list: what you want an AI to do, written down while it is busy, so that nothing gets lost.

  leet ask "WORDS"              add one, for the project you are in
     --general  --later         not for one project; not now
  leet requests                 the page: tick off, edit, order, click one to put it in your text box
  leet requests list|done N|undone N|now N|later N|delete N|back      the same by typing (N from the list)

Kept in ~/.config/ghostty/requests.json. A deleted one goes to "gone" in that file, never away."""
import contextlib, fcntl, json, os, sys, time, uuid
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

HOME = os.path.expanduser("~")
FILE = HOME + "/.config/ghostty/requests.json"

def read_list(f):
    d = json.load(f)
    if not isinstance(d, dict) or not isinstance(d.get("items"), list) or not isinstance(d.setdefault("gone", []), list):
        raise ValueError("not a request list")
    return d

def read():
    """Only a missing file means no requests."""
    try:
        with open(FILE, encoding="utf-8") as f:
            return read_list(f)
    except FileNotFoundError:
        if os.path.islink(FILE):
            raise
        return {"items": [], "gone": []}

@contextlib.contextmanager
def change():
    """Read, change and write as one step: many terminals may do it at once."""
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            d = read()
        except ValueError:                                 # damaged: put it aside, whole, and go on
            os.rename(FILE, f"{FILE}.damaged-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}")
            try:
                with open(FILE + ".bak", encoding="utf-8") as f:
                    d = read_list(f)
            except (OSError, ValueError):
                d = {"items": [], "gone": []}
        yield d
        text = json.dumps(d, ensure_ascii=False, indent=1)
        fd = os.open(FILE + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(FILE):                           # the one before stays as .bak
            with contextlib.suppress(OSError):
                os.unlink(FILE + ".bak")
            with contextlib.suppress(OSError):
                os.link(FILE, FILE + ".bak")
        os.replace(FILE + ".new", FILE)

def project_of(folder):
    """The project a folder is in; "" for your home folder and the like."""
    import snap
    try:
        return snap.root(folder) or ""
    except OSError:
        return ""

def add(text, project="", when="now"):
    text = text.strip()
    if not text:
        return None
    item = dict(id=uuid.uuid4().hex[:12], text=text, project=project, when=when, made=time.time(), done=0)
    with change() as d:
        d["items"].append(item)
    return item

def edit(id_, **new):
    with change() as d:
        for i in d["items"]:
            if i["id"] == id_:
                i.update(new)

def delete(id_):
    with change() as d:
        d["gone"] += [{**i, "deleted": time.time()} for i in d["items"] if i["id"] == id_]
        d["items"] = [i for i in d["items"] if i["id"] != id_]

def back():
    """The one you deleted last returns."""
    with change() as d:
        if not d["gone"]:
            return None
        i = d["gone"].pop()
        i.pop("deleted", None)
        d["items"].append(i)
        return i

def move(id_, step, shown):
    """One place up or down among the ones you see (their ids, in order)."""
    if id_ not in shown or not 0 <= shown.index(id_) + step < len(shown):
        return
    other = shown[shown.index(id_) + step]
    with change() as d:
        ids = [i["id"] for i in d["items"]]
        if id_ in ids and other in ids:
            a, b = ids.index(id_), ids.index(other)
            d["items"][a], d["items"][b] = d["items"][b], d["items"][a]

def order(items):
    """Open ones first: now, then later, in your own order; then the ones that are done, newest first."""
    undone = [i for i in items if not i.get("done")]
    return [i for i in undone if i.get("when") != "later"] + [i for i in undone if i.get("when") == "later"] + sorted((i for i in items if i.get("done")), key=lambda i: -i["done"])

def open_(project=None):
    """The ones still to do; with a project, only its own."""
    return [i for i in order(read()["items"]) if not i.get("done") and (project is None or i.get("project", "") == project)]

def i_folder(item):
    return bool(item.get("project")) and os.path.isdir(item["project"])

def name(project):
    return os.path.basename(project).replace("_", " ") if project else "general"

# ------------------------------------------------------------- the page
def page():
    """Made only when it is needed: adding by typing should be quick."""
    from attach import Attach
    from ui import ago
    from ui import cut, clean, GREEN, TEXT, DIM, BOLD, AMBER

    class Requests(Attach):
        title, every, words, view, done_too, fresh = "Your requests. Click one to put it in your text box.", 3, "", "all", False, None

        def load(self):
            import opener
            if self.fresh is None:
                self.target = sys.argv[2] if len(sys.argv) > 2 else ""
                self.fresh = project_of(opener.folder_now())  # new ones are for this project
                self.here = self.fresh
            try:
                self.items, self.bad = order(read()["items"]), ""
            except (OSError, ValueError) as e:
                self.items, self.bad = [], f"The list could not be read ({e}). It is kept as it is: {FILE}"

        def shown(self):
            return [i for i in self.items if (self.done_too or not i.get("done")) and (self.view == "all" or i.get("project", "") == self.here)]

        def typed(self, e):
            """Just type; Return adds it."""
            if e[0] in ("text", "paste"):
                self.words += e[1].replace("\r", "\n") if e[0] == "paste" else e[1]
            elif e == ("key", "backspace") and self.words:
                self.words = self.words[:-1]
            elif e in (("key", "ctrl-u"), ("key", "esc")) and self.words:
                self.words = ""
            elif e == ("key", "enter") and self.words.strip():
                add(self.words, self.fresh)
                self.words, self.top = "", 0
                self.load()
                self.say("Written down.")
            else:
                return False
            return True

        def buttons(self):
            both = [(("All projects" if self.view == "all" else f"Only {name(self.here)}"), "view")] if self.here else []
            return both + [("Hide done" if self.done_too else "Show done", "done"), ("Bring back the last deleted", "back")]

        def lines(self, w):
            import textwrap
            rows = [([("New  ", "1;" + GREEN), ((cut(" ".join(self.words.split("\n"))[-(w - 8):], w - 7) + "▏") if self.words else "just type, then Return", TEXT if self.words else DIM)], None)]
            if self.here:
                rows.append(([("     for ", DIM), (name(self.fresh), GREEN, ("for",)), ("  click to change", DIM)], None))
            rows.append(([], None))
            if self.bad:
                return rows + [([(l, AMBER)], None) for l in textwrap.wrap(self.bad, w)]
            head = None
            for i in self.shown():
                kind = "Done" if i.get("done") else "Later" if i.get("when") == "later" else "Now"
                if kind != head:
                    rows += [([], None)] * bool(head) + [([(kind, "1;" + BOLD)], None)]
                    head = kind
                text = textwrap.wrap(" ".join(clean(i["text"]).split()), max(10, w - 5)) or [""]
                style = DIM if i.get("done") else TEXT
                rows.append(([(("●" if i.get("done") else "○"), GREEN, ("tick", i["id"])), (" " + text[0], style)], ("give", i["id"])))
                rows += [([("    " + l, style)], ("give", i["id"])) for l in text[1:6]]
                tools = [("    ", DIM), (cut(name(i.get("project", "")) + " · " + ago(i.get("made", 0)), max(8, w - 40)) + "  ", DIM)]
                if not i.get("done"):
                    tools += [("later" if kind == "Now" else "now", DIM, ("when", i["id"], "later" if kind == "Now" else "now")), ("edit", DIM, ("edit", i["id"])), ("to the queue", DIM, ("queue", i["id"])), ("↑", DIM, ("move", i["id"], -1)), ("↓", DIM, ("move", i["id"], 1))]
                rows += [(tools + [("×", DIM, ("drop", i["id"]))], None)]
            return rows if head else rows + [([("Nothing here yet.", DIM)], None)]

        def do(self, a):
            item = next((i for i in self.items if len(a) > 1 and i["id"] == a[1]), None) if isinstance(a, tuple) else None
            if a == "view":
                self.view = "here" if self.view == "all" else "all"
            elif a == "done":
                self.done_too = not self.done_too
            elif a == "back":
                self.say("It is back." if back() else "Nothing was deleted.")
            elif a[0] == "for":
                self.fresh = "" if self.fresh else self.here
            elif not item:
                return
            elif a[0] == "tick":
                edit(a[1], done=0 if item.get("done") else time.time())
                self.say("Open again." if item.get("done") else "Done. Show done brings it back into view.")
            elif a[0] == "when":
                edit(a[1], when=a[2])
            elif a[0] == "edit":
                import prompts
                text = prompts.many_lines(self.ui.ask("The request (↵ is a new line)", prompts.one_line(item["text"])) or "")
                if text and text != item["text"]:
                    edit(a[1], text=text)
            elif a[0] == "move":
                kind = [i["id"] for i in self.shown() if bool(i.get("done")) == bool(item.get("done")) and (i.get("when") == "later") == (item.get("when") == "later")]
                move(a[1], a[2], kind)
            elif a[0] == "queue":                          # Claude does it by itself when your limit has room
                import jobs
                if not i_folder(item):
                    self.say("This one is for no project. Use: leet queue")
                else:
                    try:
                        if jobs.add(item["text"], item["project"]):
                            edit(a[1], done=time.time())
                            self.say("In the job queue: leet queue")
                    except (OSError, ValueError) as e:
                        self.say(f"The job queue could not be read or written ({e}).")
            elif a[0] == "drop":
                delete(a[1])
                self.say("Deleted. Bring back the last deleted undoes it.")
            elif a[0] == "give":
                return self.give([], item["text"])
            self.load()

    return Requests

# ------------------------------------------------------------- by typing
def main(a):
    what = a[0] if a else "list"
    if what == "ask":
        rest, general, later = a[1:], False, False
        while rest and rest[0] in ("--general", "--later"):
            general, later, rest = general or rest[0] == "--general", later or rest[0] == "--later", rest[1:]
        text = " ".join(rest) or ("" if sys.stdin.isatty() else sys.stdin.read())
        i = add(text, "" if general else project_of(os.getcwd()), "later" if later else "now")
        if not i:
            sys.exit('Write it like this:  leet ask "Make the buttons bigger"')
        try:
            count = f"{len(open_())} open:  leet requests"
        except (OSError, ValueError):
            count = "The request list could not be read."
        return print(f"Written down for {name(i['project'])}{' (later)' if later else ''}. {count}")
    rows = order(read()["items"])
    if what == "back":
        return print("It is back." if back() else "Nothing was deleted.")
    if what in ("done", "undone", "now", "later", "delete") and a[1:]:
        try:
            i = rows[int(a[1]) - 1] if int(a[1]) > 0 else None
        except (ValueError, IndexError):
            i = None
        if not i:
            sys.exit("Which one? Give its number from:  leet requests list")
        if what == "delete":
            delete(i["id"])
        else:
            edit(i["id"], **({"done": time.time() if what == "done" else 0} if "done" in what else {"when": what}))
        return print(f"{what}: {' '.join(i['text'].split())[:90]}")
    if not rows:
        return print('No requests yet. Add one:  leet ask "WORDS"')
    for n, i in enumerate(rows, 1):
        print(f"{n:3} {'●' if i.get('done') else '○'} {'later ' if i.get('when') == 'later' else ''}{name(i.get('project', ''))}: {' '.join(i['text'].split())}")

if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except ValueError as e:
        sys.exit(f"The list could not be read ({e}). It is kept as it is: {FILE}")
