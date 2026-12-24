# The profile never imports this module eagerly. No palette, application,
# runtime or theme directory is opened until its first explicit lookup.
class DotsColor {
    [byte] $Red
    [byte] $Green
    [byte] $Blue

    DotsColor([byte] $r, [byte] $g, [byte] $b) {
        $this.Red = $r
        $this.Green = $g
        $this.Blue = $b
    }

    DotsColor([string] $value) {
        if ($value -cnotmatch '\A#[a-fA-F0-9]{6}\z') { throw 'Expected a #RRGGBB color.' }
        $this.Red = [Convert]::ToByte($value.Substring(1, 2), 16)
        $this.Green = [Convert]::ToByte($value.Substring(3, 2), 16)
        $this.Blue = [Convert]::ToByte($value.Substring(5, 2), 16)
    }

    [string] Hex() { return '#{0:X2}{1:X2}{2:X2}' -f $this.Red, $this.Green, $this.Blue }
    [string] ToString() { return $this.Hex() }
    [byte[]] RGB() { return @($this.Red, $this.Green, $this.Blue) }
    [string] RGBString() { return $this.RGB() -join ', ' }

    hidden [double[]] Cylindrical([bool] $value) {
        $r = $this.Red / 255.0
        $g = $this.Green / 255.0
        $b = $this.Blue / 255.0
        $max = [Math]::Max($r, [Math]::Max($g, $b))
        $min = [Math]::Min($r, [Math]::Min($g, $b))
        $delta = $max - $min
        $light = ($max + $min) / 2
        if ($delta -eq 0) { return @(0, 0, $max) }
        if ($max -eq $r) { $hue = ($g - $b) / $delta }
        elseif ($max -eq $g) { $hue = 2 + ($b - $r) / $delta }
        else { $hue = 4 + ($r - $g) / $delta }
        $hue = (360 + 60 * $hue) % 360
        if ($value) { return @($hue, ($delta / $max), $max) }
        return @($hue, ($delta / (1 - [Math]::Abs(2 * $light - 1))), $light)
    }

    [double[]] HSL() { return $this.Cylindrical($false) }
    [double[]] HSV() { return $this.Cylindrical($true) }
    hidden [string] Describe([double[]] $components) {
        return '{0}, {1}%, {2}%' -f [Math]::Round($components[0]),
            [Math]::Round(100 * $components[1]), [Math]::Round(100 * $components[2])
    }
    [string] HSLString() { return $this.Describe($this.HSL()) }
    [string] HSVString() { return $this.Describe($this.HSV()) }
    [double[]] CMYK() {
        $max = [Math]::Max($this.Red, [Math]::Max($this.Green, $this.Blue))
        if ($max -eq 0) { return @(0, 0, 0, 1) }
        return @((1 - $this.Red / $max), (1 - $this.Green / $max),
                 (1 - $this.Blue / $max), (1 - $max / 255.0))
    }
    [string] CMYKString() {
        $percent = foreach ($part in $this.CMYK()) { [Math]::Round($part * 100).ToString() + '%' }
        return $percent -join ', '
    }

    hidden [double] Linear([byte] $channel) {
        $c = $channel / 255.0
        if ($c -le 0.04045) { return $c / 12.92 }
        return [Math]::Pow(($c + 0.055) / 1.055, 2.4)
    }
    [double] Luminance() {
        return 0.2126 * $this.Linear($this.Red) + 0.7152 * $this.Linear($this.Green) + 0.0722 * $this.Linear($this.Blue)
    }
    [int] Brightness() {
        return [Math]::Floor(0.299 * $this.Red + 0.587 * $this.Green + 0.114 * $this.Blue + 0.5)
    }
    [double] Contrast([DotsColor] $other) {
        $a = $this.Luminance()
        $b = $other.Luminance()
        return ([Math]::Max($a, $b) + 0.05) / ([Math]::Min($a, $b) + 0.05)
    }
    [int] Ansi256() {
        if ($this.Red -eq $this.Green -and $this.Red -eq $this.Blue) {
            if ($this.Red -lt 8) { return 16 }
            if ($this.Red -gt 248) { return 231 }
            return 232 + [Math]::Floor(($this.Red - 8) * 24 / 247)
        }
        return 16 + 36 * [Math]::Floor(($this.Red * 5 + 127) / 255) +
            6 * [Math]::Floor(($this.Green * 5 + 127) / 255) + [Math]::Floor(($this.Blue * 5 + 127) / 255)
    }
    [string] Foreground256() { return [string][char]27 + '[38;5;' + $this.Ansi256() + 'm' }
    [string] Background256() { return [string][char]27 + '[48;5;' + $this.Ansi256() + 'm' }
    [string] Foreground() { return [string][char]27 + '[38;2;' + ($this.RGB() -join ';') + 'm' }
    [string] Background() { return [string][char]27 + '[48;2;' + ($this.RGB() -join ';') + 'm' }
}

class DotsTheme {
    [string] $Id
    [string] $Family
    [string] $Flavor
    [string] $Mode
    [string] $Origin
    [string] $Generation
    [Collections.IDictionary] $Native
    [Collections.IDictionary] $Resolved
    [Collections.IDictionary] $Roles
    [Collections.IDictionary] $Colors

    [string] Blocks() {
        $blocks = [Text.StringBuilder]::new()
        foreach ($color in $this.Colors.psbase.Values) {
            [void]$blocks.Append($color.Background()).Append('   ')
        }
        return $blocks.Append([char]27).Append('[0m').ToString()
    }
    [void] Table() { Show-DotsPaletteTable -Palette $this -Color auto }
    [string] ToString() { return $this.Id }
}

# PowerShell 5.1 and 7 both use Hashtable's virtual indexer. Keep the four
# compatibility keys explicit, and leave named-theme reads entirely lazy.
class DotsThemeIndex : Collections.Hashtable {
    DotsThemeIndex() : base([StringComparer]::OrdinalIgnoreCase) {}
    [object] get_Item([object] $key) { return Get-DotsTheme -Name ([string]$key) }
    [bool] ContainsKey([object] $key) { return (Get-DotsTheme -List) -contains $key }
    [bool] Contains([object] $key) { return $this.ContainsKey($key) }
    [Collections.IDictionaryEnumerator] GetEnumerator() {
        $table = [ordered]@{}
        $entries = Get-DotsPaletteIndex
        foreach ($id in Get-DotsTheme -List) {
            # Keep selectable but unavailable dynamic themes in enumeration.
            $table[$id] = if ($entries.PSObject.Properties[$id].Value.error) { $null } else { $this[$id] }
        }
        return $table.GetEnumerator()
    }
}

class DotsCatppuccinIndex : Collections.Hashtable {
    DotsCatppuccinIndex() : base([StringComparer]::OrdinalIgnoreCase) {
        foreach ($name in 'Latte', 'Frappe', 'Macchiato', 'Mocha') { $this.Add($name, $name) }
    }
    [object] get_Item([object] $key) {
        if (-not $this.ContainsKey($key)) { return $null }
        return Get-DotsTheme -Name ('catppuccin-' + ([string]$key).ToLowerInvariant()) -Native
    }
    [Collections.IDictionaryEnumerator] GetEnumerator() {
        $table = [ordered]@{}
        foreach ($name in $this.Keys) { $table[$name] = $this[$name] }
        return $table.GetEnumerator()
    }
}

class DotsArgumentCompleter : Management.Automation.IArgumentCompleter {
    [Collections.Generic.IEnumerable[Management.Automation.CompletionResult]] CompleteArgument(
        [string]$command, [string]$parameter, [string]$word,
        [Management.Automation.Language.CommandAst]$ast, [Collections.IDictionary]$bound) {
        try {
            return [Management.Automation.CompletionResult[]]@(Complete-DotsModuleArgument $command $parameter $word $bound)
        } catch { return [Management.Automation.CompletionResult[]]@() }
    }
}

$script:Checkout = $null
$script:WindowsHost = $PSEdition -eq 'Desktop' -or $IsWindows
$script:Index = $null
$script:Published = $null
$script:PaletteObjects = @{}
. "$PSScriptRoot/Palette.ps1"
. "$PSScriptRoot/Commands.ps1"
. "$PSScriptRoot/Management.ps1"

$DotsThemes = [DotsThemeIndex]::new()
$DotsThemes.PSObject.Properties.Add([Management.Automation.PSScriptProperty]::new('Keys', { @(Get-DotsTheme -List) }))
$DotsThemes.PSObject.Properties.Add([Management.Automation.PSScriptProperty]::new('Count', { @(Get-DotsTheme -List).Count }))
$Catppuccin = [DotsCatppuccinIndex]::new()
foreach ($indexVariable in $DotsThemes, $Catppuccin) {
    $indexVariable.PSObject.Properties.Add([Management.Automation.PSScriptProperty]::new('Values', {
        ,@(foreach ($entry in $this.GetEnumerator()) { ,$entry.Value })
    }))
}

# The manifest is the single list of exported functions. Keep variables
# explicit so no caller receives internal cache or checkout state.
Export-ModuleMember -Function * -Variable DotsThemes, Catppuccin
