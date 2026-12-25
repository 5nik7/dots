# Project-aware todo

## Edit a field or append a note with EDITOR

**Implemented.** The dots-todo-maintenance family shares [field editing](../docs/todo.md#edit-in-your-editor)
between `todo`, `dots todo` and both existing pickers. It supports `--editor`,
`--no-editor` and direct `edit --field FIELD` selection. **Config update.** The boolean
`todo.use_editor` defaults to false, inherits profile over parent over shared
defaults and takes effect on the next invocation. **Menu update.** Edit opens
the chosen value and Add note starts empty. New goals and filters keep the
existing prompts. The editor owns its appearance and tmux uses the invoking client.

**Verification.** Seven editor tests covered private buffers, literal arguments,
cancellation, unchanged files, failure, stale writes, limits and noninteractive
output. Real Neovim ran in isolated Termux terminals through the Bash and
PowerShell launchers. Private two-client tmux tests covered both actions at
40, 80 and 120 columns and the default Gum workflow. Seven shell tests and
118 completion contexts passed. The Config browser, precedence, reset, local
activation and sync controls passed isolated checks. Topic and reference docs
and the local Wiki are synchronized.
Existing launchers and profile storage cover delivery. No additional Windows
destination, bootstrap prerequisite or introductory README change is needed.
Native Windows PowerShell 5.1/7, Linux and WSL acceptance remains pending.

## Persistent goal labels (2026-12-25)

**Implemented.** Todo `ac367f35b98845028f849e80b568cf0e` tracks label generation
and selection, reversible migration, shell completion, presentation and verification.
New goals receive a short name from their title. The `--label` option chooses
or renames it. The saved name is independent of title, UUID and legacy alias.
Label assignment leaves Codex links, thread names and conflict baselines intact.
The [review workflow](../docs/todo.md#assign-labels-to-existing-goals) covers the
whole scope, including completed and removed work. Before live assignment, review
the mapping and refresh any older sync worker separately.

**Delivery.** The family owner remains dots-todo-maintenance. Update both goal
pickers and existing Edit actions. Keep bulk review in the CLI so a popup selection
cannot approve an entire project. No configuration integration change needed.
Use existing Todo alias colors, field styles, checkboxes and completion preferences.
Labels belong to individual goals. Update shared Bash and native PowerShell grammar,
generated adapters, all six completion providers and canonical docs plus the Wiki.
The existing launchers and installation paths cover the new route. No new package,
Windows destination, bootstrap action or introductory README change is required.

**Verification.** Owned Termux fixtures covered legacy scopes, removed-name
collisions, title edits from either side, stale corrections, exact exports,
interruption rollback and byte-exact undo. The 43 core, 6 generation, 7 label,
27 reconciliation, 11 sync, 13 planning, 12 discovery, 15 service and 8 progress
tests passed. The 12 popup, 6 tree and 7 shell tests passed, including separate
40/80/120-column popup and styled fzf-tab checks. Bash, Zsh, Fish, PowerShell,
Nushell and Xonsh ran locally. Static checks covered 117 Todo completion contexts,
generated adapters, installation and skill lifecycle, relative links and the
local Wiki. Native Windows PowerShell 5.1/7, Linux and WSL acceptance is pending.

## Footer progress and popup rows (2026-12-23)

**Implemented.** Todo `c24a7717144649f99440845888ec61e8` covers the private
progress snapshot, [tmux rendering](tmux-status-and-sessions.md), Todo FZF
presentation and verification. Count completed nonremoved descendants and
current Codex steps independently. Keep one fraction for equal counts and
show labeled Todo and Steps when they differ. Only a verified active or
completed goal supplies the single-unit fallback.

**Menu update.** Both Todo goal pickers put the checkbox first. The later
label update above replaces the trailing nine-character ID when a label or
alias is available. Reserve the status and selector before clipping the title.
Retain alias search, full previews and ancestor context. **Config update.**
Add incomplete and complete glyphs with independent CLI styles. Reuse the
existing footer field, icon, colors and layout. Ownership stays with
dots-todo-maintenance. Existing routes, help, completion grammar, introductory
README, bootstrap and Windows destinations need no changes for these display
updates. The existing Bash and native PowerShell routes share the Python
views. All six completion providers retain their command vocabulary and
aliases. The shared default icon catalog supplies Config discovery.

**Verification.** Private Termux clients covered the footer at 40, 53, 80 and
120 columns and both FZF layouts at 40, 80 and 120. Tests covered disabled
styles, Config inheritance, exact CLI data and Bash, Zsh, Fish and local
PowerShell completion. A private Codex server confirmed the previous plan's
checklist retired during implementation. A private runit worker observed
child completion and unlinking between polls. In 100 samples per case, median
snapshot reads took 3.6 ms for one thread and 3.2 ms for 16 threads. Checking
16 unchanged paths took 0.2 ms per tick. These local timings exclude the
client inventory. Plan mode redraws reuse the snapshot.

The local Wiki rebuilt and passed verification. Native Linux, WSL, Windows
PowerShell 5.1/7, Android font rendering and Android background continuity
remain platform checks. Existing clients load the renderer on reattachment.
The worker needs a refresh after a source update. No Codex restart or personal
hook trust change is required.

## Codex synchronization (2026-12-23)

**Implemented, live setup separate.** Tracked under Todo `c81812cf64094d30b6c5f53dfc5861cb`.
Keep the portable goal contract. Privately index all available active and archived
threads, proposals, native objectives, checklist snapshots and agent relationships.
Reconcile approved links using a common baseline and reviewed conflicts. Preserve
existing links, completion, partial saves and uncertain submissions. Save paused,
activate only on an authorized implementation or Run, and trust matching native
completion once nonremoved children finish. Keep Plan Mode read-only.

Delivery belongs to dots-todo-maintenance. Menu decision **update** the Todo menu with a task
browser, revisions, checklists, linking, execution and recovery. Configuration decision **add** inherited
Config controls for polling, history and browser visibility. Reuse Todo styles.
Provide separate optional supervised setup with retained recovery and hook trust
review. Keep bootstrap and the root README unchanged because the integration
is optional and the initial commands and prerequisites remain unchanged.

Check both entry points, Bash/Zsh/Fish/PowerShell/Nushell/Xonsh completion,
typed configuration, 40/80/120-column private popups, exact data output, offline
reads, lifecycle conflicts, replay, interruption and isolated native Codex.
Verify canonical docs and Wiki. Native Linux, WSL, Windows PowerShell 5.1/7,
Windows Task Scheduler and Android service continuity need native acceptance.
Keep live activation, importing personal history and hook trust separate.

Termux verification passed for the core, planning, tree, private tmux popup,
shell, discovery, reconciliation, CLI/worker and service suites. The isolated
native Codex PTY with a localhost model verified Plan Mode, the normal
implementation transition, private proposals, turn matching, a paused native
save and objective edit, two-way title changes and native completion. The private
runsvdir test exercised actual supervision and a generated hook against a fake
backend. Neither test established live client trust or autonomous model behavior.
The shell suite exercised Bash, Zsh, Fish and pwsh on Termux plus Nushell/Xonsh
provider records. All 113 focused completion contexts, Config preference checks,
skill validation and the command/skill installation lifecycle passed. No changes
to Windows application destinations or boot prerequisites. See [operating
instructions](../docs/todo.md#codex-synchronization) and [test commands](../docs/testing.md#todo-goals).

## Approved follow-up: compact windows and plan implementation (2026-10-30)

**Implemented and activated locally.** Popup-launched Codex windows use the configured Todo icon, keeping descriptive Codex thread names and existing status/attention formatting. Update safely identified existing Todo window labels after rechecking their goal/thread/process identities and retaining previous labels; no client or service restart.

The shared brief and Todo skills distinguish interview, save-only and implementation phases. Interviews remain read-only in actual Plan Mode and finish with a decision-complete proposed plan. After the normal transition to execution, **Implement the plan** saves/reconciles the agreed tree and continues directly into implementation. **Save these goals** stays save-only. Start the selected parent and each subgoal as work begins, append progress/verification, and complete verified children before parents. Preserve full notes, criteria, UUID relationships, completed context, partial-save recovery and busy attach-only behavior.

Menu assessment: **update** the existing Plan in Codex window label and shared brief content; no new routes, flags, actions or key bindings. Bash and native PowerShell share the workflow; tmux naming applies only where tmux is available. Windows application destinations are unchanged. Installed skill source links expose the updated instructions; busy conversations receive no injected prompts.

Acceptance: focused planning/brief and private popup checks at 40/80/120 columns, configured/literal icons and unchanged thread names, full print/copy notes, skill validation and save/implement scenario review. Extend the owned Codex server/model/PTY fixture to exercise the normal plan implementation action and verify actual execution mode. Fixture transport evidence does not prove autonomous model behavior. Update canonical docs, rebuild/check the local wiki, and report native Windows/Linux/WSL evidence separately.

Validation: all 12 focused planning tests passed, along with the popup copy/print and containing-menu cases and the expanded native window handoff at 40/80/120 columns. Window checks cover default/custom/literal icons, automatic renaming disabled, full Codex thread names, one retained association and no duplicate busy submission. The owned native Codex fixture answered the early question, displayed the proposed plan, accepted the normal implementation action, observed the resulting “Implement the plan.” input and verified actual default execution mode. The fake model did not implement tasks; save-only, implementation, completed-context and partial-save behavior received instruction/scenario review. Skill validation, Python syntax, generated adapters, relative links and whitespace checks passed.

The broader Todo suite passed 39 of 41 cases. Two unrelated input/style checks remain failing in the existing checkout: `test_editable_input_controls_are_inert_and_unchanged_text_is_preserved` patches `todo_input.terminal`, which moved behind the shared compatibility adapter; `test_color_fallbacks_and_plain_controls` expects a magenta alias fallback absent from the current shared styling. Neither failing path was changed in this follow-up. The additional `TmuxStatus.test_native_singletons_and_alerts` check also failed: existing workspace hooks returned errors in the fixture and opened a COPY output view, preventing its expected row match. Tmux renderer/hooks were not edited here; full alert-rendering regression acceptance remains pending alongside native Windows/Linux/WSL acceptance.

Live windows `@16` and `@19` were rechecked against exact goal names, saved thread IDs and matching process identities, then renamed to the Todo icon without restarting clients/services or injecting prompts. Original labels and identities are retained at `<Dots state root>/todo/window-label-recovery-ylsj90sg.json`. The general/planning skills remain active through their existing user-wide source links. The local wiki was rebuilt through transaction `a0b3cff973254d55b4a65fd2c2e43d95`; the final wiki check is healthy.

## Approved follow-up: planning and maintenance skills (2026-10-29)

**Implemented and activated locally.** `dots-todo-planning` covers selected-goal interviews and explicit saves of linked goal trees; `dots-todo-maintenance` covers implementation work. `dots-todo` remains the general entry point with concise routing. Normal automatic discovery remains enabled. Planning keeps full notes/subtrees, actual Plan Mode, the explicit execution-mode save step, stable parent UUIDs and guarded CLI writes.

Keep sources in `.codex/skills`, add repository discovery links, and register the two managed resources/source roots for Termux, Linux, WSL and Windows. Preview and apply only their user-wide links using the existing transaction workflow; retain recovery and verify repeat-preview idempotence. Put detailed maintenance procedures in the Todo guide. Add an optional planning-skill reference to the shared brief while retaining its self-contained instructions and full goal data.

Menu assessment: **update** existing brief content used by print, copy and Plan in Codex; no new menu actions, routes or flags. Validate skill structure/references, representative planning/maintenance scenarios, scoped installation/recovery and goal preservation, shared brief bytes and linked-goal fixtures. Synchronize canonical docs and wiki. Real native Windows/Linux/WSL execution remains a separate acceptance check.

Validation: all three skill validators passed, along with the expanded install/uninstall fixture, all 12 planning cases and both focused native popup brief-export cases. Fixtures verify all four profile definitions, retained restoration of an existing planning skill, repeat-install idempotence and preservation of project/global goals. Brief checks cover the optional skill reference, self-contained fallback and full parent/child/completed notes; print/copy checks cover 40/80/120 columns and containing-menu exit. Scenario review covered planning versus saving an agreed tree, partial saves/reuse, ordinary goal updates and maintenance invoked outside Dots. Native Windows/Linux/WSL execution remains pending.

The two user-wide links were previewed and applied through retained transaction `8db8e6d9a28b4ade9731197274290d6a`. A subsequent batch preview reports both links unchanged, and repository/user-wide links resolve to their source skills. Activation changed only the two new skill links; tests used isolated roots. No live goals, Codex settings, services, commits or publication were changed.

Canonical documentation and the local wiki are synchronized; the wiki check is healthy. Skill structure, Python syntax, relative Markdown links and whitespace checks passed.

## Approved follow-up: adaptive preview while searching (2026-10-29)

**Implemented and locally validated.** The nearly full-screen browser gives the preview all space left after the currently matching goals and UI chrome. It recalculates after completed searches and selector resize without reopening the browser or rereading goals. When all matches cannot fit with a larger preview, it retains the current four-row preview and short-terminal clamp. Zero matches retain the compact layout. Alt-P controls visibility independently of search; showing the preview restores its current adaptive size.

Menu assessment: **update** Todo through the existing shared selector and trusted FZF bindings. A lightweight shared Python helper handles numeric geometry for POSIX and native PowerShell adapters. Unsupported FZF capabilities retain the static layout. Other selector callers keep their default keys; data exports and command metadata are unaffected. Windows application destinations are unchanged.

Acceptance: private 40×14, 80×24 and 120×30 terminal checks for sparse/overflowing/empty matches, live query growth and clearing, notices, selection, scrolling, visibility and cancellation. At 80×24 without a notice, one match gets 12 preview rows, five get eight, and nine or more retain four. Verify literal/invalid helper input, fallback and rapid typing, run affected selector regressions, update canonical docs and rebuild/check the local wiki. Native Windows/Linux/WSL execution remains separately pending where unavailable.

Validation: all nine Todo layout/popup checks passed across focused runs, along with all 24 shared-menu and 21 launcher regressions. Native private FZF sessions verified live counts and actual preview content rows at all three sizes, empty and rapidly changed queries, hidden-preview persistence/restoration, scrolling, selection and exact client ownership. Existing copy/print bytes, query restoration, window handoff, editing and cancellation passed. Numeric fixtures cover short screens/notices, native terminal geometry, invalid inputs and capability fallback; adapter fixtures cover POSIX and PowerShell bindings. A 20-process Termux measurement of the lightweight sizing helper recorded 49.8 ms median and 61.3 ms p95; no cache or per-search goal reads were introduced. Native Windows PowerShell and Linux/WSL execution remain pending.

Canonical documentation, the shared-menu reference and local wiki are synchronized. The final wiki build reported unchanged and its check was healthy; Python syntax, relative links and whitespace checks passed. No live goal store, personal configuration, commit or publication was changed by this work.

## Approved follow-up: larger browser and compact preview (2026-10-29)

**Implemented and locally validated.** The tmux goal browser uses the available terminal width and height minus two, retaining a one-cell outer margin regardless of goal count. The bottom preview is limited to four rows, retaining the existing short-terminal clamp and notice allowance. Alt-J/K scrolling and Alt-P toggling remain available.

Menu assessment: **update** the existing Todo browser shared by standalone `todo`, `dots todo` and the Dots launcher. Use the same height policy outside tmux and through the native PowerShell controller. This is a browser layout change; command routes, completion, data contracts and Windows application destinations are unaffected.

Acceptance: adapt the existing private tmux/FZF checks for empty, single and populated lists at 40×14, 80×24 and 120×30, including notices, selection, scrolling, query retention and cancellation. Expected popup sizes are 38×12, 78×22 and 118×28. Follow the [presentation gate](../docs/presentation.md#acceptance-gate), refresh canonical docs and the local wiki, and report native Windows/Linux/WSL visual acceptance separately.

Validation: all six existing Todo popup tests passed. Private clients verified the exact requested dimensions with one and eight goals; previews used four rows normally, two at 40×14 and one when a notice occupied another row. Scrolling exposed full notes, toggling retained selection, and empty searches worked at all three sizes. Copy/print bytes, query retention, containing-menu exit, Codex window handoff, editing and cancellation also passed. Python syntax, relative links and whitespace checks passed. Native Windows PowerShell and Linux/WSL terminal acceptance remain pending.

The local wiki was rebuilt through retained transaction `761cbbe71cd24188a3467274d5d3d63c` and checked healthy. No live goals or personal settings were changed, and no commits or publication were performed.

## Approved follow-up: Codex planning (2026-10-29)

**Implemented and locally validated.** `todo plan ID [--new] [--dry-run]` preserves standalone scope discovery and fixed Dots scope. Direct launches use the current terminal; popup launches use a new window on the exact invoking tmux server/client. Resume the goal's own locally linked thread, synchronize `[project] alias — title`, and submit the full subtree in actual Plan Mode. Active turns attach without duplicate submission. Termux uses the existing runit server; native Codex uses its local daemon/proxy. Model, reasoning, permissions and personal configuration remain inherited.

Menu assessment: **update** Todo with Plan in Codex and Alt-C/Alt-O/Alt-Y in both the goal list and brief reader. Print exits the containing launcher; copy retains browsing state. Use shared fitted-reader/selector and private handoff APIs, stable goal UUIDs and literal arguments. Clipboard adapters use native Termux, Wayland/X11 and Windows facilities.

Every brief becomes an exported `/plan` prompt. Interview in batches of one to three until decisions are settled; propose work packages and acceptance criteria, reusing existing children. After the user leaves Plan Mode and says “Save these goals”, use scoped Todo CLI mutations to save parents before children, verify all links, report IDs and stop before implementation. Planning itself does not change goal status. Goal schema 2 is unchanged; locked local thread associations live under the native Dots state root.

Acceptance: isolated protocol fixtures for naming, Plan Mode, resumed/busy threads, early questions, interrupted submission, concurrent launches and unavailable capabilities; complete subtree/brief bytes; linked goal writes through existing transactions; private tmux/FZF tests at 40/80/120 columns for both entry routes, shortcuts, clipboard errors, stale selections and exact client ownership. Maintain Bash/native PowerShell command metadata and completion. Windows application destinations remain unchanged. Real native Linux/WSL/Windows terminal and clipboard evidence is separate from Termux/fixture results. Synchronize canonical docs, skill and wiki; preserve unrelated work and do not commit or publish.

Validation: all 12 planning cases and all 41 existing Todo cases passed. All six private tmux/FZF cases passed, covering 40/80/120-column and short popups, complete brief copying/printing with query retention, containing-menu exit, and a new window attached to an isolated authenticated Codex fixture. Shared launcher (21), pager (15) and menu (24) regressions passed. The final handoff rerun passed after environment and exit-status handling changes. Bash/Zsh/Fish completion and native-controller routing passed; the native PowerShell engine case is skipped locally.

The opt-in native Codex test passed on Termux using an owned app-server, home, configuration, PTY and local model fixture. It verified actual Plan Mode, configured reasoning effort, the thread name and delivery/answering of a question emitted before the TUI attached. No live user conversation, account, server or clipboard was used. Native Linux/WSL/Windows daemon, terminal and clipboard acceptance and real Android clipboard delivery remain pending. Generated adapters, command metadata, source links and whitespace checks passed; local wiki generation is recorded below.

The local wiki was rebuilt through retained transaction `154a78a787a74f38a003c0d674bc0f1d`. No goal records, live Codex conversations or personal settings were changed by development checks. Unrelated working-tree changes remain intact; nothing was committed or published.

## Approved follow-up: two-space Todo layout (2026-10-29)

**Implemented and locally validated.** Todo human views use a two-space base indent with flush-left headings. Printed lists put the alias (or short UUID) above the title at the same indent, wrap within that block, use single-space Project/Goals label gaps and retain one blank line between goals. Implicit/`--print` listings and the missing-FZF fallback share this layout. Other details retain aligned values; colors, status/priority/due information and full identifiers remain available.

Add opt-in indentation/resource-label-width controls to shared presentation while preserving defaults for other commands. Opt Todo help, detail/result rows and previews into two spaces and recalculate full-UUID placement. Menu assessment: **update** previews/fallback output; keep compact selection rows and existing controls. JSON, Markdown, briefs, paths, completion and goal storage are unchanged. No new route/flag or Windows destination changes.

Acceptance: empty/single/multiple lists, short/long aliases and UUID fallbacks, Unicode/wrapped titles and paths at 40/80/120 columns; exact colored/plain spans, help/results/notes/acceptance/previews, default shared-renderer compatibility and data bytes. Run isolated Todo/presentation/popup checks and actual Bash/native-controller terminal views, then synchronize canonical docs and the local wiki. Native PowerShell and Linux/WSL visual acceptance remain pending where unavailable.

Validation: all 41 Todo cases and all 17 shared resource/presentation checks passed. The final focused rerun also covers native static root/leaf help, which now opts into the same two-space indent; Bash static help already uses a two-space base. All three private tmux/FZF/Gum tests passed. Actual PTYs verified lists, show and root/leaf help through standalone `todo`, Bash `dots todo` and the native controller at 40/80/120 columns, including exact theme spans, folder icons, wrapping and goal separation. Missing-FZF output matched normal lists at every width, and read-only fixture files remained unchanged. Full UUIDs fit inline from 45 columns and stack below their label at narrower widths. JSON/Markdown/brief/path byte comparisons and unchanged shared-renderer defaults passed. Native PowerShell engines are unavailable locally; Windows execution and Linux/WSL visual acceptance remain pending.

Generated-adapter, relative-link (1,010 links) and whitespace checks passed. The local wiki was rebuilt through retained transaction `42382537afae4764b7dbc3bf7c472d0a` and checked healthy. No goal stores were modified by this presentation change.

## Approved follow-up: required project-name tags (2026-10-29)

**Implemented and locally validated.** Every project goal keeps the resolved project folder name as a tag, preserving case, spaces and Unicode; a filesystem-root project uses its anchor. Append the tag when absent, retaining custom order and exact-match deduplication. Tag replacement/clearing retains it. Global tags remain user-controlled; folder renames require the new name without deleting prior tags.

Every successful goal-changing command backfills missing tags throughout its selected project, including completed/removed goals and subgoals, in the same guarded transaction. Report repaired records in preview/result output and update timestamps only for effective changes. Reads never backfill; unchanged updates remain no-ops after repair. Existing limits remain enforced with affected IDs reported before writes. Preview/apply the current Dots backfill through the guarded CLI and retain its recovery transaction; do not scan other projects.

Menu assessment: **update** the existing popup help; creation and tag editing use the shared mutation path. Schema 2, command routes and Windows destinations remain unchanged. Refresh help/static adapters, Todo documentation, data/safety contracts, the Todo skill and local wiki.

Acceptance: isolated project/global/configured/Git/worktree/root-name cases, exact deduplication and replacement/clear behavior, renamed projects, old schema/store backfills, read-only/dry-run byte preservation, invalid/overflow preflight, stale writes, rollback/undo and repeated no-op updates; filtering, completion, popup creation/tag editing and Bash/native-controller parity. Native Windows PowerShell 5.1/7 and Linux/WSL visual acceptance remain separately pending where unavailable.

Validation: all 39 Todo tests passed in the final full run. All three private tmux/FZF/Gum tests passed, including creation, tag replacement with the required project tag retained, and previews at 40/80/120 columns. Real Bash/Zsh/Fish goal/project-tag insertion and Zsh/FZF-tab selection passed; the native PowerShell case was skipped because no engine is installed. Both command catalogs validate 202 routes, and generated-adapter, wrapper ShellCheck, skill, relative-link and whitespace checks passed. The CLI controller accepts an internal expected-digest argument for guarded reviewed updates; a focused test verifies preview/apply and rejection of stale reuse without a public flag.

The current Dots file was previewed and backfilled through that guarded CLI path: all three goals gained `dots`, custom tags and every non-tag/non-update field were preserved, and a repeat preview was unchanged. Retained recovery transaction: `bbfe2e4222ed4b15bf4153ef81b24233`. No other project stores were scanned or changed. The local wiki was rebuilt through transaction `079b322d811a486a9d06f11b1afc4854` and checked healthy.

## Approved follow-up: title, alias and high-priority colors (2026-10-29)

**Implemented and locally validated.** Goal titles use bold theme `bright_magenta`, alias values use bold theme `accent`, and high priority uses bold theme `warning`. The shared emphasis/accent styles and bold warning fallback supply these colors. An optional label-color argument in the shared detail renderer retains its default treatment for existing callers. Alias styling covers short/long list identifiers, Alias values and available parent aliases; UUID identifiers retain their existing styling. Notes, acceptance text, open/normal/low styles and list spacing are unchanged.

Menu assessment: **update** the existing popup through its shared rows/previews; retain actions and layout. Bash and native PowerShell share the controller. No routes, flags, completion metadata or Windows destinations change.

Acceptance: exact independent title/alias/warning spans with light/dark/missing palettes; wrapped titles, short/long aliases, UUID fallbacks and parent aliases at 40/80/120 columns; plain/NO_COLOR output and unchanged exports; default shared-renderer regression checks and private popup/terminal checks. Update canonical docs and regenerate/check the local wiki. Native PowerShell 5.1/7 and Linux/WSL visual acceptance remain pending when unavailable.

Validation: the full Todo suite passed all 32 cases and shared resource/presentation checks passed all 16. Private tmux/FZF previews and exact-client selection passed with an aliased high-priority goal at 40/80/120 columns. Actual PTYs verified exact title/alias/warning/open spans and existing list spacing through standalone `todo`, Bash `dots todo` and the native controller at all three widths. The fixture files remained unchanged. Generated-adapter, relative-link and whitespace checks passed. Native PowerShell engines are unavailable locally; Windows execution and Linux/WSL visual acceptance remain pending. The local wiki was rebuilt through transaction `cc16f959485f449f92d55682e07b8f30` and checked healthy.

## Approved follow-up: open color and list spacing (2026-10-29)

**Implemented and locally validated.** Open status uses bold theme `bright_green` with a bold ANSI bright-green fallback across human CLI output and popup rows/previews. Human lists separate complete goal blocks with one blank line, including implicit/`--print` lists and the missing-FZF fallback. Wrapped lines stay together; empty/single lists gain no blank lines. Detailed views, mutation layouts and data exports retain their existing structure.

Menu assessment: **update** the existing popup's shared open-status style; retain compact rows and existing actions. No new routes, options or completion metadata. Both Bash and native PowerShell use the shared renderer; Windows destinations and storage are unaffected.

Acceptance: isolated light/dark/missing-palette checks, exact bold spans and plain/`NO_COLOR` output; empty/single/multiple lists and wrapped Unicode titles at 40/80/120 columns; direct/standalone/native-controller parity; JSON/Markdown byte preservation; actual private terminal/popup review. Run focused Todo and shell checks, synchronize canonical docs and rebuild/check the local wiki. Native Linux/WSL visuals and Windows PowerShell 5.1/7 remain separate acceptance checks when unavailable.

Validation: all 31 Todo cases passed across the full suite and corrected spacing-fixture rerun. Actual PTYs confirmed exact bold bright-green output and goal spacing at 40/80/120 columns; the missing-FZF listing matched ordinary list output and fixture data stayed unchanged. The private tmux/FZF preview and exact-client case passed at all three widths. Bash/Zsh/Fish insertion and Zsh/FZF-tab selection passed; the native PowerShell case was skipped because no engine is installed. Generated-adapter, relative-link and whitespace checks passed. The live goal document's hash remained unchanged. The local wiki was rebuilt through transaction `2d332ba58153466f91a1d440172b68f7` and checked healthy; native Linux/WSL visuals and Windows PowerShell 5.1/7 remain pending.

## Approved follow-up: aliases, notes and readable output (2026-10-29)

**Implemented and locally validated.** Python 3.14 help now renders plain usage definitions through Dots. Explicit scoped aliases and `note SELECTOR [TEXT]` are available, and `show` expands into title/fields/notes/UUID blocks. Titles use bold theme bright_magenta, aliases use bold accent, open uses bold bright_green, and priorities use bold warning / regular orange / bold muted. Shared presentation and the existing transaction engine are retained. Schema 2 adds nullable aliases; schema 1 reads normalize in memory, and only an effective mutation upgrades storage. Existing goal files and aliases are not modified automatically.

Menu assessment: **update** the existing Todo popup with Add note and alias editing, shared field styles and expanded previews. Keep stable UUID selection, inert previews and separate terminal input. Maintain Bash/native PowerShell routes and all four completion adapters through shared definitions. Native PowerShell runtime and Linux/WSL visual acceptance remain pending where unavailable.

Acceptance: owned Python 3.14 PTY help reproduction; aliases, collision/removal reservations, UUID selectors, schema migration/undo and scoped completion; multiline append, cancellation, byte preservation, limits and stale writes; exact light/dark styles and 40/80/120-column CLI/popup output. Run focused suites sequentially, update canonical docs and the Todo skill, then rebuild/check the local wiki. No commits or publication.

Validation: all 29 Todo cases passed; all three private tmux/FZF cases passed across the full run and the corrected Gum-2 input-key rerun, including creation, alias editing, multiline paste/append and completion. Real Bash/Zsh/Fish alias and UUID insertion, note execution, and Zsh/FZF-tab selection passed; PowerShell runtime was explicitly skipped. Shared menus (24), Bash commands (24), and native-controller regressions passed. Both command catalogs validate 202 routes; generated-adapter checking, wrapper ShellCheck, Python syntax, skill validation, relative links and whitespace checks passed. A plain detail view was reviewed, and the existing live goal document's hash remained unchanged. The local wiki was rebuilt through transaction `d2cb9b07bcbd4082bfe5852858933ed4` and checked healthy. Native Linux/WSL visual acceptance and Windows PowerShell 5.1/7 execution remain separate pending checks.

The store's `data` operation remains catalog-schema-specific. Goal writes use its existing UTF-8 `text` operation for schema-2 JSON, preserving the same digest guards, retained bytes, rollback and undo without broadening catalog validation. No new transaction implementation or unjournaled migration is introduced.

## Initial implementation (2026-10-28)

**Status: Implemented and locally validated.** Project-local goal tracking and global fallback share a CLI, popup and agent brief. Native Linux, WSL and Windows terminal acceptance remains separately pending; unrelated broad-suite failures are recorded below.

`dots todo` always addresses the active Dots checkout. Standalone `todo` selects the deepest configured project or Git worktree, otherwise global state; explicit standalone `--project`/`--global` override discovery. Project data lives in `.dots/todo.json`, global data under the native Dots state root. Read-only paths never initialize storage. Goal updates use the existing guarded file transaction engine with retained recovery copies; removal is reversible.

Menu assessment: **add** the goal browser and a Dots launcher entry because repeated selection, progress updates and brief preparation benefit from a popup. Reuse shared selector, exact-client context, reader, semantic styling and native handoff. No new tmux binding.

| Goal | Status | Acceptance |
| --- | --- | --- |
| Storage and scope | Implemented | Isolated project/global, nested/worktree/configured scope, lifecycle, conflict and recovery tests |
| CLI and completion | Implemented | Bash/native literal dispatch; real Bash/Zsh/Fish Tab and Zsh/FZF-tab insertion; native PowerShell execution pending |
| Popup | Implemented | Stable goal identities, inert previews, actions, empty states and separate input/reader handoff |
| Agent brief and skill | Implemented | Read-only brief; managed user-wide skill linked through the transaction engine |
| Documentation and validation | Complete locally | Canonical docs, link checks and local wiki updated; native acceptance limits recorded |

Follow the [presentation gate](../docs/presentation.md#acceptance-gate): 40/80/120 columns, short panes, light/dark palettes, plain colors/icons and exact data bytes. Tests own all home/config/state/project paths and tmux servers. Bash on Termux/Linux/WSL and native PowerShell share the controller; Windows uses its native state/config destinations, with no WSL translation. Native Linux, WSL and Windows PowerShell 5.1/7 terminal acceptance must be reported separately from local fixtures.

The add/list/show/edit/start/done/reopen/remove/restore/next/brief/browse/path routes, filtering, nested goals, JSON/Markdown output and dry runs are implemented. Static adapters are generated from the shared command definitions and checked for drift. Completion reads only the selected scope on demand; shell startup and direct dispatch add no project/catalog scans. The standalone launcher is included in receipt-backed checkout installation, alongside the managed skill; uninstall preserves goal documents.

The user-wide skill link was applied through `dots files link dots:todo-skill` after a dry run, transaction `98d2e64e38ee4fadbb6b53233de6b77b`. The standalone command already resolves through this checkout's `bin`; no real goal document was initialized during development.

## Validation evidence (Termux, 2026-10-28)

- All 22 Todo behavior cases passed in the final full run. These cover guarded transactions/rollback, project boundaries, hierarchy, data output, safe input, presentation controls, shared help, dispatch and completion.
- All three private tmux/FZF cases passed, including actual 40/80/120-column previews, exact-client selection, empty search events, Gum creation, action-menu completion and cancellation. The interaction test waits for the next popup's actual screen before sending input.
- Bash/Zsh/Fish Tab insertion and Zsh/FZF-tab selection passed. The PowerShell test was skipped because no native engine is installed; it can be required using `DOTS_TEST_POWERSHELL`.
- Bash command (24), native controller (14, one native-engine skip), shared menu (24), launcher (21, including three corrected fixture reruns), and file-platform (5) checks passed. Todo command/skill backup, idempotence, uninstall and goal-data preservation passed, as did the complete-checkout bundled lifecycle with the skill source included.
- The broader installation suite passed 26 of 27 cases. The strict whole-theme repeat-install case still republishes the theme, matching the already documented [baseline failure](bundled-applications.md#verification-evidence-2026-10-28). The Todo-specific installation case passes; the strict theme assertion remains intact.
- Installation adapters passed all five locally runnable cases; five PowerShell/native-Windows capability cases were explicitly skipped.
- The workspace closure/notification regressions passed after retaining the resolver's standalone default. The client-creation case passed on its isolated rerun. The sustained status-rendering case still fails and also fails with the original `HEAD` resolver substituted in both parent and fixture; it is a separate existing-workspace limitation.
- Wiki generation (18) and wiki Git (10) tests passed. Canonical link checking, generated adapter checking, Python/Bash/Zsh/Fish syntax and new-wrapper ShellCheck passed. ShellCheck for the large existing completion script exceeded its 30-second bound; real completion tests and Bash syntax passed.
- Local wiki pages were rebuilt through retained transactions, with initial generation `a826ddb199944cc6868480f3a63b6974` and final metadata/document refresh `d74d6ca800de4408944e1d5bd381034f`; the final wiki check passed. No wiki publication was performed.

Remaining native acceptance: Linux and WSL terminal behavior; Windows PowerShell 5.1/7 launch, completion, FZF/Gum input, cancellation, platform paths and managed skill-link privileges. Local adapter fixtures do not establish those results.

Automatic agent launches, recurring reminders, dependency graphs and cross-project aggregation are outside this release. Unrelated working-tree changes are preserved. No commits or publication are authorized.
