#!/usr/bin/env python3
"""Native weather edits never touch the developer's config or weather provider."""
import copy
import json
import os
import shutil
import unittest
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
