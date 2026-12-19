"""Supply Xonsh's active alias and function declarations on demand."""
import os
import shutil
import sys


MODES = ('-a', '--all', '-s', '--source', '-e', '--edit')


def bindings(session, name):
    import inspect
    from xonsh.aliases import FuncAlias

    alias = None
    target = session.ctx.get(name)
    if name in session.aliases:
        # Aliases.get() can execute a return_command alias. Indexing reads its raw value.
        value = session.aliases[name]
        if isinstance(value, FuncAlias):
            target = value.func
        elif inspect.isfunction(value) or inspect.ismethod(value):
            target = value
        else:
            alias = value
    if inspect.ismethod(target):
        target = target.__func__
    return alias, target if inspect.isfunction(target) else None


def command_metadata(name, alias, function):
    env = dict(DOTS_DEBUG_FUNCTION_NAME='', DOTS_DEBUG_ALIAS_NAME='')
    if function is not None:
        code = function.__code__
        env.update(DOTS_DEBUG_FUNCTION_NAME=name, DOTS_DEBUG_FUNCTION_SHELL='xonsh',
                   DOTS_DEBUG_FUNCTION_FILE=code.co_filename if os.path.isabs(code.co_filename) else '',
                   DOTS_DEBUG_FUNCTION_LINE=str(code.co_firstlineno))
    if alias is not None:
        env.update(DOTS_DEBUG_ALIAS_NAME=name, DOTS_DEBUG_ALIAS_SHELL='xonsh',
                   DOTS_DEBUG_ALIAS_FILE='', DOTS_DEBUG_ALIAS_LINE='', DOTS_DEBUG_ALIAS_STDIN='')
    return env


def alias_declaration(name, alias):
    from xonsh.aliases import ExecAlias

    if type(alias) is ExecAlias:
        alias = alias.src
    # Custom objects can execute Python from __repr__. Render only native strings.
    if type(alias) is str or (type(alias) in (list, tuple) and all(type(word) is str for word in alias)):
        return f'aliases[{name!r}] = {alias!r}\n'.encode('utf-8')
    return None


def register(session, root):
    aliases = session.aliases
    native = [sys.executable, '-B', str(root/'lib/dots/cli.py')]
    external = native if os.name == 'nt' else ['dots']

    def selection(args):
        offset = 0
        while offset < len(args) and args[offset].startswith(('--color=', '--icons=')):
            offset += 1
        route = args[offset:]
        if route[:2] != ['debug', 'command'] or len(route) < 4 or route[2] not in MODES:
            return None
        operands = route[3:]
        if operands[:1] == ['--']:
            operands = operands[1:]
        elif operands[0].startswith('-'):
            return None
        if len(operands) != 1:
            return None
        name = operands[0]
        alias, function = bindings(session, name)
        return (name, alias, function, route[2]) if alias is not None or function is not None else None

    @aliases.return_command
    def dots(args):
        if 'command' not in args or 'debug' not in args:
            return [*external, *args]
        # A shortcut may inspect a user alias named dots. Hand back the actual
        # executable so Xonsh cannot expand that alias during the inspection.
        dispatcher = native
        if os.name != 'nt':
            executable = shutil.which('dots', path=os.pathsep.join(session.env['PATH']))
            dispatcher = [os.path.abspath(executable or root/'bin/dots')]
        selected = selection(args)
        if not selected:
            return [*dispatcher, *args]
        name, alias, function, mode = selected
        if mode in ('-s', '--source'):
            return ['_dots_xonsh_command_source', *args]
        # Preserve the native subprocess's terminal and redirections for editing.
        return {'cmd': [*dispatcher, *args], 'env': command_metadata(name, alias, function)}

    def command_source(args, stdout, stderr):
        import inspect
        import subprocess
        name, alias, function, _ = selection(args)
        env = {**session.env.detype(), **command_metadata(name, alias, function)}
        body = None
        if alias is not None:
            body = alias_declaration(name, alias)
            if body is not None:
                env['DOTS_DEBUG_ALIAS_STDIN'] = '1'
        else:
            filename = function.__code__.co_filename
            try:
                if os.path.isabs(filename) or filename.startswith('<'):
                    body = inspect.getsource(function).encode('utf-8')
            except (OSError, TypeError):
                # Xonsh does not retain source text for definitions typed at its prompt.
                pass
            if body is not None:
                env['DOTS_DEBUG_FUNCTION_STDIN'] = '1'
        return subprocess.run([*external, *args], input=body, env=env,
                              stdout=stdout, stderr=stderr).returncode

    @aliases.return_command
    def whch(args):
        mode = [] if args[:1] and args[0] in (*MODES, '-h', '--help') else ['--all']
        return dots(['debug', 'command', *mode, *args])

    def plain_path(args, stdout):
        print(*session.env['PATH'], sep='\n', file=stdout)

    shortcuts = {'dots': dots, '_dots_xonsh_command_source': command_source}
    if session.ctx.get('dots_options', {}).get('DOTS_INIT_ALIASES', '1') == '1':
        shortcuts.update(whch=whch, pth=['dots', 'debug', 'path', '--short'] if _supports_short_path(session, root) else plain_path)
        shortcuts['path'] = shortcuts['pth']
        shortcuts['rl'] = shortcuts['rlp'] = ['source', str(root/'shells/xonsh/.xonshrc')]
        targets = {'.d': '.', '.df': 'config', '.db': 'bin', '.ds': 'shells', '.dsc': 'scripts',
                   '.dsz': 'shells/zsh', '.dsb': 'shells/bash', '.dsp': 'shells/powershell', '.dt': 'themes'}
        if session.env.get('DOTS_PLATFORM') == 'termux':
            targets.update({'.a': 'profiles/termux', '.ac': 'profiles/termux/config', '.ab': 'profiles/termux/bin',
                            '.as': 'profiles/termux/shells', '.asz': 'profiles/termux/shells/zsh', '.v': 'profiles/termux/config/nvim'})
        elif session.env.get('DOTS_PLATFORM') == 'windows':
            targets.update({'.w': 'profiles/windows', '.wc': 'profiles/windows/config', '.wrm': 'profiles/windows/rainmeter'})
        shortcuts.update({name: ['cd', str(root/directory)] for name, directory in targets.items()})
    previous = session.ctx.get('_dots_debug_aliases', {})
    for key in previous.keys() - shortcuts.keys():
        if key in aliases and aliases[key] is previous.pop(key):
            del aliases[key]
    for key, value in shortcuts.items():
        if key not in aliases or aliases[key] is previous.get(key):
            aliases[key] = value
            previous[key] = aliases[key]
    session.ctx['_dots_debug_aliases'] = previous


def _supports_short_path(session, root):
    search_path = os.pathsep.join(session.env['PATH'])
    route = root/'bin/dots-debug-path'
    short = False
    try:
        executable = shutil.which('dots', path=search_path)
        runnable = (root/'bin/dots.ps1').is_file() if os.name == 'nt' else (
            executable and os.path.samefile(executable, root/'bin/dots') and
            shutil.which('python3', path=search_path) and os.access(route, os.X_OK))
        if runnable and route.is_file():
            with route.open('rb') as stream:
                for line in stream.read(16384).splitlines():
                    if line and not line.startswith(b'#'):
                        break
                    if line.startswith(b'# dots:option=--short|-s|flag|'):
                        short = True
                        break
    except OSError:
        pass
    return short
