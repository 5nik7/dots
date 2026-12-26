#!/usr/bin/env python3
"""Harness aggregation, rendered tmux marker groups and inert count formats."""
import json
import unittest
import test_codex_plan_views as views
from harness_indicators import DIGITS, FORMATS, SLICES, count_text, marker_parts, slice_glyph
from test_codex_attention import attention, styled_cells, tabs as termux_tabs

CLASSIC = dict(open='harness', finished='harness', todo_idle='harness', question='suffix', plan_ready='harness',
               waiting='suffix', editor='harness')


def plain(text):
    return ''.join(char for char, _ in styled_cells(text))


class Groups(unittest.TestCase):
    tabs = views.Views.tabs

    def test_codex_identity_is_independent_of_shared_and_other_harness_defaults(self):
        defaults = json.loads((views.topology.ROOT/'default/config.json').read_text())
        icons = {f'{kind}.{name}': value for kind in ('status','harness')
                 for name, value in defaults['tmux']['icons'][kind].items()}
        icons['status.working'] = defaults['icons']['status']['working']
        for prefs in ({}, {'status.working':''}, icons):
            for harness, dot in (('codex','\u00a0'), ('claude',''), ('pi','')):
                for layers in (('open',), ('open','plan_idle'), ('working',), ('working','thinking','plan')):
                    with self.subTest(harness=harness, layers=layers, prefs=prefs):
                        self.assertEqual(marker_parts(harness, layers, None, {}, prefs), (None, dot))
        icons.update({'status.open':'O', 'status.unnamed':'U', 'status.working':'W'})
        for name, dot in ((True, 'O'), (False, 'U')):
            for harness_icon in ('', 'slice'):
                icons['harness.codex'] = harness_icon
                self.assertEqual(marker_parts('codex', ('open',), None, {}, icons, named=name), (None, dot))
        icons['harness.codex'] = ''
        self.assertEqual(marker_parts('codex', ('working',), None, {}, icons), (None, 'W'))
        icons['harness.codex'] = ''
        for layers in (('working',), ('open',)):
            self.assertEqual(marker_parts('codex', layers, None, {}, icons, named=True), (None, ''))
        self.assertEqual(marker_parts('codex', ('working',), None, {'working':{'text':''}}, icons), (None, ''))

    def test_hollow_preset_is_literal_for_all_harnesses(self):
        from harness_indicators import PRESETS
        for harness, choices in PRESETS.items():
            self.assertEqual(choices.count(''), 1)
            self.assertEqual(len(choices), len(set(choices)))
            icons = {'harness.' + harness: '', 'status.open': 'O', 'status.unnamed': 'U'}
            for named in (True, False):
                self.assertEqual(marker_parts(harness, ('open',), None, {}, icons, named=named),
                                 (None, ''))

    def test_empty_session_list_preserves_only_alerts(self):
        prefs = {'options':{'session':{'show_name':False,'show_number':False}}}
        rows = [('$1','one','','1','','{}'),('$2','two','','2','','{}')]
        self.assertEqual(views.sessions.render(rows,'$1',20,prefs),'')
        self.assertEqual(plain(views.sessions.render(rows,'$1',20,prefs,{'$2':'finished'})),'▏!▕')

    def test_slice_remaining_percent(self):
        self.assertEqual(SLICES, '󰝦󰪞󰪟󰪠󰪡󰪢󰪣󰪤󰪥')
        for index, glyph in enumerate(SLICES):
            self.assertEqual(slice_glyph(index * 12.5), glyph)
        for index in range(1, 7):
            halfway = index * 12.5 + 6.25
            self.assertEqual(slice_glyph(halfway - .001), SLICES[index])
            self.assertEqual(slice_glyph(halfway), SLICES[index + 1])
        for value in (.001, 6.25):
            self.assertEqual(slice_glyph(value), SLICES[1])
            self.assertEqual(slice_glyph(100 - value), SLICES[7])
        for invalid in (None, True, False, '50', -1, 101, float('nan'), float('inf')):
            self.assertEqual(slice_glyph(invalid), '')

    def slice_tabs(self, rows, prefs, read, width=40):
        snapshot = dict(count=len(rows), sessions=[dict(pid=i, tty=f'pts/{i}') for i in range(1,len(rows)+1)])
        states = {(i,i*10,f'pts/{i}'):row for i,row in enumerate(rows,1)}
        return termux_tabs.render_attention_tabs(snapshot, 'pts/1', ['#112233','#999999','#555555','#ffeedd'],
            width, '#888888', '#111111', states, 0, '#ff0000', '#101010', prefs, slice_reading=read)

    def test_slice_tabs_only_read_visible_harnesses_once(self):
        prefs = dict(icons={'harness.codex':'slice', 'harness.claude':'slice', 'harness.pi':'slice',
                            'status.thinking':'slice'},
                     options={'indicators':{'plan':dict(text='')}})
        calls = []
        def read(name, prefs):
            calls.append(name)
            return 25 if name=='codex' else None

        codex = dict(harness='codex', state='working')
        claude = dict(harness='claude', state='working')
        for rows, width in (([],40), ([codex],40), ([codex,claude],0), ([codex,claude],5),
                            ([codex,dict(claude,state='idle')],40),
                            ([codex,dict(claude,thinking=True),dict(codex,plan=True)],40),
                            ([codex,dict(codex,harness='pi')],40)):
            with self.subTest(rows=rows,width=width):
                self.slice_tabs(rows,prefs,read,width)
                self.assertEqual(calls, [])
        self.assertEqual(plain(self.slice_tabs([{},codex,claude],prefs,read,width=10)), '▏1▕▏2 󰪟\u00a0▕>')
        self.assertEqual(calls, ['codex'])
        calls.clear()
        rows = [dict(codex,attention=True), codex, claude, claude]
        text = plain(self.slice_tabs(rows,prefs,read))
        self.assertEqual(text, '▏1 󰪟\u00a0▕▏2 󰪟\u00a0▕▏3 \u00a0▕▏4 \u00a0▕')
        self.assertCountEqual(calls, ['codex','claude'])

    def test_slice_tabs_keep_harness_colors_suffixes_and_counts(self):
        prefs = dict(icons={'harness.'+name:'slice' for name in ('codex','claude','pi')},
                     options={'indicators':{'subagents':dict(digits='superscript')}},
                     colors={'harness.codex.working':dict(fg='#aabbcc'),
                             'indicators.subagents':dict(fg='#123456')})
        codex = dict(harness='codex', state='working', subagents=3)
        claude = dict(harness='claude', state='waiting')
        rows = [codex, codex, claude, dict(harness='pi', state='working')]
        readings = {'codex':0, 'claude':75}

        def render():
            return self.slice_tabs(rows, prefs, lambda harness, prefs: readings.get(harness))

        text = render()
        self.assertEqual(plain(text), '▏1▕▏2 󰝦\u00a0³▕▏3 󰪣 ▕▏4 Pi▕')
        start = plain(text).index('󰝦')
        self.assertEqual([style['fg'] for _,style in styled_cells(text)[start:start+3]],
                         ['#aabbcc','#aabbcc','#123456'])
        readings.update(codex=100, claude=None)
        rows[1] = dict(codex, question=True, attention=True)
        self.assertEqual(plain(render()), '▏1▕▏2 󰪥  ³▕▏3  ▕▏4 Pi▕')
        prefs['options']['indicators']['working'] = dict(text='slice')
        self.assertIn('▏2 slice  ³▕', plain(render()))

    def test_slice_tabs_without_usage(self):
        for name, fallback in (('codex','\u00a0'), ('claude','\u00a0'), ('pi','Pi')):
            prefs = dict(icons={'harness.'+name:'slice'})
            idle = dict(harness=name, state='idle')
            self.assertEqual(plain(self.tabs(idle,prefs)), '▏1▕▏2▕')
            alert = dict(idle, attention=True, alert_type='finished')
            self.assertEqual(plain(self.tabs(alert,prefs)), '▏1▕▏2 '+fallback+'▕')
            self.assertEqual(self.tabs(alert,prefs,count=1), '')

    def test_codex_tab_count_uses_badge_style_then_explicit_indicator_color(self):
        row = dict(harness='codex', state='working', plan=True, subagents=12)
        colors = {'harness.codex.plan':dict(fg='#ee00ff')}
        prefs = dict(colors=colors, formatting={'indicators':{'working':dict(after=')')}})

        def check(fg, bold):
            text = self.tabs(row,prefs)
            self.assertEqual(plain(text),'▏1▕▏2 \u00a012)▕')
            cells = styled_cells(text)
            for _, fields in cells[-4:-2]:
                self.assertEqual((fields['fg'],fields['bold']), (fg,bold))
                self.assertEqual(fields['bg'], cells[-5][1]['bg'])
                self.assertFalse(fields.get('italics'))
            self.assertEqual(cells[-2][1], cells[-5][1])
            self.assertEqual(cells[-2][1]['fg'], '#ee00ff')

        check('brightblue', True)
        colors['agents.subagent_count'] = dict(fg='#123456', bold=False, bg='#ff0000', italic=True)
        check('#123456', False)
        colors['indicators.subagents'] = dict(fg='#aabbcc')
        check('#aabbcc', False)

    def test_dynamic_tab_markers_replace_quota_until_status_clears(self):
        settings = json.loads((views.topology.ROOT/'default/config.json').read_text())['tmux']['settings']
        settings['indicators']['subagents']['digits'] = 'subscript'
        prefs = dict(background='#334455',dark_background='#112233',darker_background='#010203',
                     icons={'harness.codex':'slice','status.waiting':''}, options=settings,
                     colors={'indicators.open.inactive':dict(fg='#aabbcc'),
                             'indicators.plan_idle':dict(fg='#bb00ff'),
                             'indicators.editor.insert':dict(fg='#123456'),
                             'indicators.question':dict(fg='#dd0011')})
        idle = dict(harness='codex', state='idle')
        finished = dict(idle, attention=True, alert_type='finished')
        editor = dict(idle, editor='insert', todo=True)
        question = dict(idle, question=True, state='waiting', subagents=3)
        for row, label, color in (
                (finished, '▏2 󰄴\u00a0▕', 'brightgreen'),
                (dict(finished, alert_type='plan_ready'), '▏2 󰘥\u00a0▕', 'yellow'),
                (dict(question, attention=True), '▏2 󰘥\u00a0₃▕', '#dd0011'),
                (question, '▏2 󰘥\u00a0₃▕', '#dd0011'),
                (dict(idle, todo=True), '▏2 󰄴\u00a0▕', '#aabbcc'),
                (dict(idle, todo=True, plan=True), '▏2 󰄴\u00a0▕', '#bb00ff'),
                (editor, '▏2 󰰅\u00a0▕', '#123456')):
            with self.subTest(row=row):
                text = self.slice_tabs([editor, row], prefs, lambda *_: self.fail('unexpected quota lookup'))
                self.assertEqual(plain(text), '▏1▕'+label)
                start = plain(text).index('\u00a0') - 1
                self.assertEqual([s['fg'] for _,s in styled_cells(text)[start:start+2]], [color,color])
                bg = '#101010' if row.get('attention') else '#112233'
                edge_fg = 'yellow' if row.get('alert_type') == 'plan_ready' else '#334455'
                for pos in (3, -1):
                    fields = styled_cells(text)[pos][1]
                    self.assertEqual((fields['fg'],fields['bg']), (edge_fg,bg))
                if row.get('attention'):
                    fg = {'finished':'brightgreen','plan_ready':'yellow'}.get(row.get('alert_type'),'#ff0000')
                    self.assertEqual(styled_cells(text)[4][1]['fg'], fg)
        for row in (idle, dict(idle,todo=True,subagents=1)):
            self.assertEqual(plain(self.tabs(row,prefs)), '▏1▕▏2▕')
        work = dict(idle, todo=True, state='working', background_wait=True, subagents=1)
        self.assertEqual(plain(self.slice_tabs([idle, work],prefs,lambda *_:self.fail('unexpected lookup'))), '▏1▕▏2  ₁▕')
        settings['indicators']['editor']['enabled'] = False
        self.assertEqual(plain(self.tabs(editor,prefs)), '▏1▕▏2▕')

    def test_count_formats_and_digits(self):
        for template in FORMATS:
            expected = template.replace('*', '12') if template != 'none' else '12'
            self.assertEqual(count_text(dict(format=template), 12), expected)
        for template, expected in (("'*'", '* 3'), ("custom '*' *", "custom * 3"),
                                   ("custom", "custom 3"), ('**', '33'), ('off','3')):
            self.assertEqual(count_text(dict(format=template), 3), expected)
        for name, digits in DIGITS.items():
            self.assertEqual(len(set(digits)), 10)
            self.assertEqual(count_text(dict(digits=name), 1002), digits[1]+digits[0]*2+digits[2])
        for value in (0, -1, 4097, True, '3', None):
            self.assertEqual(count_text({},value), '')
        self.assertEqual(count_text(dict(enabled=False),2), '')

    def test_icon_padding_in_tabs_and_count_templates(self):
        for template in ('*', ' *', ''):
            self.assertEqual(count_text(dict(format=template), 3), ' 3')
        for name, glyph in (('codex',''), ('claude','')):
            prefs = dict(icons={'harness.'+name:glyph},
                         colors={'indicators.subagents':{'fg':'#abcdef'}})
            state = dict(harness=name,state='idle',attention=True,alert_type='finished')
            self.assertIn('▏2 '+glyph+'\u00a0▕', plain(self.tabs(state,prefs)))
            self.assertEqual(plain(self.tabs(state,prefs,width=9)),'▏1▕▏2 '+glyph+'\u00a0▕')
            self.assertEqual(plain(self.tabs(state,prefs,width=8)),'▏1▕>')
            state.update(state='working',attention=False,subagents=3)
            text = self.tabs(state,prefs)
            self.assertIn('2 '+glyph+'\u00a03',plain(text))
            i = plain(text).index(glyph)
            cells = styled_cells(text)
            self.assertEqual(cells[i][1],cells[i+1][1])
            self.assertEqual(cells[i+2][1]['fg'],'#abcdef')
            state.update(question=True,attention=True,subagents=0)
            self.assertIn('▏2 '+glyph+' ▕',plain(self.tabs(state,prefs)))

    def test_one_winner_and_alert_precedence(self):
        panes = [dict(pane='%3', state='working', attention=False, harness='pi', subagents=3),
                 dict(pane='%4', state='working', attention=False, harness='claude', subagents=4),
                 dict(pane='%1', state='idle', attention=False, harness='codex', subagents=1)]
        for pane in panes:
            pane.update(sessions=[dict(id='$1',created=10)])
        def winner(harness, count):
            for order in (panes, panes[::-1]):
                group, = attention.sessions([dict(panes=order, socket='a', key='k')])
                self.assertEqual((group['harness'],group['subagents']), (harness,count))
        winner('pi',3)
        panes[1]['active']=True
        winner('claude',4)
        panes[2].update(attention=True,alert_type='finished')
        winner('codex',1)
        panes[0].update(attention=True,alert_type='finished',plan_ready=True)
        winner('pi',3)
        panes[1].update(state='waiting',question=True,attention=True,alert_type='regular')
        winner('claude',4)

    def test_upper_tabs(self):
        prefs = dict(icons={'harness.pi':'Pi'},options={'indicators':{'subagents':dict(digits='superscript')}},
                     colors={'harness.pi.plan':{'fg':'#ff77ff'}})
        row = dict(harness='pi',state='waiting',plan=True,subagents=12)
        text = self.tabs(row,prefs)
        self.assertEqual(plain(text),'▏1▕▏2 Pi  ¹²▕')
        self.assertEqual({s['fg'] for c,s in styled_cells(text) if c in 'Pi¹²'}, {'#ff77ff'})
        self.assertEqual(plain(self.tabs(dict(row,state='idle'),prefs)),'▏1▕▏2▕')
        prefs['icons']['harness.pi']='off'
        self.assertEqual(plain(self.tabs(row,prefs)), '▏1▕▏2  ¹²▕')
        row.update(question=True,attention=True)
        self.assertIn('▏2  ¹²▕',plain(self.tabs(row,prefs)))
        row.update(state='idle',question=False,alert_type='finished',subagents=0)
        self.assertIn('▏2▕',plain(self.tabs(row,prefs)))


@unittest.skipUnless(views.fixtures.TMUX and views.fixtures.BASH,'native tmux and Bash required')
class Markers(unittest.TestCase):
    setUp = views.Terminal.setUp
    publish = views.Terminal.publish
    snapshot = views.Terminal.snapshot

    def marker(self,*states):
        self.snapshot(*states)
        return self.inner('display-message','-p','#{E:@dots-window-marker}')

    def configure(self, template='none', digits='superscript', codex='', *, window_digits='decimal', modes=None):
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        data['tmux']['settings']['indicators']['subagents'].update(format=template,digits=digits)
        for state, mode in (modes or {}).items():
            data['tmux']['settings']['indicators'][state]['icon_mode'] = mode
        data['tmux']['settings']['windows']['digits']=window_digits
        data['tmux']['icons']['harness'].update(codex=codex,claude='',pi='Pi')
        path.write_text(json.dumps(data))
        self.publish()

    def configure_slices(self, modes=None):
        profile = self.fx.repo/'profiles/termux'
        (profile/'icons.toml').write_text('[apps.tmux.harness]\ncodex="slice"\nclaude="slice"\npi="slice"\n'
                                         '[apps.tmux.status]\nthinking="slice"\n')
        self.configure(modes=modes)
        # Use fixed job results before attaching any client. No provider is needed.
        self.inner('set-option','-g','@dots-slice-codex-job','󰪡')
        self.inner('set-option','-g','@dots-slice-claude-job','󰪥')

    def test_slice_changes_without_republishing(self):
        self.configure_slices(CLASSIC)
        # The session-scoped job only expands in an attached client.
        outer = views.Terminal.attach_view(self)
        self.fx.await_screen(outer,'view',lambda rows: len(rows)>1 and '󰪡' in rows[1])
        for glyph in SLICES:
            self.inner('set-option','-g','@dots-slice-codex-job',glyph)
            self.assertEqual(plain(self.marker('idle')),glyph+'\u00a0')
        self.inner('set-option','-g','@dots-slice-codex-job','󰝦')
        self.assertEqual(plain(self.marker('working','waiting','agents3')), '󰝦  ³')
        self.assertEqual(plain(self.marker('working','claude','agents2')), '󰪥\u00a0²')
        self.assertEqual(plain(self.marker('question','pi','agents1')), 'Pi  ¹')
        self.assertEqual(plain(self.marker('working','thinking','agents2')), 'slice ²')
        self.inner('set-option','-g','@dots-slice-claude-job','')
        self.assertEqual(plain(self.marker('working','claude','agents2')), '\u00a0²')
        self.assertEqual(plain(self.marker('idle','plan')), '󰝦\u00a0')
        self.inner('set-option','-g','@dots-slice-codex-job','')
        self.assertEqual(plain(self.marker('question','agents3')), '  ³')

    def test_attached_slice_in_window_and_borrowed_marker(self):
        self.configure_slices()
        outer = views.Terminal.attach_view(self)
        for width in (40,66,80,120):
            outer('resize-window','-t','view','-x',str(width),'-y','24')
            for name, tokens, label in (
                ('fixture', ('idle',), '▕▏\u00a0▕'),
                ('fixture', ('idle','named'), '▕▏\u00a0▕'),
                ('ai', ('idle','named','plan'), 'ai \u00a0▕'),
                ('ai', ('idle','agents3'), 'ai \u00a0³'),
                ('ai', ('waiting',), 'ai ▕'),
                ('ai', ('working','waiting','agents2'), 'ai  ²'),
            ):
                self.inner('rename-window',name)
                self.snapshot(*tokens)
                self.inner('refresh-client','-S')
                self.fx.await_screen(outer,'view',lambda rows: len(rows)>1 and label in rows[1])
            for name, tokens, label, glyph, fg in (
                ('fixture', ('working','plan'), '▕▏󰪡\u00a0', '󰪡', (221,102,204)),
                ('fixture', ('working','agents3'), '▕▏󰪡\u00a0³', '󰪡', (171,205,239)),
                ('ai', ('working','agents3'), 'ai 󰪡\u00a0³', '󰪡', (171,205,239)),
                ('ai', ('idle','claude','attention','finished'), '▏ai 󰄴\u00a0▕', '󰄴', (85,255,85)),
                ('ai', ('idle','attention','finished','plan_ready'), '▏ai 󰘥\u00a0▕', '󰘥', (255,255,0)),
                ('󰄬', ('idle','todo','todo_label','todo_idle'), '▕▏󰄴\u00a0', '󰄴', (204,221,238)),
                ('󰄬', ('working','todo','todo_label'), '▕▏󰪡\u00a0', '󰪡', (171,205,239)),
            ):
                self.inner('rename-window',name)
                self.snapshot(*tokens)
                self.inner('refresh-client','-S')
                row = self.fx.await_screen(outer,'view',lambda rows: len(rows)>1
                    and label in self.fx.plain(rows[1]) and self.fx.colors_at(rows[1],glyph)['fg']==fg,
                    styled=True)[1]
                self.assertEqual(self.fx.plain(row).count(glyph),1)
                if 'agents3' in tokens:
                    self.assertEqual(self.fx.colors_at(row,'³')['fg'], (85,85,255))
                    self.assertTrue(self.fx.bold_at(row,'³'))
                if 'todo_label' in tokens:
                    self.assertNotIn('󰄬', self.fx.plain(row))
                    self.assertEqual(self.inner('display-message','-p','#{window_name}'),name)
                self.assertEqual(self.fx.colors_at(row,glyph),self.fx.colors_at(row,glyph,1))

    def test_personal_and_off(self):
        self.configure(modes=CLASSIC)
        for tokens, label in (((), ''), (('claude',), ''), (('pi',), 'Pi')):
            for state, suffix in (('working',''), ('waiting',' '), ('blocked',''), ('question',' ')):
                text = self.marker(state,*tokens,'agents112')
                gap = '\u00a0' if not suffix and label != 'Pi' else ' '
                self.assertEqual(plain(text),label+suffix+gap+'¹¹²')
                cells = styled_cells(text)
                marker_color = cells[0][1].get('fg')
                self.assertEqual({s.get('fg') for c,s in cells[:-3] if c!=' '}, {marker_color})
                self.assertEqual({s.get('fg') for _,s in cells[-3:]}, {marker_color if tokens else '#5555ff'})
        text = self.marker('working','plan','waiting','agents3')
        self.assertEqual(plain(text),'  ³')
        cells = styled_cells(text)
        self.assertEqual({s['fg'] for _,s in cells[:-1]}, {'#dd66cc'})
        self.assertEqual((cells[-1][1]['fg'], cells[-1][1]['bold']), ('#5555ff',True))
        self.assertEqual(plain(self.marker('idle','attention','finished','plan_ready')),'\u00a0')
        self.assertEqual(plain(self.marker('idle','claude')),'\u00a0')
        self.assertEqual(plain(self.marker('idle','pi')),'Pi')
        self.configure("custom '*' *,}#(touch BAD)#{pane_id}",'subscript','off')
        self.assertEqual(plain(self.marker('idle')),'')
        self.assertEqual(plain(self.marker('waiting')),'')
        self.assertEqual(plain(self.marker('question','agents2')),' custom * ₂,}#(touch BAD)#{pane_id}')
        self.assertFalse((self.fx.home/'BAD').exists())

    def test_codex_count_style_in_native_and_configured_markers(self):
        self.inner('set-option','-g','@dots-codex-frame','')
        def count(fg, bold, label=' 3'):
            text = self.marker('working','agents3')
            self.assertEqual(plain(text), label)
            cells = styled_cells(text)
            number = cells[2][1]
            self.assertEqual((number['fg'],number['bold']), (fg,bold))
            if label.endswith(')'):
                self.assertEqual(cells[-1][1]['fg'], cells[0][1]['fg'])
                self.assertTrue(cells[-1][1]['bold'])

        count('brightblue', True)
        self.assertNotEqual(styled_cells(self.marker('working','claude','agents3'))[-1][1].get('fg'),
                            'brightblue')
        self.configure(digits='decimal')
        count('#5555ff', True)
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        data['tmux']['formatting']['indicators']['working']['after'] = ')'
        path.write_text(json.dumps(data))
        colors = self.fx.repo/'profiles/termux/colors.toml'
        colors.write_text('[apps.tmux.agents.subagent_count]\nfg="#123abc"\nbold=false\n')
        self.publish()
        count('#123abc', False, ' 3)')
        with colors.open('a') as stream:
            stream.write('[apps.tmux.indicators.subagents]\nfg="#bbccdd"\n')
        self.publish()
        count('#bbccdd', False, ' 3)')

    def test_editor_pid_and_color_override(self):
        profile = self.fx.repo/'profiles/termux/colors.toml'
        profile.write_text('[apps.tmux.indicators.subagents]\nfg="#bbccee"\n'
                           '[apps.tmux.indicators.editor.normal]\nfg="#112233"\n'
                           '[apps.tmux.indicators.editor.insert]\nfg="#123abc"\n'
                           '[apps.tmux.harness.claude.working]\nfg="#aabbcc"\n')
        self.configure('sa:*')
        text = self.marker('working','claude','agents9')
        self.assertEqual(plain(text),'\u00a0sa:⁹')
        self.assertEqual(styled_cells(text)[0][1]['fg'],'#aabbcc')
        self.assertEqual(styled_cells(text)[1][1]['fg'],'#aabbcc')
        self.assertEqual(styled_cells(text)[-1][1]['fg'],'#bbccee')
        for pid,color in ((180,'#112233'),(18,'#123abc')):
            self.inner('set-option','-p','@dots-codex-editor',str(pid)+':insert')
            text = self.marker('idle','editing18','editor_normal')
            self.assertEqual(plain(text), ('󰰔' if pid==180 else '󰰅')+'\u00a0')
            self.assertEqual(styled_cells(text)[0][1]['fg'],color)
        text = self.marker('idle','editing18','editor_normal','attention','finished')
        self.assertNotIn('#123abc',text)
        self.assertEqual(plain(text),'󰄴\u00a0')
        for mode, glyph in (('edit','󰣕'),('harness','')):
            self.configure(modes={'editor':mode})
            text = self.marker('idle','editing18','editor_normal')
            self.assertEqual(plain(text),glyph+'\u00a0')
            self.assertEqual(styled_cells(text)[0][1]['fg'],'#123abc')

    def test_single_dynamic_icon_and_precedence(self):
        self.configure_slices()
        for mode,glyph in (('normal','󰰔'),('terminal','󰰦'),('visual','󰰬'),
                           ('command','󰯳'),('insert','󰰅'),('replace','󰰠')):
            with self.subTest(mode=mode):
                self.assertEqual(plain(self.marker('idle','editor_'+mode,'agents3')),glyph+'\u00a0³')
        for states, glyph in (
                (('idle','todo','todo_idle'), '󰄴'),
                (('idle','todo','editor_insert','attention','finished'), '󰄴'),
                (('idle','attention','finished','plan_ready'), '󰘥'),
                (('waiting','attention','question'), '󰘥'),
                (('waiting','question','editor_normal'), '󰘥')):
            self.assertEqual(plain(self.marker(*states)),glyph+'\u00a0')
            trace=self.inner('display-message','-vp','#{E:@dots-window-marker}')
            self.assertNotIn("format '@dots-slice-codex-job' found:",trace)
        for flag in ('claude','pi'):
            self.assertEqual(plain(self.marker('question',flag,'agents1')),'󰘥\u00a0¹')
        for tokens, glyph in ((('idle',),'\u00a0'), (('idle','named'),'\u00a0'), (('idle','plan'),'\u00a0'),
                              (('waiting',),''), (('working','waiting'),'')):
            self.assertEqual(plain(self.marker(*tokens)), glyph)
            trace = self.inner('display-message','-vp','#{E:@dots-window-marker}')
            self.assertNotIn("format '@dots-slice-codex-job' found:",trace)
        self.configure(modes={'waiting':'harness'})
        self.assertEqual(plain(self.marker('working','waiting','pi')),'Pi')
        self.assertEqual(plain(self.marker('blocked','pi')),'Pi')

    def test_hidden_harness_preserves_triggers_and_manual_window_names(self):
        self.configure(codex='off')
        self.inner('rename-window','󰄬')
        def name(*states):
            self.snapshot(*states)
            return self.inner('display-message','-p','#{E:@dots-window-name}')
        self.assertEqual(name('working','todo','todo_label'),'󰄬')
        self.assertEqual(name('idle','todo','todo_label','todo_idle'),'')
        self.assertEqual(name('idle','todo','todo_idle'),'󰄬')
        self.assertEqual(plain(self.marker('question','agents3')),'󰘥\u00a0³')
        self.assertEqual(plain(self.marker('idle','editor_normal')),'󰰔\u00a0')
        self.inner('rename-window','renamed')
        self.assertEqual(name('idle','todo','todo_idle'),'renamed')

    def test_multiple_sessions_and_missing_session_component(self):
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        cfg = data['tmux']['settings']['session']
        cfg.update(multiple=True)
        path.write_text(json.dumps(data))
        self.publish()
        self.snapshot('idle')
        outer = views.Terminal.attach_view(self)
        self.fx.await_screen(outer,'view',lambda rows: len(rows)>1 and 'fixture' in rows[1])
        for width in (40, 53, 80, 120):
            outer('resize-window','-t','view','-x',str(width),'-y','24')
            self.inner('refresh-client','-S')
            self.fx.await_screen(outer,'view',lambda rows: len(rows)>1 and
                '▏fixture▕▏\u00a0▕' in rows[1] and rows[1].count('') == 1)
        cfg.update(multiple=False)
        data['tmux']['formatting']['main_left'] = ['windows']
        path.write_text(json.dumps(data))
        self.publish()
        self.snapshot('idle','named')
        self.assertEqual(plain(self.inner('display-message','-p','#{E:@dots-window-format}')), '▏\u00a0▕')
        self.assertEqual(self.inner('display-message','-p','#{E:@dots-session-marker}'), '')
        cfg.update(show_name=False,show_number=False)
        data['tmux']['formatting']['main_left'] = ['session','windows']
        path.write_text(json.dumps(data))
        self.publish()
        self.snapshot()
        self.assertEqual(plain(self.inner('display-message','-p','#{E:status-left}')), '')
        self.snapshot('idle')
        self.assertEqual(plain(self.inner('display-message','-p','#{E:status-left}')), '▏\u00a0▕')

    def test_todo_harness_is_independent_of_thread_status(self):
        self.configure_slices(modes={'todo_idle':'harness'})
        outer = views.Terminal.attach_view(self)
        self.fx.await_screen(outer,'view',lambda rows: len(rows)>1 and '' in rows[1])
        self.assertEqual(plain(self.marker('idle','named')), '\u00a0')
        for tokens in (('idle','todo_idle'),('idle','todo_idle','named','plan')):
            self.assertEqual(plain(self.marker(*tokens)), '󰪡\u00a0')
        prefs = dict(icons={'harness.codex':'slice'}, options={'indicators':{
            'open':{'text':'OPEN'},'todo_idle':{'icon_mode':'harness'}}})
        marker, layers, provider, _, _ = termux_tabs.tab_marker(dict(state='idle',todo=True,plan=True),None,prefs)
        self.assertEqual((marker,layers,provider),('\u00a0',['open','plan_idle'],'codex'))
        prefs['icons']['harness.codex']='off'
        self.assertEqual(termux_tabs.tab_marker(dict(state='idle',todo=True),None,prefs)[0],'')

    def test_todo_singleton_when_session_cannot_borrow_marker(self):
        self.inner('rename-window','󰄬')
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        for multiple,left in ((True,['session','windows']), (False,['windows'])):
            data['tmux']['settings']['session']['multiple'] = multiple
            data['tmux']['formatting']['main_left'] = left
            path.write_text(json.dumps(data))
            self.publish()
            self.snapshot('idle','todo','todo_label','todo_idle')
            self.assertEqual(plain(self.inner('display-message','-p','#{E:@dots-window-format}')), '▏󰄴\u00a0▕')
            self.assertEqual(self.inner('display-message','-p','#{E:@dots-session-marker}'), '')

    def test_explicit_text_spinner_and_background_wait_styles(self):
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        tmux = data['tmux']
        settings = tmux['settings']['indicators']
        fmt = tmux['formatting']['indicators']
        fmt['working']['before']='A'
        fmt['waiting']['before']='W'
        for key in ('working','thinking','plan'):
            settings[key]['text']=key.upper()
        tmux['colors']['indicators'].update(working={'fg':'#aaaabb'},waiting={'fg':'#11aa22'})
        path.write_text(json.dumps(data))
        self.publish()
        self.inner('set-option','-g','@dots-codex-frame','')
        self.assertEqual(plain(self.marker('working')), 'AWORKING')
        self.assertEqual(plain(self.marker('working','thinking')), 'ATHINKING')
        self.assertEqual(plain(self.marker('working','thinking','plan')), 'APLAN')
        for tokens in [('waiting',),('working','waiting'),('working','thinking','waiting')]:
            result=self.marker(*tokens)
            self.assertEqual(plain(result),'W')
            self.assertIn('#11aa22',result)
        self.assertEqual(plain(self.marker('blocked')), 'W\u00a0')
        self.assertEqual(styled_cells(self.marker('working','plan','waiting'))[-1][1]['fg'],'#dd66cc')
        prefs = json.loads((self.generation/'preferences.json').read_text())['apps']['tmux']
        state=dict(state='working',thinking=True,background_wait=True)
        self.assertIn('W',plain(views.Views.tabs(self,state,prefs)))
        settings['waiting']['icon_mode']='suffix'
        settings['plan']['text']=''
        path.write_text(json.dumps(data))
        self.publish()
        self.assertEqual(plain(self.marker('working','plan')), '')
        result=self.marker('working','thinking','waiting')
        self.assertEqual(plain(result),'ATHINKING W')
        self.assertEqual(styled_cells(result)[-1][1]['fg'],'#11aa22')
        prefs = json.loads((self.generation/'preferences.json').read_text())['apps']['tmux']
        self.assertIn('ATHINKING W',plain(views.Views.tabs(self,state,prefs)))

    def test_distinct_alert_formatting(self):
        path=self.fx.repo/'default/config.json'
        data=json.loads(path.read_text())
        tmux=data['tmux']
        for key in ('attention','finished','question','plan_ready'):
            tmux['formatting']['indicators'][key]['before']=key+'-'
            tmux['settings']['indicators'][key]['text']=key.upper()
        path.write_text(json.dumps(data))
        self.publish()
        prefs=json.loads((self.generation/'preferences.json').read_text())['apps']['tmux']
        for key, flags in [('attention',()),('question',('question',)),('finished',('finished',)),
                           ('plan_ready',('finished','plan_ready'))]:
            label=key+'-'+key.upper()
            self.assertEqual(plain(self.marker('idle','attention',*flags)),label)
            row=dict(state='idle',attention=True,question=key=='question',
                     alert_type=key if 'finished' in flags else 'regular')
            self.assertIn(label,plain(views.Views.tabs(self,row,prefs)))

    def test_custom_dynamic_icons_are_literal_and_keep_state_text(self):
        path = self.fx.repo/'profiles/termux/icons.toml'
        path.write_text('[apps.tmux.editor]\ninsert="I"\n'
                        '[apps.tmux.status]\nquestion="Q"\nquestion_suffix="?"\ncheck="C"\n'
                        'edit="X,}#(touch BAD)#{pane_id}"\n')
        self.configure(codex='B')
        self.assertEqual(plain(self.marker('question')), 'Q')
        self.assertEqual(plain(self.marker('idle','attention','finished')), 'C')
        self.assertEqual(plain(self.marker('idle','attention','finished','plan_ready')), 'Q')
        self.assertEqual(plain(self.marker('idle','editor_insert')), 'I')
        self.configure(codex='B',modes={'question':'suffix','editor':'edit'})
        self.assertEqual(plain(self.marker('question')), 'B ?')
        self.assertEqual(plain(self.marker('idle','editor_insert')), 'X,}#(touch BAD)#{pane_id}')
        self.assertFalse((self.fx.home/'BAD').exists())
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        for state in ('question','waiting','attention','plan_ready'):
            data['tmux']['settings']['indicators'][state]['text']=state
        path.write_text(json.dumps(data))
        self.configure(codex='B',modes={'question':'question'})
        self.assertEqual(plain(self.marker('question')), 'question')
        self.assertEqual(plain(self.marker('waiting')), 'waiting')
        self.assertEqual(plain(self.marker('idle','attention')), 'attention')
        self.assertEqual(plain(self.marker('idle','attention','finished')), 'C')
        self.assertEqual(plain(self.marker('idle','attention','finished','plan_ready')), 'plan_ready')

    def test_unfocused_icon_keeps_its_padding_after_window_switch(self):
        self.configure()
        self.inner('rename-window','agent')
        shell = self.inner('new-window','-d','-P','-F','#{window_id}','-n','shell','sleep 120')
        outer = views.Terminal.attach_view(self)
        for width in (40,66,80,120):
            outer('resize-window','-t','view','-x',str(width),'-y','24')
            for tokens in (('idle',), ('idle','plan')):
                self.snapshot(*tokens)
                for target,inactive in ((self.window,False),(shell,True)):
                    fg = (221,102,204) if 'plan' in tokens else (119,136,153) if inactive else (204,221,238)
                    self.inner('select-window','-t',target)
                    self.inner('refresh-client','-S')
                    rows = self.fx.await_screen(outer,'view',lambda rows: len(rows)>1
                        and 'agent ' in self.fx.plain(rows[1])
                        and self.fx.dim_at(rows[1],'agent') == inactive
                        and self.fx.colors_at(rows[1],'')['fg'] == fg,styled=True)
                    # Inspect the attached client's output, including style escapes.
                    self.assertIn('\u00a0',rows[1])

    def test_idle_focus_and_overrides(self):
        self.configure()
        shell = self.inner('new-window','-d','-P','-F','#{window_id}','-n','shell','sleep 120')
        def check(active,inactive,pi=None):
            for target,fg in ((self.window,active),(shell,inactive)):
                self.inner('select-window','-t',target)
                for harness in ('codex','claude','pi'):
                    self.snapshot('idle',harness,'agents3')
                    marker = self.inner('display-message','-p','-t',self.window,'#{E:@dots-window-marker}')
                    self.assertTrue(plain(marker).endswith('³'))
                    cells = styled_cells(marker)
                    color = pi if harness=='pi' and pi else fg
                    self.assertEqual({s['fg'] for _,s in cells[:-1]}, {color})
                    self.assertEqual(cells[-1][1]['fg'], '#5555ff' if harness=='codex' else color)
        check('#ccddee','#778899')
        profile = self.fx.repo/'profiles/termux/colors.toml'
        profile.write_text('[apps.tmux.indicators.open.active]\nfg="#992233"\n'
                           '[apps.tmux.indicators.open.inactive]\nfg="#123456"\n'
                           '[apps.tmux.harness.pi.open]\nfg="#aa1133"\n')
        self.publish()
        check('#992233','#123456','#aa1133')
        with profile.open('a') as stream:
            stream.write('[apps.tmux.indicators.open]\nfg="#443322"\n')
        self.publish()
        check('#443322','#443322','#aa1133')

    def test_project_heading_overrides_merge_by_field(self):
        profile = self.fx.repo/'profiles/termux/colors.toml'
        def check(state,fg,bg,bold):
            key = '#{E:@dots-project-'+state
            text = self.inner('display-message','-p',key+'-before}X'+key+'-after}')
            self.assertEqual(plain(text),'▏X▕')
            (_, before), (_, style), (_, after) = styled_cells(text)
            self.assertEqual((style['fg'],style['bg'],style['bold']),(fg,bg,bold))
            for edge in (before, after):
                self.assertEqual((edge['fg'], edge['bg']), ('#112233', bg))
        self.publish()
        check('active','#00ffff','#654321',True)
        check('inactive','#888888','#223344',False)
        check('parent','#00ffff','#445566',False)
        profile.write_text('[apps.tmux.windows.project.active]\nfg="#123456"\nbold=false\n'
                           '[apps.tmux.windows.project.inactive]\nbg="#778899"\nbold=true\n')
        self.publish()
        check('active','#123456','#654321',False)
        check('inactive','#888888','#778899',True)
        check('parent','#123456','#445566',False)
        with profile.open('a') as stream:
            stream.write('[apps.tmux.windows.project.parent]\nfg="#abcdef"\nbold=true\n')
        self.publish()
        check('active','#123456','#654321',False)
        check('parent','#abcdef','#445566',True)

    def test_window_order_publication_and_reset(self):
        path = self.fx.repo/'profiles/termux/profile.json'
        original = json.loads(path.read_text())
        for order in ('hierarchy','manual','hierarchy'):
            data = dict(original,apps={'tmux':{'windows':{'order':'manual'}}}) if order=='manual' else original
            path.write_text(json.dumps(data))
            self.publish()
            self.assertEqual(self.inner('show-options','-gqv','@dots-window-order'),order)

    def test_window_digits_preserve_targets_alerts_and_subagent_style(self):
        def render(window,fmt):
            return self.inner('display-message','-p','-t',window,fmt)
        self.configure()
        self.assertEqual(render(self.window,'#{E:@dots-window-number}'),'')
        self.inner('set-option','-g','renumber-windows','off')
        first = self.window
        self.window = self.inner('new-window','-d','-t',':1002','-P','-F','#{window_id}',
                                 '-n','fixture','sleep 120')
        for name,glyphs in DIGITS.items():
            with self.subTest(style=name):
                self.configure(window_digits=name)
                pad = '\u00a0' if name.startswith(('md-numeric-box','md-numeric-circle')) else ''
                shown = ''.join(glyphs[i]+pad for i in (1,0,0,2))
                self.assertEqual(render(first,'#{E:@dots-window-number}'),glyphs[0]+pad)
                self.assertEqual(render(self.window,'#I #{E:@dots-window-number}'),'1002 '+shown)
                for flags in (('working',),('idle','attention','finished')):
                    self.snapshot(*flags,'agents3')
                    result = render(self.window,'#{E:@dots-window-format}')
                    label = plain(result)
                    body = shown+(' 󰄴\u00a0³' if 'attention' in flags else ' \u00a0³')
                    self.assertEqual(label,'▏'+body+'▕')
                    cells = styled_cells(result)
                    for pos in (0,-1):
                        self.assertEqual(cells[pos][1]['fg'], '#112233')
                    self.assertEqual(cells[1][1]['fg'], '#778899')
                    self.assertTrue(cells[1][1]['bold'])
                    if 'attention' in flags:
                        self.assertEqual(cells[len(shown)+2][1]['fg'], '#55ff55')

    def test_attached_label_padding_and_count_at_narrow_widths(self):
        self.configure('*',modes=CLASSIC)
        outer = views.Terminal.attach_view(self)
        self.inner('rename-window','ai')
        for width in (40,80,120):
            outer('resize-window','-t','view','-x',str(width),'-y','24')
            for tokens,label in ((('idle','attention','finished'),'▏ai \u00a0▕'),
                                 (('idle','claude','attention','finished'),'▏ai \u00a0▕'),
                                 (('working','agents3'),'ai \u00a0 ³')):
                self.snapshot(*tokens)
                self.inner('refresh-client','-S')
                row = self.fx.await_screen(outer,'view',lambda rows: len(rows)>1 and
                    label in self.fx.plain(rows[1]), styled=True)[1]
                for index,char in enumerate(label):
                    if char in '':
                        self.assertEqual(self.fx.colors_at(row,label,index),
                                         self.fx.colors_at(row,label,index+1))


if __name__=='__main__':
    unittest.main()
