# Shared Bash and Zsh configuration

Edit the global startup file in [Bash](../shells/bash/.bashrc) or [Zsh](../shells/zsh/zshrc). Both load everyday [functions](../shells/shared/functions.sh) and [aliases](../shells/shared/aliases.sh) from `shells/shared/`. Use `shellmod aliases` or `shellmod fzf` to reload the corresponding shared settings. Script utilities remain in `bin/lib/common.sh`.

For platform-specific changes, edit `profiles/<id>/shells/bash/local.bash` or `profiles/<id>/shells/zsh/local.zsh`. For example, add `alias gs='git status --short'` to the [Termux Bash file](../profiles/termux/shells/bash/local.bash) and open Bash or run `rl`. The paths in [shell initialization](shell-init.md) also cover the other shells.

## Dots shortcuts

Use `dots config set DOTS_INIT_ALIASES 0` to turn off [Dots shortcuts](../lib/dots/shell/aliases.bash). Add `--profile termux` to limit this change to Termux. In Bash or Zsh you can also set `DOTS_INIT_ALIASES=0` before sourcing the backend. The default is `1`.

This setting controls the `.d` directory shortcuts, platform variants, `whch`, `path`, `pth` and reload helpers including `rl`, `rlp`, `rlc`, `rlcs`, `reload-completion` and `reload-completions`. The `.ln` shortcut requires both `DOTS_INIT_ALIASES` and `DOTS_INIT_COMMANDS`. Full commands such as `dots link` and `dots debug path` stay available. Personal aliases like `ll` and `ff` are independent. Reload preserves personal replacements for Dots shortcuts. With reload helpers disabled, open a new shell or source the global rc directly.

## Commands and compatibility

Zsh's effective behavior is the default for conflicting definitions. Existing Zsh command names and completion mappings are retained. Bash-only helpers are also available in Zsh. Both shells use the existing safe `mkcd` implementation, and directory shortcuts quote paths at invocation time. `.dsb` enters the Bash configuration directory.

| Command | Shared behavior |
| --- | --- |
| `rl` / `rlp` | Reload the running shell's Dots configuration and report success. |
| `rlc command ...` | Reload native completions for the named commands; unavailable Bash providers produce a diagnostic. |
| `rlcs` | Refresh supported generated completions; Zsh also rebuilds its completion dump. |
| `ff` | FZF file picker with the existing terminal-aware preview. |
| `findfiles pattern` | Former Bash `ff` filename search. |
| `eff` | Edit the selected file; cancellation never opens the editor. |
| `l`, `ls`, `ll`, `lt` and variants | Zsh's eza layout when available; plain ls fallbacks otherwise. |
| `cd` | zoxide's `z` after successful activation; native cd otherwise. |
| `y` / `d`, `yap` | Yazi navigation/project helpers; failures preserve the caller's directory and temporary files are cleaned up. |
| `mkcd directory` | Enter an existing directory or create parents and enter it; refuse non-directory targets. |
| `t [session-name]` | Attach/create the explicit session, or infer the current Git worktree root's basename; default to **Work** outside Git. Inside tmux, switch without nesting. |

With no argument, `t` asks Git for the current worktree root, including from nested directories, and uses that root directory's basename as the session name. A linked worktree uses its own directory name, not the main checkout's name. New inferred sessions start at the root; existing sessions retain their state. Dots, colons and control characters in inferred names become hyphens (for example, `Anodize.nvim` becomes `Anodize-nvim`). Repositories with the same resulting name share a session; pass distinct explicit names when needed. Missing Git or a non-repository directory quietly falls back to **Work** in the caller's directory. Detection happens only when invoking plain `t`, never at shell startup.

`t name` bypasses Git detection and creates missing sessions in the caller's directory. It accepts one quoted name, including spaces, Unicode and leading dashes. Empty explicit names, extra arguments, control characters, `:` and `.` are rejected with status 2. Tmux errors are returned instead of attaching to an unrelated session. Shared reload removes the old `t` alias, so `rl` activates the function without restarting the shell.

Git/worktree, package, network and backup helpers remain explicit user commands. Startup never invokes them. Their existing workflows are not replaced by a new management engine.

## Interactive startup

Original Termux app shells automatically enter a per-tab default tmux session after interactive initialization. Its name badge is hidden while the top bar and windows remain visible. Detaching returns to the outer shell, and `rl` does not immediately reattach. `termux-bar` provides manual reattachment; `DOTS_TERMUX_AUTOSTART=0` disables automatic entry. SSH, child shells and scripts skip it. See [requirements and lifecycle](shell-init.md#termux-tmux-startup).

Both shells share XDG defaults, editor selection, application settings, ordered tool paths and FZF layout and colors. The linked rc resolves the checkout, detects the platform and loads a prepared bundle. Warm startup checks the bundle and its inputs without launching Python. A real interactive terminal can offer runtime repair through `install.sh --runtime-only` when Python or Bash is missing or too old. A script, a command string or a redirected session cannot trigger that prompt.

Each profile layer runs its optional legacy `shells/init.<ext>` first. Set a custom prompt there to keep it when Starship is installed. Shared tools and aliases load before the per-shell local files, with parent layers first in each phase. Private `~/.bash_aliases` or `~/.zshrc.local` overrides follow, then FZF and editor bindings. A private link to a selected local file runs once. Optional legacy `shells/local.<ext>` files run last. Bash skips Zsh-only private modules.

Bash uses native Readline vi mode, quiet bells, supported insert/command cursor indicators, a 100,000-entry history limit, duplicate suppression and append/read synchronization at prompts. Bash and Zsh keep separate history files. No Bash editing plugin is installed: Zsh's syntax highlighting, autosuggestions and FZF-tab completion UI remain Zsh-specific.

Installed Bash integrations activate synchronously: zoxide, direnv, Atuin, Television, mise, usage, batpipe/batman and Starship, plus available Cargo, NVM and Bun paths. Automatic rbenv activation was retired in favor of mise; existing rbenv files remain untouched. Activation succeeds once per shell; failed and newly available tools can retry on reload. Bash-generated code is checked for successful generation and valid syntax before evaluation. Unknown activation entries fail closed instead of evaluating another tool's output. Starship uses the same configuration as Zsh; a native prompt remains when it is unavailable. Batpipe's Bash environment is configured directly without its process-tree shell detection.

Bash loads the Dots and Anodize providers and uses bash-completion when available. For uv, uvx, Starship and pip, the first Tab generates the selected tool’s completion. Bash reuses a private uv template for matching native executables. Zsh can reuse native uv and Starship templates. Use `rlc command` to reload one provider or `rlcs` to refresh all. FZF bindings load after history and search tools so FZF retains Ctrl-R on startup and reload. Missing optional tools do not prevent shell startup.

Both shells load the published theme and Gum environment at startup and follow generation changes before the next prompt. Unchanged prompt checks use shell builtins; palette application replaces FZF colors rather than appending them. Bash composes with scalar or array `PROMPT_COMMAND`, and history/theme maintenance returns the incoming command status for downstream hooks. Publication and noninteractive initialization never execute the Gum artifact.

## Reload and verification

Open a fresh shell after this migration to initialize the full integration stack. Subsequent `rl` calls reapply ordinary shared settings, commands, aliases and themes without duplicate paths, hooks or key bindings. Personal overrides belong after the shared setup. Running child processes retain their inherited environment.

See [shell initialization](shell-init.md), [testing](testing.md#shell-initialization) and the [migration evidence](../plans/shared-shells.md). Native acceptance is on Termux; Linux/WSL/MSYS platform fixtures do not establish native desktop or Windows behavior. Use [installation](installation.md) to review dependencies and managed links.

## Termux local completions

Shell-native completion adapters also discover Androidots-local files on interactive Termux startup, preserving existing search paths and avoiding duplicate entries. Zsh registers before compinit; Bash uses bash-completion user bases; Fish uses fish_complete_path. See [the path contract](shell-init.md#termux-local-completion-directories) and [termux-geo installation](https://github.com/5nik7/androidots/blob/66bbe8bfd7a8a5c4fc7e69a837d79cd0cc256a6b/docs/termux-geo.md#shell-completions).

Platform-specific completions and profile settings load only for the active platform. See [profiles](profiles.md).

## Zsh configuration and directory helpers

Use `palette` to preview all 256 terminal foreground colors, or `palette_bg` for background colors in the same numbered column layout.

Use `mkcd <directory>` in either configured Bash or Zsh shell to enter an existing directory or create missing parents and enter the new directory. It requires exactly one nonempty path and refuses existing files or broken symlinks. The shared function sources [scripts/mkcd](../scripts/mkcd) so the directory change affects your current shell.

The existing [Zsh configuration](../shells/zsh/README.md) now uses explicit modules, one completion initialization, immediate tool integrations, and generated-data caches. It preserves the Termux workflow; native WSL/Linux and MSYS2 verification remain pending. See the guide for module registration, reloads, and isolated checks.

Startup automatically repairs completion dumps containing unquoted names such as `_uu-[`, preventing the resulting startup and Tab-completion errors.

[Deja](../shells/zsh/README.md#deja-suggestions) is the default suggestion engine. On Linux/WSL x86-64 and ARM64, the first accepted interactive command can queue a missing upstream executable. Zinit reuses its cached release at subsequent starts. Open a fresh shell to activate it, or use `DOTS_ZSH_SUGGESTIONS=autosuggestions zsh` for optional `zsh-autosuggestions`. An unavailable or unusable Deja executable falls back to autosuggestions; the two engines never load together through this selector. Tab stays with FZF-tab. History import is manual, and Deja keeps its own plaintext local database and background daemon.
