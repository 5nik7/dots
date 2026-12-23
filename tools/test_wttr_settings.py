#!/usr/bin/env python3
"""Native wttr settings in disposable checkouts and private FZF clients."""
import base64
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

import test_profile_config as fixtures
from test_menus import NativeMenuFixture
import config_menu as menu
from wttr import settings

ROOT = fixtures.ROOT
CONFIG = '''# Weather fixture
units = "us"
[icons]
"113" = "☀"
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

    def test_scoped_picker_details_typed_review_cancel_and_save(self):
        with patch.dict(os.environ, TERM='xterm'), patch.object(settings, 'terminal', return_value=True), \
             patch.object(menu, 'browser_available', return_value=True), \
             patch.object(menu, 'Inventory', side_effect=AssertionError('global inventory')), \
             patch.object(menu, 'show') as show:
            with patch.object(menu, 'select', return_value='list'), patch.object(menu, 'run_action', return_value=0) as run:
                self.assertEqual(settings.main([]), 0)
                self.assertEqual(run.call_args.args[0][-2:], ['config', 'list'])
                self.assertEqual(run.call_args.kwargs['kind'], 'output')
            with patch.object(menu, 'select', side_effect=['get', 'apps.wttr.unit_icon']) as select:
                self.assertEqual(settings.main([]), 0)
                self.assertEqual([x[0] for x in select.call_args_list[0].args[1]], ['list', 'get', 'set'])
                self.assertTrue(all(k.startswith('apps.wttr.') for k, _ in select.call_args_list[1].args[1]))
                self.assertIn('nerdfont', show.call_args.args[0])
            with patch.object(menu, 'select', side_effect=AssertionError('unexpected navigation')):
                self.assertEqual(settings.main(['get', 'unit_icon']), 0)
                self.assertIn('config.toml', show.call_args.args[0])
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
    def test_private_client_get_and_set(self):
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
        for width, words in ((40, ['set', 'unit_icon']), (80, ['config', 'get']), (120, ['config'])):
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
                    self.receive(self.first[1], b'nerdfont')
                    os.write(self.first[1], b'\x1b')
                else:
                    self.receive(self.first[1], b'List')
                    os.write(self.first[1], b'\x03')
                out, err = worker.communicate(timeout=15)
                self.assertEqual((worker.returncode, out), (130 if width == 120 else 0, ''), err)
                self.assertNotIn(b'wttr', self.drain(self.second[1]))
                self.assertEqual(path.read_bytes(), before)
        self.assertFalse((self.home/'cache/wttr').exists())


if __name__ == '__main__':
    unittest.main()
