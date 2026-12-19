@complete external
export def --wrapped whch [...args: string] {
    if $env.dots_options.DOTS_INIT_ALIASES == '0' { error make {msg: 'Dots shortcuts are disabled'} }
    if ($args | get -o 0) in [-a --all -s --source -e --edit -h --help] {
        dots debug command ...$args
    } else {
        dots debug command --all ...$args
    }
}

@complete external
export def --wrapped pth [...args: string] {
    if $env.dots_options.DOTS_INIT_ALIASES == '0' { error make {msg: 'Dots shortcuts are disabled'} }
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

alias .d = cd $env.DOTS
alias .df = cd $env.DOTFILES
alias .db = cd $env.DOTBIN
alias .ds = cd $env.SHELLS
alias .dsc = cd $env.DOTSCRIPTS
alias .dsz = cd $env.ZSH
alias .dsb = cd ($env.SHELLS | path join bash)
alias .dsp = cd $env.PWSH
alias .dt = cd $env.DOTHEMES
def --env rl [] {
    # Defer parsing the entire config until a reload was actually requested.
    let reload = 'source ' + ($env.DOTS | path join shells/nushell/config.nu | to json --raw)
    # A user hook can be added after rl. Remove only the scheduled reload.
    let once = '# dots reload
$env.config.hooks.pre_prompt = ($env.config.hooks.pre_prompt | where {|hook|
    ($hook | describe) != string or not ($hook | str starts-with "# dots reload")
})
'
    $env.config.hooks.pre_prompt = ($env.config.hooks.pre_prompt | append ($once + $reload))
}
alias rlp = rl
