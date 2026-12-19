# shellcheck disable=SC1090,SC1091,SC2153
# Interactive entry point: portable settings, native hooks, optional tools.
[[ $- == *i* ]] || return 0
source "$DOTS/shells/shared/session.sh"
source "$DOTS/shells/shared/functions.sh"

# Readline and command history
set -o vi
set -o noclobber
shopt -s histappend histverify checkwinsize hostcomplete extglob globstar cdspell dirspell autocd cmdhist
HISTFILE=${HISTFILE:-$HOME/.bash_history}
HISTSIZE=100000
HISTFILESIZE=100000
HISTCONTROL=ignoreboth:erasedups
HISTIGNORE='&:ls:pwd:[bf]g:ssh *:exit'
bind 'set bell-style none'
bind 'set completion-ignore-case on'
bind 'set show-all-if-ambiguous on'
bind 'set show-mode-in-prompt on'
bind 'set vi-ins-mode-string "\1\e[5 q\2"'
bind 'set vi-cmd-mode-string "\1\e[1 q\2"'
if [[ -t 0 ]] && command -v stty >/dev/null; then command stty stop ''; fi

source "$DOTS/shells/shared/fzf.sh"
source "$DOTS/lib/dots/shell/integration.bash"
# Register before tool hooks so they can compose with the existing prompt.
declare -gA _DOTS_TOOL_READY
# Preserve initialized hooks when reloading a shell started by an older bundle.
if declare -p _DOTS_BASH_TOOL_READY >/dev/null 2>&1; then
  for _dots_tool in "${!_DOTS_BASH_TOOL_READY[@]}"; do
    _DOTS_TOOL_READY[$_dots_tool]=${_DOTS_BASH_TOOL_READY[$_dots_tool]}
  done
  unset _DOTS_BASH_TOOL_READY _dots_tool
fi

# This hook precedes existing prompt commands and returns their incoming status.
_dots_bash_prompt() {
  local previous_status=$?
  # Append only this session's pending commands, then read other sessions' entries.
  history -a
  history -n
  return "$previous_status"
}
if [[ -z ${_DOTS_BASH_PROMPT_READY:-} ]]; then
  _dots_bash_prepend_prompt _dots_bash_prompt
  _DOTS_BASH_PROMPT_READY=1
fi
# Starship owns PS1 after activation. The fallback uses only Bash expansions.
if [[ ${_dots_custom_prompt:-0} == 0 && -z ${_DOTS_TOOL_READY[starship]:-} ]]; then
  PS1='\[\e[1;32m\]\u@\h\[\e[0m\] \[\e[1;34m\]\w\[\e[0m\] [$?]\n\$ '
fi

_dots_hook_snapshot
source "$DOTS/lib/dots/shell/tools.bash"
_dots_hook_record tools
source "$DOTS/lib/dots/shell/completion.bash"
source "$DOTS/shells/shared/aliases.sh"
source "$DOTS/lib/dots/shell/profile-local.bash"
source "$DOTS/shells/shared/fzf-bindings.sh"
source "$DOTS/shells/shared/tmux-workspaces.sh"
true
