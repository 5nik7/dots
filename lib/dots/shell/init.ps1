param([switch] $FullProfile)

$dotsArgs = [Environment]::GetCommandLineArgs()
$dotsInteractive = $dotsArgs -notcontains '-NonInteractive' -and
    ($dotsArgs -contains '-NoExit' -or -not ($dotsArgs -match '^-(Command|c|File|f|EncodedCommand|ec)$'))
& {
$dotsWindowsPaths = [IO.Path]::DirectorySeparatorChar -eq '\'
$pathComparer = if ($dotsWindowsPaths) { [StringComparer]::OrdinalIgnoreCase } else { [StringComparer]::Ordinal }
# Only older sessions carry the retired Ruby paths. Keep normal startup off
# the per-entry cleanup path and preserve unrelated entries with the same suffix.
if ($env:DOTRUBY -or $env:RUBYCOMP) { Remove-Item Env:DOTRUBY, Env:RUBYCOMP -ErrorAction Ignore }
if ($env:PATH -match '[/\\]ruby[/\\]completion') {
    $retired = [Collections.Generic.HashSet[string]]::new($pathComparer)
    foreach ($root in $env:DOTS, $env:DOTS_PROFILE_CHECKOUT, (Join-Path $HOME 'dots')) {
        if (-not $root) { continue }
        $entry = [IO.Path]::Combine($root, 'ruby/completion')
        if ($dotsWindowsPaths) { $entry = $entry.Replace('\', '/') }
        [void]$retired.Add($entry)
    }
    $kept = foreach ($entry in $env:PATH.Split([IO.Path]::PathSeparator)) {
        $key = if ($dotsWindowsPaths) { $entry.Replace('\', '/') } else { $entry }
        if (-not $retired.Contains($key.TrimEnd('/'))) { $entry }
    }
    $env:PATH = $kept -join [IO.Path]::PathSeparator
}
foreach ($name in 'DOTS_ENV_HOOKS','DOTS_ENV_ORIGINS') {
    $value = [Environment]::GetEnvironmentVariable($name)
    if ($value -match '(^|;)(DOTRUBY|RUBYCOMP)[:|]') {
        [Environment]::SetEnvironmentVariable($name, (($value.Split(';') -notmatch '^(DOTRUBY|RUBYCOMP)[:|]') -join ';'), 'Process')
    }
}
if ($global:DotsEnvironmentApplied) {
    [void]$global:DotsEnvironmentApplied.Remove('DOTRUBY')
    [void]$global:DotsEnvironmentApplied.Remove('RUBYCOMP')
}

. (Join-Path $env:DOTS 'lib/dots/shell/debug.ps1')
Write-DotsDebugEvent begin 'lib/dots/shell/init.ps1' module
# Native Windows adapter. Shared profile/environment resolution uses Python.
$dotsEnvironmentCacheRoot = if ($env:XDG_CACHE_HOME) { $env:XDG_CACHE_HOME } elseif ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'cache' } else { Join-Path $HOME '.cache' }
$dotsEnvironmentCache = Join-Path $dotsEnvironmentCacheRoot 'dots/startup/environment.ps1'
$readEnvironmentCache = {
    if (-not [IO.File]::Exists($dotsEnvironmentCache)) { return $false }
    for ($retry = 0; ; $retry++) {
        try { . $dotsEnvironmentCache; return }
        catch [System.Management.Automation.CommandNotFoundException] {
            # Windows wraps script-open errors. Never retry errors from inside
            # the adapter or evaluate cached text outside the execution policy.
            if ($_.InvocationInfo.ScriptName -cne $PSCommandPath) { throw }
            $cause = $_.Exception.InnerException
            if (-not $cause -and -not [IO.File]::Exists($dotsEnvironmentCache)) { return $false }
            if (-not $dotsWindowsPaths -or
                ($cause -isnot [UnauthorizedAccessException] -and $cause -isnot [IO.IOException]) -or
                ($cause.HResult -band 0xffff) -notin 5, 32, 33) { throw }
            if ($retry -eq 3) { return $null } # Access failure, not evidence of a missing runtime.
            [Threading.Thread]::Sleep(5 -shl $retry)
        }
    }
}
$dotsEnvironmentReady = & $readEnvironmentCache
if (-not $dotsEnvironmentReady) {
    # No Python probe on a cache hit. Only a real, interactive personal profile
    # can ask the standalone installer to repair a missing or outdated runtime.
    for ($attempt = 0; $attempt -lt 2; $attempt++) {
        $runtimeFound = $false
        $cachePrepared = $false
        $nativePreference = $PSNativeCommandUseErrorActionPreference
        $dotsOldManagerInstall, $dotsOldLauncherInstall = $env:PYTHON_MANAGER_AUTOMATIC_INSTALL, $env:PYLAUNCHER_ALLOW_INSTALL
        $dotsOldLauncherAlways = $env:PYLAUNCHER_ALWAYS_INSTALL
        try {
            # Probe exit codes are handled here, including cache write failures.
            $PSNativeCommandUseErrorActionPreference = $false
            $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = 'false'; $env:PYLAUNCHER_ALLOW_INSTALL = $null; $env:PYLAUNCHER_ALWAYS_INSTALL = $null
            foreach ($candidate in @(Get-Command python3, python, py -CommandType Application -All -ErrorAction SilentlyContinue)) {
                if ($candidate.Source -like '*\WindowsApps\*' -and $candidate.Name -ne 'py.exe') { continue }
                if ($dotsWindowsPaths -and [IO.Path]::GetExtension($candidate.Source) -ne '.exe') { continue }
                $prefix = @()
                if ($candidate.Name -in 'py', 'py.exe') { $prefix = @('-3') }
                try {
                    & $candidate.Source @prefix -B (Join-Path $env:DOTS 'lib/dots/native_startup.py') powershell $dotsEnvironmentCache
                    if ($LASTEXITCODE -eq 0) { $cachePrepared = $true; break }
                    if ($LASTEXITCODE -eq 73) { $runtimeFound = $true; break } # Cache write denied.
                    & $candidate.Source @prefix -I -B -c 'import sys;sys.exit(sys.version_info < (3,11))' 2>$null
                    if ($LASTEXITCODE -eq 0) { $runtimeFound = $true; break }
                } catch [System.Management.Automation.ApplicationFailedException] { continue }
            }
        } finally {
            $PSNativeCommandUseErrorActionPreference = $nativePreference
            $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = $dotsOldManagerInstall; $env:PYLAUNCHER_ALLOW_INSTALL = $dotsOldLauncherInstall
            $env:PYLAUNCHER_ALWAYS_INSTALL = $dotsOldLauncherAlways
        }
        if ($cachePrepared) { $dotsEnvironmentReady = & $readEnvironmentCache; break }
        if ($runtimeFound -or $null -eq $dotsEnvironmentReady -or $attempt -or $global:_DotsRuntimeRepairAttempted -or -not $FullProfile -or
            -not $dotsInteractive -or -not $dotsWindowsPaths -or -not [Environment]::UserInteractive -or
            [Console]::IsInputRedirected -or [Console]::IsOutputRedirected -or [Console]::IsErrorRedirected -or
            $dotsArgs -match '^-(?:noni.*|command.*|c|file|f|enc.*|ec)$') { break }
        $installer = Join-Path $env:DOTS 'install.ps1'
        if (-not [IO.File]::Exists($installer)) { break }
        $global:_DotsRuntimeRepairAttempted = $true
        & (Get-Process -Id $PID).Path -NoLogo -NoProfile -File $installer -RuntimeOnly
        if ($LASTEXITCODE -ne 0) { break }
        $env:PATH = @($env:PATH, [Environment]::GetEnvironmentVariable('Path','User'),
            [Environment]::GetEnvironmentVariable('Path','Machine')) -join [IO.Path]::PathSeparator
    }
    if (-not $dotsEnvironmentReady -and $global:DotsGeneratedPaths) { Write-Warning 'dots: profile environment preparation failed; previous profile environment retained'; return }
    if (-not $dotsEnvironmentReady) { Write-Warning 'dots: profile environment preparation unavailable; retaining minimal integration' }
}
$dotsSchema = @{}
$dotsValues = @{}
$dotsOrigins = @{}
foreach ($line in [IO.File]::ReadAllLines((Join-Path $env:DOTS 'lib/dots/shell/settings.tsv'))) {
    $fields = $line.Split("`t")
    $dotsSchema[$fields[0]] = $fields[1]
    $dotsValues[$fields[0]] = $fields[2]
    $dotsOrigins[$fields[0]] = 'default'
}
$dotsConfigRoot = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } elseif ($IsWindows -or $env:OS -eq 'Windows_NT') { $env:APPDATA } else { Join-Path $HOME '.config' }
$dotsConfigFile = if ($env:DOTS_CONFIG_FILE) { $env:DOTS_CONFIG_FILE } else { Join-Path $dotsConfigRoot 'dots/config.env' }
$dotsValid = {
    param($kind, $value)
    switch ($kind) {
        bool { $value -cin @('0', '1') }
        style { $value -cin @('auto', 'always', 'never') }
        suggestions { $value -cin @('deja', 'autosuggestions', 'none') }
        id { $value -cmatch '^[a-z][a-z0-9_]*(-[a-z0-9_]+)*$' }
        default { $false }
    }
}
$dotsSeen = @{}
if ([IO.File]::Exists($dotsConfigFile)) {
    foreach ($line in [IO.File]::ReadAllLines($dotsConfigFile)) {
        $line = $line.Trim()
        if (-not $line -or $line.StartsWith('#')) { continue }
        $pair = $line -split '=', 2
        $key = $pair[0].Trim()
        if ($pair.Count -ne 2 -or -not $dotsSchema.ContainsKey($key) -or $dotsSeen.ContainsKey($key) -or $key -cnotmatch '^DOTS_[A-Z_]+$') { throw 'dots: invalid setting' }
        $value = $pair[1].Trim()
        if ($value.Length -ge 2 -and ($value[0] -eq '"' -or $value[0] -eq "'") -and $value[0] -eq $value[-1]) { $value = $value.Substring(1, $value.Length - 2) }
        if (-not (& $dotsValid $dotsSchema[$key] $value)) { throw "dots: invalid $key" }
        $dotsValues[$key] = $value
        $dotsOrigins[$key] = 'config'
        $dotsSeen[$key] = $true
    }
}
if (-not $env:DOTS_CONFIG_FILE -and $dotsEnvironmentReady) {
    foreach ($key in @($global:DotsProfileSettings.Keys)) {
        $dotsValues[$key] = $global:DotsProfileSettings[$key]
        $dotsOrigins[$key] = $global:DotsProfileSettingOrigins[$key]
    }
}
foreach ($key in @($dotsSchema.Keys)) {
    $override = [Environment]::GetEnvironmentVariable($key)
    if ($override) { $dotsValues[$key] = $override; $dotsOrigins[$key] = 'environment' }
    $value = $dotsValues[$key]
    $valid = & $dotsValid $dotsSchema[$key] $value
    if (-not $valid) { throw "dots: invalid $key" }
}
$global:dots_options = $dotsValues
$global:dots_option_sources = $dotsOrigins
$global:dot = @{}
foreach ($line in [IO.File]::ReadAllLines((Join-Path $env:DOTS 'lib/dots/shell/paths.tsv'))) {
    $fields = $line.Split("`t")
    $value = if ($fields[2] -eq '.') { $env:DOTS } else { Join-Path $env:DOTS $fields[2] }
    if ($fields[0] -ne '-') { [Environment]::SetEnvironmentVariable($fields[0], $value, 'Process') }
    if ($fields[1] -ne '-') { $global:dot[$fields[1]] = $value }
}
$global:dot.config = $dotsConfigFile
if (-not $env:DOTS_CONFIG_FILE -and $dotsEnvironmentReady -and $global:DotsProfileConfigPath) {
    $global:dot.config = $global:DotsProfileConfigPath
}
$stateRoot = if ($env:XDG_STATE_HOME) { $env:XDG_STATE_HOME } elseif ($IsWindows -or $env:OS -eq 'Windows_NT') { $env:LOCALAPPDATA } else { Join-Path $HOME '.local/state' }
$global:dot.state = Join-Path $stateRoot 'dots'
$env:THEME = Join-Path $dot.state 'current/theme'
$env:THEMESCMD = Join-Path $dot.bin 'theme.ps1'
$env:THEMESBIN = Join-Path $dot.state 'themes/commands/current/bin'
$ownedEntries = @(foreach ($directory in @($env:DOTBIN, $env:DOTSCRIPTS)) {
    if ([IO.Directory]::Exists($directory)) { $directory }
})
if ($dots_options.DOTS_INIT_COMMANDS -eq '1') {
    $ownedEntries += $env:THEMESBIN
}
& (Join-Path $env:DOTS 'lib/dots/shell/aliases.ps1') -Personal:($FullProfile -and $dotsInteractive)
$profileEntries = ([string]$env:DOTS_PROFILE_PATHS).Split([char[]]@([IO.Path]::PathSeparator), [StringSplitOptions]::RemoveEmptyEntries)
$entries = ([string]$env:PATH).Split([IO.Path]::PathSeparator)
$retiredThemeBin = Join-Path $env:DOTS 'themes/bin'
$seenPaths = [Collections.Generic.HashSet[string]]::new($pathComparer)
$orderedPaths = foreach ($entry in ($ownedEntries + $profileEntries + $entries)) {
    if ($entry -eq $retiredThemeBin -or ($entry -eq $env:THEMESBIN -and $dots_options.DOTS_INIT_COMMANDS -ne '1')) { continue }
    $key = if ($dotsWindowsPaths) { $entry.Replace('\', '/') } else { $entry }
    # A drive-relative C: and an absolute C:\ have different meanings.
    if ($key -and $key -notmatch '^(/+|[A-Za-z]:/+)$') { $key = $key.TrimEnd('/') }
    if ($seenPaths.Add($key)) { $entry }
}
$env:PATH = $orderedPaths -join [IO.Path]::PathSeparator
if (-not $dotsInteractive -and $dots_options.DOTS_INIT_THEME -eq '1') {
    $token = Join-Path $dot.state 'themes/current'
    if ([IO.File]::Exists($token)) {
        $generation = [IO.File]::ReadAllText($token).Trim()
        if ($generation -cmatch '^g\.[a-zA-Z0-9]+$') {
            & (Join-Path $env:DOTS 'lib/dots/shell/bat-cache.ps1') (Join-Path $dot.state "themes/generations/$generation")
        }
    }
}
if ($dotsInteractive) {
    if ($null -eq $env:FZF_DEFAULT_OPTS -and $null -eq $env:FZF_DEFAULT_OPTS_FILE) {
        $global:DotsVisualFzfBase = "--bind=ctrl-x:toggle-preview --preview-window=right:hidden:50% --preview='_dots-fzf-preview --selection {f}'"
        $env:FZF_DEFAULT_OPTS = $global:DotsVisualFzfBase
    }
    . (Join-Path $env:DOTS 'lib/dots/shell/less.ps1')
    if ($dots_options.DOTS_INIT_COLORS -eq '0') { $global:dots_colors = @{} }
    # PowerShell identifiers are case insensitive: esc/ESC and rst/RST share values.
    if ($global:esc -cne [string][char]27) { $global:esc = [string][char]27 }
    if ($global:rst -cne ([string][char]27 + '[0m')) { $global:rst = [string][char]27 + '[0m' }
    . (Join-Path $env:DOTS 'lib/dots/shell/keys.ps1')
    function global:Update-DotsTheme {
        if ($dots_options.DOTS_INIT_THEME -ne '1') {
            Update-DotsLessStyle '' '' 'auto' '0'
            return
        }
        try {
            $currentFile = Join-Path $dot.state 'themes/current'
            if (-not [IO.File]::Exists($currentFile)) { return }
            $generation = [IO.File]::ReadAllText($currentFile).Trim()
            if ($generation -eq $global:_DotsThemeGeneration -or $generation -cnotmatch '^g\.[a-zA-Z0-9]+$') { return }
            $data = @{}
            foreach ($line in [IO.File]::ReadAllLines((Join-Path $dot.state "themes/generations/$generation/shell.tsv"))) {
                $fields = $line.Split("`t")
                if ($fields.Count -ne 3 -or $fields[0] -cnotmatch '^(@theme|@palette|@role|[a-z_][a-zA-Z0-9_]*)$' -or $fields[1] -cnotmatch '^[a-zA-Z0-9_-]+$') { return }
                if (-not $data.ContainsKey($fields[0])) { $data[$fields[0]] = @{} }
                $data[$fields[0]][$fields[1]] = $fields[2]
            }
            if (-not $data['@theme']['id']) { return }
        } catch { return }
        $lessForeground = if ($data['foreground']) { $data['foreground']['hex'] } else { $data['@role']['foreground'] }
        $lessBackground = if ($data['lighter_background']) { $data['lighter_background']['hex'] } elseif ($data['background']) { $data['background']['hex'] } else { $data['@role']['background'] }
        Update-DotsLessStyle $lessForeground $lessBackground $dots_options.DOTS_COLOR '1'
        $global:dots_colors = @{}
        if ($dots_options.DOTS_INIT_COLORS -eq '1') {
            foreach ($name in $data.Keys) {
                if (-not $name.StartsWith('@')) { $global:dots_colors[$name] = $data[$name] }
            }
        }
        $global:dots_palette = $data['@palette']; $global:dots_roles = $data['@role']
        $env:DOTS_THEME_FAMILY = $data['@theme']['family']; $env:FLAVOR = $data['@theme']['flavor']; $env:DOTS_THEME_ID = $data['@theme']['id']
        $familyDirectory = $data['@theme']['directory']
        if (-not $familyDirectory -and $env:DOTS_THEME_FAMILY -cmatch '^[a-z][a-z0-9_-]*$') {
            $familyDirectory = Join-Path $env:DOTHEMES $env:DOTS_THEME_FAMILY
        }
        if ($familyDirectory) {
            $env:THEMEDIR = $familyDirectory
            $env:THEMESRC = Join-Path $familyDirectory 'src'
        }
        $global:dot.theme = $env:DOTS_THEME_ID
        $lsFile = Join-Path $dot.state "themes/generations/$generation/ls_colors"
        if (Test-Path -LiteralPath $lsFile -PathType Leaf) { $env:LS_COLORS = [IO.File]::ReadAllText($lsFile).TrimEnd("`r", "`n") }
        & (Join-Path $env:DOTS 'lib/dots/shell/bat-cache.ps1') (Join-Path $dot.state "themes/generations/$generation")
        $visualFile = Join-Path $dot.state "themes/generations/$generation/visual.tsv"
        if (Test-Path -LiteralPath $visualFile -PathType Leaf) {
            $visualIcons = @{}; $visualColors = @{}; $visualEnv = @{}
            foreach ($line in [IO.File]::ReadAllLines($visualFile)) {
                $fields = $line.Split("`t", 3)
                if ($fields.Count -ne 3) { return }
                switch -CaseSensitive ($fields[0]) {
                    icon { $visualIcons[$fields[1]] = $fields[2] }
                    color { $visualColors[$fields[1]] = $fields[2] }
                    env {
                        if ($fields[1] -cnotmatch '^[A-Z][A-Z0-9_]*$') { return }
                        $visualEnv[$fields[1]] = $fields[2]
                    }
                    default { return }
                }
            }
            $global:DotsStyleIcons = $visualIcons; $global:DotsStyleColors = $visualColors
            foreach ($name in $visualEnv.Keys) { [Environment]::SetEnvironmentVariable($name, $visualEnv[$name], 'Process') }
            if ($visualEnv.ContainsKey('DOTS_THEME_FZF_COLORS') -and $null -ne $global:DotsVisualFzfBase -and $null -eq $env:FZF_DEFAULT_OPTS_FILE) {
                $fzfBase = $global:DotsVisualFzfBase
                if ($visualEnv.ContainsKey('DOTS_THEME_FZF_OPTS')) { $fzfBase = $visualEnv['DOTS_THEME_FZF_OPTS'] }
                if ($visualEnv['DOTS_THEME_FZF_PREVIEW'] -eq '0') {
                    $fzfBase += " --preview='_dots-fzf-preview --selection {f}'"
                }
                $env:FZF_DEFAULT_OPTS = $fzfBase + ' --color=' + $visualEnv['DOTS_THEME_FZF_COLORS']
            }
        }
        $global:_DotsThemeGeneration = $generation
    }
    $global:_DotsThemeGeneration = $null
    Update-DotsTheme
    function global:Update-DotsCompletion {
        if ($dots_options.DOTS_INIT_COMPLETION -ne '1') { return }
        $fingerprintFile = Join-Path $dot.state 'themes/commands/current/fingerprint'
        $token = if (Test-Path -LiteralPath $fingerprintFile -PathType Leaf) { [IO.File]::ReadAllText($fingerprintFile).Trim() } else { 'none' }
        if ($token -eq $global:_DotsCommandFingerprint) { return }
        $global:_DotsCommandFingerprint = $token
        # The shared completion source has no .ps1 suffix. Windows cannot
        # dot-source extensionless files as scripts; evaluate its trusted text.
        . ([scriptblock]::Create([IO.File]::ReadAllText((Join-Path $env:DOTS 'lib/dots/completion/powershell'))))
    }
    $global:_DotsCommandFingerprint = $null
    Update-DotsCompletion
    function global:Install-DotsPrompt {
        param([scriptblock] $Renderer)
        if ($Renderer) { $global:_DotsPreviousPrompt = $Renderer }
        if (-not $global:_DotsPromptWrapper) {
            $global:_DotsPromptWrapper = {
                $previousSuccess = $?
                $previousExit = $global:LASTEXITCODE
                # Full-screen tools can leave the terminal using their exit cursor.
                if ($global:_DotsViCursor) { & $global:_DotsViCursor }
                Update-DotsCompletion
                if ($dots_options.DOTS_THEME_AUTO_UPDATE -eq '1') { Update-DotsTheme }
                $global:LASTEXITCODE = $previousExit
                if ($previousSuccess) { $null = $true }
                else { Get-Variable '__Dots_NoSuchVariable__' -ErrorAction Ignore }
                & $global:_DotsPreviousPrompt
            }
        }
        Set-Item Function:\global:prompt $global:_DotsPromptWrapper
        $global:_DotsPromptInstalled = $true
    }
    # Terminal integration can wrap us. Refresh data without wrapping the outer
    # prompt again, which would create a cycle through our own renderer.
    if (-not $global:_DotsPromptInstalled) {
        $originalPrompt = (Get-Item Function:prompt).ScriptBlock
        # The built-in prompt is an engine script block without a source file.
        $global:_DotsUserPrompt = [bool]$originalPrompt.File -or
            ($originalPrompt.ToString() -notmatch 'executionContext.SessionState.Path.CurrentLocation|Get-Location|nestedPromptLevel')
        Install-DotsPrompt -Renderer $originalPrompt
    }
}

Write-DotsDebugEvent end 'lib/dots/shell/init.ps1' module ([int](-not $?))

}

# Generated hooks stop at integration. The linked personal profile also runs
# interactive definitions and user hooks in the caller's scope.
if ($FullProfile) {
    if (-not $env:BLASTOFF_HOME) { $env:BLASTOFF_HOME = Join-Path $env:DOTCONFIG 'blastoff' }
    if ($dotsInteractive) {
        Write-DotsDebugEvent begin 'shells/powershell/profile.ps1' phase
        . (Join-Path $PSScriptRoot 'profile.ps1')
        Write-DotsDebugEvent end 'shells/powershell/profile.ps1' phase ([int](-not $?))
    }
}
Remove-Variable dotsArgs, dotsInteractive, FullProfile -ErrorAction Ignore
