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
        key = 'apps.codex.icon'
        native = self.root / 'config/tmux/codex-alerts.toml'
        native.parent.mkdir()
        shutil.copy2(fixtures.ROOT / 'config/tmux/codex-alerts.toml', native)
        original = native.read_bytes()
        self.run_config('set', 'icons.navigation.codex', '', '--no-refresh', native=True)
        self.run_config('set', 'apps.tmux.icons.codex', 'T', '--no-refresh')
        self.run_config('set', 'colors.icons.applications.codex.bold', 'false', '--no-refresh')
        self.assertEqual(self.run_config('get', key).stdout, '\n')
        self.assertEqual(self.run_config('get', 'icons.apps.tmux.applications.codex', native=True).stdout, 'T\n')
        self.assertEqual(self.run_config('get', 'apps.codex.identity.colors.bold', native=True).stdout, 'false\n')
        prefs = self.path.with_name('config.json')
        apps = json.loads(prefs.read_text())['apps']
        self.assertEqual(apps['codex'], {'icon': '', 'colors': {'bold': False}})
        self.assertEqual(apps['tmux']['icons']['codex'], 'T')
        self.assertEqual(self.run_config('get', 'apps.codex.identity.icon').stdout, '\n')
        self.assertEqual(self.run_config('path', key, '--profile', self.platform).stdout.strip(), str(prefs))
        self.assertEqual(self.run_config('path', 'apps.codex.identity', '--profile', self.platform).stdout.strip(), str(prefs))
        self.assertEqual(json.loads(self.run_config('explain', key, '--json').stdout)['key'], key)
        aggregate = json.loads(self.run_config('list', '--json').stdout)['config']
        self.assertEqual(aggregate['apps']['codex']['identity']['overrides']['tmux']['icon'], 'T')
        self.assertEqual(aggregate['apps']['tmux']['icons']['codex'], 'T')
        self.assertEqual(aggregate['icons']['applications']['codex'], '')
        self.assertEqual(aggregate['icons']['apps']['tmux']['applications']['codex'], 'T')
        self.assertIn('alerts', json.loads(self.run_config('get','apps.codex','--json').stdout)['value'])
        self.assertEqual(native.read_bytes(), original)
        branch = json.loads(self.run_config('get', 'apps.codex.identity.overrides', '--json').stdout)['value']
        self.assertEqual(branch['tmux']['icon'], 'T')
        self.assertEqual(json.loads(self.run_config('get', 'icons.applications', '--json').stdout)['value']['codex'], '')
        self.run_config('unset', key, '--no-refresh', native=True)
        self.assertNotEqual(self.run_config('get', 'icons.navigation.codex').stdout, '\n')

    def test_native_icon_maps_keep_their_owner(self):
        for key, value in [('icons.apps.nvim.applications.codex', 'nested'), ('icons.nvim["applications.codex"]', 'literal'),
                           ('apps.nvim.icons.identity', 'native'), ('icons.apps.nvim.navigation.codex', 'nav')]:
            self.run_config('set', key, value, '--no-refresh')
            self.assertEqual(self.run_config('get', key, native=True).stdout.strip(), value)
        obj = json.loads(self.run_config('get', 'apps.nvim.icons', '--json').stdout)['value']
        self.assertEqual(obj, {'applications': {'codex': 'nested'}, 'applications.codex': 'literal',
                               'identity': 'native', 'navigation': {'codex': 'nav'}})
        self.assertNotEqual(self.run_config('get', 'apps.codex.identity.icon').stdout.strip(), 'nested')

    def test_discovery_browser_and_color_choices(self):
        canonical = 'apps.cli.colors.icons.tmux.fg'
        catalog = keys(self.root, defaults=True)
        self.assertIn(canonical, catalog)
        self.assertFalse(any('applications' in key for key in catalog))
        self.assertFalse(any(key.split('.')[:1] == ['apps'] and key.split('.')[2:3] == ['identity'] for key in catalog))
        self.assertIn('apps.tmux.icon', dict(key_candidates(self.root, 'apps.tmux..')))
        self.assertEqual([value for value, _ in value_candidates(self.root, 'apps.tmux.colors.bold')],
                         ['true', 'false'])
        browser = Inventory(self.root, 'defaults', no_refresh=True)
        row = browser.find('colors.apps.cli.icons.applications.tmux.fg')
        self.assertEqual(row.key, canonical)
        self.assertEqual(Draft(browser, row).prepare('blue').proposed, 'blue')
        icon = browser.find('icons.applications.tmux')
        self.assertEqual(browser.app_row(icon, 'cli').key, 'apps.cli.icons.tmux')
        self.assertEqual(Draft(browser, icon).prepare('T').proposed, 'T')
        self.assertIn(icon.key, {row.key for row in tree_rows(browser, 'icons')})
        self.assertIn(canonical.rsplit('.',1)[0], {row.key for row in tree_rows(browser, 'colors')})
        tmux = {row.key for row in tree_rows(browser, 'apps.tmux.colors')}
        self.assertIn('apps.tmux.colors.fg', tmux)
        self.assertIn('apps.tmux.colors.battery.normal', tmux)

    def test_reference_and_selected_human_categories(self):
        reference = 'apps.tmux.colors.fg'
        self.run_config('set', reference, 'green', '--no-refresh')
        self.run_config('set', 'colors.ui.accent.fg', reference, '--no-refresh', native=True)
        self.assertEqual(self.run_config('get','colors.ui.accent.fg').stdout, reference + '\n')
        choices = dict(value_candidates(self.root, 'colors.ui.heading.fg'))
        self.assertIn(reference, choices)
        self.assertFalse(any('.overrides.' in key for key in choices))
        data = json.loads(self.run_config('list', '--json').stdout)
        from config_view import listing
        from config_cli import Presentation
        for group, key in [('icons', 'apps.tmux.icon'), ('colors', 'apps.tmux.colors')]:
            stream = io.StringIO()
            ui = Presentation(stream, terminal=True)
            ui.color = ui.icons = False
            listing(ui, dict(data, categories=[group]))
            self.assertIn(key, stream.getvalue())

    def test_all_group_and_fzf_appearance_keep_their_owners(self):
        obj = lambda key: json.loads(self.run_config('get', key, '--json').stdout)['value']
        self.assertIsNone(obj('apps.all.colors')['fg'])
        saved = self.run_config('set', 'apps.all.colors', '{"fg":"cyan","bold":true}', '--json-value',
                                '--no-refresh', '--json')
        self.assertEqual(json.loads(saved.stdout)['items'][0]['key'], 'apps.all.colors')
        self.assertEqual(obj('apps.all.colors')['bold'], True)
        for key in ('apps.all.colors.fg', 'all.colors.fg', 'colors.all.fg', 'colors.apps.all.fg',
                    'colors.icons.applications.all.fg', 'apps.all.identity.colors.fg'):
            self.assertEqual(self.run_config('get', key, native=True).stdout.strip(), 'cyan')
        self.assertEqual(obj('apps.all')['icon'], obj('apps.all.icon'))
        self.run_config('unset', 'apps.all.colors', '--no-refresh')
        self.assertIsNone(obj('apps.all.colors')['fg'])
        original = obj('apps.fzf.colors.fg')
        self.run_config('set', 'apps.fzf.colors.icon.fg', 'red', '--no-refresh')
        self.assertEqual(obj('apps.fzf.colors.fg'), original)
        native = obj('apps.fzf.colors')
        self.assertEqual(native['fg'], original)
        self.assertEqual(native['icon']['fg'], 'red')
        self.assertEqual(obj('apps.fzf')['colors']['fg'], original)
        self.assertEqual(obj('apps.fzf.colors.icon')['fg'], 'red')


if __name__ == '__main__':
    unittest.main()
