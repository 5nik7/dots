#!/usr/bin/env python3
"""Codex status signals in private tmux panes with fixture-owned process data."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('codex_status', ROOT / 'config/tmux/codex-status.py')
status = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(status)
THREAD = '00000000-0000-4000-a000-000000000001'
CHOOSER = ('  Implement this plan?', '', '', '› 1. Yes, implement this plan',
           '  2. Yes, clear context and implement', '  3. No, stay in Plan mode',
           '', '  enter select · esc back')


class Signals(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='plan-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.socket = str(self.home / 'server')
        env = {k: os.environ[k] for k in ('LD_PRELOAD', 'LD_LIBRARY_PATH') if k in os.environ}
        env.update(HOME=str(self.home), PATH=str(self.home), TERM='xterm-256color', LANG='C.UTF-8',
                   TMPDIR=str(self.home), XDG_STATE_HOME=str(self.home / 'state'),
                   XDG_CONFIG_HOME=str(self.home / 'config'), XDG_CACHE_HOME=str(self.home / 'cache'),
                   XDG_DATA_HOME=str(self.home / 'data'), CODEX_HOME=str(self.home / 'codex'))
        self.tools = {key: shutil.which(key) for key in ('tmux', 'bash')}
        changes = patch.dict(os.environ, env, clear=True)
        changes.start()
        self.addCleanup(changes.stop)

    def test_mode_and_activity_precedence_in_both_orders(self):
        panes = status.parse_inventory(
            b'@1 %1 11 1 0 1\n@1 %2 12 1 0 0\n@2 %3 13 1 1 1\n@3 %4 14 1 0 1\n')
        records = {pid: dict(name=b'codex', tty=pid, group=pid, foreground=pid, state=b'S')
                   for pid in range(11, 15)}
        for order in (panes, panes[::-1]):
            self.assertEqual(status.render(order, records),
                             '|@1:working|@2:waiting|@3:working|@3:thinking|')
            with patch.object(status, 'plan_signals', return_value={'%1': 'plan'}) as probe:
                self.assertEqual(status.render(order, records, socket=self.socket),
                                 '|@1:working|@1:thinking|@1:plan|@2:waiting|@3:working|@3:thinking|')
                self.assertEqual({p['pane'] for p in probe.call_args.args[2]}, {'%1', '%2', '%4'})
        records[11]['state'] = b'T'
        records[12]['name'] = b'bash'
        records[14]['foreground'] = -1
        with patch.object(status, 'query') as query:
            self.assertEqual(status.render(panes, records, socket=self.socket), '|@2:waiting|')
            query.assert_not_called()

    def test_idle_plan_keeps_mode_with_its_own_pane(self):
        panes = status.parse_inventory(
            b'@1 %1 11 0 0 0\n@1 %2 12 0 0 0\n@2 %3 13 0 0 0\n@2 %4 14 0 1 0\n'
            b'@3 %5 15 0 0 0\n@3 %6 16 1 0 1\n@4 %7 17 0 0 0\n@4 %8 18 1 0 0\n')
        records = {pid: dict(name=b'codex', tty=pid, group=pid, foreground=pid, state=b'S')
                   for pid in range(11, 19)}
        for order in (panes, panes[::-1]):
            with patch.object(status, 'query', return_value=b'%1 24 23 0 0 0 0\n') as probe:
                self.assertEqual(status.render(order, records, socket=self.socket),
                                 '|@1:idle|@1:plan|@2:waiting|@3:working|@3:thinking|@4:working|')
                args = probe.call_args.args[2]
                self.assertEqual({args[i+1] for i, arg in enumerate(args) if arg == '-t'},
                                 {'%1', '%2', '%6', '%8'})
        # A stopped idle client cannot confer its mode on the other idle pane.
        records[11]['state'] = b'T'
        with patch.object(status, 'query', return_value=b'') as probe:
            self.assertEqual(status.render(panes[:2], records, socket=self.socket), '|@1:idle|')
            self.assertNotIn('%1', probe.call_args.args[2])

    def test_idle_probes_leave_room_for_active_work(self):
        panes = [(f'@{i}', i, 'idle', f'%{i}') for i in range(1, status.MAX_PLAN_PANES + 2)]
        panes.append(('@100', 100, 'thinking', '%100'))
        records = {pid: dict(name=b'codex', tty=pid, group=pid, foreground=pid, state=b'S')
                   for _, pid, _, _ in panes}
        with patch.object(status, 'query', return_value=b'%100 24 24 0 0 0 0\n') as probe:
            result = status.render(panes, records, socket=self.socket)
            self.assertTrue(result.endswith('|@100:working|@100:thinking|@100:plan|'))
            probe.assert_called_once()
            self.assertEqual(probe.call_args.args[2].count('-t'), status.MAX_PLAN_PANES)

    def test_disabled_or_unavailable_probe_keeps_activity_and_rereads_preferences(self):
        path = self.home / 'state/dots/current/theme/preferences.json'
        path.parent.mkdir(parents=True)
        row = dict(window='@1', pane='%1', pid=1, state='working')
        self.assertTrue(status.plan_enabled())
        path.write_text('{"schema":1,"apps":{"tmux":{}}}')
        self.assertTrue(status.plan_enabled())
        for malformed in ('{', '{"schema":2}', '[]', ' ' * (4*1024*1024+1)):
            path.write_text(malformed)
            with patch.object(status, 'query') as query:
                self.assertEqual(status.plan_signals(self.socket, time.monotonic() + 1, [row]), {})
                query.assert_not_called()
        for enabled in (False, True, False):
            path.write_text(json.dumps(dict(schema=1, apps=dict(tmux=dict(
                options=dict(indicators=dict(plan=dict(enabled=enabled))))))))
            with patch.object(status, 'query', side_effect=TimeoutError) as query:
                self.assertEqual(status.plan_signals(self.socket, time.monotonic() + 1, [row]), {})
                self.assertEqual(query.call_count, int(enabled))
        with patch.object(status, 'query') as query:
            self.assertEqual(status.plan_signals(self.socket, time.monotonic() + 1,
                                                 [row] * (status.MAX_PLAN_PANES + 1), enabled=True), {})
            query.assert_not_called()

    def test_bad_optional_responses_leave_thinking_and_quota_intact(self):
        if not hasattr(os, 'getuid'):
            self.skipTest('requires a Unix process owner')
        proc = self.home / 'proc'
        (proc / '1').mkdir(parents=True)
        (proc / '1/stat').write_text('1 (codex) S 0 1 1 7 1')
        (proc / '1/cmdline').write_bytes(b'codex\0')
        base = b'@1 %1 1 1 0 1\n'
        for result in (TimeoutError(), b'\xff', b'%1 24\n', b'%99 24 23 0 0 0 0\n',
                       b'%1 24 26 0 0 0 0\n', b'%1 24 24 0 0 0 0\n' * 2):
            with self.subTest(result=result), patch.object(status, 'query', side_effect=[base, result]):
                self.assertEqual(status.status(self.socket, proc), '|@1:working|@1:thinking|codex-client|')

    def test_additive_snapshot_requires_matching_finished_and_no_question(self):
        Path(self.socket).touch()
        root = status.alert_root()
        root.mkdir(parents=True)
        path = root / (status.socket_key(self.socket) + '.json')
        snapshot = dict(time=time.time(), windows=['@1', '@2', '@3', '@4'], questions=['@2'],
                        alert_types={'@1': 'finished', '@2': 'finished', '@3': 'regular', '@4': 'finished'})
        result = '|@1:idle|@2:waiting|@3:working|'
        expected = '@1:attention|@2:attention|@3:attention|@1:finished|'
        for ready, extra in ((None, ''), ('@1', ''), (snapshot['windows'], '@1:plan_ready|')):
            if ready is not None:
                snapshot['plan_ready'] = ready
            path.write_text(json.dumps(snapshot))
            self.assertEqual(status.attention(self.socket, result), expected + extra + '@2:question|')
        path.write_text(json.dumps(dict(snapshot, time=time.time() - 16)))
        self.assertEqual(status.attention(self.socket, result), '')

    @unittest.skipUnless(hasattr(os, 'getuid'), 'requires same-user private state')
    def test_typed_overview_selection_and_legacy_fallback(self):
        Path(self.socket).touch()
        root = status.alert_root()
        root.mkdir(mode=0o700, parents=True)
        key = status.socket_key(self.socket)
        legacy = root / (key + '.json')
        legacy.write_text(json.dumps(dict(time=time.time(), windows=['@9'], questions=['@9'])))
        path = root / 'overview.json'
        graph = dict(socket=self.socket, key=key, updated=time.time(), clients=[], tabs=[], panes=[])
        proc = self.home / 'proc'
        for pid in (11, 12):
            directory = proc / str(pid)
            directory.mkdir(parents=True)
            (directory / 'stat').write_text(f'{pid} (codex) S 1 {pid} {pid} {pid} {pid}')
            graph['panes'].append(dict(pane=f'%{pid}', window='@9', harness='codex', state='idle',
                                        attention=False, thread=THREAD, sessions=[], subagents=pid))
        first, second = graph['panes']
        raw = b'@9 %11 11 1 0 1 0 0 0 -\n@9 %12 12 1 0 1 1 0 0 -\n'
        def snapshot(expected, data=raw):
            path.write_text(json.dumps(dict(schema=1, time=time.time(), servers=[graph])))
            path.chmod(0o600)
            with patch.object(status, 'inventory', return_value=status.parse_inventory(data)), \
                    patch.object(status, 'plan_signals', return_value={}):
                self.assertEqual(status.status(self.socket, proc), '|@9:working|@9:thinking|' + expected)
        snapshot('@9:agents12|')  # Live active pane beats the lower ID.
        snapshot('@9:agents11|', raw.replace(b'1 1 0 0 -', b'1 0 0 0 -'))
        first.update(attention=True, alert_type='finished', plan_ready=True)
        second.update(attention=True, alert_type='finished')
        snapshot('@9:agents11|@9:attention|@9:finished|@9:plan_ready|')
        second.update(question=True, alert_type='regular')
        snapshot('@9:agents12|@9:attention|@9:question|')
        second.update(window='@99')
        first.update(harness='pi')
        snapshot('')  # A known server never borrows a stale window-level alert.
        graph['updated'] -= 16
        snapshot('@9:attention|@9:question|')  # Old workers still publish a bounded window snapshot.
        self.assertEqual(sorted(p.name for p in root.iterdir()), sorted([legacy.name, path.name]))

    @unittest.skipUnless(hasattr(os, 'getuid'), 'requires same-user private state')
    def test_verified_external_harnesses_have_no_codex_quota(self):
        Path(self.socket).touch()
        root = status.alert_root()
        directory = root / 'harness'
        root.mkdir(mode=0o700, parents=True)
        directory.mkdir(mode=0o700)
        key = status.socket_key(self.socket)
        proc = self.home / 'proc'
        raw = b'@1 %1 11 1 0 1 1 0 0 -\n@2 %2 12 1 1 1 1 1 0 -\n'
        for index, harness in enumerate(('claude', 'pi'), start=1):
            pid = index + 10
            procdir = proc / str(pid)
            procdir.mkdir(parents=True)
            (procdir / 'stat').write_text(f'{pid} ({harness}) S 1 {pid} {pid} {pid} {pid}' + ' 0' * 13 + ' 123')
            doc = dict(schema=1, socket=key, pane=f'%{index}', harness=harness, thread=THREAD,
                       pid=pid, parent=pid, tty=pid, starttime=123, state='working' if index == 1 else 'idle',
                       plan=index == 1, plan_ready=False, agents=['1' * 32, '2' * 32] if index == 1 else [])
            path = directory / f'{key}-%{index}.json'
            path.write_text(json.dumps(doc))
            path.chmod(0o600)
        with patch.object(status, 'inventory', return_value=status.parse_inventory(raw)), \
                patch.object(status, 'plan_signals') as probe:
            self.assertEqual(status.status(self.socket, proc), '|@1:working|@1:plan|@1:claude|@1:agents2|@2:idle|@2:pi|')
            probe.assert_not_called()
            stat = proc / '11/stat'
            stat.write_text(stat.read_text().replace('123', '999'))
            self.assertEqual(status.status(self.socket, proc), '|@2:idle|@2:pi|')
            (proc / '12/stat').unlink()
            self.assertEqual(status.status(self.socket, proc), '')

    def tmux(self, *args):
        return subprocess.run(['tmux', '-S', self.socket, *args], cwd=self.home,
                              capture_output=True, timeout=3, check=True, text=True).stdout.strip()

    def server(self):
        if not all(self.tools.values()) or not hasattr(os, 'getuid'):
            self.skipTest('requires tmux and Bash on Unix')
        for name, tool in self.tools.items():
            (self.home / name).symlink_to(tool)
        os.environ['SHELL'] = self.tools['bash']
        self.tmux('-f', '/dev/null', 'new-session', '-d', '-s', 'fixture',
                  sys.executable, '-B', '-c', 'import time;time.sleep(30)')
        self.addCleanup(self.tmux, 'kill-server')

    def pane(self, width, lines, title):
        output = '\033[1;1HPRIVATE-FIXTURE\033[' + str(25 - len(lines)) + ';1H' + '\n'.join(lines)
        pane, win, pid = self.tmux('new-session', '-d', '-P', '-F', '#{pane_id} #{window_id} #{pane_pid}',
                                   '-x', str(width), '-y', '24', sys.executable, '-B', '-c',
                                   'import time;print(' + repr(output) + ',end="",flush=True);time.sleep(30)').split()
        end = time.monotonic() + 2
        while self.tmux('display-message', '-p', '-t', pane, '#{C:PRIVATE-FIXTURE}') != '1':
            self.assertLess(time.monotonic(), end)
            time.sleep(.02)
        self.tmux('select-pane', '-t', pane, '-T', title)
        return dict(pane=pane, window=win, pid=int(pid), state='working')

    def test_private_footer_at_40_53_80_120_and_exact_title_states(self):
        self.server()
        panes = []
        for width, footer in ((53, '  Thinking · Plan mode · 82% context left'),
                              (40, '  Plan mode · 8% context left'),
                              (40, '  Thinking · sample … Plan mode'),
                              (80, '  Working                       Plan mode (⇧tab to cycle)'),
                              (80, '  Working · Plan mode (shift+tab to cycle) · 99% context left'),
                              (120, '  Working          Plan mode (⇧tab to cycle) · IDE context'),
                              (120, '  Working · Plan mode · IDE context · 100% context left'),
                              (120, '  ? for shortcuts · Plan mode                 100% context left')):
            panes.append(self.pane(width, (footer,), 'project | Thinking… | PRIVATE'))
        expected = {p['pane']: 'plan' for p in panes}
        panes.append(self.pane(80, ('  Plan mode',) + ('',) * 5, 'Working...'))
        panes.append(self.pane(53, ('  Working · Plan mode · 82% context left',) + ('',) * 5, 'Working'))
        for text in ('  Planning metadata parsing', '  Explain Plan mode · 82% context left',
                     '  Plan mode · context left', '  Plan mode · 82% context left in history'):
            panes.append(self.pane(53, (text,), 'Working'))
        actual = status.plan_signals(self.socket, time.monotonic() + 1, panes)
        self.assertEqual(actual, expected)
        idle = [dict(p, state='idle') for p in panes]
        self.assertEqual(status.plan_signals(self.socket, time.monotonic() + 1, idle,
                                             idle_footer=True), actual)
        row = panes[0]
        proc = self.home / 'proc'
        pid = row['pid']
        directory = proc / str(pid)
        directory.mkdir(parents=True)
        (directory / 'stat').write_text(f'{pid} (codex) S 1 {pid} {pid} 7 {pid}')
        for title, tokens in (('Thinking', ['working', 'thinking', 'plan']),
                              ('project | Thinking... | PRIVATE', ['working', 'thinking', 'plan']),
                              ('Thinking | Waiting…', ['working', 'thinking', 'plan', 'waiting']),
                              ('Waiting | Working', ['working', 'plan', 'waiting']),
                              ('Waiting', ['waiting', 'plan']),
                              ('[ . ] Action Required | Thinking...', ['blocked', 'plan']),
                              ('[ ! ] Action Required | Waiting', ['blocked', 'plan']),
                              ('Working', ['working', 'plan']), ('Ready', ['idle', 'plan']),
                              ('Thinking ahead', ['idle', 'plan']), ('Planning metadata parsing', ['idle', 'plan'])):
            self.tmux('select-pane', '-t', row['pane'], '-T', title)
            self.assertEqual(status.status(self.socket, proc),
                             '|' + ''.join(row['window'] + ':' + token + '|' for token in tokens))
        with patch.object(status, 'plan_enabled', return_value=False):
            self.assertEqual(status.status(self.socket, proc), '|' + row['window'] + ':idle|')
        with patch.object(status, 'query') as probe:
            # The worker does not need an idle footer for delivery.
            self.assertEqual(status.plan_signals(self.socket, time.monotonic() + 1,
                                                 [dict(row, state='idle')]), {})
            probe.assert_not_called()

    def test_rapid_checks_reject_resumed_threads_and_editor_changes(self):
        self.server()
        row = dict(self.pane(53, ['  Plan mode · 82% context left'], 'Ready | ' + THREAD),
                   state='idle', title_id=THREAD, editor_token='-')
        def sample():
            return status.plan_signals(self.socket, None, [row], enabled=True, idle_footer=True, footers=set())
        self.assertEqual(sample(), {row['pane']: 'plan'})
        clipped = THREAD[:29] + '...'
        self.tmux('select-pane', '-t', row['pane'], '-T', 'Ready | ' + clipped)
        with self.assertRaises(status.StaleFooter):
            sample()
        row['title_id'] = clipped
        self.assertEqual(sample(), {row['pane']: 'plan'})
        self.tmux('set-option', '-p', '-t', row['pane'], '@dots-codex-editor', '123:insert')
        with self.assertRaises(status.StaleFooter):
            sample()
        row['editor_token'] = '123:insert'
        self.assertEqual(sample(), {row['pane']: 'plan'})
        self.tmux('select-pane', '-t', row['pane'], '-T', 'Ready | ' + 'f'*8 + clipped[8:])
        with self.assertRaises(status.StaleFooter):
            sample()

    def test_private_chooser_requires_matching_identity_and_options(self):
        self.server()
        ready = 'Ready | ' + THREAD
        rows = [dict(self.pane(width, CHOOSER, ready if width > 40 else ready[:-7] + '...'),
                     state='idle', thread=THREAD, thread_clipped=width == 40) for width in (40, 80, 120)]
        rows += [dict(self.pane(80, lines, title), state='idle', thread=THREAD) for lines, title in (
            (CHOOSER[:4], ready), (CHOOSER, ready + ' | other'), (CHOOSER, ready[:-1] + '2'),
            (CHOOSER + ('',) * 12, ready), (('  No pending choice',), ready))]
        raw = []
        query = status.query
        def record(*args):
            raw.append(query(*args))
            return raw[-1]
        with patch.object(status, 'query', side_effect=record):
            signals = status.plan_signals(self.socket, time.monotonic() + 1, rows)
        self.assertEqual(len(raw), 1)
        self.assertRegex(raw[0], rb'\A(?:%[0-9]+(?: [0-9]+){6}\n)+\Z')
        self.assertEqual(signals, {row['pane']: 'plan_ready' for row in rows[:3]})
        observed = set()
        self.assertEqual(status.plan_signals(self.socket, time.monotonic() + 1, rows,
                                             observed=observed), signals)
        self.assertEqual(observed, {r['pane'] for r in rows[:3] + rows[-1:]})
        observed.clear()
        for failed in (TimeoutError, b'%1 24 0 0 0 0 0 1\nmalformed', b''):
            with patch.object(status, 'query', side_effect=[failed]):
                status.plan_signals(self.socket, time.monotonic() + 1, rows, observed=observed)
                self.assertFalse(observed)
        status.plan_signals(self.socket, time.monotonic() + 1, rows, observed=observed, enabled=False)
        self.assertFalse(observed)
        for changes in (dict(pid=1), dict(window='@999'), dict(thread='-'), dict(thread_clipped=False)):
            self.assertEqual(status.plan_signals(self.socket, time.monotonic() + 1,
                                                 [dict(rows[0], **changes)], observed=observed), {})
            self.assertFalse(observed)

    def test_background_idle_footer_above_blank_rows_tracks_prompt(self):
        self.server()
        footer = '  ? for shortcuts             Plan mode (⇧tab to cycle)'
        # The idle composer can end well above the last screen row. Leave
        # nine empty rows below the footer and move back to the input line.
        def pane(cursor, flags='', text=footer):
            lines = ('› ', '', '', text) + ('',) * 8 + (f'\033[{cursor};3H' + flags,)
            row = self.pane(66, lines, 'Ready')
            self.tmux('new-window', '-a', '-t', row['window'], sys.executable, '-B', '-c',
                      'import time;time.sleep(30)')
            self.assertEqual(self.tmux('display-message', '-p', '-t', row['pane'], '#{window_active}'), '0')
            return dict(row, state='idle')
        rows = [pane(12), pane(19), pane(12, '\033[?25l'),
                pane(12, text='  ? for shortcuts · Plan mode · 82% context left')]
        result = status.plan_signals(self.socket, time.monotonic() + 1, rows, idle_footer=True)
        self.assertEqual(result, {rows[0]['pane']: 'plan', rows[3]['pane']: 'plan'})
        self.assertEqual(status.plan_signals(self.socket, time.monotonic() + 1, rows), {})


if __name__ == '__main__':
    unittest.main()
