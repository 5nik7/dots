#!/usr/bin/env python3
"""Isolated completion claims, compatible snapshots and activity aggregation."""
import json
import os
from pathlib import Path
import sqlite3
import time
import unittest
from unittest.mock import patch

import test_codex_alerts as queue
import test_codex_attention as topology

alerts = queue.alerts
attention = alerts.attention


@unittest.skipIf(os.name == 'nt', 'private tmux worker is a Unix adapter')
class Worker(unittest.TestCase):
    phases = queue.Queue.phases

    def setUp(self):
        queue.Queue.setUp(self)
        self.prefs['termux']['focus_policy'] = 'conservative'
        self.socket = str(self.root / 'first socket ü')
        self.other = str(self.root / 'other socket')
        for socket in (self.socket, self.other):
            Path(socket).touch()
        self.rows = [self.pane()]
        self.clock = self.enterContext(patch.object(alerts.time, 'time', return_value=time.time()))
        self.device = self.enterContext(patch.object(alerts, 'notify_device'))
        self.enterContext(patch.object(alerts, 'termux_tabs', return_value=[]))
        self.enterContext(patch.object(alerts, 'bounded', return_value=b''))
        self.real_snapshot = alerts.snapshot
        self.enterContext(patch.object(alerts, 'snapshot', side_effect=self.observe))
        self.enabled = self.enterContext(patch.object(alerts.status, 'plan_enabled', return_value=True))
        self.probe = self.enterContext(patch.object(alerts.status, 'plan_signals', return_value={}))

    def pane(self, pane='%2', thread=queue.THREAD, flags='0 0 0'):
        raw = f'@2 {pane} 123 {flags} {thread} $1 10\n'.encode()
        return dict(alerts.parse_inventory(raw)[0], focused=False)

    def observe(self, socket, deadline=None, *, topology=None, incoming_thread=None):
        if topology is not None:
            topology.update(clients=[])
        return self.rows

    def tick(self, socket=None, *, advance=1, deliver=True):
        self.clock.return_value += advance
        alerts.tick(socket or self.socket, self.prefs, deliver=deliver)

    def snapshot(self, socket=None):
        key = attention.socket_key(socket or self.socket)
        return json.loads((attention.root() / (key + '.json')).read_text())

    def test_foreground_chooser_survives_manual_ack_and_failed_probes_until_dismissed(self):
        self.probe.return_value = {'%2': 'plan_ready'}
        self.tick()
        self.device.assert_not_called()
        self.assertFalse(self.snapshot()['plan_ready'])
        event = queue.complete()
        alerts.record(event, self.prefs)
        self.tick(advance=.01)
        self.device.assert_called_once()
        self.assertEqual(self.device.call_args.kwargs['kind'], 'plan_ready')
        self.assertEqual(self.device.call_args.args[0], 'Codex plan ready')
        claimed = self.phases()[0]
        self.assertEqual(claimed['id'], alerts.normalize(event, self.prefs)['id'])
        self.assertEqual((claimed['kind'], claimed['phase'], claimed['message']), ('complete', 'alert', ''))
        self.probe.return_value = {}
        alerts.record(event, self.prefs)
        self.tick()
        self.assertEqual(self.snapshot()['alert_types'], {'@2': 'finished'})
        self.assertEqual(self.snapshot()['plan_ready'], ['@2'])
        pane = attention.load()[0]['panes'][0]
        self.assertEqual(pane['alert_type'], 'finished')
        self.assertEqual(attention.pane_alert_type(pane), 'plan_ready')
        self.assertNotIn('message', pane)
        alerts.acknowledge_pane(self.socket, '%2', thread=queue.THREAD)
        self.assertEqual(self.snapshot()['plan_ready'], ['@2'])
        self.rows[0]['selected'] = True
        self.tick(advance=700)
        self.assertEqual(self.snapshot()['plan_ready'], ['@2'])
        def dismissed(*args, observed, **kwargs):
            observed.add('%2')
            return {}
        self.probe.side_effect = dismissed
        self.tick(deliver=False)
        self.assertEqual(self.snapshot()['windows'], [])
        self.assertEqual(self.snapshot()['plan_ready'], [])
        alerts.record(event, self.prefs)
        self.tick()
        self.device.assert_called_once()

    def test_other_worker_and_early_negative_do_not_steal_the_claim(self):
        self.tick()
        alerts.record(queue.complete(), self.prefs)
        self.tick(advance=.01)  # Picker has not painted yet.
        self.rows = [self.pane(thread=queue.OTHER)]
        self.tick(self.other)
        self.device.assert_not_called()
        self.assertEqual(self.phases()[0]['phase'], 'candidate')
        self.rows = [self.pane()]
        self.probe.return_value = {'%2': 'plan_ready'}
        self.tick()
        self.tick(self.other)
        self.device.assert_called_once()
        self.assertEqual(self.device.call_args.kwargs['kind'], 'plan_ready')
        self.assertEqual(self.snapshot(self.other)['plan_ready'], ['@2'])
        self.assertEqual(self.snapshot()['plan_ready'], ['@2'])

    def test_multiple_choosers_clear_only_after_last_dismissal(self):
        self.probe.return_value = {'%2': 'plan_ready'}
        alerts.record(queue.complete(), self.prefs)
        self.clock.return_value += 1
        deadlines=[]
        alerts.tick(self.socket, self.prefs, deadlines=deadlines)
        self.assertEqual(deadlines, [self.clock.return_value + 1])
        self.tick(self.other)
        def dismissed(*args, observed, **kwargs):
            observed.add('%2')
            return {}
        self.probe.side_effect = dismissed
        self.tick(deliver=False)
        self.assertEqual(self.snapshot()['plan_ready'], ['@2'])
        self.tick(self.other)
        self.assertEqual(self.snapshot()['windows'], [])
        self.device.assert_called_once()

    def test_pre_completion_inventory_is_ignored_and_toast_targets_the_chooser(self):
        self.prefs['termux']['finished'] = dict(toast_format='detailed')
        self.rows.append(self.pane('%3'))
        self.probe.return_value = {'%3': 'plan_ready'}
        alerts.record(queue.complete(), self.prefs)
        self.tick(advance=-.01)
        self.device.assert_not_called()
        self.tick()
        self.device.assert_called_once()
        self.assertIn('/@2/%3', self.device.call_args.args[0])
        self.assertIn('Codex finished: Finished the work.', self.device.call_args.args[0])

    def test_plan_ready_can_override_detailed_finished_format(self):
        self.prefs['termux'].update(finished=dict(toast_format='detailed'),
                                    plan_ready=dict(toast_format='compact'))
        self.probe.return_value = {'%2': 'plan_ready'}
        alerts.record(queue.complete(message='private plan'), self.prefs)
        self.tick()
        self.assertEqual(self.device.call_args.args[0], 'Codex plan ready')
        self.assertEqual(self.device.call_args.kwargs['kind'], 'plan_ready')
        self.tick()
        self.device.assert_called_once()

    def test_selected_at_receipt_flashes_from_first_publication_with_live_duration(self):
        self.rows[0].update(selected=True, active=False)
        self.tick()
        alerts.record(queue.complete(), self.prefs)
        self.rows[0]['selected'] = False
        self.tick(advance=7)
        first = self.clock.return_value
        self.assertEqual(self.phases()[0]['expires'], first + 2)
        self.assertEqual(self.snapshot()['alert_types'], {'@2': 'finished'})
        self.rows[0]['selected'] = True
        self.tick(advance=1, deliver=False)
        self.assertEqual(self.snapshot()['windows'], ['@2'])
        self.clock.return_value = first + 2
        self.assertIsNone(alerts.expire_flashes(self.prefs))
        self.assertEqual(self.snapshot()['windows'], [])
        alerts.record(queue.complete(), self.prefs)
        self.tick()
        self.device.assert_called_once()
        alerts.record(queue.event('UserPromptSubmit') | {'turn_id': 'next'}, self.prefs)
        alerts.record(queue.complete(turn='next'), self.prefs)
        with patch.object(alerts.status, 'read_preferences', return_value={
                'options': {'indicators': {'finished': {'seconds': 9}}}}):
            self.tick()
        self.assertEqual(self.phases()[-1]['expires'], self.clock.return_value + 9)
        self.assertEqual(self.device.call_count, 2)

    def test_background_selection_clears_green_but_keeps_device_claim_even_before_delivery(self):
        self.rows[0].update(selected=False)
        self.tick()
        alerts.record(queue.complete(), self.prefs)
        self.tick()
        self.tick(advance=700)
        self.assertEqual(self.snapshot()['windows'], ['@2'])
        self.rows[0]['selected'] = True
        self.tick(deliver=False)
        self.assertEqual(self.snapshot()['windows'], [])
        self.assertEqual(self.phases()[0]['phase'], 'ack')
        self.rows[0]['selected'] = False
        alerts.record(queue.event('UserPromptSubmit') | {'turn_id': 'next'}, self.prefs)
        alerts.record(queue.complete(turn='next'), self.prefs)
        self.rows[0]['selected'] = True
        self.tick(advance=.01, deliver=False)
        self.rows[0]['selected'] = False
        self.tick()
        self.tick()
        self.assertEqual(self.snapshot()['windows'], [])
        self.assertEqual(self.device.call_count, 2)
        self.assertTrue(all(event['phase']=='ack' and not event['message'] for event in self.phases()))

    def test_external_chooser_dismissal_and_same_turn_finish_have_distinct_claims(self):
        self.rows[0].update(harness='claude', subagents=2, plan=True, plan_ready=True)
        prompt = queue.complete(message='private') | {'__harness': 'claude', '__plan_ready': True}
        alerts.record(prompt, self.prefs)
        self.tick()
        self.assertEqual(self.snapshot()['plan_ready'], ['@2'])
        self.assertIn('Claude Code finished', self.device.call_args.args[0])
        self.assertNotIn('private', self.device.call_args.args[0])
        pane = attention.load()[0]['panes'][0]
        self.assertEqual((pane['harness'], pane['subagents'], pane['plan']), ('claude', 2, True))
        self.probe.assert_not_called()
        alerts.record(queue.event('PlanDismissed') | {'__harness': 'claude'}, self.prefs)
        self.rows[0].update(plan_ready=False, plan=False)
        self.tick()
        self.assertEqual(self.snapshot()['windows'], [])
        alerts.record(prompt, self.prefs)
        alerts.record(prompt | {'__plan_ready': False}, self.prefs)
        self.tick()
        self.assertEqual(self.snapshot()['plan_ready'], [])
        self.assertEqual(self.snapshot()['alert_types'], {'@2':'finished'})
        self.assertEqual(self.device.call_count, 2)
        self.assertEqual(alerts.normalize(queue.event() | {'__harness': 'pi'}, self.prefs)['message'], 'Pi needs input')

    def test_compact_codex_format_keeps_pi_location_and_fixed_label(self):
        self.rows[0].update(harness='pi', state='waiting')
        alerts.record(queue.event() | {'__harness': 'pi'}, self.prefs)
        self.tick()
        self.device.assert_called_once()
        message = self.device.call_args.args[0]
        self.assertTrue(message.endswith('/@2/%2 · Pi needs input'), message)
        self.assertNotIn('Which option?', message)

    def test_unconfirmed_activity_and_out_of_order_tools_never_inflate_counts(self):
        alerts.record(queue.event('UserPromptSubmit'), self.prefs)
        with alerts.database() as db:
            db.execute('ALTER TABLE agents RENAME TO new_agents')
            db.execute('CREATE TABLE agents (parent TEXT, agent TEXT, turn TEXT, active INTEGER, updated REAL, '
                       'PRIMARY KEY(parent,agent,turn))')
            db.execute('INSERT INTO agents VALUES (?,?,?,?,?)',
                       (queue.THREAD, queue.OTHER, 'old', 1, self.clock.return_value))

        def check(signal, turn, expected):
            alerts.record(queue.event(signal) | dict(agent_id=queue.OTHER, turn_id=turn), self.prefs)
            self.tick()
            self.assertEqual(attention.load()[0]['panes'][0]['subagents'], expected)
        check('PostToolUse', 'old', 0)
        check('UserPromptSubmit', 'unregistered', 0)
        check('SubagentStart', 'fresh', 1)
        check('PostToolUse', 'old', 1)
        check('SubagentStop', 'fresh', 0)
        check('PostToolUse', 'fresh', 0)
        check('PostToolUse', 'unrelated', 0)

    def test_agent_count_tracks_unique_children_followups_and_parent_completion(self):
        def child(kind, turn='child-turn', agent=queue.OTHER):
            alerts.record(queue.event(kind) | dict(agent_id=agent, turn_id=turn,
                                                  last_assistant_message='private child'), self.prefs)
        def count():
            self.tick()
            return attention.load()[0]['panes'][0]['subagents']
        alerts.record(queue.event('UserPromptSubmit'), self.prefs)
        child('SubagentStart')
        child('SubagentStart')
        child('UserPromptSubmit')
        child('SubagentStart', agent='not-an-id')
        other = queue.OTHER[:-1] + '3'
        child('SubagentStart', agent=other)
        self.assertEqual(count(), 2)
        child('SubagentStop')
        child('SubagentStart')  # Late duplicate after the stop.
        self.assertEqual(count(), 1)
        child('UserPromptSubmit', 'follow-up')
        child('SubagentStop')
        self.assertEqual(count(), 2)
        child('PostToolUse', 'follow-up')
        alerts.record(queue.complete(thread=queue.OTHER, turn='follow-up'), self.prefs)
        self.assertEqual(self.phases(), [])
        self.device.assert_not_called()
        alerts.record(queue.complete(), self.prefs)
        child('UserPromptSubmit','late')
        self.assertEqual(count(), 0)
        self.device.assert_called_once()
        self.assertEqual(self.phases()[0]['turn'], 'turn-1')
        alerts.record(queue.event('UserPromptSubmit') | {'turn_id': 'next'}, self.prefs)
        child('SubagentStart','fresh')
        self.assertEqual(count(), 1)
        self.clock.return_value += alerts.AGENT_EXPIRE
        self.assertEqual(count(), 0)
        self.assertNotIn('private child', (attention.root() / 'overview.json').read_text())

    def test_agent_registration_outlives_idle_count_and_does_not_reopen_old_turn(self):
        def child(signal, turn):
            alerts.record(queue.event(signal) | dict(agent_id=queue.OTHER, turn_id=turn), self.prefs)
            self.tick()
            return attention.load()[0]['panes'][0]['subagents']

        alerts.record(queue.event('UserPromptSubmit'), self.prefs)
        self.assertEqual(child('SubagentStart', 'first'), 1)
        self.assertEqual(child('SubagentStop', 'first'), 0)
        self.clock.return_value += alerts.AGENT_EXPIRE + 10
        self.assertEqual(child('PostToolUse', 'first'), 0)
        self.assertEqual(child('UserPromptSubmit', 'first'), 0)
        self.assertEqual(child('UserPromptSubmit', 'follow-up'), 1)
        self.clock.return_value += alerts.AGENT_EXPIRE + 10
        self.assertEqual(child('PostToolUse', 'follow-up'), 0)
        self.assertEqual(child('UserPromptSubmit', 'new'), 1)

    def test_child_history_evicts_oldest_inactive_turn_before_active_agent(self):
        alerts.record(queue.event('UserPromptSubmit'), self.prefs)
        other = queue.OTHER[:-1] + '3'
        with patch.object(alerts, 'MAX_EVENTS', 2):
            for signal, agent, turn in (
                    ('SubagentStart', queue.OTHER, 'running'),
                    ('SubagentStart', other, 'first'),
                    ('SubagentStop', other, 'first'),
                    ('UserPromptSubmit', other, 'second')):
                alerts.record(queue.event(signal) | dict(agent_id=agent, turn_id=turn), self.prefs)
                self.clock.return_value += 1
            with alerts.database() as db:
                history = db.execute('SELECT turn, active FROM agents ORDER BY turn').fetchall()
            self.assertEqual([tuple(row) for row in history], [('running', 1), ('second', 1)])
        self.tick()
        self.assertEqual(attention.load()[0]['panes'][0]['subagents'], 2)

    def test_codex_tool_only_followup_requires_a_new_confirmed_child_turn(self):
        # On Codex 0.178 a reused child can emit PostToolUse and SubagentStop
        # without SubagentStart or UserPromptSubmit. The IDs are UUIDv7.
        def turn(offset):
            stamp = f'{int(1000 * (self.clock.return_value + offset)):012x}'
            return stamp[:8] + '-' + stamp[8:] + '-7000-8000-000000000000'

        def child(signal, child_turn, agent=queue.OTHER):
            alerts.record(queue.event(signal) | dict(agent_id=agent, turn_id=child_turn), self.prefs)
            self.tick(advance=.01)
            return attention.load()[0]['panes'][0]['subagents']

        parent, initial = turn(-10), turn(-8)
        alerts.record(queue.event('UserPromptSubmit') | dict(turn_id=parent), self.prefs)
        self.assertEqual(child('SubagentStart', 'turn-older-format'), 1)
        self.assertEqual(child('SubagentStop', 'turn-older-format'), 0)
        self.assertEqual(child('SubagentStart', initial), 1)
        self.assertEqual(child('SubagentStop', initial), 0)
        self.clock.return_value += 2
        follow = turn(-1)
        self.assertEqual(child('PostToolUse', follow, queue.OTHER[:-1] + '3'), 0)
        self.assertEqual(child('PostToolUse', turn(-14)), 0)
        self.assertEqual(child('PostToolUse', initial), 0)
        self.assertEqual(child('PostToolUse', initial[:-1] + '1'), 0)
        self.assertEqual(child('PostToolUse', turn(12)), 0)
        self.assertEqual(child('PostToolUse', 'unknown'), 0)
        self.assertEqual(child('PermissionRequest', follow), 0)
        self.assertEqual(child('PostToolUse', follow), 1)
        self.assertEqual(child('PostToolUse', follow), 1)
        self.assertEqual(child('SubagentStop', initial), 1)
        self.assertEqual(child('SubagentStop', follow), 0)
        self.assertEqual(child('PostToolUse', follow), 0)
        self.assertEqual(child('PostToolUse', turn(-1.5)), 0)
        self.clock.return_value += alerts.AGENT_EXPIRE + 50
        self.assertEqual(child('PostToolUse', turn(-alerts.AGENT_EXPIRE - 1)), 0)
        self.assertEqual(child('PostToolUse', turn(-1)), 1)
        parent = turn(0)
        alerts.record(queue.event('UserPromptSubmit') | dict(turn_id=parent), self.prefs)
        self.assertEqual(child('PostToolUse', turn(-.5)), 0)
        self.clock.return_value += 2
        alerts.record(queue.complete(turn=parent), self.prefs)
        self.assertEqual(child('PostToolUse', turn(-1)), 0)
        self.assertEqual(len(self.phases()), 1)

    def test_control_clients_are_excluded_and_another_pane_in_same_window_counts(self):
        row = f'@2 %2 123 1 1 1 {queue.THREAD} $1 10 0 1 0\n'.encode()
        parsed = alerts.parse_inventory(row)[0]
        self.assertTrue(parsed['thinking'] and parsed['background_wait'])
        self.assertEqual(parsed['state'], 'working')
        self.assertFalse(parsed['active'])
        blocked = alerts.parse_inventory(row[:-2] + b'1\n')[0]
        self.assertEqual(blocked['state'], 'waiting')
        self.assertFalse(blocked['background_wait'])
        self.enterContext(patch.object(alerts.status,'inventory',return_value=[parsed]))
        with patch.object(alerts.status,'processes',return_value={}), \
                patch.object(alerts.status,'foreground_panes',return_value=[parsed]), \
                patch.object(alerts,'bounded') as clients:
            clients.return_value=b'1 control %2 $1 /dev/pts/1 @2\n0 attached %7 $1 /dev/pts/2 @3\n'
            snapshot = self.real_snapshot(self.socket)
            self.assertFalse(snapshot[0]['selected'])
            clients.return_value += b'0 attached %8 $1 /dev/pts/3 @2\n'
            self.assertTrue(self.real_snapshot(self.socket)[0]['selected'])

    def test_plan_activity_and_unrelated_chooser_are_not_plan_completion(self):
        self.rows = [self.pane(flags='1 0 1'), self.pane('%3', queue.OTHER)]
        self.probe.return_value = {'%2': 'plan', '%3': 'plan_ready'}
        alerts.record(queue.complete(message='Implement this plan?'), self.prefs)
        self.tick()
        self.assertEqual(self.device.call_args.kwargs['kind'], 'finished')
        self.assertEqual(self.device.call_args.args[0], 'Codex finished')
        self.assertFalse(self.snapshot()['plan_ready'])
        pane = attention.load()[0]['panes'][0]
        self.assertEqual((pane['state'], pane['thinking'], pane['plan']), ('working', True, True))
        self.assertEqual(attention.display_state(pane), 'plan')
        self.rows = [self.pane(flags='1 1 1')]
        self.tick()
        pane = attention.load()[0]['panes'][0]
        self.assertEqual(attention.display_state(pane), 'waiting')
        self.assertFalse(pane['thinking'])
        self.assertTrue(pane['plan'])
        self.device.assert_called_once()

    def test_outstanding_question_overrides_plan_ready_until_answered(self):
        self.rows.append(self.pane('%3', queue.OTHER, '0 1 0'))
        self.probe.return_value = {'%2': 'plan_ready'}
        alerts.record(queue.complete(), self.prefs)
        alerts.record(queue.event() | dict(session_id=queue.OTHER), self.prefs)
        self.tick()
        self.assertCountEqual([call.kwargs['kind'] for call in self.device.call_args_list],
                              ['regular', 'plan_ready'])
        with alerts.database() as db:
            alerts.acknowledge(db, 'thread=?', (queue.OTHER,))
        self.tick()
        self.assertEqual(self.snapshot()['alert_types'], {'@2': 'regular'})
        self.assertFalse(self.snapshot()['plan_ready'])
        alerts.record(queue.event('PostToolUse') | dict(session_id=queue.OTHER), self.prefs)
        self.tick()
        self.assertEqual(self.snapshot()['plan_ready'], ['@2'])
        self.assertEqual(self.device.call_count, 2)

    def test_disabled_probe_does_not_delay_completion_or_change_thinking(self):
        self.enabled.return_value = False
        self.rows = [self.pane(flags='1 0 1')]
        alerts.record(queue.complete(), self.prefs)
        self.tick(advance=.01)
        self.probe.assert_not_called()
        self.assertEqual(self.device.call_args.kwargs['kind'], 'finished')
        self.assertEqual(attention.display_state(attention.load()[0]['panes'][0]), 'thinking')

    def test_interrupted_completion_and_ambiguous_thread_never_alert(self):
        self.probe.return_value = {'%2': 'plan_ready'}
        alerts.record(queue.complete(), self.prefs)
        alerts.record(queue.complete(thread=queue.OTHER), self.prefs)
        self.rows = alerts.resolve_threads([self.pane(thread=queue.THREAD[:29] + '...')])
        self.assertEqual(self.rows[0]['thread'], '-')
        self.tick()
        alerts.record(queue.event('Interrupt'), self.prefs)
        self.rows = [self.pane()]
        self.tick()
        self.device.assert_not_called()
        self.assertFalse(self.snapshot()['windows'])

    def test_old_database_keeps_alert_acks_and_event_ids(self):
        directory = attention.root()
        directory.mkdir(mode=0o700, parents=True)
        path = directory / 'events.sqlite3'
        path.touch(mode=0o600)
        db = sqlite3.connect(path)
        try:
            db.execute('''CREATE TABLE events (id TEXT PRIMARY KEY, thread TEXT, turn TEXT, request TEXT,
                kind TEXT, created REAL, phase TEXT, message TEXT, seen INTEGER DEFAULT 0,
                resolved INTEGER DEFAULT 0)''')
            for index, phase in enumerate(('alert', 'ack')):
                db.execute('INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                           (str(index), queue.THREAD, 'turn', '', 'complete', time.time(), phase, '', 1, 0))
            db.commit()
        finally:
            db.close()
        self.probe.return_value = {'%2': 'plan_ready'}
        self.tick()
        self.assertEqual([(r['id'], r['phase'], r['plan_ready']) for r in self.phases()],
                         [('0', 'alert', 0), ('1', 'ack', 0)])
        self.assertEqual(self.snapshot()['alert_types'], {'@2': 'finished'})
        self.assertFalse(self.snapshot()['plan_ready'])
        self.device.assert_not_called()


@unittest.skipIf(os.name == 'nt', 'Termux delivery adapter')
class Delivery(unittest.TestCase):
    setUp = queue.Queue.setUp

    def test_yellow_toast_and_inherited_finished_vibration_arguments(self):
        palette = attention.root().parent / 'current/theme/palette.json'
        palette.parent.mkdir(parents=True)
        palette.write_text(json.dumps(dict(colors=dict(yellow='#eeaa00', bright_green='#00ee00'))))
        self.prefs['termux']['finished'] = dict(toast_foreground='bright_green',
            toast_background='#123456', toast_short=True, toast_gravity='top',
            vibration_ms=271, force_vibration=False, vibration_count=1)
        message = 'Codex finished: literal $(never)'
        with patch.object(alerts.shutil, 'which', side_effect=lambda name: name), \
                patch.object(alerts, 'bounded', return_value=b'') as requests:
            alerts.notify_device(message, self.prefs, wait=True, kind='plan_ready')
        self.assertCountEqual([call.args[0] for call in requests.call_args_list], [
            ['termux-toast', '-b', '#123456', '-c', '#eeaa00', '-g', 'top', '-s', '--', message],
            ['termux-vibrate', '-d', '271']])


class Aggregation(unittest.TestCase):
    setUp = topology.Attention.setUp
    process = topology.Attention.process
    publish = topology.Attention.publish

    def test_legacy_typed_flags_and_mixed_groups(self):
        panes = self.server['panes']
        pane = panes[1]
        pane.update(alert_type='finished', plan_ready=True, state='working', thinking=True)
        self.publish()
        self.assertEqual(attention.load(), [self.server])
        def tab():
            return attention.tab_states([self.server], self.proc, typed=True)[0][(20, 200, 'pts/2')]
        self.assertEqual(attention.display_state(tab()), 'thinking')
        panes.append(dict(pane, pane='%3', thinking=False, plan_ready=False))
        self.assertEqual(attention.display_state(tab()), 'thinking')  # Yellow owns the marker.
        self.assertEqual(tab()['alert_type'], 'plan_ready')
        pane['plan'] = True
        self.assertEqual(attention.display_state(tab()), 'plan')
        self.assertTrue(tab()['thinking'])
        panes.append(dict(pane, pane='%4', question=True, state='waiting', plan=False,
                          thinking=False, plan_ready=False, attention=False, alert_type=None))
        self.assertEqual(attention.display_state(tab()), 'question')
        self.assertEqual(tab()['alert_type'], 'regular')
        panes.pop()
        self.server['clients'] = []
        _, badge = attention.tab_states([self.server], self.proc, typed=True)
        self.assertEqual(badge, dict(count=1, alert_type='plan_ready'))
        for field in ('thinking', 'plan', 'plan_ready'):
            with self.subTest(field=field), patch.dict(pane, {field: 'true'}):
                self.publish()
                self.assertEqual(attention.load(), [])


if __name__ == '__main__':
    unittest.main()
