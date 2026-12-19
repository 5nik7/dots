# Interactive entry point: explicit order, immediate readiness, one compinit.
[[ -n ${ZSH_DEBUGRC+1} ]] && zmodload zsh/zprof
export ZSH="$DOTS/shells/zsh" ZSHCOMP="$DOTS/shells/zsh/completions"
typeset -gA zsh
zsh[root]=$ZSH
zsh[completions]=$ZSHCOMP
zsh[aliases]=$DOTS/shells/shared/aliases.sh
source "$DOTS/shells/shared/session.sh"
zsh[local]="$HOME/.zshrc.local"
if (( ${+zsh[profile_local]} )); then
  # Older early hooks could select a different file, or explicitly disable it.
  _dots_profile_locals=("profile-$DOTS_PLATFORM:${zsh[profile_local]}")
else
  for _dots_entry in "${_dots_profile_locals[@]}"; do
    [[ ! -r ${_dots_entry#*:} ]] || zsh[profile_local]=${_dots_entry#*:}
  done
  unset _dots_entry
fi
_dots_hook_source "$DOTS/secrets/secrets.env" private-env 1
for module in "${DOTS_ZSH_EXTRA_ENV[@]}"; do
  _dots_hook_source "$module" private-extra 1
done

source "$DOTS/lib/dots/shell/cache.zsh"
autoload -Uz colors
colors
export CLICOLOR=1

source "$DOTS/shells/shared/functions.sh"
source "$ZSH/options.zsh"
source "$ZSH/keys.zsh"
source "$DOTS/shells/shared/fzf.sh"
source "$DOTS/lib/dots/shell/integration.bash"
source "$ZSH/completions.zsh"
source "$ZSH/plugins.zsh"
_dots_completion_plugins
source "$DOTS/lib/dots/shell/completion.zsh"
_dots_shell_prompt
_dots_hook_snapshot
source "$DOTS/lib/dots/shell/tools.zsh"
_dots_hook_record tools
source "$DOTS/shells/shared/aliases.sh"
source "$DOTS/lib/dots/shell/profile-local.bash"
source "$DOTS/shells/shared/fzf-bindings.sh"
_dots_widget_plugins
_dots_zsh_keys_finish
_dots_plugins_arm

[[ -n ${ZSH_DEBUGRC+1} ]] && zprof
source "$DOTS/shells/shared/tmux-workspaces.sh"
# Do not propagate an optional tool's absence as the startup status.
true
