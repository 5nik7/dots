# Fish supplies OSC framing, so return just the changed title from fish_title.
status is-interactive; and isatty stdin; and isatty stdout; or return 0
test "$DOTS_PLATFORM" = termux; and test -n "$TERMUX_VERSION"; and test -n "$TERM"; and test "$TERM" != dumb; or return 0
string match -qr '^[1-9][0-9]*$' -- "$TERMUX_APP__PID"; or return 0
test -z "$TMUX$SSH_CONNECTION$SSH_CLIENT$SSH_TTY"; and test -r "$DOTS/lib/dots/termux_title.py"; or return 0
# Keep user overrides, including functions supplied by personal profile hooks.
set -l owner (functions --details fish_title)
contains -- "$owner" embedded:functions/fish_title.fish "$__fish_data_dir/functions/fish_title.fish" (status filename); or return 0
set -e _dots_title_dir _dots_title_restore

function fish_title
    test -z "$TMUX$SSH_CONNECTION$SSH_CLIENT$SSH_TTY"; or return 0
    set -l key prompt
    if set -q argv[1]
        set -l first (string match -r '^\S+' -- "$argv[1]")
        set key (string replace -r '^.*/' '' -- "$first")
        test "$key" != prompt; or return 0
    else if test "$_dots_title_dir" != "$PWD"
        set -g _dots_title_dir "$PWD"
        set -g _dots_title_keys
        set -g _dots_titles
        set -l rows (command python3 -B -S "$DOTS/lib/dots/termux_title.py" --shell fish 2>/dev/null); or return 0
        for row in $rows
            set -l pair (string split -m1 \t -- "$row")
            test (count $pair) -eq 2; and test -n "$pair[2]"; or continue
            string match -rq '^[a-z][a-z0-9-]*$' -- "$pair[1]"; or continue
            string match -rq '[[:cntrl:]]' -- "$pair[2]"; and continue
            set -ga _dots_title_keys "$pair[1]"
            set -ga _dots_titles "$pair[2]"
        end
    else
        set -q _dots_title_restore; or return 0
    end
    set -l index (contains -i -- "$key" $_dots_title_keys); or return 0
    if set -q argv[1]
        set -g _dots_title_restore 1
    else
        set -e _dots_title_restore
    end
    printf '%s' "$_dots_titles[$index]"
end
