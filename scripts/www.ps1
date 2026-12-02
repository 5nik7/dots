# Native adapter for the existing www utility. No Bash or WSL.
$source = $PSCommandPath
for ($links = 0; ; $links++) {
    $item = Get-Item -LiteralPath $source -Force -ErrorAction Stop
    if (-not $item.LinkType -or -not $item.Target) { break }
    if ($links -ge 40) { throw 'www: executable symlink loop' }
    $target = @($item.Target)[0]
    $source = if ([IO.Path]::IsPathRooted($target)) { $target } else {
        Join-Path (Split-Path -Parent $item.FullName) $target
    }
}
$root = Split-Path -Parent (Split-Path -Parent $item.FullName)
. (Join-Path $root 'lib/dots/files/entry.ps1')
$checkout = if ($env:DOTS) { $env:DOTS } else { $root }
Invoke-DotsFiles $root 'utility' (@('www') + $args) -CheckoutRoot $checkout
exit $script:DotsFilesExitCode
