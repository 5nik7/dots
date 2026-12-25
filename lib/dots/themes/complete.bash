# Data-only palette completion. Never execute a theme or generated command.
dt_palette_candidates() {
  local target=$1 family flavor='' token name id='' previous='' color='' action='' view=colors output='' fmt='' all=''
  local DOTS_CANDIDATE_TYPE=value
  shift
  dt_family_index || return
  if [[ ${DT_ID_FAMILIES[$target]:-} ]]; then
    family=${DT_ID_FAMILIES[$target]} flavor=${DT_ID_FLAVORS[$target]}
  elif [[ ${DT_FAMILY_DIRS[$target]:-} ]]; then family=$target
  else return 0; fi
  # Prefer a matching first flavor over newly visible shared names
  # (for example rose-pine da<Tab> means dawn). --color always names a color.
  if [[ ! $flavor && -n ${DOTS_CURRENT:-} && $# == 0 ]]; then
    dt_family_flavors "$family"
    local matched=0
    for name in "${DT_FAMILY_FLAVORS[@]}"; do
      if [[ $name == "$DOTS_CURRENT"* ]]; then dots_candidate "$name"; matched=1; fi
    done
    (( ! matched )) || return 0
  fi
  for token; do
    case $previous in
      -f|--flavor) flavor=$token; previous=''; continue ;;
      -c|--color) color=$token; previous=''; continue ;;
      -F|--format) fmt=$token; previous=''; continue ;;
    esac
    case $token in
      -f|--flavor|-c|--color|-F|--format|--completion|completion) previous=$token ;;
      set|init|--init) action=$token ;;
      --styles|--syntax|--native) view=${token#--} ;;
      --flavor=*) flavor=${token#*=} ;;
      --format=*) fmt=${token#*=} ;;
      --raw|-r|--array|-a) output=$token ;;
      --all) all=1 ;;
      --icons=*|--color=*|show|color|-v|--verbose|--dry-run|--background) ;;
      *) if [[ ${DT_FAMILY_VARIANTS[$family:$token]:-} ]]; then flavor=$token; elif [[ $color ]]; then fmt=$token; else color=$token; fi ;;
    esac
  done
  case $previous in
    --completion|completion) for name in bash zsh fish powershell; do dots_candidate "$name"; done; return ;;
    -F|--format) for name in "${DT_FORMATS[@]}"; do dots_candidate "$name"; done; return ;;
    -f|--flavor) dt_family_flavors "$family"; for name in "${DT_FAMILY_FLAVORS[@]}"; do dots_candidate "$name"; done; return ;;
  esac
  if [[ $action == set ]]; then
    for name in --dry-run --background --verbose -v --help; do dots_candidate "$name" '' option; done; return
  elif [[ $action ]]; then return; fi
  if [[ ! $previous ]]; then
    if [[ ! $color && ! $all ]]; then
      if [[ ! $flavor ]]; then
        dt_family_flavors "$family"
        for name in "${DT_FAMILY_FLAVORS[@]}"; do dots_candidate "$name"; done
      fi
      for name in --all --flavor -f; do dots_candidate "$name" '' option; done
    fi
    [[ $view != styles && $view != syntax ]] || return 0
    if [[ ! $output ]]; then for name in --raw --array -r -a; do dots_candidate "$name" '' option; done; fi
    if [[ ! $fmt ]]; then for name in --format -F; do dots_candidate "$name" '' option; done; fi
    if [[ $color ]]; then
      if [[ ! $fmt ]]; then for name in "${DT_FORMATS[@]}"; do dots_candidate "$name"; done; fi
      return 0
    fi
    if [[ $view == colors ]]; then
      dots_candidate --native '' option
      if [[ ! $output && ! $fmt ]]; then
        for name in --styles --syntax; do dots_candidate "$name" '' option; done
        if [[ ! $all ]]; then for name in set init; do dots_candidate "$name" '' command; done; fi
      fi
    fi
    for name in show color; do dots_candidate "$name" '' command; done
    for name in --color=auto --color=always --color=never --color=none --help --color -c --completion; do dots_candidate "$name" '' option; done
  fi
  if dt_family_pick "$family" "$flavor" 2>/dev/null; then
    id=$REPLY
    if [[ $view != native ]] && dt_load "$id" 2>/dev/null; then
      for name in "${!DT_SEMANTIC[@]}"; do
        [[ $name == mode || -n ${DT_COLORS[$name]:-} ]] || dots_candidate "$name"
      done
    else dt_load_native "$id" 2>/dev/null || return 0; fi
    for name in "${DT_NAMES[@]}"; do dots_candidate "$name"; done
  fi
}
