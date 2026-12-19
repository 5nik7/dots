# Compatibility entry for pre-existing standalone startup snippets.
const linked_config = (path self | path expand --strict | path dirname | path join 'config.nu')
source $linked_config
