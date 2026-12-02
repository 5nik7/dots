# Only explicit command inspection reads a declaration from this Nu session.
def --wrapped _dots-debug-native [...args: string] {
    if $nu.os-info.name == 'windows' {
        ^($env._DOTS_PYTHON) -B ($env.DOTS | path join 'lib/dots/cli.py') ...$args
    } else {
        ^dots ...$args
    }
}

@complete external
def --wrapped dots [...args: string] {
    let route = ($args | skip until {|arg| $arg !~ '^--(color|icons)=' })
    let name = if ($route | first 2) == [debug command] and ($route | get -o 2) in [-a --all -s --source -e --edit] {
        match ($route | skip 3) {
            [$name] if ($name !~ '^-') => $name
            ['--', $name] => $name
            _ => null
        }
    }
    let binding = if $name != null {
        which --all $name | where {|row| $row.type in [alias custom] } | get -o 0
    }
    if $binding == null {
        if $nu.os-info.name == 'windows' and ($route | get -o 0) != 'debug' {
            let shell = (which --all pwsh powershell | where type == external | first)
            ^($shell.path) -NoProfile -File ($env.DOTS | path join 'bin/dots.ps1') ...$args
        } else {
            _dots-debug-native ...$args
        }
    } else {
        # A prompt definition can have the synthetic filename "source".
        let file = if ($binding.path | str starts-with '/') or $binding.path =~ '^(?:[a-zA-Z]:[\\/]|\\\\)' { $binding.path } else { '' }
        if $binding.type == alias {
            with-env {DOTS_DEBUG_ALIAS_NAME: $name, DOTS_DEBUG_ALIAS_SHELL: nu, DOTS_DEBUG_ALIAS_FILE: $file,
                      DOTS_DEBUG_ALIAS_LINE: '', DOTS_DEBUG_ALIAS_STDIN: '', DOTS_DEBUG_FUNCTION_NAME: ''} {
                if $route.2 in [-s --source] {
                    let spelling = if $name =~ '^[A-Za-z_][A-Za-z0-9_.-]*$' { $name } else { $name | to nuon --raw }
                    with-env {DOTS_DEBUG_ALIAS_STDIN: '1'} {
                        $'alias ($spelling) = ($binding.definition)(char nl)' | _dots-debug-native ...$args
                    }
                } else {
                    _dots-debug-native ...$args
                }
            }
        } else {
            with-env {DOTS_DEBUG_ALIAS_NAME: '', DOTS_DEBUG_FUNCTION_NAME: $name, DOTS_DEBUG_FUNCTION_FILE: $file, DOTS_DEBUG_FUNCTION_SHELL: nu} {
                if $route.2 in [-s --source] {
                    let definition = (view source $name)
                    with-env {DOTS_DEBUG_FUNCTION_STDIN: '1'} {
                        ($definition | str trim --right --char (char nl)) + (char nl) | _dots-debug-native ...$args
                    }
                } else {
                    _dots-debug-native ...$args
                }
            }
        }
    }
}

@complete external
def --wrapped whch [...args: string] {
    if ($args | get -o 0) in [-a --all -s --source -e --edit -h --help] {
        dots debug command ...$args
    } else {
        dots debug command --all ...$args
    }
}

@complete external
def --wrapped pth [...args: string] {
    let route = ($env.DOTS | path join 'bin/dots-debug-path')
    let runnable = if $nu.os-info.name == 'windows' {
        ($env.DOTS | path join 'bin/dots.ps1' | path exists) and ($env._DOTS_PYTHON? | default '' | path exists)
    } else {
        let cli = (which --all dots | where type == external | get -o 0.path)
        $cli != null and ($cli | path expand) == ($env.DOTS | path join 'bin/dots' | path expand) and (
            which --all python3 | where type == external | is-not-empty) and (which --all $route | is-not-empty)
    }
    let short = $runnable and (try {
        open --raw $route | lines | first 128 | take while {|line| $line == '' or ($line | str starts-with '#') } | any {|line|
            $line | str starts-with '# dots:option=--short|-s|flag|'
        }
    } catch { false })
    if $short {
        dots debug path --short ...$args
    } else {
        $env.PATH | str join (char nl)
    }
}
