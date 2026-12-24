# wttr and Termux daylight clock

## Weather setting values and temperature bands

**2026-12-24.** [Weather maintenance](../.codex/skills/dots-wttr-maintenance/SKILL.md) owns this follow-up.

- **Update the Get and List menus.** Print the value immediately for an explicit key. Let Get without a key use FZF and print its selection. Keep Set review, FZF-tab insertion, JSON and the flat redirected list intact.
- **Update native configuration** with the requested checkout cutoffs `[19, 33, 50, 75, 85, 95]`. The active TOML supplies all bands on each invocation. Keep the existing threshold rules and user-file precedence. No new Dots controls are needed.
- Show the scale from hot to cold above the three icon tables. Use each band's style for its range and sample, `darker_background` for the sample edges and dim `foreground` for style names. Leave the icon table cells unshaded and preserve the existing `selection` frame.
- Verify both frontends, the [presentation gate](../docs/presentation.md#acceptance-gate), short layouts, isolated tmux clients, cutoffs, scale edits, disabled decoration and machine output. The same controller serves native PowerShell. Windows 5.1/7, WSL and desktop Linux remain separate acceptance checks. All six shell adapters keep their existing grammar and installation. No new dependency, destination, bootstrap or README change is needed. Update help, the canonical weather guide, command and presentation references and local Wiki.

**Implemented and verified on Termux.** All 101 isolated weather, browser, settings, completion and native Config tests passed. Direct terminal Get and the two-client picker printed just the chosen value. All 48 weather completion contexts passed. The checkout's seven bands matched the report at the cutoffs. Other fixtures covered changed styles, C and F scales, decimal, single and empty cutoff lists and widths from 1 to 120 cells. Colored captures at 40, 80 and 120 columns check unshaded cells and condition wrapping before the final color column. The generator, command catalog, relative links, whitespace and local Wiki checks passed. No installation, publication or live reload was performed.

## Condition tables and searchable weather keys

**Implemented on 2026-12-23.** [Weather maintenance](../.codex/skills/dots-wttr-maintenance/SKILL.md) owns this change for `wttr` and `dots wttr`.

- **Update the List menu** and its terminal command with separate Day, Night and Details tables. Show ID, glyph, condition and color in that order. Use the checkout's condition comments and active glyphs and styles. Retain the original output when piping or requesting JSON.
- **2026-12-24 follow-up.** Use the theme's `selection` for borders, `yellow` for Day IDs, `blue` for Night and Details IDs and `foreground` for conditions. Keep IDs and conditions at normal weight. Use dim theme `foreground` for all color labels, even with icons hidden. Show the styled glyph before the condition in Zsh fzf-tab. Preserve plain completions, the searchable key and condition, and the single literal argument.
- **No configuration integration change needed.** The existing theme, native icon styles, CLI decoration controls and popup dimensions supply all inputs. Keep the existing Config editors, scalar settings, placement and spacing. Read labels only from the checkout, with no location query or personal comment exposure.
- Share condition descriptions across the six completion adapters. In Zsh fzf-tab, support searching by condition as well as key and replacing a map name followed by a space with one escaped setting. Preserve cancellation, ordinary value completion and unrelated search behavior.
- Verify aliases, the [presentation gate](../docs/presentation.md#acceptance-gate) at 40/80/120 columns, private tmux clients, narrow panes, styles and fallback pairs, machine output, real Zsh selection, generated adapters and documentation. Track Windows PowerShell 5.1/7, WSL and desktop Linux separately. No platform destinations change.
- Update the weather guide, command and presentation references and local Wiki. Existing installer and completion delivery suffice. The root README's setup and first commands stay unchanged.

### Table and completion verification

The revised color pass on 2026-12-24 passed all ten settings tests. An isolated check covered all 59 shipped rows with both `selection` and the older `selection_background` fallback. The unknown condition kept its configured terminal-default glyph color.

All 98 isolated weather cases passed on Termux across the weather, browser, native Config, settings and completion suites. The settings tests checked all 48 day codes, four night overrides, seven named details, checkout-only comments and the exact theme spans in the reordered table. Real terminals covered 16, 24, 40, 80 and 120 columns. Private tmux clients verified the List handoff and client isolation.

Zsh with fzf-tab exercised all four maps, configured glyphs, indexed color, disabled colors and icons, condition and code search, heading display, cancellation and single-key insertion. A Set test continued from `sunny` through `bold` to `true`. An isolated palette gave the same RGB color for code 113 in List and completion. The generated Bash, Fish and Termux PowerShell adapters and registered Nushell and Xonsh hooks were exercised in isolated sessions. Native Windows PowerShell 5.1/7, WSL, desktop Linux and personal font rendering remain separate acceptance checks. The local Wiki was regenerated and checked without any publication, installation or live shell reload.

The 35 Bash dispatcher tests and four shared fzf-tab checks passed, including name-only search outside weather, bookmark glyphs and group switching. Catalog validation covered all 48 weather completion contexts and 346 external commands. The generator, shell syntax, relative links and whitespace checks passed. Full ShellCheck analysis was stopped for memory use on Termux. Checking the Bash completion file in isolation returned the same four warnings as the original file.

## Native settings and display units

**Implemented on 2026-12-23.** Both standalone and Dots weather commands use the existing Python controller. The family owner remains [Weather maintenance](../.codex/skills/dots-wttr-maintenance/SKILL.md).

- **Update Config** with the native `unit_icon` enum and its three preset pairs. Apply it on the next invocation in reports, cached browser previews and widget templates. Reuse existing temperature styles, row spacing, icon controls and widget placement. Scalar units, stock bytes, forecast values and raw JSON stay stable.
- **Update menus** with a weather-only List/Get/Set popup under `config`, also available through `--config`. Reuse guarded native edits, typed controls and Cancel/Save review. Retain the Weather launcher and its separate session-only location and units controls. Keep weather field queries separate from Config and provide explicit file and location spellings for reserved words.
- Complete actions, native keys and typed choices across Bash, Zsh, Fish, PowerShell, Nushell and Xonsh. Offer saved and default free text only in explicit setting-value contexts. Test literal insertion, fzf-tab previews and alias parity. Opening settings, completing and inspecting never acquire location or weather.
- Verify both entry points with temporary homes, private tmux clients and the [presentation gate](../docs/presentation.md#acceptance-gate) at 40/80/120 columns, including a short review, cancellation, disabled color/icons, Unicode and invalid values. Exercise stale guards, no-op saves, comments, undo, generation, metadata and Wiki checks. Record Windows PowerShell 5.1/7, Linux and WSL native acceptance separately. Windows continues to use the native APPDATA or XDG location.
- **Delivery** uses existing checkout wrappers, generated shell files, native completion registrations and optional tomlkit for edits. No new installation component or root README change is needed because setup and first commands are unchanged. Document the workflow in the [weather guide](../docs/wttr.md) and regenerate the local Wiki. Preserve owner edits and avoid live activation, publication and provider calls.

### Native settings verification

Termux fixtures covered both commands, all six display suffixes, legacy TOML, session overrides, scalar and JSON compatibility, stock responses, widget styling and the separate file and location spellings. Disposable terminals and two private tmux clients exercised FZF, read-only details, short reviews with Cancel and Save, selection and cancellation at 40, 80 and 120 columns. Edited files, caches and undo records belonged to the fixtures. The checkout's native edit lock is ignored as local runtime state.

The four generated shell adapters share the weather completion provider with Dots. Shared Bash and Zsh hooks fill missing bindings and preserve existing ones. Fish uses the checkout completion path. Termux PowerShell 7, Nushell and Xonsh exercised runtime completion. Zsh with fzf-tab inserted a synthetic saved location as a single literal argument. Startup only registers the hooks. Tab performs the settings lookup on demand.

The weather (53), browser (19), native Config (4), settings (7) and completion (8) tests passed, along with the Bash dispatcher (35), Config completion (15), command metadata validation and 48 weather completion contexts. In the wider catalog suite, Fish 4.10.0 returned no shell-local functions or aliases for `whch`. This also reproduced with the original Fish and Bash completion files from HEAD. Separate Fish tests passed for both weather entry points and all three Set spellings.

The local Wiki was regenerated and checked. No live installation, reload, weather fetch, location request, commit or publication was part of verification. Native Windows PowerShell 5.1/7, Linux and WSL terminal acceptance and appearance in the user's installed font remain pending.

## Dots command and browser follow-up

**Status: Implemented; native Windows/Linux/WSL terminal acceptance remains pending.** Approved on 2026-10-30. The existing standalone command stays in `bin`; its shared-style import ordering is repaired and the same controller is exposed as `dots wttr`, including `get`, `completion`, and explicit `browse` routes. Unrelated checkout work and existing provider, cache, rendering and data contracts are preserved.

Menu assessment: **add** `wttr browse` / `dots wttr browse` and a Weather launcher entry for repeated report selection. Bare commands remain reports. Current, daily and hourly views open the shared fitted reader; location and units are session-only. Cached snapshots supply previews without providers. Report selection refreshes if needed; Refresh retries explicitly. Retain visibly aged stale data within configured `max_stale` after failures. Missing FZF/terminal support falls back to the ordinary report. No saved settings editor, scheduled refresh or new binding.

Use shared menu/input/reader components, inert numeric preview identities and exact tmux client ownership; close selection before handoff and restore query/focus. Native Windows uses the native controller and terminal path with existing APPDATA/LOCALAPPDATA destinations, never WSL. Preserve literal arguments, plain/redirected/data output and all four completion surfaces. Browse accepts location, units, days, language, config, timeout, presentation, verbose, query and client options; incompatible output/stock modes fail before provider activity.

Delivery order: startup repair; metadata/dispatch/completion; browser/launcher; integrated verification and canonical documentation/wiki synchronization. Apply the [presentation gate](../docs/presentation.md#acceptance-gate) at 40/80/120 columns and short heights, including light/dark and plain modes. Tests own homes/config/cache/state and use mocked weather/location and private tmux clients. Verify fresh/stale/expired/missing/error data, bounded requests, cancellation, fallback, literal inputs and unchanged data bytes. Native Windows PowerShell 5.1/7 and Linux/WSL terminal acceptance must be reported separately when unavailable. No Todo mutation, live activation, installation, commit or push is part of this implementation.

### Follow-up evidence

Verified sequentially on Termux using owned fixtures:

| Check | Result |
| --- | --- |
| `python3 -B tools/test_wttr.py` | 49 cases: 48 passed; unavailable native PowerShell case skipped |
| `python3 -B tools/test_wttr_browser.py` | All 17 passed |
| `python3 -B tools/test_menu_launcher.py` | 19 cases passed initially; both remaining entry-list/count assertions passed after updating expectations for Weather and concurrent Fonts work |
| `python3 -B tools/test_bash_dots.py` | All 24 passed |
| `python3 -B tools/test_native_cli.py` | 17 cases: 16 passed; unavailable native PowerShell case skipped |
| `python3 -B tools/test_menus.py` | All 24 passed |
| `python3 -B tools/test_menu_pager.py` | All 15 passed |

Browser checks exercise exact stock bytes and data/status parity through both dispatchers, four-shell metadata/artifact generation, literal location arguments, read-only previews, stale/expired failures, session-only controls, cancellation, fallback, help, and palette/plain rendering at 40/80/120 columns. Two attached private tmux clients verify popup ownership at those widths, including a 12-row terminal. An actual report/reader/unit-change/report/cancel round trip stays on its initiating client and preserves the configuration. Its PTY test waits for the final reader's prompt rather than sending input to the transient loading host.

The restored weather suite also exposed outdated assumptions about a fixed heading ANSI code, BMP-only night glyphs, and a catalog resource absent from the current registry. Tests now retain reset/glyph coverage and verify the actual Windows config/cache destinations; canonical docs no longer advertise that absent managed resource. No mapping or installation was introduced.

Generated weather artifacts, Bash/Zsh/Fish syntax, ShellCheck on the four Dots adapters, command metadata, relative Markdown links and whitespace checks passed. The local wiki was previewed and rebuilt through retained transaction `de65a1bac9a2459fac96dfe48e3b3119`; its check reported healthy. Shared-check logs and final browser/launcher rechecks are in `/data/data/com.termux/files/usr/tmp/dots-wttr-checks-jucc0t03`; the initial touched-source snapshot is `/data/data/com.termux/files/usr/tmp/dots-wttr-baseline-18ydglqa`.

Native Windows PowerShell 5.1/7, Linux/WSL terminal behavior, real font appearance, public weather availability and real Android acquisition remain separate pending checks. No public providers, live tmux reload, completion/config installation, Todo mutation, commit or push occurred. Concurrent Fonts and pre-existing checkout changes were preserved.

## Original weather and daylight implementation

**Status: Implemented; native Windows and owner-device acceptance remain pending.** Owner approved this scope on 2026-10-22.

- Add a standalone `wttr` command with a shared Python 3.11+ controller and Bash/native PowerShell entry points. Preserve the existing weather-script deletions and variants.
- Use wttr.in `format=j1`, explicit location, configured default, then existing `termux-geo` city. Default location is unset; default units are US/Fahrenheit. No IP-location fallback.
- Provide current, daily (1–3), hourly, JSON, fields, literal widget templates, daylight, bounded refresh and strict cached modes. Follow the [presentation gate](README.md#presentation-gate-for-every-plan): shared renderer/progress, colored help, clean data, 40/80/120-column human views.
- Create `config/wttr/config.toml` with Nerd Font condition mappings. Register it as metadata only; Windows uses APPDATA/wttr (XDG override supported).
- Cache weather for 15 minutes with at most six hours of explicitly marked stale data. Coalesce bounded refresh workers, retain failures/cooldowns, and keep manual-location cache entries separate. Background refresh reads only configured default or cached city/address (24-hour fix limit); Android acquisition is foreground-only. Never duplicate location providers or bypass permission gates.
- Remove the network job from the Termux upper row. Keep battery and existing clock geometry; only clock foreground changes: theme yellow by day, blue by night, foreground when astronomy is unavailable/expired. No weather widget yet. Preserve the lower row, theme palette, session/window styles and battery.
- Generate contextual Bash, Zsh, Fish and PowerShell completion from CLI metadata. Explicit installation uses the shared file transaction engine, backups, drift checks and undo; never modify profiles automatically.
- Validate mocked geo/HTTP/cache behavior, recovery, timeouts, malformed data, missing helpers and bounded reads; attached private tmux clients at 40/80/120 columns and repeated reloads; focused parent and Androidots regressions, sequentially on Termux. No live HTTP/location tests, permissions, package installation or live tmux reload.
- Native Windows PowerShell 5.1/7 and desktop validation remain named pending gates where unavailable. Termux geo and tmux have no native Windows equivalent; manual/default weather uses the same controller.

## Initial implementation validation

Verified on Termux, sequentially in owned fixtures:

| Check | Result |
| --- | --- |
| `python3 -B tools/test_wttr.py` | 21 tests: 20 passed; native PowerShell runtime case skipped |
| `python3 -B tools/test_tmux_status.py` | 16 tests: 15 passed; optional external battery-source case skipped |
| `python3 -B tools/test_android_status.py` | 11 passed; retained standalone network contracts |
| `python3 -B androidots/tests/test_termux_status.py` | 29 passed |
| `python3 -B androidots/tests/test_termux_geo.py` | 34 passed |
| `python3 -B androidots/tests/test_termux_sessions.py` | 28 passed |
| `python3 -B androidots/tests/test_termux_bar.py` | 7 passed |
| `python3 -B tools/test_theme_workflow.py Workflow.test_all_application_connectors_and_tmux_include` | 1 passed |
| `python3 -B tools/test_files.py` | 9 passed |
| `python3 -B tools/test_installation_adapters.py` | 9 tests: 5 passed; 4 native Windows/PowerShell cases skipped |
| `python3 -B tools/test_bash_dots.py` | 24 passed |

The weather suite includes actual Bash/Fish candidates, Zsh Tab completion, human help/current/hourly views at 40/80/120 columns, delayed progress and decorated-data suppression. Detached worker tests copy the controller and mock only provider boundaries; concurrent clients cause one weather fetch and use only cached geo. Completion tests exercise shared transaction backup, idempotence and undo. Tmux tests attach real clients on private sockets, validate all three clock colors and repeated reloads at each width, assert zero Android network-module calls, and preserve battery/lower-row behavior.

Twelve isolated warm reads measured median/max 334/416 ms for cached daylight CLI and 458/574 ms for the tmux adapter after deferring HTTP/TLS imports until fetching. The adapter retains its one-second deadline. These are local observations, not cross-platform performance guarantees. The root catalog recognizes `dots:wttr` using an isolated home. Bash syntax, ShellCheck and both repositories' `git diff --check` pass.

Relative Markdown file targets resolve. New/changed anchors resolve; the pre-existing `docs/commands.md` link to `themes.md#commands` remains unmatched (the current section is named “Unified commands and family shortcuts”). That unrelated link repair is deferred.

Native Windows PowerShell 5.1/7, Windows ACL/lock behavior, real Android acquisition/permission handling, public wttr.in availability and font appearance were not exercised. No live tmux reload, theme publication, completion/config installation, package install, commit or push occurred. Existing weather-script deletions/variants and concurrent Neovim work were preserved. Androidots changes are documentation-only.

Durable behavior and exact owner-run activation/recovery commands are in [the weather guide](../docs/wttr.md).

## City and stock-request follow-up

**Status: Implemented and verified in isolated Termux fixtures; native Windows and owner-device/service acceptance remain pending.** Owner approved this follow-up on 2026-10-22.

- Keep plain `wttr` as the custom summary. Change location precedence to explicit input, configured `default_location`, then bounded `termux-geo --json` city. Preserve helper acquisition/permission/cooldown contracts and cached-only bar requests.
- Use the selected city/manual label in custom views, retain geo attribution and expose an `attribution` field. Keep upstream JSON unchanged. Version cache identity/schema so coordinate-only entries cannot preserve neighborhood labels; retain old files.
- Add stock letter groups, `format=VALUE`, moon/date and service-page syntax through native curl/curl.exe. Encode literal values, preserve response bytes, bound output/deadlines, suppress provider stderr and reject local-mode conflicts. Stock requests bypass weather caching; service routes skip location.
- Update static Bash/Zsh/Fish/PowerShell completion, shared colored help, configuration comments and command/platform documentation. Preserve the existing presentation gate and clock/layout/status behavior.
- Verify city precedence, unavailable/malformed providers, stale/recovery behavior, exact stock URLs/bytes, shell completion and cache isolation with mocked providers. Recheck attached private tmux clients at 40/80/120 columns and repeated reloads. Keep native Windows and actual device/public-service acceptance separately pending.

### Follow-up verification

- Weather: the 26-case suite passed with one unavailable native PowerShell skip. A subsequent actual Bash Tab test exposed colon word splitting; after its fix, all four targeted Bash/Fish/Zsh completion and transaction tests passed. The resulting weather suite contains 27 cases, with 26 distinct cases verified and the native PowerShell case pending.
- Parent tmux: 16 cases, 15 passed and the optional external battery-source case skipped. Attached private clients checked 40/80/120 columns, repeated reloads and day/night/unknown clock colors. Parent Android status: 11 passed.
- Androidots geo: 34 passed; parent geo shell discovery: 6 passed; Androidots status: 29 passed; Androidots bar: 7 passed. No Androidots implementation files changed in this follow-up.
- Native bridge fixtures preserve stock bytes and literal arguments. Fake curl covers every requested stock flag/path, URL encoding, timeout, missing curl, nonzero exits, size limits and stderr suppression. Full provider mocks preserve existing permission/cache boundaries; no public weather or real location calls were made.
- Twelve isolated warm reads per surface: cached CLI median/max 306/682 ms; real tmux adapter median/max 383/801 ms. Every adapter sample returned the expected daylight token within its one-second deadline. These are local samples, not cross-platform guarantees.
- Both Git whitespace checks passed. All 329 relative file-link targets in the affected documentation resolved; the previously recorded unrelated `themes.md#commands` anchor remains deferred.

Existing work, weather-script deletions/variants and concurrent Neovim changes were preserved. No commits, pushes, dependency/completion installation, Android permission changes, theme publication or live tmux reload occurred. The [weather guide](../docs/wttr.md) contains exact owner refresh and completion activation/recovery commands. Old cache entries are retained and ignored; owner `wttr --refresh` seeds the city-based entry.

## Styling and service-page follow-up

**Status: Implemented and verified with isolated fixtures and native Termux terminals.** Owner approved configurable attribution, temperature/icon styling, forecast icons, service URL repair and described stock completions.

- Hide attribution in the active default config while preserving its data field. Keep default-visible behavior for older configurations omitting the option.
- Add configurable temperature thresholds/colors, condition-code colors and ANSI-auto widgets with explicit plain/tmux modes. Reuse shared Presentation spans and retain machine-output boundaries, cached-provider policy and bar geometry.
- Use forecast-specific condition codes and astronomy for icons. Validate boundary conversion, missing values, wrapping and style restoration.
- Correct service pages to single-slash paths and derive described Zsh/FZF-tab entries and other supported completion tooltips from shared stock metadata. Update existing generated checkout files only after concurrent-edit checks.
- Use isolated provider fixtures, owned terminals/FZF-tab and private tmux sockets; synchronize documentation and record native Windows limits. No live provider calls, permissions, package installation, shell/server reloads or publication.

### Styling follow-up verification

- `python3 -B tools/test_wttr.py`: 32 tests, 31 passed and the unavailable native PowerShell case skipped. An additional focused FZF-tab rerun passed after extending the same case to check a colon inside a description. Real FZF-tab menus at 40/80/120 columns display descriptions and insert tokens only; metric flags, colon service pages, formats after combined flags and quiet descriptions are covered.
- `python3 -B tools/test_resources.py`: 12 passed, including mixed-color spans, wide characters, inert control text, wrapping and plain fallbacks.
- `python3 -B tools/test_tmux_status.py`: 16 tests, 15 passed and the optional external battery-source case skipped. Attached private clients check 40/80/120 columns and repeated reloads. The weather suite additionally renders tmux widgets in attached clients, verifies literal markup-like data and checks incoming foreground/background restoration.
- Provider fixtures assert canonical single-slash URLs and unchanged curl response bytes. Temperature boundaries/conversion, custom colors, invalid settings, missing values, forecast night/day codes, attribution settings, widget mode/override behavior and undecorated data interfaces passed.
- Twelve isolated warm reads per surface: cached CLI median/max 321/404 ms; real daylight adapter median/max 422/523 ms. All adapter samples returned valid tokens within the one-second deadline.
- Effective config inspection confirms the repository config is selected, attribution is false and widget mode is ANSI-auto. All four checkout completion artifacts match their generators; regenerated Zsh/Fish/PowerShell files passed concurrent-edit fingerprint checks before replacement. Bash/Zsh/Fish syntax checks and both Git whitespace checks passed. All 260 checked relative documentation file targets resolved; the previously recorded unrelated theme anchor remains deferred.

No live provider or public-weather requests, permission changes, package installations, shell/tmux reloads, commits or pushes occurred. Existing work and Androidots changes were preserved. Native Windows PowerShell 5.1/7 tooltip/color/terminal acceptance remains pending; its stock tooltip lookup is case-sensitive to distinguish m/M and q/Q. The weather guide includes the exact owner-run command to reload the already-installed Zsh completion without restarting the shell.


## Theme colors and spacing follow-up

**Status: Implemented and verified in isolated fixtures and native Termux PTYs.** Owner approved the theme-name plan on 2026-10-22. The compact-label/two-space layout was subsequently superseded by the aligned-layout follow-up below.

- Follow the published Dots palette for default temperature and condition colors. Accept supported lowercase names/aliases, six-digit hex, integer or decimal-string ANSI indices 0–255, and `default`. Preserve thresholds and explicit overrides.
- Read at most one bounded, regular palette snapshot per colored render through the existing platform state-root adapter. Fall back to documented terminal colors for missing/bad data; never invoke theme commands or change caches. Both Bash and native PowerShell share this controller; Windows config destinations remain unchanged.
- Make Now/Midday labels compact, use two spaces after nonempty weather icons, and one between current condition and temperature. Keep supporting labels aligned, hourly structure, display-cell wrapping, and widget-template spacing.
- Preserve shared renderer defaults and JSON/scalar/daylight/stock bytes. Cover color policies, ANSI/tmux restoration, native Termux 40/80/120-column PTYs, palette replacement and malformed snapshots with isolated roots. Native Windows PowerShell 5.1/7 and actual font appearance remain pending acceptance.
- Synchronize the weather guide, README and command reference. Preserve prior work; no provider calls, installation, theme refresh, live server reload, commit or push.

### Theme and spacing verification

- Weather suite: 36 tests, 35 passed and the unavailable native PowerShell case skipped. Named palette changes, once-per-render reads, explicit hex/index values, mixed TOML arrays, invalid colors, bounded/malformed/missing snapshots, payload-link refusal, plain/data bypass and exact icon spacing passed. Existing native tmux widget escaping and foreground/background restoration passed.
- Shared resource/presentation suite: all 12 tests passed, including unchanged default label alignment and compact-label support.
- After extending native PTY assertions for icon-enabled summary and hourly rows, the focused PTY case passed again at 40/80/120 columns. It covers compact Now/Midday rows, the two-space icon gap, automatic color, help, widgets, wrapping and progress/data separation. Actual font rasterization remains owner acceptance.
- Read-only effective-config inspection confirms the repository config is selected and the published Catppuccin Mocha palette supplies blue `#89b4fa` and muted `#585b70`. No theme publication is needed to use these defaults.
- Git whitespace checks, including touched untracked weather sources, passed; all 213 relative documentation file-link targets checked in the changed documentation resolve.

Native Windows PowerShell 5.1/7 terminal acceptance remains pending. No weather/location provider calls, installation, live reload, theme publication, commit or push occurred. Prior-session and unrelated checkout changes were preserved.


## Restore aligned weather output

**Status: Implemented and verified.** Owner requested restoration of the earlier aligned layout and a single space between weather icons and conditions.

- Restore ten-character aligned Now/Midday label columns; use one space after each nonempty current, midday and hourly icon. Disabled/empty icons leave no reserved gap.
- Remove the compact-label override and the unused shared-renderer label-width parameter. Preserve theme color names, literal hex/index overrides, temperature thresholds, hourly structure and widget templates.
- Update exact spacing assertions, native 40/80/120-column PTY coverage and current documentation. The preceding compact-layout verification is historical; this follow-up supersedes its spacing behavior.
- Run weather and shared-renderer suites sequentially, whitespace checks and relative documentation-link checks. Both shell entrypoints retain the same controller; unavailable native PowerShell and actual font appearance remain pending acceptance.

### Aligned-layout verification

- Weather suite: 36 tests, 35 passed and native PowerShell skipped because unavailable. Exact aligned labels and single-space icon gaps passed with icons enabled, disabled and empty; native Termux PTYs checked current/midday/hourly views and wrapping at 40/80/120 columns. Theme colors, literal overrides, widgets and machine-output regression checks passed.
- Shared resource/presentation suite: all 12 tests passed. The original fixed label-column behavior is restored.
- Whitespace checks passed for tracked changes and touched untracked sources; all 185 relative file-link targets in this follow-up's changed documentation resolve. Read-only fixture output confirmed the restored layout.

Existing unrelated work was preserved. No live provider requests, installation, theme refresh, tmux reload, commit or push occurred. Native Windows PowerShell and actual font appearance remain pending acceptance.


## Text styles, variable bands and widget directives

**Status: Implemented and verified with isolated fixtures and native Termux terminals.** Owner approved shared style expressions, N thresholds with N+1 styles, and manual widget styling whenever directives are present.

- Parse one foreground plus bold, italic, underline, dim and reverse attributes; support b/i/u/d aliases and standard bright color variants independently of bold. Preserve current owner thresholds, config formatting and aligned output.
- Permit any count of finite increasing thresholds with one additional style, including zero cutoffs/one style. Retain unit conversion and existing cutoff inclusivity. Make test scales explicit rather than inheriting owner-edited bands; the prior boundary test was confirmed failing against the owner's custom thresholds before this change.
- Parse inert widget tokens once before cache/provider work. Add icon_color, temp_color, reset and style expressions. Accumulate attributes and replace foregrounds; directives select manual mode, while directive-free templates retain automatic field styling. Keep escaped braces, data fields and provider literals inert.
- Share normalized styles across ANSI and tmux rendering; keep plain/data paths undecorated, lazy palette reads, tmux literal escaping and incoming style restoration. Both Bash and native PowerShell use the same implementation; destinations remain unchanged.
- Synchronize help, four-shell completion descriptions, configuration examples and documentation. Verify focused suites, private tmux attribute/reset rendering and native Termux PTYs at 40/80/120 columns. Native Windows PowerShell and actual font attribute appearance remain pending acceptance.


### Text-style verification

- Weather suite: 41 tests, 40 passed and the unavailable native PowerShell case skipped. Coverage includes style expressions/aliases/bright variants, invalid tokens, zero/one/many cutoffs, integer/decimal boundaries and conversion, widget preflight before cache/provider access, accumulation/reset, manual-versus-automatic mode, escaped braces, inert provider text, plain/data bypass and human span isolation.
- Native private tmux clients at 40/80/120 columns verified bold, dim, italic, underline and reverse plus restoration of incoming foreground/background/attributes. The test server explicitly uses tmux-256color: its prior screen-256color default rendered italics as standout. No live server configuration changed.
- Shared resource/presentation suite: 12 tests passed. After expanding the native PTY case, its focused rerun passed at 40/80/120 columns with all text attributes, bright numeric fallback, manual reset and disabled-color output, alongside existing help/views/progress checks.
- All four completion artifacts match their generators; Bash/Zsh/Fish syntax checks passed. Changed Zsh/Fish/PowerShell descriptions were regenerated after verifying existing artifacts against the prior generator. Bash required no content change. Native PowerShell engine/terminal acceptance remains pending.
- All 217 relative file-link targets in changed documentation resolve, and Git whitespace checks passed. Read-only inspection confirms the owner's thresholds [32, 45, 65, 80, 95], color-only styles and original widget remain selected; changes to the config are explanatory comments only beyond the pre-existing owner edits.

No live weather/location providers, installation, theme refresh, live tmux reload, commit or push occurred. The concurrent Yazi edit was preserved. Actual terminal/font rasterization and native Windows PowerShell 5.1/7 remain separate acceptance checks.


## Help banner and short flags

**Status: Implemented and verified with isolated fixtures and native Termux terminals.** Owner approved the exact two-line artwork, theme blue-to-cyan gradient, icon-prefixed help title and expanded short aliases.

- Render the authored artwork only for main/completion help. Use the published blue/cyan endpoints and fixed RGB fallbacks, with one lazy palette snapshot per colored help render. Plain help preserves artwork, title icons obey icon controls, and help bypasses weather config/providers.
- Centralize all 17 aliases beside the option metadata; use them for parsing, help labels and Bash/Zsh/Fish/PowerShell completions. Preserve grouped/attached argparse behavior, bare stock tokens, data bytes and native wrappers. Completion help accepts -h.
- Make PowerShell completion contexts and prefix matching case-sensitive; keep filename/value completion equivalent for aliases. Regenerate the four artifacts only after checking their prior-generator agreement and saved fingerprints.
- Update the weather guide, README, command/platform references and testing guidance. Check exact help at 40/80/120 columns, gradient/control behavior, every alias, mocked stock/data modes, available native completions and actual Zsh/FZF-tab insertion. Native Windows PowerShell remains pending where unavailable.
- Preserve prior work and owner config edits. No live provider calls, completion installation, shell reload, theme publication or live tmux changes.

### Help and alias verification

- Weather suite: 43 tests, 42 passed and native PowerShell skipped because unavailable. Exact artwork, theme gradient endpoints and interpolation, fallback colors, one palette read, plain/icon controls and help bypassing weather config/providers passed. Every alias matches its long form, including grouped/attached arguments and case-sensitive pairs; machine outputs remain undecorated.
- Native Termux PTYs passed at 40/80/120 columns, including main and completion help. Bash/Fish value completions and actual Zsh/FZF-tab insertion passed, including `-g temperature`. PowerShell completion generation includes case-sensitive contexts and prefixes; native Windows PowerShell 5.1/7 acceptance remains pending.
- Shared resource/presentation suite: all 12 tests passed. All four completion artifacts match their generators, Bash/Zsh/Fish syntax checks passed, all 217 relative Markdown file-link targets resolve, and Git whitespace checks passed. Provider-free help inspection confirmed the exact artwork and icon-prefixed title.

Prior work and concurrent Yazi edits were preserved. No live weather/location requests, completion installation, shell reload, theme publication, live tmux changes, commit or push occurred. Actual font rasterization remains owner acceptance.


## Feels-like styling, detail icons and current layout

**Status: Implemented and verified with isolated fixtures and native Termux terminals.** Owner approved `{feel_color}`, five icon fields, downwind arrows in widgets and human rows, and separate Now/Condition rows.

- Use the existing temperature-scale style resolver for `{feel_color}`, preserving unit conversion, thresholds, attributes, manual-mode accumulation/reset, plain bypass and ANSI/tmux restoration.
- Add wind_icon, sunrise_icon, sunset_icon, humidity_icon and precip_icon to the shared field vocabulary and four-shell completions. Fixed glyphs contain no spacing; human rows insert one space, respect icon controls and retain textual values. Wind uses valid degrees first, compass fallback and eight downwind arrows; unknown direction is empty.
- Keep ten-character alignment; Now contains icon and temperature, followed by Condition. Preserve forecast layout, owner configuration and unrelated edits. Update help and current documentation; regenerate completions only after checking their existing content.
- Verify style bands/boundaries/conversion, missing data, arrow sectors/fallbacks, exact glyphs, query/completion surfaces and native Termux PTYs at 40/80/120 columns. Run weather/resource suites sequentially with isolated roots. Native Windows PowerShell and actual font rendering remain pending acceptance.
- No live provider requests, installation, shell reload, theme publication, commit or push.

### Detail-icon and feels-like verification

- Weather suite: 45 tests, 44 passed and native PowerShell skipped because unavailable. Feels-like band selection, boundaries, conversion, missing values, style accumulation/reset and plain/ANSI/tmux output passed. Arrow tests cover all compass points, degree precedence, rounding boundaries and invalid-direction fallback. Exact glyph fields, scalar output, icon disabling and missing astronomy passed.
- Native Termux PTYs verified default/current/hourly views and the new icon rows at 40/80/120 columns. Long Unicode conditions use the existing display-cell-aware span renderer after a focused check caught character-count wrapping overflow. Forecast layout remains unchanged.
- Shared resource/presentation suite: all 12 tests passed. Four completion artifacts match their generator; Bash/Zsh/Fish syntax and native completion checks passed. All 217 relative Markdown file-link targets resolve, and Git whitespace checks passed.
- The owner's wttr configuration hash is unchanged from the start of this task. Prior and unrelated changes remain preserved. No provider requests, completion installation, live reload or publication occurred. Native Windows PowerShell 5.1/7 and actual font rasterization remain pending acceptance.


## Configurable row spacing and named icon styles

**Status: Implemented and verified with isolated fixtures and native Termux terminals.** Owner approved a default three-space label gap, configurable named detail glyphs/styles and a location icon beside the city heading.

- Add label_gap (integer 1–8, default 3), retaining a ten-character minimum column widened for enabled longer labels across the weather view. Reuse shared span wrapping with optional label-width/gap arguments and heading spans; other commands retain their existing defaults.
- Add named location/sunrise/sunset/humidity/precip glyph entries and location/sunrise/sunset/humidity/precip/wind style entries to existing icons/icon_colors tables. Use current theme defaults, existing style syntax and older-config fallbacks. Preserve the owner's widget, temperature scale and condition settings.
- Add location_icon to shared fields/completions; automatically style named widget icons unless manual mode is selected. Add six named color directives with existing accumulation/reset and plain/ANSI/tmux behavior. Human icons reset before values; the city retains heading style.
- Verify configurable spacing, optional longer labels, wide Unicode wrapping, empty/disabled icons, glyph/style overrides, one palette snapshot, theme replacement/fallbacks, scalar/completion behavior and 40/80/120-column native Termux views. Run weather/shared-renderer suites sequentially; preserve native Windows pending acceptance.
- Synchronize help/config/docs and regenerate completions after verifying prior contents. No providers, installation, live reload, theme publication, commit or push.

### Spacing and named-style verification

- Weather suite: 47 tests, 46 passed and unavailable native PowerShell skipped. Named glyph/style overrides, automatic/manual widgets, six named directives, plain/ANSI/tmux rendering, reset isolation, palette replacement/fallbacks and one snapshot per render passed. Query/completion checks include location_icon and unchanged location text.
- Native Termux PTYs passed at 40/80/120 columns for current/default/hourly output, including the colored location heading and wider aligned rows. Isolated checks cover custom gaps 1/3/8, optional longer attribution labels, Unicode heading/value wrapping, empty/disabled icons, old config defaults and invalid gaps/styles.
- Shared resource/presentation suite: all 13 tests passed, including unchanged default detail spacing, custom cell-width columns, continuation alignment and sanitized independently styled headings.
- Four completion artifacts match their generators; Bash/Zsh/Fish syntax checks passed. All 229 relative Markdown file-link targets resolve, and Git whitespace checks passed. Configuration additions preserve the owner's widget template, temperature thresholds/styles and condition mappings.
- No live provider requests, completion installation, shell reload, theme publication, commit or push occurred. Concurrent unrelated checkout edits remain preserved. Actual font rasterization and native Windows PowerShell 5.1/7 remain pending acceptance.


## Windows current city

**Implemented.** Native Windows exposes the on-demand `dots location` command and uses its city in foreground weather refreshes. Cache successful fixes, share the cache between shells, and retain the last successful city if acquisition fails. Background weather reads only a sufficiently recent cached location. Keep the existing wttr menu and configuration: this command prints a scalar, and `default_location` already provides a persistent override. The root README needs no change because installation and first commands are the same. See [usage and data flow](../docs/wttr.md#current-city-on-windows).

A live Windows fix, city lookup, and wttr.in weather refresh succeeded. Windows PowerShell 5.1 and PowerShell 7.7 RC each read the matching location from `dots location`, `wttr`, and `dots wttr`. All 12 isolated Windows provider tests passed. On WSL, 49 of 51 weather tests passed with two optional checks skipped. The installed FZF-tab interaction timed out on both the baseline and the updated checkout. The Termux helper's normalized JSON and warm-cache checks passed under WSL with Bash 5.3. Across the helper and shell suites, five scalar/template checks and three completion checks failed on this host.

## Unpadded solar hours and trailing detail icons

**Status: Implemented and verified with isolated fixtures and native Termux terminals.** Owner approved removing leading solar-hour zeros everywhere in display fields and moving the five detail icons after human row values.

- Strip the leading hour zero only from validated sunrise/sunset display fields. Preserve minutes, AM/PM, noon/midnight, raw JSON, cached data, astronomy validation and daylight boundaries. Widgets and scalar queries use the same normalized fields.
- Place humidity/wind/precipitation/sunrise/sunset icons after values with one separating space. Preserve configured glyphs/styles, label alignment, heading location icon and condition-icon placement. Empty/disabled icons add no separator; unavailable solar values retain their trailing icons. Widget templates retain their authored placement.
- Update current documentation and exact layout/reset assertions; test padded/unpadded hours, noon/midnight, missing/invalid astronomy, query/widget values, raw/cache preservation and direction arrows without compass text. Run weather/resource suites sequentially with isolated fixtures and native Termux layouts at 40/80/120 columns. Native Windows acceptance remains pending where unavailable.
- Preserve configuration and unrelated work; no provider calls, installation, live reload, commit or push.

### Solar-hour and trailing-icon verification

- Weather suite: 49 tests, 48 passed and unavailable native PowerShell skipped. Padded/unpadded solar hours, noon/midnight, minute preservation, invalid/missing astronomy, widget/scalar values, unchanged raw JSON/cache data and daylight boundaries passed. Trailing icons retain configured styles and reset correctly; disabled/empty icons and wind bearings without compass text have no extra separator.
- Native Termux terminal views passed at 40/80/120 columns with the updated icon order and solar-hour formatting. Location and condition icons retain their positions; widget templates retain their authored icon placement.
- Shared resource/presentation suite: all 13 tests passed. All four unchanged completion artifacts match their generators, 229 relative Markdown file-link targets resolve, and Git whitespace checks passed.
- Focused checks initially exposed owner-edited glyph/style values inherited by fixtures. Named detail icons/styles and label gaps now use explicit temporary fixture values, like the existing temperature-scale fixtures. The live owner configuration was preserved.
- No live providers, installation, reload, commit or push occurred. Native Windows PowerShell 5.1/7 and actual font rasterization remain separate pending acceptance checks.
