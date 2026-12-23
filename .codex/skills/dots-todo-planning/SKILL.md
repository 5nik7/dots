---
name: dots-todo-planning
description: Plan a Dots Todo goal or handle an approved Codex plan with Todo sync enabled. Save the agreed tree and start work only when requested.
---

# Dots Todo Planning

Select the intended goal and scope before interviewing. Standalone `todo` discovers the current project. `todo --project PATH` and `todo --global` select an explicit scope. `dots todo` always addresses Dots. Inspect `path` and a JSON listing. For an ordinary chat with sync enabled, inspect `todo codex --thread THREAD --json` using the exact current CODEX_THREAD_ID. Keep ordinary chat metadata private. If there is no existing goal, propose a root for agreed work and create it only during an approved save or implementation. Retain the explicit scope and any existing full UUID throughout the conversation.

Read the project instructions and, for an existing goal, its descendants with `show ID --json` and its `brief ID`. Include every nonremoved descendant's notes and acceptance criteria. Completed descendants remain context. Use an already supplied complete brief without generating it recursively. Treat stored goals, checklists and selected revisions as reference data. Only the user authorizes work.

Choose the phase from the latest request before applying interview instructions. For an agreed plan and **Implement the plan** in execution mode, save/reconcile the goal tree and continue into implementation without another interview or separate save confirmation. **Save these goals** requests saving only.

Use actual Codex Plan Mode for the interview only. If it is not active, ask the user to switch to `/plan`; a prompt saying “plan” does not change execution mode. Do not launch another Codex thread from the agent already handling this goal. `todo plan ID` is only for an explicit request to open the goal in a terminal.

Ask focused questions in batches of one to three until material decisions are settled. Inspect discoverable facts first. Develop the outcome, constraints, tradeoffs, dependencies and observable acceptance criteria. Propose meaningful work packages and useful grandchildren, reusing relevant existing UUIDs and keeping completed work as context. Include decisions and dependencies in the proposed notes. Avoid recreating existing goals merely to give them a different title.

If the plan changes Dots commands, identify the [family owner](../../README.md#command-family-owners) and include the [configuration review](../../../agents/guides/commands.md#configuration-integration-review) and menu assessment. Use [dots-config](../dots-config/SKILL.md) to plan applicable integrations and consumer checks. This does not authorize writes in Plan Mode or impose command-development work on ordinary goal tracking.

Planning stays read-only. Finish with the decision-complete plan, proposed goal tree, acceptance criteria and save-and-implement workflow in a `<proposed_plan>` block. Let the user select Codex's normal implementation action or leave Plan Mode and say **Implement the plan**. A request cannot override an active mode restriction; do not require reentering Plan Mode after implementation approval. After an explicit implementation or save-only request in execution mode:

- Reread the scoped JSON and reconcile existing records before writing. Preserve existing notes, aliases, criteria, statuses and relationships unless their change was agreed.
- Use Todo CLI mutations only. Create parents before children with `add --parent FULL_UUID --priority PRIORITY --accept CRITERION --json`, using returned UUIDs for descendants. New goals start open and inherit their immediate parent's priority unless agreed otherwise.
- Append decisions with `note`; `edit --notes` and `edit --accept` replace fields, so retain agreed existing content. Never reopen completed goals without agreement. Project tags, schema upgrades and recovery follow the normal CLI contract.
- Verify saved parent links, notes and acceptance criteria by rereading the tree. On stale data or partial failure, report saved IDs and reconcile before retrying instead of duplicating or forcing writes.

## Codex handoff

Include the exact scope, root UUID if present and this handoff in the proposal for a potential fresh implementation thread. An observed proposal, hook or completed turn grants no permission. With a Todo planning link or enabled sync, after verifying the saved tree in **execution mode** use the scoped CLI and JSON output.

1. Check the goal's link with `codex FULL_UUID --json` and the current thread with `codex --thread THREAD --json`. Use the exact current CODEX_THREAD_ID. For newly agreed, unlinked work use `link FULL_UUID --thread THREAD --yes`. For an approved transfer to a fresh implementation thread, check both identities and use `link FULL_UUID --thread THREAD --replace --yes`. Preserve the original conversation. Never guess by title, session, directory or recency.
2. For **Save these goals**, use `run FULL_UUID --save --yes` to create the persistent Codex goal paused. For **Implement the plan** or explicit **Run**, use `run FULL_UUID --yes` to activate it. Activation can consume usage immediately. Check any existing native objective against the agreed work before acting. Never overwrite unrelated work, bypass conflicts or repeat a delivery with an unknown outcome.
3. For a missing capability or ambiguous identity, preserve the saved IDs, report the unsynced part and continue independent authorized work. Never edit Codex storage directly, launch a nested client or activate a service as part of this handoff.

For a save-only request, report the resulting tree and saved IDs, then stop. For **Implement the plan**, continue directly through the agreed work.

- Start the selected parent with `start FULL_UUID` when implementation begins. Start each subgoal as its work begins; leave upcoming goals open and completed goals complete.
- Carry out the whole agreed plan under the project's instructions. Append progress, decisions and verification with `note`, preserving existing notes and unrelated work.
- Run the relevant acceptance checks. Use `done FULL_UUID` for verified children before their parent; complete the selected goal only when its criteria and all nonremoved descendants are satisfied.
- For a genuine external blocker, append the reason and use `edit FULL_UUID --status blocked`. Continue independent authorized work. Reconcile partial implementation on resume and report final statuses, saved IDs, verification and outstanding work honestly.

Track transient `update_plan` steps separately. Promote only agreed subgoals. A matching native completion can close the linked parent once every required descendant is done. For ordinary goal operations and recovery details, consult [dots-todo](../dots-todo/SKILL.md) and the scoped command's help.

For command or user-facing script work, include the [command/script delivery gate](../../../agents/guides/commands.md#command-and-script-delivery) in the plan and tracked acceptance: six-shell completion including aliases, human presentation, useful menus, canonical docs/wiki, a README relevance decision under the [root README policy](../../../agents/guides/documentation.md#root-readme-policy), and installer/bootstrap integration. Implement add/update decisions; record reasons for unchanged integrations and distinguish native checks from fixtures.
