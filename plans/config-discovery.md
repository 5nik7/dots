# Config discovery and tmux controls

Status: implemented and locally verified on Termux. Native acceptance limits are recorded below. Selected Todo: `525f71ab35194ed6ab6034db071d0007`.

Primary owner: dots-config. Configuration assessment: update existing controls and add the requested tmux bindings. Menu assessment: update Config and its value editors; retain the root launcher. Follow the [presentation gate](../docs/presentation.md#acceptance-gate), [configuration contract](../docs/profiles.md), and [safety rules](../docs/safety.md).

## Short key migration and the Neovim catalog

The current Config interface uses one field owner for each app-first and type-first spelling. The schema-3 preference file stores application groups at the root. Schema-2 List JSON groups the whole checkout by type. Migration reads prior layouts, previews the affected files and checks effective values across inherited profiles. Split layers retain their sidecars. The Config browser and shell completions use the same short-key resolver as the two dispatchers.

The Neovim bridge exposes shipped icons and named highlight groups from an offline catalog. Native defaults are visible in Config and only explicit overrides are published. The dashboard supports independent motion and color choices. Its fallback path also works with no preferences, palette publication or local Anodize plugin. See [Neovim appearance](../docs/neovim.md#neovim-colors-icons-and-dashboard) and [Config migration](../docs/configuration.md#canonical-keys-and-completion).

The retained key migration converted the shared defaults and the Linux, Termux and Windows preference files. WSL inherited its effective settings. Comparison across the four profile chains passed and a repeat preview was empty. Split preference fixtures cover merged sign and highlight fields, conflicting declarations, preserved comments and exact undo. Bash, the shared native controller and headless Neovim on Termux exercised the public keys. Native PowerShell and desktop editor sessions remain separate acceptance checks.

The existing Config browser exposes these controls, and the shell adapters use its key and value vocabulary for completion. The existing installer already consumes the shipped shared defaults and optional Neovim checkout. The root README’s setup and first commands still apply.

Three interleaved Termux fixture runs compared the previous checkout with the enlarged catalog. Median elapsed time for tmux colors and icons fell from 4.84 to 2.03 seconds. Neovim colors and icons went from 3.99 to 4.58 seconds. Full JSON went from 16.5 to 165.4 KB and from 2.12 to 3.09 seconds. Profile and shared-default scope checks compared every registered app against the full catalog. Large browser previews use private pages with the existing per-file size limit.

The historical sections below describe earlier layouts and their compatibility contracts.

## Agreed contract

Normalize existing Dots-owned keys under colors, icons, formatting.apps.FEATURE and apps.FEATURE. Feature names replace renderer-specific feature paths. Keep native adapter paths, DOTS/environment names, file IDs and quoted native keys. Old paths remain aliases; writes use canonical keys. Preserve layer-first inheritance, then shared/surface/feature specificity. One feature style applies to reports and popups. Retain unsupported existing records for inspection/removal.

Migrate this checkout's declared profiles through previewed retained transactions, preserving effective values, comments and unrelated fields. Reject contradictory aliases; deduplicate identical values. Verify undo, stale guards and repeat no-op. Migration does not select themes, reload shells or activate profiles.

Expose purpose, type/constraints, visible component, consumer, source/destination, effective value and activation. Add global day/night/sunrise/sunset and battery critical/low/normal/charging/unknown colors. Preserve symbolic palette/global references; missing native names fall back to the inherited semantic style and remain saved. Reject cycles and non-color references. Weather retains native overrides and read-only provider boundaries.

Tmux clock, tabs, battery, session, windows, git and indicators gain independent supported spans, styles, literal before/after surrounds and spacers. Preserve the current appearance. Clock icon supports fixed/day/night/unknown, initially hidden. Battery thresholds/glyphs inherit the provider unless overridden, and icon/text have independent styles. Session names select workspace/session/repository; host icons/colors have independent toggles and overrides. The optional multiple-session list is display-only, retains the active session under width limits, and starts disabled. Preserve Gitmux content ownership, attention detection/acknowledgement, singleton suppression and window mouse ranges. Network indicator integration is excluded.

Config List/Get/Set use branches, breadcrumbs, Back, remembered query/focus and full-path search. Keep guarded edits and default-Cancel review. Tab builds one dotted argument, keeping bracket segments intact; values include enums, palette/global colors and cached glyphs. Zsh integrates fzf-tab; other native adapters share candidates. Glyph selection inserts only, without clipboard, execution, downloads or saves. Completion and previews remain read-only.

## Work packages

| Package | Todo | Depends on |
| --- | --- | --- |
| A: canonical keys, metadata and migration | `88f9acf391e84dfe952dfe06eacad3b7` | none |
| B: references and shared colors | `a1a399169c964892a68c27809be21968` | A |
| C: clock, tabs and battery | `f37edb7daf7c4f81895c1a8adba75b87` | A, B |
| D: session, windows, Git and indicators | `feffae343f4540c796fdda3b4f27bfbc` | A, B |
| E: hierarchical browser/editors | `01226ec1427743e680f32ed5e2b88be3` | A, B |
| F: completion and glyph insertion | `2c41e7bde36c4d6d86f372d35e41a703` | A, B, E |
| G: acceptance and documentation | `e221281754394d079998ab873f95c913` | A–F |

## Acceptance

Use owned homes/config/state/cache, provider fixtures and private clients. Verify inheritance and aliases, conflict/stale/interrupted migration, rollback/undo/idempotence, real consumers, style resets, literal safety, defaults, missing providers/palette/glyph data, real Tab, cancellation and exact scalar/JSON/redirected output. Review 40/80/120 columns and short terminals, plain/light/dark output and client isolation. Measure completion/startup/status paths without adding warm-start scans or per-span processes.

Bash and shared native PowerShell controllers change together. Native Windows destinations remain unchanged; no implicit WSL/tmux activation. Clock/tabs/battery retain platform boundaries. Native Windows PowerShell 5.1/7 and desktop Linux/WSL terminal evidence must be recorded separately from Termux fixtures. Update canonical docs and available wiki output, metadata, relative links and whitespace checks. Do not commit or push.

## Evidence

The canonical interface, compatibility readers, branch browser/value editors, shell completion, symbolic references and generated tmux controls are implemented. The shared native renderer now resolves preferences from the selected checkout and receives the complete native palette when creating its snapshot. Native marker tests retain existing number colors, unread-alert precedence, inherited attributes and trailing resets.

The authorized six-file key migration completed in retained transaction `0cce5a1663294cfcb6e03d6349243f24`. Preflight compared effective typed and consumer values across all four declared profiles; the repeat preview contains no operations, and all profile checks pass. The existing Termux blocked-status style and unrelated aliases change remain intact. No live theme selection, profile activation or shell reload was performed.

Verified acceptance:

| Area | Local evidence |
| --- | --- |
| Configuration and migration | Styles (7), typed controls (13), live refresh (11), profile commands (10), row alignment (9), and discovery/migration (11), including conflict, stale-input, interruption, rollback, undo and repeat no-op checks. |
| Browsing and values | Config menu cases, popup controls (6), FZF (2), Fonts browser including selection-only glyphs (8), Fonts presentation (10), and Wiki presentation (7). The Config menu's stale fixture signature was corrected and its affected case passed on rerun. |
| Shell completion | Actual Bash, Zsh and Fish Tab insertion; actual Zsh fzf-tab branch, symbolic-color and named-glyph selection. Exact inserted text and no command execution are checked. Native controller tests (23) pass with two unavailable PowerShell-engine skips. |
| Tmux | Original status suite (19, including one optional battery-source skip), generated controls/layout (6), published activity transitions (3), and workspace cases, including the sustained two-client/provider test. Private clients cover 40/80/120 columns, literal safety, attribute isolation, alerts, singleton labels and reloads. |
| Publication and Gitmux | Selected native/Bash theme reference and transaction checks (4), all-palettes renderer/Gitmux adapter checks (5), file-color publication, and direct native Gitmux state/compact/width/color checks (2). |
| Weather | The 49-case suite has one unavailable native PowerShell skip. Its narrow-label expectation was updated to accept the supported stacked layout and passed its focused rerun; the shared/native color precedence check also passes. |
| Documentation and metadata | Command catalog validation (244 external commands), 1255 relative links across 161 Markdown files, shell syntax, config skill validation and both checkout whitespace checks. |

The local wiki was rebuilt in retained transaction `4b57476a8ee846e08834756725075b99`; its subsequent check reports healthy with no drift. No documentation was committed or published remotely. Fixture corrections preserve the behavioral assertions: workspace provider scripts are replaced atomically, and private tmux cleanup tolerates a bounded final-log race only in test-owned directories.

On this Termux session, six-call in-process measurements showed root-key discovery at 885 ms cold / 342 ms median warm, color candidates at 240 / 158 ms, and tmux compilation at 147 / 152 ms. Removing repeated consumer lookups and unnecessary path parsing reduced the measured warm root lookup from 1862 ms. These are local reader/compiler measurements, not full shell startup timings; the existing warm-start tests pass and no startup scan or per-span process was introduced.

Native acceptance still requires Windows PowerShell 5.1/7 and desktop Linux/WSL terminal runs. Shared-controller and Termux evidence do not establish those results. The direct Gitmux checks passed using the installed `~/go/bin/gitmux` through `DOTS_TEST_GITMUX`; provider fixtures and renderer parity supply additional bounded local evidence. No install, commit or push is part of this change.

## Follow-up: stale published indicators

The reported `bold] COPY bold] PREFIX bold] ZOOM` output came from the running server's older published theme, which placed comma-separated styles containing nested color expressions directly inside conditional arms. The current compiler already uses stored fragments; the live snapshot had not been refreshed during the original source implementation. `ConfigLive.test_refresh_repairs_legacy_indicator_conditionals` now reproduces the exact stale format on a private server and verifies repair through each generated tmux artifact, empty inactive output, independent COPY/ZOOM transitions, retained palette bytes and repeat no-op.

For the user's reported live issue, Config refresh completed in retained transaction `3716191cc67e4b6babebabc5eee7b98a`, producing generation `g.3fcc07d543174bb4a0dd3ea06389edcc`. The verified default tmux server was notified, and its right-hand format now expands to empty with copy mode, prefix and zoom all off. The refresh retains Catppuccin Mocha and uses the existing bounded visual refresh path; no full server configuration reload, theme selection, commit or push was performed.

## Follow-up: smart endpoints and categorized output

Status: implemented and locally verified on Termux. Primary owner remains dots-config. Menu assessment: update List/Get/Set to list all meaningful endpoints in the selected category, with All spanning categories. Icon/settings leaves remain selectable; style records group fg/bg/attributes and open their fields on Enter. Alt-F opens category/subcategory filtering and key ascending, key descending or local-first sorting; Alt-G remains the direct category chooser, Alt-A exposes individual leaf fields, and Alt-S retains scope. Queries and focus remain per frame; Back returns from a style record to its endpoint list. These are session-only view choices.

Configuration assessment: update existing discovery and presentation consumers; no new stored controls are needed. Human `config list` uses the shared CLI indentation, column and color/icon preferences, recursive children, file-owner counts/get commands, profile alias/source and weather glyph/style pairs. Native weather keys retain their actual owner. JSON, scalar values and ordinary redirected listing remain stable. `@` in the key-completion position requests all full leaf keys, replaces itself with the selected key, and supports typed narrowing; it is completion syntax, not a saved key or a command to execute. Standard dotted completion remains available. Finite Allowed values must reach value completion through shared declarations, including Dots settings, visual attributes and native weather enums.

Acceptance: isolated endpoint/filter/navigation, guarded editor, human tree at 40/80/120 columns, exact data and Bash/native-controller parity; actual Bash/Zsh/Fish insertion plus Zsh fzf-tab all-key and Allowed-value selection without execution; private multi-client popup evidence. Preserve native Windows PowerShell 5.1/7 and desktop Linux/WSL terminal checks as named pending evidence. Update source docs/metadata, validate links and whitespace, and rebuild/check local Wiki. This refinement does not activate profiles/themes, reload live shells, commit or push.

Evidence: all eight smart-browsing/report tests pass, covering endpoint grouping, category/subcategory filters, sort and frame persistence, guarded setting input, narrow recursive reports, explicit column preferences and exact Bash/native-controller output. All nine alignment tests and eleven discovery/migration tests pass. Twenty of twenty-one Config menu cases passed in the full run; the remaining case expected the old root label. That expectation was updated for All, and its focused private-client rerun and the new smart-endpoint/Alt-F test both pass at 40/80/120 columns. Explicit sorting disables FZF relevance reordering while retaining fuzzy filtering.

Actual Bash, Zsh and Fish checks verify `@` replacement, setting/style/weather Allowed values and cached glyph insertion. Fish additionally checks scoped keys and literal `@` in the value position. Real Zsh fzf-tab selects a full key from bare `@`, enum and boolean values, a symbolic color and a named glyph without executing the command or invoking a generic preview. Native Windows PowerShell 5.1/7 and desktop Linux/WSL terminal evidence remains pending. The generated manual, 244-command catalog, Markdown links, menu-authoring skill and whitespace checks pass.

## Follow-up: compact style previews and default full-key completion

Status: implemented and locally verified on Termux. This request supersedes the `@` completion shortcut above. Plain key completion lists full leaf keys. `..` requests immediate branches with an empty FZF search field; selected trailing-dot branches continue hierarchical completion. A suffix trigger such as `colors..` scopes the branch choices. Values keep their Allowed-value/color/glyph completion. Completion remains inert and shared by Bash/Zsh/Fish and the native PowerShell controller; FZF query behavior is scoped to Config keys only.

Color records in the human list combine foreground/background and attributes on one row, with their value styled as the represented sample. Icons preview their resolved style; muted annotations show native direct color/style values or the supplying configuration key. Preserve null/false fields, symbolic references, selected-profile inheritance, width wrapping, explicit columns, plain readability and exact JSON/scalar/redirected contracts. No new stored controls: existing styles and CLI formatting own this presentation. Menu assessment: existing Config browser remains unchanged; update only shell completion selection. Primary owner remains dots-config.

Acceptance: isolated compact-style/icon provenance and reset checks at 40/80/120 columns; both frontend data parity; actual native Tab and Zsh FZF blank-query/branch/leaf/value/cancellation checks, with no command execution. Validate metadata/manual/source docs and rebuild/check local Wiki. Windows PowerShell 5.1/7 and desktop Linux/WSL terminal evidence remain separate pending checks. No theme/profile activation, live shell reload, commit or push.

Evidence: the eleven browsing/report cases pass, including compact foreground/background/attribute samples, explicit false/null fields, repeated glyphs with distinct styles, native weather numeric colors/fallbacks, selected-profile inheritance, missing native palette names and exact data/frontend contracts. Tmux icon samples follow clock/battery component controls; window/session samples explicitly identify the active state. All nine alignment and eleven discovery/migration cases pass. Real Bash/Zsh/Fish checks cover branch consumption, full-key/value insertion and cached glyphs. Real Zsh fzf-tab verifies empty queries at the root and scoped/continued branches, scoped cancellation, full-key selection, Allowed values, symbolic colors and named glyphs without executing commands or generic previews. Its first Tab now opens branch choices rather than stopping after replacing the trigger with a common prefix.

Four-call measurements in an owned Termux fixture found 4,200 full-key candidates at 756 ms first call / 503 ms median of subsequent calls. Immediate root branches returned 16 candidates at a 415 ms median in the same warmed process. These measure the in-process provider, not shell startup; no cache or startup scan was added. Syntax, manual freshness, 244-command metadata, configuration-skill validation, source links and whitespace checks pass. Native Windows PowerShell 5.1/7 and desktop Linux/WSL terminal evidence remains pending.


## Follow-up: menu icon provenance correction

Status: implemented and locally verified on Termux. Menu icon samples follow the actual menu consumer: `colors.apps.menu.icon` (theme accent by default), then the role-specific `colors.icons.menu.*` override. Icons with only a generic text-foreground fallback receive no color-key annotation or trailing annotation spacing. Keep native weather/component styles, selected-profile resolution and data interfaces intact. Primary owner remains dots-config. Configuration assessment: update the listing's existing style consumer; no new controls. Menu assessment: unchanged; use its existing rendering precedence as evidence. Verify samples against `menus.entry_spans`, plain/colored widths at 40/80/120, override precedence and exact frontend data; update canonical docs and local Wiki.

Four focused checks pass: actual menu-span color parity with shared accent and icon overrides, unannotated foreground fallbacks with no trailing spacing at 40/80/120 columns, existing tmux/component and compact-style samples, and exact Bash/native-controller data output.


## Follow-up: remaining icon color consumers

Status: implemented and locally verified on Termux. Audit the undeclared preview sources against the current consumers; do not add color controls or change consumer behavior. Expand Config samples for shared menu roles (Keys categories, Weather navigation and launcher/action entries), semantic CLI statuses, tmux activity indicators, and file/repository identities. Native file and Git styles belong to the published theme rules, not `colors.icons.*`; annotate their real owner and representative filename/type/ownership context. Do not infer provenance from equal RGB values, invoke providers, scan repositories, or invent a universal color for context-dependent icons. Keep unmatched glyphs unannotated.

Primary owner: dots-config, with dots-config-audit and shared presentation. Configuration assessment: update existing preview consumers only; no controls added. Menu assessment: no behavior change; its existing entry spans supply the preview evidence. Acceptance: compare menu/status/resource samples with their actual renderers, including overrides, background-only/nullable fields, absent publication and selected-profile isolation; retain exact data output and 40/80/120-column plain/colored reports. Run isolated focused checks, source documentation validation and local Wiki rebuild/check. Native Windows PowerShell 5.1/7 and desktop Linux/WSL terminal evidence remains pending; no platform-specific runtime or destination changes.

Audited consumer evidence (source-only scan followed by direct tracing):

| Area | Existing owner and consumer | Disposition |
| --- | --- | --- |
| Menu/application/navigation choices | `menus.entry_spans`, `menu_cli.entry`, `keys.presentation.menu_rows`, `wttr.browser`, `menu_sessions.action_menu` | Shared menu style, only consumed role overrides, and representative per-entry style; annotate menu context. |
| CLI statuses/project rows | `files/catalog.py:Presentation.status`, `style_config.ROLES`, `menu_session_ui.render` | Status error/success/warning; info uses ui.label for ordinary file statuses; noncurrent project uses ui.accent. |
| Tmux activity/stash/separator | `tmux_controls.py`, `default/themed/tmux.conf.tpl`, `config/gitmux/gitmux.conf` | Follow component precedence; stash uses only ui.muted foreground; separator names its ui.separator control and native background. |
| File and Git glyphs | `resources.tsv`, `resources.Resources.describe/match_style`, `git/inspection.py`, Gitmux template tokens | Representative published rules, native use inheritance, branch/repository identity style; Gitmux consumes foreground plus its fixed attributes. Filename Vivid rules remain labeled Vivid, with no inferred field based on equal colors. |
| Weather fallback glyphs | `wttr/core.py`, `wttr/styling.py`, native icon_colors and daylight roles | Name a native override or actual daylight fallback; retain separate native icon list. |
| Unbound placeholders | navigation.environment, navigation.next, navigation.ellipsis | No active first-party named consumer found; preserve unannotated fallback. Empty fixed/unknown clock icons stay empty. |

The scanner covered first-party default/profile/config/shell/CLI/script/library/tool/plugin text, excluding non-source, symlinked, oversized and explicitly excluded inputs. No private repository initialization, home crawl or external app execution was used. Runtime listing reads only selected preferences and bounded published snapshots; it never runs this audit. Native sample publication is unavailable for a different profile or shared-default view. Existing completed Todo records are retained; this follow-up adds verification notes only.

Verification: all 15 Config browsing tests and all 17 resource regressions pass. Focused reruns cover the final background-only override and malformed optional publication handling. Human views retain exact 40/80/120-column wrapping, per-entry/menu/status/native source parity, missing snapshot fallbacks and profile isolation; Bash/native-controller data contracts remain exact. Canonical docs, relative links, whitespace and local Wiki are checked separately. No live consumer reload, theme publication, commit or push.


## Follow-up: existing-key fallback values and repeatable List categories

Status: implemented and locally verified on Termux. Final user scope is the original Config key set only. Add source-labeled fallback values to existing rows, including published FZF colors where the declared Config override is null. Do not add native file inventories, presets, additional application options or an observed-data namespace. Keep saved/JSON/scalar/redirected values exact; human annotations distinguish concrete fallback values from runtime-owned settings without evaluating apps or configuration.

Add repeatable `config list CATEGORY...` operands for the existing categories, deduplicated in requested order. No operands or `all` selects everything; unknown names fail before inspection. Preserve native/Bash parity and static completion. Profile/default views cannot borrow another profile's publication.

Owner: dots-config. Configuration assessment: update existing consumers only, no stored controls or keys. Menu assessment: no changes; existing editor keys/categories remain the source of truth. Acceptance: identical before/after key sets, FZF native styles/source precedence and last-assignment behavior, existing tmux/runtime fallback ownership, category combinations/order/errors/completion, 40/80/120-column human views and exact data contracts. Verify in owned roots, update metadata/manual/source docs and local Wiki. Native Windows PowerShell 5.1/7 and desktop Linux/WSL terminal evidence remains pending. Existing completed Todo records are retained.

Verification: all four existing-key List tests and all 15 Config browsing tests pass. Six focused checks cover published-theme readers, automatic tmux row placement, narrow/redacted profile reports and exact Bash/native-controller settings output. Tests assert unchanged key sets, no native inventory or shell evaluation, inactive-profile isolation, duplicate FZF slot precedence, category completion/order/errors and 40/80/120-column rendering. The live read-only Apps report retains its existing rows and shows FZF template sources. Manual freshness, the 244-command catalog, relative links and whitespace checks pass. Local Wiki regeneration is verified separately; native PowerShell 5.1/7 and desktop Linux/WSL remain pending.


## Follow-up: compact home paths in Config previews

Status: implemented and locally verified on Termux (2026-11-11). Approved scope:
all displayed home paths in Config menu
previews, Details and Save/Reset reviews, including path-valued settings and
nested list/object values. Reuse the shared Presentation home-path formatter,
match only full home-directory boundaries, retain native path conventions and
leave relative paths, literal environment references and ordinary text intact.
Shortening is presentation-only: resource icons/styles use the original path;
editors, action identities, stored values, JSON/scalar output and the redacted
preview snapshot retain their existing contracts. No path resolution or writes
occur during preview.

Owner: dots-config with CLI presentation and menu authoring. Configuration
assessment: no configuration integration change needed; this corrects existing
path display without adding a preference. Menu assessment: update current
preview/details/review rendering only; no actions or bindings added. Both Bash
and PowerShell use the shared controller; native Windows terminal acceptance is
recorded separately. Acceptance: boundary/home/Unicode/outside/relative/nested
path cases, actual preview transport and Save/Reset, original editor/save values,
secret redaction, unchanged data output, and color/icon/wrapping checks at
40/80/120 columns in owned fixtures. Update canonical docs and rebuild/check the
local Wiki. Append verification to the existing completed Todo goal without
reopening or recreating descendants.


Verification: all 23 Config menu cases are verified across the main run and
focused reruns. The new checks cover nested values, home/path boundaries,
original resource styling paths, 40/80/120-column colored/plain output,
preview transport, environment overrides, Save/Reset reviews, unchanged editor
input, no preview writes, and exact saved/scalar/JSON values through both
frontends. The initial run exposed a new fixture's ANSI-parser mistake (fixed)
and one transient existing Gum cancellation timeout; both cases pass the focused
rerun. Existing popup navigation, exact-client ownership, Save/Cancel visibility,
secret redaction and transaction checks pass. Native PowerShell is unavailable;
shared-controller and Termux private-terminal checks are not Windows evidence.
All 1297 relative Markdown links and whitespace checks pass. Local Wiki build
9d31ca5782dd4853b83a1790f1ac537d checks healthy. No consumer reload or publication
is required for this display-only change; it applies on the next Config opening.

## Application identity migration

The working checkout exposed 199 `applications` leaves for each base profile. Eleven were shared glyphs. The other leaves represented 11 CLI glyph overrides, the Codex tmux glyph override, 88 shared color fields and 88 CLI color overrides. Each of the four shipped schema-2 documents round-tripped before migration. The audit found no other pair of advertised leaves resolving to the same owner. Termux explicitly selected the Markdown viewer `leaf` and Yazi `hide_in_tmux=false` in separate edits. Both declarations retain their Termux scope when shared defaults change.

Use [application identities](../docs/configuration.md#application-identities) for glyphs, colors and consumer overrides. Each layer keeps its declarations, including empty glyphs, false attributes and individually inherited colors. Legacy key requests, aggregate JSON and generated consumer records keep their compatible values. Explicit key migration compares consumer output, retains undo and reports contradictory spellings with their source before writing.

The Config family owns this update to existing preferences. Its list, browser, editor and existing shell completion providers expose the canonical keys. The root launcher already contains Config. Checkout setup already ships these preference sources. The root README continues to cover initial setup and command discovery.

Acceptance covers scalar and grouped reads through Bash and the native controller, old key spellings, owner-specific resets, references, raw/JSON output, canonical discovery, the Keys selector and generated tmux visuals. Migration fixtures cover split TOML and schema-2 JSON, conflict refusal, repeat apply, stale guards and undo. Native Windows PowerShell 5.1/7, including paths under a Windows checkout, and native Linux/WSL terminal behavior require separate runs.

In the first migration pass, the intermediate identity spellings passed in a temporary checkout through both Bash and the native Python command controller on Termux. They checked the shared glyph and foreground, CLI bold, a Termux-only tmux glyph and its reset to the shared value. The same run checked the earlier Codex and Neovim glyph names and Neovim’s independently empty native icon map. Manual freshness, the 322-command catalog, Markdown links, the Config skill and the local wiki passed their checks. The local wiki export updated seven pages and its inventory, and a repeat preview showed no changes.

In that pass, the 199 original leaves matched their replacements in shared defaults and each of the four shipped profile contexts. All 995 comparisons preserved both the resolved value and its source file. The canonical catalog and Config browser values passed independent checks across the same 995 cases. Each profile passed `config check`, and the all-profile key migration preview returned an empty operation list.

Termux verification passed the Keys suite (7), Config live suite (17, plus 3 focused reruns), native Codex toast configuration suite (6) and style configuration suite (10). Browse passed all 15 cases and completion passed all 10, including native Bash, Zsh, Fish and fzf-tab insertion. Discovery (17), Config menu (23), and the combined unified migration, preferences and private tmux layout suites (35 distinct cases) passed across the initial runs and reruns. The typed Config suite passed 23 distinct cases, including the Yazi override. Its default table and test now agree with the pre-migration shared and Termux value of `hide_in_tmux=false`.


### Direct application and renderer keys

The final names remove the intermediate `identity` and `overrides` branches. Use `apps.codex.icon` and `apps.codex.colors.fg` for the shared Codex glyph and its foreground. The CLI glyph and style use `apps.cli.icons.codex` and `apps.cli.colors.icons.codex.fg`. Tmux uses `apps.tmux.icons.codex`.

Checking the proposed addresses against the existing owners and app/type aliases for all four shipped profiles found two occupied leaves. FZF’s native foreground and background occupy `apps.fzf.colors.fg` and `apps.fzf.colors.bg`. All eight glyph style fields therefore use `apps.fzf.colors.icon.FIELD`. The native map retains its ordinary group reads, edits and resets. Neovim’s own glyph map remains `apps.nvim.icons`. The [migration table](../docs/configuration.md#application-identities) covers both older layouts.

The documented direct reads, writes, overrides and resets passed in an isolated Termux checkout through Bash and the native Python controller. A separate fixture set FZF’s native foreground to blue and its glyph foreground to orange. Resetting the native group restored its foreground and preserved the orange glyph. A mixed native/glyph group edit was refused. Unqualified Codex color, CLI icon and tmux icon group saves targeted shared preferences, and the native Codex TOML retained its original bytes. The direct names also passed the Neovim map check. The local wiki passed its freshness check after rebuilding.

The final comparison against the original Git baseline checked all 199 direct fields in shared defaults and each of the four shipped profiles. All 995 resolved values and source paths matched. Independent checks found the corresponding 995 direct catalog keys and verified the Config browser rows and their values. `dots config check` passed for Termux, Linux, WSL and Windows in this checkout. The all-profile key migration preview returned an empty operation list.

On Termux, the final names passed the five focused namespace cases, 36 preference and migration cases, 17 discovery cases, 15 browsing cases and 10 completion cases. The typed controls, live configuration, styles and Codex toast suites also passed. The Keys selector rendered the configured `apps.all.colors.fg` on its All icon. Private tmux clients exercised the Config picker and the Keys and Weather menus at 40, 80 and 120 columns.

## App-scoped Config List

List accepts one app plus any combination of categories, with `--app NAME` available for names that are also categories. Use the existing Config owners for effective fields, native data, profile/default selection and redaction. With an app selected, JSON identifies the app and returns its fields directly in `config`. Category-only commands retain their aggregate contract. Bash, the native PowerShell adapter and shell completion share the selector vocabulary. See [usage and examples](../docs/configuration.md#list-one-applications-configuration).

The Config family owns this read-only selection. The existing Config browser already supports app and type navigation, and List reuses the shared terminal presentation controls. The options apply to one invocation, so the feature needs no saved setting. Existing checkout setup and the root README already expose Config. Delivery covers static metadata, the generated manual and the local wiki.

Acceptance covers app-only output, repeated and singular category names, option positions, ambiguous names, explicit scope and errors. Compare both frontends’ JSON, unscoped output, native-owned fields and completion. Verify human output in narrow terminals. Native Windows PowerShell 5.1/7 and native Linux and WSL terminal sessions require independent acceptance. This inspection reads each installation’s existing destinations.

In a temporary Termux checkout, the Bash entry point and native Python controller produced identical JSON for 11 documented selections. The checks covered tmux with and without filters, singular names around `--app`, app and global uses of `all` and `files`, app-scoped `apps` and `profile`, and shared defaults.

The All-row report fit 40-, 80- and 120-column private Termux terminals in both plain and colored output. All nine manual tests passed, and the generated manual matched the command catalog. The documentation check passed 1,620 relative links. The local wiki refreshed six pages and its inventory, passed its freshness check and returned an empty repeat preview.

Eight existing list forms kept byte-identical JSON and terminal output across 16 before-and-after comparisons. The app reports for all 32 apps in the isolated active profile rendered at 40, 80 and 120 columns. Bash, Zsh and Fish inserted `--app=files` in private terminals. Nu, Xonsh and PowerShell returned the same insertion through the shared completion controller.

## Config List display

Add a typed `apps.config.list_view` preference with a shipped value of `tree` and a second choice of `classic`. The Config family's terminal report reads the effective preference for the selected profile or shared defaults. A one-call layout option takes precedence. Both layouts must cover the full report, selected categories, individual apps and combinations of an app and types. Ordinary redirected output keeps its existing format. An explicit tree request on a pipe produces the plain tree. Every layout must produce the same JSON for the same selection.

Value coloring in tree and classic List uses the active theme and existing CLI label, accent and muted roles. The [Config guide](../docs/configuration.md#choose-the-list-layout) lists each type's color. No configuration integration change or menu change is needed. The existing menu fallback opens the same report renderer.

Both layouts emphasize the selected profile name in bold. Whole-list and app-filtered report headers use the selected profile's own alias when available, including its parentheses in the bold CLI accent. Wrapped aliases retain that style on each line.

Terminal List now uses the shared delayed progress display while reading configuration and formatting the report. Both frontends use the existing CLI progress preference, environment override, glyphs and styles. App filtering counts the groups actually read, and both layouts report section formatting. The completed report prints after progress clears. The Config menu's report fallback uses the same route; captured output, JSON and redirects stay quiet.

Update Config's existing report, static options and completions, generated manual, user guide and local wiki. The Config browser already offers the typed preference, and its interactive List picker provides searchable keys and details. The report used when the picker is unavailable follows the terminal layout. The shared checkout defaults already feed both the Bash entry point and the native PowerShell controller. Installation steps and the root README's first commands therefore need no change.

Acceptance covers both option spellings per layout, invalid and conflicting options, shared and profile overrides and reset, redirection, JSON, and plain and colored terminals at 40, 80 and 120 columns. Check values and fallback annotations with global, app and combined category selections, using a temporary checkout for all edits. Native PowerShell 5.1/7, native Linux and WSL console rendering require separate verification.

In an isolated Termux checkout, Bash and the native Python controller both saved the shared choice, overrode it in the selected profile and restored the inherited choice on reset. Across 24 private-terminal runs, each frontend rendered both layouts at 40, 80 and 120 columns in color and plain text. The requested app fields fit each width. Both frontends produced identical JSON across the two view flags and no flag. Ordinary pipes retained their prior layout, and the explicit tree forms produced the same plain tree. A separate terminal fixture with FZF unavailable rendered the browser fallback in each saved layout.

All nine manual tests passed, and the generated manual is current. Static metadata validated 322 commands. The source documentation check passed 1,625 links in 184 files. The local wiki refreshed seven pages and its inventory, passed its freshness check and returned an empty repeat preview.

The Config List suite passed all 11 cases, and Config browsing passed all 15. Across five global and app filter selections, ten classic terminal/redirected comparisons and ten JSON comparisons matched the pre-change bytes. The aggregate `config` and `apps.config` reads keep their existing file mappings alongside `list_view`.

## Neovim highlight discovery

The Config family owns the simple and full highlight views. The simple catalog combines 131 native highlights in 27 reviewed families and keeps personal definitions and explicit native overrides individually visible. JSON preserves the full inventory by default. The Neovim consumer applies configured fields when it loads published preferences. Membership, field inheritance and rollback to native links are covered by isolated catalog and headless Neovim checks. [Config usage](../docs/neovim.md#neovim-colors-icons-and-dashboard)

Configuration integration adds sparse Neovim family preferences to the existing layers. Menu integration updates the shared Get/Set picker with the same inventory selection. Shell entry points and completion providers share the option grammar. Existing checkout installation delivers the controllers and Neovim configuration to their normal destinations. The root README continues to link to the guides. Native Windows PowerShell and native Linux/WSL terminal rendering require separate acceptance.

Termux verification covered all 525 shipped highlights, the ten dashboard groups, simple and full reads through both command controllers, and boxed and classic output in private terminals at 40, 80 and 120 columns. Headless Neovim exercised foreground edits over a customized link target, native overrides, theme changes and restoration on unset. Config List passed 22 cases, the browser passed 15 and Config completion passed 14. The generated manual and local wiki passed their freshness checks.

## Effective colors in Config List

Both human List layouts use the active consumer's style for color rows, including sparse file icon overrides. Filename and suffix examples identify the file rule used for the sample. For shared styles with differing consumers, the report shows common fields and identifies the variation. Unavailable runtime colors carry a short label. Default and inactive profiles use their own declared fields and portable fallbacks. Machine reads retain the original schema and values.

Configuration integration updates the existing List renderer and CLI file glyph styling. The Config menu's report fallback uses the same renderer. The command grammar, completion, preference storage and installer inputs already cover this change. The root README's introduction and first commands are unaffected. Acceptance covers both shared command frontends, tree and classic, published and missing file styles, explicit false attributes, narrow widths, JSON and piped scalar reads. Native Windows, Linux desktop and WSL console rendering require separate platform checks.

On Termux, 12 private-terminal runs covered both layouts at 40, 80 and 120 columns through Bash and the native command controller. Both frontends preserved JSON nulls and piped scalar output for unset file icon colors. Tests compared file glyphs with their real renderer, including repeated glyphs with distinct roles, a filename containing the glyph, and a published style with both bold and dim. A separate conflict exists in generic Git identity headings, where combining a foreground and `bold:false` can leave the host or branch icon bold. List displays the result of that Git renderer.
