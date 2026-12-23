#!/usr/bin/env python3
"""Render one Termux session snapshot as trusted tmux styles and numeric labels."""

import json
from pathlib import Path
import re
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from style_preferences import glyph


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'lib/dots'))
import codex_attention
from harness_indicators import MODES, activity_layers, count_text, marker_gap, marker_segments, numeral_text, slice_glyph


COLOR = re.compile(r"(?:#[0-9a-fA-F]{6}|default|(?:bright)?(?:black|red|green|yellow|blue|magenta|cyan|white))\Z")
TTY = re.compile(r"pts/[0-9]+\Z")


def validate_tabs(snapshot, colors, width, compact_badge, separator_fg, separator_bg):
    """Share validation between the status strip and legacy split records."""
    if len(colors) != 4 or not all(COLOR.fullmatch(color) for color in colors):
        raise ValueError("invalid colors")
    if not isinstance(snapshot, dict) or type(snapshot.get("count")) is not int:
        raise ValueError("invalid snapshot")
    sessions = snapshot.get("sessions")
    if not isinstance(sessions, list) or snapshot["count"] != len(sessions):
        raise ValueError("invalid session count")
    if width is not None and (type(width) is not int or width < 0):
        raise ValueError("invalid width")
    if compact_badge and (not isinstance(separator_fg, str) or not COLOR.fullmatch(separator_fg)):
        raise ValueError("invalid separator color")
    if separator_bg is not None and (not isinstance(separator_bg, str) or not COLOR.fullmatch(separator_bg)):
        raise ValueError("invalid separator color")
    terminals, pids = set(), set()
    for session in sessions:
        if not isinstance(session, dict):
            raise ValueError("invalid session")
        terminal, pid = session.get("tty"), session.get("pid")
        if (not isinstance(terminal, str) or not TTY.fullmatch(terminal)
                or type(pid) is not int or pid <= 0 or terminal in terminals or pid in pids):
            raise ValueError("invalid session identity")
        terminals.add(terminal)
        pids.add(pid)
    return sessions


def render(snapshot, tty, colors, width=None, split_current=False, split_badge=False,
           compact_badge=False, separator_fg=None, separator_bg=None, dim_inactive=True):
    """Preserve discovery order; never forward process names or arbitrary styles."""
    if sum((split_current, split_badge, compact_badge)) > 1:
        raise ValueError("conflicting split modes")
    sessions = validate_tabs(snapshot, colors, width, compact_badge, separator_fg, separator_bg)
    split = split_current or split_badge or compact_badge
    entries = []
    tty = tty.removeprefix("/dev/")
    for number, session in enumerate(sessions, 1):
        current = session['tty'] == tty
        bg, fg = colors[2:] if current else colors[:2]
        focus = "focus" if current else "on"
        directive = f"list={focus}," if width is None and not split else ""
        weight = ("bold,noreverse," + ("dim" if dim_inactive else "nodim")) if compact_badge else "bold" if split_badge else "nobold"
        entries.append((f"#[{directive}bg={bg},fg={fg},{weight},nounderscore] {number} ",
                        len(str(number)) + 2, current))
    if compact_badge:
        return compact(entries, colors[0] if separator_bg is None else separator_bg, separator_fg, width)
    if width is None and not split:
        return "".join(entry[0] for entry in entries)
    if width is None:
        width = sum(entry[1] for entry in entries)
    if not entries or width == 0:
        return "||" if split_badge else "|" if split_current else ""
    current = next((i for i, entry in enumerate(entries) if entry[2]), 0)
    left, right = current, current + 1
    size = entries[current][1]
    if size > width:
        return "||" if split_badge else "|" if split_current else ""
    while True:
        candidates = []
        if left > 0:
            candidates.append((left - 1, right, size + entries[left - 1][1]))
        if right < len(entries):
            candidates.append((left, right + 1, size + entries[right][1]))
        candidates = [c for c in candidates
                      if c[2] + (c[0] > 0) + (c[1] < len(entries)) <= width]
        if not candidates:
            break
        left, right, size = min(candidates, key=lambda c: abs((current - c[0]) - (c[1] - current - 1)))
    # Markers use the row style, not either neighboring number's background.
    output = ("#[default]<" if left > 0 and size < width else "")
    for index in range(left, right):
        entry = entries[index]
        if split_badge and entry[2]:
            # Only a validated number crosses this boundary. The config joins
            # the optional project name and owns the whole badge's padding.
            output += f"#[default]|{index + 1}|"
        else:
            output += entry[0]
        if split_current and entry[2]:
            output += "#[default]|"
    output += "#[default]"
    if right < len(entries) and size + (left > 0) < width:
        output += ">"
    if split and "|" not in output:
        output += "||" if split_badge else "|"
    return output


def compact(entries, background, foreground, width):
    """Three fields with empty strings for absent groups and no boundary dividers."""
    if len(entries) < 2 or width == 0:
        return "||"
    divider = f"#[bg={background},fg={foreground},nobold,nounderscore,noreverse,nodim]│"
    current = next((i for i, entry in enumerate(entries) if entry[2]), 0)
    left, right = current, current + 1
    size = entries[current][1]
    if width is None:
        width = sum(entry[1] for entry in entries) + len(entries) - 1
    if size > width:
        return "||"
    while True:
        candidates = []
        if left:
            candidates.append((left - 1, right, size + entries[left - 1][1] + 1))
        if right < len(entries):
            candidates.append((left, right + 1, size + entries[right][1] + 1))
        # Each overflow marker also owns its adjoining divider cell.
        candidates = [c for c in candidates
                      if c[2] + 2 * (c[0] > 0) + 2 * (c[1] < len(entries)) <= width]
        if not candidates:
            break
        left, right, size = min(candidates, key=lambda c: abs((current - c[0]) - (c[1] - current - 1)))
    before, after, number = [], [], ""
    if left and size + 2 <= width:
        before.append("#[default]<")
        size += 2
    for index in range(left, right):
        if entries[index][2]:
            number = str(index + 1)
        else:
            (after if number else before).append(entries[index][0])
    if right < len(entries) and size + 2 <= width:
        (after if number else before).append("#[default]>")
    def group(parts):
        return divider.join(parts) + "#[default]" if parts else ""
    return "|".join((group(before), number, group(after)))


def tab_marker(value, kind, preferences):
    """Match the window indicator cascade and suppress ordinary idle tabs."""
    indicators = preferences.get('options', {}).get('indicators', {})
    activity = codex_attention.display_state(value)
    editor = None
    todo_idle = False
    suffix = 'waiting' if value.get('background_wait', activity == 'waiting') else None
    if activity == 'question':
        layers, suffix = ['question'], 'question'
    elif kind:
        layers = ['attention'] if kind == 'regular' else ['finished']
        if kind == 'plan_ready':
            layers.append('plan_ready')
        if kind != 'regular':
            suffix = None
    elif value.get('editor') in MODES and indicators.get('editor', {}).get('enabled', True):
        editor = value['editor']
        layers, suffix = ['open'], None
    elif activity == 'idle':
        if not codex_attention.todo_idle(value):
            return '', [], None, None, ''
        todo_idle = True
        layers = ['open', 'plan_idle'] if value.get('plan') else ['open']
    else:
        layers = activity_layers(value, indicators)
    provider, marker, tail = marker_segments(value.get('harness','codex'), layers, suffix, indicators,
                                    preferences.get('icons', {}), editor=editor, todo_idle=todo_idle)
    return marker, layers, provider, editor, tail


def weekly_reading(harness, prefs):
    # Only a visible slice needs the optional quota adapter.
    try:
        from codex_quota import slice_reading
        return slice_reading(harness, prefs)
    except (ImportError, OSError, ValueError, TypeError, AttributeError, KeyError, subprocess.SubprocessError):
        return None


def render_attention_tabs(snapshot, tty, colors, width, separator_fg, separator_bg,
                          states, undisplayed, alert_fg, alert_bg, preferences=None, *, slice_reading=None):
    """Whole numeric labels, a reserved orphan badge, and alerted overflow."""
    sessions = validate_tabs(snapshot, colors, width, True, separator_fg, separator_bg)
    # A singleton strip is hidden even when the worker has pending attention.
    # This affects presentation only, never delivery or acknowledgement.
    if len(sessions) <= 1 or width == 0:
        return ''
    from status_styles import alert_badge, divider, preferences as published, style, span, surrounds, format_for, cells
    preferences=published() if preferences is None else preferences
    # The native strip can run before its first preferences publication.
    preferences = {'background': separator_fg, **preferences}
    settings=format_for('tabs',preferences)
    digits=preferences.get('options',{}).get('tabs',{}).get('digits','decimal')
    badge_type=undisplayed.get('alert_type') if isinstance(undisplayed,dict) else 'regular'
    undisplayed=undisplayed.get('count',0) if isinstance(undisplayed,dict) else undisplayed
    if not all(COLOR.fullmatch(c) for c in (alert_fg, alert_bg)):
        raise ValueError('invalid attention colors')
    tty = tty.removeprefix('/dev/')
    alert = f'#[bg={alert_bg},fg={alert_fg},bold,nounderscore,noreverse,nodim]'
    def alert_style(kind):
        if kind in ('finished', 'plan_ready'):
            base = style('tabs.finished', alert+'#[fg=brightgreen]', preferences)
            return style('tabs.plan_ready', base+'#[fg=yellow]', preferences) if kind == 'plan_ready' else base
        return style('tabs.alert',alert,preferences)
    def group_style(entries):
        kind=codex_attention.alert_type(e[2] for e in entries)
        return alert_style(kind) if kind else '#[default]'
    divider_base = f'#[bg={separator_bg or colors[0]},fg={separator_fg},nobold,nounderscore,noreverse,nodim]'
    separator = divider('tabs.spacer', settings.get('separator',''), preferences, divider_base)
    divider_width=cells(separator)
    entries = []
    for i, tab in enumerate(sessions, 1):
        value = next((v for (pid, _, terminal), v in states.items()
                      if pid == tab['pid'] and terminal == tab['tty']), {})
        current = tab['tty'] == tty
        active = value.get('attention', False)
        kind=codex_attention.alert_type([value.get('alert_type') or 'regular'] if active else [],question=value.get('question',False))
        marker, layers, provider, editor, tail = tab_marker(value, kind, preferences)
        slot = None
        # Current activity is already visible in the lower row; attention must
        # still be visible there and here under conservative focus handling.
        counts = preferences.get('options', {}).get('indicators', {}).get('subagents', {})
        count = count_text(counts, value.get('subagents')) if layers else ''
        if current and not active:
            marker = count = tail = ''
        bg, fg = colors[2:] if current else colors[:2]
        state = ('alert' if kind == 'regular' else kind) if active else 'active' if current else 'inactive'
        base = alert_style(kind) if active else style('tabs.'+state, f'#[bg={bg},fg={fg},bold,nounderscore,noreverse,nodim]', preferences)
        def tab_span(part, text, parent=base):
            parent = style('tabs.'+part, parent, preferences)
            if state == 'plan_ready':
                parent = style('tabs.finished.'+part, parent, preferences)
            return span('tabs.'+state+'.'+part, text, parent, preferences)
        before,after=surrounds('tabs',state,base,preferences,'tabs.'+state,background=bg)
        text=before+tab_span('number',numeral_text(i,digits))
        if marker or count or tail:
            markerbase = base
            if layers[0] in ('working', 'waiting'):
                markerbase = style('ui.accent', markerbase+'#[fg=blue,bold]', preferences)
                markerbase = style('status.'+layers[0], markerbase, preferences)
                markerbase = style('icons.status.'+layers[0], markerbase, preferences)
            elif layers[0] == 'open':
                markerbase = style('indicators.open.inactive', markerbase+'#[nobold,nodim]', preferences)
            markerfmt = {}
            for layer in layers:
                if layer == 'plan':
                    markerbase += '#[fg=magenta]'
                markerbase = style('indicators.'+layer, markerbase, preferences)
                formatting = format_for('indicators',preferences).get(layer, {})
                if layer != 'finished' or layers[-1] != 'plan_ready':
                    markerfmt.update((k,v) for k,v in formatting.items() if v is not None)
            harness = value.get('harness', 'codex')
            for layer in layers:
                markerbase = style('harness.' + harness + '.' + layer, markerbase, preferences)
            if editor:
                markerbase = style('indicators.editor.' + editor, markerbase, preferences)
            def marker_span(part):
                role = '.spacer' if part == 'spacer' else '.surround'
                parent = markerbase
                for layer in layers[:-1]:
                    parent = style('indicators.'+layer+role, parent, preferences)
                return span('indicators.'+layers[-1]+role, markerfmt.get(part,''), parent, preferences)
            text+=tab_span('spacer',settings.get('spacer',' '))
            text+=marker_span('before')
            if marker:
                icon = tab_span('icon',marker,markerbase)
                if provider:
                    # The fallback and every slice have identical cell widths.
                    # Keep the exact insertion point until after clipping.
                    slot = (provider, len(text) + icon.index(marker[0]))
                text += icon
            if tail:
                waitbase = markerbase
                for role in ('status.waiting','icons.status.waiting','indicators.waiting','harness.'+harness+'.waiting'):
                    waitbase = style(role, waitbase, preferences)
                if 'plan' in layers:
                    waitbase = style('indicators.plan', waitbase+'#[fg=magenta]', preferences)
                    waitbase = style('harness.'+harness+'.plan', waitbase, preferences)
                waitfmt = format_for('indicators',preferences).get('waiting',{})
                for part in ('before','icon','after','spacer'):
                    if part == 'icon':
                        text += tab_span('icon',tail,waitbase)
                    else:
                        role = 'spacer' if part == 'spacer' else 'surround'
                        text += span('indicators.waiting.'+role,waitfmt.get(part,''),waitbase,preferences)
            if count:
                countbase = style('tabs.icon', markerbase, preferences)
                if state == 'plan_ready':
                    countbase = style('tabs.finished.icon', countbase, preferences)
                countbase = style('tabs.'+state+'.icon', countbase, preferences)
                if harness == 'codex':
                    countbase = style('agents.subagent_count', countbase+'#[fg=brightblue,bold]',
                                      preferences, fields=('fg','bold'))
                text += marker_gap(tail or marker) + span('indicators.subagents', count, countbase, preferences)
            text+=marker_span('after')+marker_span('spacer')+base
        text+=after+'#[default]'
        entries.append((text, cells(text), kind, slot))
    if width is None:
        width = 30 if states or undisplayed else sum(e[1] for e in entries) + divider_width * (len(entries)-1)
    badge = ''
    if undisplayed:
        label = glyph('navigation.codex','') + f' {undisplayed}'
        badge = alert_badge('tabs',badge_type,label,alert_style(badge_type),preferences,width)
    budget = width - (cells(badge) + divider_width if badge else 0)
    selected = next((i for i, tab in enumerate(sessions) if tab['tty'] == tty), 0)
    if entries[selected][1] > budget:
        # Keep a visible attention signal even when the tab label cannot fit.
        kind = codex_attention.alert_type(e[2] for e in entries)
        if badge or not kind:
            return badge
        return alert_badge('tabs',kind,'!',alert_style(kind),preferences,width)
    left, right = selected, selected + 1
    def used(a, b):
        return sum(e[1] for e in entries[a:b]) + divider_width*(b - a - 1) + (divider_width+1) * ((a > 0) + (b < len(entries)))
    while True:
        candidates = [(a, b) for a, b in ((left - 1, right), (left, right + 1))
                      if a >= 0 and b <= len(entries) and used(a, b) <= budget]
        if not candidates:
            break
        left, right = min(candidates, key=lambda c: abs((selected - c[0]) - (c[1] - selected - 1)))
    parts, readings = [], {}
    for text, _, _, slot in entries[left:right]:
        if slot and slice_reading:
            provider, start = slot
            if provider not in readings:
                readings[provider] = slice_glyph(slice_reading(provider, preferences))
            if readings[provider]:
                text = text[:start] + readings[provider] + text[start+1:]
        parts.append(text)
    spare = budget - sum(e[1] for e in entries[left:right]) - divider_width*(len(parts) - 1)
    if left and spare >= divider_width+1:
        parts.insert(0, group_style(entries[:left]) + '<#[default]')
        spare -= divider_width+1
    if right < len(entries) and spare >= divider_width+1:
        parts.append(group_style(entries[right:]) + '>#[default]')
    if badge:
        parts.append(badge)
    return separator.join(parts)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    output = ""
    try:
        width = None
        tabs = '--tabs' in args
        if tabs:
            args.remove('--tabs')
        split_current = "--split-current" in args
        if split_current:
            args.remove("--split-current")
        split_badge = "--split-badge" in args
        if split_badge:
            args.remove("--split-badge")
        compact_badge = "--compact-badge" in args
        if compact_badge:
            args.remove("--compact-badge")
        separator_colors = {}
        identity = {}
        for arg in args[:]:
            if arg.startswith(('--client-pid=', '--socket=')):
                key, value = arg.split('=', 1)
                identity[key] = value
                args.remove(arg)
            elif arg.startswith(("--separator-fg=", "--separator-bg=", "--alert-fg=", "--alert-bg=")):
                key, value = arg.split("=", 1)
                if key in separator_colors:
                    raise ValueError("duplicate separator color")
                separator_colors[key] = value
                args.remove(arg)
        if args and args[-1].startswith("--width="):
            width = int(args.pop()[8:])
        if len(args) != 5 or not args[0].startswith("--tty="):
            raise ValueError("invalid arguments")
        tty = args[0][6:]
        if identity.get('--socket') and identity.get('--client-pid'):
            try:
                from agent_client_identity import original_tty
                tty = original_tty(identity['--socket'], identity['--client-pid'], tty) or tty
            except ImportError:
                pass
        # Directory-linked configs resolve back to the checkout. No PATH search,
        # import of private script internals, or submodule initialization.
        script = Path(__file__).resolve().parents[2] / "profiles/termux/bin/termux-sessions"
        result = subprocess.run(
            [sys.executable, "-B", str(script), "--json"],
            capture_output=True, text=True, timeout=1, check=True,
        )
        if len(result.stdout) > 65536:
            raise ValueError("oversized snapshot")
        if tabs:
            if split_current or split_badge or compact_badge:
                raise ValueError('conflicting tab rendering modes')
            states, undisplayed = codex_attention.tab_states(codex_attention.load(), typed=True)
            output = render_attention_tabs(json.loads(result.stdout), tty, args[1:], width,
                                 separator_colors.get('--separator-fg'), separator_colors.get('--separator-bg'),
                                 states, undisplayed, separator_colors.get('--alert-fg', 'brightred'),
                                 separator_colors.get('--alert-bg', 'black'), slice_reading=weekly_reading)
        else:
            output = render(json.loads(result.stdout), tty, args[1:], width,
                            split_current, split_badge, compact_badge,
                            separator_colors.get("--separator-fg"), separator_colors.get("--separator-bg"))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    # A newline clears tmux's cached successful result after errors or tab exits.
    print(output)


if __name__ == "__main__":
    main()
