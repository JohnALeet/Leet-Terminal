#!/bin/bash
# Turns Leet Terminal off: takes out the lines install.sh added. Your notes, settings and files stay.
set -eu
cd "$(dirname "$0")"
failed=()
PYTHONPATH=src/blocks python3 -B - <<'P' || failed+=("startup lines")
import os
from base import HOME, replace_file

def clean(file, *ours):
    path = HOME + "/" + file
    try:
        with open(path, "rb") as f: lines, mode = f.readlines(), os.fstat(f.fileno()).st_mode
    except FileNotFoundError: return
    ours = {os.fsencode(line) for line in ours}
    kept = [line for line in lines if line.rstrip(b"\r\n") not in ours]
    if kept != lines:
        replace_file(path + ".before-uninstall", b"".join(lines), mode)
        replace_file(os.path.realpath(path), b"".join(kept), mode)

def source(name, cmd):
    path = "~/.config/ghostty/" + name
    return f"[ -f {path} ] && {cmd} {path}"
clean(".zshrc", source("wave.zsh", "source"), source("leet.zsh", "source"), source("leet-start.zsh", "."))
clean(".bashrc", source("leet.bash", "."), '[[ $- == *i* && -t 1 && -z "$BASH_EXECUTION_STRING" && "$_TOOLS_SHOWN" != "$(tty)" ]] && { export _TOOLS_SHOWN="$(tty)"; ~/.local/bin/tools; }')
clean(".config/ghostty/config", "config-file = leet-linux.conf")
for file in ("config", "config.ghostty"):
    clean("Library/Application Support/com.mitchellh.ghostty/" + file, *(f"config-file = {HOME}/.config/ghostty/{name}.conf" for name in ("leet", "wave")))
P
# Ghostty gets its own icon back, unless you put another one there.
for f in "$HOME"/.local/share/icons/hicolor/*/apps/com.mitchellh.ghostty.png; do
  for ours in src/icons/*.png; do
    if cmp -s "$f" "$ours"; then rm -f "$f" || failed+=("the icon"); break; fi
  done
done
beside=src/blocks/beside.py
python3 "$beside" meter off || failed+=("Claude's usage line")
python3 "$beside" off || failed+=("Claude's hooks")
# Older versions made a copy of Ghostty called Leet Terminal.app, with an updater: stop that too.
launchctl bootout "gui/$(id -u)/local.leet-terminal-update" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/local.leet-terminal-update.plist" || failed+=("the old updater plist")
echo "Open a new terminal window. To remove the files too:"
echo "  rm -r ~/.local/share/leet-blocks ~/.claude/skills/hover-explain"
echo "  rm -f ~/.local/bin/{leet,leet-closer,leet-drop,leet-shell,tools,notes,attach,resume,computers,agents,changes,ai-usage,leet-agents}"
echo "  rm -r ~/.config/ghostty/{backgrounds,btop,yazi,linux,closer}      (backgrounds: the wallpapers, with the add-on)"
echo "  rm -f ~/.config/ghostty/{leet*,halo*.glsl,now-*.glsl,{attach,extras,tools,colours}.zsh,tmux.conf,theme-*.conf,background.conf,accent,web.mjs,shader_now.py,SHORTCUTS.md,windows-profile,projects.json,finish-checks.json} \"$HOME/.config/ghostty/themes/Leet Dark\""
echo "      (leet-settings, your own leet-keys and the looks of your projects are among these)"
echo "  rm -r ~/.cache/leet-blocks ~/.cache/ai-usage"
echo "  rm -r ~/.local/state/leet-terminal       (what you typed in chats, for leet search and leet recover; the chats themselves stay with each AI)"
echo "  rm -f ~/.bashrc.before-uninstall ~/.zshrc.before-uninstall ~/.config/ghostty/config.before-uninstall"
[ -n "${WSL_DISTRO_NAME:-}" ] && echo "  In Windows, delete %LOCALAPPDATA%\\Microsoft\\Windows Terminal\\Fragments\\LeetTerminal   (its profile). The font, Hack Nerd Font Mono, stays in Windows: Settings, Personalization, Fonts."
echo "The line that puts ~/.local/bin on your PATH stays in ~/.zshrc or ~/.bashrc: other programs may use it."
echo "Your notes are in ~/Notes. Copies of files from before the install are in ~/.leet-terminal-backup."
if [ "${#failed[@]}" -gt 0 ]; then
  printf '%s could not be removed.\n' "${failed[@]}" >&2
  exit 1
fi
