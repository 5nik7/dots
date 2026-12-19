# Nu's shipped prompt is a closure too. Recognize its native source so a
# profile-defined left or right prompt always keeps ownership.
def _dots-default-prompts [] {
    let defaults = (config env --default)
    [$env.PROMPT_COMMAND? $env.PROMPT_COMMAND_RIGHT?] | all {|prompt|
        if $prompt == null { true } else if ($prompt | describe) == closure {
            try { $defaults | str contains (view source $prompt) } catch { false }
        } else { false }
    }
}

# Keep existing FZF and user bindings when another native tool supplies the same chord.
def --env _dots-keep-keybindings [prior: list] {
    let added = ($env.config.keybindings | where {|binding|
        $prior | all {|old|
            let different_modifier = (($old.modifier | str lowercase) != ($binding.modifier | str lowercase))
            let different_key = (($old.keycode | str lowercase) != ($binding.keycode | str lowercase))
            $different_modifier or $different_key or ([$old.mode] | flatten | all {|mode| $mode not-in ([$binding.mode] | flatten)})
        }
    })
    $env.config.keybindings = ($prior ++ $added)
}

# direnv's Nu interface is its JSON export on PWD changes.
def --env _dots-direnv-update [] {
    let update = (^direnv export json | complete)
    if $update.stderr != '' { print --stderr --no-newline $update.stderr }
    if $update.exit_code != 0 or ($update.stdout | str trim | is-empty) { return }
    let changes = ($update.stdout | from json)
    for pair in ($changes | transpose name value) {
        if $pair.value == null {
            hide-env --ignore-errors $pair.name
        } else if ($pair.name | str lowercase) == 'path' {
            $env.PATH = ($pair.value | split row (char esep))
        } else {
            load-env {($pair.name): $pair.value}
        }
    }
}

def --env _dots-direnv-init [] {
    $env.config.hooks.env_change.PWD = (($env.config.hooks.env_change.PWD? | default []) | append {|before, after| _dots-direnv-update })
    _dots-direnv-update
}

# The early profile may select native tools. Generate only installed selections,
# after local configuration has established PATH, and keep session code in memory.
def _dots-tool-plan [] {
    let request = ($env.dots_shell_tools? | default [all])
    if ($request | is-empty) { return }
    let selected = if ($request | describe) == string { $request | split words } else { $request }
    let done = if $env._DOTS_NU_TOOLS?.pid? == $nu.pid { $env._DOTS_NU_TOOLS.loaded } else { [] }
    let names = [zoxide mise atuin tv starship direnv] | where {|tool|
        let wanted = ($tool not-in $done and ($tool in $selected or 'all' in $selected))
        if $tool == 'zoxide' and (which z zi | is-not-empty) { return false }
        $wanted and ($tool != 'starship' or (_dots-default-prompts)) and (which --all $tool | where type == external | is-not-empty)
    }
    if ($names | is-empty) { return }
    let result = (_dots-python -BS ($env.DOTS | path join lib/dots/shell/nu_tools.py) ...$names)
    if $result.exit_code != 0 { return }
    let data = ($result.stdout | from json)
    {hooks: $data.hooks, loaded: ($done ++ $data.loaded)}
}

def --env _dots-prune-path [] {
    let windows = $nu.os-info.name == 'windows'
    mut seen = []
    mut kept = []
    for entry in $env.PATH {
        if $entry == '' { continue }
        let spelling = if $windows { $entry | str replace --all '\' '/' | str lowercase } else { $entry }
        let key = if $windows and $spelling =~ '^[a-z]:/+$' {
            ($spelling | str substring 0..<2) + '/'
        } else {
            $spelling | str replace --regex '(?s)(.)/+\z' '$1'
        }
        if $key in $seen { continue }
        # Expand only for the directory check. Keep the original relative or symlink spelling.
        let directory = (try { ($env.PWD | path join $entry | path expand --strict | path type) == 'dir' } catch { false })
        if $directory {
            $seen = ($seen | append $key)
            $kept = ($kept | append $entry)
        }
    }
    if ($kept | length) != ($env.PATH | length) {
        $env.PATH = $kept
    }
}

# Both linked and installed personal startup call this after the last local.nu.
def --env _dots-prepare-tools [] {
    let plan = (_dots-tool-plan)
    if ($plan.hooks? | is-empty) {
        _dots-prune-path
        return
    }
    # The tool hooks can change PATH on the first prompt. Their existing
    # one-shot cleanup also removes this final hook before the second prompt.
    let finish = "# dots optional integration\n_dots-prune-path"
    $env.config.hooks.pre_prompt = ($plan.hooks ++ $env.config.hooks.pre_prompt ++ [$finish])
    $env._DOTS_NU_TOOLS = {pid: $nu.pid, loaded: $plan.loaded}
}
