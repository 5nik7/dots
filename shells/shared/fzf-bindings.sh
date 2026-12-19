# shellcheck shell=bash disable=SC1090,SC1091
# Run after Atuin and Television so FZF keeps Ctrl-R in both shells.
# Zsh loads fzf-tab after these bindings. Failed generators can retry.
if [[ -n ${ZSH_VERSION:-} ]]; then
  if [[ -z ${_DOTS_FZF_READY:-} ]]; then
    if [[ -r "$HOME/.fzf.zsh" ]]; then
      source "$HOME/.fzf.zsh" && _DOTS_FZF_READY=1
    elif [[ -n ${commands[fzf]:-} ]]; then
      if _dots_fzf_init=$(fzf --zsh) && [[ -n $_dots_fzf_init ]] &&
          source /dev/stdin <<< "$_dots_fzf_init"; then
        _DOTS_FZF_READY=1
      fi
      unset _dots_fzf_init
    fi
  fi
elif [[ -z ${_DOTS_BASH_FZF_READY:-} ]]; then
  if [[ -r $HOME/.fzf.bash ]]; then
    source "$HOME/.fzf.bash" && _DOTS_BASH_FZF_READY=1
  elif _dots_bash_generated fzf --bash; then
    eval "$REPLY" && _DOTS_BASH_FZF_READY=1
  fi
fi
