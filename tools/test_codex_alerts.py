#!/usr/bin/env python3
"""Owned notification queues, inert Android tools and private tmux consumers."""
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

import test_codex_status as codex
import configure_codex_notifications as setup

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('alerts', ROOT / 'config/tmux/codex-alerts.py')
alerts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(alerts)
THREAD = '00000000-0000-4000-a000-000000000001'
OTHER = '00000000-0000-4000-a000-000000000002'


def fixture_preferences():
    # User-editable notification preferences must not change fixture behavior.
    return alerts.preferences(dict(schema=1,enabled=True,poll_seconds=5,
        unfocused_only=True,clear_on_view=True,
        events=dict(choices=True,approvals=True,completion=True),
        termux=dict(enabled=True,focus_policy='conservative',excerpt_chars=240)))


def fixture_bridge(root):
    import tomlkit
    checkout=root/'alert checkout'
    shutil.copytree(ROOT/'lib/dots',checkout/'lib/dots',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    target=checkout/'config/tmux'
    target.mkdir(parents=True)
    for name in ('codex-alerts.py','codex-status.py','status_styles.py','codex_compactions.py'):
        shutil.copy2(ROOT/'config/tmux'/name,target/name)
    (target/'codex-alerts.toml').write_text(tomlkit.dumps(fixture_preferences()))
    return str(target/'codex-alerts.py')


def event(kind='PreToolUse', request='request-1', **extra):
    return dict(session_id=THREAD, turn_id='turn-1', hook_event_name=kind,
                tool_name='request_user_input', tool_use_id=request,
                tool_input={'questions': [{'question': 'Which option?', 'options': []}]}, **extra)


def complete(thread=THREAD, turn='turn-1', message='Finished the work.'):
    return {'type': 'agent-turn-complete', 'thread-id': thread, 'turn-id': turn, 'last-assistant-message': message}


class Portable(unittest.TestCase):
    def test_refresh_signals_each_server_once_without_forcing_client_jobs(self):
        with patch.object(alerts, 'bounded', side_effect=[OSError(), b'']) as run:
            alerts.refresh(['first', 'first', 'second'])
        self.assertEqual(run.call_count, 2)
        for call, socket in zip(run.call_args_list, ('first', 'second')):
            args, = call.args
            self.assertEqual(args[:-1], ['tmux', '-S', socket, 'set-option', '-g', '@dots-status-revision'])
            self.assertTrue(args[-1].isdecimal())

    def test_observational_event_shapes_and_toml_preservation(self):
        prefs = fixture_preferences()
        self.assertEqual(alerts.normalize(complete(), prefs)['kind'], 'complete')
        self.assertEqual(alerts.normalize(event(), prefs)['kind'], 'choice')
        self.assertIsNone(alerts.normalize({'type': 'agent-turn-failed', 'thread-id': THREAD}, prefs))
        self.assertIsNone(alerts.normalize(event() | {'session_id': '../bad'}, prefs))
        original = '# user comment\n[tui]\nstatus_line = ["model"]\nterminal_title = ["thread-id", "project-name"]\n'
        changed = setup.merge_config(original, ['python', 'bridge.py', 'notify'])
        self.assertIn('# user comment', changed)
        self.assertIn('status_line = ["model"]', changed)
        parsed = setup.tomllib.loads(changed)
        self.assertEqual(parsed['tui']['terminal_title'][-1], 'thread-id')
        self.assertTrue(parsed['features']['hooks'])

    def test_status_title_layout_is_explicit_and_keeps_final_identity(self):
        from codex_title import RECOMMENDED_ITEMS
        original = '[tui]\nstatus_line = ["model"]\nterminal_title = ["spinner", "status", "git-branch"]\n'
        for requested in (False, True):
            merged = setup.merge_config(original, ['notify'], status_title=requested)
            tui = setup.tomllib.loads(merged)['tui']
            self.assertEqual(tui['status_line'], ['model'])
            self.assertEqual(tui['terminal_title'], list(RECOMMENDED_ITEMS) if requested
                             else ['spinner', 'status', 'git-branch', 'thread-id'])
            self.assertEqual(tui['terminal_title'][-1], 'thread-id')


@unittest.skipIf(os.name == 'nt', 'private runtime queue is a Unix/tmux adapter')
class Queue(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dots-alert-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / 'home space ü'
        self.home.mkdir()
        self.env = {key: os.environ[key] for key in ('PATH', 'PREFIX', 'LD_PRELOAD', 'LD_LIBRARY_PATH') if key in os.environ}
        self.env.update(HOME=str(self.home), CODEX_HOME=str(self.home / '.codex'),
                        XDG_STATE_HOME=str(self.root / 'state'), XDG_CONFIG_HOME=str(self.root / 'config'),
                        XDG_CACHE_HOME=str(self.root / 'cache'), XDG_DATA_HOME=str(self.root / 'data'),
                        XDG_RUNTIME_DIR=str(self.root / 'run'), TERMUX_VERSION='fixture')
        self.environment = patch.dict(os.environ, self.env, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.prefs = fixture_preferences()
        # Existing focus cases exercise terminals that actually report focus.
        # The stock Termux policy has its own conservative regressions below.
        self.prefs['termux']['focus_policy'] = 'terminal'

    def test_termux_unknown_focus_retains_alert_until_explicit_ack(self):
        self.prefs['termux']['focus_policy'] = 'conservative'
        self.panes(focused=True)
        with patch.object(alerts, 'focused_at_receipt', return_value=True) as focus:
            alerts.record(event(), self.prefs)
            focus.assert_not_called()
        self.assertEqual(len(self.run_events()), 1)
        self.assertEqual(self.run_events(False), [])
        self.assertEqual(self.phases()[0]['phase'], 'alert')
        row = dict(pane='%2', thread=THREAD)
        with patch.object(alerts, 'snapshot', return_value=[row]), patch.object(alerts, 'tick'), \
                patch.object(alerts, 'bounded', return_value=b'/dev/pts/9\t%2\n'):
            with self.assertRaises(ValueError):
                alerts.acknowledge_pane('/unused/socket', '%2', client='/dev/pts/8')
            with self.assertRaises(ValueError):
                alerts.acknowledge_pane('/unused/socket', '%2', thread=OTHER)
            self.assertEqual(self.phases()[0]['phase'], 'alert')
            alerts.acknowledge_pane('/unused/socket', '%2', client='/dev/pts/9')
        self.assertEqual(self.phases()[0]['phase'], 'ack')
        self.assertEqual(self.run_events(), [])

    def test_termux_policy_does_not_change_linux_focus(self):
        self.prefs['termux']['focus_policy'] = 'conservative'
        with patch.dict(os.environ, TERMUX_VERSION=''):
            self.panes(focused=True)
            alerts.record(event(), self.prefs)
            self.assertEqual(self.run_events(), [])
            self.assertEqual(self.phases()[0]['phase'], 'ack')

    def test_short_identity_resolution_is_unique_bounded_and_read_only(self):
        short = THREAD[:29] + '...'
        def resolve(incoming=None):
            return alerts.resolve_threads([dict(thread=short)], incoming)[0]['thread']
        self.assertEqual(resolve(), '-')
        self.assertEqual(resolve(THREAD), THREAD)
        self.assertFalse(alerts.status.alert_root().exists())
        alerts.record(event(), self.prefs)
        self.assertEqual(resolve(), THREAD)
        # An acknowledged collision must still prevent resolution, including at
        # receipt of the first event for another thread with the same prefix.
        self.assertEqual(short, OTHER[:29] + '...')
        self.assertEqual(resolve(OTHER), '-')
        alerts.record(complete(thread=OTHER), self.prefs)
        with alerts.database() as db:
            alerts.acknowledge(db, 'thread=?', (OTHER,))
        self.assertEqual(resolve(), '-')
        with alerts.database() as db:
            db.execute('DELETE FROM events WHERE thread=?', (OTHER,))
            db.execute('INSERT INTO turns VALUES (?,?,1)', (OTHER, 'old-turn'))
        self.assertEqual(resolve(), '-')
        self.assertEqual(alerts.resolve_threads([dict(thread=THREAD)])[0]['thread'], THREAD)
        with patch.object(alerts, 'MAX_EVENTS', 1):
            self.assertIsNone(alerts.known_threads())
            self.assertEqual(resolve(), '-')
        path = alerts.status.alert_root() / 'events.sqlite3'
        before = path.read_bytes(), path.stat().st_mtime_ns
        self.assertEqual(resolve(), '-')
        self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)
        path.chmod(0o644)
        self.assertIsNone(alerts.known_threads())
        self.assertEqual(resolve(THREAD), '-')

    def test_linked_windows_and_location_snapshot(self):
        self.prefs['termux']['finished'] = dict(toast_format='detailed')
        rows = alerts.parse_inventory((f'@2 %2 123 1 1 {THREAD} $1 10\n'
                                       f'@2 %2 123 1 1 {THREAD} $2 11\n').encode())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['sessions'], [dict(id='$1', created=10), dict(id='$2', created=11)])
        self.panes()
        graph = dict(panes=rows, clients=[dict(session='$1', tty='pts/3')],
                     tabs=[dict(pid=7, started=100, tty='pts/3')])
        with alerts.database() as db:
            db.execute('INSERT INTO topology VALUES (?,?)', ('socket-a', json.dumps(graph)))
        alerts.record(complete(message='x' * 300), self.prefs)
        messages = self.run_events()
        self.assertEqual(len(messages), 1)
        self.assertLessEqual(len(messages[0]), 240)
        self.assertIn('Termux 1', messages[0])
        self.assertIn('$1/@2/%2', messages[0])
        self.assertIn('Codex finished: ', messages[0])
        self.assertTrue(messages[0].endswith('…'))
        document = json.loads((alerts.status.alert_root() / 'overview.json').read_text())
        self.assertTrue(document['servers'][0]['panes'][0]['attention'])
        self.assertNotIn('message', document['servers'][0]['panes'][0])

    def test_format_is_resolved_at_claim_time_including_already_queued_excerpts(self):
        self.panes()
        self.prefs['termux']['toast_format'] = 'detailed'
        alerts.record(event(), self.prefs)
        self.assertIn('Which option?', self.phases()[0]['message'])
        self.prefs['termux']['toast_format'] = 'compact'
        self.assertEqual(self.run_events(), ['Codex needs input'])
        self.assertEqual(self.phases()[0]['message'], '')
        self.prefs['termux']['toast_format'] = 'detailed'
        self.assertEqual(self.run_events(), [])
        alerts.record(event(request='second'), self.prefs)
        self.assertEqual(self.run_events(), ['Codex needs input: Which option?'])
        alerts.record(complete(), self.prefs)
        self.assertEqual(self.run_events(), ['Codex finished'])

    def panes(self, focused=False, state='waiting', socket='socket-a', thread=THREAD, window='@2', pane='%2'):
        with alerts.database() as db:
            db.execute('INSERT OR REPLACE INTO sockets VALUES (?,?,?)', (socket, '/unused/' + socket, time.time()))
            db.execute('INSERT OR REPLACE INTO panes VALUES (?,?,?,?,?,?)', (socket, pane, window, thread, state, focused))

    def run_events(self, deliver=True):
        with alerts.database() as db:
            return alerts.reconcile(db, self.prefs, time.time(), deliver)[0]

    def phases(self):
        with alerts.database() as db:
            return [dict(row) for row in db.execute('SELECT * FROM events ORDER BY created,id')]

    def test_choice_focus_ack_reload_dedup_and_erasure(self):
        alerts.record(event(), self.prefs)
        self.panes()
        self.assertEqual(self.run_events(), ['Codex needs input'])
        self.assertEqual(self.phases()[0]['message'], '')
        self.assertEqual(self.phases()[0]['phase'], 'alert')
        alerts.record(event(), self.prefs)
        self.assertEqual(self.run_events(), [])
        self.panes(focused=True)
        self.assertEqual(self.run_events(deliver=False), [])
        self.assertEqual(self.phases()[0]['phase'], 'ack')
        self.panes()
        self.assertEqual(self.run_events(), [])
        alerts.record(event(request='request-2'), self.prefs)
        self.assertEqual(len(self.run_events()), 1)

    def test_focused_questions_never_alert_when_later_unfocused(self):
        self.panes(focused=True)
        alerts.record(event(), self.prefs)
        self.assertEqual(self.run_events(), [])
        self.panes()
        self.assertEqual(self.run_events(), [])
        self.assertTrue(all(row['phase'] == 'ack' for row in self.phases()))

    def test_completion_is_event_not_idle_and_new_prompt_clears(self):
        self.panes(state='idle')
        self.assertEqual(self.run_events(), [])
        alerts.record(complete(), self.prefs)
        self.assertEqual(self.run_events(), ['Codex finished'])
        alerts.record(event('UserPromptSubmit'), self.prefs)
        self.assertEqual(self.phases()[0]['phase'], 'ack')
        alerts.record(event('UserPromptSubmit') | {'turn_id': 'turn-2'}, self.prefs)
        alerts.record(complete(), self.prefs)
        self.assertEqual(self.run_events(), [])
        alerts.record(complete(turn='turn-2'), self.prefs)
        self.assertEqual(len(self.run_events()), 1)

    def test_approval_must_reach_waiting_and_resolution_clears(self):
        payload = event('PermissionRequest') | {'tool_name': 'Bash', 'tool_input': {'description': 'Allow the command?'}}
        alerts.record(payload, self.prefs)
        self.panes(state='working')
        self.assertEqual(self.run_events(), [])
        self.panes(state='waiting')
        self.assertEqual(self.run_events(), ['Codex needs approval'])
        self.panes(state='working')
        self.assertEqual(self.run_events(), [])
        self.assertEqual(self.phases()[0]['phase'], 'ack')

    def test_auto_approval_cannot_alert_for_a_later_choice(self):
        payload = event('PermissionRequest') | {'tool_name': 'Bash', 'tool_input': {'command': 'true', 'description': 'Run?'}}
        alerts.record(payload, self.prefs)
        self.panes(state='working')
        self.assertEqual(self.run_events(), [])
        alerts.record(payload | {'hook_event_name': 'PostToolUse', 'tool_input': {'command': 'true'}}, self.prefs)
        alerts.record(event(), self.prefs)
        self.panes(state='waiting')
        self.assertEqual(self.run_events(), ['Codex needs input'])

    def test_repeated_identical_approval_after_resolution_is_new_event(self):
        payload = event('PermissionRequest') | {'tool_name': 'Bash', 'tool_input': {'command': 'true', 'description': 'Run?'}}
        self.panes()
        alerts.record(payload, self.prefs)
        self.assertEqual(len(self.run_events()), 1)
        alerts.record(payload, self.prefs)
        self.assertEqual(self.run_events(), [])
        alerts.record(payload | {'hook_event_name': 'PostToolUse'}, self.prefs)
        alerts.record(payload, self.prefs)
        self.assertEqual(len(self.run_events()), 1)

    def test_selected_at_receipt_is_preserved_even_before_worker_tick(self):
        self.panes()
        with patch.object(alerts.status, 'socket_key', return_value='socket-a'), \
                patch.object(alerts, 'snapshot', return_value=[{'thread': THREAD, 'focused': True, 'selected': True}]):
            alerts.record(complete(), self.prefs)
        self.assertEqual(self.phases()[0]['phase'], 'candidate')
        self.assertEqual(self.phases()[0]['selected'], 1)
        self.assertEqual(self.run_events(), ['Codex finished'])
        self.assertGreater(self.phases()[0]['expires'], time.time())
        self.assertEqual(self.run_events(), [])

    def test_async_acceptance_is_not_answer_and_same_pane_waiting_wins(self):
        self.prefs['termux']['toast_format'] = 'detailed'
        payload = event() | {'tool_name': 'functions.request_user_input_async',
                             'tool_input': {'questions': [{'title': 'A or B?'}]}}
        alerts.record(payload, self.prefs)
        alerts.record(payload | {'hook_event_name': 'PostToolUse'}, self.prefs)
        self.panes(state='waiting')
        self.assertEqual(self.run_events(), ['Codex needs input: A or B?'])
        rows = alerts.parse_inventory(f'@2 %2 123 1 1 {THREAD}\n'.encode())
        self.assertEqual(rows[0]['state'], 'waiting')

    def test_multiple_panes_sockets_one_delivery_and_shared_focus(self):
        self.panes()
        self.panes(socket='socket-b', pane='%3', window='@8')
        self.panes(socket='socket-a', pane='%4', window='@2', thread=OTHER, state='working')
        alerts.record(event(), self.prefs)
        self.assertEqual(len(self.run_events()), 1)
        for key in ('socket-a', 'socket-b'):
            self.assertTrue(json.loads((alerts.status.alert_root() / (key + '.json')).read_text())['windows'])
        self.panes(socket='socket-b', pane='%3', window='@8', focused=True)
        self.assertEqual(self.run_events(False), [])
        self.assertEqual(self.phases()[0]['phase'], 'ack')
        self.assertEqual(json.loads((alerts.status.alert_root() / 'socket-a.json').read_text())['windows'], [])

    def test_cancel_answer_exit_and_unmatched_expiry(self):
        self.panes()
        alerts.record(event(), self.prefs)
        alerts.record(event('PostToolUse'), self.prefs)
        self.assertEqual(self.run_events(), [])
        alerts.record(event('Interrupt'), self.prefs)
        alerts.record(complete(), self.prefs)
        self.assertEqual(self.run_events(), [])
        self.assertEqual(len(self.phases()), 1)
        alerts.record(event('UserPromptSubmit') | {'turn_id': 'turn-2'}, self.prefs)
        alerts.record(complete(turn='turn-2'), self.prefs)
        self.run_events()
        with alerts.database() as db:
            db.execute('DELETE FROM panes')
        self.run_events()
        self.assertTrue(all(row['phase'] == 'ack' for row in self.phases()))
        alerts.record(complete(thread=OTHER), self.prefs)
        with alerts.database() as db:
            alerts.reconcile(db, self.prefs, time.time() + 601)
        self.assertTrue(all(row['message'] == '' for row in self.phases()))

    def test_notification_arguments_palette_message_and_failure(self):
        binary = self.root / 'bin'
        binary.mkdir()
        log = self.root / 'calls'
        for name in ('termux-toast', 'termux-vibrate'):
            script = binary / name
            script.write_text('#!' + sys.executable + '\nimport json,sys\n'
                              f'with open({str(log)!r}, "a") as out: out.write(json.dumps(sys.argv[1:])+"\\n")\n'
                              + ('sys.exit(1)\n' if name.endswith('vibrate') else ''))
            script.chmod(0o700)
        os.environ['PATH'] = str(binary) + os.pathsep + os.environ['PATH']
        palette = Path(self.env['XDG_STATE_HOME']) / 'dots/current/theme/palette.json'
        palette.parent.mkdir(parents=True)
        palette.write_text(json.dumps({'colors': {'dark_background': '#123456', 'warning': '#abcdef'}}))
        message = alerts.excerpt('choice', '\x1b[31mWhich\noption? $(touch NEVER) #{x}\x00', 240)
        alerts.notify_device(message, self.prefs)
        calls = [json.loads(row) for row in log.read_text().splitlines()]
        self.assertCountEqual(calls, [['-d', '300', '-f'],
                                ['-b', '#123456', '-c', '#abcdef', '-g', 'middle', '--', message]])
        self.assertNotIn('\x1b', message)
        self.assertNotIn('\n', message)
        self.assertFalse((self.home / 'NEVER').exists())
        self.assertEqual(len(alerts.excerpt('complete', 'ü' * 300, 240)), 240)
        palette.write_text('{"colors": {"warning": "#bad"}}')
        self.assertEqual(alerts.colors(self.prefs), ('#000000', '#ffff00'))
        del os.environ['TERMUX_VERSION']
        alerts.notify_device('not Android', self.prefs)
        self.assertEqual(len(log.read_text().splitlines()), 2)

    def test_android_requests_start_independently_and_remain_bounded(self):
        import threading
        ready = threading.Barrier(2)
        calls = []
        def request(command, timeout):
            calls.append((command[0], timeout))
            ready.wait(timeout=3)  # Neither tool waits for the other's response.
            if command[0] == 'termux-vibrate':
                raise TimeoutError('fixture slow API')
            return b''
        with patch.object(alerts.shutil, 'which', side_effect=lambda command: command), \
                patch.object(alerts, 'bounded', side_effect=request):
            alerts.notify_device('fixture', self.prefs)
        self.assertCountEqual(calls, [('termux-vibrate', 5), ('termux-toast', 5)])

    def test_bounded_subprocess_and_unsafe_runtime(self):
        start = time.monotonic()
        with self.assertRaises((TimeoutError, subprocess.SubprocessError)):
            alerts.bounded([sys.executable, '-c', 'import time; time.sleep(10)'], timeout=.05)
        self.assertLess(time.monotonic() - start, 1)
        with self.assertRaises(ValueError):
            alerts.bounded([sys.executable, '-c', 'print("x"*200000)'])
        root = alerts.status.alert_root()
        root.parent.mkdir(parents=True)
        root.symlink_to(self.home, target_is_directory=True)
        with self.assertRaises(ValueError), alerts.database():
            pass

    def test_setup_preview_preserves_config_hooks_notify_and_undo(self):
        home = Path(self.env['CODEX_HOME'])
        home.mkdir()
        original = '# preserved\nmodel = "private-model"\nnotify = ["old-notifier", "--flag"]\n[tui]\nstatus_line = ["model"]\n'
        (home / 'config.toml').write_text(original)
        original_hooks = {'hooks': {'PermissionRequest': [{'hooks': [{'type': 'command', 'command': 'my-existing-hook'}]}]}}
        (home / 'hooks.json').write_text(json.dumps(original_hooks))
        before = sorted(str(p.relative_to(self.root)) for p in self.root.rglob('*'))
        operations, guards = setup.plan(home)
        self.assertEqual(before, sorted(str(p.relative_to(self.root)) for p in self.root.rglob('*')))
        self.assertEqual((home / 'config.toml').read_text(), original)
        store = setup.Store(Path(self.env['XDG_STATE_HOME']) / 'dots')
        result = store.apply('codex-notifications-setup', operations, guards, retain=True)
        text = (home / 'config.toml').read_text()
        self.assertIn('# preserved', text)
        self.assertIn('model = "private-model"', text)
        marker = json.loads((home / 'dots-notifications.json').read_text())
        self.assertEqual(marker['previous_notify'], ['old-notifier', '--flag'])
        handlers = json.loads((home / 'hooks.json').read_text())['hooks']['PermissionRequest']
        self.assertEqual(handlers[0], original_hooks['hooks']['PermissionRequest'][0])
        self.assertNotIn('PostCompact', json.loads((home / 'hooks.json').read_text())['hooks'])
        for name in ('SubagentStart', 'SubagentStop'):
            handler = json.loads((home / 'hooks.json').read_text())['hooks'][name][0]['hooks'][0]
            self.assertEqual(handler['command'], marker['hook_command'])
        self.assertEqual(setup.plan(home)[0], [])
        ops, undo_guards, catalogs = store.inverse(result['id'])
        store.apply('codex-notifications-undo', ops, undo_guards, retain=True, catalogs=catalogs)
        self.assertEqual((home / 'config.toml').read_text(), original)
        self.assertFalse((home / 'dots-notifications.json').exists())

    def test_status_title_setup_declares_observer_only_on_request(self):
        from codex_title import RECOMMENDED_ITEMS
        home = Path(self.env['CODEX_HOME'])
        home.mkdir()
        original = '# preserve\n[tui]\nterminal_title = ["project-name"]\n'
        (home / 'config.toml').write_text(original)
        prior = {'hooks': [{'type': 'command', 'command': 'preserved-hook'}]}
        hooks = json.dumps({'hooks': {'PostCompact': [prior]}})
        (home / 'hooks.json').write_text(hooks)
        def run(*args):
            result = subprocess.run([sys.executable, '-B', str(ROOT/'tools/configure_codex_notifications.py'),
                                     *args], env=self.env, text=True, capture_output=True, check=True, timeout=15)
            self.assertNotIn('preserved-hook', result.stdout)
            return [json.loads(line) for line in result.stdout.splitlines()]
        self.assertFalse(run('--status-title')[0]['apply'])
        self.assertEqual((home / 'config.toml').read_text(), original)
        self.assertEqual((home / 'hooks.json').read_text(), hooks)
        tx = run('--status-title', '--apply')[1]['id']
        groups = json.loads((home / 'hooks.json').read_text())['hooks']['PostCompact']
        marker = json.loads((home / 'dots-notifications.json').read_text())
        self.assertEqual(groups[0], prior)
        self.assertEqual(groups[1]['hooks'][0]['command'], marker['hook_command'])
        self.assertEqual(setup.tomllib.loads((home / 'config.toml').read_text())['tui']['terminal_title'],
                         list(RECOMMENDED_ITEMS))
        self.assertEqual(setup.plan(home, status_title=True)[0], [])
        self.assertEqual(setup.plan(home)[0], [])
        run('--undo', tx, '--apply')
        self.assertEqual((home / 'config.toml').read_text(), original)
        self.assertEqual((home / 'hooks.json').read_text(), hooks)

    def test_post_compact_hook_is_silent_private_and_separate_from_attention(self):
        import codex_compactions as counts
        home = Path(self.env['CODEX_HOME'])
        home.mkdir()
        marker = dict(schema=1, owner='dots-codex-alerts', bridge=fixture_bridge(self.root))
        (home / 'dots-notifications.json').write_text(json.dumps(marker))
        root = alerts.status.alert_root()
        clipped = THREAD[:29] + '...'
        self.assertIsNone(counts.count(clipped))
        self.assertFalse(root.exists())
        def send(**fields):
            payload = dict(session_id=THREAD, turn_id='synthetic', hook_event_name='PostCompact',
                           trigger='manual', transcript_path='NEVER-READ', message='NEVER-STORED')
            result = subprocess.run([sys.executable, '-B', marker['bridge'], 'hook'],
                                    input=json.dumps(payload | fields), env=self.env,
                                    capture_output=True, text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, '', ''))
        send(agent_id=OTHER)
        send(trigger='unknown')
        send(session_id=clipped)
        self.assertFalse(root.exists())
        send()
        send(trigger='auto')
        path = root / 'events.sqlite3'
        self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.assertNotIn(b'NEVER-', path.read_bytes())
        before = {file: file.stat().st_mtime_ns for file in root.iterdir()}
        self.assertEqual(counts.count(THREAD), 2)
        self.assertEqual(counts.count(clipped), 2)
        for invalid in (THREAD[:28]+'...', THREAD[:29], '', None, '../', OTHER):
            self.assertIsNone(counts.count(invalid))
        self.assertEqual({file: file.stat().st_mtime_ns for file in root.iterdir()}, before)
        with alerts.database() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0], 0)
            db.execute('INSERT INTO turns VALUES (?,?,1)', (OTHER, 'stopped'))
        self.assertIsNone(counts.count(clipped))
        self.assertEqual(counts.count(THREAD), 2)
        path.chmod(0o644)
        self.assertIsNone(counts.count(THREAD))

    def test_compaction_counters_are_bounded_by_recent_observations(self):
        import codex_compactions as counts
        another = '11111111-2222-4333-a444-555555555555'
        with patch.object(counts, 'MAX_THREADS', 2):
            for thread in (THREAD, OTHER, THREAD, another):
                counts.observe(dict(session_id=thread, hook_event_name='PostCompact', trigger='auto'),
                               alerts.database)
        self.assertEqual(counts.count(THREAD), 2)
        self.assertIsNone(counts.count(OTHER))
        self.assertEqual(counts.count(another), 1)

    def test_setup_guards_drift_and_linked_configs(self):
        home = Path(self.env['CODEX_HOME'])
        home.mkdir()
        config = home / 'config.toml'
        config.write_text('model = "first"\n')
        operations, guards = setup.plan(home)
        config.write_text('model = "changed"\n')
        store = setup.Store(Path(self.env['XDG_STATE_HOME']) / 'dots')
        with self.assertRaises(ValueError):
            store.apply('codex-notifications-setup', operations, guards, retain=True)
        self.assertFalse((home / 'hooks.json').exists())
        config.unlink()
        config.symlink_to(self.home / 'missing')
        with self.assertRaises(ValueError):
            setup.plan(home)

    def test_hook_cli_is_silent_and_existing_notify_survives_queue_failure(self):
        home = Path(self.env['CODEX_HOME'])
        home.mkdir()
        log = self.root / 'forwarded'
        previous = self.root / 'previous.py'
        previous.write_text('import pathlib,sys\n' + f'pathlib.Path({str(log)!r}).write_text(sys.argv[1])\n')
        marker = dict(schema=1, owner='dots-codex-alerts', bridge=fixture_bridge(self.root),
                      previous_notify=[sys.executable, str(previous)])
        (home / 'dots-notifications.json').write_text(json.dumps(marker))
        root = alerts.status.alert_root()
        root.parent.mkdir(parents=True)
        root.symlink_to(self.home, target_is_directory=True)
        raw = json.dumps(complete())
        run = subprocess.run([sys.executable, '-B', marker['bridge'], 'notify', raw],
                             env=self.env, capture_output=True, text=True, timeout=5)
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, '', ''))
        self.assertEqual(log.read_text(), raw)
        run = subprocess.run([sys.executable, '-B', marker['bridge'], 'hook'], input='not json',
                             env=self.env, capture_output=True, text=True, timeout=5)
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, '', ''))


@unittest.skipUnless(codex.status.TMUX and sys.platform in ('linux', 'android'), 'native tmux/procfs required')
class Native(unittest.TestCase):
    setUp = codex.Native.setUp
    command = codex.Native.command
    pid = codex.Native.pid
    view = codex.Native.view
    color = codex.Native.color

    def title_id(self):
        return THREAD

    def test_real_inventory_attention_edges_focus_and_expiry(self):
        pane = self.inner('new-window', '-d', '-P', '-F', '#{pane_id}', '-n', 'agent', self.command('alert'))
        self.pid('alert')
        self.inner('select-pane', '-t', pane, '-T', f'[ ! ] Action Required | Working | {self.title_id()}')
        self.view()
        self.inner('select-window', '-t', ':0')
        socket = self.base[self.base.index('-S') + 1]
        prefs = fixture_preferences()
        with patch.dict(os.environ, self.env, clear=True), patch.object(alerts, 'notify_device') as device:
            alerts.record(event(), prefs)
            rows = alerts.snapshot(socket)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['thread'], THREAD)
            self.assertEqual(rows[0]['state'], 'waiting')
            self.assertFalse(rows[0]['focused'])
            alerts.record(event(), prefs)
            alerts.tick(socket, prefs)
            device.assert_called_once()
            label = '▏1 agent  ▕'
            for width in (40, 80, 120):
                self.outer('resize-window', '-t', 'view', '-x', str(width), '-y', '24')
                alerts.tick(socket, prefs)
                row = self.color(label, (255, 85, 85))
                self.assertTrue(self.fixture.plain(row).rstrip().endswith('▕' + label))
                for offset, char in enumerate(label):
                    fg = (17, 34, 51) if char in '▏▕' else (255, 85, 85)
                    self.assertEqual(self.fixture.colors_at(row, label, offset),
                                     {'fg': fg, 'bg': (1, 2, 3)})
                    self.assertTrue(self.fixture.bold_at(row, label, offset))
            self.inner('select-window', '-t', pane)
            alerts.tick(socket, prefs, deliver=False)
            self.assertEqual(alerts.status.attention(socket, '|@1:waiting|'), '@1:question|')
            row = self.color(label, (85, 255, 85), marker_color=('', (255, 85, 85)))
            for offset in (0, len(label)-1):
                self.assertEqual(self.fixture.colors_at(row, label, offset),
                                 {'fg': (17, 34, 51), 'bg': (85, 102, 119)})
            self.inner('select-window', '-t', ':0')
            alerts.tick(socket, prefs)
            device.assert_called_once()
            alerts.atomic_snapshot(alerts.status.socket_key(socket), ['@1'], time.time() - 16)
            self.assertEqual(alerts.status.attention(socket, '|@1:waiting|'), '')
            self.inner('select-pane', '-t', pane, '-T', f'Ready | {self.title_id()}')
            alerts.record(complete(), prefs)
            # Exercise a normal poll after the chooser repaint grace interval.
            with alerts.database() as db:
                db.execute("UPDATE events SET created=created-1 WHERE kind='complete'")
            alerts.tick(socket, prefs)
            self.inner('set', '-g', '@dots-window-finished-fg', '#55ff55')
            self.color('▏1 agent \u00a0▕', (85, 255, 85))
            self.assertEqual(device.call_count, 2)
            session = self.inner('display-message', '-p', '#{session_name}')
            self.inner('rename-window', '-t', pane, session)
            self.color('▏1 \u00a0▕', (85, 255, 85))

    def test_native_worker_exclusive_lock_callback_and_snapshot(self):
        import tomlkit
        pane = self.inner('new-window', '-d', '-P', '-F', '#{pane_id}', '-n', 'agent', self.command('worker'))
        self.pid('worker')
        self.inner('select-pane', '-t', pane, '-T', f'Waiting | {self.title_id()}')
        socket = self.base[self.base.index('-S') + 1]
        env = dict(self.env, CODEX_HOME=str(self.fixture.home / '.codex'), TERMUX_VERSION='fixture')
        home = Path(env['CODEX_HOME'])
        home.mkdir()
        bridge = fixture_bridge(self.root)
        # Keep the same worker running through a red input request and the
        # following green completion. Test the actual device argv, not just
        # the event type or the aggregate window style.
        prefs = fixture_preferences()
        prefs['termux'].update(toast_foreground='bright_red', finished=dict(toast_foreground='bright_green'))
        Path(bridge).with_suffix('.toml').write_text(tomlkit.dumps(prefs))
        palette = Path(env['XDG_STATE_HOME']) / 'dots/current/theme/palette.json'
        palette.parent.mkdir(parents=True, exist_ok=True)
        palette.write_text(json.dumps(dict(colors=dict(bright_red='#f38ba8', bright_green='#a6e3a1'))))
        (home / 'dots-notifications.json').write_text(json.dumps(dict(schema=1, owner='dots-codex-alerts', bridge=bridge)))
        calls = self.root / 'android-calls'
        for name in ('termux-toast', 'termux-vibrate'):
            tool = self.fixture.tools / name
            tool.write_text('#!' + sys.executable + '\nimport json,pathlib,sys\n'
                            + f'with pathlib.Path({str(calls)!r}).open("a") as f:'
                              'f.write(json.dumps(sys.argv[1:])+"\\n")\n')
            tool.chmod(0o700)
        hook = subprocess.run([sys.executable, '-B', bridge, 'hook'], input=json.dumps(event()),
                              env=env, capture_output=True, text=True, timeout=5)
        self.assertEqual((hook.returncode, hook.stdout, hook.stderr), (0, '', ''))
        worker = subprocess.Popen([sys.executable, '-B', bridge, 'watch', '--socket', socket], env=env,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        def stop():
            worker.terminate()
            worker.wait(timeout=3)
        self.addCleanup(stop)
        def check_delivery(count, message, color):
            deadline = time.monotonic() + 9
            while not calls.exists() or len(calls.read_text().splitlines()) < 2 * count:
                self.assertLess(time.monotonic(), deadline)
                time.sleep(.05)
            commands = [json.loads(line) for line in calls.read_text().splitlines()]
            toasts = [cmd for cmd in commands if '-c' in cmd]
            self.assertEqual(len(toasts), count)
            self.assertEqual(len(commands), 2 * count)
            self.assertEqual(toasts[-1][-2:], ['--', message])
            self.assertEqual(toasts[-1][toasts[-1].index('-c') + 1], color)
        check_delivery(1, 'Codex needs input', '#f38ba8')
        duplicate = subprocess.run([sys.executable, '-B', bridge, 'watch', '--socket', socket], env=env,
                                   capture_output=True, timeout=3)
        self.assertEqual(duplicate.returncode, 0)
        with patch.dict(os.environ, env, clear=True):
            self.assertIn(':attention|', alerts.status.status(socket))
        self.inner('select-pane', '-t', pane, '-T', f'Ready | {self.title_id()}')
        done = subprocess.run([sys.executable, '-B', bridge, 'notify', json.dumps(complete())],
                              env=env, capture_output=True, text=True, timeout=5)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, '', ''))
        check_delivery(2, 'Codex finished', '#a6e3a1')

    def test_real_selected_window_timer_expires_while_device_is_still_busy(self):
        pane = self.inner('new-window', '-P', '-F', '#{pane_id}', '-n', 'timed', self.command('timed'))
        self.pid('timed')
        self.inner('select-pane', '-t', pane, '-T', f'Ready | {self.title_id()}')
        self.inner('set-option', '-g', 'status-interval', '60')
        self.view()
        socket = self.base[self.base.index('-S') + 1]
        env = dict(self.env, CODEX_HOME=str(self.fixture.home / '.codex'), TERMUX_VERSION='fixture')
        bridge = fixture_bridge(self.root)
        home = Path(env['CODEX_HOME'])
        home.mkdir()
        (home / 'dots-notifications.json').write_text(json.dumps(dict(schema=1, owner='dots-codex-alerts', bridge=bridge)))
        done = self.root / 'slow-toast'
        for name in ('termux-toast', 'termux-vibrate'):
            tool = self.fixture.tools / name
            body = ("import pathlib,time\ntime.sleep(3.5)\n" + f"pathlib.Path({str(done)!r}).touch()\n"
                    if name == 'termux-toast' else 'pass\n')
            tool.write_text('#!' + sys.executable + '\n' + body)
            tool.chmod(0o700)
        worker = subprocess.Popen([sys.executable, '-B', bridge, 'watch', '--socket', socket],
                                  env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        def stop():
            worker.terminate()
            worker.wait(timeout=3)
        self.addCleanup(stop)
        with patch.dict(os.environ, env, clear=True):
            path = alerts.status.alert_root() / (alerts.status.socket_key(socket) + '.json')
            def wait_for(test, timeout):
                limit = time.monotonic() + timeout
                while not test():
                    self.assertIsNone(worker.poll())
                    self.assertLess(time.monotonic(), limit)
                    time.sleep(.02)
            # Startup can span the initial failed inventory and one regular retry.
            wait_for(path.exists, 12)
            callback = subprocess.run([sys.executable, '-B', bridge, 'notify', json.dumps(complete())],
                                      env=env, capture_output=True, timeout=5)
            self.assertEqual((callback.returncode, callback.stdout, callback.stderr), (0, b'', b''))
            def green():
                return json.loads(path.read_text())['alert_types'] == {'@1': 'finished'}
            wait_for(green, 3)
            published = time.monotonic()
            wait_for(lambda: not green(), 3.2)
            self.assertGreater(time.monotonic() - published, 1.7)
            self.assertFalse(done.exists())
            wait_for(done.exists, 3)


class NativeShortTitles(Native):
    def title_id(self):
        return THREAD[:29] + '...'

    def test_short_title_validation_focus_at_first_receipt_and_approval(self):
        pane = self.inner('new-window', '-d', '-P', '-F', '#{pane_id}', '-n', 'agent', self.command('short'))
        self.pid('short')
        self.view()
        socket = self.base[self.base.index('-S') + 1]
        prefs = fixture_preferences()
        short = self.title_id()
        with patch.dict(os.environ, self.env, clear=True), patch.object(alerts, 'notify_device') as device:
            # Only an exact final field is transported, even if earlier fields
            # contain valid full IDs. No other title text reaches Python.
            for title, expected in [(short, short), (f'Working | {short}  ', short),
                                    (f'{THREAD} | Waiting | {short}', short),
                                    (f'Waiting | {short} | extra', '-'),
                                    (f'Waiting | {THREAD[:28]}...', '-'),
                                    (f'Waiting | {THREAD[:29]}…', '-'),
                                    (f'Waiting | prefix{short}', '-')]:
                self.inner('select-pane', '-t', pane, '-T', title)
                raw = alerts.status.inventory(socket, time.monotonic() + 1, alerts.INVENTORY, alerts.parse_inventory)
                self.assertEqual(next(p for p in raw if p['pane'] == pane)['thread'], expected)
            self.inner('select-pane', '-t', pane, '-T', f'Waiting | {short}')
            self.inner('select-window', '-t', pane)
            alerts.tick(socket, prefs)
            self.assertEqual(alerts.snapshot(socket)[0]['thread'], '-')
            alerts.record(event(), prefs)
            with alerts.database() as db:
                self.assertEqual(db.execute('SELECT phase FROM events').fetchone()[0], 'ack')
            alerts.tick(socket, prefs)
            device.assert_not_called()
            self.inner('select-window', '-t', ':0')
            approval = event('PermissionRequest') | {'tool_name': 'Bash', 'tool_input': {'description': 'Allow?'}}
            alerts.record(approval, prefs)
            alerts.tick(socket, prefs)
            self.color('▏1 agent  ▕', (255, 85, 85))
            device.assert_called_once()
            alerts.acknowledge_pane(socket, pane, thread=THREAD)
            self.assertEqual(alerts.status.attention(socket, '|@1:waiting|'), '@1:question|')
            # Retired full IDs continue to make matching prefixes ambiguous.
            alerts.record(complete(thread=OTHER), prefs)
            self.assertEqual(alerts.snapshot(socket)[0]['thread'], '-')
            with self.assertRaises(ValueError):
                alerts.acknowledge_pane(socket, pane, thread=THREAD)
            alerts.tick(socket, prefs)
            device.assert_called_once()


if __name__ == '__main__':
    unittest.main()
