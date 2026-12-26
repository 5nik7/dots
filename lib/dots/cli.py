#!/usr/bin/env python3
"""Native front end for shared Dots controllers and static command metadata."""
import json
import base64
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

LIB = Path(__file__).resolve().parent
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(LIB.parents[1] / 'plugins'))
from command_metadata import BUILTINS, RESERVED, catalog, read, resolve, roots


class UsageError(ValueError):
    """Authored builtin syntax; other diagnostics retain their normal emitter."""


def controller(relative, args):
    path = LIB / relative
    sys.path.insert(0, str(path.parent))
    sys.argv = [str(path), *args]
    runpy.run_path(str(path), run_name='__main__')
    return 0


def anodize_options(values):
    from anodize.logo import configure_options, render
    try:
        return configure_options(values)
    except ValueError as error:
        from files.catalog import Presentation
        render(Presentation(sys.stderr))
        print('dots: ' + str(error), file=sys.stderr)
        raise SystemExit(2) from None


def help_view(directories, words):
    if words[:1] in (['anodize'], ['patina']):
        words = [words[0], *anodize_options(words[1:])]
    if words[:2] == ['git', 'submodule']:
        stem, path, _ = resolve(directories, words)
        if stem == 'git-submodule' and path.parent.resolve() == (LIB.parents[1] / 'bin').resolve():
            return controller('git/submodule.py', ['--help-context', *words[2:]])
    sys.path.insert(0, str(LIB / 'files'))
    from help_presentation import HelpPresentation
    ui = HelpPresentation(detail_indent=2 if words[:1] == ['todo'] else 4)
    stem = '-'.join(words)
    rows = catalog(directories)
    metadata = read(LIB / 'metadata' / (stem + '.meta')) if stem in BUILTINS else rows.get(stem)
    if words[:1] in (['anodize'], ['patina']):
        from anodize.logo import render
        render(ui, full=True)
    if not words:
        from usage_logo import render
        render(ui, LIB.parents[1])
    commands = tuple(name.replace('-', ' ') for name in rows) + tuple(BUILTINS)
    context = dict(prog='dots', route=tuple(words), commands=commands)
    if not stem:
        if ui.help_styles.tagline:
            ui.help_text(ui.help_styles.tagline, kind='tagline')
            ui.emit()
        ui.heading('Usage')
        ui.help_text('dots [OPTIONS] COMMAND [ARGS...]', kind='syntax', indent=2, **context)
        ui.emit()
        ui.heading('Commands')
    else:
        if words[0] == 'git' and (ui.human or os.environ.get('DOTS_MENU_CAPTURE') == '1'):
            ui.emit()
        ui.help_text('dots ' + ' '.join(words), kind='syntax', **context)
    if metadata:
        ui.help_text(metadata['summary'], indent=2, **context)
        ui.help_row('Usage', 'dots ' + ' '.join(words) + ' ' + metadata['usage'], kind='heading', value_kind='syntax', **context)
        for long, short, _, description in metadata['option']:
            ui.help_row(', '.join(x for x in (long, short) if x), description, kind='option', **context)
        for example in metadata['example']:
            ui.help_text(example, kind='example', indent=2, **context)
    children = [(name, row) for name, row in sorted(rows.items())
                if not row['hidden'] and (not stem or name.startswith(stem + '-'))]
    if not words:
        for name in BUILTINS:
            ui.help_row(name, read(LIB / 'metadata' / (name + '.meta'))['summary'], kind='command', **context)
        # Project visible routes only for root help; retain the full catalog.
        groups = dict.fromkeys(name.split('-')[0] for name, _ in children)
        children = [(name, rows[name] if name in rows and not rows[name]['hidden']
                     else {'summary': 'Command group'}) for name in groups]
    for name, row in children:
        ui.help_row(name.replace('-', ' '), row['summary'], kind='command', **context)
    if not words:
        ui.emit()
        ui.heading('Global options (before the command)')
        # Read the same bounded, literal metadata table as the Bash frontend.
        source = (LIB / 'catalog.bash').read_text(encoding='utf-8')
        table = re.search(r'^DOTS_GLOBAL_OPTIONS=\(\n(.*?)^\)', source, re.M | re.S)
        if not table:
            raise ValueError('missing static global option metadata')
        for line in table[1].splitlines():
            item = re.fullmatch(r"\s*'([^'\n]+)'\s*", line)
            if not item or len(item[1].split('|')) != 4:
                raise ValueError('invalid static global option metadata')
            long, short, kind, description = item[1].split('|')
            if kind == 'directory': long += ' DIRECTORY'
            elif kind.startswith('choice:'): long += '=auto|always|never'
            ui.help_row(', '.join(x for x in (short, long) if x), description, kind='option', **context)
        ui.emit()
        ui.help_text('Use dots help COMMAND for details; dots commands for all commands.', **context)
    if stem and not metadata and not children and words[:1] == ['theme'] and len(words) == 2:
        return controller('themes/theme_cli.py', [words[1], '--help'])
    if stem and not metadata and not children:
        raise ValueError('unknown command: ' + ' '.join(words))
    return 0


def complete(root, directories, words, *, display_types=False):
    """Private completion records: candidate, file, directory. No shell evaluation."""
    current = words[-1] if words else ''
    previous = words[:-1]
    # Prefix presentation switches do not change the route being completed.
    while previous:
        if previous[0].startswith(('--color=', '--icons=')) or previous[0] in ('--raw', '-r'):
            previous = previous[1:]
        elif len(previous) > 1 and previous[0] == '--command-dir':
            extra = Path(previous[1])
            if extra.is_absolute() and extra.is_dir(): directories = [*directories, extra]
            previous = previous[2:]
        else: break
    if previous[:1] == ['wttr']:
        from wttr.metadata import config_route
        operands = previous[1:]
        while operands and operands[0].partition('=')[0] in ('--color', '--icons'):
            operands = operands[1 if '=' in operands[0] else 2:]
        if config_route(operands):
            from wttr.config_complete import complete as weather_complete
            weather_complete(root, [*operands, current], display_types=display_types)
            return 0
    if previous[:1] in (['todo'], ['__todo_standalone']):
        from todo_completion import complete as todo_complete
        todo_complete([*previous[1:], current], standalone=previous[0] == '__todo_standalone',
                      display_types=display_types)
        return 0
    if previous[:1] == ['www']:
        from www_completion import complete as www_complete
        www_complete(root, [*previous[1:], current], display_types=display_types)
        return 0
    if previous[:1] == ['bak']:
        from bak_completion import complete as bak_complete
        bak_complete([*previous[1:], current], display_types=display_types)
        return 0
    if previous[:1] == ['cleanup']:
        from cleanup_commands import complete as cleanup_complete
        cleanup_complete([*previous[1:], current], display_types=display_types)
        return 0
    if previous[:1] == ['clipboard']:
        from clipboard_commands import complete as clipboard_complete
        clipboard_complete([*previous[1:], current], display_types=display_types)
        return 0
    if previous[:1] == ['fonts']:
        from fonts.completion import complete as fonts_complete
        fonts_complete([*previous[1:], current], display_types=display_types)
        return 0
    if previous[:2] == ['git', 'it']:
        from bundled_apps import complete as bundled_complete
        return bundled_complete(root, ['git-it', *previous[2:], current], display_types=display_types)
    if previous[:1] in (['blastoff'], ['pkgs']):
        from bundled_apps import complete as bundled_complete
        return bundled_complete(root, [*previous, current], display_types=display_types)
    if previous[:1] == ['anodize']:
        index = 1
        while index < len(previous):
            flag = previous[index].split('=')[0]
            if flag == '--interactive':
                index += 1
                continue
            if flag not in ('--logo', '--logo-layout'): break
            count = 1 if '=' in previous[index] else 2
            if index + count > len(previous): break
            index += count
        previous = [previous[0], *previous[index:]]
    if previous == ['--command-dir']:
        print('directory\t\t'); return 0
    help_context = previous[:1] == ['help']
    if help_context: previous = previous[1:]
    if previous[:2] == ['git', 'submodule']:
        stem, path, _ = resolve(directories, previous)
        if stem == 'git-submodule' and path.parent.resolve() == (LIB.parents[1] / 'bin').resolve():
            mode = '--complete-typed' if display_types else '--complete'
            return controller('git/submodule.py', ['--frontend=native', mode, *previous[2:], current])
    stem, path, consumed = resolve(directories, previous)
    if not help_context and path in (root/'bin/dots-debug-command', root/'bin/dots-debug-path'):
        arguments = previous[consumed:]
        before = arguments[:arguments.index('--')] if '--' in arguments else arguments
        if stem == 'debug-command' or any(word in ('-s', '--short') for word in before):
            from debug.completion import complete as debug_complete
            debug_complete(root, stem.removeprefix('debug-'), [*arguments, current], display_types=display_types)
            return 0
    rows = catalog(directories)
    metadata = read(path.with_suffix('.meta') if path.suffix == '.exe' else path) if path else None
    if previous and previous[0] in BUILTINS:
        metadata = read(LIB / 'metadata' / (previous[0] + '.meta'))
        consumed = 1
    suggestions = []
    command_values = set()
    def emit():
        seen = set()
        for kind, value, description in suggestions:
            if (kind, value) in seen:
                continue
            seen.add((kind, value))
            row = [kind, value, description]
            if display_types and kind == 'candidate':
                row.append('command' if value in command_values else 'option' if value.startswith('-') else 'value')
            print('\t'.join(row))
    positionals, option_values = [], {}
    def add(value, desc=''):
        if value.startswith(current) and not any(c in value + desc for c in '\t\r\n'):
            suggestions.append(('candidate', value, desc))
    def values(kind):
        if kind.startswith(('choice:', 'list:')):
            prefix = current.rpartition(',')[0] + ',' if kind.startswith('list:') and ',' in current else ''
            for value in kind.partition(':')[2].split(','): add(prefix + value)
        elif kind in ('file', 'directory'):
            suggestions.append((kind, '', ''))
        elif kind in ('wiki-page','wiki-section'):
            from wiki import Reader, manifest
            pages=manifest(Reader(root))['pages']
            for value in dict.fromkeys(row['id' if kind=='wiki-page' else 'section'] for row in pages): add(value)
        elif kind == 'wiki-heading' and positionals:
            from wiki import heading_candidates
            try:
                for value, description in heading_candidates(root, positionals[0], '--source' in option_values):
                    add(value, description)
            except (OSError, ValueError):
                pass
        elif kind in ('file-resource', 'file-repository', 'file-resource-or-path', 'file-app', 'file-category'):
            if kind == 'file-resource-or-path':
                paths = int(any(flag in option_values for flag in ('-s','--source'))) + int(any(flag in option_values for flag in ('-t','--target')))
                if paths or not positionals or not re.fullmatch(r'[a-z][a-z0-9_-]*:[a-z][a-z0-9_-]*', positionals[0]):
                    if paths + len(positionals) < 2:
                        suggestions.append(('file', '', ''))
                    if paths or positionals:
                        return
            sys.path.insert(0, str(LIB / 'files'))
            from catalog import completion_ids
            for value in completion_ids(root, kind, option_values.get('--platform'),
                                        '--all-platforms' in option_values or stem == 'files-sources',
                                        option_values.get('--repo')):
                add(value)
        elif kind == 'git-submodule':
            base = option_values.get('--directory') or option_values.get('-C') or root
            result = subprocess.run([sys.executable, '-B', str(LIB / 'git/inspection.py'), '_complete', '-C', str(base)],
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            if result.returncode == 0:
                for value in result.stdout.splitlines(): add(value)
        elif kind in ('profile-id','profile-import','profile-name','profile-local'):
            if kind=='profile-import':add('defaults')
            from profiles import candidates
            for identity in candidates(root, kind): add(identity)
        elif kind in ('config-key','config-value'):
            from config_completion import key_candidates,value_candidates
            choices=(key_candidates(root,current,option_values.get('--profile')) if kind=='config-key' else
                     value_candidates(root,positionals[0] if positionals else '',current,option_values.get('--profile')))
            for value,description in choices:
                if not any(c in value+description for c in '\t\r\n'):suggestions.append(('candidate',value,description))
        elif kind in ('config-list-filter', 'config-list-app'):
            from config_completion import list_candidates
            for value, description in list_candidates(root, kind, current, positionals,
                    app=option_values.get('--app'), profile=option_values.get('--profile'),
                    defaults='--defaults' in option_values):
                add(value, description)
        elif kind == 'dots-setting':
            from environment import inspect
            for key in inspect(root)['values']: add(key)
        elif kind in ('anodize-theme', 'anodize-user-theme'):
            from file_platform import config_root
            base = Path(os.environ.get('DOTHEMES') or os.environ.get('THEMES') or root / 'themes')
            if kind == 'anodize-user-theme': base = config_root() / 'dots/themes'
            for item in sorted(set([*base.glob('*/anodize.json'), *(config_root() / 'dots/themes').glob('*/anodize.json')])):
                if not item.is_symlink(): add(item.parent.name)
        elif kind in ('theme-file', 'theme-app'):
            sys.path.insert(0, str(LIB / 'themes'))
            import inspection
            if kind == 'theme-file':
                names = [r['id'] for r in inspection.Inspection().inventory(connections=False)['artifacts']]
            else:
                names = {r[0] for r in inspection.registry()} | {'claude-code', 'codex', 'pi', 'termux', 'managed'}
                names.update(a for values in inspection.CONSUMERS.values() for a, _, _ in values)
            for name in sorted(names):
                if not any(ord(c) < 32 or ord(c) == 127 for c in name): add(name)
        elif kind == 'theme-plugin':
            sys.path.insert(0, str(LIB / 'themes'))
            import plugins
            _, config, _ = plugins.roots()
            _, selected = plugins.selection(config)
            for row in plugins.discover(config, selected['enabled']): add(row['name'])
        elif kind in ('theme', 'theme-id', 'flavor', 'palette-color', 'color-format', 'theme-color', 'file-color-key'):
            sys.path.insert(0, str(LIB / 'themes'))
            from palette_native import Themes, FORMATS, styles
            themes = Themes()
            if kind == 'theme':
                for value in themes.families(): add(value)
            elif kind == 'theme-id':
                for value in themes.ids(): add(value)
            elif kind == 'color-format':
                for value in FORMATS: add(value)
            elif kind == 'flavor':
                for value in themes.families().get(positionals[0] if positionals else '', {}): add(value)
            elif kind == 'palette-color':
                family = positionals[0] if positionals else themes.current()
                flavor = option_values.get('--flavor') or (positionals[1] if len(positionals) > 1 else None)
                for value in themes.load(themes.pick(family, flavor))['palette']: add(value)
            elif kind == 'theme-color':
                palette = themes.load(option_values.get('--theme') or themes.current(), native_only='--native' in option_values)
                for value in palette['palette']: add(value)
                if '--native' not in option_values:
                    for value in (*palette['colors'], 'mode'): add(value)
            else:
                # The existing read-only completer owns rule-group semantics.
                import contextlib, io
                output = io.StringIO()
                with contextlib.redirect_stdout(output): styles().main(['_complete', *positionals])
                for value in output.getvalue().splitlines(): add(value)
    if not previous and current.startswith(('--color=', '--icons=')):
        flag = current.split('=')[0]
        for mode in ('auto', 'always', 'never', *(['none'] if flag == '--color' else [])): add(flag + '=' + mode)
    if not previous:
        command_values.update(BUILTINS)
        for name in BUILTINS: add(name)
        for flag in ('--help', '--dir', '--raw', '--color=', '--icons=', '--command-dir'): add(flag)
    prefix = '-'.join(previous) + '-' if previous else ''
    children = {}
    for name, row in rows.items():
        if name.startswith(prefix) and not row['hidden']:
            child, separator, _ = name[len(prefix):].partition('-')
            if separator:
                children.setdefault(child, f'Browse {child} commands')
            else:
                children[child] = row['summary']
    for child, description in children.items():
        command_values.add(child)
        add(child, description)
    if previous and previous[0] == 'theme' and stem == 'theme':
        sys.path.insert(0, str(LIB / 'themes'))
        from palette_native import Themes, FORMATS
        themes = Themes()
        families = themes.families()
        if len(previous) == 1:
            for name in families: add(name, 'Theme palette')
        elif previous[1] in families or previous[1] in themes.ids():
            name = previous[1]
            if len(previous) == 2 and current and name in families and any(
                    f.startswith(current) for f in families[name]):
                for value in families[name]: add(value)
                emit()
                return 0
            palette = themes.load(themes.pick(name), native_only=True)
            family_name, flavor = palette['theme'], palette['flavor']
            if name in families: flavor = None
            prior, color, action, fmt = '', None, None, None
            output = any(flag in previous for flag in ('--array','-a','--raw','-r'))
            for token in previous[2:]:
                if prior in ('--flavor', '-f'): flavor, prior = token, ''; continue
                if prior in ('--color', '-c'): color, prior = token, ''; continue
                if prior in ('--format','-F'): fmt, prior = token, ''; continue
                if prior: prior = ''; continue
                if token.startswith('--flavor='): flavor = token.partition('=')[2]; continue
                if token.startswith('--format='): fmt = token.partition('=')[2]; continue
                if token in ('--flavor','-f','--color','-c','--format','-F','--completion','completion'): prior = token
                elif token in ('set','init','--init'): action = token
                elif token in families.get(family_name, {}): flavor = token
                elif token not in ('show','color','--raw','-r','--array','-a','--all') and not token.startswith('-'):
                    if color: fmt = token
                    else: color = token
            if prior in ('--completion', 'completion'):
                for value in ('bash','zsh','fish','powershell'): add(value)
            elif '--syntax' in previous or '--styles' in previous:
                for value in families.get(family_name, {}): add(value)
                if not prior: add('--all')
            elif prior in ('--format','-F'):
                for value in FORMATS: add(value)
            elif color:
                if not fmt:
                    for value in (*FORMATS, '--format','-F'): add(value)
                if not output:
                    for value in ('--raw','--array','-a','-r'): add(value)
            elif action == 'set':
                for value in ('--dry-run','--background','--verbose','-v','--help'): add(value)
            elif not action:
                if prior in ('--flavor','-f') or (not prior and not flavor):
                    for value in families.get(family_name, {}): add(value)
                if not prior:
                    for value in ('show','color','--color=auto','--color=always','--color=never','--color=none','--all','--flavor','--color','--completion','-f','-c'): add(value)
                    if not output:
                        for value in ('--raw','--array','-r','-a'): add(value)
                    if not fmt:
                        for value in ('--format','-F'): add(value)
                    if '--native' not in previous:
                        add('--native')
                        if not output and not fmt:
                            for value in ('--styles','--syntax'): add(value)
                            if '--all' not in previous:
                                for value in ('set','init'): add(value)
                if prior not in ('--flavor', '-f'):
                    identity = themes.pick(family_name, flavor)
                    try: palette = themes.load(identity, native_only='--native' in previous)
                    except ValueError: palette = themes.load(identity, native_only=True)
                    for value in palette['palette']: add(value)
                    if '--native' not in previous:
                        for value in palette['colors']: add(value)
            emit()
            return 0
    if metadata and not help_context:
        options = {flag: (kind, desc) for long, short, kind, desc in metadata['option'] for flag in (long, short) if flag}
        args = previous[consumed:]
        waiting = None
        waiting_option = None
        position = 1
        literal = False
        for arg in args:
            if waiting_option == '--layout' and waiting == 'choice:unified' and arg.startswith('-'):
                waiting = None
            if waiting:
                option_values[waiting_option] = arg
                waiting = None
            elif not literal and arg == '--':
                literal = True
            elif not literal and arg.split('=')[0] in options:
                kind = options[arg.split('=')[0]][0]
                option_values[arg.split('=')[0]] = arg.split('=', 1)[1] if '=' in arg else True
                if '=' not in arg and kind != 'flag': waiting, waiting_option = kind, arg
            elif literal or not arg.startswith('-'):
                position += 1
                positionals.append(arg)
        if waiting_option == '--layout' and waiting == 'choice:unified' and current.startswith('-'):
            waiting = None
        if waiting:
            values(waiting)
        elif '=' in current and current.split('=')[0] in options:
            flag, value = current.split('=', 1)
            current = value
            values(options[flag][0])
            suggestions = [(kind, flag + '=' + value, desc) for kind, value, desc in suggestions]
        elif not literal and (current.startswith('-') or
                              (not current and not children and not metadata['argument'] and options)):
            for flag, (_, desc) in options.items(): add(flag, desc)
            add('--help', 'Show help')
        else:
            for pos, kind, _ in metadata['argument']:
                if pos in (str(position), '*'): values(kind)
    emit()
    return 0


def main(argv=None):
    git_options_parsed = os.environ.pop('DOTS_GIT_OPTIONS_PARSED', None)
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(os.environ.get('DOTS') or LIB.parents[1]).resolve()
    extras = []
    raw = False
    while args:
        value = args[0]
        if value in ('--raw', '-r'):
            raw = True
        elif value in ('--dir', '-d'):
            home = str(Path.home())
            print(str(root) if raw else str(root).replace(home, '~', 1) if root.is_relative_to(home) else str(root))
            return 0
        elif value.startswith(('--color=', '--icons=')):
            key, mode = value[2:].split('=', 1)
            if key == 'color' and mode == 'none': mode = 'never'
            if mode not in ('auto', 'always', 'never'): raise ValueError('invalid ' + key + ' mode')
            os.environ['DOTS_' + key.upper()] = mode
        elif value == '--command-dir':
            if len(args) < 2 or not Path(args[1]).is_absolute() or not Path(args[1]).is_dir():
                raise ValueError('--command-dir requires an existing absolute directory')
            extras.append(args.pop(1))
        else:
            break
        args.pop(0)
    directories = roots(root, extras)
    if args[:2] == ['files', 'migrate-apps']:
        args = ['files', 'migrate', 'apps', *args[2:]]
    if not args or args[0] in ('help', '--help', '-h'):
        return help_view(directories, args[1:])
    from environment import settings
    # Recovery must work even after a checkout drops the selected definition.
    preferences = {} if args[:2] == ['profile', 'deactivate'] else settings(root)
    for key in ('DOTS_COLOR', 'DOTS_ICONS', 'DOTS_PROGRESS'):
        if args[0] != 'env' and key in preferences and not os.environ.get(key): os.environ[key] = preferences[key]['value']
    if args[0] == '__complete':
        if args[1:2] == ['--display-types']:
            return complete(root, directories, args[2:], display_types=True)
        return complete(root, directories, args[1:])
    if args[0] in BUILTINS and args[1:] in (['--help'], ['-h']):
        return help_view(directories, args[:1])
    if args[0] == 'commands':
        if args[1:] not in ([], ['--check']): raise UsageError('dots commands [--check]')
        rows = catalog(directories)
        if args[1:]: print('Validated ' + str(len(rows)) + ' external commands')
        else:
            for name, row in sorted(rows.items()):
                if not row['hidden']: print(name.replace('-', ' ') + '\t' + row['summary'])
        return 0
    if args[0] == 'completion':
        if len(args) != 2 or args[1] not in ('bash', 'zsh', 'fish', 'powershell'):
            raise UsageError('dots completion bash|zsh|fish|powershell')
        if args[1] in ('bash', 'zsh'):
            if args[1] == 'zsh': print('#compdef dots')
            print((LIB / 'completion/theme.bash').read_text(), end='')
        print((LIB / 'completion' / args[1]).read_text(), end='')
        return 0
    if args[:2] == ['init', '--bootstrap']:
        from bootstrap_snippet import ENTRIES, snippet
        if len(args) != 3 or args[2] not in ENTRIES:
            raise UsageError('dots init --bootstrap bash|zsh|fish|powershell|nu|xonsh')
        print(snippet(args[2]), end='')
        return 0
    if args[:2] == ['init', '--setup']:
        return controller('files/install.py', ['install', *args[2:]])
    if args[0] == 'init':
        if len(args) != 2 or args[1] not in ('bash', 'zsh', 'fish', 'powershell', 'nu', 'xonsh'):
            raise UsageError('dots init SHELL | --setup [OPTIONS]')
        shell = args[1]
        loader = root / 'lib/dots/shell' / ('init.' + {'powershell':'ps1', 'xonsh':'xsh'}.get(shell, shell))
        if not loader.is_file(): raise ValueError('shell adapter unavailable')
        import shlex
        if shell in ('bash', 'zsh'): print('export DOTS=' + shlex.quote(str(root)) + '\nsource ' + shlex.quote(str(loader)))
        elif shell == 'powershell': print("$env:DOTS = '" + str(root).replace("'", "''") + "'\n. (Join-Path $env:DOTS 'lib/dots/shell/init.ps1')")
        elif shell == 'fish': print('set -gx DOTS ' + shlex.quote(str(root)) + '\nsource ' + shlex.quote(str(loader)))
        elif shell == 'nu': print('$env.DOTS = ' + json.dumps(str(root)) + '\nsource ' + json.dumps(str(loader)))
        else: print('$DOTS = ' + repr(str(root)) + '\nexecx(open(' + repr(str(loader)) + ').read())')
        return 0
    if args[:1] in (['anodize'], ['patina']):
        args = [args[0], *anodize_options(args[1:])]
    stem, path, count = resolve(directories, args)
    if not path:
        return help_view(directories, args)
    if (stem.startswith('git-') and stem != 'git-it' and not stem.startswith('git-it-')
            and git_options_parsed != '1' and path.parent.resolve() == (root/'bin').resolve()
            and any(x.split('=', 1)[0] in ('--color', '--no-color', '--no-progress', '--outermost') for x in args[1:])):
        return controller('git/front.py', ['native', *args[1:]])
    if (stem == 'git-it' or stem.startswith('git-it-')) and path.parent.resolve() == (root/'bin').resolve():
        from bundled_apps import run_git_it
        return run_git_it(root, args[2:], directories)
    if stem.split('-')[0] in ('blastoff', 'pkgs') and path.parent.resolve() == (root / 'bin').resolve():
        from bundled_apps import run
        return run(root, args[0], args[1:])
    if any(a in ('--help', '-h') for a in args[:args.index('--') if '--' in args else len(args)]):
        if stem == 'git-submodule' and path.parent.resolve() == (root / 'bin').resolve():
            return controller('git/submodule.py', args[count:])
        if stem == 'theme' and len(args) > count and not args[count].startswith('-'):
            return controller('themes/theme_cli.py', args[count:])
        return help_view(directories, stem.split('-'))
    rest = args[count:]
    if path.parent.resolve() != (root / 'bin').resolve():
        if stem.split('-')[0] in RESERVED: raise ValueError('reserved command route')
        if path.suffix == '.exe': command = [str(path)]
        elif path.suffix == '.ps1':
            shell = os.environ.get('DOTS_POWERSHELL')
            if not shell: raise ValueError('PowerShell extension requires a native PowerShell adapter')
            # PowerShell 5.1 native -File argv cannot reliably preserve every
            # empty/quoted argument. Transfer inert JSON, then splat natively.
            script = "[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false); "
            script += "$forward = ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:DOTS_EXTENSION_ARGUMENTS))); if ($null -eq $forward) { $forward = @() } else { $forward = [string[]]$forward }; "
            script += "$global:LASTEXITCODE = 0; & $env:DOTS_EXTENSION_PATH @forward; if (-not $?) { if ($LASTEXITCODE) { exit $LASTEXITCODE }; exit 1 }; exit $LASTEXITCODE"
            encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
            env = dict(os.environ, DOTS_EXTENSION_PATH=str(path),
                       DOTS_EXTENSION_ARGUMENTS=base64.b64encode(json.dumps(rest).encode()).decode())
            return subprocess.call([shell, '-NoLogo', '-NoProfile', '-EncodedCommand', encoded], env=env)
        elif os.name != 'nt': command = [str(path)]
        else: raise ValueError('extension has no native Windows entry point: ' + stem)
        return subprocess.call([*command, *rest])
    parts = stem.split('-')
    if stem == 'git-mux': return controller('git/mux.py', rest)
    if parts == ['git'] and rest:
        return controller('git/front.py', ['native', *rest])
    if parts in (['git'], ['theme', 'plugins']):
        return help_view(directories, parts)
    if parts[0] == 'files':
        if stem == 'files-migrate-apps':
            return controller('files/install.py', ['migrate-apps', *rest])
        action = '-'.join(parts[1:])
        if not action or action == 'backups': return help_view(directories, parts)
        action = {'rm': 'remove', 'ln': 'link', 'fd': 'find', 'ls': 'list'}.get(action, action)
        if action in ('install', 'uninstall'): target = 'install'
        elif action in ('relink', 'prune', 'sync'): target = 'maintenance'
        elif action in ('stash', 'edit'): target = 'mappings'
        elif action in ('browse', 'check', 'repair'): return controller('files/' + action.replace('browse', 'browser') + '.py', rest)
        elif action in ('list', 'sources', 'source', 'target', 'show', 'track', 'locate', 'discover'): target = 'catalog'
        else: target = 'manage'
        if action == 'discover' and '--system' in rest:
            target, action = 'manage', 'system'
            rest = [a for a in rest if a != '--system']
        return controller('files/' + target + '.py', [action, *rest])
    if parts[0] == 'patina': parts = ['anodize', 'patina']
    if parts[0] in ('anodize', 'theme') and sys.version_info < (3, 11):
        raise ValueError('theme and Anodize commands require Python 3.11 or newer')
    if parts[0] == 'anodize': return controller('../../plugins/anodize/cli.py', [*parts[1:], *rest])
    if parts[0] == 'config': return controller('config_cli.py', [*parts[1:], *rest])
    if parts[0] == 'cleanup': return controller('cleanup_cli.py', [*parts[1:], *rest])
    if parts[0] == 'zsh': return controller('zsh_history_cli.py', [*parts[1:], *rest])
    if parts[0] == 'clipboard': return controller('clipboard_cli.py', [*parts[1:], *rest])
    if parts[0] == 'bak': return controller('bak_cli.py', [*parts[1:], *rest])
    if parts[0] == 'link': return controller('link_cli.py', rest)
    if parts[0] == 'fonts': return controller('fonts_cli.py', [*parts[1:], *rest])
    if parts[0] == 'wttr': return controller('wttr/cli.py', [*parts[1:], *rest])
    if parts == ['location']: return controller('windows_location.py', rest)
    if parts[0] == 'profile': return controller('profiles.py', [*parts, *rest])
    if parts[0] == 'www': return controller('www_cli.py', [*parts[1:], *rest])
    if parts[0] == 'wiki': return controller('wiki.py', [*parts[1:], *rest])
    if parts[:2] == ['git','wiki']: return controller('wiki_git.py', [*parts[2:], *rest])
    if parts[0] == 'keys': return controller('keys_cli.py', [*parts[1:], *rest])
    if parts[0] == 'todo': return controller('todo_cli.py', [*parts[1:], *rest])
    if parts[0] == 'debug': return controller('debug_cli.py', [*parts[1:], *rest])
    if parts == ['termux', 'title']: return controller('termux_title.py', rest)
    if parts[0] == 'env': return controller('environment.py', rest)
    if parts[0] == 'git':
        if parts[1:] == ['path']:
            return controller('git/queries.py', ['path', *rest])
        if parts[1:] == ['submodule']:
            return controller('git/submodule.py', ['--frontend=native', *rest])
        if parts[1:] in (['info'], ['submodules'], ['submodules', 'status'], ['submodules', 'info']):
            action = 'status' if parts[1:] == ['submodules', 'status'] else 'submodules-info' if parts[1:] == ['submodules', 'info'] else parts[1]
            return controller('git/inspection.py', [action, *rest])
        if parts[1:] == ['submodules', 'publish']:
            return controller('git/cli.py', ['submodules-publish', *rest])
        return controller('git/cli.py', [*parts[1:], *rest])
    if parts[0] == 'theme':
        if parts[1:2] == ['files']: return controller('themes/inspection.py', [*parts[2:], *rest])
        if parts[1:2] == ['colors']: return controller('themes/file-colors.py', [*parts[2:], *rest])
        if parts[1:2] == ['plugins'] and len(parts) > 2: return controller('themes/plugins.py', [*parts[2:], *rest])
        return controller('themes/theme_cli.py', [*parts[1:], *rest])
    if stem in ('menu', 'menu-blastoff', 'menu-pkgs'):
        return controller('menu_cli.py', [*parts[1:], *rest])
    if stem == 'menu-tmux-keys': return controller('keys_cli.py', ['tmux', *rest])
    if stem == 'menu-tmux-sessions': return controller('menu_sessions.py', rest)
    if stem == 'menu-projects': return controller('menu_project_cli.py', rest)
    raise ValueError('command requires a POSIX/tmux session: ' + stem.replace('-', ' '))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except UsageError as error:
        from help_presentation import colorize_help
        print('dots: ' + colorize_help('Usage: ' + str(error), prog='dots', commands=BUILTINS,
                                     stream=sys.stderr), file=sys.stderr)
        sys.exit(1)
    except (ValueError, OSError) as error:
        print('dots: ' + str(error), file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)
