# Platform profiles and shell startup

Dots keeps universal configuration in the root `config`, `bin`, `scripts`,
`shells`, `lib`, and documentation trees. Platform-specific resources live in
`profiles/termux`, `profiles/windows`, `profiles/linux`, and `profiles/wsl`.
A profile may contain `config`, `bin`, `scripts`, `lib`, `shells`, `docs`, `fonts`, and
`skills`; only populated directories are needed.

## Inspect the current context

```sh
dots profile
dots profile list
dots profile --json
dots env
dots env BAT_CONFIG_PATH
dots env --json
```

`profile` explains the detected execution platform, distro, architecture,
runtime, and active inheritance layers. `dots profile list` lists definitions in this
checkout. Both are read-only. Inspection does not install applications, switch
platforms, execute profile hooks, or initialize optional sources.

The canonical platforms are `termux`, `linux`, `wsl`, and `windows`. Native
Windows takes precedence over inherited Unix environment markers. Termux uses
its prefix evidence; WSL uses Linux kernel/environment evidence. Distro IDs and
families come from literal `os-release` fields. MSYS/Cygwin are reported as
Windows runtimes; this does not establish full Git Bash/Cygwin support or
translate Windows and WSL paths. MSYS/Cygwin setup is refused; use native
Windows Python for Windows installation.

## Named overrides

Keep the detected platform and its files, then add settings for a particular
machine or task. For example, to turn off Dots shortcuts on a work PC, run

```powershell
dots profile create windows@work --description "Work PC" --dry-run
dots profile create windows@work --description "Work PC" --yes
dots config set DOTS_INIT_ALIASES 0 --profile windows@work
dots profile check windows@work
dots profile activate windows@work --dry-run
dots profile activate windows@work --yes
dots profile show
```

The next Dots process reads the selection. Open a new shell for the updated
environment and startup options. `DOTS_PROFILE` remains `windows` and
`DOTS_PROFILE_OVERRIDE` reports `windows@work`. The profile directory stays
`profiles/windows`. PowerShell's built-in `$PROFILE`, Dots path maps, command
directories, packages and shell hooks stay with the detected layers.
Selection alone leaves installed files, the active theme and running programs
alone. Run the usual installation preview before applying changed file mappings.

```powershell
dots profile edit windows@work
dots profile edit windows@work --description "Office" --yes
dots config browse --profile windows@work
dots files edit --pick --profile windows@work
dots config unset DOTS_INIT_ALIASES --profile windows@work
dots profile deactivate --yes
```

The guided editor offers description, settings, environment and file mappings.
Open `dots menu` and choose `profile` for these workflows. Omit `--yes` for interactive review.
For scripts, use `--json` with `--dry-run` or `--yes`. Successful changes
return a transaction ID for `dots files undo ID`. Deactivation clears only
the selection and also works if a checkout update removed its definition.

Use a lowercase platform and a name beginning with a lowercase letter, followed
by up to 47 lowercase letters, digits, underscores or hyphens. Windows device
names are reserved everywhere. `linux@work` follows the detected Linux distro.
`wsl@work` follows the Linux and WSL layers. You can edit an inactive profile
but can activate only the detected platform. The selector is local to this
checkout and native state directory. Share definitions by versioning
`profiles/<platform>/.overrides/<name>/profile.json` and `config.json`.
Keep credentials out of both files.

## Definitions and inheritance

Each populated profile has a literal `profile.json`:

```json
{
  "schema": 1,
  "id": "linux/ubuntu",
  "description": "Ubuntu-specific overrides",
  "extends": ["linux/debian"],
  "environment": {"EXAMPLE_CONFIG": "${PROFILE}/config/example"},
  "path": ["bin", "scripts"],
  "replaces_commands": []
}
```

This example requires an existing `linux/debian` definition. Distro definitions
live at `profiles/linux/distros/ubuntu/profile.json`, using IDs such as
`linux/ubuntu`. No placeholder distro directories are shipped.

Linux resolves universal defaults, its platform layer, then an exact distro
layer or the first available `ID_LIKE` family layer. Explicit `extends` parents
load before their child. WSL applies the Linux layers first, then WSL and its
matching distro/family layer. Termux and native Windows use their own layers.
Invalid identities, missing parents, cycles and paths escaping a profile fail
validation. Unknown distros retain their detected identity and use available
base definitions.

The current leaf profile also owns the default `packages.json` used by the
package export/update menu and `pkgs export --update`. This file contains package
data, separate from the profile definition. `dots git publish --update-packages`
can refresh and include it explicitly; see [package workflows](packages.md).

The tracked local rc for each shell lives at `profiles/<id>/shells/<shell>/local.<ext>`. Full startup reads existing `shells/init.<ext>` before shared preferences and `shells/local.<ext>` after tracked preferences. Each phase applies parent layers first. Bash and Zsh track exports from these trusted hooks. Set shell-specific preferences in the file for your shell. [Native extensions and examples](shell-init.md#installed-startup-and-first-use)

Environment declarations contain literal strings with `${NAME}` references;
`${PROFILE}` means the active profile directory. Generated profile paths are resolved before application templates. They do not execute shell
code. Explicit nonempty environment values win over defaults. Checkout identity
paths remain owned by the selected checkout. Bash/Zsh track assignments so a
reload can update a previous default without overwriting a later user override.

The `LESS=--mouse` application default merges mouse support with inherited pager options, such as batpipe's `-R`, instead of replacing them or being suppressed by them. Existing mouse options are preserved. A different profile default for `LESS` retains the ordinary precedence rule; see [less mouse support](shell-environment.md#global-less-mouse-support).

A profile's `profile.json` stores `files` alongside `environment` and profile identity.
Shell settings, application behavior, formatting, colors and icons share an optional schema-3 `config.json` beside the manifest. Older keys convert through the [key and layout migration](configuration.md#preference-files-and-appearance-import).
The `files` array lists source and target mappings and supports explicit resource `replaces` declarations. Each source starts with `${DOTS}`, `${PROFILE}`, or `${THEME}`. Replacing a whole application directory must
use an explicit directory mapping; there is no automatic file-format or tree
merge. Installation, backups and undo stay in the managed-files workflow.
Windows destinations remain native app mappings, separately from WSL state.
When an app reads an explicit environment path, declare the matching profile
environment override alongside its catalog mapping.

## Generated profile paths

The backend generates `$PROFILE` for the active profile, plus `$PROFILEBIN`,
`$PROFILECONFIG`/`$PROFILECONFIGS`, `$PROFILESCRIPTS`, `$PROFILELIB`,
`$PROFILEFONTS`, `$PROFILESHELLS`, `$PROFILEDOCS` and `$PROFILESKILLS`.
These standard values exist even when their directories do not. Other visible
immediate directories add names; nested and hidden directories do not. Generation
creates no directories and adds no inactive profile paths to PATH. Shared
`SHELLS` and application `DOCS` keep their existing meanings.

The shared backend also exports `DOTFONTS` as `<checkout>/fonts` in every shell adapter. It is a generated path, not an application environment override; profiles cannot redefine it. `PROFILEFONTS`, canonical profile names and alias `*FONTS` values point at their respective profile directories. These values create no directories. The [fonts directory workflow](fonts.md#store-versions-in-a-dots-directory) resolves these names directly from the backend, so a literal `--directory DOTFONTS` also works before shell reload.

Every declared profile also has a canonical namespace, including inactive and
distro profiles: `DOTSWSL`, `DOTSWSLBIN`, `DOTSWINDOWSCONFIGS`, or
`DOTSLINUX_UBUNTUBIN`. Non-alphanumeric characters become underscores. Directory
keys use lowercase, scalar suffixes uppercase. Name collisions fail validation.

An optional non-inherited `alias` adds another prefix and map. Termux ships with
`DROIDOTS`, Windows with `WINDOTS`. The canonical namespace remains available.

```sh
dots config get profile.alias --profile windows
dots config set profile.alias WINDOTS --profile windows
dots config unset profile.alias --profile windows
dots env PROFILEBIN
dots profile env windows
```

Edit the same option under Profile in the config popup. Unset removes only the
alias. Alias values must be shell identifiers; names that collide with generated
paths, reserved shell variables or maps are rejected before saving.

| Shell | Active bin | Named profile | Alias |
| --- | --- | --- | --- |
| Bash/Zsh | `${profile[bin]}` | `${wsl[bin]}` | `${windots[configs]}` |
| PowerShell | `$DotsProfile.bin` | `$wsl.bin` | `$windots.configs` |
| Xonsh | `profile['bin']` | `wsl['bin']` | `windots['configs']` |
| Nushell | `$env.profile_map.bin` | `$env.wsl_map.bin` | `$env.windots_map.configs` |
| Fish | `$profile_bin` | `$wsl_bin` | `$windots_configs` |

PowerShell's built-in `$PROFILE` is preserved; use `$env:PROFILE` for the generated
scalar. Maps are native shell values, not portable exported arrays. Generated
scalars are authoritative checkout paths; `environment` is for application
variables such as `EDITOR` or `APP_CONFIG`, not Dots path declarations.

Profile `.env` files are removed. Compatibility exports `DROIDBIN`, `DROIDCONFIGS`,
`DROIDSHELLS`, `DROIDZSH`, `DOTERMUX`, `WINDOTFILES`, `WINDOWCONFIG`, `RAINMETER`
and the `droid`/`windot` maps are generated centrally. Personal Zsh navigation
aliases and `zsh[local]` remain in profile hooks. Reload removes obsolete generated
names and rebuilds maps. Startup caches include every profile manifest and shallow
directory inventory; warm Bash/Zsh/Fish startup uses metadata guards without
Python or directory scans. Failed generation leaves the prior profile environment.

## Profile configuration

`dots config` reads effective preferences in the selected checkout.
Use `--profile ID` to edit a specific platform, distro or named definition
without activating it. Unscoped preference writes retain the shared defaults
behavior. Runtime state, generated themes and installation receipts retain
their existing platform state directories.

For implementation work, use [dots-config](../.codex/skills/dots-config/SKILL.md) and the [configuration integration review](../agents/guides/commands.md#configuration-integration-review). Track defaults, precedence and supported consumers in the existing schema/catalog and canonical references; command changes record an add/update/no-change decision without creating a second configuration registry.

```sh
dots config
dots config path
dots config set DOTS_INIT_THEME 0
dots config get DOTS_INIT_THEME
dots config set settings.files.backup true
dots config set environment.EDITOR nvim
dots config unset environment.EDITOR
dots config check
dots config list --profile windows --json
```

Bare `dots config` browses in a terminal and lists when redirected. Use explicit `list` for a noninteractive report. `get KEY` prints an undecorated scalar, or a styled report for a structured value; `--json` selects structured output. `list` and `get` merge configured values from the active inheritance layers; the Neovim appearance catalog also supplies known native defaults. Use `dots env` for effective settings and their origins. `path [NAME]` prints the destination inside the selected profile; `path themes` retains the user theme directory. Every route accepts `--json` and `--profile`.

`set KEY VALUE` and `unset KEY` save immediately through a retained file transaction. Both accept `--dry-run`; `set --json-value` parses the value as JSON. Bare `DOTS_*` names select `settings`; explicit names use `settings.NAME`, `environment.NAME`, `files`, or `profile.alias`. Shell settings use their existing string values (`0`/`1`, for example); `settings.files.backup` is a JSON boolean. Environment strings remain literal templates. Sensitive declarations must reference an environment variable, and their values are redacted in inspection. An explicit `--profile NAME` unset removes that profile's override and reveals inherited values; unqualified writes target shared preferences. Saving does not reload shells, install files, publish themes, or run hooks.

### Configuration popup

Run `dots config` in a terminal, `dots config browse --query icons`, or choose Config
in `dots menu`. `--profile ID` opens another profile without activating it.
Unqualified preference edits target shared defaults; `--profile NAME` selects profile overrides and `--defaults` explicitly selects shared defaults. In tmux, FZF owns the
popup on the initiating client. Elsewhere it uses the current terminal, including
native Windows. An unavailable FZF or preview shell produces a report instead.
`--client CLIENT` is for a launcher with explicit originating tmux context.

Use Set to edit `config.list_view`, which selects the terminal report layout. The popup’s List action opens its searchable key picker. If the picker is unavailable, the fallback report uses the selected layout. See [List layouts](configuration.md#choose-the-list-layout).

The first screen offers List, Get, Set, Import appearance and Refresh active visuals. List shows all smart endpoints; Get
and Set first choose a category and show all endpoints within it. An icon is a
leaf; a color style groups its fg/bg/attribute fields until Enter opens it.
Other settings remain individual editable values. Escape returns from fields
to the endpoint list. Alt-F opens category/subcategory filters and key A–Z,
Z–A or local-first sorting. Alt-A toggles full leaf fields; `--query TEXT`
starts in that searchable leaf view. Search and focus are retained per
frame, action, scope and category. Alt-G changes category, Alt-S changes scope,
Alt-N adds an environment declaration in Set, and F1 shows help. Ctrl-C exits 130.

Color choices include semantic roles, global color references and native palette
names. Native entries are saved as `palette.NAME`, including collisions such as
`palette.blue` beside semantic `blue`. The preview shows their resolved color.
Missing native names fall back to the inherited semantic color, while the saved
name remains intact for a future theme. Without a published palette, semantic
roles, configured global references and literal colors remain available.

Icons offer the cached Fonts glyph search or literal input, including an empty
string to hide the icon. Selecting a glyph returns it to the pending edit; it
neither copies to the clipboard nor sends a command to a pane. A missing glyph
catalog leaves literal input available. Booleans/enums use typed choices. Text
input uses optional Gum, with a readline fallback and `/cancel`.

The preview distinguishes the saved value and its source from process overrides.
Built-in setting defaults appear in the browser (`files.backup` defaults to false); explicit `list`/`get` retain their
configured-values-only contract. Environment references stay literal, and sensitive
values stay redacted. Enter a variable reference when replacing a sensitive value.

Each change reviews the old value, new value and write destination. Cancel is the
default; Save applies that exact guarded plan, reports its undo command, and returns
to the same row. Reset removes only the selected profile override and previews the
inherited result. Shared defaults remain set-only. A file changed during review
requires a fresh review. Visual saves refresh affected active consumers while preserving the selected theme; saving does not activate a different profile.

The review reserves space for Cancel and Save together after applying the configured popup height. The preview uses the remaining space and supports Alt-J/K scrolling and Alt-P toggling. Very short popups compact their header and start with the preview hidden; Alt-P opens it without changing the saved popup size.

File rows show source, destination template, strategy and ownership. The active
profile in Set can open the mapping editor, Rename ID or file browser; those workflows keep
their own review and approval. Other profiles expose mapping details only.
`dots config browse --json` returns the same configuration document as `list --json`.
Bare `dots config get` and `dots config set` enter their category chooser in a
usable terminal. `dots config set KEY` jumps directly to that option's picker or
text editor and returns after reviewed Save or cancellation. For example:

```sh
dots config set colors.todo.field.acceptance.value.fg
dots config set icons.git.branch
dots config set formatting.menu.popup.border
```

The direct editor preserves `--profile`, `--defaults` and `--no-refresh`. It skips
the category, option and action menus; it keeps the existing default-Cancel review,
guarded write and undo command. Escape cancels successfully and Ctrl-C returns 130.
Missing FZF/popup support reports that an explicit value is required. Fully specified
CLI calls retain their existing behavior. Noninteractive, JSON, dry-run and
JSON-value calls still require explicit values and never launch a popup.

### Manifest fields

A profile can declare repository and generated sources together.

```json
{
  "schema": 1,
  "id": "linux",
  "files": [
    {"id": "example", "source": "${PROFILE}/config/example", "target": "${CONFIG}/example",
     "strategy": "directory-link", "app": "example", "category": "config"},
    {"id": "yazi", "source": "${THEME}/yazi", "target": "${CONFIG}/yazi/flavors/dots.yazi",
     "strategy": "directory-link", "app": "yazi", "category": "theme"}
  ]
}
```

Rows take effect directly. A child inherits individual qualified IDs and may override or disable them. Inherited `${PROFILE}` paths stay anchored to the declaring layer. Grouped legacy manifests keep their original whole-owner replacement behavior. File editors save to the active leaf by default. Explicit `files edit --platform windows` edits the Windows base profile. See [file ownership and formats](files.md#ownership-and-formats).

Format-specific configuration lives beside `profile.json`: `file-colors.toml`, `git.conf`, `theme-plugins.json`, `hooks/`, `file-colors/`, `themed/`, `backgrounds/`, and `projects.json`. Readers choose the most specific existing profile input, then fall back to the legacy Dots config directory. File-style and plugin-selection edits write the current profile. These inherited files are selected as a whole; parent and child documents are not recursively merged. The visual preference files `icons.toml` and `colors.toml` use per-key inheritance as described below. The files retain their existing format-specific validation. `themes/` continues under the platform user configuration directory.

The Linux profile supplies a Pywal plugin default when neither the profile chain nor the legacy user config supplies `theme-plugins.json`. An explicit selection, including an empty one, takes precedence. Other bundled base profiles include Pywal in their existing selections. [Plugin selection](theme-plugins.md#selection-and-discovery)

### Migrate existing configuration

```sh
dots config migrate
dots config migrate --apply --yes
```

Migration is a read-only preview by default. It moves configuration from `${XDG_CONFIG_HOME:-~/.config}/dots` on POSIX, or `%APPDATA%/dots` on native Windows unless XDG is explicit, to the selected profile. It incorporates `config.env` into `settings` and `files.json`'s backup preference into `settings.files.backup`. All other configuration files/directories keep their names. `themes`, runtime `state`, `cache`, `logs`, `transactions`, and `backups` stay in place. No theme publication or plugin execution occurs.

Conflicting destinations/settings, links, special files and suspected credentials are refused before mutation. Matching destination content is retained. Apply uses the captured plan, complete preflight, retained copies, reverse rollback and drift-aware undo through `dots files undo TRANSACTION`. A second unchanged migration is a no-op. Preview and apply are separate invocations, so apply rechecks the current configuration and prints its result; `--apply --yes` explicitly authorizes the migration observed by that invocation. No automatic startup migration, commit or publication occurs.

Existing profile `bin` and `scripts` directories contribute to PATH, with more
specific layers first. Completion directories, docs, libraries and skills do
not become executable paths. Skills and documentation are available at their
profile paths; detection does not rewrite an agent's configuration.

Profile `bin` directories also supply `dots-*` commands. Duplicate routes fail
unless the higher-priority profile declares the route in `replaces_commands`.
Core reserved commands cannot be replaced. Initialized Bash/Zsh sessions export
the resolved command directories for direct dispatch; reload startup after
changing profile definitions. Read-only profile inspection resolves fresh facts.

## Environment reporting

The application registry has `defaults` (literal default templates) and
`observed` (known runtime export owners) sections. Runtime-only exports are
reported only when inherited; owner metadata does not claim activation.

`dots env` reports settings, checkout paths, detected context, application
defaults, inherited theme/tool exports, registered PATH contributions, and
changes observed around Dots-invoked initialization hooks. It shows provenance
and whether an inherited value matches the resolved value. It does not dump
unrelated process variables or rerun hooks.

Bash/Zsh hook records contain names, provenance, sensitivity and set/unset
status. Private-hook values and sensitive names are redacted in human, JSON and
scalar output. Values are never stored in bundle manifests. Hook evidence is
limited to observed exported variables; a child command cannot inspect
unexported parent-shell state. Later changes outside tracked hooks may change
inherited values without supplying new provenance.

`--json` retains version 1 and the `values` map with `value` and `source`, adding
metadata and platform/profile/PATH information. A named JSON query returns only
its selected value record. Scalar output remains undecorated; redirected lists
retain `NAME=value [source]` lines. Human paths may abbreviate the home directory.

## Native startup bundles

`dots init` remains lightweight Dots integration. Repository Bash/Zsh rc files
load the full personal configuration: functions, aliases, prompts, completions,
tools and existing plugin integrations.

Python prepares a Bash/Zsh bundle on first use or after known inputs change.
Warm startup checks source metadata and sources native code, without invoking
Python. The cache lives under `${XDG_CACHE_HOME:-~/.cache}/dots/startup`.
Immutable generations and an atomic current pointer prevent readers from seeing
a partially published bundle. Changes to known sources, profile definitions,
profile directories, checkout identity and shell version trigger preparation.
Settings remain literal runtime inputs, so changing settings does not bake
caller values into the cache. No whole-checkout scan or prompt-time rebuild is
performed. Generated theme files and third-party plugin/tool caches keep their
own lifecycle.

PowerShell and Fish prepare smaller native environment adapters. Nushell reads environment, settings and ordered native hook paths together through Python. Xonsh resolves the same data inside its own Python runtime. No
adapter requires Bash on native Windows. Missing preparation prerequisites or
unwritable storage leave minimal integration available and report the limitation.

## Missing-checkout bootstrap

The installer links the normal rc directly to its tracked source. If the checkout disappears, [run the installer again](installation.md#fresh-machine-bootstrap). To integrate a checkout-independent bootstrap into a personal rc yourself, generate a standalone snippet for the receiving shell:

```sh
dots init --bootstrap zsh
dots init --bootstrap fish
dots init --bootstrap powershell
```

The supported names are `bash`, `zsh`, `fish`, `nu`, `xonsh`, and `powershell`. Generation writes only to stdout. Keep the emitted code outside the checkout so it can run when the repository is missing. The installed form keeps its acquisition helper and checkout location under `~/.local/share/dots/bootstrap`.

An interactive launch resolves Dots from its executable or a known checkout. If neither is usable, installed Git acquires the public HTTPS `5nik7/dots` repository, branch `main`, at `~/dots`. Set `DOTS_BOOTSTRAP_DIR` to select a checkout explicitly. `DOTS_BOOTSTRAP_SOURCE` accepts credential-free HTTPS, an existing local repository path or a local file URL. An absolute path is independent of the shell’s starting directory. `DOTS_BOOTSTRAP_REF` selects the branch. An unattended shell stays offline. Acquisition requires no Python installation. Full initialization still uses each adapter’s normal runtimes or reports its available fallback.

When a noninteractive Nushell explicitly sources the bootstrap, Nu resolves its source file at parse time. It uses an existing `~/dots` first and the installer's pinned checkout second. If `DOTS_BOOTSTRAP_DIR` names a different location, the bootstrap leaves that session alone. A script that needs that location can directly source its `shells/nushell/init.nu` file.

The clone goes into a private sibling staging directory. Publication refuses occupied destinations. Staging records the acquisition status. Git has a 90-second deadline. An interrupted or failed checkout remains in staging for inspection and a later interactive launch can retry. Existing checkouts are reused without fetching. Shell startup does not install packages or recursively initialize submodules.

## Androidots and Windots migration

Their tracked sources now live in `profiles/termux` and `profiles/windows`.
The `androidots` and `windots` root paths are temporary compatibility links.
File source IDs are `termux` and `windows`; resources use `termux:NAME` and
`windows:NAME`. `--repo` and `--with-source` use those names too. Old CLI names
are rejected with a replacement hint. The bundled profiles need no separate
repository acquisition. Legacy catalog and receipt IDs are recognized internally
so ownership, original backups, drift checks and recovery still work. Inspection
does not rewrite stored records; a subsequent journaled operation may persist
canonical IDs. Historical journals retain their original data.

Rainmeter remains an optional pinned submodule at
`profiles/windows/rainmeter/5ui7e`. Other optional/private submodules are unchanged.
History recovery bundles and the original working trees were archived outside
Git before removing the two platform gitlinks. The migration does not install
new live links, change themes, or rewrite Git history.

Native Termux Bash/Zsh checks and portable fixtures are distinct from native
Linux, WSL and Windows PowerShell 5.1/7 acceptance. Native desktop acceptance is
pending where those systems are unavailable.

The bootstrap source/ref must contain this startup layout. Generating a snippet
from an uncommitted checkout does not publish these files to its default remote.

## Profile inspection subcommands

Bare `dots profile` remains the current-context summary; `dots profile list`
lists available definitions. The old `dots profiles` routes are removed. The following routes are read-only:

| Route | Purpose |
| --- | --- |
| `profile show [ID]` | Definition, resolved layers and source directories |
| `profile layers [ID]` | Ordered layers and inclusion reasons |
| `profile paths [ID]` | Directories, existence and executable PATH order |
| `profile env [ID]` | Literal declaration templates and winning origins |
| `profile files [ID]` | Catalog resources, source paths and target templates |
| `profile commands [ID]` | Command contributions and replacement precedence |
| `profile check [ID]` | Definition, dependency, catalog and command validation |
| `profile list` | Available definitions; filter with `--platform` or `--active` |
| `profile check --all` | Independent validation results for all definitions |

`profile check` checks the active profile; `profile check ID` selects one.
`profile check --all` checks every definition and rejects an explicit ID.
All routes accept `--json` and `--verbose` (`-v`). An explicit ID selects only an
inspection context. It does not activate a profile, change detection, execute its
hooks, or interpret foreign target templates as installed destinations.

`paths --kind` accepts `config`, `bin`, `scripts`, `lib`, `shells`, `docs`, `skills`,
or `path` (existing executable-path contributions in precedence order).
`--existing` hides absent directories. `--kind KIND --raw` emits absolute paths
one per line, without decoration; it excludes `--json`. `env --all` includes
superseded declarations. Use `dots env` for effective inherited values, rather
than treating profile declarations as proof of activation.

Validation reports inactive errors independently, including dependency failures.
Catalog replacements follow the existing managed-files contract: optional missing
replacement resources are allowed, while conflicting active mappings fail.
Missing optional directories are informational. Profiles cannot declare reserved
checkout/platform identity variables. Inspection success returns 0, validation
failures return 1, and invalid invocations return 2.

For startup sequence, timing, PATH and command diagnostics, see
[debugging Dots](debug.md).

## Icons and semantic colors

`default/config.json` holds shared visual defaults. A profile overrides individual fields in its own `config.json`. Missing fields inherit from the parent and shared defaults. Resolution folds shared defaults, inherited parents and the selected profile in that order. Within each layer, a general value is applied before that layer’s app override; a general child-profile value therefore beats an app-specific parent/default value. Color fields inherit independently, and empty icons and false attributes remain intentional. `unset` removes a profile override and exposes its inherited value. Shared defaults remain defined and are changed with `set --defaults`.

```sh
dots config get files
dots config get files --json
dots config get icons.git
dots config set icons.git.branch ''
dots config set colors.ui.heading.fg cyan
dots config set colors.ui.heading.bold false
dots config set colors.tmux.ui.accent.fg blue
dots config set icons.yazi.git.branch 'git'
dots config unset icons.yazi.git.branch
dots config get icons --defaults
dots config set colors.ui.muted.fg muted --defaults
dots config path icons --profile windows
```

Legacy split files accept named TOML tables, quoted strings, booleans and comments. Icons may be empty and contain up to 64 printable characters; terminal controls are rejected. Color fields are `fg`, `bg`, and boolean `bold`, `dim`, `italic`, `underline`, `reverse`, `strikethrough`. Foregrounds/backgrounds select semantic roles, `palette.NAME`, a global `colors.ROLE.fg`/`.bg` reference, or `#RRGGBB`; they never execute shell or template code. Shared UI roles are `ui.heading`, `ui.label`, `ui.identity`, `ui.accent`, `ui.foreground`, `ui.muted`, `ui.selection`; status roles include info, success, warning, error, working and waiting. CLI uses terminal-palette fallbacks until a palette is published. `dots config check` validates both preference files and the profile catalog.

The `apps` namespace provides overrides for `cli`, `tmux`, `yazi`, `fzf`, `gum`, `starship`, and `gitmux`. CLI renderers support foreground/background and attributes. Native consumers use their supported fields: generated color templates use fg/bg, Gitmux/Starship use Git symbols, and Yazi uses file/Git symbols. File and Git color rules remain in `file-colors.toml`; palette definitions and exact palette swatches retain their existing owners.

| Consumer | Preference binding | When changes appear |
| --- | --- | --- |
| Dots human reports, resources, Git, Todo, menus, keys, weather detail icons and Bash utility presentation | Shared UI/status/file/Git/navigation roles; `cli` overrides | Next command invocation |
| FZF and Gum templates | UI/status fg/bg, with their app overrides | Visual config save/refresh; existing shells follow at the next prompt |
| tmux and Termux activity | [Codex indicator styles, icons and Plan detection](configuration.md#codex-indicators-in-tmux) | Visual Config saves or refreshes update verified tmux servers |
| Native Git widget | [Tmux Git roles, glyphs, layouts and local overrides](configuration.md#tmux-git-status) | Published tmux preferences and current palette |
| Gitmux adapter | Git symbols in generated config; existing Git color roles | Published generation used by next status read |
| Yazi generated flavor and Dots plugin | File/Git icons and UI accent; existing file/Git colors | Visual config save/refresh and the existing Yazi notification |
| Opted-in Starship/Blastoff theme plugin | Existing Git symbol fields, shared palette | Visual config save/refresh through the literal first-party adapter |

The scan separates these owned consumer bindings from imported presets, third-party code and authored artwork. Application-specific fields outside the bindings retain their native configuration owners (for example Fastfetch preset graphics and weather condition tables). Bootstrap errors before Python is available retain dependency-free fallback styling. Existing Bash-only utilities (`bak`, `remove`, `fzcmd`, `fzenv`, `fzfig`) use shared presentation aliases; their execution/platform scope is unchanged. Read-only reports never generate files, run hooks or activate consumers.

Configuration edits use retained file transactions: `--dry-run` previews, results include the transaction ID, and `dots files undo ID` detects later edits before restoring. Shell bundles fingerprint preference inputs and still avoid Python on their warm path. Generated `preferences.json`, native fragments, and `colors.json`/`colors.lua` are completed before publication; visual saves publish affected preferences automatically, with `--no-refresh` available for save-only edits. Native Windows uses the same resolver and CLI controller; native terminal/application acceptance is separate from local fixtures.


### Effective visual values and refresh

`dots config explain codex.icon` shows each supported consumer’s
value, winning source, declarations and publication state. Add `--app tmux`,
`--profile NAME`, `--defaults` or `--json` for a specific inspection. Explain
accepts an individual icon or color field. Existing `get` scalars and get/list
JSON keep their saved-configuration contracts; the browser’s Details view shows
the effective values alongside saved ones.

`codex.icon` is the shared Codex glyph. Use `tmux.icons.codex` to give tmux its own glyph. The [harness markers](configuration.md#harness-icons-and-subagents) use separate `icons.tmux.harness` preferences. Termux selects the [weekly quota slice](configuration.md#show-weekly-quota-in-the-harness-icon) for Codex, the Claude glyph and the text Pi. The profile inherits separate [number styles](configuration.md#choose-number-styles) for tabs, sessions, windows and subagents. [Status presets](configuration.md#choose-a-status-icon) can temporarily replace the harness identity. The Todo popup window name has its own icon and yields to a visible marker. Earlier spellings and migration examples appear in [application identities](configuration.md#application-identities).

The supported-control catalog filters new edits, app choices and completion.
Existing unused entries are retained and explain reports them as unsupported;
they can still be reset. Color fields unsupported by a consumer are rejected for
new saves instead of silently doing nothing. The added controls are:

| Keys | Consumers |
| --- | --- |
| `colors.ui.border.fg`, `ui.cursor.fg`, `ui.match.fg`, `ui.separator.fg` | Applicable FZF/Gum and tmux adapters; use `APP` for an override |
| `colors.todo.status.open`, `doing`, `blocked`, `done`, `removed` | Todo reports, browser rows and previews; fg/bg and CLI attributes |
| `colors.todo.priority.high`, `normal`, `low` | Todo priority presentation; fg/bg and CLI attributes |
| `colors.tmux.windows.active`, `inactive`, `alert` | Window base fg/bg spans; existing name contrast spans remain separate |
| `colors.tmux.pane.active_border.fg`, `inactive_border.fg` | Pane borders |

Defaults preserve current appearance, including the inactive tmux window colors that WSL inherits from Linux. Specialized weather condition artwork, notification behavior,
layout sizes, application-native settings and arbitrary theme plugins remain
outside this bounded visual catalog.

Component controls for tmux, Termux tabs and battery are documented in [tmux preferences](tmux.md#component-preferences). Git/file colors remain in the existing
file-color catalog rather than becoming duplicate config settings.

Visual `set`/`unset` saves refresh affected active consumers unless `--no-refresh`
is supplied. Changes to unrelated profiles do not activate them. Shared-default
or ancestor changes refresh the active profile only if its effective values
change. `--dry-run` previews affected consumers. After direct file edits, use
`dots config refresh --dry-run` and `dots config refresh`; the Config menu offers
a reviewed Refresh action. No background watcher is installed.

Refresh preserves the published palette and selected theme, stages complete
visual artifacts, and journals publication through the existing Store. It
preserves unrelated artifacts and existing connector ownership, does not install
missing connectors, and invokes no arbitrary theme plugins. Verified same-user
tmux servers must match checkout, profile and state; uncertain servers are
reported pending. Yazi receives its existing notification, Gitmux follows its
next status read, and opted-in Starship/Blastoff symbols use their literal adapter.
Native shell adapters read generated visual data when the generation changes;
existing shell auto-update preferences still apply.
Sessions opened before upgrading these adapters need their normal Dots
initialization reload once; subsequent visual publications use the prompt hook.

Results distinguish published data, notification, next prompt/invocation,
unavailable consumers and failures. They do not prove an application has redrawn.
A failed publication leaves the prior active generation; a reload failure leaves
the new publication intact and reports the failed consumer. Saved preferences
remain in either case. Retry with `dots config refresh`. Results retain save and
publication transaction IDs; `dots files undo ID` preserves its normal drift
checks. Undoing saved preferences requires a subsequent visual refresh; undoing
publication restores its pointers and also requires consumer notification.
Read-only inspection never publishes, reloads, acknowledges attention or runs
hooks. With no published theme, CLI settings apply normally and generated
consumer activation is reported pending without selecting a theme.

## Application and formatting controls

`cli.logo_gradient` selects root usage artwork coloring: `classic` preserves vertical blue/cyan, while `installer` (the shared default) uses the horizontal published theme hint/info/accent gradient. Both values are available in Config editing and value completion. The setting follows profile inheritance and null/unset reset, activates on the next command invocation, and does not refresh the theme or applications.

`default/config.json` declares shared styles and shell settings alongside app-specific settings, formatting, colors and icons. Each profile can override individual fields in a schema-3 `config.json`. Earlier split layouts still resolve typed appearance from their adjacent TOML files. Resolution is selected
profile, inherited parents, shared defaults, then null. A profile `null` or
`config unset` removes the override; false, zero, empty strings and empty lists
remain values. Shared nonnullable defaults must remain defined.

Recognized unset `get` keys return `null` unless a catalog supplies a known native default, as for Neovim icons. Scalar and
JSON output remain exact; unknown keys and malformed files are errors. Application
color reads include the general-role fallback within each layer. For example,
`dots config get colors.tmux.status.warning.fg` resolves `warning` unless
overridden. `explain` reports provenance. Literal native names use JSON bracket
quoting; the quotes are part of the key and must survive shell argument parsing.

```sh
dots config get 'nvim.colors["@variable.member"].fg'
dots config set 'nvim.colors["@variable.member"].fg' '#aabbcc'
dots config set formatting.todo.list_type regular
dots config set 'fzf.colors["bg+"]' '#223344'
dots config set fzf.default_opts '["--layout=reverse","--border=rounded"]' --json-value
```

The Config popup includes **Formatting** and **Apps**, with typed literal JSON
editing, destination review, resets, drift checks and retained undo. Completion
uses the same declarations. `config path formatting` and `config path apps` locate
the manifest or shared defaults. Only implemented controls are advertised; use the
[configuration audit skill](../.codex/skills/dots-config-audit/SKILL.md) to review
additional candidates without adding runtime scans.

### Dots popup appearance

Wiki reports and selectors expose `wiki` display controls, `formatting.wiki.row_gap`, `colors.wiki.*` spans and `icons.menu.wiki`. They reuse the shared CLI/menu columns and popup controls. See [Wiki output preferences](wiki.md#output-preferences) for defaults, consumer boundaries and examples. Typed changes apply on the next invocation or popup; raw/data and ordinary redirected reports retain their existing output.

`formatting.menu.popup` and `colors.menu.popup` own the Dots selector frame independently of ordinary FZF defaults. `position` accepts `center` (default), `top`, `bottom`, `left` or `right`; it supplies FZF's `--popup` position while preserving each controller's bounded width and height. `border` accepts `rounded` (default), `sharp`, `double`, `bold` or `none`. Shell `fzf.default_opts` such as `--border=none` no longer remove Dots menu borders.

`width` and `height` each default to `auto`. Size is resolved when the popup opens against the invoking client's columns/rows, including when another tmux client has a different size:

| Value | Size behavior |
| --- | --- |
| `auto` | Retain the menu or reader controller's existing adaptive layout. |
| `fit` | Fit known display content, up to 90% of the client. Previews and terminal hosts whose content cannot be measured retain their controller layout budget. |
| `fill` | Use the full available client dimension. |
| `1%`–`100%` | Percentage of the client; presets include `50%`, `75%`, `90%` and `100%`. |
| Integer `1`–`10000` | Fixed columns for width or rows for height, bounded by the client. |

Explicit sizes have a 32-column/6-row minimum when space permits and never exceed the client. Small previews reserve room for selection controls. Content fitting measures display cells, including Unicode and wrapped rows, without executing preview commands. Inline FZF supports height; floating width and positioning require the popup backend. These are opening-time sizes, not query-driven resizing.

`colors.menu.popup` provides `border.fg` (theme `accent` by default), `body.fg`, `body.bg`, `label.fg`, `preview.border.fg`, `preview.label.fg`, `preview.fg` and `preview.bg`. Colors accept a semantic role, `palette.NAME`, a global `colors.ROLE.fg/bg` reference, `#RRGGBB`, a quoted terminal color index, or `default`; nullable slots inherit the existing picker color. Normal profile/parent/default inheritance and `unset` apply. Labels and preview fields affect FZF; border/fg/bg also style Dots-owned tmux terminal hosts. Disabled color retains a readable frame, and disabled icons use ASCII borders.

```sh
dots config get formatting.menu.popup.position
dots config set formatting.menu.popup.position center
dots config set formatting.menu.popup.border rounded
dots config set colors.menu.popup.border.fg blue
dots config set colors.menu.popup.body.bg '#181825'
dots config unset colors.menu.popup.body.bg
dots config explain formatting.menu.popup.border
dots config explain formatting.menu.popup.width --json
dots config set formatting.menu.popup.width '90%'
dots config set formatting.menu.popup.height fit
dots config set formatting.menu.popup.height 24
dots config unset formatting.menu.popup.height
```

These controls appear under Formatting and Colors in the Config popup and in completion. Reopening a popup reads the effective settings; no theme refresh or server reload is required. `config explain` reports `next popup` activation. Native Windows and ordinary terminals use the same FZF frame/colors without floating positioning; native tmux hosts apply per-popup flags rather than changing server options. The existing menu identities, previews, approvals and exact data interfaces are unchanged.

For typed controls, `config explain KEY` lists the type, finite allowed values and applicable syntax/examples. JSON adds a `constraints` object with `type`, optional `choices`, `syntax` and `examples`; `get` retains its exact value output. Config previews/details show the same information, and editing offers finite choices or size/color examples before custom input. Bash, Zsh, Fish and native PowerShell value completion use the same declarations. Custom input is still validated by the guarded save workflow.

### Shared row alignment

Shared human CLI details and popup rows use `formatting.cli` and `formatting.menu`, respectively. `label_width` accepts a character-cell count (`0`–`4096`) or an integer percentage (`1%`–`100%`) of the terminal width or popup content width. `0` puts the value after the key with only `label_gap` spaces. `alignment` accepts `left`, `right` or `center` within the key column. Width and gap are bounded on narrow displays to leave room for values; long CLI and Config-browser keys stack above the value instead of being discarded. Specialized views can retain explicit column overrides.

```sh
dots config set formatting.cli.label_width '40%'
dots config set formatting.cli.label_gap 3
dots config set formatting.menu.label_width 24
dots config set formatting.menu.label_gap 2
dots config set formatting.menu.alignment right
# Spacing-only CLI rows:
dots config set formatting.cli.label_width 0
# Restore the inherited width:
dots config unset formatting.cli.label_width
```

These settings apply on the next command invocation or popup without publishing a theme. Scalar `get`, JSON, completion records and ordinary redirected output retain their data contracts. `config explain` and value completion expose the width syntax and presets. Key completion remains read-only even with native weather configuration present; invalid optional weather TOML does not hide unrelated configuration keys.

### Other application controls

- `formatting.cli` controls shared human detail indentation, tab stops,
  label width/gap and alignment. Tabs expand at configured stops before wrapping.
  `formatting.menu` controls menu indentation, padding, label spacing,
  alignment and listing row gaps. Entry styles address stable `MENU:ENTRY` keys
  under `colors.menu.entries`, with `icon`, `label`, `description`,
  `shortcut` and `state` style objects. `colors.menu.*` supplies semantic defaults.
- `colors.icons.ROLE.{fg,bg,...}` gives shared human icon tokens independent
  styles; absent fields inherit the enclosing span. `colors.todo.field.FIELD`
  has separate `label` and `value` styles. Status/priority retain their specialized
  roles unless a field style overrides them. Todo formatting adds `level_indent`,
  `row_gap` and `list_type`; see [Todo views](todo.md#human-tree-views).
- The native fields of `fzf.colors` use FZF color slots (bracket quoting for `+` or other native
  punctuation), palette names/hex/ANSI indices and colon-separated attributes.
  `nth` accepts attributes only. `default_opts` is a literal argument list;
  `bindings`, `preview` and `preview_window` follow native FZF syntax. Shell
  generations replace their managed defaults instead of repeatedly appending.
  Dots pickers accept compatible matching/presentation preferences and safe
  navigation bindings; they own record delimiters, identities, previews,
  action/approval bindings and terminal selection. `config explain fzf`
  lists ignored/protected picker preferences.
- `nvim` controls editor options, diagnostics, dashboard appearance, native highlight groups and the shipped plugin icon providers. See [Neovim appearance](neovim.md#neovim-colors-icons-and-dashboard) for defaults and refresh behavior.
- `formatting.tmux` places the existing session, windows, Git, indicators,
  clock, tabs and battery components in left/right arrays on the main/Termux rows.
  `rows=0` chooses the platform default; null row indices retain native ordering.
  Nonexistent/overlapping rows are rejected. Termux-only components remain absent
  elsewhere. `formatting.nvim.lualine.sections` uses native `a/b/c/x/y/z`
  arrays of named existing components; nullable padding retains component defaults.
  Neither interface accepts arbitrary executable components.

### Native Codex toast configuration

`codex.alerts.{regular,finished,plan_ready}.{toast,vibrate}` edits the checkout’s `config/tmux/codex-alerts.toml`. These fields have no profile overlay and reject inactive profiles and `--defaults`. Plan-ready settings inherit individual finished values except for the yellow foreground default. See [toast and vibration controls](configuration.md#codex-warning-toast). The [tmux indicator controls](configuration.md#codex-indicators-in-tmux) follow normal visual preference inheritance.

### Native weather configuration

Use [weather settings](wttr.md#weather-settings) to browse and edit this same file with short keys. For example, `wttr set unit_icon unicode` and `dots config set wttr.unit_icon unicode` change the same preference. Use `dots config explain wttr.unit_icon` to see the available presets.

`wttr.*` is an adapter to wttr's **active native TOML**, not a new profile
layer. It selects the platform user `wttr/config.toml` when present, otherwise
`config/wttr/config.toml` in this checkout. `--defaults` and inactive-profile
access are refused. Read the destination with `dots config path wttr`.
Edits require the optional `tomlkit` dependency declared in
`tools/requirements-config.txt`; reads do not. Comments and unknown native fields
are preserved, native validation runs before saving, and Store retains undo.

```sh
dots config get 'wttr.icons["113"]'
dots config set wttr.units metric
dots config set 'wttr.icon_colors["113"].bg' '#112233'
dots config set 'wttr.icon_colors["113"].bg' null --json-value
```

Weather color styles accept the existing strings/ANSI colors or objects with
`fg`, `bg` and supported attributes. Null/reset deletes a native field; wttr's
native fallback applies on its next invocation. Reading or editing configuration
never requests weather, location or Android permissions.

`dots profile check [NAME]` and `--all` also validate separated preference files, shell settings and cross-field appearance constraints. This explicit check does not activate profiles or publish configuration.
