"""One-line PATH views and explicit inspection of a selected shell command."""
import codecs
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys

from files.catalog import Presentation
from platform_info import detect
from style_config import ANSI, current
from utility_runtime import require, ToolExit, words


def path_directories():
    for entry in os.environ.get('PATH', '').split(os.pathsep):
        # An empty PATH entry searches the current directory.
        yield Path(entry or '.').absolute()


def termux_prefix():
    prefix = os.environ.get('TERMUX__PREFIX') or os.environ.get('PREFIX')
    return Path(prefix) if prefix and detect()['platform'] == 'termux' else None


def display_path(path, prefix):
    path = Path(path)
    home = Path(os.environ.get('HOME') or Path.home())
    for root, label in ((home, '~'), (prefix, '/usr')):
        if root is not None and path.is_relative_to(root):
            rest = path.relative_to(root)
            return Presentation.clean(label + (os.sep + str(rest) if rest.parts else ''))
    return Presentation.clean(path)


class CompactView:
    def __init__(self):
        self.ui = Presentation()
        self.prefix = termux_prefix()
        palette = current() if self.ui.color else None
        self.colors = {name: palette.sgr_color(name) if palette else str(ANSI[name])
                       for name in ('blue', 'red', 'foreground', 'bright_green')}
        self.colors['bright_green'] = '1;' + self.colors['bright_green']

    def paint(self, text, name, *, dim=False):
        # These are exact active palette colors, independent of CLI label roles.
        intensity = '2;' if dim else ''
        return f'\033[{intensity}{self.colors[name]}m{text}\033[0m' if text and self.ui.color else text

    def directory(self, path, query='', *, dim=False):
        text = display_path(path, self.prefix)
        try:
            exists = path.is_dir()
        except OSError:
            exists = False
        color = 'blue' if exists else 'red'
        if not query:
            self.ui.emit(self.paint(text, color, dim=dim))
            return
        pieces = text.split(query)
        self.ui.emit(self.paint(query, 'bright_green').join(self.paint(piece, color, dim=dim) for piece in pieces))

    def occurrence(self, path, first):
        text = display_path(path, self.prefix)
        directory, separator, name = text.rpartition(os.sep)
        self.ui.emit(self.paint(directory + separator, 'blue') +
                     self.paint(name, 'bright_green' if first else 'foreground'))


def short_path(query):
    view = CompactView()
    query = Presentation.clean(query) if query else ''
    for path in path_directories():
        view.directory(path, query)
    return 0


def command_extensions():
    native = os.environ.get('PATHEXT', '.COM;.EXE;.BAT;.CMD')
    return tuple(dict.fromkeys(['.ps1', *(ext.casefold() for ext in native.split(';') if re.fullmatch(r'\.[\w-]+', ext))]))


def command_basename(name):
    return bool(name) and Path(name).name == name and name not in ('.', '..')


def command_rows(name):
    """Yield every PATH entry, once for each match or once with no match."""
    if not command_basename(name):
        # Shell aliases can contain separators or even be named "..".
        # None of these are executable basenames to append to PATH rows.
        names = []
    elif os.name == 'nt':
        # PowerShell looks for .ps1 scripts, then native PATHEXT candidates.
        extensions = command_extensions()
        names = [name] if Path(name).suffix.casefold() in extensions else [name + ext for ext in extensions]
    else:
        names = [name]
    for directory in path_directories():
        matched = False
        for basename in names:
            path = directory / basename
            try:
                if path.is_file() and (os.name == 'nt' or os.access(path, os.X_OK)):
                    matched = True
                    yield directory, path
            except OSError:
                continue
        if not matched:
            yield directory, None


def definition_file(root, name, kind):
    prefix = 'DOTS_DEBUG_' + kind.upper() + '_'
    filename = os.environ.get(prefix + 'FILE')
    if not filename:
        return None, None
    path = Path(filename)
    if not path.is_absolute() and (kind == 'alias' or os.environ.get(prefix + 'SHELL') == 'fish'):
        return None, None
    if not path.is_file():
        return None, None
    path = path.absolute()
    raw_line = os.environ.get(prefix + 'LINE', '')
    line = int(raw_line) if raw_line.isascii() and raw_line.isdecimal() and len(raw_line) < 10 else None
    cache = Path(os.environ.get('XDG_CACHE_HOME') or Path.home()/'.cache')/'dots/startup'
    authored = path.resolve(strict=True)
    if authored.name != 'bundle' or not authored.is_relative_to(cache.resolve()):
        return path, line
    path = authored
    if not line:
        if kind == 'alias':
            return None, None
        # Zsh supplies a filename without a line. Require a unique authored
        # declaration before mapping the generated location back to its input.
        exact = re.escape(name)
        definition = re.compile(r'^\s*(?:function\s+' + exact + r'(?=[\s({]|$)|' + exact + r'\s*\(\s*\))')
        with path.open(encoding='utf-8') as stream:
            for number, text in enumerate(stream, 1):
                if definition.match(text):
                    if line is not None:
                        return None, None
                    line = number
    from .changes import source_location
    filename, line = source_location(str(path), line, {})
    source = Path(filename)
    if source == path or not source.is_absolute() or not source.is_file() or not source.resolve().is_relative_to(root):
        return None, None
    return source, line


def warning(message):
    ui = Presentation(sys.stderr)
    ui.emit(ui.paint('Warning', '93') + '  ' + ui.clean(message))
    return 1


def open_text(path):
    """Validate a regular text file in bounded chunks and rewind for the viewer."""
    if not path.is_file():
        raise ValueError('No regular source file at ' + str(path))
    flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0)
    stream = os.fdopen(os.open(path, flags), 'rb')
    try:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('No regular source file at ' + str(path))
        prefix = stream.peek(4)[:4]
        if prefix.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
            encoding = 'utf-32'
        elif prefix.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            encoding = 'utf-16'
        else:
            encoding = 'utf-8-sig'
        decoder = codecs.getincrementaldecoder(encoding)()
        try:
            for chunk in iter(lambda: stream.read(64 * 1024), b''):
                if re.search(r'[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f]', decoder.decode(chunk)):
                    raise ValueError('Binary or non-text source: ' + str(path))
            decoder.decode(b'', final=True)
        except UnicodeError:
            raise ValueError('Binary or non-text source: ' + str(path)) from None
        stream.seek(0)
        return stream
    except BaseException:
        stream.close()
        raise


def run_tool(argv, *, stdin=None):
    # An editor can launch another shell. Caller metadata belongs to this lookup.
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(('DOTS_DEBUG_FUNCTION_', 'DOTS_DEBUG_ALIAS_'))}
    return subprocess.run(argv, stdin=stdin, env=env).returncode


def show_source(stream, filename, target=None, lookup_name=None):
    ui = Presentation()
    # Preserve the encoding, final newline and contents in scripts and pipes.
    viewers = ('bat', 'batcat', 'cat') if sys.stdout.isatty() else ('cat',)
    for name in viewers:
        if lookup_name and os.path.normcase(name) == os.path.normcase(lookup_name):
            continue
        try:
            executable = require(name)
        except ToolExit:
            continue
        if target and target.is_absolute() and target.is_file() and os.path.samefile(executable, target):
            continue
        options = [] if name == 'cat' else [
            '--style=plain', '--paging=never', '--color=' + ('always' if ui.color else 'never'),
            '--file-name=' + filename, '--', '-']
        return run_tool([executable, *options], stdin=stream)
    shutil.copyfileobj(stream, sys.stdout.buffer)
    return 0


def edit_source(path, line):
    if not os.access(path, os.W_OK) or not path.stat().st_mode & 0o222:
        return warning('Source file is read-only: ' + str(path))
    editor = os.environ.get('VISUAL') or os.environ.get('EDITOR') or next(
        (name for name in ('nvim', 'vim', 'nano', 'notepad') if shutil.which(name)), None)
    if not editor:
        return warning('Set VISUAL or EDITOR to open ' + str(path))
    args = words(editor)
    executable = require(args[0])
    if os.path.samefile(executable, path):
        return warning('The configured editor is the selected source file: ' + str(path))
    if line and Path(executable).stem.casefold() in ('vi', 'vim', 'nvim', 'gvim', 'nano'):
        args += ['+' + str(line), '--']
    return run_tool([executable, *args[1:], str(path)])


def list_command(root, name, alias, function, origin):
    view = CompactView()
    if alias:
        source, line = definition_file(root, name, 'alias')
        row = view.paint(view.ui.clean(name), 'bright_green') + ' (shell alias)'
        if source:
            location = display_path(source, view.prefix) + (f':{line}' if line else '')
            row += '  ' + view.paint(location, 'blue')
        view.ui.emit(row)
    if function:
        source, _ = definition_file(root, name, 'function')
        if source:
            view.occurrence(source, not alias)
        else:
            label = 'session-only function'
            if origin == 'embedded':
                label = 'embedded Fish function'
            elif os.environ.get('DOTS_DEBUG_FUNCTION_FILE'):
                label = 'function with unavailable source file'
            view.ui.emit(view.paint(view.ui.clean(name), 'foreground' if alias else 'bright_green') +
                         ' (' + label + ')')
    found = alias or function
    for directory, path in command_rows(name):
        if path is None:
            view.directory(directory, dim=True)
        else:
            view.occurrence(path, not found)
            found = True
    return 0 if found else warning('Command not found: ' + name)


def shell_command(root, mode, name):
    alias = os.environ.get('DOTS_DEBUG_ALIAS_NAME') == name
    function = os.environ.get('DOTS_DEBUG_FUNCTION_NAME') == name
    try:
        origin = os.environ.get('DOTS_DEBUG_FUNCTION_AUTOLOAD', '') if function else ''
        if origin in ('candidate', 'embedded') and (mode == 'all' or not alias):
            if mode == 'edit':
                return warning('The active source file is unverified for Fish autoload candidate ' + name)
            ui = Presentation(sys.stderr)
            ui.emit(ui.paint('Note', '94') + '  Fish autoload candidate for ' + ui.clean(name) + ' (active definition unverified)')
        if mode == 'all':
            return list_command(root, name, alias, function, origin)
        line = None
        if alias or function:
            kind = 'alias' if alias else 'function'
            prefix = 'DOTS_DEBUG_' + kind.upper() + '_'
            if mode == 'source' and os.environ.get(prefix + 'STDIN') == '1':
                shell = os.environ.get(prefix + 'SHELL', '')
                suffix = {'powershell': 'ps1', 'xonsh': 'xsh'}.get(shell, shell)
                filename = os.environ.get(prefix + 'FILE')
                target = Path(filename) if filename else None
                return show_source(sys.stdin.buffer, name + ('.' + suffix if suffix else ''), target, name)
            source, line = definition_file(root, name, kind)
            if not source:
                return warning(f'No source file is available for {kind} {name}')
            if mode == 'source' and not (kind == 'function' and origin == '1' and source.name == name):
                return warning(f'The active definition is unavailable for {kind} {name}')
        else:
            source = next((path for _, path in command_rows(name) if path is not None), None)
            if source is None:
                return warning('Command not found: ' + name)
        source = source.resolve(strict=True)
        with open_text(source) as stream:
            if mode == 'source':
                return show_source(stream, str(source), source)
        return edit_source(source, line)
    except (OSError, ValueError, ToolExit) as error:
        return warning(str(error))
