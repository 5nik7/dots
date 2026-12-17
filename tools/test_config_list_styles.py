#!/usr/bin/env python3
"""Effective style labels and swatches in isolated Config scopes."""
import json
import unittest

import test_config_alignment as fixtures
from config_fallbacks import Fallbacks
from config_list_styles import ListStyleResolver
from style_config import Styles


class ListStyles(unittest.TestCase):
    setUp = fixtures.Alignment.setUp

    def resolver(self, *, defaults=False):
        styles = Styles(self.root, defaults=defaults)
        return ListStyleResolver(styles, Fallbacks(styles, {}))

    def test_resource_labels_match_sample_attributed_to_the_same_file(self):
        root = self.home/'state/dots/current/theme'
        root.mkdir(parents=True)
        (root/'palette.json').write_text(json.dumps({'colors': {'accent': '#cba6f7'}}))
        (root/'ls_colors').write_text('*.gz=1;38;2;203;166;247:*.mp3=38;5;208')
        resolver = self.resolver()
        fields = dict(fg=None, bg=None, bold=None, italic=None)
        for app in (None, 'cli'):
            row = resolver.record('icons.files.archive', fields, {}, app=app)
            self.assertEqual(row.text, 'fg:accent,bold')
            self.assertEqual(row.annotation, '(.tar.gz)')
            self.assertIn('1;38;2;203;166;247', row.code)
            audio = resolver.record('icons.files.audio', fields, {}, app=app)
            self.assertEqual(audio.text, 'fg:ansi(208)')
            self.assertEqual(audio.annotation, '(.mp3)')
        default = self.resolver(defaults=True).record('icons.files.archive', fields, {})
        self.assertNotIn('accent', default.text)
        self.assertNotIn('38;2;203;166;247', default.code)

    def test_terminal_default_resource_and_cli_override_in_the_shared_row(self):
        root = self.home/'state/dots/current/theme'
        root.mkdir(parents=True)
        (root/'ls_colors').write_text('*.gz=1;38;5;211:*.mp3=0')
        self.path.with_name('config.json').write_text(json.dumps({
            'schema': 3, 'cli': {'colors': {'icons': {'files': {'archive': {'bold': False}}}}}}))
        resolver = self.resolver()
        archive = resolver.record('icons.files.archive', {'bold': None}, {})
        self.assertEqual((archive.text, archive.annotation), ('fg:ansi(211),bold:false', '(.tar.gz)'))
        audio = resolver.record('icons.files.audio', {'fg': None}, {})
        self.assertEqual((audio.text, audio.annotation), ('terminal default', '(.mp3)'))

    def test_consumer_roles_keep_effective_values_and_explicit_false(self):
        resolver = self.resolver()
        missing = dict(fg=None, bg=None, bold=None, dim=None)
        self.assertNotIn('null', resolver.record('progress.empty', missing, {}, app='cli').text)
        self.assertEqual(resolver.record('battery.low.icon', missing, {}, app='tmux').text, 'fg:yellow,bg:dark_background')
        self.assertEqual(resolver.record('daylight.sunset', missing, {}, app='wttr').text, 'fg:orange')
        self.assertEqual(resolver.record('unknown', {'fg': None, 'bold': False}, {}).text, 'bold:false')
        raw = {'arbitrary': 'preserved child'}
        row = resolver.record('unknown', missing, raw)
        self.assertEqual(row.children, raw)
        self.assertEqual(row.text, 'runtime style')

    def test_tmux_plan_markers_match_their_color_and_icon_previews(self):
        from config_view import icon_sample
        resolver = self.resolver()
        for state, code in (('plan', '0;1;35'), ('plan_idle', '0;35')):
            row = resolver.record('indicators.' + state, {}, {}, app='tmux')
            icon = icon_sample(resolver.styles, 'apps.tmux.status.' + state, 'I')
            self.assertEqual(row.code, code)
            self.assertEqual(icon.code, code)
            self.assertIn('colors.tmux.indicators.' + state + '.fg', icon.annotation)

    def test_tmux_idle_previews_select_the_current_window(self):
        from config_view import icon_sample
        root = self.home/'state/dots/current/theme'
        root.mkdir(parents=True)
        (root/'palette.json').write_text(json.dumps({'colors': {
            'dark_foreground':'#010203','light_foreground':'#040506'}}))
        resolver = self.resolver()
        for role in ('status.open','harness.codex','harness.claude','harness.pi'):
            sample = icon_sample(resolver.styles,'apps.tmux.'+role,'I')
            self.assertEqual(sample.code,'0;38;2;4;5;6')
            self.assertIn('colors.tmux.indicators.open.active.fg',sample.annotation)
            self.assertIn('current window',sample.annotation)
        active = resolver.record('indicators.open',{}, {}, app='tmux')
        self.assertEqual(active.code,'0;38;2;4;5;6')
        self.assertIn('current window',active.annotation)
        background = resolver.record('indicators.open.inactive',{}, {}, app='tmux')
        self.assertEqual(background.code,'0;38;2;1;2;3')

    def test_tmux_reads_color_literals_and_leaves_runtime_foreground_unspecified(self):
        theme = self.home/'state/dots/current/theme'
        theme.mkdir(parents=True)
        (theme/'tmux.conf').write_text('set -g @dots-termux-clock-bg "#123456"\n'
                                       'set -g @dots-termux-current-bg "#ffeecc"\n'
                                       'set -g @dots-termux-tab-current-fg colour211\n')
        resolver = self.resolver()
        clock = resolver.record('clock.text', {'fg': None, 'bg': None}, {}, app='tmux')
        self.assertIn('bg:#123456', clock.text)
        self.assertNotIn('fg:', clock.text)
        self.assertIn('daylight foreground', clock.annotation)
        tab = resolver.record('tabs.active.number', {'fg': None}, {}, app='tmux')
        self.assertIn('fg:ansi(211)', tab.text)
        self.assertIn('bg:#ffeecc', tab.text)
        self.assertIn('38;5;211', tab.code)
        inactive = self.resolver(defaults=True).record('tabs.active.number', {}, {}, app='tmux')
        self.assertNotIn('211', inactive.text + inactive.code)

    def test_help_tagline_uses_the_help_consumers_missing_accent_fallback(self):
        resolver = self.resolver()
        self.assertEqual(resolver.record('help.tagline', {'fg': 'accent'}, {}, app='cli').text, 'fg:foreground')

    def test_template_defaults_reset_and_absent_publication(self):
        root = self.home/'state/dots/current/theme'
        root.mkdir(parents=True)
        (root/'palette.json').write_text(json.dumps({'colors': {'accent': '#cba6f7', 'foreground': '#123456'}}))
        apps = {app: {'colors': {'ui.accent': {'fg': '#CBA6F7'}}} for app in ('fzf', 'gum', 'yazi', 'tmux')}
        (root/'preferences.json').write_text(json.dumps({'schema': 1, 'apps': apps}))
        resolver = self.resolver()
        for app in apps:
            values, context = resolver.template_fields(app, 'ui.accent', {})
            self.assertEqual(values, {'fg': '#CBA6F7'})
            self.assertEqual(context, 'published theme')
            reset, _ = resolver.template_fields(app, 'ui.accent', {'fg': 'reset'})
            self.assertEqual(reset, {'fg': 'default' if app == 'tmux' else 'foreground'})
            missing, _ = resolver.template_fields(app, 'ui.accent', {'fg': 'red'})
            self.assertEqual(missing, {'fg': 'foreground'})
        offline = self.resolver(defaults=True)
        self.assertEqual(offline.template_fields('gum', 'ui.accent', {}), ({}, 'theme token unset'))
        self.assertEqual(offline.template_fields('gum', 'ui.accent', {'fg': 'reset'}), ({'fg': 'foreground'}, ''))
        (root/'preferences.json').write_text('{"apps": []}')
        self.assertEqual(self.resolver().template_fields('fzf', 'ui.accent', {}), ({}, 'theme token unset'))

    def test_missing_sgr_color_never_restores_an_unrelated_configured_token(self):
        from unittest.mock import patch
        resolver = self.resolver()
        with patch.object(resolver.styles, 'sgr_color', return_value='0'):
            self.assertEqual(resolver.decoded('0', {'fg': 'accent'}).fields, {})

    def test_shared_roles_compare_actual_palette_color_and_keep_declared_name(self):
        root = self.home/'state/dots/current/theme'
        root.mkdir(parents=True)
        (root/'palette.json').write_text(json.dumps({'colors': {'accent': '#cba6f7', 'color5': '#cba6f7'}}))
        (self.path.parent/'config.json').write_text(json.dumps({
            'schema': 3, 'colors': {'ui': {'foreground': {'fg': 'accent'}}},
            'tmux': {'colors': {'ui': {'foreground': {'fg': '#CBA6F7'}}}}}))
        resolver = self.resolver()
        record = resolver.record('ui.foreground', {'fg': 'accent'}, {})
        self.assertEqual((record.text, record.annotation), ('fg:accent', ''))
        samples = [resolver.sample({'fg': 'color5'}, 'published theme'), resolver.sample({'fg': '#CBA6F7'})]
        common = resolver.shared_sample(samples, {})
        self.assertEqual((common.fields, common.context), ({'fg': '#cba6f7'}, ''))
        samples[1] = resolver.sample({'fg': 'accent', 'bold': True})
        common = resolver.shared_sample(samples, {'fg': 'accent'})
        self.assertEqual((common.fields, common.context), ({'fg': 'accent'}, 'varies by app'))

    def test_shared_runtime_uncertainty_is_independent_of_provenance(self):
        resolver = self.resolver()
        known = resolver.sample({'bold': True}, 'published theme')
        dynamic = resolver.sample({'bold': True}, 'daylight foreground', incomplete=True)
        common = resolver.shared_sample([known, dynamic], {})
        self.assertEqual((common.fields, common.context), ({'bold': True}, 'varies by app'))
        self.assertEqual(resolver.shared_sample([dynamic, dynamic], {}).context, 'daylight foreground')

    def test_shared_roles_preserve_app_specific_uncertainty(self):
        (self.path.parent/'config.json').write_text(json.dumps({'schema': 3, 'colors': {'ui': {'foreground': {'fg': 'accent'}}},
                                                              'tmux': {'colors': {'ui': {'foreground': {'fg': 'red'}}}}}))
        resolver = self.resolver()
        shared = resolver.record('ui.foreground', {'fg': 'accent'}, {})
        self.assertIn('varies by app', shared.text + shared.annotation)
        self.assertEqual(resolver.record('ui.foreground', {'fg': 'red'}, {}, app='tmux').text, 'fg:red')


if __name__ == '__main__':
    unittest.main()
