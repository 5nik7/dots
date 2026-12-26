# Testing Work Guide

For shared progress changes, run the [operation progress tests](../../docs/testing.md#operation-progress), including the private tmux tests under Python, Bash and Zsh. For Termux, run the installed-emulator and fake package upgrade cases. Verify actual cell styles and compare complete report rows, including interior blank lines, before and after resizing during a frame. Capture the floating tmux meter separately from its source pane so the test also detects animation in the command’s scrollback. Changes to the standalone git-it indicator also require its own terminal tests.

For `www` changes, run the [browser and bookmark checks](../../docs/testing.md#shared-shell-utilities) with a disposable checkout, home and state root. Substitute recording openers for Android, Linux, WSL and Windows, and use private clients for FZF and fzf-tab.

For PowerShell Tab or Vi-mode changes, run the [native profile and picker checks](../../docs/testing.md#native-powershell-parity) with each installed engine. Exercise actual keystrokes in an isolated console for replacement, cancellation, prompt redraw and return from a full-screen editor.

Help/usage changes use `python3 -B tools/test_help_presentation.py` and `python3 -B tools/test_help_adapters.py` alongside the affected Bash/native CLI, Config and family suites. Keep literal syntax spans, destination-specific stdout/stderr color policy, plain/data bytes, missing-profile bootstrap help and addressed branding covered in owned roots. See [help verification](../../docs/testing.md#bash-command-framework).

For Cleanup, run `python3 -B tools/test_cleanup.py -v` and
`python3 -B tools/generate_cleanup_commands.py --check`, then affected shared
controller/completion, config, menu and progress checks. Every cleanup target,
native-helper cache, receipt and process fixture must be test-owned. Never use
live cleanup as a regression test. Separate actual hardlink/platform capabilities
from synthetic accounting and controller fixtures; see the
[cleanup plan](../../plans/cleanup.md) for acceptance limits.

For standalone clipboard adapters, run `python3 -B tools/test_clipboard.py -v` and affected Todo/Fonts clipboard consumers. Use only owned fake providers; keep Termux interpreter support in isolated shell environments. Native PowerShell adapter fixtures and real desktop clipboard acceptance are separate; see [clipboard checks](../../docs/testing.md#system-clipboard-commands).

For fonts, run `tools/test_fonts_portable.py` with stock Python to exercise both
launchers. Run `tools/test_fonts.py` with the test-only `tools/requirements-fonts.txt`
for generated fixtures and metadata comparisons. Use `tools/test_fonts_presentation.py`
for output and configuration changes, including exact data, static completion,
inherited controls and preview rendering. Run `tools/test_font_directories.py`,
`tools/test_fonts_browser.py` and the command generator's `--check`. Directory fixtures must set DOTS to a test-owned checkout before any storage mutation. Keep font,
registry, clipboard and tmux effects in owned fixtures. Run file-platform checks
before affected file/installation suites; follow [font testing](../../docs/testing.md#personal-fonts)
for remaining command and native acceptance checks.

For font catalog or collection changes, include `tools/test_file_operations.py` after the file-platform checks. Its legacy font snapshots exercise backup inspection, restore and undo across the Files catalog limit. Use synthetic provider responses and test-owned metadata throughout.

For all-users fonts, substitute the Windows directory and both font registry
hives. Test the native ACL adapter in a temporary directory and keep elevated
installation and second-account visibility as separate acceptance checks.

Read this guide before adding tests, changing test runners, touching mutation code, or claiming platform support or a performance improvement.

Run checks appropriate to the changed files from the existing checkout, using test-owned home, config, state and cache roots. Documentation changes require `python3 -B tools/verify_docs.py` and `git diff --check`.

## Isolation Is Mandatory

For transaction copy/flushing or installation receipt changes, run
`python3 -B tools/test_file_platform.py` before the affected installation and file
operation suites (`python` on Windows). Retain read-only source metadata,
permission-sensitive drift checks and `022`/`077` umask regressions. Native
PowerShell runtime caches must stay test-owned; never ignore all cache changes to
make a read-only test pass. See [checkout tests](../../docs/testing.md#checkout-installation).

Tests must receive explicit test-owned roots for home, repository, config, data, state, cache, and executable installation. A test must fail closed if any resolved mutation target escapes those roots.

Never let a test:

- Write to the developer's real home or platform config directory.
- Change the active shell, environment, registry, Developer Mode, or package database.
- Initialize private submodules or prompt for credentials.
- Depend on the current repository being clean.
- Delete a broad directory through an empty or unresolved variable.

File-ID rename changes also require `python3 -B tools/test_file_renames.py` after the file-platform checks. Cover registry history, all-profile references, selected-profile combined edits and receipt/recovery behavior in owned roots.

## Cross-host acceptance handoffs

Give the receiving agent the exact required source commit, a bounded list of existing runners, and separate permissions for checkout updates, tests and final delivery. Verify a clean intended branch and the repository identity before an authorized fast-forward; an existing SSH URL for the same repository need not be replaced with HTTPS. Never treat elapsed time or missing local objects as permission to fetch or merge. Keep each suite's raw streams, exit code, elapsed time, runtime identity and skips in an owned evidence root; run suites independently so an unrelated failure cannot hide later safe results.

Inspect both the suite and its helper fixtures. A temporary HOME alone does not isolate executable discovery: exclude installed notification clients and other live consumers, then explicitly enroll native renderers only in cases with owned configuration, cache and output. Termux's executable redirection also needs `bin/env` and applicable interpreters beneath an overridden `TERMUX__PREFIX`; preserve required native runtime variables without copying the whole user environment. When retaining `TERMUX_VERSION`, give both owned prefix variables a path ending in `/usr`, such as `<owned-root>/prefix/usr`, to satisfy `platform_info.detect()` without exposing the installed prefix. Verify the selected Dots platform/runtime under the actual outer environment before launching acceptance; Android runtime alone does not prove the Termux profile was selected. Do not repair isolation by restoring the entire host PATH.

For a Windows-created POSIX source snapshot, use command-scoped `git -c core.autocrlf=false -c core.eol=lf archive` and compare sensitive shell/data inputs against their Git blobs. Plain `git archive` can apply Windows checkout conversion even when a blob has LF, corrupting literal TSV paths. Keep snapshot conversion and any failed outer-harness attempts separate from source defects. Exclude external absolute links and optional/private Gitlink contents; never materialize their live targets into fixtures.

Native full-checkout wrapper checks use `tools/test_native_installation.py` separately with each required `DOTS_TEST_POWERSHELL` engine. Review its copied discovery-payload binding before execution: HOME alone does not contain Windows KnownFolders. Preserve real child-engine discovery while binding both child and launching profiles to owned paths, and reject both lexical and resolved target escapes before apply. Keep native scripts and Windows profile assets in the public copy, real preinstalled Go offline with owned telemetry/cache roots, and a Windows Job Object backstop. This fixture does not establish real redirected-Documents discovery or desktop activation; see [native wrapper coverage](../../docs/testing.md#checkout-installation).

Termux-profile full-checkout acceptance selects `InstallationTests.test_fresh_checkout_termux_setup_connectors_check_and_restore`. Keep both owned prefix variables identical and ending in `/usr`; the fixture creates interpreter aliases beneath that prefix and seeds original home/source/prefix files for restoration checks. Exclude the two absolute Termux source links before constructing the owned source-color baseline. Profile detection alone cannot prove Android execution: the same case runs as a simulation on WSL. Record independent host/compiler identity and keep the existing WSL-profile full-checkout cases as separate regressions when changing their shared helper. See the [installation test contract](../../docs/testing.md#checkout-installation); never replace the outer allowlist or loader isolation with live PATH/prefix.

Git fixtures must scrub inherited startup, Python search, SSH-agent and Dots overrides and use an empty owned `GIT_TEMPLATE_DIR`; scrubbing ambient template overrides alone still exposes Git's installed templates. `tools/test_git_operations.py` supplies this directory and allows only local `file` transport until its owned fake SSH transport is installed; HTTP(S) stays forbidden. Run `python3 -B tools/test_git_fixture.py` before related Git acceptance. Its controls use owned poison hooks/configuration, inert template markers and fake transport helpers, never live accounts or network services. A caller still supplies an explicit tool allowlist; Bash publication needs `sha256sum`. Select focused native-controller tests with `DOTS_TEST_GIT_FRONTEND=native` and `tools/test_git_operations.py`; `tools/test_native_git.py` runs its full custom suite rather than honoring command-line selectors.

Return a paste-ready handoff with inline failure evidence and exact reproduction commands; the other host cannot assume access to local artifacts. Preserve failed harness attempts separately from final suite totals. For evidence needed across sessions, prefer an owned retention directory outside the source checkout and system temporary directories; report missing historical raw artifacts without rewriting their recorded results. Clipboard delivery requires explicit authorization and inspection of the selected executable or wrapper, literal stdin and no recording/watchers; carry the latest task-specific delivery instruction into subsequent prompts. Honor an explicitly requested native provider instead of continuing to require a failing convenience wrapper. Record delivery failures separately from test acceptance and still return the complete handoff. The [Overkill acceptance record](../../plans/overkill-parity.md#native-termux-profile-and-git-acceptance--2026-11-14) contains that user's current direct `termux-clipboard-set` instruction, prior delivery outcomes and the distinction between reported phone evidence and PC reruns.

For editor fixtures that perform many publications, use bounded per-operation invocations rather than silently raising a shared deadline. Preserve every transition/assertion and report subtest identities. Use `tools/test_nvim_theme_fixture.py` to verify the Neovim fixture's owned process-group cleanup and raw timeout output; separate POSIX cleanup checks from native Windows process behavior.

## Test Layers

For sync changes, run the [private index, discovery, reconciliation, worker, service and configuration checks](../../docs/testing.md#todo-goals) using synthetic conversations and isolated service managers. Never enable live hooks for a fixture.

For Todo-to-Codex changes, run `tools/test_todo_plan.py`, `tools/test_todo_menu.py` and affected Todo/command/completion/shared-menu suites sequentially. The opt-in `DOTS_TEST_CODEX_NATIVE=1 python3 -B tools/test_todo_codex_native.py` uses an owned Codex home, a local fake model and a private terminal; never substitute the developer's shared server or account as its fixture. Verify actual Plan Mode, reasoning, early question replay/answer, busy-thread deduplication and uncertain-submission recovery separately from prompt wording. Keep native Linux/WSL/Windows runtime and clipboard acceptance explicit.

- Unit tests: route resolution, catalog parsing, precedence, path normalization, classification, and inverse-operation construction.
- Golden tests: human plans, JSON plans, help, command discovery, and generated documentation.
- Filesystem integration tests: apply, interruption, rollback, undo, drift, and repository relocation in a temporary sandbox.
- Adapter contract tests: every platform adapter produces equivalent normalized behavior from fixtures.
- Checkout setup tests: disposable platform environments and failure injection.
- Performance tests: dispatcher startup, command discovery, catalog resolution, and large-plan generation.
- Manual platform checks: gaps that hosted CI cannot reproduce faithfully, recorded with environment and result.

## Required Safety Cases

- No-op idempotent apply.
- Existing regular file and directory.
- Correct, incorrect, and broken links.
- Permission failure before and during apply.
- Process interruption after each journal boundary.
- Rollback failure with actionable recovery instructions.
- Undo after the managed target has drifted.
- Link unavailable with copy fallback disabled.
- Path traversal and destination escape attempts.
- Secret redaction in human and structured output.

## Performance Method

- Establish a baseline on at least Termux and one conventional desktop platform before setting hard budgets.
- Measure cold and warm runs separately where the distinction matters.
- Benchmark with representative small and large command/resource sets.
- Record environment, build mode, sample count, and statistical summary.
- Do not call a change faster based on one interactive run.

## Yazi Configuration

For the local symlink header component, use the isolated Lua checks described in [the testing reference](../../docs/testing.md#yazi-symlink-component). Keep simulated text widths and Windows paths distinct from native Yazi rendering evidence.

## Documentation

Run `python3 -B tools/verify_docs.py` and `git diff --check` for documentation changes. The checker validates relative Markdown targets in README, AGENTS, guides, docs and plans without Go or optional submodules. Its fixture regressions run with `python3 -B tools/test_verify_docs.py`.

The [repository checks workflow](../../.github/workflows/repository-checks.yml) runs documentation and wiki-generation regressions, source-only wiki validation, the link checker and latest-commit whitespace check on Linux and Windows. Repository checks and Checkout installation are temporarily manual-only during platform development; follow the [CI pause and restoration instructions](../../docs/testing.md#hosted-ci-during-platform-development). Their test jobs remain intact, and local verification is still required. The separate [worktree lifecycle workflow](../../.github/workflows/worktree-lifecycle.yml) retains automatic helper tests and the whitespace check only when the helper, its test script or its workflow changes; documentation-only changes do not run helper tests.

The test commands in `docs/testing.md` must exist before they are presented as runnable. Keep support claims limited to actual native results and distinguish skipped cases and simulated platform fixtures.

## Bash Command Framework

Completion grammar changes run `python3 -B tools/test_completion_catalog.py`;
the cases grow with static command metadata. Use the
[project inventory and menu checks](../../docs/testing.md#shell-completion-colors)
when auditing Dots plugins and associated repositories. Never execute arbitrary
project commands to discover completion support, and keep source coverage,
installed freshness and real menu evidence distinct. CI runs the portable
catalog/provider checks; personal `~/repos` is not a CI dependency.

Use the [Bash test entry points](../../docs/testing.md#bash-command-framework) for
`bin/dots`, `lib/dots`, and its three shell adapters. Test all installed Bash/Zsh/Fish
interpreters with owned homes and fixture commands, including real Tab input and
changes visible without reloading. Never execute existing `dots-*` extensions as
test fixtures. Keep sequential benchmark intervals free of other tests. Preserve
the existing Zsh cache/reload regression coverage and FZF-tab acceptance.

For new or changed human views, apply the [presentation acceptance gate](../../docs/presentation.md#acceptance-gate) using the existing command suites and test-owned roots. Cover the applicable output modes and states, review representative terminal layouts, and report gaps. Cross-renderer policy checks and forced-decoration data checks are required when shared presentation behavior changes; current evidence does not establish every command or native platform.

## Shared menu library

Application report changes also require `python3 -B tools/test_plugin_reports.py -v` and the affected plugin core suite. The report fixture owns all home/config/state/cache paths and mocks package queries; popup acceptance uses private clients. Preserve ordinary redirected formats and compare JSON/raw/completion bytes with decoration forced. See [application plugin testing](../../docs/testing.md#application-plugins).

Run `python3 -B tools/test_menu_launcher.py` for the launcher and Prefix m/s. Load only the selected binding lines into private fixture servers, and use harmless stand-ins for workflows that could mutate files or themes. Verify exact-client handoff, no nested key/session popup hosts, cwd, cancellation, original exit statuses and ordinary native-frontend dispatch. Use harmless Git command stand-ins for native publish/sync handoff, and cover failed/canceled previews, default Cancel and explicit Sync without network or live repository writes. Measure fitted reader terminals at 40/80/120 columns, including wrapped content, long-output caps, loading cancellation and deferred wiki documents. Include navigation/query restoration, empty-search Back, F1 help and the session-success exit exception. Run `python3 -B tools/test_menu_pager.py` for capture, scrolling/fallback, private cleanup and command-status checks, plus `tools/test_wiki.py` for paged document selection. Key-context changes also require key/browser/IPC regressions; never reload the live tmux configuration as a test.

Run `python3 -B tools/test_menus.py` for `lib/dots/menus.py`, `menu_tmux.py` and `menu_host.py`. Use the [shared-menu testing contract](../../docs/testing.md#shared-menu-support), including private two-client tmux fixtures, literal argument/transport checks, cancellation and data nonexecution. Changes to `RichSelector` also require affected existing picker regressions. Keep fixture Windows argument checks distinct from actual native PowerShell acceptance; the family launcher is implemented. Run `python3 -B tools/test_menu_sessions.py` for session inventories, both dispatcher routes/help/completion, typed JSON and private native switch/attach behavior. Also run the existing shared `t` helper suite (`tools/test_tmux_sessions.py`) when session interaction changes.

## Tmux status and named sessions

For [Termux drawer checks](../../docs/testing.md#tmux-status-and-named-sessions), run `python3 -B tools/test_termux_title.py -v`. Give the test process its own app identity and attach only test-owned PTYs to private sockets. Check direct and wrapped clients, unchanged title suppression, multi-tab motion and literal text separately. Do not use the live drawer or issue Android notifications in a fixture.

Pair `python3 -B tools/test_termux_editor.py -v` with the Codex editor and title suites. Use isolated foreground processes and test-owned buffers. Check stale PID and start-time rejection, literal title characters, Ctrl+G basename scope, shell restoration, both visibility switches and the steady frame on multiple tabs.

For automatic Termux attachment and exit/detach lifecycle changes, run `python3 -B tools/test_termux_autostart.py`; include optional Androidots launcher tests when that checkout is available. For workspace observation changes, also run `python3 -B tools/test_tmux_progress.py` and `python3 -B tools/test_menu_projects.py`. Check reader shutdown on a private socket. For managed workspace identities, run `python3 -B tools/test_tmux_workspaces.py -v`, including sustained two-client rendering, session numbering on attach, switch and detach, all-pane project transitions, manual opt-out, failure retention, literal names and exact-client creation. Syntax-check `shells/shared/tmux-workspaces.sh` in Bash/Zsh and run ShellCheck. Use owned procfs/session-discovery fixtures and private tmux servers; real app startup remains a manual gate. Syntax-check the shared startup hook with both Bash and Zsh and run ShellCheck in Bash mode.

For project grouping, run `python3 -B tools/test_tmux_window_order.py -v` and `python3 -B tools/test_tmux_project_groups.py -v`. Verify native index changes preserve the selected window and pane, native alerts defer unsafe swaps, and only a Git-confirmed parent inherits the submodule highlight. Check native mouse targets, group order, linked and mixed-pane windows, untrusted names, overflow, idle focus styles and the single-window divider in private clients. Count shared jobs in attached clients. Hold the widget providers open through repeated calls to the attention worker’s refresh function and compare the entire styled row before releasing the providers. Run CPU-sensitive suites sequentially.

For [dynamic tmux rows](../../docs/testing.md#dynamic-tmux-rows), verify spinner recovery after consecutive poll and connection timeouts in a private server. Exercise the wrapper and ordinary attachment independently in private servers. Use synthetic title data, an isolated Codex home, separate sockets and a test-owned PTY. Verify the original Termux tab and focus across a session switch, with and without agent rows. Check the focused badge and run state against valid and stale editor markers. Check a single title spinner, deduplicated subagent counts, divider and background cells across both footer rows. Verify all five counting rods, two-cell clipping and context color transitions. Toggle Plan mode with a fixed idle title, and confirm cached rows expire on thread, editor, owner or client changes. At 0% used, verify that the label disappears and a positive compaction count retains its own style.

For tmux clipboard forwarding, run `python3 -B tools/test_tmux_agent_client.py`. Load only the shipped copy bindings and related options into a private workspace. Capture the final PTY stream directly so an extra terminal layer cannot consume OSC 52. Keep all selections synthetic and never use the real clipboard.

For the status adapter/configuration, run `python3 -B tools/test_tmux_status.py`, `python3 -B tools/test_android_status.py` and the theme/workflow suites. Run the Androidots status/session/launcher regressions as described in the testing reference. The Android integration fixture overrides the copied provider-command boundary, including the absolute location command; never depend on PATH mocks alone to prevent Android access. Assert Wi-Fi/data/neutral uncertainty visibility, fresh inactive hiding, independent telephony-device freshness, disabled-helper nonexecution, fixed network positions across transitions, stale markers and the single-space battery gap across percentage changes. Capture unknown/stale/recovery transitions and repeated reloads at every required width. Verify the upper Termux tab strip after the clock, per-client highlights, clipping and failure clearing; lower tmux numbering is independent and local to project/label groups. For the lower row, verify current-only number/project badges, no other-session indicators or overflow marks, no session underlining, single-space number/name joins, adjacent `▕▏` with no extra cell, theme `background` on ordinary edges including the first cell, the Plan-ready foreground on both implementation alert edges, padding around current and inactive windows, compact warnings and stable spacing on selection, full-name/case-sensitive window shortening, literal Unicode/format punctuation, long badge limits, native window scrolling/mouse targets and COPY/PREFIX/ZOOM placement. Retain separate legacy adapter before/after and clipping coverage. Androidots regressions retain read-only volume/cache coverage. The status suite mocks Termux session discovery and uses owned inner/outer tmux servers for per-client and narrow-screen checks; never use the real session script or Android APIs as a test backend. The optional `DOTS_TEST_BATTERY_SOURCE` integration copies only upstream source into the fixture, mocks all battery API calls and never loads real battery configuration. For `t`, run `python3 -B tools/test_tmux_sessions.py`, the shared-shell regressions and applicable shell suites/PTY runners below. Keep tmux sockets, sessions, homes and configurations test-owned; never source into the live server. See [status testing](../../docs/testing.md#tmux-status-and-named-sessions).

Include the shared `` default, the selectable `` across harnesses and Termux `slice`. Check the selected and inactive windows, including bare markers, suffixes and counts. Verify the clock under both UTC and non-UTC process starts.

For Codex window coloring, run `python3 -B tools/test_codex_status.py -v` plus the existing status, keybinding and focused theme-connector checks. Use owned procfs fixtures and private tmux sockets; native panes must run harmless named sleepers rather than Codex. Verify Working/Waiting/idle aggregation and title precedence, explicit Waiting and Action Required versus misleading title fields, generic `` and special marker styling and spacing and numberless visibility, inactive digits in the active template and raw fallback, bold bright_foreground current names on selection_background, bold, dimmed foreground inactive Codex names and dark_foreground ordinary names with no dimming on markers, padding or current/alert names, alert/current priority, padding around current and adjacent inactive labels across selection changes, all three widths, foreground stop/exit and failure clearing. Never read real credentials/session history or signal non-fixture processes. See [status testing](../../docs/testing.md#tmux-status-and-named-sessions).

For [harness usage slices](../../docs/tmux.md#harness-usage-slices), run `python3 -B tools/test_harness_indicators.py -v` and `python3 -B tools/test_tmux_quota.py -v`. Supply a fake aistat before attaching a private client. Cover mixed harnesses with the numeric widget disabled, one job per provider across linked windows, clipped tabs, expiry, glyph padding and profile reset. Keep Config samples offline.

For gitmux configuration/status changes, run `python3 -B tools/test_gitmux.py -v` with `DOTS_TEST_GITMUX` pointing to the installed binary when it is outside PATH, followed by file-operation/catalog, tmux status/keybinding and focused connector regressions. Keep Git configuration/hooks, homes and tmux servers isolated. Verify actual output, clipping and failure clearing separately from all-palette Bash/Python template parity; see [gitmux verification](../../docs/testing.md#gitmux-status).

## Tmux keybinding reference

Keep the 50×23 Prefix → ? regression on the shipped popup preferences. Exercise both the current and pane-only bindings in `tools/test_tmux_keys.py`. Run the two-client Keys cases in `tools/test_menu_launcher.py` for exact targeting, resizing during Alt-M and return to the launcher. Check the visible binding list and preview after category selection.

For `dots keys` and `dots menu tmux keys`, run `python3 -B tools/test_keys.py`, `python3 -B tools/test_keys_defaults.py`, `python3 -B tools/test_tmux_keys.py`, the Bash dispatcher suite, and the syntax/ShellCheck commands in the [testing reference](../../docs/testing.md#keybinding-browser-and-tmux-reference). Cover category/app navigation, content-sized menus, 99% binding popups, 45% previews, field colors and cancellation. Keep native tmux sockets, sessions, configs and PTYs test-owned; tests must never load the user's config or modify the live server. Preserve Termux's inherited `LD_PRELOAD`. Record missing tmux/FZF native checks as skips and retain static-help/completion nonexecution coverage.

For tmux-to-Zsh capture, also run `python3 -B tools/test_keys_ipc.py` and the native
Zsh popup case in `tools/test_tmux_keys.py`, then affected shell/startup checks.
All socket paths, tmux servers, homes and terminals must be test-owned. Preserve
buffer/cursor/status, request deadlines, exact-pane routing, explicit coverage,
and the absence of startup/prompt snapshots. Measure startup sequentially.

For mode menus and aligned key rows, run `python3 -B tools/test_keys_browser.py` plus the existing key/tmux/IPC, shared-menu/launcher, resource and affected file/theme picker regressions. Preserve stable identities, counted menus and snapshot reuse, binding searches, cancellation, exact-client context and temporary cleanup. Cover capped columns, Unicode ellipsis, conditional fields, palette colors and left-aligned previews at 40/80/120 columns. Use owned PTYs and native PowerShell preview checks when an engine is available; argv fixtures do not establish Windows acceptance.

## Existing Yazi Configuration

For preview changes, run the standalone source repository's `lua test-preview.lua` and `python3 -B test-preview-native.py`, including `--config-dir` against a staged personal config. Keep its image cache and TMPDIR/DDS roots explicit and private; native Glow/Rich checks remain unavailable unless those tools work. Run the existing regression/package suites and Dots bundle consistency checker after package upgrade.

For `config/yazi/plugins/dots.yazi` changes, run its Lua dispatcher, Git-head metadata, hover and LS_COLORS fixtures, GNU ls oracle comparisons, and isolated native PTY runner as documented in [Testing Strategy](../../docs/testing.md#yazi-plugin-bundle). The native runner needs Python, Git, git-it, and Yazi on a Unix PTY and owns all home/config/state/cache/runtime and DDS storage. Never test project saves, deletions, or merge events against the live configuration. Keep fixture results, native platform evidence, and visual review limits distinct.

For Vivid/FSH theme adapter changes, additionally run `python3 -B tools/test_file_themes.py`
with the theme/workflow and Zsh suites. Native plugin tests must copy installed FSH
into an owned root and disable its optional secondary-theme download.

## Missing-source catalog check

For stash/edit and the Git overlay migration, run
`python3 -B tools/test_file_mappings.py` with catalog, operation, installation,
browser, confirmation, progress, resource, dispatcher and adapter regressions.
Own every source/target/state root; verify disabled claims, original backup
continuity, receipt undo, source permissions and interruption. Never use live Git
configuration as a fixture. Report actual native adapter coverage separately.

For `files check`, run `python3 -B tools/test_files_check.py` with catalog, file
operation, confirmation, progress, resource and dispatcher regressions. Fixtures
must own every catalog and target; test metadata-only undo, source reappearance,
filesystem errors and multi-catalog interruption. Never exercise cleanup against
the real tracked catalog. Native PowerShell cases require the adapter suite and
must be reported as skipped when its runtime is absent.

## Existing Zsh Configuration

For Zsh history changes run the [three history suites](../../docs/testing.md#existing-zsh-configuration).
Use synthetic histories and private PTYs, including for failure injection and
undo with an appended suffix. Never run the reviewer on a personal history as
a test. Also check Files transactions when changing the shared Store.

For personal ZLE/keybinding changes, also run `python3 -B tools/test_zsh_keys.py` and `python3 -B tools/test_keys_zle.py`; use synthetic history and mocked clipboard commands.

For Zsh startup changes, run `python3 -B tools/test_zsh.py` plus the isolated startup and PTY runners described in [the Zsh guide](../../shells/zsh/README.md). Capture the baseline before editing and keep timing runs sequential. Never profile the live startup chain against the real home; private/platform modules use synthetic substitutes. Treat native Termux results and other-platform fixtures separately.

For Deja integration changes, also run `tools/test_deja.py` with explicit native binary/plugin paths as described in the Zsh guide. Never use live history or let test daemons escape cleanup; keep upstream test limitations separate from native PTY results.

## Development Worktree Helper

Use `python3 -B tools/test_worktree_lifecycle.py` for the separate local lifecycle helper; see [the workflow guide](worktrees.md). Tests use disposable repositories, local bare remotes and owned environment roots. Preserve refusal cases and distinguish injected idle snapshots from native process detection. Do not run the helper against live fixtures to test deletion.

Lifecycle review regressions verify preview/apply retain native FIFO and filesystem socket fixtures where supported, and that a fresh remote-main fetch ignores an additional configured recovery-branch mapping while preserving every local branch. Device/unknown modes and metadata denial use injected `lstat` results; they do not establish native device-node coverage. Native Windows FIFO/socket fixtures are unavailable and skipped. Positive portable removal still injects an idle process snapshot; native process coverage remains separate.

For shared palette, state publication, Zsh refresh, or Neovim theme adapter changes,
run `python3 -B tools/test_themes.py`; use `python3 -B tools/bench_themes.py` for performance.
The theme suite also covers the unified full-ID CLI, singular and plural routes, native palette filtering/querying, and contextual color completion. Preserve these migration checks alongside publication/recovery tests. Shared discovery fixtures verify inert sourcing, cleared enumeration results, alternate inherited checkout roots, listing/completion eligibility and next-request freshness; keep enumeration in-process for completion and measure changes before adding subprocesses.
The editor tests copy public plugin sources and never start live LazyVim or download
plugins. Missing sources report skipped tests; the optional source-map input for all
families is documented in [Shared Themes](../../docs/testing.md#shared-themes).

For the optional Gum adapter or theme switcher, run
`python3 -B tools/test_theme_picker.py` plus the shared theme/workflow and Bash
suites. This runner owns its PTYs, tool fixtures, homes and publication roots;
installed Gum enables native selection/cancellation checks at 40/80/120 columns.
Keep native tool evidence distinct from deterministic fixture backend tests.

For the tracked-config browser and Python/Bash interaction bridge, run
`python3 -B tools/test_files_browser.py`, the file catalog/operation suites, the
Bash dispatcher suite and the existing theme picker tests. Keep preview and
cancellation free of state writes; exercise metadata/source/target drift between
review and Apply. Native Gum/FZF PTY checks must use disposable catalogs and homes.

For inventory/catalog or config-link migration changes, run
`python3 -B tools/test_files.py`. For flat theme templates, connectors, imports and
wallpaper adapters, also run `python3 -B tools/test_theme_workflow.py`. This includes
Codex connector and shared syntax-theme coverage. Native Codex discovery checks
require disposable homes and no real credentials or model requests; see the
[testing reference](../../docs/testing.md#files-catalog-and-omarchy-style-themes). For Pi connector
changes, enable its optional native loader/watcher check with `PI_THEME_MODULE` as
described in [testing](../../docs/testing.md#files-catalog-and-omarchy-style-themes). These suites
own their home/config/state/source roots; local Git fixtures and fake external
adapters require no network or live app changes. Use `python3 -B tools/bench_files.py`
for inventory scaling, sequentially with other benchmarks.

## Git and managed file operations

For Git info/submodule routes, also run `python3 -B tools/test_git_submodules.py`;
keep publication in disposable repositories and local bare remotes. Record native
PowerShell terminal/engine acceptance separately from shared-controller tests.

Use `python3 -B tools/test_git_operations.py` and `python3 -B tools/test_file_operations.py` for the bounded operation engines. Fixtures own configuration/state/Git roots; publication uses local bare remotes through a test-only transport. Include abrupt interruption, snapshot drift, partial failure and optional backup cases. Run existing file and Bash suites for shared contracts and completion; never test sync, publish, import or restore against live repositories or configs.

## Anodize

`tools/anodize_build_support.py` owns the isolated offline build environment. Run `python3 -B tools/test_anodize_build_support.py` when changing it; the regressions cover owned paths, inherited-environment isolation, offline settings, telemetry configuration and missing prerequisites.

For logo changes, use `python3 -B tools/test_anodize_logo.py` for engine-free policy/PTY checks; the main Anodize check also runs it. Cover both Python help and static Dots metadata help without executing an extension. Keep Kitty protocol fixtures distinct from real graphics-terminal visual evidence.

Use `python3 -B tools/verify_anodize.py check` for the isolated core/CLI suite and `bench` for engine measurements. `build` writes only the ignored private executable. Keep all integration roots disposable and retain Termux LD_PRELOAD compatibility in spawned environments. Run existing theme/file/dispatcher suites for shared changes. Do not run the real Neovim startup or apply a live theme as a test.

The Anodize check includes `tools/test_anodize_interactive.py` for user-theme storage, promotion/recovery and transient mode/FZF previews; keep engine-free completion assertions in the separate integration suite.

For the Dots Neovim bridge, run `python3 -B tools/test_anodize_nvim.py` plus the existing theme suites. Set `ANODIZE_NVIM_DIR` to a completed local plugin checkout when needed. The shared helper copies public runtime files; do not replace it with a normal editor startup. Preserve dashboard timing and test manual colorscheme inactivity explicitly.

For Anodize completions or manual changes, run `python3 -B tools/test_anodize_integration.py` (Bash, Zsh, Fish and mandoc required), generated-artifact freshness, and the shared Bash/Zsh/FZF-tab checks when their integration changes. Completion must work without the private Go engine.

For shared operation confirmations, run `python3 -B tools/test_confirmations.py`
and the existing file/Git, browser, theme-picker and Bash suites. Anodize cases
must run through `python3 -B tools/verify_anodize.py check`. Preserve each command's
JSON/plain fallback and approval semantics; test selector failure without retry
and drift while the prompt is open. Native Gum checks require disposable PTYs and
local-only publication fixtures; see [testing](../../docs/testing.md#optional-operation-confirmations).

For shared progress or its integrations, run `python3 -B tools/test_progress.py` and the affected command suites. Follow the [progress testing contract](../../docs/testing.md#operation-progress), including data-mode suppression, native PTY cleanup, prompt-capable children and transaction rollback. Keep benchmark measurements sequential.

## Shell initialization

The PowerShell suite also executes the lean interactive profile with redirected input and stubbed optional integrations. Run it with `DOTS_TEST_POWERSHELL=pwsh` and `powershell` on Windows. Use `tools/bench_powershell_profile.py` sequentially for isolated load/first-prompt measurements; record native PSReadLine keyboard evidence separately.

For `dots init` or native startup-loader changes, run `python3 -B tools/test_shell_init.py` on Unix and `python3 -B tools/test_powershell_init.py` for portable native PowerShell acceptance, the Bash dispatcher and Zsh suites, affected theme tests, and native syntax checks. Use the isolated PTY and timing fixtures for interactive/startup changes. Use `tools/public_fixture.py` when copying these public trees so absolute symlinks cannot write through to the live checkout. Preserve synthetic private modules and distinguish unavailable PowerShell/Windows evidence from verified native Termux shells. See [initialization testing](../../docs/testing.md#shell-initialization).

For local theme plugins, run `python3 -B tools/test_theme_plugins.py` plus the existing theme/workflow, file-operation, Bash-framework and Anodize suites described in [testing](../../docs/testing.md#theme-plugins). Preserve test-owned roots, stub desktop apps, non-execution in read-only paths, and explicit desktop/native-Windows limitations.

For `bin/lib/common.sh`, run `python3 -B tools/test_common.py`, Bash/Zsh syntax checks and `shellcheck -x bin/lib/common.sh`, then the shell-init, dispatcher and Zsh regressions. Use the isolated PTY runner for reload changes. Preserve a pre-change utility snapshot and run `tools/bench_common.py` sequentially for hot-path changes; see [utility verification](../../docs/testing.md#shared-shell-utilities). Keep package checks stubbed and all directory creation inside fixtures.

For shared Bash/Zsh interactive configuration, run `python3 -B tools/test_shared_shells.py`, the shell-init/shared-utility/dispatcher/Zsh suites, affected theme suites, and both native PTY runners (`tools/bash_interactive.py` and `tools/zsh_interactive.py`). Use their owned public fixtures and synthetic private modules. Capture source/interface baselines before edits and measure comparable startup modes sequentially; report optional-tool and native-platform gaps. See [shared shells](../../docs/shared-shells.md) and the [focused plan](../../plans/shared-shells.md).

For unified theme commands and generated family wrappers, also run
`python3 -B tools/test_theme_commands.py`; retain isolated publication/recovery
and native shell completion coverage alongside the existing theme suites.
For shortcut naming, also run `tools/test_theme_command_names.py` with Python, the native-controller publication cases and PowerShell completion cases. Use test-owned collision executables; exclude live generated shortcut directories from fixture PATH. Preserve legacy-generation upgrade, exact forwarding, name restoration, double-conflict skipping and other completion providers. Distinguish Windows lookup fixtures from actual PowerShell 5.1/7 evidence.

## Dots shell environment

For Dots environment changes, run `python3 -B tools/test_shell_environment.py -v` and affected shell-init/theme tests in small sequential batches. Do not use the real home or personal shell startup to validate integration-only hooks.
For personal PATH cleanup, use the late-hook cases in `tools/test_shell_profile_hooks.py`, `tools/test_nu_optional_tools.py` and `tools/test_powershell_init.py`. Compare the PATH exported to the first command, including the order and spelling of surviving entries.
For `dots env` presentation, retain the owned PTY, control-character and exact
scalar/JSON/redirected-output cases; run the dispatcher suite for shared UI changes.

For file-style/publication and family presentation changes, run the focused
`tools/test_file_colors.py` suite plus publication and shell-environment cases.
Human color-view changes also retain that suite's owned native PTY width checks
and forced-color scalar/JSON/export compatibility assertions.
Yazi theme work additionally requires the plugin's `test-theme-native.py` with
private DDS/runtime roots. Keep the standalone fixture runner independent of the
main checkout and synchronize shared plugin sources deliberately.

## Checkout setup

When investigating a missing or quarantined Windows Anodize build, use
the [targeted missing-build fixture](../../docs/testing.md#checkout-installation)
and `tools/test_setup_stages.py` with inert payloads. The full default
installation test builds an executable. Keep it separate from this check.

For managed destination repair, run `python3 -B tools/test_files_repair.py` after the file-platform suite, then the affected picker, catalog, file-operation, mapping, installation and adapter suites. Keep ownership/supersession, absent replacement declarations, explicit old-link/occupied-object choices, queue cancellation and tool failure, drift after review, retained receipt baselines, partial results and no-write previews covered. Native PowerShell 5.1/7 acceptance is separate from portable controller fixtures.

For root installer, installation receipt or native file-adapter changes, run `python3 -B tools/test_installation.py` and `python3 -B tools/test_installation_adapters.py` (`python` on Windows), plus the affected existing file/theme/shell suites. Never invoke installer apply against the working home as a test. Native Windows capability refusals and skipped PowerShell cases must be reported separately from successful native execution.

For bounded source-update/acquisition acceptance, use the four existing [local-Git installation selectors](../../docs/testing.md#checkout-installation) after Git fixture containment. Keep outer Git transport file-only, templates/hooks/configuration owned, and the whole process tree bounded. The fresh optional-source fixture must retain its nested child and advanced upstream tip: a cached/deinitialized child alone does not prove fresh acquisition, pinning or nonrecursion. These checks invoke the shared Python controller; PowerShell wrappers, full-checkout builds and live updates remain separate gates.

For the two full-checkout lifecycle selectors, prepare an owned public source index and an already installed native Go toolchain satisfying the module's requirement. Review nested environment filtering: outer restrictions must survive or be explicitly reconstructed. Keep offline install, local toolchain selection, owned caches/temp and a real owned Go telemetry mode file; never acquire a compiler or expose live consumers to make a fixture pass. On Termux retain the owned loader prefix while verifying the inner fixture selects WSL, and label the result as WSL-profile simulation. Native Windows skips these POSIX cases; use the separate native connector/controller and engine gates described in [checkout testing](../../docs/testing.md#checkout-installation).

For shared file/path presentation, run `python3 -B tools/test_resources.py` and the
owning command suites. Test forced-decoration data interfaces, old publications,
resource matching parity and 40/80/120-column PTYs; never generate a live theme to
validate a display-only change.

For Starship/Blastoff palette-only integration, additionally run `python3 -B tools/test_starship_palette.py` and the theme-plugin suite. Preserve byte-exact non-palette content, user palette extensions, lock/link drift guards and transaction rollback. Native rendering must use test-owned configs and synthetic repositories with no custom commands or language version probes.

For Git default templates and consolidated platform selection, run the focused
Git consumer and selector suites described in [testing](../../docs/testing.md#git-template-and-platform-selector),
plus affected publication and managed-file suites. Keep credential helpers and
Git hooks inert, and verify actual syntax-cache loading rather than config parsing
alone.

For verbose file/setup/theme action changes, run `python3 -B tools/test_verbose_operations.py`
alongside the affected existing lifecycle and presentation suites. Preserve JSON,
private bridge bytes, default output, observer failure isolation and progress cleanup.

For interactive file selection or previews, run `python3 -B tools/test_file_pickers.py`
and the affected file/browser/interaction suites as described in
[testing](../../docs/testing.md#file-workflow-pickers). Exercise native FZF keys and
40/80/120-column layouts, exact literal path selection, credential/special-file
preview refusal, noninteractive/data bypass and cancellation without managed state.

## Dual-shell maintenance

For weather settings use the [weather and Config suites](../../docs/testing.md#wttr-and-daylight-clock). Test both command names with temporary native TOML files. Check direct and picked Get values, temperature band boundaries, table widths, unshaded cells, column order, checkout-only labels and condition searches with actual fzf-tab insertion. Verify the same configured glyph and style in both views, including night overrides. Keep editable saved-location suggestions in private fixtures and check quoted insertion, FZF cancellation, stale saves and undo.

Every first-party change must cover Bash on Termux/Linux/WSL and native Windows PowerShell 5.1/7: routes, flags, aliases, contextual completion, exact data output, styled human output, progress and optional pickers. Keep native filesystem/app differences in adapters and reuse transactions. Read [native PowerShell](../../docs/powershell.md); update its capability limits and the [parity plan](../../plans/powershell-parity.md) when affected. Run focused isolated tests for both controller paths, require actual PowerShell engines in Windows CI, and report missing native/desktop evidence explicitly.

For Androidots `termux-geo` and local Termux completion paths, run `python3 -B androidots/tests/test_termux_geo.py` and `python3 -B tools/test_termux_geo_shells.py`, then affected shell startup regressions. Keep Android/HTTP mocked and completion installs inside owned fixture roots. See the [location test contract](../../docs/testing.md#termux-location-helper-and-completion-paths).

For Windows location, run `tools/test_windows_location.py` with isolated device/HTTP fixtures. Exercise the cached and failure paths through both native PowerShell entry points. For standalone wttr and the Termux daylight clock, use `tools/test_tmux_widgets.py`, `tools/test_wttr.py`, the parent tmux/Android adapter suites and Androidots geo/status/bar regressions sequentially. Mock HTTP, curl and location, test real Zsh/FZF-tab descriptions when completion metadata changes, isolate every home/cache/state/install destination, and validate attached private tmux clients at 40/80/120 columns. Verify help artwork/gradient controls and short/long alias parity, including case-sensitive PowerShell completion. Keep fixture temperature bands explicit and independent of the editable config. Check variable bands, combined attributes, widget directive validation before cache/provider access and style restoration. Use synthetic published palettes for named weather colors, check literal hex/index overrides and snapshot fallbacks, and assert exact icon/label gaps with icons on/off. Follow [the weather test contract](../../docs/testing.md#wttr-and-daylight-clock); never execute live acquisition or reload a live server for verification.

For default eza templates/connectors, run `python3 -B tools/test_eza_theme.py -v` and the affected file-color, theme/workflow, native-controller and installation suites sequentially. Keep actual eza ANSI acceptance separate from YAML parsing and simulated Windows destination checks; see [eza verification](../../docs/testing.md#eza-theme).

For Television templates/connectors, run `python3 -B tools/test_television_theme.py -v`, followed by affected theme/workflow and native-controller tests sequentially. Keep synthetic PTY inputs and all home/config/data/state/cache roots isolated; see [Television verification](../../docs/testing.md#television-theme).

For the Rainmeter template, run `python3 -B tools/test_rainmeter_theme.py -v`; see [Rainmeter verification](../../docs/testing.md#rainmeter-theme).

For user-local completion directory discovery or precedence, run `python3 -B tools/test_local_completions.py` with the affected startup/environment suites. Use synthetic colliding providers to verify actual loading, preserving XDG overrides, native fallback paths and noninteractive boundaries. See [local completion checks](../../docs/testing.md#user-local-completion-paths).

For Leaf templates/connectors, run `python3 -B tools/test_leaf_theme.py -v`; set `LEAF_TEST_BIN` to the tested custom executable for actual syntax and PTY checks. Follow [Leaf verification](../../docs/testing.md#leaf-theme) and keep Rust and Python test/build batches sequential on Termux.

For generated theme-file inspection, run `python3 -B tools/test_theme_files.py` and affected Bash dispatcher, theme-command, native CLI and resource tests sequentially. Keep source resolution distinct from historical provenance, read only known destinations/transaction metadata, and verify inspection and cancellation create no persistent state. Follow [the test contract](../../docs/testing.md#generated-theme-file-inspection); do not refresh the live theme to test inspection.

For the Pywal adapter, run the [scheme and plugin tests](../../docs/testing.md#shared-themes) with a disposable home, config and Wal cache. Keep the imported `pywal16-current` files intact across refresh and include a user template in real Wal checks.

For theme-file directory/highlighted previews and consumer evidence, also run `python3 -B tools/test_theme_file_views.py`, plus relevant plugin/Starship pure-parser and presentation regressions. The only permitted inspection subprocess is the bounded optional text renderer; configuration/environment verification must remain inert. Preserve ordinary `check` status separately from explicit `--consumers`.

For shared tmTheme reference or color-token changes, run `python3 -B tools/test_syntax_theme.py` and the explicitly selected regressions in [shared syntax verification](../../docs/testing.md#shared-syntax-reference). Preserve pinned source attribution, dynamic colors, all-palette renderer parity and isolated real-consumer evidence. Font declarations alone are not proof of rendered attributes.

For Bat cache inputs or compilation, run `python3 -B tools/test_bat_cache.py`,
the shared syntax suite and focused publication/recovery, file-color and native
controller checks. Preserve owned input roots, immutable snapshots, refusal of
preparation drift and the shell-startup boundary. See [Bat cache verification](../../docs/testing.md#custom-bat-cache-inputs).

For named overrides, run `tools/test_profile_overrides.py` on Windows and POSIX. For the on-demand Dots module, run `tools/test_dots_powershell_module.py` and the [native tests](../../docs/testing.md#native-powershell-parity) for each engine. Keep generated adapters, palette indexes and selectors in disposable user roots. Time fresh-process profile loads and first palette use separately.

For profile, environment bundle or bootstrap changes, run `python3 -B tools/test_profiles.py` and the focused shell/environment/installation regressions. Use only local bootstrap repositories and owned caches. See [profile verification](../../docs/testing.md#platform-profiles-and-startup-bundles).

For profile/debug changes, run `python3 -B tools/test_profile_debug.py` with
owned roots. `dots debug startup --live` is not an automated acceptance test;
use disposable fixtures. Record diagnostic overhead separately from ordinary
startup, and native PowerShell evidence separately from controller fixtures.
For compact PATH, command source, or shortcut changes, run the three
[focused debug suites](../../docs/testing.md#profiledebug-diagnostics) and
the affected shell completion cases. Use an editor substitute that records
literal arguments in the fixture.

For retired environment variables or platform file-ID compatibility, run `python3 -B tools/test_platform_retirement.py` and the affected shell/file suites sequentially. Follow the [retirement checks](../../docs/testing.md#retired-environment-and-platform-file-ids); never use live receipts as fixtures.

For wiki changes, follow [the wiki guide](wiki.md) and run its isolated generation/Git suites sequentially. Use `dots wiki check --source-only` for source-only CI; never publish or fetch live repositories as a test.


For detailed startup/PATH recording, run `python3 -B tools/test_debug_tracing.py` and the affected suites in the debugging section of the testing reference. Use owned native shells and temporary record files; never activate a recorder in the developer shell. Preserve interval/coverage distinctions, selected-value redaction and terminal/data-output checks.

For keybinding browser changes, run `tools/test_keys.py`, `tools/test_tmux_keys.py` and `tools/test_keys_zle.py` sequentially with Python. Use caller-owned native maps, public plugin copies and private tmux sockets. Keep configured/live coverage separate and never inspect by starting personal app profiles. Follow [keybinding verification](../../docs/testing.md#keybinding-browser-and-tmux-reference).


For project/session menu actions, also run `python3 -B tools/test_menu_projects.py`
and the session, launcher, shared-selector and affected key/file/theme picker
suites sequentially. Use owned project/config roots and private tmux sockets;
mock Android service launches. Never test deletion against a live user session.
See [menu tests](../../docs/testing.md#shared-menu-support).

For less style changes, run `python3 -B tools/test_less_style.py` and affected shell-environment, shell-init, menu-pager and theme snapshot publication cases. Keep PTYs and HOME/XDG roots test-owned; do not reload a live shell or tmux server for validation. See [global less checks](../../docs/testing.md#global-less-style-checks).

For Blastoff/pkgs absorption, run `python3 -B tools/test_bundled_apps.py -v`, the metadata generator with `--check`, and the affected dispatcher/native/installation suites sequentially. Keep original application release/installer evidence separate from combined Dots lifecycle checks; see [bundled verification](../../docs/testing.md#bundled-applications).

For package pickers, run `python3 -B tools/test_pkgs_styles.py` and `python3 -B tools/test_bundled_app_cores.py pkgs`. Check name priority for typed and initial queries, description matches and multi-selection across edits. Check muted shortcuts and the sharp preview frame in real FZF at 40, 80 and 120 columns with fixture packages. Test install and fuzzy install completion against inherited hidden previews, explicit layout overrides and Ctrl-X. Verify Alt-I, the explicit installed-only view and the native selector action using an owned inventory.

For the PKGS wordmark, follow the [package workflow checks](../../docs/testing.md#package-workflow-acceptance) with fake managers. Verify theme cyan and plain output across the 30-column cutoff and check that live progress preserves the artwork in scrollback.

Termux pkgs upgrade changes also require the package-core mirror/flag fixtures and `tools/test_pkgs_integration.py`; follow [package workflow acceptance](../../docs/testing.md#package-workflow-acceptance). Use fake pkg/APT/pacman and private terminals for mirror stages, failures and raw output. Never rotate live mirrors or upgrade host packages as a test.

For the optional akg frontend follow the [package workflow acceptance](../../docs/testing.md#package-workflow-acceptance) fixtures. Own both `PREFIX` and `TERMUX__PREFIX`, dpkg status, repository lists, AKGUR index and the entire executable search path. Zsh reserves `PREFIX` during completion. Include an executable recording stub in opt-out tests and keep all package actions off the host.

For unmet APT dependencies, replay the package relation and native error on separate streams in both arrival orders. Check that compact output includes the relation and remedy, and that the process returns the native failure status.

Exercise sudo password handling with fake sudo on a private controlling terminal and in a detached session. For RubyGems diagnostic changes, replay native messages through both entry points with a fixture gem executable.

For npm upgrade/receipt changes, run package-core `test_npm_updates`, `test_script_receipts`, `test_npm_scripts` and `test_npm_global`, then the integration and bundled checks. Use owned prefixes/config/state and the loopback registry for native evidence; verify unchanged repeats, nested rebuilds, recipe boundaries, query failure and approval drift without touching host packages or receipts.

Exercise an outdated direct npm installation shared by several dependents and a current direct installation with an outdated nested copy. Verify the exact candidate records in the listing and the exact targets in the upgrade preview.

Application relocation and migration use `tools/test_bundled_apps.py` and `tools/test_app_migration.py`; synthetic legacy roots must never inherit the host Termux prefix. Keep core application checks and shared menu/native checks alongside them. See [application plugins](../../docs/plugins.md).

For number presets, run `python3 -B tools/test_tmux_numerals.py -v`. Check whole-value fallback, wide cells, unchanged targets and independent upper and lower rows.

For harness indicators, run `python3 -B tools/test_harness_indicators.py -v`, `python3 -B tools/test_harness_notifications.py -v` and `python3 -B tools/test_codex_editor.py -v`. Use private foreground processes and isolated hook destinations. Include timing, single-pane priority, count liveness, literal templates, replacement and suffix choices, mode changes and the verified Todo launch lifetime. Keep the Pi plugin fixtures in memory and test hook registration separately from real Android delivery.

For Codex Thinking and Plan changes, add the [Plan signal, worker and view tests](../../docs/testing.md#codex-attention-bridge). Include the detection switch, an older queue, bounded visible matches, per-field inheritance and the mixed red, yellow and green cases. Use only synthetic panes and inert Android stand-ins.

For Codex attention hooks, queue or activation changes, follow the [notification maintenance guide](codex-notifications.md), run `python3 -B tools/test_codex_alerts.py -v` and the existing Codex/status regressions, and validate setup/undo with the file-platform checks. Mock Android calls, use private sockets and all-owned HOME/CODEX_HOME/XDG roots, and keep real hook trust/device acceptance separate.

For todo, use `tools/test_todo.py`, `tools/test_todo_menu.py` and the generated-adapter check described in [todo testing](../../docs/testing.md#todo-goals). Keep all goals, journals and project registrations inside owned roots. Test fixed Dots versus standalone scope, read-only noncreation, stale popup selections, rollback and exact data. Use private tmux clients; report native PowerShell/Linux/WSL acceptance separately.

For profile configuration and legacy migration, run `python3 -B tools/test_profile_config.py` and affected profile, shell, file, Git and theme regressions. Isolate writable checkouts as well as HOME/XDG roots, because configuration now belongs to the selected profile. See [profile configuration tests](../../docs/testing.md#profile-configuration).

For core registry/profile environment changes, run `tools/test_profile_backend.py` with Python and the affected profile, config/menu, file lifecycle and shell suites sequentially. Verify combined registry/profile recovery and all generated namespaces before marking complete. See [backend verification](../../docs/testing.md#core-registry-and-generated-profile-environment).

Font workflow verification: `python3 -B tools/test_font_workflows.py` uses owned homes/checkouts and mocked registration for installed-font copying, migration, partial retention, preferences, exact Restore and failure rollback.

For changes to application glyphs or their public keys, run `tools/test_config_identity.py` to check the old spellings, new writes and native-map boundaries. Visual configuration changes additionally run `tools/test_config_live.py` and affected style/config/menu/theme/shell suites sequentially. Never let fixture refresh discover or activate the developer’s real consumers; use private tmux sockets and mocked non-tmux adapters.

For application/formatting configuration changes, use the focused [configuration coverage checks](../../docs/testing.md#configuration-coverage-checks), then the affected consumer suites. Native weather edits must retain comments/unknown fields and pass native validation; tree-list tests must prove context ancestors cannot mutate goals.

Separated-preference or appearance-import changes require `tools/test_preference_files.py` plus affected Config/style/profile/shell regressions. Bak grammar and registrations require `tools/test_backup_completion.py`; test real installed shells separately from provider/protocol checks. Preserve exact data and verify missing/created preference files invalidate owned warm startup bundles.

For Zsh completion appearance, run `tools/test_completion_colors.py` and affected
Config/preferences/startup/shell/completion suites sequentially. Use owned PTYs
and copies of public plugins, never personal startup or a live shell reload.
Verify selected colors, exact insertion, group/preview identity, plain modes,
reload compatibility and unchanged-prompt subprocess counts. Keep native desktop
and optional binary-plugin evidence separate; see [completion checks](../../docs/testing.md#shell-completion-colors).

For the optional Codex quota widget, run `tools/test_codex_status.py` and `tools/test_tmux_quota.py`, then the affected widget/Gitmux/status/Config suites sequentially. Use an owned procfs fixture for quota presence, synthetic aistat providers and owned credential metadata. Follow [quota acceptance](../../docs/testing.md#codex-quota-widget).

For setup tests, use `--offline` or `--no-dependencies` in addition to owned paths unless using fake providers. Run `tools/test_setup_dependencies.py` and `tools/test_setup_stages.py` for refreshed mappings or acquisition logic. For startup timing use the isolated shell-readiness PTY runner serially with stable before/after inputs. For bootstrap acquisition keep Git transport local and use temporary homes. Use the [startup verification guide](../../docs/testing.md#platform-profiles-and-startup-bundles) for interactive first-use, installer migration and preview regressions.

For [native Git status](../../docs/testing.md#native-git-status), use owned
Git fixtures and private tmux clients. Run the paired timing harness alone.
Keep fresh CLI costs separate from worker scheduling and edit visibility.
