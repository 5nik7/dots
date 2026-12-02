# This native entry runs in the caller's PowerShell process, including direct
# bin/dots.ps1 invocation. Inspect a literal name without module autoload.
function Invoke-DotsDebugCommand {
    param([string] $Root, [string] $Mode, [string] $Name, [string[]] $Forward, [hashtable] $Presentation)
    $aliasInfo = Microsoft.PowerShell.Management\Get-Item -LiteralPath ('Alias:\' + $Name) -ErrorAction SilentlyContinue
    $definition = Microsoft.PowerShell.Management\Get-Item -LiteralPath ('Function:\' + $Name) -ErrorAction SilentlyContinue
    $binding = @{}
    $previous = @{}
    foreach ($kind in 'FUNCTION', 'ALIAS') {
        $keys = @('NAME', 'FILE', 'LINE', 'SHELL', 'STDIN')
        if ($kind -eq 'FUNCTION') { $keys += 'AUTOLOAD' }
        foreach ($key in $keys) {
            $variable = 'DOTS_DEBUG_' + $kind + '_' + $key
            $previous[$variable] = [Environment]::GetEnvironmentVariable($variable)
        }
    }
    try {
        foreach ($variable in $previous.Keys) { [Environment]::SetEnvironmentVariable($variable, $null) }
        if ($aliasInfo -is [System.Management.Automation.AliasInfo] -and $aliasInfo.Name -ieq $Name) {
            $env:DOTS_DEBUG_ALIAS_NAME = $Name
            $env:DOTS_DEBUG_ALIAS_SHELL = 'powershell'
            if ($Mode -cin @('-s', '--source')) {
                $quotedName = [System.Management.Automation.Language.CodeGeneration]::EscapeSingleQuotedStringContent($aliasInfo.Name)
                $quotedTarget = [System.Management.Automation.Language.CodeGeneration]::EscapeSingleQuotedStringContent($aliasInfo.Definition)
                $binding['InputText'] = "Set-Alias -Name '$quotedName' -Value '$quotedTarget'"
                $env:DOTS_DEBUG_ALIAS_STDIN = '1'
            }
        }
        if ($definition -and $definition.Name -ieq $Name -and $definition.ScriptBlock) {
            $ast = $definition.ScriptBlock.Ast
            if ($ast.Parent -is [System.Management.Automation.Language.FunctionDefinitionAst]) {
                $ast = $ast.Parent
            }
            $env:DOTS_DEBUG_FUNCTION_NAME = $Name
            $file = $definition.ScriptBlock.File
            if ($file -and ([IO.FileInfo] $file).FullName -ceq $file) {
                $env:DOTS_DEBUG_FUNCTION_FILE = $file
            }
            $env:DOTS_DEBUG_FUNCTION_LINE = [string] $ast.Extent.StartLineNumber
            $env:DOTS_DEBUG_FUNCTION_SHELL = 'powershell'
            if (-not $env:DOTS_DEBUG_ALIAS_NAME -and $Mode -cin @('-s', '--source')) {
                $binding['InputText'] = $ast.Extent.Text
                $env:DOTS_DEBUG_FUNCTION_STDIN = '1'
            }
        }
        Invoke-DotsFiles $Root 'cli' $Forward $Presentation @binding
    } finally {
        foreach ($item in $previous.GetEnumerator()) { [Environment]::SetEnvironmentVariable($item.Key, $item.Value) }
    }
}
