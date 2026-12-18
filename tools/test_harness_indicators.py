#!/usr/bin/env python3
"""Harness aggregation, rendered tmux marker groups and inert count formats."""
import json
import unittest
import test_codex_plan_views as views
from harness_indicators import DIGITS, FORMATS, count_text
from test_codex_attention import attention, styled_cells


def plain(text):
    return ''.join(char for char, _ in styled_cells(text))


class Groups(unittest.TestCase):
    tabs = views.Views.tabs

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
            self.assertIn('[2 '+glyph+'\u00a0]', plain(self.tabs(state,prefs)))
            self.assertEqual(plain(self.tabs(state,prefs,width=10)),' 1 │[2 '+glyph+'\u00a0]')
            self.assertEqual(plain(self.tabs(state,prefs,width=9)),' 1 │>')
            state.update(state='working',attention=False,subagents=3)
            text = self.tabs(state,prefs)
            self.assertIn('2 '+glyph+'\u00a03',plain(text))
            i = plain(text).index(glyph)
            cells = styled_cells(text)
            self.assertEqual(cells[i][1],cells[i+1][1])
            self.assertEqual(cells[i+2][1]['fg'],'#abcdef')
            state.update(question=True,attention=True,subagents=0)
            self.assertIn('[2 '+glyph+' ]',plain(self.tabs(state,prefs)))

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
        self.assertEqual(plain(text),' 1 │ 2 Pi  ¹² ')
        self.assertEqual({s['fg'] for c,s in styled_cells(text) if c in 'Pi¹²'}, {'#ff77ff'})
        self.assertEqual(plain(self.tabs(dict(row,state='idle'),prefs)),' 1 │ 2 ')
        prefs['icons']['harness.pi']='off'
        self.assertEqual(plain(self.tabs(row,prefs)), ' 1 │ 2  ¹² ')
        row.update(question=True,attention=True)
        self.assertIn('[2  ¹²]',plain(self.tabs(row,prefs)))
        row.update(state='idle',question=False,alert_type='finished',subagents=0)
        self.assertIn('[2]',plain(self.tabs(row,prefs)))


@unittest.skipUnless(views.fixtures.TMUX and views.fixtures.BASH,'native tmux and Bash required')
class Markers(unittest.TestCase):
    setUp = views.Terminal.setUp
    publish = views.Terminal.publish
    snapshot = views.Terminal.snapshot

    def marker(self,*states):
        self.snapshot(*states)
        return self.inner('display-message','-p','#{E:@dots-window-marker}')

    def configure(self, template='none', digits='superscript', codex='', *, window_digits='decimal'):
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        data['tmux']['settings']['indicators']['subagents'].update(format=template,digits=digits)
        data['tmux']['settings']['windows']['digits']=window_digits
        data['tmux']['icons']['harness'].update(codex=codex,claude='',pi='Pi')
        path.write_text(json.dumps(data))
        self.publish()

    def test_personal_and_off(self):
        self.configure()
        for tokens, label in (((), ''), (('claude',), ''), (('pi',), 'Pi')):
            for state, suffix in (('working',''), ('waiting',' '), ('blocked',''), ('question',' ')):
                text = self.marker(state,*tokens,'agents112')
                gap = '\u00a0' if not suffix and label != 'Pi' else ' '
                self.assertEqual(plain(text),label+suffix+gap+'¹¹²')
                self.assertEqual(len({style.get('fg') for c,style in styled_cells(text) if c!=' '}),1)
        text = self.marker('working','plan','waiting','agents3')
        self.assertEqual(plain(text),'  ³')
        self.assertEqual({s['fg'] for _,s in styled_cells(text)}, {'#dd66cc'})
        self.assertEqual(plain(self.marker('idle','attention','finished','plan_ready')),'\u00a0')
        self.assertEqual(plain(self.marker('idle','claude')),'\u00a0')
        self.assertEqual(plain(self.marker('idle','pi')),'Pi')
        self.configure("custom '*' *,}#(touch BAD)#{pane_id}",'subscript','off')
        self.assertEqual(plain(self.marker('idle')),'')
        self.assertEqual(plain(self.marker('waiting')),'')
        self.assertEqual(plain(self.marker('question','agents2')),' custom * ₂,}#(touch BAD)#{pane_id}')
        self.assertFalse((self.fx.home/'BAD').exists())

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
            self.assertEqual(styled_cells(text)[0][1]['fg'],color)
        text = self.marker('idle','editing18','editor_normal','attention','finished')
        self.assertNotIn('#123abc',text)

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
                    self.assertEqual({s['fg'] for _,s in styled_cells(marker)},
                                     {pi if harness=='pi' and pi else fg})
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
            text = self.inner('display-message','-p','#{E:@dots-project-'+state+'-style}X')
            _, style = styled_cells(text)[0]
            self.assertEqual((style['fg'],style['bg'],style['bold']),(fg,bg,bold))
        self.publish()
        check('active','#aabbcc','#654321',True)
        check('inactive','#888888','#223344',False)
        check('parent','#aabbcc','#445566',False)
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
                pad = '' if name in ('decimal','superscript','subscript','md-numeric') else '\u00a0'
                shown = ''.join(glyphs[i]+pad for i in (1,0,0,2))
                self.assertEqual(render(first,'#{E:@dots-window-number}'),glyphs[0]+pad)
                self.assertEqual(render(self.window,'#I #{E:@dots-window-number}'),'1002 '+shown)
                for flags in (('working',),('idle','attention','finished')):
                    self.snapshot(*flags,'agents3')
                    label = plain(render(self.window,'#{E:@dots-window-format}'))
                    body = shown+' \u00a0³'
                    self.assertEqual(label,'['+body+']' if 'attention' in flags else ' '+body+' ')

    def test_attached_label_padding_and_count_at_narrow_widths(self):
        self.configure('*')
        outer = views.Terminal.attach_view(self)
        self.inner('rename-window','ai')
        for width in (40,80,120):
            outer('resize-window','-t','view','-x',str(width),'-y','24')
            for tokens,label in ((('idle','attention','finished'),'[ai \u00a0]'),
                                 (('idle','claude','attention','finished'),'[ai \u00a0]'),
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
