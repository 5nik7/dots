# Public colors and options are shared with the sourced adapters.
# shellcheck disable=SC2034,SC2154
# Dots integration only. No personal aliases, plugins, prompt or tool activation.
[[ $- == *i* ]] || return 0
if [[ ! ${_DOTS_FZF_MANAGED+x} ]]; then
  if [[ ${FZF_DEFAULT_OPTS+x} || ${FZF_DEFAULT_OPTS_FILE+x} ]]; then _DOTS_FZF_MANAGED=0
  else _DOTS_FZF_MANAGED=1; fi
fi
if [[ $_DOTS_FZF_MANAGED == 1 && ! ${FZF_DEFAULT_OPTS+x} ]]; then
  export FZF_DEFAULT_OPTS="--bind=ctrl-x:toggle-preview --preview-window=right:hidden:50% --preview='_dots-fzf-preview --selection {f}'"
fi
source "$DOTS/lib/dots/shell/keys.bash"
[[ ${esc-} == $'\033' ]] || typeset -g esc=$'\033'
[[ ${ESC-} == $'\033' ]] || typeset -g ESC=$'\033'
[[ ${rst-} == $'\e[0m' ]] || typeset -g rst=$'\e[0m'
[[ ${RST-} == $'\e[0m' ]] || typeset -g RST=$'\e[0m'
if [[ ${dots_options[DOTS_INIT_COLORS]} == 0 ]]; then
  for _dots_name in "${_DOTS_THEME_COLOR_NAMES[@]-}"; do [[ ! $_dots_name ]] || unset "$_dots_name"; done
  _DOTS_THEME_COLOR_NAMES=()
  unset _dots_name
fi
if [[ ${dots_options[DOTS_INIT_THEME]} == 1 ]]; then
  _dots_hook_snapshot
  source "$DOTS/lib/dots/themes/shell.bash"
  set_theme 2>/dev/null || printf 'dots: could not initialize theme; previous colors retained\n' >&2
  _dots_hook_record theme
else
  source "$DOTS/lib/dots/shell/less.bash"
  _dots_less_style '' '' auto 0
fi
_dots_shell_completion_off() {
  local name specification
  local -a names=(dots theme todo fonts nf bak dots-bak whch pth path dots-debug-path dots-debug-command akg)
  names+=(spinner run_with_spinner progbar progress_bar run_with_progbar run_with_progress_bar)
  [[ -z ${ZSH_VERSION:-} ]] || names+=(_dots_debug_which)
  if [[ -r ${THEMESBIN%/bin}/names ]]; then
    while IFS= read -r name; do names+=("$name"); done < "${THEMESBIN%/bin}/names"
  fi
  for name in "${names[@]}"; do
    if [[ -n ${ZSH_VERSION:-} ]]; then
      if (( ${+functions[compdef]} )) && [[ ${_comps[$name]:-} == _dots ]]; then compdef -d "$name"; fi
    else
      specification=$(complete -p "$name" 2>/dev/null) || continue
      [[ $specification != *' -F _dots_complete_bash '* ]] || complete -r "$name"
    fi
  done
  _DOTS_COMPLETION_READY='' _DOTS_THEME_COMMANDS_TOKEN=''
}
[[ ${dots_options[DOTS_INIT_COMPLETION]} == 1 ]] || _dots_shell_completion_off
_dots_shell_prompt() {
  local previous_status=$?
  if [[ ${dots_options[DOTS_INIT_COMPLETION]} == 1 ]]; then
    if [[ -n ${ZSH_VERSION:-} ]]; then
      if (( ${+functions[compdef]} )) && [[ -z ${_DOTS_COMPLETION_READY:-} ]]; then
        source "$DOTS/lib/dots/completion/zsh" && _DOTS_COMPLETION_READY=1
      fi
    fi
  fi
  if [[ ${dots_options[DOTS_INIT_THEME]} == 1 && ${dots_options[DOTS_THEME_AUTO_UPDATE]} == 1 ]]; then
    _dots_theme_precmd
  elif [[ ${dots_options[DOTS_INIT_COMPLETION]} == 1 ]] && typeset -f _dots_theme_commands >/dev/null; then
    _dots_theme_commands
  fi
  if [[ -n ${ZSH_VERSION:-} ]] && (( ${+functions[_dots_completion_refresh]} )); then
    _dots_completion_refresh
  fi
  return "$previous_status"
}
if [[ -n ${ZSH_VERSION:-} ]]; then
  autoload -Uz add-zsh-hook
  add-zsh-hook -d precmd _dots_theme_precmd 2>/dev/null
  add-zsh-hook precmd _dots_shell_prompt
else
  if [[ ${dots_options[DOTS_INIT_COMPLETION]} == 1 ]]; then source "$DOTS/lib/dots/completion/bash"; fi
  # Bash 4.4+ exposes attributes directly. Keep scalar and array forms
  # without forking declare once for every prompt callback.
  _dots_bash_prepend_prompt() {
    local -
    set +u
    # shellcheck disable=SC2178,SC2128
    if [[ ${PROMPT_COMMAND@a} == *a* ]]; then
      PROMPT_COMMAND=("$1" "${PROMPT_COMMAND[@]}")
    else
      PROMPT_COMMAND="$1${PROMPT_COMMAND:+; $PROMPT_COMMAND}"
    fi
  }
  if [[ -z ${_DOTS_SHELL_PROMPT_READY:-} ]]; then
    _dots_bash_prepend_prompt _dots_shell_prompt
    _DOTS_SHELL_PROMPT_READY=1
  fi
fi
true
