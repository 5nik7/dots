# Skip re-registering a stable set on reload, including personal replacements.
set -l selection "$DOTS/$_dots_option_DOTS_INIT_ALIASES/$_dots_option_DOTS_INIT_COMMANDS"
status is-interactive; and set selection "$selection/interactive"
test "$_dots_shortcut_selection" != "$selection"; or return 0
set -g _dots_shortcut_selection "$selection"

# Remove only functions declared here. Never replace user or plugin functions.
for name in $_dots_shortcuts
    if contains -- (functions --details -- $name) "$DOTS/lib/dots/shell/aliases.fish" "$DOTS/lib/dots/shell/debug-command.fish"
        functions -e -- $name
    end
end
set -g _dots_shortcuts
test $_dots_option_DOTS_INIT_ALIASES = 1; or return 0
if test $_dots_option_DOTS_INIT_COMMANDS = 1; and not functions -q .ln
    function .ln
        command "$DOTS/bin/dots" link $argv
    end
    set -ga _dots_shortcuts .ln
end
status is-interactive; or return 0

for name in rl rlp
    functions -q $name; and continue
    function $name
        source "$DOTS/shells/fish/config.fish"
    end
    set -ga _dots_shortcuts $name
end

function _dots_jump --argument-names name directory
    test -n "$directory"; and not functions -q $name; or return
    function $name --inherit-variable directory
        builtin cd -- "$directory"
    end
    set -ga _dots_shortcuts $name
end
_dots_jump .d "$DOTS"
_dots_jump .df "$DOTFILES"
_dots_jump .db "$DOTBIN"
_dots_jump .ds "$SHELLS"
_dots_jump .dsc "$DOTSCRIPTS"
_dots_jump .dsz "$ZSH"
_dots_jump .dsb "$SHELLS/bash"
_dots_jump .dsp "$PWSH"
_dots_jump .dt "$DOTHEMES"
if test "$DOTS_PLATFORM" = termux; and test -n "$DOTSTERMUX"
    _dots_jump .a "$DOTSTERMUX"
    _dots_jump .ac "$DOTSTERMUXCONFIG"
    _dots_jump .ab "$DOTSTERMUXBIN"
    _dots_jump .as "$DOTSTERMUXSHELLS"
    _dots_jump .asz "$DOTSTERMUXSHELLS/zsh"
    _dots_jump .v "$DOTSTERMUXCONFIG/nvim"
end
functions -e _dots_jump
