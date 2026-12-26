# Native PowerShell

`dots zsh history` shares the static command tree and Python controller.
Native Windows supports help and completion. History operations return 1
before opening any files in a Windows or WSL history store. See the
[platform boundary](platforms.md#zsh-history).

Current native fixture evidence is recorded in the
[Overkill implementation plan](../plans/overkill-parity.md). Startup caches are
UTF-8 with a BOM for PowerShell 5.1 Unicode paths; their metadata hashes the exact
written bytes. Warm startup consumes this cache without Python discovery. Native
script extensions retain zero, empty and literal argument arrays across 5.1/7.
Help distinguishes uppercase metavariables using case-sensitive matching.
These checks do not establish desktop rendering, real profile activation, or
the native Nu/Xonsh runtime gates.

In a fresh PowerShell 7 or Windows PowerShell 5.1 console, the default bindings use **Tab** or **Alt+F** for fuzzy completion. Existing custom handlers for these keys take priority. **Esc** switches from the insert-mode beam to the command-mode block. **i** returns to insert mode. [PowerShell profile and key behavior](shell-init.md#powershell-profile)

The native debug entry can inspect aliases and functions in the calling PowerShell session.
Use `whch NAME` for the active binding followed by the full PATH, with matching executables named in place.
For example, `whch -s gci` displays the alias for `Get-ChildItem` in a session with the standard binding.
PowerShell does not record where an alias was declared, so `whch -e` warns for an alias. For a function with a known source file, it opens that file. Use a native editor
executable for `VISUAL` or `EDITOR`. [PATH and source inspection](debug.md#short-path-listings-and-command-sources)

Python probes select native applications, exclude WindowsApps execution aliases,
and disable automatic acquisition only for the invocation. The legacy launcher
install flags must be absent, since any value enables them; the Python install
manager uses its explicit false setting. Caller values are restored afterward.
Basic help keeps its static fallback when the optional preference probe fails.
See [Python launcher installation behavior](https://docs.python.org/3/using/windows.html#install-on-demand).

Full-width progress bars, Config glyph/style fields, package-manager colors and `dots debug demo` share the Python implementation on native Windows. Demo fixtures require no Bash, real package manager or Git operation. The existing native debug dispatcher handles the new route; no app destination changes are needed. Native Windows PowerShell 5.1/7 resize, animation interruption and launcher handoff remain pending; Termux controller tests are not native Windows evidence.

Git human views share `git.view` and `--view default|short|verbose` (`-s`/`--short`, `-v`/`--verbose`) through the native Python controllers, including submodule and Wiki routes. Shared progress reads `cli.progress=none|spinner|bar|both`, defaulting to `both`; `DOTS_PROGRESS=auto` follows Config. Bash and native wrappers share [spinner and bar presets](configuration.md#progress-appearance). The native Python renderer reads both tables directly. Use `dots debug progress` to compare all presets in PowerShell or select a family with `dots debug spinner` or `dots debug progbar`. The sourceable PID and command helpers belong to Bash and Zsh. Termux fixtures cover both controllers; actual PowerShell 5.1/7 terminal, prompt and interruption acceptance remains pending. See [Git views](git.md#output-views) and the [implementation evidence](../plans/git-output-and-progress.md).


Native help shares the configurable `colors.cli.help.*` roles and `cli.tagline` with Bash, including root synopsis/global options and grouped command discovery. With Python available, the native adapter reads the existing literal settings projection once; without Python, built-in default colors and `Manage your dotfiles and more...` keep bootstrap help usable. No Bash or WSL dependency is introduced. Windows application destinations are unchanged. Native PowerShell help fixture evidence is recorded in the Overkill plan; visible terminal acceptance remains pending. See [help preferences](configuration.md#help-and-usage-preferences).

Native PowerShell accepts `files add -g`, `files link` / `ln` with positional or named paths, and `files find` / `fd`. Quote portable paths such as '${PROFILE}/config/example' or pass native absolute paths. The Dots profile directory is available as `$env:PROFILE`. PowerShell retains its own `$PROFILE` automatic variable. `$env:THEME` points to the native active-theme directory. See [managed files](files.md#add-link-and-find).

## Theme reports and exports

Native PowerShell uses the [theme color reports](themes.md#color-tables).
The [theme switcher](themes.md#interactive-theme-switcher) shows the FZF preview on the right. Alt-B cycles color blocks in that preview without saving a preference.
`theme catppuccin mocha --array | ConvertFrom-Json` reads ordered records.
`--raw` writes prefixed assignments such as `$dots_color_blue` to keep automatic
variables safe. Generated initialization exposes `$dots_colors.blue.bg` and
`$dots_colors.blue['24']`. The standalone object API retains its own methods.

## Web links and bookmarks

`www` and `dots www` open HTTPS addresses using the Windows default browser. The bookmark picker runs inline in native PowerShell. `--profile` addresses the active Dots profile directory. [Web links and bookmarks](shell-utils.md#web-links-and-bookmarks)

## Clipboard history

`dots clipboard` uses the same Python history, watcher, Config and command grammar as Bash. Enable the optional PSReadLine Ctrl-X, Ctrl-V widget explicitly with `Invoke-Expression ((dots clipboard init powershell) -join [Environment]::NewLine)`; it calls PSReadLine `Insert` without executing the selected text. FZF uses the shared native selector; copy/print remain available without editor integration. PowerShell owns object-pipeline/file-redirection encoding, as with cpy/pst. No Bash dependency, WSL path translation or Windows app destination change is introduced. See [clipboard history](clipboard.md); actual Windows PowerShell 5.1/7 editor/desktop acceptance remains pending.

**Native fixture evidence is available; live registration and desktop acceptance remain pending.**

`dots fonts` and `fonts.ps1` share routes, JSON, completion and lifecycle operations.
The standalone adapter is explicitly registered in the native controller bridge;
isolated root/install help and literal-argument checks cover this dispatch boundary.
Setup creates the standalone adapter without Bash. Per-user font files and HKCU
values are journaled; Windows Terminal defaults/GUIDs, WezTerm and separate VS Code
fields use managed mappings or explicit files. Termux activation and tmux insertion
are unavailable here; copy/print and optional FZF remain available. Parsing uses
the Python 3.11+ standard library. Import, show and repeat import passed through
both launchers on Windows PowerShell 5.1 and PowerShell 7.7 RC. Native checks
also cover import dry runs and FZF glyph previews. The [fonts guide](fonts.md)
describes Windows terminal selection. The [fonts plan](../plans/fonts.md) tracks
desktop registration, recovery, clipboard and visual checks.

`fonts install FONT --directory DOTFONTS --version VERSION` only stores that version in the checkout; `fonts use FONT --directory DOTFONTS --version VERSION` explicitly registers it for the current user. Backend profile aliases and `$env:DOTFONTS` paths work through the shared resolver. Directory uninstall keeps history and other copies, and the Fonts picker exposes the same directory chooser on native FZF. Installed, Copy/Migrate, batch Install with `--from`, Set and explicit Restore use the same controller and active-profile preferences as Bash. Windows migration requires the existing matching HKCU user-font registration and keeps its lookup path; system fonts are copy-only. These routes need no Bash; native execution/desktop acceptance is still pending.

`bin/dots.ps1` is the native entry point for Windows PowerShell 5.1 and PowerShell 7. It invokes Python directly; it does not route commands through Bash, Git Bash, MSYS or WSL. Basic help and shell startup do not require Python. Use Python 3.11+ for the complete CLI and setup, including backups, theme rendering and Anodize. Git, FZF, Gum, Chafa and application executables are checked only by operations that need them. Selected Anodize setup builds a verified native `anodize-engine.exe` with compatible Go in owned storage; explicit `ANODIZE_ENGINE` remains available.

```powershell
.\bin\dots.ps1 help files
.\bin\dots.ps1 files install --dry-run
.\bin\dots.ps1 files install --verbose
.\bin\dots.ps1 files add --pick
.\bin\dots.ps1 git status --json
.\bin\dots.ps1 theme switcher --verbose
.\bin\dots.ps1 theme refresh --verbose
.\bin\dots.ps1 completion powershell
```

## Dots PowerShell module

Windows setup links `shells/powershell/Modules/Dots` into each detected host's
current-user Modules directory. Windows PowerShell 5.1 and PowerShell 7 can
load it on the first command. The profile never imports it automatically.
PowerShell only auto-loads on a command, so import Dots explicitly when the
first thing a script uses is a variable.

```powershell
Get-DotsTheme -List
Get-DotsTheme                         # Published palette, or the default
Get-DotsTheme nord
(Get-DotsColor accent -Theme nord).Hex()
Show-DotsTheme nord -Blocks
Show-DotsTheme catppuccin-mocha -Native
'Ready' | Format-DotsText -Theme nord -Foreground green -Bold
Get-DotsContrast foreground background -Theme nord

Import-Module Dots
$DotsThemes['nord'].Background.Hex()
$Catppuccin.Mocha.Mauve.Foreground()
$Catppuccin.Latte.Blocks()
$Catppuccin.Mocha.Table()
```

Both variables are exported on every import. `$Catppuccin` exposes the
Latte, Frappe, Macchiato and Mocha native palettes. `$DotsThemes` uses
the Dots IDs, including user themes. Use `.Native`, `.Resolved` and `.Roles`
to disambiguate entries on a theme. Colors have `Red`, `Green` and `Blue`
channels plus `Hex()`, `RGB()`, `HSL()`, `HSV()`, `CMYK()` and the corresponding
`RGBString()`, `HSLString()`, `HSVString()` and `CMYKString()` methods.
`Foreground()` and `Background()` return truecolor escapes.
`Ansi256()`, `Foreground256()`, `Background256()`, `Brightness()`,
`Luminance()` and `Contrast(other)` support terminal and contrast checks.
Use `-Color never` or `-Color always` to control rendering in `Show-DotsTheme`
and `Format-DotsText`.

The first request for a named theme reads the [palette index](themes.md#powershell-palette-index).
`Get-DotsTheme -Refresh` rereads palette data for this session. Use `Origin`
to distinguish published, default and source data. Reading a palette leaves
the active theme unchanged.

### Manage the checkout

```powershell
Get-DotsProfile -List
Get-DotsProfile -View layers
Test-DotsProfile -All
New-DotsProfile windows@work -Description 'Work PC' -DryRun
Get-DotsConfig DOTS_INIT_ALIASES -Profile windows
Set-DotsConfig DOTS_INIT_ALIASES 0 -Profile windows -DryRun
Test-DotsConfig -Profile windows
Sync-DotsConfig -DryRun
Set-DotsTheme nord -DryRun
Sync-DotsTheme -DryRun
```

`Edit-DotsProfile windows@work` opens the guided editor. Supply `-Description`
for a scripted change. `Switch-DotsProfile windows@work` selects an existing
definition for new processes. `Reset-DotsProfile` clears that selection.
`Reset-DotsConfig KEY -Profile windows@work` removes one saved override.
[Named overrides](profiles.md#named-overrides) explains precedence and undo.

These commands delegate to the checkout's existing controllers. Use `-DryRun`
to get a plan, `-WhatIf` to suppress the operation, and `-Confirm` to request
PowerShell confirmation. `Get-DotsConfig -List` preserves case-sensitive keys,
including names differing only in capitalization. Use dictionary indexing
when a key is ambiguous. See `Get-Command -Module Dots` after import and
`Get-Help Get-DotsTheme -Examples` for discovery.

## Install and configure the PowerShell profile

To run the public installer in a new native Windows process, use the following command.
This runs code from the current main branch. Review the source first or use a trusted
checkout for a pinned version.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/5nik7/dots/main/install.ps1 | iex"
```

The streamed installer offers to fetch Dots into `$HOME\dots` or reuses an existing
Dots checkout there. It refuses an occupied, unrelated destination. From a clone,
run `.\install.ps1 -DryRun` to preview, then `.\install.ps1` to set up that checkout.
Preparation checks for Python 3.11+ and for Git when acquisition or updates need it.
Setup prepares selected dependencies by default and respects saved choices.
Use `-NoDependencies` to require preinstalled tools or `-WithDependencies` to
request preparation. Windows Developer Mode requires separate approval even with
`-Yes`. See [installation and recovery](installation.md).

Setup queries each installed PowerShell 5.1/7 engine with `-NoProfile` and links
`$PROFILE.CurrentUserAllHosts` directly to `shells/powershell/profile.ps1`. This
works with redirected Documents folders. Host-specific profiles remain separate.
The legacy Dots host profile skips duplicate startup. See [Microsoft's profile documentation](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_profiles).

Keep personal overrides in `profiles/<id>/shells/powershell/local.ps1`. The
interactive profile runs inherited `shells/init.ps1` hooks and sets up shared
helpers and key bindings. It then loads the tracked PowerShell local files,
parent first, so they can choose tools, define a prompt or change key bindings.
Automatic integrations run next. Legacy `shells/local.ps1` overrides run last
in the same parent-first order.

Set `$env:DOTS_INIT_ALIASES = '0'` before
initialization or disable `DOTS_INIT_ALIASES` in Config to turn off Dots navigation,
reload and diagnostic shortcuts, including `.d`, `.ds`, `.ln`, `rlp`, `whch` and
`path`. Reloading preserves user replacements.

When installed, [Starship](shell-init.md#powershell-profile), zoxide, mise and
direnv (PowerShell 7.2+) load in interactive sessions. Atuin and Television
require console input. Atuin leaves Ctrl+R and Up alone, and Television preserves
custom Ctrl+R and Ctrl+T handlers. To limit automatic integrations, put
`$DotsPowerShellTools = @('starship', 'zoxide')` in your tracked local file.
An empty array disables these integrations. Open a new session to apply the
selection. Explicit optional modules still use
`$env:PWSH/optional.ps1`, as described in [PowerShell startup](shell-init.md#powershell-profile).

Native PowerShell 5.1 and 7 acceptance for the new installer and profile remains
pending. The [profile repair plan](../plans/powershell-profile.md) records earlier
fixture results.

## Clipboard shortcuts

To copy literal option-looking text through the PowerShell function, quote the
separator too: `cpy '--' '-h'`. PowerShell otherwise consumes a bare `--` before
the shared controller sees it. Native file-provider fixtures check scalar string
results for both empty and multiline paste output; desktop clipboard use remains
a separate acceptance step.

`cpy` and `pst` have native `.ps1` adapters and forwarding profile functions. Their shared Python controller handles arguments, help, errors and provider selection; UTF-8 stdin transport preserves literal text without native argument quoting. `cpy` accepts text arguments or pipeline strings; `pst` returns one string. PowerShell controls object-pipeline display/redirection. See the [clipboard contract](shell-utils.md#system-clipboard-commands). Open a new PowerShell session or reload the profile to replace already-loaded legacy helper functions; direct `.ps1` invocation uses the new adapters immediately. Native Windows 5.1/7 adapter fixtures are recorded in the Overkill plan; desktop clipboard acceptance remains pending. Windows app destinations are unchanged.

## Commands and interaction

The native helpers preserve literal paths and child exit status. `mkcd` creates
and enters a filesystem directory; `y` changes directory only after successful
Yazi exit and always removes its temporary cwd file. `ff` invokes native FZF,
including pipeline input and cancellation; missing FZF returns 127 with a
`Find-File` fallback suggestion. It scopes UTF-8 pipeline encoding to that call.
`gitcheck` reports changes through status (0 changed, 1 clean) and prints paths
with `-v`; `gitsubmodule` prints changed submodule paths with the same status rule.
Git errors retain their error status.

`gup` delegates to scoped `dots git publish -C CURRENT_DIRECTORY --no-wiki`.
PowerShell accepts `-All`, `-Yes`, `-DryRun` and `-Message`; Bash/Zsh use
`--all`, `--yes`, `--dry-run` and `-m`/`--message`. A positional quoted message
is also accepted. Broad staging and skipped confirmation require their explicit
options; shared-shell users must account for this change before rollout.
`Clear-Cache` delegates to `dots cleanup run`, whose Windows provider supports
bounded default npm/pip cache contents and named Neovim logs with native handle,
ACL and process-use guards. Build/checkpoint/custom-root providers and real
Restart Manager acceptance remain pending. It does not perform broad legacy cache removal. Recycle-bin
and permanent-delete helpers retain their distinct existing behavior.

Root help (`dots`, `dots help`, `dots -h`, `dots --help`) shows only top-level commands/groups and a hint for detailed help and the full `dots commands` list. Deeper-only extensions contribute a group row; contextual help and completion retain deeper routes. Root artwork reads `cli.logo_gradient` through the shared core renderer when Python is available; basic help retains the classic logo fallback without Python. The owned-root regression covers all four forms, grouping and narrow footer wrapping with Python absent from PATH; actual Windows PowerShell 5.1/7 and terminal acceptance remain pending. Application destinations and installation behavior are unchanged.

`dots.ps1 config` opens the shared configuration browser in a terminal;
`config browse --profile ID`, `--defaults` and `--query TEXT` use the same Python
controller and guarded Save/Cancel workflow as Bash. Native Windows uses its own
terminal and PowerShell preview transport, without invoking Bash or WSL. Explicit
reports and `--json` stay noninteractive. `--client` addresses a tmux client and
has no native Windows equivalent. Native PowerShell 5.1/7 popup, input, save/undo
and 40/80/120-column acceptance remain pending; see [configuration popup](profiles.md#configuration-popup).

`dots.ps1 files relink`, `prune` and `sync` use the shared active-profile controller and native path and link adapters. Bare invocation and `--json` preview the plan. Use `-i` for per-item review or `--yes` to apply eligible actions. [Profile maintenance](files.md#relink-and-prune-the-active-profile)

`dots.ps1 files repair` uses the same repair planner, issue helper, guarded queue, flags, JSON and completion as Bash, with native app destinations. FZF/Gum are optional; numbered selection and text confirmation work without Bash. `--yes` applies automatic repairs only. It does not silently substitute copies for links. Native Windows PowerShell 5.1/7 repair/recovery and 40/80/120-column interaction acceptance remain pending; see [repair](files.md#repair-managed-destinations).

The native dispatcher reads the same static first-party headers as Bash. Built-in metadata lives in `lib/dots/metadata/`. It forwards file commands to the existing catalog, mapping, browser, installer and transaction controllers. Git uses the native Python Git controller. Themes use a literal palette reader, renderer and guarded file transactions; Anodize uses its existing engine and a native publication bridge. Bash retains its established theme/Git frontends while native behavior is validated.

PowerShell arguments cross the Python boundary as a base64-encoded JSON array. Empty strings, quotes, Unicode and shell metacharacters remain literal; stdin remains available for confirmations. This avoids depending on the different native argument rules in [PowerShell versions](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing). Completion inspects literal AST values without evaluating expressions or executing extensions. Palette `init` and `--array` emit PowerShell syntax on Windows; scalar color values keep the same formats. Native `.ps1` and `.exe` external commands need their own native implementation; an arbitrary external Bash script is not converted.

The shared presentation and operation-event helpers own file icons, type/MIME colors, verbose links/backups and progress. JSON, scalar values, generated shell code, dry-run and redirected output retain their data contracts. `DOTS_COLOR`, `DOTS_ICONS`, `DOTS_PROGRESS` and `NO_COLOR` apply. Console encoding changes made by the adapter are restored after the command.

File pickers keep Enter to review, Esc/Ctrl-C to cancel, Tab/Shift-Tab to mark, Ctrl-A to select matches, Ctrl-D to clear, Alt-P to toggle previews, Alt-J/K to scroll and Alt-C to change preview views. FZF previews pass numeric snapshot tokens, never interpolated filenames. Native rich previews require an FZF build with `--with-shell` and an available native PowerShell. Gum or numbered prompts remain usable fallbacks. Theme selection has a separate Apply/Back/Cancel step. Native terminal rendering, key handling and cancellation still need the acceptance below.

Git info, submodule tree/status and scoped publication now have matching native
routes and static completion metadata. Shared inspection/selection uses native
Git without Bash. `--all-submodules` selects child trees; `--all` selects unstaged
files. Windows app destinations are unchanged. Native Windows PowerShell 5.1/7
runtime, confirmation/interruption, completion and 40/80/120-column light/dark
visual acceptance remain pending; portable controller tests are not that evidence.

## Windows app destinations

The catalog token `${APP_CONFIG:app}` resolves app-specific directories in `lib/dots/files/app_paths.py`. `DOTS_APP_<APP>_CONFIG` selects an absolute directory, replacing hyphens with underscores in the variable name. App-native overrides are also honored where listed in that module. Missing or ambiguous destinations remain unmapped. Overrides select locations; they do not override link or backup safety.

| App | Native default / selection |
| --- | --- |
| lsd | `~/.config/lsd` (preferred Windows location) |
| bat | `%APPDATA%/bat` with explicit `DOTS_APP_BAT_CONFIG` or custom `BAT_CONFIG_DIR` [overrides](installation.md#windows-powershell-module-and-bat) |
| Television | `%LOCALAPPDATA%/television/config`; `TELEVISION_CONFIG` or absolute `XDG_CONFIG_HOME/television` override |
| Leaf | `%APPDATA%/leaf`; unmapped without APPDATA unless explicitly overridden |
| less | `${HOME}/_lesskey` through `dots:less`; persistent mouse features require less 702+ |
| eza | `%APPDATA%/eza`; `EZA_CONFIG_DIR` override |
| Yazi | `%APPDATA%/yazi/config`; `YAZI_CONFIG_HOME` override |
| Nushell | `%APPDATA%/nushell`, or `$XDG_CONFIG_HOME/nushell` |
| mpv | `%APPDATA%/mpv`; `MPV_HOME` override |
| VS Code | `%APPDATA%/Code/User/settings.json` only |
| Alacritty | `%APPDATA%/alacritty` |
| Clink | `%LOCALAPPDATA%/clink`; `CLINK_PROFILE` override |
| Fastfetch / WezTerm | `~/.config/fastfetch` / `~/.config/wezterm`, honoring XDG |
| GlazeWM | `~/.glzr/glazewm` |
| Komorebi | `~/komorebi.json` and `~/komorebi.bar.json`; `KOMOREBI_CONFIG_HOME` override |
| whkd | `~/.config/whkdrc`; `WHKD_CONFIG_HOME` override |
| Tacky Borders / YASB | `~/.config/tacky-borders` / `~/.config/yasb` |
| Windows Terminal / WinGet | Exactly one existing recognized packaged/unpackaged settings directory; otherwise an explicit override |
| Starship / Blastoff | `~/.config/starship.toml` / `~/.config/blastoff` |
| Windows WSL host config | `~/.wslconfig`; guest `/etc/wsl.conf` stays unmapped |
| File Pilot | Explicit `DOTS_APP_FILEPILOT_CONFIG` only |

The app rules follow upstream [lsd](https://github.com/lsd-rs/lsd#config-file-locations), [Clink](https://github.com/chrisant996/clink/blob/master/clink/app/src/utils/app_context.cpp), [bat](https://github.com/sharkdp/bat#configuration-file), [Yazi](https://yazi-rs.github.io/docs/configuration/overview/), [Nushell](https://www.nushell.sh/book/configuration.html), [mpv](https://github.com/mpv-player/mpv/blob/master/DOCS/man/mpv.rst), [WezTerm](https://wezterm.org/config/files.html), [GlazeWM](https://github.com/glzr-io/glazewm), [Komorebi](https://komorebi.lgug2z.com/common-workflows/configuration-directory/), [whkd](https://github.com/LGUG2Z/whkd), [Tacky Borders](https://github.com/luke-you/tacky-borders), [YASB](https://github.com/amnweb/yasb/wiki/Configuration), [Windows Terminal](https://learn.microsoft.com/en-us/windows/terminal/install) and [WinGet](https://github.com/microsoft/winget-cli/blob/master/doc/Settings.md) documentation. Portable distributions and app command-line flags can override these defaults; use the explicit directory override to match the installation in use.

Windots' bat entry remains unmapped because its source is absent; the root bat resource supplies the configuration. The Alacritty mapping is defined but skipped while its optional source is absent. Clink links only its settings, known Lua files and theme directory, preserving profile history and any co-located executables. Windhawk exports are not a directly consumed application config file. Unix-only app resources retain their platform restrictions. Inventory does not imply every recorded file should be installed. The Windots catalogs are a separate nested repository and must travel with the parent change.

## State, publication and recovery

From Windows PowerShell 5.1 or PowerShell 7, use the [Windows color plugins](theme-plugins.md#windows-accent-and-explorer-background) to synchronize the system accent and an eligible Explorer backdrop independently. Both consume the published native palette.

Existing Windows state remains `%LOCALAPPDATA%/dots`, or `$XDG_STATE_HOME/dots` when set. There is no automatic migration to `dots/state`. Dots settings use the Windows profile in the checkout; `%APPDATA%/dots` (or explicit XDG) remains the legacy migration source and user-theme location. Application paths are resolved independently. Native Windows and WSL must use separate checkouts/state; no Windows/WSL path translation or cross-boundary links occur.

Links remain the default. The shared installer does not elevate, enable Developer Mode, silently copy or traverse unknown reparse points. The standalone bootstrap offers Developer Mode separately with explicit authorization and UAC; ordinary -Yes does not approve that setting. Missing link privileges fail during approved preparation before live replacement. File replacement, connectors and active theme pointers use retained journals; recovery and undo use `dots files history`, `recover` and `undo`. Modified generated commands and post-apply drift require review. Native Windows flushes files/journals, without claiming POSIX directory-fsync or power-loss guarantees.

Setup prepares inactive theme payloads and publishes them in its installation transaction. It does not run reload hooks or change wallpaper. Explicit theme publication uses native command manifests and the same transaction store. It refuses unfinished legacy Bash publication journals rather than guessing how to recover a different installation. Native wallpaper uses the Windows desktop API; explicit `--lock-screen` uses the supported 64-bit WinRT image API after a read-only capability check. Owned async projection tests pass; visible lock-screen acceptance remains pending. GTK/Qt hooks and tmux operations remain explicitly unavailable on native Windows. Local native `.ps1` theme hooks and the bundled Starship adapter use the plugin controls; downloaded themes remain inert data.

## Acceptance and remaining limits

The [parity plan](../plans/powershell-parity.md) records implementation and verification separately. Native Windows runtime evidence is required before upgrading support claims. In a disposable Windows account/checkout, run `python -B tools/test_native_cli.py` under both engines, and `python -B tools/test_native_git.py`. Set `DOTS_TEST_POWERSHELL=powershell` or `pwsh` to require that engine instead of allowing a skip.

Owner acceptance must exercise both real profiles, Unicode and quoted paths, denied link privileges, repeat setup/uninstall, occupied targets and retained backups, interrupted apply/recover, theme switching and undo, FZF previews/keybinds, Ctrl-C/Ctrl-Break, and 40/80/120-column light/dark terminal views. Check actual app config locations and wallpaper separately from fixtures. Linux and WSL likewise need native runtime/terminal evidence; Termux fixtures do not establish those platforms.

Native Git and theme panels share semantic/rendering primitives and await visual equivalence acceptance. The native publisher builds an isolated bat cache. Fresh PowerShell 5.1 and 7 sessions loaded the published Dots theme and rendered a G-code sample with ANSI syntax highlighting. The theme hook also exports `THEMEDIR` and `THEMESRC` for the active family. See [custom bat syntaxes](themes.md#custom-bat-syntaxes). Separate native Delta and eza rendering checks remain pending. The eza connector and renderer use the shared destination resolver and native transaction engine. Known-folder resolution uses the host profile and application environment/default paths.

Anodize user saves use the existing platform configuration adapter: XDG when
explicit, otherwise `~/.config/dots/themes` on POSIX and `%APPDATA%/dots/themes`
on Windows. `--builtin` and `promote` target the selected native checkout. Both
frontends share the authoring/picker controller and journal; Windows application
connector destinations are unchanged. Native PowerShell 5.1/7 FZF keyboard,
preview and interruption acceptance remains pending where engines are unavailable.

## Standalone weather

`bin/wttr.ps1` and `dots wttr` use the literal native argument bridge and shared Python 3.11+ weather controller; Bash is not required. It supports the same views/flags/progress/data, case-sensitive short aliases and theme-gradient help, stock request syntax and generated PowerShell completion as the Unix entry. Temperature/icon attributes, variable temperature bands and widget style directives use the shared renderer, and completion tooltips use case-sensitive stock metadata. Stock requests execute native `curl.exe` directly, bypassing the PowerShell `curl` alias; JSON-backed views do not require curl. Configuration maps to APPDATA/wttr (XDG override supported). For automatic weather, `dots location` discovers and caches the device city on demand. Explicit locations and configured defaults take precedence. `wttr browse` and `dots wttr browse` use the same session controls and cached previews in the native terminal, with an ordinary-report fallback when FZF/terminal support is missing. Both Windows PowerShell 5.1 and PowerShell 7 have been exercised with the same detected city through both weather entry points. Interactive browser and completion terminal acceptance are tracked separately. See [wttr](wttr.md).

Named `git submodule NAME ...` navigation and `git submodules info` use the same Python parser, inspection and static completion metadata as Bash. Publication delegates to the native Git controller; no Bash is required on Windows. Native PowerShell terminal acceptance for these additions remains pending.

Leaf publishes UI and shared bat syntax through the native Python transaction engine and is included in native setup. The separate [Leaf build](leaf-build.md) requires platform-native Rust compilation. Native Windows publication, undo, symlink privilege refusal and dark/light rendering acceptance remain pending.

`theme files` now uses the shared read-only inspector for list/info/show/path/check/browse and contextual file/app completion. It honors native state/config roots and existing publisher destination adapters; no Bash execution is needed for inspection or the native selector. Current source resolution is distinct from historical provenance. Windows PowerShell 5.1/7 runtime, native link/destination behavior and browser terminal acceptance remain pending where native engines are unavailable; shared controller tests do not establish those checks.

Theme-file directory previews, optional bat highlighting, spaced listings and `check --consumers` share the same Python implementation. Native bat rendering uses literal argv and bounded pipes, with no Bash or pager dependency. The native app path adapters and inherited environment scope remain explicit; actual Windows renderer/PowerShell terminal acceptance is pending.

## Platform profiles

The native controller exposes `profile` (including `list` and `check --all`), expanded `env`, and
`init --bootstrap powershell` through the same static metadata as Bash. The generated bootstrap remains available for existing callers.
A linked personal profile with a missing Python runtime and no usable cache can
launch `install.ps1 -RuntimeOnly` in a child process. This asks for permission
before installing Python and retries initialization once after success. It skips
Git, checkout acquisition and managed setup. Scripted and redirected sessions
never launch this repair.
PowerShell prepares a native environment adapter with Python on a cold load;
warm loads validate and apply it natively. No Bash invocation or Windows/WSL path
translation is introduced. The [focused verification record](../plans/powershell-dots-profiles.md) covers native startup on 5.1 and 7.
See [profiles](profiles.md).

The profile inspection and debug command families use the shared Python
controllers and metadata. Native startup emits opt-in source/phase events;
normal-profile tracing requires `--live`, while `--isolated` uses owned profile
paths. Job Object ownership and PowerShell 5.1/7 terminal acceptance are pending
on Windows. See [debugging](debug.md).

Wiki routes and associated Git operations use the shared controllers, including page completion, `--json`, `--no-wiki` and selected-content publication checks. Browser/editor launching uses native processes without Bash. Native Windows PowerShell 5.1/7 terminal and acquisition acceptance remain pending where that runtime is unavailable. See [wiki](wiki.md).


Detailed debug options share the common command metadata. Native changes use in-memory comparisons; registered script breakpoints supply line observations where available. PATH recording uses explicitly dot-sourced start/stop code and native breakpoint callbacks. Existing breakpoints prevent conflicting activation. No Bash dependency is introduced. Native Windows PowerShell 5.1/7 debugger, recording cleanup and terminal checks remain pending.

## Keybinding inspection

Yazi bundled defaults and the Codex CLI provider share the portable reader. Codex reads `CODEX_HOME/config.toml` or the native user home’s `.codex/config.toml`; Yazi retains its Windows `%APPDATA%/yazi/config` destination and supported overrides. App-specific queries avoid unrelated PSReadLine capture. The native controller supports all `dots keys` options and the category/app menus without Bash. Redirected, print and JSON modes retain their data/report behavior. Interactive integration adds an on-demand PSReadLine adapter that exports bound-handler names/descriptions as JSON. Existing user `dots` functions remain untouched. FZF runs in the ordinary terminal on native Windows; tmux is an explicit optional platform capability. Actual PowerShell 5.1/7 encoding, input and terminal acceptance remains pending when those engines are unavailable.

The source-pane tmux-to-Zsh socket bridge is a Termux/Linux/WSL ZLE adapter. Native
Windows keeps PSReadLine caller capture and explicitly configured-only Zsh
coverage; it does not connect to WSL sockets or require Bash/Zsh startup.

## Shared menu library

`menus.py` provides portable display records, inert JSON/plain views, ordinary terminal FZF selection and literal argument handoff. `dots_argv` selects the native Python frontend on Windows. Dots supplies the invoking PowerShell executable as the FZF process's `SHELL`, so previews work with paths containing spaces. `dots menu tmux sessions` has matching native dispatch, static help, flags and completion. Its native Windows execution returns status 2 with an unavailable diagnostic before probing tools. `dots menu` uses the same fixed registry and native frontend for available actions, with the tmux entry visibly unavailable; normal terminal FZF and existing PowerShell preview support apply. Tmux context is explicitly unavailable on native Windows, with no automatic WSL bridge or app-destination changes. The shared output reader uses optional native less or a read-only native FZF fallback, with the same menu navigation and command-status contract. The Git family and its preview/confirmation gate use the shared controller on both frontends. Fitted reader popups apply only to tmux; native Windows retains the ordinary terminal reader and existing Git controller. No Bash pager pipeline is required. Native PowerShell 5.1/7 checks cover file and glyph preview rendering, file preview cycling and Escape.

The native shell theme hook includes the shared [less override policy](shell-environment.md#global-less-colors). PowerShell on POSIX exports the themed standout/reset pair; native Windows less retains stock colors because its console renderer does not use termcap RGB overrides. No Windows application destinations or WSL bridge are added.

Anodize static help uses the core Python logo renderer with the [same LOGO1/LOGO2 contract](anodize.md#terminal-logo), including `--logo-layout=base`, without invoking Bash or the engine. Hint/info/accent logo gradients and complete selected-theme panels use the shared Python renderer. Preview/Extract use the shared reader; native PowerShell runtime/terminal acceptance remains pending on the Termux implementation host.

## Bundled applications

Use [`dots.ps1 git mux --plain`](git.md#git-status-for-tmux) for a compact
status in the current directory or `--json` for the complete snapshot.
The built-in controller needs local Git and Python. The optional
`dots.ps1 git it mux` route provides static help and completion on Windows.
The plugin and the tmux widget run on Termux, Linux and WSL.

`dots.ps1 blastoff ...` and `blastoff.ps1 ...` invoke the bundled Blastoff Python core. `dots.ps1 pkgs ...` and `pkgs.ps1 ...` use the shared package core and native WinGet community backend, with exact IDs, user scope by default and explicit machine scope. `install.ps1 -Packages FILE` restores reviewed packages before configuration writes; missing manager/module capabilities are reported, and module preparation follows the selected dependency policy. The native `pkgs` Config editor uses APPDATA (or explicit XDG_CONFIG_HOME). `git publish --update-packages` uses the same shared manifest snapshot workflow and available native WinGet inventory; it does not install packages. Native PowerShell 5.1/7 execution and real package-manager acceptance remain pending. No route invokes Bash or WSL. The existing JSON argument bridge preserves empty, quoted and Unicode arguments, and standalone wrappers return `$LASTEXITCODE`. Blastoff also receives its original native transport envelope for compatibility aliases, host validation and picker shell context. Dots completion registers both standalone names and their `.ps1` variants.

Combined setup installs the launchers in `~/.local/bin` through the shared installation receipt. Application configuration paths remain unchanged; see [bundled applications](bundled-applications.md). Native PowerShell 5.1/7 acceptance remains a named pending gate.

The [Codex attention bridge](themes.md#codex-attention-notifications) has no native Windows tmux or Android destination. Its setup helper refuses that platform explicitly; portable event/configuration tests may run with Python from PowerShell. WSL uses its own Linux configuration and state and must not reuse native Windows Codex files.

## Todo

Use `$env:EDITOR = 'nvim'` with `todo edit LABEL --field notes --editor` or
`todo note LABEL --editor`. On Windows, select a native executable such as
`nvim.exe` that waits for editing to finish. The [editor preference](configuration.md#todo-editing)
and field picker are shared with the other platforms.

`todo.ps1` forwards literal arguments directly to the shared standalone controller. `dots.ps1 todo` pins the Dots checkout; standalone invocation detects a project or uses global scope. Native completion preserves this distinction and reads labels, aliases, UUIDs and tags on demand. Quote explicit aliases that start with `@`, as in `todo show '@dead'`. Label assignment and review, alias editing, schema-2 goal JSON and the note append route use the same controller as Bash. The popup uses native terminal FZF and a PowerShell preview command, never Bash/WSL. The installer includes `todo.ps1`; skill links retain existing privilege/refusal rules. Native PowerShell 5.1/7 runtime, completion and terminal acceptance for todo is pending; Python bridge fixtures are separate evidence. See [todo](todo.md).

Todo planning shares `todo plan ID [--new] [--dry-run]`, brief export, completion and popup actions across Bash and native PowerShell. Termux uses the existing codex-termux runit connection; native Linux/WSL/Windows use native Codex daemon/proxy capabilities, with runtime acceptance pending outside the isolated Termux fixture. Windows uses the current terminal and native Set-Clipboard, with no tmux or WSL translation; app installation destinations are unchanged. See [Todo planning](todo.md#plan-a-goal-in-codex).

Generated profile paths are available as `$env:PROFILE`, `$env:PROFILEBIN`, canonical prefixes such as `$env:DOTSWINDOWS`, and configured aliases such as `$env:WINDOTSBIN`. Native hashtables use `$DotsProfile`, `$windows`, and `$windots`; the automatic `$PROFILE` variable is preserved. All definitions are compiled from the shared backend and validated before assignments. Termux tests cover generated adapter structure; actual PowerShell 5.1/7 reload and Windows filesystem acceptance remain pending.

## Core command update acceptance

Theme and profile use only singular first-party routes, including `profile list`
and `profile check --all`. Config uses the shared List/Get/Set browser and guided
empty get/set calls. File ID renames and optional combined mapping edits share
the Python registry/transaction implementation. Existing Windows app destinations
and the Windows/WSL state boundary remain unchanged. Native PowerShell 5.1/7
rename/recovery, menu, completion and terminal acceptance remain pending;
Termux and simulated Windows evidence are recorded in the [core plan](../plans/core-updates.md).

Use `dots.ps1 config list tmux colors icons` to select a single app from PowerShell. For a name shared with a category, use `dots.ps1 config list --app files settings --json`. The native controller returns the same app-scoped fields as Bash. [Config List examples](configuration.md#list-one-applications-configuration)

Use `dots.ps1 config list tmux colors icons --classic` to select the indented report for this invocation. The shared `config.list_view` preference defaults to `tree`. [List layouts](configuration.md#choose-the-list-layout)

## Existing-source registration acceptance

Native `dots.ps1 files add` shares existing-source and existing-link registration, `--target`, scan and picker behavior with Bash through the Python controller. Windows app destinations remain adapter-owned. Registration preserves correct pre-existing links; new symbolic links require native capability, and unsupported reparse points fail explicitly. No Bash/WSL bridge is used. Native PowerShell 5.1/7 execution and visual acceptance remains pending when those engines are unavailable; ordinary adoption capability limits remain as documented.

## Offline documentation topics

Native `dots.ps1 wiki search 'config precedence' --topics` and `dots.ps1 wiki browse --query 'nvim themes'` use the same current-source topic controller as Bash. They require no exported wiki checkout or WSL process. Static metadata provides matching flag completion; literal search and structured/raw output keep their existing contracts. Popup selection uses available native tools and the supported inline reader fallback.

Windows core setup does not install a POSIX man page. The wiki command reference and generated `man/dots.1` share the same public first-party metadata; the former is the native Windows reading surface. Shared-controller and adapter fixtures do not establish native PowerShell 5.1/7 keyboard or rendering acceptance, which remains a named pending check for this addition.

Config shared-default saves, explicit profile overrides, appearance import and layout migration use the same controller as Bash. Native pkgs/Weather/Codex configuration retains native ownership. Bak completion includes `bak`, `bak.ps1`, `dots-bak`, `dots-bak.ps1` and `dots.ps1 bak`; native 5.1/7 verification is pending where those engines are unavailable.
