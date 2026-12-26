# Wave-style widget keys for Ghostty. Sourced from ~/.zshrc.
if [[ -o interactive && "$TERM_PROGRAM" == ghostty ]]; then
  _wave_ai()      { wave ai      <$TTY >/dev/null 2>&1 }
  _wave_connect() { wave computers <$TTY >/dev/null 2>&1 }
  _wave_bar()     { wave bar     <$TTY >/dev/null 2>&1 }
  _wave_notes()   { wave notes   <$TTY >/dev/null 2>&1 }
  zle -N _wave_notes; zle -N _wave_ai; zle -N _wave_connect; zle -N _wave_bar
  for _m in emacs viins; do
    bindkey -M $_m '\e[9001~' _wave_ai        # Cmd Shift A
    bindkey -M $_m '\e[9002~' _wave_connect   # Cmd G
    bindkey -M $_m '\e[9003~' _wave_bar       # Cmd B
    bindkey -M $_m '\e[9004~' _wave_notes     # Cmd J
  done
  unset _m
  # The x in the corner of each block. Started here, and started again at any
  # prompt if it has stopped. A second copy exits by itself.
  zmodload zsh/datetime; autoload -Uz add-zsh-hook
  _wave_closer() {
    (( EPOCHSECONDS - ${_wave_closer_at:-0} < 5 )) && return
    typeset -g _wave_closer_at=$EPOCHSECONDS
    ( ~/.local/bin/wave-closer </dev/null >/dev/null 2>&1 & )
  }
  _wave_closer
  add-zsh-hook precmd _wave_closer
fi

# A new window or tab opens with the widget bar. To stop that: wave start off
if [[ -o interactive && $TERM_PROGRAM == ghostty && -t 0 && -z $ZSH_EXECUTION_STRING$TMUX && $_TOOLS_SHOWN != $TTY ]] && _room=$(wave _solo $COLUMNS $LINES 2>/dev/null); then
  # the list leaves room for the bar, and for the blocks you locked in place
  [[ $_room == <->\ <-> ]] && typeset -g _tools_wide=${_room% *} _tools_high=${_room#* }
  ( wave _start <$TTY >/dev/null 2>&1 & )
fi; unset _room

[[ -r ~/.config/ghostty/attach.zsh ]] && source ~/.config/ghostty/attach.zsh

# The clickable list at the top of a new terminal
[[ -r ~/.config/ghostty/tools.zsh ]] && source ~/.config/ghostty/tools.zsh
