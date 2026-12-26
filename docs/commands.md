# Command Model

Git report and operation routes accept `--view default|short|verbose`, `-s`/`--short` and `-v`/`--verbose`; tree `--details` aliases verbose. Named submodules and Wiki routes forward the same view options. Saved `git.view` applies to terminal/menu reports; explicit flags can also format redirected human output. Default and verbose file reports print each distinct state and its file count once per repository, with file guides in each row’s Git status color. Outer repository guides and box borders use the theme’s `lighter_background` foreground. The status box reports repository state and counts of staged, unstaged, untracked, and conflicted paths. The info box identifies the repository and its remote. Verbose includes bracketed XY codes; short adds a state-count summary above XY rows. Publish counts selected paths, sync groups actual changed paths, and info/tree reports retain compact state summaries. Heading icons use the configurable `icons.git.status.*` glyphs and their existing status colors. JSON/events remain unchanged. See [Git output views](git.md#output-views).


## Zsh history

`dots zsh history [--ignore-trailing-whitespace] [--json]` previews counts.
`clean [--ignore-trailing-whitespace]` reviews masked candidates,
`backups [--json]` lists transactions, `undo ID` reverses a completed change
and `recover ID` rolls back an interruption. Changes require a terminal and
explicit approval. Success returns 0, execution errors return 1, usage errors
return 2 and cancellation returns 130. The [review guide](shell-environment.md#review-zsh-history)
explains the Cleanup menu entry, optional comparison and private backups.
`dots cleanup history` continues to show cleanup receipts.

## Cleanup

`dots cleanup` scans the execution platform's supported disposable files and asks Delete/Skip/Stop per
group. `scan`, `groups`, `history [--limit N]` and `report [RUN_ID]` inspect without
mutating; `run` performs reviewed deletion. Bare redirected/JSON invocation is
read-only. Unattended ordinary deletion requires `run --yes`; checkpoint groups
always require interactive approval. Repeat `--group`/`--exclude`, or use
`--include-checkpoints`; `--older-than DAYS` applies only to checkpoints.
`--dry-run`, `--json`, `--quiet`, `--verbose`, shared color/icon flags and
`--progress auto|never` preserve their output contracts. See the full
[cleanup scope, accounting and exit statuses](cleanup.md).


## Clipboard history

`dots clipboard` is the shared text-history family: browser/pick and editor initialization; list/search/show; add/capture/copy/print/insert; pin/unpin/remove/clear/prune; export/import; status/pause/resume and explicit watcher lifecycle controls. Static headers derive from `clipboard_commands.py`; full-ID and option completion uses the existing six-shell protocol without reading the system clipboard. See [clipboard history](clipboard.md) for routes, flags, keybindings, settings, storage and activation. The root menu includes Clipboard; raw text, exports, JSON and generated widget code remain undecorated.

**Status: Implemented Bash and native PowerShell command families**

Static built-in metadata and external command headers define the live routes. Bash and native PowerShell adapters expose file, Git, environment, theme and Anodize commands through shared controllers. This document describes their implemented interfaces.

Contributors select the [command family's maintenance skill](../.codex/README.md#command-family-owners) and follow the [command guide](../agents/guides/commands.md), including recorded configuration and menu assessments for every command change. Skill ownership does not replace the route metadata or interfaces documented here.

For a new family or subcommand, [command authoring](../.codex/skills/dots-command-authoring/SKILL.md) coordinates the implementation workflow and provides a reusable plan template. It carries current presentation preferences through the shared renderers and requires useful configuration and popup integrations to reach their consumers.

The shared Bash/Zsh helper `mkcd <directory>` is separate from the `dots` command family. Its [usage and path handling](shared-shells.md#zsh-configuration-and-directory-helpers) are implemented by `scripts/mkcd`, sourced through the shared function to change the current shell's directory.

## Find a command or workflow

Start with `dots` for grouped root help, `dots help files` for a family, and `dots commands` for the full live command inventory. `dots commands --check` validates metadata and route collisions without executing extensions. The [generated command reference](https://github.com/5nik7/dots/wiki/Command-reference) and `man dots` document public first-party routes from static metadata.

Use `dots menu` for guided selection. Up/Down wrap at the ends of shared FZF menus (existing explicit `fzf.default_opts` overrides still apply). Escape returns, Ctrl-C exits, and F1 opens help. Interactive root choices sort alphabetically; nonempty searches use relevance, while curated submenus and printed/JSON listings keep their intended order. Reports open in the shared scrollable reader. Choose a starting workflow in the [core guide](core.md), or search current documentation with `dots wiki search 'files rollback' --topics`.

Use `--color=never`, `--icons=never` and `DOTS_PROGRESS=never` independently when desired. JSON, raw/scalar output and completion remain data interfaces. Prefix global options precede the command; route options follow it. Help and completion read metadata without running extension commands.

## Personal font commands

`dots fonts` and `fonts` expose the same controller and flags through Bash and
native PowerShell. Both read TTF and OTF metadata with stock Python 3.11+.
The standalone `nf [QUERY] [OPTIONS]` shim invokes `dots fonts icons`. The [fonts guide](fonts.md) defines library lifecycle, exact
version selection, application targets, compatibility wrappers and glyph actions.
`fonts installed` browses installed fonts; `--json` and `--print` list them without interaction. `copy INSTALLED_ID... --directory NAME` and `migrate INSTALLED_ID... --directory NAME` transfer selections. `install FONT... --from SOURCE [--directory DESTINATION]` supports batches. Plain interactive `fonts` opens the action menu; `set` without operands opens its app-first selector. `browse --downloaded` selects retained fonts across stores. `defaults` reports active-profile preferences and `restore [TARGET...]` reapplies exact saved choices after review.

On native Windows, `dots fonts install FONT... --system` registers the selected variant for all users. Use `--dry-run` to preview, then apply in an Administrator PowerShell. `uninstall FONT --system` and `undo TRANSACTION --system` use the machine inventory and journal. [All-users font installation](fonts.md#install-for-all-windows-users)

`dots fonts set FONT --target all-terminals` applies one family to the detected Windows terminal hosts and reports each destination. Supply an installed face ID to reuse an existing font. The Set picker offers the same action. [Terminal targets and undo](fonts.md#set-an-application-font)

Static route metadata comes from `fonts/commands.py`; run
`python3 -B tools/generate_fonts_commands.py --check` to check generated adapters.

Fonts human reports/help/reviews and nested menus honor shared output preferences.
Configuration is available from the main Fonts menu and Alt-O in catalog/glyph
pickers. `fonts` controls list detail, provenance, menu descriptions and
preview visibility/sample/position/size/wrapping; see [font output preferences](fonts.md#output-preferences).
No font command flags or machine-output schemas change for these preferences.

`fonts directories` lists backend font destinations. `--directory NAME_OR_PATH` selects `DOTFONTS`, a profile `*FONTS` name/alias, or its absolute path. Directory install/download/import stores versions; `update FONT [--version VERSION]` and `upgrade [FONT]` store updates without activation. Bare `update` continues catalog refresh. `use FONT` explicitly activates a stored directory version, while `set --target APP` includes its requested apps. Directory uninstall/remove requires `--version` and retains history. See the [directory workflow](fonts.md#store-versions-in-a-dots-directory) for flags, output and recovery.

Contextual completion reads directory names, saved family IDs, versions and faces without fetching
metadata or running extensions. The launcher adds a Fonts submenu for the font
browser with a directory chooser, glyph browser, current selections, directory report and available app targets; mutations
retain their normal review. JSON, raw icon formats and exact paths remain data.

## Standalone Codex quota

`codex-usage` prints the active account’s remaining weekly quota as a one-line terminal widget. Use `codex-usage --help` for usage. See [quota readings, output and configuration](tmux.md#codex-weekly-quota).

## Bash and Zsh progress helpers

`spinner` monitors a PID. `progbar` (also `progress_bar`) prints a measured
snapshot or monitors a PID with `--pid`. `progbar list` or `progbar --list` shows each bar at 40%.
All four bar helpers accept `[VALUE [TOTAL]] --exec COMMAND [ARG ...]`.
With counts, a single measured row precedes the command. Use `run_with_spinner` or
`run_with_progbar` (also `run_with_progress_bar`) with `--exec COMMAND [ARG ...]`
to run literal arguments. Each function supports `--list`, `--help`, named or
numbered styles and per-call display options. See [shell progress helpers](shell-utils.md#spinners-and-progress-bars).

## System clipboard shortcuts

`cpy [--] [TEXT...]` copies arguments or stdin to the current system clipboard; `pst` prints its text. These standalone scripts and native PowerShell adapters share platform selection, help and error behavior. They add no `dots` dispatcher routes or completion metadata. See [clipboard usage and providers](shell-utils.md#system-clipboard-commands).

## Web browser and bookmarks

`dots www [URL | SEARCH WORDS...]` opens an HTTPS address or searches Google. With no arguments it opens the current Git remote or Google. Use `dots www bookmarks` to browse, `--add URL [--name NAME] [--icon GLYPH]` to save, and `--remove NAME_OR_URL` to remove. `dots www bookmarks edit` opens the editor. Supply a target with `--url`, `--name` or `--icon` for a direct change. The parent command also accepts `--edit` / `-e`. Standalone `www` accepts the same grammar. [Web links and bookmarks](shell-utils.md#web-links-and-bookmarks)

## Implemented shell initialization

The sourceable [shell utility functions](shell-utils.md) have their own documented argument, stream and status contracts and add no dispatcher routes. Existing standalone utilities also have native PowerShell adapters with shared inert contextual completion metadata; see [native standalone utilities](shell-utils.md#native-windows-standalone-adapters).

`dots init [bash|zsh|fish|powershell|nu|xonsh]` emits native initialization code. With no argument, the generated code selects Bash or Zsh in the calling shell. `init` is reserved and bypasses extension discovery. Help and shell-name completion use built-in metadata. Native `bin/dots.ps1` supports shell-code initialization plus bounded setup, file inspection and installation recovery. Evaluating a hook loads only Dots integration from `lib/dots/shell/`; personal shell configuration stays separate. Settings use profile.json, with explicit environment overrides and legacy config.env compatibility. Repository rc files resolve their symlinks and load the checkout backend directly. `DOTS_INIT_ALIASES=0` disables Dots-owned shortcuts while retaining the full commands. See [shell initialization](shell-init.md) for the full interface, bootstrap, error statuses and native invocation examples.

`dots init --setup [OPTIONS]` explicitly delegates to `dots files install`; `dots files uninstall` restores installer-owned targets. Install/uninstall accept `--dry-run`, `--yes`, `--json` and shared color/icon controls; install also accepts `--update` and repeatable `--with-source termux|windows|nvim`. The root installers can acquire a checkout before calling this controller. Only the root installers accept `--runtime-only` or `-RuntimeOnly` to repair runtimes without file setup. Setup options are invalid on shell-code generation paths. See [checkout installation](installation.md) for ownership, updater stages, JSON results and recovery.

Install and uninstall previews can report a receipt repair when an earlier setup installed the Git theme connector both before and after linking its parent directory. See [restore and recovery](installation.md#restore-and-recovery).

POSIX setup and `dots theme refresh` check required generated outputs before
reporting an unchanged theme. Setup previews identify an incomplete artifact or
publication pointer in the existing item's target/reason fields. Repair prepares
a new generation; setup additionally installs missing catalog links, including
the FSH directory and connector in fresh checkouts. JSON schemas and flags are
unchanged, and shell-code initialization does not perform repairs.

Theme preparation supports older Vivid releases using [scalar compatibility
mode](file-colors.md#vivid-compatibility). Setup and theme publication emit one
shared-style compatibility warning on stderr when rendering with an older or
unrecognized Vivid version. JSON setup diagnostics remain plain even with forced
color; stdout schemas, raw exports, flags and completion behavior are unchanged.

## Implemented Files and Theme Routes

`dots files repair [RESOURCE...] [--repo ID] [--app APP] [--category CATEGORY]` scans catalog destinations on the current platform. It queues missing links and verified broken managed links. Bare terminal use opens a helper for unresolved issues, allowing explicit relink or backed-up replacement of ordinary destinations, queue review and one final Cancel/Apply confirmation. `--yes` applies automatic repairs only; `--dry-run`, `--json` and `--verbose`/`-v` are supported. JSON requires `--yes` or `--dry-run`; data/preview/nonterminal modes never open the helper. Generated-theme connections and conflicting ownership remain protected. Bash and native PowerShell use the same controller, static help and contextual completion. See [repair](files.md#repair-managed-destinations) for ownership, recovery and exit statuses.

`dots files stash [RESOURCE...] [--restore]` disables resources and unlinks only
matching destinations; restore enables and relinks. `dots files edit [RESOURCE |
--new]` edits source/target mappings, metadata-only unless `--apply` is selected.
Both offer selection/review, `--yes`, `--dry-run`, `--json`, `--backup` and
`--no-backup`, static help/completion and native PowerShell routing. Edit supports
new-record metadata, strategies, base-profile selection and registry platform eligibility.
Use `--profile ID` to edit a platform, distro or named override. It excludes
`--platform`. Live `--apply` requires the active profile.
`--id NEW` also renames an existing qualified resource across all profiles and
retains recovery history; it can be combined with selected-profile mapping edits
and explicit live apply. See [ID renames](files.md#file-id-renames) and
[mapping commands](files.md#stash-and-edit-mappings) for full semantics and JSON.

`dots files check [--yes] [--dry-run] [--json]` reviews absent source paths and
removes approved catalog entries only. It accepts list's platform/filter/sort
options, defaults to per-entry review followed by batch confirmation, and uses
journaled apply/undo. Broken source symlinks and all target objects are preserved.
Dry-run never prompts or writes; JSON requires `--yes` or `--dry-run`. Native
PowerShell routes to the same controller. See [check](files.md#check-missing-sources)
for result fields, exit statuses and the distinction from `files remove`.

The [files reference](files.md) defines `dots files sources|discover|list|locate|show|source|target|track`,
filters, sorting and schema-1 JSON. `track` changes catalog metadata only; bounded
managed operations are documented separately below. The [themes reference](themes.md) defines
`dots theme list|show|current|dir|color|set|refresh|init|switcher|install|update|remove`
and `dots theme bg list|current|set|next|select|switcher`.
The [local plugin manager](theme-plugins.md) implements `dots theme plugins` help,
`list [--json]`, `enable NAME`, `disable NAME`, `run [NAME] [--json]`, and
`doctor [NAME] [--json]`. Selection changes do not apply themes; run requires explicit
enablement. List/doctor are read-only; machine output uses schema-1 JSON. The unified `dots theme` interface uses full IDs; native palette discovery and
queries use `list --families`, `list --flavors FAMILY`, and `show`/`color --native`. Shell completion reads
static route metadata and core-owned data providers; it never executes extensions.
The bundled `pywal` plugin exports templates after publication. Use `dots theme plugins run pywal` to refresh the templates for the selected theme and `dots theme files path pywal.json` to locate the scheme. [Pywal template export](themes.md#pywal-template-export)
Published `theme init --shell bash|zsh|fish` output includes the FZF
environment colors described in the [template contract](themes.md#flat-themes-and-templates).
Bash/Zsh initialization also emits current-theme color arrays such as `${hint[hex]}`, using resolved Dots values over native palette values, while retaining fixed Catppuccin flavor arrays. Formats, reserved names and switch cleanup are defined in the [shell color API](themes.md#shell-and-neovim-behavior).
`theme set`/`refresh` also render the Pi theme and connect an existing agent themes
directory through the same journal; dry-run previews include that target. See
[Pi setup](themes.md#pi) for selection, custom paths and automatic reload.
They also publish the [Claude Code theme](themes.md#claude-code) to an existing
Claude themes directory for selection in `/theme`.
The same commands connect the shared syntax theme to an existing Codex themes
directory; dry runs include `dots.tmTheme`. Codex configuration remains unchanged
by publication. See [Codex setup](themes.md#codex-and-codex-termux).
They also render Vivid/FSH templates and journal connectors in existing app config
directories; dry runs include `dots.yml` and `dots.ini`. The Bash/Zsh adapters use
the published colors. See [Vivid and FSH](themes.md#vivid-and-fast-syntax-highlighting).

## Implemented Git and managed-file operations

On Termux, Files mapping/registration commands accept `${PREFIX}/...` destination templates and absolute paths under the explicit Termux prefix. The token is unavailable on other platforms; missing/invalid roots retain the [catalog destination rules](files.md#ownership-and-formats). This extends existing target values without adding a route or option.

The [Git reference](git.md) defines `dots git mux|info|submodule|submodules|status|publish|sync`, recursive
semantics, configuration, compact views and JSON. Git synchronization now belongs
to `dots git sync`; the former proposed `dots repo pull` spelling is superseded.
This remains distinct from future bootstrap and optional-source resolution.

Run `dots git` for help, `dots git path` for the selected worktree root, and `dots git -R --https` for its HTTPS URL. Use `dots git it info` to inspect the caller’s worktree. Use `dots git it -s` for the complete status or `dots git it -R --https` for the HTTPS remote URL. See the [git-it plugin](plugins.md#git-it).

`dots git mux [-C DIR] [--plain|--json] [--width N] [--scope current|parents|children|both] [--depth N] [--timeout-ms N] [--no-stats]` renders [local Git status](git.md#git-status-for-tmux). This leaf starts in the caller's directory. `--directory` is the long spelling of `-C`. The optional `dots git it mux` and `git-it mux` also accept `--config FILE` or `--no-config`.

Implemented routes: `dots git info`, `dots git submodules`,
`dots git submodules info`,
`dots git submodules status [PATH]`, and
`dots git submodules publish PATH|--all-submodules`.
All accept `-C`/`--directory`, `--json`, and `--full-paths`. The tree accepts
`--details` and positive `--depth N`; collection info also accepts `--depth N`.
Submodule status accepts `--dirty`.
`dots git submodule NAME [info|status|publish|submodules|submodule CHILD]`
provides named navigation; bare NAME defaults to info. Names are direct-child
path basenames and colon-separated names cross registered edges. Its leaf options
and help reuse the canonical action headers. Contextual name, action and option
completion is shared across all four shells; name discovery runs on demand.
Scoped publication retains the existing publish options and one combined approval;
`--all` selects unstaged files, while `--all-submodules` selects child subtrees.
The default publish message uses the nonempty `DOTS_PROFILE` environment value
or falls back to the hostname. Use `-m` to supply your own message.
Registered PATH operands are relative to the selected repository and complete in
Bash, Zsh, Fish and PowerShell through the core-owned `git-submodule` provider.
Human submodule reports open with the starting repository and branch. Adjacent
submodules share a compact tree, and publish previews group each repository’s
branch, destination, target ref and message in a box. Ordinary redirected
text and JSON keep their established formats.
See [Git commands](git.md#repository-info-and-submodules) for schemas, safety,
presentation, dependencies and examples. No new sync route is introduced.

`dots files ls` aliases `dots files list`. Both accept `-s`/`--short`, `--default`, `-v`/`--verbose`, or `--view short|default|verbose`. Below 50 columns, the short view stacks linked files and keeps linked directories inline when they fit. `--sort` sets the order for one invocation. [Files list views](files.md#list-views)

`dots files relink` restores eligible links. `dots files prune` removes active-profile mappings with absent repository sources. `dots files sync` performs both in one transaction. Each command previews by default, accepts `--yes` to apply, and offers per-item review with `-i` or `--interactive`. [Profile maintenance](files.md#relink-and-prune-the-active-profile)

The [files reference](files.md) also defines `locations`, `discover --system`,
`add`, `link`, `remove`/`rm`, `history`, `undo`, `recover` and
`backups list|show|restore`. Metadata-only `track` and existing inventory formats
remain compatible.

`dots files rm OWNER:ID` can remove a stale mapping after its source was deleted or another resource replaced it. Use `--dry-run` to see which mapping will be removed. [Managed file operations](files.md#import-link-and-stop-managing)

`files discover --system` groups config candidates by directory by default and
summarizes managed/excluded entries. `--verbose` shows individual files and source
mappings; `--all` includes the summarized statuses. Both flags require `--system`.
`--repo` filters owners, and `--json` always emits complete schema-1 `items` without
human grouping/filtering or decoration. Repository discovery keeps its existing
filters and format; see [files](files.md#user-configuration-discovery).

## Implemented Bash Command Framework

The live `bin/dots` follows [decision 0006](decisions/0006-bash-command-framework.md).
It requires Bash 4.4+.

### Routing and Roots

`dots-example-apply` is callable as `dots example apply`. Filenames use lowercase
segments matching `[a-z][a-z0-9]*`, separated by hyphens. Probe the longest initial
sequence of route words first, stopping at a flag, `--`, or another non-route
word; remaining arguments, including `--`, pass unchanged. Execute the selected
file directly with its shebang; no shell inference, output interception, or
argument evaluation occurs. Extension status and standard handles are preserved.

Search `$DOTS/bin`, `$DOTS/local/bin`, and repeated prefix
`--command-dir ABSOLUTE_DIRECTORY` additions. Missing default directories are
optional; explicit directories must exist. The same directory selected through
multiple aliases is searched once. `$DOTS` selects the repository; when unset,
infer it from the dispatcher location, resolving executable symlinks. Internal
libraries always come from the dispatcher installation. No PATH-wide or recursive
search occurs. Executable symlinks to regular files are allowed. Duplicate routes
across distinct roots fail; a nonexecutable or broken deeper candidate blocks
fallback. Roots are trusted execution inputs, not a sandbox.

The protected first tokens are `help`, `doctor`, `commands`, `completion`,
`version`, `status`, `spec`, `plan`, `apply`, `undo`, `history`, `backup`,
`bootstrap`, and `self`, plus the private `__complete` endpoint. Reserved but
unimplemented routes remain unavailable. Reservations do not add features.

### Public Interface

First-party help, including bundled apps and standalone aliases, shares configurable syntax roles through `colors.cli.help.*`. Root help shows the configurable `cli.tagline` phrase, a synopsis and global options across Bash and native frontends. The default tagline is `Manage your dotfiles and more...`; empty hides it. Settings take effect on the next invocation. Existing logos and section layouts remain owned by their applications. See [help presentation](presentation.md#help-syntax-and-tagline) and [Config examples](configuration.md#help-and-usage-preferences). The existing Config editor/browser exposes these preferences; no separate help menu is added.

Root help preserves the existing built-in usage synopses, logo, usage and global options. It ends with a pointer to `dots help COMMAND` and the complete `dots commands` inventory. A deeper-only extension such as `dots-example-sync` contributes one `example` row with the summary “Command group”; a visible top-level command supplies its own summary. Hidden-only groups are omitted, and hidden parent metadata is not displayed. This is a help-rendering projection only: catalogs, contextual family/leaf help, validation, generated references and completion retain their full route information. Bash, the shared native controller and Python-free PowerShell help use the same grouping rule while retaining their existing layouts. Menu review: unchanged, because static help adds no selectable action.

When completing a route, each immediate child appears once. After a leaf with only options, such as `dots files list `, pressing Tab offers that route’s flags.

- `dots`, `dots help`, `dots -h`, `dots --help`: global help with one row per visible top-level command or group.
- `dots help ROUTE...`, `dots ROUTE... --help`: static contextual help without
  executing an extension. A help flag before the first `--` is intercepted;
  after `--` it belongs to the extension. Groups show their visible descendants, including groups with an executable. An executable group runs normally when called without help.
- `dots commands`: visible built-ins and external commands in deterministic
  root/directory order. `dots commands --check` validates every definition,
  including hidden commands, and reports success only after complete validation.
- `dots completion bash|zsh|fish`: print the native adapter, without installation.
- `dots [-r|--raw] -d|--dir`: repository path, abbreviated beneath HOME unless raw.
- Prefix `--color=auto|always|never|none` and `--icons=auto|always|never`: presentation.
  Flags after the route belong to the extension, except intercepted help.

Success is 0. Unknown routes, collisions, malformed metadata, and access errors
are 1. Invalid dispatcher syntax is 2. `exec` launch failures retain Bash's
126/127 behavior. No `--version`, JSON catalog, or management operation is added.

Existing approval points in file operations, Anodize and Git publish prefer
optional Gum menus with Cancel selected by default. They retain existing text
fallbacks and command-specific JSON behavior; `--yes` and `--dry-run` bypass Gum.
No routes or flags change. See the [confirmation contract](presentation.md#optional-gum-interactions).

For `dots git publish --all`, ignore rules exclude new files; already tracked
files remain eligible even under ignored directories. Staging preserves registered
submodule pointers and may leave partial index changes on failure; see [Git](git.md).

`dots theme switcher` uses fullscreen FZF with a live palette preview on the right
and current published FZF colors. **Alt-B** cycles through color blocks in the
preview without saving. **Alt-C** changes views. The switcher falls back to
Gum or a numbered menu. Palette
review and Back/Apply/Cancel use Gum when available, otherwise a numbered menu. It takes no
arguments. Only Apply calls the existing publisher. Nonterminal input/output is
refused; use list/set for scripts. See the [switcher contract](themes.md#interactive-theme-switcher)
for cancellation and failure statuses. Help and completion remain static and do
not probe or invoke UI tools.

`dots theme bg switcher` uses fullscreen FZF with the prompt and list at the top,
basename-only labels (no extension), and
an optional bottom Chafa image preview occupying 70% of the height. Acceptance applies the selected full
path; hovering and cancellation do not apply changes. Without Chafa it remains a
text picker. See [backgrounds](themes.md) for adapter behavior.

`dots files browse [--repo ID] [--app APP] [--category CATEGORY] [--status STATUS]`
is a terminal-only, single-resource browser of tracked configs on the detected
platform. Its Link/Stop managing actions require an approved guarded preview;
retained backups can be toggled for the session. Explicit Exit succeeds; syntax
errors return 2 and operational errors return 1. Cancellation follows the
[browser contract](files.md#interactive-tracked-config-browser). It adds no JSON,
unattended, platform override or batch interface. Its static header supplies help,
route/flag completion and repository-ID completion without invoking the browser.

### Tmux keybinding reference

`dots menu tmux keys` and the direct `dots-menu-tmux-keys` executable delegate to `dots keys tmux`. They retain `--print` and add the shared picker/data/filter options. The running tmux server supplies tables, descriptions and prefix settings without starting a server. The FZF popup replaces the old less pager. See [keybindings](keys.md#tmux-compatibility).

### Dots workflow menu

`dots menu [--print|--json|--browse] [--query TEXT] [--client CLIENT]` opens the curated launcher. Bash and native PowerShell share its controller, static help, flags and completion. Interactive default invocation requires terminal input/output and a usable `TERM`; `--browse` also supports a validated background tmux context. Printed, JSON and redirected default views only list choices. Their query matches all whitespace-separated terms, case-insensitively; interactive queries seed FZF. Missing FZF or popup support produces a filtered listing and a stderr explanation without dispatching an action.

The fixed registry in `lib/dots/menu_cli.py` owns labels, icons, command arrays, terminal behavior, submenu order and data-listing order. The interactive root view sorts its choices by label. Descriptions come from the selected first-party static headers. The launcher checks command-file/tool presence and platform limits without running extensions, collecting session/file/theme/Git inventories or reading pane contents. Unavailable entries remain visible with a reason; selection rechecks availability and refuses unavailable actions. There is no automatic extension enrollment or user-defined menu schema.

Focused and unfocused rows use the configured icon and label styles throughout the root launcher and its family submenus. See [launcher menu appearance](configuration.md#launcher-menu-appearance).

Interactive rows show each action’s icon and label. The root menu uses a stable case-insensitive A–Z label order, ignoring icons; for example, `weather` sorts under W while retaining its `wttr` identity. Unavailable choices retain their alphabetical position. A nonempty query uses FZF relevance ranking; clearing it restores A–Z order. Family submenus keep their curated order. The plain fallback from interactive browsing uses the alphabetical root choices, while `--print`, `--json` and redirected default output keep registry order and content. The table below describes action mappings. Launcher prompts use `dots: ` at the root and middle-dot breadcrumbs such as `dots·files: ` and `dots·theme·plugins: `, with one space after the colon. This applies only to launcher menus; delegated pickers keep their prompts. Printed headings and JSON titles are unchanged. Descriptions remain in printed/JSON views and static help. Family submenus show common workflows; each also ends with `help`. These are internal navigation choices, with no extra public routes or flags.

| Root ID and label | Selection and submenu actions |
| --- | --- |
| `www` | `open current repository or Google`, `open URL`, `search Google`, `bookmarks`, `add bookmark`, `edit bookmark` and `help`. The URL and search actions prompt for text. |
| `bookmarks` | Opens the saved bookmark picker directly. |
| `fonts` | Installed and downloaded fonts, Set, catalogs, saved defaults, glyph search, current selections, directory report, available app targets and output configuration; mutation actions retain review and confirmation. |
| `keys` | `dots keys --browse` opens the existing category/binding browser. |
| `tmux` | `sessions` opens the existing session picker; `keys` opens `dots menu tmux keys --browse`; help uses `dots help menu tmux`. |
| `files` | `browse`, `list`, `history`, `sources` use the corresponding `dots files` workflows. |
| `git` | `status`, `info`, `submodules`, `wiki`, `publish`, `sync`; see the nested choices and approval rules below. |
| `theme` | `show`, `list`, `switcher`, `files` (`dots theme files browse`), `backgrounds` (`dots theme bg switcher`), `plugins`; plugins contains `list`, `doctor`, `help`. |
| `anodize` | `create`, `edit`, `patina`, `preview`, `apply` use `--interactive`; `list` shows authored palettes. |
| `debug` | `check`, `startup`, `path`, `cache`; no live tracing is enabled. |
| `profile` | `show`, `list`, `paths`, `layers`, `files`, `commands`, `env`, `check`, `check all` (`profile check --all`), `create`, `edit`, `activate`, `deactivate`. |
| `wiki` | `browse`, `search topics`, `list`, `check`, Markdown viewer and Wiki configuration. |
| `env` | Opens the existing environment report. |

The Git submodules menu contains `list` (runs `dots git submodules`), `info`, `status` and `help`. Git wiki contains `status`, `info`, `publish`, `sync` and `help`. Reports use the reader. The Git and Git wiki publish choices run `dots git publish --all` and `dots git wiki publish --all`, respectively, retaining the existing terminal review and confirmation. They include ordinary unstaged and untracked files under the existing ignore and gitlink rules; direct CLI publication remains staged-only by default. Each sync first runs its existing `--dry-run` command in the reader. Only a successful preview dismissed normally (q/Escape in less or Enter in FZF) opens a Cancel/Sync confirmation with Cancel selected; only explicit Sync runs the normal command. Closing the preview popup, Escape/Ctrl-C in FZF, failed previews or canceled confirmation never sync. Sync adds no `--all`, `--init`, `--remote` or `--yes`; publish adds only `--all`. Repository selection and direct CLI semantics are unchanged.

Enter opens a choice. Escape goes back one menu level; Escape at the root closes with 130. Ctrl-C at any menu closes the launcher with 130. F1 opens contextual help (general help at the root). Returning preserves that menu's search query; a newly opened submenu starts empty. Completed or canceled workflows return to their launching menu. Completed session selection, including selecting the current session, closes the launcher successfully; cancellation, empty inventories and failures return to the tmux submenu.

The chooser closes before the selected workflow starts. Actions preserve the caller's working directory and pass literal arguments. Normal terminal invocation inherits the terminal; background tmux invocation targets the exact originating client. `--client CLIENT` disambiguates clients sharing the originating session; it requires inherited server/pane context when browsing and is ignored by data views. File/theme/Anodize workflows retain their existing review, confirmation and transaction paths.

Help, reports and other output actions execute once, then open a scrollable reader containing their complete stdout and stderr. Less supports arrows, Page Up/Down, mouse scrolling, `/` search and `q` or Escape to return, including for short output. A read-only FZF line browser provides scrolling and search when less is missing or fails; Enter/Escape returns from that fallback. The reader renders Nerd Font private-use glyphs directly while continuing to escape control characters. Less prompts and standout text follow the [global less color policy](shell-environment.md#global-less-colors), including background tmux launches. Failures show their exit status. Reader dismissal does not replace the command's result. In tmux, output commands run once in a compact cancellable loading window, then open a fitted reader after capture finishes. Readers retain 90% client width; height counts displayed rows, wrapping, title/status, controls and borders, with a six-row minimum and 90% height cap (clamped on tiny clients). Long content remains fully scrollable. Already prepared messages open directly. Private captures are removed after use. Interactive `wiki browse` closes its selector before opening the fitted document reader on the originating client, then restores the previous submenu, query and selection. Wiki and Todo Markdown readers use the [shared renderer preference](configuration.md#markdown-viewer). Direct terminal `wiki show` uses that renderer without adding a pager; raw/JSON and redirected data output retain their contracts.

The repository tmux configuration binds Prefix m to `dots menu --browse` and Prefix s to the session picker. Each `run-shell -b` binding passes explicit server, pane, client and cwd context, quotes shell-bound format values and maps only status 130 to success. Other statuses and diagnostics remain visible. These replace stock mark-pane and session-tree bindings; Prefix ? is unchanged. Configuration activation requires loading the configuration in the running server; source edits alone do not activate it.

Listings and successful session navigation return 0; invalid invocations and unrecoverable context/selector errors return 2. Launcher cancellation returns 130. Workflow failures display their status before returning to the menu; they do not become a successful workflow or close the launcher. Native Windows uses ordinary terminal FZF and keeps the unavailable tmux entry visible; it never invokes WSL. The JSON envelope is the shared [schema-1 menu record](specification.md#shared-menu-records), with no command arrays or private transport fields.

### Project shell menu

Project paths in terminal displays abbreviate the home directory, for example `dots · ~/dots`. JSON, redirected listings and native-shell working directories retain absolute paths.

`dots menu projects [--print|--json|--browse] [--query TEXT]` lists the same
configured projects as the session browser. Listing and JSON never start a shell.
Explicit interactive selection hands the current terminal to a native shell in
the selected directory; exiting that shell returns to the caller. Paths are
passed as working directories, not evaluated command text. Cancellation returns
130. Windows uses the invoking native PowerShell engine when available, without
Bash or WSL. POSIX uses the configured supported interactive shell. Missing
shells fail with status 2. This route adds no tmux session-management claims on
Windows and changes no project configuration or terminal profiles.

### Tmux session menu

With the optional attention bridge running, interactive rows/previews show unread Codex, Claude Code and Pi counts and window/pane locations. **F1 → Harness alerts** opens a bounded overview across registered servers. Select a pane, then choose Open this pane (same server), Acknowledge this alert, or New Termux tab (Termux only, also for other servers). Actions recheck socket/session/pane identity; opening the overview does not acknowledge anything. **Prefix a** acknowledges only the invoking harness pane. An implementation choice stays yellow until resolved. Existing `--json`, `--print`, completion and redirected output contracts are unchanged.

`dots menu tmux sessions [--print|--json|--browse] [--query TEXT] [--client CLIENT]`
browses projects and manages sessions. The direct executable is
`dots-menu-tmux-sessions`; Bash and native PowerShell metadata/help/completion
share this route. Native Windows returns status 2 without invoking tmux or WSL.

With terminal input/output and a usable `TERM`, the default opens FZF. `--browse`
also accepts an explicit background tmux context. The prompt is
`dots·tmux·sessions:` with a project breadcrumb in its submenu. Rows use the same
semantic palette and aligned names as the key browser. Projects use ``,
with icons matching the adjacent name color. Non-current project names with sessions
use bold theme accent in both the list and preview; non-project session names
use bold theme blue. Current names retain their magenta emphasis.
Empty-project names use `light_foreground`, normal-weight in the list and bold
in the preview. The preview header reads `battery · [1 session]`, with a muted
dot. Totals use theme orange for positive counts in both current and non-current projects
(including menu `[N]`/expanded counts),
and red for preview `[0 sessions]`; menu `no session` stays muted. Window counts
are green and client counts read `N attached`, yellow when positive and muted
when zero. Counts use normal weight; the full `·  current` / `· current` marker
uses bold theme `bright_green`. The path line uses `Project: 󰉋 ~/path`, with the icon matching its
directory style and following icon preferences. Current state remains readable
without color or icons. The colored inert preview
sits below the list, normally five rows including borders, capped at eight and
bounded by the terminal. Its stable height fits the largest preview line count in
the current view. Each session occupies one row; long lines, including project
paths, clip at the right edge instead of wrapping. Alt-P toggles it and Alt-J/K
scroll it vertically. Paths use `~` for home;
counts use singular/plural wording and a matching single-session name is not
repeated. Search and selection survive returning from actions.

The header shows only `Alt-H: keys`. Alt-H opens a separate fitted, read-only
shortcut popup, including when no rows match. Escape or Alt-H restores the
search, selected row and any pending project action; Ctrl-C exits the browser.
Enter in the reference executes nothing. F1 remains the contextual action menu.

The browser discovers Git checkouts immediately under `~/repos`, includes Dots, and reads optional [additional project paths](specification.md#session-browser-projects). Active projects come first, inactive projects next, then generic sessions. Managed workspaces use their live all-pane project snapshot; a single root may be outside those discovery directories, while zero/multiple roots remain generic. Legacy unadopted startup sessions stay generic. Other sessions retain explicit-tag/start-directory/pane-directory association. Every session appears once and duplicate project basenames include disambiguating paths. The preview retains full unique session names internally; the visible text clips to its width.

| Key | Action |
| --- | --- |
| Enter | Switch/open a session. A project with several sessions opens its session submenu; an inactive project creates a fresh workspace at its root. |
| Alt-N | Create and enter a new session in the project, selected generic session's directory, or invoking directory when no row matches. |
| Alt-R | Rename the selected session. |
| Alt-D | Show Cancel/Delete with the name, windows and attached clients. Delete terminates that session and its processes. |
| Alt-T | Termux only: open a new Termux terminal tab attached to the selection, creating a session for an inactive project first. |
| F1 | Open the contextual action menu, including Switch/Open. |
| Alt-H | Show the shortcut reference; Escape or Alt-H returns. |
| Escape / Ctrl-C | Back / exit. |

Session-specific actions on a multi-session project first select a session.
New sessions use a fresh immutable ID: `projectname-ID` in a project or
`termux-ID` outside projects, without a name prompt. Prefix C uses the same
creation rule in the invoking pane directory and switches only that client.
Automatic names follow all live pane projects; manual rename opts out.
Rename starts with the existing name. Optional Gum provides editable input, with
plain terminal input otherwise. Empty/blank names, periods, colons, control
characters and existing names are refused. Rename, canceled actions and deleting
another session refresh the browser. Switching, creation/opening, new Termux and
deleting the invoking session close the launcher. Last-session deletion follows
tmux's normal detach/exit behavior; it can close a Termux tab using automatic
startup. Deletion does not remove project directories or registration.

Inspection never starts a server; explicit creation may start the default one.
Existing-server actions retain the pinned socket/server PID, session ID/creation
time and exact invoking client identity. Stale or ambiguous identities fail
without substituting another target. Selecting the current session is a no-op.
`--client CLIENT` disambiguates clients on the originating session and requires
inherited `TMUX`/`TMUX_PANE`. Outside tmux, attachment uses the caller's terminal
without detaching other clients. New Termux first probes `termux-am --am-help`,
then the Termux-installed legacy `am --help` if needed (never system `am`). These
bounded read-only probes run only for that action, before creating an inactive
project session. One launch request invokes the fixed attach helper without shell
startup; it is never retried after failure or timeout. Diagnostics identify the
adapter and status with bounded, sanitized detail. Unavailable transport or Android launch failure
reports an error, leaves any created session available and never changes app
permissions/settings. A successful launch request is not proof of attachment.

`--print`, `--json` and redirected defaults remain read-only **live-session**
listings: no project discovery, actions, FZF probes or client capture. Their
query matches all whitespace-separated terms case-insensitively; interactive
queries use FZF syntax. The [schema-1 JSON](specification.md#shared-menu-records)
remains unchanged. Missing FZF/popup support prints interactive choices and an
explanation without executing an action. Empty interactive inventories still
support Alt-N/F1/Alt-H; empty data listings succeed. Errors return 2; Escape at the
root and Ctrl-C return 130. Attachment preserves tmux's exit status. Prefix s
normalizes cancellation quietly. Existing key routes and Prefix ? are unchanged.

### Keybinding browser

`dots keys [APP]` supports `--query TEXT`, `--mode MODE`, `--source live|configured|all`, `--no-defaults` and mutually exclusive `--print|--json|--browse`. Interactive `dots keys` opens the category menu; `dots keys all` and `dots keys APP` open bindings directly. Interactive `dots keys apps` offers an app chooser with counts for nonempty apps; `--print`, redirected output and `--json` preserve the provider coverage report. Category/mode selectors use [shared menu styling](configuration.md#keys-and-weather-menu-appearance), including application icons and per-entry overrides; binding-table/detail colors retain their own policy. Category and mode menus fit their contents. In tmux, [Prefix → ?](keys.md#tmux-compatibility) keeps each popup on the invoking client. The binding list uses 99% automatic sizing with a 45% preview. Configured popup sizes use the current client dimensions. Bash/Zsh and native PowerShell share the controller and static metadata; on-demand native shell adapters supply caller keymaps. `:DotsKeys` is the separate Neovim bridge. Defaults and coverage are described in [the keybinding reference](keys.md). Success and empty results return 0; invalid invocations or failed inspection/picker operations return 2, and cancellation returns 130. Missing providers are recorded as coverage notes.

Key pickers put match counts inline on the right. The main menu shows All and
nonempty apps as `app · [47]`, using muted counts from one captured snapshot;
selecting an app reuses that snapshot. Apps is retained as an explicit route,
with no redundant main-menu entry. Main/All prompts are `󰌆 :`; specific apps use
`󰌆 APP:`. A selected mode uses `󰌆 APP·MODE:` (or `󰌆 all·MODE:` across apps).
App-specific lists omit the app column; a selected mode hides the mode column.
Visible app/mode/key columns align within 12/18/16-cell caps and shorten with `…`.
Modes use orange in lists and previews. The preview starts at the left edge with
Keys, Action, Mode and no heading. Alt-M opens a compact mode chooser; selecting
or cancelling returns to the binding list with its search preserved. Ctrl-C
cancels browsing. Provider and mode banners are omitted from picker headers.
`--mode MODE` selects the initial interactive mode; print/JSON keep exact mode
filtering. See [picker controls](keys.md#browsing-and-notation).

The keybinding app choices include `codex`. `dots keys yazi` includes the complete pinned shipped defaults; `dots keys codex` includes CLI defaults and user `tui.keymap` overrides. Both work offline and honor the same filters and output options. `--no-defaults` excludes bundled as well as installed reference rows. See [provider coverage](keys.md#live-versus-configured-evidence).

The tmux shortcut requests live Zsh maps from its originating pane before opening
the counted main menu; direct Zsh, All and Apps routes also request them.
This requires an integrated Zsh prompt; unavailable capture
uses configured rows with explanatory print/JSON coverage notes. Existing caller snapshots
take precedence, and `--source configured` bypasses the request. No new public
flag or JSON version is introduced. See [live Zsh capture](keys.md#live-zsh-bindings-from-the-tmux-shortcut).

### Optional Metadata

Read the initial shebang/comment/blank-line header only, up to 128 lines and
16 KiB. Stop at the first code line. Metadata is literal text, never sourced.
Control characters are refused in declarations; CRLF line endings are accepted.
Routes come from filenames, not headers. Missing declarations get generic help;
malformed declarations fail help/discovery/validation but do not block ordinary
direct execution. Discovery validates before emitting its catalog.

```bash
#!/usr/bin/env bash
# dots:summary=Manage example themes
# dots:usage=[OPTIONS] DIRECTORY
# dots:example=dots example --flavor mocha ./themes
# dots:option=--flavor|-f|choice:mocha,latte|Palette flavor
# dots:option=--verbose|-v|flag|Verbose output
# dots:argument=1|directory|Theme directory
# dots:hidden=false
```

This is an authoring example, not a shipped theme command. `summary`, `usage`,
and `hidden` may appear once; `example`, `option`, and `argument` repeat. Unknown
fields fail validation. `hidden` is `true` or `false`, defaulting to false.

Option records are `LONG|SHORT|TYPE|DESCRIPTION`, with an empty SHORT allowed.
Long names use `--[a-z][a-z0-9-]*`; short names are one alphanumeric character
preceded by `-`. Option names must be unique. Positional records are
`POSITION|TYPE|DESCRIPTION`: positions start at 1 and are contiguous; a final `*`
applies to remaining positions. Types are `flag` (options only), `string`, `file`,
`directory`, `choice:VALUE,VALUE`, `list:VALUE,VALUE` (suggested items in a comma-separated input), or the core-owned theme data types
`theme`, `flavor`, `palette-color`, `color-format`, `theme-id`, `theme-color`, `theme-plugin`, `file-resource`,
`file-repository`, `file-app`, `file-category`, and `git-submodule`. The latter reads registered descendant paths
relative to Dots or a preceding `-C`/`--directory`, without initialization or network.
`file-app` and `file-category` complete values from the selected profile’s mapping metadata. `theme-plugin` reads local plugin names without executing hooks;
`theme-id`, `file-resource`, and `file-repository` read flat theme IDs and qualified catalog IDs. Theme ID and native family/flavor enumeration use the data-only shared theme discovery module; current-ID reconstruction is shared with theme queries. Flat completion retains literal filename hints (including duplicates and invalid names); listing validates/deduplicates IDs and selection still validates them. `theme` lists native families for `list --flavors`. `theme-color` reads the selected theme or a preceding `--theme ID`/`--theme=ID`, honoring a preceding `--native`; it suggests native names alone in native mode and semantic/native names otherwise. The retained generic `flavor`/`palette-color` metadata providers use preceding positional family/flavor arguments. All providers read data and never execute
extensions. Fields cannot contain `|`; choice values
cannot contain commas. Descriptions are required. No code callbacks, aliases,
implicit option grammar, or combined-short-option parsing are provided.

### Presentation Helpers

The [presentation contract](presentation.md) defines the required visual language and acceptance gate for every new or changed first-party human view. The helpers and controls below are implemented; broader adoption follows each command's authorized implementation scope.

Bash extensions may `source "$DOTS_LIB_DIR/ui.bash"` when launched through dots.
The sourceable helpers are `dots::heading`, `dots::row`, `dots::kv`, `dots::info`,
`dots::success`, `dots::warning`, and `dots::error`. Rows/kv take label and value;
other helpers take message text. Warnings/errors write stderr, other helpers
stdout. Directly invoked standalone extensions must locate/source the library
explicitly if `DOTS_LIB_DIR` is absent.

`DOTS_COLOR` and `DOTS_ICONS` default to `auto`; explicit prefix flags override
them and are exported to extensions. Automatic color requires the destination
stream to be a terminal, TERM other than dumb, and empty/unset NO_COLOR. Explicit
always can override NO_COLOR. Automatic icons require a usable terminal; there
is no font detection. Use `--icons=never` for ASCII status markers. Stdout and
stderr are styled independently. Directory output and completion data remain
plain. Shared helpers use Bash builtins and ANSI colors, not the shell startup
chain, theme generators, or the general-purpose `bin/lib/common.sh` helper. Common loads this renderer lazily when a human output helper is called. The shared and standalone `dirout` helpers opt into this policy with `-c`; calls without `-c` stay undecorated. They no longer consume legacy BLUE/RST globals. See [shell utilities](shell-utils.md) for their separate shell interfaces.

Global help renders the optional `$DOTS/logo.txt` using `cli.logo_gradient`: `classic` (default) retains the vertical blue-to-cyan gradient; `installer` uses the horizontal theme hint/info/accent gradient shared with setup. `dots config set cli.logo_gradient installer` applies on the next invocation without a theme refresh. Bash and native PowerShell use the shared core renderer when Python is available and retain a builtin classic fallback for basic help without Python. Artwork and plain redirected output are preserved; JSON, scalar and completion output bypass branding. Configuration review: **add** the finite gradient choice through normal profile inheritance and Config editors/completion. Menu review: **unchanged**; existing Config editing exposes both values, and root help adds no action. Command maintenance owns the root renderer; Config owns the preference.

`cli.progress` controls the [operation progress display](presentation.md#operation-progress), independently of color/icons: `none`, `spinner`, `bar` or `both` (default). `DOTS_PROGRESS=auto` or unset follows Config; explicit modes override it, `never` aliases `none`, and invalid values disable progress. Use `dots config set cli.spinner nerd-font` for the [six-frame animation](configuration.md#progress-appearance) or `dots config set cli.spinner ellipsis` for the three ASCII frames `.`, `..`, `...`. The default is `braille`. `cli.progress_bar` selects `default`, `nerd-font` or `ascii`. Human terminal work can animate after 500 ms, including read-only scans and `--yes` operations. Two live rows show overall completion and current-step activity. They follow the latest result in direct Termux. In tmux, a temporary floating pane shows the meter when supported and keeps the command’s transcript and input separate from the animation. Permanent results stay in normal scrollback. Known managers, repositories and nested steps divide reserved shares; downloads remain local measurements. The overall row contains only a bar and percentage; the current row orders spinner, bare count such as `1/2`, activity, bar and measured percentage. Bars fill available width, reserving one terminal column. Glyphs and four color roles use [Config](configuration.md#progress-appearance); unknown work holds its overall position. Data, dry-run and redirected modes bypass the display even with forced decoration.

Theme and file human views share this presentation policy. Terminal listings use
headings, status colors/icons, counts and readable paths; forced color or icons also
enable that layout when redirected. `NO_COLOR` disables automatic color while
retaining the terminal layout. `dots --color=never --icons=never ...` gives a plain
terminal view. Lists piped without forced decoration retain their existing line/TSV
formats. JSON, file source/target queries, theme current/dir/color/background-current
queries, shell initialization and completion keep their data format even when
color is forced (explicit ANSI color-value formats still return ANSI as requested).

`dots::human`, `dots::path` and `dots::swatch` support the Bash theme views. The
Python file catalog implements the same color/icon policy for its own output.
Completion explicitly requests undecorated catalog rows, regardless of global
presentation settings. Neither view loads shell configuration or introduces a
startup scan. Executable-group help lists static child metadata without running
commands, so `dots theme`, `dots files` and `dots theme bg` are discoverable menus.

### Completion

All adapters query the dispatcher on Tab, not on shell startup. A typed route prefix restricts metadata reads to matching filenames; an empty prefix enumerates the full catalog. New commands and
metadata edits are reflected on the next request. Hints cover route words,
built-in flags, declared extension options, fixed choices, and native shell
file/directory completion. Options consuming values, long `--name=value`, `--`,
and cursor position are respected. Completion handles literal quoting without evaluating shell substitutions. Unknown option grammar stops argument hints
rather than guessing. Undeclared arguments do not get inferred file candidates.
Descriptions are supplied where supported. Zsh menu labels show `value -- description`, padding names to a shared column
(including FZF-tab); accepting a match inserts only its value. Hidden routes are omitted from normal
suggestions, but explicit use remains possible.
With repository Zsh integration, Dots and its first-party standalone FZF-tab
menus normally search candidate names only, keeping descriptions visible. Todo goal selectors also search titles, and weather keys include their condition description. Group headings
use type colors, with the group selected by `<`/`>` bold cyan by default. Git and
unrelated completion providers retain their native display and search behavior.

Repository Bash startup sources its adapter; Zsh and Fish use their existing
completion directories. Zsh does not run another compinit. Fresh shells load the
new files; other installations can source the output of `dots completion SHELL`
using that shell's normal mechanisms. No live-home installation is performed.

The internal `__complete SHELL INDEX -- WORDS...` interface takes the command
word at index 0 and includes an empty current word when appropriate. It emits
literal tab-separated candidate/value/description records or file/directory
instructions; adapters never eval them. It is private to these adapters, not a
versioned public API. Failed queries produce no candidates or diagnostics.

The Zsh display adapter may opt into `__complete zsh INDEX --display-types --
WORDS...`. Core and first-party delegated candidate rows then add a fourth
literal type field (`command`, `option` or `value`), including Todo, Fonts, Bak,
Clipboard, Cleanup, pkgs, Blastoff and Git submodule contexts. The additional
private `--todo-goals` or `--todo-goals-plain` opt-in supplies a searchable
display row and a fifth group field for Todo goal operands. Unknown external
three-field providers receive a neutral display style. Without this private opt-in the existing records are
unchanged. No ANSI escapes are added to either form. Interactive Zsh styling is
described under [completion appearance](shell-environment.md#completion-appearance).

## Implemented Bash Theme Commands

The route, argument, format, compatibility and exit-status contract is maintained
in [Shared themes](themes.md#unified-commands-and-family-shortcuts). Static headers on the official
`dots-theme-*` entry points drive dispatcher help and completion. The closed
palette providers augment that metadata with current theme files; they do not
introduce extension callbacks. `theme set` delegates
state publication to the shared helper described in [decision 0007](decisions/0007-data-driven-themes.md).
The supported families include hyphenated `rose-pine` identifiers and native palette
keys such as `sumiInk3`. All three shell providers discover full IDs, families and contextual colors;
pywal16 flavor discovery works without its optional generated input. Palette filtering and native query flags are documented in the shared theme reference.

Television theme publication uses the existing theme routes and their output contracts. See [Television integration](themes.md#television) for the `dots` theme selector, destination overrides, and journaled creation of its themes child directory.

## Implemented Anodize commands

`patina IMAGE --all-themes --yes` asks once to save an image in every theme’s personal backgrounds folder. Add `--all-styles` for one file per compatible style. A batch `--output` is relative to each folder. Use `--dry-run --json` to list filenames without a terminal.

`dots anodize patina IMAGE`, `anodize patina IMAGE`, `dots patina IMAGE` and `patina IMAGE` share one image export command. Choose `--theme ID` or `--palette-image FILE`, then `--style` for the treatment (default `alloy`) and optionally `--mode` for the palette. Browse recolorings with `--all-themes`, `--all-styles`, or both. Save a numbered sheet with `--compare` or `--compare-modes`. An explicit output extension selects the encoder. For example, `patina reflekt.jpg --theme catppuccin-mocha --output reflect.webp` exports WebP. Use `--format` for an automatic or extensionless destination. See the [styles, encoders and output rules](anodize.md#patina).

Anodize-specific `--logo=text|auto|kitty|chafa` and `--logo-layout=auto|base|horizontal|stacked|icon` work before or after its subcommand, including static Dots help. Environment defaults are `ANODIZE_LOGO` and `ANODIZE_LOGO_LAYOUT`. Default human branding is exactly LOGO1, or LOGO2 for wide help, including pipes and disabled icons. `base` selects LOGO1 exactly; graphics and larger layouts require an explicit choice. Colored text logos use bottom-left hint through midpoint info to top-right accent, with separate gradients for symbol and wordmark and candidate colors in previews. Palette results use the selected background and text colors for the logo, header, details and body. Data interfaces remain undecorated. Interactive and FZF-tab previews default to LOGO1 and scroll vertically in short panes. The Anodize menu includes Extract after Create; Preview and Extract’s View palette action open the shared reader. `anodize extract IMAGE --all-modes` compares every mode and offers to save the selected palette or save and apply it with separate approval. Default `normal` shades the dominant image family and supplies recognizable named colors. `source-tonal` retains the previous extraction recipe. See the authoritative [logo contract](anodize.md#terminal-logo).

`dots anodize` and standalone `anodize` expose the same authoring commands. The complete [command and flag contract](anodize.md#commands-and-flags) covers modes, extract, patina, create, import, list, show, edit, preview, export, apply, promote and completion. `anodize completion bash|zsh|fish` (also `dots anodize completion`) emits standalone shell integration as plain source. Static choices cover extraction modes, adjustment/color keys, formats and apps; the `anodize-theme` metadata type supplies authored theme IDs from both user and repository roots for edit; `anodize-user-theme` limits promotion suggestions to user-authored themes. See the [completion and manual guide](anodize.md#shell-completion-and-manual). Static wrapper metadata supplies Dots help/discovery/completion without running the engine. Standalone `anodize --help` and `anodize COMMAND --help` use width-aware Dots presentation with command examples and option descriptions; argparse coloring is disabled so only the shared renderer emits ANSI. Mutations preview by default without interactive confirmation or `--yes`; raw exports/app previews remain undecorated. The private engine is built explicitly with `python3 -B tools/verify_anodize.py build`.

## Shared interactive shell commands

Bash and Zsh share the [interactive helper contract](shared-shells.md#commands-and-compatibility). `ff` opens FZF in both shells; `findfiles` preserves Bash's former filename search. `rl`, `rlc` and `rlcs` select native reload/completion implementations. These are shell helpers, not new `dots` command routes.

### Termux drawer title

`dots termux title [--apply | --text TEXT | --clear] [--json]` and the Termux profile's `termux-title` use one controller. The default prints a one-line preview. Explicit actions apply the computed title, temporarily show literal text or clear it. Successful changes are silent unless `--json` is requested. Schema 1 returns `action`, `title` and the automatic-update flag `enabled`. A runtime failure returns 1 with `action` and `error` in JSON mode. Invalid usage returns 2. Preview is portable. Only a verified local Termux target accepts a change. See [session titles](termux.md#session-titles).

### Termux default-session launcher

**Implemented.** `profiles/termux/bin/termux-bar [--auto]` creates or reattaches the current Termux tab’s managed workspace on the ordinary tmux server, finding its stored origin even after renaming. It is a standalone Termux executable, not a new `dots` route. `--auto` is the guarded Bash/Zsh startup mode; `-h`/`--help` prints plain help without session discovery or tmux. There are no positional arguments. Exit status is 0 for an automatic skip, 1 for launcher failures, 2 for invalid arguments and 130 for interrupted setup; after attachment, 0 means detach or successful manual completion and 1 means attachment failure. Automatic normal session exit returns internal status 20 to the Dots startup hook, which exits the outer shell. This status is not used for skipped startup. Diagnostics go to stderr, and successful attachment hands the terminal to tmux. See [startup and opt-out behavior](shell-init.md#termux-tmux-startup).

### Android status scripts

Androidots provides `termux-wifi-status`, `termux-cell-status`, `termux-notification-status`, `termux-location-status` and `termux-volume-status`, independently of the Dots command dispatcher. Volume is read-only, defaults to media (`music`) and accepts `--stream music|ring|notification|alarm|system|call`. All five support icons, text, JSON, getters, templates, cache controls and static Bash/Zsh/Fish completions. See the [status command contract](https://github.com/5nik7/androidots/blob/66bbe8bfd7a8a5c4fc7e69a837d79cd0cc256a6b/docs/termux-status.md).

## Unified theme entry points

On native Windows, `dots theme set ID --dry-run` and `dots theme refresh --dry-run` preview the target Windows accent and Explorer background. The existing [theme plugin commands](themes.md#windows-accent-and-file-explorer) manage selection for each one.

`theme` is equivalent to `dots theme`. In addition to existing full-ID routes,
`dots theme FAMILY [FLAVOR] [show | set | init | COLOR [FORMAT]]` is implemented. Generated
`FAMILY` commands forward to this route; bare commands show usage and bare flavors
list shared colors followed by the native palette. `--all` covers every flavor.
`--native` limits colors to the upstream palette. `--styles` and `--syntax` select
separate reports. `--raw` writes shell assignments and `--array` writes one JSON
array of color records. Use `-F FORMAT` for a different value per row.
See [formats and migration](themes.md#color-formats-and-exports).
`set` is always explicit. `refresh --commands-only`
rebuilds generated commands without activating a palette. Help and completion
read the same theme metadata without executing generated wrappers. See
[family shortcuts](themes.md#unified-commands-and-family-shortcuts) for compatibility
flags, defaults, collision handling and logo behavior.

## Dots environment and theme collection

`dots env [NAME] [--json]` reports resolved Dots settings and paths with provenance.
A named query is a plain scalar; JSON has version 1 and values/source records.
The human view groups current theme, settings and paths, with semantic colors,
boolean explanations and source labels. Narrow terminals stack fields and wrap
complete values, abbreviating the home directory as `~` in human path fields.
Unforced redirected listings retain full paths in `NAME=value [source]`;
color controls never decorate named scalar or JSON results. See
[environment views](shell-environment.md) for presentation details.
`theme` and `dots theme` without arguments show the selected palette; `current`
remains scalar. `dots theme` also provides `list`, `switcher`, `install`, `update`, `remove`,
and `plugins`. Plural first-party routes have been removed. See
[decision 0016](decisions/0016-core-command-families-and-file-identities.md).
The old standalone `current_theme` wrapper is removed; use `dots theme current`
for the selected ID, `theme` for its palette preview, and `theme init` for shell
color initialization.

## File and Git color operations

`dots theme colors` / `theme colors` exposes `styles`, `syntax`, `type`, `mime`, `extension`, `git`, `match`,
`parse`, `export`, `set` and `reset`. Queries are read-only; edits save journaled
shared or per-theme overrides, with optional `--apply` to refresh the current theme.
See [file color syntax and data contracts](file-colors.md). Static metadata and
Bash/Zsh/Fish completion include operations, bundled/shared style keys, query
formats and attribute flags. The `file-color-key` metadata provider reads those
rule keys without executing a theme-family extension.

`theme colors` and human `theme show ID` list the current source colors in a
[table](themes.md#color-tables) with the theme and flavor above both columns.
The displayed theme’s background stops at the table border. The
[color block setting](configuration.md#theme-color-tables) accepts single glyphs,
multi-glyph blocks, `inset-solid` for a backed `󰚍` between `█` and `▌`
and `solid-2` for two background-colored spaces. Single glyphs, the thick frames
`▐█▌` and `▐██▌`, and `inset-solid` include one space before the configured gap.
`theme colors styles` and `theme show ID --styles` show file types, MIME,
extension and Git rules. `theme colors syntax` and `theme show ID --syntax`
show the sample. The Theme menu offers all three reports. Use Alt-C in the
switcher to cycle through them. See [human color views](file-colors.md#human-color-views)
for published query defaults, JSON and redirected TSV behavior.

Presentation adds `--color=none` as an alias for `never`. The global flag still
precedes Dots routes; family commands also accept it anywhere in their arguments.
The spaced family option `--color NAME` retains its palette-query meaning.

Generated theme shortcuts use `name-theme` when an existing executable owns `name`; for example, `ristretto-theme` forwards to `dots theme ristretto`. If both names are occupied, no shortcut is generated and explicit theme routes remain available. `dots theme refresh --commands-only` reconciles names and completion without selecting a theme. See [shortcut allocation](themes.md#unified-commands-and-family-shortcuts). This adds no static Dots route, flag or menu action.

### Human resource fields

First-party human views render file/directory fields with published Dots file-type,
extension and MIME styles plus optional resource icons. Existing `--color` and
`--icons` controls apply; no new flags or routes are introduced. Raw path queries,
JSON, exports, completion, initialization code and documented redirected formats
remain undecorated. Theme panels retain their own palette. The sourceable Bash
helpers `dots::resource PATH [DISPLAY [KIND [MIME]]]` and
`dots::resource_row LABEL PATH [DISPLAY [KIND [MIME]]]` are presentation-only:
they never resolve a theme or alter a resource. See [presentation](presentation.md#filesystem-resources).

Git human output distinguishes owned repositories with the shared `git.repo_owned` role using local fetch-remote ownership metadata; see [Git theme colors](git.md#theme-colors). This does not add fields to JSON output or change publish/sync policy.

The bundled `starship` integration is available through existing `dots theme plugins` routes and completion. Enabling it permits palette-only updates on publication/refresh; it does not activate a Blastoff theme. See the [Starship/Blastoff adapter](theme-plugins.md#starship-and-blastoff-starship).

The existing `dots files link dots:git`, installation, mapping apply and stash
restore paths also preview/select the fixed Git platform companion. Direct Git
linking retains its installation baseline for uninstall even when optional backup
snapshots are disabled. No new public route or catalog field is introduced.

## Implemented verbose operation flags

`-v`/`--verbose` adds human action details to file install/uninstall/add/link/remove (including `rm`), undo/recover/backups restore, stash/edit/check, and explicit `init --setup`. Root setup/restore scripts forward it; PowerShell also accepts `-Verbose`. See [file operations](files.md#verbose-action-details) and [setup](installation.md#options-and-output).

Theme set/refresh (including `--commands-only`) and switcher accept the same flag; standalone `theme switcher` is equivalent. These flags do not apply to scalar/query routes or ordinary shell initialization. Existing discovery verbosity retains its listing semantics. Default output and structured schemas are unchanged; JSON suppresses additional details. [Presentation](presentation.md#verbose-operations) defines streams, progress and resource styling.

## Existing-source registration

`dots files add PATH [-g|--global]` imports into the active profile by default or into the checkout with `-g`. Both save the current profile's mapping. Use `--source PATH` to choose storage for a previously unmapped home file. Existing sources and links can be registered in place. `dots files link|ln SOURCE TARGET` accepts `-s/--source` and `-t/--target` and creates a missing target in an existing parent.

`dots files find` and `dots files fd` review existing links missing from the effective profile. Pass a directory positionally or with `--path DIR`. Both forms search recursively, and multiple roots can be combined. With no roots the command searches managed locations. Use `--dry-run` or `--json` for a preview and `--yes` to register eligible links. A new mapping takes the available normalized filename as its ID. Use `dots files edit RESOURCE --category NAME` to change its category. Add and Find are available in the Files launcher. See [Files workflows](files.md#add-link-and-find).

## Implemented file selection flags

The implemented `files add`, `link`, `stash`, `edit`, `remove`/`rm` and `show` routes
accept `--pick` and automatically select missing operands in a terminal. The
[interactive file picker contract](files.md#interactive-file-pickers) defines
candidate filtering, multi-selection, previews, `--pick --dry-run`, flag conflicts
and fallbacks. `files browse` shares this selector. Existing explicit-operand and
machine-output routes retain their contracts; recovery still requires IDs.

## Native PowerShell command surface

`bin/dots.ps1` dispatches the first-party file, Git, environment, theme and Anodize families through native Python controllers. `theme.ps1` and `anodize.ps1` are standalone aliases. `dots completion powershell` emits the native completer; static built-in headers are shared under `lib/dots/metadata/`. First-party flags retain their CLI spellings, including `-v`/`--verbose`, `--pick`, `--json` and presentation switches. `dots theme init --shell powershell` emits native palette initialization. See [native PowerShell](powershell.md) for dependencies, platform exceptions and pending acceptance.

Live-framework native extensions may be `.ps1` or `.exe`; `.exe` metadata is read from a sibling `.meta`. Help and completion never execute extension code. Duplicate routes remain errors and direct dispatch resolves the longest prefix. Native Windows refuses extensionless POSIX scripts with an explicit diagnostic. Every future first-party route/flag change must update both native and Bash dispatch/completion tests.

Anodize defaults new saves/imports to the user theme directory. `--builtin` saves
into repository themes; `promote ID` moves there, or `--copy --name NEW_ID` copies
under a distinct ID. Missing terminal inputs and explicit `--interactive` use
FZF-first selectors with separate operation approval. See the
[interactive contract](anodize.md#interactive-authoring-and-previews).

## Androidots location helper

`androidots/bin/termux-geo` is a standalone Android/Termux command, not a new `dots` dispatcher route. It provides device or supplied-coordinate reverse lookup, versioned JSON, scalar/template queries, cache-only reads, and static Bash/Zsh/Fish completion generation and explicit local installation. Its authoritative [command and completion reference](https://github.com/5nik7/androidots/blob/66bbe8bfd7a8a5c4fc7e69a837d79cd0cc256a6b/docs/termux-geo.md) owns flags, fields, exit statuses, destinations, and service restrictions. Coordinate-only queries bypass geocoding; help/completion never acquire location.

Timeout diagnostics identify device acquisition, address lookup, stdin reading, or cache locking. Overall deadlines and HTTP connection/request timeouts return status 124 with empty stdout in machine modes.

Usage/help colors headings, command syntax, options and examples through the shared Dots presentation tokens. Existing color controls apply; redirected help is plain by default and generated completions remain undecorated.

## Windows location

`dots location` prints the current city for use in PowerShell or scripts. Use `--refresh` for a new fix, `--cached` for an offline read, and `--json` for structured output. Both weather entry points use this provider automatically on native Windows. See [current city on Windows](wttr.md#current-city-on-windows).

## wttr weather

In a terminal and the List popup, `wttr config list` shows the [active temperature bands](wttr.md#temperature-table) from warmest to coldest, then [Day, Night and Details tables](wttr.md#icon-and-color-tables) with the ID, glyph, condition and color in each row. Piped text and JSON retain the individual keys. In Zsh with fzf-tab, press Tab after `wttr config get icons ` to [preview the configured glyph and find a key by condition or code](wttr.md#shell-completion).

`wttr config` and `dots wttr config` open the native weather settings menu. Use `list`, `ls` or `--list` to print settings, `get [KEY]` to print one value and `set [KEY [VALUE]]` to edit a setting. A leading `--config` also accepts these actions. `wttr set` and `dots wttr set` are direct shortcuts. Get with a key prints the value immediately. Omit the key in a terminal to choose it in FZF. Set without a value opens a reviewed editor. Explicit values save directly unless `--dry-run` is given. Use `--json` for structured output and `--json-value` for typed input. `wttr get FIELD` remains a weather query. See [weather settings](wttr.md#weather-settings) for file selection, free-text completion and the three `unit_icon` presets.

**Implemented:** `bin/wttr` (Bash) and `bin/wttr.ps1` (native PowerShell) and `dots wttr` expose the same weather controller; `get`, `completion` and `browse` are discoverable Dots routes. They share static option metadata in `lib/dots/wttr/metadata.py`, a Python 3.11+ controller, colored help/progress, j1 JSON, scalar fields, widget templates, daylight/cache modes and transactional Bash/Zsh/Fish/PowerShell completion installation. See [the authoritative command/flag reference](wttr.md#commands-and-output) and `wttr -h`; the shared option metadata supplies case-sensitive short aliases to parsing, help and all four completions. Main/completion help has the authored blue-to-cyan theme-gradient banner and an icon-controlled title; completion never queries providers. Stock option groups, `format=VALUE`, moon and canonical single-slash service-page requests use bounded native curl and preserve upstream output. Stock descriptions drive Zsh/FZF-tab menus and other supported completion tooltips. Custom views and widgets support theme-based named temperature/icon colors, literal hex or ANSI 256-color overrides, combinable text attributes and attribution visibility. Temperature scales accept N cutoffs and N+1 styles. Widget/`--format` templates support accumulating style directives, dynamic icon/current-temperature/feels-like styles and reset; templates without directives retain automatic field styling. Human weather labels are aligned with configurable `label_gap` (three spaces by default); `Now` shows icon and temperature with a separate `Condition` row. Wind arrows point downwind, and location/wind/sunrise/sunset/humidity/precipitation icons are shared fields used in human views and templates. Named `[icons]`/`[icon_colors]` entries customize glyphs/styles, and matching widget color directives preserve manual styling. The location icon appears beside the city heading; humidity/wind/precipitation/sunrise/sunset icons follow their values with one separating space. Sunrise/sunset display fields omit leading hour zeros in human rows, widgets and scalar queries without changing raw JSON or daylight calculations; JSON/scalar/daylight output remains free of styling. Explicit location overrides configured `default_location`, then the Windows or Termux device city. Manual/default weather works through the shared controller on all platforms.

`wttr browse [LOCATION] [options]` and `dots wttr browse` open a cached-preview action menu with current/daily/hourly reports, session location/units and Refresh. The Weather entry in `dots menu` opens this browser. Main and nested Location/Units choices use [shared configurable menu icons and colors](configuration.md#keys-and-weather-menu-appearance), including selected rows. Report selection refreshes as needed; previews remain read-only. Failed refreshes may display clearly aged stale data within configured `max_stale`. Missing FZF/terminal support prints the ordinary report with a stderr explanation. Browser options, cancellation, context and fallback contracts are defined in [the weather browser reference](wttr.md#weather-browser).

### Generated theme file inspection

`dots theme files` defaults to `list [--app APP] [--json]`. Its read-only actions are `info FILE [--json]`, `show FILE [--source] [--raw]`, `path [FILE] [--source|--resolved]`, `check [--app APP] [--consumers] [--json]`, and `browse [--app APP]`. Standalone `theme files` and native PowerShell use the same controller. Artifact/app completion is data-only across Bash, Zsh, Fish and PowerShell. See [generated theme files](themes.md#generated-theme-files) for sources, destinations, status meanings and content limits, and [schema 1](specification.md#generated-theme-file-inspection) for machine contracts. The family command name `files` is reserved to keep this route unambiguous.


Theme-file `show` now supports directory entries and optional terminal syntax highlighting through the captured Dots bat cache. `check --consumers` opts into failures for confirmed read-only consumer differences; ordinary `check` retains file/link health behavior. Runtime activation is distinct from configuration evidence. Raw regular-file output is unchanged; see [previews and evidence](themes.md#directory-and-highlighted-previews).

## Platform profile and bootstrap commands

`dots profile [--json]` inspects current platform facts and resolved inheritance.
`dots profile list [--json]` lists available definitions and active layers. Both are
read-only. `dots env [NAME] [--json]` now includes application defaults, context,
PATH contributions and observed hook provenance in addition to settings/paths.
`dots init --bootstrap bash|zsh|fish|powershell|nu|xonsh` emits a standalone startup snippet;
printing it does not clone or install anything. See [profiles](profiles.md).

### Manage named overrides

| Route | Effect |
| --- | --- |
| `dots profile create PLATFORM@NAME [--description TEXT]` | Add empty overrides and preferences to this checkout |
| `dots profile edit PLATFORM@NAME [--description TEXT]` | Set the description or open the guided editor |
| `dots profile activate PLATFORM@NAME` | Validate the effective profile and save this checkout's selection on the detected platform |
| `dots profile deactivate` | Clear the selection while preserving the definition |

Use `--dry-run` to preview or `--yes` to approve an explicit change. Add
`--json` for one schema-1 result, or `-v` / `--verbose` for human scope details.
Interactive create, edit and activate support `--pick` instead of an ID.
Cancel leaves the plan unapplied. A malformed ID or invalid selection fails with
status 2. Completion uses `profile-id` for all definitions, `profile-name` for
named edits and `profile-local` for valid activation candidates.
See [named overrides](profiles.md#named-overrides).

## Profile and debug diagnostics

The implemented `profile show|layers|paths|env|files|commands|check [ID]` and
`profile list|check` routes provide read-only inspection. Their flags and
selection semantics are described in [profiles](profiles.md#profile-inspection-subcommands).
`debug check|startup|path|command|cache|test|record|alert|demo` uses the shared native controller,
static command headers and contextual completions; see [debug commands](debug.md).
Bare `debug` shows group help. No diagnostic silently activates or repairs state.
The static `debug startup --json` plan lists candidate early, tracked and private overrides in `profile_hooks` in load order. A listed path can be absent.
`dots debug path -s|--short [TEXT]` prints the ordered PATH and highlights matching text.
`dots debug command -a|--all NAME` shows the active shell alias or function first, then every PATH directory in order. It appends the requested executable name wherever it occurs and dims directories without a match.
`-s|--source NAME` shows the selected alias declaration, function definition or script.
`-e|--edit NAME` opens its known writable source file. See [examples and shell shortcuts](debug.md#short-path-listings-and-command-sources).
`dots debug alert [--type regular|finished|plan-ready] [--json]` sends a real test toast and configured vibration on Termux, including with `--json`. It defaults to regular settings. Use `--type plan-ready` to test the implementation prompt. The command reports each API result without creating a Codex event. It stays outside curated self-tests and the read-only Debug launcher. See [the alert test](debug.md#test-codex-alerts).

`dots debug progress [all]` runs the spinner gallery followed by the bar
gallery. It accepts the same switches as the individual galleries.
`--duration` applies to each family and `--loop` repeats both. The combined
JSON document uses `kind` of `progress` and groups the two preset arrays
under `presets.spinner` and `presets.progbar`.

`dots debug spinner [all|ID|NAME]` and `dots debug progbar [all|ID|NAME]`
[preview presets](debug.md#preview-spinner-and-bar-presets). Both default
to all and accept `--static`, `--duration SECONDS` (1–60, default 4),
`--loop` and `--json`. The JSON document carries `version` 1, `mock` true,
`kind` and a `presets` array of string `id` and `name` values. Both previews
use the same terminal eligibility, exit statuses and appearance controls
as the animated demos. The Debug menu hands off the terminal for each.
`dots debug spinner 22` and `dots debug spinner counting-rods` select the same five-frame sequence.

`dots debug demo [progress|spinner|pkgs|git|files|messages|help|all] [--static] [--duration SECONDS] [--loop] [--json]` previews fictional output through the real renderers and current preferences. Bare `demo` lists examples. Animation defaults to four seconds; duration accepts integers 1–60 for progress/spinner/all, with `all` sharing the total budget. Looping is limited to progress/spinner in usable terminals. Static/redirected/dumb-terminal views render immediately; JSON is versioned inert fixture data. No operation, discovery, hook, alert or settings mutation occurs. Exit statuses are 0 for completed mock views (including mock errors), 2 for invalid arguments and 130 for interruption. Debug → Output demos provides static readers and terminal handoffs for animation. Configuration assessment: reuse current presentation preferences; no separate demo settings. Installer assessment: existing checkout-linked bin/shared Python delivery covers both native frontends. Owner: `dots-debug-maintenance`. See [the gallery](debug.md#mock-output-gallery).

File selectors use `termux:NAME` and `windows:NAME`, with `--repo termux|windows` for source filters. Legacy `androidots`/`windots` CLI names are rejected with a replacement hint; historical receipts remain recoverable. See [platform file identities](specification.md#canonical-platform-file-identities).

### Detailed debug and PATH recording

Debug human reports use nested trees. `startup` adds `--view tree` (with `sequence` as a compatibility alias), `--detail files|changes|deep`, `--changes LIST`, repeated `--file`/`--name` filters, `--depth`, `--limit`, `--min-ms`, and explicit `--show-values NAME`. Display filters preserve the full JSON capture. `path` adds `--history`, `--entry PATH`, bounded display depth/rows, and explicit `--live|--isolated` startup reconstruction with shell/login/run/timeout options. `record start|stop --shell SHELL` emits native code for explicit evaluation; `record status [--json]` reads existing session evidence. See [debugging](debug.md) for coverage and sensitivity limits.

## Wiki commands

`dots wiki` shows navigation and checkout freshness. Its routes are `list`, `show`, `search`, `browse`, `open`, `edit`, `path`, `check`, `build` and `init`. Completion reads page IDs and navigation categories from the manifest. `dots wiki show PAGE [HEADING]` reads a whole page or one section with its subsections. After the page ID, Tab completes headings from the exported page, or from the canonical document when `--source` precedes the cursor. See the [Wiki guide](wiki.md#reading-and-navigation).

`dots git wiki info|status|sync|publish` selects the separate wiki repository. Top-level Git info/status/sync/publish accepts `--no-wiki`. The generated command reference and `dots(1)` manual read public static command metadata, including global options and declared operands.

`dots wiki search QUERY --topics` ranks current source pages/sections offline; ordinary search retains literal exported-file matching and its JSON contract. `dots wiki browse [--query QUERY]` reads source pages, sections and whole documents without requiring an exported checkout. Topic JSON and ranking are documented in [wiki search](wiki.md#wiki-search-and-topic-browsing). Menu review: **update** Wiki's Browse/Search selectors and add Configuration through the existing Config browser. Configuration review: **add** [Wiki output preferences](wiki.md#output-preferences), reusing shared semantic status, resources, CLI/menu formatting and popup controls. `dots-wiki-maintenance` owns the behavior and both frontends share the same controller.

## Blastoff and pkgs

When an APT upgrade fails on an unmet dependency, the compact result names
the package and dependency and includes APT's repair hint when available. When npm reports several
dependents for one package, `pkgs upls` and automatic global `pkgs up` use the
wanted version for the directly installed package in the selected scope.
See [package upgrades](packages.md#upgrade-and-scope).

On Termux APT, `pkgs` and `dots pkgs` prefer installed `akg` for installs, refresh and unrestricted upgrades. Package views show `akg (apt)` when using this frontend. `dots config set pkgs.termux_frontend pkg` opts out. Named and filtered upgrades and removals use the existing `pkg` path. `pkgs install akgur/NAME` selects an AKGUR candidate explicitly. Community packages can run scripts. See [frontend selection and sources](packages.md#termux-package-frontend) and [direct akg completion](shell-init.md#termux-akg-completion). Automatic pkg APT upgrades use `pkg --check-mirror upgrade --fix-missing -y` with one forced check per plan. Termux pacman keeps `pkg upgrade --noconfirm`.

Go upgrades query latest module versions and run `go install PACKAGE@latest` only
for newer eligible tools. Current/newer installed versions are left alone; the
compact progress line names each tool before Go emits output and shows quiet time.
Dry-run performs the same bounded version checks without installation. Native
flags remain literal; explicit replacement recipes retain their own semantics.

Package aliases: `in` → `install`, `un` → `uninstall`, `up` → `upgrade`, `xup` →
`export --update`, `upls` → `upgrade --list`. Both `upgrade ls` and `upgrade --list`
report available updates without transactions; `--json` exposes per-manager query
status and version rows. `cleanup [FILE] [--dry-run | --json]` reviews the active
profile manifest by default; removal requires eligible current pip ownership,
FZF selection and separate confirmation. Its `--yes` bypass is intentionally
unavailable. These routes share standalone/Dots parsing and static completion;
native Windows retains package-operation refusal. Configuration review: **update**
existing native npm recipes for custom Codex installs, no new controls for these
routes. Menu review: **add** upgradable report and reviewed cleanup terminal action;
aliases reuse canonical actions. Owner: `dots-pkgs-maintenance`.

The [FZF package pickers](packages.md#package-picker-rows) in `pkgs` and `dots pkgs` favor package names while keeping descriptions searchable. This applies to typed input, `--query`, `search QUERY` and bundled fuzzy package completion.

`dots blastoff [ARGUMENTS...]` and `dots pkgs [ARGUMENTS...]` expose every bundled application subcommand, with equivalent standalone `blastoff` and `pkgs` entry points. Both routes preserve argument boundaries, stdout/stderr and application exit codes; application help works at any supported position. `dots help blastoff` and `dots help pkgs` expose static Dots metadata without executing the applications. Metadata, the generated command reference and contextual Dots completion derive from the bundled grammars through `tools/generate_bundled_apps.py`.

In terminals and Dots menu readers at least 30 columns wide, `pkgs` and `dots pkgs` show the [PKGS wordmark](packages.md#output) once above application help, upgrades, upgrade dry-runs and upgrade listings.

Examples: `dots blastoff theme list`, `dots blastoff --dry-run theme apply local:dots`, `dots pkgs install --manager npm --global typescript --dry-run`. Application color flags follow the route; raw and JSON output are forwarded without decoration. See [application commands and platform boundaries](bundled-applications.md). Native Windows pkgs uses `--manager winget` with `--scope user|machine`; community-source exact IDs and version pins share the existing workflows. See [package workflows](packages.md) for installation without an extra `--yes` (named targets or accepted picker selections), unattended user-wide `upgrade` and repository `refresh`, Go support, native `pkgs` configuration, `format [--manager]`, `export [--output FILE] [--update] [--include-dependencies] [--pin-versions]`, `manifest FILE [--json]` and `restore FILE [--dry-run] [--yes] [--json]`. Human installs, removals and upgrades show compact progress, one result per manager, short diagnostics and skip counts; dry-run retains full plans. Successful installs/removals add one Installed/Removed field naming requested targets; removals retain manager/scope/target review and confirmation. The `un` and `remove` aliases share this view. Compact upgrades add Updated names from bounded installed-version snapshots, showing none/unavailable explicitly; raw/redirected/dry-run paths add no snapshot queries. Compact npm deprecations and the exact routine force/allow-scripts notices are hidden without hiding other warnings/errors. Compact uv-tool upgrades omit the hardlink-to-copy performance notice. Pip prioritizes failed-command errors and summarizes dependency conflicts once with a pip check hint. Package views use `colors.pkgs`. Manager names default to bold theme `accent` and package names to bold theme `bright_magenta`. FZF shows the package name, applicable markers and a theme `light_foreground` description. Middle dots and shortcut hints use `colors.pkgs.muted`. The sharp preview border uses theme `lighter_background` when available. The FZF install picker and bundled fuzzy install completion start with the preview visible and installed packages hidden. Ctrl-X toggles the preview. Alt-I reveals installed packages, and `--installed` opens the installed-only inventory. The native Windows install selector offers a show/hide action. Uninstall omits the installed marker. See [package picker rows](packages.md#package-picker-rows). Inactivity retains the manager, stage, target and timer. Skipped suffixes use the theme muted foreground separately from the result status. Pip shows packages, native download bytes (25.1+) and build stages. Npm shows native metadata/fetch/script activity; both add elapsed silence after 15 seconds without output. Selected global npm upgrades use targeted installs without a blanket force flag; project upgrades retain native update semantics. Automatic unnamed global upgrades query native candidates and skip already-current ordinary targets; explicit targets and custom recipes retain their behavior, and query failures prevent default installation. Automatic Termux pip and uv-tool upgrades use compatible wheels (`--only-binary=:all:` and `--no-build` respectively), retaining compatible installed versions when newer dependencies need source builds; named targets, replacement recipes and explicit native build/binary controls retain their behavior, including uv settings already saved in tool receipts. Automatic gem upgrades skip the RubyGems self-update when the selected installation disables it. Eligible gems still upgrade. The existing `pkgs.upgrade.gem_system` setting controls the built-in self-update, and verified RubyGems version changes join the Updated field. Ordinary pip upgrades continue after failed package recipes, retain nonzero status and list failed targets plus verified successful updates. Manager hooks and replacement recipes retain their boundaries. Successful compact global npm installs/upgrades offer separate default-no script approval, checking installed metadata and rebuilding only the reviewed exact version with a one-run name-specific allow flag. --yes never approves scripts; no npm policy is saved. Verified script runs are remembered only for unchanged installed trees; version/file drift or reinstalls require review again. Receipts are finalized after the successful rebuild batch so nested builds are included in parent fingerprints. No-terminal, raw, project and custom-scope commands retain native instructions. See [blocked scripts](packages.md#blocked-npm-install-scripts). `--raw` selects full command/skip details and byte forwarding; ordinary redirects retain their full output. `--ignore-skip` explicitly overrides direct-target exclusions. Metadata/completion cover these routes on both frontends. Menu review: **update** upgrade with review/Run, add export/update-manifest/inspect/restore/Config, use the current profile root for filenames, and return on Escape. Leave the stdin formatter CLI-only. `export --update` defaults to the active profile manifest and authorizes the guarded merge/write without an extra `--yes`, preserving edits and backups; `git publish --update-packages` includes an explicit manifest refresh without expanding staging for other files. Configuration review: **add** guarded native `pkgs` controls, owned by `dots-pkgs-maintenance`.

`pkgs up` and `dots pkgs up` show overall progress to tenths of a percent during compact upgrades. APT package operations, direct pacman transaction counts and Go version checks advance the bar within a manager. Linux and WSL sudo password prompts own the terminal during authentication. Successful Termux RubyGems self-updates omit Bundler's private-file readability warnings from compact output. See [upgrade scope and sudo behavior](packages.md#upgrade-and-scope).

Current/theme-list/save/backup-list/doctor views in Blastoff and help/operation-preview/list/managers/doctor views in pkgs share [Dots report formatting](presentation.md#application-reports) in terminals and popup readers. Use `dots --color=always blastoff current` or `blastoff current --color always` to force report colors; a route-local application flag takes precedence over the Dots prefix setting. `DOTS_ICONS` controls resource icons independently. Ordinary redirected text, JSON, raw TOML and completion output retain their existing formats.

## Application plugin migration and menus

`dots files migrate apps` (also `dots files migrate-apps`) previews supported legacy application installations. `--yes` applies through the installation receipt and Store; `--dry-run` always wins and `--json` uses schema 1. It installs only application assets, retains backups and leaves unrelated configuration/themes untouched. `dots menu blastoff` and `dots menu pkgs` open common workflow families with the existing menu modes, terminal handoff and native availability rules. See [plugins](plugins.md).

Codex attention setup is an explicit repository maintenance helper, documented under [tmux notifications](themes.md#codex-attention-notifications); it adds no public `dots` route or completion entry. Menu review: setup stays a direct maintenance operation because installing lifecycle hooks requires its preview and Codex's `/hooks` review. The existing session picker is updated for everyday attention navigation and acknowledgement; it does not install or trust hooks.

## Todo goals

`todo edit LABEL --editor` opens the chosen field in `$EDITOR`.
`--field FIELD` skips the chooser. For example, `todo edit LABEL --field notes --editor`
replaces notes while `todo note LABEL --editor` opens an empty buffer to append.
Both `todo` and `dots todo` accept `--editor` and `--no-editor` on the browser,
`browse`, `edit` and `note` routes. They override [the saved preference](configuration.md#todo-editing)
for interactive input. Use [literal updates](todo.md#edit-in-your-editor) without
these flags in scripts.

The [Codex synchronization workflow](todo.md#codex-synchronization) adds the following shared routes. The standalone form also accepts `--project PATH` or `--global`. New reports support `--json`. Reviews and confirmations use `--dry-run` and `--yes`. `sync` runs directly and can update linked work.

| Route after `dots todo` | Effect |
| --- | --- |
| `codex [ID \| --thread THREAD] [--query TEXT] [--archived]` | Read cached tasks or details. Only standalone `todo codex` accepts `--all-projects`. |
| `codex ID` or `codex --thread THREAD` with one action | `--open` resumes interactively. `--save` imports the title. `--promote N` saves a numbered step. `--objective TEXT`, `--plan-text TEXT` and `--revision ID` edit private state. |
| `link ID --thread THREAD [--replace]`, `unlink ID` | Bind, transfer or detach a scoped association. |
| `run ID [--objective TEXT] [--save]`, `pause ID` | Activate, save paused or pause a linked native goal. Activation may start work immediately. |
| `sync [--history]`, `sync --status` | Discover tasks and reconcile scoped links, or inspect the offline snapshot. |
| `conflicts [ID]` | Read pending choices. To resolve one use an ID, `--field title\|objective\|status` and `--resolve todo\|codex\|merge`. Only merge accepts and requires `--value TEXT`. |
| `service ACTION` | `enable`, `disable`, `start`, `stop`, `status`, `uninstall` or long-running `foreground`. Foreground requires non-JSON invocation. |

Every Todo goal operand above and below accepts a [saved label](todo.md#choosing-a-label), exact alias, UUID or unique UUID prefix. `add TITLE [--label LABEL]` generates a name from the title by default. `edit LABEL --label NEW_LABEL` renames it. Type `todo note LABEL [TEXT]` or choose a goal with Tab. Styled Zsh fzf-tab searches titles and labels and inserts the selector alone.

`labels [--set FULL_UUID=LABEL] [--expect TOKEN] [--dry-run | --yes] [--json]` reviews all missing labels, including removed goals, in the selected scope. Repeat `--set` for corrections. Save only with `--yes`. The optional token rejects a stale review. The separate JSON mapping preserves existing goal exports.

Both [Todo goal pickers](todo.md#popup-and-agent-handoff) use completion checkboxes, a title, status and a trailing label. Older records use an alias or abbreviated ID. The preview includes the full UUID, priority and due date. Edit offers label changes. Bulk assignment stays in the CLI to require explicit scope-wide review. [Config](configuration.md#todo-synchronization) controls the two glyphs and their styles.

**Alt-T** opens the task browser and review actions inside Todo. Bash, Zsh, Fish, PowerShell, Nushell and Xonsh share the added vocabulary and offline thread candidates. The [sync settings](configuration.md#todo-synchronization) control supervision and the human task views.

`dots todo` always selects the active Dots checkout. Standalone `todo` automatically selects the nearest Git/configured project or global goals; only standalone invocation accepts scope overrides. The core goal routes are add/labels/list/show/edit/note/start/done/reopen/remove/restore/next/brief/plan/browse/path. Bare terminal invocation browses, while redirected output lists active goals. The tmux goal browser keeps a one-cell outer margin and grows its bottom preview into the space left by current search matches. Crowded or empty results use the compact four-row preview, shrinking further on short terminals. Project mutations retain the project-name tag and backfill missing tags throughout only the selected project, including completed/removed records; reads never repair tags. Todo human views use a two-space base indent. Human lists put labels (or legacy aliases and short UUIDs) above titles, use compact Project/Goals fields and separate goals with a blank line. Titles, aliases and high priority use bold theme bright_magenta, accent and warning respectively; open status uses bold theme bright green throughout human views. See [todo](todo.md) for the authoritative workflow and options; static help/completion headers are generated from the shared todo command definitions.

`plan ID [--new] [--dry-run]` opens/resumes a named Codex planning thread for the goal's complete subtree; the normal command launches, while `--dry-run` only previews. `brief ID` exports an undecorated `/plan` interview, save and implementation prompt with an optional `$dots-todo-planning` reference and complete fallback instructions. Neither generating a brief nor launching planning changes goal status. After leaving Plan Mode, **Implement the plan** saves/reconciles linked subgoals and implements the work with progress tracking; **Save these goals** saves only. Popup-launched tmux windows use the Todo icon while Codex retains the descriptive thread name; see [Codex planning](todo.md#plan-a-goal-in-codex).

Menu review: **update** the cooperating Todo popup and its launcher handoff with Plan in Codex (Alt-C), Print brief (Alt-O), and Copy brief (Alt-Y), available on selected goals and in the brief reader. Print and launch close the containing menu; copy preserves browsing. Stable IDs, inert previews, explicit removal confirmation, query/focus restoration and exact-client handoff use the shared menu adapters. No new tmux binding is installed. Bash, Zsh/FZF-tab, Fish and native PowerShell complete commands, fields, tags, goal labels, aliases and UUIDs in the invocation's scope; help and static completion perform no project discovery.

## Profile configuration commands

`dots config get fzf` reads FZF preferences. App-first and type-first spellings address one value. For example, `bash.colors.bg` and `colors.bash.bg` work with get, set, unset, explain, browsing and completion. `dots config list nvim colors icons` lists Neovim highlights and icons. Bare `files` returns profile file mappings. Use `dots config list --app files settings` for Files preferences and `dots config list env` for environment declarations. [Config aliases and preview examples](configuration.md#browse-by-app-or-by-type)

`dots config set KEY [VALUE]` opens the existing Config value picker/editor when VALUE is omitted in a usable terminal. It goes directly to the selected key, preserves profile/default scope and `--no-refresh`, and returns after reviewed Save or cancellation. Color options list active-theme colors with hex values, standard roles and custom input; native palette entries save `palette.NAME` references. Data/dry-run/JSON-value calls and noninteractive streams still require VALUE. Missing picker support produces an explicit-value diagnostic. The shared read-only candidate provider supports branches and typed values; see [Config popup editing](profiles.md#configuration-popup).

`config get`, `set`, `unset` and `explain` complete all full leaf keys by default through a shared read-only provider, preserving bracket-quoted native keys. Type `..` and press Tab for immediate branches with an empty FZF query, or `colors..` to start inside Colors. Selection consumes the trigger; a trailing-dot branch continues through its children on the next Tab. At a completed key followed by a space, Tab offers its Allowed values, including Dots settings, visual booleans and native weather enums, or global/native colors and cached Fonts glyphs. Zsh uses the existing fzf-tab picker. Invalid optional weather TOML leaves unrelated core keys available. Shared CLI/popup row alignment uses `formatting.{cli,menu}.label_width` (character cells, percentages, or `0` for spacing only), `label_gap` and `alignment`; see [examples and activation](profiles.md#shared-row-alignment). Width presets are available in value completion and Config editors. Human layout does not change scalar/JSON/completion records.

`dots config explain KEY` shows effective typed values, provenance, activation, allowed choices and applicable input syntax/examples. Its JSON adds `constraints` for application/formatting controls; scalar `get` stays exact. Config previews/details and enum editors use these declarations, as does `config set KEY VALUE` completion through the `config-value` metadata kind on both frontends. Size editors offer `auto`, `fit`, `fill`, percentage presets and custom values. `formatting.menu.popup.width`/`height` accept percentages or bounded fixed dimensions; `auto` preserves the existing layout.

`formatting.menu.popup` and `colors.menu.popup` control Dots popup position, border style and colors independently of shell FZF defaults. Placement defaults to `center`, the frame to `rounded` and its color to the theme `accent`. Set/unset use the ordinary config workflow and take effect when the next popup opens; no theme publication or tmux reload is required. See [popup settings and supported values](profiles.md#dots-popup-appearance).

`dots config` opens the config browser in a terminal and lists configuration when redirected. Implemented routes are `browse`, `list`, `get KEY`, `set KEY [VALUE]`, `unset KEY`, `path [NAME]`, `check`, and `migrate`. Every route accepts `--profile ID` and `--json`. Except migration, routes also accept `--defaults` for shared colors, icons, formatting and application defaults; it cannot be combined with `--profile`. Set/unset accept `--dry-run`; set accepts `--json-value`. Migration previews by default and applies only with `--apply --yes`; `--dry-run` always prevents writes. Metadata and contextual key/profile completion are shared by Bash and native PowerShell. See [configuration contracts and examples](profiles.md#profile-configuration).

Human results use the shared renderer; scalar paths/get values and schema-1 JSON remain undecorated. JSON contains `schema`, `profile`, and `path`, plus `config` for lists, `key`/`value` for gets, or `status`, `items`, and optional `transaction` for mutations. Invalid argument syntax returns 2, validation/operation failures 1, success 0, and interruption 130. The main `dots menu` launcher includes Config as a cooperating popup. Explicit key/value edits and migration retain their direct workflows.

Configuration objects and arrays render as Dots sections and resource cards. Use `dots config get files.termux --json` for a structured envelope. Scalar `get` and `path` outputs remain exact. `icons.*` and `colors.*` support get/set/unset, validation, dry-run, contextual completion and retained undo. `dots config path icons` and `path colors` locate the TOML files. `dots config browse` supports `--query TEXT` and `--client CLIENT`, plus profile/default selection. `browse --json` emits the ordinary configuration document without probing FZF or tmux. Bare `dots config --json`, explicit `list`, `get`, `path`, `check`, help and completion remain noninteractive. Missing FZF/popup support produces a styled report with an explanation.

The browser opens List/Get/Set. All lists smart endpoints across categories; each selected category lists its endpoints immediately. Icon and setting leaves open directly, while a color style opens its fg/bg/attribute fields. Get shows details; Set opens editing actions. Alt-F opens category/subcategory filters and key A–Z, Z–A or local-first sorting; Alt-G selects a category directly, Alt-A toggles individual leaf fields, Alt-S selects profile/default scope, Alt-N adds an environment declaration in Set only, and F1 opens help. Escape returns from fields to the endpoint list, then from nested dialogs; Ctrl-C returns 130. Typed edits and resets review the saved value, proposed result and destination before default-Cancel Save. Review sizing reserves both action rows before allocating the scrollable preview; Alt-P toggles it, including when a short popup starts with it hidden. The exact reviewed plan retains its drift guards and undo transaction. File actions hand off to existing workflows only for the active profile, without approval flags. Query/focus is retained by frame, action, scope and category. Bare `config get` and `config set` open their guided flows in a usable terminal; missing operands in data/noninteractive calls remain errors. See [the config popup](profiles.md#configuration-popup).

Config menu previews, Details and Save/Reset reviews abbreviate home paths as `~/…`, including path-valued settings and nested values. Editors and saved/data values remain exact; see [Config path display](configuration.md#edit-a-preference).

Terminal `config list` reports profile identity/alias and source, file-owner counts with `get` commands, and recursively indented configuration sections. Native weather glyphs and their styles appear together under Icons and come from the Weather configuration. JSON, scalar queries and ordinary redirected listings keep their existing contracts. Menu/configuration review: update the existing Config views and completion consumers, reusing shared CLI/menu preferences without a second settings store.

`dots config list [CATEGORY...]` selects one or more existing categories in the
requested order, for example `dots config list icons colors apps`. Repeated names
appear once; no names or `all` selects the complete report. Categories complete
after each operand. Existing terminal rows show published or consumer fallback
values with source notes, including styled FZF colors. Runtime-dependent values
identify their owner. Human icon listings also show inherited [tmux Codex markers](configuration.md#codex-indicators-in-tmux) and their sources. JSON and redirected output
retain their declared key set and values, filtered only when categories are supplied. See
[List categories](configuration.md#list-categories-and-fallback-values).

`dots config list APP [TYPE ...]` lists one application's configuration. Select one or more types in the same invocation, for example `dots config list tmux colors icons`. The equivalent `--app APP` form can appear among the type operands and selects an app whose name is also a category. See [app-scoped List examples](configuration.md#list-one-applications-configuration).

For Neovim, `--highlights simple|all` selects shared controls plus individual customizations or the complete native inventory in List, aggregate Get, and guided Get/Set. `--all-highlights` selects `all`. Human views default to `simple` and JSON defaults to `all`. Both modes accept exact native keys. [Neovim highlight controls](neovim.md#neovim-colors-icons-and-dashboard)

Use `dots config list --classic` for the indented terminal report or `--tree` for the boxed tree. The equivalent long forms are `--view classic` and `--view tree`. The terminal default comes from `config.list_view`. Slow terminal listings use the shared progress display selected by `cli.progress`. Both layouts color values by type, including members of inline arrays and objects. Color rows show the effective style and identify representative file samples such as `.tar.gz` and `.mp3`. JSON exposes the configured fields, including unset values. File mappings use a muted arrow, and literal environment-variable references use the accent color. See [List layouts](configuration.md#choose-the-list-layout).

`dots config get|set|unset profile.alias --profile ID` inspects or edits an additional profile namespace; it is also editable under Profile in the config popup and completes as a config key. Aliases do not inherit. `dots profile env [ID]` includes generated path values alongside literal application declarations.

For schema-2 file compositions, `dots files edit --platform NAME` edits that base profile; omitting it edits the active leaf. `--platforms` changes registry eligibility for both new and existing resources. `track` journals registry/profile updates together and returns a transaction for undo; it still installs no files. See [mapping semantics](files.md#stash-and-edit-mappings).


### Effective visual configuration

`dots config get|set|unset|explain codex.alerts.{regular,finished,plan_ready}.toast.FIELD` and the sibling `vibrate.FIELD` manage [toast](configuration.md#codex-warning-toast) and [vibration](configuration.md#codex-vibration) settings in native TOML. The Config popup and completion expose the same fields. Explain identifies inherited finished values for `plan_ready`. Config saves retain journals and send no alerts.

Use `dots config browse --query tmux.agents` for [agent rows and Codex title fields](configuration.md#tmux-agent-rows). [Git placement and appearance](configuration.md#tmux-git-status) use `tmux.git`. The [optional status title setup](tmux.md#agent-rows) adds `--status-title` to the existing Codex notification maintenance helper. Config edits alone leave Codex's native settings and hooks unchanged.

Use `dots config browse --query tmux.indicators` to edit [Codex indicators](configuration.md#codex-indicators-in-tmux), including Thinking, active and idle Plan mode and the implementation prompt. The `tmux.indicators.plan.enabled` setting controls visible Codex pane checks. Use `tmux.indicators.{copy,prefix,zoom}.enabled` to toggle each mode label separately. A green completion has its own `tmux.indicators.finished.text`. Human Config details and `dots config explain` show illustrative window markers without querying an account. Scalar and JSON values retain the stored preset. The [harness options](configuration.md#harness-icons-and-subagents) cover icon selection, foregrounds, counts, the selected-window flash duration and editor mode colors. Use `dots config set icons.tmux.harness.codex slice --profile termux` for a [weekly quota indicator](configuration.md#show-weekly-quota-in-the-harness-icon). Completion and the Config picker offer `slice` on each harness icon key. Use the [status presets](configuration.md#choose-a-status-icon) to choose which triggers replace it. Browse `dots config browse --query digits` for independent [number styles](configuration.md#choose-number-styles) on Termux tabs, tmux sessions, windows and agent counts.

`dots config explain KEY [--app cli|tmux|yazi|fzf|gum|starship|gitmux|nvim|wttr]`
reports an individual icon/color field’s effective values, sources and supported
consumers. It accepts `--profile`, `--defaults` and `--json` and remains read-only.
`dots config refresh [--dry-run] [--json]` refreshes the active profile’s visual
preferences while preserving the current theme. It also retries failed consumer
notification. Visual `config set` and `config unset` refresh affected active
consumers automatically; `--no-refresh` saves only. Existing scalar and get/list
JSON contracts are unchanged; mutation JSON adds a `refresh` result when used.
Typed-control dry-runs use the same preference classification as the Config editor, including next-invocation activation for Markdown rendering; neither frontend publishes during a preview.
Attempted publication or consumer failures return nonzero after preserving the
saved setting. Missing optional consumers and absent theme publication are
reported explicitly. The existing Config browser adds effective Details and a
reviewed Refresh action. See [visual configuration](profiles.md#effective-visual-values-and-refresh).

Configuration reads resolve recognized keys through their effective layers and return null when unset; unknown keys remain errors. Native `wttr` uses its active TOML. See [typed controls](profiles.md#application-and-formatting-controls). Todo list/browse accept `--list-type tree|regular` for human views; JSON/Markdown remain unchanged.

### Selective checkout setup

On Windows, setup reports a missing previously verified Anodize build in
the plan. An implicit default can skip the component. Explicit and saved
selections that require it block preparation. A blocked JSON install
returns the plan with `status` set to `blocked` and exits nonzero.
See [Windows setup recovery](installation.md#missing-anodize-executable-on-windows).

`dots files install/uninstall` and `dots init --setup` share the terminal-default wizard. Repeated `--component` and `--resource` select components/catalog IDs; `--interactive`, `--non-interactive`, `--no-clear` and `--no-logo` control invocation. Install accepts `--with-dependencies` (the default), `--no-dependencies` (report only), `--offline`, `--save-choices`, `--fonts FILE` and repeated `--font-target`, alongside existing source/package options. See [installation](installation.md#component-selection-and-preferences) for exact defaults, native parameters, approval and output contracts. Configuration review: **add** `setup` controls with next-invocation activation; **update** WinGet manager choices. Menu review: **add** Files Install/Uninstall terminal actions without `--yes`; **update** native package capability checks. Owners are Files, Package and Fonts maintenance.

### Configuration key migration

`dots config migrate --keys [--all-profiles]` previews canonical key renames;
`--apply --yes` saves them through a retained file transaction. `--all-profiles`
includes defaults and all declared profiles and cannot be combined with
`--profile`. Without it, migration addresses the selected profile. Application glyphs, their color fields and consumer-specific overrides migrate to their application and renderer keys in the declaring layer. The legacy
`config migrate` operation remains separate. See [key migration and recovery](configuration.md#canonical-keys-and-completion).


## Backups and safe links

`dots bak` / `bak` provides create, list, show, restore, delete, prune, import and browse. Creation moves by default; restore retains backups. Delete/prune remove proven owned UUID containers when no other files would be lost. Blastoff snapshots share this catalog; its legacy pairs remain readable. `dots link` / `dots-link` / `.ln` provides backed-up links with ln-style targets, exact `-T`, relative and allow-missing modes. Both support dry-run, quiet and JSON. See [backups](backups.md) for examples. Files installation adds `--no-backup` and `--offline`; bootstrap entry points are in [installation](installation.md#fresh-machine-bootstrap).

### Preference import and layout migration

`dots config import SOURCE [--profile TARGET]` previews a portable appearance merge across schema-1 and schema-2 scopes. Omit the target to import into shared defaults. Use `--apply --yes` to save noninteractively or the terminal Cancel/Save review. `dots config migrate --layout unified` previews a single-file migration for the active profile. It also accepts `--profile NAME`, `--defaults` or `--all-profiles`. Bare `--layout` retains the older separation workflow. Both routes support JSON and retained undo. [Configuration migration and import](configuration.md#preference-files-and-appearance-import).

Bak contextual completion covers standalone `bak`/`dots-bak` and `dots bak`, with
commands, flags, choices, paths and catalog IDs through all six shell adapters.
