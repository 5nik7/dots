# shellcheck shell=bash
# Lazy Bash/Zsh adapters for the public helpers in bin/lib/common.sh.
# shellcheck disable=SC2034
_dots_progress_helper() {
  local _common_name=$1 _common_lib=${_DOTS_COMMON_UI%/*} _common_bar=0 _common_run=0
  local _common_action='' _common_style='' _common_message='' _common_pid='' _common_show=''
  local _common_color='' _common_icons='' _common_mode='' _common_exec=0 _common_live=0 _dpr_child_output=1
  local _common_chars='/-\|' _dpr_bar_preset='' _common_value=0 _common_total=0 REPLY
  local -a _common_argv=()
  shift
  [[ $_common_name == *spinner ]] || _common_bar=1
  [[ $_common_name != run_with_* ]] || _common_run=1
  if ! _dots_common_progress_parse "$@"; then
    # Preserve the original silent rejection of invalid spinner positionals.
    if (( _common_bar )) || [[ ${1-} == -* ]]; then
      printf '%s received invalid arguments. Try %s --help.\n' "$_common_name" "$_common_name" >&2
    fi
    return 2
  fi
  if [[ -n $_common_action ]]; then _dots_common_progress_info
  elif (( _common_run )); then _dots_common_run "${_common_argv[@]}"
  elif (( _common_live || _common_total )); then _dots_common_meter; fi
}

_dots_common_progress_parse() {
  if (( _common_bar && !_common_run )) && [[ ${1-} == list ]]; then
    _common_action=list
    shift
  fi
  while (($#)); do
    case $1 in
      --style=*|--preset=*|--message=*|--color=*|--icons=*|--mode=*|--progress=*|--pid=*|--exec=*)
        set -- "${1%%=*}" "${1#*=}" "${@:2}" ;;
    esac
    case $1 in
      --) shift; break ;;
      -h|--help) _common_action=help ;;
      --list) _common_action=list ;;
      --quiet-child) _dpr_child_output=0 ;;
      --show-result|--no-result)
        (( _common_run || _common_bar )) || return 2
        if [[ $1 == --show-result ]]; then _common_show=1; else _common_show=0; fi ;;
      --exec)
        (( _common_run || _common_bar )) || return 2
        _common_exec=1 _common_run=1; shift; break ;;
      -s|--style|--preset|-m|--message|--color|--icons|--mode|--progress|--pid)
        (($# >= 2)) || return 2
        case $1 in
          -s|--style|--preset) [[ -n $2 ]] || return 2; _common_style=$2 ;;
          -m|--message) _common_message=$2 ;;
          --color|--icons)
            case $2 in auto|always|never) ;; *) return 2 ;; esac
            if [[ $1 == --color ]]; then _common_color=$2; else _common_icons=$2; fi ;;
          --mode|--progress)
            case $2 in auto|none|spinner|bar|both) _common_mode=$2 ;; *) return 2 ;; esac ;;
          --pid)
            (( _common_bar && ! _common_run )) && [[ -n $2 ]] || return 2
            _common_pid=$2 ;;
        esac
        shift ;;
      -*) return 2 ;;
      *)
        # Consume only counts immediately before --exec. The next pass
        # handles --exec and leaves all child arguments untouched.
        (( _common_bar )) || break
        case ${2-} in
          --exec|--exec=*) _dots_common_counts "$1" || return 2; shift; continue ;;
        esac
        case ${3-} in
          --exec|--exec=*) _dots_common_counts "$1" "$2" || return 2; shift 2; continue ;;
        esac
        break ;;
    esac
    shift
  done

  [[ -z $_common_action ]] || return 0
  [[ -z $_common_show ]] || (( _common_run )) || return 2
  if (( _common_exec )); then
    [[ -n ${1-} && -z $_common_pid ]] || return 2
  elif (( _common_run || ! _common_bar )); then
    # Legacy positional arguments are accepted after a trusted command or a PID.
    [[ -n ${1-} ]] && (( $# <= 3 + _common_run )) || return 2
    (( _common_run )) || _common_pid=$1
    _common_style=${_common_style:-${2-}}
    _common_message=${_common_message:-${3-}}
    if (( $# == 4 )); then
      case $4 in 0|1|'') _common_show=${_common_show:-$4} ;; *) return 2 ;; esac
    fi
  elif [[ -n $_common_pid ]]; then
    (( $# == 0 )) || return 2
  else
    _dots_common_counts "$@" || return 2
  fi
  if [[ -n $_common_pid ]]; then
    [[ $_common_pid =~ ^[0-9]{1,10}$ ]] || return 2
    _common_pid=$((10#$_common_pid))
    (( _common_pid > 0 && _common_pid <= 2147483647 )) || return 2
  fi

  if (( _common_run )); then _common_argv=("$@"); fi
  # Redirected or disabled monitors require no renderer or background worker.
  if (( _common_run || ! _common_total )); then
    if [[ -t 1 && -t 2 && ${TERM:-dumb} != dumb && ${_common_mode:-${DOTS_PROGRESS:-auto}} != none ]] &&
       { (( _common_total )) || command -v sleep >/dev/null 2>&1; }; then
      _common_live=1
    elif [[ -z $_common_style ]]; then
      return 0
    fi
  fi

  # Validate requested presets before a runner starts the user's command.
  _dots_common_load_renderer || return 1
  if (( _common_bar )); then
    if [[ -n $_common_style ]]; then
      _dots_progress_bar_preset "$_common_lib" "$_common_style" || return 2
      _dpr_bar_preset=$REPLY
    fi
  else
    # The monitor defaults to style 1, the command wrapper to style 0.
    _dots_progress_spinner "$_common_lib" "${_common_style:-$((1-_common_run))}" || return 2
    _common_chars=$REPLY
  fi
}

_dots_common_counts() {
  # Decimal only, including values with leading zeroes.
  (( $# == 1 || $# == 2 )) || return 2
  [[ $1 =~ ^[0-9]{1,9}$ && ${2-100} =~ ^[0-9]{1,9}$ ]] || return 2
  _common_value=$((10#$1)) _common_total=$((10#${2-100}))
  (( _common_total > 0 && _common_value <= _common_total ))
}

_dots_common_load_renderer() {
  typeset -f _dots_progress_init >/dev/null 2>&1 && return 0
  # shellcheck source=lib/dots/progress_render.bash
  source "$_common_lib/progress_render.bash"
}

_dots_common_bar_list() {
  local id name cells prefix size color=0 icons=0
  local _dpr_live=0 _dpr_layout _dpr_width _dpr_height _dpr_color _dpr_unicode
  local _dpr_bar_preset _dpr_plain _dpr_painted
  local -A _dpr_symbols _dpr_colors
  _dots_common_load_renderer || return 1
  [[ -z $DOTS_UI_RESET ]] || color=1
  [[ $DOTS_UI_OK == '[+]' ]] || icons=1
  _dots_progress_geometry 2>&1
  while IFS=$'\t' read -r id name cells; do
    [[ $id =~ ^[0-9]+$ && $name =~ ^[a-z][a-z0-9-]*$ && $cells != *[[:cntrl:]]* ]] || continue
    if [[ $cells == - ]]; then _dpr_bar_preset=$name; else _dpr_bar_preset=$cells; fi
    _dots_progress_init "$color" "$icons"
    prefix="$id $name"
    size=$((_dpr_width-${#prefix}-1-${#_dpr_symbols[left]}-${#_dpr_symbols[right]}))
    _dpr_plain='' _dpr_painted=''
    _dots_progress_piece "${prefix:0:$_dpr_width}" "${_dpr_colors[label]}"
    if (( size>0 )); then
      _dots_progress_piece ' ' ''
      _dots_progress_bar 2 "$size" 0 5
    fi
    printf '%s\n' "$_dpr_painted"
  done < "$_common_lib/progress_bars.tsv"
}

_dots_common_progress_info() {
  local DOTS_COLOR=${_common_color:-${DOTS_COLOR:-}} DOTS_ICONS=${_common_icons:-${DOTS_ICONS:-}}
  local id name frames marker=━
  setup_colors
  if [[ $_common_action == list ]]; then
    if (( _common_bar )); then _dots_common_bar_list; return; fi
    while IFS=$'\t' read -r id name frames; do
      [[ $id =~ ^[0-9]+$ && $name =~ ^[a-z][a-z0-9-]*$ && $frames != *[[:cntrl:]]* ]] || continue
      [[ $DOTS_UI_OK != '[+]' && ${#marker} == 1 && $frames != '-' ]] || frames=''
      printf '%s%2s%s  %s%s%s\n' "$DOTS_UI_CYAN" "$id" "$DOTS_UI_RESET" "$name" "${frames:+  }" "$frames"
    done < "$_common_lib/spinners.tsv"
    return
  fi
  printf '%s%sUsage%s\n  %s [OPTIONS]\n' "$DOTS_UI_BOLD" "$DOTS_UI_CYAN" "$DOTS_UI_RESET" "$_common_name"
  if (( _common_run )); then
    (( ! _common_bar )) || printf '    [VALUE [TOTAL]]\n'
    printf '    %s\n' '--exec COMMAND [ARG ...]' 'or [--] COMMAND' '  [STYLE [MESSAGE [SHOW_RESULT]]]'
    printf '  %s\n' 'Use --exec for literal arguments.' 'Pass only trusted command strings.'
  elif (( _common_bar )); then
    printf '    %s\n' 'VALUE [TOTAL]  (default total 100)' 'or [VALUE [TOTAL]]' '   --exec COMMAND [ARG ...]' 'or --pid PID' 'or list'
  else
    printf '    PID [STYLE [MESSAGE]]\n'
  fi
  printf '\n%s%sOptions%s\n' "$DOTS_UI_BOLD" "$DOTS_UI_CYAN" "$DOTS_UI_RESET"
  printf '  %s\n' '-s, --style, --preset ID|NAME' '-m, --message TEXT' \
    '--color auto|always|never' '--icons auto|always|never' \
    '--mode, --progress MODE' '    auto|none|spinner|bar|both' \
    '--quiet-child' '    Animate silent work on a fresh' '    line in Termux'
  if (( _common_run || _common_bar )); then printf '  %s\n' '--show-result, --no-result'; fi
  printf '  %s\n' '--list          List presets' '-h, --help      Show this help'
  if (( _common_bar )); then
    printf '\n  %s\n' 'Counts before --exec stay fixed.'
  fi
  printf '\n%s\n  %s\n' 'Preview all spinners and bars' 'dots debug progress'
}

# Restore only the signals this invocation temporarily owns.
_dots_common_restore_traps() {
  if [[ -z ${ZSH_VERSION:-} ]]; then
    trap - INT TERM WINCH
    eval "$_common_saved_traps"
  fi
}

# Color and icon flags belong to the display only, never to the wrapped command.
_dots_common_meter() {
  local DOTS_COLOR=${_common_color:-${DOTS_COLOR:-}} DOTS_ICONS=${_common_icons:-${DOTS_ICONS:-}}
  local _common_label _common_frame=0 _common_size_dirty=1 color=0 icons=0
  local _dpr_color _dpr_unicode _dpr_top _dpr_bottom _dpr_top_plain _dpr_bottom_plain
  local _dpr_indeterminate=$(( _common_bar && !_common_total ))
  local _dpr_width=79 _dpr_height=24 _dpr_drawn=0 _dpr_live=1 _dpr_layout
  local _dpr_fresh=$((1-_dpr_child_output)) _dpr_tmux_helper=$_common_lib/tmux_progress.py
  local -A _dpr_symbols _dpr_colors
  local -a _dpr_piece_keys=() _dpr_piece_wires=()
  if (( _common_total )); then
    _dpr_live=0
    setup_colors
  else
    setup_colors 2
    _common_message=${_common_message:-Working...}
  fi
  _common_mode=${_common_mode:-${DOTS_PROGRESS:-auto}}
  if [[ $_common_mode == auto ]]; then
    _common_mode=${_DOTS_CLI_PROGRESS:-both}
    if (( _common_bar )) && [[ $_common_mode != none ]]; then _common_mode=bar; fi
  fi
  case $_common_mode in spinner|bar|both) ;; *) return 0 ;; esac
  [[ -z $DOTS_UI_RESET ]] || color=1
  [[ $DOTS_UI_OK == '[+]' ]] || icons=1
  _dots_progress_init "$color" "$icons" "$_common_lib"
  if (( ! icons || ! _dpr_unicode )); then
    _common_chars='/-\|'
  elif (( _common_bar )) && [[ $_common_mode != bar ]]; then
    _dots_progress_spinner "$_common_lib" "${_DOTS_CLI_SPINNER:-braille}" || REPLY='/-\|'
    _common_chars=$REPLY
  fi
  _dots_progress_clean "$_common_message"
  _common_label=$REPLY
  if (( _common_total )); then
    # One requested snapshot on stdout, without cursor movement or a timer.
    _dots_progress_geometry 2>&1
    _dots_progress_rows "$_dpr_width" "$_common_mode" 0 "$_common_chars" \
      "$((1000000*_common_value/_common_total))" "$_common_value" "$_common_total" 0 0 "$_common_label"
    printf '%s\n' "$_dpr_bottom"
    return
  fi
  local _common_saved_traps _common_signal_status=0
  if [[ -n ${ZSH_VERSION:-} ]]; then
    setopt localoptions localtraps
  else
    _common_saved_traps=$(trap -p INT TERM WINCH)
  fi
  trap '_common_signal_status=130' INT
  trap '_common_signal_status=143' TERM
  trap '_common_size_dirty=1' WINCH
  command sleep 0.5 || :
  _dots_progress_display _dots_common_meter_frames
  _dots_progress_clear_footer
  _dots_common_restore_traps
  return "$_common_signal_status"
}

_dots_common_meter_frames() {
  while (( ! _common_signal_status )) && kill -0 "$_common_pid" 2>/dev/null; do
    if [[ $_dpr_layout != quiet ]]; then
      if (( _common_size_dirty || _common_frame%5==0 )); then _dots_progress_geometry; _common_size_dirty=0; fi
      _dots_progress_rows "$_dpr_width" "$_common_mode" "$_common_frame" \
        "$_common_chars" 0 0 0 1 1 "$_common_label"
      _dots_progress_footer
      ((_common_frame+=1))
    fi
    command sleep 0.1 || break
  done
}

_dots_common_stop_children() {
  if [[ $_common_spinner_pid ]]; then
    kill "$_common_spinner_pid" 2>/dev/null || :
    wait "$_common_spinner_pid" 2>/dev/null || :
    _common_spinner_pid=''
  fi
  if [[ $_common_command_pid ]]; then
    kill "$_common_command_pid" 2>/dev/null || :
    wait "$_common_command_pid" 2>/dev/null || :
    _common_command_pid=''
  fi
}

_dots_common_run() {
  local _common_command_pid='' _common_spinner_pid='' _common_rc=0 _common_saved_traps _common_signal_status=0
  # A supplied count is an observation, not a timer. Show it once before
  # handing the terminal to the child, including on direct Termux.
  if (( _common_total && _common_live )); then
    _dots_common_meter >&2
    _common_live=0
  fi
  if [[ -n ${ZSH_VERSION:-} ]]; then
    setopt localoptions localtraps
  else
    _common_saved_traps=$(trap -p INT TERM WINCH)
  fi
  trap '_common_signal_status=130; _dots_common_stop_children' INT
  trap '_common_signal_status=143; _dots_common_stop_children' TERM
  if (( _common_exec )); then
    "$@" &
  else
    # Retain the trusted command-string interface, evaluated exactly once.
    (eval -- "$1") &
  fi
  _common_command_pid=$!
  _common_pid=$_common_command_pid
  if (( _common_live )); then
    _dots_common_meter &
    _common_spinner_pid=$!
  fi
  wait "$_common_command_pid" || _common_rc=$?
  _common_command_pid=''
  _dots_common_stop_children
  _dots_common_restore_traps
  (( ! _common_signal_status )) || return "$_common_signal_status"
  if [[ $_common_show == 1 ]]; then
    local DOTS_COLOR=${_common_color:-${DOTS_COLOR:-}} DOTS_ICONS=${_common_icons:-${DOTS_ICONS:-}}
    if (( _common_rc == 0 )); then log_success 'Success!'; else log_error 'Failed!'; fi
  fi
  return "$_common_rc"
}
