#!/usr/bin/env python3
"""Exercise Todo's real journals and private sync state with a closed, in-memory RPC."""
from copy import deepcopy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib/dots'))
from todo_core import Goals, Store, scope, state_root
from todo_index import cached_threads, directory, opened
from todo_plan import Link, thread_name
import todo_sync as sync


class Server:
    """Keep observed state separate so a write must actually reach the server."""

    def __init__(self, task):
        self.task = deepcopy(task)
        self.writes = []
        self.fail = None
        self.mode = 'default'

    def call(self, method, params):
        if method == 'thread/list':
            if params.get('includedThreadIds') != [self.task['id']] or params['archived']:
                raise AssertionError('Control must select one active task')
            return dict(data=[dict(id=self.task['id'], cwd=self.task['cwd'], updatedAt=10,
                                   name=self.task['title'], status=dict(type=self.task['status']))])
        if params['threadId'] != self.task['id']:
            raise AssertionError('Unexpected thread')
        if method == 'thread/resume':
            return dict(thread=dict(id=self.task['id']), collaborationMode=dict(mode=self.mode))
        if method == 'thread/read':
            return dict(thread=dict(id=self.task['id'], name=self.task['title'],
                                    cwd=self.task['cwd'], status=dict(type=self.task['status'])))
        if method == 'thread/goal/get':
            return dict(goal=deepcopy(self.task['goal']))
        if method not in ('thread/name/set', 'thread/goal/set'):
            raise AssertionError(method)
        self.writes.append((method, params))
        if self.fail == 'before':
            raise ValueError('Simulated lost connection')
        if method == 'thread/name/set':
            self.task['title'] = params['name']
        else:
            if self.task['goal'] is None:
                self.task['goal'] = dict(threadId=self.task['id'], status='active')
            for field in ('objective', 'status'):
                if field in params:
                    self.task['goal'][field] = params[field]
        if self.fail == 'after':
            raise ValueError('Simulated lost response')
        return dict(goal=deepcopy(self.task['goal']))


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='todo sync ü ')
        self.addCleanup(temp.cleanup)
        home = Path(temp.name).resolve()
        self.root = home / '-repo with spaces'
        self.root.mkdir()
        env = dict(HOME=str(home), USERPROFILE=str(home), DOTS=str(self.root),
                   CODEX_HOME=str(home / 'codex'), XDG_CONFIG_HOME=str(home / 'config'),
                   XDG_STATE_HOME=str(home / 'state'), XDG_CACHE_HOME=str(home / 'cache'),
                   XDG_DATA_HOME=str(home / 'data'), APPDATA=str(home / 'roaming'),
                   LOCALAPPDATA=str(home / 'local'), TMPDIR=str(home), TMP=str(home),
                   TEMP=str(home), PATH=str(home / 'empty'), DOTS_PROGRESS='never')
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.selected = scope()
        self.assertEqual(self.selected['root'], str(self.root))
        self.assertTrue(state_root().is_relative_to(home))


class IndexTests(Fixture):
    def test_read_does_not_initialize_and_backend_namespaces_are_distinct(self):
        self.assertEqual(cached_threads(self.selected), [])
        self.assertFalse(state_root().exists())
        with opened('alpha', write=True) as index:
            index.put('task', 'one', dict(id='one', scope=self.selected))
            index.put('task', 'two', dict(id='two', scope=self.selected, parent='one'))
            index.put('task', 'three', dict(id='three', scope=self.selected, archived=True))
            index.put('task', 'four', dict(id='four', scope=scope(standalone=True, global_=True)))
            index.put('task', 'five', dict(id='five', scope=self.selected, available=False))
        self.assertEqual(cached_threads(self.selected), ['one'])
        with opened('beta', write=True) as index:
            self.assertEqual(index.rows('task'), [])
        self.assertEqual(cached_threads(self.selected), [])
        with opened('alpha') as index:
            self.assertEqual(len(index.rows('task')), 5)
        self.assertFalse(Path(self.selected['path']).exists())

    def test_replayed_plans_checklist_replacement_and_inert_text(self):
        with opened('fixture', write=True) as index:
            text = 'Plan with literal $(touch nope)'
            self.assertTrue(index.plan('one', 't1', 'item', text))
            self.assertFalse(index.plan('one', 't1', 'item', text))
            self.assertFalse(index.plan('one', 't2', 'item', 'password=example-value'))
            self.assertTrue(index.plan('one', 't3', 'item', 'Revision'))
            plans = index.plans('one')
            self.assertEqual([p['text'] for p in plans], [text, 'Revision'])
            index.put('selection', 'one', dict(revision=plans[0]['revision']))
            turn = '01800000-0000-7000-a000-000000000002'
            index.steps('one', turn, [dict(step='Read', status='pending')])
            steps = [dict(step='Check', status='inProgress', unrelated='drop')]
            index.steps('one', turn, steps)
            index.steps('one', turn[:-1] + '1', [dict(step='Old', status='completed')])
            index.steps('one', turn, [dict(step='password=example-value', status='pending')])
            self.assertEqual(index.get('steps', 'one')['steps'], [dict(step='Check', status='inProgress')])
        self.assertIn(text, sync.plan_context('fixture', 'one'))
        self.assertNotIn('Revision', sync.plan_context('fixture', 'one'))
        self.assertFalse(Path(self.selected['path']).exists())

    def test_suspicious_task_text_is_excluded_from_index(self):
        value = 'password=example-value'
        with opened('fixture', write=True) as index:
            index.put('task', 'one', dict(id='one', title=value, goal=dict(objective=value)))
            task = index.get('task', 'one')
            self.assertEqual(task['title'], '')
            self.assertTrue(task['title_hidden'])
            self.assertIsNone(task['goal'])
            self.assertFalse(task['goal_available'])
            self.assertNotIn(value, str(index.rows('task')))

    @unittest.skipIf(os.name == 'nt', 'POSIX permissions and symlinks')
    def test_insecure_or_redirected_index_refuses_reads_and_writes(self):
        with opened('fixture', write=True):
            pass
        database = directory() / 'events.sqlite3'
        database.chmod(0o644)
        with self.assertRaises(ValueError), opened():
            pass
        database.chmod(0o600)
        target = database.rename(database.with_suffix('.backup'))
        database.symlink_to(target)
        with self.assertRaises(ValueError), opened('fixture', write=True):
            pass


class Reconciliation(Fixture):
    def setUp(self):
        super().setUp()
        self.index = self.enterContext(opened('fixture', write=True))
        self.goal = self.mutate('add', title='One', alias='first', notes='Local notes',
                                acceptance=['Verify'], priority='high')
        self.link = Link(self.selected, self.goal['id'])
        self.thread = 'thread-one'
        native = dict(threadId=self.thread, status='paused', objective='Plan', tokenBudget=123,
                      createdAt=7, updatedAt=8, tokensUsed=1, timeUsedSeconds=2)
        task = dict(id=self.thread, scope=self.selected, cwd=str(self.root),
                    title=thread_name(self.selected, self.goal), goal=native, goal_available=True,
                    archived=False, parent=None, status='idle')
        self.server = Server(task)
        self.cache()
        self.record = self.bind(self.goal, task)

    def mutate(self, action, identity=None, **kwargs):
        return Goals(self.selected).mutate(action, identity, **kwargs)['goals'][0]

    def bind(self, goal, task, **kwargs):
        return sync.bind(self.index, self.selected, Goals(self.selected), goal, task, **kwargs)

    def cache(self):
        self.index.put('task', self.thread, self.server.task)

    def pair(self):
        return self.index.get('pair', self.thread)

    def current(self):
        return Goals(self.selected).find(self.goal['id'])

    def cycle(self, **kwargs):
        return sync.reconcile(self.index, self.server, self.selected, self.link, self.record, **kwargs)

    def control(self, **options):
        store = Goals(self.selected)
        with patch('todo_discovery.scope', return_value=self.selected):
            return sync.control(self.index, self.server, store, store.find(self.goal['id']), **options)

    def test_legacy_link_baseline_no_reopen_or_duplicate(self):
        self.mutate('done', self.goal['id'])
        saved = Path(self.selected['path']).read_bytes()
        self.index.delete('pair', self.thread)
        self.assertEqual(self.cycle(), 'baseline')
        self.assertEqual(self.cycle(), 'unchanged')
        self.assertEqual(self.bind(self.current(), self.server.task), self.record)
        self.assertEqual([r for _, _, r in sync.links('fixture')], [self.record])
        self.assertEqual(list(sync.links('other')), [])
        self.assertEqual(list(sync.links('fixture', scope(standalone=True, global_=True))), [])
        self.assertEqual(Path(self.selected['path']).read_bytes(), saved)
        self.assertFalse(self.server.writes)

    def test_collision_stale_selection_rebind_and_detach(self):
        old = Goals(self.selected)
        second = self.mutate('add', title='Two')
        with self.assertRaises(ValueError):
            sync.bind(self.index, self.selected, old, self.goal, self.server.task)
        with self.assertRaises(ValueError):
            self.bind(second, self.server.task)
        another = dict(self.server.task, id='thread-two', goal=None)
        for extra in (dict(parent='parent'), dict(archived=True), dict(scope=None)):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.bind(second, dict(another, **extra))
        with self.assertRaises(ValueError):
            self.bind(self.goal, another)
        changed = self.bind(self.goal, another, replace=True)
        self.assertEqual(changed['previous_thread'], self.thread)
        self.assertEqual(self.cycle(), 'unavailable')
        with self.assertRaises(ValueError):
            sync.unlink(self.selected, self.goal, self.record)
        sync.unlink(self.selected, self.goal, changed)
        self.assertIsNone(self.link.read())
        self.assertEqual(list(sync.links('fixture')), [])
        self.assertEqual(self.current(), self.goal)

    def test_busy_removed_wrong_cwd_and_uncertain_submissions_never_write(self):
        self.mutate('edit', self.goal['id'], title='Local')
        for extra in (dict(cwd=str(self.root.parent)), dict(archived=True),
                      dict(parent='parent'), dict(available=False), dict(status='active')):
            with self.subTest(extra=extra):
                self.index.put('task', self.thread, dict(self.server.task, **extra))
                self.assertIn(self.cycle(), ('busy', 'unavailable'))
        self.cache()
        for extra in (dict(planning=True), dict(submission=dict(state='sending'))):
            self.record.update(extra)
            with self.link.locked():
                self.link.write(self.record)
            self.assertIn(self.cycle(), ('busy', 'suspended'))
            self.record.pop(next(iter(extra)))
        with self.link.locked():
            self.link.write(self.record)
        self.mutate('remove', self.goal['id'])
        self.assertEqual(self.cycle(), 'suspended')
        self.assertFalse(self.server.writes)

    def test_label_rename_is_local_and_survives_a_remote_title_edit(self):
        self.mutate('edit', self.goal['id'], label='first-task')
        self.assertEqual(self.cycle(), 'unchanged')
        self.server.task['title'] = 'A different title'
        self.cache()
        self.assertEqual(self.cycle(), 'updated')
        goal = Goals(self.selected).find('first-task')
        self.assertEqual((goal['id'], goal['title'], goal['alias']),
                         (self.goal['id'], 'A different title', 'first'))
        self.assertEqual(self.link.read()['thread'], self.thread)
        self.assertFalse(self.pair().get('conflicts'))
        self.assertFalse(self.server.writes)

    def test_local_rename_remote_status_and_recovery(self):
        self.mutate('edit', self.goal['id'], title='Local café')
        before = self.current()
        self.server.task['goal']['status'] = 'active'
        self.cache()
        self.assertEqual(self.cycle(), 'updated')
        self.assertEqual(self.current()['status'], 'doing')
        self.assertEqual(self.server.task['title'], thread_name(self.selected, before))
        self.assertEqual(self.cycle(), 'unchanged')
        self.assertEqual(len(self.server.writes), 1)
        store = Store(state_root())
        ops, guards, catalogs = store.inverse(self.pair()['transaction'])
        store.apply('fixture-undo', ops, guards, catalogs=catalogs)
        self.assertEqual(self.current(), before)

    def test_completion_waits_for_whole_tree_then_matches_once(self):
        child = self.mutate('add', title='Child', parent=self.goal['id'])
        grand = self.mutate('add', title='Leaf', parent=child['id'])
        ignored = self.mutate('add', title='Removed', parent=self.goal['id'])
        self.mutate('remove', ignored['id'])
        self.server.task['goal']['status'] = 'complete'
        self.cache()
        self.assertEqual(self.cycle(), 'pending')
        self.mutate('done', grand['id'])
        self.assertEqual(self.cycle(), 'pending')
        self.assertEqual(self.current(), self.goal)
        self.mutate('done', child['id'])
        self.assertEqual(self.cycle(), 'updated')
        self.assertEqual(self.current()['status'], 'done')
        self.assertIsNone(self.pair()['pending'])
        self.assertEqual(self.cycle(), 'unchanged')
        self.server.task['goal']['status'] = 'active'
        self.cache()
        self.assertEqual(self.cycle(), 'conflict')
        self.assertEqual(self.current()['status'], 'done')
        self.assertFalse(self.server.writes)

    def test_limits_pause_clear_and_unavailable_goal(self):
        for status, expected in (('usageLimited', 'blocked'), ('budgetLimited', 'blocked'),
                                 ('active', 'doing'), ('blocked', 'blocked'), ('paused', 'open')):
            self.server.task['goal']['status'] = status
            self.cache()
            self.cycle()
            self.assertEqual(self.current()['status'], expected)
        self.server.task.update(goal=None, goal_available=False)
        self.cache()
        self.cycle()
        self.assertIsNone(self.pair()['pending'])
        self.server.task.update(goal_available=True)
        self.cache()
        self.assertEqual(self.cycle(), 'suspended')
        self.assertTrue(self.pair()['pending'])
        self.assertFalse(self.server.writes)

    def test_doing_cannot_activate_native_goal_automatically(self):
        self.mutate('start', self.goal['id'])
        self.cycle()
        self.assertFalse(self.server.writes)
        self.assertEqual(self.server.task['goal']['status'], 'paused')

    def test_implicit_activation_is_refused(self):
        self.server.task.update(goal=None)
        with self.assertRaises(ValueError):
            sync.update_remote(self.index, self.server, self.server.task, dict(objective='Plan'))
        self.assertFalse(self.server.writes)

    def test_local_completion_preserves_budget(self):
        self.mutate('done', self.goal['id'])
        self.cycle()
        self.assertEqual(self.server.task['goal']['status'], 'complete')
        self.assertEqual(self.server.writes, [('thread/goal/set', dict(
            threadId=self.thread, origin='automatic', status='complete'))])
        self.assertEqual(self.server.task['goal']['tokenBudget'], 123)
        self.assertEqual(self.cycle(), 'unchanged')

    def test_objective_push_and_incoming_completion_merge_without_false_drift(self):
        self.index.put('pair', self.thread, dict(self.pair(), objective='Local change'))
        self.server.task['goal']['status'] = 'complete'
        self.cache()
        self.cycle()
        self.assertEqual(self.current()['status'], 'done')
        self.assertEqual(self.server.task['goal']['objective'], 'Local change')
        self.assertEqual(self.cycle(), 'unchanged')

    def test_title_conflict_resolution_rejects_stale_decisions(self):
        self.mutate('edit', self.goal['id'], title='Local')
        self.server.task['title'] = 'Remote'
        self.cache()
        self.assertEqual(self.cycle(), 'conflict')
        old = self.pair()['conflicts']['title']
        self.server.task['title'] = 'Newer'
        self.cache()
        with self.assertRaises(ValueError):
            self.cycle(resolve=('title', 'todo', None, old))
        self.assertFalse(self.server.writes)
        self.cycle()
        observed = self.pair()['conflicts']['title']
        self.cycle(resolve=('title', 'merge', 'Together', observed))
        self.assertEqual(self.server.task['title'], thread_name(self.selected, self.current()))
        self.assertEqual(self.current()['title'], 'Together')
        for key in ('notes', 'alias', 'acceptance', 'priority', 'id'):
            self.assertEqual(self.current()[key], self.goal[key])
        self.assertEqual(self.cycle(), 'unchanged')

    def test_active_objective_needs_review_and_codex_can_win(self):
        self.server.task['goal']['status'] = 'active'
        self.cache()
        self.cycle()
        self.index.put('pair', self.thread, dict(self.pair(), objective='Proposed'))
        self.assertEqual(self.cycle(), 'conflict')
        observed = self.pair()['conflicts']['objective']
        self.cycle(resolve=('objective', 'codex', None, observed))
        self.assertEqual(self.pair()['objective'], 'Plan')
        self.assertEqual(self.cycle(), 'unchanged')
        self.assertFalse(self.server.writes)

    def test_stale_remote_and_local_refused(self):
        store = Goals(self.selected)
        self.mutate('edit', self.goal['id'], title='Local')
        with self.assertRaises(ValueError):
            sync.change_goal(store, self.goal, status='blocked')
        self.server.task['status'] = 'active'
        with self.assertRaises(ValueError):
            self.cycle()
        self.server.task['status'] = 'idle'
        self.server.task['title'] = 'Newer than cache'
        with self.assertRaises(ValueError):
            self.cycle()
        self.assertFalse(self.server.writes)
        self.assertIsNone(self.index.get('sending', self.thread))
        self.assertEqual(self.current()['status'], 'open')

    def test_lost_response_after_write_is_never_replayed(self):
        self.mutate('edit', self.goal['id'], title='Local')
        self.server.fail = 'after'
        with self.assertRaises(ValueError):
            self.cycle()
        self.assertTrue(self.index.get('sending', self.thread))
        self.cache()
        self.cycle()
        self.assertIsNone(self.index.get('sending', self.thread))
        self.assertEqual(self.cycle(), 'unchanged')
        self.assertEqual(len(self.server.writes), 1)

    def test_uncertain_delivery_requires_review(self):
        self.mutate('edit', self.goal['id'], title='Local')
        self.server.fail = 'before'
        with self.assertRaises(ValueError):
            self.cycle()
        self.server.fail = None
        self.cache()
        self.assertEqual(self.cycle(), 'conflict')
        self.assertEqual(self.cycle(), 'conflict')
        self.assertEqual(len(self.server.writes), 1)
        observed = self.pair()['conflicts']['title']
        self.cycle(resolve=('title', 'todo', None, observed))
        self.assertEqual(len(self.server.writes), 2)
        self.assertEqual(self.cycle(), 'unchanged')

    def test_plan_save_run_pause_and_repeated_control(self):
        self.server.task['goal'] = None
        self.record['planning'] = True
        with self.link.locked():
            self.link.write(self.record)
        self.index.delete('pair', self.thread)
        self.server.mode = 'plan'
        for save in (True, False):
            with self.assertRaises(ValueError):
                self.control(save=save)
        self.assertFalse(self.server.writes)
        self.server.mode = 'default'
        self.assertEqual(self.control(save=True)['status'], 'paused')
        self.assertEqual(self.current(), self.goal)
        native = self.server.task['goal']
        self.assertEqual(native['status'], 'paused')
        self.assertIn('Verify', native['objective'])
        self.assertNotIn(self.goal['notes'], native['objective'])
        self.assertFalse(self.link.read().get('planning'))
        self.assertEqual(self.control()['status'], 'active')
        self.assertEqual(self.current()['status'], 'doing')
        self.assertEqual(self.control()['status'], 'active')
        self.assertEqual(self.control(pause=True)['status'], 'paused')
        self.assertEqual(self.current()['status'], 'open')
        self.assertEqual([params['status'] for _, params in self.server.writes],
                         ['paused', 'active', 'paused'])
        self.assertEqual(self.server.writes[1][1]['origin'], 'user')

    def test_control_preserves_completed_and_removed_tasks(self):
        for options in ({}, dict(pause=True), dict(save=True)):
            self.server.task['goal']['status'] = 'complete'
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.control(**options)
        self.server.task['goal']['status'] = 'paused'
        self.mutate('remove', self.goal['id'])
        with self.assertRaises(ValueError):
            self.control()
        self.assertFalse(self.server.writes)

    def test_run_refuses_drift_before_activation(self):
        stale = Goals(self.selected)
        self.mutate('edit', self.goal['id'], title='Edited before run')
        with patch('todo_discovery.scope', return_value=self.selected), self.assertRaises(ValueError):
            sync.control(self.index, self.server, stale, self.goal)
        self.server.task['goal']['objective'] = 'Different work'
        with self.assertRaises(ValueError):
            self.control()
        self.assertEqual(self.current()['status'], 'open')
        self.assertFalse(self.server.writes)

    def test_pause_preserves_objective_conflict_for_review(self):
        self.index.put('pair', self.thread, dict(self.pair(), objective='New local objective'))
        self.server.task['goal'].update(status='active', objective='New remote objective')
        self.cache()
        self.assertEqual(self.cycle(), 'conflict')
        conflict = self.pair()['conflicts']['objective']
        self.control(pause=True)
        self.record = self.link.read()
        self.assertEqual(self.pair()['objective'], conflict['todo'])
        self.assertEqual(self.cycle(), 'conflict')
        self.cycle(resolve=('objective', 'todo', None, conflict))
        self.assertEqual(self.server.task['goal']['objective'], conflict['todo'])
        self.assertEqual(self.cycle(), 'unchanged')

    def test_refused_promotion_can_be_retried_after_reopening_parent(self):
        self.index.steps(self.thread, 'turn', [dict(step='Check', status='pending')])
        self.mutate('done', self.goal['id'])
        with self.assertRaises(ValueError):
            sync.import_task(self.index, Goals(self.selected), self.server.task, step='1')
        self.assertFalse(self.index.rows('promotion'))
        self.assertEqual(len(Goals(self.selected).goals), 1)
        self.mutate('reopen', self.goal['id'])
        result = sync.import_task(self.index, Goals(self.selected), self.server.task, step='1')
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(len(Goals(self.selected).goals), 2)

    def test_promotion_uses_turn_and_title_across_reordering(self):
        task = self.server.task
        a, b = (dict(step=text, status='pending') for text in ('Compile', 'Check'))
        self.index.steps(self.thread, 'turn', [a, b])
        result = sync.import_task(self.index, Goals(self.selected), task, step='2')
        saved = Goals(self.selected).find(result['goal'])
        self.assertEqual(saved['label'], 'check')
        self.assertEqual((saved['parent'], saved['title'], saved['priority']),
                         (self.goal['id'], 'Check', self.goal['priority']))
        self.index.steps(self.thread, 'turn', [dict(b, status='completed'), a])
        repeated = sync.import_task(self.index, Goals(self.selected), task, step='1')
        self.assertEqual(repeated['status'], 'unchanged')
        self.assertEqual(repeated['goal'], result['goal'])
        self.index.steps(self.thread, 'turn', [a, a])
        with self.assertRaises(ValueError):
            sync.import_task(self.index, Goals(self.selected), task, step='1')
        self.assertEqual(Goals(self.selected).descendants(self.goal['id']), [saved])

    def test_import_only_selected_title_then_reuse_link(self):
        other = dict(self.server.task, id='another', title='Ordinary chat', goal=None)
        for extra in (dict(scope=None), dict(parent=self.thread), dict(archived=True), dict(available=False)):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                sync.import_task(self.index, Goals(self.selected), dict(other, **extra))
        self.assertEqual(len(Goals(self.selected).goals), 1)
        self.index.put('task', other['id'], other)
        result = sync.import_task(self.index, Goals(self.selected), other)
        imported = Goals(self.selected).find(result['goal'])
        self.assertEqual(imported['title'], other['title'])
        self.assertEqual(imported['label'], 'ordinary-chat')
        self.assertFalse(imported['notes'])
        self.assertEqual(Link(self.selected, imported['id']).read()['thread'], other['id'])
        self.assertEqual(sync.import_task(self.index, Goals(self.selected), other)['status'], 'unchanged')
        self.assertEqual(len(Goals(self.selected).goals), 2)


if __name__ == '__main__':
    unittest.main()
