# Shared themes

**Status: Implemented flat themes, application templates, Git theme sources, explicit wallpapers and profile-selected theme plugins.**

`theme` and `dots theme` inspect and change the current theme and manage the
collection through one engine. Only the singular first-party family remains.
See [decision 0016](decisions/0016-core-command-families-and-file-identities.md).

Theme preparation, rendering, bat caches, publication, quiet reloads and installed-source validation use [terminal progress](presentation.md#operation-progress). Overall completion follows reserved preparation, publication and finalization steps, with current activity on a second row. Batch updates give selected checkouts equal shares and nest their steps inside those shares. Downloads, tmux reloads and wallpaper adapters use static phase messages to keep child output readable. `DOTS_PROGRESS=never` disables these displays. Raw queries, shell initialization and dry runs stay undecorated.

## PowerShell palette index

The [Dots module](powershell.md#dots-powershell-module) reads a published
generation directly. For named palettes it reads an inert JSON index under
`<cache>/dots/powershell/palettes-v1.json`, normally
`%LOCALAPPDATA%/cache/dots/powershell/palettes-v1.json` on Windows.
The module resolves only the requested color objects. A valid warm lookup
starts no Python process. The index tracks the checkout, bundled and user
theme roots, resolver files and selected palette inputs. Dynamic
`pywal16-current` needs the user's Pywal `colors.json`.
A missing or stale index causes one batched lookup through the shared Python
resolver in memory. A bad theme leaves the other palettes usable.

Successful module setup and a full `dots theme refresh` on Windows rebuild
the disposable index. Read-only queries, previews and `--commands-only`
leave the index alone. Theme refresh also publishes and refreshes consumers,
so use `Get-DotsTheme -Refresh` for a session-only reread.

## Native terminal schemes

Theme generations render Windows Terminal and WezTerm schemes from the same semantic palette as the other applications. The Windows Terminal default template, `default/themed/windows-terminal.json.tpl`, maps the sixteen ANSI colors, foreground, background, cursor and selection colors.

On native Windows, preview the current palette with `dots theme refresh --dry-run` and publish it with `dots theme refresh`. Choosing a new palette with `dots theme set ID` also updates the scheme. Dots looks for existing `settings.json` files in Stable, Preview and Canary package settings, the unpackaged Terminal directory, and the Scoop persistence directories for Stable and Preview. Set `DOTS_APP_WT_CONFIG` to an additional settings directory for a custom installation. Dots also checks `WT_SETTINGS_DIR` when set.

Publication adds the color scheme to the top-level `schemes` array or updates the matching entry in place. A case-insensitive scheme match preserves the existing name spelling and profile references. Select the color scheme in the desired profile’s **Appearance** settings to use it.

The companion template, `default/themed/windows-terminal-theme.json.tpl`, defines the Terminal application's appearance. Publication adds or updates the `dots` entry in the top-level `themes` array and sets the global `"theme": "dots"` selector. The tab row uses the terminal background, tabs always show their close buttons, and the window uses dark controls with Mica disabled. Other named themes, schemes, profiles, comments and trailing commas are preserved. See Microsoft's [Terminal theme settings](https://learn.microsoft.com/en-us/windows/terminal/customize-settings/themes).

`dots theme set` and `dots theme refresh` record a retained transaction for each settings file they change. Use `dots files history` to find its ID and `dots files undo ID` to restore that file. Invalid documents, symlinked files and paths with symlinked parent directories report individual errors.

`dots setup` includes eligible scheme updates in its setup transaction. Settings files already managed in full by setup, or explicitly selected as whole-file resources, follow their existing mappings. Setup lists settings files that require manual review as skipped.

An existing `%LOCALAPPDATA%/Microsoft/Windows Terminal/Fragments/Dots` directory also enables the shared `dots.json` color scheme fragment. The companion template supplies the application theme directly to each settings file. See Microsoft's [fragment format and location](https://learn.microsoft.com/en-us/windows/terminal/json-fragment-extensions).

WezTerm connects `colors/dots.toml` only when that directory already exists under
its configured Dots application directory. Windows uses the existing
`DOTS_APP_WEZTERM_CONFIG` override or XDG/HOME configuration mapping. Add that
directory to WezTerm's `color_scheme_dirs` when needed and select
`color_scheme = "Dots"` in its native configuration. Dots does not assume a
portable executable's directory or modify Lua automatically. See WezTerm's
[scheme loading documentation](https://wezterm.org/config/appearance.html).

Both connectors use the existing publication journal, drift checks and undo.
Removing a connector does not undo a user's scheme selection. Native desktop
rendering/reload remains a separate acceptance gate; template parsing is not
visible consumer evidence.

## Windows accent and File Explorer

On native Windows, `dots theme refresh --dry-run` shows the palette's accent and background and whether each Windows plugin is enabled. To make the Windows accent follow Dots, run:

```powershell
dots theme plugins enable windows-accent
dots theme plugins run windows-accent
```

The first command saves your choice. The second applies the current published palette. Future theme changes and explicit refreshes use the same selection. File Explorer has a separate, opt-in `windows-explorer` plugin for systems with Windhawk Translucent Windows. See [Windows color plugins](theme-plugins.md#windows-accent-and-explorer-background) for folder coverage and recovery.

## Tmux

The optional [Codex weekly quota](tmux.md#codex-weekly-quota) uses bold theme green/yellow/orange/red according to remaining percentage, with independent Config span overrides. Quota stays on the right. When quota directly precedes Git, the separator is a configurable muted `·`. The compact [agent rows](tmux.md#agent-rows) inherit that color for the dot between model and reasoning. Both rows use `background` for unused space. Sections use `dark_background` with `background` edge glyphs.

The linked tmux configuration has two base rows at the top on Termux (detected from `TERMUX_VERSION`): the clock followed by Termux tab numbers on the upper left, battery on the upper right, and the current tmux session followed by its windows below. Outside Termux the base is a single tmux row. A worktree shows Git inline or on a left-aligned row below the base. The main configuration owns layout and conditional formatting after the generated include; `default/themed/tmux.conf.tpl` supplies semantic colors. Theme refreshes preserve the layout.

Termux tab numbers and their entire Codex alert strip, including undisplayed-session badges and overflow, appear above only when more than one validated app tab exists. This display gate does not acknowledge or suppress delivery of an event. The lower row shows [session numbers](tmux.md#project-headings-and-window-numbers) only when at least two sessions in the same group are attached. Project groups follow the session picker and use canonical project folders; different folders with the same name stay separate. Non-project sessions group by their full case-sensitive logical label, including termux and multi. Each attached session counts once, even when several tabs share it. By default the row shows only the current session. Window indexes independently depend on that session’s window count. Useful names remain when numbers disappear; matching singleton window names disappear. Full labels are compared case-sensitively before clipping. Managed labels hide immutable ID suffixes; single-project names remain; automatic multi-project workspaces hide the whole session component, including number, configured badge and separators. Their actual `multi-*` names and grouping remain, and their singleton windows stay visible. The default termux session name stays hidden. Automatic workspaces show the selected pane’s directory or project even with a single window. A single project named `multi` is still a single-project session. Manual names remain literal. Legacy `@dots-termux-default=1` sessions retain name hiding until adopted. Session and window labels have one edge cell on each side. Adjacent sections meet at `▕▏`. Hidden sections leave no edges.

| Element | Background | Foreground |
| --- | --- | --- |
| Popup content | `background` | `foreground` |
| Popup border | `background` | `lighter_background` |
| Copy and Zoom indicators (`C` and `ZOOM`) | `green` | Bold `darker_background` |
| Prefix indicator (`PRFX`) | `accent` | Bold `darker_background` |
| Upper row | `background` | `foreground` |
| Clock | `dark_background` | Bold `yellow` by day, `blue` at night, `foreground` when unknown |
| Current Termux tab number | `selection_background` | Bold `bright_foreground`, no underline |
| Other Termux tab numbers | `dark_background` | Bold `dark_foreground`, no dimming or underline |
| Lower tmux row on Termux | `background` | `foreground` |
| Inactive window numbers, including Codex | Existing window or alert background | Bold `dark_foreground`, no dimming |
| Selected project or submodule heading | `selection` | Bold `cyan` |
| Direct Git parent of the selected submodule | `lighter_background` in a separate cell | Regular `palette.sky` with cyan fallback |
| Related submodule icon and name in Git status | Git cell background | `palette.sapphire` with cyan fallback |
| Other project names | `dark_background` | Regular `muted` |
| Selected directory, including a project subdirectory | `selection` | Bold `blue` |
| Other directories, including ordinary parents | `dark_background` | Regular `muted` |
| Open or idle harness marker | Containing background | Bold `light_foreground` when selected, `dark_foreground` otherwise |
| Idle in Plan mode on the lower row | Containing background | Normal-weight `magenta` without dimming, `` |
| Working or Thinking marker | Containing background | Bold `accent`, `` |
| Working or Thinking in Plan mode | Containing background | Bold `magenta`, `` |
| Background wait | Containing background | `` in `accent` or Plan `magenta`, bold in the current window and session label |
| Current window numbers on all tmux platforms | `selection_background` | Bold `cyan`, no underline |
| Current window name | `selection_background` | Bold `bright_foreground` |
| Inactive Codex window name | Existing inactive background | Bold, dimmed `foreground` |
| Ordinary inactive window name | Existing inactive background | Bold, dimmed `dark_foreground` |
| Current non-project session, including its number when shown | `selection_background` | Bold `bright_cyan`, no underline |
| Bell, activity or silence warning on a non-Codex window | `darker_background` | Bold `bright_red`, no underline or reverse video |
| Opening edge of a normal automatic workspace heading, window or Git cell | Containing section’s background | Separator shade (`darker_background`) |
| Other edges (`▏` and `▕`), including red and green alerts | Containing section’s background | `background` |
| Edges while awaiting an implementation choice | Alert background | Plan-ready foreground (default `yellow`) |
| Number/name space | Containing section’s background | Plain spacer |

A single space separates a number from its name. Labels such as `▏dots▕▏1 editor ▕▏2 shell▕` use `▏` and `▕` for outer padding. A component’s surround style can override the default edge color. Name dimming ends before the marker and padding. Literal punctuation and whitespace inside names stay unchanged. An optional extra divider uses the [tmux separator colors](configuration.md#tmux-status-dividers-and-padding).

Codex attention keeps the interior spaces bold in the alert color. Native tmux alerts retain their separator styling and independent acknowledgement. An alert makes a hidden singleton window visible. Otherwise its marker follows the session label in a separate section, as in `▏dots▕▏▕`. See [project headings and window numbers](tmux.md#project-headings-and-window-numbers). The active pane border uses `selection`. Missing published colors use terminal fallbacks, including bright black for inactive window numbers until the theme loads.

### Codex activity markers

Dots shows one [harness marker](configuration.md#harness-icons-and-subagents) after the label, such as `1 shell ` or `1  ₃`. Choose [number styles](configuration.md#choose-number-styles) separately for each row, window numbers and counts. The [slice preset](tmux.md#harness-usage-slices) uses circle fill for quota and retains the harness activity colors. The lower row selects one pane in order of input, implementation choice, completion, prompt editing, active Plan mode, Working, Thinking, Waiting, idle Plan mode and open. The [default icons](configuration.md#choose-a-status-icon) replace the harness with a check on completion or Todo idle, a question mark for input or a Plan decision, and a mode icon during Codex Ctrl+G editing. An idle Codex window shows `` with or without a thread name. A background terminal wait shows ``. Acknowledging a pending question restores the ordinary edges and leaves the red `󰘥` until the request resolves. See [indicator controls and examples](tmux.md#component-preferences).

The Python helper checks local same-user process metadata for a foreground `codex` on each pane's terminal, including clients launched through shell or Node wrappers. Suspended, background, exited and retained dead panes do not count. Include `activity` and `run-state` in Codex's [terminal title](https://learn.chatgpt.com/docs/config-file/config-reference). The window marker recognizes exact `Working`, `Thinking`, `Waiting` and `Waiting for background terminal` fields, including trailing dots or an ellipsis. Both `[ ! ] Action Required` and `[ . ] Action Required` indicate blocked input and take priority over the background wait icon. Ready, absent or unfamiliar fields count as idle.

Short descriptions such as **Planning metadata parsing** stay in Codex. The window marker animates the shared Nerd Font spinner while the verified title reports Working or Thinking. Other status icons remain available through [Config](configuration.md#tmux-agent-rows). A visible **Plan mode** footer turns the active marker bold magenta. When all foreground Codex panes in the window are idle, the lower row shows a normal-weight magenta marker if any of them displays that footer. The marker retains full color in both selected and background windows. Upper tabs keep their usual idle appearance.

Only foreground Codex panes qualify for these optional checks. Dots recognizes the footer in the last three rows of the pane. A context percentage can follow the mode with spaces or a middle dot, as in `Plan mode · 82% context left`. Idle Codex can leave blank rows below the footer, so Dots also recognizes it three rows below the visible input cursor. Tmux returns only numeric positions and match flags. If the footer is hidden, unfamiliar or unavailable, the ordinary activity style remains. Setting `tmux.indicators.plan.enabled` to `false` disables both footer and implementation prompt checks.

Each attached client uses one asynchronous inventory job for its window labels and quota check on the five-second status interval. An attention change also refreshes that inventory and the Termux tab strip. The one-second budget includes a bounded optional Plan check. Failure of the main tmux or procfs inventory clears the markers. The same job checks a bounded command-line prefix for local Codex clients to decide whether to show the weekly quota. Only the client-presence flag leaves that check. Rendering reads the bridge's expiring snapshot for still-detected windows and writes no state. Termux, Linux and WSL support these local procfs checks. Native Windows has no tmux consumer.

### Codex attention notifications

Native Windows now has a protected queue/process-identity adapter and private
metadata-only event inspection/exact acknowledgement. It records only through an
owned installation marker, stores no message excerpt, and leaves delivery with
the existing application notifier. No Windows worker, trusted hook installation
or pane/focus association is supplied by this source change; the setup helper
still refuses native activation. See [platform limits](platforms.md#codex-attention-notifications).

The optional bridge colors the label and marker in bold on `darker_background`. Only the Plan-ready alert extends its color to both edges by default. For example, `▏2 editor 󰘥 ▕` is yellow when a completed plan awaits an implementation decision and `▏2 editor 󰄴 ▕` is green for an ordinary completion. Unread alerts take precedence over activity colors. Mixed groups use the first applicable row below.

| Alert | Default foreground | Required signal |
| --- | --- | --- |
| Regular | `bright_red` | Confirmed choice question or permission approval with a Waiting or Action Required signal |
| Plan ready | `yellow` | A completion callback matched to a foreground pane displaying **Implement this plan?** and its numbered choices |
| Finished | `bright_green` | Other matched successful completion |

An asynchronous question can arrive while work continues. It gains a question marker only when Codex waits for input. A confirmed question or approval takes priority over a completion. Dots ignores native tmux alert flags when choosing the style for a window running foreground Codex, even while another window is selected. The worker allows a newly completed turn time to draw its implementation choices. If the first check is too early, it retries after the initial drawing delay before delivery. An unconfirmed or disabled chooser check leaves the completion green. The worker keeps the chosen color until acknowledgement or resolution. Redrawing or dismissing the chooser cannot send a second notification. Ready or idle status alone never triggers a completion.

Use [tmux component preferences](tmux.md#component-preferences) for labels, markers, icons and spacing. Use `codex.alerts.{regular,finished,plan_ready}.toast` and the matching `.vibrate` settings in the Config CLI or popup for Termux delivery. Plan ready inherits each [toast](configuration.md#codex-warning-toast) and [vibration](configuration.md#codex-vibration) field from Finished unless overridden, except that resetting `codex.alerts.plan_ready.toast.fg` restores `yellow`. To send a real test toast and vibration on Termux, use `dots debug alert --type plan-ready`. The other choices are `regular` and `finished`. These tests leave the Codex queue untouched.

Green uses tmux window selection. If any attached interactive client already selected the window at completion, the label flashes green for two seconds by default. Otherwise green lasts until an interactive client selects it. Yellow stays visible until the implementation choice is resolved, including after **Prefix a**. Android device delivery has a separate claim. Questions still use the configured focus policy. Conservative Termux focus allows input alerts even in the visible tab. Use `terminal` only with verified focus reporting. **Prefix a** acknowledges the invoking pane. Opening the picker or switching Android tabs by itself has no effect.

Termux shows one short Codex event label by default. Questions show **Codex needs input** and permission requests show **Codex needs approval**. A successful turn shows **Codex finished** or **Codex plan ready** when the implementation choice is confirmed. The default `compact` format omits locations and message text.

For location and a sanitized excerpt, choose `detailed` for the relevant [toast format](configuration.md#codex-warning-toast). For example, `dots config set codex.alerts.regular.toast.format detailed` includes the question or approval description when available. Detailed completions can include part of the final response. The full detailed toast is limited to 240 Unicode characters by the shipped settings. The worker applies the current format at delivery, including to queued events. The separate `short` switch controls how long Android shows the toast. Pi and Claude Code keep their fixed event labels and location behavior.

The shipped Termux settings attempt one forced 500 ms pulse and a short, centered toast on opaque `dark_background` with the foregrounds above. Regular and Finished have independent reset defaults of one forced 300 ms pulse and a longer centered toast. Their foregrounds reset to `warning` and `bright_green`, respectively. Repeated pulses use a finite helper with pauses between them. Delivery reads the current published palette. Both API requests start independently with five-second deadlines. Failures leave tmux attention intact without replaying delivery. Android may limit toast appearance or length.

[Preferences](../config/tmux/codex-alerts.toml) are repository source. The [hook template](../config/tmux/codex-hooks.json) and Python bridge are also repository-owned. The bridge uses the documented [completion notify callback](https://learn.chatgpt.com/docs/config-file/config-advanced#notifications) and [observational hooks](https://learn.chatgpt.com/docs/hooks), not conversation-log scraping. Setup makes `thread-id` the final Codex terminal-title field so events can be matched to panes even when Codex uses a shared background server. Codex can shorten that field to the first 29 UUID characters plus `...`; the bridge resolves this exact form only when it uniquely matches a full ID already received through a hook or completion callback. Acknowledged identities also count when rejecting collisions. Missing, malformed or ambiguous identities never acquire attention. Hooks never approve, deny or rewrite a request.

Setup requires Python 3.11+ and the optional `tomlkit` dependency listed in `tools/requirements-codex-notifications.txt`; normal operation uses only Python's standard library, tmux and local procfs. From the Dots checkout, preview and then apply:

```sh
python3 -B tools/configure_codex_notifications.py
python3 -B tools/configure_codex_notifications.py --apply
```

Add `--status-title` to both commands to opt into the [expanded terminal title and PostCompact counter](tmux.md#agent-rows). Ordinary setup preserves existing title selections and any previously installed owned counter.

The helper updates only owned Codex settings, merges its hook handlers, retains an existing notify command as a bounded downstream callback, and records a retained Dots transaction. It leaves unrelated TOML/comments and hooks intact and refuses linked personal config files or changed ownership/notify settings. `--dry-run` overrides `--apply`. To preview recovery, use `python3 -B tools/configure_codex_notifications.py --undo TRANSACTION`; add `--apply` to perform drift-checked undo. Personal config is not copied into Git.

Load the updated tmux configuration through the existing reload binding. Codex must load the updated settings and its new hook definitions must be reviewed in `/hooks`; reconnect or restart a client as needed without interrupting other active sessions or restarting a shared server automatically. Hook trust is not bypassed by setup. The bridge remains inactive before explicit setup. Real Codex hook delivery, background-server reload behavior, Android appearance and device vibration require an owner acceptance check after trust; private tmux and mocked Android tests do not establish those results.

One worker per socket polls every five seconds. Hook events wake workers early, and a timer clears selected-window flashes without waiting for the next poll. Workers share delivery claims. Rendering only reads its snapshot, which expires after 15 seconds and is tied to the socket's inode. Messages are removed from the private queue when delivered/dismissed; unmatched candidates expire after ten minutes, and acknowledged IDs are retained up to seven days within a 4096-event cap. Delivery is at-most-once attempt: a worker crash after claiming an event can skip that toast, rather than replay it. See the [maintenance guide](../agents/guides/codex-notifications.md), [storage contract](specification.md#codex-attention-state) and [safety boundary](safety.md#codex-attention-bridge).

The Termux tab adapter requires Python 3 and `profiles/termux/bin/termux-sessions` in the same checkout. Keep the directory link for `config/tmux`: the adapter resolves it without scanning PATH. One JSON query per job matches `client_tty` and emits `--tabs`, a bounded numeric strip immediately after the clock. Zero or one validated app tab produces nothing, even with outstanding attention in an undisplayed tmux session. The separate badge appears only with two or more tabs. It keeps nearby entries and the current tab visible, with overflow arrows when needed, reserving 18 columns for the clock/battery and capping the strip at 30 columns. Unmatched clients show an unselected strip; failed queries clear the strip. Tab discovery never controls lower-row visibility or numbering.

With the bridge running, other Termux tabs show the highest-priority [activity marker](#codex-activity-markers) across their attached sessions. Activity works without a thread ID. Alerts require a matched thread and color the number and marker, as in `▏2 󰘥 ▕`. Finished alerts show `▏1 󰄴 ▕`. The current tab shows markers only for alerts. Ordinary idle tabs keep their numbers. Other tabs can show the idle Todo check or a Codex editor mode. The current tab and separate `▏ N▕` badge get space before neighboring tabs. The badge uses the published Codex identity, falling back to `` before the first publication. The badge counts each alerting session displayed by no live tab once, including sessions on other registered sockets. The badge and overflow follow the same red, yellow, green priority.

Tab identity follows current attached client TTYs and validated live PID/start-time pairs. **Prefix s → F1 → Harness alerts** lists affected sessions, windows and panes across registered servers, including **Plan ready**. It offers navigation on the same server, explicit acknowledgement and the existing New Termux tab action for another server.

The `--tabs` path explicitly clears dimming; older rendering modes retain their attribute contracts. The older `--compact-badge`, unsplit, `--split-current` and `--split-badge` outputs retain their contracts. The shipped lower row instead uses session-local group numbering maintained on attachment, detachment, session switches, creation, closure, project transitions and manual renames. Its current-session label normally uses one quarter of the client width, capped at 30 columns. A lone project badge can use up to 30 cells even on narrower clients to fit its symbol, name and marker. Names shorten first. Hidden names leave no dangling separator. Native window scrolling and mouse ranges remain intact. Visibility checks use plain fields instead of recursively expanding complete styled sections. Workspace renaming is event-driven and does not run during status rendering; see [workspace metadata](specification.md#session-browser-projects).

In [automatic workspaces](tmux.md#project-headings-and-window-numbers), GitHub uses `󰊤`, GitLab ``, Bitbucket ``, other projects `` and submodules `` before the corresponding name. The native Git cell follows the window list on `lighter_background`. Its branch stays inline as long as possible. Use the [Config color examples](configuration.md#tmux-git-status) to style the parent cell and the submodule label in Git status separately.

The upper row no longer invokes Wi-Fi or cellular status helpers; notification, volume and location status modules also remain disabled. The independent `android-status.py` adapter and Androidots permission/cache contracts remain available to other consumers. Battery retains its existing thresholds, icon/percentage spacing and colors.

The Termux clock uses retained solar schedules and existing day/night semantic colors. Temporary weather/location failures preserve those colors while a usable schedule remains. Quiet background location acquisition is controlled by the published clock preferences; see [retained widget readings](tmux.md#retained-widget-readings).

### Gitmux

The default [native Git widget](configuration.md#tmux-git-status) reads published tmux settings, Git metric colors and symbols. Each field restores the surrounding style. It needs local Git and Python. Set `tmux.git.provider` to `gitmux` for the optional [Gitmux](https://github.com/arl/gitmux) executable on the server PATH and its managed `~/.gitmux.conf`. The remaining settings in this section describe that external provider.

The editable [gitmux configuration](../config/gitmux/gitmux.conf) shows branch/divergence/flags/statistics. Symbols touch their counts, with one space between populated groups; positive and negative line totals touch each other. The clean checkmark and remote branch names are hidden, and zero line totals are omitted. Gitmux owns counts, status order, special-state labels and detached/unborn representations; this matches Starship's appearance for supported fields rather than adding its separate deleted/renamed file counters. Gitmux's line statistics describe the unstaged diff. Branch names remain limited to 24 characters, and Git text is clipped to half the client's width, capped at 48 cells including an ellipsis and reduced further to reserve mode indicators and window space, with a `▏` and `▕` on either side of Git. Native window scrolling/mouse ranges and the five-second status interval are retained.

| Field | Appearance | Dots foreground | Weight |
| --- | --- | --- | --- |
| Branch | `main` | `git_branch` | Normal |
| Modified files | `!68` | `git_modified` | Bold |
| Untracked files | `?45` | `git_untracked` | Bold |
| Staged files | `+3` | `git_staged` | Normal |
| Conflicts | `=2` | `git_conflict` | Normal |
| Stashes | `*1` | `muted` | Normal |
| Added/deleted lines | `+1849-340` | `git_added` / `git_deleted` | Normal |
| Ahead / behind | `⇡2` / `⇣1` | `git_ahead` / `git_behind` | Normal |
| Diverged | `⇡2⇣1` | `git_conflict` | Normal |
| Special state | `[merge]`, `[rebase]`, etc. | `git_conflict` | Bold |

The existing generated tmux include supplies semantic options, with terminal-color fallbacks in the main config. YAML styles reference these options directly, including resolved [Git foreground overrides](file-colors.md#git-styles). Palette refreshes do not rewrite gitmux layout. Font attributes are fixed by the editable YAML rather than inherited from Git role attributes. `reset` foregrounds become tmux `default`, and resets prevent style leakage. No separate theme connector or generated gitmux file is needed.

The Gitmux adapter retains validated status and host metadata independently, with a three-second background deadline and 16 KiB/64 KiB output caps. It preserves configured styles, rejects controls and escapes literal Git names. The status row reads the styled host and Git fields in one job. Its private `--row` format escapes tildes and pipes in the host field so the first pipe always separates it from the branch. The `--snapshot` interface still returns the original `icon|gitmux-output`. The one-directory interface remains a bounded synchronous Gitmux-only read. See [retention, invalidation and width rules](tmux.md#retained-widget-readings). Gitmux owns status/count interpretation and no network request is added.

## Local theme plugins

`dots theme plugins` manages the integrations selected by the active profile. A theme change or explicit refresh runs them after publication, including changes made by Anodize. GTK 3 and Qt6ct use journaled copies, and Pywal writes its own template cache. See [plugin selection, effects and retries](theme-plugins.md).
Downloaded themes remain data-only and never provide executable hooks.

## Unified commands and family shortcuts

`theme` forwards to `dots theme`, including help, exit statuses and existing full-ID
routes. Generated family and standalone commands use that same Dots handler:

```sh
theme list
catppuccin                         # Usage, logo and flavors
catppuccin mocha                   # Shared and native color table
catppuccin mocha blue hex          # Native scalar query
catppuccin mocha set               # Journaled activation
rose-pine dawn set --dry-run
nord show
dots theme catppuccin mocha set    # Equivalent family route
```

No flavor-specific executables are generated. Family/flavor membership comes from
`theme.toml`; names are not split heuristically. A declared `default_flavor` wins;
a sole flavor is the default, while multiple flavors without a default require
an explicit choice. A bare family or standalone command shows usage. Explicit
`set` is required to activate. Native queries use `palette.toml`; ordinary
`dots theme color` and application templates use resolved colors.

Set/refresh and successful theme install/update/remove reconcile thin executable
wrappers under `${XDG_STATE_HOME:-$HOME/.local/state}/dots/themes/commands`.
`dots theme refresh --commands-only` rebuilds wrappers without selecting a theme.
Shells append the stable `commands/current/bin` path. If an existing executable owns a theme's command name, Dots generates `name-theme` instead: an installed Ristretto image viewer leaves `ristretto` intact and the theme shortcut becomes `ristretto-theme`. If that alternative is also occupied, including by another theme's canonical command name, Dots skips the shortcut and reports the explicit `theme NAME` route. There are no numbered alternatives. Reserved Dots/action names remain excluded; full-ID routes remain available.

Allocation checks the publisher's PATH without executing discovered programs; native Windows checks case-insensitive names, PATHEXT extensions and `.ps1`. Verified current wrappers do not count as conflicts. Parent-shell aliases and functions are outside this check. Each generation recomputes names, including when theme colors are unchanged: after an external conflict is removed, the next refresh restores the bare name. Successful suffix selection is quiet by default and appears in verbose output. Skipped notices clear the progress display before printing.

Completion reads generated executable-to-theme mappings rather than guessing from suffixes. Startup reads published names instead of discovering palettes. Bash/Zsh refresh registrations at the next prompt; Fish and PowerShell reload them when their command fingerprint changes. Obsolete Dots registrations are removed where supported, preserving other providers. Mixed Fish registrations and retired PowerShell registrations remain inert instead of erasing another provider. Open a new shell after updating the completion adapter source; subsequent command refreshes use the loaded adapter. See the [generated command data contract](specification.md#implemented-theme-palette-and-command-metadata).

Optional regular `logo.txt` files appear only above human help/usage. Flavor help
prefers the variant's file, then its family file. Catppuccin's artwork lives at
`themes/catppuccin/logo.txt`. Artwork with embedded ANSI foreground/background colors keeps its own SGR
colors and formatting; only logos without embedded colors use the addressed
palette. Plain output strips styling. Other terminal control sequences are not accepted as
artwork. Scalar queries, previews, initialization and completion never include logos.

`palette.toml` alone is enough for discovery and `--native` inspection. Its
supported syntax is flat named `#RRGGBB` assignments with quoted strings and
comments; duplicate keys, unsupported TOML and invalid colors fail validation.
For the complete table and activation, recognized semantic names and `[roles]` mappings in metadata
must resolve background and foreground; existing Dots defaults fill other roles.
If `colors.toml` exists it remains authoritative for application colors. Both
bundled and installed palettes use these rules. Pywal retains its explicit export
reader. Legacy family flavor links remain readable as a fallback when a variant
has no native palette file.

Zsh and Bash source the Dots shell adapter directly and load the published theme.
`set_theme`, `change_theme` and `has_theme` remain compatibility helpers.
`theme` is an executable command; use `theme init --shell zsh` for generated shell
code. The old `themes/bin` wrappers have been removed; generated family commands
use the published command directory. Catppuccin-specific startup snippets are no longer sourced.

## Flat themes and templates

Selectable variants live at `themes/ID/`, normally with `colors.toml`, `theme.toml`,
optional native `palette.toml`, and `backgrounds/`. There are 33 flat variants plus
the dynamic `pywal16-current` selection (34 bundled selections in total).
The flat variants include the previous palette variants and Omarchy imports, merging six overlaps.
Overlapping semantic colors use Omarchy's appearance. Its Rosé Pine import is Dawn;
Main and Moon remain separate. Import provenance and license text are retained beside
the themes and under `default/themed`. Background assets are bundled (54.6 MB across 92 files).

`colors.toml` is the shared application palette: quoted `#RRGGBB` assignments plus
optional `mode = "light"` or `"dark"`. Foreground/background are required; ANSI and
semantic roles are resolved from supplied keys with deterministic fallbacks. No
TOML is executed. Desktop-only Omarchy gradient decorations are inert. The native
`palette.toml` retains upstream names for the legacy color-query API. Compatibility
family `flavors/*.toml` files link to these native palettes. Edit `colors.toml` to
change shared application appearance, then publish again with `set` or `refresh`.

Templates under `default/themed/*.tpl` render into a fresh generation. Literal
`{{ color }}`, `{{ color_strip }}` (hex without #) and `{{ color_rgb }}` (comma-separated
RGB) are supported; unresolved variables refuse publication. Personal templates in
`themed/` inside the resolved profile override bundled templates by filename.
A trusted bundled theme's explicit application file takes precedence over both.
Downloaded themes contribute colors and backgrounds only. Templates never evaluate
shell substitutions, Lua or hooks. Outputs include Kitty, Termux, tmux, btop, bat,
Yazi, Claude Code, Codex, Pi, Vivid, FSH, eza, Leaf and Television data; Zsh/Fish and Neovim data come from the palette generator.

The [mdcat configuration](../config/mdcat/config.toml) uses `base = "auto"` for dark/light detection and ANSI color names for its overrides. Its colors follow the terminal palette, so the terminal must have the Dots theme applied; mdcat does not read the published Dots palette directly. Existing heading markers, alert labels and text styles are preserved. Code-block highlighting continues to use mdcat's `BAT_THEME` integration. Explicit `--theme` or `MDCAT_THEME` selections override the base, with config style overrides still applied on top.

`fzf.sh.tpl` supplies FZF colors to published Bash/Zsh and Fish initialization.
Bash and Zsh refresh them at the next prompt; Fish users can explicitly load
`dots theme init` output for their shell. Running FZF processes retain their
existing environment. Personal templates override the defaults, and a bundled
`fzf.sh` application file takes precedence over both. Refresh tracks these edits.
Zsh completion and fzf-tab file colors resolve `LS_COLORS` at each completion, rather
than retaining startup colors. After updating the shell adapter or completion
configuration itself, open a fresh shell or reload your shell configuration once.

The FZF template accepts one `export _FZF_COLORS_="..."` assignment (including
backslash-newline continuations), blank lines, comments, and the optional exact
`export FZF_DEFAULT_OPTS="${FZF_DEFAULT_OPTS} --color=$_FZF_COLORS_"` line. Colors
must be `#RRGGBB`, `-1`, or ANSI indices 0–255, optionally combined with style
attributes such as `regular`, `bold`, `strip`, `italic` and `underline`. Selectors
use literal lowercase names, hyphens and plus signs. Other statements or malformed
values refuse publication. Dots parses this file as data; it never sources it.

Shell initialization preserves the original FZF options and replaces its generated
color option on repeat loads. Dots' Bash/Zsh adapters also preserve configured bindings
and preview settings. Published template colors and the Dots shell adapter replace the Catppuccin
startup snippets; mdcat follows its terminal-palette configuration. Older generations and session-only
`set_theme ID` retain the existing FZF behavior. FZF needs no app connector. Bash/Zsh use their native prompt hooks; Fish remains explicit.

`gum_env.sh.tpl` renders to `gum_env.sh` under the active theme path. It exports
all 116 Gum color variables directly in Bash or Zsh, without Lua or Hilbish.
Interactive Bash/Zsh startup automatically sources the readable published file
at `${XDG_STATE_HOME:-$HOME/.local/state}/dots/current/theme/gum_env.sh`.
Missing files are optional; loading needs no Gum executable or theme regeneration.
Both shells reload it through their published-theme refresh hooks and configuration reloads. Publication itself never
executes the artifact. Personal `gum_env.sh.tpl` templates and bundled
`gum_env.sh` overrides follow the same rendering precedence as other app files.
To publish and explicitly load the current colors:

```bash
dots theme refresh
source "${XDG_STATE_HOME:-$HOME/.local/state}/dots/current/theme/gum_env.sh"
```

The explicit source command also updates an already-running Bash session immediately.
Bash and Zsh pick up published generation changes at their next prompt. Session-only
`set_theme ID` calls do not load a different Gum artifact. Noninteractive startup,
CLI data paths and generated `dots theme init` output do not source this file.
Already-running Gum processes retain their environment. The generic Gum Style
exports include `FOREGROUND`, `BACKGROUND`, `BORDER_FOREGROUND` and
`BORDER_BACKGROUND`; automatic and explicit sourcing set these alongside `GUM_*` variables.
Sourcing runs trusted user-owned shell configuration, including any overrides.
The shell template replaces `gum_env.lua.tpl`; existing personal Lua templates
or bundled Lua overrides are not converted. Move custom color assignments to
`gum_env.sh.tpl` or `gum_env.sh` using `export NAME='#RRGGBB'` syntax.
This consumer targets Bash/Zsh; Fish and PowerShell need their own export syntax.

The bundled `bat.tmTheme.tpl` adapts 186 Catppuccin reference rules and adds seven
generic diagnostic/diff fallbacks, covering language-specific, Markdown and diff
scopes. It preserves reference ordering, explicit style resets and font styles,
while colors follow the selected Dots palette.
Comments and punctuation use `muted`, selection and line highlights use opaque
`selection`, and diff headers use `blue`. Inserted/deleted/changed diff text follows
resolved Git colors, including overrides; `reset` uses the theme foreground.
Mauve maps to `accent`, pink to `magenta`, peach to `orange`, green to `bright_green`,
maroon/flamingo to `bright_red`, rosewater to `bright_foreground`, sky to `bright_cyan`,
sapphire/blue to `blue`, and lavender to `bright_blue`; remaining hues use their named
Dots counterparts. Subtext uses `light_foreground`. Some reference shades therefore
share a Dots color. Font attributes depend on consumer support; a stored declaration
does not establish that every application renders it. Bat disables italic output by
default; `bat --italic-text=always` enables it when supported by the terminal.
Its rendered `bat.tmTheme`
is also copied to `yazi/tmtheme.xml` in the same generation; `yazi.toml` becomes
`yazi/flavor.toml`. Yazi reads both files through one directory link from `flavors/dots.yazi` to `${THEME}/yazi`. Termux, Linux and WSL place the link under `${CONFIG}/yazi`. On native Windows, Dots leaves `YAZI_CONFIG_HOME` unset by default so Yazi and the theme connector use `%APPDATA%\yazi\config`. An explicit `YAZI_CONFIG_HOME` selects another directory. If an existing PowerShell session still has the old Dots default pointing to the checkout’s `config\yazi`, run `Remove-Item Env:YAZI_CONFIG_HOME` in that session and retry the theme command.

Edit the template
and run `dots theme refresh` to publish changes; generated files are replaced on
publication. Personal templates and bundled application overrides retain the
precedence described above.

### Custom Bat syntaxes

When Bat is installed, theme publication and setup build a private cache containing
the generated Dots theme, Bat's built-in languages and your custom
`.sublime-syntax` files. `BAT_CONFIG_DIR` takes precedence. On Windows, when
it is unset, Dots uses the managed bat directory or the checkout's `config/bat`
when available. Bat's native `--config-dir` supplies the remaining fallback.
`BAT_CONFIG_PATH` independently selects the configuration file.

PowerShell profiles and the generated PowerShell theme initialization select
`BAT_THEME=Dots` and the published `BAT_CACHE_PATH` when both cache files are
present. Scripts that load the Dots profile inherit the same bat settings.
Run `bat --list-themes` and `bat --list-languages` in a fresh shell to check
the published theme and configured syntaxes.

Put custom definitions beneath that directory's `syntaxes/` and run
`dots theme refresh` after adding, editing or removing them. Nested directories
and linked configuration/syntax directories or files are supported. Dots stores
ordinary file snapshots under the new generation's `bat-source/syntaxes/` and
compiles them into its `bat-cache/`. Existing generations keep their snapshots;
the normal Bat configuration and cache remain intact. Bat and the Git Delta
integration use this generated cache through the existing shell exports and
pager configuration. Other apps sharing the tmTheme do not automatically gain
Bat's custom language definitions.

Explicit publication/setup detects syntax content changes even when file size
and modification time stay the same, as well as additions, removals, source-path
changes and Bat compiler changes. Startup and prompt refresh do not scan syntaxes
or invoke Bat. An unchanged explicit refresh reuses the complete generation.
Broken links, directory cycles, unreadable or invalid syntax definitions, failed
compilation and input changes during preparation prevent activation and retain
the previous generation. Reads are limited to 2 MiB per syntax, 64 MiB total,
16,384 directory entries and 64 directory levels; `.git` contents are excluded.

```bash
dots theme list
dots theme show nord
dots theme color accent --theme catppuccin-mocha
dots theme dir nord
dots theme set nord --dry-run
dots theme set nord
dots theme current
dots theme refresh
dots theme switcher                 # Gum, FZF or a plain terminal menu
```

`set ID` publishes colors only. `--background` additionally requests an explicit
wallpaper action after successful publication; wallpaper failure leaves colors
selected. `--dry-run` prints the selection, publication path and planned connectors
without creating state. `refresh` rebuilds changed inputs and retries available app
reloads even when generation inputs are unchanged. `init [--shell bash|zsh|fish]`
prints sourceable initialization. Theme IDs complete from local data on Tab.

## Interactive theme switcher

`dots theme switcher` requires terminal input and output. It prefers fullscreen
FZF with the theme list on the left and a live preview on the right, occupying
60% of the width. Scroll the preview to inspect the entire table.

- **Alt-B** cycles through [color blocks](configuration.md#theme-color-tables) without saving. The preview starts with your configured block and shows its name below the theme title. Alt-B returns to Colors from any view. The preview keeps the block as you move between themes. Disable icons to hide the blocks and this shortcut.
- **Alt-C** cycles through Colors, Styles and Syntax without moving the selection.
- **Enter** opens the review with your saved appearance settings. **Esc** cancels. Applying a theme leaves the block preference unchanged.

Each preview uses the candidate’s current sources. The Colors
preview keeps the candidate’s background inside the table. Styles and Syntax
fill the preview pane when color is enabled.
Browsing never applies a theme. Without FZF it uses `gum filter`, or a numbered
menu when neither tool is available or `TERM=dumb`; these fallbacks show the palette
after selection. Backends are chosen once per invocation; selector failures never
launch another backend. FZF ignores inherited
`FZF_DEFAULT_OPTS` and `FZF_DEFAULT_OPTS_FILE` so user bindings cannot bypass the
single-selection interface or Dots presentation controls. It reads the published
`$XDG_STATE_HOME/dots/current/theme/fzf.sh` (default
`~/.local/state/dots/current/theme/fzf.sh`) through the shared literal color parser,
not by sourcing shell code, and supplies its colors explicitly to FZF. The picker frame retains published colors while the preview follows source edits. Missing
published colors leave FZF defaults; malformed color data refuses selection.
`NO_COLOR` and Dots color controls still apply, including explicit `always` precedence.

After selection, review **Colors**, **Styles** or **Syntax** and choose **Back**, **Apply** or **Cancel**,
using Gum when available (even after FZF browsing), otherwise a numbered menu.
Back is the default. Only Apply invokes the existing `set ID` publisher and app
reloads; no wallpaper change is requested. Back returns to the catalog, and Cancel
exits successfully without changing state. Selector output must match an offered
ID, and preview failure prevents publication. The plain menu accepts a numbered
choice, Enter for the indicated default, and Escape or Ctrl-D to abort.

Explicit Cancel exits 0; plain-menu Escape/EOF and Ctrl-C exit 130. Gum 2.0 returns
1 for Escape as well as runtime errors (Escape leaves filter input first, then
another Escape quits); Dots preserves this ambiguity. Other selector failures,
invalid selections, empty catalogs and noninteractive calls exit 1. In scripts use
`dots theme list` and `dots theme set ID` instead. Gum widgets honor inherited Gum
colors and Dots color/icon controls; the switcher does not source `gum_env.sh`.

## Presentation

`dots theme --help` and `dots theme bg` show colored help with subcommand descriptions,
derived from the same static metadata as completion. In terminals, `list` marks the
current theme and shows a count, `show` displays true-color swatches beside hex
values, `set --dry-run` formats the planned paths, and background listings show
readable names/paths. Successful wallpaper actions report the chosen image.
Theme operations use the existing success/error styles.

Automatic color honors NO_COLOR, TERM and the output stream. Override it with
`dots --color=always theme show nord` or disable decoration with
`dots --color=never --icons=never theme list`. Forced color/icons select the human
view even when redirected. Unforced piped listings retain their plain formats.
`current`, `dir`, `color`, `bg current` and `init` retain their machine-consumable
values under every presentation setting; explicit ANSI color formats remain
intentional ANSI output. Native palette queries use the same output policy.

## Application connections

The stable path is `${XDG_STATE_HOME:-$HOME/.local/state}/dots/current/theme`, a symlink
to a complete generation. Kitty includes `~/.local/state/dots/current/theme/kitty.conf`
and a local `dots-theme.conf` connector for nondefault XDG state roots. Tmux uses its
local connector. Btop selects `dots.theme`; Yazi selects the `dots` flavor. Bat reads
the generated `Dots` theme and per-generation cache through shell initialization.
Existing app settings and Neovim transparency remain in their source configurations.

On selection, the publisher reads enabled `${THEME}` links from the effective profile. Their targets cover configured applications such as Kitty, tmux, btop, Git, Bat, Yazi, Vivid, Termux, Claude Code, Pi, Codex, eza, Television, and Leaf. Custom rows use the same destination checks and rollback. The `theme:yazi` mapping preserves an existing correct flavor directory link. Setup and publication can convert a real `dots.yazi` directory when it contains exactly the two expected links from the earlier profile. Extra entries or changed children require manual review. Connector sources retain the stable `current/theme` path across theme changes. See [file mappings](files.md#ownership-and-formats).

Termux settings reload when available; an existing tmux server reloads the generated
colors; Kitty remote control is used only when KITTY_LISTEN_ON is supplied. Reload
failures report that colors were published and can be retried with `refresh`. Apps
without a running reload adapter pick up the files through their normal startup.
No terminal/editor process is restarted and no plugin or package is installed.

### eza

`default/themed/eza.yml.tpl` generates `eza.yml`, adapting the categories and bold permission attributes from `config/eza/themes/catppuccin-mocha-mauve.yml` to the selected semantic palette. SELinux colors use `security_context.selinux`. Git states use resolved shared Git roles, including user `file-colors.toml` overrides; `git_<role>_eza` tokens translate `reset` to eza's `default` foreground. Both branch categories use the branch role, and type changes use the modified role. The supplied reference remains available as a separate theme.

Publication connects an existing eza directory's `theme.yml` to the active generation's `eza.yml`. Directory resolution is `DOTS_APP_EZA_CONFIG`, then `EZA_CONFIG_DIR`, then `${XDG_CONFIG_HOME:-$HOME/.config}/eza` on Termux/Linux/WSL or `%APPDATA%/eza` on native Windows. The fallback when APPDATA is absent is `~/AppData/Roaming/eza`. Paths must be absolute without control characters or `.`/`..` components; no tilde expansion is performed. `DOTS_APP_EZA_CONFIG` changes Dots' destination only: set eza's `EZA_CONFIG_DIR` to the same location when using that override.

Existing files and symlinks are backed up through the publisher journal; real directories at `theme.yml` are refused. Normal publication creates no eza directory, requires no eza executable, and does not restart a process. Subsequent eza commands read the theme. The generated repository connector is ignored by Git. A trusted bundled `eza.yml` override takes precedence over personal `themed/eza.yml.tpl` inside the resolved profile and the default template, matching other app artifacts; native Dots configuration uses its platform config root.

Dots leaves LS_COLORS, EZA_COLORS and aliases unchanged. As described in the [upstream theme guide](https://github.com/eza-community/eza-themes#readme), these environment colors override theme file colors, with EZA_COLORS taking precedence over LS_COLORS. Native Termux eza acceptance and pending Windows checks are recorded in [testing](testing.md#eza-theme).

### Vivid and Fast Syntax Highlighting

`default/themed/vivid.yml.tpl` and `default/themed/fsh.ini.tpl` generate `vivid.yml`
and `fsh.ini` in each published generation. Both follow the shared palette and the
normal template/override precedence. With the existing config directories present,
publication connects `${XDG_CONFIG_HOME:-$HOME/.config}/vivid/themes/dots.yml` and
`${XDG_CONFIG_HOME:-$HOME/.config}/fsh/dots.ini` through the same backup journal.
These machine-local links are ignored when config directories link into this repository.

Checkout setup installs the FSH directory and connector even on a fresh clone;
the tracked `config/fsh/README.md` preserves its source directory. Theme refresh
keeps the existing-directory opt-in rule for standalone app connectors. Both
setup and refresh verify required generated outputs before reusing a matching
input fingerprint, and validate new outputs before publication. Missing or
nonregular artifacts trigger a new generation without editing the old payload.

Directories use blue, executables and shell commands green, links/options/escapes
cyan, ordinary files and paths foreground, comments and unimportant files muted,
source files and archives yellow, configuration files and numeric syntax orange,
and media and shell keywords magenta. Broken links and syntax errors use `error`.
FSH path separators inherit the surrounding path style, including blue and bold for directories; the default template leaves `pathseparator` empty. FSH strings use `bright_green`, matching the shared bat syntax template. Special
permissions and devices have separate styles using the same palette. Vivid's
filetype database supplies extension and filename coverage; a custom database
continues to control classification.

After `dots theme refresh`, open a new shell or reload the shell configuration once
to load the updated adapters. All shell adapters read the published `ls_colors`
artifact; Bash/Zsh update it at the next prompt after publication. Completion and
fzf-tab consume that value. Vivid generation happens during publication, so shell
startup does not run Vivid for new generations. `vivid generate dots` remains
available through the connector. Without Vivid, publication supplies basic file
types and explicit suffixes. A present but failing Vivid aborts publication and
retains the previous generation. Older generations and session-only selections
retain their compatibility fallback. FSH is a Zsh-only integration.

The FSH route adapter loads from the literal Dots checkout path, including Unicode paths in the C locale; it does not derive filesystem paths from prompt-formatted display text.

Generated font styles support older Vivid parsers through scalar compatibility
mode; Vivid 0.10+ retains combined category attributes. Setup/publication emits
one compatibility notice on stderr, while exact core and explicit suffix styles
remain intact in the final LS_COLORS. Custom templates retain precedence and are
not rewritten. See [Vivid compatibility](file-colors.md#vivid-compatibility) for
the selection order, diagnostics and recovery commands.

FSH's native INI loader builds validated theme data in the Dots Zsh cache. The
adapter saves a regular copy to `$FAST_WORK_DIR/current_theme.zsh`, so FSH loads
Dots directly at the next startup, before the Dots hook. Both lines from
`fast-theme --show` report `dots`. After plugin initialization and on published
theme changes, the adapter checks for updated colors and saves them atomically;
identical copies are left untouched. The configured `FAST_WORK_DIR` is retained.

FSH failures identify unavailable generated data, loader/cache compilation or
startup-cache persistence, and show the relevant path and repair action. The
same failure is reported once per generation in a shell; success resets that
suppression. A missing artifact retains last-good saved colors when available.
Explicit session-only palettes retain their fallback without a setup warning.
No theme generation or installation runs during startup or prompt refresh.

Before replacing a non-Dots startup selection, the adapter preserves its script
and compiled companion (including symlink identity) in a private
`$FAST_WORK_DIR/.dots-theme-backup.XXXXXXXX` directory. It invalidates stale
`current_theme.zsh.zwc` code so an older compiled selection cannot override the
new source. Directory conflicts and preparation failures refuse replacement.
Backups are retained; restoring one requires disabling automatic Dots FSH loading
first, otherwise a later successful theme load will save Dots again.

Explicit FSH overlays remain in the work directory and are reapplied. Secondary
theme styles are included in the saved script; the default empty `secondary`
keeps nested command substitutions and `eval` expressions on the same palette.
Malformed input keeps the previous theme and reports an error. Missing current
artifacts and session-only palette selections retain the last successfully saved
Dots colors without overwriting the startup file. The saved script works even if
the separate Dots build cache has been removed. Neither integration installs
dependencies.

### Codex and Codex-Termux

Codex uses the shared `default/themed/bat.tmTheme.tpl`, including its normal
personal-template and bundled-theme override precedence. No separate syntax
palette or duplicate template is maintained. When
`${CODEX_HOME:-$HOME/.codex}/themes` exists, publication links `dots.tmTheme` there
to the stable active `bat.tmTheme`, also used by bat and Yazi. `CODEX_HOME` must be
an absolute path without control characters or `.`/`..` components; a literal
`~/` is not expanded. Supply the same home to Dots and Codex.

For first-time setup:

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/themes"
dots theme refresh
```

Select **dots** in Codex's `/theme` picker, or set `theme = "dots"` under `[tui]`
in that Codex home's `config.toml`. The publisher never edits this setting or
creates Codex directories. It backs up existing connector files/links, refuses
real directories, and retains the connector on unchanged refresh. Future theme
publications change the shared artifact; open a new Codex session to load it.
Automatic reload inside running Codex sessions is not guaranteed.
Custom-theme discovery and selection were verified with Codex 0.162.1 in an
isolated native Termux session; visual contrast across all palettes remains a
manual check.

Codex-Termux and Neovim's Codex launcher inherit the same Codex configuration;
there is no wrapper-specific theme setting or launcher override. The existing
Neovim OSC foreground/background adapter remains responsible for terminal color
queries. Custom `.tmTheme` files control code-block and diff syntax highlighting,
not every TUI widget or desktop-app appearance. See the
[official Codex theme documentation](https://learn.chatgpt.com/docs/cli-customization).

### Clink on Windows

Dots renders [dots.clinktheme.tpl](../default/themed/dots.clinktheme.tpl) into
each generation. The Windows profile links `%LOCALAPPDATA%\clink\themes\dots.clinktheme`
to `current/theme/dots.clinktheme`. The `themes` directory is an ordinary
directory for other Clink themes. The destination follows the Clink profile
when `CLINK_PROFILE` or the Dots app-directory override is set.

Run `clink config theme show dots` to preview the colors. To apply them to
the current Clink profile, run `clink config theme use dots`. Clink copies
theme colors into its settings when you use a theme. After changing the Dots
palette, run the same Clink command to apply the new colors.

For a checkout that installed the old whole-directory link, preview
`dots files uninstall --component files --resource windows:clink-themes --dry-run`.
If it shows the expected Clink directory link, repeat with `--yes`. Then run
`dots files install --component themes --resource theme:clink --dry-run` and
apply with `--yes`. The original reference themes stay in the checkout.
For custom colors, override `dots.clinktheme.tpl` in the personal `themed`
directory and refresh the Dots theme.

### Rainmeter on Windows

Dots renders `default/themed/rainmeter.inc.tpl` into each generation as
`rainmeter.inc`: a Rainmeter `[Variables]` section with `Dots_<role>` values
(`background`, `foreground`, `accent`, `muted`, `cursor`, the named colors,
their `bright_` variants and `color0`–`color15`) as `RRGGBB` without `#`,
plus `Dots_theme_id`, `Dots_theme_family` and `Dots_theme_flavor` (`default`
when the theme has no flavor). Templates can use the same identity through
the `theme_id`, `theme_family` and `theme_flavor` tokens. No connector is needed; skins
include `%LOCALAPPDATA%\dots\current\theme\rainmeter.inc` directly, which
always follows the active generation.

The [5ui7e](../profiles/windows/rainmeter/5ui7e) clock uses it when its
settings window's color source is **Dots**. The skin watches the file and
refreshes itself within a few seconds after `dots theme set` or `dots theme
refresh`, and its settings window shows the theme family and flavor, so Dots does
not start or reload Rainmeter. Override `rainmeter.inc.tpl` in the personal
`themed` directory for custom variables.

### Claude Code

Dots renders `default/themed/claude-code.json.tpl` into each generation. The
**Dots** theme uses the palette's light or dark base, prompt accent, text,
status and mode colors. Line and word diff backgrounds use the resolved Git
added and deleted colors blended with the palette background.

For first-time setup, create `~/.claude/themes` (on Windows,
`%USERPROFILE%\.claude\themes`) and run `dots theme refresh`. With a custom
`CLAUDE_CONFIG_DIR`, create its `themes` directory and give both applications
the same absolute config path. Publication connects an existing directory's
`dots.json` to the active generation through the normal backup journal.

In Claude Code, open `/theme` and select **Dots**. If the directory was
created during an open session, restart Claude Code once. Changed publication
renews the link for Claude's file watcher. To customize the colors, edit a
personal `claude-code.json.tpl` and refresh. A bundled palette's
`claude-code.json` takes precedence over both templates.

### Pi

`default/themed/pi.json.tpl` renders a custom Pi theme named `dots` to `pi.json`
in each generation. It maps UI, Markdown, syntax and export colors to the shared
palette, including light/dark appearance. Panels use `lighter_background` rather
than fixed Mocha tints. Personal `pi.json.tpl` templates and bundled `pi.json`
overrides follow normal precedence and invalidate the publication fingerprint.

When `${PI_CODING_AGENT_DIR:-$HOME/.pi/agent}/themes` exists, publication links
`dots.json` there to the active generation's `pi.json`. The agent directory must
be absolute, without `.`/`..` components; `~` and `~/` are expanded. It is not an
XDG config path. No Pi executable is required, and no settings file is rewritten.
For first-time setup with the default directory:

```bash
mkdir -p ~/.pi/agent/themes
dots theme refresh
```

In Pi, run `/reload` and select **dots** under `/settings` → **Theme**. Alternatively,
set `"theme": "dots"` in Pi's settings. With a custom agent directory, create its
`themes` subdirectory and supply the same `PI_CODING_AGENT_DIR` to both applications.
Missing themes directories are skipped, not created by the publisher.

Pi watches its own themes directory, not Dots' active-state pointer. On changed
publication, Dots atomically renews the Pi connector through the existing backup
journal, notifying Pi to hot-reload the selected `dots` theme. Unchanged refresh
preserves the connector and generation. Other selected Pi themes are unaffected.
The installed Pi 0.99.1 loader/watcher was verified in an isolated Termux fixture;
older versions may require `/reload`. No live Pi process is restarted.

## User themes and wallpapers

```bash
dots theme install https://example.org/owner/theme.git --name my-theme
dots theme update my-theme
dots theme update --all
dots theme remove my-theme
dots theme bg list
dots theme bg next
dots theme bg set /absolute/image.png
dots theme bg set /absolute/image.png --lock-screen
dots theme bg current
```

Git themes live in `${XDG_CONFIG_HOME:-$HOME/.config}/dots/themes/ID`. Installation
accepts HTTPS/SSH Git sources, validates color data in a staged clone, and never
selects automatically. Updates require a managed, clean checkout and fast-forward
history. Removal refuses the current theme. Updates/removals retain prior sources
under `.archives`; `.transactions` records interrupted publication for recovery on
the next lifecycle action. Git hooks and global/system Git configuration are disabled
for these operations. Downloaded scripts/configuration are never sourced. Manual
bundled/user ID collisions refuse selection. Recovery is bounded to theme sources;
there is no generic Git repository manager.

Background discovery includes the selected theme's `backgrounds/`, the resolved profile background directory, and personal `~/.config/dots/backgrounds/ID` (with XDG_CONFIG_HOME respected). [Patina](anodize.md#patina) writes new wallpaper images to the personal directory when invoked with `--theme ID` and the default output path. `next` cycles images;
`select` reapplies the remembered image or the first; `switcher` uses optional fzf.
The background picker uses fullscreen FZF with the prompt and list at the top,
overriding inherited height, layout, margin and padding settings.
It displays and searches only basenames without their final
extension, retaining full paths internally (including for duplicate labels).
Optional Chafa renders the hovered image as terminal symbols in a bottom
preview occupying 70% of the height, scaled to the largest fit while preserving
aspect ratio (no stretching or cropping), and explicitly shown by default even when
inherited FZF options hide previews. Without Chafa, selection works without a
preview. Hovering does not apply the wallpaper; accepting a selection does.
Cancellation or an invalid selection makes no wallpaper/state changes. Raw
`bg list` and `bg current` output retains full paths.
PNG, JPEG, WebP and BMP are supported. Android uses `termux-wallpaper` (Termux:API),
Wayland uses `swww img`, and X11 uses `feh`; adapters are capability-checked and have
a 15-second timeout. `--lock-screen` supports Termux and native Windows and does not replace the stored
home-wallpaper selection. Windows uses the OS-owned 64-bit PowerShell WinRT adapter,
checks support before creating a journal, and passes the image path as literal JSON.
The journal-owning controller owns the setter process and its deadline directly.
WSL and video wallpapers are unsupported. Native PowerShell also provides a Windows
desktop wallpaper adapter; see [native PowerShell](powershell.md). Native API
availability and owned-file asynchronous projection are verified separately from
the pending visible lock-screen acceptance; no test sets a real lock-screen image.
A failed adapter preserves the previous successful record, but an external API may
have changed the device before failing; prior wallpapers are not backed up. Actions
are explicit and journaled, never automatic consequences of ordinary palette set.

## Native palette compatibility


| Family | Flavors (default first) |
| --- | --- |
| `catppuccin` | `mocha`, `macchiato`, `frappe`, `latte` |
| `tokyonight` | `night`, `storm`, `moon`, `day` |
| `rose-pine` | `main`, `moon`, `dawn` |
| `kanagawa` | `wave`, `dragon`, `lotus` |
| `gruvbox` | `dark`, `light` |
| `pywal16` | `current` (imported generated colors) |

Fixed palettes retain upstream color names. Each fixed family has `SOURCE.md`
and upstream license text beside its metadata. Pywal16 has no fixed palette: see
[its import contract](#pywal16-import).

## Shared discovery

`lib/dots/themes/discovery.bash` is the data-only reader shared by listing, the switcher, current-ID queries, native palette views and completion. Loading it performs no scans or command dispatch; discovery happens only when requested. Flat listing validates and deduplicates IDs, while completion retains its existing literal filename hints, including duplicates and invalid names. These hints do not authorize selection: the loader still rejects invalid IDs and duplicate bundled/user themes. Native flavor views retain metadata validation. No discovery cache or shell-startup scan is added.

## Color tables

`theme`, `theme colors`, a terminal `theme show ID` and a shortcut with a flavor
or `show` display the selected source files. By default, the table starts at the
left edge. The top cell spans both columns and shows the theme and flavor in
bold using that theme’s accent color. The background ends at the right and bottom borders.

The first 48 rows show resolved shared colors, followed by any extra shared
hex entries in declaration order. Native colors follow in their original order,
including repeated names. Catppuccin
Mocha has 74 rows. A theme with only shared colors gets one set of rows.
When a palette lacks enough information to resolve background and foreground,
use `theme show ID --native`, `theme colors --native --theme ID` or the shortcut’s
`--native` option to inspect its upstream colors.

`catppuccin --all` shows a table for each flavor. Use `--styles` or `--syntax`
on a shortcut to switch views. Choose one view at a time. Style and syntax
views do not support color filters or exports. The table’s glyph, spacing and
text styles are [Config preferences](configuration.md#theme-color-tables).
The sample in each block uses the row’s exact hex value when color is enabled.
Single-character blocks, the thick frames `▐█▌` and `▐██▌`, and **Inset solid** include a trailing
space before the configured gap. Choose **Solid 2 space**
(`solid-2`) to use the row color as the background of two spaces. **Inset solid**
(`inset-solid`) gives the row-colored `󰚍` two cells on a `darker_background`
backing between `█` and `▌`.

## Color formats and exports

`theme color NAME [FORMAT]` prefers shared values. A shortcut such as
`tokyonight night cyan` prefers native colors and also accepts shared-only names.
For Night, the two queries return `#449dab` and `#7dcfff` respectively.
`tokyonight night bg` queries the native background. Use `tokyonight night blue bg`
for a blue background escape or `tokyonight night --format bg` for a table.
Use `--color NAME` to require a name and `--format` alone to list formats.

| Format | Result for Mocha blue |
| --- | --- |
| `hex` (default) | `#89b4fa` |
| `fg`, `bg` | Actual ESC followed by `[38;2;137;180;250m` or `[48;2;137;180;250m` |
| `24`, `8` | Printable `\e[38;2;137;180;250m` or `\e[38;5;153m` |
| `rgb` | `rgb(137, 180, 250)` |
| `r`, `g`, `b` | `137`, `180`, `250` individually |
| `hsl` | `hsl(217.17, 91.87%, 75.88%)` |
| `hsv` | `hsv(217.17, 45.2%, 98.04%)` |
| `cmyk` | `cmyk(45.2%, 28%, 0%, 1.96%)` |
| `lch` | `lch(72.8, 39.36, 275.4)` |
| `lab` | `lab(72.8, 3.7, -39.19)` |

All formats derive from the selected hex value. Human tables spell out escape
sequences so the values remain visible. Scalar `fg` and `bg` emit the real escape
even in a pipe. File and Git foreground queries accept the same formats when
the resolved foreground is a color.

```sh
catppuccin mocha blue --array -F rgb
catppuccin --all --array
catppuccin --all blue --raw
tokyonight night --native --array
```

`--array` (`-a`) writes one JSON array. Each row records the theme ID, source,
name, format and string value. Filtering on `blue` keeps both rows.

```json
[
  {"theme":"catppuccin-mocha","source":"shared","name":"blue","format":"rgb","value":"rgb(137, 180, 250)"},
  {"theme":"catppuccin-mocha","source":"native","name":"blue","format":"rgb","value":"rgb(137, 180, 250)"}
]
```

`--raw` (`-r`) writes one quoted shell assignment per name, with native values
winning collisions. `--all` prefixes each name with the flavor, for example
`mocha_blue`. PowerShell uses `$dots_color_blue` or `$dots_color_mocha_blue` to
avoid automatic variables such as `$Error`. Use a clean subshell to load trusted
assignments if the current shell already has arrays with those names. Choose
either `--array` or `--raw`. For the single value formerly printed by `--raw`,
omit both switches.

## Native palette queries

`dots theme list --families` lists native family names. `dots theme list --flavors FAMILY` lists that family's flavor names; these two filters are mutually exclusive. Plain redirected output is one identifier per line. Human views use the shared theme presentation. Pywal16 flavor discovery does not require generated input. Unknown families fail with a diagnostic.

`dots theme show ID --native` previews upstream palette names and values. `dots theme color COLOR [FORMAT] [--theme ID] --native` queries that map exclusively. Without `--native`, color queries prefer application semantic colors, falling back to native names. This distinction matters when the same name has different upstream and application values. Generic themes use their existing engine palette representation. See [color formats and exports](#color-formats-and-exports) for the supported values.

## Migration from plural commands

`dots theme` owns collection management: `list`, `switcher`, `install`,
`update`, `remove`, and `plugins`. The old `dots themes` routes are removed;
replace that command prefix with `dots theme`. Bare `dots theme` retains its
current-theme summary; `dots theme --help` shows the unified command family.

Use `theme` for a current-theme summary, `theme current` for the plain full ID,
and `theme color`, `show`, `set`, `refresh`, or `bg` for current-theme operations.
`theme show` defaults to the selected theme; an explicit ID previews another.
Its human view and `theme colors` show the same live color table. Use
`theme show ID --styles` or `theme colors styles --theme ID` for file and Git rules,
and `--syntax` or `theme colors syntax --theme ID` for the inert syntax sample.
The launcher offers the three reports under Theme. See
[human color views](file-colors.md#human-color-views) for snapshot and redirect behavior.
`theme list` and `dots theme list` list the same selectable IDs; `--families`
and `--flavors FAMILY` provide the corresponding filters. Full IDs remain the
selection interface. Family commands retain native flavor queries and explicit
`set`. Internal callers use `dots-theme-current`; the old `current_theme`
wrapper has been removed.

Exit statuses remain 0 for success, 1 for data/publication errors, and 2 for invalid arguments. Diagnostics use stderr. Initialization defaults to Zsh and remains sourceable with `--shell bash|zsh|fish`.

Each legacy family has `themes/IDENTIFIER/theme.toml` and `flavors/FLAVOR.toml` links. Flat variants own the native data in `palette.toml`.
The root can be selected with `DOTHEMES`, then `THEMES`; otherwise it is relative
to the installed engine. Family identifiers allow internal hyphens (`rose-pine`);
flavor identifiers use `[a-z][a-z0-9_]*`. Native color keys use
`[a-zA-Z_][a-zA-Z0-9_]*`, including Kanagawa's `sumiInk3` and Rosé Pine's `_nc`.
Persisted `theme-flavor` identifiers split at the final hyphen.

A flavor contains only ordered color assignments:

```toml
rosewater = "#f5e0dc"
blue = "#89b4fa"
base = "#1e1e2e"
```

The example is abbreviated; Catppuccin requires its existing 26 named colors.
Its flavors are Mocha, Macchiato, Frappé (`frappe`), and Latte.

Metadata separates names and integrations from color values:

```toml
name = "Catppuccin"
default_flavor = "mocha"
[roles]
background = "base"
foreground = "text"
muted = "overlay0"
accent = "mauve"
selection = "surface1"
error = "red"
warning = "yellow"
info = "blue"
hint = "teal"
[integrations]
nvim = "catppuccin"
vivid = "catppuccin"
```

All nine roles are required and must reference colors in the selected flavor.
Optional `[roles.FLAVOR]` tables override individual mappings, useful when a light
variant has different native names. Querying, previewing and initialization discover
theme files without hardcoded family lists. Native families use their matching Neovim adapter. Other flat variants use the
built-in generic highlight adapter without executing downloaded code. Adding another app integration is an
explicit adapter change; metadata cannot run commands. `vivid` records the integration
identity for compatibility. Published generations use the shared Vivid Dots template
for every palette. Old generations and session-only Catppuccin selections retain
their named Vivid theme and inherited-entry fallback. New generations follow the
[file-color publication contract](file-colors.md).

The supported TOML subset includes bare keys, double-quoted strings without
escapes, single-quoted literal strings, blank lines, full-line/trailing comments,
and the `roles`, `roles.FLAVOR` and `integrations` tables in metadata. CRLF is accepted. Colors
must be six hex digits prefixed with `#`. Duplicate keys/tables, unknown metadata
keys, missing roles, control characters, arrays, numbers, multiline strings,
escapes and other unsupported TOML constructs fail with file/line diagnostics
where applicable. Palette input is never sourced or evaluated.

## Pywal template export

Run `dots theme refresh` to render your existing Wal templates from the current Dots theme. After that, selecting a different theme updates them automatically. The bundled Termux, Linux, WSL, and Windows profiles enable the `pywal` plugin. It runs when `wal` is on PATH.

Each theme publishes a `pywal.json` colorscheme containing its resolved background, foreground, cursor, and sixteen ANSI colors. To locate or inspect it, run:

```sh
dots theme files path pywal.json
dots theme files show pywal.json --raw
```

The default scheme comes from `default/themed/pywal.json.tpl` and follows the usual Dots template override rules. A custom `DOTS_THEME_TEMPLATES` directory can supply its own `pywal.json.tpl` or use the shipped Pywal template. Wal reads its own templates from `$XDG_CONFIG_HOME/wal/templates` (normally `~/.config/wal/templates`) and writes them under their existing names in `$PYWAL_CACHE_DIR` (normally `~/.cache/wal`). After editing a Wal template, run `dots theme plugins run pywal` to render it again using the published scheme. The export runs quietly and preserves the wallpaper and live terminal colors. [Pywal template syntax](https://github.com/eylles/pywal16/wiki/User-Template-Files)

The default scheme carries colors only. Pywal16 uses its `None` placeholder for `{wallpaper}` in templates while leaving the displayed wallpaper in place. Wal also replaces its cached palette. Selecting `pywal16-current` will therefore import the most recent export, whether it came from Dots or a separate Wal run. That selection is import-only, so its source files and wallpaper metadata survive a Dots refresh. To stop future exports for a profile, run `dots theme plugins disable pywal`. [Plugin controls and recovery](theme-plugins.md#pywal-template-export)

## Pywal16 import

Generate a palette using your existing pywal16/wal installation, then publish it:

```bash
dots theme set pywal16-current
# After generating another wallpaper palette, run the same command again.
```

`themes/pywal16/theme.toml` declares `source = "pywal16"`; the comment-only
`flavors/current.toml` is a discovery marker. Bash reads `DOTS_PYWAL_FILE` when set,
otherwise `$PYWAL_CACHE_DIR/colors.sh`, otherwise
`${XDG_CACHE_HOME:-$HOME/.cache}/wal/colors.sh`. The reader accepts literal,
single- or double-quoted `#RRGGBB` assignments for `background`, `foreground`,
`cursor` and `color0` through `color15`. All 19 are required and unique. It rejects
NUL, exports over 64 KiB, malformed recognized assignments, and missing colors;
other export lines are ignored. It never sources shell/Vimscript, executes `wal`,
changes wallpapers, or watches the cache. The native controller imports `colors.json` from `PYWAL_CACHE_DIR`, with the same XDG cache fallback. Both importers resolve a relative `PYWAL_CACHE_DIR` under the user's home, where the plugin runs Wal. An explicit relative `DOTS_PYWAL_FILE` on Bash is relative to the caller's working directory.

Missing/invalid input refuses publication before state creation. Source changes
during generation refuse the switch. Published snapshots keep working after the
cache changes or disappears. `show`/`color` query the current export, while `init`
loads the published selection. Bash/Zsh/Fish can list and complete the `current`
flavor without an export; color completion requires valid input.

## Selection and generated data

Read-only selection and startup use the published generation, otherwise
`DOTS_THEME_DEFAULT` from [Dots settings](shell-environment.md). Legacy `.default`
and `.theme` files are not read or imported. `DOTS_THEME_SELECTION` remains an
explicit session-only override used by `set_theme ID`.
`change_theme ID` persists through `dots theme set`, then updates the calling Zsh.

State lives in `${XDG_STATE_HOME:-$HOME/.local/state}/dots/themes`. Its legacy `current`
token is maintained for compatibility; readers prefer the stable sibling
`dots/current/theme` link. Publication journals restore both pointers on failure. Each `generations/g.*` directory contains its
selection, fingerprint, `palette.json` (schema 1), `init.zsh` (also Bash compatible), `init.fish`,
previous-generation token, and journal status. Readers load one complete generation.
The JSON carries theme, flavor, ID, adapter, mode, native palette values and resolved hex `roles`; it contains no executable
Lua or machine paths. Neovim uses its JSON decoder, not a second TOML parser.

Generations are immutable snapshots. After editing palette files, run `set` again
to publish the changes, including when keeping the same theme/flavor. The fingerprint
covers native flavor files, selected semantic palette and app data, personal/default
templates, metadata and Bash generator modules, plus the input export for pywal16.
Background images do not invalidate palette generations. Unchanged selection
and fingerprint, with all connectors correct, cause no changes to the generation or active pointer. `current` and initialization read the published snapshot even if palette source
files are temporarily invalid. Explicit palette queries read the source files. Previous
complete generations are retained; no automatic pruning or general undo command
is provided. To return to a previous flavor, use `set` with that flavor.

Legacy initialization caches live under `${XDG_CACHE_HOME:-$HOME/.cache}/dots/themes`.
These are disposable generated data, keyed by content and shell. Publication uses
a temporary file and rename. Bash arithmetic handles integer conversions; AWK
batches fractional conversions for each palette while preserving legacy rounding.
Basic help and hex/RGB queries do not require AWK. Initialization needs AWK and
`sha256sum`; switching additionally requires `flock`, `sync -f`, and standard
file utilities. Dependencies are required only on the paths using them.

## Shell and Neovim behavior

`theme init` generates shell data. Family `init` uses the chosen flavor.
Bash and Zsh expose `dots_palette` for native values and `dots_roles` for roles.
The named color arrays combine native extras with resolved shared values,
which win collisions. In TokyoNight Night, `${cyan[hex]}` and
`${dots_palette[cyan]}` therefore differ. Each array has exactly the
[14 format keys](#color-formats-and-exports). Fish uses `dots_color_NAME_FORMAT`
alongside the native `dots_color_NAME` and `dots_role_NAME` variables.

```sh
printf '%s\n' "${blue[rgb]}"
printf '%sBlue text%s\n' "${blue[fg]}" "$rst"
printf '%sBlue background%s\n' "${blue[bg]}" "$rst"
printf '%s\n' "${blue[24]}"
```

Zsh also accepts `$blue[bg]` directly. The independent `$esc` and `$ESC` scalars
hold a single escape character. `$rst` and `$RST` hold the SGR reset. They remain
usable when named color shortcuts are disabled.

**Migration.** Replace old `[esc]` uses with `[fg]` and use `[24]` or `[8]` for
printable escapes. The former `name`, `esc`, `ansi-*`, `rgb-*`, `brightness` and
`luminance` CLI formats and array keys have been removed. `rgb` now returns a
labeled function string. Template RGB triples remain comma-separated.
Existing published generations keep their original keys until the next
`theme refresh` or theme selection. Refresh publishes application settings too.
Use it when ready to upgrade, then allow the shell to load the new generation.

Switching removes obsolete unprefixed arrays owned by Dots. The first reload from the older Catppuccin initializer uses its palette-name list to remove stale colors. Catppuccin initialization still supplies fixed-flavor arrays such as `${mocha_blue[hex]}` and `${latte_blue[hex]}` with their original values; switching away does not remove them. Fish clears obsolete formatted variables when it reloads.

Direct array names must start with a lowercase ASCII letter (optionally preceded by one underscore) and contain only ASCII letters, digits, or underscores. Shell special parameters, Dots control names, adapter locals, `esc`, `rst`, and the `_dots_`, `dots_`, `catppuccin_`, `mocha_`, `macchiato_`, `frappe_`, and `latte_` prefixes are reserved. A conflicting color name fails Bash/Zsh initialization and publication before replacing the active generation; rename that palette key. Existing shared color names intentionally occupy global shell variables.

The library-owned shell adapters load published initialization at startup. Native
Fish, Nushell, Xonsh and PowerShell also consume the published `shell.tsv` data;
see [the shell environment contract](shell-environment.md). Bash and Zsh retain
their sourceable initialization. Their prompt hooks check the
published generation with builtins on the unchanged path and reload only when it
changes. Bash compares the active link with the loaded generation directory;
resolving a changed link may invoke readlink once. The hooks preserve the previous
command's status, existing hooks and FZF options; Zsh also retains autosuggestion
styling. Existing Catppuccin shell sources remain in use. Fish receives explicit
initialization output and does not install an automatic theme hook.

The local Anodize.nvim plugin renders shared native and generic palettes in
`config/nvim`. Its source defaults to `~/repos/Anodize.nvim`, overridden by
`ANODIZE_NVIM_DIR`. It reads validated JSON without CLI calls, watches stable state
parents and handles focus/resume. `:DotsThemeReload` delegates to its active-only
reload; after manually choosing another colorscheme, use `:colorscheme anodize`
to return. No old native-adapter focus loader runs alongside it.

Dots owns transparent main windows, opaque floats, terminal-color opt-out,
15% inactive foreground dimming, Mocha exceptions and other personal highlights.
Lualine uses the Anodize palette without layout changes. Dashboard role updates
preserve animation phase and lifecycle. Missing/invalid shared state uses the
plugin fallback initially and retains last-good colors on reload. An unavailable
local plugin reports its path and falls back to bundled habamax. Optional native
plugins remain available for manual selection; they are not Anodize dependencies.
See [Neovim integration](anodize.md#neovim-integration) and the nested configuration
README. No downloaded theme code is executed and no plugin is installed by the
reader or CLI.

Shared sourceable theme helpers live in `lib/dots/themes/shell.bash`; shell
configuration normally loads them through `dots init`.

## Anodize authoring and consumer colors

[Anodize](anodize.md) creates editable themes using the existing flat theme layout and publisher. Saving and applying are separate operations. Published schema-1 `palette.json` includes an additive `colors` object containing normalized named hex colors and ANSI aliases; existing `palette`, `roles`, and `adapter` fields remain available. The publisher fingerprint includes engine source changes, so a subsequent explicit apply creates an updated generation when necessary. No automatic live theme switch is performed by this source update.

## Theme-owned usage colors and file styles

Family help and native palette previews use the addressed theme's explicit
foreground/background. Bare family help follows the active flavor when it belongs
to that family, otherwise the family's default. This changes presentation only;
existing palette-query and activation defaults remain unchanged. Explicit flavors
always choose their own palette. Themed help lines reset styling, wrap on narrow
terminals, and use readable text contrast while preserving actual swatch colors.
`logo.txt` artwork retains its authored SGR colors when it contains ANSI
foreground/background colors; otherwise it receives the theme color. Bold and
reset codes alone do not count as embedded colors. Width checks ignore SGR codes,
and authored multiline styling is isolated with a reset before and after the logo.
Other terminal controls are sanitized; disabled color strips all styling.

`--color=none` aliases `never`; family commands accept the equals form anywhere.
`--color NAME` / `-c NAME` still query palette colors. Raw values, JSON, Lua,
completion and init output never acquire decoration. Plain help remains usable
if the palette is unavailable. See [file colors](file-colors.md) for the new
`theme colors` commands, customization layers, full styles and portable exports.

## Explicit checkout setup

[Checkout installation](installation.md) reuses immutable theme and generated-command preparation, then publishes state pointers and profile connectors through the shared file Store. Prepared generations carry `staged` status; normal theme recovery leaves them to the owning file journal. The current theme/default is preserved. Fixed app connector definitions are shared through `lib/dots/themes/connectors.tsv`; btop's generated connector is now ignored. Setup creates declared missing parents and suppresses application reloads, wallpaper actions and plugin hooks. Normal theme commands keep their existing publication behavior.

### CLI file-style projection

Theme publication now also writes internal `file-styles.tsv` beside `colors.json`,
`colors.lua` and `ls_colors`. The header is `dots-file-styles<TAB>1`. Subsequent
rows have four tab-separated fields: group, literal key, numeric SGR sequence and
case mode (`-`, `exact`, `fold`). Groups are `type`, `extension`, `mime`, `suffix`
and `default_mime`, in matching-priority order. Suffix case collisions are resolved
by the existing file-style matching policy before publication. The projection is
data, never executable shell source; it does not change export JSON/Lua schemas.
Ordinary CLI views only read published artifacts. A normal refresh supplies the
new projection; older publications remain usable through the documented fallback.

### CLI Git-style projection

Theme publication also writes `git-styles.tsv` atomically with the same generation. Its header is `dots-git-styles<TAB>1`; subsequent rows contain a lowercase role key and numeric SGR sequence separated by one tab. This output name is reserved against custom templates. Git styles use the existing fingerprinted rule inputs. `file-styles.tsv` and LS_COLORS remain independent.

The shared Bash presentation layer lazily reads this bounded regular data file once per colored Git command. It rejects symlinked payloads, oversized data, malformed rows and duplicate keys, and never sources the contents or invokes Python/theme resolution to render a row. Missing roles use terminal defaults. The [Git styles reference](file-colors.md#git-styles) owns the role list and public export interface.

The Dots Yazi plugin exposes live Lua references such as `dots.colors.background`, `dots.colors.git.repo`, `dots.colors.type.dir`, and `dots.colors.mime["image/*"]`. These resolve from the existing `colors.json` publication at setup and refresh; no second Lua template is needed. The existing `colors.lua` export remains available to other Lua consumers. `dots.colors()` and `dots:colors()` still return the loaded palette. Header defaults and per-file Git indicators use shared Git roles; explicit configuration and `th.git` overrides retain precedence. Update remote-installed plugin runtime through `ya pkg`, so its revision and hash remain package-manager owned.

The default `blastoff.toml.tpl` publishes a Starship-compatible Dots palette. `{{ git_colors_starship }}` is a data-only expansion of resolved Git foreground shortcuts into flat `git_*` entries; palette names otherwise match the semantic theme names. The optional [Starship plugin](theme-plugins.md#starship-and-blastoff-starship) merges the palette into existing configuration after publication, including explicit unchanged-theme refreshes. It never replaces module configuration with the template.

### Git and Delta default template

`default/themed/gitconfig.tpl` publishes a theme-only Git include, connected as
`${CONFIG}/git/dots-theme.gitconfig` when the Git config directory exists. The
common Git config includes it after fallback colors; the platform overlay remains
last. Personal settings are not regenerated. See the [Git config guide](../config/git/README.md).

Literal `{{ git_<role> }}` tokens resolve configured Git foregrounds. Their
`_delta` variants translate `reset` to Delta's `normal`. For semantic colors and
Git foregrounds, `<name>_blend_10` and `<name>_blend_25` blend that percentage into
`background`, rounding each RGB channel with integer half-up rounding. A reset
foreground blends as background. These template-only expansions do not change
exported palette namespaces and do not execute expressions. Normal attributes
remain explicit in the template. Unknown tokens still fail preparation.

Prepared generations expose the existing bat cache at `delta-cache/bat`; Git's
Delta commands set a process-local XDG cache root and request Dots syntax. Missing
cache uses the normal Delta invocation. The standard bat cache is never replaced.
Use the [template skill](../.codex/skills/dots-theme-template/SKILL.md) when adding
other default consumers.

## Verbose application output

`dots theme set ID -v`, `dots theme refresh --verbose`, `dots theme refresh --commands-only -v`, and `dots theme switcher -v` add action details on stderr. Standalone `theme` forwarding and family/flavor `set` helpers preserve the flag. The switcher passes it into Apply; selection previews and cancellation remain read-only.

Verbose output shows preparation/render/cache phases, source -> destination links, connector recovery copies retained in generation journals, publication, reload/plugin outcomes and concise unchanged/skipped reasons. Already-current generations are explained without claiming new backups or links. Rollback is reported separately from completed writes. Default output, selector styling, approvals and mutation behavior remain unchanged. Resource colors/icons and progress use the [shared contract](presentation.md#verbose-operations). `set --dry-run -v` describes planned connections without writes; this does not add dry-run support to refresh or switcher. Theme collection downloads/removal, background selection and data-query routes do not gain verbosity.

## Native PowerShell publication

The native frontend provides literal palette queries, theme/family commands, generated `.ps1` commands, native initialization, selection/refresh, source operations and background selection. It shares file-color rendering, semantic presentation, progress, FZF snapshot previews and the guarded file transaction engine. Setup renders without desktop effects; explicit publication may run enabled native hooks and supported app notifications. Windows wallpaper uses its desktop API and an explicit WinRT lock-screen adapter; GTK/Qt and tmux actions retain explicit platform limits. User `.ps1` hooks are native Windows-only; downloaded themes remain inert. See [native PowerShell](powershell.md) for implementation status, state paths and native acceptance requirements.

Anodize-created user themes share the normal user theme root and discovery rules.
Explicit built-in saves and promotion are described in [Anodize](anodize.md#interactive-authoring-and-previews).
Duplicate bundled/user IDs remain errors; promotion moves by default and copies
require a different ID. Saving or promoting does not activate a theme.


### Television

`default/themed/television.toml.tpl` generates `television.toml` with all 19 color fields from the [upstream Catppuccin reference](https://github.com/alexpasmantier/television/blob/main/themes/catppuccin.toml). It uses the selected Dots semantic palette: normal background/foreground, muted borders, accent input/count/matches, blue/yellow/bright-blue results, the shared selection pair, orange preview title, and magenta/green/blue mode badges with background-colored text. `orange` falls back to `yellow` where the palette omits it. Layout, keybindings, channels and preview commands remain editable Television configuration.

Select the generated theme in Television's config:

```toml
[ui]
theme = "dots"
```

Publication links `themes/dots.toml` to the stable active generation's `television.toml`. Both publishers resolve `DOTS_APP_TELEVISION_CONFIG`, then `TELEVISION_CONFIG`, then an absolute `XDG_CONFIG_HOME/television`, then `~/.config/television` on Termux/Linux/WSL or `%LOCALAPPDATA%/television/config` on native Windows (fallback `~/AppData/Local/television/config`). This Windows default follows [Television 0.15.9's implementation](https://github.com/alexpasmantier/television/blob/0.15.9/television/config/mod.rs), rather than the older APPDATA comment in its example config. Explicit destinations must be absolute with no control characters or dot components; tilde expansion is not performed. Dots' override affects only its connector: set Television's `TELEVISION_CONFIG` to the same directory when using it.

The app config directory must already exist. Publication may create its missing `themes` child through the journal, backs up existing `dots.toml` files or links, and refuses real-directory targets and unsafe parents. Rollback removes transaction-created parents only when safe and empty, preserving new user content. The Bash journal records directory identity; interruption before identity is recorded requires manual inspection instead of guessing ownership. The native publisher uses the shared Store's parent journal. No Television executable is required for publication, and no running Television process is restarted. New launches read the generated theme; `[ui.theme_overrides]` retains Television's normal precedence.

Profile-local `themed/television.toml.tpl` templates override the default; trusted bundled `television.toml` files override both. These inputs participate in generation fingerprints. Use `dots theme set ID --dry-run` to preview and `dots theme refresh` to publish the current selection. Native consumer evidence and outstanding platform checks are recorded in [testing](testing.md#television-theme).


## Leaf

`default/themed/leaf.toml.tpl` adapts every UI and Markdown color field from `config/leaf/themes/catppuccin-mocha.toml` to the selected Dots semantic palette. It uses `ocean` as the dark base and `arctic` as the light base; `leaf_base` and `leaf_badge_foreground` are literal renderer tokens shared by Bash and Python. Surfaces use background variants, ordinary text uses foreground variants, highlights use selection/accent, and dark/light status badges retain contrasting foregrounds. Layout, editor and watch settings stay in Leaf's editable config. The reference theme is preserved.

The generated `leaf.toml` selects `syntax = "dots.tmTheme"`. Publication links both `leaf/themes/dots.toml` to the active `leaf.toml` and `leaf/themes/dots.tmTheme` to the existing active `bat.tmTheme`, sharing syntax scopes with bat, Yazi and Codex. Stock Leaf 1.28.2 only supports bundled syntax names and silently falls back for a file path. Use the [custom Leaf build](leaf-build.md) before selecting this template for matching code colors.

Select the generated theme in Leaf's `config.toml`:

```toml
theme = "themes/dots.toml"
```

Both publishers resolve `DOTS_APP_LEAF_CONFIG`, then `${XDG_CONFIG_HOME:-$HOME/.config}/leaf` on Termux/Linux/WSL or `%APPDATA%/leaf` on Windows. Missing APPDATA leaves the Windows destination unmapped, matching Leaf. Explicit paths must be absolute with no control characters or dot components; no tilde expansion is performed. The Dots override changes the publication destination only; arrange for Leaf to read that location separately. The catalog uses `${APP_CONFIG:leaf}` on Windows.

Refresh requires an existing Leaf config root. It may create only its missing `themes` child, recording directory identity and both links in the publisher journal. Existing files and broken links are backed up; directory conflicts and post-write drift refuse replacement or recovery. Both artifacts participate in setup/uninstall and normal publication. No Leaf executable is needed for generation and no running Leaf session is restarted. Open Leaf again to read a refreshed theme; selected external syntax loads once per process.

Profile-local `themed/leaf.toml.tpl` templates override the default; trusted bundled `leaf.toml` overrides both. These files and shared syntax inputs participate in fingerprints. Preview with `dots theme set ID --dry-run`, then publish with `dots theme refresh`. See [verification and platform limits](testing.md#leaf-theme).

## Generated theme files

`dots theme files` inspects the active published generation without generating a theme, refreshing, recovering, editing or reloading anything. It defaults to `list`; standalone `theme files` and native PowerShell expose the same interface.

```bash
dots theme files
dots theme files list --app yazi
dots theme files info bat.tmTheme
dots theme files show yazi/tmtheme.xml
dots theme files show bat-cache
dots theme files show bat.tmTheme --source
dots theme files path bat.tmTheme
dots theme files path bat.tmTheme --resolved
dots theme files check --json
dots theme files check --consumers
dots theme files browse
```

| Action | Arguments and behavior |
| --- | --- |
| `list` | `[--app APP] [--json]`: artifacts, consumers and connection status. The bare group accepts the same filters. |
| `info` | `FILE [--json]`: source resolution, stable and generation paths, consumers, configured destinations, their actual locations through linked directories, and link values. |
| `show` | `FILE [--source] [--raw]`: highlighted terminal text, directory entries, or the current template/override. Regular-file `--raw` and redirected output preserve accepted UTF-8 bytes. |
| `path` | `[FILE] [--source\|--resolved]`: one absolute path; defaults to the stable active directory. `--resolved` returns the captured generation location. `--source` requires a file and cannot combine with `--resolved`. |
| `check` | `[--app APP] [--consumers] [--json]`: inspect artifacts and connections; opt into confirmed consumer failures with `--consumers`. Exit 1 when applicable checks fail; no repair is performed. |
| `browse` | `[--app APP]`: optional shared Gum/FZF/numbered selector with details, highlighted generated/source text or directory entries, Back and Exit. Unavailable source actions are omitted. Requires terminal input/output; re-observes the active generation after interactions. |

`FILE` is a listed generation-relative identifier, including `yazi/flavor.toml` and `yazi/tmtheme.xml`. Completion supplies file and app names without rendering or executing extensions. Application outputs, custom template outputs, shared palette/shell data and derived files are listed. Cache directories are aggregate entries; publication bookkeeping, generated command wrappers, journals and backups are excluded. Missing outputs expected by the current templates or fixed connector definitions remain visible for diagnosis.

Sources are labeled **Source for next refresh**, not historical provenance: retained generations have no source manifest. Current resolution follows trusted bundled overrides, personal templates and default templates. Derived files identify their parent artifact. Generated shared data and caches have no single editable template. Missing source files do not prevent inspecting the published artifact. Direct changes to generated files are replaced on publication; this interface never opens an editor or refreshes automatically.

Profile connector inspection uses the publisher's platform paths and directory eligibility. `linked` means the destination follows the stable active path; relative links are resolved from their actual parent. `pinned` means a link resolves to the captured generation directly and will not follow future switches. Other statuses are `missing`, `broken`, `points-elsewhere`, `regular-file`, `unavailable` and `not-configured`. Missing optional app directories and unsupported native-platform connectors are informational. Eligible unhealthy connections, missing/unreadable generated artifacts, an app filter matching no artifacts and incomplete inspection make `check` fail. Checks do not compare arbitrary regular-file contents or prove that a running application loaded its theme.

Supplementary connections are discovered only at destinations recorded by completed managed file transactions, when their existing links still refer to a listed active artifact. This finds links such as a separately repaired bat theme without scanning the home directory. Finalized journals do not retain the intended link value, so a removed or redirected supplementary link cannot be reconstructed from those records. Fixed connectors remain independently diagnosable. Discovery checks up to 512 transaction entries, with at most 4 MiB of journal metadata and 4096 operations per record. Oversized, unreadable or malformed metadata reports incomplete inspection. No retained file contents are read.

Listings separate artifacts with blank lines, combine each application's connection and evidence, and show destinations underneath. Configuration and inherited-environment evidence appears beside consumer names; detailed reasons and checked paths live in `info`. Unsupported checks retain their integration kind in the listing and an unknown reason in `info`. Runtime scope is explained once rather than repeated on every row. App filters select matching artifacts; details retain other consumers of shared artifacts. An absent generation gives an empty listing, a failed check, and unavailable file-specific queries. Invalid active pointers are reported without following foreign paths. Each request captures one generation; browser actions capture again after user interaction.

Text previews accept only safe regular UTF-8 files up to 64 KiB, refuse binary/possible credential content and special files, and never evaluate generated shell code. Source directory links may resolve to managed sources; source leaf symlinks are refused. JSON and paths are always undecorated; redirected listings are plain even when decoration is forced. JSON schema and exit behavior are defined in [data contracts](specification.md#generated-theme-file-inspection). Native acceptance limits are in [PowerShell](powershell.md).

### Directory and highlighted previews

`show bat-cache`, `show bat-source` and `show delta-cache` list up to 200 immediate children, sorted within the bounded observation, with types and literal link targets. Child links are never followed and binary cache contents are not opened. Empty and truncated results are explicit. When a directory has no editable source, `show DIRECTORY --source` explicitly falls back to the generated directory listing. `--raw` remains a regular-file interface and rejects directories. Redirected directory views are plain, control-escaped listings.

Terminal text previews use optional `bat` (or `batcat`) when Dots color policy enables color and the captured generation has a usable Dots syntax cache. Language detection uses the filename without a final `.tpl`; shared tmTheme/XML files explicitly select XML. The renderer receives sanitized text through stdin, has user configuration and paging disabled, uses the existing captured cache, and is bounded to five seconds of execution and 1 MiB of output. It never builds caches. Missing tools/cache, unsupported syntax, errors or timeouts fall back to plain text. Browser text previews share this behavior. Disabled color stays plain; regular-file `--raw` and redirected output bypass highlighting and remain byte-exact.

### Consumer evidence

Verification reads known, bounded configuration files and values inherited by the inspector; it does not execute applications or hooks. Config reads are limited to 256 KiB, cached only for the current request, and checked for observed changes during reading. It reports selected keys and concise reasons, never unrelated environment or configuration contents.

| Consumer | Evidence inspected |
| --- | --- |
| bat | Inherited `BAT_THEME` and `BAT_CACHE_PATH`, resolving the cache to the captured generation. |
| FZF | Supported literal generated colors and effective literal color options in `FZF_DEFAULT_OPTS`; an options-file override remains unknown. |
| LS_COLORS | Inherited `LS_COLORS` against the generated value. |
| Gum | Supported published literal color assignments against exported values. |
| Kitty / tmux | Supported direct literal includes; dynamic or indirect includes remain unknown. |
| btop / Yazi / Television / Leaf | Explicit theme selections in known config locations; Yazi mode-dependent differences remain unknown, and inherited `LEAF_THEME` takes precedence. Leaf syntax references are checked separately. |
| GTK / Qt6ct | Installed content, registration and any available ownership receipt against the current generated file. |
| Starship / Blastoff | The selected active Starship Dots palette, including a linked configuration, compared with published colors while allowing user palette extensions. |

Results distinguish `matches` (shown as environment/installed-content matches), `configured`, `different`, `stale`, `not-configured` and `unknown`. Only a recorded publication ancestor establishes an older generation and a stale result; a different arbitrary location is simply different. Plugin automatic-update selection is separate from installed content: disabled automation can leave matching files in use. Unexported shell values and unsupported consumers, including Neovim/general Lua runtime loading, remain unknown. No result proves that a running application has loaded the theme or that command-line overrides are absent.

Ordinary `check` still checks generated artifacts and connections. `check --consumers` additionally fails on confirmed `different` or `stale` evidence for the selected app/artifacts; unknown, unavailable and disabled-plugin automation remain informational. `list` and `info` show evidence without requiring the flag. No persistent receipts or activation acknowledgements are created by inspection.

The published `foreground` and `lighter_background` colors also supply [global less standout styling](shell-environment.md#global-less-colors). Shell refresh and Dots readers consume them without requiring a less connector or changing pager selection.

Visual preferences from the selected profile are inputs to both publishers. The generated `preferences.json`, Gitmux configuration and app-specific template tokens share the same resolver; profile files participate in publication fingerprints. Shared UI/status colors and file/Git icons use [the profile binding table](profiles.md#icons-and-semantic-colors). Palette swatches and file/Git rule colors remain exact. Editing preferences only changes sources; application fragments change on explicit publication or refresh.
