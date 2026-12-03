#!/usr/bin/env python3
"""App identity discovery, editing and compatibility through Config's frontends."""
import json
import io
import os
import shutil
import unittest
from unittest.mock import patch

import test_profile_config as fixtures
from config_completion import key_candidates, value_candidates
from config_menu import Draft, Inventory, tree_rows
from profile_config import keys


class IdentityConfig(unittest.TestCase):
    run_config = fixtures.ProfileConfig.run_config

    def setUp(self):
        fixtures.ProfileConfig.setUp(self)
        shutil.copytree(fixtures.ROOT / 'default', self.root / 'default')
        env = patch.dict(os.environ, self.env, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_public_and_compatibility_routes(self):
        key = 'codex.icon'
        native = self.root / 'config/tmux/codex-alerts.toml'
        native.parent.mkdir()
        shutil.copy2(fixtures.ROOT / 'config/tmux/codex-alerts.toml', native)
        original = native.read_bytes()
        self.run_config('set', 'icon.codex', '', '--no-refresh', native=True)
        self.run_config('set', 'tmux.icons.codex', 'T', '--no-refresh')
        self.run_config('set', 'colors.codex.bold', 'false', '--no-refresh')
        self.assertEqual(self.run_config('get', key).stdout, '\n')
        self.assertEqual(self.run_config('get', 'icons.tmux.codex', native=True).stdout, 'T\n')
        self.assertEqual(self.run_config('get', 'codex.colors.bold', native=True).stdout, 'false\n')
        prefs = self.path.with_name('config.json')
        saved = json.loads(prefs.read_text())
        self.assertEqual(saved['codex'], {'icon': '', 'colors': {'bold': False}})
        self.assertEqual(saved['tmux']['icons']['codex'], 'T')
        self.assertEqual(self.run_config('path', key, '--profile', self.platform).stdout.strip(), str(prefs))
        self.assertEqual(json.loads(self.run_config('explain', key, '--json').stdout)['key'], key)
        aggregate = json.loads(self.run_config('list', '--json').stdout)['config']
        self.assertEqual(aggregate['icons']['tmux']['codex'], 'T')
        self.assertEqual(aggregate['icon']['codex'], '')
        self.assertNotIn('apps', aggregate)
        self.assertEqual(native.read_bytes(), original)
        for retired in ('apps.codex.icon', 'apps.codex.identity.overrides', 'icons.applications.codex'):
            self.assertIn('retired', self.run_config('get', retired, code=1).stderr)
        self.run_config('unset', key, '--no-refresh', native=True)
        self.assertNotEqual(self.run_config('get', 'icon.codex').stdout, '\n')

    def test_native_icon_maps_keep_their_owner(self):
        for key, value in [('icons.nvim.applications.codex', 'nested'), ('icons.nvim["applications.codex"]', 'literal'),
                           ('nvim.icons.identity', 'native'), ('icons.nvim.navigation.codex', 'nav')]:
            self.run_config('set', key, value, '--no-refresh')
            self.assertEqual(self.run_config('get', key, native=True).stdout.strip(), value)
        obj = json.loads(self.run_config('get', 'nvim.icons', '--json').stdout)['value']
        self.assertEqual({k:obj[k] for k in ('applications','applications.codex','identity','navigation')}, {'applications': {'codex': 'nested'}, 'applications.codex': 'literal',
                               'identity': 'native', 'navigation': {'codex': 'nav'}})
        self.assertNotEqual(self.run_config('get', 'codex.icon').stdout.strip(), 'nested')

    def test_discovery_browser_and_color_choices(self):
        canonical = 'cli.colors.icons.tmux.fg'
        from config_namespace import public_key
        catalog = [public_key(key) for key in keys(self.root, defaults=True)]
        self.assertIn(canonical, catalog)
        self.assertFalse(any('applications' in key for key in catalog))
        self.assertFalse(any(key.split('.')[:1] == ['apps'] and key.split('.')[2:3] == ['identity'] for key in catalog))
        self.assertIn('tmux.icon', dict(key_candidates(self.root, 'tmux..')))
        self.assertEqual([value for value, _ in value_candidates(self.root, 'tmux.colors.bold')],
                         ['true', 'false'])
        browser = Inventory(self.root, 'defaults', no_refresh=True)
        row = browser.find('colors.cli.icons.tmux.fg')
        self.assertEqual(public_key(row.key), canonical)
        self.assertEqual(Draft(browser, row).prepare('blue').proposed, 'blue')
        icon = browser.find('icon.tmux')
        self.assertEqual(browser.app_row(icon, 'cli').key, 'apps.cli.icons.tmux')
        self.assertEqual(Draft(browser, icon).prepare('T').proposed, 'T')
        self.assertIn('icon.tmux', {row.key for row in tree_rows(browser, 'icons')})
        self.assertIn('colors.cli.icons.tmux', {row.key for row in tree_rows(browser, 'colors')})
        tmux = {row.key for row in tree_rows(browser, 'tmux.colors')}
        self.assertIn('tmux.colors.fg', tmux)
        self.assertIn('tmux.colors.battery.normal', tmux)

    def test_reference_and_selected_human_categories(self):
        reference = 'tmux.colors.fg'
        self.run_config('set', reference, 'green', '--no-refresh')
        self.run_config('set', 'colors.ui.accent.fg', reference, '--no-refresh', native=True)
        self.assertEqual(self.run_config('get','colors.ui.accent.fg').stdout, reference + '\n')
        choices = dict(value_candidates(self.root, 'colors.ui.heading.fg'))
        self.assertIn(reference, choices)
        self.assertFalse(any('.overrides.' in key for key in choices))
        data = json.loads(self.run_config('list', '--json').stdout)
        from config_view import listing
        from config_cli import Presentation
        for group in ('icon','colors'):
            stream = io.StringIO()
            ui = Presentation(stream, terminal=True)
            ui.color = ui.icons = False
            listing(ui, dict(data, categories=[group]))
            self.assertIn('tmux', stream.getvalue())

    def test_all_group_and_fzf_appearance_keep_their_owners(self):
        obj = lambda key: json.loads(self.run_config('get', key, '--json').stdout)['value']
        self.assertIsNone(obj('all.colors')['fg'])
        saved = self.run_config('set', 'all.colors', '{"fg":"cyan","bold":true}', '--json-value',
                                '--no-refresh', '--json')
        self.assertEqual(json.loads(saved.stdout)['items'][0]['key'], 'all.colors')
        self.assertEqual(obj('all.colors')['bold'], True)
        for key in ('all.colors.fg', 'colors.all.fg'):
            self.assertEqual(self.run_config('get', key, native=True).stdout.strip(), 'cyan')
        self.assertEqual(obj('all')['icon'], obj('all.icon'))
        self.run_config('unset', 'all.colors', '--no-refresh')
        self.assertIsNone(obj('all.colors')['fg'])
        original = obj('fzf.colors.fg')
        self.run_config('set', 'fzf.colors.icon.fg', 'red', '--no-refresh')
        self.assertEqual(obj('fzf.colors.fg'), original)
        native = obj('fzf.colors')
        self.assertEqual(native['fg'], original)
        self.assertEqual(native['icon']['fg'], 'red')
        self.assertEqual(obj('fzf')['colors']['fg'], original)
        self.assertEqual(obj('fzf.colors.icon')['fg'], 'red')


if __name__ == '__main__':
    unittest.main()
