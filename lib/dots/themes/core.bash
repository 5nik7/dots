source "${DT_LIB%/themes}/shell/config.bash"
_dots_config_load || return
# Shared Bash theme data engine. Palette input is never evaluated as shell code.
DT_ROOT=${DOTHEMES:-${THEMES:-${DT_LIB%/lib/dots/themes}/themes}}
DT_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/dots/themes
# Shared with the completion provider.
# shellcheck disable=SC2034
read -r -a DT_FORMATS < "$DT_LIB/formats.txt" || return
declare -A DT_DATA=() DT_COLORS=() DT_META=() DT_LINES=() DT_META_LINES=()
declare -a DT_KEYS=() DT_NAMES=()
dt_error() { [[ -z ${DOTS_PROGRESS_FD:-} ]] || dots::progress_stop; printf 'dots theme: %s\n' "$*" >&2; return 1; }
dt_id() { [[ $1 =~ ^[a-z][a-z0-9_]*$ ]]; }
dt_theme_id() { [[ $1 =~ ^[a-z][a-z0-9_]*(-[a-z0-9_]+)*$ ]]; }
dt_key() { [[ $1 =~ ^[a-zA-Z_][a-zA-Z0-9_]*$ ]]; }
# Flavors do not contain hyphens; split persisted IDs at the final delimiter.
dt_split() {
  local id=$1 DT_THEME_DIR
  if [[ ${2:-} != persisted ]] && { [[ -f $DT_ROOT/$id/theme.toml ]] || dt_find_theme "$id"; }; then DT_THEME=$id DT_FLAVOR=''
  else DT_THEME=${id%-*} DT_FLAVOR=${id##*-}; fi
  dt_theme_id "$DT_THEME" && { [[ -z $DT_FLAVOR ]] || dt_id "$DT_FLAVOR"; }
}
dt_supported() {
  [[ ${DT_ADAPTER:-native} != generic ]] || return 0
  [[ ${DT_META[integrations.nvim]:-} == "$DT_THEME" ]] || return 1
  case $DT_THEME:$DT_FLAVOR in
    catppuccin:mocha|catppuccin:macchiato|catppuccin:frappe|catppuccin:latte|tokyonight:night|tokyonight:storm|tokyonight:moon|tokyonight:day|rose-pine:main|rose-pine:moon|rose-pine:dawn|kanagawa:wave|kanagawa:dragon|kanagawa:lotus|gruvbox:dark|gruvbox:light|pywal16:current) return 0 ;;
    *) return 1 ;;
  esac
}
dt_parse() {
  local file=$1 mode=$2 line section='' key value full n=0
  local table='^[[:space:]]*\[([a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)?)\][[:space:]]*(#.*)?$'
  local pair='^[[:space:]]*([a-zA-Z_][a-zA-Z0-9_]*)[[:space:]]*=[[:space:]]*"([^"\\]*)"[[:space:]]*(#.*)?$'
  local literal="^[[:space:]]*([a-zA-Z_][a-zA-Z0-9_]*)[[:space:]]*=[[:space:]]*'([^']*)'[[:space:]]*(#.*)?$"
  local -A sections=()
  DT_DATA=() DT_KEYS=() DT_LINES=()
  [[ -f $file && -r $file ]] || { dt_error "cannot read $file"; return 1; }
  while IFS= read -r line || [[ -n $line ]]; do
    (( ++n )); line=${line%$'\r'}
    [[ $line =~ ^[[:space:]]*(#.*)?$ ]] && continue
    if [[ $line =~ $table ]]; then
      section=${BASH_REMATCH[1]}
      [[ $mode == metadata && ( $section == roles || $section == roles.* || $section == integrations ) && ! ${sections[$section]+yes} ]] || { dt_error "$file:$n: unsupported or duplicate table"; return 1; }
      sections[$section]=1; continue
    fi
    if [[ $line =~ $pair || $line =~ $literal ]]; then
      key=${BASH_REMATCH[1]} value=${BASH_REMATCH[2]} full=${section:+$section.}${BASH_REMATCH[1]}
      [[ ! ${DT_DATA[$full]+yes} && ! $value =~ [[:cntrl:]] ]] || { dt_error "$file:$n: duplicate key or control character"; return 1; }
      if [[ $mode == palette ]]; then
        [[ $value =~ ^#[a-fA-F0-9]{6}$ ]] || { dt_error "$file:$n: expected #RRGGBB"; return 1; }
      elif [[ $section == roles || $section == roles.* ]]; then
        dt_key "$value" || { dt_error "$file:$n: expected a color name"; return 1; }
      elif [[ $full != name && $full != source && $full != default_flavor && $full != integrations.nvim && $full != integrations.vivid && $full != family && $full != flavor ]]; then
        dt_error "$file:$n: unsupported metadata key $full"; return 1
      fi
      DT_DATA[$full]=$value; DT_LINES[$full]=$n; DT_KEYS+=("$full")
    else dt_error "$file:$n: unsupported TOML syntax"; return 1
    fi
  done < "$file"
  ((${#DT_KEYS[@]})) || { dt_error "$file: empty data"; return 1; }
}
dt_native_load() {
  local theme=$1 flavor=${2:-} key role
  dt_theme_id "$theme" || { dt_error 'invalid theme identifier'; return 1; }
  dt_parse "$DT_ROOT/$theme/theme.toml" metadata || return
  DT_META=() DT_META_LINES=(); for key in "${DT_KEYS[@]}"; do DT_META[$key]=${DT_DATA[$key]}; DT_META_LINES[$key]=${DT_LINES[$key]}; done
  flavor=${flavor:-${DT_META[default_flavor]:-}}
  dt_id "$flavor" || { dt_error 'invalid or missing flavor'; return 1; }
  if [[ ${DT_META[source]:-} ]]; then
    [[ $theme == pywal16 && $flavor == current && ${DT_META[source]} == pywal16 ]] || { dt_error 'unsupported palette source'; return 1; }
    source "$DT_LIB/pywal.bash"
    dt_pywal_load || return
  elif [[ -f $DT_ROOT/$theme-$flavor/palette.toml ]]; then
    [[ ! -L $DT_ROOT/$theme-$flavor/palette.toml ]] || return 1
    dt_parse "$DT_ROOT/$theme-$flavor/palette.toml" palette || return
  else dt_parse "$DT_ROOT/$theme/flavors/$flavor.toml" palette || return; fi
  DT_ADAPTER=native
  # Resolve flavor-specific roles over the family defaults.
  for key in "${!DT_META[@]}"; do
    [[ $key == roles.$flavor.* ]] || continue
    role=roles.${key##*.}
    DT_META[$role]=${DT_META[$key]} DT_META_LINES[$role]=${DT_META_LINES[$key]}
  done
  DT_THEME=$theme DT_FLAVOR=$flavor DT_NAMES=("${DT_KEYS[@]}") DT_COLORS=()
  for key in "${DT_NAMES[@]}"; do DT_COLORS[$key]=${DT_DATA[$key]}; done
  for key in "${!DT_META[@]}"; do
    [[ $key == roles.* && ${key#roles.} != *.* ]] || continue
    role=${DT_META[$key]}
    [[ ${DT_COLORS[$role]+yes} ]] || { dt_error "$DT_ROOT/$theme/theme.toml:${DT_META_LINES[$key]}: role $key references missing color $role"; return 1; }
  done
  if [[ $theme == catppuccin ]]; then
    for key in rosewater flamingo pink mauve red maroon peach yellow green teal sky sapphire blue lavender text subtext1 subtext0 overlay2 overlay1 overlay0 surface2 surface1 surface0 base mantle crust; do
      [[ ${DT_COLORS[$key]+yes} ]] || { dt_error "missing Catppuccin color $key"; return 1; }
    done
  fi
  for role in background foreground muted accent selection error warning info hint; do
    [[ ${DT_META[roles.$role]+yes} ]] || { dt_error "missing role $role"; return 1; }
  done
}
dt_generation() {
  DT_GENERATION=''
  local active=${XDG_STATE_HOME:-$HOME/.local/state}/dots/current/theme target
  if [[ -e $active || -L $active ]]; then
    [[ -L $active ]] || { dt_error 'invalid active theme'; return 1; }
    # Usually the compatibility token and stable link agree. Verify their inode
    # identity with Bash builtins; readlink is only needed during publication.
    if [[ -f $DT_STATE/current && ! -L $DT_STATE/current ]] && IFS= read -r DT_GENERATION < "$DT_STATE/current"; then
      target=$DT_STATE/generations/$DT_GENERATION
      if [[ $DT_GENERATION =~ ^g\.[a-zA-Z0-9]+$ && -d $target && ! -L $target && $active -ef $target ]]; then
        return 0
      fi
    fi
    target=$(readlink -- "$active") || return
    DT_GENERATION=${target##*/}
    [[ $target == "$DT_STATE/generations/$DT_GENERATION" && $DT_GENERATION =~ ^g\.[a-zA-Z0-9]+$ && -d $target && ! -L $target ]] || { dt_error 'invalid active theme'; return 1; }
    return 0
  fi
  [[ -e $DT_STATE/current || -L $DT_STATE/current ]] || return 0
  [[ -f $DT_STATE/current && ! -L $DT_STATE/current ]] || { dt_error 'invalid active selection'; return 1; }
  IFS= read -r DT_GENERATION < "$DT_STATE/current" || return 1
  [[ $DT_GENERATION =~ ^g\.[a-zA-Z0-9]+$ && -d $DT_STATE/generations/$DT_GENERATION && ! -L $DT_STATE/generations/$DT_GENERATION ]] || { dt_error 'invalid theme generation'; return 1; }
}
dt_selected() {
  local file id
  if [[ ${DOTS_THEME_SELECTION:-} ]]; then
    id=$DOTS_THEME_SELECTION
    dt_split "$id" || { dt_error 'invalid selected identifier'; return 1; }
    dt_load "$DT_THEME" "$DT_FLAVOR" || return
    DT_GENERATION=''
    return 0
  fi
  dt_generation || return
  if [[ $DT_GENERATION ]]; then
    file=$DT_STATE/generations/$DT_GENERATION/selection
  else
    id=${dots_options[DOTS_THEME_DEFAULT]}
    dt_split "$id" && dt_load "$DT_THEME" "$DT_FLAVOR"
    return
  fi
  IFS= read -r id < "$file" || [[ $id ]] || { dt_error 'no theme selection'; return 1; }
  dt_split "$id" "${DT_GENERATION:+persisted}" || { dt_error 'invalid selected identifier'; return 1; }
  if [[ ${1:-load} == selection && -n $DT_FLAVOR ]]; then
    dt_theme_id "$DT_THEME" && dt_id "$DT_FLAVOR" || { dt_error 'invalid selected identifier'; return 1; }
  elif [[ $DT_GENERATION && -f $DT_STATE/generations/$DT_GENERATION/id ]]; then
    IFS= read -r id < "$DT_STATE/generations/$DT_GENERATION/id" || return
    dt_load "$id"
  else dt_load "$DT_THEME" "$DT_FLAVOR"; fi
}
dt_rgb() {
  local hex=${1#\#}
  DT_R=$((16#${hex:0:2})) DT_G=$((16#${hex:2:2})) DT_B=$((16#${hex:4:2}))
}

dt_value() {
  local hex=$1 format=$2
  case $format in
    hex) REPLY=$hex ;;
    rgb|r|g|b)
      dt_rgb "$hex"
      case $format in
        rgb) REPLY="rgb($DT_R, $DT_G, $DT_B)" ;;
        r) REPLY=$DT_R ;; g) REPLY=$DT_G ;; b) REPLY=$DT_B ;;
      esac ;;
    *)
      [[ " ${DT_FORMATS[*]} " == *" $format "* ]] || { dt_error "unsupported format: $format"; return 1; }
      REPLY=$(python3 -BS "$DT_LIB/color_formats.py" "$hex" "$format") ;;
  esac
}
dt_fingerprint() {
  local sum input
  local -a inputs=("$DT_LIB/color-cleanup.sh" "$DT_LIB/reserved.txt" "$DT_LIB/formats.txt" "$DT_LIB/color_formats.py" "$DT_LIB/"*.bash "$DT_LIB/"*.zsh "$DT_LIB/connectors.tsv" "$DT_LIB/../shell/palette.bash" "$DT_LIB/file-colors.py" "$DT_LIB/bat_cache.py" "$DT_LIB/pywal_scheme.py" "$DT_LIB/../resources.py" "$DT_LIB/../files/app_paths.py" "${DT_LIB%/lib/dots/themes}/default/file-colors.toml")
  if [[ -f $DT_ROOT/$DT_THEME/theme.toml && -d $DT_ROOT/$DT_THEME/flavors ]]; then
    inputs+=("$DT_ROOT/$DT_THEME/theme.toml" "$DT_ROOT/$DT_THEME/flavors/"*.toml)
  fi
  # Catppuccin initialization carries fixed aliases for every native flavor.
  if [[ $DT_THEME == catppuccin ]]; then
    for input in "$DT_ROOT/$DT_THEME-"*/palette.toml; do
      [[ ! -f $input ]] || inputs+=("$input")
    done
  fi
  for input in "$DT_ROOT/$DT_THEME/theme.toml" "$DT_USER_THEMES/$DT_THEME/theme.toml"; do
    [[ ! -f $input ]] || inputs+=("$input")
  done
  if [[ -n ${DT_THEME_DIR:-} ]]; then
    if [[ $DT_THEME_DIR == "$DT_ROOT/"* && -f $DT_THEME_DIR/pywal.json && ! -L $DT_THEME_DIR/pywal.json ]]; then
      inputs+=("$DT_THEME_DIR/pywal.json")
    fi
    for input in "$DT_THEME_DIR/"*.toml "$DT_THEME_DIR/"*.conf "$DT_THEME_DIR/"*.theme "$DT_THEME_DIR/"*.properties "$DT_THEME_DIR/"*.tmTheme "$DT_THEME_DIR/fzf.sh" "$DT_THEME_DIR/gum_env.sh" "$DT_THEME_DIR/pi.json" "$DT_THEME_DIR/claude-code.json" "$DT_THEME_DIR/dots.clinktheme" "$DT_THEME_DIR/vivid.yml" "$DT_THEME_DIR/fsh.ini" "$DT_THEME_DIR/eza.yml"; do
      [[ ! -f $input ]] || inputs+=("$input")
    done
  fi
  dt_template_paths
  for input in "${DT_TEMPLATE_PATHS[@]}"; do [[ ! -f $input ]] || inputs+=("$input"); done
  if [[ $DT_THEME == pywal16 ]]; then
    [[ ${DT_META[source]:-} == pywal16 && -n ${DT_PYWAL_INPUT:-} ]] || dt_load "$DT_THEME" "$DT_FLAVOR" || return
    [[ -f $DT_PYWAL_FILE && $(<"$DT_PYWAL_FILE") == "$DT_PYWAL_INPUT" ]] || { dt_error 'pywal16 input changed; retry the command'; return 1; }
    inputs+=("$DT_PYWAL_FILE")
  fi
  local configured_paths
  configured_paths=$(python3 -B "${DT_LIB%/themes}/profile_config.py" __paths file-colors.toml "file-colors/$DT_ID/rules.toml") || return
  while IFS= read -r input; do
    [[ ! -e $input && ! -L $input ]] || inputs+=("$input")
  done <<< "$configured_paths"
  configured_paths=$(python3 -B "${DT_LIB%/themes}/profile_config.py" __style-inputs) || return
  while IFS= read -r input; do [[ ! $input ]] || inputs+=("$input"); done <<< "$configured_paths"
  if command -v vivid >/dev/null; then inputs+=("$(command -v vivid)"); fi
  input=${XDG_CONFIG_HOME:-$HOME/.config}/vivid/filetypes.yml
  [[ ! -f $input ]] || inputs+=("$input")
  # Batch hashing preserves filename/content identity without one process per file.
  sum=$(set -o pipefail; sha256sum -- "${inputs[@]}" | sha256sum) || return
  REPLY=${sum%% *}
}
# Compiled asset inputs belong to explicit publication/setup, never shell init.
dt_publication_fingerprint() {
  local theme sum
  dt_fingerprint || return
  theme=$REPLY
  DT_BAT_FINGERPRINT=$(python3 -B "$DT_LIB/bat_cache.py" fingerprint) || return
  sum=$(printf '%s\n%s\n' "$theme" "$DT_BAT_FINGERPRINT" | sha256sum) || return
  REPLY=${sum%% *}
}
# Direct color arrays share the shell namespace. Keep special parameters, adapter
# locals and our compatibility/control names out of palette-controlled output.
dt_shell_color_name() {
  [[ $1 =~ ^_?[a-z][a-zA-Z0-9_]*$ ]] || return 1
  case $1 in
    _dots_*|dots_*|catppuccin_*|mocha_*|macchiato_*|frappe_*|latte_*) return 1 ;;
  esac
  [[ ! ${reserved[$1]+yes} ]]
}
dt_shell_colors() {
  local name role
  local -A reserved=()
  while IFS= read -r name; do reserved[$name]=1; done < "$DT_LIB/reserved.txt" || return
  DT_SHELL_COLORS=()
  for name in "${DT_NAMES[@]}"; do DT_SHELL_COLORS[$name]=${DT_COLORS[$name]}; done
  for role in background foreground muted accent selection error warning info hint; do
    DT_SHELL_COLORS[$role]=${DT_COLORS[${DT_META[roles.$role]}]}
  done
  for name in "${!DT_SEMANTIC[@]}"; do
    [[ $name == mode ]] || DT_SHELL_COLORS[$name]=${DT_SEMANTIC[$name]}
  done
  for name in "${!DT_SHELL_COLORS[@]}"; do
    dt_shell_color_name "$name" || { dt_error "reserved or unsafe shell color name: $name"; return 1; }
  done
}
# One process per batch, regardless of the number of colors and formats.
dt_format_batch() {
  local name
  for name in "${!DT_SHELL_COLORS[@]}"; do
    printf '%s\t%s\n' "$name" "${DT_SHELL_COLORS[$name]}"
  done | python3 -BS "$DT_LIB/color_formats.py" "$1"
}
dt_emit_current_arrays() {
  dt_format_batch zsh || return
  printf 'declare -ga _DOTS_THEME_COLOR_NAMES=('
  printf ' %q' "${!DT_SHELL_COLORS[@]}"
  printf ')\n'
}
dt_emit_init() {
  local shell=$1 theme=$DT_THEME selected=$DT_FLAVOR name file flavor role
  case $shell in bash|zsh|fish) ;; *) dt_error 'expected bash, zsh, or fish'; return 1 ;; esac
  local -A DT_SHELL_COLORS=()
  dt_shell_colors || return
  if [[ $shell == fish ]]; then
    printf 'set -gx DOTS_THEME_ID %s\n' "$DT_ID"
    printf '%s\n' 'if set -q XDG_STATE_HOME; and test -n "$XDG_STATE_HOME"' \
      '    set -gx THEME "$XDG_STATE_HOME/dots/current/theme"' 'else' \
      '    set -gx THEME "$HOME/.local/state/dots/current/theme"' 'end'
    printf 'set -gx DOTS_THEME_FAMILY %s\nset -gx FLAVOR %s\n' "$theme" "$selected"
    for name in "${DT_NAMES[@]}"; do printf "set -g dots_color_%s '%s'\n" "$name" "${DT_COLORS[$name]}"; done
    for role in background foreground muted accent selection error warning info hint; do printf "set -g dots_role_%s '%s'\n" "$role" "${DT_SEMANTIC[$role]:-${DT_COLORS[${DT_META[roles.$role]}]}}"; done
    dt_format_batch fish
    return
  fi
  printf 'export DOTS_THEME_ID=%q\n' "$DT_ID"
  # Older init files only tracked Catppuccin names. Migrate once; later reloads
  # clear exactly the unprefixed arrays emitted by this initializer.
  cat "$DT_LIB/color-cleanup.sh" || return
  printf '%s\n' 'export THEME="${XDG_STATE_HOME:-$HOME/.local/state}/dots/current/theme"'
  printf 'export DOTS_THEME_FAMILY=%q FLAVOR=%q\n' "$theme" "$selected"
  # App styling remains available when named shell color shortcuts are disabled.
  printf '_DOTS_LESS_FOREGROUND_HEX=%q\n_DOTS_LESS_BACKGROUND_HEX=%q\n' \
    "${DT_SEMANTIC[foreground]:-${DT_COLORS[${DT_META[roles.foreground]}]}}" \
    "${DT_SEMANTIC[lighter_background]:-${DT_SEMANTIC[background]:-${DT_COLORS[${DT_META[roles.background]}]}}}"
  printf 'declare -gA dots_palette=(\n'
  for name in "${DT_NAMES[@]}"; do printf ' [%q]=%q\n' "$name" "${DT_COLORS[$name]}"; done
  printf ')\ndeclare -gA dots_roles=(\n'
  for role in background foreground muted accent selection error warning info hint; do printf ' [%q]=%q\n' "$role" "${DT_SEMANTIC[$role]:-${DT_COLORS[${DT_META[roles.$role]}]}}"; done
  printf ')\n'
  local ls='' code kind
  for kind in di ln ex or mi pi so bd cd su sg tw ow st '*.tar' '*.gz' '*.zip' '*.png' '*.jpg'; do
    case $kind in
      di|tw|ow|st) role=blue ;; ln) role=cyan ;; or|mi|su|sg) role=error ;;
      ex) role=green ;; so|'*.png'|'*.jpg') role=magenta ;; cd) role=orange ;; *) role=yellow ;;
    esac
    dt_rgb "${DT_SEMANTIC[$role]:-${DT_COLORS[$role]:-${DT_COLORS[${DT_META[roles.$role]:-${DT_META[roles.accent]}}]}}}"
    code="38;2;$DT_R;$DT_G;$DT_B"
    ls+="${ls:+:}$kind=$code"
  done
  printf 'export DOTS_THEME_LS_COLORS=%q\n' "$ls"
  if [[ $theme == catppuccin ]]; then
    printf 'declare -ga catppuccin_palette=('; printf ' %q' "${DT_NAMES[@]}"; printf ')\ndeclare -g catppuccin_flavor=%q\n' "$selected"
    (
      set -o pipefail
      for flavor in mocha macchiato frappe latte; do
        dt_load "$theme" "$flavor" || exit
        for name in "${DT_NAMES[@]}"; do
          printf '%s\t%s\n' "${flavor}_$name" "${DT_COLORS[$name]}"
        done
      done | python3 -BS "$DT_LIB/color_formats.py" zsh
    ) || return
  fi
  printf 'if [[ ${dots_options[DOTS_INIT_COLORS]:-1} == 1 ]]; then\n'
  dt_emit_current_arrays || return
  printf 'fi\n'
}
dt_cached_init() {
  local shell=$1 file cache=${XDG_CACHE_HOME:-$HOME/.cache}/dots/themes tmp
  dt_theme_id "$DT_THEME" && dt_id "$DT_FLAVOR" || { dt_error 'invalid theme or flavor'; return 1; }
  if [[ -z ${DT_THEME_DIR:-} && ( -d $DT_ROOT/$DT_THEME-$DT_FLAVOR || -d $DT_USER_THEMES/$DT_THEME-$DT_FLAVOR ) ]]; then
    dt_find_theme "$DT_THEME-$DT_FLAVOR" || return
  fi
  dt_fingerprint || return
  file=$cache/$DT_THEME-$DT_FLAVOR-$REPLY.$shell
  if [[ -f $file && ! -L $file ]]; then cat "$file"; return; fi
  # A matching content fingerprint already proves this data was validated.
  local selected_id=${DT_ID:-$DT_THEME}
  [[ $DT_THEME_DIR ]] || selected_id=$DT_THEME
  dt_load "$selected_id" "$DT_FLAVOR" || return
  mkdir -p -- "$cache" || return
  tmp=$(mktemp "$cache/.init.XXXXXXXX") || return
  if dt_emit_init "$shell" > "$tmp"; then
    chmod 600 "$tmp" && mv -f -- "$tmp" "$file" && cat "$file"
  else rm -f -- "$tmp"; return 1; fi
}
dt_json() {
  local name sep=''
  # All identifiers and colors are validated; no arbitrary strings enter JSON.
  printf '{"schema":1,"id":"%s","adapter":"%s","mode":"%s","theme":"%s","flavor":"%s","palette":{' "${DT_ID:-$DT_THEME-$DT_FLAVOR}" "${DT_ADAPTER:-native}" "${DT_MODE:-dark}" "$DT_THEME" "$DT_FLAVOR"
  for name in "${DT_NAMES[@]}"; do printf '%s"%s":"%s"' "$sep" "$name" "${DT_COLORS[$name]}"; sep=,; done
  printf '},"roles":{'
  sep=''
  for name in background foreground muted accent selection error warning info hint; do
    [[ ${DT_SEMANTIC[foreground]:-} ]] || break
    printf '%s"%s":"%s"' "$sep" "$name" "${DT_SEMANTIC[$name]:-${DT_COLORS[${DT_META[roles.$name]}]}}"; sep=,
  done
  printf '},"colors":{'
  sep=''
  # Additive normalized data for consumers that do not load native theme plugins.
  while IFS= read -r name; do
    [[ $name && $name != mode ]] || continue
    printf '%s"%s":"%s"' "$sep" "$name" "${DT_SEMANTIC[$name]}"; sep=,
  done < <(printf '%s\n' "${!DT_SEMANTIC[@]}" | LC_ALL=C sort)
  printf '}}\n'
}

# shellcheck source=render.bash
source "$DT_LIB/render.bash"
# shellcheck source=generation.bash
source "$DT_LIB/generation.bash"
# shellcheck source=discovery.bash
source "$DT_LIB/discovery.bash"
