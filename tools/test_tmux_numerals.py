#!/usr/bin/env python3
"""Display-only numbering in the Termux tab strip, sessions, windows and counts."""
import json
import unittest

import test_codex_plan_views as views
from harness_indicators import NUMERAL_STYLES, count_text, numeral_text
from status_styles import cells
from test_codex_attention import styled_cells, tabs


def plain(text):
    return ''.join(char for char, _ in styled_cells(text))


class Numerals(unittest.TestCase):
    def test_digits_and_whole_values(self):
        self.assertEqual(len(set(NUMERAL_STYLES)), 17)
        for style, first in (('mono', 0x1D7F6), ('sans', 0x1D7E2), ('sans-heavy', 0x1D7EC),
                             ('serif', 0x1D7CE), ('wide', 0xFF10)):
            with self.subTest(style=style):
                sample = ''.join(chr(first+i) for i in range(10))
                self.assertEqual(numeral_text('0123456789', style), sample)
                self.assertEqual(cells(sample), 20 if style == 'wide' else 10)
                self.assertEqual(count_text(dict(digits=style), 109), sample[1]+sample[0]+sample[9])
        for style, glyphs in (('roman', '󱂈󱂉󱂊󱂋󱂌󱂍󱂎󱂏󱂐󱂑'), ('tally', '󱪼󱪽󱪾󱪿󱫀')):
            options = dict(digits=style, format='a:*/*')
            for value in (*range(12), 1002, 4096):
                with self.subTest(style=style, value=value):
                    label = glyphs[value-1]+'\u00a0' if 1 <= value <= len(glyphs) else str(value)
                    self.assertEqual(numeral_text(value, style), label)
                    self.assertEqual(count_text(options, value), f'a:{label}/{label}' if value else '')
            self.assertEqual(count_text(options, 4097), '')

    def test_termux_tabs_with_and_without_activity(self):
        prefs = dict(options=dict(tabs=dict(digits='wide'), session=dict(digits='serif'),
                                  indicators=dict(subagents=dict(digits='tally'))),
                     icons={'harness.pi':'Pi'})
        colors = ['black', 'white', 'blue', 'white']
        def render(count, width, states):
            snapshot = dict(count=count, sessions=[dict(pid=i, tty=f'pts/{i}') for i in range(1,count+1)])
            return tabs.render_attention_tabs(snapshot, 'pts/1', colors, width, 'white', 'black',
                                              states, 0, 'red', 'black', prefs)
        self.assertEqual(render(1, 40, {}), '')
        self.assertEqual(plain(render(2, 8, {})), '▏１▕▏２▕')
        self.assertEqual(plain(render(2, 7, {})), '▏１▕>')
        states = {(2, 10, 'pts/2'): dict(harness='pi', state='working', subagents=5)}
        for width in (40, 80, 120):
            text = render(11, width, states)
            self.assertLessEqual(cells(text), width)
            self.assertIn('▏１▕▏２ Pi 󱫀\u00a0▕', plain(text))
        prefs['options']['tabs']['digits'] = 'roman'
        self.assertIn('▏󱂑\u00a0▕▏11▕', plain(render(11, 80, {})))

    def test_multiple_sessions_change_only_the_number_span(self):
        rows = [('$2', 'work-2', '', '2', '', '{}'), ('$3', 'test10', '', '10', '', '{}')]
        cfg = dict(digits='roman')
        prefs = dict(options=dict(session=cfg, tabs=dict(digits='wide')))
        text = views.sessions.render(rows, '$2', 40, prefs, {'$3': 'finished'})
        self.assertEqual(plain(text), '▏󱂉\u00a0 work-2▕▏󱂑\u00a0 test10▕')
        cfg['show_number'] = False
        self.assertEqual(plain(views.sessions.render(rows, '$2', 40, prefs)), '▏work-2▕▏test10▕')


@unittest.skipUnless(views.fixtures.TMUX and views.fixtures.BASH, 'native tmux and Bash required')
class NativeNumerals(unittest.TestCase):
    setUp = views.Terminal.setUp
    snapshot = views.Terminal.snapshot
    publish = views.Terminal.publish

    def test_all_presets_agree_across_the_renderers(self):
        from tmux_controls import numeral_format
        snapshot = dict(count=2, sessions=[dict(pid=i, tty=f'pts/{i}') for i in (1, 2)])
        rows = [('$1', 'one', '', '1', '', '{}'), ('$2', 'two', '', '2', '', '{}')]
        for digits in NUMERAL_STYLES:
            with self.subTest(digits=digits):
                settings = dict(digits=digits)
                prefs = dict(options=dict(tabs=settings, session=settings))
                strip = tabs.render_attention_tabs(snapshot, 'pts/1', ['black', 'white', 'blue', 'white'],
                                                   40, 'white', 'black', {}, 0, 'red', 'black', prefs)
                sessions = views.sessions.render(rows, '$1', 40, prefs)
                first, second = (numeral_text(i, digits) for i in (1, 2))
                self.assertEqual(plain(strip), f'▏{first}▕▏{second}▕')
                self.assertEqual(plain(sessions), f'▏{first} one▕▏{second} two▕')
                # The compiled label and count can differ in their overhang padding.
                query = []
                expected = []
                for i in (1, 2, 5, 6, 9, 10, 11, 1002):
                    value = '#{l:' + str(i) + '}'
                    query.extend([numeral_format(value, digits), numeral_format(value, digits, count=True)])
                    expected.extend([numeral_text(i, digits), count_text(settings, i)])
                actual = self.inner('display-message', '-p', '|'.join(query) + '|')
                self.assertEqual(actual, '|'.join(expected) + '|')

    def test_independent_numbers_in_a_private_client(self):
        path = self.fx.repo/'default/config.json'
        data = json.loads(path.read_text())
        settings = data['tmux']['settings']
        settings['tabs']['digits'] = 'sans'
        settings['session']['digits'] = 'wide'
        settings['windows']['digits'] = 'roman'
        settings['indicators']['subagents'].update(digits='tally', format='a:*')
        data['tmux']['icons']['harness']['codex'] = 'H'
        path.write_text(json.dumps(data))
        self.publish()
        self.inner('set-option', '-t', 'fixture', '@dots-session-number', '10')
        self.inner('set-option', '-g', 'renumber-windows', 'off')
        self.inner('set-option', '-g', 'status-interval', '1')
        self.assertEqual(self.inner('display-message', '-p', '#{E:@dots-window-number}'), '')
        self.window = self.inner('new-window', '-t', ':10', '-P', '-F', '#{window_id}',
                                 '-n', 'ai', 'sleep 120')
        self.snapshot('working', 'agents5')
        self.fx.snapshot(['pts/90001', 'pts/90002'])
        outer = views.Terminal.attach_view(self)
        for width in (40, 80, 120):
            outer('resize-window', '-t', 'view', '-x', str(width), '-y', '24')
            session = '１０ fix▕▏' if width == 40 else '１０ fixture▕▏'
            self.fx.await_screen(outer, 'view', lambda rows: len(rows)>1 and '▏𝟣▕▏𝟤▕' in rows[0]
                                 and session in rows[1] and '󱂑\u00a0 ai H a:󱫀\u00a0' in rows[1]
                                 and self.inner('list-clients', '-F', '#{client_width}') == str(width))
        def check_numbers(expected, count):
            query = '#{@dots-session-number} #I #{E:@dots-window-agents} #{E:@dots-window-number}|#{E:@dots-agent-count}'
            numbers, badge = self.inner('display-message', '-p', '-t', self.window, query).split('|')
            self.assertEqual(numbers, expected)
            self.assertEqual(plain(badge), count)
            for _, style in styled_cells(badge):
                self.assertEqual(style['fg'], '#5555ff')
                self.assertTrue(style['bold'])
        check_numbers('10 10 5 󱂑\u00a0', 'a:󱫀\u00a0')
        self.inner('move-window', '-s', self.window, '-t', ':11')
        self.snapshot('working', 'agents6')
        check_numbers('10 11 6 11', 'a:6')


if __name__ == '__main__':
    unittest.main()
