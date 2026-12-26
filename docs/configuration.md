# Configuration: inspect, change and explain

## Named profile preferences

Use `dots config set DOTS_INIT_ALIASES 0 --profile windows@work` to save a
single override. `dots config unset DOTS_INIT_ALIASES --profile windows@work`
resumes inheritance. `dots config browse --profile windows@work` works before
activation. The unqualified preference writer still targets shared defaults.
Use `--profile windows` to work directly on the base. Native application files,
package lists and path aliases stay with their original owners.
[Create and select a profile](profiles.md#named-overrides)

## Markdown viewer

`cli.markdown_viewer` selects the renderer for Dots CLI Markdown displays:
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
views retain readable plain text. Wiki's existing `wiki.reader=plain`
override still forces plain text; `auto` delegates to this shared preference.

```sh
dots config set cli.markdown_viewer
dots config set cli.markdown_viewer leaf --profile termux
dots config set cli.markdown_viewer auto --profile termux
dots config unset cli.markdown_viewer --profile termux
dots config explain cli.markdown_viewer
```

The key-only form opens the normal Config editor. The Wiki submenu also provides
**Markdown viewer**. Config details show installed choices; completion always
offers the portable finite choices. Profile overrides inherit from their parent
and shared defaults. Reset removes the selected profile override; saved changes
apply to the next document view without a theme publication or application reload.
The same activation is reported by `config set`/`unset --dry-run --json` through
both Bash and native PowerShell; previews leave preferences and publication state unchanged.

## Git views and shared progress

`git.view` accepts `default` (initial value), `short` and `verbose` for terminal/menu Git reports. `cli.progress` accepts `none`, `spinner`, `bar` and `both` (initial value) for existing shared progress consumers. Both use the ordinary profile/parent/shared-default precedence, Config browser, completion and reset behavior. Changes take effect at the next invocation or popup; they do not publish a theme or reload applications.

`files.list_view` selects `short` (initial value), `default`, or `verbose` for `dots files ls`, `dots files list`, and the Files menu’s List entry. `files.group_by_status` starts enabled. Disable it for ID ordering or pass `--sort` to override the order once. Both settings take effect on the next listing. [Files list views](files.md#list-views)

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

These glyphs follow shared-default, parent-profile and selected-profile inheritance, with optional `icons.cli.git.status.*` overrides. Empty hides an individual icon; unset/reset removes an override. The existing `DOTS_ICONS` policy controls all icons. Each heading uses its Git status color for both glyph and text; staged and unstaged colors retain their existing meanings. Other apps' `icons.git.*` symbols are independent. These controls apply on the next invocation without theme publication or application reload.

```sh
dots config set icons.git.status.modified ''
dots config set icons.git.status.ignored ''
dots config unset icons.git.status.modified
dots debug demo git --static
```

These commands edit shared defaults; add `--profile ID` for a profile override. Glyphs are literal printable text (up to 64 characters), so text alternatives also work. Status icons decorate existing records and do not change which files Git inspects or includes. See [Git views](git.md#output-views) for combined-state selection and plain output.

### Progress appearance

Run `dots debug progress` to [preview every preset](debug.md#preview-spinner-and-bar-presets).
Choose a name in `dots config browse --query cli.spinner` or
`dots config browse --query cli.progress_bar`. The default spinner is
`braille` (`⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏`). For a growing row of ASCII periods,
run `dots config set cli.spinner ellipsis`. It cycles through `.`, `..` and `...`
in three columns so the text beside it stays still. For a two-cell spinner that cycles through `𝍠 𝍡 𝍢 𝍣 𝍤`, use `dots config set cli.spinner counting-rods`. The Codex title and tmux window spinners are independent.
The `nerd-font` spinner cycles through
``. Both Nerd Font presets require a compatible terminal font.

| `cli.progress_bar` | Appearance |
| --- | --- |
| `default` | Uses your individual bar icons, initially `[━━--]`. |
| `nerd-font` | Uses empty `` and filled `` cells. The left end fills when work starts and the right end fills at completion. |
| `ascii` | Uses `[##--]` even with icons enabled. |

To select both Nerd Font presets on the phone and check them together, run

```sh
dots config set cli.spinner nerd-font --profile termux
dots config set cli.progress_bar nerd-font --profile termux
dots debug demo progress
```

These choices apply to shared Dots progress, including `pkgs` and `dots pkgs`.
`DOTS_PROGRESS` overrides the mode and keeps the chosen presets. Disabling
icons gives ASCII fallbacks. The [Bash and Zsh helpers](shell-utils.md#spinners-and-progress-bars)
also accept numeric IDs. Standalone `git-it` has its own animation.

Use `dots config unset cli.progress_bar --profile termux` or
`dots config unset cli.spinner --profile termux` to restore the inherited choice.
The selected profile takes precedence over its parent and shared defaults.
Commands pick up saved preferences on their next invocation without a theme
refresh. Open a fresh shell for helpers that loaded settings at startup.

Use `dots config browse --query progress` to adjust the default bar glyphs and
the color roles shared across presets.

| Key | Default | Meaning |
| --- | --- | --- |
| `icons.progress.bar.filled` | `━` | Filled cell |
| `icons.progress.bar.empty` | `-` | Unfilled cell |
| `icons.progress.bar.left` / `right` | `[` / `]` | Surrounds; empty hides either side |
| `colors.cli.progress.filled.fg` / `percentage.fg` | `colors.ui.heading.fg` | Filled cells and percentage; current theme aqua |
| `colors.cli.progress.empty.fg` / `surround.fg` | `colors.ui.muted.fg` | Empty cells and surrounds |
| `colors.pkgs.manager.fg` | `accent` | Package manager labels such as npm, pip, apt and uv, bold by default |
| `colors.pkgs.package.fg` | `bright_magenta` | Package names in picker rows, reports and progress, bold by default |
| `colors.pkgs.picker.description.fg` | `light_foreground` | Package descriptions in FZF, independently of the muted middle dots |

Each glyph is a single printable display cell. Config suggests alternatives such as `─`, `═`, `█`, `#`, `=`, `░` and `·`; choose them individually. Combining, wide, control and multicharacter values are rejected. ASCII mode preserves configured ASCII glyphs and substitutes `#`, `-`, `[` and `]` for non-ASCII ones. Each progress color role also supports `bg`, `bold`, `dim`, `italic`, `underline`, `reverse` and `strikethrough`. Spinner/activity styles retain their separate controls.

```sh
dots config set icons.progress.bar.filled '='
dots config set colors.cli.progress.empty.fg muted
dots config set colors.pkgs.manager.fg accent
dots debug demo progress
dots debug demo pkgs --static
```

The [mock output gallery](debug.md#mock-output-gallery) previews current settings without running package or repository operations. Restart a running demo to pick up changed settings.

## Help and usage preferences

`cli.tagline` sets the root help phrase beneath the Dots artwork. Its default is `Manage your dotfiles and more...`, without a `dots —` prefix. The value is literal, printable single-line text; an empty string hides it, and null/unset inherits. The default tagline style uses the selected theme's accent if present, otherwise the ordinary foreground.

`colors.cli.help.*` styles help text across Dots, bundled applications and standalone aliases. The [help role table](presentation.md#help-syntax-and-tagline) defines executable, command, subcommand, option/flag, argument, heading, description, punctuation and tagline defaults. Each role supports `fg`, `bg`, `bold`, `dim`, `italic`, `underline`, `reverse` and `strikethrough`. Existing color references, fieldwise inheritance and reset apply. These preferences affect help and usage, including parser-error usage; ordinary reports and authored artwork retain their existing settings.

```sh
dots config browse --query colors.cli.help
dots config set cli.tagline 'Manage your dotfiles and more...'
dots config set colors.cli.help.argument.fg magenta
dots config explain colors.cli.help.tagline.fg
dots config set cli.tagline ''
dots config unset cli.tagline
```

These examples use shared defaults; add `--profile ID` for a profile override. Help-only saves activate on the next invocation without theme publication or application reload. Config previews/explanations show the same missing-accent fallback as help. Basic Bash and PowerShell help remain usable with built-in defaults when Python is absent.

## Theme color tables

`dots config browse --query theme.` includes appearance settings for the
[theme color table](themes.md#color-tables). The table reads the effective
profile, its parents and shared defaults on each invocation. Saving these
display options needs no theme publication or application reload.

| Key | Effect |
| --- | --- |
| `theme.icons.swatch` | Color block for each row. Choose Default for `●` or leave it empty to hide the block. |
| `theme.colors.title` | Theme and flavor in bold accent by default |
| `theme.colors.name` | Color names in bold foreground by default |
| `theme.colors.border` | Selection color for box edges and dividers |
| `theme.colors.label`, `theme.colors.value` | Dim foreground for labels, regular foreground for values |
| `theme.formatting.indent` | Space before the left border, 0 to 4 cells, default 0 |
| `theme.formatting.cell_padding`, `theme.formatting.swatch_gap` | Inner padding and space after the block. Each accepts 0 to 4 cells and defaults to 1. |

Color roles take the usual `fg`, `bg` and style fields. Both `theme.colors.name.bold`
and `colors.theme.name.bold` address the same field. Use `config unset` to return
to the inherited value.

Run `dots config set theme.icons.swatch` to choose a preset, search Nerd Fonts or enter custom text. Tab completion inserts the preset value. To save one directly, use `dots config set theme.icons.swatch '▕█▏'` or `dots config set theme.icons.swatch solid-2`. Try the presets without saving with **Alt-B** in the [theme switcher](themes.md#interactive-theme-switcher).

| Block | Preset | Block | Preset |
| --- | --- | --- | --- |
| `●` | Default | `inset-solid` | Inset solid |
| `▕░▏` | Framed shade | `` | Square |
| `▕█▏` | Framed solid | `󰘷` | Shadow |
| `▐█▌` | Thick frame | `󱓻` | Rounded square |
| `▐██▌` | Wide thick frame | `󰿦` | Texture box |
| `▐▌` | Split | `󰔌` | Texture |
| `solid-2` | Solid 2 space | `` | Big dot |
| `󰚍` | Solid | `󰝥` | Circle |

Framed blocks use the row color across the entire center, including both middle cells of `▐██▌`. Split uses it on the left. The remaining strokes use the displayed theme’s `darker_background`. Solid 2 space paints the background of two spaces with the row color. Single glyphs and custom text use the row foreground color. The private-use glyphs require a compatible Nerd Font.

**Inset solid** shows `█󰚍 ▌` with the row color on `󰚍`. The space after the icon leaves room for wide Nerd Font glyphs. Both edges and the backing behind the middle two cells use `darker_background`. Press **Alt-B** once from Solid to preview it, or run `dots config set theme.icons.swatch inset-solid` to save it.

Single-character blocks, the thick frames `▐█▌` and `▐██▌`, and Inset solid include one trailing space before `swatch_gap`. With the default gap, two spaces separate these blocks from the color name. Setting the gap to zero leaves one space.

## Web bookmark icons

Use `dots config browse --query icons.www` to change the globe (`icons.www.bookmark`) or a site glyph such as `icons.www.github`. A bookmark's own `--icon` overrides these defaults. Run `www bookmarks edit TARGET --icon=` to restore automatic selection for that entry. [Bookmark icon rules and defaults](shell-utils.md#web-links-and-bookmarks)

## Cleanup preferences

`cleanup.checkpoint_min_age_days` is an integer from 0 to 36500 (default 30).
It controls the next invocation's checkpoint age filter; `--older-than`
overrides it. Normal default/parent/profile resolution, validation and reset
apply. Use `dots config browse --query cleanup` or Cleanup → Configuration.
Shared CLI formatting, semantic colors and resource styles apply to human views;
`icons.menu.cleanup` controls the family icon. Approval and arbitrary deletion
paths are not persistent preferences. See [Cleanup](cleanup.md).


## Clipboard preferences

`clipboard` controls optional copy recording, bounded retention, deduplication, exclusions, watcher polling and previews. `colors.clipboard.*` and `icons.menu.clipboard` style human reports; existing CLI/menu formatting and popup preferences remain authoritative. See the [defaults and activation table](clipboard.md#configuration-and-storage). Config exposes these through its normal hierarchy, validation, reset, completion and browser. Saves apply on the next invocation or watcher poll without publishing a theme or starting capture.

`dots config` manages Dots preferences and supported application controls. Use `dots files` when you want to manage an application's configuration file as a resource, and `dots theme` when you want to select or publish a palette. These operations have different owners and recovery records.

## Inspect before changing

```sh
dots config list
dots config get formatting.menu.popup.width
dots config explain formatting.menu.popup.width
dots config path
dots profile layers
```

`get` prints the effective value; `explain` adds its source, supported choices, consumer and activation behavior. Scalar values and paths remain useful in scripts. Add `--json` for structured data; object and array values have readable terminal views. Unknown keys fail instead of creating an unused preference.

## Config precedence

For shared colors, icons, formatting and application preferences, the active profile overrides its parent layers, which override shared defaults. Within a layer, an application-specific override wins over the general value. Inheritance is fieldwise: changing one style field does not erase the others. Unset/null resets supported fields to their inherited value; `false` and an empty icon remain explicit values where supported.

Unqualified `set`/`unset` and Config browser edits save Dots preferences to shared defaults. Use `--profile ID` to edit that profile instead; `--defaults` makes the shared target explicit. These scopes cannot be combined. Ordinary `get`/`list` still inspect effective active-profile values; `--defaults` inspects shared values only. `profile.alias` does not inherit. Native Weather, pkgs and Codex-alert preferences retain their native file owners, including for unqualified writes. Shell startup settings also support explicit environment overrides and legacy settings files, as explained in [environment precedence](shell-environment.md#settings). See [profile configuration](profiles.md#profile-configuration) and [data contracts](specification.md) for exact rules.

## Browse by app or by type

`setup.dependencies` enables reviewed prerequisites and shell tool selection by default. `DOTS_INIT_ALIASES` controls the [Dots shell shortcuts](shell-init.md#path-and-command-shortcuts) independently. When one mapping has both a current and a historical application group, the browser keeps the requested `files.<group>` spelling. Both views address the same file record.

Every app setting has one owner. For example, `bash.colors.bg` and `colors.bash.bg` read and edit the same field. Completion follows the direction you type. Group reads combine the contributing fields. A bulk edit must resolve to a single writable owner.

```sh
dots config get fzf.colors
dots config get colors.fzf
dots config explain 'fzf.colors["fg+"]'
dots config list nvim colors icons
```

Bare `files` returns managed mappings. Use `files.settings` for Files preferences and `files.fzf` or `fzf.files` for FZF mappings. `profile.alias` identifies profile metadata. `env` selects environment declarations, including redaction and profile ownership.

## FZF preview order

The shell file pickers and Zsh fzf-tab use `fzf.settings.previewers.<type>` when a selection needs a preview. Each list is tried in order. An empty list hides that type’s preview.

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

A custom renderer takes an executable and literal arguments. Whole arguments can use `{path}`, `{word}`, `{description}`, `{width}`, or `{height}`. Missing or failing tools fall through to the next renderer. The Markdown `wiki` renderer honors `cli.markdown_viewer`. When the chosen program fails, FZF tries the next entry in the configured Markdown list. The Wiki’s explicit plain mode succeeds immediately. Without Python, the shell adapter offers a bounded plain preview, including file contents and completion descriptions, using the tools already installed. An inherited `FZF_DEFAULT_OPTS` or `FZF_DEFAULT_OPTS_FILE` keeps control of the caller’s options through startup and theme refresh. With neither supplied, the published Config options apply. An explicit empty `fzf.preview` disables the generated preview. Dots action pickers retain their specialized previews.

## Edit a preference

```sh
dots config set formatting.menu.popup.width '90%'
dots config set formatting.menu.popup.border rounded
dots config set formatting.cli.label_width '40%'
dots config unset formatting.menu.popup.width
dots config set colors.todo.field.acceptance.value.fg
```

The last example opens that option's editor in a usable terminal. Color editors retain semantic roles, `palette.NAME` references and global references such as `colors.daylight.day.fg`. Icons offer the cached Fonts glyph search or literal input. Other typed editors use the key's declared choices or input rules. Explicit values remain available for scripts; omitted values in noninteractive/data/dry-run calls are errors.

Bare `dots config` opens List/Get/Set/Import appearance in shared-default scope. List is read-only. All shows meaningful endpoints across categories: individual icons/settings and grouped color styles such as `colors.todo.field.alias.value`. A selected category immediately shows all its endpoints. Enter opens a style's fg/bg/attribute fields or the selected value's details/actions; Escape returns to the endpoint list. Alt-F opens category/subcategory filters and sorting (key A–Z, Z–A, or local overrides first). Alt-G changes category directly, Alt-A toggles individual leaf fields, Alt-S changes profile/default scope, and F1 opens help. Queries and focus are remembered. Reviewed edits keep Cancel and Save visible, with Cancel selected initially; Alt-P toggles the preview. Cancellation leaves storage unchanged. The [popup guide](profiles.md#configuration-popup) covers the complete interaction.

The [classic List layout](#choose-the-list-layout) prints a categorized terminal report with the profile alias and source path, file-owner counts and corresponding `get` commands, and recursively indented settings, icons, colors, formatting and application controls. Color records combine their fields on one row, for example `high fg:warning,bold,underline` or `selection fg:bright_foreground,bg:selection_background,bold`. The value previews that exact color/style; field names remain blue. An explicitly disabled attribute appears as `bold:false` or its equivalent. Unset fields inherit the style used by the consumer. Icons show their resolved preview color with a muted annotation: native direct color/style names, or the configuration key supplying the color. Menu icon previews use `colors.menu.icon` (theme accent by default), then any consumed icon-specific and representative per-entry overrides, matching the shared menu renderer. This also covers Keys application categories, Weather/navigation choices and launcher icons. Semantic status samples name the actual status or label control; activity/stash/separator samples identify their tmux or Gitmux context. Icons with only the ordinary text-foreground fallback have no color-key annotation. App-specific entries use their corresponding app override. Human icon listings show [tmux Codex markers](#codex-indicators-in-tmux), including inherited values and their sources. The open sample uses its muted indicator style and question uses its red indicator style. Tmux clock/battery samples follow their component styles; window/session samples identify the active state in their annotation. Native weather icons use their native style and fallback rules under Icons; their stored keys remain `wttr.icons` and `wttr.night_icons`. File and Git samples read the existing published theme tables and label their representative filename/type or repository context. Annotations name the native `file-colors.toml` field (following `use` inheritance) or a Vivid suffix rule, rather than inventing a `dots config` key. These published samples are shown only for the active profile; saved native rule edits require the usual explicit theme publication. Other consumers may use a different context. Unbound navigation placeholders remain unannotated. Shared CLI formatting and color/icon preferences apply. JSON and ordinary redirected listings retain their existing formats.

Config menu previews, Details and Save/Reset reviews show paths under the current home directory as `~/…` (`~` for home itself). This includes source/destination files, winning sources, file mappings and path-valued settings, including nested lists and objects. File colors and icons still describe the original resource. Paths outside home, relative paths and literal `${HOME}` references retain their spelling; editors, saved values and scalar/JSON output retain the full original values.

## List categories and fallback values

```sh
dots config list colors
dots config list icons colors formatting
dots config list apps files
dots config list colors icons --json
```

For the whole checkout, List accepts `all`, `icons`, `colors`, `formatting`, `apps`, `files`, `profile`, `settings` and `environment`. Repeated categories appear once in the requested order. With no operands or with `all`, List returns the complete report. Profile/default options can appear between category operands.

The report includes declared Config keys, supported tmux activity icons, and the shipped Neovim highlight and icon catalog. Existing rows whose values come from a published template or a consumer fallback show that value and a muted source note. FZF color rows use the published template colors when their Config override is null, with styled colors/attributes. Runtime-owned values that cannot be read without executing an application identify their owner instead of claiming a resolved value. Profile/default views do not borrow another profile's publication. These are human-view annotations; stored values, JSON, scalar Get and ordinary redirected output retain their data contracts. List never publishes or reloads consumers.

Both tree and classic show the effective foreground, background and attributes together. For file icon styles, the filename or suffix in parentheses identifies the sample used to look up the color. For example, a theme with yellow archives and pink audio files can produce these rows even before you set an icon override.

```text
archive  fg:warning,bold  (.tar.gz)
audio    fg:magenta       (.mp3)
```

An exact match in the current theme uses its color name. Disabling just the archive icon's bold attribute gives `fg:warning,bold:false` and keeps the filename's original style. A shared style that differs across consumers shows the fields they have in common and the note `varies by app`. Use `dots config list cli colors` for the CLI-specific row. When the application supplies the color at runtime, List identifies that dependency. To inspect the configured fields, including `null`, use `dots config list cli colors --json` or pipe `dots config get colors.icons.files.archive.fg` to another command.

### List one application's configuration

Pass an app name to inspect its configuration. Add one or more types to narrow the report, or use `--app NAME` anywhere among the List arguments. The last two examples select the same tmux colors and icons.

```sh
dots config list tmux
dots config list tmux colors icons
dots config list color --app tmux icon
```

For Neovim, `dots config list nvim colors` shows shared controls such as `nvim.color_groups.borders.fg` and individual customizations such as `nvim.colors.SnacksDashboardTitle.fg`. Add `--all-highlights` for every native highlight, including Tree-sitter, LSP and plugin groups. The same flags work with aggregate Get and the interactive Get/Set pickers. JSON defaults to the full native inventory and accepts `--highlights simple`. [Neovim color controls](neovim.md#neovim-colors-icons-and-dashboard)

Human color values use theme names for exact RGB matches. For example, a saved `#cba6f7` reads as `accent` with Catppuccin Mocha. An explicitly chosen name keeps its spelling. Unmatched colors keep their hex, and the edit input retains the saved value. Redirected scalar Get and JSON preserve the underlying value. Shared-default and inactive-profile views use only palette data applicable to their scope.

Use `--app` when the name is also a category. For example, `dots config list all` shows the whole checkout, while `dots config list --app all colors` shows the glyph style of the **All** row in the Keys menu. Likewise, `dots config list files` shows managed mappings, and `dots config list --app files settings` shows the Files command's settings.

Whole-checkout JSON uses list schema 2 and groups app preferences by type. For example, `config.colors.bash.bg` addresses the Bash glyph background, and `config.icons.nvim` holds editor glyphs. The `icons` filter includes the singular `icon` group for Dots application glyphs. An app-scoped JSON report names the selected `app` and places its fields directly under `config`. For example, `dots config list --app all icons --json` returns the glyph at `config.icon`. The `icons` type includes the selected app’s own `icon` and any `icons` map it owns. `color` and `icon` are aliases for the plural selectors. In an app-scoped report, `apps` selects every app-owned type. Profile metadata belongs to the checkout, so the `profile` category by itself produces an empty app configuration.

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

To make the classic view your shared default, run `dots config set config.list_view classic`. Add `--profile NAME` to apply the choice to just that profile. Use `dots config unset config.list_view --profile NAME` to return that profile to its inherited setting. The choice takes effect on the next report. You can also edit it in the Config browser.

List first reads the whole configuration or the selected app's configuration, then formats the selected sections. In either terminal layout, the default `cli.progress=both` shows a spinner and progress bar after half a second and clears them before printing the report. Use `cli.progress` to select a spinner, a bar, both, or neither. Set `DOTS_PROGRESS=none` to suppress the display for an invocation. JSON, dry runs, redirected streams and reports captured by the menu skip the animation. See [progress appearance](#progress-appearance).

Piping or redirecting List keeps the usual plain output. Request `--tree` explicitly to write a plain boxed tree to a file or pipe. `--json` returns the same configuration data in either view.

## Tmux status dividers and padding

The [status rows](tmux.md#status-rows) join adjacent sections directly at `▕▏`. Each component’s `before` and `after` settings control the outer padding. Defaults use `▏` and `▕` where padding exists. Battery and quota have an empty `after`. Internal gaps use `spacer`.

The edge foreground defaults to theme `background`. In automatic workspaces, ordinary headings, windows and Git cells use `colors.tmux.ui.separator.bg` on the opening edge. Each edge keeps the section’s fill. For **Implement this plan?**, the `alert.before` and `alert.after` edges inherit the component’s `plan_ready.fg` (default `yellow`). This applies to window labels, session labels, Termux tabs and compact alert badges. Explicit `surround` styles take precedence. Red and green alerts keep the ordinary edge color.

To add a glyph between components, set `icons.tmux.navigation.separator`. Under `formatting.tmux`, set `session.separator` for the optional session list, `windows.separator` for windows or `tabs.separator` for Termux tabs. All four default to empty strings. The agent rows use the complete `agents.separator` string `▕▏`. The dots between model and reasoning and between quota and Git are independent.

Run `dots config browse --query colors.tmux.ui.separator` to style optional divider text. The foreground defaults to `background` and the background to `darker_background`. A more specific style such as `colors.tmux.agents.separator` can override them.

## Tmux Git status

Run `dots config browse --query tmux.git` to customize the active pane’s
[Git status](tmux.md#status-rows). The same published controls supply defaults
for [`dots git mux`](git.md#git-status-for-tmux). Flags on a command take precedence.

```sh
dots config set tmux.git.placement inline
dots config set tmux.git.scope both
dots config set tmux.git.child.layout '["name","branch","flags","stats"]' --json-value
dots config set icons.tmux.git.modified '!'
dots config set colors.tmux.git.child.name.fg palette.sapphire
dots config unset tmux.git.placement
```

In the [standard workspace row](tmux.md#project-headings-and-window-numbers), the project, submodule and direct parent have independent foregrounds for both symbol and name. The selected project and submodule use cyan. The parent uses the active flavor’s sky swatch and the submodule icon and name in Git status use sapphire. Both fall back to cyan on themes without those swatches. The defaults below keep the Git status label independent of its counts and the workspace heading.

```sh
dots config set colors.tmux.windows.project.active.fg cyan
dots config set colors.tmux.windows.submodule.active.fg cyan
dots config set colors.tmux.windows.project.parent.fg palette.sky
dots config set colors.tmux.windows.inactive.number.fg dark_foreground
dots config set colors.tmux.windows.inactive.number.bold true
dots config set colors.tmux.git.child.name.fg palette.sapphire
```

Use `tmux.git.child.icon` for the submodule symbol, `icons.tmux.hosts.github` for GitHub, and `icons.tmux.git.repository` for the generic symbol. `colors.tmux.git.bg` defaults to `lighter_background`. With automatic placement, the active metrics move below the window list before the branch. Related Git details use remaining cells. The widget hides a related submodule’s branch until you focus that checkout.

| Key under `tmux.git` | Values and default |
| --- | --- |
| `provider` | `native` by default. Choose `gitmux` for the optional external provider and its own YAML. |
| `placement` | `auto`, `inline` or `row`. An explicit legacy `tmux.git_row` still forces row or inline unless a placement at the same or a more specific layer wins. The external provider uses `git_row`. |
| `scope`, `depth`, `max_repositories` | `both` (also `parents`, `children`, `current`), 8 levels (0–32), 64 repositories (1–128). |
| `refresh_seconds`, `relatives_seconds` | 1 and 5 seconds respectively (1–3600). |
| `timeout_ms`, `max_stale_seconds` | 3000 ms (1–60000) and 30 seconds (1–86400). |
| `active.layout` | `["host","branch","divergence","flags","stats"]`. The active icon is initially empty. |
| `parent.layout`, `child.layout` | `["name","branch","divergence","flags"]`. Set `parent.icon` and `child.icon` independently. |
| `branch_max_len`, `branch_trim`, `ellipsis` | 24 cells (0 disables, maximum 1024), `right` (also `center` or `left`) and `…`. |
| `hide_clean`, `swap_divergence` | Both true. Hide the clean check and put ahead before behind. |
| `divergence_space`, `flags_without_count` | Both false. Toggle a gap between arrows or hide numeric file and stash counts. |
| `separator` | ` · ` between repositories. |

A layout accepts 1–32 fields. `remote-branch` shows the upstream and
`remote` combines it with divergence. Other strings are literal text.
Use `icons.tmux.git` for symbols, `colors.tmux.git` for metric and role
styles and `formatting.tmux.git` for outer edges. Foreground, background
and font attributes inherit independently. `tmux.session.repository_icon`
controls the workspace symbols and Git status host lookup. An explicit role style such as `colors.tmux.git.child.fg` applies across that repository, including the label. To recolor just the related submodule icon and name, leave the role foreground unset and use `colors.tmux.git.child.name.fg`.

`tmux.git.overrides` takes an array of exact local matches. This example
styles one submodule when it is active or shown under its parent. Replace
the example root with the physical outermost checkout. Paths use `/`.
Optional fields are `icon`, `layout`, `fg`, `bg`, `bold`, `dim`, `italic`,
`underline`, `reverse` and `strikethrough`. Use literal terminal colors or
hexadecimal RGB in overrides. Remote URLs never select a style.

```json
[{"root":"/home/me/dots","path":"plugins/git-it","icon":"G","fg":"#33cc99","bold":true,"layout":["name","branch","flags"]}]
```

Unset a control to inherit the parent profile or the shared default.
A published generation supplies Config changes to the widget. Replacing
the controller itself requires the usual explicit reload.

## Tmux agent rows

Run `dots config browse --query tmux.agents` to customize [the two bottom rows](tmux.md#agent-rows). Choose [Git placement](#tmux-git-status) separately. These options inherit from the selected profile, its parents and shared defaults. The example commands are independent.

```sh
dots config set tmux.agents.preset codex
dots config set tmux.agents.preset compact
dots config set tmux.agents.fields.thread_id show
dots config set tmux.agents.reasoning_format letters
dots config set tmux.agents.context_label compact
dots config set colors.tmux.agents.version.italic true
dots config set formatting.tmux.agents.separator ' · '
dots config set icons.tmux.agents.subagents ''
dots config set tmux.agents.context_label icon
dots config set colors.tmux.agents.subagent_count.bold true
```

| Under `tmux.agents` | Effect |
| --- | --- |
| `enabled`, `current`, `sessions`, `overflow` | All default on. Turning off both rows bypasses the display wrapper at attachment. Overflow allows focused details to continue on the lower row. |
| `spinner` | The Codex window marker uses spinner 20, ``, during work or thinking. Waiting, input, editor and completion markers keep their own meanings. Explicit Plan, Thinking or Working text takes priority. Disable the spinner to show the underlying marker. |
| `preset` | `compact` by default. `codex` uses the source title order, words and separators with theme colors. |
| `harness`, `counts`, `usage`, `compactions` | Show the badge, positive Codex subagent count, weekly quota and observed compactions by default. Non-Codex summaries keep running and total counts for multiple agents. |
| `model_format` | `compact` displays `GPT-6.3-Astra` as `Astra 6.3`. `full` keeps the identifier. |
| `reasoning_format` | `labels` by default for `low medium high xhigh persist max ultra`. Choose `icons` for `󰰎 󰰑  󰅙 󰰙 󰰐 󰰨`, `letters` for `L m H X P M U` or `full` for the original wording. |
| `context_label` | `counting-rods` by default, `icon` for ``, `dynamic` for the block meter, `compact` for `ctx` or `none`. |
| `context_meter`, `context_value` | Both default to `used`. Set either to `remaining` independently. The used percentage and its label disappear at 0%. |
| `context_color` | `dynamic` uses green at 1–24% used, yellow at 25–49%, orange at 50–74% and red at 75–100%. `fixed` uses the configured style. |
| `fields.NAME` | `auto` follows the preset. `show` and `hide` override it. Use underscores in place of Codex's hyphens, as in `task_progress`, `five_hour_limit`, `used_tokens`, `thread` and `thread_id`. |

`tmux.agents.fields.task_progress` controls both [progress counts](tmux.md#agent-rows) in both presets. Set it to `hide` to skip the Todo lookup. Set `icons.tmux.agents.tasks` to change the default `󰄬` or leave it empty to keep just the text. Use `colors.tmux.agents.task_progress` for the section style.

Both `compact` and `codex` require `tmux.agents.usage=true` and a visible `fields.weekly_limit` for weekly title or cached usage. Hiding weekly usage also skips its cache lookup. The five-hour field has a separate switch. Any visible footer suppresses the native numeric widget on that client, even with no quota field. Use `tmux.codex_usage.enabled` for the widget and `icons.tmux.harness.codex` for the independent slice. An explicit `colors.tmux.codex_usage.fg` overrides numeric thresholds until reset. Icon and text colors still take priority.

Context uses the four `colors.tmux.codex_usage` palette roles independently of the weekly quota thresholds. The five rods advance in 20-point steps, so `𝍣 76%` is red while still showing the fourth rod. The `context_used.bold` and `context_remaining.bold` fields under `colors.tmux.agents` apply to the digits and percent sign in both presets. The same rod sequence is available separately as [CLI spinner 22](#progress-appearance).

For `icons.tmux.agents.subagents` choose `` Hierarchy (default), `` Agent, `󰚩` Robot, `` Team or custom text. An empty icon keeps the number. The footer uses decimal digits and its own `counts` switch. Window and tab formatting under `tmux.indicators.subagents` stays independent. Use `tmux.agents.fields.activity` to hide or show the title spinner beside the badge.

For `icons.tmux.agents.compactions` choose `` (default), `󰦛`, ``, ``, ``, the previous `󰑐` or custom text. An empty icon keeps the count. Unset a profile override to restore the inherited icon.

| Role under `colors.tmux.agents` | Default foreground | Bold | Applies to |
| --- | --- | --- | --- |
| `subagents` | `blue` | No | Footer icon and its first padding space |
| `subagent_count` | `bright_blue` | Yes | Codex footer, window, borrowed session marker and upper Termux tab counts |
| `compactions` | `light_foreground` | No | Compaction icon |
| `compaction_count` | `foreground` | Yes | Compaction number |

Run `dots config list tmux` for the full field catalog. Field settings control rendering immediately after visual publication. Existing titles can only supply their own fields. The optional [status title setup](tmux.md#agent-rows) also uses explicit field choices when composing the next native title. Activity, run state and final thread ID remain in the source for attention matching even when hidden. Choosing the combined model or fallback thread title avoids redundant separate fields.

Use `colors.tmux.agents.NAME` for individual field styles, including foreground, background and nullable attributes. The shared `colors.tmux.agents.bg` fills unused space on both rows with the theme's `background`. The sections and their padding use `current.bg` on the upper row and `sessions.bg` on the lower row. Both default to `dark_background`. The [section edges](#tmux-status-dividers-and-padding) use `background` on that fill. For non-Codex session totals, the bold `running` count uses the accent, `slash` uses `dark_foreground` and the bold `total` uses `foreground`. The Codex badge and run state inherit the window marker color while focused. Elsewhere the badge inherits the quota color.

The model and version start yellow with a bold version. Reasoning uses muted for low and medium, yellow for high, orange for extra high and persistent, red for max and bright red for ultra. Persistent and ultra are bold. Customize a level under `colors.tmux.agents.reasoning`, `icons.tmux.agents.reasoning` or `formatting.tmux.agents.reasoning` with keys `low`, `medium`, `high`, `xhigh`, `persistent`, `max`, `ultra`. The model divider `·` inherits the Git/quota divider color. Override it with `colors.tmux.agents.model_separator`. Set the two divider strings independently under `formatting.tmux.agents.separator` and `formatting.tmux.agents.model_separator`. Harness, context, task, compaction and token-arrow glyphs live under `icons.tmux.agents`.

## Codex indicators in tmux

Codex shows its action description in the pane. The tmux marker stays compact. Working and Thinking share the bold accent marker by default. An ordinary wait uses accent. Idle uses `light_foreground` in the selected window and `dark_foreground` in other windows. Plan waits use magenta. With a visible Plan mode footer, active work uses bold magenta. Idle Plan markers on the lower row use normal-weight magenta without dimming in selected and background windows. A confirmed question takes priority in bright red. When Codex asks **Implement this plan?** after completing a turn, the alert uses yellow. Other completed turns use bright green.

| What to change | Config key |
| --- | --- |
| Working color, also inherited by Thinking | `colors.tmux.indicators.working.fg` |
| Selected and inactive idle colors | `colors.tmux.indicators.open.active.fg` and `colors.tmux.indicators.open.inactive.fg` |
| Shared idle override | `colors.tmux.indicators.open.fg` overrides both focus defaults. A harness-specific `open.fg` takes precedence over it. |
| Active Plan color | `colors.tmux.indicators.plan.fg` |
| Idle Plan color and emphasis on the lower row | `colors.tmux.indicators.plan_idle.fg`, `.dim` and `.bold` |
| Implementation prompt label | `colors.tmux.windows.plan_ready.fg`, `colors.tmux.tabs.plan_ready.fg`, `colors.tmux.session.plan_ready.fg` |
| Marker appearance | `icons.tmux.status.STATE`, `tmux.indicators.STATE.text`, `colors.tmux.indicators.STATE`, `formatting.tmux.indicators.STATE` |

For the new marker overrides, replace `STATE` with `thinking`, `plan`, `plan_idle` or `plan_ready`. Thinking inherits Working. Active Plan mode builds on Working or Thinking. Idle Plan mode inherits the `open` icon, text and spacing. The implementation prompt inherits the finished alert style and uses yellow by default. A text override takes precedence over that state's icon. Unset an override to resume inheritance, or set an empty string to hide the marker and its spacing.

```sh
dots config browse --query tmux.indicators
dots config explain colors.tmux.indicators.plan.fg
dots config set colors.tmux.indicators.working.fg bright_cyan
dots config unset colors.tmux.indicators.working.fg
```

`tmux.indicators.plan.enabled` defaults to `true`. Run `dots config set tmux.indicators.plan.enabled false` to turn off active and idle Plan footer checks and implementation prompt detection. Working and Thinking still use the title, idle uses `open`, and new completions use ordinary finished settings. See [privacy and detection limits](safety.md#codex-attention-bridge).

### Harness icons and subagents

Codex, Claude Code and Pi share the same [status rules](tmux.md#attention-and-status) and [Termux delivery settings](#codex-warning-toast). The harness icon changes in place. For example, a working Codex window with a quota slice and three running agents might show `1 󰪤 ₃`. A question shows `▏1 󰘥 ▕` in red, a plan awaiting a decision uses the same symbol in yellow, and a finished turn shows `▏1 󰄴 ▕` in green.

| Config key | Choices and defaults |
| --- | --- |
| `icons.tmux.harness.codex` | ``, ``, ``, `slice`, Off or literal text |
| `icons.tmux.harness.claude` | ``, ``, ``, `slice`, Off or literal text |
| `icons.tmux.harness.pi` | ``, ``, `󰏿`, `Pi`, `slice` (Pi fallback only), Off or literal text |
| `colors.tmux.harness.NAME.STATE.fg` | Optional foreground for one harness and state, inheriting the shared style |
| `tmux.indicators.finished.seconds` | 1–60 seconds, default 2 when already selected |
| `tmux.indicators.subagents.enabled` | Show positive counts by default |
| `tmux.indicators.subagents.format` | `none` for bare digits, `a*`, `a:*`, `sa*`, `sa:*`, ` *` or up to 64 printable characters |
| `tmux.windows.order` | `hierarchy` sorts real windows by the selected pane’s directory. `manual` keeps your order. |
| `colors.tmux.windows.project.active` | Bold `cyan` on `selection` for the selected [project heading](tmux.md#project-headings-and-window-numbers) |
| `colors.tmux.windows.project.inactive` | Regular `muted` on `dark_background` for inactive projects |
| `colors.tmux.windows.project.parent` | Regular `palette.sky` with cyan fallback on `lighter_background` in a separate cell, even when the parent has no window. |
| `colors.tmux.windows.submodule.active` | Bold cyan on `selection` for the selected submodule icon and name |
| `colors.tmux.windows.inactive.number` | Bold, undimmed `dark_foreground` for unfocused window numbers |
| `colors.tmux.git.child.name` | Submodule icon and name in Git status, using `palette.sapphire` with a cyan fallback |
| `colors.tmux.windows.submodule.inactive` | Regular `muted` on `dark_background` for inactive submodules |
| `colors.tmux.windows.directory.active` | Bold `blue` on `selection` for the selected directory, including a project subdirectory |
| `colors.tmux.windows.directory.inactive` | Regular `muted` on `dark_background` for other directories, including ordinary parents |
| `colors.tmux.indicators.subagents.fg` | Override the count color on windows, borrowed session markers and tabs. Unset to use the shared Codex count color or the marker color for other harnesses. |
| `tmux.indicators.editor.enabled` | Follow Neovim during Codex Ctrl+G editing by default |
| `colors.tmux.indicators.editor.MODE.fg` | `normal`, `insert`, `visual`, `replace`, `command` or `terminal` |

Shared defaults use `` for Codex, `` for Claude Code and Pi, and bare monospaced counts. The Termux profile selects `slice` for Codex, `` for Claude Code and `Pi` for Pi. Set a harness icon to `off`, `none`, `null` (literal string) or empty to hide only its identity. Triggered icons, alert edges, optional suffixes and counts remain available. Replace `NAME` with `codex`, `claude` or `pi` and `STATE` with `open`, `working`, `thinking`, `waiting`, `plan`, `plan_idle`, `question`, `attention`, `finished` or `plan_ready`. Thinking applies to Codex only. An explicit state text replaces its corresponding glyph. A harness-specific foreground takes precedence over the matching shared indicator color.

Each unquoted `*` inserts the count. Write `'*'` to display a literal asterisk. Without a placeholder, Dots adds a space and the count after the label. For example, `team '*' *` gives `team * ³` for three running agents using superscripts.

### Choose a status icon

Each `tmux.indicators.STATE.icon_mode` setting is independent. The first choice in each row is the default. Select `harness` to keep the configured identity, including a changing quota slice.

| Setting | Choices | When it applies |
| --- | --- | --- |
| `tmux.indicators.open.icon_mode` | `thread`, `harness` | Idle Codex windows, including idle Plan mode |
| `tmux.indicators.finished.icon_mode` | `check`, `harness` | During the green completion alert |
| `tmux.indicators.todo_idle.icon_mode` | `check`, `harness` | While a Codex session opened through [Todo](todo.md) is idle, in its usual idle color |
| `tmux.indicators.question.icon_mode` | `question`, `harness`, `suffix` | A confirmed question or approval, including after acknowledgement |
| `tmux.indicators.plan_ready.icon_mode` | `question`, `harness` | A completed plan awaiting a decision |
| `tmux.indicators.waiting.icon_mode` | `wait`, `harness`, `suffix` | A verified background terminal wait |
| `tmux.indicators.editor.icon_mode` | `modes`, `edit`, `harness` | Codex Ctrl+G prompt editing in Neovim |

With `thread`, the default Codex identity and quota slice give way to `icons.tmux.status.open` (``) for a named Codex thread or `icons.tmux.status.unnamed` (``) when the [terminal title](tmux.md#agent-rows) supplies no name. Custom harness text and hidden identities keep their settings. Use `tmux.indicators.open.text` to override both thread icons. The editor, Todo and alert presets keep priority.

The `check` and `question` presets use `icons.tmux.status.check` (󰄴) and `icons.tmux.status.question` (󰘥). The `wait` preset shows `icons.tmux.status.waiting` () alone. Choose `suffix` to append the wait icon or `icons.tmux.status.question_suffix` () to the harness. Explicit question or waiting text still applies. A Plan-ready text or icon override takes precedence over the shared question glyph. Use `tmux.indicators.attention.text` for ordinary attention and `tmux.indicators.finished.text` for a green completion. Plan decisions have their own `plan_ready.text`. Each has separate `before`, `after` and `spacer` values under `formatting.tmux.indicators`. The automatic Todo name uses `icons.tmux.status.todo`. Its idle check follows `todo_idle.icon_mode` independently of the ordinary thread icon.

The Config browser shows a window example for the selected profile, including current and inactive idle colors. A sample frame or 50% slice is illustrative and never queries live usage. Explicit activity text wins in order of Plan, Thinking and Working, then a live Codex frame wins over the icon or slice. Empty text hides the glyph. Reset an override to inherit again. A replacement wait uses Waiting formatting. A suffix leaves the activity style in place and adds a separate Waiting span.

Copy, Prefix and Zoom are independent. Each `tmux.indicators.{copy,prefix,zoom}.enabled` switch defaults to true. Shared labels are `C`, `PRFX` and `ZOOM`. Setting the corresponding `.text` to empty hides the frame and gap. Old overrides for the tmux heading, selected tab icon or spacer and Claude or Pi Thinking have no renderer. You can still inspect and unset saved values.

All three editor presets follow `colors.tmux.indicators.editor.MODE.fg`. The `edit` preset always uses `icons.tmux.status.edit` (󰣕). The `modes` preset changes the icon too. Customize any of these under `icons.tmux.editor.MODE`.

| Mode | Normal | Insert | Visual | Replace | Command | Terminal |
| --- | --- | --- | --- | --- | --- | --- |
| Glyph | 󰰔 | 󰰅 | 󰰬 | 󰰠 | 󰯳 | 󰰦 |

```sh
dots config browse --query tmux.indicators
dots config set tmux.indicators.editor.icon_mode edit
dots config set tmux.indicators.question.icon_mode suffix
dots config set tmux.indicators.waiting.icon_mode wait
```

### Choose number styles

Set each display separately. The upper Termux tabs use `tmux.tabs.digits`, the lower session labels use `tmux.session.digits` and window numbers use `tmux.windows.digits`. All three default to `decimal`. Running agent counts use `tmux.indicators.subagents.digits`, which defaults to `mono`. Changing the style leaves shortcuts and numeric targets intact.

| Preset | Sample |
| --- | --- |
| `mono` | 𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿𝟶 |
| `sans` | 𝟣𝟤𝟥𝟦𝟧𝟨𝟩𝟪𝟫𝟢 |
| `sans-heavy` | 𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵𝟬 |
| `serif` | 𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗𝟎 |
| `wide` | １２３４５６７８９０ |
| `roman` | 󱂈 󱂉 󱂊 󱂋 󱂌 󱂍 󱂎 󱂏 󱂐 󱂑 |
| `tally` | 󱪼 󱪽 󱪾 󱪿 󱫀 |

Roman uses a single glyph for 1 through 10, tally for 1 through 5. Both use ordinary decimal digits for zero and larger values. The other styles replace individual digits. Font coverage varies, especially for mathematical and fullwidth digits.

The same picker also offers `decimal`, `superscript`, `subscript`, `md-numeric`, `md-numeric-box`, `md-numeric-box-outline`, `md-numeric-box-multiple`, `md-numeric-box-multiple-outline`, `md-numeric-circle` and `md-numeric-circle-outline`.

```sh
dots config set tmux.tabs.digits sans --profile termux
dots config set tmux.session.digits wide
dots config set tmux.windows.digits roman
dots config set tmux.indicators.subagents.digits tally
dots config set tmux.indicators.subagents.format 'sa:*'
dots config set tmux.indicators.subagents.format none
dots config set colors.tmux.indicators.subagents.fg cyan
dots config unset colors.tmux.indicators.subagents.fg
```

### Show weekly quota in the harness icon

Select `slice` to show how much weekly quota the active account has left. The circle's fill shows quota and its color still shows activity. For example, a magenta `󰪡` in Plan mode means about half remains. The Config picker and icon listings use a labeled 50% example. `get` and JSON return the saved word `slice`.

| Remaining | 0% | 12.5% | 25% | 37.5% | 50% | 62.5% | 75% | 87.5% | 100% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Icon | 󰝦 | 󰪞 | 󰪟 | 󰪠 | 󰪡 | 󰪢 | 󰪣 | 󰪤 | 󰪥 |

Dots rounds to the nearest eighth, with ties going up. Only exactly 0% shows the empty circle and only 100% shows the full circle. A missing or expired reading shows `` for Codex or `` for Claude Code. Pi shows `Pi` because it has no supported quota provider.

The Termux profile overrides the shared icons. Target it explicitly to change the icon on this device.

```sh
dots config set icons.tmux.harness.codex slice --profile termux
dots config set tmux.indicators.open.icon_mode harness --profile termux
dots config set icons.tmux.harness.claude slice --profile termux
dots config explain icons.tmux.harness.codex
```

A displayed slice can [refresh usage through aistat](tmux.md#harness-usage-slices) even with the numeric percentage widget turned off. Choose a static icon to stop that harness's slice requests. Use `dots config unset icons.tmux.harness.codex --profile termux` to inherit the shared preference.

## Termux drawer titles

Use `dots config browse --query termux.title` to edit the [drawer title](termux.md#session-titles). Settings inherit through the normal profile layers and take effect without theme publication. The drawer uses plain text and Android controls its color, typeface and placement.

| Key below `termux.title` | Shipped value | Effect |
| --- | --- | --- |
| `enabled` | `true` | Automatic updates. Explicit commands remain available. |
| `preset` | `activity` | Project, foreground program and agent state. Alternatives are `project`, `application` and `workspace` (tmux session and window). |
| `project`, `application`, `state` | `true` | Include these parts when the preset supports them. |
| `thread_title` | `true` | Show a verified Codex thread name, including on background tabs. |
| `file` | `true` | Show Neovim paths on all tabs. A Ctrl+G editor shows the basename only. |
| `separator` | ` · ` | Up to 12 printable characters between fields. |
| `embedded_separator` | ` \| ` | Up to 12 printable characters before the Ctrl+G editor. |
| `max_chars` | `96` | 12–128 characters excluding Android numbering. Shorten the thread first, then the project. Keep the filename when possible. |
| `spinner.enabled` | `true` | Show the activity frame before the application during Working or Thinking. |
| `spinner.preset` | `braille` | Shared Dots spinner preset, independent of the tmux spinner. |
| `spinner.mode` | `adaptive` | Animate only with one verified live tab. `static` holds a frame. `always` also animates background tabs and can trigger repeated Termux toasts. |
| `spinner.interval_ms` | `400` | 200–4000 ms between animation frames. |

`icons.termux.title.{codex,claude,pi,nvim,yazi}` sets the corresponding application label. The drawer defaults to `codex` and `nvim`. The presets include `R`, `Codex` and `Neovim`. An empty label hides that application name. Thread and file fields belong to the activity layout. Termux may repeat them in a background tab toast.

## Codex warning toast

`codex.alerts.{regular,finished,plan_ready}.toast` exposes six fields per alert type in `config/tmux/codex-alerts.toml`. Regular uses `[termux]`, finished uses `[termux.finished]`, and the implementation prompt uses `[termux.plan_ready]`.

Compact alerts say `Codex needs input`, `Codex needs approval`, `Codex finished` or `Codex plan ready`. Choose `detailed` to include the location and an available message excerpt. The separate `short` setting only controls duration.

The table shows regular reset values. Finished has the same defaults except for `fg=bright_green`. **Plan ready inherits each finished toast and vibration setting unless overridden**, with one exception. Its foreground resets to `yellow`. Use `dots config explain` to see the source of an inherited field.

The saved checkout uses `bright_red` for questions and approvals, `bright_green` for ordinary completions and `yellow` for the implementation prompt. All three use short middle toasts on opaque `dark_background` and one forced 500 ms pulse.

| Config key | Native `[termux]` field | Default / allowed values |
| --- | --- | --- |
| `codex.alerts.regular.toast.fg` | `toast_foreground` | `warning`; palette role, `palette.NAME`, global `colors.ROLE.fg/bg` reference or `#RRGGBB` |
| `codex.alerts.regular.toast.bg` | `toast_background` | `dark_background`; same color syntax |
| `codex.alerts.regular.toast.bg_opacity` | `toast_background_opacity` | `100`; integer 0–100 percent, transparent to opaque |
| `codex.alerts.regular.toast.position` | `toast_gravity` | `middle`; `top`, `middle`, `bottom` |
| `codex.alerts.regular.toast.short` | `toast_short` | `false`; `true` adds `-s` for a shorter visible duration |
| `codex.alerts.regular.toast.format` | `toast_format` | `compact` or `detailed`, defaults to `compact` |

```sh
dots config get codex.alerts.finished.toast
dots config get codex.alerts.plan_ready.toast.fg
dots config explain codex.alerts.plan_ready.toast.position
dots config set codex.alerts.regular.toast.fg warning
dots config set codex.alerts.regular.toast.bg dark_background
dots config set codex.alerts.regular.toast.bg_opacity 50
dots config set codex.alerts.regular.toast.position top
dots config set codex.alerts.regular.toast.short true
dots config set codex.alerts.finished.toast.format compact
```

Tab offers colors, positions, booleans and example opacity percentages. The Config popup uses the same editors and guarded review/save flow. List shows the source of each value and previews the foreground and background colors. Opacity applies after resolving the background color. For example, 50% on `#123456` sends `-b "#80123456"` with the Android alpha byte first. The opaque default keeps the six-digit argument. Terminal samples show RGB and a numeric opacity.

Edits preserve TOML comments and unrelated settings. Use the reported `dots files undo` command to undo a save. Unset removes the declaration and restores its default or inherited value. These checkout settings have no profile overlay. Inactive profiles and `--defaults` are unavailable for this group.

An updated worker rereads settings every five seconds. Config saves leave workers running and send no test alerts. Toast delivery requires Termux. The `short` setting changes only the toast duration. Unresolved colors fall back to a black background with green finished text or yellow regular and Plan-ready text. See [Codex notifications](themes.md#codex-attention-notifications).

## Codex vibration

`codex.alerts.{regular,finished,plan_ready}.vibrate` uses the same native configuration, scope rules, Config popup, completion and retained undo as the toast controls. Unset a Plan-ready field to follow its finished counterpart again.

| Config key | Native `[termux]` field | Default / allowed values |
| --- | --- | --- |
| `codex.alerts.regular.vibrate.duration` | `vibration_ms` | `300`; integer 1–10000 milliseconds, passed with `-d` |
| `codex.alerts.regular.vibrate.force` | `force_vibration` | `true`; adds `-f` to allow vibration in silent mode |
| `codex.alerts.regular.vibrate.count` | `vibration_count` | `1`; integer 0–10, with zero disabling vibration only |

```sh
dots config set codex.alerts.regular.vibrate.duration 300
dots config set codex.alerts.regular.vibrate.force true
dots config set codex.alerts.regular.vibrate.count 3
dots config explain codex.alerts.plan_ready.vibrate.duration
```

`termux-vibrate` has no count option. Dots sends the configured number of requests
sequentially, waiting the pulse duration plus 150 ms after each successful request
before the next. API latency may lengthen the interval. Failure or timeout stops
the sequence without retries. Each event starts at most one sequence, using the
settings captured at delivery. Repeats use a finite helper so toast delivery and
worker polling remain independent; an already started sequence can finish after
the event is acknowledged. Count and reset handling need an updated worker.

[`dots debug alert`](debug.md#test-codex-alerts) sends a real test toast and vibration on Termux. It defaults to regular settings. Select `--type finished` or `--type plan-ready` to test the corresponding completion settings. It waits for the API requests and reports their results without creating a Codex event or restarting the worker.

## Todo editing

Set `todo.use_editor` to `true` to open interactive field edits and new notes in
the command named by `EDITOR`. The default is `false`. Choose it in
`dots config browse --query todo.use_editor` or run
`dots config set todo.use_editor true`. Profile settings take precedence over
parent and shared defaults. The next invocation picks up the setting without
a theme refresh or service restart. The [Todo editor options](todo.md#edit-in-your-editor)
override it for one invocation. The command itself stays in the environment.

## Todo synchronization

Use `dots config browse --query todo` or `dots config get todo.sync.interval_seconds`. These controls follow profile, parent and shared-default precedence. The worker rereads its settings on a sync cycle. Browser settings apply on the next view. Enabling the [service](todo.md#enable-background-sync) is a separate action.

| Key | Default | Use |
| --- | --- | --- |
| `todo.sync.interval_seconds` | 30 | Poll interval in whole seconds, 5 through 3600 |
| `todo.sync.history` | true | Include archived threads and earlier proposals. Turning this off preserves cached history and tracks current threads with recent plans. |
| `todo.show_archived` | false | Show archived tasks by default |
| `todo.show_agents` | true | Include child agent threads |
| `todo.show_steps` | true | Display recorded checklist steps |

The [Todo goal picker](todo.md#popup-and-agent-handoff) uses `icons.status.todo_incomplete` (`󰄱`) and `icons.status.todo_complete` (`󰄵`). Set either to an empty string to hide that glyph. Style each independently with `colors.icons.status.todo_incomplete` and `colors.icons.status.todo_complete`, for example `colors.icons.status.todo_complete.fg`. The same profile inheritance applies. The window icon `icons.status.todo` and [agent row settings](#tmux-agent-rows) are independent.

Visibility controls affect human views. JSON clients receive the full selected data and can include archived rows with `--archived`. Sync settings stay local during appearance transfer.

## Launcher menu appearance

These commands open the interactive launcher with bold labels and dim icons.

```sh
dots config set colors.menu.label.bold true
dots config set colors.menu.icon.dim true
dots menu
```

Reopen the launcher to see the saved styles in the root menu and family submenus. Moving the cursor keeps each icon and label styled independently. The pointer and selection background show which row has focus, and matching letters still highlight as you type. Set either value to `false` to turn that attribute off.

## Keys and Weather menu appearance

Keys category/mode selectors and Weather main/Location/Units selectors reuse `colors.menu.icon`, `.label` and `.description`, plus existing `formatting.menu` controls. Defaults are accent icons, blue labels and muted descriptions/counts. Individual icon roles can override the shared icon style; a per-entry style is applied last. Foreground, background and supported text attributes inherit fieldwise. Empty icons hide the glyph without leaving its separator; `false` attributes remain explicit overrides.

```sh
dots config set colors.menu.label.fg blue
dots config set icons.weather.daily '󰖙'
dots config set 'colors.menu.entries["keys:categories:tmux"].icon.fg' orange
dots config set 'colors.menu.entries["wttr:main:daily"].label.bold' true
dots config unset 'colors.menu.entries["wttr:main:daily"].label.bold'
```

Keys uses `APP.icon` for application categories, including `all.icon` for All. See [application identities](#application-identities) and [Keys styling identities](keys.md#browsing-and-notation).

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
| CLI and menu alignment | `formatting.cli.label_width`, `formatting.menu.label_gap` | [Row layout](profiles.md#shared-row-alignment) |
| Popup frame and dimensions | `formatting.menu.popup.border`, `formatting.menu.popup.height` | [Popup appearance](profiles.md#dots-popup-appearance) |
| Font output and previews | `fonts.list_details`, `formatting.fonts.preview.position`, `colors.fonts.version.fg` | [Font output preferences](fonts.md#output-preferences) |
| Root help logo | `cli.logo_gradient` (`classic` or `installer`) | [Application controls](profiles.md#application-and-formatting-controls) |
| Neovim editor and highlights | `nvim`, `formatting.nvim.lualine.sections` | [Neovim integration](neovim.md) |
| Yazi header and tab names | `yazi.tab_bar` | [Yazi tab bar](#yazi-tab-bar) |
| Weather | `wttr` | [Native weather configuration](profiles.md#native-weather-configuration) and [unit icon presets](wttr.md#temperature-unit-icons) |
| Files and source mappings | `files` in the selected profile | [Managed files](files.md) |

This is a starting map, not a second settings catalog. Completion, Config details and `config explain` read the implemented declarations. The [profile reference](profiles.md#application-and-formatting-controls) documents supported controls and platform limits.

### Yazi tab bar

The managed Yazi setup reads `yazi.tab_bar` once per launch. The standalone
`dots.yazi` plugin must support configurable tab bars. Package revision
`637f869` predates this feature. Use `dots config browse --query yazi.tab_bar`
to edit the four settings, or `dots config get yazi.tab_bar --json` to see
the values inherited by the current profile.

| Setting under `yazi.tab_bar` | Default | Effect |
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

For example, `dots config set yazi.tab_bar.labels number --profile termux`
selects numbers on Termux. `dots config unset yazi.tab_bar.labels --profile termux`
restores the inherited choice. A save takes effect on the next Yazi launch
without theme publication. While Yazi is open, tab creation, closure, renaming
and navigation update the bar immediately.

## Recovery and troubleshooting

If a value appears unchanged, check its effective scope and source with `explain`, then its activation rule. Inspect the active layers with `dots profile` and `dots profile layers`. Use `dots config check` for validation and `dots config path` to locate storage. Do not replace a profile file to change a single key.

Config mutations use the existing guarded transaction workflow. Preserve the reported transaction ID and use `dots files history` / `dots files undo ID` for supported recovery; undo refuses destructive restoration after drift. File mappings, native app files and published themes retain their respective ownership rules.

Package output roles and their consumers are listed in [package output colors](packages.md#output-colors). They inherit profile colors and apply on the next invocation. Native `pkgs` behavior controls remain in pkgs JSON, including the default-enabled `upgrade.gem_system` self-update.

`dots config set pkgs.termux_frontend pkg` keeps the original Termux frontend. Choose `akg` to require the executable for supported actions or `auto` to prefer it when installed. `dots config unset pkgs.termux_frontend` restores `auto`. Config and its Apps browser edit the same native pkgs JSON for the next invocation. See [Termux sources and scope](packages.md#termux-package-frontend).

## Application identities

Use `APP.icon` for the shared glyph that represents an application. For example, the Keys menu shows `codex.icon` in the Codex category. Tmux can choose a different Codex glyph for its badge and quota display.

`all.colors` styles the glyph for the **All** row in the Keys menu. Use `fg` to set its foreground, or inspect the whole color group to see its background and text attributes as well.

```sh
dots config get all.colors
dots config set all.colors.fg cyan
dots config get codex.icon
dots config set codex.colors.fg cyan
dots config set cli.colors.icons.codex.bold true
dots config set tmux.icons.codex 'C' --profile termux
dots config unset tmux.icons.codex --profile termux
```

The shared glyph and color fields inherit through the normal profile layers. Within each layer a consumer override wins for its own field. An empty glyph hides the icon, and an explicit `false` disables that attribute. A shared glyph foreground or background can be used as a color reference, for example `codex.colors.fg`.

FZF already uses `fzf.colors.fg` and `fzf.colors.bg` to style its own interface. All eight fields for its Dots glyph therefore live under `fzf.colors.icon`, including `fzf.colors.icon.fg` and `fzf.colors.icon.bold`. For Neovim, `nvim.icon` sets the Dots glyph. The separate `nvim.icons` map controls glyphs inside Neovim.

Key migration recognizes the former spellings. Update scripts to the short names when converting a checkout. The singular `icon.nvim` and `nvim.icon` both select the Dots glyph. The plural `icons.nvim` and `nvim.icons` both select the editor's native icon catalog.

## Canonical keys and completion

Feature styles use `colors.todo`, `colors.fonts`, `colors.wiki`,
`colors.pkgs` and `colors.menu` for both reports and popups. Popup geometry uses
`formatting.menu.popup`, popup colors use `colors.menu.popup`, and
Font preview placement uses `formatting.fonts.preview`. Native FZF slots,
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
Commands, completion, and saved preferences use short keys. The migration reader accepts retired namespaces. No shell startup scan, glyph download or publication occurs.

```sh
dots config set colors.todo.field.alias.value.fg colors.daylight.day.fg
dots config set colors.tmux.clock.icon.fg palette.rosewater
dots config set tmux.clock.icon_mode daylight
dots config set tmux.session.multiple true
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


Backup defaults are `bak.store="~/.bakstore"`, `bak.location="store"`, and `bak.mode="move"`. Alternatives are adjacent location and copy mode. Profile inheritance and explicit flags apply; changes take effect next invocation. There is no saved backup opt-out. Reports use existing CLI presentation controls; link rows use resource styles and `icons.operations.link`.

## Preference files and appearance import

| Data | Shared defaults | Profile overrides |
| --- | --- | --- |
| Shared colors, icons, shell settings, and per-application preferences | `default/config.json` | `profiles/NAME/config.json` |
| Identity, inheritance, environment, paths and managed mappings | — | `profiles/NAME/profile.json` |

The checkout ships shared defaults and sparse schema-3 overrides for Linux, Termux and Windows. WSL inherits Linux. A profile file appears on its first preference override. Removing its last override restores inheritance. When older declarations still exist beside a unified file, an empty schema-3 marker keeps those superseded declarations inactive.

In JSON, shared roles live under `colors` and `icons`. Application objects can contain `settings`, `formatting`, `colors` and `icons`. The singular `NAME.icon` holds the application’s own glyph. The renderer’s plural `icons` map can hold glyph overrides for the applications it displays. See [application identities](#application-identities). For example, `fzf.settings.preview_window` stores the value also reached through `settings.fzf.preview_window`. Application views of `env` and `files` read their profile declarations. Weather, package and Codex native controls continue to use their application files. Use `dots config path KEY --profile NAME` to find a field’s edit destination and `dots config explain KEY` for its effective value and source.

Preview `dots config migrate --keys --all-profiles` for older JSON, inline manifest preferences, and split color/icon TOML. A migrated split layer has `"layout": "split"` in its schema-3 JSON and keeps its TOML files. The ordinary unified schema-3 layout stores all preferences for that layer in JSON.

```sh
dots config set cli.logo_gradient installer
dots config set colors.ui.heading.fg cyan --profile windows
dots config unset colors.ui.heading.fg --profile windows
dots config import termux --profile windows --dry-run
dots config import termux --profile windows --apply --yes
dots config import termux --apply --yes  # target shared defaults
dots config migrate --layout unified --all-profiles --json
dots config migrate --layout unified --all-profiles --apply --yes
```

Import reads explicit portable appearance declarations from either layout. Source profile customizations include inherited profile declarations. Use `SOURCE=defaults` to explicitly copy shared appearance. Imported fields win, and unrelated target fields survive. The destination keeps its current layout. Colors, icons, formatting and portable display controls such as CLI logo, Fonts/Wiki display and tmux status appearance are eligible. Shell settings, structural file mappings, environment, package policies, backup locations and native application files stay with their owners. A preview runs by default. The interactive Config import offers Cancel and Save. Noninteractive saves require `--apply --yes`.

`dots config migrate --layout unified` collects the selected profile’s explicit preferences in a schema-3 `config.json`. Use `--profile NAME` to select another profile, `--defaults` for shared preferences alone, or `--all-profiles` for the shared defaults and every declared profile. A profile may keep its legacy layout while its parent uses the unified layout. The bare `--layout` spelling retains the older separation workflow for legacy profiles.

Review the paths in the preview. Differing declarations at the same address within a layer require resolution. A blocked JSON review lists the affected directories and reasons. Sidecar TOML beside an already unified file must agree with its active declarations before it can be removed. Migrations transfer explicit values including false, empty glyphs and nullable controls. Structural fields remain in `profile.json`.

Apply uses one retained Files transaction. Its guards reject edits since the preview was built. A second unchanged migration writes nothing. `dots files undo TRANSACTION` restores original JSON, comments and TOML bytes, with the usual drift checks. Imports and migrations take effect on subsequent reads. Use `dots config refresh` separately when published visuals need updating.

The [tmux clock controls](tmux.md#retained-widget-readings) include automatic location acquisition, its refresh interval and sun-time retention. They use the same Config editor, completion, precedence and published preference refresh as the other `tmux.clock` settings.

## Completion appearance controls

`completion.enabled` and `colors.completion.*` configure the Zsh
completion display through the same CLI/browser and shared/profile preferences.
Foreground, background and text attributes are supported for candidate, command,
option, value, branch, tag, remote, description, heading and separator roles.
Completion-only saves activate at the next Zsh prompt without theme publication;
other shells expose the same configuration data without a new display consumer.
See [completion appearance](shell-environment.md#completion-appearance) for
examples, defaults, color policy and the initial code-loading requirement.
