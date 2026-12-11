#!/usr/bin/env bash
# dots-owned CLI for the adapted git-it engine; see LICENSE.
# shellcheck source-path=SCRIPTDIR
# shellcheck disable=SC2034
set -u
set -o pipefail
export GIT_OPTIONAL_LOCKS=0
LIB=$(cd -- "${BASH_SOURCE[0]%/*}" && pwd) || exit 3
DOTS_LIB_DIR=${DOTS_LIB_DIR:-${LIB%/git}}
source "$LIB/common.bash"
source "$LIB/ui.bash"
source "$LIB/views.bash"
((BASH_VERSINFO[0] >= 5)) || die 3 'requires Bash 5 or newer'
# Named submodule dispatch supplies its starting point before the route. This
# context is local to the report and never participates in selection or Git.
declare +x REPORT_BASE=''
if [[ ${1:-} == --report-base && ${3:-} == submodules-publish ]]; then
    REPORT_BASE=$2; shift 2
fi
CMD=$1; shift
WIKI_ARGS=("$@")
NO_WIKI=0
UPDATE_PACKAGES=0
SCOPED_PUBLISH=0 SCOPE_PATH='' ALL_SUBMODULES=0
[[ $CMD != submodules-publish ]] || { SCOPED_PUBLISH=1; CMD=publish; }
OUTPUT_COMMAND=$CMD
((SCOPED_PUBLISH == 0)) || OUTPUT_COMMAND='submodules publish'
TARGET=${DOTS:-${LIB%/lib/dots/git}}
CONFIG=$(python3 -B "$DOTS_LIB_DIR/profile_config.py" __path git.conf) || exit 2
NO_CONFIG=0 EXPLICIT_CONFIG=0 REMOTE_ARG='' OUTERMOST=0 DRY_RUN=0 ADVANCE=0 ALL=0 YES=0 INIT=0 MESSAGE='' JSON=0 FULL_PATHS=0
OWNERS=() HOST_ALIASES=() STATUS_DIRS=() PUB_DIRS=()
while (($#)); do
    arg=$1; shift
    case $arg in
        --view)
            (($#)) || die 2 '--view requires a value'
            view_select "$1"; shift ;;
        --view=*) view_select "${arg#*=}" ;;
        -s|--short) view_select short ;;
        -v|--verbose) view_select verbose ;;
        -C|--directory|--config|-m|--message)
            (($#)) || die 2 "$arg requires a value"
            case $arg in -C|--directory) TARGET=$1 ;; --config) CONFIG=$1; EXPLICIT_CONFIG=1 ;; *) MESSAGE=$1 ;; esac
            shift ;;
        --all-submodules) ALL_SUBMODULES=1 ;;
        --)
            ((SCOPED_PUBLISH && $# == 1)) && [[ ! $SCOPE_PATH ]] || die 2 'expected one submodule PATH after --'
            SCOPE_PATH=$1; shift ;;
        --no-config) NO_CONFIG=1 ;;
        --no-wiki) NO_WIKI=1 ;;
        --update-packages) UPDATE_PACKAGES=1 ;;
        --json) JSON=1 ;;
        --full-paths) FULL_PATHS=1 ;;
        --dry-run) DRY_RUN=1 ;;
        --all) ALL=1 ;;
        --yes) YES=1 ;;
        --remote) ADVANCE=1 ;;
        --init) INIT=1 ;;
        *)
            if ((SCOPED_PUBLISH)) && [[ $arg != -* && ! $SCOPE_PATH ]]; then SCOPE_PATH=$arg
            else die 2 "unknown argument: $arg"; fi ;;
    esac
done
if ((UPDATE_PACKAGES)); then
    [[ $CMD == publish ]] && ((SCOPED_PUBLISH == 0)) || die 2 '--update-packages requires root git publish'
    command -v python3 >/dev/null 2>&1 || die 3 'package manifest publication requires Python 3'
    exec python3 -B "$LIB/cli.py" "$CMD" "${WIKI_ARGS[@]}"
fi
if ((SCOPED_PUBLISH)); then
    if { [[ ! $SCOPE_PATH ]] && ((ALL_SUBMODULES == 0)); } || { [[ $SCOPE_PATH ]] && ((ALL_SUBMODULES)); }; then
        die 2 'select one registered PATH or --all-submodules'
    fi
    command -v python3 >/dev/null 2>&1 || die 3 'submodule selection requires Python 3'
elif ((ALL_SUBMODULES)); then die 2 '--all-submodules requires git submodules publish'; fi
if [[ $CMD != publish ]] && ((ALL || YES || EXPLICIT_CONFIG || NO_CONFIG)) || [[ $CMD != publish && -n $MESSAGE ]]; then die 2 'publish options require publish'; fi
if [[ $CMD != sync ]] && ((ADVANCE || INIT)); then die 2 'sync options require sync'; fi
[[ $CMD != status || $DRY_RUN == 0 ]] || die 2 'status is already read-only'
command -v git >/dev/null 2>&1 || die 3 'Git is required'
case $(uname -s) in MINGW*|MSYS*|CYGWIN*) die 3 'native Windows Git management is not implemented' ;; esac
[[ -z ${GIT_DIR+x}${GIT_WORK_TREE+x}${GIT_INDEX_FILE+x}${GIT_COMMON_DIR+x} ]] || die 3 'unset Git repository/index redirection variables'
if [[ $CMD == publish && $NO_CONFIG == 0 ]]; then
    if [[ -e $CONFIG ]]; then
        [[ -f $CONFIG && ! -L $CONFIG && -r $CONFIG ]] || die 2 'configuration must be a readable regular file'
        records_cmd git config --no-includes --null --file "$CONFIG" --list 2>/dev/null || die 2 'invalid config'
        for row in "${RECORDS[@]}"; do
            key=${row%%$'\n'*}; value=${row#*$'\n'}
            case $key in
                dots-git.owner) [[ $value == */* && $value != *$'\n'* ]] || die 2 'owner must be host/namespace'; OWNERS+=("$value") ;;
                dots-git.hostalias) [[ $value == *=* ]] || die 2 'hostAlias must be alias=hostname'; HOST_ALIASES+=("$value") ;;
                *) die 2 "unknown configuration key: $key" ;;
            esac
        done
    elif ((EXPLICIT_CONFIG)); then die 2 'configuration does not exist'; fi
fi
source "$LIB/inspect.bash"
text_cmd canonical_dir "$TARGET" 2>/dev/null || die 3 'target must be an existing directory'
repo_root "$REPLY" || die 3 'not inside a Git worktree'
ROOT=$REPLY
if (( ! SCOPED_PUBLISH && ! NO_WIKI )) && [[ -e $ROOT/.dots/wiki.json || -L $ROOT/.dots/wiki.json || $CMD == status && -d $ROOT.wiki ]]; then
    command -v python3 >/dev/null 2>&1 || die 3 'Python 3 is required for associated wiki operations'
    exec python3 -B "$LIB/cli.py" "$CMD" "${WIKI_ARGS[@]}"
fi
colors
view_resolve
# Both CLI frontends share the same human status tree, including --no-wiki.
# Redirected and machine reports retain their original controller and schema.
if [[ $CMD == status && $GIT_VIEW ]]; then exec python3 -B "$LIB/cli.py" "$CMD" "${WIKI_ARGS[@]}"; fi
source "$LIB/../progress.bash"
DOTS_PROGRESS_HUMAN=0
((JSON || DRY_RUN)) || DOTS_PROGRESS_HUMAN=1
if [[ $CMD == status ]]; then
    source "$LIB/status.bash"
    status_main
else
    source "$LIB/operations.bash"
    if [[ $GIT_VIEW ]]; then view_operation_heading
    elif ((!JSON)); then dots::heading "Git $OUTPUT_COMMAND"; fi
    # Headings end on stdout. A separately attached progress tty may still
    # contain a partial line, including after a confirmation on stderr.
    _dots_progress_fresh_line=0
    dots::_progress_stdout_line
    operations_main
fi
