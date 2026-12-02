#!/usr/bin/env python3
"""Existing-key Config fallbacks and repeatable categories in owned roots."""
import copy
import io
import json
import os
import re
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_config_alignment as fixtures
import test_profile_config as profile_fixtures
from config_fallbacks import Fallbacks,fzf_values,fzf_sample
from config_view import listing,Glyph
from profile_config import context
from style_config import Styles
from files.catalog import Presentation
from resources import cells


class ConfigList(unittest.TestCase):
    setUp=fixtures.Alignment.setUp
    cli=profile_fixtures.ProfileConfig.run_config

    def publication(self):
        state=self.home/'state/dots';generation=state/'themes/generations/g.test'
        generation.mkdir(parents=True);(generation/'id').write_text('fixture\n')
        (state/'current').mkdir();(state/'current/theme').symlink_to(generation)
        (generation/'fzf.sh').write_text('export _FZF_COLORS_="fg+:strip:#123456:bold,bg:-1,fg:regular,preview-label:red,preview-label:blue,madeup:green"\n')
        return generation

    def list_type_palette(self):
        # Distinct RGB colors let the tests identify each semantic role in the rendered text.
        roles = ('color7', 'green', 'blue', 'orange', 'yellow', 'foreground', 'muted', 'magenta',
                 'accent', 'red', 'label', 'cli_accent')
        colors = {role: f'#0102{index:02x}' for index, role in enumerate(roles, 1)}
        self.path.with_name('config.json').write_text(json.dumps({'schema': 2, 'colors': {
            'ui': {'label': {'fg': colors['label']}, 'accent': {'fg': colors['cli_accent']}}}}))
        (self.publication()/'palette.json').write_text(json.dumps({'colors': colors}))
        return {role: re.compile(rf'\x1b\[(?:0;)?38;2;1;2;{index}m([^\x1b]+)\x1b\[0m')
                for index, role in enumerate(roles, 1)}

    def test_only_existing_keys_receive_fallbacks_no_inventory_or_execution(self):
        self.publication()
        config={'apps':{'fzf':{'colors':{'fg+':None,'bg':None,'fg':None,'preview-label':None,'nth':None}}},
                'formatting':{'apps':{'tmux':{'main_row':None,'termux_row':None}}}}
        original=copy.deepcopy(config);styles=Styles(self.root)
        with patch('subprocess.run',side_effect=AssertionError('no execution')),patch('files.catalog.Catalog.records',side_effect=AssertionError('no inventory')):
            result=Fallbacks(styles,config).tree(config)
        self.assertEqual(config,original)
        def keys(value,path=()):
            return [p for key,item in value.items() for p in (keys(item,(*path,key)) if isinstance(item,dict) else [(*path,key)])]
        self.assertEqual(keys(result),keys(original))
        colors=result['apps']['fzf']['colors']
        self.assertEqual(colors['fg+'].text,'fg:#123456,bold,strip')
        self.assertIn('38;2;18;52;86',colors['fg+'].code)
        self.assertIn('default/themed/fzf.sh.tpl',colors['fg+'].annotation)
        self.assertEqual(colors['bg'].text,'bg:default')
        self.assertEqual(colors['fg'].text,'regular')
        self.assertEqual(colors['preview-label'].text,'fg:blue')
        self.assertEqual(colors['nth'].text,'inherited')
        self.assertNotIn('madeup',colors)
        self.assertEqual(result['formatting']['apps']['tmux']['main_row'].text,'1' if self.platform=='termux' else '0')

    def test_override_scope_runtime_owners_and_literal_safety(self):
        generation=self.publication();styles=Styles(self.root)
        config={'apps':{'fzf':{'colors':{'fg+':'red:underline'}}}}
        reader=Fallbacks(styles,config)
        with patch.object(reader,'fzf',side_effect=AssertionError('override does not need publication')):
            value=reader.tree(config)['apps']['fzf']['colors']['fg+']
        self.assertEqual(value.text,'fg:red,underline');self.assertEqual(value.annotation,'')
        inactive='windows' if self.platform!='windows' else 'linux'
        for selected in (Styles(self.root,context(self.root,inactive)),Styles(self.root,defaults=True)):
            scoped=Fallbacks(selected,{})
            value=scoped.leaf(('apps','fzf','colors','fg+'),None)
            self.assertEqual(value.text,'inherited');self.assertIsNone(value.value)
            with patch('config_fallbacks.read_data',side_effect=AssertionError('no other-scope provider inspection')):
                value=scoped.leaf(('apps','tmux','battery','critical'),None)
                self.assertEqual(value.text,'inherited')
                self.assertIn('not inspected',value.annotation)
        value=reader.leaf(('apps','nvim','options','number'),None)
        self.assertEqual(value.text,'runtime value');self.assertIn('dots_config.lua',value.annotation)
        marker=reader.leaf(('apps','tmux','indicators','working','text'),None)
        self.assertEqual(marker.text,styles.icon('status.working',app='tmux'))
        (generation/'fzf.sh').write_text('export _FZF_COLORS_="fg:$(touch NEVER)"\n')
        self.assertEqual(fzf_values((generation/'fzf.sh').read_text()),{})
        self.assertFalse((self.root/'NEVER').exists())

    def test_tmux_activity_icons_are_discoverable_without_saved_overrides(self):
        run=lambda *args,**kwargs:profile_fixtures.ProfileConfig.run_config(self,*args,**kwargs)
        raw=json.loads(run('list','icons','--json').stdout)
        original=copy.deepcopy(raw)
        status_icons=raw['config']['icons']['apps']['tmux']['status']
        self.assertEqual(status_icons, {'open':'', 'question':''})
        from config_view import icon_tree
        styles=Styles(self.root)
        for width in (40,80,120):
            ui=Presentation(io.StringIO(),terminal=True);ui.width=width;ui.color=False
            listing(ui,raw)
            plain=re.sub(r'\x1b\[[0-9;]*m','',ui.stream.getvalue())
            for indicator in ('open', 'question', 'working', 'waiting'):
                self.assertIn(indicator, plain)
            self.assertIn('inheritedfromicons.status.working',''.join(plain.replace('│', '').split()))
            self.assertTrue(all(cells(line)<=width for line in plain.splitlines()),plain)
        self.assertEqual(raw,original)
        icons=icon_tree({'open':'','working':'','waiting':''},styles,('apps','tmux','status'))
        self.assertIn('colors.apps.tmux.indicators.open.fg',icons['open'].annotation)
        self.assertIn('inherited from icons.status.waiting',icons['waiting'].annotation)
        for native in (False,True):
            for state,glyph in (('open',''),('question',''),('working',''),('waiting','')):
                key='icons.apps.tmux.status.'+state
                self.assertEqual(run('get',key,native=native).stdout.strip(),glyph)
                explained=json.loads(run('explain',key,'--json',native=native).stdout)
                self.assertTrue(any(c['app']=='tmux' and c['supported'] for c in explained['consumers']))
            run('set','icons.apps.tmux.status.open','O','--json',native=native)
            self.assertEqual(run('get','icons.apps.tmux.status.open',native=native).stdout.strip(),'O')
            run('unset','icons.apps.tmux.status.open','--json',native=native)
            self.assertEqual(run('get','icons.apps.tmux.status.open',native=native).stdout.strip(),'')
        self.assertEqual(json.loads(run('list','icons','--json').stdout),original)

    def test_categories_json_errors_and_frontend_completion(self):
        run=lambda *args,**kwargs:profile_fixtures.ProfileConfig.run_config(self,*args,**kwargs)
        for native in (False,True):
            result=json.loads(run('list','colors','--profile',self.platform,'icons','colors','formatting','--json',native=native).stdout)
            self.assertEqual(list(result['config']),['colors','icons','formatting'])
            self.assertNotIn('observed',result)
            self.assertNotIn('categories',json.loads(run('list','all','icons','--json',native=native).stdout))
            self.assertIn('unknown configuration category',run('list','unknown',native=native,code=2).stderr)
            run('get','DOTS_COLOR','unexpected','--json',native=native,code=2)
            run('list','--sources',native=native,code=2)
        for words in (['config','list',''],['config','list','colors','']):
            outputs=[]
            for shell in ('bash','zsh','fish','native'):
                command=([sys.executable,'-B',str(self.root/'lib/dots/cli.py'),'__complete',*words] if shell=='native' else
                         [str(self.root/'bin/dots'),'__complete',shell,str(len(words)),'--','dots',*words])
                p=subprocess.run(command,env=self.env,text=True,capture_output=True,timeout=30)
                self.assertEqual(p.returncode,0,p.stderr)
                candidates=[line.split('\t')[1] for line in p.stdout.splitlines()]
                for name in ('icons','colors','formatting','apps','files'):self.assertIn(name,candidates)
                outputs.append(candidates)
            self.assertTrue(all(rows==outputs[0] for rows in outputs))

    def test_app_and_type_filters_resolve_the_selected_profile(self):
        preferences = self.path.with_name('config.json')
        preferences.write_text(json.dumps({'schema': 2, 'apps': {
            'tmux': {'icon': 'T', 'colors': {'fg': 'cyan'}, 'icons': {'status': {'open': 'O'}}}
        }}))
        before = preferences.read_bytes()
        for native in (False, True):
            def report(*args):
                raw = self.cli('list', *args, '--json', native=native).stdout
                self.assertNotIn('\x1b', raw)
                return json.loads(raw)

            whole = report('tmux')
            self.assertEqual(whole['app'], 'tmux')
            self.assertEqual(whole['config'], report('all', '--app', 'tmux')['config'])
            self.assertIn('formatting', whole['config'])
            both = report('tmux', 'colors', 'icon', '--profile', self.platform, 'icons')
            self.assertEqual(both['categories'], ['colors', 'icons'])
            self.assertEqual(list(both['config']), ['colors', 'icon', 'icons'])
            self.assertEqual(both, report('color', '--app', 'tmux', 'icons'))
            for kind in both['config']:
                self.assertEqual(both['config'][kind], whole['config'][kind])
            self.assertEqual(both['config']['colors']['fg'], 'cyan')
            self.assertEqual(both['config']['icon'], 'T')
            self.assertEqual(both['config']['icons']['status']['open'], 'O')
            self.assertNotIn('applications', both['config']['icons'])
            defaults = report('--app=tmux', 'icons', '--defaults')
            self.assertEqual(defaults['profile'], 'defaults')
            self.assertNotEqual(defaults['config']['icon'], 'T')
        self.assertEqual(preferences.read_bytes(), before)
        self.assertFalse((self.home / 'state').exists())

    def test_app_filter_file_environment_and_reserved_category_names(self):
        profile = json.loads(self.path.read_text())
        profile.update(environment={'FZF_API_KEY': '${SECRET_KEY}'}, files={'dots': [self.resource]})
        self.path.write_text(json.dumps(profile))
        def config(*args):
            return json.loads(self.cli('list', *args, '--json').stdout)['config']

        self.assertEqual(config('app', 'files'), {'files': [self.resource]})
        self.assertEqual(config('app', 'colors'), {})
        self.assertEqual(config('fzf', 'env')['env']['FZF_API_KEY'], '[redacted]')
        self.assertIn('fg+', config('fzf', 'colors')['colors'])
        self.assertIn('files', config('files'))
        self.assertIn('list_view', config('--app', 'files', 'settings')['settings'])
        self.assertEqual(set(config('--app', 'all', 'icon')), {'icon'})
        self.cli('list', 'tmux', 'bogus', '--json', code=2)
        self.cli('list', 'tmux', '--app', 'fzf', '--json', code=2)
        self.cli('list', '--app', 'not-a-known-app', '--json', code=2)
        self.cli('get', 'DOTS_COLOR', '--app', 'tmux', code=2)
        self.cli('explain', 'icons.status.open', '--app', 'not-a-consumer', code=2)

    def test_app_report_shows_only_matching_types_at_terminal_width(self):
        result = json.loads(self.cli('list', 'tmux', 'colors', 'icons', '--json').stdout)
        original = copy.deepcopy(result)
        for width in (40, 80, 120):
            ui = Presentation(io.StringIO(), terminal=True)
            ui.width = width
            listing(ui, result, view='classic')
            plain = re.sub(r'\x1b\[[0-9;]*m', '', ui.stream.getvalue())
            self.assertIn('tmux', plain)
            self.assertIn('‒ colors', plain)
            self.assertIn('‒ icons', plain)
            self.assertNotIn('‒ formatting', plain)
            self.assertTrue(all(cells(line) <= width for line in plain.splitlines()))
        self.assertEqual(result, original)

    def test_profile_name_and_parenthesized_alias_across_scopes_and_layouts(self):
        self.path.with_name('config.json').write_text(json.dumps({'schema': 2, 'colors': {'ui': {
            'accent': {'fg': '#c05bd8', 'bg': '#563a21', 'underline': True},
            'label': {'fg': '#385fad'}}}}))
        active_alias = 'Desktop_profile_alias_long_enough_to_wrap_in_a_narrow_terminal'
        other = 'windows' if self.platform != 'windows' else 'linux'
        unaliased = next(name for name in ('linux', 'termux', 'wsl') if name not in (other, self.platform))
        for path, alias in ((self.path, active_alias), (self.root/'profiles'/other/'profile.json', 'OtherDesk')):
            profile = json.loads(path.read_text())
            profile['alias'] = alias
            path.write_text(json.dumps(profile))

        accent = '38;2;192;91;216'
        label = '38;2;56;95;173'
        spans = re.compile(r'\x1b\[([0-9;]+)m([^\x1b]+)\x1b\[0m')
        cases = (
            (('profile',), (), self.platform, active_alias, 40),
            (('profile',), (), self.platform, active_alias, 120),
            (('profile',), ('--defaults',), 'defaults', '', 80),
            (('tmux', 'profile'), (), self.platform, active_alias, 40),
            (('tmux', 'profile'), ('--profile', other), other, 'OtherDesk', 80),
            (('tmux', 'profile'), ('--profile', unaliased), unaliased, '', 80),
            (('tmux', 'profile'), ('--defaults',), 'defaults', '', 80),
        )
        for filters, scope, name, alias, width in cases:
            for view in ('--classic', '--tree'):
                with self.subTest(filters=filters, scope=scope, view=view, width=width):
                    output = self.cli('list', *filters, *scope, view, native=view=='--tree', COLUMNS=str(width)).stdout
                    lines = fixtures.ANSI.sub('', output).splitlines()
                    start = next(i for i, line in enumerate(lines) if re.match(r'^[ │]*Profile\s', line))
                    end = next(i for i, line in enumerate(lines) if i > start and re.match(r'^[ │]*(?:Source|‒)\s', line))
                    self.assertTrue(all(cells(line) <= width for line in lines))
                    expected = name + (' (' + alias + ')' if alias else '')
                    if width >= 80 or not alias:
                        self.assertRegex(lines[start], r'Profile +' + re.escape(expected) + r'[ │]*$')

                    painted = spans.findall('\n'.join(output.splitlines()[start:end]))
                    name_codes = [code.removeprefix('0;') for code, part in painted if part.strip() == name]
                    if view == '--classic' and filters == ('profile',):
                        self.assertIn('1;' + label, name_codes)
                    else:
                        self.assertTrue(any(code in ('1', '1;39') for code in name_codes), name_codes)
                    alias_parts = [(code.removeprefix('0;'), part) for code, part in painted if accent in code]
                    self.assertEqual(''.join(part for _, part in alias_parts), '(' + alias + ')' if alias else '')
                    self.assertTrue(all(code == '1;' + accent for code, _ in alias_parts), alias_parts)
                    if alias == active_alias and width == 40:
                        self.assertGreater(len(alias_parts), 1)

        raw = self.cli('list', 'tmux', 'profile', '--profile', other, '--json').stdout
        self.assertEqual(json.loads(raw)['config'], {})
        self.assertNotIn('OtherDesk', raw)
        plain_tree = self.cli('list', 'tmux', 'profile', '--profile', other, '--tree',
                              DOTS_COLOR='never', DOTS_ICONS='never', COLUMNS='80').stdout
        self.assertNotIn('\x1b', plain_tree)
        self.assertRegex(plain_tree, r'Profile +' + re.escape(other + ' (OtherDesk)'))
        redirected = self.cli('list', 'tmux', 'profile', '--profile', other,
                              DOTS_COLOR='never', DOTS_ICONS='never').stdout
        self.assertNotIn('OtherDesk', redirected)
        redirected = self.cli('list', 'tmux', 'icons', DOTS_COLOR='never', DOTS_ICONS='never').stdout
        self.assertIn('tmux', redirected)
        self.assertIn('codex', redirected)
        self.assertNotIn('\x1b', redirected)

    def test_list_view_precedence_and_data_through_both_frontends(self):
        args = ['list', '--app', 'all', 'icons']
        key = 'apps.config.list_view'
        raw = self.cli(*args, '--json').stdout
        saved = json.loads(self.cli('set', key, 'classic', '--json').stdout)
        self.assertIn({'app': 'config', 'status': 'next invocation'}, saved['refresh']['consumers'])
        for native in (False, True):
            def output(*flags, **env):
                return self.cli(*args, *flags, native=native, **env).stdout
            self.assertIn('‒ icon', output())
            self.assertIn('┌', output('--tree'))
            self.assertIn('┌', output('--defaults'))
            self.assertEqual(output('--view=classic'), output('--classic'))
            self.assertEqual(output('--view', 'tree'), output('--tree'))
            for flag in ('--tree', '--classic'):
                self.assertEqual(output(flag, '--json'), raw)
            self.cli('get', key, '--tree', native=native, code=2)
            self.cli(*args, '--tree', '--classic', native=native, code=2)
        self.cli('unset', key, '--no-refresh')
        self.assertIn('┌', self.cli(*args).stdout)
        plain = dict(DOTS_COLOR='never', DOTS_ICONS='never')
        directed = self.cli(*args, '--tree', **plain).stdout
        self.assertIn('└', directed)
        self.assertNotIn('\x1b', directed)
        self.assertEqual(self.cli(*args, **plain).stdout, self.cli(*args, '--classic', **plain).stdout)

    def test_config_app_keeps_its_existing_file_group(self):
        data = json.loads(self.path.read_text())
        mapping = dict(self.resource, app='config')
        data['files'] = {'dots': [mapping]}
        self.path.write_text(json.dumps(data))
        for key in ('apps.config', 'config'):
            value = json.loads(self.cli('get', key, '--json').stdout)['value']
            self.assertEqual(value['files'], [mapping])
            self.assertEqual(value['list_view'], 'tree')

    def test_mapping_arrows_and_variable_references_in_list_views(self):
        mapping = dict(id='demo', app='tmux', category='config', strategy='link',
                       source='${DOTS}/config/app', target='${APP_CONFIG:nvim}/literal→suffix')
        value = 'before/$HOME/${HOME}/$HOME/→/after'
        profile = json.loads(self.path.read_text())
        profile.update(files=[mapping], environment={'TMUX_DEMO': value})
        self.path.write_text(json.dumps(profile))
        self.path.with_name('config.json').write_text(json.dumps({'schema': 2, 'colors': {'ui': {
            'accent': {'fg': '#123456', 'bold': True}, 'muted': {'fg': '#abcdef', 'bg': '#445566'}}}}))
        (self.publication()/'palette.json').write_text(json.dumps({'colors': {'blue': '#334455'}}))
        accent = re.compile(r'\x1b\[(?:0;)?38;2;18;52;86m([^\x1b]+)\x1b\[0m')
        muted = re.compile(r'\x1b\[(?:0;)?38;2;171;205;239m([^\x1b]+)\x1b\[0m')
        path_color = re.compile(r'\x1b\[(?:0;)?38;2;51;68;85m([^\x1b]+)\x1b\[0m')

        for filters in (('files',), ('tmux', 'files'), ('tmux', 'env')):
            files = 'files' in filters
            expected = '${DOTS}${APP_CONFIG:nvim}' if files else '$HOME${HOME}$HOME'
            raw = self.cli('list', *filters, '--json').stdout
            config = json.loads(raw)['config']
            if files:
                self.assertEqual(config['files'], [mapping])
            else:
                self.assertEqual(config['env']['TMUX_DEMO'], value)
            for view in ('--classic', '--tree'):
                self.assertEqual(self.cli('list', *filters, view, '--json').stdout, raw)
                for width, native in ((40, False), (120, True)):
                    with self.subTest(filters=filters, view=view, width=width):
                        output = self.cli('list', *filters, view, native=native, COLUMNS=str(width)).stdout
                        plain = fixtures.ANSI.sub('', output)
                        row = output.split(mapping['id'] if files else 'TMUX_DEMO', 1)[1]
                        self.assertEqual(''.join(accent.findall(row)), expected)
                        self.assertEqual(muted.findall(row), ['→'] if files else [])
                        if files:
                            self.assertEqual(''.join(path_color.findall(row)).replace(' ', ''),
                                             '/config/app/literal→suffix')
                        self.assertEqual(plain.count('→'), 2 if files else 1)
                        self.assertTrue(all(cells(line) <= width for line in plain.splitlines()))
                        if width == 120:
                            literal = mapping['source'] + ' → ' + mapping['target'] if files else value
                            self.assertIn(literal, plain)
            redirected = self.cli('list', *filters, DOTS_COLOR='never', COLUMNS='120').stdout
            self.assertNotIn('\x1b', redirected)
            self.assertIn(mapping['target'] if files else value, redirected)
        self.assertEqual(self.cli('get', 'environment.TMUX_DEMO').stdout, value + '\n')

    def test_list_values_preserve_literals_and_sample_colors_around_references(self):
        values = {'argv': ['run', '${HOME}/work'], 'enabled': True, 'count': 2,
                  'sample': Glyph('prefix/$HOME/suffix', '0;38;5;141', '')}
        report = dict(profile=self.platform, path=str(self.path), categories=['settings'],
                      config={'settings': values})
        (self.publication()/'palette.json').write_text(json.dumps({'colors': {'accent': '#123456'}}))
        for view in ('classic', 'tree'):
            ui = Presentation(io.StringIO(), terminal=True)
            ui.width = 120
            listing(ui, report, view=view)
            output = ui.stream.getvalue()
            plain = fixtures.ANSI.sub('', output)
            self.assertIn('["run", "${HOME}/work"]', plain)
            self.assertRegex(plain, r'enabled +yes')
            self.assertRegex(plain, r'count +2')
            self.assertIn('prefix/$HOME/suffix', plain)
            rows = output.split('argv', 1)[1]
            accent = re.findall(r'\x1b\[(?:0;)?38;2;18;52;86m([^\x1b]+)\x1b\[0m', rows)
            self.assertEqual(accent, ['${HOME}', '$HOME'])
            base = re.findall(r'\x1b\[0;38;5;141m([^\x1b]+)\x1b\[0m', output)
            self.assertEqual(base, ['prefix/', '/suffix'])

    def test_value_type_colors_and_nested_json_preserve_literal_spelling(self):
        colors = self.list_type_palette()
        fields = {'enabled': (False, 'color7', 'no'), 'count': (42, 'yellow', '42'),
                  'ratio': (2.5, 'orange', '2.5'), 'message': ('hello', 'green', 'hello'),
                  'literal': ('42', 'green', '42'), 'DOTS_INIT_COLORS': ('1', 'color7', '1'),
                  'folder': ('~/notes', 'blue', '~/notes'), 'unset': (None, 'muted', 'not set'),
                  'tint': ('red', 'red', 'red')}
        values = {key: value for key, (value, _, _) in fields.items()}
        values['swatch'] = '#c54321'
        values['payload'] = [True, 42, 2.5, None, {'path': '~/notes', 'note': 'quote"here'}]
        values['serialized'] = r'  { "k\u0065y" : [1.25e+02, "left\"right", false] }  '
        report = dict(profile=self.platform, path=str(self.path), categories=['settings'],
                      config={'settings': values})
        original = copy.deepcopy(report)
        for view in ('classic', 'tree'):
            with self.subTest(view=view):
                ui = Presentation(io.StringIO(), terminal=True)
                ui.width = 150
                listing(ui, report, view=view)
                lines = ui.stream.getvalue().splitlines()
                for key, (_, role, text) in fields.items():
                    row = next(line for line in lines if key in line).split(key, 1)[1]
                    self.assertEqual(''.join(colors[role].findall(row)), text, key)
                self.assertRegex(ui.stream.getvalue(), r'\x1b\[(?:0;)?38;2;197;67;33m#c54321\x1b\[0m')
                row = next(line for line in lines if 'payload' in line).split('payload', 1)[1]
                self.assertIn(json.dumps(values['payload'], ensure_ascii=False), fixtures.ANSI.sub('', row))
                for role, text in [('color7', 'true'), ('yellow', '42'), ('orange', '2.5'),
                                   ('muted', 'null'), ('blue', '~/notes'), ('green', r'quote\"here'),
                                   ('label', 'path'), ('label', 'note')]:
                    self.assertIn(text, ''.join(colors[role].findall(row)))
                array = ''.join(colors['magenta'].findall(row))
                obj = ''.join(colors['cli_accent'].findall(row))
                for char in '[],': self.assertIn(char, array)
                for char in '{},:': self.assertIn(char, obj)
                row = next(line for line in lines if 'serialized' in line).split('serialized', 1)[1]
                self.assertTrue(fixtures.ANSI.sub('', row).endswith(values['serialized']))
                for role, text in [('label', r'k\u0065y'), ('orange', '1.25e+02'),
                                   ('green', r'left\"right'), ('color7', 'false')]:
                    self.assertIn(text, ''.join(colors[role].findall(row)))
        self.assertEqual(report, original)

    def test_value_type_ansi_colors_without_a_published_theme(self):
        values = {'flag': True, 'count': 7, 'ratio': 1.5, 'directory': './work', 'text': '7'}
        report = dict(profile=self.platform, path=str(self.path), categories=['settings'],
                      config={'settings': values})
        for view in ('classic', 'tree'):
            with self.subTest(view=view):
                ui = Presentation(io.StringIO(), terminal=True)
                ui.width = 100
                listing(ui, report, view=view)
                lines = ui.stream.getvalue().splitlines()
                for key, ansi, text in (('flag', '37', 'yes'), ('count', '33', '7'),
                                        ('ratio', '38;5;208', '1.5'), ('directory', '34', './work'),
                                        ('text', '32', '7')):
                    row = next(line for line in lines if key in line).split(key, 1)[1]
                    self.assertRegex(row, rf'\x1b\[(?:0;)?{ansi}m{re.escape(text)}\x1b\[0m')

    def test_native_annotated_weather_settings_keep_value_types(self):
        from wttr.styling import Colors
        colors = self.list_type_palette()
        args = ('list', 'wttr', 'settings')
        raw = self.cli(*args, '--tree', '--json').stdout
        self.assertEqual(raw, self.cli(*args, '--classic', '--json', native=True).stdout)
        settings = json.loads(raw)['config']['settings']
        self.assertIs(settings['show_location_attribution'], False)
        self.assertIsInstance(settings['days'], int)
        self.assertIsInstance(settings['temperature_scale']['thresholds'], list)
        swatch = settings['temperature_scale']['colors'][0]
        weather = Colors()
        weather.palette = Styles(self.root).palette
        for view, native in (('--tree', False), ('--classic', True)):
            output = self.cli(*args, view, native=native, COLUMNS='180').stdout
            self.assertIn(f'\x1b[0;{weather.sgr(swatch)}m{json.dumps(swatch, ensure_ascii=False)}\x1b[0m', output)
            for key, role, text in [('days', 'yellow', str(settings['days'])),
                                    ('language', 'green', settings['language']),
                                    ('show_location_attribution', 'color7', 'no')]:
                row = next(line for line in output.splitlines() if key in line).split(key, 1)[1]
                self.assertEqual(''.join(colors[role].findall(row)), text, key)
                self.assertIn('config.toml', fixtures.ANSI.sub('', row))
            row = next(line for line in output.splitlines() if 'thresholds' in line).split('thresholds', 1)[1]
            self.assertEqual(colors['yellow'].findall(row), [str(n) for n in settings['temperature_scale']['thresholds']])
            self.assertIn('[', ''.join(colors['magenta'].findall(row)))

    def test_boxed_guides_follow_siblings_and_wrapped_values(self):
        result = dict(profile=self.platform, path=str(self.path), categories=['settings'],
                      config={'settings': {'first': {'leaf': 'wrapped ' * 16},
                                           'last': {'end': 'done'}}})
        original = copy.deepcopy(result)
        for width in (24, 40, 80, 120):
            with self.subTest(width=width):
                ui = Presentation(io.StringIO(), terminal=True, detail_indent=7)
                ui.width = width
                ui.icons = ui.color = False
                listing(ui, result)
                text = ui.stream.getvalue()
                self.assertNotIn('‒ ', text)
                lines = text.splitlines()
                section = lines.index('└ Settings')
                self.assertTrue(lines[1].startswith('│┌'))
                self.assertTrue(all(line.startswith('││') for line in lines[2:section-1]))
                self.assertTrue(lines[section-1].startswith('│└'))
                first = next(i for i,line in enumerate(lines) if 'first' in line)
                leaf = next(i for i,line in enumerate(lines) if 'leaf' in line)
                last = next(i for i,line in enumerate(lines) if 'last' in line)
                self.assertEqual(lines[first].strip(), '├ first')
                self.assertIn('│ └ leaf', lines[leaf])
                self.assertEqual(lines[last].strip(), '└ last')
                guide_column = lines[first].index('├')
                self.assertEqual(lines[leaf].index('└'), guide_column + 2)
                self.assertTrue(all(line[guide_column] == '│' for line in lines[leaf+1:last] if line.strip()))
                self.assertTrue(all(cells(line) <= width for line in lines))
        self.assertEqual(result, original)

    def test_tree_paints_only_its_frame_with_the_theme_guide_foreground(self):
        theme = self.publication()
        (theme/'palette.json').write_text(json.dumps({'colors': {
            'lighter_background': '#123456', 'dark_foreground': '#abcdef'}}))
        for native in (False, True):
            output = self.cli('list', 'tmux', 'icons', '--tree', native=native, COLUMNS='40').stdout
            guide = '\x1b[38;2;18;52;86m'
            self.assertIn(guide + '│┌', output)
            self.assertIn(guide + '││ ', output)
            self.assertIn(guide + '│└', output)
            self.assertIn('├ ', output)
            # The tmux separator icon also uses │ and keeps its own style.
            rest = re.sub(re.escape(guide) + r'[│┌┐└┘─├ ]+\x1b\[0m', '', output)
            self.assertEqual(re.findall(r'[│┌┐└┘─├]', rest), ['│'])
            self.assertRegex(rest, r'separator[^\n]*│')
            self.assertIn('Profile', rest)

    def test_filtered_human_views_keep_keys_and_widths_and_json_stays_declared(self):
        self.publication()
        config={'settings':{'HIDDEN':True},'apps':{'fzf':{'colors':{'fg+':None}}},'icons':{'menu':{'wiki':'W'}}}
        result=dict(profile=self.platform,path=str(self.path),config=config,categories=['apps','icons'])
        for width in (40,80,120):
            for color in (False,True):
                ui=Presentation(io.StringIO(),terminal=True);ui.width=width;ui.color=color
                listing(ui,result);text=re.sub(r'\x1b\[[0-9;]*m','',ui.stream.getvalue())
                self.assertNotIn('HIDDEN',text);self.assertNotIn('Native sources',text)
                self.assertLess(text.index('Apps'),text.index('Icons'))
                self.assertIn('fg:#123456,bold,strip',''.join(text.replace('│', '').split()))
                self.assertTrue(all(cells(line)<=width for line in text.splitlines()),text)
        raw=json.loads(profile_fixtures.ProfileConfig.run_config(self,'list','apps','--json').stdout)
        self.assertEqual(raw['config']['apps']['fzf']['colors']['fg+'], 'accent')
        self.assertIsNone(raw['config']['apps']['fzf']['colors']['preview-label'])


if __name__=='__main__':unittest.main()
