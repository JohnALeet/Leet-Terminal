#!/bin/bash
# Installs Leet Terminal. Safe to run again: it updates what is there.
#   ./install.sh            everything this computer can use
#   ./install.sh --tools    only the commands (notes, git, attach, chats), for any terminal
#   ./install.sh --check    say what is missing and change nothing
#   ./install.sh --moving   also download the moving wallpapers (about 60 MB; Mac)
# Files it would replace are first copied to ~/.leet-terminal-backup/DATE.
set -euo pipefail
cd "$(dirname "$0")"
MODE=${1:-all}; SRC=$PWD/src
BIN=$HOME/.local/bin BLOCKS=$HOME/.local/share/leet-blocks CONF=$HOME/.config/ghostty
KEEP=$HOME/.leet-terminal-backup/$(date +%Y%m%d-%H%M%S)
say() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!  \033[0m %s\n' "$*"; }
case "$(uname -s)" in
  Darwin) OS=mac ;;
  Linux) OS=linux; [ -n "${TERMUX_VERSION:-}" ] && OS=android ;;
  *) echo "This installer runs on macOS, Linux, Windows (inside WSL) and Android (inside Termux)."; exit 1 ;;
esac
case "$MODE" in all|--tools|--check|--moving) ;; *) echo "Use: ./install.sh [--tools | --check | --moving]"; exit 1 ;; esac
FULL=1; if [ "$OS" = android ] || [ "$MODE" = --tools ]; then FULL=; fi
MOVING_URL=https://github.com/JohnALeet/Leet-Terminal/releases/download/wallpapers-2/moving-wallpapers-2.tar.gz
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
  have btop || optional+=("btop, for the sysinfo block: sudo apt install btop")
  have node || optional+=("Node, for the web block: sudo apt install nodejs")
  have yazi || optional+=("yazi, for the files block: https://yazi-rs.github.io/docs/installation")
  have ghostty || missing+=("Ghostty, for the full look: https://ghostty.org/docs/install/binary")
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
for f in "$SRC"/blocks/*; do put "$f" "$BLOCKS/$(basename "$f")"; done
putpy "$SRC/bin/ai-usage" "$BIN/ai-usage"
# Python, not sh: leet starts it as "python3 ~/.local/bin/notes".
printf '#!%s\nimport os, sys\nos.execv("%s", ["%s", "%s/notes.py"] + sys.argv[1:])\n' "$PY" "$PY" "$PY" "$BLOCKS" > "$BIN/notes"
for c in attach resume computers agents; do printf '#!/bin/sh\nexec %s %s/blocks.py %s "$@"\n' "$PY" "$BLOCKS" $c > "$BIN/$c"; done
printf '#!/bin/sh\nexec %s %s/blocks.py git "$@"\n' "$PY" "$BLOCKS" > "$BIN/changes"
chmod +x "$BIN"/{notes,attach,resume,computers,agents,changes,ai-usage}
rc=$HOME/.bashrc; case "${SHELL:-}" in *zsh) rc=$HOME/.zshrc ;; esac
line "$rc" 'export PATH="$HOME/.local/bin:$PATH"'

if [ -n "$FULL" ]; then
  say "Themes, wallpapers and settings"
  putpy "$SRC/bin/leet" "$BIN/leet"
  (cd "$SRC/ghostty" && find . -type f) | while read -r f; do
    case $f in ./leet-keys|./leet-computers)                 # you may have changed these: yours stay, ours go beside them
      [ -e "$CONF/$f" ] && ! cmp -s "$SRC/ghostty/$f" "$CONF/$f" && { cp "$SRC/ghostty/$f" "$CONF/$f.new"; continue; } ;;
    esac
    put "$SRC/ghostty/${f#./}" "$CONF/${f#./}"
  done
  if [ "$OS" = mac ]; then
    say "The Mac helper (wallpaper, close buttons, tab menu)"
    if have swiftc; then
      swiftc -O "$SRC/mac/closer.swift" -o "$BIN/leet-closer.new" 2>/dev/null && mv "$BIN/leet-closer.new" "$BIN/leet-closer" || warn "The wallpaper helper didn't build; the old one stays. Try: swiftc -O src/mac/closer.swift"
      swiftc -O "$SRC/mac/drop.swift" -o "$BIN/leet-drop.new" 2>/dev/null && mv "$BIN/leet-drop.new" "$BIN/leet-drop" || warn "The drop helper didn't build; the old one stays."
      mkdir -p "$KEEP"; cp "$SRC/mac/agents.swift" "$KEEP/main.swift"
      swiftc -O "$KEEP/main.swift" -o "$BIN/leet-agents.new" 2>/dev/null && mv "$BIN/leet-agents.new" "$BIN/leet-agents" || warn "The agents panel didn't build; the old one stays."; rm "$KEEP/main.swift"
    else warn "Skipped: install Apple's command line tools, then run this again."; fi
    if [ -d /Applications/Ghostty.app ]; then
      say "The Leet Terminal app (a copy of Ghostty with its own name and icon, kept up to date)"
      [ -e "$CONF/leet-icon.png" ] || cp "$SRC/mac/leet-icon.png" "$CONF/leet-icon.png"       # an icon you chose stays
      put "$SRC/mac/leet-app-update" "$BIN/leet-app-update"; chmod +x "$BIN/leet-app-update"
      agent="$HOME/Library/LaunchAgents/local.leet-terminal-update.plist"; mkdir -p "$(dirname "$agent")"
      cat > "$agent.new" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>local.leet-terminal-update</string>
    <key>ProgramArguments</key><array><string>/bin/bash</string><string>$BIN/leet-app-update</string></array>
    <key>RunAtLoad</key><true/>
    <key>StartInterval</key><integer>3600</integer>
    <key>WatchPaths</key><array><string>/Applications/Ghostty.app/Contents/Info.plist</string><string>$CONF/leet-icon.png</string></array>
    <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string></dict>
    <key>StandardOutPath</key><string>$HOME/Library/Logs/leet-app-update.log</string>
    <key>StandardErrorPath</key><string>$HOME/Library/Logs/leet-app-update.log</string>
    <key>LowPriorityIO</key><true/>
    <key>Nice</key><integer>10</integer>
</dict>
</plist>
PLIST
      mv "$agent.new" "$agent"
      launchctl bootout "gui/$(id -u)/local.leet-terminal-update" 2>/dev/null || true
      for _ in 1 2 3 4 5 6 7 8 9 10; do launchctl print "gui/$(id -u)/local.leet-terminal-update" >/dev/null 2>&1 || break; sleep 1; done
      launchctl bootstrap "gui/$(id -u)" "$agent" || warn "The app's updater didn't start. Run: leet-app-update"
      "$BIN/leet-app-update" --now || warn "Leet Terminal.app wasn't made. See ~/Library/Logs/leet-app-update.log"
      have brew && ! brew list --cask ghostty >/dev/null 2>&1 && warn "So Ghostty can be kept up to date: brew install --cask --adopt ghostty"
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
    put "$SRC/linux/config.ghostty" "$CONF/leet-linux.conf"
    line "$CONF/config" "config-file = leet-linux.conf"
  fi
  if [ ! -e "$CONF/leet-settings" ]; then                  # a new install starts calm: the light stands still
    printf '# Leet Terminal'"'"'s settings.\nmotion off\n' > "$CONF/leet-settings"
  fi
  if [ "$MODE" = --moving ]; then
    say "Moving wallpapers (about 60 MB)"
    t=$(mktemp); if curl -fL# "$MOVING_URL" -o "$t" && tar -xzf "$t" -C "$CONF/backgrounds"; then say "They move from the next wallpaper on."
    else warn "Couldn't download them. The wallpapers stay still; try again later with: ./install.sh --moving"; fi; rm -f "$t"
  fi
  want="pixel dark"; grep -q '^theme ' "$CONF/leet-settings" 2>/dev/null && want=again     # keep a theme you chose
  "$PY" "$BIN/leet" theme $want || warn "The theme could not be set yet. Try later: leet theme pixel"
fi

if have claude; then
  say "Cards and buttons inside Claude Code"
  (cd "$SRC/claude-mod/hover-explain" && find . -type f) | while read -r f; do put "$SRC/claude-mod/hover-explain/${f#./}" "$HOME/.claude/skills/hover-explain/${f#./}"; done
fi
rmdir "$KEEP" 2>/dev/null || true
[ -d "$KEEP" ] && say "What was there before is in $KEEP"
say "Done. Open a new terminal window."
[ "$OS" = mac ] && [ -n "$FULL" ] && [ -d "/Applications/Leet Terminal.app" ] && echo "    Open Leet Terminal from Applications. macOS will ask to let it use Accessibility: say yes, or the close buttons and tab menu stay hidden."
exit 0
