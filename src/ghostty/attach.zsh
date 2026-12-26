# Cmd A, attaching files, and programs that can take dropped files. Sourced from wave.zsh, in any terminal app.
_wrap=~/.local/share/wave-blocks/wrap.py
if [[ -o interactive && -r $_wrap ]]; then
  # Cmd A selects only the text being typed there. NO_WRAP=1 claude starts one without this.
  for _c in claude kiro-cli gemini; do
    (( $+aliases[$_c] )) || functions[$_c]="if [[ -t 0 && -t 1 ]] && (( \$+commands[$_c] )); then /usr/bin/python3 $_wrap $_c \"\$@\"; else command $_c \"\$@\"; fi"
    for _u in ${(C)_c} ${(U)_c}; do functions[$_u]="$_c \"\$@\""; done      # Claude and CLAUDE are the same to a Mac
  done; unset _c _u
  # ssh COMPUTER: files dropped there are copied over first
  ssh() { if [[ -t 0 && -t 1 && $# == 1 && $1 != -* ]]; then /usr/bin/python3 ~/.local/share/wave-blocks/wrap.py --ssh $1 ssh $1; else command ssh "$@"; fi }
  # attach: choose something, and its path is put at the prompt
  attach() {
    local f=$(mktemp); WAVE_OUT=$f /usr/bin/python3 ~/.local/share/wave-blocks/blocks.py attach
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
  # Clicks: in the command line, or above it? wave-closer says where, through a pipe of this terminal's own.
  _above=0
  _region() { (( _above == $1 )) && return; _above=$1; (( $1 )) && print -n '\e]12;#7c867d\a' >$TTY || print -n $_box_colour >$TTY }
  # The cursor's colour, with the width of the prompt in its last bits: halo.glsl starts the box there.
  _measure() {
    local p=${${(%)PROMPT}##*$'\n'} n; local -a c=(88 193 66)
    [[ -r ~/.config/ghostty/accent ]] && c=($(<~/.config/ghostty/accent))
    p=${(S)p//$'\e['*[a-zA-Z]/}; n=${#p}; (( n > 63 )) && n=0
    printf -v _box_colour '\e]12;#%02x%02x%02x\a' $(( (c[1] & 252) + n / 16 )) $(( (c[2] & 252) + (n / 4) % 4 )) $(( (c[3] & 252) + n % 4 ))
  }
  _box_colour=$'\e]112\a'
  _typed_rows() {                                # rows from the start of the prompt to the end of the typing
    local p=${(%)PROMPT}; reply=$(( BUFFERLINES + ${#p//[^$'\n']/} ))
  }
  _clicked() {
    local l reply r ch row top; IFS= read -r -u $1 l || return
    local -a n=(${=l}); (( $#n == 5 )) || return
    print -n '\e[16t\e[6n' >$TTY
    IFS= read -rs -t 1 -d R r <$TTY || return
    [[ $r =~ $'\e\\[6;([0-9]+);[0-9]+t.*\e\\[([0-9]+);([0-9]+)$' ]] || return
    ch=$match[1] row=$match[2]
    local before=${LBUFFER%$'\n'*} up=0
    [[ $LBUFFER == *$'\n'* ]] && up=${#LBUFFER//[^$'\n']/} || up=$(( ($#LBUFFER - match[3] + COLUMNS) / COLUMNS ))
    (( up < 0 )) && up=0
    _typed_rows
    top=$(( row - up - (reply - BUFFERLINES) ))
    local at=$(( int((n[2] * n[5] - (n[4] * n[5] - LINES * ch) / 2.0) / ch) + 1 ))
    _region $(( at < top || at >= top + reply ))
  }
  _select_all_or_above() {
    if (( _above )); then
      local reply; _typed_rows
      /usr/bin/osascript ~/.local/share/wave-blocks/above.applescript $TTY $reply >/dev/null 2>&1
    else zle _select_typed; fi
  }
  zle -N _select_all_or_above
  if [[ $TERM_PROGRAM == ghostty ]]; then
    zmodload zsh/mathfunc
    _clicks=~/.cache/wave-blocks/clicks/${TTY:t}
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
  _wave_attach() { wave attach <$TTY >/dev/null 2>&1 }
  zle -N _wave_attach
  for _m in emacs viins; do
    bindkey -M $_m '\e[9005~' _select_all_or_above; bindkey -M $_m '\e[97;9u' _select_all_or_above
    bindkey -M $_m '\e[9006~' _wave_attach      # Cmd U
  done; unset _m
fi
# Pictures dragged from a web page or Photos: a helper that only shows itself while one is dragged
[[ -o interactive && $TERM_PROGRAM == ghostty && -x ~/.local/bin/wave-drop ]] && ( ~/.local/bin/wave-drop </dev/null >/dev/null 2>&1 & )
unset _wrap
