# Tmux sessions, status and keys

The shipped tmux configuration integrates the Dots launcher, session browser and key reference. Loading that configuration is explicit; updating documentation never reloads a server.

## Browse sessions

`dots menu tmux sessions` (Prefix s) opens a themed project/session browser. Projects with open sessions appear first, then inactive projects, then other sessions. It discovers Git checkouts directly under `~/repos` plus Dots; [optional project paths](specification.md#session-browser-projects) add more. Enter switches the current client or creates a session for an inactive project; projects with several sessions open a submenu. **Alt-N** creates, **Alt-R** renames, **Alt-D** confirms deletion, **Alt-T** opens a new Termux tab attached to the selected session (Termux only), and **F1** lists actions. **Alt-H** opens the full shortcut reference; Escape or Alt-H returns to the same search. Escape goes back; Ctrl-C exits. Project rows use ``, with icons matching their names. Non-current project names with sessions use bold theme accent in both the list and preview; non-project session names use bold theme blue. Current names retain magenta emphasis. Empty-project names use `light_foreground`, normal-weight in the list and bold in the preview. The compact preview uses `battery · [1 session]` and `Project: 󰉋 ~/path`. Positive session totals use normal-weight theme orange for both current and non-current projects; zero stays red. The full `·  current` / `· current` marker uses bold theme `bright_green`. Window counts are green, and `N attached` is yellow when positive or muted when zero. Positive menu counts also use orange; `no session` stays muted. Managed workspaces follow their live pane projects and appear under the matching project; mixed workspaces remain separate entries. New sessions use `projectname-ID` (or `termux-ID` outside projects), without a name prompt. The preview keeps each session on one row and clips overflow at the right edge, including long names and paths. New Termux probes `termux-am`, falling back to the Termux-installed `am` when needed. `--print`, `--json` and redirected output remain read-only live-session listings. Use `--client CLIENT` when several clients share the invoking session. Native Windows reports tmux unavailability. See [session controls](commands.md#tmux-session-menu).

Dots progress bars use short-lived floating panes. Opening or closing one during a command such as `dots files repair` or `dots git publish` leaves your workspace projects and session name alone. Your own floating panes still count toward the workspace.

## Attention and status

Each window shows one compact indicator for a foreground Codex, Claude Code or Pi session. Codex uses `` by default. Claude Code and Pi use ``. Personal icons can identify each harness. A positive count beside it shows how many subagents are running for that pane. A short action such as **Planning metadata parsing** stays in Codex. Its `Thinking` state uses the same bold accent as `Working`.

| State | Example with shared defaults | Marker or alert color |
| --- | --- | --- |
| Codex idle or Ready, named or unnamed | `1 shell ` | Normal-weight `light_foreground` in the selected window and `dark_foreground` elsewhere |
| Codex idle in Plan mode, named or unnamed | `1 shell ` | Normal-weight `magenta` without dimming |
| Working or Thinking with two subagents | `1 shell  𝟸` | Bold `accent` |
| Working or Thinking in Plan mode | `1 shell ` | Bold `magenta` |
| Codex waiting for a background terminal | `1 shell ` | `accent` |
| Confirmed question or approval | `▏1 shell 󰘥 ▕` | Bold `bright_red` |
| Awaiting a decision to implement the plan | `▏1 shell 󰘥 ▕` | Bold `yellow`, including both edges |
| Other finished turn | `▏1 shell 󰄴 ▕` | Bold `bright_green` |
| Idle Codex session opened through Todo | `1 󰄴` | Its usual idle color |
| Codex Ctrl+G prompt editor in Normal mode | `1 shell 󰰔` | Configured Normal mode color |

A completion flashes green for two seconds if an interactive tmux client already has the window selected. A background completion stays green until a client selects that window. A Plan implementation prompt stays yellow until resolved, even after acknowledgement. A pending question keeps its red `󰘥` when acknowledgement restores the ordinary edges. **Prefix a** acknowledges the current pane. **Prefix s → F1 → Harness alerts** locates a specific session and pane.

The check, question, editor, ``, ``, `` and [usage slice](#harness-usage-slices) icons extend past one cell in some Nerd Fonts. Both base tmux rows keep a blank cell in the icon’s style so its right edge stays visible. When a harness marker ends with one of these icons, a nonbreaking space keeps the cell in the icon’s color even after you switch windows. The same cell separates the icon from a wait symbol, question mark or subagent count. The quota widget reuses the first space of its configured gap. You can save the icons in Dots Config without trailing spaces.

In a split window, a confirmed question or approval takes priority over a Plan decision, then an ordinary completion. Next come Codex prompt editing in Neovim, active Plan work, Working, Thinking, waiting, idle Plan and ordinary idle. Ties favor the active pane. The icon and count belong to the same pane. A verified background wait replaces the spinner with ``. Choose a [status preset](configuration.md#choose-a-status-icon) separately for each trigger, including the original question and wait suffixes.

Named and unnamed idle threads both show `` by default. You can choose separate [status icons](configuration.md#choose-a-status-icon) for each. Dots recognizes names from the `thread` or `thread-title` field of the [Codex terminal title](#agent-rows). The window marker works without the optional bottom rows. Choose `harness` for `tmux.indicators.open.icon_mode` to keep the quota slice while idle.

A Codex session [launched or resumed through Todo](todo.md) returns to a check in its idle color after the green flash. Working shows the active marker. A visible marker takes the place of the automatic Todo window name. Custom names stay intact. Ctrl+G switches the Codex marker to the current Neovim mode icon and color. You can also use one edit icon or keep the harness icon in the mode color.

The [attention bridge](themes.md#codex-attention-notifications) also shows activity on other Termux tabs. The separate `▏ N▕` badge counts alerting sessions displayed by no tab. Its icon and the weekly quota widget still use the shared Codex icon. The upper strip hides all numbers, badges and overflow with at most one validated Termux app tab. Lower-row alerts and delivery continue. Stock Termux cannot reliably report which Android tab you see. The default policy attempts a toast and vibration once per event independently of the window selection that clears a green label.

Codex counts require the [hook setup](themes.md#codex-attention-notifications) and a session that has loaded the subagent hooks. The number counts distinct subagents currently working. When Codex reuses an idle subagent, it can skip the start and prompt hooks. In that case the count returns after the child’s first completed tool call with a verifiably newer turn ID. A reply without a tool call can finish before any activity is visible. Sending a message alone does not increment the count.

The count clears when the child stops, the parent finishes or the child has had no signal for 30 minutes. Dots remembers recent subagent IDs separately, so a longer pause between assignments does not by itself prevent a new count.

### Enable Pi and Claude Code

From the Dots checkout, preview the two observers, then apply the reviewed changes.

```sh
python3 -B tools/configure_harness_notifications.py
python3 -B tools/configure_harness_notifications.py --apply
```

The helper links `dots-pi.ts` under `${PI_CODING_AGENT_DIR:-~/.pi/agent}/extensions` and adds observer commands to `${CLAUDE_CONFIG_DIR:-~/.claude}/settings.json`. It preserves other Claude settings and hook handlers. Keep the transaction ID. Preview rollback with `python3 -B tools/configure_harness_notifications.py --undo TRANSACTION` and append `--apply` to restore the previous files. Dots checks for changes since setup before restoring.

Use Pi's `/reload` or open a new session. The Pi observer requires the interactive TUI. It reads Plan flags from `@narumitw/pi-plan-mode` and running agent IDs from `@tintinweb/pi-subagents` when available. In Claude Code, review the hooks in `/hooks` and start a new interactive session. The observers require the foreground process and pane terminal to match. They pass fixed notification labels to the existing worker and leave permission decisions to the harness. Native Windows has no tmux observer.

### Status rows

The session and window labels meet at `▕▏`, as in `▏dots▕▏1▕▏2 ▕▏3▕`. The `▏` and `▕` edges normally use the theme’s `background` as their foreground, including the first glyph on a row. While **Implement this plan?** is pending, both edges take the label’s Plan-ready color. Red questions and green completions keep the ordinary edge foreground. Each edge keeps its section’s fill.

The [padding controls](configuration.md#tmux-status-dividers-and-padding) keep empty sides empty. Internal spaces and the extra cell after wide icons stay in place. The dots between quota and Git and between model and reasoning keep their own styles.

On Termux the upper row shows the clock, Termux tab numbers when there are multiple tabs, and the battery. The lower row shows tmux sessions and windows. Linux and WSL start with the session and window row. COPY, PRFX and ZOOM stay on the right.

The selected pane adds a left-aligned Git row in a worktree. A GitHub checkout might show `󰊤 main !1 ?2 +45-4`. Changing directories or switching windows removes the row outside Git. Set `tmux.git_row` to `false` for the earlier inline placement. Omitting Git from the visible component lists disables both placements. An existing local session override of tmux's status height takes precedence.

### Agent rows

The Dots client reserves space **below** the application for the focused agent and server summary. Both rows use the theme background. Each section and its padding use `dark_background`, like the top Termux bar. When Codex has focus, the single `R` badge starts the upper footer. The badge and run state follow the window marker color, including verified editor modes such as Insert. At 80 columns the compact layout can show

```text
▏R 1/2▕▏⠋ Working▕▏󰄬 3/7▕▏󰪤 94% 1.01M ↑65.1M ↓141K▕
▏ 31% 󰑐 1▕▏Astra 6.3 · xhigh▕▏Explore Codex tmux▕
```

Switch to a shell or another harness and the Codex badge moves to the bottom row. Its color follows weekly quota. When both sessions are idle the summary can read

```text
▏R 2▕▏󰄬 3/7▕▏󰪤 94%▕
```

With one agent open, the count disappears in both views. A working session starts with `▏R▕▏⠋ Working▕` and an idle one with `▏R▕▏Ready▕`. With two or more agents, the bold total counts foreground agent panes across this tmux server, including detached sessions. A linked pane counts once. A positive running count appears in bold accent before the slash. The focused task ratio appears beside the run state. The summary totals reported tasks across panes and skips a duplicate when only the focused pane reports tasks. Closing the last agent returns both lines to the application.

Weekly quota comes from the title when available. The existing [quota cache](#codex-weekly-quota) supplies a fallback. Both presets show input and output token counts independently. Each count appears only when positive. For example, with 420K input tokens and zero output tokens, the compact row shows `↑420K` alone. Narrow windows can move the visible counts to the lower row and shorten the thread name with an ellipsis.

In the compact preset, ` 31%` means the thread has used 31% of its context. The indicator stays hidden until usage exceeds 0%. It starts green and changes to yellow at 25%, orange at 50% and red at 75%. The separate `󰑐` indicator counts observed compactions, even when context usage is zero or unavailable. Both the icon and count use `light_foreground`, with only the count in bold.

Codex supplies title details. Claude Code and Pi can supply activity through their [observers](#enable-pi-and-claude-code). Claude's weekly cache can supply a reading when its harness icon uses [`slice`](#harness-usage-slices). Process-only matches for Claude Code, Pi, Copilot and Gemini show identity and contribute to the total. Missing fields stay absent. A session with unknown activity contributes to the total only. The summary can carry focused overflow at narrow widths. At eight terminal lines only one footer fits. Shorter terminals hide both.

Tmux has [one native status edge](https://man.openbsd.org/tmux.1#status-position). For the other edge, Dots runs a private display server per attachment with a single client of the ordinary workspace server. This adds a PTY and processes. The workspace keeps its own panes, copy mode, mouse targets and key bindings. On Termux, Dots verifies the original tab terminal against the client and launcher processes.

**Enable after updating Dots**

1. Run `dots config refresh` for the new visual defaults and use **Prefix q** in the workspace to load the row controller. A visual refresh alone does not launch workers.
2. Detach and reattach through `termux-bar`, the Bash/Zsh `t` helper or the session browser from outside tmux. New automatic Termux attachments also use the wrapper. A direct `tmux attach` keeps the native rows. Use `dots config set tmux.agents.enabled false` to bypass the wrapper on the next Dots attachment.
3. Codex only exposes fields that its terminal title supplies. To add the richer title and completed-compaction observer, first review the [notification setup](themes.md#codex-attention-notifications). From the Dots checkout, preview the combined change with

   ```sh
   python3 -B tools/configure_codex_notifications.py --status-title --dry-run
   ```

   This optional setup replaces `tui.terminal_title`, configures the Dots attention hooks and notify bridge, and preserves `tui.status_line`. The title may include a prompt-derived thread name and thread ID. To apply after review, replace `--dry-run` with `--apply`, retain the transaction ID for undo, review the hooks in Codex with `/hooks` and start or resume a Codex session. Counts start with observed events. No transcript is read.

Use [agent row settings](configuration.md#tmux-agent-rows) to change the preset, icons, colors and individual fields. After the badge and count, the `codex` preset keeps the title's wording and order subject to visible width. Disable `harness` and `counts` for just the title. Very long title layouts may be cut off by Codex itself. Keep the final thread ID intact for attention matching.

### Project headings and window numbers

In automatic workspaces the lower row follows the selected pane’s directory in each window. Dots sorts the **actual tmux windows** from parent to child. Within each directory, hidden names come first, then other names. Both sets use alphabetical order, with projects and ordinary directories together. Changing directory or selecting another pane can change the window number. The same window and pane stay selected. Alt+number, Prefix+number, next and previous follow the row.

For example, opening two windows in `home` gives `▏home▕▏1▕▏2▕`. A single leaf keeps its name beside its number. A directory gets a heading when several windows share it or when it has ordinary child windows. Projects start their own groups. Each heading selects the first window in its group.

```text
▏1 .config▕▏2 dots▕
▏home▕▏1▕▏.config▕▏2▕▏3▕▏4 dots▕
▏termux▕▏1▕▏2 home▕▏dots▕▏3▕▏4▕▏5 config▕▏6 nvim▕
▏dots▕▏1▕▏2▕▏3▕▏config▕▏4▕▏5▕
```

- A single window shows `home`, `dots` or `▏dots▕▏config▕`. A standalone indicator has its own edges, as in `▏dots▕▏▕`. Dots reserves space for it before shortening the name.
- Aliases share their resolved directory. Equal basenames get enough parent names to distinguish them. The Termux app directory `/data/data/com.termux` reads `termux`. Custom window names stay visible.
- The selected directory is bold blue on `selection`. The selected project is bold `hint` on `selection`, including while you work in a subdirectory. In `▏dots▕▏3▕▏4▕▏5 config▕`, selecting 5 highlights both `dots` and `config`.
- Inactive names use regular `muted` on `dark_background`. When you select a Git submodule, its open direct Git parent uses the active project foreground at regular weight on `lighter_background`. An ordinary ancestor or a separate nested repository gets no special treatment. Alerts take priority over the window’s text and fill colors.
- Windows in the same directory keep their relative order. **Alt+Shift+Left/Right** moves a window within that directory. Set `tmux.windows.order` to `manual` in Dots Config to keep your own order across directories. Separate runs of the same location then get their own labels. Set it back to `hierarchy` to sort again. A native bell, activity or silence flag can postpone a move until the alert clears.

The number before a project name identifies an attached session. With one attached Dots session and three windows, the row starts with `▏dots▕▏1▕▏2▕▏3▕`. Attach a second session for the same project and the labels become `1 dots` and `2 dots` in creation order. Detaching either session removes the number from the other label. Two tabs viewing the same session count once. Detached sessions remain available in the [session browser](#browse-sessions). Window indexes stay independent.

The same rule applies to sessions sharing an exact logical label outside a project. Automatic multi-project sessions keep their `multi-*` identity and picker grouping. Manually named and unmanaged sessions keep the ordinary list. Published window numbers use bold `cyan` on `selection_background` when selected and bold, dimmed `light_foreground` otherwise. Custom window names retain their window styles.

Foreground harness windows use their own attention state. Native tmux bells, activity and silence flags remain visible as red warnings on other windows. In the optional session list, a warning from a separate shell window can still turn the session label red.

Current Termux tab numbers use bold `bright_foreground` on `selection_background`. Other tabs use bold `dark_foreground` on `dark_background`, without dimming or underlining. PREFIX uses bold `darker_background` text on theme `accent`. COPY/ZOOM retain bold `darker_background` on green. The main configuration owns the layout and the generated theme supplies colors. A Nerd Font is needed for the icons. See [tmux theme integration](themes.md#tmux).

Gitmux prefixes the active pane’s branch with its remote host icon, including in multi-project sessions. The glyph uses the theme accent by default. With a GitHub remote, the Git segment reads `󰊤 main`; a local repository without a remote shows `main`. The icon uses optional `git-it` host discovery and a Nerd Font. Git and host metadata share the worktree cache. When space is tight, the branch takes priority over the host icon.

The Termux upper row has battery and a daylight-colored clock; Wi-Fi/data and all other device-status indicators are disabled. The clock uses theme yellow during daylight, blue at night and the default foreground when no retained sun schedule is usable. Its optional attached-client worker may refresh location quietly; ordinary background weather requests still use a configured default or cached city. No weather widget is enabled. See [retained widget readings](#retained-widget-readings) and [clock activation](wttr.md#termux-upper-row); the live server is not reloaded automatically.

## Keybinding reference

The shared config enables extended keys. On tmux 3.5 and newer it selects CSI-u encoding. On tmux 3.4, including WSL installations with that version, it uses tmux’s built-in encoding.

`dots menu tmux keys` and `dots-menu-tmux-keys` remain compatibility entries for `dots keys tmux`. Prefix → ? invokes `dots keys --browse` through `run-shell -b`, opening the compact category menu before the binding browser. FZF owns each popup. Escape/Ctrl-C closes the shortcut quietly; genuine failures remain visible. Direct CLI cancellation still returns 130. `--print` bypasses the picker. No binding is executed and no tmux server is started or reloaded. Existing shared tmux popup styling remains available to other popups; this picker uses the published FZF theme. See [tmux compatibility](keys.md#tmux-compatibility).

Key pickers show match counts inline on the right. The main/All prompt is
`󰌆 :`; a specific app uses `󰌆 APP:` and omits the repeated app name from rows.
**Alt-M** opens a compact mode chooser and preserves the binding search. A selected
mode hides its row field and appears in the prompt, such as `󰌆 zsh·viins:`.
Returning to all restores the mode column. App/mode/key columns align within
12/18/16-cell caps and shorten with `…`. Previews start at the left edge with
Keys, Action and Mode, using matching colors and no heading. `--mode` selects the initial
picker mode and remains an exact filter for print/JSON output.

The keys popup captures live Zsh bindings from its originating pane when Zsh is
at a prompt. Rows and previews show live/configured evidence; print/JSON coverage
notes explain when only the partial configuration reference is available.
Existing sessions can load the capture adapter without resetting their bindings;
see [live Zsh capture](keys.md#live-zsh-bindings-from-the-tmux-shortcut).

## Component preferences

Use Config's `tmux`, `formatting.tmux`, `colors.tmux` and `icons.tmux` branches. Fields inherit from the selected profile, its parents and shared defaults. Literal surrounds and text never execute tmux or shell formats. Null or unset fields inherit. False attributes and empty icons remain explicit. Config details and `dots config explain KEY` show the owner and source. The human `dots config list icons` view includes inherited activity glyphs. JSON and redirected listings retain declared values.

| Component | Controls and supported spans |
| --- | --- |
| Clock (Termux) | `tmux.clock.icon_mode`: `none` (default), `fixed`, `daylight`. Icons: `icons.tmux.clock.{fixed,day,night,unknown}`. `formatting.tmux.clock.format` is a strftime format. Independent `clock.icon`, `clock.text`, `clock.surround`, `clock.spacer` styles. |
| Termux tabs | `tabs.{active,inactive,alert}` base styles and `.number`, `.icon`, `.surround`, `.spacer`; generic span styles provide defaults. Before/after surrounds, alert surrounds, separator and marker spacer live under `formatting.tmux.tabs`. Zero/one-tab suppression includes all upper-row attention badges and overflow; current-client identity remains intact. |
| Battery (Termux) | `tmux.battery.critical`/`.low` are nullable percentage thresholds; null inherits the battery tool. When both are set, critical must be lower. `charging_style` is false by default. Icons use `icons.tmux.battery.{critical,low,normal,charging,unknown}`; absent icons inherit the provider. Icon/text colors and attributes are separate, including state overrides. Formatting provides surrounds, spacer and percentage slot width. The default `after` surround is empty and percentage `width` is 3; a two-digit percentage has only the reserved stale-marker space after `%`, followed by the existing outside margin. `100%` expands naturally without truncation. |
| Sessions | `tmux.session.name_source` is `workspace` (default), `session`, or `repository`. `show_number` and `show_name` control the label. `repository_color` controls repository coloring. The existing `repository_icon` switch controls the automatic host icon beside the Git branch. `icons.tmux.session.default` sets an independent session badge, including an empty badge. Styles include `session`, `session.repository`, number/icon/name/surround/spacer and active/inactive/alert variants. Host colors may override `hosts.github`, `hosts.gitlab`, `hosts.bitbucket` under `colors.tmux`. |
| Multiple sessions | `tmux.session.multiple` defaults false. When enabled, a display-only list uses cached workspace metadata and one session inventory, retains the current session within the width budget, and indicates overflow. It never switches sessions. Automatic multi-project sessions are omitted, and the entire list is hidden when the current session is such a workspace. An explicitly configured session badge appears in this list. |
| Window order | `tmux.windows.order` defaults to `hierarchy`. Choose `manual` to retain the current order. |
| Number styles | `tmux.tabs.digits`, `tmux.session.digits` and `tmux.windows.digits` default to `decimal`. All three and `tmux.indicators.subagents.digits` independently accept the [same 17 styles](configuration.md#choose-number-styles). Native targets keep their decimal numbers. |
| Project headings | `colors.tmux.windows.project.active` and `.inactive` control the foreground, background and attributes. `.parent` styles the direct parent of a selected Git submodule. |
| Directory labels | `colors.tmux.windows.directory.active` and `.inactive` control the foreground, background and attributes for directories including project subdirectories. |
| Windows | `windows.{active,inactive,alert}` and number/icon/name/surround/spacer spans; an optional `icons.tmux.window.default`; literal per-span and whole-label surrounds. Existing singleton suppression, native window scrolling and mouse ranges remain. |
| Git | `colors.tmux.git.bg` and `git.surround` styles; before/after text under `formatting.tmux.git`. Gitmux retains ownership of branch and metric content/styles. |
| Indicators | `tmux.indicators.STATE.text` changes literal text for `copy`, `prefix`, `zoom`, `open`, `working`, `thinking`, `plan`, `plan_idle`, `waiting`, `question`, `attention` and `plan_ready`. Use `colors.tmux.indicators.STATE` for style and `formatting.tmux.indicators.STATE` for surrounds and spacing. |
| Harness icons | Set `icons.tmux.harness.{codex,claude,pi}`. Choose [`slice`](#harness-usage-slices) for weekly quota. An empty value hides the identity and keeps triggered icons, optional suffixes and counts. Set per-harness state colors with `colors.tmux.harness.HARNESS.STATE`. |
| Subagents | `tmux.indicators.subagents.enabled` toggles positive counts. `.digits` defaults to `mono`. `.format` defaults to `none` for a bare number. In a template such as `a:*`, each `*` inserts the number and `'*'` prints a literal star. `colors.tmux.indicators.subagents` styles it. |
| Completion flash | `tmux.indicators.finished.seconds` sets the selected-window duration from 1 through 60 seconds. |
| Codex prompt editor | `tmux.indicators.editor.enabled` controls mode tracking. `tmux.indicators.editor.icon_mode` selects `modes`, `edit` or `harness`. Set `colors.tmux.indicators.editor.MODE` for `normal`, `insert`, `visual`, `replace`, `command` or `terminal`. |
| Activity | Set `icons.tmux.status.STATE` for `open`, `unnamed`, `working`, `thinking`, `plan`, `plan_idle`, `waiting`, `question` or `plan_ready`. Text overrides the corresponding icon. An empty replacement hides the marker and its gap. |
| Harness alerts | `colors.tmux.{windows,tabs,session,indicators}.finished` and the matching `.plan_ready` controls style completed turns. Plan-ready alerts inherit finished styles with a yellow label foreground by default. The [notification controls](themes.md#codex-attention-notifications) set toast and vibration separately. |

Style names in the table are relative to `colors.tmux` unless stated otherwise. Styles support foreground, background, bold, dim, italic, underline, reverse and strikethrough where consumed. The lower-row Working and Waiting markers use shared `colors.status` and `colors.icons.status` styles before the component overrides. Tab icon overrides apply last.

Thinking inherits Working. Active Plan mode applies its overrides to the current Working or Thinking marker. The lower row uses `plan_idle` for idle Plan mode, inheriting the open marker’s icon, text and spacing. A plan-ready marker defaults to the question icon. Explicit Plan-ready overrides take precedence over shared attention text. See [Codex indicator settings](configuration.md#codex-indicators-in-tmux) for individual colors and reset behavior.

Set `tmux.indicators.plan.enabled` to `false` to disable Codex footer and implementation prompt checks. New Codex completions then use ordinary finished settings. Pi and Claude Code report Plan state through their observers.

```sh
dots config explain tmux.indicators.plan.enabled
dots config set icons.tmux.status.thinking '…'
dots config unset icons.tmux.status.thinking
```

Battery state colors are reusable
`colors.battery.{critical,low,normal,charging,unknown}.fg` globals. A continuous battery
background uses all four `colors.tmux.battery.{icon,text,spacer,surround}.bg`
controls; `formatting.tmux.battery.before` and `.after` add the outer padding.
The Termux profile uses `dark_background` for those four spans, matching the clock.
The battery starts with `▏` and has no trailing edge. State-specific icon/text overrides
still take precedence; the fixed percentage slot width remains independent. Clock time
uses `colors.daylight.day.fg` and `.night.fg`. Weather's sunrise/sunset defaults
use the corresponding shared roles unless its native configuration overrides them.

```sh
dots config set colors.tmux.clock.icon.fg colors.daylight.sunrise.fg
dots config set formatting.tmux.clock.format '%H:%M'
dots config set colors.tmux.windows.active.number.bold false
dots config set tmux.indicators.prefix.text P
dots config set formatting.tmux.session.name.before '['
dots config set formatting.tmux.session.name.after ']'
```

Saved visuals publish resolved data and the owned `tmux-controls.conf` fragment;
verified servers receive visual changes without sourcing attention hooks. Normal
configuration loading reapplies that fragment after native status definitions.
Polling reads published preferences only, with no profile scans or extra process
per span. Repository metadata is observed locally during workspace reconciliation,
not on each status render. A repository label falls back to the session name
until that metadata is available. Missing Python retains the original battery
parser and appearance; custom battery controls require the Python renderer.

After updating Dots, run `dots config refresh` to publish the new visual defaults.
An existing attention worker needs an update for editor and Todo activity on
other Termux tabs and for matching clipped Todo thread IDs. Reopen older
Todo sessions through Todo to associate them with their launcher.

If the Git branch or Codex quota briefly disappears during streaming output, run
`dots config refresh` after updating Dots. The current layout measures the
session label's fields once per width calculation and reads the repository icon
from the same retained Git snapshot as the branch.

The same refresh corrects older published snapshots that display literal style
text such as `bold] COPY` while the indicator is inactive. It regenerates the
supported visual snapshot from current sources, preserves the selected palette,
and refreshes verified running tmux servers without reloading hooks or bindings.

Clock/tabs/battery retain their Termux boundaries. Sessions/windows/Git/indicators
apply on POSIX tmux. Native Windows can inspect/edit these preferences; doing so
does not activate WSL or a tmux server. Native desktop Linux/WSL and Windows
terminal acceptance is separate from the isolated Termux checks.

## Retained widget readings

Each attached client shares one harness scan across the lower row’s window markers and quota check. One Git read supplies the host icon and branch together. An alert change requests a fresh inventory and Termux tab strip without forcing every pending widget to restart. While a provider is still running, the row can keep showing its last result. A completed check can still clear a marker, for example when an agent exits.

Clock, battery and Git status read private snapshots immediately and schedule bounded one-shot workers when due. A separate per-server controller checks row visibility and advances the Codex spinner. It retries if both a status update and its connection check time out. If a working Codex window keeps showing a quota slice instead of rotating frames, **Prefix q** reloads the tmux configuration and starts the controller if needed. Refresh failures preserve recent successful data; malformed provider text never reaches tmux. The top row budgets tabs after the clock and battery, including configured padding. Git uses the full row width by default. Its inline fallback reserves space for mode indicators.

The Termux clock retains validated sunrise/sunset schedules independently of weather freshness. It prefers today's forecast, then reuses the most recent earlier schedule for up to seven days, recalculating day/night on each render. Missing/expired data uses the neutral foreground. Known location/timezone changes invalidate incompatible schedules. Sunrise and sunset follow the existing local-time assumption; retained earlier dates are approximate.

| Config control | Default and behavior |
| --- | --- |
| `tmux.clock.auto_location` | `false` in shared defaults; `true` in the tracked Termux profile. Attached tmux clients may schedule quiet `termux-geo --json` acquisition. |
| `tmux.clock.location_refresh_seconds` | `21600` (six hours), integer 3600–86400. Successful acquisition resets the interval. |
| `tmux.clock.sun_times_max_stale_seconds` | `604800` (seven days), integer 86400–604800. Reads never renew the successful acquisition timestamp. |

Config uses the existing profile > parent > shared-default precedence and published preference refresh. A configured weather location bypasses automatic device acquisition. Geo failures retry after 5, 15, then 60 minutes; the helper retains responsibility for longer address-service cooldowns. Workers suppress output and keep no raw coordinates or provider diagnostics in widget records. Ordinary weather cache-only commands, previews, help and completion keep their existing acquisition policy.

Battery polls every 30 seconds with a five-second deadline. Failed refreshes retain the reading with `~` for five minutes, then show the unknown battery slot. The marker has reserved space, including at 100%. Missing Python leaves a visible unknown slot without an unbounded provider call. Existing battery thresholds, glyphs, colors and box padding still apply.

Git polls every five seconds with a three-second deadline. Failed Git-status or overall refreshes retain the last result with a leading `~` for 30 seconds, then show ` ?` in a confirmed repository. A confirmed non-repository directory clears it. Snapshots are scoped to directory/worktree identity, HEAD and Gitmux configuration; host icons and Git statistics fail independently. Healthy refresh timing and host-icon-only failures do not mark Git status stale. The dedicated Git row starts on the left with a `▏` edge. Inline Git stays before mode indicators on the right with the default component order. Literal branch names remain escaped. No Git network operation is performed.

Snapshots live under `${XDG_CACHE_HOME:-$HOME/.cache}/dots/tmux-widgets` in private directories/files. Atomic replacement, nonblocking per-key locks and expiring worker reservations prevent partial reads and duplicate work across clients. These disposable caches are separate from managed file journals. Removing a cache causes an initial unknown reading followed by recovery on refresh. Source helper updates affect the next invocation; updated row formats and published preferences require the normal explicit Config refresh/tmux reload.

## Harness usage slices

The [`slice` preset](configuration.md#show-weekly-quota-in-the-harness-icon) follows the harness that owns the marker in a window, a session label showing its single window's activity, or another Termux tab. State-specific text and icon overrides still take priority. The fill updates on status refresh without a theme change. The existing activity colors, optional suffixes and counts still apply. A replacement icon takes the place of the slice until its trigger clears.

For a displayed slice, Dots can run `aistat usage codex` or `aistat usage claude` in a detached worker. Each harness uses its own active account's seven-day allowance. A Pi marker never borrows either reading. Install and sign in to the relevant harness and make the optional [aistat](https://github.com/drogers0/aistat#how-it-works) command available on tmux's PATH to see live readings.

Slices share the [quota timing settings](#codex-weekly-quota) below. A failed refresh keeps the last usable fill until its maximum age, then the harness icon returns. The numeric widget alone adds a `~` to stale percentages. Codex slices, the percentage widget and the standalone command share one cache and refresh reservation. A displayed slice can request usage even when you hide or disable the numeric widget. See [provider side effects](safety.md#optional-tmux-quota-provider).

## Codex weekly quota

Run `codex-usage` in any shell to print the widget once. For example, ` 72%` means the active account has 72% of its weekly quota left. The command uses the widget’s configured icon, colors, rounding and spacing. It works outside tmux, including when Codex is closed or automatic quota display is disabled.

A fresh reading prints immediately. On a cache miss or when refresh is due, the command starts or joins one refresh and waits up to the configured timeout (15 seconds by default). A failed refresh can show a recent reading such as `72%~`. If no usable reading exists, it prints `?%` in the widget, explains the failure on stderr and exits with status 1. A usable reading exits with status 0. Redirecting stdout or setting `NO_COLOR=1` gives plain text by default.

Core setup provides the standalone launcher on POSIX and native PowerShell. You can also run `./scripts/codex-usage` or `.\scripts\codex-usage.ps1` from the checkout. The standalone command looks for `aistat` on PATH, then in Go’s install directory (`GOBIN`, or the first `GOPATH` entry’s `bin`, defaulting to `~/go/bin`).

When `aistat` is available, the weekly quota appears across your local tmux servers while a Codex client is running under your user account. An interactive session, a client connected to a remote server, or a headless task such as `codex exec` counts. The client can run outside tmux, in the background, or suspended. After the last client exits, the next status update hides the widget and its separator, even if `codex app-server` is still running.

With `tmux.git_row=false`, the earlier combined row can show `󱙺 10% · 󰊤 main !32 ?1 +558-83`. A wrapped client with visible [agent rows](#agent-rows) suppresses inline quota for that client. Other clients retain the ordinary widget. Native Windows has no tmux consumer.

A detached worker invokes `aistat usage codex`, parses the single `active: true` account's `limits.seven_day.remaining_percent`, and rounds down for display. It never substitutes five-hour, code-review or inactive-account limits. Missing aistat, a disabled widget or placement outside the displayed rows prevents the numeric widget from requesting usage. Missing or ambiguous data displays muted `?%`. A valid zero is `0%`.

Rendering uses a private local snapshot without waiting for aistat. Refreshes run about every 90 seconds while visible, respect aistat's own usage cache, and have a 15-second deadline. Multiple clients share a refresh reservation. Failed refreshes retain the last value with a trailing `~` for up to 300 seconds from its successful observation, then display `?%`. A normal pending refresh does not add `~`. Executable/authentication-file metadata changes invalidate the snapshot; Dots does not read credentials or retain account identifiers. The provider owns its account/cache writes and may refresh its existing live credential. Dots never runs account-switch commands, installs aistat, or implements a separate authenticated endpoint. See [aistat's usage contract](https://github.com/drogers0/aistat#how-it-works).

| Config family | Controls and defaults |
| --- | --- |
| `tmux.codex_usage` | `enabled=true`, `refresh_seconds=90` (15–3600), `timeout_seconds=15` (1–60), `max_stale_seconds=300` (15–86400, at least the refresh interval). |
| `tmux.codex_usage` thresholds | `green_at=50`, `yellow_at=25`, `orange_at=10`; integer percentages in strictly ascending orange/yellow/green order. Green at ≥50%, yellow at ≥25%, orange at ≥10%, otherwise red. |
| `colors.tmux.codex_usage` | Base attributes, including `bold=true`; state roles `.good`, `.medium`, `.low`, `.critical`, `.unknown` default to green/yellow/orange/red/muted. State foregrounds override the base foreground. |
| `colors.tmux.codex_usage.{icon,text,surround,spacer}` | Independent foreground/background and attributes. Unset values inherit the base/state; each span restores the containing style. |
| `icons.tmux.codex_usage` | Inherits the [Codex identity](configuration.md#application-identities), including `tmux.icons.codex`. An empty string hides the quota icon and its spacer. |
| `formatting.tmux.codex_usage` | `before="▏"`, `after=""`, `spacer=" "`, `width=0` (natural percentage width; maximum 20), `alignment="right"` (`left`, `center`, `right`). |
| `formatting.tmux.codex_usage.git_separator` | `" ·"`; Gitmux’s leading edge completes `72% ·▏󰊤 main` for a GitHub remote. Empty text hides it. It appears only when both widgets are visible and quota immediately precedes Gitmux on the same side of a row. |
| `colors.tmux.codex_usage.git_separator` | Foreground defaults to theme `muted`; background inherits the row, with normal weight. Foreground/background and attributes are independently configurable. |
| `formatting.tmux.main_right` | Shared default `["codex_usage", "git", "indicators"]`; main left defaults to session/windows. Explicit layout overrides are retained; saved copies of the old default layout omit quota. Inline Git placement applies when the separate Git row is disabled. `codex_usage` is also available in custom component lists. |

Use `dots config browse --query codex_usage` or the normal Config get/set/explain commands. Profile > parent > shared-default precedence, null reset, previews, completion and published preference refresh are shared with other widgets. Changing the refresh interval does not bypass aistat's own cache. Styling and placement use normal Config publication; loading the updated base tmux configuration is explicit. The optional executable is not a bootstrap dependency.
