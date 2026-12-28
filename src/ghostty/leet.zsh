# Leet Terminal-style widget keys for Ghostty. Sourced from ~/.zshrc.
if [[ -o interactive && "$TERM_PROGRAM" == ghostty ]]; then
  _leet_ai()      { leet ai      <$TTY >/dev/null 2>&1 }
  _leet_connect() { leet computers <$TTY >/dev/null 2>&1 }
  _leet_bar()     { leet bar     <$TTY >/dev/null 2>&1 }
  _leet_notes()   { leet notes   <$TTY >/dev/null 2>&1 }
  zle -N _leet_notes; zle -N _leet_ai; zle -N _leet_connect; zle -N _leet_bar
  for _m in emacs viins; do
    bindkey -M $_m '\e[9001~' _leet_ai        # Cmd Shift A
    bindkey -M $_m '\e[9002~' _leet_connect   # Cmd G
    bindkey -M $_m '\e[9003~' _leet_bar       # Cmd B
    bindkey -M $_m '\e[9004~' _leet_notes     # Cmd J
  done
  unset _m
  # The x in the corner of each block. Started here, and started again at any
  # prompt if it has stopped. A second copy exits by itself.
  zmodload zsh/datetime; autoload -Uz add-zsh-hook
  _leet_closer() {
    (( EPOCHSECONDS - ${_leet_closer_at:-0} < 5 )) && return
    typeset -g _leet_closer_at=$EPOCHSECONDS
    ( ~/.local/bin/leet-closer </dev/null >/dev/null 2>&1 & )
  }
  _leet_closer
  add-zsh-hook precmd _leet_closer
fi

# A new window or tab opens with the widget bar. To stop that: leet start off
if [[ -o interactive && $TERM_PROGRAM == ghostty && -t 0 && -z $ZSH_EXECUTION_STRING$TMUX && $_TOOLS_SHOWN != $TTY ]] && _room=$(leet _solo $COLUMNS $LINES 2>/dev/null); then
  # the list leaves room for the bar, and for the blocks you locked in place
  [[ $_room == <->\ <-> ]] && typeset -g _tools_wide=${_room% *} _tools_high=${_room#* }
  ( leet _start <$TTY >/dev/null 2>&1 & )
fi; unset _room

[[ -r ~/.config/ghostty/attach.zsh ]] && source ~/.config/ghostty/attach.zsh

# Marks on failed and slow commands, names on tabs, looks of projects
[[ -r ~/.config/ghostty/extras.zsh ]] && source ~/.config/ghostty/extras.zsh

# The clickable list at the top of a new terminal
[[ -r ~/.config/ghostty/tools.zsh ]] && source ~/.config/ghostty/tools.zsh

# "/" lists every command
[[ -r ~/.local/share/leet-blocks/slash.zsh ]] && source ~/.local/share/leet-blocks/slash.zsh
