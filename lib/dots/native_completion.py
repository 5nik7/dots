"""Private native-shell bridge to the shared completion grammar; never run shells."""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import sys

LIB = Path(__file__).resolve().parent
sys.path.insert(0, str(LIB))

# These are entry-point identities, not another option/subcommand grammar.
# Every route delegates to its existing shared provider below.
STANDALONE = {
    'termux-title': ('termux', 'title'),
    'dots': (), 'theme': ('theme',), 'anodize': ('anodize',), 'patina': ('anodize', 'patina'),
    'blastoff': ('blastoff',), 'pkgs': ('pkgs',),
    'todo': ('__todo_standalone',), 'fonts': ('fonts',), 'nf': ('fonts', 'icons'),
    'bak': ('bak',), 'dots-bak': ('bak',), 'wttr': ('wttr',),
    'dots-debug-command': ('debug', 'command'), 'dots-debug-path': ('debug', 'path'),
    'whch': ('debug', 'command'), 'pth': ('debug', 'path', '--short'),
    'cpy': None, 'pst': None,
}
IDENTITY = re.compile(r'[a-z][a-z0-9_]*(?:-[a-z0-9_]+)*\Z')


def command_names():
    from utility_commands import NAMES
    names = [*STANDALONE, *NAMES]
    if os.name == 'nt':
        names = [name.casefold() for name in names]
    return [name + suffix for name in names for suffix in ('', '.ps1')]


def environment(root, env=None):
    from native_environment import document
    from shell.runtime import paths, settings
    from platform_info import detect
    from profiles import resolve
    env = os.environ if env is None else env
    profile = resolve(root, detect(env=env))
    result = document(root, env, profile)
    result['shell_paths'] = paths(root, env)
    values, origins, config = settings(root, env, selected=profile, shell_paths=result['shell_paths'])
    result['settings'] = dict(values=values, origins=origins, path=config)
    exports = result['exports']
    if exports['DOTS_PLATFORM'] != 'windows' and env.get('HOME'):
        manuals = Path(env['HOME']) / '.local/share/man'
        search = exports.get('MANPATH', env.get('MANPATH', ''))
        if manuals.is_dir() and str(manuals) not in search.split(':'):
            exports['MANPATH'] = f'{manuals}:{search}'
    result['shell_paths']['profile_shells'] = [str(Path(row['root'])/'shells') for row in profile['layers']]
    result['completion_commands'] = command_names()
    if exports['DOTS_PLATFORM'] == 'termux':
        result['completion_commands'].append('akg')
    return result


def theme_aliases(state):
    directory = Path(state) / 'themes/commands/current'
    mapping = directory / 'map.tsv'
    names = directory / 'names'
    path = mapping if mapping.is_file() else names
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 1024 * 1024:
        return {}
    result = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        pair = line.split('\t') if path == mapping else [line, line]
        if len(pair) == 2 and all(IDENTITY.fullmatch(value) for value in pair):
            result[pair[0]] = pair[1]
    return result


def path_candidates(kind, lead, current):
    """Expand trusted file/directory records without globbing or evaluation."""
    if lead and not current.startswith(lead):
        return []
    token = current[len(lead):]
    prefix, leaf = os.path.split(token)
    if prefix:
        prefix += os.sep if not prefix.endswith(os.sep) else ''
    directory = Path(os.path.expanduser(prefix or '.'))
    result = []
    try:
        with os.scandir(directory) as entries:
            for index, entry in enumerate(entries):
                if index >= 4096:
                    break
                if not entry.name.startswith(leaf) or (entry.name.startswith('.') and not leaf.startswith('.')):
                    continue
                if any(ord(c) < 32 or 127 <= ord(c) < 160 for c in entry.name):
                    continue
                is_dir = entry.is_dir()
                if kind == 'directory' and not is_dir:
                    continue
                result.append(dict(value=lead + prefix + entry.name + (os.sep if is_dir else ''),
                                   description='Directory' if is_dir else 'File'))
    except OSError:
        pass
    return sorted(result, key=lambda row: row['value'])


def complete(root, shell, words):
    if shell not in ('nu', 'xonsh', 'powershell') or len(words) < 2:
        return None
    name = re.split(r'[/\\]', words[0])[-1]
    if name == 'akg':
        from akg_completion import complete as provider
        from platform_info import detect
        if detect()['platform'] != 'termux':
            return None
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            provider(words[1:])
        return candidate_records((row.split('\t', 2) for row in output.getvalue().splitlines()), words[-1])
    if os.name == 'nt':
        name = name.casefold()
    name = name.removesuffix('.ps1')
    operands = words[1:]
    if name == 'path' and shell in ('xonsh', 'powershell'):
        name = 'pth'
    from utility_commands import NAMES, complete as utility_complete
    utility = next((item for item in NAMES
                    if (item.casefold() if os.name == 'nt' else item) == name), None)
    if utility:
        return candidate_records(utility_complete(utility, operands, root=root), operands[-1])
    if name in ('cpy', 'pst'):
        from clipboard import HELP_OPTIONS
        if '--' in operands[:-1]:
            return []
        return [dict(value=flag, description='Show help') for flag in HELP_OPTIONS if flag.startswith(operands[-1])]
    route = STANDALONE.get(name)
    if name not in STANDALONE:
        from shell.runtime import paths
        target = theme_aliases(paths(root)['state']).get(name)
        if target is None:
            return None
        route = ('theme', target)
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        if name == 'whch':
            from debug.completion import complete as provider
            provider(root, 'whch', operands)
        elif route == ('bak',):
            from bak_completion import complete as provider
            provider(operands, shell=shell)
        else:
            from cli import complete as provider
            from command_metadata import roots
            provider(root, roots(root), [*route, *operands])
    records = []
    for line in output.getvalue().splitlines():
        fields = line.split('\t', 2)
        if len(fields) < 2:
            continue
        records.append((fields[0], fields[1], fields[2] if len(fields) > 2 else ''))
    return candidate_records(records, operands[-1])


def candidate_records(records, current):
    result = []
    for kind, value, description in records:
        if kind == 'candidate':
            result.append(dict(value=value, description=description))
        elif kind in ('file', 'directory'):
            result.extend(path_candidates(kind, value, current))
    return list({row['value']: row for row in result}.values())


def mark_editor_quoting(words, rows):
    """Keep candidate values literal until the interactive shell inserts them."""
    if not rows or len(words) < 2:
        return
    command = re.split(r'[/\\]', words[0])[-1]
    if os.name == 'nt':
        command = command.casefold()
    command = command.removesuffix('.ps1')
    index = 0
    if command == 'dots':
        index = 1
        while index < len(words) - 1:
            word = words[index]
            if word == '--command-dir':
                index += 2
            elif word.startswith(('--color=', '--icons=')) or word in ('--raw', '-r'):
                index += 1
            else:
                break
        command = words[index] if index < len(words) - 1 else ''
    if command in ('akg', 'www', 'wttr') or (command == 'wiki' and words[index+1:index+2] == ['show']):
        bare_word = r'[A-Za-z0-9_./:%=+-]+'
    elif command in ('whch', 'dots-debug-command') or (command == 'debug' and words[index+1:index+2] == ['command']):
        bare_word = r'[A-Za-z0-9_./-]+'
    else:
        return
    for row in rows:
        if not re.fullmatch(bare_word, row['value']):
            row['quote'] = True


def main(args=None):
    args = list(sys.argv[1:] if args is None else args)
    root = Path(os.environ.get('DOTS') or LIB.parents[1]).resolve()
    if args in (['--environment'], ['--nu-startup']):
        result = environment(root)
        if args == ['--nu-startup']:
            directories = [Path(path) for path in result['shell_paths']['profile_shells']]
            early = [p/'init.nu' for p in directories if (p/'init.nu').is_file()]
            late = [p/'local.nu' for p in directories if (p/'local.nu').is_file()]
            locals_ = [p/'nushell/local.nu' for p in directories if (p/'nushell/local.nu').is_file()]
            aliases = []
            settings = result['settings']['values']
            if settings['DOTS_INIT_ALIASES'] == '1':
                names = ['aliases.nu']
                if settings['DOTS_INIT_COMMANDS'] == '1':
                    names.append('link.nu')
                aliases = [root/'lib/dots/shell'/name for name in names]
            shared = root/'shells/nushell'
            result['startup_sources'] = list(map(str, [shared/'environment.nu', *aliases, *early, shared/'interactive.nu', *locals_, *late]))
    elif len(args) >= 4 and args[0] in ('--complete', '--complete-editor'):
        result = complete(root, args[1], args[2:])
        if args[0] == '--complete-editor':
            mark_editor_quoting(args[2:], result)
    else:
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError):
        raise SystemExit(1)
