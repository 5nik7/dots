# Shared by generated Bash and Zsh initialization.
if [[ ${_DOTS_THEME_COLOR_NAMES+x} ]]; then
  for _DOTS_THEME_COLOR in "${_DOTS_THEME_COLOR_NAMES[@]-}"; do [[ -z $_DOTS_THEME_COLOR ]] || unset "$_DOTS_THEME_COLOR"; done
else
  for _DOTS_THEME_COLOR in "${catppuccin_palette[@]-}"; do [[ -z $_DOTS_THEME_COLOR ]] || unset "$_DOTS_THEME_COLOR"; done
fi
unset _DOTS_THEME_COLOR
[[ ${esc-} == $'\033' ]] || declare -g esc=$'\033'
[[ ${ESC-} == $'\033' ]] || declare -g ESC=$'\033'
[[ ${rst-} == $'\033[0m' ]] || declare -g rst=$'\033[0m'
[[ ${RST-} == $'\033[0m' ]] || declare -g RST=$'\033[0m'
