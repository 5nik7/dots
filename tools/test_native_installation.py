#!/usr/bin/env python3
"""Native Windows full-checkout wrappers; every destination is fixture-owned.

Run separately with DOTS_TEST_POWERSHELL=powershell and pwsh. The copied
discovery payload binds $PROFILE to owned paths; real KnownFolders discovery
and desktop activation are deliberately separate acceptance gates.
"""
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
import unittest
from public_fixture import private_shell_input

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = os.environ.get('DOTS_TEST_POWERSHELL')
ENGINE = shutil.which(REQUIRED or 'pwsh')
if REQUIRED and not ENGINE:
    raise SystemExit('required PowerShell engine unavailable: ' + REQUIRED)


@unittest.skipUnless(os.name == 'nt', 'native Windows full-checkout wrappers')
class NativeInstallation(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ENGINE, 'select an installed native PowerShell engine')
        self.engines = [shutil.which(name) for name in ('powershell', 'pwsh')]
        self.assertTrue(all(self.engines), 'both native PowerShell engines are required')
        if preview := shutil.which('pwsh-preview'):
            self.engines.append(preview)
        self.git = shutil.which('git')
        self.assertTrue(self.git, 'preinstalled native Git is required')
        self.tmp = tempfile.TemporaryDirectory(prefix='dots native full 雪 - ')
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.repo = self.base/'checkout'
        self.home = self.base/'home'
        self.repo.mkdir()
        self.home.mkdir()
        # Start with a bounded environment, never ambient Dots/app/startup inputs.
        self.env = {k: os.environ[k] for k in ('SystemRoot', 'WINDIR', 'COMSPEC',
                    'OS', 'PROCESSOR_ARCHITECTURE') if k in os.environ}
        # Git is called by full path for the source copy. Enrolling an unrelated
        # shim directory can also expose its python3 stub to the native CLI.
        self.env.update(PATH=os.pathsep.join(dict.fromkeys(str(Path(p).parent) for p in
                        (sys.executable, *self.engines))),
            PATHEXT='.COM;.EXE;.BAT;.CMD', HOME=str(self.home), USERPROFILE=str(self.home),
            DOTS=str(self.repo), DOTS_COLOR='never', DOTS_ICONS='never', DOTS_PROGRESS='never',
            TERM='dumb', PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1',
            PYTHONUTF8='1', PYTHONIOENCODING='utf-8', LANG='C.UTF-8',
            POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off',
            DOTNET_MultiCoreJitNoProfileGather='1', PYTHON_MANAGER_AUTOMATIC_INSTALL='false',
            GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL='file',
            GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never',
            GOENV='off', GOWORK='off', GOTOOLCHAIN='local', GOPROXY='off', GOSUMDB='off',
            GOVCS='*:off', CGO_ENABLED='0')
        for key, relative in {
            'APPDATA':'home/AppData/Roaming', 'LOCALAPPDATA':'home/AppData/Local',
            'XDG_CONFIG_HOME':'home/config', 'XDG_DATA_HOME':'home/data',
            'XDG_STATE_HOME':'home/state', 'XDG_CACHE_HOME':'home/cache',
            'XDG_RUNTIME_DIR':'runtime', 'TEMP':'tmp', 'TMP':'tmp', 'TMPDIR':'tmp',
            'CODEX_HOME':'home/codex', 'PI_CODING_AGENT_DIR':'home/pi', 'CLAUDE_CONFIG_DIR':'home/.claude',
            'PSModulePath':'runtime/modules', 'GIT_TEMPLATE_DIR':'runtime/git-template',
            'GOPATH':'build/go', 'GOCACHE':'build/cache', 'GOMODCACHE':'build/modules',
            'GOTMPDIR':'build/tmp', 'DOTS_TEST_PROFILE_ROOT':'redirected Documents 雪',
        }.items():
            path = self.base/relative
            path.mkdir(parents=True, exist_ok=True)
            self.env[key] = str(path)
        self.env['HOMEDRIVE'], self.env['HOMEPATH'] = os.path.splitdrive(str(self.home))
        self.env['PSModuleAnalysisCachePath'] = str(self.base/'runtime/module-analysis')
        hooks = self.base/'runtime/hooks'
        hooks.mkdir()
        self.env.update(GIT_CONFIG_COUNT='5', GIT_CONFIG_KEY_0='core.hooksPath',
            GIT_CONFIG_VALUE_0=str(hooks), GIT_CONFIG_KEY_1='commit.gpgsign', GIT_CONFIG_VALUE_1='false',
            GIT_CONFIG_KEY_2='tag.gpgsign', GIT_CONFIG_VALUE_2='false',
            GIT_CONFIG_KEY_3='gc.auto', GIT_CONFIG_VALUE_3='0',
            GIT_CONFIG_KEY_4='maintenance.auto', GIT_CONFIG_VALUE_4='false')
        self.copy_public_sources()
        # Bind both the launching engine and real child engines, without replacing
        # enumeration, ProcessStartInfo, timeout, encoding, version or JSON logic.
        self.binding = ('$fixtureFolder = if ($PSVersionTable.PSEdition -eq "Desktop") '
            '{ "WindowsPowerShell" } else { "PowerShell" }; '
            '$PROFILE.CurrentUserAllHosts = [IO.Path]::Combine('
            '$env:DOTS_TEST_PROFILE_ROOT, $fixtureFolder, "profile.ps1"); ')
        helper = self.repo/'lib/dots/files/powershell_profiles.ps1'
        original = helper.read_text(encoding='utf-8')
        needle = "$scriptText = '"
        self.assertEqual(original.count(needle), 1)
        helper.write_text(original.replace(needle, needle+self.binding), encoding='utf-8')
        self.original_profiles = {}
        for folder in ('WindowsPowerShell', 'PowerShell'):
            path = Path(self.env['DOTS_TEST_PROFILE_ROOT'])/folder/'profile.ps1'
            path.parent.mkdir()
            data = ('# Original owned '+folder+' profile; never execute\n').encode()
            path.write_bytes(data)
            self.original_profiles[str(path)] = data
        # One unambiguous owned consumer installation; no application is launched.
        (Path(self.env['LOCALAPPDATA'])/'Packages/Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe/LocalState').mkdir(parents=True)
        self.original_sources = self.files(self.repo)
        probe = self.base/'link-capability'
        probe.symlink_to(self.repo/'install.ps1')
        probe.unlink()  # A missing privilege is a failed native prerequisite.

    def copy_public_sources(self):
        result = subprocess.run([self.git, '-C', str(ROOT), 'ls-files', '--stage', '-z'],
                                env=self.env, capture_output=True, check=True, timeout=30)
        sources = {}
        for row in result.stdout.split(b'\0'):
            if not row:
                continue
            info, name = row.split(b'\t', 1)
            mode, _, stage = info.decode().split()
            self.assertEqual(stage, '0', 'unmerged source index')
            if mode == '160000':
                continue  # Optional/private repositories are never copied.
            sources[name.decode('utf-8')] = mode
        # Exercise new public inputs in a working tree before they have an
        # index entry. Do not enroll the rest of the user's untracked files.
        module = 'shells/powershell/Modules/Dots/'
        extras = subprocess.run([self.git, '-C', str(ROOT), 'ls-files', '--others', '--exclude-standard',
                                 '-z', '--', module+'Dots.psd1', module+'Dots.psm1',
                                 module+'Palette.ps1', module+'Commands.ps1', module+'Management.ps1',
                                 module+'en-US/about_Dots.help.txt', 'lib/dots/powershell_palette.py',
                                 'lib/dots/profile_overrides.py', 'lib/dots/profile_manage.py',
                                 *('bin/dots-profile-'+op for op in ('create','edit','activate','deactivate'))],
                                env=self.env, capture_output=True, check=True, timeout=30)
        sources.update((name.decode('utf-8'), None) for name in extras.stdout.split(b'\0') if name)
        links = []
        for name, mode in sources.items():
            source, target = ROOT/name, self.repo/name
            if private_shell_input(source):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if mode == '120000':
                link = os.readlink(source) if source.is_symlink() else source.read_text(encoding='utf-8')
                if os.path.isabs(link) or PurePosixPath(link).is_absolute():
                    continue  # External platform-local compatibility links.
                self.assertTrue(Path(os.path.abspath(source.parent/link)).is_relative_to(ROOT), name)
                self.assertTrue((source.parent/link).resolve().is_relative_to(ROOT.resolve()), name)
                links.append((target, str(Path(link)), (source.parent/link).resolve().is_dir()))
            else:
                self.assertFalse(source.is_symlink(), name)
                self.assertTrue(source.resolve().is_relative_to(ROOT.resolve()), name)
                shutil.copy2(source, target)
        for target, link, directory in links:
            target.symlink_to(link, target_is_directory=directory)

    @staticmethod
    def files(root):
        return {str(p.relative_to(root)): ('link', os.readlink(p)) if p.is_symlink() else
                ('file', hashlib.sha256(p.read_bytes()).hexdigest())
                for p in root.rglob('*') if p.is_symlink() or p.is_file()}

    def invoke(self, text, engine=ENGINE, timeout=600):
        encoded = base64.b64encode(('[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false); '
                                  + self.binding + text).encode('utf-16le')).decode()
        return subprocess.run([engine, '-NoLogo', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
            env=self.env, cwd=self.base, stdin=subprocess.DEVNULL, capture_output=True,
            text=True, encoding='utf-8', timeout=timeout)

    def wrapper(self, name, *args, ok=True):
        quote = lambda s: "'"+str(s).replace("'", "''")+"'"
        result = self.invoke('& '+quote(self.repo/name)+' '+' '.join(args)+'; exit $LASTEXITCODE')
        self.assertEqual(result.returncode == 0, ok, result.stderr+'\n'+result.stdout)
        self.assertNotIn('\x1b', result.stdout)
        doc = json.loads(result.stdout)
        for row in doc['items']:
            if row.get('target'):
                target = Path(row['target'])
                self.assertTrue(target.is_absolute() and target.is_relative_to(self.base)
                                and target.resolve().is_relative_to(self.base), row)
        return doc

    def home_snapshot(self):
        # PowerShell can create these exact native runtime files with -NoProfile.
        # Reuse the existing adapter fixture's narrow type/reparse-aware allowance.
        from test_installation_adapters import Adapters
        return Adapters.nonruntime_home_paths(self)

    def receipt(self):
        return json.loads((Path(self.env['XDG_STATE_HOME'])/'dots/installation.json').read_text())

    def module_paths(self):
        return {Path(profile).parent/'Modules/Dots' for profile in self.original_profiles}

    def test_selective_bat_and_module_install_repeat_and_undo(self):
        import _winapi
        package = self.base/'custom Scoop root/apps/bat/0.27.0'
        package.mkdir(parents=True)
        original = package/'config'
        original.write_bytes(b'package-managed config')
        current = package.parent/'current'
        _winapi.CreateJunction(str(package), str(current))
        before = os.readlink(current)
        self.env.update(SCOOP=str(self.base/'custom Scoop root'), BAT_CONFIG_DIR=str(current),
                        BAT_CONFIG_PATH=str(current/'bat.conf'))
        # Reproduce a preexisting Dots link that the installer does not own.
        bat = Path(self.env['APPDATA'])/'bat'
        bat.symlink_to(self.repo/'config/bat', target_is_directory=True)
        options = ('-Offline', '-NoDependencies', '-Component files',
                   "-Resource 'dots:bat','dots:powershell-module'", '-Json')
        preview = self.wrapper('install.ps1', '-DryRun', *options)
        modules = self.module_paths()
        self.assertEqual({Path(row['target']) for row in preview['items']
                          if row['id'] == 'dots:powershell-module'}, modules)
        self.assertEqual([(Path(row['target']), row['status']) for row in preview['items']
                          if row['id'] == 'dots:bat'], [(bat, 'unchanged')])
        self.assertFalse(any(os.path.lexists(path) for path in modules))
        palettes = Path(self.env['XDG_CACHE_HOME'])/'dots/powershell/palettes-v1.json'
        self.assertFalse(palettes.exists())
        installed = self.wrapper('install.ps1', '-Yes', *options)
        self.assertEqual(installed['status'], 'complete')
        self.assertEqual(set(map(Path, self.receipt()['entries'])), modules)
        self.assertIn('catppuccin-mocha', json.loads(palettes.read_bytes())['entries'])
        warmed = palettes.stat().st_mtime_ns
        for path in modules:
            self.assertTrue(path.is_symlink())
            self.assertEqual(path.resolve(), self.repo/'shells/powershell/Modules/Dots')
        for engine in self.engines:
            result = self.invoke(
                '$ErrorActionPreference="Stop"; '
                '$env:PSModulePath = [IO.Path]::Combine($env:DOTS_TEST_PROFILE_ROOT,$fixtureFolder,"Modules") '
                '+ [IO.Path]::PathSeparator + [IO.Path]::Combine($PSHOME,"Modules"); '
                '$env:PATH = $null; $m=Import-Module Dots -PassThru; '
                'if (-not $m.ExportedFunctions.ContainsKey("Get-DotsTheme")) { throw "missing function" }; '
                'if ((Get-DotsTheme -Name catppuccin-mocha).Id -ne "catppuccin-mocha") { throw "missing palette" }; '
                '[Console]::WriteLine($m.ModuleBase)', engine, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(Path(result.stdout.strip()).resolve(), self.repo/'shells/powershell/Modules/Dots')
        repeated = self.wrapper('install.ps1', '-Yes', *options)
        self.assertEqual(repeated['status'], 'unchanged')
        self.assertEqual(palettes.stat().st_mtime_ns, warmed)
        # Direct CLI calls have no setup discovery payload. They must independently
        # keep both destinations when retiring obsolete installation receipts.
        edit = self.invoke("& (Join-Path $env:DOTS 'bin/dots.ps1') files edit "
                           "dots:powershell-module --apply --yes --json; exit $LASTEXITCODE")
        self.assertEqual(edit.returncode, 0, edit.stderr)
        result = json.loads(edit.stdout)
        self.assertEqual(result['status'], 'unchanged')
        self.assertEqual({Path(row['target']) for row in result['items']}, modules)
        self.assertTrue(all(path.is_symlink() for path in modules))
        undo = self.invoke("& (Join-Path $env:DOTS 'bin/dots.ps1') files undo "
                           + installed['transaction'] + ' --yes --json; exit $LASTEXITCODE')
        self.assertEqual(undo.returncode, 0, undo.stderr)
        self.assertFalse(any(os.path.lexists(path) for path in modules))
        for path, data in self.original_profiles.items():
            self.assertEqual(Path(path).read_bytes(), data)
        self.assertTrue(bat.is_symlink())
        self.assertEqual(os.readlink(current), before)
        self.assertEqual(original.read_bytes(), b'package-managed config')

    def test_missing_verified_build_preserves_engine_and_installs_remaining_components(self):
        # This branch must not need a compiler or recreate the missing executable.
        self.assertIsNone(shutil.which('go', path=self.env['PATH']))
        fixture = """import json, sys
from pathlib import Path
sys.path.insert(0, 'lib/dots/files')
from install import Installation
from setup_anodize import Build
build = Build(Installation(Path.cwd()))
build.cache.mkdir(parents=True)
build.record.write_text(json.dumps(dict(schema=1, source=build.identity, binary='a'*64, toolchain='fixture')))
print(build.binary)
"""
        result = subprocess.run([sys.executable, '-B', '-c', fixture], env=self.env, cwd=self.repo,
            capture_output=True, encoding='utf-8', timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        cached = Path(result.stdout.strip())
        self.assertTrue(cached.is_relative_to(self.base))
        existing = self.repo/'plugins/anodize/engine/.build/anodize-engine.exe'
        existing.parent.mkdir(exist_ok=True)
        existing.write_bytes(b'previous inert fixture')
        before = self.home_snapshot()
        preview = self.wrapper('install.ps1', '-DryRun', '-Offline', '-Json')
        self.assertEqual(preview['status'], 'preview')
        self.assertEqual(set(preview['components']), {'core', 'files', 'themes', 'blastoff', 'pkgs'})
        self.assertNotIn('anodize', {r['stage'] for r in preview['preparation']})
        def engine_status(doc):
            return [r['status'] for r in doc['items'] if r['id'] == 'dots:anodize:engine']
        for mode in ('-DryRun', '-Yes'):
            blocked = self.wrapper('install.ps1', '-Component anodize', mode, '-Offline', '-Json', ok=False)
            self.assertEqual(blocked['status'], 'blocked')
            self.assertEqual(engine_status(blocked), ['conflict'])
            self.assertIn('possible quarantine', json.dumps(blocked))
        self.assertEqual(engine_status(preview), ['skipped'])
        self.assertEqual(self.home_snapshot(), before)
        installed = self.wrapper('install.ps1', '-Yes', '-Offline', '-Json')
        self.assertEqual(installed['status'], 'complete')
        self.assertEqual(engine_status(installed), ['skipped'])
        self.assertTrue(all(Path(path).is_symlink() for path in self.original_profiles))
        self.assertTrue(all(path.is_symlink() for path in self.module_paths()))
        first = self.receipt()
        self.assertNotIn('dots:anodize:engine', {entry['id'] for entry in first['entries'].values()})
        repeated = self.wrapper('install.ps1', '-Yes', '-Offline', '-Json')
        self.assertEqual(repeated['status'], 'unchanged')
        self.assertEqual(self.receipt(), first)
        self.wrapper('uninstall.ps1', '-Yes', '-Json')
        self.assertFalse(self.receipt()['entries'])
        for path, data in self.original_profiles.items():
            self.assertEqual(Path(path).read_bytes(), data)
        self.assertFalse(cached.exists())
        self.assertEqual(existing.read_bytes(), b'previous inert fixture')

    def test_default_install_repeat_drift_and_restore(self):
        go = shutil.which('go')
        self.assertTrue(go, 'preinstalled native Go is required for the full build')
        self.env['PATH'] += os.pathsep + os.pathsep.join(str(Path(p).parent) for p in (go, self.git))
        for engine in self.engines:
            result = self.invoke('Import-Module Microsoft.PowerShell.Management,Microsoft.PowerShell.Utility; '
                                 '$PSVersionTable.PSVersion.ToString()', engine, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            print('Native engine:', engine, result.stdout.strip())
        before = self.home_snapshot()
        preview = self.wrapper('install.ps1', '-DryRun', '-Offline', '-Json')
        self.assertEqual(preview['platform'], 'windows')
        self.assertEqual(preview['status'], 'preview')
        self.assertEqual(set(preview['components']), {'core','files','themes','anodize','blastoff','pkgs'})
        profiles = {row['target'] for row in preview['items'] if row['id'] == 'dots:powershell-profile'}
        self.assertEqual({Path(p) for p in profiles}, {Path(p) for p in self.original_profiles})
        self.assertEqual({Path(r['target']) for r in preview['items'] if r['id'] == 'dots:powershell-module'},
                         self.module_paths())
        self.assertEqual(self.home_snapshot(), before)
        self.assertEqual(self.files(self.repo), self.original_sources)
        for path, data in self.original_profiles.items():
            self.assertEqual(Path(path).read_bytes(), data)
        telemetry = Path(self.env['APPDATA'])/'go/telemetry'
        telemetry.mkdir(parents=True)
        (telemetry/'mode').write_text('off\n', encoding='utf-8')
        installed = self.wrapper('install.ps1', '-Yes', '-Offline', '-Json')
        self.assertEqual(installed['status'], 'complete')
        first = self.receipt()
        for target in first['entries']:
            self.assertTrue(Path(target).is_relative_to(self.base)
                            and Path(target).resolve().is_relative_to(self.base), target)
        for path in self.original_profiles:
            self.assertTrue(Path(path).is_file(), path)
            self.assertTrue(Path(path).is_symlink(), path)
            self.assertEqual(Path(path).resolve(), self.repo/'shells/powershell/profile.ps1')
        for path in self.module_paths():
            self.assertTrue(path.is_symlink())
            self.assertEqual(path.resolve(), self.repo/'shells/powershell/Modules/Dots')
            self.assertEqual(first['entries'][str(path)]['id'], 'dots:powershell-module')
        for target, source in ((self.home/'.xonshrc', 'xonsh/.xonshrc'),
                               (Path(self.env['XDG_CONFIG_HOME'])/'nushell/config.nu', 'nushell/config.nu')):
            self.assertTrue(target.is_symlink(), target)
            self.assertEqual(target.resolve(), self.repo/'shells'/source)
        binary = self.repo/'plugins/anodize/engine/.build/anodize-engine.exe'
        self.assertTrue(binary.is_file())
        self.assertEqual(binary.read_bytes()[:2], b'MZ')
        active = Path(self.env['XDG_STATE_HOME'])/'dots/current/theme'
        self.assertTrue(active.is_symlink())
        for template in (self.repo/'default/themed').glob('*.tpl'):
            self.assertTrue((active/template.name[:-4]).is_file(), template.name)
        for row in installed['items']:
            if row['id'].startswith('theme:') and row.get('target') and Path(row['target']).is_symlink():
                self.assertTrue(Path(row['target']).exists(), row)
        repeated = self.wrapper('install.ps1', '-Yes', '-Offline', '-Json')
        changes = [r for r in repeated['items'] if r['status'] not in ('unchanged', 'skipped')]
        self.assertEqual(repeated['status'], 'unchanged', json.dumps(changes, indent=2))
        self.assertEqual(self.receipt(), first)
        for app in ('blastoff', 'pkgs'):
            assets = [r for r in repeated['items'] if r['id'].startswith('dots:'+app+':')]
            self.assertIn('dots:'+app+':command', {r['id'] for r in assets})
            self.assertTrue(all(r['status'] == 'unchanged' for r in assets), assets)
        launcher = self.home/'.local/bin/dots.ps1'
        self.assertFalse(launcher.is_symlink())
        original = launcher.read_bytes()
        launcher.write_bytes(original+b'\n# Owned post-install drift\n')
        drift = self.wrapper('uninstall.ps1', '-DryRun', '-Json')
        self.assertEqual(drift['status'], 'preview')
        preserved = next(r for r in drift['items'] if r['id'] == 'dots:command')
        self.assertEqual(preserved['status'], 'preserved')
        self.assertEqual(preserved['reason'], 'target changed after installation')
        self.assertEqual(launcher.read_bytes(), original+b'\n# Owned post-install drift\n')
        self.assertEqual(self.receipt(), first)
        launcher.write_bytes(original)  # Restore only this test's injected drift.
        self.wrapper('uninstall.ps1', '-Yes', '-Json')
        self.assertFalse(self.receipt()['entries'])
        for path, data in self.original_profiles.items():
            self.assertFalse(Path(path).is_symlink(), path)
            self.assertEqual(Path(path).read_bytes(), data)
        self.assertFalse(launcher.exists())
        self.assertFalse(any(os.path.lexists(path) for path in self.module_paths()))
        self.assertFalse(active.exists())
        self.assertFalse(binary.exists())
        self.assertEqual(self.files(self.repo), self.original_sources)
        for name in ('config/nvim', 'secrets', 'profiles/windows/rainmeter/5ui7e'):
            self.assertFalse((self.repo/name/'.git').exists())


if __name__ == '__main__':
    unittest.main()
