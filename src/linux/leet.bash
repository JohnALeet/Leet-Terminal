# Leet Terminal-style blocks: this computer opens Leet Terminal, and in it the list of tools at the top of each new terminal
# A plain shell instead: LEET_PLAIN=1 bash
if [[ $- == *i* ]] && [ -t 0 ] && [ -t 1 ] && [ -z "$BASH_EXECUTION_STRING$TMUX$LEET_PLAIN$VSCODE_IPC_HOOK_CLI" ] && [ "$TERM" != dumb ] && [ "$TERM_PROGRAM" != vscode ] && [ "$SHLVL" -le 2 ] && command -v tmux >/dev/null && [ -x ~/.local/bin/leet-shell ]; then
  ~/.local/bin/leet-shell && exit                          # if it cannot start, you get this shell
fi
if [[ $- == *i* ]] && [ -t 1 ] && [ -z "$BASH_EXECUTION_STRING" ] && [ "$TERM" != dumb ] && [ "$_TOOLS_SHOWN" != "$(tty)" ]; then
  ( python3 ~/.local/share/leet-blocks/jobs.py _wake </dev/null >/dev/null 2>&1 & )
  export _TOOLS_SHOWN="$(tty)"; ~/.local/bin/tools
fi
if [[ $- == *i* && -n $TMUX && -n $TMUX_PANE ]]; then       # the list is drawn again when the block changes size, until you run something
  _leet_live=~/.cache/leet-blocks/list/${TMUX_PANE#%}
  _leet_again() { [ -e "$_leet_live.live" ] && { printf '\e[H\e[2J\e[3J'; ~/.local/bin/tools $(<"$_leet_live.live"); }; }
  bind -x '"\e[9103~": _leet_again'; bind -x '"\e\e[9103~": _leet_again'      # the second: you had just pressed Esc
  PS0+='$(command rm -f "$_leet_live.live")'
fi
if [[ $- == *i* && -r ~/.local/share/leet-blocks/wrap.py ]]; then   # AI programs run inside Leet's helper: unsent words come back, changes can be undone, alerts
  for _c in claude kiro-cli gemini codex aider opencode goose copilot cursor-agent qwen; do      # NO_WRAP=1 claude starts one without it
    alias "$_c" >/dev/null 2>&1 || eval "function $_c { if [[ -t 0 && -t 1 && -z \$NO_WRAP ]] && type -P $_c >/dev/null; then python3 ~/.local/share/leet-blocks/wrap.py $_c \"\$@\"; else command $_c \"\$@\"; fi; }"
  done; unset _c
fi
if [[ $- == *i* ]]; then                                   # why: what went wrong with the last command
  _leet_was() { _leet_status=$?; local l; l=$(HISTTIMEFORMAT= history 1); l=${l#*[0-9]  }; [[ $l == why* ]] || _leet_last=$l; return $_leet_status; }
  if [[ $(declare -p PROMPT_COMMAND 2>/dev/null) == "declare -a"* ]]; then PROMPT_COMMAND=(_leet_was "${PROMPT_COMMAND[@]}"); else PROMPT_COMMAND="_leet_was${PROMPT_COMMAND:+; $PROMPT_COMMAND}"; fi
  why() { WHY_COMMAND=${*:-$_leet_last} WHY_STATUS=$_leet_status python3 ~/.local/share/leet-blocks/why.py; }
fi
[ -r ~/.local/share/leet-blocks/slash.bash ] && . ~/.local/share/leet-blocks/slash.bash   # "/" lists every command
# End of Leet Terminal-style blocks
