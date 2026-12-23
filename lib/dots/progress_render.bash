# Progress rows shared by Bash operations and Bash/Zsh compatibility helpers.
# Callers resolve preferences once. This file is lazy-loaded; row rendering
# uses shell builtins only and never queries configuration.
# Caller-local associative arrays carry the resolved spans.
# shellcheck disable=SC2034,SC2004
_dots_progress_preset() {
  # Resolve a name or a legacy number once, outside the redraw loop.
  local table=$1 preset=$2 number name cells
  [[ -r $table ]] || return 1
  while IFS=$'\t' read -r number name cells; do
    if [[ $name == "$preset" || $number == "$preset" ]]; then
      [[ -n $cells && $cells != *[[:cntrl:]]* ]] || return 1
      if [[ $cells == - ]]; then REPLY=$name; else REPLY=$cells; fi
      return 0
    fi
  done < "$table"
  return 1
}

_dots_progress_spinner() {
  REPLY="|/-\\"
  _dots_progress_preset "$1/spinners.tsv" "$2"
}

_dots_progress_bar_preset() {
  REPLY=default
  _dots_progress_preset "$1/progress_bars.tsv" "$2"
}

_dots_progress_clean() {
  local text=$1 char code i
  REPLY=''
  for ((i=0; i<${#text}; i++)); do
    char=${text:$i:1}
    printf -v code '%d' "'$char"
    if ((code<32 || code>126)); then printf -v char '\\u%04x' "$code"; fi
    REPLY+=$char
  done
}

_dots_progress_layout() {
  local prefix=${TERMUX__PREFIX:-${PREFIX:-}}
  # Match platform_info.detect. tmux reflows its own pane and scrollback.
  # Only an operation that coordinates all output can own an inline row.
  _dpr_layout=bottom
  [[ -z ${TMUX:-}${TMUX_PANE:-} ]] || _dpr_layout=tmux
  if [[ $prefix == */com.termux/files/usr || ( -n ${TERMUX_VERSION:-} && $prefix == */usr ) ]]; then
    # A terminal resize can invalidate even a cursor saved within a single
    # write. Do not reposition a child that independently owns the same TTY.
    if [[ ${_dpr_child_output:-0} == 1 ]]; then _dpr_layout=quiet
    elif [[ $_dpr_layout != tmux ]]; then _dpr_layout=inline; fi
  fi
}

# tmux owns its own visible pane. The first write wakes the reader so a fast
# operation never starts Python. The writer stays in the calling shell to
# observe its signal traps. Zsh waits for the process substitution on a brace
# group; Bash exposes the same child through $! for an explicit wait.
_dots_progress_display() {
  if [[ $_dpr_layout != tmux ]]; then "$@"; return; fi
  if [[ ! -r ${_dpr_tmux_helper:-} ]] || ! command -v python3 >/dev/null 2>&1; then
    _dpr_layout=quiet
    "$@"
    return
  fi
  local helper_pid='' previous_pipe='' _dpr_stream_started=0 rc=0
  if [[ -n ${ZSH_VERSION:-} ]]; then setopt localtraps
  else previous_pipe=$(trap -p PIPE); fi
  trap '' PIPE
  {
    helper_pid=$!
    "$@" || rc=$?
  } > >(IFS= read -r _ && exec python3 -B "$_dpr_tmux_helper" stream --rows 2)
  if [[ -z ${ZSH_VERSION:-} ]]; then
    # A resize trap can interrupt wait before the reader has closed its pane.
    while ! wait "$helper_pid" 2>/dev/null; do
      kill -0 "$helper_pid" 2>/dev/null || break
    done
    trap - PIPE
    eval "$previous_pipe"
  fi
  return "$rc"
}

_dots_progress_init() {
  local name key value fallback code icons=$2 marker='━'
  local preset=${_dpr_bar_preset:-} REPLY
  [[ -n ${_dpr_layout:-} ]] || _dots_progress_layout
  _dpr_color=$1
  # C locales and Zsh's MULTIBYTE option differ across hosts. Test the
  # indexing used by the frame writer, without changing the caller's locale.
  _dpr_unicode=1
  if (( ${#marker} != 1 )); then _dpr_unicode=0; icons=0; fi
  if [[ -z $preset && ${_DOTS_CLI_PROGRESS_BAR:-default} != default && -n ${3:-} ]]; then
    _dots_progress_bar_preset "$3" "$_DOTS_CLI_PROGRESS_BAR" || :
    preset=$REPLY
  fi
  typeset -gA _DOTS_STYLE_ICONS _DOTS_STYLE_COLORS
  for name in filled empty left right; do
    case $name in filled) fallback='━' ;; empty) fallback='-' ;; left) fallback='[' ;; right) fallback=']' ;; esac
    key=progress.bar.$name
    value=${_DOTS_STYLE_ICONS[$key]-$fallback}
    if [[ -z $value && ( $name == left || $name == right ) ]]; then :
    elif [[ ${#value} != 1 || $value == *[[:cntrl:]]* ]]; then value=$fallback
    else
      # Config validates display cells. Bound direct array overrides as well;
      # reject the usual combining/full-width ranges without external helpers.
      printf -v code '%d' "'$value"
      if (( (code>=768 && code<=879) || (code>=4352 && code<=4607) ||
            (code>=13312 && code<=19903) || (code>=19968 && code<=40959) ||
            (code>=44032 && code<=55203) || (code>=55216 && code<=55295) ||
            (code>=65024 && code<=65039) ||
            (code>=65281 && code<=65376) || (code>=128512 && code<=128591) )); then value=$fallback; fi
    fi
    if [[ $icons != 1 && -n $value ]]; then
      printf -v code '%d' "'$value"
      if ((code>126)); then
        case $name in filled) value='#' ;; empty) value='-' ;; left) value='[' ;; right) value=']' ;; esac
      fi
    fi
    _dpr_symbols[$name]=$value
  done
  # Each preset supplies empty left/middle/right, then full left/middle/right.
  # The caller declares _dpr_symbols as an associative array in both shells.
  # shellcheck disable=SC2154
  {
    _dpr_symbols[full_left]='' _dpr_symbols[full_right]=''
    if [[ $preset == ascii || ( -n $preset && $preset != default && $icons != 1 ) ]]; then
      _dpr_symbols[left]='[' _dpr_symbols[empty]='-' _dpr_symbols[right]=']' _dpr_symbols[filled]='#'
    elif [[ ${#preset} == 6 ]]; then
      _dpr_symbols[left]=${preset:0:1} _dpr_symbols[empty]=${preset:1:1} _dpr_symbols[right]=${preset:2:1}
      _dpr_symbols[full_left]=${preset:3:1} _dpr_symbols[filled]=${preset:4:1} _dpr_symbols[full_right]=${preset:5:1}
    fi
  }
  for name in filled empty surround percentage marker label; do
    case $name in
      filled|percentage|marker) fallback=${_DOTS_STYLE_COLORS[96]:-96} ;;
      label) fallback=${_DOTS_STYLE_COLORS[94]:-94} ;;
      *) fallback=${_DOTS_STYLE_COLORS[90]:-90} ;;
    esac
    key=progress.$name
    value=${_DOTS_STYLE_COLORS[$key]-$fallback}
    # Empty means an explicitly unstyled span. SGR fields are inert numeric data.
    [[ -z $value || ( ${#value} -le 80 && $value != *[!0-9\;]* ) ]] || value=$fallback
    _dpr_colors[$name]=$value
  done
}

_dots_progress_piece() {
  [[ -n $1 ]] || return 0
  _dpr_plain+=$1
  local piece=$1
  if [[ ${_dpr_live:-0} == 1 ]]; then
    # CHA clips to the real right margin if the screen shrinks after sampling.
    # Paint towards the left so the surviving prefix keeps its own glyphs
    # and colors. Inserting cells would shift styles incorrectly on Termux.
    local text=$1 col=$((${#_dpr_plain} + _dpr_wide)) i
    # Most ticks change only the spinner. Keep one address string per span
    # from the last frame, including its column in the key for resize.
    if (( _dpr_wide && col == 2 )); then
      # The leading rod spans columns 1 and 2, even if the terminal shrinks.
      piece=$'\e[2G\e[D'"$text"
    elif (( ${#text} == 1 )); then
      piece=$'\e['"${col}G$text"
    else
      local key="$col/$text"
      _dpr_piece_index=$((_dpr_piece_index+1))
      if [[ ${_dpr_piece_keys[$_dpr_piece_index]-} == "$key" ]]; then
        piece=${_dpr_piece_wires[$_dpr_piece_index]}
      else
        piece=''
        for ((i=${#text}-1;i>=0;i--,col--)); do
          piece+=$'\e['"${col}G${text:$i:1}"
        done
        _dpr_piece_keys[$_dpr_piece_index]=$key
        _dpr_piece_wires[$_dpr_piece_index]=$piece
      fi
    fi
  fi
  if [[ $_dpr_color == 1 && -n $2 ]]; then piece=$'\e['"$2"m"$piece"$'\e[0m'; fi
  if [[ ${_dpr_live:-0} == 1 ]]; then _dpr_painted=$piece$_dpr_painted
  else _dpr_painted+=$piece; fi
}

_dots_progress_bar() {
  local value=$1 size=$2 frame=$3 denominator=${4:-1000000} filled=0 point=0 before='' middle='' after=''
  ((size>0)) || return 0
  if ((value<0)); then
    filled=1
    if [[ ${_dpr_indeterminate:-0} == 1 ]]; then
      # An uncounted shell bar sweeps a band across the track. The general
      # operation renderer keeps its compact moving marker.
      filled=$(((size+3)/4))
      point=$((frame%(size-filled+1)))
    elif ((size>1)); then
      point=$((frame%(2*(size-1)))); ((point<size)) || point=$((2*(size-1)-point))
    fi
  else
    filled=$((size*value/denominator))
  fi
  printf -v before '%*s' "$point" ''
  printf -v middle '%*s' "$filled" ''
  middle=${middle// /"${_dpr_symbols[filled]}"}
  printf -v after '%*s' "$((size-point-filled))" ''
  local left=${_dpr_symbols[left]} right=${_dpr_symbols[right]} left_role=surround right_role=surround
  if [[ -n ${_dpr_symbols[full_left]} ]]; then
    left_role=empty right_role=empty
    if ((value>0)); then left=${_dpr_symbols[full_left]}; left_role=filled; fi
    if ((value==denominator)); then right=${_dpr_symbols[full_right]}; right_role=filled; fi
  fi
  _dots_progress_piece "$left" "${_dpr_colors[$left_role]}"
  _dots_progress_piece "${before// /"${_dpr_symbols[empty]}"}" "${_dpr_colors[empty]}"
  _dots_progress_piece "$middle" "${_dpr_colors[filled]}"
  _dots_progress_piece "${after// /"${_dpr_symbols[empty]}"}" "${_dpr_colors[empty]}"
  _dots_progress_piece "$right" "${_dpr_colors[$right_role]}"
}

# Compact presets use one glyph per frame. Pad longer ASCII frames once
# per meter so the count, activity and bar keep the same starting columns.
_dots_progress_pack_frames() {
  local rest="$1 " part longest=1 packed
  local -a parts=()
  while [[ -n $rest ]]; do
    part=${rest%% *}
    rest=${rest#* }
    parts+=("$part")
    (( ${#part} <= longest )) || longest=${#part}
  done
  printf -v packed "%-${longest}s" "${parts[@]}"
  # The caller declares _dpr_symbols as an associative array in both shells.
  # shellcheck disable=SC2154
  {
    _dpr_symbols[sequence]=$1
    _dpr_symbols[packed]=$packed
    _dpr_symbols[frame_width]=$longest
  }
}

# Arguments: available cells, mode, frame, spinner sequence, overall millionths,
# current completed/total, current step/steps, sanitized activity.
_dots_progress_rows() {
  local width=$1 mode=$2 frame=$3 spinner=$4 overall=$5 completed=$6 total=$7 step=$8 steps=$9
  shift 9
  local label=$1 percent="$((overall/10000))%" size surrounds prefix='' suffix='' current=-1 budget reserve=0 separator='' gap=0 wants_bar=0
  local _dpr_plain='' _dpr_painted='' _dpr_piece_index=0 _dpr_wide=0 initial_style=''
  local step_separator=' · '
  if (( !_dpr_unicode )); then
    spinner="|/-\\"
    step_separator=' - '
  fi
  ((width>0)) || width=1
  # The live painter resets before addressing the first cell.
  if [[ $_dpr_color == 1 && ${_dpr_live:-0} != 1 ]]; then initial_style=$'\e[0m'; fi
  surrounds=$((${#_dpr_symbols[left]}+${#_dpr_symbols[right]}))
  size=$((width-surrounds-1-${#percent}))
  if [[ $mode != spinner ]] && ((size>0)); then
    _dots_progress_bar "$overall" "$size" "$frame"
    _dots_progress_piece ' ' ''
  fi
  _dots_progress_piece "${percent:0:$width}" "${_dpr_colors[percentage]}"
  _dpr_top=$initial_style$_dpr_painted _dpr_top_plain=$_dpr_plain
  _dpr_plain='' _dpr_painted=''
  if [[ $mode == spinner || $mode == both ]]; then
    local stride=1
    if [[ $spinner == *' '* ]]; then
      [[ ${_dpr_symbols[sequence]:-} == "$spinner" ]] || _dots_progress_pack_frames "$spinner"
      spinner=${_dpr_symbols[packed]}
      stride=${_dpr_symbols[frame_width]}
    fi
    prefix=${spinner:$((frame*stride%${#spinner})):$stride}
    # All other shipped frames, bar cells and sanitized labels are narrow.
    case $prefix in [𝍠𝍡𝍢𝍣𝍤]) _dpr_wide=1 ;; esac
  fi
  if ((steps>0)); then
    [[ -z $prefix ]] || prefix+=' '
    prefix+="$step/$steps"; separator=$step_separator
  elif [[ -n $prefix ]]; then separator=' '; fi
  ((total<=0)) || { current=$completed; suffix=" $((100*completed/total))%"; }
  prefix=${prefix:0:$((width-_dpr_wide))}
  if [[ -z $prefix ]]; then
    _dpr_wide=0
    ((steps>0)) || separator=''
  fi
  if [[ $mode == bar || ( $mode == both && ( $total -gt 0 || ${_dpr_indeterminate:-0} == 1 ) ) ]]; then
    wants_bar=1; reserve=$((8+surrounds+1))
  fi
  budget=$((width-${#prefix}-_dpr_wide-${#separator}-${#suffix}-reserve)); ((budget>=0)) || budget=0
  label=${label:0:$budget}
  if (( _dpr_wide )); then
    _dots_progress_piece "${prefix:0:1}" "${_dpr_colors[marker]}"
    prefix=${prefix:1}
  fi
  _dots_progress_piece "$prefix" "${_dpr_colors[marker]}"
  if [[ -n $label ]]; then
    _dots_progress_piece "$separator" "${_dpr_colors[marker]}"
    _dots_progress_piece "$label" "${_dpr_colors[label]}"
  fi
  if ((wants_bar)); then
    [[ -z $_dpr_plain ]] || gap=1
    size=$((width-${#_dpr_plain}-_dpr_wide-gap-${#suffix}-surrounds))
    if ((size>0)); then
      ((gap==0)) || _dots_progress_piece ' ' ''
      _dots_progress_bar "$current" "$size" "$frame" "${total:-1}"
    fi
  fi
  budget=$((width-${#_dpr_plain}-_dpr_wide)); ((budget>=0)) || budget=0
  _dots_progress_piece "${suffix:0:$budget}" "${_dpr_colors[percentage]}"
  _dpr_bottom=$initial_style$_dpr_painted _dpr_bottom_plain=$_dpr_plain
}

_dots_progress_geometry() {
  local rows='' cols=''
  if command -v stty >/dev/null 2>&1; then
    read -r rows cols < <(stty size <&2 2>/dev/null) || :
  fi
  [[ $cols =~ ^[1-9][0-9]{0,3}$ ]] || cols=${COLUMNS:-80}
  [[ $rows =~ ^[1-9][0-9]{0,3}$ ]] || rows=${LINES:-24}
  [[ $cols =~ ^[1-9][0-9]{0,3}$ ]] || cols=80
  [[ $rows =~ ^[1-9][0-9]{0,3}$ ]] || rows=24
  _dpr_width=$((10#$cols-1))
  _dpr_height=$((10#$rows))
}

_dots_progress_clear_footer() {
  (( _dpr_drawn )) || return 0
  _dots_progress_geometry
  if [[ ${_dpr_layout:-bottom} == inline ]]; then
    if (( _dpr_height >= 2 )); then
      printf '\r\033[A\033[9999M' >&2
    else
      # Reflow may move the guard into scrollback. Start a fresh line below
      # the remaining cells without erasing a row that could hold a result.
      printf '\r\n' >&2
    fi
  elif (( _dpr_height > 1 )); then
    # Keep the append column, including an unterminated label. IND makes
    # room for cleanup even if output has reached the bottom of the screen.
    printf '\033D\033[1A\0337\033[1B\033[9999M\0338' >&2
  fi
  _dpr_drawn=0
}

_dots_progress_footer() {
  if [[ ${_dpr_layout:-bottom} == tmux ]]; then
    if (( !_dpr_stream_started )); then
      _dpr_stream_started=1
      printf '\n' 2>/dev/null || return 0
    fi
    printf '%s\n%s\n' "$_dpr_top" "$_dpr_bottom" 2>/dev/null || :
    return
  fi
  local minimum_rows=3
  [[ ${_dpr_layout:-bottom} != inline ]] || minimum_rows=4
  if (( _dpr_height < minimum_rows || _dpr_width < 1 )); then
    _dots_progress_clear_footer
    return 0
  fi
  local reset=''
  [[ $_dpr_color != 1 ]] || reset=$'\033[0m'
  if [[ ${_dpr_layout:-bottom} == inline ]]; then
    # Leave one owned blank row above the bar so rotation while drawing the
    # lower row can always be repaired from the start of the next frame.
    local guard=''
    if (( !_dpr_drawn )); then
      guard=$'\033D'
      # A known fresh append line can serve as the guard. Otherwise put it
      # below the current line so a caller's partial text survives teardown.
      [[ ${_dpr_fresh:-0} == 1 ]] || guard+=$'\033D'
    fi
    _dpr_drawn=1
    printf '%s\r\033[A\033[9999M\033D\033D\r%s%s\r\033[A%s\r' \
      "$guard" "$reset" "$_dpr_bottom" "$_dpr_top" >&2
    return
  fi
  # Reserve room below the live append point. Save/restore only within
  # this write and descend relative to the actual screen bottom. An absolute
  # row sampled before rotation could point into a completed result.
  local reserve=2 down=$'\033D\033D'
  if [[ ${_dpr_child_output:-0} == 1 ]] && (( _dpr_height >= 6 )); then
    # The compatibility spinner can run alongside a child which owns its
    # stdout. Keep a few empty lines for its output between animation ticks.
    reserve=$((_dpr_height/2))
    (( reserve <= 8 )) || reserve=8
    printf -v down '%*s' "$reserve" ''
    down=${down// /$'\033D'}
  fi
  _dpr_drawn=1
  printf '%s\033[%dA\0337%s\033[1B\033[9999M\033[9999B\033[1A\r\033[2K%s\033[1B\r\033[2K%s\0338' \
    "$down" "$reserve" "$reset" "$_dpr_top" "$_dpr_bottom" >&2
}
