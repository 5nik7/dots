# Shared Bash/Zsh data reader. Never evaluate config values as shell code.
# shellcheck disable=SC2296,SC2299,SC2034
_dots_config_valid() {
  case $1 in
    bool) [[ $2 == 0 || $2 == 1 ]] ;;
    style) [[ $2 == auto || $2 == always || $2 == never ]] ;;
    suggestions) [[ $2 == deja || $2 == autosuggestions || $2 == none ]] ;;
    id) [[ $2 =~ ^[a-z][a-z0-9_]*(-[a-z0-9_]+)*$ ]] ;;
    *) return 1 ;;
  esac
}
_dots_format_valid() {
  case $1 in
    label_width|indent|label_gap|tab_width)
      if [[ $1 == label_width && $2 =~ ^([1-9][0-9]?|100)%$ ]]; then return 0; fi
      [[ $2 =~ ^[0-9]{1,4}$ ]] && (( 10#$2 <= 4096 )) ;;
    alignment) [[ $2 == left || $2 == right || $2 == center ]] ;;
    indent_style) [[ $2 == spaces || $2 == tabs ]] ;;
    *) return 1 ;;
  esac
}
_dots_config_load() {
  local key kind value description line number=0 source_value
  local root=${DOTS:-${DT_LIB%/lib/dots/themes}}
  local config=${DOTS_CONFIG_FILE:-${XDG_CONFIG_HOME:-$HOME/.config}/dots/config.env}
  local -A values=() origins=() kinds=() seen=()
  local -a keys=()
  while IFS=$'\t' read -r key kind value description; do
    keys+=("$key")
    values[$key]=$value kinds[$key]=$kind origins[$key]=default
  done < "$root/lib/dots/shell/settings.tsv"
  if [[ -e $config ]]; then
    [[ -f $config && -r $config ]] || { printf 'dots: unreadable settings file\n' >&2; return 1; }
    while IFS= read -r line || [[ -n $line ]]; do
      ((number+=1)); line=${line%$'\r'}
      line=${line#"${line%%[![:space:]]*}"}; line=${line%"${line##*[![:space:]]}"}
      [[ -n $line && $line != \#* ]] || continue
      [[ $line == *=* ]] || { printf 'dots: invalid setting on line %s\n' "$number" >&2; return 1; }
      key=${line%%=*}; key=${key%"${key##*[![:space:]]}"}
      value=${line#*=}; value=${value#"${value%%[![:space:]]*}"}
      [[ $key =~ ^DOTS_[A-Z_]+$ && -n ${kinds[$key]:-} && -z ${seen[$key]:-} ]] || {
        printf 'dots: unknown or duplicate setting on line %s\n' "$number" >&2; return 1;
      }
      if [[ $value == \"*\" || $value == \'*\' ]]; then value=${value:1:${#value}-2}; fi
      _dots_config_valid "${kinds[$key]}" "$value" || { printf 'dots: invalid %s on line %s\n' "$key" "$number" >&2; return 1; }
      values[$key]=$value origins[$key]=config seen[$key]=1
    done < "$config"
  fi
  # Compiled startup provides these literals without Python on the warm path.
  if [[ ${_DOTS_PROFILE_SETTINGS_CHECKOUT:-} != "$root" ]]; then
    typeset -ga _DOTS_PROFILE_SETTING_ROWS=()
    local rows=''
    if command -v python3 >/dev/null 2>&1; then
      rows=$(DOTS="$root" command python3 -B "$root/lib/dots/profile_config.py" __settings) || return
    fi
    while IFS= read -r line; do [[ -z $line ]] || _DOTS_PROFILE_SETTING_ROWS+=("$line"); done <<< "$rows"
    typeset -g _DOTS_PROFILE_SETTINGS_CHECKOUT=$root
  fi
  local -a settings
  if [[ ${_DOTS_STARTUP_MODE:-} == full && -n ${_dots_startup_generation:-} &&
        ${_dots_early_settings_generation:-} == "$_dots_startup_generation" ]]; then
    # .zshenv already projected this generation's presentation data. Apply
    # native options again so .zprofile can choose a config file or override.
    settings=("${_dots_early_option_rows[@]}")
  else
    typeset -gA _DOTS_STYLE_ICONS _DOTS_STYLE_COLORS _DOTS_FORMATTING _DOTS_HELP_STYLES
    _DOTS_STYLE_ICONS=() _DOTS_STYLE_COLORS=() _DOTS_FORMATTING=() _DOTS_HELP_STYLES=()
    typeset -ga _DOTS_COMPLETION_SETTING_ROWS=()
    typeset -g _DOTS_HELP_TAGLINE='Manage your dotfiles and more...'
    typeset -g _DOTS_CLI_PROGRESS=both _DOTS_CLI_SPINNER=braille _DOTS_CLI_PROGRESS_BAR=default _DOTS_GIT_VIEW=default
    settings=("${_DOTS_PROFILE_SETTING_ROWS[@]}")
  fi
  unset _dots_early_settings_generation _dots_early_option_rows
  local -a option_rows=()
  for line in "${settings[@]}"; do
    key=${line%%$'\t'*}
    value=${line#*$'\t'}; value=${value%%$'\t'*}
    case $key in
      __completion.*) _DOTS_COMPLETION_SETTING_ROWS+=("$line"); continue ;;
      __cli.progress)
        case $value in none|spinner|bar|both) _DOTS_CLI_PROGRESS=$value ;; *) return 1 ;; esac
        continue ;;
      __cli.spinner)
        case $value in
          ascii|braille|pulse|arrows|blocks|quadrants|box|triangles|square|circle|halves|braille-ring|dots|stars|braille-dot|waves|corners|arcs|diamonds|hourglass|nerd-font|ellipsis|counting-rods) _DOTS_CLI_SPINNER=$value ;;
          *) return 1 ;;
        esac
        continue ;;
      __cli.progress_bar)
        case $value in default|nerd-font|ascii) _DOTS_CLI_PROGRESS_BAR=$value ;; *) return 1 ;; esac
        continue ;;
      __git.view)
        case $value in default|short|verbose) _DOTS_GIT_VIEW=$value ;; *) return 1 ;; esac
        continue ;;
      __help.color.*)
        key=${key#__help.color.}
        case $key in executable|command|subcommand|option|argument|heading|description|punctuation|tagline) ;; *) return 1 ;; esac
        [[ $value =~ ^[0-9]+(\;[0-9]+)*$ ]] || return 1
        _DOTS_HELP_STYLES[$key]=$value; continue ;;
      __help.tagline) _DOTS_HELP_TAGLINE=$value; continue ;;
      __format.*)
        key=${key#__format.}
        _dots_format_valid "$key" "$value" || return 1
        _DOTS_FORMATTING[$key]=$value; continue ;;
      __icon.*) _DOTS_STYLE_ICONS[${key#__icon.}]=$value; continue ;;
      __color.*) _DOTS_STYLE_COLORS[${key#__color.}]=$value; continue ;;
    esac
    [[ ${_DOTS_STARTUP_MODE:-} != early ]] || option_rows+=("$line")
    IFS=$'\t' read -r key value source_value <<< "$line"
    if [[ $key == __path ]]; then typeset -g _DOTS_PROFILE_CONFIG=$value; continue; fi
    [[ -z ${DOTS_CONFIG_FILE:-} ]] || continue
    [[ -n ${kinds[$key]:-} ]] && _dots_config_valid "${kinds[$key]}" "$value" || return 1
    values[$key]=$value origins[$key]=$source_value
  done
  for key in "${keys[@]}"; do
    kind=${kinds[$key]}
    if [[ -n ${ZSH_VERSION:-} ]]; then source_value=${(P)key}
    else source_value=${!key-}; fi
    if [[ -n $source_value ]]; then
      _dots_config_valid "$kind" "$source_value" || { printf 'dots: invalid override %s\n' "$key" >&2; return 1; }
      values[$key]=$source_value origins[$key]=environment
    fi
  done
  # Commit only after the complete input has passed validation.
  typeset -gA dots_options dots_option_sources
  dots_options=() dots_option_sources=()
  for key in "${keys[@]}"; do
    dots_options[$key]=${values[$key]} dots_option_sources[$key]=${origins[$key]}
  done
  typeset -g _DOTS_CONFIG_PATH=$config
  if [[ -z ${DOTS_CONFIG_FILE:-} && -f ${_DOTS_PROFILE_CONFIG:-}/profile.json ]]; then _DOTS_CONFIG_PATH=$_DOTS_PROFILE_CONFIG/config.json; fi
  if [[ ${_DOTS_STARTUP_MODE:-} == early && -n ${_dots_startup_generation:-} && $- == *i* ]]; then
    typeset -g _dots_early_settings_generation=$_dots_startup_generation
    typeset -ga _dots_early_option_rows=("${option_rows[@]}")
  fi
}
