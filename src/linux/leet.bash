# Leet Terminal-style blocks: this computer opens Leet Terminal, and in it the list of tools at the top of each new terminal
# A plain shell instead: LEET_PLAIN=1 bash
if [[ $- == *i* ]] && [ -t 0 ] && [ -t 1 ] && [ -z "$BASH_EXECUTION_STRING$TMUX$LEET_PLAIN$VSCODE_IPC_HOOK_CLI" ] && [ "$TERM" != dumb ] && [ "$TERM_PROGRAM" != vscode ] && [ "$SHLVL" -le 2 ] && command -v tmux >/dev/null && [ -x ~/.local/bin/leet-shell ]; then
  ~/.local/bin/leet-shell && exit                          # if it cannot start, you get this shell
fi
if [[ $- == *i* ]] && [ -t 1 ] && [ -z "$BASH_EXECUTION_STRING" ] && [ "$TERM" != dumb ] && [ "$_TOOLS_SHOWN" != "$(tty)" ]; then
  export _TOOLS_SHOWN="$(tty)"; ~/.local/bin/tools
fi
[ -r ~/.local/share/leet-blocks/slash.bash ] && . ~/.local/share/leet-blocks/slash.bash   # "/" lists every command
