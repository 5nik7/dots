#!/usr/bin/env python3
"""Exercise the server bar worker in owned cache roots and private tmux servers."""
import importlib.util
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

import test_tmux_status as fixtures


SCRIPT = fixtures.REPO / 'config/tmux/bar-control.py'
SPEC = importlib.util.spec_from_file_location('bar_control', SCRIPT)
bars = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bars)


@unittest.skipUnless(os.name == 'posix', 'tmux worker is POSIX-only')
class Bars(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.TmuxStatus('test_layout_and_template_ownership')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        env = patch.dict(os.environ, self.fixture.env, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_disabled_idle_and_waiting_skip_process_scans(self):
        with patch.object(bars.status, 'query') as query, patch.object(bars.status, 'processes') as scan, \
                patch.object(bars.gitmux, 'repository') as repo:
            for spinner, attached, flags in ((0, 1, '1 0 1'), (1, 0, '1 0 0'), (1, 1, '0 0 0'),
                                             (1, 1, '1 1 0'), (1, 1, '0 1 0')):
                query.return_value = (f'on\n@dots-agent-spinner {spinner}\n@dots-codex-frame \n'
                                      f'$2 {attached} on 0 0 1 @1 %1 23 {flags}\t/tmp/fake\n').encode()
                self.assertEqual(bars.changes('fixture', time.monotonic() + 1),
                                 ([['set-option', '-guq', '@dots-codex-frame']], False))
            self.assertEqual(query.call_count, 5)
            scan.assert_not_called()
            repo.assert_not_called()

    def test_git_only_on_selected_attached_pane_and_owned_status(self):
        snapshot = (b'2\n@dots-git-row 1\n'
                    b'$1 1 2 0 0 1 @0 %0 14 0 0 0\t/tmp/project\n'
                    b'$1 1 2 0 0 0 @0 %1 15 0 0 0\t/tmp/other\n'
                    b'$2 0 3 1 0 1 @0 %0 14 0 0 0\t/tmp/project\n'
                    b'$3 1 2 0 0 1 @1 %4 16 0 0 0\t/tmp/project\n'
                    b'$4 1 2 1 0 1 @2 %5 17 0 0 0\t/tmp/project\n'
                    b'$5 1 off 1 0 1 @3 %6 18 0 0 0\t/tmp/project\n')
        with patch.object(bars.status, 'query', side_effect=[snapshot, b'$3\n']), \
                patch.object(bars.gitmux, 'repository', return_value=['owned']) as repo:
            commands, moving = bars.changes('fixture', time.monotonic() + 1)
            self.assertFalse(moving)
            repo.assert_called_once_with('/tmp/project')
            self.assertEqual(commands, [['set-option', '-uqt', '$2', '@dots-git-visible'],
                                        ['set-option', '-ut', '$2', 'status'],
                                        ['set-option', '-t', '$4', 'status', '3'],
                                        ['set-option', '-uqt', '$5', '@dots-git-visible'],
                                        ['set-option', '-ot', '$1', 'status', '3'],
                                        ['set-option', '-t', '$1', '@dots-git-visible', '1']])

    def test_native_inspection_requires_a_visible_attached_client(self):
        inventory = (b'G $1 101 80 40 10 5\n'
                     b'$1 1 off 0 0 1 @0 %0 14 0 0 0\t/tmp/hidden\n'
                     b'$2 0 3 1 0 1 @1 %1 15 0 0 0\t/tmp/detached\n'
                     b'$3 1 2 0 0 1 @2 %2 16 0 0 0\t/tmp/no-client\n')
        with patch.object(bars,'display',bars.native.Display()), patch.object(bars.status,'query') as query, \
                patch.object(bars.native,'observe') as probe, patch.object(bars.gitmux,'repository') as legacy:
            for provider in (b'native', b'off'):
                query.return_value = b'2\n@dots-git-provider '+provider+b'\n'+inventory
                commands, _ = bars.changes('fixture', time.monotonic()+1)
                self.assertIn(['set-option','-ut','$2','status'],commands)
                probe.assert_not_called()
                legacy.assert_not_called()

    @unittest.skipUnless(fixtures.TMUX, 'tmux required')
    def test_spinner_resumes_after_poll_and_liveness_timeout(self):
        _, command = self.fixture.server('busy')
        # Stop the loop after one recovered frame. Use the private server's
        # socket and real worker lock, without depending on scheduling delays.
        with patch.object(bars, 'changes', side_effect=[TimeoutError(), ([], True)]), \
                patch.object(bars.status, 'query', side_effect=[TimeoutError(), b'']) as query, \
                patch.object(bars.time, 'sleep', side_effect=[None, StopIteration]):
            with self.assertRaises(StopIteration):
                bars.watch(command[2])
        probe, update = query.call_args_list
        self.assertEqual(probe.args[2], ['display-message', '-p', '#{pid}'])
        self.assertEqual(update.args[2], ['set-option', '-g', '@dots-codex-frame', ''])

    @unittest.skipUnless(fixtures.TMUX and sys.platform in ('linux', 'android') and Path('/proc/self/stat').exists(),
                         'Linux/Termux, procfs and tmux required')
    def test_private_server_git_spinner_reload_and_exit(self):
        inner, command = self.fixture.server('bars')
        outer, _ = self.fixture.server('viewer', termux=False)
        workspace = self.fixture.home / 'project ü'
        (workspace / '.git').mkdir(parents=True)
        (workspace / '.git/HEAD').write_text('ref: refs/heads/main\n')
        inner('set-option', '-g', '@dots-git-row', '1', ';', 'set-option', '-g', '@dots-agent-spinner', '1')
        inner('set-option', '-g', 'status-interval', '0', ';', 'set-option', '-g', 'status-position', 'top',
              ';', 'set-option', '-g', 'status-format[0]', '#{@dots-codex-frame}')
        script = shlex.join([sys.executable, '-B', '-c',
                             'import ctypes,time; ctypes.CDLL(None).prctl(15,b"codex",0,0,0);time.sleep(90)'])
        pane = inner('new-window', '-P', '-F', '#{pane_id}', '-c', str(workspace), 'exec ' + script)
        inner('select-pane', '-t', pane, '-T', 'fixture | Thinking')
        outer('new-session', '-d', '-s', 'viewer', shlex.join(
            ['env', '-u', 'TMUX', '-u', 'TMUX_PANE', *command, 'attach-session', '-t', 'fixture']))
        args = [sys.executable, '-B', str(SCRIPT), command[2]]
        worker = subprocess.Popen(args, cwd=self.fixture.home, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        def await_status(expected, animation=False):
            end = time.monotonic() + 8
            seen = set()
            while time.monotonic() < end:
                self.assertIsNone(worker.poll())
                view = inner('display-message', '-p', '-t', 'fixture',
                             '#{status}/#{@dots-git-visible}/#{@dots-codex-frame}')
                rows, _, frame = view.rpartition('/')
                if rows == expected:
                    if animation and frame:
                        self.assertIn(frame, '')
                        # Confirm actual redraws without a forced status refresh.
                        rendered = outer('capture-pane', '-p', '-t', 'viewer')
                        seen.update(set(rendered).intersection(''))
                    if len(seen) == 6 or not animation and not frame:
                        return
                time.sleep(.05)
            self.fail(f'expected {expected}, got {view}, frames {len(seen)}')

        try:
            await_status('2/1', True)
            duplicate = subprocess.run(args, cwd=self.fixture.home, capture_output=True, timeout=5)
            self.assertEqual((duplicate.returncode, duplicate.stdout, duplicate.stderr), (0, b'', b''))
            inner('set-option', '-g', 'status', '2', ';', 'select-pane', '-t', pane, '-T', 'Waiting | Working')
            await_status('3/1')
            inner('set-option', '-g', '@dots-git-row', '0', ';', 'select-pane', '-t', pane,
                  '-T', 'Working | Waiting for background terminal…')
            await_status('2/')
            # A session-specific setting equal to the global base still belongs to its user.
            inner('set-option', '-t', 'fixture', 'status', '2', ';', 'set-option', '-g', '@dots-git-row', '1')
            inner('select-pane', '-t', pane, '-T', 'Working')
            await_status('2/', True)
            inner('set-option', '-ut', 'fixture', 'status', ';', 'set-option', '-g', '@dots-agent-spinner', '0')
            await_status('3/1')
            inner('select-window', '-t', 'fixture:0')
            await_status('2/')
            inner('select-window', '-t', 'fixture:1')
            await_status('3/1')
            inner('detach-client', '-s', 'fixture')
            await_status('2/')
            inner('kill-server')
            self.assertEqual(worker.communicate(timeout=5), (b'', b''))
            self.assertEqual(worker.returncode, 0)
        finally:
            if worker.poll() is None:
                worker.kill()
                worker.communicate()


if __name__ == '__main__':
    unittest.main()
