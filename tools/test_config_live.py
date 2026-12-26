#!/usr/bin/env python3
"""Live visual contracts; all publications and consumers belong to fixtures."""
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
from style_config import Styles, current, read, encode
from style_catalog import consumers
from theme_styles import snapshot
from profile_config import context, keys
from config_cli import StylePlan
from config_refresh import refresh, effective, after_save, explain, active, tmux_servers, inline_color
from transactions import Store, digest

ROOT=fixtures.ROOT


class ConfigLive(unittest.TestCase):
    def setUp(self):
        fixtures.ProfileConfig.setUp(self)
        shutil.copytree(ROOT/'default',self.root/'default')
        shutil.copytree(ROOT/'config/gitmux',self.root/'config/gitmux')
        (self.root/'config/tmux').mkdir()
        shutil.copy2(ROOT/'config/tmux/tmux.conf',self.root/'config/tmux/tmux.conf')
        self.env['DOTS_PROFILE']=self.platform
        self.environ=patch.dict(os.environ,self.env,clear=True)
        self.environ.start();self.addCleanup(self.environ.stop)
        current.cache_clear();self.addCleanup(current.cache_clear)
        self.state=Path(self.env['XDG_STATE_HOME'])/'dots'
        self.icon=self.path.parent/'icons.toml'
        self.color=self.path.parent/'colors.toml'
        self.reload=patch('config_refresh.reload_consumers',return_value=[])
        self.mock_reload=self.reload.start();self.addCleanup(self.reload.stop)

    def generation(self):
        gen=self.state/'themes/generations/g.fixture';gen.mkdir(parents=True)
        palette={name:'#aabbcc' for name in ('background','foreground','dark_background','darker_background','lighter_background','light_foreground','dark_foreground','bright_foreground','bright_cyan','bright_green','bright_red','bright_magenta','muted','selection','selection_background','selection_foreground','blue','red','green','yellow','cyan','magenta','accent','error','warning','info','hint','orange')}
        palette['background']='#112233'
        git={name:'#abcdef' for name in ('branch','staged','modified','untracked','conflict','clean','added','deleted','ahead','behind')}
        (gen/'palette.json').write_text(json.dumps(dict(colors=palette)))
        (gen/'preferences.json').write_text(json.dumps(snapshot(palette,self.root)))
        (gen/'colors.json').write_text(json.dumps(dict(schema=1,colors=dict(palette,git=git))))
        for name,text in {'id':'fixture','selection':'fixture','status':'committed','fingerprint':'unchanged-fingerprint',
                          'tmux.conf':'# custom content\nset -g @custom keep\n','fzf.sh':'','gum_env.sh':'',
                          'yazi.toml':'[manager]\nratio=[1,2,3]\n[icon]\nconds=[]\n','opaque':'KEEP'}.items():
            (gen/name).write_text(text+'\n')
        (gen/'yazi').mkdir();(gen/'yazi/flavor.toml').write_text((gen/'yazi.toml').read_text())
        (self.state/'themes/current').write_text(gen.name+'\n')
        (self.state/'current').mkdir();(self.state/'current/theme').symlink_to(gen,target_is_directory=True)
        return gen

    def test_shipped_wsl_colors_and_cli_glyphs_inherit_from_their_owners(self):
        style = Styles(ROOT, context(ROOT, 'wsl'))
        for field, expected in (('fg', 'muted'), ('bg', 'default')):
            resolved = style.resolve('colors', 'apps.tmux.windows.inactive.' + field)
            self.assertEqual(resolved['value'], expected)
            self.assertEqual(Path(resolved['source']).parent.name, 'linux')
        modified = style.resolve('icons', 'git.status.modified', 'cli')
        self.assertEqual(modified['value'], '')
        self.assertEqual([row['key'] for row in modified['declarations']], ['icons.git.status.modified'])
        codex = style.resolve('icons', 'navigation.codex', 'cli')
        self.assertEqual([row['key'] for row in codex['declarations']], ['apps.codex.icon'])
        projected = snapshot({}, self.root, styles=style)['apps']
        for app in ('tmux','cli'):
            self.assertEqual(projected[app]['icons']['navigation.codex'], projected[app]['icons']['applications.codex'])
        self.assertNotIn('navigation.codex',style.values['icons'])
        for name in ('menu.profiles', 'menu.themes'):
            self.assertFalse(style.resolve('icons', name)['declarations'])

    def test_layer_first_alias_and_field_origins(self):
        default=self.root/'default/config.json'
        doc=json.loads(default.read_bytes())
        doc['cli'].setdefault('icons', {})['codex']='default-app'
        default.write_text(json.dumps(doc))
        self.icon.write_text('[navigation]\ncodex="legacy-profile"\n[applications]\ncodex="profile"\n')
        self.color.write_text('[ui.heading]\nfg="#123456"\nbold=false\n')
        style=Styles(self.root)
        self.assertEqual(style.icon('navigation.codex',app='cli'),'profile')
        self.assertEqual(style.icon('applications.codex',app='tmux'),'profile')
        self.assertFalse(style.style('ui.heading',app='cli')['bold'])
        result=explain('icons.applications.codex',self.root)
        self.assertEqual({row['value'] for row in result['consumers']},{'profile'})
        self.assertTrue(all(row['source']==str(self.icon) for row in result['consumers']))
        self.icon.write_text('[applications]\ncodex=""\n')
        self.assertEqual(Styles(self.root).icon('navigation.codex','fallback',app='cli'),'')

    def test_identity_override_reaches_tmux_alert_and_quota_rendering(self):
        self.path.with_name('config.json').write_text(json.dumps({'schema': 2, 'apps': {
            'codex': {'icon': 'shared'}, 'tmux': {'icons': {'codex': 'quota'}}
        }}))
        prefs = snapshot({}, self.root)['apps']
        self.assertEqual(prefs['cli']['icons']['navigation.codex'], 'shared')
        self.assertEqual(prefs['tmux']['icons']['navigation.codex'], 'quota')
        with patch.object(sys, 'path', [str(ROOT/'config/tmux'), *sys.path]):
            from codex_quota import layout
        self.assertIn(('icon', 'quota'), layout(70, prefs['tmux'])[1])
        prefs['tmux']['icons']['codex_usage'] = ''
        self.assertNotIn('icon', dict(layout(70, prefs['tmux'])[1]))

    def test_supported_controls_and_existing_unused_values(self):
        self.color.write_text('[apps.yazi.ui.heading]\nfg="red"\n')
        self.icon.write_text('[unused]\nthing="KEEP"\n')
        self.assertEqual(explain('icons.unused.thing',self.root)['consumers'][0]['refresh'],'unsupported')
        self.assertNotIn('icons.unused.thing',keys(self.root))
        with self.assertRaisesRegex(ValueError,'unsupported'):
            StylePlan(self.root,context(self.root),'icons').edit('unused.thing','EDIT')
        self.assertEqual(explain('colors.apps.yazi.ui.heading.fg',self.root)['consumers'][0]['refresh'],'unsupported')
        self.assertNotIn('colors.apps.yazi.ui.heading.fg',keys(self.root))
        plan=StylePlan(self.root,context(self.root),'colors')
        with self.assertRaisesRegex(ValueError,'unsupported'): plan.edit('apps.yazi.ui.heading.fg','blue')
        plan.edit('apps.yazi.ui.heading.fg',None,unset=True)
        self.assertEqual(consumers('icons','apps.tmux.applications.codex'),['tmux'])
        self.assertIn('colors.apps.todo.status.open.fg',keys(self.root))
        with self.assertRaisesRegex(ValueError,'conflicts'):
            explain('icons.apps.cli.applications.codex',self.root,app='tmux')

    def test_tmux_unreachable_controls_stay_removable(self):
        roles=('ui.heading','harness.claude.thinking','harness.pi.thinking','tabs.active.icon','tabs.active.spacer')
        self.color.write_text(''.join('[apps.tmux.'+role+']\nfg="red"\n' for role in roles))
        available=keys(self.root)
        tmux=snapshot({},self.root)['apps']['tmux']['colors']
        for role in roles:
            field='apps.tmux.'+role+'.fg'
            self.assertNotIn('colors.'+field,available)
            self.assertNotIn(role,tmux)
            self.assertEqual(explain('colors.'+field,self.root)['consumers'][0]['refresh'],'unsupported')
            plan=StylePlan(self.root,context(self.root),'colors')
            plan.edit(field,None,unset=True)
        for role in ('harness.codex.thinking','tabs.inactive.icon','tabs.alert.spacer','status.warning'):
            self.assertTrue(consumers('colors','apps.tmux.'+role+'.fg'),role)

    def test_yazi_accent_preserves_other_style_fields(self):
        text='[mgr]\ncwd = { fg = "#aabbcc", bold = true } # retain\nratio = [1, 2, 3]\n[tabs]\nactive = { fg = "#112233", bg = "#445566" }\n'
        updated=inline_color(text,'mgr','cwd','fg','#123456')
        self.assertEqual(updated,text.replace('#aabbcc','#123456'))
        updated=inline_color(updated,'tabs','active','bg','#654321')
        self.assertIn('fg = "#112233", bg = "#654321"',updated)

    def test_open_indicator_publish_override_reset_and_refresh(self):
        from config_cli import ControlPlan
        old=self.generation();palette=(old/'palette.json').read_bytes()
        before=effective(self.root)
        icon=StylePlan(self.root,context(self.root),'icons')
        icon.edit('apps.tmux.status.open','O');icon.apply('set')
        color=StylePlan(self.root,context(self.root),'colors')
        color.edit('apps.tmux.indicators.open.fg','#123456');color.apply('set')
        result=after_save(self.root,before)
        self.assertEqual(result['status'],'complete')
        new=active(self.state)
        self.assertEqual((new/'palette.json').read_bytes(),palette)
        prefs=json.loads((new/'preferences.json').read_text())['apps']['tmux']
        self.assertEqual(prefs['icons']['status.open'],'O')
        self.assertEqual(prefs['colors']['indicators.open']['fg'],'#123456')
        fragment=(new/'tmux.visual.conf').read_text()
        for text in ('@dots-marker-open','@dots-session-multi','@dots-workspace-project-count','fg=#123456'):
            self.assertIn(text,fragment)
        before=effective(self.root)
        reset=StylePlan(self.root,context(self.root),'icons');reset.edit('apps.tmux.status.open',None,unset=True);reset.apply('unset')
        reset=StylePlan(self.root,context(self.root),'colors');reset.edit('apps.tmux.indicators.open.fg',None,unset=True);reset.apply('unset')
        after_save(self.root,before)
        prefs=json.loads((active(self.state)/'preferences.json').read_text())['apps']['tmux']
        self.assertEqual(prefs['icons']['status.open'],'')
        self.assertNotIn('fg',prefs['colors']['indicators.open'])
        for focus in ('active','inactive'):
            self.assertEqual(prefs['colors']['indicators.open.'+focus]['fg'],'#aabbcc')
        self.assertFalse(prefs['colors']['indicators.open']['bold'])
        self.assertFalse(prefs['colors']['indicators.open']['dim'])
        self.assertEqual((active(self.state)/'palette.json').read_bytes(),palette)

    def test_question_and_finished_preferences_publish_with_sources(self):
        from config_cli import ControlPlan
        from config_completion import value_spec
        from config_namespace import public_key
        old=self.generation();palette=(old/'palette.json').read_bytes()
        before=effective(self.root)
        for group,key,value in (('icons','apps.tmux.status.question','?'),
                                ('colors','apps.tmux.indicators.question.fg','#ff1234'),
                                ('colors','apps.tmux.windows.finished.fg','#12ff34'),
                                ('colors','apps.tmux.tabs.finished.bold',False),
                                ('colors','apps.tmux.session.finished.bg','#123456'),
                                ('colors','apps.tmux.indicators.finished.dim',False)):
            plan=StylePlan(self.root,context(self.root),group);plan.edit(key,value);plan.apply('set')
            self.assertTrue(explain(group+'.'+key,self.root)['consumers'][0]['supported'])
            self.assertIn(group+'.'+key,keys(self.root))
        for key,value in (('apps.tmux.indicators.question.text','Q'),('formatting.apps.tmux.indicators.question.before','(')):
            plan=ControlPlan(self.root,context(self.root));plan.edit(key,value);plan.apply('set')
            self.assertTrue(value_spec(self.root,public_key(key)))
        result=after_save(self.root,before);self.assertEqual(result['status'],'complete')
        new=active(self.state);self.assertEqual((new/'palette.json').read_bytes(),palette)
        prefs=json.loads((new/'preferences.json').read_text())['apps']['tmux']
        self.assertEqual(prefs['icons']['status.question'],'?')
        self.assertEqual(prefs['options']['indicators']['question']['text'],'Q')
        self.assertEqual(prefs['colors']['window.finished']['fg'],'#12ff34')
        self.assertEqual(prefs['colors']['session.finished']['bg'],'#123456')
        self.assertFalse(prefs['colors']['tabs.finished']['bold'])
        fragment=(new/'tmux.visual.conf').read_text()
        for text in ('@dots-marker-question','@dots-window-regular-style','@dots-window-finished-style','@dots-window-codex-question','fg=#ff1234','fg=#12ff34'):
            self.assertIn(text,fragment)

    def test_plan_and_thinking_controls_reach_tmux_publication(self):
        from config_cli import ControlPlan
        old=self.generation()
        before=effective(self.root)
        overrides={'indicators.thinking.fg':'#111111','indicators.plan.fg':'#222222',
                   'windows.plan_ready.fg':'#333333','tabs.plan_ready.fg':'#444444',
                   'session.plan_ready.icon.fg':'#555555','indicators.plan_idle.fg':'#666666'}
        for group,fields in (('icons',{'status.thinking':'T','status.plan':'P','status.plan_idle':'I','status.plan_ready':'Y'}),
                             ('colors',overrides)):
            plan=StylePlan(self.root,context(self.root),group)
            for key,value in fields.items():
                plan.edit('apps.tmux.'+key,value)
            plan.apply('set')
        plan=ControlPlan(self.root,context(self.root))
        plan.edit('apps.tmux.indicators.plan.enabled',False)
        plan.edit('formatting.apps.tmux.indicators.plan.before','<')
        plan.edit('apps.tmux.indicators.plan_ready.text','READY')
        plan.apply('set')
        self.assertEqual(after_save(self.root,before)['status'],'complete')
        new=active(self.state)
        self.assertEqual((new/'palette.json').read_bytes(),(old/'palette.json').read_bytes())
        prefs=json.loads((new/'preferences.json').read_text())['apps']['tmux']
        self.assertIs(prefs['options']['indicators']['plan']['enabled'],False)
        self.assertEqual(prefs['icons']['status.plan_idle'],'I')
        self.assertIs(prefs['colors']['indicators.plan_idle']['dim'],False)
        self.assertIs(prefs['colors']['indicators.plan_idle']['bold'],False)
        self.assertEqual(prefs['icons']['status.plan_ready'],'Y')
        for key,value in overrides.items():
            role=key.removesuffix('.fg').replace('windows.','window.')
            self.assertEqual(prefs['colors'][role]['fg'],value)
        fragment=(new/'tmux.visual.conf').read_text()
        self.assertIn("set -g @dots-window-alert-edge '",fragment)
        for token in ('@dots-marker-thinking','@dots-marker-plan','@dots-window-plan-ready-style',
                      '@dots-marker-plan-idle','#111111','#222222','#333333','#666666',"'<'","'P'","'I'","'READY'"):
            self.assertIn(token,fragment)

    def test_widget_submodule_name_and_branch_follow_focus(self):
        import tomllib
        from git.mux_view import options, render

        active = dict(role='active', path='dots', branch='main', availability='available',
                      modified=38, untracked=11, insertions=1153, deletions=258)
        child = dict(role='child', path='dots/git-it', branch='topic', upstream='origin/topic',
                     availability='available', modified=9, untracked=3)
        data = dict(complete=True, repositories=[active, child])
        colors = dict(cyan='#94e2d5', foreground='#eeeeee')
        for flavor in ('mocha', 'macchiato', 'frappe', 'latte', None):
            swatches = {}
            if flavor:
                path = ROOT/'themes'/('catppuccin-' + flavor)/'palette.toml'
                swatches = tomllib.loads(path.read_text())
            prefs = snapshot(dict(colors=colors, palette=swatches), self.root)['apps']['tmux']
            opts = options(prefs)
            status = render(data, opts, section='status')
            expected = swatches.get('sapphire', colors['cyan'])
            self.assertIn('#[fg=' + expected + ',nobold] git-it#[default]', status)
            self.assertEqual(status.count(expected), 1)
            self.assertEqual(render(data, opts, section='status', plain=True),
                             '!38 ?11 +1153-258 ·  git-it !9 ?3')
            self.assertNotIn('topic', render(data, opts, section='widget'))
            self.assertIn('topic', render(data, opts, plain=True))

        opts['child'] = dict(opts['child'], layout=['branch', 'remote-branch', 'remote'])
        self.assertEqual(render(data, opts, section='widget', plain=True), 'main !38 ?11 +1153-258')
        self.assertIn('origin/topic', render(data, opts, plain=True))
        self.assertIn('topic', render(dict(data, repositories=[dict(child, role='active')]),
                                      opts, section='identity', plain=True))
        middle = dict(child, role='parent', relative_path='git-it')
        root = dict(active, role='parent', relative_path='.')
        nested = dict(active, path='dots/git-it/lib', branch='inner')
        text = render(dict(data, repositories=[nested, middle, root]), opts, section='widget', plain=True)
        self.assertIn('inner', text)
        self.assertIn('main', text)
        self.assertNotIn('topic', text)
        self.assertIn('git-it !9 ?3', text)

    def test_native_git_projection_and_reset(self):
        from config_cli import ControlPlan
        from git.mux_view import options, render, published
        self.icon.write_text('[apps.tmux.git]\nbranch="B"\n')
        self.color.write_text('[apps.tmux.git.child]\nfg="#ab0022"\nbold=true\n')
        self.generation()
        changes = {'placement':'row','provider':'gitmux','refresh_seconds':2,'relatives_seconds':8,
                   'active.layout':['branch'], 'child.icon':'C',
                   'overrides':[dict(root=str(self.root),path='lib/a',icon='S',bg='#abcd00',bold=False)]}
        for reset in (False, True):
            before = effective(self.root)
            plan = ControlPlan(self.root,context(self.root))
            for k,v in changes.items():
                plan.edit('apps.tmux.git.'+k,None if reset else v,unset=reset)
            plan.apply('unset' if reset else 'set')
            self.assertEqual(after_save(self.root,before)['status'],'complete')
            fragment = (active(self.state)/'tmux-controls.conf').read_text()
            opts = options(published())
            self.assertEqual(opts['provider'],'native' if reset else 'gitmux')
            self.assertEqual(opts['refresh_seconds'],1 if reset else 2)
            self.assertEqual(opts['relatives_seconds'],5 if reset else 8)
            self.assertIn("@dots-git-placement '"+('auto' if reset else 'row')+"'",fragment)
            self.assertIn("@dots-git-provider '"+opts['provider']+"'",fragment)
            row = dict(role='active', path=str(self.root), project=str(self.root), branch='main',
                       availability='available', relative_path='.', modified=1, conflict=0)
            child = dict(row,role='child',path=str(self.root/'lib/a'),relative_path='lib/a')
            data = dict(complete=True,repositories=[row,child])
            plain = render(data,opts,plain=True)
            self.assertIn('Bmain',plain)
            self.assertIn('fg=#ab0022',render(data,opts))
            if not reset:
                self.assertIn('Bmain · S a',plain)
                self.assertIn('bg=#abcd00',render(data,opts))
                self.assertIn('nobold',render(data,opts))
                child['project'] = str(self.root.parent)
                self.assertIn('C a',render(data,opts,plain=True))
        for key,value in [('refresh_seconds',0),('scope','all'),('child.layout',[]),
                          ('overrides',[dict(root=str(self.root),path='../outside')])]:
            with self.assertRaises(ValueError):
                ControlPlan(self.root,context(self.root)).edit('apps.tmux.git.'+key,value)

    def test_independent_numbers_and_status_presets_publish_and_reset(self):
        from config_cli import ControlPlan
        self.icon.write_text('[apps.tmux.status]\nunnamed="UNNAMED"\n')
        self.generation()
        changes = {
            'tabs.digits': ('sans', 'decimal'), 'session.digits': ('wide', 'decimal'),
            'windows.digits': ('roman', 'decimal'),
            'indicators.subagents.digits': ('tally', 'mono'),
            'git_row': (False, True), 'agents.spinner': (False, True),
            'agents.preset': ('codex', 'compact'), 'agents.fields.thread_id': ('show', 'auto'),
            'indicators.copy.enabled': (False, True), 'indicators.prefix.enabled': (False, True),
            'indicators.zoom.enabled': (False, True), 'indicators.finished.text': ('DONE', None),
            'indicators.open.icon_mode': ('harness', 'thread'),
            'indicators.finished.icon_mode': ('harness', 'check'),
            'indicators.todo_idle.icon_mode': ('harness', 'check'),
            'indicators.question.icon_mode': ('suffix', 'question'),
            'indicators.plan_ready.icon_mode': ('harness', 'question'),
            'indicators.waiting.icon_mode': ('suffix', 'wait'),
            'indicators.editor.icon_mode': ('edit', 'modes'),
        }
        for reset in (False, True):
            before = effective(self.root)
            plan = ControlPlan(self.root, context(self.root))
            for key, (value, _) in changes.items():
                plan.edit('apps.tmux.' + key, None if reset else value, unset=reset)
            plan.apply('unset' if reset else 'set')
            self.assertEqual(after_save(self.root, before)['status'], 'complete')
            new = active(self.state)
            prefs = json.loads((new/'preferences.json').read_text())['apps']['tmux']
            for key, values in changes.items():
                actual = prefs['options']
                for part in key.split('.'):
                    actual = actual[part]
                self.assertEqual(actual, values[reset], key)
            fragment = (new/'tmux.visual.conf').read_text()
            for option in ('@dots-git-row', '@dots-agent-spinner'):
                self.assertIn(f"set -g {option} '{int(reset)}'", fragment)
            self.assertIn('@dots-marker-todo-idle', fragment)
            for token in ('󰄴', '󰘥', '󰰔'):
                self.assertEqual(token in fragment, reset, token)
            for token in ('󱂑', '󱫀', '０', '󰣕', 'DONE'):
                self.assertEqual(token in fragment, not reset, token)
            # The background wait glyph is shared by the replacement and suffix.
            literals = [line for line in fragment.splitlines() if '@dots-config-literal-' in line]
            self.assertTrue(any('' in line for line in literals))
            self.assertEqual(any('' in line for line in literals), not reset)
            self.assertEqual(any('UNNAMED' in line for line in literals), reset)

    def test_slice_publishes_only_the_selected_harness_and_resets(self):
        self.path.with_name('config.json').write_text(json.dumps({
            'schema': 3, 'tmux': {'icons': {'harness': {'claude': ''}}}}))
        original = self.generation()
        # Populate the visual renderer fingerprint before checking which
        # consumers change from the preference alone.
        self.assertEqual(refresh(self.root)['status'], 'complete')
        before = effective(self.root)
        for value in ('slice', None):
            plan = StylePlan(self.root, context(self.root), 'icons')
            plan.edit('apps.tmux.harness.codex', value, unset=value is None)
            plan.apply('set' if value else 'unset')
            self.assertEqual(after_save(self.root, before)['status'], 'complete')
            before = effective(self.root)
            new = active(self.state)
            self.assertEqual((new/'palette.json').read_bytes(), (original/'palette.json').read_bytes())
            icons = json.loads((new/'preferences.json').read_text())['apps']['tmux']['icons']
            self.assertEqual(icons['harness.codex'], value or '')
            self.assertEqual(icons['harness.claude'], '')
            for name in ('tmux-controls.conf', 'tmux.visual.conf'):
                fragment = (new/name).read_text()
                self.assertEqual('--slice codex' in fragment, bool(value))
                self.assertNotIn('--slice claude', fragment)
                self.assertNotIn('--slice pi', fragment)
            self.assertEqual(self.mock_reload.call_args.args[-1], ['tmux'])

    def test_quota_controls_publish_reset_and_preserve_palette(self):
        from config_cli import ControlPlan
        from config_values import Controls
        from config_menu import Inventory
        old=self.generation();palette=(old/'palette.json').read_bytes()
        before=effective(self.root)
        plan=ControlPlan(self.root,context(self.root))
        plan.edit('apps.tmux.codex_usage.enabled',False)
        plan.edit('apps.tmux.codex_usage.green_at',75)
        plan.edit('formatting.apps.tmux.codex_usage.git_separator',' /')
        plan.apply('set')
        icons=StylePlan(self.root,context(self.root),'icons')
        icons.edit('apps.tmux.codex_usage','Q');icons.apply('set')
        colors=StylePlan(self.root,context(self.root),'colors')
        colors.edit('apps.tmux.codex_usage.git_separator.fg','#123456');colors.apply('set')
        result=after_save(self.root,before)
        new=active(self.state);self.assertNotEqual(new,old)
        self.assertEqual((new/'palette.json').read_bytes(),palette)
        prefs=json.loads((new/'preferences.json').read_text())['apps']['tmux']
        self.assertFalse(prefs['options']['codex_usage']['enabled'])
        self.assertEqual(prefs['options']['codex_usage']['green_at'],75)
        self.assertEqual(prefs['icons']['codex_usage'],'Q')
        self.assertEqual(prefs['formatting']['codex_usage']['git_separator'],' /')
        self.assertEqual(prefs['colors']['codex_usage.git_separator']['fg'],'#123456')
        self.assertIn('fg=#123456',(new/'tmux-controls.conf').read_text())
        self.assertIn("set -g @dots-codex-usage ''",(new/'tmux-controls.conf').read_text())
        row=Inventory(self.root,self.platform).find('tmux.codex_usage.timeout_seconds')
        self.assertEqual(row.constraints['type'],'integer')
        reset=ControlPlan(self.root,context(self.root));reset.edit('apps.tmux.codex_usage.enabled',unset=True);reset.apply('unset')
        self.assertTrue(Controls(self.root).values['apps']['tmux']['codex_usage']['enabled'])
        from config_keys import description
        self.assertEqual(description('icons.apps.tmux.codex_usage'),'tmux · codex usage')

    def test_separator_overrides_and_reset_reach_template_and_status_adapters(self):
        # Keep the profile file in place on reset, isolating the separator fields.
        self.path.with_name('config.json').write_text(json.dumps({
            'schema': 3, 'tmux': {'icons': {'harness': {'claude': ''}}}}))
        old = self.generation()
        refresh(self.root)
        for reset in (False, True):
            before = effective(self.root)
            plan = StylePlan(self.root, context(self.root), 'colors')
            for field, value in [('fg', '#778899'), ('bg', '#010203')]:
                plan.edit('apps.tmux.ui.separator.' + field, None if reset else value, unset=reset)
            plan.apply('unset' if reset else 'set')
            icon = StylePlan(self.root, context(self.root), 'icons')
            icon.edit('apps.tmux.navigation.separator', None if reset else '┃', unset=reset)
            icon.apply('unset' if reset else 'set')
            self.assertEqual(after_save(self.root, before)['status'], 'complete')
            self.assertEqual(self.mock_reload.call_args.args[-1], ['tmux'])
            new = active(self.state)
            self.assertEqual((new/'palette.json').read_bytes(), (old/'palette.json').read_bytes())
            apps = json.loads((new/'preferences.json').read_text())['apps']
            self.assertEqual(apps['tmux']['background'], '#112233')
            glyph = '' if reset else '┃'
            self.assertEqual(apps['tmux']['icons']['navigation.separator'], glyph)
            self.assertEqual(apps['cli']['icons']['navigation.separator'], '│')
            expected = dict(fg='#112233', bg='#aabbcc') if reset else dict(fg='#778899', bg='#010203')
            self.assertEqual(apps['tmux']['colors']['ui.separator'], expected)
            for name in ('tmux.conf', 'tmux.visual.conf'):
                fragment = (new/name).read_text()
                for field, color in expected.items():
                    self.assertIn(f'set -g @dots-separator-{field} "{color}"', fragment)
                self.assertIn(f'set -g @dots-icon-navigation-separator "{glyph}"', fragment)
                self.assertIn('set -g @dots-termux-bg "#112233"', fragment)
                clock = next(line for line in fragment.splitlines() if line.startswith('set -g @dots-config-clock '))
                self.assertEqual(clock.count('fg=#{@dots-termux-bg}'), 2)

    def test_publish_preserves_palette_and_unrelated_bytes_and_undo(self):
        old=self.generation();palette=(old/'palette.json').read_bytes()
        self.icon.write_text('[applications]\ncodex="TEST"\n')
        preview=refresh(self.root,dry=True)
        self.assertTrue(preview['publication']);self.assertEqual(active(self.state),old)
        result=refresh(self.root);new=active(self.state)
        self.assertNotEqual(old,new);self.assertEqual((new/'palette.json').read_bytes(),palette)
        self.assertEqual((new/'opaque').read_text(),'KEEP\n')
        self.assertIn('@custom keep',(new/'tmux.conf').read_text())
        self.assertIn('"TEST"',(new/'tmux.visual.conf').read_text())
        self.assertIn('icon\tapplications.codex\tTEST\n',(new/'visual.tsv').read_text())
        self.assertIn('[manager]',(new/'yazi.toml').read_text())
        self.assertEqual(explain('icons.applications.codex',self.root,app='tmux')['consumers'][0]['refresh'],'published')
        repeat=refresh(self.root,retry=False)
        self.assertEqual(repeat['status'],'unchanged');self.assertIsNone(repeat['transaction'])
        store=Store(self.state);ops,guards,catalogs=store.inverse(result['transaction'])
        store.apply('undo',ops,guards,retain=True,catalogs=catalogs)
        self.assertEqual(active(self.state),old)

    def test_only_affected_consumer_and_inactive_save(self):
        self.generation();refresh(self.root)
        before=effective(self.root)
        self.color.write_text('[apps.fzf.ui.border]\nfg="#112244"\n')
        result=after_save(self.root,before)
        self.assertEqual(self.mock_reload.call_args.args[-1],['fzf'])
        self.assertEqual(result['status'],'complete')
        before=effective(self.root)
        inactive='windows' if self.platform!='windows' else 'linux'
        (self.root/'profiles'/inactive/'icons.toml').write_text('[applications]\ncodex="OTHER"\n')
        self.mock_reload.reset_mock()
        self.assertEqual(after_save(self.root,before)['status'],'unchanged')
        self.mock_reload.assert_not_called()

    @unittest.skipUnless(shutil.which('tmux'), 'tmux unavailable')
    def test_refresh_repairs_legacy_indicator_conditionals(self):
        old=self.generation()
        # A stale published layout put style commas inside conditional arms.
        # Even inactive indicators then rendered literal "bold] COPY ...".
        broken=''.join('#{?'+condition+',#[fg=#{@dots-indicator-fg},bg=#{@dots-indicator-bg},bold] '+name+' #[default],}'
                       for condition,name in (('pane_in_mode','COPY'),
                                              ('client_prefix','PREFIX'),
                                              ('window_zoomed_flag','ZOOM')))
        for name in ('tmux.conf','tmux.visual.conf'):
            with (old/name).open('a') as stream:
                stream.write("set -g status-right '"+broken+"'\n")
        command=[shutil.which('tmux'),'-u','-S',str(self.home/'indicators.sock')]
        def tmux(*args):
            return subprocess.check_output(command+list(args),env=self.env,text=True,stderr=subprocess.PIPE).rstrip('\n')
        tmux('-f','/dev/null','new-session','-d','-s','fixture',shutil.which('sleep')+' 90')
        self.addCleanup(lambda: subprocess.run(command+['kill-server'],env=self.env,capture_output=True))
        tmux('source-file',str(old/'tmux.visual.conf'))
        rendered=lambda:tmux('display-message','-p','-t','fixture:0','#{E:status-right}')
        self.assertIn('bold] COPY',rendered())
        self.assertFalse((old/'tmux-controls.conf').exists())

        refresh(self.root)
        new=active(self.state)
        self.assertNotEqual(new,old)
        self.assertEqual((new/'palette.json').read_bytes(),(old/'palette.json').read_bytes())
        self.assertTrue((new/'tmux-controls.conf').is_file())
        for artifact in ('tmux.visual.conf','tmux.conf','tmux-controls.conf'):
            with self.subTest(artifact=artifact):
                tmux('source-file',str(new/artifact))
                self.assertEqual(rendered(),'')
        from config_values import Controls
        indicators=Controls(self.root).values['apps']['tmux']['indicators']
        labels={k:indicators[k]['text'] for k in ('copy','prefix','zoom')}
        tmux('copy-mode','-t','fixture:0')
        self.assertEqual(re.sub(r'#\[[^]]*\]', '', rendered()), '▏'+labels['copy']+'▕')
        tmux('send-keys','-X','-t','fixture:0','cancel')
        tmux('split-window','-d','-t','fixture:0',shutil.which('sleep')+' 90')
        tmux('resize-pane','-Z','-t','fixture:0.0')
        self.assertEqual(re.sub(r'#\[[^]]*\]', '', rendered()), '▏'+labels['zoom']+'▕')
        tmux('resize-pane','-Z','-t','fixture:0.0')
        self.assertEqual(rendered(),'')
        self.assertEqual(refresh(self.root,retry=False)['status'],'unchanged')

    def test_save_kept_on_publication_or_reload_failure(self):
        old=self.generation();before=effective(self.root)
        self.icon.write_text('[applications]\ncodex="SAVED"\n')
        with patch('config_refresh.render_visual',side_effect=ValueError('fixture failure')):
            result=after_save(self.root,before)
        self.assertEqual(result['status'],'failed');self.assertEqual(active(self.state),old)
        self.assertIn('SAVED',self.icon.read_text())
        self.mock_reload.return_value=[dict(app='tmux',status='failed')]
        result=refresh(self.root)
        self.assertEqual(result['status'],'pending');self.assertNotEqual(active(self.state),old)
        self.assertIn('SAVED',self.icon.read_text())

    def test_stale_inputs_and_unsafe_generated_target_refused(self):
        old=self.generation()
        import config_refresh
        render=config_refresh.render_visual
        def stale(*args):
            render(*args);self.icon.write_text('[applications]\ncodex="RACE"\n')
        with patch('config_refresh.render_visual',side_effect=stale),self.assertRaisesRegex(ValueError,'changed after preview'):
            refresh(self.root)
        self.assertEqual(active(self.state),old)
        outside=self.home/'outside';outside.write_text('KEEP')
        for name in ('colors.lua','tmux-controls.conf'):
            with self.subTest(artifact=name):
                (old/name).symlink_to(outside)
                with self.assertRaisesRegex(ValueError,'unsafe generated'):refresh(self.root)
                self.assertEqual(outside.read_text(),'KEEP')
                (old/name).unlink()

    @unittest.skipUnless(shutil.which('tmux'), 'tmux unavailable')
    def test_private_servers_verified_independently(self):
        import config_refresh
        from menu_sessions import Server
        self.generation()
        self.icon.write_text('[applications]\ncodex="FIX"\n')
        refresh(self.root)
        servers=[]
        for n in range(3):
            socket=str(self.home/('tmux-'+str(n)))
            command=[shutil.which('tmux'),'-S',socket]
            env=dict(self.env,SHELL=shutil.which('bash'))
            subprocess.run(command+['-f','/dev/null','new-session','-d','-s','fixture',shutil.which('sleep')+' 90'],env=env,check=True,capture_output=True)
            self.addCleanup(lambda command=command: subprocess.run(command+['kill-server'],capture_output=True))
            if n==2:
                subprocess.run(command+['set-environment','-g','DOTS',str(self.home/'unrelated')],env=env,check=True)
            servers.append(dict(socket=socket))
        with patch('codex_attention.load',return_value=servers),patch.object(Server,'discover',return_value=None):
            accepted,skipped=tmux_servers(self.root,context(self.root),self.state)
            self.assertEqual(len(accepted),2);self.assertEqual(len(skipped),1)
            self.reload.stop()
            result=config_refresh.reload_consumers(self.root,context(self.root),self.state,active(self.state),['tmux'])
        self.assertEqual([r['status'] for r in result].count('notified'),2)
        for n,server in enumerate(servers):
            value=subprocess.check_output([shutil.which('tmux'),'-S',server['socket'],'show-options','-gqv','@dots-icon-navigation-codex'],env=self.env,text=True).strip()
            self.assertEqual(value,'FIX' if n<2 else '')

    @unittest.skipUnless(shutil.which('tmux'), 'tmux unavailable')
    def test_window_order_change_reconciles_without_reloading_hooks(self):
        import config_refresh
        from tmux_workspaces import Workspaces
        from codex_attention import socket_key
        from menu_sessions import Server
        self.generation()
        refresh(self.root)
        self.reload.stop()
        socket=str(self.home/'order.sock')
        command=[shutil.which('tmux'),'-S',socket]
        env=dict(self.env,SHELL=shutil.which('bash'))
        def run(*args):
            return subprocess.check_output(command+list(args),env=env,text=True).strip()
        z,a=self.home/'z',self.home/'a'
        z.mkdir()
        a.mkdir()
        run('-f','/dev/null','new-session','-d','-c',str(z),'sleep 90')
        self.addCleanup(lambda:subprocess.run(command+['kill-server'],env=env,capture_output=True))
        run('set-option','-g','@dots-window-order','manual')
        run('new-window','-d','-c',str(a),'sleep 90')
        workspace=Workspaces(socket=socket)
        workspace.register('$0')
        workspace.backfill_groups()
        def listing():
            return run('list-windows','-F','#{window_id}/#{pane_id}/#{window_active}').splitlines()
        before=listing()
        hooks=run('show-hooks','-g')
        server=Server(workspace.executable,socket,workspace.pid)
        def refresh_server():
            result=config_refresh.reload_consumers(self.root,context(self.root),self.state,active(self.state),['tmux'])
            self.assertEqual(result[0]['status'],'notified')
        heading = '@dots-workspace-group-before-0'
        self.assertNotIn('-before}', workspace.option('$0', heading))
        with patch('config_refresh.tmux_servers',return_value=([(server,socket_key(socket))],[])):
            # Simulate a legacy layout with a deferred hierarchy sort. A style
            # refresh must update the heading without moving a window.
            for previous, missing in (('hierarchy', '@dots-project-active-before'),
                                      (None, '@dots-workspace-cell-version')):
                run('set-option','-gu',missing)
                if previous:
                    run('set-option','-g','@dots-window-order',previous)
                else:
                    run('set-option','-gu','@dots-window-order')
                run('set-option','-t','$0:','@dots-workspace-order-pending','1')
                refresh_server()
                self.assertIn('@dots-directory-active-before}', workspace.option('$0', heading))
                self.assertEqual(workspace.option('$0', '@dots-workspace-order-pending'), '1')
                self.assertEqual(listing(),before)
            with patch.object(Workspaces, 'backfill_groups', side_effect=AssertionError('already upgraded')):
                refresh_server()
            # Deliberately changing the order setting still applies the sort.
            run('set-option','-g','@dots-window-order','manual')
            refresh_server()
        self.assertEqual(listing(),before[::-1])
        self.assertEqual(run('show-hooks','-g'),hooks)

    def test_cli_explain_refresh_flags_and_no_refresh(self):
        run=lambda *args,**kw: fixtures.ProfileConfig.run_config(self,*args,**kw)
        before=digest(self.state)
        for native in (False,True):
            data=json.loads(run('explain','codex.icon','--app','cli','--json',native=native).stdout)
            self.assertEqual(data['consumers'][0]['app'],'cli')
            run('refresh','--dry-run','--json',native=native)
        self.assertEqual(before,digest(self.state))
        self.generation()
        before=digest(self.state)
        for native in (False,True):
            preview=json.loads(run('refresh','--dry-run','--json',native=native).stdout)
            self.assertEqual(preview['status'],'preview')
            self.assertIn('tmux',preview['consumers'])
            preview=json.loads(run('set','codex.icon','PREVIEW','--dry-run','--json',native=native).stdout)
            self.assertIn('tmux',preview['refresh']['consumers'])
        self.assertEqual(before,digest(self.state))
        result=json.loads(run('set','codex.icon','TEST','--no-refresh','--json').stdout)
        self.assertNotIn('refresh',result)
        self.assertEqual(run('get','codex.icon',DOTS_COLOR='always').stdout,'TEST\n')

    def test_open_shell_generation_refresh_and_warm_prompt(self):
        old=self.generation()
        (old/'init.zsh').write_text('declare -gA dots_roles foreground background\n'
            'dots_roles[foreground]="#aabbcc"; dots_roles[background]="#112233"\n'
            'dots_roles[accent]="#aabbcc"; dots_roles[muted]="#aabbcc"\n'
            'dots_roles[warning]="#aabbcc"; dots_roles[info]="#aabbcc"\n'
            'THEME=fixture; FLAVOR=""; DOTS_THEME_ID=fixture\n')
        self.icon.write_text('[applications]\ncodex="FIRST"\n')
        refresh(self.root);first=active(self.state)
        self.icon.write_text('[applications]\ncodex="SECOND"\n')
        self.color.write_text('[apps.gum.ui.cursor]\nfg="#123456"\n[apps.fzf.ui.border]\nfg="#654321"\n')
        refresh(self.root);second=active(self.state)
        for shell in ('bash','zsh'):
            if not shutil.which(shell):continue
            with self.subTest(shell=shell):
                pointer=self.state/'current/theme';pointer.unlink();pointer.symlink_to(first)
                flags=['--noprofile','--norc'] if shell=='bash' else ['-df']
                code=r'''
declare -gA dots_options
dots_options[DOTS_INIT_COMPLETION]=0
source "$DOTS/lib/dots/themes/shell.bash"
FZF_DEFAULT_OPTS='--height=40%'
set_theme || exit 10
[[ $THEME == "$_DOTS_THEME_ACTIVE" && $DOTS_THEME_FAMILY == fixture ]] || exit 15
[[ ${_DOTS_STYLE_ICONS[applications.codex]} == FIRST ]] || exit 11
command ln -sfn "$NEXT" "$_DOTS_THEME_ACTIVE"
false
_dots_theme_precmd
[[ $? == 1 && ${_DOTS_STYLE_ICONS[applications.codex]} == SECOND ]] || exit 12
[[ $GUM_INPUT_CURSOR_FOREGROUND == '#123456' && $FZF_DEFAULT_OPTS == *'border:#654321'* ]] || exit 13
before=$FZF_DEFAULT_OPTS
python3() { printf UNEXPECTED_PYTHON >&2; return 99; }
readlink() { printf UNEXPECTED_READLINK >&2; return 99; }
for n in {1..100}; do _dots_theme_precmd; done
[[ $FZF_DEFAULT_OPTS == "$before" ]] || exit 14
'''
                result=subprocess.run([shutil.which(shell),*flags,'-c',code],env=dict(self.env,NEXT=str(second)),text=True,capture_output=True,timeout=20)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertNotIn('UNEXPECTED_',result.stderr)

    def test_fish_nu_visual_generation_environment(self):
        first=self.generation()
        (first/'shell.tsv').write_text('@theme\tid\tfixture\n@theme\tfamily\tfixture\n@theme\tflavor\tbase\n@palette\tforeground\t#abcdef\n@role\tforeground\t#abcdef\n')
        (first/'visual.tsv').write_text('env\tGUM_INPUT_CURSOR_FOREGROUND\t#112233\nenv\tDOTS_THEME_FZF_COLORS\tborder:#112233\n')
        second=first.with_name('g.next');shutil.copytree(first,second)
        (second/'visual.tsv').write_text('env\tGUM_INPUT_CURSOR_FOREGROUND\t#445566\nenv\tDOTS_THEME_FZF_COLORS\tborder:#445566\n')
        commands={
            'fish': ['--no-config','-i','-c',r'''
source "$DOTS/lib/dots/shell/init.fish"
test "$GUM_INPUT_CURSOR_FOREGROUND" = '#112233'; or exit 11
printf 'g.next\n' > "$_DOTS_STATE/themes/current"
_dots_fish_theme; or exit 12
test "$GUM_INPUT_CURSOR_FOREGROUND" = '#445566'; or exit 13
string match -q '*border:#445566*' -- "$FZF_DEFAULT_OPTS"; or exit 14
set before "$FZF_DEFAULT_OPTS"
_dots_fish_theme
test "$before" = "$FZF_DEFAULT_OPTS"; or exit 15
'''],
            'nu': ['--no-config-file','-i','-c','source '+json.dumps(str(self.root/'lib/dots/shell/init.nu'),ensure_ascii=False)+r'''
if $env.GUM_INPUT_CURSOR_FOREGROUND != '#112233' { exit 11 }
"g.next\n" | save --force ($env.dot.state | path join 'themes/current')
_dots-refresh-theme
if $env.GUM_INPUT_CURSOR_FOREGROUND != '#445566' { exit 13 }
if $env.FZF_DEFAULT_OPTS !~ 'border:#445566' { exit 14 }
let before = $env.FZF_DEFAULT_OPTS
_dots-refresh-theme
if $before != $env.FZF_DEFAULT_OPTS { exit 15 }
''']}
        for shell,args in commands.items():
            if not shutil.which(shell):continue
            with self.subTest(shell=shell):
                (self.state/'themes/current').write_text(first.name+'\n')
                result=subprocess.run([shutil.which(shell),*args],env=dict(self.env,DOTS_INIT_COMPLETION='0'),text=True,capture_output=True,timeout=20)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__=='__main__':unittest.main()
