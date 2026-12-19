"""Choose dependencies from selected capabilities, independently of app manifests."""
import os
from pathlib import Path
import re
import shutil
import subprocess


SHELL_TOOLS = ('git', 'starship', 'fzf', 'zoxide', 'eza', 'bat', 'rg', 'fd',
               'yazi', 'direnv', 'mise', 'atuin', 'tv')
ALTERNATES = {'fd': 'fdfind', 'bat': 'batcat'}
WINGET = dict(git='Git.Git', go='GoLang.Go', starship='Starship.Starship',
              fzf='junegunn.fzf', zoxide='ajeetdsouza.zoxide', eza='eza-community.eza',
              bat='sharkdp.bat', rg='BurntSushi.ripgrep.MSVC', fd='sharkdp.fd',
              yazi='sxyazi.yazi', mise='jdx.mise', atuin='atuinsh.atuin',
              tv='alexpasmantier.television', direnv='direnv.direnv')


def manager_for(system):
    from pkgs_lib import detect
    if system == 'termux':
        # Do not source package helper scripts in a preview.
        hint = os.environ.get('TERMUX_APP_PACKAGE_MANAGER', '').lower()
        if hint in ('apt', 'pacman') and detect.available(hint):
            return hint
        prefix = Path(os.environ.get('PREFIX', '/data/data/com.termux/files/usr'))
        choices = [m for m, path in [('apt', 'var/lib/dpkg/status'), ('pacman', 'var/lib/pacman/local')]
                   if (prefix/path).exists() and detect.available(m)]
        return choices[0] if len(choices) == 1 else None
    try:
        manager = detect.default_manager()
    except detect.Error:
        return None
    if (manager == 'winget') == (system == 'windows'):
        return manager


def mappings(manager, system, theme_tools):
    if manager == 'winget':
        return WINGET
    if manager not in ('apt', 'pacman', 'dnf', 'xbps'):
        return {}
    names = {tool: 'coreutils' for tool in theme_tools}
    names.update({tool: tool for tool in SHELL_TOOLS})
    names.update(go='go', cargo='rust', rustc='rust', bash='bash', flock='util-linux',
                 awk='gawk', find='findutils', cmp='diffutils', sed='sed', grep='grep',
                 tmux='tmux', rg='ripgrep', tv='television')
    names['cargo-clippy'] = 'rust'
    if system == 'termux':
        names.update(go='golang')
    elif manager == 'apt':
        names.update(go='golang-go', fd='fd-find', cargo='cargo', rustc='rustc')
        names['cargo-clippy'] = 'rust-clippy'
    elif manager == 'dnf':
        names.update(go='golang', fd='fd-find', cargo='cargo')
        names['cargo-clippy'] = 'clippy'
    return names


def available(manager, names):
    """Probe exact names only after approval. Missing optional packages cannot break a batch."""
    names = sorted(set(names))
    if not names:
        return set()

    def inspect(*args):
        try:
            run = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, timeout=20, text=True, errors='replace',
                env=dict(os.environ, LC_ALL='C'))
            return run.stdout if run.returncode == 0 else ''
        except (OSError, subprocess.TimeoutExpired):
            return ''

    if manager == 'apt':
        policies = inspect('apt-cache', 'policy', *names)
        return set(names) & {key for key, version in re.findall(
            r'(?m)^([\w+.-]+)(?::[\w-]+)?:\n(?:[ \t].*\n)*?[ \t]+Candidate:[ \t]+(\S+)', policies) if version != '(none)'}
    if manager == 'dnf':
        return set(names) & set(inspect(shutil.which('dnf') or 'dnf5', '-q', 'repoquery', '--available',
                           '--queryformat', '%{name}', *names).splitlines())
    commands = {'pacman': ['pacman', '-Si'], 'xbps': ['xbps-query', '-R'],
                'winget': ['winget.exe', 'show', '--source', 'winget', '--exact', '--disable-interactivity', '--id']}
    return {name for name in names if manager in commands and inspect(*commands[manager], name)}


def refresh_native(root):
    if os.name != 'nt':
        return
    from pkgs_lib.winget import powershell
    engine = powershell()
    def read(script):
        return subprocess.run([engine, '-NoProfile', '-NonInteractive', '-Command',
            '[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false); '+script],
            encoding='utf-8-sig', capture_output=True, timeout=60, check=True).stdout.strip()
    paths = read("[Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')")
    os.environ['PATH'] = os.pathsep.join(dict.fromkeys(filter(None, (os.environ['PATH']+';'+paths).split(';'))))
    script = str(root/'lib/dots/files/powershell_profiles.ps1').replace("'", "''")
    os.environ['DOTS_POWERSHELL_PROFILES'] = read(". '"+script+"'; Get-DotsPowerShellProfiles")
