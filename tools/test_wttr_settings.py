#!/usr/bin/env python3
"""Native wttr settings in disposable checkouts and private FZF clients."""
import base64
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

import test_profile_config as fixtures
from test_menus import NativeMenuFixture
import config_menu as menu
from resources import cells
from wttr import settings

ROOT = fixtures.ROOT
CONFIG = '''# Weather fixture
units = "us"
[icons]
"113" = "☀"  # sunny / clear
[icon_colors]
"113" = "yellow"
[extra]
keep = "unknown native field"
'''


def weather_files(root):
    shutil.copytree(ROOT/'default', root/'default')
    path = root/'config/wttr/config.toml'
    path.parent.mkdir(parents=True)
    path.write_text(CONFIG, encoding='utf-8')
    for source in [ROOT/'bin/wttr', *ROOT.glob('bin/dots-wttr*')]:
        shutil.copy2(source, root/'bin'/source.name)
    return path


class WeatherSettings(unittest.TestCase):
    def setUp(self):
        fixtures.ProfileConfig.setUp(self)
        self.path = weather_files(self.root)
        self.env.update(USERPROFILE=str(self.home), APPDATA=str(self.home/'Roaming'),
                        LOCALAPPDATA=str(self.home/'Local'), TMPDIR=str(self.home),
                        TMP=str(self.home), TEMP=str(self.home), PYTHONUTF8='1')
        environment = patch.dict(os.environ, self.env, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        checkout = patch.object(settings, 'ROOT', self.root)
        checkout.start()
        self.addCleanup(checkout.stop)

    def cli(self, *args, dots=False, native=False, code=0):
        if native or os.name == 'nt':
            words = ['wttr', *args] if dots else args
            encoded = base64.b64encode(json.dumps(words).encode()).decode()
            command = [sys.executable, '-B', str(self.root/'lib/dots/native.py'),
                       'cli' if dots else 'wttr', encoded]
        else:
            command = [str(self.root/'bin/dots'), 'wttr', *args] if dots else [str(self.root/'bin/wttr'), *args]
        result = subprocess.run(command, env=self.env, cwd=self.home, capture_output=True,
                                encoding='utf-8', timeout=20)
        self.assertEqual(result.returncode, code, (args, result.stdout, result.stderr))
        self.assertFalse((self.home/'cache/wttr').exists())
        return result.stdout

    def test_aliases_json_and_literal_short_keys(self):
        for index, action in enumerate(['list', 'ls', '--list', None]):
            words = ['config' if index % 2 else '--config']
            if action:
                words.append(action)
            output = self.cli(*words, '-j', '--color', 'always', dots=index % 2, native=index >= 2)
            record = json.loads(output)
            self.assertEqual(record['schema'], 1)
            self.assertEqual(record['path'], str(self.path))
            self.assertEqual(record['config']['unit_icon'], 'default')
            self.assertEqual(record['config']['icon_colors["113"].fg'], 'yellow')
            self.assertNotIn('unknown native field', output)
        self.assertEqual(self.cli('config', 'get', 'icons["113"]', '--color', 'always'), '☀\n')
        self.assertEqual(self.cli('--config', 'get', 'units', dots=True), 'us\n')
        record = json.loads(self.cli('config', 'get', 'days', '--json', native=True, dots=True))
        self.assertEqual((record['key'], record['value'], record['source']), ('days', 3, str(self.path)))
        self.assertIn('unit_icon', self.cli('config'))
        self.assertFalse((self.home/'state').exists())

    def test_weather_table_style_and_redirected_contract(self):
        palette = self.home/'state/dots/current/theme/palette.json'
        palette.parent.mkdir(parents=True)
        palette.write_text(json.dumps(dict(colors=dict(
            selection_background='#010203', selection='#040506', blue='#0a0b0c',
            foreground='#111213', yellow='#102030'))))
        personal = self.home/'config/wttr/config.toml'
        personal.parent.mkdir(parents=True)
        personal.write_text('''[icons]
"113" = "雨" # personal annotation
"119" = "☁"
"999" = ""
[icon_colors]
"113" = "yellow"
"119" = 146
"999" = "default"
wind = "cyan"
[night_icon_colors]
"113" = {fg = "#123456", bg = 200, bold = true}
''', encoding='utf-8')
        data = self.cli('config', 'list')
        self.assertNotIn('┌', data)
        self.assertIn('icons["113"]', data)
        self.assertIn('night_icon_colors["113"].fg', data)
        self.assertNotIn('┌', self.cli('config', 'ls', '--color', 'always'))
        self.env.update(DOTS_MENU_CAPTURE='1', DOTS_COLOR='always', DOTS_ICONS='always', COLUMNS='84')
        output = self.cli('--config', '--list', dots=True)
        self.assertIn('\x1b[38;2;4;5;6m┌', output)
        self.assertIn('\x1b[38;2;4;5;6m│\x1b[0m', output)
        self.assertIn('\x1b[38;2;4;5;6m├', output)
        self.assertIn('\x1b[38;2;4;5;6m└', output)
        self.assertIn('\x1b[38;2;16;32;48m113\x1b[0m ', output)
        self.assertIn('\x1b[38;2;10;11;12m113\x1b[0m ', output)
        self.assertIn('\x1b[38;2;10;11;12mwind\x1b[0m ', output)
        for label in ('yellow', '146', '#123456 bg=200 bold', 'default', 'cyan'):
            self.assertIn(f'\x1b[2;38;2;17;18;19m{label}\x1b[0m ', output)
        self.assertIn('\x1b[38;2;17;18;19msunny / clear\x1b[0m ', output)
        self.assertIn('\x1b[38;2;16;32;48m雨\x1b[0m ', output)
        self.assertIn('\x1b[38;5;146m☁\x1b[0m ', output)
        self.assertIn('\x1b[1;38;2;18;52;86;48;5;200m雨\x1b[0m ', output)
        self.assertIn('condition 999', output)
        self.assertIn('↘', output)
        self.assertNotIn('personal annotation', output)
        self.assertNotIn('icon_colors', output)
        self.assertNotIn('icons[', output)
        plain_rows = re.sub(r'\x1b\[[0-9;]*m', '', output)
        self.assertIn('│ 113 │ 雨 │ sunny / clear │ yellow  │', plain_rows)
        self.assertIn('│ 113 │ 雨 │ sunny / clear │ #123456 bg=200 bold │', plain_rows)
        self.assertIn('│ wind │ ↘  │ wind direction (example) │ cyan │', plain_rows)
        self.env['COLUMNS'] = '20'
        narrow = self.cli('config', 'ls')
        self.assertIn('\x1b[38;2;16;32;48m113\x1b[0m\n\x1b[38;2;16;32;48m雨\x1b[0m\n'
                      '\x1b[38;2;17;18;19msunny / clear\x1b[0m\n\x1b[2;38;2;17;18;19myellow\x1b[0m', narrow)
        self.env['COLUMNS'] = '84'
        hidden = self.cli('config', 'list', '--icons', 'never', native=True)
        self.assertNotIn('雨', hidden)
        self.assertIn('\x1b[2;38;2;17;18;19myellow\x1b[0m ', hidden)
        self.assertIn('\x1b[2;38;2;17;18;19m146\x1b[0m ', hidden)
        plain = self.cli('config', 'list', '--icons', 'never', '--color', 'never', native=True)
        self.assertIn('┌', plain)
        self.assertIn('sunny / clear', plain)
        self.assertNotIn('\x1b', plain)
        self.assertNotIn('雨', plain)
        record = json.loads(self.cli('config', 'list', '--json', native=True))
        self.assertEqual(record['config']['night_icon_colors["113"].fg'], '#123456')
        self.assertEqual(record['config']['icons["113"]'], '雨')

    def test_temperature_table_and_unshaded_icon_cells(self):
        palette = self.home/'state/dots/current/theme/palette.json'
        palette.parent.mkdir(parents=True)
        palette.write_text(json.dumps(dict(colors=dict(
            selection='#010203', dark_background='#040506', darker_background='#070809',
            bright_red='#0a0b0c', foreground='#0d0e0f', yellow='#102030'))))
        self.path.write_text(CONFIG + '''
[temperature_scale]
unit = "F"
thresholds = [19, 33, 50, 75, 85, 95]
colors = ["bold 51", "bold 87", "bold 123", "bold green", "bright bold yellow", "bold 216", "bright bold red"]
''', encoding='utf-8')
        raw = self.cli('config', 'list')
        self.assertIn('temperature_scale.thresholds', raw)
        self.assertIn('temperature_scale.colors', raw)
        self.assertNotIn('▕░▏', raw)
        self.env.update(DOTS_MENU_CAPTURE='1', DOTS_COLOR='always', DOTS_ICONS='always', COLUMNS='84')
        output = self.cli('config', 'list')
        plain = re.sub(r'\x1b\[[0-9;]*m', '', output)
        self.assertNotIn('temperature_scale.', plain)
        self.assertIn('''Temperature (°F)
┌──────────────────────────────┐
│ >= 95 ▕░▏ bold bright red    │
│ 85-94 ▕░▏ bold 216           │
│ 75-84 ▕░▏ bold bright yellow │
│ 50-74 ▕░▏ bold green         │
│ 33-49 ▕░▏ bold 123           │
│ 20-32 ▕░▏ bold 87            │
│ <= 19 ▕░▏ bold 51            │
└──────────────────────────────┘''', plain)
        self.assertIn('\x1b[38;2;1;2;3m│\x1b[0m \x1b[1;38;2;10;11;12m>= 95\x1b[0m '
                      '\x1b[38;2;7;8;9m▕\x1b[0m\x1b[1;38;2;10;11;12m░\x1b[0m'
                      '\x1b[38;2;7;8;9m▏\x1b[0m \x1b[2;38;2;13;14;15mbold bright red\x1b[0m', output)
        self.assertIn('\x1b[1;38;5;87m20-32\x1b[0m', output)
        self.assertIn('\x1b[1;38;5;87m░\x1b[0m', output)
        self.assertNotIn('\x1b[48;2;4;5;6m', output)
        self.assertIn(' \x1b[38;2;16;32;48m☀\x1b[0m  ', output)
        self.assertIn(' \x1b[38;2;13;14;15msunny / clear\x1b[0m ', output)
        record = json.loads(self.cli('--config', 'ls', '--json', dots=True))['config']
        self.assertEqual(record['temperature_scale.thresholds'], [19, 33, 50, 75, 85, 95])
        self.assertEqual(record['temperature_scale.colors'][-1], 'bright bold red')

        # A changed active scale replaces the table on the next call, including its unit.
        user = self.home/'config/wttr/config.toml'
        user.parent.mkdir(parents=True)
        user.write_text('[temperature_scale]\nunit="C"\nthresholds=[-2.5]\n'
                        'colors=["italic #123456", {fg=42, bg=0, underline=true}]\n')
        edited = self.cli('--config', '--list', dots=True)
        self.assertIn('Temperature (°C)', edited)
        self.assertEqual(edited.count('░'), 2)
        self.assertIn('\x1b[4;38;5;42;48;5;0m> -2.5\x1b[0m', edited)
        self.assertIn('\x1b[3;38;2;18;52;86m<= -2.5\x1b[0m', edited)
        self.assertIn('underline 42 bg=0', edited)
        user.write_text('[temperature_scale]\nthresholds=[]\ncolors=[0]\n')
        single = self.cli('config', 'list', '--color', 'never', native=True)
        self.assertIn('All temperatures ▕░▏ 0', single)
        self.assertNotIn('\x1b', single)

    def test_band_ranges_include_only_the_matching_whole_degrees(self):
        from wttr.settings_table import temperature_ranges
        from wttr.styling import temperature_color
        bounds = [19, 33, 50, 75, 85, 95]
        scale = dict(thresholds=bounds, unit='F', colors=list(range(7)))
        cfg = dict(units='us', temperature_scale=scale)
        intervals = list(temperature_ranges(bounds))
        for value in range(-30, 130):
            label = intervals[temperature_color(value, cfg)]
            if value <= 19:
                self.assertEqual(label, '<= 19')
            elif value >= 95:
                self.assertEqual(label, '>= 95')
            else:
                low, high = map(int, label.split('-'))
                self.assertTrue(low <= value <= high, (value, label))
        self.assertEqual(list(temperature_ranges([0, 1, 2, 3.5])),
                         ['<= 0', '0 < t < 1', '1', '2 <= t < 3.5', '>= 3.5'])

    def test_weather_table_malformed_palette_fallbacks(self):
        from config_wttr import Native
        from wttr.settings_table import render_tables
        stream = io.StringIO()
        ui = settings.Presentation(stream)
        ui.color = ui.icons = True
        with patch('wttr.settings_table.current') as current:
            current.return_value.palette = ['selection']
            render_tables(ui, Native(self.root))
            current.return_value.sgr_color.assert_not_called()
        self.assertIn('\x1b[90m┌', stream.getvalue())
        self.assertIn('\x1b[33m113\x1b[0m', stream.getvalue())
        self.assertIn('\x1b[38;5;3m☀\x1b[0m', stream.getvalue())
        self.assertIn('\x1b[2;39myellow\x1b[0m', stream.getvalue())
        self.assertIn('\x1b[39msunny / clear\x1b[0m', stream.getvalue())

    @unittest.skipUnless(os.name == 'posix', 'POSIX terminal')
    def test_weather_tables_real_terminal_widths(self):
        import fcntl, pty, select, struct, termios

        def terminal(width, *words):
            master, slave = pty.openpty()
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 30, width, 0, 0))
            child = subprocess.Popen([self.root/'bin'/words[0], *words[1:]], cwd=self.home,
                                     env=dict(self.env, TERM='xterm-256color', DOTS_ICONS='auto',
                                              DOTS_COLOR='auto', NO_COLOR='1'),
                                     stdout=slave, stderr=slave, stdin=subprocess.DEVNULL)
            os.close(slave)
            data = bytearray()
            try:
                while select.select([master], [], [], 20)[0]:
                    try: part = os.read(master, 65536)
                    except OSError: break
                    if not part: break
                    data.extend(part)
                self.assertEqual(child.wait(timeout=2), 0, data[-300:])
            finally:
                if child.poll() is None: child.kill()
                child.wait()
                os.close(master)
            return data.decode().splitlines()

        source = (ROOT/'config/wttr/config.toml').read_text(encoding='utf-8')
        self.path.write_text(source[source.index('[icons]'):], encoding='utf-8')
        for width, words in ((40, ['wttr', 'config', 'list']), (80, ['dots', 'wttr', 'config', 'ls']),
                             (120, ['wttr', '--config', '--list']), (24, ['wttr', 'config', 'ls']),
                             (16, ['dots', 'wttr', '--config', 'list'])):
            with self.subTest(width=width):
                lines = terminal(width, *words)
                self.assertTrue(all(cells(line) <= width for line in lines), lines)
                self.assertFalse(any('\x1b' in line for line in lines))
                self.assertLess(lines.index('Temperature (°F)'), lines.index('Day'))
                self.assertEqual(sum(line.count('▕░▏') for line in lines), 6)
                self.assertLess(lines.index('Day'), lines.index('Night'))
                self.assertLess(lines.index('Night'), lines.index('Details'))
                lines = lines[lines.index('Day'):]
                if width == 16:
                    self.assertIn('113', lines)
                    self.assertNotIn('┌', ''.join(lines))
                    continue
                self.assertTrue(any('sunny' in line for line in lines))
                if width >= 40:
                    sections = '\n'.join(lines).split('┌')[1:]
                    self.assertEqual(len(sections), 3)
                    for section, count in zip(sections, (48, 4, 7)):
                        rows = section.split('└', 1)[0].splitlines()
                        self.assertEqual(1 + sum(line.startswith('├') for line in rows), count)
                        self.assertTrue(all(cells(line) == cells(rows[0]) + 1 for line in rows[1:]))
                    if width == 40:
                        self.assertTrue(any(line.startswith('│     │    │') and line.endswith('│         │')
                                            and line.split('│')[3].strip() for line in lines))
        self.assertFalse((self.home/'cache/wttr').exists())

    def test_native_transaction_preview_and_failure(self):
        user = self.home/'config/wttr/config.toml'
        user.parent.mkdir(parents=True)
        user.write_text(CONFIG, encoding='utf-8')
        before = user.read_bytes()
        preview = json.loads(self.cli('config', 'set', 'unit_icon', 'unicode', '--dry-run', '--json', dots=True))
        self.assertEqual(preview['status'], 'preview')
        self.assertEqual(user.read_bytes(), before)
        self.assertFalse((self.home/'state').exists())
        saved = json.loads(self.cli('set', 'unit_icon', '"unicode"', '--json-value', '--json', native=True))
        self.assertEqual(saved['path'], str(user))
        self.assertTrue(saved['transaction'])
        self.assertIn('unknown native field', user.read_text(encoding='utf-8'))
        self.assertIn('# Weather fixture', user.read_text(encoding='utf-8'))
        self.assertEqual(self.cli('config', 'get', 'unit_icon', dots=True), 'unicode\n')
        after = user.read_bytes()
        before_repeat = user.stat().st_mtime_ns
        repeat = json.loads(self.cli('--config', 'set', 'unit_icon', 'unicode', '--json', dots=True))
        self.assertEqual(repeat['status'], 'unchanged')
        self.assertIsNone(repeat['transaction'])
        self.assertEqual(user.stat().st_mtime_ns, before_repeat)
        self.cli('--config', 'set', 'unit_icon', 'invalid', dots=True, code=2)
        self.assertEqual(user.read_bytes(), after)
        self.assertEqual(self.path.read_text(encoding='utf-8'), CONFIG)
        store = fixtures.Store(self.home/'state/dots')
        operations, guards, catalogs = store.inverse(saved['transaction'])
        store.apply('undo', operations, guards, retain=True, catalogs=catalogs)
        self.assertEqual(user.read_bytes(), before)

    def test_get_in_terminal_skips_browser_and_preserves_plain_values(self):
        with patch.dict(os.environ, TERM='xterm', DOTS_COLOR='always', DOTS_ICONS='never'), \
             patch.object(settings, 'terminal', return_value=True), \
             patch.object(menu, 'browser_available', side_effect=AssertionError('unexpected picker')):
            for key, expected in [('unit_icon', 'default'), ('icons["113"]', '☀'),
                                  ('show_location_attribution', 'true'), ('days', '3')]:
                with self.subTest(key=key), redirect_stdout(io.StringIO()) as result:
                    self.assertEqual(settings.main(['get', key]), 0)
                    self.assertEqual(result.getvalue(), expected + '\n')
            with redirect_stdout(io.StringIO()) as result:
                self.assertEqual(settings.main(['get', 'icons["113"]', '--json']), 0)
                self.assertEqual(json.loads(result.getvalue())['value'], '☀')
        self.assertFalse((self.home/'cache/wttr').exists())

    def test_scoped_picker_get_typed_review_cancel_and_save(self):
        with patch.dict(os.environ, TERM='xterm'), patch.object(settings, 'terminal', return_value=True), \
             patch.object(menu, 'browser_available', return_value=True), \
             patch.object(menu, 'Inventory', side_effect=AssertionError('global inventory')), \
             patch.object(menu, 'show', side_effect=AssertionError('unexpected details')):
            with patch.object(menu, 'select', return_value='list'), patch.object(menu, 'run_action', return_value=0) as run:
                self.assertEqual(settings.main([]), 0)
                self.assertEqual(run.call_args.args[0][-2:], ['config', 'list'])
                self.assertEqual(run.call_args.kwargs['kind'], 'output')
            with patch.object(menu, 'select', side_effect=['get', 'apps.wttr.unit_icon']) as select, \
                 redirect_stdout(io.StringIO()) as result:
                self.assertEqual(settings.main([]), 0)
                self.assertEqual([x[0] for x in select.call_args_list[0].args[1]], ['list', 'get', 'set'])
                self.assertTrue(all(k.startswith('apps.wttr.') for k, _ in select.call_args_list[1].args[1]))
                self.assertEqual(result.getvalue(), 'default\n')
            with patch.object(menu, 'select', return_value=None), redirect_stdout(io.StringIO()) as result:
                self.assertEqual(settings.main(['get']), 0)
                self.assertEqual(result.getvalue(), '')
            before = self.path.read_bytes()
            with patch.object(menu, 'select', side_effect=['apps.wttr.unit_icon', '"unicode"', 'cancel']) as select:
                self.assertEqual(settings.main(['set']), 0)
                labels = [label for _, label in select.call_args_list[1].args[1]]
                self.assertIn('unicode · ℉ / ℃', labels)
                self.assertEqual(select.call_args.args[1], [('cancel', 'Cancel'), ('save', 'Save')])
                self.assertIn('unicode', select.call_args.args[3])
            self.assertEqual(self.path.read_bytes(), before)
            with patch.object(menu, 'select', side_effect=['"unicode"', 'save']) as select, \
                 redirect_stdout(io.StringIO()) as result:
                self.assertEqual(settings.main(['set', 'unit_icon']), 0)
                self.assertEqual(select.call_count, 2)
                self.assertIn('dots files undo', result.getvalue())
            self.assertIn('unicode', self.path.read_text(encoding='utf-8'))

    def test_literal_icon_location_and_stale_free_text_review(self):
        with redirect_stdout(io.StringIO()), patch.dict(os.environ, TERM='xterm'), \
             patch.object(settings, 'terminal', return_value=True), patch.object(menu, 'browser_available', return_value=True):
            settings.main(['set', 'icons["113"]', '1'])
            settings.main(['set', 'default_location', '"123"'])
            self.assertIn('"1"', self.path.read_text(encoding='utf-8'))
            self.assertIn('"123"', self.path.read_text(encoding='utf-8'))
            settings.main(['set', 'default_location', '""'])
            with patch.object(menu, 'select', side_effect=['custom', 'save']), \
                 patch.object(menu, 'prompt', return_value='true') as prompt:
                settings.main(['set', 'icons["113"]'])
                self.assertEqual(prompt.call_args.args[0], '1')
                self.assertIn('"true"', self.path.read_text(encoding='utf-8'))
            before = self.path.read_bytes()
            with patch.object(menu, 'select', return_value='edit'), \
                 patch.object(menu, 'prompt', side_effect=menu.SelectionEvent('back')) as prompt:
                self.assertEqual(settings.main(['set', 'default_location']), 0)
                self.assertEqual(prompt.call_args.args[0], '')
                self.assertEqual(self.path.read_bytes(), before)
            def drift(title, choices, *args):
                if title == 'Review change':
                    self.path.write_bytes(before + b'\n# another editor\n')
                    return 'save'
                return 'edit'
            with patch.object(menu, 'select', side_effect=drift), patch.object(menu, 'prompt', return_value='Fixture City'):
                with self.assertRaisesRegex(ValueError, 'Configuration changed'):
                    settings.main(['set', 'default_location'])
                self.assertEqual(self.path.read_bytes(), before + b'\n# another editor\n')

    def test_malformed_native_configuration_still_allows_help(self):
        self.path.write_text('not [valid =', encoding='utf-8')
        self.assertIn('Weather configuration', self.cli('config', '--help'))
        self.assertEqual(self.cli('config', 'get', 'units', code=2), '')

    def test_incomplete_data_missing_fzf_and_unknown_keys(self):
        with patch.object(menu, 'select', side_effect=AssertionError('unexpected menu')):
            for args in (['get'], ['set'], ['get', 'units', 'bad'], ['set', 'units', '--json'],
                         ['set', 'units', '--dry-run'], ['get', 'extra.keep'], ['get', 'wttr.units'],
                         ['set', 'apps.wttr.units', 'metric'], ['set', 'tmux.status', 'no'], ['set', 'icons', '{}'],
                         ['--list', 'get'], ['--refresh'], ['--config', 'elsewhere']):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    settings.main(args)
            with patch.dict(os.environ, TERM='xterm'), patch.object(settings, 'terminal', return_value=True), \
                 patch.object(menu, 'browser_available', return_value=False), redirect_stdout(io.StringIO()) as output:
                settings.main(['get', 'units'])
                self.assertEqual(output.getvalue(), 'us\n')
                with self.assertRaisesRegex(ValueError, 'FZF'):
                    settings.main(['set', 'days'])
        self.assertEqual(self.path.read_text(encoding='utf-8'), CONFIG)
        self.assertFalse((self.home/'state').exists())


class WeatherSettingsPopup(NativeMenuFixture):
    def test_private_client_settings(self):
        root = Path(self.env['DOTS'])
        (root/'bin').mkdir(parents=True)
        shutil.copytree(ROOT/'lib/dots', root/'lib/dots', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        path = weather_files(root)
        before = path.read_bytes()
        code = '''import json, os, subprocess
from dataclasses import asdict
from menu_tmux import TmuxContext, request_file
context = TmuxContext.capture(client=os.environ['CLIENT'])
with request_file(dict(schema=1, context=asdict(context))) as request:
    raise SystemExit(subprocess.call([os.environ['DOTS']+'/bin/wttr', *json.loads(os.environ['WORDS'])],
                                     env=dict(os.environ, DOTS_MENU_CONTEXT=str(request))))
'''
        cases = [(40, ['set', 'unit_icon']), (80, ['config', 'get']), (120, ['config'])]
        if shutil.which('less'):
            cases.append((96, ['--config']))
        for width, words in cases:
            with self.subTest(width=width):
                self.fcntl.ioctl(self.first[1], self.termios.TIOCSWINSZ, self.struct.pack('HHHH', 30, width, 0, 0))
                time.sleep(.1)
                self.drain(self.first[1])
                self.drain(self.second[1])
                worker = self.worker(code, WORDS=json.dumps(words))
                if width == 40:
                    self.receive(self.first[1], b'nerdfont')
                    os.write(self.first[1], b'unicode')
                    time.sleep(.15)
                    os.write(self.first[1], b'\r')
                    review = self.receive(self.first[1], b'Cancel')
                    self.assertIn(b'Save', review)
                    os.write(self.first[1], b'\r')
                elif width == 80:
                    self.receive(self.first[1], b'unit_icon')
                    os.write(self.first[1], b'unit_icon')
                    time.sleep(.15)
                    os.write(self.first[1], b'\r')
                elif width == 96:
                    self.receive(self.first[1], b'List')
                    os.write(self.first[1], b'\r')
                    report = self.receive(self.first[1], b'Back q')
                    if b'sunny / clear' not in report:
                        os.write(self.first[1], b'G')
                        report += self.receive(self.first[1], b'sunny / clear')
                    self.assertIn(b'113', report)
                    self.assertNotIn(b'sunny / clear', self.drain(self.second[1]))
                    os.write(self.first[1], b'q')
                else:
                    self.receive(self.first[1], b'List')
                    os.write(self.first[1], b'\x03')
                out, err = worker.communicate(timeout=15)
                expected = 'default\n' if width == 80 else ''
                self.assertEqual((worker.returncode, out), (130 if width == 120 else 0, expected), err)
                self.assertNotIn(b'wttr', self.drain(self.second[1]))
                self.assertEqual(path.read_bytes(), before)
        self.assertFalse((self.home/'cache/wttr').exists())


if __name__ == '__main__':
    unittest.main()
