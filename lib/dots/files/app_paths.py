"""App configuration locations; no app execution or writes."""
import os
from pathlib import Path, PureWindowsPath


def eza_config_directory(*, windows=None):
    """Shared eza destination for the Bash and native publishers."""
    windows = os.name == 'nt' if windows is None else windows
    home = os.environ.get('HOME') or str(Path.home())
    root = (os.environ.get('APPDATA') or str(Path(home) / 'AppData/Roaming')) if windows else (
        os.environ.get('XDG_CONFIG_HOME') or str(Path(home) / '.config'))
    value = os.environ.get('DOTS_APP_EZA_CONFIG') or os.environ.get('EZA_CONFIG_DIR') or root + '/eza'
    components = value.replace('\\', '/').split('/') if windows else value.split('/')
    path = Path(value)
    if (not path.is_absolute() or any(ord(c) < 32 or ord(c) == 127 for c in value)
            or any(c in ('.', '..') for c in components)):
        raise ValueError('eza configuration must be an absolute directory without control characters or dot components')
    if os.name == 'nt':
        from file_platform import validate_windows_path
        validate_windows_path(path)
    return path


def television_config_directory(*, windows=None):
    """Match Television's config search, with an explicit Dots override."""
    windows = os.name == 'nt' if windows is None else windows
    home = Path(os.environ.get('HOME') or Path.home())
    xdg = os.environ.get('XDG_CONFIG_HOME')
    if xdg and Path(xdg).is_absolute():
        default = Path(xdg) / 'television'
    elif windows:
        default = Path(os.environ.get('LOCALAPPDATA') or home / 'AppData/Local') / 'television/config'
    else:
        default = home / '.config/television'
    value = os.environ.get('DOTS_APP_TELEVISION_CONFIG') or os.environ.get('TELEVISION_CONFIG') or str(default)
    components = value.replace('\\', '/').split('/') if windows else value.split('/')
    path = Path(value)
    if (not path.is_absolute() or any(ord(c) < 32 or ord(c) == 127 for c in value)
            or any(c in ('.', '..') for c in components)):
        raise ValueError('television configuration must be an absolute directory without control characters or dot components')
    if os.name == 'nt':
        from file_platform import validate_windows_path
        validate_windows_path(path)
    return path


def leaf_config_directory(*, windows=None):
    """Leaf uses XDG/HOME on Unix and APPDATA on native Windows."""
    windows = os.name == 'nt' if windows is None else windows
    root = os.environ.get('APPDATA') if windows else (
        os.environ.get('XDG_CONFIG_HOME') or str(Path(os.environ.get('HOME') or Path.home()) / '.config'))
    value = os.environ.get('DOTS_APP_LEAF_CONFIG') or (root + '/leaf' if root else None)
    if value is None:
        return None
    components = value.replace('\\', '/').split('/') if windows else value.split('/')
    path = Path(value)
    if (not path.is_absolute() or any(ord(c) < 32 or ord(c) == 127 for c in value)
            or any(c in ('.', '..') for c in components)):
        raise ValueError('leaf configuration must be an absolute directory without control characters or dot components')
    if os.name == 'nt':
        from file_platform import validate_windows_path
        validate_windows_path(path)
    return path


WT_EDITIONS = {
    'windows-terminal-stable': 'Packages/Microsoft.WindowsTerminal_8wekyb3d8bbwe/LocalState',
    'windows-terminal-preview': 'Packages/Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe/LocalState',
    'windows-terminal-unpackaged': 'Microsoft/Windows Terminal',
}


def terminal_fragment_directory(*, windows=None):
    """Shared Stable/Preview fragment location; never select settings.json."""
    windows = os.name == 'nt' if windows is None else windows
    if not windows:
        return None
    root = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData/Local')
    if not root.is_absolute():
        raise ValueError('LOCALAPPDATA must be absolute')
    return root / 'Microsoft/Windows Terminal/Fragments/Dots'


SCOOP_BAT_SUFFIX = '/apps/bat/current'
SCOOP_ROOTS = ('SCOOP', 'SCOOP_GLOBAL')


def is_scoop_bat_directory(value, env=None):
    """Scoop sets BAT_CONFIG_DIR to its package, never a safe link destination."""
    if not value:
        return False
    env = os.environ if env is None else env
    path = PureWindowsPath(value)
    spelling = path.as_posix().casefold()
    if not spelling.endswith(SCOOP_BAT_SUFFIX):
        return False
    return spelling.endswith('/scoop' + SCOOP_BAT_SUFFIX) or any(
        env.get(key) and path == PureWindowsPath(env[key]) / SCOOP_BAT_SUFFIX.lstrip('/')
        for key in SCOOP_ROOTS)


def is_scoop_bat_default(name, value, env=None):
    """Ignore only the package directory and its Dots-derived config filename."""
    if not value or name not in ('BAT_CONFIG_DIR', 'BAT_CONFIG_PATH'):
        return False
    env = os.environ if env is None else env
    directory = value if name == 'BAT_CONFIG_DIR' else env.get('BAT_CONFIG_DIR')
    return is_scoop_bat_directory(directory, env) and (
        name == 'BAT_CONFIG_DIR' or PureWindowsPath(value) == PureWindowsPath(directory) / 'bat.conf')


def bat_config_directory(checkout=None, env=None):
    """Resolve the Windows catalog target without following package junctions."""
    env = os.environ if env is None else env
    explicit = env.get('DOTS_APP_BAT_CONFIG')
    value = explicit or env.get('BAT_CONFIG_DIR')
    if value:
        path = Path(value)
        if (not path.is_absolute() or any(ord(c) < 32 for c in value)
                or '..' in path.parts):
            raise ValueError('app configuration override must be an absolute directory: bat')
        package = is_scoop_bat_directory(value, env)
        if explicit:
            if package:
                raise ValueError('DOTS_APP_BAT_CONFIG must not target the Scoop Bat package')
            return path
        # Older Dots profiles export their source directory as BAT_CONFIG_DIR.
        # The managed destination must never replace that source with itself.
        roots = (checkout, env.get('DOTS'), env.get('DOTS_PROFILE_CHECKOUT'))
        if not package and not any(root and path == Path(root) / 'config/bat' for root in roots):
            return path
    home = Path(env.get('HOME') or env.get('USERPROFILE') or Path.home())
    return Path(env.get('APPDATA') or home / 'AppData/Roaming') / 'bat'


def config_directory(app, *, checkout=None):
    if app == 'bat':
        return bat_config_directory(checkout)
    if app == 'leaf':
        return leaf_config_directory(windows=True)
    if app == 'television':
        return television_config_directory(windows=True)
    if app == 'eza':
        return eza_config_directory(windows=True)
    home = Path(os.environ.get('HOME') or Path.home())
    roaming = Path(os.environ.get('APPDATA') or home / 'AppData/Roaming')
    local = Path(os.environ.get('LOCALAPPDATA') or home / 'AppData/Local')
    xdg = Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config')
    defaults = {
        'lsd': (home / '.config/lsd', None),
        'wttr': (xdg / 'wttr' if os.environ.get('XDG_CONFIG_HOME') else roaming / 'wttr', None),
        'alacritty': (roaming / 'alacritty', None),
        'clink': (local / 'clink', 'CLINK_PROFILE'),
        'fastfetch': (xdg / 'fastfetch', None),
        'glaze-wm': (home / '.glzr/glazewm', None),
        'komorebi': (home, 'KOMOREBI_CONFIG_HOME'),
        'tacky-borders': (home / '.config/tacky-borders', None),
        'wezterm': (xdg / 'wezterm', None),
        'whkd': (home / '.config', 'WHKD_CONFIG_HOME'),
        'yasb': (home / '.config/yasb', 'YASB_CONFIG_HOME'),
        'yazi': (roaming / 'yazi/config', 'YAZI_CONFIG_HOME'),
        'nushell': ((xdg / 'nushell') if os.environ.get('XDG_CONFIG_HOME') else roaming / 'nushell', None),
        'mpv': (roaming / 'mpv', 'MPV_HOME'),
        'vscode': (roaming / 'Code/User', None),
        'filepilot': (None, None),
        'wt': (None, None), 'winget': (None, None),
    }
    if app not in defaults:
        raise ValueError('unknown Windows application location: ' + app)
    default, variable = defaults[app]
    override = os.environ.get('DOTS_APP_' + app.upper().replace('-', '_') + '_CONFIG')
    value = override or (os.environ.get(variable) if variable else None)
    if value:
        path = Path(value)
        if not path.is_absolute() or any(ord(c) < 32 for c in value):
            raise ValueError('app configuration override must be an absolute directory: ' + app)
        return path
    if app == 'wt':
        # The unpackaged directory also houses shared Terminal fragments. Its
        # existence alone cannot establish an unpackaged settings destination.
        variants = [local / suffix for edition, suffix in WT_EDITIONS.items()
                    if edition != 'windows-terminal-unpackaged' or (local / suffix / 'settings.json').is_file()]
    elif app == 'winget':
        variants = [local / 'Packages/Microsoft.DesktopAppInstaller_8wekyb3d8bbwe/LocalState',
                    local / 'Microsoft/WinGet/Settings']
    else:
        return default
    present = [p for p in variants if p.is_dir()]
    # Never guess which installation the user wants to manage.
    return present[0] if len(present) == 1 else None


def connector_directory(app, platform):
    """Resolve application destinations shared by profiles and theme publication."""
    windows = platform == 'windows'
    if app in ('claude-code', 'codex', 'pi'):
        home = Path(os.environ.get('HOME') or Path.home())
        if app == 'claude-code':
            default_home = Path(os.environ.get('USERPROFILE') or home) if windows else home
            value = os.environ.get('CLAUDE_CONFIG_DIR') or str(default_home / '.claude')
        elif app == 'codex':
            value = os.environ.get('CODEX_HOME') or str(home / '.codex')
        else:
            value = os.environ.get('PI_CODING_AGENT_DIR') or str(home / '.pi/agent')
            if value == '~' or value.startswith('~/'):
                value = str(home) + value[1:]
        parts = value.replace('\\', '/').split('/') if windows else value.split('/')
        if (not Path(value).is_absolute() or any(ord(c) < 32 or ord(c) == 127 for c in value)
                or any(p in ('.', '..') for p in parts)):
            raise ValueError(app + ' home must be an absolute path without control characters or dot components')
        return Path(value)
    if app == 'windows-terminal':
        return terminal_fragment_directory(windows=windows)
    resolvers = {'eza': eza_config_directory, 'television': television_config_directory,
                 'leaf': leaf_config_directory}
    if app in resolvers:
        return resolvers[app](windows=windows)
    return config_directory(app) if windows else None


if __name__ == '__main__':
    import sys
    try:
        if len(sys.argv) != 2 or sys.argv[1] not in ('eza', 'television', 'leaf', 'claude-code'):
            raise ValueError('expected application: eza, television, leaf or claude-code')
        result = connector_directory(sys.argv[1], 'windows' if os.name == 'nt' else 'linux')
        print(result if result is not None else '')
    except ValueError as exc:
        print('dots theme: ' + str(exc), file=sys.stderr)
        sys.exit(1)
