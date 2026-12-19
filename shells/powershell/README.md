# PowerShell

Link `profile.ps1` to each engine's `$PROFILE.CurrentUserAllHosts`, or let the
[installer](../../docs/installation.md) do this. The legacy host profile remains
available for older links. Both resolve the checkout through file and directory
links.

Keep personal settings in `profiles/<id>/shells/powershell/local.ps1`. That file
runs after the shared helpers and before automatic tools. For example, use
`$DotsPowerShellTools = @('starship', 'zoxide')` there to enable just those two
integrations. See [PowerShell startup](../../docs/shell-init.md#powershell-profile)
for optional modules, key bindings and reload behavior.
