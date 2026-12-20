---
name: dots-pkgs-maintenance
description: Maintain the bundled pkgs command family, manager adapters, package selection and completion. Use for dots pkgs or shared standalone implementation, not as permission to install or remove host packages.
---

# Dots Packages Maintenance

Check standalone Zsh as well as Dots-prefixed completion. Its private
`--display-types` projection supplies command/option/value roles without changing
ordinary two-field records. Preserve native group tags and literal package names;
run `plugins/pkgs/tests/test_completion_types.py` when changing grammar/providers.
Use existing shared completion preferences; no backend query is needed for types.

Preserve grammar aliases `in`, `un`, `up`, `xup`, `upls` across standalone/Dots
entry points. `upgrade ls` / `upgrade --list` query native candidates without
transactions or recipes, using cached system indexes and bounded language
queries; failures cannot become empty success. Cleanup is an explicit manifest
review: current pip/source and negative system ownership evidence, FZF selection,
separate confirmation, then guard/provenance rechecks and native uninstall.
`--yes` cannot bypass cleanup review; dry-run/JSON only inspect. Keep source trees
and disabled manifest records. Test with fake managers and private terminals.

Default Go upgrades compare installed build versions with native latest-module
queries, then use `go install PACKAGE@latest` only for newer eligible tools.
Do not automatically select `go-global-update` or reinstall current/newer builds.
Preserve source/skip guards, literal build flags and explicit replacement recipes;
name the current tool in compact progress before native output arrives.

Automatic unnamed global npm upgrades query eligible ordinary names with native
outdated metadata and avoid reinstalling current versions. Query failures stay
failures. Named/project operations and custom upgrade recipes retain their own
semantics. Finalize confirmed script receipts after the whole successful review
batch, rechecking metadata and capturing final nested dependency build outputs.

Automatic Termux pip and uv-tool upgrades default to compatible wheels (`--only-binary=:all:` and `--no-build`); named targets, native build/binary controls and replacement recipes retain their behavior. Preserve uv receipt settings and local wheel sources; unavailable compatible resolutions stay failures. Verify uv with owned local wheel/source fixtures and no network or host tool mutations.

For an enabled automatic RubyGems self-update, consult the Ruby runtime selected by `gem`. Record a skip for `RubyGems` only when that runtime declares self-updates disabled. An inconclusive probe leaves the native step and its exit status authoritative, even with empty inventory. Named upgrades, manager replacements, upgrade listings and `upgrade.gem_system=false` bypass the probe.

In compact output, filter Bundler's private-file warnings only for a successful
built-in Termux RubyGems self-update. Keep bounded failure context and native
raw output. Protect sudo's controlling-terminal prompt from progress redraws.
Test detached sudo and helper-owned repeated prompts with private PTYs.

Ordinary pip upgrades isolate each selected package recipe, continuing other
targets after failure while retaining nonzero status and explicit Failed names.
Manager hooks and replacement recipes remain boundaries; interruptions stop.
Partial summaries only name successful targets with verified version changes.
Compact global npm script approval is separate and default-no, never implied by
--yes. Bound/validate native blocked-script identities, verify installed metadata
before/after review, and use one-run name-specific permission with an exact
rebuild version. Require native script completion evidence before claiming it
ran. Never persist policy, approve all scripts or prompt without a terminal;
project/custom-scope and raw paths retain native instructions. Verified runs may save non-authorizing receipts for exact installed trees; file/version drift, reinstalls, missing outputs and absent receipts require review again. Never infer prior script success from package presence.

Read the plugin's [agent contract](../../../plugins/pkgs/AGENTS.md), [application guide](../../../plugins/pkgs/README.md) and [Dots integration](../../../docs/bundled-applications.md). `plugins/pkgs/pkgs_lib/cli.py` and `grammar.py` own commands; backends/detect own manager selection and arguments, catalog owns package data, and completion/fzf/reports own their distinct interfaces. Standalone `pkgs` and `dots pkgs` use the same core. Termux's `pkg` is a backend frontend, not a new alias.

Keep package identity separate from display labels and pass literal subprocess argument arrays. Preserve selected-manager scope, installed-only uninstall candidates and exact dry-run semantics. Explicit install commands and accepted install-picker selections authorize installation without an extra flag; bare upgrade authorizes unattended user-wide work; refresh authorizes repository metadata updates. Supply supported native confirmation flags automatically. Remove/restore still require approval. Explicit export --update authorizes the guarded merge/write without another flag, preserves manual decisions and backups, and defaults to the active profile root. Ordinary snapshot replacement retains approval; explicit Git publication can include it with --update-packages. Read [package workflows](../../../docs/packages.md) for scope, ownership, recipes, Go metadata and manifest contracts. Policies/scopes/workflows own plans; streams owns output/status; manifests and package_setup own restoration. Termux never receives sudo. Package effects have no Dots filesystem rollback. Tests use mocked managers and owned cache/config roots; never modify host packages to verify a change.

Help/static Dots completion and manifest inspection must not run managers or searches. Standalone package candidates retain their local behavior; previews may fetch metadata, and opening a URL requires its explicit picker action. Preserve human output, JSON, raw bytes, ordinary redirects, inherited FZF preferences and NO_COLOR. Actual human installs, removals and upgrades show compact progress/results with bounded diagnostics and skip counts; raw/redirected output and dry-run retain full detail. Successful install/removal summaries name selected targets in one wrapping field, without extra inventory queries; failed, cancelled and empty plans omit them. Compact removal must show manager, scope and names before the existing confirmation, preserving installed-only guards and native prompts. Compact upgrades compare bounded local before/after installed versions for an Updated field; never list all attempted packages as updated, and keep inventory failure separate from native status. Raw/redirected/dry-run modes add no snapshots. Suppress npm deprecations and only the exact reported force/allow-scripts notices in compact diagnostics, including counters/tails. Collect pip-upgrade diagnostics per command and prioritize native failed statuses; collapse known resolver conflict blocks once without repairing dependencies. Package views consume colors.pkgs. Manager names default to bold theme accent and package names to bold theme bright_magenta. Keep FZF package rows name-first and join only present fields with muted middle dots. Style descriptions with colors.pkgs.picker.description, defaulting to theme light_foreground. Install and its fuzzy package completion start with installed candidates hidden. FZF Alt-I and the native show/hide action reveal them, including when every candidate is installed. Explicit --installed starts with its installed-only inventory visible. Uninstall aliases omit the installed marker and retain cached external evidence. Keep versions and repositories in previews and preserve hidden selection IDs. Resolve color once and use inert shared progress spans; keep the inactivity timer/stage/target without a quiet label. Render the skipped suffix separately with the ui.muted foreground role, preserving status colors and style overrides. Other formatted operations and stdin retain full messages. The formatter never infers process status. Restore child terminal settings and preserve prompts/interruption. Native Windows uses the WinGet community backend with a structured PowerShell bridge, exact IDs, user scope by default and explicit machine scope. Preserve disabled reasons for ambiguous/unmatched installed entries; never parse localized tables. Native pickers use shared selectors without Bash. Source agreements, providers, repository trust, elevation and reboot must not be implied. WinGet completion is cache-only; never query remote sources during completion. Setup alone can offer the pinned current-user module prerequisite through its explicit preparation approval.

Keep akg an optional Termux APT frontend. Check `termux_apt.py` for transaction scope and `akg_index.py` for offline metadata shared with direct akg completion. Preserve AKGUR source identity and `AKG_NO_AKGUR`. Native akg upgrade ignores targets and can refresh indexes even during dry-run. Keep scoped upgrades and removal on pkg. Use the [isolated acceptance fixtures](../../../docs/testing.md#package-workflow-acceptance).

Use `colors.pkgs.muted` for FZF shortcuts, including the preview footer. Keep the sharp preview border scoped to package pickers and use the theme's `lighter_background` when available. Install and fuzzy install completion open the preview even if the shell hides it. Apply explicit package layouts last and preserve Ctrl-X. Test with inherited hidden previews and a one-sided border.

Keep [package name priority](../../../docs/packages.md#package-picker-rows) scoped to the full package picker. Test both typed and initial queries against a competing description in real FZF. Preserve description searches, original IDs, selections across edits and the fallback for older FZF.

Keep the PKGS artwork in the shared package renderer. Show it once above help, upgrades, upgrade dry runs and upgrade listings on terminals and in Dots menu captures at least 30 columns wide. Use theme `cyan` or plain text when color is disabled. Keep raw, JSON and redirected output free of artwork. Verify live progress and final scrollback with fixture managers.

Use [command maintenance](../dots-command-maintenance/SKILL.md) for config/menu review and [dots-config](../dots-config/SKILL.md) when exposing Dots settings. Retain native application config ownership. [Plugin maintenance](../dots-plugin-maintenance/SKILL.md) owns command/completion/manual installation and migration; application completion management must respect installed Dots links and receipts.

Run affected plugin-local tests plus `tools/test_pkgs_integration.py`, `tools/test_bundled_apps.py`, `tools/test_bundled_app_cores.py` and `tools/test_plugin_reports.py` where relevant. Check grammar-generated adapters with `python3 -B tools/generate_bundled_apps.py --check`. Verify literal operands, backend flags/scope, confirmation/cancellation, partial errors, exact data and manager-free discovery. Synchronize docs through [documentation maintenance](../dots-documentation-maintenance/SKILL.md); imported standalone release records are historical, not current Dots platform evidence.
