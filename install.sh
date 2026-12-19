#!/bin/sh
# Standalone entry. Keep bootstrap.sh byte-identical for existing download URLs.
# sh parses the whole group before running it, even when reading from a pipe.
{
set -eu

bootstrap_error() { printf 'dots bootstrap: %s\n' "$*" >&2; exit 1; }
bootstrap_usage_error() { printf 'dots bootstrap: %s\n' "$*" >&2; exit 2; }
bootstrap_confirm() {
    [ "$bootstrap_yes" = 1 ] && return 0
    [ "$bootstrap_noninteractive$bootstrap_json" = 00 ] && [ -t 0 ] ||
        bootstrap_error 'preparation requires --yes when noninteractive; use --dry-run first'
    printf '%s [y/N] ' "$1" >&2
    IFS= read -r bootstrap_answer || return 1
    case $bootstrap_answer in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}
bootstrap_python() {
    command -v python3 >/dev/null 2>&1 &&
        python3 -I -B -c 'import sys;sys.exit(sys.version_info < (3,11))' >/dev/null 2>&1
}
bootstrap_bash() {
    command -v bash >/dev/null 2>&1 &&
        BASH_ENV='' bash --noprofile --norc -c '((BASH_VERSINFO[0] > 4 || BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 4))' >/dev/null 2>&1
}
bootstrap_valid() {
    for file in install.sh bin/dots lib/dots/files/install.py; do
        [ -f "$1/$file" ] && [ ! -L "$1/$file" ] || return 1
    done
}
bootstrap_detect() {
    # Match lib/dots/platform_info.py before Python is available.
    prefix=${TERMUX__PREFIX:-${PREFIX:-}}
    case $prefix in
        */com.termux/files/usr) bootstrap_platform=termux ;;
        */usr) [ -z "${TERMUX_VERSION:-}" ] || bootstrap_platform=termux ;;
    esac
    system=$(uname -s 2>/dev/null || :)
    case $system in
        Linux|Android) ;;
        MSYS*|MINGW*|CYGWIN*|Windows*) bootstrap_error 'use install.ps1 from native Windows PowerShell' ;;
        '') [ "$bootstrap_platform" = termux ] || bootstrap_error 'cannot identify the operating system' ;;
        *) bootstrap_error 'install.sh supports Termux, Linux and WSL' ;;
    esac
    [ "$bootstrap_platform" != termux ] || return 0
    kernel=$(uname -r 2>/dev/null || :)
    case $kernel in *[Mm][Ii][Cc][Rr][Oo][Ss][Oo][Ff][Tt]*) bootstrap_platform=wsl ;; esac
    [ -z "${WSL_INTEROP:-}${WSL_DISTRO_NAME:-}" ] || bootstrap_platform=wsl
}
bootstrap_find_manager() {
    if [ "$bootstrap_platform" = termux ]; then
        if command -v pkg >/dev/null 2>&1; then bootstrap_manager=pkg; fi
        return
    fi
    # Read distribution evidence as data. Never source os-release.
    distro='' family=''
    [ -r /etc/os-release ] || return 0
    while IFS='=' read -r key value; do
        value=${value#\"}; value=${value%\"}; value=${value#\'}; value=${value%\'}
        case $key in ID) distro=$value ;; ID_LIKE) family=$value ;; esac
    done </etc/os-release
    for candidate in $distro $family; do
        case $candidate in
            debian|ubuntu) manager=apt-get ;;
            fedora|rhel|centos) manager=dnf; command -v dnf >/dev/null 2>&1 || manager=dnf5 ;;
            arch|manjaro) manager=pacman ;;
            void) manager=xbps-install ;;
            *) continue ;;
        esac
        if command -v "$manager" >/dev/null 2>&1; then bootstrap_manager=$manager; return; fi
    done
}

bootstrap_source=https://github.com/5nik7/dots.git
bootstrap_ref=main
bootstrap_destination=
bootstrap_yes=0 bootstrap_dry=0 bootstrap_offline=0 bootstrap_noninteractive=0 bootstrap_json=0
bootstrap_runtime=0 bootstrap_setup=0 bootstrap_git=0 bootstrap_help=0 bootstrap_sources=0
bootstrap_platform=linux bootstrap_manager='' bootstrap_dependencies=''
bootstrap_interactive=0 bootstrap_stream=1

# Rotate the original arguments exactly once, preserving every forwarded value.
remaining=$#
while [ "$remaining" -gt 0 ]; do
    option=$1; shift; remaining=$((remaining-1))
    case $option in
        --destination|--source|--ref)
            [ "$remaining" -gt 0 ] && [ -n "$1" ] || bootstrap_usage_error "missing value for $option"
            case $option in --destination) bootstrap_destination=$1 ;; --source) bootstrap_source=$1 ;; --ref) bootstrap_ref=$1 ;; esac
            shift; remaining=$((remaining-1)); bootstrap_setup=1; continue ;;
        --bootstrap) continue ;;
        --runtime-only) bootstrap_runtime=1; continue ;;
        --yes|-y) bootstrap_yes=1; option=--yes ;;
        --dry-run) bootstrap_dry=1 ;;
        --offline) bootstrap_offline=1 ;;
        --non-interactive) bootstrap_noninteractive=1 ;;
        --interactive) bootstrap_interactive=1; bootstrap_setup=1 ;;
        --json) bootstrap_json=1 ;;
        --help|-h) bootstrap_help=1 ;;
        --with-dependencies|--no-dependencies)
            [ -z "$bootstrap_dependencies" ] || [ "$bootstrap_dependencies" = "$option" ] ||
                bootstrap_usage_error 'conflicting dependency options'
            bootstrap_dependencies=$option; bootstrap_setup=1 ;;
        --component|--resource|--with-source|--packages|--fonts|--font-target|--color|--icons)
            [ "$remaining" -gt 0 ] || bootstrap_usage_error "missing value for $option"
            case $1 in -*) bootstrap_usage_error "missing value for $option (use $option=VALUE for a leading dash)" ;; esac
            if [ "$option" = --with-source ]; then
                bootstrap_sources=1
                case $1 in termux|windows) ;; *) bootstrap_git=1 ;; esac
            fi
            bootstrap_setup=1
            value=$1; shift; remaining=$((remaining-1))
            set -- "$@" "$option" "$value"; continue ;;
        --with-source=termux|--with-source=windows) bootstrap_sources=1; bootstrap_setup=1 ;;
        --update|--with-source=*) bootstrap_sources=1; bootstrap_git=1; bootstrap_setup=1 ;;
        --component=*|--resource=*|--packages=*|--fonts=*|--font-target=*|--color=*|--icons=*|\
        --verbose|-v|--no-backup|--no-clear|--no-logo|--save-choices) bootstrap_setup=1 ;;
        *) bootstrap_usage_error 'unknown installer argument; use --help' ;;
    esac
    set -- "$@" "$option"
done
if [ "$bootstrap_help" = 1 ]; then
    printf '%s\n' 'Usage: install.sh [--destination PATH] [--source HTTPS_OR_LOCAL_REPO] [--ref REF]' \
        '                  [--dry-run] [--yes] [--offline] [--json] [INSTALLER OPTIONS...]' \
        '       install.sh --runtime-only [--dry-run] [--yes] [--offline] [--json]' \
        'Defaults to this checkout or public Dots main in ~/dots.' \
        'Use --with-dependencies or --no-dependencies to override setup preferences.' \
        'Runtime-only checks Python 3.11+ and Bash 4.4+ without checkout or setup.'
fi
if [ "$bootstrap_runtime$bootstrap_setup" = 11 ]; then
    bootstrap_usage_error '--runtime-only cannot be combined with checkout or setup options'
fi
if [ "$bootstrap_interactive" = 1 ] && [ "$bootstrap_yes$bootstrap_noninteractive$bootstrap_dry$bootstrap_json" != 0000 ]; then
    bootstrap_usage_error '--interactive conflicts with batch or preview options'
fi
[ "$bootstrap_sources$bootstrap_offline" != 11 ] || bootstrap_usage_error '--offline cannot update or acquire sources'

bootstrap_existing=0
if [ "$bootstrap_runtime" = 0 ]; then
    # A streamed sh has no script directory. Never treat its cwd as a checkout.
    case ${0##*/} in
        *.sh)
            bootstrap_stream=0
            case $0 in */*) here=${0%/*} ;; *) here=. ;; esac
            here=$(CDPATH='' cd -- "${here:-/}" && pwd -P)
            if [ -z "$bootstrap_destination" ] && bootstrap_valid "$here"; then bootstrap_destination=$here; fi ;;
    esac
    bootstrap_destination=${bootstrap_destination:-"$HOME/dots"}
    case $bootstrap_destination in \~/*) bootstrap_destination=$HOME/${bootstrap_destination#\~/} ;; /*) ;; *) bootstrap_destination=$PWD/$bootstrap_destination ;; esac
    case $bootstrap_source in
        https://*)
            authority=${bootstrap_source#https://}; authority=${authority%%/*}
            case $authority in ''|*@*|*\\*) bootstrap_error 'source must be HTTPS without credentials' ;; esac
            case $bootstrap_source in *\?*|*\#*) bootstrap_error 'source must not contain URL parameters' ;; esac ;;
        /*) ;;
        *) bootstrap_error 'source must be an HTTPS URL or absolute local repository path' ;;
    esac
    case $bootstrap_ref in ''|-*|*:*|*[[:space:][:cntrl:]]*) bootstrap_error 'invalid bootstrap ref' ;; esac
    case $bootstrap_source$bootstrap_destination in *[[:cntrl:]]*) bootstrap_error 'bootstrap paths must not contain control characters' ;; esac
    if [ -e "$bootstrap_destination" ] || [ -L "$bootstrap_destination" ]; then
        if [ -L "$bootstrap_destination" ] || ! bootstrap_valid "$bootstrap_destination"; then
            bootstrap_error 'destination is occupied by something other than a Dots checkout'
        fi
        bootstrap_existing=1
    else
        bootstrap_git=1
    fi
fi
if [ "$bootstrap_help" = 1 ]; then
    if [ "$bootstrap_existing" = 1 ] && bootstrap_python; then
        DOTS=$bootstrap_destination; export DOTS
        exec python3 -B "$DOTS/lib/dots/files/install.py" install "$@"
    fi
    exit 0
fi
if [ "$bootstrap_stream$bootstrap_yes$bootstrap_dry$bootstrap_noninteractive$bootstrap_json" = 10000 ] &&
    [ ! -t 0 ] && [ -t 2 ] && ( : </dev/tty ) 2>/dev/null; then
    exec </dev/tty
fi
bootstrap_detect
bootstrap_missing=
bootstrap_python || bootstrap_missing="$bootstrap_missing python3"
bootstrap_bash || bootstrap_missing="$bootstrap_missing bash"
if [ "$bootstrap_git" = 1 ] && ! command -v git >/dev/null 2>&1; then bootstrap_missing="$bootstrap_missing git"; fi
if [ -n "$bootstrap_missing" ] || [ "$bootstrap_dry" = 1 ]; then bootstrap_find_manager; fi
if [ "$bootstrap_dry" = 1 ] && { [ "$bootstrap_existing" = 0 ] || [ -n "$bootstrap_missing" ]; }; then
    if [ "$bootstrap_json" = 1 ]; then
        bootstrap_python || bootstrap_error 'JSON bootstrap preview needs Python 3.11+; plain --dry-run is available without it'
        python3 -I -B -c 'import json,sys;print(json.dumps(dict(schema=1,status="planned",destination=sys.argv[1],source=sys.argv[2],ref=sys.argv[3],missing=sys.argv[4].split(),manager=sys.argv[5] or None,platform=sys.argv[6],runtime_only=sys.argv[7]=="1")))' \
            "$bootstrap_destination" "$bootstrap_source" "$bootstrap_ref" "$bootstrap_missing" "$bootstrap_manager" "$bootstrap_platform" "$bootstrap_runtime"
    else
        printf 'Dots bootstrap\n  Platform: %s\n' "$bootstrap_platform"
        if [ "$bootstrap_runtime" = 0 ]; then
            printf '  Checkout: %s\n  Source: %s\n  Ref: %s\n' "$bootstrap_destination" "$bootstrap_source" "$bootstrap_ref"
        fi
        printf '  Missing:%s\n  Manager: %s\n  No changes made.\n' "$bootstrap_missing" "${bootstrap_manager:-manual prerequisites}"
    fi
    exit 0
fi
if [ -n "$bootstrap_missing" ]; then
    [ "$bootstrap_offline" = 0 ] && [ "$bootstrap_dependencies" != --no-dependencies ] ||
        bootstrap_error "preinstalled prerequisites required:$bootstrap_missing"
    [ -n "$bootstrap_manager" ] || bootstrap_error "install the missing prerequisites explicitly:$bootstrap_missing"
    bootstrap_privilege=
    if [ "$bootstrap_platform" != termux ] && [ "$(id -u)" != 0 ]; then
        command -v sudo >/dev/null 2>&1 || bootstrap_error 'package preparation needs an administrator; install the listed prerequisites and retry'
        bootstrap_privilege=sudo
    fi
    bootstrap_packages=
    for tool in $bootstrap_missing; do
        package=$tool
        case $bootstrap_manager:$tool in pkg:python3|pacman:python3) package=python ;; esac
        bootstrap_packages="$bootstrap_packages $package"
    done
    printf 'Prepare %s prerequisites using %s%s:%s\n' "$bootstrap_platform" "${bootstrap_privilege:+sudo }" "$bootstrap_manager" "$bootstrap_packages" >&2
    bootstrap_confirm 'Install these prerequisites? Package changes remain if later setup fails.' || exit 130
    # Only fixed package names from the checks above are word-split.
    # shellcheck disable=SC2086
    case $bootstrap_manager in
        pkg) pkg install -y $bootstrap_packages >&2 ;;
        apt-get) $bootstrap_privilege apt-get update >&2; $bootstrap_privilege apt-get install --no-install-recommends -y $bootstrap_packages >&2 ;;
        dnf|dnf5) $bootstrap_privilege "$bootstrap_manager" install -y $bootstrap_packages >&2 ;;
        pacman) $bootstrap_privilege pacman -S --needed --noconfirm $bootstrap_packages >&2 ;;
        xbps-install) $bootstrap_privilege xbps-install -S -y $bootstrap_packages >&2 ;;
    esac
    bootstrap_python || bootstrap_error 'Python 3.11+ is still unavailable; prerequisite changes have been retained'
    bootstrap_bash || bootstrap_error 'Bash 4.4+ is still unavailable; prerequisite changes have been retained'
    [ "$bootstrap_git" = 0 ] || command -v git >/dev/null 2>&1 || bootstrap_error 'Git is still unavailable'
fi
if [ "$bootstrap_runtime" = 1 ]; then
    if [ "$bootstrap_json" = 1 ]; then printf '%s\n' '{"schema":1,"status":"complete","runtime_only":true}'; fi
    exit 0
fi
if [ "$bootstrap_existing" = 0 ]; then
    [ "$bootstrap_offline" = 0 ] || bootstrap_error 'offline bootstrap requires an existing checkout'
    printf 'Acquire %s at %s into %s\n' "$bootstrap_source" "$bootstrap_ref" "$bootstrap_destination" >&2
    bootstrap_confirm 'Fetch this checkout and continue into setup?' || exit 130
    python3 -I -B - "$bootstrap_destination" "$bootstrap_source" "$bootstrap_ref" "$(command -v git)" <<'PY'
# Shared with install.ps1. No shell interpolation or Git hooks in the staged checkout.
import ctypes, json, os, pathlib, subprocess, sys, tempfile

destination = pathlib.Path(sys.argv[1]).absolute()
source, ref, executable = sys.argv[2:]
protocol = 'https' if source.startswith('https://') else 'file'
if protocol not in os.environ.get('GIT_ALLOW_PROTOCOL', protocol).split(':'):
    raise SystemExit('dots bootstrap: Git transport disabled')
if destination.exists() or destination.is_symlink():
    raise SystemExit('dots bootstrap: destination became occupied')
destination.parent.mkdir(parents=True, exist_ok=True)
stage = pathlib.Path(tempfile.mkdtemp(prefix='.' + destination.name + '.bootstrap-', dir=destination.parent))
journal = stage / 'journal.json'

def record(status, **extra):
    pending = stage / 'journal.next'
    with pending.open('w', encoding='utf-8') as stream:
        json.dump(dict(schema=1, status=status, destination=str(destination), source=source, ref=ref, **extra), stream)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(pending, journal)

env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
env.update(GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never', GIT_CONFIG_NOSYSTEM='1',
           GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL=protocol, GIT_LFS_SKIP_SMUDGE='1')

def git(*args):
    command = [executable, '-c', 'core.hooksPath=' + str(stage / 'no-hooks'),
               '-c', 'submodule.recurse=false', '-c', 'credential.helper=', *args]
    try:
        return subprocess.check_output(command, env=env, cwd=stage, stderr=subprocess.PIPE,
                                       stdin=subprocess.DEVNULL, timeout=180).decode().strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        raise ValueError('Git acquisition failed; retained journal: ' + str(journal)) from error

record('preparing')
try:
    checkout = stage / 'checkout'
    git('init', '--', str(checkout))
    git('-C', str(checkout), 'remote', 'add', 'origin', source)
    git('-C', str(checkout), 'fetch', '--depth=1', '--no-tags', '--no-recurse-submodules', 'origin', ref)
    branch = ref.removeprefix('refs/heads/')
    tracking = 'refs/remotes/origin/' + branch
    if git('-C', str(checkout), 'branch', '--remotes', '--list', '--format=%(refname)', tracking.removeprefix('refs/remotes/')) == tracking:
        git('-C', str(checkout), 'checkout', '--track', '-b', branch, tracking)
    else:
        git('-C', str(checkout), 'checkout', '--detach', 'FETCH_HEAD')
    commit = git('-C', str(checkout), 'rev-parse', 'HEAD')
    names = ('install.ps1', 'bin/dots.ps1', 'lib/dots/files/entry.ps1') if os.name == 'nt' else ('install.sh', 'bin/dots', 'bin/dots.ps1')
    for name in (*names, 'lib/dots/files/install.py'):
        path = checkout / name
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(checkout.resolve()):
            raise ValueError('acquired source lacks the Dots setup layout')
    record('prepared', commit=commit)
    if os.name == 'nt':
        os.rename(checkout, destination)
    else:
        libc = ctypes.CDLL(None, use_errno=True)
        rename = getattr(libc, 'renameat2', None)
        if rename is None:
            raise ValueError('atomic no-replace checkout publication is unavailable')
        rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        if rename(-100, os.fsencode(checkout), -100, os.fsencode(destination), 1):
            raise OSError(ctypes.get_errno(), 'checkout publication failed')
    record('committed', commit=commit)
except BaseException as error:
    record('failed')
    print('dots bootstrap: ' + str(error), file=sys.stderr)
    sys.exit(1)
PY
fi
DOTS=$bootstrap_destination
export DOTS
exec python3 -B "$DOTS/lib/dots/files/install.py" install "$@"
}
