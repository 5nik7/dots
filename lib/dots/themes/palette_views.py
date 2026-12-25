"""Ordered views of the resolved and original colors of one selected theme."""
from pathlib import Path

from palette_native import literal

SHARED = (
    'accent selection muted background dark_background darker_background lighter_background '
    'foreground dark_foreground light_foreground bright_foreground red yellow orange green '
    'cyan blue magenta brown bright_red bright_yellow bright_green bright_cyan bright_blue '
    'bright_magenta cursor selection_foreground selection_background error warning info hint'
).split() + [f'color{i}' for i in range(16)]


def title(palette, directory):
    path = Path(directory) / 'theme.toml'
    meta = literal(path, 'metadata') if path.exists() else {}
    name = meta.get('name') or palette['id'].replace('-', ' ')
    flavor = palette['flavor']
    if flavor != 'default':
        if name.lower().endswith(' ' + flavor):
            name = name[:-len(flavor)] + flavor.capitalize()
        else:
            name += ' ' + flavor.capitalize()
    return name


def rows(palette, directory, native=False):
    """Keep both sources separate, even if a key or its hex value repeats."""
    directory = Path(directory)
    colors = palette['colors']
    if not native:
        if not all(key in colors for key in SHARED):
            raise ValueError('Incomplete shared palette. Inspect with --native')
        for key in SHARED:
            yield 'shared', key, colors[key]
        # The shell resolver sorts its normalized map. Only authored extras
        # belong here, never the upstream names used to fill missing roles.
        source = directory / 'colors.toml'
        if source.exists() and colors.keys() - set(SHARED):
            for key in literal(source, 'colors'):
                if key not in SHARED and key in colors:
                    yield 'shared', key, colors[key]
    # Generic resolvers also expose a compatibility copy as "palette".
    # Only display that copy for an explicit native-only request.
    if (native or (directory / 'palette.toml').is_file() or
            palette['theme'] == 'pywal16' or palette['adapter'] == 'native'):
        for key, value in palette['palette'].items():
            yield 'native', key, value


def assignment(name, value, powershell):
    from color_formats import quote
    # PowerShell variable names are case-insensitive. Even the standard
    # shared 'error' would refer to the automatic $Error collection.
    prefix = '$dots_color_' + name + ' = ' if powershell else name + '='
    return prefix + quote(value, powershell)


def emit(sources, view='colors', fmt='', color='', output='', qualify=False, powershell=False, explicit=False):
    """Validate the whole export before writing any records, including --all."""
    import json
    from color_formats import FORMATS, check_name, metric
    if view in ('styles', 'syntax') and (fmt or color or output):
        raise ValueError('styles and syntax do not take color query or export options')
    data = [(p, d, list(rows(p, d, view == 'native'))) for p, d in sources]
    # A first positional argument can be either a name or a format. Real names win.
    if not explicit and color in FORMATS and not fmt and not any(k == color for _, _, group in data for _, k, _ in group):
        color, fmt = '', color
    fmt = fmt or 'hex'
    if fmt not in FORMATS:
        raise ValueError('unsupported color format: ' + fmt)
    records, lines, used = [], [], set()
    for palette, directory, group in data:
        if color:
            group = [row for row in group if row[1] == color]
            if not group:
                raise ValueError('unknown color ' + color + ' in ' + palette['id'])
        if output == 'names':
            lines.extend(dict.fromkeys(k for _, k, _ in group))
        elif output == 'array':
            records.extend(dict(theme=palette['id'], source=source, name=name, format=fmt,
                                value=metric(value, fmt)) for source, name, value in group)
        elif output == 'raw' or color:
            # Native rows come last, so the native value wins in name-based lookups.
            prefix = palette['flavor'].replace('-', '_') + '_' if qualify else ''
            for key, value in {k: v for _, k, v in group}.items():
                result = metric(value, fmt)
                name = prefix + key
                if output == 'raw':
                    if not powershell:
                        check_name(key)
                        if qualify:
                            check_name(name, qualified=True)
                    marker = name.casefold() if powershell else name
                    if marker in used:
                        raise ValueError('ambiguous assignment: ' + name)
                    used.add(marker)
                    result = assignment(name, result, powershell)
                lines.append(result)
        else:
            from presentation import render_report
            render_report(palette, directory, title(palette, directory), view, group, fmt)
    if output == 'array':
        print(json.dumps(records))
    elif lines:
        print('\n'.join(lines))


if __name__ == '__main__':
    import json
    import os
    import sys
    view, fmt, color, output, qualify, count, explicit = sys.argv[1:]
    parts = sys.stdin.buffer.read().split(b'\0')
    if len(parts) != 2 * int(count) + 1 or parts[-1]:
        sys.exit(1)  # Shell resolver already diagnosed the failed input.
    try:
        emit([(json.loads(doc), Path(os.fsdecode(directory)))
              for directory, doc in zip(parts[::2], parts[1::2])],
             view, fmt, color, output, qualify == '1', explicit=explicit == '1')
    except (ValueError, KeyError, OSError) as exc:
        sys.exit('dots theme: ' + str(exc))
