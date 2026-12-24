# Loaded only for weather configuration in an active fzf-tab widget.
# compadd owns the current word. After "icons " Tab, that word is empty,
# so remove the preceding map only after ZLE inserts a real choice.
_dots_wttr_accept_key() {
  emulate -L zsh -o extendedglob
  add-zle-hook-widget -d line-pre-redraw _dots_wttr_accept_key
  local before=$_dots_wttr_pending[1] after=$_dots_wttr_pending[2] map=$_dots_wttr_pending[3]
  local -a choices=("${(@)_dots_wttr_pending[4,-1]}")
  unset _dots_wttr_pending
  [[ $LBUFFER == "$before"?* && $RBUFFER == "$after" ]] || return 0
  local inserted=${LBUFFER#"$before"}
  local key=${(Q)${inserted% }}
  (( ${choices[(Ie)$key]} )) || return 0
  LBUFFER=${before%"${map}"[[:blank:]]##}$inserted
}

_dots_wttr_key_context() {
  emulate -L zsh -o extendedglob
  local -a args=("${(@)input_words[1,CURRENT-1]}")
  local mode=${DOTS_ICONS:-${dots_options[DOTS_ICONS]:-auto}} token action='' map=''
  local DOTS_COLOR=${DOTS_COLOR:-${dots_options[DOTS_COLOR]:-auto}}
  if [[ ${args[1]:t} == dots ]]; then
    shift args
    while [[ ${args[1]:-} == (--color=*|--icons=*|--raw|-r) ]]; do
      [[ $args[1] != --icons=* ]] || mode=${args[1]#*=}
      [[ $args[1] != --color=* ]] || DOTS_COLOR=${args[1]#*=}
      shift args
    done
  fi
  [[ ${args[1]:t} == wttr ]] || return 0
  shift args
  local option='' config=0
  for token in "${args[@]}"; do
    if [[ -n $option ]]; then
      [[ $option != --icons ]] || mode=$token
      [[ $option != --color ]] || DOTS_COLOR=$token
      option=''
    else
      case $token in
        --color|--icons) option=$token ;;
        --icons=*) mode=${token#*=} ;;
        --color=*) DOTS_COLOR=${token#*=} ;;
        --json|-j|--dry-run|--json-value) ;;
        config|--config) (( ! config )) || return 0; config=1 ;;
        get) (( config )) || return 0; action=get ;;
        set) action=set ;;
        icons|night_icons|icon_colors|night_icon_colors)
          [[ -n $action && -z $map ]] || return 0
          map=$token ;;
        *) return 0 ;;
      esac
    fi
  done
  [[ -n $action && -z $option ]] || return 0
  if [[ -n $map ]]; then
    [[ -z ${PREFIX:-}${SUFFIX:-}${IPREFIX:-}${ISUFFIX:-}${compstate[quote]:-} &&
       $LBUFFER == *[[:blank:]]"${map}"[[:blank:]]## ]] || return 0
    # Ask for the ordinary map.. branch without modifying the editor buffer.
    (( --cursor ))
    input_words[cursor]=$map..
    wttr_map=$map
    wttr_heading=$map
    [[ $mode == never ]] || wttr_heading="󰅂 $map"
  fi
  (( ! ${+_dots_completion_weather} )) || _dots_completion_weather=${map:-keys}
  # Only the managed fzf-tab display can consume private glyph metadata.
  if (( ${+_dots_completion_weather_icons} )) && [[ ${typed[1]:-} == --display-types &&
        ( $mode == always || $mode == auto && ${TERM:-dumb} != dumb && -o interactive ) ]]; then
    if [[ ${_DOTS_COMPLETION_ENABLED:-1} == 1 ]] && _dots_completion_use_color; then
      typed+=(--weather-icons)
    else
      typed+=(--weather-icons-plain)
    fi
  fi
}

_dots_wttr_map_matches() {
  (( ${#candidates} + ${#prefixes} )) || return 0
  autoload -Uz add-zle-hook-widget
  add-zle-hook-widget line-pre-redraw _dots_wttr_accept_key || return 1
  typeset -ga _dots_wttr_pending=("$LBUFFER" "$RBUFFER" "$wttr_map" "${candidates[@]}" "${prefixes[@]}")
  local _DOTS_COMPLETION_TYPE=value
  (( ! ${#candidates} )) || compadd -U -X "$wttr_heading" -d descriptions -a candidates
  (( ! ${#prefixes} )) || compadd -U -S '' -X "$wttr_heading" -d prefix_descriptions -a prefixes
  compstate[list]=force
}
