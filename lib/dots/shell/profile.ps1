# Dot-source each stage in the caller's scope so settings and definitions survive.
$dotsProfilePrompt = $global:_DotsUserPrompt
$dotsLoadHooks = {
    param([string] $dotsProfileStage)
    foreach ($dotsProfileDirectory in $global:DotsProfileShellDirs) {
        $dotsProfileHook = Join-Path $dotsProfileDirectory $dotsProfileStage
        if (-not [IO.File]::Exists($dotsProfileHook)) { continue }
        $dotsBeforeProfilePrompt = $function:prompt
        Write-DotsDebugEvent begin $dotsProfileHook source
        . $dotsProfileHook
        Write-DotsDebugEvent end $dotsProfileHook source ([int](-not $?))
        if ($function:prompt -ne $dotsBeforeProfilePrompt -and $function:prompt -ne $global:_DotsPromptWrapper) {
            Install-DotsPrompt -Renderer $function:prompt
            if ($global:__ShellInteg_Installed) { __ShellInteg_Rearm }
            $dotsProfilePrompt = $true
        }
    }
}

. $dotsLoadHooks 'init.ps1'
if (-not $global:_DotsLeanPowerShellReady) {
  Write-DotsDebugEvent begin 'shells/powershell/helpers.ps1' module
  . (Join-Path $env:PWSH 'helpers.ps1')
  Write-DotsDebugEvent end 'shells/powershell/helpers.ps1' module ([int](-not $?))

  if ($env:LOCALAPPDATA) {
    $dotsMiseCompletion = Join-Path $env:LOCALAPPDATA 'PowerShell/completions/mise.ps1'
    if ([IO.File]::Exists($dotsMiseCompletion)) {
      try { . (& (Join-Path $env:PWSH 'mise-completion-source.ps1') -Path $dotsMiseCompletion) }
      catch { Write-Warning ('Dots mise completion: ' + $_.Exception.Message) }
    }
    Remove-Variable dotsMiseCompletion
  }

  $global:DOTS = $env:DOTS
  $global:DOTFILES = $env:DOTFILES
  $global:DOTSBIN = $env:DOTBIN
  $env:DOTSBIN = $env:DOTBIN
  $global:DOTSCRIPTS = $env:DOTSCRIPTS

  # Replace only the personal prompt underneath Dots' existing refresh wrapper.
  $global:_DotsLeanPrompt = { '[' + $PWD.Path + '] $ ' }
  if (-not $dotsProfilePrompt) {
    if ($global:_DotsPromptInstalled) { $global:_DotsPreviousPrompt = $global:_DotsLeanPrompt }
    else { Set-Item Function:global:prompt $global:_DotsLeanPrompt }
  }

  # PSReadLine is the sole interactive module loaded eagerly. No module inventory.
  if ($Host.Name -eq 'ConsoleHost' -and -not [Console]::IsInputRedirected) {
    try {
      Import-Module PSReadLine -Global -ErrorAction Stop
      $dotsReserved = @(Get-PSReadLineKeyHandler -Bound | Where-Object {
        $_.Key -in 'Tab','Alt+f','Ctrl+r','Ctrl+t' -and
        $_.Function -notin 'Complete','TabCompleteNext','MenuComplete','ForwardWord','ReverseSearchHistory','TransposeChars'
      } | ForEach-Object Key)
      if (-not $dotsReserved.Count) { Set-PSReadLineOption -EditMode Vi }
      Set-PSReadLineOption -BellStyle None -HistoryNoDuplicates `
        -HistorySearchCursorMovesToEnd -MaximumHistoryCount 50000
      foreach ($dotsChord in 'Tab','Alt+f') {
        if ($dotsReserved -notcontains $dotsChord) {
          Set-PSReadLineKeyHandler -Chord $dotsChord -BriefDescription DotsFuzzyCompletion `
            -ScriptBlock { Invoke-DotsFuzzyCompletion }
        }
      }
      Remove-Variable dotsChord, dotsReserved -ErrorAction Ignore
      if ($Host.UI.SupportsVirtualTerminal -and -not [Console]::IsOutputRedirected) {
        $global:_DotsViCursor = {
          param($Mode)
          # PSReadLine may redraw the prompt while editing in command mode.
          if (-not $Mode -and [Microsoft.PowerShell.PSConsoleReadLine]::InViCommandMode()) { $Mode = 'Command' }
          if ($Mode -eq 'Command') { [Console]::Write(([char]27 + '[2 q')) }
          else { [Console]::Write(([char]27 + '[6 q')) }
        }
        Set-PSReadLineOption -ViModeIndicator Script -ViModeChangeHandler $global:_DotsViCursor
      }
    } catch { Write-Warning ('Dots line editing: ' + $_.Exception.Message) }
  }
}

# Allow the tracked profile to choose tools and own its prompt, aliases and
# key bindings before any tool generates code. Keep legacy overrides last.
. $dotsLoadHooks 'powershell/local.ps1'
if (-not $global:_DotsLeanPowerShellReady) {
  $global:_DotsLeanPowerShellReady = $true
  if ($DotsPowerShellTools) {
    . (Join-Path $PSScriptRoot 'tools.ps1') -Selected $DotsPowerShellTools -AtStartup
  }
  if ($PROFILE.CurrentUserAllHosts) {
    $dotsTerminal = [IO.Path]::Combine([IO.Path]::GetDirectoryName($PROFILE.CurrentUserAllHosts), 'shell-integration_v7.ps1')
    if ([IO.File]::Exists($dotsTerminal)) {
      try { . (Join-Path $env:PWSH 'optional.ps1') terminal }
      catch { Write-Warning ('Dots terminal integration: ' + $_.Exception.Message) }
    }
    Remove-Variable dotsTerminal
  }
}
. $dotsLoadHooks 'local.ps1'
Remove-Variable dotsLoadHooks, dotsProfilePrompt, dotsBeforeProfilePrompt, dotsProfileStage, dotsProfileDirectory, dotsProfileHook -ErrorAction Ignore

# Tool hooks and local profiles can edit PATH, including relative entries.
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
