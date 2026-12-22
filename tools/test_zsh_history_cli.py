#!/usr/bin/env python3
"""Zsh history command contracts in private homes with synthetic records only."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

from public_fixture import copy_public_tree


ROOT = Path(__file__).resolve().parents[1]
ROUTE = ('zsh', 'history')
POSIX = os.name == 'posix'
PICK = b'Selection > '
APPROVE = b'[y/N] '
SECRET = b'FIXTURE_PRIVATE_VALUE'
FIRST = b': 1700000000:1;echo ' + SECRET + b'\n'
MIDDLE = b': 1700000001:0;echo retained\n'
LAST = b': 1700000002:2;echo ' + SECRET + b'\n'
ORIGINAL = FIRST + MIDDLE + LAST


class HistoryCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        checkout = tempfile.TemporaryDirectory(prefix='dots history CLI ')
        cls.addClassCleanup(checkout.cleanup)
        cls.repo = Path(checkout.name) / 'fixture repo ü'
        cls.lib = cls.repo / 'lib/dots'
        copy_public_tree(ROOT / 'lib/dots', cls.lib, repo=ROOT, fixture=cls.repo,
                         exclude=('__pycache__',))
        (cls.repo / 'bin').mkdir()
        for script in (ROOT / 'bin/dots', *ROOT.glob('bin/dots-zsh*')):
            shutil.copy2(script, cls.repo / 'bin' / script.name)
        (cls.repo / 'default').mkdir()
        shutil.copy2(ROOT / 'default/config.json', cls.repo / 'default/config.json')
        cls.native = [sys.executable, '-B', str(cls.lib / 'cli.py')]
        cls.frontends = [cls.native]
        if POSIX:
            bash = shutil.which('bash')
            if not bash:
                raise RuntimeError('Bash is required for the POSIX dispatcher checks')
            cls.bash = [bash, str(cls.repo / 'bin/dots')]
            cls.frontends.append(cls.bash)
            # Supply interpreters only. Installed Gum/FZF must not change the picker.
            for name, executable in (('bash', bash), ('python3', sys.executable)):
                (cls.repo / 'bin' / name).symlink_to(executable)

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='dots history test ')
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.home = base / '-home ü'
        self.home.mkdir(mode=0o700)
        self.history = self.home / '.zsh_history'
        self.state = base / 'state'
        self.env = dict(HOME=str(self.home), ZDOTDIR=str(self.home), USERPROFILE=str(self.home),
                        DOTS=str(self.repo), PATH=str(self.repo / 'bin'), TERM='dumb',
                        APPDATA=str(base / 'Roaming'), LOCALAPPDATA=str(base / 'Local'),
                        TMPDIR=str(base), TEMP=str(base), TMP=str(base),
                        XDG_CONFIG_HOME=str(base / 'config'), XDG_STATE_HOME=str(self.state),
                        XDG_DATA_HOME=str(base / 'data'), XDG_CACHE_HOME=str(base / 'cache'),
                        XDG_RUNTIME_DIR=str(base), PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1',
                        DOTS_COLOR='never', DOTS_ICONS='never', DOTS_PROGRESS='never')
        for key in ('LD_PRELOAD', 'SystemRoot', 'SYSTEMROOT', 'SystemDrive', 'WINDIR',
                    'COMSPEC', 'PATHEXT'):
            if key in os.environ:
                self.env[key] = os.environ[key]

    def seed(self, data=ORIGINAL):
        self.history.touch(mode=0o600)
        self.history.write_bytes(data)

    def cli(self, command, *args, refuse=False, **env):
        process = subprocess.run([*command, *args], cwd=self.home, env=dict(self.env, **env),
                                 input=b'\ny\n', capture_output=True, timeout=20)
        self.assertNotIn(SECRET, process.stdout + process.stderr)
        if refuse:
            self.assertNotEqual(process.returncode, 0, args)
            self.assertTrue(process.stderr, args)
            self.assertNotIn(b'Traceback', process.stderr)
            return process.stderr
        self.assertEqual(process.returncode, 0, (args, process.stdout, process.stderr))
        return process.stdout

    def report(self, command, *args):
        output = self.cli(command, *ROUTE, *args, '--json', DOTS_COLOR='always',
                          DOTS_ICONS='always', DOTS_PROGRESS='always')
        self.assertNotIn(b'\x1b', output)
        doc = json.loads(output)
        self.assertEqual(doc['schema'], 1)
        return doc

    def test_static_discovery_and_help(self):
        for command in self.frontends:
            with self.subTest(command=command):
                self.cli(command, 'commands', '--check')
                commands = self.cli(command, 'commands')
                for action in ('clean', 'backups', 'undo', 'recover'):
                    self.assertIn(f'zsh history {action}'.encode(), commands)
                help_text = self.cli(command, 'help', *ROUTE)
                self.assertIn(b'--ignore-trailing-whitespace', help_text)
                self.assertIn(b'--json', help_text)
        self.assertFalse(self.history.exists())
        self.assertFalse(self.state.exists())

    def candidates(self, shell, *words):
        if shell in ('bash', 'zsh', 'fish'):
            output = self.cli(self.bash, '__complete', shell, str(len(words)), '--', 'dots', *words)
            return {line.split('\t')[1] for line in output.decode().splitlines()
                    if line.startswith('candidate\t')}
        command = [sys.executable, '-B', str(self.lib / 'native_completion.py')]
        output = self.cli(command, '--complete', shell, 'dots', *words)
        return {item['value'] for item in json.loads(output)}

    def test_completion_without_history_access(self):
        # An unreadable-as-file target must not interfere with static discovery.
        self.history.mkdir()
        shells = ['nu', 'xonsh', 'powershell']
        if POSIX:
            shells += ['bash', 'zsh', 'fish']
        for shell in shells:
            with self.subTest(shell=shell):
                self.assertIn('history', self.candidates(shell, 'zsh', 'h'))
                self.assertTrue({'clean', 'backups', 'undo', 'recover'} <=
                                self.candidates(shell, *ROUTE, ''))
                self.assertIn('--json', self.candidates(shell, *ROUTE, 'backups', '--j'))
                flags = self.candidates(shell, *ROUTE, 'clean', '--')
                self.assertIn('--ignore-trailing-whitespace', flags)
                self.assertNotIn('--yes', flags)
        self.assertFalse(self.state.exists())

    def test_native_windows_declines_history_access(self):
        self.seed()
        # Retain the real native controller and only substitute platform evidence.
        probe = '''import runpy, sys
sys.path.insert(0, sys.argv.pop(1))
import platform_info
windows = platform_info.detect(system='Windows')
platform_info.detect = lambda **kwargs: windows
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name='__main__')
'''
        command = [sys.executable, '-B', '-c', probe, str(self.lib), str(self.lib / 'cli.py')]
        error = self.cli(command, *ROUTE, '--json', refuse=True)
        self.assertIn(b'windows', error.lower())
        self.assertEqual(self.history.read_bytes(), ORIGINAL)
        self.assertFalse(self.state.exists())

    @unittest.skipUnless(POSIX, 'History storage is a POSIX Zsh capability')
    def test_scan_counts_literal_records_without_writes(self):
        data = ORIGINAL + "echo 'café\\\nsecond line'\n".encode()
        self.seed(data)
        for command in self.frontends:
            with self.subTest(command=command):
                doc = self.report(command)
                self.assertEqual([doc[k] for k in ('entries', 'selected', 'remaining')], [4, 1, 3])
                self.assertEqual(doc['reasons']['duplicate'], 1)
                self.assertEqual(doc['multiline'], 1)
                self.assertEqual(doc['unicode'], 1)
                self.assertEqual(self.report(command, 'backups')['transactions'], [])
                self.assertNotIn('café'.encode(), self.cli(command, *ROUTE))
        self.assertEqual(self.history.read_bytes(), data)
        self.assertFalse(self.state.exists())

    @unittest.skipUnless(POSIX, 'History storage is a POSIX Zsh capability')
    def test_whitespace_comparison_requires_opt_in(self):
        data = b'echo command \necho command\n'
        self.seed(data)
        for command in self.frontends:
            doc = self.report(command)
            self.assertEqual(doc['selected'], 0)
            relaxed = self.report(command, '--ignore-trailing-whitespace')
            self.assertEqual(relaxed['selected'], 1)
            self.assertEqual(relaxed['reasons']['trailing'], 1)
        self.assertEqual(self.history.read_bytes(), data)
        self.assertFalse(self.state.exists())

    def test_clean_refuses_redirected_approval(self):
        self.seed()
        for command in self.frontends:
            for extra in ((), ('--yes',), ('--json',)):
                with self.subTest(command=command, extra=extra):
                    self.cli(command, *ROUTE, 'clean', *extra, refuse=True)
        self.assertEqual(self.history.read_bytes(), ORIGINAL)
        self.assertFalse(self.state.exists())

    @unittest.skipUnless(POSIX, 'History storage is a POSIX Zsh capability')
    def test_malformed_input_and_invalid_ids_cannot_write(self):
        for data in (FIRST + SECRET + b'\xff\n', FIRST + SECRET + b'\\\n'):
            self.seed(data)
            for command in self.frontends:
                self.cli(command, *ROUTE, '--json', refuse=True)
            self.assertEqual(self.history.read_bytes(), data)
        self.seed()
        for action in ('undo', 'recover'):
            # Use a terminal so the noninteractive gate cannot mask ID validation.
            error = self.terminal(action, '../bad-id', native=True, steps=(), code=1)
            self.assertIn(b'transaction ID', error)
        self.assertEqual(self.history.read_bytes(), ORIGINAL)
        self.assertFalse(self.state.exists())

    def terminal(self, *action, steps, code=0, width=80, term='dumb', native=False):
        from test_theme_picker import Picker
        command = self.native if native else self.bash
        script = 'exec ' + shlex.join([*command, *ROUTE, *action])
        output = Picker.terminal(self, script, steps=steps, code=code, width=width,
                                 env=dict(self.env, TERM=term, COLUMNS=str(width)))
        self.assertNotIn(SECRET, output)
        self.assertNotIn(b'Traceback', output)
        return output

    @unittest.skipUnless(POSIX, 'Requires a private POSIX PTY')
    def test_cancel_and_decline_preserve_history(self):
        self.seed()
        for width in (40, 80, 120):
            with self.subTest(width=width):
                output = self.terminal('clean', steps=((PICK, b'q\n'),), code=130, width=width)
                self.assertNotIn(b'\x1b', output)
        self.terminal('clean', steps=((PICK, b'\n'), (APPROVE, b'\n')), code=130)
        self.assertEqual(self.history.read_bytes(), ORIGINAL)
        self.assertFalse(self.state.exists())

    @unittest.skipUnless(POSIX, 'Requires a private POSIX PTY')
    def test_reveal_is_explicit_and_escapes_terminal_input(self):
        shown = b'REVEALED_ONLY'
        self.seed(ORIGINAL + b'echo ' + shown + b'\x1b[2J$(>should-not-exist)\n')
        hidden = self.terminal('clean', steps=((PICK, b'r 4\n'), (PICK, b'q\n')), code=130)
        self.assertNotIn(shown, hidden)
        out = self.terminal('clean', term='xterm-256color', code=130,
                            steps=((PICK, b'r 4\n'), (b'[Enter] Hide', b'\n'), (PICK, b'q\n')))
        revealed, after = out.split(b'[Enter] Hide', 1)
        self.assertIn(shown + b'\\x1b[2J', revealed)
        self.assertNotIn(shown, after)
        self.assertNotIn(b'\x1b[2J$(>', out)
        self.assertFalse((self.home / 'should-not-exist').exists())
        self.assertFalse(self.state.exists())

    @unittest.skipUnless(POSIX, 'Requires a private POSIX PTY')
    def test_group_and_absolute_toggle_control_what_is_removed(self):
        # The second candidate is the third history entry.
        unique = b'echo untouched\n'
        self.seed(FIRST + unique + MIDDLE + LAST + MIDDLE)
        self.terminal('clean', steps=((PICK, b'g duplicate\n'), (PICK, b'3\n'),
                                      (PICK, b'\n'), (APPROVE, b'y\n')))
        self.assertEqual(self.history.read_bytes(), FIRST + unique + LAST + MIDDLE)

    @unittest.skipUnless(POSIX and shutil.which('fzf'), 'Requires a native FZF terminal')
    def test_real_fzf_mask_reveal_group_and_final_cancel(self):
        self.seed(ORIGINAL + b'echo second\\n\x1b[2J\n')
        (self.home / 'fzf').symlink_to(shutil.which('fzf'))
        self.env['PATH'] += os.pathsep + str(self.home)
        output = self.terminal('clean', term='xterm-256color', code=130,
                               steps=((b'********', b'\x12'), (b'[Enter] Hide', b'\n'),
                                      (b'********', b'\x07'), (b'1 selected', b'\r'),
                                      (APPROVE, b'n\n')))
        self.assertIn(b'echo second', output)
        self.assertNotIn(b'echo second', output.split(b'[Enter] Hide')[-1])
        self.assertEqual(self.history.read_bytes(), ORIGINAL + b'echo second\\n\x1b[2J\n')
        self.assertFalse(self.state.exists())

    def clean(self):
        self.seed()
        self.terminal('clean', steps=((PICK, b'\n'), (APPROVE, b'y\n')))
        self.assertEqual(self.history.read_bytes(), MIDDLE + LAST)
        self.assertEqual(self.history.stat().st_mode & 0o777, 0o600)
        rows = self.report(self.bash, 'backups')['transactions']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows, self.report(self.native, 'backups')['transactions'])
        self.assertEqual(rows[0]['action'], 'clean')
        self.assertEqual(rows[0]['status'], 'complete')
        return rows[0]['id']

    @unittest.skipUnless(POSIX, 'Requires a private POSIX PTY')
    def test_undo_preserves_appended_records(self):
        identity = self.clean()
        self.terminal('clean', native=True, steps=())
        self.assertEqual(len(self.report(self.native, 'backups')['transactions']), 1)
        extra = b': 1700000003:0;echo appended\n'
        with self.history.open('ab') as stream:
            stream.write(extra)
        self.terminal('undo', identity, steps=((APPROVE, b'y\n'),))
        self.assertEqual(self.history.read_bytes(), ORIGINAL + extra)
        self.assertEqual(self.history.stat().st_mode & 0o777, 0o600)
        transactions = self.report(self.native, 'backups')['transactions']
        self.assertEqual({row['action'] for row in transactions}, {'clean', 'undo'})
        for manifest in self.state.rglob('*.json'):
            self.assertEqual(manifest.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(SECRET, manifest.read_bytes())

    @unittest.skipUnless(POSIX, 'Requires a private POSIX PTY')
    def test_undo_refuses_changed_prefix(self):
        identity = self.clean()
        changed = (MIDDLE + LAST).replace(b'retained', b'modified')
        self.history.write_bytes(changed)
        self.terminal('undo', identity, steps=(), code=1)
        self.assertEqual(self.history.read_bytes(), changed)

    @unittest.skipUnless(POSIX, 'Requires a private POSIX PTY')
    def test_recover_interrupted_clean_from_backup_listing(self):
        self.seed()
        crash = '''import os, sys
sys.path.insert(0, sys.argv[1])
from zsh_history.records import analyze
from zsh_history.storage import HistoryStore, snapshot
class Interrupted(HistoryStore):
    def replace_private(self, entry, expected):
        super().replace_private(entry, expected)
        os._exit(77)
store = Interrupted()
src = snapshot(store.path)
review = analyze(src.data)
store.publish('clean', src, review.render(review.selected))
'''
        child = subprocess.run([sys.executable, '-B', '-c', crash, str(self.lib)],
                               cwd=self.home, env=self.env, capture_output=True, timeout=20)
        self.assertEqual(child.returncode, 77, child.stderr)
        self.assertEqual(self.history.read_bytes(), MIDDLE + LAST)
        pending, = self.report(self.native, 'backups')['transactions']
        self.assertEqual(pending['status'], 'applying')
        self.terminal('recover', pending['id'], native=True, steps=((APPROVE, b'y\n'),))
        self.assertEqual(self.history.read_bytes(), ORIGINAL)
        self.assertFalse((self.home / '.zsh_history.LOCK').exists())
        self.assertEqual(self.report(self.bash, 'backups')['transactions'], [])


if __name__ == '__main__':
    unittest.main()
