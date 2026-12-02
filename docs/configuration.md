# Configuration: inspect, change and explain

## Markdown viewer

`apps.cli.markdown_viewer` selects the renderer for Dots CLI Markdown displays:
Wiki terminal `show` and `browse`, and Todo document/brief readers. Dots retains
its scrollable reader and popup controls; native application previews such as
Yazi use their own settings. Raw/redirected documents, Markdown exports, copied
briefs and Codex handoffs retain their original bytes.

The shared default is `auto`, which tries installed, usable renderers in order:
**leaf > mdcat > glow > rich-cli > mdterm > bat > builtin**. The Termux profile
explicitly selects `leaf`. Choices are `auto`, `leaf`, `mdcat`, `glow`, `rich-cli`,
`mdterm`, `bat`, `cat`, and `builtin`. `rich-cli` uses the `rich` executable;
Bat accepts `bat` or `batcat`. `cat` is an explicit plain-source choice and is
not in the automatic hierarchy. `builtin` uses Dots' sanitized plain Markdown
without an external renderer. No program is installed automatically.

An unavailable or failed explicit renderer reports a short notice and falls
through the automatic hierarchy without retrying that renderer. Automatic mode
skips unavailable programs and falls through failures. Rendering uses captured
stdin/stdout, bounded execution and the reader's content width. Color-disabled
views retain readable plain text. Wiki's existing `apps.wiki.reader=plain`
override still forces plain text; `auto` delegates to this shared preference.

```sh
dots config set apps.cli.markdown_viewer
dots config set apps.cli.markdown_viewer leaf --profile termux
dots config set apps.cli.markdown_viewer auto --profile termux
dots config unset apps.cli.markdown_viewer --profile termux
dots config explain apps.cli.markdown_viewer
```

The key-only form opens the normal Config editor. The Wiki submenu also provides
**Markdown viewer**. Config details show installed choices; completion always
offers the portable finite choices. Profile overrides inherit from their parent
and shared defaults. Reset removes the selected profile override; saved changes
apply to the next document view without a theme publication or application reload.
The same activation is reported by `config set`/`unset --dry-run --json` through
both Bash and native PowerShell; previews leave preferences and publication state unchanged.

## Git views and shared progress

`apps.git.view` accepts `default` (initial value), `short` and `verbose` for terminal/menu Git reports. `apps.cli.progress` accepts `none`, `spinner`, `bar` and `both` (initial value) for existing shared progress consumers. Both use the ordinary profile/parent/shared-default precedence, Config browser, completion and reset behavior. Changes take effect at the next invocation or popup; they do not publish a theme or reload applications.

`apps.files.list_view` selects `short` (initial value), `default`, or `verbose` for `dots files ls`, `dots files list`, and the Files menu’s List entry. `apps.files.group_by_status` starts enabled. Disable it for ID ordering or pass `--sort` to override the order once. Both settings take effect on the next listing. [Files list views](files.md#list-views)

CLI Git view flags override the saved view. `DOTS_PROGRESS=auto` follows Config; explicit modes override it, with `never` retained as an alias for `none`. Terminal/data gates still apply. See [Git views](git.md#output-views) and [progress](presentation.md#operation-progress).


### Git status icons

Git repository rows use `icons.git.ahead` (󱦲), `icons.git.behind` (󱦳), `icons.git.submodule_github` (), `icons.git.submodule` () and `icons.git.wiki` (󱔘). Default reports show nonzero tracking counts. Default and verbose Git file reports nest counted status headings and files under each repository. Status, selected publication paths and completed sync changes share these icons. Edit heading icons with `dots config browse --query icons.git.status`. Each key below is prefixed by `icons.git.status.`:

| Key | Default | Meaning |
| --- | --- | --- |
| `modified` | `` | Modified file, staged or unstaged |
| `added` | `` | Added file |
| `deleted` | `` | Removed file |
| `renamed` | `` | Arrow: renamed file |
| `copied` | `` | Copy: copied file |
| `type_changed` | `󰑓` | Change arrows: file type changed |
| `untracked` | `` | Untracked file |
| `ignored` | `` | Hidden eye: ignored file, when present in a report |
| `conflict` | `` | Warning triangle: any unmerged/conflicting state |
| `selected` | `` | Check: fallback for a selected file without a status code |

These glyphs follow shared-default, parent-profile and selected-profile inheritance, with optional `icons.apps.cli.git.status.*` overrides. Empty hides an individual icon; unset/reset removes an override. The existing `DOTS_ICONS` policy controls all icons. Each heading uses its Git status color for both glyph and text; staged and unstaged colors retain their existing meanings. Other apps' `icons.git.*` symbols are independent. These controls apply on the next invocation without theme publication or application reload.

```sh
dots config set icons.git.status.modified ''
dots config set icons.git.status.ignored ''
dots config unset icons.git.status.modified
dots debug demo git --static
```

These commands edit shared defaults; add `--profile ID` for a profile override. Glyphs are literal printable text (up to 64 characters), so text alternatives also work. Status icons decorate existing records and do not change which files Git inspects or includes. See [Git views](git.md#output-views) for combined-state selection and plain output.

### Progress appearance

Use `dots config browse --query progress` to edit the shared bar appearance. All controls inherit shared defaults, parent profiles and the selected profile; reset/unset removes an override. Changes apply on the next invocation, including compiled shell helpers, without publishing a theme.

| Key | Default | Meaning |
| --- | --- | --- |
| `icons.progress.bar.filled` | `━` | Filled cell |
| `icons.progress.bar.empty` | `-` | Unfilled cell |
| `icons.progress.bar.left` / `right` | `[` / `]` | Surrounds; empty hides either side |
| `colors.apps.cli.progress.filled.fg` / `percentage.fg` | `colors.ui.heading.fg` | Filled cells and percentage; current theme aqua |
| `colors.apps.cli.progress.empty.fg` / `surround.fg` | `colors.ui.muted.fg` | Empty cells and surrounds |
| `colors.apps.pkgs.manager.fg` | `accent` | Package manager labels such as npm, pip, apt and uv, bold by default |
| `colors.apps.pkgs.package.fg` | `bright_magenta` | Package names in picker rows, reports and progress, bold by default |
| `colors.apps.pkgs.picker.description.fg` | `light_foreground` | Package descriptions in FZF, independently of the muted middle dots |

Each glyph is a single printable display cell. Config suggests alternatives such as `─`, `═`, `█`, `#`, `=`, `░` and `·`; choose them individually. Combining, wide, control and multicharacter values are rejected. ASCII mode preserves configured ASCII glyphs and substitutes `#`, `-`, `[` and `]` for non-ASCII ones. Each progress color role also supports `bg`, `bold`, `dim`, `italic`, `underline`, `reverse` and `strikethrough`. Spinner/activity styles retain their separate controls.

```sh
dots config set icons.progress.bar.filled '='
dots config set colors.apps.cli.progress.empty.fg muted
dots config set colors.apps.pkgs.manager.fg accent
dots debug demo progress
dots debug demo pkgs --static
```

The [mock output gallery](debug.md#mock-output-gallery) previews current settings without running package or repository operations. Restart a running demo to pick up changed settings.

## Help and usage preferences

`apps.cli.tagline` sets the root help phrase beneath the Dots artwork. Its default is `Manage your dotfiles and more...`, without a `dots —` prefix. The value is literal, printable single-line text; an empty string hides it, and null/unset inherits. The default tagline style uses the selected theme's accent if present, otherwise the ordinary foreground.

`colors.apps.cli.help.*` styles help text across Dots, bundled applications and standalone aliases. The [help role table](presentation.md#help-syntax-and-tagline) defines executable, command, subcommand, option/flag, argument, heading, description, punctuation and tagline defaults. Each role supports `fg`, `bg`, `bold`, `dim`, `italic`, `underline`, `reverse` and `strikethrough`. Existing color references, fieldwise inheritance and reset apply. These preferences affect help and usage, including parser-error usage; ordinary reports and authored artwork retain their existing settings.

```sh
dots config browse --query colors.apps.cli.help
dots config set apps.cli.tagline 'Manage your dotfiles and more...'
dots config set colors.apps.cli.help.argument.fg magenta
dots config explain colors.apps.cli.help.tagline.fg
dots config set apps.cli.tagline ''
dots config unset apps.cli.tagline
```

These examples use shared defaults; add `--profile ID` for a profile override. Help-only saves activate on the next invocation without theme publication or application reload. Config previews/explanations show the same missing-accent fallback as help. Basic Bash and PowerShell help remain usable with built-in defaults when Python is absent.

## Web bookmark icons

Use `dots config browse --query icons.www` to change the globe (`icons.www.bookmark`) or a site glyph such as `icons.www.github`. A bookmark's own `--icon` overrides these defaults. Run `www bookmarks edit TARGET --icon=` to restore automatic selection for that entry. [Bookmark icon rules and defaults](shell-utils.md#web-links-and-bookmarks)

## Cleanup preferences

`apps.cleanup.checkpoint_min_age_days` is an integer from 0 to 36500 (default 30).
It controls the next invocation's checkpoint age filter; `--older-than`
overrides it. Normal default/parent/profile resolution, validation and reset
apply. Use `dots config browse --query apps.cleanup` or Cleanup → Configuration.
Shared CLI formatting, semantic colors and resource styles apply to human views;
`icons.menu.cleanup` controls the family icon. Approval and arbitrary deletion
paths are not persistent preferences. See [Cleanup](cleanup.md).


## Clipboard preferences

`apps.clipboard` controls optional copy recording, bounded retention, deduplication, exclusions, watcher polling and previews. `colors.apps.clipboard.*` and `icons.menu.clipboard` style human reports; existing CLI/menu formatting and popup preferences remain authoritative. See the [defaults and activation table](clipboard.md#configuration-and-storage). Config exposes these through its normal hierarchy, validation, reset, completion and browser. Saves apply on the next invocation or watcher poll without publishing a theme or starting capture.

`dots config` manages Dots preferences and supported application controls. Use `dots files` when you want to manage an application's configuration file as a resource, and `dots theme` when you want to select or publish a palette. These operations have different owners and recovery records.

## Inspect before changing

```sh
dots config list
dots config get formatting.apps.menu.popup.width
dots config explain formatting.apps.menu.popup.width
dots config path
dots profile layers
```

`get` prints the effective value; `explain` adds its source, supported choices, consumer and activation behavior. Scalar values and paths remain useful in scripts. Add `--json` for structured data; object and array values have readable terminal views. Unknown keys fail instead of creating an unused preference.

## Config precedence

For shared colors, icons, formatting and application preferences, the active profile overrides its parent layers, which override shared defaults. Within a layer, an application-specific override wins over the general value. Inheritance is fieldwise: changing one style field does not erase the others. Unset/null resets supported fields to their inherited value; `false` and an empty icon remain explicit values where supported.

Unqualified `set`/`unset` and Config browser edits save Dots preferences to shared defaults. Use `--profile ID` to edit that profile instead; `--defaults` makes the shared target explicit. These scopes cannot be combined. Ordinary `get`/`list` still inspect effective active-profile values; `--defaults` inspects shared values only. `profile.alias` does not inherit. Native Weather, pkgs and Codex-alert preferences retain their native file owners, including for unqualified writes. Shell startup settings also support explicit environment overrides and legacy settings files, as explained in [environment precedence](shell-environment.md#settings). See [profile configuration](profiles.md#profile-configuration) and [data contracts](specification.md) for exact rules.

## Browse by app or by type

Use `dots config get fzf` or `dots config get apps.fzf` to inspect FZF. Type groups include `colors`, `icons`, `formatting`, `settings`, `env`, and `files` where the application has corresponding fields. Each of these commands selects the same color group.

```sh
dots config get apps.fzf.colors
dots config get fzf.colors
dots config get colors.fzf
```

Native keys retain bracket quoting, for example `dots config explain 'fzf.colors["fg+"]'`. A semantic field such as `colors.fzf.ui.cursor.fg` retains its Dots style owner. Supported group edits write through one owner. To change fields from different owners in a combined view, edit the individual fields. Use either browsing direction in Config or start typing the corresponding prefix in shell completion.

An empty custom map reads as `{}`. For example, `apps.nvim.icons`, `nvim.icons` and `icons.nvim` return the same object before any icons are set. Individual glyphs and FZF binding actions are strings. Use `dots config explain apps.fzf.bindings` to inspect the whole key-to-action map.

`env` also selects `environment`. App environment groups show the registered exports and profile declarations associated with that app. Editing a writable declaration affects its existing profile-wide environment. Sensitive values retain their redaction. Bare `files` returns the managed mapping array. `apps.files` returns the Files command preferences. `files.fzf` and `fzf.files` filter the mapping array to FZF. Use a qualified ID such as `apps.bash.files["dots:bashrc"]` to inspect one mapping.

## FZF preview order

The shell file pickers and Zsh fzf-tab use `apps.fzf.settings.previewers.<type>` when a selection needs a preview. Each list is tried in order. An empty list hides that type’s preview.

| Type | Default order |
|---|---|
| `markdown` | Wiki Markdown viewer, plain text |
| `text` (including code) | highlight, bat or batcat, plain text |
| `directory` | eza, built-in directory listing |
| `image` | Kitty graphics on a compatible terminal, Chafa, metadata |
| `font` | Rendered font sample, font information, metadata |
| `binary` | File description, metadata |
| `completion` | Candidate description |

```sh
dots config get fzf.settings.previewers.markdown
dots config set fzf.settings.previewers.markdown '["wiki","plain"]' --json-value
dots config set fzf.settings.previewers.text '[["bat","--paging=never","--","{path}"],"plain"]' --json-value
```

A custom renderer takes an executable and literal arguments. Whole arguments can use `{path}`, `{word}`, `{description}`, `{width}`, or `{height}`. Missing or failing tools fall through to the next renderer. The Markdown `wiki` renderer honors `apps.cli.markdown_viewer`. When the chosen program fails, FZF tries the next entry in the configured Markdown list. The Wiki’s explicit plain mode succeeds immediately. Without Python, the shell adapter offers a bounded plain preview, including file contents and completion descriptions, using the tools already installed. An inherited `FZF_DEFAULT_OPTS` or `FZF_DEFAULT_OPTS_FILE` keeps control of the caller’s options through startup and theme refresh. With neither supplied, the published Config options apply. An explicit empty `apps.fzf.preview` disables the generated preview. Dots action pickers retain their specialized previews.

## Edit a preference

```sh
dots config set formatting.apps.menu.popup.width '90%'
dots config set formatting.apps.menu.popup.border rounded
dots config set formatting.apps.cli.label_width '40%'
dots config unset formatting.apps.menu.popup.width
dots config set colors.apps.todo.field.acceptance.value.fg
```

The last example opens that option's editor in a usable terminal. Color editors retain semantic roles, `palette.NAME` references and global references such as `colors.daylight.day.fg`. Icons offer the cached Fonts glyph search or literal input. Other typed editors use the key's declared choices or input rules. Explicit values remain available for scripts; omitted values in noninteractive/data/dry-run calls are errors.

Bare `dots config` opens List/Get/Set/Import appearance in shared-default scope. List is read-only. All shows meaningful endpoints across categories: individual icons/settings and grouped color styles such as `colors.apps.todo.field.alias.value`. A selected category immediately shows all its endpoints. Enter opens a style's fg/bg/attribute fields or the selected value's details/actions; Escape returns to the endpoint list. Alt-F opens category/subcategory filters and sorting (key A–Z, Z–A, or local overrides first). Alt-G changes category directly, Alt-A toggles individual leaf fields, Alt-S changes profile/default scope, and F1 opens help. Queries and focus are remembered. Reviewed edits keep Cancel and Save visible, with Cancel selected initially; Alt-P toggles the preview. Cancellation leaves storage unchanged. The [popup guide](profiles.md#configuration-popup) covers the complete interaction.

The [classic List layout](#choose-the-list-layout) prints a categorized terminal report with the profile alias and source path, file-owner counts and corresponding `get` commands, and recursively indented settings, icons, colors, formatting and application controls. Color records combine their fields on one row, for example `high fg:warning,bold,underline` or `selection fg:bright_foreground,bg:selection_background,bold`. The value previews that exact color/style; field names remain blue. Explicit false/null fields remain visible. Icons show their resolved preview color with a muted annotation: native direct color/style names, or the configuration key supplying the color. Menu icon previews use `colors.apps.menu.icon` (theme accent by default), then any consumed icon-specific and representative per-entry overrides, matching the shared menu renderer. This also covers Keys application categories, Weather/navigation choices and launcher icons. Semantic status samples name the actual status or label control; activity/stash/separator samples identify their tmux or Gitmux context. Icons with only the ordinary text-foreground fallback have no color-key annotation. App-specific entries use their corresponding app override. Human icon listings include `icons.apps.tmux.status.open`, `.working`, `.waiting` and `.question`, resolving inherited values with declaration provenance without saving extra overrides. The open sample uses its muted indicator style; question uses its red indicator style. Tmux clock/battery samples follow their component styles; window/session samples identify the active state in their annotation. Native weather icons use their native style and fallback rules under Icons; their stored keys remain `apps.wttr.icons` and `apps.wttr.night_icons`. File and Git samples read the existing published theme tables and label their representative filename/type or repository context. Annotations name the native `file-colors.toml` field (following `use` inheritance) or a Vivid suffix rule, rather than inventing a `dots config` key. These published samples are shown only for the active profile; saved native rule edits require the usual explicit theme publication. Other consumers may use a different context. Unbound navigation placeholders remain unannotated. Shared CLI formatting and color/icon preferences apply. JSON and ordinary redirected listings retain their existing formats.

Config menu previews, Details and Save/Reset reviews show paths under the current home directory as `~/…` (`~` for home itself). This includes source/destination files, winning sources, file mappings and path-valued settings, including nested lists and objects. File colors and icons still describe the original resource. Paths outside home, relative paths and literal `${HOME}` references retain their spelling; editors, saved values and scalar/JSON output retain the full original values.

## List categories and fallback values

```sh
dots config list colors
dots config list icons colors formatting
dots config list apps files
dots config list colors icons --json
```

For the whole checkout, List accepts `all`, `icons`, `colors`, `formatting`, `apps`, `files`, `profile`, `settings` and `environment`. Repeated categories appear once in the requested order. With no operands or with `all`, List returns the complete report. Profile/default options can appear between category operands.

The report shows declared Config keys plus the supported tmux activity icon controls described above. It does not enumerate other native files, presets or application options. Existing rows whose values come from a published template or a consumer fallback show that value and a muted source note. FZF color rows use the published template colors when their Config override is null, with styled colors/attributes. Runtime-owned values that cannot be read without executing an application identify their owner instead of claiming a resolved value. Profile/default views do not borrow another profile's publication. These are human-view annotations; stored values, JSON, scalar Get and ordinary redirected output retain their data contracts. List never publishes or reloads consumers.

### List one application's configuration

Pass an app name to inspect its configuration. Add one or more types to narrow the report, or use `--app NAME` anywhere among the List arguments. The last two examples select the same tmux colors and icons.

```sh
dots config list tmux
dots config list tmux colors icons
dots config list color --app tmux icon
```

Use `--app` when the name is also a category. For example, `dots config list all` shows the whole checkout, while `dots config list --app all colors` shows the glyph style of the **All** row in the Keys menu. Likewise, `dots config list files` shows managed mappings, and `dots config list --app files settings` shows the Files command's settings.

An app-scoped JSON report names the selected `app` and places its fields directly under `config`. For example, `dots config list --app all icons --json` returns the glyph at `config.icon`. The `icons` type includes the selected app’s own `icon` and any `icons` map it owns. `color` and `icon` are aliases for the plural selectors. In an app-scoped report, `apps` selects every app-owned type. Profile metadata belongs to the checkout, so the `profile` category by itself produces an empty app configuration.

### Choose the List layout

In a terminal, List defaults to a tree. Its guides start at the left edge and touch the box that identifies the profile, source and selected app. The box border and guides use the theme’s `lighter_background` color as their foreground. Each nesting level adds two columns with a `├`, `└` or `│` guide followed by a space. Use `--classic` for the indented report or `--tree` for the tree on a single invocation. The equivalent long forms are `--view classic` and `--view tree`. Either layout accepts the same apps and categories.

In both layouts, the Profile row shows the selected profile name in bold. Whole-list and app-filtered reports include the profile's alias in parentheses, in bold using the CLI accent color (`ui.accent`). With `--defaults` or a profile that has no alias, the row shows the bold name alone.

Both layouts use the active theme and CLI color preferences to distinguish Config value types.

| Value | Foreground |
| --- | --- |
| Boolean (including shell switches displayed as `0` or `1`) | Theme white (`color7`, with ANSI white as the fallback) |
| Integer | Yellow |
| Floating-point number | Orange |
| Ordinary string | Green |
| Path | Blue |
| Null | `ui.muted` |
| Array punctuation | Magenta |
| Inline object punctuation | `ui.accent` |
| Inline object key | `ui.label` |

Within an inline array or object, each member uses its own type color. Quotes and escape sequences keep their original spelling. A color name or hex code displays in the color it denotes. Color and icon previews use their configured styles.

In the eza mapping `${THEME}/eza.yml → ${APP_CONFIG:eza}/theme.yml`, the path text is blue, the variable references use `ui.accent`, and the arrow uses `ui.muted`. The same accent marks literal references such as `${DOTS}` and `$NAME` in other values.

```sh
dots config list --classic
dots config list tmux colors icons --tree
dots config list --view tree --app all colors
```

To make the classic view your shared default, run `dots config set apps.config.list_view classic`. Add `--profile NAME` to apply the choice to just that profile. Use `dots config unset apps.config.list_view --profile NAME` to return that profile to its inherited setting. The choice takes effect on the next report. You can also edit it in the Config browser.

List first reads the whole configuration or the selected app's configuration, then formats the selected sections. In either terminal layout, the default `apps.cli.progress=both` shows a spinner and progress bar after half a second and clears them before printing the report. Use `apps.cli.progress` to select a spinner, a bar, both, or neither. Set `DOTS_PROGRESS=none` to suppress the display for an invocation. JSON, dry runs, redirected streams and reports captured by the menu skip the animation. See [progress appearance](#progress-appearance).

Piping or redirecting List keeps the usual plain output. Request `--tree` explicitly to write a plain boxed tree to a file or pipe. `--json` returns the same configuration data in either view.

## Codex warning toast

`apps.codex.alerts.{regular,finished}.toast` exposes five fields per alert type
from `config/tmux/codex-alerts.toml`. Regular settings use the existing `[termux]`
fields; finished settings use independent `[termux.finished]` fields. The old
`apps.codex.toast.*` keys remain aliases for regular settings. Human List and
Browse show canonical keys once; JSON retains the old `toast`/`vibrate` objects
and adds `alerts.regular` and `alerts.finished`.

The table shows regular keys and built-in reset values. Finished has the same
fields/defaults except `fg=bright_green`. The saved checkout currently uses
`bright_red` regular text, `bright_green` finished text, short middle toasts,
opaque `dark_background`, and one forced 500 ms pulse for each type. Editing or
resetting one type never changes the other.

| Config key | Native `[termux]` field | Default / allowed values |
| --- | --- | --- |
| `apps.codex.alerts.regular.toast.fg` | `toast_foreground` | `warning`; palette role, `palette.NAME`, global `colors.ROLE.fg/bg` reference or `#RRGGBB` |
| `apps.codex.alerts.regular.toast.bg` | `toast_background` | `dark_background`; same color syntax |
| `apps.codex.alerts.regular.toast.bg_opacity` | `toast_background_opacity` | `100`; integer 0–100 percent, transparent to opaque |
| `apps.codex.alerts.regular.toast.position` | `toast_gravity` | `middle`; `top`, `middle`, `bottom` |
| `apps.codex.alerts.regular.toast.short` | `toast_short` | `false`; `true` adds `-s` for a shorter visible duration |

```sh
dots config get apps.codex.alerts.finished.toast
dots config set apps.codex.alerts.regular.toast.fg warning
dots config set apps.codex.alerts.regular.toast.bg dark_background
dots config set apps.codex.alerts.regular.toast.bg_opacity 50
dots config set apps.codex.alerts.regular.toast.position top
dots config set apps.codex.alerts.regular.toast.short true
```

Tab offers colors, positions, booleans and example opacity percentages. The Config popup uses the same editors
and guarded review/save flow. List shows both types of native values with
their owning fields; foreground/background values preview their delivery color.
Opacity applies after resolving the background color: 50% on `#123456` sends
`-b "#80123456"` (Android alpha before RGB). The opaque default keeps the
existing six-digit argument. Terminal samples preview RGB and show the opacity
as a number; they do not simulate Android transparency.
Edits preserve TOML comments and unrelated notification settings, use retained
transactions, and can be undone with the reported `dots files undo` command.
Unset restores the built-in default. These native fields have no profile
inheritance; inactive profiles and `--defaults` are unavailable for this group.

The worker rereads settings each five-second cycle. An already running worker
must load the updated code once before using new opacity/hex/reference colors or reset
fallbacks. Config saves do not restart it or send a test notification. Toast
delivery remains Termux-only; `short` does not change polling or event timing.
Missing/unresolvable colors retain black backgrounds, with yellow regular and green finished foreground fallbacks.
See [Codex notifications](themes.md#codex-attention-notifications).

## Codex vibration

`apps.codex.alerts.{regular,finished}.vibrate` uses the same native configuration, scope rules, Config
popup, completion and retained undo as the toast controls:

| Config key | Native `[termux]` field | Default / allowed values |
| --- | --- | --- |
| `apps.codex.alerts.regular.vibrate.duration` | `vibration_ms` | `300`; integer 1–10000 milliseconds, passed with `-d` |
| `apps.codex.alerts.regular.vibrate.force` | `force_vibration` | `true`; adds `-f` to allow vibration in silent mode |
| `apps.codex.alerts.regular.vibrate.count` | `vibration_count` | `1`; integer 0–10, with zero disabling vibration only |

```sh
dots config set apps.codex.alerts.regular.vibrate.duration 300
dots config set apps.codex.alerts.regular.vibrate.force true
dots config set apps.codex.alerts.regular.vibrate.count 3
dots debug alert --type finished
```

`termux-vibrate` has no count option. Dots sends the configured number of requests
sequentially, waiting the pulse duration plus 150 ms after each successful request
before the next. API latency may lengthen the interval. Failure or timeout stops
the sequence without retries. Each event starts at most one sequence, using the
settings captured at delivery. Repeats use a finite helper so toast delivery and
worker polling remain independent; an already started sequence can finish after
the event is acknowledged. Count and reset handling need an updated worker.

[`dots debug alert`](debug.md#test-codex-alerts) sends a labelled test toast and
uses regular settings by default, or finished settings with `--type finished`, immediately, without creating a Codex event or restarting
the worker. It waits for all API requests and reports their results. The Config
List shows these fields for each type with their actual native/default source.

## Launcher menu appearance

These commands open the interactive launcher with bold labels and dim icons.

```sh
dots config set colors.apps.menu.label.bold true
dots config set colors.apps.menu.icon.dim true
dots menu
```

Reopen the launcher to see the saved styles in the root menu and family submenus. Moving the cursor keeps each icon and label styled independently. The pointer and selection background show which row has focus, and matching letters still highlight as you type. Set either value to `false` to turn that attribute off.

## Keys and Weather menu appearance

Keys category/mode selectors and Weather main/Location/Units selectors reuse `colors.apps.menu.icon`, `.label` and `.description`, plus existing `formatting.apps.menu` controls. Defaults are accent icons, blue labels and muted descriptions/counts. Individual icon roles can override the shared icon style; a per-entry style is applied last. Foreground, background and supported text attributes inherit fieldwise. Empty icons hide the glyph without leaving its separator; `false` attributes remain explicit overrides.

```sh
dots config set colors.apps.menu.label.fg blue
dots config set icons.weather.daily '󰖙'
dots config set 'colors.apps.menu.entries["keys:categories:tmux"].icon.fg' orange
dots config set 'colors.apps.menu.entries["wttr:main:daily"].label.bold' true
dots config unset 'colors.apps.menu.entries["wttr:main:daily"].label.bold'
```

Keys uses `apps.APP.icon` for application categories, including `apps.all.icon` for All. See [application identities](#application-identities) and [Keys styling identities](keys.md#browsing-and-notation).

Weather uses the following icon roles.

| Choices | Icon role | Shipped glyph |
| --- | --- | --- |
| Current conditions | `icons.weather.title` |  |
| Daily forecast | `icons.weather.daily` | 󰖙 |
| Hourly forecast | `icons.weather.hourly` | 󰥔 |
| Change location, custom and automatic location | `icons.weather.location` |  |
| Change units, US and Metric | `icons.weather.units` |  |
| Refresh | `icons.navigation.refresh` | 󰑓 |
| Help | `icons.navigation.help` | 󰋖 |
| Back / Close and submenu Back | `icons.navigation.back` | 󰅁 |

Supported glyph styles use corresponding `colors.icons.ROLE` keys. [Weather](wttr.md#commands-and-output) documents its per-entry IDs. Values are read when the menu opens, through the existing Config save/refresh workflow. Navigation hints, Keys binding-table/detail colors, native weather artwork and weather report styles retain their own owners.

## Know when a saved value takes effect

Shared CLI formatting and root logo choices apply on the next invocation. Popup dimensions, placement and frame colors apply when the next popup opens. Shell startup settings generally need initialization again or a new shell. Supported visual saves refresh affected active consumers while preserving the selected palette.

Use `dots config explain KEY` to check the actual consumer and activation rule. `--no-refresh` saves a visual preference without refreshing consumers; `dots config refresh` retries later. If activation fails after a successful save, the saved preference remains and the command reports the retry path. Reads and completion never publish themes or activate applications.

## Find the right control

| Area | Examples | Reference |
| --- | --- | --- |
| Icons and semantic colors | `icons.git.branch`, `colors.ui.heading.fg` | [Styles and inheritance](profiles.md#icons-and-semantic-colors) |
| CLI and menu alignment | `formatting.apps.cli.label_width`, `formatting.apps.menu.label_gap` | [Row layout](profiles.md#shared-row-alignment) |
| Popup frame and dimensions | `formatting.apps.menu.popup.border`, `formatting.apps.menu.popup.height` | [Popup appearance](profiles.md#dots-popup-appearance) |
| Font output and previews | `apps.fonts.list_details`, `formatting.apps.fonts.preview.position`, `colors.apps.fonts.version.fg` | [Font output preferences](fonts.md#output-preferences) |
| Root help logo | `apps.cli.logo_gradient` (`classic` or `installer`) | [Application controls](profiles.md#application-and-formatting-controls) |
| Neovim editor and highlights | `apps.nvim`, `formatting.apps.nvim.lualine.sections` | [Neovim integration](neovim.md) |
| Yazi header and tab names | `apps.yazi.tab_bar` | [Yazi tab bar](#yazi-tab-bar) |
| Weather | `apps.wttr` | [Native weather configuration](profiles.md#native-weather-configuration) |
| Files and source mappings | `files` in the selected profile | [Managed files](files.md) |

This is a starting map, not a second settings catalog. Completion, Config details and `config explain` read the implemented declarations. The [profile reference](profiles.md#application-and-formatting-controls) documents supported controls and platform limits.

### Yazi tab bar

The managed Yazi setup reads `apps.yazi.tab_bar` once per launch. The standalone
`dots.yazi` plugin must support configurable tab bars. Package revision
`637f869` predates this feature. Use `dots config browse --query apps.yazi.tab_bar`
to edit the four settings, or `dots config get apps.yazi.tab_bar --json` to see
the values inherited by the current profile.

| Setting under `apps.yazi.tab_bar` | Default | Effect |
| --- | --- | --- |
| `hide_in_tmux` | `false` | Set to `true` to hide the whole header when Yazi starts inside tmux. |
| `only_with_multiple_tabs` | `true` | Show the header when a second tab opens and return its row to the panes when one tab remains. |
| `labels` | `auto` | Choose `auto`, `name` to always include names, or `number` for tab numbers alone. |
| `width` | `20` | Maximum cells for the whole number and name. Values from 0 to 2 show just the full tab number. The maximum is 4096. |

By default the header appears when a second tab opens, including inside tmux. Enabling `hide_in_tmux` also requires Yazi to be outside tmux for the header to appear. In `auto` mode, tabs that all share the same directory
and name show just their numbers. With two tabs in `src` and another in `docs`,
the labels are `1 src`, `2 src`, and `3 docs`. Different directories named
`api` get enough parent context to distinguish them, such as `1 work/api`
and `2 home/api`. Renaming one tab to `review` in the same directory gives
`1 api` and `2 review`.

For example, `dots config set apps.yazi.tab_bar.labels number --profile termux`
selects numbers on Termux. `dots config unset apps.yazi.tab_bar.labels --profile termux`
restores the inherited choice. A save takes effect on the next Yazi launch
without theme publication. While Yazi is open, tab creation, closure, renaming
and navigation update the bar immediately.

## Recovery and troubleshooting

If a value appears unchanged, check its effective scope and source with `explain`, then its activation rule. Inspect the active layers with `dots profile` and `dots profile layers`. Use `dots config check` for validation and `dots config path` to locate storage. Do not replace a profile file to change a single key.

Config mutations use the existing guarded transaction workflow. Preserve the reported transaction ID and use `dots files history` / `dots files undo ID` for supported recovery; undo refuses destructive restoration after drift. File mappings, native app files and published themes retain their respective ownership rules.

Package output roles and their consumers are listed in [package output colors](packages.md#output-colors). They inherit profile colors and apply on the next invocation. Native `apps.pkgs` behavior controls remain in pkgs JSON, including the default-enabled `upgrade.gem_system` self-update.

## Application identities

Use `apps.APP.icon` for the shared glyph that represents an application. For example, the Keys menu shows `apps.codex.icon` in the Codex category. Tmux can choose a different Codex glyph for its badge and quota display.

`apps.all.colors` styles the glyph for the **All** row in the Keys menu. Use `fg` to set its foreground, or inspect the whole color group to see its background and text attributes as well.

```sh
dots config get apps.all.colors
dots config set apps.all.colors.fg cyan
dots config get apps.codex.icon
dots config set apps.codex.colors.fg cyan
dots config set apps.cli.colors.icons.codex.bold true
dots config set apps.tmux.icons.codex 'C' --profile termux
dots config unset apps.tmux.icons.codex --profile termux
```

The shared glyph and color fields inherit through the normal profile layers. Within each layer a consumer override wins for its own field. An empty glyph hides the icon, and an explicit `false` disables that attribute. A shared glyph foreground or background can be used as a color reference, for example `apps.codex.colors.fg`.

FZF already uses `apps.fzf.colors.fg` and `apps.fzf.colors.bg` to style its own interface. All eight fields for its Dots glyph therefore live under `apps.fzf.colors.icon`, including `apps.fzf.colors.icon.fg` and `apps.fzf.colors.icon.bold`. For Neovim, `apps.nvim.icon` sets the Dots glyph. The separate `apps.nvim.icons` map controls glyphs inside Neovim.

Older scripts and preferences can use the following spellings. Human lists, the Config browser and unprefixed key completion show the identity once. Aggregate JSON retains its earlier paths alongside the new identities.

| Earlier spelling | Intermediate spelling | Current field |
| --- | --- | --- |
| `icons.applications.APP` | `apps.APP.identity.icon` | `apps.APP.icon` |
| `colors.icons.applications.APP.FIELD` | `apps.APP.identity.colors.FIELD` | `apps.APP.colors.FIELD` |
| `colors.icons.applications.fzf.FIELD` | `apps.fzf.identity.colors.FIELD` | `apps.fzf.colors.icon.FIELD` |
| `icons.apps.cli.applications.APP` | `apps.APP.identity.overrides.cli.icon` | `apps.cli.icons.APP` |
| `colors.apps.cli.icons.applications.APP.FIELD` | `apps.APP.identity.overrides.cli.colors.FIELD` | `apps.cli.colors.icons.APP.FIELD` |
| `icons.apps.tmux.applications.codex` | `apps.codex.identity.overrides.tmux.icon` | `apps.tmux.icons.codex` |

`icons.navigation.codex` also addresses the shared Codex glyph. To convert saved spellings, use the [key migration](#canonical-keys-and-completion).

## Canonical keys and completion

Feature styles use `colors.apps.todo`, `colors.apps.fonts`, `colors.apps.wiki`,
`colors.apps.pkgs` and `colors.apps.menu` for both reports and popups. Popup geometry uses
`formatting.apps.menu.popup`, popup colors use `colors.apps.menu.popup`, and
Font preview placement uses `formatting.apps.fonts.preview`. Native FZF slots,
Neovim highlight names, weather/pkgs settings, environment names and file IDs
retain their native spelling and owner.

Tab at the key position searches all full leaf keys by default, for example
`dots config set ` followed by Tab. Type `..` then Tab for immediate branch
choices. The trigger is consumed on selection and fzf-tab opens with an empty
search field. `colors..` then Tab starts inside Colors; selecting a branch leaves
a trailing dot, so another Tab continues through its children. Bracket-quoted
native keys remain intact. The former `@` shortcut is no longer needed.

A completed leaf followed by a space and Tab offers its Allowed values,
including Dots settings, style booleans and application enums, or its symbolic
colors/cached glyphs with names and codepoints. Zsh uses its existing fzf-tab menu;
other shells use their native completion surfaces. The `..` shortcut only applies
to configuration keys; literal values and other command completions are unchanged.
Readers and completion accept old aliases, while discovery and new writes use
canonical keys. No shell startup scan, glyph download or publication occurs.

```sh
dots config set colors.apps.todo.field.alias.value.fg colors.daylight.day.fg
dots config set colors.apps.tmux.clock.icon.fg palette.rosewater
dots config set apps.tmux.clock.icon_mode daylight
dots config set apps.tmux.session.multiple true
```

See [tmux component preferences](tmux.md#component-preferences) for spans,
platform limits and activation.

To rename existing saved keys, preview and then apply the retained transaction:

```sh
dots config migrate --keys --all-profiles --json
dots config migrate --keys --all-profiles --apply --yes --json
```

Without `--all-profiles`, only the selected profile is rewritten. The all-profile
operation includes shared defaults and declared profiles. For application identities it covers both unified schema-2 JSON and legacy preference layouts. If two spellings declare the same field in the same scope, equal values merge. Differing values stop migration before any file is written. The diagnostic identifies the source and the two keys so you can choose which declaration to keep before rerunning the preview. Different shared, parent, profile and consumer scopes retain their individual declarations. The migration compares effective
consumer values before saving, preserves TOML comments and unrelated fields,
rejects conflicting aliases and stale inputs, and is a no-op when repeated.
Use the reported transaction with `dots files undo ID` for guarded recovery.
Migration does not activate a profile, select a theme or reload a shell.


Backup defaults are `apps.bak.store="~/.bakstore"`, `apps.bak.location="store"`, and `apps.bak.mode="move"`. Alternatives are adjacent location and copy mode. Profile inheritance and explicit flags apply; changes take effect next invocation. There is no saved backup opt-out. Reports use existing CLI presentation controls; link rows use resource styles and `icons.operations.link`.

## Preference files and appearance import

| Data | Shared defaults | Profile overrides |
| --- | --- | --- |
| Shared colors, icons, shell settings, and per-application preferences | `default/config.json` | `profiles/NAME/config.json` |
| Identity, inheritance, environment, paths and managed mappings | — | `profiles/NAME/profile.json` |

The checkout ships shared defaults and sparse schema-2 overrides for Linux, Termux and Windows. WSL inherits Linux. A profile file appears on its first preference override. Removing its last override restores inheritance. When older declarations still exist beside a unified file, an empty schema-2 marker keeps those superseded declarations inactive.

In JSON, shared roles live under `colors` and `icons`. Application objects can contain `settings`, `formatting`, `colors` and `icons`. The singular `apps.NAME.icon` holds the application’s own glyph. The renderer’s plural `icons` map can hold glyph overrides for the applications it displays. See [application identities](#application-identities). For example, `apps.fzf.settings.preview_window` stores the value also reached through `settings.fzf.preview_window`. Application views of `env` and `files` read their profile declarations. Weather, package and Codex native controls continue to use their application files. Use `dots config path KEY --profile NAME` to find a field’s edit destination and `dots config explain KEY` for its effective value and source.

Existing schema-1 JSON, inline manifest preferences and the literal `[controls]` tables of split TOML layouts remain readable. Each scope keeps its layout until explicitly migrated. A schema-2 file is authoritative for that layer.

```sh
dots config set apps.cli.logo_gradient installer
dots config set colors.ui.heading.fg cyan --profile windows
dots config unset colors.ui.heading.fg --profile windows
dots config import termux --profile windows --dry-run
dots config import termux --profile windows --apply --yes
dots config import termux --apply --yes  # target shared defaults
dots config migrate --layout unified --all-profiles --json
dots config migrate --layout unified --all-profiles --apply --yes
```

Import reads explicit portable appearance declarations from either layout. Source profile customizations include inherited profile declarations. Use `SOURCE=defaults` to explicitly copy shared appearance. Imported fields win, and unrelated target fields survive. The destination keeps its current layout. Colors, icons, formatting and portable display controls such as CLI logo, Fonts/Wiki display and tmux status appearance are eligible. Shell settings, structural file mappings, environment, package policies, backup locations and native application files stay with their owners. A preview runs by default. The interactive Config import offers Cancel and Save. Noninteractive saves require `--apply --yes`.

`dots config migrate --layout unified` collects the selected profile’s explicit preferences in a schema-2 `config.json`. Use `--profile NAME` to select another profile, `--defaults` for shared preferences alone, or `--all-profiles` for the shared defaults and every declared profile. A profile may keep its legacy layout while its parent uses schema 2. The bare `--layout` spelling retains the older separation workflow for legacy profiles.

Review the paths in the preview. Differing declarations at the same address within a layer require resolution. A blocked JSON review lists the affected directories and reasons. Sidecar TOML beside an already unified file must agree with its active declarations before it can be removed. Migrations transfer explicit values including false, empty glyphs and nullable controls. Structural fields remain in `profile.json`.

Apply uses one retained Files transaction. Its guards reject edits since the preview was built. A second unchanged migration writes nothing. `dots files undo TRANSACTION` restores original JSON, comments and TOML bytes, with the usual drift checks. Imports and migrations take effect on subsequent reads. Use `dots config refresh` separately when published visuals need updating.

The [tmux clock controls](tmux.md#retained-widget-readings) include automatic location acquisition, its refresh interval and sun-time retention. They use the same Config editor, completion, precedence and published preference refresh as the other `apps.tmux.clock` settings.

## Completion appearance controls

`apps.completion.enabled` and `colors.apps.completion.*` configure the Zsh
completion display through the same CLI/browser and shared/profile preferences.
Foreground, background and text attributes are supported for candidate, command,
option, value, branch, tag, remote, description, heading and separator roles.
Completion-only saves activate at the next Zsh prompt without theme publication;
other shells expose the same configuration data without a new display consumer.
See [completion appearance](shell-environment.md#completion-appearance) for
examples, defaults, color policy and the initial code-loading requirement.
