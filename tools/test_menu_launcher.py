#!/usr/bin/env python3
"""Curated launcher and shortcuts in owned repositories, servers and terminals."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from test_menus import MenuFixture, NativeMenuFixture, ROOT
import menu_cli
from interaction import SelectionEnded, SelectionEvent
from menus import Entry, Menu


def checkout(base):
    root = base / 'repo'; root.mkdir(exist_ok=True)
    shutil.copytree(ROOT / 'bin', root / 'bin', symlinks=True)
    shutil.copytree(ROOT / 'lib/dots', root / 'lib/dots', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(ROOT / 'plugins', root / 'plugins', ignore=shutil.ignore_patterns('__pycache__', '.build'))
    return root


class LauncherContracts(MenuFixture):
    def setUp(self):
        super().setUp(); self.root = checkout(self.base)

    def invoke(self, *args):
        output, error = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            code = menu_cli.main(list(args))
        return code, output.getvalue(), error.getvalue()

    def test_plugin_family_data_and_native_availability(self):
        with patch('subprocess.run', side_effect=AssertionError('provider executed')):
            for family in ('blastoff', 'pkgs'):
                code, out, err = self.invoke(family, '--json')
                self.assertEqual((code, err), (0, ''))
                self.assertEqual(json.loads(out)['menu'], 'dots:'+family)
        native = menu_cli.launcher(self.root, family='pkgs', windows=True)
        self.assertTrue(next(e for e in native.entries if e.id == 'help').available)
        self.assertTrue(all(e.available == (e.id in ('help','manifest','configuration')) for e in native.entries))

    def test_zsh_history_review_is_distinct_from_cleanup_receipts(self):
        actions = {action.id: action for action in menu_cli.actions('cleanup')}
        self.assertEqual(actions['history'].route, ('cleanup', 'history'))
        review = actions['zsh-history']
        self.assertEqual((review.route, review.kind), (('zsh', 'history', 'clean'), 'terminal'))
        with patch('subprocess.run', side_effect=AssertionError('history controller executed')):
            self.assertTrue(menu_cli.entry(self.root, review, windows=False).available)
            self.assertFalse(menu_cli.entry(self.root, review, windows=True).available)

    def test_data_is_fixed_static_and_never_executes_providers_or_fzf(self):
        with patch('subprocess.run', side_effect=AssertionError('provider executed')), patch('menu_cli.terminal', return_value=False):
            for mode in ([], ['--print'], ['--json']):
                code, out, err = self.invoke(*mode)
                self.assertEqual((code, err), (0, '')); self.assertIn('keys', out)
            doc = json.loads(self.invoke('--json')[1])
            self.assertEqual((doc['schema'], doc['menu'], doc['title']), (1, 'dots', 'Dots menu'))
            self.assertEqual([r['id'] for r in doc['items']], 'projects wttr todo bak bookmarks www config clipboard cleanup fonts keys tmux files git theme anodize blastoff pkgs debug profile wiki env'.split())
            for item in doc['items']:
                self.assertEqual(set(item), {'id','label','description','available','reason'})
            self.assertEqual([r['id'] for r in json.loads(self.invoke('--json','--query','anodize')[1])['items']], ['anodize'])

    def test_downloaded_fonts_availability_and_literal_popup_handoff(self):
        from menus import dots_argv
        action=next(a for a in menu_cli.actions('fonts') if a.id=='downloaded')
        context=object()
        with patch('subprocess.run',side_effect=AssertionError('availability executed a provider')):
            for windows in (False,True):
                menu=menu_cli.launcher(self.root,family='fonts',windows=windows)
                row=next(e for e in menu.entries if e.id=='downloaded')
                self.assertTrue(row.available,row.reason)
                self.assertEqual(row.reason,'')
        for windows in (False,True):
            def frontend(arguments,*,root):return dots_argv(arguments,root=root,windows=windows)
            with patch('menu_cli.dots_argv',side_effect=frontend),patch('menu_cli.run_action',return_value=130) as run:
                self.assertFalse(menu_cli.invoke(self.root,action,context))
            self.assertEqual(run.call_args.args[0],dots_argv(['fonts','browse','--downloaded'],root=self.root,windows=windows))
            self.assertEqual(run.call_args.kwargs['kind'],'popup')
            self.assertIs(run.call_args.kwargs['context'],context)
        (self.root/'bin/dots-fonts-browse').unlink()
        for windows in (False,True):
            row=menu_cli.entry(self.root,action,windows=windows)
            self.assertFalse(row.available)
            self.assertEqual(row.reason,'Command is missing from this checkout')

    def test_font_configuration_availability_and_literal_handoff(self):
        from menus import dots_argv
        action=next(a for a in menu_cli.actions('fonts') if a.id=='configuration')
        for windows in (False,True):
            with patch('subprocess.run',side_effect=AssertionError('configuration availability executed a child')):
                self.assertTrue(menu_cli.entry(self.root,action,windows=windows).available)
            def frontend(arguments,*,root):return dots_argv(arguments,root=root,windows=windows)
            with patch('menu_cli.dots_argv',side_effect=frontend),patch('menu_cli.run_action',return_value=130) as run:
                self.assertFalse(menu_cli.invoke(self.root,action,None))
            self.assertEqual(run.call_args.args[0],dots_argv(['config','browse','--query','fonts'],root=self.root,windows=windows))
            self.assertEqual(run.call_args.kwargs['kind'],'popup')

    def test_wiki_configuration_availability_and_literal_handoff(self):
        from menus import dots_argv
        action=next(a for a in menu_cli.actions('wiki') if a.id=='configuration')
        for windows in (False,True):
            with patch('subprocess.run',side_effect=AssertionError('configuration availability executed a child')):
                self.assertTrue(menu_cli.entry(self.root,action,windows=windows).available)
            def frontend(arguments,*,root):return dots_argv(arguments,root=root,windows=windows)
            with patch('menu_cli.dots_argv',side_effect=frontend),patch('menu_cli.run_action',return_value=130) as run:
                self.assertFalse(menu_cli.invoke(self.root,action,None))
            self.assertEqual(run.call_args.args[0],dots_argv(['config','browse','--query','wiki'],root=self.root,windows=windows))
            self.assertEqual(run.call_args.kwargs['kind'],'popup')

    def test_action_map_uses_existing_safe_routes(self):
        expected = {
            'tmux': [('sessions','menu tmux sessions','','session'),('keys','menu tmux keys','--browse','popup')],
            'files': [('browse','files browse','','terminal'), ('install','files install','','terminal'),
                      ('backups','bak browse','','terminal'), ('uninstall','files uninstall','','terminal'),
                      ('add','files add','','terminal'), ('find','files find','','terminal'),
                      *[(n,'files '+n,'-i','terminal') for n in ('relink','prune','sync')],
                      *[(n,'files '+n,'','output') for n in ('list','history','sources')]],
            'git': [('status','git status','','output'),('info','git info','','output'),('submodules','git submodules','','submenu'),('wiki','git wiki','','submenu'),('publish','git publish','--all','terminal'),('sync','git sync','','sync')],
            'git/submodules': [('list','git submodules','','output'),('info','git submodules info','','output'),('status','git submodules status','','output')],
            'git/wiki': [('status','git wiki status','','output'),('info','git wiki info','','output'),('publish','git wiki publish','--all','terminal'),('sync','git wiki sync','','sync')],
            'theme': [('show','theme colors','','output'),('styles','theme colors','styles','output'),('syntax','theme colors','syntax','output'),('list','theme list','','output'),('switcher','theme switcher','','terminal'),('files','theme files browse','','terminal'),('backgrounds','theme bg switcher','','terminal'),('plugins','theme plugins','','submenu')],
            'theme/plugins': [(n,'theme plugins '+n,'','output') for n in ('list','doctor')],
            'anodize': [(n,'anodize '+n,'--interactive --logo=text --logo-layout=base' if n in ('preview','extract') else '--interactive','document' if n in ('preview','extract') else 'terminal') for n in ('create','extract','patina','edit','preview','apply')]+[('list','anodize list','','output')],
            'debug': [(n,'debug '+n,'','output') for n in ('check','startup','path','cache')]+[('demos','debug demo','','submenu')],
            'debug/demo': [(n,'debug demo',n,'terminal') for n in ('progress','spinner')]+[
                (n+'-presets','debug '+n,'','terminal') for n in ('progress','spinner','progbar')]+[
                ('sample-help' if n=='help' else n,'debug demo',n+' --static','output') for n in ('pkgs','git','files','messages','help','all')]+[
                (n+'-static','debug demo',n+' --static','output') for n in ('progress','spinner')],
            'profile': [(n,'profile '+n,'','output') for n in ('show','list','paths','layers','files','commands','env','check')]+[
                ('check-all','profile check','--all','output'),
                *[(n,'profile '+n,'--pick','terminal') for n in ('create','edit','activate')],
                ('deactivate','profile deactivate','','terminal')],
            'wiki': [('browse','wiki browse','','popup'),('search','wiki browse','','wiki-search'),('list','wiki list','','output'),('check','wiki check','','output'),('markdown-viewer','config set','cli.markdown_viewer','popup'),('configuration','config browse','--query wiki','popup')],
        }
        expected['blastoff'] = [('pick','blastoff pick','','terminal'),('current','blastoff current','','output'),
            ('list','blastoff theme list','','output'),('edit','blastoff theme edit','','terminal'),
            ('save','blastoff theme save','','terminal'),('modules','blastoff module show','','terminal'),
            ('backups','blastoff backup list','','output'),('doctor','blastoff doctor','','output')]
        expected['pkgs'] = [(n,'pkgs '+n,'','terminal') for n in ('search','install','uninstall')]+[
            ('list','pkgs list','--installed','output'),('upgrade','pkgs upgrade','','package'),
            ('upgradable','pkgs upgrade','--list','output'),('cleanup','pkgs cleanup','','terminal'),
            ('refresh','pkgs refresh','','terminal'),('export','pkgs export','','package'),
            ('update-manifest','pkgs export','--update','package')]+[(n,'pkgs '+n,'','package') for n in ('manifest','restore')]+[
            ('configuration','config browse','--query pkgs','popup')]+[
            (n,'pkgs '+n,'','output') for n in ('managers','doctor')]
        for family, rows in expected.items():
            self.assertEqual([(a.id,' '.join(a.route),' '.join(a.options),a.kind) for a in menu_cli.actions(family)[:-1]], rows)
            self.assertEqual(menu_cli.actions(family)[-1].id, 'help')
            for action in menu_cli.actions(family):
                # Reviewed package flows have their own approval tests in
                # test_pkgs_integration; they are not direct terminal actions.
                if action.kind in ('submenu','session','sync','package','wiki-search'): continue
                with patch('menu_cli.run_action', return_value=0) as run:
                    self.assertFalse(menu_cli.invoke(self.root,action,None))
                self.assertEqual(run.call_args.args[0][-len(action.route+action.options):],list(action.route+action.options))
                self.assertEqual(run.call_args.kwargs['kind'],action.kind)
                self.assertNotIn('--yes',run.call_args.args[0])

    def test_wiki_search_literal_query_and_cancellation(self):
        action=next(a for a in menu_cli.actions('wiki') if a.id=='search')
        query='--leading nvim themes $(touch sentinel)'
        with patch('menu_input.prompt',return_value=query), patch('menu_cli.run_action') as run:
            self.assertFalse(menu_cli.invoke(self.root,action,None))
        self.assertEqual(run.call_args.args[0][-3:],['wiki','browse','--query='+query])
        self.assertEqual(run.call_args.kwargs['kind'],'popup')
        with patch('menu_input.prompt',return_value=None), patch('menu_cli.run_action') as run:
            self.assertFalse(menu_cli.invoke(self.root,action,None));run.assert_not_called()

    def test_www_family_and_shortcut_use_public_routes_on_both_frontends(self):
        from menus import dots_argv
        groups = {a.id: a for a in menu_cli.actions()}
        self.assertEqual(groups['www'].submenu, 'www')
        family = {a.id: a for a in menu_cli.actions('www')}
        self.assertEqual(list(family), ['current', 'open', 'search', 'bookmarks', 'add-bookmark', 'edit-bookmark', 'help'])
        self.assertIs(family['bookmarks'], groups['bookmarks'])
        self.assertFalse({'add-bookmark', 'edit-bookmark'}.intersection(groups))
        self.assertEqual(family['help'].route, ('help', 'www'))
        query = '--literal "two words" $(touch sentinel) & 雪'
        url = 'https://example.org/doc?path=a%20b&x=1'
        cases = (
            (family['current'], '', '', ['www'], 'terminal'),
            (family['open'], 'Open HTTPS URL', url, ['www', '--open', '--', url], 'terminal'),
            (family['search'], 'Search Google', query, ['www', '--search', '--', query], 'terminal'),
            (family['bookmarks'], '', '', ['www', 'bookmarks', '--pick'], 'popup'),
            (groups['bookmarks'], '', '', ['www', 'bookmarks', '--pick'], 'popup'),
            (family['edit-bookmark'], '', '', ['www', 'bookmarks', 'edit'], 'popup'),
        )
        for windows in (False, True):
            context = None if windows else object()
            def frontend(arguments, *, root):
                return dots_argv(arguments, root=root, windows=windows)
            for action, title, response, words, kind in cases:
                with self.subTest(windows=windows, action=action.id), \
                        patch('menu_cli.dots_argv', side_effect=frontend), \
                        patch('menu_input.prompt', return_value=response) as prompt, \
                        patch('menu_cli.run_action', return_value=0) as run:
                    self.assertTrue(menu_cli.entry(self.root, action, windows=windows).available)
                    self.assertFalse(menu_cli.invoke(self.root, action, context))
                    run.assert_called_once()
                    self.assertEqual(run.call_args.args, (frontend(words, root=self.root),))
                    self.assertEqual(run.call_args.kwargs['kind'], kind)
                    self.assertIs(run.call_args.kwargs['context'], context)
                    if title:
                        prompt.assert_called_once_with('', title, context, back=True)
                    else:
                        prompt.assert_not_called()

    def test_add_bookmark_prompts_and_routes_on_both_frontends(self):
        from menus import dots_argv
        action = next(action for action in menu_cli.actions('www') if action.id == 'add-bookmark')
        self.assertEqual(action.label, 'add bookmark')
        bare = 'example.org/path?x=1&y=2'
        for windows in (False, True):
            context = None if windows else object()
            def frontend(arguments, *, root):
                return dots_argv(arguments, root=root, windows=windows)
            for name, icon in (('--help', '-'), ("  雪's $(touch sentinel)  ", '★'), ('', ''), (' \t ', ' ')):
                with self.subTest(windows=windows, name=name, icon=icon), \
                        patch('menu_cli.dots_argv', side_effect=frontend), \
                        patch('menu_input.prompt', side_effect=[bare, name, icon]) as prompt, \
                        patch('menu_cli.run_action', return_value=0) as run:
                    self.assertFalse(menu_cli.invoke(self.root, action, context))
                    self.assertEqual([call.args for call in prompt.call_args_list],
                                     [('', title, context) for title in
                                      ('Bookmark URL (HTTPS)', 'Bookmark name (optional)', 'Bookmark icon (blank for automatic)')])
                    self.assertTrue(all(call.kwargs.get('back') for call in prompt.call_args_list))
                    expected = ['www', 'bookmarks', '--add', 'https://' + bare]
                    if name.strip():
                        expected.append('--name=' + name)
                    if icon.strip():
                        expected.append('--icon=' + icon)
                    run.assert_called_once()
                    self.assertEqual(run.call_args.args, (frontend(expected, root=self.root),))
                    self.assertEqual(run.call_args.kwargs['kind'], 'output')
                    self.assertIs(run.call_args.kwargs['context'], context)

    def test_edit_bookmark_validation_reader_and_launcher_start_failure(self):
        context = object()
        for action, code, messages in ((menu_cli.EDIT_BOOKMARK, 2, 0),
                                        (menu_cli.EDIT_BOOKMARK, 127, 1),
                                        (menu_cli.BOOKMARK_PICKER, 2, 1)):
            with self.subTest(action=action.id, code=code), \
                    patch('menu_cli.run_action', return_value=code), patch('menu_cli.show_message') as show:
                self.assertFalse(menu_cli.invoke(self.root, action, context))
                self.assertEqual(show.call_count, messages)
                if messages:
                    self.assertIs(show.call_args.kwargs['context'], context)
                    self.assertEqual(show.call_args.kwargs['code'], code)

    def test_add_bookmark_invalid_url_or_cancel_never_saves(self):
        cases = (
            (['http://example.org'], True), ([''], True), (['  '], True),
            (['two words'], True), ([SelectionEvent('back')], False), ([None], False),
            (['example.org', SelectionEnded(130)], False),
            (['example.org', EOFError()], False), (['example.org', None], False),
            (['example.org', 'Example', SelectionEvent('back')], False),
            (['example.org', '', None], False), (['example.org', 'Example', KeyboardInterrupt()], False),
        )
        for answers, invalid in cases:
            with self.subTest(answers=answers), \
                    patch('menu_cli.choose', side_effect=[Entry('www', 'www'), Entry('add-bookmark', 'add bookmark'),
                                                          SelectionEnded(130)]) as choose, \
                    patch('menu_input.prompt', side_effect=answers) as prompt, \
                    patch('menu_cli.show_message') as message, patch('menu_cli.run_action') as run:
                self.assertEqual(self.invoke('--browse')[0], 130)
                self.assertEqual([call.args[0].id for call in choose.call_args_list],
                                 ['dots', 'dots:www', 'dots:www'])
                self.assertEqual(prompt.call_count, len(answers))
                self.assertEqual(message.call_count, int(invalid))
                run.assert_not_called()
                self.assertFalse((self.root/'bookmarks.json').exists())

    def test_www_blank_or_cancelled_prompt_returns_to_family(self):
        for action in ('open', 'search'):
            for answer in (None, '', ' \t ', SelectionEnded(130), SelectionEvent('back'), EOFError(), KeyboardInterrupt()):
                visits = []
                selections = iter((Entry('www', 'www'), Entry(action, action), SelectionEnded(130)))
                def select(menu, **kwargs):
                    visits.append(menu.id)
                    result = next(selections)
                    if isinstance(result, SelectionEnded):
                        raise result
                    return result
                with self.subTest(action=action, answer=answer), \
                        patch('menu_cli.choose', side_effect=select), \
                        patch('menu_input.prompt', return_value=answer,
                              side_effect=answer if isinstance(answer, BaseException) else None), \
                        patch('menu_cli.run_action') as run:
                    self.assertEqual(self.invoke('--browse')[0], 130)
                    self.assertEqual(visits, ['dots', 'dots:www', 'dots:www'])
                    run.assert_not_called()

    def test_navigation_preserves_queries_context_help_and_workflow_return(self):
        visits=[]
        def select(menu, **kwargs):
            visits.append((menu.id, kwargs['query']))
            self.assertTrue(kwargs['compact'])
            self.assertTrue(kwargs['preserve_row_styles'])
            self.assertEqual(kwargs['prompt'], 'dots·files' if menu.id=='dots:files' else 'dots')
            if menu.id == 'dots':
                self.assertEqual([e.label for e in menu.entries],
                     'anodize backups blastoff bookmarks cleanup clipboard config debug env files fonts git keys pkgs profile projects theme tmux todo weather wiki www'.split())
            else:
                self.assertEqual([e.id for e in menu.entries],
                                 ['browse', 'install', 'backups', 'uninstall', 'add', 'find',
                                  'relink', 'prune', 'sync', 'list', 'history', 'sources', 'help'])
            step=len(visits)
            if step==1:
                kwargs['navigation']['query']='fil'; return Entry(next(e.id for e in menu.entries if e.label=='files'),'inert $(touch sentinel)')
            if step==2:
                kwargs['navigation']['query']='li'; return Entry('list','inert')
            if step==3: raise SelectionEvent('help')
            if step==4: raise SelectionEvent('back')
            raise SelectionEvent('back')
        with patch('menu_cli.choose',side_effect=select), patch('menu_cli.run_action',return_value=7) as run:
            self.assertEqual(self.invoke('--browse','--query','initial')[0],130)
        self.assertEqual(visits,[('dots','initial'),('dots:files',''),('dots:files','li'),('dots:files','li'),('dots','fil')])
        self.assertEqual([c.args[0][-2:] for c in run.call_args_list],[['files','list'],['help','files']])
        self.assertFalse((self.home/'sentinel').exists())

    def test_sync_requires_successful_review_and_explicit_confirmation(self):
        from menu_pager import OutputResult
        for family in ('git', 'git/wiki'):
            action = next(a for a in menu_cli.actions(family) if a.id == 'sync')
            for result in (OutputResult(7,True), OutputResult(0,False), OutputResult(130,False)):
                with patch('menu_cli.review_output',return_value=result), patch('menu_cli.choose') as confirm, patch('menu_cli.run_action') as run:
                    self.assertFalse(menu_cli.invoke(self.root,action,None))
                    confirm.assert_not_called();run.assert_not_called()
            for selection in (None, Entry('cancel','Cancel'), Entry('sync','inert $(touch sentinel)')):
                with patch('menu_cli.review_output',return_value=OutputResult(0,True)) as preview, patch('menu_cli.choose',return_value=selection) as confirm, patch('menu_cli.run_action',return_value=0) as run:
                    self.assertFalse(menu_cli.invoke(self.root,action,None))
                self.assertEqual(preview.call_args.args[0][-len(action.route)-1:],[*action.route,'--dry-run'])
                self.assertEqual(confirm.call_args.args[0].entries[0].id,'cancel')
                if selection and selection.id=='sync':
                    self.assertEqual(run.call_args.args[0][-len(action.route):],list(action.route))
                    self.assertEqual(run.call_args.kwargs['kind'],'terminal')
                    self.assertFalse(set(run.call_args.args[0]) & {'--yes','--all','--remote','--init'})
                else: run.assert_not_called()
            with patch('menu_cli.review_output',return_value=OutputResult(0,True)), patch('menu_cli.choose',side_effect=SelectionEnded(130)), patch('menu_cli.run_action') as run:
                with self.assertRaises(SelectionEnded):menu_cli.invoke(self.root,action,None)
                run.assert_not_called()

    def test_git_unavailable_without_executing_any_provider(self):
        real_which = shutil.which
        with patch('menu_cli.shutil.which',side_effect=lambda n:None if n=='git' else real_which(n)), patch('subprocess.run',side_effect=AssertionError('Git executed')):
            self.assertFalse(next(e for e in menu_cli.launcher(self.root).entries if e.id=='git').available)
            self.assertFalse(menu_cli.entry(self.root,menu_cli.actions('git')[0]).available)

    def test_session_success_exits_other_outcomes_return_and_ctrl_c_exits(self):
        from menu_sessions import SessionOutcome
        for outcome in (SessionOutcome(True,0),SessionOutcome(message='No tmux sessions available.'),SessionOutcome(True,7),SelectionEnded(130),ValueError('server failed')):
            sequence=[Entry('tmux','tmux'),Entry('sessions','sessions'),SelectionEnded(130)]
            with patch('menu_cli.choose',side_effect=sequence), patch('menu_sessions.browse', side_effect=outcome if isinstance(outcome,Exception) else None, return_value=outcome), patch('menu_cli.show_message') as message:
                code=self.invoke('--browse')[0]
            self.assertEqual(code,0 if outcome==SessionOutcome(True,0) else 130)
            if isinstance(outcome,ValueError) or getattr(outcome,'message','') or getattr(outcome,'code',0): self.assertTrue(message.called)
        with patch('menu_cli.choose',side_effect=[Entry('files','files'),SelectionEnded(130)]), patch('menu_cli.run_action') as run:
            self.assertEqual(self.invoke('--browse')[0],130);run.assert_not_called()

    def test_windows_keeps_tmux_visible_and_both_action_frontends(self):
        from menus import dots_argv
        entries = {e.id:e for e in menu_cli.launcher(self.root, windows=True).entries}
        self.assertFalse(entries['tmux'].available); self.assertIn('native Windows', entries['tmux'].reason)
        for family in ('', *menu_cli.FAMILIES):
            for action in menu_cli.actions(family):
                for windows in (False, True):
                    with self.subTest(family=family, action=action.id, windows=windows):
                        argv = dots_argv([*action.route,*action.options],root=self.root,windows=windows)
                        prefix = [sys.executable,'-B',str(self.root/'lib/dots/cli.py')] if windows else [str(self.root/'bin/dots')]
                        self.assertEqual(argv, [*prefix, *action.route, *action.options])

    def test_unavailable_and_failed_workflows_show_reason_then_return(self):
        (self.root/'bin/dots-theme-switcher').unlink()
        with patch('menu_cli.choose',side_effect=[Entry('theme','theme'),Entry('switcher','switcher'),SelectionEvent('back'),SelectionEvent('back')]), patch('menu_cli.show_message') as message, patch('menu_cli.run_action') as run:
            self.assertEqual(self.invoke('--browse')[0],130)
            run.assert_not_called(); self.assertIn('missing',message.call_args.args[0])
        with patch('menu_cli.choose',side_effect=[Entry('keys','keys'),SelectionEvent('back')]), patch('menu_cli.run_action',return_value=7), patch('menu_cli.show_message') as message:
            self.assertEqual(self.invoke('--browse')[0],130); self.assertEqual(message.call_args.kwargs['code'],7)

    def test_metadata_longest_prefix_and_both_frontends(self):
        from command_metadata import resolve
        for route in (['menu'],['menu','tmux','keys'],['menu','tmux','sessions']):
            stem,path,count=resolve([self.root/'bin'],[*route,'--json'])
            self.assertEqual((stem,count),('-'.join(route),len(route)))
        env=dict(self.env,DOTS=str(self.root))
        fronts=[[sys.executable,'-B',str(self.root/'lib/dots/cli.py')]]
        if os.name!='nt':fronts.insert(0,[str(self.root/'bin/dots')])
        for front in fronts:
            def call(*args):
                p=subprocess.run([*front,*args],env=env,capture_output=True,text=True,timeout=20)
                self.assertEqual(p.returncode,0,p.stderr);return p.stdout
            self.assertIn('--client',call('menu','--help'))
            items = json.loads(call('menu','--json'))['items']
            self.assertEqual([item['id'] for item in items], [action.id for action in menu_cli.ACTIONS])
            self.assertTrue(next(item for item in items if item['id'] == 'bookmarks')['available'])
            complete=['__complete','bash','2','--','dots'] if len(front)==1 else ['__complete']
            self.assertIn('--query',call(*complete,'menu','--q'))
            self.assertIn('menu tmux sessions',call('help','menu'))

    def test_missing_fzf_falls_back_and_key_data_ignores_private_context(self):
        real_which=shutil.which
        with patch('menu_cli.terminal',return_value=True),patch('menus.terminal',return_value=True), \
                patch('shutil.which',side_effect=lambda name: None if name=='fzf' else real_which(name)), \
                patch('menu_cli.run_action',side_effect=AssertionError('action')):
            code,out,err=self.invoke('--browse')
            self.assertEqual(code,0);self.assertIn('keys',out);self.assertIn('FZF unavailable',err)
        import keys_cli
        with patch.dict(os.environ,DOTS_MENU_CONTEXT='/absent/private/request'), \
                patch('keys_cli.collect',return_value=dict(rows=[],coverage=[])),redirect_stdout(io.StringIO()):
            self.assertEqual(keys_cli.main(['tmux','--json']),0)
            self.assertEqual(keys_cli.main(['tmux','--print']),0)


class NativeLauncher(NativeMenuFixture):
    terminal_features = 'xterm*:RGB'

    def setUp(self):
        super().setUp(); self.root=checkout(self.base)
        self.env['DOTS']=str(self.root)
        self.env['PATH']=str(self.root/'bin')+os.pathsep+self.env['PATH']
        os.environ.update(DOTS=str(self.root),PATH=self.env['PATH'])
        self.control('set-environment','-g','DOTS',str(self.root))
        self.control('set-environment','-g','PATH',self.env['PATH'])
        self.cwd=self.home / "work ü ' $(touch sentinel);";self.cwd.mkdir()
        # Change the owned pane's cwd so the real shortcut must carry it safely.
        self.control('send-keys','-t',self.pane,'cd -- '+shlex.quote(str(self.cwd)),'Enter')
        self.drain(self.first[1]);self.drain(self.second[1])
        config=ROOT/'config/tmux/tmux.conf'
        bindings=[line for line in config.read_text().splitlines() if line.startswith((
            'bind -N "Open Dots menu"', 'bind -N "Choose tmux session"', 'bind -N "Browse keybinding categories"'))]
        self.assertEqual(len(bindings),3)
        path=self.base/'shortcuts.conf';path.write_text('\n'.join(bindings)+'\n')
        self.control('source-file',str(path))

    def picker(self, query=''):
        return self.worker("import os,sys;from menu_cli import main;sys.exit(main(['--browse','--client',os.environ['CLIENT'],'--query',os.environ['QUERY']]))",QUERY=query)

    def choose(self, text):
        os.write(self.first[1],text.encode());time.sleep(.3);os.write(self.first[1],b'\r')

    def choose_www_action(self, label):
        process = self.picker('^www$')
        self.receive(self.first[1], b'dots:')
        os.write(self.first[1], b'\r')
        self.receive(self.first[1], 'dots·www:'.encode())
        self.choose(label)
        return process

    def test_www_submenu_prompts_and_current_directory_at_three_widths(self):
        from menu_tmux import TmuxContext
        record = self.base / 'browser-arguments.json'
        # Replace only the owned fixture's browser route; the dispatcher and all
        # three menu and prompt hosts run normally on the private server.
        (self.root/'bin/dots-www').write_text(
            '#!' + sys.executable + '\n# dots:summary=Open a fixture address\n'
            'import json, os, sys\nfrom pathlib import Path\n'
            'Path(' + repr(str(record)) + ').write_text(json.dumps([os.getcwd(), sys.argv[1:]]))\n')
        url = 'https://example.org/docs?x=a%20b&y=2'
        search = '--draft "snow" $(touch sentinel) & café'
        prompt = 'dots·www:'.encode()
        cases = (
            (40, 'current', None, []),
            (80, 'open URL', b'HTTPS', ['--open', '--', url]),
            (120, 'search', b'Search', ['--search', '--', search]),
        )
        for width, query, input_header, expected in cases:
            with self.subTest(width=width, query=query):
                self.fcntl.ioctl(self.first[1], self.termios.TIOCSWINSZ,
                                 self.struct.pack('HHHH', 24, width, 0, 0))
                context = TmuxContext.capture(client=self.first[2])
                deadline = time.monotonic() + 3
                while context.verify() != (width, 24) and time.monotonic() < deadline:
                    time.sleep(.05)
                self.assertEqual(context.verify(), (width, 24))
                self.drain(self.first[1])
                self.drain(self.second[1])
                process = self.worker(
                    "import os,sys; os.chdir(os.environ['WORKDIR']); from menu_cli import main; "
                    "sys.exit(main(['--browse','--client',os.environ['CLIENT'],'--query','^www$']))",
                    WORKDIR=str(self.cwd))
                self.receive(self.first[1], b'dots:')
                os.write(self.first[1], b'\r')
                self.receive(self.first[1], prompt)
                self.assertNotIn(prompt, self.drain(self.second[1]))
                os.write(self.first[1], query.encode())
                time.sleep(.15)
                self.control('refresh-client', '-t', self.first[2])
                self.receive(self.first[1], b'1/7')
                os.write(self.first[1], b'\r')
                if input_header:
                    self.receive(self.first[1], input_header)
                    self.assertNotIn(input_header, self.drain(self.second[1]))
                    os.write(self.first[1], expected[-1].encode() + b'\r')
                deadline = time.monotonic() + 10
                while not record.exists() and time.monotonic() < deadline:
                    time.sleep(.05)
                self.assertTrue(record.exists(), self.drain(self.first[1])[-1200:])
                self.control('refresh-client', '-t', self.first[2])
                self.receive(self.first[1], prompt)
                self.assertEqual(json.loads(record.read_text()), [str(self.cwd), expected])
                record.rename(self.base / f'opened-{width}.json')
                self.assertFalse((self.cwd/'sentinel').exists())
                self.assertNotIn(prompt, self.drain(self.second[1]))
                os.write(self.first[1], b'\x1b')
                self.receive(self.first[1], b'dots:')
                os.write(self.first[1], b'\x1b')
                output, error = process.communicate(timeout=15)
                self.assertEqual(process.returncode, 130, output + error)

    def test_add_bookmark_saves_unnamed_address_on_invoking_client(self):
        bare = 'example.org/unnamed?x=a%20b&y=2'
        catalog = self.root / 'bookmarks.json'
        existing = {'url': 'https://example.org/first', 'name': 'Existing'}
        before = json.dumps({'schema': 1, 'bookmarks': [existing]}).encode()
        catalog.write_bytes(before)
        process = self.choose_www_action('add bookmark')
        self.receive(self.first[1], b'HTTPS')
        self.assertNotIn(b'HTTPS', self.drain(self.second[1]))
        os.write(self.first[1], bare.encode() + b'\r')
        self.receive(self.first[1], b'optional')
        self.assertNotIn(b'optional', self.drain(self.second[1]))
        self.assertEqual(catalog.read_bytes(), before)
        os.write(self.first[1], b'\r')
        self.receive(self.first[1], b'icon')
        self.assertNotIn(b'automatic', self.drain(self.second[1]))
        self.assertEqual(catalog.read_bytes(), before)
        os.write(self.first[1], b'\r')
        self.receive(self.first[1], b'Back q')
        self.assertNotIn(b'Back q', self.drain(self.second[1]))
        self.assertEqual(json.loads(catalog.read_bytes()),
                         {'schema': 1, 'bookmarks': [existing, {'url': 'https://' + bare}]})
        receipt, = (self.home/'state/dots/backups').glob('*.json')
        self.control('refresh-client', '-t', self.first[2])
        reader = self.receive(self.first[1], receipt.stem.encode())
        self.assertIn(b'Bookmark saved', reader)
        self.assertIn(b'dots files undo ' + receipt.stem.encode(), reader)
        self.assertNotIn(receipt.stem.encode(), self.drain(self.second[1]))
        os.write(self.first[1], b'q')
        self.receive(self.first[1], 'dots·www:'.encode())
        os.write(self.first[1], b'\x1b')
        self.receive(self.first[1], b'dots:')
        os.write(self.first[1], b'\x03')
        output, error = process.communicate(timeout=15)
        self.assertEqual(process.returncode, 130, output + error)

    def test_edit_bookmark_prompts_and_undo_receipt_stay_on_invoking_client(self):
        catalog = self.root / 'bookmarks.json'
        old = {'url': 'https://example.org/original', 'name': 'Orchid', 'icon': '★'}
        other = {'url': 'https://example.org/unrelated', 'name': 'Another'}
        before = json.dumps({'schema': 1, 'bookmarks': [old, other]}).encode()
        catalog.write_bytes(before)
        process = self.choose_www_action('edit bookmark')
        self.receive(self.first[1], b'Orchid')
        self.assertNotIn(b'Orchid', self.drain(self.second[1]))
        self.choose('Orchid')
        self.receive(self.first[1], old['url'].encode())
        os.write(self.first[1], b'\x05\x15https://example.org/discarded\r')
        self.receive(self.first[1], old['name'].encode())
        os.write(self.first[1], b'\x03')
        self.receive(self.first[1], 'dots·www:'.encode())
        self.assertEqual(catalog.read_bytes(), before)
        self.assertFalse(list((self.home/'state/dots/backups').glob('*.json')))
        os.write(self.first[1], b'\r')
        self.receive(self.first[1], old['name'].encode())
        self.choose('Orchid')
        new_url = 'https://example.org/edited?q=one&y=two'
        new_name = 'Edited orchid'
        new_icon = '◆'
        for initial, replacement in ((old['url'], new_url), (old['name'], new_name), (old['icon'], new_icon)):
            needle = initial.encode()
            self.receive(self.first[1], needle)
            self.assertNotIn(needle, self.drain(self.second[1]))
            self.assertEqual(catalog.read_bytes(), before)
            # Ctrl-E then Ctrl-U replaces the prefilled input in Gum/readline.
            os.write(self.first[1], b'\x05\x15' + replacement.encode() + b'\r')
        self.receive(self.first[1], b'Back q')
        self.assertNotIn(b'Back q', self.drain(self.second[1]))
        rows = json.loads(catalog.read_bytes())['bookmarks']
        self.assertEqual(len(rows), 2)
        self.assertIn({'url': new_url, 'name': new_name, 'icon': new_icon}, rows)
        self.assertIn(other, rows)
        receipt, = (self.home/'state/dots/backups').glob('*.json')
        self.control('refresh-client', '-t', self.first[2])
        reader = self.receive(self.first[1], receipt.stem.encode())
        self.assertIn(b'Bookmark updated', reader)
        self.assertIn(b'dots files undo ' + receipt.stem.encode(), reader)
        self.assertNotIn(receipt.stem.encode(), self.drain(self.second[1]))
        os.write(self.first[1], b'q')
        self.receive(self.first[1], 'dots·www:'.encode())
        os.write(self.first[1], b'\x1b')
        self.receive(self.first[1], b'dots:')
        os.write(self.first[1], b'\x03')
        output, error = process.communicate(timeout=15)
        self.assertEqual(process.returncode, 130, output + error)

    def test_saved_label_and_icon_styles_follow_focus(self):
        from platform_info import detect
        platform = detect(env=self.env)['platform']
        profile = self.root/'profiles'/platform
        profile.mkdir(parents=True)
        (profile/'profile.json').write_text(json.dumps(dict(schema=1, id=platform)))
        self.env.update(DOTS_COLOR='always', DOTS_ICONS='always', COLORTERM='truecolor')
        defaults = self.root/'default'
        defaults.mkdir()
        config=json.loads((ROOT/'default/config.json').read_bytes())
        config['icons']['menu'].update(anodize='A',bak='B')
        config['menu']['colors'].update(icon={'fg':'#123456'},label={'fg':'#abcdef'})
        (defaults/'config.json').write_text(json.dumps(config))
        for field in ('label.bold', 'icon.dim'):
            saved = subprocess.run([str(self.root/'bin/dots'), 'config', 'set', 'menu.colors.'+field, 'true'],
                                   env=self.env, capture_output=True, text=True, timeout=20)
            self.assertEqual(saved.returncode, 0, saved.stdout+saved.stderr)

        theme = Path(self.env['XDG_STATE_HOME'])/'dots/current/theme'
        theme.mkdir(parents=True)
        (theme/'fzf.sh').write_text('export _FZF_COLORS_="fg:regular,fg+:strip:#cba6f7:bold,bg+:#45475a"\n')
        process = self.picker()
        for focused, other in ((b'anodize', b'backups'), (b'backups', b'anodize')):
            if focused == b'backups':
                os.write(self.first[1], b'\x1b[B')
            # The focused label inherits the selection background after the icon's reset.
            focus_style = b'\x1b[48;2;69;71;90m\x1b[1m' + focused
            self.receive(self.first[1], focus_style)
            self.control('refresh-client', '-t', self.first[2])
            frame = self.receive(self.first[1], b'blastoff')
            self.assertIn(focus_style, frame)
            self.assertIn(b'\x1b[1m' + other, frame)
            for icon in (b'A', b'B'):
                self.assertIn(b'\x1b[2m' + icon + b' ', frame)
        os.write(self.first[1], b'\x03')
        output, error = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 130, output+error)

    def test_anodize_help_popup_uses_exact_art_after_pipe_capture(self):
        from menu_tmux import TmuxContext
        from menu_pager import ANSI
        palette = Path(self.env['XDG_STATE_HOME'])/'dots/current/theme'
        palette.mkdir(parents=True)
        colors = dict(hint='#102030', info='#e01080', accent='#90a0b0')
        (palette/'palette.json').write_text(json.dumps(dict(colors=colors)))
        (palette/'shell.tsv').write_text(''.join(f'{k}\thex\t{v}\n' for k,v in colors.items()))
        code = "import os;from pathlib import Path;from menu_cli import invoke,help_action;from menu_tmux import TmuxContext;invoke(Path(os.environ['DOTS']),help_action('anodize'),TmuxContext.capture(client=os.environ['CLIENT']))"
        for width in (40,53,80,120):
            self.fcntl.ioctl(self.first[1],self.termios.TIOCSWINSZ,self.struct.pack('HHHH',30,width,0,0))
            for _ in range(30):
                if TmuxContext.capture(client=self.first[2]).verify()==(width,30): break
                time.sleep(.05)
            p=self.worker(code,ANODIZE_LOGO='chafa',ANODIZE_LOGO_LAYOUT='stacked',DOTS_ICONS='never',DOTS_COLOR='always')
            data=self.receive(self.first[1],b'Back q')
            text=ANSI.sub('',data.decode(errors='replace'))
            asset='logo.txt' if width==40 else 'horizontal.txt'
            for line in (ROOT/'plugins/anodize/assets'/asset).read_text().splitlines():
                self.assertIn(line.strip(' \u2800'),text)
            self.assertIn(b'38;2;16;32;48', data)
            self.assertIn(b'38;2;144;160;176', data)
            self.assertNotIn(b'dots anodize',self.drain(self.second[1]))
            self.assertIsNone(p.poll())
            os.write(self.first[1],b'q');out,err=p.communicate(timeout=15)
            self.assertEqual(p.returncode,0,err)

    def test_application_family_handoff_uses_exact_client_and_returns_after_cancel(self):
        for family, runtime, action, query in (
                ('blastoff', 'lib/blastoff.py', 'pick', 'choose theme'),
                ('pkgs', 'main.py', 'install', '^install$')):
            record = self.base / (family+'-handoff.json')
            child = self.root/'plugins'/family/runtime
            child.write_text('import os,json,sys\nfrom pathlib import Path\n'
                             'Path('+repr(str(record))+').write_text(json.dumps(dict(argv=sys.argv[1:],cwd=os.getcwd(),tty=os.isatty(0))))\n'
                             'print("PLUGIN HANDOFF",flush=True)\ninput()\nsys.exit(130)\n')
            code = "import os,sys;os.chdir(os.environ['WORKDIR']);from menu_cli import main;sys.exit(main([os.environ['FAMILY'],'--browse','--client',os.environ['CLIENT'],'--query',os.environ['QUERY']]))"
            p = self.worker(code, FAMILY=family, QUERY=query, WORKDIR=str(self.cwd))
            prompt=('dots·'+family+':').encode()
            self.receive(self.first[1],prompt);os.write(self.first[1],b'\r')
            self.receive(self.first[1],b'PLUGIN HANDOFF')
            self.assertNotIn(b'PLUGIN HANDOFF',self.drain(self.second[1]))
            self.assertEqual(json.loads(record.read_text()),dict(argv=[action],cwd=str(self.cwd),tty=True))
            os.write(self.first[1],b'\r');self.receive(self.first[1],prompt)
            os.write(self.first[1],b'\x03');_,err=p.communicate(timeout=15)
            self.assertEqual(p.returncode,130,err)

    def test_real_shortcuts_open_exact_client_cancel_quietly_and_preserve_cwd(self):
        for key,prompt in ((b'm',b'dots:'),(b's','dots·tmux·sessions'.encode())):
            for cancel in (b'\x1b',b'\x03'):
                self.drain(self.first[1]);self.drain(self.second[1])
                os.write(self.first[1],b'\x02'+key)
                self.receive(self.first[1],prompt)
                self.assertNotIn(prompt,self.drain(self.second[1]))
                os.write(self.first[1],cancel);time.sleep(.2)
                self.assertNotIn(b'returned 130',self.drain(self.first[1]))
                self.assertEqual(self.control('display-message','-p','-t',self.pane,'#{pane_in_mode}').strip(),'0')
        self.assertEqual(self.control('display-message','-p','-t',self.pane,'#{pane_current_path}').strip(),str(self.cwd))
        self.assertFalse((self.home/'sentinel').exists())

    def test_shortcut_session_selection_only_switches_originating_client(self):
        ident=self.control('new-session','-d','-P','-F','#{session_id}','-s','destination',shutil.which('bash'),'--noprofile','--norc').strip()
        os.write(self.first[1],b'\x02s');self.receive(self.first[1],'dots·tmux·sessions'.encode());self.choose('destination')
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            self.drain(self.first[1])
            clients=dict(r.split('\t') for r in self.control('list-clients','-F','#{client_name}\t#{session_id}').splitlines())
            if clients.get(self.first[2])==ident:break
            time.sleep(.05)
        self.assertEqual(clients[self.first[2]],ident);self.assertEqual(clients[self.second[2]],'$0')

    def test_session_cancel_returns_and_selection_closes_launcher(self):
        p=self.picker('^tmux$');self.receive(self.first[1],b'dots:');os.write(self.first[1],b'\r')
        self.receive(self.first[1],'dots·tmux:'.encode());self.choose('sessions')
        self.receive(self.first[1],'dots·tmux·sessions:'.encode());self.assertNotIn('dots·tmux·sessions:'.encode(),self.drain(self.second[1]))
        os.write(self.first[1],b'\x1b');self.receive(self.first[1],'dots·tmux:'.encode())
        os.write(self.first[1],b'\r');self.receive(self.first[1],'dots·tmux·sessions:'.encode())
        self.choose('fixture');out,err=p.communicate(timeout=15)
        self.assertEqual(p.returncode,0,err)
        self.assertFalse(list(self.base.glob('dots-menu-*')))

    def test_keys_shortcut_stays_on_each_client_through_resize_and_mode_change(self):
        from menu_tmux import TmuxContext
        shutil.copytree(ROOT/'default', self.root/'default')
        for platform in ('termux', 'linux', 'wsl'):
            profile = self.root/'profiles'/platform
            profile.mkdir(parents=True)
            (profile/'profile.json').write_text(json.dumps(dict(schema=1, id=platform)))

        def resize(client, columns, lines):
            self.fcntl.ioctl(client[1], self.termios.TIOCSWINSZ, self.struct.pack('HHHH',lines,columns,0,0))
            context = TmuxContext.capture(client=client[2])
            for _ in range(30):
                if context.verify() == (columns, lines):
                    return
                time.sleep(.05)
            self.fail('client did not resize')

        for client, other, size, resized in (
                (self.first, self.second, (50,23), (40,12)),
                (self.second, self.first, (120,30), (80,18))):
            master = client[1]
            def only_here(marker):
                self.receive(master, marker)
                self.assertNotIn(marker, self.drain(other[1]))
            resize(client, *size)
            self.drain(master);self.drain(other[1])
            os.write(master, b'\x02?')
            # The blank after Enter: may be a cursor movement on redraw.
            only_here(b'open')
            os.write(master, b'tmux');time.sleep(.25);os.write(master, b'\r')
            only_here(b'tmux:')
            os.write(master,b'\x1bm')
            only_here(b'modes:')
            resize(client, *resized)
            os.write(master,b'prefix');time.sleep(.25);os.write(master,b'\r')
            only_here('tmux·prefix:'.encode())
            os.write(master, b'\x03');time.sleep(.3)
            self.assertEqual(self.control('display-message','-p','-t',self.pane,'#{pane_in_mode}').strip(),'0')

    def test_keys_cancel_returns_to_root_with_query(self):
        p=self.picker('^keys$');self.receive(self.first[1],b'dots:');os.write(self.first[1],b'\r')
        # Tmux may encode the header's space as CSI cursor movement on redraw.
        header=self.receive(self.first[1],b'open');self.assertIn(b'Enter:',header)
        self.choose('tmux');self.receive(self.first[1],b'tmux:')
        self.assertNotIn(b'tmux:',self.drain(self.second[1]))
        os.write(self.first[1],b'\x1bm');self.receive(self.first[1],b'modes:')
        self.assertNotIn(b'modes:',self.drain(self.second[1]))
        self.choose('prefix');self.receive(self.first[1],'tmux·prefix:'.encode())
        self.assertNotIn('tmux·prefix:'.encode(),self.drain(self.second[1]))
        os.write(self.first[1],b'\x1bm');self.receive(self.first[1],b'modes:')
        time.sleep(.2);os.write(self.first[1],b'\x1b');self.receive(self.first[1],'tmux·prefix:'.encode())
        time.sleep(.2);os.write(self.first[1],b'\x1b')
        data=self.receive(self.first[1],b'dots:');self.assertIn(b'^keys$',data)
        os.write(self.first[1],b'\x03');out,err=p.communicate(timeout=15)
        self.assertEqual(p.returncode,130,err)

    def test_long_output_scrolls_searches_and_returns_with_cwd_and_status(self):
        result=self.base/'action.json'
        child=self.base/'action.py'
        child.write_text('import os,json,sys\nfrom pathlib import Path\nPath(sys.argv[1]).write_text(json.dumps(os.getcwd()))\nprint("FIRST MARKER")\nfor i in range(200): print("Line",i)\nprint("LAST MARKER")\nsys.exit(7)\n')
        path=self.root/'bin/dots-files-list'
        path.write_text('#!/usr/bin/env bash\n# dots-summary: List fixture files\nexec '+shlex.join([sys.executable,'-B',str(child),str(result)])+'\n')
        os.write(self.first[1],b'\x02m');self.receive(self.first[1],b'dots:');self.choose('^files$')
        self.receive(self.first[1],'dots·files:'.encode());self.choose('^list$')
        data=self.receive(self.first[1],b'Back q');self.assertIn(b'Exit status: 7',data);self.assertIn(b'FIRST MARKER',data)
        self.assertNotIn(b'FIRST MARKER',self.drain(self.second[1]))
        self.assertEqual(json.loads(result.read_text()),str(self.cwd))
        os.write(self.first[1],b'G');self.receive(self.first[1],b'LAST MARKER')
        os.write(self.first[1],b'g');self.receive(self.first[1],b'FIRST MARKER')
        os.write(self.first[1],b'/Line 150\r');self.receive(self.first[1],b'Line 150')
        os.write(self.first[1],b'q');data=self.receive(self.first[1],'dots·files:'.encode());self.assertIn(b'^list$',data)
        os.write(self.first[1],b'\x1b');data=self.receive(self.first[1],b'dots:');self.assertIn(b'^files$',data)
        os.write(self.first[1],b'\x1b');time.sleep(.2)
        self.assertFalse(list(self.base.glob('dots-output-*')))
        self.assertFalse((self.home/'sentinel').exists())

    def test_f1_context_help_and_back_with_no_matches(self):
        p=self.picker('^files$');self.receive(self.first[1],b'dots:');os.write(self.first[1],b'\r')
        self.receive(self.first[1],'dots·files:'.encode());os.write(self.first[1],b'\x1bOP')
        data=self.receive(self.first[1],b'Back q');self.assertIn(b'dots help files',data)
        os.write(self.first[1],b'q');self.receive(self.first[1],'dots·files:'.encode())
        os.write(self.first[1],b'no-such-choice');time.sleep(.2);os.write(self.first[1],b'\x1b')
        self.receive(self.first[1],b'dots:');os.write(self.first[1],b'\x1b')
        out,err=p.communicate(timeout=15);self.assertEqual(p.returncode,130,err)

    def test_git_sync_preview_cancel_default_cancel_and_explicit_apply(self):
        record=self.base/'sync-events'
        child=self.base/'sync.py'
        child.write_text('import sys\nfrom pathlib import Path\np=Path('+repr(str(record))+')\nphase="preview" if "--dry-run" in sys.argv else "apply"\np.write_text((p.read_text() if p.exists() else "")+phase+"\\n")\nprint("SYNC "+phase.upper(),flush=True)\n')
        (self.root/'bin/dots-git-sync').write_text('#!/usr/bin/env bash\n# dots:summary=Fixture sync\nexec '+shlex.join([sys.executable,'-B',str(child)])+' "$@"\n')
        p=self.picker('^git$');self.receive(self.first[1],b'dots:');os.write(self.first[1],b'\r')
        self.receive(self.first[1],'dots·git:'.encode());self.choose('^sync$')
        self.receive(self.first[1],b'Back q');self.control('display-popup','-C','-c',self.first[2])
        self.receive(self.first[1],'dots·git:'.encode());self.assertEqual(record.read_text(),'preview\n')
        os.write(self.first[1],b'\r');self.receive(self.first[1],b'Back q');os.write(self.first[1],b'q')
        self.receive(self.first[1],'dots·git·sync:'.encode());os.write(self.first[1],b'\r')
        self.receive(self.first[1],'dots·git:'.encode());self.assertEqual(record.read_text(),'preview\npreview\n')
        os.write(self.first[1],b'\r');self.receive(self.first[1],b'Back q');os.write(self.first[1],b'q')
        self.receive(self.first[1],'dots·git·sync:'.encode());os.write(self.first[1],b'\x1b[B');time.sleep(.2);os.write(self.first[1],b'\r')
        self.receive(self.first[1],'dots·git:'.encode());self.assertEqual(record.read_text(),'preview\npreview\npreview\napply\n')
        self.assertNotIn(b'SYNC',self.drain(self.second[1]))
        os.write(self.first[1],b'\x03');_,err=p.communicate(timeout=15);self.assertEqual(p.returncode,130,err)

    def test_wiki_fzf_reader_40_80_120_without_gum(self):
        import tempfile
        directory=tempfile.TemporaryDirectory(prefix='dots-wiki-bin-')
        self.addCleanup(directory.cleanup)
        binaries=Path(directory.name)
        for name in ('bash','python3','fzf','less','bat','batcat','tmux','git'):
            path=shutil.which(name)
            if path:(binaries/name).symlink_to(path)
        original=self.worker
        def worker(code,**extra):
            return original(code,**dict(extra,PATH=str(self.root/'bin')+os.pathsep+str(binaries)))
        self.worker=worker
        self.test_wiki_topic_reader_40_80_120_and_exact_client()

    def test_wiki_topic_reader_40_80_120_and_exact_client(self):
        from menu_tmux import TmuxContext
        (self.root/'.dots').mkdir()
        (self.root/'docs').mkdir()
        spec=dict(schema=1,checkout='${HOME}/absent-wiki',clone_url='https://github.com/example/docs.wiki.git',
                  web_url='https://github.com/example/docs/wiki',source_url='https://github.com/example/docs',
                  source_branch='main',pages=[dict(id='Home',title='Fixture guide',section='Start here',source='docs/home.md')])
        (self.root/'.dots/wiki.json').write_text(json.dumps(spec))
        (self.root/'docs/home.md').write_text('# Guide\n\n## Needle topic\n\nMATCHED SECTION\n\n## Other\n\nNOT SELECTED\n')
        code="import os;from pathlib import Path;from menus import run_action,dots_argv;from menu_tmux import TmuxContext;run_action(dots_argv(['wiki','browse','--query','needle'],root=Path(os.environ['DOTS'])),kind='popup',context=TmuxContext.capture(client=os.environ['CLIENT']),title='Topics')"
        for width in (40,80,120):
            self.fcntl.ioctl(self.first[1],self.termios.TIOCSWINSZ,self.struct.pack('HHHH',24,width,0,0))
            context=TmuxContext.capture(client=self.first[2]);deadline=time.monotonic()+3
            while context.verify()!=(width,24) and time.monotonic()<deadline:time.sleep(.05)
            self.assertEqual(context.verify(),(width,24))
            self.drain(self.first[1]);self.drain(self.second[1])
            p=self.worker(code)
            self.receive(self.first[1],'wiki·topics'.encode())
            os.write(self.first[1],b'\r')
            data=self.receive(self.first[1],b'Back q')
            self.assertIn(b'MATCHED SECTION',data)
            self.assertNotIn(b'NOT SELECTED',data)
            self.assertNotIn(b'MATCHED SECTION',self.drain(self.second[1]))
            os.write(self.first[1],b'q')
            self.receive(self.first[1],'wiki·topics'.encode())
            os.write(self.first[1],b'\x1b')
            out,err=p.communicate(timeout=15);self.assertEqual(p.returncode,0,err)
        self.assertFalse((self.home/'absent-wiki').exists())

    def test_wiki_sections_restore_query_focus_and_back_at_three_widths(self):
        from menu_tmux import TmuxContext
        (self.root/'.dots').mkdir(); (self.root/'docs').mkdir()
        spec=dict(schema=1,checkout='${HOME}/absent-wiki',clone_url='https://github.com/example/docs.wiki.git',
                  web_url='https://github.com/example/docs/wiki',source_url='https://github.com/example/docs',
                  source_branch='main',pages=[dict(id='Home',title='Fixture guide',section='Start here',source='docs/home.md')])
        (self.root/'.dots/wiki.json').write_text(json.dumps(spec))
        (self.root/'docs/home.md').write_text('# Guide\n\n## Needle topic\n\nMATCHED SECTION\n\n## Other\n\nNOT SELECTED\n')
        code="import os,sys;from pathlib import Path;from menus import run_action,dots_argv;from menu_tmux import TmuxContext;sys.exit(run_action(dots_argv(['wiki','browse'],root=Path(os.environ['DOTS'])),kind='popup',context=TmuxContext.capture(client=os.environ['CLIENT'])))"
        for width in (40,80,120):
            self.fcntl.ioctl(self.first[1],self.termios.TIOCSWINSZ,self.struct.pack('HHHH',24,width,0,0))
            context=TmuxContext.capture(client=self.first[2]);deadline=time.monotonic()+3
            while context.verify()!=(width,24) and time.monotonic()<deadline:time.sleep(.05)
            self.drain(self.first[1]);self.drain(self.second[1])
            p=self.worker(code)
            self.receive(self.first[1],'wiki·pages'.encode());os.write(self.first[1],b'\r')
            self.receive(self.first[1],b'fixture guide');self.choose('needle')
            for repeat in range(2):
                data=self.receive(self.first[1],b'Back q')
                self.assertIn(b'MATCHED SECTION',data);self.assertNotIn(b'NOT SELECTED',data)
                self.assertNotIn(b'MATCHED SECTION',self.drain(self.second[1]))
                os.write(self.first[1],b'q' if repeat==0 else b'\x1b');self.receive(self.first[1],b'needle')
                if repeat==0:os.write(self.first[1],b'\r')
            os.write(self.first[1],b'\x1b');self.receive(self.first[1],'wiki·pages'.encode())
            os.write(self.first[1],b'\x1b')
            out,err=p.communicate(timeout=15);self.assertEqual(p.returncode,0,err)

    def test_wiki_markdown_editor_uses_inherited_client_and_cancel_is_read_only(self):
        shutil.copytree(ROOT/'default',self.root/'default')
        for name in ('linux','termux','wsl','windows'):
            directory=self.root/'profiles'/name;directory.mkdir(parents=True)
            (directory/'profile.json').write_text(json.dumps(dict(schema=1,id=name,settings={},files={})))
        before=(self.root/'default/config.json').read_bytes()
        code="import os,sys;from pathlib import Path;from menus import run_action,dots_argv;from menu_tmux import TmuxContext;sys.exit(run_action(dots_argv(['config','set','cli.markdown_viewer'],root=Path(os.environ['DOTS'])),kind='popup',context=TmuxContext.capture(client=os.environ['CLIENT'])))"
        p=self.worker(code)
        self.receive(self.first[1],b'leaf')
        self.assertNotIn(b'markdown_viewer',self.drain(self.second[1]))
        os.write(self.first[1],b'\x03')
        out,err=p.communicate(timeout=15);self.assertEqual(p.returncode,130,err)
        self.assertEqual((self.root/'default/config.json').read_bytes(),before)

    def test_launcher_fits_40_80_120_column_clients(self):
        from menu_tmux import TmuxContext
        for width in (40,80,120):
            self.fcntl.ioctl(self.first[1],self.termios.TIOCSWINSZ,self.struct.pack('HHHH',24,width,0,0))
            context=TmuxContext.capture(client=self.first[2])
            deadline=time.monotonic()+3
            while context.verify()!=(width,24) and time.monotonic()<deadline:time.sleep(.05)
            self.assertEqual(context.verify(),(width,24));self.drain(self.first[1])
            p=self.picker()
            try:self.receive(self.first[1],b'dots:')
            except AssertionError:
                if p.poll() is not None:self.fail(repr(p.communicate(timeout=2)))
                raise
            self.choose('^theme$');self.receive(self.first[1],'dots·theme:'.encode())
            self.choose('^plugins$');self.receive(self.first[1],'dots·theme·plugins:'.encode())
            os.write(self.first[1],b'\x1b');data=self.receive(self.first[1],'dots·theme:'.encode())
            self.assertIn(b'^plugins$',data)
            os.write(self.first[1],b'\x1b');data=self.receive(self.first[1],b'dots:')
            self.assertIn(b'^theme$',data)
            os.write(self.first[1],b'\x1b')
            out,err=p.communicate(timeout=15);self.assertEqual(p.returncode,130,err)


if __name__=='__main__':
    unittest.main()
