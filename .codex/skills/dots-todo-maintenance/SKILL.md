---
name: dots-todo-maintenance
description: Maintain Dots Todo commands, goal storage, popup and Codex handoffs. Use when changing or debugging Todo implementation, not for routine goal updates.
---

# Dots Todo Maintenance

Keep private task history, scoped links, native goal reconciliation and supervised hooks distinct from portable goal documents. Test with owned stores, model fixtures and service stand-ins. Use the [sync workflow](../../../docs/todo.md#codex-synchronization) for the operational boundary.

Resolve the intended Dots checkout before editing. Outside Dots, use this skill's resolved source location or `dots files show dots:todo-maintenance-skill --json` to find its source checkout; do not assume the current project owns Todo's implementation. Follow an explicitly requested checkout, inspect its Git state and read its `AGENTS.md`.

Read the [Todo maintenance guide](../../../agents/guides/todo.md) in that checkout for component ownership and focused checks. When reading an installed link or copy, resolve guide links against the source checkout. Use [Todo documentation](../../../docs/todo.md) for current behavior and the [focused plan](../../../plans/todo.md) for accepted scope and verification limits.

Keep scope discovery, stable UUIDs, guarded goal transactions and literal native arguments intact. Use shared presentation, selector, popup/context and input helpers. Briefs, clipboard exports and Codex submissions must retain full goal/subgoal notes and criteria. Validate actual Plan Mode and busy-thread behavior separately from prompt wording.

Select tests for the changed component using owned homes, goal stores, tmux clients and Codex fixtures. Never use the user's live goals, clipboard, conversations or service as an automated fixture. Preserve Bash/native PowerShell behavior and report unavailable native evidence explicitly.

For new or changed commands, follow [command maintenance](../dots-command-maintenance/SKILL.md) and record configuration and menu assessments. Use [dots-config](../dots-config/SKILL.md) for applicable settings and consumer bindings; goal records remain owned by Todo's store. Update canonical docs and regenerate/check the local wiki when available. Source edits do not authorize unrelated installs, service restarts, commits or publication; carry out activation already authorized for the current task through its existing managed workflow.

Configuration coverage includes foreground/background, nullable icon styles, labels/values, indentation/tab stops, spacing, alignment and native placement where useful. Follow [dots-config](../dots-config/SKILL.md) for typed controls and consumer verification; use [dots-config-audit](../dots-config-audit/SKILL.md) for requested broad discovery. Preserve native ownership and data output, and record a reason for controls deliberately left unchanged.
