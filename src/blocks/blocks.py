#!/usr/bin/env python3
"""Opens one of Leet Terminal's clickable pages:  blocks.py NAME. Started by leet, and as attach, resume, computers and changes.
Each page is a file of its own, and only the one you open is read: a fault in one can't close another."""
import importlib, os, sys
import base

PAGES = {"summary": "summary.Summary", "today": "today.Today", "requests": "wishes.page()", "queue": "jobs.page()", "check": "check.Check", "find": "find.Find",
         "review": "review.Review", "undo": "review.Undo", "prompts": "prompts.Prompts", "handover": "handover.Handover", "projects": "project_list.Projects",
         "keys": "keys.Keys", "resume": "resume.Resume", "computers": "computers.Computers", "git": "git.Git", "changes": "git.Git", "attach": "attach.Attach",
         "settings": "settings.Settings", "away": "away.Away", "layout": "layout.Layout", "agents": "agents_page.Agents"}

def page(name):
    """The class of a page. With (), a function of its file gives it."""
    file, _, what = PAGES[name].partition(".")
    found = getattr(importlib.import_module(file), what.rstrip("()"))
    return found() if what.endswith("()") else found

def main():
    base.find_programs()
    name = os.path.basename(sys.argv[0])                   # also installed as resume, computers and changes
    name = sys.argv[1] if name == "blocks.py" else name
    if name == "chat":
        import saved
        return saved.this_chat("".join(sys.argv[2:3]))
    import programs
    from page import Again
    from ui import UI
    kind = page(name)
    with UI(name) as ui:
        try:
            after = kind(ui).run()
        except Again:
            after = Again
    if after is Again:
        os.execv(sys.executable, [sys.executable, os.path.abspath(sys.argv[0])] + sys.argv[1:])
    if after:
        programs.become(*after)

if __name__ == "__main__":
    main()
