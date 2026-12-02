#!/usr/bin/env python3
"""Compact debug views, ordered lookup and explicit source actions in owned roots."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'lib/dots'))
from debug.fixtures import fixture


class CompactDebug(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.root, cls.base_env, cls.base = stack.enter_context(fixture(ROOT))

    def setUp(self):
        self.home = Path(self.base_env['HOME'])
        self.first = self.home/self._testMethodName
        self.first.mkdir()
        self.prefix = self.base/self._testMethodName/'usr'
        self.second = self.prefix/'bin'
        self.second.mkdir(parents=True)
        self.env = dict(self.base_env, PREFIX=str(self.prefix), TERMUX__PREFIX=str(self.prefix),
                        TERMUX_VERSION='fixture', PATH=os.pathsep.join(map(str, (self.first, self.second, self.first))))

    def cli(self, *arguments, code=0, data=None, **env):
        cmd = [sys.executable, '-B', str(self.root/'lib/dots/debug_cli.py'), *arguments]
        result = subprocess.run(cmd, env={**self.env, **env}, cwd=self.first, input=data,
                                capture_output=True, timeout=15)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return result

    def command(self, directory=None, name='tool', content=b'#!/bin/sh\nexit 99\n'):
        path = (directory or self.first)/name
        path.write_bytes(content)
        path.chmod(0o755)
        return path

    def test_all_short_rows_and_exact_palette_highlights(self):
        if os.name == 'nt':
            self.skipTest('Termux prefix abbreviations are platform-specific')
        existing = self.first/'[a][a]'
        existing.mkdir()
        entries = [existing, self.second, self.first/'[a]missing', self.prefix.parent/'usr-other', existing,
                   self.first/'control\nname', '', '.']
        palette = Path(self.env['XDG_STATE_HOME'])/'dots/current/theme/palette.json'
        palette.parent.mkdir(parents=True, exist_ok=True)
        palette.write_text(json.dumps({'colors': {'red': '#ef0102', 'blue': '#123456', 'bright_green': '#abcf00'}}))
        search = os.pathsep.join(map(str, entries))
        plain = self.cli('path', '-s', '[a]', PATH=search, COLUMNS='24', DOTS_ICONS='always').stdout.decode()
        expected = [f'~/{self.first.name}/[a][a]', '/usr/bin', f'~/{self.first.name}/[a]missing',
                    str(entries[3]), f'~/{self.first.name}/[a][a]', f'~/{self.first.name}/control\\nname',
                    f'~/{self.first.name}', f'~/{self.first.name}']
        self.assertEqual(plain.splitlines(), expected)
        color = self.cli('path', '--short', '[a]', PATH=search, DOTS_COLOR='always').stdout.decode()
        self.assertEqual(re.sub(r'\x1b\[[\d;]*m', '', color), plain)
        self.assertEqual(color.count('\x1b[1;38;2;171;207;0m[a]\x1b[0m'), 5)
        self.assertIn('\x1b[38;2;18;52;86m/usr/bin\x1b[0m', color)
        self.assertIn('\x1b[38;2;239;1;2mmissing\x1b[0m', color)
        absent = self.cli('command', '--all', 'missing-tool', PATH=search, DOTS_COLOR='always', code=1).stdout.decode()
        self.assertEqual(re.sub(r'\x1b\[[\d;]*m', '', absent), plain)
        self.assertIn('\x1b[2;38;2;18;52;86m/usr/bin\x1b[0m', absent)
        self.assertIn(f'\x1b[2;38;2;239;1;2m{expected[2]}\x1b[0m', absent)
        self.assertEqual(self.cli('path', '-s', '--', '--json', PATH=search).stdout.decode(), plain)
        self.assertEqual(self.cli('path', '-s', '.*', PATH=search, NO_COLOR='1').stdout.decode(), plain)

    @unittest.skipIf(os.name == 'nt', 'POSIX execute bits and symlinks')
    def test_ordered_occurrences_and_literal_names(self):
        path = self.command(name='-foo')
        link = self.second/'-foo'
        link.symlink_to(path)
        empty_dir = self.first/'empty'
        empty_dir.mkdir()
        (empty_dir/'-foo').write_text('not executable')
        missing = self.first/'missing'
        entries = (empty_dir, self.first, missing, self.second, '', empty_dir)
        env = dict(PATH=os.pathsep.join(map(str, entries)), XDG_STATE_HOME=str(self.first/'state'))
        home = f'~/{self.first.name}'
        directories = [home+'/empty', home, home+'/missing', '/usr/bin', home, home+'/empty']
        expected = [directories[0], home+'/-foo', directories[2], '/usr/bin/-foo', home+'/-foo', directories[5]]
        plain = self.cli('command', '--all', '--', '-foo', **env).stdout.decode()
        self.assertEqual(plain.splitlines(), expected)
        color = self.cli('command', '-a', '--', '-foo', DOTS_COLOR='always', **env).stdout.decode()
        self.assertEqual(color.splitlines(), [
            f'\033[2;34m{directories[0]}\033[0m', f'\033[34m{home}/\033[0m\033[1;92m-foo\033[0m',
            f'\033[2;31m{directories[2]}\033[0m', '\033[34m/usr/bin/\033[0m\033[39m-foo\033[0m',
            f'\033[34m{home}/\033[0m\033[39m-foo\033[0m', f'\033[2;34m{directories[5]}\033[0m'])
        directory_colors = ('34', '34', '31', '34', '34', '34')
        short = self.cli('path', '-s', DOTS_COLOR='always', **env).stdout.decode()
        self.assertEqual(short.splitlines(), [f'\033[{sgr}m{directory}\033[0m'
                                            for directory, sgr in zip(directories, directory_colors)])
        path.chmod(0o644)
        missed = self.cli('command', '--all', '--', '-foo', code=1, **env)
        self.assertEqual(missed.stdout.decode().splitlines(), directories)
        self.assertIn(b'not found', missed.stderr)
        dimmed = self.cli('command', '--all', '--', '-foo', code=1, DOTS_COLOR='always', **env).stdout.decode()
        self.assertEqual(dimmed.splitlines(), [f'\033[2;{sgr}m{directory}\033[0m'
                                              for directory, sgr in zip(directories, directory_colors)])
        path.unlink()
        self.assertEqual(self.cli('command', '-a', '--', '-foo', code=1, **env).stdout, missed.stdout)

    @unittest.skipIf(os.name == 'nt', 'POSIX PTY sizes')
    def test_terminal_width_does_not_split_or_decorate_path_rows(self):
        import fcntl
        import pty
        import struct
        import termios

        long_name = 'wide-' + 'é' * 90
        directory = self.first/long_name
        directory.mkdir()
        missing = self.first/'missing'
        env = dict(self.env, PATH=os.pathsep.join(map(str, (directory, missing))),
                   TERM='xterm-256color', DOTS_ICONS='always', DOTS_COLOR='auto')
        expected = [f'~/{self.first.name}/{long_name}', f'~/{self.first.name}/missing']
        for width in (40, 80, 120):
            with self.subTest(width=width):
                master, slave = pty.openpty()
                try:
                    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 20, width, 0, 0))
                    result = subprocess.run(
                        [sys.executable, '-B', str(self.root/'lib/dots/debug_cli.py'), 'path', '-s', 'wide'],
                        env=env, stdout=slave, stderr=subprocess.PIPE, timeout=15)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    os.set_blocking(master, False)
                    output = bytearray()
                    try:
                        while chunk := os.read(master, 8192):
                            output.extend(chunk)
                    except BlockingIOError:
                        pass
                    self.assertRegex(output, rb'\x1b\[1;[\d;]+mwide\x1b\[0m')
                    plain = re.sub(rb'\x1b\[[\d;]+m', b'', output).decode()
                    self.assertEqual(plain.splitlines(), expected)
                finally:
                    os.close(master)
                    os.close(slave)

    def test_conflicts_and_legacy_dispatch(self):
        for flags in (('--json',), ('--entry', 'x'), ('--history',), ('--isolated',),
                      ('--live',), ('--timeout', '30'), ('--shell', 'bash')):
            self.cli('path', '-s', *flags, code=2)
        for args in (('--json', '-s', 'x'), ('-s', '--json', 'x'), ('-s', '-e', 'x'), ('-a',),
                     ('-a', 'x', 'y'), ('-a', './x'), ('-s', '--', '')):
            self.cli('command', *args, code=2)
        old = json.loads(self.cli('command', '--json', '--', 'help', '-s').stdout)
        self.assertEqual((old['selected'], old['forwarded_count']), ('builtin', 1))
        self.assertIn('rows', json.loads(self.cli('path', 'tool', '--json').stdout))

    def test_function_precedence_and_source(self):
        filename = self.first/'all functions.txt'
        filename.write_text('PRIVATE OTHER DEFINITION')
        name = 'tool.cmd' if os.name == 'nt' else 'tool'
        self.command(name=name)
        function = dict(DOTS_DEBUG_FUNCTION_NAME=name, DOTS_DEBUG_FUNCTION_FILE=str(filename),
                        DOTS_DEBUG_FUNCTION_LINE='1', DOTS_DEBUG_FUNCTION_SHELL='bash')
        paths = self.cli('command', '-a', name, **function).stdout.decode().splitlines()
        self.assertTrue(paths[0].endswith(filename.name))
        directories = self.cli('path', '-s').stdout.decode().splitlines()
        self.assertEqual(paths[1:], [str(Path(directories[0])/name), directories[1], str(Path(directories[2])/name)])
        styled = self.cli('command', '-a', name, DOTS_COLOR='always', **function).stdout.decode().splitlines()
        self.assertRegex(styled[0], r'\033\[1;[\d;]+m' + re.escape(filename.name) + r'\033\[0m$')
        self.assertNotIn('\033[1;', ''.join(styled[1:]))
        only = b'tool () {\n    :\n}\n'
        self.assertEqual(self.cli('command', '-s', name, data=only, DOTS_DEBUG_FUNCTION_STDIN='1', **function).stdout, only)
        self.assertEqual(self.cli('command', '-s', name, code=1, **function).stdout, b'')
        del function['DOTS_DEBUG_FUNCTION_FILE']
        self.assertIn('session-only', self.cli('command', '-a', name, **function).stdout.decode().splitlines()[0])
        self.assertEqual(self.cli('command', '-e', name, code=1, **function).stdout, b'')
        self.assertEqual(self.cli('command', '-s', name, data=only, DOTS_DEBUG_FUNCTION_STDIN='1', **function).stdout, only)

    def test_alias_shadows_function_and_path_and_only_discloses_its_requested_source(self):
        name = 'tool.cmd' if os.name == 'nt' else 'tool'
        executable = self.command(name=name)
        function_file = self.first/'functions.txt'
        function_file.write_text('other private function')
        both = dict(DOTS_DEBUG_ALIAS_NAME=name, DOTS_DEBUG_ALIAS_SHELL='bash',
                    DOTS_DEBUG_FUNCTION_NAME=name, DOTS_DEBUG_FUNCTION_FILE=str(function_file))
        directory_rows = self.cli('path', '-s').stdout.decode().splitlines()
        expected = [name + ' (shell alias)', str(Path(directory_rows[0])/function_file.name),
                    str(Path(directory_rows[0])/name), directory_rows[1], str(Path(directory_rows[2])/name)]
        # Listing never requests the expansion or follows its executable.
        source = b"alias tool='printf PRIVATE; touch never-executed'\n"
        listed = self.cli('command', '-a', name, data=source, **both)
        self.assertEqual(listed.stdout.decode().splitlines(), expected)
        styled = self.cli('command', '-a', name, DOTS_COLOR='always', **both).stdout.decode().splitlines()
        self.assertRegex(styled[0], r'^\033\[1;[\d;]+m' + re.escape(name) + r'\033\[0m \(shell alias\)$')
        self.assertNotIn('\033[1;', ''.join(styled[1:]))
        self.assertEqual(self.cli('command', '-s', name, data=source, DOTS_DEBUG_ALIAS_STDIN='1',
                                  **both).stdout, source)
        if os.name != 'nt':
            viewer = self.command(name='cat', content=(
                '#!' + sys.executable + '\nfrom pathlib import Path\nPath("never-executed").touch()\n').encode())
            self.assertEqual(self.cli('command', '-s', name, data=source, DOTS_DEBUG_ALIAS_STDIN='1',
                                      DOTS_DEBUG_ALIAS_FILE=str(viewer), **both).stdout, source)
            viewer.unlink()
        for mode in ('-s', '-e'):
            result = self.cli('command', mode, name, code=1, data=b'ignored',
                              DOTS_DEBUG_FUNCTION_STDIN='1', VISUAL='no-editor', **both)
            self.assertIn(b'alias', result.stderr)
            self.assertEqual(result.stdout, b'')
        self.assertFalse((self.first/'never-executed').exists())
        # Stale metadata about another name must not hide the requested executable.
        self.assertEqual(self.cli('command', '-s', name, DOTS_DEBUG_ALIAS_NAME='other',
                                  DOTS_DEBUG_ALIAS_STDIN='1', data=source).stdout, executable.read_bytes())
        odd = 'odd\x1b[31m\nname'
        clean = self.cli('command', '-a', odd, DOTS_DEBUG_ALIAS_NAME=odd).stdout.decode().splitlines()
        self.assertEqual(clean, ['odd\\x1b[31m\\nname (shell alias)', *directory_rows])

    def test_alias_path_spellings_never_select_an_executable(self):
        nested = self.first/'nested'
        nested.mkdir()
        target = self.command(nested, 'target.cmd' if os.name == 'nt' else 'target')
        missing = self.cli('command', '-a', 'no-such-name', code=1, DOTS_COLOR='always').stdout.splitlines()
        names = ['..', '.', str(target), str(Path('nested')/target.name)]
        if os.name == 'nt':
            names.append('C:drive-relative.cmd')
        for name in names:
            with self.subTest(name=name):
                alias = dict(DOTS_DEBUG_ALIAS_NAME=name)
                self.cli('command', '-a', '--', name, DOTS_DEBUG_ALIAS_NAME='different', code=2)
                listed = self.cli('command', '-a', '--', name, DOTS_COLOR='always', **alias)
                self.assertIn(name.encode(), listed.stdout.splitlines()[0])
                self.assertEqual(listed.stdout.splitlines()[1:], missing)
                source = b'alias declaration only\n'
                self.assertEqual(self.cli('command', '-s', '--', name, data=source, DOTS_DEBUG_ALIAS_STDIN='1',
                                          **alias).stdout, source)
                self.assertIn(b'No source file', self.cli('command', '-e', '--', name, code=1, **alias).stderr)

    def test_text_detection_full_source_and_file_selection(self):
        name = 'foo.cmd' if os.name == 'nt' else 'foo'
        content = ('# text héllo\n' * 30000).encode()
        path = self.command(name=name, content=content)
        self.command(self.second, name=name, content=b'SHADOWED')
        self.assertEqual(self.cli('command', '-s', name).stdout, content)
        script = '# Windows script\r\n'.encode('utf-16')
        path.write_bytes(script)
        self.assertEqual(self.cli('command', '-s', name).stdout, script)
        path.write_bytes(b'x' * 200000 + b'\x00\x01')
        for mode in ('--source', '--edit'):
            result = self.cli('command', mode, name, code=1)
            self.assertEqual(result.stdout, b'')
            self.assertIn(b'Binary', result.stderr)
        if os.name != 'nt':
            fifo = self.first/'pipe'
            os.mkfifo(fifo)
            self.cli('command', '-e', 'pipe', code=1)

    def test_editor_receives_one_real_file_and_its_stdin(self):
        name = 'test.cmd' if os.name == 'nt' else 'test'
        target = self.command(name=name)
        log = self.first/'editor.json'
        editor = self.first/'editor fixture.py'
        editor.write_text('import json,os,sys\nfrom pathlib import Path\n'
                          'assert not any(k.startswith(("DOTS_DEBUG_FUNCTION_", "DOTS_DEBUG_ALIAS_")) for k in os.environ)\n'
                          'Path(os.environ["LOG"]).write_text(json.dumps([sys.argv[1:],sys.stdin.read()]))\n')
        editor_env = dict(LOG=str(log), VISUAL=f'"{sys.executable}" "{editor}" "two words"', EDITOR='invalid')
        self.cli('command', '--edit', name, data=b'keyboard', **editor_env)
        self.assertEqual(json.loads(log.read_text()), [['two words', str(target)], 'keyboard'])
        self.cli('command', '--edit', 'func', data=b'editor input', DOTS_DEBUG_FUNCTION_NAME='func',
                 DOTS_DEBUG_FUNCTION_FILE=str(target), **editor_env)
        self.assertEqual(json.loads(log.read_text()), [['two words', str(target)], 'editor input'])
        alias_file = self.first/'aliases.nu'
        alias_file.write_text('alias mycmd = echo do-not-run\nalias private = echo secret\n')
        alias = dict(DOTS_DEBUG_ALIAS_NAME='mycmd', DOTS_DEBUG_ALIAS_SHELL='nu',
                     DOTS_DEBUG_ALIAS_FILE=str(alias_file), DOTS_DEBUG_ALIAS_LINE='1')
        first = self.cli('command', '-a', 'mycmd', **alias).stdout.decode().splitlines()[0]
        self.assertTrue(first.startswith('mycmd (shell alias)'))
        self.assertTrue(first.endswith('aliases.nu:1'))
        self.cli('command', '-e', 'mycmd', data=b'alias edit', **alias, **editor_env)
        self.assertEqual(json.loads(log.read_text()), [['two words', str(alias_file)], 'alias edit'])
        self.assertEqual(self.cli('command', '-s', 'mycmd', code=1, **alias).stdout, b'')
        for unverified in ('aliases.nu', str(self.first/'missing')):
            alias['DOTS_DEBUG_ALIAS_FILE'] = unverified
            self.assertIn(b'No source file', self.cli('command', '-e', 'mycmd', code=1,
                                                     **alias, **editor_env).stderr)
        alias['DOTS_DEBUG_ALIAS_FILE'] = str(alias_file)
        alias_file.write_bytes(b'fixture\x00binary')
        self.assertIn(b'Binary', self.cli('command', '-e', 'mycmd', code=1, **alias, **editor_env).stderr)
        self.assertEqual(json.loads(log.read_text()), [['two words', str(alias_file)], 'alias edit'])
        if os.name != 'nt':
            alias_file.write_text('#!' + sys.executable + '\nfrom pathlib import Path\nPath("executed").touch()\n')
            alias_file.chmod(0o755)
            self.assertIn(b'configured editor', self.cli('command', '-e', 'mycmd', code=1,
                                                       VISUAL='"' + str(alias_file) + '"', **alias).stderr)
            self.assertFalse((self.first/'executed').exists())
            target.chmod(0o555)
            self.assertIn(b'read-only', self.cli('command', '--edit', name, code=1, VISUAL='unavailable').stderr)

    @unittest.skipIf(os.name == 'nt', 'fixture executables use a POSIX shebang')
    def test_bat_on_terminal_and_raw_pipe_even_with_forced_color(self):
        import pty
        from errno import EIO
        source = self.command(content=b'source without final newline')
        bat = self.command(name='bat', content=(
            '#!' + sys.executable + '\n'
            'import os,sys\nfrom pathlib import Path\n'
            'Path(os.environ["BAT_LOG"]).write_text(str(sys.argv))\n'
            'sys.stdout.buffer.write(b"BAT " + sys.stdin.buffer.read())\n').encode())
        log = self.first/'bat-log'
        env = dict(self.env, DOTS_COLOR='always', BAT_LOG=str(log))
        plain = self.cli('command', '-s', 'tool', **env)
        self.assertEqual(plain.stdout, source.read_bytes())
        self.assertFalse(log.exists())
        master, slave = pty.openpty()
        try:
            result = subprocess.run([sys.executable, '-B', str(self.root/'lib/dots/debug_cli.py'),
                                     'command', '-s', 'tool'], env=env, stdout=slave,
                                    stderr=subprocess.PIPE, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            os.close(slave)
            slave = None
            output = bytearray()
            try:
                while chunk := os.read(master, 4096):
                    output.extend(chunk)
            except OSError as error:
                if error.errno != EIO:
                    raise
            self.assertEqual(output, b'BAT ' + source.read_bytes())
            self.assertIn('--file-name', log.read_text())
        finally:
            if slave is not None:
                os.close(slave)
            os.close(master)
        self.assertEqual(self.cli('command', '-s', 'bat', **env).stdout, bat.read_bytes())

    @unittest.skipUnless(os.name != 'nt' and shutil.which('fish'), 'Fish unavailable')
    def test_fish_active_and_autoloadable_functions(self):
        fish = shutil.which('fish')
        dispatcher = self.first/'dots'
        dispatcher.write_text('#!' + sys.executable + '\nimport os,sys\n'
                              'args = sys.argv[1:]\n'
                              'while args and args[0].startswith(("--color=", "--icons=")):\n'
                              '    args.pop(0)\n'
                              'assert args.pop(0) == "debug"\n'
                              'os.execv(sys.executable,[sys.executable,"-B",os.environ["DOTS"]+"/lib/dots/debug_cli.py",*args])\n')
        dispatcher.chmod(0o755)
        regular = self.first/'user funcs.fish'
        regular.write_text('function current_fn\n    echo EXECUTED > "$SENTINEL"\nend\n'
                           'function other_fn\n    echo PRIVATE_OTHER\nend\n')
        autoloads = self.first/'autoload'
        autoloads.mkdir()
        (autoloads/'danger.fish').write_text('echo LOADED > "$SENTINEL"\nfunction danger\n echo unrelated\nend\n')
        (autoloads/'simple.fish').write_text('# autoload file\nfunction simple\n    echo lazy\nend\n')
        (autoloads/'mixed.fish').write_text('function mixed\n true\nend\nfunction other\n echo PRIVATE\nend\n')
        sentinel = self.first/'sentinel'
        env = dict(self.env, SENTINEL=str(sentinel), AUTOLOADS=str(autoloads), USER_FN=str(regular))
        preamble = ('set fish_function_path $AUTOLOADS\nsource "$DOTS/lib/dots/shell/debug-command.fish"\n'
                    'source "$USER_FN"\n')
        def run(script, expected=0):
            result = subprocess.run([fish, '--no-config', '-c', preamble + script], env=env,
                                    capture_output=True, timeout=15)
            self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
            self.assertFalse(sentinel.exists())
            return result
        self.assertIn(regular.name.encode(), run('dots --color=never debug command -a current_fn').stdout)
        self.assertIn(b'function current_fn', run('whch --source current_fn').stdout)
        self.assertNotIn(b'PRIVATE_OTHER', run('whch --source current_fn').stdout)
        self.assertIn(b'danger.fish', run('whch danger').stdout)
        self.assertIn(b'unverified', run('whch -e simple', 1).stderr)
        self.assertIn(b'unverified', run('function simple; echo OVERRIDE; end; whch -s simple').stderr)
        self.assertEqual(run('whch --source danger', 1).stdout, b'')
        self.assertEqual(run('whch --source mixed', 1).stdout, b'')
        self.assertEqual(run('whch --source simple').stdout, b'function simple\n    echo lazy\nend\n')
        self.assertEqual(run('type -t path').stdout.strip(), b'builtin')
        self.assertEqual(run('pth').stdout.decode().splitlines(), self.env['PATH'].split(os.pathsep))

    @unittest.skipUnless(os.name != 'nt' and shutil.which('fish'), 'Fish unavailable')
    def test_fish_pth_checks_actual_route_header(self):
        fish = shutil.which('fish')
        fake_root = self.first/'dots tree'
        binary = fake_root/'bin'
        binary.mkdir(parents=True)
        self.command(binary, 'dots', ('#!' + sys.executable + '\nimport sys\nprint(sys.argv[1:])\n').encode())
        (binary/'python3').symlink_to(sys.executable)
        route = self.command(binary, 'dots-debug-path', b'# fake\n# dots:option=--short|-s|flag|short listing\nexit 99\n')
        env = dict(self.env, DOTS=str(fake_root), FISH_ADAPTER=str(self.root/'lib/dots/shell/debug-command.fish'), PATH=str(binary))
        def run():
            result = subprocess.run([fish, '--no-config', '-c', 'source "$FISH_ADAPTER"; pth "[literal]"'],
                                    env=env, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout.decode().strip()
        self.assertEqual(run(), "['debug', 'path', '-s', '[literal]']")
        route.write_text('# old header\nexit 99\n')
        self.assertEqual(run(), str(binary))
        route.unlink()
        self.assertEqual(run(), str(binary))

    def test_bundle_source_requires_unambiguous_mapping(self):
        bundle = Path(self.env['XDG_CACHE_HOME'])/'dots/startup/zsh-fixture/gen/bundle'
        bundle.parent.mkdir(parents=True, exist_ok=True)
        source = self.root/'shells/shared/compact-fixture.sh'
        source.write_text('demo() { :; }\n')
        definition = 'function demo { :; }\n'
        bundle.write_text('# generated\n' + definition)
        bundle.with_name('manifest.json').write_text(json.dumps(dict(source_map=[
            dict(file=str(source), line=1, generated_start=2, generated_end=2)])))
        function = dict(DOTS_DEBUG_FUNCTION_NAME='demo', DOTS_DEBUG_FUNCTION_FILE=str(bundle))
        for line in ('', '2'):
            value = self.cli('command', '-a', 'demo', DOTS_DEBUG_FUNCTION_LINE=line, **function).stdout.decode()
            self.assertTrue(value.splitlines()[0].endswith(source.name), value)
        bundle.write_text(bundle.read_text() + definition)
        self.assertIn(b'unavailable source', self.cli('command', '-a', 'demo', **function).stdout)
        self.assertIn(b'No source file', self.cli('command', '-e', 'demo', code=1, **function).stderr)

    @unittest.skipUnless(os.name == 'nt', 'native Windows filesystem')
    def test_native_pathext_and_powershell_script(self):
        for directory, ext in ((self.first, '.cmd'), (self.first, '.exe'), (self.second, '.ps1')):
            self.command(directory, name='Tool' + ext)
        result = self.cli('command', '-a', 'tool', PATHEXT='.EXE;.CMD').stdout.decode()
        self.assertEqual([Path(path).suffix.casefold() for path in result.splitlines()],
                         ['.exe', '.cmd', '.ps1', '.exe', '.cmd'])


if __name__ == '__main__':
    unittest.main()
