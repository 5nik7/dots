# Shell initialization

**Implemented.** `dots init [bash|zsh|fish|powershell|nu|xonsh]` prints native shell code. It initializes only Dots settings, paths, colors, completions and refresh hooks; it does not install files or packages. The separate explicit `dots init --setup` mode delegates to [checkout installation](installation.md); ordinary hook generation/evaluation remains unchanged. The live Bash dispatcher requires Bash 4.4 or newer. Native PowerShell initialization has a separate adapter.

Compiled Bash/Zsh settings include CLI row formatting. Adding, editing or removing a contributing shared or profile preference file invalidates the prepared settings. This includes unified `config.json`, existing split-style configurations and profile manifests. An unchanged generation loads without a Python configuration query. Ordinary Dots commands read current preferences independently. See [shared row alignment](profiles.md#shared-row-alignment).

The repository Zsh fzf-tab integration supports `COMMAND nf<Tab>` for an exact,
unquoted argument. Search the cached Nerd Fonts glyphs, mark choices with Tab,
and press Enter to replace that argument in the editor. Escape keeps the original
line. See [the icon picker](fonts.md#browser-and-icons).

## Using the hook

For Bash and Zsh, put this in the interactive startup file once `dots` is on PATH:

```sh
eval "$(dots init)"
```

The generated default hook selects Bash or Zsh in the receiving shell. It does not use `$SHELL`, which can name a different login shell. Explicit `dots init bash` and `dots init zsh` forms are also available. The linked Bash and Zsh rc files resolve their own paths and load `lib/dots/shell/startup.bash` from that checkout. They work before `dots` is on PATH. If the checkout disappears, rerun the [installer](installation.md) to restore it. A dangling rc link cannot run recovery code. Link or source the startup file from the checkout you want to use. Inherited `DOTS` values do not select another checkout during native startup.

Fish uses native code:

```fish
dots init fish | source
```

PowerShell uses its native adapter, including on Windows without Bash:

```powershell
& "$env:DOTS/bin/dots.ps1" init powershell | Out-String | Invoke-Expression
```

Set `$env:DOTS` first when invoking that explicit path. The repository profile instead discovers its checkout from the resolved profile file, including symlinked parent directories and Windows junctions. After the repository's `bin` is on PATH, `dots.ps1 init powershell` is the explicit native spelling; `dots init powershell` also works when command lookup selects that adapter or the Bash executable. The native adapter also dispatches the first-party command families described in [native PowerShell](powershell.md). Completion uses static metadata and native readers without Bash; Windows runtime acceptance remains separate from implementation.

Xonsh executes the code in its current context:

```xonsh
execx($(dots init xonsh), 'exec', __xonsh__.ctx)
```

The repository Nushell `config.nu` resolves its own file path at parse time and loads its native environment and personal hooks. A linked config does not require a generated hook, and an existing `dots-init.nu` will not override it. For a separate custom Nushell configuration, generate an explicit hook from a shell where `dots` is already reachable:

```nu
mkdir $nu.default-config-dir
dots init nu | save --force ($nu.default-config-dir | path join 'dots-init.nu')
```

Run generation successfully before starting a shell that sources the result. For that custom configuration, explicitly add:

```nu
source ($nu.default-config-dir | path join 'dots-init.nu')
```

The generated file pins the checkout's path. Regenerate it after moving that checkout. Ordinary edits to the referenced configuration are picked up without regenerating it. The generated file is machine-local and must not be committed. See [Nushell's configuration rules](https://www.nushell.sh/book/configuration) for parse-time source paths.

## PATH and command shortcuts

Set `dots config set DOTS_INIT_ALIASES 0` or set `DOTS_INIT_ALIASES=0` in the receiving shell before initialization to disable Dots-owned shortcuts. Set it to `1` to enable them. This includes checkout jumps (`.d`, `.ds` and related shortcuts), profile jumps, diagnostics, reload helpers and `.ln`. The last also needs `DOTS_INIT_COMMANDS=1`. Full commands such as `dots debug path`, `dots debug command` and `dots link` remain available. Personal aliases are independent. Start a fresh shell after changing configuration. Nushell’s generated integration keeps parse-time command declarations with runtime guards.

In the repository's interactive shell configurations, `pth` lists PATH and
`pth TEXT` highlights matching text. Bash, Zsh, PowerShell and Xonsh also
provide `path`. Fish and Nushell use `pth` alongside their native `path`
commands. When the short diagnostic is unavailable, the shortcuts use the
shell's plain PATH listing.

`whch NAME` shows the active alias or function, followed by every directory
shown by `pth` with same-name executables marked. `whch -s NAME` shows the
alias declaration, function definition or script. `whch -e NAME` opens its
source file when the shell can identify one.
Open a fresh Dots shell to load updated shortcuts. See
[short PATH listings and command sources](debug.md#short-path-listings-and-command-sources).

### PATH cleanup at startup

The personal Bash, Zsh, Fish, Nushell, Xonsh and PowerShell configurations clean up the session's PATH after loading the profile and tool hooks. The first spelling of each existing directory wins and the surviving directories keep their search order. A trailing separator counts as the same entry. On Windows, comparison also ignores case and accepts either slash. A symlink to a directory is valid, and its name stays distinct from the target's name.

Regular files, broken symlinks and missing directories drop out. Relative entries are checked against the shell's working directory and keep their spelling. Empty entries are dropped where the shell exposes them. Fish represents an empty component as `.`, which stays usable as the current directory. The check runs during personal startup. If a tool creates a directory later, its setup can add it to the current session, or the next shell can pick it up from the configuration.

On Termux, the system login profile still sources `$PREFIX/etc/profile.d/dotnet.sh` for the .NET runtime settings. Dots keeps `~/.dotnet/tools` on PATH only while it contains an executable tool at its top level. An empty directory or the SDK's `.store` directory alone does not qualify. After installing or removing a global tool, open a new shell or run `rlp` in Bash or Zsh to refresh PATH.

## User-local manuals

On Termux, Linux and WSL, Dots-managed Bash, Zsh, Fish, Nushell and Xonsh include `~/.local/share/man` in `MANPATH` when that directory exists. This makes installed plugin manuals available through commands such as `man git-it`. Startup preserves existing search entries and their order. An initially empty or unset `MANPATH` retains the system manual directories through the trailing colon.

## Linked startup files and relocation

Keep the complete checkout layout, including `shells/<shell>`, `lib/dots/shell`, `bin`, and the existing shared modules. The checkout may have any name and live outside the home directory. Link the shell's normal startup file to its repository entry: Bash `.bashrc`, Zsh `zshenv`/`zshrc`, Fish `config.fish`, Nushell `config.nu`, Xonsh `.xonshrc`, or PowerShell `profile.ps1` for each installed engine. Keep Fish and Nushell configuration directories private so their state stays outside the checkout. Existing `ZDOTDIR` and shell-specific configuration-directory settings retain their normal shell meaning.

Zsh resolves its source filename through the literal source trace, preserving Unicode checkout paths even in the C locale. This keeps the checkout path used by startup and editor highlighting intact.

A login or noninteractive Zsh reads settings, paths and platform helpers before its rc. On a fresh cache, a script prepares only that early environment. The first interactive rc upgrades the same cache with its completion and interactive modules. A cold interactive login prepares both stages together. A separate personal rc receives the early environment. A nonlogin interactive shell with the Dots rc reads the generation at the rc stage. Login files can still change `DOTS_CONFIG_FILE`, environment overrides and PATH before the full rc runs.

In a Termux fixture with an installed rc, the median warm noninteractive startup was 238 ms, down from 2,063 ms. A noninteractive login took 231 ms, down from 2,256 ms. Each figure uses seven alternating before/after samples. The first script with an empty cache took 2,772 ms versus 2,330 ms over five pairs. That first run validates and publishes the reusable projection. These measurements used isolated homes on a host with other verification work running.

Startup resolves absolute and relative links, chained links, and symlinked parent directories before deriving paths. Relative link targets are relative to the link's directory. The caller's working directory is preserved. Bash uses `readlink -f` for linked entries. The other adapters use native path facilities. Missing checkout files and resolution failures report errors without falling back to another checkout. If a broken or cyclic rc link prevents the shell from reading the file at all, the shell handles that failure before Dots code runs.

After moving the checkout, update links that still name its old location. No config-file edits are needed. Explicit generated hooks contain a fixed loader path and must be regenerated if that path changes. Copying the underlying checkout loader directly loses its source location. Use a linked checkout rc or an explicitly generated bootstrap. The shared profile, `shells/profile` (linked as `~/.profile`), consumes `DOTS` when available and does not independently discover a checkout.

## Personal Zsh keyboard setup

Personal startup loads `shells/zsh/keys.zsh` before plugins, then applies widget-dependent mappings after they load. Its vi-mode lifecycle callbacks preserve bindings across delayed initialization and mode changes. History-search highlights follow the published palette through in-memory prompt refresh. See [personal keybindings](../shells/zsh/README.md#personal-keybindings-and-history-search) for settings, keys and reload behavior. This is outside the integration-only `dots init` hook and changes neither Bash nor native PowerShell editing.

The integration-only key capture adapter also supports [tmux-to-Zsh requests](keys.md#live-zsh-bindings-from-the-tmux-shortcut).
Inside tmux it registers deduplicated prompt/command/exit hooks for a private
socket, without changing editing maps or scanning them at startup or prompts.
Existing shells can source `lib/dots/shell/keys.bash` directly to install capture
without resetting personal bindings. Missing optional capabilities leave ordinary
shell integration usable.

## PowerShell profile

When theme integration is enabled, a profile-loaded PowerShell script also
selects the published bat cache if both binary assets are present. Startup
reads the generation marker and checks those assets locally. Cache compilation
runs during theme publication.

Concurrent cold starts serialize the two writes that publish the generated
environment script and its digest. Windows retries short-lived file sharing
conflicts. A shell reading a valid warm cache takes no writer lock.

The personal PowerShell entry is `shells/powershell/profile.ps1`; `Microsoft.PowerShell_profile.ps1` remains a compatibility entry for existing installer links. Both discover the linked checkout. The installer links each supported engine’s `$PROFILE.CurrentUserAllHosts` to the shared entry. Dots settings, published colors and completion load once; only interactive sessions load personal helpers. Re-sourcing preserves the prompt chain and avoids duplicate personal setup.

Interactive Core and Desktop sessions preserve a profile-supplied prompt. With the default prompt, they initialize Starship using the existing `STARSHIP_CONFIG` or Starship default. Missing or failed Starship initialization leaves a plain directory prompt. After Starship and Dots refresh setup, startup sources `shell-integration_v7.ps1` beside that engine's `$PROFILE.CurrentUserAllHosts` when present. Existing host-specific integration hooks remain safe because the vendor wrapper is idempotent; the vendor files are not rewritten.

Console sessions start in Vi insert mode with a steady beam. Press **Esc** for command mode and a solid block, then **i** or **a** to resume inserting. The prompt restores the cursor shape when a full-screen program such as Neovim exits. Cursor shapes require a terminal that supports virtual-terminal output.

Press **Tab** or **Alt+F** in insert mode to complete at the cursor. Both PowerShell engines use fzf directly. One match completes immediately. For multiple matches, type to filter, then press **Enter** to insert the selection or **Esc** to keep your text. For example, type `dots files list ` with the trailing space and press **Tab** to see options for that route. Colors and descriptions belong to the picker. Selecting a match replaces just the active completion span. With fzf missing, Tab uses ordinary PowerShell completion. Redirected input skips line-editor setup.

The `ls` helper uses eza without Git-status scans when available, otherwise `Get-ChildItem`. Editor selection is deferred until `edit`/`e`/`ep` is used and respects an existing `EDITOR`; otherwise it prefers nvim, code, vim, vi, then notepad. `ep` edits the repository profile source.

Tab checks for a local completion provider the first time you complete a supported program. For example, try `rg --col`, `gh repo ` or `git che`. Coverage depends on the installed program and version. PowerShell retains its own completion for cmdlets, paths and programs without an applicable provider. To load the supported providers together, dot-source the optional loader with `completions`.

On Windows, `mise completion powershell --install` writes `%LOCALAPPDATA%\PowerShell\completions\mise.ps1`. Each new interactive PowerShell session loads that file if present. Type `mise ins` and press **Tab** to see matching subcommands, including `install`. Full mise activation is optional.

PowerShell reads the generated environment adapter without starting Python
on a warm hit. Both initial and post-generation reads retry transient Windows
access or sharing errors after 5, 10 and 20 ms. A persistent cache failure can
trigger one rebuild. If the cache stays inaccessible, Dots warns and retains
the previous environment or minimal integration. Execution policy and errors
inside the adapter remain visible. Changing a
[named override](profiles.md#named-overrides) invalidates the corresponding
startup cache. The next cold preparation picks up the new selection.

Personal PowerShell startup enables installed Starship, zoxide, direnv, mise, Atuin and Television providers when supported. Set `$DotsPowerShellTools` in `profiles/<id>/shells/powershell/local.ps1` to select providers or use `@()` to disable automatic activation. Existing early hooks can still set the list. Atuin and Television need console input. You can also dot-source individual features from the current session or `shells/powershell/local.ps1`.

```powershell
. "$env:PWSH/optional.ps1" starship
. "$env:PWSH/optional.ps1" completions
. "$env:PWSH/optional.ps1" mise
```

The `dots` opt-in imports the [native Dots module](powershell.md#dots-powershell-module). The old `catppuccin` feature name invokes the same opt-in. Ordinary startup leaves the module unloaded.

Available feature names are `starship`, `blastoff`, `icons`, `dots`, `catppuccin`, `pscompletions`, `fzf`, `completions`, `zoxide`, `mise`, `vfox`, `chocolatey`, `command-not-found`, `terminal`, `coreutils`, `atuin`, `direnv` and `tv`. The native direnv hook needs PowerShell 7.2 or newer. Each successful opt-in runs once per session; failed loads remain retryable. Choose the runtime manager you actually use. The loader uses installed tools only, checks generated-code exit status, and restores Dots refresh hooks after Starship activation. The coreutils vendor block is preserved in a separate opt-in file. Unrelated completion generators, module inventory and theme publication stay off the startup path. Starship prompt cost depends on the active configuration. Blastoff defaults `BLASTOFF_HOME` to the resolved checkout's `config/blastoff`, preserving an explicit override. Blastoff uses the bundled Dots launcher on both Desktop 5.1 and Core 7; the optional `blastoff` loader registers a forwarding function without importing a separately installed module. WinGet CommandNotFound requires Core 7.4+ and is not eagerly imported by the profile.

Personal helpers remain explicit operations: `touch` creates or updates timestamps without truncating contents; `New-Backup` preserves literal paths, supports `-WhatIf`, uses unique destinations and defaults to moving the source (`-Copy` retains it). Yazi's `y`/`d` helper always removes its temporary cwd file. These personal helpers are separate from managed installation and its journals.

## Environment and execution

PowerShell prompt and completion generators select the first executable in PATH order. Multiple installations of the same tool do not get combined into a command name.

Personal startup keeps explicit `STARSHIP_CONFIG` values. Without an override, Starship uses its home-relative config link. See [Starship configuration](shell-environment.md#starship-configuration).

Each native loader establishes the same checkout-derived environment:

| Variable | Derived value |
| --- | --- |
| `DOTS` | Physical checkout containing the resolved native startup file or loader |
| `DOTBIN` | `DOTS/bin` |
| `DOTSCRIPTS` | `DOTS/scripts` |
| `DOTFILES` | `DOTS/config` |
| `DOTCONFIG` | `DOTFILES` |
| `DOTSHHHH` | `DOTS/secrets` |
| `SHELLS` | `DOTS/shells` |
| `ZSH` | `SHELLS/zsh` |
| `PWSH` | `SHELLS/powershell` |

These values replace inherited values on every initialization, including evaluation of a generated hook. Set Dots customization through config.env or explicit environment overrides before initialization. Bash retains its built-in `BASH` executable variable; its configuration directory is `SHELLS/bash`. Existing directories from `DOTBIN` and `DOTSCRIPTS` are prepended in that sequence unless already present; existing PATH entries retain their order. Native shells retain their own PATH representations. No Windows/WSL translation occurs.

Generation emits loader references only. It never sources environment files, reads private modules, captures the whole environment, scans extensions, installs plugins, publishes themes, or writes caches. Invalid arguments exit 2; unavailable loaders exit 1; both leave stdout empty. Help is human output; initialization is undecorated code even under forced color/icons. Diagnostics use stderr. As with other eval hooks, `eval "$(...)"` can obscure the generator's exit status; capture and check output first when scripting error-sensitive setup.

Evaluating the hook loads the library-owned Dots environment. It does not load
personal aliases, plugins, prompts or third-party tools. Repository startup files
separately retain that configuration under `shells/`. Settings belong in the
data-only user `config.env`; see [Dots shell environment](shell-environment.md)
for options, precedence, native variables and diagnostics.

Repeated integration evaluation reapplies Dots settings without duplicate Dots PATH entries or refresh hooks. Personal shell loaders retain their separate tool/plugin guards. Fish snippets use shell-local guards shared by native `conf.d` startup and manual initialization. Nushell FZF bindings replace their own named entries and its completer guard is scoped to the current process. Generated and third-party Fish snippet bodies retain their separate ownership. PowerShell's generated integration blocks are preserved and activated once per session.

Explicit noninteractive initialization loads only Dots settings and common paths. Zsh's `zshenv` also derives and exports the checkout paths and performs native platform detection without external commands. Linked startup files resolve the checkout and enter the native backend without starting the CLI. Login-file behavior and existing local hooks remain in place. Repository source edits do not create or replace home-directory links.

Interactive Bash/Zsh startup also loads the published Gum environment from `${XDG_STATE_HOME:-$HOME/.local/state}/dots/current/theme/gum_env.sh` when it is a readable regular file. Missing artifacts are optional. The file is trusted shell configuration, including personal overrides; noninteractive initialization and hook generation do not execute it. Both Bash and Zsh reload Gum colors on published-generation changes and configuration reloads. See [theme environment loading](themes.md).

## Verification

Run `python3 -B tools/test_shell_init.py` for isolated native contracts. It owns home, config, data, state, cache, repository, and terminal fixtures; private modules are synthetic. Unavailable shells are reported as skips. The Xonsh interactive test uses readline with a test-owned PTY rather than depending on optional prompt-toolkit. Run `python3 -B tools/test_powershell_init.py` on a machine with `pwsh` for portable native PowerShell parsing, generation, environment and error checks. This separate runner does not require Bash, POSIX PTYs, symlink privileges or a live profile. It is not native Windows evidence when run on another platform.

Run the Bash dispatcher and Zsh suites for shared behavior. Startup measurements and remaining platform/regression limits are recorded in the [initialization plan](../plans/shell-init.md).

## Termux drawer titles

The personal Bash, Zsh and Fish startup files support [dynamic Termux titles](termux.md#session-titles). The first plain prompt in a local tab and each change of directory request a title. An unchanged prompt reuses the cached value without starting Python or sending a title sequence. This keeps a manual `termux-title --text Build` or `dots termux title --clear` visible until the next context change.

Zsh and Fish can also show a recognized program such as `nvim`, `yazi` or `codex` and restore the prompt title on return. The shell selects a cached title by executable name. Command arguments stay out of the title and renderer. Bash uses an existing bash-preexec installation when available. Plain Bash keeps directory-based updates and leaves DEBUG traps alone. A custom `fish_title` takes precedence.

Plain Codex uses the cached application label. The Dots Neovim integration can show the active file on buffer and window changes and restore the calling shell title on exit. It requires a verified local terminal and leaves an existing Neovim title owner alone.

The hooks skip tmux panes, SSH, noninteractive shells and redirected startup. The [Dots tmux attachment](tmux.md#agent-rows) owns its own drawer title. Generic `dots init` does not install personal title hooks. Start a new shell or reload personal startup to re-read title preferences in an unchanged directory.

## Termux tmux startup

After full Dots Bash/Zsh initialization has finished its environment cleanup and startup tracing, `shells/shared/termux-tmux.sh` invokes `profiles/termux/bin/termux-bar --auto` once per outer shell. The hook requires the Termux platform, inherited `TERMUX_APP__PID`, terminal stdin/stdout, and no tmux or SSH context. The launcher verifies that its calling shell is the terminal session leader directly beneath the Termux app process; child shells do not attach. Scripts, redirected shells, Fish and other platforms are unaffected. Reloading configuration after detaching does not reattach. The shared loader invokes the hook outside generated bundles, including the minimal fallback after preparation fails; integration-only `dots init` never attaches.

Each tab starts with immutable identity `<root-pid>-<start-ticks>` and initial name `termux-ID` in the caller’s directory. A fresh `termux-sessions --get pid --pid ...` query identifies the tab; procfs start time prevents PID reuse. The launcher registers the origin in managed-workspace metadata and resolves it on reattachment even when the current name has changed. Existing windows/directories remain intact. Unmarked name collisions are refused; there is no automatic cleanup or persistent registry.

New Dots attachments use the [agent row wrapper](tmux.md#agent-rows) by default. It keeps the outer shell's exit and detach behavior and adds a private display client with a `tmux-256color` PTY. The Bash/Zsh `t` helper and external session picker share the wrapper. Inside tmux both switch the existing client. A direct tmux attachment bypasses the wrapper.

The launcher uses the ordinary tmux server. `lib/dots/tmux_workspaces.py` observes live user pane directories and excludes temporary progress displays. No project gives `termux-ID`, one gives `projectname-ID`, and several distinct roots give `multi-ID`. Git repositories/worktrees anywhere and explicitly configured non-Git directories qualify; outside-project panes add nothing. The ID survives every transition. Prefix C creates a fresh ID in the invoking pane’s directory; popup New creates one in the selected project/session directory. Both switch only the originating client. Manual renaming disables automatic naming. The bar displays only the project/multi label, leaving default names hidden; the popup retains full names. Termux tab numbers are above, independent tmux session numbers below.

`shells/shared/tmux-workspaces.sh` registers an idempotent Bash prompt/Zsh precmd hook, preserving the previous command status. It queues a bounded background reconciliation only when PWD or pane identity changes; unchanged prompts do no external work. Workers stay out of the caller’s job table and re-observe the current directory under the server lock, so rapid changes converge without holding up the prompt. Lifecycle hooks cover additions, closures and manual names. Routine reconciliation targets the affected workspace and sessions sharing its windows, with a three-second operation deadline after server discovery; explicit legacy adoption has a separate 15-second deadline; each Git read is limited to one second and tmux reads to the remaining budget. Failures preserve the previous state and leave the shell usable. New Bash/Zsh panes load this automatically. For a shell already running before installation, source `"$DOTS/shells/shared/tmux-workspaces.sh"` once. No commands are injected into existing panes. Fish and the explicit `t` helper keep their existing behavior.

Detaching resumes the outer shell; its bar disappears until reattachment. Run `~/dots/profiles/termux/bin/termux-bar` (or `termux-bar` when profiles/termux/bin is on PATH) to reattach this tab's default session manually. Manual invocation also works in a child shell outside tmux. During automatic attachment, `exit` (including the `q` alias) closes only the current pane until the final pane/window exits. Closing that session then exits the outer shell, even after switching into a project. Termux enables `detach-on-destroy on`, so the client does not switch to another session. Manual `termux-bar` invocation returns to its caller. The launcher captures tmux completion output separately from terminal rendering: only a successful exact `[exited]` response produces internal exit status 20, consumed by the startup hook. Deliberate detach, unknown responses and server failure retain the shell. Detached sessions and their processes are retained, even after a Termux tab closes.

Set `DOTS_TERMUX_AUTOSTART=0` before initialization to disable automatic startup; manual `termux-bar` still works. Missing dependencies, identity errors or attachment failures leave a usable shell. Python 3, tmux, the sibling `termux-sessions` script and readable procfs are required; no dependency is installed automatically. New tabs load startup changes; existing tmux servers need their normal configuration reload for the layout and session-destruction behavior.

## User-local completion directories

Interactive personal startup gives user-local completion directories priority over repository providers. Paths follow XDG overrides, with `$HOME/.local/share` and `$HOME/.config` as the data and config fallbacks. Registration does not create directories or install completion files.

| Shell | User-local lookup |
| --- | --- |
| Zsh | Existing `$XDG_DATA_HOME/zsh/site-functions` is first in `fpath`, after plugin path setup and before compinit. The tied `FPATH` scalar is exported for child tools. |
| Bash | Caller-supplied `BASH_COMPLETION_USER_DIR` bases retain their order; the existing `$XDG_DATA_HOME/bash-completion` base is appended if absent. With no override, that base is the default even before it exists. bash-completion loads files from each base's `completions` subdirectory on demand. |
| Fish | Existing `$XDG_CONFIG_HOME/fish/completions` precedes `$XDG_DATA_HOME/fish/vendor_completions.d`, followed by Androidots, repository and remaining native paths. |

Repeated initialization deduplicates these entries. Zsh completion directories belong in `fpath`; Dots no longer adds its repository completion directory to executable `PATH`. Executable directories such as `~/.local/bin` keep their existing handling. Explicit tool-generated completion registrations retain their existing behavior; this ordering governs directory providers.

Start a new shell or reload personal configuration to pick up path changes. In Zsh, `rlcs` re-registers the local path and rebuilds discovery, retaining normal compinit ownership checks. A file must be a valid completion for its shell: directory registration neither restores backups nor establishes that a completion is installed.

Generic `dots init` hooks retain their integration-only contract, and noninteractive personal startup does not add these completion paths. PowerShell, Nushell and Xonsh retain their existing native integrations; no arbitrary-script directory loader is added. Native Windows has no equivalent Zsh fpath addition, and Windows application destinations are unchanged. Native Windows PowerShell 5.1/7 startup acceptance for this maintenance pass remains pending.

## Termux local completion directories

Interactive personal Bash/Zsh/Fish startup registers Androidots-local completion directories when the bundled Termux profile exists. Zsh adds `$DOTS/profiles/termux/shells/zsh/completions` before its single compinit, with the user-local site-functions directory taking priority. Bash appends the `$DOTS/profiles/termux/shells/bash` base after user bases in `BASH_COMPLETION_USER_DIR` before loading bash-completion. Fish places `$DOTS/profiles/termux/shells/fish/completions` after user-local directories and before repository completions. Repeated startup does not duplicate these entries.

These fixed-path additions neither scan/generate completions nor create directories, execute Android APIs, or install packages. Other platforms and noninteractive startup do not add them. Generic `dots init` hooks retain their integration-only contract. `termux-geo completion --all --install` explicitly creates its files at these locations; see [installation and shell activation](https://github.com/5nik7/androidots/blob/66bbe8bfd7a8a5c4fc7e69a837d79cd0cc256a6b/docs/termux-geo.md#shell-completions). Existing other-command completions remain in place.

## Termux akg completion

A new Termux shell initialized by Dots provides completion for the direct `akg` command in Bash, Zsh, Fish, Nushell, Xonsh and PowerShell. This works independently of the [pkgs frontend setting](packages.md#termux-package-frontend). No extra completion install is needed. Try Tab after `akg install `, `akg install akgur/`, `akg install NAME=`, `akg files ` or `akg pack `.

Suggestions follow akg 0.6 commands, aliases and option values. Package and version suggestions read local indexes and dpkg status only. `AKG_NO_AKGUR` excludes community candidates. Run `akg update` yourself to refresh the catalog. Tab never invokes akg or downloads data.

With Dots Zsh and fzf-tab, use `<` and `>` to switch groups and **Ctrl-X** for a local package preview. Descriptions are visible while filtering matches the inserted name. Picking a community package inserts the `akgur/` qualifier. You can type the slash directly in the picker. For Dots-provided `akg` and `pkgs` completions, **Alt-/** continues completion unless you configured your own trigger. The existing fzf-tab frontend and appearance settings stay in effect.

## Installed startup and first use

Setup links each applicable rc to the checkout. Edit the shared file to change all profiles. Edit the tracked local file to share a preference between machines using one profile.

| Shell | Shared entry under `shells/` | Local file under `profiles/<id>/shells/` |
| --- | --- | --- |
| Bash | `bash/.bashrc` | `bash/local.bash` |
| Zsh | `zsh/zshrc` | `zsh/local.zsh` |
| Fish | `fish/config.fish` | `fish/local.fish` |
| Nushell | `nushell/config.nu` | `nushell/local.nu` |
| Xonsh | `xonsh/.xonshrc` | `xonsh/local.xsh` |
| PowerShell | `powershell/profile.ps1` | `powershell/local.ps1` |

Bash’s login file also reads the login profile and starts the interactive rc once. `~/.profile` remains available to its direct callers. `~/.zshenv` supplies Zsh's early environment, including scripts. Bash and Zsh validate a prepared bundle. Fish and PowerShell use native environment caches. Nushell resolves its environment once and Xonsh uses the running interpreter.

The existing early `shells/init.<ext>` overrides run before personal settings. Tracked local files follow the shared settings, parent profile first. Existing private `shells/local.<ext>` overrides remain last. Bash also reads an independent `~/.bash_aliases` and Zsh reads `~/.zshrc.local` unless it is already the selected file. Fish's `conf.d` integrations run once. Nushell registers the selected native definitions before the first input.

When an interactive personal rc can run but lacks a runtime needed for initialization, it can invoke the local installer with `--runtime-only` or `-RuntimeOnly`. Approve the prerequisite repair to retry once. Scripts, redirected input and emitted integration hooks stay offline. Invalid settings and missing optional tools do not trigger repair. If the checkout itself is gone, rerun the [one-command installer](installation.md#fresh-machine-bootstrap). A broken symlink cannot run a recovery script. [Standalone snippets](profiles.md#missing-checkout-bootstrap) remain available for deliberate independent configurations.

### Choosing integrations

The default personal rc uses Starship when available and respects a custom prompt. Installed history, directory and runtime hooks run where supported. Bash and Zsh register first-use completions for tools such as uv, uvx, pip and Starship. Fish and Nushell support Television. Xonsh uses its native tool generators and a direnv directory-change hook. The provider list can be narrowed per shell, including an explicit empty list. For example, use one of the following before provider selection.

```fish
# profiles/<id>/shells/fish/local.fish
set -g dots_shell_tools zoxide direnv
```

```nu
# profiles/<id>/shells/nushell/local.nu
$env.dots_shell_tools = ['zoxide' 'direnv']
```

```xonsh
# profiles/<id>/shells/xonsh/local.xsh
dots_shell_tools = ['zoxide', 'direnv']
```

Startup now has opt-in metadata markers for [debug traces](debug.md). Normal
startup does not open a trace channel or start a tracing process. Generated
Bash/Zsh bundles preserve original module labels for instrumentation; private
hooks are observed only at source boundaries. Diagnostic traces do not enable
command xtrace or persist expanded arguments.

Interactive initialization also supplies [global less standout colors](shell-environment.md#global-less-colors). The standard environment overrides follow theme refresh, preserve explicit customization and remain available with named color shortcuts disabled. Native Windows less retains its stock rendering.


Dots command paths lead inherited/profile paths in each shell, including repeated initialization. `.ln` forwards to the shared safe-link command. Explicit STARSHIP_CONFIG values are retained; unset values use Starship defaults.

Bak completion is registered for standalone `bak`/`dots-bak` and `dots bak` in all six adapters. Zsh registration runs after compinit at the first prompt. Disabling completion removes Dots-owned Bash/Zsh/Fish Bak registrations. Preference cache inputs include separated JSON/TOML files and parent directories, so creating a previously absent profile preference file invalidates the bundle; warm startup retains the no-Python path.


### Startup bundle retention

Bash and Zsh publish immutable bundles beneath `$XDG_CACHE_HOME/dots/startup` (default `~/.cache/dots/startup`). The `current` and `previous` pointers retain two generations per shell and platform. A shell opens a bundle before checking its guard, so a concurrent rebuild can retire it while the open shell finishes its first initialization. Warm startup reads the pointer and checks only the selected inputs. The compact source map still resolves compiled lines to their original file and line. Earlier generations from installations predating retention are available for review in `dots cleanup scan --group builds`.
