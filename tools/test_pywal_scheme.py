#!/usr/bin/env python3
"""The Dots Pywal scheme, its template sources and palette import paths."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_profile_theme_links as publication
import test_themes as fixture

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib/dots/themes'))
from palette_native import Themes
from pywal_scheme import cache_directory, read_scheme, scheme_colors


def wal_fixture():
    # Match the Bash colors.sh fixture used by fixture.Themes.wal_export().
    return {
        'special': {'background': '#102030', 'foreground': '#eeeeee', 'cursor': '#abcdef'},
        'colors': {f'color{i}': f'#{i+32:02x}{i+48:02x}{i+64:02x}' for i in range(16)}
    }


class SchemeValidation(unittest.TestCase):
    def test_wal_home_and_relative_cache_precedence(self):
        with tempfile.TemporaryDirectory() as directory:
            fallback = Path(directory).resolve()
            home, profile = fallback / 'wal home', fallback / 'windows profile'
            env = {'HOME': str(home), 'USERPROFILE': str(profile)}
            self.assertEqual(cache_directory(env, fallback), home / '.cache/wal')
            self.assertEqual(cache_directory({'USERPROFILE': str(profile)}, fallback), profile / '.cache/wal')
            self.assertEqual(cache_directory(env | {'XDG_CACHE_HOME': 'cache'}, fallback), home / 'cache/wal')
            self.assertEqual(cache_directory(env | {'XDG_CACHE_HOME': 'cache', 'PYWAL_CACHE_DIR': 'custom'},
                                            fallback), home / 'custom')
            self.assertEqual(cache_directory(env | {'PYWAL_CACHE_DIR': str(profile / 'wal')}, fallback),
                             profile / 'wal')

    def test_invalid_inputs_and_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / 'pywal.json'
            scheme = wal_fixture()
            for fields in ({'color': ['#ffffff']}, {'alpha': 'transparent'}, {'wallpaper': []}):
                with self.subTest(fields=fields), self.assertRaises(ValueError):
                    path.write_text(json.dumps(scheme | fields), encoding='utf-8')
                    read_scheme(path)
            for raw in (b'[', b'\xff', b' ' * 65537,
                        json.dumps(scheme).replace('"cursor":', '"cursor":"#000000","cursor":').encode()):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    read_scheme(path)
            for key in ('background', 'color15'):
                invalid = wal_fixture()
                del invalid['special' if key == 'background' else 'colors'][key]
                with self.assertRaises(ValueError):
                    scheme_colors(invalid)
            path.unlink()
            destination = path.with_name('target')
            destination.write_text(json.dumps(scheme), encoding='utf-8')
            try:
                path.symlink_to(destination)
            except OSError:
                self.skipTest('file symlinks unavailable')
            with self.assertRaises(ValueError):
                read_scheme(path)


class PywalScheme(unittest.TestCase):
    setUp = fixture.Themes.setUp
    run_command = publication.ProfileThemeLinks.run_command
    dots = fixture.Themes.dots
    engine = fixture.Themes.engine
    shell = fixture.Themes.shell
    generation = fixture.Themes.generation
    wal_export = fixture.Themes.wal_export

    def bash_render(self, identity, dest):
        dest.mkdir()
        self.env.update(RENDER_THEME=identity, RENDER_OUTPUT=str(dest))
        self.engine('dt_load "$RENDER_THEME" && dt_render "$RENDER_OUTPUT"')
        return read_scheme(dest / 'pywal.json')

    def native_render(self, identity, dest):
        dest.mkdir()
        with patch.dict(os.environ, self.env, clear=True):
            Themes().render(identity, dest)
        return read_scheme(dest / 'pywal.json')

    def use_nord_catalog(self):
        # Publication also rebuilds command wrappers. These cases need one theme.
        catalog = self.root / 'fixture themes'
        nord = catalog / 'nord'
        nord.mkdir(parents=True)
        for name in ('colors.toml', 'theme.toml'):
            shutil.copy2(self.repo / 'themes/nord' / name, nord / name)
        self.env['DOTHEMES'] = str(catalog)
        # sync -f flushes the entire host filesystem. These cases check file
        # contents and generation selection; crash durability has its own suite.
        sync = self.tools / 'sync'
        sync.unlink(missing_ok=True)
        sync.write_text('#!' + fixture.BASH + '\nexit 0\n')
        sync.chmod(0o700)
        return nord

    def test_all_palettes_match_their_resolved_colors_on_both_renderers(self):
        self.wal_export().with_name('colors.json').write_text(json.dumps(wal_fixture()))
        for identity in self.dots('theme', 'list').stdout.splitlines():
            with self.subTest(theme=identity):
                out = self.root / identity
                scheme = self.bash_render(identity, out)
                colors = json.loads((out / 'colors.json').read_text())['colors']
                self.assertEqual(set(scheme), {'colors', 'special'})
                self.assertEqual(scheme['special'], {key: colors[key] for key in ('background', 'foreground', 'cursor')})
                self.assertEqual(scheme['colors'], {f'color{i}': colors[f'color{i}'] for i in range(16)})
                self.assertEqual(self.native_render(identity, self.root / ('native-' + identity)), scheme)

    def test_overrides_fingerprints_and_publication_failure(self):
        nord = self.use_nord_catalog()
        personal = self.home / 'config/dots/themed/pywal.json.tpl'
        personal.parent.mkdir(parents=True)
        scheme = wal_fixture()
        scheme.update(wallpaper='None', alpha='75', checksum='None')
        personal.write_text(json.dumps(scheme, indent=2))
        self.dots('theme', 'set', 'nord')
        self.assertEqual(read_scheme(self.generation() / 'pywal.json'), scheme)
        self.assertEqual(self.native_render('nord', self.root / 'native-personal'), scheme)

        override = nord / 'pywal.json'
        scheme['special']['cursor'] = '#010203'
        override.write_text(json.dumps(scheme))
        self.dots('theme', 'refresh')
        before = self.generation()
        self.assertEqual(read_scheme(before / 'pywal.json'), scheme)
        self.assertEqual(self.native_render('nord', self.root / 'native-bundled'), scheme)
        inspected = json.loads(self.dots('theme', 'files', 'info', 'pywal.json', '--json').stdout)
        artifact, = inspected['artifacts']
        self.assertEqual(artifact['source']['kind'], 'bundled-override')
        self.assertIn('pywal', [row['app'] for row in artifact['consumers']])

        scheme['special']['cursor'] = 'blue'
        override.write_text(json.dumps(scheme))
        self.assertIn('pywal.json', self.dots('theme', 'refresh', code=1).stderr)
        self.assertEqual(self.generation(), before)
        with self.assertRaisesRegex(ValueError, 'cursor'):
            self.native_render('nord', self.root / 'native-invalid')
        override.unlink()
        personal.write_text('{ "missing": "sections" }')
        self.dots('theme', 'refresh', code=1)
        self.assertEqual(self.generation(), before)

    def test_installed_theme_contributes_colors_only(self):
        installed = self.home / 'config/dots/themes/fixture'
        installed.mkdir(parents=True)
        (installed / 'colors.toml').write_text('background = "#112233"\nforeground = "#eeeeee"\n')
        (installed / 'pywal.json').write_text('invalid theme-provided application file')
        bash = self.bash_render('fixture', self.root / 'bash-fixture')
        self.assertEqual(bash['special']['background'], '#112233')
        self.assertEqual(self.native_render('fixture', self.root / 'native-fixture'), bash)

    def test_older_custom_template_root_uses_shipped_pywal_fallback(self):
        self.use_nord_catalog()
        shipped = self.repo / 'default/themed'
        custom = self.root / 'custom templates'
        shutil.copytree(shipped, custom)
        (custom / 'pywal.json.tpl').unlink()
        (custom / 'rainmeter.inc.tpl').unlink()
        self.env['DOTS_THEME_TEMPLATES'] = str(custom)
        self.dots('theme', 'set', 'nord')
        initial = self.generation()
        expected = read_scheme(initial / 'pywal.json')
        self.assertFalse((initial / 'rainmeter.inc').exists())
        self.assertEqual(self.native_render('nord', self.root / 'native-fallback'), expected)
        info = json.loads(self.dots('theme', 'files', 'info', 'pywal.json', '--json').stdout)
        self.assertEqual(Path(info['artifacts'][0]['source']['path']), shipped / 'pywal.json.tpl')
        (initial / 'pywal.json').unlink()
        self.dots('theme', 'refresh')
        repaired = self.generation()
        self.assertEqual(read_scheme(repaired / 'pywal.json'), expected)

        replacement = wal_fixture()
        (shipped / 'pywal.json.tpl').write_text(json.dumps(replacement, indent=2))
        self.dots('theme', 'refresh')
        self.assertNotEqual(self.generation(), repaired)
        self.assertEqual(read_scheme(self.generation() / 'pywal.json'), replacement)
        replacement['special']['cursor'] = '#445566'
        (custom / 'pywal.json.tpl').write_text(json.dumps(replacement, indent=2))
        self.assertEqual(self.bash_render('nord', self.root / 'bash-custom'), replacement)
        self.assertEqual(self.native_render('nord', self.root / 'native-custom'), replacement)

    def test_native_import_and_fingerprint_use_configured_wal_cache(self):
        directory = self.root / 'wal cache ü'
        directory.mkdir()
        self.env['PYWAL_CACHE_DIR'] = str(directory)
        scheme = wal_fixture()
        export = directory / 'colors.json'
        export.write_text(json.dumps(scheme))
        with patch.dict(os.environ, self.env, clear=True):
            themes = Themes()
            before = themes.fingerprint('pywal16-current')
            self.assertEqual(themes.load('pywal16-current')['colors']['cursor'], '#abcdef')
            scheme['special']['cursor'] = '#123456'
            export.write_text(json.dumps(scheme))
            self.assertNotEqual(themes.fingerprint('pywal16-current'), before)
            self.assertEqual(themes.load('pywal16-current')['colors']['cursor'], '#123456')

    def test_bash_import_uses_home_relative_wal_cache_and_cwd_relative_explicit_file(self):
        export = self.wal_export()
        cache = self.home / 'my wal cache'
        cache.mkdir()
        export.rename(cache / 'colors.sh')
        self.env['PYWAL_CACHE_DIR'] = cache.name
        self.engine('cd "$DOTS" && dt_load pywal16-current && [[ ${DT_PYWAL_FILE} == "$HOME/my wal cache/colors.sh" ]]')
        (self.repo / 'explicit.sh').write_bytes((cache / 'colors.sh').read_bytes())
        self.env['DOTS_PYWAL_FILE'] = 'explicit.sh'
        self.engine('cd "$DOTS" && dt_load pywal16-current && [[ $DT_PYWAL_FILE == explicit.sh ]]')


if __name__ == '__main__':
    unittest.main()
