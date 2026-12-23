---
name: dots-termux
description: Audit Termux and its API, GUI, Widget, Tasker and Float add-ons, troubleshoot Android integration, and maintain Dots Termux session titles and profile helpers.
---

# Dots Termux

Resolve this `SKILL.md` through any symlink before following relative links. From the physical skill directory, `../../..` is the Dots checkout. Inspect the [Termux guide](../../../docs/termux.md) and [profile instructions](../../../profiles/termux/AGENTS.md) there. When working in a different project, keep its own instructions in effect and use Dots as a reference unless the task calls for changes there.

## Audit an Android integration

Use the [read-only checks](../../../docs/termux.md#read-only-checks) for the requested app. Establish the Android user, APK and CLI or language binding independently. Report what was observed, what could not be queried, and what still needs a device test. Treat the guide's dated inventory as a comparison. Avoid raw environment, package, notification, location and log dumps. Plain `termux-info` can change the clipboard and show a toast.

Trace the failing boundary before proposing a change.

- **API or GUI** — Check the caller, companion APK, relevant permission and foreground state. Use stand-ins for device calls during tests. For Codex message routing and delivery, follow [Codex attention](../dots-codex-attention/SKILL.md).
- **Widget or Tasker** — Resolve launcher paths before suggesting links. Distinguish foreground sessions from background jobs. Check the host's command permission separately from `allow-external-apps`. Preserve the existing trust settings unless explicitly changing them.
- **Float** — Check its separate properties and overlay access. Confirm which app owns the terminal before interpreting session information.

Keep audits passive. Launches, refresh broadcasts, permission changes, device alerts, clipboard writes and shortcut installation are separate actions. A successful CLI exit does not establish what appeared on screen.

## Work on session titles

Follow [Session titles](../../../docs/termux.md#session-titles) for `dots termux title` and `termux-title`. Start with the preview. Distinguish the drawer number, manual name, terminal title and tmux labels. A creation-order number from `termux-sessions` cannot identify a safe write target. Trace the outer terminal and exact client, including Dots-wrapped attachments. Preserve unrelated clients and the inner application title.

For thread names, inspect the configured title layout and a synthetic verified pane. Prefer `thread-title`, then an unambiguous `thread`. Preserve UUID matching for identity. For Neovim, check the TUI PID, start time, foreground group and terminal. Ctrl+G also requires the Codex editor marker and allows a basename only. See [drawer privacy](../../../docs/safety.md#termux-drawer-updates) for the two display switches and transient metadata. Keep process and file lookups off animation frames.

For Dots changes, follow the [command guide](../../../agents/guides/commands.md) and [Config workflow](../dots-config/SKILL.md). Check both entry points, exact JSON, redirected output, control characters, stale or ambiguous targets, and multiple clients with owned PTYs and private tmux servers. Report actual Android drawer rendering separately. Use the [managed files workflow](../../../docs/files.md) for any requested installation.
