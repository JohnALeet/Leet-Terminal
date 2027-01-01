"""For a small computer, such as a phone, whose chats and projects are on another one: what to show while that one is asleep.
Each time both are on, it fetches a short list from there. This page shows the last one, and says so.
  away.py give          the list, on the computer that has the chats
  away.py fetch HOST    get it from there and keep it here"""
import json, os, subprocess, sys, textwrap
from base import HOME
from page import Page
from ui import cut, clean, ago, GREEN, TEXT, DIM, AMBER

KEPT = HOME + "/.cache/leet-blocks/away.json"
SHOWS = {"git": "projects", "queue": "jobs"}               # every other page is about chats

def give():
    """Names and times only, nothing of what was said."""
    os.environ["PATH"] += ":" + ":".join((HOME + "/.local/bin", "/opt/homebrew/bin", "/usr/local/bin"))      # over ssh it is short
    import jobs, projects
    from recent_sessions import sessions
    name = os.path.basename
    d = jobs.read()
    return dict(chats=[(t, title, f"{ai} · {name(folder)}") for t, ai, title, folder, *_ in sessions(30)],
                projects=[(t, name(p), "") for t, p in projects.projects()[:30]],
                jobs=[(i.get("ended") or i["made"], " ".join(i["text"].split())[:200], f"{jobs.says(i, d)} · {name(i['folder'])}") for i in d["items"]])

def fetch(host):
    p = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host, "python3 .local/share/leet-blocks/away.py give"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    d = json.loads(p.stdout)                               # anything else than a whole list leaves the old one here
    if not isinstance(d["chats"], list):
        raise ValueError("not a list")
    os.makedirs(os.path.dirname(KEPT), mode=0o700, exist_ok=True)
    with open(os.open(KEPT + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(d, f)
    os.replace(KEPT + ".new", KEPT)

def kept():
    """(the list, when it was fetched)"""
    try:
        with open(KEPT) as f:
            return json.load(f), os.path.getmtime(KEPT)
    except (OSError, ValueError):
        return {}, 0

class Away(Page):
    """blocks.py away COMPUTER PAGE OWN AGAIN: OWN opens what this computer has by itself, AGAIN tries the other one once more."""
    every = 30

    def load(self):
        self.other, self.page, self.own, self.again = (sys.argv[2:6] + ["other computer", "resume", "", ""][len(sys.argv[2:6]):])
        self.title = f"Your {self.other} is asleep or off"
        self.list, self.when = kept()

    def buttons(self):
        return [("Try again", "again")] * bool(self.again) + [("Only what is here", "own")] * bool(self.own)

    def lines(self, w):
        what = SHOWS.get(self.page, "chats")
        says = f"Your {what} are on it, so you can't open them now. Wake it, then tap here to try again."
        rows = [([(s, AMBER)], "again" if self.again else None) for s in textwrap.wrap(says, max(10, w))] + [([], None)]
        if not self.when:
            return rows + [([(cut("No list yet: it comes when both are on.", w), DIM)], None)]
        rows += [([(f"Your {what}, as they were {ago(self.when)}", "1;" + GREEN)], None), ([], None)]
        for t, title, more in self.list.get(what) or []:
            rows += [([(cut(clean(title), w), TEXT)], None), ([(cut("  " + clean(" · ".join(x for x in (more, ago(t)) if x)), w), DIM)], None)]
        return rows + [([("None.", DIM)], None)] * (not self.list.get(what))

    def do(self, a):
        self.after = (self.again if a == "again" else self.own, None)

if __name__ == "__main__":
    if sys.argv[1:] == ["give"]:
        print(json.dumps(give()))
    elif sys.argv[1:2] == ["fetch"] and sys.argv[2:]:
        try:
            fetch(sys.argv[2])
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
            sys.exit(f"No list: {type(e).__name__}")
    else:
        print(__doc__)
