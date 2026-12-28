# The clickable list of tools at the top of each new terminal, in any terminal app.
# Type "tools" to see it again. Sourced from leet.zsh.
# To change it, edit this list: name | what it does | command.
# A line starting with # is a heading.
_tools_list=(
  "# AI"
  "claude|Claude Code|claude"
  "codex|OpenAI's Codex|codex"
  "gemini|Google's Gemini|gemini"
  "kiro-cli|Kiro in the terminal|kiro-cli"
  "usage|Claude limits and tokens|leet usage"
  "# AI at work"
  "find|Find anything (Cmd P)|leet find"
  "today|Your day, and what is next -- Everything you and the AIs did today, where the project stands, and what to do next|leet today"
  "recover|Back into a cut off chat -- Goes back into a chat that was interrupted, with the words you had not sent|leet recover"
  "last|Your last chat again -- Goes back into the chat you left last (Cmd Option J)|leet last"
  "requests|Ideas to do later -- Your list of requests: write an idea down while an AI works, and tick it off later|leet requests"
  "queue|Jobs for later -- Claude does these by itself, one at a time, when your limit has room again|leet queue"
  "projects|Open with its layout|leet projects"
  "summary|What was just done|leet summary"
  "review|What an AI changed|leet review"
  "undo|Put an AI's changes back|leet undo"
  "prompts|Your saved prompts|leet prompts"
  "handover|Chat to another AI|leet handover"
  "agents|AI agents at work|leet agents"
  "resume|Go on with a Claude chat|leet resume"
  "# Open"
  "files|Browse files|leet files"
  "web|Web page in a block|leet web"
  "notes|Your notes, all computers|leet notes"
  "attach|Files, pictures (Cmd U)|leet attach"
  "git|Changes, commit, push|leet git"
  "computers|Open, send files (Cmd G)|leet computers"
  "sysinfo|Processor, memory, network|leet sysinfo"
  "processes|What is running|leet processes"
  "# Look and settings"
  "settings|Browser, wallpaper, start|leet settings"
  "theme|pixel, clean, leet, steel|leet theme"
  "picture|Next background|leet background next"
  "fast|Quicker, saves power -- Fast mode, and what it turns off|leet fast"
  "reading|Reading mode on, off|leet reading"
  "layout|Shape: places, sizes, locks|leet layout"
  "reload|Load it all afresh (Cmd R) -- Theme, text box, buttons, bar and menus start afresh. Your chats and programs go on|leet reload"
  "check|Is everything working? -- Tests every button, key and computer, and says what to do about what is broken|leet check"
  "update|Update your computers -- Puts this version on your other computers. There is a way back|leet update"
  "keys|All shortcut keys (Cmd /)|leet keys"
  "recent|Last chats: on, off, 5-10|leet recent"
  "browser|Choose Leet Terminal's browser|leet browser"
  "leet|Widget bar (Cmd B)|leet bar"
  "fewer|Only the main tools -- Shows the short list again|tools fewer"
)
# The short list. Everything else is behind "all tools". The full list from the start: leet menu full
_tools_main=(claude kiro-cli gemini codex find today recover requests queue projects files notes attach git computers settings)
for _t in claude codex gemini kiro-cli; do                 # only the AI programs you have
  (( $+commands[$_t] )) || _tools_list=("${(@)_tools_list:#$_t|*}")
done; unset _t
for _t in $_tools_list; do                              # only the apps this Mac has
  [[ $_t == *'|open -a '* && ! -d /Applications/${(Q)_t##*open -a }.app ]] && _tools_list=("${(@)_tools_list:#$_t}")
done; unset _t

if [[ $TERM_PROGRAM != ghostty ]]; then                 # the blocks exist only in Ghostty
  _tools_list=(${_tools_list[1,${_tools_list[(i)# AI at work]}-1]}
    "notes|Your notes, all computers|notes" "resume|Go on with a Claude chat|resume"
    "attach|Choose a file for this line|attach" "computers|Open one, or send files|computers" "changes|Git: commit and push|changes" "fewer|Only the main tools|tools fewer")
  _tools_list=(${_tools_list/%\|leet usage/|ai-usage})
  [[ $TERM_PROGRAM == waveterm ]] && _tools_list=(${_tools_list:#wave app\|*})
fi

# Draw the list and remember where each name is: "row from the top, first and last column".
_tools_draw() {
  # Which tools: the main ones, or all of them, by group.
  local t mode=simple; [[ "$(<~/.config/ghostty/leet-settings)" == *$'\n'"menu full"* ]] 2>/dev/null && mode=full
  local -a _show; _show=($_tools_list)
  if [[ ${_tools_all:-$mode} == simple ]]; then
    _show=("# Tools")
    for t in $_tools_main; do _show+=(${(M)_tools_list:#$t\|*}); done
    _show+=("all tools|Everything else, by group|tools all")
  fi
  local item g=$'\e[1;38;2;110;214;88m' h=$'\e[1;38;2;240;245;238m' s=$'\e[38;2;176;188;176m' o=$'\e[0m'
  local -a above
  [[ -r ~/.config/ghostty/colours.zsh ]] && { source ~/.config/ghostty/colours.zsh; g=$_c_green h=$_c_head s=$_c_soft }
  # Your last chats, with any AI, come first. Turn off: leet recent off. How many: leet recent 5 (to 10)
  local chats="" over=0 map=$(mktemp -t recent) line
  if [[ -r ~/.local/share/leet-blocks/recent.py ]]; then
    chats=$(/usr/bin/python3 ~/.local/share/leet-blocks/recent.py ${_tools_wide:-$COLUMNS} $(( ${_tools_high:-$LINES} - 3 )) $map tools 2>/dev/null <<<"${(F)_show}"; print -n .)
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
  local out="" row=$over; _tools_at=($above)
  if (( ! over )); then                               # no Python here, or a very narrow block: the names only
    for item in $_show; do [[ $item == \#* ]] || out+="$g/${item%%|*}$o  "; done; out+=$'\n'; (( row += $#out / COLUMNS + 1 ))
  fi
  local foot="Point at a button to see what it does, click it, or type as usual."
  (( $#foot >= COLUMNS )) && foot="Click a button, or type as usual."
  foot=${foot[1,COLUMNS-1]}; out+="$s$foot$o"$'\n'; (( row++ )); _tools_foot "$foot"
  print -rn -- "$chats$out"
  _tools_rows=$row _tools_live=1 _tools_cols=$COLUMNS
  unset _tools_wide _tools_high
}
tools() {                                                 # tools: the list again. tools all, tools fewer
  [[ $1 == all ]] && _tools_all=full; [[ $1 == fewer ]] && _tools_all=simple
  _tools_draw
}

# leet-closer finds the list on the screen by its last line, which must fit on one row. This tells it that line.
_tools_foot() { [[ -d ~/.cache/leet-blocks/menu && -n $TTY ]] && print -r -- "$1" >| ~/.cache/leet-blocks/menu/${TTY:t}; return 0 }

# Empty the screen. What you did before stays above it, once there is something: scroll up.
_tools_wipe() {
  if (( ${_tools_used:-0} )); then print -n "\e[${LINES};1H${(pl:LINES::\n:)}\e[H\e[2J" >$TTY
  else print -n '\e[H\e[2J\e[3J' >$TTY; fi
}
# Back to the main menu: leet back, and the Menu buttons. What you were typing stays.
_tools_home() {
  _tools_used=1 _tools_over= _tools_base=
  [[ $PWD == $HOME ]] || builtin cd -- $HOME             # there it shows every project; "cd -" goes back
  (( $+functions[_x_project] )) && { local REPLY; _x_project; _x_title "$REPLY" }
  _tools_wipe; _tools_draw; _tools_live=1; _tools_mouse_on
  zle reset-prompt
}
# Do what the button at this row of the list and this column says.
_tools_press() {
  local at; local -a a
  for at in $_tools_at; do
    a=("${(@s: :)at}")
    (( $1 == a[1] && $2 >= a[2] && $2 <= a[3] )) || continue
    at="${at#* * * }"
    if [[ $at == "tools "* ]]; then                      # more or fewer tools, in the same place
      [[ $at == *all ]] && _tools_all=full || _tools_all=simple
      _tools_over= _tools_base=; _tools_wipe; _tools_draw; _tools_live=1; _tools_mouse_on; zle reset-prompt
      return 0
    fi
    if [[ $at == ("leet recent "(hide|pin)|"leet recover off")" "* ]]; then     # the × or ☆ on a chat: do it, and draw the list again
      ${=at} >/dev/null; _tools_over= _tools_base=; _tools_wipe; _tools_draw; _tools_live=1; _tools_mouse_on; zle reset-prompt
      return 0
    fi
    if [[ $at == leet\ * && $at != "leet recover"* && $at != "leet browser" && $at != "leet recent" && $at != "leet theme" && $at != "leet fast" && $at != "leet check" && $at != "leet update" ]]; then                      # opens beside this block; the list stays
      ${=at} <$TTY >/dev/null 2>&1
    else
      [[ -n $BUFFER ]] && zle push-input                # what you were typing comes back at the next prompt
      BUFFER=$at; zle accept-line
    fi
    return 0
  done
  return 1
}

# While the list is fresh, this terminal follows the mouse itself, so buttons light up. After the first command
# the mouse is Ghostty's again, to mark words and scroll; leet-closer then says where you clicked (attach.zsh).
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
  p=("${(@s:;:)${pos##*\[}}")
  local before=${LBUFFER%$'\n'*} up=0                     # rows of typing above the cursor
  [[ $LBUFFER == *$'\n'* ]] && up=${#LBUFFER//[^$'\n']/} || up=$(( ($#LBUFFER - p[2] + COLUMNS) / COLUMNS ))
  (( up < 0 )) && up=0
  _tools_base=$(( p[1] - up - _tools_rows ))
}

# A click arrives as ESC [ < button ; column ; row, then M (down) or m (up).
_tools_click() {
  local k ev="" pos="" at; local -a e p a
  while read -t 1 -k 1 k; do [[ $k == [Mm] ]] && break; ev+=$k; done
  e=("${(@s:;:)ev}")
  if (( e[1] == 35 )); then                           # the mouse moved
    [[ $BUFFER == "$_tools_typed" ]] || { _tools_typed=$BUFFER _tools_base= }     # a longer line may have moved the list
    [[ -n $_tools_base ]] || _tools_where
    local r=$(( e[3] - _tools_base )) x=$e[2] now="" kind
    for at in $_tools_at; do
      a=("${(@s: :)at}")
      (( r == a[1] && x >= a[2] && x <= a[3] )) && { kind="$a[1] $a[2] $a[3]"; now=$_tools_group[$kind]; break }
    done
    _tools_light "$now"; return
  fi
  (( e[1] >= 64 )) && { _tools_mouse_off; return }    # scrolling: hand the mouse back to Ghostty
  [[ $k == m && $e[1] == 0 ]] && (( ${_tools_live:-0} == 2 )) || return
  _tools_where                                        # where is the prompt now?
  _tools_press $(( e[3] - _tools_base )) $e[2]
}

if [[ -o interactive && -t 1 && $TERM != dumb && -z $ZSH_EXECUTION_STRING ]]; then
  zle -N _tools_click
  for _m in emacs viins; do bindkey -M $_m '\e[<' _tools_click; done; unset _m
  autoload -Uz add-zsh-hook add-zle-hook-widget
  add-zle-hook-widget line-init _tools_mouse_on
  add-zle-hook-widget line-finish _tools_mouse_off
  _tools_was_used() { [[ -n $BUFFER ]] && _tools_used=1; return 0 }
  add-zle-hook-widget line-finish _tools_was_used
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
      _tools_over= _tools_base=; _tools_wipe; _tools_draw; _tools_live=1; _tools_mouse_on; zle reset-prompt
    }
    zle -N _tools_refit
    TRAPWINCH() { zle && zle _tools_refit; return 0 }
    add-zsh-hook precmd _tools_first
  fi
fi
