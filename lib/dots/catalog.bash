# Static metadata only. Nothing read here is shell code.
# shellcheck source-path=SCRIPTDIR
source "$DOTS_LIB_DIR/ui.bash"

# Built-in presentation and completion share the same static metadata.
DOTS_BUILTIN_NAMES=(help commands completion init)
declare -A DOTS_BUILTIN_SUMMARY=(
  [help]='Show global or command help'
  [commands]='List or validate registered commands'
  [completion]='Print Bash, Zsh, Fish or PowerShell integration'
  [init]='Print native shell initialization or explicitly set up files'
)
DOTS_GLOBAL_OPTIONS=(
  '--help|-h|flag|Show help'
  '--dir|-d|flag|Print the repository directory'
  '--raw|-r|flag|Do not abbreviate home paths with --dir'
  '--command-dir||directory|Add an absolute extension directory'
  '--color||choice:auto,always,never,none|Color mode (DOTS_COLOR)'
  '--icons||choice:auto,always,never|Icon mode (DOTS_ICONS)'
)
dots_builtin_metadata() {
  dots_metadata "$DOTS_LIB_DIR/metadata/$1.meta"
}

dots_type_valid() {
  local value
  case $1 in
    flag|string|file|directory|todo-id|todo-tag|config-list-filter|config-list-app) return 0 ;;
    theme|flavor|palette-color|color-format|file-resource|file-resource-or-path|file-repository|file-app|file-category|git-submodule|theme-id|file-color-key|theme-color|anodize-theme|anodize-user-theme|theme-plugin|theme-file|theme-app|dots-setting|config-key|config-value|profile-id|profile-import|profile-name|profile-local|wiki-page|wiki-section|wiki-heading) return 0 ;;
    choice:*|list:*)
      [[ ${1#*:} && $1 != *, && $1 != *,,* ]] || return 1
      local -a values=()
      IFS=, read -r -a values <<< "${1#*:}"
      for value in "${values[@]}"; do [[ -n $value && $value != *'|'* ]] || return 1; done
      return 0 ;;
    *) return 1 ;;
  esac
}

dots_metadata() {
  local file=$1 line key value separators n=0 bytes=0 long short type description extra position next=1 rest=0
  local LC_ALL=C
  local -A seen=() option_names=()
  DOTS_META_SUMMARY='' DOTS_META_USAGE='' DOTS_META_HIDDEN=false
  DOTS_META_EXAMPLES=() DOTS_META_OPTIONS=() DOTS_META_ARGUMENTS=()
  [[ -f $file && -r $file ]] || { dots_error "Cannot read command metadata: $file"; return 1; }
  while IFS='' read -r -n 16385 line || [[ -n $line ]]; do
    (( ++n, bytes+=${#line}+1 ))
    # An executable with no more header fits even when its first code line is long.
    [[ $line == '#'* || $line =~ ^[[:space:]]*$ ]] || break
    if (( n > 128 || bytes > 16384 )); then dots_error "Metadata header exceeds limit: $file"; return 1; fi
    [[ $line == '# dots:'* ]] || continue
    line=${line%$'\r'}
    if [[ $line == *[$'\001'-$'\037'$'\177']* || $line != *=* ]]; then
      dots_error "Invalid metadata header: $file"; return 1
    fi
    key=${line#'# dots:'}; key=${key%%=*}; value=${line#*=}
    case $key in
      summary|usage|hidden)
        if [[ ${seen[$key]:-} || -z $value ]]; then dots_error "Repeated or empty $key metadata: $file"; return 1; fi
        seen[$key]=1
        case $key in
          summary) DOTS_META_SUMMARY=$value ;;
          usage) DOTS_META_USAGE=$value ;;
          hidden)
            [[ $value == true || $value == false ]] || { dots_error "Invalid hidden metadata: $file"; return 1; }
            DOTS_META_HIDDEN=$value ;;
        esac ;;
      example)
        [[ $value ]] || { dots_error "Empty example: $file"; return 1; }
        DOTS_META_EXAMPLES+=("$value") ;;
      option)
        # long|short|flag/string/file/directory/choice:a,b|description
        separators=${value//[^|]/}
        [[ ${#separators} == 3 ]] || { dots_error "Invalid option field count: $file"; return 1; }
        IFS='|' read -r long short type description extra <<< "$value"
        if [[ ! $long =~ ^--[a-z][a-z0-9-]*$ || ( -n $short && ! $short =~ ^-[a-zA-Z0-9]$ ) || -z $description || -n $extra || $description == *'|'* ]] || ! dots_type_valid "$type"; then
          dots_error "Invalid option metadata: $file"; return 1
        fi
        if [[ ${option_names[$long]:-} || ( -n $short && ${option_names[$short]:-} ) ]]; then dots_error "Duplicate option metadata: $file"; return 1; fi
        option_names[$long]=1; [[ -z $short ]] || option_names[$short]=1
        DOTS_META_OPTIONS+=("$value") ;;
      argument)
        # sequential position (1-based), or final *|type|description
        separators=${value//[^|]/}
        [[ ${#separators} == 2 ]] || { dots_error "Invalid argument field count: $file"; return 1; }
        IFS='|' read -r position type description extra <<< "$value"
        if (( rest )) || [[ $position != "$next" && $position != '*' ]] || [[ $type == flag || -z $description || -n $extra ]] || ! dots_type_valid "$type"; then
          dots_error "Invalid positional metadata: $file"; return 1
        fi
        [[ $position != '*' ]] || rest=1
        (( ++next )); DOTS_META_ARGUMENTS+=("$value") ;;
      *) dots_error "Unknown metadata field '$key': $file"; return 1 ;;
    esac
  done < "$file"
}

dots_catalog_load() {
  local prefix=${1:-} directory file stem first
  DOTS_CATALOG=()
  declare -gA DOTS_CATALOG_FILE=() DOTS_CATALOG_SUMMARY=() DOTS_CATALOG_HIDDEN=()
  for directory in "${DOTS_ROOTS[@]}"; do
    for file in "$directory"/dots-"$prefix"*; do
      [[ -e $file || -L $file ]] || continue
      stem=${file##*/}; stem=${stem#dots-}; first=${stem%%-*}
      if [[ ! $stem =~ ^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$ ]] || dots_reserved "$first"; then
        dots_error "Invalid or reserved command filename: $file"; return 1
      fi
      if [[ ! -f $file || ! -x $file ]]; then dots_error "Command is not executable: $file"; return 1; fi
      if [[ ${DOTS_CATALOG_FILE[$stem]:-} ]]; then
        if python3 -B "$DOTS_LIB_DIR/profiles.py" __replaces "${DOTS_CATALOG_FILE[$stem]}" "$stem"; then continue; fi
        dots_error "Duplicate command route: ${stem//-/ }"; return 1
      fi
      dots_metadata "$file" || return
      DOTS_CATALOG+=("$stem")
      DOTS_CATALOG_FILE[$stem]=$file
      DOTS_CATALOG_SUMMARY[$stem]=${DOTS_META_SUMMARY:-Run ${stem//-/ }}
      DOTS_CATALOG_HIDDEN[$stem]=$DOTS_META_HIDDEN
    done
  done
}

source "$DOTS_LIB_DIR/help.bash"

dots_catalog_print() {
  local stem prefix=${1:-} view=${2:-all} group summary
  local -A shown=()
  if [[ ${_DOTS_HELP_ACTIVE:-} ]]; then dots::help_line 'Commands' heading; else dots::heading 'Commands'; fi
  if [[ -z $prefix ]]; then
    for stem in "${DOTS_BUILTIN_NAMES[@]}"; do
      dots_builtin_metadata "$stem"
      if [[ ${_DOTS_HELP_ACTIVE:-} ]]; then
        dots::help_row "$stem${DOTS_META_USAGE:+ $DOTS_META_USAGE}" "$DOTS_META_SUMMARY" command
      else dots::row "$stem${DOTS_META_USAGE:+ $DOTS_META_USAGE}" "$DOTS_META_SUMMARY"; fi
    done
  fi
  for stem in "${DOTS_CATALOG[@]}"; do
    [[ ${DOTS_CATALOG_HIDDEN[$stem]} == true ]] && continue
    if [[ $view == root ]]; then
      group=${stem%%-*}
      [[ ! ${shown[$group]:-} ]] || continue
      shown[$group]=1
      summary='Command group'
      if [[ ${DOTS_CATALOG_HIDDEN[$group]:-true} != true ]]; then
        summary=${DOTS_CATALOG_SUMMARY[$group]}
      fi
      if [[ ${_DOTS_HELP_ACTIVE:-} ]]; then dots::help_row "$group" "$summary" command
      else dots::row "$group" "$summary"; fi
    else
      if [[ ${_DOTS_HELP_ACTIVE:-} ]]; then dots::help_row "${stem//-/ }" "${DOTS_CATALOG_SUMMARY[$stem]}" command
      else dots::row "${stem//-/ }" "${DOTS_CATALOG_SUMMARY[$stem]}"; fi
    fi
  done
}

dots_command_help() {
  local route=$1 row long short type description position option_label
  local _DOTS_HELP_ACTIVE=1 _DOTS_HELP_ROUTE=$1
  shift
  if [[ $route == git || $route == git\ * ]] && { [[ ${DOTS_MENU_CAPTURE:-} == 1 ]] || dots::human; }; then
    printf '\n'
  fi
  if [[ $route == patina || $route == anodize || $route == anodize\ * ]]; then
    # Shared core renderer only: help must never execute the resolved extension.
    source "$DOTS_LIB_DIR/../../plugins/anodize/logo.bash"
    dots::anodize_logo "$@" || return
  fi
  dots::help_line "dots $route" syntax
  dots::help_line "${DOTS_META_SUMMARY:-Run $route}" prose
  printf '\n'; dots::help_line 'Usage' heading
  dots::help_line "dots $route${DOTS_META_USAGE:+ $DOTS_META_USAGE}" syntax 2
  if ((${#DOTS_META_OPTIONS[@]})); then
    printf '\n'; dots::help_line 'Options' heading
    for row in "${DOTS_META_OPTIONS[@]}"; do
      IFS='|' read -r long short type description <<< "$row"
      option_label=${short:+$short, }$long
      [[ $type == flag ]] || option_label+=' VALUE'
      dots::help_row "$option_label" "$description" option
    done
  fi
  if ((${#DOTS_META_ARGUMENTS[@]})); then
    printf '\n'; dots::help_line 'Arguments' heading
    for row in "${DOTS_META_ARGUMENTS[@]}"; do
      IFS='|' read -r position type description <<< "$row"
      dots::help_row "$position ($type)" "$description" argument
    done
  fi
  if ((${#DOTS_META_EXAMPLES[@]})); then
    printf '\n'; dots::help_line 'Examples' heading
    for row in "${DOTS_META_EXAMPLES[@]}"; do dots::help_line "$row" example 2; done
  fi
}

dots_help() {
  local _DOTS_HELP_ACTIVE=1
  if [[ ${1:-} == theme && -n ${2:-} && $2 != -* ]]; then
    local DT_LIB=$DOTS_LIB_DIR/themes
    source "$DT_LIB/core.bash"
    source "$DT_LIB/families.bash"
    if ! dt_family_reserved "$2"; then
      source "$DT_LIB/views.bash"
      source "$DT_LIB/palette-cli.bash"
      shift
      dt_palette_command "$@" --help
      return
    fi
  fi
  local route=''  word resolved line long short type description
  for word; do
    [[ $word == -h || $word == --help ]] && continue
    [[ $word =~ ^[a-z][a-z0-9]*$ ]] || { dots_error 'Unknown command or invalid help route'; return 1; }
    route+=${route:+ }$word
  done
  if [[ -z $route ]]; then
    dots_catalog_load || return
    if [[ -f $DOTS/logo.txt && -r $DOTS/logo.txt ]]; then
      dots::logo < "$DOTS/logo.txt"
      printf '\n'
    fi
    dots::help_style || return
    if [[ ${_DOTS_HELP_TAGLINE-Manage your dotfiles and more...} ]]; then
      dots::help_line "${_DOTS_HELP_TAGLINE-Manage your dotfiles and more...}" tagline
      printf '\n'
    fi
    dots::help_line 'Usage' heading
    dots::help_line 'dots [OPTIONS] COMMAND [ARGS...]' syntax 2
    printf '\n'
    dots_catalog_print '' root
    printf '\n'; dots::help_line 'Global options (before the command)' heading
    for line in "${DOTS_GLOBAL_OPTIONS[@]}"; do
      IFS='|' read -r long short type description <<< "$line"
      case $type in directory) long+=' DIRECTORY' ;; choice:*) long+='=auto|always|never' ;; esac
      dots::help_row "${short:+$short, }$long" "$description" option
    done
    local columns=${COLUMNS:-80}
    [[ $columns =~ ^[0-9]+$ ]] || columns=80
    columns=$((10#$columns)); (( columns >= 20 )) || columns=20
    printf '\n'
    dots::help_line 'Use dots help COMMAND for details; dots commands for all commands.' prose 0 "$columns"
    return 0
  fi
  case $route in
    commands|completion|init|help) dots_builtin_metadata "$route"; dots_command_help "$route"; return ;;
  esac
  # Preserve argv boundaries; the normalized route is only used for display.
  local -a words=()
  read -r -a words <<< "$route"
  dots_resolve "${words[@]}"; resolved=$?
  if (( resolved == 1 )); then return 1; fi
  if (( resolved == 0 && DOTS_CONSUMED == ${#words[@]} )); then
    dots_catalog_load "${route// /-}-" || return
    dots_metadata "$DOTS_EXECUTABLE" && dots_command_help "$route" || return
    # Executable groups still expose their descendants through static metadata.
    for word in "${DOTS_CATALOG[@]}"; do
      if [[ ${DOTS_CATALOG_HIDDEN[$word]} != true ]]; then
        printf '\n'; dots_catalog_print "$route"; break
      fi
    done
    return 0
  fi
  dots_catalog_load "${route// /-}-" || return
  if ((${#DOTS_CATALOG[@]})); then dots_catalog_print "$route"
  else dots_error "Unknown command: $route"; return 1; fi
}
