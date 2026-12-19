# Run native generators once in the interactive shell. A profile may already
# have installed a tool, a prompt, or its own key bindings.
set -l tool mode key
set -l personal 0
if test "$argv[1]" = --personal
    set personal 1
    set argv all
    set -q dots_shell_tools; and set argv $dots_shell_tools
end
if contains -- all $argv
    set argv zoxide direnv mise atuin tv starship
end
for tool in $argv
    contains -- $tool $_dots_fish_tools; and continue
    command -sq -- $tool; or continue
    set -l arguments init fish
    set -l prior
    switch $tool
        case zoxide
            functions -q __zoxide_hook; and continue
            if contains -- --no-cmd $argv; or functions -q z; or functions -q zi; or command -q z; or command -q zi
                set -a arguments --no-cmd
            end
        case direnv
            functions -q __direnv_export_eval; and continue
            set arguments hook fish
        case mise
            functions -q __mise_env_eval; and continue
            set arguments activate fish
        case atuin
            functions -q _atuin_preexec; and continue
            set -a arguments --disable-up-arrow --disable-ctrl-r
        case tv
            functions -q tv_smart_autocomplete; and continue
            for mode in default insert
                for key in ctrl-r ctrl-t
                    set -a prior (bind --user --mode $mode $key 2>/dev/null)
                end
            end
        case starship
            functions -q __starship_set_job_count; and continue
            set -l prompt_file (functions --details fish_prompt)
            if not string match -q 'embedded:*' -- "$prompt_file"; and test "$prompt_file" != "$__fish_data_dir/functions/fish_prompt.fish"
                continue
            end
            # A profile can customize just the right prompt.
            if functions -q fish_right_prompt
                set -l right_file (functions --details fish_right_prompt)
                if not string match -q 'embedded:*' -- "$right_file"; and test "$right_file" != "$__fish_data_dir/functions/fish_right_prompt.fish"
                    continue
                end
            end
            set -a arguments --print-full-init
        case '*'
            continue
    end
    # Only evaluate complete output from a successful generator. Some failed
    # tools still emit partial, executable shell code.
    set -l generated (command $tool $arguments | string collect)
    test $pipestatus[1] -eq 0; and test -n "$generated"; or continue
    eval "$generated"
    set -l result $status
    for binding in $prior
        eval $binding
    end
    test $result -ne 0; or set -ga _dots_fish_tools $tool
end

if test $personal = 1
    # Check the final personal PATH without resolving symlink or relative spellings.
    set -l _dots_path_entries
    set -l _dots_path_keys
    set -l entry
    for entry in $PATH
        test -n "$entry"; and test -d "$entry"; or continue
        set -l key "$entry"
        if string match -q '*/' -- "$entry"
            # The named capture strips trailing slashes and keeps the root slash.
            string match -qr '(?s)^(?<key>.*?[^/]|/)/*\z' -- "$entry"
        end
        contains -- "$key" $_dots_path_keys; and continue
        set -a _dots_path_keys "$key"
        set -a _dots_path_entries "$entry"
    end
    if test (count $_dots_path_entries) -ne (count $PATH)
        set -gx PATH $_dots_path_entries
    end
    return 0
end
