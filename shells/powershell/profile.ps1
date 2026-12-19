# Global PowerShell profile. Set $env:DOTS_INIT_ALIASES = '0' here to opt out.
# Personal changes belong in profiles/<id>/shells/powershell/local.ps1.
param([switch] $LegacyHost)

# Optional tools run once when installed. Edit this list to customize the session.
if (-not (Get-Variable DotsPowerShellTools -ErrorAction Ignore)) {
    $DotsPowerShellTools = @('starship', 'zoxide', 'direnv', 'mise', 'atuin', 'tv')
}

# Walk the three parts of shells/powershell/profile.ps1, following file links
# and directory junctions before looking for the shared checkout resolver.
$dotsStartupRoot = & {
    param([string] $path)
    $links = 0
    for ($level = 0; $level -lt 3; $level++) {
        while ([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint) {
            $item = Get-Item -LiteralPath $path -Force -ErrorAction Stop
            $target = @($item.Target)[0]
            $links++
            if (-not $target -or $links -gt 40) { throw 'dots: invalid PowerShell startup link' }
            $path = [IO.Path]::GetFullPath([IO.Path]::Combine([IO.Path]::GetDirectoryName($path), $target))
        }
        $path = [IO.Path]::GetDirectoryName($path)
    }
    if (-not [IO.File]::Exists("$path/lib/dots/shell/init.ps1") -or
        -not [IO.File]::Exists("$path/bin/dots.ps1")) {
        throw 'dots: PowerShell startup requires the Dots checkout layout'
    }
    . "$path/lib/dots/shell/path.ps1"
    Resolve-DotsStartupPath $path
} $PSCommandPath

if (-not $LegacyHost -or $global:_DotsAllHostsCheckout -ne $dotsStartupRoot) {
    $global:_DotsAllHostsCheckout = $env:DOTS = $dotsStartupRoot
    . "$env:DOTS/lib/dots/shell/init.ps1" -FullProfile
}
Remove-Variable dotsStartupRoot, LegacyHost -ErrorAction Ignore
