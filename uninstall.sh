#!/bin/bash
# Turns Leet Terminal off: takes out the lines install.sh added. Your notes, settings and files stay.
set -eu
for f in "$HOME/.zshrc" "$HOME/.bashrc" "$HOME/.config/ghostty/config" "$HOME/Library/Application Support/com.mitchellh.ghostty/config" "$HOME/Library/Application Support/com.mitchellh.ghostty/config.ghostty"; do
  [ -f "$f" ] || continue
  cp -p "$f" "$f.before-uninstall"
  grep -vE -e '^ *config-file *= *.*ghostty/(leet|wave)\.conf"? *$' "$f.before-uninstall" | grep -vF -e 'ghostty/leet.zsh ] && source' -e '_TOOLS_SHOWN="$(tty)"; ~/.local/bin/tools' -e 'ghostty/leet.bash ] && .' -e 'ghostty/leet-start.zsh ] && .' -e 'config-file = leet-linux.conf' -e 'ghostty/wave.zsh ] && source' > "$f" || true
done
# Claude's usage line, only if it is ours
[ -f "$HOME/.claude/settings.json" ] && python3 - "$HOME/.claude/settings.json" <<'P' || true
import json, sys
d = json.load(open(sys.argv[1]))
if "ai-usage statusline" in str((d.get("statusLine") or {}).get("command")):
    del d["statusLine"]; json.dump(d, open(sys.argv[1], "w"), indent=2)
P
python3 "$HOME/.local/share/leet-blocks/beside.py" off 2>/dev/null || true      # its hooks for simple mode
# Older versions made a copy of Ghostty called Leet Terminal.app, with an updater: stop that too.
launchctl bootout "gui/$(id -u)/local.leet-terminal-update" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/local.leet-terminal-update.plist"
echo "Off. Open a new terminal window. To remove the files too:"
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
