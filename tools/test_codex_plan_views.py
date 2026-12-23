#!/usr/bin/env python3
"""Compact Codex activity and Plan-ready styles in owned status and menu fixtures."""
import importlib.util
import json
import os
from pathlib import Path
import shlex
import sys
import time
import unittest
from unittest.mock import patch

import test_codex_attention as topology
import test_config_layout as layout
import test_tmux_status as fixtures

spec = importlib.util.spec_from_file_location('session_status', topology.ROOT / 'config/tmux/session-status.py')
sessions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sessions)


class Views(unittest.TestCase):
    setUp = topology.Attention.setUp
    process = topology.Attention.process
    publish = topology.Attention.publish

    def check(self, text, label, color, *, width, edge_fg=None):
        cells = topology.styled_cells(text)
        self.assertLessEqual(len(cells), width)
        plain = ''.join(char for char, _ in cells)
        self.assertIn(label, plain)
        start = plain.index(label)
        for char, style in cells[start:start+len(label)]:
            self.assertEqual(style['fg'], edge_fg if edge_fg and char in '▏▕' else color, (char, plain))
            self.assertTrue(style['bold'])
        return plain

    def tabs(self, state, prefs, width=40, count=2, badge=0):
        snapshot = dict(count=count, sessions=[dict(pid=i*10, tty=f'pts/{i}') for i in range(1,count+1)])
        return topology.tabs.render_attention_tabs(snapshot,'pts/1',['#112233','#999999','#555555','#ffeedd'],
            width,'#888888','#111111',{(20,200,'pts/2'):state},badge,'#ff0000','#101010',prefs)

    def test_tab_activity_inheritance_and_overrides(self):
        prefs = dict(background='#112233',
                     colors={'status.working':dict(fg='#123456'), 'indicators.plan':dict(fg='#ff00ff')},
                     icons={'status.working':'W'}, options={'indicators':{}}, formatting={'indicators':{}})
        prefs['colors']['status.waiting']=dict(fg='#cba6f7')
        self.check(self.tabs(dict(state='waiting',attention=False),prefs),'','#cba6f7',width=40)
        state = dict(state='working', attention=False)
        self.check(self.tabs(state,prefs),'W','#123456',width=40)
        state.update(thinking=True)
        self.check(self.tabs(state,prefs),'W','#123456',width=40)
        prefs['icons']['status.thinking']='T'
        prefs['formatting']['indicators'].update(working=dict(before='(',after=')'),thinking=dict(before=None))
        self.check(self.tabs(state,prefs),'(T)','#123456',width=40)
        state.update(plan=True)
        self.check(self.tabs(state,prefs),'(T)','#ff00ff',width=40)
        prefs['icons']['status.plan']='P|'
        self.check(self.tabs(state,prefs),'(P|)','#ff00ff',width=40)
        prefs['options']['indicators']['plan']=dict(text='P')
        prefs['icons']['status.plan']='ignored'
        self.check(self.tabs(state,prefs),'(P)','#ff00ff',width=40)
        prefs['options']['indicators']['plan']['text']=''
        self.assertEqual(''.join(c for c,_ in topology.styled_cells(self.tabs(state,prefs))), '▏1▕▏2▕')
        state.update(attention=True,alert_type='plan_ready')
        prefs['options']['indicators']['attention']=dict(text='A')
        self.check(self.tabs(state,prefs),'▏2 \u00a0▕','yellow',width=40)
        prefs['icons']['status.plan_ready']='R'
        self.check(self.tabs(state,prefs),'▏2 R▕','yellow',width=40)
        state.update(question=True)
        self.check(self.tabs(state,prefs),'▏2 W ▕','#ff0000',width=40,edge_fg='#112233')

    def test_session_list_project_focus_and_alert_priority(self):
        rows = [('$1','first','alpha','1','',json.dumps(dict(auto=True,projects=['/alpha']))),
                ('$2','second','beta','2','',json.dumps(dict(auto=True,projects=['/beta'])))]
        prefs = dict(background='#112233', dark_background='#445566', darker_background='#010203',
                     colors={'window.project.active':dict(fg='#aabbcc',bg='#654321',bold=True),
                             'window.project.inactive':dict(fg='#aabbcc',bg='#445566',bold=False)})
        for selected in ('$1', '$2'):
            cells = topology.styled_cells(sessions.render(rows,selected,80,prefs))
            plain = ''.join(char for char,_ in cells)
            self.assertEqual(plain, '▏1 alpha▕▏2 beta▕')
            for identity,_,name,*_ in rows:
                active = identity == selected
                first = plain.index(name)
                for index in (first-3, first+len(name)):
                    fields = cells[index][1]
                    self.assertEqual(fields['fg'], '#112233')
                    self.assertEqual(fields['bg'], '#654321' if active else '#445566')
                for _,style in cells[first:first+len(name)]:
                    self.assertEqual(style['fg'], '#aabbcc')
                    self.assertEqual(style['bg'], '#654321' if active else '#445566')
                    self.assertEqual(style['bold'], active)
            self.check(sessions.render(rows,selected,80,prefs,{'$2':'plan_ready'}),
                       '▏2 beta▕', 'yellow', width=80)

    def test_plan_ready_whole_labels_hidden_sessions_and_overflow(self):
        prefs = dict(background='#112233',
                     colors={role+'.plan_ready':dict(fg='#ddcc00') for role in ('tabs','session')})
        state = dict(state='idle', attention=True, alert_type='plan_ready')
        badge = dict(count=2,alert_type='plan_ready')
        rows = [('$1','first','first','1','','{}'),('$2','second','second','2','','{}')]
        for width in (40,53,66,80,120):
            tabs = self.tabs(state,prefs,width,badge=badge)
            self.check(tabs,'▏2 \u00a0▕','#ddcc00',width=width)
            self.check(tabs,'▏ 2▕','#ddcc00',width=width)
            self.assertEqual(self.tabs(state,prefs,width,count=1,badge=badge),'')
            row = sessions.render(rows,'$1',width,prefs,{'$2':'plan_ready'})
            self.check(row,'▏2 second▕','#ddcc00',width=width)
        for width in (1,3):
            label = '!' if width==1 else '▏!▕'
            self.check(self.tabs(state,prefs,width,badge=badge),label,'#ddcc00',width=width)
            for first,color in (('regular','brightred'),('finished','#ddcc00')):
                row = sessions.render(rows,'$1',width,prefs,{'$1':first,'$2':'plan_ready'})
                self.check(row,label,color,width=width,edge_fg='#112233' if first=='regular' else None)
        self.check(self.tabs(state,prefs,5),'>','#ddcc00',width=5)
        for component in ('tabs','session'):
            prefs['colors'][component+'.plan_ready.surround'] = dict(fg='#224466')
        self.check(self.tabs(state,prefs,badge=badge),'▏2 \u00a0▕','#ddcc00',width=40,edge_fg='#224466')
        self.check(sessions.render(rows,'$1',40,prefs,{'$2':'plan_ready'}),
                   '▏2 second▕','#ddcc00',width=40,edge_fg='#224466')

    def test_session_picker_and_alert_details_leave_records_untouched(self):
        import menu_session_ui as ui
        import menu_sessions as menu
        from files.catalog import Presentation
        from menu_projects import Row
        pane = self.server['panes'][1]
        pane.update(alert_type='finished',plan_ready=True,state='idle')
        self.publish()
        server = menu.Server('/fixture/tmux',str(self.sock),42)
        record = menu.Session('$2','sample',1,1,False,20)
        overlay = menu.with_attention(server,(record,))[0]
        self.assertEqual(record.document(),overlay.document())
        self.assertEqual(overlay.alert_type,'plan_ready')
        row = Row('session',record.name,None,(overlay,))
        with patch('style_config.current',return_value=None), patch.dict(os.environ, DOTS_COLOR='always',DOTS_ICONS='never'):
            labels, previews = ui.render((row,),Presentation(terminal=True),40)
            self.assertIn('\x1b[1;33m · Codex 1',labels[0])
            self.assertIn('\x1b[1;33m    @2 / %2 · plan ready',previews[0])
            with patch.object(menu,'choose',return_value=None) as choose:
                menu.browse_attention()
            self.assertIn('Plan ready',choose.call_args.args[0].entries[0].description)
        self.assertEqual(topology.attention.load()[0]['panes'][1],pane)


@unittest.skipUnless(fixtures.TMUX and fixtures.BASH,'native tmux and Bash required')
class Terminal(unittest.TestCase):
    def setUp(self):
        self.fx = layout.GeneratedStatus('test_layout_and_template_ownership')
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.inner, self.base = self.fx.server('plan-inner')
        self.generation = Path(self.fx.env['XDG_STATE_HOME'])/'dots/current/theme'
        self.window = self.inner('display-message','-p','#{window_id}')
        fixtures.TmuxStatus.write_theme(self.fx)
        self.inner('source-file',str(self.fx.write_config(workspace_hooks=False)))
        self.inner('set-option','-gw','automatic-rename','off')
        self.inner('rename-window','fixture')
        self.inner('set-option','-g','@dots-git-snapshot','')
        self.inner('set-option','-g','@dots-remote-icon','')
        self.snapshot('idle')

    def snapshot(self,*states):
        value = '|'+''.join(self.window+':'+state+'|' for state in states)
        self.inner('set-option','-g','@dots-codex-snapshot',value)

    def publish(self,**kwargs):
        theme = self.fx.write_theme(**kwargs)
        self.inner('source-file',str(theme))
        self.inner('source-file',str(self.generation/'tmux-controls.conf'))

    def test_spinner_changes_color_when_plan_mode_toggles(self):
        self.inner('rename-window','agent')
        self.inner('set-option','-g','@dots-codex-frame','')
        for published in (False, True):
            if published:
                self.publish()
            for work in (('working',), ('working','thinking')):
                for plan, color in ((False,'#abcdef'), (True,'#dd66cc'), (False,'#abcdef')):
                    with self.subTest(published=published, work=work, plan=plan):
                        self.snapshot(*(work + ('plan',) if plan else work))
                        row = self.inner('display-message','-p','#{E:@dots-window-format}')
                        frames = [s for c,s in topology.styled_cells(row) if c == '']
                        self.assertEqual([(s['fg'],s['bold']) for s in frames], [(color,True)])

    def test_native_count_uses_one_gap_after_the_marker_or_suffix(self):
        for states, expected in (
            (('idle', 'named'), '\u00a02'),
            (('working', 'plan'), '\u00a02'),
            (('waiting',), ' 2'),
            (('waiting', 'attention', 'question'), '  2'),
            (('working', 'claude'), ' 2'),
        ):
            with self.subTest(states=states):
                self.snapshot(*states, 'agents2')
                marker = self.inner('display-message', '-p', '#{E:@dots-window-marker}')
                cells = topology.styled_cells(marker)
                self.assertEqual(''.join(char for char, _ in cells), expected)
                self.assertEqual(cells[0][1], cells[1][1])

    def test_controls_refresh_inheritance_empty_and_literal_text(self):
        def marker(*tokens):
            self.snapshot(*tokens)
            text = self.inner('display-message','-p','#{E:@dots-window-marker}')
            return ''.join(char for char,_ in topology.styled_cells(text))
        profile = self.fx.repo/'profiles/termux'
        icons = profile/'icons.toml'
        icons.write_text('[apps.tmux.status]\nthinking="T"\nplan_ready="R"\n')
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        indicators = data['tmux']['settings']['indicators']
        indicators['working']['text']='W'
        indicators['attention']['text']='A'
        data['tmux']['formatting']['indicators']['working'].update(before='(',after=')')
        path.write_text(json.dumps(data))
        self.inner('set-option','-g','@dots-window-codex-plan','0')
        self.publish()
        self.assertEqual(marker('working'),'(W)')
        self.assertEqual(marker('working','thinking','plan'),'(W)')
        self.assertEqual(marker('idle','attention'),'A')
        self.assertEqual(marker('idle','attention','finished'),'󰄴\u00a0')
        self.assertEqual(marker('idle','attention','finished','plan_ready'),'R')
        indicators['plan']['text']=''
        indicators['plan_ready']['text']='P,}#(touch BAD)#{pane_id}'
        path.write_text(json.dumps(data))
        self.publish()
        self.assertEqual(marker('working','plan'),'')
        self.assertEqual(marker('working','thinking','plan'),'')
        self.assertEqual(marker('idle','attention','finished','plan_ready'),indicators['plan_ready']['text'])
        self.assertFalse((self.fx.home/'BAD').exists())

    def test_inactive_window_overrides_after_visual_refresh(self):
        profile = self.fx.repo/'profiles/termux'
        (profile/'colors.toml').write_text(
            '[apps.tmux.indicators.thinking]\nfg="#123456"\n'
            '[apps.tmux.indicators.plan]\nfg="#345678"\nbold=false\n'
            '[apps.tmux.window.plan_ready]\nfg="#abcdef"\n'
            '[apps.tmux.indicators.plan_ready]\nfg="#987654"\n')
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        data['tmux']['formatting']['main_left']=['windows','session']
        path.write_text(json.dumps(data))
        self.inner('rename-window','agent')
        self.inner('new-window','-n','shell','sleep 120')
        self.publish()
        for tokens, color, bold in (
            (('working','thinking'),'#123456',True),
            (('working','thinking','plan'),'#345678',False),
            (('idle','attention','finished','plan_ready'),'#987654',True),
        ):
            self.snapshot(*tokens)
            result = self.inner('display-message','-p','-t',self.window,'#{E:@dots-window-format}')
            cells = topology.styled_cells(result)
            glyph = '󰘥' if 'plan_ready' in tokens else ''
            self.assertEqual([style['fg'] for c,style in cells if c==glyph], [color])
            self.assertEqual([style['bold'] for c,style in cells if c==glyph], [bold])
            if 'plan_ready' in tokens:
                self.assertEqual([style['fg'] for c,style in cells if c in '▏▕'], ['#abcdef'] * 2)
                self.assertEqual({style['fg'] for c,style in cells[1:-1] if c not in (glyph,'\u00a0')}, {'#abcdef'})
        with (profile/'colors.toml').open('a') as stream:
            stream.write('[apps.tmux.window.plan_ready.surround]\nfg="#224466"\n')
        self.publish()
        result = self.inner('display-message','-p','-t',self.window,'#{E:@dots-window-format}')
        cells = topology.styled_cells(result)
        self.assertEqual([style['fg'] for c,style in cells if c in '▏▕'], ['#224466'] * 2)

    def test_plan_idle_inherits_open_and_respects_explicit_overrides(self):
        profile = self.fx.repo/'profiles/termux'
        icons = profile/'icons.toml'
        icons.write_text('[apps.tmux.status]\nopen="O"\n')
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        formatting = data['tmux']['formatting']['indicators']
        formatting['open'].update(before='(',after=')',spacer='!')
        path.write_text(json.dumps(data))
        self.inner('rename-window','agent')
        self.inner('new-window','-n','shell','sleep 120')

        def marker(*tokens):
            self.snapshot(*tokens)
            result = self.inner('display-message','-p','-t',self.window,'#{E:@dots-window-marker}')
            cells = topology.styled_cells(result)
            return ''.join(char for char,_ in cells), dict(cells)

        self.publish()
        text, styles = marker('idle','named','plan')
        self.assertEqual(text,'(O)!')
        self.assertEqual(marker('idle','plan')[0],'(\u00a0)!')
        self.assertEqual((styles['O']['fg'],styles['O']['dim'],styles['O']['bold']),('#dd66cc',False,False))
        indicators = data['tmux']['settings']['indicators']
        indicators['open']['text']='base'
        path.write_text(json.dumps(data))
        self.publish()
        self.assertEqual(marker('idle','plan')[0],'(base)!')
        icons.write_text('[apps.tmux.status]\nopen="O"\nplan_idle="I"\n')
        (profile/'colors.toml').write_text('[apps.tmux.indicators.plan_idle]\nfg="#123456"\ndim=true\nbold=true\n')
        formatting['plan_idle'].update(before='',after='>')
        path.write_text(json.dumps(data))
        self.publish()
        text, styles = marker('idle','plan')
        self.assertEqual(text,'I>!')
        self.assertEqual((styles['I']['fg'],styles['I']['dim'],styles['I']['bold']),('#123456',True,True))
        self.assertEqual(marker('idle')[0],'(base)!')
        indicators['plan_idle']['text']='P'
        path.write_text(json.dumps(data))
        self.publish()
        self.assertEqual(marker('idle','plan')[0],'P>!')
        indicators['plan_idle']['text']=''
        path.write_text(json.dumps(data))
        self.publish()
        self.assertEqual(marker('idle','plan')[0],'')
        self.assertEqual(marker('idle')[0],'(base)!')

    def attach_view(self):
        outer,_ = self.fx.server('plan-view',termux=False)
        outer('set-option','-g','status','off')
        outer('set-option','-g','default-terminal','tmux-256color')
        command = shlex.join(['env','-u','TMUX','-u','TMUX_PANE',*self.base,'attach-session','-t','fixture'])
        outer('new-session','-d','-s','view','-x','80','-y','24',command)
        return outer

    def test_background_plan_marker_is_independent_of_dimmed_window_name(self):
        self.inner('rename-window','shell')
        self.window = self.inner('new-window','-d','-t',':1','-P','-F','#{window_id}','-n','agent','sleep 120')
        outer = self.attach_view()

        def capture(state, *, dim=False):
            self.snapshot(state,'plan','named')
            bold = state=='working'
            lines = self.fx.await_screen(outer,'view',lambda rows:
                len(rows)>1 and '1 agent \u00a0▕' in self.fx.plain(rows[1])
                and self.fx.colors_at(rows[1],'')['fg']==(221,102,204)
                and self.fx.bold_at(rows[1],'')==bold
                and self.fx.dim_at(rows[1],'')==dim,styled=True)
            self.assertEqual(self.inner('display-message','-p','-t',self.window,'#{window_active}'),'0')
            row = lines[1]
            self.assertEqual(self.fx.plain(row).count(''),1)
            self.assertTrue(self.fx.dim_at(row,'agent'))
            self.assertEqual(self.fx.colors_at(row,'')['bg'],self.fx.colors_at(row,'agent')['bg'])
            self.assertEqual(self.fx.dim_at(row,'',1),dim)
            self.assertEqual(self.fx.bold_at(row,'',1),bold)
            self.assertEqual(self.fx.colors_at(row,'',1),self.fx.colors_at(row,''))
            self.assertFalse(self.fx.dim_at(row,'',2))

        for published in (False,True):
            if published:
                self.publish()
            for width in (40,53,66,80,120):
                outer('resize-window','-t','view','-x',str(width),'-y','24')
                capture('idle')
                capture('working')
        (self.fx.repo/'profiles/termux/colors.toml').write_text('[apps.tmux.indicators.plan_idle]\ndim=true\n')
        self.publish()
        capture('idle',dim=True)
        capture('working')

    def test_background_native_alerts_preserve_codex_colors_before_and_after_selection(self):
        self.inner('set-option','-g','renumber-windows','off')
        outer = self.attach_view()
        shell = self.window
        green, yellow, red = (85,255,85), (255,255,0), (255,85,85)

        def capture(label, needle, color):
            self.inner('refresh-client','-S')
            lines = self.fx.await_screen(outer,'view',lambda rows:
                len(rows)>1 and label in self.fx.plain(rows[1])
                and self.fx.colors_at(rows[1],needle)['fg']==color,styled=True)
            return lines[1]

        for published in (False, True):
            if published:
                # A visual refresh must update an already-running server's predicate.
                self.inner('set-option','-g','@dots-window-alert',
                           '#{||:#{E:@dots-window-codex-attention},#{||:#{window_bell_flag},#{||:#{window_activity_flag},#{window_silence_flag}}}}')
                self.publish()
            for native in ('bell','activity'):
                output = r"printf '\a'" if native=='bell' else 'printf output'
                self.window = self.inner('new-window','-d','-t',':1','-P','-F','#{window_id}','-n','agent',
                                         'while read -r trigger; do '+output+'; done')
                self.inner('set-option','-w','-t',self.window,'monitor-activity','on' if native=='activity' else 'off')
                def flags():
                    return self.inner('display-message','-p','-t',self.window,'#{window_active} #{window_'+native+'_flag}')
                for tokens, glyph, color in (
                    (('idle','attention','finished'),'󰄴\u00a0' if published else '\u00a0',green),
                    (('idle','attention','finished','plan_ready'),'󰘥\u00a0' if published else '\u00a0',yellow),
                    (('waiting','attention','question'),'󰘥\u00a0' if published else ' ',red),
                    (('waiting','attention'),'',red),
                ):
                    with self.subTest(published=published,native=native,tokens=tokens):
                        self.snapshot()
                        self.inner('send-keys','-t',self.window,'Enter')
                        # The same real native alert still belongs to ordinary windows.
                        row = capture('▏1 agent▕','1 agent',red)
                        for index in (0,len('▏1 agent▕')-1):
                            self.assertEqual(self.fx.colors_at(row,'▏1 agent▕',index),
                                             {'fg':(17,34,51),'bg':(1,2,3)})
                        self.assertEqual(flags(),'0 1')
                        self.snapshot('idle','named')
                        label = '▏1 agent \u00a0▕'
                        row = capture(label,'',(119,136,153))
                        for index in (0,len(label)-1):
                            self.assertEqual(self.fx.colors_at(row,label,index),
                                             {'fg':(17,34,51),'bg':(34,51,68)})
                        self.assertEqual(flags(),'0 1')
                        self.snapshot(*tokens)
                        label = '▏1 agent '+glyph+'▕'
                        for selected in (False,True):
                            if selected:
                                self.inner('select-window','-t',self.window)
                            self.assertEqual(flags(),'1 0' if selected else '0 1')
                            row = capture(label,glyph,color)
                            for i, char in enumerate(label):
                                fg = (17,34,51) if char in '▏▕' and 'plan_ready' not in tokens else color
                                self.assertEqual(self.fx.colors_at(row,label,i),{'fg':fg,'bg':(1,2,3)})
                                self.assertTrue(self.fx.bold_at(row,label,i))
                    self.inner('select-window','-t',shell)
                self.inner('kill-window','-t',self.window)

    def test_session_list_separates_codex_bells_from_other_windows(self):
        def ring(name):
            window = self.inner('new-window','-d','-P','-F','#{window_id}','-n',name,
                                r"read -r trigger; printf '\a'; sleep 30")
            self.inner('send-keys','-t',window,'Enter')
            deadline = time.monotonic() + 3
            while self.inner('display-message','-p','-t',window,'#{window_bell_flag}') != '1':
                self.assertLess(time.monotonic(),deadline)
                time.sleep(.03)
            return window

        socket = self.base[self.base.index('-S')+1]
        sid,created = self.inner('display-message','-p','#{session_id} #{session_created}').split()
        membership = dict(id=sid,created=int(created))
        codex = dict(window=ring('agent'),sessions=[membership],attention=False,state='idle')
        server = dict(key=topology.attention.socket_key(socket),socket=socket,panes=[codex])

        def label(width):
            with patch.dict(os.environ,self.fx.env,clear=True), \
                    patch.object(sessions.codex_attention,'load',return_value=[server]), \
                    patch.object(sessions,'preferences',return_value={}), \
                    patch.object(sys,'argv',['session-status','--socket',socket,'--current',sid,'--width',str(width)]):
                return sessions.main()

        idle = label(80)
        self.assertIn('fixture',idle)
        self.assertNotIn('fg=brightred',idle)
        codex.update(attention=True,alert_type='finished')
        for width in (80,3):
            self.assertIn('fg=brightgreen',label(width))
        codex.update(plan_ready=True)
        self.assertIn('fg=yellow',label(80))
        membership['created'] += 1
        self.assertNotIn('fg=yellow',label(80))
        membership['created'] -= 1
        ring('shell')
        for width in (80,3):
            result = label(width)
            self.assertIn('fg=brightred',result)
            self.assertNotIn('fg=yellow',result)

    def test_native_and_generated_markers_alerts_and_hidden_singleton(self):
        outer = self.attach_view()
        def capture(label, color, glyph='', *, bold=True, dim=False):
            lines = self.fx.await_screen(outer,'view',lambda rows: len(rows)>1 and label in self.fx.plain(rows[1])
                and self.fx.colors_at(rows[1],glyph)['fg']==color
                and self.fx.bold_at(rows[1],glyph)==bold
                and self.fx.dim_at(rows[1],glyph)==dim,styled=True)
            self.assertEqual(self.fx.plain(lines[1]).count(glyph),1)
            return lines[1]
        for background in (None,'#112233','#ffffff'):
            if background:
                self.publish(background=background,dark_background='#ddeeff' if background=='#ffffff' else '#223344')
            for width in (40,53,66,80,120):
                outer('resize-window','-t','view','-x',str(width),'-y','24')
                self.inner('rename-window','fixture')
                self.snapshot('working','thinking')
                hidden = '▏fixt▕▏\u00a0▕' if width == 40 else '▏fixture▕▏\u00a0▕'
                capture(hidden,(171,205,239))
                self.snapshot('working','thinking','plan')
                row = capture(hidden,(221,102,204))
                edge = {'fg':(255,255,255) if background == '#ffffff' else (17,34,51),'bg':(85,102,119)}
                self.assertEqual(self.fx.colors_at(row,'fixt')['bg'],edge['bg'])
                self.assertEqual(self.fx.colors_at(row,'',1),self.fx.colors_at(row,''))
                self.assertEqual(self.fx.colors_at(row,'',2),edge)
                self.snapshot('idle','named','plan')
                row = capture(hidden,(221,102,204),bold=False)
                for i, char in enumerate(hidden):
                    if char in '▏▕':
                        self.assertEqual(self.fx.colors_at(row,hidden,i),edge)
                        self.assertFalse(self.fx.bold_at(row,hidden,i))
                self.assertFalse(self.fx.dim_at(row,'',2))
                self.assertEqual(self.fx.colors_at(row,'')['bg'],self.fx.colors_at(row,'fixt')['bg'])
                self.inner('rename-window','agent')
                self.snapshot('working','plan')
                row = capture('agent \u00a0▕',(221,102,204))
                self.assertEqual(self.fx.colors_at(row,'agent')['fg'],(255,238,221))
                self.snapshot('idle','named')
                capture('agent \u00a0▕',(204,221,238),bold=False)
                self.snapshot('waiting','plan')
                self.assertNotIn('', capture('agent ',(221,102,204),''))
                self.snapshot('idle','named','plan')
                row = capture('agent \u00a0▕',(221,102,204),bold=False)
                self.assertEqual(self.fx.colors_at(row,'agent')['fg'],(255,238,221))
                self.assertEqual(self.fx.colors_at(row,'',1),self.fx.colors_at(row,''))
                self.assertEqual(self.fx.colors_at(row,'',2),edge)
                self.assertFalse(self.fx.bold_at(row,'',1))
                self.assertFalse(self.fx.dim_at(row,'',1))
                self.assertFalse(self.fx.bold_at(row,'',2))
                self.assertFalse(self.fx.dim_at(row,'',2))
                for extra, color in ((('plan_ready',),(255,255,0)),((),(85,255,85))):
                    self.snapshot('idle','plan','attention','finished',*extra)
                    glyph = ('󰘥\u00a0' if extra else '󰄴\u00a0') if background else '\u00a0'
                    label = '▏agent '+glyph+'▕'
                    row = capture(label,color,glyph)
                    for i, char in enumerate(label):
                        fg = edge['fg'] if char in '▏▕' and not extra else color
                        self.assertEqual(self.fx.colors_at(row,label,i),{'fg':fg,'bg':(1,2,3)})
                        self.assertTrue(self.fx.bold_at(row,label,i))
                        self.assertFalse(self.fx.dim_at(row,label,i))


if __name__=='__main__':
    unittest.main()
