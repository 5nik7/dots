# Package workflows

## Package name priority in FZF (2026-12-19)

**Implemented menu update** by `dots-pkgs-maintenance`. Both launchers and bundled fuzzy completion use the [same package picker](../docs/packages.md#package-picker-rows). FZF 0.60+ gives extra weight to name matches and prefixes without reloading the catalog on each keystroke. Earlier versions and non-extended mode use position and matched word length to break ties. The original numeric ID still drives preview and selection.

**No configuration integration change needed.** Ranking uses the existing name and description fields. Colors, layout, aliases, help, completion records across all six shells and machine output stay unchanged. The plugin already ships through setup. No Windows destination or root README change is needed because this affects only FZF interaction. Native PowerShell uses Gum or numbered selection. Native Linux and WSL terminal checks remain pending.

**Termux verification.** Under the [presentation gate](README.md#presentation-gate-for-every-plan), private terminals with fixture packages covered typed and initial queries, description matches, multi-selection across edits, installed filtering and cancellation. FZF 0.74.5 and 0.76 development builds exercised ranking. At 40, 80 and 120 columns, `pkgs in`, `dots pkgs un` and `dots pkgs search` put `git` first and a description-only hit last. Older versions have option fixtures only.

## Termux akg label (2026-12-17)

**Implemented by the `dots-pkgs-maintenance` owner.** Both launchers show `akg (apt)` in package details, progress and compact results. **Menu update.** The existing picker header and preview use the same label. **No configuration integration change needed.** The manager and muted styles already supply both colors. This display change leaves the `apt` ID, JSON, raw output, metadata, aliases and completions intact. It requires no setup, Windows destination or root README changes.

**Verification on Termux.** Isolated fixtures checked the theme colors and plain alignment at 40, 80 and 120 columns, narrow previews, and both launchers with recording executables. The label is specific to Termux APT. Native Windows and PowerShell rendering remain untested here.

## Termux akg frontend and completions (2026-12-16)

**Implemented.** An installed akg is preferred on the active Termux APT database. Removal, scoped upgrades, holds and APT-specific flags stay on the existing pkg path. An explicitly scoped AKGUR upgrade reports the skip and exact native command. Local indexes feed package views and [direct akg completion](../docs/shell-init.md#termux-akg-completion). Termux manifests preserve the community source and refuse conflicting installed origins. See [frontend behavior](../docs/packages.md#termux-package-frontend) and the [presentation gate](README.md#presentation-gate-for-every-plan).

**Configuration update.** Add the native string `pkgs.termux_frontend` with choices `auto` (default), `pkg` and `akg` for both launchers on their next invocation. Reuse package and completion appearance preferences. **Menu update.** The Config browser, package pickers and existing review menus share the new choices, source labels and transaction plan. No separate launcher is needed. Owners are `dots-pkgs-maintenance`, `dots-config` and `dots-shell-integration`.

**Delivery.** Existing checkout links and shell initialization deliver this optional frontend without acquiring packages, changing Windows destinations or adding standalone installation files. No root README change is needed because initial setup and first commands are unchanged. Static Dots grammar and the manager ID remain stable. Help and doctor explain the frontend. Direct akg completion covers aliases, options, files, installed packages and cached versions.

**Verification on Termux.** The isolated package run passed 154 tests with three runtime skips. Both launchers and the Python controller passed recording-manager checks, including Config selection and non-mutating previews. Package styles, reports, metadata and all 120 static pkgs completion contexts passed. Native Bash, Zsh, Fish, Nushell and Xonsh exercised direct akg completion. Private Zsh/fzf-tab terminals at 40, 80 and 120 columns verified name-only filtering, visible descriptions, active group color, Ctrl-X preview and literal insertion including `akgur/`. The first Zsh fixture exposed a read of device metadata when ZLE shadowed PREFIX. The corrected reader uses TERMUX__PREFIX during completion and repeat checks used isolated data.

In 17 alternating warm pairs under concurrent load, sourcing the completion adapter took 4.10 ms in Bash and 3.78 ms in Zsh, up from 3.58 and 3.00 ms. Registration does no package lookup. PowerShell bridge records passed. Native PowerShell, desktop Linux, WSL, Windows PowerShell 5.1/7 and live package transactions remain untested.

## PKGS header for help and upgrades (2026-12-14)

**Scope.** Show the supplied five lines once above package help, upgrades,
upgrade dry runs and update listings. Use theme `cyan` with an ANSI cyan
fallback, then leave one empty line before the existing heading. Keep the
artwork plain when color is disabled and omit it below 30 columns. Preserve
raw output, JSON, redirected text, completion and static `dots help pkgs`.

**Menu update.** Existing package menu readers share the terminal header.
No new menu actions are needed. **No configuration integration change needed.**
The existing theme and color policy supply the foreground. The
`dots-pkgs-maintenance` skill owns both launchers and the shared Python
renderer. Command metadata, aliases and six-shell completion stay unchanged
because the grammar is unchanged. The installed wrappers already use this
renderer. Bootstrap, Windows app destinations and the root README's setup
and first commands are unaffected.

**Verification.** On Termux, 94 focused tests passed with isolated managers.
Private tmux sessions covered both launchers at 40, 80 and 120 columns,
the 29/30 cutoff, exact spacing, theme cyan and plain text. The installed
Termux emulator preserved the header, live progress and final results across
rotation. Twenty comparisons against `b9089a2` matched stdout, stderr and
exit status for raw, JSON, redirected, error, completion and other unaffected
outputs. Native Linux, WSL and Windows PowerShell 5.1/7 terminal checks
remain pending.

## FZF shortcuts and preview frame (2026-12-14)

**Implemented menu update.** Both command forms and bundled fuzzy completion use muted shortcut lines and a sharp preview frame. Install opens its preview by default, including `in`, `--installed` and fuzzy install completion. Explicit package layouts take precedence. Other package pickers retain their initial visibility. Command and option completion keeps its small picker with muted shortcuts and no preview.

**Configuration update.** Reuse `colors.pkgs.muted` and the active theme's `lighter_background` on the next invocation. Keep shell FZF settings, application configuration files and theme publication unchanged. The owner is `dots-pkgs-maintenance`. The installed wrappers already load this code, so installer assets, Windows destinations and the root README's setup instructions need no changes. Help, aliases, metadata and six-shell completion records keep the same grammar and data.

**Verification.** On Termux, private tmux sessions with fixture managers and real FZF 0.75 checked `pkgs in`, `dots pkgs install`, `pkgs un` and `dots pkgs search` at 40, 80 and 120 columns. The captured hints and frame matched the fixture palette with inherited hidden previews and a left border. Ctrl-X, Alt-I, cancellation, fuzzy name insertion, explicit hidden layouts, `NO_COLOR` and `--color=never` passed. FZF still clips long hints in narrow panes. Isolated tests covered literal records, raw output, style overrides and native Windows selectors. Native Linux and WSL terminal checks and Windows PowerShell 5.1/7 regression checks remain pending. Windows keeps its Gum or numbered selector and Details action.

All 67 focused package tests and 10 style tests passed. The Termux emulator integration passed on retry with Android runtime paths available. Nine broader core failures and the missing-prerequisite status mismatch also reproduced on unchanged `b9089a2`. They cover legacy completion migration, standalone installer preflight, mirror and export progress assertions, and setup reporting.

## npm direct dependency updates and APT failure details (2026-12-01)

For automatic global npm upgrades and the read-only update listing, resolve
each installed package's direct dependency record when npm returns a single
object or multiple records. Match native inventory and request detailed npm
metadata only for unresolved names. Exclude nested-only candidates and preserve
query failures for malformed or conflicting direct records. When older npm
versions omit the dependent's location, consult the local dependency tree
within the same query budget.

Compact APT upgrade failures prioritize the unsatisfied dependency and APT's own repair
hint. A file collision requires a separate decision about which package to keep.
The Termux profile retains the Mesa Zink renderer and disables the conflicting
Android renderer for future restores.

**Integration.** The existing package upgrade and update-list menus call the
shared planner. No configuration integration change needed because existing
output preferences control diagnostic detail. The same command grammar serves
all six completion adapters. Bootstrap, Windows app destinations and the root
README's installation and first commands need no changes. The family owner is
`dots-pkgs-maintenance`.

**Verification.** Entry-point fixtures check the exact npm JSON candidate list
and record which packages the native install receives. APT fixtures check the
native stdout and stderr lines under `--raw` and ordinary redirection.
Private Termux terminals at 40, 80 and 120 columns displayed both
`virglrenderer-android` and its missing `virglrenderer-bin` dependency, plus
APT's repair hint. Both `pkgs up` and `dots pkgs up` reported native exit 100
and returned bulk exit 1. Native Linux and WSL package sessions and Windows
PowerShell 5.1/7 regression checks remain pending. Windows package operations
use WinGet.

On the affected Termux installation, `dpkg --audit` returned no outstanding
work after removal of `virglrenderer-android` and configuration of the pending
packages. APT's simulated check and full upgrade both succeeded with zero
changes. Mesa Zink still owns `virgl_test_server`, and `angle-android` remains
installed.

On Termux with npm 12.2.3 and its cached registry data, the global listing
reported one candidate, `sharp 0.35.5 → 0.35.6`. The global Dots upgrade dry-run
selected `sharp` and the configured Codex recipe. Two online checks timed out
while the registry returned HTTP 403 responses. The successful listing and
dry-run used `npm_config_offline=true`.

The package core ran 299 tests on Termux with 296 passes and one native skip.
Two legacy tests also failed on the unmodified checkout at `3c13359`. Completion
migration retained its old file, and the standalone installer's copied runtime
could not import `help_adapters`. The bundled application and report suites passed
with one skip each. Package integration passed 20 of 21 tests. The unmodified
checkout reproduced the remaining failure. With Go missing, setup stops during
preparation and reports the package stage as `preview`. The test expects `incomplete`.

## WinGet inventory during Git publication (2026-11-26)

WinGet export previously launched two exact-ID processes per eligible package under one 45-second manager deadline. The Windows adapter now queries the verified community catalog for each installed scope and joins the results to the installed records by ID. A failed or truncated scope query stops the update. The existing per-ID checks remain available for modules without the catalog factory.

Native PowerShell 5.1 and 7 each read 206 installed records with WinGet 1.29.380. The bulk result agreed with all 166 scoped CLI queries for the 83 unique community IDs on this host. The PowerShell 7 bridge took about five seconds. The native `dots git publish --all --update-packages --dry-run` selected the Windows profile manifest. Isolated fixtures cover the same publication stage with 150 user packages, manual pins, missing and conflicting scope evidence, and catalog failure.

The package and Git maintenance owners retain the existing routes. No configuration integration change needed because the read budget and scope selection already apply. The existing menus, completion, presentation, bootstrap assets and Windows destinations use the same adapter. No README change needed because setup and first commands are unaffected. Bash publication uses the shared manifest stage with its platform's existing managers.

## Distribution-managed RubyGems self-updates (2026-11-26)

For automatic gem upgrades, use the selected RubyGems runtime's `Gem.disable_system_update_message` policy when planning the built-in self-update. A positive restriction skips the `RubyGems` target. Eligible gems still run in their requested scope. If the probe is inconclusive, run the native self-update under its existing protections and report its exit status. Named targets, manager replacements, upgrade listings and the existing configuration opt-out bypass the probe.

**Presentation and integration.** Show the existing compact skip count and the reason in dry-run and raw plans. The maintenance owner is `dots-pkgs-maintenance`. No configuration integration change needed because `apps.pkgs.upgrade.gem_system` already controls the native step. The existing upgrade menu uses the shared planner. The same routes, flags and aliases serve all completion adapters. Both shell entry points load the bundled core from the existing installation, including the Windows app destination. No README change needed because this affects package upgrades after setup. See [upgrade scope](../docs/packages.md#upgrade-and-scope).

**Verification.** On Ubuntu 24.04 under WSL, both `pkgs up --dry-run` and `dots pkgs up --dry-run` read the restriction from the selected `/usr/bin/ruby3.2` and showed the skip reason with an isolated Gem user directory. Seven focused RubyGems tests and both command integration cases passed. They cover empty and populated inventories, verified updates, raw output, recipe boundaries, and a native failure following an inconclusive probe. The package report, bundled launcher, adapter generation and documentation checks passed. The regenerated local wiki also picked up an earlier change to the theme plugins guide. Native Linux, Termux, and Windows PowerShell 5.1/7 end-to-end checks remain pending.

Six failures in the broader package core and integration suites also reproduced on unchanged `HEAD`. They concern Bash completion registration, two legacy installer cases, a uv receipt, missing-prerequisite reporting and the Windows menu fixture discovering WinGet on the WSL PATH. The menu fixture passed with Windows executables excluded from its PATH.

## Finer overall upgrade progress (2026-11-25)

Count work reported by the running upgrade. APT supplies a transaction summary, archive requests and package operations. Pacman supplies the current package index and total. Go tool version comparisons and installed-version snapshots provide preparation and verification checkpoints. Keep equal manager shares, plan each manager on demand, and reserve command completion for its return. Display tenths of a percent during compact upgrades.

The existing upgrade menu and all shell entry points use the shared Python workflow. No configuration integration change needed because the existing progress preference controls this display. The command grammar, completions, installer assets, Windows destinations and root README setup instructions still apply. The maintenance owner is `dots-pkgs-maintenance`.

Verified on Termux with test-owned managers through both `pkgs up` and `dots pkgs up` at 40, 80 and 120 columns. In a two-manager fixture with 39 APT upgrades, the transaction summary and first two archive requests advanced overall progress through 16.8%, 16.9% and 17.0%. Focused tests also cover repeated or missing events, local transfer counters, cancellation and raw output. The broader suites retain the known standalone installer and completion migration failures. The Git status progress assertion also fails on the unmodified revision. Native Linux, WSL and Windows PowerShell 5.1/7 terminal checks remain pending.

## Sudo prompts and Termux RubyGems diagnostics (2026-11-25)

The shared runner pauses progress before spawning sudo and resumes on recognized package-manager activity. Linux and WSL system managers can authenticate through the controlling terminal. Progress stays paused throughout paru and yay commands because the helpers may request elevation again. Detached sudo receives its own noninteractive flag even if a manager operand also equals `-n`. A denied credential fails that manager. An interruption stops the bulk run.

The built-in Termux RubyGems self-update omits Bundler's private-file readability notices and their standalone gemspec help line from a successful compact result. Other warnings, bounded failure context, full raw and redirected output, and on-disk permissions retain their existing behavior.

The maintenance owner is `dots-pkgs-maintenance`. No configuration integration change needed. Sudo owns credential policy and existing output modes select diagnostic detail. The package menu already hands execution to a terminal. Grammar, six-shell completions, installer assets and Windows app destinations use the existing routes. The root README's setup and first commands still apply.

On Termux, replaying the installed Bundler validator's 345 file warnings and help line produced zero compact warnings and zero overflow. The standalone, Dots Bash and Python entry points passed at 40, 80 and 120 columns, including byte-exact native warnings under `--raw` and ordinary redirection. Private-terminal tests covered sudo retries, hidden input, native progress resumption, helper-owned prompts and Ctrl-C. Detached fixtures covered denial, cached authorization and manager flags. Native Linux and WSL password-policy checks and native Windows PowerShell 5.1/7 regression checks remain pending.

The package-core run reproduced the documented legacy completion-migration and standalone-installer failures. It also caught a POSIX executable lookup in the simulated Windows console. After restricting the lookup to POSIX, all nine applicable native-adapter tests and all seven sudo tests passed. The integration suite retained the known setup-prerequisite status mismatch (`preview` versus `incomplete`). Bundled launcher checks, plugin report checks, command validation and the local Wiki check passed.

## Package picker rows and colors (2026-11-23)

Show `package · [i] · description` for visible installed packages in the FZF search and install pickers, and `package · description` in the installed-only uninstall view. Preserve cached `[e]` in both and omit empty fields and their separators. Keep versions and repository names available in the preview. Manager names use bold theme `accent`, package names use bold `bright_magenta`, descriptions use `light_foreground`, and separators use the theme's muted foreground. See [package picker rows](../docs/packages.md#package-picker-rows).

**Configuration update.** Add `colors.apps.pkgs.picker.description` to the existing style catalog so descriptions and separators can be styled independently. **Menu update.** Open the install picker with installed candidates hidden. Alt-I switches between available and all candidates. The native Windows install selector provides a show/hide action. Explicit `--installed` opens the installed-only inventory visibly. Apply the same initial state to fuzzy install completion. Search and uninstall retain their existing initial candidate sets. The owning skill is `dots-pkgs-maintenance`. Existing aliases, completion records, launcher actions, installer/bootstrap assets and Windows destinations already deliver the routes. No root README change is needed because setup and first commands are the same.

**Verification.** On Termux, real FZF displayed the expected search and uninstall rows through `pkgs` and `dots pkgs` at 40, 80 and 120 columns. The fixture palette reached the manager header, package name, descriptions and separators. Isolated tests covered both markers, empty descriptions, removal aliases, literal selection and fuzzy completion, `NO_COLOR`, and explicit Config overrides. Linux and WSL use the shared FZF picker. Native Windows uses the shared package styles and its Gum or numbered selector. Native Linux, WSL and Windows PowerShell 5.1/7 visual checks remain pending.

On Termux, `pkgs in` and `dots pkgs install` opened with only uninstalled packages visible at all three widths. Alt-I revealed and hid the installed rows. Real FZF also revealed packages from an empty initial view, and `--installed` opened the installed-only view. Captured rows showed separate theme colors for descriptions and separators. Isolated completion and native selector fixtures checked candidate visibility and exact selection.

## uv hardlink fallback notice (2026-11-21)

Implemented in the compact upgrade summary. It suppresses uv's hardlink-to-copy performance notice and its two advice lines. The standalone, Dots and Python entry points passed with an isolated uv fixture on Termux at 40, 80 and 120 columns. The fixture verified the native failure message and exit status, and the complete notice under `--raw` and ordinary redirection.

The package maintenance owner is `dots-pkgs-maintenance`. No configuration integration change needed because the existing output modes cover this choice. The existing upgrade menu uses the shared summary. Command grammar, completions, installer and bootstrap need no updates for a diagnostic filter. The package guide covers the behavior, so no root README change is needed. Bash and PowerShell use the shared Python observer. Native desktop acceptance remains pending.

## Termux uv tool source-build prevention (2026-11-19)

Implemented and verified on Termux. Automatic unnamed Termux uv tool upgrades pass native `--no-build`, matching the existing pip wheel policy. Typer's installed Pydantic Core Android wheel remains usable, but a newer Pydantic release requires a Core release without an Android wheel and triggers Maturin. Let uv select a compatible wheel-backed dependency set; preserve failures when resolution is impossible. Preserve named targets, install operations, replacement recipes, explicit build/binary recipe flags and native build/binary environment overrides. Do not hard-code package versions, suppress native failures or add retries.

Owner: dots-pkgs-maintenance. Configuration: **no configuration integration change needed**, because existing native recipe flags and uv controls provide overrides. Menu: **no change**, existing upgrade actions use this shared adapter. Completion/metadata: **no change**, no grammar or aliases change in the six shell adapters. Installer/bootstrap and Windows app destinations: **no change**, existing source-backed Bash and PowerShell routes share the Python core; only Termux automatic upgrade arguments change. Root README: **no change**, this belongs in the package guide. Follow the [presentation gate](README.md#presentation-gate-for-every-plan); preserve native raw/redirected bytes, JSON schema, compact diagnostics/status and verified Updated names.

Acceptance: isolated plan/override/recipe tests; real uv with local wheel/source fixtures proving compatible resolution, no build-backend execution, persisted tool settings and truthful failure when no wheel is available; standalone/Dots entry points, dry-run and compact/raw results at 40/80/120 columns. Run focused and broader safe package checks, source docs and local Wiki validation. Native Linux/WSL and Windows PowerShell execution remain pending; fixtures must prove their native arguments remain unchanged. Separately, the user's repair request authorizes a bounded live Typer upgrade with `--no-build`, retaining its receipt and launcher baseline, followed by dependency/CLI checks and a uv-only automatic upgrade. Do not run the other host package managers.

Verification: the 55 focused compatibility/native-adapter/workflow cases had 54 passes and one unavailable native Windows Node skip. The new three-entry-point uv integration case passed, including 40/80/120-column compact output, dry-run, raw/redirected data and failure propagation. The full package-core run exercised 265 cases: 262 passed, one native skip, and the two previously documented legacy completion/installer failures remained (`test_exact_migration_preserves_symlink_permissions_and_bytes` and `test_installer_preflight_is_nonmutating_and_overrides_work`, missing `help_adapters`). No change to those unrelated owners is included. The full package integration run passed 18 of 19 cases; the previously documented `test_missing_prerequisite_does_not_apply_configuration` failure remains (`preview` versus `incomplete` after the missing Go prerequisite).

Live repair: Typer 0.29.2 remains current, retaining compatible Pydantic 2.14.3/Core 2.50.4 instead of building Core 2.50.5. Native `uv tool upgrade typer --no-build` succeeded, the Python Typer launcher worked, and `pkgs up --manager uv-tool` completed with Updated none. All 24 tool environments passed `uv pip check`; each receipt gained `no-build=true` with other settings unchanged, and both Python/Erlang Typer launcher targets were preserved. Receipt baselines and validation evidence are retained under `~/.local/state/pkgs-repairs/uv-wheels-20261119T201446Z`. Only uv tools were included in the authorized live repair; no other host manager ran.

Bundled launcher checks passed (17 passes, one native skip), as did shared reports (nine passes, one native skip). Generated adapters, skill validation, Bash syntax, Markdown links and whitespace checks passed. The local Wiki was rebuilt and checked healthy under transaction `2da4d89cca3e4827a8935208a2e70c33`, also synchronizing existing canonical Configuration/Testing changes that its clean export had not yet included. Native Linux/WSL and Windows runtime acceptance remains pending. No commit or push was performed.

## Repeated npm script review (2026-11-17)

Implemented and verified with isolated fixtures. Automatic unnamed global npm upgrades query eligible ordinary targets through bounded native `npm outdated` and install only names with a different wanted version. Current packages produce no ordinary install command. Query failures remain failures. Named targets and projects retain existing semantics; nonempty manager upgrade recipes bypass filtering, and per-package recipes/pins remain outside the ordinary query. No new npm approval policy is written.

Save successful script receipts after the entire review/rebuild batch completes, rechecking reviewed metadata and fingerprinting final outputs. This prevents a later nested dependency rebuild from immediately invalidating the parent receipt. Only explicitly approved and natively confirmed runs qualify; failed/interrupted batches do not finalize new receipts. Declined scripts remain unreceipted. Receipt failure warns without misreporting successful native execution. Existing receipts and their schema remain unchanged; changed versions/files, reinstall or missing outputs still require review.

Owner: dots-pkgs-maintenance. Configuration: **no configuration integration change needed**, since this repairs default planning and receipt timing while preserving native recipes and current styling. Menu: **no change**, existing upgrade routes share the core. Completion/metadata: **no change**, grammar and aliases are unchanged. Installer/bootstrap and Windows app destinations: **no change**, existing Bash/PowerShell routes use the shared implementation and platform-owned state paths. Follow the [presentation gate](README.md#presentation-gate-for-every-plan), retaining compact progress/results and exact raw/redirected/JSON interfaces.

Acceptance: native loopback registry with an owned npm prefix proves an update followed by no reinstall; nested parent/dependency receipts survive the completed batch and skip repeated review. Cover recipe/scope/skip boundaries, query failures, drift/missing outputs, malformed evidence, receipt failure and interruption, plus all entry-point aliases at 40/80/120 columns. Run focused package checks and broader safe integration/bundled suites; separate pre-existing failures and pending native Windows/Linux/WSL acceptance. Synchronize canonical docs and the available Wiki. Preserve the earlier mirror/Ruby PATH changes and unrelated checkout work. Never upgrade host packages or run installed host scripts for verification.

Verification: the 23 focused npm planning/receipt/native-script checks pass. The broader package runner exercised 263 cases; three old fixture failures caused by the newly required version query were corrected, and all 57 checks in the affected workflow/update/Termux/native-npm modules pass on rerun. The two previously documented legacy completion/installer failures remain outside this change. The full 18-case integration run retained the known missing-prerequisite failure and exposed a pip scope-display mismatch from invoking the runner as `python` instead of the documented `python3`; that pip test passes under `python3`. The new repeated-npm-upgrade integration case passes across all three entry points at 40/80/120 columns. Native npm evidence includes matching individual/batched parent/dependency metadata and an unchanged second upgrade with no install or script approval. Bundled launcher checks pass (17 passed, one native skip), as do shared reports (nine passed, one native skip).

The local Wiki was rebuilt and checked healthy under transaction `8409872166aa43ee8c35cdcb91f5fe76`, retaining prior generated changes and synchronizing current canonical documentation, including concurrent tmux documentation. Generated command adapters, skill validation, relative Markdown links and whitespace checks pass. Live host packages, npm policies and receipt files were not changed; no host scripts, shell reload, commit or push were performed. Native Windows/Linux/WSL execution remains pending.

## Termux mirrors and Ruby user PATH (2026-11-17)

Implemented and verified with isolated Termux fixtures. Automatic Termux APT upgrades use `pkg --check-mirror upgrade --fix-missing -y`, retaining the native combined mirror/index/full-upgrade flow. Force mirror checking once across native recipe groups; preserve hooks, replacements, named targets, mirror opt-out, native failures and actual-version update summaries. Validate the active backend before passing flags to pkg. Pacman retains its own upgrade route, direct APT fallback retains no mirror capability, and Linux/WSL/native Windows behavior is unchanged. Forced probes are availability checks, not a speed benchmark.

Reuse compact progress for observed Checking mirrors and Updating repositories stages. Keep mirror/index chatter suppressed, fragmented output bounded, genuine prompts visible and raw/redirected bytes intact. Follow the [presentation gate](README.md#presentation-gate-for-every-plan). Add Ruby 4.0's existing XDG-aware user bin path through the shared Bash/Zsh extpath helper, with no Ruby startup subprocess or live reload.

Owner: dots-pkgs-maintenance with shell integration and CLI presentation. Configuration: **update existing presentation consumers; no new controls**, since existing native recipes and pkgs styles cover this behavior. Menu: **no change**, existing upgrade routes reach the shared core. Completion: **no change** to all six shell adapters or aliases because grammar is unchanged; verify generated adapters and both command forms. Installer/bootstrap: **no change**, source-backed entry points already share the implementation. Windows app destinations and PowerShell routes are unchanged; native Windows/Linux/WSL acceptance is separate from Termux fixtures.

Acceptance: isolated APT/pacman flags and mismatch refusal; direct fallback; split policies, explicit targets and replacements; mirror opt-out; dry-run without manager execution; compact stages/fragmented lines/prompts at 40/80/120 columns; native failure/interruption and independent-manager continuation; verified changed names; full raw/redirected output; standalone and Dots-prefixed aliases; Bash/Zsh syntax and disposable repeated PATH sourcing. Run focused package/output/integration checks, generated-adapter and documentation checks, then rebuild/check the local wiki. Never upgrade host packages or change live mirrors for verification.

Verification: all six new package cases pass, including private terminals at 40/80/120 columns with color and NO_COLOR, and the new integration case passes across standalone, Dots Bash and shared Python entry points. Bash/Zsh syntax and eight disposable PATH scenarios pass; the 11 shell-environment tests and two focused Bash/Zsh initialization/reload cases pass. Bundled launcher checks pass (17 passed, one native skip), as do shared reports (nine passed, one native skip). Generated adapters, relative Markdown links and whitespace checks pass. The local wiki was rebuilt and checked healthy under transaction `3e7b599a99ea4a78a8cceddb1e3ef14a`; its clean checkout also contained generated pages behind earlier canonical changes, which were synchronized in the same build. No host packages, live mirrors, shell reloads, commits or pushes were performed.

Broader baselines are not fully green: the package core ran 254 tests with 251 passes, one skip and two existing failures (`FileOnlyCompletion.test_exact_migration_preserves_symlink_permissions_and_bytes`, retained legacy completion; `FileOnlyCompletion.test_installer_preflight_is_nonmutating_and_overrides_work`, retired standalone installer lacks `help_adapters`). The integration suite had 16 passes and one existing failure (`test_missing_prerequisite_does_not_apply_configuration` expects `incomplete`, but an empty PATH stops at the missing Go prerequisite with package status `preview`). All three failures reproduced using unchanged HEAD package modules in disposable checkouts; their unrelated implementations were left unchanged. Native Linux/WSL/Windows and live repository/package acceptance remain unclaimed.

## Compatible upgrades, package styles and script receipts (2026-11-11)

Implemented and verified. Automatic Termux pip upgrades use compatible
wheels, keeping an installed compatible version when a newer dependency needs a
source build. Explicit targets, native format controls and replacement recipes
retain deliberate source-build behavior. Native resolution errors remain errors;
independent packages continue. Verify with a local index and disposable Python
environment, without installing host packages. Upstream w3lib 2.6.0 introduces
the Rust-backed frostwork dependency; the session cannot fetch that release for
a live build reproduction.

Automatic gem upgrades include `gem update --system --no-document`, even with
no ordinary user gems. Keep native permission/distribution protections, recipe
boundaries and truthful before/after RubyGems versions. Add a native
`apps.pkgs.upgrade.gem_system` boolean (default true) to disable self-update.

Expose consumer-backed `colors.apps.pkgs` styles for reports, identities,
packages, values, statuses, skip counts, previews, streams and progress through
the existing style catalog and Config browser. This revision introduced the original
package accent and an explicit Termux profile setting, superseded by the
[package picker update](#package-picker-rows-and-colors-2026-11-23). Precedence remains shared defaults, parents, then profile;
activation is next invocation. Keep raw/JSON/completion and resource/FZF chrome
contracts. Configuration: **add** these bindings, **update** package accent.
Menu: **no new menu**, existing Config and package routes reach the consumers.

Remember only verified successful npm script runs for the exact installed tree.
Store bounded atomic receipts under pkgs state, keyed by metadata and installed
file identities; missing receipts, changed versions, reinstalls, missing outputs
or drift require approval again. Never infer success from package presence, persist
an npm allow policy or approve new scripts automatically. Receipts only avoid
repeated review; failures and declined scripts remain unapproved.

Dependencies: inspect native failure and configuration ownership first; implement
style bindings before the active-profile save; verify installed script completion
before recording a receipt. Preserve completed Todo IDs/statuses and append
decisions/verification only. Acceptance includes isolated pip wheel fallback,
RubyGems-only upgrade, script receipt invalidation, style inheritance/reset,
actual consumers at 40/80/120 columns, plain/raw/data behavior and both entry
points. Shared Python covers both shell adapters; native Windows keeps WinGet
selection, with native Windows/Linux/WSL execution pending. Synchronize canonical
docs, skill guidance and local wiki; do not publish or upgrade host packages.

Owner: dots-pkgs-maintenance, with dots-config and shared CLI presentation.
Verification: 221 package-core tests, 16 entry-point/integration cases, 13 shared
progress tests, and 27 Config/style checks pass. The 10-test plugin report suite
passes with its native PowerShell case skipped on Termux. Coverage includes real
pip with local fixture wheels, independent package failures, protected RubyGems
self-update with empty inventory, npm completion-receipt invalidation, 40/80/120
column output, plain/raw data and native Bash/Zsh/Fish/FZF completion. No host
packages or npm scripts were changed/run. At verification time the active Termux profile explicitly set the package foreground to accent, confirmed through Config provenance and its resolved palette color. Command validation (245 routes), generated
adapters, shell syntax, skill validation, relative links (1296 across 162 files),
diff checks and local wiki generation/check pass. The completed 10-goal Todo tree
retains its IDs, parent relationships, criteria and statuses; only root notes are
appended. Native Linux/WSL/Windows execution remains a separate pending check.

## Compact diagnostics and package colors (2026-11-10)

Implemented and verified. The exact reported npm force/allow-scripts notices are
filtered only in compact output. Pip diagnostics are collected per command,
prioritizing failed commands using their exit status and collapsing native
dependency-conflict blocks into one notice with `python -m pip check`. Keep up to two useful error details,
Failed identities, truthful Updated results and nonzero failures. No dependency
repair is included. Raw and ordinary redirected manager output remain native.

Package identities in result fields and progress use active palette yellow;
punctuation, exit statuses, labels and muted skip counts retain their styles.
Inactivity still shows manager, stage, target and M:SS after 15 seconds, without
the word quiet. Shared progress spans use inert-text cell clipping, independent
style resets and one-time style resolution; existing string callers keep their interface.

Dependencies: shared progress spans precede package progress integration;
per-command collection precedes failure-priority acceptance. Owner:
dots-pkgs-maintenance. Configuration: **update** existing palette consumer,
without a new setting/store. Menu: **no change**, shared runner covers existing
actions. Both shell surfaces use shared Python; native Windows keeps WinGet-only
selection. Actual native Windows/Linux/WSL acceptance remains pending.

Acceptance: isolated native-fake pip conflict/failure/continued-success sequence,
exact warning filtering and raw preservation, themed package-only spans at
40/80/120 columns, plain/NO_COLOR, timer reset, cancellation and terminal cleanup.
Run package/progress/integration checks, synchronize canonical docs and local
wiki, and append verification to the completed Todo tree without reopening goals.

Verification: 213 package-core tests, 15 entry-point/integration tests and 13
shared-progress tests pass. The 10-test plugin report suite passes with one
native PowerShell check skipped on Termux. Tests cover 40/80/120 columns, theme
color overrides, raw bytes, native fake conflict/failure/continuation, scripts
approval boundaries, cancellation and terminal restoration. Command validation
(245 routes), generated adapters, shell syntax, skill validation, relative links
(1294 across 162 files), diff checks and local wiki build/check pass. No host
packages or dependency versions were changed. The completed 10-goal Todo tree
retains its IDs, relationships, statuses and criteria; decisions/verification
are recorded on the selected root. Native Linux/WSL/Windows execution remains
pending, distinct from fixture evidence.

## Script approval and independent pip upgrades (2026-11-10)

Implemented and verified. Ordinary pip upgrades run one selected package at a
time, preserving ownership/skips, interpreter, flags and package recipes. A failed
package stops its own recipe, records its identity and exit status, and permits
remaining packages/managers to run. Manager-level before/after hooks remain
boundaries (after runs only on full success); manager replacement recipes stay
atomic. Interruptions stop execution. Compact partial results include verified
updates for successful targets and a Failed field; failures retain nonzero status.

Successful compact global npm installs/upgrades with native blocked-script notices
offer a separate default-no approval per exact package/version. Verify installed
metadata before review and again before a targeted native rebuild with a one-run
allow-scripts flag. Never infer approval from --yes, persist a policy, approve all
scripts, run scripts without a terminal, or automatically retry a failed install.
Project/custom-scope commands retain native review instructions. Raw/redirected
output and dry-run remain noninteractive. Sanitize/bound detected identities and
keep native errors visible. Do not run real host upgrades or scripts for testing.

Owner: dots-pkgs-maintenance with shared presentation. Configuration: **no
configuration integration change needed**; approval is per invocation, npm owns
persisted policy, and existing styles/progress apply. Menu: **no menu change
needed**; existing install/upgrade actions reach the shared controller. Both shell
entry points retain their shared implementation. Native Windows retains its
WinGet-only manager boundary; native Linux/WSL execution remains a named pending
check. Verify success/failure/decline/EOF/no-TTY,
metadata drift, script/operand safety, recipe boundaries, raw/dry-run, narrow
terminals, continued pip updates and truthful partial summaries with owned fakes.
Update canonical docs/help/manual and generated wiki; append Todo verification
without reopening the completed original goal tree.

Verification: all 209 package-core tests and 15 entry-point/integration tests pass
in the final full runs; 5 file-platform safety tests pass. The initial timeout
test hit a /proc disappearance race, then its 35-test regression suite and final
full run passed. Private Termux terminals verify yes/no/EOF/Ctrl-C, no --yes
bypass, terminal restoration and narrow fallback prompts. An isolated native npm
fixture proves name-specific one-run permission plus an exact rebuild operand
runs only the approved package's harmless marker script, leaves another blocked
and does not persist config. Native installed metadata can omit resolved URLs;
version-pinned allow rules then silently skip scripts, so completion additionally
requires npm's native successful script event. Fake pip processes and all three
entry points verify continued targets and truthful partial results. Metadata
generation, 245 command routes, links, skill validation, shell syntax and whitespace
checks pass. Canonical docs/manual/help and the local generated wiki are current.
No host packages or install scripts were changed/run. Native Linux/WSL and Windows
terminal execution remain unverified; Windows retains its WinGet-only boundary.

## Upgrade names, deprecations and skipped styling (2026-11-01)

Implemented and verified. Compact up/upgrade adds one wrapping Updated field
per successful manager transaction. Compare local installed versions before and
after, within separate 15-second query budgets, to omit unchanged targets.
Named plans report changed selected identities; system-wide plans include changed
installed system packages. Exclude skipped targets and newly added dependencies.
Inventory failure reports Updated unavailable without blocking execution or
altering native status; no changes reports Updated none. Failed/cancelled/empty
plans do not claim updates. Raw/redirected/dry-run paths do not add these queries.
Keep install/removal summaries and all transaction argv/approval rules intact.

Hide only native npm deprecation warning lines in compact output, including
their diagnostic counters and fallback tails. Preserve raw/ordinary redirects,
other warnings/errors and partial prompts. Style the full ` · N skipped` suffix
separately through the existing ui.muted foreground role; success/failure status
retains its own role, with plain output unchanged.

Owner: `dots-pkgs-maintenance` plus CLI presentation. Configuration: **update**
the skip suffix consumer to use existing `colors.ui.muted`/CLI override resolution;
no new setting or store. Menu: **no menu change needed**; existing upgrade actions
use the same runner. Dependencies: completed compact output/summary work below.
Verify installed-version changes/no-ops, policies/scopes, unavailable inventories,
native status, warning filtering, independent muted foreground at narrow widths,
raw/dry-run purity and both frontend paths with owned fixtures. Synchronize docs,
manual/help and wiki, then append Todo CLI verification without reopening goals.

Verification: all 195 package-core tests, 14 Dots package integration tests and
5 file-platform safety tests pass. Owned fake managers verify actual version
changes, unchanged/unavailable results, selected/system-wide scopes, skipped
packages, native failures and unchanged raw/redirect/dry-run behavior. Native
Termux PTYs cover 40/80/120 columns, plain/color, package names, cancellation and
terminal restoration. Renderer fixtures verify the muted theme foreground and
CLI override independently from success/failure colors, including NO_COLOR.
Standalone, Bash Dots and shared-controller results agree. Command metadata,
generated adapters, documentation links, skill validation, shell syntax and
whitespace checks pass. The generated local wiki is healthy. No host package
transactions were run. Native Windows PowerShell and Linux/WSL transactions
remain unverified; WinGet behavior is covered with fixtures. The existing ten
Todo goals remain complete, with follow-up evidence appended through Todo CLI.

## Package summaries and compact removal (2026-11-01)

Implemented and verified. The user requests a small package summary after
install and the same compact view for uninstall/remove. Add one wrapping
Installed/Removed field containing the selected package identities after the
whole transaction succeeds. Do not infer versions, dependencies or a count of
new changes, query inventory for presentation, or claim success for failed,
cancelled or empty plans. Keep upgrade output unchanged. This extends the compact
install work below; the earlier removal-view exclusion is superseded.

Removal retains installed-only preflight, manager/scope/target review before the
existing confirmation, native prompts and explicit --yes handling. Direct,
un/remove aliases and accepted picker routes share the view. Keep raw bytes,
ordinary redirects, complete dry-run plans, native argv/status and terminal
restoration. Cleanup and manifest/setup restoration retain their own review.

Owner: `dots-pkgs-maintenance`. Configuration: **no configuration integration
change needed**, using the shared field renderer, output and progress controls.
Menu: **no menu change needed**, existing install/remove actions reach the shared
controller. Verify successful/multiple targets, skip/failure/partial-command
failure, confirmation/cancellation, native removal stages, WinGet fixtures and
40/80/120-column plain/color terminals. Update canonical docs/help/manual and wiki;
append Todo CLI notes without reopening the existing completed tree. Dependencies:
the completed compact renderer and existing removal authorization path.

Verification: 32 focused output tests, all 187 package-core tests, 13 Dots package
integration tests and 5 file-platform safety tests pass. Private PTYs cover
install/upgrade/removal at 40/80/120 columns with plain/color, failures,
interruption and terminal restoration. Summary fields preserve full long names
without extra inventory queries; confirmation/cancellation and partial-command
failures retain truthful outcomes. WinGet scope/ID and removal stages pass in
fixtures. Command metadata (244 routes), generated adapters, documentation links,
skill validation, shell syntax and whitespace checks pass. The local wiki is
healthy; no host packages were installed or removed. Native Windows PowerShell
and Linux/WSL package transactions remain unverified.

## Compact install output (2026-11-01)

Implemented and verified. Extend the existing compact upgrade renderer to
install/in, standalone/Dots entry points and accepted picker selections. Show
transient manager/stage/package activity, followed by one result per manager;
do not retain a row per package. Hide command dumps and routine dependency logs.
Retain bounded errors/warnings, skip counts and native exit status, with recovery
advice appropriate to install. Preserve prompts, cancellation, terminal state,
no-extra-yes authorization, full raw/ordinary redirected output and exact dry-run
previews. Refresh, removal, manifest restore and setup keep their current views.

Owner: `dots-pkgs-maintenance` with shared presentation. Configuration: **no
configuration integration change needed**; reuse output mode, semantic styles,
layout and progress controls. Menu: **no menu change needed**; install picker
actions already use the shared runner. Both shell surfaces share the renderer;
test the WinGet adapter with fixtures and distinguish actual native evidence.

Acceptance: direct/alias/picker installs, multiple packages, empty/skipped plans,
custom recipes, bounded diagnostics, prompts, failure/cancellation, native
npm/pip/Go activity, system package events, 40/80/120-column plain/color PTYs,
raw-byte and dry-run preservation. Tests must use isolated roots/fake managers.
Synchronize canonical docs, skills and local wiki. Record decisions/verification
through Todo CLI notes on `3b0fe81b73a641ddbce5f8cd96068860`, rereading JSON before
each write. Preserve the existing ten-goal completed tree without reopening or
creating goals. Dependency: existing compact upgrade renderer and stream runner.

Verification: all 178 package-core and 12 package-integration tests pass, including
identical compact results through standalone, Bash Dots and shared controller
entry points. Five file-platform checks pass. Bundled-app (18) and presentation
(10) suites pass with one native PowerShell skip each. Private terminal cases
cover installs/upgrades at 40/80/120 columns, color/plain/NO_COLOR, real child
failures, interruption and terminal restoration. Metadata generation, all 244
command definitions, relative documentation links, skill validation, shell syntax
and whitespace checks pass. The local wiki is healthy after transaction
`be9fd3875bce45efa4e651aaceb811f2`. No host package transactions ran; native
Windows PowerShell and Linux/WSL package-install acceptance remain unverified.

## Native Go updates and package progress (2026-10-31)

The user now requests native `go install PACKAGE@latest` as the default,
superseding the earlier helper/force preference. Compare installed build versions
with native latest-module queries and install only newer eligible tools. Share
query/version comparison with `upls`; deduplicate module lookups, preserve major
paths, and never downgrade newer/prerelease builds. Queries remain bounded and
outside the working project with toolchain downloads disabled. A failed query
must fail preparation rather than become an empty success or guessed update.

Keep source/replaced/renamed/ambiguous exclusions, skip overrides and literal build
flags. Explicit replacement recipes keep their own semantics and bypass the
default version gate. Show each native install's binary name before it produces
output, retain that target through download/build chatter and show elapsed silence
after 15 seconds. Preserve raw/dry-run commands and actual failure/cancel status.
Do not start or stop live upgrades or mutate the installed npm dependency tree.

Owner: `dots-pkgs-maintenance` with shared presentation. Configuration: **no
configuration integration change needed**; existing policies already support
explicit helper/custom replacements and native flags. Menu: **no menu change
needed**; existing upgrade/list actions use the shared core. Both shell surfaces
share this behavior; Windows/WinGet and native Linux/WSL/PowerShell acceptance
remain separate. Verify current/newer/older/prerelease versions, shared modules,
query failures, policies, helper non-use, per-package progress, raw/JSON and
40/80/120-column output in owned fixtures. Refresh canonical docs/wiki and append
verification to the completed Todo goal without reopening it.

Implemented and verified: all 167 package-core cases pass, including the new
Go version/policy cases, no-TTY native-install fixture with a sentinel helper,
dry-run purity and per-tool progress through quiet builds. Private terminal
checks cover Go/npm at 40/80/120 columns, plain/color, failures, interruption and
terminal restoration. Package metadata, shell syntax, relative documentation
links and whitespace checks pass. The aggregate command check currently rejects
option metadata in `bin/dots-files-install`, part of concurrent installer work
outside this follow-up. No host Go tools were installed or upgraded;
native Go build/toolchain acceptance remains separate from the owned fixtures.

Warning investigation: the two named deprecated modules are installed under
`live-server`. Maintainer notices describe retirement, not an upgrade failure or
a specific vulnerability finding. The corresponding native npm log also reports
blocked install scripts for five packages; those approvals were left untouched.

## Visible npm activity (2026-10-31)

The user left the apparent npm hang running. Read-only inspection found the
native npm process consuming CPU, completing registry downloads and entering
postinstall scripts. Preserve that running transaction. Its loaded controller
cannot acquire new presentation behavior mid-run.

For subsequent compact upgrades, request npm's native info-level events through
the child environment, retaining explicit environment/CLI logging overrides and
exact recipe arguments. Show safe package identities from metadata/cache/tarball
events and lifecycle script stages, with a quiet-time counter after 15 seconds
without output. Describe completed fetches as fetched, not invented transfer
percentages; progress labels omit URLs, credentials, query strings and script commands.
Keep raw/ordinary redirected environments unchanged, custom non-npm commands
untouched, and prompts, diagnostics, cancellation and native status intact.

Owner: `dots-pkgs-maintenance` and shared CLI presentation. Configuration: **no
configuration integration change needed**; existing output modes and native
logging flags/environment suffice. Menu: **no menu change needed**; existing
upgrade actions use this shared runner. Verify fake-stream and owned native npm
fixtures, overrides, silence, failures and narrow terminals; update canonical
docs/wiki and append a note without reopening the completed Todo tree. Native
Windows/WinGet and concurrent installer work are outside this follow-up.

Implemented and verified: the original global npm batch and the subsequent exact
Codex replacement both logged exit 0, and the existing run advanced to Go without
intervention. Native npm warned about blocked lifecycle scripts; no script
approvals were changed. Thirteen compact-output cases (including npm activity in
real 40/80/120-column PTYs), the native npm loopback/prefix fixture and all 39
workflow cases passed. The native fixture confirms info fetch events and explicit
CLI silence precedence. Metadata, documentation links and whitespace checks pass.
Docs and the local wiki were refreshed; native Linux/WSL/PowerShell acceptance
remains separate. No live package transaction was started or stopped by the agent.

## npm platform failure and visible pip activity (2026-10-31)

The recorded npm failure occurs in the ordinary global update batch before the
Codex recipe: npm checks an unrelated, intentionally installed Linux ARM64 alias
against Android. Use targeted native global installs for selected npm upgrades,
preserving skip lists and the exact Codex replacement. Keep project npm update
semantics. Verify against real npm in an owned prefix with a loopback registry
and an unrelated unsupported-platform fixture, without global force overrides.

Compact pip progress must show its current package, actual native download bytes,
metadata/build/install stages and elapsed silence. Request raw pip progress and
unbuffered Python output only for native pip commands in compact upgrades; preserve
explicit progress overrides, full raw/redirected streams and native exit status.
Recognize partial build-stage lines without treating ordinary fragments as prompts.
Do not call a slow task hung, invent percentages or terminate ongoing builds.

Owner: `dots-pkgs-maintenance` with shared CLI presentation. Configuration: **no
configuration integration change needed**; existing output mode, native pip options
and recipes remain authoritative. Menu: **no menu change needed**; existing upgrade
actions use the shared controller. Concurrent native Windows/WinGet changes are
outside this follow-up; actual Linux/WSL/PowerShell acceptance is separate from
Termux and owned fixtures.
Verify native npm isolation, Codex recipe argv, pip stage/byte/silence rendering,
prompt/cancel/status and raw-mode preservation at 40/80/120 columns, then update
canonical docs/wiki and append verification without reopening completed goals.

Implemented and verified: 161 package-core cases passed, including the real npm
loopback/prefix regression and exact Codex argv. All 11 compact-output cases also
passed after bounding malformed progress counters. Nine shared presentation cases
passed, including private popup checks at 40/80/120 columns; the unavailable
native PowerShell case skipped. No host packages were installed or upgraded.

The broader package-integration run passed seven cases and failed four outside
these npm/progress paths: two installer previews no longer expose the expected
top-level `packages` field, the missing-prerequisite setup case returned no JSON,
and the Windows boundary case still expects the refusal removed by concurrent
WinGet work. Preserve that ongoing installer/Windows work; its reconciliation and
native acceptance are not claimed complete by this follow-up. The user's original
pip job had ended before inspection, so its actual delay remains undiagnosed.

## Go helper force default (2026-10-31)

Requested follow-up: generated Go upgrade commands use `go-global-update -f`
before the selected binary names. This asks the helper to reinstall selected
tools even when their versions are current. Existing identity/source checks,
skip policies and explicit replacements still apply; direct `go install`
fallback and custom build flags retain their own behavior. Dry-run prints the
planned command without invoking the helper.

Owner: `dots-pkgs-maintenance`. Configuration: **no configuration integration
change needed**; this is the requested helper default and explicit replacement
recipes already permit customization. Menu: **no menu change needed**; existing
upgrade actions share this adapter. Both POSIX entry points use the shared core;
native Windows keeps its package-operation refusal. Verify exact helper argv,
no-TTY execution, dry-run purity and direct fallback with owned fake tools;
refresh the documentation/wiki and append a Todo note without reopening goals.

Verification: all 39 workflow cases pass, including a fake-helper CLI run without
a controlling terminal and a dry-run that does not invoke the helper. Existing
missing-helper fallback and custom build-flag checks pass. Metadata generation,
relative documentation links and whitespace checks pass. No host Go tools were
updated; native platform acceptance remains as documented above.

## Follow-up implementation (2026-10-31)

Authorized continuation: aliases `in`, `un`, `up`, `xup`, `upls`; equivalent
read-only `upgrade ls` / `upgrade --list`; reviewed manifest cleanup; personalized
Codex npm recipe; concise APT mirror diagnostics. Preserve the completed Todo
tree and append verification notes without reopening its records.

Implementation order and acceptance:

1. Normalize aliases in the shared grammar, retaining literal operands after
   `--`. List updates with native read-only queries for every supported manager,
   using the same scopes and exclusions as bulk upgrade. System indexes remain
   cached; language queries may contact configured registries. Show one manager
   summary and package/version rows, bounded failures and exact schema-1 JSON.
   Never execute recipes or upgrades while listing; a failed query is not an
   empty successful result. Refresh indexes separately with `pkgs refresh`.
2. `cleanup [FILE]` defaults to the active profile manifest. Only disabled pip
   entries with the exact source/editable reason qualify for review. Reinspect
   provenance, metadata paths and system ownership; uncertain/system-owned,
   absent, other-platform and other-scope records are excluded. Preview first,
   select with the existing FZF picker, show native uninstall argv, require a
   separate default-no terminal confirmation. Recheck manifest/config/profile
   guards and selected provenance before removal. `--dry-run`/`--json` only
   inspect; `--yes` cannot bypass this review. Keep manifest records and original
   source trees. Report actual removal failures and verify absence afterwards.
3. Through guarded Dots Config, preserve existing npm policy and configure
   `@openai/codex` install/upgrade replacement with the user's exact global
   two-package command. Skip the companion alias in ordinary npm updates.
   Do not execute the recipe against host packages during development.
4. Retain partial output until a complete line or recognizable prompt, so mirror
   fragments cannot join result rows. For APT unexpected-size/mirror-sync errors,
   preserve failure status and report a short retry-after-sync hint; never bypass
   integrity checks, change repositories or silently retry transactions.

Configuration assessment: **update** existing native npm policy using its guarded
Config bridge; no new controls needed for aliases/list/cleanup. Reuse shared
presentation settings and next-invocation activation. Menu assessment: **add**
upgradable-package report and cleanup terminal action; aliases reuse canonical
actions. Family owner remains `dots-pkgs-maintenance`.

Verify parser/completion/metadata on both shell surfaces, per-manager parsers and
partial errors, no mutation from listings, fake-manager cleanup cancel/confirm,
stale/ownership guards, literal Codex argv, fragmented APT output, narrow widths,
color/plain/JSON. Use owned home/config/state/cache roots and private terminals.
Update command/package/safety/schema docs, README/manual and generated wiki.
Native Windows preserves explicit package-operation refusal; native Linux/WSL
and PowerShell 5.1/7 runtime checks remain pending, not inferred from fixtures.

Follow-up verification: 149 core cases passed in the full run; all 20 final
cleanup/update-command cases passed after the layout refinement and added
end-to-end cleanup case (150 distinct core cases). A private terminal with owned
fake pip/FZF proves Escape, default-no/declined confirmation and accepted removal
through the real CLI, preserving manifest/source metadata. All 11 package
integration cases and 17 bundled adapter cases passed; nine presentation cases
passed. The adapter/report suites each skipped one unavailable native PowerShell
case. The updated native-Windows refusal fixture also passed for every new alias,
listing spelling and cleanup. Shared reports fit 40/80/120 columns.

Generated metadata, 244 command routes, 1207 documentation links and whitespace
checks pass. Local wiki rebuilt and healthy, transaction
`a30bd6090a8649c396905b5bc38c92f8`. The user's Codex npm policy was saved with
retained recovery through Config transaction `db0e7df9d6b84a7bb03674d3fdd96761`;
a live-config dry-run displayed the exact requested command without executing it.
No host package mutations, commits or pushes. Existing manifest/weather edits
and unrelated Todo records remain untouched. The completed selected Todo tree
retains all UUIDs, parent relationships, acceptance criteria and done statuses.

Status: implemented and verified in isolated Termux fixtures (2026-10-31). Owner: `dots-pkgs-maintenance`. Native acceptance limits are recorded below.

## Agreed outcome

Both `pkgs` and `dots pkgs` share unattended user-wide upgrades, Go tool updates,
literal package policies, compact human upgrade results, full styled output for
other operations/stdin and raw mode, editable JSON
exports and optional package-first checkout setup. Explicit install commands and
accepted install-picker selections authorize installation without an extra flag.
Removal/restore approval and package-manager protections remain. Package effects have no Dots
filesystem rollback. Verification never changes host packages.

Bare upgrade selects one system database plus global npm, uv tools, pip-owned
non-venv distributions, user RubyGems and Go tools. Explicit managers/names retain
selected-scope behavior. Continue independent failures and return nonzero.
Go uses go-global-update when suitable and available, otherwise go install;
development builds remain untouched. No helper installation is automatic.

Native pkgs JSON owns upgrade manager selection, output mode and manager/package
skip/flag/before/replace/after policies. Dots Config provides guarded edits with
next-invocation activation. Recipes are argv arrays, with whole-argument package
placeholders; scripts are explicit. Direct-target skips require --ignore-skip to
override and do not promise dependency holds. Unknown native config is preserved.

Human upgrades use compact results and short diagnostics. Other formatted output
keeps full manager messages except the explicitly suppressed APT script advisory,
recognizes events and preserves unknown text. Raw forwarding retains native bytes.
JSON, manifests, completion and ordinary redirected
streams remain undecorated. The stdin formatter cannot recover producer status.

Exports default to explicit roots, label inferred/all evidence, retain observed
versions separately from optional pins and use one versioned JSON file. Restore
installs missing packages, retains unpinned installed versions, enforces pins and
never removes unlisted packages. Non-restorable source entries remain disabled.
File exports and Config writes use Store guards, backups and recovery.

Optional --packages FILE / -Packages FILE setup previews both stages, restores
declared system packages, rediscovers language managers, then revalidates and
applies configuration. Missing prerequisites do not authorize invented installs.
Incomplete package restoration prevents configuration; packages survive later
configuration failure. Ordinary setup remains unchanged.

## Work packages

Selected goal: `3b0fe81b73a641ddbce5f8cd96068860` (`pkgs-update`). Existing output
parent: `b0a96f80edbf40f7b6953e68c033d412`; export parent:
`08a1bdbbf62c4d929a4b9065d73554e8`. Existing titles/aliases/notes are retained.

| Package | UUID | Depends on |
| --- | --- | --- |
| R: rules and Config | fd66b768350144999ab78a5e50318dba | none |
| G: Go integration | cd3f9659935444df82d1a94d6ed2391d | R |
| A: unattended orchestration | 95ae5e784c1a4cf6a13fb0802cec19a2 | R, G |
| O: stream formatting | 4e29d23c30f148daad0f0a72e1b2032a | A |
| E: manifests | 5585bc2094cf425e9088f34df1e9cc18 | R, G, A, O |
| S: setup integration | f4c2343f419743bda02810c5e92712f0 | E |
| V: integration and acceptance | 30c32df65a2742f7add5182070136c35 | all above |

Configuration assessment: **add** native `apps.pkgs` bridge and validated policy
controls; reuse existing semantic styles and formatting preferences. Menu
assessment: **update** package upgrade with review/confirmation, add export,
manifest inspection, restore and configuration; no menu for stdin filtering.

## Acceptance

Use [the presentation gate](../docs/presentation.md) at 40/80/120 columns with
plain/color/icon/NO_COLOR modes and exact data. Test literal/Unicode operands,
no-TTY upgrades, deduplicated scopes, ownership, recipes, Go fallback, streaming
fragments, cancellation, partial failures, manifest round-trips/pins, stale
guards, export rollback and unchanged restore. Test every setup adapter and
source-update forwarding with owned roots and fake managers.

Run plugin and bundled core/report checks, Config/menu checks, file-platform then
installation checks, generator/metadata checks, documentation links and whitespace.
Rebuild/check the available wiki preserving unrelated edits. Record native Termux
evidence separately from pending Linux/WSL and PowerShell 5.1/7 checks. Windows
supports formatting/manifest inspection; package operations still refuse without
launching WSL. Its Config file uses the native platform configuration root.

Save/progress/completion use scoped Todo CLI only, rereading before writes and
completing verified descendants before parents. No commits, pushes or live
package/config activation are included.

## Verification and limits

The implemented contract is documented in [package workflows](../docs/packages.md). All seven work packages and both existing child branches are complete; the selected goal and full saved UUID tree above retain their original relationships.

| Check | Result |
| --- | --- |
| Bundled pkgs core | 110 tests passed, including the new workflow suite |
| Package integration | 9 passed: Config CLI/popup, reviewed upgrade/export/restore, all POSIX/native-controller setup routes, source-update forwarding, repeat restore, package-before-configuration ordering, retained packages on configuration drift and Windows refusal |
| File platform | 5 passed |
| Installation | 27 of 28 passed after correcting missing renderer dependencies in two source-update fixtures; the existing WSL theme repeat-install failure remains |
| Installer adapters | 5 passed; 5 native-runtime checks skipped |
| Bundled application routing | 17 passed; 1 native-runtime check skipped |
| Application reports | 9 passed; 1 native-runtime check skipped; old fixed-ANSI expectations updated to current semantic defaults |
| Config values / profile configuration / Config popup | 12 / 10 / 15 passed |
| Launcher | All 21 cases passed across the broad run and corrected package-action contract rerun |
| Static and documentation checks | 238 command routes validated; generator, Bash syntax, skill validation, relative links, whitespace and rebuilt wiki checks passed |

The package tests include no-TTY approval boundaries, independent failures, Arch database deduplication/full-upgrade exclusions, pip ownership, Go helper/direct fallback and development-build refusal, literal recipes, raw/CRLF/partial output, real child interruption cleanup, 40/80/120-column presentation, pins, disabled source/duplicate entries, export undo/failure recovery and stale guards. All package execution uses fake managers and owned home/config/state/cache roots. No host packages were installed, upgraded or removed.

The broad installation failure is `test_fresh_checkout_wsl_setup_connectors_check_and_restore`: repeat setup republishes `theme:catppuccin-mocha`, `theme:selection` and `theme:active`. It predates this goal and remains outside package scope. Package restoration itself has a passing repeated-setup no-op check; this plan does not claim the full installation suite is green.

An eight-sample interleaved help benchmark during validation measured median 439.2 ms at HEAD and 471.7 ms with the expanded grammar. This noisy Termux sample adds about 33 ms; direct dispatch still introduces no catalog scans, package probes or new caches. Native Linux/WSL real-manager privilege/output acceptance and native Windows PowerShell 5.1/7 format/manifest/Config/setup-refusal acceptance remain pending. Portable fixtures and private terminal tests do not establish those native results.

## Follow-up: export, help and refresh

The user's follow-up explicitly requests refresh without `--yes`, suppression of
APT's unstable-CLI advisory, corrected help/operation formatting and a responsive
export. Completed goals remain complete; follow-up verification is appended to
their existing Todo records without replacing their IDs or acceptance criteria.

Python export previously queried APT ownership for every distribution before
filtering dependencies. On this Termux host export took 55.35 seconds, exhausted
the 45-second Python budget and disabled packages with unknown ownership.
Filter roots first, then query exact metadata paths in batches of up to 128.
Unknown/failed ownership remains disabled. Delayed per-manager progress goes to
terminal stderr, including with stdout redirected; JSON remains clean and query
deadlines remain bounded. The first read-only rerun completed in 18.44 seconds
across six managers without time-budget errors. These are local observations
under variable load, not a performance guarantee.
The final terminal run with stdout redirected completed in 16.16 seconds,
showed the active manager on stderr and produced valid JSON for all six managers
with no notices.

Refresh itself authorizes native supported noninteractive flags, like upgrade.
At that stage, install/removal/restore approvals and the Arch refresh refusal remained. The
formatter suppresses only the exact APT script advisory, including split chunks;
other warnings, exit statuses and explicit raw bytes are preserved. Help and
operation previews use shared semantic headings, labels and width-aware command
rows. Help aliases share grammar-derived content without manager probes;
ordinary redirected help retains argparse text.

Configuration assessment: **no configuration integration change needed**; reuse
native output/color and Dots semantic formatting/progress settings. Menu
assessment: **leave unchanged**; the existing refresh action explicitly invokes
metadata refresh, while upgrade/restore retain their separate review actions.
Both entry points share the core. Native Windows shares formatted help and the
stdin formatter; refresh/export retain status 3 and never invoke WSL.

Follow-up acceptance: batched exact ownership and conservative failures, root
filtering before ownership, delayed stderr progress and timeout cleanup,
prompt-free refresh through a fake Termux manager, retained non-boilerplate
warnings/raw bytes, manager-free help aliases and 40/80/120-column layouts.
Core validation: 116 tests passed; the final focused workflow rerun passed all
31 tests. Package integration passed 9 tests, shared reports passed 9 with one
native skip, and bundled entry points passed 17 with one native skip. Metadata
generation, all 238 external command routes, relative links and whitespace pass.
The wiki was rebuilt (transaction `62d2ccbb11b24f5e8adb6d92e91e8c57`) and checked
healthy. No host package transaction was used. Native Linux/WSL refresh and native
PowerShell help/formatter acceptance remain pending.

## Follow-up: profile manifests and publication

Status: implemented and verified in isolated Termux fixtures. Escape from a delegated filename prompt must
return to the same launcher frame/query without a traceback or package action.
All package filename prompts default to `packages.json` beside the active leaf
profile's `profile.json`, independent of cwd. A missing profile is an explicit
error; direct export can still use an explicit output path.

Agreed update policy: preserve pins, enabled flags, reasons, selection evidence,
groups and packages absent from the current inventory. Refresh matching observed
versions and append newly installed packages/groups. `pkgs export --update`
updates the profile manifest by default; `--output FILE` selects another file.
Ordinary bare export remains JSON on stdout. Update dry-run prints the proposed
JSON without writes. Updates use guarded Store writes, backups and existing
replacement approval. Partial inventories cannot replace a manifest.

`dots git publish --update-packages` is opt-in and applies only to the selected
root repository's current profile manifest. Both frontends use the shared Python
publisher for this option. It exports/merges during the read-only publication
preview, then writes and stages that snapshot immediately before the root commit.
The option explicitly includes this one file alongside the normal staged/all
selection; it does not stage unrelated files. Refuse ignored/unmerged/partially
staged manifests, paths outside the selected worktree, scoped-child/wiki-only
usage, and native Windows package inventory. Inventory failure stops before
publication; drift is checked again before writes. Existing ownership, explicit
refspec, hooks, signing, child-first ordering and incremental failure semantics
remain. Dry-run creates no manifest, index changes, locks, commits or network work.

Configuration assessment: **no configuration integration change needed**. The
profile resolver owns the location; refresh before publish is an explicit flag,
not a new implicit hook. Existing colors, layout and progress controls apply.
Menu assessment: **update** package defaults and cancellation; **add** an update
manifest action with preview/Run. Keep the publish automation flag on the CLI;
ordinary Git menu publication retains its existing scope. Owners are
`dots-pkgs-maintenance`, `dots-menu-authoring` and `dots-git-maintenance`.

Acceptance uses owned homes/state/profiles, fake managers and local bare remotes:
Escape and Ctrl-C return cleanly; profile defaults ignore cwd and handle leaf
profiles; merge preserves edits and disabled/missing entries; repeat updates are
no-ops; stale/partial exports refuse safely; publish preview/cancel are pure;
publication includes exactly the manifest plus the authorized selection; native
Windows refuses without WSL. Verify metadata/completion on both frontends,
focused menu/core/Git suites, docs and wiki. No live commit/push or package changes
are authorized by this implementation request.

Verification: 119 package core tests, 10 package integration cases, 21 launcher
cases and five new publication cases pass. The publication cases cover both
Bash and the shared native controller, forced-color JSON, preserved manual
decisions, unrelated unstaged files, no-op updates, ignored/partially staged
manifests, cancellation, drift, inventory failure and Windows refusal. Sixteen
existing Git publication regressions pass (eight per frontend). All 11 wiki
publication cases pass across full/focused runs, including the new manifest,
source and wiki ordering case. The Bash wiki fixture now explicitly supplies its
owned Git configuration instead of reading the live checkout's owner rules.
Both completion frontends, 238 command routes, generator checks, Bash syntax,
relative links and whitespace pass. The wiki was rebuilt in transaction
`5cb1ece550c848039ff9fcb96cc6f9d3` and checks healthy. Real native Windows
PowerShell 5.1/7 and Linux/WSL terminal acceptance remain pending. All Git
commits/pushes used temporary local test repositories; the working checkout and
its remotes were not published, and no host packages were changed.

## Install without an extra flag (2026-10-31)

The user explicitly extends unattended execution to install after encountering
the no-controlling-terminal error for `pkgs install bun`. Direct installation
and accepting an install-picker selection authorize execution, including without
a controlling terminal. The common workflow supplies supported native approval
flags, keeps the visible command preview and preserves dry-run, picker
cancellation, skips, literal operands and manager failure statuses. Removal,
restore and manifest replacement retain their own approval boundaries.

Owner: `dots-pkgs-maintenance`. Configuration assessment: **no configuration
integration change needed**; this is the requested command default, and existing
output/policy controls still apply. Menu assessment: **no menu change needed**;
the existing install action reaches the same picker and shared execution path.
Standalone and Dots-prefixed commands share the implementation. Native Windows
keeps its package-operation refusal; no app destinations change.

Acceptance: use isolated fake managers to check named and picker installs without
`--yes` or a controlling terminal, Termux native `-y`/`--noconfirm`, dry-run and
cancel purity, retained removal/restore approval and propagated failures. Run the
package core and relevant entry-point checks, regenerate metadata, verify docs
and rebuild/check the available wiki. Retain the presentation gate's existing
40/80/120-column coverage. Linux/WSL and native PowerShell evidence remains
pending. Record progress through Todo notes without reopening completed goals.

Verification: all 122 package core tests and 10 package integration tests pass.
Bundled entry-point, completion and native-boundary checks pass (17 passed,
one native PowerShell runtime check skipped). The core includes the 37-case
workflow suite and existing real-FZF PTY checks. Generated metadata, all 238
command routes, Bash syntax for 18 package adapters, skill validation, 1205
relative documentation links and whitespace checks pass. The active `pkgs`
entry point resolves to this checkout. Tests used fake managers and owned roots;
no host packages, active shell state or publication targets were changed.

## Concise upgrade output (2026-10-31)

The user requests a simple default after seeing full command arrays, repeated
APT/dpkg progress, pip requirements, uv no-op messages and per-package skips.
For actual upgrades in human terminals/menu readers, or explicit styled mode,
show one heading, shared transient progress and one result per manager. Count
skips; retain short actionable failure/warning details and accurate exit status.
Do not infer upgrade counts or success from log text. Preserve partial prompts,
continue independent managers and restore child terminal settings on exit.
Default redirected output, `--raw`, full dry-run plans, JSON and other commands
retain their contracts. The standalone stdin formatter remains a full formatter.
This supersedes the earlier full-log default for human upgrade runs only.

Owner: `dots-pkgs-maintenance`, with `dots-cli-presentation`. Configuration:
**no configuration integration change needed**; reuse output auto/styled/raw,
shared semantic roles, layout, color/icon and progress controls. Menu: **no menu
change needed**; the existing upgrade preview/Run flow retains its full preview.
No manager selection, npm package policy, package flags or Windows destinations
change. Native Windows retains its package-operation refusal.

Acceptance uses fake managers and owned roots: long APT/pip/uv noise reduces to
bounded results; npm E404 and unknown failures remain actionable; a failure cannot
become success and later managers still run; skips are counted; prompts and
interruptions remain usable; raw/redirected bytes and dry-run commands remain.
Exercise 40/80/120-column PTYs and color/NO_COLOR/progress controls. Run focused
core and integration/report checks, synchronize docs and the local wiki, and
append Todo verification without reopening completed goals. Native Linux/WSL
and PowerShell acceptance remains pending; never run a host upgrade for tests.

Verification: 127 package core cases passed, followed by nine final focused cases
including a new empty-plan/launch-failure case (128 distinct core cases overall).
All 10 package integration checks and nine presentation checks passed; one native
PowerShell presentation check was skipped. Private PTYs at 40/80/120 columns
cover enabled/disabled color, progress, native newline changes, failure and
Ctrl-C restoration. Reviewed rendered compact results at all three widths.
Long fake APT/pip/uv logs reduce to four manager rows; npm E404 stays visible and
pip still runs afterward. Raw output, full previews, unknown failures, warnings
and partial prompts remain covered. Metadata, 238 command routes, skill validation,
1205 documentation links and whitespace checks pass. No host packages changed.

## Manifest update without an extra flag (2026-10-31)

The reported `export --update` invocation must authorize its own merge/write
without an additional `--yes` or controlling terminal. Apply approval only at
this explicit CLI action. Preserve the shared guarded writer, retained backups,
manual pins/disabled/absent entries, profile defaults, complete-inventory
requirement, stale-input refusal, no-op updates and dry-run purity. Ordinary
snapshot replacement, restore and Git publication retain their approval rules.

Owner: `dots-pkgs-maintenance`. Configuration: **no configuration integration
change needed**; the explicit update action supplies authorization. Menu:
**no menu change needed**; its existing preview/Run gate and cancellation remain.
Both standalone and Dots routes share the implementation; native Windows keeps
the existing package-operation refusal. Verify no-TTY updates for explicit and
profile-default paths, retained undo, stale/partial failures and ordinary export
replacement refusal with fake inventory and owned files. Refresh metadata,
documentation and the available wiki; record verified progress through Todo notes.

Verification: all 38 workflow and 10 package integration cases passed. Explicit
file updates run without a controlling terminal or `--yes`, preserve edits and
retain undo; unchanged updates keep their mtime. Profile-default updates of an
existing manifest receive automatic approval without mutating the parsed args.
Stale/partial snapshots and ordinary replacement approval remain covered.
Generated metadata, 238 command routes, skill validation, documentation links
and whitespace checks pass. No live manifest or host packages were changed.
