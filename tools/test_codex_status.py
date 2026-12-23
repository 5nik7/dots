#!/usr/bin/env python3
"""Codex window-state fixtures; native panes run harmless named Python sleepers."""
import importlib.util
import os
from pathlib import Path
import shlex
import signal
import sys
import time
import unittest
from unittest.mock import patch

import test_tmux_status as status

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('codex_status', ROOT / 'config/tmux/codex-status.py')
adapter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(adapter)


class Adapter(unittest.TestCase):
    def setUp(self):
        self.fixture = status.TmuxStatus('test_layout_and_template_ownership')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.proc = self.fixture.root / 'proc'
        self.proc.mkdir()

    def process(self, pid, name='bash', group=None, tty=100, foreground=20, state='S'):
        fields = [state, '1', str(group or pid), str(pid), str(tty), str(foreground)] + ['0'] * 14
        raw = f'{pid} ({name}) ' + ' '.join(fields)
        directory = self.proc / str(pid)
        directory.mkdir(exist_ok=True)
        (directory / 'stat').write_text(raw)
        return adapter.parse_stat(raw.encode())

    @unittest.skipUnless(hasattr(os, 'getuid'), 'procfs adapter is Unix-only')
    def test_plan_watch_rechecks_process_and_foreground_group(self):
        self.process(20, 'codex')
        target = dict(owner=(20, 0, 20, b'codex'), tty=100)
        self.assertTrue(adapter.same_owner(target, self.proc))
        self.assertFalse(adapter.same_owner(dict(target, owner=(20, 1, 20, b'codex')), self.proc))
        for attrs in (dict(name='sh'), dict(tty=200), dict(foreground=30), dict(state='T')):
            self.process(20, **{'name':'codex', **attrs})
            self.assertFalse(adapter.same_owner(target, self.proc))

    @unittest.skipUnless(hasattr(os, 'getuid'), 'procfs adapter is Unix-only')
    def test_agent_inventory_entrypoints_and_tty_proof(self):
        agents = [('claude', b'', 'claude'), ('pi', b'', 'pi'), ('gemini', b'', 'gemini'),
                  ('copilot', b'', 'copilot'), ('node', b'node\0/bin/gemini\0PRIVATE\0', 'gemini'),
                  ('node-MainThread', b'node\0/lib/@github/copilot/index.js\0', 'copilot'),
                  ('node', b'node\0/lib/@earendil-works/pi-coding-agent/dist/cli.js\0', 'pi'),
                  ('node', b'node\0-e\0/bin/gemini\0', ''), ('node', b'node\0/app.js\0/bin/pi\0', ''),
                  ('node', b'node\0/bin/codex\0app-server\0', ''),
                  ('codex', b'codex\0app-server\0', ''), ('python', b'python\0/bin/copilot\0', '')]
        layout = bytearray()
        for pid, (name, args, _) in enumerate(agents, 1):
            self.process(pid, name, tty=100 + pid, foreground=pid)
            (self.proc / str(pid) / 'cmdline').write_bytes(args)
            layout.extend(f'$1 1 @{pid} 0 80 22 %{pid} 1 {pid}\t/tmp/path\n'.encode())
        with patch.dict(os.environ, self.fixture.env, clear=True), \
                patch.object(adapter, 'query', return_value=bytes(layout)) as query:
            rows = adapter.agent_inventory('socket', self.proc)
            self.assertEqual([row['harness'] for row in rows], [expected for _, _, expected in agents])
            self.assertEqual(query.call_count, 1)
            self.assertTrue(all(not row['title'] and row['state'] == 'unknown' for row in rows))
            self.assertNotIn('PRIVATE', repr(rows))
            for pid, changes in enumerate((dict(tty=0), dict(foreground=99), dict(state='T'),
                                            dict(state='Z')), 1):
                self.process(pid, 'claude', **{'foreground': pid, **changes})
            rows = adapter.agent_inventory('socket', self.proc)
            self.assertTrue(all(not row['harness'] and not row['tty'] for row in rows[:4]))
            query.return_value = bytes(layout) + b'$1 1 @2 1 40 20 %1 1 9\t/tmp/other\n'
            self.assertEqual(adapter.agent_inventory('socket', self.proc), [])

    @unittest.skipUnless(status.TMUX and sys.platform in ('linux', 'android') and Path('/proc/self/stat').exists(),
                         'native tmux and Linux/Termux procfs required')
    def test_agent_inventory_linked_focus_is_private_and_counts_match_thread(self):
        tmux, base = self.fixture.server('inventory')
        thread = '01234567-89ab-7def-acde-abcdef123456'
        command = shlex.join([sys.executable, '-B', '-c',
                              'import ctypes,time; ctypes.CDLL(None).prctl(15,b"codex",0,0,0);time.sleep(60)'])
        tmux('select-pane', '-T', 'PRIVATE shell title | Working')
        pane = tmux('new-window', '-P', '-F', '#{pane_id}', 'exec ' + command)
        title = 'agent | Thinking | 88% left | ' + thread
        tmux('select-pane', '-t', pane, '-T', title)
        tmux('new-session', '-d', '-s', 'other', '-t', 'fixture')
        tmux('select-window', '-t', 'other:0')
        saved = {('@1', pane): dict(thread=thread, subagents=2)}
        with patch.dict(os.environ, self.fixture.env, clear=True), \
                patch.object(adapter, 'overview_for', return_value=saved), \
                patch.object(adapter, 'query', wraps=adapter.query) as query:
            deadline = time.monotonic() + 4
            while True:
                query.reset_mock()
                rows = adapter.agent_inventory(base[2])
                if any(row['title'] for row in rows):
                    break
                self.assertLess(time.monotonic(), deadline)
                time.sleep(.05)
            self.assertEqual(query.call_count, 2)  # Layout plus one filtered batch for all Codex titles.
            self.assertEqual(len(rows), 4)
            self.assertNotIn('PRIVATE', repr(rows))
            self.assertEqual({r['session']: r['harness'] for r in rows if r['focused']},
                             {'$0': 'codex', '$1': ''})
            self.assertTrue(all(r['session_attached'] == 0 and r['window_width'] == 80
                                and r['window_height'] == 24 and r['cwd'] == str(self.fixture.home)
                                for r in rows))
            for row in (r for r in rows if r['pane'] == pane):
                self.assertEqual((row['title'], row['thread'], row['subagents']), (title, thread, 2))
                self.assertTrue(row['tty'] and row['thinking'] and row['state'] == 'working')
            tmux('select-pane', '-t', pane, '-T', 'Waiting | ' + thread[:29] + '...')
            rows = adapter.agent_inventory(base[2])
            self.assertEqual([(r['state'], r['subagents']) for r in rows if r['pane'] == pane],
                             [('waiting', 2)] * 2)
            saved['@1', pane]['thread'] = 'fedcba98' + thread[8:]
            self.assertTrue(all(r['subagents'] is None for r in adapter.agent_inventory(base[2])))
            self.assertNotIn(thread, adapter.status(base[2]))

            # Only a verified idle pane's parsed name is eligible. The public
            # snapshot includes neither the title nor the thread identifier.
            config = self.fixture.home/'.codex'/'config.toml'
            config.parent.mkdir(exist_ok=True)
            for item in ('thread', 'thread-title'):
                config.write_text(f'[tui]\nterminal_title = ["run-state", "{item}", "thread-id"]\n')
                for label, flag in (('Ready | PRIVATE name | ' + thread[:29] + '...', 'idle|@1:named'),
                                    ('Ready | ' + thread, 'idle'), ('Ready', 'idle'),
                                    ('Waiting for background terminal… | ' + thread, 'waiting'),
                                    ('Waiting for input', 'idle'),
                                    ('Working | PRIVATE | ' + thread, 'working')):
                    tmux('select-pane', '-t', pane, '-T', label)
                    result = adapter.status(base[2])
                    self.assertEqual(result.removesuffix('codex-client|'), f'|@1:{flag}|@1:agents2|')

    def test_idle_name_follows_only_the_selected_foreground_winner(self):
        panes = adapter.parse_inventory(b'@1 %1 10 0 0 0 0 0 0 -\n@1 %2 11 0 0 0 1 0 0 -\n')
        records = {r['pid']:r for r in (self.process(10), self.process(11, tty=101, foreground=21),
                   self.process(20, 'codex'), self.process(21, 'codex', tty=101))}
        with patch.object(adapter, 'plan_signals', return_value={}), \
                patch('codex_title.configured_items', return_value=('project-name','run-state','thread')), \
                patch.object(adapter, 'query') as query:
            query.return_value = b'@1 %2 11 0 0 0 1 0 0 -\tproject | Ready\n'
            self.assertEqual(adapter.render(panes, records, socket='test'), '|@1:idle|')
            guard = query.call_args.args[2][3]
            self.assertIn('%2 @1 11', guard)
            self.assertNotIn('%1 @1 10', guard)
            query.return_value = b'@1 %2 11 0 0 0 1 0 0 -\tproject | Ready | PRIVATE\n'
            self.assertEqual(adapter.render(panes, records, socket='test'), '|@1:idle|@1:named|')
            query.side_effect = TimeoutError()
            self.assertEqual(adapter.render(panes, records, socket='test'), '|@1:idle|')

    def test_foreground_wrappers_any_pane_and_stale_titles(self):
        panes = adapter.parse_inventory(b'@1 %1 10 0 0\n@1 %2 11 1 0\n@10 %3 12 0 0\n')
        records = dict((r['pid'], r) for r in (
            self.process(10), self.process(11, tty=101, foreground=21),
            self.process(12, tty=102, foreground=22), self.process(20, 'codex'),
            self.process(21, 'codex', tty=101), self.process(22, 'codex', tty=102)))
        self.assertEqual(adapter.render(panes, records), '|@1:working|@10:idle|')
        for change in ({'state': b'T'}, {'state': b'Z'}, {'name': b'other'}, {'tty': 999}):
            with self.subTest(change=change):
                changed = dict(records)
                changed[21] = dict(records[21], **change)
                self.assertEqual(adapter.render(panes, changed), '|@1:idle|@10:idle|')
        records[11]['foreground'] = 11  # Background/suspended job; stale Working title.
        self.assertEqual(adapter.render(panes, records), '|@1:idle|@10:idle|')
        del records[20]
        self.assertEqual(adapter.render(panes, records), '|@10:idle|')
        self.assertEqual(adapter.render([('@2', 999, 'working')], records), '')

    def test_inventory_validation_caps_and_duplicate_links(self):
        row = b'@1 %2 30 1 0\n'
        self.assertEqual(adapter.parse_inventory(row * 2), [('@1', 30, 'working')])
        for raw in (b'@1 %2 0 1 0\n', b'@1 %2 30 Working 0\n', b'@1 %2 30 1 0 extra\n',
                    b'@1 %2 30 0 2\n', b'@1 %2 30 2 0\n', b'@1 %2 30 1\n',
                    b'@1]#[bold] %2 30 1\n', b'\xff', row + b'\n',
                    row + b'@2 %2 30 1 0\n', b'x' * (adapter.MAX_INVENTORY + 1),
                    row * (adapter.MAX_PANES + 1)):
            with self.subTest(raw=raw[:50]), self.assertRaises(ValueError):
                adapter.parse_inventory(raw)

    def test_client_roles_parse_only_the_primary_operation(self):
        for args in (
                [], [b'--remote', b'unix://example', b'--remote-auth-token-env', b'TOKEN_NAME'],
                [b'--cd', b'app-server'], [b'--cd=app-server', b'resume', b'--last'],
                [b'fork'], [b'review'], [b'e', b'remote-control'], [b'--', b'app-server'],
                [b'ordinary prompt mentioning exec-server'], [b'long prompt ' * 2000],
                [b'exec', b'x' * 20000]):
            with self.subTest(args=str(args)[:72]):
                raw = b'\0'.join([b'/test/vendor/codex', *args]) + b'\0'
                self.assertTrue(adapter.client_invocation(raw))
        for args in ([b'app-server', b'--listen', b'unix://example'],
                     [b'-c', b'key=value', b'app-server'], [b'--no-alt-screen', b'exec-server'],
                     [b'--enable=some_flag', b'remote-control'], [b'mcp-server'], [b'completion'],
                     [b'--codex-run-as-fs-helper'], [b'--help'], [b'--config'],
                     [b'-c', b'x' * 20000, b'app-server']):
            with self.subTest(args=str(args)[:72]):
                self.assertFalse(adapter.client_invocation(b'\0'.join([b'codex', *args]) + b'\0'))
        for raw in (b'', b'codex', b'python\0codex\0', b'codex-usage\0'):
            self.assertFalse(adapter.client_invocation(raw))

    @unittest.skipUnless(hasattr(os, 'getuid'), 'procfs adapter is Unix-only')
    def test_host_client_presence_is_independent_of_pane_activity(self):
        self.process(10)
        self.process(20, 'codex', tty=0)
        service = self.proc / '20/cmdline'
        service.write_bytes(b'codex\0app-server\0')
        self.process(30, 'codex-usage', tty=0)
        (self.proc / '30/cmdline').write_bytes(b'codex\0')
        with patch.object(adapter, 'inventory', return_value=[('@1', 10, 'working')]), \
                patch.object(adapter, 'attention', return_value='@1:attention|'):
            self.assertEqual(adapter.status('socket', self.proc), '')
            self.process(40, 'codex', tty=101, foreground=99, state='T')
            client = self.proc / '40/cmdline'
            client.write_bytes(b'/test/codex\0--remote\0PRIVATE\0')
            self.assertEqual(adapter.status('socket', self.proc), '|codex-client|')
            self.process(40, 'codex', tty=0, state='S')
            self.assertEqual(adapter.status('socket', self.proc), '|codex-client|')
            with patch.object(adapter, 'inventory', return_value=[]):
                self.assertEqual(adapter.status('socket', self.proc), '|codex-client|')
            with patch.object(adapter.os, 'getuid', return_value=os.getuid() + 1):
                self.assertEqual(adapter.status('socket', self.proc), '')
            self.process(40, 'codex', group=20)
            self.assertEqual(adapter.status('socket', self.proc), '|@1:working|@1:attention|codex-client|')
            with patch.object(adapter.time, 'monotonic', return_value=10) as clock:
                def slow_role_read(raw):
                    clock.return_value = 12
                    return True
                with patch.object(adapter, 'client_invocation', side_effect=slow_role_read):
                    self.assertEqual(adapter.status('socket', self.proc), '|@1:working|@1:attention|')
            client.unlink()  # Role data is unreadable; foreground evidence remains usable.
            self.assertEqual(adapter.status('socket', self.proc), '|@1:working|@1:attention|')
            client.write_bytes(b'codex\0resume\0')
            self.process(40, 'codex', state='Z')
            self.assertEqual(adapter.status('socket', self.proc), '')
            (self.proc / '40/stat').unlink()
            self.assertEqual(adapter.status('socket', self.proc), '')

    def test_explicit_waiting_overrides_own_working_but_not_other_panes(self):
        records = dict((r['pid'], r) for r in (
            self.process(10), self.process(20, 'codex'),
            self.process(11, tty=101, foreground=21), self.process(21, 'codex', tty=101)))
        waiting = b'@1 %1 10 1 1\n'
        self.assertEqual(adapter.render(adapter.parse_inventory(waiting), records), '|@1:waiting|')
        for tail, expected in ((b'@1 %2 11 0 0\n', 'waiting'),
                               (b'@1 %2 11 0 1\n', 'waiting'),
                               (b'@1 %2 11 1 0\n', 'working')):
            panes = adapter.parse_inventory(waiting + tail)
            for order in (panes, list(reversed(panes))):
                self.assertEqual(adapter.render(order, records), '|@1:' + expected + '|')

    @unittest.skipUnless(hasattr(os, 'getuid'), 'procfs adapter is Unix-only')
    def test_process_record_bounds_deadline_and_disappearance(self):
        expected = self.process(10, 'name with )\n( punctuation')
        records = adapter.processes(self.proc, time.monotonic() + 1)
        self.assertEqual(records[10], expected)
        self.process(11)
        with patch.object(adapter, 'MAX_PROCESSES', 1), self.assertRaises(ValueError):
            adapter.processes(self.proc, time.monotonic() + 1)
        with self.assertRaises(TimeoutError):
            adapter.processes(self.proc, time.monotonic() - 1)
        (self.proc / '11/stat').unlink()
        self.assertEqual(set(adapter.processes(self.proc, time.monotonic() + 1)), {10})
        (self.proc / '10/stat').write_bytes(b'x' * (adapter.MAX_STAT + 1))
        with self.assertRaises(ValueError):
            adapter.processes(self.proc, time.monotonic() + 1)

    @unittest.skipUnless(hasattr(os, 'getuid'), 'procfs adapter is Unix-only')
    def test_bounded_single_query_failure_clearing_and_cleanup(self):
        self.process(10)
        self.process(20, 'codex')
        executable = self.fixture.tools / 'tmux'
        def provider(body):
            executable.write_text('#!' + sys.executable + '\n' + body + '\n')
            executable.chmod(0o700)
        with patch.dict(os.environ, self.fixture.env, clear=True):
            provider('import sys, pathlib, os\nassert sys.argv[1:4] == ["-S", "socket ü", "list-panes"]\n'
                     'with pathlib.Path(os.environ["HOME"], "queries").open("a") as stream: stream.write("one\\n")\nprint("@1 %1 10 1 0")')
            self.assertEqual(adapter.status('socket ü', self.proc), '|@1:working|')
            self.assertEqual((self.fixture.home / 'queries').read_text(), 'one\n')
            for body in ('raise SystemExit(1)', 'print("bad")',
                         'print("x" * 131073)', 'print("@1 %1 10 1 0\\nPRIVATE")'):
                provider(body)
                self.assertEqual(adapter.status('socket ü', self.proc), '')
            provider('print("@1 %1 10 1 0")')
            with patch.object(adapter, 'processes', side_effect=PermissionError):
                self.assertEqual(adapter.status('socket ü', self.proc), '')
            # A descendant holding stdout must be terminated with the provider.
            child_pid = self.fixture.home / 'child-pid'
            provider('import subprocess, sys, time\nfrom pathlib import Path\n'
                     'child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(10)"])\n'
                     f'Path({str(child_pid)!r}).write_text(str(child.pid))\ntime.sleep(10)')
            start = time.monotonic()
            with patch.object(adapter, 'TIMEOUT', .3):
                self.assertEqual(adapter.status('socket ü', self.proc), '')
            self.assertLess(time.monotonic() - start, .9)
            pid = int(child_pid.read_text())
            time.sleep(.05)
            try:
                state = adapter.parse_stat((Path('/proc') / str(pid) / 'stat').read_bytes())['state']
                self.assertIn(state, (b'Z', b'X', b'x'))
            except FileNotFoundError:
                pass
            executable.unlink()
            with patch.dict(os.environ, {'PATH': str(self.fixture.tools)}):
                self.assertEqual(adapter.status('socket ü', self.proc), '')


@unittest.skipUnless(status.TMUX and sys.platform in ('linux', 'android') and Path('/proc/self/stat').exists(),
                     'native tmux and Linux/Termux procfs required')
class Native(unittest.TestCase):
    def setUp(self):
        self.fixture = status.TmuxStatus('test_layout_and_template_ownership')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root, self.env = self.fixture.root, self.fixture.env
        self.fake = self.root / 'fake codex.py'
        self.fake.write_text('import ctypes, os, pathlib, sys, time\n'
                             'assert ctypes.CDLL(None).prctl(15, b"codex", 0, 0, 0) == 0\n'
                             'pathlib.Path(sys.argv[1]).write_text(str(os.getpid()))\n'
                             'time.sleep(120)\n')
        self.inner, self.base = self.fixture.server('codex-inner')
        self.fixture.write_theme()
        # These fixtures supply display metadata directly; workspace mutation
        # hooks are covered separately and must not race the status assertions.
        self.config = self.fixture.write_config(workspace_hooks=False)
        self.inner('source-file', str(self.config))
        self.inner('set-option', '-g', 'status-interval', '1')
        self.inner('set-option', '-g', '@dots-termux-default', '1')
        self.inner('set-option', '-gw', 'automatic-rename', 'off')
        self.inner('rename-window', 'shell')

    def command(self, name, wrapped=False):
        command = shlex.join([sys.executable, '-B', str(self.fake), str(self.root / (name + '.pid'))])
        return shlex.join([status.BASH, '-c', command + ' & wait']) if wrapped else 'exec ' + command

    def pid(self, name):
        path = self.root / (name + '.pid')
        deadline = time.monotonic() + 3
        while True:
            value = path.read_text() if path.exists() else ''
            if value:
                return int(value)
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.03)

    def view(self):
        self.outer, _ = self.fixture.server('codex-view', termux=False)
        self.outer('set-option', '-g', 'status', 'off')
        self.outer('set-option', '-g', 'default-terminal', 'tmux-256color')
        command = shlex.join(['env', '-u', 'TMUX', '-u', 'TMUX_PANE', *self.base, 'attach-session', '-t', 'fixture'])
        self.outer('new-session', '-d', '-s', 'view', '-x', '120', '-y', '24', command)
        self.row = 1
        deadline = time.monotonic() + 3
        while not self.inner('list-clients', '-F', '#{client_tty}'):
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.03)

    def color(self, label, expected, text=None, check=None, marker_color=None, styled_check=None):
        self.inner('refresh-client', '-S')
        # A wrapped label's first content cell carries its state color.
        offset = 1 if label.startswith('▏') else 0
        deadline, row = time.monotonic() + 8, ''
        while time.monotonic() < deadline:
            rows = self.outer('capture-pane', '-p', '-e', '-t', 'view').splitlines()
            row = rows[self.row] if len(rows) > self.row else ''
            plain = self.fixture.plain(row)
            if (label in plain and (text is None or plain.rstrip() == text.rstrip())
                    and (check is None or check(plain))
                    and (styled_check is None or styled_check(row))):
                # A capture can land between the content update and the
                # trailing alert edge. Wait for both edges in the same frame.
                if offset and label.endswith('▕') and any(
                        self.fixture.colors_at(row, label, i)['fg'] != (17, 34, 51)
                        for i in (0, len(label) - 1)):
                    time.sleep(.08)
                    continue
                if (self.fixture.colors_at(row, label, offset)['fg'] == expected
                        and (marker_color is None or self.fixture.colors_at(row, marker_color[0])['fg'] == marker_color[1])):
                    return row
            time.sleep(.08)
        self.fail('Codex status did not render: ' + repr(row))

    def check_edges(self, row, label, background, *, alert=False):
        wrapped = '▏' + label + '▕'
        self.assertIn(wrapped, self.fixture.plain(row))
        for offset in (0, len(wrapped)-1):
            self.assertEqual(self.fixture.colors_at(row, wrapped, offset),
                             {'fg': (17, 34, 51), 'bg': background})
            self.assertEqual(self.fixture.bold_at(row, wrapped, offset), alert)
            self.assertFalse(self.fixture.dim_at(row, wrapped, offset))

    def test_native_colors_titles_warnings_widths_and_failure(self):
        self.inner('set-option', '-g', 'renumber-windows', 'off')
        pane = self.inner('new-window', '-d', '-P', '-F', '#{pane_id}', '-n', 'agent', self.command('wrapped', True))
        self.pid('wrapped')
        self.assertNotEqual(self.inner('display-message', '-p', '-t', pane, '#{pane_current_command}'), 'codex')
        # An unrelated pane's title must not produce a Codex marker.
        self.inner('select-pane', '-t', ':0', '-T', 'Waiting | Working')
        self.view()
        accent, green, red = (171, 205, 239), (85, 255, 85), (255, 85, 85)
        foreground, inactive_foreground = (255, 238, 221), (238, 238, 238)
        dark_foreground = (119, 136, 153)
        number_color = (119, 136, 153)
        self.color('1 agent', number_color, '▏0 shell▕▏1 agent \u00a0▕')
        cases = [('project | Working | cwd', 'working'), ('project | Working. | cwd', 'working'),
                 ('project | Working… | cwd', 'working'), ('project | Not Working | cwd', 'idle'),
                 ('Working directory', 'idle'), ('', 'idle'), ('project | Ready | cwd', 'idle'),
                 ('Waiting', 'waiting'), ('project | Waiting | cwd', 'waiting'),
                 ('project | Waiting... | cwd', 'waiting'), ('Waiting…', 'waiting'),
                 ('Waiting for background terminal', 'waiting'),
                 ('Waiting | Working', 'waiting'), ('Working | Waiting', 'waiting'),
                 ('Not Waiting', 'idle'), ('Waiting for input', 'idle'), ('waiting', 'idle'),
                 ('[ ! ] Action Required | project | Working | cwd', 'blocked'),
                 ('project | [ . ] Action Required | cwd', 'blocked'), ('[ ! ] Action Required', 'blocked'),
                 ('project | [ ! ] Action Required extra | cwd', 'idle'),
                 ('project | Not [ ! ] Action Required | cwd', 'idle'),
                 ('Action Required', 'idle'), ('[ ? ] Action Required', 'idle'),
                 ('#{@bad}#(touch BAD) | Working | cwd', 'working')]
        for title, state in cases:
            idle = state == 'idle'
            bold = state == 'working' or ('Waiting' in title and 'Working' in title)
            marker = '' if state == 'waiting' else '\u00a0'
            # Recent tmux expands -T itself. The renderer must receive the
            # literal hostile text, just as if the program had sent OSC 2.
            escaped = title.replace('#', '##')
            self.inner('select-pane', '-t', pane, '-T', escaped)
            if escaped != title:
                def actual_title():
                    return self.inner('display-message', '-p', '-t', pane, '#{pane_title}')
                if actual_title() == escaped:  # Earlier tmux takes -T literally.
                    self.inner('select-pane', '-t', pane, '-T', title)
                self.assertEqual(actual_title(), title)
            label = '1 agent ' + marker
            style = dark_foreground if idle else accent
            row = self.color(label, number_color, '▏0 shell▕▏' + label + '▕', marker_color=(marker, style),
                             styled_check=lambda r: self.fixture.bold_at(r, marker) == bold)
            self.assertTrue(self.fixture.bold_at(row, label))
            self.assertTrue(self.fixture.bold_at(row, 'agent'))
            self.assertEqual(self.fixture.colors_at(row, 'agent')['fg'], inactive_foreground)
            self.assertTrue(self.fixture.dim_at(row, 'agent'))
            self.assertFalse(self.fixture.bold_at(row, label, 1))
            self.assertEqual(self.fixture.colors_at(row, marker)['fg'], style)
            self.assertEqual(self.fixture.bold_at(row, marker), bold)
            if '' in marker:
                self.assertEqual(self.fixture.colors_at(row, '')['fg'], accent)
                self.assertEqual(self.fixture.bold_at(row, ''), bold)
        for width in (40, 53, 80, 120):
            self.outer('resize-window', '-t', 'view', '-x', str(width), '-y', '24')
            for title, marker in (('project | Working | cwd', '\u00a0'),
                                  ('project | Waiting | cwd', '')):
                self.inner('select-pane', '-t', pane, '-T', title)
                label = '1 agent' + (' ' + marker if marker else '')
                row = self.color(label, number_color, '▏0 shell▕▏' + label + '▕', marker_color=(marker, accent))
                self.check_edges(row, label, (34, 51, 68))
                self.check_edges(row, '0 shell', (85, 102, 119))
                style = {'fg': accent, 'bg': (34, 51, 68)}
                for part in (label, marker, 'agent'):
                    self.assertEqual(self.fixture.colors_at(row, part),
                                     dict(style, fg=inactive_foreground if part == 'agent' else number_color if part == label else accent))
                    self.assertEqual(self.fixture.bold_at(row, part), True if part in (label, 'agent') else marker == '\u00a0')
                    self.assertEqual(self.fixture.dim_at(row, part), part == 'agent')
                    self.assertFalse(self.fixture.underline_at(row, part))
                self.assertEqual(self.fixture.colors_at(row, label, 1)['fg'], (34, 51, 68))
                self.assertFalse(self.fixture.bold_at(row, label, 1))
                self.assertFalse(self.fixture.bold_at(row, '▏' + label))
                self.inner('set-option', '-w', '-t', pane, '@dots-window-alert', '1')
                row = self.color('▏' + label + '▕', red, '▏0 shell▕▏' + label + '▕')
                self.assertTrue(self.fixture.bold_at(row, marker))
                self.assertEqual(self.fixture.colors_at(row, marker), {'fg': red, 'bg': (1, 2, 3)})
                self.assertEqual(self.fixture.colors_at(row, 'agent'), {'fg': red, 'bg': (1, 2, 3)})
                self.assertTrue(self.fixture.bold_at(row, 'agent'))
                self.assertFalse(self.fixture.dim_at(row, 'agent'))
                self.check_edges(row, label, (1, 2, 3), alert=True)
                self.inner('select-window', '-t', pane)
                self.color('▏' + label + '▕', red)
                self.inner('set-option', '-uw', '-t', pane, '@dots-window-alert')
                row = self.color(label, green)
                self.check_edges(row, label, (85, 102, 119))
                self.assertTrue(self.fixture.bold_at(row, marker))
                self.assertEqual(self.fixture.colors_at(row, marker), {'fg': accent, 'bg': (85, 102, 119)})
                self.assertEqual(self.fixture.colors_at(row, 'agent'),
                                 {'fg': foreground, 'bg': (85, 102, 119)})
                self.assertTrue(self.fixture.bold_at(row, 'agent'))
                self.assertFalse(self.fixture.dim_at(row, 'agent'))
                self.assertFalse(self.fixture.dim_at(row, 'agent', len('agent')))
                self.assertEqual(self.fixture.colors_at(row, 'agent', len('agent'))['fg'], green)
                self.inner('rename-window', '-t', pane, 'fixture')
                self.color('1 ' + marker, green, '▏0 shell▕▏1 ' + marker + '▕')
                self.inner('set-option', '-w', '-t', pane, '@dots-window-alert', '1')
                self.color('▏1 ' + marker + '▕', red, '▏0 shell▕▏1 ' + marker + '▕')
                self.inner('set-option', '-uw', '-t', pane, '@dots-window-alert')
                self.inner('rename-window', '-t', pane, 'agent')
                self.inner('select-window', '-t', ':0')
                self.inner('select-pane', '-t', pane, '-T', 'project | Ready | cwd')
                row = self.color('1 agent', number_color, '▏0 shell▕▏1 agent \u00a0▕', marker_color=('',dark_foreground))
                self.assertTrue(self.fixture.bold_at(row, 'agent'))
            self.inner('select-pane', '-t', pane, '-T', 'project | Working | cwd')
            self.inner('rename-window', '-t', pane, 'long-project-' * 12)
            row = self.color('1 long-', number_color)
            # Trailing icons follow native clipping when a long name fills the row.
            self.assertLessEqual(len(self.fixture.plain(row)), width)
            self.inner('rename-window', '-t', pane, 'fixture')
            extra_name = 'adjacent-' + str(width)
            extra = self.inner('new-window', '-d', '-P', '-F', '#{pane_id}',
                               '-n', 'fixture', self.command(extra_name))
            self.pid(extra_name)
            self.inner('select-pane', '-t', extra, '-T', 'Working')
            row = self.color('2 ', number_color, '▏0 shell▕▏1 \u00a0▕▏2 \u00a0▕',
                             styled_check=lambda row: all(self.fixture.bold_at(row, label, 2) for label in ('1 ', '2 ')))
            for label in ('1 ', '2 '):
                self.assertTrue(self.fixture.bold_at(row, label, 2))
                self.assertEqual(self.fixture.colors_at(row, label, 2)['fg'], accent)
                self.assertFalse(self.fixture.dim_at(row, label, 2))
            self.assertFalse(self.fixture.bold_at(row, '▏2 '))
            self.inner('select-pane', '-t', extra, '-T', '[ ! ] Action Required')
            row = self.color('2 ', number_color, '▏0 shell▕▏1 \u00a0▕▏2 \u00a0▕',
                             styled_check=lambda r: not self.fixture.bold_at(r, '2 ', 2))
            self.assertFalse(self.fixture.bold_at(row, '2 ', 2))
            self.inner('select-window', '-t', pane)
            row = self.color('1 ', green, '▏0 shell▕▏1 \u00a0▕▏2 \u00a0▕')
            self.assertTrue(self.fixture.bold_at(row, ''))
            self.inner('set-option', '-w', '-t', extra, '@dots-window-alert', '1')
            self.color('▏2 \u00a0▕', red, '▏0 shell▕▏1 \u00a0▕▏2 \u00a0▕')
            self.inner('kill-window', '-t', extra)
            self.inner('select-window', '-t', ':0')
            self.inner('rename-window', '-t', pane, 'agent')
        self.assertFalse((self.fixture.home / 'BAD').exists())
        # Match entire IDs: @1 must not match @10 in either state.
        window = self.inner('display-message', '-p', '-t', pane, '#{window_id}')
        for state in ('working', 'waiting'):
            self.inner('set-option', '-g', '@dots-codex-snapshot', '|' + window + '0:' + state + '|')
            row = self.color('1 agent', dark_foreground)
            self.assertTrue(self.fixture.bold_at(row, 'agent'))
            self.assertEqual(self.fixture.colors_at(row, 'agent')['fg'], dark_foreground)
            self.assertTrue(self.fixture.dim_at(row, 'agent'))
        self.inner('source-file', str(self.config))
        self.inner('set-option', '-g', 'status-interval', '1')
        self.inner('select-pane', '-t', pane, '-T', '[ . ] Action Required | project | Working | cwd')
        self.color('1 agent ', number_color, marker_color=('', (171, 205, 239)),
                   styled_check=lambda r: not self.fixture.bold_at(r, ''))
        helper = self.fixture.tmux_config / 'codex-status.py'
        saved = helper.read_bytes()
        helper.unlink()
        row = self.color('1 agent', dark_foreground)
        self.assertTrue(self.fixture.bold_at(row, '1 agent'))
        helper.write_bytes(saved)
        self.color('1 agent ', number_color, marker_color=('', (171, 205, 239)),
                   styled_check=lambda r: not self.fixture.bold_at(r, ''))
        self.inner('set-environment', '-gu', 'TERMUX_VERSION')
        self.inner('source-file', str(self.config))
        self.row = 0
        for title, marker in (('project | Working | cwd', '\u00a0'), ('Waiting', '')):
            self.inner('select-pane', '-t', pane, '-T', title)
            row = self.color('1 agent ' + marker, number_color, '▏0 shell▕▏1 agent ' + marker + '▕',
                             styled_check=lambda r: self.fixture.bold_at(r, marker) == (marker == '\u00a0'))
            self.assertTrue(self.fixture.bold_at(row, '1 agent ' + marker))
            self.assertEqual(self.fixture.bold_at(row, marker), marker == '\u00a0')
            self.assertEqual(self.fixture.colors_at(row, 'agent')['fg'], inactive_foreground)
            self.assertTrue(self.fixture.dim_at(row, 'agent'))
            self.assertFalse(self.fixture.bold_at(row, '1 agent ' + marker, 1))

    def test_native_singleton_markers_names_and_visibility(self):
        pane = self.inner('new-window', '-d', '-P', '-F', '#{pane_id}', '-n', 'agent', self.command('only'))
        self.pid('only')
        self.inner('kill-window', '-t', ':0')
        self.view()
        accent, red = (171, 205, 239), (255, 85, 85)
        for width in (40, 80, 120):
            self.outer('resize-window', '-t', 'view', '-x', str(width), '-y', '24')
            for title, marker in (('project | Working | cwd', '\u00a0'), ('Waiting', '')):
                self.inner('select-pane', '-t', pane, '-T', title)
                for name, label in (('agent', 'agent ' + marker), ('fixture', marker)):
                    self.inner('rename-window', '-t', pane, name)
                    row = self.color(label, (255, 238, 221) if name == 'agent' else accent, '▏' + label + '▕', marker_color=(marker, accent))
                    self.assertEqual(self.fixture.colors_at(row, marker)['fg'], accent)
                    self.assertFalse(self.fixture.dim_at(row, marker))
                    self.assertTrue(self.fixture.bold_at(row, marker))
                    if name == 'agent':
                        self.assertEqual(self.fixture.colors_at(row, 'agent')['fg'], (255, 238, 221))
                        self.assertTrue(self.fixture.bold_at(row, 'agent'))
                        self.assertEqual(self.fixture.colors_at(row, 'agent')['bg'], (85, 102, 119))
                    self.inner('set-option', '-w', '-t', pane, '@dots-window-alert', '1')
                    row = self.color('▏' + label + '▕', red, '▏' + label + '▕')
                    self.check_edges(row, label, (1, 2, 3), alert=True)
                    self.inner('set-option', '-uw', '-t', pane, '@dots-window-alert')
            self.inner('select-pane', '-t', pane, '-T', 'project | Ready | cwd')
            row = self.color('', (204, 221, 238), '▏\u00a0▕')
            self.assertFalse(self.fixture.bold_at(row, ''))
        # A hidden singleton lends the idle marker to the session section.
        self.inner('rename-window', '-t', pane, 'agent')
        row = self.color('agent', (255, 238, 221), '▏agent \u00a0▕')
        self.assertTrue(self.fixture.bold_at(row, 'agent'))
        self.assertEqual(self.fixture.colors_at(row, 'agent')['bg'], (85, 102, 119))

    def test_native_session_markers_widths_transitions_and_failure(self):
        pane = self.inner('new-window', '-d', '-P', '-F', '#{pane_id}', '-n', 'dots', self.command('session'))
        pid = self.pid('session')
        self.inner('kill-window', '-t', ':0')
        self.inner('set-option', '-t', 'fixture', '@dots-workspace-data', '{"schema":1}')
        self.inner('set-option', '-t', 'fixture', '@dots-workspace-auto', '1')
        self.inner('set-option', '-t', 'fixture', '@dots-workspace-label', 'dots')
        self.inner('set-option', '-t', 'fixture', '@dots-workspace-project-count', '1')
        self.view()
        accent, hint, red = (171, 205, 239), (170, 187, 204), (255, 85, 85)
        for termux in (True, False):
            if not termux:
                self.inner('set-environment', '-gu', 'TERMUX_VERSION')
                self.inner('source-file', str(self.config))
                self.inner('set-option', '-g', 'status-interval', '1')
                self.row = 0
            self.inner('set-option', '-g', '@dots-git-snapshot', '󰊤|')
            self.inner('set-option', '-g', '@dots-remote-icon', '󰊤')
            for width in (40, 80, 120):
                self.outer('resize-window', '-t', 'view', '-x', str(width), '-y', '24')
                for title, marker in (('Working', '\u00a0'), ('Waiting | Working', '')):
                    self.inner('select-pane', '-t', pane, '-T', title)
                    name = 'dots'
                    row = self.color(name, hint, '▏' + name + '▕▏' + marker + '▕', marker_color=(marker, accent))
                    self.assertEqual(self.fixture.plain(row).count(marker), 1)
                    self.assertEqual(self.fixture.colors_at(row, marker), {'fg': accent, 'bg': (101, 67, 33)})
                    self.assertTrue(self.fixture.bold_at(row, marker))
                    self.assertFalse(self.fixture.dim_at(row, marker))
                    self.assertFalse(self.fixture.underline_at(row, marker))
                    self.check_edges(row, name, (101, 67, 33))
                    self.check_edges(row, marker, (101, 67, 33))
                    self.inner('set-option', '-t', 'fixture', '@dots-session-number', '2')
                    long_name = 'project-界-' * 10
                    self.inner('set-option', '-t', 'fixture', '@dots-workspace-label', long_name)
                    self.inner('rename-window', '-t', pane, long_name)
                    prefix = '2 pr'
                    row = self.color(prefix, hint, check=lambda plain: plain.rstrip().endswith('▕▏' + marker + '▕'))
                    label = self.fixture.plain(row).rstrip()
                    self.assertTrue(label.startswith('▏' + prefix), label)
                    self.assertTrue(label.endswith('▏' + marker + '▕'), label)
                    self.assertEqual(label.count(marker), 1)
                    self.assertEqual(label.count('▕▏'), 1)
                    self.inner('set-option', '-g', '@fixture-label', label)
                    cells = int(self.inner('display-message', '-p', '#{w:@fixture-label}'))
                    self.assertLessEqual(cells, min(width // 4, 30) if termux else 31)
                    self.inner('set-option', '-t', 'fixture', '@dots-session-number', '')
                    self.inner('set-option', '-t', 'fixture', '@dots-workspace-label', 'dots')
                    self.inner('rename-window', '-t', pane, 'dots')
            self.inner('rename-window', '-t', pane, 'editor')
            self.color('dots', hint, '▏dots▕▏editor ▕')
            self.inner('rename-window', '-t', pane, 'dots')
            self.inner('set-option', '-w', '-t', pane, '@dots-window-alert', '1')
            row = self.color('▏▕', red, '▏dots▕▏▕')
            self.check_edges(row, '', (1, 2, 3), alert=True)
            self.inner('set-option', '-uw', '-t', pane, '@dots-window-alert')
            row = self.color('dots', hint, '▏dots▕▏▕', marker_color=('', accent))
            self.check_edges(row, '', (101, 67, 33))
            self.inner('set-option', '-g', '@dots-git-snapshot', '󰊤|branch')
            self.color('dots', hint, check=lambda plain: plain.startswith('▏dots▕▏▕') and plain.rstrip().endswith('▏󰊤 branch▕') and '┃' not in plain)
            self.inner('set-option', '-g', '@dots-git-snapshot', '󰊤|')
            self.inner('select-pane', '-t', pane, '-T', 'Ready')
            row = self.color('dots', hint, '▏dots▕▏\u00a0▕', marker_color=('', (204, 221, 238)))
            self.assertEqual(self.fixture.colors_at(row, ''), {'fg': (204, 221, 238), 'bg': (101, 67, 33)})
            self.assertFalse(self.fixture.bold_at(row, ''))
        self.inner('select-pane', '-t', pane, '-T', 'Waiting')
        other = self.inner('split-window', '-t', pane, '-P', '-F', '#{pane_id}', self.command('session-other'))
        self.pid('session-other')
        self.inner('select-pane', '-t', other, '-T', 'Working')
        self.color('dots', hint, '▏dots▕▏\u00a0▕')
        self.inner('kill-pane', '-t', other)
        self.color('dots', hint, '▏dots▕▏▕')
        helper = self.fixture.tmux_config / 'codex-status.py'
        saved = helper.read_bytes()
        helper.unlink()
        self.color('dots', hint, '▏dots▕')
        helper.write_bytes(saved)
        self.color('dots', hint, '▏dots▕▏▕')
        self.inner('set-option', '-w', '-t', pane, 'remain-on-exit', 'on')
        os.kill(pid, signal.SIGTERM)
        self.color('dots', hint, '▏dots▕')

    def test_any_pane_aggregation_foreground_stop_exit_and_dead_panes(self):
        number_color, dark_foreground = (119, 136, 153), (119, 136, 153)
        # tmux resumes its direct child on SIGSTOP; suspend the wrapped child.
        first = self.inner('new-window', '-d', '-P', '-F', '#{pane_id}', '-n', 'agent', self.command('first', True))
        first_pid = self.pid('first')
        self.inner('select-pane', '-t', first, '-T', 'project | Working | cwd')
        shell = self.inner('split-window', '-t', first, '-P', '-F', '#{pane_id}', 'sleep 120')
        self.inner('select-window', '-t', ':0')
        self.view()
        # Idle and working now share a glyph. Verify the working emphasis too.
        def working():
            return self.color('1 agent ', number_color, marker_color=('', (171, 205, 239)),
                              styled_check=lambda row: self.fixture.bold_at(row, ''))
        working()  # Codex is in the unselected pane.
        second = self.inner('split-window', '-t', shell, '-P', '-F', '#{pane_id}', self.command('second'))
        self.pid('second')
        self.inner('select-pane', '-t', second, '-T', 'Waiting | project | Working | cwd')
        self.inner('select-window', '-t', ':0')
        working()
        self.inner('select-pane', '-t', first, '-T', 'project | Idle | cwd')
        self.color('1 agent ', number_color)
        self.inner('select-pane', '-t', second, '-T', 'project | Working | cwd')
        working()
        self.inner('kill-pane', '-t', second)
        self.inner('select-pane', '-t', first, '-T', '[ . ] Action Required | project | Working | cwd')
        self.color('1 agent ', number_color, marker_color=('', (171, 205, 239)),
                   styled_check=lambda r: not self.fixture.bold_at(r, ''))
        try:
            os.kill(first_pid, signal.SIGSTOP)
            self.color('1 agent', dark_foreground)
        finally:
            os.kill(first_pid, signal.SIGCONT)
        self.color('1 agent ', number_color, marker_color=('', (171, 205, 239)),
                   styled_check=lambda r: not self.fixture.bold_at(r, ''))
        self.inner('set-option', '-w', '-t', first, 'remain-on-exit', 'on')
        self.inner('select-pane', '-t', first, '-T', 'project | Working | cwd')
        os.kill(first_pid, signal.SIGTERM)
        self.color('1 agent', dark_foreground)
        self.assertEqual(self.inner('display-message', '-p', '-t', first, '#{pane_dead}'), '1')


if __name__ == '__main__':
    unittest.main()
