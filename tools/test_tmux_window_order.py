#!/usr/bin/env python3
"""Window order, focused identity and stale event checks on private tmux sockets."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib/dots'))
from tmux_window_order import reorder
from tmux_workspaces import Workspaces


@unittest.skipUnless(os.name == 'posix' and shutil.which('tmux') and shutil.which('bash'),
                     'native tmux and Bash required')
class WindowOrder(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        env = {key: os.environ[key] for key in ('PATH', 'PREFIX', 'LD_LIBRARY_PATH', 'LD_PRELOAD')
               if key in os.environ}
        env.update(HOME=str(self.root), XDG_RUNTIME_DIR=str(self.root), XDG_CONFIG_HOME=str(self.root),
                   XDG_STATE_HOME=str(self.root), XDG_CACHE_HOME=str(self.root), TMPDIR=str(self.root),
                   TERM='xterm-256color', SHELL=shutil.which('bash'), LANG='C.UTF-8')
        self.enterContext(patch.dict(os.environ, env, clear=True))
        socket = str(self.root / 'order.sock')
        base = ['tmux', '-u', '-S', socket]
        subprocess.run([*base, '-f', '/dev/null', 'new-session', '-d', '-s', 'fixture', 'sleep 120'],
                       cwd=self.root, check=True, timeout=10)
        self.addCleanup(subprocess.run, [*base, 'kill-server'], timeout=10)
        self.server = Workspaces(socket=socket)
        self.tmux = self.server.read
        self.tmux('set-option', '-g', 'base-index', '1')
        self.tmux('set-option', '-g', 'renumber-windows', 'off')
        self.tmux('set-option', '-g', '@dots-window-order', 'hierarchy')
        self.tmux('set-option', '-t', '$0:', '@dots-workspace-auto', '1')
        self.tmux('set-option', '-t', '$0:', '@dots-workspace-expected', 'fixture')

    def add(self, index, name):
        directory = self.root / name
        directory.mkdir(parents=True, exist_ok=True)
        return self.tmux('new-window', '-dP', '-F', '#{window_id}', '-t', f'$0:{index}',
                         '-c', str(directory).replace('#', '##'), 'sleep 120').strip()

    def windows(self, session='$0'):
        fmt = '#{window_index}\t#{window_id}\t#{pane_id}\t#{pane_current_path}'
        rows = self.tmux('list-windows', '-t', session, '-F', fmt).splitlines()
        return [(int(i), w, p, Path(d)) for i, w, p, d in (row.split('\t') for row in rows)]

    def selected(self):
        return self.tmux('display-message', '-p', '-t', '$0:', '#{window_id}/#{pane_id}/#{pane_pid}').strip()

    def sort(self, rows=None):
        with self.server.locked():
            return reorder(self.server, '$0', self.windows() if rows is None else rows)

    def test_parent_first_hidden_stable_ties_and_selected_pane(self):
        first = self.add(1, 'z/a')
        self.add(2, 'z')
        self.add(3, 'a')
        self.add(4, 'A')
        second = self.add(5, 'z/a')
        unusual = '.hidden ü #{pane_id} , } #(touch X)'
        self.add(6, unusual)
        self.add(7, 'z/.hidden')
        self.tmux('select-window', '-t', '$0:1')
        self.tmux('split-window', '-t', '$0:1', '-c', str(self.root / 'z/a'), 'sleep 120')
        selected = self.selected()
        self.tmux('set-hook', '-g', 'after-swap-window[80]',
                  "if-shell -F '#{!=:#{@dots-workspace-ordering},1}' { set-option -g @recursed 1 }")
        self.tmux('set-hook', '-g', 'after-swap-window[81]',
                  "if-shell -F '#{!=:#{window_id}/#{pane_id}/#{pane_pid}," + selected
                  + "}' { set-option -g @lost-focus 1 }")
        self.tmux('set-option', '-g', 'renumber-windows', 'on')
        self.assertTrue(self.sort())
        rows = self.windows()
        self.assertEqual([row[0] for row in rows], list(range(1, 9)))
        self.assertEqual([str(row[3].relative_to(self.root)) for row in rows],
                         ['.', unusual, 'A', 'a', 'z', 'z/.hidden', 'z/a', 'z/a'])
        self.assertEqual([row[1] for row in rows[-2:]], [first, second])
        self.assertEqual(self.selected(), selected)
        for key in ('@lost-focus', '@recursed', '@dots-workspace-ordering'):
            self.assertEqual(self.tmux('show-options', '-gqv', key), '')
        self.assertFalse((self.root / 'X').exists())
        self.assertFalse(self.sort())

    def test_sparse_links_are_session_local_and_same_cwd_swaps_persist(self):
        linked = self.add(4, 'z')
        a = self.add(7, 'a')
        b = self.add(11, 'a')
        self.tmux('new-session', '-d', '-s', 'independent', 'sleep 120')
        self.tmux('link-window', '-d', '-s', '$0:4', '-t', '$1:9')
        self.tmux('select-window', '-t', '$0:4')
        other, selected = self.windows('$1'), self.selected()
        self.assertTrue(self.sort())
        self.assertEqual([(r[0], r[1]) for r in self.windows()[1:]], [(4, a), (7, b), (11, linked)])
        self.assertEqual(self.windows('$1'), other)
        self.assertEqual(self.selected(), selected)
        self.tmux('swap-window', '-s', '$0:4', '-t', '$0:7')
        self.assertFalse(self.sort())
        self.assertEqual([r[1] for r in self.windows()[1:]], [b, a, linked])

    def test_compaction_respects_base_and_opt_out(self):
        self.add(7, 'single')
        self.tmux('set-option', '-t', '$0:', 'base-index', '3')
        self.assertFalse(self.sort())
        self.tmux('set-option', '-t', '$0:', 'renumber-windows', 'on')
        self.assertTrue(self.sort())
        self.assertEqual([r[0] for r in self.windows()], [3, 4])
        self.assertFalse(self.sort())

    def test_grouped_duplicate_links_and_renamed_sessions_defer(self):
        self.add(3, 'z')
        self.add(4, 'a')
        self.tmux('link-window', '-d', '-s', '$0:3', '-t', '$0:7')
        self.assertFalse(self.sort())
        self.tmux('unlink-window', '-t', '$0:7')
        self.tmux('rename-session', '-t', '$0', 'manual')
        self.assertFalse(self.sort())
        self.tmux('rename-session', '-t', '$0', 'fixture')
        self.tmux('new-session', '-d', '-s', 'mirror', '-t', '$0')
        self.assertFalse(self.sort())
        self.assertEqual(self.windows(), self.windows('$1'))

    def unsorted_with_native_activity(self):
        self.add(2, 'z')
        self.add(3, 'a')
        self.tmux('set-window-option', '-t', '$0:2', 'monitor-activity', 'on')
        self.tmux('send-keys', '-t', '$0:2', '-l', 'fixture')
        deadline = time.monotonic() + 3
        while self.tmux('display-message', '-p', '-t', '$0:2', '#{window_activity_flag}').strip() != '1':
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.03)
        self.tmux('set-window-option', '-t', '$0:2', 'monitor-activity', 'off')

    def test_native_alerts_stay_with_their_windows(self):
        self.unsorted_with_native_activity()
        before = self.windows()
        self.assertIsNone(self.sort())
        self.assertEqual(self.windows(), before)
        self.tmux('select-window', '-t', '$0:2')
        self.assertTrue(self.sort())

    def test_native_alert_selection_retries_pending_order_through_real_hooks(self):
        source = Path(__file__).resolve().parents[1] / 'config/tmux'
        fixture = self.root / 'tmux'
        fixture.mkdir()
        (fixture / 'workspace-control.py').symlink_to(source / 'workspace-control.py')
        hooks = ('set-hook -g session-window-changed[80]', 'set-hook -g after-swap-window[80]')
        lines = [line for line in (source / 'tmux.conf').read_text().splitlines() if line.startswith(hooks)]
        self.assertEqual(len(lines), len(hooks))
        config = fixture / 'hooks.conf'
        config.write_text('\n'.join(lines) + '\n')
        self.tmux('source-file', str(config))
        self.tmux('set-hook', '-g', 'session-window-changed[82]',
                  "if-shell -F '#{@dots-workspace-order-pending}' { set-option -ga @retries x }")
        self.server.register('$0')
        self.unsorted_with_native_activity()
        before = self.windows()
        self.server.backfill_groups('$0')
        pending = '@dots-workspace-order-pending'
        self.assertEqual(self.server.option('$0', pending), '1')
        self.assertEqual(self.windows(), before)
        self.tmux('select-window', '-t', '$0:2')
        deadline = time.monotonic() + 8
        while self.server.option('$0', pending):
            self.assertLess(time.monotonic(), deadline, 'selection did not clear pending order')
            time.sleep(.05)
        with self.server.locked():
            rows = self.windows()
            signature = ''.join(f'{i}/{w}/{p}|' for i, w, p, _ in rows)
            self.assertEqual(self.server.option('$0', '@dots-workspace-group-signature'), signature)
        self.assertEqual(self.selected().split('/')[0], before[1][1])
        self.assertEqual([row[1] for row in rows], [before[i][1] for i in (0, 2, 1)])
        self.assertEqual(self.tmux('show-options', '-gqv', '@retries').strip(), 'x')

    def test_stale_directory_and_selection_or_mode_race_do_not_apply(self):
        self.add(1, 'z')
        self.add(2, 'a')
        original = self.windows()
        self.assertFalse(self.sort([(*original[0][:3], self.root / 'different'), *original[1:]]))
        raw = self.server.raw
        change = ['select-window', '-t', '$0:2']

        def race(args):
            if args[0] == 'if-shell':
                raw(change)
            return raw(args)

        with patch.object(self.server, 'raw', side_effect=race):
            self.assertFalse(self.sort(original))
            change = ['set-option', '-g', '@dots-window-order', 'manual']
            self.assertFalse(self.sort(original))
        self.assertEqual(self.selected().split('/')[0], original[2][1])
        self.assertEqual(self.windows(), original)

    def test_failure_inside_batch_clears_swap_guard(self):
        self.add(1, 'z')
        self.add(2, 'a')
        original = self.windows()
        with patch('tmux_window_order._swaps', return_value=[(1, 99, False)]):
            with self.assertRaises(ValueError):
                self.sort(original)
        self.assertEqual(self.tmux('show-options', '-gqv', '@dots-workspace-ordering'), '')
        self.assertEqual(self.windows(), original)
        self.assertTrue(self.sort())


if __name__ == '__main__':
    unittest.main()
