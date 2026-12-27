# Failed and slow commands are marked, tabs carry the project's name, and a project's own look is put on
# when you go into it. Sourced from leet.zsh. Turn off in settings, or: leet toggle errors, leet toggle tab-names
if [[ -o interactive && -t 1 && $TERM != dumb && -z $ZSH_EXECUTION_STRING ]]; then
  zmodload zsh/datetime; zmodload -F zsh/stat b:zstat; autoload -Uz add-zsh-hook
  typeset -gA _x_off; _x_stamp=
  _x_settings() {                                    # which of these are off; read again only when the file changes
    local f=~/.config/ghostty/leet-settings l; local -a s
    zstat -A s +mtime $f 2>/dev/null; [[ $s == $_x_stamp ]] && return; _x_stamp=$s _x_off=()
    for l in ${(f)"$(<$f)"}; do [[ $l == *' off' ]] && _x_off[${l% off}]=1; done
  }
  _x_project() {                                     # the project this folder is in
    local p=$PWD
    while [[ $p != / && $p != $HOME ]]; do [[ -e $p/.git ]] && { REPLY=${p:t}; return }; p=${p:h}; done
    [[ $PWD == $HOME ]] && REPLY=Home || REPLY=${PWD:t}; [[ -n $REPLY ]] || REPLY=/
  }
  _x_title() { [[ -n $_x_off[tab-names] ]] || print -rn -- $'\e]2;'"${1//[[:cntrl:]]/}"$'\a' >$TTY }
  _x_start() {
    _x_cmd=$1 _x_at=$EPOCHREALTIME
    local REPLY w; _x_project; w=(${(z)1}); while [[ $w[1] == (*=*|sudo|command|noglob|time) ]]; do shift w; done
    _x_title "$REPLY · ${${w[1]:t}[1,24]}"
  }
  _x_end() {
    local st=$? took REPLY out=""; local -a w
    _x_settings; _x_project; _x_title "$REPLY"
    if [[ -n $_x_cmd ]]; then
      typeset -g _x_last=$_x_cmd _x_status=$st
      took=$(( EPOCHREALTIME - _x_at )); w=(${(z)_x_cmd}); while [[ $w[1] == (*=*|sudo|command|noglob|time) ]]; do shift w; done
      if [[ -z $_x_off[errors] ]]; then
        case $st:$w[1] in
          0:*|130:*|141:*|143:*|148:*|129:*) ;;         # fine, or you stopped it yourself
          1:(grep|egrep|rg|diff|cmp|test|\[|\[\[|pgrep|fzf|which|command)) ;;      # for these, 1 means "no" and not "broken"
          *) out=$'\e[1;38;2;255;104;92m✗ failed\e[0m\e[38;2;150;160;150m'"  exit code $st"
             (( st == 127 )) && out+=", there is no such command"; (( st == 126 )) && out+=", it may not be run"
             out+=$'   \e[0m\e[38;2;176;188;176m'"why"$'\e[38;2;120;130;120m'" explains it${${(M)TERM_PROGRAM:#ghostty}:+ (Cmd Shift E)}"$'\e[0m' ;;
        esac
        case $w[1] in
          claude|Claude|kiro-cli|gemini|codex|qwen|vi|vim|nvim|nano|less|more|man|top|btop|htop|ssh|linux|notes|resume|computers|changes|attach|leet|yazi|tmux|fg|exec|zsh|bash|why) ;;
          *) if (( took >= 10 )); then
               local s=$(( int(took) )) t
               (( s >= 3600 )) && t="$(( s / 3600 ))h $(( s % 3600 / 60 ))m" || { (( s >= 60 )) && t="$(( s / 60 ))m $(( s % 60 ))s" || t="${s}s" }
               out+="${out:+   }"$'\e[38;2;150;160;150m'"took $t"$'\e[0m'
             fi ;;
        esac
        [[ -n $out ]] && print -r -- "$out"
      fi
      _x_cmd=
    fi
    _x_look
    return $st
  }
  _x_look() {                                        # is this folder in a project with a look of its own?
    local d=~/.cache/leet-blocks f now="" best=""
    [[ -s $d/project-looks || -s $d/project-now ]] || return 0
    for f in ${(f)"$(<$d/project-looks)"}; do [[ $PWD/ == $f/* && $#f -gt $#best ]] && best=$f; done
    [[ -r $d/project-now ]] && now=$(<$d/project-now)
    [[ $best == $now ]] || ( leet _in "$PWD" </dev/null >/dev/null 2>&1 & )
  } 2>/dev/null
  zmodload zsh/mathfunc
  precmd_functions=(_x_end ${precmd_functions:#_x_end})   # first, while the exit code is still known
  add-zsh-hook preexec _x_start
  why() { WHY_COMMAND=${*:-$_x_last} WHY_STATUS=$_x_status /usr/bin/python3 ~/.local/share/leet-blocks/why.py }
  _x_why() { [[ -z $BUFFER ]] && { BUFFER=why; zle accept-line } }
  zle -N _x_why; for _m in emacs viins; do bindkey -M $_m '\e[9007~' _x_why; done; unset _m      # Cmd Shift E
fi
