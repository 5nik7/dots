#!/usr/bin/env python3
"""Config's file and Git icon samples use the same terminal styles as the consumer."""
import io
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib/dots'))
import test_config_alignment as fixtures
from config_icon_samples import PublishedSamples, menu_icon_roles
from files.catalog import Presentation
from style_config import Styles
from terminal_style import display_sgr, overlay_sgr, parse_sgr


class Samples(unittest.TestCase):
    setUp = fixtures.Alignment.setUp

    def test_archive_audio_and_multi_suffix_rule(self):
        state = self.home / 'published'
        state.mkdir()
        (state / 'colors.json').write_text(json.dumps({'schema': 1, 'rules': {}, 'styles': {}}))
        (state / 'file-styles.tsv').write_text(
            'dots-file-styles\t1\n'
            'type\tfile\t35\t-\n'
            'suffix\t.gz\t1;38;2;249;226;175\tfold\n'
            'suffix\t.mp3\t0;38;2;245;194;231\tfold\n'
            'default_mime\taudio/*\t38;5;183\t-\n')
        styles = Styles(self.root, palette={})
        samples = PublishedSamples(styles, state)
        archive = samples.effective('files.archive')
        self.assertEqual(archive.fields, {'fg': '#f9e2af', 'bold': True})
        self.assertEqual((archive.context, archive.source), ('.tar.gz', 'Vivid suffix ".gz"'))
        self.assertIn('.tar.gz', archive.annotation)
        audio = samples.effective('files.audio')
        self.assertEqual(audio.fields, {'fg': '#f5c2e7'})
        self.assertEqual((audio.context, audio.source), ('.mp3', 'Vivid suffix ".mp3"'))
        self.assertEqual(display_sgr(audio.code), audio.fields)

    def test_published_sources_and_colors_use_one_generation(self):
        link = self.home / 'current'
        for key in ('first', 'second'):
            generation = self.home / key
            generation.mkdir()
            fg = '91' if key == 'first' else '92'
            (generation / 'file-styles.tsv').write_text(f'dots-file-styles\t1\nsuffix\t.mp3\t0;{fg}\tfold\n')
        try:
            link.symlink_to(self.home / 'first', target_is_directory=True)
        except OSError:
            self.skipTest('symlink unavailable in fixture')
        styles = Styles(self.root, palette={})
        sampled = PublishedSamples(styles, link)
        link.unlink()
        link.symlink_to(self.home / 'second', target_is_directory=True)
        self.assertEqual(sampled.effective('files.audio').fields, {'fg': 'color9'})
        self.assertEqual(PublishedSamples(styles, link).effective('files.audio').fields, {'fg': 'color10'})

    def test_independent_cli_fields_and_reset(self):
        state = self.home / 'published'
        state.mkdir()
        (state / 'file-styles.tsv').write_text(
            'dots-file-styles\t1\nextension\t.tar.gz\t1;2;38;5;151;48;5;19\tfold\n')
        self.path.with_name('colors.toml').write_text(
            '[icons.files.archive]\nfg = "blue"\nbold = false\n'
            '[apps.cli.icons.files.archive]\nbg = "reset"\n')
        styles = Styles(self.root, palette={})
        samples = PublishedSamples(styles, state)
        sample = samples.effective('files.archive')
        self.assertEqual(sample.fields, {'fg': 'blue', 'bg': 'reset', 'bold': False, 'dim': True})
        self.assertEqual(display_sgr(sample.code), {'fg': 'color4', 'bg': 'reset', 'bold': False, 'dim': True})
        self.assertIn('colors.icons.files.archive.fg', sample.annotation)
        self.assertIn('colors.cli.icons.files.archive.bg', sample.annotation)
        ui = Presentation(io.StringIO(), terminal=True)
        ui.icons = ui.color = True
        ui.resources = samples.resources
        glyph = styles.icon('files.archive', app='cli')
        with patch('style_config.current', return_value=styles):
            rendered = ui.resource('report.tar.gz', kind='file', mime='application/gzip')
        before, _ = rendered.split(glyph, 1)
        self.assertEqual(display_sgr(';'.join(re.findall(r'\x1b\[([0-9;]+)m', before))),
                         display_sgr(sample.code))

    def test_fallback_without_publication_and_legacy_ansi_table(self):
        styles = Styles(self.root, palette={})
        absent = PublishedSamples(styles, self.home / 'absent')
        raw, _ = absent.resources.match_style('.mp3', 'file', 'audio/mpeg')
        self.assertEqual(absent.effective('files.audio').fields, display_sgr(styles.code(raw)))
        self.assertEqual(absent.effective('files.audio').annotation, '')
        self.assertIsNone(absent.effective('some.other.glyph'))
        legacy = self.home / 'legacy'
        legacy.mkdir()
        (legacy / 'ls_colors').write_text('*.mp3=0;38;5;215;48;5;11')
        audio = PublishedSamples(styles, legacy).effective('files.audio')
        self.assertEqual(audio.fields, {'fg': 'ansi(215)', 'bg': 'color11'})
        self.assertIn('LS_COLORS suffix ".mp3"', audio.source)
        primed = Styles(self.root, palette={'colors': {'accent': '#123456'}})
        self.assertIn('38;2;18;52;86', primed.code(raw))
        with patch('resources.read_data', side_effect=AssertionError('read active theme')):
            inactive = PublishedSamples(primed, legacy, active=False)
            self.assertEqual(inactive.effective('files.audio').fields, absent.effective('files.audio').fields)
            self.assertEqual(inactive.effective('git.branch').source, 'Git branch fallback')

    def test_git_identity_status_and_gitmux(self):
        state = self.home / 'published'
        state.mkdir()
        (state / 'git-styles.tsv').write_text(
            'dots-git-styles\t1\nrepo\t1;38;5;151\nbranch\t0;38;5;9\nstaged\t0;38;5;13\n')
        (state / 'colors.json').write_text(json.dumps({
            'schema': 1, 'rules': {'git': {'repo': {'fg': 'accent'}, 'modified': {'fg': 'warning'}}},
            'styles': {'git': {'modified': {'fg': '#112233', 'bg': '#ffffff'}}}}))
        s = PublishedSamples(Styles(self.root, palette={}), state)
        self.assertEqual(s.effective('hosts.github').fields, {'fg': 'ansi(151)', 'bold': True})
        self.assertEqual(s.effective('git.branch').fields, {'fg': 'color9'})
        self.assertEqual(s.effective('git.status.selected').fields, {'fg': 'color13'})
        modified = s.effective('git.modified')
        self.assertEqual(modified.fields, {'fg': '#112233', 'bold': True})
        self.assertEqual(modified.context, 'Gitmux')
        self.assertIn('git.modified.fg', modified.annotation)
        self.assertNotIn('.bg', modified.annotation)
        self.assertEqual(menu_icon_roles()['dots:config'], 'files.configuration')
        self.assertNotIn('session-actions:rename', menu_icon_roles())
        # The Git heading uses its existing generic glyph rendering. In a
        # sparse SGR with a foreground, false alone emits no bold-off token.
        self.path.with_name('colors.toml').write_text('[icons.hosts.github]\nfg = "blue"\nbold = false\n')
        styles = Styles(self.root, palette={})
        samples = PublishedSamples(styles, state)
        host = samples.effective('hosts.github')
        self.assertEqual(host.fields, {'fg': 'blue', 'bold': True})
        ui = Presentation(io.StringIO(), terminal=True)
        ui.icons = ui.color = True
        glyph = styles.icon('hosts.github', app='cli')
        row = ui.paint(glyph + ' repo', samples.resources.git_style('repo'), preferences=styles)
        before, _ = row.split(glyph, 1)
        self.assertEqual(display_sgr(';'.join(re.findall(r'\x1b\[([0-9;]+)m', before))),
                         display_sgr(host.code))

    def test_gitmux_without_color_metadata_uses_its_literal_option(self):
        (self.root / 'config/tmux').mkdir()
        (self.root / 'config/tmux/tmux.conf').write_text('set -g @dots-gitmux-modified brightyellow\n')
        published = self.home / 'published'
        published.mkdir()
        (published / 'tmux.conf').write_text('set -g @dots-gitmux-modified "colour208"\n')
        styles = Styles(self.root, palette={})
        active = PublishedSamples(styles, published).effective('git.modified')
        self.assertEqual(active.fields, {'fg': 'ansi(208)', 'bold': True})
        self.assertIn('@dots-gitmux-modified', active.source)
        inactive = PublishedSamples(styles, published, active=False).effective('git.modified')
        self.assertEqual(inactive.fields, {'fg': 'color11', 'bold': True})

    def test_numeric_decoder_and_coupled_intensities(self):
        self.assertEqual(parse_sgr('96;107;3'), {'fg': 14, 'bg': 15, 'italic': True})
        self.assertEqual(display_sgr('90;48;2;31;32;33;38;5;225;22;2'),
                         {'fg': 'ansi(225)', 'bg': '#1f2021', 'bold': False, 'dim': True})
        self.assertEqual(display_sgr('53;58;2;31;32;0;90'), {'fg': 'color8'})
        self.assertEqual(display_sgr('38;2;33'), {})
        with self.assertRaises(ValueError):
            parse_sgr('53')
        styles = Styles(self.root, palette={})
        base = '1;2;4;38;5;122;48;5;11'
        result = overlay_sgr(base, {'dim': False, 'underline': False}, styles)
        self.assertEqual(display_sgr(result), {'bold': True, 'dim': False, 'underline': False,
                                               'fg': 'ansi(122)', 'bg': 'color11'})


if __name__ == '__main__':
    unittest.main()
