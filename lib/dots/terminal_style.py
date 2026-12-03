"""Numeric terminal styles shared by file publication and human previews."""
import re


ATTRS = dict(bold=1, dim=2, italic=3, underline=4, blink=5, blink_rapid=6,
             reversed=7, hidden=8, crossed=9)


def parse_sgr(value, *, strict=True):
    if not re.fullmatch(r'[0-9;]*', value): raise ValueError('invalid SGR')
    codes = [int(x or '0') for x in value.split(';')]
    attrs = {v: k for k, v in ATTRS.items()}
    removals = {22: ['bold', 'dim'], 23: ['italic'], 24: ['underline'], 25: ['blink', 'blink_rapid'],
                27: ['reversed'], 28: ['hidden'], 29: ['crossed']}
    result, i = {}, 0
    while i < len(codes):
        code = codes[i]; i += 1
        if code == 0: result = {}
        elif code in attrs: result[attrs[code]] = True
        elif code in removals:
            for key in removals[code]: result[key] = False
        elif code in (39, 49): result['fg' if code == 39 else 'bg'] = 'reset'
        elif 30 <= code <= 37 or 90 <= code <= 97: result['fg'] = code - (30 if code < 90 else 82)
        elif 40 <= code <= 47 or 100 <= code <= 107: result['bg'] = code - (40 if code < 100 else 92)
        elif code in (38, 48) or code == 58 and not strict:
            key = 'fg' if code == 38 else 'bg'
            if i >= len(codes): raise ValueError('incomplete SGR')
            mode = codes[i]; i += 1
            count = {5: 1, 2: 3}.get(mode)
            if count is None or i + count > len(codes): raise ValueError('invalid SGR color')
            values = codes[i:i+count]; i += count
            if any(x > 255 for x in values): raise ValueError('invalid SGR channel')
            if code != 58:
                result[key] = values[0] if mode == 5 else '#%02x%02x%02x' % tuple(values)
        elif strict: raise ValueError('unsupported SGR attribute')
    return result


def display_sgr(code):
    """Describe a numeric SGR sequence without assuming a terminal palette."""
    try:
        state = parse_sgr(code, strict=False)
    except ValueError:
        return {}
    fields = {}
    for key, value in state.items():
        if key in ('fg', 'bg') and isinstance(value, int):
            value = 'color' + str(value) if value < 16 else f'ansi({value})'
        fields[{'reversed': 'reverse', 'crossed': 'strikethrough'}.get(key, key)] = value
    return fields


def overlay_sgr(base_code, fields, styles):
    """Apply sparse Dots fields over a resource style, retaining unrelated SGR."""
    parts = ['0', base_code]
    # SGR 22 clears both intensities. Reapply the surviving one when needed.
    if any(fields.get(key) is False for key in ('bold', 'dim')):
        before = display_sgr(base_code)
        parts.append('22')
        for key, token in (('bold', '1'), ('dim', '2')):
            value = fields.get(key)
            if value is None:
                value = before.get(key)
            if value:
                parts.append(token)
    else:
        for key, token in (('bold', '1'), ('dim', '2')):
            if fields.get(key):
                parts.append(token)
    for key, enable, disable in (('italic', '3', '23'), ('underline', '4', '24'),
                                 ('reverse', '7', '27'), ('strikethrough', '9', '29')):
        if fields.get(key) is not None:
            parts.append(enable if fields[key] else disable)
    for key in ('fg', 'bg'):
        if fields.get(key) is not None:
            parts.append(styles.sgr_color(fields[key], key == 'bg'))
    return ';'.join(parts)
