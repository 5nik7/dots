function Get-DotsCheckout {
    if ($script:Checkout) { return $script:Checkout }
    # Installation links just this module, with no dependency on a loaded
    # profile or an inherited checkout from a different shell.
    $path = $PSScriptRoot
    $links = 0
    for ($level = 0; $level -lt 4; $level++) {
        while ([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint) {
            $target = @( (Get-Item -LiteralPath $path -Force -ErrorAction Stop).Target )[0]
            $links++
            if (-not $target -or $links -gt 40) { throw 'Invalid Dots module link.' }
            $path = [IO.Path]::GetFullPath([IO.Path]::Combine([IO.Path]::GetDirectoryName($path), $target))
        }
        $path = [IO.Path]::GetDirectoryName($path)
    }
    if (-not [IO.File]::Exists("$path/lib/dots/files/entry.ps1")) {
        throw 'The Dots module must be linked to its checkout.'
    }
    $script:Checkout = $path
    return $path
}

function Invoke-DotsRequest {
    param([string[]] $Arguments, [string] $Controller = 'cli', [switch] $Text,
          [switch] $Interactive, [switch] $Check)
    $root = Get-DotsCheckout
    # A cmdlet's -Profile parameter is case-insensitively equal to the
    # automatic variable. Keep the adapter's all-hosts discovery untouched.
    $local:PROFILE = $global:PROFILE
    . "$root/lib/dots/files/entry.ps1"
    if ($Interactive) {
        Invoke-DotsFiles $root $Controller $Arguments
    } else {
        $output = @(Invoke-DotsFiles $root $Controller $Arguments)
    }
    $code = $script:DotsFilesExitCode
    if ($code -ne 0 -and -not ($Check -and $code -eq 1 -and $output.Count)) {
        throw "Dots exited with status $code."
    }
    if ($Interactive) { return }
    if ($Text) { return $output }
    if (-not $output.Count) { throw 'Dots returned no structured data.' }
    $json = $output -join [Environment]::NewLine
    try { ConvertFrom-Json -InputObject $json -ErrorAction Stop }
    catch {
        # Application catalogs can contain both "bold" and "Bold". A
        # PSObject cannot represent this. Preserve both via keyed access.
        if ($_.FullyQualifiedErrorId -notmatch '^(DuplicateKeysInJsonString|KeysWithDifferentCasingInJsonString),') { throw }
        if ($PSVersionTable.PSEdition -eq 'Core') {
            ConvertFrom-Json -InputObject $json -AsHashtable -ErrorAction Stop
        } else {
            Add-Type -AssemblyName System.Web.Extensions -ErrorAction Stop
            $serializer = [Web.Script.Serialization.JavaScriptSerializer]::new()
            $serializer.MaxJsonLength = $json.Length
            $serializer.DeserializeObject($json)
        }
    }
}

function Complete-DotsModuleArgument {
    param($Command, $Parameter, $Word, $Bound)
    $word = $word.TrimStart([char]39, [char]34)
    if ($parameter -eq 'Theme' -or ($command -like '*-DotsTheme' -and $parameter -eq 'Name')) {
        $candidates = Get-DotsTheme -List
    } elseif ($parameter -in 'Foreground','Background' -or $command -like '*-DotsColor') {
        $options = @{}
        if ($bound['Theme']) { $options.Name = $bound['Theme'] }
        if ($bound['Native']) { $options.Native = $true }
        $theme = Get-DotsTheme @options
        $candidates = if ($bound['Role']) { $theme.Roles.psbase.Keys } else { $theme.Colors.psbase.Keys }
    } else {
        $arguments = @('--complete', 'powershell', 'dots')
        if ($parameter -in 'Id','Profile') {
            $action = if ($command -like '*Switch-DotsProfile') { 'activate' }
                elseif ($command -like '*Edit-DotsProfile') { 'edit' } else { 'show' }
            $arguments += @('profile', $action)
        } else {
            $arguments += @('config', 'set')
            if ($bound['Profile']) { $arguments += @('--profile', $bound['Profile']) }
            if ($bound['Defaults']) { $arguments += '--defaults' }
            if ($parameter -eq 'Value') {
                if (-not $bound['Key']) { return }
                $arguments += $bound['Key']
            }
        }
        $rows = Invoke-DotsRequest -Controller native-completion -Arguments ($arguments + $word)
        $candidates = foreach ($row in $rows) { $row.value }
    }
    foreach ($name in $candidates) {
        if (-not $name -or -not $name.StartsWith($word, [StringComparison]::OrdinalIgnoreCase)) { continue }
        $literal = if ($name -cmatch '\A[a-zA-Z0-9_][a-zA-Z0-9_.@/-]*\z') { $name }
            else { "'" + $name.Replace("'", "''") + "'" }
        [Management.Automation.CompletionResult]::new($literal, $name, 'ParameterValue', $name)
    }
}

function ConvertFrom-DotsPaletteJson {
    param([string] $Json)
    # ConvertFrom-Json autoloads the entire Utility module on first use.
    # Use the same public parser from the host's signed assembly when
    # available. Other host layouts can use the ordinary cmdlet.
    if (-not $script:JsonParser) {
        $assembly = [Management.Automation.PSObject].Assembly.FullName
        $utility = $assembly.Replace('System.Management.Automation', 'Microsoft.PowerShell.Commands.Utility')
        $script:JsonParser = [type]::GetType("Microsoft.PowerShell.Commands.JsonObject, $utility")
        if (-not $script:JsonParser) { return ConvertFrom-Json -InputObject $Json -ErrorAction Stop }
    }
    $failure = $null
    $value = $script:JsonParser::ConvertFromJson($Json, [ref]$failure)
    if ($failure) { throw 'Invalid Dots palette JSON.' }
    return $value
}

function Read-DotsPaletteFile {
    param([string] $Path, [int] $Limit = 2097152)
    $file = [IO.FileInfo]::new($Path)
    if (-not $file.Exists -or $file.Length -gt $Limit -or
        ($file.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Expected a bounded regular Dots palette file.'
    }
    $stream = [IO.File]::Open($Path, 'Open', 'Read', [IO.FileShare]'ReadWrite, Delete')
    try {
        if ($stream.Length -gt $Limit) { throw 'Dots palette data is too large.' }
        $reader = [IO.StreamReader]::new($stream, [Text.UTF8Encoding]::new($false, $true))
        try { return $reader.ReadToEnd() } finally { $reader.Dispose() }
    } finally { $stream.Dispose() }
}

function Get-DotsPaletteRoots {
    $environment = @($env:HOME, $env:USERPROFILE, $env:DOTHEMES, $env:THEMES,
        $env:XDG_CONFIG_HOME, $env:APPDATA, $env:XDG_CACHE_HOME, $env:LOCALAPPDATA,
        $env:PYWAL_CACHE_DIR) -join [char]0
    if ([string]::Equals($script:RootEnvironment, $environment, [StringComparison]::Ordinal)) { return $script:Roots }
    $root = Get-DotsCheckout
    $userHome = if ($env:HOME) { $env:HOME } elseif ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    $themes = if ($env:DOTHEMES) { $env:DOTHEMES } elseif ($env:THEMES) { $env:THEMES } else { "$root/themes" }
    $config = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME }
        elseif (-not $script:WindowsHost) { "$userHome/.config" }
        elseif ($env:APPDATA) { $env:APPDATA } else { "$userHome/AppData/Roaming" }
    $cache = if ($env:XDG_CACHE_HOME) { $env:XDG_CACHE_HOME }
        elseif (-not $script:WindowsHost) { "$userHome/.cache" }
        elseif ($env:LOCALAPPDATA) { "$env:LOCALAPPDATA/cache" } else { "$userHome/AppData/Local/cache" }
    $wal = if ($env:PYWAL_CACHE_DIR) { [IO.Path]::Combine($userHome, $env:PYWAL_CACHE_DIR) }
        elseif ($env:XDG_CACHE_HOME) { "$env:XDG_CACHE_HOME/wal" } else { "$userHome/.cache/wal" }
    foreach ($base in $themes, $config, $cache) {
        if (-not [IO.Path]::IsPathRooted($base)) { throw 'Dots palette roots must be absolute.' }
    }
    $script:Roots = @{
        c = $root
        b = [IO.Path]::GetFullPath($themes)
        u = [IO.Path]::GetFullPath("$config/dots/themes")
        w = [IO.Path]::GetFullPath($wal)
        file = [IO.Path]::GetFullPath("$cache/dots/powershell/palettes-v1.json")
    }
    $script:RootEnvironment = $environment
    $script:Index = $null
    return $script:Roots
}

function Test-DotsPaletteInputs {
    param($Inputs, $Roots, $Saved, [string] $Key)
    # Resolve bounded labels once per index and theme. Subsequent reads
    # check timestamps directly, without rebuilding paths or parsing JSON.
    $checks = $script:PaletteInputs[$Key]
    if (-not $checks) {
        $checks = [Collections.Generic.Dictionary[string,long]]::new()
        foreach ($property in $Inputs.PSObject.Properties) {
            $label = $property.Name
            if ($label -cnotmatch '\A(?:[bu](?:/[a-z0-9_-]+(?:/(?:colors\.toml|palette\.toml|theme\.toml|flavors(?:/[a-z0-9_-]+\.toml)?))?)?|w/colors\.json|c/lib/dots/(?:powershell_palette|themes/(?:palette_native|pywal_scheme))\.py)\z') { return $false }
            $prefix = $label.Substring(0, 1)
            $base = $Roots[$prefix]
            $baseName = $base.TrimEnd([IO.Path]::DirectorySeparatorChar)
            $savedName = ([string]$Saved.$prefix).TrimEnd([IO.Path]::DirectorySeparatorChar)
            if ($baseName -cne $savedName -and (-not $script:WindowsHost -or $baseName -ne $savedName)) { return $false }
            $path = if ($label.Length -eq 1) { $base } else { [IO.Path]::Combine($base, $label.Substring(2)) }
            if ($property.Value -isnot [long]) { return $false }
            $checks[$path] = $property.Value
        }
        if (-not $checks.Count) { return $false }
        $script:PaletteInputs[$Key] = $checks
    }
    foreach ($check in $checks.GetEnumerator()) {
        if ([IO.File]::GetLastWriteTimeUtc($check.Key).Ticks -ne $check.Value) { return $false }
    }
    return $true
}

function Get-DotsPaletteIndex {
    param([string] $Name, [switch] $Refresh)
    $roots = Get-DotsPaletteRoots
    $stamp = [IO.File]::GetLastWriteTimeUtc($roots.file).Ticks
    $candidate = $script:Index
    if (-not $candidate -or $stamp -ne $script:IndexStamp) {
        $script:PaletteInputs = @{}
        $candidate = $null
        if (-not $Refresh -and [IO.File]::Exists($roots.file)) {
            try {
                $raw = Read-DotsPaletteFile $roots.file 16777216
                $candidate = ConvertFrom-DotsPaletteJson $raw
            } catch { $candidate = $null }
        }
    }
    $valid = -not $Refresh -and $candidate -and $candidate.schema -eq 1 -and
        $candidate.entries -and (Test-DotsPaletteInputs $candidate.inputs $roots $candidate.roots '/')
    if ($valid) {
        $member = if ($Name) { $candidate.entries.PSObject.Properties[$Name] }
        if ($member) { $valid = Test-DotsPaletteInputs $member.Value.inputs $roots $candidate.roots $Name }
        else { $valid = Test-DotsPaletteInputs $candidate.catalog $roots $candidate.roots '/catalog' }
    }
    if (-not $valid) {
        $candidate = Invoke-DotsRequest -Controller powershell-palette -Arguments @('index')
        if ($candidate.schema -ne 1 -or -not $candidate.entries) { throw 'Invalid Dots palette index.' }
        $script:PaletteInputs = @{}
    }
    if (-not [object]::ReferenceEquals($candidate, $script:Index)) {
        $script:Index = $candidate
        $script:IndexStamp = $stamp
        $script:PaletteObjects = @{}
        $script:FromDisk = $valid
    }
    return $candidate.entries
}

function ConvertTo-DotsPalette {
    param($Document, [string] $Origin, [string] $Generation, [switch] $Native)
    if ($Document.schema -ne 1 -or $Document.id -cnotmatch '\A[a-z][a-z0-9_]*(?:-[a-z0-9_]+)*\z' -or
        $Document.theme -cnotmatch '\A[a-z][a-z0-9_-]*\z' -or $Document.flavor -cnotmatch '\A[a-z][a-z0-9_]*\z' -or
        $Document.mode -cnotin 'dark', 'light' -or -not $Document.palette) {
        throw 'Invalid Dots palette data.'
    }
    $palette = [DotsTheme]::new()
    $palette.Id = $Document.id
    $palette.Family = $Document.theme
    $palette.Flavor = $Document.flavor
    $palette.Mode = $Document.mode
    $palette.Origin = $Origin
    $palette.Generation = $Generation
    $palette.Native = [ordered]@{}
    $palette.Resolved = [ordered]@{}
    $palette.Roles = [ordered]@{}
    $palette.Colors = [ordered]@{}
    $colors = @{}
    foreach ($group in 'palette', 'roles', 'colors') {
        $target = switch ($group) {
            'palette' { $palette.Native }
            'roles' { $palette.Roles }
            'colors' { $palette.Resolved }
        }
        foreach ($field in $Document.$group.PSObject.Properties) {
            $name = $field.Name
            $hex = $field.Value
            if ($name -cnotmatch '\A[a-zA-Z_][a-zA-Z0-9_]*\z' -or $hex -isnot [string]) {
                throw 'Invalid Dots palette entry.'
            }
            if (-not $colors[$hex]) { $colors[$hex] = [DotsColor]::new($hex) }
            $target[$name] = $colors[$hex]
            if (-not $Native -or $group -eq 'palette') { $palette.Colors[$name] = $colors[$hex] }
        }
    }
    if (-not $palette.Colors.psbase.Count) { throw 'Empty Dots palette.' }
    foreach ($name in $palette.Colors.psbase.Keys) {
        # Reserved member names remain accessible through Colors['name'].
        if (-not $palette.PSObject.Members[$name]) {
            $palette.PSObject.Properties.Add([Management.Automation.PSNoteProperty]::new($name, $palette.Colors[$name]))
        }
    }
    return $palette
}

function Get-DotsPublishedPalette {
    param([switch] $Refresh, [switch] $Native)
    $userHome = if ($env:HOME) { $env:HOME } elseif ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    $base = if ($env:XDG_STATE_HOME) { $env:XDG_STATE_HOME }
        elseif (-not $script:WindowsHost) { "$userHome/.local/state" }
        elseif ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { "$userHome/AppData/Local" }
    if (-not [IO.Path]::IsPathRooted($base)) { throw 'Dots state root must be absolute.' }
    $state = [IO.Path]::GetFullPath("$base/dots")
    $token = "$state/themes/current"
    $generation = ''
    if ([IO.File]::Exists($token)) {
        $generation = (Read-DotsPaletteFile $token 128).Trim()
        if ($generation -cnotmatch '\Ag\.[a-zA-Z0-9]+\z') { throw 'Invalid Dots theme generation.' }
        $directory = "$state/themes/generations/$generation"
        if ([IO.File]::GetAttributes($directory) -band [IO.FileAttributes]::ReparsePoint) {
            throw 'Invalid Dots theme generation directory.'
        }
    } else {
        $directory = "$state/current/theme"
        if (-not [IO.File]::Exists("$directory/palette.json")) { return }
    }
    $path = "$directory/palette.json"
    $stamp = [IO.File]::GetLastWriteTimeUtc($path).Ticks
    if ($Refresh -or -not $script:Published -or $script:Published.path -ne $path -or
        $script:Published.stamp -ne $stamp) {
        if (($generation -or [IO.File]::Exists("$directory/status")) -and
            (Read-DotsPaletteFile "$directory/status" 64).Trim() -cne 'committed') {
            throw 'Dots theme publication is incomplete.'
        }
        $document = ConvertFrom-DotsPaletteJson (Read-DotsPaletteFile $path)
        $script:Published = @{ path = $path; stamp = $stamp; data = $document; views = @{} }
    }
    $view = [bool]$Native
    if (-not $script:Published.views[$view]) {
        $script:Published.views[$view] = ConvertTo-DotsPalette $script:Published.data Published $generation -Native:$Native
    }
    return $script:Published.views[$view]
}

function Get-DotsTheme {
    <#
    .SYNOPSIS
    Read the published theme, a named source palette, or all selectable IDs.
    .DESCRIPTION
    An unnamed read uses a committed snapshot, falling back to the configured
    selection on an unpublished installation. Origin distinguishes Published,
    Default and Source. Native restricts direct members to upstream colors.
    Refresh bypasses in-memory data and never changes the theme or writes a file.
    .EXAMPLE
    (Get-DotsTheme catppuccin-mocha).Mauve.Hex()
    #>
    [CmdletBinding(DefaultParameterSetName = 'Read')]
    param(
        [Parameter(Position=0, ParameterSetName='Read', ValueFromPipeline)]
        [Alias('Id')][ValidateNotNullOrEmpty()][ArgumentCompleter([DotsArgumentCompleter])][string] $Name,
        [Parameter(ParameterSetName='Read')][switch] $Native,
        [Parameter(Mandatory, ParameterSetName='List')][switch] $List,
        [switch] $Refresh
    )
    process {
        if ($List) {
            $entries = Get-DotsPaletteIndex -Refresh:$Refresh
            foreach ($field in $entries.PSObject.Properties) {
                if ($field.Name -cmatch '\A[a-z][a-z0-9_]*(?:-[a-z0-9_]+)*\z') { $field.Name }
            }
            return
        }
        $origin = 'Source'
        if (-not $Name) {
            $active = Get-DotsPublishedPalette -Refresh:$Refresh -Native:$Native
            if ($active) { return $active }
            $origin = 'Default'
            $Name = if ($env:DOTS_THEME_SELECTION) { $env:DOTS_THEME_SELECTION }
                elseif ($env:DOTS_THEME_DEFAULT) { $env:DOTS_THEME_DEFAULT }
                elseif ($global:dots_options.DOTS_THEME_DEFAULT) { $global:dots_options.DOTS_THEME_DEFAULT }
                else { Invoke-DotsRequest -Arguments @('theme', 'current') -Text }
        }
        $id = $Name.ToLowerInvariant()
        if ($id -cnotmatch '\A[a-z][a-z0-9_]*(?:-[a-z0-9_]+)*\z') { throw 'Invalid Dots theme ID.' }
        $entries = Get-DotsPaletteIndex -Name $id -Refresh:$Refresh
        $key = "$origin/$id/$Native"
        if ($script:PaletteObjects[$key]) { return $script:PaletteObjects[$key] }
        for ($attempt = 0; $attempt -lt 2; $attempt++) {
            $entry = $entries.PSObject.Properties[$id].Value
            if (-not $entry) { throw "Unknown Dots theme '$id'." }
            if ($entry.error) {
                if ($entry.error -cin 'Missing or invalid Pywal colors.json', 'Duplicate bundled and user theme') {
                    throw "$id - $($entry.error)."
                }
                throw "Invalid or unavailable Dots theme '$id'."
            }
            try {
                $document = ConvertFrom-DotsPaletteJson $entry.data
                if ($document.id -cne $id) { throw 'Mismatched Dots theme ID.' }
                $palette = ConvertTo-DotsPalette $document $origin '' -Native:$Native
                $script:PaletteObjects[$key] = $palette
                return $palette
            } catch {
                if ($attempt -or -not $script:FromDisk) { throw }
                $entries = Get-DotsPaletteIndex -Name $id -Refresh
            }
        }
    }
}
