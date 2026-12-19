# Older installations can link this file directly, even through relative links.
$dotsLegacyFile = Get-Item -LiteralPath $PSCommandPath -Force -ErrorAction Stop
for ($dotsDepth = 0; $dotsLegacyFile.Attributes -band [IO.FileAttributes]::ReparsePoint; $dotsDepth++) {
    $dotsTarget = @($dotsLegacyFile.Target)[0]
    if (-not $dotsTarget -or $dotsDepth -ge 40) { throw 'dots: invalid PowerShell startup link' }
    if (-not [IO.Path]::IsPathRooted($dotsTarget)) { $dotsTarget = Join-Path $dotsLegacyFile.DirectoryName $dotsTarget }
    $dotsLegacyFile = Get-Item -LiteralPath $dotsTarget -Force -ErrorAction Stop
}
. (Join-Path $dotsLegacyFile.DirectoryName 'profile.ps1') -LegacyHost
Remove-Variable dotsLegacyFile, dotsDepth, dotsTarget -ErrorAction Ignore
