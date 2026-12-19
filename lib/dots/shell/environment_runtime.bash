# Native environment assignment and provenance; values never enter cache files.
# Bash and Zsh use different indirect parameter and named key expansions.
# shellcheck shell=bash disable=SC2296
typeset -gA _DOTS_ENV_APPLIED _DOTS_ENV_ORIGINS _DOTS_HOOK_BEFORE _DOTS_HOOK_RECORDS
_dots_tool_path() {
  [[ -d $2 ]] || return 0
  case :${PATH:-}: in *":$2:"*) return 0 ;; esac
  if [[ $1 == prepend ]]; then PATH="$2${PATH:+:$PATH}"
  else PATH="${PATH:+$PATH:}$2"; fi
  export PATH
}
_dots_dotnet_has_tool() {
  local candidate restore_failglob=0 had_dotglob=0 ignore=''
  if [[ -n ${ZSH_VERSION:-} ]]; then
    setopt localoptions glob globdots nullglob
  else
    local -
    set +f
    if shopt -q dotglob; then had_dotglob=1; fi
    if [[ -n ${GLOBIGNORE:-} ]]; then ignore=$GLOBIGNORE; GLOBIGNORE=''; fi
    shopt -s dotglob
    if shopt -q failglob; then restore_failglob=1; shopt -u failglob; fi
  fi
  # Match only launchers directly in the directory, including hidden names.
  # .store contains package data and is never itself an executable tool.
  local -a candidates=("$1"/*)
  if [[ -z ${ZSH_VERSION:-} ]]; then
    if [[ -n $ignore ]]; then GLOBIGNORE=$ignore; fi
    if (( ! had_dotglob )); then shopt -u dotglob; fi
    if (( restore_failglob )); then shopt -s failglob; fi
  fi
  for candidate in "${candidates[@]}"; do
    if [[ -f $candidate && -x $candidate ]]; then return 0; fi
  done
  return 1
}
_dots_termux_dotnet_path() {
  local directory=$HOME/.dotnet/tools
  local usable=0 kept=0 rest entry key result='' separator=''
  if [[ -d $directory ]] && _dots_dotnet_has_tool "$directory"; then usable=1; fi
  if [[ :${PATH-}: != *":$directory"* ]]; then
    if (( usable )); then _dots_tool_path append "$directory"; fi
    return 0
  fi
  # The package's system profile can append this path before the personal rc.
  # Reconcile just that entry before activation hooks snapshot the environment.
  rest=${PATH-}:
  while [[ -n $rest ]]; do
    entry=${rest%%:*}; rest=${rest#*:}; key=$entry
    while [[ $key == */ && $key != / ]]; do key=${key%/}; done
    if builtin test "$key" = "$directory"; then
      (( usable && ! kept )) || continue
      kept=1
    fi
    result+=$separator$entry; separator=:
  done
  if (( usable && ! kept )); then result+=${result:+:}$directory; fi
  if [[ ${PATH-} != "$result" ]]; then export PATH="$result"; fi
}
_dots_env_default() {
  local key=$1 value=$2 origin=${3:-default} current
  if [[ -n ${ZSH_VERSION:-} ]]; then current=${(P)key}; else current=${!key-}; fi
  # batpipe can supply -R before this shell starts. Keep those flags and add
  # mouse support once, before prompt options that may consume the remainder.
  local mouse_pattern='(^|[[:space:]])--(mouse|MOUSE)([=[:space:]]|$)'
  if [[ $key == LESS && $value == --mouse && -n $current && ! $current =~ $mouse_pattern ]]; then
    current="--mouse $current"
    export "LESS=$current"
  fi
  if [[ -n $current && ( -z ${_DOTS_ENV_APPLIED[$key]+yes} || $current != "${_DOTS_ENV_APPLIED[$key]}" ) ]]; then
    _DOTS_ENV_ORIGINS[$key]=environment
  else
    export "$key=$value"
    _DOTS_ENV_APPLIED[$key]=$value _DOTS_ENV_ORIGINS[$key]=$origin
  fi
}
# Collect exported names natively where possible. Bash 4.4-5.2 needs a pipe.
_dots_export_keys() {
  if [[ -n ${ZSH_VERSION:-} ]]; then
    keys=("${(@k)parameters[(R)*export*]}")
  elif (( BASH_VERSINFO[0] > 5 || ( BASH_VERSINFO[0] == 5 && BASH_VERSINFO[1] >= 3 ) )); then
    builtin compgen -e -V keys
  else
    mapfile -t keys < <(builtin compgen -e)
  fi
}
_dots_hook_snapshot() {
  local key
  local -a keys
  _DOTS_HOOK_BEFORE=()
  _dots_export_keys
  if [[ -n ${ZSH_VERSION:-} ]]; then
    for key in "${keys[@]}"; do _DOTS_HOOK_BEFORE[$key]=${(P)key}; done
  else
    for key in "${keys[@]}"; do _DOTS_HOOK_BEFORE[$key]=${!key}; done
  fi
}
_dots_hook_record() {
  local origin=$1 private=${2:-0} key value changed=''
  local -a keys
  _dots_export_keys
  for key in "${keys[@]}"; do
    [[ $key == _DOTS_* || $key == DOTS_ENV_* || $key == SHLVL || $key == _ ]] && continue
    if [[ -n ${ZSH_VERSION:-} ]]; then value=${(P)key}; else value=${!key-}; fi
    if [[ -z ${_DOTS_HOOK_BEFORE[$key]+yes} || $value != "${_DOTS_HOOK_BEFORE[$key]}" ]]; then
      changed+="${key}:${origin}:${private}:set;"
    fi
    unset "_DOTS_HOOK_BEFORE[$key]"
  done
  if [[ -n ${ZSH_VERSION:-} ]]; then keys=("${(@k)_DOTS_HOOK_BEFORE}"); else keys=("${!_DOTS_HOOK_BEFORE[@]}"); fi
  for key in "${keys[@]}"; do
    [[ $key == _DOTS_* || $key == DOTS_ENV_* || $key == _ ]] || changed+="${key}:${origin}:${private}:unset;"
  done
  # Only names, fixed provenance labels and sensitivity cross process boundaries.
  local entry rest=$changed
  while [[ -n $rest ]]; do
    entry=${rest%%;*}; rest=${rest#*;}
    key=${entry%%:*}
    if [[ ${_DOTS_HOOK_RECORDS[$key]:-} == *:1:* ]]; then
      entry=${entry/:0:/:1:}
    fi
    _DOTS_HOOK_RECORDS[$key]=$entry
  done
  if [[ -n ${ZSH_VERSION:-} ]]; then keys=("${(@k)_DOTS_HOOK_RECORDS}"); else keys=("${!_DOTS_HOOK_RECORDS[@]}"); fi
  DOTS_ENV_HOOKS=''
  for key in "${keys[@]}"; do DOTS_ENV_HOOKS+="${_DOTS_HOOK_RECORDS[$key]};"; done
  export DOTS_ENV_HOOKS
  _DOTS_HOOK_BEFORE=()
}
_dots_hook_source() {
  local file=$1 origin=$2 private=${3:-0} result
  local -A _DOTS_HOOK_BEFORE
  [[ -r $file ]] || return 0
  _dots_hook_snapshot
  if typeset -f _dots_debug_event >/dev/null; then _dots_debug_event begin "$file" source; fi
  # shellcheck disable=SC1090
  source "$file"; result=$?
  if typeset -f _dots_debug_event >/dev/null; then _dots_debug_event end "$file" source "$result"; fi
  _dots_hook_record "$origin" "$private"
  return "$result"
}
_dots_env_publish_origins() {
  local key
  local -a keys
  if [[ -n ${ZSH_VERSION:-} ]]; then keys=("${(@k)_DOTS_ENV_ORIGINS}"); else keys=("${!_DOTS_ENV_ORIGINS[@]}"); fi
  DOTS_ENV_ORIGINS=''
  for key in "${keys[@]}"; do DOTS_ENV_ORIGINS+="${key}|${_DOTS_ENV_ORIGINS[$key]};"; done
  export DOTS_ENV_ORIGINS
}
