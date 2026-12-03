# Tmux quota and status spacing

The original Termux release added weekly Codex quota before right-aligned Gitmux, removed the leading Gitmux divider, limited Git stale markers to failures, reduced battery padding and styled prefix text. These changes were verified and activated on Termux. The [client-presence follow-up](#quota-while-a-codex-client-exists) tracks the new visibility rule.

## Accepted behavior

- Quota uses `aistat usage codex`, the single active account and `seven_day.remaining_percent`. A live same-user Codex client enables display and acquisition on local tmux servers. Missing aistat or disabled settings hide it.
- Refresh every 90 seconds in a bounded 15-second detached worker, sharing the existing widget cache across clients. Retain failures with a trailing `~` for 300 seconds, then muted `?%`. No jq, daemon, direct credential parsing, account switching or automatic dependency installation.
- Configured Codex icon and whole remaining percentage are bold. Theme green applies at 50%, yellow at 25%, orange at 10%, and red below 10%. Timing, thresholds, icon, span styles, padding, width/alignment and component placement use existing Config ownership and publication.
- Main right order is quota, Gitmux, indicators. Preserve explicit layout overrides, native window scrolling/ranges and plain spacing without orphan dividers. Termux uses its second row; Linux/WSL use the main row. Native Windows has no tmux consumer; Config stays shared with PowerShell.
- Reuse [presentation acceptance](../docs/presentation.md#acceptance-gate), existing Config menus and directory-managed tmux installation. Configuration assessment: add consumed quota controls. Menu assessment: existing Config browser suffices. No public command route or installer dependency change. Theme/configuration maintenance own this feature; existing Codex detection remains observational.

## Quota while a Codex client exists

Weekly quota follows same-user Codex clients across local tmux servers. Interactive, remote-connected, headless, background and suspended clients count. The last client's exit hides the widget and its separator on the next status refresh, including when an app-server is still running. Foreground detection continues to drive window markers and alerts.

Use the existing quota controls and Config menu. The existing POSIX and native PowerShell launchers already cover explicit usage. The change affects widget visibility only, so installation and the root README need no updates. Native Windows has no tmux destination. Native Linux and WSL visual verification remain pending.

Termux verification on 2026-12-02 passed all 16 quota, 11 process-status and 12 layout checks. Two private tmux servers showed quota for a client outside both servers and hid it when only the app-server remained. The fixtures checked provider calls, foreground markers and separator placement at 40, 80 and 120 columns. Across 12 alternating samples per version on the live socket, median status-helper time was 28.85 ms before the change and 28.72 ms after it.

All 35 alert and alert-type checks passed. Two broader attention-style assertions for alert overflow and menu label styling also failed on the unchanged baseline `e9d1c8de`.

Retained transaction `ba39832497ae44a38df5addce49ac25b` published the quota rule in generation `g.15c1dd8ace824a6f8da1fbf43b841448`. A read-only attachment to the existing Termux session rendered 97% remaining in the 66-column lower status row. The original client, session, window and pane identities were verified after detaching.

## Server-wide quota and repository host position

The earlier quota rule used the socket-wide foreground inventory. Its verification is recorded below. The Git component owns the automatic host icon and follows each client's active pane. Keep session badge overrides, the repository icon visibility control, literal Git names, and quota/Git separator preferences. Verify detached sessions, independent servers, narrow clients, custom layout publication and sustained streaming redraws before the approved live refresh. The existing Config menu, installer and command interfaces cover these changes. The root README needs no update because its setup and navigation are unaffected.

Verification on Termux covered detached sessions, independent sockets, foreground suspension/resume, host changes, custom session badges, width clipping and provider coalescing. All 16 quota tests passed. Private streaming checks sampled 40, 70, 80 and 120 columns. The final settled run passed at every width. Earlier runs under concurrent load produced partial redraws. The published layout skips empty formatting spans, expands each styled window marker once and checks Git presence once for the default divider and Git segment. Native Linux and WSL visual acceptance remains pending.

The final approved visual refresh published `g.e87bfd1742e44bd0a45b46674865a4ba`. The running client was 53 columns wide at verification. The live formats matched publication, with the same server, bindings, hooks and Catppuccin Mocha palette. The Yazi notification failed, leaving the overall refresh marked pending.

## Acceptance and delivery

These checks cover the original widget and spacing implementation.

- [x] Isolated provider/cache cases: active-account selection, weekly selection, zero, thresholds, malformed data, timeout, identity drift, concurrency, retention and recovery.
- [x] Private tmux rendering at 40/80/120 columns: visibility, right alignment, colors/attributes, padding, mode indicators, overflow, custom placement and repeated reloads.
- [x] Config inheritance, validation, discovery/completion, style publication and refresh checks; measured warm rendering. The unrelated discovery round-trip baseline failure is recorded below.
- [x] Canonical docs and README updated; available Wiki rebuilt/checked; links and diff checked.
- Native Linux/WSL visuals and PowerShell 5.1/7 remain pending unless separately exercised. No live aistat acquisition, theme publication, tmux reload, commit or push is part of this implementation.

## Verification evidence

Termux evidence, 2026-11-17, uses owned homes/config/cache/state, synthetic aistat accounts and private tmux sockets. Logs are retained locally at `/data/data/com.termux/files/usr/tmp/dots-quota-checks-djprlb0w`.

| Checks | Result |
| --- | --- |
| `tools/test_tmux_quota.py` | 10 pass; cached in-process render maximum 1.51 ms over ten samples; eight simultaneous callers invoke the fake provider once. |
| `tools/test_tmux_widgets.py` | 20 pass, including failure-only Git markers and independent host metadata. |
| `tools/test_style_config.py`, `tools/test_config_values.py` | 9 and 18 pass. |
| `tools/test_config_layout.py` | Initial six checks pass; all three final `Layout` cases pass, including saved legacy defaults and hidden custom components without orphan dividers. |
| `tools/test_tmux_status.py` | 18 pass across the full run and corrected prefix-color rerun; one optional upstream battery-source check skipped. |
| `tools/test_gitmux.py` | All 12 cases pass across the full run and focused reruns, including all palettes/Bash and Python renderers. Updated old divider/prefix expectations; the timeout fixture now stalls the actual provider and restores one-second polling after reload. |
| `tools/test_config_completion.py` | Five pass, including native Bash/Zsh/Fish insertion and FZF-tab. |
| `tools/test_config_live.py` | 13 pass, including quota save/reset, preference publication and unchanged palette bytes. |
| `tools/test_config_discovery.py` | Ten pass. `test_canonical_control_and_style_roundtrip` raises `KeyError: formatting`; the identical failure reproduces from a temporary archive of committed baseline `5d5fca2eeb3ce4fb1d1aa7126e697491fe9c0dcc`. Its old popup-storage assertion is outside this change. |
| Documentation | Local Wiki rebuilt and healthy; relative Markdown links and source/Wiki whitespace checks pass. |

The original widget used directory-managed tmux installation, the Config menu, snapshot publication and foreground Codex detection. There is no public command/completion route to add, no new Windows app destination and no optional package installation. Native PowerShell still shares the configuration implementation; its runtime acceptance remains pending. During implementation verification, the installed live aistat provider was not invoked, and live credentials and cache were not used as test fixtures.

## Authorized live activation

On 2026-11-17 the owner requested theme and tmux refresh. `dots theme refresh -v` regenerated the selected Catppuccin Mocha theme as `g.wH7LIBKX`, published it through the theme journal and reloaded Termux settings. The current server then explicitly sourced the linked base tmux configuration and refreshed its attached 66-column client; theme-only notification does not define newly added base options.

Live checks confirm two rows, quota/Gitmux/indicator order, no leading Gitmux divider, empty battery `after` padding, the retained `PRFX` label and prefix foreground `#101019` on accent `#cba6f7`. The quota worker acquired a valid 78% weekly remaining reading with no failure flag. This is live Termux activation evidence, separate from the isolated test results above. Kitty reload and Yazi notification were unavailable; no unrelated application was launched. No commit or push was performed.

## Quota-to-Gitmux separator follow-up

Implemented: a configurable `·` between visible, adjacent quota and Gitmux components, using theme `muted` (updated from `lighter_background` on 2026-11-18). `formatting.apps.tmux.codex_usage.git_separator` defaults to `" ·"` (Gitmux supplies the following padding); `colors.apps.tmux.codex_usage.git_separator` owns foreground/background/attributes. Empty text hides it. Row background, right alignment, hidden-widget behavior and custom placement are preserved; Git's budget includes the separator width. Existing Config menus, completion and shared precedence own these controls; no new command, installer dependency or Windows tmux destination is needed. Native Linux/WSL and PowerShell runtime acceptance remain separate.

2026-11-18 verification: all 10 quota checks pass, including private tmux captures at 40/80/120 columns with the separator in theme `muted`, unchanged spacing/background/weight and hidden-Git behavior. Config saved the shared foreground preference and notified the verified live tmux server; its owned separator option contains `#585b70`, matching the active palette's muted role. The existing Codex icon preference remains intact. No configuration integration change needed beyond the requested value in the existing consumer-backed control; no README change needed because setup and navigation are unaffected.

Original verification before the 2026-11-18 color change: all 14 focused checks passed, including ten quota cases with 40/80/120-column separator color/spacing and hidden-Git behavior, three layout cases including empty/reordered separators, and quota Config publication with text/color overrides. Evidence: `/data/data/com.termux/files/usr/tmp/dots-quota-separator-lmckd4eh`. Live Config refresh transaction `24e86f0b47e34d8a92ac71a6ba4ef536` published `g.7196e25155e341ffaa95c1118b6cfdf4`, preserving Catppuccin Mocha. The current tmux server reloaded its base configuration; the separator resolves to `#313244`, the theme's `lighter_background`, with row background and normal weight. Shared refresh is pending only for the unrelated Yazi notification. Canonical docs and the local Wiki were updated; no commit or push was made.

## Remaining battery padding

The owner requested removing one further space after the battery percentage. The existing `formatting.apps.tmux.battery.width` preference is now 3 instead of 4, retaining the stale-marker cell and outside margin. The existing default-padding check covers one/two/three-digit and unknown values with equal fresh/stale widths; generic visual fixtures retain their explicit four-cell baseline. Both affected padding/style checks pass, including private rendering at 40/48/80/120 columns. No new controls, menu, command, installer or platform behavior are needed. No README change needed: this appearance preference belongs in the tmux topic guide.

Config transaction `34282618a9b344e48c182bc5e5d5ee25` saved the preference; publication `efea1a497c20478682a3662be319babc` produced `g.1e88f70c981c4ea9a30e5d1dae011aa1`. Tmux was notified and its attached client refreshed. Live read-only rendering of the cached 79% reading confirms one trailing widget space. The unrelated Yazi notification remains unavailable. Canonical tmux docs and the local Wiki were updated; links and whitespace checks pass.

## Standalone terminal widget

**Implemented.** `codex-usage` prints the active account's weekly quota from a shell, including outside tmux. It shares the status widget's parser, span layout, cache identity, refresh reservation and stale retention. A cache miss starts or joins one bounded worker. An explicit request can use Go’s install directory when PATH omits it. See the [terminal and tmux usage guide](../docs/tmux.md#codex-weekly-quota).

Core setup owns the POSIX and native PowerShell launchers. The standalone utility grammar supplies `--help` and `-h` to the six completion adapters. The command-maintenance skill owns this entry point. No configuration integration change needed because both displays read the existing published widget preferences. A one-line result needs no menu. No README change needed because setup and first-command navigation already cover core utilities.

On Termux, the isolated quota suite covers terminal colors and plain text, configured glyphs and padding, a cold first call, stale expiry, zero, timeout, and five shell callers joining one tmux request. Private tmux clients exercise the automatic status line at 40/80/120 columns. Core setup fixtures cover scoped install/repeat/uninstall and Windows shim planning. Native Windows PowerShell 5.1/7 process, locking and terminal rendering and native Linux/WSL shell runs remain pending.
