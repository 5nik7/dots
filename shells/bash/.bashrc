# shellcheck shell=bash
# Personal Bash configuration. Set DOTS_INIT_ALIASES=0 here to skip Dots shortcuts.
# Put profile overrides in profiles/<id>/shells/bash/local.bash.

# Resolve the linked rc itself, never an inherited checkout or the current project.
_dots_bash_rc=${BASH_SOURCE[0]}
if [[ -L $_dots_bash_rc ]]; then
  _dots_bash_rc=$(command readlink -f -- "$_dots_bash_rc") || _dots_bash_rc=''
  _dots_bash_root=${_dots_bash_rc%/*/*/*}
else
  [[ $_dots_bash_rc == /* ]] || _dots_bash_rc=$PWD/$_dots_bash_rc
  _dots_bash_root=$(CDPATH='' builtin cd -P -- "${_dots_bash_rc%/*}/../.." && builtin pwd -P)
fi
if [[ ! -r $_dots_bash_rc || ! $_dots_bash_root || ! -r $_dots_bash_root/lib/dots/shell/startup.bash || ! -r $_dots_bash_root/bin/dots ]]; then
  unset _dots_bash_rc _dots_bash_root
  printf 'dots: Bash startup requires a resolvable Dots checkout\n' >&2
  return 1
fi
export DOTS="$_dots_bash_root"
unset _dots_bash_rc _dots_bash_root
_DOTS_STARTUP_MODE=full
source "$DOTS/lib/dots/shell/startup.bash" || { unset _DOTS_STARTUP_MODE; return 1; }
unset _DOTS_STARTUP_MODE
export DISABLE_AUTOUPDATER=1
