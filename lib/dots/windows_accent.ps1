# Private Windows adapter, called with one receipt directory per accent change.
param(
    [ValidateSet('Inspect','Apply','Restore')][string]$Action = 'Inspect',
    [string]$Color,
    [string]$StateDirectory
)
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSEdition -eq 'Core') {
    $native = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $options = @('-Action', $Action)
    if ($Color) { $options += @('-Color', $Color) }
    if ($StateDirectory) { $options += @('-StateDirectory', $StateDirectory) }
    & $native -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $PSCommandPath @options
    exit $LASTEXITCODE
}
# The Dots launcher can inherit PowerShell 7 module paths into this 5.1 child.
# All cmdlets used here ship with Windows PowerShell.
$env:PSModulePath = [IO.Path]::Combine($PSHOME, 'Modules')

function Get-Accent {
    $settings = [Windows.UI.ViewManagement.UISettings,Windows.UI.ViewManagement,ContentType=WindowsRuntime]::new()
    $value = $settings.GetColorValue([Windows.UI.ViewManagement.UIColorType,Windows.UI.ViewManagement,ContentType=WindowsRuntime]::Accent)
    '#{0:X2}{1:X2}{2:X2}' -f $value.R, $value.G, $value.B
}

function Test-AccentApi {
    # The setter is private. Microsoft uxtheme.pdb E5ED82B837F460A6F048D81974686DF21
    # identifies this x64 DLL's ordinal 122 as SetUserColorPreference (RVA 0x4a8f0).
    $dll = Join-Path ([Environment]::SystemDirectory) 'uxtheme.dll'
    [Environment]::Is64BitProcess -and (Get-FileHash -LiteralPath $dll).Hash -eq 'E2E972E21A16C62E7C678334DC50F33C2F327C1B6854A2FB096CA244AE650F27'
}
function Import-AccentApi {
    Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class DotsAccent {
    [StructLayout(LayoutKind.Sequential)]
    public struct Preference { public uint Companion; public uint Accent; }
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    [DllImport("uxtheme.dll", ExactSpelling=true, PreserveSig=false)]
    private static extern void GetUserColorPreference(out Preference colors, [MarshalAs(UnmanagedType.I1)] bool reload);
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    [DllImport("uxtheme.dll", EntryPoint="#122", ExactSpelling=true, PreserveSig=false)]
    private static extern void SetUserColorPreference(ref Preference colors, [MarshalAs(UnmanagedType.I1)] bool commit);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    private static extern IntPtr SendMessageTimeout(IntPtr window, uint message, UIntPtr wParam, string setting, uint flags, uint timeout, out UIntPtr result);
    public static void Notify() {
        UIntPtr result;
        SendMessageTimeout(new IntPtr(65535), 0x1a, UIntPtr.Zero, "ImmersiveColorSet", 2, 200, out result);
    }
    public static Preference Read() {
        Preference result;
        GetUserColorPreference(out result, true);
        return result;
    }
    public static void Write(uint companion, uint accent) {
        Preference colors = new Preference { Companion = companion, Accent = accent };
        SetUserColorPreference(ref colors, true);
    }
    public static uint WithRgb(uint color, string rgb) {
        return (color & 0xff000000u) | Convert.ToUInt32(rgb.Substring(5,2) + rgb.Substring(3,2) + rgb.Substring(1,2),16);
    }
}
"@
}

$desktopKey = 'HKCU:\Control Panel\Desktop'
$accentKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent'
$dwmKey = 'HKCU:\Software\Microsoft\Windows\DWM'
function Get-AccentPalette {
    $palette = Get-ItemPropertyValue -LiteralPath $accentKey -Name AccentPalette
    if ($palette -isnot [byte[]] -or $palette.Length -ne 32) { throw 'Unsupported Windows accent palette.' }
    ,$palette
}
function Get-DwmColors {
    $values = @{}
    $key = Get-Item -LiteralPath $dwmKey
    foreach ($name in @('AccentColor','ColorizationColor','ColorizationAfterglow')) { $values[$name] = $key.GetValue($name, $null) }
    $values
}
function Get-AccentSnapshot {
    $pref = [DotsAccent]::Read()
    $dwm = Get-DwmColors
    [ordered]@{
        color = Get-Accent
        auto = Get-AutoColorization
        companion = $pref.Companion
        accent = $pref.Accent
        palette = [Convert]::ToBase64String((Get-AccentPalette))
        dwm = [ordered]@{
            AccentColor = $dwm.AccentColor
            ColorizationColor = $dwm.ColorizationColor
            ColorizationAfterglow = $dwm.ColorizationAfterglow
        }
    }
}
function Write-AccentReceipt([string]$Path, $Data) {
    $tmp = "$Path.$([Guid]::NewGuid()).tmp"
    [IO.File]::WriteAllText($tmp, ($Data | ConvertTo-Json -Compress))
    [IO.File]::Move($tmp, $Path)
}
function Set-EffectiveAccent([string]$Rgb, [uint32]$Requested) {
    # Windows derives seven shades asynchronously and can darken its central
    # swatch. Wait for the new persisted choice before updating that swatch.
    $deadline = [DateTime]::UtcNow.AddSeconds(5)
    do {
        Start-Sleep -Milliseconds 250
        $menu = (Get-Item -LiteralPath $accentKey).GetValue('AccentColorMenu', $null)
        if ($null -ne $menu -and ([int64]$menu -band 4294967295L) -eq $Requested) { break }
    } while ([DateTime]::UtcNow -lt $deadline)
    if (([int64]$menu -band 4294967295L) -ne $Requested) { throw 'Windows did not persist the requested accent.' }
    $palette = Get-AccentPalette
    $newPalette = $palette.Clone()
    for ($i = 0; $i -lt 3; $i++) { $newPalette[12+$i] = [Convert]::ToByte($Rgb.Substring(1+2*$i, 2), 16) }
    if ([Convert]::ToBase64String($palette) -ne [Convert]::ToBase64String($newPalette)) {
        Set-ItemProperty -LiteralPath $accentKey -Name AccentPalette -Value $newPalette
        [DotsAccent]::Notify()
    }
}
function Get-AutoColorization {
    (Get-Item -LiteralPath $desktopKey).GetValue('AutoColorization', $null)
}
function Set-AutoColorization($Value) {
    if ($null -eq $Value) {
        if ($null -ne (Get-AutoColorization)) { Remove-ItemProperty -LiteralPath $desktopKey -Name AutoColorization }
    } else {
        $null = New-ItemProperty -LiteralPath $desktopKey -Name AutoColorization -PropertyType DWord -Value ([int]$Value) -Force
    }
}
function Wait-Accent([string]$Expected) {
    $deadline = [DateTime]::UtcNow.AddSeconds(5)
    do {
        if ((Get-Accent) -eq $Expected) { return }
        Start-Sleep -Milliseconds 200
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "Windows did not report the expected accent $Expected."
}
function Restore-Preference($Record) {
    [DotsAccent]::Write($Record.companion, $Record.accent)
    Set-AutoColorization $Record.auto
    if ($Record.palette) {
        # Let the native writer finish, then restore the saved palette and DWM
        # values, including custom shades Windows otherwise derives again.
        $deadline = [DateTime]::UtcNow.AddSeconds(5)
        do {
            Start-Sleep -Milliseconds 250
            $actual = (Get-Item -LiteralPath $accentKey).GetValue('AccentColorMenu', $null)
            if (([int64]$actual -band 4294967295L) -eq $Record.accent) { break }
        } while ([DateTime]::UtcNow -lt $deadline)
        Set-ItemProperty -LiteralPath $accentKey -Name AccentPalette -Value ([Convert]::FromBase64String($Record.palette))
        foreach ($name in @('AccentColor','ColorizationColor','ColorizationAfterglow')) {
            $old = $Record.dwm.$name
            if ($null -ne $old) { $null = New-ItemProperty -LiteralPath $dwmKey -Name $name -PropertyType DWord -Value ([int]$old) -Force }
            elseif ($null -ne (Get-Item -LiteralPath $dwmKey).GetValue($name, $null)) { Remove-ItemProperty -LiteralPath $dwmKey -Name $name }
        }
        [DotsAccent]::Notify()
    }
    Wait-Accent $Record.color
}

$mutex = $null
$acquired = $false
try {
    if ($Action -ne 'Inspect') {
        if (-not $StateDirectory -or -not [IO.Path]::IsPathRooted($StateDirectory)) { throw 'Supply an absolute StateDirectory.' }
        if ($Action -eq 'Apply' -and $Color -notmatch '^#[0-9a-f]{6}$') { throw 'Supply Color as #RRGGBB.' }
        $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $mutex = New-Object Threading.Mutex($false, "Local\DotsWindowsAccent-$sid")
        try { $acquired = $mutex.WaitOne(10000) }
        catch [Threading.AbandonedMutexException] { $acquired = $true }
        if (-not $acquired) { throw 'Another Windows accent operation is running.' }
    }
    $current = Get-Accent
    $auto = Get-AutoColorization
    $supported = Test-AccentApi
    $result = @{
        color = $current
        themePath = [Environment]::ExpandEnvironmentVariables((Get-ItemPropertyValue 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes' -Name CurrentTheme))
        changed = $false
        automatic = [bool]$auto
        supported = $supported
    }
    if (-not $supported) { $result.detail = 'Accent application is unavailable for this Windows uxtheme.dll build.' }
    if ($Action -eq 'Restore' -or ($Action -eq 'Apply' -and ($current -ne $Color -or $auto))) {
        if (-not $supported) { throw $result.detail }
        Import-AccentApi
        $pref = [DotsAccent]::Read()
        $receipt = Join-Path $StateDirectory 'accent.json'
        $applied = Join-Path $StateDirectory 'accent-applied.json'
        $record = if ([IO.File]::Exists($receipt)) { Get-Content -LiteralPath $receipt -Raw -Encoding UTF8 | ConvertFrom-Json }
        if ($Action -eq 'Apply') {
            $Color = $Color.ToUpperInvariant()
            if ($record) {
                if ($record.target -ne $Color -or $pref.Accent -ne $record.accent -or $pref.Companion -ne $record.companion -or $auto -ne $record.auto) {
                    throw 'Accent receipt conflicts with the current operation.'
                }
            } else {
                $record = @{schema=2; color=$current; auto=$auto; companion=$pref.Companion; accent=$pref.Accent; target=$Color;
                    palette=[Convert]::ToBase64String((Get-AccentPalette)); dwm=(Get-DwmColors)}
                $null = [IO.Directory]::CreateDirectory($StateDirectory)
                Write-AccentReceipt $receipt $record
            }
            try {
                if ($auto) { Set-AutoColorization 0 }
                $requested = [DotsAccent]::WithRgb($pref.Accent, $Color)
                [DotsAccent]::Write($pref.Companion, $requested)
                Set-EffectiveAccent $Color $requested
                Wait-Accent $Color
                if (-not [IO.File]::Exists($applied)) { Write-AccentReceipt $applied (Get-AccentSnapshot) }
            } catch {
                $problem = $_.Exception.Message
                Restore-Preference $record
                throw "$problem Restored previous accent."
            }
            $result.changed = $true
        } elseif (-not $record) {
            throw 'Accent recovery receipt is missing.'
        } elseif ($pref.Accent -ne $record.accent -or $pref.Companion -ne $record.companion -or $auto -ne $record.auto -or $current -ne $record.color) {
            # A failed/interrupted apply may have changed just automatic mode.
            $requested = [DotsAccent]::WithRgb($record.accent, $record.target)
            if (($pref.Accent -ne $requested -and $pref.Accent -ne $record.accent) -or $auto) {
                throw 'Windows accent has changed since application.'
            }
            if ([IO.File]::Exists($applied) -and [IO.File]::ReadAllText($applied) -cne ((Get-AccentSnapshot) | ConvertTo-Json -Compress)) {
                throw 'Windows accent settings differ from the applied receipt.'
            }
            Restore-Preference $record
            $result.changed = $true
        }
        $result.color = Get-Accent
        $result.automatic = [bool](Get-AutoColorization)
    }
    $result | ConvertTo-Json -Compress
} catch {
    @{error=$_.Exception.Message} | ConvertTo-Json -Compress
    exit 1
} finally {
    if ($acquired) { $mutex.ReleaseMutex() }
    if ($mutex) { $mutex.Dispose() }
}
