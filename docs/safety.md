# Safety and Recovery Model

## Irreversible cleanup

`dots cleanup` deliberately deletes known disposable files without retaining
payload backups, so deletion cannot be undone. A private metadata receipt must
be durable before an approved group mutates. Whole-group preflight, per-target
revalidation and guarded exact-entry deletion constrain reviewed paths;
active/uninspectable processes and changed targets are retained. Native helpers
are bounded and never fall back to recursive deletion on failure. Saved
checkpoints are opt-in, separately confirmed, and cannot use `--yes`.
Other command families retain their existing backup/rollback rules. Incomplete
cleanup records retain only verified subtotals and are never replayed.
See [scope and safeguards](cleanup.md).

Windows cleanup pins every approved target and ancestor before deleting an exact
entry through its open handle. It refuses reparse points, foreign ownership or
write access, nonlocal/non-NTFS volumes, read-only/system/offline entries and
multiply-linked files. Restart Manager is queried only during an approved run;
no shutdown/restart API is called. Query failure or uncertain references retain
the group. Its transient session metadata is an external effect, so actual API
acceptance is separate from automated handle fixtures. New Windows receipts use
private append-only JSONL snapshots in the same cleanup state directory. Each
snapshot is flushed before mutation; an interrupted or failed append never
licenses replay and may leave a conservative lower bound excluding later removals.
Retain the JSONL-capable reader after a live run; rolling back source does not
undo cleanup or safely discard its receipt history.


## Clipboard runtime state

The [tmux display wrapper](tmux.md#copy-text-to-the-system-clipboard) forwards OSC 52 writes from its workspace client, including writes the workspace accepts from applications. These can replace the system clipboard. Each private display keeps at most one automatic paste buffer until replaced or detached and disables clipboard queries where tmux supports that option. The workspace keeps its own paste history. Forwarding runs no external clipboard command and starts no history recorder.

[Clipboard history](clipboard.md) is opt-in for automatic capture. Help, completion, status, previews and initialization never read the system clipboard or launch a watcher. Explicit history mutations use atomic SQLite transactions; installation and configuration still use their existing managed-file transactions. History removal intentionally has no retained content backup/undo: snapshot revisions guard exact selections, invalid imports roll back, pins survive automatic retention, and configured bounds constrain new data. POSIX files are owner-only; Windows relies on the user application-data boundary. Never place clipboard text in errors or Dots recovery journals. Secure-delete and normal private-preview/journal cleanup do not guarantee physical erasure from flash, exports, interrupted temporary files or snapshots. Insertion uses editor APIs or verified bracketed paste without submitting; escape/control text is refused. Watcher stop invalidates an owned token and never signals an arbitrary PID. Tests substitute every clipboard provider and own all storage/terminal contexts.

**Status: Implemented managed file, theme, Git and checkout workflows**

## Personal font transactions

On Windows the explicit `all-terminals` target expands during preflight. The journal
includes each changed user config and, for a verified classic Console face,
the previous and desired `FaceName` strings under existing `HKCU\Console` keys.
Undo checks both the receipts and registry values for drift. Existing external
font registrations reused by Set remain externally owned. Explicit migration
records the exact HKCU value name and refuses ambiguous registrations.

Font plans use the shared Store, retained backups and complete preflight for
library payloads, registrations, app settings and metadata. Downloads stage before
review; archive traversal, links, duplicate filenames, invalid fonts, missing
upstream licenses and size overruns are refused. Imports preserve originals.
Stale collection, payload, source, receipt or destination guards block apply.
Removal requires ownership and refuses active/installed/pinned versions; undo
refuses drift. Dry runs use no network and leave no persistent files.

Fonts stages the catalog and collection as bounded UTF-8 text. A retained transaction keeps the original bytes in its verified recovery payload and records the file digests in the journal and backup manifest. Undo also uses that payload for older retained metadata writes that grew past the Files catalog limit. It checks the current file and the retained copy before restoration. Historical records remain unchanged.

With `--directory`, install/update only stores payloads under a backend-owned font directory's `.dots-fonts` subtree. The resolver rejects arbitrary roots and linked directory roots; payload and collection guards protect storage. Use/Set explicitly copies the selected payload into the personal library before activation. Directory uninstall requires an exact version, refuses pins, ownership conflicts and drift, and retains version history. It may remove a directory copy of an active font because activation has an independent owned copy; personal-library active-font removal still refuses. Scoped undo cannot silently undo another directory's transaction or overwrite a later collection change.

Installed-font Copy leaves originals unchanged. Migrate adopts only regular user-owned files in supported user-font roots or the current Termux font; system/package/uncertain files and symlinks are copy-only. POSIX lookup links and matching Windows HKCU registrations remain usable. Recorded aliases are drift-checked before consolidation/removal and protect their payloads. Batch transfers preflight every member before any apply; existing identical copies are no-ops.

App Set and Restore include automatic active-profile retention and `fonts.json` preferences in the same transaction as native installation, app configuration and collection state. A valid previous custom Termux font is retained before replacement. Partial families grow only through compatible additions; conflicting bytes or metadata are refused. Missing remote payloads are validated in temporary staging before apply; dry runs do not download. Restore verifies exact saved hashes and does not upgrade. Shell startup never reads preferences to activate fonts, and missing/unowned app configurations are not automatically adopted.

Native Windows also journals fixed HKCU font values constrained to the current
user's Windows Fonts directory. Registration is checked before apply, before each
write, during rollback and during undo. Foreign changes block destructive recovery.
The explicit Windows `--system` option requires an already-elevated process
to write Dots-owned font basenames under the machine Fonts key. Preflight
checks for foreign registrations, conflicting aliases, changed receipts and
occupied files. Machine ownership and undo journals use an administrator-owned
directory with an inheritable DACL. Administrators and SYSTEM can write there,
and ordinary users can read it for previews. User-scope state and application
settings belong to their separate workflows. Native consumers may lock a font file; close the app and retry after a
guarded failure. App connectors change supported literal fields only, with managed
source/copy/receipt updates in one transaction. Post-commit cache refresh and app
notification failures are reported separately; recovery cannot establish that a
running application has reloaded. See [fonts](fonts.md).

In the glyph picker, Alt-I verifies the originating tmux client, session and
pane before inserting printable glyphs. Each press inserts immediately without
submitting the command line. Esc discards only the marks still in the picker.

Safety is a core product feature of `dots`, not a wrapper around destructive file operations. This document is authoritative for planning, mutation, backup, rollback, undo, package, hook, repository, and secret behavior.

## Repository Editing Boundary

Ordinary task-relevant edits to repository source files, including live dotfiles and scripts, are allowed in the existing checkout under [AGENTS.md](../AGENTS.md). Inspect Git status and preserve unrelated, uncommitted, and untracked work. Git history provides recovery for committed repository edits; reverting a commit does not recover uncommitted work or reverse external machine effects.

The transaction guarantees below govern managed installation, target replacement, backup, and undo operations. Permission to edit their source code does not authorize executing those operations against the live machine.

Theme setup and refresh validate required generated output types/readability
before reusing or publishing a generation. Missing outputs are rebuilt into new
state directories; existing payloads are retained. Setup repairs missing managed
publication pointers through its file transaction and preserves the original
installation baseline. Completeness is not content authentication: normal
fingerprints detect source changes, and foreign/unsafe pointers still refuse
automatic replacement. Shell startup only reads publication state and maintains
its existing rebuildable caches; it does not perform this repair.

## Web bookmarks

Adding, editing or removing a bookmark updates one checkout catalog through the file transaction store. An edit validates the replacement fields and checks for name and URL collisions before writing. The interactive editor guards the catalog version it showed and commits the complete edit in one transaction. Each change retains a recovery record. Browser handoff accepts validated HTTPS destinations. Completion inserts an argument into the editor, and cancelling a prompt discards the pending edit. [Bookmark file format](specification.md#web-bookmarks)

## Bash Command Framework

The Bash dispatcher reads trusted command directories and optional static metadata.
Help, listing, validation, and completion never run extensions. Direct execution
runs trusted executables with the user's privileges and inherited streams; no
sandbox, mutation classification, transactional guarantee, or automatic elevation
is implied. Symlinked extensions are allowed. The shared presentation library does
not filter/redact extension output. Tests use disposable commands and owned roots.
See [decision 0006](decisions/0006-bash-command-framework.md).

## Zsh history

`dots zsh history` and `backups` read without locking or creating state.
The only live target is the current user's regular, singly linked, mode-0600
`~/.zsh_history`. Symlinked parents, ambiguous headers, broken Zsh byte escapes,
invalid UTF-8 after decoding and incomplete records block cleaning. FZF receives
masked labels. Only an explicit reveal displays one escaped entry. No command
text goes into logs, JSON, transaction metadata or external previews.

After confirmation, clean, undo and recovery cooperate with Zsh's default
`.LOCK` protocol and the private Store lock. Dots rechecks the reviewed snapshot,
verifies staged bytes and atomically replaces the history file. Keep other
writers idle. Custom locking such as `HIST_FCNTL_LOCK`, long stalls, applications
holding old file descriptors and hostile concurrent writes fall outside this
coordination. Existing shells retain their in-memory history.

The separate `zsh-history` directory under Dots state holds private journals
and unencrypted, owner-only backup payloads. They remain until deliberately
removed. Undo verifies the retained payload and the published prefix before
preserving later complete records. To distinguish appends from file replacement,
including after cleanup empties a file, undo also checks the published file
identity when the file has grown. Undo keeps its own backup.
Recovery refuses changed targets. An unfinished transaction blocks the next
write. Use `dots zsh history backups` and `dots zsh history recover ID`.
The [review guide](shell-environment.md#review-zsh-history) covers normal use.

## Existing Shell Startup

Termux's Bash/Zsh startup hook may create a marked workspace and attach its client. It retains the outer shell, never deletes detached sessions or adopts an unmarked name collision, and does not install dependencies. Repeated initialization does not reattach after deliberate detachment. `DOTS_TERMUX_AUTOSTART=0` disables startup; failures leave a plain shell. Managed workspaces may rename on directory/lifecycle events under a bounded per-server lock, preserving identity, windows and processes. The default `hierarchy` order can change real window indices after directory or pane changes and when the setting is enabled. The controller checks session ownership, window and pane IDs, selection and alert flags before swapping links under the same lock. Native alerts can delay a move. Use `manual` order to keep the current sequence. Renaming the session opts out of both automatic naming and ordering. An unknown observation or name collision preserves the last name. Only explicitly marked legacy startup sessions may be adopted. Startup reattachment uses stored origin, not mutable names. No status-render callback changes workspace state. These terminal-session operations are separate from managed filesystem transactions. See [startup guards](shell-init.md#termux-tmux-startup).

The optional [agent rows](tmux.md#agent-rows) use a temporary, private display server. The launcher records the socket, terminal and process identities in a private cache to match a Termux tab. Stale identities fail closed. The original pane title is read only for verified Codex panes and rendered as escaped data. Visible titles can include thread names derived from prompts. They are excluded from the identity cache, observer counts, command arguments and logs. The optional `--status-title` setup changes personal Codex files through the existing retained transaction. Its observational PostCompact handler stores only a thread identifier and count, with no permission decision or transcript access.

The existing Zsh configuration uses user-local completion, Vivid, FSH, and Catppuccin caches outside managed-file transactions. These are rebuildable generated data. FSH's native INI loader builds in a temporary Dots cache directory. The adapter atomically persists validated data as a regular `current_theme.zsh` in the existing `FAST_WORK_DIR`, retaining the last good startup theme on preparation failure. Before replacing a non-Dots selection it creates a unique private backup of the prior script and compiled companion, preserving symlink identity. Stale `.zwc` code is invalidated; directory conflicts are refused and backups are not automatically pruned. These are cache/selection writes outside the managed theme-publication journal. User overlays remain trusted executable shell code. Completion generation validates successful output before atomic publication; failed output is not evaluated. Ordinary startup retains its existing optional plugin bootstrap and private/local sourcing behavior. Tests use copied public dependencies and synthetic private modules under owned roots; they must never run the live startup chain against the developer's home. See the [Zsh guide](../shells/zsh/README.md).

The default [Deja integration](../shells/zsh/README.md#deja-suggestions) is third-party executable shell code, not sandboxed or managed by Dots transactions. On Linux/WSL x86-64 and ARM64, selecting Deja permits the first-use worker to download a missing executable from upstream GitHub releases into a new Zinit cache entry after the first interactive command. Downloads use HTTPS with size and time limits. The worker extracts only the expected regular executable, records the attempt, and refuses to replace an occupied destination. Installed plugins execute with the shell user’s privileges. The version probe checks that the binary runs. Existing PATH executables take precedence, cached releases are reused, and updates are explicit. No upstream installer, system package installation or startup-file edits are invoked. Explicit `autosuggestions` or `none` selections skip this bootstrap. When Deja is selected and its binary is available, startup permits its per-user background daemon and plaintext history database under `~/.local/share/deja`; history import is never automatic. Its history exclusions are not general secret redaction. Engine selection is fixed for the shell lifetime to avoid conflicting widget wrappers. Switching back leaves Deja data and its daemon intact; removal and process termination require separate, scoped action.

## Guarantees

Termux `${PREFIX}` mappings use the same guarded file transaction, occupied-target, backup, receipt and drift-aware undo rules as home/config mappings. They permit explicitly selected destinations in Termux's installation prefix; they never trigger a package installation or take ownership of adjacent package files. Missing prefixes are unmapped and invalid prefix roots are refused. Tests that exercise these mappings must supply a disposable PREFIX rather than inheriting the host installation.

Managed file and theme workflows enforce these invariants:

- Read-only commands do not change managed targets or external systems.
- A complete plan exists before apply starts.
- Existing targets are classified before replacement.
- Replaced user data is backed up durably when it is reversible.
- Every mutation has a journaled transaction identity.
- Failure triggers reverse-order rollback of completed reversible operations.
- Undo detects drift before restoring prior state.
- Unsupported or partially reversible work is identified before approval.

No command should imply stronger rollback guarantees than its operations can provide.

## Read-Only Boundary

Read-only status, dry-run previews, discovery, validation and diagnostic operations are read-only unless their help explicitly describes a separate cache-refresh action.

Read-only means no:

- Target creation, replacement, permission change, or timestamp adjustment.
- Package-manager refresh or installation.
- Git fetch, pull, checkout, submodule initialization, stash, or clean.
- Persistent state migration.
- Shell profile edit.
- Registry edit.
- Credential prompt.
- Hook execution with undeclared side effects.

A disposable in-memory representation or rebuildable cache read is acceptable. Cache writes must be designed and described separately so `plan` remains suitable for auditing.

Generated theme-file inspection captures the active generation and observes known application destinations without recovery, publication, application activation or persistent state writes. Verification never launches applications or hooks; terminal text previews may run the optional bounded bat renderer with paging/configuration disabled and the existing captured cache. Supplementary-link discovery reads bounded transaction metadata, never retained backup bodies. Explicit content views use regular-file, symlink, UTF-8, size and possible-credential checks before emitting any bytes; raw output does not bypass these checks. See [theme inspection](themes.md#generated-theme-files).

## Private menu handoff

An explicit `todo plan ID` launch may create/resume/name a Codex conversation, submit its planning brief and start a native local Codex daemon (Termux uses its existing runit service). `--dry-run`, briefs and ordinary Todo reads remain read-only. Native credentials are kept out of arguments, receipts and diagnostics. Thread associations use private, validated, locked atomic local state and are outside goal-file journals. A pre-submission receipt prevents automatic resend after ambiguous delivery; previously created conversations remain available on failure. The popup starts a new process in a new window with private literal context, never by typing goal text into another process. Clipboard copying is an explicit external action. The brief's later save/implementation steps require an explicit user request in execution mode. An implementation request includes saving the agreed tree, starting work and recording verified completion; a save-only request stops after saving. Goal writes use the existing Todo transaction engine and cannot run while actual Plan Mode is active.

The tmux session menu's data modes inspect without starting a server or discovering projects. Interactive discovery is read-only; selecting an explicit action may create, rename, switch/attach or delete a session. Each existing-server action rechecks the pinned socket/server PID, stable session ID/creation time and exact originating client PID/pane/session. Stale or ambiguous identities fail without a fallback target. Names and paths are literal arguments, never selected shell code. Delete requires a separate default-Cancel confirmation showing the session, windows and attached clients; it terminates processes without a rollback guarantee. Deleting the invoking session ends navigation before the kill; normal tmux detach/last-session exit applies. Project files and configuration are never removed. Creation and rename use tmux collision checks; popup-created sessions get immutable workspace IDs and live project metadata; manual renaming disables automatic naming. Outside attachment and the Termux tab helper omit detach flags. These explicit terminal-session operations are outside managed-file transactions and do not bypass file/theme journals.

New Termux is exposed only in a detected Termux environment. Its fixed helper revalidates the selected server/session before attaching in the new tab; literal handoff data is encoded without shell evaluation. Read-only transport probes have four-second deadlines and run before session creation. The preferred socket adapter may fall back to the app-installed legacy adapter, never system `am`. The single launch request has a 15-second deadline and is never retried, since an error or timeout can follow delivery. Diagnostics bound and sanitize adapter detail, excluding private paths and the encoded handoff. The launch does not modify Android permissions/settings or detach an existing client. A failed launch leaves any newly created tmux session available; acceptance of the Android launch request does not guarantee eventual attachment.

The shared menu library separates inert display records from trusted controller-owned action arrays. The curated launcher exposes only its fixed first-party workflows; its file/theme entries retain their existing review and transaction boundaries. Prefix m/s use escaped format values at the shell boundary and pass cwd as a tmux argument. Selection and previews do not approve mutations; dispatched workflows keep their existing confirmation and transaction behavior. The Git and Git → Wiki menu publish actions explicitly pass `--all`, including ordinary unstaged/untracked files under the existing ignore and gitlink rules, and retain their terminal review and confirmation. Neither action adds `--yes`. Menu sync requires a successful dry-run preview, normal reader dismissal and an explicit Sync choice in a default-Cancel confirmation. Reader closure/cancellation or failure never authorizes sync; sync adds no implicit `--yes`, `--all`, `--init` or `--remote`. Direct Git commands retain their contracts, including staged-only publication by default. Tmux selection/hosting revalidates an exact socket/client PID/pane/session and refuses ambiguous or stale context instead of targeting another client.

Terminal handoff uses a user-private temporary directory and mode-0600 POSIX request files for literal argv, cwd and the caller environment. These may contain sensitive values; neither diagnostics nor public menu JSON expose their contents, and errors use fixed messages at the private worker boundary. Helpers reject non-regular, oversized or unsafe-permission requests. Normal completion, cancellation and exceptions remove transport files; abrupt process death has no automatic recovery/cleanup promise. Output captures also use user-private storage and mode-0600 POSIX files. Hosted captures are nested under the caller-owned request directory through the loading and fitted-reading stages, then removed on completion or cancellation. The command executes once; reader fallback and resizing never rerun it. Prepared wiki documents use the same private ownership after their selection host closes. The reader runs no selected content as code: less has secure mode with hooks, user key sources and history disabled (native Windows allows only a private Dots-owned quit binding); the FZF fallback clears user action defaults and discards its selected line. Output actions run once with input closed, while interactive workflows retain their real terminal and confirmations. These temporary subprocess files are not managed configuration, backups, journals or a persistent state store. See [menu ownership](architecture.md#shared-menu-support).

## Hooks and External Side Effects

Arbitrary hooks weaken dry-run and rollback guarantees.

- Prefer built-in declarative operations.
- Declare hook stage, command, platform, mutation class, inputs, and rollback support.
- Do not execute a mutating hook during planning.
- Mark non-reversible hooks clearly before approval.
- Require explicit opt-in for untrusted or arbitrary repository hooks.
- Capture exit status and bounded, redacted logs.
- Do not claim that transaction rollback reversed a hook without a verified inverse protocol.

The [local theme plugin manager](theme-plugins.md) uses explicit
per-file enablement, post-commit execution, separate Bash children, nonblocking
locks and recursion refusal. No hooks are discovered in downloaded themes.
Custom hooks run with user privileges, are not sandboxed and have no automatic
inverse; their effects are never described as rolled back. Exit status and bounded
diagnostics are reported without persistent hook-output or environment logs.

The bundled GTK 3/Qt6ct adapters use the existing file Store with complete preflight,
retained backups, target guards, ownership receipts, rollback and drift-aware
undo/recovery. Copies stay fixed after disabling. Disable neither deletes output
nor restores old settings. Automatic failures leave the theme published and report
a retry path; malformed/ambiguous plugin configuration prevents execution.

The bundled Pywal adapter passes the validated scheme to Wal after publication. Wal owns its template cache, including the palette read by a future `pywal16-current` import. Those writes take place outside the Dots transaction. A failed run can be retried, and disabling the plugin stops future calls. [Pywal template export](theme-plugins.md#pywal-template-export)

## Secrets

- Checkout setup does not initialize private sources.
- Repository URLs never embed credentials.
- Plans, specs, logs, diagnostics, errors, command history suggestions, and JSON redact secret values.
- A secret reference may expose provider and identifier only when that metadata is not itself sensitive.
- Secret files require restrictive permission planning appropriate to the platform.
- Adoption refuses likely credential material by default.
- Debug bundles use an allowlist rather than attempting to redact arbitrary full environment dumps afterward.

## Repository Operations

- Never force-reset, clean, or discard a dirty repository automatically.
- Pull/update reports dirty state and divergence before changing branches or revisions.
- Record the repository revision used by every apply.
- Do not automatically initialize all submodules.
- Optional source updates are independent from main repository updates.

## Protected Boundaries

The planner needs explicit allowed destination roots. A destination outside those roots is blocked unless a separately designed privileged/system mode authorizes it.

Path validation occurs after variable expansion and normalization. Reject traversal, empty target, filesystem root, unresolved variable, unexpected UNC/device path, and other platform-specific escapes before mutation.

No recursive destructive action may use an unresolved environment variable, broad home directory, repository root, or filesystem root as its target.

## Authorized Development Worktree Cleanup

Local repository maintenance is separate from managed dotfile transactions. The [worktree lifecycle](../agents/guides/worktrees.md) permits automatic cleanup only of explicitly enrolled, merged, unused, clean linked development worktrees during deliberately selected worktree maintenance. Ordinary repository edits do not trigger cleanup. Read-only planning cannot remove worktrees. Original/session/helper roots, live references, local content, branch/recovery refs and review evidence are protected; uncertain checks skip and Git removal never uses force. This does not authorize a general-purpose recursive deletion API or relaxed managed-file safety.

Lifecycle cleanup supplements Git status with metadata-only entry classification and refuses special or uncertain filesystem objects. Its fresh-main fetch uses an empty `--refmap=` and an explicit destination, preventing configured fetch mappings from updating local branch/recovery refs. The trusted-filesystem and concurrent-change limitations in the worktree guide still apply.

## Theme Selection Publication

**Implemented bounded state operation**, separate from the proposed managed-file
installer. `dots theme set` authorizes publication of one shared palette generation;
its expanded connector boundary is defined below and in decision 0008. It validates the theme and
Neovim adapter before state creation, classifies every state ancestor and pointer
without following symlinks, and refuses unexpected objects or dot components.
An exclusive `flock` serializes switches. Existing lock files are not truncated.
Pywal16 imports at most 64 KiB of generated colors.sh as literal color data, never
as executable input. Missing, malformed, duplicate or incomplete colors refuse
publication. The source fingerprint includes the export and rechecks consistency;
wallpaper paths and unrelated export lines never enter the published JSON. Selecting
any family does not execute a palette generator or install its Neovim plugin.

New generations are private transaction directories with the previous token and
all generated artifacts. The helper rechecks the source fingerprint, flushes
files/directories using required `sync -f`, records `prepared`, and atomically
renames the new active token before recording `committed`. Until activation,
readers continue using the previous complete generation. Runtime errors and
INT/TERM restore the previous token (or remove a first selection) and record
`rolled-back`. SIGKILL releases the kernel lock; the next switch recovers prepared
journals before proceeding. A changed token that matches neither the transaction
nor its previous selection blocks recovery rather than overwriting drift.

Completed and incomplete generations are retained. A directory interrupted before
its prepared journal cannot have been activated and is ignored by recovery.
Rollback failure reports the retained journal path; no backup is discarded.
An unknown status or invalid pointer requires inspection. After correcting the
reported filesystem/permission issue, rerun `set` to retry recovery. This is not
a general undo API, app installation engine, pruning facility or arbitrary-hook
mechanism. Coherent published data may be observed before a crashed prepared
transaction is rolled back on the next switch.

State and generated shell initialization are trusted user-owned data, like existing
shell caches. This implementation does not defend against concurrent hostile
replacement of trusted directories/files. Durability depends on the filesystem's
`sync -f` and rename semantics; native Termux fixtures cover process failure, not
physical power loss. Read-only queries/help/completion do not create state; `init`
may populate a separately documented disposable cache. Tests use owned roots only.

## File Catalog and Configuration Migration

File reads expose metadata and observed links. Private-source exclusions apply to discovery and inspection. Tracking and mapping changes guard and journal the selected profile and any changed registry data together. A correct pre-existing link registered by Find keeps its exact object and remains outside installation ownership. Unpublished theme artifacts retain their declarations during missing-source checks.

The scoped config-path migration helper defaults to preview. Apply preflights every
link and confirms old/new paths resolve to the same existing source. An exclusive
staging link and durable per-operation JSON journal record original link text;
rollback runs in reverse and refuses drift. The journal is required and must live
outside repository source. Compatibility aliases remain. This helper does not move
directory trees, replace files or initialize submodules.

## Managed destination repair

The active-profile `files relink` and `files sync` routes may also replace a regular file at a link destination when its contents match the declared source. Apply retains a verified backup and rechecks the reviewed source and destination. Working symlinks, changed files and occupied directories are preserved. `files prune` checks repository source absence again before writing the profile. A combined sync journals the selected links, profile edits, backups and receipt updates together. [Profile maintenance](files.md#relink-and-prune-the-active-profile)

`files repair` automatically queues only absent catalog destinations or broken links with verified Dots ownership. Its terminal helper may explicitly queue an ordinary unverified broken link, occupied file/directory or working foreign link for retained backup and replacement with the catalog source. `--yes` never supplies that choice. Generated-state connections, another resource's receipt, true catalog conflicts, unsafe paths, special objects and unsupported source/strategy combinations remain blocked. Missing sources are reported without removing their catalog entries. Repair cannot change sources, retire old mapping targets, initialize repositories or publish themes.

Receipt identity/digest evidence overrides older journals; otherwise only the latest completed catalog-link transaction at a destination establishes automatic ownership. Interactive choices capture source/destination identity and content guards before action review. Reappearing targets, source changes, composition/catalog changes, receipt drift and changes to ownership evidence refuse apply and require a new review. Approval applies the prepared queue without rebuilding it. Selected repairs and their receipt update share a retained Store transaction with complete preflight, reverse rollback, interruption recovery and drift-aware undo. Original installation backup pointers remain intact even after explicit same-resource drift replacement; undo restores the immediate pre-repair object. General install/link drift protection is unchanged. No-op, cancellation and preview create no managed state. See [repair behavior](files.md#repair-managed-destinations).

## Theme Application and Source Expansion

The native [Windows color plugins](theme-plugins.md#windows-accent-and-explorer-background) operate after publication. The accent adapter records the prior accent for recovery. The Explorer adapter requires write access to the installed Translucent Windows mod's machine settings, records the original Explorer rule, and checks its managed fields when applying or restoring them. Disabling either plugin stops subsequent synchronization. Each has its own restoration procedure.

Decision 0008 expands the earlier theme-state publisher to the stable active link
and application connectors documented in [themes](themes.md). Flat profiles declare generated sources and eligible destinations. A correct Yazi flavor directory link stays in place. To migrate an earlier split flavor, preflight checks that the directory contains only `flavor.toml` and `tmtheme.xml` and both point to their expected stable artifacts. A changed child or an additional entry blocks replacement. The transaction retains the previous layout for rollback. Complete app outputs and bat caches are generated before pointer publication. Preflight refuses unexpected state objects and other real connector directories. Existing connector files
or links are backed up in the generation journal, flushed and rechecked before
replacement. Failure restores connectors in reverse order and both selection
pointers. Known staged links from prepared transactions are recovered on the next
switch; unknown staging objects and post-write drift refuse destructive recovery.
The Pi connector targets only `themes/dots.json` in an existing agent themes directory;
settings and other themes are untouched. Changed publication renews this link even
when its text is unchanged, using the same backup and restore journal to notify Pi's
directory watcher. Unchanged refresh remains a no-op. No Pi directory is created.
The Codex connector targets only `themes/dots.tmTheme` in an existing Codex
themes directory, using the same backup/restore journal and drift checks.
Publication never creates Codex directories, edits settings/authentication, or
restarts sessions. Unchanged connector links are retained across publications.
Vivid and FSH connectors target only `vivid/themes/dots.yml` and `fsh/dots.ini`
under the configured XDG root when their parents exist. They use the same journal,
backup, conflict refusal and drift checks; publication does not create app directories.
The eza connector targets only `theme.yml` in an existing resolved eza directory, using the same backup, rollback and drift checks. Both publishers validate the absolute destination before connecting; native Windows uses the native link adapter without silent copying. No eza process or directory is created by refresh.
Leaf publishes two links in an existing config root and may journal creation of only its missing `themes` child. Shared-parent creation is recorded once; recovery checks directory identity before removing it. Both connectors retain the usual backup and drift guards. Publication does not replace the Leaf binary or edit its config selector; those require separately authorized changes.
No complete generation or backup is automatically pruned. Reload failures preserve
the published theme and report a retry path; external app state is not rolled back.

FZF environment templates are parsed as restricted literal assignments before
publication. Shell template code is never executed. Invalid statements or color
values refuse the new generation, leaving the active selection intact. Only
validated FZF color tokens enter generated shell initialization; this adds no
hook or general environment-variable injection interface. The Gum shell template
is rendered without execution during publication, refresh or CLI data output.
The owner-authorized interactive Bash/Zsh startup adapters automatically source
the readable published `gum_env.sh`; both shells also reload it on published-generation
changes. Missing files are optional and noninteractive startup does not load it.
Automatic or explicit sourcing executes trusted user-owned shell configuration, including
any personal or bundled overrides; these are not restricted to literal assignments.

The interactive theme switcher does not publish during selection, palette preview,
Back, Cancel or selector failure. It validates the selected ID against its offered
catalog and requires an explicit Apply action before calling the existing theme
publisher, which revalidates the theme and operation set. UI output is treated as
data, never evaluated. Missing tools select a fallback before interaction begins;
UI failure does not retry through another backend. Nonterminal input/output is
refused instead of obtaining confirmation through redirected data streams.

Git theme lifecycle commands use managed-checkout markers, an exclusive user-root
lock, staged clones, validation and atomic journal status updates. Update refuses
dirty or non-fast-forward histories; remove refuses the active theme. Prior trees
remain in `.archives`; interrupted replacements recover from `.transactions` on the
next operation. Imported symlinks and executable theme/config inputs are not used.
These are trusted source directories, not protection against concurrent hostile
replacement. HTTPS/SSH Git can require the user's normal network credentials;
there is no automatic recursive submodule initialization or hook execution.

Wallpaper actions record attempted/successful paths, preserve the successful record
on adapter failure, and use a timeout. An external Android/desktop API may mutate
before failing; there is no promise to recover an unknown prior wallpaper. A palette
switch does not imply wallpaper permission. Only explicit `bg` actions or
`set --background` invoke an adapter. WSL wallpaper is unsupported. Native PowerShell has a separate Windows desktop adapter; see [native PowerShell](powershell.md).

## Managed File Transactions

Windows executable staging and retained backups preserve recognized executable
suffixes because Windows derives executable mode bits from filenames. Journal
payload suffixes are validated against a closed set; arbitrary path fragments
are refused. Legacy unsuffixed journals remain readable, and stored digest
contracts remain unchanged. Native link-target comparisons normalize only
recognized drive/UNC substitution prefixes from observed `readlink` text, never
arbitrary requested device paths or historical digest values.

When a Windows setup failure names a transaction executable, Dots matches
the exact journaled `after` payload before reporting a destination name and
rollback status. A staging error can suggest checking Protection History.
It cannot establish a detection. Setup neither restores quarantined files
nor changes security policy. A missing previously verified Windows Anodize
build is [handled during selection](installation.md#missing-anodize-executable-on-windows)
before acquiring prerequisites. The source-bound digest is checked again
when planning publication, and normal transaction guards still apply.

After a live operation creates suffixed executable payloads, retain the updated
transaction reader until those operations have been undone or their recovery
obligations are finished. Reverting source alone to an older reader would make
it look for unsuffixed payloads; it is not a complete live rollback.

File-ID changes use the same retained Store transaction for the core registry, every affected profile manifest, current receipt identities and any explicitly requested live operations. Preview guards cover all contributing manifests and identity history. Rename-only edits preserve live objects, including drifted or missing sources; live reconciliation keeps its existing source/target checks. Retained old IDs cannot be reused. Original receipt backup pointers survive, and historical journals are never rewritten. Other installations resolve old receipt IDs from registry history without cross-platform state writes. Undo/recovery restore the batch with normal drift protection; they never force stale data.

`files stash`/`files edit` submit complete guarded catalog/link/receipt batches to
the same Store. Stash retains sources and removes only matching links; disabled
resources stop claiming targets and cannot be silently reinstalled. Editing is
metadata-only unless live apply is explicitly requested. Live apply refuses
unrelated links, cross-owner sources, overlaps, unsafe parents, conflicting claims
and receipt drift; occupied regular destinations require backup approval.
Mandatory installation baselines survive `--no-backup`, relocation and temporary
absence. Undo/recovery restore mappings, links and receipts together. Text updates
to existing regular files retain their permission bits.

The shared file engine under decision 0010 implements POSIX add, link and stop-managing remove, plus native-adapter restore, undo, interrupted recovery and bounded checkout installation. Before writes it validates the
complete operation set, source/target overlap, ownership and path boundaries,
then locks the state and affected catalogs. It stages and verifies object copies
before live replacement and records durable per-object phases before renames.
Symlinked parents and special files are refused. Existing unrelated links,
including generated theme connectors, are never overwritten by these operations.

Temporary sibling replacement and reverse rollback preserve the original object.
Recovery compares current objects with recorded before/after identities and
refuses drift. Interrupted rollback is repeatable; unresolved transactions block
new writes. Sources, targets and catalog records participate in the same journal.
Do not claim protection against hostile concurrent filesystem replacement or
applications writing continuously during adoption: close editors/apps before
applying a reviewed batch. Preflight and boundary checks detect observed drift.

The tracked-file browser is a presentation client of the same transaction engine.
Catalog browsing, details, backup toggles and previews do not create state, locks
or journals. Only an explicit Apply choice submits the exact in-memory plan and
guards previously displayed. In addition to operation guards, the browser binds
source composition and non-excluded catalogs (including absent catalogs) to the
preview, so ownership changes require a new review. Source/target guards also
cover no-op plans. It validates selector output against offered choices and never
evaluates labels or paths. An apply failure stops the browser; normal transaction
rollback/recovery remains authoritative. Session backup toggles never write user
preferences or bypass planner refusals. Details display metadata, not contents.

Retained snapshots are opt-in, independent of temporary rollback protection. An
occupied different target requires a verified retained backup before linking.
Backups and journals live in private transaction/state directories outside source
repositories. On success without retained backups, content payloads are discarded;
prior catalog/link metadata and hashes remain. Undo uses verified unchanged
repository content where possible and refuses unavailable original content.
Retained snapshot payloads are not automatically pruned. Backup restore changes
data objects; undo reverses catalog ownership too. No automatic force or pruning
route is implemented for those catalog snapshots. The shared `bak` command has
its own explicit delete/prune operations within the same transaction Store; see
[backups and safe links](backups.md).

`files check` is a bounded, explicit catalog-pruning operation: only absent source
paths qualify, never dangling source symlinks or filesystem errors. Unavailable
repositories are skipped. Target objects and installation receipts are untouched.
Per-entry review and final batch approval precede writes unless `--yes` is given;
dry-run always remains read-only. Composition/catalog digests and source absence
guard the approved batch. The transaction engine distinguishes ENOENT from other
object-inspection errors when checking guards. One transaction journals all changed
catalogs; prior catalog metadata supports undo without retained payload snapshots.

An explicit `files remove` of a replaced mapping or a manually deleted repository source edits only the selected profile mapping. The operation preserves the destination, existing receipts and reserved identities. If removal depends on the source being absent, apply rechecks that absence. Undo restores the mapping metadata.

Adoption uses registered roots, excludes known credentials and local/generated
state, and rejects recognizable credential material without printing content.
The shared discovery/adoption exclusions prune known cache/session/dependency
trees, cookies, backup files and generated application previews; see
[system discovery](files.md#user-configuration-discovery). Human grouping and
hidden-status summaries never alter the scan's adoption eligibility or JSON data.
These checks are conservative rather than exhaustive. No command automatically
stages, commits or publishes adopted files. Remove keeps the repository source
and a regular usable config; it is not destructive repository deletion.

## Recursive Git Operations

The [Git family](git.md) is a separate bounded Git workflow, not a managed-file
transaction. Status, info, submodule inspection/completion and previews are local
and read-only. Actual sync/publish use
per-repository common-directory locks, observed-state rechecks, explicit branch
choices and conservative refusal policies. Git hooks/signing and credential
helpers remain active during explicitly requested real operations. Only sync
--init authorizes missing-submodule initialization. Publication validates the
actual push URL and configured owner, uses explicit refspecs, retains staged
pointer intent and blocks dependent parents after child failure. `publish --all`
stages ordinary files from the repository root with literal gitlink exclusions;
tracked files beneath ignored directories remain eligible, without force-adding
ignored new files. A staging failure may leave partial index changes for review.
Completed work
is retained; no multi-repository rollback is promised. Tests never perform these
operations against live repositories or external services.

Scoped `git submodules publish` applies the same Git checks to a selected forest.
It requires PATH or explicit `--all-submodules`, previews once and confirms once.
Excluded parent indexes, HEADs and remotes are never modified by the engine;
changed child pointers are reported for later recording. Registration/selection
checks repeat before a selected repository is published and after fetching.
Missing or unsafe children remain blocked, and safe siblings may continue.
This remains an incremental Git workflow, not a rollback transaction. Inspection
and completion never initialize children, fetch, acquire mutation locks or reveal
URL credentials/query strings/fragments. Hooks remain trusted user code and can
have their own external effects.

## Anodize authoring and apply

For a single image or comparison sheet, Patina stages the encode before approval and publishes it as a create-only transaction. The store serializes concurrent saves and publishes the staged sibling with an atomic no-replace operation. An occupied automatic name advances to the next free suffix and prompts again during interactive single-image saves. An occupied explicit single-image target fails. Dry-run leaves no background directory or journal. Undo verifies the saved image before removing it.

With `--all-themes --yes`, one terminal approval covers every listed theme and selected style, including collision numbering. Each output is relative to its personal theme backgrounds folder. Patina stages one result at a time after approval and retains a separate create-only transaction for each success. A failed theme or style leaves earlier saves available to undo. If the input changes, Patina stops the batch and reports the remaining count.

Interactive Extract keeps candidates in temporary storage. Saving an accepted candidate uses the normal theme-create transaction and checks the original image for drift. Save and apply performs the publication review after the theme is saved. Declining activation keeps that saved theme available.

Create/import/edit and export-to-file use the existing file transaction Store with retained snapshots. Existing IDs/export destinations, generated-file drift and unsafe theme objects are refused. Complete staging and digest guards protect saves; existing file history, undo and recovery routes apply. Saves do not activate themes. [Anodize](anodize.md) documents confirmation, copied versus referenced wallpaper, and bounded input formats. Apply uses the existing theme publisher after template/target preflight. Explicit wallpaper changes are journaled post-publication adapter actions; a wallpaper failure leaves the app theme published and returns an error. Read-only previews only use disposable temporary rendering directories.

## Generated theme commands

Theme command wrappers and completion registrations are generated only from trusted
Dots templates and validated names. Imported theme code is never executed. Owned
immutable command generations carry checksums; drift blocks replacement and
rollback. Publication records previous/new command pointers in the owning theme
or import journal before switching. Failed parent operations restore both theme
and command state. Command-only refresh has its own durable journal. Incomplete
parent transactions must be recovered before an unrelated command publication.
Unmanaged state paths and symlinked ancestors are refused. Existing PATH commands
keep precedence, and reserved names remain accessible through full-ID routes.

## Dots shell environment

Profile settings and legacy config.env are parsed as literal data, never sourced. Invalid settings preserve previously resolved values. Initialization does not create settings files or publish themes. Portable shell.tsv snapshots are part of the existing theme transaction and are read without evaluation. The legacy repository cleanup was explicitly approved and retained a recovery copy of the removed source files; no home-directory legacy selection files were removed.

## File-style edits and refresh notifications

`theme colors set/reset` uses the existing file Store with retained backups,
complete-file guards and atomic replacement. Dry-run creates no state. Publication
validates all style references before committing generated JSON/Lua/LS_COLORS.
Saved configuration and theme publication are separate transactions: a failed
`--apply` keeps the saved rules and reports that publication needs retrying.
An optional two-second DDS broadcast follows publication; it carries only the
state-root identity, never an executable or a path to load. Notification failure
does not undo a published theme. Plugin snapshot errors retain previous colors.

## Bounded checkout installation

File copies are flushed through writable handles before they close, retaining
source permissions and Windows read-only attributes on the copy without changing
the source. Flush errors remain fatal. Native theme preparation flushes owned
generated files through the platform adapter. Windows directory flushing and
power-loss guarantees remain outside the supported contract. Installation receipt
fingerprints and published text share permission-preserving preparation; actual
post-install permission drift still blocks restoration.

[Setup](installation.md) preflights catalog composition, source contents and target identities before replacement. It retains verified original backups and journals its installation record with the same operation batch. Correct pre-existing links are not claimed. Unrelated links and conflicts block the batch; ordinary occupied objects require the displayed backup/replacement approval. Update reconciliation preserves the first installation baseline.

For a connector installed on both sides of a subsequent directory-link replacement, setup verifies the historical ownership and original directory payload before reconciling their receipts. Uninstall applies child cleanup to the restored copy of that directory and preserves the retained backup for recovery. See [restore and recovery](installation.md#restore-and-recovery).

Uninstall restores only unchanged owned targets; drift remains visible and retained. Empty created-directory cleanup uses separate guarded file transactions. Catalogs, checkouts, generated payloads and recovery records are retained. The shared platform adapter refuses symlinked ancestors, unsupported Windows reparse points and unavailable link capability. Windows flushes payload/journal files, but lacks POSIX directory-fsync/power-loss guarantees; native evidence is required before claiming platform validation.

Theme preparation creates inactive immutable payloads marked `staged`; it publishes nothing. Setup's file transaction owns pointer/connector publication and recovery. These payloads are not mistaken for interrupted normal theme journals. Git updates remain separate non-atomic stages, retain completed updates on later setup failure, and never discard dirty work or recursively initialize private sources. Dry-run performs no writes or network access.

## Starship palette updates

The explicitly enabled Starship theme plugin updates only Dots-selected palettes in the active config and saved Blastoff `dots` theme. It validates TOML, preserves unrelated values/bytes and extra colors, acquires Blastoff operation locks, and records both changed targets in a retained-backup file transaction. Existing configured symlinks are resolved with identity guards and preserved, rather than replaced. Missing files stay absent. Concurrent edits, malformed representations and special files are refused. Plugin failures leave the published theme selected; transaction recovery and drift-aware undo follow the normal file-operation contract. Blastoff provenance is not rewritten to hide external palette edits.

## Git platform companion

The fixed consolidated `dots:git` mapping may select only `config/git/gitplatform`
inside its source directory, pointing at one of four regular sibling platform
files. This does not relax arbitrary source/target overlap or symlink-parent
checks. Known platform-link replacements are previewed, guarded and journaled
with retained installation baselines; unrelated objects and owned-target drift
are refused. Correct pre-existing selectors remain unowned, stash preserves
source content, and uninstall preserves drift. Direct link operations involving
this companion retain receipt recovery data even when optional snapshots are off.

The bounded Termux consolidation migration retires only recognized Androidots
Git catalog/import mappings and verified legacy links, including matching dangling links. It
retains historical receipt baselines, verifies effective configuration without
printing values or executing credential helpers, and undoes failed verification.
It never removes moved platform source files.

A conventionally named sibling Wiki is included in read-only Git reports after matching its remote identity. Top-level sync and publish include declared Wikis only. Explicit Wiki synchronization or publication rechecks the sibling association. Publication also checks the effective push destination.

## File-picker previews

The [file selectors](files.md#interactive-file-pickers) obtain operands, never
approval. A complete guarded plan and the existing confirmation are still required.
Picker snapshots contain metadata only in private temporary directories and are
removed on normal completion/cancellation. They create no managed state or journals.
Preview helpers receive validated opaque tokens, never shell-interpolated paths.
Content preview is an explicit Alt-C action with bounded reads and escaped control
characters. It refuses excluded/credential-like content, special objects and
unrelated links; a target link may resolve only to its recorded regular source.
These checks are conservative and do not promise exhaustive secret detection.
No editor, arbitrary preview plugin, shell startup or previewed configuration is
executed. Selection does not change backup, rollback or drift protection.

## Native PowerShell publication

Native Windows file operations and theme publication use the shared `Store` guards, preparation, journals, reverse-order rollback, retained backups and drift-aware undo. Publication and recovery use the same theme locks on Windows and POSIX. Native setup renders inactive payloads before its transaction publishes pointers; it never invokes desktop effects or hooks. Unknown reparse points, WSL/device paths, reserved Windows path components and duplicate operation targets are refused. Link privilege failures never enable elevation, Developer Mode or an automatic copy fallback.

Native command generations carry a manifest and are checked before replacement. Unrelated active pointers and modified commands require review. Legacy unfinished Bash theme publication journals are refused on the native path; Windows and WSL installations must remain separate. Explicit wallpaper effects have a recorded attempt and result, but changing an external application's desktop state is not filesystem rollback. See [native PowerShell](powershell.md) for current limits.

Anodize promotion stages a complete destination and removes the source only as a
second operation in the same retained transaction. Copy mode keeps the source and
requires a distinct unused ID. Both roots are collision-checked; source/destination
and authoring-input digests bind review to apply. Receipt drift and unsafe trees
are refused. Interactive selection and mode generation use disposable storage,
never approve an operation, and never publish themes or invoke hooks. Source image
copying preserves the original image.

## wttr cache and completion

Weather refresh writes only a private disposable cache containing the requested location (including coordinates), bounded upstream data and retry/reservation metadata. Background views may spawn a bounded HTTP refresh but use a configured location or read cached geo city/address data only; strict `--cached` never spawns or writes. Foreground automatic refresh may invoke the existing Termux location helper and its reverse-geocoding service. Stock requests use bounded native curl, disable curlrc/globbing, preserve successful response bytes and never populate the weather cache; service pages and moon routes skip location. It does not change permissions, install dependencies or modify Android provider gates. Completion installation is explicit, preflights all targets and uses the shared Store transaction/backup/drift/undo contracts. It never changes shell profiles automatically. See [weather recovery](wttr.md#cache-and-recovery).

The Television connector targets only `themes/dots.toml` in an existing resolved app directory. Its missing `themes` child may be created with a durable journal. Bash records creation intent and directory identity, refuses ambiguous recovery or replacement-directory drift, and removes only an empty owned directory; interruption between creation and recording identity requires manual recovery. Native publication uses Store parent creation and rollback. Existing theme files/links retain the usual backup and drift safeguards. No Television process is started by publication.

## Startup preparation and checkout acquisition

Native startup bundles are rebuildable private caches, not managed app files.
Preparation validates shell syntax and atomically publishes complete generations;
cache metadata contains no caller environment values. Hook diagnostics store only
names, provenance and sensitivity, redacting private values at display time. The POSIX compiler retains current and previous immutable generations under its publisher lock. Every shell opens the candidate bundle before validating it. Retirement verifies generation identity, payload digest, layout and ownership. Older-format bundles can be removed by the reviewed Cleanup builds group, which also rechecks the pointers and process references under the publisher lock.

An explicitly installed bootstrap snippet may acquire a missing checkout through
a prompt-free Git clone on interactive startup. Its private sibling staging directory records version, status, destination and ref in an atomically replaced `journal.json`. Publication moves the checkout without replacing an occupied destination. Concurrent callers reuse a completed valid checkout. It never updates an existing
checkout or installs packages/application configurations. Failed staging is
retained for inspection. See [bootstrap recovery](profiles.md#missing-checkout-bootstrap).

## Explicit startup diagnostics

`dots debug startup` is read-only unless `--live` or `--isolated` is supplied.
`--live` explicitly authorizes the child shell's normal startup hooks and their
usual side effects; it does not promise rollback or sandboxing. `--isolated` and
curated self-tests use disposable public sources and owned runtime roots. Trace reports contain source/timing/status metadata and sanitized changes. They never contain expanded commands, function bodies or alias expansions. Explicit `--show-values NAME` may include a bounded non-sensitive scalar representation; sensitive names/private-hook values remain redacted. Raw Bash/Zsh state comparisons use an anonymous pipe and bounded memory, never a persisted dump; PowerShell sanitizes changes before writing its event file. Arbitrary child output is discarded. Diagnostics
do not source cached guards, rebuild caches during inspection, or execute routes
to explain resolution. See [debugging](debug.md).

Command inspection looks up the requested name in the caller's aliases and
functions and checks same-name executables on PATH. Explicit `debug command
--source` displays the selected alias declaration, function definition or
readable text file. Alias expansions and function bodies stay out of listings,
completion, recordings and traces. Inspection never evaluates an alias.
Explicit `--edit` hands the binding's known writable regular text file to the
configured editor with literal arguments. The editor owns any subsequent save.

Platform file-ID normalization is an in-memory read step. It must not rewrite receipts or historical journals during inspection or unchanged installation. When an authorized transaction updates a receipt, original backups and drift guards survive the canonical ID change; undo/recovery continue to use the original journal data. See [identity contracts](specification.md#canonical-platform-file-identities).

Opt-in PATH recording installs native hooks only when generated start code is explicitly evaluated or `DOTS_DEBUG_RECORD=path` is supplied before startup. It writes only PATH/location metadata to private bounded temporary storage, preserves conflicting hooks by refusing activation, keeps subshell changes separate, and removes its own recording on normal exit. It does not promise to reconstruct history before activation. A stopped recorder retains evidence until shell exit; abrupt termination can leave disposable temporary files. Ordinary PATH/status inspection does not install hooks or run startup.

## Wiki generation and publication

Wiki inspection/source-only checks never acquire repositories or write exports. Explicit builds preflight all source/target guards, refuse generated-file drift, preserve unknown files and use retained common transactions for replacement, removal, rollback and undo. Initial acquisition uses a staging directory, lock and durable journal, with atomic no-replace publication.

Wiki Git operations preserve ordinary ownership/upstream/refspec/lock checks. The associated wiki follows successful source publication and must match the selected source content; wiki-only publication verifies published source evidence. No automatic generation, staging, commit or push is installed. Completed Git work is retained after partial failure.

## Keybinding inspection

Key browsing never executes binding actions, shell/Lua configuration or returned code. Caller adapters export mapping metadata on demand, omitting shell macro/command bodies and Lua function bodies. Temporary preview/Neovim snapshots are inert data; the picker clears inherited FZF action/preview options and uses numeric selection identities. Application queries never start a tmux server or initialize missing plugins. Configured binding identifiers and source paths remain visible; no environment-value dump is performed.

Interactive Zsh integration also owns ephemeral IPC endpoints beneath an
owner-only runtime directory. Prompt/command/exit hooks create and remove only
that session's socket and directory; these disposable endpoints are outside
managed-file journals. Browser requests never create them. Native map dumps
travel through anonymous pipes and a private socket, remain in bounded memory,
and are parsed with shell macro bodies omitted from output. No requests evaluate
code or inject terminal input. Workers have a two-second deadline; clients have
a one-second transport deadline. Busy, mismatched, ambiguous or unsafe endpoints
produce configured-only coverage. Abrupt termination may leave a stale endpoint;
inspection ignores it and does not prune another session's files.

## Bundled application ownership

Blastoff/pkgs installation and removal use the shared Dots file transaction and receipt for command links, Bash/Zsh completion and manuals; Fish completion follows the existing Fish catalog mapping. All targets preflight together. Modified owned targets and foreign symlinks remain protected, and uninstall restores unchanged targets to their retained baseline. No source repositories, application data or host packages are deleted by combined uninstall. The former standalone installers are not invoked.

`dots blastoff` forwards explicit application actions to Blastoff's validated TOML, guarded symlink and lock implementation. New retained snapshots use the shared Bak catalog; linked theme selection composes snapshots, link and provenance in one Store transaction. Editing and other application writes retain their own publication boundary after the snapshot succeeds. Shared backup deletion guards payloads and removes only proven owned empty containers; old app pairs retain their documented partial-deletion behavior. Internal transaction recovery copies remain independent. `dots pkgs` forwards explicit package operations to its native-manager confirmation/execution boundary; package effects have no Dots filesystem rollback. See [application boundaries](bundled-applications.md).

## Legacy application migration

`dots files migrate-apps` is read-only unless `--yes` is supplied; `--dry-run` takes precedence. Known receipt paths are constrained before hash verification and all planned inputs are guarded. Replacement and retirement share retained backups, rollback and the installation baseline. Unsupported/edited ownership blocks apply; unknown payloads and existing recovery data are retained. No old uninstaller, package manager, theme publication or unrelated catalog installation runs. See [migration boundaries](plugins.md#legacy-application-migration).

## Termux drawer updates

[Title commands](termux.md#session-titles) preview by default. A plain-shell change writes one sanitized OSC title to the verified local controlling terminal. In tmux, the caller must descend from the selected pane of one verified local client. Wrapped attachments also verify the launcher, original PTY and server socket. Dots skips SSH clients and refuses ambiguous manual targets. Runtime tmux options and terminal text are transient. They do not edit Android properties or rename workspaces. Use `--apply` to restore computed text.

The drawer can expose thread names and filenames as well as project, program, workspace and state labels. Termux can repeat a background title in a toast. Use `termux.title.thread_title=false` and `termux.title.file=false` to hide those details. Avoid secrets in temporary labels or window names. The renderer accepts only recognized Codex title fields after foreground verification. It never reads conversation history or editor contents for the drawer.

The file switch controls display. While Neovim runs, other clients on the same tmux server can inspect the transient `@dots-drawer-editor` option. It holds a TUI PID, process start time, file kind and hex-encoded path, limited to a basename for a recognized Codex draft. Hex is reversible. The drawer checks the foreground group, terminal, executable name and start time. The Ctrl+G suffix also requires the independent editor mode marker and a verified Codex parent. On exit Neovim clears only its own signal. A stale signal alone cannot restore a file label.

## Codex attention bridge

Native Windows attention storage requires a protected current-user/SYSTEM ACL
and refuses unsafe existing directories, reparse points and multiply-linked
files. It never repairs live ACLs automatically. PID/creation-time identity does
not establish a visible terminal pane or focus, so native observations cannot
automatically acknowledge or suppress events. The private exact-event
acknowledgement revalidates the thread, event and expiry. Windows recording is
marker-gated, stores no excerpt and does not invoke previous notify commands;
the application's existing notification owner remains authoritative. Hook
installation/trust, real delivery and remote-session continuity require separate
activation acceptance.

Config edits of toast and vibration fields use the existing Store, comment-preserving
TOML edits, bounded regular-file reads, stale guards and retained undo. They
preserve unrelated event, focus and hook policy. Discovery and previews neither
deliver Android notifications nor restart workers; color values are parsed as
data and message arguments remain literal.

The new vibration count is bounded to ten pulses; a pulse is at most ten seconds
and its API call has a five-second deadline. Failures stop the sequence without
retries. Repeats run in finite helper processes, independent of worker polling;
the existing event claim prevents replay. Completed helpers are reaped on ticks.
`dots debug alert [--type regular|finished|plan-ready]` sends a fixed local test message and configured vibration even with `--json`. It creates no Codex event or persistent test state. Generic diagnostics, help, completion and curated self-tests never send a test alert. Ctrl-C stops remaining test pulses after any bounded active request. Android effects already issued cannot be rolled back.

Regular and finished device settings are independent native TOML fields. Plan-ready delivery reuses finished settings with a yellow foreground and optional overrides. Config edits and discovery never send a device test. Acknowledgement preserves a confirmed question while it remains unanswered. Renderer snapshots store identifiers and flags without question text.

Plan detection uses bounded `#{C/r:…}` searches inside tmux on the visible screen of verified foreground Codex panes. Dots receives row numbers and stores only flags for these checks. It never captures pane text, reads scrollback or opens Codex transcripts. An unreadable, malformed or oversized published preferences file suppresses searches. Missing or older preferences use the default enabled setting. **Verbose tmux server logging can record searched lines, including sensitive text.** Disable the checks with `dots config set tmux.indicators.plan.enabled false` and verify the active profile before using verbose logging around sensitive content.

The implementation prompt can change the color of a real completion only after a fresh pane and thread match. Screen text alone cannot create an event, approve an action or trigger delivery. The worker records the Plan-ready flag when it claims the event. Queue upgrades and worker replacement preserve event IDs and acknowledgement state. Previously claimed events stay claimed.

The [Codex attention integration](themes.md#codex-attention-notifications) is explicitly installed through the existing Store: complete preflight, retained backups, reverse-order rollback and drift-checked undo cover the three personal configuration files. Preview creates no state and prints paths only, never configuration bodies or prior notification arguments. Existing hook handlers and downstream notify commands are preserved; linked personal configurations require source-owner maintenance. Setup never trusts hooks, changes approval policy, restarts Codex or installs Android packages.

The [harness setup helper](tmux.md#enable-pi-and-claude-code) previews a Pi extension link and a Claude Code settings merge. It refuses occupied extension paths or linked settings and uses a retained Store transaction with drift checks. The observers validate foreground process and pane identities. Pi uses in-memory plugin flags and running agent IDs. Neither observer opens transcript files or forwards user messages. The Neovim hook publishes only a PID and a fixed mode name. A private worker FIFO carries only wake signals.

A Todo launch in tmux can set a temporary pane option with the launcher PID, process start time and a digest binding the server socket, pane and linked thread. A second option records the automatic popup label for comparison inside tmux. The status helper receives only the comparison result for that label. It checks the terminal, foreground process ancestry, start time and thread identity. A clipped thread ID requires an unambiguous worker match. Cleanup checks ownership before removing the options. Missing or stale evidence disables Todo presentation. An idle check creates no event or device alert.

Observational callbacks accept bounded JSON, store only event identifiers and sanitized message excerpts in an owner-only runtime directory, and return no model context or permission decision. The worker uses local process metadata and bounded tmux queries, never process argv/environment dumps or conversation history. Excerpts are erased on delivery/dismissal (SQLite secure deletion enabled); unmatched candidates expire after ten minutes. Queue/snapshot state is disposable runtime data rather than a managed configuration transaction. Existing foreign/insecure runtime objects are refused.

By default an updated worker shows only the Codex event label in Android toasts. The private queue still holds bounded excerpts until delivery, dismissal or expiry. Selecting `detailed` can expose location and message text on screen, including excerpts already queued. The worker chooses the [format](configuration.md#codex-warning-toast) when it claims the event. A later change cannot replay that claim. The fixed labels for Pi and Claude Code never include message excerpts.

Fixed argv and option termination keep message text out of shell evaluation. Device calls and a preserved downstream notifier have bounded lifetimes, suppressed output and independent failure handling. Automated tests substitute Android commands and own all homes, state roots and tmux sockets. Conservative Termux focus keeps questions independent of client focus. Ordinary completions use verified tmux window selection. An outstanding implementation choice stays yellow even after explicit acknowledgement. Explicit acknowledgement checks current pane/thread identity. Alert navigation pins socket/session identity and the invoking client, with other-server attachment available only through an explicit New Termux action. Runtime schema extension preserves queued event IDs. Actual device appearance and hook trust remain manual acceptance. No trust bypass is installed.

## Todo goals

Interactive [editor input](todo.md#edit-in-your-editor) passes a private,
short-lived file containing just the chosen value or a blank note to the
user's `EDITOR` command as a literal path. Only use a trusted editor. Its
plugins, backups and history are controlled by the editor. Todo removes its
temporary directory after return, cancellation or failure. It checks the saved
file type, size, encoding and field constraints before the ordinary guarded
goal write. A failed editor, unchanged buffer or stale selection cannot
overwrite a goal. Tmux handoff targets the verified invoking client.

[Codex synchronization](todo.md#codex-synchronization) is opt-in. Discovery uses the configured app-server. It does not edit Codex databases, read rollout files, submit turns or decide approvals. Task names, directories, objectives, plan text, observed checklists, review values and delivery receipts can be sensitive. They stay in private user state. Ordinary chat messages, tool output and authentication headers are excluded. Credential-pattern screening is limited. Review names and promoted steps before saving to a project, since a linked title can subsequently change from either side. Task content grants no authority to execute it.

The [tmux footer](tmux.md#agent-rows) reads private counts by verified thread UUID with a read-only connection and no lock wait. It skips missing, unsafe or busy data. Progress records carry counts and timing only. The footer cannot launch Codex, read project goal documents, promote a checklist step or mark work complete.

Automatic sync writes only through verified links. Busy and uncertain state can suspend changes. Field choices are checked against the reviewed values. File undo covers the journaled Todo change. It cannot retract a delivered RPC, cancel running work or remove the private association. Pause work and detach the link before restoring an earlier goal file where appropriate. Unknown delivery requires inspection before retry. Only explicit Run or an approved implementation handoff can activate a goal through Todo.

Service setup preflights the registration and merges owned groups in `CODEX_HOME/hooks.json`, preserving other hooks. File changes use retained transactions. Supervisor failures after apply trigger a guarded inverse and runtime recovery attempt. Review the manager if recovery fails. Uninstall verifies ownership, preserves unrelated later hook changes and retains history. Review trust separately in Codex. The service never authorizes its own hooks.

Goal documents are updated through the shared file transaction store with complete guarded preparation and retained recovery copies. Reads, help, completion, briefs and dry runs create no storage, locks or journals. Unsafe targets, malformed/unsupported data and concurrent changes are refused. A stale popup selection must be reread and reviewed; it cannot silently overwrite a newer document. Unchanged updates are no-ops.

An effective edit to an older goal document writes schema 2, or schema 3 when adding goals or assigning labels. Update readers and any running worker before writing schema 3. The UTF-8 text transaction retains the exact prior bytes for guarded undo. Removed goals reserve their labels and aliases. Automatic naming applies on creation. A title change leaves the label intact.

`todo labels` previews all goals in the selected scope. Only `--yes` applies assignments, and `--expect TOKEN` binds approval to reviewed input and assignments. Correct proposals by exact UUID. Saved labels need an explicit edit to rename. Preflight all names, tags and size limits before the single guarded write. The operation neither activates Codex nor restarts services.

Appending a note preserves existing text and uses the same size limits and concurrency guards as other updates. Repeating an append is an intentional new addition, not an idempotent replacement.

Project mutations retain the project-name tag and backfill missing tags throughout only that selected goal file, including completed/removed records. Requested changes and repairs share one preflight, guarded write and retained transaction; dry-run/results include repaired records. Only effectively changed records receive new update timestamps. Read-only commands never repair tags. Tag/document limits refuse the complete operation before any write, naming goals whose tag lists are full; custom tags are not discarded. A project rename preserves prior tags while requiring the new name. Global goal tags remain user-controlled.

Remove is a soft deletion requiring a separate interactive default-Cancel confirmation or explicit `--yes`; parent removal requires explicit subtree selection. Restore preserves previous fields/status apart from required project-tag repair and update timestamps. Existing file history/recover/undo controls apply to reported transaction IDs and retain their drift checks. A skill link uses the managed-file workflow and does not overwrite an unrelated existing skill. Briefs and stored goal text neither execute commands nor grant additional authorization. See [todo](todo.md).

## Named profile changes

Profile creation writes the definition and empty preferences together. Activation
validates the profile and guards its selection, mappings and preference inputs.
The native file transaction store handles preflight, retained recovery, rollback
and drift-aware undo. Interactive changes show a preview and default to cancel.
Redirected mutations require `--yes`. Use `--dry-run` for read-only planning.
Deactivation can clear a stale selection without loading its definition.
A selection never triggers installation, a package operation, shell hooks or theme
publication. Dots refuses linked override paths and protects `.overrides` from
use as a managed file source. Named overrides cannot contribute PATH entries,
additional commands or generated namespaces. Undoing creation requires clearing
the matching selection first. Undo of a description edit restores the original
definition bytes, including hand-edited spacing.

## Profile configuration migration

`dots config set/unset` and explicit migration submit guarded batches to the existing Store with retained backups. Migration previews by default, excludes user themes and named runtime stores, refuses conflicting destinations, symlinks, special objects, oversized files and recognizable credentials, and does not execute migrated hooks. It verifies all copies before removal, rolls back completed replacements in reverse order, and uses normal drift-aware undo/recovery. Explicit setting values are validated before writing; sensitive environment declarations must be references and inspection redacts them. Saved configuration never installs mappings or reloads a shell automatically. These are conservative checks, not a general secret scanner or protection against hostile filesystem races. See [migration](profiles.md#migrate-existing-configuration).

Explicit regular-file copy mappings use the same installation receipt and first-install backup as links. Source and destination digests bind the plan; identical copies are no-ops, modified installed copies block updates, and uninstall/undo preserve the original baseline. Directory copy installation remains refused. Stash retains copied content and its receipt while disabling the mapping.

Core-registry and profile mapping changes form one Store transaction, including schema-2 tracking. Preflight guards cover the registry, source composition and profile manifests; failure restores both files, and undo refuses post-apply drift. Registry identities are retained when a profile removes a mapping. Legacy journals retain their existing schema and recovery payloads. Profile alias edits validate all profile namespaces and guard their manifests before saving.


## Automatic visual refresh after config saves

Key-only interactive `dots config set KEY` uses the same guarded Config draft and default-Cancel review as the browser. Opening or cancelling the editor does not save, and selecting a value alone does not approve a write. `--no-refresh` also applies to guided edits; data and dry-run invocations require an explicit value.

A visual config save authorizes publication of affected active visual preferences and bounded first-party consumer notifications. `--dry-run` is read-only and `--no-refresh` saves only. The save and visual publication have separate retained transactions: a publication failure does not erase a successful save. Both theme pointers and the prior generation are guarded, and Store coordinates with existing theme locks. Reload failure leaves committed publication intact and is reported separately. Arbitrary theme hooks, connector installation, theme selection and attention acknowledgement are excluded. Refresh verifies tmux checkout/profile/state and server/socket identity before changing owned visual options. See [configuration refresh](profiles.md#effective-visual-values-and-refresh).

Configuration application/formatting edits use the same retained Store plans,
input guards, preview and undo as profile edits. Native wttr edits additionally
guard the selected path and resolved target, preserve comments/unknown fields
with a maintenance-time TOML parser, and validate the proposed native document
before applying. A newly appearing user weather config invalidates an earlier
fallback-file preview. Native file reads/edits never invoke weather providers.
FZF defaults are literal data; owned pickers allow only compatible options and
safe navigation bindings and retain their own identity/action protocol. Neovim
loads bounded JSON, never evaluated Lua; status placement accepts named owned
components. The static config audit never imports/executes inspected sources.

## Registering existing repository sources

Existing-source registration references already-present repository content; it does not copy, execute, or import nested link referents. Declared source roots, private exclusions, nested repository boundaries, unsupported objects, unsafe ancestors and target conflicts remain checked. A correct pre-existing destination link is guarded but neither replaced nor claimed by installation. Registry/profile changes and any newly created links/receipts share one Store transaction; location inputs also participate in preview guards. New link baselines survive uninstall/undo, while metadata-only undo preserves pre-existing links. Ordinary adoption retains its credential/content inspection and copy verification. See [registration](files.md#register-files-already-in-the-repository).

## Package operations and optional setup

`pkgs upgrade` is explicit approval for unattended supported user-wide updates;
`pkgs refresh` likewise authorizes supported repository metadata refreshes without
an extra confirmation flag. `pkgs install NAME ...` or accepting an install-picker
selection authorizes installation the same way; supported native confirmation
flags are supplied automatically. Picker cancellation and dry-run do not install
packages. Native privileges and manager protections still apply. Remove/restore
retain confirmation. Policies are trusted executable argv sequences, with no
implicit shell. Read/preview/export never execute hooks. Direct-target skips
are not dependency holds. Formatting cannot infer success from output text.

For Linux and WSL system package transactions, sudo reads the password directly
from the controlling terminal and manages cached credentials under the user's
sudo policy. A detached process invokes sudo with `-n`. Termux uses its native
package frontend.

The [Termux APT frontend](packages.md#termux-package-frontend) can run akg with `-y` for authorized installs and unrestricted upgrades. This includes community AKGUR packages and their install scripts unless `AKG_NO_AKGUR` is set. Explicit AKGUR installs require an eligible cached record. Dots refuses conflicting installed sources, alternate package roots and unsafe qualified targets. Native akg owns package verification and dependency resolution. Dry-run never calls akg, including its native dry-run, which can refresh indexes. The wrapper never retries failed akg operations with pkg. Named or filtered upgrades stay scoped to pkg and report skipped AKGUR targets. Removals preserve the existing approval and pkg path.

On the pkg path, `pkg --check-mirror` can select a configured mirror and change repository files during automatic APT upgrades. Its opt-out remains effective. `--fix-missing` can leave archives held back. A conflicting bulk backend is refused. Native status and observed installed versions govern the result. Package and mirror effects are outside Dots filesystem rollback.

Compact uninstall output shows manager, scope and targets before the existing
removal confirmation; installed-only guards and native prompts remain active.
Installed/Removed summaries list requested targets only after all transaction
commands succeed. They do not assert newly changed dependencies or versions;
failed, cancelled and empty plans omit these success summaries. Raw output and
dry-run retain full command details. See [package output](packages.md#output).

Compact upgrade summaries compare bounded local installed-version snapshots.
Inventory failures produce an unavailable summary while leaving native upgrade
execution/status authoritative. They never cause a retry or infer successful
updates from attempted package names. Raw/redirected/dry-run paths add no snapshot
queries. Compact filtering of npm deprecation notices preserves other warnings,
errors and native status; full raw output remains available. Independent pip
upgrades retain failed package identities/statuses while continuing other targets.
Only verified successful targets enter a partial update summary. Package recipes
stop on their own failure; manager before/after hooks are boundaries and manager
replacement recipes remain atomic. Interruptions stop the run. Pip resolves each
target separately and does not roll back successful package changes.

Global npm upgrades use targeted installs without adding `--force` to ordinary
batches; explicit replacement recipes retain their literal flags. Compact pip
progress uses native transfer counts and elapsed silence, never invented progress
or automatic termination of quiet builds. Native process exit status remains
authoritative, and raw/ordinary redirected subprocess output is preserved.
Compact npm activity enables native info events only in the child environment,
without automatically changing script approvals or terminating quiet transactions. Explicit
logging environment/CLI overrides remain effective; raw/redirected execution
keeps the caller's logging environment.

Automatic unnamed global npm upgrades query native candidate versions before installing ordinary targets, preserving already-current installed files. Read-only queries also run for dry-run and may refresh native metadata caches; query failures prevent default installation. Explicit targets, project operations and custom recipes retain their semantics. See [scope and recipe boundaries](packages.md#upgrade-and-scope).

Compact global npm install/upgrade can offer separate default-no script approval
after a successful native transaction reports blocked scripts. Only validated
package/version identities are candidates; installed metadata is checked before
and after approval. The one-run allow-scripts permission is name-specific, and
the rebuild operand is the reviewed exact version. No persistent policy or
blanket permission is written. --yes cannot bypass review. No terminal, declined
approval, unknown output or metadata drift cannot authorize scripts. Project and
custom-scope recipes retain native approval instructions. The rebuild uses info
logging to verify native script completion; failure or missing evidence remains
nonzero. Raw/redirected/dry-run modes do not prompt, and failed installs are never
automatically retried. Package script effects have no Dots filesystem rollback.

Successful npm script runs may save a bounded atomic completion receipt in pkgs
state. It only suppresses repeated review for an unchanged installed tree; it never
authorizes execution. Missing or stale receipts, version/reinstall drift and missing
build artifacts require review again. Receipt failures cannot turn a failed script
into success. Receipt storage does not modify npm allow policies.
New receipts are finalized after the successful review/rebuild batch, with reviewed metadata rechecked and final nested build outputs fingerprinted. Declined targets never qualify; failed or interrupted batches save no new receipts. Metadata, fingerprint or storage failures leave the affected run without new evidence and emit a warning. Existing receipts are not migrated or refreshed merely because a package is present.

Automatic Termux pip and uv-tool upgrades restrict native resolution to wheels; unsupported
newer source builds can leave a compatible installed version unchanged. uv uses
`--no-build`, permits cached built wheels and retains native tool settings. Explicit
build/binary controls, named targets and replacement recipes preserve native behavior.
Impossible resolutions remain failures; there is no automatic source-build retry.

Automatic gem upgrades honor a self-update restriction declared by the selected RubyGems runtime. The dry run shows the skip reason. Otherwise the plan includes the native `gem update --system --no-document` command, which enforces its own permission and distribution checks. Set `pkgs.upgrade.gem_system` to false to disable this step.

Default Go upgrades compare installed build versions with native latest-module
queries and install only newer eligible tools through `go install PACKAGE@latest`.
Queries run outside the project, with toolchain downloads disabled and the existing
deadline. Query failures prevent that manager's default installs; current/newer
versions are neither reinstalled nor downgraded. Identity/source exclusions and
skip policies still apply. Dry-run may query metadata but never installs. Explicit
replacement recipes retain their literal arguments and own update semantics.

`upgrade ls` / `upgrade --list` / `upls` query native update metadata without
transactions or recipe execution. System queries do not refresh their indexes;
language registries may update metadata caches. Native query failures stay visible.
APT mirror size mismatches keep their failure status and integrity checks.

`cleanup [FILE]` requires preview, FZF selection and a separate default-no terminal
confirmation; `--yes` cannot bypass it. Only disabled entries with the exact
source/editable reason are considered. Current pip provenance and negative system
ownership evidence must support removal; unknown/system-owned/other-scope records
are excluded. After confirmation, recheck manifest/config/profile guards and
selected installed metadata before native pip uninstall. Verify absence after
success. Keep source trees and manifest records. No filesystem undo can restore
removed packages. `--dry-run` and `--json` cannot remove anything.

Editable manifests are validated data, with disabled source entries and explicit
pins. Export files and Config edits use guarded Store writes/backups; package
changes themselves have no Dots rollback. Optional setup `--packages FILE` runs
declared package groups before configuration and rechecks file guards. Package
failure prevents configuration writes; packages already changed remain after
any later failure or file undo. No undeclared runtime/manager bootstrap or
package removal follows from setup rollback. See [package behavior](packages.md).

`export --update` preserves manual pins, disabled entries and absent desired
packages while refreshing inventory evidence. File writes retain Store guards
and backups. The explicit `--update` action authorizes that merge/write without
another confirmation flag; ordinary snapshot replacement retains confirmation.
`git publish --update-packages` explicitly includes the current
profile manifest alongside the normal publication selection; it refuses partial
staging of that file and never broadens staging to unrelated files. Incomplete
inventory stops before publication. After approval, later failures can retain a
refreshed/staged manifest and completed Git work; Git remains incremental.

## Setup preparation and selective ownership

A streamed installer runs downloaded code. Trust the source and revision before invoking it. Root installers separate runtime preparation, checkout acquisition and configuration review. A missing checkout cannot be repaired by a symlinked rc. Personal startup can only offer a local runtime repair in an interactive terminal. Neither that repair nor shell startup authorizes file installation.

The dependency stage respects package exclusions. Optional upstream releases require a matching native asset from the declared repository, an HTTPS URL, bounded contents and a matching SHA-256 from release metadata. This verifies the download against that publisher's metadata, without independent publisher authentication. An executable is staged as a regular file for the managed transaction. Setup does not extract archive paths into the home directory. The transaction publishes prepared payloads before dependent links, validates changed managed links while rollback remains possible and records the new receipt last. The first backup index survives reinstallation. A legacy Fish or Nushell parent can be redirected only through a recognized, guarded bridge.

The terminal wizard is read-only until explicit preparation approval. Dry-run never fetches, builds, installs packages, creates staging or writes preferences. Package/module/build effects are separate from managed publication; stage failures stop subsequent work and retained effects are reported. Revalidate all input guards before the final combined Store transaction. Neither file rollback nor uninstall removes packages, retained fonts/registrations, source/build caches or saved preferences. Font app-setting baselines and existing installer copy baselines remain distinct.

Expected catalog directory links may translate child operations to an ordinary physical source path, guarded by the exact mapping and lexical link. Foreign/broken/nested links remain refused; legacy receipt reconciliation preserves original backup references. Leaf fetches only its pinned public source into owned storage, refuses changed cache/source evidence, and publishes a verified regular executable with retained backup. WinGet is restricted to exact community IDs and explicit scope, without implicit elevation, source acceptance, provider bootstrap or trust changes.

Configuration key migration (`config migrate --keys`) is explicit and preview-first. It guards shared inputs and affected profile chains, rejects contradictory aliases and compares effective consumer values before a retained Store transaction. For an application identity, contradictory declarations in the same scope report both spellings and the source before any write. A profile override keeps its scope even when its current value equals an inherited value. The migration preserves unrelated fields and TOML comments; interrupted writes use normal recovery, and undo refuses drift. It never selects a theme or activates a profile.


## Moving backups and reviewed replacement

`bak create` moves by default; `--copy` is explicit. Restore retains its payload and backs up occupied destinations. Links and setup replacements use whole-batch preflight, guarded parents, durable Store journals and reverse rollback. `--no-backup` permits replacement without new retention; temporary rollback copies remain until commit and earlier baselines stay protected. Delete/prune are explicit and cannot delete required uninstall originals; unfinished transactions block new publication.

Bootstrap prepares reviewed prerequisites and leaves managed configuration unpublished on preparation failure. External package effects remain. Acquisition cannot replace an occupied destination. Windows Developer Mode is a separate explicit offer; there is no silent copying or elevation.

Native installer and bootstrap Python discovery disable manager auto-installation
and remove both legacy launcher acquisition variables only for the probe,
restoring the caller's environment afterward. A discovery query cannot serve as
approval to acquire a runtime; see [bootstrap prerequisites](installation.md#fresh-machine-bootstrap).

Preference layout migration/import preflights the complete destination set and guards source manifests/preferences alongside target files. Source appearance wins only inside the portable import allowlist; structural and native application files are excluded. Stale inputs refuse saving, failed writes roll back and successful saves retain ordinary file-transaction undo. These operations never publish themes or reload applications.

## Tmux widget refresh

The documented tmux widgets may schedule bounded disposable-cache workers during status rendering. Cache snapshots use private atomic files and nonblocking locks. This is separate from managed installation transactions. The explicitly enabled Termux clock worker may call `termux-geo --json` while a client is attached; the helper owns Android acquisition, address-service limits and its private cache. Widget records do not copy coordinates or provider diagnostics. Ordinary weather cache-only/help/preview paths retain their read-only boundaries. Git workers disable optional locks and prompts and never fetch. Tests use owned roots, mocked providers and private tmux sockets. See [widget behavior](tmux.md#retained-widget-readings).


## Optional tmux quota provider

A [`slice` harness icon](tmux.md#harness-usage-slices) opts the displayed marker into bounded background usage checks for its own harness. Codex and Claude Code request `aistat usage codex` and `aistat usage claude` respectively, even if the numeric widget is hidden or disabled. Pi makes no request. Config previews use a fixed example. To stop automatic checks for a harness, select a static icon and, for Codex, disable the percentage widget as well.

A visible quota widget can start a bounded `aistat usage codex` refresh while a Codex client exists under the current user account. The status helper inspects a bounded prefix of the invocation only for live processes named `codex` under that account. Only a client-presence flag enters the status output. Argument values stay out of logs and caches. An explicit `codex-usage` invocation can start or join the same refresh from a shell. It never installs the tool, switches accounts or parses credentials. aistat owns its existing account store, usage cache and any OAuth refresh/write-back it performs; those external provider operations are outside Dots managed-file transactions. Dots reads authentication-file metadata solely for cache invalidation and stores sanitized quota data in private disposable snapshots. Provider stdout is size-limited and parsed as data; stderr, emails, tokens and raw response bodies are not retained or shown. Tests replace the provider and own all home/config/cache/state paths. Config reads, help, completion and publication never fetch usage.
