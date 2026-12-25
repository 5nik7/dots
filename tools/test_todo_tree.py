#!/usr/bin/env python3
"""Tree views preserve goal data, ordering and read-only ancestor context."""
import io
import json
from unittest.mock import patch
import unittest
import test_todo as fixtures
from todo_tree import tree,filtered
from todo_core import Goals,scope

class Tree(unittest.TestCase):
    def setUp(self):fixtures.Todo.setUp(self)
    cli=fixtures.Todo.cli
    add=fixtures.Todo.add

    def test_cli_tree_context_matches_and_exact_data(self):
        parent=self.add('Parent',priority='low',alias='parent')
        child=self.add('Child needle',parent=parent['id'],priority='high')
        other=self.add('Other',priority='normal')
        tree_output=self.cli('list','--query','needle').stdout
        self.assertIn('1',tree_output);self.assertIn('[context]',tree_output)
        self.assertIn('Parent',tree_output);self.assertIn('Child needle',tree_output)
        self.assertLess(tree_output.index('Parent'),tree_output.index('Child needle'))
        self.assertNotIn('Parent',self.cli('list','--query','needle','--list-type','regular').stdout)
        json_tree=self.cli('list','--query','needle','--list-type','tree','--json').stdout
        self.assertEqual(json_tree,self.cli('list','--query','needle','--list-type','regular','--json').stdout)
        self.assertEqual([g['id'] for g in json.loads(json_tree)['goals']],[child['id']])
        self.assertEqual(self.cli('list','--markdown','--list-type','regular').stdout,self.cli('list','--markdown','--list-type','tree').stdout)
        view=tree([child,other],[parent,child,other])
        self.assertEqual([(g['title'],depth,context) for g,depth,context in view],[('Other',0,False),('Parent',0,True),('Child needle',1,False)])

    def test_fuzzy_filter_and_parent_non_actionability(self):
        parent=self.add('Parent');child=self.add('Needle child',parent=parent['id'])
        snapshot=dict(schema=1,goals=[parent,child],eligible=[1],search=['Parent','Needle child'],
                      labels=['PARENT','  CHILD'],context=['MUTED PARENT','  MUTED CHILD'])
        payload,matches,indices=filtered(snapshot,'nch')
        self.assertEqual(matches,{1});self.assertEqual(indices,[0,1])
        self.assertIn(b'1 matching goals',payload);self.assertIn(b'0\tMUTED PARENT\0',payload)
        from todo_menu import browse
        from todo_commands import parser
        from interaction import SelectionEvent
        args=parser().parse_args(['browse'])
        ancestor=dict(parent,_todo_context=True)
        def fake_pick(store,goals,frame,context):
            frame['_goals']=[ancestor]
            if not frame.get('notice'):raise SelectionEvent('plan',0)
            return None
        with patch('todo_menu.pick',side_effect=fake_pick),patch('todo_menu.apply') as mutate,patch('todo_plan.launch') as launch:
            self.assertEqual(browse(scope(),args),0)
            mutate.assert_not_called();launch.assert_not_called()

    def test_flat_and_tree_search_labels_aliases_and_uuids_after_reload(self):
        from todo_menu import pick
        from menu_tmux import read_request
        parent = self.add('A long project', alias='tracker', label='project-root')
        child = self.add('Restore Codex' * 4, parent=parent['id'], alias='zzzz', label='config-editors')
        store = Goals(scope())
        store.mutate('start', child['id'])
        store = Goals(scope())
        for mode in ('regular', 'tree'):
            frame = dict(list_type=mode, query='config-editors', selected=child['id'])
            def inspect(title, labels, multi, preview, *args, **kwargs):
                selected = kwargs['focus_index']
                self.assertIsNotNone(selected)
                self.assertIn(selected, kwargs['initial_indices'])
                self.assertNotIn('zzzz', labels[selected])
                self.assertTrue(labels[selected].endswith(' · doing · config-editors'))
                snapshot = read_request(preview[2]['DOTS_TODO_PREVIEW'])
                for value in ('config-editors', 'zzzz', 'project-root', child['id']):
                    self.assertIn(value, snapshot['previews'][selected])
                for query in ('config-editors', 'zzzz', child['id'], child['id'][:9], 'Restore',
                              *(['doing'] if mode == 'regular' else [])):
                    payload, matches, order = filtered(snapshot, query)
                    self.assertEqual(matches, {selected})
                    self.assertEqual(order, kwargs['initial_indices'])
                    self.assertIn((str(selected) + '\t' + labels[selected] + '\0').encode(), payload)
                    self.assertEqual(b'matching goals' in payload, mode == 'tree')
                return [selected]
            with patch('todo_menu.terminal', return_value=True), patch('todo_menu.rich_fzf_available', return_value=True), \
                    patch('todo_menu.RichSelector.fzf', side_effect=inspect):
                self.assertEqual(pick(store, store.goals, frame, None)['id'], child['id'])
                self.assertEqual(frame['selected'], child['id'])

    def test_long_label_fits_without_losing_status_or_full_preview(self):
        from files.catalog import Presentation
        from resources import cells
        from todo_menu import rows
        goal = Goals(scope()).mutate('add', title='界 mobile layout ' * 10)['goals'][0]
        label = 'configuration-' + 'x' * 50
        goal = dict(goal, label=label, _todo_depth=50)
        store = Goals(scope())
        for columns in (40, 80, 120):
            for icons in (True, False):
                ui = Presentation(io.StringIO(), terminal=True)
                ui.icons = icons
                width = columns - 9
                labels, previews = rows(store, [goal], ui, width)
                row = labels[0]
                self.assertLessEqual(cells(row), width)
                self.assertEqual('󰄱' in row, icons)
                self.assertIn(' · open · config', row)
                if columns == 120:
                    self.assertTrue(row.endswith(label))
                else:
                    self.assertTrue(row.endswith('…'))
                self.assertIn(label, ''.join(previews[0].split()))
                self.assertIn(goal['id'], ''.join(previews[0].split()))
                labels, _ = rows(store, [dict(goal, label='config-editors', status='blocked')], ui, width)
                self.assertTrue(labels[0].endswith(' · blocked · config-editors'))
                self.assertLessEqual(cells(labels[0]), width)

    def test_codex_labels_stay_in_the_selected_project(self):
        from todo_sync_cli import render
        goal = Goals(scope()).mutate('add', title='Readable local goal', alias='legacy-name')['goals'][0]
        label = goal['label']
        row = dict(id='thread-one', title='Task', goal_id=goal['id'], status='open', scope=scope())
        snapshot = dict(action='codex', tasks=[row])
        stream = io.StringIO()
        render(snapshot, stream, selected=scope())
        self.assertIn(label, stream.getvalue())
        self.assertIn(goal['id'], stream.getvalue())
        self.assertNotIn('label', row)
        stream = io.StringIO()
        with patch('todo_sync_cli.Goals') as load:
            render(dict(snapshot, all_projects=True), stream, selected=scope())
            load.assert_not_called()
        self.assertNotIn(label, stream.getvalue())
        self.assertIn(goal['id'], stream.getvalue())
        stream = io.StringIO()
        with patch('todo_sync_cli.Goals', side_effect=ValueError('unavailable')):
            render(snapshot, stream, selected=scope())
        self.assertNotIn(label, stream.getvalue())
        self.assertIn(goal['id'], stream.getvalue())

    def test_codex_link_and_conflict_selectors_keep_exact_ids(self):
        import todo_task_menu as menu
        selected = scope()
        goal = Goals(selected).mutate('add', title='Pick this one', label='config-editors')['goals'][0]
        task = dict(title='Codex thread', archived=False)
        item = dict(task=task, goal_id=None, steps=None, plans=[], objective=None, selected_revision=None)
        with patch.object(menu, 'opened'), patch.object(menu, 'details', return_value=item), \
                patch.object(menu, 'select', side_effect=['link', goal['id']]) as pick, \
                patch.object(menu, 'confirm', return_value=True) as confirm, patch.object(menu, 'invoke') as invoke:
            menu.task_actions(selected, None, 'thread-one', None)
            self.assertEqual(pick.call_args.args[1], [(goal['id'], 'Pick this one · config-editors')])
            self.assertIn('config-editors', confirm.call_args.args[0])
            invoke.assert_called_once_with(selected, None, ['link', goal['id'], '--thread', 'thread-one', '--yes'])
        conflict = dict(goal=goal['id'], field='status')
        with patch.object(menu, 'opened'), patch.object(menu, 'conflicts', return_value=[conflict]), \
                patch.object(menu, 'select', side_effect=['0', 'todo']) as pick, \
                patch.object(menu, 'page_text') as page, patch.object(menu, 'invoke') as invoke:
            menu.review_conflicts(selected, None)
            self.assertEqual(pick.call_args_list[0].args[1], [('0', 'config-editors · status')])
            self.assertIn('config-editors', page.call_args.args[0])
            self.assertIn(goal['id'], page.call_args.args[0])
            invoke.assert_called_once_with(selected, None, ['conflicts', goal['id'], '--resolve', 'todo',
                                                           '--field', 'status', '--yes'])

if __name__=='__main__':unittest.main()
