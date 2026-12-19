# Source each selected layer once, before the private home override and FZF.
# Use the top level so local files can declare shell variables and functions.
# The startup compiler supplies the selected paths and the native Zsh map.
# shellcheck shell=bash disable=SC1090,SC2154
if [[ -n ${ZSH_VERSION:-} ]]; then
  _dots_home_override=${zsh[local]}
else
  _dots_home_override=$HOME/.bash_aliases
  [[ ! $_dots_home_override -ef $DOTS/shells/shared/aliases.sh ]] || _dots_home_override=''
fi
for _dots_entry in "${_dots_profile_locals[@]}"; do
  _dots_local=${_dots_entry#*:}
  [[ -f $_dots_local && -r $_dots_local ]] || continue
  [[ ! $_dots_local -ef $_dots_home_override ]] || _dots_home_override=''
  _dots_hook_snapshot
  _dots_debug_event begin "$_dots_local" source
  source "$_dots_local"
  _dots_debug_event end "$_dots_local" source "$?"
  _dots_hook_record "${_dots_entry%%:*}" 1
done
[[ -z $_dots_home_override ]] || _dots_hook_source "$_dots_home_override" private-local 1
unset _dots_entry _dots_home_override _dots_local
