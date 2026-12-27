# Cmd A, attaching files, and programs that can take dropped files. Sourced from leet.zsh, in any terminal app.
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
    zle -A ${_p%:*} _over_was_${_p#*:}; zle -N ${_p%:*} _over_${_p#*:}
  done; unset _p
  _clicked() {
    local l reply r ch row top; IFS= read -r -u $1 l || return
    local -a n=(${=l}); (( $#n == 5 || $#n == 7 )) || return
    print -n '\e[16t\e[6n' >$TTY
    IFS= read -rs -t 1 -d R r <$TTY || return
    [[ $r =~ $'\e\\[6;([0-9]+);([0-9]+)t.*\e\\[([0-9]+);([0-9]+)$' ]] || return
    ch=$match[1] row=$match[3]
    if (( $#n == 7 )); then _dragged $match[3] $match[4] $ch $match[2]; return; fi
    local before=${LBUFFER%$'\n'*} up=0
    [[ $LBUFFER == *$'\n'* ]] && up=${#LBUFFER//[^$'\n']/} || up=$(( ($#LBUFFER - match[4] + COLUMNS) / COLUMNS ))
    (( up < 0 )) && up=0
    _typed_rows
    top=$(( row - up - (reply - BUFFERLINES) ))
    local at=$(( int((n[2] * n[5] - (n[4] * n[5] - LINES * ch) / 2.0) / ch) + 1 ))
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
    [[ -p $_clicks ]] && exec {_click_fd}<>$_clicks && zle -N _clicked && zle -F -w $_click_fd _clicked
    autoload -Uz add-zle-hook-widget
    _typing() { [[ $BUFFER == "$_was" ]] || _region 0; _was=$BUFFER }
    zle -N _typing; add-zle-hook-widget line-pre-redraw _typing
    _new_line() { _was="" _above=1; _measure; _region 0 }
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
