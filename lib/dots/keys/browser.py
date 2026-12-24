"""In-memory views and compact mode selection over one inert binding snapshot."""
import os
import json
from contextlib import contextmanager

from keys.presentation import binding_label, column_widths, menu_layout, picker_colors, styles, terminal_dimensions
from menus import Entry, Menu, styled_labels


@contextmanager
def selector_viewport(ui):
    """Use a single client measurement for row layout and FZF popup sizing."""
    context = getattr(ui, 'menu_context', None)
    if context:
        from menu_popup import viewport
        with context.selector_environment() as environment:
            yield viewport(environment), environment
        return

    size = terminal_dimensions()
    environment = None
    if os.environ.get('TMUX'):
        # A pane-only run-shell has no tty for the selector to measure.
        environment = dict(DOTS_MENU_COLUMNS=str(size[0]), DOTS_MENU_LINES=str(size[1]))
    yield size, environment


def view(ui, rows, app, mode, columns):
    """Keep original indices while fitting columns to the visible list pane."""
    indices = [i for i, row in enumerate(rows) if mode is None or row['mode'] == mode]
    position = 'down' if columns < 100 else 'right'
    width = max(1, (int(columns * .99) if os.environ.get('TMUX') else columns) - 4)
    if position == 'right':
        width = max(1, width - int(width * .45) - 2)
    widths = column_widths(ui, [rows[i] for i in indices], width, app is None, mode is None)
    codes = styles(ui)
    labels = [binding_label(ui, row, codes, app is None, mode is None, widths) for row in rows]
    return labels, indices, position


def choose_mode(ui, rows, current):
    from interaction import RichSelector, SelectionEvent
    from files.picker import fzf_colors
    modes = [None, *sorted({row['mode'] for row in rows}, key=lambda value: (value.casefold(), value))]
    def entry(mode):
        if mode is None:
            return Entry('all', 'all')
        identity = 'mode:'+mode if mode.isprintable() else 'mode-json:'+json.dumps(mode, ensure_ascii=True)
        return Entry(identity, ui.clean(mode) or '(empty)')
    menu = Menu('keys:modes', 'Modes', tuple(entry(mode) for mode in modes))
    header = 'Enter: select  Esc: back\nCtrl-C: cancel'
    popup = bool(os.environ.get('TMUX'))
    focus = modes.index(current) + 1 if current in modes else 1
    with selector_viewport(ui) as (size, environment):
        labels, width, height = menu_layout(ui, lambda view: styled_labels(menu, view, compact=True),
                                          size=size, header=header, popup=popup)
        try:
            selected = RichSelector().fzf(((ui.icon('navigation.keys', '󰌆') + ' ') if ui.icons else '') + 'modes',
                labels, False, None, ui.color, ui.icons, picker_colors(fzf_colors(ui)),
                popup=f'center,{width},{height}' if popup else False, popup_resolved=popup,
                height=height, header=header, info='inline-right', environment=environment,
                navigation={}, navigation_keys={'esc': 'back'}, bindings=[f'load:pos({focus})'])
        except SelectionEvent as event:
            if event.action != 'back':
                raise
            return current
    return modes[selected[0]]
