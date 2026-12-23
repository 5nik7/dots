---
name: dots-codex-attention
description: Maintain Dots attention events, tmux indicators and Termux alerts for Codex, Pi and Claude Code. Use for this bridge, not general Codex account or server management.
---

# Dots Codex Attention

Read the [notification guide](../../../agents/guides/codex-notifications.md) and its linked preferences and behavior reference. Use the existing event bridge and session menu; maintain one source of truth for notification policy.

Use [dots-config](../dots-config/SKILL.md) when changing configurable attention colors/icons or other settings, tracing each binding to its actual consumer. Changes to Dots command behavior require configuration and menu assessments through [command maintenance](../dots-command-maintenance/SKILL.md); a visual preference must not silently alter delivery or acknowledgement policy.

Use the [harness guide](../../../agents/guides/codex-notifications.md#harness-activity-and-attention) for ownership, setup, signal privacy, lifecycle and tests. Keep activity and attention on a single verified foreground pane per window. Carry that pane's icon, state, editor mode, explicit wait or question suffix and running agent count together. Keep automatic multi-project session suppression and the hidden singleton's borrowed marker intact.

Check shared Codex count styling on windows, borrowed markers, upper tabs and the footer. Preserve the explicit indicator color and other harness defaults. Follow [dots-termux](../dots-termux/SKILL.md) for drawer labels and editor filenames. Keep those labels out of attention storage and notifications.

Separate the window selected by an interactive tmux client from terminal focus and Android tab visibility. A selected completion flashes green, while a background completion clears on window selection. Keep Android delivery claims independent. Acknowledgement preserves a pending yellow implementation choice and an unanswered red question marker. Preserve linked-pane deduplication, stale identity rejection and singleton Termux tab suppression.

Use foreground-only visible-grid probes for Codex Plan activity and chooser confirmation. Respect the published detection switch. Use Claude Code and Pi lifecycle observations with private identity metadata and fixed notification labels. Keep application prompts, transcript paths, Plan bodies, titles and tool arguments out of Pi and Claude state and notifications. Confirm setup and rollback with `tools/test_harness_notifications.py`. Keep application trust changes separate from setup.

Use the isolated suites in the guide, including multi-server topology, stale identities, full-label styling and narrow panes. For Codex, confirm the final title identity is a full UUID or the supported truncated form and resolves unambiguously to a full event ID, without printing unrelated title text. Private PTYs and Android stand-ins do not prove real device delivery or hook trust.

For authorized activation, retain source/runtime recovery and change only owned settings and workers. Do not restart a shared Codex server or bypass `/hooks`. Follow the existing documentation/wiki workflow. Use the shell integration skill for changes to startup timing.
