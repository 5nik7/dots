# Git output modes and shared progress

## Counted commands and a combined preview

**Implemented and verified on Termux.** The Bash and Zsh bar helpers accept a
measured value and optional total before `--exec`. On a terminal the helper
shows the fixed measurement once before starting the command and preserves
its literal arguments, streams and exit status. Uncounted shell bars sweep
a band across the track. `progbar list` and `progbar --list` render 40%
samples across the available width. Debug maintenance owns
[`dots debug progress`](../docs/debug.md#preview-spinner-and-bar-presets),
which runs both galleries in order.

- **Update the menu** with a combined terminal preview in Debug → Output
  demos, also discoverable from Debug help. Keep live shell jobs out of
  the launcher because their arguments belong to the caller.
- **No configuration integration change needed.** Use the existing presets,
  color roles, icon policy and terminal width. The preview fraction is sample
  data. No separate palette, placement or activation is needed.
- Verify real arguments, invalid counts, disabled and redirected output,
  40/80/120 columns, Bash and Zsh completion, FZF-tab, and all six Debug
  completion providers. Check the shared Python and PowerShell routes,
  static and JSON output, animation and Ctrl-C. Native Linux, WSL and
  Windows PowerShell 5.1/7 visual checks remain separate.
- Update canonical guides and local Wiki. Existing checkout delivery covers
  these paths, so setup, Windows destinations and README navigation stay intact.

The requested `progress_bar -s 1 -m Downloading 350 500 --exec sleep 10`
showed a 70% Nerd Font bar while the child ran in both shells. The 47
helper cases, 17 demo cases, shared row and tmux checks, menu action,
completion catalog for Debug and real Readline and Zsh FZF-tab checks passed.
The combined gallery ran in private tmux, resized to 120, 40 and 80 columns
and cleared on Ctrl-C with status 130. All six completion providers found
the new route. Bash and PowerShell 7 on Termux emitted identical static
previews. Command validation, Markdown links and the local Wiki passed.

## Preview and use spinner and bar presets

**Ellipsis spinner implemented.** Style 21 (`ellipsis`) cycles through
`.`, `..` and `...` using ASCII periods. The shell helpers and shared
progress rows reserve three columns to keep the activity and bar aligned.
The Debug gallery fits two spinner samples across at 40 columns.

**Update Config** through the existing `cli.spinner` choices. Braille remains
the default. The existing Config and Debug menus read the preset table,
so no menu changes are needed. The same name and ID work in completion,
the shell settings loader and Debug metadata. Existing installation paths,
Windows destinations and README navigation cover this preset.

**Ellipsis verification.** The [presentation checks](../docs/presentation.md#operation-progress)
covered frame order and wraparound in Bash, Zsh and Python, ASCII fallback,
shell settings after reload and previews at 40, 80 and 120 columns. All six
completion providers returned `ellipsis`. Bash and PowerShell on Termux showed
the same static preview. Native Linux, WSL and Windows visual checks remain separate.

**Implemented and verified on Termux.** Debug maintenance owns
[`dots debug spinner` and `dots debug progbar`](../docs/debug.md#preview-spinner-and-bar-presets).
Each gallery previews all presets or one name or numeric ID. Both use
fixed data and the shared two-row display. Static, redirected and JSON
reports run immediately. The original demos still preview saved preferences.

- **Update Config** to offer named `cli.spinner` and `cli.progress_bar` choices.
  Keep Braille and the individually configurable bar as defaults. Honor
  inherited values and reset, compiled settings, plain output and the existing
  color roles. The two-row renderer owns spacing and placement. Presets need
  no separate palette, theme publication or layout controls.
- **Update the menu** under Debug → Output demos. Close the selector before
  handing off to the two terminal previews. The shell helpers work with live
  PIDs, literal commands or measured counts, so keep those out of the menu.
- Extend the Bash/Zsh helpers with options, aliases, list and help, retaining
  the existing positional forms and exit statuses. Add literal argv execution.
  Complete the sourceable functions in their two host shells, including Zsh
  FZF-tab. Use static metadata for both Debug routes in Bash, Zsh, Fish,
  PowerShell, Nushell and Xonsh. Native PowerShell uses the Python controller.
- Verify isolated 40/80/120-column displays, ASCII and icon fallback, style
  parity, profile projection, shell argument safety and completion. Check
  startup cost, command discovery, canonical guides and the generated Wiki.
  Native Linux, WSL and Windows PowerShell 5.1/7 terminal checks remain separate.
  No installation or Windows destination changes are needed because existing
  checkout paths supply the helpers, tables and routes. The README introduction,
  first commands and navigation stay unchanged.

**Verification.** The [shell helpers](../docs/shell-utils.md#spinners-and-progress-bars)
passed 44 Bash/Zsh cases. Bash, Zsh and Python agreed on all 21 spinner
numbers and names, bar endpoints, partial progress and indeterminate cells.
Isolated checks covered Config inheritance and reset, cached shell settings,
fake package downloads and rotation, all six Debug completion providers,
Bash Readline and real Zsh FZF-tab including startup and reload. Both previews
resized at 40/80/120 columns in private tmux and cleared on Ctrl-C with status
130. Command metadata, Bash dispatch, the demo gallery, menu actions, links
and local Wiki passed. No profile selection, shell activation or publication
was performed.

PowerShell 7.7.1 on Termux and Bash emitted identical forced-icon snapshots.
Two unrelated PowerShell tracing cases also failed on `58dfef7`. The isolated
fixture omits the `dotnet` executable required by the Termux `pwsh` script.
Both passed with an isolated launcher using the absolute runtime path.

The helper parser now loads on first use. Eight interleaved Termux samples
put the median for 30 repeated sources at 100 to 88 ms for Bash and 102 to
76 ms for Zsh before and after this extension. Including shell launch, first
redirected spinner calls took 20 to 24 ms and 21 to 21 ms respectively.
First redirected runner calls took 27 to 30 ms and 26 to 36 ms. Device load
varied, so these measurements describe local costs only.

## Initial shared spinner presets

**Implemented and verified on Termux.** Dots Config adds [`cli.spinner`](../docs/configuration.md#progress-appearance), with `braille` as the shared default and `nerd-font` (``) as the alternative. The selected profile overrides parent and shared defaults on the next invocation. The Bash worker, Python progress and Bash/Zsh utility style 20 share a literal frame table. Existing utility defaults, explicit styles, color and icon policy, layout, timing, cancellation and machine output are preserved. Independent git-it stays unchanged.

Config editor and value completions use shared constraints. This initial change reused the existing Debug demo and menu. The follow-up above adds the galleries and extends preset choices. The table ships in the checkout. No README change needed because setup, first commands and navigation stay the same. Canonical guides and the local Wiki were updated.

Isolated tests passed for frame order and wraparound, disabled icons, byte-oriented shells, all progress modes, inheritance, compiled settings, six completion providers and the native Python controller. Both package launchers displayed all six frames in the Termux emulator with fake managers. A private tmux session showed the [animated preview](../docs/presentation.md#operation-progress) at 40/80/120 columns and Ctrl-C closed the meter with exit 130. Native Linux, WSL and Windows PowerShell 5.1/7 visual checks remain pending. Windows app destinations do not change.

Termux integration startup medians in disposable profiles compared `58dfef7` with this change. The first run with fresh caches took 832 and 819 ms for Bash, 931 and 933 ms for Zsh (six samples each). Warm runs took 84 and 87 ms for Bash, 71 and 61 ms for Zsh (18 samples each). The ranges overlapped and both warm shells reused settings with Python disabled.

## Compact repository trees and boxed Git plans

The Git family and the bundled standalone git-it share the terminal layout
described in [Git output views](../docs/git.md#output-views). Scope the starting
repository header to presentation, select tree guides from visible rows, and
group related operation fields in the existing metadata box style. Check
terminal help, default/short/verbose reports, narrow wrapping, nested and
empty selections, visible and excluded wikis, local publish/sync previews,
and exact redirected and machine output across both Dots controllers and git-it.

Status boxes show the repository state and path counts for staged, unstaged,
untracked and conflicted changes from the existing status records. Clean
repositories show four zero counts. Info boxes show the selected repository’s
metadata. Use theme `lighter_background` for box borders and outer guides, and
the existing per-status foreground for file branches and continuation lines.

Git maintenance owns these views. No configuration integration change is needed
because the current Git view, color and icon preferences apply. The existing
Git menus open the same reports. Command grammar, completion, setup and Windows
app destinations require no changes. The root README’s first commands and links
still apply. Native Linux, WSL and Windows PowerShell 5.1/7 terminal checks are
separate from Termux and portable controller verification.

**Termux verification, 2026-11-24.** An exact-line fixture checked both Dots
controllers, the standalone executable, and `dots git it` with two submodules
and a matching sibling wiki, then with `--no-wiki`. Terminal fixtures covered
40/80/120 columns, nested and empty selections, scoped publish, and wrapped
publish messages. With the same configuration on each revision, 21 redirected
and data invocations per implementation matched HEAD byte for byte in stdout,
stderr and exit status. Completion output also matched for six Dots shells and
three standalone shell scripts. All 81 standalone tests, 15 Dots Git output
tests, 24 native-controller operation tests and 13 wiki Git tests passed.
All 27 Bash operation cases passed across the suite and the targeted rerun of
its duplicate-name display assertion. The local wiki build and freshness check
passed.
Two checks also fail on unmodified HEAD. The Windows package-manifest fixture
expects a platform refusal for a checkout without an active profile. Both
revisions report the missing profile. The generic resource continuation test
expects literal magenta for a semantic accent that resolves to blue on this
checkout. The Git-specific guide foreground and wrapped-file checks passed.

## Counted state groups across Git reports

**Status: Implemented and locally verified; native host checks remain pending.** Default and verbose file reports use one counted heading per complete index/worktree state per repository, with first-seen state/file order and two-space hierarchy. Verbose includes bracketed XY codes and retains metadata/phases. Short keeps XY file rows and adds a compact `States  [ M] (2) / [??] (1)` summary. Rename pairs and mixed states each count once. Counts use existing records only; unavailable inspection does not imply zero changes. Existing configured icons, status colors, directory/basename styles and control escaping apply.

Publish batches selected paths for review without changing recorded event order, staging scope, package-manifest selection, confirmation, pointer notes or outcomes. Sync groups only actual before/after changed paths, with change-kind wording rather than staging labels; dry-run invents no incoming list. Named/collection submodule and Wiki routes inherit the layout. Info/tree retain compact inspection structures with state summaries. Both Bash and shared Python/native PowerShell controllers change together; JSON/events and legacy redirected formats stay exact. The mock Git gallery inherits its renderer.

Owner: Git maintenance, with CLI presentation, command and documentation/Wiki maintenance. Configuration assessment: **no configuration integration change needed**, because existing view/icon/color/formatting controls reach these renderers. Menu assessment: **no menu change**, because existing report/operation entries inherit the views. Completion/installer assessment: no grammar, aliases, six-shell providers, installation assets or Windows app destinations change. No live Git operation or consumer activation is needed.

Acceptance: populated/empty/unavailable reports; nonadjacent/mixed/partial states, conflict, rename/copy and separate repository counts; staged-only/all selections, package deduplication, blockers/cancellation, actual sync changes and routed aliases; 40/80/120-column Unicode/full/control paths, custom/empty icons and plain/color output; exact JSON/events/redirects and read-only previews. Run focused output/icon/style/resource/gallery checks then affected Git/native/submodule/Wiki/package-publication cases sequentially in owned roots/local remotes, plus syntax/lint, documentation links and Wiki build/check. Native Windows PowerShell 5.1/7 and Linux/WSL terminal checks remain named pending acceptance where unavailable. Baseline publication and sync checks passed; status PTY assertions still expected an older pencil glyph although current defaults and both renderers use ``.


### Counted-group verification (2026-11-14)

Passing coverage: all 13 Git output cases across the full run and focused fixture corrections; status icons 4, mock gallery 11, package publication 3, Bash Git operations 27, native controller Git operations 24, selected submodule cases 6 and selected Wiki Git cases 4. The count fixtures cover staged-only/all publication, mixed rename states, actual sync changes, per-repository gitlinks, routed inspection/publication, package deduplication and unchanged indexes/refs in previews. Terminal checks cover 40/80/120 columns, light/dark colors, Unicode/control/full paths, custom/empty icons and verbose/default groups. The baseline glyph assertion was updated to the existing default; new fixtures were corrected to count the parent's dirty gitlink, terminate leading-dash rename arguments and use a fixed preview message for exact JSON comparisons.

Eight HEAD/current comparisons passed with identical stdout, stderr and exit status for Bash/native status and publication previews, covering legacy redirected text and forced-decorated JSON. Both snapshot and current runs used disposable repositories/homes and local remotes. The HEAD snapshot omitted external installation symlinks; no live configuration was copied through them.

The broader resource suite passed 11 of 18 cases; seven existing spacing/color assertions failed. Git styles passed three of seven, with three existing assertions and one old layout-parsing error. All eleven failures/errors reproduce on the unmodified HEAD snapshot. They remain outside this counted-group change; shared resource/layout code was not changed. Changed Python/Bash syntax, ShellCheck, relative Markdown links (1425 links in 174 files) and diff whitespace checks passed. Native Windows PowerShell 5.1/7 and Linux/WSL visual acceptance remain pending; Termux/controller fixtures do not establish those hosts.

Canonical docs and README are synchronized. The initially clean local Wiki was previewed and rebuilt with transaction `391b929261d54db6adffa0c3afeb95d6` (seven generated/manifest files); freshness and both checkout whitespace checks passed. No live Git publication/synchronization, commit, push or application activation was performed.

## Grouped default status lists

Historical delivery; the counted-group follow-up above extends this layout to verbose and operations.

**Status: Implemented and locally verified; native host checks remain pending.** The requested follow-up prints each distinct status once per repository in the default status view, with repository rows at two spaces, status headings at four, and files/continuations at six, matching the user’s corrected hierarchy. Group by the complete index/worktree status, retain first-seen group order and file order within each group, and keep combined staged/unstaged states intact. Each heading has one configurable status-type icon using its existing semantic status color. Preserve rename pairs, path colors/icons, full paths, control escaping and wrapping. Native/shared and Bash status routes, named/collection submodules, Wiki status and mock Git status use the same projection. Short/verbose layouts, legacy redirects, JSON, operation event order and Git queries retain their contracts.

Dependencies: add an opt-in unlabelled resource list item to existing shared renderers, then group snapshot records in both Git renderers, then add CLI-only `icons.git.status.*` glyphs and verify mixed/nonadjacent states, separate repositories, literal paths, plain/colored 40/80/120-column views and exact data. Configuration assessment: **add** modified, added, deleted, renamed, copied, type_changed, untracked, ignored, conflict and selected glyphs, with normal profile inheritance, CLI overrides, empty-to-hide and reset behavior. Existing Git status colors own both glyph and label; no independent foreground/background controls or new indentation setting. Mixed states choose conflict first, then deleted, renamed, copied, added, type_changed and modified, retaining complete status text. Config browser, samples, completion and compiled shell projections expose the consumed fields; saves apply next invocation without theme publication. Shared prompt/Gitmux/Yazi symbols stay separate. Menu assessment: **update existing consumers**, with no new entries; Git/Wiki reports and the mock gallery inherit the projection. Metadata/completion/installer assessment: no routes, options, aliases, prerequisites or app destinations change; existing Config key completion discovers the new fields. Both native frontends use existing delivery; native Windows PowerShell 5.1/7 and Linux/WSL visuals remain pending when unavailable. Owner: Git maintenance with Config and shared CLI presentation. Update canonical Git/command/presentation/configuration/data/testing docs, README and generated Wiki; preserve prior uncommitted work. Verify all status types, both renderers, icon/color policies, custom/empty/inherited values, reset, warm projections and next-invocation saves in owned roots. Completed Todo records remain complete; no new tracking work is requested by this correction.

Verification: the complete Git output suite passes 11/11 through Bash and native Python, including grouping nonadjacent matching statuses, combined staging, separate repositories, index preservation, rename/path colors, data, operation views and six-shell completion. The expanded automatic-default PTY case passes again at 40/80/120 columns with colors/icons and the original one-space indentation. The later user correction to 2/5/6-space hierarchy is verified below. The mock-gallery suite passes 11/11. Targeted resource path-separator and plain-style-read checks pass 2/2. The generic resource-indent test still expects four spaces while the current shared default is two; the identical failure reproduces with unchanged HEAD `catalog.py`, so it is recorded as pre-existing and left outside this scoped list change. Bash syntax, focused ShellCheck and `git diff --check` pass. Markdown validation passes 1406 links in 173 files. The existing local Wiki changes from the previous follow-up were retained; this follow-up previewed/rebuilt five generated/manifest files with transaction `5c53955bcea548c19c6f578b4dc5e52b`, and the Wiki check is healthy. No commit, push or live Git mutation was performed. Actual native Windows PowerShell 5.1/7 and Linux/WSL visuals remain pending.

Previous formatting correction (superseded by the icon layout above): repository/status/file indentation used 2/5/6 spaces through both renderers. Grouping, repository separation and wrapping tests passed 3/3 through both renderers, including automatic default views and 40/80/120-column dark/light PTYs. Markdown and shell syntax checks passed. The corrected Wiki export was rebuilt with transaction `87e9125a5d8349e9bb8154874c1c5e0a` and checked healthy.


Status-icon follow-up verification: Git output passes 11/11, icon/Config acceptance 4/4, mock gallery 11/11 and native Config completion 5/5. Three existing Config sample/Fonts renderer checks also pass. Coverage includes the exact 2/4/6-space hierarchy, every status type and conflict pair, combined-state precedence, inherited and CLI-specific glyphs, empty icons, independent color/icon policies, reset/validation, browser/completion discovery, next-invocation saves and warm Bash/Zsh projection invalidation. A shared glyph cannot acquire another UI element's custom icon color: status headings explicitly retain their Git span style. Existing renderer overrides retain their previous call contract. Both real Git controllers and owned 40/80/120-column PTYs pass, with unchanged JSON, index preservation and short/verbose views. The inheritance fixture explicitly projects an inspected Linux child into compiled shell rows; it does not claim that child is the active Termux runtime.

Python/Bash syntax, focused ShellCheck, whitespace checks and relative Markdown validation pass (1420 links in 174 files). Canonical docs and defaults are synchronized. The local Wiki was previewed and rebuilt with retained transaction `95a0633839b04d3bb5d4cdd6fb530a9a` (nine generated/manifest files), preserving earlier changes and current concurrent canonical completion documentation; its freshness check reports healthy. A temporary broken link during that concurrent documentation edit resolved before the successful preview/build. No completed Todo record was reopened, and no commit, push or live repository operation was performed. Actual native Windows PowerShell 5.1/7 and Linux/WSL visual checks remain pending.

## Terminal rotation and progress placement

### Compact reports after progress

The previous Termux rotation fix addressed each colored cell individually and introduced guard rows to protect output during reflow. Its tmux footer painted at the bottom of the command pane. Clearing that footer advanced a short report to the bottom of the screen. Repeated suspensions while collecting selected files multiplied the gap in Git publish. Earlier rotation tests checked the surviving text and colors but skipped empty lines. The previous implementation passed 216 interrupted paints and cleanups in private tmux panes, seven installed-emulator tests and 83 standalone git-it tests. These results covered rotation and teardown. The new regression below also checks the space between completed rows.

On direct Termux, coordinated progress now reserves its guard from the fresh line immediately following completed output. Clearing the meter returns the cursor to that line. An unknown cursor position gets one extra line before animation. The activity row still paints before the full-width overall bar. Git collects selected paths until the grouped list is ready and pauses only when writing to the terminal. Static Git phases give prompts, hooks and signers access to the terminal. The shared Git controller waits for the next complete report line before resuming animation after an external Git phase or confirmation.

In tmux, Python, Bash/Zsh and standalone git-it send their live rows to a temporary, borderless floating pane over the bottom of the originating pane. Focus and report output stay in the source pane. If the float cannot be shown safely, the command proceeds quietly. The standalone git-it meter has one row. On Termux, the two shell spinner utilities retain their opt-in `--quiet-child` contract. [Presentation](../docs/presentation.md#operation-progress)

The publish fixture runs the full command against local bare repositories with 0, 1 and 24 ordinary selected files plus a refreshed package manifest. It compares every completed row with the same report rendered without animation, including a pre-commit hook that writes unfinished text to the controlling terminal and a confirmation with input echo disabled. Termux emulator and private tmux cases cover configured cell styles, partial-frame rotation, rapid shrink/grow, input delivery and cleanup. The broader verbose suite also reproduces an unrelated help failure on the unchanged source tree for the `themes switcher` alias. Physical Android rotation and native Linux, WSL and Windows PowerShell visual checks remain pending. [Testing](../docs/testing.md#operation-progress)

**Delivery review.** Git maintenance and CLI presentation own the report and renderer changes. Existing progress preferences and menu entries already control this display. The public routes, flags and configuration keys stay the same. The checkout includes the shared helper and the standalone git-it installer delivers its own copy. The root README covers installation and first commands and needs no change.

## Full-width bars, manager colors and mock gallery

**Status: Implemented and locally verified; native host checks remain pending.** This approved follow-up supersedes the named-count/narrow mini-bar layout below. Preserve earlier completed goal records and verification history; no completed Todo goal is reopened and no new goal tree is part of this follow-up.

Dependencies and work packages:

1. Shared Config appearance and renderers: overall row is only full-width bar plus percent. Current row is spinner, bare `1/2`, activity, bar, percentage. Reserve the terminal's last column, reserve eight current-bar interior cells when possible, truncate transient activity first, shrink/omit only at extreme widths, and follow real terminal resizes. Unknown work has no invented percentage. Preserve hierarchy arithmetic, delay, terminal/data gates, prompts, cancellation and renderer ownership. Python and Bash/common Bash/Zsh share these rules.
2. Config controls, before package/demo integration: individual `icons.progress.bar.{filled,empty,left,right}` default to `━`, `-`, `[` and `]`; validate printable single-cell glyphs, allow empty surrounds, suggest alternatives and preserve ASCII fallback. `colors.apps.cli.progress.{filled,percentage}` retain heading aqua; `{empty,surround}` use muted. All support existing fg/bg/attributes. The initial defaults used magenta for managers and accent for packages. The [package picker update](pkgs-workflows.md#package-picker-rows-and-colors-2026-11-23) revises those defaults. Use existing shared/parent/profile precedence, browser, explain, completion, reset and compiled projections. Saves, including batches, apply next invocation without theme publication.
3. Package consumers depend on Config styles: use manager roles in every owned report, help manager list, preview, result, diagnostic and progress label. Preserve raw/native/data bytes, standalone fallback and existing manager APIs. No backend query or operation changes.
4. `dots debug demo` depends on shared renderers: kinds progress/spinner/pkgs/git/files/messages/help/all, bare route lists examples. Fixed fictional fixtures, no live commands/providers/hooks/alerts or preference writes. Animated previews default to four seconds, `--duration` integer 1–60 only for animated/all (total budget for all), `--loop` only progress/spinner with usable terminals, `--static` and redirected/dumb output immediate. Version 1 JSON is inert fixture data. Named progress modes override only the invocation; appearance is resolved once. Exit 0 includes mock failure examples, 2 invalid input, 130 interruption. Debug → Output demos uses static output readers or terminal handoff after the selector closes. Shared Python serves Bash and native PowerShell; metadata covers six completion shells.
5. Acceptance/delivery depends on all preceding packages: isolated 40/80/120 and extreme-width rows, Unicode/ASCII, distinct color spans, invalid glyphs, preferences/reset/inheritance/cache invalidation; private terminal shrink/grow at top/bottom, prompts, signals and no residual rows/workers. Verify demo purity, timing bounds, mode override, loop cleanup, JSON and menu/metadata/completion. Run heavy suites sequentially on Termux. Update README, canonical command/config/data/presentation/package/debug/testing docs and owner skills, then regenerate the available Wiki. Native PowerShell 5.1/7 and Linux/WSL visuals remain named pending checks if unavailable.

Configuration assessment: **add** consumed glyph/bar-style/manager fields; **no separate demo configuration** because it previews the existing settings. Menu assessment: **add** Debug → Output demos; existing operation menus inherit appearance without changes. Installer/bootstrap assessment: existing checkout-linked `bin`/`lib` delivery includes the new launcher and source-only `lib/dots/progress_render.bash`; native Windows dispatch uses shared Python and needs no Bash or new application destination. No install, activation, package upgrade or Git publication is authorized for acceptance. Owner: debug maintenance for demos; CLI presentation/Config for shared display; package maintenance for manager spans.

### Full-width follow-up verification

Local acceptance passes: shared progress 17 distinct cases (16 on the full run plus the configured-style parity addition); sequence scopes 12, including six private-tmux top/bottom resize cases across Python/Bash/common; final common Bash/Zsh suite 31; progress appearance/Config six distinct cases; existing StyleConfig nine; native Config completion five (Bash/Zsh/Fish and FZF-tab); package styles six; debug gallery 11; launcher action-map/static nonexecution two. Layout parity compares 360 scenarios per Bash/Zsh shell, plus 24 configured-symbol/style scenarios. New Config tests cover inheritance, reset, single-cell/mark/Jamo rejection, fg/bg/attributes, empty surrounds, ASCII fallback, browser/completion, batch saves without publication and warm compiled settings with a deliberately failing Python executable. Demo checks cover mock purity, exact versioned JSON, argument bounds, six completion interfaces, both dispatch paths and private-terminal resize/Ctrl-C cleanup. Two new test expectations were corrected to select the explicit child profile and retain the percentage's inherited heading bold attribute; their targeted rerun passes.

The full mocked package suite passes 233 of 234 cases. Its sole failure, `test_fixes.FileOnlyCompletion.test_installer_preflight_is_nonmutating_and_overrides_work`, reproduces identically from a disposable HEAD snapshot: the retained standalone-install fixture cannot import `help_adapters` before edited styling code runs. It predates this change and is not counted as a pass. No live package operation was used.

PTY regression exposed a Bash worker PID ownership race: an unnecessary nested subshell could outlive the process waited on and paint after completion. The worker now uses the existing process-substitution subshell directly; stop/wait and interruption regressions pass. Common transient labels escape controls/Unicode once, and its legacy wide hourglass spinner uses shared single-cell braille frames to avoid full-row overflow. Shell glyph validation preserves valid single-cell Unicode symbols and explicit empty styles; Config remains authoritative validation.

Rendering observation: three alternating 3,000-frame CPU-only samples for HEAD/current `Progress.lines`, with styles pre-resolved, Unicode/color enabled and known overall/current percentages. Median microseconds per frame at 40 columns: 54.6/103.8; 80 columns: 80.0/151.1; 120 columns: 79.5/171.4. The expanded rows and independent color spans add formatting work (about 0.15 ms per frame at 80 columns), with no per-frame configuration process or additional package/Git query. This excludes terminal I/O and is not a startup or cross-platform benchmark. No cache was added.

Static command validation passes 291 routes; bundled-app metadata generation check passes. Python/Bash/Zsh syntax, focused ShellCheck, relative Markdown validation and modified-skill validators pass. Canonical README, configuration/data/presentation/command/package/debug/testing and PowerShell references are synchronized. Native Windows PowerShell 5.1/7 and native Linux/WSL visuals remain pending; Termux fixtures do not establish those hosts. Relative Markdown validation passes 1406 links in 173 files. The initially clean local Wiki was previewed, rebuilt with transaction `3ecb12529b9a45e4a69de4332fedb459` (10 generated/manifest files), and checked healthy. No commit or push was performed.

## Overall and current-step progress follow-up

**Status: Implemented and locally verified; native host checks remain pending.** Approved design: two transient rows, a stable overall percentage and a separate current-step bar/spinner, with named counts (`manager 2/3`, `repo 2/5`, `step 1/2`). Remove trailing `· commands` unit labels. Equal sibling groups divide the overall budget; known nested sequences advance within a reserved group share. Freeze child totals before crediting their work, retain existing discovery/execution order, and never extrapolate elapsed time. Native downloads remain local activity unless they measure an entire bounded step. Unknown work holds its credited overall position. Verification/finalization must finish before overall completion; handled failures/skips count as processed, with existing results authoritative. Cancellation freezes reached progress; recovery is shown separately without completing the failed operation.

Implement shared Python/Bash scopes first, then packages and existing Git, Files/setup, themes/Anodize, Fonts, cleanup, Wiki/weather and helper consumers. Legacy activity APIs stay compatible and cannot overwrite overall state. `apps.cli.progress` and `DOTS_PROGRESS` precedence/modes stay unchanged (`both` default); none hides, spinner omits bars, bar uses indeterminate current activity when needed, both uses an overall bar plus current spinner and measured bar. One worker owns both rows, the existing 500 ms delay and terminal/data gates; clear both before prompts/results/external output and resume the same state afterward. Native Windows/shared Python and Bash surfaces change together.

Configuration assessment: update existing progress/color consumers; no new keys or layout preference. Menu/completion/installer assessment: existing routes, aliases, menu actions, installed helpers and native destinations deliver the change without new entries or flags. No live upgrade, repository synchronization, deletion, installation, font activation or theme publication is authorized for verification.

Acceptance: hierarchical fractions and equal group weights, frozen denominators/lazy discovery, local transfer counters, monotonic overall percentages, empty/skipped/failed/cancelled/recovery paths; isolated package/family fixtures; two-line clearing, nested prompts, worker cleanup, resizing, Unicode/ASCII and 40/80/120-column terminals; distinguish cursor controls from SGR when color is disabled. Preserve exact data and redirected output and actual exit codes. Run suites sequentially, measure rendering overhead without additional queries/processes, update canonical docs and local Wiki. Native Windows PowerShell 5.1/7 and native Linux/WSL visuals remain pending if unavailable.

### Follow-up verification

Consumer acceptance covers 241 distinct selected/full-suite cases, with one expected native-hardlink capability skip: file-platform 5, progress boundaries 4, Fonts 22, font directories 13, font workflows 18, cleanup 35, file operations 10, file check 16, repair 48, setup stages 5, direct installation 4, native Git 24, Wiki 18, native theme 4, native Anodize 3, Anodize 4, promotion 1, plugins 3, weather completion 1 and Wiki Git 3. The file-check no-color fixture was updated to prohibit SGR rather than the cursor controls required by two rows, then its affected 40/80/120-column case passed. Native status preserves the original recursive Git query order, covered by a new exact-order fixture; final native status/publication reruns pass. Direct installation checks cover dry-run/idempotence and restoration, link/receipt rollback, declined/noninteractive input, and interrupted recovery before retry. No consumer failure remains unresolved.

A private tmux resize fixture exposed stale saved-cursor coordinates after reflow. Relative clearing now tracks the wrapped rows; tests preserve preceding output including scrollback, shrink/grow 80→40→120 columns, and clear both rows at completion for Python, Bash and the common shell helper, from the top and bottom of the screen. The full sequence suite passes 12/12, covering nested weights, measured versus opaque activity, cancellation, recovery and heading ownership after slow discovery. Package follow-up passes 77/77: hierarchy 13, workflows 39, install output 10, remove output 8 and pip partial failures 7. It verifies one meter across discovery/planning/review, declined removal without execution, and progress frozen for returned interruption codes. Initial package output/style fixtures also passed 118/118 before those boundary refinements. Final Bash/shared integration checks pass: progress 14/15 on the full run plus the corrected interruption case 1/1 on rerun, sequences 12/12, Git output 9/9, focused Git safety/cancellation 5/5, theme transaction/lifecycle 4/4 and common Bash/Zsh helpers 29/29. The interruption fix restores a trailing carriage return after clearing both rows. Arithmetic tests pass again after ShellCheck cleanup. Syntax passes for all 35 changed Python files and nine Bash files, plus the common Zsh helper. Common passes `shellcheck -x`; changed libraries pass with source-resolution exclusions and two unchanged HEAD SC2015 guard notes excluded (`themes/apps.bash` and `themes/install.bash`).

Rendering observation: three alternating 3,000-frame samples on Termux, comparing the HEAD single-row renderer with current two-row rendering at 80 columns, ASCII/no color and a no-op output stream. Median CPU cost was 29.1 versus 67.7 microseconds per frame. This measures formatting/clearing only, excludes terminal I/O and is not a startup or operation benchmark. Work scopes use in-process arithmetic without new Git/package/network queries; the worker retains its 100 ms interval and 500 ms delay. Five alternating fresh-process module imports in temporary homes measured median CPU time 36.76 ms before and 47.30 ms now (+10.54 ms). The added sequence model and standard-library fraction arithmetic incur import cost in exchange for exact nested shares; this is a module-import observation, not a whole-command startup claim. No cache was added.

Canonical docs, README and bundled package README are synchronized. Relative Markdown validation passes 1399 links in 173 files. The initially clean local Wiki was previewed and rebuilt with transaction `577ee1323c9349eaba925ad592e0762d` (10 generated/manifest files); freshness check reports healthy. No commit or publication was performed. Native Windows PowerShell 5.1/7 and native Linux/WSL visual acceptance remain pending; local Termux fixtures do not establish those hosts.

## Initial Git output modes and progress preferences

The sections below record earlier deliveries. The overall/current-step follow-up above supersedes their phase-local progress layout; the Git view and configuration contracts remain in effect.

**Status: Implemented and locally verified; native host checks remain pending.**

Approved scope: the whole Git family, including named/collection submodules and Wiki routes, gains default/short/verbose human views. `apps.git.view` defaults to `default`; `--view default|short|verbose`, `-s`/`--short` and `-v`/`--verbose` override it. Tree `--details` remains a verbose compatibility spelling. Conflicting selectors are errors. Saved views apply to terminals/menu captures; ordinary redirected text retains its existing layout unless a view is explicitly selected. JSON and operation events remain unchanged.

Default status has a compact repository header and one readable file list, combining index/worktree states and rename paths. Short uses XY rows. Clean repositories remain one line. Verbose adds metadata and action detail, never patches. Info/tree retain their domain structure. Publish lists selected files once during review, then progress/outcomes; sync lists actual changed paths once after each update. Blockers and recovery guidance stay visible in every view. Presentation does not change approvals, Git safety checks, traversal or mutation order.

`apps.cli.progress` defaults to `both` and controls existing shared consumers. Modes: none (no display), spinner (spinner plus real counts when known), bar (counted or indeterminate bar), both (spinner and counted bar when known, spinner otherwise). `DOTS_PROGRESS=auto` follows Config; `never` aliases none; explicit mode names override Config. Keep 500 ms delay, terminal gates, data/dry-run suppression, prompt/child suspension, interruption cleanup and inert phase labels. Counts represent processed work, not success. No transfer-percentage parser or persistent cache is added.

Dependencies: implement Config/policy and shell projections first; then Git presentation projections and operation integration; then isolated acceptance and documentation. Git maintenance owns command behavior; Config and CLI presentation own preferences/progress. Configuration assessment: add both controls to existing inheritance, constraints, completion, browser and next-invocation activation. Reuse Git/file/UI styles and CLI layout. Menu assessment: existing report entries consume the saved view and Config exposes controls; no new launcher is needed. Installer assessment: existing checkout-linked/native launchers deliver helpers/defaults; no new component or Windows destination is required.

Acceptance: all three views across Bash/Python controllers and routed aliases; exact legacy redirects and JSON/events; partial staging, renames, conflicts, missing/duplicate/detached/unborn repositories and gitlinks; one file row per repository/path; all progress modes, real/unknown totals, nesting, prompts, interruption and renderer failure; Config save/reset/override and startup invalidation; six-shell completion; 40/80/120-column light/dark owned PTYs and long/Unicode/control paths. Run affected Git/native/submodule/Wiki/progress/Config/startup/completion suites sequentially in owned roots and local bare remotes. Measure before/after representative status trees. Native Windows PowerShell 5.1/7 and Linux/WSL evidence remains explicitly pending when unavailable.

Update README, canonical Git/command/presentation/configuration/data/testing references and available generated Wiki. Preserve unrelated work. No live Git mutation, commit, push, installation or application reload is part of implementation verification.

## Verification evidence

All mutations in acceptance used disposable repositories and local bare remotes. No live repository synchronization/publication, application reload, commit or push was performed. Initial completed suites: Git operations 27/27; native Git 24/24; Git platform 6/6; Wiki Git 11/11; Config values 18/18; native Tab completion 5/5; shell init 31 cases with 3 availability skips; Bash dispatcher 32/32; package styles 3/3. The package publication suite verifies manifest selection once in the human review while retaining its original JSON events.

The broad submodule suite has five existing failures: connected-tree Reason indentation (both frontends), ownership fixture configuration (both frontends), and the native fixed-ANSI pending assertion. Shared-shell tests have five existing bootstrap/alias failures. Package publication has one existing Windows-refusal fixture failure (missing active profile is rejected first). All eleven reproduce with the pre-change HEAD source snapshot; they are not silently counted as passing and remain outside this change. The snapshot omits external installation symlinks and uses only test-owned homes, state and repositories.

Final focused Git display checks cover seven cases across both controllers, including dark/light 40/80/120-column PTYs, six-shell completion records and an unavailable post-sync file report that preserves the completed update. The package publication case also verifies manifest deduplication. Progress passes 14/14, style/configuration startup passes 9/9, and common Bash/Zsh helpers pass 29/29. The compiled preference test changes both new defaults, then proves the warm bundle works with a Python executable that deliberately fails. Python/Bash parse checks, focused ShellCheck (external-source warnings excluded) and `git diff --check` pass. Native Windows PowerShell 5.1/7 and native Linux/WSL terminal acceptance remains pending; local controller/PTY evidence does not substitute for those hosts.

## Status timing observations

Three warm samples per view, run sequentially on Termux with test-owned repositories/homes and no live remotes. Before is the pre-change source snapshot. Legacy is current redirected text; Default/Short explicitly select their human layouts while capturing output. All eight repository/file/controller combinations produced byte-identical legacy text and JSON against Before. These are command observations, not cold-start or cross-host performance guarantees. No cache or per-file formatter process was added.

Times below are median milliseconds. File counts are additional untracked files; the 5/10-repository cases have clean nested submodules.

| Controller | Repositories | Files | Before | Legacy | Default | Short |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bash | 1 | 0 | 870.3 | 584.3 | 587.3 | 659.0 |
| Bash | 5 | 0 | 1761.9 | 1632.0 | 1578.6 | 1601.2 |
| Bash | 10 | 0 | 3131.1 | 3610.3 | 4361.6 | 3123.7 |
| Bash | 1 | 500 | 1375.5 | 1255.0 | 1687.6 | 1695.2 |
| Python | 1 | 0 | 442.4 | 332.3 | 456.1 | 402.1 |
| Python | 5 | 0 | 1418.0 | 1360.1 | 1454.3 | 1377.3 |
| Python | 10 | 0 | 3521.7 | 3539.2 | 3513.2 | 3780.9 |
| Python | 1 | 500 | 497.2 | 544.8 | 539.3 | 541.5 |

Explicit Bash file views add complete-value wrapping/resource layout work compared with the old redirected fast path (about 0.31 seconds for 500 files in this sample). The native 500-file samples overlap. The noisy 10-repository Bash result is checked with alternating Before/Default runs below; no speedup is claimed.

Alternating 10-repository Bash verification (one warm-up pair excluded): Before samples 2988.3/2904.3/2848.4 ms, Default 2710.9/2819.1/2855.0 ms; medians 2904.3 versus 2819.1 ms. The earlier slow Default sample did not repeat. No meaningful discovery regression was established; these timings remain host/load observations.

## Documentation delivery

Canonical README, Git/command/configuration/presentation/data/testing/PowerShell references and plan indexes are synchronized. The initially clean local Wiki was previewed and rebuilt with transaction `da073be75ba344f497331f595869ddf3` (9 generated/manifest files); its freshness check passes. Relative Markdown validation passes 1396 links in 173 files. No documentation commit or publication was performed.

## Progress coverage and Git path colors follow-up

**Status: Implemented and locally verified; native host checks remain pending.** User-authorized follow-up adds useful bars to related commands, especially `pkgs up`, and styles Git file-row directory components with the existing configured directory color. Basenames/icons retain their file styles; both sides of renames retain literal, independently styled paths.

The existing shared progress consumers already cover Git repository traversal, Files checks/transactions, theme work, Anodize generation, cleanup scans/removal, weather fetches, Fonts provider requests and Wiki builds. Package compact install/remove/upgrade now supplies truthful command and manager counts and native download/transaction counts where available. Package export tracks inspected managers. Font batch preparation tracks families or selected installed files; provider requests track bytes when a usable Content-Length is available. Unknown work stays indeterminate; no elapsed-time percentage or extra remote query is introduced. Processed work includes failed attempts and does not imply successful package changes. Phase-local counts remain separate from the overall operation result. Bash and Python bars contract on narrow terminals to preserve more activity text.

Dependencies: package workflows supply counts to their existing output observer; font preparation supplies counts to shared progress; Git presentation uses existing resource styles; then isolated tests, canonical docs and local Wiki. Configuration assessment: update consumers of `apps.cli.progress`, `colors.apps.pkgs` and the existing file directory style; no new configuration keys or schema. Menu assessment: no launcher changes because existing actions inherit progress and file colors. Completion/installer assessment: no routes, flags, aliases, payloads or app destinations change; shared Python covers Bash and native PowerShell package/font entry points, and both Git renderers change together.

Acceptance: `none|spinner|bar|both`, manager/command/file counts, native known/unknown transfers, failures and interruption, prompt suspension, no live package work, exact raw/JSON/redirected/dry-run output, font transaction preservation, Git default/short/verbose and rename/deleted/Unicode/full paths at 40/80/120 columns. Verify custom directory colors and disabled colors/icons, with no formatter process per file. Run focused mocked-manager, private-terminal, font and Git suites sequentially. Native Windows PowerShell 5.1/7 and Linux/WSL visual acceptance remain named pending checks if their runtimes are unavailable.

Follow-up verification: package progress counts 7/7, workflows 39/39, upgrade output 14/14, upgrade summaries 10/10, install output 10/10, removal output 8/8, package styles 3/3; Fonts 22/22, font workflows 18/18, font directories 13/13; shared progress 14/14 plus the new narrow counted-label test 1/1. The upgrade suite initially found four 40-column stage-label clipping cases; contracting bars fixed them and the full suite passes on rerun. Bundled-app and Fonts generated metadata checks pass. Tests use fake managers, owned repositories, provider responses and private terminals; no live package upgrade, font download or app activation was performed.

Git output's seven existing cases and two new directory-color cases pass across both controllers. The new cases cover configured RGB directory/file overrides, rename sides, deleted paths, literal arrow/backslash names, full paths, disabled icons/color, JSON and narrow PTYs. Broader Resources tests retain seven pre-existing expectation failures; alignment retains three pre-existing failing cases (two assertions and one error). Each reproduces using the corresponding unchanged HEAD shared renderers in the same owned fixtures. They concern current defaults versus fixed indentation/color/border expectations and are recorded separately from this follow-up's passing acceptance.

Rendering observation: 500 nested file rows, three warm alternating samples using isolated HEAD/current Bash resource helpers, owned files and home. With icons enabled, median HEAD 2282.0 ms versus current 2317.5 ms (+35.5 ms); with icons disabled, 1703.3 ms versus 1942.5 ms (+239.2 ms). ANSI-stripped row text is byte-identical. The additional independent spans cost formatting work, especially without icons; no per-file process or new cache was added. These measurements cover row rendering only, not startup or Git scanning.

Targeted shared resource icon/data and native-separator cases pass 2/2. Python/Bash syntax and whitespace checks pass. Canonical README, command, Git, package, font, presentation and testing docs are synchronized; relative Markdown validation passes 1398 links in 173 files. The initially clean local Wiki was previewed and rebuilt with transaction `f300820bbb9f4f4d95f461a919e82d65` (seven generated/manifest files); its subsequent check reports Healthy yes. No commit or publication was performed. Native Windows PowerShell 5.1/7 and native Linux/WSL visual acceptance remains pending.
