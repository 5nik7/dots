# Implemented Data Contracts

## Web bookmarks

The checkout's `bookmarks.json` holds global bookmarks. The active profile directory's `bookmarks.json` holds that profile's bookmarks. A missing file supplies an empty scope. For example, the global catalog ships with this entry.

```json
{"schema": 1, "bookmarks": [{"url": "https://github.com/5nik7/dots", "name": "dots"}]}
```

`url` is an HTTPS address. Both `name` and `icon` are optional strings. The `icon` field stores up to 64 printable characters and supports Nerd Font private-use glyphs. Clearing the override removes the field, so the URL and the current `icons.www` preferences select the icon again. Each scope enforces unique URLs and names. Reads combine both scopes and keep their identities distinct. A direct lookup matching both scopes requires `--global` or `--profile`. Edits preserve the entry's scope and position and use guarded file transactions. [Bookmark commands](shell-utils.md#web-links-and-bookmarks)

## Git mux snapshot

`dots git mux --json` emits one schema-1 object with `command` equal to
`mux`, `active` (physical root or null), `complete`, `repositories` and `links`.
An incomplete result can include `reason`. An empty complete result means
the directory is outside a worktree. Display width never truncates JSON.

Repository entries include `path`, `role` (active, parent or child) and
`availability`. An unavailable entry includes `reason`. Available entries
have `branch`, `oid`, `upstream`, `ahead`, `behind`, `operation`, `host`,
`project`, `relative_path` and numeric `staged`, `modified`, `untracked`,
`conflict` and `stashed`. Absent identities, tracking or skipped
`insertions` and `deletions` are null. The host is a provider category.
Raw remotes and filenames stay out. A host lookup failure can set
`host_unavailable`. `link` counts changed pointers and `pointer_changed`
marks a changed incoming link when known.

Link entries carry `parent`, `relative_path`, `registered`, `recorded`
(HEAD tree), `index`, `head` (child checkout), `staged` and `moved`.
Unknown revisions and unobserved movement are null. File counts exclude
gitlinks. A conflicted file counts once. A path with staged and unstaged
changes can contribute to both fields.

Native [Git controls](configuration.md#tmux-git-status) live under schema-3
`tmux.settings.git`. They use normal profile inheritance. The published
tmux application options, icons and colors provide the runtime projection.
An exact override uses the physical outermost checkout root and registered
slash-separated path. Its fields override the role, which overrides individual
metric styles. Null style attributes inherit. Duplicate matches are invalid.

## Human Git and progress preferences

Schema 3 stores `cli.spinner` and `cli.progress_bar` under `cli.settings`.
Each accepts the [preset name](configuration.md#progress-appearance) from
its shipped table. Numeric IDs are for previews and shell helpers only.
The spinner defaults to `braille`. In `lib/dots/spinners.tsv`, a compact
sequence uses one glyph per frame. Spaces separate multi-character ASCII
frames such as `. .. ...`. Layout uses the widest frame in terminal cells. Preset 22 (`counting-rods`) has five two-cell frames.
The bar defaults to `default`, which uses
the individually configured glyphs. The other bar choices are `nerd-font`
and `ascii`. Presets inherit and reset like `cli.progress` and leave that mode
and the saved custom glyphs intact.

Typed `git.view` (`default|short|verbose`, default `default`) and `cli.progress` (`none|spinner|bar|both`, default `both`) live in the existing Config store and inherit the immediate profile/parent/shared-default chain. Null/unset removes a profile override. They are next-invocation preferences, separate from Git operation events and theme publication. Compiled shell settings carry validated literal projections and invalidate when their source preferences or reader change. No new Git JSON schema, event suppression, persistent progress state or separate preference store is introduced. Two-row progress hierarchy, reserved work shares and current-step measurements are transient presentation state governed by the [progress contract](presentation.md#operation-progress). [Git output selection](git.md#output-views) defines terminal/redirected behavior.


Progress glyphs use `icons.progress.bar.{filled,empty,left,right}` and optional CLI overrides, with one printable display cell per value (empty allowed only for surrounds). `colors.cli.progress.{filled,empty,surround,percentage}` and `colors.pkgs.manager` use existing fg/bg/attribute fields and precedence. They are invocation preferences, including batched appearance saves, and do not publish a theme. See [Config defaults and fallback](configuration.md#progress-appearance). The debug gallery emits `version: 1` fixture documents with `mock: true`, selected `kind` and `demos` records; it has no persistence or operational side effects.

Default and verbose Git file-report heading glyphs use CLI-only `icons.git.status.*` fields and optional `icons.cli.git.status.*` overrides, with the existing printable-string, empty-to-hide and inheritance/reset rules. They are read on the next invocation, including compiled shell helpers, without publishing a theme. Existing shared `icons.git.*` prompt/app symbols and semantic Git status colors remain independent. The [status icon catalog](configuration.md#git-status-icons) defines the consumed fields. Grouping, counts, icons and 2/4/6-space hierarchy are human projections of unchanged Git records; JSON gains no count fields.

## Cleanup receipts

Cleanup group records add `scan_supported` and `run_supported` booleans;
`supported` retains deletion-support meaning. Windows download-cache/log providers have
true `supported`/`run_supported`; build/checkpoint providers remain unsupported. Unsupported deletion returns status 3 before
receipt acquisition. Linux/WSL reports identify their actual execution platform;
the existing receipt and accounting fields remain schema 1.

Cleanup JSON and metadata-only receipts use `schema: 1`. Scan records contain
`platform`, `status`, `selected_groups`, `candidates` and `issues`. Candidates
identify `rule`, `group`, `path`, deletion `mode` and counts. Run records add a
UUID `id` (null if nothing approved), timestamps, group/target statuses,
`totals`, elapsed seconds and available-space observations. Target records store
confirmed `deleted` counts, optional `remaining`, failure reason and uncertainty.
Counts are nonnegative integers: `files`, `directories`, `symlinks`,
`logical_bytes`, `allocated_bytes`. `cumulative` is derived from retained receipt
totals, never from a free-space delta. Reads present unfinished `running` records
as `incomplete` without rewriting them. The store uses private files, atomic
replacement and one mutation lock on POSIX. Windows uses one exclusive lock and
append-only `UUID.jsonl` files containing complete schema-1 report snapshots,
flushed before mutations and bounded to 16 MiB. Its reader retains legacy
`UUID.json`, refuses duplicate identities across formats, and uses the last
complete snapshot after an incomplete final line. Interrupted records are never
replayed. The private directory remains the existing native state-root `cleanup`
directory; no second store or configuration precedence is introduced. See
[cleanup accounting](cleanup.md).


## Zsh history reports

`dots zsh history --json` returns schema 1 with integer `entries`, `multiline`,
`unicode`, `candidates`, `selected`, `remaining` and a `reasons` object mapping
reason names to positive counts. Each candidate has one reason. `duplicate`,
`trailing`, `blank`, `escape`, `invisible` and `symbol` are preselected.
`control`, `punctuation`, `paste` and `glyph` require a manual choice.
`backups --json` returns schema 1 with a newest-first `transactions` array.
Each item contains `id` (32 lowercase hex digits), `created` (UTC timestamp),
`action` (`clean` or `undo`) and `status`. Rolled-back changes are omitted.
Neither report contains history text or command fingerprints.

The private Store keeps the existing schema-1 journal. A private file
operation adds `private`, `size`, `sha256` and the device and inode pair
`published_file` before replacement, supporting
verified append-only [history undo](safety.md#zsh-history). Backup bytes
remain in the retained payload.

## Clipboard history data

[Clipboard history](clipboard.md#configuration-and-storage) uses SQLite `user_version=1` in the platform state root, with atomic transactions, secure-delete and DELETE journals. Entries contain a full 32-hex UUID, UTF-8 text without NUL, SHA-256 deduplication digest, source, UTC created/updated timestamps and pin state; reports add UTF-8 byte size. Control records hold capture pause, last-observed digest and the owned watcher token/heartbeat/status. JSON reports use `schema: 1`; content-bearing list/show items and metadata-only mutation items are distinct. Export/import uses `schema: 1, entries: [{text, pinned}]` and assigns local identity/time/source on import. Complete batches validate before writes. Typed `clipboard` controls inherit the existing profile hierarchy; report styles use `colors.clipboard` and `icons.menu.clipboard`. Exact text/data output bypasses formatting. The [command guide](clipboard.md#commands-and-data) owns filtering and retention semantics.

This reference describes the data consumed and produced by the live theme, file catalog, shell and checkout installation controllers. Command-specific behavior is documented in [commands](commands.md), [files](files.md) and [installation](installation.md).

## Font library and catalogs

Font display preferences belong to the existing typed `fonts` configuration
in `default/config.json` and profile `config.json`, separate from retained `fonts.json`
application choices. The [output preference table](fonts.md#output-preferences)
defines defaults and consumers. Null/unset inherits the parent/default value.
Report styles `colors.fonts.*` and `icons.menu.fonts` use the shared visual catalog;
they apply on the next Fonts invocation or popup without theme publication.
Display preferences do not alter the following library schemas or data output.

Fonts use schema-1 JSON. `<Dots state root>/fonts/collection.json` contains
`families` keyed by `nerd:NAME`, `google:LICENSE_DIRECTORY/FAMILY` or content-derived
`local:HASH`, plus `targets` keyed by app target and optional Windows Terminal GUID.
Families retain name/provider, versions, preferred version, nullable pin and
nullable installation. Version records contain filenames, SHA-256, family/style/
full names, variant, monospace/variable metadata, axes, licenses, provenance,
upstream fingerprint and payload-directory digest. Installations record one
version/variant and expected destination digests. Targets record the version/face,
configuration path/digest, explicit config path and optional profile GUID.

Payloads use `<data>/dots/fonts/library/<identity hash>/<version hash>`. POSIX data
uses XDG_DATA_HOME or `~/.local/share`; Windows uses LOCALAPPDATA. Catalogs use
`<cache>/dots/fonts/catalog.json`, where cache is XDG_CACHE_HOME or `~/.cache` on
POSIX, LOCALAPPDATA on Windows. Explicit XDG overrides take precedence. Both JSON
documents are bounded to 32 MiB each. Writes count the full UTF-8 JSON including
indentation and the final newline. Both documents require integer schema 1
and unique object keys. Catalogs contain family/version specs, release-keyed
glyph lists, last glyph version and refresh time. Nerd specs identify release tags,
approved HTTPS assets and optional upstream SHA-256; Google specs identify exact
commits, family paths and tree fingerprints. Imports record unknown upstream
versions. External system inventory does not establish ownership.

Command JSON uses `schema: 1` and `items`. Mutation results add `status` (`complete`,
`unchanged`, or dry-run `preview`) and nullable `transaction`; previews enumerate
operation paths/kinds. Post-commit refresh notices are separate from durable status.
Exact path and single-icon formats are described in [fonts](fonts.md).

The collection may additionally contain `directories`, keyed by the normalized absolute backend font-directory path (`abspath` plus native `normcase`). Each value is a schema-1 inventory with `families` and an empty `targets` object. Its version records add boolean `available`: uninstall sets it false while retaining the complete version metadata. Reinstallation validates the original payload digest. Directory payloads use `<directory>/.dots-fonts/library/<identity hash>/<version hash>`; loose files are never adopted. The inventory stays in local Dots state, not inside the checkout, and a moved/copied payload directory is not automatically owned.

Version records may include `known_fonts` (the original face metadata) and boolean `partial`; `fonts` lists the actually retained faces. Compatible expansion unions available faces and licenses, preserves provider identity/fingerprint, and updates the payload digest. Filename, hash or metadata conflicts are refused. Legacy full records remain readable without migration. `adoptions` on the personal collection maps stable `installed:<normalized path hash>` IDs to owned external user lookup paths, with family ID, version, face and expected post-apply digest. These references protect retained payloads from removal.

Active-profile `fonts.json` is schema 1 with an `applications` object keyed by target, optionally suffixed with `:<Windows Terminal GUID>`. Each entry records `id`, `version`, `face`, `variant`, `target`, nullable `config`/`app_profile`, `directory: "PROFILEFONTS"`, the selected `files` name-to-SHA256 map, display `name` and nullable exact `upstream` source specification. Reads never create it. Set, upgrade, rollback and explicit Restore update affected entries transactionally, preserving unrelated choices. Restore validates exact checksums; it does not select latest versions. This file neither establishes ownership of manually copied assets nor causes startup activation.

Windows `all-terminals` preferences use a separate application key for each
configured host, including separate Windows Terminal editions and mintty
installations. A Windows user-font inventory row can carry `registration_names`
from HKCU. A migrated face can carry `registration_name` to preserve the
exact value identity across consolidation and undo.

Installed inventory returns stable path IDs, `ownership` (`managed`, `user`, `system`), `supported`, `migratable`, and nullable `reason`, plus path/display fields. Discovery failures appear in `notices`; unknown/protected ownership is copy-only. Downloaded browsing adds source store information. Multiple-family Install resolves exact versions before apply; `--from` controls source and `--directory` destination. Set's `--directory` remains source selection, while automatic retention and resulting app-origin references use the active profile.

`DOTFONTS` is generated as `<checkout>/fonts` by the shared profile backend, alongside profile `*FONTS` names. `--directory` accepts only a backend-owned name or a matching absolute path; arbitrary environment values cannot redefine it. Aliases for the same path share an inventory. Directory install/update does not activate fonts. Explicit activation copies into the personal library and adds `directory` origin references to the top-level installed/target records. Directory `current` derives active selections from these references, including `selection: "user-fonts"` for registration. This allows a directory copy to be removed without breaking activation.

Directory JSON adds `directory` to the response envelope. Directory family rows add `stored_versions` and `active`; version listing statuses are `stored`, `uninstalled` or `cataloged`. `directories` returns `name`, `aliases`, `path` and `status` for each destination. Directory journals use `fonts-directory-<path hash>-<action>`; scoped undo checks this prefix and retains the global collection drift guard. An unrelated later collection change can therefore block undo rather than overwrite another directory's inventory.

Windows journal entries may add `font_registry: {name, before, after}`. Nullable
native paths are constrained to the current-user Windows Fonts directory and a
fixed HKCU font key. Mirror receipts use `<Dots state root>/fonts/registrations`.
Registry preflight, reverse rollback and inverse transactions retain file guards.

For all-users fonts, the same journal field includes `scope: "system"`. Values
are Dots-generated font basenames under the native Windows Fonts directory, in
the 64-bit HKLM Fonts key. Machine transactions use the `fonts-system-` action
prefix and a separate collection at `%SystemRoot%\DotsFontState\dots\collection.json`.
Install, uninstall and undo results for this scope include `scope`,
`font_directory`, `registry_key` and `elevated`. Face previews include the
registry value name, the previous and proposed values, and any current-user
registration. Windows installed-family rows identify `user` or `system` scope.

## Shared menu records

Keys/Weather styling reuses the existing `colors.menu.entries["MENU:ENTRY"]` map without changing menu JSON. Keys categories use `keys:categories:APP`; modes distinguish the aggregate `keys:modes:all` from `keys:modes:mode:NAME`. Nonprintable mode names use the disjoint `keys:modes:mode-json:JSON_STRING` identity (ASCII JSON string escaping), retaining their original values for selection and binding data. Weather uses `wttr:main:ACTION`, `wttr:Location:CHOICE` and `wttr:Units:CHOICE`. Shared menu styles are overlaid by icon-role styles for icon spans, then nonnull per-entry fields; explicit false attributes are retained. These inert styling identities do not replace numeric FZF selection tokens or action arguments. See [configuration](configuration.md#keys-and-weather-menu-appearance) for glyphs and supported controls.

`dots menu --json` uses `menu: "dots"` and `title: "Dots menu"`, with exactly the base item fields below. Ordered IDs come from the fixed registry in `lib/dots/menu_cli.py`, including the Fonts submenu; the schema-1 envelope and base item fields remain unchanged. Action meanings are documented in [launcher commands](commands.md#dots-workflow-menu). Availability reflects static command presence, required tmux/Git executables and platform/Python limits; it does not assert that a child inventory contains results. Data views never probe FZF or run those tools. They exclude icons, action arrays, environment and private transport even when decoration is forced.

**Implemented shared library, launcher and session-menu contract.** `Menu.document(query)` in `lib/dots/menus.py` returns schema 1 with `schema` (integer 1), `menu` (stable string ID), `title` (string), and ordered `items` (array). Each base item contains exactly `id`, `label`, `description`, `available` (boolean), and `reason` (string, empty when no reason is needed). IDs must be unique within a menu; unavailable entries require a reason. Icons, executable arguments, callbacks, transport paths and environment are excluded. The shared JSON view uses escaped JSON strings and emits no ANSI, even with decoration forced.

`dots menu tmux sessions --json` uses `menu: "tmux-sessions"` and `title: "Tmux sessions"`. Its items extend the base fields with `name` (literal session-name string), `windows` (nonnegative integer), `attached_clients` (nonnegative integer) and `current` (boolean). `id` is tmux's stable `$N` session ID; `label` equals `name`, and the readable description summarizes counts and current state. All observed sessions have `available: true` and an empty `reason`. `current` refers to the inherited originating pane's session; outside tmux it is false. Socket paths, server/client PIDs and session creation times are private revalidation details, excluded from the document. No server or no sessions produces an empty `items` array; inspection failures and native Windows unavailability produce an error status and stderr diagnostic, not a misleading empty document.

Listing filters use case-insensitive whitespace-separated terms matched against each item's ID, label, description and reason; every term must match. An empty query preserves registry order. The interactive query seeds FZF without filtering the source records first. Printed/JSON and redirected default views never select or execute actions and do not probe FZF. Session views still require read-only tmux observations. `add_arguments` provides `--query` and mutually exclusive `--browse`, `--print`, `--json` parser fields for menu routes; it does not register a route itself.

`Entry`/`Menu` are immutable library records. Actions remain controller-owned literal argument arrays outside the display document. `choose` returns one `Entry`, returns `None` after a listing/empty/missing-tool fallback, or raises `SelectionEnded(130)` for cancellation. Without navigation state, failed or unavailable selection raises an error without retrying or invoking an action. The launcher opts into compact labels and a private per-frame query dictionary: `SelectionEvent` distinguishes Back and contextual help from `SelectionEnded(130)` (Ctrl-C). Unavailable entries return to the controller for a visible reason. These internal frame fields do not enter public JSON. The session controller also provides a private selected/code/message outcome so an empty inventory cannot be mistaken for completed session navigation. `run_action` preserves the selected child's exit status and requires terminal input/output or an explicit validated tmux context. Output actions capture complete stdout/stderr once, then page it. Capture presentation resolves the caller's color/icon policy and terminal dimensions; progress is disabled while capturing. Interactive commands retain their terminal. Internally, `review_output` returns `OutputResult(code, reviewed)` so command success cannot be confused with canceled reading. `run_action(kind='output')` still returns the original command status. The Git sync menu requires both success and normal reader dismissal before offering its separate confirmation. The persistent launcher displays workflow errors and returns to its menu; direct session-command statuses are unchanged.

`DOTS_MENU_CONTEXT` is a private, transient request-file reference passed only to popup-owning child workflows. Consumers must use `TmuxContext.from_environment()` before opening their own chooser. It is not a user setting or a cross-platform tmux bridge. The captured socket, exact client name/PID, pane/session and cwd are revalidated; native Windows refuses tmux context. Hosted terminal workflows receive the caller environment through private mode-0600 transport, never through the public menu document or command-line environment values. `DOTS_MENU_SPOOL_DIR` is a private host-to-child reference for temporary reader captures under that request directory, not a user setting. Output hosts capture and prepare the report, then close before a separately sized reader opens; completion receipts retain the command status independently of reader cancellation. `DOTS_MENU_READER_HANDOFF` is a private request reference set only for cooperating `document` actions. Interactive wiki browsing uses `page_text(..., defer=True)` to prepare its selected document and mark it ready before the selection host exits. Neither variable is a public option, and ordinary terminal reading stays inline. These files are removed after normal completion, cancellation or an exception; no startup cleanup, persistent registry or crash-recovery guarantee is introduced. See [ownership](architecture.md#shared-menu-support).

## Session browser projects

Interactive `dots menu tmux sessions` and managed-workspace reconciliation read this optional file:
`projects.json` beside the active profile manifest (with legacy user-config fallback). It is user-authored data;
Dots does not create or migrate it. Missing files use defaults; malformed files
fail with a diagnostic. The schema is integer `1`, with optional `roots` and
`projects` arrays. Unknown fields are rejected. Paths must be absolute or begin
with `~/`; environment variable expansion is not performed.

```json
{
  "schema": 1,
  "roots": ["~/work"],
  "projects": ["~/notes", "~/src/special-project"]
}
```

These arrays add to `~/repos` and the current Dots checkout. Each root contributes
only immediate directory children with an existing `.git` file/directory (linked
worktrees are included). Explicit projects may be ordinary directories. Missing
or unreadable roots and missing project directories are skipped. Canonical paths
deduplicate symlink aliases; no recursive search, Git invocation, cloning or
initialization occurs. Project labels use basenames and disambiguating abbreviated
paths; the preview abbreviates the home prefix with `~`. Preview data retains
complete paths and session names, while the display clips overflow at the right
edge so each logical line occupies one row.

Managed sessions use `@dots-workspace-data`, a private schema-1 JSON object with immutable `id`, optional startup `origin`, boolean `auto`, last controller-written `expected` name and canonical `projects` roots. Startup IDs preserve `PID-START`; Prefix C and popup creation use fresh 12-digit hexadecimal IDs. `@dots-workspace-auto`, `@dots-workspace-label` and derived `@dots-workspace-project-count` supply inexpensive status fields; reconciliation backfills a missing count from the validated project inventory, including on otherwise unchanged workspaces; `@dots-workspace-expected` lets the rename hook ignore controller-owned renames; session-local `@dots-session-number` is a dense creation-order index among attached sessions in a project or label group. It is empty for detached sessions and the sole attached member of a group. Groups reuse picker association by canonical project root; non-project groups use the full case-sensitive logical label (termux for hidden managed defaults, multi for mixed projects, literal manual names otherwise). Each session with a positive `session_attached` counts once. Native session ID breaks creation ties. A failed complete group inventory retains previous numbers. Number refresh after successful creation or project reconciliation is best effort and reports an incomplete inventory without undoing that operation; the explicit internal numbers action returns an error. These options are internal and do not extend session-menu JSON.

Reconciliation and the session picker’s pane lookup include live user panes, including floating panes. Both exclude dead panes and the temporary floating readers that display Dots progress. Reconciliation does not scan project discovery roots. Git/worktree roots anywhere and explicit `projects` (including Dots) qualify; deepest containing root wins, canonical paths collapse aliases and different paths with the same basename remain distinct. Outside-project panes do not contribute to the session’s project set. Zero/one/multiple roots produce `termux-ID`, `projectname-ID` or `multi-ID`; the bar hides IDs and the default label, and omits the entire session component for an automatic multi-project workspace. The Git host icon follows the active pane’s worktree independently of the session project count. Periods/colons in actual session prefixes become hyphens, while display labels keep their safe literal spelling. Unknown or failed observations preserve prior state. If the actual name differs from `expected`, automatic naming is disabled; the manual name remains while observed projects still update. An occupied target name is refused, never merged. Reattachment uses stored startup origin.

`tmux.windows.order` defaults to `hierarchy`. Automatic workspaces sort real session links by the canonical directory of each window’s selected live pane. Compare components from the root down, parents first, hidden names first, then case-folded text with literal spelling as the tie-breaker. Equal paths keep native relative order. The existing base index and renumber setting apply. `manual` preserves native order and groups consecutive runs only. Grouped tmux sessions and sessions with duplicate links to one window keep their own order.

A project boundary is the deepest Git worktree or configured root. Each contiguous run of a location gets a heading before the window numbers and markers, including single leaves. A project heading also introduces its subdirectories. Each heading targets its first native index. A single window omits its index. Exact duplicate names disappear and equal basenames use distinct path suffixes. Session-local `@dots-workspace-solo-*`, `@dots-workspace-group-*` and `@dots-workspace-groups` describe the layout independently of picker membership and session numbering. Directory, active pane, link and window changes refresh the layout. A stale index, window ID or pane ID falls back to the ordinary list.

`colors.tmux.windows.project.{active,inactive}`, `colors.tmux.windows.submodule.{active,inactive}` and `colors.tmux.windows.directory.{active,inactive}` style the respective headings. The direct Git superproject has a separate heading even without a window. It takes `colors.tmux.windows.project.parent` when the child is active. Inactive window numbers default to bold, undimmed `dark_foreground`. The parent foreground uses `palette.sky` with the active project foreground as fallback. The related Git status icon and name use `colors.tmux.git.child.name.fg` (`palette.sapphire` with cyan fallback). The widget suppresses local and remote branch names on related submodules, preserving operation state, divergence and file counts. Native Git removes its host field when the workspace supplies the symbol. The widget measures the full visible list and right-side fields in cells, then places the active branch, metrics and optional relatives in priority order. CLI layouts and JSON remain independent of these placement decisions.

`tmux.tabs.digits`, `tmux.session.digits` and `tmux.windows.digits` default to `decimal`. `tmux.indicators.subagents.digits` defaults to `mono`. Each independently accepts the [number presets](configuration.md#choose-number-styles). Roman replaces whole values 1–10 and tally replaces 1–5. Other values retain decimal digits for those two presets. All other presets translate individual digits. The translation applies only to displayed numbers, including every count placeholder. Numeric identifiers, navigation, alert events and machine output retain their existing representations.

The browser associates managed sessions from their live `projects` snapshot, including Git roots outside configured discovery paths; zero or multiple roots remain generic. Unmanaged legacy `@dots-termux-default=1` sessions remain generic until explicitly adopted. Other unmanaged sessions prefer a matching session-local `@dots-project-root`, then the deepest project containing `session_path`, then a single distinct project among current panes. Names alone do not classify sessions. All popup actions retain native tmux IDs and preview data retains full unique names independently of display clipping.

The shared selector optionally carries a validated numeric `index` (or `None`
when no row matches) and query in `SelectionEvent`, and can restore focus using
FZF's inert filter ordering. Existing navigation callers keep their original
contract unless they opt in. Labels and previews cannot supply executable actions.

## Implemented Theme Data Boundary

The [theme format and selection rules](themes.md) use a deliberately restricted palette TOML string/table format. Runtime selection uses per-user immutable generations with legacy read-only fallback.
Family IDs permit internal hyphens, flavors do not, and native color names preserve
case/underscores. Metadata can override semantic mappings in `[roles.FLAVOR]`.
The sole dynamic `source = "pywal16"` imports validated colors.sh literals; it is
not an arbitrary source callback. Schema-1 published JSON includes additive resolved
hex `roles`; the Neovim reader still accepts earlier Catppuccin snapshots without it.

### Theme color records

The ordered list begins with `accent selection muted background dark_background
darker_background lighter_background foreground dark_foreground light_foreground
bright_foreground red yellow orange green cyan blue magenta brown bright_red
bright_yellow bright_green bright_cyan bright_blue bright_magenta cursor
selection_foreground selection_background error warning info hint` and
`color0` through `color15` in numeric order. Append custom shared hex colors,
then native colors, each in declaration order. Do not repeat a synthesized
copy of a shared-only palette. Pywal uses the dynamic source adapter.

Shortcut `--array` is a JSON list of records with string fields `theme` (full ID),
`source` (`shared` or `native`), `name`, `format` and `value`. A key filter retains
both sources. `--all` concatenates flavors in name order. Validate all requested
rows before writing any output. Scalar shortcut queries and `--raw` prefer
native values. The [format contract](themes.md#color-formats-and-exports)
uses sRGB, D65 Lab/LCh, degrees and up to two decimal places without trailing
zeros. Achromatic hue and signed zero normalize to zero. JSON encodes actual
ESC as a control escape and preserves literal backslashes.

### Implemented shell color array projection

Bash/Zsh initialization projects native palette colors plus resolved Dots template colors into named associative arrays. Resolved Dots values take precedence; mode metadata is excluded. Variable ownership, reserved names, supported fields and compatibility behavior are defined by the [shell color API](themes.md#shell-and-neovim-behavior). Fish adds a scalar per format. The native palette JSON and existing Fish hex variables remain available.

Interactive shell initialization supplies `esc`/`ESC` as the single escape character (`0x1B`) alongside `rst`/`RST` as `ESC[0m`, independently of theme and named-color switches. Generated Bash/Zsh theme initialization supplies the same scalars and reserves `esc` against direct color-array collisions. Scope and native spellings follow the [shell environment contract](shell-environment.md#variables-and-diagnostics); these are runtime values, not configuration settings or `dots env` query fields.

### Shared syntax template colors

Both template renderers expose derived `git_added_tmtheme`, `git_deleted_tmtheme` and `git_modified_tmtheme` values from the resolved Git foreground roles. Hex colors pass through; `reset` becomes the resolved theme foreground because tmTheme foreground properties require a concrete RGB color. These are template-only tokens, not new palette fields or exported Git roles. The existing Git tokens retain their meanings. See [the shared syntax template](themes.md).

Both renderers also expose the template-only identity tokens `theme_id` (the generation's theme identity), `theme_family` (`family` from `theme.toml`, defaulting to the identity) and `theme_flavor` (`flavor` from `theme.toml`, defaulting to `default`). They are text, not colors, and add no palette fields. See [Rainmeter](themes.md#rainmeter-on-windows).

### Compiled Bat inputs

Publication and inactive setup use a separate fingerprint combining theme inputs
with Bat's executable identity/version, logical and resolved configuration paths,
and relative custom syntax names/content hashes. Source discovery uses Bat's
native `--config-dir`, honoring `BAT_CONFIG_DIR` independently of
`BAT_CONFIG_PATH`. Recursive `.sublime-syntax` inputs are captured as bounded
ordinary file snapshots alongside the generated Dots theme before compilation;
link cycles, broken inputs and preparation drift are refused before activation.
Bat's absence is an explicit fingerprint state and remains supported. The
shell-initialization fingerprint excludes syntax discovery and compiler queries.
See [custom Bat syntaxes](themes.md#custom-bat-syntaxes) for limits and refresh
behavior. Existing cache/export paths and the palette schema are unchanged.

## Implemented Inventory Catalog Boundary

The `${PREFIX}` destination token resolves only on Termux, from the explicit `PREFIX` environment variable. Unset/empty values and other platforms are unmapped; relative, filesystem-root, parent-traversal and control-containing values are invalid. Suffixes use the existing traversal-free relative-path contract. The shared mapping editor converts absolute paths beneath this prefix into the token. This adds no arbitrary environment interpolation and changes no catalog/receipt schema; see [destination rules](files.md#ownership-and-formats).

The [file catalog](files.md#ownership-and-formats) joins the schema-2/3 core `.dots/files.json` registry (qualified IDs and platforms), schema-2 `.dots/sources.json` source ownership, and schema-1 profile implementation arrays. A registry entry without a profile mapping never installs. Legacy schema-1 catalogs remain readable. Public command JSON and transaction journals retain schema 1. A managed directory owns its descendants. An explicit generated theme mapping can place a connector below a verified managed directory. Catalog inspection and tracking are distinct from the managed operation routes. Installation, linking, copying, adoption and undo use the shared file transaction engine; linking is the default and copying is explicit.

Schema 3 contains exactly `schema`, `resources` and `renames`. Resource rows keep the schema-2 shape. `renames` maps reserved qualified historical IDs directly to current registered IDs with the same owner; cycles, chains and occupied keys are invalid. Effective renames upgrade schema 2 transactionally and flatten prior history. Unchanged reads/edits retain schema 2. Receipt readers resolve historical IDs, while CLI selectors and profile mapping/replacement fields require current IDs. See [rename behavior](files.md#file-id-renames).

Mapping-result JSON remains schema 1. A rename adds an item with `status: rename`, `old_id`, `new_id`, current `id`, affected `profiles`, `metadata` paths and nullable `receipt` path. Combined edits also include the ordinary mapping/live items. Ordinary non-rename items retain their existing fields.

## Implemented location and operation data

Catalog resources accept optional boolean `enabled` (default true). False is a
profile-local stash: the record/source remains, while active target claims,
replacement precedence and installation exclude it. Existing mappings and unknown
metadata survive `files edit`; `files track --update` preserves optional metadata
including disabled state and extension metadata. Profile rows store one target. The core registry can restrict an ID to specific platforms. A new flat mapping inherits its source owner's eligibility. Older schema-1 catalog target maps remain readable.

Mapping operations preserve the installation receipt's first-install baseline.
An intentionally unlinked owned target uses `after: null` while retaining its
original `before`, backup transaction and index. Reinstall/restore can then create
the link without mistaking that absence for drift. Uninstall may restore the
original pre-install object. New live destinations are recorded with their own
baseline. Catalog-only edits do not create installation receipts.

The [catalog/location formats](files.md) are the bounded JSON schema-1 model under decision 0010. Per-repository `.dots/file-locations.json` describes platform-specific roots/exact paths, import destinations and exclusions. Existing catalog claims win over adoption; owner ambiguity and duplicate destinations are errors. Profile `settings.files.backup` is a boolean; legacy `dots/files.json` supplies a schema-1 fallback. CLI backup flags override both. Journals and snapshots have schema 1 and transaction IDs, object identities/hashes, phases and prior catalog/link metadata. They are machine state, not desired-state manifests. No arbitrary environment interpolation, hooks or private-source initialization is added.

The catalog's `files check` operation removes only approved absent-source entries
through the same journal model. It adds no catalog fields; unrelated record data,
replacement declarations and installation receipts are preserved. Its versioned
inspection/result JSON is documented in [files](files.md#check-missing-sources).

A `files rm` or `files remove` preview reports `status: "remove-mapping"` and a reason when the selected mapping is replaced or its repository source has been deleted. The surviving resource retains its declared replacement precedence. Removal from a child profile uses the normal inheritance rules.

The `files relink`, `files prune` and `files sync` JSON reports identify the action, active profile, platform, status, counts and items. Preview is the default. An applied batch includes its transaction ID for `files undo`. [Profile maintenance](files.md#relink-and-prune-the-active-profile)

`files list` and its `files ls` alias share the schema-1 catalog and the redirected four-column TSV format. Both default to ID order for these interfaces. The selected profile’s `files.list_view` and `files.group_by_status` settings apply to the human report. An explicit view or sort overrides its corresponding preference. [List views](files.md#list-views)

`files repair` uses the resolved registry/profile catalog plus existing schema-1 transaction journals and installation receipts without migrating historical data. It preserves first-install `before`/`backup`/`index` values and updates `after` for repaired destinations in the same transaction, including explicitly approved same-resource drift. Newly repaired destinations receive a pre-repair baseline; correct pre-existing links remain unowned. Receipt evidence takes precedence over transaction evidence, which uses only the latest completed operation at the destination. `replacement_unavailable` alone is informational; only actual conflicting catalog claims block repair. Interactive issue/action identities and queued decisions stay internal and introduce no new catalog, receipt or JSON fields. The schema-1 command result is specified in [repair results](files.md#repair-managed-destinations).

Anodize presentation options and LOGO1/LOGO2 precedence are defined by the [logo contract](anodize.md#terminal-logo). The `base` layout selects exact LOGO1; data schemas and recipe bytes do not change.

## Implemented Anodize recipe

`themes/ID/anodize.json` is a schema-1 authoring document. [Its recipe contract](anodize.md#recipe-and-ownership) owns baseline colors, absolute adjustments, overrides, generation options, source references and local generated-file receipts. Generated `colors.toml` uses the existing flat-theme contract. New `normal` baselines carry named white, black, orange and brown alongside the sixteen ANSI slots. Rendering supplies success from green after applying overrides. An explicit success value takes precedence.

### Patina image results

The `--all-themes --yes --dry-run --json` plan has `schema: 1` and `status: "preview"`. It reports the source, destination pattern, encoder settings, `theme_count`, compatible `styles`, `total` image count and an ordered `outputs` array. Each row contains the theme `id`, `style`, `target` and `status`. Rows start as `planned`. A destination that fails preflight has status `failed` and an `error`. Paths reflect current occupancy. Each approved batch save takes the first available numbered name when a collision occurs.

Patina's schema-1 JSON result reports `source`, `width`, `height`, `style`, `target` and `status`. Alloy, harmonize and natural report effective `harmony` and integer `strength` (defaults `auto` and 100). Gradient and duotone report `strength` and the ordered array of resolved stop names in `stops`, including automatic selections. The default style is `alloy`. A theme supplies `id`. A reference image supplies `palette_image`, `mode` and boolean `light`. A completed save includes `transaction`. `format` reports the canonical encoder name (`jpeg` and `tiff` include their extension aliases). Lossy encoders report effective `quality`, and lossless WebP reports `lossless: true`. A temporary theme variant reports `mode` and `light`. Comparison sheets add `comparison` (`styles` or `modes`) and ordered `panels` starting with the original. The reported dimensions describe the saved image or sheet. See [Patina](anodize.md#patina) for naming, collision and preview behavior.

## Implemented shell path variables

The native shell initialization [environment contract](shell-init.md#environment-and-execution) owns the checkout-derived `DOTS`, `SHELLS`, binary/script/config/secrets paths and shell-directory aliases. The resolved startup file or native loader determines the checkout; initialization replaces inherited Dots path values. Custom overrides can be applied after initialization.

## Implemented theme palette and command metadata

Themes may provide `colors.toml`, `palette.toml`, or both. Palette-only themes are
queryable without resolved application roles; activation requires resolvable
background and foreground and applies existing semantic defaults. With both files,
`colors.toml` wins for application colors; native queries retain `palette.toml`.
Existing `family`, `flavor`, `default_flavor`, and `[roles]` metadata drive grouping
and resolution. A sole flavor is the implicit default; ambiguous families require
a flavor. `logo.txt` is optional usage artwork, not executable input. The exact
implemented contract is in [shared themes](themes.md#unified-commands-and-family-shortcuts).

Generated command generations contain `names` (one actual executable basename per line) and `map.tsv` (one `executable<TAB>theme` pair per line, sorted by executable, with no header). Both columns use validated theme identifiers; mappings include unchanged names as identity pairs. Wrappers forward to the original theme, so the suffix changes neither family metadata nor explicit theme routes. The manifest and fingerprint cover both files, wrappers and existing completion artifacts. Old generations without `map.tsv` retain identity completion and remain valid for guarded replacement. Missing or modified manifest-covered files still trigger drift refusal.

The shared allocator first reserves canonical theme names and Dots action names. Available canonical names are retained; external PATH collisions try exactly `name-theme`, then skip if it is also occupied or reserved by another canonical theme. Verified current generated command directories are excluded from executable probes. Naming is recomputed during publication, not shell startup; PATH changes alone do not immediately rename published commands. Windows lookup is case-insensitive and includes PATHEXT plus `.ps1`; POSIX lookup requires executable files. Parent-shell aliases and functions are not inspected. No command-name override setting is introduced.

## Dots shell environment

Dots shell settings are literal data. Their profile fields, legacy data-only config.env grammar, override precedence, variable ownership and diagnostic JSON are defined in [the shell environment contract](shell-environment.md). Theme defaults are settings; active selections remain published state.

## Implemented file-style overlays

The literal TOML style fields, precedence and exported schema are specified in
[file colors](file-colors.md). These are implemented theme inputs. `use` inherits a named type style; colors
resolve per theme, and explicit false attributes override inherited true values.

## Implemented checkout installation boundary

The default Files catalog input limit is 4 MiB. The transaction store reads its own schema-1 journals and retained backup manifests at the size written, including large file or font operations. Apply checks every historical journal for unfinished work under the state lock, releasing each operation list before reading the next journal.

Native Windows transaction operations may carry an optional `payload_suffix`
field: empty, `.exe`, `.com`, `.bat`, or `.cmd`. Payload readers validate this
closed set before deriving `<index>-before<suffix>` or `<index>-after<suffix>`.
Absent fields retain the original unsuffixed journal layout. This additive
schema-1 field preserves Windows filename-derived executable mode bits without
changing existing object digests or rewriting historical receipts. New retained
Bak payload names likewise append the executable suffix after `.bak`; the
catalog's explicit payload path remains authoritative.

The bounded [file catalog](files.md) drives [checkout installation](installation.md). Each selected profile supplies a single `target`; only legacy schema-1 catalog inputs use `targets` overrides. Native Windows tokens and the installation receipt are documented in those references. `.gitignore` is not a desired-state manifest.

The implemented catalog schema is unchanged by the consolidated Git layout.
For the fixed `dots:git` directory resource whose entry point includes
`gitplatform`, install/link and live mapping apply/restore additionally plan the
bounded platform selector. It is an installation companion, not an independently
claimable nested catalog target. See [managed Git selection](files.md#consolidated-git-platform-selector).

## Implemented Windows catalog destination token

Windows `${POWERSHELL_PROFILE}` identifies the current user's all-hosts
`profile.ps1`. `${POWERSHELL_MODULES}/NAME` resolves the relative suffix
under `Modules` beside that profile. An empty module suffix is invalid. With
no discovered profile, the destination is unmapped. The canonical
`dots:powershell-profile` and `dots:powershell-module` templates expand once
per distinct discovered host path during setup and live mapping operations.
Each destination has its own receipt entry and drift check.

For `${APP_CONFIG:bat}` on Windows the explicit `DOTS_APP_BAT_CONFIG` wins.
Otherwise Dots uses a custom `BAT_CONFIG_DIR` or `%APPDATA%/bat`. Scoop's
`apps/bat/current` under a recognized Scoop root and the legacy checkout
source are excluded from that fallback. See [Windows setup](installation.md#windows-powershell-module-and-bat).

For Yazi on Windows, the connector uses the first configured value of `DOTS_APP_YAZI_CONFIG` and `YAZI_CONFIG_HOME`, then falls back to `%APPDATA%\yazi\config`. Windows shell startup supplies `YAZI_CONFIG_HOME` only when a profile declares it and preserves an inherited override.

The existing bounded file catalog accepts `${APP_CONFIG:app}` with an optional relative suffix. On Windows, `files/app_paths.py` resolves the named application's directory and explicit `DOTS_APP_<APP>_CONFIG` override; unsupported or ambiguous locations yield an unmapped target. On other platforms the token is inapplicable. The Windows profile supplies its native destination independently of POSIX profiles. App-specific destinations do not redefine `${CONFIG}` globally. See [Windows app destinations](powershell.md#windows-app-destinations).

The implemented eza theme connector resolves `DOTS_APP_EZA_CONFIG` before `EZA_CONFIG_DIR` and the platform default; the authoritative [destination and template contract](themes.md#eza) defines validation and override precedence.

The [Leaf contract](themes.md#leaf) defines its two generated connectors, semantic base/badge tokens, override precedence and shared validated destination resolution. Windows `${APP_CONFIG:leaf}` is unmapped without APPDATA unless explicitly overridden.

The generated `pywal.json` contains `special.background`, `special.foreground`, `special.cursor`, and `colors.color0` through `colors.color15` as six-digit hex colors. Pywal consumes the committed scheme through the profile's plugin selection. [Template and import contract](themes.md#pywal-template-export)

## Generated theme file inspection

`dots theme files list|info|check --json` emits schema 1 with `platform`, `generation`, `artifacts`, `findings` and `healthy`. The generation contains `status` (`available`, `absent`, `unavailable`), generation `id`, published `theme`, stable `path` and nullable `resolved_path`. Session selection overrides do not replace the published identity. No new persistent state or source manifest is written.

Artifact records are sorted by generation-relative `id` and contain `kind` (`file` or aggregate `cache`), observed `status`, `required`, stable `path`, `resolved_path`, `source`, `consumers` and `connections`. Source records contain `kind` (`bundled-override`, `personal-template`, `default-template`, `derived`, `generated`, `unknown`), nullable `path`, nullable parent `artifact`, and `basis: current-resolution`. This describes the next refresh's current source selection, never verified historical provenance. Current template outputs and fixed required artifacts may appear with missing status.

Consumer records contain `app`, `kind` (`environment`, `include`, `plugin`), `description` and `activation: unverified`. Connection records contain `app`, parent `artifact`, configured `target`, `resolved_target` (actual destination location after resolving parent directory links), literal `link_target`, `expected` stable source, `status`, `eligible`, `origin` (`fixed` or `transaction`) and nullable `reason`. Paths are absolute except the literal link value, which can be relative. Unavailable destinations use nulls. Directory connectors are associated with each listed derived child.

Findings contain a nullable artifact ID and `message`. `healthy` is false for an absent/unsafe publication, an app filter with no matching artifacts, applicable findings or unhealthy eligible connections; `--app` scopes health to matching artifacts and that app's connections while retaining global inspection failures. `info --json` restricts `artifacts` to the requested file; health/findings still describe the full captured inspection. Human statuses and discovery limits are defined in [themes](themes.md#generated-theme-files).

Successful inspection returns 0 even if it describes problems; `check` returns 1 when `healthy` is false. Invalid operands, unavailable content or paths return 1; parser/usage errors return 2; Ctrl-C cancellation returns 130. Interactive Exit succeeds. File IDs are literal, generation-relative paths without traversal, absolute paths, backslashes or internal journal paths. Completion omits control-bearing names. `path` prints exactly one path plus newline. `show --raw` and redirected regular-file `show` preserve accepted text bytes without a header or appended newline. JSON and scalar/raw output bypass decoration regardless of global settings.

Theme-file connection and consumer records also carry an additive `verification` object: `status` (`matches`, `configured`, `different`, `stale`, `not-configured`, `unknown`), `basis` (`environment`, `configuration`, `installed-content`, `unsupported`), display `summary`, concise `reason`, checked `paths`, and nullable `automation` (`enabled`, `disabled`, `unknown`). Existing consumer `activation: unverified` remains accurate for runtime loading and compatible with earlier readers. Verification data contains no unrelated environment/configuration values.

The response adds `consumer_checks` (true only for explicit `check --consumers`) and `consumer_findings` records containing `app`, `artifact`, `status` and `reason`. Default `healthy` retains its file/link meaning; with `--consumers`, relevant confirmed consumer differences or stale evidence also make it false. Unknown or disabled-plugin results do not fail the check. `info --json` reports consumer evidence only for its selected artifact, while its existing file/link health remains the captured inventory result. `--app` scopes consumer findings without removing other consumers from shared-artifact details.

Directory `show` returns a bounded human/plain listing rather than file bytes. `--source` falls back explicitly to that listing only when the artifact is a directory without an editable source. Directory `--raw` returns an error. Syntax highlighting is terminal-only and never changes scalar paths, JSON or regular-file raw/redirected bytes.

## Profile and expanded environment contracts

Profile schema 1 uses `id`, optional `description`, `alias`, `extends`, `environment`,
`path`, `replaces_commands`, `settings` and `files`; definitions and precedence are specified in
[profiles](profiles.md#definitions-and-inheritance). Profile mappings retain resource and replacement IDs. The internal source flag `bundled`
marks resources that no longer need optional-source acquisition.

Profile `settings` maps registered shell names to validated strings and `files.backup` to a boolean. Profile `files` accepts an ordered array with local IDs, rooted source paths and one target per row. The catalog qualifies IDs using source ownership. `${PROFILE}` resolves at the declaring layer, `${DOTS}` at the checkout, and `${THEME}` at the native state directory’s stable `current/theme` pointer. A child overrides individual qualified IDs in their inherited positions and appends new IDs in declaration order. Platform restrictions and historical IDs live in the core registry. Hand-written flat rows can introduce new IDs. The shipped `theme:yazi` mapping declares `${THEME}/yazi` with strategy `directory-link`. The two generated files remain individually inspectable with `dots theme files`. Legacy grouped manifests retain whole-owner array inheritance. See [file mappings](files.md#ownership-and-formats).

Preference schema 3 uses one `config.json` per layer. The shared groups are `settings`, `colors` and `icons`. Top-level application objects group their fields under `settings`, `formatting`, `colors` and `icons`. For a supported application, `ID.icon` holds its shared glyph and `ID.colors.FIELD` sets the glyph style. FZF uses `fzf.colors.icon.FIELD` for every glyph style field because its native slots already own the direct color names. Renderer objects own the supported per-application overrides in their `icons` and `colors.icons` groups. See [application identities](configuration.md#application-identities) for the public key forms. A missing profile override inherits from the parent, then from shared defaults. An empty unified document remains authoritative over older declarations in the same layer. The structural profile manifest owns environment declarations and file mappings. Native application adapters retain their own files. Schema 1 and mixed-layout resolution, preview, migration and undo are described in [preference files and appearance import](configuration.md#preference-files-and-appearance-import).

Environment JSON remains version 1 with `values.NAME.value` and `source`, adding
`group`, inherited-match status, sensitivity, defaults and PATH contribution
metadata where applicable. Full reports also include `platform`, `profile` and
`path`. Named queries retain the version/values envelope. Private values are
redacted in every format. See [environment reporting](profiles.md#environment-reporting).

### Named overrides

`profiles/<platform>/.overrides/<name>/profile.json` is a bounded UTF-8 object
with integer `schema` 1, exact `id` (`platform@name`), optional printable
`description` of up to 240 characters, optional literal `environment` object
and optional flat `files` array. Duplicate fields, structural declarations and
legacy file groups are invalid here. New definitions start with an empty
schema-3 `config.json`. Applied after the detected platform, distro and
inherited layers, each key or qualified resource replaces just that entry.
`${PROFILE}` in a named mapping is the detected leaf directory.
Explicit runtime environment values retain precedence over defaults.

The selection is one ASCII ID with a trailing newline in
`<native Dots state>/profiles/<checkout key>/<platform>`. The checkout key is
the lowercase SHA-256 hex digest of the filesystem-encoded, normalized-case
resolved checkout path. Absence selects the detected layers alone. The
output-only `DOTS_PROFILE_OVERRIDE` identifies a loaded override. The
`DOTS_PROFILE` and `DOTS_PROFILE_LAYERS` exports keep structural IDs.
The current summary adds `override` and `override_layer` when selected,
plus `loaded_override` and `reload_required` for the invoking shell.
Mutation JSON reports `schema`, `action`, `platform`, `profile`, `status`,
`path`, `changes` and, on a committed change, `transaction`.
[Workflows](profiles.md#named-overrides)

## Profile diagnostics and startup events

Existing bare profile JSON fields remain available. Selected-profile views add
`inspection_only` and retain actual facts under `detected`; foreign runtime facts
are not inferred. New collection views use version 1 with `rows` or `checks`.
Debug JSON uses version 1; startup contains `mode`, `shell`, `runs`, `summary`,
and an execution exit code. Unknown durations are null, source-entry timestamps
are identified as observer timestamps, and inclusive durations overlap. Private
values and forwarded command arguments are excluded. Startup manifests now carry
input metadata and original module identities for read-only cache inspection.
Native adapters have an inert metadata sidecar with an adapter digest.
See [the diagnostic contract](debug.md#output-and-self-tests).

### Detailed trace additions

Debug version-1 reports retain existing fields and add stable event `id`/`parent_id`, optional `self_ms`/`precision`, per-run `changes`, capture `detail`, `initial_path`/`final_path`, and adapter `capabilities`. Changes carry category, name, action, source/line, observation endpoint, process, offset and attribution precision. Selected variable values are bounded native representations; sensitive and non-scalar values are omitted. PATH reports retain ordered rows and add `raw_path`, provenance and history. `DOTS_DEBUG_RECORD=path` opts into native session recording; `DOTS_DEBUG_SESSION` points to its private temporary metadata file. Neither is a globally installed default. Recording start/stop code is an undecorated interface. Compiled startup manifests add `source_map` entries mapping generated line ranges to authored files/lines; they remain inert data.

## Canonical platform file identities

The source IDs `termux` and `windows` replace `androidots` and `windots`. Current selectors and `--with-source` reject the old names with replacement hints. Internal readers canonicalize legacy source/catalog identities, replacement references and installation entry IDs before matching. Duplicate old/new declarations for the same owner are errors. Raw receipt guards, original backup pointers and historical journals remain unchanged. Read-only inspection and no-op installation do not rewrite receipts. Authorized mutations write canonical entry IDs through the existing transaction engine, and undo restores the original receipt data.

`DOTRUBY` and `RUBYCOMP` are retired, reserved profile declaration names and absent from `dots env` and its completion, including when inherited hook metadata mentions them. Native initialization clears inherited exports and obsolete completion paths as described in [shell environment](shell-environment.md#retired-ruby-environment).

## Wiki contracts

`.dots/wiki.json` schema 1 declares `checkout`, `clone_url`, `web_url`, `source_url`, `source_branch`, `exclude_docs`, and ordered `pages` with stable `id`, `title`, `section` and either `source` or `generated: commands`. Page IDs are portable ASCII filename stems, case-insensitively unique, with `AGENTS` reserved and `Home` required; CLI selection is exact. `DOTS_WIKI_DIR` overrides the checkout path; it is observed by `dots env` when inherited, not exported during initialization.

The wiki inventory `.dots-wiki.json` schema 1 records relative source `inputs` and managed `outputs` SHA-256 hashes. Source hashes use UTF-8 bytes with CRLF pairs converted to LF. Output hashes cover the generated LF bytes. Builds guard the exact working files and retain their original bytes in backups. It has no timestamps or volatile commit labels. Unknown wiki files remain outside generation ownership. Wiki JSON results use schema 1 with action-specific fields; raw page bytes, paths, URLs and completion remain undecorated. Git status adds `kind: wiki` to the companion root; info adds a `companions` list. Existing submodule schemas and pointer semantics remain unchanged.

## Keybinding records

`dots keys --json` uses version 1 with `rows` and `coverage`. Records retain `app`, `mode`, raw `key` (string or sequence), readable `display`, action identifier, `description`/`description_source`, `evidence` (`live` or `configured`), nullable source/line, known-default flag, optional scope/layer, and status. Live matches shadow configured evidence; separate modes remain distinct. Coverage reports counts, live availability and limitations. Display normalization never replaces raw notation. Bundled Yazi/Codex defaults use `evidence: configured` and `default: true`. Yazi table replacement can shadow an entire context; Codex remaps shadow all default alternatives for the same context/action. Explicit Codex unbinding uses `key: []`, `display: Unbound`, `default: false` and `status: disabled`; the version-1 field shape is unchanged. Codex raw chord strings remain intact, with resolved leader/sequence labels in `display`. Provider-specific static precedence does not establish live activation. Private bridge transport is bounded native metadata or JSON; it is not a command-execution interface.

Personal Zsh keyboard preferences are executable configuration in `shells/zsh/keys.zsh`, outside the shared literal settings schema. The environment registry attributes `KEYTIMEOUT` and `VI_MODE_SET_CURSOR` to that file. Plugin settings and lifecycle precedence are documented in the [Zsh keyboard reference](../shells/zsh/README.md#personal-keybindings-and-history-search).

The private tmux shortcut passes `DOTS_KEYS_TARGET_PANE` for the originating pane and `DOTS_KEYS_TARGET_CLIENT` for the invoking client. Interactive Keys pickers use the launcher's verified `DOTS_MENU_CONTEXT` when supplied. Otherwise an explicit client requires a matching pane and session. The picker revalidates the client identity and dimensions on each opening. A missing or stale explicit target fails the request. The earlier pane-only shortcut uses the attached client's dimensions without guaranteeing ownership among multiple clients. These values are transient. Printed and JSON queries ignore popup targeting.

An existing Zsh caller snapshot
wins, and configured-only queries skip IPC. Successful IPC maps use the existing
`live` evidence and merge rules; unavailable or ambiguous capture adds coverage
notes without changing the version-1 schema. The client waits at most one second
for transport and the worker has a two-second lifetime. Frames contain the
existing NUL-delimited shell snapshot with a 16 MiB limit. Runtime discovery is
limited to 256 entries and 16 matching responders; unsafe directories, stale
processes and malformed data are refused. See [live capture](keys.md#live-zsh-bindings-from-the-tmux-shortcut).

## Yazi plugin configuration

Yazi component settings live in the setup table in `config/yazi/init.lua`; the [plugin README](../config/yazi/plugins/dots.yazi/README.md) owns their complete interface. `githead.hide_in_tmux` is a boolean defaulting to `false`. When true, a nonempty `TMUX` environment variable at setup suppresses both Githead getters and their refresh queries, while per-file Git indicators remain active. The personal configuration enables it. Theme refreshes preserve the setup decision; changing the option or launch environment requires restarting Yazi.

### Less style environment

The shared application registry defaults `LESS` to `--mouse`. When that default is selected, the environment adapters prepend it to nonempty inherited options unless an existing `--mouse` or `--MOUSE` token is present (including an `=` argument). Existing option text is retained literally, and repeated initialization does not duplicate the mouse token. A different profile default retains ordinary environment precedence. The Python resolver and cached Bash/Zsh, Fish and PowerShell adapters use the same rule; no pager probe runs at startup. See [less mouse support](shell-environment.md#global-less-mouse-support) for activation and terminal requirements.

Interactive theme integration exports `LESS_TERMCAP_so` as an SGR reset plus truecolor foreground/background and `LESS_TERMCAP_se` as `ESC[0m`. The internal exported `_DOTS_LESS_STYLE` stores the last managed start sequence; ownership requires both the current start and reset to match. Explicit values are preserved, including empty overrides. Bash/Zsh initializers retain private foreground/background hex values independently of optional named shortcuts; native `shell.tsv` snapshots include the resolved semantic color records. Missing older records fall back to background. Existing snapshot record grammar and raw/JSON palette schemas are unchanged. See [less colors](shell-environment.md#global-less-colors) for policy and platform limits.

The separate `dots:less` catalog resource owns `config/less/lesskey`, linked to `${CONFIG}/lesskey` on POSIX and `${HOME}/_lesskey` on native Windows. On less 702+, its version-guarded `LESS` definition expands inherited option text, appends a space to terminate a trailing long flag, appends `The separate `dots:less` catalog resource owns `config/less/lesskey`, linked to `${CONFIG}/lesskey` on POSIX and `${HOME}/_lesskey` on native Windows. On less 702+, its version-guarded `LESS` definition expands inherited option text,  to terminate a string argument, then explicitly enables `vmove,click` through `--emouse`. This launch-time policy takes precedence over inherited mouse-feature choices while retaining other options and reverse scrolling; command-line options remain later overrides. The shell environment itself is unchanged. Older versions retain shell defaults, and explicit less configuration bypasses remain effective. Theme publication does not generate or replace this resource.

## Bundled application integration

For the [application report views](presentation.md#application-reports), color precedence is an explicit application `--color` flag, then `DOTS_COLOR` (including a Dots prefix flag), then pkgs' configured `color`, then `auto`. Automatic color requires a non-dumb destination terminal and empty/unset `NO_COLOR`; explicit `always` overrides `NO_COLOR`. Icons independently follow `DOTS_ICONS`. The private reader sets `DOTS_MENU_CAPTURE=1` only in its capture child to request a human layout despite redirected streams; it supplies resolved presentation settings and the available `COLUMNS`/`LINES`. Data modes bypass this context and all decoration. This marker is internal transport, not a public CLI option. Ordinary redirected report formats remain unchanged. Application pickers keep their existing policies; first-party help follows the [shared help contract](presentation.md#help-syntax-and-tagline).

`plugins/manifest.json` is a schema-1 source-provenance document with an `imports` object keyed by application name, recording original repository, commit, version, imported file count and excluded Git/machine-local state. It contains no live machine state and does not select external checkout paths.

Bundled command/completion/manual entries use the existing schema-1 installation receipt, with IDs `dots:NAME:command`, `dots:NAME:completion:SHELL` and `dots:NAME:manual`. There is no separate application-install ownership database. Runtime configuration and JSON formats remain application-owned; see [bundled applications](bundled-applications.md). Generated static completion metadata is private to Dots and is regenerated with the route headers from the application grammars.

## Application plugin manifest

`plugins/manifest.json` schema 1 maps plugin IDs to relative runtime, manual and Bash/Zsh/Fish completion paths, Python requirements, platform declarations and source provenance. Absolute paths, parent traversal and incomplete asset sets are invalid. The installer guards the manifest and selected files. Paths are relative to `plugins/ID`; this declaration does not execute hooks or change command grammar. Migration uses the existing schema-1 installation plan and receipt, with `retained` inventory rows for deliberately preserved legacy material.

## Termux drawer title

The [title controls](configuration.md#termux-drawer-titles) use schema 3 `termux.settings.title` and `termux.icons.title` in each preference layer. The public keys are `termux.title.*` and `icons.termux.title.*`. A profile override replaces only the specified fields. Missing fields inherit from parent profiles and shared defaults. The renderer reads these values directly. No published Termux theme is required.

The [command](commands.md#termux-drawer-title) returns the title without the drawer number or manual Android name. It removes control and directional formatting characters, collapses whitespace in labels, preserves private-use glyphs and clips to the configured character limit. Temporary overrides belong to a single attachment and context. Animation is limited to the activity preset and verified work or thinking. The adaptive tab count uses the live terminal leader criteria of `termux-sessions`.

The activity layout defaults to 96 characters with `thread_title` and `file` enabled. Each separator accepts up to 12 printable characters. `embedded_separator` separates the Ctrl+G editor from the Codex fields. The renderer prefers the configured `thread-title` over an unambiguous `thread`. A recognized Action Required activity can replace the run state. The thread ID remains an identity field. Shortening removes thread text first, then project text and leading path components.

## Codex attention state

The native Windows bridge uses the same `events.sqlite3` schema and native Dots
state-root `codex-alerts` directory, with current-user/SYSTEM protected directory
ACLs, pinned ancestors and refusal of unsafe existing state. Its private helper
supports `context`, metadata-only `pending`, and exact `ack-event --thread UUID
--event HASH`; acknowledgement revalidates event identity and expiry and removes
message content. Native process identity is PID plus creation time. Pane, thread
association and visible focus remain unknown; inherited Windows Terminal IDs
are not proof. There is no second queue, notifier or native worker. Hook/notify
recording requires the existing owned installation marker; Windows does not
chain prior notify commands or store excerpts. These helper interfaces do not
add public Dots routes or preferences.
The new private `pending`/`ack-event` interface is Windows-only. POSIX refuses
before opening SQLite, preserving noncreation even for WAL databases; existing
tmux/pane acknowledgement and event recording remain unchanged.

`codex.alerts.{regular,finished,plan_ready}` projects the checkout’s `config/tmux/codex-alerts.toml` schema 1 tables `[termux]`, `[termux.finished]` and `[termux.plan_ready]`, respectively. Each type exposes `toast.{fg,bg,position,short,bg_opacity,format}` and `vibrate.{duration,force,count}`. Native `toast_format` selects `compact` (default, event label only) or `detailed` (location and available excerpt). Duration remains independent. Legacy `codex.toast` and `codex.vibrate` keys still refer to regular alerts. Native guarded edits preserve comments and unrelated fields, support retained undo and leave the worker running. Profile overlays do not apply to these fields.

Regular and finished resolve independently. Their reset foregrounds are `warning` and `bright_green`. A missing Plan-ready foreground resolves to `yellow`. Other missing Plan-ready fields inherit the corresponding effective finished value. Unset removes a native declaration. `config explain --json` includes `inherited_from` when a field inherits from finished. Get and JSON preserve literal color references. Delivery and human previews resolve colors separately. See [toast controls](configuration.md#codex-warning-toast) for the field mapping.

Background opacity ranges from 0 to 100 percent and defaults to 100. Delivery rounds `255 * opacity / 100` to the nearest byte and prefixes that alpha to resolved RGB below 100. Opaque colors retain the six-digit argument. Vibration defaults to one forced 300 ms pulse, with duration 1–10000 ms and count 0–10. Each event starts at most one finite sequence. The worker reaps completed helper processes.

The explicit `debug alert --json` version-1 report contains the fixed test `message`, selected `alert_type` (`regular`, `finished` or `plan-ready`), native `source`, effective `settings` (`toast` and `vibrate`), `results` keyed by those tools and `exit_code`. Each result includes `status` with optional `reason` and available counters `requested`, `attempted` and `sent`. The CLI spelling `plan-ready` selects the `plan_ready` settings. API success alone cannot establish device delivery. The command never adds a queue event.

The optional [attention bridge](themes.md#codex-attention-notifications) reads event switches, unfocused-only delivery, view acknowledgement and the Termux `focus_policy` from the same TOML file. The default is `conservative`. Use `terminal` only with verified focus reporting. `toast_short = true` adds `termux-toast -s`. Polling stays at five seconds. Unsupported settings fail without notification. Both alert edges (`▏` and `▕`) use bold text on the tmux alert background. Regular uses `bright_red`, finished uses `bright_green` and Plan-ready uses `yellow`.

Explicit setup merges hooks into `${CODEX_HOME:-$HOME/.codex}/hooks.json`, edits only `notify`, `features.hooks`, `tui.notification_condition` and `tui.terminal_title` in personal TOML, and installs an owned `dots-notifications.json` record holding source paths and the previous notify argv. The final title field must be `thread-id`: either a full lowercase UUID or Codex's 32-character form containing its first 29 characters followed by `...`. The latter resolves only against a unique full ID from the queue's event and lifecycle records, including acknowledged/stopped records; the incoming event ID participates during focus-at-receipt checks. The read-only identity query is capped at 4096 distinct IDs; an unavailable, unsafe, malformed or over-limit store leaves shortened fields unmatched. Missing/ambiguous IDs do not match a pane. Published snapshots and acknowledgement retain full UUIDs; raw titles and abbreviated IDs never enter the overview. These personal files belong to a retained Store transaction, not repository tracking or automatic checkout installation.

The private runtime directory `${XDG_STATE_HOME:-$HOME/.local/state}/dots/codex-alerts/` holds an SQLite queue, per-socket advisory locks and atomic JSON snapshots. Events carry thread, turn and request identity, kind, timestamp, lifecycle phase and a bounded excerpt. Acknowledgements retain IDs and erase excerpts. Writable opens extend older queues under lock with `plan_ready`, `selected`, `visited`, `expires` and `chooser_socket`. The `agents` table tracks Codex child identities and child turn IDs. A confirmed child can receive a follow-up via `UserPromptSubmit`. When Codex skips the prompt and start hooks, `PostToolUse` can identify a new turn only for a confirmed child of the same active parent. The child turn must have a canonical UUIDv7 timestamp later than the current parent turn and every prior confirmed UUIDv7 turn for that child. It must be less than 30 minutes old and no later than receipt. The other tool signals can only refresh a running turn. Stopped turns reject replays. Activity expires after 30 minutes without a signal. The 4,096-row limit bounds registration and stop history independently, evicting the oldest inactive entries first. A private FIFO per socket wakes workers after changes. Existing IDs, claims and acknowledgements survive this upgrade. Rendering never writes runtime state.

A `complete` event needs a matching foreground thread observed after receipt. An enabled Codex chooser probe allows 300 ms for rendering. A confirmed implementation choice or a Pi or Claude Plan decision produces a yellow alert. Its owner keeps it pending across manual acknowledgement, window changes and failed probes. A confirmed dismissal or a new turn retires it. Ordinary completion in a previously selected window sets a deadline from first publication (`tmux.indicators.finished.seconds`, default 2, integer 1–60). Otherwise any attached interactive client selecting the window retires green. Selection during the initial delay still counts. A device claim is independent of viewing, serialized across workers and attempted at most once.

Socket keys include path, device and inode. Per-socket snapshots retain the observation time, `windows`, `questions` and `alert_types` (`regular` or `finished` by window). The optional `plan_ready` list identifies finished windows showing the yellow alert. The private `overview.json` schema 1 retains each server’s original timestamp, socket identity, pane and window IDs, thread identity, session IDs and creation times, attached client TTYs and tab PID/start times. Both snapshot types expire after 15 seconds. Another worker cannot extend a stale server observation. The reader rejects unsafe permissions, replaced sockets and invalid records and limits the overview to 1 MiB, 16 servers, 2048 panes per server, 64 clients and 256 tabs. Excerpts, raw titles and screen text stay out of snapshots.

Overview panes retain `state` (`idle`, `waiting` or `working`), `attention`, `question` and nullable `alert_type`. Optional `harness` defaults to `codex` and also accepts `claude` and `pi`. Optional `subagents` is an integer from 0 to 4096. Boolean flags include `active`, `thinking`, `background_wait`, `plan`, `plan_ready` and `todo`. Only a linked Codex pane may set `todo` to true. The optional Codex `editor` value is one of `normal`, `insert`, `visual`, `replace`, `command` or `terminal`. Plan applies to idle and waiting too. Plan-ready refines finished attention. Missing flags default to false and untyped attention defaults to regular. The same pane supplies the harness, triggered icon, optional suffix and count. Input outranks an implementation decision, which outranks ordinary completion, then [activity](themes.md#codex-activity-markers). Ties favor the active pane, then the lowest numeric pane ID. Unread session totals still cover every pane. Confirmed questions use `seen=2` independently of unread status.

Status matches current foreground harness panes. Their colors and edges use harness alerts. Other windows use tmux bell, activity and silence flags. The optional session list retains native warnings in other windows. The snapshot keeps the existing `working` and `finished` flags and adds optional `thinking`, `plan`, `plan_ready`, `blocked`, `claude`, `pi`, `agentsN`, `editingPID` and `editor_MODE`. The last two reflect a verified Codex Neovim editor. The pane option `@dots-codex-editor` supplies a newer mode only for the matching PID. [Indicator preferences](configuration.md#harness-icons-and-subagents) control each harness icon, per-state foreground, editor mode and count. Shared defaults are a generic dot and bare monospaced counts.

The lower snapshot marks a verified Todo launch with `:todo`. The optional `:todo_label` marks an unchanged automatic popup name. `:todo_idle` requires idle Codex with no editor, active agents, waiting, Thinking, question or attention. It changes only the glyph. See [launcher verification](safety.md#codex-attention-bridge).

Each `tmux.indicators.STATE.icon_mode` uses the [choices and defaults](configuration.md#choose-a-status-icon) for `open`, `finished`, `todo_idle`, `question`, `plan_ready`, `waiting` or `editor`. Triggered glyphs come from `icons.tmux.status` and `icons.tmux.editor`. Question and waiting also allow the earlier suffix layout. The native fallback uses the same idle Codex icons and single wait marker. The independent `copy.enabled`, `prefix.enabled` and `zoom.enabled` booleans default true. Disabled and empty mode labels render no frame. Under `tmux.indicators`, explicit Plan, Thinking and Working text wins in descending order, including empty strings. An eligible Codex spinner precedes the underlying icon. A verified wait replacement uses Waiting styling, while a suffix retains separate activity and Waiting spans. The optional `finished.text` and `formatting.tmux.indicators.finished.{before,after,spacer}` fields default to null. Ordinary attention and Plan-ready text and surrounds are independent. Previously published controls change on visual refresh.

The optional `:named` flag indicates that the winning idle Codex pane has an unambiguous `thread` or `thread-title` in its configured title layout. It carries no text or thread identity. The `thread` preset uses `status.open` when present and `status.unnamed` otherwise. Both default to `` and remain independently configurable. The shared Codex harness matches these icons. All three harnesses offer ``. Termux retains `slice` where eligible. A verified Todo idle preset selects its own check or harness independently of thread mode.

The lower-row status helper emits both `:idle` and `:plan` for a window when all foreground Codex panes are idle and a visible Plan footer matches. The `plan_idle` marker inherits the open icon, text and spacing. In both selected and background windows, the marker defaults to `magenta` with `dim=false` and `bold=false`. The published `tmux.indicators.plan.enabled` setting gates active and idle footer checks and implementation prompt detection. Upper tabs omit ordinary idle markers. Pi and Claude supply their own lifecycle and mode signals.

## Todo goal documents

The boolean [`todo.use_editor`](configuration.md#todo-editing) maps to
`apps.todo.use_editor` in the resolved controls and `todo.settings.use_editor`
in the grouped defaults. It defaults to false. Explicit `--editor` and
`--no-editor` override profile, inherited and shared values. This preference
is local to the interactive client and is excluded from portable appearance
transfers. It adds no fields to goal documents or Codex links. The UTF-8
editor buffer uses LF or CRLF. One final line terminator is removed on input.
Additional blank lines in notes are retained.

Codex views have their own schema-1 JSON envelopes with an action and route-specific data. `codex` returns `tasks` plus `all_projects` for a listing. A detail includes `task`, nullable `goal_id`, `planning`, `objective`, `steps`, `plans`, `selected_revision`, `pending` and per-field `conflicts`. An unavailable capability is distinct from a confirmed absent goal. `sync --status` reports counts, an enabled flag and the most recent worker snapshot. `conflicts` entries carry the goal UUID, thread, field, Todo and Codex values and reason. Goal exports stay at schema 2.

The SQLite index at `<Dots state root>/todo/sync/events.sqlite3` uses schema version 1 and a rollback journal. Records are keyed by backend, kind and identity. A Codex home selects its last observed backend offline. Proposals are unique by backend/thread/turn/item, with a private revision ID. Checklist snapshots have a turn and ordered steps. A promoted step uses the thread, parent UUID, turn and exact unique step text for replay detection. Bindings keep separate local and remote baselines for title, objective and status, plus native creation time when available. Title comparison includes the local alias. Conflicting fields wait for review. The native status mapping and completion gate are defined in [Todo](todo.md#plans-objectives-and-progress).

Private `progress` records in the same index use the backend and full Codex thread UUID. Each has an integer Unix timestamp `at`, a lifetime `ttl` in seconds (twice the polling interval plus five seconds) and integer pairs `[completed, total]` for `todo` and/or `steps`. Todo counts nonremoved descendants. Steps require the latest turn. With no such counts, `goal` can hold `[0, 1]` for active or `[1, 1]` for complete. Disconnected, expired, future-dated and invalid data contribute no count. The [footer](tmux.md#agent-rows) combines these values with title progress. The records are disposable and introduce no portable fields.

The labeled storage document is exactly `{"schema": 3, "goals": [...]}`. Each goal contains `id` (32 lowercase UUID hex characters), nullable `label`, nullable `alias`, nonblank `title`, `notes`, `status` (`open`, `doing`, `blocked`, `done`), `priority` (`high`, `normal`, `low`), unique string arrays `tags` and `acceptance`, nullable `due` (`YYYY-MM-DD`) and `parent` (full ID), and timezone-aware ISO timestamps `created`, `updated`, nullable `completed`, and nullable `removed`. Completed status and timestamp agree; parent references exist and form an acyclic forest. Removal preserves the other fields apart from required project-tag repair and update timestamps. Unknown schema/record fields are refused rather than discarded.

Labels and aliases match `[a-z][a-z0-9._-]{0,63}` and share one case-sensitive namespace across every record in the scope, including removed goals. Both may match on the same goal. Labels additionally forbid all-hexadecimal names and a trailing dot. UUIDs remain canonical. `@NAME` resolves only an exact alias. Bare hexadecimal text selects a UUID or unique prefix before removal-state filtering. Other valid names select an exact label or alias.

New goals receive a label from the title unless supplied explicitly. Normalize with NFKD and case folding, remove combining marks, take ASCII letter/digit runs and drop filler words and a common leading action word when possible. Keep up to three words joined by hyphens within 24 characters. Use `goal` if no words remain or prefix `goal-` for a numeric start or all-hexadecimal name. Trim to fit the first free suffix starting at `-2` on collision. The saved value is independent of later title, alias and Codex edits.

Schema 2 omits `label`. Schema 1 also omits `alias`, normalized in memory to null. Effective unrelated writes to old documents use schema 2. Creation, explicit labeling or a confirmed batch uses schema 3. Existing unassigned goals have a null label until assigned. Reads, dry runs and unchanged operations preserve stored bytes. Assigning all missing labels reserves existing names and explicit corrections first, reuses compatible aliases, then generates the remaining names in document order. Bulk assignment preserves timestamps except for required tag repairs.

`labels --json` uses schema 1 with `scope`, `action` (`labels`), `status`, `transaction`, `pending` (assignment count), `tag_repairs` (UUIDs), `review` (opaque token) and `labels` in document order. Each row contains `id`, `title`, `status`, boolean `removed`, `alias`, `label` and `source` (`saved`, `alias`, `title` or `override`). The review token covers the scope, storage digest and mapping. See [label assignment](todo.md#assign-labels-to-existing-goals).

Titles allow 256 characters, notes 32,768, tags/criteria 1,024 per item and 256 items per collection, and documents at most 10,000 goals and 4 MiB. Text excludes NUL; human displays escape control characters. JSON retains literal data through JSON escaping. Project documents contain no machine-specific scope paths.

Project mutations require a tag equal to the resolved root's basename (or anchor for a filesystem root), preserving its exact spelling. Append it when absent without changing custom tag order; replacement/clearing retains the required tag. Global tags are unrestricted by this rule. Every successful project mutation backfills all records, including completed and removed goals, in the same transaction. Schema/field shape is unchanged and reads expose stored tags without repair. Renaming a project adds the new name on its next mutation without deleting the old tag. Limits include the required tag; overflow reports the affected goal IDs and refuses the whole update. Mutation results include their normal target records, followed by any other repaired records once in document order. Only effective record changes update timestamps; missing-tag repair is an effective mutation, including for schema-1 storage, while repeat repairs are no-ops.

List/show/next JSON is `{"schema": 2, "scope": {"kind": "project|global", "root": "absolute project path or null", "path": "absolute storage path"}, "goals": [...]}`. These records keep the schema-2 fields and omit `label` regardless of storage version. Ordinary goal mutation JSON adds `action`, `status` (`complete`, `planned`, `unchanged`) and `transaction` (ID or null). `note` appends to the existing notes string, inserting enough LF characters for a blank line between nonempty values while preserving both texts. It has no separate note IDs or timestamp fields. `--dry-run` returns proposed records without writing; an unchanged operation has no transaction. Goal ordering, filters, scope rules and lifecycle semantics are defined in [todo](todo.md). `path` emits the full storage path plus newline; Markdown and brief outputs are undecorated text.

Brief exports begin with `/plan ` followed by an optional `$dots-todo-planning` reference, complete trusted interview/save/implementation instructions, exact scope, scoped command examples and the selected nonremoved subtree (including full notes, criteria and completed context). Missing skill availability does not remove the self-contained workflow. In execution mode, an explicit implementation request saves/reconciles the agreed tree and continues through the work with Todo status/note updates; a save-only request stops after saving. Interview-only mode instructions do not restart planning after approval. CLI print and popup print/copy use the same bytes; Codex's app-server receives the body in explicit Plan Mode. A selected private revision is appended only to that submission as reference data. The export is intentionally a Codex planning prompt; ordinary Markdown/JSON export contracts are unchanged.

Private Codex associations use schema 1 under `<Dots state root>/todo/codex/<sha256>.json`; the key hashes the canonical goal-storage path, NUL separator and full goal UUID. Each record stores `schema`, `scope` (canonical storage path), `goal`, `thread`, `backend`, `cwd`, nullable `submission`, and optionally `previous_thread` after replacement, a `planning` flag during handoff and an `unlinked` tombstone after detaching. A submission contains `key` (client message UUID), `state` (`sending` or `accepted`), `brief_hash` (SHA-256), and `turn` after acceptance. No prompt bodies or credentials are stored. `sending` is written before the RPC; uncertain delivery attaches without resending. Association files are bounded, validated and replaced atomically under a per-goal lock. They are machine-local integration state, not fields in portable goal JSON or a public JSON command contract.

Visual preference literals and per-key precedence are defined in [profile visual preferences](profiles.md#icons-and-semantic-colors). `preferences.json` schema 1 contains flattened icon keys, resolved color-role fields and per-consumer projections. `colors.json` includes that document under `preferences`; native Lua is serialized as data. `resources.tsv` stores matcher kind, pattern, icon token, MIME and dependency-free fallback glyph. It does not own editable icon defaults.

Shell PATH initialization places the resolved mise user shim directory after Dots-owned and active profile directories and before inherited tools when the directory exists. [Shell environment lookup and overrides](shell-environment.md#shared-tool-paths)

Generated profile variables and native maps come from `profile_environment.py`. Alias validation covers all declared profiles before assignments or config writes; aliases are not inherited. Application templates resolve after generated paths. Names, reserved-variable collision policy, immediate-directory discovery and shell representations are specified in [generated profile paths](profiles.md#generated-profile-paths).


## Visual preference resolution and publication

Visual precedence is layer-first: defaults, inherited parents, selected profile;
within a layer, general fields precede surface fields and canonical feature fields. Canonical Todo/Fonts/Wiki/Menu fields apply to both reports and selectors. Color attributes
merge separately, including explicit false. Empty icon strings override inherited
glyphs. `codex.icon` owns the glyph previously addressed as `icons.applications.codex` or `icons.navigation.codex`. Its tmux and CLI overrides inherit within their respective scopes. The supported
binding catalog governs new edits/completion; existing unsupported declarations
remain readable and removable. Explicit process settings retain their existing
precedence; this rule concerns icons/colors.

The additive `config explain` schema-1 report contains key, profile and consumer
records with app, supported, refresh, value, source and ordered declarations. Records also expose a description, canonical key and resolved color/fallback when applicable.
Schema-1 envelopes remain stable; discovered/listed key names are canonical. Old key aliases remain accepted. Scalar values retain their types and exact output. Visual mutation reports add a refresh object
containing status, available transaction/generation identities and consumer
results. A pending result must not be treated as proof of visible activation.

Generated preferences retain schema 1 and include resolved CLI preferences.
`visual.tsv` contains literal three-field tab-separated icon, color and environment
records for native shell adapters. Icon values have no controls, including tabs
or newlines. `visual.json` records the visual renderer/template fingerprint,
checkout and profile. A visual refresh clones the complete active generation,
regenerates supported visuals from its published palette, and guards source
inputs plus both publication pointers. It does not change the full-theme source
fingerprint or imply a complete source/theme rebuild. See [visual behavior](profiles.md#effective-visual-values-and-refresh).

### Typed application preferences

Schema-3 shared and profile `config.json` objects contain shared `settings`, `colors`, `icons`, and top-level application names. Inside each app the supported groups are `settings`, `formatting`, `colors` and `icons`. Shared style values and more specific app fields resolve independently in each layer. Profile declarations win over parent declarations and shared defaults. Native application files and structural manifest fields retain their owners. Namespace aliases refer to the same field and edit destination.

The key migration reads older JSON, inline settings and split TOML at their original scope. Split typed controls use the literal `[controls]` table, with `{}` for extensible maps and `{ inherit = true }` for nullable declarations. Unified schema 3 expresses these as JSON. Split schema 3 uses the JSON marker `"layout": "split"`. A profile reset removes its local override. False, zero, empty strings and empty lists retain their types. Literal map
keys use dot identifiers or JSON string bracket segments. No key or value is
shell-evaluated by the configuration controller. Validation, completion and
popup drafts share `config_values.py`; supported visual bindings remain in
`style_catalog.py`. Recognized absent fields resolve to null, unknown fields
remain errors, and application color reads apply the established layer-first
fallback. The JSON get envelope retains its `value` member, including null.

`formatting.cli.label_width` and `formatting.menu.label_width` are unions of integer `0..4096` and integer percentage strings `1%..100%`. Zero means spacing only; `label_gap` retains its nonnegative integer type and `alignment` its `left|right|center` enum. Human consumers resolve percentages against terminal or popup content cells and clamp columns/gaps to retain value space. These two formatting groups are read at invocation and do not require publication. Data output bypasses their human layout. See [shared row alignment](profiles.md#shared-row-alignment).

The published schema-1 preferences snapshot includes typed `config` data and
per-consumer `options`/`formatting` projections. Native shell adapters consume
single-line literal FZF defaults from `visual.tsv`. Neovim consumes bounded JSON
through its local bridge; tmux receives only generated formats for named owned
components. Native wttr is an explicit ownership exception: `config_wttr.py`
edits the selected native TOML with native validation and no profile overlay.
See [controls and native weather](profiles.md#application-and-formatting-controls).

The native weather string `unit_icon` accepts `default` (also used when missing), `nerdfont` or `unicode`. Its [glyph pairs](wttr.md#temperature-unit-icons) follow `units` at display time. Scalar unit queries retain °F or °C. Weather configuration JSON uses schema 1, the active profile and the selected file path. List returns a `config` map keyed by short native names, Get returns `key`, `value` and `source`, and Set reports the edit `status`, `items` and any saved `transaction`.

`formatting.menu.popup` and `colors.menu.popup` declares dedicated Dots popup position, border style and nullable native color slots in the separated typed defaults/profile preference files. The shared selector applies these after generic FZF presentation preferences; shell border defaults cannot suppress a Dots frame. Position changes retain controller-owned dimensions. FZF selectors and native tmux terminal hosts read effective settings at invocation, without publication, global tmux option changes or a second configuration store. See [popup controls](profiles.md#dots-popup-appearance) for accepted fields and defaults.

Popup `width`/`height` are string-or-integer controls: `auto`, `fit`, `fill`, integer percentages 1%–100%, or integer cells 1–10000. Both default to `auto`. Resolution uses the addressed client's viewport; explicit overrides are bounded, while inline width remains owned by its terminal. Typed explain data includes `constraints` (`type`, optional finite `choices`, `syntax`, `examples`) from the validation declarations. Choices are exhaustive only for finite enums; examples do not restrict custom syntax. Profile null/reset semantics and exact scalar get output are unchanged.

The four [Yazi tab bar controls](configuration.md#yazi-tab-bar) use
`yazi.tab_bar` in shared and profile `config.json`. The Yazi setup reads
the resolved object from the schema-1 `config get --json` response. Visibility
values are booleans, labels are a finite string choice, and width is an integer
from 0 through 4096. These settings apply at launch independently of the
published Yazi color and icon projection.

## Existing-source registration inputs

Registration retains the current core registry and profile mapping schemas. Resource IDs/platform eligibility stay central, while source, target, strategy, app and category stay in the active profile. Existing IDs retain eligibility; new IDs use matching location eligibility or the source owner. Automatic naming tries the normalized source filename within the owner, then qualifies collisions. Existing mappings keep their IDs, and retired IDs remain reserved. A unique observed/mapped destination precedes reverse location inference; explicit single-source --target overrides inference. Existing-link operands retain their literal link text. Discovery adds registration readiness metadata inside its existing schema-1 envelope; redirected catalog columns and scalar APIs retain their contracts. See [registration](files.md#register-files-already-in-the-repository).

## Package policy and manifest data

[Package workflows](packages.md) defines the authoritative native JSON controls
(`upgrade.managers`, `upgrade.gem_system`, `termux_frontend`, `output`, `policies`), literal recipe expansion and schema-1
manifest fields/scopes. `pkgs` edits that native file with Store guards, not
profile inheritance. Observed versions are evidence; only exact supported pins
constrain restoration. Manifests contain no executable commands. Structured
restore results report each group's status; stdout remains data-only with JSON.
Manifest updates retain existing desired-state fields and absent entries, refresh
observed versions and append new installed identities. The default path is the
active leaf profile root's `packages.json`; it does not inherit a parent's file.
`export --update --dry-run` emits the proposed schema-1 JSON. Publication opt-in
uses existing schema-1 Git events to report manifest selection and update;
ordinary export/restore and Git data schemas are unchanged.

`pkgs.termux_frontend` accepts `auto` (default), `pkg` and `akg`. It applies only to the active Termux APT database. In a Termux-only `apt` group the name `akgur/NAME` records a community origin. It shares the bare package identity for duplicates, exclusions and recipes. Enabled records with conflicting observed origins require review during merge or restore. Disabled records retain their edits. See [Termux package frontend](packages.md#termux-package-frontend).

Package color controls `colors.pkgs.*` use the existing visual catalog, fieldwise profile inheritance and nullable reset behavior. Manager names default to bold theme `accent` and package names to bold theme `bright_magenta`. FZF package descriptions use `colors.pkgs.picker.description`, defaulting to theme `light_foreground`. Separators and shortcut hints use `colors.pkgs.muted` with the theme's muted foreground as their fallback. The preview border uses the active theme's `lighter_background` color when available and otherwise inherits FZF's preview border color. Saves take effect on the next invocation. See [package output colors](packages.md#output-colors).
`upgrade.gem_system` is a native boolean defaulting to true; it does not inherit
through profile JSON. Script-completion receipts use schema-1 JSON with only a
SHA-256 fingerprint under the package state directory, keyed by hashed exact
package/version. Evidence includes native installed metadata and bounded recursive
file identities (inode, size, timestamps, type and internal symlink targets).
Receipts are atomic, optional, non-authorizing and invalidated by installed-tree
drift; missing/malformed evidence causes review, never execution.

`pkgs upgrade --list --json` emits `{schema: 1, groups: [...]}`. Each group has
`manager`, `scope`, `status` (`ok` or `error`), `error`, `packages` and `skipped`.
Package rows contain `name`, `current` and `candidate`; skipped rows contain
`package` and `reason`. Failed groups do not represent an up-to-date inventory.
`pkgs cleanup --json` is inspection only: `{schema: 1, manifest: PATH, packages:
[...]}` with `name`, `manager`, `scope`, `version`, `eligible` and `reason` per row.
It never serializes source URLs or executable recipes. Cleanup does not change
the manifest schema or its retained disabled records. See [cleanup](packages.md#reviewed-source-install-cleanup).

## Selective setup additions

Root usage branding adds `cli.logo_gradient`, a string enum `classic` or `installer` with default `classic`. It uses normal profile inheritance, supports null/unset reset, and requires no publication. `installer` reads the published palette's hint/info/accent stops; missing stops leave the artwork plain. Disabled color and machine outputs retain their normal contracts.

Help text adds `cli.tagline`, a printable single-line string defaulting to `Manage your dotfiles and more...`; empty explicitly hides the root tagline, while null/unset inherits. Its existing literal-string size bound applies. `colors.cli.help.{executable,command,subcommand,option,argument,heading,description,punctuation,tagline}` supports `fg`, `bg` and the standard boolean style attributes. Shared defaults, parent profiles and selected-profile fields resolve through the existing Config model. The [presentation contract](presentation.md#help-syntax-and-tagline) owns default colors and token meanings. The default tagline's absent-theme accent falls back to ordinary foreground rather than the global accent resolver's ANSI-blue fallback. Explicit color overrides retain normal resolution. Help-only changes report next-invocation activation and do not publish themes or reload consumers. Literal shell projections and compiled startup bundles include the resolved help fields and invalidate on relevant preference/helper changes; no second preference store is introduced.

`DOTS_INIT_ALIASES` is a shell boolean in `lib/dots/shell/settings.tsv`, default `1`. The ordinary environment, profile and legacy settings precedence applies. It gates Dots shortcuts independently of theme command PATH activation. `.ln` requires both switches.

`setup.settings.dependencies` defaults to true. Explicit command-line choices override saved profile values. A dependency preview row carries `manager`, `enabled` and a list of `requirements` with `tool`, `required`, `package`, `upstream` and `reason`. A missing mapping or upstream is null. An optional shell tool may report `native-fallback`. A verified download records the official asset URL, size and digest in setup outcomes. Installed release executables and native command-name links use `dots:shell-tool:<name>` receipt IDs.

Setup schema-1 results retain existing fields and add `components`, `preparation`, `stages` and an optional `preparation_record` path. Preparation rows describe declared inputs before execution; outcome rows identify completed/failed stages. Desired package manifests remain schema 1. WinGet adds manager `winget`, scopes `user`/`machine`, default platform `windows`, case-insensitive exact IDs and version pins; unknown correlated scope is disabled with a reason.

Installer entries retain their first `before`/`backup`/`index` and current `after`. Component identity is derived from stable IDs; migrated lexical children can include `logical_path`. Optional `font_targets` saves each app's pre-installer collection reference (or null), `font_after` guards the installer-selected metadata, and `font_copies` retains the canonical source and pre-font backup for selective copy restoration without losing the original file-install baseline. Build identity/verified records bind the pinned commit, patch SHA-256, platform, architecture, toolchain and consumer check to the executable SHA-256. Setup run records are schema-1 documents with root, platform and ordered stage outcomes. All records use Store writes; they are machine-local and never committed.

A directory-link receipt can carry `mapped_children`. Each key is the filename of a direct child in the original directory backup. Its value is the original installation entry for a theme connector that setup created at an absent destination (`before` is null). The connector installed later at the physical checkout path retains its own receipt and baseline. See [restore and recovery](installation.md#restore-and-recovery).

`setup` inherits through normal Config layers. It accepts the booleans `logo`,
`clear_screen` and `dependencies`, a unique list of supported `components`
and a list of qualified `resources` IDs (empty means all applicable).
Defaults select core, files, themes, anodize, blastoff and pkgs, plus git-it
on eligible POSIX installations. Dependency preparation is enabled by
default and requires approval. Saving is always an explicit per-run choice.
These behavioral controls require no publication or app refresh.

The Anodize cache record at
`state/dots/setup-builds/anodize/<source>/verified.json` has schema 1,
`source` (input signature), `binary` (transaction digest) and `toolchain`
(Go version text). If the matching Windows executable is missing, the
implicit install plan omits `anodize` from `components` and `preparation`,
and retains a `dots:anodize:engine` item with `status` set to `skipped`.
An explicit or saved selection that includes the unavailable component
reports `conflict` and blocks preparation. See the
[Windows setup guide](installation.md#missing-anodize-executable-on-windows).

## Wiki topic and command documentation contracts

The shared typed `cli.markdown_viewer` string accepts `auto|leaf|mdcat|glow|rich-cli|mdterm|bat|cat|builtin`. Shared default is `auto`; the Termux profile selects `leaf`. It uses ordinary profile inheritance/reset and next-document activation without publication; [Markdown viewing](configuration.md#markdown-viewer) owns priority, executable mappings and fallback behavior.

Wiki display controls use the existing typed profile schema: `wiki.list_details` is `summary|full`, `reader` is `auto|plain` (shared renderer or legacy plain override), and `search_snippets`, `search_urls`, `menu_descriptions`, `section_breadcrumbs` are booleans. `formatting.wiki.row_gap` is an integer `0..4`. Defaults, consumer scopes and resets are documented in [Wiki preferences](wiki.md#output-preferences). Nullable `colors.wiki.*` fields are supported CLI bindings; the ordinary layer-first visual resolution and Config save workflow apply. These preferences never filter JSON results or change raw/redirected document bytes, exact scalar outputs, ranking, or ordinary redirected report layouts.

`wiki search QUERY --topics` returns `{schema: 1, mode: "topics", query: STRING, items: ARRAY}`. Each item contains string fields `page`, `title`, `section`, `heading`, `breadcrumb`, `anchor`, `url`, `text`, plus a one-based integer `line`. Empty `heading`/`anchor` identifies a page introduction; section anchors follow the wiki generator's duplicate-aware heading rules. `line` addresses current canonical Markdown (or generated command-reference Markdown), not the exported file. Snippets use at most 240 source characters plus an ellipsis. Ranking is deterministic; scores are not an API. No matches return status 1 with `items: []`. Existing literal-search JSON is unchanged.

Topic snapshots are in-memory only. The manifest remains schema 1 with stable page IDs and one canonical source per page. The wiki and `dots(1)` share public first-party static metadata extraction, including declared operands and root options; hidden/private extension commands are excluded. Revision-aware wiki provenance includes the shared extraction, heading helper and global option source. No extension is executed during documentation generation.

Managed manual identity `dots:manual` belongs to the existing core component and uses ordinary installer receipt/journal schemas. Destination and legacy-checkout behavior are described in [installation](installation.md#complete-command-manual).

### Canonical configuration paths and symbolic colors

`config list` accepts repeatable category operands. With explicit categories,
its JSON envelope adds `categories` in deduplicated requested order and filters
the `config` object to those categories. No operands or `all` retains the full
existing envelope. Human fallback samples and their source annotations do not
alter serialized values: a null Config override remains null in JSON and Get.
Shipped Neovim icons and highlight groups appear before an override exists. Known catalog defaults are included in Get and List. Runtime-only values are null.

`nvim.color_groups.FAMILY.FIELD` and `color_groups.nvim.FAMILY.FIELD` address one sparse preference. Shared, parent and profile layers contribute field by field. Explicit native fields take precedence over family values. The family catalog identifies stable native members and preserves personal styles. Simple app-scoped List and aggregate Neovim color Get return sibling `color_groups` and `colors` objects. Whole-checkout simple List puts family controls under `config.color_groups.nvim`. Full-mode JSON retains the native map and is the default JSON selection. Theme names in human color labels have no effect on serialized values or stored preferences.

The schema-2 whole-checkout List report groups keys by type, including `config.colors.bash.bg`, `config.icon.nvim` and `config.icons.nvim`. An app-scoped `config list` JSON report adds `app` and places the selected application's canonical fields directly in `config`. An explicit category selection adds `categories` using the normalized names. Omitting categories or selecting `all` returns the complete app report. The `icons` type can include both the app’s own `icon` and its consumer-specific `icons` map. For example, the glyph for the Keys menu's All row is `config.icon` when the selected app is `all`. See [app-scoped List](configuration.md#list-one-applications-configuration).

`config.list_view` accepts `tree` (shipped default) or `classic`. A per-invocation layout option overrides the effective preference for the terminal report. Both views serialize a given JSON selection identically. See [List layout and redirection](configuration.md#choose-the-list-layout).

`config_keys.py` owns bounded translations between public paths and existing
consumer vocabularies. Public commands use app-first and type-first short names. Only migration reads retired key namespaces. Native adapters, environment/file identities and literal
bracket segments are excluded from renaming. Migration refuses conflicting declarations for the same field within one layer. Profile precedence applies independently of spelling.
`colors.{todo,fonts,wiki,menu}` replaces corresponding general/CLI feature
paths. Tmux's public window path is `colors.tmux.windows`, with `alert` as
the public attention state. See [configuration discovery](configuration.md#canonical-keys-and-completion).

Color values can be semantic names, literal hex, `palette.NAME`, or references to shared foreground and background fields. These include `colors.ROLE.fg`/`.bg` and [shared application glyph colors](configuration.md#application-identities). Unknown references and cycles fail validation. Missing
native palette names retain their stored spelling and fall back to an inherited
semantic color, then the terminal default when no inherited color exists.
Semantic and native palette namespaces remain distinct even when names collide.
Published projections contain resolved values; completion and previews are read-only.

Key migration validates the complete affected inheritance chains and compares
consumer values before mutation, rejects contradictory aliases, guards all
inputs and uses retained Store operations for rollback/undo. Identical aliases
are deduplicated. A repeated migration has no operations. TOML comments and
unrelated native/profile fields survive the rename.


## User backup catalog

`<state>/bak/catalog.json` has schema 1 and an `entries` map keyed by full UUIDs. Records contain `id`, UTC `created`, absolute `original` (nullable on import), absolute payload `path`, object `fingerprint`, `origin`, `mode`, creating `transaction`, and `kind`. Default payloads use `~/.bakstore/<id>/<name>.<UTC>.bak`; adjacent mode omits the ID directory. Imported payloads stay in place. Catalog/payload/consumer writes share one Store transaction.

Installation entries may have `backup_id` for the first original, blocking delete/prune until released. Baseline restore removes only its matching receipt entry atomically. `discarded_original` records an explicitly unsaved original. Old `backup` transaction / `index` references remain supported. Reconciliation retains the first baseline.

Blastoff content entries additionally have `blastoff_owner` (canonical app storage
root) and a `blastoff` object with ID, creation time, kind, source, SHA-256 and
active-link/provenance evidence. Its list result retains the existing `backups`
and `errors` fields; new metadata includes `created` because UUIDs contain no date.
Legacy app pairs remain supported. Completion reads bounded catalog IDs without
payload verification; mutation revalidates ownership, metadata and content.

Delete/prune may remove the payload's UUID container only with `created_parents`
evidence from its creating transaction and no other directory members. The whole
directory receives a guard and one Store operation. A missing payload permits
explicit catalog/empty-owned-container cleanup; a modified payload is refused.
Adjacent and imported parents never acquire container ownership from their name.

Appearance imports use declared source-profile layers, omit shared defaults unless explicitly selected as the source, and merge portable appearance with source values winning. Native files, shell settings and structural/machine configuration are excluded. Layout migration and import share retained file Store guards, journals and undo; reads never migrate. See [configuration storage and import](configuration.md#preference-files-and-appearance-import).

## Tmux widget snapshots

The three clock controls and retention behavior are defined in [tmux widget configuration](tmux.md#retained-widget-readings). They use the existing typed profile configuration and published `preferences.json` projection. Shared automatic location defaults false; the Termux profile enables it. Config discovery, completion and both shell frontends use the same definitions.

The [Windows location command](wttr.md#current-city-on-windows) exposes the city, Unix fix timestamp and stale flag in JSON. A stale fallback retains its original fix timestamp. Explicit and configured weather locations take precedence over this device record.

Private disposable widget records use schema 1 with finite acquisition/write/next-attempt/lease timestamps, a worker token and a validated consumer value. Battery values contain only the bounded battery record; Git values contain independently timestamped validated output/icon fields; solar values contain dated sun times, location fingerprints, timezone identity and acquisition/retry timing. No raw coordinates or provider error text are stored. Cache-only reads never initialize storage. Future write timestamps invalidate the record; expired leases permit recovery. Widget refresh does not change public wttr JSON/scalar schemas or renew old data timestamps.

## Completion appearance contract

`completion.enabled` is a boolean, default true, in the existing shared or
profile `config.json`. `colors.completion.*` lives in the corresponding
`colors.toml` and supports the standard foreground/background and attribute
fields. It follows normal preference inheritance, with no separate store or
published completion artifact. The ten roles and activation contract are listed
under [completion appearance](shell-environment.md#completion-appearance).
The boolean controls decoration, independently of name-only FZF-tab matching.
`heading` defaults to cyan foreground and bold text and styles the group selected
by group switching; inactive headings reuse their semantic candidate style.
Scope follows first-party completion registrations, including aliases, rather
than all providers emitting native command/option/value tags.

Startup compilation includes validated literal `__completion.enabled`,
`__completion.color.ROLE` and repeated `__completion.watch` rows (a `.hex`
variant preserves control-bearing paths without evaluating shell text). Zsh consumes
these privately, checks bounded input metadata at prompts and resolves changed
inputs once. A failed read preserves the last successful in-memory projection.
The private Zsh `--display-types` request may append one literal semantic field
to core and first-party delegated completion records; unrequested and other-shell records retain their
existing shape. Rendering adds ANSI only after capture, never to provider data.
The dispatcher scopes the private request to its trusted providers; an ambient
environment flag cannot change ordinary or native-controller records. Semantic
identity is captured before FZF-tab hides group headings, so heading visibility
does not change the candidate's role.

For [weather setting keys](wttr.md#shell-completion), the Zsh adapter can add
`--weather-icons` or `--weather-icons-plain` to that private request. A key
with a glyph then carries a final tab-separated field of the form `SGR|glyph`.
The first pipe separates optional numeric style parameters from the literal
glyph. Plain mode leaves the parameters empty. No escape sequences enter the
record. Other shells and ordinary key and value requests keep their format.

FZF-tab's private three-field display transport retains its original middle
lookup field. The first field contains the visible candidate and is the only
search field. Weather keys include their glyph and condition in that field.
Other descriptions appear with the suffix in the last field. Selection and
preview lookup remain literal. Native group markers stay distinct even when
semantic styles coincide. The owned reload helper changes header styles only
after the installed plugin selects and filters the group.


### Dynamic tmux rows

`tmux.git_row` defaults true. The [agent controls](configuration.md#tmux-agent-rows) are part of the existing schema-3 tmux settings, styles and formatting. The published preferences contain the resolved values. `tmux.agents.fields` uses the supported Codex title item names with underscores and the string choices `auto`, `show`, `hide`. Missing or ambiguous items are omitted. Title components are display data. A thread identity for notifications still requires the existing final UUID check.

The Codex footer moves a recognized Braille title spinner beside the badge. `tmux.agents.fields.activity` governs this field. The independent window spinner keeps its own `tmux.agents.spinner` switch. The footer uses `tmux.agents.counts` for verified positive decimal child counts. A focused Codex badge uses its own parent thread. The lower server summary sums each confirmed Codex parent once after pane and full thread identity checks. Non-Codex summaries retain the existing running and total fields.

The compact preset defaults to `tmux.agents.context_label=counting-rods` and `tmux.agents.context_value=used`. `context_meter` selects the fill direction independently. The first rod covers 0–20% fill when visible, then the next four cover 21–40%, 41–60%, 61–80% and 81–100%. If the title reports only the remaining percentage, the renderer subtracts it from 100. A zero used percentage omits the label and value. Dynamic color bands start at 25%, 50% and 75% used independently of the quota thresholds.

One space separates a visible label from its percentage. In both presets, `colors.tmux.agents.context_used.bold` and `context_remaining.bold` control the digits and percent sign only. Both default to true. The compaction icon defaults to ``. The [Config guide](configuration.md#tmux-agent-rows) lists all literal presets.

The opt-in PostCompact hook maintains at most 512 recent thread counts in a separate `compactions` table of the private attention database. A clipped ID must resolve uniquely across known identities. An unavailable or ambiguous count is omitted. The display never reconstructs counts from token changes. `colors.tmux.agents.compactions` styles only the glyph. `colors.tmux.agents.compaction_count` independently styles positive counts. `subagents` and `subagent_count` follow the same separation.

The Codex subagent count inherits `colors.tmux.agents.subagent_count.fg` and `.bold` across footer, window, borrowed session and tab markers. An explicit `colors.tmux.indicators.subagents.fg` takes precedence on the latter three surfaces. Other harnesses retain marker-based colors when the override is absent.

### Codex quota component preferences

The `codex_usage` tmux component uses the existing `tmux`, `formatting.tmux`, `colors.tmux` and `icons.tmux` contracts; see the [complete control table](tmux.md#codex-weekly-quota). Timing values are bounded integers, the maximum stale age must be at least the refresh interval, and thresholds require `orange_at < yellow_at < green_at` within 0–100. Its percentage width is 0–20 cells. The literal `formatting.tmux.codex_usage.git_separator` and corresponding color role control the separator before an adjacent visible Git component; empty hides it. The inline layout places quota on the main right before Git and indicators. The separate Git row and wrapped agent view move their respective components while visible. Otherwise, explicit component lists remain authoritative. The optional icon inherits the Codex identity glyph resolved for tmux and accepts an empty string to hide it. Config discovery, previews and completion do not invoke aistat. The existing schema-1 published preferences projection carries the settings; no new state-store schema is introduced.

A visible agent footer suppresses the native numeric widget only for that client. Both footer presets gate weekly values on `tmux.agents.usage` and `fields.weekly_limit`. Five-hour fields are independent. Numeric widget foreground precedence is span, explicit `colors.tmux.codex_usage.fg`, then threshold. The standalone widget shares this rule.

Only the exact lowercase string `slice` on `icons.tmux.harness.{codex,claude,pi}` selects the [dynamic icon](configuration.md#show-weekly-quota-in-the-harness-icon). The schema-1 preference projection retains the string. Explicit indicator text remains literal. The renderer rounds the raw weekly percentage to the nearest eighth with ties upward, restricting values strictly between 0 and 100 to indices 1 through 7. Unknown values use the harness fallback. Slice reads use the `codex_usage` timing fields independently of widget placement, enablement and color thresholds.

Quota snapshots use the existing private widget-cache envelope with only `remaining_percent` as provider value. The `codex-usage` and `claude-usage` cache identities include home, executable identity and file metadata for `~/.codex/auth.json` or `~/.claude/.credentials.json` respectively. No credentials or account identifiers are retained. Only one active account and its exact `seven_day` limit are accepted; booleans, nonfinite numbers and values outside 0–100 are invalid. An identity change during acquisition discards the result. Successful reads never transfer across an observed authentication-file change.

## Application and type paths

Application and type paths identify the same owning field. Reads, provenance and edits use existing storage and profile precedence. Bare `files` retains its mapping array, while `files` retains its application preferences. See the [Config key examples](configuration.md#browse-by-app-or-by-type) and [preview list contract](configuration.md#fzf-preview-order).
