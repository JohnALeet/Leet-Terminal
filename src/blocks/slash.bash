# "/" at an empty prompt: every command with what it does; each letter leaves only those that begin so. The bash
# version of slash.zsh. Up, Down: choose. Tab: into the line. Enter: run. Esc: close. Paths such as /usr stay paths.
if [[ $- == *i* && -t 1 && $TERM != dumb && ${BASH_VERSINFO[0]} -ge 5 ]]; then
  _slash_load() {
    local l n d m c phone=; _slash_all=(); [[ $PREFIX == *com.termux* ]] && phone=1
    local own=" files web sysinfo processes settings agents git check recover today requests find projects summary review undo prompts handover notes attach resume computers keys picture usage continue queue terminal ai "
    while IFS= read -r l; do
      [[ $l =~ ^row\ ([^\ ]+)\ +\"(.*)\" ]] || continue
      n=${BASH_REMATCH[1]} d=${BASH_REMATCH[2]} c=$n m=
      [[ $own == *" $n "* ]] && c="leet $n"
      case $n in send) m=f ;; leet) continue ;; tools) ;; next|zoom|close) continue ;; esac      # those three are keys
      [[ $n == @(claude|codex|gemini|kiro-cli) ]] && ! type -P "$n" >/dev/null && continue
      _slash_all+=("$n|$d|$c|$m")
    done < ~/.local/bin/tools
    while IFS='|' read -r m n d; do
      [[ $m == \#* || $m == *m* || $n == tools || $n == why ]] && continue
      [[ -n $phone && $m != *p* ]] && continue
      d=${d//Cmd Option/Ctrl Alt}; d=${d//Cmd/Alt}
      _slash_all+=("$n|$d|$n|${m//[!f]/}")
    done < ~/.local/share/leet-blocks/slash.txt
  }
  _slash_find() {                                  # what begins so, with or without "leet" in front; one line for each command
    local l c seen=$'\n'; _slash_now=()
    for l in "${_slash_all[@]}"; do [[ $l == "$1"* ]] && { c=${l#*|*|}; [[ $seen == *$'\n'"$c"$'\n'* ]] || { seen+=$c$'\n'; _slash_now+=("$l"); }; }; done
    for l in "${_slash_all[@]}"; do [[ $l == "leet $1"* ]] && { c=${l#*|*|}; [[ $seen == *$'\n'"$c"$'\n'* ]] || { seen+=$c$'\n'; _slash_now+=("$l"); }; }; done
  }
  _slash_plain() {                                 # the line without its slash, as the shell needs it; a path stays a path
    local w=$1 l n c d x best= cmd=
    READLINE_LINE=/$w; [[ -z $w || -e /${w%% *} ]] && return
    for l in "${_slash_all[@]}" "leet||leet|"; do
      IFS='|' read -r c d x _ <<<"$l"
      for n in "$c" "${c#leet }"; do [[ $w == "$n" || $w == "$n "* ]] && (( ${#n} > ${#best} )) && best=$n cmd=$x; done
    done
    [[ -n $best ]] || return
    [[ $w != "$best" ]] && type -t -- "$best" >/dev/null && cmd=$best      # with more words: git status is git's own
    READLINE_LINE=$cmd${w:${#best}}
  }
  _slash_draw() {                                  # below the line; the cursor goes back
    local rows cols high from=0 i n=${#_slash_now[@]} wide=0 l c d x out="" mark
    read -r rows cols < <(stty size); high=$(( rows * 2 / 3 )); (( high < 3 )) && high=3; (( n < high )) && high=$n
    (( _slash_at >= high )) && from=$(( _slash_at - high + 1 ))
    for l in "${_slash_now[@]}"; do c=${l%%|*}; (( ${#c} > wide )) && wide=${#c}; done
    for (( i = from; i < from + high; i++ )); do
      IFS='|' read -r c d x x <<<"${_slash_now[i]}"; printf -v l '%-*s' $(( wide + 2 )) "$c"; mark="  "
      d=${d:0:$(( cols - wide - 6 > 0 ? cols - wide - 6 : 0 ))}
      if (( i == _slash_at )); then out+=$'\r\n\e[K\e[1;38;2;240;245;238m▸ /'"${l:0:cols-4}$d"$'\e[0m'
      else out+=$'\r\n\e[K  \e[38;2;110;214;88m/'"${l:0:cols-4}"$'\e[0;38;2;176;188;176m'"$d"$'\e[0m'; fi
    done
    l="  $n commands"; (( n > high )) && l+=", more below"; l+="  Enter runs  Tab fills in  Esc closes"
    out+=$'\r\n\e[K\e[38;2;150;160;150m'"${l:0:cols-1}"$'\e[0m\e[J'
    printf '\e[?25l%s\e[%dA\r\e[K%s/%s\e[?25h' "$out" $(( high + 1 )) "$_slash_ps" "$_slash_w"
  }
  _slash() {
    bind '"\e[9102~": redraw-current-line'
    if [[ -n $READLINE_LINE ]]; then               # a slash in the middle of a line is only a slash
      READLINE_LINE=${READLINE_LINE:0:READLINE_POINT}/${READLINE_LINE:READLINE_POINT}; (( READLINE_POINT++ )); return
    fi
    local _slash_now _slash_all _slash_w="" _slash_at=-1 _slash_ps k r l c d x m run=
    _slash_ps=${PS1@P}; _slash_ps=${_slash_ps##*$'\n'}; _slash_ps=${_slash_ps//[$'\001\002']/}
    _slash_load
    while :; do
      _slash_find "$_slash_w"; [[ $_slash_w == leet && $k == t ]] && _slash_at=-1      # all of them: nothing chosen yet
      if (( ! ${#_slash_now[@]} )); then _slash_plain "$_slash_w"; break; fi       # more words, or a path
      (( _slash_at >= ${#_slash_now[@]} )) && _slash_at=0
      _slash_draw
      IFS= read -rsN1 k || break
      case $k in
        $'\e') r=; while IFS= read -rsN1 -t 0.05 x; do r+=$x; [[ $x == [A-Za-z~] && $r != O ]] && break; done
          case $r in
            '[A'|OA) (( _slash_at = _slash_at > 0 ? _slash_at - 1 : ${#_slash_now[@]} - 1 )) ;;
            '[B'|OB) (( _slash_at = (_slash_at + 1) % ${#_slash_now[@]} )) ;;
            '') _slash_plain "$_slash_w"; break ;;
          esac ;;
        $'\t'|$'\n'|$'\r')
          if (( _slash_at < 0 )); then _slash_at=0; [[ $k == $'\t' ]] || continue; fi
          IFS='|' read -r c d x m <<<"${_slash_now[_slash_at]}"; READLINE_LINE=$x
          if [[ -n $m ]]; then READLINE_LINE+=" "; elif [[ $k != $'\t' ]]; then run=1; fi; break ;;
        $'\177'|$'\b') [[ -z $_slash_w ]] && break; _slash_w=${_slash_w%?}; _slash_at=$(( ${#_slash_w} ? 0 : -1 )) ;;
        $'\025'|$'\003') break ;;
        [[:cntrl:]]) ;;
        *) _slash_w+=$k _slash_at=0 ;;
      esac
    done
    READLINE_POINT=${#READLINE_LINE}; printf '\r\e[J'
    [[ -n $run ]] && bind '"\e[9102~": accept-line'
    return 0
  }
  bind -x '"\e[9101~": _slash'; bind '"\e[9102~": redraw-current-line'
  bind '"/": "\e[9101~\e[9102~"'
fi
