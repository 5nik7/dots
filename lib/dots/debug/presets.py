"""Preview the installed progress presets without changing the selected style."""
from fractions import Fraction
import json
import time

from debug.demo import presentation
from progress import DELAY, INTERVAL, Progress, _addressed_row, clip, configured, eligible, terminal_columns
from progress_preferences import ASCII_SPINNER, Appearance, presets


HEADINGS = {'spinner': 'Spinner presets', 'progbar': 'Progress bar presets'}


class Preview(Progress):
    """Keep the normal two-row progress lifetime and page through labeled samples."""

    def __init__(self, ui, groups, duration):
        from style_config import current
        super().__init__('', mode_override='both', fresh_line=ui.stream)
        self.resolve_styles()
        styles = current()
        self.groups = []
        for kind, selected in groups.items():
            rows = []
            width = max(map(len, selected.values()))
            for number, name in selected.items():
                appearance = (Appearance(styles, spinner=name) if kind == 'spinner'
                              else Appearance(styles, progress_bar=name))
                gap = ' ' if kind == 'spinner' else '  '
                rows.append((f'{number:>2} {name:<{width}}{gap}', appearance))
            self.groups.append((kind, rows))
        self.family_ticks = round(duration / INTERVAL)

    def sample(self, kind, prefix, appearance, width, icons, frame=None, value=Fraction(3, 5)):
        parts = [(prefix, self.label_style)]
        if kind == 'spinner':
            frames = appearance.frames if icons else ASCII_SPINNER
            sample = frames if frame is None else appearance.spinner(frame, icons, padded=True)
            parts.append((sample, self.marker_style))
        else:
            glyphs = appearance.glyphs(icons)
            size = width - len(prefix) - len(glyphs['left'] + glyphs['right']) - 5
            if size > 0:
                parts.extend(appearance.bar(value, size, frame or 0, icons))
            parts.append((f' {int(value * 100):3}%', appearance.colors['percentage']))
        return parts

    def lines(self, frame, width, color, icons, *, footer=False):
        # Resolve the visible page against the current width on every redraw.
        family, offset = divmod(frame, self.family_ticks)
        kind, rows = self.groups[family % len(self.groups)]
        columns = 1
        if kind == 'spinner':
            # Fit actual groups. Only one preset has a three-cell marker.
            sizes = [len(label) + (a.spinner_width if icons else 1) + 1 for label, a in rows]
            columns = max(1, min(len(rows), (width + 1) // min(sizes)))
            while columns > 1 and any(sum(sizes[i:i+columns]) > width + 1
                                      for i in range(0, len(rows), columns)):
                columns -= 1
        pages = (len(rows) + 2 * columns - 1) // (2 * columns)
        page, tick = divmod(offset * pages, self.family_ticks)
        value = min(Fraction(tick, max(1, self.family_ticks - pages)), 1)
        result = []
        for row in range(2):
            start = (page * 2 + row) * columns
            parts = []
            for label, appearance in rows[start:start + columns]:
                if parts:
                    parts.append((' ', ''))
                parts.extend(self.sample(kind, label, appearance, width, icons, frame, value))
            visible, cells = [], 0
            for text, code in parts:
                piece, used = clip(text, width - cells)
                visible.append((piece, code))
                cells += used
            result.append((_addressed_row(visible, color, self.label_style), cells))
        return result

    def snapshot(self, ui):
        width = max(1, terminal_columns(ui.stream) - 1)
        for index, (kind, rows) in enumerate(self.groups):
            if len(self.groups) > 1:
                if index:
                    ui.emit()
                ui.heading(HEADINGS[kind])
            for label, appearance in rows:
                parts = self.sample(kind, label, appearance, width, ui.icons)
                ui.emit(''.join(ui.paint_guide(text, code) for text, code in parts))


def run(args, parser):
    groups = {}
    for kind in HEADINGS if args.action == 'progress' else (args.action,):
        groups[kind] = {number: name for number, name in presets(kind).items()
                        if args.preset in ('all', number, name)}
        if not groups[kind]:
            parser.error(f'unknown {kind} preset, use all or a listed number or name')
    if args.duration is not None and not 1 <= args.duration <= 60:
        parser.error('--duration requires an integer from 1 to 60')
    if args.loop and (args.static or args.json):
        parser.error('--loop cannot be combined with --static or --json')
    if args.json:
        rows = {kind: [dict(id=number, name=name) for number, name in selected.items()]
                for kind, selected in groups.items()}
        print(json.dumps(dict(version=1, mock=True, kind=args.action,
                              presets=rows if args.action == 'progress' else rows[args.action])))
        return 0

    with configured(True):
        animated = not args.static and eligible('both')
        if args.loop and not animated:
            parser.error('--loop requires usable stdout and stderr terminals')
        ui = presentation()
        duration = args.duration or 4
        meter = Preview(ui, groups, duration)
        if args.action != 'progress':
            ui.heading(HEADINGS[args.action])
        if animated:
            if args.action == 'progress':
                ui.heading('Spinners, then progress bars')
            ui.stream.flush()
            with meter:
                time.sleep(DELAY + duration * len(groups))
                while args.loop:
                    time.sleep(duration * len(groups))
        meter.snapshot(ui)
    return 0
