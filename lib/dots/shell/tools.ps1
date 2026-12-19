# One lookup per provider. Keep discovery and temporary variables private, then
# evaluate only successful, complete provider output in the caller's scope.
param([Alias('Feature')][string[]] $Selected, [switch] $AtStartup)

if (-not $global:_DotsOptionalFeatures) { $global:_DotsOptionalFeatures = @{} }
$dotsToolHooks = @{
  starship = $null
  zoxide = '__zoxide_hook'
  direnv = '__direnv_export_eval'
  mise = '__mise_env_eval'
  atuin = '_atuin_preexec'
  tv = 'tv_smart_autocomplete'
}
foreach ($dotsTool in $Selected) {
  if (-not $dotsTool -or $global:_DotsOptionalFeatures[$dotsTool]) { continue }
  if ($dotsTool -eq 'direnv' -and $PSVersionTable.PSVersion -lt [version]'7.2') {
    if ($AtStartup) { continue }
    throw 'direnv requires PowerShell 7.2 or newer.'
  }
  if ($AtStartup) {
    if (-not $dotsToolHooks.ContainsKey($dotsTool)) { continue }
    if ($dotsTool -eq 'starship' -and $dotsProfilePrompt) { continue }
    if ($dotsTool -in 'atuin', 'tv' -and [Console]::IsInputRedirected) { continue }
  }
  try {
    $dotsToolSource = & {
      $PSModuleAutoLoadingPreference = 'None'
      if ($AtStartup -and (
          $ExecutionContext.InvokeCommand.GetCommand($dotsTool, 'Alias,Function') -or
          ($dotsToolHooks[$dotsTool] -and
           $ExecutionContext.InvokeCommand.GetCommand($dotsToolHooks[$dotsTool], 'Alias,Function')))) { return }
      $tool = Get-Command $dotsTool -CommandType Application -TotalCount 1 -ErrorAction Ignore
      if (-not $tool) {
        if ($AtStartup) { return }
        throw "Executable unavailable: $dotsTool"
      }
      $toolArgs = switch ($dotsTool) {
        starship { 'init', 'powershell', '--print-full-init' }
        zoxide {
          'init', 'powershell'
          if ($ExecutionContext.InvokeCommand.GetCommand('z', 'Alias,Function,Application') -or
              $ExecutionContext.InvokeCommand.GetCommand('zi', 'Alias,Function,Application')) { '--no-cmd' }
        }
        atuin { 'init', 'powershell', '--disable-ctrl-r', '--disable-up-arrow' }
        direnv { 'hook', 'pwsh' }
        tv { 'init', 'power-shell' }
        { $_ -in 'mise', 'vfox' } { 'activate', 'pwsh' }
      }
      $generated = & $tool @toolArgs | Out-String
      if ($LASTEXITCODE -ne 0 -or -not $generated.Trim()) { throw "Initialization failed: $dotsTool" }
      # Preserve user and PSFzf bindings. Only replace the line editor defaults.
      if ($dotsTool -eq 'tv' -and (Get-Module PSReadLine)) {
        $generated = & {
          $reserved = @(Get-PSReadLineKeyHandler -Bound | Where-Object {
              $_.Function -notin 'ReverseSearchHistory','TransposeChars'
          } | ForEach-Object Key)
          $text = $generated
          if ($reserved.Count) {
            $statements = ([scriptblock]::Create($text)).Ast.EndBlock.Statements
            for ($i = $statements.Count - 1; $i -ge 0; $i--) {
              $extent = $statements[$i].Extent
              if ($extent.Text -match '^Set-PSReadLineKeyHandler\s+-(?:Chord|Key)\s+[''"]?(Ctrl\+[rt])\b' -and
                  $reserved -contains $Matches[1]) {
                $text = $text.Remove($extent.StartOffset, $extent.EndOffset - $extent.StartOffset)
              }
            }
          }
          $text
        }
      }
      $generated
    }
    if (-not $dotsToolSource) { continue }
    Invoke-Expression $dotsToolSource -ErrorAction Stop
    if ($dotsTool -eq 'starship') {
      Install-DotsPrompt -Renderer (Get-Item Function:prompt).ScriptBlock
      if ($global:__ShellInteg_Installed) { __ShellInteg_Rearm }
    }
    $global:_DotsOptionalFeatures[$dotsTool] = $true
  } catch {
    if (-not $AtStartup) { throw }
    if ($dotsTool -eq 'starship') { Install-DotsPrompt -Renderer $global:_DotsLeanPrompt }
    Write-Warning ("Dots " + $dotsTool + ": " + $_.Exception.Message)
  }
}
Remove-Variable dotsToolHooks, dotsTool, dotsToolSource -ErrorAction Ignore
