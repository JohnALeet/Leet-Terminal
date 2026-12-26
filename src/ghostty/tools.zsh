# The clickable list of tools at the top of each new terminal, in any terminal app.
# Type "tools" to see it again. Sourced from wave.zsh.
# To change it, edit this list: name | what it does | command.
# A line starting with # is a heading.
_tools_list=(
  "# AI"
  "claude|Claude Code|claude"
  "codex|OpenAI's Codex|codex"
  "gemini|Google's Gemini|gemini"
  "kiro-cli|Kiro in the terminal|kiro-cli"
  "usage|Claude limits and tokens|wave usage"
  "# Apps"
  "wave app|Open Wave Terminal|open -a Wave"
  "# Ghostty blocks"
  "wave|Widget bar (Cmd B)|wave bar"
  "files|Browse files|wave files"
  "web|Web page in a block|wave web"
  "browser|Choose Wave's browser|wave browser"
  "sysinfo|Processor, memory, network|wave sysinfo"
  "processes|What is running|wave processes"
  "notes|Your notes, all computers|wave notes"
  "attach|Files, pictures (Cmd U)|wave attach"
  "resume|Go on with a Claude chat|wave resume"
  "computers|Open, send files (Cmd G)|wave computers"
  "git|Changes, commit, push|wave git"
  "agents|AI agents at work|wave agents"
  "settings|Browser, wallpaper, start|wave settings"
  "layout|Shape: places, sizes, locks|wave layout"
  "theme|pixel, clean or leet|wave theme"
  "recent|Last chats: on, off, 5-10|wave recent"
  "picture|Next background|wave background next"
  "tools|Show this list again|tools"
)
for _t in claude codex gemini kiro-cli; do                 # only the AI programs you have
  (( $+commands[$_t] )) || _tools_list=("${(@)_tools_list:#$_t|*}")
done; unset _t
for _t in $_tools_list; do                              # only the apps this Mac has
  [[ $_t == *'|open -a '* && ! -d /Applications/${(Q)_t##*open -a }.app ]] && _tools_list=("${(@)_tools_list:#$_t}")
done; unset _t

if [[ $TERM_PROGRAM != ghostty ]]; then                 # the blocks exist only in Ghostty
  _tools_list=(${_tools_list[1,${_tools_list[(i)# Ghostty blocks]}-1]}
    "notes|Your notes, all computers|notes" "resume|Go on with a Claude chat|resume"
    "attach|Choose a file for this line|attach" "computers|Open one, or send files|computers" "changes|Git: commit and push|changes" "tools|Show this list again|tools")
  _tools_list=(${_tools_list/%\|wave usage/|ai-usage})
  [[ $TERM_PROGRAM == waveterm ]] && _tools_list=(${_tools_list:#wave app\|*})
fi

# Draw the list and remember where each name is: "row from the top, first and last column".
_tools_draw() {
  local item full=1 w cols col row g=$'\e[1;38;2;110;214;88m' h=$'\e[1;38;2;240;245;238m' s=$'\e[38;2;176;188;176m' o=$'\e[0m'
  local -a f above
  [[ -r ~/.config/ghostty/colours.zsh ]] && { source ~/.config/ghostty/colours.zsh; g=$_c_green h=$_c_head s=$_c_soft }
  # Your last chats, with any AI, come first. Turn off: wave recent off. How many: wave recent 5 (to 10)
  local chats="" over=0 map=$(mktemp -t recent) line
  if [[ -r ~/.local/share/wave-blocks/recent.py ]]; then
    chats=$(/usr/bin/python3 ~/.local/share/wave-blocks/recent.py ${_tools_wide:-$COLUMNS} $(( ${_tools_high:-$LINES} - 10 )) $map 2>/dev/null; print -n .)
    chats=${chats%.}
    { read -r over; while read -r line; do above+=("$line"); done } <$map
    typeset -gA _tools_group=() _tools_hot=() _tools_cold=()
    local kind id rest                                    # how each part looks under the mouse, and without it
    [[ -r $map.hot ]] && while IFS=' ' read -r kind id rest; do
      case $kind in
        G) line="$id ${rest% *}"; _tools_group[$line]=${rest##* } ;;
        H) _tools_hot[$id]+=$rest$'\n' ;;
        C) _tools_cold[$id]+=$rest$'\n' ;;
      esac
    done <$map.hot
  fi
  command rm -f $map $map.hot; over=${over:-0}
  while true; do
    (( w = full ? 38 : 11, cols = ${_tools_wide:-$COLUMNS} / w, cols = cols < 1 ? 1 : cols > (full ? 3 : 7) ? (full ? 3 : 7) : cols ))
    row=$over col=0 _tools_at=($above)
    local out=""
    for item in $_tools_list; do
      if [[ $item == \#* ]]; then
        (( full )) || continue
        (( col )) && { out+=$'\n'; (( row++ )); col=0 }
        out+="$h${item#\# }$o"$'\n'; (( row++ )); continue
      fi
      f=("${(@s:|:)item}")
      (( col == cols )) && { out+=$'\n'; (( row++ )); col=0 }
      _tools_at+=("$row $(( col * w + 1 )) $(( col * w + w - 1 )) $f[3]")
      line="$row $(( col * w + 1 )) $(( col * w + w - 1 ))"; _tools_group[$line]=t$row.$col; line=t$row.$col
      _tools_hot[$line]="$row $(( col * w + 1 )) $o"$'\e[1;38;2;17;17;17;48;2;112;221;90m'" ${(r:10:)f[1]}$o"$'\n'
      _tools_cold[$line]="$row $(( col * w + 1 )) $o $g${(r:10:)f[1]}$o"$'\n'
      if (( full )); then out+=" $g${(r:10:)f[1]}$o$s${(r:27:)f[2]}$o"; else out+=" $g${(r:10:)f[1]}$o"; fi
      (( col++ ))
    done
    out+=$'\n'; (( row++ ))
    out+="${s}Click a name, or type as usual.$o"$'\n'; (( row++ ))
    (( full && row + 2 > ${_tools_high:-$LINES} )) || break
    full=0                                            # a small block: names only
  done
  print -rn -- "$chats$out"
  _tools_rows=$row _tools_live=1
  unset _tools_wide _tools_high
}
tools() { _tools_draw }

# The names can be clicked until the prompt under the list is used.
_tools_mouse_on() {
  if (( ${_tools_live:-0} == 1 )); then _tools_live=2; _tools_over= _tools_base=; print -n '\e[?1003h\e[?1006h' >$TTY
  elif (( ${_tools_live:-0} )); then _tools_mouse_off; fi  # a second prompt, after Ctrl C
  return 0
}
_tools_mouse_off() { (( ${_tools_live:-0} )) && { _tools_light ''; _tools_live=0; print -n '\e[?1003l\e[?1006l\e]22;text\a' >$TTY }; return 0 }

# Light up one part of the list, and put the last one back as it was. The pointer turns into a hand.
_tools_light() {
  [[ $1 == "$_tools_over" ]] && return
  local l out=$'\e7'; local -a a
  for l in "${(@f)_tools_cold[${_tools_over:--}]}" "${(@f)_tools_hot[${1:--}]}"; do
    [[ -n $l && -n $_tools_base ]] || continue
    (( _tools_base + ${l%% *} > 0 )) || continue
    a=(${l%% *} ${${l#* }%% *}); out+=$'\e['$(( _tools_base + a[1] ))";$a[2]H${${l#* }#* }"
  done
  _tools_over=$1
  print -rn -- "$out"$'\e8\e]22;'${${1:+pointer}:-text}$'\a' >$TTY
}
_tools_where() {                                          # the screen row of the list's first line
  local k pos=""
  print -n '\e[6n' >$TTY
  while read -t 1 -k 1 k; do [[ $k == R ]] && break; pos+=$k; done
  p=("${(@s:;:)${pos##*\[}}"); _tools_base=$(( p[1] - _tools_rows ))
}

# A click arrives as ESC [ < button ; column ; row, then M (down) or m (up).
_tools_click() {
  local k ev="" pos="" at; local -a e p a
  while read -t 1 -k 1 k; do [[ $k == [Mm] ]] && break; ev+=$k; done
  e=("${(@s:;:)ev}")
  if (( e[1] == 35 )); then                           # the mouse moved
    [[ -z $BUFFER ]] || return
    [[ -n $_tools_base ]] || _tools_where
    local r=$(( e[3] - _tools_base )) x=$e[2] now="" kind
    for at in $_tools_at; do
      a=("${(@s: :)at}")
      (( r == a[1] && x >= a[2] && x <= a[3] )) && { kind="$a[1] $a[2] $a[3]"; now=$_tools_group[$kind]; break }
    done
    _tools_light "$now"; return
  fi
  (( e[1] >= 64 )) && { _tools_mouse_off; return }    # scrolling: hand the mouse back to Ghostty
  [[ $k == m && $e[1] == 0 ]] || return
  _tools_where                                        # where is the prompt now?
  for at in $_tools_at; do
    a=("${(@s: :)at}")
    (( e[3] == p[1] - _tools_rows + a[1] && e[2] >= a[2] && e[2] <= a[3] )) || continue
    at="${at#* * * }"
    if [[ $at == "wave recent "(hide|pin)" "* ]]; then     # the × or ☆ on a chat: do it, and draw the list again
      ${=at} >/dev/null; _tools_over= _tools_base=; print -n '\e[H\e[2J\e[3J' >$TTY; _tools_draw; _tools_live=2; zle reset-prompt
      return
    fi
    if [[ $at == wave\ * && $at != "wave browser" && $at != "wave recent" && $at != "wave theme" ]]; then                      # opens beside this block; the list stays
      ${=at} <$TTY >/dev/null 2>&1
    else
      BUFFER=$at; zle accept-line
    fi
    return
  done
}

if [[ -o interactive && -t 1 && $TERM != dumb && -z $ZSH_EXECUTION_STRING ]]; then
  zle -N _tools_click
  for _m in emacs viins; do bindkey -M $_m '\e[<' _tools_click; done; unset _m
  autoload -Uz add-zsh-hook add-zle-hook-widget
  add-zle-hook-widget line-init _tools_mouse_on
  add-zle-hook-widget line-finish _tools_mouse_off
  if [[ $_TOOLS_SHOWN != $TTY ]]; then                # once in each terminal
    export _TOOLS_SHOWN=$TTY
    # Where the widget bar opens beside this block, wait until it has: then the list fits from the start.
    _tools_first() {
      add-zsh-hook -d precmd _tools_first
      if (( ${_tools_wide:-0} )); then
        local was=$COLUMNS i; local -a now
        for i in {1..50}; do
          now=($(stty size <$TTY 2>/dev/null)); (( ${now[2]:-$was} != was )) && break; sleep 0.05
        done
        (( ${now[2]:-$was} != was )) && { sleep 0.15; now=($(stty size <$TTY)) }
        LINES=$now[1] COLUMNS=$now[2]
        (( COLUMNS < _tools_wide )) && _tools_wide=$COLUMNS; (( LINES < _tools_high )) && _tools_high=$LINES
        [[ $_tools_keep_locks == 1 ]] || _tools_wide=$COLUMNS _tools_high=$LINES
      fi
      _tools_draw
    }
    # The block changed size while only the list is on it: draw the list again to fit.
    _tools_refit() {
      (( ${_tools_live:-0} == 2 )) && [[ -z $BUFFER ]] || return 0
      _tools_over= _tools_base=; print -n '\e[H\e[2J\e[3J' >$TTY; _tools_draw; _tools_live=2; zle reset-prompt
    }
    zle -N _tools_refit
    TRAPWINCH() { zle && zle _tools_refit; return 0 }
    add-zsh-hook precmd _tools_first
  fi
fi
