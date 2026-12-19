# Establish native providers before plugins and the single compinit.
typeset -gU fpath
[[ -z ${ZSHCOMP:-} ]] || fpath=("$ZSHCOMP" $fpath)
if [[ ${DOTS_PLATFORM:-} == termux ]]; then
  # Termux's prefix is not a Unix /usr assumption.
  [[ -d "${TERMUX__PREFIX:-$PREFIX}/share/zsh/site-functions" ]] &&
    fpath=("${TERMUX__PREFIX:-$PREFIX}/share/zsh/site-functions" $fpath)
  # Registered before the single compinit; installation creates the directory.
  if [[ -o interactive && -d $DOTS/profiles/termux ]]; then
    fpath=("$DOTS/profiles/termux/shells/zsh/completions" $fpath)
  fi
fi

zstyle ':completion:*:git-checkout:*' sort false
zstyle ':completion:*:descriptions' format '%d'
# Resolve at completion time: theme refresh replaces LS_COLORS after startup.
zstyle -e ':completion:*' list-colors 'reply=("${(@s.:.)LS_COLORS}")'
zstyle ':completion:*' menu no
zstyle ':fzf-tab:*' use-fzf-default-opts yes
zstyle ':fzf-tab:*' switch-group '<' '>'
source "$DOTS/lib/dots/completion/styles.zsh"

# fzf-tab supplies the original word, its description/group and real path.
# Candidate text travels in quoted arguments and cannot become shell syntax.
zstyle ':fzf-tab:complete:*:*' fzf-preview '"$DOTS/scripts/_dots-fzf-preview" --completion "$word" "${realpath:-}" "${desc:-}" "${group:-}"'

if [[ ${DOTS_PLATFORM:-} == termux ]]; then
  # fzf-tab normally accepts the current match on slash. Let users search
  # for akgur/NAME literally and retain any configured continuous trigger.
  zstyle -e ':fzf-tab:complete:(akg|pkgs):*' continuous-trigger '
    zstyle -a ":fzf-tab:complete:__dots_preview_fallback__:" continuous-trigger reply ||
      { _dots_completion_owned_context && reply=(alt-/) }'
  # Keep the inherited Ctrl-X binding, window, frontend and colors. Pass only
  # literal operands to the offline reader, never a command to be evaluated.
  zstyle -e ':fzf-tab:complete:akg:*' fzf-preview '
    if [[ ${_comps[akg]:-} == _dots ]]; then
      reply=("python3 -B \"\$DOTS/lib/dots/akg_completion.py\" preview \"\$word\" \"\${(@Q)words[2,-2]}\"")
    else zstyle -s ":fzf-tab:complete:__dots_preview_fallback__:" fzf-preview reply
    fi'
fi

# Only a displayed FZF-tab menu allocates preview storage. Ordinary completion
# and shell startup never invoke Anodize's engine. Dynamic scope carries words.
_dots_theme_preview_fzf() {
  local preview_dir
  preview_dir=$(command mktemp -d "${TMPDIR:-/tmp}/dots-completion.XXXXXXXX") || return 1
  local -x DOTS_COMPLETION_PREVIEW_DIR=$preview_dir
  local -x DOTS_COLOR=${DOTS_COLOR:-auto}
  if [[ $DOTS_COLOR == auto ]]; then
    [[ -z ${NO_COLOR:-} && ${TERM:-dumb} != dumb ]] && DOTS_COLOR=always || DOTS_COLOR=never
  fi
  {
    command fzf "$@"
  } always {
    command rm -rf -- "$preview_dir"
  }
}
for _dots_preview_command in anodize patina theme; do
  zstyle ":fzf-tab:complete:${_dots_preview_command}:*" fzf-command _dots_theme_preview_fzf
  zstyle ":fzf-tab:complete:${_dots_preview_command}:*" fzf-min-height 20
  zstyle ":fzf-tab:complete:${_dots_preview_command}:*" fzf-flags --preview-window=down,70%
  zstyle ":fzf-tab:complete:${_dots_preview_command}:*" fzf-preview '
    python3 -B "$DOTS/plugins/anodize/completion_preview.py" "$DOTS_COMPLETION_PREVIEW_DIR" "$word" "${(@Q)words}"
    if (( $? == 3 )); then
      "$DOTS/scripts/_dots-fzf-preview" --completion "$word" "${realpath:-}" "${desc:-}" "${group:-}"
    fi'
done
unset _dots_preview_command

# The generic Dots completion function also serves files, Git and other routes.
# Keep their existing preview flags and backend; specialize only theme routes.
_dots_theme_completion_context() {
  local -a preview_words=("${(@Q)words}")
  shift preview_words
  while [[ ${preview_words[1]:-} == (--color=*|--icons=*) ]]; do shift preview_words; done
  [[ ${preview_words[1]:-} == (anodize|patina|theme|themes) ]]
}
_dots_config_completion_context() {
  local -a config_words=("${(@Q)words}")
  shift config_words
  while [[ ${config_words[1]:-} == (--color=*|--icons=*) ]]; do shift config_words; done
  [[ ${config_words[1]:-} == config ]]
}
_dots_config_branch_completion_context() {
  local -a config_words=("${(@Q)words[2,CURRENT-1]}")
  local token expecting=0
  while [[ ${config_words[1]:-} == (--color=*|--icons=*) ]]; do shift config_words; done
  [[ ${config_words[1]:-} == config && ${config_words[2]:-} == (get|set|unset|explain) ]] || return 1
  shift 2 config_words
  for token in "${config_words[@]}"; do
    if (( expecting )); then expecting=0
    elif [[ $token == (--profile|--app) ]]; then expecting=1
    elif [[ $token != --* ]]; then return 1
    fi
  done
  (( ! expecting )) && [[ ${PREFIX:-${words[CURRENT]:-}} == (*.|*\[) ]]
}
# FZF's ** suffix is consumed before selection. Config's .. similarly scopes
# branch candidates; suppress fzf-tab's common-prefix/input query for this case.
zstyle -e ':fzf-tab:complete:dots:*' query-string '
  if _dots_config_branch_completion_context; then reply=()
  else zstyle -a ":fzf-tab:complete:__dots_preview_fallback__:" query-string reply || reply=(prefix input first)
  fi'
zstyle -e ':fzf-tab:complete:dots:*' fzf-command '
  if _dots_theme_completion_context; then reply=(_dots_theme_preview_fzf)
  else
    zstyle -s ":fzf-tab:complete:__dots_preview_fallback__:" fzf-command reply || reply=(fzf)
  fi'
zstyle -e ':fzf-tab:complete:dots:*' fzf-flags '
  if _dots_config_completion_context; then reply=(--preview-window=down,35%)
  elif _dots_theme_completion_context; then reply=(--preview-window=down,70%)
  else zstyle -a ":fzf-tab:complete:__dots_preview_fallback__:" fzf-flags reply
  fi'
zstyle -e ':fzf-tab:complete:dots:*' fzf-min-height '
  if _dots_theme_completion_context; then reply=(20)
  else
    zstyle -s ":fzf-tab:complete:__dots_preview_fallback__:" fzf-min-height reply || reply=(0)
  fi'
zstyle -e ':fzf-tab:complete:dots:*' fzf-preview '
  if _dots_config_completion_context; then
    reply=("python3 -B \"\$DOTS/lib/dots/config_completion.py\" preview \"\$word\"")
  elif _dots_theme_completion_context; then
    zstyle -s ":fzf-tab:complete:anodize:" fzf-preview reply
  else zstyle -s ":fzf-tab:complete:__dots_preview_fallback__:" fzf-preview reply
  fi'
