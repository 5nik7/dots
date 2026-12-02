# Called in the current Bash/Zsh so active aliases and functions are visible.
_dots_debug_command() {
  local -a original=("$@")
  while [[ ${1-} == --color=* || ${1-} == --icons=* ]]; do shift; done
  if [[ ${1-} != debug || ${2-} != command ]]; then
    command dots "${original[@]}"
    return $?
  fi
  local mode=${3-}
  case $mode in
    --all|-a|--source|-s|--edit|-e) shift 3 ;;
    *) command dots "${original[@]}"; return $? ;;
  esac
  if [[ ${1-} == -- ]]; then shift
  elif [[ ${1-} == -* ]]; then command dots "${original[@]}"; return $?; fi
  if [[ $# != 1 || ! $1 ]]; then command dots "${original[@]}"; return $?; fi

  local name=$1 metadata
  local -a alias_flags=()
  local -x DOTS_DEBUG_ALIAS_NAME='' DOTS_DEBUG_ALIAS_SHELL='' DOTS_DEBUG_ALIAS_STDIN=''
  local -x DOTS_DEBUG_ALIAS_FILE='' DOTS_DEBUG_ALIAS_LINE=''
  local -x DOTS_DEBUG_FUNCTION_NAME='' DOTS_DEBUG_FUNCTION_FILE='' DOTS_DEBUG_FUNCTION_LINE=''
  local -x DOTS_DEBUG_FUNCTION_SHELL='' DOTS_DEBUG_FUNCTION_STDIN='' DOTS_DEBUG_FUNCTION_AUTOLOAD=''
  if [[ -n ${ZSH_VERSION:-} ]]; then
    # The literal associative lookup never expands the name as a pattern.
    if [[ -o aliases ]]; then
      if (( ${+aliases[$name]} )); then
        DOTS_DEBUG_ALIAS_NAME=$name
        alias_flags=(-L)
      elif (( ${+galiases[$name]} )); then
        DOTS_DEBUG_ALIAS_NAME=$name
        alias_flags=(-Lg)
      fi
      if [[ $DOTS_DEBUG_ALIAS_NAME ]]; then DOTS_DEBUG_ALIAS_SHELL=zsh; fi
    fi
    if (( ${+functions[$name]} )); then
      DOTS_DEBUG_FUNCTION_NAME=$name
      DOTS_DEBUG_FUNCTION_SHELL=zsh
      DOTS_DEBUG_FUNCTION_FILE=${functions_source[$name]-}
      # Resolving a marked autoload in a subshell finds its file without
      # executing the function or changing the caller's autoload state.
      # shellcheck disable=SC2154  # zsh/parameter supplies this associative array.
      if [[ ${functions[$name]} == 'builtin autoload -X'* ]]; then
        DOTS_DEBUG_FUNCTION_AUTOLOAD=1
        DOTS_DEBUG_FUNCTION_FILE=$(builtin autoload -r -- "$name" 2>/dev/null && printf '%s' "${functions_source[$name]-}")
      fi
    fi
  else
    # An equals sign turns Bash's alias query into a definition.
    if [[ $name != *=* ]] && builtin shopt -q expand_aliases && builtin alias -- "$name" >/dev/null 2>&1; then
      DOTS_DEBUG_ALIAS_NAME=$name
      DOTS_DEBUG_ALIAS_SHELL=bash
    fi
    if builtin declare -F -- "$name" >/dev/null; then
      DOTS_DEBUG_FUNCTION_NAME=$name
      DOTS_DEBUG_FUNCTION_SHELL=bash
      metadata=$(builtin shopt -s extdebug; builtin declare -F -- "$name")
      metadata=${metadata#"$name "}
      DOTS_DEBUG_FUNCTION_LINE=${metadata%% *}
      DOTS_DEBUG_FUNCTION_FILE=${metadata#* }
      if [[ $DOTS_DEBUG_FUNCTION_FILE -ef $BASH || $DOTS_DEBUG_FUNCTION_FILE == environment ]]; then
        DOTS_DEBUG_FUNCTION_FILE=''
      fi
    fi
  fi
  # Both shells can retain the spelling passed to source. A relative name
  # cannot identify its original file after a directory change.
  [[ $DOTS_DEBUG_FUNCTION_FILE == /* && -f $DOTS_DEBUG_FUNCTION_FILE ]] || DOTS_DEBUG_FUNCTION_FILE=''
  if [[ -n $DOTS_DEBUG_ALIAS_NAME && ( $mode == --source || $mode == -s ) ]]; then
    DOTS_DEBUG_ALIAS_STDIN=1
    builtin alias "${alias_flags[@]}" -- "$name" | command dots "${original[@]}"
  elif [[ -n $DOTS_DEBUG_FUNCTION_NAME && ! $DOTS_DEBUG_FUNCTION_AUTOLOAD && ( $mode == --source || $mode == -s ) ]]; then
    DOTS_DEBUG_FUNCTION_STDIN=1
    builtin typeset -f -- "$name" | command dots "${original[@]}"
  else
    command dots "${original[@]}"
  fi
}
