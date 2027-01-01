# Cmd A, attaching files, and programs that can take dropped files. Sourced from leet.zsh, in any terminal app.
# Ask for row and col. The click pipe also asks for ch and width.
_term_reply() {
  local r k; local -F SECONDS=0 wait
  print -n "$1\e[6n" >$TTY
  while (( (wait = 1 - SECONDS) > 0 )) && IFS= LC_ALL=C read -rsk1 -u0 -t $wait k; do
    r+=$k
    if [[ -n $1 && -z $ch && $k == t && $r =~ $'\e\\[6;([0-9]+);([0-9]+)t$' ]]; then ch=$match[1] width=$match[2] r=${r%"$MATCH"}
    elif [[ -z $row && $k == R && $r =~ $'\e\\[([0-9]+);([0-9]+)R$' ]]; then row=$match[1] col=$match[2] r=${r%"$MATCH"}; fi
    [[ -n $row && ( -z $1 || -n $ch ) ]] && break
  done <$TTY
  # A pipe widget only gets its queued keys back after the next real key.
  if [[ -n $1 && -n $r && $r != *[^[:print:]]* ]]; then LBUFFER+=$r; zle -R
  elif [[ -n $r ]]; then zle -U "$r"; fi
  (( row && col && (! $# || (ch && width)) ))
}
_wrap=~/.local/share/leet-blocks/wrap.py
if [[ -o interactive && -r $_wrap ]]; then
  # Cmd A selects only the text being typed there. NO_WRAP=1 claude starts one without this.
  for _c in claude kiro-cli gemini codex aider opencode goose copilot cursor-agent qwen; do
    (( $+aliases[$_c] )) || functions[$_c]="if [[ -t 0 && -t 1 ]] && (( \$+commands[$_c] )); then /usr/bin/python3 $_wrap $_c \"\$@\"; else command $_c \"\$@\"; fi"
    for _u in ${(C)_c} ${(U)_c}; do functions[$_u]="$_c \"\$@\""; done      # Claude and CLAUDE are the same to a Mac
  done; unset _c _u
  # ssh COMPUTER: files dropped there are copied over first
  ssh() { if [[ -t 0 && -t 1 && $# == 1 && $1 != -* ]]; then /usr/bin/python3 ~/.local/share/leet-blocks/wrap.py --ssh $1 ssh $1; else command ssh "$@"; fi }
  # attach: choose something, and its path is put at the prompt
  attach() {
    local f=$(mktemp); LEET_OUT=$f /usr/bin/python3 ~/.local/share/leet-blocks/blocks.py attach
    [[ -s $f ]] && print -rz -- "$(<$f)"; command rm -f $f
  }
  # Cmd A at the prompt: select what is typed. Typing replaces it, Backspace removes it, other keys let go.
  _select_typed() {
    [[ -n $BUFFER ]] || return 0
    local old=$CURSOR REPLY
    MARK=0 CURSOR=$#BUFFER REGION_ACTIVE=1
    print -rn -- "$BUFFER" | pbcopy
    zle -R
    while zle read-command && [[ $REPLY == _select_all_or_above ]]; do :; done
    REGION_ACTIVE=0 CURSOR=$old
    case $REPLY in
      self-insert*|bracketed-paste*|magic-space) zle split-undo; BUFFER="" ;;
      *backward-delete-char|*backward-kill-word|delete-char*|vi-backward-kill-word) zle split-undo; BUFFER=""; return ;;
    esac
    zle -U "$KEYS"
  }
  zle -N _select_typed
  # Clicks: in the command line, or above it? leet-closer says where, through a pipe of this terminal's own.
  _above=0
  _region() { (( _above == $1 )) && return; _above=$1; (( $1 )) && print -n '\e]12;#7c867d\a' >$TTY || print -n $_box_colour >$TTY }
  # The cursor's colour, with the width of the prompt in its last bits: halo.glsl starts the box there.
  _measure() {
    local p=${${(%)PROMPT}##*$'\n'} n; local -a c=(88 193 66)
    [[ -r ~/.config/ghostty/accent ]] && c=($(<~/.config/ghostty/accent))
    p=${(S)p//$'\e['*[a-zA-Z]/}; n=${#p}; (( n > 63 )) && n=0
    printf -v _box_colour '\e]12;#%02x%02x%02x\a' $(( (c[1] & 252) + n / 16 )) $(( (c[2] & 252) + (n / 4) % 4 )) $(( (c[3] & 240) + ${${TTY##*[^0-9]}:-0} % 4 * 4 + n % 4 ))
  }
  _box_colour=$'\e]112\a'
  _typed_rows() {                                # rows from the start of the prompt to the end of the typing
    local p=${(%)PROMPT}; reply=$(( BUFFERLINES + ${#p//[^$'\n']/} ))
  }
  # You marked a part of what you are typing with the mouse: what you type next takes its place.
  _index() {                                     # the letter of the command line at a place on the screen
    local -i r=$1 c=$2 i row=$3 col=$4            # the place, and where the command line begins
    for (( i = 1; i <= $#BUFFER; i++ )); do
      (( row > r || (row == r && col >= c) )) && break
      if [[ $BUFFER[i] == $'\n' ]]; then (( row == r )) && break; (( row++, col = 1 ))
      else (( col += ${(m)#BUFFER[i]} )); (( col > COLUMNS )) && (( row++, col = 1 )); fi
    done
    REPLY=$(( i - 1 ))
  }
  _dragged() {                                   # cursor's row and column, height and width of a letter in pixels; n is the drag
    [[ -n $BUFFER ]] || return 0
    local -i i row=0 col=1 crow=$1 ccol=$2 a b; local REPLY p=${${(%)PROMPT}##*$'\n'}
    p=${(S)p//$'\e['*[a-zA-Z]/}
    # Where does the line begin? Walk to the cursor from there, then step back that many rows.
    col=$(( ${(m)#p} + 1 ))
    for (( i = 1; i <= CURSOR; i++ )); do
      if [[ $BUFFER[i] == $'\n' ]]; then (( row++, col = 1 )); else (( col += ${(m)#BUFFER[i]} )); (( col > COLUMNS )) && (( row++, col = 1 )); fi
    done
    local -F high=$3 pad="(n[4] * n[5] - LINES * $3) / 2.0" cw=$4
    local -F side=$(( (n[3] * n[5] - cw * COLUMNS) / 2.0 ))
    _index $(( int((n[2] * n[5] - pad) / high) + 1 )) $(( int((n[1] * n[5] - side) / cw + 0.5) + 1 )) $(( crow - row )) $(( ${(m)#p} + 1 )); a=$REPLY
    _index $(( int((n[7] * n[5] - pad) / high) + 1 )) $(( int((n[6] * n[5] - side) / cw + 0.5) + 1 )) $(( crow - row )) $(( ${(m)#p} + 1 )); b=$REPLY
    (( a == b )) && return 0
    MARK=a CURSOR=b REGION_ACTIVE=1 _marked=$BUFFER
    zle -R
  }
  _over() {                                      # take the marked part away; true if there was one
    [[ -n $_marked && $_marked == "$BUFFER" && $REGION_ACTIVE == 1 ]] || { _marked=; return 1 }
    local -i a=$(( MARK < CURSOR ? MARK : CURSOR )) b=$(( MARK < CURSOR ? CURSOR : MARK ))
    zle split-undo; BUFFER="$BUFFER[1,a]$BUFFER[b+1,-1]" CURSOR=a REGION_ACTIVE=0 _marked=
  }
  _over_insert() { _over; zle _over_was_insert }
  _over_paste() { _over; zle _over_was_paste }
  _over_delete() { _over || zle _over_was_delete }
  for _p in self-insert:insert bracketed-paste:paste backward-delete-char:delete; do
    (( $+widgets[_over_was_${_p#*:}] )) || zle -A ${_p%:*} _over_was_${_p#*:}; zle -N ${_p%:*} _over_${_p#*:}
  done; unset _p
  # leet reload: these files again, in a shell that waits for you. What you typed, the folder and the history stay.
  _leet_again() {
    source ~/.config/ghostty/leet.zsh
    _above=1; _measure; _region 0
    if (( ${_tools_live:-0} == 2 )) && [[ -z $BUFFER ]]; then
      _tools_over= _tools_base=; _tools_wipe; _tools_draw; _tools_live=1; _tools_mouse_on
    fi
    zle reset-prompt
  }
  _stamp() { local -a s; zstat -A s +mtime ~/.cache/leet-blocks/reload 2>/dev/null; REPLY=$s }
  _clicked() {
    local l reply ch width row col top; IFS= read -r -u $1 l || return
    [[ $l == reload ]] && { _stamp; [[ $REPLY == $_leet_stamp ]] || { _leet_stamp=$REPLY; _leet_again }; return }
    [[ $l == menu ]] && { (( $+functions[_tools_home] )) && _tools_home; return }     # leet back
    [[ $l == list\ <-> ]] && { _list=${l#* }; return }  # the main menu is on the screen: its last line is this many rows up
    local list=$_list; _list=
    local -a n=(${=l}); (( $#n == 5 || $#n == 7 )) || return
    _term_reply '\e[16t' || return
    if (( $#n == 7 )); then _dragged $row $col $ch $width; return; fi
    local up=0
    [[ $LBUFFER == *$'\n'* ]] && up=${#LBUFFER//[^$'\n']/} || up=$(( ($#LBUFFER - col + COLUMNS) / COLUMNS ))
    (( up < 0 )) && up=0
    _typed_rows
    top=$(( row - up - (reply - BUFFERLINES) ))
    local at=$(( int((n[2] * n[5] - (n[4] * n[5] - LINES * ch) / 2.0) / ch) + 1 ))
    if [[ -n $list && ${_tools_live:-0} == 0 && $_tools_cols == $COLUMNS ]] && (( at < top )); then     # a button of the main menu
      local -F cw=$width side=$(( (n[3] * n[5] - width * COLUMNS) / 2.0 ))
      _tools_press $(( at - (top + reply - list) + _tools_rows - 1 )) $(( int((n[1] * n[5] - side) / cw) + 1 )) && return
    fi
    _region $(( at < top || at >= top + reply ))
  }
  _select_all_or_above() {
    if (( _above )); then
      local reply; _typed_rows
      /usr/bin/osascript ~/.local/share/leet-blocks/above.applescript $TTY $reply >/dev/null 2>&1
    else zle _select_typed; fi
  }
  zle -N _select_all_or_above
  if [[ $TERM_PROGRAM == ghostty ]]; then
    zmodload zsh/mathfunc
    _clicks=~/.cache/leet-blocks/clicks/${TTY:t}
    [[ -p $_clicks ]] || { command mkdir -p -m 700 $_clicks:h && command mkfifo -m 600 $_clicks }
    zmodload -F zsh/stat b:zstat; (( $+_leet_stamp )) || { () { local REPLY; _stamp; typeset -g _leet_stamp=$REPLY } }
    [[ -p $_clicks && -z $_click_fd ]] && exec {_click_fd}<>$_clicks && zle -N _clicked && zle -F -w $_click_fd _clicked
    autoload -Uz add-zle-hook-widget
    _typing() { [[ $BUFFER == "$_was" ]] || _region 0; _was=$BUFFER }
    zle -N _typing; add-zle-hook-widget line-pre-redraw _typing
    # leet back looks for this file: a shell that knows the way to the main menu
    command mkdir -p -m 700 ~/.cache/leet-blocks/menu
    [[ $_TOOLS_SHOWN == $TTY ]] && (( $+_tools_cols )) || : >| ~/.cache/leet-blocks/menu/${TTY:t}
    _new_line() {
      local l menu=0; _list=                       # clicks from while a program ran are old; the way to the menu is not
      while read -t 0 -r -u $_click_fd l; do [[ $l == menu ]] && menu=1; done
      (( menu )) && print -u $_click_fd menu
      local REPLY; _stamp; [[ $REPLY == $_leet_stamp ]] || print -u $_click_fd reload     # reloaded while a program ran here
      _was="" _above=1; _measure; _region 0
    }
    _end_line() { print -n '\e]112\a' >$TTY }         # programs get the plain colour
    zle -N _end_line; add-zle-hook-widget line-finish _end_line
    zle -N _new_line; add-zle-hook-widget line-init _new_line
  fi
  _leet_attach() { leet attach <$TTY >/dev/null 2>&1 }
  zle -N _leet_attach
  for _m in emacs viins; do
    bindkey -M $_m '\e[9005~' _select_all_or_above; bindkey -M $_m '\e[97;9u' _select_all_or_above
    bindkey -M $_m '\e[9006~' _leet_attach      # Cmd U
  done; unset _m
fi
# Pictures dragged from a web page or Photos: a helper that only shows itself while one is dragged
[[ -o interactive && $TERM_PROGRAM == ghostty && -x ~/.local/bin/leet-drop ]] && ( ~/.local/bin/leet-drop </dev/null >/dev/null 2>&1 & )
unset _wrap
