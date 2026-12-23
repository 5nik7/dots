#!/usr/bin/env python3
"""Exercise the worker-to-footer boundary without user state or a Codex process."""
from pathlib import Path
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_todo_reconcile import Fixture
from test_todo_discovery import History
from todo_core import Goals, scope, state_root
from todo_discovery import discover
from todo_index import directory, opened
from todo_progress import ProgressWatch, publish, read_progress
import todo_sync
import todo_worker

THREAD = '01800000-0000-7000-a000-000000000001'
OTHER = THREAD[:-1] + '2'
TURN = THREAD[:-1] + '3'
STEPS = [dict(step='Read', status='completed'), dict(step='Write', status='inProgress'),
         dict(step='Test', status='pending')]


class Footer(Fixture):
    def test_missing_busy_and_wrong_backend(self):
        self.assertEqual(read_progress([THREAD]), {})
        self.assertFalse(state_root().exists())
        with opened('fixture', write=True) as index:
            index.put('worker', 'status', dict(connected=True))
            index.put('progress', THREAD, dict(at=int(time.time()), ttl=65, todo=[2, 6]))
            self.assertEqual(read_progress([THREAD]), {THREAD: dict(todo='2/6')})
            self.assertEqual(read_progress([THREAD[:29], THREAD + '…', OTHER]), {})
            self.assertEqual(read_progress([f'{n:08x}' + THREAD[8:] for n in range(513)]), {})
            index.db.execute('BEGIN EXCLUSIVE')
            start = time.monotonic()
            self.assertEqual(read_progress([THREAD]), {})
            self.assertLess(time.monotonic() - start, .5)
            index.db.execute('ROLLBACK')
        with opened('second', write=True) as second:
            second.put('worker', 'status', dict(connected=True))
            self.assertFalse(read_progress([THREAD]))
        self.assertFalse(Path(self.selected['path']).exists())
        self.assertEqual([p.name for p in directory().iterdir()], ['events.sqlite3'])

    def test_invalid_expired_future_and_disconnected_counts_are_hidden(self):
        with opened('fixture', write=True) as index:
            index.put('worker', 'status', dict(connected=True))
            now = int(time.time())
            for invalid in [dict(at=now - 120, ttl=65, steps=[1, 1]),
                            dict(at=now + 120, ttl=65, steps=[1, 1]),
                            dict(at=now, ttl=7206, todo=[0, 1]),
                            dict(at=now, ttl=65, steps=[True, 2], todo=[2, 1], goal=[0, 0]),
                            dict(at=now, ttl=65, steps=[0, 257], todo=[-1, 2], goal=[0, 2])]:
                index.put('progress', THREAD, invalid)
                self.assertEqual(read_progress([THREAD]), {})
            index.put('progress', THREAD, dict(at=now, ttl=65, steps=[1, 3]))
            index.db.execute("INSERT INTO records VALUES('fixture','progress',?, 'invalid')", (OTHER,))
            self.assertEqual(read_progress([THREAD, OTHER]), {THREAD: dict(steps='1/3')})
            for state in (False, 'yes', 1):
                index.put('worker', 'status', dict(connected=state))
                self.assertFalse(read_progress([THREAD]))


class Server(History):
    turn = TURN

    def call(self, method, params):
        if method == 'thread/turns/list':
            assert params['itemsView'] == 'notLoaded' and params['sortDirection'] == 'desc'
            return dict(data=[dict(id=self.turn)])
        return super().call(method, params)


class Worker(Fixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch('todo_discovery.scope', return_value=self.selected))
        self.enterContext(patch('todo_worker.setting', side_effect=lambda k, d: 8 if k.endswith('seconds') else d))
        self.index = self.enterContext(opened('fixture', write=True))
        self.rpc = Server(self.root)
        self.rpc.add(THREAD, status=dict(type='active'))
        self.native = self.rpc.goals[THREAD] = dict(threadId=THREAD, objective='Private work',
                                                    status='active', createdAt=7)
        self.watch = ProgressWatch()

    def cycle(self):
        todo_worker.synchronize(self.rpc, self.index, watch=self.watch)
        return read_progress([THREAD, OTHER])

    def change(self, action, key=None, **kwargs):
        return Goals(self.selected).mutate(action, key, **kwargs)['goals'][0]

    def bind(self):
        self.assertEqual(self.cycle(), {THREAD: dict(goal='0/1')})
        root = self.change('add', title='Work')
        record = todo_sync.bind(self.index, self.selected, Goals(self.selected), root,
                                self.index.get('task', THREAD))
        self.assertTrue(self.watch.changed())
        return root, record

    def test_busy_link_nested_removed_and_detached(self):
        root, record = self.bind()
        child = self.change('add', parent=root['id'], title='Child')
        grand = self.change('add', parent=child['id'], title='Nested')
        extra = self.change('add', parent=root['id'], title='Dropped')
        self.change('remove', extra['id'])
        self.assertEqual(self.cycle(), {THREAD: dict(todo='0/2')})
        self.assertFalse(self.watch.changed())
        self.change('done', grand['id'])
        self.assertTrue(self.watch.changed())
        self.index.steps(THREAD, TURN, STEPS)
        before = Path(self.selected['path']).read_bytes()
        self.rpc.calls.clear()
        self.assertEqual(self.cycle(), {THREAD: dict(todo='1/2', steps='1/3')})
        methods = [method for method, _ in self.rpc.calls]
        self.assertIn('thread/goal/get', methods)
        self.assertNotIn('thread/items/list', methods)
        data = self.index.get('progress', THREAD)
        self.assertEqual(set(data), {'at', 'ttl', 'todo', 'steps'})
        self.assertEqual(data['ttl'], 21)
        self.rpc.turn = 'newer'
        self.assertEqual(self.cycle(), {THREAD: dict(todo='1/2')})
        self.assertEqual(self.index.get('steps', THREAD)['turn'], TURN)
        self.assertEqual(Path(self.selected['path']).read_bytes(), before)
        todo_sync.unlink(self.selected, root, record)
        self.assertTrue(self.watch.changed())
        self.assertEqual(self.cycle(), {THREAD: dict(goal='0/1')})
        self.assertNotIn(Path(self.selected['path']), self.watch.files)

    def test_invalid_links_and_archived_tasks_never_report(self):
        root, _ = self.bind()
        self.change('add', parent=root['id'], title='Child')
        self.assertEqual(self.cycle(), {THREAD: dict(todo='0/1')})
        bindings = list(todo_sync.links('fixture'))
        publish(self.index, self.rpc, bindings * 2, {THREAD}, 30)
        self.assertFalse(read_progress([THREAD]))
        self.native.update(createdAt=19, status='complete')
        self.assertFalse(self.cycle())
        self.rpc.goals[THREAD] = None
        self.assertFalse(self.cycle())
        self.rpc.goals[THREAD] = dict(self.native, createdAt=7)
        self.change('remove', root['id'], recursive=True)
        self.assertFalse(self.cycle())
        self.change('restore', root['id'], recursive=True)
        self.assertEqual(self.cycle(), {THREAD: dict(todo='0/1')})
        self.rpc.archived[THREAD] = self.rpc.active.pop(THREAD)
        self.assertFalse(self.cycle())
        self.rpc.active[THREAD] = self.rpc.archived.pop(THREAD)
        self.rpc.active[THREAD]['parentThreadId'] = OTHER
        self.assertFalse(self.cycle())

    def test_upgrade_and_reconnect_cover_unchanged_unlinked_tasks(self):
        self.rpc.add(OTHER)
        discover(self.rpc, self.index)
        self.index.steps(OTHER, TURN, STEPS)
        self.assertEqual(self.cycle(), {THREAD: dict(goal='0/1'), OTHER: dict(steps='1/3')})
        self.native['status'] = 'complete'
        self.rpc.turn = 'newer'
        self.assertEqual(self.cycle(), {THREAD: dict(goal='1/1')})
        self.rpc.turn = TURN
        self.native['status'] = 'paused'
        self.watch = ProgressWatch()
        self.assertEqual(self.cycle(), {OTHER: dict(steps='1/3')})
        self.rpc.active.clear()
        self.assertFalse(self.cycle())
        self.assertFalse(Path(self.selected['path']).exists())

    def test_scoped_refresh_does_not_replace_another_projects_progress(self):
        self.assertEqual(self.cycle(), {THREAD: dict(goal='0/1')})
        self.native['status'] = 'complete'
        todo_worker.synchronize(self.rpc, self.index, selected=scope(standalone=True, global_=True))
        self.assertEqual(read_progress([THREAD]), {THREAD: dict(goal='0/1')})
        todo_worker.synchronize(self.rpc, self.index, selected=self.selected)
        self.assertEqual(read_progress([THREAD]), {THREAD: dict(goal='1/1')})

    def test_attached_client_wakes_worker_on_steps(self):
        _, record = self.bind()
        self.rpc.take_events = Mock(side_effect=[([dict(thread=THREAD, turn=TURN, steps=STEPS)], False),
                                                ([], False)])
        client = Mock()
        client.poll.side_effect = [None, 0]
        with patch('todo_worker.subprocess.Popen', return_value=client):
            todo_worker.attached(['fixture'], record, SimpleNamespace(identity='fixture', environment={}), self.rpc)
        del self.rpc.take_events
        self.assertTrue(self.index.get('worker', 'wake'))
        self.assertEqual(self.cycle(), {THREAD: dict(steps='1/3')})

    def test_new_hook_rechecks_unchanged_thread_and_events_refresh_history(self):
        self.rpc.goals[THREAD] = None
        self.assertFalse(self.cycle())
        self.index.put('hook', TURN, dict(session=THREAD, steps=STEPS, received=time.time()))
        self.rpc.calls.clear()
        self.assertEqual(self.cycle(), {THREAD: dict(steps='1/3')})
        self.assertTrue(any(p.get('includedThreadIds') == [THREAD] for _, p in self.rpc.calls))
        self.rpc.calls.clear()
        self.rpc.take_events = lambda: ([dict(thread=THREAD, method='turn/started')], False)
        self.rpc.turn = 'new'
        self.assertFalse(self.cycle())
        self.assertIn('thread/items/list', [method for method, _ in self.rpc.calls])


if __name__ == '__main__':
    unittest.main()
