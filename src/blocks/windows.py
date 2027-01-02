#!/usr/bin/env python3
"""The "Leet Terminal" profile in Windows Terminal: its colours, font and wallpaper. Written by install.sh inside WSL, and
again whenever the theme or the wallpaper changes. Windows Terminal reads it when it starts, so a new wallpaper shows after
you close all its windows and open it again. Effects and moving pictures are Ghostty's; Windows Terminal has none.
  windows.py FOLDER DISTRO     write the profile there, and remember where"""
import json, os, re, shutil, subprocess, sys

G = os.path.expanduser("~/.config/ghostty/")
WHERE = G + "windows-profile"                              # the profile's folder, then the name of this Linux
FILE = "/leet-terminal.json"

def where():
    try:
        folder, distro = open(WHERE).read().split("\n")[:2]
        return (folder, distro) if os.path.isdir(folder) else None
    except (OSError, ValueError):
        return None

def of_windows(path):
    m = re.match(r"/mnt/([a-z])/(.*)", path)
    if m:
        return m[1].upper() + ":\\" + m[2].replace("/", "\\")
    return subprocess.run(["wslpath", "-w", path], capture_output=True, text=True).stdout.strip()

def copy(file, to):
    """A file for Windows Terminal to read, whole or not at all."""
    if not os.path.exists(to) or os.path.getsize(to) != os.path.getsize(file):
        shutil.copyfile(file, to + ".new")
        os.replace(to + ".new", to)
    return of_windows(to)

def profile(distro, picture="", strength=0.0, icon=""):
    s = open(G + "theme-now.conf").read()
    c = lambda k: "#" + re.search(rf"(?m)^{k} = #(\w{{6}})", s)[1]
    names = "black red green yellow blue purple cyan white".split()
    names += ["bright" + n.capitalize() for n in names]
    scheme = {"name": "Leet Terminal", "background": c("background"), "foreground": c("foreground"), "cursorColor": c("cursor-color"), "selectionBackground": c("selection-background")}
    scheme.update({names[int(i)]: "#" + v for i, v in re.findall(r"(?m)^palette = (\d+)=#(\w{6})", s) if int(i) < 16})
    p = {"guid": "{5b1d1e57-1ee7-4c0d-9a51-7e2f0c1ee700}", "name": "Leet Terminal", "commandline": f'wsl.exe -d {distro} --cd ~ -- bash -lc "LEET_ICONS=1 ~/.local/bin/leet-shell || exec bash -l"',
         "font": {"face": "Hack Nerd Font Mono", "size": 12, "cellHeight": "1.35"}, "colorScheme": "Leet Terminal", "scrollbarState": "hidden", "padding": "8", "pathTranslationStyle": "wsl"}
    if icon:
        p["icon"] = icon
    if picture:
        p.update(backgroundImage=picture, backgroundImageOpacity=round(float(strength), 2), backgroundImageStretchMode="uniformToFill")
    return {"profiles": [p], "schemes": [scheme]}

def put(picture, strength):
    """Give the profile this picture and the theme's colours. False if this computer has no such profile."""
    at = where()
    if not at:
        return False
    folder, distro = at
    try:
        name = ""
        if picture and float(strength) > 0:
            name = f"{folder}/wallpaper-{os.path.basename(picture)}"
            shown = copy(picture, name)
        icon = os.path.exists(G + "leet-icon.png") and copy(G + "leet-icon.png", folder + "/leet-icon.png")
        new = json.dumps(profile(distro, name and shown, strength, icon), indent=2)
        try:
            old = open(folder + FILE, encoding="utf-8").read()
        except OSError:
            old = ""
        if new != old:
            with open(folder + FILE + ".new", "w", encoding="utf-8") as f:
                f.write(new)
            os.replace(folder + FILE + ".new", folder + FILE)
            for n in os.listdir(folder):                   # the one before may still be on a screen: it goes at the next change
                if n.startswith("wallpaper-") and n not in (os.path.basename(name), os.path.basename(re.sub(r".*\\\\", "", (re.search(r'"backgroundImage": "([^"]+)"', old) or ["", ""])[1]))):
                    os.unlink(f"{folder}/{n}")
        return True
    except (OSError, ValueError, TypeError):
        return False

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    os.makedirs(sys.argv[1], exist_ok=True)
    with open(WHERE, "w") as f:
        f.write("\n".join(sys.argv[1:]) + "\n")
    try:
        now = open(G + "backgrounds/now.txt").read().split()
    except OSError:
        now = ["", "0"]
    sys.exit(0 if put(now[0] and G + "backgrounds/" + now[0], now[1]) else 1)
