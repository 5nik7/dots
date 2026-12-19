# Installer and shell startup overhaul

**Implemented locally on Termux.** The root installers support streaming and checkout
execution. The installer prepares dependencies and generated files before linking
startup files. All six shells have shared and profile-local entry points. Shell code
generation stays separate from explicit installation. Native desktop acceptance is pending.

## Delivery order

1. Capture the public startup baseline and existing managed link identities.
2. Unify the root installers with bootstrap acquisition and runtime-only repair.
3. Resolve selected dependencies, prepare and verify inactive artifacts, then
   publish prerequisites before dependent links and the installation receipt.
4. Consolidate shell configuration into global and profile-local sources. Keep
   native completion, login, tools and editor contracts. Gate Dots shortcuts.
5. Verify migration in owned roots before the requested Termux shell relink.
   Compare paired readiness samples, synchronize canonical docs and rebuild the Wiki.

## Integration and acceptance

Files owns install and uninstall. Shell integration owns init and rc loading.
Update the existing Files installer wizard and Config browser for dependency
selection and alias controls. No separate menu launcher is needed because Files
already opens the wizard. Root runtime repair is invoked only for a missing
runtime. Keep existing progress, color, spacing, icon and destination controls.
Update README because the first installation commands change. Check both
dispatchers, six completion adapters, help, wizard output at 40/80/120 columns,
plain and machine output, dry runs and interruption recovery.

Test only in owned homes with fake package providers and local Git. Check fresh,
repeat, changed and foreign targets, backups, rollback, uninstall and first input.
Measure cold and warm startup, next command, Tab, directory hooks, tool completion
and reload with comparable tools. Native desktop Linux, WSL and Windows PowerShell
5.1 and 7 require separate acquisition, link, profile, keyboard and recovery runs.

## Implementation review

- Updated the Files wizard, installer help, completion metadata, manual and Config
  controls for `setup.dependencies`. The existing Files menu and popup already
  open the wizard, so their launch actions are unchanged. No separate command
  or menu entry is needed for the root installers or prerequisite repair.
- Added the shared `DOTS_INIT_ALIASES` control to the shell settings consumed by
  Config and startup. Existing prompt, editor, hook and keybinding choices remain
  in the shell files. Config also keeps the requested Files group when two apps
  refer to the same managed file.
- Verified local Git and streamed entry fixtures, fake dependency providers,
  digest and archive checks, installer selection, rollback, receipt migration,
  shell init, profile precedence, private overrides, aliases and first input.
  Tested both curl and wget against a local server. The Termux relink was scoped
  to five shell resources and a second preview showed all five unchanged.
- Pending acceptance includes PowerShell 5.1 and 7 on Windows with both profile
  destinations, desktop Linux and WSL, live manager and release downloads, and
  terminal-specific key combinations with the full optional tool set.

## Termux readiness measurements

Median milliseconds from the previous checkout at `0d62cb1` to the direct links.
The readiness harness ran serially in isolated PTYs with `--layout migration
--with-tools --enable-native-tools --command-latency --reload`, three empty-cache
samples and seven warm samples per side. Both sides had the same minimal Starship
theme and available tools. Startup measures time to the first accepted command.
The other columns measure work after warm startup.

| Shell | Empty cache | Warm | First Tab and cd | Next command | First uv Tab | Reload |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bash | 1969 → 1886 | 862 → 811 | 253 → 287 | 98 → 98 | 300 → 310 | 305 → 288 |
| Zsh | 3435 → 3571 | 464 → 453 | 285 → 286 | 111 → 100 | 212 → 223 | 226 → 242 |
| Fish | 1061 → 1009 | 270 → 272 | 156 → 167 | 78 → 86 | — | 158 → 158 |
| Nushell | 848 → 844 | 837 → 818 | 163 → 167 | 95 → 94 | — | 501 → 496 |
| Xonsh | 1896 → 1862 | 1873 → 1623 | 349 → 348 | 89 → 92 | — | 586 → 524 |

Warm startup improved most for Xonsh and Bash. Fish was essentially flat. Cold
Zsh increased by 136 ms and now includes a cold-only Bash compatibility check.
Bash's first Tab and directory change increased by 34 ms. These small samples
include tool and terminal costs and cannot isolate the cause of each change.
Keep the first interaction and reload in future measurements.

## Follow-up consolidation

Removed forwarding modules, duplicate startup code and unused resources. Moved
Bash and Zsh completion and cache code into `lib/dots/shell/`. Consolidated
PowerShell profile loading, Fish snippet guards, Xonsh environment setup and
Nushell provider discovery. Kept the Nushell environment entry after testing
an older generated launcher against the new checkout. The launcher needs that
entry to expose commands at first input. Retained native host entries, tracked
profile files and private override support.

The static `debug startup` plan now reports the corresponding source paths and
profile candidates. Its existing commands, completion and presentation remain
sufficient. No menu or configuration integration change is needed for the path
correction because it adds no action or user preference.
The public commands, wizard, settings, menu and install destinations remain the
same. No additional README change is needed because the setup workflow is unchanged.

The public snapshot taken before this cleanup contained 370 files and symlinks
under `shells/` and `lib/dots/shell/`. The same scope now contains 345.
The 29 retired paths include three modules moved into the library. The fourth
new path is the shared FZF binding code, which must run after the history hooks.
This count excludes private state, submodules and the profile-local rc files.

### Paired measurements for the cleanup

Both sides used linked entries in owned Termux PTYs with the same tools and
minimal prompt as above. The first pass used three cold and five warm samples
per side. To check two apparent regressions I repeated Bash with one cold and
seven warm samples and Xonsh with six cold and one warm. The table gives
medians in milliseconds across all samples per shell. The baseline already
included the new installer and profile layout.

| Shell | Empty cache | Warm | First Tab and cd | Next command | First uv Tab | Reload |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bash | 1771 → 1803 | 870 → 857 | 263 → 265 | 101 → 102 | 320 → 327 | 301 → 302 |
| Zsh | 3064 → 3026 | 535 → 421 | 265 → 286 | 102 → 104 | 219 → 228 | 224 → 246 |
| Fish | 931 → 914 | 272 → 262 | 151 → 148 | 81 → 78 | — | 205 → 159 |
| Nushell | 1038 → 935 | 741 → 736 | 165 → 170 | 88 → 94 | — | 530 → 467 |
| Xonsh | 1838 → 1795 | 1760 → 1783 | 341 → 355 | 102 → 102 | — | 491 → 385 |

Warm Zsh startup fell by 114 ms. Its first Tab and directory change took 21 ms
longer and reload took 22 ms longer. The largest reload improvements were in
Xonsh, Nushell and Fish. The first pass suggested slower Xonsh cold startup
and slower Bash directory completion. The repeat did not reproduce those
increases. Cold Bash and warm Xonsh ended up 32 and 23 ms slower respectively.
Small differences are hard to distinguish from variation between runs with
external tools and terminal input.

The Nushell reload probe sources the rc directly. A separate PTY check covers
`rl` followed by a user hook registration and verifies the user hook survives.
