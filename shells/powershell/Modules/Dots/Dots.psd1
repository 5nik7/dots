@{
    RootModule = 'Dots.psm1'
    ModuleVersion = '1.0.0'
    GUID = '148d0b41-b17d-4fed-93e9-1b9ca61fb4ba'
    Author = 'Dots contributors'
    Description = 'Read Dots palettes and manage themes, profile overrides and configuration.'
    PowerShellVersion = '5.1'
    CompatiblePSEditions = @('Desktop', 'Core')
    FunctionsToExport = @(
        'Get-DotsTheme', 'Get-DotsColor', 'Show-DotsTheme', 'Set-DotsTheme',
        'Sync-DotsTheme', 'Format-DotsText', 'Get-DotsContrast',
        'Get-DotsProfile', 'Test-DotsProfile', 'New-DotsProfile', 'Edit-DotsProfile',
        'Switch-DotsProfile', 'Reset-DotsProfile',
        'Get-DotsConfig', 'Set-DotsConfig', 'Reset-DotsConfig', 'Test-DotsConfig', 'Sync-DotsConfig'
    )
    VariablesToExport = @('DotsThemes', 'Catppuccin')
    CmdletsToExport = @()
    AliasesToExport = @()
}
