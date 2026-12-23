#!/usr/bin/env python3
"""Passive Codex discovery and transport with synthetic RPC and owned user roots."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import queue
import unittest
from unittest.mock import Mock, patch

from test_menus import MenuFixture
from todo_codex import Backend, CapabilityError, RPC, TransportError
from todo_discovery import SOURCES, discover, events, load_task, notification, read_goal
from todo_index import opened


def plan(key, text, completed=1001):
    return dict(turnId='turn-' + key, startedAtMs=1000, completedAtMs=completed,
                item=dict(type='plan', id=key, text=text))


class History:
    """An intentionally narrow server. Every non-observational request fails the test."""

    def __init__(self, project):
        self.project = project
        self.active, self.archived = {}, {}
        self.goals, self.items = {}, {}
        self.calls = []
        self.page_size = 1

    def add(self, key, *, archived=False, **attributes):
        task = dict(id=key, cwd=str(self.project), name='Title ' + key, status={'type': 'idle'},
                    updatedAt=1, sessionId=key, preview='do-not-copy-this-preview')
        task.update(attributes)
        (self.archived if archived else self.active)[key] = task
        return task

    def call(self, method, params):
        self.calls.append((method, params))
        if method == 'thread/list':
            assert params['useStateDbOnly'] is True and set(params['sourceKinds']) == set(SOURCES)
            assert params['modelProviders'] == []
            source = self.archived if params['archived'] else self.active
            values = [v for k, v in source.items() if k in params.get('includedThreadIds', source)]
            values.sort(key=lambda t: t['updatedAt'], reverse=True)
        elif method == 'thread/goal/get':
            goal = self.goals.get(params['threadId'])
            if isinstance(goal, Exception):
                raise goal
            return dict(goal=goal)
        elif method == 'thread/items/list':
            values = self.items.get(params['threadId'], [])
            if isinstance(values, Exception):
                raise values
            if params['sortDirection'] == 'desc':
                values = values[::-1]
        else:
            raise AssertionError('Unexpected RPC ' + method)
        start = int(params.get('cursor') or 0)
        end = start + min(self.page_size, params['limit'])
        return dict(data=values[start:end], nextCursor=str(end) if end < len(values) else None)


class Discovery(MenuFixture):
    def setUp(self):
        super().setUp()
        self.project = Path(self.env['DOTS'])
        self.project.mkdir()
        self.rpc = History(self.project)
        self.index = self.enterContext(opened('fixture', write=True))
        self.enterContext(patch('tmux_workspaces.configured_projects', return_value=[self.project]))
        self.enterContext(patch('tmux_workspaces.shutil.which', return_value=None))

    def test_all_sources_cross_project_archive_and_filtered_history(self):
        self.rpc.add('task')
        self.rpc.add('child', parentThreadId='task', sessionId='task')
        self.rpc.add('other', cwd=str(self.home))
        self.rpc.add('archive', archived=True, name=None)
        self.rpc.goals['archive'] = ValueError('unavailable')
        self.rpc.goals['task'] = dict(threadId='task', status='paused', objective='Ship',
                                      tokenBudget=450, tokensUsed=55, extra='do-not-copy-this-goal-field')
        self.rpc.items['task'] = [
            dict(turnId='turn', item=dict(type='userMessage', id='p', text='do-not-copy-this-prompt')),
            plan('a', 'Proposal A'), plan('b', 'Proposal B')]
        self.rpc.items['archive'] = [plan('c', 'Old proposal')]
        self.assertEqual(discover(self.rpc, self.index), dict(tasks=4, plans=3, gaps=1))
        tasks = dict(self.index.rows('task'))
        self.assertEqual(tasks['task']['scope']['root'], str(self.project))
        self.assertEqual(tasks['other']['scope']['kind'], 'global')
        self.assertEqual(tasks['child']['parent'], 'task')
        self.assertEqual(tasks['task']['goal']['tokensUsed'], 55)
        self.assertTrue(tasks['archive']['archived'])
        self.assertFalse(tasks['archive']['goal_available'])
        self.assertEqual([p['text'] for p in self.index.plans('task')], ['Proposal A', 'Proposal B'])
        self.assertEqual([p['text'] for p in self.index.plans('archive')], ['Old proposal'])
        self.assertNotIn('do-not-copy', json.dumps([tasks, self.index.plans('task')]))
        self.assertFalse((self.project / '.dots').exists())
        self.assertEqual(discover(self.rpc, self.index)['tasks'], 0)
        self.assertEqual(discover(self.rpc, self.index, history=True)['plans'], 0)

    def test_incremental_reconnect_and_archive_of_older_link(self):
        task = self.rpc.add('task', updatedAt=1)
        self.rpc.add('recent', updatedAt=12)
        self.rpc.add('old', archived=True, updatedAt=11)
        self.rpc.add('older', archived=True, updatedAt=9)
        self.rpc.goals['task'] = dict(threadId='task', status='active', objective='Ship')
        discover(self.rpc, self.index)
        self.rpc.archived['task'] = self.rpc.active.pop('task')
        self.rpc.goals['task'] = ValueError('archived')
        discover(self.rpc, self.index, changed=['task'])
        saved = self.index.get('task', 'task')
        self.assertTrue(saved['archived'])
        self.assertFalse(saved['goal_available'])
        self.assertEqual(saved['goal']['objective'], 'Ship')
        self.rpc.archived.pop('task')
        discover(self.rpc, self.index, changed=['task'])
        self.assertFalse(self.index.get('task', 'task')['available'])
        self.rpc.active['task'] = task
        self.rpc.goals['task'] = None
        discover(self.rpc, self.index, changed=['task'])
        saved = self.index.get('task', 'task')
        self.assertTrue(saved['available'])
        self.assertIsNone(saved['goal'])
        self.assertFalse(saved['archived'])

    def test_discovery_continues_both_page_cursors(self):
        self.rpc.add('task')
        self.rpc.add('other')
        self.rpc.items['task'] = [plan(str(i), 'Version ' + str(i)) for i in range(4)]
        with patch('todo_discovery.MAX_ITEM_PAGES', 1), patch('todo_discovery.MAX_THREAD_PAGES', 1):
            first = discover(self.rpc, self.index)
            self.assertGreater(first['gaps'], 0)
            self.assertTrue(self.index.get('discovery', 'active')['cursor'])
            for _ in range(4):
                discover(self.rpc, self.index)
        self.assertEqual(len(self.index.rows('task')), 2)
        self.assertTrue(self.index.get('task', 'task')['plans_available'])
        self.assertEqual([p['item'] for p in self.index.plans('task')], ['0', '1', '2', '3'])

    def test_discovery_ignores_unfinished_plans_and_preserves_identity(self):
        self.rpc.add('task')
        self.rpc.items['task'] = [plan('a', 'Streaming', completed=None),
                                  plan('b', 'api_key=fixture-credential'), plan('c', 'Valid')]
        self.rpc.goals['task'] = dict(threadId='wrong', status='paused', objective='Wrong')
        report = discover(self.rpc, self.index)
        self.assertEqual(report['gaps'], 1)
        self.assertFalse(self.index.get('task', 'task')['goal_available'])
        self.assertFalse(self.index.get('task', 'task')['plans_available'])
        self.assertEqual([p['text'] for p in self.index.plans('task')], ['Valid'])
        with self.assertRaises(ValueError):
            read_goal(self.rpc, 'task')

    def test_history_disabled_skips_archives_and_earlier_proposals(self):
        self.rpc.add('archive', archived=True)
        self.rpc.add('older', updatedAt=1)
        self.rpc.add('task', updatedAt=3)
        self.rpc.items['task'] = [plan('old', 'Old', 1100), plan('new', 'New', 3100)]
        with patch('todo_discovery.time.time', return_value=2):
            discover(self.rpc, self.index, include_history=False)
        self.assertFalse(any(p.get('archived') or p.get('threadId') == 'older' and
                             method == 'thread/items/list' for method, p in self.rpc.calls))
        self.assertEqual([p['item'] for p in self.index.plans('task')], ['new'])
        discover(self.rpc, self.index)
        self.assertTrue(self.index.get('task', 'archive')['archived'])
        self.assertEqual({p['item'] for p in self.index.plans('task')}, {'new', 'old'})

    def test_recent_paging_stops_at_cutoff_and_history_can_be_reenabled(self):
        self.rpc.add('task', updatedAt=3)
        self.rpc.add('other', updatedAt=3)
        self.rpc.items['task'] = [plan('old', 'Old', 1100), plan('a', 'A', 3100), plan('b', 'B', 3200)]
        self.rpc.items['other'] = [plan('other', 'Other', 1100)]
        with patch('todo_discovery.time.time', return_value=2), \
                patch('todo_discovery.MAX_ITEM_PAGES', 1), patch('todo_discovery.MAX_THREAD_PAGES', 1):
            for _ in range(4):
                discover(self.rpc, self.index, include_history=False)
            self.assertEqual({p['item'] for p in self.index.plans('task')}, {'a', 'b'})
            self.assertTrue(self.index.get('task', 'task')['plans_available'])
            self.assertEqual(self.index.plans('other'), [])
            for _ in range(4):
                discover(self.rpc, self.index)
        self.assertEqual({p['item'] for p in self.index.plans('task')}, {'old', 'a', 'b'})
        self.assertEqual({p['item'] for p in self.index.plans('other')}, {'other'})

    def test_unavailable_capability_differs_from_goal_clear_and_disconnect(self):
        self.rpc.add('task')
        self.rpc.add('other')
        self.rpc.goals['task'] = CapabilityError('disabled')
        self.rpc.items['task'] = CapabilityError('unsupported')
        self.assertEqual(discover(self.rpc, self.index)['gaps'], 2)
        self.assertEqual(sum(m == 'thread/goal/get' for m, _ in self.rpc.calls), 1)
        self.assertFalse(self.index.get('task', 'task')['plans_available'])
        self.rpc.goals['task'] = TransportError('offline')
        with self.assertRaises(TransportError):
            discover(self.rpc, self.index, changed=['task'])

    def test_load_task_validates_thread_scope_and_goal(self):
        self.rpc.add('good')
        self.rpc.add('child', parentThreadId='good')
        self.rpc.add('archive', archived=True)
        self.rpc.add('missing', cwd=str(self.project / 'missing'))
        self.rpc.add('ephemeral', ephemeral=True)
        data = load_task(self.rpc, self.index, 'good')
        self.assertTrue(data['goal_available'])
        self.assertEqual(data, self.index.get('task', 'good'))
        for key in ('child', 'archive', 'missing', 'ephemeral', 'bad/path'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                load_task(self.rpc, self.index, key)

    def test_queue_only_accepts_safe_progress_and_completed_plans(self):
        self.rpc.add('task')
        discover(self.rpc, self.index)
        def event(method, **params):
            return notification(dict(method=method, params=dict(threadId='task', turnId='turn', **params)))
        self.assertIsNone(event('item/plan/delta', delta='private'))
        self.assertIsNone(event('item/completed', item=dict(type='agentMessage', text='private')))
        self.assertEqual(event('thread/goal/updated', goal=dict(objective='private')),
                         dict(method='thread/goal/updated', thread='task'))
        self.assertTrue(event('turn/plan/updated', plan=[dict(step='api_key=example123', status='pending')])['gap'])
        steps = [dict(step='Implement', status='inProgress')]
        drained = [event('turn/plan/updated', plan=steps, explanation='private'),
                   event('item/completed', item=plan('plan', 'Proposal')['item'])]
        self.rpc.take_events = lambda: (drained, True)
        self.assertEqual(events(self.rpc, self.index), {'task'})
        self.assertEqual(self.index.get('steps', 'task')['steps'], steps)
        self.assertTrue(self.index.get('discovery', 'missed'))
        events(self.rpc, self.index)
        self.assertEqual(len(self.index.plans('task')), 1)
        self.assertNotIn('private', json.dumps(drained))


class Transport(unittest.TestCase):
    def test_serialized_rpc_and_bounded_notifications(self):
        incoming = queue.Queue()
        sent = []
        def send(payload):
            request = json.loads(payload)
            sent.append(request['method'])
            if 'id' in request:
                incoming.put(json.dumps(dict(id=request['id'], result={'echo': request['method']})))
        rpc = RPC(send, incoming.get, lambda: incoming.put(None))
        self.addCleanup(rpc.close)
        incoming.put(json.dumps(dict(method='item/tool/requestUserInput', id=65, params={'prompt': 'private'})))
        for i in range(80):
            incoming.put(json.dumps(dict(method='thread/started', params=dict(thread=dict(id='t' + str(i))))))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(rpc.call, ['one', 'two']))
        self.assertEqual(results, [{'echo': 'one'}, {'echo': 'two'}])
        self.assertEqual(sent[:2], ['initialize', 'initialized'])
        self.assertEqual(len(sent), 4)
        records, missed = rpc.take_events()
        self.assertTrue(missed)
        self.assertEqual(len(records), 64)
        self.assertEqual(records[-1], {'thread': 't79', 'method': 'thread/started'})
        self.assertEqual(rpc.take_events(), ([], False))

    def test_errors_are_sanitized_and_disconnects_propagate(self):
        incoming = queue.Queue()
        def send(payload):
            request = json.loads(payload)
            if request['method'] == 'initialize':
                incoming.put(json.dumps(dict(id=request['id'], result={})))
            elif request['method'] == 'disconnect':
                incoming.put(None)
            elif request['method'] != 'initialized':
                code = -32601 if request['method'] == 'unsupported' else -32000
                incoming.put(json.dumps(dict(id=request['id'], error={'code': code, 'message': 'PRIVATE'})))
        rpc = RPC(send, incoming.get, lambda: incoming.put(None))
        self.addCleanup(rpc.close)
        for method, expected in [('unsupported', CapabilityError), ('missing', ValueError),
                                 ('disconnect', TransportError)]:
            with self.subTest(method=method), self.assertRaises(expected) as caught:
                rpc.call(method)
            self.assertNotIn('PRIVATE', str(caught.exception))

    def test_no_daemon_start_in_passive_mode(self):
        backend = object.__new__(Backend)
        backend.termux = False
        backend.environment = {}
        backend.executable = 'fixture'
        process = Mock()
        with patch('todo_codex.subprocess.run') as start, \
                patch('todo_codex.subprocess.Popen', return_value=process) as spawn, \
                patch('todo_codex.RPC') as factory, backend.connect(passive=True) as rpc:
            self.assertIs(rpc, factory.return_value)
            start.assert_not_called()
            self.assertEqual(spawn.call_args.args[0], ['fixture', 'app-server', 'proxy'])


if __name__ == '__main__':
    unittest.main()
