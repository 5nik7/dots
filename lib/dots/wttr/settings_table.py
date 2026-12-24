"""Responsive weather artwork for terminal Config lists and captured menu reports."""
from itertools import zip_longest

from resources import cells, clean, wrap
from style_config import current
from wttr.conditions import ConditionLabels, artwork
from wttr.styling import ATTRIBUTES, Colors, DETAIL_COLORS, parse_style, style_sgr


def style_label(style):
    if not isinstance(style, dict):
        return clean(style)
    parts = [str(style.get('fg', 'default'))]
    if 'bg' in style:
        parts.append('bg=' + str(style['bg']))
    parts.extend(name for name in ATTRIBUTES if style.get(name))
    return ' '.join(parts)


def groups(cfg):
    """Use active pairs, including color-only overrides, without synthetic style fields."""
    day = cfg['icons'].keys() | cfg['icon_colors'].keys()
    night = cfg['night_icons'].keys() | cfg['night_icon_colors'].keys()
    yield 'Day', 'icons', [key for key in sorted(day) if len(key) == 3 and key.isdecimal()]
    yield 'Night', 'night_icons', [key for key in sorted(night)
                                   if key == 'unknown' or (len(key) == 3 and key.isdecimal())]
    yield 'Details', 'icons', [key for key in (*DETAIL_COLORS, 'unknown') if key in day]


def layout(rows, width):
    key, icon, condition_width, style = (max(map(cells, column)) for column in zip(*rows))
    icon = max(2, icon)
    for space in (' ', ''):
        # Five verticals, then optional padding on each side of all four columns.
        available = width - 5 - 8 * len(space) - key - icon
        if available >= min(condition_width, 8) + min(style, 7):
            color = min(style, max(7, available // 3, available - condition_width))
            return space, (key, icon, min(condition_width, available - color), color)
    return '', ()


def table(ui, rows, styles, border):
    space, widths = layout(rows, ui.width)
    if not widths:
        for index, row in enumerate(rows):
            if index:
                ui.emit()
            for value, code in zip(row, styles[index]):
                for line in wrap(value, ui.width):
                    ui.emit(ui.paint_guide(line, code))
        return

    def rule(left, middle, right):
        line = middle.join('─' * (size + 2 * len(space)) for size in widths)
        return ui.paint_guide(left + line + right, border)

    vertical = ui.paint_guide('│', border)
    divider = rule('├', '┼', '┤')
    ui.emit(rule('┌', '┬', '┐'))
    for index, row in enumerate(rows):
        if index:
            ui.emit(divider)
        lines = [wrap(value, size) for value, size in zip(row, widths)]
        for parts in zip_longest(*lines, fillvalue=''):
            columns = [space + ui.paint_guide(text, code) + ' ' * (size - cells(text)) + space
                       for text, code, size in zip(parts, styles[index], widths)]
            ui.emit(vertical + vertical.join(columns) + vertical)
    ui.emit(rule('└', '┴', '┘'))


def temperature_ranges(bounds):
    """Mirror temperature_color. Only the first cutoff belongs to the colder band."""
    if not bounds:
        yield 'All temperatures'
        return
    yield f'<= {bounds[0]}'
    for index, (low, high) in enumerate(zip(bounds, bounds[1:])):
        # Use whole-degree labels where possible and exact inequalities for
        # fractional cutoffs or bands that contain no whole degree.
        if int(low) == low and int(high) == high:
            first = int(low) + 1 if index == 0 else int(low)
            last = int(high) - 1
            if first <= last:
                separator = ' to ' if last < 0 else '-'
                yield str(first) if first == last else f'{first}{separator}{last}'
                continue
        yield f'{low} {"<" if index == 0 else "<="} t < {high}'
    yield f'{">" if len(bounds) == 1 else ">="} {bounds[-1]}'


def temperature_table(ui, scale, colors, border, edge, label):
    rows = []
    for interval, value in zip(temperature_ranges(scale['thresholds']), scale['colors'], strict=True):
        style = parse_style(value)
        words = [name for name in ATTRIBUTES if name in style.attributes]
        if style.foreground is not None:
            words.append(str(style.foreground).replace('bright_', 'bright '))
        if style.background is not None:
            words.append('bg=' + str(style.background))
        rows.append((interval, style_sgr(colors.style(style)), ' '.join(words) or 'default'))

    left = max(cells(item[0]) for item in rows)
    right = max(cells(item[2]) for item in rows)
    # Two borders, two margins, and a five-cell separator (" ▕░▏ ").
    boxed = ui.width >= 9
    width = min(ui.width - 4 if boxed else ui.width, left + 5 + right)
    vertical = ui.paint_guide('│', border)

    def emit(content, used):
        if boxed:
            content = vertical + ' ' + content + ' ' * (width - used + 1) + vertical
        ui.emit(content)

    if boxed:
        ui.emit(ui.paint_guide('┌' + '─' * (width + 2) + '┐', border))
    # Keep continuations aligned when the name wraps. On smaller screens
    # stack the name below the range and its sample.
    available = width - 5 - min(right, 7)
    stacked = available < min(left, 5)
    left = min(left, available)
    for interval, code, description in reversed(rows):
        sample = ui.paint_guide('▕', edge) + ui.paint_guide('░', code) + ui.paint_guide('▏', edge)
        if stacked:
            if cells(interval) + 4 <= width:
                emit(ui.paint_guide(interval, code) + ' ' + sample, cells(interval) + 4)
            else:
                for line in wrap(interval, width):
                    emit(ui.paint_guide(line, code), cells(line))
                if width >= 3:
                    emit(sample, 3)
            for line in wrap(description, width):
                emit(ui.paint_guide(line, label), cells(line))
            continue
        ranges, names = wrap(interval, left), wrap(description, width - left - 5)
        for index, (part, name) in enumerate(zip_longest(ranges, names, fillvalue='')):
            prefix = ui.paint_guide(part, code) + ' ' * (left - cells(part))
            middle = ' ' + sample + ' ' if index == 0 else ' ' * 5
            emit(prefix + middle + ui.paint_guide(name, label), left + 5 + cells(name))
    if boxed:
        ui.emit(ui.paint_guide('└' + '─' * (width + 2) + '┘', border))


def render_tables(ui, native):
    labels = ConditionLabels(native)
    prefs = current() if ui.color else None
    colors = Colors.from_preferences(prefs, enabled=ui.color)

    def theme(role, fallback):
        return prefs.sgr_color(role) if role in colors.palette else fallback

    border = theme('selection', theme('selection_background', '90'))
    day_id = theme('yellow', '33')
    other_id = theme('blue', '34')
    foreground = theme('foreground', '39')
    color_label = '2;' + foreground
    scale = native.values['temperature_scale']
    ui.emit()
    for title in wrap(f"Temperature (°{scale['unit']})", ui.width):
        ui.heading(title)
    temperature_table(ui, scale, colors, border, theme('darker_background', '90'), color_label)
    for heading, group, items in groups(native.values):
        if not items:
            continue
        ui.emit()
        for title in wrap(heading, ui.width):
            ui.heading(title)
        id_style = day_id if heading == 'Day' else other_id
        rows, styles = [], []
        for key in items:
            glyph, style = artwork(native.values, group, key)
            rows.append((key, clean(glyph) if ui.icons else '', labels.get(group, key), style_label(style)))
            glyph_style = colors.sgr(style) if ui.icons and ui.color else None
            styles.append((id_style, glyph_style, foreground, color_label))
        table(ui, rows, styles, border)
