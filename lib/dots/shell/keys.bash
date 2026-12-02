# Capture caller state for key inspection and explicit debug command modes.
_dots_keys_snapshot() {
  local _dots_keys_map
  if [[ -n ${ZSH_VERSION:-} ]]; then
    local -a _dots_keys_maps
    # shellcheck disable=SC2296
    _dots_keys_maps=("${(@f)$(builtin bindkey -l)}")
    for _dots_keys_map in "${_dots_keys_maps[@]}"; do
      printf 'zsh\0%s\0' "$_dots_keys_map"
      builtin bindkey -L -M "$_dots_keys_map"
      printf '\0'
    done
  else
    for _dots_keys_map in emacs-standard emacs-meta emacs-ctlx vi-insert vi-command; do
      printf 'bash\0%s\0' "$_dots_keys_map"
      builtin bind -m "$_dots_keys_map" -p
      builtin bind -m "$_dots_keys_map" -s
      printf '\0bash\0%s:commands\0' "$_dots_keys_map"
      builtin bind -m "$_dots_keys_map" -X
      printf '\0'
    done
  fi
}
# Preserve an explicitly supplied user function. Re-sourcing our own adapter is
# harmless; no new wrapper layers or prompt hooks accumulate.
if ! typeset -f dots >/dev/null || [[ ${_DOTS_KEYS_WRAPPER:-0} == 1 ]]; then
  function dots {
    local _dots_keys_arg _dots_keys_route='' _dots_keys_capture=1
    for _dots_keys_arg in "$@"; do
      case $_dots_keys_arg in
        --color=*|--icons=*) continue ;;
        *) _dots_keys_route=$_dots_keys_arg; break ;;
      esac
    done
    if [[ $_dots_keys_route == debug && ( ${2-} == command || ${1-} == --* ) ]]; then
      # Read the inspector literally even if the user has aliased a word in
      # its implementation. The inspection itself sees the caller's options.
      local _dots_alias_mode='' _dots_debug_load_status=0
      if [[ -n ${ZSH_VERSION:-} ]]; then
        if [[ -o aliases ]]; then _dots_alias_mode=zsh; builtin unsetopt aliases; fi
      elif builtin shopt -q expand_aliases; then
        _dots_alias_mode=bash
        builtin shopt -u expand_aliases
      fi
      builtin source "$DOTS/lib/dots/shell/debug-command.bash" || _dots_debug_load_status=$?
      case $_dots_alias_mode in
        zsh) builtin setopt aliases ;;
        bash) builtin shopt -s expand_aliases ;;
      esac
      (( _dots_debug_load_status == 0 )) || return "$_dots_debug_load_status"
      _dots_debug_command "$@"
      return $?
    fi
    local _dots_keys_value='' _dots_keys_seen=0
    for _dots_keys_arg in "$@"; do
      if [[ $_dots_keys_seen == 0 ]]; then
        [[ $_dots_keys_arg != keys ]] || _dots_keys_seen=1
        continue
      fi
      if [[ -n $_dots_keys_value ]]; then
        [[ $_dots_keys_value != --source || $_dots_keys_arg != configured ]] || _dots_keys_capture=0
        _dots_keys_value=''; continue
      fi
      case $_dots_keys_arg in
        --query|--mode|--source) _dots_keys_value=$_dots_keys_arg ;;
        --source=configured|--snapshot|--snapshot=*|-h|--help|tmux|nvim|yazi|codex|fzf|kitty|television|powershell) _dots_keys_capture=0 ;;
        zsh) [[ -n ${ZSH_VERSION:-} ]] || _dots_keys_capture=0 ;;
        bash) [[ -z ${ZSH_VERSION:-} ]] || _dots_keys_capture=0 ;;
      esac
    done
    if [[ $_dots_keys_route == keys && $_dots_keys_capture == 1 ]]; then
      _dots_keys_snapshot | DOTS_KEYS_CAPTURE=shell command dots "$@"
    else
      command dots "$@"
    fi
  }
  _DOTS_KEYS_WRAPPER=1
fi
if [[ -n ${ZSH_VERSION:-} ]]; then
  source "$DOTS/lib/dots/shell/keys-ipc.zsh"
fi
