"""Validate dashboard header preferences and publish colors for the Neovim bridge."""

MODES = ('animated', 'static', 'solid')
PRESETS = {
    'spectrum': ('info', 'hint', 'warning', 'error', 'accent'),
    'cool': ('blue', 'cyan', 'accent'),
    'warm': ('yellow', 'orange', 'red'),
}


def validate(path, value):
    from style_config import validate as validate_style

    field = path[-1]
    if field == 'mode':
        if value not in MODES:
            raise ValueError('dashboard header mode must be animated, static or solid')
        return
    if field == 'gradient':
        if isinstance(value, str) and value in PRESETS:
            return
        if not isinstance(value, list) or not 2 <= len(value) <= 256:
            raise ValueError('dashboard header gradient needs a preset or an array of 2 to 256 colors')
        colors = value
    elif field == 'color':
        colors = [value]
    else:
        raise ValueError('unknown dashboard header preference')
    for color in colors:
        if color in ('default', 'reset'):
            raise ValueError('dashboard header colors require a theme color or #RRGGBB')
        validate_style('colors', {'ui.foreground.fg': color})


def constraints(field):
    if field == 'mode':
        return dict(type='string', choices=list(MODES))
    if field == 'gradient':
        return dict(type='string or array', choices=list(PRESETS), examples=[['accent', '#80c0ff']],
                    syntax='Theme preset or JSON array of 2 to 256 theme colors or #RRGGBB stops')
    return dict(type='color', syntax='Theme color or #RRGGBB')


def project(native, styles):
    header = native.get('dashboard', {}).get('header')
    if not header:
        return
    if 'color' in header:
        header['color'] = styles.color(header['color'], 'accent')
    gradient = header.get('gradient', 'spectrum')
    # The original animation follows the active editor scheme, including a
    # manually selected scheme and Anodize's own builtin fallback palette.
    if gradient == 'spectrum' and header.get('mode', 'animated') == 'animated':
        return
    stops = PRESETS[gradient] if isinstance(gradient, str) else gradient
    header['gradient'] = [styles.color(color) for color in stops]
