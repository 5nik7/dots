"""Readable names for exact palette colors in Config's human views."""
import re

HEX = re.compile(r'#[0-9a-fA-F]{6}\Z')
PALETTE_KEY = re.compile(r'[a-zA-Z0-9_-]+\Z')
ROLE_PRIORITY = ('accent', 'background', 'foreground', 'muted', 'selection', 'error', 'warning', 'info', 'hint')


def palette_names(styles):
    """Prefer semantic roles, then named colors, numbered slots and native names."""
    names = {}

    def add(group, keys, prefix=''):
        for name in keys:
            value = group.get(name)
            if isinstance(value, str) and HEX.fullmatch(value) and PALETTE_KEY.fullmatch(name):
                names.setdefault(value.lower(), prefix + name)

    def priority(name):
        number = re.fullmatch(r'color([0-9]+)', name)
        if number:
            return 2, len(number[1]), name
        return int(name.startswith('bright_')), 0, name

    colors = styles.palette
    if isinstance(colors, dict):
        add(colors, ROLE_PRIORITY)
        add(colors, sorted(colors, key=priority))
    native = styles.native_palette
    if isinstance(native, dict):
        add(native, sorted(native), 'palette.')
    return names


def active_names(profile):
    if not profile or profile == 'defaults':
        return {}
    from style_config import current
    style = current()
    return palette_names(style) if style and style.selected['current'] == profile else {}


def color_value(names, path, value):
    """Project color slots without rewriting saved text, links, icons or paths."""
    if not names:
        return value
    if isinstance(value, dict):
        return {key: color_value(names, (*path, key), item) for key, item in value.items()}
    if isinstance(value, list):
        return [color_value(names, path, item) for item in value]
    if not isinstance(value, str) or '#' not in value:
        return value
    if 'apps' in path[:2]:
        from config_namespace import public_key, split
        from config_values import name
        path = split(public_key(name(path)))
    if path[:1] == ('settings',):
        path = path[1:]
    if path[1:2] == ('settings',):
        path = (path[0], *path[2:])
    if not path or path[0] in ('env', 'environment', 'icons', 'icon', 'profile') or path[-1] == 'link':
        return value
    if path[:2] in (('fzf', 'colors'), ('colors', 'fzf')):
        return ':'.join(names.get(token.lower(), token) for token in value.split(':'))
    # These native settings also accept colors outside an app's colors tree.
    native_color = path in (('nvim', 'dashboard', 'header', 'color'), ('nvim', 'dashboard', 'header', 'gradient'),
                            ('wttr', 'temperature_scale', 'colors'))
    toast_color = path[0] == 'codex' and path[-2:] in (('toast', 'fg'), ('toast', 'bg'))
    if 'colors' in path[:2] or 'color_groups' in path[:2] or native_color or toast_color:
        return names.get(value.lower(), value)
    return value


def key_value(names, key, value):
    if not names or not isinstance(value, (dict, list)) and (not isinstance(value, str) or '#' not in value):
        return value
    from config_namespace import split
    try:
        path = split(key)
    except ValueError:
        return value
    return color_value(names, path, value)
