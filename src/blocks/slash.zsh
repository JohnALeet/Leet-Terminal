# "/" at an empty prompt: every command with what it does. Each letter after it leaves only the commands that begin so.
# Up, Down: choose. Tab: put it in the line. Enter: run it. Esc: away with the list. A path such as /usr is left alone.
if [[ -o interactive && -t 1 && $TERM != dumb ]]; then
  autoload -Uz add-zle-hook-widget
  _slash_load() {                                  # _slash_all: "command to show|what it does|what to run|f if it waits for a word"
    local l; local -a p; typeset -ga _slash_all=()
    for l in $_tools_list; do
      [[ $l == \#* || $l == leet\|* ]] && continue
      p=("${(@s:|:)l}"); _slash_all+=("$p[1]|${p[2]%% -- *}|$p[3]|${${(M)p[1]:#send}:+f}")
    done
    _slash_all+=("all tools|Every tool, by group|tools all|")
    for l in ${(f)"$(<~/.local/share/leet-blocks/slash.txt)"}; do
      [[ $l == \#* ]] && continue
      p=("${(@s:|:)l}"); [[ $p[1] == *m* && $OSTYPE != darwin* ]] && continue
      _slash_all+=("$p[2]|$p[3]|$p[2]|${(M)p[1]:#f}")
    done
    typeset -g _c_green=$'\e[1;38;2;110;214;88m' _c_head=$'\e[1;38;2;240;245;238m' _c_soft=$'\e[38;2;176;188;176m'
    [[ -r ~/.config/ghostty/colours.zsh ]] && source ~/.config/ghostty/colours.zsh
    local c; for l in green head soft; do
      c=${(P)${:-_c_$l}}; c=${${c##*38;2;}%m}; p=("${(@s:;:)c}"); printf -v _slash_$l '#%02x%02x%02x' $p
    done
  }
  _slash_off() {
    (( ${_slash_on:-0} )) || return 0
    _slash_on=0 POSTDISPLAY=; region_highlight=("${(@)region_highlight:#*memo=slash}"); [[ $KEYMAP == slash ]] && zle -K ${_slash_map:-main}
    return 0
  }
  _slash_find() {                                  # what begins so, with or without "leet" in front; one line for each command
    local l; local -a p; local -A seen; typeset -ga _slash_now=()
    for l in ${(M)_slash_all:#${(b)1}*} ${(M)_slash_all:#leet ${(b)1}*}; do
      p=("${(@s:|:)l}"); [[ -n $seen[$p[3]] ]] || { seen[$p[3]]=1; _slash_now+=("$l") }
    done
  }
  _slash_plain() {                                 # REPLY: the line without its slash, as the shell needs it; false if it is a path
    local w=${1#/} n l best= cmd=; local -a p
    [[ $1 == /* && -n $w && ! -e /${w%%[[:space:]]*} ]] || return 1
    (( $#_slash_all )) || _slash_load
    for l in $_slash_all leet\|\|leet\|; do
      p=("${(@s:|:)l}")
      for n in $p[1] ${p[1]#leet }; do [[ $w == $n || $w == ${n}[[:space:]]* ]] && (( $#n > $#best )) && best=$n cmd=$p[3]; done
    done
    [[ -n $best ]] || return 1
    [[ $w != $best ]] && whence -- $best >/dev/null && cmd=$best      # with more words: git status is git's own
    REPLY=$cmd${w[$#best+1,-1]}
  }
  _slash_run() { local REPLY; _slash_plain "$BUFFER" && BUFFER=$REPLY; zle _slash_accept }
  (( $+widgets[_slash_accept] )) || zle -A accept-line _slash_accept
  zle -N accept-line _slash_run
  _slash_look() {                                  # before each drawing of the line
    [[ ( $BUFFER == /* || $BUFFER == leet || $BUFFER == leet\ * ) && $BUFFER != *$'\n'* && $CURSOR == $#BUFFER && $CONTEXT == start ]] || { _slash_no=; _slash_off; return 0 }
    [[ -n $_slash_no && $BUFFER == $_slash_no* ]] && { _slash_off; return 0 }      # Esc: not again for this word
    local w=${BUFFER#/}
    if [[ $BUFFER != "$_slash_was" ]] || (( ! ${_slash_on:-0} )); then
      (( ${_slash_on:-0} )) || _slash_load
      _slash_was=$BUFFER _slash_at=1; [[ -z $w || $w == leet || $BUFFER != /* ]] && _slash_at=0      # nothing chosen yet
      _slash_find "$w"
      (( $#_slash_now )) || { _slash_off; return 0 }
      if (( ! ${_slash_on:-0} )); then
        _slash_on=1 _slash_map=$KEYMAP; _slash_keys; zle -K slash
      fi
    fi
    local -i n=$#_slash_now high=$(( LINES * 2 / 3 )) from=1 i wide=0 pos=$#BUFFER cols=$(( COLUMNS - 1 )); local -a p; local l
    (( high < 4 )) && high=4; (( n > high )) || high=n
    (( _slash_at > high )) && from=$(( _slash_at - high + 1 ))
    for l in $_slash_now; do p=${l%%|*}; (( $#p > wide )) && wide=$#p; done
    local text=""; local -a marks
    for (( i = from; i < from + high; i++ )); do
      p=("${(@s:|:)_slash_now[i]}"); l="  /${(r:wide + 2:)p[1]}$p[2]"; (( i == _slash_at )) && l="▸ ${l[3,-1]}"
      (( ${#l} > cols )) && l="${l[1,cols-1]}…"
      text+=$'\n'$l; (( pos++ ))
      if (( i == _slash_at )); then marks+=("$pos $(( pos + $#l )) fg=$_slash_head,bold memo=slash")
      else marks+=("$pos $(( pos + wide + 4 )) fg=$_slash_green memo=slash" "$(( pos + wide + 4 )) $(( pos + $#l )) fg=$_slash_soft memo=slash"); fi
      (( pos += $#l ))
    done
    l="  $n commands"; (( n == 1 )) && l="  1 command"; (( n > high )) && l+=", ↓ for more"; l+="   Enter runs it   Tab puts it in the line   Esc closes"
    l=${l[1,cols]}; text+=$'\n'$l; (( pos++ )); marks+=("$pos $(( pos + $#l )) fg=$_slash_soft memo=slash")
    POSTDISPLAY=$text; region_highlight=("${(@)region_highlight:#*memo=slash}" $marks)
    return 0
  }
  _slash_step() { (( _slash_at += $1 )); (( _slash_at < 1 )) && _slash_at=$#_slash_now; (( _slash_at > $#_slash_now )) && _slash_at=1; return 0 }
  _slash_down() { _slash_step 1 }
  _slash_up() { _slash_step -1 }
  _slash_take() {                                  # the chosen command into the line; true if it can run as it is
    local -a p=("${(@s:|:)_slash_now[_slash_at]}"); _slash_off; BUFFER=$p[3]; [[ -n $p[4] ]] && BUFFER+=" "; CURSOR=$#BUFFER
    [[ -z $p[4] ]]
  }
  _slash_tab() { (( _slash_at )) || _slash_at=1; _slash_take; return 0 }
  _slash_enter() {
    if (( ! _slash_at )); then                       # "/" or "/leet": the first Enter chooses the first one. Typed without a slash: run it
      [[ $BUFFER == /* ]] && { _slash_step 1; return 0 }
      _slash_off; zle accept-line; return 0
    fi
    _slash_take && zle accept-line; return 0
  }
  _slash_esc() { _slash_no=$BUFFER; _slash_off }
  for _w in look down up tab enter esc; do zle -N _slash_$_w; done; unset _w
  _slash_keys() {                                  # your own keys, with these on top
    bindkey -N slash ${KEYMAP:-main} 2>/dev/null
    local k
    for k in '^[[B' '^[OB' '^N'; do bindkey -M slash $k _slash_down; done
    for k in '^[[A' '^[OA' '^P'; do bindkey -M slash $k _slash_up; done
    bindkey -M slash '^I' _slash_tab; bindkey -M slash '^M' _slash_enter; bindkey -M slash '^J' _slash_enter; bindkey -M slash '^[' _slash_esc
  }
  _slash_done() { _slash_no= _slash_was=; _slash_off }
  zle -N _slash_done
  add-zle-hook-widget line-pre-redraw _slash_look; add-zle-hook-widget line-finish _slash_done
fi
