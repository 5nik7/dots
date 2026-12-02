"""On-demand literal completions for compact PATH and source inspection."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from command_metadata import read
from completion_records import candidate_record, requested


def command_names(prefix):
    """Complete shell bindings before PATH executables, using names alone."""
    from debug.compact import command_extensions, path_directories

    folded_prefix = os.path.normcase(prefix)
    def matches(name):
        return bool(name) and name.isprintable() and os.path.normcase(name).startswith(folded_prefix)

    names = {}
    for key, description in (('_DOTS_DEBUG_ALIAS_NAMES', 'Shell alias'),
                             ('_DOTS_DEBUG_FUNCTION_NAMES', 'Shell function')):
        for name in os.environ.get(key, '').split('\n'):
            if matches(name):
                names.setdefault(os.path.normcase(name), (name, description))
    extensions = set(command_extensions()) if os.name == 'nt' else set()
    for directory in dict.fromkeys(path_directories()):
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    key = os.path.normcase(entry.name)
                    if key in names or not matches(entry.name):
                        continue
                    if os.name == 'nt' and Path(entry.name).suffix.casefold() not in extensions:
                        continue
                    try:
                        if entry.is_file() and (os.name == 'nt' or os.access(entry.path, os.X_OK)):
                            names[key] = (entry.name, 'PATH executable')
                    except OSError:
                        continue
        except OSError:
            continue
    return sorted(names.values())


def complete(root, action, words, *, display_types=False):
    current = words[-1]
    previous = words[:-1]
    literal = '--' in previous
    if literal and previous[-1] != '--':
        return
    before = previous[:-1] if literal else previous

    def emit(name, description, role):
        print('\t'.join(candidate_record(name, description, role, display_types=display_types)))

    if action == 'path':
        from debug.compact import display_path, path_directories, termux_prefix
        if any(word not in ('-s', '--short') for word in before):
            return
        if not literal and current.startswith('-'):
            for flag in ('--help', '-h'):
                if flag.startswith(current):
                    emit(flag, 'Show help', 'option')
            return
        prefix = termux_prefix()
        paths = dict.fromkeys(display_path(path, prefix) for path in path_directories())
        for path in paths:
            if path.startswith(current) and path.isprintable():
                emit(path, 'PATH directory', 'value')
        return

    flags = {flag: description for long, short, _, description in read(root/'bin/dots-debug-command')['option']
             for flag in (long, short) if flag}
    modes = set(flags) - {'--json'}
    shortcut = action == 'whch'
    if any(word not in flags for word in before):
        return
    enabled = any(word in modes for word in before) or shortcut
    if not literal and (not current or current.startswith('-')):
        for flag, description in {**flags, '--help': 'Show help', '-h': 'Show help'}.items():
            if (flag == '--json' and (enabled or before)
                    or flag in modes and before):
                continue
            if flag.startswith(current):
                emit(flag, description, 'option')
    if enabled and '--json' not in before and (literal or not current.startswith('-')):
        for name, description in command_names(current):
            emit(name, description, 'command')


if __name__ == '__main__':
    complete(Path(__file__).resolve().parents[3], sys.argv[1], sys.argv[2:], display_types=requested())
