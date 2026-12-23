#!/usr/bin/env python3
"""Render tmux quota or a harness slice, or run a reserved refresh."""
import subprocess
import sys
from pathlib import Path

from codex_quota import (COLORS, layout, options_for, provider, slice_enabled,
                         slice_reading, snapshot, work)
from status_styles import edge_style, preferences, span, style, style_fields

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'lib/dots'))
try:
    from harness_indicators import pad_icons
except ImportError:
    pad_icons = None  # A standalone copy can still display quota.


def render(value, prefs, stale=False):
    state, parts = layout(value, prefs, stale, pad_icon=pad_icons, tmux=True)
    base = style('codex_usage', '#[bold]', prefs)
    base = style('codex_usage.' + state, base + '#[fg=' + COLORS[state] + ']', prefs)
    if 'fg' in style_fields('codex_usage', prefs):
        base = style('codex_usage', base, prefs, fields=('fg',))
    def part(role, text):
        color = edge_style(text, prefs, 'codex_usage', 'codex_usage.' + state,
                           'codex_usage.surround') if role == 'surround' else ''
        return span('codex_usage.' + role, text, base + color, prefs)
    return ''.join(part(*item) for item in parts) + '#[default]'


def main(argv):
    worker = len(argv) >= 2 and argv[0] == '--_worker'
    args = argv[2:] if worker else argv
    explicit = worker and args == ['--explicit']
    harness = args[1] if len(args) == 2 and args[0] == '--slice' else None
    if args and not explicit and harness is None:
        return ''
    prefs = preferences()
    if harness is not None:
        if not worker:
            try:
                from harness_indicators import slice_glyph
            except ImportError:
                return ''
            return slice_glyph(slice_reading(harness, prefs))
        # A preference can change between reservation and worker startup.
        if not slice_enabled(harness, prefs):
            return ''
    options = options_for(prefs)
    if harness is None and not explicit and not options['enabled']:
        return ''
    tool = provider(explicit)
    if not tool:
        return ''
    if worker:
        work(argv[1], tool, options, harness or 'codex')
        return ''
    value, stale = snapshot(tool, options)
    return render(value, prefs, stale)


if __name__ == '__main__':
    try:
        print(main(sys.argv[1:]))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        print('')
