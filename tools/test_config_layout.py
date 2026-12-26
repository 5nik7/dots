#!/usr/bin/env python3
"""Native placement fragments on a private tmux server with owned adapters."""
import json
import re
import shutil
import unittest
from pathlib import Path
import sys
import test_tmux_status as fixtures
sys.path.insert(0,str(fixtures.REPO/'lib/dots'))
from tmux_config import layout,validate_layout
from unittest.mock import patch

@unittest.skipUnless(fixtures.TMUX,'tmux unavailable')
class Layout(unittest.TestCase):
    def setUp(self):
        fixtures.TmuxStatus.setUp(self)
        shutil.copy2(fixtures.REPO/'config/tmux/tmux.conf',self.repo/'config/tmux/tmux.conf')
        self.defaults=json.loads((fixtures.REPO/'default/config.json').read_text())
        self.selected=dict(facts=dict(platform='termux'),layers=[],current='termux')
    android_snapshot=fixtures.TmuxStatus.android_snapshot
    weather_stub=fixtures.TmuxStatus.weather_stub
    snapshot=fixtures.TmuxStatus.snapshot
    stub=fixtures.TmuxStatus.stub
    server=fixtures.TmuxStatus.server
    write_config=fixtures.TmuxStatus.write_config

    def publish(self,tmux):
        (self.repo/'default/config.json').write_text(json.dumps(self.defaults))
        text=layout(self.repo,self.selected)
        path=self.root/'layout.conf';path.write_text(text)
        tmux('source-file',str(path))
        return text

    def test_editor_padding_and_literal_window_overrides(self):
        tmux, _ = self.server('edges')
        tmux('source-file', str(self.write_config(workspace_hooks=False)))
        tmux('set', '-gw', 'automatic-rename', 'off')
        tmux('set', '-g', 'renumber-windows', 'off')
        tmux('rename-session', 'dots')
        tmux('rename-window', 'dots')
        tmux('move-window', '-s', 'dots:0', '-t', 'dots:1')
        for index in ('2', '3'):
            tmux('new-window', '-d', '-t', 'dots:' + index, '-n', 'dots', 'sleep 120')
        tmux('set', '-g', '@dots-codex-usage', '')
        tmux('set', '-g', '@dots-git-snapshot', '')

        def row():
            self.publish(tmux)
            rendered = tmux('display-message', '-p', '#{E:status-format[1]}')
            # tmux expands both overflow markers, then hides them when the list fits.
            rendered = rendered.replace('#[list=left-marker]<#[list=right-marker]>', '')
            return re.sub(r'#\[[^]]*\]', '', rendered)

        tmux('set', '-g', '@dots-codex-snapshot', '|@1:idle|@1:named|')
        self.assertEqual(row(), '▏dots▕▏1▕▏2 \u00a0▕▏3▕')
        tmux('set', '-g', '@dots-codex-snapshot', '|@0:editor_insert|')
        self.assertEqual(row(), '▏dots▕▏1 󰰅\u00a0▕▏2▕▏3▕')
        windows = self.defaults['tmux']['formatting']['windows']
        windows.update(before='(', after='', separator=' / ')
        self.assertEqual(row(), '▏dots▕(1 󰰅\u00a0 / (2 / (3')

    def test_tabs_budget_counts_only_visible_divider_cells(self):
        tmux, _ = self.server('tabs-budget')
        tmux('source-file', str(self.write_config(workspace_hooks=False)))
        for refreshed in (False, True):
            if refreshed:
                tmux('set', '-g', '@dots-termux-tabs-space', 'old')
                self.publish(tmux)
            for name in ('clock', 'battery'):
                tmux('set', '-g', f'@dots-termux-{name}-width', '8')
            # An 80-column client reserves one outer margin and two widgets.
            for glyph, available in (('', 63), ('┃', 62), ('界', 61), ('', 63)):
                with self.subTest(refreshed=refreshed, glyph=glyph):
                    tmux('set', '-g', '@dots-icon-navigation-separator', glyph)
                    self.assertEqual(tmux('display-message', '-p', '#{E:@dots-termux-tabs-space}'),
                                     str(available))

    def test_native_git_slot_survives_reload_while_visible(self):
        config = str(self.write_config(workspace_hooks=False))
        for base in (1, 2):
            tmux, _ = self.server('git-slot-' + str(base), termux=base == 2)
            for _ in range(2):
                tmux('source-file', config)
                slot = tmux('show', '-gqv', 'status-format[' + str(base) + ']')
                self.assertEqual(slot, '#{E:@dots-gitmux-row}')
                tmux('set', 'status', str(base + 1))

    def test_separate_git_row_and_animated_codex_only(self):
        tmux, _ = self.server('dynamic-rows')
        tmux('source-file', str(self.write_config(workspace_hooks=False)))
        self.defaults['tmux']['icons']['harness']['codex']='slice'
        self.publish(tmux)
        tmux('set','-g','@dots-git-snapshot','HOST|main !1 ?2 +45-4')
        tmux('set','@dots-git-visible','1')
        def render(key):
            return re.sub(r'#\[[^]]*\]', '', tmux('display-message','-p','#{E:'+key+'}'))
        self.assertEqual(render('status-format[2]'), '▏HOST main !1 ?2 +45-4▕')
        self.assertNotIn('main',render('status-format[1]'))
        tmux('set','-u','@dots-git-visible')
        self.assertIn('main',render('status-format[1]'))
        tmux('set','-g','@dots-codex-frame','')
        tmux('set','-g','@dots-codex-snapshot','|@0:working|@0:agents2|')
        self.assertEqual(render('@dots-window-marker'),' 𝟸')
        for token, expected in (('',True), ('|@0:thinking|',True), ('|@0:claude|',False),
                                ('|@0:pi|',False), ('|@0:waiting|',False), ('|@0:question|',False)):
            tmux('set','-g','@dots-codex-snapshot','|@0:working|'+token)
            self.assertEqual('' in render('@dots-window-marker'), expected, token)
        self.defaults['tmux']['settings']['agents']['spinner']=False
        self.defaults['tmux']['settings']['git_row']=False
        self.publish(tmux)
        tmux('set','-g','@dots-codex-snapshot','|@0:working|')
        self.assertNotIn('',render('@dots-window-marker'))
        self.assertEqual(tmux('show','-gqv','@dots-git-row'),'0')

    def test_clock_fallback_uses_clock_foreground(self):
        tmux, _ = self.server('clock-preferences')
        tmux('source-file', str(self.write_config(workspace_hooks=False)))
        self.publish(tmux)
        tmux('set', '-g', '@dots-termux-clock-fg', '#123456')
        for phase in ('unknown','day','night',''):
            tmux('set', '-g', '@dots-termux-daylight', phase)
            actual = tmux('display-message','-p','#{E:@dots-termux-daylight-fg}')
            self.assertEqual(actual == '#123456', phase not in ('day','night'))

    def test_mode_switches_and_empty_labels(self):
        tmux,_=self.server('mode-switches')
        tmux('source-file',str(self.write_config(workspace_hooks=False)))
        settings=self.defaults['tmux']['settings']['indicators']
        def render():
            self.publish(tmux)
            raw=tmux('show','-gqv','status-right')
            for flag in ('pane_in_mode','client_prefix','window_zoomed_flag'):
                raw=raw.replace('#{?'+flag+',','#{?#{==:1,1},')
            return re.sub(r'#\[[^]]*\]','',tmux('display-message','-p',raw)) if raw else ''
        self.assertEqual(render(),'▏C▕▏PRFX▕▏ZOOM▕')
        settings['copy']['enabled']=False
        settings['prefix']['text']=''
        settings['zoom']['text']='Z,}#(touch BAD)'
        self.assertEqual(render(),'▏Z,}##(touch BAD)▕')
        settings['zoom']['enabled']=False
        self.assertEqual(render(),'')
        self.assertFalse((self.home/'BAD').exists())

    def test_codex_status_widths_bound_styled_field_expansions(self):
        tmux, _ = self.server('session-widths')
        tmux('source-file', str(self.write_config(workspace_hooks=False)))
        for published in (False, True):
            if published:
                self.publish(tmux)
            with self.subTest(published=published):
                # Verbose expansion counts repeated work independently of device speed.
                tmux('set', '-g', '@dots-window-marker', '#[bold]M#[default]')
                marker = tmux('display-message', '-vp', '#{E:@dots-window-styled-marker}')
                self.assertEqual(marker.count("format '@dots-window-marker' found:"), 1)
                self.assertIn('#[bold]M#[default]', marker.splitlines()[-1])
                tmux('set', '-g', '@dots-session-marker', '#[bold]界#[default]')
                tmux('set', '-g', '@dots-session-icon', 'G')
                tmux('set', '-g', '@dots-session-number', '0')
                for field, width, expected in (
                    ('marker', 'marker-width', '4'), ('icon', 'name-width', '10'),
                ):
                    trace = tmux('display-message', '-vp', '#{E:@dots-session-' + width + '}')
                    self.assertEqual(trace.splitlines()[-1], expected)
                    self.assertEqual(trace.count("format '@dots-session-" + field + "' found:"), 1)
                icon = tmux('display-message', '-vp', '#{E:@dots-remote-icon}')
                self.assertEqual(icon.count("format '@dots-git-snapshot' found:"), 1)
                self.assertNotIn("format '@dots-gitmux' found:", icon)
                tmux('set', '-g', 'status-right', '')
                client_width = int(tmux('display-message', '-p', '#{?client_width,#{client_width},80}'))
                for quota, reserved in (('#[bold]Q 10#[default]', 6), ('', 0)):
                    tmux('set', '-g', '@dots-codex-usage', quota)
                    space = tmux('display-message', '-vp', '#{E:@dots-gitmux-space}')
                    self.assertEqual(int(space.splitlines()[-1]), client_width - 10 - reserved)
                    self.assertEqual(space.count("format '@dots-codex-usage' found:"), 1)
                    self.assertNotIn("format '@dots-gitmux' found:", space)
                tmux('set', '-g', '@dots-gitmux-space', '65')
                tmux('set', '-g', '@dots-gitmux-limit', '48')
                width = tmux('display-message', '-vp', '#{E:@dots-gitmux-width}')
                self.assertEqual(width.splitlines()[-1], '48')
                self.assertEqual(width.count("format '@dots-gitmux-space' found:"), 1)
        self.defaults['tmux']['formatting']['codex_usage']['git_separator'] = ''
        self.publish(tmux)
        tmux('set', '-g', 'status-right', '')
        tmux('set', '-g', '@dots-codex-usage', '#[bold]Q 10#[default]')
        self.assertEqual(int(tmux('display-message', '-p', '#{E:@dots-gitmux-space}')), client_width - 14)

    def test_refresh_upgrades_legacy_jobs_and_keeps_overridden_snapshots(self):
        tmux, _ = self.server('legacy-providers')
        tmux('source-file', str(self.write_config(workspace_hooks=False)))
        def read(key):
            return tmux('show-options', '-gqv', '@dots-' + key)
        inventory, git = read('codex-snapshot'), read('git-snapshot')
        revision = 'DOTS_STATUS_REVISION=#{q:@dots-status-revision} '
        tabs = read('termux-numbers')
        battery = read('termux-battery')
        self.assertIn(' #{q:@dots-termux-bg}', battery)
        tmux('set', '-g', '@dots-termux-battery', battery.replace(' #{q:@dots-termux-bg}', ''))
        self.assertIn(revision, tabs)
        tmux('set', '-g', '@dots-termux-numbers', tabs.replace(revision, ''))
        tmux('set', '-g', '@dots-codex-snapshot', read('codex-job').replace(revision, ''))
        tmux('set', '-gu', '@dots-codex-job')
        tmux('set', '-g', '@dots-git-snapshot', read('git-legacy').replace('--row ', '--snapshot '))
        self.publish(tmux)
        self.assertIn('codex-status.py', read('codex-job'))
        self.assertIn(revision, read('codex-job'))
        self.assertEqual(read('termux-numbers'), tabs)
        self.assertEqual(read('termux-battery'), battery)
        self.assertEqual(read('codex-snapshot'), inventory)
        self.assertEqual(read('git-snapshot'), git)
        tmux('set', '-g', '@dots-codex-snapshot', '')
        tmux('set', '-g', '@dots-git-snapshot', 'HOST|main')
        tmux('set', '-g', '@dots-termux-battery', '80%')
        self.publish(tmux)
        self.assertEqual(read('termux-battery'), '80%')
        self.assertEqual(read('codex-snapshot'), '')
        self.assertEqual(read('git-snapshot'), 'HOST|main')

    def test_simple_session_label_preserves_styles_and_width_on_refresh(self):
        tmux, _ = self.server('simple-label')
        tmux('source-file', str(self.write_config(workspace_hooks=False)))
        for published in (False, True):
            if published:
                for suffix in ('text', 'simple-text', 'full-text'):
                    tmux('set', '-g', '@dots-session-' + suffix, 'stale ' + suffix)
                self.publish(tmux)
            tmux('set', '-g', '@dots-session-icon', '')
            tmux('set', '-g', '@dots-session-number', '')
            tmux('set', '-g', '@dots-session-marker', '#[bold]M#[default]')
            for width, expected in ((16, 'fixture▕▏M'), (10, 'fixtu▕▏M'), (4, 'M')):
                with self.subTest(published=published, width=width):
                    tmux('set', '-g', '@dots-session-width', str(width))
                    trace = tmux('display-message', '-vp', '#{E:@dots-session-text}')
                    text = trace.splitlines()[-1]
                    self.assertEqual(text, tmux('display-message', '-p', '#{E:@dots-session-full-text}'))
                    self.assertEqual(re.sub(r'#\[[^]]*\]', '', text), expected)
                    self.assertLessEqual(trace.count("format '@dots-session-marker' found:"), 4)
            tmux('set', '-g', '@dots-session-width', '16')
            tmux('set', '-g', '@dots-session-number', '0')
            text = tmux('display-message', '-p', '#{E:@dots-session-text}')
            self.assertEqual(text, tmux('display-message', '-p', '#{E:@dots-session-full-text}'))
            self.assertEqual(re.sub(r'#\[[^]]*\]', '', text), '0 fixture▕▏M')

    def test_plain_group_members_reuse_validated_signature_on_refresh(self):
        tmux, _ = self.server('group-label')
        tmux('source-file', str(self.write_config(workspace_hooks=False)))
        window = tmux('new-window', '-dP', '-F', '#{window_id}', '-n', 'project', 'sleep 90')
        signature = tmux('display-message', '-p', '#{W:#{window_index}/#{window_id}/#{pane_id}|}')
        for key, value in (('auto', '1'), ('group-name', 'project'), ('groups', '1'),
                           ('group-signature', signature)):
            tmux('set', '-g', '@dots-workspace-' + key, value)
        tmux('set', '-g', '@dots-group-window', 'stale')
        self.publish(tmux)
        tmux('set', '-g', '@dots-codex-snapshot', '')
        trace = tmux('display-message', '-t', window, '-vp', '#{E:@dots-group-window}')
        expected = tmux('display-message', '-t', window, '-p',
                        '#[range=window|#{window_index}]#{E:window-status-format}#[norange list=on default]')
        self.assertEqual(trace.splitlines()[-1], expected)
        self.assertNotIn("format '@dots-workspace-group-signature' found:", trace)
        index = tmux('display-message', '-t', window, '-p', '#{window_index}')
        tmux('set', '-g', '@dots-workspace-group-inline-' + index, 'project')
        tmux('set', '-g', '@dots-workspace-group-style-' + index, '#{E:@dots-project-inactive-style}')
        trace = tmux('display-message', '-t', window, '-vp', '#{E:@dots-group-window}')
        self.assertNotIn("format '@dots-workspace-group-signature' found:", trace)
        self.assertEqual(trace.splitlines()[-1], tmux('display-message', '-t', window, '-p',
                         '#[range=window|#{window_index}]#{E:window-status-format}#[norange list=on default]'))
        tmux('set', '-w', '-t', window, 'window-status-format', 'CUSTOM')
        self.assertIn('CUSTOM', tmux('display-message', '-t', window, '-p', '#{E:@dots-group-window}'))

    def test_defaults_reorder_reset_and_invalid_components(self):
        tmux,_=self.server('placement')
        tmux('source-file',str(self.write_config(workspace_hooks=False)))
        before=[tmux('show-option','-gqv','status-format['+str(i)+']') for i in (0,1)]
        self.publish(tmux)
        after=[tmux('show-option','-gqv','status-format['+str(i)+']') for i in (0,1)]
        self.assertEqual(after[1],before[1])
        self.assertIn('@dots-config-clock',after[0])
        config=self.defaults['tmux']['formatting'];config.update(position='bottom',main_row=0,termux_row=1,main_left=['windows','session'],main_right=['git','indicators'])
        self.publish(tmux)
        self.assertEqual(tmux('show-option','-gqv','status-position'),'bottom')
        row=tmux('show-option','-gqv','status-format[0]')
        self.assertLess(row.index('@dots-layout-main-left-windows'),row.index('@dots-layout-main-left-session'))
        self.assertIn('align=right',row)
        self.assertIn('@dots-gitmux-content',tmux('show-option','-gqv','@dots-layout-main-right-git'))
        self.assertNotIn('align=right',tmux('show-option','-gqv','@dots-gitmux-content'))
        for width in (40,48,80,120):
            tmux('set-option','-g','default-size',str(width)+'x24')
            self.assertNotIn('invalid',tmux('display-message','-p','#{E:status-format[0]}').lower())
        with self.assertRaises(ValueError):validate_layout(dict(rows=1,main_row=1),'termux')
        with self.assertRaises(ValueError):validate_layout(dict(rows=2,main_row=0,termux_row=0),'termux')

    def test_multi_project_visibility_survives_custom_layout_and_refresh(self):
        tmux,_=self.server('multi-placement')
        tmux('source-file',str(self.write_config(workspace_hooks=False)))
        tmux('set-option','-g','@dots-workspace-data','{"schema":1}')
        tmux('set-option','-g','@dots-workspace-auto','1')
        tmux('set-option','-g','@dots-workspace-label','multi')
        tmux('set-option','-g','@dots-workspace-project-count','2')
        tmux('set-option','-g','@dots-session-number','9')
        tmux('set-option','-g','@dots-git-snapshot','HOST|BRANCH')
        tmux('rename-window','multi')
        tmux('set-option','-g','@dots-codex-snapshot','|@0:idle|@0:named|')
        for multiple in (False,True):
            self.defaults['tmux']['settings']['session']['multiple']=multiple
            for left in (['session','windows'],['windows','session']):
                self.defaults['tmux']['formatting']['main_left']=left
                # A visual refresh must replace an older server's predicates.
                tmux('set-option','-g','@dots-session-multi','0')
                tmux('set-option','-g','@dots-window-name','')
                tmux('set-option','-g','@dots-windows-visible','0')
                self.publish(tmux)
                tmux('set-option','-g','@dots-remote-icon','HOST')
                self.assertEqual(tmux('display-message','-p','#{E:status-left}'),'')
                self.assertEqual(tmux('display-message','-p','#{E:@dots-session-visible}'),'0')
                self.assertEqual(tmux('display-message','-p','#{E:@dots-windows-visible}'),'1')
                window=tmux('display-message','-p','#{E:@dots-window-format}')
                self.assertEqual(re.sub(r'#\[[^]]*\]','',window),'▏multi \u00a0▕')
                self.assertNotIn('HOST',window)
                git = tmux('display-message','-p','#{E:@dots-gitmux-segment}')
                self.assertIn('HOST BRANCH',re.sub(r'#\[[^]]*\]','',git))
        self.defaults['tmux']['settings']['session']['multiple']=False
        self.publish(tmux)
        tmux('set-option','-g','@dots-remote-icon','HOST')
        # This case checks visibility in a detached server. Give the name room
        # independently of the Termux client's current badge width.
        tmux('set-option','-g','@dots-session-width','31')
        # The literal project name multi is not evidence of multiple roots.
        tmux('set-option','-g','@dots-workspace-project-count','1')
        text=tmux('display-message','-p','#{E:status-left}')
        self.assertNotIn('HOST',text);self.assertIn('multi',text)
        self.assertEqual(tmux('display-message','-p','#{E:@dots-windows-visible}'),'0')
        # Custom component order owns exactly one divider, both when the
        # marker is borrowed and when the window has its own visible name.
        tmux('set-option','-g','@dots-session-number','')
        tmux('set-option','-g','@dots-git-snapshot','')
        tmux('set-option','-g','@dots-remote-icon','')
        for name,expected in (('multi','▏multi▕▏\u00a0▕'),('config','▏config \u00a0▕▏multi▕')):
            tmux('rename-window',name)
            row=tmux('display-message','-p','#{E:status-format[1]}')
            self.assertEqual(re.sub(r'#\[[^]]*\]','',row),expected)
        for count in ('0','', '2'):
            tmux('set-option','-g','@dots-workspace-project-count',count)
            tmux('set-option','-g','@dots-workspace-auto','0')
            text=tmux('display-message','-p','#{E:status-left}')
            self.assertNotIn('HOST',text)
            self.assertIn('fixture',text)

    def test_saved_legacy_layout_keeps_git_right_without_quota_acquisition(self):
        tmux,_=self.server('legacy-placement')
        tmux('source-file',str(self.write_config(workspace_hooks=False)))
        cfg=self.defaults['tmux']['formatting']
        cfg.update(main_left=['session','windows','git'],main_right=['indicators'])
        self.publish(tmux)
        row=tmux('show-option','-gqv','status-format[1]')
        self.assertIn('@dots-gitmux-segment',row)
        self.assertIn('align=right',tmux('show-option','-gqv','@dots-gitmux-segment'))
        self.assertEqual(tmux('show-option','-gqv','@dots-codex-usage'),'')
        tmux('set-option','-g','@dots-gitmux','BRANCH')
        tmux('set-option','-g','@dots-remote-icon','HOST')
        git = tmux('display-message','-p','#{E:@dots-gitmux-segment}')
        self.assertIn('HOST BRANCH',re.sub(r'#\[[^]]*\]','',git))
        cfg.update(rows=1,main_left=['session'],main_right=['git'],termux_right=['codex_usage'])
        self.publish(tmux)
        self.assertEqual(tmux('show-option','-gqv','@dots-codex-usage'),'')

    def test_custom_quota_and_git_hide_without_orphan_dividers(self):
        tmux,_=self.server('optional-placement')
        tmux('source-file',str(self.write_config(workspace_hooks=False)))
        self.defaults['tmux']['formatting']['main_left']=['session']
        self.publish(tmux)
        tmux('set-option','-g','status-left','')
        tmux('set-option','-g','status-right','')
        for quota,host,git,expected in (
            ('󱙺 10%','󰊤','main !32 ?1 +558-83','󱙺 10% ·▏󰊤 main !32 ?1 +558-83▕'),
            ('','󰊤','main','▏󰊤 main▕'), ('Q 72%','','BRANCH','Q 72% ·▏BRANCH▕'),
            ('Q 72%','󰊤','','Q 72%'), ('','󰊤','',''),
        ):
            tmux('set-option','-g','@dots-remote-icon',host)
            tmux('set-option','-g','@dots-codex-usage',quota)
            tmux('set-option','-g','@dots-gitmux',git)
            text=tmux('display-message','-p','#{E:status-format[1]}')
            text=re.sub(r'#\[[^]]*\]','',text)
            self.assertEqual(text.strip(),expected)
        # A wide host badge yields the available cells to the branch first.
        tmux('set-option','-g','@dots-remote-icon','WIDE-HOST')
        tmux('set-option','-g','@dots-gitmux','BRANCH')
        tmux('set-option','-g','@dots-gitmux-width','4')
        narrow = re.sub(r'#\[[^]]*\]','',tmux('display-message','-p','#{E:@dots-gitmux-content}')).strip()
        self.assertTrue(narrow.startswith('▏BR') and narrow.endswith('▕'),narrow)
        self.assertLessEqual(len(narrow),6)
        fmt=self.defaults['tmux']['formatting']
        fmt['codex_usage']['git_separator']=''
        self.publish(tmux)
        self.assertEqual(tmux('show-option','-gqv','@dots-codex-git-separator'),'')
        fmt['codex_usage']['git_separator']=' ·'
        fmt['main_right']=['git','codex_usage']
        self.publish(tmux)
        self.assertEqual(tmux('show-option','-gqv','@dots-codex-git-separator'),'')

class GeneratedStatus(fixtures.TmuxStatus):
    active_number_fg = (0, 255, 255)
    inactive_number_fg = (119, 136, 153)
    inactive_number_dim = False
    waiting_tab = '▏2 ▕'

    def setUp(self):
        super().setUp()
        # Shared native assertions use an explicit baseline, independent of
        # the owner's editable box padding, icon and indicator preferences.
        path=self.repo/'default/config.json';data=json.loads(path.read_text())
        data['tmux']['formatting']['battery'].update(before='',after='',width=4)
        for key,label in (('copy','COPY'),('prefix','PREFIX'),('zoom','ZOOM')):
            data['tmux']['settings']['indicators'][key]['text']=label
        path.write_text(json.dumps(data))
        profile=self.repo/'profiles/termux'
        with (profile/'colors.toml').open('a') as stream:
            for part in ('icon','text','spacer','surround'):
                stream.write('\n[apps.tmux.battery.'+part+']\nbg="default"\n')
        (profile/'icons.toml').write_text('[applications]\ncodex=""\n')

    def write_theme(self,*args,**kwargs):
        from theme_styles import tokens,snapshot
        palette={}
        def capture(colors,root):
            palette.update(colors)
            return tokens(colors,root)
        with patch('theme_styles.tokens',side_effect=capture):path=super().write_theme(*args,**kwargs)
        shutil.copy2(fixtures.REPO/'config/tmux/tmux.conf',self.repo/'config/tmux/tmux.conf')
        generation=Path(self.env['XDG_STATE_HOME'])/'dots/current/theme';generation.mkdir(parents=True,exist_ok=True)
        from profile_config import context
        from style_config import Styles
        # The fixture has no active theme pointer, so use its published defaults.
        with patch.dict(fixtures.os.environ,self.env,clear=True):
            selected=context(self.repo,'termux')
            selected['facts']['platform']='termux'
            styles=Styles(self.repo,selected,palette=palette)
            (generation/'tmux-controls.conf').write_text(layout(self.repo,selected,styles))
            (generation/'preferences.json').write_text(json.dumps(snapshot(palette,styles=styles)))
        return path

    def test_open_marker_colors_widths_empty_override_and_attention(self):
        import shlex
        inner,base=self.server('open-inner')
        self.write_theme()
        inner('source-file',str(self.write_config(workspace_hooks=False)))
        inner('set-option','-g','@dots-termux-default','1')
        inner('set-option','-gw','automatic-rename','off')
        inner('rename-window','shell')
        pane=inner('new-window','-d','-P','-F','#{pane_id}','-n','agent','sleep 120')
        window=inner('display-message','-p','-t',pane,'#{window_id}')
        inner('set-option','-g','@dots-codex-snapshot',f'|{window}:idle|{window}:named|')
        inner('set-option','-g','@dots-codex-usage','')
        outer,_=self.server('open-view',termux=False)
        outer('set-option','-g','status','off')
        outer('set-option','-g','default-terminal','tmux-256color')
        attach=shlex.join(['env','-u','TMUX','-u','TMUX_PANE',*base,'attach-session','-t','fixture'])
        outer('new-session','-d','-s','view','-x','80','-y','24',attach)
        for background,dark_background in (('#112233','#223344'),('#ffffff','#ddeeff')):
            self.write_theme(background=background,dark_background=dark_background)
            generation=Path(self.env['XDG_STATE_HOME'])/'dots/current/theme'
            inner('source-file',str(self.tmux_config/'dots-theme.conf'))
            inner('source-file',str(generation/'tmux-controls.conf'))
            inner('set-option','-g','@dots-codex-usage','')
            for width in (40,80,120):
                outer('resize-window','-t','view','-x',str(width),'-y','24')
                for selected in (':0',pane):
                    inner('select-window','-t',selected)
                    fg=(204,221,238) if selected==pane else (119,136,153)
                    rows=self.await_screen(outer,'view',lambda rows:'agent ' in self.plain(rows[1])
                        and self.colors_at(rows[1],'')['fg']==fg,styled=True)
                    row=rows[1]
                    self.assertEqual(self.plain(row).count(''),1)
                    self.assertEqual(self.colors_at(row,'')['fg'],fg)
                    for offset in (0, len('▏1 agent \u00a0')):
                        self.assertEqual(self.colors_at(row,'▏1 agent \u00a0▕',offset),
                                         dict(fg=tuple(bytes.fromhex(background[1:])),bg=self.colors_at(row,'agent')['bg']))
                    self.assertEqual(self.colors_at(row,'')['bg'],self.colors_at(row,'agent')['bg'])
                    self.assertTrue(self.bold_at(row,''));self.assertFalse(self.dim_at(row,''))
                inner('set-option','-w','-t',pane,'@dots-window-alert','1')
                rows=self.await_screen(outer,'view',lambda rows:'▏1 agent \u00a0▕' in self.plain(rows[1]) and self.colors_at(rows[1],'')['fg']==(255,85,85),styled=True)
                self.assertEqual(self.colors_at(rows[1],'')['fg'],(255,85,85))
                self.assertTrue(self.bold_at(rows[1],''))
                inner('set-option','-uw','-t',pane,'@dots-window-alert')
        with (self.repo/'profiles/termux/icons.toml').open('a') as stream:
            stream.write('\n[apps.tmux.status]\nopen=""\n')
        self.write_theme()
        inner('source-file',str(generation/'tmux-controls.conf'))
        inner('set-option','-g','@dots-codex-usage','')
        rows=self.await_screen(outer,'view',lambda rows:rows[1].rstrip()=='▏0 shell▕▏1 agent▕')
        self.assertNotIn('',rows[1])
        self.assertEqual(inner('display-message','-p','-t',pane,'#{E:@dots-window-marker}'),'')

    def test_question_finished_one_marker_two_clients_and_themes(self):
        import shlex
        inner,base=self.server('types-inner')
        self.write_theme()
        inner('source-file',str(self.write_config(workspace_hooks=False)))
        inner('set-option','-g','@dots-termux-default','1')
        inner('set-option','-gw','automatic-rename','off')
        inner('rename-window','shell')
        pane=inner('new-window','-d','-P','-F','#{pane_id}','-n','agent','sleep 120')
        window=inner('display-message','-p','-t',pane,'#{window_id}')
        outer,_=self.server('types-view',termux=False)
        outer('set-option','-g','status','off')
        outer('set-option','-g','default-terminal','tmux-256color')
        attach=shlex.join(['env','-u','TMUX','-u','TMUX_PANE',*base,'attach-session','-t','fixture'])
        for name in ('view','view2'):outer('new-session','-d','-s',name,'-x','80','-y','24',attach)
        for background,dark in (('#112233','#223344'),('#ffffff','#ddeeff')):
            self.write_theme(background=background,dark_background=dark)
            generation=Path(self.env['XDG_STATE_HOME'])/'dots/current/theme'
            inner('source-file',str(self.tmux_config/'dots-theme.conf'))
            inner('source-file',str(generation/'tmux-controls.conf'))
            inner('set-option','-g','@dots-codex-usage','')
            for width in (40,80,120):
                for name in ('view','view2'):outer('resize-window','-t',name,'-x',str(width),'-y','24')
                for tokens,glyph,color,alert in (
                    (('idle',),'\u00a0',(119,136,153),False),
                    (('idle','named'),'\u00a0',(119,136,153),False),
                    (('working',),'\u00a0',(171,205,239),False),
                    (('waiting',),'',(171,205,239),False),
                    (('working','waiting','question'),'󰘥\u00a0',(255,85,85),False),
                    (('working','question','attention'),'󰘥\u00a0',(255,85,85),True),
                    (('idle','attention','finished'),'󰄴\u00a0',(85,255,85),True)):
                    inner('set-option','-g','@dots-codex-snapshot','|'+''.join(window+':'+t+'|' for t in tokens))
                    expected='▏1 agent '+glyph+'▕'
                    for name in ('view','view2'):
                        rows=self.await_screen(outer,name,lambda rows: expected in self.plain(rows[1]) and self.colors_at(rows[1],glyph)['fg']==color,styled=True)
                        row=rows[1];plain=self.plain(row)
                        self.assertEqual(sum(plain.count(icon) for icon in '󰘥󰄴'),1)
                        self.assertNotIn('',plain)
                        if alert:
                            for offset in range(len(expected)):
                                fg = tuple(bytes.fromhex(background[1:])) if expected[offset] in '▏▕' else color
                                if offset == 1: fg = self.inactive_number_fg
                                self.assertEqual(self.colors_at(row,expected,offset)['fg'],fg)
                                self.assertTrue(self.bold_at(row,expected,offset))
                        if glyph.startswith('󰘥'):self.assertTrue(self.bold_at(row,glyph))

    def test_component_span_attributes_do_not_leak(self):
        import shlex
        profile=self.repo/'profiles/termux'
        data=json.loads((profile/'profile.json').read_text())
        data['apps']={'tmux':{'clock':{'icon_mode':'fixed'}}}
        data['formatting']={'apps':{'tmux':{'battery':{'before':' ','after':' '}}}}
        (profile/'profile.json').write_text(json.dumps(data))
        (profile/'icons.toml').write_text('[apps.tmux.clock]\nfixed="I"\n[apps.tmux.battery]\nnormal="B"\n')
        (profile/'colors.toml').write_text('[apps.tmux.clock.icon]\nbold=false\n'+
            '\n'.join('[apps.tmux.battery.'+part+']\nbg="dark_background"\n'+
                      ('bold=true\n' if part=='icon' else '')
                      for part in ('icon','text','spacer','surround')))
        self.write_theme()
        inner,base=self.server('span-inner')
        inner('source-file',str(self.write_config(workspace_hooks=False)))
        outer,_=self.server('span-view',termux=False)
        outer('set-option','-g','status','off')
        outer('set-option','-g','default-terminal','tmux-256color')
        attach=shlex.join(['env','-u','TMUX','-u','TMUX_PANE',*base,'attach-session','-t','fixture'])
        outer('new-session','-d','-s','view','-x','80','-y','24',attach)
        for width in (40,48,80,120):
            outer('resize-window','-t','view','-x',str(width),'-y','24')
            lines=self.await_screen(outer,'view',lambda rows:rows and 'I ' in rows[0] and 'B 80%' in rows[0])
            self.assertFalse(self.bold_at(lines[0],'I'))
            self.assertTrue(self.bold_at(lines[0],'I ',2))
            self.assertTrue(self.bold_at(lines[0],'B'))
            self.assertFalse(self.bold_at(lines[0],'80%'))
            # Every battery cell, including both outer spaces and the inner
            # spacer, has the clock's background with no uncolored holes.
            label=' B 80%   '
            self.assertIn(label,self.plain(lines[0]))
            clock_bg=self.colors_at(lines[0],'I')['bg']
            self.assertEqual(clock_bg,(34,51,68))
            for offset in range(len(label)):
                self.assertEqual(self.colors_at(lines[0],label,offset)['bg'],clock_bg)
            self.assertNotEqual(self.colors_at(lines[0],label,-1)['bg'],clock_bg)


def load_tests(loader,tests,pattern):
    return unittest.TestSuite([loader.loadTestsFromTestCase(Layout),
        GeneratedStatus('test_native_two_clients_widths_colors_and_failure_clearing'),
        GeneratedStatus('test_native_compact_badges_names_and_padding'),
        GeneratedStatus('test_native_singletons_and_alerts'),
        GeneratedStatus('test_native_termux_attention_cells_widths_and_clearing'),
        GeneratedStatus('test_component_span_attributes_do_not_leak'),
        GeneratedStatus('test_open_marker_colors_widths_empty_override_and_attention'),
        GeneratedStatus('test_question_finished_one_marker_two_clients_and_themes')])


if __name__=='__main__':unittest.main()
