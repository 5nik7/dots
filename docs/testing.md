# Testing Strategy

## Hosted CI during platform development

As of 2026-11-14, **Repository checks** and **Checkout installation** are temporarily manual-only (`workflow_dispatch`) at the owner's request. Pushes and pull requests no longer start these two workflows while Windows/WSL/Termux development continues. Their jobs, platform matrices and assertions remain intact; failures are not converted to passes. Completion checks and Development worktree lifecycle retain their existing automatic triggers. Local isolated verification and native acceptance remain required.

To deliberately run either workflow, use GitHub Actions → select the workflow → **Run workflow**, or:

```sh
gh workflow run repository-checks.yml --repo 5nik7/dots --ref main
gh workflow run installation.yml --repo 5nik7/dots --ref main
```

Manual runs can still fail and produce the usual notifications. The [Overkill CI record](../plans/overkill-parity.md#hosted-ci-development-pause--2026-11-14) retains the observed failures and re-enablement criteria. After repairing them and recording successful manual runs on the required Linux/Windows matrices, restore the reviewed `push`/`pull_request` trigger blocks and path filters from commit `31e07b3a54d5ba00528bf0d0f2aeb2480295c31b`, retaining manual dispatch if useful. Restore only those blocks, not whole workflow files, so later job repairs survive. No account notification preferences or repository-wide Actions policy are changed.

## Overkill native adapter follow-up

The Termux return regression in `tools/test_bash_dots.py` exercises human text in
both `C` and `C.UTF-8` locales, retaining strict UTF-8 subprocess decoding. It
distinguishes malformed bytes from valid Unicode with the same numeric value,
interleaves truncated sequences with valid text, and covers controls, invalid
scalars, private-use icons, the Unicode upper bound and unchanged caller locale.
The full Bash suite also retains narrow help/layout and machine-output checks.
WSL reproduction of the Unicode-aware branch is not a native Termux pass.

The [2026-11-14 native Termux acceptance record](../plans/overkill-parity.md#native-termux-fixture-acceptance--2026-11-14) at `b6daf0f7` records six final passing suites: 95 counted tests, 91 passed and four native-Windows/PowerShell skips. It includes the sanitizer and shared-shell repairs, full runtime context, retained harness failure, evidence paths and remaining gates. Those runs needed an additional bounded executable environment. The subsequent fixture repair gives `test_themes.py` an explicit tool allowlist and owned `PREFIX`/`TERMUX__PREFIX`, including `bin/env` and interpreters; host app clients no longer enter its PATH through the Bash directory. Intended renderer cases explicitly enroll their selected binary into the owned tools directory. This is fixture containment, not a product dependency change; follow-up native Termux verification remains separate from the accepted six-suite run.

Run `python3 -B tools/test_themes.py Themes.test_publication_excludes_host_consumers` for the fake-adjacent-client regression and `python3 -B tools/test_bash_dots.py DotsFixture.test_help_role_launch_errors_preserve_original_failures` for the help-fixture diagnostic regression. The first runs actual owned publication with synthetic host clients; the second verifies both locale launch failures retain their original errors without an unbound-variable cascade. Theme publication/idempotence/rollback and its shared-shell consumer remain covered by the existing suites. Native Windows skips this POSIX theme fixture rather than invoking WSL through `bash.exe`; use the separate native controller suites for Windows claims. Follow the [cross-host handoff guide](../agents/guides/testing.md#cross-host-acceptance-handoffs) for bounded remote batches and retained evidence.

The next bounded repair is covered by `tools/test_file_colors.py`: fresh standalone help/parser/JSON parsing without `PYTHONPATH`, Bash query/save/reset and a Windows-only native-controller case, with owned configuration/state and no publication for bootstrap checks. The theme suite distinguishes absent Vivid fallback from installed-failing Vivid rollback; custom suffixes after publication come from an explicit owned rule, while session-only selection retains its inherited fallback. Its Zsh prompt case copies complete public compiler inputs, retains integration-only execution, checks current semantic Gum colors and requires empty stderr. `Themes.test_fsh_loader_preserves_unicode_checkout_in_c_locale` additionally checks literal FSH module loading; `tools/test_fsh_dots.py` retains actual public-plugin coverage.

`Themes.test_neovim_all_native_families` keeps every palette, background, highlight, gradient, pywal and source-invalidation assertion, but limits each editor invocation to one publication. Each still has a 40-second deadline. `python3 -B tools/test_nvim_theme_fixture.py` checks the POSIX fixture process group using fake editors/children: success and timeout terminate remaining group members and reap the editor; timeout output remains raw bytes. OS reaping owns orphan grandchildren. The normal Windows runner remains separate. Git/Delta fixtures use owned fallback/include/platform configuration and read only the two shipped pager/filter values with includes disabled; the optional `gitppuccin` checkout is not required. Missing native renderers remain explicit acceptance skips.

GitTheme's missing-cache fallback checks visible diff payload after removing SGR sequences, while independently requiring styling in the raw output. Token-level color boundaries must not be mistaken for missing text. Exit status, empty stderr, include precedence and cache preservation remain separate assertions. Use `python3 -B tools/test_git_theme.py GitTheme.test_role_overrides_reset_and_missing_cache` for the focused case, then the full `tools/test_git_theme.py` suite for native Bat/Delta acceptance.

The [2026-11-14 native GitTheme acceptance record](../plans/overkill-parity.md#native-gittheme-acceptance--2026-11-14) at `788a7fdf` closes that Termux gate: both distinct suite cases passed, with the missing-cache case also passing a separate focused run. There were no failures, errors or skips. Earlier batches retain their own revisions and results; Windows/WSL renderer and visible/live acceptance are separate.

Run `python3 -B tools/test_native_wallpaper.py` for literal lock-screen transport,
read-only preflight, failed journal/record preservation and the owned WinRT
asynchronous file projection. Setters are substituted: this never proves visible
wallpaper acceptance. Run `python3 -B tools/test_codex_attention_native.py` for
process creation identities, private ACL/reparse/sidecar guards, SQLite lifecycle,
marker-gated recording, no delivery and exact expiring acknowledgements.
`python3 -B tools/test_cleanup.py` includes native Windows handle/disposition,
ACL, mapping/cwd, durable JSONL and conservative interruption tests alongside
POSIX fixtures. Restart Manager calls are substituted and require a separately
reviewed actual-API gate; no fixture targets live caches, registry or services.

Run `python3 -B tools/test_native_utilities.py` and
`python3 -B tools/test_utility_completion.py` for standalone utility contracts and
inert contextual completion. Require Windows engines separately using the
executing PowerShell's `$env:DOTS_TEST_POWERSHELL='powershell'` and then `'pwsh'`.
Resolved `.ps1` commands and caller functions must be tested using the real
extensionless completion loader. Missing engines are pending, not passes. Linux
and WSL runs use their own shell syntax and owned roots. Clipboard, network,
editor/browser launches and visible interactive acceptance remain separate.

`python3 -B tools/test_git_queries.py` exercises the Git root shortcuts, HTTPS conversion, field and path output, status alias, and declared-versus-inferred Wiki selection through the public frontends. `python3 -B tools/test_wiki_git.py` also checks source and Wiki publication against test-owned remotes, including explicit sibling Wiki actions.

`python3 -B tools/test_git_output.py` covers explicit human views, combined file states, configured directory/basename colors, renames, sync before/after paths, publication deduplication, named inspection routes, unchanged JSON, argument conflicts and 40/80/120-column owned PTYs against both Git controllers. Run it alongside the Git safety suites. `tools/test_progress.py` covers configured/explicit progress modes, known/unknown counts, nesting, terminal gates and interruptions; `tools/test_config_values.py` covers preference validation/reset and activation. These Termux fixtures do not establish native Windows terminal behavior.

`python3 -B -m unittest discover -s plugins/pkgs/tests -p test_progress_counts.py` verifies equal manager shares, nested command budgets, APT package operations and duplicate events, direct pacman counts, activity-only pip transfers and AUR helper counts, partial failures, cancellation, display modes, prompt suspension and data gates using fake managers. Font provider and workflow suites cover optional download totals and deduplicated batch counts in owned fixtures. These checks never upgrade host packages or download real fonts.


## Cleanup

`python3 -B tools/test_cleanup.py -v` verifies cleanup in owned Termux-shaped
fixture roots: approvals, recursive inventories, links, process references,
drift, helpers, accounting and receipts.
`python3 -B tools/generate_cleanup_commands.py --check` validates metadata.
Shared controller/completion, configuration, menu and progress tests cover
integration. Native filesystem capabilities can require named skips; synthetic
hardlink accounting is separate from actual filesystem evidence. See the
[focused plan](../plans/cleanup.md) for results and pending native acceptance.
Tests must never clean the developer's actual caches or histories.


## Clipboard history

Run `python3 -B tools/test_clipboard_history.py` and `python3 -B tools/test_clipboard_ui.py` after the existing `tools/test_clipboard.py` provider checks. Fixtures own SQLite stores, HOME/XDG roots, fake clipboard providers and private tmux clients. Coverage includes atomic imports/rollback, retention/pins, concurrent writers, failed/stopped watchers, exact Unicode/newline output, copy hooks, shell widgets, native shared dispatch, six-shell completion records, actual Config consumers, 40/80/120-column and short-height popup actions, and multiline insertion without execution. Run `python3 -B tools/generate_clipboard_commands.py --check` for generated metadata. Native Windows 5.1/7, Linux/WSL desktop and Android background acceptance are separate pending checks; local substitutes do not prove desktop access.

**Status: Implemented focused suites; native evidence and remaining platform checks recorded per feature**

## Core command and identity updates

`python3 -B tools/test_file_renames.py` owns disposable profile/catalog/state roots and verifies schema-2/3 interoperability, all-profile references, reserved IDs, registry-only entries, selected-profile combined edits, receipt baselines, old receipt resolution, stale previews, rollback, recovery and undo. Run `tools/test_file_platform.py` first, then affected mapping, profile-backend, operation, repair and installation suites. No live source ID is renamed by tests.

`tools/test_config_menu.py` checks List/Get/Set, guided empty get/set calls, read-only actions, guarded edits and private 40/80/120-column native Termux terminals. Profile-debug, theme, Bash/native-controller and menu-launcher suites check singular routes, plural removal, profile check scopes and completion. Native Windows PowerShell 5.1/7 and native Linux/WSL runtime/visual checks remain separate acceptance; see the [core plan](../plans/core-updates.md).

## Personal fonts

`tools/test_fonts.py` exercises two provider refreshes over a 4 MiB catalog, retained glyphs and versions, exact undo, interrupted collection replacement, strict metadata reads and the formatted 32 MiB boundary. `tools/test_file_operations.py` builds a legacy font transaction to check large backup listing, details, restore, drift and undo. Both suites use private fixtures and require no live catalog refresh.

For Windows all-users installation, run `python -B tools/test_fonts.py -k system_font`
and `python -B tools/test_font_directories.py -k machine`. Fixtures substitute
the Windows directory and both registry hives. On Windows a separate case
exercises native security descriptors on a temporary directory. These checks
cover scope selection, collisions, rollback and independent user and machine receipts.
Live font visibility in another signed-in account is a separate acceptance check.

`python3 -B tools/test_fonts_presentation.py` covers Fonts human/redirected/JSON
boundaries, configured 40/80/120-column wrapping, styles/icons, all route help,
typed Config discovery/reset/activation, fresh four-shell completion, inert preview
snapshots and literal configuration handoffs in owned roots. The font browser
suite also checks configured preview placement/visibility and menu alignment in
private tmux clients at those widths. These are Termux and portable-fixture checks;
native PowerShell and desktop visual acceptance remain separate.

The workflow suite covers installed ownership, Copy/Migrate and undo, batch preflight, partial expansion, automatic Termux/desktop retention, exact saved preferences, Restore with unavailable sources, failed downloads and rollback after a preference-write failure. It also checks the Windows registration adapter with fixture values. The base font fixture owns its Dots checkout so app retention never writes into the developer checkout.

`python3 -B tools/test_font_directories.py` covers storage-only install/update, independent directory inventories, import/export, retained uninstall history, explicit activation, pins, scoped undo, stale manifests/collections/payloads, rollback after failed writes, frontend/completion parity and popup handoff. Its checkout, HOME/XDG roots and registry substitutes are test-owned. Windows lifecycle fixtures use POSIX-owned destinations on POSIX hosts; they do not establish native registration or visibility. `tools/test_profile_backend.py` additionally verifies DOTFONTS generation, namespace collisions, exports, checkout switching and reload.

`python3 -B tools/test_fonts_portable.py` creates a temporary Python environment
without pip and imports the checkout's Termux TTF through both public launchers.
Run it on Windows with `python` and set `DOTS_TEST_POWERSHELL` to the engine to
exercise. It checks the family, payload hash and repeated import in an owned library.

For generated TTF, CFF OpenType and variable-font fixtures and reference
comparisons, install `tools/requirements-fonts.txt` in the test environment. Run
`python3 -B tools/test_fonts.py` and `python3 -B tools/test_font_workflows.py` for owned font fixtures, provider responses,
archive/digest refusal, lifecycle drift, pins, retained versions, configuration
preservation, managed link/copy ownership and registry rollback.
`python3 -B tools/test_fonts_browser.py` uses private tmux clients for 40/80/120
column layouts, long-name glyph visibility and ordered copy/print/insertion.
It checks repeated Alt-I from foreground `nf`, retry after a clipboard failure
and large literal batches on a private server. Zsh tests in
`tools/test_config_completion.py` and `tools/test_completion_colors.py` check
argument replacement, cancellation and startup with real fzf-tab. Clipboard
providers and font caches are test-owned. Optional ImageMagick/Chafa checks
render a synthetic font.
`python3 -B tools/generate_fonts_commands.py --check` checks generated adapters.
Run file-platform checks before affected transaction/installation suites, then
Bash/native controller, completion and launcher tests sequentially. Native Windows
and visible app-font acceptance require separate evidence in [the fonts plan](../plans/fonts.md#evidence).

Run checks appropriate to the changed files from the existing checkout, using test-owned home, config, state and cache roots. Documentation changes require `python3 -B tools/verify_docs.py` and `git diff --check`.

The [Overkill parity record](../plans/overkill-parity.md) separates current native
Windows/WSL fixture results from live activation and Termux acceptance. Native
Windows tests must not treat `System32/bash.exe` as a POSIX test runtime: it is a
WSL interop entry. Run POSIX-only suites in an owned Linux checkout/snapshot.
Windows-created snapshots need Git-index LF contents and contained relative
links; do not rewrite the live checkout or initialize optional submodules.

`python3 -B tools/test_menu_projects.py ProjectHandoff` verifies project listing
purity, literal working directories, native engine selection, cancellation and
child status using stand-ins. `tools/test_theme_files.py` checks the additive
terminal schemes against bundled palette data and native connector destinations.
These checks do not open terminals or establish desktop rendering.

Testing must prove that `dots` protects user data, resolves specifications deterministically, behaves consistently across adapters, and remains fast on representative machines.

## System clipboard commands

Run `python3 -B tools/test_clipboard.py -v` for isolated `cpy`/`pst` checks. Fake providers own their clipboard files, HOME and XDG roots; the fixture PATH cannot reach real clipboard executables. Cases cover platform/session selection, missing tools, no retry after failure, timeouts, literal UTF-8, empty input, trailing newlines, argv/stdin, forced-style data, help/errors, current PATH precedence, direct/profile/symlinked launchers, stale checkout variables, Bash/Zsh/Fish execution and PowerShell stdin transport. Native PowerShell adapter cases run when the respective engines exist, against a test-owned clipboard substitute. These are not real desktop clipboard checks.

Also run the existing Todo planning clipboard regression and affected Fonts browser copy checks. Android app delivery and native Linux/WSL/Windows clipboard round-trips require separate acceptance with intentional sample text; never use the developer clipboard as an automated fixture.

## Shared shell utilities

Bookmark icon checks cover URL matching, shared and profile glyph overrides, icon suppression, and literal URL insertion. Run the bookmark case in `tools/test_style_config.py` for Config discovery and overrides. The bookmark and popup suites exercise the rendered listing, receipts, and real FZF rows.

For the browser command, run `python3 -B tools/test_www.py`, `tools/test_www_bookmarks.py`, `tools/test_www_completion.py` and `tools/test_www_popup.py` with the same Python interpreter. The tests use temporary Git remotes and bookmark files, recording browser providers, and private tmux clients. The popup test covers literal selection and cancellation at 40, 80 and 120 columns, plus inline FZF inside tmux. Run the bookmark case in `tools/test_completion_colors.py` for Zsh fzf-tab editor insertion. Live browser handoff is a separate native check. [Browser command acceptance](../plans/www.md)

Run `python3 -B tools/test_menu_launcher.py` for the `www` submenu and the main menu’s **bookmarks** picker shortcut. Exercise the current-directory action, URL and Google search prompts, bookmark picker, help and return navigation. Use recording openers to check literal prompt input. From **www → add bookmark**, check URL validation, the optional name and icon, and cancellation before saving. From **www → edit bookmark**, verify selection, prefilled fields, the saved result and its undo command on the originating client. Use test-owned catalogs for invalid URLs, cross-scope ambiguity, collisions, concurrent changes, no-op edits and byte-exact undo.

Run `python3 -B tools/test_common.py` for sourceable `bin/lib/common.sh` behavior in disposable Bash/Zsh homes. The suite covers literal PATH membership, idempotence, empty PATH, multiple source arguments, source status and side effects, running-shell module lookup, broken links, mkdir refusal/failure, single command execution, filename/dirname oracles, optional eza, raw data, case conversion, message policy and stubbed package queries. It also covers quiet loading, exact/repeated global array construction, independence from retired color globals, dirout policy for the shell helper and standalone script (including symlinked invocation and missing-renderer fallback), formatting, and spinner status, interruption, cleanup and trap preservation. It never reads the live package database. Missing interpreters are explicit skips. Also run shell syntax checks, `shellcheck -x bin/lib/common.sh`, the shell-init/dispatcher/Zsh suites below and the isolated Zsh PTY runner.

Use `python3 -B tools/bench_common.py --before /path/to/saved-helper.sh --samples 5 --iterations 100` to compare a saved pre-change source with current helpers; omit `--before` for current-only measurements. The saved helper must provide the utility API used by the benchmark; the pre-consolidation utility snapshot is also supported. The runner copies each source into owned runtime roots and retains source hashes, platform identity and every sample in the printed temporary directory. Warm batches measure utility loading, PATH membership, directory formatting, case conversion and single-file sourcing, including shell process startup. Run sequentially without other tests or builds. These are advisory microbenchmarks, not full startup or desktop-platform claims. Results and integration limits for the current change are recorded in [the common-helper plan](../plans/common-helpers.md).

## Shell initialization

Run `python -B tools/bench_powershell_profile.py` for one initial and ten warm fresh-process samples of the isolated lean profile and `-NoProfile`. Set `DOTS_TEST_POWERSHELL` to `pwsh` or `powershell` for either engine. Results include profile load, first prompt and process wall time. `--starship --integration /path/to/shell-integration_v7.ps1` additionally runs installed Starship against a synthetic configuration and a copied integration script; job discovery is stubbed, caches remain temporary, and no personal theme commands run. The baseline excludes PSReadLine; the Starship scenario includes its module initialization but uses redirected input, not keyboard/desktop rendering. Run sequentially, outside other tests/builds. Native terminal checks and the current evidence are recorded in the [profile plan](../plans/powershell-profile.md).

The shell-init suites also verify direct and linked startup, relative/absolute/chained links, symlinked parent directories, relocation, stale inherited checkout variables, working-directory preservation, and missing or cyclic links in test-owned roots. The native PowerShell runner includes capability-gated link tests; missing runtimes and unavailable link privileges are reported as skips.

Run `python3 -B tools/test_shell_init.py` for native emission/evaluation, literal quoting, common defaults, overrides, repeat initialization, nested shells, optional tools and native metadata. All runtime roots are disposable; private modules are synthetic, and no live startup files are sourced. The Xonsh interactive fixture uses a PTY and readline. Missing interpreters are explicit skips. Environment fixtures verify repeat initialization adds only the existing repository binary/script directories and does not insert the retired repository-local binary directory. Use `python3 -B tools/test_powershell_init.py` for native PowerShell acceptance, including on Windows without Bash or POSIX PTYs. It owns all runtime paths, parses the native sources, and evaluates both noninteractive initialization and the lean interactive body with redirected input. It checks repeated startup, prompt exit status, absent optional dependencies, generated-code failure, literal-path helper behavior and cleanup. It does not load personal modules or live profiles. Native Windows evidence remains separate from Unix or emitted-text checks.

The shared `tools/public_fixture.py` copier rebases repository symlinks into fixture roots and rejects external targets before copying. Run `python3 -B tools/test_public_fixture.py` for write-through isolation regressions.

Also run `python3 -B tools/test_bash_dots.py`, `python3 -B tools/test_zsh.py`, `python3 -B tools/zsh_interactive.py --samples 3`, shell syntax checks and ShellCheck. Existing theme checks cover preserved shell/theme behavior. Measure startup sequentially with `tools/zsh_fixture.py` against a retained public source snapshot, and initialization generation with `tools/bench_bash_dots.py`. Known baseline failures and measured results belong in the [focused plan](../plans/shell-init.md).

Gum automatic loading is covered by the shell-init and theme/workflow suites: interactive Bash/Zsh startup and reload, child exports, XDG paths with spaces/Unicode, HOME fallback, optional missing files, noninteractive exclusion and Zsh generation refresh. Publication and generated theme initialization continue to leave shell overrides unexecuted. Fixtures own all state roots; do not source live user startup or activate a live theme for these checks.

Run `python3 -B tools/test_shared_shells.py` for shared command, fallback, cancellation, reload and Bash prompt/theme contracts. `python3 -B tools/bash_interactive.py` exercises actual Bash prompt status, FZF Ctrl-R, Readline vi cursor transitions, Tab completion and reload stability with native tools in a disposable public fixture. The Bash fixture disables Atuin sync/update checks and substitutes private modules; it does not install tools or initialize real configuration. `tools/bash_fixture.py` provides the reusable public fixture. Retain the existing Zsh PTY runner for ZLE/FZF-tab acceptance. Use `python3 -B tools/bench_shared_shells.py --baseline /path/to/public-snapshot --samples 5` for sequential, alternating startup measurements against a retained public source tree. The baseline must include the public Bash and Zsh trees and their library/template dependencies; do not provide private snapshots. Evidence and startup comparisons are recorded in the [shared-shell plan](../plans/shared-shells.md).

The shared-shell unit fixture distinguishes integration-only `dots init bash` from the full public `shells/bash/.bashrc` entry point. Full-startup cases use owned completion prefixes and public Anodize completion, disable theme initialization and tmux autostart, and exercise tools only through owned stubs. They cover one-time successful activation, failure/retry, local overrides, prompt composition and the retired rbenv nonactivation boundary. Palette refresh uses a separate owned theme fixture.

## Tmux status and named sessions

Run `python3 -B tools/test_termux_title.py -v` for [drawer titles](termux.md#session-titles). It uses a disposable checkout, private PTYs and private tmux sockets to test Config inheritance, literal text, direct and wrapped clients, application changes, adaptive frames and multiple attachments. `python3 -B tools/test_shell_profile_hooks.py` covers plain shell ownership and `python3 -B tools/test_installation.py InstallationTests.test_termux_skill_preview_install_repeat_and_undo` checks the managed agent link. Real Android glyphs, drawer updates and toast visibility require a separate device check.

Run `python3 -B tools/test_termux_editor.py -v` with the optional Neovim configuration for active files, unnamed buffers, renames, draft basenames, owner cleanup, literal filenames, shell restoration and disabled or remote titles. Pair it with `python3 -B tools/test_codex_editor.py` for editor mode ownership and `python3 -B tools/test_codex_title.py` for thread field selection and Action Required omissions. The fixtures use minimal Neovim startup without personal plugins.

Run `python3 -B tools/test_android_status.py` for the Android-cluster boundary: Wi-Fi/data precedence, strict connectivity fields and a neutral muted unknown-network fallback, equal network widths, disabled-helper nonexecution, theme signal colors, unknown/stale states, quoting, suppressed stderr, unsafe/oversized/invalid output, concurrent deadlines and helper-descendant cleanup. Its integration case copies the real scripts and library, overriding only the copied provider-command boundary to test cache freshness, cold reads, permission gates, Wi-Fi/device failure suspension, expiry and explicit successful recovery. Unknown Wi-Fi is tested against active/inactive/unknown data; stale negative decisions stay visible, and device freshness remains independent of registered-cell signal. This also intercepts location's absolute `/system/bin/settings` path; PATH mocks alone are insufficient. All caches and provider processes are test-owned, and no Android permission API is accessed.

The tmux status suite renders the battery and daylight clock with stubbed helpers at 40/80/120 columns, including stable battery placement, day/night/unknown clock colors, bounded failures, repeated reloads, large tab inventories with clipped upper-row indicators and current-only lower badges, theme/config reloads and missing Python. Network helpers remain independently covered by the adapter suite above, while the shipped bar asserts zero calls to those helpers. Run `python3 -B androidots/tests/test_termux_status.py`, `python3 -B androidots/tests/test_termux_sessions.py`, and `python3 -B androidots/tests/test_termux_bar.py` for Androidots regressions. Theme/workflow publication tests preserve layout ownership and publish upper/lower/inactive/current and daylight semantic colors. Androidots tests additionally cover read-only volume commands, stream selection, rounding, cache validation, stale/failure recovery and completion candidates.

Run `python3 -B tools/test_tmux_status.py` for battery-to-tmux colors and the Termux tab adapter. Fixtures retain legacy split/compact contracts and add the upper-row tab strip, independent lower project/label-group numbers, singleton counts, per-client highlights and failure clearing. Native captures at 40/80/120 columns verify no session underlining, plain numbers/icons/spaces, adjacent `▕▏` with no extra cell, theme `background` on ordinary edges including the first cell, the Plan-ready foreground on both implementation alert edges, bold bright_foreground current names on selection_background, bold inactive numbers, padding around current and inactive windows, warning priority and alert fills and stable spacing on selection, hidden defaults, duplicate labels, literal names, native scrolling/mouse targets, modes, battery/clock placement, both layouts, reloads and old-theme fallbacks. All homes, providers and sockets are owned; tests never query actual Termux sessions or reload the live server.

Run `python3 -B tools/test_tmux_window_order.py -v` on private tmux servers for stable hierarchy order, focus during swaps, sparse indices, per-session links, stale selection and order changes, native alert deferral and retry, and swap guard cleanup.

Run `python3 -B tools/test_tmux_project_groups.py -v` for grouped native and custom rows. Check singleton and repeated directories, hidden names, separate number cells, project subdirectories, separate Git parent cells with and without parent windows, palette fallback and manual order. Private clients cover interleaved windows, selected and inactive heading colors, real header and window clicks, overflow, alerts, literal names, linked windows and stale membership. The same suite counts inventory launches across five linked windows and the quota check. A delayed-provider case holds inventory, quota and Git reads open, compares the complete styled row through repeated attention signals and checks the replacement values after release. Use `python3 -B tools/test_config_layout.py -v` to verify the visual upgrade of older jobs, preservation of explicit overrides and the number of marker and grouping expansions. Run `python3 -B tools/test_harness_indicators.py -v` for independent numeral styles, padding and per-harness color overrides. Check the single-window divider in the status and Plan views suites.

Run `python3 -B tools/test_tmux_workspaces.py -v` for picker-consistent project/label grouping, creation order among attached sessions, switching and sharing sessions, clearing both numbers when an older session detaches while preserving all three window indexes, default/multi/manual labels, alias and same-name-folder boundaries, group moves, derived project-count transitions and missing-count backfill, complete-inventory failure retention, no-op number writes, queued-worker budget isolation, managed identities, all-pane project transitions, configured/Git/worktree/same-basename roots, manual overrides, literal names, collision refusal, failed-observation retention, no-op updates, linked-window updates without unrelated metadata reads, startup adoption/reattachment, closure hooks and exact-client Prefix C/popup creation. Real Bash/Zsh prompts exercise directory notifications and status preservation. Sustained two-client captures cover different sessions with several windows, the same session, 40/80/120 columns, slow/failed providers and tab closure; a single successful frame is insufficient. Sampling waits for two identical observations of both rows 100 ms apart, independent of expected text, to avoid inspecting a redraw in progress; a stable missing row still fails. Lifecycle hooks must not leave a tmux output pager open. With floating pane support, check that the real Dots progress reader in another project leaves the workspace unchanged and a user float contributes its project. Verify one tmux inventory call for ordinary directories and literal handling of tabs and newlines. Measure format expansion and changed-directory notification costs in these owned fixtures. Native Termux results do not establish Linux/WSL or subjective device/font acceptance; native Windows has no tmux consumer.

Optionally run `DOTS_TEST_BATTERY_SOURCE="$HOME/repos/battery/battery" python3 -B tools/test_tmux_status.py` to copy that upstream script into the fixture and verify configured threshold boundaries and charging icons against a fake `termux-battery-status`. This opt-in reads source only; the test owns its battery configuration and Termux `PREFIX` as well as `PATH`, and mocks every API request. Adapter subprocess groups are terminated on timeout. Without the variable this integration is an explicit skip. No Android API call is made by tests.

`python3 -B tools/test_shared_shells.py` covers `t` in Bash/Zsh with stubbed tmux: exact default/custom names, inside/outside behavior, concurrent creation, failure propagation, invalid arguments and legacy-alias reload. `python3 -B tools/test_tmux_sessions.py` adds native Bash/Zsh PTY clients on a private socket, checking exact names against prefix collisions, create/attach/switch/reuse, spaces/Unicode/leading dashes, working directories and no nested clients. Repository-default coverage uses owned Git repositories and linked worktrees to verify root/nested invocation, inferred-name normalization, explicit overrides and root working directories; stubbed tests also cover missing Git and non-repository fallback. Also run the existing shell-init/shared-utility/dispatcher/Zsh suites, Bash/Zsh PTY runners, theme/workflow suites, `bash -n config/tmux/battery-status.sh`, shared-shell syntax checks and ShellCheck. Theme connector tests assert publication preserves user status layout. Native font appearance and live reload remain manual; no desktop or Windows acceptance is implied. See the [focused plan](../plans/tmux-status-and-sessions.md) for results and baseline limitations.

Run `python3 -B tools/test_codex_status.py -v` for the Codex window helper. Owned procfs fixtures cover wrapped foreground groups, exact process/terminal matching, stale titles, stop/exit races, duplicate linked panes, strict tokens, size/process limits, total deadlines and subprocess cleanup. Private native tmux servers run harmless Python sleepers named `codex`, never the real Codex CLI or API. Rendered captures cover Working/waiting/idle aggregation, explicit Waiting/Action Required fields versus idle/unknown titles and misleading Waiting substrings, within-pane waiting precedence and cross-pane Working precedence, idle/working/title transitions with the raw magenta Codex digit fallback and base theme `dark_foreground` digits, inactive waiting versus bold Working/current accent markers and independent bold bright_foreground current names on selection_background versus bold, dimmed inactive foreground Codex names and dark_foreground ordinary names, with dimming cleared for current/alert names, markers and padding, normal-weight idle `` for both named and unnamed Codex threads in light_foreground when selected and dark_foreground otherwise and accent working/waiting markers in one slot, with exactly one separator on numbered/numberless labels and no extra separator on marker-only labels, selected-window and red-warning name/number priority, restored edge styling, padding around adjacent inactive Working/waiting labels and stable padding on selection, alert text and edge colors, spacing at 40/80/120 columns, window-ID boundaries, missing-helper recovery, stopped/exited/dead panes and the non-Termux row. Synthetic titles check the name flag with both name fields, ID-only titles, linked panes, split-pane ownership and a failed title read. A background terminal wait shows one `` even during work. Generated-layout cases also cover the published cyan and dimmed light foreground number overrides, dark/light palettes, explicit empty open glyphs, automatic multi-project suppression across custom layouts and optional session lists, literal single-project `multi` names and missing metadata. Hidden-singleton captures also cover session-marker fallback, numbered and empty session labels, Unicode name clipping with reserved marker space, Gitmux dividers and state/failure/alert transitions in both layouts. Status-only fixtures disable workspace mutation hooks; workspace behavior is tested separately. All homes/config/state/cache/sockets are owned; native procfs reads only same-user process metadata and signals target fixture PIDs. Native cases skip when tmux or Linux/Termux procfs is unavailable. Native Windows has no tmux consumer; Termux evidence does not establish native Linux/WSL rendering.

Run `python3 -B tools/test_harness_indicators.py` and `python3 -B tools/test_config_layout.py` for idle and Plan focus colors, count padding, singleton placement, literal mode labels, wait spans and alert precedence. `tools/test_config_discovery.py`, `tools/test_config_completion.py`, `tools/test_config_list.py` and `tools/test_config_live.py` cover offline examples, typed keys, reset and publication. Use `tools/test_tmux_widgets.py` for timezone restoration and disabled Git host reads, and `tools/test_tmux_quota.py` for numeric foreground precedence.

### Dynamic tmux rows

The `test_visual_yank` case in `tools/test_tmux_agent_client.py` drives **Prefix** then `[`, visual selection, yank, cancellation and paste through an owned PTY. It compares exact workspace buffer bytes with decoded OSC 52 writes from direct and wrapped attachments. It checks repeated copies, multiline Unicode and literal shell text, the private display’s buffer limit and a terminal without clipboard support. Wrapped cases cover 40, 50, 80 and 120 columns. These checks stop at the terminal stream. Actual Android or desktop paste requires a separate device check.

Run `python3 -B tools/test_tmux_bar_control.py`, `python3 -B tools/test_tmux_agent_client.py`, `python3 -B tools/test_tmux_agent_rows.py` and `python3 -B tools/test_codex_title.py`. The private servers cover Git transitions, spinner frames, recovery when both the status poll and liveness check time out, client versus workspace ownership, row visibility, two client widths, resizing, copy mode, mouse targets, detach, final exit and literal title data. Renderer tests use synthetic Codex fields and foreground process fixtures at 40, 53, 80 and 120 columns. They verify a single title spinner beside the badge, positive subagent counts for a focused thread and deduplicated server totals, non-Codex session counts, section padding and unused cells through the last column, separator colors, editor ownership, quota fallback and clipped thread names. Toggle only the visible Plan footer with an unchanged `Ready` title. Verify both badge characters and the run state repaint together without another inventory or quota lookup on the fast path. Context tests cover zero, conversion from remaining space, all five rod ranges, two-cell clipping, three color transitions and separate glyph and number styles. Use `tools/test_config_layout.py` and `tools/test_config_values.py` for publication and overrides. Use `tools/test_codex_alerts.py` for isolated title setup, undo, identity collisions and observer behavior. Live clients and real hook delivery remain separate checks.

### Native Git status

Run `python3 -B tools/test_git_mux.py -v` and `python3 -B tools/test_tmux_mux.py -v`.
These cover the shared output contract, installed plugin when available,
verified submodule edges, bounded collection, cache retention and private
tmux clients at 40, 80 and 120 columns. Grow the diff and branch independently.
Verify that metrics move first, the branch moves only when necessary and
a wider client keeps its inline content. Exercise a submodule with an
unopened parent, quota changes and return to one Git cell. Check that focus reveals the child branch, that related child counts remain visible when space permits and that only the child label uses sapphire or cyan. Follow with `tools/test_config_live.py`,
`tools/test_config_layout.py`, `tools/test_tmux_bar_control.py` and the
external provider checks below. Keep timing runs separate from other suites.

With the optional plugin and Gitmux available, run
`python3 -B tools/bench_git_mux.py --native --runs 30`. The harness alternates
the actual host-enabled workers in clean, dirty and 3000-untracked-file
fixtures. It records first use, warm median and p95, Git trace starts,
standalone and Dots CLI costs, a nested checkout and edit-to-visible delays.
Bare Gitmux is a separate reference. The run without `--native` measures
legacy direct and screen timing. Git trace counts cover processes emitting
Git Trace2 events only. See [recorded results](../plans/git-mux.md).

### Gitmux status

Run `python3 -B tools/test_gitmux.py -v`; if gitmux is outside PATH, set `DOTS_TEST_GITMUX` to its absolute executable path. Consumer checks use disposable Git repositories and homes plus private inner/outer tmux servers. They cover clean/staged/modified/untracked/stashed/conflicted states, ahead/behind divergence, detached/unborn branches, long names, active-pane directory changes, literal shell punctuation/Unicode paths, missing tools/config, deadline retention/expiry, reserved Git placement, hidden labels, current-only session numbering, theme resets, clipping at 40/48/80/120 columns and mode coexistence. Git configuration and hooks are isolated. Native captures also check the Starship-style symbols, exact spacing, normal/bold fields, compact positive/negative line totals, omitted zero counts, one-sided metrics, muted stashes and separate ahead/behind versus conflict-colored divergence. Remote-icon fixtures cover native host selection and aliases, preferred and absent remotes, host placement beside the branch, narrow Git budgets, pane-directory changes and Git names containing pipes. Session label checks cover hidden names and literal colons. Provider fixtures cover independent missing tools, malformed/oversized metadata, unsafe glyphs and concurrent deadlines. Pure adapter tests ensure normalization only touches adjacent Dots-styled fields and leaves branch text and staged counts intact. The palette check renders every selectable palette through Bash and Python and compares the tmux includes, including overridden Git colors and `reset`.

Follow with `tools/test_file_operations.py`, `tools/test_files.py`, `tools/test_tmux_status.py`, `tools/test_tmux_keys.py` and the focused application-connector test in `tools/test_theme_workflow.py`. File-operation fixtures cover the actual home-file registry mapping, retained backup, undo and repeat-link idempotence. Native consumer checks skip explicitly when gitmux/tmux/Git are absent; palette checks remain available. Termux captures do not establish native Linux/WSL rendering or subjective font acceptance; native Windows has no tmux consumer.

## Operation progress

Run `python3 -B tools/test_progress.py` for isolated native Unix PTY coverage of Bash/Python progress. The suite checks `cli.spinner` frame order and wraparound with a forced progress mode. Run `python3 -B tools/test_common.py` for Bash and Zsh utility styles 20 and 21, byte-oriented locales and ASCII fallback. The bar cases check both ends at zero, partial and complete progress, the moving cell, width and color parity, and forced bar mode with profile settings. The progress suite owns home/config/state/cache roots and checks delayed/fast work, counted phases, nested rendering, output modes, color/icon policy, 40/80/120 columns, control-character labels, prompt suspension, child exit status, interruption, renderer failure and worker cleanup. Disposable file transactions verify progress during real apply and injected rollback; controller tests prohibit animation for JSON/dry-run paths. PTY tests require Bash and Python; Gum is unnecessary.

Run `python3 -B tools/test_progress_styles.py` for glyph validation, shared/profile inheritance, independent fg/bg/attribute spans, ASCII fallback, completion/browser discovery, reset, next-invocation saves without theme publication, and compiled Bash/Zsh preference invalidation with Python disabled on warm startup. Shared renderer tests compare full-width rows at 40/80/120 columns and extremely narrow widths, with activity truncation before the eight-cell current bar and separate configured bar segments.

Run `python3 -B tools/test_progress_sequences.py` for reserved equal shares, fixed denominators, monotonic measured work, opaque command/download separation, cancellation and recovery. Its private terminals change both width and height for Python, the Bash worker and the Bash/Zsh compatibility spinner. They force a stale-width paint and compare the command’s pane and scrollback before and after cleanup. Run `python3 -B tools/test_tmux_progress.py` for floating-pane ownership and lifetime. The Git package-publication fixture in `tools/test_pkgs_publish.py` compares every transcript row, including interior blanks, for 0, 1 and 24 ordinary selected files plus the package manifest. Run `python3 -B tools/test_termux_progress.py` on a device with the Termux APK, Android ART, Clang and JDK headers to exercise the installed emulator. Resize between bytes of a frame and inspect the resulting cells and transcript. The rotating upgrades in `tools/test_pkgs_integration.py` exercise both package launchers with fake managers, configured colors and a multiline package list. The on-device cases use a new emulator instance and leave the active Termux session alone. Run `python3 -B tools/test_progress_consumers.py` for finalization, rollback and cleanup-cancellation boundaries. Disabled colors prohibit SGR while allowing cursor controls needed to clear both rows.

Run the existing Bash, Git, files, browser, theme, picker, confirmation and isolated Anodize suites for integrations. Keep sequential Git/file benchmark intervals separate from tests. Native Termux PTY results do not establish native Windows, Linux or WSL acceptance. See [the focused plan](../plans/progress.md) for actual results and pre-existing suite failures.

For the [Bash/Zsh progress helpers](shell-utils.md#spinners-and-progress-bars),
`tools/test_common.py` checks full-width preset lists, fixed counts before `--exec`, usage, invalid input, literal argv,
alias behavior, exit status, signals and live rows. Use
`tools/test_completion_catalog.py` for the helper options and static Debug
metadata and `tools/test_completion_colors.py` for Zsh FZF-tab insertion and
descriptions. `tools/test_debug_demo.py` covers numeric and named selection,
all-preset paging, the combined `dots debug progress` pass, full spinner sequences and completed bars. The progress tests compare two-cell counting rods in Python, Bash and Zsh, including narrow rows and step numbers.

Run `python3 -B tools/test_debug_demo.py` for mock-only gallery output, shared-renderer use, static/JSON purity, duration/loop bounds, current preference overrides, Bash/native-controller parity, all six completion emitters and launcher handoff. Owned PTYs cover 40/80/120 columns, resize, loop interruption and clearing. No live manager, Git operation, alert or external provider is invoked. Native Windows PowerShell 5.1/7 and Linux/WSL visual checks remain separate acceptance gates.

## Yazi Plugin Bundle

From the standalone `dots.yazi` source checkout, run `lua test.lua`, `lua test-preview.lua`, `lua test-githead.lua`, `lua test-hover.lua`, `lua test-ls-colors.lua`, `python3 -B test-ls-colors.py`, `python3 -B test-native.py`, and `python3 -B test-preview-native.py`. Python runners belong to the source repository, not the installed package. Both native runners accept `--config-dir /path/to/dots/config/yazi` to validate a copied personal configuration. The Lua fixtures check dispatcher forwarding, setup order, pane restoration, combined Git refresh/stale-result rejection, remote metadata validation and helper failure fallbacks, independent ownership/branch colors and command-free redraws, hover layout, independent style sources/overrides/visibility, configuration precedence, independently colored target directory/basename spans with preserved fitting, and style isolation, and LS_COLORS parsing/matching/reset/fallback behavior. The GNU ls oracle runner compares disposable filesystem fixtures; unavailable native hard links are explicitly skipped while Lua metadata fixtures cover that branch. The native Unix PTY runner copies the repository's Yazi config into temporary home/config/state/cache/data/runtime roots, isolates the DDS socket directory and Git configuration, and installs only the combined plugin plus a test probe. It requires Python, Git, git-it, and Yazi. The copied live hover configuration is exercised directly, so hardcoded color overrides cannot mask a configuration regression. Additional temporary getter checks verify native override/reset semantics and disabled-color fallback before restoring that getter. It exercises Git callbacks/fetching, local remote host/ownership fixtures through installed git-it (GitHub, GitLab, Bitbucket, unknown hosts, no remote, aliases and nested owner namespaces), distinct module state, project save/load/last/delete/delete-all and merge event dispatch, folder sorting, pane shortcuts, ANSI/indexed/RGB style values, separate symlink/target header styles, unchanged symlink listing colors, reset-background preview spacing, filled cursor caps, native-style fallback, icon inheritance/overrides, directory-prefix styling, and 40/80/160-column redraws.

For `githead.hide_in_tmux`, also run `python3 -B test-githead-native.py --config-dir /path/to/dots/config/yazi` from the standalone source. It checks the copied configuration in a private tmux server and an ordinary PTY, with explicit opt-out, zero hidden-header width, suppressed header queries, retained file-list Git fetching, live theme refresh and 40/80/120-column redraws. Lua fixtures cover absent/empty/populated `TMUX`, defaults, queued results and hidden cached state. The runner requires tmux, Yazi/ya, Git and Python, stubs git-it, and owns every home/config/state/cache/runtime root. The general native runner clears inherited tmux variables for its ordinary visible-header checks.

Preview acceptance covers platform/list overrides, renderer fallbacks/deadlines/output limits, literal arguments, image caching, Alt+m, per-tab identity/reordering/closure, stale-result rejection, scrolling and 40/80/120-column resize behavior. Preview tests own an explicit image cache as well as HOME/XDG/TMPDIR/DDS roots. mdcat, Bat and Chafa run natively; Glow/Rich use command fixtures when unavailable. The package and live-theme regressions remain in the standalone testing guide. After a package upgrade, run `python3 -B tools/check_yazi_bundle.py --source /path/to/dots.yazi`.

Native verification covers Termux with Yazi 26.9.1. Windows paths in Lua fixtures are simulated; no native Windows or desktop Linux claim follows. Redraw checks catch runtime errors but do not prove pixel-perfect visual equivalence. See the [plugin README](../config/yazi/plugins/dots.yazi/README.md#verification) and [focused plan](../plans/yazi-plugin-consolidation.md) for evidence and boundaries. The [remote metadata plan](../plans/yazi-githead-remote.md) records the optional helper integration.

## Bash Command Framework

Configurable help spans have focused runners `python3 -B tools/test_help_presentation.py` and `python3 -B tools/test_help_adapters.py`. They cover exact token classification, explicit inline references, literal/Unicode arguments, values after `--`, parser stdout/stderr color policy, configured roles across standalone/bundled consumers, addressed theme backgrounds and preserved plain text. Extend these with the Bash/native CLI and affected family help regressions. The Config-value/style suites cover tagline validation/hiding/inheritance, Config previews/completion and no-publication activation, including compiled Bash/Zsh startup invalidation. Use owned 40/80/120-column terminals and light/dark palettes, compare exact machine outputs under forced color, and keep native Windows/Linux/WSL acceptance distinct from Termux fixtures. See the [help follow-up](../plans/usage-help.md#configurable-help-follow-up) for saved goals and evidence.

Root-help regressions cover all four entry forms, real and implicit top-level groups, hidden-only groups and hidden parent summaries, empty external catalogs, descendant metadata/collision failures, unchanged full inventory/contextual help and deep completion. The native CLI suite covers the same projection; its PowerShell root-help case runs without Python on PATH when an engine is available. Presentation and native acceptance evidence is recorded in the [root-help plan](../plans/usage-help.md).

Run `python3 -B tools/test_bash_dots.py` for disposable routing/metadata/output and
native Bash/Zsh/Fish completion tests. All three shells are required; missing
interpreters must be installed by the owner, not silently skipped. The suite
includes real controlling-terminal Tab presses and live command additions.
`tools/bash_dots_pty.py` provides the owned-terminal helper. Use
`shellcheck bin/dots lib/dots/*.bash lib/dots/completion/bash` plus `bash -n`,
`zsh -dfn`, and `fish --no-config -n` for the corresponding sources.

`python3 -B tools/bench_bash_dots.py --samples 20` measures help, directory lookup,
dispatch, discovery, completion, and adapter registration in owned roots. Catalog
sizes are 0/100/1,000 additional commands plus one dispatch probe. It keeps raw
samples in the printed temporary directory. Run timing sequentially, without other
tests competing for the device. These advisory measurements are not CI/native
coverage for other platforms. Also run `python3 -B tools/test_zsh.py` and
`python3 -B tools/zsh_interactive.py --samples 3` when changing integration; the
latter exercises dots completion with the copied public FZF-tab setup, including
aligned command/option labels alongside descriptions and literal insertion.

## Shared menu support

`python3 -B tools/test_keys_weather_styles.py` checks the actual Keys category/mode and Weather main/Location/Units renderers against shared and per-entry colors, backgrounds, attributes, icon-role precedence, empty glyphs, profile inheritance/reset, Config discovery/edit/explain/popup/completion, and final fit-width alignment. Its private two-client Termux/FZF matrix exercises all five selectors at 40/80/120 columns, including a 12-row terminal and light/dark backgrounds, without weather acquisition or binding execution. Pair it with the Keys/browser/defaults, Weather/browser, shared menu/launcher and affected style/config suites for interaction and data contracts. Native Linux/WSL and Windows PowerShell 5.1/7 terminal acceptance remains separate.

Run `python3 -B tools/test_menu_launcher.py` for the family launcher and Prefix m/s. Portable checks cover the exact root order, family argument arrays and terminal kinds, static descriptions, nonexecuting JSON/print/help/completion, native Windows availability, unavailable actions, longest-prefix routing, Back/help/query preservation and session outcomes. Private two-client tmux tests exercise the actual shortcut lines, quiet Escape/Ctrl-C, exact-client session switching, key mode controls, session cancellation and current-session success, 40/80/120-column root/family/nested breadcrumb prompts, F1 help, Back with no matches, and a long harmless report with scrolling/search, failure status and literal cwd. Git checks cover the fixed nested mappings, missing Git, both publish actions passing `--all` without `--yes`, exact arguments through Bash and native Windows command builders, and the sync preview/confirmation gate. A harmless native sync stand-in verifies preview closure, default Cancel and explicit Sync without touching a real repository. Existing key/browser/IPC suites must also pass when changing child-context integration.

Run `python3 -B tools/test_menu_pager.py` for one-time complete stdout/stderr capture, original command status, environment/argv/cwd preservation, empty output, private permissions and cleanup, safe less/FZF invocation, native fallback search and popup closure after command completion. Sizing checks cover short/empty/failed/long output, ANSI, tabs, wide and combining characters, and wrapping. Private native probes measure the actual reader terminal at 40/80/120 client columns, capped long reports, FZF controls, loading cancellation and the document-selection-to-reader handoff. Command status and normal review dismissal are checked separately. Reader checks cover `q`/Escape dismissal, Ctrl-C cancellation, restored terminal modes, and the isolated native Windows key source. Native reader tests also verify all three private-use glyph ranges reach the terminal as UTF-8 outside tmux and inside an isolated popup, without `<U+…>` replacements, while ordinary control characters remain escaped. Printed/JSON titles and delegated picker prompts remain covered independently of launcher prompts. Wiki tests verify that only interactive browsing pages its selected document. No test executes real Git sync/publish or file/theme/Anodize mutations or loads personal tmux configuration.

Run `python3 -B tools/test_menu_sessions.py` for `dots menu tmux sessions`. Portable checks cover typed/filterable JSON, redirected nonexecution, missing tools, native Windows refusal without WSL, no-server versus real failures, inherited context, stale server/session identities, literal attach arguments, exit statuses and both frontends' help/completion without tool execution. Native tests own private servers and PTYs: two clients sharing a session, explicit-client switching, current-session no-op, ambiguous/stale clients, similar names, leading dashes, Unicode and shell punctuation, Escape/Ctrl-C, an empty running server and outside attachment to an isolated default socket. Tmux rejects control characters in session names; portable records exercise their inert display/data handling. The existing `tools/test_tmux_sessions.py` covers the separate shared-shell `t` helper.

Run `python3 -B tools/test_menu_projects.py` for shallow discovery, optional project configuration, association precedence/ambiguity, project ordering, session counts, row-event validation, semantic/plain rows, name validation and mocked Termux arguments/failures. Private two-client tmux tests cover literal Unicode/punctuation directories, create/rename/collision, stale/delete/current-session behavior, default-Cancel deletion, inactive and multi-session projects, Alt shortcuts, query restoration and 40/80/120-column popups. The suite also verifies managed creation without a name prompt, literal project names, legacy Termux marker precedence, exactly-once session coverage, Alt-H return/cancellation with empty searches and pending submenu actions, compact colored previews, home paths, actual preview geometry and adjacent session rows at 53 columns, bounded adapter probes, fallback before creation and no retry after launch failure. New Android tabs are never launched by automated tests; separately authorized device smoke evidence belongs in the [popup-menu plan](../plans/popup-menus.md). Existing session tests also cover explicitly starting a test-owned default server.

Run `python3 -B tools/test_menus.py` for the internal menu library. Portable tests cover schema/filtering, undecorated JSON, printed/noninteractive nonexecution, display-cell sizing and wrapping at 40/80/120 columns, published light/dark palette selection and color/icon preferences, escaped labels, unavailable/empty results, literal argv, private request cleanup and status preservation. Native-shell argument fixtures cover PowerShell preview setup and frontend selection without claiming Windows runtime evidence.

Native POSIX cases use test-owned roots, private tmux servers and two PTY clients on one session. They exercise FZF selection and Escape/Ctrl-C, exact client routing and dimensions, actual 40/80/120-column chooser opening/closing, ambiguous/stale client refusal, literal arguments/cwd/environment through the terminal host, retained static results and host cancellation. A completed child exit of 129 stays 129; a popup hangup before any child result is cancellation. Missing tmux/FZF skips these cases; they never load personal tmux configuration or touch live sessions. Tests retain Termux's inherited `LD_PRELOAD`.

When changing the scoped `RichSelector` options, also run the relevant file/theme/key picker regressions sequentially. The menu library is not loaded by startup or ordinary dispatch. The [menu plan](../plans/popup-menus.md#g4-launcher-and-shortcuts) records measured launcher-opening times; those local measurements do not establish desktop performance. Actual native Linux, WSL, PowerShell 5.1/7 FZF keyboard/rendering and human light/dark font review remain separate acceptance checks. See [goals and evidence](../plans/popup-menus.md).

## Keybinding browser and tmux reference

Use the shipped popup preferences with a private 50×23 tmux client. In `tools/test_tmux_keys.py`, exercise Prefix → ? through the binding list and preview, including All, the previous pane-only shortcut and an 80×18 client. In `tools/test_menu_launcher.py`, launch from both clients sharing one session and resize each during Alt-M. Check that only the invoking client shows the menu, list and mode picker. The matrix includes 40×12 and 120×30. In `tools/test_keys_browser.py`, check every category against the same snapshot, explicit and automatic sizing, changed dimensions after Alt-M and stale-client refusal. Keep the 80×24 process fallback distinct from the client size.

Run `python3 -B tools/test_keys.py`, `python3 -B tools/test_keys_defaults.py`, `python3 -B tools/test_tmux_keys.py`, `python3 -B tools/test_zsh_keys.py`, and `python3 -B tools/test_keys_zle.py` sequentially. The suites cover category/app navigation, content-sized menus, 99% popups, 45% previews, field styling, caller snapshots across menu selections, notation, inert parsing, native caller capture, live/configured precedence, Neovim buffer overrides, metadata/completion, defaults/coverage, missing FZF, popup argv, exact JSON, 40/80/120-column rendering and a real FZF popup in a private tmux server. The defaults suite checks pinned inventory completeness, Yazi replacement/prepend/append semantics, Codex action remaps, unbinding, alternatives, leader chords, global fallback, malformed/oversized files, native home paths, both controller surfaces, and offline collection without application execution. ZLE acceptance copies installed public plugins into an owned home; it tests both Backspace encodings, substring-history matching and deduplication, CSI/SS3 arrows, normal-mode `j`/`k`, multiline results, mocked clipboard widgets, prompt color refresh, FZF/Tab ownership, and repeated reloads. No downloads or real clipboard operations occur. The focused Zsh keys suite also checks missing plugins, native cursor fallback, palette fallback, browser parsing and environment provenance. Unavailable optional engines/plugins are skipped explicitly.

Follow with dispatcher, native-controller, shell-environment and Zsh regressions. Use `bash -n`/`zsh -n` for the native adapter, ShellCheck for the Bash-compatible files, and StyLua for the Neovim bridge. Measure interactive startup with and without the adapter in alternating warm owned fixtures. Never run personal startup, live tmux servers or LazyVim plugin installation as a test. Native Windows PowerShell and device-specific keyboard acceptance remain separate. See [the focused plan](../plans/keys.md).

Run `python3 -B tools/test_keys_ipc.py` for the private Zsh capture transport.
Owned ZLE sessions cover fresh bindings, mode/buffer/cursor/status preservation,
busy and wrong-pane requests, reload/nesting/exit cleanup, ambiguous responders,
concurrent clients and unsafe runtime paths. Transport fixtures cover framing,
payload limits, wrong identities, worker/client deadlines, caller precedence and
visible coverage at 40/80/120 columns. `tools/test_tmux_keys.py` additionally opens
the actual source-pane Zsh popup and checks cancellation preserves a partly typed
command. Run the existing key-browser, shell-environment and focused startup/ZLE
regressions, plus sequential startup measurements. Native Linux/WSL and actual
keyboard acceptance remain separate from Termux fixtures.

Run `python3 -B tools/test_keys_browser.py` for aligned columns and Unicode ellipsis, conditional app/mode labels, orange mode colors, compact prompts and mode menus, preview ordering/wrapping, counted categories with zero-app hiding, one snapshot, stable identities and temporary cleanup. Native FZF PTYs exercise unknown initial modes, repeated mode selection, chooser Escape and retained binding queries at 40/80/120 columns. Native PowerShell preview acceptance skips when no engine is available; command construction alone is not Windows runtime evidence. Also run the existing key, tmux, IPC, shared-menu/launcher, resource and file/theme picker suites sequentially to verify shared defaults.

## Existing Zsh Configuration

Run `python3 -B tools/test_zsh_history_records.py`,
`python3 -B tools/test_zsh_history_storage.py` and
`python3 -B tools/test_zsh_history_cli.py` for synthetic history format,
private transaction, recovery, shell sharing, masked review and completion
checks. The Zsh round trips and two-shell tests need POSIX Zsh. Windows
capability simulation does not establish native PowerShell acceptance.

`python3 -B tools/test_zsh.py` checks the shell configuration in owned temporary roots. `python3 -B tools/zsh_fixture.py --samples 10` measures isolated startup; `python3 -B tools/zsh_interactive.py --samples 5` exercises native PTY interaction, reloads, and input-ready timing using copied public plugins and synthetic private modules. No dependencies are installed and fixture Git refuses remote operations. The [Zsh guide](../shells/zsh/README.md) specifies prerequisites and evidence limits; the [focused plan](../plans/zsh-startup.md) records results.

Run `python3 -B tools/test_zsh_plugins.py` on POSIX for first-use acquisition. Its temporary Zsh PTYs check native first completion and history keys, immediate editing, delayed activation and reload. Isolated Git and release-provider fixtures exercise deduplication, interruption, deadlines, platform selection, retained update identity, non-replacement and explicit retry.

Default-engine Deja acceptance uses `python3 -B tools/test_deja.py --binary /path/to/deja --plugin /path/to/deja.plugin.zsh`. It requires the same public plugins plus explicitly supplied, reviewed Deja inputs, copies them into owned roots, leaves the selector unset to test default activation, seeds synthetic history, and owns/stops its daemon. General Zsh timing/PTY fixtures explicitly select autosuggestions so they do not require a Deja binary. It checks real right-arrow acceptance, vi transitions, Tab completion, highlighting configuration, reload stability, and sequential warm engine timings. The ordinary Zsh suite tests selector defaults, fallbacks, load failures and overrides without Deja. Preserve Termux's `LD_PRELOAD` when invoking these runners. See the [trial evidence](../plans/deja-trial.md); these checks do not establish other native platforms or visual palette accuracy.

## Yazi Symlink Component

From `config/yazi/plugins/dots-symlink.yazi`, run `lua test.lua` for isolated layout checks. The fixtures cover changing width budgets, whole-directory shortening, independent caps, colors, root separators, empty directories, and simulated Windows paths. The Lua text adapter approximates terminal widths; it does not establish native rendering or Windows support. See the [plugin guide](../config/yazi/plugins/dots.yazi/README.md).

## Documentation Verification

Run `python3 -B tools/verify_docs.py` for relative links and `python3 -B tools/test_verify_docs.py` for checker regressions. The checker uses only Python and works in parent-only checkouts without optional submodules. It covers README, AGENTS, guides, docs and plans.

Documentation changes require:

- `git diff --check`.
- Relative Markdown link validation.
- Search for stale proposed/implemented status labels.
- Search for renamed commands and paths.
- Confirmation that README examples only show implemented safe behavior.
- A README relevance review under the [root README policy](../agents/guides/documentation.md#root-readme-policy), including logo/link checks and retained canonical coverage when shortening it. This is a documentation review, not an automated word-count gate.

Once command metadata generation exists, CI should regenerate output and fail on a dirty diff.

## Platform Evidence

For manual checks that CI cannot reproduce, record:

- Date.
- Platform and version.
- Architecture.
- Filesystem location/type.
- CLI revision and build mode.
- Command or test case.
- Result and observed limitation.

Do not upgrade a support-matrix status based on an undocumented one-off success.

## Development Worktree Lifecycle Tests

`python3 -B tools/test_worktree_lifecycle.py` runs isolated development-helper tests without package changes, network requests or live-home mutations. It covers eligible removal, preview/fetch refusal, staged/modified/untracked/ignored/empty local content, unmerged and freshly merged heads, registration/identity/capacity, active/uncertain use, original/session/helper/live paths and Git refusal. Portable removal tests inject an idle process snapshot; native Unix tests check a disposable live child and eligible removal when process inspection is available. Native Windows process inspection/removal is deferred and fails closed; Windows symlink privilege is never enabled for tests. The [worktree lifecycle workflow](../.github/workflows/worktree-lifecycle.yml) runs this suite and a latest-commit whitespace check on Linux and Windows for pushes and pull requests targeting `main` that change the helper, its test script or its workflow. The separate [repository checks workflow](../.github/workflows/repository-checks.yml) runs documentation and wiki-generation regressions, source-only wiki validation, relative-link validation and the same whitespace check on both platforms when manually dispatched during the [development pause](#hosted-ci-during-platform-development). Documentation-only changes do not run lifecycle tests. See [the lifecycle guide](../agents/guides/worktrees.md) for optional use, metadata and deliberate cleanup triggers.

Lifecycle review regressions verify preview/apply retain native FIFO and filesystem socket fixtures where supported, and that a fresh remote-main fetch ignores an additional configured recovery-branch mapping while preserving every local branch. Device/unknown modes and metadata denial use injected `lstat` results; they do not establish native device-node coverage. Native Windows FIFO/socket fixtures are unavailable and skipped. Positive portable removal still injects an idle process snapshot; native process coverage remains separate.

## Shared Themes

`python3 -B tools/test_pywal_scheme.py` checks the generated Pywal JSON against the Dots palette in both renderers. `python3 -B tools/test_pywal_plugin.py` exercises publication and retries with a recording Wal executable, plus real Pywal template rendering when installed. Run the suites sequentially on Termux. [Pywal export and import](themes.md#pywal-template-export)

On native Windows, `python -B tools/test_native_cli.py NativeCLI.test_powershell_refresh_runs_plugin_on_unchanged_generation` checks a refresh through PowerShell 5.1 and 7 using a recording Wal command. Actual Pywal rendering on Windows, Linux and WSL requires a separate check with the platform's installed executable.

The shared-theme suite also verifies current-theme Bash/Zsh color arrays against resolved colors, derived RGB/ANSI/metrics, native extras, generic and pywal palettes, fixed-flavor compatibility, stale-name cleanup and reserved-name publication refusal.

Run `python3 -B tools/test_themes.py` for palette validation, all-flavor
initialization and key coverage, cache invalidation, command/completion contracts,
publication idempotence, lock contention, injected durability failures, SIGKILL
recovery, drift refusal, Zsh prompt refresh, and Neovim focus integration. All
mutable roots and executed official commands are copied into disposable fixtures.
The Neovim tests copy the local Anodize.nvim public runtime from
`ANODIZE_NVIM_DIR` or `~/repos/Anodize.nvim`; absent sources report a skip.
They never run live LazyVim startup or download dependencies. Coverage includes
all 17 native variants, generic themes, raw compatibility helpers, light/dark,
focus/manual reload, invalid-update retention and manual colorscheme gating.
Native family plugins are not required by these editor fixtures.
Run `python3 -B tools/test_theme_color_views.py` for color-space reference
vectors, ordered shared and native records, Bash and native CLI parity, shell
assignment safety, malformed batches, Config inheritance and reset. The theme
suite checks every fixed Catppuccin flavor against its source hex values and
the 14-key format set. `tools/test_file_colors.py` covers the separate reports
and terminal widths. `tools/test_theme_picker.py` covers review and cancellation.

Run `python3 -B tools/bench_themes.py --samples 10` for isolated cold/warm
initialization for Catppuccin/TokyoNight, unchanged Zsh prompt checks and minimal
Neovim startup (Anodize standalone and the shared Dots startup bridge). An optional
`--baseline-script /path/to/preserved/catppuccin` compares the former implementation
in a separate owned cache. Measurements are sequential, retained in a temporary
JSON artifact, and do not establish full LazyVim startup performance.

This change also requires the Bash dispatcher suite, Zsh suite, real Zsh/FZF-tab
PTY acceptance, Bash/Zsh syntax checks, ShellCheck, StyLua, and documentation links.
Native Termux tests do not establish WSL/Linux/MSYS/Windows execution or power-loss
recovery guarantees.

### Shared discovery refactor

The [shared discovery plan](../plans/theme-discovery.md) records the behavior-preserving extraction into `lib/dots/themes/discovery.bash`. `tools/test_themes.py` includes inert-source, current/native-ID parity, cleared-result, alternate checkout root and bundled/user discovery fixtures. Tests retain the distinction between validated/deduplicated listing and literal completion hints, including invalid and duplicate names, symlink/broken palettes and next-request freshness across Bash/Zsh/Fish. Workflow inventory/count checks derive their expectations from fixture data rather than a hardcoded theme count; the accent assertion compares the source palette. Native Termux verification, benchmark evidence and pre-existing Neovim deadline/Markdown-link limitations are recorded in the plan. No test runner or platform claim is added.

## Unified Theme CLI

The [migration plan](../plans/theme-cli.md) and [decision 0012](decisions/0012-unified-theme-cli.md) consolidate the live interface under `dots theme`. `python3 -B tools/test_themes.py` now checks removed plural routes, full-ID validation, native family/flavor discovery, semantic/native color collisions, undecorated scalar values, generic palettes, contextual completion, and preserved helper APIs alongside the existing state/recovery and editor tests. No live theme is selected by verification.

On native Termux Android/ARM64, 2026-09-29, the unified theme suite passed 27 tests, Bash dispatcher 23, theme picker 14, local theme plugins 20, file operations 21, Anodize Neovim bridge 5, and Anodize completion/manual integration 4. `tools/verify_anodize.py check` passed Go tests/vet and all 17 CLI integration tests. Shell initialization passed 17 tests with two PowerShell cases skipped. Targeted tests also passed after final color-name validation and silent `has_theme` error handling adjustments.

Changed palette views were exercised and reviewed in native PTYs at 40/80/120 columns. Tests cover forced/disabled/automatic color, `NO_COLOR`, `TERM=dumb`, native color formats, and redirected values. Bash/Zsh/Fish dispatcher Tab tests passed. Syntax, targeted StyLua, focused ShellCheck with existing core diagnostic exclusions, and diff whitespace checks passed. Native desktop and Windows behavior was not verified.

The workflow suite passed 12/14 with its two pre-existing 33-versus-34 theme-count assertions. Zsh passed 15/17 with its two pre-existing alias expectations. The broader Zsh/FZF-tab PTY run reached the completion/history checks but failed its diagnostic gate because reload invokes missing `box`; the saved pre-migration source reproduces that failure. The repository-wide Markdown gate still fails the pre-existing `docs/testing.md` link to the removed `config/yazi/plugins/dots-symlink.yazi/README.md`; the full relative-link audit found no newly broken links. These failures were retained rather than weakening acceptance or changing unrelated behavior.

`tools/bench_themes.py --samples 3` completed before and after the migration, sequentially in owned roots. All later timings, including unchanged editor/helper controls, were slower, so these snapshots do not establish a regression attributable to this change. A follow-up alternating comparison of the original plural init parser and unified init against one fixture generation and the current shared engine measured 29.24 ms versus 30.86 ms warm medians over 20 samples each. The observed difference was approximately 1.62 ms; no scanning or subprocess was added to the unchanged prompt path. Measurements are advisory mobile-device evidence, not a cross-platform performance guarantee.

## Files Catalog and Omarchy-Style Themes

Run the focused suites from the parent checkout:

```bash
python3 -B tools/test_files.py
python3 -B tools/test_theme_workflow.py
python3 -B tools/test_themes.py
python3 -B tools/test_bash_dots.py
```

The file suite covers read-only observation, unavailable sources, exact/nested
ownership conflicts, broken links, metadata round trips/idempotence/refusal,
static help/completion and journaled config-link migration/rollback/drift. Fixtures
include spaces, Unicode, leading-dash filenames and missing target parents.
The workflow suite covers all 33 flat selections, personal template precedence,
failed-render atomicity, generic Neovim highlights, semantic cache invalidation,
connector backup/recovery, all application connector paths, native tmux relative
include loading through an owned socket, staged-link interruption, local Git install/update/remove,
dirty refusal and data nonexecution. Theme fixtures explicitly isolate TMUX_TMPDIR;
the native tmux test starts and stops only its own server. Android, Wayland and X11 wallpaper adapters are
fake executables: their argument/failure contracts are tested, not actual rendering.

`python3 -B tools/test_file_themes.py` covers generated Vivid/FSH connectors,
backup/rollback, refusal, idempotence and override refresh; native Vivid colors
across dark/light/generic palettes; Zsh cache invalidation and fallback; and real
FSH highlighting, nested syntax, overlays and last-good session fallback. Native
FSH startup checks cover saved `njen` migration, compiled-code invalidation,
private backups (including symlinks), unchanged reloads, directory refusal and
injected replacement failure. A fresh plugin-only shell must load Dots and report
it on both `fast-theme --show` lines before any Dots hook. It uses
owned roots and a copied installed FSH plugin with network bootstrap disabled.
The public Zsh fixture excludes the live Vivid connector while retaining its refusal
of other links escaping the public repository. Native dependency checks skip when
unavailable. Run alongside the theme/workflow
and Zsh suites, plus the isolated Zsh startup and PTY runners for adapter changes.

The Vivid tests also use `tools/vivid_fixture.py` to enforce the older scalar-only
font-style grammar and exercise unknown-version compatibility. These fixtures
cover complete core/explicit-suffix attributes, modern combined categories,
custom-template refusal and unchanged publications. Installation tests cover
fresh FSH publication with legacy Vivid behavior, the captured compatibility
notice, plain JSON diagnostics under forced color, repeat setup and receipt
preservation after a template failure. Version-probe and absent-tool cases live
in `tools/test_file_colors.py`. Fixture evidence is separate from tests using an
installed Vivid binary and does not establish native WSL execution.

The workflow suite checks Codex's shared plist across bundled palettes, byte
identity with Yazi's syntax artifact, default/custom homes, absent directories,
control-character/path refusal, personal/bundled overrides, unchanged refresh,
connector backups, rollback, staged interruption and drift. Codex settings are
asserted unchanged. Native Codex picker checks must use a disposable home without
real credentials or model requests; an XML parse alone is not native loader proof.
The existing Neovim `tests/codex_colors.lua` probe uses `nvim -u NONE -i NONE`
and a test-owned PTY child rather than live LazyVim or Codex. See the
[Codex theme plan](../plans/codex-theme.md) for native loader evidence and limits.

The workflow suite checks Claude Code theme rendering across selectable palettes,
custom config paths, override precedence, unchanged refresh and rollback. The
[Claude Code theme plan](../plans/claude-code-theme.md) records native watcher evidence.

The workflow suite also checks Pi JSON rendering, light/dark selection, custom agent
paths, optional absent directories, template/override refresh, connector backups,
rollback and directory refusal. Set `PI_THEME_MODULE` to an installed Pi package's
`dist/modes/interactive/theme/theme.js` to enable its optional native loader/hot-reload
test (requires Node). It imports only the theme module with a disposable agent directory;
it never starts live Pi or loads user settings/extensions. Without that path it reports
a skip. The completion regression reproduces a Nord → Latte prompt refresh and verifies
that Zsh/fzf-tab's `list-colors` style follows `LS_COLORS`, preserving exit status and
literal values. Run the existing Zsh PTY suite for interactive plugin acceptance.

On native Termux, 2026-09-23, these suites passed 7 + 10 + 23 + 22 tests (62 total).
All native-family Neovim fixture cases ran using available public plugin sources.
ShellCheck, targeted StyLua, Bash syntax, route metadata, relative Markdown links
and parent/child `git diff --check` passed. No live theme, wallpaper, editor startup,
plugin installation or remote theme download was used for verification.

The separate `tools/test_zsh.py` suite passed 15/17. Its two `ll == 'ls -la'`
expectations fail identically against an exported HEAD baseline: the unchanged
alias source only defines `ll` in its eza branch. This pre-existing discrepancy is
retained rather than changing unrelated shell behavior in this task. Isolated PTY
acceptance passed reload equality (hooks, fzf options, fpath and keys), Tab/FZF-tab,
directory completion and history picker checks. Its first timing interval overlapped
a separate test, so those PTY timings are not used as performance evidence below.
Native desktop application reload/rendering, WSL and native Windows remain unverified.

On 2026-09-28, the FZF/Hilbish template follow-up passed all 23 shared-theme tests
and 23 Bash dispatcher tests. The expanded workflow suite passed 12/14, including
three new tests for published FZF colors in Bash/Zsh/Fish, idempotent reload,
personal/bundled overrides, fingerprint refresh, malformed/injected FZF input
refusal, and Gum Lua rendering without publication-time execution. Its two
failures still expect 33 themes while the current catalog contains 34. Zsh passed
15/17 with the two alias expectations described above. All four failures were
reproduced against original HEAD code in disposable fixtures.

Installed FZF 0.74.4 accepted the generated color list, and Gum 2.0.0 rendered the
expected colors using assignments captured through a Lua `os.setenv` test double.
All 116 Gum mappings were preserved. Hilbish is unavailable locally: this verifies
Lua syntax/assignments and Gum rendering, not native Hilbish execution. Shell
syntax checks, focused ShellCheck (with existing core diagnostic exclusions),
relative documentation links and whitespace checks passed. Isolated Zsh startup
and PTY checks passed, including equal hooks/FZF options/fpath/keys after reload,
Tab/FZF-tab, directory completion and history selection. No live theme was activated.

The subsequent Gum shell conversion on 2026-09-28 passed all three focused
application-environment workflow checks on native Termux. The full workflow suite
passed 12/14, with the same two existing 33-versus-34 theme-count failures noted
above. All 23 shared-theme tests passed. Bash and Zsh both
exported all 116 colors to a child process, tolerated repeat sourcing, and loaded
the new accent after a theme change. Personal and bundled shell overrides retained
precedence and fingerprint refresh while remaining unexecuted during publication.
An exact comparison against the previous Lua template preserved every mapping in
order. Bash/Zsh syntax, relative Markdown links and whitespace checks passed.
This evidence covers explicit shell consumption in disposable roots; no live
shell configuration or active theme was changed, and desktop/Windows execution
was not tested.

Sequential three-sample advisory theme measurements recorded selected Catppuccin
initialization at 19.1 ms before and 23.2 ms after, and the unchanged prompt check
at 36.6 µs before and 44.1 µs after; the unchanged prompt path still adds no new
process or template reads. These small, noisy samples establish no speedup or
controlled regression claim. The final isolated Zsh startup median was 871 ms
(three samples), and PTY input readiness was 1.436 s (two samples). Temporary
evidence directories are `dots-theme-bench-kzvh8gfx` (baseline),
`dots-theme-bench-1ed12yt9` (after), `dots-zsh-re6ezv4b` (startup), and
`dots-zsh-n3r9kdfe` (PTY), under the Termux temporary directory.

For sequential advisory measurements:

```bash
python3 -B tools/bench_files.py --samples 5
python3 -B tools/bench_themes.py --samples 10
python3 -B tools/bench_bash_dots.py --samples 10
python3 -B tools/zsh_fixture.py --samples 5
```

The 2026-09-23 Termux theme comparison used exported parent/Neovim HEAD source in
owned roots, then current source with the same fixture and installed public plugins.
Theme measurements use 10 warm samples; prompt cost is averaged over 10,000 calls.

| Operation | Before | After |
| --- | ---: | ---: |
| Cached Catppuccin initialization | 27.5 ms | 31.5 ms |
| Published initialization | 19.2 ms | 20.3 ms |
| Unchanged Zsh theme prompt check | 0.041 ms | 0.038 ms |
| Minimal Neovim with shared startup | 35.7 ms | 35.8 ms |
| Unpublished TokyoNight initialization | 39.3 ms | 49.8 ms |

The unpublished paths now validate semantic data and fingerprint templates as well
as native palettes. Batched hashing removed an intermediate 200–247 ms regression;
published snapshots avoid this work during normal startup. These are small fixture
measurements, not full LazyVim startup or guarantees for another device.

File JSON inventory medians were 107 ms / 308 ms / 2,220 ms for 100 / 1,000 / 10,000
records (five warm samples, Linux observation targets on a native Termux host).
No persistent catalog cache is added. Direct Bash dispatch was 18.7 / 22.5 / 19.9 ms
with 0 / 100 / 1,000 additional commands; narrow-prefix completion was 17.9 / 19.3 /
18.9 ms. Full discovery scales with command count; shell adapter registration added
approximately 0.4–0.6 ms in these fixtures. Timing intervals were sequential.

Raw benchmark JSON is retained outside Git under
`~/.local/state/dots/verification/config-themes-20260923/` on the implementation host.
The config migration separately retains its home-link rollback journal and original
repository-link text under `~/.local/state/dots/migrations/`. The 14 migrated live
links were checked against their recorded targets; all 897 old config paths still
have corresponding objects in `config/`. No managed install/undo acceptance is implied.

Full public Zsh fixture startup was also compared sequentially (five warm samples):
830 ms before versus 843 ms after, with noninteractive startup 9.4 ms versus 8.8 ms.
Application-cache cold startup was 3.56 s versus 3.14 s. The warm difference is about
1.6%; these samples do not establish a general speedup. Raw before/after JSON is
in the same retained verification directory.

## Terminal Presentation

The [presentation acceptance gate](presentation.md#acceptance-gate) applies to all new or changed first-party human views. The evidence below covers the initial implementation only. Future changes must add applicable missing state, stream, layout and renderer-parity cases, including visual review at 40, 80 and 120 columns. Record automated checks separately from visual review, and native results separately from simulated platform fixtures. Do not infer complete cross-command or desktop coverage from these Termux results.

The existing file, theme workflow and Bash suites cover presentation in disposable
roots: colored/undecorated terminal output, NO_COLOR and TERM=dumb through an actual
PTY, forced color/icons, narrow file views, empty results, theme swatches, active
selection markers, dry-run output, and static executable-group menus. They verify
plain piped listings, JSON, path/scalar queries, shell initialization and completion
under forced decoration. Hidden child commands remain hidden and help never runs
extensions. Use the existing `tools/test_files.py`, `tools/test_theme_workflow.py`
and `tools/test_bash_dots.py` runners; no live theme activation is needed.

On native Termux, 2026-09-24, presentation validation passed 9 file tests, 11 theme
workflow tests, 23 Bash framework tests and 23 theme compatibility tests (66 total).
ShellCheck, relative Markdown links and `git diff --check` also passed.

## Git and Managed File Operations

`python3 -B tools/test_git_output.py` checks counted default/verbose groups and short XY summaries across nonadjacent matching states, separate repositories and combined staging states; 2/4/6-space repository/status/file indentation and heading icons; selected-only/all publication counts and actual sync change groups; compact info/tree summaries; rename/path colors and wrapping; unchanged JSON/events; and read-only index preservation through both controllers. Owned PTYs cover 40/80/120 columns.

`python3 -B tools/test_git_status_icons.py` verifies all heading types and conflict states through Bash and Python, custom/inherited/hidden glyphs, independent color/icon policies, Config save/reset/validation/browser/completion and truthful samples, next-invocation batch saves without theme publication, and compiled Bash/Zsh projection invalidation with Python unavailable on the warm path. All configuration, state and repository paths belong to disposable fixtures.

Run `python3 -B tools/test_git_submodules.py` for both entry paths: isolated
info/tree/status fixtures, depth/dirty semantics, redacted URLs, completion and
publication selection boundaries. Local bare remotes and the fixture-only SSH
transport exercise child-first publication and safe sibling continuation while
asserting excluded parent index/HEAD/remote preservation. No live repository is
published. Run `tools/test_git_operations.py`, `tools/test_native_git.py`,
`tools/test_git_styles.py`, dispatcher/native CLI and progress/resource suites
sequentially for regressions. Native Windows PowerShell engines and real terminal
acceptance remain separate gates; fixture SSH publication requires Bash locally.

Run `python3 -B tools/test_git_operations.py` and
`python3 -B tools/test_file_operations.py`. Both use disposable owned roots.

First run `python3 -B tools/test_git_fixture.py` for Git fixture containment. The fixture inherits only native runtime/locale inputs, owns HOME/XDG/AppData/temp roots and an empty `GIT_TEMPLATE_DIR`, and disables ambient Git configuration, hooks and signing. It permits local file transport by default and enables SSH only with its owned local transport; HTTP(S) is denied. Controls exercise actual startup/configuration poisoning and fake transport helpers without contacting a remote service. An inert template marker proves ordinary fixture initialization excludes ambient templates while an explicit owned positive control can copy the marker. Native POSIX-only cases skip on Windows; record portable and native execution separately. The selected-submodule publication test pins an owned amber `modified` role and verifies colored pending output plus reset, independently of shared preference changes, while retaining parent-index/HEAD/remote preservation, unchanged repeat and lock assertions.

`python3 -B tools/test_files_check.py` covers catalog-only absent-source cleanup:
selection/cancellation, dry-run/JSON, filters, preserved targets and broken source
links, strict absence/error handling, drift, multi-catalog rollback, abrupt-exit
recovery, undo and owned 40/80/120-column PTYs. Catalog tests verify the new route
and Bash/Zsh/Fish completion; adapter tests cover native PowerShell when available.

`python3 -B tools/test_files_repair.py` covers missing destinations, receipted and journal-proven broken links, superseded evidence, absent replacement declarations, explicit historical-link resolution, backed-up file/directory/working-link replacement, protected objects/themes, filters, queue/back/skip/cancel/EOF/tool failures, exact JSON, drift through final approval, rollback, abrupt-exit recovery and undo/uninstall baselines. It includes the reported Bat/Neovim/three Termux link fixture, private FZF metadata transport, numbered selection without optional tools, and 40/80/120-column review/terminal views. All roots belong to fixtures. Run file-platform tests before the related installation/repair suites and file-picker tests for shared selector regressions; catalog/native-controller tests cover metadata/completion, and adapter tests exercise PowerShell when installed. The manually dispatched installation workflow runs repair on Linux/Windows; local Termux checks do not establish hosted or native Windows acceptance.

`python3 -B tools/test_file_mappings.py` covers stash/restore, mapping edits/new
entries, disabled-state integration, backup/receipt continuity, drift, rollback,
abrupt-exit recovery, undo, cancellation and owned terminal widths. Its Git
migration fixtures validate common/alias/Android loading without a live home or
credential-helper execution. Run catalog, operations, installation, browser,
confirmation, progress, resource, dispatcher and adapter regressions sequentially.
Git fixtures use local bare remotes with test-only SSH transport; no network or
personal publication is required. File fixtures isolate HOME, config/state and
source repositories, including actual abrupt process exit after a replacement
rename followed by journal-driven recovery. The engine has no production test
failure switches.

Git checks include cached status, explicit roots and initialization, unusual
submodule paths, staged-only/all publication, preserved deliberate pointers,
child-first ordering, rejected pushes, independent siblings, pinned/remote sync,
local edits/divergence and unsafe topology. File checks cover discovery, verified
adoption, per-file/whole-directory links, removal, backup defaults/overrides,
restore, undo drift, copy/preview failures, interrupted recovery, idempotence,
credential exclusions and terminal/plain/JSON views.

Also run existing file inventory and Bash framework suites for shared metadata,
completion and rendering contracts; ShellCheck and shell syntax checks for Git
modules and route wrappers; documentation links and whitespace checks. Native
Termux results are distinct from simulated fixtures; no native Windows management
or desktop filesystem guarantees follow from these tests.

### Native Termux results (2026-09-25)

The new Git suite passed 25 tests and file-operation suite passed 18 tests. Existing
inventory (9) and Bash framework (23) suites also passed, for 75 tests. ShellCheck,
Python/shell syntax, static help/completion and relative documentation links were
checked separately. Tests include actual PTY preference/cancellation checks and
an abrupt file-operation process exit; no live config or remote publication was
performed. Native Linux/WSL and Windows operation validation was not run.

The subsequent system-discovery readability change passed 21 file-operation tests,
9 inventory tests and 23 Bash framework tests (53 total). New fixtures cover compact
directory grouping, verbose/all modes, complete JSON under forced decoration,
pruned cache/session/dependency/preview trees, preserved settings/custom assets,
scan eligibility, unchanged source/home trees, terminal controls and 40/80/120-column
layouts. Representative output was reviewed at those widths. This follow-up did
not change or rerun the Git engine suite.

The 2026-09-28 publication staging correction passed 27 Git, 8 confirmation and
23 Bash dispatcher tests on native Termux. The ignored-directory regression
failed before the fix and passed afterward: tracked edits/deletions remain
eligible while ignored new files stay untracked. A separate fixture verifies
literal special-character gitlink exclusions and preserves a staged pointer when
the child HEAD differs. All publication used disposable local remotes. A read-only
staging dry-run on the owner checkout passed, with unchanged index hash and HEAD;
no live publication was retried. Syntax, ShellCheck, docs links and whitespace
checks passed. See the [focused plan](../plans/git-and-file-operations.md#publish-staging-correction-2026-09-28).

`python3 -B tools/bench_git_operations.py` measures sequential warm status on
owned trees with 1, 5 and 10 repositories (three samples each). Median times before
removing repeated registration scans were 194.5, 1109.9 and 2678.9 ms; afterward
188.8, 991.8 and 2109.8 ms. Final samples in milliseconds: 194.1/185.0/188.8,
991.8/959.7/1218.8, and 1925.6/2118.5/2109.8. This is a small native timing sample,
not a cold-start or general performance guarantee. Status still performs real Git
inspection per repository; no persistent cache or startup scan was introduced.

## Anodize verification

`tools/anodize_build_support.py` owns the isolated offline build environment. Run `python3 -B tools/test_anodize_build_support.py` when changing it; the regressions cover owned paths, inherited-environment isolation, offline settings, telemetry configuration and missing prerequisites.

`python3 -B tools/test_anodize_logo.py` runs engine-free logo policy and native PTY checks in disposable roots, and is included in `python3 -B tools/verify_anodize.py check`. It covers narrow/wide/tiny layouts, destination sizing, usage/result/error and Bash/Python parity, exact preview artwork through captured output (including tiny panes and panes below 12 rows), completion layout/icon options and the base layout, metadata help without extension execution, optional-renderer failures, exact defaults regardless of pipes, icons, color, terminal or encoding, hint/info/accent gradient stops, rounding in both halves and independent symbol/wordmark regions, Bash/Python color parity, candidate-versus-active palettes, foreground/background restoration, full selected-palette backgrounds across logo/header/status/notes, draft review, Kitty transmission fixtures and data-output bypass. Integration tests cover logo completions and manual freshness; the engine suite checks unchanged raw exports/app configuration. The launcher suite checks exact artwork and RGB endpoints in captured popup Help at 40/53/80/120 columns. RGB-capable private tmux clients are configured before attachment. The interactive suite checks standalone/Dots Show headers in 40/80/120-column PTYs and guided menu Extract/Preview result handoff, parent query restoration, cancellation and Extract state nonmutation, plus native Zsh/FZF-tab artwork, gradients within the artwork and scrolling in short terminals with the configured FZF defaults; it requires a local FZF-tab plugin source. Kitty protocol fixtures do not establish native graphics rendering. See [branding verification](../plans/anodize-logo.md#verification).

Run `python3 -B tools/verify_anodize.py check` for an isolated offline Go build, package tests, vet and `tools/test_anodize.py` integration tests. `build` explicitly replaces the ignored private engine artifact; `bench` runs repeated engine benchmarks in temporary build/cache roots. The verifier retains Termux executable compatibility while isolating HOME/XDG/config/cache/temp roots. No network downloads or live publication occurs.

Coverage includes all 36 modes in light/dark, deterministic generation, bounded image decoding, repeatable adjustments, import/export round trips, receipt drift and collision refusal, retained undo, injected failure rollback, abrupt-exit recovery, template preflight, additive palette JSON, raw output, narrow/normal/wide presentation, static metadata and three-shell completion. Wallpaper tests use a fixture executable. Existing `test_themes.py`, `test_theme_workflow.py`, `test_file_operations.py`, `test_files.py`, and `test_bash_dots.py` verify shared boundaries. Android APK, TUI, desktop wallpaper tools and the separate plugin are not certified by this suite.

### Patina acceptance

The Anodize runner checks original dimensions, GIF first-frame placement, 16-bit transparency, exact palette membership, shaded lightness, dark Kanagawa leaf greens, missing-hue rules, neutral clouds, sky ramps, stop order, strength endpoints and thumbnail parity. Comparison fixtures cover dominant backgrounds, semantic hue and contrast, returning from a review, and selecting a single image from more than 64 theme/style pairs. The guided picker is checked at phone and desktop widths. The CLI fixtures cover the four routes, extracted and authored colors, concurrent numbered saves, undo, source drift and terminal confirmation at 40, 80 and 120 columns. The native adapter suite exercises both Dots routes with owned configuration and state. For a 1920×1080 engine measurement run `go test -run '^$' -bench BenchmarkPatinaWallpaper -benchmem` inside the Anodize engine with owned Go caches.

### Anodize baseline (2026-09-25)

Native Termux Android/arm64, installed Go 1.27.1, ordinary device load. Three Go benchmark repetitions: 32×32 PNG extraction 2.98–4.63 ms/op (~1.89 MB allocated/op); seed generation 0.268–0.290 ms/op (~30.7 KB/op); 1920×1080 synthetic PNG extraction 103.6–107.7 ms/op (~29.2 MB/op). These are in-process engine measurements, not app latency or peak memory claims.

CLI measurements include Bash/Python/engine process startup, with 20 samples after three warmups in isolated fixture roots:

| Read-only operation | Median | p95 |
| --- | ---: | ---: |
| Standalone help | 257.95 ms | 384.10 ms |
| Standalone modes | 269.11 ms | 286.54 ms |
| `dots anodize modes` | 229.41 ms | 318.80 ms |
| One-pixel image extraction | 294.94 ms | 335.75 ms |

Device load and process startup dominate these small commands. The different route samples are not a controlled route-speed comparison. No startup cache was introduced; ordinary Dots dispatch and shell startup never invoke the Anodize engine. Cold-cache, desktop, APK and editor integration timings remain unverified.

## Anodize Neovim integration

Run `python3 -B tools/test_anodize_nvim.py` for five focused Dots/editor cases.
The fixture copies only public runtime sources and selected Dots helpers, sets
isolated HOME/XDG/config/state/cache/data/runtime/log/temp roots, and starts Neovim
with `-u NONE -i NONE -n --noplugin`. It stubs the dashboard interface, not its
animation code. The Lazy-order test copies the installed public lazy.nvim Lua
source and enables plugin loading only after restricting runtime/package paths;
its two local specifications exercise early colorscheme loading without LazyVim
bootstrap. Process calls are rejected during that startup test.

Coverage includes missing-state/plugin fallback, active-only compatibility reload,
manual selection, opaque floats and transparent main windows, terminal opt-out,
Mocha overrides, inactive dimming, lualine layout and palette refresh, dashboard
elapsed-time continuity, hidden-window pause/resume, animation opt-out and cleanup.
The authored-theme case uses the prebuilt core to save/publish only into fixture
roots, then verifies editor colors. Build the engine with
`python3 -B tools/verify_anodize.py build`; this case reports a skip if unavailable.
The Lazy test similarly reports a skip if public loader source is unavailable.

On native Termux, the five focused cases, 23 shared-theme tests and 11 workflow
tests pass without skips. Those suites cover real fixture publication and all 17
family/flavor combinations. Formatting and parent/nested Git whitespace checks
are required. This evidence does not establish the appearance of a live Snacks
UI, a full normal LazyVim startup, or native desktop/Windows support.

The updated `python3 -B tools/bench_themes.py --samples 5` measured minimal isolated
Neovim startup on 2026-09-25: Anodize standalone median 65.59 ms (first 72.32 ms),
Anodize with Dots startup median 75.65 ms (first 79.49 ms). These include complete
editor process startup and all configured Anodize highlight integrations; they
are not comparable to an in-process reload benchmark or full LazyVim startup.
The earlier native-plugin measurements used a different runtime workload and
sampling session. No new cache was introduced to mask that difference.

### Anodize completion and manual verification

Run `python3 -B tools/test_anodize_integration.py` without the Go engine. It requires Bash, Zsh, Fish and mandoc, and tests parser/header consistency, static mode choices, generated-artifact freshness, manual lint, root presentation prefixes versus seed colors, theme providers, file paths, descriptions and literal insertion via real Tab presses. Each shell owns disposable HOME/XDG/config/cache/state/repository roots. A sentinel engine verifies completion never runs it. Run the Bash dispatcher suite for shared metadata/provider changes and the existing Zsh/FZF-tab acceptance for shell registration.

`python3 -B tools/generate_anodize_integration.py --check` verifies generated adapters/manual without writing. `mandoc -Tlint man/anodize.1` checks the section-1 manual. Native Windows shell completion remains outside the implemented POSIX CLI scope.

Native Termux verification (2026-09-25): all four Anodize integration cases, 23 Bash dispatcher cases and 14 authoring cases passed. Zsh/FZF-tab acceptance includes standalone Anodize option labels and unchanged reload state. The broader Zsh suite has two unrelated `ll` alias expectation failures, reproduced after removing Anodize from its disposable fixtures (15/17 passed).

## Optional interactive theme picker

`python3 -B tools/test_theme_picker.py` exercises the FZF-first live-preview switcher under
owned PTYs and disposable home/config/state/repository roots. Fixture tools cover
backend precedence, Back/Apply/Cancel, one publication on Apply, selection validation,
preview failure, empty catalogs, tool errors, missing tools, plain-menu input,
color precedence and noninteractive/data-interface bypass. Installed Gum enables
native filtering, review/cancellation and interruption checks; missing Gum skips
those native checks without installing anything. Width checks use 40, 80 and 120
columns. Installed FZF also enables live hovered-palette cancellation checks at
40/80/120 columns and forced-color preview/review coverage. Mixed FZF/Gum fixtures
verify FZF browsing, Gum review, no fallback after failure, and one publication
only on Apply. Published FZF color fixtures verify current-artifact precedence over
unpublished edits/stale shell variables, color controls and refusal without shell
execution for malformed data. Run the shared theme/workflow and Bash suites for adjacent contracts.

On 2026-09-28, all 14 picker tests passed on native Termux, including real Gum
2.0.0 filter/review/cancellation at 40/80/120 columns, forced color over NO_COLOR,
ASCII/Unicode modes, Ctrl-C and Escape, and installed FZF filtering/review/cancel.
A separate 40-column terminal transcript review confirmed readable palette rows
and the Back/Apply/Cancel menu. Deterministic fixture cases covered failure paths
and all backend choices; plain-menu Apply and Gum-fixture Apply each published
exactly one disposable generation. Bash dispatcher and shared-theme checks each
passed 23/23. The
workflow suite passed 12/14 with its previously documented 33-versus-34 theme-count
failures. Shell syntax, focused ShellCheck, documentation links and whitespace
checks passed. No live theme, wallpaper or shell configuration was changed. Native
Linux, WSL and Windows interaction remain unverified. Existing ordinary dispatch
and shell-startup paths do not load the interaction adapter; no performance claim
is made for the new interactive path.

## Interactive tracked-config browser

Run `python3 -B tools/test_files_browser.py` for the browser controller, guarded
plans and Python/Bash UI bridge. Tests use disposable repository/catalog/home and
state roots. Scripted choices cover preview, backup toggles, mutations, drift,
refusals and refresh; private PATHs select bridge backends deterministically.
Installed Gum/FZF enable native PTY checks, otherwise those cases are skipped.
Run `tools/test_files.py`, `tools/test_file_operations.py`,
`tools/test_bash_dots.py` and `tools/test_theme_picker.py` with `python3 -B` for
adjacent contracts. Native runtime evidence does not establish other platforms.

On 2026-09-28, browser checks passed 17/17, catalog checks 9/9, file-operation
checks 21/21, Bash dispatcher checks 23/23 and theme-picker checks 14/14. Native
Termux Gum/FZF PTYs verified details/exit and Gum Apply against a disposable target;
Gum details ran at 40/80/120 columns. A separate 40-column forced-color/icon
transcript was reviewed. The common POSIX catalog fixtures identify as Linux with
isolated platform inputs, not as evidence of native Linux execution. Syntax,
focused ShellCheck, documentation links and whitespace checks passed. Browser
checks cover source/target/catalog/composition drift, protected links, directory
materialization refusal, no-op links, backup-required replacement and metadata-only
browsing with control characters displayed literally. No real configs or state
were modified; other native platforms remain unverified.

## Optional operation confirmations

Run `python3 -B tools/test_confirmations.py` for file/Git approval integration and
shared adapter checks. Fixtures own all home/config/state/cache/data and Git
roots; publication uses only disposable local bare remotes. Cases cover default
Cancel, approval, selector failure and interruption, invalid labels, drift while
reviewing, missing tools, dumb/redirected terminals, JSON and explicit approval
bypass, and inherited theme/presentation policy. Installed Gum enables native PTY
checks; fixture tool results are distinct from native tool evidence.

Anodize confirmation cases live in `tools/test_anodize.py`; run them through
`python3 -B tools/verify_anodize.py check`, which supplies the isolated engine.
Also run the existing browser, theme-picker, file catalog/operation, Git and Bash
suites for changes to this shared layer. No verification applies live configs,
activates themes or publishes the developer's repositories.

On 2026-09-28, native Termux confirmation checks passed 8/8, Anodize's isolated
Go checks and 16/16 CLI tests passed, and browser 17/17, picker 14/14, file
operations 21/21, Git operations 25/25, catalog 9/9 and Bash dispatcher 23/23
passed. Real Gum PTYs verified default Cancel, Apply/Publish, Escape and Ctrl-C at
40/80 columns, including forced color/icons; a plain 40-column transcript was
reviewed. Anodize's new prompts used fixture Gum. Syntax, focused ShellCheck,
Markdown links and whitespace checks passed. Other native platforms remain
unverified; see the [focused plan](../plans/gum-confirmations.md).

The accompanying shared-theme suite passed 23/23. Theme workflow remained 12/14:
the existing flat-catalog and presentation assertions expect 33 themes, while the
current catalog contains 34. Those unrelated assertions remain unchanged.

## Theme plugins

Run `python3 -B tools/test_theme_plugins.py` for isolated discovery, selection,
execution/recursion/concurrency, clean output, managed app preservation and
interruption/recovery/undo. Fixtures use copied public trees with rebased links,
owned HOME/XDG roots and stub GTK/Qt commands. No real application config is changed.
Run the existing theme/workflow, file-operation and Bash-framework suites alongside
it; `python3 -B tools/verify_anodize.py check` includes shared-publication and inert
authoring acceptance. Use `python3 -B tools/test_anodize_integration.py` for the
shared shell metadata boundaries and existing Zsh/FZF-tab checks when completion
changes. Syntax/ShellCheck, Markdown links and `git diff --check` remain required.
Report native Termux separately from simulated platform skips and desktop fixtures.
Live GTK/Qt visual behavior and native Windows execution require separate evidence.

On native Windows, run `python -B tools/test_native_cli.py NativeCLI.test_windows_color_plugins_use_published_palette` to exercise plugin selection, preview, theme set and refresh with isolated desktop substitutes. Run `python -B tools/test_windows_explorer_colors.py` for Windhawk rule updates, interrupted writes, drift checks and restoration against an in-memory registry. Live accent readback and Explorer folder/taskbar appearance are tracked in the [Windows color integration results](../plans/theme-plugins.md#windows-color-integration).

### Termux automatic tmux startup

When the optional Androidots test checkout is available, run its `tests/test_termux_bar.py` for mocked launcher identity and guard regressions. Run `python3 -B tools/test_termux_autostart.py` for native Bash/Zsh PTYs and a private tmux server: separate tabs, project switching without nesting, default reattachment, surviving detach, final-pane `exit`/`q` closing the outer shell, multiple panes and project switches, another tab surviving, server-loss fallback, reload idempotence, startup guards and launcher failure fallback. Identity/discovery in these PTYs is simulated with owned procfs files and a stub script; this is not proof of actual Android app startup. No real Termux process discovery, Android APIs, live shell initialization or live tmux changes are used.

Also run the existing tmux status/session and shared-shell/init suites, Bash/Zsh syntax checks and ShellCheck for the shared startup hook. Status verification covers marker-dependent name visibility across config/theme reloads and narrow rendered terminals. Measure guarded shell-startup cost separately from first attachment and document the fixture boundary. Real new-tab startup and font appearance remain manual acceptance.

## Unified theme command acceptance

Run `python3 -B tools/test_theme_commands.py` alongside the shared theme, workflow,
Bash dispatcher, file-theme and Zsh suites. It uses disposable public fixtures to
cover entry-point equivalence, native query compatibility, palette-only activation,
metadata grouping, logos/data boundaries, generated completion registrations,
idempotence, rollback, interrupted publication and drift refusal. Native Windows
execution of the POSIX wrappers is not claimed.

Run `python3 -B tools/test_theme_command_names.py` for isolated PATH allocation, canonical-name reservation, double collisions, Windows case/extensions and owned-directory exclusion. The theme-command suite also covers suffix execution, literal argument/exit forwarding, collision appearance/removal, legacy generation upgrades, mapping drift, and Bash/Zsh/Fish registration retirement. `tools/test_native_cli.py` covers the native publisher and unchanged-theme command reconciliation; `tools/test_powershell_init.py` exercises mapping, retirement and legacy identity lookup with an available native PowerShell engine. Windows lookup fixtures do not establish native PowerShell execution or completion acceptance.

## Dots shell environment

`python3 -B tools/test_starship_defaults.py` tests default config discovery,
recognized legacy override cleanup, custom overrides and repeated initialization
in disposable homes. It checks the managed HOME-relative destination and runs
Clink cleanup against a stubbed Windows environment. Unavailable native shell
runtimes are skipped; stubs do not certify native Windows. The Starship palette
suite below also covers a default-path link with a nondefault XDG config root.

Run `python3 -B tools/test_shell_environment.py -v` for isolated settings, reload, diagnostic and native adapter contracts. Use small sequential cases on resource-constrained Termux hosts. Tests source library integration without personal rc files; unavailable native runtimes must be reported separately.

The shell-environment fixture preserves the outer runner's inspected `PREFIX`, `TERMUX__PREFIX`, `TERMUX_VERSION` and `LD_PRELOAD`, and explicitly disables Termux autostart. The shared debug fixture also retains the inspected loader preload, so the profile-backend reload case uses the same native execution support. Supply owned prefix/interpreter paths; dropping these variables can silently turn native Termux checks into generic Linux checks or break Android script execution. `tools/test_profile_backend.py` and `tools/test_preference_files.py` cover generated namespaces, registry/profile transactions, migration/import, precedence, rollback and drift in owned roots. Report Bash/Zsh/Fish availability explicitly: some backend loops omit missing runtimes without emitting unittest skips. Shell-environment subtest skips are reported separately from test-method counts.

Environment presentation cases use owned native PTYs at 40/80/120 columns and
cover automatic/plain/forced colors, value sources, long Unicode paths, inert
control-character display, unchanged redirected lines and undecorated scalar/JSON
queries. They verify inspection creates no state or cache. Run the Bash dispatcher
suite as well when shared UI helpers change.

## File styles and theme panels

`python3 -B tools/test_file_colors.py -v` checks saved/published boundaries, journaled
rules, full styles, MIME/suffix precedence, inert parsing, family panels and raw
output. It also compares full `show`/`colors` overviews, preserves native scope,
checks JSON/scalar/export bytes under forced color, and renders dark/light full
overviews through owned native PTYs at 40/80/120 columns. Configured overviews
are tested with a failing Vivid stub to prove generation is unnecessary. Run
sequentially with the existing theme publication and shell-environment
suites. Standalone dots.yazi adds `python3 -B test-theme-native.py` for private DDS
notification, dark/light publication, N/V/U mode redraws, narrow layouts and
last-good snapshot recovery. Its ordinary native runner accepts `--config-dir`
and defaults to bundled fixture configs rather than assuming a parent checkout.

## Checkout installation

For the bounded bootstrap gate, run `python3 -B tools/test_bootstrap_entry.py Bootstrap -v` on POSIX. Its owned local-remotes fixture preserves the reviewed Termux loader/prefix, owns data/temp roots, excludes Git templates/hooks and refuses non-file transport. Its missing-runtime case uses an owned fake package provider. Native Windows runs `python -B tools/test_bootstrap_entry.py NativeBootstrap -v` separately with `DOTS_TEST_POWERSHELL` set to each required engine (`powershell`, then `pwsh`, or explicit executable paths). A missing explicitly requested engine is an error, not a skip. The native fixture executes production bootstrap under allowlisted Python/Git discovery and failing download, package, elevation and prompt substitutes; no real prerequisite installation is acceptance evidence.

Pair these with `tools/test_installation_adapters.py Adapters -v` and the existing `tools/test_bootstrap_integration.py`, `tools/test_setup_components.py` and `tools/test_setup_stages.py` runners. Adapter regressions require the selected engine for the inert installer-discovery test and preserve all three caller acquisition settings across success, exceptions and nonzero exits. Preview baselines check file bytes/modes/mtimes and allow only exact regular non-reparse native startup-profile files and ordinary ancestors; unrelated cache files and wrong file types remain failures. All runners still require owned outer roots and a scrubbed native-tool environment. On Windows, provide Python's inspected installation directory or an equivalent complete runtime; linking only `python.exe` without its DLLs is not a valid interpreter fixture.

For the bounded local-Git source-update gate, first run the Git fixture containment suite above, then select these four existing methods (`python` on Windows):

```sh
python3 -B tools/test_installation.py \
  InstallationTests.test_update_fast_forward_and_original_backup \
  InstallationTests.test_update_dirty_and_diverged_refused \
  InstallationTests.test_update_preserves_ignored_content \
  InstallationTests.test_optional_source_download_is_explicit_and_nonrecursive -v
```

These cases use miniature local repositories and cover preview HEAD/FETCH_HEAD preservation, fast-forward updates with original backup retention, dirty/diverged refusal, and ignored-content preservation/collision refusal. Optional acquisition starts from a fresh clone without a cached child, advances the owned source beyond the parent's gitlink, and verifies exact pinned acquisition without initializing its nested child. The outer environment must own templates/hooks/configuration and permit only file transport, with an explicit native-tool allowlist and bounded process-tree supervision. This gate neither requires the full checkout's Git metadata nor fetches real remotes; it invokes the shared Python controller and is separate from native PowerShell wrapper acceptance.

Full-checkout installation cases remain a separate gate: they enumerate tracked source through Git and include the selected Anodize build. An archive without Git metadata, missing Go, or a simulated WSL fixture on Termux does not establish native full-install acceptance. See the bounded selectors, exact revisions and outstanding gates in the [parity plan](../plans/overkill-parity.md).

The two existing selectors are `InstallationTests.test_fresh_checkout_wsl_setup_connectors_check_and_restore` and `InstallationTests.test_full_checkout_bundled_install_repeat_and_restore` in `tools/test_installation.py`. Run them separately with Python `-B` after reviewing the owned build and consumer environment. Both skip native Windows and explicitly simulate WSL on POSIX. The strict case requires an unchanged second installation; the bundled case additionally verifies bundled command assets and removal but permits theme changes on repeat, so it does not replace the strict case.

Their inner environment uses empty owned Git templates/hooks, file-only transport, disabled signing/maintenance, local/offline Go and owned build temporary storage. Install calls use `--offline`; uninstall retains its ordinary flags. The fixture seeds an owned Go telemetry `mode` file with `off` after the pure-preview assertion, before compilation; a `GOTELEMETRY` environment assignment is not an effective substitute. It retains the outer owned `TERMUX__PREFIX` for interpreter redirection while omitting Termux identity inputs and verifies WSL detection before invoking setup. A canonical live Termux prefix still selects Termux and is refused; use the reviewed `<owned-root>/prefix/usr` layout. The compiler must already satisfy `plugins/anodize/engine/go.mod`; no test installs or upgrades it. Outer native-tool allowlisting, safe public source/index preparation and process-tree supervision remain required.

Native Termux-profile full-checkout acceptance uses a separate selector:

```sh
python3 -B tools/test_installation.py InstallationTests.test_fresh_checkout_termux_setup_connectors_check_and_restore -v
```

It shares the full-checkout helper but includes tracked Termux configuration, profile `config.json` and the core manual. Both prefix variables point to the same owned `/usr` directory with `env`, sh/Bash and Python aliases; Python aliases use the current vetted interpreter. The actual `TERMUX_VERSION` is retained on a phone, or a fixture marker selects the Termux profile on another POSIX host. A WSL run is therefore a **Termux-profile simulation**, even though the detector reports `runtime=android`; record the physical host/compiler separately and require a native phone run for acceptance. Native Windows skips this POSIX case; its native wrapper suite remains separate.

Exclude the tracked external `profiles/termux/config/termux/{colors.properties,shell}` links rather than following real phone paths. The copied fixture receives its own regular source-color baseline and original home `.termux` directory/colors/note plus prefix Figlet/manual files. It checks preview bytes, modes, link text and directory population; physical color connector/receipt ownership through the managed `.termux` directory; actual offline Anodize build; bundled assets; exact unchanged repeat/receipt; and restoration of all owned originals and copied source. Every reported target must remain lexically and physically inside the fixture before apply. No installed startup file, Android API, app reload or package manager is invoked. Helper changes require the two existing WSL-profile selectors as regressions; keep their results separate from native Termux-profile evidence. Use owned outer runtime/consumer roots, an explicit tool allowlist and bounded process-tree supervision throughout.

Native Windows connector lifecycle coverage comes from `InstallationTests.test_eza_setup_respects_destination_and_restore` and `InstallationTests.test_leaf_setup_two_connectors_and_restore`; Leaf here is configuration publication, not a Rust build. The native controller's inspection/preparation and publication undo/rollback cases in `tools/test_native_cli.py` provide separate owned generation evidence. Application reloads are substituted in those publication cases. The existing `python -B tools/verify_anodize.py check` runner can compile/test/vet the real native engine and run its authoring cases from an owned source snapshot with a restricted outer PATH. None of these checks establishes visible desktop behavior or live application activation.

For native Windows full-checkout wrapper acceptance, run these commands separately in an owned outer environment with both engines, native Python/Git and a preinstalled Go satisfying `go.mod` enrolled:

```powershell
$env:DOTS_TEST_POWERSHELL = 'powershell'
python -B tools/test_native_installation.py -v
$env:DOTS_TEST_POWERSHELL = 'pwsh'
python -B tools/test_native_installation.py -v
```

Explicit executable paths are also supported. Missing required engines, compiler or link capability fail the native prerequisite; other operating systems skip the Windows-only class. The fixture copies tracked public inputs without Gitlink contents or external absolute links, includes Windows resources/native scripts, constructs owned application/agent/build roots and enables offline native preparation. It exercises the original `install.ps1`/`uninstall.ps1`, all six default components, an actual native Anodize executable, generated theme artifacts, native bundled launchers, unchanged repeat/receipt, drift-preserving uninstall preview and restoration of pre-existing profiles and source files. Source enumeration requires a reviewed public Git index; an archive alone is insufficient.

Changing HOME does not redirect Windows KnownFolders. The fixture therefore binds the launching process's `$PROFILE.CurrentUserAllHosts` and prepends the same binding to the **copied** discovery payload, using two owned paths beneath a Unicode redirected-Documents directory. Real child-engine enumeration, process invocation, version/JSON transport and deadlines remain intact. Every preview destination must be lexically and physically within the fixture before apply. This tests injected destination handling, not real KnownFolders discovery or personal profile startup. Only the existing exact native startup-cache allowance applies to preview purity; app reloads, packages, fonts, services and real desktop configuration stay outside this gate. Keep an outer owned Windows Job Object/process-tree backstop, sanitized tool discovery and serial builds; the fixture's per-wrapper timeout is 600 seconds. Native Termux-profile full installation and visible/live acceptance remain separate gates.

For the Windows missing-build safeguard, use the targeted fixture below
with each engine selected as above. Only the full build case requires Go.
The targeted fixture creates a verification record for the copied sources,
keeps compiler shims out of the child environment and uses inert bytes
for the older installed executable. It covers both
explicit refusal and implicit omission, unchanged repeat, uninstall and
restoration of the original profiles.

```powershell
python -B tools/test_native_installation.py -v NativeInstallation.test_missing_verified_build_preserves_engine_and_installs_remaining_components
```

`tools/test_setup_stages.py` covers cache tampering, previously owned
engines, payload disappearance after verification, rollback and preservation
of the original staging error. `tools/test_setup_wizard.py` distinguishes
saved components from defaults. `ThemeFiles.test_supplementary_finalized_journal`
in `tools/test_theme_files.py` checks the metadata limit and rejects a journal
one byte over it.

Run `python3 -B tools/test_file_platform.py` (`python` on Windows) for native file
durability before the lifecycle suites. It covers writable and read-only payloads,
Unicode paths, flush-error propagation before replacement, permission-sensitive
undo and text fingerprints under POSIX umasks `022` and `077`. Installation's
real theme switch/reconcile/uninstall regression also runs under both umasks.

Native CLI fixtures redirect module-analysis caches to test-owned paths and allow
only known PowerShell startup-profile files in their native cache directories.
Unexpected Dots home/config/state/cache writes still fail read-only checks. Git
worktree fixtures explicitly establish stale remote-tracking state rather than
assuming URL pushes never update it. Documentation checks retain strict link
validation with submodules absent; parent references into optional submodules use
public revision-pinned links. See the [repair evidence](../plans/ci-repairs.md).

The installation suite also exports versioned public source paths into an owned
checkout, excluding ignored connectors and optional submodule contents (with
explicit new-source additions before their first commit). It simulates WSL
detection and verifies all enabled fixed connectors, template outputs, FSH
catalog retention, reinstall and uninstall. Recovery cases remove outputs and
the active pointer, reject incomplete preparation and foreign pointers, and
inject failure after pointer publication to verify rollback of the receipt and
selection. These fixtures do not establish native WSL runtime support.

`python3 -B tools/test_file_themes.py` additionally covers missing-output refresh,
custom template outputs, unsafe artifact links, cold native FSH caches and
actionable, deduplicated failures. Native FSH cases copy the installed public
plugin into owned roots and skip when unavailable; cold-cache tests disable
network helpers explicitly.

Run `python3 -B tools/test_installation.py` and `python3 -B tools/test_installation_adapters.py` (`python` on Windows). Fixtures own HOME/XDG/AppData/profile roots, configuration sources and local Git remotes. Coverage includes dry-run, retained baselines across updates, idempotence, preview drift, process interruption/recovery, link refusal, explicit optional-source initialization, actual POSIX theme generation and native entry-point/data interfaces. PowerShell runtime and native Windows cases skip when unavailable; skipped capability checks are not positive platform evidence. The installation CI workflow retains Linux and Windows coverage without initializing project submodules, but starts only by manual dispatch during the development pause. Run existing file/catalog, theme, shell-init, dispatcher and progress regressions for their affected shared components.

### Shared resource presentation

Run `python3 -B tools/test_resources.py` for isolated Bash/Python resource matching,
published and legacy snapshots, case-colliding suffixes, invalid data, path safety,
icon/color independence, narrow layout and theme-context preservation. It also checks
sanitized heading spans, optional detail label width/gap, continuation alignment and
unchanged default spacing. The existing
shell-environment, Git/file operations, theme/file-color, Anodize/logo, installation
and progress suites cover their owning views and undecorated interfaces. Keep
native PTY evidence distinct from platform-simulated tests; PowerShell changes
require native verification where the runtime is available. See the
[presentation rollout](../plans/cli-presentation.md) for results and baseline limits.

## Git theme styles

Run `python3 -B tools/test_git_styles.py -v` for published Git-role consumption, porcelain-state priority, old/malformed/unsafe projections, color policy, resource-style independence, native 40/80/120-column PTYs, tracking counts, and sync/publish success and failure output. All Git mutations and remotes are fixture-owned. `tools/test_file_colors.py` covers Git defaults, layered edits, publication, additive exports, older snapshots and Bash/Zsh/Fish completion. Run these with `tools/test_resources.py`, `tools/test_git_operations.py` and relevant theme publication cases sequentially on Termux. Native Termux acceptance does not establish native Windows console support.

The standalone Yazi color-reference and Git-indicator fixtures (`test-color-refs.lua` and `test-git-colors.lua`) cover token resolution, complete style attributes, fallback and refresh. Its package regression validates dirty-upgrade refusal and clean upgrades in an offline test-owned repository. The native theme runner exercises references and optional Git-group validation; see the [plugin README](../config/yazi/plugins/dots.yazi/README.md).

For the Starship palette adapter, run `python3 -B tools/test_starship_palette.py` and `python3 -B tools/test_theme_plugins.py`, plus affected theme-workflow tests. The focused runner owns all HOME/XDG/Starship/Blastoff paths, exercises section scanning, separate module edits, symlinks, locks, concurrent changes and injected rollback, and validates installed-module coverage and native Starship output in a synthetic repository. The plugin suite verifies dark/light publication, resolved Git aliases, opt-in discovery, unchanged refresh and skipping other active palettes. `python3 -B tools/test_theme_workflow.py Workflow.test_codex_shared_template_all_palettes` also checks the Starship palette against exported shared colors for every selectable theme. No live prompt, custom module command or version detector is executed as a validation step.

### Git template and platform selector

Run `python3 -B tools/test_git_theme.py` for native Git/Delta dark/light rendering,
custom syntax-cache loading, reset/override colors, fallback and refresh
idempotence. It isolates HOME/XDG/Git roots and does not execute credentials or
user hooks. The all-palette workflow case also parses every generated Git include.
Run `python3 -B tools/test_git_platform.py` with the file-mapping, file-operation,
catalog and installation suites for companion selection, protected objects,
receipts, stash/restore, rollback and uninstall. The Git migration cases in
`tools/test_file_mappings.py` exercise legacy and consolidated layouts. Platform
selection fixtures are not native Windows/WSL execution evidence.

## Verbose operation verification

Run `python3 -B tools/test_verbose_operations.py` for isolated file/setup/theme action notifications, backup retention and cleanup, rollback and observer failure, metadata-only operations, JSON compatibility, option completion, switcher Apply/Cancel, and native PTY rows with progress at 40/80/120 columns. Fixtures own home/config/state roots; no live installation or theme refresh is used. Pair it with the existing progress/resources, file operation/installation/mapping/check and theme workflow/picker suites for changes to shared presentation. Native PowerShell wrappers remain a separate platform gate.

## File workflow pickers

Run `python3 -B tools/test_file_pickers.py` for automatic/explicit selection,
argument conflicts, exact token/path round trips, discovery subsets, enabled and
disabled resource filters, bounded credential-safe previews and read-only dry runs.
The suite includes native FZF PTYs at 40/80/120 columns, preview cycling, selection
keys, cancellation, color/icon controls, inherited-option isolation and temporary
snapshot cleanup. Missing native FZF is reported as a skip.

Also run the browser, file-mapping, catalog, file-operation and installation suites,
plus shared interaction/confirmation, resource, progress and verbose regressions.
The browser suite covers native Gum and numbered-menu fallbacks and guarded Apply.
Run sequentially with owned roots; native Termux evidence is not Windows evidence.

## Native PowerShell parity

Run `python -B tools/test_dots_powershell_module.py -v` with `DOTS_TEST_POWERSHELL`
set to each installed engine. Check discovery from managed links, exported
variables, palette and table behavior, compatibility colors, custom themes,
cache invalidation and profile/config management. Keep the Python-free warm
probe separate from the cold compiler. The [startup and palette measurements](../plans/powershell-dots-profiles.md)
use prepared disposable inputs. `tools/bench_powershell_profile.py` times fresh
processes with the environment already generated.

Set `DOTS_TEST_POWERSHELL` to `powershell` or `pwsh` and run `python -B tools/test_powershell_init.py` and `python -B tools/test_powershell_tab.py` once per engine. The console-only profile cases need a terminal. The picker fixtures check the editor replacement range, quoted paths, cancellation, semantic and file colors, and the native fallback. For keyboard acceptance, press Tab then Escape twice after `dots files list `, choose a flag, and inspect the complete line. Check the beam and block after `Esc`, `i`, a prompt redraw and exiting Neovim.

`python3 -B tools/test_native_cli.py` covers static route coverage, encoded literal arguments, file preview/completion, Windows path validation and app variants, palette comparison with Bash, native publication idempotence/drift/undo, setup inspection and available PowerShell engines. Set `DOTS_TEST_POWERSHELL=powershell` or `pwsh` to require an engine; absence becomes a failure. Otherwise unavailable engines are explicitly skipped. Use `python` on Windows. All roots and mutation targets are disposable fixtures.

`python3 -B tools/test_native_git.py` runs the existing portable Git safety cases against `lib/dots/git/cli.py`. It excludes three tests that explicitly launch Bash/PTYS; it does not claim native terminal cancellation coverage. The existing Bash Git runner remains unchanged by default. Run these suites sequentially on Termux.

The manually dispatched checkout-installation workflow includes a native CLI job with required Windows PowerShell 5.1 and PowerShell 7 entries, plus Linux controller coverage. A configured workflow is not a completed CI run. Record its actual result before promoting Windows support claims. Owner-run desktop, link privilege, FZF interaction and terminal checks are listed in [native PowerShell](powershell.md#acceptance-and-remaining-limits).

`python -B tools/test_native_anodize.py` exercises native authoring, raw export, the native read-only bridge and publication with desktop reloads stubbed. It uses a prebuilt native engine; `DOTS_TEST_ANODIZE=1` makes a missing engine a failure. The native CI job builds the existing engine with `tools/verify_anodize.py build`, whose Windows output has the `.exe` suffix. On Windows, `verify_anodize.py check` runs Go tests/vet and the native authoring suite; `bench` reports engine benchmarks only. POSIX verification retains the Bash frontend suites and timings. No Go engine behavior changes are involved.

### Anodize interactive authoring

`python3 -B tools/verify_anodize.py check` also runs
`tools/test_anodize_interactive.py` with its isolated engine. It covers user/built-in
storage, promotion and renamed copies, rollback/recovery/undo, all mode candidates,
completion cache reuse, temporary cleanup, exact preview colors/dimensions, and
native FZF cancellation at 40/80/120 columns. Set `DOTS_TEST_FZF_TAB` to an installed FZF-tab source directory to require its copied-source Zsh preview check; this does not initialize or download plugins. All roots are disposable. Run the
Anodize integration, theme-picker, theme-command, file-color, Bash dispatcher and
Zsh suites for shared surface changes. PowerShell controller fixtures are distinct
from native Windows PowerShell 5.1/7 terminal acceptance.

## User-local completion paths

Run `python3 -B tools/test_local_completions.py` for user-local Bash/Zsh/Fish discovery and precedence. It uses disposable home/config/data/cache/state/repository roots, synthetic colliding providers and installed native shells; it covers custom XDG and home fallbacks, spaces/Unicode, reload deduplication, exported Zsh FPATH, lazy Bash loading, Fish provider selection and noninteractive boundaries. Pair it with the existing Androidots path and shell startup/environment suites. Unavailable native shells are skips; Termux execution does not establish Windows PowerShell 5.1/7 startup acceptance.

## Termux location helper and completion paths

Run `python3 -B androidots/tests/test_termux_geo.py` and then `python3 -B tools/test_termux_geo_shells.py` from the parent checkout. The first suite mocks device/HTTP providers and exercises normalized output, cache freshness, strict failures, deadlines, rate limits, concurrent calls, cancellation, guarded completion installation, and native 40/80/120-column PTYs. The second uses disposable public-shell fixtures for native Bash/Zsh/Fish local discovery, autoloading, repeated initialization, preserved paths, and platform/noninteractive exclusions. All HOME/config/state/cache/install paths are test-owned. Neither suite performs live GPS/network lookups or loads owner shell configuration. Also run affected shell-init, shared-shell, and Zsh regressions for startup edits. Actual Android permission/provider/service-cancellation acceptance remains separate.

Acquisition regressions check the inherited file-size resource limit, the 64 KiB device-output boundary, phase-specific deadline errors, HTTP timeout status, pipeline cleanup, and cache-lock release. Separate native Android acceptance must preserve the Android process environment while redirecting mutable roots; mock-only environments do not establish native API compatibility. Do not print device coordinates in acceptance reports.

## wttr and daylight clock

Check Temperature, Day, Night and Details tables in terminals and private List popups at 40, 80 and 120 columns. Compare [temperature ranges](wttr.md#temperature-table) with the report's style resolver at the cutoffs. Test changes to units, styles, decimal cutoffs and band counts, including a single style for all temperatures. Verify the [icon table colors](wttr.md#icon-and-color-tables), condition before color, unshaded cells and padding, display-cell wrapping, narrow fallback, disabled decoration and unchanged flat pipes and JSON. Check that Get prints the same value after a picker choice or a direct key. Only the first case should invoke the picker.

In real Zsh fzf-tab, select by number and condition after a map name and a space. Check the configured glyph and its color, two spaces before the description, one literal key, the next Set completion and Escape. Include different personal and checkout comments and verify only the checkout labels appear.

Run `python3 -B tools/test_config_wttr.py`, `python3 -B tools/test_wttr_settings.py` and `python3 -B tools/test_wttr_completion.py` for native weather settings. Exercise the standalone, Dots and native bridge forms in isolated roots. Verify enum choices, legacy files, guarded edits, review cancellation, scalar and JSON reads, action aliases, literal bracket keys and editable saved/default suggestions. Use synthetic locations and keep completion and preview free of provider requests. Check `tools/test_completion_catalog.py` and the generated adapters after changing the weather grammar.

Run `python -B tools/test_windows_location.py` for the Windows device, address and city-cache contracts. Use synthetic coordinates, responses and temporary cache roots. Verify `dots location`, `wttr`, and `dots wttr` via both Windows PowerShell 5.1 and PowerShell 7.

Run `python3 -B tools/test_wttr.py`, `python3 -B tools/test_wttr_browser.py`, and `python3 -B tools/generate_wttr_commands.py --check`, then `python3 -B tools/test_tmux_status.py` and `python3 -B tools/test_android_status.py` sequentially. Browser fixtures cover both dispatcher paths, static completion, literal session controls, cache-only previews, stale/expired failures, one-fetch reports, fallback, cancellation and private two-client popup sizing. Generated adapter/completion checks compare source artifacts without installation. Weather fixtures own home/config/cache/state and mock geo/HTTP/curl; they check city/config precedence, city-versus-neighborhood labels, cache-version recovery, exact stock URLs/bytes, parser conflicts and provider-free service routes; they cover cache expiry, bad data, deadlines, cooldown/recovery, undecorated data, completion backup/undo, native shell completion and terminal presentation. Help tests assert exact artwork, gradient endpoints/interpolation/fallbacks, title icon controls and provider/config independence. Alias tests compare every short/long form, attached/grouped parsing, stock conflicts, native bridge data bytes and case-sensitive completion contexts. Styling tests use explicit fixture temperature scales, named detail glyphs/styles and label gaps independent of owner config edits. Solar-field tests cover padded/unpadded hours, noon/midnight, preserved provider/cache data and unchanged daylight boundaries; terminal assertions check trailing detail icons. They cover variable band counts, boundaries/conversion, combined attributes and bright variants, widget directive preflight/manual mode/accumulation/reset, published palette changes and bounded malformed-snapshot fallbacks, named/hex/index overrides, forecast icons, attribution, ANSI/plain/tmux widgets, configurable aligned label gaps and single-space icon gaps, named detail glyphs/colors/directives, independent location-heading styling, shared-span wrapping and actual FZF-tab descriptions/insertion. Plain and data paths bypass palette reads. Tmux widget tests check escaped literals and restoration of incoming colors and text attributes. Tmux tests attach clients on private sockets at 40/80/120 columns, check day/night/unknown colors and repeated reloads, and assert no Android network module calls. Run the Androidots geo/status/session/bar regressions and affected theme/file/native-adapter suites. Never use live weather, real coordinates, permissions or the live tmux server as fixtures. Native Windows PowerShell 5.1/7 cases must be recorded as pending/skipped when unavailable. See [the focused plan](../plans/wttr.md).

## eza theme

Run `python3 -B tools/test_eza_theme.py -v` for isolated Bash/native-renderer palette equivalence, eza schema and real ANSI output, Git overrides/reset translation, path precedence/refusal, bundled/personal overrides, fingerprints, connector idempotence, interruption recovery, rollback and drift. PyYAML enables structural comparisons; eza enables native consumer checks. Missing optional consumers are reported as skips. All home/config/state/cache/repository roots are disposable; no real shell startup, credentials or hooks execute. Run the existing file-color, theme/workflow, native-controller and installation suites sequentially for shared publisher changes.

Native eza consumer checks require eza 0.23.5 or a compatible theme schema. The PowerShell frontend uses the same Python renderer and native transaction engine, but controller fixtures on Termux do not prove native Windows behavior. Pending acceptance: run publication/undo and dark/light eza output in disposable roots from Windows PowerShell 5.1 and PowerShell 7, including APPDATA/EZA_CONFIG_DIR paths and unavailable symlink privileges. No privilege changes or silent copy fallback are allowed.

## Television theme

Run `python3 -B tools/test_television_theme.py -v` for isolated all-palette Bash/Python TOML equivalence, destination precedence, Windows destination fixtures, personal/bundled overrides, fingerprints, missing app/parent handling, backup/rollback, interruption recovery, directory identity and drift checks. All mutable roots are disposable; Pywal uses a synthetic export. Installed `tv` enables dark/light PTY checks at 40/80/120 columns with synthetic entries, asserting actual RGB background and selection colors. No user channels or hooks are executed. Run affected theme/workflow and native-controller suites sequentially after the focused suite.

The native consumer case targets Television 0.15.9. Native Windows PowerShell 5.1/7, Linux and WSL acceptance remains pending: validate publication/undo in disposable roots, native app destinations and unavailable link privileges, and dark/light Television rendering. Termux Python fixtures are not Windows execution evidence. Windows does not require Bash and never silently substitutes copies for links.

`tools/test_git_submodules.py` also covers named and repeated navigation, ambiguous basenames, collection-info counts, contextual help/completion, identity glyph/data separation and named-publication parent protection through both front ends. These use disposable repositories; native Windows terminal acceptance is separate.

## Rainmeter theme

Run `python3 -B tools/test_rainmeter_theme.py -v` for all-palette Bash/Python equivalence of `rainmeter.inc`: every `Dots_<role>` variable is bare `RRGGBB` and matches the published semantic color. Pywal uses a synthetic export. The suite needs POSIX Bash and skips on native Windows; run it under Linux, WSL (from a clone with LF line endings) or Termux. Rainmeter skin behavior is a manual native Windows check: load the 5ui7e clock and settings window, switch color sources, and check `%APPDATA%\Rainmeter\Rainmeter.log` for include errors.

## Leaf theme

Run `python3 -B tools/test_leaf_theme.py -v` for all-palette Bash/Python TOML equivalence, semantic contrast, shared syntax destinations, personal/bundled overrides, missing optional apps, fingerprints, two-connector recovery, directory creation, backup and drift checks. Set `LEAF_TEST_BIN` to an absolute custom Leaf executable to enable actual inline token-color assertions and dark/light Termux PTY checks at 40/80/120 columns, including theme-picker preview/cancel, resize and document reload. Missing consumer checks are explicit skips. Every mutable home/config/state/cache/repository path is disposable. Run the native-controller, installation, file-color and Television regressions sequentially after shared publisher changes.

The [custom Leaf build](leaf-build.md) has Rust tests for relative/absolute syntax paths, embedded themes, missing/malformed files, noncolliding ThemeSet keys, symlink-relative resolution and picker cancellation. Native Windows PowerShell 5.1/7 publication/undo, missing symlink privileges and native Leaf dark/light rendering remain pending, as do Linux and WSL acceptance. Controller fixtures on Termux do not establish those claims.

### Generated theme file inspection

Run `python3 -B tools/test_theme_files.py` for isolated active-generation inventory, source precedence, derived outputs, fixed/supplementary connectors, linked parents, literal operands, exact data bytes, unsafe content, missing/foreign pointers, browser refresh/cancellation and frontend/completion parity. Every source and home/config/state/cache root is test-owned; no live publication or reload is needed. Run affected Bash dispatcher, theme-command, native CLI and resource suites sequentially. PTY checks cover 40/80/120-column content and status views. Native Windows PowerShell 5.1/7 engines, native app destinations, link privileges and visual/key handling remain separate pending acceptance when unavailable.

Run `python3 -B tools/test_theme_file_views.py` for directory listing/fallback, renderer timeout/output limits, actual optional bat highlighting against a private published cache, consumer evidence, disabled plugin automation, config drift, opt-in exit status and no-write/no-subprocess verification. The existing inspection suite also covers the new presentation at 40/80/120 columns. Use `tools/test_theme_plugins.py` and `tools/test_starship_palette.py` for affected shared pure-parser regressions. Actual Windows bat/PowerShell and optional Gum/FZF key acceptance remain distinct from local fixtures and the tested numbered browser.

### Shared syntax reference

Run `python3 -B tools/test_syntax_theme.py` for the pinned reference scope/style contract, all-palette Bash/native byte parity, Yazi copy equivalence, resolved Git overrides/reset, template fingerprint invalidation and refresh idempotence. Optional real bat checks use private caches and truecolor output to assert token colors across eight languages/formats on dark and light palettes, plus bold/italic behavior and explicit style resets. A direct Delta check verifies syntax colors from the generation cache without Git configuration or the legacy Git integration fixture. Source/generated raw previews stay within the existing 64 KiB limit. Tests do not depend on a network download. Native Windows consumers and unsupported font attributes require separate acceptance.

Run selected `Workflow.test_codex_shared_theme_refresh_and_rollback` and `Workflow.test_codex_custom_home_template_overrides_and_refusal` cases from `tools/test_theme_workflow.py`, relevant `FileColors` cases from `tools/test_file_colors.py`, and `NativeHighlight` from `tools/test_theme_file_views.py` for connector/override, shared-token and terminal-preview regressions. Select classes or methods explicitly: loading an entire module can also collect imported base suites. All mutable roots must remain disposable; do not refresh the live theme for these tests.

### Custom Bat cache inputs

Run `python3 -B tools/test_bat_cache.py` with Bat installed for real cache builds
using owned home/config/state/cache roots. It covers configuration overrides and
native defaults, nested/linked syntax inputs, G-code plus Dots and built-in
languages, immutable snapshots, content/add/remove/compiler invalidation,
unchanged refresh, missing optional Bat, broken links/cycles, special files,
size limits, invalid syntax and drift during compilation. Both Bash and native
controller publication must retain the active generation on failure. Inactive
setup must include the same inputs without activating them. Shell-only
fingerprints/init must not query Bat or traverse custom syntaxes.

Retain the shared syntax suite, focused file-color/publication/recovery/prompt
refresh cases and `tools/test_native_cli.py`. Use explicit test classes or methods
where modules import other suites. Shared-controller tests on Termux do not
establish Windows PowerShell 5.1/7 execution, native Bat directory defaults or
Windows link behavior; run those checks in a disposable Windows account.

## Platform profiles and startup bundles

Run `python -B tools/test_profile_overrides.py -v` on native Windows and POSIX.
It exercises selection, config and mapping scopes, guided handoffs, cancellation,
redaction, checkout separation, activation guards, rollback, undo, shell cache
invalidation and literal paths. Select each PowerShell engine separately via
`DOTS_TEST_POWERSHELL`. The POSIX startup case uses Bash and any installed Zsh.

Use `python3 -B tools/bench_shell_readiness.py --baseline PATH --layout migration --with-tools --enable-native-tools --command-latency --reload` to compare the previous standalone entries with linked entries. Use `--layout linked` when both snapshots already use direct links. The baseline must be a public source snapshot containing the original templates and libraries. Run serially, with other tests stopped. The fixture enables the same available providers on both sides, using a minimal Starship theme. Include cold and warm first input, Tab and directory change, the next command, first uv completion where applicable and reload. Run `tools/test_shell_profile_hooks.py`, `tools/test_native_shell_tools.py`, `tools/test_nu_optional_tools.py` and `tools/test_shell_link_aliases.py` in addition to the startup suite. Test profiles cannot copy private history or universal variables.


Run `python3 -B tools/test_profiles.py` for owned-fixture detection, inheritance,
path/cycle refusal, bundle invalidation, nested private-hook redaction and local
bootstrap acquisition. Follow with shell environment, dispatcher, shell-init,
shared-shell, local-completion and installation regressions. Run
`tools/bench_shared_shells.py --baseline PATH --samples 3` sequentially against a
public pre-change snapshot. No test may source real private hooks or acquire a
remote checkout. Record actual Windows PowerShell 5.1/7, Linux and WSL evidence
separately from Termux and injected-platform results.

Run `python3 -B tools/test_shell_bootstrap.py` for standalone cold and warm entries, offline startup, Git-only clones, simultaneous launches and interruption. The Nushell PTY executes a definition from the new checkout on the first command and again in a fresh process. The installation regression `InstallationTests.test_durable_shell_rc_migrates_legacy_directory_and_undoes` covers verified directory migration, repeat setup, undo and a foreign-link conflict. Use `python3 -B tools/bench_shell_readiness.py --baseline PATH --samples 7 --cold-samples 3` for alternating before/after PTYs against a retained checkout. Add `--with-tools` to expose installed FZF, direnv, Starship and zoxide. Use `--command-latency` to time the next accepted command separately from directory completion. The default layout uses standalone entries on both sides. Use `--layout upgrade` to compare a linked installation to a standalone entry. `tools/test_shell_profile_hooks.py` checks the active and parent layers at first input. `tools/test_nu_optional_tools.py` covers native Nushell providers, directory changes and key ownership. `tools/test_native_shell_tools.py` exercises the Fish and Xonsh defaults and full tool opt-ins, including literal direnv exports and first-use directory jumps. `tools/test_shell_fzf_environment.py` checks inherited FZF options and option files, explicitly empty preview preferences and refresh behavior in the five locally available shells. The corresponding PowerShell cases are in `tools/test_powershell_init.py`. `tools/test_shell_bootstrap_windows.py` exercises concurrent acquisition, ACLs, Unicode paths and timeout on native Windows with Git for Windows and the selected PowerShell engine.

`python3 -B tools/test_fzf_preview.py` exercises renderer ordering, app aliases, missing tools, quoted filenames, FZF selection at three widths and the fzf-tab adapter. Native terminal evidence and platform-specific skips are recorded in the [startup and Config plan](../plans/init-config-refactor.md).

The personal startup tests in `tools/test_shell_profile_hooks.py` check the PATH inherited by the first command after a late profile hook adds duplicates, missing directories, a file and a broken symlink. `tools/test_nu_optional_tools.py` checks entries added by generated tool hooks. `tools/test_powershell_init.py` covers ordered cleanup and native Windows case and slash handling.

## Profile/debug diagnostics

Run `python3 -B tools/test_profile_debug.py` for profile views, read-only plans,
cache invalidation, PATH/command resolution, trace attribution, secret sentinels,
interruption/timeout and presentation boundaries. `dots debug test --list` lists
the smaller runtime-owned isolated suites. No automated diagnostic test uses
the developer's live startup. Native acceptance remains separate.

For the compact PATH and command modes, run `tools/test_debug_compact.py`,
`tools/test_debug_shell_shortcuts.py` and `tools/test_debug_native_shortcuts.py`
with `python3 -B`. They cover the complete PATH with matches and misses in order, palette spans at 40/80/120 columns,
alias precedence, literal declarations, function and binary sources, editor
arguments, shell-specific shortcuts and older route fallbacks. Run the completion catalog and native completion suites for
flag and operand changes. On native Windows, exercise both PowerShell engines,
the PATHEXT fixture, and a function loaded from a UTF-16 PowerShell script.

`python3 -B tools/bench_debug_startup.py --samples 7` measures the same isolated
public startup with diagnostic calls removed and with tracing disabled. Runs are
sequential and alternating; keep other suites stopped during measurements.

For detailed debug changes, run `python3 -B tools/test_debug_tracing.py`, then existing profile-debug, profiles/startup, shell-environment, dispatcher, native-controller and resource suites sequentially. Fixtures cover state categories, private/selected-value boundaries, nested source intervals, source maps, session isolation/cleanup, hook conflicts and data interfaces. Use `python3 -B tools/bench_debug_startup.py` for the existing disabled-instrumentation baseline; use `--recording` to compare disabled tracing with opted-in PATH recording, and report deep capture costs separately. No automated test runs a live personal startup chain.

## Retired environment and platform file IDs

Run `python3 -B tools/test_platform_retirement.py` with the environment, profile, catalog, operation, mapping and installation suites. Fixtures own homes, checkout copies, caches, receipts and backups. Verify inherited Ruby exports/PATH removal, read-only legacy recognition, no-op receipt preservation, canonical mutations, drift protection and undo/recovery. Native Bash/Zsh/Fish/Nushell tests run when installed; Windows PowerShell 5.1/7 and Xonsh runtime acceptance remain separate when unavailable.

## Wiki

Run `python3 -B tools/test_wiki_presentation.py` for Wiki display controls: Config save/discovery/validation/reset/inheritance and both completion frontends, actual human consumer output, exact data and ordinary redirected reports, icon/color independence, reader safety, Gum/FZF/numbered selectors, and owned 40/80/120-column PTYs. Follow with `tools/test_config_values.py`, `tools/test_style_config.py`, `tools/test_config_live.py`, `tools/test_config_alignment.py` and affected menu/config tests. The Wiki cases in `tools/test_menu_launcher.py` cover private two-client reader handoff. Native Windows terminal acceptance remains separate from shared-controller fixtures.

Run `python3 -B tools/test_wiki.py` for generation, navigation, data output, drift refusal, clone, interrupted-build recovery, rollback and undo. Run `python3 -B tools/test_wiki_git.py` for associated scopes, source-before-wiki publication, selected-index freshness, local-remote sync and partial failure. Follow with affected Git, submodule, command, native-controller and profile/bootstrap suites sequentially. All repositories, transports, homes, state and browser/editor substitutes must be test-owned. `dots wiki check --source-only` validates the actual source manifest without needing a wiki clone or credentials; the manually dispatched repository workflow runs it with generation regressions. Native Windows runtime and live GitHub rendering evidence are separate.

### Global less style checks

The less suite also installs the managed `dots:less` resource into an owned home and launches less 702+ directly with stale, empty and repeated mouse options, without shell initialization. It checks both wheel directions after light/dark color changes, literal inherited prompts, reversed scrolling, command-line mouse opt-out and catalog destinations for all four platforms. These catalog fixtures do not establish native Windows runtime acceptance.

Run `python3 -B tools/test_less_style.py` for isolated shell initialization/refresh, inherited ownership, explicit and empty overrides, disabled colors, old/malformed snapshots, and actual less prompts/search highlights/resets/Unicode/scrolling at 40/80/120 columns with light/dark palettes. Popup cases also exercise arrow/Page/mouse sequences, split escape sequences, search text and Escape dismissal while entering a search. It also checks inherited `LESS=-R` with wheel events sent through an attached private tmux client, verifying that less scrolls in both directions without entering tmux copy mode. It uses owned HOME/XDG roots, PTYs and tmux sockets. The shell-environment suite covers mouse option merging and repeated initialization with existing flags and custom prompts. Run the existing shell-init and menu-pager suites for integration, reader security and cancellation. Theme snapshot publication checks cover both publishers and disabled named color shortcuts. Missing PowerShell or unusable Xonsh engines are reported as skips; native Windows less retains stock colors.

## Bundled applications

Run `python3 -B tools/test_bundled_apps.py -v` and `python3 -B tools/generate_bundled_apps.py --check`. The integration suite owns all roots, compares standalone/Bash/native-controller output, exercises every route with literal arguments and nonzero statuses, and checks static completion without application execution. Combined lifecycle cases cover preview purity, install/repeat/uninstall, backups, drift, protected links, missing payloads and native launcher planning.

Run `python3 -B tools/test_file_platform.py`, `python3 -B tools/test_installation.py`, `python3 -B tools/test_installation_adapters.py`, `python3 -B tools/test_bash_dots.py` and `python3 -B tools/test_native_cli.py` sequentially for the affected shared boundaries. Run `python3 -B tools/test_bundled_app_cores.py` for the absorbed behavior suites in `blastoff/tests` and `pkgs/tests`. The runner explicitly excludes Blastoff standalone release/installer suites, which describe the retired distribution lifecycle. `tools/test_bundled_apps.py` and the Dots installation suites cover its replacement. The pkgs suite includes isolated legacy-helper fixtures and mocked package backends. Run `python3 -B tools/test_powershell_init.py` for the bundled Blastoff optional session adapter; missing engines are reported as skips. Package operations must use mocked managers. Source checksums and historical device reports do not validate the absorbed tree. Native Windows PowerShell 5.1/7, WSL and human visual acceptance remain separate from local Termux and injected adapter checks.

The bundled full-checkout lifecycle case also checks application assets through real setup/theme preparation and combined removal. The original stricter whole-theme repeat-install assertion remains separate; the 2026-10-28 Termux run reproduced its theme-republication failure with the unchanged HEAD installer. See [absorption evidence](../plans/bundled-applications.md#verification-evidence-2026-10-28).

## Application plugins

The pkgs core suite includes `test_update_commands.py` (aliases, read-only
per-manager parsers, JSON, scope/exclusions, partial failures, literal Codex
recipe), `test_cleanup.py` (current ownership, selection/cancellation, stale
manifest/provenance, terminal confirmation, native failure and retained records),
and `test_upgrade_output.py` (fragmented APT mirror errors, bounded summaries and
40/80/120-column private terminals). All manager effects use fixtures in owned
roots. Integration checks cover both dispatch surfaces and static menu/completion.

Run `python3 -B tools/test_plugin_reports.py -v` for report presentation and capture integration. It covers independent color/icon controls, precedence, plain popup layouts, shared resource styles, width-safe values, unchanged JSON/raw/completion bytes, frontend equivalence, and save success/cancellation using disposable configurations. Package inventories and diagnostics use mocked managers. Native private tmux clients exercise report capture, exact-client ownership and scrolling at 40/80/120 columns. Run the application core suites and affected menu/pager/resource suites alongside it; native Windows PowerShell 5.1/7 and Linux/WSL visual checks remain separate acceptance evidence.

`python3 -B tools/test_app_migration.py` uses synthetic legacy installations to verify preview/apply, constrained receipt paths, guarded content, retained unknown data, rollback, exact baseline restoration, drift and no-op repetition. `tools/test_bundled_apps.py` checks all plugin installation assets and dual application routes; `tools/test_menu_launcher.py` covers the application families. Continue using `tools/verify_anodize.py check` and `tools/test_bundled_app_cores.py` for application behavior. All package backends remain isolated/mocked; live migration verification must use read-only command and asset inspection.

Run `python3 -B tools/test_git_it_plugin.py` for optional submodule acquisition, checkout-relative dispatch, collision handling and installation receipt coverage in a disposable clone. The standalone suite runs from the initialized plugin with `python3 -m unittest discover -s tests -v`. Native Windows execution is outside the plugin’s supported platforms.

### Codex attention bridge

Run the following isolated Plan and Thinking regressions alongside the ordinary status and notification tests.

| Command | Coverage |
| --- | --- |
| `python3 -B tools/test_tmux_numerals.py -v` | Independent Termux tab, tmux session, window and count styles, whole-value boundaries, clipping, singleton suppression and unchanged indices |
| `python3 -B tools/test_harness_indicators.py -v` | Single-pane priority, single and suffix icons, Todo label suppression, literal count templates, quota fallback, hidden icons and mode colors |
| `python3 -B tools/test_harness_notifications.py -v` | Claude hook fixtures, Pi extension events, private tmux registration, setup and rollback |
| `python3 -B tools/test_codex_editor.py -v` | Isolated Neovim draft modes, embedded UI, mode propagation, Todo launch identity, renamed labels, clipped titles, cleanup and ordinary editor exclusion |
| `python3 -B tools/test_codex_plan_signals.py -v` | Exact title fields, foreground groups, compact and wide footers with space-aligned or middle-dot context percentages, idle prompts above blank rows in background windows, displaced or hidden cursors, idle Plan tokens on the lower row, active work taking priority over idle panes, worker exclusion of idle footer searches, complete and clipped thread IDs, chooser geometry, disabled detection, numeric-only results, timeout and malformed replies |
| `python3 -B tools/test_codex_plan_worker.py -v` | Old queue upgrade, fresh chooser matches, delivery identity, acknowledgements, red priority, inherited device arguments, child registration across idle periods, tool-only follow-ups, stale turns and duplicate stops |
| `python3 -B tools/test_codex_plan_views.py -v` | Light and dark private tmux sessions at 40, 53, 66, 80 and 120 columns, Plan-ready labels with matching edges, one compact marker, normal-weight idle Plan markers without dimming in selected and background windows, inherited open settings, explicit overrides, whole labels, hidden singletons, tab and session overflow and picker details. Real background bell and activity checks compare every label cell before and after window selection and verify that the session list still shows separate shell warnings |

`tools/test_config_discovery.py` and `tools/test_config_live.py` check Config browsing, completion and published tmux preferences. `tools/test_codex_vibration.py` checks field-by-field inheritance, explicit false/zero overrides, reset and undo. It exercises `dots debug alert --type plan-ready` with stand-ins. Actual Android appearance, vibration and matching a live Codex chooser require separate acceptance.

Run `python3 -B tools/test_codex_alert_types.py -v` for independent regular/finished native settings, legacy aliases, discovery/reset/undo, exact inert Android argv, typed completion, question acknowledgement/resolution/expiry, mixed-pane priority and legacy snapshots. `tools/test_config_layout.py` also checks one question/working/waiting/open slot, red questions and green completion labels on two private clients at 40/80/120 columns with light/dark backgrounds. These tests never invoke live device APIs. `dots debug alert --type finished` remains a separately invoked device test.

`python3 -B tools/test_codex_vibration.py -v` covers duration/force/count Config
editing, scope, defaults, static completion and popup drafts, invalid bounds,
dry-run/no-op/stale guards and undo. Android stand-ins verify exact flags, pulse
counts/gaps, cancellation, timeout/failure stopping and nonblocking helper
handoff/reaping. Debug fixtures exercise both controllers, JSON/human results
at 40/80/120 columns, missing tools, disabled delivery, zero count, non-Termux
refusal and help/completion/self-test purity without queue writes. Run alongside
the toast/alert and `tools/test_profile_debug.py` suites. Tests never send real
device notifications; Android appearance and native PowerShell remain separate.

`python3 -B tools/test_codex_toast_config.py -v` checks the five toast Config bindings, including alpha conversion and bounds,
exact Bash/native-controller output, completion, popup drafts, native source
annotations at 40/80/120 columns, guarded TOML changes, stale refusal, reset,
no-op and undo. Owned Android stand-ins verify foreground/background, all toast
positions, `-s` on/off, literal arguments and non-Termux suppression. Run this
alongside the alert/attention suites below; it does not send real device alerts.

Run `python3 -B tools/test_codex_alerts.py -v` for event lifecycle, focused suppression, acknowledgement, cross-socket deduplication, auto-approval retirement, excerpt erasure, exact mocked Termux argv/palette resolution, bounded subprocesses, setup preview/idempotence/undo/drift and private native tmux rendering. The maintenance setup tests require the optional dependency in `tools/requirements-codex-notifications.txt`. Run `python3 -B tools/test_codex_attention.py -v` for overview validation, socket/tab reuse, session aggregation, linked panes, clipping and unchanged menu data. Run `tools/test_codex_status.py`, relevant `tools/test_tmux_status.py` cases, and `tools/test_file_platform.py` alongside it; do not use live Android tools or Codex profiles as automated fixtures.

Native rendering uses harmless processes named codex, synthetic titles/events, private clients and test-owned HOME/CODEX_HOME/XDG roots. Alert tests run complete and Codex-truncated title UUIDs through native inventory, first-event focus suppression, approval, choice, completion, acknowledgement and Android stand-ins. A single running worker receives an input hook and the next completion callback. The stand-ins check the toast message prefix, red then green foreground arguments, and one vibration per event. These tests also check theme-colored edges around bold red alert text at 40/80/120 columns, reject malformed/nonfinal/ambiguous identities, include acknowledged/stopped collisions, and verify bounded read-only identity lookup. The startup suite `tools/test_termux_autostart.py` also checks cold/warm/fallback full initialization completes before attachment and integration-only startup never attaches. Keep actual Codex hook delivery and background-server settings reload, `/hooks` trust, terminal focus reporting and real vibration/toast acceptance explicitly separate. Measure status helper and worker timing when changing the polling path. Follow the [maintenance guide](../agents/guides/codex-notifications.md).

## Todo goals

Run `python3 -B tools/test_todo_editor.py` for literal editor invocation,
replacement and append, unchanged and unsafe buffers, concurrency and cleanup.
On POSIX a real Neovim PTY case also exercises the installed PowerShell bridge
when available. `python3 -B tools/test_todo_menu.py TodoPopup.test_editor_popup_belongs_to_the_invoking_client`
checks both actions on private tmux clients at 40, 80 and 120 columns.
`python3 -B tools/test_config_values.py Values.test_todo_use_editor_preference`
checks the Config picker, precedence, reset, completion and activation.

Run each of the following with `python3 -B` in sequence. The default sync tests use owned storage and synthetic servers or service managers.

| Suite | Checks |
| --- | --- |
| `tools/test_todo_discovery.py` | Active and archived pagination, filtering, incremental cursors and event gaps |
| `tools/test_todo_reconcile.py` | Private index, identity guards, reviewed changes, activation, descendant completion and interrupted delivery |
| `tools/test_todo_sync.py` | Offline views, CLI choices, promotion, hook filtering, stale prompts and worker scope |
| `tools/test_todo_progress.py` | Backend isolation, missing and locked stores, nested progress, turn changes, unlinks, archival, reconnect and expiry |
| `tools/test_todo_service.py` | Service ownership, trust boundaries, idempotent hook merge, rollback and per-platform adapters |
| `tools/test_config_values.py Values.test_todo_sync_preferences_and_activation` | Defaults, typed controls, transfer policy and activation |

`DOTS_TEST_COMPLETION_PREFIX=todo python3 -B tools/test_completion_catalog.py CompletionCatalog.test_all_routes_options_and_static_choices` checks static route contexts. The owned native Codex fixture also checks passive discovery, proposals, matching a checklist to an actual turn, a paused save and objective edit, two-way renames and native completion after the implementation transition. The popup suite covers Alt-T navigation and byte-preserving task reads at three widths. Use `DOTS_TEST_TODO_RUNIT=1 python3 -B tools/test_todo_runit.py -v` on Termux for a private runsvdir, localhost WebSocket, fake wrapper and owned hooks. It checks registration, background refresh from a Stop hook, local child completion before the next poll, unlinking, disable, uninstall and history retention. Live service continuity, trust and personal history imports are separate acceptance work.

Run `python3 -B tools/test_tmux_agent_rows.py` and `python3 -B tools/test_tmux_agent_client.py` for title precedence, separate Todo and Steps counts, mirrored panes, Plan mode redraws and private clients at 40, 53, 80 and 120 columns. For the goal picker, add `python3 -B tools/test_todo_tree.py` and `python3 -B tools/test_config_values.py Values.test_todo_checkbox_discovery_and_inheritance`. Check both layouts for searchable aliases, checked and unchecked rows, Unicode clipping and trailing IDs at 40, 80 and 120 columns.

Run `python3 -B tools/test_todo_plan.py -v` for subtree/brief bytes, explicit Plan Mode RPC, naming, resume/busy/uncertain delivery, local association locks and unsafe targets, scope/cwd, clipboard adapters and menu handoff. The Todo popup suite also covers list/brief export at 40/80/120 columns and private tmux windows at those widths with a fake authenticated Codex service, configured/literal Todo icons and unchanged Codex thread names. `DOTS_TEST_CODEX_NATIVE=1 python3 -B tools/test_todo_codex_native.py -v` opts into an installed native Codex app-server/TUI check using an owned home, a localhost model fixture and private PTY: it verifies naming, Plan Mode/restored reasoning and an early question that can be answered after attachment, followed by the TUI's normal implementation action and a confirmed transition to execution mode. This scripted model fixture proves transport/mode behavior, not autonomous model compliance with goal-writing instructions. It never connects to the user's server, account, hooks or conversations. This POSIX fixture requires an installed Codex runtime and the optional WebSocket dependency; it does not establish native Windows daemon/clipboard behavior or live-account delivery.

Run `python3 -B tools/test_todo_label_generation.py` for title normalization, reserved names and suffixes. Run `python3 -B tools/test_todo_labels.py` for scope-wide assignment, collision refusal, partial upgrades, token drift, atomic recovery and unchanged UUID exports and sync comparisons. Use `tools/test_todo_tree.py` and `tools/test_todo_menu.py` to exercise label previews and edits.

Run `python3 -B tools/test_todo.py -v` for isolated scope, Git worktree/configured project detection, lifecycle, hierarchy, filters, aliases/UUIDs, required project tags and tag editing, scoped legacy backfills, rename/limit/rollback/undo cases, schema-1 read/no-op/migration/undo, note append limits/cancellation, exact data, native literal bridge, completion, real Python 3.14 PTY help, exact semantic spans, safe editable text and transaction conflict/rollback cases. Run `python3 -B tools/test_todo_menu.py -v` for numeric layout/visibility and capability fallback contracts, real private tmux/FZF previews, live match-count resizing, rapid search changes, hidden-preview persistence, empty-search events, separate Gum creation/alias editing/multiline note input followed by completion, and exact-client selection at 40/80/120 columns and short heights. These suites own home/config/state/cache/project roots and never use live goals or sessions. `tools/test_installation.py InstallationTests.test_todo_command_and_skill_lifecycle` covers the standalone command and all three Todo skills, cross-profile registration, preview purity, backup/restoration of an existing skill, idempotence and preservation of project/global goal data during uninstall.

Run `python3 -B tools/test_todo_shells.py -v` for real Bash/Zsh/Fish insertion, isolated Zsh/FZF-tab selection when the public plugin is available, and PowerShell entry/completion when an engine is present. Set `DOTS_TEST_POWERSHELL` to require a specific engine; unavailability is then a failure.

Check generated static adapters with `python3 -B tools/generate_todo_commands.py --check`. Run affected Bash/native command, shared menu/launcher, file-platform/installation, and workspace resolver suites sequentially on Termux. Validate Bash/Zsh/Fish completion and actual Zsh/FZF-tab insertion separately from provider records; native PowerShell 5.1/7 completion, FZF keyboard behavior and skill-link privileges remain named native acceptance checks. Update docs, run the link/whitespace checks, then rebuild/check the local wiki.

## Profile configuration

Run `python3 -B tools/test_profile_config.py` for owned-root configuration edits, Bash/native controller data, inheritance, profile file overrides, mapping saves, regular-file copy installation/update/uninstall, migration preview/conflicts/idempotence, injected rollback and retained undo. It also checks human PTY output at 40/80/120 columns and exact redacted JSON. `tools/test_profiles.py` verifies profile setting changes invalidate startup bundles and unchanged warm startup avoids Python. Follow with affected profile/debug, shell environment/startup, file lifecycle, Git and theme consumer suites. Test homes, configuration, state and caches must be isolated, and writable profile checkouts must be test-owned too. Migration tests must never read live configuration or execute migrated hooks. Native Windows PowerShell 5.1/7 and native Linux/WSL runtime/terminal acceptance is a separate pending check when unavailable.

`python3 -B tools/test_style_config.py` verifies profile/default visual preference edits, inheritance, retained undo, scalar/JSON contracts, Bash/native-controller parity, narrow reports, safe native literal generation and profile-only inventories in owned roots. Run it with `test_profile_config.py`, `test_profiles.py`, `test_resources.py` and affected theme/consumer tests. Native Windows desktop and PowerShell runtimes still require their named acceptance checks.


## Configuration popup

Run `python3 -B tools/test_config_menu.py -v` for guarded review/save/reset/undo,
empty icons, app overrides, secret redaction, validation retries, profile/category
focus, exact data output, fallback and active-profile-only file handoff. Fixtures
own checkout/home/config/state/cache paths. Native tmux/FZF tests use a private
server and two clients at 40/80/120 columns, covering preview transport, empty-query
Back, default Cancel and explicit Save. Pair with `test_profile_config.py`,
`test_style_config.py`, `test_menu_launcher.py`, `test_menus.py` and `test_todo_menu.py`
when changing shared menu/input behavior, then Bash/native CLI metadata tests.
Native PowerShell 5.1/7 terminal input, FZF previews and save/undo remain a separate
acceptance check when those runtimes are unavailable; Python frontend fixtures do
not establish native Windows terminal behavior.

## Core registry and generated profile environment

Run `python3 -B tools/test_profile_backend.py` for schema-2 joins, missing mappings, registry/profile tracking and undo, platform edits, alias CLI/popup, collisions, application templates, cleanup and native map rendering. Tests own checkout/home/state roots. Run profile/config/menu, file lifecycle, shell environment/init and native adapter suites sequentially on Termux. Capture effective inventories before migrations and measure cold/warm startup with the same owned fixture. PowerShell/Xonsh engines and native Windows/Linux/WSL desktop acceptance must be reported separately.


## Live visual configuration

Run `python3 -B tools/test_config_live.py` for precedence/provenance, unused-key handling, guarded publication and undo, failure/stale-input behavior, inactive/no-op changes, exact CLI data and private multi-server tmux ownership. Add the existing style-config, profile-config, config-menu, Todo presentation, shell and theme suites for affected consumers. All state and application targets must remain fixture-owned. Record native shell/platform limits separately from controller tests.

### Configuration coverage checks

`tools/test_config_menu.py` also checks key-only `config set KEY` dispatch into existing typed editors, semantic/native palette choices (including duplicate hex values and differing same-name colors), no-refresh review/save, undo, cancellation, stale guards, scope and missing-tool/data refusal. Its private terminal case invokes the Bash and shared native frontends directly at 40/80/120 columns, checks the selected color and default-Cancel/Save/Ctrl-C outcomes, and keeps the other tmux client untouched. These are Termux/controller checks; native PowerShell runtime acceptance remains pending.

The Config review layout case captures a complete client redraw in an owned terminal and asserts that Cancel and Save appear on the same screen before navigation. It covers 40/80/120 columns, automatic/percentage/fixed/fitted popup heights, very short layouts, default cancellation, Save selection and a second client that must remain untouched. Transcript-wide matches alone do not establish simultaneous visibility.

Run `python3 -B tools/test_config_alignment.py -v` for fresh get/set/unset/explain completion with native weather present, invalid optional TOML, actual Zsh Tab input, guarded width edits and next-invocation activation. It covers fixed/percentage/spacing-only Python and Bash rows, Unicode cells, exact data output, compiled Bash/Zsh literal settings and invalidation, and private multi-client Config popups at 40/80/120 columns. Run resource, config/live/weather/menu and shell suites sequentially. Native PowerShell and desktop Linux/WSL acceptance remain separate from shared-controller and Termux evidence.

The shared-menu fit case compares emitted FZF dimensions with the displayed percentage column at each width, guarding against a second fit calculation after row layout. Multiline records also exercise width/height measurement and stable selection identities.

Run `python3 -B tools/test_menu_popup_config.py` for dedicated popup settings: guarded CLI/browser saves and inheritance, validation, plain/inline fallback, protected FZF arguments, native host flags and private Termux tmux/FZF borders, colors and placement at 40/80/120 columns. Add the shared-menu, config-menu and Todo-menu suites when changing selector behavior. These fixtures do not establish native Windows or desktop Linux/WSL visual acceptance.

This suite also covers finite-value discovery/dialogs, Bash/Zsh/Fish and shared native value completion, size validation, client bounds, inline height, preview budgets and actual percentage/fit/fill invocation on differently sized private clients. Include `tools/test_menu_pager.py` for reader sizing and capture lifecycle, and focused metadata/completion regressions for command changes.

Run `tools/test_config_audit.py`, `tools/test_config_values.py`,
`tools/test_config_presentation.py`, `tools/test_config_wttr.py`, `tools/test_fzf_config.py`,
`tools/test_config_layout.py`, `tools/test_nvim_config.py` and
`tools/test_todo_tree.py` with `python3 -B`. They cover static scan exclusions,
typed/null/native-key resolution, retained native TOML edits, safe FZF projections,
private tmux placement, copied public Neovim consumers and filtered ancestor
protection. Run the affected existing config/live/menu, Todo, weather, theme and
shell suites sequentially. `tools/test_todo_menu.py` includes native private
popup checks at 40/80/120 columns. Fixtures are separate from actual Windows,
Linux/WSL desktop and live-device activation evidence.

For short Config keys, run `python3 -B tools/test_config_discovery.py`, `python3 -B tools/test_config_identity.py`, `python3 -B tools/test_unified_preferences.py` and `python3 -B tools/test_preference_files.py`. These cover paired spellings, the nested list report, retained migration and split-file ownership. Run `python3 -B tools/test_nvim_catalog.py` for the offline inventory and provider bindings, `python3 -B tools/test_nvim_dashboard.py` for plugin-independent header rendering, and `python3 -B tools/test_anodize_nvim.py` for palette publication and the running editor. Use isolated homes, state, Neovim configurations and plugin fixtures.

## Existing-source registration

`tools/test_files.py` covers Termux PREFIX resolution, inactive-platform behavior, invalid roots, traversal rejection and absolute-to-template conversion. `tools/test_file_registration.py` covers prefix-link preview, registration/receipt ownership, repeated no-op and undo in an explicitly owned temporary PREFIX. Prefix-aware tests must never inherit the developer's real package installation as a writable destination.

Run `python3 -B tools/test_file_registration.py` after `tools/test_file_platform.py`, plus affected file operations, catalog, mappings, profile backend, picker, installation, repair, Bash and native-controller suites. The registration fixtures own their profiles/home/config/state and cover existing relative links, nested external links, registry/profile transactions, receipts/uninstall, stale previews, backup replacement, rollback, interrupted recovery, scan grouping and idempotence. Presentation acceptance uses owned terminals at 40/80/120 columns; actual PowerShell 5.1/7 and native Linux/WSL remain separate acceptance checks.

## Package workflow acceptance

Run `python3 -B -m unittest discover -s plugins/pkgs/tests -p 'test_akg*.py'`, `python3 -B tools/test_akg_config.py` and `python3 -B tools/test_akg_completion.py`. The isolated Termux fixtures cover executable detection, forced modes, database and source conflicts, disabled AKGUR, holds, scoped upgrades, native failures, redirected streams and manifest round trips. Confirm that dry-run and direct Tab completion never launch akg. Exercise both package entry points through `tools/test_pkgs_integration.py`. For the six direct shell adapters distinguish generated or bridge records from native shell evidence. Check Zsh with fzf-tab at 40, 80 and 120 columns, including previews, group switching, name-only filtering and literal insertion.

Run `python3 -B tools/test_bundled_app_cores.py pkgs` for the package core, including
`plugins/pkgs/tests/test_workflows.py`, then
`python3 -B tools/test_pkgs_integration.py` for Config/popup/menu/setup boundaries.

Check the PKGS wordmark through both launchers in private terminals and Dots menu captures. Cover bare invocation, help flags, subcommand help, upgrades with fake managers, upgrade dry-runs and all upgrade listing aliases. At 30, 40, 80 and 120 columns, verify the exact five left-aligned lines in theme `cyan` or plain text, then one blank line before the heading. At 29 columns, verify the whole block is absent. Check that live progress leaves one copy in scrollback across multiple managers. Compare raw, JSON, redirected and error output, unrelated operations and static `dots help pkgs` with their original bytes.

`plugins/pkgs/tests/test_sudo_transactions.py` exercises native terminal prompting with fake sudo and package managers. Check that retries keep the prompt visible, credentials stay off the captured streams, and detaching or interrupting the command returns the expected status. Real Linux and WSL sudo policies require separate native checks. RubyGems fixtures replay the private-file warnings through the package planner and public entry points and compare compact success, failure and raw output.

`plugins/pkgs/tests/test_termux_upgrades.py` covers forced mirror checks once per native plan, APT/pacman routing and mismatch refusal, missing-download flags, policy/explicit-target boundaries, native failure/opt-out, changed-version summaries and intermediate overall percentages during single- and multi-manager upgrades in private 40/80/120-column terminals. Integration fixtures exercise both command forms and aliases with fake pkg; they never select live mirrors or upgrade host packages. The direct APT fallback, Linux/WSL argument behavior and raw output are fixture evidence, not native desktop acceptance.
Unmet-dependency fixtures check the package relation, native remedy and exit 100 when the two output streams arrive in either order.
`python3 -B tools/test_pkgs_publish.py` exercises manifest updates in both Git
frontends with fake managers and temporary local remotes. Its portable WinGet fixture checks that a large inventory prepares the Windows manifest with one bridge request, preserves manual choices and blocks on a failed scope query. Wiki integration also
covers manifest-before-source-before-wiki publication. Test profile defaults,
Escape returning to the same menu/query, preserved pins/disabled/absent entries,
repeat-safe updates without a controlling terminal or `--yes`, retained update
undo and ordinary snapshot replacement approval, dry-run/cancel purity,
inventory/drift failures and exact
manifest-only staging in addition to the existing selection.
Package workflow transactions use fake managers and owned home/config/cache/state roots;
the native npm fixture described below uses a disposable prefix and local registry.
Coverage includes no-TTY installs/upgrades/refresh, install-picker selection/cancel,
native Termux approval flags, dry-run purity, retained removal/restore approval,
manager failure statuses, manager-free styled help at 40/80/120
columns, exact APT advisory filtering, batched Python ownership, delayed export
stderr progress and query deadlines, scopes/skips/recipes, Go metadata/helper fallback,
concurrent streams and cancellation, raw bytes, manifest pins/repeat restore, guarded
exports/config, package-before-file ordering, source-update forwarding and Windows
refusal. Existing bundled-app, report, Config/menu and installation suites provide
regression checks. Run file-platform checks before installation suites; metadata
generation uses `python3 -B tools/generate_bundled_apps.py --check`.

`plugins/pkgs/tests/test_upgrade_output.py` also exercises long fake APT/pip/uv
streams reduced to compact upgrade results, bounded diagnostics, npm E404,
unknown failures, partial prompts, continued independent managers, counted skips,
full raw/redirected/dry-run paths and actual 40/80/120-column PTYs. A fake manager
disables terminal newline translation to verify restoration and readable output;
no real package manager runs.

`plugins/pkgs/tests/test_install_output.py` covers the shared compact install
view, aliases, picker acceptance/cancellation, policy exclusions, multiple
targets, custom recipes, raw bytes and actual failures. It checks native
APT/pacman package events, npm/pip/Go activity and quiet time, bounded diagnostics
and action-specific mirror advice. WinGet fixtures preserve exact IDs and scope
while emitting one manager result. The upgrade-output PTYs also exercise install
at 40/80/120 columns with plain/color, failure/interruption and terminal-state
restoration. Integration checks compare standalone, Bash Dots and shared native
controller entry points. These fixtures do not establish native Windows,
Linux/WSL or real package-install acceptance.

`plugins/pkgs/tests/test_remove_output.py` covers uninstall/un/remove aliases,
manager/target review before confirmation, cancellation, no-TTY refusal without
approval, installed-only preflight, raw/redirected output, partial-command
failures, native removal stages and WinGet scope/ID preservation. Install/removal
summary tests retain full wrapped names at 40/80/120 columns, deduplicate selected
identities, avoid additional inventory queries and omit success lists on failure.
The shared private PTYs include removal success, failure and interruption; Dots
integration compares remove-alias results across all available entry points.

`plugins/pkgs/tests/test_upgrade_summary.py` verifies changed-version names,
no-op repeats, selected/system scopes, skipped targets, new-dependency exclusion,
bounded/unavailable inventories and unchanged native status. It checks that raw,
redirected and dry-run modes add no inventory reads. Native npm deprecations are
filtered together with the exact routine force/allow-scripts notices without consuming warning slots or failure tails, while other warnings,
errors and raw notices survive. The actual renderer resolves the skipped suffix
through a fixture palette and CLI style override at 40/80/120 columns, independently
of success status and with plain/NO_COLOR behavior preserved. Integration compares
the Updated field across standalone, Bash Dots and shared-controller entry points.

Package results and progress tests check bold theme `accent` for managers and bold `bright_magenta` for package names, alongside ANSI fallbacks, package-only spans, narrow wrapping, NO_COLOR and timer reset. Shared progress PTYs exercise safe structured spans, display-cell clipping and nested restoration. A native fake pip sequence emits successful resolver conflicts before a failed build and a later successful update. All entry points preserve partial results and prioritize the build error.

Real FZF tests cover install, search and uninstall at 40, 80 and 120 columns. Compare typed and initial queries against a short description that competes with an exact package name. With FZF 0.60+, also check a match inside a name and keep the selected package while searching descriptions. Verify the sharp preview frame and Ctrl-X with inherited hidden previews and explicit layout overrides. Install and bundled fuzzy install completion should open with a visible preview and installed candidates hidden. Check descriptions against theme `light_foreground` or their Config override, separators and shortcut hints against `colors.pkgs.muted`, and the preview frame against `lighter_background`. Cover Alt-I in both directions, explicit `--installed`, the native show/hide action, optional `[i]` and `[e]` markers, and literal selections through uninstall aliases and fuzzy completion.

`tools/test_pkgs_styles.py` verifies canonical package color controls, guarded
profile saves/reset, next-invocation activation, inheritance, fallback roles and
actual report/preview/stream/progress consumers at 40/80/120 columns. Package core
compatibility tests use an isolated Python environment and local wheel/source
fixtures to prove compatible-version retention without executing the source build
backend. RubyGems fixtures exercise a runtime that disables self-updates with empty and populated inventories. They check the compact skip count, the reason in dry-run and raw output, and a verified ordinary gem update. A runtime that permits self-updates exercises native failure boundaries, configuration opt-out and truthful version summaries. Npm receipt tests cover
verified repeats, reinstalls, missing artifacts, content drift during approval,
corrupt receipts and noninteractive behavior.
They also cover parent/dependency rebuild ordering, final metadata/fingerprint/storage failures and failed/interrupted batches. `test_npm_updates.py` covers automatic global candidate filtering, current-only plans, explicit/project/custom-recipe boundaries, policy/source exclusions and malformed/failed native queries. The integration suite exercises repeated automatic upgrades and dry-run on standalone/Dots/shared-controller aliases at 40/80/120 columns, retaining raw/redirected results and query failures.
The npm fixtures include several dependents sharing one direct package and a separate outdated nested copy of a current direct package. Check the native wanted version and the number of direct targets in both the listing and upgrade plan.

Pip output cases cover native byte counts, unknown totals, package/stage changes,
partial build messages, elapsed silence without terminating the process, progress
capability/override handling and unchanged raw/redirected environments.
`plugins/pkgs/tests/test_npm_global.py` runs installed npm/Node against a loopback
registry with an owned global prefix, cache and configuration. It reproduces
`EBADPLATFORM` from an unrelated foreign-platform package during a named global
update, then verifies the adapter's targeted install updates only the selected
package and preserves the foreign package. Lifecycle scripts, audit and notifier
requests are disabled in the install fixture; no host package installation or
registry credentials are used. A separate owned-prefix rebuild fixture runs a
harmless marker-writing script only for an explicitly approved exact package
version, leaving another package blocked and the user-config fixture unchanged.
It checks native global inventory (including missing resolved URLs) and script
completion events. These fixtures require POSIX and available npm/Node and
otherwise skip.

The install fixture also runs the real candidate query through automatic planning: after updating the selected target, a second plan has no install command and preserves its file identities. No approval or script execution occurs on that unchanged repeat.

`plugins/pkgs/tests/test_pip_partial.py` verifies per-package upgrade continuation,
target-specific errors, truthful partial update names, recipe hooks/replacements,
literal flags and interruption. `test_npm_scripts.py` verifies separate default-no
approval, no --yes bypass, metadata drift, malformed output, no-TTY refusal,
native script evidence and failure status. Private terminals exercise yes/no,
EOF and Ctrl-C, including 40/80/120-column fallback prompts. Integration compares
partial pip results across standalone, Bash Dots and the shared native controller
using an owned fake Python module; no host pip operation runs.

`plugins/pkgs/tests/test_upgrade_compatibility.py` covers automatic Termux pip/uv wheel policies, native build/binary overrides, named targets, recipes and unchanged non-Termux arguments. Its real uv fixture owns tool/bin/cache/Python roots, disables downloads and indexes, and uses local wheels plus an instrumented source archive. It verifies compatible dependency retention without running the source backend, saved `no-build` settings, subsequent compatible updates and nonzero failure when no wheel can satisfy the request. Missing uv skips this native fixture. The uv integration case covers standalone/Bash/shared-controller entry points, dry-run, compact results at 40/80/120 columns, native failure status and raw/redirected output with a fake manager. These checks do not upgrade host tools.

Npm activity cases cover scoped/encoded package names, fetch/cache/retry/error
events, lifecycle stages, quiet time and preservation of the last known stage.
Progress labels exclude URL credentials/query strings and script commands. Tests
cover explicit logging overrides, unchanged raw/redirected environments and
40/80/120-column PTYs. The owned native npm fixture verifies info fetch events
reach the parser and explicit CLI silence overrides the child environment.

`plugins/pkgs/tests/test_go_updates.py` verifies newer-only native Go selection,
unchanged/prerelease/build-metadata versions, deduplicated module queries, bounded
project-independent lookup settings, malformed/failed queries, source/skip guards
and explicit recipe semantics. Workflow fixtures prove a present helper is never
selected automatically, dry-run does not install, and native installs need no TTY.
Compact-output cases name each tool before output, retain it through dependency
messages and silence, and exercise actual private PTYs at 40/80/120 columns with
success, failure, cancellation and terminal restoration. No host Go tool is built
or updated by these tests; native Go toolchain acceptance remains separate.

Local Termux fixtures do not establish native Linux/WSL or PowerShell 5.1/7 behavior.
Native pending acceptance covers portable Windows format/manifest/Config paths and
WinGet package preparation and scopes, Linux/WSL manager scopes/privileges, real manager updates,
and terminal prompts/progress at 40/80/120 columns. No live package changes are
needed to run these isolated suites. See [the focused plan](../plans/pkgs-workflows.md).

`python3 -B tools/test_config_list.py` verifies that fallback previews preserve
the existing key set, never execute native configuration or inventory additional
options, respect profile/default scope, and retain exact declared JSON values.
It covers literal FZF styles and source precedence, repeated category arguments,
errors, shared frontend completion, and plain/colored views at 40/80/120 columns.
The app-scoped cases compare profile and default values, singular and plural
selectors, app names that also name categories, native FZF settings, file
mappings and environment redaction.

Use the same suite for terminal tree and classic layouts, their command flags,
box widths, redirected reports and exact JSON. `tools/test_config_browsing.py`
covers the classic report, and the Config value and completion suites cover
`config.list_view` and the layout choices.

## Selective setup and WinGet

Run `python3 -B tools/test_setup_components.py`, `python3 -B tools/test_setup_wizard.py`, `python3 -B tools/test_setup_leaf.py` and `python3 -B tools/test_setup_fonts.py` and `python3 -B tools/test_setup_stages.py`, then the existing installation/adapters and affected package/font/Config/menu suites. `python3 -B -m unittest discover -s plugins/pkgs/tests` includes structured WinGet scope, pin and literal-argument fixtures. Tests own all target homes/config/state/cache and fake package/build boundaries. The wizard suite uses actual POSIX PTYs at 40/80/120 columns. Native Windows PowerShell 5.1/7 and native Linux/WSL remain named pending acceptance; fixtures are not native evidence.

The installer Leaf fixtures cover pinned/locked orchestration, verified reuse, original-command restoration, refusal of foreign links and changed source/artifacts, safe acquisition retry, and preservation of the existing command after patch/test/build/consumer failure. They do not replace a real locked Rust build. Standalone Todo goal `2aa8ff8e6974413482e72c076c1e2459` owns that real-build acceptance, currently blocked by proxy HTTP 403 for GitHub/crates.io. Resume with the pinned build and both `LeafTheme.test_real_inline_syntax_colors_and_failures` and `LeafTheme.test_real_dark_light_tui`, retaining isolated roots and real-artifact publication/reuse/restoration evidence. See the [acceptance split](../plans/installer-update.md#deferred-real-leaf-verification).

## Documentation topics and complete manual

Run `python3 -B tools/test_wiki_topics.py` for source-only ranking, duplicate/Unicode headings, fenced examples, no-match behavior, unchanged literal/raw data, section and whole-page selection, and both controller/completion paths. The current corpus checks top-three relevant results for `config precedence`, `environment variables`, `nvim themes`, `files rollback` and `wiki search`.

Run `python3 -B tools/generate_dots_manual.py --check` and `python3 -B tools/test_manual.py` for deterministic static coverage, roff escaping, optional mandoc lint/rendering, and temporary-prefix/home installation lifecycle. Run `tools/test_file_platform.py` before installation safety tests. Manual fixtures cover platform destinations, core selection, preexisting links, collisions, source drift, rollback, interrupted recovery, idempotence and drift-safe removal. Native viewers and PowerShell evidence remain separate from adapter fixtures.

Changes also run the affected wiki/wiki-Git, command/completion, menu/pager, installation and native-controller suites sequentially. The manually dispatched repository workflow checks manual freshness and these focused documentation regressions on Linux and Windows. `python3 -B tools/verify_docs.py`, source-only wiki validation and `git diff --check` cover source consistency; local wiki regeneration is an explicit retained transaction.

Run `python3 -B tools/test_config_identity.py` for app glyphs, shared and renderer-specific colors, alias compatibility, Config discovery and editing, and native-map ownership in isolated roots.

Configuration discovery and component acceptance: `python3 -B tools/test_config_discovery.py` checks canonical aliases, interrupted migration/undo/stale guards, symbolic references, cached candidates and native literal formats. `python3 -B tools/test_config_browsing.py` covers smart style/icon endpoints, filtering/sorting, finite Allowed values, categorized human trees, compact exact color/style previews and icon color provenance at 40/80/120 columns and exact data/frontend contracts. It compares menu/status/resource samples with their consumers, checks native rule inheritance and per-entry overrides, and prevents another profile from borrowing the active publication. `python3 -B tools/test_config_completion.py` drives real native Tab insertion, full-key defaults, consumed `..` branches, Allowed values and Zsh fzf-tab blank-query selection/cancellation in owned shells. `python3 -B tools/test_config_layout.py` tests generated controls with private tmux clients at 40/80/120 columns, span isolation, alerts and reload/provider failures. `python3 -B tools/test_config_activity.py` exercises published activity markers, singleton labels and session borrowing with native process/title transitions. Run these alongside the existing config, popup, style, tmux and Fonts/weather suites, sequentially on Termux. Native PowerShell 5.1/7 and desktop Linux/WSL remain separate acceptance environments.


## Bootstrap, backups and links

Run `python3 -B tools/test_setup_dependencies.py` for manager mappings, dry-run boundaries, package exclusions, verified releases, publication order and rollback. `python3 -B tools/test_setup_stages.py` checks stale inputs and failed preparation. Use `tools/test_bootstrap_entry.py` with local Git and fake providers for piped and clone entry points, incomplete streams and focused runtime repair. `tools/test_installation.py` and `tools/test_files_repair.py` exercise selective startup migration, mutable Fish and Nushell data, guarded bridge recovery and receipt preservation. Full integration fixtures must disable dependency acquisition unless every provider is replaced by a test implementation.


Run `python3 -B tools/test_file_platform.py`, then `tools/test_backup_catalog.py`, `tools/test_backup_cli.py`, `tools/test_safe_link.py`, `tools/test_bootstrap_entry.py`, `tools/test_bootstrap_integration.py`, and `tools/test_blastoff_links.py` with Python `-B`. They own home/config/state/cache roots, fake prerequisite managers and local acquisition repositories. Continue with affected installation, shell, menu and metadata checks. Native Windows bootstrap/official installer/Developer Mode/5.1/7 checks require a separate owned native machine; fixtures never install host packages or change Developer Mode.

For a bounded POSIX transaction/Bak batch, select `tools/test_backup_cli.py BackupCLI` and `tools/test_backup_completion.py Completion` explicitly; the latter imports the CLI class and otherwise repeats its tests. Pair these with file-platform, backup-catalog, file-operation, safe-link and backup-shell-completion runners. Use an owned outer executable/environment boundary and process-group deadline: the existing file-operation suite contains child calls and PTY failure paths without complete per-call cleanup. The [cross-host guide](../agents/guides/testing.md#cross-host-acceptance-handoffs) applies to source snapshots, Termux loader prefixes and retained evidence.

Native Windows uses `python -B tools/test_backup_cli.py NativeBackupCLI -v` separately with `$env:DOTS_TEST_POWERSHELL='powershell'` and `$env:DOTS_TEST_POWERSHELL='pwsh'` (an explicit executable path is also supported). A missing requested engine is an error, not a passing skip. These six cases exercise the actual PowerShell Bak and link bridges with no Bash: literal/empty operands, exact JSON/quiet output, default move, occupied-target backup and retained restore, mutation-free previews/refusals, payload drift, deletion approval, and unchanged absolute/relative links. Every consumer/source/profile/state root is owned. The fixture precreates standard owned AppData directories and suppresses child-process .NET Core startup-profile gathering with `DOTNET_MultiCoreJitNoProfileGather=1`, following the [upstream test isolation pattern](https://source.dot.net/Infrastructure.Tests/Shared/PowerShellProfileOptimizationDefaults.cs.html). Windows PowerShell 5.1's Framework runtime still writes its profile: only a regular, non-reparse `AppData/Local/Microsoft/Windows/PowerShell/StartupProfileData-NonInteractive` and its precreated parent directory's modification time are exempted from byte/mode/mtime snapshots. Negative controls reject unrelated cache writes and a directory at that exact filename; all other home/config/data/state/cache entries stay checked. Native file-platform and backup-catalog checks precede these bridges. The POSIX shell-completion fixture does not establish native Windows editor acceptance.

`tools/test_shell_link_aliases.py` invokes `.ln` through available native shell
adapters. `tools/test_bundled_app_cores.py blastoff` adds an outer owned HOME/XDG
boundary around the application fixtures. Tests must override inherited XDG state
as well as HOME. Independent active/source tests explicitly choose
`--replace-link`; linked edit/switch tests exercise the default.

The backup follow-up adds owned-container cleanup, missing-payload cleanup, extra-file preservation, container races and reverse rollback to `tools/test_backup_catalog.py`. Blastoff `test_shared_backups` covers shared catalog creation/list/restore/deletion, Bak interoperability, profile storage preferences, preview and concurrent drift. Existing legacy deletion fixtures remain explicit old-format pairs. `test_completions` verifies shared UUIDs through available Bash/Zsh/Fish callbacks, and `test_fzf_options` includes the full Dots defaults without spurious warnings. Run them through the isolated `tools/test_bundled_app_cores.py blastoff` runner; native Windows completion remains a separate acceptance check.

### Separated preferences and Bak completion

Run `python3 -B tools/test_preference_files.py` for shared/profile destinations,
source-wins imports/exclusions, layout equivalence, stale guards, retained undo,
repeat no-op, Termux-style promotion and Config draft destinations. Run
`python3 -B tools/test_backup_completion.py` for standalone/nested grammar,
choices, IDs, literal paths, malformed catalogs and six-adapter registration.
Run `python3 -B tools/test_backup_shell_completion.py` for completion through
installed native shell adapters in owned initialization roots. Use existing
Config/style/menu, profile-backend, shell-init and command metadata
checks for integration; distinguish actual shell runs from native Windows
PowerShell 5.1/7 acceptance. All fixtures own home/config/state/cache roots.

Bak registration checks verify emitted shared completion names and their Nu/Xonsh consumers, rather than expecting embedded names in those adapters. Zsh initialization retains `compaudit` while excluding insecure function directories with `compinit -i -D`; an owned insecure-path regression confirms exclusion, no poison execution and working Bak completion. Missing shell runtimes remain named skips. Shell children retain the outer owned `TERMUX__PREFIX` as well as `PREFIX`, `TERMUX_VERSION` and the inspected loader inputs; this does not authorize using the live Termux prefix as a fixture.

`tools/test_profiles.py` also verifies that creating, editing or removing a
separated `config.json` invalidates Bash/Zsh startup bundles, with Python-free
warm reads after regeneration.

## Retained tmux widget checks

Run `python3 -B tools/test_tmux_widgets.py -v`, then the existing tmux status, Gitmux, Config layout and weather suites sequentially. The widget suite covers private atomic records, corruption/special files, timestamps, concurrent scheduling, expired reservations, bounded provider output/descendants, retained readings and expiration, Git identity changes, solar boundaries/rollover/timezone changes, geo acquisition intervals/backoff, and Config publication. Existing layout fixtures inject daylight tokens; the widget suite checks actual solar retention separately. Private terminal acceptance includes 40/48/80/120 columns, stable battery marker space and two clients. Never use live Android/weather acquisition or reload the user's server as a test.

## Shell completion colors

Run `python3 -B tools/test_completion_catalog.py -v` to check every first-party
route, intermediate namespace, option context and statically enumerable first
argument/option choice. It derives cases from command headers and bundled
metadata, replaces action bodies with failure sentinels, and checks semantic
types, ANSI absence and the exact ordinary record projection in an owned
checkout. Dynamic values still require each provider's owned fixtures.
For a focused rerun, set `DOTS_TEST_COMPLETION_PREFIX`, for example
`DOTS_TEST_COMPLETION_PREFIX='files migrate' python3 -B tools/test_completion_catalog.py -v`.
The report labels filtered runs; leave it unset for complete coverage.

For the associated project checkout inventory, run
`python3 -B tools/check_project_completions.py --repos-root ~/repos --check`.
Add `--json` for the structured report. This bounded read-only check identifies
canonical completion owners, aliases, historical copies and non-CLI projects.
Missing sources, untyped/custom unmapped groups and new unreviewed projects fail
the check. It never executes project code or claims installed freshness.
`python3 -B tools/test_project_completion_audit.py -v` verifies that discovery in
owned fixtures. Command trees stay in their existing parser/metadata sources.

Run `python3 -B tools/test_project_completion_menus.py -v` for real FZF-tab menus
from available battery, git-it, gitsub, paint, leaf and codex-termux completion
sources. `DOTS_TEST_REPOS_ROOT` selects the checkout directory. It extracts literal
embedded completion scripts into owned roots without executing project actions.
It verifies native insertion and exclusion from Dots display/search overrides.
Missing source checkouts are reported; absent checkouts are not native evidence.
For bundled standalone names, also run pkgs' `tests/test_completion_types.py`,
Blastoff's `tests/test_completions.py`, and Anodize's typed-provider case in
`tools/test_anodize_integration.py`. These complement the Dots-prefixed route audit.

The [completion CI workflow](../.github/workflows/completion-checks.yml) runs the
catalog, record, inventory-fixture, Zinit lazy-loader and bundled-provider checks on Ubuntu.
It also checks native input highlighting with a pinned public FSH source checkout;
fixtures copy that source into disposable roots without installing it.
It does not require personal projects or claim hosted CI has run locally.

Run `python3 -B tools/test_completion_colors.py -v` sequentially with affected
profile/preferences, Config, startup, shell and completion regressions. The
runner owns HOME/XDG/checkouts, copies the available public FZF-tab plugin and
uses PTYs without personal startup files. `DOTS_TEST_FZF_TAB` can select an
existing plugin checkout; the runner never installs it. Missing optional
executables skip the relevant native tests.

The normal-startup case uses the public Zsh entry point and copied Zinit/plugins
in owned roots, including reload. It checks exact `dots git<Tab>` insertion,
native input highlight ranges and the following subcommand menu. Direct plugin
loading alone cannot establish startup integration: Zinit's lazy wrappers differ
from builtin autoloads. A separate hermetic test proves helper materialization
does not execute plugin functions and restores wrappers on interface mismatch.
Run `python3 -B tools/test_fsh_dots.py -v` for the native FSH callback, theme-disabled
startup, custom overrides, aliases, native syntax fallback, no command execution,
and actual Tab insertion. Control-flow comparisons preserve `case` arms and
subsequent native syntax. It copies an available public FSH checkout into owned
roots; `DOTS_TEST_FSH` can select that checkout. Missing FSH is an explicit skip.
The private FSH editor and Blastoff autoload fixtures use `compinit -i -D`:
security auditing remains enabled, insecure host function directories are
excluded, and no completion dump is written. They must neither answer an
interactive trust prompt nor use `-u`/`-C` to bypass the audit. The FSH regression
adds a test-owned world-writable completion directory, proves `compaudit` detects
it, verifies its path/provider is excluded, and still requires exact Tab
insertion, expected highlight regions and no command execution. The ordinary
editor case remains separate; deadlines and runtime shell policy are unchanged.
Blastoff additionally enrolls only native `grep` in an owned tool directory for
Zsh's local group-audit fallback during initialization, then restores its empty
PATH and verifies `grep` is unavailable before invoking completion. Its separate
insecure-directory case covers this boundary; the completion provider must still
work without external tools.

Acceptance covers 40/80/120-column Git/Dots menus, unchanged native Git/foreign
provider rendering before and after Dots completion, name-only matching with
visible descriptions, independent semantic and description colors, exact editor
insertion, group cycling, multi-selection,
cancellation, control-bearing words, spaces/Unicode/leading-dash files, symlinks,
plain/disabled modes, native Zsh fallback, adapter reload and incompatible-plugin
fallback. Config checks include literal typed records, preference reset,
next-prompt activation without publication and last-good refresh. Visible
headings and brief/hidden headings must preserve the same types; first-party
delegated providers and standalone names must obey the same shared color
preferences. Test initial type-colored headings, the switched group's bold cyan
heading, restoration of the previous style, and distinct native identities when
groups share a semantic color. Registered aliases/shortcuts share scope; replaced
registrations and unrelated providers must retain their own styles. Name-only
search continues in plain modes and when completion decoration is disabled.
Unchanged prompt guards must invoke no completion subprocess. Compare sequential startup
and completion timings using test-owned roots and record the baseline and limits
in the [focused plan](../plans/shell-completion-colors.md).

Termux evidence does not establish native desktop Linux/WSL rendering or Windows
PowerShell 5.1/7 regressions. Those remain named pending native checks. Native
Windows has no new completion display consumer or destination; its shared Config
and literal completion contracts remain applicable. An optional compiled
FZF-tab module requires separate evidence when absent from the local plugin.


## Codex quota widget

The same suite invokes the standalone command in an owned shell and PTY, covers simultaneous terminal/tmux reads with one fake provider call, and checks cold/warm, disabled-widget, missing-provider, configured styles, plain output and failure cases. The core-launcher lifecycle case in `tools/test_installation.py` verifies selective install/uninstall and Windows shim planning.

Run `python3 -B tools/test_codex_status.py -v` and `python3 -B tools/test_tmux_quota.py -v`, then the affected `tools/test_tmux_widgets.py`, `tools/test_gitmux.py`, `tools/test_tmux_status.py`, `tools/test_config_layout.py` and Config style/value/discovery/completion/live suites sequentially. The quota suite uses synthetic accounts, a fake aistat executable, owned cache/auth metadata and private tmux clients. Exercise [slice markers](tmux.md#harness-usage-slices) with independent Codex and Claude readings, a disabled numeric widget, Pi fallback, shared reservations, expiry and recovery. Check all nine glyphs, half steps, clipping, activity overrides and same-style spacing in the harness suite at 40, 66, 80 and 120 columns. It covers active weekly selection, thresholds/zero, failure retention, timeout, concurrent refresh coalescing, identity drift, warm-render latency and exact right-side placement. Use fixture-owned process records to verify client detection across two private tmux servers. Exercise a client outside tmux, a headless task, a suspended client, and the last client exiting while the app-server remains. Check that both servers show and hide together, preserve their own window markers, and share one provider refresh. No live usage or credential refresh is a test. Termux/private-client evidence does not establish native Linux/WSL visuals or PowerShell 5.1/7 Config behavior.

## Profile file mappings

Run these suites from the checkout with Python 3:

```sh
python3 -B tools/test_flat_file_profiles.py
python3 -B tools/test_file_list_view.py
python3 -B tools/test_file_path_workflows.py
python3 -B tools/test_file_maintenance.py
python3 -B tools/test_file_registration_ids.py
python3 -B tools/test_flat_mapping_lifecycle.py
python3 -B tools/test_profile_theme_links.py
```

They use temporary profiles, application directories, and state to exercise portable source paths, profile inheritance, add/link/find, discovery consent, mapping edits, repair, and profile-declared theme publication. Registration tests cover filename collisions within a batch, inactive and retired IDs, and system configuration categories. Discovery tests compare positional roots and repeatable `--path` options. Run `tools/test_installation.py` for setup and uninstall, including Yazi flavor directory links and migration from individually linked flavor files. Native Windows PowerShell 5.1/7, WSL, and desktop Linux acceptance require their respective hosts.

Use the list-view suite to check both sides of the short layout boundary. At 49 columns, linked files stack with a two-space destination indent, fitting linked directories use a single source icon, and exceptional statuses use headings. Grouped stashed IDs belong at the end. At 50 columns, fitting linked files use the wide inline layout. Check `󱞩` and the plain `->` on stacked destinations, the theme’s `dark_foreground` arrow color across widths, and the existing 40/80/120-column cases for long basenames, native path separators and control characters. `tools/test_files.py` covers explicit sorting, grouping preferences and the data contracts. `tools/test_config_values.py` exercises the list settings, validation and profile inheritance.

## Shared Markdown viewer checks

Run `python3 -B tools/test_markdown_viewer.py` for renderer order, explicit choices,
missing/failing/timed-out providers, output bounds, control/color handling, owned
installed-provider probes and Config inheritance/reset/finite completion. Combine
with the Wiki topic/presentation, shared menu/launcher/project/pager, Todo menu and
Config suites for consumer changes. Private tmux tests cover cyclic selectors and
Wiki return to the previous submenu at 40/80/120 columns on the originating client.
Native Windows PowerShell and Linux/WSL acceptance is separate from Termux fixtures.

The configuration fixture creates all four platform profiles and resolves the actual execution platform; `DOTS_PROFILE` is generated output, not a selection override. Fresh-interpreter and Bash frontend cases verify next-invocation dry-run reporting without `PYTHONPATH`, ANSI output or writes to the owned tree. The Bash case explicitly skips when Bash is unavailable. Keep these process checks: importing `config_cli.ControlPlan` directly cannot detect the duplicate class identity created when that controller runs as `__main__`. Preview classification uses its canonical `preference_files.PreferencePlan` base; style plans retain their separate branch. Native PowerShell 5.1/7 lifecycle evidence and the separate accepted phone receipt are recorded in the [Overkill plan](../plans/overkill-parity.md#termux-updates-windows-refresh--2026-11-19-utc).

## Windows terminal fonts and bat acceptance

Run `python -B tools/test_windows_font_targets.py` for group selection and
`python -B tools/test_console_fonts.py` for registry drift, rollback and undo.
Use the Fonts workflow and setup suites for existing registrations and saved
editions. Run `tools/test_bat_cache.py` with Python and the
`test_bat_published_theme_and_gcode_in_fresh_shells` PowerShell init case for
real bat discovery and rendering in isolated native shells.
