# Native Windows standalone entry. Keep bootstrap.ps1 byte-identical.
[CmdletBinding(PositionalBinding=$false)]
param(
    [switch] $Bootstrap, [switch] $RuntimeOnly, [switch] $DeveloperMode,
    [string] $Source, [string] $Ref, [string] $Destination,
    [switch] $Help, [switch] $NoDependencies, [switch] $NoBackup, [switch] $Offline,
    [switch] $DryRun, [switch] $Yes, [switch] $Json, [switch] $Update,
    [string[]] $WithSource = @(),
    [string] $Packages,
    [switch] $Interactive, [switch] $NonInteractive, [switch] $NoClear, [switch] $NoLogo,
    [ValidateSet('core','files','themes','anodize','blastoff','pkgs','git-it','packages','fonts','leaf')][string[]] $Component = @(),
    [string[]] $Resource = @(),
    [switch] $WithDependencies, [switch] $SaveChoices,
    [string] $Fonts, [string[]] $FontTarget = @(),
    [ValidateSet('auto', 'always', 'never')][string] $Color,
    [ValidateSet('auto', 'always', 'never')][string] $Icons,
    [Parameter(ValueFromRemainingArguments = $true)][string[]] $Arguments = @()
)
$ErrorActionPreference = 'Stop'
$bootstrapOptions = @{ Source='https://github.com/5nik7/dots.git'; Ref='main'; Destination='' }
$checkoutOptions = $false
$forward = New-Object 'System.Collections.Generic.List[string]'
# Native arrays and literal argument splats both reach one argument vector.
$switches = @{
    'verbose'='--verbose'; 'v'='--verbose'; 'nobackup'='--no-backup'; 'update'='--update'
    'interactive'='--interactive'; 'noclear'='--no-clear'; 'nologo'='--no-logo'
    'withdependencies'='--with-dependencies'; 'nodependencies'='--no-dependencies'; 'savechoices'='--save-choices'
}
$values = @{
    'component'='--component'; 'resource'='--resource'; 'withsource'='--with-source'
    'packages'='--packages'; 'fonts'='--fonts'; 'fonttarget'='--font-target'; 'color'='--color'; 'icons'='--icons'
}
foreach ($key in @('Source','Ref','Destination')) {
    if ($PSBoundParameters.ContainsKey($key)) {
        if (-not $PSBoundParameters[$key]) { throw "Missing value for -$key" }
        $checkoutOptions = $true
        $bootstrapOptions[$key] = $PSBoundParameters[$key]
    }
}
foreach ($key in @('NoBackup','Verbose','Interactive','NoClear','NoLogo','Component','Resource',
                   'WithDependencies','NoDependencies','SaveChoices','Fonts','FontTarget','Update',
                   'WithSource','Packages','Color','Icons')) {
    if (-not $PSBoundParameters.ContainsKey($key)) { continue }
    if ($switches.ContainsKey($key)) {
        if ($PSBoundParameters[$key]) { $forward.Add($switches[$key]) }
    } else {
        foreach ($value in $PSBoundParameters[$key]) { $forward.Add($values[$key]); $forward.Add($value) }
    }
}
for ($i = 0; $i -lt $Arguments.Count; $i++) {
    $argument = [string]$Arguments[$i]
    if ($argument -cmatch '^--(component|resource|with-source|packages|fonts|font-target|color|icons)=') {
        $forward.Add($argument); continue
    }
    if ($argument -notmatch '^--?([A-Za-z]+|dry-run|runtime-only|developer-mode|non-interactive|no-clear|no-logo|no-backup|with-dependencies|no-dependencies|with-source|save-choices|font-target)$') {
        throw 'Unknown installer argument. Use -Help.'
    }
    $key = $argument -replace '-', ''
    switch ($key) {
        { $_ -in 'Destination', 'Source', 'Ref' } {
            if (++$i -ge $Arguments.Count -or -not $Arguments[$i]) { throw "Missing value for $argument" }
            $checkoutOptions = $true
            $bootstrapOptions[$key] = $Arguments[$i]
        }
        'Bootstrap' { }
        'Yes' { $Yes = $true }
        'y' { $Yes = $true }
        'Offline' { $Offline = $true }
        'DryRun' { $DryRun = $true }
        'Json' { $Json = $true }
        'NonInteractive' { $NonInteractive = $true }
        'DeveloperMode' { $DeveloperMode = $true }
        'RuntimeOnly' { $RuntimeOnly = $true }
        'h' { $Help = $true }
        'Help' { $Help = $true }
        { $switches.ContainsKey($_) } { $forward.Add($switches[$key]) }
        { $values.ContainsKey($_) } {
            if (++$i -ge $Arguments.Count -or $Arguments[$i] -like '-*') { throw "Missing value for $argument" }
            $forward.Add($values[$key])
            $forward.Add($Arguments[$i])
        }
        default { throw 'Unknown installer argument. Use -Help.' }
    }
}

function Test-DotsCheckout([string] $Path) {
    if (-not $Path) { return $false }
    foreach ($name in @('install.ps1','bin/dots.ps1','lib/dots/files/install.py','lib/dots/files/entry.ps1')) {
        $item = Get-Item -LiteralPath (Join-Path $Path $name) -Force -ErrorAction SilentlyContinue
        if (-not $item -or $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { return $false }
    }
    return $true
}
function Confirm-DotsBootstrap([string] $Message, [switch] $Explicit) {
    if ($Yes -and -not $Explicit) { return $true }
    if ($NonInteractive -or $Json -or [Console]::IsInputRedirected) {
        throw ($Message + ': explicit approval is required; use -Yes for preparation or -DeveloperMode for the Windows setting')
    }
    $answer = Read-Host ($Message + ' [y/N]')
    return $answer -in @('y','yes')
}
function Update-DotsBootstrapPath {
    $entries = @($env:PATH -split ';') + @([Environment]::GetEnvironmentVariable('Path','User') -split ';') + @([Environment]::GetEnvironmentVariable('Path','Machine') -split ';')
    $env:PATH = (($entries | Where-Object { $_ } | Select-Object -Unique) -join ';')
}
function Find-DotsBootstrapPython {
    # A discovery probe must not trigger Python Manager/launcher installation.
    $oldAutomatic, $oldLauncher, $oldAlways = $env:PYTHON_MANAGER_AUTOMATIC_INSTALL, $env:PYLAUNCHER_ALLOW_INSTALL, $env:PYLAUNCHER_ALWAYS_INSTALL
    try {
        $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = 'false'
        # Legacy launchers enable acquisition when either variable exists,
        # including when its value is "0". Remove both only for this probe.
        Remove-Item -LiteralPath Env:PYLAUNCHER_ALLOW_INSTALL, Env:PYLAUNCHER_ALWAYS_INSTALL -ErrorAction SilentlyContinue
        foreach ($candidate in @(Get-Command py, python3, python -CommandType Application -ErrorAction SilentlyContinue)) {
            if ($candidate.Source -like '*\WindowsApps\*' -and $candidate.Name -ne 'py.exe') { continue }
            $prefix = @(); if ($candidate.Name -in @('py','py.exe')) { $prefix = @('-3') }
            try { $found = & $candidate.Source @prefix -I -B -c 'import sys;sys.exit(1) if sys.version_info < (3,11) else print(sys.executable)' 2>$null } catch { continue }
            if ($LASTEXITCODE -eq 0 -and $found -and (Test-Path -LiteralPath ([string]@($found)[-1]) -PathType Leaf)) { return [string]@($found)[-1] }
        }
    } finally { $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = $oldAutomatic; $env:PYLAUNCHER_ALLOW_INSTALL = $oldLauncher; $env:PYLAUNCHER_ALWAYS_INSTALL = $oldAlways }
    return $null
}
function Invoke-DotsBootstrapNative([string] $Command, [string[]] $Arguments) {
    # PowerShell cannot redirect stream 1 into stream 2 (1>&2 is a parse error).
    # Keep prerequisite progress off the installer's structured stdout stream.
    & $Command @Arguments | ForEach-Object { [Console]::Error.WriteLine([string] $_) }
    if ($LASTEXITCODE -ne 0) { throw ('Prerequisite command failed (' + $LASTEXITCODE + '); completed package changes remain. Resume after resolving the error.') }
}
function Install-DotsOfficialGit {
    $oldTls = [Net.ServicePointManager]::SecurityProtocol
    try {
        [Net.ServicePointManager]::SecurityProtocol = $oldTls -bor [Net.SecurityProtocolType]::Tls12
        $release = Invoke-RestMethod -Uri 'https://api.github.com/repos/git-for-windows/git/releases/latest' -Headers @{ Accept = 'application/vnd.github+json'; 'User-Agent' = 'dots-bootstrap' }
        $architecture = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64' -or $env:PROCESSOR_ARCHITEW6432 -eq 'ARM64') { 'arm64' } else { '64-bit' }
        $assets = @($release.assets | Where-Object { $_.name -match ('^Git-[0-9.]+-' + $architecture + '\.exe$') })
        if ($assets.Count -ne 1) { throw 'No unambiguous official Git installer is available for this architecture; install Git explicitly and resume.' }
        $asset = $assets[0]
        if ($asset.browser_download_url -notmatch '^https://github\.com/git-for-windows/git/releases/download/[^/]+/Git-[0-9.]+-(64-bit|arm64)\.exe$' -or $asset.digest -notmatch '^sha256:([0-9a-f]{64})$') { throw 'Official Git installer metadata lacks a verifiable SHA-256 digest.' }
        $expectedHash = $asset.digest.Substring(7)
        $directory = Join-Path ([IO.Path]::GetTempPath()) ('dots-git-prerequisite-' + [guid]::NewGuid().ToString('N'))
        [void][IO.Directory]::CreateDirectory($directory)
        $installer = Join-Path $directory $asset.name
        Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $installer
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $installer).Hash -ine $expectedHash) { throw 'Git installer checksum mismatch; the downloaded installer was not executed.' }
        $signature = Get-AuthenticodeSignature -LiteralPath $installer
        if ($signature.Status -ne 'Valid') { throw 'Git installer signature verification failed; the downloaded installer was not executed.' }
        [Console]::Error.WriteLine('Verified Git installer: ' + $asset.name + ' (' + $signature.SignerCertificate.Subject + ')')
        $process = Start-Process -FilePath $installer -ArgumentList @('/VERYSILENT','/NORESTART','/CURRENTUSER','/SP-') -Wait -PassThru
        if ($process.ExitCode -ne 0) { throw ('Git installer failed with exit ' + $process.ExitCode + '; retained download: ' + $directory) }
        Remove-Item -LiteralPath $installer -Force
    } finally { [Net.ServicePointManager]::SecurityProtocol = $oldTls }
}
function Install-DotsOfficialPython {
    # Windows validates the signed MSIX package; Python Manager validates its
    # official runtime feed. Do not uninstall or overwrite an existing launcher.
    $manager = Get-Command pymanager -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $manager) {
        Add-AppxPackage -AppInstallerFile 'https://www.python.org/ftp/python/pymanager/pymanager.appinstaller' -ErrorAction Stop
        Update-DotsBootstrapPath
        $manager = Get-Command pymanager -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    }
    if (-not $manager) { throw 'Python Manager was installed but is not discoverable; open a new terminal and resume bootstrap.' }
    Invoke-DotsBootstrapNative $manager.Source @('install','--yes','3.14')
}
function Test-DotsBootstrapLinks([string] $Python, [string] $Parent) {
    # This probe runs only after approval, in an owned temporary directory.
    # stdin keeps Python string literals intact under PowerShell 5.1 quoting.
    'import os,pathlib,tempfile,sys; p=pathlib.Path(sys.argv[1]); p=next((x for x in (p,*p.parents) if x.is_dir())); t=tempfile.TemporaryDirectory(prefix="dots-link-probe-",dir=p); root=pathlib.Path(t.name); (root/"file").write_text("probe"); os.symlink(root/"file",root/"link"); t.cleanup()' | & $Python -B - $Parent 2>$null
    return $LASTEXITCODE -eq 0
}
function Enable-DotsBootstrapDeveloperMode {
    $command = "New-Item -Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock' -Force | Out-Null; New-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock' -Name AllowDevelopmentWithoutDevLicense -Value 1 -PropertyType DWord -Force | Out-Null"
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes('$ErrorActionPreference = ''Stop''; ' + $command))
    $engine = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    $process = Start-Process -FilePath $engine -ArgumentList @('-NoProfile','-EncodedCommand',$encoded) -Verb RunAs -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw 'Developer Mode was not enabled; required symlinks remain blocked.' }
    [Console]::Error.WriteLine('Developer Mode enabled explicitly. This Windows setting remains enabled if later setup fails.')
}

try {
    if ($Help) {
        'Usage: install.ps1 [-Destination PATH] [-Source HTTPS_OR_LOCAL_REPO] [-Ref REF]'
        '                    [-DryRun] [-Yes] [-Offline] [-DeveloperMode] [INSTALLER OPTIONS...]'
        '       install.ps1 -RuntimeOnly [-DryRun] [-Yes] [-Offline] [-Json]'
        'Use -WithDependencies or -NoDependencies to override setup preferences.'
        'Runtime-only checks Python 3.11+ without checkout or setup.'
    }
    if ($RuntimeOnly -and ($forward.Count -or $DeveloperMode -or $checkoutOptions)) {
        throw '-RuntimeOnly cannot be combined with checkout or setup options'
    }
    if (($forward -contains '--with-dependencies') -and ($forward -contains '--no-dependencies')) {
        throw 'Conflicting dependency options'
    }
    if (($forward -contains '--interactive') -and ($Yes -or $DryRun -or $NonInteractive -or $Json)) {
        throw '-Interactive conflicts with batch or preview options'
    }
    $needsSourceGit = $forward -contains '--update'
    for ($i = 0; $i -lt $forward.Count; $i++) {
        if ($forward[$i] -eq '--with-source') { $i++; $id = $forward[$i] }
        elseif ($forward[$i] -match '^--with-source=(.*)$') { $id = $Matches[1] }
        else { continue }
        if ($Offline) { throw 'Offline setup cannot acquire sources' }
        if ($id -notin 'termux', 'windows') { $needsSourceGit = $true }
    }
    if ($Offline -and $needsSourceGit) { throw 'Offline setup cannot update sources' }
    $nativeWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
    # IEX has no script path. Never trust an unrelated current directory.
    $localRoot = if (-not $RuntimeOnly -and $MyInvocation.MyCommand.CommandType -eq 'ExternalScript' -and
        $PSCommandPath -and (Test-DotsCheckout $PSScriptRoot)) { $PSScriptRoot }
    if (-not $nativeWindows -and (-not $localRoot -or $RuntimeOnly -or $bootstrapOptions.Destination -or $DeveloperMode)) {
        throw 'Use install.sh for Termux/Linux/WSL; standalone install.ps1 requires native Windows.'
    }
    $existing = $false
    if (-not $RuntimeOnly) {
        if (-not $bootstrapOptions.Destination) {
            $bootstrapOptions.Destination = if ($localRoot) { $localRoot } else { Join-Path $HOME 'dots' }
        }
        if ($bootstrapOptions.Destination.StartsWith('~/') -or $bootstrapOptions.Destination.StartsWith('~\')) {
            $bootstrapOptions.Destination = Join-Path $HOME $bootstrapOptions.Destination.Substring(2)
        }
        $bootstrapOptions.Destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($bootstrapOptions.Destination)
        if ($bootstrapOptions.Ref -match '^-|[\s:\x00-\x1f]') { throw 'Invalid bootstrap ref.' }
        if (-not [IO.Path]::IsPathRooted($bootstrapOptions.Source)) {
            $uri = [Uri]$bootstrapOptions.Source
            if ($uri.Scheme -ne 'https' -or -not $uri.Host -or $uri.UserInfo -or $uri.Query -or $uri.Fragment -or $bootstrapOptions.Source.Contains('\')) {
                throw 'Source must be HTTPS without credentials/parameters, or an absolute local repository path.'
            }
        }
        if (($bootstrapOptions.Source + $bootstrapOptions.Destination) -match '[\x00-\x1f\x7f]') { throw 'Bootstrap paths must not contain control characters.' }
        $destinationItem = Get-Item -LiteralPath $bootstrapOptions.Destination -Force -ErrorAction SilentlyContinue
        $existing = $null -ne $destinationItem
        if ($existing -and (($destinationItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -or -not (Test-DotsCheckout $bootstrapOptions.Destination))) {
            throw 'Destination is occupied by something other than a Dots checkout.'
        }
    }
    $python = Find-DotsBootstrapPython
    if ($Help -and (-not $existing -or -not $python)) { return }
    if (-not $nativeWindows -and (-not $python -or -not $existing)) { throw 'Use install.sh for runtime preparation outside Windows.' }
    $needGit = -not $RuntimeOnly -and (-not $existing -or $needsSourceGit)
    if ($needGit) { $git = Get-Command git -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1 }
    $missing = @()
    if (-not $python) { $missing += 'Python 3.11+' }
    if ($needGit -and -not $git) { $missing += 'Git' }
    if ($nativeWindows -and ($missing.Count -or ($DryRun -and -not $existing))) {
        $winget = Get-Command winget -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    }
    if ($DryRun -and (-not $existing -or $missing.Count)) {
        $preview = @{ schema = 1; status = 'planned'; destination = $bootstrapOptions.Destination; source = $bootstrapOptions.Source; ref = $bootstrapOptions.Ref; missing = $missing; manager = if ($winget) { 'winget' } else { 'official-installers' }; symlinks = 'capability checked after approval'; platform = 'windows'; runtime_only = [bool]$RuntimeOnly }
        if ($Json) { $preview | ConvertTo-Json -Depth 5 -Compress } else { $preview | Format-List; 'No changes made.' }
        return
    }
    if ($missing.Count -and -not $Help) {
        if (($Offline -or $forward -contains '--no-dependencies')) { throw ('Setup requires preinstalled ' + ($missing -join ', ')) }
        [Console]::Error.WriteLine('Prepare: ' + ($missing -join ', ') + $(if ($winget) { ' using WinGet (user scope)' } else { ' using official signed installers' }))
        if (-not (Confirm-DotsBootstrap 'Install these prerequisites? Package changes remain if later setup fails.')) { exit 130 }
        if (-not $python) {
            if ($winget) { Invoke-DotsBootstrapNative $winget.Source @('install','--id','Python.Python.3.14','--exact','--source','winget','--scope','user','--accept-package-agreements','--disable-interactivity') }
            else { Install-DotsOfficialPython }
        }
        if ($needGit -and -not $git) {
            if ($winget) { Invoke-DotsBootstrapNative $winget.Source @('install','--id','Git.Git','--exact','--source','winget','--scope','user','--accept-package-agreements','--disable-interactivity') }
            else { Install-DotsOfficialGit }
        }
        Update-DotsBootstrapPath
        $python = Find-DotsBootstrapPython
        if ($needGit) { $git = Get-Command git -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1 }
        if (-not $python -or ($needGit -and -not $git)) { throw 'Installed prerequisites are not available yet. Open a new terminal and resume; completed package changes remain.' }
    }
    if ($RuntimeOnly) {
        if ($Json) { '{"schema":1,"status":"complete","runtime_only":true}' }
        return
    }
    if (-not $existing) {
        if ($Offline) { throw 'Offline bootstrap requires an existing checkout.' }
        if (-not (Confirm-DotsBootstrap ('Fetch ' + $bootstrapOptions.Source + ' at ' + $bootstrapOptions.Ref + ' into ' + $bootstrapOptions.Destination + '?'))) { exit 130 }
        @'
# Shared with install.ps1. No shell interpolation or Git hooks in the staged checkout.
import ctypes, json, os, pathlib, subprocess, sys, tempfile

destination = pathlib.Path(sys.argv[1]).absolute()
source, ref, executable = sys.argv[2:]
protocol = 'https' if source.startswith('https://') else 'file'
if protocol not in os.environ.get('GIT_ALLOW_PROTOCOL', protocol).split(':'):
    raise SystemExit('dots bootstrap: Git transport disabled')
if destination.exists() or destination.is_symlink():
    raise SystemExit('dots bootstrap: destination became occupied')
destination.parent.mkdir(parents=True, exist_ok=True)
stage = pathlib.Path(tempfile.mkdtemp(prefix='.' + destination.name + '.bootstrap-', dir=destination.parent))
journal = stage / 'journal.json'

def record(status, **extra):
    pending = stage / 'journal.next'
    with pending.open('w', encoding='utf-8') as stream:
        json.dump(dict(schema=1, status=status, destination=str(destination), source=source, ref=ref, **extra), stream)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(pending, journal)

env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
env.update(GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never', GIT_CONFIG_NOSYSTEM='1',
           GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL=protocol, GIT_LFS_SKIP_SMUDGE='1')

def git(*args):
    command = [executable, '-c', 'core.hooksPath=' + str(stage / 'no-hooks'),
               '-c', 'submodule.recurse=false', '-c', 'credential.helper=', *args]
    try:
        return subprocess.check_output(command, env=env, cwd=stage, stderr=subprocess.PIPE,
                                       stdin=subprocess.DEVNULL, timeout=180).decode().strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        raise ValueError('Git acquisition failed; retained journal: ' + str(journal)) from error

record('preparing')
try:
    checkout = stage / 'checkout'
    git('init', '--', str(checkout))
    git('-C', str(checkout), 'remote', 'add', 'origin', source)
    git('-C', str(checkout), 'fetch', '--depth=1', '--no-tags', '--no-recurse-submodules', 'origin', ref)
    branch = ref.removeprefix('refs/heads/')
    tracking = 'refs/remotes/origin/' + branch
    if git('-C', str(checkout), 'branch', '--remotes', '--list', '--format=%(refname)', tracking.removeprefix('refs/remotes/')) == tracking:
        git('-C', str(checkout), 'checkout', '--track', '-b', branch, tracking)
    else:
        git('-C', str(checkout), 'checkout', '--detach', 'FETCH_HEAD')
    commit = git('-C', str(checkout), 'rev-parse', 'HEAD')
    names = ('install.ps1', 'bin/dots.ps1', 'lib/dots/files/entry.ps1') if os.name == 'nt' else ('install.sh', 'bin/dots', 'bin/dots.ps1')
    for name in (*names, 'lib/dots/files/install.py'):
        path = checkout / name
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(checkout.resolve()):
            raise ValueError('acquired source lacks the Dots setup layout')
    record('prepared', commit=commit)
    if os.name == 'nt':
        os.rename(checkout, destination)
    else:
        libc = ctypes.CDLL(None, use_errno=True)
        rename = getattr(libc, 'renameat2', None)
        if rename is None:
            raise ValueError('atomic no-replace checkout publication is unavailable')
        rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        if rename(-100, os.fsencode(checkout), -100, os.fsencode(destination), 1):
            raise OSError(ctypes.get_errno(), 'checkout publication failed')
    record('committed', commit=commit)
except BaseException as error:
    record('failed')
    print('dots bootstrap: ' + str(error), file=sys.stderr)
    sys.exit(1)
'@ | & $python -I -B - $bootstrapOptions.Destination $bootstrapOptions.Source $bootstrapOptions.Ref $git.Source
        if ($LASTEXITCODE -ne 0) { throw 'Checkout acquisition failed. Managed setup was not applied.' }
    }
    if ($nativeWindows -and -not $DryRun -and -not $Help -and -not (Test-DotsBootstrapLinks $python $bootstrapOptions.Destination)) {
        if (-not $DeveloperMode -and -not (Confirm-DotsBootstrap 'Enable Windows Developer Mode for symlinks? Administrator approval is required.' -Explicit)) { throw 'Symlink capability was declined; managed setup was not applied.' }
        Enable-DotsBootstrapDeveloperMode
        if (-not (Test-DotsBootstrapLinks $python $bootstrapOptions.Destination)) { throw 'Symlinks are still unavailable on this filesystem; managed setup was not applied.' }
    }
    $cli = @('install') + $forward.ToArray()
    if ($Help) { $cli += '--help' }
    if ($Offline) { $cli += '--offline' }
    if ($Yes) { $cli += '--yes' }; if ($DryRun) { $cli += '--dry-run' }
    if ($NonInteractive) { $cli += '--non-interactive' }; if ($Json) { $cli += '--json' }
    . (Join-Path $bootstrapOptions.Destination 'lib/dots/files/entry.ps1')
    Invoke-DotsFiles $bootstrapOptions.Destination 'install' $cli @{} $python
    exit $script:DotsFilesExitCode
} catch {
    [Console]::Error.WriteLine('dots bootstrap: ' + $_.Exception.Message)
    exit 1
}
