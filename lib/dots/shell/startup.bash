# Only a real personal terminal can ask the installer for runtime repair.
# Never turn a bad setting, a read-only cache, or an optional tool into setup.
_dots_runtime_repair() {
  [[ ${_DOTS_STARTUP_MODE:-} == full && $- == *i* && -t 0 && -t 1 && -t 2 &&
     -z ${BASH_EXECUTION_STRING-}${ZSH_EXECUTION_STRING-} &&
     -z ${_DOTS_RUNTIME_REPAIR_ATTEMPTED:-} && -f $DOTS/install.sh && -r $DOTS/install.sh ]] || return 1
  _DOTS_RUNTIME_REPAIR_ATTEMPTED=1
  command sh "$DOTS/install.sh" --runtime-only || return 1
  builtin hash -r
}
if [[ -n ${BASH_VERSION:-} ]] && (( BASH_VERSINFO[0] < 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] < 4) )); then
  _dots_runtime_repair || :
  printf 'dots: start a new shell with Bash 4.4 or newer\n' >&2
  return 1
fi

source "$DOTS/lib/dots/shell/debug.bash"
_dots_debug_event begin startup phase
# Shared native loader. Cache checks never invoke Python on a warm startup.
_DOTS_INHERITED_PROFILE_PATHS=${DOTS_PROFILE_PATHS:-}
_DOTS_PREVIOUS_CHECKOUT=${DOTS_PROFILE_CHECKOUT:-}
source "$DOTS/lib/dots/shell/platform.bash"
_dots_startup_shell=bash
[[ -z ${ZSH_VERSION:-} ]] || _dots_startup_shell=zsh
_dots_startup_cache=${XDG_CACHE_HOME:-$HOME/.cache}/dots/startup/$_dots_startup_shell-$DOTS_PLATFORM-$DOTS_DISTRO
_dots_startup_generation=''
_dots_startup_entered=0
_dots_startup_prepared=0
_dots_startup_prepare() {
  command -v python3 >/dev/null 2>&1 &&
    DOTS_BUILD_SHELL_VERSION=${ZSH_VERSION:-${BASH_VERSION:-}} command python3 -B "$DOTS/lib/dots/startup.py" \
      --shell "$_dots_startup_shell" --cache "$_dots_startup_cache" "${_dots_prepare_args[@]}"
}
if [[ -n ${ZSH_VERSION:-} ]] && ! command -v bash >/dev/null 2>&1; then
  _dots_runtime_repair || :
fi
for _dots_startup_attempt in cached retry prepare prepare-again; do
  if [[ $_dots_startup_attempt == prepare ]]; then
    _dots_debug_event cache miss cache
    _dots_debug_event begin preparation phase
    # Zsh can load by itself, but the POSIX dispatcher needs Bash 4.4+.
    # Check the external interpreter on a cold interactive startup only.
    if [[ -n ${ZSH_VERSION:-} && ${_DOTS_STARTUP_MODE:-} == full && $- == *i* &&
          -t 0 && -f $DOTS/install.sh && -z ${_DOTS_RUNTIME_REPAIR_ATTEMPTED:-} ]] &&
       ! BASH_ENV='' command bash --noprofile --norc -c '((BASH_VERSINFO[0] > 4 || BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 4))' >/dev/null 2>&1; then
      _dots_runtime_repair || :
    fi
  fi
  if [[ $_dots_startup_attempt == prepare* ]]; then
    _dots_prepare_args=(--observed "$_dots_startup_generation")
    if [[ ${_DOTS_STARTUP_MODE:-integration} == early && $- != *i* ]]; then _dots_prepare_args+=(--early); fi
    if _dots_startup_prepare || {
        [[ ${_DOTS_STARTUP_MODE:-} == full && $- == *i* && -t 0 ]] &&
        ! command python3 -I -B -c 'import sys;sys.exit(sys.version_info < (3,11))' >/dev/null 2>&1 &&
        _dots_runtime_repair && _dots_startup_prepare
    }; then
      _dots_startup_prepared=1
    else
      _dots_debug_event end preparation phase 1
      break
    fi
  fi
  [[ -f $_dots_startup_cache/current && ! -L $_dots_startup_cache/current ]] || continue
  _dots_startup_last=$_dots_startup_generation
  IFS= read -r _dots_startup_generation < "$_dots_startup_cache/current" || continue
  [[ $_dots_startup_attempt != retry || $_dots_startup_generation != "$_dots_startup_last" ]] || continue
  [[ ${#_dots_startup_generation} == 24 && $_dots_startup_generation != *[!0123456789abcdef]* ]] || continue
  _dots_startup_file=$_dots_startup_cache/$_dots_startup_generation/bundle
  [[ -f $_dots_startup_file && ! -L $_dots_startup_file ]] || continue
  IFS= read -r _dots_header < "$_dots_startup_file" || continue
  [[ $_dots_header == '# dots startup bundle 2' ]] || continue
  # The shell holds the open bundle through its guard and entire body. Only
  # retry a retired candidate before the first integration side effect.
  # shellcheck disable=SC1090
  if source "$_dots_startup_file"; then _dots_startup_status=0; else _dots_startup_status=$?; fi
  if (( _dots_startup_entered )); then
    (( _dots_startup_status == 0 )) || return "$_dots_startup_status"
    break
  fi
done
unset -f _dots_startup_prepare _dots_runtime_repair
if (( _dots_startup_prepared )); then _dots_debug_event end preparation phase "$((1 - _dots_startup_entered))"; fi
if (( _dots_startup_entered )); then
  if (( _dots_startup_prepared )); then _dots_debug_event cache prepared cache
  else _dots_debug_event cache hit cache; fi
else
  _dots_debug_event cache fallback cache
  if [[ ${_DOTS_STARTUP_MODE:-integration} == early ]]; then
    source "$DOTS/shells/environment.sh" || return
  elif [[ ${_dots_profile_environment_ready:-0} == 1 ]]; then
    printf 'dots: startup preparation failed; previous profile environment retained\n' >&2
    return 1
  else
    printf 'dots: startup preparation unavailable; loading minimal integration\n' >&2
    source "$DOTS/lib/dots/shell/environment_runtime.bash"
    if [[ $DOTS_PLATFORM == termux ]]; then _dots_termux_dotnet_path; fi
    source "$DOTS/shells/environment.sh" || return
    source "$DOTS/lib/dots/shell/integration.bash" || return
  fi
fi
# Interactive hooks may replace PATH or MANPATH. The initial environment
# already reconciled both when they were left alone.
if [[ ${_DOTS_STARTUP_MODE:-integration} != early && $- == *i* ]]; then
  if [[ ${_dots_startup_path-} != "$PATH" || ${_dots_startup_roots-} != "$DOTBIN:$DOTSCRIPTS:$THEMESBIN:${dots_options[DOTS_INIT_COMMANDS]}" ||
        ( -d $DOTSCRIPTS && :$PATH: != *":$DOTSCRIPTS:"* ) || ( -d $DOTBIN && :$PATH: != *":$DOTBIN:"* ) ]]; then
    _dots_shell_paths
  else
    _dots_manual_path
  fi
  if [[ ${_DOTS_STARTUP_MODE:-integration} == full ]]; then
    # Personal and profile hooks have finished. Use a lexical comparison so a
    # symlink and its target, or "bin" and "./bin", keep their own positions.
    _dots_prune_personal_path() {
      local rest=${PATH-}: entry key result=''
      local -A seen=()
      while [[ -n $rest ]]; do
        entry=${rest%%:*}
        rest=${rest#*:}
        [[ -n $entry && -d $entry ]] || continue
        key=$entry
        while [[ $key == */ && $key != / ]]; do key=${key%/}; done
        [[ -z ${seen[$key]+present} ]] || continue
        seen[$key]=1
        result+=${result:+:}$entry
      done
      if [[ ${PATH-} != "$result" ]]; then export PATH="$result"; fi
    }
    _dots_prune_personal_path
    unset -f _dots_prune_personal_path
  fi
fi
unset _dots_startup_path _dots_startup_roots
unset _dots_prepare_args
_dots_debug_event end startup phase 0
unset _dots_editor _dots_candidate _dots_profile_path _dots_mise_shims _DOTS_INHERITED_PROFILE_PATHS _DOTS_PREVIOUS_CHECKOUT
unset _dots_startup_prepared _dots_startup_shell _dots_startup_cache _dots_startup_generation _dots_startup_entered _dots_startup_attempt _dots_startup_last _dots_startup_file _dots_startup_status _dots_header _dots_bundle_inputs
# Attachment blocks until detach/exit. Finish startup before handing over the
# terminal, including when preparation fell back to minimal integration.
if [[ ${_DOTS_STARTUP_MODE:-integration} == full ]]; then
  source "$DOTS/shells/shared/termux-tmux.sh"
  # Only the plain prompt needs a title hook. Automatic attachment above
  # owns the terminal until the user detaches.
  if [[ ${DOTS_PLATFORM:-} == termux && -z ${TMUX:-} && -n ${TERMUX_APP__PID:-} ]]; then
    source "$DOTS/lib/dots/shell/termux-title.bash"
  fi
fi
true
