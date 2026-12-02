param([string] $StartupDirectory)

if (-not $StartupDirectory) {
    # Native filesystem resolution, including symlinked parents and junctions.
    # Startup files must find the checkout before shared helpers can be located.
    function Resolve-DotsStartupPath {
        param([string] $Path, [int] $Links = 0)
        if ($Links -gt 40) { throw 'dots: PowerShell startup symlink loop' }
        $absolute = [IO.Path]::GetFullPath($Path)
        $resolved = [IO.Path]::GetPathRoot($absolute)
        $parts = $absolute.Substring($resolved.Length).Split([IO.Path]::DirectorySeparatorChar)
        foreach ($part in $parts) {
            if (-not $part) { continue }
            $candidate = Join-Path $resolved $part
            $item = Get-Item -LiteralPath $candidate -Force -ErrorAction Stop
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                $target = @($item.Target)[0]
                if (-not $target) { throw 'dots: unsupported PowerShell startup link' }
                if (-not [IO.Path]::IsPathRooted($target)) { $target = Join-Path $resolved $target }
                $resolved = Resolve-DotsStartupPath $target ($Links + 1)
            } else { $resolved = $candidate }
        }
        return $resolved
    }
    try {
        $dotsStartupFile = Resolve-DotsStartupPath $PSCommandPath
        $dotsStartupDirectory = Split-Path -Parent $dotsStartupFile
        $dotsStartupRoot = Split-Path -Parent (Split-Path -Parent $dotsStartupDirectory)
        if (-not (Test-Path -LiteralPath (Join-Path $dotsStartupDirectory 'environment.ps1') -PathType Leaf) -or
            -not (Test-Path -LiteralPath (Join-Path $dotsStartupRoot 'bin/dots.ps1') -PathType Leaf)) {
            throw 'dots: PowerShell startup requires the Dots checkout layout'
        }
    } finally { Remove-Item Function:\Resolve-DotsStartupPath }

} else {
    $dotsStartupDirectory = $StartupDirectory
    $dotsStartupRoot = Split-Path -Parent (Split-Path -Parent $StartupDirectory)
}
$env:DOTS = $dotsStartupRoot
Remove-Variable dotsStartupFile, dotsStartupDirectory, dotsStartupRoot, StartupDirectory -ErrorAction Ignore
. (Join-Path $env:DOTS 'lib/dots/shell/debug.ps1')
Write-DotsDebugEvent begin 'shells/powershell/environment.ps1' module
. (Join-Path $env:DOTS 'shells/powershell/environment.ps1')
Write-DotsDebugEvent end 'shells/powershell/environment.ps1' module ([int](-not $?))
$dotsLaunchArgs = [Environment]::GetCommandLineArgs()
$dotsInteractive = $dotsLaunchArgs -notcontains '-NonInteractive' -and
    ($dotsLaunchArgs -contains '-NoExit' -or
     -not ($dotsLaunchArgs | Where-Object { $_ -match '^-(Command|c|File|f|EncodedCommand|ec)$' }))
if ($dotsInteractive) {
    $dotsProfilePrompt = $false
    foreach ($dotsProfileStage in 'init', 'local') {
        if ($dotsProfileStage -eq 'local') {
            Write-DotsDebugEvent begin 'shells/powershell/interactive.ps1' module
            . (Join-Path $env:DOTS 'shells/powershell/interactive.ps1')
            Write-DotsDebugEvent end 'shells/powershell/interactive.ps1' module ([int](-not $?))
        }
        foreach ($dotsProfileDirectory in $global:DotsProfileShellDirs) {
            $dotsProfileHook = Join-Path $dotsProfileDirectory ($dotsProfileStage + '.ps1')
            if (Test-Path -LiteralPath $dotsProfileHook -PathType Leaf) {
                $dotsBeforeProfilePrompt = $function:prompt
                . $dotsProfileHook
                if ($function:prompt -ne $dotsBeforeProfilePrompt -and $function:prompt -ne $global:_DotsPromptWrapper) {
                    Install-DotsPrompt -Renderer $function:prompt
                    if ($global:__ShellInteg_Installed) { __ShellInteg_Rearm }
                    $dotsProfilePrompt = $true
                }
            }
        }
    }
    Remove-Variable dotsProfilePrompt, dotsBeforeProfilePrompt, dotsProfileStage, dotsProfileDirectory, dotsProfileHook -ErrorAction Ignore
    & {
        $windowsPaths = [IO.Path]::DirectorySeparatorChar -eq '\'
        $comparer = if ($windowsPaths) { [StringComparer]::OrdinalIgnoreCase } else { [StringComparer]::Ordinal }
        $seen = [Collections.Generic.HashSet[string]]::new($comparer)
        $cwd = $ExecutionContext.SessionState.Path.CurrentFileSystemLocation.ProviderPath
        $kept = foreach ($entry in ([string]$env:PATH).Split([IO.Path]::PathSeparator)) {
            if (-not $entry) { continue }
            $key = if ($windowsPaths) { $entry.Replace('\', '/') } else { $entry }
            $trimmed = $key.TrimEnd('/')
            if ($trimmed.Length -lt $key.Length) {
                # Preserve the distinction between C: and the drive root C:/.
                $key = if (-not $trimmed -or ($windowsPaths -and $trimmed.EndsWith(':'))) { $trimmed + '/' } else { $trimmed }
            }
            if ($seen.Contains($key)) { continue }
            try {
                # PowerShell's current filesystem location can differ from the
                # process cwd. Drive-relative paths use the named drive's cwd.
                $probe = if ($windowsPaths -and $key -match '^[a-z]:(?!/)') {
                    $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($entry)
                } elseif ($windowsPaths -and $key.StartsWith('/') -and -not $key.StartsWith('//')) {
                    [IO.Path]::Combine([IO.Path]::GetPathRoot($cwd), $entry.Substring(1))
                } else { [IO.Path]::Combine($cwd, $entry) }
                $directory = [IO.DirectoryInfo]::new($probe)
            }
            catch [System.Management.Automation.DriveNotFoundException] { continue }
            catch [ArgumentException] { continue }
            catch [NotSupportedException] { continue }
            catch [IO.IOException] { continue }
            if (-not $directory.Exists) { continue }
            if ($windowsPaths -and ($directory.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                # Windows can report directory attributes for a broken link.
                # Opening the target also works for an empty directory in 5.1.
                try {
                    $iterator = $directory.EnumerateFileSystemInfos().GetEnumerator()
                    try { [void]$iterator.MoveNext() } finally { $iterator.Dispose() }
                } catch [IO.IOException] { continue }
                catch [UnauthorizedAccessException] { } # A directory can allow traversal without listing.
            }
            [void]$seen.Add($key)
            $entry
        }
        $updated = $kept -join [IO.Path]::PathSeparator
        if ($updated -cne [string]$env:PATH) { $env:PATH = $updated }
    }
}
