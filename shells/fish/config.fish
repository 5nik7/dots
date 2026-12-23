# Resolve the file itself before taking its parent directory.
set -l _dots_fish_file (path resolve -- (status filename))
if test (count $_dots_fish_file) -ne 1; or not test -r "$_dots_fish_file"
    printf 'dots: cannot resolve Fish startup file\n' >&2
    return 1
end
set -l _dots_fish_directory (path dirname -- "$_dots_fish_file")
if not test -r "$_dots_fish_directory/../../bin/dots"
    printf 'dots: Fish startup requires the Dots checkout layout\n' >&2
    return 1
end
set -gx DOTS (path resolve -- "$_dots_fish_directory/../..")
source "$DOTS/lib/dots/shell/init.fish" --personal; or return
status is-interactive; or return 0

# Cursor styles
set -gx fish_vi_force_cursor 1
set -gx fish_cursor_default block
set -gx fish_cursor_insert line blink
set -gx fish_cursor_visual block
set -gx fish_cursor_replace_one underscore

# Desktop system paths follow the prepared checkout/profile/tool directories.
if contains -- "$DOTS_PLATFORM" linux wsl
    fish_add_path --append --path /bin /usr/local/sbin /var/lib/flatpak/exports/bin
end
set -q SUDO_EDITOR; or set -gx SUDO_EDITOR $EDITOR
set fish_emoji_width 2

function d
    set -l tmp (mktemp -t "yazi-cwd.XXXXXX"); or return
    yazi $argv --cwd-file="$tmp"
    if read -lz cwd <"$tmp"; and [ -n "$cwd" ]; and [ "$cwd" != "$PWD" ]
        builtin cd -- "$cwd"
    end
    rm -f -- "$tmp"
end

function y --wraps d
    d $argv
end

abbr mv "mv -iv"
abbr cp "cp -riv"
abbr mkdir "mkdir -vp"
if command -q eza
    alias ls 'eza --color=always --icons --group-directories-first'
    alias la 'ls --all'
    alias ll 'ls --all --long'
else
    alias la 'ls -A'
    alias ll 'ls -al'
end
abbr l ll
abbr g git
abbr gs 'git status'
abbr .. 'cd ..'
abbr ... 'cd ../..'
if command -q nvim
    abbr vim nvim
    abbr vi nvim
    abbr v nvim
else if command -q vim
    abbr v vim
end
abbr sv sudoedit
abbr vudo sudoedit

# Parent profiles run first. Legacy private overrides run last.
for name in fish/local.fish local.fish
    for directory in $_dots_profile_shell_dirs
        test ! -r "$directory/$name"; or source "$directory/$name"
    end
end

# Set dots_shell_tools to a list (or an empty list) to override the defaults.
source "$DOTS/lib/dots/shell/tools.fish" --personal
if test "$DOTS_PLATFORM" = termux; and test -z "$TMUX"; and test -n "$TERMUX_APP__PID"
    source "$DOTS/lib/dots/shell/termux-title.fish"
end
