# shellcheck shell=bash disable=SC2034
# Presentation-only projections. JSON/events and Git operation order stay owned
# by their existing controllers. No subprocess is started for a file row.
view_select() {
    [[ $1 == default || $1 == short || $1 == verbose ]] || die 2 'view requires default, short or verbose'
    [[ ! ${GIT_VIEW_EXPLICIT:-} || $GIT_VIEW_EXPLICIT == "$1" ]] || die 2 'conflicting Git views; select default, short or verbose'
    GIT_VIEW_EXPLICIT=$1
}
view_resolve() {
    GIT_VIEW=''
    (( ! JSON )) || return 0
    if [[ -t 1 ]] && command -v stty >/dev/null 2>&1; then
        local terminal_rows terminal_columns
        # Preserve stdout's terminal before process substitution redirects it.
        { read -r terminal_rows terminal_columns < <(stty size <&3 2>/dev/null) || :; } 3<&1
        [[ $terminal_columns =~ ^[1-9][0-9]*$ ]] && COLUMNS=$terminal_columns
    fi
    if [[ ${GIT_VIEW_EXPLICIT:-} ]]; then GIT_VIEW=$GIT_VIEW_EXPLICIT
    elif [[ -t 1 || ${DOTS_MENU_CAPTURE:-} == 1 || ${DOTS_ICONS:-} == always || ${DOTS_COLOR:-} == always ]]; then GIT_VIEW=${_DOTS_GIT_VIEW:-default}; fi
}
view_file_label() {
    local xy=$1 view=${2:-$GIT_VIEW} marker state where index
    REPLY=''
    if [[ $view == short ]]; then REPLY=$xy; return; fi
    case $xy in
        '??') REPLY=untracked; return ;; '!!') REPLY=ignored; return ;;
        DD) REPLY='conflict: both deleted'; return ;; AA) REPLY='conflict: both added'; return ;;
        UU) REPLY='conflict: both modified'; return ;; AU) REPLY='conflict: added by us'; return ;;
        UA) REPLY='conflict: added by them'; return ;; UD) REPLY='conflict: deleted by them'; return ;;
        DU) REPLY='conflict: deleted by us'; return ;;
    esac
    for index in 0 1; do
        marker=${xy:index:1}; [[ $marker && $marker != ' ' ]] || continue
        if ((index)); then where=unstaged; else where=staged; fi
        case $marker in M) state=modified ;; A) state=added ;; D) state=deleted ;; R) state=renamed ;;
            C) state=copied ;; T) state='type changed' ;; U) state=unmerged ;; *) state=$marker ;; esac
        REPLY+=${REPLY:+' + '}$where' '$state
    done
    REPLY=${REPLY:-selected}
    [[ $view != verbose ]] || REPLY="$xy $REPLY"
}
view_file_icon() {
    local role fallback
    # Match git_output.file_icon_role; stage affects the label/color, not type.
    case $1 in
        DD|AU|UD|UA|DU|AA|*U*) role=conflict; fallback='' ;;
        '??') role=untracked; fallback='' ;; '!!') role=ignored; fallback='' ;;
        *D*) role=deleted; fallback='' ;; *R*) role=renamed; fallback='' ;;
        *C*) role=copied; fallback='' ;; *A*) role=added; fallback='' ;;
        *T*) role=type_changed; fallback='󰑓' ;; *M*) role=modified; fallback='' ;;
        *) role=selected; fallback='' ;;
    esac
    dots::icon "git.status.$role" "$fallback"
}
# Git styles can include attributes and a background. Structural branches use
# only the foreground of the complete XY group, including indexed/RGB colors.
view_foreground() {
    local style=${1#$'\e['} value part='' i width
    local -a params=()
    REPLY=''
    [[ $1 ]] || return 0
    IFS=';' read -ra params <<< "${style%m}"
    for ((i=0; i<${#params[@]}; i++)); do
        value=${params[i]}
        case $value in
            0|39) part=39 ;;
            3[0-7]|9[0-7]) part=$value ;;
            38|48|58)
                case ${params[i+1]-} in 2) width=5 ;; 5) width=3 ;; *) continue ;; esac
                if [[ $value == 38 ]] && ((i+width<=${#params[@]})); then
                    local IFS=';'; part="${params[*]:i:width}"
                fi
                ((i+=width-1)) ;;
        esac
    done
    printf -v REPLY '\e[%sm' "${part:-39}"
}

view_file() {
    local dir=$1 xy=$2 path=$3 old=${4:-} label display actual=$1/$3 code old_actual=''
    local changed=${5:-0} listed=${6:-}
    view_file_label "$xy"; label=$REPLY
    if [[ $changed == 1 && $GIT_VIEW != short ]]; then
        case ${xy:0:1} in M) label=modified ;; A) label=added ;; D) label=deleted ;; R) label=renamed ;; C) label=copied ;; T) label='type changed' ;; esac
    fi
    display=$path; (( ! FULL_PATHS )) || display=$actual
    if [[ $old ]]; then
        old_actual=$dir/$old
        (( ! FULL_PATHS )) || old=$dir/$old
    fi
    file_status_style "$xy"; code=$REPLY
    if [[ $changed == 1 && ( ${xy:0:1} == M || ${xy:0:1} == T ) ]]; then dots::git_style modified; code=$REPLY; fi
    if [[ $listed == list ]]; then
        local -a DOTS_RESOURCE_SPANS=()
        local item shown item_style glyph
        for item in "$old" "$display"; do
            [[ $item ]] || continue
            if [[ $item == "$display" ]]; then
                [[ ! $old ]] || DOTS_RESOURCE_SPANS+=(' → ' "$DOTS_UI_DIM")
                dots::resource "$actual" "$display"
            else dots::resource "$old_actual" "$old"; fi
            item_style=$DOTS_RESOURCE_STYLE
            dots::text "$item"; shown=$REPLY; glyph=${DOTS_RESOURCE_TEXT%"$shown"}
            [[ ! $glyph ]] || DOTS_RESOURCE_SPANS+=("$glyph" "$item_style")
            dots::_resource_path_spans "$shown" "$item_style"
        done
        local VIEW_SPANS_INDENT=2 VIEW_SPANS_CONTINUATION=4 VIEW_WRAP_GUIDE='' group_fg
        view_foreground "$code"; group_fg=$REPLY
        [[ ${VIEW_FILE_EDGE:-} != '├' ]] || VIEW_WRAP_GUIDE="$group_fg│$DOTS_UI_RESET "
        local -a guide=("${VIEW_FILE_EDGE:-└} " "$group_fg")
        [[ $GIT_VIEW != short ]] || guide+=("[$xy] " "$code")
        view_spans "${guide[@]}" "${DOTS_RESOURCE_SPANS[@]}"
    elif [[ $GIT_VIEW == short ]]; then
        dots::settings
        local old_width=${_DOTS_FORMATTING[label_width]-} old_gap=${_DOTS_FORMATTING[label_gap]-}
        _DOTS_FORMATTING[label_width]=2; _DOTS_FORMATTING[label_gap]=2
        dots::resource_row "$label" "$actual" "$display" '' '' "$code" paths "$old_actual" "$old"
        if [[ $old_width ]]; then _DOTS_FORMATTING[label_width]=$old_width; else unset '_DOTS_FORMATTING[label_width]'; fi
        if [[ $old_gap ]]; then _DOTS_FORMATTING[label_gap]=$old_gap; else unset '_DOTS_FORMATTING[label_gap]'; fi
    else dots::resource_row "$label" "$actual" "$display" '' '' "$code" paths "$old_actual" "$old"; fi
}
# Group existing snapshot/review/change arrays, with no repository queries.
# Keep first-seen state order and within-group file order.
# shellcheck disable=SC2154
view_status_files() {
    local dir=$1 changed=${2:-0} index xy group code label columns=${COLUMNS:-80}
    [[ $columns =~ ^[0-9]+$ ]] || columns=80
    columns=$((10#$columns)); ((columns >= 20)) || columns=20
    local -a groups=() spans=('States  ' "$DOTS_UI_BLUE")
    local -A members=() counts=()
    for ((index=0;index<${#paths[@]};index++)); do
        xy=${codes[index]}
        if [[ ! ${members[$xy]+set} ]]; then groups+=("$xy"); fi
        members[$xy]+="$index "
        counts[$xy]=$((${counts[$xy]:-0}+1))
    done
    dots::style
    local final VIEW_FILE_EDGE
    for group in "${groups[@]}"; do
        # Verbose includes XY on every heading, including conflicts/untracked.
        view_file_label "$group" default; label=$REPLY
        if ((changed)); then
            case ${group:0:1} in M) label=modified ;; A) label=added ;; D) label=deleted ;; R) label=renamed ;; C) label=copied ;; T) label='type changed' ;; esac
        fi
        file_status_style "$group"; code=$REPLY
        if [[ $changed == 1 && ( ${group:0:1} == M || ${group:0:1} == T ) ]]; then dots::git_style modified; code=$REPLY; fi
        if [[ $GIT_VIEW == short ]]; then
            ((${#spans[@]} == 2)) || spans+=(' / ' '')
            spans+=("[$group] (${counts[$group]})" "$code")
            continue
        fi
        [[ $GIT_VIEW != verbose ]] || label="[$group] $label"
        label+=" (${counts[$group]})"
        if [[ $DOTS_UI_INFO != '[i]' ]]; then
            view_file_icon "$group"
            [[ ! $REPLY ]] || label="$REPLY $label"
        fi
        dots::line "$label" "$code" 2 "$columns"
        # Membership consists only of integer array indexes, never path text.
        final=${members[$group]% }; final=${final##* }
        for index in ${members[$group]}; do
            VIEW_FILE_EDGE='├'; [[ $index != "$final" ]] || VIEW_FILE_EDGE='└'
            view_file "$dir" "${codes[index]}" "${paths[index]}" "${oldpaths[index]}" "$changed" list
        done
    done
    if [[ $GIT_VIEW == short ]] && ((${#groups[@]})); then
        local VIEW_SPANS_INDENT=4 VIEW_SPANS_CONTINUATION=12
        view_spans "${spans[@]}"
        for ((index=0;index<${#paths[@]};index++)); do
            VIEW_FILE_EDGE='├'; ((index+1 != ${#paths[@]})) || VIEW_FILE_EDGE='└'
            view_file "$dir" "${codes[index]}" "${paths[index]}" "${oldpaths[index]}" "$changed" list
        done
    fi
}
# Small repository headers retain semantic colors across wrapped spans. File rows
# continue to use the shared resource renderer; no formatting subprocess per row.
view_spans() {
    local columns=${COLUMNS:-80} indent=${VIEW_SPANS_INDENT:-2} text code char size i active=''
    local used=$indent continuation=${VIEW_SPANS_CONTINUATION:-$indent}
    [[ $columns =~ ^[0-9]+$ ]] || columns=80
    columns=$((10#$columns)); ((columns >= 20)) || columns=20
    printf '%*s' "$indent" ''
    while (($#)); do
        text=$1 code=$2; shift 2
        dots::text "$text"; text=$REPLY
        for ((i=0;i<${#text};i++)); do
            char=${text:i:1}; size=1; [[ $char == [\ -~│├└] ]] || size=2
            if ((used+size > columns)); then
                if [[ ${VIEW_WRAP_GUIDE:-} ]]; then
                    printf '%s\n%*s%s' "$DOTS_UI_RESET" "$((continuation-2))" '' "$VIEW_WRAP_GUIDE"
                else printf '%s\n%*s' "$DOTS_UI_RESET" "$continuation" ''; fi
                used=$continuation; active=''
            fi
            if [[ $code != "$active" ]]; then printf '%s%s' "$DOTS_UI_RESET" "$code"; active=$code; fi
            printf '%s' "$char"; ((used+=size))
        done
    done
    printf '%s\n' "$DOTS_UI_RESET"
}
view_status_header() {
    local dir=$1 branch=$2 state=$3 ahead=$4 behind=$5 label
    local repo_code branch_code state_code ahead_code behind_code
    repo_label "$dir"; display "$REPLY"; label=$REPLY
    repo_presentation_style "$dir"; repo_code=$REPLY
    repo_identity_label "$dir" "$label"; label=$REPLY
    if [[ ! $branch && ( $state == missing || $state == blocked ) ]]; then branch=unavailable; fi
    branch=${branch:-unborn}
    if [[ $branch == 'detached '* ]]; then dots::git_style detached; else dots::git_style branch; fi
    branch_code=$REPLY; branch_identity_label "$branch"; display "$REPLY"; branch=$REPLY
    dots::git_style "$state"; state_code=$REPLY
    dots::git_style ahead; ahead_code=$REPLY
    dots::git_style behind; behind_code=$REPLY
    if [[ $ahead == null ]]; then
        view_spans "$label" "$repo_code" "  $branch" "$branch_code" "  $state" "$state_code" '  tracking unknown (cached)' "$DOTS_UI_DIM"
    else
        view_spans "$label" "$repo_code" "  $branch" "$branch_code" "  $state" "$state_code" "  $ahead ahead" "$ahead_code" " / $behind behind (cached)" "$behind_code"
    fi
}
# Width of one sanitized character in a boxed field. Combining marks occupy
# no column, while wide CJK and emoji occupy two.
view_cell_width() {
    local code
    printf -v code '%d' "'$1"
    if (( code>=768 && code<=879 || code>=65024 && code<=65039 )); then REPLY=0
    elif (( code>=4352 && code<=4447 || code>=11904 && code<=42191 || code>=44032 && code<=55203 ||
            code>=63744 && code<=64255 || code>=65281 && code<=65376 || code>=127744 && code<=129791 )); then REPLY=2
    else REPLY=1; fi
}

# Labels and values are separate from their ANSI styles throughout wrapping.
view_fields_box() {
    local -a fields=("$@")
    local indent=${VIEW_BOX_INDENT:-0} columns=${COLUMNS:-80} labels=0 longest=0 width cells
    local key value char i j line edge border_style='' prefix style remaining
    [[ $columns =~ ^[1-9][0-9]*$ ]] || columns=80
    dots::style
    [[ ! $DOTS_UI_RESET ]] || printf -v border_style '\e[%sm' "${_DOTS_STYLE_COLORS[git_guide]:-90}"
    for ((i=0; i<${#fields[@]}; i+=2)); do
        key=${fields[i]}
        (( labels >= ${#key} )) || labels=${#key}
        dots::text "${fields[i+1]}"; value=$REPLY; fields[i+1]=$value
        cells=${#value}
        if [[ $value == *[!\ -~]* ]]; then
            cells=0
            for ((j=0; j<${#value}; j++)); do view_cell_width "${value:j:1}"; ((cells+=REPLY)); done
        fi
        (( longest >= cells )) || longest=$cells
    done
    width=$((10#$columns-indent-labels-6))
    if ((width < 2)); then
        for ((i=0; i<${#fields[@]}; i+=2)); do dots::row "${fields[i]}" "${fields[i+1]}"; done
        return
    fi
    (( width <= longest )) || width=$longest
    printf -v edge '%*s' "$((labels+width+4))" ''; edge=${edge// /─}
    printf -v prefix '%*s' "$indent" ''
    printf '%s%s┌%s┐%s\n' "$prefix" "$border_style" "$edge" "$DOTS_UI_RESET"
    for ((i=0; i<${#fields[@]}; i+=2)); do
        key=${fields[i]} value=${fields[i+1]} line='' cells=0 style=''
        case $key in
            Branch|Target) dots::git_style branch; style=$REPLY ;;
            Root|Path) style=${VIEW_PATH_STYLE:-} ;;
            Result) style=${VIEW_RESULT_STYLE:-} ;;
        esac
        remaining=$value
        while [[ $remaining ]] || [[ $key ]]; do
            if [[ $remaining != *[!\ -~]* ]]; then
                line=${remaining:0:width}; cells=${#line}; remaining=${remaining:cells}
            else
                line='' cells=0
                for ((j=0; j<${#remaining}; j++)); do
                    char=${remaining:j:1}; view_cell_width "$char"
                    if ((cells && cells+REPLY>width)); then break; fi
                    line+=$char; ((cells+=REPLY))
                done
                remaining=${remaining:j}
            fi
            printf '%s%s│%s %s%-*s%s  %s%s%s%*s %s│%s\n' "$prefix" "$border_style" "$DOTS_UI_RESET" "$DOTS_UI_BLUE" "$labels" "$key" "$DOTS_UI_RESET" "$style" "$line" "$DOTS_UI_RESET" "$((width-cells))" '' "$border_style" "$DOTS_UI_RESET"
            key=''
        done
    done
    printf '%s%s└%s┘%s\n' "$prefix" "$border_style" "$edge" "$DOTS_UI_RESET"
}

view_operation_heading() {
    local base=${REPORT_BASE:-$ROOT} branch label role repo_style branch_style
    local VIEW_SPANS_INDENT=0 mode VIEW_PATH_STYLE
    local -a fields
    printf '\n'
    if ((SCOPED_PUBLISH)); then
        role=branch
        if text_cmd git -C "$base" symbolic-ref --quiet --short HEAD 2>/dev/null; then branch=$REPLY
        elif text_cmd git -C "$base" rev-parse --short HEAD 2>/dev/null; then branch=$REPLY; role=detached
        else branch=unborn; fi
        repo_presentation_style "$base"; repo_style=$REPLY
        repo_label "$base"; repo_identity_label "$base" "$REPLY"; label=$REPLY
        dots::git_style "$role"; branch_style=$REPLY
        branch_identity_label "$branch"; view_spans "$label" "$repo_style" " $REPLY" "$branch_style"
    fi
    dots::heading "Git $OUTPUT_COMMAND"
    if [[ $CMD == sync ]]; then
        if ((ADVANCE)); then mode='Configured submodule branches'; else mode='Pinned submodules'; fi
    elif ((ALL)); then mode='Tracked and untracked changes'
    else mode='Staged changes'; fi
    dots::resource "$ROOT" "$ROOT" dir; VIEW_PATH_STYLE=$DOTS_RESOURCE_STYLE
    label=$ROOT
    if ((!FULL_PATHS)); then dots::path "$label"; label=$REPLY; fi
    fields=(Root "$label" Mode "$mode")
    (( !DRY_RUN )) || fields+=(Preview 'Local only; no network or writes')
    view_fields_box "${fields[@]}"
}

view_metadata() {
    local dir=$1 REMOTE URL PROTOCOL HOST OWNER REPO OWNED HOST_ICON SAFE_URL REMOTE_ARG=''
    local BRANCH UP_REMOTE UP_REF TRACKING
    presentation_config
    local -a OWNERS=("${PRESENTATION_OWNERS[@]}") HOST_ALIASES=("${PRESENTATION_ALIASES[@]}")
    dots::resource "$dir" "$dir" dir
    local VIEW_PATH_STYLE=$DOTS_RESOURCE_STYLE VIEW_BOX_INDENT=2
    local -a fields=(Path "$DOTS_RESOURCE_TEXT")
    if text_cmd git -C "$dir" rev-parse --verify HEAD 2>/dev/null; then fields+=(HEAD "$REPLY"); else fields+=(HEAD unborn); fi
    if upstream "$dir"; then fields+=(Upstream "$TRACKING"); else fields+=(Upstream unavailable); fi
    if select_remote "$dir"; then
        parse_url "$URL"
        fields+=(Remote "$REMOTE" URL "$SAFE_URL" Owner "${OWNER:-unavailable}")
        if ((${#OWNERS[@]})); then fields+=(Owned "$OWNED"); else fields+=(Owned unavailable); fi
    fi
    view_fields_box "${fields[@]}"
}
declare -A VIEW_FILES=() VIEW_PREVIEWS=() VIEW_RENAMES=()
VIEW_LAST_REPO=''
view_event() {
    local dir=$1 state=$2 detail=$3 file=${4:-} xy=${5:-} key label role code VIEW_BOX_INDENT=2
    key=$dir/$file
    # Publication records every selected event, then renders the complete batch.
    if [[ $state == selected && ${VIEW_DEFER_SELECTED:-0} == 1 ]]; then return 0; fi
    if [[ $file && ${VIEW_FILES[$key]:-} && $state != blocked && $state != failed && $state != pending ]]; then
        [[ $GIT_VIEW != verbose ]] || view_fields_box "$state" "$detail"
        return 0
    fi
    [[ ! $file ]] || VIEW_FILES[$key]=1
    if [[ $state == unchanged && ${VIEW_PREVIEWS[$dir]:-} && $GIT_VIEW != verbose ]]; then return 0; fi
    [[ $state != planned && $state != unchanged ]] || VIEW_PREVIEWS[$dir]=1
    repo_label "$dir"; repo_presentation_style "$dir"; code=$REPLY
    repo_label "$dir"; repo_identity_label "$dir" "$REPLY"; display "$REPLY"; label=$REPLY
    if [[ $file ]]; then
        [[ $VIEW_LAST_REPO == "$dir" ]] || dots::line "$label" "$code" 2 "${COLUMNS:-80}"
        view_file "$dir" "$xy" "$file" "${VIEW_RENAMES[$key]:-}"
        case $state in blocked|failed|pending) view_fields_box Details "$detail" ;; esac
    else
        case $state in blocked|failed) role=blocked ;; published|updated|unchanged) role=clean ;; *) role=modified ;; esac
        dots::git_style "$role"; view_spans "$label" "$code" "  $state" "$REPLY"
        case $state in
            planned)
                if [[ $CMD == publish && ${VIEW_PLAN_FIELDS[0]:-} ]]; then view_fields_box "${VIEW_PLAN_FIELDS[@]}"
                else view_fields_box Plan "$detail"; fi ;;
            blocked|failed) view_fields_box Reason "$detail" ;;
            pending|cancelled|skipped) view_fields_box Details "$detail" ;;
            *) [[ $GIT_VIEW != verbose ]] || view_fields_box Details "$detail" ;;
        esac
        if [[ $GIT_VIEW == verbose && $state == planned ]] && repo_root "$dir" && [[ $REPLY == "$dir" ]]; then view_metadata "$dir"; fi
    fi
    VIEW_LAST_REPO=$dir
}

# A post-update report from actual commits, never an operation event or preview.
view_changes() {
    [[ ${GIT_VIEW:-} ]] || return 0
    local dir=$1 before=$2 after status old new i
    text_cmd git -C "$dir" rev-parse HEAD || { view_fields_box Files 'Change list unavailable; inspect the repository history.'; return 0; }; after=$REPLY
    [[ $before != "$after" ]] || return 0
    records_cmd git -C "$dir" diff --no-ext-diff --no-textconv --name-status -z --find-renames "$before" "$after" -- || { view_fields_box Files 'Change list unavailable; inspect the repository history.'; return 0; }
    local -a changes=("${RECORDS[@]}") paths=() codes=() oldpaths=()
    dots::progress_stop
    for ((i=0;i<${#changes[@]};i++)); do
        status=${changes[i]}; ((i+=1)); old=${changes[i]}; new=$old
        if [[ $status == R* || $status == C* ]]; then ((i+=1)); new=${changes[i]}; else old=''; fi
        paths+=("$new"); codes+=("${status:0:1} "); oldpaths+=("$old")
    done
    view_status_files "$dir" 1
}

# Verbose phase evidence remains available even with transient progress off.
view_phase() {
    dots::progress_stop
    if [[ ${GIT_VIEW:-} == verbose ]]; then _dots_progress_fresh_line=0; dots::row Phase "$1" >&2
    else dots::progress_external "$1"; fi
}
