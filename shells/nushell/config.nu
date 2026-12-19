# Run the selected profile files and personal commands before the first prompt.
const dots_environment = (path self | path expand --strict | path dirname | path join environment.nu)
source $dots_environment

if $nu.is-interactive {
    $env.config.show_banner = false
    let sources = ($env._DOTS_NU_SOURCES | each {|file| 'source ' + ($file | to json --raw) } | str join '; ')
    hide-env _DOTS_NU_SOURCES
    $env._DOTS_NU_STARTUP = (date now | into int)
    let hook = ('$env.config.hooks.env_change = ($env.config.hooks.env_change | reject -o _DOTS_NU_STARTUP); hide-env _DOTS_NU_STARTUP; ' + $sources + '; _dots-prepare-tools')
    $env.config.hooks.env_change._DOTS_NU_STARTUP = [$hook]
}
