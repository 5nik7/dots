# Dots-owned interactive shortcuts. Personal aliases stay in shells/shared.
# shellcheck shell=bash disable=SC2016,SC2296,SC2154
# Read the shipped route header. Starting the CLI here would inspect PATH and
# load Python at every interactive startup, even if path is never used.
_dots_short_path_available() {
  local route=$DOTS/bin/dots-debug-path executable line entry remaining lines=0
  [[ -f $route && -r $route && -x $route ]] || return 1
  if [[ -n ${ZSH_VERSION:-} ]]; then
    builtin whence -p python3 >/dev/null || return 1
    executable=${commands[dots]-}
  else
    builtin type -P python3 >/dev/null || return 1
    executable=${BASH_CMDS[dots]-}
    remaining=${PATH-}:
    while [[ ! $executable && $remaining ]]; do
      entry=${remaining%%:*}
      remaining=${remaining#*:}
      if [[ -f ${entry:-.}/dots && -x ${entry:-.}/dots ]]; then executable=${entry:-.}/dots; fi
    done
  fi
  [[ $executable -ef $DOTS/bin/dots ]] || return 1
  while (( lines < 64 )) && IFS= read -r line; do
    (( ++lines ))
    case $line in
      '# dots:option=--short|-s|flag|'*) return 0 ;;
      '#'*|'') ;;
      *) break ;;
    esac
  done < "$route"
  return 1
}

_dots_debug_which() {
  case ${1-} in
    -a|--all|-s|--source|-e|--edit|-h|--help) dots debug command "$@" ;;
    *) dots debug command --all "$@" ;;
  esac
}

_dots_shortcut_available() {
  ! builtin alias "$1" >/dev/null 2>&1 && ! typeset -f "$1" >/dev/null
}
if [[ ${dots_options[DOTS_INIT_ALIASES]:-1} == 1 ]] && _dots_shortcut_available rlp; then
  function rlp {
    if [[ -n ${ZSH_VERSION:-} ]]; then
      source "$DOTS/shells/zsh/zshrc" || return
      ok 'ZSH RELOADED'
    else
      source "$DOTS/shells/bash/.bashrc" || return
      ok 'BASH RELOADED'
    fi
  }
fi
if [[ ${dots_options[DOTS_INIT_ALIASES]:-1} == 1 ]] && _dots_shortcut_available reload-completion; then
  function reload-completion {
    if [[ -n ${ZSH_VERSION:-} ]]; then
      _dots_zsh_reload_completion "$@"
    else _dots_bash_reload_completion "$@"; fi
  }
fi
if [[ ${dots_options[DOTS_INIT_ALIASES]:-1} == 1 ]] && _dots_shortcut_available reload-completions; then
  function reload-completions {
    if [[ -n ${ZSH_VERSION:-} ]]; then
      _dots_zsh_reload_completions "$@"
    else _dots_bash_reload_completions "$@"; fi
  }
fi

# Remember the exact text we installed. Keep replacements made by local rc files.
typeset -gA _DOTS_SHORTCUTS
_dots_clear_shortcuts() {
  local name current
  local -a names
  if [[ -n ${ZSH_VERSION:-} ]]; then names=("${(@k)_DOTS_SHORTCUTS}")
  else names=("${!_DOTS_SHORTCUTS[@]}"); fi
  for name in "${names[@]}"; do
    if [[ -n ${ZSH_VERSION:-} ]]; then current=${aliases[$name]-}
    else current=${BASH_ALIASES[$name]-}; fi
    [[ $current != "${_DOTS_SHORTCUTS[$name]}" ]] || builtin unalias "$name"
  done
  _DOTS_SHORTCUTS=()
}
_dots_shortcut() {
  # An independent alias or function always has priority.
  _dots_shortcut_available "$1" || return 0
  # The caller has already quoted any variables for expansion on use.
  # shellcheck disable=SC2139
  builtin alias "$1=$2" && _DOTS_SHORTCUTS[$1]=$2
}
_dots_clear_shortcuts

if [[ ${dots_options[DOTS_INIT_ALIASES]:-1} == 1 ]]; then
  _dots_shortcut rl rlp
  _dots_shortcut rlc reload-completion
  _dots_shortcut rlcs reload-completions
  if _dots_short_path_available; then
    _dots_shortcut path 'dots debug path -s'
  elif [[ -n ${ZSH_VERSION:-} && ( ${DOTS_PLATFORM:-} == termux || ${DOTS_PLATFORM:-} == wsl ) && -r ${zsh[profile_local]:-} ]]; then
    _dots_shortcut path 'spath "$(echo -e ${PATH//:/\\n})"'
  else
    _dots_shortcut path 'printf "%s\n" "${PATH//:/$'"'\n'"'}"'
  fi
  _dots_shortcut p: 'printf "%s\n" "${PATH//:/$'"'\n'"'}"'
  _dots_shortcut pth path
  _dots_shortcut whch _dots_debug_which
  _dots_shortcut .d 'cd -- "$DOTS"'
  _dots_shortcut .df 'cd -- "$DOTFILES"'
  _dots_shortcut .db 'cd -- "$DOTBIN"'
  _dots_shortcut .ds 'cd -- "$SHELLS"'
  _dots_shortcut .dsc 'cd -- "$DOTSCRIPTS"'
  _dots_shortcut .dsz 'cd -- "$SHELLS/zsh"'
  _dots_shortcut .dsb 'cd -- "$SHELLS/bash"'
  _dots_shortcut .dsp 'cd -- "$SHELLS/powershell"'
  _dots_shortcut .dt 'cd -- "$DOTHEMES"'
  if [[ ${DOTS_PLATFORM:-} == termux && -n ${DOTSTERMUX:-} ]]; then
    _dots_shortcut .a 'cd -- "$DOTSTERMUX"'
    _dots_shortcut .ac 'cd -- "$DOTSTERMUXCONFIG"'
    _dots_shortcut .ab 'cd -- "$DOTSTERMUXBIN"'
    _dots_shortcut .as 'cd -- "$DOTSTERMUXSHELLS"'
    _dots_shortcut .asz 'cd -- "$DOTSTERMUXSHELLS/zsh"'
    _dots_shortcut .v 'cd -- "$DOTSTERMUXCONFIG/nvim"'
  elif [[ ${DOTS_PLATFORM:-} == windows && -n ${DOTSWINDOWS:-} ]]; then
    _dots_shortcut .w 'cd -- "$DOTSWINDOWS"'
    _dots_shortcut .wc 'cd -- "$DOTSWINDOWSCONFIG"'
    _dots_shortcut .wrm 'cd -- "$DOTSWINDOWS/rainmeter"'
  fi
else
  # Check provenance only on opt-out. A user may have replaced a function.
  for _dots_name in rlp reload-completion reload-completions; do
    typeset -f "$_dots_name" >/dev/null || continue
    if [[ -n ${ZSH_VERSION:-} ]]; then
      _dots_source=${functions_source[$_dots_name]-}
    else
      _dots_source=$(shopt -s extdebug; declare -F "$_dots_name") || continue
      _dots_source=${_dots_source#* * }
    fi
    [[ $_dots_source != "$DOTS/lib/dots/shell/aliases.bash" ]] || unset -f "$_dots_name"
  done
  unset _dots_name _dots_source
fi
unset -f _dots_shortcut _dots_clear_shortcuts _dots_shortcut_available
