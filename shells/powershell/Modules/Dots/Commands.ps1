function Test-DotsAnsi {
    param([string] $Color)
    if (-not $Color) {
        $Color = if ($env:DOTS_COLOR) { $env:DOTS_COLOR } else { $global:dots_options.DOTS_COLOR }
    }
    if ($Color -eq 'always') { return $true }
    if ($Color -in 'never', 'none' -or $env:NO_COLOR -or $env:TERM -eq 'dumb') { return $false }
    return $Host.UI.SupportsVirtualTerminal -and -not [Console]::IsOutputRedirected
}

function Resolve-DotsColor {
    param([object] $Value, [object] $Theme, [string] $Group = 'Colors')
    if ($Value -is [DotsColor]) { return $Value }
    if ($Value -isnot [string]) { throw 'Specify a Dots color, name, or #RRGGBB value.' }
    if ($Value.StartsWith('#')) { return [DotsColor]::new($Value) }
    if (-not $Theme) { $Theme = Get-DotsTheme }
    elseif ($Theme -isnot [DotsTheme]) { $Theme = Get-DotsTheme -Name $Theme }
    $result = $Theme.$Group[$Value]
    if (-not $result) { throw "Unknown color in Dots theme '$($Theme.Id)'." }
    return $result
}

function Get-DotsColor {
    <#
    .SYNOPSIS
    Get a color by name or hexadecimal value. Use -Native or -Role for a specific map.
    .EXAMPLE
    (Get-DotsColor mauve -Theme catppuccin-mocha).Foreground()
    #>
    [CmdletBinding(DefaultParameterSetName='Colors')]
    [OutputType('DotsColor')]
    param(
        [Parameter(Mandatory, Position=0, ValueFromPipeline)]
        [Alias('Color')][ArgumentCompleter([DotsArgumentCompleter])][string] $Name,
        [Parameter(Position=1)][ArgumentCompleter([DotsArgumentCompleter])][object] $Theme,
        [Parameter(ParameterSetName='Native')][switch] $Native,
        [Parameter(ParameterSetName='Roles')][switch] $Role
    )
    process { Resolve-DotsColor $Name $Theme $PSCmdlet.ParameterSetName }
}

function Get-DotsContrast {
    <#
    .SYNOPSIS
    Return the contrast ratio of two named colors, Dots colors or #RRGGBB literals.
    .EXAMPLE
    Get-DotsContrast foreground background -Theme nord
    #>
    [CmdletBinding()]
    [OutputType([double])]
    param(
        [Parameter(Mandatory, Position=0, ValueFromPipeline)]
        [ArgumentCompleter([DotsArgumentCompleter])][object] $Foreground,
        [Parameter(Mandatory, Position=1)][ArgumentCompleter([DotsArgumentCompleter])][object] $Background,
        [ArgumentCompleter([DotsArgumentCompleter])][object] $Theme
    )
    process {
        $fg = Resolve-DotsColor $Foreground $Theme
        $bg = Resolve-DotsColor $Background $Theme
        $fg.Contrast($bg)
    }
}

function Format-DotsText {
    <#
    .SYNOPSIS
    Return text with optional Dots foreground, background and bold styling.
    .EXAMPLE
    'Saved' | Format-DotsText -Foreground green -Bold
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory, Position=0, ValueFromPipeline)][AllowEmptyString()][string] $Text,
        [Parameter(Position=1)][ArgumentCompleter([DotsArgumentCompleter])][object] $Foreground,
        [Parameter(Position=2)][ArgumentCompleter([DotsArgumentCompleter])][object] $Background,
        [ArgumentCompleter([DotsArgumentCompleter])][object] $Theme,
        [switch] $Bold,
        [ValidateSet('auto','always','never')][string] $Color
    )
    begin {
        $prefix = ''
        if (Test-DotsAnsi $Color) {
            if ($Bold) { $prefix += [string][char]27 + '[1m' }
            if ($Foreground) { $prefix += (Resolve-DotsColor $Foreground $Theme).Foreground() }
            if ($Background) { $prefix += (Resolve-DotsColor $Background $Theme).Background() }
        }
    }
    process {
        if ($prefix) { $prefix + $Text + [char]27 + '[0m' }
        else { $Text }
    }
}

function Show-DotsPaletteTable {
    param([DotsTheme] $Palette, [string] $Color)
    $ansi = Test-DotsAnsi $Color
    $width = 120
    try { if ($Host.UI.RawUI.WindowSize.Width -ge 20) { $width = $Host.UI.RawUI.WindowSize.Width } } catch {}
    $padding = 4
    foreach ($name in $Palette.Colors.psbase.Keys) { $padding = [Math]::Max($padding, $name.Length) }
    $showRgb = $width -ge $padding + 36
    $showHsl = $width -ge $padding + 58
    $heading = 'Name'.PadRight($padding) + '  Hex    '
    if ($ansi) { $heading = '   ' + $heading }
    if ($showRgb) { $heading += '  RGB'.PadRight(22) }
    if ($showHsl) { $heading += 'HSL' }
    Write-Host $heading.TrimEnd()
    foreach ($name in $Palette.Colors.psbase.Keys) {
        $item = $Palette.Colors[$name]
        $line = $name.PadRight($padding) + '  ' + $item.Hex()
        if ($ansi) { $line = $item.Foreground() + [char]0x2B24 + [char]27 + '[0m  ' + $line }
        if ($showRgb) { $line += ('  rgb(' + $item.RGBString() + ')').PadRight(22) }
        if ($showHsl) { $line += 'hsl(' + $item.HSLString() + ')' }
        Write-Host $line.TrimEnd()
    }
}

function Show-DotsTheme {
    <#
    .SYNOPSIS
    Display a palette table or a strip of color blocks without changing the active theme.
    .EXAMPLE
    Show-DotsTheme catppuccin-latte -Native -Blocks
    #>
    [CmdletBinding()]
    param(
        [Parameter(Position=0, ValueFromPipeline)][Alias('Id')]
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Name,
        [switch] $Native, [switch] $Blocks,
        [ValidateSet('auto','always','never')][string] $Color
    )
    process {
        $palette = if ($Name) { Get-DotsTheme -Name $Name -Native:$Native } else { Get-DotsTheme -Native:$Native }
        if ($Blocks) {
            if (Test-DotsAnsi $Color) { $palette.Blocks() }
            else { $palette.Colors.psbase.Values -join ' ' }
        } else { Show-DotsPaletteTable $palette $Color }
    }
}

function Invoke-DotsThemeChange {
    param([string[]] $Arguments, [switch] $DryRun, [switch] $CommandsOnly)
    if ($DryRun) { $Arguments += '--dry-run' }
    if ($VerbosePreference -eq 'Continue') { $Arguments += '--verbose' }
    $report = @(Invoke-DotsRequest -Arguments $Arguments -Text)
    if (-not $DryRun) {
        $script:Published = $null
        $script:Index = $null
    }
    $active = if (-not ($DryRun -or $CommandsOnly)) { Get-DotsPublishedPalette }
    [pscustomobject]@{
        Action = $Arguments[1]
        Status = if ($DryRun) { 'preview' } else { 'completed' }
        Theme = if ($Arguments[1] -eq 'set') { $Arguments[2] } else { $active.Id }
        Generation = $active.Generation
        Report = $report
    }
}

function Set-DotsTheme {
    <#
    .SYNOPSIS
    Publish a Dots theme using the shared publisher. Use -DryRun for the actual plan.
    .EXAMPLE
    Set-DotsTheme nord -DryRun
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory, Position=0, ValueFromPipeline)][Alias('Id')][ValidatePattern('^[a-z][a-z0-9_-]*$')]
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Name,
        [switch] $Background, [switch] $DryRun
    )
    process {
        if ($DryRun -or $PSCmdlet.ShouldProcess($Name, 'Publish Dots theme')) {
            $arguments = @('theme','set',$Name)
            if ($Background) { $arguments += '--background' }
            Invoke-DotsThemeChange $arguments -DryRun:$DryRun
        }
    }
}

function Sync-DotsTheme {
    <#
    .SYNOPSIS
    Refresh the selected Dots theme, or regenerate only its command wrappers.
    .EXAMPLE
    Sync-DotsTheme -DryRun
    #>
    [CmdletBinding(SupportsShouldProcess, DefaultParameterSetName='Theme')]
    param(
        [Parameter(ParameterSetName='Commands', Mandatory)][switch] $CommandsOnly,
        [Parameter(ParameterSetName='Theme')][switch] $DryRun
    )
    if ($DryRun -or $PSCmdlet.ShouldProcess('Current Dots theme', 'Refresh')) {
        $arguments = @('theme','refresh')
        if ($CommandsOnly) { $arguments += '--commands-only' }
        Invoke-DotsThemeChange $arguments -DryRun:$DryRun -CommandsOnly:$CommandsOnly
    }
}
