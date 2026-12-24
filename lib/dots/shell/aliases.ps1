# Dots shortcuts are installed globally. On reload, preserve user replacements.
param([switch] $Personal)
$PSModuleAutoLoadingPreference = 'None'
$enabled = if ($global:dots_options) { $global:dots_options.DOTS_INIT_ALIASES -ne '0' }
           else { $env:DOTS_INIT_ALIASES -ne '0' }
$functions = @{}
if ($enabled -and $global:dots_options.DOTS_INIT_COMMANDS -eq '1') {
  $functions['Invoke-DotsLink'] = {
    if ($dots_options.DOTS_INIT_COMMANDS -ne '1') { throw 'Dots commands are disabled' }
    & (Join-Path $env:DOTS 'bin/dots.ps1') link @args
  }
  $functions['.ln'] = $functions['Invoke-DotsLink']
}
if ($Personal) { $global:_DotsPersonalShortcuts = $true }
if ($enabled -and $global:_DotsPersonalShortcuts) {
  $functions += @{
    '.d' = { Set-Location -LiteralPath $env:DOTS }
    '.df' = { Set-Location -LiteralPath $env:DOTFILES }
    '.db' = { Set-Location -LiteralPath $env:DOTBIN }
    '.ds' = { Set-Location -LiteralPath $env:SHELLS }
    '.dsc' = { Set-Location -LiteralPath $env:DOTSCRIPTS }
    '.dsz' = { Set-Location -LiteralPath (Join-Path $env:SHELLS 'zsh') }
    '.dsb' = { Set-Location -LiteralPath (Join-Path $env:SHELLS 'bash') }
    '.dsp' = { Set-Location -LiteralPath (Join-Path $env:SHELLS 'powershell') }
    '.dt' = { Set-Location -LiteralPath $env:DOTHEMES }
    'rlp' = { . (Join-Path $env:PWSH 'profile.ps1') }
    'rl' = { rlp }
    'p:' = { $env:PATH -split [regex]::Escape([string][IO.Path]::PathSeparator) }
    'pth' = { path @args }
    'path' = {
      if ($env:DOTS) {
        $entry = Join-Path $env:DOTS 'bin/dots.ps1'
        $route = Join-Path $env:DOTS 'bin/dots-debug-path'
        $python = Get-Command py, python3, python -CommandType Application -All -ErrorAction SilentlyContinue |
          Where-Object { $_.Source -notlike '*\Microsoft\WindowsApps\*' -and
            ([IO.Path]::GetExtension($_.Source) -eq '.exe' -or $env:OS -ne 'Windows_NT') } | Select-Object -First 1
        if ($python -and [IO.File]::Exists($entry) -and [IO.File]::Exists($route)) {
          $available = $false
          try {
            $lines = 0
            foreach ($line in [IO.File]::ReadLines($route)) {
              if ($line.StartsWith('# dots:option=--short|-s|flag|')) { $available = $true; break }
              if (++$lines -ge 64 -or ($line -and -not $line.StartsWith('#'))) { break }
            }
          } catch [System.IO.IOException] {} catch [System.UnauthorizedAccessException] {}
          if ($available) {
            & $entry debug path -s @args
            return
          }
        }
      }
      $env:PATH -split [regex]::Escape([string][IO.Path]::PathSeparator)
    }
    'whch' = {
      $entry = if ($env:DOTS) { [IO.Path]::Combine($env:DOTS, 'bin', 'dots.ps1') }
               else { "$PSScriptRoot/../../../bin/dots.ps1" }
      if ($args.Count -and $args[0] -cin @('-a', '--all', '-s', '--source', '-e', '--edit', '-h', '--help')) {
        & $entry debug command @args
      } else {
        & $entry debug command --all @args
      }
    }
  }
}
if ($enabled -and $global:_DotsPersonalShortcuts -and $env:DOTS_PLATFORM -eq 'windows' -and $env:DOTSWINDOWS) {
  $functions['.w'] = { Set-Location -LiteralPath $env:DOTSWINDOWS }
  $functions['.wc'] = { Set-Location -LiteralPath $env:DOTSWINDOWSCONFIG }
  $functions['.wrm'] = { Set-Location -LiteralPath (Join-Path $env:DOTSWINDOWS 'rainmeter') }
}
if (-not $global:_DotsShortcutFunctions) { $global:_DotsShortcutFunctions = @{} }
foreach ($name in @($global:_DotsShortcutFunctions.Keys)) {
  $path = 'Function:\' + $name
  $current = Get-Item -LiteralPath $path -ErrorAction Ignore
  if ([object]::ReferenceEquals($current.ScriptBlock, $global:_DotsShortcutFunctions[$name])) {
    if ($functions.ContainsKey($name)) { $functions.Remove($name); continue }
    Remove-Item -LiteralPath $path
  }
  $global:_DotsShortcutFunctions.Remove($name)
}
foreach ($name in $functions.Keys) {
  # Missing names must not trigger PowerShell's module discovery on startup.
  if ((Test-Path -LiteralPath ('Alias:\' + $name)) -or
      (Test-Path -LiteralPath ('Function:\' + $name))) { continue }
  Set-Item -LiteralPath ('Function:global:' + $name) -Value $functions[$name]
  $global:_DotsShortcutFunctions[$name] = (Get-Item -LiteralPath ('Function:\' + $name)).ScriptBlock
}
