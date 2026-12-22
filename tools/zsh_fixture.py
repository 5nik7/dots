#!/usr/bin/env python3
"""Disposable public Zsh fixture. Never source the developer's startup files."""
import json
import os
from pathlib import Path
import shutil
from public_fixture import copy_public_tree
import statistics
import subprocess
import tempfile
import time

REPO = Path(__file__).resolve().parents[1]
ZSH = shutil.which('zsh')


def fixture(source=REPO, plugins=True):
    root = Path(tempfile.mkdtemp(prefix='dots-zsh-'))
    home = root / 'home'
    home.mkdir()
    repo = home / 'dots'
    repo.mkdir()
    for name in ('shells/zsh', 'themes', 'config/starship', 'config/vivid', 'default/themed'):
        # A linked installation's generated theme belongs to live XDG state.
        # Tests publish their own connector instead of copying that link.
        if name == 'config/vivid' and not (source / name).is_dir():
            # Current checkouts generate Vivid configuration during publication.
            (repo / name).mkdir(parents=True)
            continue
        excluded = ('themes/dots.yml',) if name == 'config/vivid' else ()
        copy_public_tree(source / name, repo / name, repo=source, fixture=repo,
                         aliases=(REPO,), exclude=excluded)
    for name in ('file-colors.toml','config.json'):
        if (source / 'default' / name).is_file():
            shutil.copy2(source / 'default' / name, repo / 'default' / name)
    if (source / 'shells/shared').is_dir():
        copy_public_tree(source / 'shells/shared', repo / 'shells/shared', repo=source, fixture=repo, aliases=(REPO,))
    # The shared _dots adapter links into the public Bash dispatcher library.
    # Historical baseline snapshots may predate this component.
    if (source / 'lib/dots').is_dir():
        copy_public_tree(source / 'lib/dots', repo / 'lib/dots', repo=source, fixture=repo, aliases=(REPO,))
    for name in ('bin/dots', 'bin/theme', 'bin/lib/common.sh', 'ruby/ruby.env',
                 'scripts/preview.zsh', 'scripts/_dots-fzf-preview', 'scripts/batman', 'scripts/batpipe'):
        dest = repo / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        original = source / name
        if name == 'bin/theme' and not original.is_file():
            continue
        if original.is_file(): shutil.copy2(original, dest)
    if (source / 'shells/environment.sh').is_file():
        shutil.copy2(source / 'shells/environment.sh', repo / 'shells/environment.sh')
    for original in (source / 'bin').glob('dots-theme*'):
        shutil.copy2(original, repo / 'bin' / original.name)
    for original in [source / 'bin/anodize', *(source / 'bin').glob('dots-anodize*')]:
        if original.is_file():
            shutil.copy2(original, repo / 'bin' / original.name)
    # The standalone completion check invokes the plugin through bin/anodize.
    for original in (source / 'plugins/anodize').glob('*.py'):
        dest = repo / original.relative_to(source)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, dest)
    if (source / 'plugins/anodize/completion').is_dir():
        copy_public_tree(source / 'plugins/anodize/completion', repo / 'plugins/anodize/completion',
                         repo=source, fixture=repo, aliases=(REPO,))
    if (source / 'profiles').is_dir():
        for original in (source / 'profiles').glob('*/profile.json'):
            dest = repo / original.relative_to(source)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, dest)
    for name in ('profiles/termux/shells/init.zsh', 'profiles/windows/shells/init.zsh'):
        dest = repo / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text('# synthetic profile module\n')
    # Preserve module presence/order, without reading private or platform-local values.
    for name in ('androidots/termux.env', 'windots/win.env', 'secrets/secrets.env', 'secrets/secrets.sh'):
        dest = repo / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text('# synthetic optional module\n')
    for name in ('.cache', '.config', '.local/share', '.local/state', '.local/bin', 'bin', '.atuin/bin'):
        (home / name).mkdir(parents=True, exist_ok=True)
    (home / '.atuin/bin/env').write_text(':\n')
    for name in ('zshenv', 'zshrc'):
        (home / ('.' + name)).symlink_to(repo / 'shells/zsh' / name)
    commands = root / 'bin'
    commands.mkdir()
    for name in ('fzf', 'tv', 'usage'):
        exe = shutil.which(name)
        if exe:
            (commands / name).symlink_to(exe)
    (home / '.fzf.zsh').write_text('source <(fzf --zsh)\n')
    # Fixture Git cannot download plugins or contact remotes.
    git = shutil.which('git')
    if git:
        import shlex
        wrapper = commands / 'git'
        wrapper.write_text('#!' + ZSH + '\nfor arg; do\n'
                           '  case $arg in clone|fetch|pull|push|ls-remote) exit 97;; esac\n'
                           'done\nexec ' + shlex.quote(git) + ' "$@"\n')
        wrapper.chmod(0o700)
    if plugins:
        installed = Path(os.environ['HOME']) / '.local/share/zinit'
        target = home / '.local/share/zinit'
        for name in ('zinit.git', 'plugins/Aloxaf---fzf-tab',
                     'plugins/zdharma-continuum---fast-syntax-highlighting',
                     'plugins/zsh-users---zsh-autosuggestions',
                     'plugins/zsh-users---zsh-completions',
                     'plugins/zsh-users---zsh-history-substring-search'):
            if not (installed / name).is_dir():
                raise RuntimeError('Required installed public plugin missing: ' + name)
            shutil.copytree(installed / name, target / name,
                            ignore=shutil.ignore_patterns('.git', '*.zwc'), symlinks=False)
        (target / 'zinit.git/.git').mkdir()
    (root / 'runtime').mkdir(mode=0o700)
    env = {
        'XDG_RUNTIME_DIR': str(root / 'runtime'), 'TMUX_TMPDIR': str(root),
        # General fixtures need no Deja binary; test_deja exercises the default.
        'DOTS_ZSH_SUGGESTIONS': 'autosuggestions',
        'HOME': str(home), 'ZDOTDIR': str(home), 'DOTS': str(repo),
        'XDG_CONFIG_HOME': str(home / '.config'), 'XDG_CACHE_HOME': str(home / '.cache'),
        'XDG_DATA_HOME': str(home / '.local/share'), 'XDG_STATE_HOME': str(home / '.local/state'),
        'TMPDIR': str(root), 'SHELL': ZSH, 'TERM': 'xterm-256color',
        'PATH': str(commands) + os.pathsep + str(Path(ZSH).parent) + ':/usr/bin:/bin',
        'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
        'GIT_TERMINAL_PROMPT': '0', 'MISE_TRUSTED_CONFIG_PATHS': str(root),
    }
    for key in ('PREFIX', 'TERMUX_VERSION', 'TERMUX__PREFIX', 'LANG', 'LD_PRELOAD'):
        if key in os.environ:
            env[key] = os.environ[key]
    return root, repo, env


def run(env, code=':', interactive=True, timeout=90):
    return subprocess.run([ZSH, '-d' + ('i' if interactive else '') + 'c', code],
                          env=env, cwd=env['HOME'], text=True, capture_output=True, timeout=timeout)


def benchmark(source=REPO, samples=10):
    root, repo, env = fixture(source)
    start = time.perf_counter()
    proc = run(env)
    cold = time.perf_counter() - start
    (root / 'startup.stderr').write_text(proc.stderr)
    timings = []
    for _ in range(samples):
        start = time.perf_counter()
        run(env)
        timings.append(time.perf_counter() - start)
    noninteractive = []
    for _ in range(samples):
        start = time.perf_counter()
        run(env, interactive=False)
        noninteractive.append(time.perf_counter() - start)
    result = {'fixture': str(root), 'cold_application_cache_seconds': cold,
              'warm_seconds': timings, 'warm_median_seconds': statistics.median(timings),
              'noninteractive_median_seconds': statistics.median(noninteractive),
              'startup_returncode': proc.returncode}
    (root / 'timings.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    return root


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=REPO)
    parser.add_argument('--samples', type=int, default=10)
    args = parser.parse_args()
    benchmark(args.source.resolve(), args.samples)
