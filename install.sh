#!/bin/bash
# Installs Leet Terminal. Safe to run again: it updates what is there.
#   ./install.sh            everything this computer can use
#   ./install.sh --tools    only the commands (notes, git, attach, chats), for any terminal
#   ./install.sh --check    say what is missing and change nothing
#   ./install.sh --wallpapers   also download the wallpaper add-on: 144 more (7 MB)
#   ./install.sh --moving       the add-on, and the moving versions (73 MB more; they move on a Mac)
# Files it would replace are first copied to ~/.leet-terminal-backup/DATE.
set -euo pipefail
cd "$(dirname "$0")"
MODE=${1:-all}; SRC=$PWD/src
ICONS=$HOME/.local/share/icons/hicolor BIN=$HOME/.local/bin BLOCKS=$HOME/.local/share/leet-blocks CONF=$HOME/.config/ghostty
KEEP=$HOME/.leet-terminal-backup/$(date +%Y%m%d-%H%M%S)
say() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!  \033[0m %s\n' "$*"; }
case "$(uname -s)" in
  Darwin) OS=mac ;;
  Linux) OS=linux; [ -n "${TERMUX_VERSION:-}" ] && OS=android ;;
  *) echo "This installer runs on macOS, Linux, Windows (inside WSL) and Android (inside Termux)."; exit 1 ;;
esac
case "$MODE" in all|--tools|--check|--wallpapers|--moving) ;; *) echo "Use: ./install.sh [--tools | --check | --wallpapers | --moving]"; exit 1 ;; esac
FULL=1; if [ "$OS" = android ] || [ "$MODE" = --tools ]; then FULL=; fi
ADDON=${LEET_ADDON:-https://github.com/JohnALeet/Leet-Terminal/releases/download/wallpapers-5}      # for tests: file:///some/folder
ADDON_SUM=9d50a37e5fc6369e760651728100302bb62523026f904b7d03c543560a656327 MOVING_SUM=e12afbd57a84d13fbec16770b44b01959507c014cb5c48d1d3fcdf874afca3f8
have() { command -v "$1" >/dev/null 2>&1; }

# ---- what is needed, and what only some blocks use
missing=(); optional=()
if [ "$OS" = mac ] && [ -n "$FULL" ]; then
  [ -d /Applications/Ghostty.app ] || missing+=("Ghostty: brew install --cask ghostty")
  have swiftc || missing+=("Apple's command line tools: xcode-select --install")
  have node || optional+=("Node, for the web block: brew install node")
  have btop || optional+=("btop, for the sysinfo block: brew install btop")
  have yazi || optional+=("yazi, for the files block: brew install yazi")
  ls ~/Library/Fonts /Library/Fonts 2>/dev/null | grep -qi HackNerdFont || missing+=("The font: brew install --cask font-hack-nerd-font")
elif [ "$OS" = linux ] && [ -n "$FULL" ]; then
  for c in tmux git; do have $c || missing+=("$c: sudo apt install $c   (or your system's way)"); done
  if have tmux && ! tmux -V | awk '{split($2, v, "."); gsub(/[^0-9]/, "", v[1]); exit !(v[1] == "" || v[1] * 100 + v[2] >= 304)}'; then
    missing+=("tmux 3.4 or newer, for blocks and tabs (Ubuntu 24.04 has it; this is $(tmux -V))")
  fi
  have btop || optional+=("btop, for the sysinfo block: sudo apt install btop")
  have node || optional+=("Node, for the web block: sudo apt install nodejs")
  have yazi || optional+=("yazi, for the files block: https://yazi-rs.github.io/docs/installation")
  have file || optional+=("file, for the files block: sudo apt install file")
  [ -n "${WSL_DISTRO_NAME:-}" ] || have ghostty || missing+=("Ghostty, for the full look: https://ghostty.org/docs/install/binary")
fi
PY=/usr/bin/python3; [ -x $PY ] || PY=$(command -v python3 || true)
[ -n "$PY" ] || missing+=("Python 3.8 or newer")
if [ ${#missing[@]} -gt 0 ]; then
  warn "Not found on this computer:"; printf '     %s\n' "${missing[@]}"
fi
if [ ${#optional[@]} -gt 0 ]; then
  echo "    Optional, for one block each (the rest works without them):"; printf '     %s\n' "${optional[@]}"
fi
[ "$MODE" = --check ] && { [ ${#missing[@]} -eq 0 ] && say "Everything needed is here."; exit 0; }
[ -n "$PY" ] || exit 1

put() {                                                    # put FILE PLACE: keeps a copy of what was there
  mkdir -p "$(dirname "$2")"
  if [ -e "$2" ] && ! cmp -s "$1" "$2"; then mkdir -p "$KEEP$(dirname "$2")"; cp -p "$2" "$KEEP$2"; fi
  cp -p "$1" "$2.new" && mv "$2.new" "$2"
}
putpy() {                                                  # put, for a program that names /usr/bin/python3
  local t; t=$(mktemp); sed "s|/usr/bin/python3|$PY|g" "$1" > "$t"; chmod 755 "$t"; put "$t" "$2"; rm -f "$t"
}
line() {                                                   # line FILE TEXT: adds the line once
  mkdir -p "$(dirname "$1")"; touch "$1"
  grep -qxF -e "$2" "$1" && return
  mkdir -p "$KEEP$(dirname "$1")"; [ -e "$KEEP$1" ] || cp -p "$1" "$KEEP$1"
  [ -z "$(tail -c 1 "$1")" ] || echo >> "$1"               # the last line had no end
  printf '%s\n' "$2" >> "$1"
}

say "Commands and blocks"
for f in "$SRC"/blocks/*; do [ -f "$f" ] || continue; put "$f" "$BLOCKS/$(basename "$f")"; done
putpy "$SRC/bin/ai-usage" "$BIN/ai-usage"
# Python, not sh: leet starts it as "python3 ~/.local/bin/notes".
small() { local t; t=$(mktemp); cat > "$t"; chmod 755 "$t"; if [ -L "$BIN/$1" ]; then rm -f "$BIN/$1"; fi; put "$t" "$BIN/$1"; rm -f "$t"; }      # a link would send this into the file behind it
printf '#!%s\nimport os, sys\nos.execv("%s", ["%s", "%s/notes.py"] + sys.argv[1:])\n' "$PY" "$PY" "$PY" "$BLOCKS" | small notes
for c in attach resume computers agents; do printf '#!/bin/sh\nexec "%s" "%s/blocks.py" %s "$@"\n' "$PY" "$BLOCKS" $c | small $c; done
printf '#!/bin/sh\nexec "%s" "%s/blocks.py" git "$@"\n' "$PY" "$BLOCKS" | small changes
rc=$HOME/.bashrc; case "${SHELL:-}" in *zsh) rc=$HOME/.zshrc ;; esac
line "$rc" 'export PATH="$HOME/.local/bin:$PATH"'

if [ -n "$FULL" ]; then
  say "Themes, wallpapers and settings"
  putpy "$SRC/bin/leet" "$BIN/leet"
  (cd "$SRC/ghostty" && find . -type f) | while read -r f; do
    case $f in ./backgrounds/*.txt) continue ;; esac         # the lists of wallpapers: below
    case $f in ./leet-keys|./leet-computers)                 # you may have changed these: yours stay, ours go beside them
      [ -e "$CONF/$f" ] && ! cmp -s "$SRC/ghostty/$f" "$CONF/$f" && { cp "$SRC/ghostty/$f" "$CONF/$f.new"; continue; } ;;
    esac
    put "$SRC/ghostty/${f#./}" "$CONF/${f#./}"
  done
  add() {                                                  # add FILE SUM: unpack one part of the add-on
    local t; t=$(mktemp)
    if curl -fL# "$ADDON/$1" -o "$t" && [ "$("$PY" -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$t")" = "$2" ] && tar -xzf "$t" -C "$CONF/backgrounds"; then rm -f "$t"
    else rm -f "$t"; warn "The add-on didn't arrive whole, so nothing of $1 was used. Try again later with: ./install.sh $MODE"; return 1; fi
  }
  case $MODE in --wallpapers|--moving)
    say "The wallpaper add-on"; add wallpapers.tar.gz "$ADDON_SUM" || true
    if [ "$MODE" = --moving ]; then say "The moving versions (73 MB)"; add wallpapers-moving.tar.gz "$MOVING_SUM" || true; fi ;;
  esac
  # The lists say which wallpapers take turns. Your own changes stay: a line is added once, and one you delete stays away.
  "$PY" - "$SRC/ghostty/backgrounds" "$CONF/backgrounds" <<'P'
import glob, os, re, sys
ours, there = sys.argv[1:]
def read(p):
    try: return open(p, encoding="utf-8").read().splitlines()
    except OSError: return []
name = lambda l: re.split(r"\.png|\.jpg|:|\s", l)[0]
known = there + "/offered.txt"
offered, first = set(read(known)), not os.path.exists(known)
for p in sorted(glob.glob(ours + "/*.txt")):
    f = os.path.basename(p); yours, base, more = read(there + "/" + f), read(p), read(there + "/addon/" + f)
    have = {name(l) for l in yours if l[:1] != "#"}
    if first and yours: offered |= {f + " " + name(l) for l in base if l[:1] != "#"}      # from before this list was kept
    new = [l for l in base + more if l.strip() and (not yours if l[0] == "#" else name(l) not in have and f + " " + name(l) not in offered)]
    if new or not yours:
        with open(there + "/" + f + ".new", "w", encoding="utf-8") as o: o.write("".join(l + "\n" for l in yours + new))
        os.replace(there + "/" + f + ".new", there + "/" + f)
    offered |= {f + " " + name(l) for l in base + more if l.strip() and l[0] != "#"}
with open(known, "w", encoding="utf-8") as o: o.write("".join(l + "\n" for l in sorted(offered)))
P
  # leet update sends these to your other computers, whatever kind this one is
  for f in "$SRC"/linux/*; do put "$f" "$CONF/linux/$(basename "$f")"; done
  put "$SRC/linux/leet.bash" "$CONF/linux/bashrc-add"
  for f in "$SRC"/mac/*.swift "$SRC"/mac/closer/*.swift; do put "$f" "$CONF/closer/${f#"$SRC/mac/"}"; done
  old=$CONF/closer/closer.swift                            # the helper was one file: now it is the folder closer/closer
  if [ -e "$old" ]; then mkdir -p "$KEEP$CONF/closer"; mv "$old" "$KEEP$old"; fi
  if [ "$OS" = mac ]; then
    say "The Mac helper (wallpaper, close buttons, tab menu)"
    if have swiftc; then
      swiftc -O -wmo "$SRC"/mac/closer/*.swift -o "$BIN/leet-closer.new" 2>/dev/null && mv "$BIN/leet-closer.new" "$BIN/leet-closer" || warn "The wallpaper helper didn't build; the old one stays. Try: swiftc -O -wmo src/mac/closer/*.swift -o leet-closer"
      swiftc -O "$SRC/mac/drop.swift" -o "$BIN/leet-drop.new" 2>/dev/null && mv "$BIN/leet-drop.new" "$BIN/leet-drop" || warn "The drop helper didn't build; the old one stays."
      mkdir -p "$KEEP"; cp "$SRC/mac/agents.swift" "$KEEP/main.swift"
      swiftc -O "$KEEP/main.swift" -o "$BIN/leet-agents.new" 2>/dev/null && mv "$BIN/leet-agents.new" "$BIN/leet-agents" || warn "The agents panel didn't build; the old one stays."; rm "$KEEP/main.swift"
    else warn "Skipped: install Apple's command line tools, then run this again."; fi
    if [ -d /Applications/Ghostty.app ]; then
      say "The Leet Terminal icon for Ghostty's Dock"
      # An icon you chose stays; the first Leet icon (this sum) makes way for the new one.
      if [ ! -e "$CONF/leet-icon.png" ] || [ "$(shasum -a 256 <"$CONF/leet-icon.png" | cut -c1-64)" = 4d4ead7f56a513bf89a8a450cb38c01c9e61ee6f6490968875f989c83f954483 ]; then
        put "$SRC/icons/1024.png" "$CONF/leet-icon.png"
      fi
      # Ghostty shows ~/.config/ghostty/Ghostty.icns while it runs (leet.conf: macos-icon = custom).
      # Make it from the picture, at every size macOS asks for.
      set_=$(mktemp -d)/Leet.iconset; mkdir -p "$set_"
      for s in 16 32 128 256 512; do
        sips -z $s $s "$CONF/leet-icon.png" --out "$set_/icon_${s}x${s}.png" >/dev/null
        sips -z $((s*2)) $((s*2)) "$CONF/leet-icon.png" --out "$set_/icon_${s}x${s}@2x.png" >/dev/null
      done
      iconutil -c icns "$set_" -o "$CONF/Ghostty.icns" || warn "The Dock icon wasn't made; Ghostty keeps its own."
      rm -rf "$(dirname "$set_")"
    fi
    main="$HOME/Library/Application Support/com.mitchellh.ghostty/config"
    [ -e "$main.ghostty" ] && main="$main.ghostty"
    line "$main" "config-file = $CONF/leet.conf"
    line "$HOME/.zshrc" '[ -f ~/.config/ghostty/leet.zsh ] && source ~/.config/ghostty/leet.zsh'
  else
    putpy "$SRC/linux/leet-shell" "$BIN/leet-shell"; putpy "$SRC/linux/tools" "$BIN/tools"
    put "$SRC/linux/tmux.conf" "$CONF/tmux.conf"; put "$SRC/linux/halo-linux.glsl" "$CONF/halo-linux.glsl"; put "$SRC/linux/shader_now.py" "$CONF/shader_now.py"
    line "$HOME/.bashrc" '[ -f ~/.config/ghostty/leet.bash ] && . ~/.config/ghostty/leet.bash'
    put "$SRC/linux/leet.bash" "$CONF/leet.bash"
    case "${SHELL:-}" in *zsh)                              # your terminals start with zsh: it opens Leet Terminal too
      put "$SRC/linux/leet-start.zsh" "$CONF/leet-start.zsh"
      line "$HOME/.zshrc" '[ -f ~/.config/ghostty/leet-start.zsh ] && . ~/.config/ghostty/leet-start.zsh' ;;
    esac
    put "$SRC/linux/config.ghostty" "$CONF/leet-linux.conf"
    put "$SRC/icons/256.png" "$CONF/leet-icon.png"     # for Windows Terminal: windows.py
    # Your own icons go before the system's: the menu and the dock show this one for Ghostty.
    for s in 16 32 128 256 512; do
      put "$SRC/icons/$s.png" "$ICONS/${s}x$s/apps/com.mitchellh.ghostty.png"
      put "$SRC/icons/$((s*2)).png" "$ICONS/${s}x$s@2/apps/com.mitchellh.ghostty.png"
    done
    line "$CONF/config" "config-file = leet-linux.conf"
  fi
  want=$(PYTHONPATH="$BLOCKS" "$PY" - <<'P'
import base, os
with base.edit_settings() as s:
    if not os.path.exists(base.SETTINGS): s["motion"] = "off"
    print("again" if "theme" in s else "steel dark")
P
)
  "$PY" "$BIN/leet" theme $want || warn "The theme could not be set yet. Try later: leet theme steel"
fi

# Claude's session, week and context meter under its text box. A status line of your own stays.
"$PY" "$BLOCKS/beside.py" meter on "$KEEP" || warn "Claude's usage line could not be added to ~/.claude/settings.json."

[ "$OS" = android ] || "$PY" "$BLOCKS/beside.py" on || warn "Claude's hooks could not be added. Run: leet check"

# Windows: a "Leet Terminal" profile in Windows Terminal, with a font that has the icons.
if [ "$OS" = linux ] && [ -n "$FULL" ] && [ -n "${WSL_DISTRO_NAME:-}" ]; then
  say "Windows Terminal: a Leet Terminal profile, and its font"
  win=${LEET_WINDOWS:-$(cd /mnt/c 2>/dev/null && wslpath -u "$(/mnt/c/Windows/System32/cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')" 2>/dev/null || true)}      # LEET_WINDOWS: for tests
  if [ -d "$win" ]; then
    fonts=$win/Microsoft/Windows/Fonts
    if ! { ls "$fonts" 2>/dev/null || true; ls /mnt/c/Windows/Fonts 2>/dev/null || true; } | grep -i '^HackNerdFontMono-Regular' >/dev/null; then
      t=$(mktemp)
      if "$PY" - "$t" "$fonts" <<'P'
import hashlib, os, sys, urllib.request, zipfile
t, to = sys.argv[1:]
urllib.request.urlretrieve("https://github.com/ryanoasis/nerd-fonts/releases/download/v3.4.0/Hack.zip", t)
assert hashlib.sha256(open(t, "rb").read()).hexdigest() == "8ca33a60c791392d872b80d26c42f2bfa914a480f9eb2d7516d9f84373c36897"
os.makedirs(to, exist_ok=True)
z = zipfile.ZipFile(t)
for k in ("Regular", "Bold", "Italic", "BoldItalic"):
    with open(f"{to}/HackNerdFontMono-{k}.ttf", "wb") as f: f.write(z.read(f"HackNerdFontMono-{k}.ttf"))
P
      then
        [ -n "${LEET_WINDOWS:-}" ] || for k in Regular Bold Italic BoldItalic; do
          /mnt/c/Windows/System32/reg.exe add 'HKCU\Software\Microsoft\Windows NT\CurrentVersion\Fonts' /v "Hack Nerd Font Mono $k (TrueType)" /t REG_SZ /d "$(wslpath -w "$fonts/HackNerdFontMono-$k.ttf")" /f >/dev/null 2>&1 || warn "Windows did not take the font. Double-click it in: $(wslpath -w "$fonts")"
        done
      else warn "The icon font did not arrive. Install Hack from https://www.nerdfonts.com, or run this again."; fi
      rm -f "$t"
    fi
    # Your own profiles may have a font with the icons already.
    if grep -qsE '"face": *"[^"]*(Nerd| NF)' "$win"/Packages/Microsoft.WindowsTerminal*/LocalState/settings.json; then
      PYTHONPATH="$BLOCKS" "$PY" -c 'import base
with base.edit_settings() as s: s.setdefault("icons", "on")'
    fi
    "$PY" "$BLOCKS/windows.py" "$win/Microsoft/Windows Terminal/Fragments/LeetTerminal" "$WSL_DISTRO_NAME" || warn "The Windows Terminal profile could not be written."
  else warn "Windows' folder was not found, so there is no Windows Terminal profile. See docs/INSTALL.md."; fi
fi

if have claude || [ -x "$HOME/.local/bin/claude" ]; then
  say "Cards and buttons inside Claude Code"
  (cd "$SRC/claude-mod/hover-explain" && find . -type f) | while read -r f; do put "$SRC/claude-mod/hover-explain/${f#./}" "$HOME/.claude/skills/hover-explain/${f#./}"; done
fi
rmdir "$KEEP" 2>/dev/null || true
[ -d "$KEEP" ] && say "What was there before is in $KEEP"
say "Done. Open a new terminal window."
[ -n "${WSL_DISTRO_NAME:-}" ] && [ -n "$FULL" ] && echo "    Close every Windows Terminal window, open it again, and choose Leet Terminal in the menu beside the + (the small arrow)."
[ "$OS" = mac ] && [ -n "$FULL" ] && echo "    Quit and reopen Ghostty. If macOS asks to let it use Accessibility, say yes, or the close buttons and tab menu stay hidden."
exit 0
