const dots_tools = (path self | path expand --strict | path dirname | path dirname | path dirname | path join 'lib/dots/shell/tools.nu')
source $dots_tools
source catppuccin_mocha.nu

$env.config.table = {
  mode: thin
}

def --env y [...args] {
    let tmp = (mktemp -t "yazi-cwd.XXXXXX")
    yazi ...$args --cwd-file $tmp
    let cwd = (open --raw $tmp)
    if $cwd != "" and $cwd != $env.PWD {
        cd $cwd
      }
    rm -fp $tmp
}

alias d = y

alias q = exit
alias c = clear

def --wrapped l [...args] {
    if (which eza | is-empty) { ls ...$args; return }
    ^eza -l --group-directories-first --git-repos --git --icons --time-style relative --no-permissions --no-filesize --no-time --no-user --hyperlink --follow-symlinks --no-quotes ...$args
}

def --wrapped la [...args] {
    if (which eza | is-empty) { ls -a ...$args; return }
    l -a ...$args
}

alias g = git
alias gs = git status

if not (which fzf | is-empty) { source autoload/_fzf_integration.nu }
