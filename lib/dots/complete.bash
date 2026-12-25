# Completion returns data, never shell code or extension output.
# shellcheck source-path=SCRIPTDIR
source "$DOTS_LIB_DIR/catalog.bash"

dots_candidate() {
  local value=$1 description=${2:-} role=${3:-${DOTS_CANDIDATE_TYPE:-candidate}}
  [[ $value == "$DOTS_CURRENT"* ]] || return 0
  if [[ ${DOTS_DISPLAY_TYPES:-0} == 1 && -n $value ]]; then
    # Some static grammars repeat child commands as first-argument choices.
    # Preserve the literal records, but keep their known command identity.
    if [[ $role == command ]]; then DOTS_COMPLETION_COMMANDS[$value]=1
    elif [[ $role == value && ${DOTS_COMPLETION_COMMANDS[$value]:-} ]]; then role=command
    fi
  fi
  local record="candidate"$'\t'"$value"$'\t'"$description"
  [[ ${DOTS_DISPLAY_TYPES:-0} != 1 ]] || record+=$'\t'"$role"
  DOTS_SUGGESTIONS+=("$record")
}
dots_value_candidates() {
  local type=$1 lead=${2:-} value
  local DOTS_CANDIDATE_TYPE=value
  local -a values=()
  case $type in
    wiki-page|wiki-section)
      local output
      output=$(python3 -B "$DOTS_LIB_DIR/wiki.py" __names "$type" 2>/dev/null) || return 0
      while IFS= read -r value; do [[ ! $value ]] || dots_candidate "$lead$value"; done <<< "$output"
      ;;
    wiki-heading)
      local output description
      local -a args=(__names wiki-heading "${DOTS_POSITIONALS[0]:-}")
      [[ ! ${DOTS_OPTION_VALUES[--source]:-} ]] || args+=(--source)
      output=$(python3 -B "$DOTS_LIB_DIR/wiki.py" "${args[@]}" 2>/dev/null) || return 0
      while IFS=$'\t' read -r value description; do
        [[ ! $value ]] || dots_candidate "$value" "$description"
      done <<< "$output"
      ;;
    profile-id|profile-import|profile-name|profile-local)
      [[ $type != profile-import ]] || dots_candidate "${lead}defaults"
      local output
      output=$(python3 -B "$DOTS_LIB_DIR/profiles.py" __names "$type" 2>/dev/null) || return 0
      while IFS= read -r value; do [[ ! $value ]] || dots_candidate "$lead$value"; done <<< "$output"
      ;;
    config-value|config-key|config-list-filter|config-list-app)
      local output record description kind=key
      if [[ $type == config-list-* ]]; then
        output=$(python3 -B "$DOTS_LIB_DIR/config_completion.py" "$type" "${DOTS_CURRENT#"$lead"}" \
          "${DOTS_OPTION_VALUES[--profile]:-}" "${DOTS_OPTION_VALUES[--defaults]:-}" \
          "${DOTS_OPTION_VALUES[--app]:-}" "${DOTS_POSITIONALS[@]}" 2>/dev/null) || return 0
      else
        [[ $type != config-value ]] || kind=value
        output=$(python3 -B "$DOTS_LIB_DIR/config_completion.py" "$kind" "${DOTS_POSITIONALS[0]:-}" "$DOTS_CURRENT" "${DOTS_OPTION_VALUES[--profile]:-}" 2>/dev/null) || return 0
      fi
      while IFS=$'\t' read -r record value description; do
        if [[ $record == candidate ]]; then
          record="candidate"$'\t'"$lead$value"$'\t'"$description"
          [[ ${DOTS_DISPLAY_TYPES:-0} != 1 ]] || record+=$'\t'value
          DOTS_SUGGESTIONS+=("$record")
        fi
      done <<< "$output"
      ;;
    dots-setting)
      local output
      output=$(python3 -B "$DOTS_LIB_DIR/environment.py" __names 2>/dev/null) || return 0
      while IFS= read -r value; do [[ ! $value ]] || dots_candidate "$value"; done <<< "$output"
      ;;
    theme-file|theme-app)
      local output operation=__files
      [[ $type != theme-app ]] || operation=__apps
      output=$(python3 -B "$DOTS_LIB_DIR/themes/inspection.py" "$operation" 2>/dev/null) || return 0
      while IFS= read -r value; do [[ ! $value ]] || dots_candidate "$lead$value"; done <<< "$output"
      ;;
    theme-plugin)
      local output
      output=$(python3 -B "$DOTS_LIB_DIR/themes/plugins.py" __names 2>/dev/null) || return 0
      while IFS= read -r value; do [[ ! $value ]] || dots_candidate "$lead$value"; done <<< "$output"
      ;;
    anodize-theme|anodize-user-theme)
      local path name root=${DOTHEMES:-${THEMES:-$DOTS/themes}}
      local -a authored_roots=("${XDG_CONFIG_HOME:-$HOME/.config}/dots/themes")
      [[ $type != anodize-theme || $root == "${authored_roots[0]}" ]] || authored_roots+=("$root")
      for root in "${authored_roots[@]}"; do
        for path in "$root/"*/anodize.json; do
          [[ -f $path && ! -L $path ]] || continue
          name=${path%/anodize.json}; dots_candidate "$lead${name##*/}"
        done
      done
      ;;
    theme-id)
      local DT_ROOT=${DOTHEMES:-${THEMES:-$DOTS/themes}} DT_USER_THEMES=${XDG_CONFIG_HOME:-$HOME/.config}/dots/themes name
      # Literal hints need only discovery, not palette loading or validation.
      # shellcheck source=themes/discovery.bash
      source "$DOTS_LIB_DIR/themes/discovery.bash"
      dt_discover_ids theme-id completion || return
      for name in "${DT_DISCOVERY_IDS[@]}"; do dots_candidate "$lead$name"; done
      ;;
    git-submodule)
      local output base=${DOTS_OPTION_VALUES[--directory]:-${DOTS_OPTION_VALUES[-C]:-$DOTS}}
      output=$(python3 -B "$DOTS_LIB_DIR/git/inspection.py" _complete -C "$base" 2>/dev/null) || return 0
      while IFS= read -r value; do [[ ! $value ]] || dots_candidate "$lead$value"; done <<< "$output"
      ;;
    file-resource|file-resource-or-path|file-repository|file-app|file-category)
      if [[ $type == file-resource-or-path ]]; then
        local supplied=0
        [[ ! ${DOTS_OPTION_VALUES[--source]:-} && ! ${DOTS_OPTION_VALUES[-s]:-} ]] || supplied=1
        [[ ! ${DOTS_OPTION_VALUES[--target]:-} && ! ${DOTS_OPTION_VALUES[-t]:-} ]] || (( ++supplied ))
        if (( supplied )) || [[ ! ${DOTS_POSITIONALS[0]:-} =~ ^[a-z][a-z0-9_-]*:[a-z][a-z0-9_-]*$ ]]; then
          (( supplied + ${#DOTS_POSITIONALS[@]} >= 2 )) || dots_value_candidates file "$lead"
          (( ! supplied && ! ${#DOTS_POSITIONALS[@]} )) || return 0
        fi
      fi
      local output inactive=${DOTS_OPTION_VALUES[--all-platforms]:-0}
      [[ ${DOTS_ROUTE:-} != 'files sources' ]] || inactive=1
      output=$(python3 -B "$DOTS_LIB_DIR/files/catalog.py" __complete "$type" "${DOTS_OPTION_VALUES[--platform]:-}" "$inactive" "${DOTS_OPTION_VALUES[--repo]:-}" 2>/dev/null) || return 0
      while IFS= read -r value; do [[ ! $value ]] || dots_candidate "$lead$value"; done <<< "$output"
      ;;
    file-color-key)
      local output
      output=$(python3 -B "$DOTS_LIB_DIR/themes/file-colors.py" _complete "${DOTS_POSITIONALS[@]}" 2>/dev/null) || return 0
      while IFS= read -r value; do [[ ! $value ]] || dots_candidate "$lead$value"; done <<< "$output"
      ;;
    theme-color)
      local DT_LIB=$DOTS_LIB_DIR/themes name id=${DOTS_OPTION_VALUES[--theme]:-}
      source "$DT_LIB/core.bash"
      if [[ ! $id ]]; then
        dt_current_id 2>/dev/null || return 0
        id=$REPLY
      fi
      dt_find_theme "$id" 2>/dev/null || return 0
      if [[ ${DOTS_OPTION_VALUES[--native]:-} ]]; then dt_load_native "$id" 2>/dev/null || return 0
      else dt_load "$id" 2>/dev/null || return 0; fi
      local -A names=()
      for name in "${DT_NAMES[@]}"; do names[$name]=1; done
      if [[ ! ${DOTS_OPTION_VALUES[--native]:-} ]]; then
        for name in "${!DT_SEMANTIC[@]}"; do names[$name]=1; done
      fi
      while IFS= read -r name; do [[ ! $name ]] || dots_candidate "$lead$name"; done < <(printf '%s\n' "${!names[@]}" | LC_ALL=C sort)
      ;;
    theme|flavor|palette-color|color-format)
      local DT_LIB=$DOTS_LIB_DIR/themes name theme_name='' flavor_name=''
      # shellcheck source=themes/core.bash
      source "$DT_LIB/core.bash"
      # Positional data is collected by the completion parser, never evaluated.
      theme_name=${DOTS_POSITIONALS[0]:-} flavor_name=${DOTS_POSITIONALS[1]:-}
      case $type in
        theme)
          dt_discover_ids families || return
          for name in "${DT_DISCOVERY_IDS[@]}"; do dots_candidate "$lead$name"; done ;;
        flavor)
          dt_discover_ids flavors "$theme_name" || return
          for name in "${DT_DISCOVERY_IDS[@]}"; do dots_candidate "$lead$name"; done ;;
        palette-color)
          dt_load "$theme_name" "$flavor_name" 2>/dev/null || return 0
          for name in "${DT_NAMES[@]}"; do dots_candidate "$lead$name"; done ;;
        color-format) for name in "${DT_FORMATS[@]}"; do dots_candidate "$lead$name"; done ;;
      esac ;;
    choice:*|list:*)
      if [[ $type == list:* && $DOTS_CURRENT == *,* ]]; then
        lead=${DOTS_CURRENT%,*},
      fi
      IFS=, read -r -a values <<< "${type#*:}"
      for value in "${values[@]}"; do dots_candidate "$lead$value"; done ;;
    file|directory) DOTS_SUGGESTIONS+=("$type"$'\t'"$lead"$'\t') ;;
  esac
}
dots_find_option() {
  local wanted=$1 row long short description
  DOTS_OPTION_TYPE=''
  for row in "${DOTS_META_OPTIONS[@]}"; do
    IFS='|' read -r long short DOTS_OPTION_TYPE description <<< "$row"
    [[ $wanted == "$long" || ( -n $short && $wanted == "$short" ) ]] && return 0
  done
  DOTS_OPTION_TYPE=''
  return 1
}
dots_completion_children() {
  local prefix=$1 stem suffix next description
  local DOTS_CANDIDATE_TYPE=command
  local -A seen=()
  # Complete only route-like current words, and inspect only matching filenames.
  # A flag or path prefix should not cause an unrelated full catalog scan.
  [[ $DOTS_CURRENT =~ ^[a-z0-9]*$ ]] || return 0
  dots_catalog_load "${prefix:+$prefix-}$DOTS_CURRENT" || return
  for stem in "${DOTS_CATALOG[@]}"; do
    [[ ${DOTS_CATALOG_HIDDEN[$stem]} == true ]] && continue
    suffix=${stem#"${prefix:+$prefix-}"}; next=${suffix%%-*}
    [[ ${seen[$next]:-} ]] && continue
    seen[$next]=1
    description=${DOTS_CATALOG_SUMMARY[$stem]}
    [[ $suffix == "$next" ]] || description="Browse $next commands"
    dots_candidate "$next" "$description"
  done
}

dots_complete() {
  local shell=${1:-} cursor=${2:-}
  local DOTS_DISPLAY_TYPES=0 DOTS_CANDIDATE_TYPE=option akg_output=records weather_icons=''
  local -x _DOTS_FZF_BOOKMARK_ICONS=0 _DOTS_COMPLETION_TODO_ROWS=''
  # Private opt-in semantic metadata. Legacy invocations remain byte-identical.
  if [[ $shell == zsh && ${3:-} == --display-types ]]; then
    DOTS_DISPLAY_TYPES=1
    shift 3
    if [[ ${1:-} == --bookmark-icons ]]; then
      _DOTS_FZF_BOOKMARK_ICONS=1
      shift
    elif [[ ${1:-} == --akg-groups ]]; then
      akg_output=groups
      shift
    elif [[ ${1:-} == --todo-goals || ${1:-} == --todo-goals-plain ]]; then
      _DOTS_COMPLETION_TODO_ROWS=plain
      [[ $1 != --todo-goals ]] || _DOTS_COMPLETION_TODO_ROWS=icons
      shift
    elif [[ ${1:-} == --weather-icons || ${1:-} == --weather-icons-plain ]]; then
      weather_icons=$1
      shift
    fi
    set -- "$shell" "$cursor" "$@"
  fi
  [[ $shell == bash || $shell == zsh || $shell == fish || $shell == nu || $shell == xonsh ]] || return 2
  [[ $cursor =~ ^[0-9]+$ && ${3:-} == -- ]] || return 2
  shift 3
  local -x _DOTS_COMPLETION_DISPLAY_TYPES=$DOTS_DISPLAY_TYPES
  # shellcheck disable=SC2034
  local -a DOTS_POSITIONALS=() words=("$@") DOTS_SUGGESTIONS=() DOTS_EXTRA_ROOTS=() DOTS_ROOTS=()
  local -A DOTS_OPTION_VALUES=() DOTS_COMPLETION_COMMANDS=()
  (( cursor >= 1 && cursor < ${#words[@]} )) || return 2
  # Standalone wrappers share this same completion protocol.
  local command_name=${words[0]##*/}
  case $command_name in
    wttr)
      words=(dots wttr "${words[@]:1}")
      (( ++cursor ))
      command_name=dots ;;
    akg)
      python3 -B "$DOTS_LIB_DIR/akg_completion.py" "$akg_output" "${words[@]:1:cursor}"
      return ;;
    whch|pth|path)
      [[ $command_name != path || $shell != fish && $shell != nu ]] || return 0
      local debug_view=path
      [[ $command_name != whch ]] || debug_view=whch
      python3 -B "$DOTS_LIB_DIR/debug/completion.py" "$debug_view" "${words[@]:1:cursor}"
      return ;;
    termux-title)
      words=(dots termux title "${words[@]:1}")
      ((cursor+=2))
      command_name=dots ;;
    dots-debug-command|dots-debug-path)
      words=(dots debug "${command_name#dots-debug-}" "${words[@]:1}")
      ((cursor+=2))
      command_name=dots ;;
    spinner|run_with_spinner|progbar|progress_bar|run_with_progbar|run_with_progress_bar)
      python3 -B "$DOTS_LIB_DIR/progress_completion.py" "$command_name" "${words[@]:1:cursor}"
      return ;;
    codex-usage|linked|lnkd|cpwd|pathout|dirout|isdir|isfile|fzcmd|fzenv|fzfd|fzfig|fzg|fzopt|fzpyfig|fzrg|fzrg3|cht|httpGet|www)
      local -a utility_completion=()
      [[ $DOTS_DISPLAY_TYPES != 1 ]] || utility_completion+=(--display-types)
      python3 -B "$DOTS_LIB_DIR/utility_completion.py" "${utility_completion[@]}" "$command_name" "${words[@]:1:cursor}"
      return ;;
  esac
  if [[ $command_name == gup ]]; then
    # gup intentionally exposes only this bounded subset of core publish.
    # Reuse its descriptions and value context without suggesting wider scope.
    local -a publish_completion=("$shell" "$((cursor+2))")
    [[ $DOTS_DISPLAY_TYPES != 1 ]] || publish_completion+=(--display-types)
    publish_completion+=(-- dots git publish "${words[@]:1}")
    local record kind value rest
    while IFS= read -r record; do
      IFS=$'\t' read -r kind value rest <<< "$record"
      [[ $kind == candidate ]] || continue
      case $value in --all|--yes|--dry-run|--message|-m|--help|-h) printf '%s\n' "$record" ;; esac
    done < <(dots_complete "${publish_completion[@]}")
    return
  fi
  if [[ $command_name == bak || $command_name == dots-bak ]]; then
    python3 -B "$DOTS_LIB_DIR/bak_completion.py" "$shell" "${words[@]:1:cursor}"
    return
  fi
  if [[ $command_name == nf ]]; then
    python3 -B "$DOTS_LIB_DIR/fonts/completion.py" icons "${words[@]:1:cursor}"
    return
  fi
  if [[ $command_name == fonts ]]; then
    python3 -B "$DOTS_LIB_DIR/fonts/completion.py" "${words[@]:1:cursor}"
    return
  fi
  if [[ $command_name == todo ]]; then
    python3 -B "$DOTS_LIB_DIR/todo_completion.py" standalone "${words[@]:1:cursor}"
    return
  fi
  local todo_index=1
  while (( todo_index < cursor )); do
    case ${words[todo_index]} in --color=*|--icons=*|-r|--raw) (( ++todo_index )) ;; *) break ;; esac
  done
  if [[ $command_name == dots && ${words[todo_index]} == wttr ]]; then
    local weather_index=$((todo_index+1))
    while (( weather_index < cursor )); do
      case ${words[weather_index]} in
        --color=*|--icons=*) (( ++weather_index )) ;;
        --color|--icons) (( weather_index+=2 )) ;;
        *) break ;;
      esac
    done
    # After a literal --config PATH, resume normal report option completion.
    if (( weather_index < cursor )); then
      local action=${words[weather_index]} next=${words[weather_index+1]%%=*}
      if [[ $action == config || $action == set || ( $action == --config &&
            ( weather_index+1 -eq cursor || $next == @(list|ls|--list|get|set|--json|-j|--color|--icons|--help|-h|--dry-run|--json-value) ) ) ]]; then
        local -a weather_flags=()
        [[ $DOTS_DISPLAY_TYPES != 1 ]] || weather_flags+=(--display-types)
        [[ -z $weather_icons ]] || weather_flags+=("$weather_icons")
        python3 -B "$DOTS_LIB_DIR/wttr/config_complete.py" "${weather_flags[@]}" -- "${words[@]:weather_index:cursor-weather_index+1}"
        return
      fi
    fi
  fi
  if [[ $command_name == dots && ${words[todo_index]} == www && $todo_index -lt $cursor ]]; then
    python3 -B "$DOTS_LIB_DIR/www_completion.py" "${words[@]:todo_index+1:cursor-todo_index}"
    return
  fi
  if [[ $command_name == dots && ${words[todo_index]} == cleanup && $todo_index -lt $cursor ]]; then
    python3 -B "$DOTS_LIB_DIR/cleanup_commands.py" "${words[@]:todo_index+1:cursor-todo_index}"
    return
  fi
  if [[ $command_name == dots && ${words[todo_index]} == clipboard && $todo_index -lt $cursor ]]; then
    python3 -B "$DOTS_LIB_DIR/clipboard_commands.py" "${words[@]:todo_index+1:cursor-todo_index}"
    return
  fi
  if [[ $command_name == dots && ${words[todo_index]} == bak && $todo_index -lt $cursor ]]; then
    python3 -B "$DOTS_LIB_DIR/bak_completion.py" "$shell" "${words[@]:todo_index+1:cursor-todo_index}"
    return
  fi
  if [[ $command_name == dots && ${words[todo_index]} == fonts && $todo_index -lt $cursor ]]; then
    python3 -B "$DOTS_LIB_DIR/fonts/completion.py" "${words[@]:todo_index+1:cursor-todo_index}"
    return
  fi
  if [[ $command_name == dots && ${words[todo_index]} == todo && $todo_index -lt $cursor ]]; then
    python3 -B "$DOTS_LIB_DIR/todo_completion.py" dots "${words[@]:todo_index+1:cursor-todo_index}"
    return
  fi
  if [[ $command_name == theme ]]; then
    words=(dots theme "${words[@]:1}"); ((cursor+=1))
  elif [[ $command_name != dots ]]; then
    local family_target=$command_name alias_name target_name extra mapping=${XDG_STATE_HOME:-$HOME/.local/state}/dots/themes/commands/current/map.tsv
    if [[ -f $mapping && ! -L $mapping ]]; then
      family_target=''
      while IFS=$'\t' read -r alias_name target_name extra; do
        if [[ $alias_name == "$command_name" && $target_name =~ ^[a-z][a-z0-9_]*(-[a-z0-9_]+)*$ && ! $extra ]]; then
          family_target=$target_name; break
        fi
      done < "$mapping"
      [[ $family_target ]] || return 0
    fi
    words=(dots theme "$family_target" "${words[@]:1}"); ((cursor+=2))
  fi
  local DOTS_CURRENT=${words[cursor]} index=1 token prefix='' help=0 resolved start
  local expected='' expected_option='' positional=1 options=1 long short type description row position lead=''
  # Only words before the cursor affect context; words after it are ignored.
  while (( index < cursor )); do
    token=${words[index]}
    case $token in
      --command-dir)
        (( ++index ))
        if (( index == cursor )); then
          dots_value_candidates directory; printf '%s\n' "${DOTS_SUGGESTIONS[@]}"; return
        fi
        [[ ${words[index]} == /* && -d ${words[index]} ]] || return 1
        DOTS_EXTRA_ROOTS+=("${words[index]}") ;;
      --color=*|--icons=*|-r|--raw) ;;
      *) break ;;
    esac
    (( ++index ))
  done
  dots_roots
  if (( index+1 < cursor )) && [[ ${words[index]} == git && ${words[index+1]} == it ]]; then
    python3 -B "$DOTS_LIB_DIR/bundled_apps.py" git-it "${words[@]:index+2:cursor-index-1}"
    return
  fi
  if (( index < cursor )) && [[ ${words[index]} == blastoff || ${words[index]} == pkgs ]]; then
    python3 -B "$DOTS_LIB_DIR/bundled_apps.py" "${words[@]:index:cursor-index+1}"
    return
  fi
  if (( index == cursor )); then
    if [[ $DOTS_CURRENT == --color=* || $DOTS_CURRENT == --icons=* ]]; then
      if [[ $DOTS_CURRENT == --color=* ]]; then dots_value_candidates choice:auto,always,never,none "${DOTS_CURRENT%%=*}="
      else dots_value_candidates choice:auto,always,never "${DOTS_CURRENT%%=*}="; fi
    else
      for row in "${DOTS_GLOBAL_OPTIONS[@]}"; do
        IFS='|' read -r long short type description <<< "$row"
        [[ $type != choice:* ]] || long+='='
        dots_candidate "$long" "$description"
        [[ -z $short ]] || dots_candidate "$short" "$description"
      done
      for token in "${DOTS_BUILTIN_NAMES[@]}"; do dots_candidate "$token" "${DOTS_BUILTIN_SUMMARY[$token]}" command; done
      dots_completion_children '' || return
    fi
  else
    # Anodize accepts its presentation options before the action as well as
    # on leaves. Remove only complete, valid prefix options for route lookup;
    # an option being completed still uses static metadata below.
    if [[ ${words[index]} == anodize ]]; then
      local prefix_end=$((index+1)) prefix_count=0 prefix_value prefix_flag
      while (( prefix_end < cursor )); do
        token=${words[prefix_end]}
        prefix_flag=${token%%=*}
        if [[ $prefix_flag == --interactive ]]; then
          words=("${words[@]:0:prefix_end}" "${words[@]:prefix_end+1}")
          (( --cursor ))
          continue
        fi
        case $prefix_flag in --logo|--logo-layout) ;; *) break ;; esac
        if [[ $token == *=* ]]; then prefix_value=${token#*=}; prefix_count=1
        else
          (( prefix_end+1 < cursor )) || break
          prefix_value=${words[prefix_end+1]}; prefix_count=2
        fi
        case $prefix_flag:$prefix_value in
          --logo:text|--logo:auto|--logo:kitty|--logo:chafa|--logo-layout:auto|--logo-layout:base|--logo-layout:horizontal|--logo-layout:stacked|--logo-layout:icon) ;;
          *) return 0 ;;
        esac
        words=("${words[@]:0:prefix_end}" "${words[@]:prefix_end+prefix_count}")
        (( cursor-=prefix_count ))
      done
    fi
    if [[ ${words[index]} == help ]]; then help=1; (( ++index )); fi
    if [[ ${words[index]} == git && ${words[index+1]:-} == submodule ]] && (( cursor >= index+2 )); then
      dots_resolve "${words[@]:index:cursor-index}"; resolved=$?
      (( resolved != 1 )) || return 1
      if [[ $DOTS_ROUTE == "git submodule" && $DOTS_EXECUTABLE == "$DOTS/bin/dots-git-submodule" ]]; then
        python3 -B "$DOTS_LIB_DIR/git/submodule.py" --complete "${words[@]:index+2:cursor-index-1}"
        return
      fi
    fi
    if (( index == cursor )); then
      for token in "${DOTS_BUILTIN_NAMES[@]}"; do dots_candidate "$token" "${DOTS_BUILTIN_SUMMARY[$token]}" command; done
      dots_completion_children '' || return
    elif [[ ${words[index]} == init ]]; then
      if (( cursor == index+1 )); then
        dots_builtin_metadata init
        IFS='|' read -r position type description <<< "${DOTS_META_ARGUMENTS[0]}"
        dots_value_candidates "$type"
        (( help )) || dots_candidate --bootstrap 'Print missing-checkout bootstrap'
        (( help )) || dots_candidate --setup 'Install platform configurations'
        (( help )) || dots_candidate --help 'Show command help'
      elif [[ ${words[index+1]} == --bootstrap ]] && (( cursor == index+2 )); then
        dots_builtin_metadata init
        dots_find_option --bootstrap && dots_value_candidates "$DOTS_OPTION_TYPE"
      elif [[ ${words[index+1]} == --setup ]]; then
        dots_builtin_metadata init
        for row in "${DOTS_META_OPTIONS[@]}"; do
          IFS='|' read -r long short type description <<< "$row"
          if [[ $type != flag && ( ${words[cursor-1]} == "$long" || ( -n $short && ${words[cursor-1]} == "$short" ) ) ]]; then
            dots_value_candidates "$type"
            (( ${#DOTS_SUGGESTIONS[@]} == 0 )) || printf '%s\n' "${DOTS_SUGGESTIONS[@]}"
            return 0
          fi
        done
        for row in "${DOTS_META_OPTIONS[@]}"; do
          IFS='|' read -r long short type description <<< "$row"
          [[ $long == --setup ]] || dots_candidate "$long" "$description"
          [[ ! $short ]] || dots_candidate "$short" "$description"
        done
      fi
    elif [[ ${words[index]} == completion ]]; then
      if (( cursor == index+1 )); then for token in bash zsh fish powershell; do dots_candidate "$token" '' value; done; fi
    elif [[ ${words[index]} == commands ]]; then
      if (( ! help )); then
        dots_builtin_metadata commands
        for row in "${DOTS_META_OPTIONS[@]}"; do
          IFS='|' read -r long short type description <<< "$row"
          dots_candidate "$long" "$description"
        done
      fi
    else
      start=$index
      local -a args=("${words[@]:start:cursor-start}")
      if [[ ${args[0]:-} == theme ]]; then
        local DT_LIB=$DOTS_LIB_DIR/themes
        source "$DT_LIB/core.bash"
        source "$DT_LIB/families.bash"
        if ((${#args[@]} == 1)); then
          dt_family_index || return
          for token in "${DT_FAMILIES[@]}"; do dt_family_reserved "$token" || dots_candidate "$token" 'Theme palette' value; done
        elif ! dt_family_reserved "${args[1]}"; then
          source "$DT_LIB/complete.bash"
          dt_palette_candidates "${args[@]:1}" || return
          ((${#DOTS_SUGGESTIONS[@]} == 0)) || printf '%s\n' "${DOTS_SUGGESTIONS[@]}"
          return 0
        fi
      fi
      dots_resolve "${args[@]}"; resolved=$?
      (( resolved != 1 )) || return 1
      if (( resolved == 3 )); then
        for token in "${args[@]}"; do [[ $token =~ ^[a-z][a-z0-9]*$ ]] || return 0; prefix+=${prefix:+-}$token; done
        dots_completion_children "$prefix" || return
      else
        # DOTS_ROUTE is assigned by dots_resolve in dispatch.bash.
        # shellcheck disable=SC2153
        local executable=$DOTS_EXECUTABLE consumed=$DOTS_CONSUMED route=$DOTS_ROUTE
        if (( cursor == start+consumed )); then
          dots_completion_children "${route// /-}" || return
        elif (( consumed < ${#args[@]} )); then
          # An intermediate namespace can have descendants without its own
          # executable (for example files migrate). The nearest executable
          # ancestor must not hide those statically registered children.
          prefix=''
          for token in "${args[@]}"; do
            [[ $token =~ ^[a-z][a-z0-9]*$ ]] || { prefix=''; break; }
            prefix+=${prefix:+-}$token
          done
          [[ -z $prefix ]] || dots_completion_children "$prefix" || return
        fi
        if (( ! help )); then
          if [[ $executable == "$DOTS/bin/dots-debug-command" ]]; then
            python3 -B "$DOTS_LIB_DIR/debug/completion.py" command "${words[@]:start+consumed:cursor-start-consumed+1}"
            return
          elif [[ $executable == "$DOTS/bin/dots-debug-path" ]]; then
            for token in "${words[@]:start+consumed:cursor-start-consumed}"; do
              [[ $token != -- ]] || break
              if [[ $token == -s || $token == --short ]]; then
                python3 -B "$DOTS_LIB_DIR/debug/completion.py" path "${words[@]:start+consumed:cursor-start-consumed+1}"
                return
              fi
            done
          fi
          dots_metadata "$executable" || return
          for ((index=start+consumed; index<cursor; index++)); do
            token=${words[index]}
            if [[ $expected_option == --layout && $expected == choice:unified && $token == -* ]]; then expected=; fi
            if [[ $expected ]]; then DOTS_OPTION_VALUES[$expected_option]=$token; expected=; continue; fi
            if (( options )) && [[ $token == -- ]]; then options=0; continue; fi
            if (( options )) && [[ $token == -* ]]; then
              if dots_find_option "${token%%=*}"; then
                if [[ $DOTS_OPTION_TYPE == flag ]]; then DOTS_OPTION_VALUES[${token%%=*}]=1
                elif [[ $token == *=* ]]; then DOTS_OPTION_VALUES[${token%%=*}]=${token#*=}
                else expected=$DOTS_OPTION_TYPE; expected_option=$token; fi
              else
                # Unknown option grammar cannot safely predict the next argument.
                return 0
              fi
            else DOTS_POSITIONALS+=("$token"); (( ++positional )); fi
          done
          if [[ $expected_option == --layout && $expected == choice:unified && $DOTS_CURRENT == -* ]]; then expected=; fi
          if [[ $expected ]]; then dots_value_candidates "$expected"
          elif (( options )) && [[ $DOTS_CURRENT == --*=* ]]; then
            if dots_find_option "${DOTS_CURRENT%%=*}"; then dots_value_candidates "$DOTS_OPTION_TYPE" "${DOTS_CURRENT%%=*}="; fi
          elif (( options )) && { [[ $DOTS_CURRENT == -* ]] ||
            { [[ -z $DOTS_CURRENT ]] && (( ${#DOTS_SUGGESTIONS[@]} == 0 && ${#DOTS_META_ARGUMENTS[@]} == 0 && ${#DOTS_META_OPTIONS[@]} )); }; }; then
            dots_candidate --help 'Show command help'
            for row in "${DOTS_META_OPTIONS[@]}"; do
              IFS='|' read -r long short type description <<< "$row"
              dots_candidate "$long" "$description"
              [[ -z $short ]] || dots_candidate "$short" "$description"
            done
          else
            for row in "${DOTS_META_ARGUMENTS[@]}"; do
              IFS='|' read -r position type description <<< "$row"
              if [[ $position == "$positional" || $position == '*' ]]; then dots_value_candidates "$type"; break; fi
            done
          fi
        fi
      fi
    fi
  fi
  ((${#DOTS_SUGGESTIONS[@]})) && printf '%s\n' "${DOTS_SUGGESTIONS[@]}"
  return 0
}
