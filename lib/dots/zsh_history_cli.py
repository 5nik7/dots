#!/usr/bin/env python3
"""Static Dots Zsh routes share one private, preview-first controller."""
import json
from pathlib import Path
import sys

from command_metadata import read
from help_adapters import HelpArgumentParser
from interaction import SelectionEnded, terminal
from platform_info import detect
from zsh_history.records import LABELS, MANUAL, analyze


def arguments(argv):
    route = ['zsh']
    if argv[:1] == ['history']:
        route.append(argv.pop(0))
        if argv and argv[0] in ('clean', 'backups', 'undo', 'recover'):
            route.append(argv.pop(0))
    metadata = read(Path(__file__).resolve().parents[2] / 'bin' / ('dots-' + '-'.join(route)))
    parser = HelpArgumentParser(prog='dots ' + ' '.join(route), description=metadata['summary'],
                                allow_abbrev=False, usage='%(prog)s ' + metadata['usage'])
    for flag, _, _, help_text in metadata['option']:
        parser.add_argument(flag, action='store_true', help=help_text)
    for _, _, help_text in metadata['argument']:
        parser.add_argument('id', metavar='ID', help=help_text)
    if len(route) == 1:
        parser.epilog = 'Use dots zsh history to preview cleanup.'
    elif len(route) == 2:
        parser.epilog = 'Commands: clean, backups, undo ID, recover ID'
    args = parser.parse_args(argv)
    if len(route) == 1:
        parser.print_help()
        raise SystemExit(0)
    return route[-1], args


def summary(ui, data):
    ui.heading('Zsh history')
    for key in ('entries', 'multiline', 'unicode'):
        ui.detail(key.capitalize(), f'{data[key]:,}')
    if not data['candidates']:
        ui.detail('Result', 'No cleanup candidates.', '92')
        return
    for manual, title in ((False, 'Selected for removal'), (True, 'Manual review')):
        rows = [(label, data['reasons'][k]) for k, label in LABELS.items()
                if k in data['reasons'] and (k in MANUAL) == manual]
        if rows:
            ui.emit()
            ui.heading(title)
            column = max(len(label) for label, _ in rows)
            for label, count in rows:
                ui.detail_spans(label, [(f'{count:,}', '93' if not manual else None)], label_width=column)
    ui.emit()
    ui.detail('Selected', f"{data['selected']:,}", '93')
    ui.detail('Remaining', f"{data['remaining']:,}", '92')


def run(action, args):
    if detect()['platform'] == 'windows':
        raise ValueError('Zsh history maintenance is unavailable on native Windows. Use Termux, Linux or WSL.')
    from files.catalog import Presentation
    from zsh_history.storage import HistoryStore, PENDING, snapshot
    interactive = action in ('clean', 'undo', 'recover')
    if interactive and not terminal():
        raise ValueError('History changes require an interactive terminal')
    store = HistoryStore()
    ui = None if getattr(args, 'json', False) else Presentation()
    if action == 'backups':
        rows = store.transactions()
        if ui is None:
            print(json.dumps(dict(schema=1, transactions=rows)))
            return
        ui.heading('Zsh history backups')
        if not rows:
            ui.detail('Result', 'No transactions recorded.')
        for row in rows:
            ui.emit()
            ui.detail(row['action'].capitalize(), row['created'])
            ui.detail('Status', row['status'])
            ui.emit(ui.paint(row['id'], '96'))
            ui.detail('Action', 'undo' if row['status'] == 'complete' else 'recover')
        return

    current = snapshot(store.path)
    if action in ('history', 'clean'):
        analysis = analyze(current.data, args.ignore_trailing_whitespace)
        data = analysis.summary()
        if ui is None:
            print(json.dumps(data))
            return
        summary(ui, data)
        if not analysis.reasons:
            return
        if action == 'history':
            ui.detail('Review', 'dots zsh history clean' +
                      (' --ignore-trailing-whitespace' if args.ignore_trailing_whitespace else ''))
            return

    from zsh_history.review import approve, review
    if action == 'recover':
        doc = store.load(args.id)
        if doc['status'] not in PENDING:
            raise ValueError('This history transaction does not need recovery')
        ui.heading('Recover interrupted Zsh history change')
        ui.emit(args.id)
        ui.detail('Status', doc['status'])
        approve(ui, 'Roll back')
        store.recover_reviewed(args.id, current, doc)
        ui.detail('Result', 'Recovered Zsh history.', '92')
    else:
        if action == 'clean':
            selected = review(ui, analysis)
            if not selected:
                ui.detail('Result', 'Nothing selected. History unchanged.')
                return
            new = analysis.render(selected)
            ui.heading('Review Zsh history cleanup')
            ui.detail('Remove', f'{len(selected):,}', '93')
            ui.detail('Remaining', f'{len(analysis.entries)-len(selected):,}')
        else:
            new, appended = store.undo_bytes(args.id, current)
            ui.heading('Restore Zsh history')
            ui.emit(args.id)
            ui.detail('Preserve', f'{appended:,} appended bytes')
        ui.detail('Target', '~/.zsh_history')
        ui.detail('Backup', 'Keep a private copy of the current file.')
        approve(ui, 'Clean history' if action == 'clean' else 'Restore history')
        key = store.publish(action, current, new)
        ui.detail('Result', 'History updated.' if key else 'History unchanged.', '92')
        if not key:
            return
        ui.heading('Undo')
        ui.emit('dots zsh history undo ' + key)
    ui.detail('Next', 'Reopen existing Zsh shells to refresh in-memory history.')


def main():
    action, args = arguments(sys.argv[1:])
    try:
        run(action, args)
        return 0
    except (KeyboardInterrupt, EOFError, SelectionEnded):
        return 130
    except (OSError, ValueError, KeyError, TypeError) as error:
        from files.catalog import Presentation
        if type(error) is ValueError:
            message = str(error)
        elif isinstance(error, FileNotFoundError):
            message = 'History file, transaction or recovery payload missing.'
        else:
            message = 'Cannot safely access Zsh history or its transaction records.'
        Presentation(sys.stderr).detail('Error', message, '91')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
