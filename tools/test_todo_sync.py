#!/usr/bin/env python3
"""CLI, user choices, hook input and worker integration in an owned private index."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import signal
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_todo_reconcile import Fixture, Server
from todo_cli import main
from todo_core import Goals, scope, state_root
from todo_index import opened
from todo_plan import Link
import todo_sync
import todo_worker as worker


class Commands(Fixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch('todo_codex.Backend', side_effect=AssertionError('No connection')))
        self.enterContext(patch('todo_discovery.scope', return_value=self.selected))
        self.enterContext(patch('todo_sync_cli.setting', side_effect=lambda key, default: default))
        self.server = Server(dict(id='thread-one', session='one', parent=None, title='Task café',
                                  cwd=str(self.root), scope=self.selected, archived=False, goal=None,
                                  goal_available=True, status='idle', plans_available=False, updated=10))

    def call(self, *args, error=None, standalone=False):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            result = main([*args, '--json'], standalone=standalone)
        if error:
            self.assertEqual(result, 1)
            self.assertIn(error, err.getvalue())
            self.assertEqual(out.getvalue(), '')
            return
        self.assertEqual(result, 0, err.getvalue())
        self.assertEqual(err.getvalue(), '')
        self.assertNotIn('\x1b', out.getvalue())
        return json.loads(out.getvalue())

    def connect(self):
        self.index = self.enterContext(opened('test', write=True))
        self.index.put('task', 'thread-one', self.server.task)
        @contextmanager
        def live():
            yield self.index, self.server
        self.enterContext(patch('todo_sync_cli.live', live))

    def test_offline_reads_and_previews_create_nothing(self):
        self.assertFalse(self.call('sync', '--status')['enabled'])
        self.assertEqual(self.call('codex')['tasks'], [])
        self.assertEqual(self.call('conflicts')['conflicts'], [])
        self.assertEqual(self.call('sync', '--history', '--dry-run')['status'], 'planned')
        self.call('sync', '--history', '--status', error='separately')
        self.assertFalse(state_root().exists())
        self.assertFalse(Path(self.selected['path']).exists())

    def test_catalog_hierarchy_filtering_private_revisions_and_scope(self):
        self.connect()
        for key, extra in [('child', dict(parent='thread-one', updated=11)),
                           ('old', dict(archived=True)), ('other', dict(scope=scope(standalone=True, global_=True)))]:
            self.index.put('task', key, dict(self.server.task, id=key, **extra))
        self.assertEqual([r['id'] for r in self.call('codex')['tasks']], ['thread-one', 'child'])
        self.assertEqual(len(self.call('codex', '--archived')['tasks']), 3)
        self.assertEqual(len(self.call('--project', str(self.root), 'codex', '--all-projects', '--archived',
                                       standalone=True)['tasks']), 4)
        self.call('codex', '--thread', 'other', error='scope')
        self.assertEqual(len(self.call('codex', '--query', 'child')['tasks']), 1)
        view = ('codex', '--thread', 'thread-one')
        self.call(*view, '--plan-text', 'ignored', error='--yes')
        self.call(*view, '--objective', 'unbound', '--yes', error='Link')
        self.call(*view, '--save', '--plan-text', 'ignored', '--yes', error='one action')
        self.call(*view, '--plan-text', 'ignored', '--dry-run')
        self.assertEqual(self.call(*view)['plans'], [])
        one = self.call(*view, '--plan-text', 'First\n§2', '--yes')['revision']
        self.call(*view, '--plan-text', 'Newer', '--yes')
        self.call(*view, '--revision', one, '--yes')
        self.assertEqual(self.call(*view)['selected_revision'], one)
        self.assertIn('First\n§2', todo_sync.plan_context('test', 'thread-one'))
        self.assertFalse(Path(self.selected['path']).exists())
        self.assertFalse(self.server.writes)

    def test_link_paused_save_run_pause_and_unlink_use_exact_goal(self):
        self.connect()
        goal = Goals(self.selected).mutate('add', title='Do this', alias='one')['goals'][0]
        self.call('link', 'one', '--thread', 'thread-one', error='--yes')
        self.call('link', 'do-this', '--thread', 'thread-one', '--yes')
        self.assertEqual(self.call('codex', 'do-this')['goal_id'], goal['id'])
        self.assertEqual(self.call('codex', 'one')['goal_id'], goal['id'])
        self.call('run', 'one', '--yes', '--dry-run')
        self.call('run', 'one', error='--yes')
        self.assertFalse(self.server.writes)
        self.assertEqual(self.call('run', 'one', '--save', '--yes')['status'], 'paused')
        self.assertEqual(self.call('run', 'do-this', '--yes')['status'], 'active')
        self.assertEqual(self.call('pause', 'do-this', '--yes')['status'], 'paused')
        self.assertEqual([p['status'] for _, p in self.server.writes], ['paused', 'active', 'paused'])
        self.call('unlink', 'one', '--yes')
        self.assertIsNone(self.call('codex', '--thread', 'thread-one')['goal_id'])
        self.call('run', 'one', '--yes', error='No linked')
        self.assertEqual(Goals(self.selected).find('one')['status'], 'open')

    def test_save_promotion_and_objective_resolution(self):
        self.connect()
        view = ('codex', '--thread', 'thread-one')
        goal = self.call(*view, '--save', '--yes')['goal']
        self.assertEqual(self.call(*view, '--save', '--yes')['goal'], goal)
        self.index.steps('thread-one', 'turn', [dict(step='Child', status='completed')])
        child = self.call(*view, '--promote', '1', '--yes')['goal']
        self.assertEqual(Goals(self.selected).find(child)['parent'], goal)
        self.assertEqual(Goals(self.selected).find(child)['status'], 'open')
        self.call('run', goal, '--save', '--yes')
        self.call('codex', goal, '--objective', 'Here', '--yes')
        self.server.task['goal'].update(objective='There')
        self.index.put('task', 'thread-one', self.server.task)
        link = Link(self.selected, goal)
        self.assertEqual(todo_sync.reconcile(self.index, self.server, self.selected, link, link.read()), 'conflict')
        row, = self.call('conflicts')['conflicts']
        self.assertEqual((row['todo'], row['codex']), ('Here', 'There'))
        self.call('conflicts', goal, '--resolve', 'merge', '--field', 'objective', '--value', 'Both', '--yes')
        self.assertEqual(self.server.task['goal']['objective'], 'Both')
        self.assertEqual(self.call('conflicts')['conflicts'], [])

    def test_start_requires_explicit_run_across_repeated_passes(self):
        self.connect()
        goal = self.call('codex', '--thread', 'thread-one', '--save', '--yes')['goal']
        self.call('run', goal, '--save', '--yes')
        self.call('start', goal)
        link = Link(self.selected, goal)
        for _ in range(2):
            self.assertEqual(todo_sync.reconcile(self.index, self.server, self.selected, link, link.read()), 'conflict')
        self.assertEqual(self.server.task['goal']['status'], 'paused')
        self.assertEqual(self.call('run', goal, '--yes')['status'], 'active')
        self.assertEqual(self.call('conflicts')['conflicts'], [])

    def test_popup_open_acknowledges_the_verified_thread_without_sending_a_turn(self):
        from todo_plan import worker as handoff
        from contextlib import nullcontext
        self.connect()
        request = self.root / 'request.json'
        data = dict(scope=self.selected, guard=Goals(self.selected).guard, environment=dict(os.environ),
                    thread='thread-one', popup_label='TODO')
        backend = SimpleNamespace(identity='test', environment={}, argv=lambda thread, cwd: ['resume', thread],
                                  connect=lambda **kw: nullcontext(self.server))
        def run(argv, cwd, env):
            self.assertEqual(argv, ['resume', 'thread-one'])
            self.assertEqual(cwd, str(self.root))
            self.assertTrue(request.with_suffix('.accepted').exists())
            return 0
        with patch('menu_tmux.read_request', return_value=data), patch('todo_codex.Backend', return_value=backend), \
                patch('todo_sync_cli.subprocess.call', run):
            self.assertEqual(handoff(request), 0)
        self.assertFalse(self.server.writes)

    def test_foreground_reconnects_passively_and_releases_worker_lock(self):
        from todo_codex import TransportError
        self.connect()
        attempts, handlers = [], {}
        @contextmanager
        def connect(*, passive):
            attempts.append(passive)
            if len(attempts) == 1:
                raise TransportError('fixture disconnected')
            yield SimpleNamespace(closed=False)
        def cycle(*args, **kwargs):
            handlers[signal.SIGTERM]()
        backend = SimpleNamespace(identity='test', connect=connect)
        with patch.object(worker, 'Backend', return_value=backend), patch.object(worker, 'synchronize', cycle), \
                patch.object(worker, 'setting', return_value=5), patch('signal.signal', handlers.__setitem__), \
                patch('time.sleep', side_effect=[None, None]):
            self.assertEqual(worker.foreground(), 0)
        self.assertEqual(attempts, [True, True])
        self.assertEqual(self.index.get('worker', 'status')['retry_seconds'], 1)
        with worker.exclusive('worker'):
            pass

    def test_replaced_native_goal_cannot_complete_or_reactivate_linked_work(self):
        self.server.task['goal'] = dict(threadId='thread-one', objective='Agreed', status='paused', createdAt=7)
        self.connect()
        goal = self.call('codex', '--thread', 'thread-one', '--save', '--yes')['goal']
        self.server.task['goal'].update(createdAt=9, status='complete', objective='Unrelated work')
        self.index.put('task', 'thread-one', self.server.task)
        link = Link(self.selected, goal)
        self.assertEqual(todo_sync.reconcile(self.index, self.server, self.selected, link, link.read()), 'suspended')
        self.call('run', goal, '--yes', error='replaced')
        self.assertEqual(Goals(self.selected).find(goal)['status'], 'open')
        self.assertFalse(self.server.writes)

    def test_menu_rechecks_after_confirmation(self):
        import todo_task_menu as menu
        self.connect()
        def change(*args):
            self.index.put('task', 'thread-one', dict(self.server.task, title='Different'))
            return True
        with patch.object(menu, 'select', return_value='import'), patch.object(menu, 'confirm', change):
            with self.assertRaisesRegex(ValueError, 'Selection changed'):
                menu.task_actions(self.selected, None, 'thread-one', None)
        self.assertFalse(Path(self.selected['path']).exists())

    def test_hook_filters_private_content_and_checks_turn_even_for_shared_session(self):
        self.connect()
        self.index.put('task', 'fork', dict(self.server.task, id='fork'))
        out = StringIO()
        payload = dict(session_id='one', turn_id='t1', prompt='never retained', transcript_path='hidden',
                       hook_event_name='PostToolUse', tool_name='update_plan',
                       tool_input=dict(plan=[dict(step='Review', status='in_progress')]))
        with redirect_stdout(out), patch('todo_service.hooks_enabled', return_value=False):
            worker.hook(payload)
            worker.hook(dict(payload, hook_event_name='SessionStart'))
        self.assertEqual(out.getvalue(), '')
        with redirect_stdout(out), patch('todo_service.hooks_enabled', return_value=True):
            worker.hook(dict(payload, agent_id='agent'))
            worker.hook(dict(payload, tool_name='shell'))
            self.assertFalse(self.index.rows('hook'))
            worker.hook(payload)
            worker.hook(dict(payload, hook_event_name='Stop'))
            worker.hook(dict(payload, hook_event_name='SessionStart', source='fork'))
            worker.hook(dict(payload, hook_event_name='UserPromptSubmit'))
        self.assertEqual(json.loads(out.getvalue())['hookSpecificOutput']['additionalContext'], worker.CONTEXT)
        self.assertNotIn('never retained', str(self.index.rows('hook')) + out.getvalue())
        self.assertTrue(self.index.get('worker', 'wake'))
        with patch.object(self.server, 'call', return_value=dict(data=[dict(id='t1')])):
            worker.resolve_steps(self.index, self.server)
            self.assertFalse(self.index.rows('steps'))
        def identify(method, params):
            self.assertEqual(method, 'thread/turns/list')
            self.assertEqual(params['itemsView'], 'notLoaded')
            return dict(data=[dict(id='t1' if params['threadId'] == 'fork' else 't2')])
        with patch.object(self.server, 'call', identify):
            worker.resolve_steps(self.index, self.server)
            self.index.put('hook', 'expired', dict(received=time.time()-700))
            worker.resolve_steps(self.index, self.server)
        self.assertEqual(self.index.get('steps', 'fork')['steps'], [dict(step='Review', status='inProgress')])
        self.assertFalse(self.index.rows('hook'))
        self.assertFalse(Path(self.selected['path']).exists())

    def test_worker_reconciles_only_its_selected_scope_and_records_status(self):
        self.connect()
        goal = self.call('codex', '--thread', 'thread-one', '--save', '--yes')['goal']
        self.index.put('task', 'thread-one', dict(self.server.task, title='Remote'))
        self.server.task['title'] = 'Remote'
        with patch('todo_discovery.discover', side_effect=lambda *a, **kw: dict(tasks=1, gaps=0)), \
                patch.object(worker, 'setting', return_value=True):
            report = worker.synchronize(self.server, self.index, selected=scope(standalone=True, global_=True))
            self.assertFalse(report['links'])
            report = worker.synchronize(self.server, self.index, selected=self.selected)
        self.assertEqual(report['links'], {'updated': 1})
        self.assertEqual(Goals(self.selected).find(goal)['title'], 'Remote')
        self.assertEqual(self.call('sync', '--status')['worker'], report)


if __name__ == '__main__':
    unittest.main()
