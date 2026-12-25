"""Theme color conversions and batch writers. Inputs are validated hex colors."""
import colorsys
import math
from functools import lru_cache
from pathlib import Path
import re
import shlex
import sys

FORMATS = Path(__file__).with_name('formats.txt').read_text(encoding='ascii').split()


@lru_cache(maxsize=1)
def reserved():
    return frozenset(Path(__file__).with_name('reserved.txt').read_text(encoding='ascii').split())


def check_name(name, *, qualified=False):
    if (not re.fullmatch(r'_?[a-z][a-zA-Z0-9_]*', name) or name in reserved() or
            name.startswith(('_dots_', 'dots_', 'catppuccin_')) or
            not qualified and name.startswith(('mocha_', 'macchiato_', 'frappe_', 'latte_'))):
        raise ValueError('reserved or unsafe shell color name: ' + name)


def channels(color):
    return tuple(int(color[i:i+2], 16) for i in (1, 3, 5))


def number(value):
    return f'{value:.2f}'.rstrip('0').rstrip('.') if abs(value) >= .005 else '0'


def lab_d65(rgb):
    # Linear sRGB -> XYZ relative to the D65 reference white -> CIELAB.
    r, g, b = (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in rgb)
    def f(t):
        return t ** (1/3) if t > (6/29)**3 else t / (3*(6/29)**2) + 4/29
    x = f((.4124564*r + .3575761*g + .1804375*b) / .95047)
    y = f(.2126729*r + .7151522*g + .0721750*b)
    z = f((.0193339*r + .1191920*g + .9503041*b) / 1.08883)
    return 116*y - 16, 500*(x-y), 200*(y-z)


@lru_cache(maxsize=512)
def formats(color):
    r, g, b = channels(color)
    if r == g == b:
        index = 16 if r < 8 else 231 if r > 248 else 232 + (r-8)*24//247
    else:
        index = 16 + sum(w*((v*5+127)//255) for w, v in zip((36, 6, 1), (r, g, b)))
    rgb = (r/255, g/255, b/255)
    h, light, sat = colorsys.rgb_to_hls(*rgb)
    _, saturation, value = colorsys.rgb_to_hsv(*rgb)
    hue = number(h * 360)
    ink = [1-x/value if value else 0 for x in rgb] + [1-value]
    lstar, a, bstar = lab_d65(rgb)
    chroma = math.hypot(a, bstar)
    angle = 0 if r == g == b else math.degrees(math.atan2(bstar, a)) % 360
    return {
        'hex': color, 'fg': f'\x1b[38;2;{r};{g};{b}m', 'bg': f'\x1b[48;2;{r};{g};{b}m',
        '24': fr'\e[38;2;{r};{g};{b}m', '8': fr'\e[38;5;{index}m',
        'rgb': f'rgb({r}, {g}, {b})', 'r': str(r), 'g': str(g), 'b': str(b),
        'hsl': f'hsl({hue}, {number(100*sat)}%, {number(100*light)}%)',
        'hsv': f'hsv({hue}, {number(100*saturation)}%, {number(100*value)}%)',
        'cmyk': 'cmyk(' + ', '.join(number(100*x) + '%' for x in ink) + ')',
        'lch': f'lch({number(lstar)}, {number(chroma)}, {number(angle)})',
        'lab': f'lab({number(lstar)}, {number(a)}, {number(bstar)})',
    }


def metric(color, fmt='hex'):
    if fmt not in FORMATS:
        raise ValueError('unsupported color format: ' + fmt)
    return color if fmt == 'hex' else formats(color)[fmt]


def quote(value, powershell=False):
    if powershell:
        if value.startswith('\x1b'):
            return "([string][char]27 + '" + value[1:] + "')"
        return "'" + value.replace("'", "''") + "'"
    if value.startswith('\x1b'):
        return "$'\\e" + value[1:] + "'"
    return shlex.quote(value)


def shell_rows(name, color, shell):
    values = formats(color)
    if shell == 'tsv':
        for key in FORMATS:
            yield f'{name}\t{key}\t{values[key]}'
    elif shell == 'fish':
        for key in FORMATS:
            yield f"set -g dots_color_{name}_{key} '" + values[key] + "'"
    else:
        yield 'declare -gA ' + name + '=(' + ' '.join(
            f'[{key}]=' + quote(values[key]) for key in FORMATS) + ')'


def fish_rows(colors):
    yield 'for _dots_name in $_DOTS_THEME_FORMAT_NAMES'
    yield '    set -e $_dots_name'
    yield 'end'
    yield 'set -g _DOTS_THEME_FORMAT_NAMES'
    yield 'if not set -q _dots_option_DOTS_INIT_COLORS; or test "$_dots_option_DOTS_INIT_COLORS" != 0'
    for name, color in colors.items():
        yield from shell_rows(name, color, 'fish')
        yield 'set -ga _DOTS_THEME_FORMAT_NAMES ' + ' '.join(f'dots_color_{name}_{key}' for key in FORMATS)
    yield 'end'


if __name__ == '__main__':
    if len(sys.argv) == 3:
        print(metric(sys.argv[1], sys.argv[2]))
    else:
        colors = {}
        for line in sys.stdin:
            name, color = line.rstrip('\n').split('\t')
            if not re.fullmatch(r'[a-z_][a-zA-Z0-9_]*', name) or not re.fullmatch(r'#[a-fA-F0-9]{6}', color):
                sys.exit('invalid shell color entry')
            colors[name] = color
        if sys.argv[1] == 'fish':
            print(*fish_rows(colors), sep='\n')
        else:
            for name, color in colors.items():
                for row in shell_rows(name, color, sys.argv[1]):
                    print(row)
