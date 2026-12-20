"""Shared fzf protocol and child-shell boundary (fzf >= 0.48)."""
import os
from pathlib import Path
import re
import shlex
import shutil
from .common import Error, which, run

PROTOCOL = ['--no-read0', '--no-print0', '--no-print-query', '--no-expect',
            '--bind=enter:accept,esc:abort,ctrl-c:abort']

# Only the display template contains this invisible separator. The original
# record and the package name returned to the manager never contain it.
NAME_END = '\u2063'


def _version_pair(version):
    match = re.match(r'(\d+)\.(\d+)', version)
    return tuple(map(int, match.groups())) if match else (0, 0)


def _package_search(transform):
    args = ['--sort', '--tiebreak=begin,chunk,index']
    if not transform:
        return args + ['--with-nth=2..', '--tabstop=1']
    # FZF sums the scores of AND terms. Keep the original search, then
    # reward matches before the name boundary and literal prefixes. Each
    # optional term has a zero-score alternative (no name starts with NAME_END).
    # Pass extended queries through verbatim, and never evaluate input as code.
    rank = (
        'q=$FZF_QUERY; if [[ $q =~ ^[[:alnum:]@._+:/-]+$ ]]; then '
        f'printf "%s %s{NAME_END} | !^{NAME_END} ^%s | !^{NAME_END}" "$q" "$q" "$q"; '
        'else printf "%s" "$q"; fi'
    )
    return args + ['--with-nth={2}' + NAME_END + ' {3..}',
                   '--bind=start,change:transform-search:' + rank]


def details(executable=None):
    executable = executable or which('fzf')
    result = {'path': executable or '', 'source': 'PATH' if shutil.which('fzf') else '~/.fzf/bin/fzf fallback'}
    if not executable:
        result.update(version='missing', supported=False)
        return result
    try:
        version = run([executable, '--version'], timeout=2).strip()
        pair = _version_pair(version)
        result.update(version=version, supported=pair >= (0, 48), with_shell=pair >= (0, 51))
    except Error as e:
        result.update(version=str(e), supported=False)
    return result


def invocation(executable=None, *, packages=False):
    executable = executable or which('fzf')
    if not executable:
        raise Error('fzf is required for the picker (PATH or ~/.fzf/bin/fzf).')
    info = details(executable)
    if not info['supported']:
        raise Error(f'fzf 0.48+ required: {info["path"]}: {info["version"]}')
    bash = which('bash')
    if not bash:
        raise Error('Bash is required for pkgs picker helpers.')
    env = {**os.environ, 'SHELL': bash}
    for key in ('BASH_ENV', 'ENV', 'SHELLOPTS', 'BASHOPTS'):
        env.pop(key, None)
    # Keep colors and compatible user defaults. Reject known output-changing
    # settings rather than allowing --filter to silently accept a transaction.
    defaults = env.get('FZF_DEFAULT_OPTS', '')
    if env.get('FZF_DEFAULT_OPTS_FILE'):
        try: defaults = Path(env['FZF_DEFAULT_OPTS_FILE']).read_text() + '\n' + defaults
        except OSError as e: raise Error(f'Cannot read FZF_DEFAULT_OPTS_FILE: {e}') from e
    try:
        tokens = shlex.split(defaults, comments=True)
    except ValueError as e:
        raise Error(f'Invalid fzf defaults: {e}') from e
    for token in tokens:
        if token.split('=', 1)[0] in ('--filter', '-f', '--accept-nth', '--print') or (token.startswith('-f') and not token.startswith('--')):
            raise Error(f'Incompatible fzf default {token!r}; use a per-command override for this picker.')
    args = [executable]
    if env.get('DOTS_MENU_SPOOL_DIR') and '--tmux' in run([executable, '--help'], timeout=2):
        # Dots already owns the exact-client terminal popup. Older supported
        # FZF versions have no tmux mode and need no unsupported override.
        args += ['--no-tmux']
    if info.get('with_shell'):
        args += ['--with-shell=' + shlex.join([bash, '--noprofile', '--norc', '-c'])]
    if packages:
        # Field templates require FZF 0.60. Respect literal, non-extended mode.
        templates = _version_pair(info.get('version', '')) >= (0, 60)
        args += _package_search(templates and not {'+x', '--no-extended'}.intersection(tokens))
    return args, env
