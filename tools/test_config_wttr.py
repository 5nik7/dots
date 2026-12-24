#!/usr/bin/env python3
"""Native weather edits never touch the developer's config or weather provider."""
import copy
import io
import json
import os
import shutil
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
import test_profile_config as fixtures
from config_wttr import Native,NativePlan
from profile_config import context
from transactions import Store

class WeatherConfig(unittest.TestCase):
    def setUp(self):
        fixtures.ProfileConfig.setUp(self)
        shutil.copytree(fixtures.ROOT/'config/wttr',self.root/'config/wttr')
        self.environ=patch.dict(os.environ,self.env,clear=True);self.environ.start();self.addCleanup(self.environ.stop)
        self.run_config=lambda *a,**kw:fixtures.ProfileConfig.run_config(self,*a,**kw)

    def test_shipped_labels_and_private_overrides(self):
        from wttr.conditions import ConditionLabels
        from wttr.config_complete import keys, preview
        user = self.home/'config/wttr/config.toml'
        user.parent.mkdir(parents=True)
        user.write_text('[icons]\n"113" = "X" # private note\n"999" = "Y" # do not expose\n'
                        '[night_icons]\n"119" = "Z"\n')
        native = Native(self.root)
        labels = ConditionLabels(native)
        self.assertEqual((len(labels.day), len(labels.night)), (48, 4))
        self.assertEqual(native.values['icons']['113'], 'X')
        self.assertEqual(labels.get('icons', '113'), 'sunny / clear')
        self.assertEqual(labels.get('night_icons', '113'), 'clear night')
        self.assertEqual(labels.get('night_icon_colors', '119'), 'cloudy')
        self.assertEqual(labels.get('icons', '999'), 'condition 999')
        self.assertEqual(next(keys(native, 'icons..')), ('icons["113"]', 'sunny / clear'))
        self.assertEqual(dict(keys(native, 'night_icon_colors['))['night_icon_colors["113"].'], 'clear night')
        self.assertEqual(dict(keys(native, 'SUNNY'))['icon_colors["113"].fg'], 'sunny / clear')
        self.assertFalse(list(keys(native, 'private')))
        self.assertEqual(dict(keys(native, 'icons.'))['icons.precip'], 'precipitation')
        output = io.StringIO()
        with redirect_stdout(output):
            for name in ('icons["113"]', 'icons["999"]', 'icon_colors["113"].', 'night_icons['):
                preview(self.root, name)
        self.assertIn('sunny / clear', output.getvalue())
        self.assertIn('clear night', output.getvalue())
        self.assertNotRegex(output.getvalue(), 'private|do not expose')
        self.assertFalse((self.home/'cache/wttr').exists())

    def test_fzf_tab_artwork_is_separate_from_keys_and_labels(self):
        from wttr.config_complete import complete
        user = self.home/'config/wttr/config.toml'
        user.parent.mkdir(parents=True)
        user.write_text('default_location = "private location"\n'
                        '[icons]\n"113" = "" # private note\n"116" = ""\n"119" = "|"\nhumidity = "雨"\n'
                        '[icon_colors]\n"113" = "yellow"\n"119" = 146\nhumidity = "cyan"\n'
                        '[night_icons]\n"116" = "N"\n[night_icon_colors]\n'
                        '"113" = {fg = "#123456", bg = 42, bold = true}\n')
        palette = self.home/'state/dots/current/theme/palette.json'
        palette.parent.mkdir(parents=True)
        palette.write_text(json.dumps(dict(colors=dict(yellow='#123abc'))))

        def records(*words, mode='color'):
            output = io.StringIO()
            with redirect_stdout(output):
                complete(self.root, words, display_types=True, icon_mode=mode)
            self.assertNotRegex(output.getvalue(), 'private|\x1b')
            rows = [line.split('\t') for line in output.getvalue().splitlines()]
            return {row[1]: row[2:] for row in rows}

        sunny = ['sunny / clear', 'value']
        rows = records('config', 'get', 'icons..')
        self.assertEqual(rows['icons["113"]'], [*sunny, '38;2;18;58;188|'])
        self.assertEqual(rows['icons["116"]'], ['partly cloudy', 'value'])
        self.assertEqual(rows['icons["119"]'][-1], '38;5;146||')
        self.assertEqual(rows['icons.humidity'][-1], '38;5;6|雨')
        self.assertEqual(records('config', 'get', 'icons..', mode='plain')['icons["113"]'], [*sunny, '|'])
        self.assertEqual(records('config', 'get', 'icons..', mode=None)['icons["113"]'], sunny)
        night = records('--config', 'get', 'night_icons..')
        self.assertEqual(night['night_icons["113"]'], ['clear night', 'value', '1;38;2;18;52;86;48;5;42|'])
        self.assertEqual(night['night_icons["116"]'][-1], '|N')
        self.assertEqual(records('set', 'night_icon_colors..')['night_icon_colors["113"].'], night['night_icons["113"]'])
        self.assertEqual(records('set', 'icon_colors["113"].')['icon_colors["113"].fg'], rows['icons["113"]'])
        self.assertEqual(records('set', 'unit_icon', '')['default'], ['°F / °C', 'value'])

    def test_labels_only_use_inline_icon_comments(self):
        from wttr.conditions import ConditionLabels
        path = self.root/'config/wttr/config.toml'
        path.write_text('[icons] # codes\n'
                        '"113" = "a\\"#b"\t# hot\tand sunny\n'
                        "119 = '#' # cloudy #1\n"
                        '"123" = "#"\n'
                        "[night_icons]\n'113' = 'M' # clear night\n"
                        '[icon_colors]\n"113" = "#123456" # do not use\n'
                        '[extra]\n"119" = "Z" # unrelated\n')
        labels = ConditionLabels(Native(self.root))
        self.assertEqual(labels.day, {'113': r'hot\tand sunny', '119': 'cloudy #1'})
        self.assertEqual(labels.night, {'113': 'clear night'})
        self.assertEqual(labels.get('icon_colors', '123'), 'condition 123')

    def test_condition_descriptions_in_native_shells(self):
        from native_completion import complete, mark_editor_quoting
        for shell in ('powershell', 'nu', 'xonsh'):
            for start in (['wttr', 'config', 'get'], ['dots', 'wttr', '--config', 'set'], ['wttr', 'set']):
                with self.subTest(shell=shell, start=start):
                    words = [*start, 'icons[']
                    rows = complete(self.root, shell, words)
                    mark_editor_quoting(words, rows)
                    sunny = next(row for row in rows if row['value'] == 'icons["113"]')
                    self.assertEqual(sunny['description'], 'sunny / clear')
                    self.assertTrue(sunny['quote'])

    def test_unit_icon_presets_in_native_config(self):
        from config_completion import value_candidates
        user = self.home/'config/wttr/config.toml'
        user.parent.mkdir(parents=True)
        user.write_text('units = "metric" # saved units\n')
        key = 'wttr.unit_icon'
        choices = [('default', '°F / °C'), ('nerdfont', '󰔅 / 󰔄'), ('unicode', '℉ / ℃')]
        self.assertEqual(self.run_config('get', key).stdout, 'default\n')
        self.assertEqual(value_candidates(self.root, key), choices)
        self.assertEqual(value_candidates(self.root, 'wttr.settings.unit_icon', 'n'), choices[1:2])
        details = json.loads(self.run_config('explain', key, '--json', native=True).stdout)
        self.assertEqual(details['constraints'], dict(type='string', choices=[v for v, _ in choices]))
        self.assertEqual(details['activation'], 'next invocation')
        self.assertEqual(details['source'], str(user))
        self.assertIn('default, nerdfont, unicode', self.run_config('explain', key).stdout)
        before = user.read_bytes()
        self.run_config('set', key, 'unknown', code=1)
        self.assertEqual(user.read_bytes(), before)
        self.run_config('set', key, 'nerdfont', profile_scope=False)
        self.assertEqual(self.run_config('get', key).stdout, 'nerdfont\n')
        self.assertIn('units = "metric" # saved units', user.read_text())
        self.run_config('unset', key, profile_scope=False)
        self.assertEqual(user.read_bytes(), before)
        self.assertEqual(self.run_config('get', key).stdout, 'default\n')

    def test_free_text_uses_native_string_constraints(self):
        from config_completion import value_spec
        for path in ('default_location', 'language', 'widget', 'icons.location', 'icons["113"]', 'night_icons["113"]'):
            with self.subTest(path=path):
                self.assertEqual(value_spec(self.root, 'wttr.' + path), dict(type='string'))

    def test_custom_icon_does_not_generate_an_invalid_color_setting(self):
        user = self.home/'config/wttr/config.toml'
        user.parent.mkdir(parents=True)
        user.write_text('[icons]\ncustom = "X" # personal\n"123" = "Y"\n')
        native = Native(self.root)
        keys = native.keys()
        self.assertFalse(any('custom' in key for key in keys))
        self.assertIn('apps.wttr.icon_colors["123"].fg', keys)
        for key in keys:
            native.resolve(key)
        plan = NativePlan(self.root, context(self.root))
        plan.edit('apps.wttr.unit_icon', 'unicode')
        self.assertIn('custom = "X" # personal', plan.operations[0]['text'])

    def test_active_file_comments_native_keys_validation_and_undo(self):
        native=Native(self.root);path=native.path
        path.write_text(path.read_text()+'\n[extra]\nkeep = "unchanged" # personal\n')
        before=path.read_text()
        self.run_config('set','wttr.icons["113"]','TEST','--dry-run')
        self.assertEqual(path.read_text(),before)
        result=json.loads(self.run_config('set','wttr.icons["113"]','TEST','--json').stdout)
        self.assertIn('# personal',path.read_text());self.assertIn('# sunny / clear',path.read_text())
        self.assertEqual(self.run_config('get','wttr.icons["113"]').stdout,'TEST\n')
        store=Store(self.home/'state/dots');ops,guards,catalogs=store.inverse(result['transaction'])
        store.apply('undo',ops,guards,retain=True,catalogs=catalogs)
        self.assertEqual(path.read_text(),before)
        self.run_config('set','wttr.days','99',code=1)
        self.assertEqual(path.read_text(),before)
        self.run_config('set','wttr.colors.icon_colors["113"].bg','#123456')
        self.assertEqual(self.run_config('get','wttr.colors.icon_colors["113"].fg').stdout,'yellow\n')
        self.assertEqual(self.run_config('get','wttr.colors.icon_colors["113"].bg').stdout,'#123456\n')
        self.run_config('set','wttr.colors.icon_colors["113"].bg','null','--json-value')
        self.assertEqual(self.run_config('get','wttr.colors.icon_colors["113"].bg').stdout,'null\n')
        user=self.home/'config/wttr';user.mkdir(parents=True)
        shutil.copy2(path,user/'config.toml')
        stale=NativePlan(self.root,context(self.root));stale.edit('apps.wttr.units','metric')
        (user/'config.toml').write_text((user/'config.toml').read_text()+'\n')
        with self.assertRaises(ValueError):stale.apply('set')
        self.assertEqual(Native(self.root).path,user/'config.toml')
        self.run_config('get','wttr.extra.keep',code=1)
        other='windows' if self.platform!='windows' else 'linux'
        self.run_config('set','wttr.units','metric','--profile',other,code=1)

if __name__=='__main__':unittest.main()
