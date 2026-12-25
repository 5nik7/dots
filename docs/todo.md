# Goals with todo

`dots todo` manages goals for the active Dots checkout. Standalone `todo` selects the deepest enclosing Git worktree or explicitly configured project, and uses global goals outside a project. Project detection shares the tmux workspace resolver and never scans a directory tree. Git errors, missing Git inside a repository, and invalid project configuration are errors, not reasons to create global goals.

```bash
dots todo add "Improve shell startup" --priority high --tag performance
todo add "Rework configuration" --label config-rework
todo note config-rework "Keep machine-specific settings separate."
todo add "Finish settings screen" --due 2026-11-15
todo list --status open --tag ui
todo --global add "Plan next month"
todo --project "/path/with spaces" list
todo brief config-rework
```

`--project` selects an existing directory explicitly, including a non-Git project. Project registrations use `dots/projects.json` under the native configuration root, with the existing `schema: 1`, `roots` and `projects` arrays. The `projects` entries define explicit project boundaries; `roots` remains a discovery setting for the session browser. Git worktrees and nested repositories have separate goal files. Scope overrides belong to standalone `todo`; `dots todo` always selects Dots.

The document and brief readers use the shared [CLI Markdown viewer](configuration.md#markdown-viewer)
inside Dots' existing scrollable interfaces. This affects only display; copied and
printed briefs, Markdown exports and Codex submissions keep their complete original text.

## Choosing a label

Create a goal with a title and use the suggested short name right away.

```bash
todo add "Fix tmux status bar"
todo note tmux-status-bar "Check the narrow layout too."
todo add "Add hierarchical Config browsing and shared value editors" --label config-editors
todo edit config-editors --title "Improve shared editors"
todo note config-editors "The label survives a title change."
todo edit config-editors --label shared-editors
```

Todo saves each label with its goal. A title change in Todo or Codex leaves it alone.
Automatic names use up to three meaningful words and 24 characters. Repeated names
get a number such as `tmux-status-bar-2`. To choose your own, use `--label` on
`add` or `edit`. Start with a lowercase ASCII letter and use up to 64 lowercase
letters, digits, dots, underscores or hyphens. Avoid a trailing dot or a name
made entirely of hexadecimal digits. Explicit collisions are refused. A goal
reserves both its label and any alias in that scope, even after removal.

Press Tab after `todo note ` to choose a goal. The styled Zsh fzf-tab picker
lets you search by title and inserts only the selector. Active goals come first,
then completed ones. An older goal without a label offers its alias or a unique
UUID prefix. Type an alias or UUID prefix before Tab to complete one directly.
Use `@dead` for a hexadecimal alias. Bare hexadecimal text always selects a UUID
or unique UUID prefix. All goal operands accept labels, including `--parent`.
Links, parent references, popup actions and agent instructions use full UUIDs.

### Assign labels to existing goals

Run `todo labels` for a read-only review of the entire selected scope, including
completed and removed goals. Existing labels stay fixed. Compatible aliases are
reused before generating names from titles. Pass one `--set FULL_UUID=LABEL` per
correction. Repeat those options when saving.

```bash
todo labels --dry-run
todo labels --set FULL_UUID=config-editors
todo labels --set FULL_UUID=config-editors --yes --expect REVIEW_TOKEN
```

Replace the placeholders with the full UUID and the token from the **corrected**
preview. `--expect` rejects changed input or a different mapping. Omit `--dry-run` when applying. Only `--yes`
saves. The entire batch uses one retained transaction. For recovery, review
`dots files undo TRANSACTION_ID --dry-run` before undoing it. Rerunning the
assignment when all labels are saved makes no changes. `todo labels --json` is
the label-to-UUID lookup for scripts. Existing goal JSON remains schema 2.

Update other readers and restart any older Todo sync worker before the first
schema 3 write, including creating a goal. An enabled worker can be refreshed
with `todo service stop --yes` and `todo service start --yes` after checking
`todo service status`. These actions are separate from label review.

## Commands and fields

Bare invocation opens the popup when terminal streams are interactive and the terminal is usable; redirected output lists active goals. `browse` requests the popup explicitly, while `--print`, `--json` and `--markdown` bypass it. Help does not resolve a project or inspect goal data.

| Command | Behavior |
| --- | --- |
| `labels [--set FULL_UUID=LABEL] [--expect TOKEN] [--yes]` | Review or save missing labels for this scope |
| `add TITLE [--label LABEL]` | Create an open, normal-priority goal; omitted titles prompt interactively |
| `list` | Query goals in the selected scope |
| `show LABEL` | Show a goal and descendants, including removed records |
| `edit LABEL [--field FIELD] [--editor]` | Choose a field to edit, open one directly, or supply replacement values |
| `note LABEL [TEXT]` | Append details to notes. Omit the text to use interactive input or `--editor` |
| `start LABEL` | Set status to doing |
| `done LABEL` | Complete the goal after all nonremoved descendants are complete |
| `reopen LABEL` | Set status to open; reopen a completed parent before its children |
| `remove LABEL` | Soft-remove a goal, retaining its fields and status |
| `restore LABEL` | Restore a removed goal; restore its parent first |
| `next` | Show the highest-ranked open/doing goal with no unfinished descendants |
| `brief LABEL` | Print a read-only `/plan` interview brief for the complete subtree |
| `plan LABEL` | Launch/resume the goal's named Codex thread in Plan Mode; `--new` starts a new association, `--dry-run` previews |
| `codex [LABEL]` | [Browse private tasks](#codex-synchronization), objectives, plans and checklists |
| `link LABEL --thread THREAD`, `unlink LABEL` | Associate or detach a conversation |
| `run LABEL [--save]`, `pause LABEL` | Activate a persistent Codex goal, save it paused or pause it |
| `sync [--history]`, `sync --status` | Refresh and reconcile, or read the last snapshot |
| `conflicts [LABEL]` | Inspect or resolve diverging edits |
| `service ACTION` | Manage optional supervision and hooks |
| `browse` | Open the goal popup |
| `path` | Print the exact storage path |

Goals accept notes, priority (`high`, `normal`, `low`), repeatable tags, an optional ISO calendar due date and repeatable acceptance criteria. `add --parent LABEL` creates a subgoal; a completed parent must be reopened first. Acceptance criteria are statements to verify, not automatically evaluated checks.

Aliases remain optional additional names. Use `add --alias NAME` or `edit LABEL --alias NAME` to assign one and `edit LABEL --clear alias` to clear it. An alias has the same character and length rules as a label but allows hexadecimal names and a trailing dot. `@NAME` selects the alias explicitly. Clearing an alias leaves the saved label intact. Restore a removed goal before editing its names.

`edit` supports `--title`, `--label`, `--alias`, `--notes`, `--priority`, `--tag`, `--due`, `--accept`, and `--status open|doing|blocked|done`. Supplied notes, tags and acceptance criteria replace that field, with the required project tag retained. Repeat `--clear notes|due|tags|acceptance|alias` to clear fields; clearing project tags removes custom tags and leaves the project tag. Empty notes can also be supplied literally. There is no automatic reparenting or completion propagation.

Project goals automatically keep the resolved project folder name as a tag: `dots` in this checkout, for example. Names preserve case, spaces and Unicode; a filesystem-root project uses its root anchor. The tag is appended after custom tags only when that exact value is absent. Global goals have no required tag. Folder renames require the new name while retaining previous tags as ordinary editable tags. Use `--tag=-name` for a tag beginning with a dash.

Every successful goal-changing command fills missing project tags throughout that selected project's goal file, including subgoals, completed goals and removed records. The requested changes and backfill share one guarded transaction; previews/results include repaired records, and only changed records receive a new `updated` timestamp. A same-value edit can therefore repair older goals; repeating it after repair is a no-op. Reads never backfill, and other projects are not scanned. The project tag counts toward the 256-tag limit; affected goal IDs are reported and nothing is written if it will not fit. Custom tags are never silently discarded.

`note LABEL TEXT` appends literal, possibly multiline text to the notes field, inserting a blank line when needed without changing existing text. It adds no timestamps or independent note records. Omit TEXT for interactive multiline input; noninteractive use and `--json`/`--dry-run` require explicit text. Blank additions, removed goals and appends exceeding the notes limit are refused. Use `--` before text beginning with a dash. Cancellation writes nothing. Repeating a note intentionally appends it again.

List filters are `--query TEXT`, `--status`, `--priority`, repeatable `--tag`, `--overdue`, `--all`, and `--removed`. Query words match case-insensitively across labels, aliases, titles, notes, tags and acceptance criteria. Filters combine; all requested tags must match. Active views exclude done and removed records. `--all` includes done but still excludes removed; `--removed` selects removed records. Overdue means unfinished and due before the local calendar date. Ordering is priority, due date (unset last), creation timestamp, then ID. `next` excludes blocked and removed goals and never changes status.

Use `--` before a title beginning with a dash. `list --markdown` and `show LABEL --markdown` export a readable document. `--json` produces the versioned contract described in [the specification](specification.md#todo-goal-documents). JSON, Markdown, completion, brief and path output bypass decoration. Ordinary human views share Dots semantic colors, icon controls and plain fallbacks.

Todo human views use a two-space base indent with flush-left headings. Lists put the label (falling back to an alias or short UUID) on its own line above the title/status/priority summary, both at the same indent, with one blank line between goals. List Project/Goals fields use a single label/value gap; other detail views retain aligned values. This spacing also applies to implicit/`--print` lists and the missing-FZF fallback; wrapped lines within a goal stay together. `show` expands each goal into a prominent title, labeled fields, notes and acceptance blocks, and full UUID metadata. Titles are bold theme bright_magenta; labels and aliases use bold theme accent, including parent names; open is bold theme bright_green; high is bold theme warning, normal is regular orange, and low is bold muted. UUID identifiers retain their existing styling. Notes and acceptance text retain normal foreground. Popup rows and previews share these styles, while popup rows stay compact. At narrow widths UUID metadata moves below its label. Help uses plain command definitions with Dots-owned styling, including on Python 3.14.

## Edit in your editor

Use `--editor` to open a temporary file in the program named by your
`EDITOR` environment variable. The examples use a goal labeled `config-editors`.

```bash
todo edit config-editors --editor
todo edit config-editors --field notes --editor
todo note config-editors --editor
todo browse --editor
```

The first command opens the field picker. The second opens all existing notes
for replacement. The third starts with an empty file and appends what you write
after the existing notes. In the browser, choose **Edit** or **Add note**.
The same options work with `dots todo` in the Dots checkout.

Use `--field` to go straight to `title`, `label`, `alias`, `notes`, `status`,
`priority`, `tags`, `due` or `acceptance`. Write one tag or acceptance criterion
per line. Notes support multiple lines. Use one line for the other fields.
The normal validation and completion rules still apply.

Save and exit to apply your edit. Quitting without saving leaves the goal
unchanged. A blank **Add note** buffer does nothing. Saving an empty **Edit →
notes** buffer clears the existing notes. An editor failure or a concurrent
goal-file change prevents the write. The temporary file is removed on exit.

To make this the default for interactive edits and notes, run
`dots config set todo.use_editor true`. Use `--no-editor` for a single built-in
prompt or `dots config set todo.use_editor false` to restore built-in prompts.
The preference applies on the next invocation. New-goal titles and filters keep
their existing prompts.

Set `EDITOR` to a command that waits for the file to close, such as `nvim`
or `code --wait`. Quote paths with spaces inside the variable. In PowerShell
set `$env:EDITOR` to a native executable and any required arguments. Todo passes
the file as the last argument. Shell aliases, pipelines and substitutions are
not evaluated. For scripts, supply literal values such as `--notes TEXT` or
`note LABEL TEXT` without editor flags. JSON, dry runs and redirected edits
never launch the editor.

## Storage and recovery

Project files live at `.dots/todo.json`; they are portable and may be committed using the project's ordinary Git workflow. Global files live at `<Dots state root>/todo/global.json`: normally `~/.local/state/dots` on POSIX and `%LOCALAPPDATA%/dots` on Windows, or `$XDG_STATE_HOME/dots` when explicitly set. Native Windows and WSL keep separate state. Only linked fields participate in optional Codex synchronization. Git staging, commits and publication stay manual.

Only a successful mutation initializes storage. Listing, completion, help, briefs, previews and `--dry-run` do not create directories, locks or state. Updates use the existing guarded transaction engine, retain recovery copies and reject concurrent changes. Malformed documents, unsupported schemas, links, special files and unsafe parents are refused. Repeating an unchanged update writes nothing. Use the reported transaction with `dots files history`, `dots files recover`, and `dots files undo` under their existing drift rules; undo can restore an entire previous goal document, whereas `todo restore` changes only the selected removed goals.

A goal creation, label edit or confirmed assignment writes schema 3. Schema 1 and 2 files remain readable. Adding a new goal leaves older goals without labels until review. Unrelated edits to older files use schema 2. Reads, dry runs and unchanged edits preserve the original file. Older clients that only support schemas 1 and 2 cannot open schema 3.

Remove asks for confirmation in a terminal and requires `--yes` otherwise. JSON removal requires `--yes` or `--dry-run`. Removing a parent with live descendants requires `--recursive`; recursive restore restores all descendants. Removed records are retained without automatic pruning. All mutating routes accept `--dry-run`. Data output never prompts. Exit statuses are 0 for success (including empty/unchanged results), 1 for operation/storage errors, 2 for argument errors and 130 for cancellation.

## Popup and agent handoff

The Dots launcher includes **todo**, opening the Dots project browser. FZF owns the popup in tmux; outside tmux and on native Windows it uses the terminal. Enter opens goal actions. Alt-N creates a goal, Alt-F changes filters, F1 shows keys, Escape returns, and Ctrl-C cancels. Preview controls are Alt-P and Alt-J/K. Empty searches retain New/Filters/Help/Back. Query and goal focus survive actions. Text entry and readers open only after the chooser closes. Optional Gum provides single/multiline input, with plain terminal input when unavailable. A failed running input is never retried through a different backend.

Both tree and regular FZF pickers in `todo` and `dots todo` put the label last. Older records fall back to their alias or the first nine characters of the UUID.

```text
󰄱 Restore Codex… · doing · restore-codex
󰄵 Add hierarchical Config… · done · config-editors
```

`󰄱` marks open, doing and blocked goals. `󰄵` marks done goals. Removed goals show `removed` and keep their underlying completion icon. Use Alt-F or `browse --all` to include completed work. Long titles shorten first. Search by title, label, alias or UUID even if rows are clipped. The preview shows the full label, any distinct alias, priority, due date and full UUID. Actions still use the full UUID. [Configure the checkboxes](configuration.md#todo-synchronization) independently of the tmux icon.

Previews are inert snapshots addressed by numeric tokens. Each write rereads the document and refuses stale selection. Removal offers Cancel first and identifies the affected subtree. Missing FZF or popup support lists goals with an explanation; no action is selected automatically. The tmux goal browser stays nearly full screen with a one-cell outer margin. Its bottom preview expands into all space left after the current search matches, headers and notices, recalculating while you type and when the selector resizes. Expansion keeps every matching goal visible. Crowded or zero-match results use the compact four-row preview, shrinking further on short terminals. For example, at 80×24 without a notice, one match gets 12 preview rows, five get eight, and nine or more retain four. Alt-J/K scrolls the full details. Alt-P keeps a hidden preview hidden during searches and restores its current adaptive size when shown. Outside tmux, the terminal browser uses the same adaptive policy; older FZF capabilities retain the static compact layout.

Goal actions include **add note** for multiline appending. **Edit → label** sets or renames the label. **Edit → alias** manages a separate alias. An empty alias clears it. Inputs open after the chooser closes and retain UUID-based selection when returning to the browser.

When several clients share the invoking tmux session, use `todo browse --client CLIENT` (or the Dots launcher with its `--client` option). The popup targets only that client. Direct invocation refuses an ambiguous client; native Windows uses the terminal and does not support tmux client targeting.

## Todo skills

Three repository-owned skills support different tasks and are available across projects through managed links:

| Skill | Use |
| --- | --- |
| `dots-todo` | Everyday goal management, scope selection and progress updates |
| `dots-todo-planning` | Interview about a selected goal, then save and implement its agreed linked goal tree on request |
| `dots-todo-maintenance` | Develop or debug Todo's CLI, storage, popup and Codex handoffs |

Normal automatic skill discovery remains enabled. You can also ask “Use $dots-todo-planning to plan goal config-rework” or “Use $dots-todo-maintenance to fix Todo preview sizing.” The general skill routes specialized tasks without imposing an interview on ordinary goal creation or progress updates. The maintenance skill resolves the intended Dots source checkout before reading its [maintenance guide](../agents/guides/todo.md).

The managed resources `dots:todo-skill`, `dots:todo-planning-skill` and `dots:todo-maintenance-skill` target their corresponding directories under `~/.codex/skills` on all platforms. Preview them with:

```sh
dots files link dots:todo-skill dots:todo-planning-skill dots:todo-maintenance-skill --dry-run
```

Then use the normal explicit apply workflow. Existing content follows the managed backup/recovery rules. A custom user skill directory requires an explicit resource target override; the command never changes agent settings or copies skills into arbitrary projects. Repository discovery uses `.agents/skills`. Newly opened Codex clients can discover the installed skills.

Every printed, copied and Codex-submitted planning brief optionally references `$dots-todo-planning`, retaining complete instructions when the skill is unavailable. Full goal/subgoal notes, criteria and completed context remain attached. Brief generation does not launch an agent, start a goal or expand task authorization. Briefs contain labeled POSIX and native PowerShell scope examples.

## Plan a goal in Codex

Run `todo plan ID` (or `dots todo plan ID` for Dots) to open a planning conversation for the selected goal and all nonremoved descendants. Labels and aliases work as usual. Direct invocation uses the current terminal. **Plan in Codex** in the popup closes the menu and opens a new tmux window on the invoking server/client; outside tmux it uses the current terminal. The new tmux window uses the configured `status.todo` icon (normally 󰄬), with `todo` as the short fallback for an empty icon. Window numbers, status markers and attention styling remain available; the full title stays inside Codex. The action requires a terminal and refuses removed goals. Opening a plan does not change goal status.

In tmux, starting or resuming through Todo lets the [status marker](tmux.md#attention-and-status) show a check while Codex is idle. A finished turn uses the green alert first. The check then takes the usual idle color until work resumes. Dots hides the automatic popup name beside the marker and preserves custom names. A matching window name or a manual Codex resume outside Todo does not enable this behavior.

Thread names follow `[project] alias — goal title`, omitting absent aliases and using `global` for global goals. Labels never enter the thread name, objective or conflict comparison. Every selected goal owns its own thread; selecting a child does not reuse its parent's association. Later launches resume that thread. Synchronized names follow the field review rules below. Idle threads receive refreshed goal context. Active turns and pending questions attach without another submission. `--new` records a new association and retains the old conversation. `--dry-run` prints a preview without contacting Codex or writing state.

Termux uses the existing `codex-termux` runit server and effective runit port; it does not start/restart the service or change personal settings. The optional Python WebSocket dependency is declared in [`tools/requirements-todo-codex.txt`](../tools/requirements-todo-codex.txt). Native Linux, WSL and Windows use their native Codex daemon/proxy; starting that local daemon is part of an explicit launch. Missing runtimes, dependencies, connections or Plan Mode capabilities report an error. Model, configured Plan reasoning effort, approval and sandbox settings are inherited. The launcher uses the app-server's explicit Plan Mode and verifies it before attaching the TUI. It does not install/update Codex or alter authentication, hook trust or configuration.

Both the goal list and agent-brief reader provide these shortcuts and selectable actions:

| Key | Action |
| --- | --- |
| Alt-C | Plan in Codex |
| Alt-O | Close the popup and containing Dots menu, then print the entire brief |
| Alt-Y | Copy the entire brief and remain in the browser |

Copy retains the search and focused goal/brief line. The exported text is identical to `todo brief ID`, including its `/plan` prefix, and is never restricted to the selected line or current search matches. Printing from a tmux `run-shell` binding uses tmux's normal command-output display; it does not type into the existing pane. Clipboard writes use `termux-clipboard-set`, Wayland `wl-copy`, X11 `xclip`/`xsel`, or native PowerShell `Set-Clipboard`. Missing or failed clipboard support keeps the browser open with an explanation. Brief actions use the shared fitted FZF reader; ordinary details retain their existing read-only reader.

The brief directs Codex to inspect the project, ask focused questions in batches of one to three, and develop an agreed plan and goal tree. Work packages receive acceptance criteria; useful nested work becomes grandchildren. Existing children and completed context retain their UUIDs. The agent remains read-only in Plan Mode and finishes with a proposed plan containing the agreed goal tree and acceptance criteria. Choose Codex's normal implementation action, or leave Plan Mode and say **Implement the plan**: the agent rereads the store, creates/updates the agreed goals through scoped Todo commands, attaches children with full parent UUIDs, verifies the tree, and continues directly into implementation. No separate save request or repeat interview is required. An explicit **Save these goals** request remains save-only and stops after reporting saved IDs. New goals start open and inherit their immediate parent's priority unless agreed otherwise. During implementation, the agent starts the selected parent and starts each subgoal when work begins, leaving upcoming goals open. It appends progress and verification to notes, completes verified children before their parent, and records genuine blockers without claiming completion. Existing completed work and partial saves are reconciled rather than duplicated. The brief's instructions guide the agent; goal writes retain normal Codex permissions and Todo transaction checks. They do not switch modes themselves or override an active Plan Mode restriction. Updated briefs apply on their next submission; busy conversations still attach without injected replacement prompts.

Thread associations are private local state under `<Dots state root>/todo/codex`, separate from portable goal JSON. Project threads use the project root; global threads remember the first launch directory. A launch lock prevents simultaneous creation. A receipt is saved before submission: if delivery becomes uncertain, the next launch attaches without resending so you can inspect the thread first. Use an exported brief to continue manually or `--new` for a fresh conversation. Already-created conversations are retained on failure; local association writes and Codex conversations are outside goal-file undo transactions.

## Codex synchronization

Each Codex conversation is a private task. The task list includes ordinary chats from every project visible to the configured Codex app-server. Child agents appear under their parent. **Alt-T** from Todo opens Tasks, Plans, Goals, archived history, conflicts and sync status. Open a task to inspect its directory, thread ID, linked Todo ID, native objective and usage, proposals and latest recorded checklist. **Open in Codex** resumes the conversation without submitting a planning prompt.

### Enable background sync

Start with a preview. Enabling the service starts the initial import when a supervisor and Codex are available. It also allows the worker to reconcile existing links across projects. Review any project files that may contain shared work.

```bash
todo service enable --dry-run
todo service enable --yes
todo service status
todo sync --status --json
```

Review the new Todo commands in Codex `/hooks` on the client or server that runs them. Trust stays under your control. Session and prompt hooks supply the handoff instructions. A successful `update_plan` can supply checklist steps when the host exposes that hook. Stop and Interrupt request a refresh. An ended turn never counts as completed work. The worker also listens for app-server changes and polls every 30 seconds by default. It reconnects when the existing Codex server returns.

On Termux, keep the existing codex-termux runit server available. Sync has its own runit service. Linux and WSL use user systemd where available. Native Windows uses a current-user scheduled task. With no supported supervisor, use `todo service foreground` in a dedicated terminal. Use `todo service stop --yes` or `start --yes` for temporary control. `disable --yes` stops supervision and makes the installed hooks inert. `uninstall --yes` removes the owned registration and hooks. Both retain your private history, links and Todos. Stop or pause native work separately. See [service safety](safety.md#todo-goals).

### Find and link work

```bash
todo sync --history
todo codex --all-projects --archived
todo codex --query startup
todo codex --thread THREAD --json
todo link GOAL_ID --thread THREAD --dry-run
todo link GOAL_ID --thread THREAD --yes
todo codex GOAL_ID --open
```

`todo sync` refreshes the private index across projects and reconciles links in the selected scope. The first scan includes all available history by default. `--history` requests a fresh history scan including archived threads. Large scans continue across normal passes. `todo sync --status` reads the last snapshot offline. Inspect gaps, unavailable goals or incomplete plans before relying on old data. An app-server can omit old or ephemeral work. A transient checklist that no listener recorded cannot be recovered from a transcript. Archived and agent threads are context only.

Scoped task views show the linked label alongside the UUID when available. Standalone `todo codex --all-projects` searches across scopes and keeps the UUID to avoid confusing same-named goals in different projects. For changes, select the owning project or global scope. Register non-Git project directories in the workspace configuration so automatic discovery and explicit links agree. `dots todo` stays pinned to Dots. A link associates one full Todo UUID with one top-level thread on the same backend. Link creation records the current values on both sides. It preserves existing differences. Use `--replace` only to transfer that association after checking both threads. `todo unlink GOAL_ID --yes` detaches without deleting conversations or goals.

To create a new portable goal from a task, use `todo codex --thread THREAD --save --yes`. It copies the title, generates a label and links the task. Project goals can enter Git, so review the title first. Only agreed work packages belong in the goal tree. Use `todo codex GOAL_ID --promote 2 --yes` to save checklist step 2 as an open child. Repeating the same promotion in one turn reuses the saved child. A completed checklist step alone cannot complete a Todo.

### Plans, objectives and progress

```bash
todo codex GOAL_ID --plan-text "Revised scope and checks" --yes
todo codex GOAL_ID --revision REVISION --yes
todo run GOAL_ID --save --yes
todo codex GOAL_ID --objective "Ship the agreed changes and tests" --yes
todo sync
todo run GOAL_ID --yes
todo pause GOAL_ID --yes
```

Codex proposals and private edits are separate revisions. Select a revision from the task details or by its displayed ID. The next idle `todo plan` submission includes that selection as reference material. An agent in an existing chat can read it with `todo codex GOAL_ID --json`. Already sent messages remain intact.

After leaving Plan Mode, **Save these goals** saves the agreed tree and requests a paused persistent Codex goal through the planning skill. **Implement the plan** saves the tree and authorizes activation. For a manual handoff, `run --save` saves paused and `run` activates. **Run can immediately consume Codex usage.** `start` alone only updates Todo. For a new native goal, the default objective uses the title and acceptance criteria. Supply `--objective` to `run` at creation, or edit the linked objective privately with `codex --objective`. Existing unrelated work must be reviewed before reuse. The planning skill depends on the agent following the handoff and having a verifiable current thread. If that step fails, check the saved IDs and link explicitly.

The [tmux agent rows](tmux.md#agent-rows) use the same descendant count as the goal preview. The worker checks linked files for changes between polls and verifies checklist turns with Codex. A title checklist can still appear when the worker is offline. Showing progress never changes a goal.

After linking, Todo title edits and Codex renames flow both ways. The Codex display name can include the project and alias. Notes, tags, priority, acceptance and aliases remain owned by Todo. Native objectives are editable in both places. Native active, paused, blocked or limited, and complete map to doing, open, blocked and done. A matched completion waits for every nonremoved descendant. A completed Todo cannot reopen automatically. Local open, blocked and done changes can pause, block or complete an existing native goal. Sync never starts a goal.

### Resolve a conflict

```bash
todo conflicts --json
todo conflicts GOAL_ID --field title --resolve codex --yes
todo conflicts GOAL_ID --field objective --resolve merge --value "Reviewed objective" --yes
todo conflicts GOAL_ID --field status --resolve todo --yes
```

Concurrent edits to different fields can merge. A conflict shows both values. Choose `todo` or `codex`, or merge a title or objective. Activating a native goal always requires Run. A stale decision is refused. Busy, removed, archived, replaced or uncertain work can be deferred. For a replaced goal, review the new native identity and explicitly unlink and relink if appropriate. For an interrupted save, inspect the task and saved goals before retrying. Use `--dry-run` to check the intended target offline. Use [Todo preferences](configuration.md#todo-synchronization) to change history, polling or visibility.

## Verification and platform limits

`python3 -B tools/test_todo.py -v` exercises isolated scope, lifecycle, query, transaction, handoff and completion behavior. `python3 -B tools/generate_todo_commands.py --check` verifies static adapters against their shared definitions. Follow [testing](testing.md#todo-goals) for planning, popup and isolated native Codex checks. Native Linux/WSL/Windows Codex daemon, terminal and clipboard acceptance remains separate from Termux and controller fixtures. Windows application destinations are unchanged. Reminders, recurring goals, structured dependency graphs and aggregation of portable goal documents remain outside this version.

## Human tree views

Human lists and popup rows default to `formatting.todo.list_type=tree`.
Use `todo list --list-type regular` or `todo browse --list-type regular` for a
flat view, or save that preference through `dots config`. Trees keep parents
before children and rank siblings by priority, due date, creation time and UUID.
Filters retain muted ancestor context; the count includes matching goals only.
Context rows expose read-only details and cannot start editing, planning or goal
mutations. Popup fuzzy search rebuilds the hierarchy from an inert private
snapshot, without opening the store or running goal content. An independent New
Goal action remains available. Existing guarded updates still reread the store.

`colors.todo.field.FIELD.label` and `.value` style labels, aliases, IDs, titles, notes,
tags, due/parent fields, subgoal identities/titles, counts, acceptance and dates.
Status/priority have their existing semantic styles. Todo indentation, level
indentation, spacing and alignment remain scoped to its human views. JSON,
Markdown, briefs and goal storage retain their existing contracts.
