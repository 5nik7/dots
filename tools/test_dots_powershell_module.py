"""Native Dots module checks. All homes, profiles, cache and CLI inputs are owned."""
import colorsys
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

from test_powershell_init import PowerShellFixture, PWSH, REPO


MODULE = Path('shells/powershell/Modules/Dots')
FUNCTIONS = {
    'Get-DotsTheme', 'Get-DotsColor', 'Show-DotsTheme', 'Set-DotsTheme', 'Sync-DotsTheme',
    'Format-DotsText', 'Get-DotsContrast', 'Get-DotsProfile', 'Test-DotsProfile',
    'New-DotsProfile', 'Edit-DotsProfile', 'Switch-DotsProfile', 'Reset-DotsProfile',
    'Get-DotsConfig', 'Set-DotsConfig', 'Reset-DotsConfig', 'Test-DotsConfig', 'Sync-DotsConfig',
}


@unittest.skipUnless(PWSH, 'PowerShell unavailable')
class DotsModule(PowerShellFixture):
    def setUp(self):
        super().setUp()
        shutil.copytree(REPO / MODULE, self.repo / MODULE)
        for source in (REPO / 'themes').glob('*/*.toml'):
            target = self.repo / source.relative_to(REPO)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        self.index = self.home / 'cache/dots/powershell/palettes-v1.json'
        self.user = self.home / 'config/dots/themes'
        self.state = self.home / 'state/dots'
        self.env.update(PWSH=str(self.repo / 'shells/powershell'),
                        DOTS_COLOR='never', DOTS_ICONS='never', TERM='dumb')

    def cli(self):
        self.env['PATH'] = str(Path(sys.executable).parent)
        for family in ('profile', 'theme', 'config'):
            for source in (REPO / 'bin').glob('dots-' + family + '*'):
                if source.is_file() and not source.is_symlink():
                    shutil.copy2(source, self.repo / 'bin' / source.name)
        shutil.copytree(REPO / 'default', self.repo / 'default')
        (self.repo / '.dots').mkdir()
        sources = [dict(id='dots', path='.', roots=['config', 'shells', 'scripts', 'bin'],
                        platforms=['linux', 'termux', 'wsl', 'windows'])]
        (self.repo / '.dots/sources.json').write_text(json.dumps(dict(schema=2, sources=sources)))
        (self.repo / '.dots/files.json').write_text(json.dumps(dict(schema=3, resources=[], renames={})))
        for path in (self.repo / 'profiles').glob('*/profile.json'):
            path.write_text(json.dumps(dict(json.loads(path.read_text()), files=[])))

    def run_module(self, script, *, load=True, success=True):
        # Core can prepend a known-folder module directory at process launch.
        # Limit discovery to this fixture and built-in modules before any import.
        setup = """
$env:PSModulePath = "$env:HOME/modules" + [IO.Path]::PathSeparator + "$PSHOME/Modules"
$PROFILE.CurrentUserAllHosts = [IO.Path]::Combine($env:HOME, 'owned', 'profile.ps1')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
"""
        if load:
            setup += 'Import-Module "$env:PWSH/Modules/Dots/Dots.psd1"\n'
        result = subprocess.run([PWSH, '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', setup + script],
                                env=self.env, cwd=self.home, capture_output=True, encoding='utf-8',
                                errors='replace', timeout=60)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertEqual(result.stderr, '')
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return result

    def warm(self):
        subprocess.run([sys.executable, '-B', '-c',
                        "import os,sys;sys.path.insert(0,os.path.join(os.environ['DOTS'],'lib','dots'));"
                        "from powershell_palette import refresh;refresh(os.environ['DOTS'])"],
                       cwd=self.home, env=self.env, check=True, timeout=30)
        return json.loads(self.index.read_bytes())

    def wal(self):
        path = self.home / 'cache/wal/colors.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(colors={'color' + str(i): '#%06x' % (i * 1000) for i in range(16)},
                                        special=dict(background='#123456', foreground='#abcdef', cursor='#798abc'))))
        return path

    def test_auto_loading_linked_module_exports_and_help(self):
        modules = self.home / 'modules'
        modules.mkdir()
        (modules / 'Dots').symlink_to(self.repo / MODULE, target_is_directory=True)
        # Git's legacy flavor link has its own timestamp under Windows.
        flavors = self.repo / 'themes/catppuccin/flavors'
        flavors.mkdir()
        (flavors / 'mocha.toml').symlink_to('../../catppuccin-mocha/palette.toml')
        self.warm()
        result = self.run_module("""
$env:DOTS = ''
$global:DOTS = 'preserved'
$original = $PROFILE
if (Get-Module Dots) { throw 'unexpected eager import' }
$theme = Get-DotsTheme nord
$module = Get-Module Dots
@{ id=$theme.Id; commands=@($module.ExportedFunctions.Keys); aliases=@($module.ExportedAliases.Keys)
   variables=@($module.ExportedVariables.Keys); same=($original -eq $PROFILE); checkout=$global:DOTS
   source=$DotsThemes['nord'].Origin; help=[bool](Get-Help Get-DotsTheme -Examples).examples
   role=$theme.Roles.accent.Hex(); legacy=$Catppuccin.Mocha.Blue.Hex()
} | ConvertTo-Json -Compress
""", load=False)
        data = json.loads(result.stdout)
        self.assertEqual(set(data.pop('commands')), FUNCTIONS)
        self.assertEqual(set(data.pop('variables')), {'Catppuccin', 'DotsThemes'})
        self.assertEqual(data, dict(id='nord', aliases=[], same=True, checkout='preserved', source='Source',
                                    help=True, role='#81A1C1', legacy='#89B4FA'))

    def test_catppuccin_all_original_colors_and_native_views(self):
        self.warm()
        result = self.run_module("""
$values = @{}
if ($Catppuccin.Values.Count -ne 4) { throw 'missing compatibility values' }
foreach ($pair in $Catppuccin.GetEnumerator()) {
    if ($pair.Value.Id -ne "catppuccin-$($pair.Key)") { throw 'wrong compatibility item' }
}
foreach ($key in $Catppuccin.Keys) {
    $flavor = $Catppuccin[$key]
    $values[$key] = @{}
    foreach ($name in $flavor.Colors.Keys) { $values[$key][$name] = $flavor.$name.Hex() }
    if ($flavor.Colors.Count -ne 26 -or $flavor.Blocks() -notlike ('*' + [char]27 + '[[]0m')) {
        throw 'wrong compatibility swatches'
    }
}
$named = $DotsThemes['catppuccin-mocha']
if ($named.Mauve.Hex() -ne $Catppuccin.Mocha.Mauve.Hex()) { throw 'different Mocha colors' }
if ($named.Roles.accent.Hex() -ne '#CBA6F7') { throw 'incorrect role' }
$values | ConvertTo-Json -Compress -Depth 4
""")
        values = json.loads(result.stdout)
        self.assertEqual(set(values), {'Latte', 'Frappe', 'Macchiato', 'Mocha'})
        for flavor, rows in values.items():
            text = (self.repo / 'themes' / ('catppuccin-' + flavor.lower()) / 'palette.toml').read_text()
            self.assertEqual(len(rows), 26)
            self.assertEqual(rows, {k: v.upper() for k, v in re.findall(r'(\w+) = "(#[a-f0-9]{6})"', text)})

    def test_color_math_and_ansi_without_python_or_theme(self):
        result = self.run_module("""
$results = foreach ($hex in '#000000','#FFFFFF','#808080','#00FFFF','#FF0000','#7f849c') {
    $color = Get-DotsColor $hex
    @{hex=$color.ToString(); rgb=$color.RGB(); hsl=$color.HSL(); hsv=$color.HSV(); cmyk=$color.CMYK()
      foreground=$color.Foreground(); background=$color.Background(); ansi=$color.Ansi256()
      grey=$color.Brightness(); luminance=$color.Luminance()}
}
$red = Get-DotsColor '#ff0000'
@{ colors=$results; contrast=(Get-DotsContrast '#000000' '#FFFFFF')
   strings=@($red.RGBString(), $red.HSLString(), $red.HSVString(), $red.CMYKString())
   eight=@($red.Foreground256(),$red.Background256())
   plain=('a','b' | Format-DotsText -Foreground $red -Bold)
   styled=(Format-DotsText 'x' $red '#FFFFFF' -Bold -Color always)
} | ConvertTo-Json -Compress -Depth 6
""")
        data = json.loads(result.stdout)
        self.assertEqual(data['contrast'], 21)
        self.assertEqual(data['strings'], ['255, 0, 0', '0, 100%, 50%', '0, 100%, 100%', '0%, 100%, 100%, 0%'])
        self.assertEqual(data['plain'], ['a', 'b'])
        self.assertEqual(data['styled'], '\x1b[1m\x1b[38;2;255;0;0m\x1b[48;2;255;255;255mx\x1b[0m')
        self.assertEqual(data['eight'], ['\x1b[38;5;196m', '\x1b[48;5;196m'])
        self.assertEqual([c['ansi'] for c in data['colors'][:5]], [16, 231, 243, 51, 196])
        for row in data['colors']:
            rgb = row['rgb']
            self.assertEqual(row['hex'], '#%02X%02X%02X' % tuple(rgb))
            text = ';'.join(map(str, rgb))
            self.assertEqual(row['foreground'], '\x1b[38;2;' + text + 'm')
            self.assertEqual(row['background'], '\x1b[48;2;' + text + 'm')
            channels = [c / 255 for c in rgb]
            h, l, s = colorsys.rgb_to_hls(*channels)
            hue, saturation, value = colorsys.rgb_to_hsv(*channels)
            cmyk = [1 - channel / value if value else 0 for channel in channels] + [1 - value]
            for actual, expected in zip(row['hsl'] + row['hsv'] + row['cmyk'], [360*h, s, l, 360*hue, saturation, value, *cmyk]):
                self.assertAlmostEqual(actual, expected, places=6)
            self.assertTrue(0 <= row['luminance'] <= 1 and 0 <= row['grey'] <= 255)
        self.assertFalse(self.index.exists())

    def test_all_shipped_and_user_palettes_reuse_index_without_python(self):
        self.wal()
        user = self.user / 'my-theme'
        user.mkdir(parents=True)
        (user / 'colors.toml').write_text('background="#111111"\nforeground="#eeeeee"\nred="#999999"\n')
        (user / 'palette.toml').write_text('red="#012345"\nextraColor="#121212"\n')
        data = self.warm()
        before = self.index.stat().st_mtime_ns
        self.warm()
        self.assertEqual(before, self.index.stat().st_mtime_ns)
        result = self.run_module("""
$ids = @(Get-DotsTheme -List)
if ($DotsThemes.Values.Count -ne $ids.Count -or $DotsThemes.nord.Id -ne 'nord') {
    throw 'missing palette entries'
}
foreach ($id in $ids) {
    $theme = $DotsThemes[$id]
    if ($theme.Id -ne $id -or -not $theme.Background) { throw "unavailable theme $id" }
}
$a = Get-DotsTheme my-theme
$b = Get-DotsTheme my-theme
@{ ids=$ids; names=@($DotsThemes.Keys); count=$DotsThemes.Count; same=[object]::ReferenceEquals($a,$b)
   has=$DotsThemes.ContainsKey('nord'); wal=$DotsThemes['pywal16-current'].background.Hex()
   red=$a.red.Hex(); native=(Get-DotsColor red -Theme my-theme -Native).Hex()
   extra=$a.extraColor.Hex(); semantic=(Get-DotsColor background -Theme $a -Role).Hex()
   mixed=$DotsThemes['kanagawa-dragon'].dragonBlue.Hex()
} | ConvertTo-Json -Compress
""")
        rows = json.loads(result.stdout)
        self.assertEqual(rows.pop('ids'), sorted(data['entries']))
        self.assertEqual(rows.pop('names'), sorted(data['entries']))
        self.assertRegex(rows.pop('mixed'), r'^#[A-F0-9]{6}$')
        self.assertEqual(rows, dict(count=35, same=True, has=True, wal='#123456',
                                    red='#999999', native='#012345', extra='#121212', semantic='#111111'))

    def test_published_generation_changes_without_source_or_index(self):
        for name, color in [('g.first', '#aabbcc'), ('g.next', '#000011')]:
            folder = self.state / 'themes/generations' / name
            folder.mkdir(parents=True)
            document = dict(schema=1, id='saved', theme='saved', flavor='default', mode='dark',
                            palette=dict(accent=color), roles=dict(accent=color))
            (folder / 'palette.json').write_text(json.dumps(document))
            (folder / 'status').write_bytes(b'committed\n')
        token = self.state / 'themes/current'
        token.write_text('g.first')
        result = self.run_module("""
$token = "$env:XDG_STATE_HOME/dots/themes/current"
$first = Get-DotsTheme
[IO.File]::WriteAllText($token, 'g.next')
$next = Get-DotsTheme
[IO.File]::WriteAllText($token, '../unsafe')
$rejected = $false
try { Get-DotsTheme } catch { $rejected = $true }
@{before=$first.accent.Hex(); after=$next.accent.Hex(); generation=$next.Generation
  origin=$next.Origin; rejected=$rejected} | ConvertTo-Json -Compress
""")
        self.assertEqual(json.loads(result.stdout), dict(before='#AABBCC', after='#000011',
                                                        generation='g.next', origin='Published', rejected=True))
        self.assertFalse(self.index.exists())

    def test_malformed_disk_data_is_inert_and_rebuilt_in_memory(self):
        self.env['PATH'] = str(Path(sys.executable).parent)
        index = self.warm()
        index['entries']['nord']['data'] = '$(throw "unexpected evaluation")'
        contents = json.dumps(index).encode()
        self.index.write_bytes(contents)
        result = self.run_module("""
$a = Get-DotsTheme nord
$env:PATH = ''
$b = Get-DotsTheme catppuccin-latte
if ($a.Id -ne 'nord' -or $b.Id -ne 'catppuccin-latte') { throw 'missing fallback' }
""")
        self.assertFalse(result.stdout)
        self.assertEqual(self.index.read_bytes(), contents)

    def test_existing_empty_user_directory_becomes_selectable(self):
        self.env['PATH'] = str(Path(sys.executable).parent)
        (self.user / 'custom').mkdir(parents=True)
        self.warm()
        old = self.index.read_bytes()
        result = self.run_module("""
if ((Get-DotsTheme -List) -contains 'custom') { throw 'empty theme' }
$directory = "$env:XDG_CONFIG_HOME/dots/themes/custom"
[IO.File]::WriteAllText("$directory/colors.toml", ('background="#123456"' + [Environment]::NewLine + 'foreground="#abcdef"'))
[IO.Directory]::SetLastWriteTimeUtc($directory, [datetime]::UtcNow.AddSeconds(3))
if ((Get-DotsTheme -List) -notcontains 'custom') { throw 'stale catalog' }
$env:PATH = ''
$DotsThemes['custom'].Background.Hex()
""")
        self.assertEqual(result.stdout.strip(), '#123456')
        self.assertEqual(self.index.read_bytes(), old)

    def test_missing_or_stale_index_batches_without_writes(self):
        self.env['PATH'] = str(Path(sys.executable).parent)
        self.env['DOTS_THEME_DEFAULT'] = 'nord'
        result = self.run_module("""
$default = Get-DotsTheme
$env:PATH = ''
$second = Get-DotsTheme catppuccin-latte
$missing = $false
try { Get-DotsTheme pywal16-current } catch { $missing = $_.Exception.Message -match 'Pywal' }
@{id=$default.Id; origin=$default.Origin; second=$second.Id; missing=$missing} | ConvertTo-Json -Compress
""")
        self.assertEqual(json.loads(result.stdout), dict(id='nord', origin='Default', second='catppuccin-latte', missing=True))
        self.assertFalse(self.index.exists())
        self.warm()
        old = self.index.read_bytes()
        result = self.run_module("""
$first = Get-DotsTheme nord
$file = "$env:DOTS/themes/nord/colors.toml"
[IO.File]::WriteAllText($file, ('background="#010203"' + [Environment]::NewLine + 'foreground="#abcdef"'))
[IO.File]::SetLastWriteTimeUtc($file, [datetime]::UtcNow.AddSeconds(3))
$new = Get-DotsTheme nord
$env:PATH = ''
@{before=$first.background.Hex(); after=$new.background.Hex(); other=$Catppuccin.Latte.Red.Hex()} | ConvertTo-Json -Compress
""")
        self.assertEqual(json.loads(result.stdout), dict(before='#2E3440', after='#010203', other='#D20F39'))
        self.assertEqual(self.index.read_bytes(), old)

    def test_optional_compatibility_and_datb_follow_active_role(self):
        self.warm()
        result = self.run_module("""
. "$env:PWSH/helpers.ps1"
function rich { $args -join '|' }
$global:dots_roles = @{background='#123abc'}
$line = datb 'a b'
if (Get-Module Dots) { throw 'datb imported the module' }
. "$env:PWSH/optional.ps1" catppuccin
$first = Get-Module Dots
. "$env:PWSH/optional.ps1" dots
@{line=$line; same=[object]::ReferenceEquals($first, (Get-Module Dots)); value=$Catppuccin.Mocha.Base.Hex()} |
    ConvertTo-Json -Compress
""", load=False)
        self.assertEqual(json.loads(result.stdout), dict(line='-y|-a|square|-S|#123abc|-d|1|-m|a b',
                                                        same=True, value='#1E1E2E'))

    def test_table_blocks_and_contextual_completion(self):
        self.warm()
        result = self.run_module("""
$Catppuccin.Latte.Table()
Show-DotsTheme catppuccin-mocha -Native -Blocks
foreach ($line in 'Get-DotsTheme nor','Get-DotsColor -Theme catppuccin-mocha mau') {
    (TabExpansion2 $line $line.Length).CompletionMatches.CompletionText
}
""")
        self.assertNotIn('\x1b', result.stdout)
        self.assertIn('#D20F39', result.stdout)
        self.assertIn('#CBA6F7', result.stdout)
        self.assertEqual(result.stdout.splitlines()[-2:], ['nord', 'mauve'])

    def test_should_process_and_literal_mutation_arguments(self):
        adapter = self.repo / 'lib/dots/files/entry.ps1'
        adapter.write_text("""
function Invoke-DotsFiles {
    param($Root, $Controller, $CliArguments)
    $script:DotsFilesExitCode = 0
    $global:requests += ,$CliArguments
    ConvertTo-Json -InputObject @{args=$CliArguments} -Compress
}
""")
        result = self.run_module("""
$global:requests = @()
& {
    Set-DotsTheme nord -WhatIf
    Sync-DotsTheme -WhatIf
    New-DotsProfile windows@work -WhatIf
    Edit-DotsProfile windows@work -WhatIf
    Switch-DotsProfile windows@work -WhatIf
    Reset-DotsProfile -WhatIf
    Set-DotsConfig DOTS_INIT_THEME 0 -WhatIf
    Reset-DotsConfig DOTS_INIT_THEME -WhatIf
    Sync-DotsConfig -WhatIf
} *> $null
if ($requests.Count) { throw 'WhatIf performed a request' }
$null = New-DotsProfile windows@work -Description 'Four words; $x stays' -DryRun
$null = Edit-DotsProfile windows@work -Description ''
$null = Edit-DotsProfile windows@work
$null = Switch-DotsProfile windows@work -DryRun
$null = Reset-DotsProfile
$null = Set-DotsConfig environment.EDITOR '-test "a b"' -Profile windows@work -DryRun
$null = Reset-DotsConfig DOTS_INIT_THEME -NoRefresh
$null = Sync-DotsConfig -DryRun
$null = Set-DotsTheme nord -DryRun
$null = Sync-DotsTheme -DryRun
ConvertTo-Json -InputObject $requests -Compress
""")
        requests = json.loads(result.stdout.splitlines()[-1])
        self.assertEqual(requests, [
            ['profile', 'create', 'windows@work', '--description=Four words; $x stays', '--dry-run', '--json'],
            ['profile', 'edit', 'windows@work', '--description=', '--yes', '--json'],
            ['profile', 'edit', 'windows@work'],
            ['profile', 'activate', 'windows@work', '--dry-run', '--json'],
            ['profile', 'deactivate', '--yes', '--json'],
            ['config', 'set', '--json', '--profile', 'windows@work', '--dry-run', '--', 'environment.EDITOR', '-test "a b"'],
            ['config', 'unset', '--json', '--no-refresh', '--', 'DOTS_INIT_THEME'],
            ['config', 'refresh', '--json', '--dry-run'],
            ['theme', 'set', 'nord', '--dry-run'],
            ['theme', 'refresh', '--dry-run'],
        ])

    def test_real_controller_reads_and_reversible_setting(self):
        self.cli()
        result = self.run_module("""
$profileName = (Get-DotsProfile).current
$list = Get-DotsProfile -List
$preview = Set-DotsConfig DOTS_INIT_THEME 0 -Profile $profileName -DryRun
$before = Get-DotsConfig DOTS_INIT_THEME -Profile $profileName
$null = Set-DotsConfig DOTS_INIT_THEME 0 -Profile $profileName
$after = Get-DotsConfig DOTS_INIT_THEME -Profile $profileName
$null = Reset-DotsConfig DOTS_INIT_THEME -Profile $profileName
$reset = Get-DotsConfig DOTS_INIT_THEME -Profile $profileName
@{listed=($list.profiles.id -contains $profileName); preview=$preview.status
  before=$before.value; after=$after.value; reset=$reset.value} | ConvertTo-Json -Compress
""")
        self.assertEqual(json.loads(result.stdout), dict(listed=True, preview='preview',
                                                        before='1', after='0', reset='1'))

    def test_real_catalog_preserves_case_and_previews_do_not_publish(self):
        self.cli()
        result = self.run_module("""
$catalog = Get-DotsConfig -List
$keys = $catalog.config.colors.nvim.psbase.Keys
$check = Test-DotsConfig
$config = Sync-DotsConfig -DryRun
$change = Set-DotsTheme nord -DryRun
$refresh = Sync-DotsTheme -DryRun
@{ both=($keys -ccontains 'Bold' -and $keys -ccontains 'bold'); valid=[bool]$check.status
   config=[bool]$config.status; change=$change.Status; refresh=$refresh.Status } | ConvertTo-Json -Compress
""")
        self.assertEqual(json.loads(result.stdout), dict(both=True, valid=True, config=True,
                                                        change='preview', refresh='preview'))
        self.assertFalse((self.state / 'themes/current').exists())
        self.assertFalse(self.index.exists())

    def test_real_named_profile_lifecycle_and_management_completion(self):
        self.cli()
        result = self.run_module("""
$base = (Get-DotsProfile).current
$name = $base + '@work'
$plan = New-DotsProfile $name -Description 'Initial' -DryRun
if ([IO.File]::Exists($plan.path)) { throw 'preview wrote an override' }
$created = New-DotsProfile $name -Description 'Initial'
$updated = Edit-DotsProfile $name -Description 'Updated'
$matches = foreach ($line in "Switch-DotsProfile $base@wo",'Get-DotsConfig DOTS_INIT_T','Set-DotsConfig DOTS_INIT_THEME 1') {
    (TabExpansion2 $line $line.Length).CompletionMatches.CompletionText
}
$checked = Test-DotsProfile $name
$null = Set-DotsConfig DOTS_INIT_THEME 0 -Profile $name -NoRefresh
$activated = Switch-DotsProfile $name
$selected = Get-DotsProfile
$effective = Get-DotsConfig DOTS_INIT_THEME
$cleared = Reset-DotsProfile
$restored = Get-DotsConfig DOTS_INIT_THEME
@{ base=$base; name=$name; selected=$selected.override; current=$selected.current
   statuses=@($plan.status,$created.status,$updated.status,$activated.status,$cleared.status)
   check=$checked.checks[0].status; matches=@($matches); effective=$effective.value
   restored=$restored.value; kept=[IO.File]::Exists($created.path) } | ConvertTo-Json -Compress
""")
        data = json.loads(result.stdout)
        self.assertEqual(data['current'], data['base'])
        self.assertEqual(data['selected'], data['name'])
        self.assertEqual(data['statuses'], ['preview'] + ['complete'] * 4)
        self.assertEqual(data['check'], 'passed')
        self.assertTrue({data['name'], 'DOTS_INIT_THEME', '1'}.issubset(data['matches']), data)
        self.assertEqual((data['effective'], data['restored'], data['kept']), ('0', '1', True))


if __name__ == '__main__':
    unittest.main()
