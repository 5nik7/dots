#!/usr/bin/env python3
"""Synthetic Codex title and full, test-owned tmux client checks."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import sys
import time
import unittest
from unittest.mock import Mock, patch

import test_tmux_agent_client as clients
import test_tmux_status as status_tests
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'config/tmux'))
import agent_rows as rows
from codex_title import RECOMMENDED_ITEMS, TITLE_ITEMS

UUID = '01982312-1234-7777-abcd-0123456789ab'
TITLE = ('⠋ GPT-6.3-Astra | extra high | Working | Tasks 3/7 | 5h 29% left | weekly 94% left | '
         '69K used | 420K in | 57K out | Context 69% left | Context 31% used | Refactor tmux status | '
         + UUID[:29] + '...')
CODEX = dict(session='$0', pane='%1', harness='codex', focused=True, title=TITLE,
             state='working', thread=UUID)
PANES = [CODEX, dict(CODEX, session='$2'), dict(CODEX, pane='%2', harness='claude', state='idle', focused=False),
         dict(CODEX, pane='%3', harness='pi', state='idle', focused=False)]


def plain(text):
    return re.sub(r'##|#\[[^]]*\]', lambda m: '#' if m[0] == '##' else '', text).removeprefix('▏').removesuffix('▕')


class AgentRows(unittest.TestCase):
    def render(self, width=120, session='$0', panes=PANES, *, progress=None, **opts):
        display = rows.Rows({'options': {'agents': opts}}, width)
        with patch.object(rows, 'usage', side_effect=AssertionError('unexpected quota provider')):
            return tuple(plain(value) for value in display.render(
                panes, session, RECOMMENDED_ITEMS, lambda _: 1, progress=progress))

    def test_focused_and_background_aggregate_are_deduplicated(self):
        for width in (40, 53, 80, 120):
            a, s = self.render(width)
            self.assertTrue(a.startswith('R ⠋▕▏Working▕▏󰄬 3/7▕▏󰪤 94%'), a)
            self.assertEqual((a+s).count('R'), 1)
            self.assertEqual((a+s).count('3/7'), 1)
            self.assertIn('𝍡 31%  1', s)
            self.assertLessEqual(max(rows.cells(a), rows.cells(s)), width)
            self.assertEqual(self.render(width, '$1'), ('', 'R ⠋▕▏󰄬 3/7▕▏󰪤 94%'))
        self.assertTrue(a.endswith('󰪤 94% 69K ↑420K ↓57K'))
        self.assertEqual(s, '𝍡 31%  1▕▏Astra 6.3 · xhigh▕▏Refactor tmux status')
        self.assertTrue(self.render(52)[1].endswith('…'))
        self.assertEqual(self.render(53)[1], s)
        self.assertNotIn('Refactor', self.render(80, overflow=False)[1])
        other = dict(CODEX, pane='%4', thread=UUID[:-1]+'a', focused=False, title=TITLE.replace('3/7','1/3'))
        a, s = self.render(panes=PANES+[other])
        self.assertTrue(a.startswith('R ⠋▕▏'), a)
        self.assertEqual(s, '󰄬 4/10')
        self.assertEqual(self.render(session='$1', panes=PANES+[other])[1], 'R ⠋▕▏󰄬 4/10▕▏󰪤 94%')
        self.assertEqual(self.render(panes=[]), ('', ''))
        self.assertEqual(self.render(enabled=False), ('', ''))
        self.assertEqual(self.render(current=False)[0], '')
        self.assertEqual(self.render(sessions=False)[1], '')

    def test_todo_steps_goal_and_title_priority(self):
        idle = dict(CODEX, state='idle', title=TITLE.removeprefix('⠋ ').replace('Working', 'Ready')
                    .replace('Tasks 3/7 | ', ''))
        for snapshot, display in ((dict(todo='0/6'), '0/6'), (dict(goal='0/1'), '0/1'),
                                  (dict(goal='1/1'), '1/1'), (dict(steps='2/4', goal='0/1'), '2/4'),
                                  (dict(todo='2/6', steps='2/6'), '2/6'),
                                  (dict(todo='2/6', steps='1/3'), 'Todo 2/6 · Steps 1/3')):
            with self.subTest(snapshot=snapshot):
                progress = Mock(return_value={UUID: snapshot})
                a, s = self.render(panes=[idle], progress=progress)
                self.assertEqual(a, f'R▕▏Ready▕▏󰄬 {display}▕▏󰪤 94% 69K ↑420K ↓57K')
                self.assertNotIn('󰄬', s)
                progress.assert_called_once_with({UUID})
        snapshot = {UUID: dict(todo='2/6', steps='1/3', goal='0/1')}
        a, _ = self.render(progress=lambda _: snapshot)
        self.assertIn('Working▕▏󰄬 Todo 2/6 · Steps 3/7▕▏󰪤', a)
        self.assertIn('Ready | 󰄬 Todo 2/6 · Steps 1/3 | 5h',
                      self.render(300, panes=[idle], preset='codex', progress=lambda _: snapshot)[0])
        snapshot[UUID]['todo'] = '3/7'
        self.assertEqual(self.render(300, preset='codex', progress=lambda _: snapshot)[0],
                         'R ⠋▕▏' + TITLE.removeprefix('⠋ '))

    def test_progress_is_optional_and_uses_verified_codex_identity(self):
        reader = Mock(side_effect=OSError('busy'))
        for preset in ('compact', 'codex'):
            self.assertEqual(self.render(300, preset=preset, progress=reader), self.render(300, preset=preset))
            reader.reset_mock()
            hidden = self.render(300, preset=preset, progress=reader, fields={'task_progress':'hide'})
            self.assertNotIn('3/7', ''.join(hidden))
            self.render(300, panes=[dict(CODEX, thread=UUID[:29]+'...'), *PANES[2:]], progress=reader)
            self.render(300, session='$1', sessions=False, progress=reader)
            reader.assert_not_called()
        bad = dict(CODEX, title=TITLE.replace('3/7', '8/7'))
        progress = Mock(return_value={UUID: dict(todo='0/0', steps='1/2#(id)', goal='2/2')})
        for preset in ('compact', 'codex'):
            a, s = self.render(300, panes=[bad], preset=preset, progress=progress)
            for part in ('8/7', '󰄬', '#(id)', '▕▏▕▏'):
                self.assertNotIn(part, a+s)
        prefs = {'colors': {'agents.task_progress': dict(fg='#123456', bold=True)},
                 'icons': {'agents.tasks': ''}}
        a, _ = rows.Rows(prefs, 80).render([CODEX], '$0', RECOMMENDED_ITEMS,
                                           progress=lambda _: {UUID: dict(todo='2/6')})
        self.assertIn('#[fg=#123456,bold]Todo 2/6 · Steps 3/7', a)
        self.assertNotIn('󰄬', a)

    def test_progress_summary_counts_each_thread_once_per_source(self):
        mirror = dict(CODEX, pane='%4', focused=False, title=TITLE.replace('3/7', '1/2'))
        second = dict(CODEX, thread=UUID[:-1]+'f', pane='%5', focused=False, title=TITLE.replace('Tasks 3/7 | ', ''))
        reader = Mock(return_value={UUID: dict(todo='3/7', steps='1/4'), second['thread']: dict(todo='2/6', steps='1/3')})
        a, s = self.render(panes=[mirror, *PANES, second], progress=reader)
        reader.assert_called_once_with({UUID, second['thread']})
        self.assertIn('󰄬 3/7', a)
        self.assertEqual(s, '󰄬 Todo 5/13 · Steps 4/10')
        a, s = self.render(panes=[mirror, *PANES], progress=reader)
        self.assertEqual((a+s).count('󰄬'), 1)
        self.assertEqual(self.render(session='$1', panes=[*PANES, mirror], progress=reader)[1],
                         'R ⠋▕▏󰄬 3/7▕▏󰪤 94%')
        reader.reset_mock()
        self.render(panes=[CODEX, second], sessions=False, progress=reader)
        reader.assert_called_once_with({UUID})

    def test_progress_abbreviates_before_wrapping(self):
        progress = lambda _: {UUID: dict(todo='12/16')}
        panes = [dict(CODEX, subagents=2)]
        for width in (40, 53, 80, 120):
            a, s = self.render(width, panes=panes, progress=progress)
            expected = '󰄬 T 12/16 · S 3/7' if width == 40 else '󰄬 Todo 12/16 · Steps 3/7'
            self.assertIn('Working▕▏' + expected, a)
            self.assertLessEqual(max(rows.cells(a), rows.cells(s)), width-2)
        a, s = self.render(32, panes=panes, progress=progress)
        self.assertNotIn('󰄬', a)
        self.assertTrue(s.startswith('󰄬 Todo 12/16 · Steps 3/7'), s)
        a, s = self.render(32, panes=panes, progress=progress, overflow=False)
        self.assertNotIn('󰄬', a+s)
        # A following field must never replace the last digit with an ellipsis.
        _, s = self.render(34, preset='codex', progress=lambda _: {UUID: dict(todo='2/6')})
        self.assertEqual(s, 'Working | 󰄬 Todo 2/6 · Steps 3/7')

    def test_focused_children_and_server_summary(self):
        primary = dict(CODEX, subagents=12)
        second = dict(CODEX, pane='%4', thread=UUID[:-1]+'a', subagents=2, focused=False)
        panes = [primary, dict(primary, session='$2'), dict(primary, pane='%5', focused=False),
                 second, dict(PANES[2], subagents=10)]
        for preset in ('compact','codex'):
            current, summary = self.render(300, panes=panes, preset=preset)
            self.assertTrue(current.startswith('R ⠋  12▕▏'), current)
            self.assertEqual((current + summary).count('⠋'), 1)
            self.assertEqual((current + summary).count(''), 1)
            self.assertIn('Working', current)
            self.assertIn('3/7', current)
            self.assertTrue(self.render(300, '$1', panes, preset=preset)[1].startswith('R ⠋  14▕▏'))
        for count in (0, None, -1, True, 4097):
            self.assertNotIn('', self.render(panes=[dict(CODEX, subagents=count)])[0])
        self.assertNotIn('', self.render(panes=[dict(primary, thread='')])[0])
        self.assertNotIn('', self.render(panes=panes, counts=False)[0])
        self.assertTrue(self.render(panes=[primary], fields={'activity':'hide'})[0].startswith('R  12▕▏Working'))
        self.assertTrue(self.render(panes=[primary], spinner=False)[0].startswith('R ⠋  12▕▏'))
        idle = dict(primary, state='idle', title=TITLE.removeprefix('⠋ ').replace('Working', 'Ready'), subagents=0)
        self.assertTrue(self.render(panes=[idle, second])[0].startswith('R▕▏Ready'))
        self.assertTrue(self.render(session='$1', panes=[idle, second])[1].startswith('R ⠋  2▕▏'))
        disabled = {'options':{'indicators':{'plan':{'enabled':False}}},
                    'colors':{'indicators.plan':{'fg':'#123456'}}}
        _, summary = rows.Rows(disabled, 80).render([dict(second, plan=True)], '$1', RECOMMENDED_ITEMS)
        self.assertNotIn('#123456', summary)
        non_codex = [dict(PANES[2], focused=True, state='working'), PANES[3]]
        self.assertTrue(self.render(panes=non_codex, usage=False)[0].startswith(' 1/2▕▏Working'))

    def test_single_agent_has_no_count_even_when_linked(self):
        for state, title, label in (('working', TITLE, '⠋ Working'),
                                    ('idle', TITLE.replace('⠋ ', '').replace('Working', 'Ready'), 'Ready')):
            data = [dict(pane, state=state, title=title) for pane in PANES[:2]]
            self.assertTrue(self.render(panes=data)[0].startswith(('R ⠋▕▏Working▕▏' if state == 'working' else 'R▕▏Ready▕▏')))
            badge = 'R ⠋▕▏' if state == 'working' else 'R▕▏'
            self.assertEqual(self.render(panes=data, session='$1'), ('', badge + '󰄬 3/7▕▏󰪤 94%'))
            self.assertEqual(self.render(panes=data, preset='codex', width=300)[0], badge + title.removeprefix('⠋ '))
            self.assertTrue(self.render(panes=data, harness=False)[0].startswith(label + '▕▏'))

    def test_weekly_quota_opt_out_preserves_five_hour_limit_and_spacing(self):
        without_weekly = TITLE.replace('weekly 94% left | ', '')
        for preset in ('compact', 'codex'):
            for usage, weekly in ((False, 'auto'), (False, 'show'), (True, 'hide')):
                with self.subTest(preset=preset, usage=usage, weekly=weekly):
                    opts = dict(preset=preset, usage=usage,
                                fields=dict(weekly_limit=weekly, five_hour_limit='show'))
                    # render() rejects fallback reads, including for the summary badge.
                    for title in (TITLE, without_weekly):
                        panes = [dict(CODEX, title=title)]
                        current, _ = self.render(300, panes=panes, **opts)
                        if preset == 'codex':
                            self.assertEqual(current, 'R ⠋▕▏' + without_weekly.removeprefix('⠋ '))
                        else:
                            self.assertIn('󰄬 3/7▕▏5h 29%▕▏69K ↑420K ↓57K', current)
                        self.assertEqual(self.render(session='$1', panes=panes, **opts),
                                         ('', 'R ⠋▕▏󰄬 3/7'))
                        self.assertNotIn('94%', ''.join(self.render(53, panes=panes, **opts)))

    def test_row_edges_follow_each_section_and_divider_overrides(self):
        from test_codex_attention import styled_cells
        prefs = dict(background='#444444',
                     colors={'agents.current': {'bg': '#555555'},
                             'agents.sessions': {'bg': '#333333'},
                             'ui.separator': {'fg': '#222222', 'bg': '#111111'},
                             'agents.separator': {'bg': '#101010'}})
        lines = rows.Rows(prefs, 120).render(PANES, '$0', RECOMMENDED_ITEMS)
        for line, bg in zip(lines, ('#555555', '#333333')):
            cells = styled_cells(line)
            text = ''.join(c for c, _ in cells)
            self.assertTrue(text.startswith('▏') and text.endswith('▕'))
            self.assertIn('▕▏', text)
            self.assertNotIn('┃', text)
            for char, fields in cells:
                if char in '▏▕':
                    self.assertEqual((fields['fg'], fields['bg']), ('#444444', bg))
        prefs['formatting'] = {'agents': {'separator': '▕┃▏'}}
        for line in rows.Rows(prefs, 120).render(PANES, '$0', RECOMMENDED_ITEMS):
            self.assertIn('▕┃▏', plain(line))
            fields = next(style for char, style in styled_cells(line) if char == '┃')
            self.assertEqual((fields['fg'], fields['bg']), ('#222222', '#101010'))

    def test_idle_totals_and_other_focused_harness(self):
        idle = dict(CODEX, state='idle', title=TITLE.replace('⠋ ', '').replace('Working', 'Ready'))
        data = [idle, PANES[2]]
        self.assertTrue(self.render(panes=data)[0].startswith('R▕▏Ready▕▏'))
        self.assertEqual(self.render(panes=data, session='$1'), ('', 'R▕▏󰄬 3/7▕▏󰪤 94%'))
        self.assertTrue(self.render(panes=data, counts=False)[0].startswith('R▕▏Ready'))
        self.assertTrue(self.render(panes=data, harness=False)[0].startswith('Ready'))
        data = [dict(idle, focused=False), dict(PANES[2], focused=True, state='working')]
        with patch.object(rows, 'usage', return_value=(None, False)):
            a,s = rows.Rows({},80).render(data, '$0', RECOMMENDED_ITEMS)
        self.assertEqual(plain(a), '▕▏Working')
        self.assertEqual(plain(s), 'R▕▏󰄬 3/7▕▏󰪤 94%')

    def test_token_group_and_short_titles(self):
        title = TITLE.replace('69K', '1.01M').replace('420K', '65.1M').replace('57K', '141K')
        data = [dict(CODEX, title=title, subagents=2), PANES[2]]
        a,s = self.render(51, panes=data)
        self.assertTrue(a.endswith('󰪤 94% 1.01M'), a)
        self.assertTrue(s.startswith('↑65.1M ↓141K▕▏𝍡 31%  1▕▏Astra 6.3 · xhigh▕▏'), s)
        self.assertTrue(s.endswith('…'))
        for width in (52, 53, 80):
            self.assertTrue(self.render(width, panes=data)[0].endswith('󰪤 94% 1.01M ↑65.1M ↓141K'))
        short = dict(CODEX, title='Ready | weekly 94% left', state='idle')
        a,s = rows.Rows({}, 80).render([short], '$0', ('run-state', 'weekly-limit'))
        self.assertEqual((plain(a), plain(s)), ('R▕▏Ready', '󰪤 94%'))

    def test_zero_input_and_output_are_hidden_independently(self):
        for incoming, outgoing, arrows, original in (
            ('0', '0', '', ''),
            ('0.0K', '57K', ' ↓57K', ' | 57K out'),
            ('0.01M', '00', ' ↑0.01M', ' | 0.01M in'),
        ):
            with self.subTest(incoming=incoming, outgoing=outgoing):
                title = TITLE.replace('420K in | 57K out', f'{incoming} in | {outgoing} out')
                panes = [dict(CODEX, title=title)]
                current, summary = self.render(53, panes=panes)
                self.assertEqual(current, 'R ⠋▕▏Working▕▏󰄬 3/7▕▏󰪤 94% 69K' + arrows)
                self.assertTrue(summary.startswith('𝍡 31%'), summary)
                self.assertEqual(self.render(300, panes=panes, preset='codex')[0],
                                 'R ⠋▕▏' + TITLE.removeprefix('⠋ ').replace(' | 420K in | 57K out', original))

    def test_marker_priority_and_other_pane_winner(self):
        prefs = {'colors': {'indicators.editor.insert': {'fg':'#123456'},
                            'indicators.open.active': {'fg':'#234567'},
                            'window.finished': {'fg':'#345678', 'bg':'#deadbe'},
                            'window.plan_ready': {'fg':'#456789'},
                            'indicators.question': {'fg':'#567890'},
                            'harness.codex.open': {'fg':'#678901'},
                            'indicators.waiting': {'fg':'#789012'},
                            'indicators.plan': {'fg':'#890123'}}}
        idle = dict(CODEX, state='idle', editor='insert', window='@1')
        for color, attrs in [('123456', {}), ('345678', dict(attention=True, alert_type='finished')),
                             ('456789', dict(attention=True, alert_type='finished', plan_ready=True)),
                             ('567890', dict(attention=True, question=True)),
                             ('789012', dict(editor=None, state='waiting', blocked=True)),
                             ('890123', dict(editor=None, state='working', plan=True))]:
            style = rows.state_style(dict(idle, **attrs), prefs)
            self.assertTrue(style.endswith('#[fg=#' + color + ']'), style)
            self.assertNotIn('#deadbe', style)
        busy = dict(idle, editor=None, state='working', thinking=True, background_wait=True)
        wait = {'icon_mode':'wait'}
        options = dict(prefs, options={'indicators': {'waiting':wait}})
        self.assertTrue(rows.state_style(busy, options).endswith('#[fg=#789012]'))
        self.assertTrue(rows.state_style(dict(busy,plan=True), options).endswith('#[fg=#890123]'))
        wait['icon_mode']='suffix'
        self.assertNotIn('#789012', rows.state_style(busy,options))
        disabled = dict(prefs, options={'indicators': {'editor': {'enabled':False}}})
        self.assertTrue(rows.state_style(idle, disabled).endswith('#[fg=#678901]'))
        other = dict(idle, pane='%2', focused=False, question=True, title='')
        a, _ = rows.Rows(prefs, 120).render([idle, other], '$0', RECOMMENDED_ITEMS)
        for text in ('R', 'Working'):
            self.assertIn('#[fg=#567890]' + text, a)

    def test_plan_refresh_only_probes_verified_panes_and_expires_failed_samples(self):
        watch = rows.PlanWatch()
        target = dict(CODEX, window='@1', pid=14, tty=2, owner=(14, 11, 14, b'codex'), state='idle')
        prefs = dict(colors={'indicators.plan_idle':dict(fg='#ff00ff')})
        def read():
            watch.targets.clear()
            return rows.focused_style(target, [target], prefs, 'socket', watch)
        with patch.object(rows.status, 'query', return_value=b'%1 16 15 0 0 0 0\n') as query, \
                patch.object(rows.status, 'same_owner', return_value=True) as owner, \
                patch.object(rows.status, 'agent_inventory', side_effect=AssertionError('full scan')):
            self.assertIn('#ff00ff', read())
            self.assertNotIn('title', watch.targets[0])
            self.assertFalse(watch.changed('socket'))
            query.return_value = b''
            self.assertFalse(watch.changed('socket'))
            self.assertIn('#ff00ff', read())
            with patch.object(rows.time, 'monotonic', return_value=time.monotonic()+2):
                self.assertNotIn('#ff00ff', read())
            query.return_value = b'%1 16 15 0 0 0 0\n'
            self.assertTrue(watch.changed('socket'))
            self.assertIn('#ff00ff', read())
            query.return_value = b'%1 16 0 0 0 0 0\n'
            self.assertTrue(watch.changed('socket'))
            self.assertNotIn('#ff00ff', read())
            query.return_value = b'0\n'
            self.assertIsNone(watch.changed('socket'))
            query.reset_mock()
            owner.return_value = False
            self.assertIsNone(watch.changed('socket'))
            prefs['options'] = {'indicators':{'plan':{'enabled': False}}}
            self.assertNotIn('#ff00ff', read())
            self.assertFalse(watch.targets)
            query.assert_not_called()

    def test_plan_only_repaint_reuses_quota_and_compactions(self):
        watch = rows.PlanWatch()
        target = dict(CODEX, window='@1', pid=14, tty=2, owner=(14, 11, 14, b'codex'),
                      title=TITLE.replace('weekly 94% left | ', ''))
        display = rows.Rows({'colors':{'indicators.plan':{'fg':'#123456'}}}, 120)
        with patch.object(rows.status, 'query', return_value=b'%1 16 0 0 0 0 0\n') as query, \
                patch.object(rows.status, 'same_owner', return_value=True), \
                patch.object(rows, 'usage', return_value=(94, False)) as quota, \
                patch.object(rows.status, 'agent_inventory', side_effect=AssertionError('inventory')) as inventory:
            count = Mock(return_value=3)
            progress = Mock(return_value={UUID: dict(todo='2/6')})
            normal = display.render([target], '$0', RECOMMENDED_ITEMS, count, socket='socket', watch=watch,
                                    progress=progress)
            query.return_value = b'%1 16 14 0 0 0 0\n10 /dev/pts/1 $0 120 @1 %1\n'
            client = ('client fields', '10 /dev/pts/1 $0 120 @1 %1'.split())
            self.assertTrue(watch.changed('socket', client))
            self.assertNotIn('Implement this plan', repr(query.call_args))
            active = watch.redraw(watch.active)
            self.assertEqual(tuple(map(plain, normal)), tuple(map(plain, active)))
            for word in ('R', '⠋', 'Working'):
                self.assertIn('#[fg=#123456]' + word, active[0])
            self.assertIsNone(watch.changed('socket', ('client fields', ['other'])))
            count.assert_called_once_with(UUID)
            progress.assert_called_once_with({UUID})
            quota.assert_called_once()
            inventory.assert_not_called()

    def test_original_title_visibility_and_literals(self):
        self.assertEqual(self.render(300, preset='codex')[0], 'R ⠋▕▏' + TITLE.removeprefix('⠋ '))
        self.assertEqual(self.render(300, preset='codex', harness=False, counts=False)[0], TITLE)
        fields = {key.replace('-','_'): 'hide' for key in TITLE_ITEMS}
        fields['model'] = fields['used_tokens'] = 'show'
        self.assertEqual(self.render(preset='codex', fields=fields)[0], 'R▕▏GPT-6.3-Astra | 69K used')
        a, s = self.render(fields=dict(task_progress='hide', thread_id='show', weekly_limit='hide',
                                       five_hour_limit='show', used_tokens='hide'), width=240)
        self.assertIn('5h 29%', a)
        self.assertIn(UUID[:29], a+s)
        for text in ('3/7','94%','69K'):
            self.assertNotIn(text, a+s)
        bad = '#{pane_id} #[hidden] #(printf unexpected)'
        _, a = rows.Rows({}, 220).render([dict(CODEX, title=TITLE.replace('Refactor tmux status', bad))],
                                          '$0', RECOMMENDED_ITEMS)
        self.assertIn(bad.replace('#','##'), a)
        self.assertIn(bad, plain(a))
        self.assertTrue(a.endswith('#[default]'))

    def test_efforts_context_styles_and_empty_sources(self):
        for level, (letter, icon, _) in rows.EFFORT.items():
            data = [dict(CODEX, title=TITLE.replace('extra high', level))]
            self.assertIn('6.3 · ' + ('persist' if level == 'persistent' else level), self.render(panes=data)[1])
            self.assertIn('6.3 · ' + icon, self.render(panes=data, reasoning_format='icons')[1])
            self.assertIn('6.3 · ' + letter, self.render(panes=data, reasoning_format='letters')[1])
            self.assertIn('6.3 · ' + level, self.render(panes=data, reasoning_format='full')[1])
        self.assertIn('𝍡 69%', self.render(context_value='remaining')[1])
        self.assertIn('𝍣 69%', self.render(context_value='remaining', context_meter='remaining')[1])
        self.assertIn(' 31%', self.render(context_label='icon')[1])
        self.assertIn('ctx 31%', self.render(context_label='compact')[1])
        self.assertIn('▎ 31%', self.render(context_label='dynamic')[1])
        self.assertEqual(''.join(rows.context_meter(i) for i in (0,1,25,50,75,99,100)), '□▏▎▌▊▉█')
        prefs = dict(colors={'agents.model':dict(fg='#123456'), 'agents.version':dict(italic=True,bold=False),
                             'codex_usage.git_separator':dict(fg='#887766')},
                     formatting={'agents':dict(separator=' # ')})
        a, s = rows.Rows(prefs, 180).render(PANES, '$0', RECOMMENDED_ITEMS)
        self.assertIn('#[fg=#123456]Astra', s)
        self.assertIn('#[italics,nobold]6.3', s)
        self.assertIn('#[fg=#887766] · ', s)
        self.assertIn(' ## ', a)
        for agent in ('copilot','gemini','pi','claude'):
            a, _ = self.render(panes=[dict(CODEX, harness=agent, state='unknown')], usage=False)
            self.assertEqual(a, rows.BADGES[agent])
        self.assertEqual(self.render(panes=[dict(CODEX, harness='')]), ('', ''))
        self.assertEqual(self.render(panes=[dict(CODEX, title='', thread='')], usage=False)[0], 'R▕▏Working')

    def test_context_uses_quarters_independent_of_quota(self):
        display = rows.Rows({}, 120)
        for color, values in [('green', (1, 24)), ('yellow', (25, 49)),
                              ('colour208', (50, 74)), ('red', (75, 99, 100))]:
            for used in values:
                for fields in ({'context-used': f'{used}%'}, {'context-remaining': f'{100-used}%'}):
                    with self.subTest(fields=fields):
                        self.assertEqual(display.context(fields, None), f'#[fg={color}]{rows.RODS[(used-1)//20]} #[bold]{used}%#[default]')
        self.assertEqual(display.budget_color(75), '#[fg=green]')
        self.assertEqual(display.budget_color(10), '#[fg=colour208]')
        fixed = rows.Rows({'options': {'agents': {'context_color': 'fixed'}},
                           'colors': {'agents.context': {'fg': '#123456'}}}, 120)
        self.assertEqual(fixed.context({'context-used':'75%'}, None), '#[fg=#123456]𝍣 #[bold]75%#[default]')

    def test_rod_boundaries_and_independent_number_styles(self):
        display = rows.Rows({}, 80)
        for i, rod in enumerate('𝍠𝍡𝍢𝍣𝍤'):
            for n in (i * 20 + 1, (i + 1) * 20):
                value = plain(display.context({'context-remaining':f'{100-n}%'}, 2))
                self.assertEqual(value, f'{rod} {n}%  2')
                self.assertEqual(rows.cells(value), rows.cells(f' {n}%  2') + 1)
        self.assertEqual(plain(display.context({'context-used':'76%'}, 2)), '𝍣 76%  2')
        self.assertEqual(plain(rows.clip('𝍣 76%', 1)), '…')
        prefs = dict(colors={'agents.compactions':dict(fg='#010203', bold=True),
                             'agents.compaction_count':dict(fg='#040506', bold=False)},
                     icons={'agents.subagents':''})
        display = rows.Rows(prefs, 80)
        pair = display.context({}, 17)
        self.assertIn('#[fg=#010203,bold] #[default]', pair)
        self.assertIn('#[fg=#040506,nobold]17#[default]', pair)
        self.assertEqual(plain(display.numbered('subagent', '', 12)), ' 12')

    def test_icon_padding_and_percentage_weight(self):
        for name, choices in [('subagent','󰚩'), ('compaction','󰦛󰑐')]:
            for icon in choices:
                display = rows.Rows({'icons': {'agents.' + name + 's': icon}}, 80)
                result = display.numbered(name, '?', 32)
                self.assertIn(icon + ' #[default]', result)
                self.assertEqual(plain(result), icon + ' 32')
        for spacer in ('', '  ', ' # '):
            display = rows.Rows({'formatting': {'agents': {'spacer': spacer}}}, 80)
            self.assertEqual(plain(display.numbered('subagent', 'x', 10)), 'x' + spacer + '10')
        display = rows.Rows({'colors': {'agents.context_used': {'bold': False}}}, 80)
        self.assertIn('𝍣 #[nobold]62%', display.context({'context-used': '62%'}, 0))
        display = rows.Rows({'options': {'agents': {'preset': 'codex'}}}, 120)
        raw = ''.join(display.render([CODEX], '$0', RECOMMENDED_ITEMS, lambda _: 0))
        self.assertIn('Context #[bold]31%#[default]', raw)

    def test_zero_context_leaves_no_separator_and_keeps_observed_compactions(self):
        display = rows.Rows({}, 120)
        for fields in ({}, {'context-used': '0%'}, {'context-remaining': '100%'}):
            self.assertEqual(display.context(fields, 0), '')
            self.assertEqual(plain(display.context(fields, 12)), ' 12')
        title = TITLE.replace('69% left', '100% left').replace('31% used', '0% used')
        panes = [dict(CODEX, title=title)]
        self.assertTrue(self.render(panes=panes)[1].startswith(' 1▕▏Astra'))
        self.assertTrue(self.render(panes=panes, compactions=False)[1].startswith('Astra'))
        self.assertEqual(self.render(300, panes=panes, preset='codex')[0],
                         'R ⠋▕▏' + title.removeprefix('⠋ ').replace('Context 0% used | ', ''))

    def test_title_contract_matches_config(self):
        opts = json.loads((ROOT / 'default/config.json').read_text())['tmux']['settings']['agents']
        self.assertEqual(set(opts['fields']), {key.replace('-','_') for key in TITLE_ITEMS})
        self.assertEqual(rows.compact_model('gpt-6.3-astra'), ('Astra', '6.3'))
        self.assertEqual(rows.compact_model('my-custom-name'), ('my-custom-name', ''))


@unittest.skipUnless(clients.TMUX and clients.BASH and Path('/proc/self/stat').exists(), 'requires tmux and procfs')
class LiveRows(unittest.TestCase):
    def test_real_wrapper_and_inventory_at_four_widths(self):
        from profile_config import context
        from style_config import Styles
        from theme_styles import snapshot
        screen = status_tests.TmuxStatus
        fx = clients.AgentClientTests()
        fx.setUp()
        self.addCleanup(fx.doCleanups)
        for name in ('agent_rows.py','codex-status.py','codex_quota.py','widget_cache.py',
                     'bar-control.py', 'gitmux-status.py'):
            shutil.copyfile(ROOT/'config/tmux'/name, fx.lib/name)
        (fx.lib/'codex_compactions.py').write_text('def count(thread):\n    return 1\n')
        (fx.repo/'lib').symlink_to(ROOT/'lib', target_is_directory=True)
        palette = dict(colors=dict(darker_background='#111213', dark_background='#232425', background='#484950', foreground='#ddeeff',
                                   dark_foreground='#888899', green='#11ff22', blue='#1212ff', bright_blue='#5678ff',
                                   light_foreground='#aabbcc', yellow='#fffe22', magenta='#ff22cc'))
        styles = Styles(ROOT, context(ROOT, 'termux'), palette=palette)
        published = fx.root / 'state/dots/current/theme/preferences.json'
        published.parent.mkdir(parents=True)
        published.write_text(json.dumps(snapshot(None,ROOT,styles=styles)))
        codex = fx.root/'.codex'
        codex.mkdir()
        (codex/'config.toml').write_text('[tui]\nterminal_title=' + json.dumps(RECOMMENDED_ITEMS))
        code = r"""
import ctypes, os, time
from pathlib import Path
ctypes.CDLL(None).prctl(15, b'codex', 0, 0, 0)
if not os.fork():
    ctypes.CDLL(None).prctl(15, b'nvim', 0, 0, 0)
    Path.home().joinpath('editor').write_text(str(os.getpid()))
    time.sleep(120)
else:
    active = False
    while True:
        current = (Path.home() / 'plan').exists()
        if current != active:
            text = '  Plan mode · 82% context left' if current else ''
            os.write(1, ('\033[2J\033[6;1H' + text + '\033[3;3H').encode())
            active = current
        time.sleep(.01)
"""
        project = fx.root / 'demo ü'
        (project / '.git').mkdir(parents=True)
        (project / '.git/HEAD').write_text('ref: refs/heads/main\n')
        pane = fx.tm('new-window','-P','-F','#{pane_id}','-c',str(project),sys.executable,'-B','-c',code)
        fx.tm('select-pane','-t',pane,'-T',TITLE)
        overview = fx.root/'state/dots/codex-alerts/overview.json'
        overview.parent.mkdir(mode=0o700, exist_ok=True)
        def report_children():
            now = time.time()
            window = fx.tm('display-message', '-p', '-t', pane, '#{window_id}')
            record = dict(window=window, pane=pane, state='working', thread=UUID,
                          sessions=[], attention=False, subagents=2)
            server = dict(socket=str(fx.socket), key=rows.status.topology.socket_key(fx.socket),
                          updated=now, panes=[record], clients=[], tabs=[])
            overview.touch(mode=0o600)
            overview.write_text(json.dumps(dict(schema=1, time=now, servers=[server])))
        report_children()
        # Use the real top-row expressions, with fixed provider readings.
        source = (ROOT / 'config/tmux/tmux.conf').read_text().splitlines()
        options = ('@dots-gitmux ', '@dots-gitmux-', '@dots-remote-icon ', '@dots-window-spinning ',
                   '@dots-window-work-marker ', '@dots-agent-wrapped ')
        fragment = fx.root / 'status.conf'
        fragment.write_text('\n'.join(line for line in source
            if line.startswith(tuple('set -g ' + option for option in options))) + '\n')
        fx.tm('source-file', str(fragment), ';', 'set', '-g', 'status', '2', ';',
              'set', '-g', '@dots-git-row', '1', ';', 'set', '-g', '@dots-agent-spinner', '1', ';',
              'set', '-g', '@dots-window-codex-working', '1', ';',
              'set', '-g', '@dots-git-snapshot', '󰊤|main !1 ?2 +45-4', ';',
              'set', '-g', 'status-format[1]', 'WINDOW #{E:@dots-window-work-marker} #{E:@dots-agent-wrapped}', ';',
              'set', '-g', 'status-format[2]', '#{E:@dots-gitmux-row}')
        fx.tm('run-shell', '-b', shlex.join([sys.executable, '-B', str(fx.lib/'bar-control.py'), str(fx.socket)]))
        fx.start()
        fx.wait(lambda: len(screen := fx.screen()) >= 3 and 'main !1 ?2 +45-4' in screen[2] and
                re.match('WINDOW [] 1', screen[1]))
        def styled():
            return fx.tm('capture-pane', '-e', '-N', '-p', screen=True).splitlines()

        def resized_rows(width, ready):
            # Check both rows in the same frame. The PTY can be between redraws.
            report_children()
            fx.tm('resize-window','-x',str(width),'-y','24',screen=True)
            captured = []
            def complete():
                if not fx.client().endswith(f' {width} 22'):
                    return False
                captured[:] = styled()[-2:]
                lines = [screen.plain(line) for line in captured]
                return (len(lines) == 2 and all(rows.cells(line) == width and line.rstrip().endswith('▕')
                                                 for line in lines) and ready(*lines))
            fx.wait(complete)
            return captured

        def check_backgrounds(lines, width):
            # capture-pane may carry a color across the newline. Retain the
            # trailing cells so the assertion covers the unused row as well.
            previous = ''
            for line in lines:
                text = screen.plain(line)
                self.assertEqual(rows.cells(text), width)
                end = len(text.rstrip())
                self.assertTrue(text.startswith('▏') and text[end-1] == '▕', text)
                self.assertNotIn('┃', text)
                for pos in range(len(text)):
                    expected = (35,36,37) if pos < end else (72,73,80)
                    colors = screen.colors_at(previous + line, text, pos)
                    self.assertEqual(colors['bg'], expected, (width, pos, text))
                    if text[pos] in '▏▕':
                        self.assertEqual(colors['fg'], (72,73,80), (width, pos, text))
                previous += line

        fx.wait(lambda: 'R ⠋  2▕▏Working' in fx.screen()[-2])
        sleeper = 'import ctypes,time; ctypes.CDLL(None).prctl(15,b"pi",0,0,0); time.sleep(120)'
        other = fx.tm('new-window','-d','-P','-F','#{pane_id}',sys.executable,'-B','-c',sleeper)
        for width in (40,53,80,120):
            current, summary = resized_rows(width, lambda a, s:
                'R ⠋  2▕▏Working' in a and '𝍡 31%  1' in s
                and (width == 40 or 'Astra 6.3 · xhigh' in s)
                and (width < 53 or 'Refactor tmux status' in s))
            self.assertNotIn('R', summary)
            for text, offset, fg, bold in [('R',0,(18,18,255),True), ('Working',0,(18,18,255),True),
                                           ('⠋',0,(18,18,255),True), (' 2',0,(18,18,255),False),
                                           (' 2',2,(86,120,255),True)]:
                self.assertEqual(screen.colors_at(current,text,offset),dict(fg=fg,bg=(35,36,37)))
                self.assertEqual(screen.bold_at(current,text,offset),bold)
            for text, offset, fg, bold in [('𝍡 31%',0,(255,254,34),False), ('𝍡 31%',2,(255,254,34),True),
                                           ('𝍡 31%',4,(255,254,34),True),
                                           (' 1',0,(170,187,204),False), (' 1',2,(221,238,255),True)]:
                self.assertEqual(screen.colors_at(current + summary,text,offset),dict(fg=fg,bg=(35,36,37)))
                self.assertEqual(screen.bold_at(current + summary,text,offset),bold)
            self.assertFalse(screen.bold_at(current, '▕▏'))
            check_backgrounds((current, summary), width)
        # Keep the same client attached while the worker starts and the title changes.
        report_children()
        with patch.dict(os.environ, fx.env, clear=True):
            from todo_index import directory, opened
            self.assertTrue(directory().is_relative_to(fx.root))
            with opened('fixture', write=True) as index:
                index.put('worker', 'status', dict(connected=True))
                index.put('progress', UUID, dict(at=int(time.time()), ttl=600, todo=[2,6], steps=[1,4]))
        fx.wait(lambda: 'Working▕▏󰄬 Todo 2/6 · Steps 3/7▕▏󰪤' in fx.screen()[-2])
        fx.tm('select-pane','-t',pane,'-T',TITLE.replace('Tasks 3/7 | ', ''))
        for width in (40, 53, 80, 120):
            text = '󰄬 T 2/6 · S 1/4' if width == 40 else '󰄬 Todo 2/6 · Steps 1/4'
            lines = resized_rows(width, lambda a, s: 'Working▕▏' + text + '▕' in a)
            check_backgrounds(lines, width)
        overview.unlink()
        editor = (fx.root / 'editor').read_text()
        idle = TITLE.replace('⠋ ', '').replace('Working','Ready').replace('420K in | 57K out', '0 in | 0 out')
        fx.tm('select-pane','-t',pane,'-T',idle, ';',
              'set-option','-p','-t',pane,'@dots-codex-editor',editor+':insert')
        fx.wait(lambda: 'R▕▏Ready' in fx.screen()[-2] and
                screen.colors_at(styled()[-2], 'R')['fg'] == (17,255,34))
        current = styled()[-2]
        self.assertTrue(screen.plain(current).rstrip().endswith('󰪤 94% 69K▕'))
        self.assertEqual(screen.colors_at(current,'Ready')['fg'], (17,255,34))
        fx.tm('kill-pane','-t',other)
        fx.wait(lambda: 'R▕▏Ready' in fx.screen()[-2])
        fx.tm('set-option','-p','-t',pane,'@dots-codex-editor','999999999:insert')
        fx.wait(lambda: screen.colors_at(styled()[-2], 'R')['fg'] == (170,187,204))
        # Toggle only the visible prompt, without changing the title or sending input.
        for active, color in ((True, (255,34,204)), (False, (170,187,204))):
            flag = fx.root / 'plan'
            started = time.monotonic()
            flag.touch() if active else flag.unlink()
            while True:
                current = styled()[-2]
                if screen.colors_at(current, 'Ready')['fg'] == color:
                    break
                self.assertLess(time.monotonic() - started, .65, current)
                time.sleep(.01)
            for word in ('R', 'Ready'):
                for offset in range(len(word)):
                    self.assertEqual(screen.colors_at(current, word, offset)['fg'], color)
            self.assertEqual(fx.tm('display-message', '-p', '-t', pane, '#{pane_title}'), idle)
        fx.tm('select-window','-t',':0')
        fx.wait(lambda: fx.client().endswith(' 120 23') and 'R▕▏󰄬 3/7▕▏󰪤 94%' in fx.screen()[-1])
        self.assertEqual(screen.colors_at(styled()[-1],'R')['fg'], (17,255,34))
        check_backgrounds(styled()[-1:], 120)
        fx.wait(lambda: fx.tm('display-message','-p','#{status}') == '2' and 'main' not in fx.screen()[2])
        fx.tm('kill-pane','-t',pane)
        fx.wait(lambda: fx.client().endswith(' 120 24'))
        fx.tm('detach-client')
        fx.done(0, b'[detached (from session work)]\n')


if __name__ == '__main__':
    unittest.main()
