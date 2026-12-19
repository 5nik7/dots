def --wrapped .ln [...args] {
    if $env.dots_options.DOTS_INIT_ALIASES == '0' { error make {msg: 'Dots shortcuts are disabled'} }
    if ($env.dots_options.DOTS_INIT_COMMANDS? | default '1') != '1' { error make {msg: 'Dots command integration is disabled'} }
    if $nu.os-info.name == 'windows' {
        let engines = (which pwsh powershell | where type == 'external')
        if ($engines | is-empty) { error make {msg: 'Native PowerShell is required for dots link on Windows'} }
        ^($engines.0.path) -NoLogo -NoProfile -File ($env.DOTS | path join 'scripts/dots-link.ps1') ...$args
    } else {
        ^($env.DOTS | path join 'bin/dots') link ...$args
    }
}
