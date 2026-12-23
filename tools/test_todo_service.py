#!/usr/bin/env python3
"""Todo service tests use temporary state, Codex settings and inert managers."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib/dots'))
import todo_service as service


class Service(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='todo service ü ')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.config = self.home / 'config'
        self.state = self.home / 'state'
        self.hooks = self.home / 'codex home/hooks.json'
        self.worker = self.home / '-source $10%/todo_worker.py'
        self.worker.parent.mkdir()
        self.worker.write_text('raise SystemExit("must never be run")')
        self.calls = []
        self.environment = dict(HOME=str(self.home), USERPROFILE=str(self.home), DOTS=str(self.home),
                                CODEX_HOME=str(self.hooks.parent), XDG_CONFIG_HOME=str(self.config),
                                XDG_STATE_HOME=str(self.state), XDG_DATA_HOME=str(self.home / 'data'),
                                XDG_CACHE_HOME=str(self.home / 'cache'), CODEX_AUTH_TOKEN='secret-value',
                                TMPDIR=str(self.home), TEMP=str(self.home), TMP=str(self.home))
        self.enterContext(patch.dict(os.environ, self.environment, clear=True))
        self.enterContext(patch.object(service, 'WORKER', self.worker))
        self.platform = self.enterContext(patch.object(service, 'detect', return_value={'platform': 'linux'}))
        self.which = self.enterContext(patch.object(service.shutil, 'which', return_value=None))
        self.run = self.enterContext(patch.object(service, '_run', side_effect=AssertionError('unexpected manager')))
        self.enterContext(patch.object(service.subprocess, 'run', side_effect=AssertionError('real process')))
        self.assertFalse(service.hooks_enabled())

    def apply(self, action):
        return service.manage(action, yes=True)

    def test_preview_no_storage_and_approval(self):
        for action in ('enable', 'disable', 'uninstall', 'start', 'stop'):
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, 'yes'):
                service.manage(action)
        for action in ('status', 'enable', 'disable', 'uninstall'):
            result = service.manage(action, dry_run=True, yes=True)
            self.assertEqual(result['backend'], 'foreground')
            self.assertIn('todo service foreground', result['guidance'])
            self.assertNotIn('secret-value', json.dumps(result))
            self.assertIsNone(result['transaction'])
        self.assertFalse(self.state.exists())
        self.assertFalse(self.config.exists())
        self.assertFalse(self.hooks.parent.exists())

    def test_hooks_retain_existing_and_remove_exactly(self):
        self.hooks.parent.mkdir()
        other = {'hooks': [{'type': 'command', 'command': 'old attention hook'}]}
        doc = {'description': 'keep this', 'hooks': {'Stop': [other], 'PostToolUse': [other]}}
        original = json.dumps(doc).encode() + b'\r\n'
        self.hooks.write_bytes(original)
        config = self.hooks.with_name('config.toml')
        config.write_bytes(b'notify = ["private", "secret-value"]\n')
        result = self.apply('enable')
        self.assertTrue(service.hooks_enabled())
        self.assertEqual(result['status'], 'complete')
        self.assertTrue(result['transaction'])
        self.assertEqual(result['hook_trust'], 'review /hooks')
        installed = json.loads(self.hooks.read_text())
        self.assertEqual(set(installed['hooks']), set(service.EVENTS))
        self.assertEqual(installed['hooks']['Stop'][0], other)
        self.assertEqual(installed['hooks']['PostToolUse'][0], other)
        self.assertEqual(installed['hooks']['PostToolUse'][1]['matcher'], '^update_plan$')
        command = installed['hooks']['Stop'][1]['hooks'][0]['command']
        self.assertIn(str(self.worker), command)
        self.assertIn('XDG_STATE_HOME=' + service.shlex.quote(str(self.state)), command)
        self.assertIn('CODEX_HOME=' + service.shlex.quote(str(self.hooks.parent)), command)
        self.assertTrue(command.endswith(' hook'))
        self.assertNotIn('secret-value', json.dumps(result) + self.hooks.read_text() + service._receipt().read_text())
        self.assertEqual(self.apply('enable')['status'], 'unchanged')
        self.assertEqual(self.apply('disable')['status'], 'complete')
        self.assertFalse(service.hooks_enabled())
        self.assertEqual(self.apply('disable')['status'], 'unchanged')
        self.assertFalse(service.manage('status')['enabled'])
        self.assertTrue(self.apply('enable')['enabled'])
        self.assertFalse(self.apply('uninstall')['installed'])
        self.assertEqual(self.hooks.read_bytes(), original)
        self.assertEqual(config.read_bytes(), b'notify = ["private", "secret-value"]\n')
        self.assertFalse(service._receipt().exists())
        self.assertEqual(self.apply('uninstall')['status'], 'unchanged')

    def test_unrelated_post_install_changes_survive(self):
        self.apply('enable')
        data = json.loads(self.hooks.read_text())
        extra = {'hooks': [{'type': 'command', 'command': 'new attention hook'}]}
        data['hooks']['Interrupt'].insert(0, extra)
        self.hooks.write_text(json.dumps(data))
        self.apply('uninstall')
        self.assertEqual(json.loads(self.hooks.read_text()), {'hooks': {'Interrupt': [extra]}})

    def test_owned_hook_drift_and_duplicate_keys_refused(self):
        self.hooks.parent.mkdir()
        self.hooks.write_text('{"hooks": {}, "hooks": {}}')
        with self.assertRaises(ValueError):
            self.apply('enable')
        self.assertFalse(self.state.exists())
        self.hooks.write_text('{}')
        self.apply('enable')
        data = json.loads(self.hooks.read_text())
        data['hooks']['Stop'][0]['hooks'][0]['timeout'] = 7
        self.hooks.write_text(json.dumps(data))
        before = self.hooks.read_bytes()
        for action in ('enable', 'disable', 'uninstall'):
            with self.assertRaisesRegex(ValueError, 'hook'):
                self.apply(action)
        self.assertEqual(before, self.hooks.read_bytes())

    @unittest.skipIf(os.name == 'nt', 'POSIX symlink fixture')
    def test_linked_hook_refused(self):
        self.hooks.parent.mkdir()
        self.hooks.symlink_to(self.home / 'missing')
        with self.assertRaises(ValueError):
            self.apply('enable')
        self.assertFalse(self.state.exists())
        self.assertTrue(self.hooks.is_symlink())

    @unittest.skipIf(os.name == 'nt', 'POSIX hard link fixture')
    def test_hardlinked_hook_refused(self):
        self.hooks.parent.mkdir()
        other = self.hooks.parent / 'other'
        other.write_text('{}')
        if hasattr(os, 'link'):
            os.link(other, self.hooks)
        else:
            # Termux's Python omits os.link. Supply the same metadata boundary.
            self.hooks.write_text('{}')
            lstat = Path.lstat
            def linked(path):
                result = lstat(path)
                if path == self.hooks:
                    result = os.stat_result((*result[:3], 2, *result[4:]))
                return result
            self.enterContext(patch.object(Path, 'lstat', linked))
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            self.apply('enable')
        self.assertFalse(self.state.exists())
        self.assertEqual(other.read_text(), '{}')

    def test_changed_inputs_abort_before_setup(self):
        original = service.Store.apply
        def interpose(store, *args, **kwargs):
            self.hooks.parent.mkdir()
            self.hooks.write_text('{"changed": true}')
            return original(store, *args, **kwargs)
        with patch.object(service.Store, 'apply', interpose), self.assertRaisesRegex(ValueError, 'changed'):
            self.apply('enable')
        self.assertFalse(service.hooks_enabled())
        self.assertEqual(self.hooks.read_text(), '{"changed": true}')

    def systemd(self, fail=False):
        self.unit = self.config / 'systemd/user/dots-todo-sync.service'
        self.registration = self.unit.parent / 'default.target.wants' / self.unit.name
        self.which.return_value = '/fixture/systemctl'
        self.running = False
        def run(argv, **kwargs):
            self.assertEqual(argv[:2], ['/fixture/systemctl', '--user'])
            if argv[2] == 'show':
                load = 'loaded' if self.unit.exists() else 'not-found'
                active = 'active' if self.running else 'inactive'
                return 0, 'LoadState=' + load + '\nActiveState=' + active
            self.calls.append(argv[2])
            if argv[2] == 'start':
                if fail:
                    raise ValueError('start failed')
                self.running = True
            elif argv[2] == 'stop':
                self.running = False
            return 0, ''
        self.run.side_effect = run

    @unittest.skipIf(os.name == 'nt', 'Linux/WSL link fixture')
    def test_systemd_enable_start_stop_disable_uninstall(self):
        self.systemd()
        self.platform.return_value = {'platform': 'wsl'}
        plan = service.manage('enable', dry_run=True)
        self.assertEqual(plan['status'], 'planned')
        self.assertIn(str(self.registration), plan['changes'])
        self.assertFalse(self.calls)
        self.assertFalse(self.state.exists())
        self.assertTrue(self.apply('enable')['running'])
        self.assertEqual(self.calls, ['daemon-reload', 'start'])
        self.assertIn('$$10%%', self.unit.read_text())
        self.assertIn('CODEX_HOME=', self.unit.read_text())
        self.assertEqual(self.registration.resolve(), self.unit)
        self.assertEqual(self.apply('enable')['status'], 'unchanged')
        self.assertEqual(self.apply('stop')['enabled'], True)
        self.assertFalse(service.manage('status')['running'])
        self.assertTrue(self.apply('start')['running'])
        self.assertFalse(self.apply('disable')['enabled'])
        self.assertFalse(self.registration.is_symlink())
        self.assertTrue(self.unit.exists())
        self.apply('uninstall')
        self.assertFalse(self.hooks.exists())
        self.assertFalse(self.unit.exists())
        self.assertFalse(service._receipt().exists())

    @unittest.skipIf(os.name == 'nt', 'Linux/WSL link fixture')
    def test_failed_activation_rolls_back_all_owned_files(self):
        self.systemd(fail=True)
        with self.assertRaisesRegex(ValueError, 'rolled back'):
            self.apply('enable')
        self.assertFalse(service._receipt().exists())
        self.assertFalse(self.hooks.exists())
        self.assertFalse(self.unit.exists())
        self.assertFalse(self.registration.is_symlink())
        self.assertEqual(self.calls[-1], 'daemon-reload')

    @unittest.skipIf(os.name == 'nt', 'Linux/WSL link fixture')
    def test_failed_uninstall_restores_previous_running_state(self):
        self.systemd()
        self.apply('enable')
        before = self.hooks.read_bytes()
        with patch.object(service.Store, 'apply', side_effect=ValueError('aborted')), \
             self.assertRaisesRegex(ValueError, 'aborted'):
            self.apply('uninstall')
        self.assertEqual(self.calls[-3:], ['stop', 'daemon-reload', 'start'])
        self.assertTrue(self.running)
        self.assertEqual(before, self.hooks.read_bytes())
        self.assertTrue(service.hooks_enabled())

    def test_systemd_active_without_owner_refused(self):
        self.systemd()
        self.running = True
        with self.assertRaisesRegex(ValueError, 'Unowned'):
            self.apply('enable')
        self.assertFalse(self.calls)
        self.assertFalse(self.state.exists())

    def test_systemd_collision(self):
        self.systemd()
        self.unit.parent.mkdir(parents=True)
        self.unit.write_text('unrelated')
        with self.assertRaisesRegex(ValueError, 'modified'):
            self.apply('enable')
        self.assertFalse(self.calls)
        self.assertFalse(self.state.exists())
        self.assertEqual(self.unit.read_text(), 'unrelated')

    @unittest.skipIf(os.name == 'nt', 'Termux runit fixture')
    def test_runit_unowned_helper_and_redirected_control_refused(self):
        self.platform.return_value = {'platform': 'termux'}
        root = self.home / 'services'
        root.mkdir()
        os.environ['SVDIR'] = str(root)
        self.which.return_value = '/fixture/sv'
        directory = service.state_root() / 'todo/runit' / service.NAME
        directory.mkdir(parents=True, mode=0o700)
        with patch.object(service, 'termux_prefix', return_value='/fixture/usr'):
            helper = directory / 'finish'
            helper.write_text('Unowned finish handler')
            with self.assertRaisesRegex(ValueError, 'Unowned'):
                self.apply('enable')
            self.assertEqual(helper.read_text(), 'Unowned finish handler')
            helper.rename(self.home / 'preserved-helper')
            (directory / 'supervise').symlink_to(self.home)
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                self.apply('enable')
        self.assertFalse(self.hooks.exists())
        self.assertFalse(any(root.iterdir()))
        self.run.assert_not_called()

    @unittest.skipIf(os.name == 'nt', 'Termux runit fixture')
    def test_runit_separate_registration_and_down_marker(self):
        self.platform.return_value = {'platform': 'termux'}
        prefix = self.home / 'usr'
        os.environ.update(TERMUX_VERSION='fixture', PREFIX=str(prefix), CODEX_TERMUX_RUNIT_PORT='1234')
        root = prefix / 'var/service'
        root.mkdir(parents=True)
        os.environ['SVDIR'] = str(root)
        self.which.return_value = '/fixture/sv'
        self.running = False
        def run(argv, **kwargs):
            self.assertEqual(argv[0], '/fixture/sv')
            self.assertTrue(argv[-1].endswith('/dots-todo-sync'))
            if argv[1] == 'status':
                return 0, 'run:' if self.running else 'down:'
            self.calls.append(argv[-2])
            self.running = argv[-2] == 'start'
            return 0, ''
        self.run.side_effect = run
        link = root / 'dots-todo-sync'
        with patch.object(service, 'termux_prefix', return_value='/fixture/usr'), \
             patch.object(service.time, 'monotonic', side_effect=range(0, 1000, 10)):
            service.manage('enable', dry_run=True)
            self.assertFalse(link.is_symlink())
            self.assertFalse(self.calls)
            result = self.apply('enable')
            self.assertTrue(link.is_symlink())
            self.assertEqual(result['changes'][-1], str(link))
            self.assertTrue(os.access(link / 'run', os.X_OK))
            self.assertIn('CODEX_TERMUX_RUNIT_PORT=1234', (link / 'run').read_text())
            self.assertFalse((link / 'down').exists())
            self.assertEqual(self.apply('enable')['status'], 'unchanged')
            status = link / 'supervise'
            status.mkdir(mode=0o700)
            os.mkfifo(status / 'control', 0o600)
            os.mkfifo(status / 'ok', 0o600)
            self.apply('disable')
            self.assertTrue((link / 'down').exists())
            self.apply('start')
            self.assertTrue((link / 'down').exists())
            self.apply('uninstall')
            self.assertFalse(link.is_symlink())
            self.assertEqual(self.calls, ['start', 'stop', 'start', 'stop'])

    def test_native_task_registration_is_current_user_only(self):
        self.platform.return_value = {'platform': 'windows'}
        self.which.return_value = 'powershell.exe'
        states = {'create': '1 1', 'disable': '0 0', 'enable': '1 1', 'stop': '1 0', 'uninstall': 'absent'}
        self.task_state = 'absent'
        def run(argv, env):
            self.assertEqual(argv[0], 'powershell.exe')
            spec = json.loads(env['DOTS_TODO_TASK'])
            op = spec['op']
            if op == 'status':
                return 0, self.task_state
            self.calls.append(op)
            self.task_state = states[op]
            return 0, ''
        self.run.side_effect = run
        service.manage('enable', dry_run=True)
        self.assertFalse(self.calls)
        self.apply('enable')
        self.assertEqual(self.apply('enable')['status'], 'unchanged')
        self.apply('disable')
        self.apply('enable')
        self.apply('stop')
        self.apply('uninstall')
        self.assertEqual(self.calls, ['create', 'disable', 'enable', 'stop', 'uninstall'])
        self.assertIn('WindowsIdentity]::GetCurrent().User.Value', service._TASK)
        self.assertIn('RunLevel = 0', service._TASK)


if __name__ == '__main__':
    unittest.main()
