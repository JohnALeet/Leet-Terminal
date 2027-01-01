"""Files and folders on the disk: look, make, rename, move to the Trash, put back. No page here, only the work.
Nothing is ever deleted for good or written over. What can't be done safely is Refused, in words for the user."""
import ctypes, errno, json, os, stat, subprocess, sys, time, unicodedata, urllib.parse
from ui import clean

OWN = {"library", "desktop", "documents", "downloads", "projects", "movies", "videos", "music", "pictures", "public", "templates", "applications", "notes", "snap",
       ".ssh", ".config", ".local", ".cache", ".claude", ".gnupg", ".trash"}      # the folders of a home that programs count on
HIDDEN = (".git", ".DS_Store")                             # never in a list
MANY, LONG = 5000, 0.5                                     # where counting stops: things, seconds

class Refused(Exception):
    """It was not done, and this says why."""

def shown(name):
    """A name as it can be drawn: nothing in it steers the terminal."""
    return clean(name.encode("utf-8", "replace").decode())

def why(e, name):
    """An error of the system in plain words."""
    said = {errno.ENOENT: "is not there any more", errno.EACCES: "is protected: you have no permission for that", errno.EPERM: "is protected: you have no permission for that",
            errno.EROFS: "is on a disk that can only be read", errno.ENOSPC: "does not fit: the disk is full", errno.ENAMETOOLONG: "is too long a name"}
    return Refused(f"{shown(name)} " + said.get(e.errno, f"can't be changed: {e.strerror or e}") + ".")

# ------------------------------------------------------------- looking
def look(folder):
    """[(is it a folder, name)], folders first."""
    def is_folder(e):
        try:
            return e.is_dir()
        except OSError:                                    # a link that goes round in a circle
            return False
    try:
        with os.scandir(folder) as d:
            return sorted(((is_folder(e), e.name) for e in d if e.name not in HIDDEN), key=lambda f: (not f[0], f[1].lower()))
    except OSError as e:
        raise why(e, os.path.basename(folder) or "/")

def inside(path):
    """(how many things are in a folder, was that all, is it or does it hold a project). Links are not followed."""
    count, end, todo, project = 0, time.time() + LONG, [path], False
    if os.path.islink(path):
        return 0, True, False
    for folder in todo:                                    # it grows on the way: the nearest folders come first
        try:
            with os.scandir(folder) as d:
                for e in d:
                    if count >= MANY or time.time() > end:
                        return count, False, project
                    count += 1
                    if e.name == ".git":
                        project = True
                    elif e.is_dir(follow_symlinks=False):
                        todo.append(e.path)
        except OSError:
            pass
    return count, True, project

def same(a, b):
    """Are these two paths one thing on the disk? A link is itself, not what it points to."""
    try:
        return os.path.samestat(os.lstat(a), os.lstat(b))
    except OSError:
        return False

def refusal(path):
    """Why this may not be renamed or deleted, or "". """
    path = os.path.abspath(path)
    up, name = os.path.split(path)
    path = os.path.join(os.path.realpath(up), name)        # where it really is, but a link stays a link
    home = os.path.expanduser("~")
    for h in {os.path.abspath(home), os.path.realpath(home)}:
        if same(path, h):
            return "This is your home folder. It stays as it is."
        while h != os.path.dirname(h):
            h = os.path.dirname(h)
            if same(path, h):
                return "Your home folder is in it. It stays as it is."
    if os.path.dirname(path) == "/" or os.path.ismount(path):
        return f"{shown(name) or '/'} belongs to the system. It stays as it is."
    if any(p.lower() == ".git" for p in path.split("/")):
        return "This is git's own record of the project. It stays as it is."
    if name.lower() in OWN and os.path.samefile(os.path.dirname(path), home):
        return f"Your computer or your programs need the folder {shown(name)}. It stays as it is."
    return ""

def allowed(path):
    try:
        no = refusal(path)
    except OSError as e:
        raise why(e, os.path.basename(path))
    if no:
        raise Refused(no)

# ------------------------------------------------------------- moving, never over something else
libc = ctypes.CDLL(None, use_errno=True)

def only_letters(src, dst):
    """Is dst the same thing as src, in other capitals, on a disk that takes them for one name?"""
    fold = lambda p: unicodedata.normalize("NFC", os.path.basename(p)).casefold()
    up = os.path.dirname(dst)
    return fold(src) == fold(dst) and same(os.path.dirname(src), up) and same(src, dst) and os.path.basename(dst) not in os.listdir(up)

def move(src, dst):
    """Rename in one step that fails with FileExistsError if dst is there, also if it came at the last moment."""
    if only_letters(src, dst):
        return os.rename(src, dst)
    a, b = os.fsencode(src), os.fsencode(dst)
    if hasattr(libc, "renamex_np"):                        # Mac
        bad = libc.renamex_np(a, b, ctypes.c_uint(4))
    elif hasattr(libc, "renameat2"):                       # Linux
        bad = libc.renameat2(-100, a, -100, b, ctypes.c_uint(1))
    else:
        return move_plainly(src, dst)
    if bad:
        n = ctypes.get_errno()
        if n in (errno.EINVAL, errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP):      # this disk doesn't know it, such as /mnt/d in WSL
            return move_plainly(src, dst)
        raise OSError(n, os.strerror(n), src)

def move_plainly(src, dst):
    """The same for other disks. A folder can only take the place of an empty one, so we put our own there first;
    a file gets its new name beside the old one, which fails if the name is taken."""
    if stat.S_ISDIR(os.lstat(src).st_mode):
        os.mkdir(dst)
        try:
            os.rename(src, dst)
        except OSError:                                    # a Windows disk doesn't allow that either
            os.rmdir(dst)
            if os.path.lexists(dst):
                raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), dst)
            os.rename(src, dst)                            # at the very worst it replaces an empty folder, never a file or a full one
    else:
        try:
            os.link(src, dst, follow_symlinks=False)
        except FileExistsError:
            raise
        except (OSError, NotImplementedError) as e:
            if getattr(e, "errno", 0) in (errno.ENOENT, errno.EACCES, errno.EXDEV, errno.ENAMETOOLONG, errno.ENOSPC, errno.EROFS):
                raise
            return move_by_place(src, dst)
        try:
            os.unlink(src)
        except OSError:                                    # it may not leave its folder: then there is no second name either
            os.unlink(dst)
            raise

def move_by_place(src, dst):
    """For a disk without second names, such as a USB stick: take the name with an empty file of our own, which fails
    if it is taken, and let the real one replace that. If someone wrote in ours meanwhile, theirs stays."""
    open(dst, "x").close()
    try:
        if os.lstat(dst).st_size:
            raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), dst)
        os.rename(src, dst)
    except OSError:
        if os.path.lexists(dst) and not os.lstat(dst).st_size:
            os.unlink(dst)
        raise

# ------------------------------------------------------------- make, rename, put back
def make(folder, name, kind):
    """A new file or folder. The name may hold folders, as in docs/notes.md. Returns the name as it became."""
    name = clean(name).strip()
    each = name.rstrip("/").split("/")
    if name.startswith(("/", "~")) or any(x in ("", ".", "..") for x in each):
        raise Refused("Type only a name, such as notes.md or docs/notes.md.")
    if any(x.lower() == ".git" for x in each):
        raise Refused("The name .git is for git's own record of a project.")
    if kind == "file" and name.endswith("/"):
        raise Refused("That is a folder's name. Use New folder for it.")
    name = name.rstrip("/")
    path = os.path.join(folder, name)
    if not os.path.isdir(folder):                          # don't make it anew
        raise Refused(f"{shown(os.path.basename(folder))} is not there any more.")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if kind == "folder":
            os.mkdir(path)
        else:
            open(path, "x").close()                        # never empties a file that is there
    except FileExistsError:
        raise Refused(f"Already there, so nothing was made: {name}")
    except OSError as e:
        raise Refused(f"{name} can't be made: {e.strerror}.")
    return name

def rename(path, name):
    """Another name in the same folder. Returns what put_back needs."""
    allowed(path)
    name = clean(name).strip()
    if name in ("", ".", "..") or "/" in name:
        raise Refused("Type only a name, without a /.")
    if name.lower() == ".git":
        raise Refused("The name .git is for git's own record of a project.")
    new = os.path.join(os.path.dirname(path), name)
    if new != path:
        moved(path, new)
    return new, path

def moved(src, dst):
    try:
        os.lstat(src)                                      # gone meanwhile: say that, and not that the new name is wrong
        move(src, dst)
    except FileExistsError:
        raise Refused(f"There is already something called {shown(os.path.basename(dst))}. Nothing was changed.")
    except OSError as e:
        raise why(e, os.path.basename(dst if e.errno == errno.ENAMETOOLONG else src))

def put_back(now, was, note=""):
    """Undo a rename or a move to the Trash. note: the Linux Trash's own line about it."""
    if not os.path.isdir(os.path.dirname(was)):
        raise Refused(f"The folder it was in is gone. It stays where it is: {shown(now)}")
    moved(now, was)
    if note:
        try:
            os.unlink(note)
        except OSError:
            pass

# ------------------------------------------------------------- the Trash
MAC = """ObjC.import("Foundation");
function run(a) {
  var to = $(), no = $();
  var ok = $.NSFileManager.defaultManager.trashItemAtURLResultingItemURLError($.NSURL.fileURLWithPathIsDirectory(a[0], false), to, no);
  return JSON.stringify(ok ? [true, ObjC.unwrap(to.path)] : [false, ObjC.unwrap(no.localizedDescription)]);
}"""

def trash(path):
    """Move it to the Trash. Returns what put_back needs."""
    allowed(path)
    path = os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path))
    try:
        os.lstat(path)
        return (mac_trash if sys.platform == "darwin" else linux_trash)(path)
    except OSError as e:
        raise why(e, os.path.basename(path))

def mac_trash(path):
    """The Mac does it itself, and says where it went. The path is an argument, never a part of the script."""
    try:
        r = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", MAC, path], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60)
        ok, said = json.loads(r.stdout.decode("utf-8", "surrogateescape"))
    except (ValueError, subprocess.TimeoutExpired):
        raise Refused("The Mac's Trash gave no answer. " + ("Nothing was deleted." if os.path.lexists(path) else "Look for it in the Trash."))
    if not ok:
        raise Refused(f"Nothing was deleted. {clean(str(said))}")
    return said, path

def top_of(folder):
    """The highest folder of the disk this one is on."""
    while not os.path.ismount(folder):
        folder = os.path.dirname(folder)
    return folder

def trashes(path):
    """[(a Trash on Linux, the folder its paths are counted from)]: yours, or the one of the disk that the file is on."""
    data = os.environ.get("XDG_DATA_HOME", "")
    home = os.path.join(data if os.path.isabs(data) else os.path.expanduser("~/.local/share"), "Trash")
    top, me = top_of(os.path.dirname(path)), os.getuid()
    shared = os.path.join(top, ".Trash")
    try:
        s = os.lstat(shared)
        ok = stat.S_ISDIR(s.st_mode) and s.st_mode & stat.S_ISVTX      # the rule: a real folder with the sticky bit
    except OSError:
        ok = False
    return [(home, "")] + [(f"{shared}/{me}", top)] * bool(ok) + [(f"{top}/.Trash-{me}", top)]

def linux_trash(path):
    """As freedesktop.org describes it, so that your file manager shows it and can put it back too."""
    if not os.access(os.path.dirname(path), os.W_OK):
        raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), path)
    for at, top in trashes(path):
        try:
            os.makedirs(at, mode=0o700, exist_ok=True)
            s = os.lstat(at) if top else os.stat(at)
            if top and (not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid()):      # someone else's, or a link to elsewhere
                continue
            if s.st_dev != os.lstat(path).st_dev:          # another disk: that would be a copy, not a move
                continue
            for d in ("files", "info"):
                os.makedirs(f"{at}/{d}", mode=0o700, exist_ok=True)
            return into(at, top, path)
        except OSError as e:
            if e.errno not in (errno.EXDEV, errno.EACCES, errno.EPERM, errno.EROFS, errno.EEXIST, errno.ENOTDIR):
                raise
    raise Refused(f"{shown(os.path.basename(path))} can't be moved to a Trash from here, so it was not deleted.")

def into(at, top, path):
    """First the note with its name and day, then the thing itself, both under a name that is still free."""
    name = os.path.basename(path)
    stem, end = os.path.splitext(name)
    if len(os.fsencode(name)) > 230:                       # .trashinfo must still fit behind it
        stem, end = os.fsdecode(os.fsencode(name)[:200]), ""
    said = "[Trash Info]\nPath=%s\nDeletionDate=%s\n" % (urllib.parse.quote(os.fsencode(os.path.relpath(path, top) if top else path)), time.strftime("%Y-%m-%dT%H:%M:%S"))
    for n in range(1, 10000):
        free = stem + (f" {n}" if n > 1 else "") + end
        note, to = f"{at}/info/{free}.trashinfo", f"{at}/files/{free}"
        try:
            f = open(note, "x")
        except FileExistsError:
            continue
        try:
            with f:
                f.write(said)
            move(path, to)
            return to, path, note
        except BaseException as e:
            os.unlink(note)
            if not isinstance(e, FileExistsError):
                raise
    raise Refused("The Trash is full of things with this name. Nothing was deleted.")
