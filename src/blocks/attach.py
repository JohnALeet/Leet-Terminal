"""leet attach: give a file, a picture or text to the AI in the block you came from."""
import os, shutil, subprocess, sys, threading, time
from base import HOME
from page import Page
from programs import out
from ui import width, cut, ago, GREEN, TEXT, DIM, BOLD

KEPT = HOME + "/.local/share/leet-blocks/attached/"        # pictures and text that had no file of their own
WSL = os.path.isdir("/mnt/c/Windows")
PHONE = "com.termux" in os.environ.get("PREFIX", "")
WIN = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
TMUX = ["tmux", "-L", "leet"]

def powershell(script, wait=600):
    r = subprocess.run([WIN, "-NoProfile", "-STA", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + script], cwd="/mnt/c/Users",
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=wait)
    return r.stdout.decode("utf-8", "replace").replace("\r", "").strip()

def linux_path(p):
    return out("wslpath", "-u", p)[1]

def new_file(kind):
    os.makedirs(KEPT, exist_ok=True)
    return KEPT + time.strftime(f"%Y-%m-%d-%H%M%S.{kind}")

class Attach(Page):
    title, every = "Attach anything on this computer", 20
    words, found, looking, chosen, asked = "", [], False, (), 0

    def typed(self, e):
        """Typing searches at once; no need to click anything first."""
        if e[0] in ("text", "paste"):
            self.search(self.words + e[1].replace("\n", " "))
        elif e == ("key", "backspace") and self.words:
            self.search(self.words[:-1])
        elif e in (("key", "ctrl-u"), ("key", "esc")) and self.words:
            self.search("")
        elif e == ("key", "enter") and self.chosen:
            self.give(list(self.chosen))
        elif e == ("key", "enter") and self.words and self.found:
            self.give([self.found[0][1]])
        else:
            return False
        return True

    def search(self, words):
        self.words, self.top, self.asked = words, 0, self.asked + 1
        self.found, self.looking = [] if not words.strip() else self.found, bool(words.strip())
        if self.looking:
            threading.Thread(target=self.look, args=(words.strip(), self.asked), daemon=True).start()

    def look(self, words, me):
        time.sleep(0.2)                                    # wait for the next letter
        if me != self.asked:
            return
        paths, full = [], os.path.expanduser(words)
        if words[0] in "/~":                               # a place: what is in it, hidden files too
            folder, start = os.path.split(full)
            try:
                paths = [os.path.join(folder, n) for n in os.listdir(folder or "/") if n.lower().startswith(start.lower())]
            except OSError:
                pass
        elif sys.platform == "darwin":                     # Spotlight: every disk it knows, names first, then words inside files
            each = [w.replace("\\", "").replace('"', "").replace("*", "") for w in words.split()]
            by_name = " && ".join(f'kMDItemFSName == "*{w}*"cd' for w in each if w)
            inside = " && ".join(f'kMDItemTextContent == "{w}*"cd' for w in each if w)
            for query in (by_name, inside):
                if query and me == self.asked and len(paths) < 60:
                    ok, s = out("/usr/bin/mdfind", query, wait=8)
                    paths += s.split("\n")[:4000] if ok else []
        else:
            tests = [t for w in words.split() for t in ("-iname", f"*{w}*")]
            ok, s = out("find", HOME, "-not", "-path", "*/.*", "-not", "-path", "*/node_modules/*", *tests, wait=15)
            paths = s.split("\n") if ok else []
        first, rows = words.lower().split()[0], []
        for p in dict.fromkeys(paths):
            try:
                t = os.stat(p).st_mtime
            except OSError:
                continue
            name = os.path.basename(p).lower()
            dull = "/Library/" in p or p.startswith(("/Applications/", "/usr/", "/System/")) or "/node_modules/" in p or "/." in p and words[0] not in "/~"
            rows.append(((dull, first not in name, not name.startswith(first), -t), t, p))
        if me == self.asked:
            rows.sort()
            self.found, self.looking = [(t, p, os.path.dirname(p).replace(HOME, "~", 1)) for _, t, p in rows[:200]], False

    def load(self):
        self.target = sys.argv[2] if len(sys.argv) > 2 else ""
        if sys.platform == "darwin":
            places = ["~/Downloads", "~/Desktop", "~/Pictures"]
        elif WSL:
            import glob as g
            places = [p for u in g.glob("/mnt/c/Users/*/Downloads") for b in [os.path.dirname(u)] for p in (u, b + "/Desktop", b + "/OneDrive/Desktop", b + "/OneDrive/Pictures", b + "/OneDrive/Pictures/Screenshots", b + "/Pictures/Screenshots")]
        else:
            places = ["~/downloads", "~/Downloads", "/sdcard/Download", "/sdcard/DCIM/Camera", "/sdcard/DCIM/Screenshots", "/sdcard/Pictures/Screenshots", "/sdcard/Pictures"]
        found = {}
        for p in [os.path.expanduser(p) for p in places] + [KEPT]:
            try:
                for e in os.scandir(p):
                    if e.name[0] != "." and e.name.lower() != "desktop.ini" and not e.name.endswith((".crdownload", ".part", ".lnk")):
                        found[os.path.realpath(e.path)] = (e.stat().st_mtime, e.path, os.path.basename(p.rstrip("/")))
            except OSError:
                pass
        self.recent = sorted(found.values(), reverse=True)[:40]

    def buttons(self):
        if PHONE:
            return [("Clipboard text", "paste"), ("A note", "note")] + [("Allow photos", "storage")] * (not os.access("/sdcard/Download", os.R_OK))
        native = sys.platform == "darwin" or WSL
        return [(f"Attach {len(self.chosen)} chosen", "chosen", BOLD)] * bool(self.chosen) + [("Files…", "files"), ("Folder…", "folder"), ("Screenshot", "shot"), ("Clipboard", "clip")] * native + [("A note", "note"), ("Another block", "block")]

    def lines(self, w):
        rows = [([("Search  ", "1;" + GREEN), ((self.words or "just type: a name, words inside a file, or a folder like ~/") + ("▏" if self.words else ""), "1;" + TEXT if self.words else DIM)], None), ([], None)]
        if not self.words.strip():
            rows.append(([("Recent files. Click one to attach it, or + to choose several.", DIM)], None))
        elif not self.found:
            rows.append(([("Looking…" if self.looking else "Nothing found. Files… opens the normal Mac window." if sys.platform == "darwin" else "Nothing found.", DIM)], None))
        for t, p, place in self.found if self.words.strip() else self.recent:
            tail = f"{place}  {ago(t)}"
            folder, on = os.path.isdir(p), p in self.chosen
            tail = cut(tail, max(12, w // 2))
            name = cut(os.path.basename(p) + ("/" if folder else ""), max(10, w - width(tail) - 7 - 9 * folder))
            if self.ui.touch:
                rows += [([(cut(name, w), "1;" + TEXT)], ("give", p)), ([(tail, DIM)], ("give", p)), ([], None)]
            else:
                rows.append(([("✓" if on else "+", GREEN if on else DIM, ("tick", p)), (name + " ", "1;" + GREEN if on else TEXT)] + [("look in", DIM, ("into", p))] * folder
                             + [(" " * max(1, w - width(name) - width(tail) - 6 - 10 * folder), TEXT), (tail, DIM)], ("give", p)))
        return rows

    def give(self, paths, text=""):
        """Put the paths where the user was typing, then close."""
        from extras import written
        text = text or written(paths)
        if os.environ.get("LEET_OUT"):                     # typed at a prompt: the shell puts it there
            with open(os.environ["LEET_OUT"], "w") as f:
                f.write(text)
        elif self.target and sys.platform == "darwin":
            out("/usr/bin/osascript", "-e", """on run argv
                tell application id "com.mitchellh.ghostty"
                  repeat with x in terminals
                    if (id of x) is (item 1 of argv) then
                      input text (item 2 of argv) to x
                      focus x
                      return
                    end if
                  end repeat
                end tell
              end run""", self.target, text)
        elif self.target or os.environ.get("TMUX"):
            pane = self.target or os.environ["TMUX_PANE"]
            subprocess.run(TMUX + ["set-buffer", "-b", "attach", "--", text])
            # A moment later, so that a program started from this very prompt has ended.
            subprocess.Popen(["sh", "-c", f"sleep 0.3; tmux -L leet paste-buffer -p -d -b attach -t '{pane}'; tmux -L leet select-pane -t '{pane}'"], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            self.ui.copy(text)
            self.ui.choose("Copied. Paste it where you need it.", [("OK", 1)])
        self.after = ()

    def do(self, a):
        mac = sys.platform == "darwin"
        if a[0] == "give":
            return self.give(list(self.chosen) + [a[1]] * (a[1] not in self.chosen))
        if a[0] == "tick":
            self.chosen = tuple(p for p in self.chosen if p != a[1]) if a[1] in self.chosen else self.chosen + (a[1],)
            return
        if a[0] == "into":
            return self.search(a[1].replace(HOME, "~", 1) + "/")
        if a == "chosen":
            return self.give(list(self.chosen))
        self.busy({"files": "Choose in the window that opened.", "folder": "Choose in the window that opened.", "shot": "Drag over what you want. Esc cancels."}.get(a, ""))
        paths = []
        if a in ("files", "folder") and mac:
            what = "choose file with prompt \"Attach\" with multiple selections allowed" if a == "files" else "choose folder with prompt \"Attach\" with multiple selections allowed"
            ok, s = out("/usr/bin/osascript", "-e", f"tell current application to activate", "-e", f"set o to \"\"\nrepeat with f in ({what})\nset o to o & POSIX path of f & linefeed\nend repeat\nreturn o", wait=900)
            paths = [p for p in s.split("\n") if p] if ok else []
        elif a in ("files", "folder"):
            s = powershell("Add-Type -AssemblyName System.Windows.Forms; $o=New-Object Windows.Forms.Form -Property @{TopMost=$true}; " + (
                "$d=New-Object Windows.Forms.OpenFileDialog; $d.Multiselect=$true; if($d.ShowDialog($o) -eq 'OK'){$d.FileNames}" if a == "files" else
                "$d=New-Object Windows.Forms.FolderBrowserDialog; if($d.ShowDialog($o) -eq 'OK'){$d.SelectedPath}"))
            paths = [linux_path(p) for p in s.split("\n") if p]
        elif a == "shot" and mac:
            f = new_file("png")
            out("/usr/sbin/screencapture", "-i", f, wait=300)
            paths = [f]
        elif a == "shot":
            # what was copied stays until there is a new picture; the number changes with everything that is copied
            got = powershell("Add-Type -AssemblyName System.Windows.Forms; $w=Add-Type -PassThru -Namespace L -Name C -MemberDefinition '[System.Runtime.InteropServices.DllImport(\"user32.dll\")] public static extern uint GetClipboardSequenceNumber();'; "
                             "$was=$w::GetClipboardSequenceNumber(); Start-Process ms-screenclip:; $n=0; while($n -lt 120 -and -not ($w::GetClipboardSequenceNumber() -ne $was -and [Windows.Forms.Clipboard]::ContainsImage())){Start-Sleep -Milliseconds 500; $n++}; if($n -lt 120){'NEW'}")
            paths = self.clipboard() if got == "NEW" else []
        elif a == "clip":
            paths = self.clipboard()
        elif a == "paste":
            s = self.ui.ask("Hold here and choose Paste")
            if s:
                return self.give([], s + " ")
        elif a == "storage":
            subprocess.run(["termux-setup-storage"], stdin=subprocess.DEVNULL)
            return self.say("Allow it in the window that opens, then come back.")
        elif a == "note":
            import notes
            all_ = sorted(notes.paths(), key=str.lower)
            p = self.ui.choose("Which note?", [(p[:-3], p) for p in all_]) if all_ else self.say("You have no notes yet.")
            paths = [os.path.join(notes.ROOT, p)] if p else []
        elif a == "block":
            paths = self.block()
        paths = [p for p in paths if os.path.exists(p)]
        if paths:
            self.give(paths)
        elif not self.said:
            self.say("Nothing was chosen.")

    def clipboard(self):
        """What was copied: files as they are, a picture or words as a new file."""
        if sys.platform == "darwin":
            ok, s = out("/usr/bin/osascript", "-l", "JavaScript", "-e", """ObjC.import('AppKit'); const p=$.NSPasteboard.generalPasteboard;
                const u=p.readObjectsForClassesOptions($([$.NSURL]),$({NSPasteboardURLReadingFileURLsOnlyKey:true})); let o=[];
                if(!u.isNil()) for(let i=0;i<u.count;i++) o.push(ObjC.unwrap(u.objectAtIndex(i).path)); o.join('\\n')""")
            if ok and s:
                return s.split("\n")
            f = new_file("png")
            ok, _ = out("/usr/bin/osascript", "-l", "JavaScript", "-e", """ObjC.import('AppKit'); function run(a){const p=$.NSPasteboard.generalPasteboard; const i=$.NSImage.alloc.initWithPasteboard(p);
                if(i.isNil()) throw 'none'; const r=$.NSBitmapImageRep.imageRepWithData(i.TIFFRepresentation); r.representationUsingTypeProperties(4,$({})).writeToFileAtomically(a[0],true)}""", f)
            if ok and os.path.exists(f):
                return [f]
            text = subprocess.run(["/usr/bin/pbpaste"], stdout=subprocess.PIPE, env={**os.environ, "LC_ALL": "en_US.UTF-8"}).stdout.decode("utf-8", "replace")
        else:
            f = new_file("png")
            win = out("wslpath", "-w", os.path.dirname(f))[1].replace("'", "''") + "\\" + os.path.basename(f)
            s = powershell("Add-Type -AssemblyName System.Windows.Forms,System.Drawing; $c=[Windows.Forms.Clipboard]; if($c::ContainsFileDropList()){$c::GetFileDropList()} elseif($c::ContainsImage()){$c::GetImage().Save('" + win + "'); 'IMAGE'} elseif($c::ContainsText()){'TEXT'; $c::GetText()}", 30)
            if s == "IMAGE":
                return [f]
            if not s.startswith("TEXT\n"):
                return [linux_path(p) for p in s.split("\n") if p]
            text = s[5:]
        if not text.strip():
            self.say("The clipboard is empty.")
            return []
        f = new_file("txt")
        with open(f, "w") as o:
            o.write(text)
        return [f]

    def block(self):
        """The words on another block, saved as a file."""
        f = new_file("txt")
        if sys.platform == "darwin":
            ok, s = out("/usr/bin/osascript", "-e", """on run argv
                tell application id "com.mitchellh.ghostty"
                  set o to ""
                  repeat with t in terminals of selected tab of front window
                    set o to o & (id of t) & character id 9 & (name of t) & linefeed
                  end repeat
                  return o
                end tell
              end run""")
            panes = [l.split("\t", 1) for l in s.split("\n") if "\t" in l] if ok else []
        else:
            s = out(*TMUX, "list-panes", "-t", self.target or os.environ.get("TMUX_PANE", ""), "-F", "#{pane_id}\t#{pane_title}")[1]
            panes = [l.split("\t", 1) for l in s.split("\n") if "\t" in l]
        panes = [p for p in panes if p[1] not in ("widgets", "attach")]
        pick = self.ui.choose("Which block's words?", [(name or "terminal", i) for i, name in panes]) if panes else self.say("There is no other block.")
        if not pick:
            return []
        if sys.platform == "darwin":
            old = subprocess.run(["/usr/bin/pbpaste"], stdout=subprocess.PIPE).stdout
            out("/usr/bin/osascript", "-e", """on run argv
                tell application id "com.mitchellh.ghostty"
                  repeat with x in terminals
                    if (id of x) is (item 1 of argv) then perform action "write_screen_file:copy" on x
                  end repeat
                end tell
              end run""", pick)
            time.sleep(0.3)
            path = subprocess.run(["/usr/bin/pbpaste"], stdout=subprocess.PIPE).stdout.decode().strip()
            subprocess.run(["/usr/bin/pbcopy"], input=old)
            if not path.startswith("/") or not os.path.isfile(path):
                return []
            shutil.copyfile(path, f)
        else:
            with open(f, "w") as o:
                o.write(out(*TMUX, "capture-pane", "-p", "-J", "-S", "-2000", "-t", pick)[1].rstrip() + "\n")
        return [f]
