# Codex Attention Maintenance

Native Windows uses `lib/dots/codex_attention_native.py` for same-user process
identity and protected storage under the existing attention root. The bridge's
private `context`/`pending` inspection and exact `ack-event` interface do not
establish pane visibility or focus. Keep those values unknown and preserve the
application-owned notifier; do not activate a worker, chain previous callbacks
or install hooks from source-test success. Run
`python3 -B tools/test_codex_attention_native.py` in owned roots for native ACL,
handle, SQLite and exact-event checks. Real hooks, trust, delivery and continuity
remain a separately reviewed acceptance stage.
The new private `pending`/`ack-event` operations refuse on POSIX before opening
SQLite. Do not replace that boundary with a `mode=ro` connection: reading a WAL
database can create a shared-memory sidecar. Existing POSIX event/acknowledgement
paths remain owned by their established tmux adapter.

The toast fields are exposed as `codex.alerts.{regular,finished,plan_ready}.toast.{fg,bg,position,short,bg_opacity,format}`
through the existing Config CLI/popup, retaining the native TOML owner. See
[toast configuration](../../docs/configuration.md#codex-warning-toast). Include
`tools/test_codex_toast_config.py` when changing these bindings. The sibling
`codex.alerts.{regular,finished,plan_ready}.vibrate.{duration,force,count}` controls bounded pulses; use
`tools/test_codex_vibration.py` for its native edits, finite helper and explicit
`dots debug alert` test. Keep read-only discovery/native edits separate from
worker activation and device delivery; never add device tests to curated suites.

Resolve the [Codex toast format](../../docs/themes.md#codex-attention-notifications) when the worker claims a confirmed event, including pending events from earlier workers. Verify exact compact labels without any location or excerpt, a confirmed Plan-ready label, and detailed text with the existing location and character limit. Keep `short` independent of text formatting. Check Finished inheritance, explicit Plan-ready overrides, fixed Pi and Claude Code labels and the fixed Debug test message. A Config save cannot replace an older worker.

Read the [implemented behavior and setup](../../docs/themes.md#codex-attention-notifications), [tracked preferences](../../config/tmux/codex-alerts.toml), [focused plan](../../plans/tmux-status-and-sessions.md#codex-attention-notifications-2026-10-28), managed-file guide, and testing guide before changing this integration.

## Harness activity and attention

Read the [tmux guide](../../docs/tmux.md#attention-and-status) for indicator precedence, the [current plan](../../plans/tmux-status-and-sessions.md#number-styles-and-status-icons-2026-12-20) for acceptance and the [attention skill](../../.codex/skills/dots-codex-attention/SKILL.md) for adjacent workflows. Keep one indicator group per window. Select its owner with `codex_attention.pane_rank`. Carry the same pane's harness, state, optional suffix and positive subagent count through window, tab and session views. Use `harness_indicators.py` for shared templates and glyphs. Verify a background terminal wait before applying its preset. Keep mode updates specific to Neovim editing a Codex prompt. Verify the editor PID and foreground Codex parent.

Keep presentation separate from delivery. A selected window flashes green for `tmux.indicators.finished.seconds` (default two seconds). A green background alert clears when an interactive client selects that window. Handle linked sessions, other clients and events arriving between ticks. A pending implementation prompt stays yellow through acknowledgement until resolved. An unanswered question keeps its red marker even when acknowledgement restores normal edges. Preserve event IDs, existing delivery claims, interrupted turns and expiry across worker replacement. Red takes priority over yellow, then green.

Stock Termux can report every attached client as focused. Under the conservative policy, selection controls green labels independently of the once-per-event Android delivery claim. Preserve the configured toast and vibration policy. Map tabs using live client TTYs and validated PID start times. Zero or one validated tab hides the upper strip, including overflow and undisplayed badges. This presentation gate must leave delivery and acknowledgement unchanged. Prefix a and the Harness alerts picker recheck the exact pane and thread.

Signal changed observations through the worker’s `refresh` function. It updates one numeric tmux revision per changed server. A forced `refresh-client -S` can interrupt the same pending provider repeatedly during one redraw. Keep Neovim mode updates local to the editor pane after the initial inventory.

The status helper stays read-only. Keep Android calls, hook execution, transcript scans and queue writes out of rendering. Idle or Ready alone cannot establish completion. All observational hooks return empty output and leave permission decisions to the host.

### Pi and Claude Code

Use `python3 -B tools/configure_harness_notifications.py` for a read-only preview. `--apply` uses one retained Store transaction. `--undo TRANSACTION` previews the inverse and `--apply` authorizes it. Preserve unrelated Claude settings and hook groups, linked-file ownership and Pi extension collisions. The Pi extension and Claude settings have separate application roots. Keep both independent of theme publication. Setup neither installs a harness nor grants trust.

`config/tmux/harness_events.py` validates socket identity, pane ancestry, process owner, PID start time, foreground process group and matching input and output terminal devices. Keep metadata private and bounded. Namespace sessions with opaque UUIDs. Never forward payload bodies, titles, prompts, tool arguments, transcript paths or message excerpts. Claude and Pi use fixed notification labels. Their lifecycle events drive the same worker queue as Codex.

Claude uses [observational hooks](https://code.claude.com/docs/en/hooks). Keep child completions out of the parent turn. Track subagent starts and stops by unique ID. A permission request for `ExitPlanMode` opens a yellow choice. Dismiss the choice when resolved, allowing a later ordinary completion. `StopFailure` and `Interrupt` retire the turn. Verify terminal ownership and reject redirected or known SDK callers. The hook payload does not conclusively distinguish a print-mode invocation with both streams attached to a terminal.

Pi requires `ctx.mode === "tui"`. Use the final `agent_before_settle` outcome with `agent_settled` and its abort flag. `agent_end` can be followed by retries. Check both handler orders for the Plan plugin's custom chooser. Limit Plan inspection to the in-memory `plan-mode-state` flags on the current branch. Track only running agent IDs using the subagents event bus. Ignore idle menus and queued agents. Clear subscriptions and pending timers on session shutdown.

Run `python3 -B tools/test_harness_notifications.py` in addition to the Codex suites. Use a private tmux socket, fixture-owned hooks and a synthetic Pi API. Verify the generated link, settings merge, drift refusal and undo. Check `tools/test_codex_editor.py` for editor ownership and mode changes. Keep real application trust, live CLI behavior and Android delivery as separate acceptance checks.

### Codex

For the optional [status title setup](../../docs/tmux.md#agent-rows), keep the final thread ID, use the existing transaction preview and run [dynamic row tests](../../docs/testing.md#dynamic-tmux-rows). PostCompact observes completed operations only. Preserve unrelated hooks, avoid transcript access and keep unredacted titles out of logs and saved state.

Codex's notify callback and observational hooks feed the bounded queue. Match a final terminal-title thread field to a foreground Codex process. Require a Waiting or Action Required title for input. Retire completed automatic approvals through PostToolUse before a later question reuses that title signal.

Check counts on fresh and reused agents with `tools/test_codex_plan_worker.py`. Codex can send child tool activity and a stop without a new start or prompt. Verify parent and child identity and compare UUIDv7 timestamps before inferring a new turn. Reject unregistered tools, stopped turns, future timestamps and older parent turns. A stale count can expire while a bounded registration remains available. Keep tool arguments and message bodies out of count state.

Inspect the final title field before treating a missing match as a stale client configuration. Codex 0.165.0 clips the UUID to 29 characters plus `...`; the bridge accepts this exact form only when full event/lifecycle identities resolve it uniquely. Include acknowledged/stopped records in collision checks and the incoming event in focus-at-receipt checks. Never use a shorter prefix or arbitrary title substring, and keep canonical UUIDs in snapshots and acknowledgement. Read-only probes must not record events or invoke Android tools.

Use the preview-first setup helper and existing Store transactions for personal configuration. Preserve unrelated TOML/comments, user hook handlers, previous notify commands and active Codex sessions. Do not commit personal configuration, runtime queues, excerpts or recovery data. Do not bypass Codex's `/hooks` trust review or silently restart its background server. After changing hook definitions, record the new trust requirement and show the concrete installed definitions through Codex's own UI.

Run `python3 -B tools/test_codex_alert_types.py -v`, `python3 -B tools/test_codex_alerts.py -v`, `python3 -B tools/test_codex_attention.py -v`, the existing Codex/status cases, and applicable transaction/connector checks sequentially. Fixtures own HOME, CODEX_HOME, XDG roots, procfs records, tmux sockets and Android stand-ins. Check exact label cells and attributes, focus at event receipt, acknowledgement, duplicates, multiple panes/clients/sockets, auto-approval resolution, stale snapshots, safe setup/undo and literal message arguments. Test native Windows refusal separately from portable Python logic. Native Linux/WSL visuals and actual Codex/Android events require separately recorded acceptance.

Update canonical behavior/configuration/safety/testing/platform docs with changes, then rebuild and check the existing wiki. Activation must retain source/runtime recovery, selectively update only owned formats, acknowledgement bindings and hook slots, and verify unchanged unrelated bindings and session/window identities. Use the [documentation](../../.codex/skills/dots-documentation-maintenance/SKILL.md) and [wiki](../../.codex/skills/dots-wiki-maintenance/SKILL.md) workflows.

Use harness attention for foreground harness windows. A native bell, activity or silence flag must not override a completion. Check that both Plan-ready edges inherit the label foreground, including custom colors. Red and green alerts retain theme `background` on their edges. Verify actual background flags before selection, including the optional session list and separate shell warnings. Keep confirmed question presence separate from unread attention. Acknowledgement restores normal edges and preserves an unanswered red `󰘥` (or the configured replacement or suffix) until resolution, leaving waiting, turn end or foreground disappearance.

For [status presets](../../docs/configuration.md#choose-a-status-icon), verify the configured identity or quota slice returns after each trigger. Check the idle glyph only for a verified Todo launch, including resumes. Keep automatic name suppression tied to a visible marker and preserve custom names. Check editor colors in all three Codex Ctrl+G presets. Missing or stale launch evidence must leave ordinary status intact.

In private client tests, leave the title at `Ready` and change only the visible Plan prompt. Check both characters of `R` and the run state together. Recheck the foreground owner, pane, thread, editor and client before reusing any layout. Keep the Braille title spinner and positive worker-reported child count together on the footer. Check that explicit Plan, Thinking and Working text takes priority over the window spinner. Exercise replacement and suffix waits during work, a blocked pane without a background wait, separate regular and finished text and Plan-ready decisions. Test weekly usage off in both footer presets with a second ordinary client. Use mock quota providers only.

Check the Codex count on the footer, borrowed session marker, regular window and upper Termux tab. Verify both color and weight on the digits and keep the first padding space with the footer icon. For the [Termux drawer](../../docs/termux.md#session-titles), accept a verified Action Required activity without a run state. Keep the separate buffer marker out of attention state and never use a thread name as identity.

For ordinary Codex idle, check `` for both named and unnamed threads, then verify distinct custom icons. Check that only the winning verified pane supplies the name flag and a background terminal wait shows one ``. Check normal-weight `light_foreground` on the selected window and `dark_foreground` elsewhere. Verify a single `▕▏` join and one marker when a singleton lends its marker to the project label. Check both space-aligned and middle-dot context percentages in the Plan footer. With that footer visible, use bold magenta for Working or Thinking. When all foreground Codex panes in a window are idle, the lower-row helper can emit `:plan` alongside `:idle`. Verify normal-weight magenta without dimming in both selected and background windows, including hidden singletons and idle prompts with blank rows beneath the footer. Check that `plan_idle` inherits the open icon, text and spacing. Verify the active and idle footer checks in both status and worker views. The published `tmux.indicators.plan.enabled` switch gates active and idle footer checks and implementation prompt detection. Compare cursor position inside tmux. Return only match flags, row numbers and identity metadata. Never export pane content, scan scrollback or enable verbose tmux logging during checks.

Require both a real Codex completion and a fresh implementation chooser in the matching pane before latching Plan-ready on the same event. Clear the yellow state when the verified chooser closes. Preserve event IDs, acknowledgement state, older snapshots and red > yellow > green priority when replacing a verified worker. Public commands use `codex.alerts.regular` for the legacy toast and vibration fields. Plan-ready has a yellow foreground and inherits each other Finished field until overridden. Verify input then completion on the same worker with `tools/test_codex_alerts.py`. Check the actual toast color arguments as well as the tmux labels. Test the three `tools/test_codex_plan_*.py` suites and mock `dots debug alert --type plan-ready`.
