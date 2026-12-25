"""Todo prompts and transient editor buffers for a single selected field."""
import os
from pathlib import Path
import stat
import subprocess
import tempfile

from interaction import SelectionEnded
from menu_input import input_text, prompt, main


def use_editor(args):
    if args.editor or args.no_editor:
        return args.editor
    from config_values import value
    return value('apps.todo.use_editor', False) is True


def _editor_command():
    from utility_runtime import require, words, ToolExit
    setting = os.environ.get('EDITOR', '').strip()
    try:
        # Accept a single executable path with spaces, or quoted argv with flags.
        argv = [setting] if os.path.isfile(setting) else words(setting)
        return [require(argv[0]), *argv[1:]]
    except (ValueError, OSError, ToolExit):
        raise ValueError('Set EDITOR to a working editor command or use --no-editor') from None


def edit_buffer(field, initial, context=None):
    """Return the new value, or None when the editor left the field alone."""
    from files.file_platform import open_nofollow
    from todo_commands import EDIT_FIELDS
    from todo_core import LIMIT
    if field not in (*EDIT_FIELDS, 'new-note'):
        raise ValueError('unknown Todo editor field')
    command = _editor_command()
    suffix = '.md' if field in ('notes', 'new-note') else '.txt'
    with tempfile.TemporaryDirectory(prefix='dots-todo-') as directory:
        path = Path(directory) / (field + suffix)
        # One editor line ending is framing. Extra blank lines belong to the user.
        seed = (initial + '\n' if initial else '').encode('utf-8')
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as stream:
            stream.write(seed)
        command.append(str(path))
        code = context.host(command) if context else subprocess.call(command)
        if code in (130, -2):
            raise SelectionEnded(130)
        if code:
            raise ValueError(f'EDITOR exited with status {code}. No changes saved.')
        if context:
            context.verify()
        fd = open_nofollow(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT:
                raise ValueError('invalid Todo editor buffer')
            raw = stream.read(LIMIT + 1)
        if raw == seed:
            return None
        if len(raw) > LIMIT or b'\0' in raw:
            raise ValueError('invalid Todo editor buffer')
        try:
            text = raw.decode('utf-8-sig').replace('\r\n', '\n').removesuffix('\n')
        except UnicodeDecodeError:
            raise ValueError('Save the Todo buffer as UTF-8') from None
        return None if text == initial else text


def new_note(args, context=None):
    if use_editor(args):
        note = edit_buffer('new-note', '', context)
        return note if note and note.strip() else None
    return prompt('', 'Add note', context, multiline=True)


if __name__ == '__main__':
    import sys
    sys.exit(main())
