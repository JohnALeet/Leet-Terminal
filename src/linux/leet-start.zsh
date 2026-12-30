# This computer opens Leet Terminal (its blocks run bash). A plain shell instead: LEET_PLAIN=1 zsh
if [[ -o interactive && -t 0 && -t 1 && -z "$ZSH_EXECUTION_STRING$TMUX$LEET_PLAIN$VSCODE_IPC_HOOK_CLI" && $TERM != dumb && $TERM_PROGRAM != vscode && $SHLVL -le 2 && -x ~/.local/bin/leet-shell ]] && command -v tmux >/dev/null; then
  ~/.local/bin/leet-shell && exit                          # if it cannot start, you get this shell
fi
