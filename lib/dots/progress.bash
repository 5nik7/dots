# Lazy, optional progress. Operations stay in the calling shell; only rendering
# runs in a child. No terminal input reads, cursor hiding, or parent traps.
# shellcheck disable=SC2034
dots::progress_enabled() {
  [[ ${DOTS_PROGRESS_HUMAN:-0} == 1 && -t 1 && -t 2 && ${TERM:-dumb} != dumb ]] || return 1
  DOTS_PROGRESS_MODE=${DOTS_PROGRESS-auto}
  case $DOTS_PROGRESS_MODE in auto|spinner|bar|both) ;; *) return 1 ;; esac
  if declare -F dots::settings >/dev/null; then dots::settings || return 1; fi
  [[ $DOTS_PROGRESS_MODE != auto ]] || DOTS_PROGRESS_MODE=${_DOTS_CLI_PROGRESS:-both}
  case $DOTS_PROGRESS_MODE in spinner|bar|both) return 0 ;; *) return 1 ;; esac
}

dots::progress_clean() {
  local text=$1 char code i
  DOTS_PROGRESS_TEXT=''
  for ((i=0; i<${#text}; i++)); do
    char=${text:i:1}
    printf -v code '%d' "'$char"
    # ASCII display labels make terminal width predictable, even for wide names.
    if ((code < 32 || code > 126)); then printf -v char '\\u%04x' "$code"; fi
    DOTS_PROGRESS_TEXT+=$char
  done
}

# The worker consumes immutable frame snapshots. Sequence arithmetic stays in
# the operation shell, so presentation cannot reorder or complete work.
dots::progress_worker() {
  local parent=$1 line='' ticks=0 frame=0 status geometry_dirty=1
  local label='' completed=0 total=0 overall=0 unit=step group=1 groups=1 step=0 steps=0
  local glyphs="|/-\\" color=0 icons=0 REPLY
  local _dpr_tmux_helper=${BASH_SOURCE[0]%/*}/tmux_progress.py _dpr_fresh=${_dots_progress_fresh_line:-0} stopping=0
  local _dpr_width=79 _dpr_height=24 _dpr_drawn=0 _dpr_live=1
  local _dpr_color _dpr_unicode _dpr_top _dpr_bottom _dpr_top_plain _dpr_bottom_plain
  local -A _dpr_symbols _dpr_colors
  local -a _dpr_piece_keys=() _dpr_piece_wires=()
  exec 8>&- 9>&-
  if [[ ${DOTS_COLOR:-auto} == always || ( ${DOTS_COLOR:-auto} == auto && -z ${NO_COLOR:-} ) ]]; then color=1; fi
  if [[ ${DOTS_ICONS:-auto} == auto || ${DOTS_ICONS:-auto} == always ]]; then icons=1; fi
  _dots_progress_init "$color" "$icons" "${BASH_SOURCE[0]%/*}"
  if [[ $icons == 1 && $_dpr_unicode == 1 && $DOTS_PROGRESS_MODE != bar ]]; then
    _dots_progress_spinner "${BASH_SOURCE[0]%/*}" "${_DOTS_CLI_SPINNER:-braille}" || :
    glyphs=$REPLY
  fi
  trap '_dots_progress_clear_footer' EXIT
  trap 'stopping=1' TERM HUP
  trap 'geometry_dirty=1' WINCH
  _dots_progress_display dots::_progress_frames
  _dots_progress_clear_footer
  trap - EXIT
}

dots::_progress_frames() {
  while (( ! stopping )) && kill -0 "$parent" 2>/dev/null; do
    status=0
    IFS= read -r -t 0.1 line || status=$?
    if ((status == 0)); then
      [[ $line != stop ]] || break
      IFS=$'\t' read -r overall unit group groups step steps completed total label <<< "$line"
    elif ((status <= 128)); then break
    fi
    [[ $_dpr_layout != quiet ]] || continue
    [[ $overall =~ ^[0-9]{1,7}$ && $group =~ ^[0-9]{1,9}$ && $groups =~ ^[0-9]{1,9}$ && $step =~ ^[0-9]{1,9}$ && $steps =~ ^[0-9]{1,9}$ ]] || continue
    [[ $completed =~ ^[0-9]{1,9}$ && $total =~ ^[0-9]{1,9}$ ]] || { completed=0; total=0; }
    completed=$((10#$completed)); total=$((10#$total)); ((completed<=total)) || completed=$total
    ((status <= 128)) || ((ticks+=1))
    if [[ -n ${DOTS_PROGRESS_STARTED:-} && -n ${EPOCHREALTIME:-} ]]; then
      local now=${EPOCHREALTIME/./} start=${DOTS_PROGRESS_STARTED/./}
      ((now-start >= 500000)) || continue
    else ((ticks>=5)) || continue; fi
    # Background process groups may miss WINCH. Refresh periodically while
    # visible and immediately on a delivered resize, never on shell startup.
    if ((geometry_dirty || frame%5==0)); then _dots_progress_geometry; geometry_dirty=0; fi
    _dots_progress_rows "$_dpr_width" "$DOTS_PROGRESS_MODE" "$frame" "$glyphs" "$overall" "$completed" "$total" "$step" "$steps" "$label"
    _dots_progress_footer
    ((frame+=1))
  done
}

dots::progress_start() {
  local parent=$BASHPID _dpr_layout _dpr_child_output=${_dots_progress_child_output:-0}
  DOTS_PROGRESS_LABEL=$1 DOTS_PROGRESS_COMPLETED=${2:-0} DOTS_PROGRESS_TOTAL=${3:-0}
  dots::progress_enabled || return 0
  # A nested shell owns its worker, not an inherited descriptor into its parent.
  if [[ ${DOTS_PROGRESS_RENDER_OWNER:-$parent} != "$parent" && -n ${DOTS_PROGRESS_FD:-} ]]; then
    exec {DOTS_PROGRESS_FD}>&-
    DOTS_PROGRESS_FD='' DOTS_PROGRESS_PID=''
  fi
  if [[ -z ${DOTS_PROGRESS_FD:-} ]]; then
    if ! declare -F _dots_progress_layout >/dev/null; then
      # shellcheck source=lib/dots/progress_render.bash
      source "${BASH_SOURCE[0]%/*}/progress_render.bash" || return 0
    fi
    _dots_progress_layout
    [[ $_dpr_layout != quiet ]] || return 0
    if ((${DOTS_PROGRESS_DEPTH:-0}==0)); then
      DOTS_PROGRESS_OVERALL=0 DOTS_PROGRESS_GROUP=1 DOTS_PROGRESS_GROUPS=1 DOTS_PROGRESS_UNIT=step
      DOTS_PROGRESS_STEP=0 DOTS_PROGRESS_STEPS=0
    fi
    DOTS_PROGRESS_STARTED=${DOTS_PROGRESS_STARTED:-${EPOCHREALTIME:-}}
    DOTS_PROGRESS_RENDER_OWNER=$parent
    DOTS_PROGRESS_RENDER_LAYOUT=$_dpr_layout
    if exec {DOTS_PROGRESS_FD}> >(dots::progress_worker "$parent"); then DOTS_PROGRESS_PID=$!
    else DOTS_PROGRESS_FD=''; fi
  fi
  dots::progress_update "$@"
  return 0
}

dots::progress_update() {
  DOTS_PROGRESS_LABEL=$1 DOTS_PROGRESS_COMPLETED=${2:-0} DOTS_PROGRESS_TOTAL=${3:-0}
  [[ -n ${DOTS_PROGRESS_FD:-} ]] || return 0
  dots::progress_clean "$1"
  # A failed renderer cannot SIGPIPE the operation's shell.
  (printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "${DOTS_PROGRESS_OVERALL:-0}" "${DOTS_PROGRESS_UNIT:-step}" \
    "${DOTS_PROGRESS_GROUP:-1}" "${DOTS_PROGRESS_GROUPS:-1}" \
    "${DOTS_PROGRESS_STEP:-0}" "${DOTS_PROGRESS_STEPS:-0}" \
    "${2:-0}" "${3:-0}" "$DOTS_PROGRESS_TEXT" >&"$DOTS_PROGRESS_FD") 2>/dev/null || dots::progress_stop
  return 0
}

# Integer millionths give bounded, monotonic arithmetic without subprocesses.
# A sequence freezes its denominator before any child progress is credited.
dots::progress_sequence_start() {
  local label=$1 total=$2 unit=${3:-step} depth=${DOTS_PROGRESS_DEPTH:-0}
  [[ $total =~ ^[0-9]{1,9}$ ]] || total=0
  total=$((10#$total))
  [[ $unit =~ ^[a-zA-Z][a-zA-Z_-]*$ ]] || unit=step
  if ((depth==0)); then
    DOTS_PROGRESS_OVERALL=0 DOTS_PROGRESS_GROUP=1 DOTS_PROGRESS_GROUPS=$total DOTS_PROGRESS_UNIT=$unit
    DOTS_PROGRESS_BASE=0 DOTS_PROGRESS_SPAN=1000000 DOTS_PROGRESS_CANCELLED=0
  fi
  _DOTS_PROGRESS_BASES[depth]=${DOTS_PROGRESS_BASE:-0}
  _DOTS_PROGRESS_SPANS[depth]=${DOTS_PROGRESS_SPAN:-1000000}
  _DOTS_PROGRESS_TOTALS[depth]=$total _DOTS_PROGRESS_INDEXES[depth]=0
  _DOTS_PROGRESS_PREV_STEP[depth]=${DOTS_PROGRESS_STEP:-1}
  _DOTS_PROGRESS_PREV_STEPS[depth]=${DOTS_PROGRESS_STEPS:-1}
  DOTS_PROGRESS_DEPTH=$((depth+1))
  DOTS_PROGRESS_STEP=1 DOTS_PROGRESS_STEPS=$total
  dots::progress_start "$label"
}

dots::progress_step_start() {
  local label=$1 depth=$((${DOTS_PROGRESS_DEPTH:-0}-1)) index=${2:-}
  ((depth>=0)) || { dots::progress_start "$label"; return 0; }
  local total=${_DOTS_PROGRESS_TOTALS[depth]} base=${_DOTS_PROGRESS_BASES[depth]} span=${_DOTS_PROGRESS_SPANS[depth]}
  [[ $index =~ ^[0-9]{1,9}$ ]] || index=$((_DOTS_PROGRESS_INDEXES[depth]+1))
  index=$((10#$index)); ((index>=1)) || index=1
  ((total>0 && index<=total)) || { dots::progress_update "$label"; return 0; }
  _DOTS_PROGRESS_INDEXES[depth]=$index
  DOTS_PROGRESS_BASE=$((base+span*(index-1)/total))
  DOTS_PROGRESS_SPAN=$((base+span*index/total-DOTS_PROGRESS_BASE))
  ((${DOTS_PROGRESS_FROZEN:-0} || ${DOTS_PROGRESS_CANCELLED:-0} || DOTS_PROGRESS_OVERALL>=DOTS_PROGRESS_BASE)) || DOTS_PROGRESS_OVERALL=$DOTS_PROGRESS_BASE
  ((depth!=0)) || DOTS_PROGRESS_GROUP=$index
  DOTS_PROGRESS_STEP=$index DOTS_PROGRESS_STEPS=$total
  dots::progress_start "$label"
}

dots::progress_measure() {
  local completed=${2:-0} total=${3:-0} value
  if [[ $completed =~ ^[0-9]{1,9}$ && $total =~ ^[0-9]{1,9}$ ]] && ((10#$total>0)); then
    completed=$((10#$completed)); total=$((10#$total)); ((completed<=total)) || completed=$total
    value=$((${DOTS_PROGRESS_BASE:-0}+${DOTS_PROGRESS_SPAN:-1000000}*completed/total))
    ((${DOTS_PROGRESS_FROZEN:-0} || ${DOTS_PROGRESS_CANCELLED:-0} || ${DOTS_PROGRESS_OVERALL:-0}>=value)) || DOTS_PROGRESS_OVERALL=$value
  fi
  dots::progress_update "$1" "${2:-0}" "${3:-0}"
}

dots::progress_step_end() {
  local depth=$((${DOTS_PROGRESS_DEPTH:-0}-1)) value
  ((depth>=0)) || return 0
  if ((${1:-0}==0 && ! ${DOTS_PROGRESS_CANCELLED:-0} && ! ${DOTS_PROGRESS_FROZEN:-0})); then
    value=$((${DOTS_PROGRESS_BASE:-0}+${DOTS_PROGRESS_SPAN:-1000000}))
    ((DOTS_PROGRESS_OVERALL>=value)) || DOTS_PROGRESS_OVERALL=$value
  fi
  DOTS_PROGRESS_BASE=${_DOTS_PROGRESS_BASES[depth]} DOTS_PROGRESS_SPAN=${_DOTS_PROGRESS_SPANS[depth]}
  dots::progress_start "${DOTS_PROGRESS_LABEL:-Working}"
}

dots::progress_sequence_end() {
  local depth=$((${DOTS_PROGRESS_DEPTH:-0}-1)) value
  ((depth>=0)) || return 0
  if ((${1:-0}==0 && ! ${DOTS_PROGRESS_CANCELLED:-0} && ! ${DOTS_PROGRESS_FROZEN:-0})); then
    value=$((_DOTS_PROGRESS_BASES[depth]+_DOTS_PROGRESS_SPANS[depth]))
    ((DOTS_PROGRESS_OVERALL>=value)) || DOTS_PROGRESS_OVERALL=$value
  fi
  DOTS_PROGRESS_BASE=${_DOTS_PROGRESS_BASES[depth]} DOTS_PROGRESS_SPAN=${_DOTS_PROGRESS_SPANS[depth]}
  DOTS_PROGRESS_STEP=${_DOTS_PROGRESS_PREV_STEP[depth]} DOTS_PROGRESS_STEPS=${_DOTS_PROGRESS_PREV_STEPS[depth]}
  unset '_DOTS_PROGRESS_BASES[depth]' '_DOTS_PROGRESS_SPANS[depth]' '_DOTS_PROGRESS_TOTALS[depth]' '_DOTS_PROGRESS_INDEXES[depth]' '_DOTS_PROGRESS_PREV_STEP[depth]' '_DOTS_PROGRESS_PREV_STEPS[depth]'
  DOTS_PROGRESS_DEPTH=$depth
  dots::progress_update "${DOTS_PROGRESS_LABEL:-Working}"
  ((depth!=0)) || dots::progress_stop
  return 0
}

dots::progress_cancel() {
  DOTS_PROGRESS_CANCELLED=1
  dots::progress_stop
}

# Wrap early-returning workflows without installing traps in their caller.
dots::progress_sequence_run() {
  local label=$1 total=$2 unit=$3 depth=${DOTS_PROGRESS_DEPTH:-0} rc=0
  shift 3
  dots::progress_sequence_start "$label" "$total" "$unit"
  "$@" || rc=$?
  while ((${DOTS_PROGRESS_DEPTH:-0}>depth)); do dots::progress_sequence_end "$rc"; done
  return "$rc"
}

dots::progress_recovery_run() {
  local DOTS_PROGRESS_FROZEN=0
  ((${DOTS_PROGRESS_DEPTH:-0}==0)) || DOTS_PROGRESS_FROZEN=1
  dots::progress_sequence_run "$@"
}

dots::progress_stop() {
  [[ -n ${DOTS_PROGRESS_FD:-} ]] || return 0
  (printf 'stop\n' >&"$DOTS_PROGRESS_FD") 2>/dev/null || :
  exec {DOTS_PROGRESS_FD}>&-
  wait "${DOTS_PROGRESS_PID:-}" 2>/dev/null || :
  DOTS_PROGRESS_FD='' DOTS_PROGRESS_PID=''
  return 0
}

# Call after a complete stdout row when the meter shares that terminal.
dots::_progress_stdout_line() {
  if [[ /dev/fd/1 -ef /dev/fd/2 ]]; then _dots_progress_fresh_line=1; fi
}

# Permanent rows share the terminal with the worker, never race its output.
dots::progress_print() {
  local active=${DOTS_PROGRESS_FD:-} label=${DOTS_PROGRESS_LABEL:-} completed=${DOTS_PROGRESS_COMPLETED:-0} total=${DOTS_PROGRESS_TOTAL:-0}
  local status=0
  dots::progress_stop
  _dots_progress_fresh_line=0
  "$@" >&2 || status=$?
  if (( status == 0 )) && [[ ${_dots_progress_prints_line:-0} == 1 ]]; then _dots_progress_fresh_line=1; fi
  [[ ! $active ]] || dots::progress_start "$label" "$completed" "$total"
  return "$status"
}

dots::progress_run() {
  local label=$1 rc=0 owned=0 _dots_progress_child_output=1
  shift
  if [[ -z ${DOTS_PROGRESS_FD:-} ]]; then owned=1
  elif [[ ${DOTS_PROGRESS_RENDER_LAYOUT:-bottom} != bottom && ${DOTS_PROGRESS_RENDER_OWNER:-$BASHPID} == "$BASHPID" ]]; then
    # The callback inherits the terminal and may print between frames.
    # Release the active Termux meter before it can write, even when nested.
    dots::progress_stop
  fi
  dots::progress_start "$label"
  _dots_progress_fresh_line=0
  "$@" || rc=$?
  (( ! owned )) || dots::progress_stop
  return "$rc"
}

# Prompt-capable children retain foreground access; a static phase line cannot
# race a credential/signing prompt. Called before the child's own redirections.
dots::progress_external() {
  dots::progress_stop
  # Git hooks and credential or signing helpers may reopen the controlling tty.
  _dots_progress_fresh_line=0
  if dots::progress_enabled; then
    dots::progress_clean "$1"
    dots::style 2
    printf '%s%s%s\n' "$DOTS_UI_BLUE" "$DOTS_PROGRESS_TEXT" "$DOTS_UI_RESET" >&2
  fi
}
