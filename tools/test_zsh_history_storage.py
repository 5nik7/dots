#!/usr/bin/env python3
"""Failure and writer-coordination cases for the Zsh-only Store."""
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib/dots'))
from zsh_history.records import analyze
from zsh_history.storage import HistoryStore, history_lock, snapshot


@unittest.skipUnless(os.name == 'posix', 'POSIX Zsh history only')
class HistoryStorage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / 'home'
        self.home.mkdir(mode=0o700)
        env = dict(HOME=str(self.home), ZDOTDIR=str(self.home), TMPDIR=temp.name,
                   XDG_CONFIG_HOME=temp.name+'/config', XDG_CACHE_HOME=temp.name+'/cache',
                   XDG_DATA_HOME=temp.name+'/data', XDG_STATE_HOME=temp.name+'/state',
                   TERM='dumb', PATH=os.environ['PATH'], DOTS=str(ROOT))
        for name in ('LD_PRELOAD', 'PREFIX', 'TERMUX_VERSION', 'LANG'):
            if name in os.environ:
                env[name] = os.environ[name]
        self.env = env
        sandbox = patch.dict(os.environ, env, clear=True)
        sandbox.start()
        self.addCleanup(sandbox.stop)
        self.store = HistoryStore()
        self.path = self.store.path
        self.path.touch(mode=0o600)
        self.path.write_bytes(b'echo old\n: 1700000000:0;echo old\n')
        self.before = snapshot(self.path)
        self.after = b': 1700000000:0;echo old\n'
        self.lock = self.home / '.zsh_history.LOCK'

    def clean(self):
        return self.store.publish('clean', self.before, self.after)

    def test_reject_unsafe_objects_before_reads(self):
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            snapshot(self.path)
        self.path.chmod(0o600)
        source = self.home / 'private'
        self.path.rename(source)
        for create in (lambda: self.path.symlink_to(source),
                       lambda: os.mkfifo(self.path), lambda: self.path.symlink_to('missing')):
            create()
            with self.assertRaises(ValueError):
                snapshot(self.path)
            self.path.unlink()
        self.assertEqual(source.read_bytes(), self.before.data)
        self.assertFalse(self.store.state.exists())

    def test_hardlink_refusal(self):
        other = self.home / 'second-name'
        if hasattr(os, 'link'):
            os.link(self.path, other)
        elif not shutil.which('ln') or subprocess.run(['ln', '--', self.path, other], capture_output=True).returncode:
            self.skipTest('No native hardlink support')
        with self.assertRaises(ValueError):
            snapshot(self.path)
        self.assertEqual(other.read_bytes(), self.before.data)

    def test_reject_multiple_links_without_native_hardlinks(self):
        real = Path.lstat
        def linked(path):
            st = real(path)
            if path == self.path:
                fields = list(st)
                fields[stat.ST_NLINK] = 2
                return os.stat_result(fields)
            return st
        with patch.object(Path, 'lstat', linked), self.assertRaisesRegex(ValueError, 'one link'):
            snapshot(self.path)

    def test_noop_or_changed_review(self):
        self.assertIsNone(self.store.publish('clean', self.before, self.before.data))
        self.assertFalse(self.store.state.exists())
        for data in (self.before.data+b'append\n', self.before.data):
            self.path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'changed after review'):
                self.clean()
            self.assertEqual(self.path.read_bytes(), data)
            self.assertFalse(self.store.state.exists())

    def test_live_zsh_and_dots_locks_are_not_stolen(self):
        self.lock.symlink_to('/pid-123/host-test')
        with self.assertRaisesRegex(ValueError, 'busy'):
            self.clean()
        self.assertTrue(self.lock.is_symlink())
        self.lock.unlink()
        with history_lock(self.path):
            with self.assertRaisesRegex(ValueError, 'busy'):
                self.clean()
            self.assertTrue(self.lock.is_file())
        self.assertFalse(self.lock.exists())
        self.assertEqual(snapshot(self.path), self.before)

    def test_lost_lock_or_modified_staging_aborts_before_publication(self):
        for change in ('lock', 'staging'):
            def sabotage(row, expected):
                if change == 'lock':
                    self.lock.unlink()
                    self.lock.write_bytes(b'unrelated')
                else:
                    Path(row['temp']).write_bytes(b'substituted\n')
                original(row, expected)
            original = self.store.replace_private
            with patch.object(self.store, 'replace_private', side_effect=sabotage):
                with self.assertRaises(ValueError):
                    self.clean()
            self.assertEqual(self.path.read_bytes(), self.before.data)
            if change == 'lock':
                self.assertEqual(self.lock.read_bytes(), b'unrelated')
                self.lock.unlink()

    def test_failed_finalize_restores_backup_with_no_missing_name(self):
        normal = self.store.save
        def fail(doc):
            if doc['status'] == 'complete':
                self.assertEqual(self.path.read_bytes(), self.after)
                raise OSError('simulated write failure')
            normal(doc)
        with patch.object(self.store, 'save', side_effect=fail):
            with self.assertRaises(OSError):
                self.clean()
        self.assertEqual(self.path.read_bytes(), self.before.data)
        self.assertFalse(self.lock.exists())
        self.assertEqual(self.store.transactions(), [])
        self.assertEqual(list(self.home.glob('*.dots-*')), [])

    def test_failed_preparation_removes_partial_private_payloads(self):
        def fail(source, dest):
            dest.write_bytes(self.before.data[:4])
            raise OSError('interrupted backup')
        with patch('transactions.copy_object', side_effect=fail), self.assertRaises(OSError):
            self.clean()
        self.assertEqual(snapshot(self.path), self.before)
        self.assertFalse(list(self.store.root.glob('*/0-*')))
        self.assertEqual(self.store.transactions(), [])

    def test_private_modes_and_damaged_payload_refusal(self):
        old = os.umask(0o022)
        try:
            key = self.clean()
        finally:
            os.umask(old)
        for path in self.store.state.rglob('*'):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700 if path.is_dir() else 0o600)
        current = snapshot(self.path)
        original = self.store.payload(key, 0, 'before')
        self.assertEqual(original.read_bytes(), self.before.data)
        original.write_bytes(b'damaged\n')
        with self.assertRaisesRegex(ValueError, 'verification'):
            self.store.undo_bytes(key, current)
        self.assertEqual(current, snapshot(self.path))

    def test_suffix_must_be_complete(self):
        key = self.clean()
        self.path.write_bytes(self.after + b'incomplete\\\n')
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self.store.undo_bytes(key, snapshot(self.path))

    def test_undo_an_empty_publication_with_new_appends(self):
        self.path.write_bytes(b'!!!\n')
        key = self.store.publish('clean', snapshot(self.path), b'')
        with self.path.open('ab') as out:
            out.write(b'echo new\n')
        current = snapshot(self.path)
        restored, size = self.store.undo_bytes(key, current)
        self.assertEqual(restored, b'!!!\necho new\n')
        self.assertEqual(size, len(b'echo new\n'))
        self.store.publish('undo', current, restored)
        with self.assertRaisesRegex(ValueError, 'verified appends'):
            self.store.undo_bytes(key, snapshot(self.path))

    def test_replacement_is_not_an_append_even_if_contents_match(self):
        key = self.clean()
        replacement = self.home / 'new-file'
        replacement.touch(mode=0o600)
        replacement.write_bytes(self.after + b'echo unrelated\n')
        os.replace(replacement, self.path)
        with self.assertRaisesRegex(ValueError, 'verified appends'):
            self.store.undo_bytes(key, snapshot(self.path))

    @unittest.skipUnless(shutil.which('zsh'), 'Zsh unavailable')
    def test_two_shared_zsh_shells_and_append_during_review(self):
        from zsh_interactive import Session
        shells = []
        try:
            for i in range(2):
                env = dict(self.env, PS1='__SHELL_READY__', TERM='xterm')
                session = Session(env, self.home, [shutil.which('zsh'), '-dfi'])
                shells.append(session)
                session.log = self.home / f'pty{i}.log'
                session.wait(b'__SHELL_READY__', timeout=12)
                session.send('source "$DOTS/shells/zsh/options.zsh"\r')
                session.wait(b'__SHELL_READY__', timeout=12)
            reviewed = snapshot(self.path)
            shells[0].send('echo during-review\r')
            shells[0].wait(b'__SHELL_READY__', timeout=12)
            with self.assertRaisesRegex(ValueError, 'changed after review'):
                self.store.publish('clean', reviewed, self.after)
            current = snapshot(self.path)
            analysis = analyze(current.data)
            self.assertTrue(analysis.selected)
            self.store.publish('clean', current, analysis.render(analysis.selected))
            for i, session in enumerate(shells):
                session.send(f'echo later-{i}\r')
                session.wait(b'__SHELL_READY__', timeout=12)
                session.send(' exit\r')
                session.process.wait(timeout=12)
            commands = [e.text for e in analyze(self.path.read_bytes()).entries]
            self.assertEqual(commands.count('echo old'), 1)
            for cmd in ('echo during-review', 'echo later-0', 'echo later-1'):
                self.assertIn(cmd, commands)
        finally:
            for session in shells:
                session.close()


if __name__ == '__main__':
    unittest.main()
