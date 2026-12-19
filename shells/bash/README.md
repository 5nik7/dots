# Bash configuration

Bash uses the [shared interactive configuration](../../docs/shared-shells.md): shared functions/aliases, portable public settings, Readline vi mode, native completion, Starship with a fallback prompt, FZF bindings and automatic palette/Gum refresh.

The linked [Bash rc](.bashrc) resolves file and parent-directory symlinks before loading the backend from the checkout. Checkout-derived paths replace inherited Dots path values. Keep the complete checkout layout when relocating it. Put profile overrides in `profiles/<id>/shells/bash/local.bash`. A private `~/.bash_aliases` runs after shared aliases and profile defaults. When [Dots shortcuts](../../docs/shared-shells.md#dots-shortcuts) are enabled, `rl` reloads Bash even when `$SHELL` names Zsh. Bash skips Zsh-specific private modules.

[Interactive settings](interactive.bash) own Readline, history and the fallback prompt. [FZF bindings](../shared/fzf-bindings.sh) load after local preferences. Optional integrations activate once after successful generation and can retry on reload. Start a fresh shell after changing activation code for an already active tool. Zsh syntax highlighting, autosuggestions and FZF-tab remain Zsh-only; Bash uses installed native completion and FZF bindings without a new editor plugin.

See [initialization](../../docs/shell-init.md), [shared commands](../../docs/shared-shells.md#commands-and-compatibility), and [isolated verification](../../docs/testing.md#shell-initialization). No live startup or real user state is used by the tests.

[Bash completion setup](../../lib/dots/shell/completion.bash) preserves custom `BASH_COMPLETION_USER_DIR` bases, adds the existing XDG user base if absent, and places optional Termux Androidots after them. bash-completion loads files lazily from each base's `completions` subdirectory. See [user-local completion paths](../../docs/shell-init.md#user-local-completion-directories).
