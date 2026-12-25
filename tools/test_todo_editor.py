#!/usr/bin/env python3
"""External Todo editor boundaries with disposable projects and literal argv."""
from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_todo as fixtures
from todo_cli import main
from todo_core import Goals, scope
from todo_commands import parser
from todo_input import use_editor


class TodoEditor(unittest.TestCase):
    cli = fixtures.Todo.cli
    add = fixtures.Todo.add
    store = fixtures.Todo.store
    snapshot = fixtures.Todo.snapshot

    def setUp(self):
        fixtures.Todo.setUp(self)
        self.enterContext(patch.object(tempfile, 'tempdir', str(self.home)))
        self.goal = self.add('Existing title', label='work', alias='prior', notes='First\n\nLine two\n',
                             accept=['one', 'two'], tag='custom')
        self.script = self.home / 'fake editor ü.py'
        self.script.write_text(r'''
import os, sys, stat
from pathlib import Path
assert sys.argv[1:-1] == ['a quoted argument', '$(never-run)']
p = Path(sys.argv[-1])
if os.name != 'nt':
    assert stat.S_IMODE(p.stat().st_mode) == 0o600
    assert stat.S_IMODE(p.parent.stat().st_mode) == 0o700
assert p.name == os.environ['EXPECTED_FILE']
assert p.read_bytes() == bytes.fromhex(os.environ['EXPECTED_BYTES'])
action = os.environ['ACTION']
if action == 'abort': sys.exit(130)
if action == 'fail':
    p.write_text('ignore this')
    sys.exit(42)
if action == 'delete': p.unlink()
if action == 'link':
    p.unlink()
    p.symlink_to(os.environ['UNSAFE'])
if action == 'oversize':
    with p.open('wb') as f: f.truncate(4 * 1024 * 1024 + 1)
if action == 'save':
    replacement = p.with_suffix('.saving')
    replacement.write_bytes(bytes.fromhex(os.environ['NEW_BYTES']))
    replacement.replace(p)
''', encoding='utf-8')
        self.command = f'"{sys.executable}" -B "{self.script}" "a quoted argument" "$(never-run)"'
        self.enterContext(patch.dict(os.environ, EDITOR=self.command, VISUAL='must-not-run'))
        self.enterContext(patch('todo_cli.terminal', return_value=True))

    def run_editor(self, args, *, name='notes.md', initial='First\n\nLine two\n\n',
                   content=b'Edited\n', action='save', code=0):
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, EXPECTED_FILE=name, EXPECTED_BYTES=initial.encode().hex(),
                        ACTION=action, NEW_BYTES=content.hex(), UNSAFE=str(self.script)), \
                redirect_stdout(out), redirect_stderr(err):
            result = main(args)
        self.assertEqual(result, code, err.getvalue())
        self.assertFalse(list(self.home.glob('dots-todo-*')))
        return err.getvalue()

    def test_edit_direct_picker_and_append(self):
        with patch('todo_menu.select', return_value='notes') as select:
            self.run_editor(['edit', 'work', '--editor'], content='Littéral $(never-run)\r\n\r\nB\r\n'.encode())
            select.assert_called_once()
        self.assertEqual(self.store().find('work')['notes'], 'Littéral $(never-run)\n\nB')
        self.run_editor(['note', 'work', '--editor'], name='new-note.md', initial='', content=b'Alpha\nBeta\n')
        self.assertEqual(self.store().find('work')['notes'], 'Littéral $(never-run)\n\nB\n\nAlpha\nBeta')
        with patch('todo_menu.select', side_effect=AssertionError('unexpected field picker')):
            self.run_editor(['edit', 'work', '--editor', '--field=title'], name='title.txt',
                            initial='Existing title\n', content='Renamed ü\n'.encode())
        self.assertEqual(self.store().find('work')['title'], 'Renamed ü')
        self.assertEqual(self.store().find('work')['id'], self.goal['id'])

    def test_collection_fields_optional_values_and_enums(self):
        for field, initial, replacement, expected in (
                ('acceptance', 'one\ntwo\n', b'first\nsecond\n', ['first', 'second']),
                ('tags', 'custom\ndots\n', b' changed \nchanged\n', ['changed', 'dots']),
                ('alias', 'prior\n', b'', None),
                ('priority', 'normal\n', b'low\n', 'low'),
                ('status', 'open\n', b'doing\n', 'doing'),
                ('due', '', b'2027-05-02\n', '2027-05-02'),
                ('label', 'work\n', b'work-renamed\n', 'work-renamed')):
            with self.subTest(field=field):
                self.run_editor(['edit', 'work', '--field', field, '--editor'], name=field+'.txt',
                                initial=initial, content=replacement)
                self.assertEqual(self.store().find(self.goal['id'])[field], expected)

    def test_no_change_abort_errors_and_validation_preserve_all_bytes(self):
        before = self.snapshot()
        args = ['edit', 'work', '--field', 'notes', '--editor']
        for action, code in [('unchanged', 0), ('abort', 130), ('fail', 1), ('delete', 1), ('oversize', 1)]:
            with self.subTest(action=action):
                self.run_editor(args, action=action, code=code)
        if os.name != 'nt':
            self.run_editor(args, action='link', code=1)
        for value in (b'\xff', b'nul\0', b'a'*32769):
            self.run_editor(args, content=value, code=1)
        self.run_editor(['note', 'work', '--editor'], name='new-note.md', initial='', content=b' \n')
        self.run_editor(['edit', 'work', '--editor', '--field', 'title'], name='title.txt',
                        initial='Existing title\n', content=b'two\nlines\n', code=1)
        for editor in ('', 'no-such-dots-editor', '"unfinished'):
            with patch.dict(os.environ, EDITOR=editor):
                self.assertIn('EDITOR', self.run_editor(args, code=1))
        self.assertEqual(before, self.snapshot())

    def test_stale_write_is_refused(self):
        def concurrent_save(command):
            self.store().mutate('note', self.goal['id'], note='Changed elsewhere')
            Path(command[-1]).write_text('Stale draft')
            return 0
        with patch('todo_input.subprocess.call', side_effect=concurrent_save):
            error = self.run_editor(['edit', 'work', '--editor', '--field', 'notes'], code=1)
        self.assertIn('changed', error)
        self.assertEqual(self.store().find('work')['notes'], 'First\n\nLine two\n\nChanged elsewhere')

    def test_config_override_and_literal_updates(self):
        def setting(key, default=None):
            return True if key == 'apps.todo.use_editor' else default
        with patch('config_values.value', side_effect=setting):
            self.assertTrue(use_editor(parser().parse_args(['browse'])))
            self.run_editor(['note', 'work'], name='new-note.md', initial='', content=b'new\n')
            self.run_editor(['edit', 'work', '--field', 'notes'], initial='First\n\nLine two\n\nnew\n')
            with patch('todo_input.prompt', return_value='builtin') as prompt:
                self.run_editor(['note', 'work', '--no-editor'])
                prompt.assert_called_once()
            with patch('todo_input.edit_buffer', side_effect=AssertionError('unexpected editor')):
                self.run_editor(['note', 'work', 'literal'])
                self.run_editor(['edit', 'work', '--title', 'direct'])
        self.assertEqual(self.store().find('work')['notes'], 'Edited\n\nbuiltin\n\nliteral')
        self.assertEqual(self.store().find('work')['title'], 'direct')

    def test_unsafe_combinations_and_noninteractive_calls(self):
        before = self.snapshot()
        for args in (('edit', 'work', '--editor', '--title', 'Ignored'),
                     ('edit', 'work', '--field', 'notes', '--clear', 'notes'),
                     ('edit', 'work', '--editor', '--no-editor'),
                     ('edit', 'work', '--editor', '--field', 'notes', '--dry-run'),
                     ('edit', 'work', '--editor'), ('note', 'work', '--editor'),
                     ('note', 'work', '--editor', '--json'), ('note', 'work', 'supplied', '--editor'),
                     ('browse', '--editor', '--print'), ('--editor', '--markdown')):
            self.cli(*args, code=2)
        self.assertEqual(before, self.snapshot())

    @unittest.skipUnless(os.name != 'nt' and shutil.which('nvim'), 'POSIX Neovim PTY required')
    def test_real_neovim_terminal(self):
        import pty
        from shlex import join
        shutil.copytree(fixtures.ROOT/'lib', self.dots/'lib', ignore=shutil.ignore_patterns('__pycache__'))
        editor = join(['nvim', '--clean', '-n', '-i', 'NONE', '-c',
                       "call setline(1, ['Typed from Neovim', 'Next line'])", '-c', 'wq'])
        env = dict(self.env, TERM='xterm-256color', EDITOR=editor, TMPDIR=str(self.home))
        env.update(PSModuleAnalysisCachePath=str(self.home/'ps-cache'), POWERSHELL_TELEMETRY_OPTOUT='1',
                   POWERSHELL_UPDATECHECK='Off')
        commands = [[str(fixtures.ROOT/'bin/todo')]]
        if shutil.which('pwsh'):
            commands.append(['pwsh', '-NoProfile', '-NoLogo', '-File', str(fixtures.ROOT/'bin/todo.ps1')])
        expected = self.goal['notes']
        for command in commands:
            with self.subTest(command=command[0]):
                master, slave = pty.openpty()
                try:
                    p = subprocess.run([*command, '--project', str(self.dots), 'note', 'work', '--editor'],
                                       cwd=self.home, env=env, stdin=slave, stdout=slave, stderr=slave, timeout=30)
                    self.assertEqual(p.returncode, 0)
                finally:
                    os.close(slave)
                    os.close(master)
                expected = expected.rstrip('\n') + '\n\nTyped from Neovim\nNext line'
                self.assertEqual(Goals(scope()).find('work')['notes'], expected)
        self.assertFalse(list(self.home.glob('dots-todo-*')))


if __name__ == '__main__':
    unittest.main()
