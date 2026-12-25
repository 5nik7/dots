#!/usr/bin/env python3
"""Selectors, staged label assignment and recovery in private goal stores."""
import json
import shutil
import unittest
from unittest.mock import patch

import test_todo as fixtures
from resources import cells
from todo_core import Store, state_root, validate


class Labels(unittest.TestCase):
    setUp = fixtures.Todo.setUp
    cli = fixtures.Todo.cli
    add = fixtures.Todo.add
    store = fixtures.Todo.store
    snapshot = fixtures.Todo.snapshot

    def legacy(self, schema=2):
        base = self.add('Improve shell startup', notes='Keep\nexact bytes', accept='Checked')
        records = [dict(base, id=f'{n:032x}') for n in range(1, 7)]
        records[1].update(alias='shell-startup', removed=base['created'])
        records[2].update(alias='dead', parent=records[0]['id'])
        records[3].update(title='Fix café editors', status='done', completed=base['created'])
        records[4].update(alias='unused.')
        if schema == 1:
            for goal in records:
                del goal['alias']
        self.store().path.write_bytes(json.dumps(dict(schema=schema, goals=records)).encode() + b'\r\n')
        return records

    def report(self, *args, **kwargs):
        return json.loads(self.cli('labels', *args, '--json', **kwargs).stdout)

    def test_title_explicit_label_and_portable_output(self):
        goal = self.add('Add hierarchical Config browsing and shared value editors',
                        label='config-editors', alias='config-ui')
        self.assertNotIn('label', goal)
        for selector in ('config-editors', 'config-ui', '@config-ui', goal['id'][:9]):
            self.assertEqual(self.store().find(selector)['id'], goal['id'])
        child = self.add('Improve shell startup', parent='config-editors')
        self.assertEqual(child['parent'], goal['id'])
        self.assertEqual(self.store().find('shell-startup')['id'], child['id'])
        self.cli('note', 'config-editors', 'Typed in shell')
        self.cli('edit', 'config-editors', '--title', 'Completely different')
        shown = json.loads(self.cli('show', 'config-editors', '--json').stdout)
        self.assertEqual(shown['schema'], 2)
        self.assertEqual(shown['goals'][0], dict(goal, title='Completely different',
                         notes='Typed in shell', updated=shown['goals'][0]['updated']))
        self.assertEqual(shown['goals'][1], child)
        self.assertIn('config-editors', self.cli('show', 'shell-startup').stdout)
        queried = json.loads(self.cli('list', '--query', 'config-editors', '--json').stdout)
        self.assertEqual([g['id'] for g in queried['goals']], [goal['id']])
        self.cli('edit', 'config-editors', '--label', 'config-tools')
        self.cli('show', 'config-editors', code=1)
        self.assertEqual(self.store().find('config-tools')['id'], goal['id'])
        self.assertEqual(self.store().find('@config-ui')['id'], goal['id'])

    def test_collision_domain_and_reserved_names(self):
        g = self.add('Fix widget', label='widget', alias='widget')
        self.cli('remove', 'widget', '--yes')
        other = self.add('Fix widget', alias='other')
        self.assertEqual(self.store().find('widget-2')['id'], other['id'])
        before = self.snapshot()
        for args in (('add', 'X', '--label=widget'), ('edit', 'other', '--alias=widget'),
                     ('edit', 'other', '--label=widget'), ('add', 'X', '--alias=widget-2'),
                     ('edit', 'other', '--label='), ('add', 'X', '--label=abc'),
                     ('add', 'X', '--label=has spaces'), ('edit', 'other', '--label=Other')):
            self.cli(*args, code=1)
        self.assertEqual(self.snapshot(), before)
        self.cli('--global', 'add', 'Independent', '--label', 'widget', standalone=True)
        self.cli('restore', 'widget')
        self.assertEqual(self.store().find('widget')['id'], g['id'])
        doc = self.store().document
        doc['goals'][0]['label'] = 'other'
        with self.assertRaisesRegex(ValueError, 'already belongs'):
            validate(doc)

    def test_bulk_preview_reserves_late_aliases_and_overrides_then_undo(self):
        rows = self.legacy()
        path = self.store().path
        original = path.read_bytes()
        before = self.snapshot()
        opts = ('--set', rows[5]['id'] + '=shell-startup-2', '--set', rows[3]['id'] + '=config-editors')
        result = self.report(*opts)
        self.assertEqual(result, self.report('--dry-run', *opts))
        self.assertEqual(result['pending'], 6)
        self.assertEqual([r['label'] for r in result['labels']],
                         ['shell-startup-3', 'shell-startup', 'shell-startup-4',
                          'config-editors', 'shell-startup-5', 'shell-startup-2'])
        self.assertEqual([r['source'] for r in result['labels']],
                         ['title', 'alias', 'title', 'override', 'title', 'override'])
        self.assertTrue(result['labels'][1]['removed'])
        self.assertNotIn('notes', result['labels'][0])
        self.assertEqual(before, self.snapshot())
        done = self.report('--yes', '--expect', result['review'], *opts)
        self.assertEqual(done['status'], 'complete')
        self.assertEqual(done['labels'], result['labels'])
        self.assertEqual(self.store().document['schema'], 3)
        self.assertEqual(self.store().goals,
                         [dict(g, label=r['label']) for g, r in zip(rows, done['labels'])])
        self.assertEqual(self.store().find('@dead')['id'], rows[2]['id'])
        saved = self.snapshot()
        self.assertEqual(self.report('--yes', *opts)['status'], 'unchanged')
        self.assertIsNone(self.report('--yes')['transaction'])
        self.cli('labels', '--yes', '--set', rows[0]['id'] + '=replaced', code=1)
        self.assertEqual(saved, self.snapshot())
        store = Store(state_root())
        ops, guards, catalogs = store.inverse(done['transaction'])
        store.apply('undo', ops, guards, catalogs=catalogs, retain=True)
        self.assertEqual(original, path.read_bytes())

    def test_review_validation_guards_and_rollback(self):
        rows = self.legacy()
        prior = self.store()
        token = self.report()['review']
        before = self.snapshot()
        ident = rows[0]['id']
        for bad in ('unused', ident[:9] + '=name', 'f'*32 + '=name', ident + '=dead',
                    ident + '=shell-startup', ident + '='):
            self.cli('labels', '--yes', '--set', bad, code=1)
        self.cli('labels', '--yes', '--set', ident + '=first', '--set', ident + '=second', code=1)
        self.cli('labels', '--yes', '--expect', token, '--set', ident + '=other', code=1)
        self.cli('labels', '--dry-run', '--yes', code=2)
        self.assertEqual(before, self.snapshot())
        self.cli('note', ident, 'concurrent update')
        newer = prior.path.read_bytes()
        self.cli('labels', '--yes', '--expect', token, code=1)
        with self.assertRaisesRegex(ValueError, 'changed'):
            prior.labels(apply=True)
        real = Store.save
        def interrupt(store, doc):
            real(store, doc)
            if doc['status'] == 'applying':
                raise KeyboardInterrupt()
        with patch.object(Store, 'save', interrupt), self.assertRaises(KeyboardInterrupt):
            self.store().labels(apply=True)
        self.assertEqual(prior.path.read_bytes(), newer)

    def test_partial_upgrade_old_records_and_project_tag_limits(self):
        rows = self.legacy(1)
        before = self.snapshot()
        self.assertEqual(self.report()['pending'], len(rows))
        self.cli('add', 'New one', '--dry-run')
        self.assertEqual(before, self.snapshot())
        new = self.add('New one')
        saved = self.store()
        self.assertEqual(saved.find('new-one')['id'], new['id'])
        self.assertEqual(saved.goals[:-1], [dict(g, alias=None, label=None) for g in rows])
        self.cli('edit', rows[0]['id'], '--label', 'keep-me')
        doc = self.store().document
        doc['goals'][1]['tags'] = []
        saved.path.write_text(json.dumps(doc))
        report = self.report()
        self.assertEqual(report['pending'], 5)
        self.assertEqual(report['tag_repairs'], [rows[1]['id']])
        doc['goals'][1]['tags'] = list(map(str, range(256)))
        saved.path.write_text(json.dumps(doc))
        before = self.snapshot()
        self.assertIn('256 tags', self.cli('labels', '--yes', code=1).stderr)
        self.assertEqual(before, self.snapshot())
        doc['goals'][1]['tags'] = []
        saved.path.write_text(json.dumps(doc))
        self.report('--yes')
        self.assertEqual(self.store().find('keep-me')['id'], rows[0]['id'])
        self.assertEqual(self.store().goals[1]['tags'], ['dots'])

    def test_sync_and_exports_ignore_label_only_changes(self):
        from todo_plan import thread_name
        from todo_sync import snapshot, objective
        goal = self.add('Fix literal $(never) editor', alias='tools', label='editor', accept='check')
        def projections():
            store = self.store()
            g = store.find(goal['id'])
            return (thread_name(store.scope, g), snapshot(g, {}), objective(g),
                    self.cli('brief', g['label']).stdout, self.cli('show', g['label'], '--markdown').stdout)
        previous = projections()
        self.cli('edit', 'editor', '--label', 'editor-work')
        self.assertEqual(previous, projections())
        self.store().mutate('edit', goal['id'], title='Renamed by sync')
        self.assertEqual(self.store().find('editor-work')['id'], goal['id'])

    def test_human_review_native_route_and_empty_scope(self):
        (self.dots/'bin').mkdir()
        for name in ('dots-todo','dots-todo-labels','dots-todo-add'):
            shutil.copy2(fixtures.ROOT/'bin'/name, self.dots/'bin'/name)
        before = self.snapshot()
        self.assertEqual(self.report('--yes')['status'], 'unchanged')
        self.assertEqual(before, self.snapshot())
        rows = self.legacy()
        self.assertEqual(self.report(native=True), self.report())
        for width in (40, 80, 120):
            output = self.cli('labels', env=dict(self.env, COLUMNS=str(width))).stdout
            self.assertTrue(all(cells(line) <= width for line in output.splitlines()), output)
            self.assertIn('shell-startup', output)
            self.assertIn(rows[-1]['id'], output)
            self.assertIn('removed', output)
        report = self.report('--yes', native=True)
        self.assertEqual(report['status'], 'complete')
        self.assertEqual(self.report()['pending'], 0)


if __name__ == '__main__':
    unittest.main()
