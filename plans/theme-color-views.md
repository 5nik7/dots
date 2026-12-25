# Theme color tables, exports and shell formats

**Status — Implemented, 2026-12-25.** [Todo](../docs/todo.md) goal `6d4cd7c61e9f4df5bd51b353c76d6619`. Owner is `dots-theme-maintenance`.

- [x] Resolve the 48 shared colors, custom shared colors and actual native rows independently. Keep duplicate names. Inspect sparse palettes explicitly.
- [x] Replace color formats with the agreed 14 conversions. Preserve application tokens.
- [x] Share color, style and syntax reports. Add table appearance controls to Config.
- [x] Emit ordered JSON records, sourceable raw assignments and updated shell data.
- [x] Update the existing theme launcher, switcher and contextual completion.
- [x] Verify and synchronize documentation, Wiki and delivery.

## Integration and acceptance

Config **add** for theme table glyph, text styles and spacing. Use fieldwise shared,
parent and selected-profile preferences on the next invocation. Swatches retain
exact colors. Formats, filters and exports stay invocation-specific.
Menu **update** for repeatable Colors, Styles and Syntax inspection. Keep direct
scalar, initialization and export commands outside menus. Cycling is read-only,
with publication only after explicit Apply. Keep existing activation boundaries.

Use the [presentation gate](../docs/presentation.md#acceptance-gate) at 40/80/120
columns in private PTYs. Cover Bash on Termux/Linux/WSL, PowerShell 5.1/7 and
Bash/Zsh/Fish/PowerShell/Nushell/Xonsh completion including aliases. Check
Mocha's 74 ordered rows, collisions, sparse inputs, dynamic sources, JSON and
escape bytes, inherited controls, picker cancellation, disabled shortcuts,
cache invalidation, rollback and sequential startup measurements.

Existing setup installs the same theme controllers and generates shell artifacts.
Verify that path without a second installer component. Windows app destinations
do not change. No root README change is needed because setup, first commands
and navigation are unchanged. Preserve unrelated checkout and Wiki work.

## Verification on Termux, 2026-12-25

- The isolated theme suite passed all 36 cases, including publication failure
  and recovery, same-size cache invalidation, old shell snapshots, reserved
  names, disabled color variables and real Neovim reloads. The fixed flavor
  tests check 4 × 26 × 14 values in place of the retired compatibility digest.
- The file-color suite passed 13 cases. Its Windows-only controller case remains
  pending. Private PTYs exercised Mocha and Latte at 40, 80 and 120 columns,
  color and icon overrides, `NO_COLOR`, Unicode wrapping and plain output.
  Source edits showed up in tables before refresh while existing style queries
  retained their published values.
- The installer fixture exercised fresh installation, repeat installation,
  upgrade after changing the selection and restoration under both 022 and 077
  umasks. Separate checks covered native Vivid and Fast Syntax Highlighting,
  legacy fallback, Zsh/FZF environment preservation and prompt refresh.
- All six color-view cases passed, including source and custom order, reference
  vectors, PowerShell assignments, invalid option combinations and Config
  inheritance, validation and reset. Bash, Zsh, Fish, PowerShell, Nushell
  and Xonsh shell checks ran with isolated state. Pywal cache and native
  controller parity, template triples and published snapshot checks passed.
- All 17 shortcut cases and 18 picker cases passed across the suite runs and
  targeted reruns. Real Zsh Tab completed Mocha and Rose Pine Dawn. FZF
  cycled all three views with Alt-C and retained the candidate. The launcher
  passes `styles` and `syntax` as arguments to `theme colors`. Review,
  cancellation, Back and explicit Apply passed in isolated fixtures.
- `dots commands --check` validated 351 external commands. The catalog
  audit passed all 1,266 contexts across 355 routes. One separate case in
  `test_completion_catalog.py` failed on Fish 4.10.0. Its `whch` debug
  function and alias metadata report `n/a`, so the existing adapter omits
  those candidates. The same failure reproduced with the original adapters.
  Theme completion checks passed. No debug command changes were made.
- Bash and Zsh syntax, focused ShellCheck, relative Markdown links, local Wiki
  preview, rebuild and check, and whitespace checks in both checkouts passed.
- Outstanding native acceptance covers Linux and WSL Bash with their own
  state, and Windows PowerShell 5.1 and 7 with Windows paths, publication,
  file-style editing, completion and interactive switcher review. Termux runs
  of the shared Python controller cannot establish those host results.

### Startup measurements

`python3 -B tools/bench_themes.py --samples 3` used isolated homes. For
Catppuccin, the first call, warm median and published median changed from
3.067 / 1.756 / 0.607 s to 1.947 / 1.612 / 0.742 s. TokyoNight changed from
2.637 / 1.212 / 0.669 s to 1.736 / 1.609 / 0.937 s. Unchanged prompt calls
averaged 0.243 ms before and 0.315 ms after.

Because the separate runs disagreed on warm performance, a follow-up alternated
the previous and updated theme engines in two disposable copies on the same
host. After a first call, the five paired samples gave these medians.

| Path | Previous | Updated |
| --- | ---: | ---: |
| Catppuccin cached initialization | 2.242 s | 1.777 s |
| Published Mocha | 0.872 s | 0.829 s |
| TokyoNight cached initialization | 1.577 s | 1.525 s |
| Published Night | 0.821 s | 0.720 s |
| Unchanged Zsh prompt, 2,000 calls per sample | 0.328 ms | 0.279 ms |

The warm slowdown did not recur in the paired measurements. Conversion runs
in batches at generation time. Published startup reads existing artifacts,
and the unchanged prompt still checks the generation marker. These measurements
cover the isolated theme paths on this host and vary with device load.

## Previous delivery (superseded presentation)

**Status: Implemented, 2026-10-16.**

Use one structured renderer for full palette/style overviews, native previews,
style details and parsed LS_COLORS. Full human `theme show` includes resolved named
colors, terminal aliases, file types, MIME rules and configured extension rules.
Family views remain native-only. Existing scalar, JSON, export and redirected
`show` interfaces remain unchanged. Configured and published sources are labeled.

Follow the [presentation acceptance gate](../docs/presentation.md#acceptance-gate):
readable plain fallbacks, explicit theme foreground/background, exact swatches,
40/80/120-column layouts, safe display of parsed attributes, empty sections and
invalid-entry reporting. Preserve authored help logos. Do not generate Vivid
rules solely to display a configured overview or publish a live theme during testing.

- [x] Shared renderer and command integration.
- [x] Updated command and user documentation.
- [x] Isolated focused tests, representative layout review, documentation links
      and whitespace checks. Run suites sequentially on Termux.

Verification: all 8 file-color tests, 12 theme-command tests, 24 Bash dispatcher
tests and 8 selected existing theme regressions passed. The file-color suite
covers native Termux PTYs at all three widths with dark/light palettes, inert
LS_COLORS display, Unicode wrapping, native-only previews, and forced-color data
boundaries. Representative plain/colored table layouts were also reviewed in
owned fixtures. Bash syntax and ShellCheck passed (SC1091 dynamic-source lookup
notices excluded); relative Markdown links and `git diff --check` passed.
Other native platforms were not exercised. No live theme was published.
