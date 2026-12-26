# Git commands

**Status: Implemented in Bash and the native Python/PowerShell controller; native Windows runtime and visual acceptance remain pending.**

`dots git` shows static help for `info`, `path`, `wiki`, `submodule`, `submodules`, `status`, `publish`, and `sync`. These commands
start at the dots repository regardless of cwd. `-C DIR` / `--directory DIR`
selects the repository containing another directory, without climbing to its
outermost parent. Registered submodules are traversed independently of the file catalog and its
platform/private exclusions. A declared wiki is included as a separate associated
repository; `--no-wiki` excludes it from top-level info/status/sync/publish. Missing repositories are never
initialized by inspection or publication.

Use `dots git -s` for status or `dots git status -s` for the short view. The root also accepts `-o/--owner`, `-H/--host`, `-r/--repo`, `-p/--protocol`, and `-R/--url` as scalar queries. Add `--https` to project a supported SSH fetch URL to HTTPS. `--remote NAME` selects the inspection remote. `dots git path` prints the repository root and supports the same `--get`, `--format` and `--list-fields` queries as git-it.

## Git status for tmux

Use `dots git mux` for a fresh snapshot of the **caller's directory**. It works
with local Git and Python, including from PowerShell. `git-it mux` and
`dots git it mux` provide the same view through the optional Bash plugin.
The [tmux widget](tmux.md#status-rows) follows the active pane in the background.

```sh
dots git mux
dots git mux --plain --width 40
dots git mux -C ./plugins/git-it --scope parents --json
dots git mux --scope children --depth 2 --timeout-ms 2000 --no-stats
```

The default output is a single escaped tmux segment, for example
`󰊤 main !1 ?2 +45-4 ·  git-it main +1` in a plain preview. The first
checkout has one modified file, two untracked files and an unstaged diff of
45 insertions and four deletions. The child has one staged file. `--plain`
removes markup. `--width N` limits either view in display cells. `--json`
returns the [full snapshot](specification.md#git-mux-snapshot), including
clean repositories, independent of display width. Use one output option.

The active checkout leads. `--scope both` follows the registered parent chain
and walks descendants of the active checkout breadth first. Choose `parents`,
`children` or `current` to restrict it. `--depth N` applies independently in
each direction (0–32, default 8). Zero selects the current worktree alone.
Unrelated enclosing repositories, siblings and the associated Wiki stay out.
Each edge needs an unambiguous local registration and an indexed Git link.
Inspection never initializes a checkout or fetches remote data.

Parents supply context. Changed children appear by name. The [tmux widget](tmux.md#project-headings-and-window-numbers) shows a submodule’s branch only while it has focus. The command preview follows the configured layout. `↕` counts changed
links in the parent, independently of its files or the child's file counts.
`…N` summarizes pending, unavailable or condensed entries. The default
limits are 64 repositories and 3000 ms. `--no-stats` skips unstaged tracked
line counts. The [Config controls](configuration.md#tmux-git-status) set
layout, colors, icons, bounds and placement.

Exit 0 includes a directory outside Git, which gives empty text or an empty
JSON snapshot. Exit 1 means incomplete inspection. Read `complete` and the
reported reasons before using the result. Exit 2 covers usage, conflicting
Git context variables and invalid settings. Exit 3 covers a missing dependency
or directory. Diagnostics go to stderr.

## Output views

Git help and human reports start with one blank line. In a repository tree, a single
`│` row separates the root from its submodules and another precedes the wiki.
Adjacent submodules have no spacer row. When a wiki follows, the last direct
submodule uses `├`. Otherwise it closes the branch with `└`. A repository
displayed on its own has no outer guide beside its metadata or changed files.

Terminal reports use `git.view`, initially `default`. Select a view for one command with `--view default|short|verbose`, `-s`/`--short`, or `-v`/`--verbose`. Conflicting selectors are errors. These options work across status, info, publish, sync, registered/named submodules and Wiki routes. Tree `--details` remains a compatibility spelling for verbose output.

| View | Status and operation reports |
| --- | --- |
| `default` | Compact repository/branch/state/cached tracking header, followed by one counted heading per distinct status and a file list nested beneath it. The root status box summarizes working-tree and index changes. Renames show `old → new`. |
| `short` | Compact headers, a state-count summary such as `States  [ M] (2) / [??] (1)`, and Git-style two-column XY file states. |
| `verbose` | A status box for each available repository, counted status groups with bracketed XY codes, and operation phase details. No patches or file contents. |

Default and verbose status group matching full index/worktree states within each repository, keeping first-seen group order and file order inside each group. For example:


```text
󰊤 dots main 󱦲1󱦳2
│┌─────────────────────┐
││ Status     modified │
││ Staged     0        │
││ Unstaged   1        │
││ Untracked  0        │
││ Conflicts  0        │
│└─────────────────────┘
│  unstaged modified (1)
│ └  .dots/sources.json
│
├  nvim main
├  git-it main
│
󱔘 dots.wiki master
```

The status box counts paths in the current repository. A path with both staged and unstaged changes counts in both rows. An unmerged path counts only under **Conflicts**, and ignored paths are excluded. A clean repository shows zero in all four rows. If Dots finds local changes but cannot inspect submodules, the box shows the observed counts and the reason traversal was blocked. If the repository itself is unavailable, the report gives the reason and omits the counts. Use `dots git info` or `git-it info` to see **Host**, **Protocol**, **Remote**, **Upstream**, **Owner**, and **Root** in the top box.

Repository headers show the branch or detached commit and nonzero cached tracking counts. Configured file colors and icons identify changed paths. A heading icon identifies the change type and shares its status color. Configure it with `icons.git.status.*`; [status icon settings](configuration.md#git-status-icons) lists defaults and examples. Disabled icons or an empty glyph leave the label at the same indentation without an extra separator. Combined states such as `staged modified + unstaged modified` remain a single heading. When types differ, the icon follows conflict, deleted, renamed, copied, added, type changed, then modified precedence; the full label always remains visible. Counts are files in that complete state within the current repository; a combined staged/unstaged state or rename pair counts once. A changed submodule entry counts once in its parent, with child files counted separately in the child repository. Verbose headings include XY, for example ` [ M] unstaged modified (2)`, with files nested beneath. Short retains individual XY rows beneath its compact count summary. Clean repositories omit empty groups, and unavailable inspection does not imply zero changes. This layout also applies to submodule/Wiki status and the mock Git gallery.

Info and submodule trees keep their inspection structure and show the same per-state counts in compact change summaries, without file lists. Publish reviews selected paths once under counted headings (or a short summary and XY rows), then reports phases and outcomes; counts cover only selected paths, package-manifest notes remain visible, and prospective child-pointer staging stays explicit. Sync groups paths changed between the actual before/after commits after an update, using change-kind headings such as `modified (3)` rather than staging labels. Its dry-run does not invent an incoming file list before fetching. Every view retains blockers and recovery instructions.

Operation settings and explanations appear in labeled boxes. Each repository
with a publish plan has a box showing **Branch**, **Push to**, **Target**, and
**Message**. The preview collects selected files and prints each repository’s list
directly below its box. Progress pauses once for the list, so selecting more files
does not add blank lines. Sync plans, blockers, recovery
instructions, and final results use the same box style. Long values wrap.

File rows color directory components using the configured directory file style
(`type.dir`), while the basename and icon retain their file style. For example,
`bin/` in `bin/dots-git-info` uses the directory color. Rename rows style the
directories and basenames on both sides independently; deleted paths and full
paths follow the same rule. Plain output retains complete path text, and JSON
keeps its original path values. See [file colors](file-colors.md).

Saved views apply in terminals and existing menu report captures. Ordinary redirected text keeps the legacy layout unless a view is explicitly requested. `--json` retains its existing records and events regardless of the human view. This includes selected/package events that human output groups together.

```sh
dots git status --short
dots git status --view default
dots git info --verbose
dots config set git.view short
dots config set cli.progress both
```

Shared [progress preferences](presentation.md#operation-progress) control transient activity independently of these views. An overall row tracks equal repository shares and their reserved phases; a second row shows the current step. Unknown work holds its overall position, and network transfer percentages are not inferred. Verbose phase evidence remains available when transient progress is disabled. Preferences apply on the next invocation or popup without theme publication or application reload.

`dots menu` includes a Git family with report and submodule/wiki inspection choices, plus publish and sync. The Git and Git → Wiki publish choices pass `--all` to their respective commands and retain the existing terminal review and confirmation. Direct CLI publication remains staged-only by default. Menu sync first shows the local `--dry-run` report; a successful, normally dismissed preview opens a Cancel/Sync confirmation with Cancel selected. Only explicit Sync runs the existing command. Menu sync adds no flags or repository scope and does not change direct CLI sync behavior. See the [launcher mapping](commands.md#dots-workflow-menu).

[Terminal progress](presentation.md#operation-progress) covers recursive inspection and local operation phases, with repository counts when known. Fetch, initialization, commit and push use static phase messages so credentials, hooks and signing retain terminal access. After an interactive Git phase, the meter can resume when Dots prints its next complete report line. `DOTS_PROGRESS=never` disables both displays; JSON and dry runs bypass them. Completion counts do not imply that every repository was successfully published.

```bash
dots git status
dots git status --full-paths
dots git status --json
dots git publish --dry-run
dots git publish --update-packages --dry-run
dots git publish -m 'Update configuration'
dots git publish --all --yes -m 'Update repository tree'
dots git sync --dry-run
dots git sync
dots git sync --init          # Explicit permission to initialize missing children
dots git sync --remote        # Explicit configured branch advancement
```

Status reports every repository with branch, local changes, and cached ahead/behind
counts when available. Files use repository-relative paths and index/worktree
status. Detached branches, conflicts, missing repositories and unknown tracking
state stay distinguishable. Repository labels use basenames with disambiguation;
`--full-paths` expands human repository/file paths. Shared dots color/icon controls
and plain fallbacks apply; no fetch occurs during status.

Direct CLI publish is staged-only by default, also publishing existing ahead commits. `--all`
stages ordinary tracked and untracked files, respecting ignore rules; gitlinks are
handled separately so deliberately staged pointers are preserved. Tracked files
remain eligible even beneath ignored directories; ignored new files stay excluded.
Staging failures can leave some changes staged; inspect `git status` before retrying. Review the
preview, then confirm once; unattended callers require `--yes`. Without
`-m` / `--message`, publish uses `Sync via <name> on <UTC timestamp>`.
The name comes from `DOTS_PROFILE`, falling back to the hostname when the variable
is unset or empty. Children publish before parents. A failed child blocks its
dependent parents, while safe siblings continue.

Human terminal approval uses Gum's **Cancel / Publish** menu when available,
with Cancel selected by default. Otherwise the existing text prompt applies.
JSON keeps its stderr text prompt; `--yes` and `--dry-run` bypass Gum. Selector
failure does not retry or publish, and Ctrl-C exits 130. Existing previews,
fingerprint checks and incremental publication are unchanged. See the
[interaction contract](presentation.md#optional-gum-interactions).

Changed detached/foreign dependencies are blocked; unchanged ones need not be
owned. Hooks and signing remain enabled. Only the configured upstream branch is
pushed using an explicit refspec, without tags or force.

Owner configuration is `git.conf` beside the resolved profile manifest, with legacy user-config fallback (see [profile configuration](profiles.md#profile-configuration)):

```ini
[dots-git]
    owner = github.com/your-account
    hostAlias = github-work=github.com
```

`--config FILE` overrides this for publish; `--no-config` disables it. No owners
are inferred or imported from git-it. Exact host/namespace matching checks the
effective push URL, not author identity or authentication. Multiple push URLs,
custom push refspecs, mirrors and push-remote overrides are refused. Configuration
is Git-config data with includes and unknown keys refused. See the commented
[example](../default/git.conf).

Sync fast-forwards the root and then visits children at recorded commits. Dirty
state, divergence, unsafe topology changes and unprotected local commits block the
affected subtree. `--remote` requires a configured submodule branch or attached
upstream; it never guesses a default branch. Missing children report incomplete
traversal unless `--init` explicitly permits downloading them, including private
repositories. Changed parent pointers remain unstaged.

`--dry-run` is local: no network, locks, or repository writes. Actual operations
recheck mutable inputs and use the compatible `git-it.lock` in each common Git
directory. Ordinary Git does not honor this lock. Stale locks require manual
review. Operations are incremental, not atomic transactions: completed work and
local commits remain after failure. Nothing automatically stashes, resets, cleans,
rebases, or force-pushes. The optional `dots git it` route runs the standalone application in the caller’s worktree. See [the plugin guide](plugins.md#git-it) for remote shortcuts, status, and setup.

`--json` emits one undecorated schema-1 object. Status contains `remote_state:
"cached"`, `complete` and `repositories` with path, branch, status, nullable
ahead/behind counts, and files (`path`, `xy`, `old_path`). Operations contain
`command`, `complete`, `dry_run`, and ordered events (`path`, `status`, `detail`,
`file`, `xy`). File paths in records are relative; repository paths are absolute.
Diagnostics and interactive confirmation go to stderr. Cancellation is an explicit
event. Exit codes: 0 complete/cancelled, 1 failed/incomplete, 2 syntax/configuration,
3 dependency/context. Dirty status alone is not an error.

Git commands require Bash 5, Git and ordinary POSIX utilities; publication also
requires `sha256sum`. Basic dots help retains its existing lighter requirements.
Tests and platform limits are in [testing](testing.md#git-and-managed-file-operations).

## Package manifest before publication

`dots git publish --update-packages` refreshes and includes `packages.json` in the
current profile root of the repository selected by `-C` (the Dots checkout by
default). It merges installed-package observations while preserving your pins,
disabled entries, reasons and packages you want restored later. A missing manifest
is created. See [manifest updates](packages.md#editable-manifests).

The flag explicitly stages this one manifest in addition to the ordinary
publication selection. Staged-only publication stays staged-only for other files;
`--all` still explicitly broadens that selection. Existing partial staging of the
manifest is refused, so staged and unstaged edits must be reconciled first.
Ignored new manifests, unmerged/renamed entries, paths outside the selected root
worktree, missing profiles and incomplete inventories also refuse publication.
Submodule-only and wiki-only publication do not accept this flag.

The inventory snapshot is prepared during preview; it is written through a
guarded, backed-up Store transaction and staged immediately before the root commit.
Manifest, package configuration and profile changes after preview require a new
preview. Export failure stops before commits or pushes. Existing Git failure
semantics still apply afterward: a later staging/commit/push failure can leave
the refreshed manifest and completed Git work in place for inspection/retry.
There is no package installation and no background update hook.

`--dry-run` only queries local inventories and prints the planned manifest
inclusion; it writes no file/index, fetches nothing and takes no Git locks.
Normal publication approval covers the manifest write, with no second prompt.
The associated wiki still publishes after source. Both frontends use the shared
Python publisher for this option. Native Windows uses the available WinGet
inventory through the shared package core, with explicit missing-capability
diagnostics and no WSL launch. Actual PowerShell 5.1/7 runtime acceptance remains
pending.

## Repository info and submodules

```bash
dots git info
dots git submodules
dots git submodules --details --depth 2
dots git submodules status
dots git submodules status config/nvim --dirty
dots git submodules publish config/nvim --dry-run
dots git submodules publish config/nvim --yes -m 'Update editor'
dots git submodules publish --all-submodules --all --dry-run
```

`info` shows repository identity/path, selected fetch remote and URL, owner
namespace, configured ownership match, branch/HEAD/upstream, local-change counts,
cached tracking counts and submodule availability counts. The human report shows
compact rows for registered descendants and the associated wiki when present.
The JSON report puts the requested repository in `repositories` and an associated
wiki in `companions`. `Owner` is the account/namespace in the remote
URL; `Owned` is an exact match against the configured owner rules, independent of
color settings. Missing or malformed ownership configuration is identified.
Credentials, query strings and URL fragments are removed from human and JSON
output. Remote selection uses the attached branch's remote, falling back to
`origin`; local-only upstream `.` also falls back to `origin`.

`submodules` shows registered descendants in a tree: paths relative to the selected
repository, branches, working-tree states, and HEAD differences from parent index
pointers. `--details` adds remote/owner and full recorded/current commit IDs.
`--depth N` limits discovery to N submodule levels (`1` means immediate children).
Counts cover that traversal; the output explicitly identifies the depth limit.
The limit deliberately avoids inspecting deeper registrations, so it does not
claim that a displayed boundary node has no children.

Human submodule reports start with the original repository and branch, including
when a filter matches nothing. For example, `dots git -C ~/dots submodule editor
submodules status` shows the branch of `~/dots` first, followed by the matching
descendants of `editor`. This header supplies context for scoped publication as
well. Only the requested subtrees participate in publication or appear in its
selection records.

`submodules info [--depth N]` shows the same info fields for every discovered
descendant, excluding the outer root. Each block adds its named selector and
counts of discovered descendants from the same traversal. Depth-limited counts
are explicitly scoped; missing children have an unavailable block and their
undiscovered descendants remain unknown. Ambiguous selectors are identified.

### Named submodule navigation

```sh
dots git submodule nvim                        # defaults to info
dots git submodule nvim status --dirty
dots git submodule nvim publish --dry-run
dots git submodule 5ui7e info
dots git submodule 5ui7e submodules info --depth 1
dots git submodules publish profiles/windows/rainmeter/5ui7e --dry-run
```

NAME is a direct child's path basename: `nvim` selects `config/nvim`, and
`5ui7e` selects the registered `profiles/windows/rainmeter/5ui7e` child. For nested
submodules, `parent:child` traverses explicit registration edges.
Registration subsection names and remote repository names are not aliases.
There is no recursive search for a matching basename. Duplicate sibling names
are refused with exact-path alternatives; use `git info -C DIR` for their info
or `git submodules status|publish PATH` for an exact registered path. Literal
colons cannot be addressed by the short-name grammar. Use `--` before a
leading-dash name, with options before the separator.

`-C` selects the initial base even when placed after an action. Repeated singular
navigation and colon chains are equivalent. `info` inspects the selected repo;
`status` includes it and its descendants; `publish` resolves it to a registered
path and uses guarded, child-first scoped publication. The excluded parent's
index, commit and remote remain untouched. It may have a pending pointer update.
Named `publish --all` includes unstaged files; it rejects `--all-submodules`.
`NAME submodules` browses only descendants, and its `info`, `status [PATH]` and
`publish PATH|--all-submodules` actions use the selected repo as their base.
Missing nodes can be inspected but cannot be traversed or published.

Contextual help reads static action headers without querying Git or executing
extensions. Completion discovers only registered names/paths when requested,
honors `-C`, and offers leaf-specific options in Bash, Zsh, Fish and PowerShell.
Named JSON delegates to the existing action schema, with exact paths rather than
display selectors in operation records. No executable is generated per name.

### Path-based submodule actions

`submodules status [PATH]` shows detailed Git status for descendants, or the named
submodule and its descendants. `--dirty` retains staged, unstaged, untracked,
conflicted and changed-pointer entries, plus missing/blocked entries. Clean
repositories that are only ahead/behind or have unknown tracking are omitted.
Discovery errors remain visible even when no ordinary status rows match.

All these routes accept `-C DIR` / `--directory DIR`, `--json` and `--full-paths`.
The base defaults to the Dots checkout, not cwd. PATH names a registered submodule
relative to that base, including nested paths such as `middle/leaf`; it is not an
arbitrary directory, basename alias or path outside the base. Use forward slashes
on both platforms. Use `--` before a leading-dash PATH (put options before `--`).
Completion suggests registered paths relative to the selected base, lazily and
without executing extensions. No inspection initializes missing children or
fetches remote information. Unavailable descendants remain unknown.

Scoped publication requires PATH or `--all-submodules`, exclusively. The latter
selects every direct child's subtree, excluding the outer repository. Existing
publish options retain their meaning: `--all` selects ordinary unstaged/untracked
files; it does **not** select all submodules. One combined preview and approval
covers the forest. Children publish first; dependent parents are blocked after
failure and safe siblings can continue. Selected roots have no mutable parent
outside their selection: excluded ancestors are never staged, committed or pushed.
A successful child publish can therefore leave an excluded parent's gitlink
outdated; a `pending` event identifies this follow-up. Record that pointer later
through an explicitly selected parent publication. Existing staged pointer intent
inside selected subtrees is preserved. Selection registrations are rechecked
before publication and after fetch, alongside the usual snapshot checks.

Info/tree/status JSON emits one schema-1 object containing `command`, `base`,
`selection` (selected path or null), `remote_state: "cached"`, `complete`,
`depth_limit`, `depth_limited`, `submodules` availability counts, `errors`, and
`repositories`. Info has one root record; tree/status contain descendant records.
Records contain absolute `path`/`parent`, base-relative `relative_path`, `depth`,
`availability`, `reason`, `recorded_commit`, `head`, `pointer_changed`, `branch`,
`detached`, `status`, nullable `upstream`/`ahead`/`behind`, existing `files` records,
and nullable `remote` metadata (`name`, sanitized `url`, `host`, `owner`, nullable
`owned`, and `ownership`: configured/unconfigured/unavailable). Missing information
is null rather than an invented value. A deliberately limited traversal can be
complete within its depth; unavailable requested traversal sets `complete: false`.
Empty collections and dirty state alone succeed.

Collection info uses schema 1 with `command: "submodules info"` and the same
discovery envelope. Each repository adds `selector` (null when ambiguous or not
representable), `submodules` descendant availability counts and `depth_limited`.
Counts describe discovered nodes only. Named info/status/publication retain the
underlying action's JSON schema and values.

Scoped publication retains the operation event schema with `command: "submodules
publish"` and adds absolute `base` and a `selection` array of selected roots. The
existing status/publish/sync JSON contracts are unchanged. Existing exit codes
apply. New views and Bash submodule selection require Python 3.9+ in addition to
Git; named contextual help also requires Python but never queries Git.
Basic group help remains dependency-light.

Outer repository guides and box borders use the theme’s `lighter_background`
foreground. Each file's `├` or `└` uses its Git status foreground,
including individual XY rows in the short view. A wrapped path keeps a
matching inner `│` while another file follows. The final file wraps with a
blank inner column. These tree guides stay Unicode when icons are disabled.
Empty trees have no dangling guides; summary rows sit outside the tree. Ordinary
redirected text retains its established layout.

Repository/branch/status fields use published Git roles and identity icons.
Git info `Path` fields use the shared folder icon and directory color, including
collection and named info. `--full-paths` changes the displayed path, not its
styling. Narrow views wrap complete values; icons and colors remain independent.
Shared progress is disabled for redirected/JSON/dry-run output.

## Theme colors

Dots Git status, sync and publish use the shared [Git style roles](file-colors.md#git-styles). Repository names use `repo_owned` when the selected fetch remote matches a configured owner, otherwise `repo`; branches use `branch`, or `detached` for detached HEAD descriptions. Tracking counts use `ahead` and `behind`. Repository status uses its corresponding role. Successful operation events use `clean`, failed/blocked events use `blocked`, and missing/modified events use their named roles. Neutral information, planned operations and final summaries retain shared diagnostic colors.

File status labels use conflict, untracked, deleted, renamed, copied, added, modified or staged colors, in that priority order when multiple states apply. A staged-only modification uses `staged`; a staged plus worktree modification uses `modified`. Full status wording is retained. Filenames and icons keep their independent type/MIME styles, with destination file styling on combined rename rows. The `ignored` style is available for consumers; status does not start listing ignored files.

Styles come from the current published theme. Run `dots theme colors git` to inspect them, and use `dots theme colors set git ROLE --fg COLOR --apply` to save and refresh a customization. Older, missing or malformed publications have bounded terminal-color fallbacks. Color/icon settings and destination-stream TTY detection still apply; JSON and Git operation semantics are unchanged. Shell prompts, native Git configuration and editor Git displays are not changed by these roles.

Ownership highlighting uses the branch remote (falling back to `origin`) and exact host/namespace matching from `dots/git.conf`, including `hostAlias`. It reads only local Git metadata and caches the result per repository per command. Missing or malformed presentation configuration falls back to `repo` for status/sync; publish retains its strict configuration and destination checks. Push URLs do not determine this display color. JSON and legacy redirected output remain unchanged.

## Native PowerShell

`dots.ps1 git status|sync|publish` and `git submodules publish` invoke `lib/dots/git/cli.py` directly with native Git. It preserves cached status, dry-run, ownership checks, recursive child-before-parent publication, explicit remote/ref arguments and refusal to discard local state. `tools/test_native_git.py` runs the portable safety cases against that controller. Bash PTY cases are excluded from that runner and remain separate; native Windows Ctrl-C/Ctrl-Break, lock cleanup and visual equivalence still require acceptance. See [native PowerShell](powershell.md).

The new info/tree/submodule-status routes share `inspection.py` between Bash and
PowerShell. Scoped publication reuses each established engine. Windows app
destinations are unchanged; see the [focused plan](../plans/git-submodules.md)
for verification and remaining native acceptance.

## Associated wiki repository

`dots git wiki` defaults to wiki info; `info`, `status`, `sync` and `publish` select only the associated checkout. Ordinary top-level Git operations include it when declared, with `--no-wiki` as an exclusion. It has no parent gitlink: its branch/upstream and index remain independent. Missing checkouts are visibly skipped; `dots wiki init` is the explicit acquisition route. Submodule-only routes retain their existing scopes.

For a repository without a declaration, inspection recognizes a local sibling named `<worktree>.wiki` when its remote identifies the same host, namespace and Wiki repository. `wiki sync` and `wiki publish` explicitly select this sibling. Top-level sync and publish only include a declared Wiki. An unrelated sibling is ignored.

Source/submodule synchronization precedes wiki synchronization; source publication precedes dependent wiki publication. A source failure blocks that dependent operation. Publication checks the selected index (or explicit `--all` working-tree content) against generated documentation for the selected/published source tree, and never builds or stages pages automatically. Wiki-only publication requires published source inputs. See [wiki commands](wiki.md) for generation, provenance, recovery and maintenance.
