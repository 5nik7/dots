"""Inert progress glyph/style preferences shared by Config and renderers."""
from functools import lru_cache
from pathlib import Path
import re
import unicodedata

GLYPHS = dict(filled='━', empty='-', left='[', right=']')
ASCII = dict(filled='#', empty='-', left='[', right=']')
ROLES = ('filled', 'empty', 'surround', 'percentage')
ASCII_SPINNER = '|/-\\'


@lru_cache(maxsize=2)
def _table(kind):
    """Read shipped data once. Private-use glyphs are allowed only here."""
    filename = {'spinner': 'spinners.tsv', 'progbar': 'progress_bars.tsv'}[kind]
    try:
        lines = Path(__file__).with_name(filename).read_text(encoding='utf-8').splitlines()
    except (OSError, UnicodeError):
        return ()
    rows = []
    for line in lines:
        row = re.fullmatch(r'([0-9]+)\t([a-z][a-z0-9-]*)\t([^\x00-\x1f\x7f-\x9f]+)', line)
        if row:
            rows.append(row.groups())
    return tuple(rows)


def presets(kind):
    return {number: name for number, name, _ in _table(kind)}


def _data(kind, preset):
    for number, name, data in _table(kind):
        if preset in (name, number):
            return name if data == '-' else data
    return ''


def spinner_frames(preset):
    return _data('spinner', preset)


def cell_width(char):
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ('W', 'F') else 1


def valid_symbol(name, value):
    if not isinstance(value, str): return False
    if value == '': return name in ('left', 'right')
    return (len(value) == 1 and value.isprintable() and not unicodedata.combining(value)
            and unicodedata.category(value)[0] not in ('C', 'M')
            and not (0x1160 <= ord(value) <= 0x11ff or 0xd7b0 <= ord(value) <= 0xd7ff)
            and unicodedata.east_asian_width(value) not in ('W', 'F'))


def fields(styles, role):
    baseline = (styles.style('ui.heading', {'fg': 'bright_cyan'}, app='cli')
                if role in ('filled', 'percentage') else {'fg': 'muted'})
    return styles.style('progress.'+role, baseline, app='cli')


class Appearance:
    def __init__(self, styles=None, *, spinner='braille', progress_bar='default'):
        self.frames = spinner_frames(spinner) or ASCII_SPINNER
        # Compact presets use one glyph per frame. Spaces separate longer ASCII frames.
        self._cycle = self.frames.split() if ' ' in self.frames else self.frames
        widths = [sum(map(cell_width, frame)) for frame in self._cycle]
        self.spinner_width = max(widths)
        self._padded = [frame + ' ' * (self.spinner_width - width)
                        for frame, width in zip(self._cycle, widths)]
        self.symbols = dict(GLYPHS)
        self.caps = None
        self.colors = dict(filled='96', percentage='96', empty='90', surround='90')
        if styles is not None:
            self.colors = {role: styles.sgr_fields(fields(styles, role)) for role in ROLES}

        cells = _data('progbar', progress_bar)
        if cells == 'ascii':
            self.symbols = dict(ASCII)
        elif len(cells) == 6:
            left, empty, right, full_left, filled, full_right = cells
            self.symbols = dict(left=left, empty=empty, right=right, filled=filled)
            self.caps = full_left, full_right
        elif styles is not None:
            for name, default in GLYPHS.items():
                value = styles.icon('progress.bar.'+name, default, app='cli')
                if valid_symbol(name, value): self.symbols[name] = value

    def glyphs(self, icons):
        if icons:
            return self.symbols
        return {name: value if value.isascii() else ASCII[name]
                for name, value in self.symbols.items()}

    def bar(self, value, size, frame, icons):
        """Return styled spans for an interior of size cells plus both ends."""
        glyphs, styles = self.glyphs(icons), self.colors
        left, right = glyphs['left'], glyphs['right']
        left_style = right_style = styles['surround']
        if self.caps and icons:
            started = value is not None and value > 0
            complete = value == 1
            if started: left = self.caps[0]
            if complete: right = self.caps[1]
            left_style = styles['filled' if started else 'empty']
            right_style = styles['filled' if complete else 'empty']
        if value is None:
            point = frame % (2 * (size - 1)) if size > 1 else 0
            before, filled = min(point, 2 * (size - 1) - point), 1
        else:
            before, filled = 0, int(size * value)
        return [(left, left_style),
                (glyphs['empty'] * before, styles['empty']),
                (glyphs['filled'] * filled, styles['filled']),
                (glyphs['empty'] * (size-before-filled), styles['empty']),
                (right, right_style)]

    def spinner(self, frame, icons, *, padded=False):
        frames = (self._padded if padded else self._cycle) if icons else ASCII_SPINNER
        return frames[frame % len(frames)]
