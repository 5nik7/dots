"""Private Neovim adapter. Return literal drawer and restore labels to its TUI."""
import os
from pathlib import Path
import sys

import termux_title as title


def labels(pid, start, path):
    """The embedded editor can have no controlling PTY. Verify its TUI instead."""
    app = title.app_pid()
    if not app or os.environ.get('TMUX') or (path and not path.startswith('/')):
        return
    editor = os.getppid()
    parent, _, _, name = title.proc(editor)
    if name != 'nvim' or pid not in (editor, parent):
        return
    shell, _, _, name = title.proc(pid)
    base = Path('/proc') / str(pid)
    tty = os.readlink(base/'fd/0')
    fields = (base/'stat').read_bytes().rsplit(b')', 1)[1].split()
    if (name != 'nvim' or fields[19] != start.encode() or fields[2] != fields[5]
            or os.readlink(base/'fd/1') != tty or not title.tab_for(pid, tty, app)):
        return
    # A plain Ctrl+G editor has no verified Codex thread title to extend.
    # Preserve its caller's title. Only a direct shell can restore a prompt.
    restore = ''
    if shell != app:
        name = title.proc(shell)[3]
        if name not in ('zsh', 'bash', 'sh', 'fish'):
            return
    options, _ = title.preferences()
    if not options['enabled']:
        return '', ''
    if shell != app:
        cwd = os.readlink(f'/proc/{shell}/cwd')
        restore = title.render(options, title.project(cwd), name)
    current = title.render(options, title.project(os.getcwd()), 'nvim', editor=path)
    return current, restore


if __name__ == '__main__' and len(sys.argv) == 3:
    try:
        raw = sys.stdin.buffer.read(4097)
        if len(raw) <= 4096:
            result = labels(int(sys.argv[1]), sys.argv[2], raw.decode('utf-8'))
            if result:
                print(*result, sep='\t')
    except title.ERRORS:
        pass  # A missing or stale terminal cannot identify a display target.
