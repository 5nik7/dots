"""Portable native PowerShell acceptance; no Bash or live profile is used."""
import json
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
PWSH = shutil.which(os.environ.get('DOTS_TEST_POWERSHELL') or 'pwsh')
if os.environ.get('DOTS_TEST_POWERSHELL') and not PWSH:
    raise SystemExit('required PowerShell engine unavailable: ' + os.environ['DOTS_TEST_POWERSHELL'])


def literal(value):
    return "'" + str(value).replace("'", "''") + "'"


class PowerShellFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dots-powershell-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo space ü ' [literal]"
        self.home = self.root / 'home'
        self.home.mkdir()
        for directory in ('bin', 'scripts', 'local/bin', 'shells/powershell'):
            (self.repo / directory).mkdir(parents=True, exist_ok=True)
        for name in ('bin/dots.ps1',
                     'shells/powershell/Microsoft.PowerShell_profile.ps1',
                     'shells/powershell/profile.ps1', 'shells/powershell/helpers.ps1',
                     'shells/powershell/optional.ps1', 'shells/powershell/coreutils.ps1',
                     'shells/powershell/host-completion.ps1',
                     'shells/powershell/mise-completion-source.ps1',
                     'scripts/pdiff.ps1',
                     'shells/powershell/Scripts/Remove-DuplicatePSReadlineHistory.ps1',
                     'shells/powershell/Scripts/Invoke-Wh.ps1'):
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / name, self.repo / name)
        shutil.copytree(REPO / 'lib/dots', self.repo / 'lib/dots',
                        ignore=shutil.ignore_patterns('__pycache__'))
        # Use real profile generation with inert owned preferences. The fixed
        # editor avoids unrelated discovery in the prompt/optional-tool mocks.
        for platform in ('windows', 'linux', 'wsl'):
            folder = self.repo / 'profiles' / platform
            folder.mkdir(parents=True)
            (folder / 'profile.json').write_text(json.dumps(dict(
                schema=1, id=platform, environment=dict(EDITOR='vi'))))
        # Termux's pwsh launcher runs dotnet by name. Expose only its runtime,
        # keeping Python, Bash and host tools off the warm-start PATH.
        if PWSH and 'com.termux/' in PWSH and (dotnet := shutil.which('dotnet')):
            (self.repo / 'bin/dotnet').symlink_to(dotnet)
        self.env = {'HOME': str(self.home), 'USERPROFILE': str(self.home),
                    'DOTS': str(self.repo), 'PATH': str(self.repo / 'bin'),
                    'PSModulePath': str(self.home / 'modules'),
                    'APPDATA': str(self.home / 'appdata'),
                    'LOCALAPPDATA': str(self.home / 'localappdata'),
                    'TMPDIR': str(self.root), 'TEMP': str(self.root), 'TMP': str(self.root),
                    'XDG_CONFIG_HOME': str(self.home / 'config'),
                    'XDG_DATA_HOME': str(self.home / 'data'),
                    'XDG_STATE_HOME': str(self.home / 'state'),
                    'XDG_CACHE_HOME': str(self.home / 'cache')}
        for key in ('SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATHEXT', 'LD_PRELOAD', 'OS'):
            if key in os.environ:
                self.env[key] = os.environ[key]
        # Keep native application paths inside existing fixture directories.
        for key in ('APPDATA', 'LOCALAPPDATA'):
            Path(self.env[key]).mkdir(parents=True, exist_ok=True)
        self.env.update(CODEX_HOME=str(self.home / 'codex'),
                        PSModuleAnalysisCachePath=str(self.root / 'ModuleAnalysisCache'),
                        POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off',
                        PYTHONUTF8='1', PYTHONIOENCODING='utf-8')

    def prepare_environment(self):
        cache = self.home / 'cache/dots/startup/environment.ps1'
        result = subprocess.run([sys.executable, '-B',
                                 str(self.repo / 'lib/dots/native_startup.py'),
                                 'powershell', str(cache)],
                                env=dict(self.env, DOTS=str(self.repo)),
                                cwd=self.home, capture_output=True, encoding='utf-8', timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return cache

    def run_ps(self, *args, prepare=True):
        if prepare:
            self.prepare_environment()
        return subprocess.run([PWSH, '-NoProfile', '-NonInteractive', *args],
                              cwd=self.home, env=self.env, encoding='utf-8',
                              capture_output=True, timeout=30)

    def install_tool_fixture(self, name, source='$global:toolActive=$true'):
        """Exercise native application resolution and log the actual provider argv."""
        target = self.repo / 'bin' / name
        if os.name == 'nt':
            target.with_suffix('.fixture').write_text(source + '\n')
            target.with_suffix('.cmd').write_text(
                f'@echo off\n>>"%USERPROFILE%\\tool-calls" echo {name} %*\n'
                f'if "%DOTS_TEST_FAIL_TOOL%"=="{name}" (\n'
                '  echo $global:badCodeRan=$true\n  exit /b 1\n)\n'
                'type "%~dpn0.fixture"\nexit /b 0\n')
        else:
            target.write_text(
                f'#!/bin/sh\nprintf "%s\\n" "{name} $*" >>"$HOME/tool-calls"\n'
                f'if [ "$DOTS_TEST_FAIL_TOOL" = "{name}" ]; then\n'
                "  echo '$global:badCodeRan=$true'\n  exit 1\nfi\n"
                f"printf '%s\\n' {shlex.quote(source)}\n")
            target.chmod(0o755)


class PowerShellAdapterTests(PowerShellFixture):
    def test_generated_settings_and_local_hook_directory_are_checkout_relative(self):
        for manifest in (self.repo / 'profiles').glob('*/profile.json'):
            data = json.loads(manifest.read_text())
            data['settings'] = {'DOTS_INIT_ALIASES': '0'}
            manifest.write_text(json.dumps(data))
        cache = self.prepare_environment()
        body = cache.read_text(encoding='utf-8-sig')
        self.assertIn("$global:DotsProfileSettings['DOTS_INIT_ALIASES'] = '0'", body)
        directories = next(line for line in body.splitlines() if line.startswith('$global:DotsProfileShellDirs = '))
        self.assertTrue(any(literal(folder / 'shells') in directories
                            for folder in (self.repo / 'profiles').iterdir()), directories)
        metadata = json.loads(cache.with_suffix('.ps1.json').read_text())
        self.assertEqual(metadata['digest'], hashlib.sha256(cache.read_bytes()).hexdigest())


@unittest.skipUnless(PWSH, 'PowerShell unavailable; native acceptance not verified')
class PowerShellInitTests(PowerShellFixture):
    @unittest.skipUnless(os.name == 'nt', 'requires the native Windows application paths')
    def test_yazi_theme_uses_managed_appdata_link(self):
        profile_path = self.repo / 'profiles/windows/profile.json'
        profile = json.loads(profile_path.read_text())
        shipped = json.loads((REPO / 'profiles/windows/profile.json').read_text())
        profile['files'] = [row for row in shipped['files'] if row.get('app') == 'yazi']
        profile_path.write_text(json.dumps(profile))
        (self.repo / '.dots').mkdir()
        for name in ('sources.json', 'files.json'):
            shutil.copy2(REPO / '.dots' / name, self.repo / '.dots' / name)
        for directory in ('default', 'themes/catppuccin', 'themes/catppuccin-mocha'):
            shutil.copytree(REPO / directory, self.repo / directory)
        for name in ('dots-theme', 'dots-theme-set'):
            shutil.copy2(REPO / 'bin' / name, self.repo / 'bin' / name)
        source = self.repo / 'config/yazi'
        source.mkdir(parents=True)
        app = Path(self.env['APPDATA']) / 'yazi/config'
        app.parent.mkdir()
        app.symlink_to(source, target_is_directory=True)
        self.env['PATH'] = str(Path(sys.executable).parent)
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        dots = literal(self.repo / 'bin/dots.ps1')
        select = f'& {dots} theme set catppuccin-mocha'

        def theme(arguments=''):
            return self.run_ps('-Command', f'. {entry}; if ($env:DOTS_PROFILE -ne "windows") '
                               f'{{ throw "Windows profile failed to load" }}; {select} {arguments}; exit $LASTEXITCODE')

        preview = theme('--dry-run')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertFalse((source / 'flavors').exists())
        first = theme()
        self.assertEqual(first.returncode, 0, first.stderr)
        flavor = app / 'flavors/dots.yazi'
        self.assertTrue(flavor.is_symlink())
        self.assertTrue((flavor / 'flavor.toml').is_file())
        self.assertTrue((flavor / 'tmtheme.xml').is_file())
        generation = flavor.resolve()
        again = theme('--verbose')
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn('theme and connectors match', again.stdout + again.stderr)
        self.assertEqual(flavor.resolve(), generation)

        external = self.home / 'custom yazi'
        external.mkdir()
        self.env['YAZI_CONFIG_HOME'] = str(external)
        custom = theme()
        self.assertEqual(custom.returncode, 0, custom.stderr)
        self.assertTrue((external / 'flavors/dots.yazi').is_symlink())
        self.env['YAZI_CONFIG_HOME'] = str(source)
        unsafe = theme('--dry-run')
        self.assertNotEqual(unsafe.returncode, 0)
        self.assertIn('cannot replace repository metadata or sources', unsafe.stderr)
        # An older parent process can still export the checkout as Yazi's own
        # config root. Select the installed catalog link for this publication.
        self.env['DOTS_APP_YAZI_CONFIG'] = str(app)
        recovered = theme('--dry-run')
        self.assertEqual(recovered.returncode, 0, recovered.stderr)
        self.assertTrue(app.is_symlink())

    def test_native_files_parse(self):
        files = ','.join(literal(file) for file in self.repo.rglob('*.ps1'))
        code = ('foreach ($file in @(' + files + ')) { '
                '$tokens = $null; $errors = $null; '
                '[void][System.Management.Automation.Language.Parser]::ParseFile('
                '$file, [ref]$tokens, [ref]$errors); '
                'if ($errors.Count) { Write-Error ($file + ": " + ($errors | Out-String)); exit 1 } }')
        p = self.run_ps('-Command', code)
        self.assertEqual(p.returncode, 0, p.stderr)

    @unittest.skipUnless(os.name == 'nt', 'Windows delete sharing semantics')
    def test_cache_publication_while_a_profile_reads_old_script(self):
        with patch.object(sys, 'path', [str(REPO / 'lib/dots'), *sys.path]):
            import native_startup
        target = self.home / 'environment.ps1'
        target.write_bytes(b'old')
        metadata = target.with_suffix('.ps1.json')
        metadata.write_bytes(b'old metadata')
        readers = [target.open('rb'), metadata.open('rb')]
        for stream in readers:
            self.addCleanup(stream.close)
        released = []

        def release_reader(delay):
            stream = readers[len(released)]
            released.append(stream.read())
            stream.close()

        with patch.object(native_startup, 'generate', return_value='new'), patch.object(
                native_startup.time, 'sleep', side_effect=release_reader):
            native_startup.prepare(self.repo, 'powershell', target)
        self.assertEqual(released, [b'old', b'old metadata'])
        self.assertEqual(target.read_text(encoding='utf-8-sig'), 'new')
        self.assertEqual(json.loads(metadata.read_bytes())['digest'], hashlib.sha256(target.read_bytes()).hexdigest())
        self.assertEqual(list(self.home.glob('.environment-*')), [])

    @unittest.skipUnless(os.name == 'nt', 'Windows simultaneous native shell startup')
    def test_concurrent_profiles_refresh_stale_environment_cache(self):
        cache = self.prepare_environment()
        profile = self.repo / 'profiles/windows/profile.json'
        stat = profile.stat()
        os.utime(profile, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))
        self.env['PATH'] = os.pathsep.join([str(self.repo / 'bin'), str(Path(sys.executable).parent)])
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        engines = [name for name in ('powershell', 'pwsh') if shutil.which(name)]
        def launch(engine):
            return subprocess.run([shutil.which(engine), '-NoProfile', '-NonInteractive', '-Command',
                                   f'. {entry}; $env:DOTS_PROFILE'], cwd=self.home, env=self.env,
                                  capture_output=True, encoding='utf-8', timeout=30)
        with ThreadPoolExecutor(max_workers=4) as workers:
            for result in workers.map(launch, engines * 2):
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, '')
                self.assertEqual(result.stdout.strip(), 'windows')
        self.assertEqual(json.loads(cache.with_suffix('.ps1.json').read_bytes())['digest'],
                         hashlib.sha256(cache.read_bytes()).hexdigest())

    @unittest.skipUnless(os.name == 'nt' and shutil.which('bat'), 'requires native Windows Bat')
    def test_bat_published_theme_and_gcode_in_fresh_shells(self):
        for folder in ('default', 'themes/catppuccin', 'themes/catppuccin-mocha', 'config/bat'):
            shutil.copytree(REPO / folder, self.repo / folder)
        for name in ('dots-theme', 'dots-theme-set'):
            shutil.copy2(REPO / 'bin' / name, self.repo / 'bin' / name)
        (self.repo / '.dots').mkdir()
        for name in ('sources.json', 'files.json'):
            shutil.copy2(REPO / '.dots' / name, self.repo / '.dots' / name)
        bat = Path(shutil.which('bat'))
        shutil.copy2(bat, self.repo / 'bin/bat.exe')
        if bat.with_suffix('.shim').is_file():
            shutil.copy2(bat.with_suffix('.shim'), self.repo / 'bin/bat.shim')
        self.env['PATH'] = os.pathsep.join([str(self.repo / 'bin'), str(Path(sys.executable).parent)])
        dots = literal(self.repo / 'bin/dots.ps1')
        publish = self.run_ps('-Command', f'& {dots} theme set catppuccin-mocha; exit $LASTEXITCODE')
        self.assertEqual(publish.returncode, 0, publish.stdout + publish.stderr)
        sample = self.home / 'sample.nc'
        sample.write_text('G1 X10 Y20\n')
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        generated = literal(self.home / 'state/dots/current/theme/init.ps1')
        for script, interactive in ((entry, False), (entry, True), (generated, False)):
            code = (f'. {script}; if ($env:BAT_THEME -cne "Dots") {{throw "missing bat theme"}}; '
                    'if ("Dots" -cnotin (bat --list-themes --color=never)) {throw "missing Dots cache"}; '
                    'if (-not (bat --list-languages --color=never | Select-String "^gcode:")) {throw "missing gcode"}; '
                    f'bat --style=plain --color=always --paging=never -- {literal(sample)}')
            result = self.run_interactive(code) if interactive else self.run_ps('-Command', code)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('\x1b[', result.stdout)

    def test_cold_environment_preparation_and_warm_cache(self):
        cache = self.home / 'cache/dots/startup/environment.ps1'
        self.assertFalse(cache.exists())
        self.env['PATH'] = str(Path(sys.executable).parent)
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        cold = self.run_ps('-Command', f'. {entry}; $env:DOTS_PROFILE', prepare=False)
        self.assertEqual(cold.returncode, 0, cold.stderr)
        self.assertEqual(cold.stderr, '')
        if os.name == 'nt':
            self.assertEqual(cold.stdout.strip(), 'windows')
        else:
            self.assertIn(cold.stdout.strip(), ('linux', 'wsl'))
        self.assertTrue(cache.is_file())
        before = cache.read_bytes()
        self.assertTrue(before.startswith(b'\xef\xbb\xbf'))
        metadata = json.loads(cache.with_suffix('.ps1.json').read_text())
        self.assertEqual(metadata['digest'], hashlib.sha256(before).hexdigest())
        self.env['PATH'] = str(self.repo / 'bin')
        warm = self.run_ps('-Command',
                           "function Get-Command { throw 'warm environment discovered a tool' }; "
                           f'. {entry}; $env:DOTS_PROFILE', prepare=False)
        self.assertEqual(warm.returncode, 0, warm.stderr)
        self.assertEqual(warm.stderr, '')
        self.assertEqual(warm.stdout, cold.stdout)
        self.assertEqual(cache.read_bytes(), before)

    def run_cache_profile(self, cache, script):
        entry = self.repo / 'shells/powershell/profile.ps1'
        p = self.run_ps('-Command', "$ErrorActionPreference='Stop'; "
                        f"$fixtureCache={literal(cache)}; $fixtureEntry={literal(entry)}; " + script,
                        prepare=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(p.stderr, '')
        return json.loads(p.stdout)

    def test_warm_cache_uses_native_guards_and_detects_a_replaced_input(self):
        cache = self.prepare_environment()
        script = """
function Get-Item { throw 'unexpected provider lookup' }
$ready = . $fixtureCache
@{ready=$ready; applied=[bool]$global:DotsGeneratedPaths} | ConvertTo-Json -Compress
"""
        self.assertEqual(self.run_cache_profile(cache, script), dict(ready=True, applied=True))
        # Preserve both timestamps to check that changing the input's type
        # still invalidates the bundle before it updates the shell.
        source = self.repo / 'lib/dots/shell/settings.tsv'
        stamps = {path: path.stat() for path in (source, source.parent)}
        source.unlink()
        source.mkdir()
        for path, stamp in stamps.items():
            os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        self.assertEqual(self.run_cache_profile(cache, script), dict(ready=False, applied=False))

    def test_editor_default_honors_overrides_and_uses_first_available_without_invocation(self):
        for manifest in (self.repo / 'profiles').glob('*/profile.json'):
            data = json.loads(manifest.read_text())
            del data['environment']['EDITOR']
            manifest.write_text(json.dumps(data))
        self.install_tool_fixture('nano')
        self.install_tool_fixture('code')
        cache = self.prepare_environment()
        result = self.run_cache_profile(cache, """
function Get-Command { throw 'unexpected command discovery' }
$env:EDITOR = 'my editor'
if (-not (. $fixtureCache)) { throw 'initial guard' }
$inherited = $env:EDITOR
$env:EDITOR = $null
if (-not (. $fixtureCache)) { throw 'second guard' }
$native = $env:EDITOR
function nvim { throw 'must not run' }
if (-not (. $fixtureCache)) { throw 'third guard' }
@{inherited=$inherited; native=$native; function=$env:EDITOR; visual=$env:VISUAL} | ConvertTo-Json -Compress
""")
        self.assertEqual(result, dict(inherited='my editor', native='code.cmd' if os.name == 'nt' else 'code',
                                      function='nvim', visual='nvim'))
        self.assertFalse((self.home / 'tool-calls').exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows reader sharing violations')
    def test_transient_cache_read_lock_retries_without_python(self):
        cache = self.prepare_environment()
        init = self.repo / 'lib/dots/shell/init.ps1'
        # Release the handle at the first backoff, independent of process timing.
        retry = next(i for i, line in enumerate(init.read_text().splitlines(), 1)
                     if '[Threading.Thread]::Sleep' in line)
        data = self.run_cache_profile(cache, """
$held = [IO.File]::Open($fixtureCache, 'Open', 'Read', 'None')
$global:retries = 0
try {
    $bp = Set-PSBreakpoint -Script ([Management.Automation.WildcardPattern]::Escape(INIT)) -Line RETRY -Action {
        $global:retries++; $held.Dispose()
    }
    function Get-Command { throw 'unexpected Python discovery' }
    . $fixtureEntry
    @{profile=$env:DOTS_PROFILE; retries=$retries} | ConvertTo-Json -Compress
} finally { $held.Dispose(); if ($bp) { Remove-PSBreakpoint -Breakpoint $bp } }
""".replace('INIT', literal(init)).replace('RETRY', str(retry)))
        self.assertEqual(data, {'profile': 'windows', 'retries': 1})

    @unittest.skipUnless(os.name == 'nt', 'Windows file permissions')
    def test_denied_cache_read_rebuilds_once_without_changing_parent_acl(self):
        startup = self.repo / 'lib/dots/native_startup.py'
        startup.write_text("from pathlib import Path\n"
                           "with Path(__file__).with_suffix('.calls').open('a') as log: log.write('x')\n"
                           + startup.read_text())
        cache = self.prepare_environment()
        self.assertTrue(cache.resolve().is_relative_to(self.home.resolve()))
        self.env['PATH'] = str(Path(sys.executable).parent)
        data = self.run_cache_profile(cache, """
$dir = [IO.Path]::GetDirectoryName($fixtureCache)
$before = (Get-Acl -LiteralPath $dir).Sddl
$original = Get-Acl -LiteralPath $fixtureCache
$denied = Get-Acl -LiteralPath $fixtureCache
$denied.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
    [Security.Principal.WindowsIdentity]::GetCurrent().User, 'ReadData', 'Deny'))
try {
    Set-Acl -LiteralPath $fixtureCache -AclObject $denied
    if (-not [IO.File]::Exists($fixtureCache)) { throw 'fixture must have visible attributes' }
    . $fixtureEntry
    . $fixtureEntry
    @{profile=$env:DOTS_PROFILE; sameAcl=($before -ceq (Get-Acl -LiteralPath $dir).Sddl)} | ConvertTo-Json -Compress
} finally { Set-Acl -LiteralPath $fixtureCache -AclObject $original }
""")
        self.assertEqual(data, {'profile': 'windows', 'sameAcl': True})
        self.assertEqual(startup.with_suffix('.calls').read_text(), 'xx')  # preparation and one repair
        self.assertEqual(json.loads(cache.with_suffix('.ps1.json').read_bytes())['digest'],
                         hashlib.sha256(cache.read_bytes()).hexdigest())

    @unittest.skipUnless(os.name == 'nt', 'Windows file sharing and replacement')
    def test_persistent_cache_lock_keeps_last_good_or_minimal_profile(self):
        cache = self.prepare_environment()
        before = cache.read_bytes()
        for mode in ('no-python', 'reload', 'locked-after-prepare'):
            if mode != 'no-python':
                self.env['PATH'] = str(Path(sys.executable).parent)
            if mode == 'locked-after-prepare':
                # A successful publisher cannot guarantee the next reader
                # will have access. Simulate success with the lock still held.
                startup = self.repo / 'lib/dots/native_startup.py'
                startup.write_text("with open('calls', 'a') as log: log.write('x')\n")
            data = self.run_cache_profile(cache, ('. $fixtureEntry; ' if mode == 'reload' else '') + """
$previous = $global:DotsGeneratedPaths
$PSNativeCommandUseErrorActionPreference = $true
$held = [IO.File]::Open($fixtureCache, 'Open', 'Read', 'None')
try {
    $warnings = @(. $fixtureEntry 3>&1)
    @{message=$warnings[0].Message; count=$warnings.Count; minimal=[bool]$global:dot.state;
      retained=[object]::ReferenceEquals($previous,$global:DotsGeneratedPaths);
      nativePreference=$PSNativeCommandUseErrorActionPreference; profile=$env:DOTS_PROFILE} | ConvertTo-Json -Compress
} finally { $held.Dispose() }
""")
            message = data.pop('message')
            self.assertIn('previous profile environment retained' if mode == 'reload' else 'retaining minimal integration', message)
            self.assertEqual(data, dict(count=1, minimal=True, retained=True, nativePreference=True,
                                        profile='windows' if mode == 'reload' else None))
            self.assertEqual(cache.read_bytes(), before)
            self.assertFalse(list(cache.parent.glob('.*-*')))
        self.assertEqual((self.home / 'calls').read_text(), 'x')

    @unittest.skipUnless(os.name == 'nt', 'Windows reader sharing violations')
    def test_adapter_body_open_errors_are_not_retried_or_hidden(self):
        cache = self.prepare_environment()
        blocked = self.home / 'locked.ps1'
        blocked.write_text("throw 'unreachable'")
        cache.write_text('$global:executions++; . $blocked\n')
        data = self.run_cache_profile(cache, f"$blocked={literal(blocked)}; " + """
$held = [IO.File]::Open($blocked, 'Open', 'Read', 'None')
$global:executions = 0
try {
    try { . $fixtureEntry } catch [Management.Automation.CommandNotFoundException] {
        @{executions=$executions; cause=($_.Exception.InnerException.HResult -band 0xffff)} | ConvertTo-Json -Compress
    }
} finally { $held.Dispose() }
""")
        self.assertEqual(data, {'executions': 1, 'cause': 32})

    def python_guard_environment(self):
        aliases = self.root / 'Microsoft/WindowsApps'
        aliases.mkdir(parents=True, exist_ok=True)
        if os.name == 'nt':
            # Discovery must reject this unexecutable app-execution alias even
            # though it precedes an installed native interpreter on PATH.
            (aliases / 'python3.exe').write_bytes(b'fixture must never execute')
        self.env['PATH'] = os.pathsep.join((str(aliases), str(Path(sys.executable).parent)))
        self.env.update(PYTHON_MANAGER_AUTOMATIC_INSTALL='true', PYLAUNCHER_ALLOW_INSTALL='1',
                        PYLAUNCHER_ALWAYS_INSTALL='1')
        return ("function python3 { throw 'python3 function invoked' }; "
                "function python { throw 'python function invoked' }; ")

    def test_cold_python_discovery_bypasses_aliases_and_restores_acquisition_flags(self):
        shadow = self.python_guard_environment()
        startup = self.repo / 'lib/dots/native_startup.py'
        original = startup.read_text()
        marker = self.home / 'python-guard.json'
        probe = ("import json, os\nfrom pathlib import Path\n"
                 "Path(os.environ['HOME'], 'python-guard.json').write_text(json.dumps("
                 "[os.environ.get('PYTHON_MANAGER_AUTOMATIC_INSTALL'), "
                 "os.environ.get('PYLAUNCHER_ALLOW_INSTALL'), os.environ.get('PYLAUNCHER_ALWAYS_INSTALL')]))\n")
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        for failed in (False, True):
            with self.subTest(failed=failed):
                startup.write_text(probe + ('raise SystemExit(7)\n' if failed else original))
                (self.home / 'cache/dots/startup/environment.ps1').unlink(missing_ok=True)
                p = self.run_ps('-Command', shadow + "$WarningPreference='SilentlyContinue'; "
                    f'. {entry}; ' +
                    "@{manager=$env:PYTHON_MANAGER_AUTOMATIC_INSTALL; "
                    "launcher=$env:PYLAUNCHER_ALLOW_INSTALL; always=$env:PYLAUNCHER_ALWAYS_INSTALL} | ConvertTo-Json -Compress", prepare=False)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(json.loads(marker.read_text()), ['false', None, None])
                self.assertEqual(json.loads(p.stdout), {'manager': 'true', 'launcher': '1', 'always': '1'})

    def test_native_python_call_boundaries_disable_acquisition_and_restore_preferences(self):
        shadow = self.python_guard_environment()
        probe = ("import json, os, sys\n"
                 "print(json.dumps([os.environ.get('PYTHON_MANAGER_AUTOMATIC_INSTALL'), "
                 "os.environ.get('PYLAUNCHER_ALLOW_INSTALL'), os.environ.get('PYLAUNCHER_ALWAYS_INSTALL')]))\nsys.exit(9)\n")
        (self.repo / 'lib/dots/native.py').write_text(probe)
        (self.repo / 'lib/dots/cli.py').write_text(probe)
        (self.repo / 'lib/dots/clipboard.py').write_text('import sys\nsys.stdin.read()\n' + probe)
        (self.repo / 'lib/dots/profile_config.py').write_text(
            "import os\nprint('__help.tagline\\t' + os.environ.get('PYTHON_MANAGER_AUTOMATIC_INSTALL', '') "
            "+ '|' + os.environ.get('PYLAUNCHER_ALLOW_INSTALL', '') + '|' + os.environ.get('PYLAUNCHER_ALWAYS_INSTALL', ''))\n")
        code = shadow + f'''
. {literal(self.repo / 'lib/dots/files/entry.ps1')}
$entry=Invoke-DotsFiles $env:DOTS cli @() @{{}} {literal(sys.executable)}; $entryCode=$script:DotsFilesExitCode
. {literal(self.repo / 'lib/dots/help-style.ps1')}
$help=Get-DotsHelpPreferences $env:DOTS
. {literal(self.repo / 'lib/dots/shell/keys.ps1')}
$keys=dots keys; $keysCode=$LASTEXITCODE
. {literal(self.repo / 'lib/dots/clipboard.ps1')}
$clipboard=Invoke-DotsClipboard $env:DOTS cpy @() @('owned input') $true; $clipboardCode=$LASTEXITCODE
@{{entry=$entry; entryCode=$entryCode; help=$help.tagline; keys=$keys; keysCode=$keysCode;
 clipboard=$clipboard; clipboardCode=$clipboardCode; manager=$env:PYTHON_MANAGER_AUTOMATIC_INSTALL;
 launcher=$env:PYLAUNCHER_ALLOW_INSTALL; always=$env:PYLAUNCHER_ALWAYS_INSTALL}} | ConvertTo-Json -Compress
'''
        p = self.run_ps('-Command', code, prepare=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        for key in ('entry', 'keys', 'clipboard'):
            self.assertIsInstance(result[key], str, (key, result[key]))
            self.assertEqual(json.loads(result[key]), ['false', None, None], key)
            self.assertEqual(result[key + 'Code'], 9, key)
        self.assertEqual(result['help'], 'false||')
        self.assertEqual(result['manager'], 'true')
        self.assertEqual(result['launcher'], '1')
        self.assertEqual(result['always'], '1')

    def test_help_preferences_fail_without_hiding_basic_help(self):
        shadow = self.python_guard_environment()
        (self.repo / 'lib/dots/profile_config.py').write_text(
            "import sys\nprint('fixture runtime unavailable', file=sys.stderr)\nraise SystemExit(7)\n")
        adapter = literal(self.repo / 'lib/dots/help-style.ps1')
        p = self.run_ps('-Command', shadow + f'. {adapter}; ' +
            "$preferences=Get-DotsHelpPreferences $env:DOTS; "
            "@{tagline=$preferences.tagline; manager=$env:PYTHON_MANAGER_AUTOMATIC_INSTALL; "
            "launcher=$env:PYLAUNCHER_ALLOW_INSTALL; always=$env:PYLAUNCHER_ALWAYS_INSTALL} | ConvertTo-Json -Compress", prepare=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, '')
        self.assertEqual(json.loads(p.stdout), {'tagline': 'Manage your dotfiles and more...',
                                              'manager': 'true', 'launcher': '1', 'always': '1'})
        p = self.run_ps('-File', str(self.repo / 'bin/dots.ps1'), '--help', prepare=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, '')
        self.assertIn('Manage your dotfiles and more...', p.stdout)

    def test_bootstrap_warm_avoids_discovery_and_cold_disables_acquisition(self):
        shadow = self.python_guard_environment()
        shutil.copytree(REPO / 'shells/bootstrap', self.repo / 'shells/bootstrap')
        generated = subprocess.run([sys.executable, '-B',
            str(self.repo / 'lib/dots/bootstrap_snippet.py'), 'powershell'],
            env=self.env, capture_output=True, encoding='utf-8', timeout=30)
        self.assertEqual(generated.returncode, 0, generated.stderr)
        (self.repo / 'shells/powershell/profile.ps1').write_text('$global:bootstrapLoaded=$true\n')
        self.env['DOTS_BOOTSTRAP_DIR'] = str(self.repo)
        warm = self.run_ps('-Command', "function Get-Command { throw 'warm bootstrap probed Python' }; "
            + generated.stdout + '\n$global:bootstrapLoaded', prepare=False)
        self.assertEqual(warm.returncode, 0, warm.stderr)
        self.assertEqual(warm.stdout.strip(), 'True')
        self.assertFalse((self.home / 'bootstrap-guard.json').exists())
        self.env['DOTS_BOOTSTRAP_DIR'] = str(self.root / 'missing checkout')
        cold = self.run_ps('-Command', shadow + generated.stdout +
            '\n@{manager=$env:PYTHON_MANAGER_AUTOMATIC_INSTALL; launcher=$env:PYLAUNCHER_ALLOW_INSTALL; always=$env:PYLAUNCHER_ALWAYS_INSTALL} | ConvertTo-Json -Compress',
            prepare=False)
        self.assertEqual(cold.returncode, 0, cold.stderr)
        self.assertFalse((self.home / 'bootstrap-guard.json').exists())
        self.assertEqual(json.loads(cold.stdout), {'manager': 'true', 'launcher': '1', 'always': '1'})
        self.assertFalse((self.root / 'missing checkout').exists())

    def test_help_styles_and_undecorated_hook(self):
        adapter = str(self.repo / 'bin/dots.ps1')
        rich = self.run_ps('-File', adapter, '--color=always', '--icons=never', '--help')
        self.assertEqual(rich.returncode, 0, rich.stderr)
        self.assertIn('Manage your dotfiles and more...', rich.stdout)
        self.assertIn('\x1b', rich.stdout)
        plain = self.run_ps('-File', adapter, '--color=never', '--icons=never', '--help')
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertNotIn('\x1b', plain.stdout + plain.stderr)
        original = self.run_ps('-File', adapter, 'init', 'powershell')
        forced = self.run_ps('-File', adapter, '--color=always', '--icons=always', 'init', 'powershell')
        self.assertEqual(forced.returncode, 0, forced.stderr)
        self.assertEqual(forced.stdout, original.stdout)
        self.assertNotIn('\x1b', forced.stdout)

    def test_theme_shortcut_completion_mapping_and_retirement(self):
        registry = self.home/'state/dots/themes/commands/current'
        registry.mkdir(parents=True)
        (registry/'names').write_text('fixturepalette-theme\n')
        (registry/'map.tsv').write_text('fixturepalette-theme\tfixturepalette\n')
        (self.repo/'bin/dots.ps1').write_text("$args | ConvertTo-Json -Compress | Set-Content -LiteralPath (Join-Path $env:HOME 'completion.json')\n\"candidate`tblue`tBlue\"\n")
        code = r'''
$adapter = Join-Path $env:DOTS 'lib/dots/completion/powershell'
. ([scriptblock]::Create([IO.File]::ReadAllText($adapter)))
$line = 'fixturepalette-theme.ps1 bl'
$tokens = $null; $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseInput($line, [ref]$tokens, [ref]$errors)
$commandAst = $ast.EndBlock.Statements[0].PipelineElements[0]
$global:LASTEXITCODE = 17
$rows = @(& $dotsCompleter 'bl' $commandAst $line.Length)
if ($rows.Count -ne 1 -or $rows[0].CompletionText -ne 'blue' -or $global:LASTEXITCODE -ne 17) { exit 11 }
$forwarded = Get-Content -Raw -LiteralPath (Join-Path $env:HOME 'completion.json') | ConvertFrom-Json
if (($forwarded -join '|') -ne '__complete|--display-types|theme|fixturepalette|bl') { exit 12 }
$registry = Join-Path $env:XDG_STATE_HOME 'dots/themes/commands/current'
[IO.File]::WriteAllText((Join-Path $registry 'map.tsv'), '')
[IO.File]::WriteAllText((Join-Path $registry 'names'), '')
. ([scriptblock]::Create([IO.File]::ReadAllText($adapter)))
if (@(& $dotsCompleter 'bl' $commandAst $line.Length).Count -ne 0) { exit 13 }
if ($dotsNewCompletionNames.Count -ne 0) { exit 14 }
# Old generations without maps use exact identity names, including -theme.
Remove-Item -LiteralPath (Join-Path $registry 'map.tsv')
[IO.File]::WriteAllText((Join-Path $registry 'names'), "fixturepalette-theme`n")
. ([scriptblock]::Create([IO.File]::ReadAllText($adapter)))
$null = @(& $dotsCompleter 'bl' $commandAst $line.Length)
$forwarded = Get-Content -Raw -LiteralPath (Join-Path $env:HOME 'completion.json') | ConvertFrom-Json
if (($forwarded -join '|') -ne '__complete|--display-types|theme|fixturepalette-theme|bl') { exit 15 }
'''
        result = self.run_ps('-Command', code)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_generator_and_environment_without_bash(self):
        # Prove noninteractive initialization never evaluates the interactive body.
        (self.repo / 'shells/powershell/helpers.ps1').write_text("throw 'interactive body ran'\n")
        self.env['DOTCONFIG'] = str(self.home / 'override')
        adapter = literal(self.repo / 'bin/dots.ps1')
        code = (f'$hook = & {adapter} init powershell; '
                'if (-not $?) { exit 1 }; '
                '$hook | Out-String | Invoke-Expression; '
                '$hook | Out-String | Invoke-Expression; '
                '@{root=$env:DOTS; config=$env:DOTCONFIG; path=$env:PATH} | ConvertTo-Json -Compress')
        p = self.run_ps('-Command', code)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, '')
        result = json.loads(p.stdout)
        self.assertEqual(result['root'], str(self.repo))
        self.assertEqual(result['config'], str(self.repo / 'config'))
        entries = result['path'].split(os.pathsep)
        for directory in ('bin', 'scripts'):
            self.assertEqual(entries.count(str(self.repo / directory)), 1)
        self.assertNotIn(str(self.repo / 'local/bin'), entries)
        self.assertLess(entries.index(str(self.repo / 'bin')), entries.index(str(self.repo / 'scripts')))

    def test_missing_loader_emits_no_code(self):
        adapter = str(self.repo / 'bin/dots.ps1')
        # A missing selected loader must fail before emitting generated code.
        (self.repo / 'lib/dots/shell/init.ps1').unlink()
        p = self.run_ps('-File', adapter, 'init')
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertEqual(p.stdout, '')


    def test_profile_links_and_relocation(self):
        (self.repo / 'shells/powershell/helpers.ps1').write_text("throw 'interactive body ran'\n")
        profile = self.repo / 'shells/powershell/Microsoft.PowerShell_profile.ps1'
        link = self.home / 'linked-profile.ps1'
        try:
            link.symlink_to(profile)
        except OSError as error:
            self.skipTest('Filesystem symlink capability unavailable: ' + str(error))
        relative = self.home / 'relative-profile.ps1'
        relative.symlink_to('linked-profile.ps1')
        all_hosts = self.home / 'profile.ps1'
        all_hosts.symlink_to(profile.parent / 'profile.ps1')
        directory = self.home / 'linked-directory'
        directory.symlink_to(profile.parent, target_is_directory=True)
        for entry in (all_hosts, profile, link, relative, directory / profile.name):
            with self.subTest(entry=entry):
                self.env['DOTS'] = str(self.root / 'wrong checkout')
                self.env['DOTCONFIG'] = str(self.root / 'wrong config')
                code = ('. ' + literal(entry) + '; . ' + literal(entry) + '; '
                        '@{root=$env:DOTS; config=$env:DOTCONFIG; shell=$env:PWSH; cwd=(Get-Location).Path} | ConvertTo-Json -Compress')
                p = self.run_ps('-Command', code)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(p.stderr, '')
                result = json.loads(p.stdout)
                self.assertEqual(result['root'], str(self.repo))
                self.assertEqual(result['config'], str(self.repo / 'config'))
                self.assertEqual(result['shell'], str(profile.parent))
                self.assertEqual(result['cwd'], str(self.home))
        moved = self.root / 'moved checkout'
        self.repo.rename(moved)
        self.repo = moved
        link.unlink()
        link.symlink_to(moved / 'shells/powershell' / profile.name)
        p = self.run_ps('-Command', '. ' + literal(relative) + '; $env:DOTS')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.strip(), str(moved))

    def test_missing_checkout_returns_error(self):
        (self.repo / 'bin/dots.ps1').unlink()
        p = self.run_ps('-Command', '. ' + literal(self.repo / 'shells/powershell/Microsoft.PowerShell_profile.ps1'))
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(p.stdout, '')
        self.assertIn('checkout layout', p.stderr)

    def run_interactive(self, code):
        self.prepare_environment()
        # -NoExit exercises the interactive loader; explicit exit avoids a REPL.
        # Redirected input keeps PSReadLine out of these deterministic checks.
        return subprocess.run([PWSH, '-NoProfile', '-NoLogo', '-NoExit', '-Command',
            "$PROFILE.CurrentUserAllHosts=" + literal(self.home / "Documents" / "profile.ps1") + "; " +
            "$ErrorActionPreference='Stop'; try { " + code +
            " } catch { [Console]::Error.WriteLine($_); exit 1 }; exit 0"],
            cwd=self.home, env=self.env, input='', encoding='utf-8',
            capture_output=True, timeout=30)

    def test_escape_variable_case_alias_and_readonly_reload(self):
        self.env.update(DOTS=str(self.repo), DOTS_INIT_THEME='0', DOTS_INIT_COLORS='0',
                        DOTS_INIT_COMMANDS='0', DOTS_INIT_COMPLETION='0')
        entry = literal(self.repo / 'lib/dots/shell/init.ps1')
        # The generated owned cache supplies settings without Python on PATH.
        p = self.run_interactive(
            f". {entry}; [Console]::Write($esc + '|' + $ESC + '|'); "
            "Set-Variable -Name esc -Scope Global -Option ReadOnly; "
            f". {entry}; [Console]::Write($esc + '|' + $ESC + '|')")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.encode(), b'\x1b|' * 4)

    def test_profile_hooks_surround_shared_personal_configuration(self):
        for platform in ('windows', 'linux', 'wsl'):
            directory = self.repo/'profiles'/platform/'shells'
            directory.mkdir()
            (directory/'init.ps1').write_text(f"$global:DotsStages += ',init-{platform}'\n")
            (directory/'local.ps1').write_text(f"$global:DotsStages += ',local-{platform}'\n")
            (directory/'powershell').mkdir()
            (directory/'powershell/local.ps1').write_text(f"$global:DotsStages += ',shell-{platform}'\n")
        (self.repo/'shells/powershell/helpers.ps1').write_text("$global:DotsStages += ',shared'\n")
        entry = literal(self.repo/'shells/powershell/profile.ps1')
        p = self.run_interactive(f". {entry}; [Console]::Write($env:DOTS_PROFILE_LAYERS + '|' + $global:DotsStages)")
        self.assertEqual(p.returncode, 0, p.stderr)
        layers, stages = p.stdout.split('|')
        names = layers.split()
        self.assertTrue(names)
        self.assertEqual(stages.split(',')[1:], [
            *('init-' + name for name in names), 'shared',
            *(stage + name for stage in ('shell-', 'local-') for name in names)])

    def test_shortcut_reload_preserves_user_functions_and_toggles_owned_names(self):
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        code = r"""
function global:.d { 'mine' }
$env:DOTS_INIT_ALIASES='0'
. ENTRY
$names = '.ds','.ln','whch','rlp','path'
function Get-LoadedShortcuts { @($names | Where-Object { Test-Path ('Function:\' + $_) }).Count }
$before = Get-LoadedShortcuts
$env:DOTS_INIT_ALIASES='1'
. ENTRY
$after = Get-LoadedShortcuts
function global:.ds { 'changed' }
$env:DOTS_INIT_ALIASES='0'
. ENTRY
@{before=$before; after=$after; remaining=(Get-LoadedShortcuts); d=(.d); ds=(.ds)} | ConvertTo-Json -Compress
"""
        p = self.run_interactive(code.replace('ENTRY', entry))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), dict(before=0, after=5, remaining=1, d='mine', ds='changed'))

    def test_tracked_profile_selects_tools_and_preserves_user_prompt_and_commands(self):
        for platform in ('windows', 'linux', 'wsl'):
            directory = self.repo / 'profiles' / platform / 'shells/powershell'
            directory.mkdir(parents=True)
            (directory / 'local.ps1').write_text("""
$DotsPowerShellTools = @('starship', 'zoxide', 'icons', 'mise')
function global:prompt { 'local' }
function global:mise { 'own-mise' }
function global:z { 'own-z' }
""")
        for name in ('starship', 'zoxide', 'icons', 'mise'):
            self.install_tool_fixture(name)
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        p = self.run_interactive("""
function Import-Module { throw 'unexpected module startup' }
function global:mygit { 'own-g' }
Set-Alias g mygit
. ENTRY
. ENTRY
@{ran=$global:toolActive; text=(prompt); g=(g); z=(z); mise=(mise)} | ConvertTo-Json -Compress
""".replace('ENTRY', entry))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual((self.home / 'tool-calls').read_text().splitlines(), ['zoxide init powershell --no-cmd'])
        self.assertEqual(json.loads(p.stdout), dict(ran=True, text='local', g='own-g', z='own-z', mise='own-mise'))

    def test_profile_loads_every_tracked_layer_before_legacy_local_overrides(self):
        dirs = [self.repo / 'profiles' / name / 'shells' for name in ('parent', 'child')]
        for directory in dirs:
            (directory / 'powershell').mkdir(parents=True)
            for stage in ('init.ps1', 'powershell/local.ps1', 'local.ps1'):
                (directory / stage).write_text(f"$global:stages += '{directory.parent.name}/{stage}'\n")
        (self.repo / 'shells/powershell/helpers.ps1').write_text("$global:stages += 'shared'\n")
        p = self.run_ps('-Command',
            "$ErrorActionPreference='Stop'; function Write-DotsDebugEvent {}; "
            "$env:PWSH=Join-Path $env:DOTS 'shells/powershell'; $DotsPowerShellTools=@(); "
            "$PROFILE.CurrentUserAllHosts=" + literal(self.home / 'profile.ps1') + "; "
            "$global:stages=@(); $global:DotsProfileShellDirs=@(" +
            ','.join(map(literal, dirs)) + "); . " + literal(self.repo / 'lib/dots/shell/profile.ps1') +
            "; $global:stages | ConvertTo-Json -Compress", prepare=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), [
            'parent/init.ps1', 'child/init.ps1', 'shared',
            'parent/powershell/local.ps1', 'child/powershell/local.ps1',
            'parent/local.ps1', 'child/local.ps1'])

    def test_missing_python_in_a_script_never_runs_the_installer(self):
        marker = self.home / 'installer ran'
        (self.repo / 'install.ps1').write_text(f"Set-Content -LiteralPath {literal(marker)} -Value 'unexpected'\n")
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        p = self.run_ps('-Command', f'. {entry}', prepare=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('preparation unavailable', p.stdout + p.stderr)
        self.assertFalse(marker.exists())

    def test_history_helper_only_runs_its_script_on_request(self):
        history = self.repo / 'shells/powershell/Scripts/Remove-DuplicatePSReadlineHistory.ps1'
        history.write_text("$global:historyCalls += 1\n")
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        p = self.run_interactive(
            f"$global:historyCalls=0; . {entry}; . {entry}; $before=$global:historyCalls; "
            "fixhistory; Remove-DuplicatePSReadlineHistory; "
            "@{before=$before; after=$global:historyCalls} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), dict(before=0, after=2))

    def test_late_path_cleanup_keeps_first_spelling_and_order(self):
        first_dir = self.home / 'bin [α]'
        first_dir.mkdir()
        first = str(first_dir) + os.sep
        (self.home / 'relative-bin').mkdir()
        (self.home / 'plain-file').touch()
        entries = [first, 'missing-bin', 'relative-bin', str(first_dir), '', 'plain-file',
                   '.' + os.sep + 'relative-bin', 'relative-bin']
        expected = [first, 'relative-bin', '.' + os.sep + 'relative-bin']
        link = self.home / 'linked-bin'
        try:
            link.symlink_to(first_dir, target_is_directory=True)
        except OSError as error:
            if os.name != 'nt' or getattr(error, 'winerror', None) != 1314:
                raise
        else:
            (self.home / 'broken-link').symlink_to(self.home/'missing-bin', target_is_directory=True)
            entries.extend(['linked-bin', 'broken-link', 'linked-bin'])
            expected.append('linked-bin')
        if os.name == 'nt':
            entries.append(str(first_dir).upper().replace('\\', '/'))
        self.env['FIXTURE_PATH'] = os.pathsep.join(entries)
        for platform in ('windows', 'linux', 'wsl'):
            folder = self.repo/'profiles'/platform/'shells'
            folder.mkdir()
            (folder/'local.ps1').write_text('$env:PATH = $env:FIXTURE_PATH\n')
        (self.repo/'shells/powershell/helpers.ps1').write_text('')
        entry = literal(self.repo/'shells/powershell/profile.ps1')
        result = self.run_interactive(f'. {entry}; [Console]::Write($env:PATH)')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.split(os.pathsep), expected)

    def test_lean_startup_and_repeat_preserve_prompt_exit_and_paths(self):
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        p = self.run_interactive(
            "function Get-Command { throw 'unexpected startup discovery' }; "
            "function Get-Module { throw 'startup module discovery' }; "
            "function Import-Module { throw 'startup optional import' }; "
            f". {entry}; $first=$env:PATH; $wrapper=(Get-Item Function:prompt).ScriptBlock.ToString(); "
            f". {entry}; $global:LASTEXITCODE=37; $text=prompt; "
            "@{text=$text; code=$LASTEXITCODE; samePath=($first -eq $env:PATH); "
            "samePrompt=($wrapper -eq (Get-Item Function:prompt).ScriptBlock.ToString()); "
            "wrapped=($wrapper -match 'Update-DotsTheme'); "
            "ready=$global:_DotsLeanPowerShellReady; alias=(Get-Alias ls).Definition; "
            "tools=$global:_DotsOptionalFeatures.Count} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, '')
        result = json.loads(p.stdout)
        self.assertEqual(result['code'], 37)
        self.assertEqual(result['text'], '[' + str(self.home) + '] $ ')
        for key in ('samePath', 'samePrompt', 'wrapped', 'ready'):
            self.assertTrue(result[key], key)
        self.assertEqual(result['alias'], 'Invoke-eza')
        self.assertEqual(result['tools'], 0)

    def test_default_providers_activate_once_in_order(self):
        self.install_tool_fixture('starship', 'function global:prompt { "fixture> " }')
        for name in ('zoxide', 'direnv', 'mise', 'atuin', 'tv'):
            self.install_tool_fixture(name)
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        p = self.run_interactive(f'. {entry}; . {entry}; '
            "@{prompt=(prompt); direnv=($PSVersionTable.PSVersion -ge [version]'7.2')} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertEqual(data['prompt'], 'fixture> ')
        expected = ['starship init powershell --print-full-init', 'zoxide init powershell', 'mise activate pwsh']
        if data['direnv']:
            expected.insert(2, 'direnv hook pwsh')
        self.assertEqual((self.home / 'tool-calls').read_text().splitlines(), expected)

    @unittest.skipUnless(os.name == 'nt', 'mise installs this provider on Windows')
    def test_installed_mise_completion_registers_once_at_startup(self):
        provider = Path(self.env['LOCALAPPDATA']) / 'PowerShell/completions/mise.ps1'
        provider.parent.mkdir(parents=True)
        provider.write_text(
            "$global:MiseProviderLoads += 1\n"
            "Register-ArgumentCompleter -Native -CommandName mise -ScriptBlock { 'install' }\n")
        (self.repo / 'bin/mise.cmd').write_text('@exit /b 1\n')
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        p = self.run_interactive(
            f"$DotsPowerShellTools=@(); . {entry}; . {entry}; "
            "@{loads=$global:MiseProviderLoads; "
            "matches=@((TabExpansion2 'mise ins' 8).CompletionMatches.CompletionText)} "
            "| ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), dict(loads=1, matches=['install']))

    @unittest.skipUnless(os.name == 'nt', 'uses a Windows mise command fixture')
    def test_mise_completion_preserves_cursor_context(self):
        # Keep the affected usage-argv header and line extraction verbatim.
        source = """# @generated by usage-argv for `mise __complete_word__ --shell powershell`
Register-ArgumentCompleter -Native -CommandName 'mise' -ScriptBlock {
    param($wordToComplete, $commandAst, $cursorPosition)
    $extent = $commandAst.Extent
    $offset = $cursorPosition - $extent.StartOffset
    if ($offset -lt 0) { $offset = 0 }
    if ($offset -gt $extent.Text.Length) { $offset = $extent.Text.Length }
    $line = $extent.Text.Substring(0, $offset)
    switch -CaseSensitive ($line) {
        'mise ' { 'install' }
        'mise -' { '--help' }
        'mise --h' { '--help' }
        'mise ins' { 'install' }
        'mise tasks ' { 'ls' }
        'mise use "two words"  ' { 'tool' }
    }
}
"""
        installed = Path(self.env['LOCALAPPDATA']) / 'PowerShell/completions/mise.ps1'
        installed.parent.mkdir(parents=True)
        (self.repo / 'bin/provider.ps1').write_text(source)
        (self.repo / 'bin/mise.cmd').write_text(
            '@echo off\nif "%1 %2"=="completion powershell" type "%~dp0provider.ps1"\n')
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        loader = literal(self.repo / 'shells/powershell/host-completion.ps1')
        cases = [('mise ', 5, 'install'), ('mise --h', 8, '--help'),
                 ('mise ins', 8, 'install'), ('mise tasks ', 11, 'ls'),
                 ('echo x | mise ', 14, 'install'), ('echo x; mise ', 13, 'install'),
                 ('mise insZZ', 8, 'install'), ('mise use "two words"  ', 22, 'tool')]
        # Windows PowerShell 5.1 does not dispatch a bare dash to native completers.
        if Path(PWSH).name.lower() != 'powershell.exe':
            cases.append(('mise -', 6, '--help'))
        for route in ('generated', 'installed'):
            with self.subTest(route=route):
                if route == 'installed':
                    installed.write_text(source)
                code = [f'$DotsPowerShellTools=@(); . {entry}']
                for line, position, expected in cases:
                    code.extend([f'& {loader} -Line {literal(line)} -Cursor {position}',
                                 f'$matches = (TabExpansion2 {literal(line)} {position}).CompletionMatches',
                                 f'if (($matches.CompletionText -join ",") -cne {literal(expected)}) '
                                 f'{{ throw ("Wrong matches for " + {literal(line)} + ": " + $matches) }}'])
                expected_route = 'existing' if route == 'installed' else 'loaded'
                code.append(f"if ($global:_DotsHostCompletionProviders['mise'] -cne '{expected_route}') "
                            "{ throw ('Unexpected mise route: ' + $global:_DotsHostCompletionProviders['mise']) }")
                p = self.run_interactive('; '.join(code))
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_mise_shim_precedence_and_reload(self):
        shims = self.home / 'mise shims ü'
        inherited = self.home / 'other executables'
        for directory in (shims, inherited):
            directory.mkdir()
            (directory / 'dots-shim-probe.ps1').write_text("'fixture probe'")
        duplicate = str(shims) + os.sep
        if os.name == 'nt':
            duplicate = duplicate.upper()
        self.env.update(MISE_SHIMS_DIR=str(shims),
                        PATH=os.pathsep.join((str(inherited), duplicate, self.env['PATH'])))
        profile_bin = self.repo / 'profiles' / ('windows' if os.name == 'nt' else 'linux') / 'bin'
        profile_bin.mkdir()
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        p = self.run_ps('-Command', f'. {entry}; $first = $env:PATH; . {entry}; '
                        "@{path=$env:PATH; stable=($first -ceq $env:PATH); "
                        "resolved=(Get-Command dots-shim-probe.ps1).Source} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, '')
        result = json.loads(p.stdout)
        paths = result['path'].split(os.pathsep)
        self.assertTrue(result['stable'])
        self.assertEqual(Path(result['resolved']).parent, shims)
        self.assertEqual([os.path.normcase(os.path.normpath(path)) for path in paths].count(
            os.path.normcase(str(shims))), 1)
        self.assertLess(paths.index(str(profile_bin)), paths.index(str(shims)))
        self.assertLess(paths.index(str(shims)), paths.index(str(inherited)))
        active = self.home / 'mise active tool'
        active.mkdir()
        (active / 'dots-shim-probe.ps1').write_text("'active tool'")
        self.env.update(MISE_SHELL='pwsh', __MISE_ORIG_PATH=self.env['PATH'])
        for inherited_paths in ((active, shims, inherited), (active, inherited)):
            self.env['PATH'] = os.pathsep.join(map(str, inherited_paths))
            p = self.run_ps('-Command', f'. {entry}; . {entry}; $env:PATH')
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(p.stderr, '')
            paths = p.stdout.strip().split(os.pathsep)
            self.assertLess(paths.index(str(active)), paths.index(str(shims)))
            self.assertLess(paths.index(str(shims)), paths.index(str(inherited)))

    def test_noninteractive_profile_does_not_load_helpers(self):
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        p = self.run_ps('-Command', f'. {entry}; '
                        "if (Test-Path Function:Invoke-DotsFuzzyCompletion) { exit 1 }; $env:DOTS")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, '')
        self.assertEqual(p.stdout.strip(), str(self.repo))

    @unittest.skipUnless(sys.stdin.isatty() and sys.stdout.isatty(), 'requires an interactive console')
    def test_console_vi_cursor_modes_and_prompt_restore(self):
        self.prepare_environment()
        if Path(PWSH).name.lower() == 'powershell.exe':
            modules = Path(os.environ['ProgramFiles']) / 'WindowsPowerShell/Modules'
            self.env['PSModulePath'] += os.pathsep + str(modules)
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        code = f"""
            $ErrorActionPreference = 'Stop'
            $PROFILE.CurrentUserAllHosts = {literal(self.home / 'Documents/profile.ps1')}
            try {{
                . {entry}
                $options = Get-PSReadLineOption
                if ($options.EditMode -ne 'Vi' -or $options.ViModeIndicator -ne 'Script') {{
                    throw 'Missing Vi mode indicator'
                }}
                $writer = New-Object IO.StringWriter
                $original = [Console]::Out
                try {{
                    [Console]::SetOut($writer)
                    & $options.ViModeChangeHandler Command
                    & $options.ViModeChangeHandler Insert
                    & $options.ViModeChangeHandler Command
                    $null = prompt
                }} finally {{ [Console]::SetOut($original) }}
                $esc = [char]27
                if ($writer.ToString() -ne "${{esc}}[2 q${{esc}}[6 q${{esc}}[2 q${{esc}}[6 q") {{
                    throw 'Unexpected terminal cursor sequence'
                }}
            }} catch {{ [Console]::Error.WriteLine($_); exit 1 }}
            exit 0
        """
        result = subprocess.run([PWSH, '-NoProfile', '-NoLogo', '-NoExit', '-Command', code],
                                cwd=self.home, env=self.env, stderr=subprocess.PIPE,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(sys.stdin.isatty() and sys.stdout.isatty(), 'requires an interactive console')
    def test_console_tab_and_alt_f_use_lazy_fuzzy_completion(self):
        self.prepare_environment()
        if Path(PWSH).name.lower() == 'powershell.exe':
            # Desktop ships PSReadLine under Program Files, outside PSHOME.
            system_modules = Path(os.environ['ProgramFiles']) / 'WindowsPowerShell/Modules'
            self.env['PSModulePath'] += os.pathsep + str(system_modules)
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        code = f"""
            $ErrorActionPreference = 'Stop'
            $PROFILE.CurrentUserAllHosts = {literal(self.home / 'Documents/profile.ps1')}
            try {{
                . {entry}
                if (Get-Module PSFzf) {{ throw 'PSFzf loaded during startup' }}
                $bindings = Get-PSReadLineKeyHandler -Bound |
                    Where-Object Function -eq 'DotsFuzzyCompletion'
                foreach ($key in 'Tab', 'Alt+f') {{
                    if ($key -notin $bindings.Key) {{ throw "Missing fuzzy binding for $key" }}
                }}
            }} catch {{ [Console]::Error.WriteLine($_); exit 1 }}
            exit 0
        """
        result = subprocess.run([PWSH, '-NoProfile', '-NoLogo', '-NoExit', '-Command', code],
                                cwd=self.home, env=self.env, stderr=subprocess.PIPE,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(os.name == 'nt', 'checks native Windows path insertion')
    def test_fuzzy_completion_selection_and_cancel(self):
        for name in ('blue jay.txt', 'blue owl.txt'):
            (self.home / name).touch()
        (self.home / 'blue folder').mkdir()
        helpers = literal(self.repo / 'shells/powershell/helpers.ps1')
        code = r"""
Add-Type @'
namespace Microsoft.PowerShell {
    public class PSConsoleReadLine {
        public static string Line = "Get-Item 'blu' -Force";
        public static int Cursor = 13;
        public static void SetCursorPosition(int position) { Cursor = position; }
        public static void GetBufferState(ref string line, ref int cursor) {
            line = Line;
            cursor = Cursor;
        }
        public static void Replace(int start, int count, string text) {
            Line = Line.Remove(start, count).Insert(start, text);
        }
    }
}
'@
function Get-Command { 'Invoke-FixtureFzf' }
function Invoke-FixtureFzf {
    $global:LASTEXITCODE = $global:PickerExit
    if ($global:PickerExit -eq 0) {
        'jay'
        $input | Where-Object { $_ -like '*jay.txt*' }
    }
}
$global:LASTEXITCODE = 17
$original = [Microsoft.PowerShell.PSConsoleReadLine]::Line
$global:PickerExit = 130
Invoke-DotsFuzzyCompletion
if ([Microsoft.PowerShell.PSConsoleReadLine]::Line -ne $original -or $LASTEXITCODE -ne 17) { exit 1 }
$global:PickerExit = 0
Invoke-DotsFuzzyCompletion
if ([Microsoft.PowerShell.PSConsoleReadLine]::Line -ne "Get-Item '.\blue jay.txt' -Force" -or
    $LASTEXITCODE -ne 17) { exit 2 }
[Microsoft.PowerShell.PSConsoleReadLine]::Line = "Get-Item 'blue f' -Force"
[Microsoft.PowerShell.PSConsoleReadLine]::Cursor = 16
Invoke-DotsFuzzyCompletion
$line = [Microsoft.PowerShell.PSConsoleReadLine]::Line
if ($line -ne "Get-Item '.\blue folder\' -Force" -or
    $line[[Microsoft.PowerShell.PSConsoleReadLine]::Cursor] -ne "'") { exit 3 }
"""
        result = self.run_ps('-Command', f". {helpers}\n" + code, prepare=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_blastoff_path_default_and_explicit_override(self):
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        for override in (None, str(self.home / 'my blastoff')):
            if override:
                self.env['BLASTOFF_HOME'] = override
            p = self.run_ps('-Command', f'. {entry}; $env:BLASTOFF_HOME')
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(p.stdout.strip(), override or str(self.repo / 'config/blastoff'))

    def test_core_only_features_refuse_desktop_before_import(self):
        optional = literal(self.repo / 'shells/powershell/optional.ps1')
        p = self.run_ps('-Command',
            "if ($PSEdition -eq 'Core') { exit 0 }; "
            "function Import-Module { throw 'IMPORT MUST NOT RUN' }; "
            f"foreach ($feature in 'command-not-found') {{ try {{ . {optional} $feature; exit 1 }} "
            "catch { if ($_.Exception.Message -notlike '*requires PowerShell Core*') { exit 2 } } }; exit 0")
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_optional_blastoff_uses_bundled_launcher_without_module_import(self):
        optional = literal(self.repo / 'shells/powershell/optional.ps1')
        launcher = self.repo / 'bin/blastoff.ps1'
        launcher.parent.mkdir(exist_ok=True)
        launcher.write_text("$args | ConvertTo-Json -Compress; exit 23\n")
        p = self.run_ps('-Command',
            "function Import-Module { throw 'IMPORT MUST NOT RUN' }; "
            f". {optional} blastoff; blastoff 'two words' ''; if ($LASTEXITCODE -ne 23) {{ exit 1 }}; exit 0")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), ['two words', ''])

    def test_automatic_starship_failure_keeps_plain_prompt(self):
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        self.install_tool_fixture('starship')
        self.env['DOTS_TEST_FAIL_TOOL'] = 'starship'
        p = self.run_interactive(
            f"$DotsPowerShellTools=@('starship'); . {entry}; "
            "if ($global:badCodeRan) { throw 'failed provider output ran' }; "
            "$text=prompt; if ($text -ne ('['+$PWD.Path+'] $ ')) { throw 'lost fallback' }")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('Initialization failed: starship', p.stdout)

    def test_installed_tools_load_once_and_preserve_navigation_and_prompt(self):
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        for name in ('zoxide', 'mise'):
            if os.name == 'nt':
                (self.repo / 'bin' / (name + '.cmd')).write_text(
                    "@echo off\necho $global:HookCalls += '," + name + " %*'\nexit /b 0\n")
            else:
                path = self.repo / 'bin' / name
                path.write_text("#!/bin/sh\nprintf \"\\$global:HookCalls += '," + name + " %s'\\n\" \"$*\"\n")
                path.chmod(0o755)
        for selected, expected in (
                ('', ',zoxide init powershell --no-cmd,mise activate pwsh'),
                ("$DotsPowerShellTools = @('zoxide'); ", ',zoxide init powershell --no-cmd'),
                ("$DotsPowerShellTools = @(); ", '')):
            with self.subTest(selected=selected):
                p = self.run_interactive(
                    selected + "function global:z { 'mine' }; function global:prompt { 'custom' }; "
                    f"$global:HookCalls=''; . {entry}; . {entry}; "
                    "@{calls=$global:HookCalls; z=(z); text=(prompt)} | ConvertTo-Json -Compress")
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(json.loads(p.stdout), dict(calls=expected, z='mine', text='custom'))

    @unittest.skipUnless(os.name == 'nt', 'Windows executable PATH precedence')
    def test_automatic_starship_uses_first_path_match(self):
        folders = [self.root / 'first tools', self.root / 'second tools']
        for folder, label in zip(folders, ('first', 'second')):
            folder.mkdir()
            (folder / 'starship.cmd').write_text(
                '@echo off\necho function global:prompt { "' + label +
                '> " }\nexit /b 0\n')
        self.env['PATH'] = os.pathsep.join(map(str, folders))
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        p = self.run_interactive(
            "$matches=@(Get-Command starship -CommandType Application); "
            f". {entry}; . {entry}; "
            "@{matches=$matches.Count; text=(prompt); "
            "loaded=[bool]$global:_DotsOptionalFeatures['starship']} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, '')
        self.assertNotIn('WARNING:', p.stdout)
        self.assertEqual(json.loads(p.stdout),
                         {'matches': 2, 'text': 'first> ', 'loaded': True})

    def test_integration_profile_selection_and_repeated_chain(self):
        # The optional environment path supplies an inspected vendor file for
        # native acceptance; ordinary CI uses a small deterministic wrapper.
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        self.install_tool_fixture('starship', '$global:generations++; function global:prompt { "fixture-starship> " }')
        shared = literal(self.repo / 'lib/dots/shell/init.ps1')
        documents = self.home / 'Documents'
        for folder in ('PowerShell', 'WindowsPowerShell'):
            (documents / folder).mkdir(parents=True)
            target = documents / folder / 'shell-integration_v7.ps1'
            vendor = os.environ.get('DOTS_TEST_TERMINAL_INTEGRATION')
            if vendor:
                shutil.copy2(vendor, target)
            else:
                target.write_text("""if (-not $global:__ShellInteg_Installed) {
  $global:__ShellInteg_Installed=$true
  $global:__ShellInteg_OriginalPrompt=$function:prompt
  function global:prompt { 'mark<' + (& $global:__ShellInteg_OriginalPrompt) + '>mark' }
  $global:__ShellInteg_Wrapper=$function:prompt
}
function global:__ShellInteg_Rearm {
  if ($function:prompt -ne $global:__ShellInteg_Wrapper) {
    $global:__ShellInteg_OriginalPrompt=$function:prompt
    Set-Item Function:\\global:prompt $global:__ShellInteg_Wrapper
  }
}
__ShellInteg_Rearm
""", encoding='utf-8-sig')
            with target.open('a', encoding='utf-8') as stream:
                stream.write(f"\n$global:loadedIntegration='{folder}'\n")
        code = ("$folder=if ($PSEdition -eq 'Core') {'PowerShell'} else {'WindowsPowerShell'}; "
            "$PROFILE.CurrentUserAllHosts=Join-Path " + literal(documents) + " ($folder+'/profile.ps1'); "
            "$DotsPowerShellTools=@('starship'); "
            f". {entry}; $wrapper=$function:prompt; . {entry}; . {shared}; "
            ". (Join-Path (Split-Path $PROFILE.CurrentUserAllHosts) 'shell-integration_v7.ps1'); "
            "$global:LASTEXITCODE=23; $text=prompt; "
            "@{text=$text; code=$LASTEXITCODE; same=($function:prompt -eq $wrapper); "
            "generations=$global:generations; expected=$folder; actual=$global:loadedIntegration; "
            "wrapped=($global:__ShellInteg_OriginalPrompt -eq $global:_DotsPromptWrapper)} | ConvertTo-Json -Compress")
        p = self.run_interactive(code)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, '')
        result = json.loads(p.stdout)
        self.assertEqual(result['text'].count('fixture-starship> '), 1)
        self.assertEqual(result['generations'], 1)
        self.assertEqual(result['code'], 23)
        self.assertEqual(result['expected'], result['actual'])
        self.assertTrue(result['same'])
        self.assertTrue(result['wrapped'])

    def test_prompt_preserves_failure_signal_for_renderer(self):
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        p = self.run_interactive(f'. {entry}; '
            "Install-DotsPrompt -Renderer { if ($?) {'good'} else {'failed'} }; "
            "Get-Variable '__fixture_missing__' -ErrorAction Ignore; prompt")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.strip(), 'failed')

    def test_prompt_refreshes_published_theme_and_keeps_last_good_snapshot(self):
        themes = self.home / 'state/dots/themes'
        for generation, theme, color in [('g.A', 'first', '#112233'), ('g.B', 'second', '#445566')]:
            folder = themes / 'generations' / generation
            folder.mkdir(parents=True)
            (folder / 'shell.tsv').write_text(
                f'@theme\tid\t{theme}\n@theme\tfamily\t{theme}\n'
                f'@theme\tflavor\tdark\nblue\thex\t{color}\n'
                'foreground\thex\t#eeeeee\nbackground\thex\t#111111\n')
            (folder / 'ls_colors').write_text('di=34')
            if generation == 'g.A':
                cache = folder / 'bat-cache'
                cache.mkdir()
                for asset in ('themes.bin', 'syntaxes.bin'):
                    (cache / asset).write_bytes(b'fixture')
        current = themes / 'current'
        current.write_text('g.A')
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        self.env.update(BAT_THEME='custom', BAT_CACHE_PATH=str(self.home / 'custom cache'))
        scripted = self.run_ps('-Command', f'. {entry}; $env:BAT_THEME; $env:BAT_CACHE_PATH')
        self.assertEqual(scripted.stdout.splitlines(), ['Dots', str(cache)])
        p = self.run_interactive(f'. {entry}; $first=$env:DOTS_THEME_ID; $firstBat=$env:BAT_THEME; '
            f"[IO.File]::WriteAllText({literal(current)}, 'invalid'); $null=prompt; "
            "$retained=$env:DOTS_THEME_ID; "
            f"[IO.File]::WriteAllText({literal(current)}, 'g.B'); $null=prompt; "
            "@{first=$first; retained=$retained; current=$env:DOTS_THEME_ID; "
            "color=$global:dots_colors['blue']['hex']; ls=$env:LS_COLORS; bat=$firstBat; restored=$env:BAT_THEME; "
            "cache=$env:BAT_CACHE_PATH; family=$env:THEMEDIR; src=$env:THEMESRC} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), {'first': 'first', 'retained': 'first',
                        'current': 'second', 'color': '#445566', 'ls': 'di=34', 'bat': 'Dots',
                        'restored': 'custom', 'cache': str(self.home / 'custom cache'),
                        'family': str(self.repo / 'themes/second'), 'src': str(self.repo / 'themes/second/src')})

    def test_published_fzf_and_caller_owned_options(self):
        root = self.home/'state/dots/themes'
        generation = root/'generations/g.opts'
        generation.mkdir(parents=True)
        (root/'current').write_text('g.opts')
        (generation/'shell.tsv').write_text('@theme\tid\tfixture\n@theme\tfamily\tfixture\n@theme\tflavor\tdark\n'
                                             '@palette\tblue\t#112233\n@role\tforeground\t#ffffff\n')
        (generation/'visual.tsv').write_text('env\tDOTS_THEME_FZF_COLORS\tfg:#123456\n'
                                             'env\tDOTS_THEME_FZF_OPTS\t--pointer=▎ --preview=\n'
                                             'env\tDOTS_THEME_FZF_PREVIEW\t1\n', encoding='utf-8')
        entry = literal(self.repo/'shells/powershell/profile.ps1')
        for mode in ('options', 'file', 'configured-empty'):
            setup = {'options': "$env:FZF_DEFAULT_OPTS = '--height=37%'",
                     'file': "$env:FZF_DEFAULT_OPTS_FILE = 'fixture.opts'",
                     'configured-empty': '$null = 0'}[mode]
            with self.subTest(mode=mode):
                p = self.run_interactive(f"{setup}; . {entry}; "
                                         "@{opts=$env:FZF_DEFAULT_OPTS;file=$env:FZF_DEFAULT_OPTS_FILE; "
                                         "color=$env:DOTS_THEME_FZF_COLORS} | ConvertTo-Json -Compress")
                self.assertEqual(p.returncode, 0, p.stderr)
                data = json.loads(p.stdout)
                self.assertEqual(data['color'], 'fg:#123456')
                self.assertEqual(data['file'], 'fixture.opts' if mode == 'file' else None)
                self.assertEqual(data['opts'], {'options': '--height=37%', 'file': None,
                                 'configured-empty': '--pointer=▎ --preview= --color=fg:#123456'}[mode])

    def test_helpers_preserve_touch_contents_and_forward_literal_backup_paths(self):
        target = self.home / '-file [a] ü.txt'
        target.write_bytes(b'keep\x00all\xffbytes')
        directory = self.home / 'directory [a]'
        directory.mkdir()
        (directory / 'child').write_text('child')
        # New-Backup delegates to the managed backup controller. Verify this
        # adapter's literal argv; lifecycle/rollback belongs to the backup suite.
        (self.repo / 'bin/dots.ps1').write_text(
            '$args | ConvertTo-Json -Compress; $global:LASTEXITCODE=0\n')
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        p = self.run_ps('-Command', "$ErrorActionPreference='Stop'; "
            f". {helper}; touch {literal(target)}; "
            f"$a=New-Backup {literal(target)} -Copy; "
            f"$b=New-Backup {literal(directory)}; "
            "$c=New-Backup '-relative [name] ü.txt' -Copy; "
            "@{file=$a; directory=$b; relative=$c} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        self.assertEqual(target.read_bytes(), b'keep\x00all\xffbytes')
        self.assertEqual(json.loads(result['file']), ['bak', 'create', '--copy', '--', str(target)])
        self.assertEqual(json.loads(result['directory']), ['bak', 'create', '--', str(directory)])
        self.assertEqual(json.loads(result['relative']), ['bak', 'create', '--copy', '--', '-relative [name] ü.txt'])
        self.assertEqual((directory / 'child').read_text(), 'child')

    def test_clear_cache_forwards_guarded_cleanup_and_refusal(self):
        (self.repo / 'bin/dots.ps1').write_text(
            '$args | ConvertTo-Json -Compress; $global:LASTEXITCODE=3\n')
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        p = self.run_ps('-Command', f'. {helper}; ' + r'''
function Remove-Item { throw 'legacy cache deletion must not run' }
$result=Clear-Cache --group 'literal [ü]' --yes; $status=$LASTEXITCODE
@{arguments=$result; status=$status} | ConvertTo-Json -Compress
''')
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        self.assertEqual(result['status'], 3)
        self.assertEqual(json.loads(result['arguments']),
                         ['cleanup', 'run', '--group', 'literal [ü]', '--yes'])

    def test_git_helpers_dirty_status_paths_and_failures(self):
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        p = self.run_ps('-Command', f'. {helper}; ' + r'''
$global:fixtureOutput=''; $global:fixtureCode=0
function git { $global:gitArgs=@($args); $global:LASTEXITCODE=$global:fixtureCode; $global:fixtureOutput }
$clean=@(gitcheck); $cleanCode=$LASTEXITCODE
$global:fixtureOutput=" M literal [name] ü`0R  renamed ü`0old name`0?? -untracked`0"
$quiet=@(gitcheck); $dirtyCode=$LASTEXITCODE
$verbose=@(gitcheck -v '-path [ü]'); $statusArgs=$global:gitArgs
$global:fixtureOutput="1 .M N... 100644 100644 100644 a b ordinary`0" +
 "1 .M S.M. 160000 160000 160000 a b module [ü]`0" +
 "1 .. S... 160000 160000 160000 a b unchanged`0" +
 "2 R. SC.. 160000 160000 160000 a b R100 renamed module`0old module`0"
$modules=@(gitsubmodule '-module'); $moduleCode=$LASTEXITCODE; $moduleArgs=$global:gitArgs
$global:fixtureOutput=''; $none=@(gitsubmodule); $noneCode=$LASTEXITCODE
$global:fixtureCode=128; $failed=@(gitcheck); $failureCode=$LASTEXITCODE
$failedModules=@(gitsubmodule); $moduleFailureCode=$LASTEXITCODE
@{clean=$clean; cleanCode=$cleanCode; quiet=$quiet; dirtyCode=$dirtyCode; verbose=$verbose;
 statusArgs=$statusArgs; modules=$modules; moduleCode=$moduleCode; moduleArgs=$moduleArgs;
 none=$none; noneCode=$noneCode; failed=$failed; failureCode=$failureCode;
 failedModules=$failedModules; moduleFailureCode=$moduleFailureCode} | ConvertTo-Json -Compress
''')
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        for key in ('clean', 'quiet', 'none', 'failed', 'failedModules'):
            self.assertEqual(result[key], [], key)
        self.assertEqual([result[k] for k in ('cleanCode', 'dirtyCode', 'moduleCode', 'noneCode',
                                             'failureCode', 'moduleFailureCode')], [1, 0, 0, 1, 128, 128])
        self.assertEqual(result['verbose'], ['literal [name] ü', 'renamed ü', '-untracked'])
        self.assertEqual(result['modules'], ['module [ü]', 'renamed module'])
        self.assertEqual(result['statusArgs'], ['status', '--porcelain=v1', '-z',
                         '--untracked-files=normal', '--ignore-submodules=none', '--', '-path [ü]'])
        self.assertEqual(result['moduleArgs'], ['status', '--porcelain=v2', '-z',
                         '--ignore-submodules=none', '--', '-module'])

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable for owned native repository check')
    def test_gitcheck_native_unicode_owned_repository(self):
        git = shutil.which('git')
        env = dict(self.env, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
        init = subprocess.run([git, 'init', '--quiet', str(self.home)],
                              env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(init.returncode, 0, init.stderr)
        name = '-literal [ü].txt'
        (self.home / name).write_text('owned')
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        self.env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
        p = self.run_ps('-Command', f'. {helper}; '
                        f'function git {{ & {literal(git)} @args }}; '
                        "$paths=@(gitcheck -v); $status=$LASTEXITCODE; "
                        "@{paths=$paths; status=$status} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        self.assertEqual(result['status'], 0)
        self.assertIn(name, result['paths'])

    def test_gup_forwards_bounded_publish_and_explicit_flags(self):
        (self.repo / 'bin/dots.ps1').write_text(
            '$args | ConvertTo-Json -Compress; $global:LASTEXITCODE=23\n')
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        p = self.run_ps('-Command', f'. {helper}; ' + r'''
function git { throw 'gup bypassed core publisher' }
$a=gup; $aCode=$LASTEXITCODE
$b=gup -Message '-literal [ü] $(throw 1)' -All -Yes -DryRun; $bCode=$LASTEXITCODE
$c=gup -Message ''; $cCode=$LASTEXITCODE
@{a=$a; aCode=$aCode; b=$b; bCode=$bCode; c=$c; cCode=$cCode} | ConvertTo-Json -Compress
''')
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        base = ['git', 'publish', '-C', str(self.home), '--no-wiki']
        self.assertEqual(json.loads(result['a']), base)
        self.assertEqual(json.loads(result['b']), base + ['--all', '--yes', '--dry-run',
                                                        '--message', '-literal [ü] $(throw 1)'])
        self.assertEqual(json.loads(result['c']), base + ['--message', ''])
        self.assertEqual([result[k] for k in ('aCode', 'bCode', 'cCode')], [23, 23, 23])

    def test_mkcd_literal_paths_and_file_conflict(self):
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        (self.home / 'occupied').write_text('keep')
        p = self.run_ps('-Command', f'. {helper}; ' + r'''
$initial=$PWD.Path; $refused=$false
try { mkcd occupied } catch { $refused=$true }
$afterFailure=$PWD.Path
mkcd '-leading [ü]'; mkcd '..'
$missingRefused=$false; try { mkcd } catch { $missingRefused=$true }
mkcd 'space ü/[literal]/-dash'; $created=$PWD.Path
mkcd '.'; $repeated=$PWD.Path
@{refused=$refused; missingRefused=$missingRefused; afterFailure=$afterFailure;
 created=$created; repeated=$repeated} | ConvertTo-Json -Compress
''')
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        self.assertTrue(result['refused'])
        self.assertTrue(result['missingRefused'])
        self.assertTrue((self.home / '-leading [ü]').is_dir())
        self.assertEqual(result['afterFailure'], str(self.home))
        self.assertEqual(result['created'], str(self.home / 'space ü/[literal]/-dash'))
        self.assertEqual(result['created'], result['repeated'])
        self.assertEqual((self.home / 'occupied').read_text(), 'keep')

    def test_yazi_changes_directory_only_on_success(self):
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        target = self.home / 'destination [ü]'
        target.mkdir()
        p = self.run_ps('-Command', f'. {helper}; $global:target={literal(target)}; ' + r'''
$global:fixtureCode=13; $global:temporary=@()
function Get-Command { {
  $global:yaziArgs=@($args)
  $file=$args[-1].Substring('--cwd-file='.Length); $global:temporary+=@($file)
  [IO.File]::WriteAllText($file, $global:target)
  $global:LASTEXITCODE=$global:fixtureCode
} }
y '-literal [ü]'; $failedCode=$LASTEXITCODE; $failedPath=$PWD.Path
$global:fixtureCode=0; y ''; $successCode=$LASTEXITCODE; $successPath=$PWD.Path
$retained=@($global:temporary | Where-Object { Test-Path -LiteralPath $_ })
@{failedCode=$failedCode; failedPath=$failedPath; successCode=$successCode;
 successPath=$successPath; retained=$retained; arguments=$global:yaziArgs} | ConvertTo-Json -Compress
''')
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        self.assertEqual(result['failedCode'], 13)
        self.assertEqual(result['failedPath'], str(self.home))
        self.assertEqual(result['successCode'], 0)
        self.assertEqual(result['successPath'], str(target))
        self.assertEqual(result['retained'], [])
        self.assertEqual(result['arguments'][0], '')

    def test_ff_picker_literal_pipeline_cancellation_and_missing_tool(self):
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        p = self.run_ps('-Command', f'. {helper}; ' + r'''
$global:fixtureCode=0
function Get-Command { {
  $global:fzfArgs=@($args); $global:fzfInput=@($input)
  if ($global:fixtureCode -eq 0) { 'selected [ü] $(throw 1)' }
  $global:LASTEXITCODE=$global:fixtureCode
} }
$selected=@('one','-two [ü]') | ff '--query' 'literal ü'; $successCode=$LASTEXITCODE
$savedArgs=$global:fzfArgs; $savedInput=$global:fzfInput
$global:fixtureCode=130; $cancelled=@(ff); $cancelCode=$LASTEXITCODE
function Get-Command { $null }
$missing=@(ff); $missingCode=$LASTEXITCODE
@{selected=$selected; successCode=$successCode; arguments=$savedArgs; input=$savedInput;
 cancelled=$cancelled; cancelCode=$cancelCode; missing=$missing; missingCode=$missingCode} | ConvertTo-Json -Compress
''')
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        self.assertEqual(result['selected'], 'selected [ü] $(throw 1)')
        self.assertEqual(result['successCode'], 0)
        self.assertEqual(result['arguments'], ['--query', 'literal ü'])
        self.assertEqual(result['input'], ['one', '-two [ü]'])
        self.assertEqual(result['cancelled'], [])
        self.assertEqual(result['cancelCode'], 130)
        self.assertEqual(result['missing'], [])
        self.assertEqual(result['missingCode'], 127)
        self.assertIn('use Find-File SEARCH for a table', p.stderr)

    @unittest.skipUnless(shutil.which('fzf'), 'FZF unavailable for owned native filter check')
    def test_ff_native_filter_preserves_unicode_pipeline(self):
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        self.env['PATH'] += os.pathsep + str(Path(shutil.which('fzf')).parent)
        p = self.run_ps('-Command', f'. {helper}; ' + r'''
$encodingBefore=$OutputEncoding
$selected=@('plain', '-literal [ü]') | ff --filter 'ü'
$status=$LASTEXITCODE
@{selected=$selected; status=$status; encodingPreserved=($OutputEncoding -eq $encodingBefore)} | ConvertTo-Json -Compress
''')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), {'selected': '-literal [ü]', 'status': 0,
                                              'encodingPreserved': True})

    def test_editor_precedence_and_listing_fallback(self):
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        marker = self.home / 'visible [file].txt'
        marker.touch()
        p = self.run_ps('-Command', "$ErrorActionPreference='Stop'; "
            f". {helper}; $env:EDITOR=''; "
            "function Get-Command { param($Name, $CommandType, $ErrorAction); "
            "if ($Name -eq 'nvim') { 'present' } }; "
            "function nvim { param($Path); $Path }; "
            "$edited=Edit-Item 'literal [name]'; "
            "$listing=@(Invoke-eza | ForEach-Object Name); "
            "@{editor=$env:EDITOR; edited=$edited; listing=$listing} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        self.assertEqual(result['editor'], 'nvim')
        self.assertEqual(result['edited'], 'literal [name]')
        self.assertIn(marker.name, result['listing'])

    def test_yazi_cleanup_after_failure(self):
        helper = literal(self.repo / 'shells/powershell/helpers.ps1')
        before = set(self.root.iterdir())
        p = self.run_ps('-Command', "$ErrorActionPreference='Stop'; "
            f". {helper}; function Get-Command {{ {{ throw 'fixture yazi failure' }} }}; "
            "try { y } catch { $_.Exception.Message }; "
            "if ($Error[0].Exception.Message -ne 'fixture yazi failure') { exit 1 }")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('fixture yazi failure', p.stdout)
        self.assertEqual(set(self.root.iterdir()), before)

    def test_optional_module_is_explicit_idempotent_and_retryable(self):
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        optional = literal(self.repo / 'shells/powershell/optional.ps1')
        p = self.run_interactive(f'. {entry}; '
            "$global:imports=0; function Import-Module { param($Name, [switch]$Global, $ErrorAction); "
            "$global:imports++; if ($global:imports -eq 1) { throw 'missing module' } }; "
            f"try {{ . {optional} icons }} catch {{ }}; "
            f". {optional} icons; . {optional} icons; "
            "@{imports=$imports; loaded=$global:_DotsOptionalFeatures['icons']} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), {'imports': 2, 'loaded': True})

    def test_native_tool_opt_in_arguments_retries_and_fzf_chords(self):
        optional = literal(self.repo / 'shells/powershell/optional.ps1')
        for name in ('mise', 'zoxide', 'vfox', 'atuin', 'direnv'):
            self.install_tool_fixture(name)
        self.install_tool_fixture('tv', """function global:TvFixture { "tv" }
Set-PSReadLineKeyHandler -Chord 'Ctrl+t' -ScriptBlock {}
Set-PSReadLineKeyHandler -Chord 'Ctrl+r' -ScriptBlock {}""")
        self.env['DOTS_TEST_FAIL_TOOL'] = 'atuin'
        script = """
$global:bound=@()
function Get-Module { param($Name); if ($Name -eq 'PSReadLine') { 'loaded' } }
function Get-PSReadLineKeyHandler { param([switch]$Bound)
    [pscustomobject]@{ Key='Ctrl+t'; Function='FzfProvider' }
}
function Set-PSReadLineKeyHandler { param($Chord, $ScriptBlock); $global:bound += $Chord }
foreach ($feature in 'mise','zoxide','vfox','tv') {
    . OPTIONAL $feature
    . OPTIONAL $feature
}
try { . OPTIONAL atuin } catch {}
$env:DOTS_TEST_FAIL_TOOL=$null
. OPTIONAL atuin
. OPTIONAL atuin
try { . OPTIONAL direnv } catch {
   if ($PSVersionTable.PSVersion -ge [version]'7.2') { throw }
}
@{bound=$global:bound; tv=(TvFixture); partial=[bool]$global:badCodeRan;
  direnvExpected=($PSVersionTable.PSVersion -ge [version]'7.2')} | ConvertTo-Json -Compress
"""
        result = self.run_ps('-Command', script.replace('OPTIONAL', optional), prepare=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        found = json.loads(result.stdout)
        expected = ['mise activate pwsh', 'zoxide init powershell', 'vfox activate pwsh', 'tv init power-shell',
                    *['atuin init powershell --disable-ctrl-r --disable-up-arrow'] * 2]
        if found['direnvExpected']:
            expected.append('direnv hook pwsh')
        self.assertEqual((self.home / 'tool-calls').read_text().splitlines(), expected)
        self.assertEqual(found['bound'], ['Ctrl+r'])
        self.assertEqual(found['tv'], 'tv')
        self.assertFalse(found['partial'])

    def test_early_and_local_profile_prompts_preserve_refresh_on_reload(self):
        for platform in ('windows', 'linux', 'wsl'):
            directory = self.repo / 'profiles' / platform / 'shells'
            directory.mkdir()
            (directory / 'init.ps1').write_text("function global:prompt { 'early' }")
            (directory / 'local.ps1').write_text(
                "if ($global:useLate) { function global:prompt { 'late' } }")
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        self.install_tool_fixture('starship')
        p = self.run_interactive(
            "$DotsPowerShellTools=@('starship'); "
            f". {entry}; $first=prompt; $firstWrapped=$function:prompt -eq $global:_DotsPromptWrapper; "
            f"$global:useLate=$true; . {entry}; $global:LASTEXITCODE=29; $last=prompt; "
            "@{first=$first; last=$last; status=$LASTEXITCODE; wrapped=($function:prompt -eq "
            "$global:_DotsPromptWrapper); firstWrapped=$firstWrapped} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse((self.home / 'tool-calls').exists())
        self.assertEqual(json.loads(p.stdout), dict(first='early', last='late', status=29,
                                                   wrapped=True, firstWrapped=True))

    def test_optional_generated_prompt_keeps_dots_hooks_and_rejects_failed_code(self):
        entry = literal(self.repo / 'shells/powershell/profile.ps1')
        optional = literal(self.repo / 'shells/powershell/optional.ps1')
        self.install_tool_fixture('starship', 'function global:prompt { "fixture> " }')
        self.install_tool_fixture('mise')
        self.env['DOTS_TEST_FAIL_TOOL'] = 'mise'
        p = self.run_interactive(f'$DotsPowerShellTools=@(); . {entry}; '
            f". {optional} starship; $global:LASTEXITCODE=19; $text=prompt; "
            "$preserved=$LASTEXITCODE; "
            f"try {{ . {optional} mise }} catch {{ }}; "
            "@{text=$text; code=$preserved; wrapped=((Get-Item Function:prompt).ScriptBlock.ToString() "
            "-match 'Update-DotsTheme'); failedCode=[bool]$global:badCodeRan; "
            "marked=[bool]$global:_DotsOptionalFeatures['mise']} | ConvertTo-Json -Compress")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), {'text': 'fixture> ', 'code': 19,
                        'wrapped': True, 'failedCode': False, 'marked': False})


    @unittest.skipUnless(os.name == 'nt', 'Directory junctions require native Windows')
    def test_junction_directory(self):
        junction = self.home / 'config junction'
        target = self.repo / 'shells/powershell'
        # Windows PowerShell 5.1 expands wildcards in the junction target.
        p = self.run_ps('-Command', '$target=' + literal(target) + '; '
                        'if ($PSVersionTable.PSVersion.Major -lt 6) { '
                        '$target=[Management.Automation.WildcardPattern]::Escape($target) }; '
                        'New-Item -ItemType Junction -Path ' + literal(junction) +
                        ' -Target $target | Out-Null')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.env['DOTS'] = str(self.root / 'wrong checkout')
        p = self.run_ps('-Command', '. ' + literal(junction / 'Microsoft.PowerShell_profile.ps1') + '; $env:DOTS')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.strip(), str(self.repo))

    @unittest.skipUnless(os.name == 'nt', 'Windows command fixtures use cmd shims')
    def test_host_completers_load_by_command_preserve_aliases_and_fail_independently(self):
        # The shipped generator defines its own helper; verify that it survives
        # registration without leaking into the caller. All commands are owned.
        binary = self.repo / 'bin'
        (binary / 'gh.cmd').write_text(
            '@echo off\n'
            'echo yes>>"%USERPROFILE%\\runs"\n'
            'echo function Invoke-FixtureHint { "host-result" }\n'
            'echo Register-ArgumentCompleter -Native -CommandName gh '
            '-ScriptBlock { Invoke-FixtureHint }\n')
        (binary / 'bat.cmd').write_text('@exit /b 2\n')
        provider = literal(self.repo / 'shells/powershell/host-completion.ps1')
        script = r"""
Set-Alias ght gh
Register-ArgumentCompleter -Native -CommandName uv -ScriptBlock { 'user-result' }
$global:LASTEXITCODE = 71
foreach ($line in 'Get-Item gh', 'bat --h', 'Get-Item . | ght st', 'gh st', 'uv st') {
    & PROVIDER -Line $line -Cursor $line.Length
}
@{
    failed = $global:_DotsHostCompletionProviders['bat']
    existing = $global:_DotsHostCompletionProviders['uv']
    aliasMatch = @((TabExpansion2 'ght st' 6).CompletionMatches.CompletionText)
    direct = @((TabExpansion2 'gh st' 5).CompletionMatches.CompletionText)
    runs = @(Get-Content -LiteralPath "$env:USERPROFILE/runs").Count
    leak = [bool](Get-Command Invoke-FixtureHint -ErrorAction Ignore)
    exitCode = $global:LASTEXITCODE
} | ConvertTo-Json -Compress
"""
        p = self.run_ps('-Command', script.replace('PROVIDER', provider), prepare=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), dict(failed='unavailable', existing='existing',
            aliasMatch=['host-result'], direct=['host-result'], runs=1, leak=False, exitCode=71))


if __name__ == '__main__':
    unittest.main()
