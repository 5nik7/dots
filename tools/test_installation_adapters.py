#!/usr/bin/env python3
"""Native entry-point and presentation checks in disposable roots."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PWSH = (shutil.which(os.environ['DOTS_TEST_POWERSHELL']) if os.environ.get('DOTS_TEST_POWERSHELL')
        else shutil.which('pwsh') or (shutil.which('powershell') if os.name == 'nt' else None))
if os.environ.get('DOTS_TEST_POWERSHELL') and not PWSH:
    raise SystemExit('required PowerShell engine unavailable: ' + os.environ['DOTS_TEST_POWERSHELL'])


class Adapters(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='dots adapters ü ')
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.home=self.base/'home'
        self.repo=self.base/'repo'
        self.home.mkdir()
        self.repo.mkdir()
        self.runtime = self.base/'runtime'
        self.runtime.mkdir()
        # Copy the controller dependency closure; this fixture deliberately has
        # no theme publisher or application payloads to activate.
        shutil.copytree(ROOT/'lib/dots',self.repo/'lib/dots',
                        ignore=shutil.ignore_patterns('themes','__pycache__','*.pyc'))
        (self.repo/'bin').mkdir()
        for name in ('dots','dots.ps1','dots-files-install','dots-files-uninstall','dots-files-check','dots-files-stash','dots-files-edit','dots-files-repair'):
            shutil.copy2(ROOT/'bin'/name,self.repo/'bin'/name)
        for name in ('install.sh','uninstall.sh','install.ps1','uninstall.ps1'):
            shutil.copy2(ROOT/name,self.repo/name)
        (self.repo/'.dots').mkdir()
        (self.repo/'settings').write_text('fixture settings\n')
        platforms=['termux','linux','wsl','windows']
        (self.repo/'.dots/sources.json').write_text(json.dumps(dict(schema=1,sources=[dict(id='dots',path='.',roots=['.'],platforms=platforms)])))
        (self.repo/'.dots/files.json').write_text(json.dumps(dict(schema=1,repository='dots',resources=[dict(id='example',app='example',category='config',source='settings',target='${CONFIG}/example/settings',strategy='link',platforms=platforms)])))
        self.env=dict(os.environ,HOME=str(self.home),USERPROFILE=str(self.home),DOTS=str(self.repo),
                      XDG_CONFIG_HOME=str(self.home/'.config'),XDG_STATE_HOME=str(self.home/'.state'),
                      XDG_CACHE_HOME=str(self.home/'.cache'),XDG_DATA_HOME=str(self.home/'.data'),
                      APPDATA=str(self.home/'Roaming'),LOCALAPPDATA=str(self.home/'Local'),
                      CODEX_HOME=str(self.home/'.codex'),CLAUDE_CONFIG_DIR=str(self.home/'.claude'),PI_CODING_AGENT_DIR=str(self.home/'.pi'),
                      TEMP=str(self.runtime),TMP=str(self.runtime),TMPDIR=str(self.runtime),
                      PSModulePath=str(self.runtime/'modules'),
                      PSModuleAnalysisCachePath=str(self.runtime/'ModuleAnalysisCache'),
                      POWERSHELL_TELEMETRY_OPTOUT='1',POWERSHELL_UPDATECHECK='Off',
                      DOTNET_MultiCoreJitNoProfileGather='1',
                      PYTHONUTF8='1',PYTHONIOENCODING='utf-8',PYTHONDONTWRITEBYTECODE='1',
                      DOTS_COLOR='never',DOTS_ICONS='never',TERM='xterm-256color')
        for key in ('EZA_CONFIG_DIR', 'DOTS_APP_EZA_CONFIG', 'DOTS_APP_LEAF_CONFIG', 'BAT_CONFIG_DIR',
                    'BAT_CONFIG_PATH', 'DOTS_APP_BAT_CONFIG', 'DOTS_POWERSHELL', 'DOTS_POWERSHELL_PROFILE', 'DOTS_POWERSHELL_PROFILES'):
            self.env.pop(key, None)

    def run_command(self, argv, ok=True, **env):
        result=subprocess.run(list(map(str,argv)),env=dict(self.env,**env),stdin=subprocess.DEVNULL,
                              capture_output=True,text=True,timeout=30,cwd=self.home)
        if ok:self.assertEqual(result.returncode,0,result.stderr+'\n'+result.stdout)
        else:self.assertNotEqual(result.returncode,0)
        return result

    def native_home_baseline(self):
        # The selected engine creates its own StartupProfileData files even with
        # -NoProfile. Establish that runtime baseline before Dots previews.
        if not PWSH:
            self.skipTest('PowerShell unavailable; native runtime baseline not verified')
        self.run_command([PWSH,'-NoProfile','-NonInteractive','-Command',
                          'Import-Module Microsoft.PowerShell.Management,Microsoft.PowerShell.Utility; exit 0'])
        return self.nonruntime_home_paths()

    def nonruntime_home_paths(self):
        # Both native engines may lazily create these files on module discovery,
        # including from the nested no-profile engine used to discover $PROFILE.
        # Do not exempt arbitrary AppData/config/state files from preview checks.
        roots = [self.home/name for name in ('AppData/Local/Microsoft/PowerShell',
                 'AppData/Local/Microsoft/Windows/PowerShell')]
        allowed_dirs = {self.home/'AppData/Roaming'}
        for root in roots:
            allowed_dirs.update(path for path in (root, *root.parents)
                                if path != self.home and self.home in path.parents)
        result = {}
        for path in self.home.rglob('*'):
            info = path.lstat()
            runtime_file = path.parent in roots and path.name == 'StartupProfileData-NonInteractive'
            if path in allowed_dirs or runtime_file:
                self.assertFalse(path.is_symlink(), str(path))
                self.assertFalse(getattr(info, 'st_file_attributes', 0) & 0x400, str(path))
                self.assertTrue(path.is_file() if runtime_file else path.is_dir(), str(path))
                continue
            content = ('link', os.readlink(path)) if path.is_symlink() else (
                ('directory',) if path.is_dir() else ('file', path.read_bytes()))
            result[str(path.relative_to(self.home))] = (info.st_mode, info.st_mtime_ns, content)
        return result

    def test_native_runtime_cache_allowance_rejects_other_writes_and_types(self):
        root = self.home/'AppData/Local/Microsoft/Windows/PowerShell'
        root.mkdir(parents=True)
        profile = root/'StartupProfileData-NonInteractive'
        profile.write_bytes(b'owned runtime fixture')
        self.assertEqual(self.nonruntime_home_paths(), {})
        unexpected = root/'unrelated-dots-cache'
        unexpected.write_bytes(b'not a runtime profile')
        self.assertIn(str(unexpected.relative_to(self.home)), self.nonruntime_home_paths())
        unexpected.unlink()
        profile.unlink()
        profile.mkdir()
        with self.assertRaises(AssertionError):
            self.nonruntime_home_paths()

    @unittest.skipUnless(PWSH, 'PowerShell unavailable; installer Python guard not verified')
    def test_native_installer_python_probe_disables_acquisition_and_restores_environment(self):
        quote = lambda value: "'" + str(value).replace("'", "''") + "'"
        # Evaluate only the production discovery function, with Get-Command and
        # its selected launcher replaced. Never execute installer entry logic.
        script = r'''
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$tokens = $null; $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(SCRIPT, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw ($errors | Out-String) }
$helper = $ast.Find({ param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Find-DotsBootstrapPython' }, $true)
if (-not $helper) { throw 'installer Python discovery helper is missing' }
. ([scriptblock]::Create($helper.Extent.Text))
function Get-Command { [pscustomobject]@{ Name = 'py.exe'; Source = 'Invoke-FixturePython' } }
function Invoke-FixturePython {
    $script:probed = $true
    $script:guarded = ($env:PYTHON_MANAGER_AUTOMATIC_INSTALL -eq 'false' -and
        -not (Test-Path Env:PYLAUNCHER_ALLOW_INSTALL) -and
        -not (Test-Path Env:PYLAUNCHER_ALWAYS_INSTALL))
    $script:prefix = $args[0]
    if ($script:failure -eq 'throw') { throw 'fixture missing runtime' }
    $global:LASTEXITCODE = if ($script:failure -eq 'exit') { 1 } else { 0 }
    return PYTHON
}
$results = @(foreach ($initial in @($null, '0', '1')) {
    foreach ($failure in @('none', 'throw', 'exit')) {
        $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = $initial
        $env:PYLAUNCHER_ALLOW_INSTALL = $initial
        $env:PYLAUNCHER_ALWAYS_INSTALL = $initial
        $script:probed = $false; $script:guarded = $false; $script:failure = $failure
        $script:prefix = $null
        $found = Find-DotsBootstrapPython
        [pscustomobject]@{
            probed = $script:probed; guarded = $script:guarded; prefix = $script:prefix
            found = $found; failure = $failure
            restored = ($env:PYTHON_MANAGER_AUTOMATIC_INSTALL -ceq $initial -and
                $env:PYLAUNCHER_ALLOW_INSTALL -ceq $initial -and
                $env:PYLAUNCHER_ALWAYS_INSTALL -ceq $initial)
        }
    }
})
ConvertTo-Json -InputObject $results -Compress
'''.replace('SCRIPT', quote(self.repo/'install.ps1')).replace('PYTHON\n', quote(sys.executable)+'\n')
        encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
        result = self.run_command([PWSH, '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded])
        rows = json.loads(result.stdout)
        self.assertEqual(len(rows), 9)
        for row in rows:
            self.assertTrue(row['probed'], row)
            self.assertTrue(row['guarded'], row)
            self.assertTrue(row['restored'], row)
            self.assertEqual(row['prefix'], '-3', row)
            self.assertEqual(row['found'], sys.executable if row['failure'] == 'none' else None, row)

    @unittest.skipIf(os.name=='nt','POSIX shell entry points')
    def test_shell_entry_points_and_setup_routing(self):
        for cmd in ([self.repo/'install.sh'],[self.repo/'bin/dots','init','--setup'],[self.repo/'bin/dots','files','install']):
            doc=json.loads(self.run_command([*cmd,'--dry-run','--json','-v']).stdout)
            self.assertEqual(doc['action'],'install')
        self.assertFalse(list(self.home.iterdir()))
        result=self.run_command([self.repo/'install.sh','--no-dependencies','--yes','--verbose'])
        self.assertIn('Linked',result.stderr)
        result=self.run_command([self.repo/'uninstall.sh','--yes','-v'])
        self.assertIn('Removed',result.stderr)
        self.assertFalse((self.home/'.config/example/settings').exists())

    @unittest.skipIf(os.name=='nt','Bash hook generation')
    def test_hook_bytes_and_setup_completion(self):
        cmd=[self.repo/'bin/dots']
        before=self.run_command([*cmd,'init','bash']).stdout
        after=self.run_command([*cmd,'--color=always','--icons=always','init','bash']).stdout
        self.assertEqual(before,after)
        self.assertNotIn('\x1b',after)
        out=self.run_command([*cmd,'__complete','bash','3','--','dots','init','--setup','']).stdout
        self.assertIn('--dry-run',out)
        self.assertIn('--with-source',out)
        self.assertIn('candidate\t--verbose\t',out)
        self.assertIn('candidate\t-v\t',out)
        for route in (['init','--setup'],['files','install'],['files','uninstall']):
            words=['dots',*route,'--component','l']
            candidates=self.run_command([*cmd,'__complete','bash',str(len(words)-1),'--',*words]).stdout
            self.assertIn('candidate\tleaf\t',candidates)
            native=self.run_command([sys.executable,'-B',self.repo/'lib/dots/cli.py','__complete',*route,'--component','l']).stdout
            self.assertIn('leaf',native)
        self.assertFalse(list(self.home.iterdir()))

    def test_help_json_and_plain_presentation(self):
        cmd=[sys.executable,'-B',self.repo/'lib/dots/files/install.py','install']
        help_out=self.run_command([*cmd,'--help','--color=always']).stdout
        self.assertIn('\x1b[',help_out)
        self.assertIn('--dry-run',help_out)
        for width in ('40','80','120'):
            result=self.run_command([*cmd,'--dry-run','--color=always'],COLUMNS=width)
            self.assertIn('\x1b[95m',result.stdout)
            self.assertNotIn('\r',result.stderr)
            self.assertIn('No changes made.',result.stdout)
        result=self.run_command([*cmd,'--dry-run','--json','--color=always','--icons=always'])
        json.loads(result.stdout)
        self.assertNotIn('\x1b',result.stdout+result.stderr)
        result=self.run_command([*cmd,'--dry-run'],NO_COLOR='1')
        self.assertNotIn('\x1b',result.stdout+result.stderr)
        self.assertFalse(list(self.home.iterdir()))

    def test_native_target_mapping_and_missing_profile(self):
        path=self.repo/'.dots/files.json'
        doc=json.loads(path.read_text())
        doc['resources'][0]['targets']={'windows':'${APPDATA}/Code/User/settings.json'}
        doc['resources'].append(dict(id='profile',app='powershell',category='shell',source='settings',
                                    target='${POWERSHELL_PROFILE}',strategy='link',platforms=['windows']))
        doc['resources'].append(dict(id='module',app='powershell',category='shell',source='bin',
                                    target='${POWERSHELL_MODULES}/Dots',strategy='directory-link',platforms=['windows']))
        path.write_text(json.dumps(doc))
        cmd=[sys.executable,'-B',self.repo/'lib/dots/files/catalog.py','list','--platform','windows','--json']
        out=json.loads(self.run_command(cmd,DOTS_POWERSHELL_PROFILE='').stdout)
        rows={r['id']:r for r in out['resources']}
        self.assertEqual(Path(rows['dots:example']['target']),self.home/'Roaming/Code/User/settings.json')
        self.assertIsNone(rows['dots:profile']['target'])
        self.assertIsNone(rows['dots:module']['target'])
        profile=self.home/'Documents/profile.ps1'
        out=json.loads(self.run_command(cmd,DOTS_POWERSHELL_PROFILE=str(profile)).stdout)
        self.assertEqual(Path(next(r for r in out['resources'] if r['id']=='dots:profile')['target']),profile)
        self.assertEqual(Path(next(r for r in out['resources'] if r['id']=='dots:module')['target']),
                         profile.parent/'Modules/Dots')
        for suffix in ('', '/.', '/../elsewhere'):
            doc['resources'][-1]['target'] = '${POWERSHELL_MODULES}' + suffix
            path.write_text(json.dumps(doc))
            self.run_command(cmd, ok=False, DOTS_POWERSHELL_PROFILE=str(profile))
        self.assertFalse(list(self.home.iterdir()))

    @unittest.skipUnless(PWSH, 'PowerShell unavailable; native check route not verified')
    def test_native_catalog_check(self):
        (self.repo/'settings').unlink()
        cmd=[PWSH,'-NoProfile','-File',str(self.repo/'bin/dots.ps1'),'files','check']
        preview=json.loads(self.run_command([*cmd,'--dry-run','--json','-v']).stdout)
        self.assertEqual(preview['counts']['eligible'],1)
        result=json.loads(self.run_command([*cmd,'--yes','--json']).stdout)
        self.assertEqual(result['counts']['removed'],1)
        self.assertEqual(json.loads((self.repo/'.dots/files.json').read_text())['resources'],[])

    @unittest.skipUnless(PWSH, 'PowerShell unavailable; native mapping routes not verified')
    def test_native_mapping_routes(self):
        cmd=[PWSH,'-NoProfile','-File',str(self.repo/'bin/dots.ps1'),'files']
        preview=json.loads(self.run_command([*cmd,'stash','dots:example','--dry-run','--json']).stdout)
        self.assertEqual(preview['status'],'preview')
        self.run_command([*cmd,'stash','dots:example','--yes'])
        self.run_command([*cmd,'edit','dots:example','--target','${CONFIG}/new','--yes'])
        row=json.loads((self.repo/'.dots/files.json').read_text())['resources'][0]
        self.assertFalse(row['enabled'])
        self.assertEqual(row['target'],'${CONFIG}/new')

    @unittest.skipUnless(PWSH, 'PowerShell unavailable; native repair acceptance pending')
    def test_native_repair_route(self):
        before = self.native_home_baseline()
        cmd = [PWSH, '-NoProfile', '-File', str(self.repo/'bin/dots.ps1'), 'files', 'repair']
        preview = json.loads(self.run_command([*cmd, '--dry-run', '--json']).stdout)
        self.assertEqual(preview['counts']['eligible'], 1)
        self.assertEqual(self.nonruntime_home_paths(), before)
        result = self.run_command([*cmd, '--yes', '--json'], ok=False) if os.name == 'nt' and not self.link_capability() else self.run_command([*cmd, '--yes', '--json'])
        if result.returncode:
            self.assertIn('symbolic links unavailable', result.stderr)
        else:
            self.assertEqual(json.loads(result.stdout)['counts']['repaired'], 1)
            self.assertEqual(json.loads(self.run_command([*cmd, '--yes', '--json']).stdout)['status'], 'unchanged')

    def link_capability(self):
        path = self.base/'repair-link-probe'
        try:
            path.symlink_to(self.repo/'settings')
            path.unlink()
            return True
        except OSError:
            return False

    @unittest.skipIf(os.name=='nt','POSIX owned terminal')
    def test_owned_terminal_progress_and_widths(self):
        from progress_terminal_fixture import visible_rows
        import pty
        import fcntl
        import struct
        import termios
        import re
        code='''import sys,time
sys.path.insert(0,sys.argv[1])
import install
original=install.Installation.plan_install
def slow(self,*args,**kwargs):
    original(self,*args,**kwargs)
    time.sleep(0.7)
install.Installation.plan_install=slow
sys.exit(install.main(['install','--no-dependencies','--yes']))
'''
        for width in (40,80,120):
            master,slave=pty.openpty()
            try:
                fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack('HHHH',24,width,0,0))
                proc=subprocess.Popen([sys.executable,'-B','-c',code,str(self.repo/'lib/dots/files')],
                                      stdin=slave,stdout=slave,stderr=slave,
                                      env=dict(self.env,DOTS_COLOR='always',DOTS_PROGRESS='auto',COLUMNS=str(width)))
                os.close(slave);slave=None
                chunks=[]
                while True:
                    try:
                        block=os.read(master,65536)
                    except OSError:break
                    if not block:break
                    chunks.append(block)
                self.assertEqual(proc.wait(timeout=20),0)
                output=b''.join(chunks).decode(errors='replace')
                self.assertIn(b'Plan install', visible_rows(b''.join(chunks)))
                self.assertIn('\x1b[96m',output)
                plain=re.sub(r'\x1b\[[0-9;]*m','',output)
                self.assertIn('Dots install',plain)
                self.assertIn('Completed.',plain)
                self.assertNotIn('\x1b[?25l',output)
            finally:
                os.close(master)
                if slave is not None:os.close(slave)

    @unittest.skipUnless(PWSH,'PowerShell unavailable')
    def test_native_powershell_wrappers(self):
        before = self.native_home_baseline()
        def quote(path):return "'"+str(path).replace("'","''")+"'"
        # Override the host profile explicitly; never inspect the runner's profile.
        prefix="$PROFILE = "+quote(self.home/'profile.ps1')+"; $PROFILE | Add-Member -NotePropertyName CurrentUserCurrentHost -NotePropertyValue $PROFILE -Force; "
        for script,args in [('install.ps1','-DryRun -Json -Verbose'),('uninstall.ps1','-DryRun -Json -Verbose'),('bin/dots.ps1','init --setup --dry-run --json')]:
            out=self.run_command([PWSH,'-NoProfile','-NonInteractive','-Command',prefix+'& '+quote(self.repo/script)+' '+args+'; exit $LASTEXITCODE'])
            json.loads(out.stdout)
        out=self.run_command([PWSH,'-NoProfile','-NonInteractive','-Command',prefix+'& '+quote(self.repo/'install.ps1')+' -DryRun -Verbose; exit $LASTEXITCODE'])
        self.assertIn('Would create',out.stderr)
        self.assertEqual(self.nonruntime_home_paths(), before)

    @unittest.skipUnless(os.name=='nt','Native Windows capability check')
    def test_native_windows_link_or_explicit_refusal(self):
        cmd=[sys.executable,'-B',self.repo/'lib/dots/files/install.py','install','--no-dependencies','--yes','--json']
        result=subprocess.run(list(map(str,cmd)),env=self.env,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=30)
        target=self.home/'.config/example/settings'
        if result.returncode:
            self.assertIn('symbolic links unavailable',result.stderr)
            self.assertFalse(target.exists())
            self.assertFalse((self.home/'.state/dots/installation.json').exists())
        else:
            self.assertTrue(target.is_symlink())
            self.assertEqual(target.read_text(),'fixture settings\n')
            self.run_command([sys.executable,'-B',self.repo/'lib/dots/files/install.py','uninstall','--yes'])
            self.assertFalse(target.exists())


if __name__=='__main__':
    unittest.main(verbosity=2)
