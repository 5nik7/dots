# Explicit interactive selection. All preview/review paths remain read-only.
dt_switcher() (
  [[ -t 0 && -t 1 ]] || {
    dt_error 'theme switcher needs terminal input and output; use dots theme list and dots theme set ID'
    return 1
  }
  # Captured selector results must not capture the visible interface.
  exec 3>&1
  trap 'exit 130' INT
  source "$DT_LIB/../interactive.bash"
  local catalog id candidate backend review_backend action preview status preview_color
  local view mode_file preview_icons header
  local -a ids=() flags=()
  catalog=$(dt_theme_ids | LC_ALL=C sort) || return 1
  [[ $catalog ]] || { dt_error 'no themes available; use dots theme list'; return 1; }
  while IFS= read -r id; do ids+=("$id"); done <<< "$catalog"
  dots::interactive_backend; backend=$REPLY; review_backend=$REPLY
  # FZF supports a live palette pane; keep the shared backend for review actions.
  if [[ ${TERM:-dumb} != dumb ]] && command -v fzf >/dev/null 2>&1; then
    backend=fzf
    mode_file=$(mktemp "${TMPDIR:-/tmp}/dots-theme-view.XXXXXXXX") || return 1
    trap 'rm -f -- "$mode_file"' EXIT
    export DOTS_THEME_VIEW_FILE=$mode_file
  fi
  while :; do
    # The FZF child shell expands the bindings and preview command on each keypress.
    # shellcheck disable=SC2016
    case $backend in
      gum) dots::gum_pick filter 'Select a theme to preview' '' "${ids[@]}" || return; id=$REPLY ;;
      fzf)
        dots::style 3
        printf 'colors 0\n' > "$mode_file" || return 1
        flags=(--no-multi --prompt='Theme: ' --bind='esc:abort,ctrl-c:abort'
          --no-height --layout=reverse --margin=0 --padding=0
          '--preview-window=right,60%,nohidden,noinfo,border-none' --bind=resize:refresh-preview
          '--bind=alt-c:execute-silent[read -r v step < "$DOTS_THEME_VIEW_FILE"; if test "$v" = colors; then v=styles; elif test "$v" = styles; then v=syntax; else v=colors; fi; echo "$v $step" > "$DOTS_THEME_VIEW_FILE"]+refresh-preview')
        preview_color=always
        if [[ ! $DOTS_UI_RESET ]]; then
          flags+=(--color=bw); preview_color=never
        else
          # Read the published colors as data; never source arbitrary shell code.
          source "$DT_LIB/app-env.bash"
          dt_generation || return
          if [[ $DT_GENERATION ]]; then
            dt_fzf_colors "$DT_STATE/generations/$DT_GENERATION" || return
            [[ ! $REPLY ]] || flags+=(--color="$REPLY")
          fi
        fi
        header=$'Alt-C views\nEnter review\nEsc cancel'
        if [[ $DOTS_UI_INFO == '[i]' ]]; then
          preview_icons=never
          flags+=(--no-unicode)
        else
          preview_icons=always
          header=$'Alt-B blocks\n'"$header"
          flags+=('--bind=alt-b:execute-silent[read -r v step < "$DOTS_THEME_VIEW_FILE"; echo "colors $((step + 1))" > "$DOTS_THEME_VIEW_FILE"]+refresh-preview')
        fi
        flags+=(--header="$header")
        printf -v preview 'read -r v step < "$DOTS_THEME_VIEW_FILE"; set --; if [[ $v == styles || $v == syntax ]]; then set -- "--$v"; fi; _DOTS_THEME_BLOCK_STEP=$step %q --color=%s --icons=%s theme show {} "$@"' "${DT_LIB%/lib/dots/themes}/bin/dots" "$preview_color" "$preview_icons"
        if id=$(printf '%s\n' "${ids[@]}" | SHELL=$BASH FZF_DEFAULT_OPTS='' FZF_DEFAULT_OPTS_FILE='' dots::interactive_run fzf "${flags[@]}" --preview="$preview"); then
          [[ $id ]] || return 130
        else
          status=$?
          ((status == 130)) && return 130
          dt_error 'theme selector failed; no theme was applied'; return 1
        fi ;;
      plain) dots::numbered_pick 'Select a theme to preview' '' "${ids[@]}" || return; id=$REPLY ;;
    esac
    candidate=''
    for action in "${ids[@]}"; do [[ $id != "$action" ]] || candidate=$id; done
    [[ $candidate ]] || { dt_error 'selector returned an unknown theme; no theme was applied'; return 1; }
    view=colors
    if [[ $backend == fzf ]]; then read -r view _ < "$mode_file" || return 1; fi
    while :; do
      dt_report "$view" '' '' '' 0 "$candidate" || return 1
      dots::info 'Preview only. Choose Apply to publish this theme.'
      if [[ $review_backend == gum ]]; then
        dots::gum_pick choose 'Theme action' Back Back Apply Cancel Colors Styles Syntax || return
      else
        dots::numbered_pick 'Theme action' 1 Back Apply Cancel Colors Styles Syntax || return
      fi
      case $REPLY in
        Colors|Styles|Syntax) view=${REPLY,,} ;;
        Back) break ;;
        Cancel) dots::info 'Cancelled. No theme was applied.'; return 0 ;;
        Apply) dt_command set "$candidate"; return $? ;;
        *) dt_error 'selector returned an unknown action. No theme was applied.'; return 1 ;;
      esac
    done
  done
)
