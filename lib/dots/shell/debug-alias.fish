# The alias factory sources a generated wrapper on stdin. Confirm its active
# body as well as its description before calling it an alias.
function _dots_fish_alias_declaration --argument-names name
    builtin set -e argv[1]
    builtin test "$argv[1]" = '-'; and builtin test "$argv[2]" = not-autoloaded; or return 1
    builtin set -l escaped (builtin string escape --style=regex -- "$name")
    builtin set -l description (builtin string join \n -- $argv[5..] | builtin string collect)
    builtin set -l expansion
    builtin string match -qr -- '^alias '$escaped'[= ](?<expansion>(?s:.*))\z' "$description"; or return 1
    builtin set -l definition (builtin functions --no-details -- "$name")
    builtin set -l body (builtin string join \n -- $definition[2..-2] | builtin string collect)
    builtin contains -- "$body" "    $expansion \$argv" "    command $expansion \$argv" "    builtin $expansion \$argv"; or return 1
    builtin printf 'alias %s %s\n' (builtin string escape -- "$name") (builtin string escape -- "$expansion")
end
