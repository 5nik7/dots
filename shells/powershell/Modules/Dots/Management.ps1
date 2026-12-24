# All managed writes go through the same Dots controllers as the CLI.
# ShouldProcess controls PowerShell execution. -DryRun requests a real preview.
function Get-DotsProfile {
    <#
    .SYNOPSIS
    Inspect the active Dots context, an explicit profile or all known profiles.
    .EXAMPLE
    Get-DotsProfile -List
    .EXAMPLE
    Get-DotsProfile windows -View layers
    #>
    [CmdletBinding(DefaultParameterSetName='Read')]
    param(
        [Parameter(Position=0, ParameterSetName='Read')][Alias('Name')]
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Id,
        [Parameter(ParameterSetName='Read')][ValidateSet('show','layers','env','paths','files','commands')]
        [string] $View = 'show',
        [Parameter(ParameterSetName='List', Mandatory)][switch] $List,
        [Parameter(ParameterSetName='List')][switch] $Active,
        [Parameter(ParameterSetName='List')][ValidateSet('windows','wsl','linux','termux')][string] $Platform
    )
    $arguments = @('profile')
    if ($List) {
        $arguments += 'list'
        if ($Active) { $arguments += '--active' }
        if ($Platform) { $arguments += @('--platform', $Platform.ToLowerInvariant()) }
    } else {
        $arguments += $View.ToLowerInvariant()
        if ($Id) { $arguments += $Id }
    }
    if ($VerbosePreference -eq 'Continue') { $arguments += '--verbose' }
    Invoke-DotsRequest -Arguments ($arguments + '--json')
}

function Test-DotsProfile {
    <#
    .SYNOPSIS
    Return the shared validation report for the active, selected or all profiles.
    .EXAMPLE
    Test-DotsProfile -All
    #>
    [CmdletBinding(DefaultParameterSetName='Read')]
    param(
        [Parameter(ParameterSetName='Read', Position=0)][Alias('Name')]
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Id,
        [Parameter(ParameterSetName='All', Mandatory)][switch] $All
    )
    $arguments = @('profile', 'check', '--json')
    if ($Id) { $arguments += $Id }
    if ($All) { $arguments += '--all' }
    if ($VerbosePreference -eq 'Continue') { $arguments += '--verbose' }
    Invoke-DotsRequest -Arguments $arguments -Check
}

function Invoke-DotsProfileChange {
    param([string] $Action, [Collections.IDictionary] $Options)
    $arguments = @('profile', $Action)
    if ($Options['Id']) { $arguments += $Options['Id'] }
    if ($VerbosePreference -eq 'Continue') { $arguments += '--verbose' }
    if ($Options.ContainsKey('Description')) {
        $arguments += '--description=' + $Options['Description']
    } elseif ($Action -eq 'edit') {
        if ($Options['DryRun']) { throw 'Specify -Description to preview an edit.' }
        Invoke-DotsRequest -Arguments $arguments -Interactive
        return
    }
    if ($Options['DryRun']) { $arguments += '--dry-run' } else { $arguments += '--yes' }
    Invoke-DotsRequest -Arguments ($arguments + '--json')
}

function New-DotsProfile {
    <#
    .SYNOPSIS
    Create a sparse set of overrides without activating it.
    .EXAMPLE
    New-DotsProfile windows@work -Description 'Work applications' -DryRun
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory, Position=0)][Alias('Name')][string] $Id,
        [AllowEmptyString()][string] $Description,
        [switch] $DryRun
    )
    if ($DryRun -or $PSCmdlet.ShouldProcess($Id, 'Create Dots profile overrides')) {
        Invoke-DotsProfileChange create $PSBoundParameters
    }
}

function Edit-DotsProfile {
    <#
    .SYNOPSIS
    Edit a named description or open the guided profile editor.
    .EXAMPLE
    Edit-DotsProfile windows@work -Description 'Work settings'
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory, Position=0)][Alias('Name')]
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Id,
        [AllowEmptyString()][string] $Description,
        [switch] $DryRun
    )
    if ($DryRun -or $PSCmdlet.ShouldProcess($Id, 'Edit Dots profile overrides')) {
        Invoke-DotsProfileChange edit $PSBoundParameters
    }
}

function Switch-DotsProfile {
    <#
    .SYNOPSIS
    Select named overrides on this platform. Open a new shell to load changed settings.
    .EXAMPLE
    Switch-DotsProfile windows@work -DryRun
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory, Position=0)][Alias('Name')]
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Id,
        [switch] $DryRun
    )
    if ($DryRun -or $PSCmdlet.ShouldProcess($Id, 'Activate Dots profile overrides')) {
        Invoke-DotsProfileChange activate $PSBoundParameters
    }
}

function Reset-DotsProfile {
    <#
    .SYNOPSIS
    Clear the named selection and retain the override files.
    .EXAMPLE
    Reset-DotsProfile -DryRun
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param([switch] $DryRun)
    if ($DryRun -or $PSCmdlet.ShouldProcess('Current platform', 'Deactivate Dots profile overrides')) {
        Invoke-DotsProfileChange deactivate $PSBoundParameters
    }
}

function Invoke-DotsConfigRequest {
    param([string] $Action, [Collections.IDictionary] $Options)
    if ($Options['Defaults'] -and $Options['Profile']) { throw 'Choose either -Defaults or -Profile.' }
    $arguments = @('config', $Action, '--json')
    if ($Options['Profile']) { $arguments += @('--profile', $Options['Profile']) }
    foreach ($pair in @{ Defaults='--defaults'; NoRefresh='--no-refresh'; DryRun='--dry-run'; JsonValue='--json-value' }.GetEnumerator()) {
        if ($Options[$pair.Key]) { $arguments += $pair.Value }
    }
    if ($Options['Key']) { $arguments += @('--', $Options['Key']) }
    if ($Options.ContainsKey('Value')) { $arguments += $Options['Value'] }
    Write-Verbose "Running dots config $Action"
    Invoke-DotsRequest -Arguments $arguments -Check:($Action -eq 'check')
}

function Get-DotsConfig {
    <#
    .SYNOPSIS
    Return an effective Dots configuration value or list all settings.
    .EXAMPLE
    Get-DotsConfig DOTS_INIT_THEME -Profile windows@work
    #>
    [CmdletBinding(DefaultParameterSetName='Read')]
    param(
        [Parameter(Position=0, ParameterSetName='Read')][ValidateNotNullOrEmpty()]
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Key,
        [Parameter(ParameterSetName='List', Mandatory)][switch] $List,
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Profile,
        [switch] $Defaults
    )
    $action = if ($Key) { 'get' } else { 'list' }
    Invoke-DotsConfigRequest $action $PSBoundParameters
}

function Set-DotsConfig {
    <#
    .SYNOPSIS
    Save a literal setting. Use -JsonValue for structured JSON, or -DryRun to plan only.
    .EXAMPLE
    Set-DotsConfig DOTS_INIT_THEME 0 -Profile windows@work -DryRun
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory, Position=0)][ArgumentCompleter([DotsArgumentCompleter])][string] $Key,
        [Parameter(Mandatory, Position=1)][AllowEmptyString()]
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Value,
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Profile,
        [switch] $Defaults, [switch] $JsonValue, [switch] $NoRefresh, [switch] $DryRun
    )
    if ($DryRun -or $PSCmdlet.ShouldProcess($Key, 'Save Dots setting')) {
        Invoke-DotsConfigRequest set $PSBoundParameters
    }
}

function Reset-DotsConfig {
    <#
    .SYNOPSIS
    Unset one saved setting and reveal the inherited value.
    .EXAMPLE
    Reset-DotsConfig DOTS_INIT_THEME -Profile windows@work -DryRun
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory, Position=0)][ArgumentCompleter([DotsArgumentCompleter])][string] $Key,
        [ArgumentCompleter([DotsArgumentCompleter])][string] $Profile,
        [switch] $Defaults, [switch] $NoRefresh, [switch] $DryRun
    )
    if ($DryRun -or $PSCmdlet.ShouldProcess($Key, 'Reset Dots setting')) {
        Invoke-DotsConfigRequest unset $PSBoundParameters
    }
}

function Test-DotsConfig {
    <#
    .SYNOPSIS
    Return a validation report for the active or selected Dots configuration.
    .EXAMPLE
    Test-DotsConfig -Profile windows
    #>
    [CmdletBinding()]
    param([ArgumentCompleter([DotsArgumentCompleter])][string] $Profile, [switch] $Defaults)
    Invoke-DotsConfigRequest check $PSBoundParameters
}

function Sync-DotsConfig {
    <#
    .SYNOPSIS
    Refresh active visual settings while keeping the published palette.
    .EXAMPLE
    Sync-DotsConfig -DryRun
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param([switch] $DryRun)
    if ($DryRun -or $PSCmdlet.ShouldProcess('Current Dots preferences', 'Refresh visual settings')) {
        Invoke-DotsConfigRequest refresh $PSBoundParameters
    }
}
