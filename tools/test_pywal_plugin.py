#!/usr/bin/env python3
"""Exercise the Pywal plugin through Dots publication in disposable homes."""
import json
from pathlib import Path
import shutil
import sys
import unittest

import test_profile_theme_links as publication
import test_themes as fixture


RECORD_WAL = """\
import json, os, sys
from pathlib import Path

home = Path(os.environ['HOME'])
with (home / 'wal-calls.jsonl').open('a', encoding='utf-8') as log:
    print(json.dumps(sys.argv[1:]), file=log)
print('raw-wal-stdout')
print('raw-wal-stderr', file=sys.stderr)
sys.exit(9 if (home / 'wal-fail').exists() else 0)
"""


class PywalPlugin(unittest.TestCase):
    run_command = publication.ProfileThemeLinks.run_command
    dots = fixture.Themes.dots
    generation = fixture.Themes.generation

    def setUp(self):
        fixture.Themes.setUp(self)
        self.log = self.home / 'wal-calls.jsonl'
        self.wal = self.tools / 'wal'
        self.cache = self.home / 'wal cache ü'
        self.env['PYWAL_CACHE_DIR'] = str(self.cache)
        self.env['XDG_STATE_HOME'] = str(self.home / 'state ü')
        self.state = Path(self.env['XDG_STATE_HOME']) / 'dots/themes'
        # The publisher's sync -f flushes the entire host filesystem. These
        # tests exercise post-commit plugins and leave durability to its suite.
        sync = self.repo / 'bin/sync'
        sync.write_text('#!' + fixture.BASH + '\nexit 0\n')
        sync.chmod(0o700)

    def install_wal(self, script=RECORD_WAL):
        self.wal.write_text('#!' + sys.executable + '\n' + script, encoding='utf-8')
        self.wal.chmod(0o700)

    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def assert_call(self, args):
        self.assertIn('-f', args)
        index = args.index('-f')
        source = Path(args[index + 1])
        self.assertTrue(source.is_absolute())
        self.assertEqual(source.resolve(strict=True), self.generation() / 'pywal.json')
        self.assertCountEqual(args[:index] + args[index + 2:], ['-n', '-q', '-s', '-t', '-e'])

    def assert_quiet(self, result):
        for token in ('raw-wal-stdout', 'raw-wal-stderr'):
            self.assertNotIn(token, result.stdout + result.stderr)

    def plugins(self, *args, code=0):
        return self.dots('theme', 'plugins', *args, code=code)

    def test_bundled_profiles_select_the_discovered_plugin(self):
        rows = json.loads(self.plugins('list', '--json').stdout)['plugins']
        row = next(row for row in rows if row['name'] == 'pywal')
        self.assertEqual(row['origin'], 'bundled')
        self.assertFalse(row['enabled'])  # This checkout fixture has no profiles.
        for profile in ('termux', 'wsl', 'windows'):
            selection = fixture.REPO / 'profiles' / profile / 'theme-plugins.json'
            self.assertEqual(json.loads(selection.read_text())['enabled']['pywal'],
                             'bundled/' + row['file'], profile)
        linux = self.repo / 'profiles/linux'
        linux.mkdir(parents=True)
        (linux / 'profile.json').write_text('{"schema":1,"id":"linux"}')
        shutil.copy2(fixture.REPO / 'profiles/linux/theme-plugins.default.json', linux)

        def pywal_selected():
            rows = json.loads(self.plugins('list', '--json').stdout)['plugins']
            return next(row['enabled'] for row in rows if row['name'] == 'pywal')

        self.assertTrue(pywal_selected())
        legacy = Path(self.env['XDG_CONFIG_HOME']) / 'dots/theme-plugins.json'
        legacy.parent.mkdir(parents=True)
        legacy.write_text('{"schema":1,"enabled":{}}')
        self.assertFalse(pywal_selected())
        self.plugins('enable', 'pywal')
        self.assertTrue(pywal_selected())
        self.assertEqual(json.loads(legacy.read_text())['enabled'], {})

    def test_current_theme_lifecycle_and_explicit_refresh(self):
        self.install_wal()
        self.dots('theme', 'set', 'nord')
        generation = self.generation()
        self.plugins('enable', 'pywal')
        self.plugins('doctor', 'pywal', '--json')
        self.dots('theme', 'refresh', '--commands-only')
        self.dots('theme', 'set', 'catppuccin-latte', '--dry-run')
        self.assertEqual(self.calls(), [])
        self.assert_quiet(self.dots('theme', 'refresh'))
        self.assertEqual(self.generation(), generation)
        self.assertEqual(len(self.calls()), 1)
        self.assert_call(self.calls()[0])
        self.dots('theme', 'set', 'nord')
        self.assertEqual(len(self.calls()), 1)
        self.assert_quiet(self.dots('theme', 'set', 'catppuccin-latte'))
        self.assertNotEqual(self.generation(), generation)
        self.assertEqual(len(self.calls()), 2)
        self.assert_call(self.calls()[-1])
        self.plugins('disable', 'pywal')
        self.dots('theme', 'refresh')
        self.assertEqual(len(self.calls()), 2)

    def test_missing_failure_and_retry_against_the_committed_generation(self):
        self.plugins('enable', 'pywal')
        self.dots('theme', 'set', 'nord')
        row = json.loads(self.plugins('run', 'pywal', '--json').stdout)['plugins'][0]
        self.assertEqual(row['status'], 'skipped')
        self.assertIn('wal', row['detail'])
        self.assertFalse(self.cache.exists())
        self.install_wal()
        fail = self.home / 'wal-fail'
        fail.touch()
        result = self.dots('theme', 'set', 'catppuccin-latte')
        self.assert_quiet(result)
        self.assertIn('remains published', result.stderr.lower())
        generation = self.generation()
        self.assertEqual((generation / 'id').read_text().strip(), 'catppuccin-latte')
        result = self.plugins('run', 'pywal', '--json', code=1)
        self.assert_quiet(result)
        self.assertEqual(json.loads(result.stdout)['plugins'][0]['status'], 'failure')
        self.assertIn('wal exited with status 9', result.stderr)
        fail.unlink()
        result = self.plugins('run', 'pywal', '--json')
        self.assert_quiet(result)
        self.assertEqual(json.loads(result.stdout)['plugins'][0]['status'], 'success')
        self.assertEqual(self.generation(), generation)
        self.assertEqual(len(self.calls()), 3)
        for args in self.calls():
            self.assert_call(args)

    def test_pywal_import_does_not_write_back_on_set_refresh_or_manual_run(self):
        self.install_wal()
        self.plugins('enable', 'pywal')
        source = fixture.Themes.wal_export(self)
        self.env['DOTS_PYWAL_FILE'] = str(source)
        before = source.read_bytes()
        self.dots('theme', 'set', 'pywal16-current')
        self.assertTrue((self.generation() / 'pywal.json').is_file())
        self.dots('theme', 'refresh')
        result = self.plugins('run', 'pywal', '--json')
        self.assertEqual(json.loads(result.stdout)['plugins'][0]['status'], 'skipped')
        self.assertEqual(source.read_bytes(), before)
        self.assertEqual(self.calls(), [])

    def test_native_dispatcher_runs_pywal_on_set_and_refresh(self):
        self.install_wal()
        self.plugins('enable', 'pywal')
        cli = [sys.executable, '-B', str(self.repo / 'lib/dots/cli.py'), 'theme']
        self.assert_quiet(self.run_command([*cli, 'set', 'nord']))
        generation = self.generation()
        self.run_command([*cli, 'set', 'nord'])
        self.assertEqual(len(self.calls()), 1)
        self.assert_quiet(self.run_command([*cli, 'refresh']))
        self.assertEqual(self.generation(), generation)
        self.assertEqual(len(self.calls()), 2)
        for args in self.calls():
            self.assert_call(args)

    @unittest.skipUnless(shutil.which('wal'), 'optional wal executable unavailable')
    def test_installed_wal_renders_builtin_and_repository_templates(self):
        # Enforce isolation even if a future regression removes protective flags.
        # The fixture PATH also excludes Wal's optional external image helpers.
        wal = shutil.which('wal')
        self.install_wal(
            "import os, sys\n"
            "args = sys.argv[1:]\n"
            "if len(args) != 7 or args[-2] != '-f' or set(args[:-2]) != {'-n', '-q', '-s', '-t', '-e'}:\n"
            "    sys.exit(99)\n"
            f"os.execv({wal!r}, [{wal!r}, *sys.argv[1:]])\n"
        )
        templates = Path(self.env['XDG_CONFIG_HOME']) / 'wal/templates'
        shutil.copytree(fixture.REPO / 'config/wal/templates', templates)
        self.plugins('enable', 'pywal')
        self.dots('theme', 'set', 'catppuccin-latte')
        palette = json.loads((self.generation() / 'pywal.json').read_text())
        exported = json.loads((self.cache / 'colors.json').read_text())
        for key in ('special', 'colors'):
            self.assertEqual(exported[key], palette[key])
        for source in templates.iterdir():
            self.assertTrue((self.cache / source.name).is_file(), source.name)
        color = bytes.fromhex(palette['special']['background'].lstrip('#'))
        self.assertEqual((self.cache / 'color0-rgb').read_text().strip(),
                         ','.join(str(channel) for channel in color))
        self.assertTrue((self.cache / 'colors.sh').is_file())
        self.assertFalse((self.home / 'cache/wal').exists())

        generation = self.generation()
        (templates / 'color0-rgb').write_text('foreground={foreground}\n')
        self.dots('theme', 'refresh')
        self.assertEqual(self.generation(), generation)
        self.assertEqual((self.cache / 'color0-rgb').read_text(),
                         'foreground=' + palette['special']['foreground'] + '\n')

        def check(status, code=0):
            result = self.dots('theme', 'files', 'check', '--app', 'pywal', '--consumers', '--json', code=code)
            doc = json.loads(result.stdout)
            artifact, = doc['artifacts']
            self.assertEqual(artifact['id'], 'pywal.json')
            consumer = next(row for row in artifact['consumers'] if row['app'] == 'pywal')
            self.assertEqual(consumer['verification']['status'], status)
            self.assertEqual(consumer['verification']['automation'], 'enabled')

        exported_path = self.cache / 'colors.json'
        check('matches')
        exported['colors']['color1'] = '#123456'
        exported_path.write_text(json.dumps(exported))
        check('different', code=1)
        exported_path.unlink()
        check('not-configured')
        self.assertFalse(exported_path.exists())


if __name__ == '__main__':
    unittest.main()
