# shellcheck shell=bash
# Plain Termux tabs only. The renderer independently verifies the terminal.
[[ $- == *i* && ${DOTS_PLATFORM:-} == termux && ${TERMUX_APP__PID:-} =~ ^[1-9][0-9]*$ && -n ${TERMUX_VERSION:-} &&
   -z ${TMUX:-}${SSH_CONNECTION:-}${SSH_CLIENT:-}${SSH_TTY:-} &&
   -z ${BASH_EXECUTION_STRING:-}${ZSH_EXECUTION_STRING:-} &&
   ${TERM:-dumb} != dumb && -t 0 && -t 1 && -r $DOTS/lib/dots/termux_title.py ]] || return 0
_DOTS_TITLE_SHELL=bash
[[ -z ${ZSH_VERSION:-} ]] || _DOTS_TITLE_SHELL=zsh
typeset -gA _DOTS_TITLES=()
unset _DOTS_TITLE_DIR _DOTS_TITLE_RESTORE

_dots_termux_title_prompt() {
  local previous_status=$? key title rows
  if [[ -t 0 && -t 1 && -z ${TMUX:-}${SSH_CONNECTION:-}${SSH_CLIENT:-}${SSH_TTY:-} ]]; then
    if [[ ${_DOTS_TITLE_DIR:-} != "$PWD" ]]; then
      _DOTS_TITLE_DIR=$PWD _DOTS_TITLE_RESTORE=1
      _DOTS_TITLES=()
      # The renderer validates the session and supplies literal titles. A
      # foreground program only needs a lookup, even in a large checkout.
      if rows=$(exec python3 -B -S "$DOTS/lib/dots/termux_title.py" --shell "$_DOTS_TITLE_SHELL" 2>/dev/null); then
        while IFS=$'\t' read -r key title; do
          [[ $key =~ ^[a-z][a-z0-9-]*$ && -n $title && $title != *[[:cntrl:]]* ]] || continue
          _DOTS_TITLES[$key]=$title
        done <<< "$rows"
      fi
    fi
    if [[ -n ${_DOTS_TITLE_RESTORE:-} && -n ${_DOTS_TITLES[prompt]:-} ]]; then
      printf '\033]2;%s\007' "${_DOTS_TITLES[prompt]}"
    fi
    _DOTS_TITLE_RESTORE=''
  fi
  return "$previous_status"
}

_dots_termux_title_preexec() {
  [[ -n ${_DOTS_TITLES[prompt]:-} && -t 0 && -t 1 &&
     -z ${TMUX:-}${SSH_CONNECTION:-}${SSH_CLIENT:-}${SSH_TTY:-} ]] || return 0
  # Accept only a literal executable from the shared list. Never evaluate
  # the command line, forward arguments or publish an arbitrary pane title.
  local first=${1%%[[:space:]]*} program
  program=${first##*/}
  if [[ $program =~ ^[a-z][a-z0-9-]*$ && $program != prompt && -n ${_DOTS_TITLES[$program]:-} ]]; then
    printf '\033]2;%s\007' "${_DOTS_TITLES[$program]}"
    _DOTS_TITLE_RESTORE=1
  fi
  return 0
}

if [[ -n ${ZSH_VERSION:-} ]]; then
  autoload -Uz add-zsh-hook
  add-zsh-hook precmd _dots_termux_title_prompt
  add-zsh-hook preexec _dots_termux_title_preexec
elif [[ -z ${_DOTS_TITLE_PROMPT_READY:-} ]]; then
  _dots_bash_prepend_prompt _dots_termux_title_prompt
  # Reuse bash-preexec when present. Never install a DEBUG trap or inspect history.
  if [[ -n ${bash_preexec_imported:-}${__bp_imported:-} ]]; then
    preexec_functions+=(_dots_termux_title_preexec)
  fi
  _DOTS_TITLE_PROMPT_READY=1
fi
