#!/usr/bin/env python3
"""Canonical keys, migration and interactive data in disposable roots."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
import test_profile_config as fixtures
from profile_config import context
from config_cli import ControlPlan,StylePlan
from config_values import Controls
from config_keys import canonical,document
from config_migration import KeyPlan
from config_completion import branches,key_candidates,value_candidates
from style_config import Styles
from files.transactions import Store


class Discovery(unittest.TestCase):
    setUpFixture=fixtures.ProfileConfig.setUp
    run_config=fixtures.ProfileConfig.run_config

    def setUp(self):
        self.setUpFixture()
        shutil.copytree(fixtures.ROOT/'default',self.root/'default')
        shutil.copytree(fixtures.ROOT/'config/tmux',self.root/'config/tmux',
                        ignore=shutil.ignore_patterns('dots-theme.conf','__pycache__'))
        self.environment=patch.dict(os.environ,self.env,clear=True)
        self.environment.start();self.addCleanup(self.environment.stop)
        from config_values import current as controls
        from style_config import current as styles
        controls.cache_clear();styles.cache_clear()
        self.addCleanup(controls.cache_clear);self.addCleanup(styles.cache_clear)

    def test_native_icon_catalog_and_literal_map_keys(self):
        from nvim_catalog import catalog
        from config_menu import Inventory
        defaults = catalog()['icons']
        aliases = ('nvim.icons', 'icons.nvim')
        inventory = Inventory(self.root, self.platform)
        self.assertEqual(inventory.find('icons.nvim.diagnostics.Error').value, defaults['diagnostics']['Error'])
        for key in aliases:
            info = json.loads(self.run_config('explain', key, '--json').stdout)
            self.assertEqual(info['value'], defaults)
            self.assertEqual(info['constraints']['type'], 'object')
        child = 'nvim.icons["diagnostics.Error"]'
        self.run_config('set', child, '!', '--no-refresh', native=True)
        saved = json.loads(self.run_config('get', 'icons.nvim', '--json').stdout)['value']
        self.assertEqual(saved, {**defaults, 'diagnostics.Error': '!'})
        self.run_config('unset', child, '--no-refresh')
        self.assertEqual(json.loads(self.run_config('get', 'icons.nvim', '--json').stdout)['value'], defaults)
        literal = 'icons.nvim["applications"]["apps.with.dots"]'
        self.run_config('set', literal, '!', '--no-refresh')
        self.assertEqual(self.run_config('get', 'nvim.icons.applications["apps.with.dots"]').stdout.strip(), '!')
        self.run_config('get', 'nvim.unrecognized', code=1)

    def test_scalar_get_loads_only_its_owners(self):
        import io
        from contextlib import ExitStack, redirect_stdout
        from config_cli import main
        with ExitStack() as stack:
            for item in ('profile_config.keys', 'profile_config.file_rows', 'style_catalog.known_keys',
                         'config_wttr.Native', 'config_pkgs.Native', 'config_codex.Native'):
                stack.enter_context(patch(item, side_effect=AssertionError('unrelated owner ' + item)))
            for key in ('colors.fzf.ui.cursor.fg', 'icons.git.branch', 'settings.fzf.preview_window',
                        'formatting.cli.label_gap', 'DOTS_COLOR', 'profile.alias'):
                with self.subTest(key=key), redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(main(['get', key, '--profile', self.platform, '--json']), 0)
                    self.assertIn('value', json.loads(output.getvalue()))

    def test_application_and_type_views_keep_one_owner(self):
        for native in (False, True):
            def read(key):
                return json.loads(self.run_config('get', key, '--json', native=native).stdout)['value']
            self.assertIn('settings', read('fzf'))
            for old in ('apps.fzf', 'apps.fzf.colors', 'colors.apps.fzf', 'icons.applications.fzf',
                        'icons.navigation.codex', 'cli.icons.applications.nvim',
                        'colors.cli.icons.applications.nvim.fg', 'settings.bash.identity.colors.bg',
                        'codex.toast', 'settings.codex.vibrate'):
                self.assertIn('retired', self.run_config('get', old, native=native, code=1).stderr)
            values = [read(key) for key in ('fzf.colors', 'colors.fzf')]
            self.assertEqual(values[0], values[1])
            human = self.run_config('get','fzf.colors',native=native).stdout
            self.assertIn('cursor', human)
            self.assertIn('fg+', values[0])
            self.assertIn('fg', values[0]['ui']['cursor'])
            for spelling in ('fzf.colors["fg+"]', 'colors.fzf["fg+"]'):
                self.run_config('set', spelling, 'red:bold', '--no-refresh', native=native)
                self.assertEqual(read('fzf.colors["fg+"]'), 'red:bold')
                self.run_config('unset', spelling, '--no-refresh', native=native)
            for spelling in ('fzf.settings.preview_window', 'settings.fzf.preview_window'):
                self.assertEqual(read(spelling), read('fzf.preview_window'))
            self.assertEqual(read('files'), {})
            self.assertEqual(read('files.list_view'), 'short')

    def test_short_pairs_update_one_store_and_one_typed_listing_leaf(self):
        for app_first, type_first, value in (
                ('bash.colors.bg', 'colors.bash.bg', 'yellow'),
                ('nvim.colors.Normal.fg', 'colors.nvim.normal.fg', 'magenta'),
                ('nvim.icons.diagnostics.Error', 'icons.nvim.diagnostics.Error', '!'),
                ('files.list_view', 'settings.files.list_view', 'verbose')):
            with self.subTest(app_first=app_first):
                before = json.loads(self.run_config('get', app_first, '--json').stdout)['value']
                self.run_config('set', type_first, value, '--no-refresh')
                read = json.loads(self.run_config('get', app_first, '--json', native=True).stdout)
                self.assertEqual(read['value'], value)
                self.assertEqual(read['key'], app_first)
                for route in ('path', 'explain'):
                    a = json.loads(self.run_config(route, app_first, '--json').stdout)
                    b = json.loads(self.run_config(route, type_first, '--json').stdout)
                    self.assertEqual({k: v for k, v in a.items() if k != 'key'},
                                     {k: v for k, v in b.items() if k != 'key'})
                self.run_config('unset', app_first, '--no-refresh', native=True)
                self.assertEqual(json.loads(self.run_config('get', type_first, '--json').stdout)['value'], before)
        report = json.loads(self.run_config('list', 'colors', 'icons', '--json').stdout)
        self.assertEqual(report['schema'], 2)
        self.assertIn('bg', report['config']['colors']['bash'])
        self.assertIn('Normal', report['config']['colors']['nvim'])
        self.assertIn('nvim', report['config']['icon'])
        self.assertIn('Error', report['config']['icons']['nvim']['diagnostics'])
        self.assertNotIn('apps', report['config']['colors'])
        self.assertNotIn('highlights', report['config']['colors']['nvim'])

    def test_popup_aggregate_aliases_and_partial_native_icon_maps(self):
        def read(action, key):
            return json.loads(self.run_config(action, key, '--json').stdout)['value']
        menu = read('get', 'menu.popup')
        for key in ('menu.formatting.popup', 'formatting.menu.popup'):
            for action in ('get', 'explain'):
                self.assertEqual(read(action, key), {field: menu[field] for field in ('position', 'width', 'height', 'border')})
        icons = read('get', 'nvim.icons.diagnostics')
        self.run_config('set', 'icons.nvim.diagnostics.Error', '!', '--no-refresh')
        self.assertEqual(read('get', 'nvim.icons.diagnostics'), {**icons, 'Error': '!'})

    def test_group_edits_use_one_owner_and_reject_cross_owner_writes(self):
        colors = self.path.with_name('config.json')
        for key in ('fzf.colors', 'colors.fzf'):
            change = self.run_config('set', key, '{"border":"red","fg+":"bold:white"}',
                                     '--json-value','--no-refresh','--json')
            self.assertEqual(json.loads(change.stdout)['path'], str(colors))
            original = colors.read_bytes()
            bad = self.run_config('set', key, '{"border":"blue","ui":{"cursor":{"fg":"blue"}}}',
                                  '--json-value','--no-refresh',code=1)
            self.assertIn('edit each field individually', bad.stderr)
            self.assertEqual(colors.read_bytes(), original)
            self.run_config('unset', key, '--no-refresh')
        result = self.run_config('set','settings.fzf.preview_window','down:30%','--dry-run','--json')
        self.assertEqual(json.loads(result.stdout)['items'][0]['key'],'fzf.preview_window')
        result = self.run_config('explain','fzf.colors["fg+"]','--json')
        self.assertEqual(json.loads(result.stdout)['key'],'fzf.colors["fg+"]')

    def test_application_env_file_and_browser_views(self):
        data=json.loads(self.path.read_text())
        data['environment']={'FZF_OPTION':'fixture','FZF_API_KEY':'${SECRET_KEY}','TEAM_PRIVATE_TOKEN':'${SECRET_KEY}'}
        data['files']={'dots':[dict(self.resource)]}
        self.path.write_text(json.dumps(data))
        def read(key):
            return json.loads(self.run_config('get',key,'--json').stdout)['value']
        self.assertEqual(read('fzf.env'),read('env.fzf'))
        self.assertEqual(read('fzf.env.FZF_API_KEY'),'[redacted]')
        self.assertEqual(read('env.TEAM_PRIVATE_TOKEN'),'[redacted]')
        self.run_config('get','team.env','--json',code=1)
        hidden = self.run_config('get','fzf.env.FZF_DEFAULT_OPTS','--json',
                                 FZF_DEFAULT_OPTS='private sentinel',DOTS_ENV_HOOKS='FZF_DEFAULT_OPTS:local:1:set')
        self.assertEqual(json.loads(hidden.stdout)['value'],'[redacted]')
        self.assertNotIn('private sentinel',hidden.stdout + hidden.stderr)
        self.run_config('set','env.fzf.FZF_OPTION','saved')
        self.assertEqual(read('environment.FZF_OPTION'),'saved')
        self.assertEqual(read('app.files'),[self.resource])
        self.assertEqual(read('files.app'),read('app.files'))
        self.assertEqual(read('app.files["dots:app"]'), self.resource)
        self.run_config('unset','app.files',code=1)
        inventory=__import__('config_menu').Inventory(self.root,self.platform)
        self.assertEqual(inventory.find('fzf.settings.preview_window').key, 'apps.fzf.preview_window')
        app_rows=__import__('config_menu').tree_rows(inventory,'fzf.colors')
        self.assertTrue(any(row.key=='fzf.colors.ui.cursor' for row in app_rows))
        self.assertTrue(any(key.startswith('colors.fzf.') for key,_ in key_candidates(self.root,'colors.fzf.')))
        self.assertIn('fzf.settings.preview_window',dict(key_candidates(self.root,'fzf.settings.preview_w')))
        self.assertEqual(list(dict(key_candidates(self.root,'fzf.colors.bord'))), ['fzf.colors.border'])
        self.assertEqual(list(dict(key_candidates(self.root,'colors.fzf.bord'))), ['colors.fzf.border'])

    def test_canonical_control_and_style_roundtrip(self):
        selected=context(self.root)
        plan=ControlPlan(self.root,selected)
        plan.edit('formatting.apps.menu.popup.width','75%');plan.apply('set')
        saved=json.loads(self.path.with_name('config.json').read_text())
        self.assertEqual(saved['menu']['formatting']['popup']['width'],'75%')
        self.assertEqual(Controls(self.root).resolve('apps.menu.popup.width')['value'],'75%')
        plan=StylePlan(self.root,context(self.root),'colors')
        plan.edit('apps.cli.todo.field.alias.value.fg','#112233');plan.apply('set')
        raw=json.loads(self.path.with_name('config.json').read_bytes())
        self.assertEqual(raw['todo']['colors']['field']['alias']['value']['fg'],'#112233')
        self.assertEqual(Styles(self.root).style('todo.field.alias.value',app='cli')['fg'],'#112233')

    def test_migration_comments_values_idempotence_and_undo(self):
        path=self.path.parent/'colors.toml'
        original='# retained comment\n[todo.status.done] # state\nfg = "green" # field\nbold = false\n'
        path.write_text(original)
        data=json.loads(self.path.read_text());data['apps']={'menu':{'popup':{'width':'75%','colors':{'border':'accent'}}}}
        self.path.write_text(json.dumps(data));before=self.path.read_bytes()
        expected=Styles(self.root).style('todo.status.done',app='cli')
        plan=KeyPlan(self.root,context(self.root));result=plan.apply()
        self.assertEqual(Styles(self.root).style('todo.status.done',app='cli'),expected)
        self.assertEqual(Controls(self.root).resolve('apps.menu.popup.width')['value'],'75%')
        for comment in ('retained comment','# state','# field'):self.assertIn(comment,path.read_text())
        self.assertEqual(KeyPlan(self.root,context(self.root)).operations,[])
        store=Store(Path(self.env['XDG_STATE_HOME'])/'dots')
        operations,guards,catalogs=store.inverse(result['id']);store.apply('undo',operations,guards,retain=True,catalogs=catalogs)
        self.assertEqual(path.read_text(),original);self.assertEqual(self.path.read_bytes(),before)

    def test_migration_conflicts_and_stale_input(self):
        path=self.path.parent/'colors.toml'
        path.write_text('[todo.status.done]\nfg="green"\n[apps.todo.status.done]\nfg="red"\n')
        with self.assertRaisesRegex(ValueError,'conflicting'):KeyPlan(self.root,context(self.root))
        path.write_text('[todo.status.done]\nfg="green"\n')
        plan=KeyPlan(self.root,context(self.root));path.write_text('[todo.status.done]\nfg="blue"\n')
        with self.assertRaises(Exception):plan.apply()
        self.assertIn('blue',path.read_text())

    def test_interrupted_key_migration_rolls_back_completed_replacements(self):
        import files.transactions as transactions
        path=self.path.parent/'colors.toml';path.write_text('[todo.status.done]\nfg="green"\n')
        data=json.loads(self.path.read_text());data['apps']={'menu':{'popup':{'width':'75%'}}};self.path.write_text(json.dumps(data))
        before={p:p.read_bytes() for p in (self.path,path)}
        plan=KeyPlan(self.root,context(self.root));rename=transactions.os.rename;interrupted=False
        def interrupt_once(left,right):
            nonlocal interrupted
            if Path(left)==path and not interrupted:
                interrupted=True;raise KeyboardInterrupt('fixture interruption')
            return rename(left,right)
        with patch.object(transactions.os,'rename',side_effect=interrupt_once),self.assertRaises(KeyboardInterrupt):plan.apply()
        self.assertTrue(interrupted)
        self.assertEqual({p:p.read_bytes() for p in before},before)
        self.assertEqual(len(KeyPlan(self.root,context(self.root)).operations),len(plan.operations))

    def test_references_fallback_cycles_and_layer_precedence(self):
        path=self.path.parent/'colors.toml'
        path.write_text('[ui.heading]\nfg="palette.rosewater"\n[apps.todo.field.alias.value]\nfg="colors.daylight.day.fg"\n')
        style=Styles(self.root,palette={'rosewater':'#ffeedd','yellow':'#ffee00'})
        self.assertEqual(style.color('palette.rosewater'),'#ffeedd')
        self.assertEqual(style.color(style.style('todo.field.alias.value',app='cli')['fg']),'#ffee00')
        missing=Styles(self.root,palette={'cyan':'#00ffff'})
        self.assertNotEqual(missing.style('ui.heading',app='cli')['fg'],'palette.rosewater')
        path.write_text('[daylight.day]\nfg="colors.daylight.night.fg"\n[daylight.night]\nfg="colors.daylight.day.fg"\n')
        with self.assertRaisesRegex(ValueError,'cycle'):Styles(self.root)
        path.write_text('[ui.heading]\nfg="colors.missing.fg"\n')
        with self.assertRaisesRegex(ValueError,'unknown global'):Styles(self.root)

    def test_branches_literals_and_typed_values(self):
        keys=['apps.nvim.highlights["@variable.member"].fg','apps.nvim.highlights["@variable.member"].bold','colors.ui.heading.fg']
        self.assertEqual(branches(keys,''),[('apps.',True),('colors.',True)])
        self.assertEqual(branches(keys,'apps.nvim.highlights['),[('apps.nvim.highlights["@variable.member"].',True)])
        root={v for v,_ in key_candidates(self.root,'..')}
        self.assertTrue({'nvim.','colors.','icons.','formatting.'}<=root)
        self.assertNotIn('apps.', root)
        self.assertFalse(any(v.startswith('colors.apps.') for v in root))
        self.assertIn(('true',''),value_candidates(self.root,'tmux.session.multiple'))
        self.assertTrue(any(k=='colors.daylight.day.fg' for k,_ in value_candidates(self.root,'colors.todo.field.alias.value.fg')))

    def test_browser_branch_and_canonical_editor(self):
        from config_menu import Inventory,Draft,tree_rows
        inventory=Inventory(self.root,self.platform,no_refresh=True)
        rows=tree_rows(inventory,'colors.todo.field.alias.value')
        self.assertTrue(any(r.key.endswith('.fg') and r.kind=='color' for r in rows))
        row=inventory.find('colors.menu.popup.border.fg')
        self.assertIsNotNone(row)
        draft=Draft(inventory,row).prepare('accent')
        self.assertIsInstance(draft.plan,ControlPlan)
        self.assertEqual(draft.proposed,'accent')

    def test_open_indicator_browser_and_completion_controls(self):
        from config_menu import Inventory,Draft
        inventory=Inventory(self.root,self.platform,no_refresh=True)
        for key in ('icons.tmux.status.open','icons.tmux.status.working',
                    'icons.tmux.status.waiting','colors.tmux.indicators.open.fg',
                    'colors.tmux.indicators.open.bg','colors.tmux.indicators.open.bold',
                    'tmux.indicators.open.text','formatting.tmux.indicators.open.before',
                    'formatting.tmux.indicators.open.after','formatting.tmux.indicators.open.spacer'):
            with self.subTest(key=key):
                self.assertIsNotNone(inventory.find(key))
                self.assertIn(key,{k for k,_ in key_candidates(self.root,key.rsplit('.',1)[0]+'.')})
        draft=Draft(inventory,inventory.find('colors.tmux.indicators.open.fg')).prepare('accent')
        self.assertEqual(draft.proposed,'accent')
        self.assertEqual(Controls(self.root).resolve('apps.tmux.indicators.open.text')['value'],None)

    def test_plan_and_thinking_browser_and_completion_controls(self):
        from config_menu import Inventory,Draft
        inventory=Inventory(self.root,self.platform,no_refresh=True)
        keys=['tmux.indicators.plan.enabled','colors.tmux.windows.plan_ready.name.fg',
              'colors.tmux.tabs.plan_ready.surround.bold','colors.tmux.session.plan_ready.icon.bg',
              'colors.tmux.indicators.plan_idle.dim']
        for state in ('thinking','plan','plan_idle','plan_ready'):
            keys.extend(('icons.tmux.status.'+state,'tmux.indicators.'+state+'.text',
                         'colors.tmux.indicators.'+state+'.fg',
                         'formatting.tmux.indicators.'+state+'.spacer'))
        for key in keys:
            with self.subTest(key=key):
                self.assertIsNotNone(inventory.find(key))
                self.assertIn(key,{k for k,_ in key_candidates(self.root,key)})
        switch=inventory.find(keys[0])
        self.assertIs(switch.value,True)
        self.assertIs(Draft(inventory,switch).prepare('false').proposed,False)
        self.assertIn(('false',''),value_candidates(self.root,keys[0]))

    def test_indicator_previews_and_literal_controls(self):
        from config_menu import Inventory, Draft, details
        from config_list_styles import tmux_marker_sample
        inventory = Inventory(self.root,self.platform,no_refresh=True)
        for mode in ('copy','prefix','zoom'):
            key = 'tmux.indicators.' + mode + '.enabled'
            row = inventory.find(key)
            self.assertTrue(row.value)
            self.assertIs(Draft(inventory,row).prepare('false').proposed,False)
            self.assertIn(('false',''),value_candidates(self.root, 'settings.' + key))
        for key in ('tmux.indicators.finished.text', *('formatting.tmux.indicators.finished.' + part
                     for part in ('before','after','spacer'))):
            row = inventory.find(key)
            self.assertIsNone(row.value)
            self.assertEqual(Draft(inventory,row).prepare('DONE').proposed,'DONE')
            self.assertIn(key,dict(key_candidates(self.root,key)))
        self.assertIn('spinner example',inventory.find('tmux.agents.spinner').marker_example)
        self.assertIn('magenta',inventory.find('icons.tmux.status.plan_idle').marker_example)
        self.assertIn('inactive',details(inventory.find('tmux.indicators.open.text'),width=120))
        self.assertIn('client',inventory.find('tmux.codex_usage.enabled').description)
        for key in ('tmux.indicators.working.text','icons.tmux.status.working'):
            report = self.run_config('explain',key).stdout
            self.assertIn('Window example',report)
            self.assertIn('spinner example',report)
            self.assertNotIn('spinner example',self.run_config('explain',key,'--json').stdout)
        options = inventory.controls.values['apps']['tmux']
        options['indicators']['open']['icon_mode'] = 'harness'
        sample = tmux_marker_sample(inventory.styles,options,'open')
        self.assertIn('icons.tmux.harness.codex',sample.annotation)
        options['indicators']['working']['text'] = 'DO'
        self.assertEqual(tmux_marker_sample(inventory.styles,options,'thinking').text,'DO')
        options['indicators']['plan']['text'] = ''
        self.assertEqual(tmux_marker_sample(inventory.styles,options,'plan').text,'(empty)')
        options['indicators']['attention']['text'] = 'LOOK'
        self.assertEqual(tmux_marker_sample(inventory.styles,options,'finished').text,'󰄴')
        self.assertEqual(tmux_marker_sample(inventory.styles,options,'plan_ready').text,'󰘥')

    def test_tmux_separator_and_surround_controls(self):
        from config_menu import Inventory, Draft
        inventory = Inventory(self.root, self.platform, no_refresh=True)
        for key, default in (
                ('colors.tmux.ui.separator.fg', 'background'),
                ('colors.tmux.ui.separator.bg', 'darker_background'),
                ('icons.tmux.navigation.separator', ''),
                ('formatting.tmux.session.separator', ''),
                ('formatting.tmux.windows.separator', ''),
                ('formatting.tmux.tabs.separator', ''),
                ('formatting.tmux.agents.separator', '▕▏'),
                ('formatting.tmux.session.alert.before', '▏'),
                ('formatting.tmux.session.alert.after', '▕')):
            with self.subTest(key=key):
                row = inventory.find(key)
                self.assertEqual(row.value, default)
                self.assertIn(key, dict(key_candidates(self.root, key)))
        bg = inventory.find('tmux.colors.ui.separator.bg')
        self.assertEqual(Draft(inventory, bg).prepare('#012345').proposed, '#012345')
        with self.assertRaises(ValueError):
            Draft(inventory, bg).prepare('#[bg=red]')
        for native in (False, True):
            self.assertEqual(self.run_config('get', 'icons.tmux.navigation.separator', native=native).stdout,
                             '\n')
            self.assertEqual(self.run_config('get', 'colors.tmux.ui.separator.bg', native=native).stdout,
                             'darker_background\n')
            details = json.loads(self.run_config('explain', 'tmux.colors.ui.separator.bg', '--json',
                                                 native=native).stdout)['consumers']
            self.assertEqual([(r['app'], r['supported']) for r in details], [('tmux', True)])

    def test_harness_controls_and_presets(self):
        from config_menu import Inventory,Draft,input_value
        from harness_indicators import PRESETS,NUMERAL_STYLES,FORMATS
        inventory=Inventory(self.root,self.platform,no_refresh=True)
        for name,presets in PRESETS.items():
            key='icons.tmux.harness.'+name
            row = inventory.find(key)
            self.assertEqual(row.value,'' if name=='codex' else '')
            self.assertTrue(set(presets+('off',)) <= {v for v,_ in value_candidates(self.root,key)})
            self.assertIn('slice', row.constraints['presets'])
            self.assertIn('only Pi' if name == 'pi' else 'weekly quota remaining', row.constraints['syntax'])
            for spelling in (key, 'tmux.icons.harness.' + name):
                suggestions = dict(value_candidates(self.root, spelling, 'sli'))
                self.assertEqual(suggestions['slice'], 'Pi fallback only' if name == 'pi' else 'Weekly quota remaining')
            with patch('config_menu.select', return_value='slice') as select:
                chosen = input_value(row, row.value, None)
            label = dict(select.call_args.args[1])['slice']
            self.assertIn('󰪡 50% example', label)
            self.assertEqual('Pi fallback only' in label, name == 'pi')
            self.assertEqual(Draft(inventory,row).prepare(chosen).proposed,'slice')
            self.assertEqual(Draft(inventory,row).prepare('off').proposed,'off')
            self.assertIsNotNone(inventory.find('colors.tmux.harness.'+name+'.plan.fg'))
        self.assertNotIn('slice', dict(value_candidates(self.root, 'icons.tmux.status.open', 'sli')))
        for suffix,values in [('digits',NUMERAL_STYLES),('format',FORMATS)]:
            key='tmux.indicators.subagents.'+suffix
            self.assertTrue(set(values) <= {v for v,_ in value_candidates(self.root,key)})
        for key,value in [('tmux.indicators.subagents.format',"crew '*' *"),
                          ('tmux.indicators.subagents.digits','superscript'),
                          ('colors.tmux.indicators.subagents.fg','#abcdef'),
                          ('colors.tmux.indicators.editor.visual.fg','magenta')]:
            self.assertEqual(Draft(inventory,inventory.find(key)).prepare(value).proposed,value)
        for key,value in [('subagents.format','a'*65),('subagents.digits','invalid'),
                          ('finished.seconds','0'),('finished.seconds','61')]:
            with self.assertRaises(ValueError):
                Draft(inventory,inventory.find('tmux.indicators.'+key)).prepare(value)

    def test_slice_listing_is_a_static_example_and_saved_values_are_literal(self):
        from config_view import icon_sample
        key, alias = 'tmux.icons.harness.codex', 'icons.tmux.harness.codex'
        self.run_config('set', alias, 'slice', '--no-refresh')
        self.assertEqual(self.run_config('get', key, DOTS_COLOR='always', DOTS_ICONS='always').stdout, 'slice\n')
        detail = json.loads(self.run_config('explain', alias, '--json', native=True).stdout)['consumers'][0]
        self.assertEqual(detail['value'], 'slice')
        self.assertIn('slice', detail['constraints']['presets'])
        data = json.loads(self.run_config('list', 'tmux', 'icons', '--json').stdout)
        self.assertEqual(data['config']['icons']['harness']['codex'], 'slice')
        self.assertIn('slice · 󰪡 50% example', self.run_config('list', 'tmux', 'icons', '--tree').stdout)
        self.assertNotIn('50% example', self.run_config('list', 'tmux', 'icons').stdout)
        styles = Styles(self.root)
        with patch('subprocess.Popen', side_effect=AssertionError('preview must stay offline')):
            for name in ('codex', 'claude', 'pi'):
                role = 'apps.tmux.harness.' + name
                sample = icon_sample(styles, role, 'slice')
                self.assertIn('󰪡 50% example', sample.text)
                self.assertEqual('Pi fallback only' in sample.text, name == 'pi')
                self.assertEqual(sample.code, icon_sample(styles, role, 'X').code)
                self.assertEqual(icon_sample(styles, role, 'Slice').text, 'Slice')
            for role in ('apps.tmux.status.open', 'apps.tmux.harness.unknown'):
                self.assertEqual(icon_sample(styles, role, 'slice').text, 'slice')
        self.run_config('unset', key, '--no-refresh', native=True)
        self.assertEqual(self.run_config('get', alias).stdout, '\n')

    def test_tmux_numeral_and_indicator_choices(self):
        from config_menu import Inventory, Draft, input_value
        from harness_indicators import NUMERAL_STYLES
        inventory = Inventory(self.root, self.platform, no_refresh=True)
        self.assertEqual(len(NUMERAL_STYLES), 17)
        def choose(key, default, choices, value, preview):
            row = inventory.find(key)
            self.assertEqual(row.value, default)
            self.assertEqual(row.constraints['choices'], list(choices))
            for spelling in (key, 'settings.' + key):
                self.assertEqual({v for v,_ in value_candidates(self.root,spelling)}, set(choices))
            with patch('config_menu.select', side_effect=lambda title, items, ctx: next(
                    v for v, text in items if text.startswith(value+' · ') and preview in text)):
                selected = input_value(row, row.value, None, styles=inventory.styles)
            self.assertEqual(Draft(inventory,row).prepare(selected).proposed,value)
            with self.assertRaises(ValueError):
                Draft(inventory,row).prepare('invalid')
        for component in ('tabs','session','windows','indicators.subagents'):
            key = 'tmux.' + component + '.digits'
            default = 'mono' if component == 'indicators.subagents' else 'decimal'
            choose(key, default, NUMERAL_STYLES, 'roman', '󱂑')
            choose(key, default, NUMERAL_STYLES, 'sans', '𝟣𝟤𝟥𝟦𝟧𝟨𝟩𝟪𝟫𝟢')
        for state, choices, value, preview in (
                ('open', ['thread','harness'], 'thread', ' named ·  unnamed'),
                ('editor', ['modes','edit','harness'], 'modes', '󰰠'),
                ('editor', ['modes','edit','harness'], 'edit', '󰣕'),
                ('question', ['question','harness','suffix'], 'suffix', ''),
                ('plan_ready', ['question','harness'], 'question', '󰘥'),
                ('finished', ['check','harness'], 'check', '󰄴'),
                ('todo_idle', ['check','harness'], 'check', '󰄴'),
                ('waiting', ['wait','harness','suffix'], 'wait', '')):
            choose('tmux.indicators.'+state+'.icon_mode', choices[0], choices, value, preview)
        for role in ('status.unnamed','status.check','status.edit','status.question_suffix','editor.normal','editor.replace'):
            key = 'icons.tmux.' + role
            row = inventory.find(key)
            self.assertIn(key, dict(key_candidates(self.root, key)))
            self.assertEqual(Draft(inventory,row).prepare('X').proposed, 'X')
        for native in (False,True):
            key='tmux.indicators.editor.icon_mode'
            self.run_config('set',key,'edit','--no-refresh',native=native)
            self.assertEqual(self.run_config('get',key,native=native,DOTS_COLOR='always').stdout,'edit\n')
            self.run_config('unset',key,'--no-refresh',native=native)
            self.assertEqual(json.loads(self.run_config('get',key,'--json',native=native).stdout)['value'],'modes')

    def test_window_digits_and_focus_styles(self):
        from config_menu import Inventory,Draft
        from harness_indicators import NUMERAL_STYLES
        inventory = Inventory(self.root,self.platform,no_refresh=True)
        digits = inventory.find('tmux.windows.digits')
        self.assertEqual(digits.value,'decimal')
        self.assertTrue(set(NUMERAL_STYLES) <= {v for v,_ in value_candidates(self.root,'tmux.windows.digits')})
        self.assertEqual(Draft(inventory,digits).prepare('md-numeric-box').proposed,'md-numeric-box')
        with self.assertRaises(ValueError):
            Draft(inventory,digits).prepare('invalid')
        for focus,fg,bg,bold in (('active','light_foreground','selection',True),
                                 ('inactive','dark_foreground','dark_background',False)):
            self.assertEqual(inventory.find('colors.tmux.indicators.open.'+focus+'.fg').value,fg)
            for kind,color in (('project','hint'),('directory','blue')):
                role = 'colors.tmux.windows.'+kind+'.'+focus
                for field,expected in (('fg',color if focus=='active' else 'muted'),('bg',bg),('bold',bold)):
                    key = role+'.'+field
                    self.assertEqual(inventory.find(key).value,expected)
                    self.assertIn(key,{k for k,_ in key_candidates(self.root,key)})
        for native in (False,True):
            key = 'tmux.windows.digits'
            info = json.loads(self.run_config('explain',key,'--json',native=native).stdout)
            self.assertEqual(info['constraints']['choices'],list(NUMERAL_STYLES))
            self.run_config('set',key,'subscript','--no-refresh','--profile',self.platform,native=native)
            self.assertEqual(self.run_config('get',key,native=native).stdout,'subscript\n')
            self.run_config('unset',key,'--no-refresh','--profile',self.platform,native=native)
            self.assertEqual(self.run_config('get',key,native=native).stdout,'decimal\n')

    def test_window_order_and_parent_style(self):
        from config_menu import Inventory,Draft
        inventory = Inventory(self.root,self.platform,no_refresh=True)
        key = 'tmux.windows.order'
        order = inventory.find(key)
        self.assertEqual(order.value,'hierarchy')
        self.assertIn(key,{k for k,_ in key_candidates(self.root,key)})
        self.assertEqual({v for v,_ in value_candidates(self.root,key)},{'hierarchy','manual'})
        self.assertEqual(Draft(inventory,order).prepare('manual').proposed,'manual')
        with self.assertRaises(ValueError):
            Draft(inventory,order).prepare('alphabetical')
        parent = 'colors.tmux.windows.project.parent.'
        for field,expected in (('fg','palette.sky'),('bg','lighter_background'),('bold',False)):
            self.assertEqual(inventory.find(parent+field).value,expected)
            self.assertIn(parent+field,{k for k,_ in key_candidates(self.root,parent+field)})
        self.assertEqual(Draft(inventory,inventory.find(parent+'fg')).prepare('#123456').proposed,'#123456')
        self.assertIsNone(inventory.find('colors.tmux.windows.directory.parent.fg'))
        self.assertEqual(inventory.find('colors.tmux.git.child.name.fg').value,'palette.sapphire')
        self.assertEqual(inventory.find('colors.tmux.windows.inactive.number.fg').value,'dark_foreground')
        for native in (False,True):
            info = json.loads(self.run_config('explain',key,'--json',native=native).stdout)
            self.assertEqual(info['constraints']['choices'],['hierarchy','manual'])
            self.run_config('set',key,'manual','--no-refresh',native=native)
            self.assertEqual(self.run_config('get',key,native=native).stdout,'manual\n')
            self.run_config('unset',key,'--no-refresh',native=native)
            self.assertEqual(self.run_config('get',key,native=native).stdout,'hierarchy\n')

    def test_tmux_compiler_literal_controls(self):
        from tmux_controls import compile_options
        data=json.loads(self.path.read_text());data['apps']={'tmux':{'indicators':{'prefix':{'text':'#(touch /tmp/escape)'}}}}
        self.path.write_text(json.dumps(data))
        source=(self.root/'config/tmux/tmux.conf').read_text()
        options=compile_options(self.root,context(self.root),source)
        self.assertIn('##(touch /tmp/escape)',options.values())
        self.assertNotIn('session-status.py',options['status-left'])
        self.assertIn('@dots-config-clock',options)
        self.assertIn('@dots-marker-working',options)

    @unittest.skipUnless(shutil.which('tmux'),'tmux unavailable')
    def test_generated_tmux_literals_styles_and_clock(self):
        from tmux_controls import fragment
        socket=str(self.home/'component.sock')
        def tmux(*args):
            result=subprocess.run(['tmux','-S',socket,*args],env=self.env,capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            return result.stdout.strip()
        tmux('-f','/dev/null','new-session','-d','-s','fixture','sleep 60')
        self.addCleanup(lambda:subprocess.run(['tmux','-S',socket,'kill-server'],env=self.env,capture_output=True))
        value='P,}#(touch '+str(self.home/'escaped')+')#{session_name}'
        data=json.loads(self.path.read_text())
        data['apps']={'tmux':{'indicators':{'zoom':{'text':value}},'clock':{'icon_mode':'fixed'},
                              'session':{'repository_icon':False}}}
        data['formatting']={'apps':{'tmux':{'clock':{'format':'%H:%M'},'indicators':{'zoom':{'before':'<','after':'>','spacer':'!'}}}}}
        self.path.write_text(json.dumps(data))
        (self.path.parent/'colors.toml').write_text('[apps.tmux.indicators.zoom]\nfg="#112233"\n[apps.tmux.indicators.zoom.surround]\nfg="#445566"\n[apps.tmux.git]\nbg="#123456"\n')
        (self.path.parent/'icons.toml').write_text('[apps.tmux.session]\ndefault="BADGE"\n')
        source=(self.root/'config/tmux/tmux.conf').read_text()
        generated=self.home/'components.conf';generated.write_text(fragment(self.root,context(self.root),source))
        tmux('source-file',str(generated))
        self.assertEqual(tmux('display-message','-p','#{E:@dots-session-icon}'),'BADGE')
        self.assertEqual(tmux('show-option','-gqv','@dots-remote-icon'),'')
        tmux('split-window','-d','sleep 60');tmux('resize-pane','-Z')
        text=tmux('display-message','-p','#{E:status-right}')
        self.assertIn('#[fg=#112233]',text)
        self.assertIn('#[fg=#445566]',text)
        self.assertIn('P,}##(touch',text)
        self.assertIn('##{session_name}',text)
        self.assertFalse((self.home/'escaped').exists())
        clock=tmux('display-message','-p','#{E:@dots-config-clock}')
        self.assertRegex(clock,r'\d{2}:\d{2}')
        tmux('set-option','-g','@dots-gitmux','BRANCH')
        tmux('set-option','-g','@dots-gitmux-width','48')
        git=tmux('display-message','-p','#{E:@dots-gitmux-segment}')
        self.assertIn('#[bg=#123456]#[push-default]',git)
        self.assertIn('BRANCH',git)

    def test_multisession_widths_and_battery_spans(self):
        import importlib.util
        sys.path.insert(0,str(self.root/'config/tmux'));self.addCleanup(sys.path.remove,str(self.root/'config/tmux'))
        def module(name):
            spec=importlib.util.spec_from_file_location(name,self.root/'config/tmux'/(name+'.py'))
            mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
        sessions=module('session-status');battery=module('battery-status');tabs=module('termux-status')
        from status_styles import cells,literal
        self.assertEqual(cells(literal('#[bold]')),7)
        rows=[('$'+str(i),'session-'+str(i),'project-'+str(i),str(i),'',json.dumps({'projects':[],'repository':{}})) for i in range(1,12)]
        for width in (1,6,40,80,120):
            out=sessions.render(rows,'$7',width,{'options':{'session':{}}})
            self.assertLessEqual(cells(out),width)
            self.assertIn('7' if width>1 else '$',out)
        metadata={'auto':True,'projects':['/a','/b'],'repository':{'host':'github'}}
        multi=('$0','multi-123','multi','7','',json.dumps(metadata))
        single=('$1','multi-456','multi','','',json.dumps(dict(metadata,projects=['/multi'])))
        prefs={'options':{'session':{}},'icons':{'hosts.github':'HOST'}}
        self.assertEqual(sessions.render([multi,single],'$0',120,prefs),'')
        self.assertNotIn('HOST',sessions.render([multi,single],'$1',120,prefs))
        prefs['icons']['session.default']='BADGE'
        self.assertIn('BADGE',sessions.render([multi,single],'$1',120,prefs))
        self.assertNotIn('multi-123',sessions.render([multi,single],'$1',120,prefs))
        unknown=('$2','manual','manual','','',json.dumps({'repository':{'host':'github'}}))
        self.assertNotIn('HOST',sessions.render([unknown],'$2',120,prefs))
        self.assertIn('manual',sessions.render([unknown],'$2',120,prefs))
        prefs={'colors':{'battery.low':{'fg':'#112233'},'battery.low.icon':{'fg':'#445566'},'battery.low.text':{'fg':'#778899'}},'icons':{'battery.low':'L'}}
        text=battery.render('\x1b[33mX 20%\x1b[0m',('red','yellow','green','brightblack'),True,prefs)
        self.assertIn('#[fg=#445566]L',text);self.assertIn('#[fg=#778899]20%',text)
        snapshot=dict(count=12,sessions=[dict(pid=i,tty='pts/'+str(i)) for i in range(1,13)])
        prefs={'formatting':{'tabs':{'separator':' | ','before':'#[','after':']'}}}
        for width in (6,12,40,80,120):
            for orphan in (0,1):
                text=tabs.render_attention_tabs(snapshot,'pts/7',('black','white','blue','white'),width,'white','black',{},orphan,'red','black',prefs)
                self.assertLessEqual(cells(text),width)
        tool=self.home/'repos/battery/battery';tool.parent.mkdir(parents=True);tool.write_text('fixture')
        prefs={'options':{'battery':{'critical':10,'low':25,'charging_style':True}},'icons':{'battery.charging':'C'}}
        with patch.object(battery,'command',return_value='\x1b[32mX 80%\x1b[0m CHARGING') as run:
            output=battery.acquire(prefs['options']['battery'])
            text=battery.render(output,('red','yellow','green','brightblack'),True,prefs)
            self.assertEqual(re.sub(r'#\[[^]]*\]', '', text), '▏C 80%  ')
            self.assertEqual(run.call_args.args[0][-4:],['--critical','10','--low','25'])
        self.assertIn('?%',battery.render('',('red','yellow','green','brightblack'),True,{}))

    def test_weather_shared_colors_preserve_explicit_native_overrides(self):
        from wttr.styling import detail_color
        (self.path.parent/'colors.toml').write_text('[daylight.sunrise]\nfg="#123456"\n')
        prefs=Styles(self.root)
        with patch('style_config.current',return_value=prefs):
            self.assertEqual(detail_color('sunrise',{'icon_colors':{}}),'#123456')
            self.assertEqual(detail_color('sunrise',{'icon_colors':{'sunrise':'yellow'}}),'yellow')


if __name__=='__main__':unittest.main()
