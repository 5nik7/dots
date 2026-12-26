#!/usr/bin/env python3
"""Source order, portable exports, terminal styling and profile controls."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_themes as fixtures
import test_style_config as preferences

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib/dots/themes'))
from color_formats import FORMATS, formats, metric
from palette_native import Themes
from palette_views import rows, SHARED


class Reports(unittest.TestCase):
    setUp = fixtures.Themes.setUp
    run_command = fixtures.Themes.run_command
    dots = fixtures.Themes.dots
    shell = fixtures.Themes.shell

    def native(self, *args, env=None):
        return self.run_command([sys.executable, '-B', str(self.lib/'theme_cli.py'), *args], env=env)

    def test_native_table_stops_at_frame_in_tall_and_narrow_previews(self):
        args = ('show', 'catppuccin-latte', '--native')
        env = dict(self.env, DOTS_COLOR='always', DOTS_ICONS='never',
                   FZF_PREVIEW_COLUMNS='80', FZF_PREVIEW_LINES='100')
        table = self.dots('theme', *args, env=env).stdout
        self.assertEqual(table, self.native(*args, env=env).stdout)
        plain = re.sub(r'\x1b\[[0-9;:]*m', '', table).splitlines()
        self.assertEqual(len(plain), 26 + 6)
        self.assertIn('Catppuccin Latte', plain[1])
        self.assertTrue(table.endswith('┘\x1b[0m\n'))
        self.assertEqual({len(line) for line in plain}, {len(plain[0])})

        env.update(DOTS_COLOR='never', FZF_PREVIEW_COLUMNS='14')
        narrow = self.native(*args, env=env).stdout.splitlines()
        self.assertEqual(narrow[:4], ['┌────────────┐', '│Catppuccin L│',
                                     '│atte        │', '├──────┬─────┤'])
        self.assertEqual({len(line) for line in narrow}, {14})
        self.assertTrue(narrow[-1].endswith('┘'))

    def test_vectors(self):
        self.assertEqual(FORMATS, 'hex fg bg 24 8 rgb r g b hsl hsv cmyk lch lab'.split())
        self.assertEqual(formats('#89b4fa'), {
            'hex':'#89b4fa', 'fg':'\x1b[38;2;137;180;250m', 'bg':'\x1b[48;2;137;180;250m',
            '24':r'\e[38;2;137;180;250m', '8':r'\e[38;5;153m', 'r':'137', 'g':'180', 'b':'250',
            'rgb':'rgb(137, 180, 250)', 'hsl':'hsl(217.17, 91.87%, 75.88%)',
            'hsv':'hsv(217.17, 45.2%, 98.04%)', 'cmyk':'cmyk(45.2%, 28%, 0%, 1.96%)',
            'lab':'lab(72.8, 3.7, -39.19)', 'lch':'lch(72.8, 39.36, 275.4)'})
        for color, expected in [('#000000','0'),('#ffffff','100'),('#808080','53.59')]:
            self.assertEqual(metric(color,'lab'), f'lab({expected}, 0, 0)')
            self.assertEqual(metric(color,'lch'), f'lch({expected}, 0, 0)')
        self.assertEqual(metric('#ff0000','lab'), 'lab(53.24, 80.09, 67.2)')
        self.assertEqual(metric('#ff0000','lch'), 'lch(53.24, 104.55, 40)')
        self.assertEqual(metric('#000000','cmyk'), 'cmyk(0%, 0%, 0%, 100%)')
        for old in ('name','brightness','luminance','esc','ansi-24bit','rgb-r'):
            with self.assertRaises(ValueError): metric('#ffffff',old)

    def test_all_sources_and_custom_order(self):
        with patch.dict(os.environ, self.env, clear=True):
            reader = Themes(checkout=self.repo)
            for theme in reader.ids():
                if theme == 'pywal16-current': continue
                p, directory = reader.load(theme), reader.directory(theme)
                data = list(rows(p, directory))
                self.assertEqual([k for _, k, _ in data[:48]], SHARED)
                if theme in ('catppuccin-mocha', 'nord', 'lumon'):
                    self.assertEqual(len(data), {'catppuccin-mocha':74, 'nord':48, 'lumon':50}[theme])
                if (directory/'palette.toml').exists():
                    self.assertEqual([(k,v) for source,k,v in data if source=='native'],list(p['palette'].items()))
        directory = self.repo/'themes/nord'
        with (directory/'colors.toml').open('a') as stream:
            stream.write('\nz_extra = "#112233"\na_extra = "#445566"\n')
        result = json.loads(self.dots('theme','nord','--array').stdout)
        self.assertEqual([r['name'] for r in result[48:]], ['z_extra','a_extra'])
        self.assertEqual(result, json.loads(self.native('nord','--array').stdout))

    def test_shortcut_formats_and_order(self):
        for args in [('catppuccin','--all','--array','-F','fg'),
                     ('tokyonight','night','cyan','--array'),('tokyonight','night','bg'),
                     ('catppuccin','mocha','blue','bg'), ('catppuccin','mocha','--array','-F','24')]:
            value = self.dots('theme', *args).stdout
            self.assertEqual(value,self.native(*args).stdout)
            if '--array' in args:
                self.assertNotIn('\x1b',value)
                data = json.loads(value)
                if '--all' in args:
                    self.assertEqual(len(data),4*74)
                    self.assertEqual([r['theme'] for r in data[::74]],
                        ['catppuccin-'+f for f in ('frappe','latte','macchiato','mocha')])
                    self.assertEqual(data[-74+16],dict(theme='catppuccin-mocha', source='shared',
                        name='blue',format='fg',value='\x1b[38;2;137;180;250m'))
                elif 'cyan' in args:
                    self.assertEqual([(r['source'],r['value']) for r in data],
                        [('shared','#449dab'),('native','#7dcfff')])
                else:
                    self.assertEqual(data[16]['value'],r'\e[38;2;137;180;250m')
            elif 'blue' in args: self.assertEqual(value,'\x1b[48;2;137;180;250m\n')
            else: self.assertEqual(value, '#1a1b26\n')
        self.assertEqual(self.dots('theme','tokyonight','night','cyan').stdout,'#7dcfff\n')
        self.assertEqual(self.dots('theme','color','cyan','--theme','tokyonight-night').stdout,'#449dab\n')

    def test_assignments_and_refusals(self):
        for args, var, expected in [(('tokyonight','night','cyan'),'cyan','#7dcfff'),
                                    (('catppuccin','--all','blue','bg'),'mocha_blue','\x1b[48;2;137;180;250m'),
                                    (('catppuccin','mocha','blue','24'),'blue',r'\e[38;2;137;180;250m')]:
            payload = self.dots('theme',*args,'--raw').stdout
            self.assertEqual(len(payload.splitlines()),4 if '--all' in args else 1)
            for shell in filter(None,(fixtures.BASH, fixtures.ZSH)):
                self.assertEqual(self.shell(payload+'printf %s "$'+var+'"',shell).stdout, expected)
        for args in [('--raw','--array'),('--styles','--syntax'),('--native','--styles'),
                     ('--color','rgb','--array'),('blue','esc'),('--array','-F','brightness')]:
            result = self.dots('theme','catppuccin','mocha',*args,code=None)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(result.stdout,'')
        for name in ('one','two'):
            directory = self.repo/'themes'/name
            directory.mkdir()
            (directory/'theme.toml').write_text(f'family = "testbatch"\nflavor = "{name}"\n')
            (directory/'palette.toml').write_text('blue = "#123456"\n' + (
                'foreground = "#ffffff"\nbackground = "#000000"\n' if name=='one' else 'path = "#123456"\n'))
        for args in [('--array',),('--native','--raw')]:
            self.assertEqual(self.dots('theme','testbatch','--all',*args,code=1).stdout,'')
        self.assertFalse(self.state.exists())

    def test_powershell_assignments(self):
        pwsh = shutil.which('pwsh')
        if not pwsh: self.skipTest('PowerShell unavailable')
        env = dict(self.env, DOTS_POWERSHELL=pwsh, DOTNET_CLI_TELEMETRY_OPTOUT='1')
        # Termux's pwsh launcher invokes dotnet through PATH.
        dotnet = shutil.which('dotnet')
        if dotnet:
            (self.tools/'dotnet').symlink_to(dotnet)
        raw = self.native('catppuccin','mocha','--raw','-F','bg',env=env).stdout
        self.assertIn('$dots_color_error = ',raw)
        script = self.root/'check.ps1'
        script.write_text("$ErrorActionPreference='Stop'\n"+raw+
                          self.native('init','--shell','powershell',env=env).stdout+
                          "\nif ($dots_colors.blue.Count -ne 14) { exit 20 }\n"+
                          "[Console]::Write($dots_color_blue + $dots_colors.blue['24'])")
        result = self.run_command([pwsh,'-NoProfile','-NonInteractive','-File',str(script)],env=env)
        self.assertEqual(result.stdout, '\x1b[48;2;137;180;250m'+r'\e[38;2;137;180;250m')


class Appearance(unittest.TestCase):
    run_config = preferences.StyleConfig.run_config

    def setUp(self):
        preferences.StyleConfig.setUp(self)
        fixtures.fixture_swatch(self.root, '●')

    def render(self, theme='catppuccin-mocha', **extra):
        env = dict(self.env, DOTS_COLOR='always', DOTS_ICONS='always')
        return subprocess.run([sys.executable, '-B', str(self.root/'lib/dots/themes/theme_cli.py'),
                               'show', theme], env={**env, **extra}, capture_output=True,
                              text=True, check=True, timeout=25).stdout

    def test_block_presets_config_and_preview(self):
        import config_menu
        from config_completion import value_candidates
        key = 'theme.icons.swatch'
        blocks = ['●', '▕░▏', '▕█▏', '▐█▌', '▐██▌', '▐▌', 'solid-2',
                  '󰚍', 'inset-solid', '', '󰘷', '󱓻', '󰿦', '󰔌', '', '󰝥']
        with patch.dict(os.environ, self.env, clear=True):
            row = config_menu.Inventory(self.root, self.platform).find(key)
            self.assertEqual(row.constraints['presets'], blocks)
            self.assertEqual(value_candidates(self.root, key, '▕'),
                             [('▕░▏', 'Framed shade'), ('▕█▏', 'Framed solid')])
            self.assertEqual(value_candidates(self.root, key, '▐█'),
                             [('▐█▌', 'Thick frame'), ('▐██▌', 'Wide thick frame')])
            with patch.object(config_menu, 'select', return_value='▐▌') as select:
                self.assertEqual(config_menu.input_value(row, row.value, None), '▐▌')
                self.assertIn(('▐▌', '▐▌ · Split'), select.call_args.args[1])
                self.assertIn(('●', '●  · Default'), select.call_args.args[1])
                self.assertIn(('▐█▌', '▐█▌  · Thick frame'), select.call_args.args[1])
                self.assertIn(('▐██▌', '▐██▌  · Wide thick frame'), select.call_args.args[1])
                self.assertIn(('solid-2', '██ · Solid 2 space'), select.call_args.args[1])
                self.assertIn(('inset-solid', '█󰚍 ▌  · Inset solid'), select.call_args.args[1])
        for theme in ('catppuccin-mocha', 'catppuccin-latte'):
            shutil.copytree(ROOT/'themes'/theme, self.root/'themes'/theme)
        saved = self.run_config('set', key, '▕░▏', '--json')
        self.assertEqual(json.loads(saved.stdout)['refresh']['consumers'],
                         [dict(app='cli', status='next invocation')])
        preview = dict(FZF_PREVIEW_COLUMNS='40', FZF_PREVIEW_LINES='100')
        shade, accent = '\x1b[38;2;16;16;25m', '\x1b[38;2;203;166;247m'
        samples = {
            '▕░▏': shade + '▕' + accent + '░' + shade + '▏',
            '▕█▏': shade + '▕' + accent + '█' + shade + '▏',
            '▐█▌': shade + '▐' + accent + '█' + shade + '▌',
            '▐██▌': shade + '▐' + accent + '██' + shade + '▌',
            '▐▌': accent + '▐' + shade + '▌',
            'solid-2': '\x1b[48;2;203;166;247m  ',
            'inset-solid': shade + '█\x1b[48;2;16;16;25m' + accent + '󰚍 \x1b[48;2;30;30;46m' + shade + '▌',
        }
        latte = self.render('catppuccin-latte')
        self.assertIn('\x1b[38;2;215;216;220m▕\x1b[38;2;30;102;245m░\x1b[38;2;215;216;220m▏', latte)
        for step, glyph in enumerate(blocks[1:] + blocks[:2]):
            with self.subTest(step=step, glyph=glyph):
                out = self.render(**preview, _DOTS_THEME_BLOCK_STEP=str(step))
                expected = samples.get(glyph, accent + glyph)
                gap = '  ' if len(glyph) == 1 or glyph in ('▐█▌', '▐██▌', 'inset-solid') else ' '
                self.assertIn(expected + '\x1b[0m\x1b[48;2;30;30;46m' + gap + '\x1b[1;', out.splitlines()[6])
                plain = re.sub(r'\x1b\[[0-9;:]*m', '', out)
                cells = {'solid-2': 2, 'inset-solid': 4}.get(glyph, len(glyph))
                self.assertEqual({len(line) for line in plain.splitlines()}, {34 + cells + len(gap)})
                self.assertTrue(out.endswith('┘\x1b[0m\n'))
        plain = self.render(DOTS_COLOR='never')
        self.assertIn('▕░▏ accent', plain)
        self.assertNotIn('\x1b', plain)
        self.assertNotIn('/16', plain)
        narrow = self.render(DOTS_COLOR='never', FZF_PREVIEW_COLUMNS='21',
                             FZF_PREVIEW_LINES='24', _DOTS_THEME_BLOCK_STEP='0')
        self.assertIn('│▕░▏ accent │#cba6f7│', narrow)
        self.assertEqual({len(line) for line in narrow.splitlines()}, {21})
        wide = self.render(DOTS_COLOR='never', FZF_PREVIEW_COLUMNS='21',
                           FZF_PREVIEW_LINES='24', _DOTS_THEME_BLOCK_STEP='3')
        self.assertIn('│▐██▌  accen│#cba6f7│\n│      t    │       │', wide)
        self.assertEqual({len(line) for line in wide.splitlines()}, {21})
        disabled = self.render(**preview, DOTS_ICONS='never', _DOTS_THEME_BLOCK_STEP='3')
        self.assertNotIn('▐██▌', disabled)
        self.assertNotIn('/16', disabled)
        self.assertEqual(self.run_config('get', key).stdout, '▕░▏\n')

    def test_inset_solid_backing_and_plain_fallback(self):
        shutil.copytree(ROOT/'themes/catppuccin-latte', self.root/'themes/catppuccin-latte')
        self.run_config('set', 'theme.icons.swatch', 'inset-solid')
        self.assertEqual(self.run_config('get', 'theme.icons.swatch').stdout, 'inset-solid\n')
        table = self.render('catppuccin-latte')
        self.assertIn('\x1b[38;2;215;216;220m█\x1b[48;2;215;216;220m\x1b[38;2;30;102;245m󰚍 '
                      '\x1b[48;2;239;241;245m\x1b[38;2;215;216;220m▌\x1b[0m\x1b[48;2;239;241;245m  \x1b[1;', table)
        plain = self.render('catppuccin-latte', DOTS_COLOR='never')
        self.assertIn('│ █󰚍 ▌  accent ', plain)
        self.assertEqual(re.sub(r'\x1b\[[0-9;:]*m', '', table), plain)
        self.assertNotIn('󰚍', self.render('catppuccin-latte', DOTS_ICONS='never'))
        self.run_config('set', 'theme.formatting.swatch_gap', '0')
        self.assertIn('│ █󰚍 ▌ accent ', self.render('catppuccin-latte', DOTS_COLOR='never'))
        narrow = self.render('catppuccin-latte', FZF_PREVIEW_COLUMNS='10',
                             FZF_PREVIEW_LINES='24', _DOTS_THEME_BLOCK_STEP='0')
        self.assertNotIn('󰚍', narrow)
        self.assertTrue(narrow.endswith('┘\x1b[0m\n'))

    def test_solid_background_and_block_padding_with_zero_gap(self):
        shutil.copytree(ROOT/'themes/catppuccin-latte', self.root/'themes/catppuccin-latte')
        self.run_config('set', 'theme.formatting.swatch_gap', '0')
        single = self.render('catppuccin-latte', DOTS_COLOR='never')
        self.assertIn('│ ● accent ', single)
        for glyph in ('▐█▌', '▐██▌'):
            self.run_config('set', 'theme.icons.swatch', glyph)
            self.assertIn(f'│ {glyph} accent ', self.render('catppuccin-latte', DOTS_COLOR='never'))
        self.run_config('set', 'theme.icons.swatch', 'solid-2', native=True)
        self.assertEqual(self.run_config('get', 'theme.icons.swatch').stdout, 'solid-2\n')
        solid = self.render('catppuccin-latte')
        self.assertIn('\x1b[48;2;30;102;245m  \x1b[0m\x1b[48;2;239;241;245m\x1b[1;38;2;76;79;105maccent', solid)
        plain = self.render('catppuccin-latte', DOTS_COLOR='never')
        self.assertEqual(plain, single.replace('● ', '  '))
        self.assertNotIn('solid-2', solid)
        self.assertNotIn('\x1b[48;2;30;102;245m', self.render('catppuccin-latte', DOTS_ICONS='never'))

    def test_profile_controls_render_inherit_reset(self):
        from config_menu import Inventory
        from config_namespace import public_key
        from config_completion import key_candidates
        shutil.copytree(ROOT/'themes/catppuccin-mocha',self.root/'themes/catppuccin-mocha')
        parent = self.root/'profiles/linux'
        child = parent/'distros/example'
        child.mkdir(parents=True)
        (child/'profile.json').write_text(json.dumps(dict(schema=1,id='linux/example',extends=['linux'])))
        env = dict(self.env,DOTS_COLOR='always',DOTS_ICONS='always')
        with patch.dict(os.environ,env,clear=True):
            keys={public_key(r.key) for r in Inventory(self.root,'linux/example').rows if 'theme.' in r.key}
            self.assertTrue({'theme.icons.swatch','theme.colors.name.bold','theme.formatting.indent'} <= keys)
            self.assertNotIn('theme.colors.swatch.fg',keys)
            self.assertIn('theme.icons.swatch', dict(key_candidates(self.root,'theme.icons.')))
        self.run_config('set','theme.icons.swatch','󰝥','--profile','linux')
        self.assertEqual(self.run_config('get','theme.icons.swatch','--profile','linux/example').stdout,'󰝥\n')
        for key, value in [('theme.colors.name.fg','#123456'), ('theme.formatting.indent','3'),
                           ('theme.icons.swatch','*')]:
            response = json.loads(self.run_config('set',key,value,'--json').stdout)
            self.assertEqual(response['refresh']['consumers'],[dict(app='cli', status='next invocation')])
        table=self.render()
        self.assertIn('\x1b[38;2;203;166;247m*',table)
        self.assertIn('\x1b[1;38;2;18;52;86maccent', table)
        self.assertTrue(table.startswith('   \x1b[48;2;'))
        self.assertTrue(re.sub(r'\x1b\[[0-9;]*m', '', table).startswith('   ┌'))
        self.run_config('unset','theme.icons.swatch')
        inherited='󰝥' if self.platform in ('linux','wsl') else '●'
        self.assertIn(inherited,self.render())
        self.assertNotIn(inherited,self.render(DOTS_ICONS='never'))
        self.run_config('set','theme.formatting.cell_padding','5',code=1)
        self.assertFalse((self.home/'state/dots/themes/current').exists())


if __name__ == '__main__':
    unittest.main()
