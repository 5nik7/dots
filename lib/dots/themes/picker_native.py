#!/usr/bin/env python3
"""Token-only native theme picker previews; no shell-evaluated filenames."""
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile

from palette_native import regular
from catalog import Presentation
from interaction import RichSelector, terminal
from picker import fzf_colors
from progress import permanent_output


def choose(themes, identities=None, files=None):
    ui = Presentation()
    rows = []
    for identity in identities or []:
        try: rows.append(dict(id=identity, directory=str(themes.directory(identity)), palette=themes.load(identity)))
        except (ValueError, OSError) as error: rows.append(dict(id=identity, error=str(error)))
    if files is not None: rows = [dict(path=str(p), name=p.name) for p in files]
    labels = [ui.paint(r['id'], '94') if 'id' in r else ui.resource(r['path']) for r in rows]
    with tempfile.TemporaryDirectory(prefix='dots-theme-picker-') as directory:
        snapshot = Path(directory) / 'items.json'
        snapshot.write_text(json.dumps(dict(rows=rows, color=ui.color, icons=ui.icons)), encoding='utf-8')
        snapshot.chmod(0o600)
        if os.name == 'nt':
            prefix = '& $env:DOTS_PICKER_PYTHON -B $env:DOTS_PICKER_HELPER'
            argument = '$env:DOTS_PICKER_SNAPSHOT'
        else:
            prefix = '"$DOTS_PICKER_PYTHON" -B "$DOTS_PICKER_HELPER"'
            argument = '"$DOTS_PICKER_SNAPSHOT"'
        preview = (prefix + ' preview ' + argument + ' {1}', prefix + ' cycle ' + argument,
                   dict(DOTS_PICKER_PYTHON=sys.executable, DOTS_PICKER_HELPER=str(Path(__file__).resolve()),
                        DOTS_PICKER_SNAPSHOT=str(snapshot), DOTS_PROGRESS='never'))
        selector = RichSelector()
        if identities is not None and selector.backend == 'fzf':
            if not terminal() or not labels:
                raise ValueError('theme selection requires a terminal and available themes')
            header = 'Alt-C views\nEnter review\nEsc cancel'
            bindings = ['resize:refresh-preview']
            if ui.icons:
                header = 'Alt-B blocks\n' + header
                bindings.append(f'alt-b:execute-silent({prefix} block {argument})+refresh-preview')
            with permanent_output():
                return selector.fzf('Theme', labels, False, preview, ui.color, ui.icons, fzf_colors(ui),
                                    preview_position='right', preview_size=60, preview_frame=False,
                                    header=header, bindings=bindings)[0]
        return selector.pick('Theme' if identities is not None else 'Background', labels,
                             preview=preview, color=ui.color, icons=ui.icons, colors=fzf_colors(ui))[0]


def main(args):
    action, snapshot, *tokens = args
    path = Path(snapshot)
    doc = json.loads(regular(path))
    mode_path = path.with_suffix('.mode')
    mode, step = map(int, regular(mode_path).split()) if mode_path.exists() else (0, 0)
    if action in ('cycle', 'block'):
        if action == 'block':
            mode, step = 0, step + 1
        else:
            mode = (mode + 1) % (3 if doc['rows'] and 'id' in doc['rows'][0] else 2)
        mode_path.write_text(f'{mode} {step}')
        return
    if action != 'preview' or len(tokens) != 1 or not tokens[0].isdecimal(): raise ValueError('invalid preview token')
    row = doc['rows'][int(tokens[0])]
    os.environ['DOTS_COLOR'] = 'always' if doc['color'] else 'never'
    os.environ['DOTS_ICONS'] = 'always' if doc['icons'] else 'never'
    ui = Presentation()
    if 'error' in row:
        ui.detail('Unavailable', row['error'])
    elif 'palette' in row:
        from palette_views import emit
        os.environ['_DOTS_THEME_BLOCK_STEP'] = str(step)
        emit([(row['palette'], Path(row['directory']))], ('colors', 'styles', 'syntax')[mode])
        return
    else:
        image = Path(row['path'])
        ui.resource_detail('Background', image)
        if image.is_file() and not image.is_symlink():
            ui.detail('Size', str(image.stat().st_size) + ' bytes')
            if mode == 0 and shutil.which('chafa'):
                subprocess.run(['chafa', '--format=symbols', '--size=60x20', '--', str(image)], timeout=5)
    ui.emit('  Alt-C: switch preview view. Enter reviews the selection.')


if __name__ == '__main__':
    try: main(sys.argv[1:])
    except (ValueError, OSError, IndexError, subprocess.TimeoutExpired) as error:
        print('Preview unavailable: ' + str(error)); sys.exit(1)
