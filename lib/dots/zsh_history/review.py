"""Masked selection. Only an explicit request may display a single entry."""
from contextlib import nullcontext
import os
import sys

from interaction import RichSelector, SelectionEnded, SelectionEvent, gum_confirm, terminal
from .records import LABELS


def approve(ui, action):
    ui.detail('Writers', 'Keep other Zsh shells idle during this change.', '93')
    accepted = gum_confirm(action + '?', action=action)
    if accepted is None:
        accepted = input(action + '? [y/N] ').strip().lower() in ('y', 'yes')
    if not accepted:
        raise SelectionEnded(130)


def reveal(ui, number, entry):
    if not terminal() or os.environ.get('TERM', 'dumb') in ('', 'dumb'):
        ui.detail('Hidden', 'Reveal needs a full-screen terminal.')
        return
    # No FZF preview file, pager, process arguments or command interpolation.
    # repr makes control, direction and format characters visible and inert.
    try:
        sys.stdout.write('\033[?1049h\033[2J\033[H')
        ui.heading(f'History #{number}')
        print(repr(entry.text))
        input('[Enter] Hide')
    finally:
        sys.stdout.write('\033[2J\033[H\033[?1049l')
        sys.stdout.flush()


def toggle(selected, numbers):
    if numbers <= selected:
        selected.difference_update(numbers)
    else:
        selected.update(numbers)


def plain(ui, analysis, selected):
    while True:
        ui.heading(f'Zsh history · {len(selected)} selected')
        for n, reason in analysis.reasons.items():
            mark = '[x]' if n in selected else '[ ]'
            ui.emit(f'{mark} #{n}  {reason}  ********')
        ui.emit('Number toggles   g REASON toggles group')
        ui.emit('r NUMBER reveals   Enter reviews')
        ui.emit('q cancels')
        command = input('Selection > ').strip().lower()
        if not command:
            return
        if command in ('q', '\x1b'):
            raise SelectionEnded(130)
        if command.startswith('g '):
            numbers = {n for n, r in analysis.reasons.items() if r == command[2:].strip()}
            if numbers:
                toggle(selected, numbers)
                continue
        raw = command.removeprefix('r ').strip()
        if raw.isdecimal() and len(raw) <= 12 and int(raw) in analysis.reasons:
            n = int(raw)
            if command.startswith('r '):
                reveal(ui, n, analysis.entries[n-1])
            else:
                toggle(selected, {n})
            continue
        ui.detail('Invalid', 'Choose a listed number or reason.', '93')


def review(ui, analysis):
    selected = set(analysis.selected)
    selector = RichSelector()
    if selector.backend != 'fzf':
        plain(ui, analysis, selected)
        return selected

    from files.picker import fzf_colors
    from menu_tmux import TmuxContext
    context = TmuxContext.from_environment() if os.environ.get('DOTS_MENU_CONTEXT') else None
    numbers = list(analysis.reasons)
    frame, focus = {}, None
    while True:
        labels = []
        for n, reason in analysis.reasons.items():
            mark = ui.paint('[x]', '93') if n in selected else '[ ]'
            labels.append(f'{mark} #{n}  {LABELS[reason]}  ********')
        with context.selector_environment() if context else nullcontext(None) as environment:
            try:
                selector.fzf('Zsh history', labels, False, None, ui.color, ui.icons,
                             fzf_colors(ui), popup='center,90%,80%' if context else False,
                             environment=environment, navigation=frame, event_selection=True,
                             navigation_keys={'tab': 'toggle', 'ctrl-g': 'group', 'ctrl-r': 'reveal'},
                             query=frame.get('query', ''), focus_index=focus, hscroll=False,
                             header=f'{len(selected)} selected · Enter review · Esc cancel\n'
                                    'Tab toggle · Ctrl-G group · Ctrl-R reveal')
                return selected
            except SelectionEvent as event:
                action, focus = event.action, event.index
        if focus is None:
            continue
        n = numbers[focus]
        if action == 'reveal':
            reveal(ui, n, analysis.entries[n-1])
        elif action == 'group':
            toggle(selected, {i for i, r in analysis.reasons.items() if r == analysis.reasons[n]})
        else:
            toggle(selected, {n})
