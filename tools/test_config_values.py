#!/usr/bin/env python3
"""Typed config and exact reads in disposable profile/state roots."""
import json
import os
import shutil
import subprocess
import unittest
from unittest.mock import patch
import test_profile_config as fixtures
from config_values import Controls, parts, name, current
from config_cli import ControlPlan
from config_namespace import direct_owner
from profile_config import context, keys
from transactions import Store

class Values(fixtures.ProfileConfig):
    def setUp(self):
        super().setUp()
        shutil.copytree(fixtures.ROOT/'default',self.root/'default')
        self.environ=patch.dict(os.environ,self.env,clear=True);self.environ.start();self.addCleanup(self.environ.stop)
        current.cache_clear();self.addCleanup(current.cache_clear)

    def test_tmux_agent_choices_and_projection(self):
        from config_completion import key_candidates, value_candidates
        from config_menu import Inventory
        from config_refresh import effective
        key = 'tmux.agents.fields.thread_id'
        self.assertIn(key, dict(key_candidates(self.root, 'tmux.agents.fields.thr')))
        self.assertEqual([v for v, _ in value_candidates(self.root, key)], ['auto','show','hide'])
        self.assertEqual(Inventory(self.root, self.platform).find('tmux.agents.preset').constraints['choices'],
                         ['compact','codex'])
        self.assertEqual([v for v, _ in value_candidates(self.root, 'tmux.agents.reasoning_format')],
                         ['labels', 'icons', 'letters', 'full'])
        self.assertIn('colors.tmux.agents.slash.fg', dict(key_candidates(self.root,'colors.tmux.agents.slash.')))
        self.assertIn('colors.tmux.agents.compaction_count.bold',
                      dict(key_candidates(self.root, 'colors.tmux.agents.compaction_count.')))
        self.assertEqual(self.run_config('get', 'colors.tmux.agents.compactions.fg').stdout, 'light_foreground\n')
        for name, color in [('subagents','blue'), ('subagent_count','bright_blue')]:
            self.assertEqual(self.run_config('get', f'colors.tmux.agents.{name}.fg').stdout, color+'\n')
        compaction = 'icons.tmux.agents.compactions'
        choices = list('󰦛󰑐')
        self.assertEqual(Inventory(self.root,self.platform).find(compaction).constraints['presets'], choices)
        for icon in choices:
            self.assertIn(icon, dict(value_candidates(self.root, compaction, icon)))
        self.run_config('set', compaction, '⟳', '--profile', self.platform, '--no-refresh')
        self.assertEqual(effective(self.root)['apps']['tmux']['icons']['agents.compactions'], '⟳')
        self.run_config('unset', compaction, '--profile', self.platform, '--no-refresh')
        self.assertEqual(self.run_config('get', compaction).stdout, '\n')
        fill = 'colors.tmux.agents.bg'
        self.assertIn(fill, dict(key_candidates(self.root, 'colors.tmux.agents.b')))
        self.assertEqual(self.run_config('get', fill).stdout, 'background\n')
        self.assertEqual(self.run_config('get', 'tmux.agents.reasoning_format').stdout, 'labels\n')
        self.assertEqual(self.run_config('get', 'tmux.agents.context_label').stdout, 'counting-rods\n')
        self.assertEqual([v for v, _ in value_candidates(self.root, 'tmux.agents.context_label')],
                         ['counting-rods','dynamic','icon','compact','none'])
        badge = 'icons.tmux.agents.subagents'
        self.assertEqual(self.run_config('get', badge).stdout, '\n')
        self.assertEqual(Inventory(self.root,self.platform).find(badge).constraints['presets'], list('󰚩'))
        for icon, description in zip('󰚩', ('Hierarchy','Agent','Robot','Team')):
            self.assertIn((icon,description), value_candidates(self.root, badge, icon))
        self.run_config('set', badge, '', '--profile', self.platform, '--no-refresh')
        self.run_config('set', 'tmux.agents.context_label', 'icon', '--profile', self.platform, '--no-refresh')
        self.assertEqual(self.run_config('get', 'formatting.tmux.agents.separator').stdout, '▕▏\n')
        self.run_config('set', key, 'always', '--no-refresh', code=1)
        self.run_config('set', key, 'show', '--defaults', '--no-refresh')
        self.run_config('set', key, 'hide', '--profile', self.platform, '--no-refresh')
        self.run_config('set', 'colors.tmux.agents.version.italic', 'true', '--no-refresh')
        self.run_config('set', 'icons.tmux.agents.reasoning.ultra', 'Z', '--no-refresh')
        self.run_config('set', 'formatting.tmux.agents.separator', ' | ', '--no-refresh')
        self.run_config('set', 'formatting.tmux.agents.model_separator', ' ~ ', '--no-refresh')
        self.run_config('set', 'colors.tmux.agents.slash.fg', '#123456', '--no-refresh')
        self.run_config('set', fill, '#334455', '--profile', self.platform, '--no-refresh')
        prefs = effective(self.root)['apps']['tmux']
        self.assertEqual(prefs['colors']['agents']['bg'], '#334455')
        self.run_config('unset', fill, '--profile', self.platform, '--no-refresh')
        self.assertEqual(self.run_config('get', fill).stdout, 'background\n')
        self.assertEqual(prefs['options']['agents']['fields']['thread_id'], 'hide')
        self.assertEqual(prefs['options']['agents']['context_value'], 'used')
        self.assertEqual(prefs['icons']['agents.context'], '')
        self.assertEqual(prefs['options']['agents']['context_label'], 'icon')
        self.assertEqual(prefs['icons']['agents.subagents'], '')
        self.assertFalse(prefs['colors']['agents.subagents']['bold'])
        self.assertTrue(prefs['colors']['agents.subagent_count']['bold'])
        self.assertFalse(prefs['colors']['agents.compactions']['bold'])
        self.assertTrue(prefs['colors']['agents.compaction_count']['bold'])
        self.assertTrue(prefs['colors']['agents.context_used']['bold'])
        self.assertTrue(prefs['colors']['agents.context_remaining']['bold'])
        self.assertEqual(prefs['formatting']['agents']['separator'], ' | ')
        self.assertEqual(prefs['formatting']['agents']['model_separator'], ' ~ ')
        self.assertEqual(prefs['colors']['agents.slash']['fg'], '#123456')
        self.assertTrue(prefs['colors']['agents.version']['italic'])
        self.assertEqual(prefs['icons']['agents.reasoning.ultra'], 'Z')
        self.run_config('unset', key, '--profile', self.platform, '--no-refresh')
        self.assertEqual(self.run_config('get', key).stdout, 'show\n')

    def test_nvim_color_groups_layering_projection_and_reset(self):
        from config_refresh import effective
        self.run_config('set', 'color_groups.nvim.borders.fg', '#123456', '--defaults', '--no-refresh')
        self.run_config('set', 'nvim.colors.FloatBorder.bg', '#654321', '--no-refresh')
        self.run_config('set', 'nvim.colors.SnacksPickerBorder.italic', 'true', '--no-refresh')
        key = 'nvim.colors.SnacksPickerBorder.fg'
        data = json.loads(self.run_config('explain', key, '--json').stdout)
        self.assertEqual(data['inherited_from'], 'nvim.color_groups.borders.fg')
        self.assertEqual(data['source'], str(self.root / 'default/config.json'))
        self.assertEqual(self.run_config('get', key, native=True).stdout, '#123456\n')
        self.assertEqual(self.run_config('get', 'nvim.colors.SnacksPickerBorder.bg').stdout, '#654321\n')
        self.run_config('set', key, '#abcdef', '--no-refresh')
        native = effective(self.root)['apps']['nvim']['options']
        self.assertEqual(native['highlights']['SnacksPickerBorder'], {'fg': '#abcdef', 'italic': True})
        self.assertEqual(native['highlights']['BlinkCmpDocBorder'], {'fg': '#123456'})
        self.assertNotIn('color_groups', native)
        self.run_config('unset', key, '--no-refresh')
        self.assertEqual(self.run_config('get', key).stdout, '#123456\n')
        self.run_config('unset', 'nvim.color_groups.borders.fg', '--defaults', '--no-refresh')
        native = effective(self.root)['apps']['nvim']['options']
        self.assertNotIn('BlinkCmpDocBorder', native['highlights'])
        self.assertEqual(native['highlights']['SnacksPickerBorder'], {'italic': True})

    def test_git_view_and_progress_choices_reset_and_activation(self):
        from config_menu import Inventory,Draft
        from config_refresh import effective,after_save
        for key,default,choices,consumer in (
                ('cli.progress','both',['none','spinner','bar','both'],'cli'),
                ('git.view','default',['default','short','verbose'],'git')):
            self.assertEqual(self.run_config('get',key).stdout,default+'\n')
            self.run_config('set',key,'invalid','--no-refresh',code=1)
            row=Inventory(self.root,self.platform).find(key)
            self.assertEqual(row.constraints['choices'],choices)
            before=effective(self.root)
            Draft(Inventory(self.root,self.platform),row).prepare(choices[1]).plan.apply('set')
            with patch('config_refresh.refresh',side_effect=AssertionError('view preferences must not publish')):
                self.assertEqual(after_save(self.root,before)['consumers'],[dict(app=consumer,status='next invocation')])
            self.assertEqual(self.run_config('get',key,native=True).stdout,choices[1]+'\n')
            current.cache_clear()
            from cli_preferences import git_view,progress_mode
            if consumer=='git':
                self.assertEqual(git_view(human=True),'short')
                self.assertIsNone(git_view(human=False))
                self.assertEqual(git_view('verbose',human=True),'verbose')
                self.assertIsNone(git_view('verbose',human=True,data=True))
            else:
                with patch.dict(os.environ,{'DOTS_PROGRESS':'auto'}): self.assertEqual(progress_mode(),'spinner')
                with patch.dict(os.environ,{'DOTS_PROGRESS':'bar'}): self.assertEqual(progress_mode(),'bar')
                with patch.dict(os.environ,{'DOTS_PROGRESS':'never'}): self.assertEqual(progress_mode(),'none')
            self.assertEqual(json.loads(self.run_config('explain',key,'--json').stdout)['activation'],'next invocation')
            self.run_config('set',key,'null','--json-value','--no-refresh')
            self.assertEqual(self.run_config('get',key).stdout,default+'\n')

    def test_spinner_preset_choices_review_and_activation(self):
        from config_completion import key_candidates, value_candidates
        from config_menu import Draft, Inventory

        key = 'cli.spinner'
        from progress_preferences import presets
        choices = list(presets('spinner').values())
        self.assertEqual(choices[21:], ['ellipsis', 'counting-rods'])
        self.assertIn('dots', choices)
        self.assertIn(key, dict(key_candidates(self.root, 'cli.spin')))
        self.assertEqual([v for v, _ in value_candidates(self.root, key)], choices)
        self.assertEqual([v for v, _ in value_candidates(self.root, 'cli.settings.spinner', 'nerd')], ['nerd-font'])
        self.run_config('set', key, 'both', '--no-refresh', code=1)
        self.run_config('set', key, '20', '--json-value', '--no-refresh', code=1)

        inventory = Inventory(self.root, self.platform)
        row = inventory.find(key)
        self.assertEqual(row.value, 'braille')
        self.assertEqual(row.constraints['choices'], choices)
        draft = Draft(inventory, row).prepare('nerd-font')
        self.assertIn('next invocation', draft.review())
        self.assertEqual(self.run_config('get', key).stdout, 'braille\n')
        with patch('config_refresh.refresh', side_effect=AssertionError('spinner must not publish')):
            saved = draft.save()
        self.assertEqual(saved['refresh']['consumers'], [dict(app='cli', status='next invocation')])
        self.assertEqual(self.run_config('get', key, native=True, DOTS_ICONS='always').stdout, 'nerd-font\n')
        self.assertEqual(self.run_config('get', 'cli.progress').stdout, 'both\n')
        explained = json.loads(self.run_config('explain', key, '--json').stdout)
        self.assertEqual((explained['value'], explained['consumer'], explained['activation']),
                         ('nerd-font', 'cli', 'next invocation'))
        self.assertEqual(explained['constraints']['choices'], choices)

    def test_spinner_preset_inheritance_and_reset(self):
        key = 'cli.spinner'
        leaf = self.root / 'profiles/linux/distros/fixture'
        leaf.mkdir(parents=True)
        (leaf / 'profile.json').write_text(json.dumps(dict(schema=1, id='linux/fixture', files=[])))
        self.run_config('set', key, 'nerd-font', '--profile', 'linux', '--no-refresh')
        child = ('--profile', 'linux/fixture')
        self.assertEqual(self.run_config('get', key, *child).stdout, 'nerd-font\n')
        self.run_config('set', key, 'braille', *child, '--no-refresh')
        self.assertEqual(self.run_config('get', key, *child, native=True).stdout, 'braille\n')
        self.run_config('set', key, 'null', '--json-value', *child, '--no-refresh')
        inherited = json.loads(self.run_config('explain', key, *child, '--json').stdout)
        self.assertEqual(inherited['value'], 'nerd-font')
        self.assertEqual(inherited['source'], str(self.root / 'profiles/linux/config.json'))
        self.run_config('unset', key, '--profile', 'linux', '--no-refresh')
        self.assertEqual(self.run_config('get', key, *child).stdout, 'braille\n')

    def test_progress_bar_config_review_inheritance_and_reset(self):
        from config_completion import value_candidates
        from config_menu import Draft, Inventory
        key = 'cli.progress_bar'
        choices = ['default', 'nerd-font', 'ascii']
        self.assertEqual([v for v, _ in value_candidates(self.root, key)], choices)
        self.assertEqual(self.run_config('get', key).stdout, 'default\n')
        self.run_config('set', key, 'braille', '--no-refresh', code=1)
        inventory = Inventory(self.root, self.platform)
        row = inventory.find(key)
        self.assertEqual(row.constraints['choices'], choices)
        draft = Draft(inventory, row).prepare('nerd-font')
        self.assertIn('next invocation', draft.review())
        with patch('config_refresh.refresh', side_effect=AssertionError('must not publish')):
            saved = draft.save()
        self.assertEqual(saved['refresh']['consumers'], [dict(app='cli', status='next invocation')])
        self.assertEqual(self.run_config('get', 'cli.settings.progress_bar', native=True).stdout, 'nerd-font\n')
        self.run_config('set', key, 'nerd-font', '--defaults', '--no-refresh')
        self.run_config('set', key, 'ascii', '--profile', 'linux', '--no-refresh')
        self.assertEqual(self.run_config('get', key, '--profile', 'linux').stdout, 'ascii\n')
        self.run_config('unset', key, '--profile', 'linux', '--no-refresh')
        self.assertEqual(self.run_config('get', key, '--profile', 'linux').stdout, 'nerd-font\n')
        self.assertEqual(self.run_config('get', 'cli.spinner').stdout, 'braille\n')

    def test_cleanup_preference_validation_reset_and_consumer(self):
        import io
        from contextlib import redirect_stdout
        import cleanup_cli
        key='cleanup.checkpoint_min_age_days'
        self.run_config('set',key,'45','--defaults','--no-refresh')
        self.assertEqual(self.run_config('get',key).stdout,'45\n')
        self.run_config('set',key,'60','--no-refresh')
        for bad in ('-1','36501','true','abc'):
            self.run_config('set',key,bad,'--no-refresh',code=1)
        self.assertEqual(Controls(self.root).resolve(direct_owner(key))['value'],60)
        explanation=json.loads(self.run_config('explain',key,'--json').stdout)
        self.assertEqual(explanation['activation'],'next invocation')
        for flag,expected in [([],60),(['--older-than','7'],7)]:
            current.cache_clear()
            with patch('cleanup_cli.Termux') as adapter,patch('cleanup_cli.detect',return_value={'platform':'termux'}),patch('cleanup_cli.available',return_value=0),redirect_stdout(io.StringIO()):
                adapter.return_value.candidates.return_value=([],[])
                self.assertEqual(cleanup_cli.main(['scan','--group','project-checkpoints','--json',*flag]),0)
                self.assertEqual(adapter.return_value.candidates.call_args.args[1],expected)
        self.run_config('unset',key,'--no-refresh')
        self.assertEqual(self.run_config('get',key).stdout,'45\n')

    def test_backup_controls_preserve_explicit_choices_and_validate(self):
        self.assertEqual(Controls(self.root).resolve('apps.bak.mode')['value'],'move')
        for key,value in [('bak.mode','copy'),('bak.location','adjacent'),('bak.store','~/my backups')]:
            self.run_config('set',key,value,'--no-refresh')
            self.assertEqual(Controls(self.root).resolve(direct_owner(key))['value'],value)
        for key,value in [('bak.mode','delete'),('bak.location','anywhere'),('bak.store','relative')]:
            before=self.path.read_bytes()
            self.run_config('set',key,value,'--no-refresh',code=1)
            self.assertEqual(self.path.read_bytes(),before)

    def test_config_list_view_choices_inheritance_and_reset(self):
        from config_menu import Inventory
        from config_values import candidates

        key = 'config.list_view'
        row = Inventory(self.root, self.platform).find(key)
        self.assertEqual(row.value, 'tree')
        self.assertIn('dots config list', row.description)
        self.assertEqual(row.constraints['choices'], ['tree', 'classic'])
        self.assertIn(direct_owner(key), keys(self.root))
        self.assertEqual(candidates(self.root, direct_owner(key)), ['tree', 'classic'])
        self.assertEqual(candidates(self.root, 'apps.files.list_view'), ['short', 'default', 'verbose'])
        for owner, invalid in ((key, 'short'), ('files.list_view', 'classic')):
            self.run_config('set', owner, invalid, '--no-refresh', code=1)

        leaf = self.root/'profiles/linux/distros/fixture'
        leaf.mkdir(parents=True)
        (leaf/'profile.json').write_text(json.dumps(dict(schema=1, id='linux/fixture', files=[])))
        self.run_config('set', key, 'classic', '--profile', 'linux', '--no-refresh')
        child = ('--profile', 'linux/fixture')
        explanation = json.loads(self.run_config('explain', key, *child, '--json').stdout)
        self.assertEqual(explanation['value'], 'classic')
        self.assertEqual(explanation['consumer'], 'config')
        self.assertEqual(explanation['activation'], 'next invocation')
        self.assertEqual(explanation['source'], str(self.root/'profiles/linux/config.json'))
        self.run_config('set', key, 'tree', *child, '--no-refresh')
        self.assertEqual(self.run_config('get', key, *child, native=True).stdout, 'tree\n')
        self.run_config('unset', key, *child, '--no-refresh')
        self.assertEqual(self.run_config('get', key, *child).stdout, 'classic\n')
        self.assertEqual(self.run_config('get', key, '--defaults').stdout, 'tree\n')

    def test_todo_checkbox_discovery_and_inheritance(self):
        from config_completion import key_candidates
        from config_menu import Inventory
        inventory = Inventory(self.root, self.platform)
        options = dict(key_candidates(self.root, 'icons.status.todo'))
        for name, glyph in [('todo_incomplete', '󰄱'), ('todo_complete', '󰄵')]:
            key = 'icons.status.' + name
            self.assertIn(key, options)
            self.assertEqual(inventory.find(key).value, glyph)
            self.assertIsNone(inventory.find('colors.' + key + '.fg').value)
        key = 'icons.status.todo_incomplete'
        self.run_config('set', key, '○', '--defaults', '--no-refresh')
        self.run_config('set', key, '□', '--no-refresh')
        self.assertEqual(self.run_config('get', key, native=True).stdout, '□\n')
        self.run_config('unset', key, '--no-refresh')
        self.assertEqual(self.run_config('get', key).stdout, '○\n')
        self.assertEqual(self.run_config('get', 'icons.status.todo_complete').stdout, '󰄵\n')

    def test_todo_use_editor_preference(self):
        from config_menu import Draft, Inventory
        from config_completion import key_candidates, value_candidates
        from config_transfer import portable
        from todo_commands import parser
        from todo_input import use_editor
        key = 'todo.use_editor'
        args = parser().parse_args(['note', 'example'])
        self.assertEqual(direct_owner(key), 'apps.todo.use_editor')
        self.assertFalse(portable(direct_owner(key)))
        self.assertIn(key, dict(key_candidates(self.root, 'todo.use_')))
        self.assertEqual([v for v, _ in value_candidates(self.root, key)], ['true', 'false'])
        self.assertFalse(use_editor(args))
        inventory = Inventory(self.root, self.platform)
        row = inventory.find(key)
        self.assertFalse(row.value)
        draft = Draft(inventory, row).prepare('true')
        self.assertIn('next invocation', draft.review())
        self.assertFalse(use_editor(args))
        with patch('config_refresh.refresh', side_effect=AssertionError('unexpected publication')):
            self.assertEqual(draft.save()['refresh']['consumers'], [dict(app='todo', status='next Todo invocation')])
        self.assertTrue(use_editor(args))
        self.assertFalse(use_editor(parser().parse_args(['browse', '--no-editor'])))
        self.assertEqual(self.run_config('get', key, native=True).stdout, 'true\n')
        self.run_config('set', key, 'sometimes', '--dry-run', code=1)
        self.run_config('unset', key)
        self.assertEqual(self.run_config('get', key).stdout, 'false\n')
        self.run_config('set', key, 'true', '--defaults', '--no-refresh')
        self.run_config('set', key, 'false', '--no-refresh')
        self.assertEqual(self.run_config('get', key).stdout, 'false\n')
        self.run_config('unset', key)
        self.assertEqual(self.run_config('get', key).stdout, 'true\n')
        self.assertFalse((self.home/'state/dots/themes/generations').exists())

    def test_todo_sync_preferences_and_activation(self):
        from config_menu import Draft, Inventory
        from config_transfer import portable
        from config_values import candidates, value
        key = 'todo.sync.interval_seconds'
        inventory = Inventory(self.root, self.platform)
        for public, default in ((key, 30), ('todo.sync.history', True), ('todo.show_archived', False),
                                ('todo.show_steps', True), ('todo.show_agents', True)):
            owner = direct_owner(public)
            self.assertEqual(owner, 'apps.' + public)
            self.assertEqual(value(owner), default)
            self.assertEqual(inventory.find(public).value, default)
            self.assertEqual(portable(owner), public.startswith('todo.show_'))
            expected = ['5','30','60','3600'] if public == key else ['true','false']
            self.assertEqual(candidates(self.root, owner), expected)
        for invalid in ('4', '3601', 'true'):
            self.run_config('set', key, invalid, '--dry-run', code=1)
        self.run_config('set', 'todo.sync.history', 'enabled', '--dry-run', code=1)
        draft = Draft(inventory, inventory.find(key)).prepare('5')
        self.assertIn('next Todo invocation or sync cycle', draft.review())
        with patch('config_refresh.refresh', side_effect=AssertionError('unexpected theme publication')):
            result = draft.save()
        self.assertEqual(result['refresh']['consumers'][0]['app'], 'todo')
        self.assertEqual(value('apps.todo.sync.interval_seconds'), 5)
        explanation = json.loads(self.run_config('explain', key, '--json').stdout)
        self.assertEqual(explanation['consumer'], 'todo')
        self.assertIn('5..3600', explanation['constraints']['syntax'])
        self.run_config('set', key, '3600', '--defaults', '--no-refresh')
        self.assertEqual(self.run_config('get', key, native=True).stdout, '5\n')
        self.run_config('unset', key)
        self.assertEqual(self.run_config('get', key).stdout, '3600\n')
        self.assertFalse((self.home/'state/dots/themes/generations').exists())

    def test_files_list_preferences_discovery_review_and_activation(self):
        from config_menu import Draft, Inventory
        from config_transfer import portable
        from config_values import candidates
        view, grouping = 'files.list_view', 'files.group_by_status'
        self.assertEqual(self.run_config('get','files.settings','--json').stdout.count('\x1b'), 0)
        inventory = Inventory(self.root, self.platform)
        expected = [(view, 'short', ['short','default','verbose']), (grouping, True, [True,False])]
        for key, default, allowed in expected:
            self.assertIn(direct_owner(key), keys(self.root))
            self.assertTrue(portable(direct_owner(key)))
            row = inventory.find(key)
            self.assertEqual(row.value, default)
            self.assertEqual(row.constraints['choices'], allowed)
            self.assertEqual(candidates(self.root,direct_owner(key)), [v if isinstance(v,str) else json.dumps(v) for v in allowed])
            explanation = json.loads(self.run_config('explain',key,'--json').stdout)
            self.assertEqual((explanation['value'], explanation['consumer'], explanation['activation']),
                             (default, 'files', 'next invocation'))
            self.assertEqual(explanation['source'], str(self.root/'default/config.json'))
            self.run_config('set',key,'invalid','--no-refresh',code=1)
        before = self.path.read_bytes()
        draft = Draft(inventory, inventory.find(view)).prepare('verbose')
        self.assertIn('next dots files list invocation', draft.review())
        self.assertEqual(self.path.read_bytes(), before)
        with patch('config_refresh.refresh', side_effect=AssertionError('unexpected theme publication')):
            saved = draft.save()
        self.assertEqual(saved['refresh']['consumers'], [dict(app='files',status='next invocation')])
        self.assertEqual(self.run_config('get',view,native=True).stdout, 'verbose\n')
        self.run_config('set',grouping,'false')
        self.assertEqual(self.run_config('get',grouping).stdout, 'false\n')
        self.run_config('unset',view)
        self.run_config('unset',grouping)
        self.assertEqual(json.loads(self.run_config('get','files.settings','--json').stdout)['value'],
                         dict(list_view='short',group_by_status=True))
        self.assertFalse((self.home/'state/dots/current/theme').is_symlink())
        self.assertFalse((self.home/'state/dots/themes/generations').exists())

    def test_yazi_tab_bar_controls_and_next_launch(self):
        import io
        from contextlib import redirect_stdout
        from config_cli import main
        from config_menu import Draft, Inventory
        from config_refresh import affected, effective
        from config_values import candidates, validate_value

        branch = 'yazi.tab_bar'
        expected = dict(hide_in_tmux=False, only_with_multiple_tabs=True, labels='auto', width=20)
        self.assertEqual(json.loads(self.run_config('get', branch, '--json').stdout)['value'], expected)
        output = io.StringIO()
        with patch('config_cli.Styles', side_effect=AssertionError('Yazi setup read loaded unrelated styles')), \
             patch('profile_config.file_rows', side_effect=AssertionError('Yazi setup read inventoried files')), \
             redirect_stdout(output):
            self.assertEqual(main(['get', branch, '--json']), 0)
        self.assertEqual(json.loads(output.getvalue()), dict(schema=1, key=branch, value=expected,
                         path=str(self.root/'default/config.json'), profile=self.platform))
        inventory = Inventory(self.root, self.platform)
        for field, default in expected.items():
            self.assertEqual(inventory.find(branch + '.' + field).value, default)
        labels = branch + '.labels'
        self.assertEqual(candidates(self.root, direct_owner(labels)), ['auto', 'name', 'number'])
        explained = json.loads(self.run_config('explain', labels, '--json').stdout)
        self.assertEqual((explained['consumer'], explained['activation']), ('yazi', 'next Yazi launch'))
        self.assertEqual(explained['constraints']['choices'], ['auto', 'name', 'number'])
        defaults = Controls(self.root).defaults
        for field, invalid in [('labels', 'full'), ('width', -1), ('width', 4097),
                               ('width', True), ('hide_in_tmux', 0), ('only_with_multiple_tabs', 'true')]:
            with self.subTest(field=field, value=invalid), self.assertRaises(ValueError):
                validate_value(defaults, parts('apps.' + branch + '.' + field), invalid)
        for width in (0, 4096):
            validate_value(defaults, parts('apps.' + branch + '.width'), width)

        before = effective(self.root)
        draft = Draft(inventory, inventory.find(labels)).prepare('number')
        self.assertIn('Next Yazi launch', draft.review())
        with patch('config_refresh.refresh', side_effect=AssertionError('unexpected theme publication')):
            saved = draft.save()
        self.assertEqual(saved['refresh']['consumers'], [dict(app='yazi', status='next Yazi launch')])
        after = effective(self.root)
        self.assertEqual(affected(before, after), [])
        after['apps']['yazi']['icons']['sample'] = 'X'
        self.assertIn('yazi', affected(before, after))

        self.run_config('set', branch + '.width', '0', '--defaults')
        self.run_config('set', branch + '.hide_in_tmux', 'true')
        expected.update(labels='number', width=0, hide_in_tmux=True)
        self.assertEqual(json.loads(self.run_config('get', branch, '--json', native=True).stdout)['value'], expected)
        self.run_config('unset', labels)
        self.assertEqual(self.run_config('get', labels).stdout, 'auto\n')
        noop = json.loads(self.run_config('set', branch + '.width', '0', '--json').stdout)
        self.assertEqual(noop['refresh']['status'], 'unchanged')
        self.assertFalse((self.home/'state/dots/themes/generations').exists())

    def test_yazi_tab_bar_parent_and_selected_profile(self):
        branch = 'yazi.tab_bar'
        parent = self.root/'profiles/linux'
        leaf = parent/'distros/fixture'
        leaf.mkdir(parents=True)
        (leaf/'profile.json').write_text(json.dumps(dict(schema=1, id='linux/fixture', extends=['linux'])))
        (parent/'config.json').write_text(json.dumps(dict(schema=3, yazi=dict(settings=dict(tab_bar=dict(labels='name'))))))
        (leaf/'config.json').write_text(json.dumps(dict(schema=3, yazi=dict(settings=dict(tab_bar=dict(width=0, hide_in_tmux=False))))))
        resolved = json.loads(self.run_config('get', branch, '--profile', 'linux/fixture', '--json').stdout)
        self.assertEqual(resolved, dict(schema=1, profile='linux/fixture', key=branch, path=str(leaf/'config.json'),
                         value=dict(labels='name', width=0, hide_in_tmux=False, only_with_multiple_tabs=True)))
        self.assertEqual(self.run_config('get', branch + '.labels', '--profile', 'linux/fixture').stdout, 'name\n')

    def test_mixed_yazi_activation_preserves_existing_consumer_priority(self):
        from config_refresh import after_save
        before = {'config': {'apps': {}}, 'apps': {}}
        after = {'config': {'apps': {'wiki': {'reader': 'plain'}, 'setup': {'logo': True}}}, 'apps': {}}
        expected = [dict(app='wiki', status='next invocation or popup')]
        with patch('config_refresh.effective', return_value=after):
            self.assertEqual(after_save(self.root, before)['consumers'], expected)
            after['config']['apps']['yazi'] = {'tab_bar': {'labels': 'name'}}
            self.assertEqual(after_save(self.root, before)['consumers'], [*expected, dict(app='yazi', status='next Yazi launch')])

    def test_files_list_profile_inheritance_and_reset(self):
        base = self.root/'profiles/linux'
        leaf = base/'distros/fixture'
        leaf.mkdir(parents=True)
        (leaf/'profile.json').write_text(json.dumps(dict(schema=1, id='linux/fixture', files=[])))
        self.run_config('set','files.list_view','default','--profile','linux','--no-refresh')
        self.run_config('set','files.group_by_status','false','--profile','linux','--no-refresh')
        selected = context(self.root, 'linux/fixture')
        controls = Controls(self.root, selected)
        self.assertEqual(controls.values['apps']['files'], dict(list_view='default',group_by_status=False))
        self.assertEqual(controls.resolve('apps.files.list_view')['source'], str(base/'config.json'))
        self.run_config('set','files.list_view','verbose','--profile','linux/fixture','--no-refresh')
        self.assertEqual(Controls(self.root,selected).values['apps']['files'], dict(list_view='verbose',group_by_status=False))
        self.run_config('unset','files.list_view','--profile','linux/fixture','--no-refresh')
        self.assertEqual(Controls(self.root,selected).resolve('apps.files.list_view'),
                         controls.resolve('apps.files.list_view'))

    def test_literals_types_null_and_data(self):
        key='nvim.colors["@variable.member"].fg'
        self.assertEqual(name(parts(key)),key)
        self.assertIn('formatting.apps.todo.list_type',keys(self.root))
        self.assertIn('colors.apps.todo.field.status.value.fg',keys(self.root))
        self.assertEqual(self.run_config('get','colors.todo.field.status.value.fg').stdout,'null\n')
        self.assertEqual(self.run_config('get',key).stdout,'cyan\n')
        self.assertEqual(json.loads(self.run_config('get',key,'--json').stdout)['value'], 'cyan')
        self.run_config('get','nvim.settings.typo',code=1)
        self.run_config('set',key,'#123456','--no-refresh')
        self.assertEqual(self.run_config('get',key,native=True).stdout,'#123456\n')
        self.run_config('set','nvim.settings.options.wrap','false','--no-refresh')
        self.assertEqual(self.run_config('get','nvim.settings.options.wrap').stdout,'false\n')
        self.run_config('set','formatting.todo.indent','0','--no-refresh')
        self.assertEqual(self.run_config('get','formatting.todo.indent').stdout,'0\n')
        self.run_config('set','formatting.todo.list_type','invalid','--no-refresh',code=1)
        self.run_config('set','nvim.settings.options.wrap','null','--json-value','--no-refresh')
        self.assertEqual(self.run_config('get','nvim.settings.options.wrap').stdout,'true\n')
        self.assertEqual(self.run_config('get','colors.tmux.status.warning.fg').stdout,'warning\n')
        self.assertEqual(self.run_config('get','colors.cli.ui.heading.bg').stdout,'null\n')
        self.run_config('get','colors.not_a_role.fg',code=1)
        for malformed in ('nvim.colors["x"]junk','nvim.colors[1]','apps..nvim'):
            self.run_config('get',malformed,code=1)

    def test_guards_undo_and_popup(self):
        from config_menu import Inventory,Draft
        original=self.path.read_bytes()
        row=Inventory(self.root,self.platform).find('todo.formatting.list_type')
        draft=Draft(Inventory(self.root,self.platform),row).prepare('regular')
        self.assertEqual(draft.proposed,'regular')
        result=draft.plan.apply('set')
        self.assertEqual(Controls(self.root).resolve(row.key)['value'],'regular')
        store=Store(self.home/'state/dots');ops,guards,catalogs=store.inverse(result['id'])
        store.apply('undo',ops,guards,retain=True,catalogs=catalogs)
        self.assertEqual(json.loads(self.path.read_bytes()),json.loads(original))
        plan=ControlPlan(self.root,context(self.root));plan.edit('formatting.apps.todo.indent','3')
        self.path.write_text(self.path.read_text()+'\n')
        with self.assertRaises(ValueError):plan.apply('set')

    def test_usage_logo_choices_reset_popup_and_next_invocation(self):
        from config_menu import Inventory,Draft
        from config_refresh import effective,after_save
        key='cli.logo_gradient'
        # Isolate reset semantics from the user's shared default preference.
        self.run_config('set',key,'classic','--defaults','--no-refresh')
        self.assertEqual(self.run_config('get',key).stdout,'classic\n')
        self.run_config('set',key,'invalid','--no-refresh',code=1)
        row=Inventory(self.root,self.platform).find(key)
        self.assertEqual(row.constraints['choices'],['classic','installer'])
        before=effective(self.root)
        draft=Draft(Inventory(self.root,self.platform),row).prepare('installer')
        draft.plan.apply('set')
        with patch('config_refresh.refresh',side_effect=AssertionError('logo choice must not publish a theme')):
            self.assertEqual(after_save(self.root,before)['consumers'],[dict(app='cli',status='next invocation')])
        self.assertEqual(self.run_config('get',key,native=True).stdout,'installer\n')
        explanation=json.loads(self.run_config('explain',key,'--json').stdout)
        self.assertEqual(explanation['activation'],'next invocation')
        self.run_config('set',key,'null','--json-value','--no-refresh')
        self.assertEqual(self.run_config('get',key).stdout,'classic\n')

    def test_help_tagline_validation_popup_inheritance_and_literal_shell_value(self):
        from config_menu import Inventory,Draft
        from config_refresh import effective,after_save
        from help_presentation import HelpStyles
        from config_values import validate_value
        key='cli.tagline'
        self.assertEqual(self.run_config('get',key).stdout,'Manage your dotfiles and more...\n')
        defaults=Controls(self.root).defaults
        for invalid in ('line\nline','tab\there','\x1b[31m','\x85','\u2028',42):
            with self.assertRaises(ValueError):validate_value(defaults,parts(direct_owner(key)),invalid)
        literal='  ü dots $(touch MUST_NOT_EXIST); "quoted" \\ text  '
        row=Inventory(self.root,self.platform).find(key)
        self.assertIn('empty hides',row.constraints['syntax'])
        before=effective(self.root)
        Draft(Inventory(self.root,self.platform),row).prepare(literal).plan.apply('set')
        with patch('config_refresh.refresh',side_effect=AssertionError('help preferences must not publish')):
            self.assertEqual(after_save(self.root,before)['consumers'],[dict(app='cli',status='next invocation')])
        self.assertEqual(HelpStyles(self.root).tagline,literal)
        self.assertEqual(self.run_config('get',key,native=True,DOTS_COLOR='always').stdout,literal+'\n')
        explanation=json.loads(self.run_config('explain',key,'--json').stdout)
        self.assertEqual(explanation['activation'],'next invocation')
        script='source "$DOTS/lib/dots/shell/config.bash"; _dots_config_load || exit; printf "%s" "$_DOTS_HELP_TAGLINE"'
        for shell in ('bash','zsh'):
            executable=shutil.which(shell)
            if not executable:continue
            result=subprocess.run([executable,'-c',script],env=self.env,cwd=self.home,capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,literal)
        self.assertFalse((self.home/'MUST_NOT_EXIST').exists())
        self.run_config('set',key,'','--no-refresh')
        self.assertEqual(HelpStyles(self.root).tagline,'')
        self.run_config('set',key,'null','--json-value','--no-refresh')
        self.assertEqual(HelpStyles(self.root).tagline,'Manage your dotfiles and more...')

    def test_help_styles_discovery_consumer_and_next_invocation(self):
        from config_menu import Inventory,Draft
        from config_refresh import effective,after_save
        from help_presentation import HelpStyles
        from style_catalog import HELP,ATTRIBUTES
        from style_config import Styles
        from config_completion import key_candidates,value_candidates
        catalog=set(keys(self.root))
        for role in HELP:
            for field in ('fg','bg',*ATTRIBUTES):
                self.assertIn('colors.apps.cli.help.'+role+'.'+field,catalog)
        self.assertNotIn('colors.help.argument.fg',catalog)
        self.assertEqual([key for key,_ in key_candidates(self.root,'cli.tagline')],['cli.tagline'])
        self.assertIn(('cli.colors.help.argument.fg','cli · help.argument · foreground color'),key_candidates(self.root,'cli.colors.help.argument.fg'))
        self.assertEqual({value for value,_ in value_candidates(self.root,'cli.colors.help.heading.bold')},{'true','false'})
        self.assertIn('cyan',{value for value,_ in value_candidates(self.root,'cli.colors.help.executable.fg')})
        key='cli.colors.help.argument.fg'
        row=Inventory(self.root,self.platform).find(key)
        before=effective(self.root)
        Draft(Inventory(self.root,self.platform),row).prepare('#123456').plan.apply('set')
        with patch('config_refresh.refresh',side_effect=AssertionError('help colors must not publish')):
            self.assertEqual(after_save(self.root,before)['consumers'],[dict(app='cli',status='next invocation')])
        self.assertIn('38;2;18;52;86',HelpStyles(self.root).code('argument'))
        self.assertEqual(self.run_config('get',key,DOTS_COLOR='always',DOTS_ICONS='always').stdout,'#123456\n')
        self.assertEqual(self.run_config('get',key,'--json',native=True,DOTS_COLOR='always').stdout.count('\x1b'),0)
        script='source "$DOTS/lib/dots/shell/config.bash"; _dots_config_load || exit; printf "%s" "${_DOTS_HELP_STYLES[argument]}"'
        result=subprocess.run([shutil.which('bash'),'-c',script],env=self.env,capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(result.stdout,HelpStyles(self.root).code('argument'))
        self.run_config('set','cli.colors.help.heading.bold','false','--no-refresh')
        self.assertFalse(Styles(self.root).style('help.heading',app='cli')['bold'])
        self.run_config('unset',key,'--no-refresh')
        self.assertEqual(self.run_config('get',key).stdout,'green\n')
        from config_refresh import explain
        from config_view import compact_styles
        styles=Styles(self.root,palette={})
        explanation=explain('colors.apps.cli.help.tagline.fg',self.root,_style=styles)['consumers'][0]
        self.assertEqual(explanation['value'],'accent')
        self.assertEqual(explanation['resolved_color'],'foreground')
        self.assertIn('Theme accent unavailable',explanation['fallback'])
        sample=compact_styles({'apps':{'cli':{'help':{'tagline':{'fg':'accent'}}}}},styles)['apps']['cli']['help']['tagline']
        self.assertEqual(sample.text,'fg:foreground')
        self.assertEqual(sample.code,HelpStyles(styles=styles).code('tagline'))

if __name__=='__main__':unittest.main()
