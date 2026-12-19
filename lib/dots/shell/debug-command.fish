# Fish can execute an autoload file merely to answer "functions --query".
# Check its on-disk candidates before asking for a session declaration.
function _dots_fish_function_file --argument-names name
    builtin string match -q '*/*' -- "$name"; and return 1
    for directory in $fish_function_path
        if builtin test -e "$directory/$name.fish"
            builtin printf '%s\n' "$directory/$name.fish"
            return 0
        end
    end
    return 1
end

function _dots_fish_autoload_source --argument-names name
    # An autoload file may have other top-level commands. Only display a
    # standalone declaration whose contents parse as one whole function.
    builtin set -l lines
    while builtin read -l line
        builtin set -a lines "$line"
    end
    while builtin test (builtin count $lines) -gt 0; and builtin string match -rq '^\s*(#.*)?$' -- "$lines[1]"
        builtin set -e lines[1]
    end
    while builtin test (builtin count $lines) -gt 0; and builtin string match -rq '^\s*(#.*)?$' -- "$lines[-1]"
        builtin set -e lines[-1]
    end
    builtin test (builtin count $lines) -ge 2; or return 1
    builtin set -l escaped (builtin string escape --style=regex -- "$name")
    builtin string match -rq '^\s*function\s+'$escaped'(\s+[^;|&()\x5c]*)?\s*$' -- "$lines[1]"; or return 1
    builtin string match -rq '^\s*end\s*(#.*)?$' -- "$lines[-1]"; or return 1
    builtin set -l body (builtin string join \n -- $lines[2..-2] | builtin string collect)
    if builtin test -n "$body"
        builtin commandline --is-valid --input "$body"; or return 1
    end
    builtin set -l declaration (builtin string join \n -- $lines | builtin string collect)
    builtin commandline --is-valid --input "$declaration"; or return 1
    builtin printf '%s\n' "$declaration"
end

function _dots_fish_debug_command
    builtin set -l original $argv
    while builtin string match -rq '^--(color|icons)=' -- "$argv[1]"
        builtin set -e argv[1]
    end
    if builtin test "$argv[1]" != debug; or builtin test "$argv[2]" != command; or not builtin contains -- "$argv[3]" -a --all -s --source -e --edit
        command dots $original
        return $status
    end
    builtin set -l mode "$argv[3]"
    builtin set -e argv[1..3]
    if builtin test "$argv[1]" = --
        builtin set -e argv[1]
    else if builtin string match -q -- '-*' "$argv[1]"
        command dots $original
        return $status
    end
    if builtin test (builtin count $argv) -ne 1; or builtin test -z "$argv[1]"; or builtin string match -q '*/*' -- "$argv[1]"
        command dots $original
        return $status
    end

    builtin set -l name "$argv[1]"
    builtin set -lx DOTS_DEBUG_ALIAS_NAME ''
    builtin set -lx DOTS_DEBUG_ALIAS_SHELL fish
    builtin set -lx DOTS_DEBUG_ALIAS_FILE ''
    builtin set -lx DOTS_DEBUG_ALIAS_LINE ''
    builtin set -lx DOTS_DEBUG_ALIAS_STDIN ''
    builtin set -lx DOTS_DEBUG_FUNCTION_NAME ''
    builtin set -lx DOTS_DEBUG_FUNCTION_SHELL fish
    builtin set -lx DOTS_DEBUG_FUNCTION_LINE ''
    builtin set -lx DOTS_DEBUG_FUNCTION_STDIN ''
    builtin set -lx DOTS_DEBUG_FUNCTION_AUTOLOAD ''
    builtin set -lx DOTS_DEBUG_FUNCTION_FILE (_dots_fish_function_file "$name" | builtin string collect)
    if builtin test -n "$DOTS_DEBUG_FUNCTION_FILE"; or builtin status list-files "functions/$name.fish" >/dev/null 2>&1
        builtin set DOTS_DEBUG_FUNCTION_NAME "$name"
        builtin set DOTS_DEBUG_FUNCTION_AUTOLOAD candidate
        builtin test -n "$DOTS_DEBUG_FUNCTION_FILE"; or builtin set DOTS_DEBUG_FUNCTION_AUTOLOAD embedded
        if builtin contains -- "$mode" -s --source
            builtin set -l declaration
            if builtin test "$DOTS_DEBUG_FUNCTION_AUTOLOAD" = embedded
                builtin set declaration (builtin status get-file "functions/$name.fish" | _dots_fish_autoload_source "$name" | builtin string collect)
            else if builtin test -f "$DOTS_DEBUG_FUNCTION_FILE"; and builtin test -r "$DOTS_DEBUG_FUNCTION_FILE"
                builtin set declaration (_dots_fish_autoload_source "$name" < "$DOTS_DEBUG_FUNCTION_FILE" | builtin string collect)
            end
            if builtin test -n "$declaration"
                builtin set DOTS_DEBUG_FUNCTION_STDIN 1
                builtin printf '%s\n' "$declaration" | command dots $original
                return $pipestatus[-1]
            end
        end
    else if builtin functions --query -- "$name"
        builtin set -l metadata (builtin functions --details --verbose -- "$name")
        # Fish's alias factory stores the original name and expansion in the
        # wrapper description. Its generated function location is not the call site.
        builtin set -l declaration
        if builtin test "$metadata[1]" = '-'
            builtin source "$DOTS/lib/dots/shell/debug-alias.fish"
            builtin set declaration (_dots_fish_alias_declaration "$name" $metadata | builtin string collect)
        end
        if builtin test -n "$declaration"
            builtin set DOTS_DEBUG_ALIAS_NAME "$name"
            if builtin contains -- "$mode" -s --source
                builtin set DOTS_DEBUG_ALIAS_STDIN 1
                builtin printf '%s\n' "$declaration" | command dots $original
                return $pipestatus[-1]
            end
            command dots $original
            return $status
        end
        builtin set DOTS_DEBUG_FUNCTION_NAME "$name"
        if builtin test "$metadata[1]" != stdin; and builtin test "$metadata[1]" != '-'; and builtin test -f "$metadata[1]"
            builtin set DOTS_DEBUG_FUNCTION_FILE "$metadata[1]"
            builtin set DOTS_DEBUG_FUNCTION_LINE "$metadata[3]"
        end
        if builtin contains -- "$mode" -s --source
            builtin set DOTS_DEBUG_FUNCTION_STDIN 1
            builtin functions --no-details -- "$name" | command dots $original
            return $pipestatus[-1]
        end
    end
    command dots $original
end

if not _dots_fish_function_file dots >/dev/null; and not builtin functions --query dots
    function dots
        switch "$argv[1]"
            case debug '--color=*' '--icons=*'
                _dots_fish_debug_command $argv
            case '*'
                command dots $argv
        end
    end
end

# This adapter can also be sourced independently of the complete Dots init.
test "$_dots_option_DOTS_INIT_ALIASES" != 0; or return 0
# Fish reserves path for its own path manipulation builtin.
if not functions -q pth
    function pth
        set -l route "$DOTS/bin/dots-debug-path"
        set -l dispatcher (command -s dots)
        if test -x "$route"; and test -r "$route"; and test -f "$route"; and test -n "$dispatcher"; and test "$dispatcher" -ef "$DOTS/bin/dots"; and command -q python3
            while read -l line
                if string match -q '# dots:option=--short|-s|flag|*' -- "$line"
                    dots debug path -s $argv
                    return $status
                end
                string match -q '#*' -- "$line"; or break
            end < "$route"
        end
        printf '%s\n' $PATH
    end
    set -ga _dots_shortcuts pth
end
if not functions -q whch
    function whch
        if builtin contains -- "$argv[1]" -a --all -s --source -e --edit -h --help
            _dots_fish_debug_command debug command $argv
        else
            _dots_fish_debug_command debug command --all $argv
        end
    end
    set -ga _dots_shortcuts whch
end
