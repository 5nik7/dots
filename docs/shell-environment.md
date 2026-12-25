# Dots shell environment

`THEME` is the stable active theme directory (`dots/current/theme` in the native state store). Read the family from `DOTS_THEME_FAMILY`, the flavor from `FLAVOR`, and the complete selection from `DOTS_THEME_ID`. Shell reload can read older published snapshots.

Nu and Xonsh completion use the private shared Python completion bridge, including
standalone application names and generated theme aliases. They resolve state
through the shared platform roots, not a hard-coded POSIX path, and do not launch
Bash on Windows. Zsh source discovery and human Unicode output retain literal
paths under both C and UTF-8 locales. Native Nu/Xonsh engine acceptance remains
pending where those optional shells are absent; bridge fixtures alone do not
establish interactive insertion behavior. See the
[current parity evidence](../plans/overkill-parity.md).

`dots init [bash|zsh|fish|nu|xonsh|powershell]` emits a hook for **Dots integration
only**. The adapters under `lib/dots/shell/` own settings, derived paths, theme
variables, Dots completions and prompt refresh. The linked rc files under `shells/` activate personal aliases, prompts, plugins
and optional tools together with profile overrides in
`profiles/<id>/shells/<shell>/local.<ext>`. Shared application and editor defaults
belong to the environment registry. An explicit hook in another rc loads only Dots.

## Review Zsh history

On Termux, Linux and WSL, start with a private summary of `~/.zsh_history`.

```bash
dots zsh history
dots zsh history --ignore-trailing-whitespace
dots zsh history clean
```

The first two commands only count entries. `clean` opens the reviewer, also
available from **Dots menu → Cleanup → review Zsh history**. Use
`dots zsh history clean --ignore-trailing-whitespace` to apply the optional
comparison during review. This option groups single-line commands differing
only in final spaces or tabs, skipping a potentially escaped ending.
The last matching entry stays exactly as stored, including any spaces.

Dots reads whole multiline commands and Zsh's own byte escapes. It ignores
timestamp and duration headers when comparing commands, keeps the last copy
in file order and preserves the original bytes of retained records. The
reviewer also preselects blank and control-only records, embedded ESC, invisible
formatting characters, Unicode whitespace, and entries consisting of punctuation,
symbols or private-use glyphs. **Review the selections.** A punctuation alias
such as `..`, a nonbreaking space in a quoted string or a joiner in an emoji
can be intentional. Other embedded controls, paste markers, unusual punctuation
and standalone Unicode text are suggestions for manual review. Dots never runs
the commands or tries to infer whether they succeeded.

| In the masked picker | Action |
| --- | --- |
| Type a reason or record number | Filter the candidates |
| Tab | Toggle the current record |
| Ctrl-G | Toggle every record with the current reason, including hidden matches |
| Ctrl-R | Reveal one escaped command on the terminal until Enter |
| Enter | Review the total before a separate confirmation |
| Esc or Ctrl-C | Cancel without changing history |

Without FZF, type a record number to toggle it, `g duplicate` to toggle a
listed reason, `r 42` to reveal record 42, Enter to review or `q` to cancel.
Reveal needs a full-screen terminal. It may expose secrets to someone watching
or recording the terminal. Selection alone never confirms a write.

Keep other Zsh panes idle during cleanup and recovery. If another shell
writes during review, start again. Reopen existing shells afterward to drop
their old in-memory entries. A private backup contains **all** original commands
in plaintext, including removed entries. It stays in the Dots state directory.

```bash
dots zsh history backups
dots zsh history undo ID
dots zsh history recover ID
```

Substitute the full transaction ID. Use `undo` for completed changes and
`recover` for interrupted changes. Run recovery from Bash with Zsh idle
so the recovery command itself cannot change the Zsh file. Recovery checks
the entire file for drift. Undo preserves complete later appends
when the same file still begins with the exact cleaned bytes. A rewrite,
truncation or damaged backup can prevent undo. See [history safeguards](safety.md#zsh-history).

The Dots Zsh defaults share history across shells and omit older duplicates
on automatic rewrites. Explicit review remains useful between rewrites.
No hook filters commands as you type. Deja and other suggestion databases
are independent of this file.

## Understand environment variables

Start with `dots env` for managed settings, application environment, PATH contributions and hook provenance. `dots profile` identifies the active platform/profile, `dots profile layers` explains inheritance, and `dots profile env` includes generated path namespaces. Use `dots config explain KEY` for a saved preference's source and activation rule.

There are three distinct kinds of values: startup settings such as `DOTS_INIT_THEME`, application declarations such as `environment.EDITOR`, and generated paths such as `DOTS`, `PROFILEBIN` and `DOTSWSLBIN`. Generated paths are derived outputs rather than independent preferences. Native Bash/Zsh maps, Fish variables, Nushell records, Xonsh dictionaries and PowerShell objects expose the same underlying paths through each shell's syntax.

Use `dots debug path` for PATH diagnosis and `dots debug startup --shell zsh --isolated` for a safe startup trace. Live tracing and current-shell PATH recording require explicit invocation. See [configuration](configuration.md) for editing and [debugging](debug.md) for evidence and recording limits.

Personal interactive startup removes duplicate PATH entries and entries that do not point to directories after the profile hooks have run. See [PATH cleanup at startup](shell-init.md#path-cleanup-at-startup).

Personal Bash/Zsh startup appends `${XDG_DATA_HOME:-$HOME/.local/share}/gem/ruby/4.0.0/bin` through the existing shared `extpath` helper. It adds only an existing directory, preserves earlier command precedence and avoids duplicates on reload. This explicit Ruby 4.0 path requires updating if Ruby changes its user-directory version; startup does not invoke Ruby to discover it. Open a new shell or use your normal reload command after editing the source. Other shell adapters and native Windows destinations are unchanged.

## Starship configuration

The six shell adapters retain an explicit `STARSHIP_CONFIG`. The standalone Windows Clink integration also recognizes and clears its old Dots-generated locations. Starship otherwise discovers `~/.config/starship.toml`, including on Windows. Blastoff setup links the active file to the selected saved theme. The default saved theme is `config/blastoff/themes/dots.toml` in the checkout. The Termux Files mapping also exposes this theme at `${CONFIG}/starship.toml`. [Starship and Blastoff installation](installation.md)

The bundled prompt groups `git_branch`, `git_commit`, `git_status`, `git_metrics` and `git_state` behind `${custom.tmux}` on Unix and `${custom.tmux_windows}` on Windows. A nonempty `TMUX` hides the whole group and skips its child Git renderer; unset or empty `TMUX` shows it normally. This condition does not query the tmux server or depend on Gitmux. Existing Git module settings and the selected palette control its appearance, with one trailing separator when the group is populated and no padding when it is empty.

Custom module formats cannot expand built-in modules directly, so the wrappers call `starship module vcs` with a Git-only module list. This requires Starship's `vcs` module, verified locally with 1.27.0. The Unix wrapper uses `sh`; the Windows wrapper uses native Windows PowerShell without profiles and with UTF-8 output. The child clears `STARSHIP_SHELL` so the parent handles prompt escaping once; custom-output escaping stays enabled. Native Windows PowerShell 5.1/7 checks for tmux visibility, Unicode, colors and prompt escaping remain pending; Termux rendering fixtures do not establish native Windows acceptance.

## Settings

Use `dots config set NAME VALUE` to save Dots settings in `default/config.json`. Add `--profile windows` to edit `profiles/windows/config.json` or `--profile windows@work` to save into the [named override](profiles.md#named-overrides) after creating it. `DOTS_PROFILE` identifies the detected layers' current profile. `DOTS_PROFILE_OVERRIDE` names the selected override when one is active. Open a new shell after changing the selection. Native Windows resolves its own profile and state; shared preferences contain portable values. See [profile configuration](profiles.md#profile-configuration) for editing, inheritance and migration.

```sh
dots config set DOTS_THEME_DEFAULT catppuccin-mocha
dots config set DOTS_INIT_THEME 1
dots config set DOTS_INIT_ALIASES 0 --profile termux
dots config set DOTS_TERMUX_AUTOSTART 0
dots config set DOTS_ZSH_SUGGESTIONS autosuggestions
```

Settings are literal data. Explicit nonempty environment overrides win, followed by profile settings (most specific layer first), legacy `config.env`, then built-in defaults. An explicit absolute `DOTS_CONFIG_FILE` selects the legacy-format settings file instead of profile settings. Legacy files use `KEY=VALUE`, optional matching single/double quotes, blank lines and whole-line comments; expansion, shell commands, unknown keys and duplicates are rejected. Missing files supply no overrides. Initialization never creates configuration. Invalid settings preserve the previous resolved options. Defaults are not exported into the override namespace, so reinitialization can see saved edits. Native startup bundles include profile settings with the existing manifest invalidation checks and retain Python-free warm Bash/Zsh/Fish startup.

Settings are defined in [settings.tsv](../lib/dots/shell/settings.tsv).
Boolean options use `0` or `1`. The integration switches default to `1`.
`DOTS_INIT_ALIASES` controls Dots shortcuts without changing personal aliases,
the CLI or generated theme commands. In Bash and Zsh the `.ln` shortcut also
requires `DOTS_INIT_COMMANDS=1`. See [Dots shortcuts](shared-shells.md#dots-shortcuts)
for reload behavior and native examples.
The fallback theme is `catppuccin-mocha`. DOTS_COLOR and DOTS_ICONS accept
`auto`, `always`, or `never` and default to `auto`. The personal Termux hook
defaults on; the personal Zsh suggestions setting defaults to `deja` and also
accepts `autosuggestions` or `none`. Initializing Dots alone does not activate
those personal integrations.

Settings apply when initialization runs again, including a new shell or the
repository's `rl` helper when enabled. Theme changes follow published state at the next prompt
when enabled. No settings watcher, background service, theme-directory scan or
palette calculation runs on ordinary prompts. Shell/plugin activation preferences
may still require a new shell.

## Completion appearance

The PowerShell **Tab** and **Alt+F** picker uses the configured command, option, value, candidate, separator and description styles. File and directory matches read the active `LS_COLORS`. Typing filters on candidate names while descriptions remain visible. Open a fresh PowerShell session to pick up changed completion style settings. [PowerShell profile](shell-init.md#powershell-profile)

Repository Zsh startup colors Dots completion labels by type: commands, options
and values. Descriptions and separators have separate styles; unknown types use
neutral text. File candidates retain `LS_COLORS`. FZF-tab keeps these colors on
the selected row, while native Zsh uses group-aware list colors when FZF-tab is
absent or disabled.

Styling applies to `dots`, its subcommands/delegated providers and its first-party
standalone completions: Anodize, Blastoff, pkgs, wttr and names registered through
the Dots provider, including aliases and generated theme shortcuts. Git and
unrelated commands retain their native completion colors and search behavior.
Ownership comes from Zsh's existing completion registrations; ordinary native
tags alone do not opt another project into Dots styling.

Inside Dots FZF-tab menus, typing normally searches candidate names, flags,
values and filenames. Descriptions stay visible. For example, `theme` at
`dots <Tab>` matches the command name and skips `blastoff`'s description.
[Weather icon and color keys](wttr.md#shell-completion) also match their
condition names, so `sunny` finds `icons["113"]`. The configured glyph and its
color appear alongside the condition. Only the key is inserted. Search works
the same with coloring or icons disabled.

For [Todo goal selectors](todo.md#choosing-a-label), search the title or
label in the Tab picker. The grouped rows show the goal status. Choosing one
inserts only the selector, including after `--parent=`.

Initially, group headings use their group's semantic style. `<` and `>` switch
groups: the selected group's heading becomes bold cyan, and other headings keep
their type colors. Moving between rows does not change the active group heading.
Unknown/mixed groups use neutral text. Hidden or brief headings retain candidate
types and group identity.

The command line has a separate owner: Fast Syntax Highlighting (FSH). Dots
registers known literal route words such as `git` and `status` in `dots git status`
with FSH's existing `subcommand` theme style. It preserves quoting, operators,
operands and custom chroma callbacks. Recognition uses exact executable paths
without running commands or scanning catalogs while typing. Intermediate words
such as `migrate` in `dots files migrate apps` receive the style when the full
executable path resolves; unknown or unresolved prefixes retain ordinary FSH
handling. This also works
without published theme artifacts or with `DOTS_INIT_THEME=0`.
Typing `dots git<Tab>` normally inserts a space because `git` is already a
complete unique match; a second Tab opens its subcommands. The input style comes
from the FSH theme, while the preferences below control completion lists.

`completion.enabled` defaults to `true`. The existing Config browser exposes
`colors.completion.{candidate,command,option,value,branch,tag,remote,description,heading,separator}`
with foreground, background and text attributes. Command/option/value defaults
are blue/yellow/green. `heading` controls the active group (cyan and bold by
default); inactive headings reuse their candidate type style. Branch/tag/remote
roles remain available for those semantic types inside owned completions; they
do not override standalone Git. Other roles reference the shared foreground and
muted styles. Shared/profile precedence and `unset` work like other appearance
preferences.

```sh
dots config browse --query completion
dots config set colors.completion.command.fg cyan
dots config set colors.completion.description.italic true
dots config set completion.enabled false
dots config unset colors.completion.command.fg
```

After initially loading the adapter in a new shell (or explicitly using `rl`),
saved preferences and published palette changes refresh at the next prompt or
Tab completion. A completion-only preference save does not publish
a theme or reload another application. `--no-refresh` still saves preferences
that the next-prompt reader can observe. The reader checks bounded metadata with
Zsh builtins; unchanged prompts spawn no completion-preference process. Changed
inputs resolve once, and failed preference reads retain the last good styles
until another input change. Missing palette snapshots use terminal color names.

Automatic color honors `NO_COLOR`, `TERM=dumb` and the terminal destination.
`DOTS_COLOR=always` forces color and `DOTS_COLOR=never` disables it.
`completion.enabled=false` restores native decoration, including file colors;
name-only searching continues. Display controls are escaped; accepting a result
still uses the original literal word and native quoting.

The Dots-owned adapter checks FZF-tab's capture/list/reload interface before wrapping it;
unknown interfaces retain native plugin behavior. It does not edit the installed
plugin. Known Zinit lazy-loading wrappers are materialized without executing
their helpers before checking that interface. A Dots-owned reload wrapper styles
the active heading after native group filtering. Group switching, selection,
temporary-file ownership and preview identities remain with FZF-tab.
Other shells keep their existing completion interfaces and display behavior;
native Windows has no new display consumer or application destination. See
[verification and platform limits](testing.md#shell-completion-colors).

For development, the [completion checks](testing.md#shell-completion-colors)
enumerate the Dots command catalog and inventory associated projects under
`~/repos`. These are explicit checks, never shell startup scans. New routes use
their existing metadata; new CLI projects require an identified completion owner
and verification command. The shared preferences above remain the single place
to choose colors for Dots-owned providers.

## Variables and diagnostics

DOTS is the selected checkout. [paths.tsv](../lib/dots/shell/paths.tsv) defines
the common path exports and shortcut keys for every native adapter. DOTBIN, DOTSCRIPTS, DOTFILES, DOTSHHHH, SHELLS,
ZSH, PWSH and the theme command paths are derived from it. DOTCONFIG remains a
compatibility alias of DOTFILES. These runtime paths are not config options.
`dot` provides named paths including root, bin, scripts, files/configs, secrets,
shells, themes, config and state; its theme entry follows the selected theme.

| Shell | Paths | Color formats |
| --- | --- | --- |
| Bash | `${dot[root]}` | `${blue[hex]}` |
| Zsh | `$dot[root]` | `$blue[hex]` |
| Fish | `$dot_root` | `$dots_color_blue_hex` |
| Nushell | `$env.dot.root` | `$env.dots_colors.blue.hex` |
| Xonsh | `dot['root']` | `blue['hex']` |
| PowerShell | `$dot.root` | `$dots_colors.blue.hex` |

All six adapters consume the [theme format keys](themes.md#color-formats-and-exports).
For example, a blue background is `${blue[bg]}` in Bash, `$blue[bg]` in Zsh,
`$dots_color_blue_bg` in Fish, `$env.dots_colors.blue.bg` in Nushell,
`blue['bg']` in Xonsh and `$dots_colors.blue.bg` in PowerShell. Generated data
stores the actual ESC byte in `fg` and `bg` and printable backslashes in `24`
and `8`. Existing published data keeps its keys until the next authorized
theme refresh or selection.

Native palette and semantic-role maps remain available. Named color shortcuts
are optional; stale Dots-owned colors are removed when a new palette loads.
`esc` and `ESC` each contain the single escape character (byte `0x1B`, written as `$'\033'` in Bash/Zsh). `rst` and `RST` contain `ESC[0m` to reset SGR colors and attributes. These values are available in interactive initialization even when themes or named color shortcuts are disabled. They use shell variables in Bash, Zsh, Fish, Xonsh and PowerShell, and `$env.esc`/`$env.ESC` and `$env.rst`/`$env.RST` in Nushell. PowerShell's case-insensitive variable names make each lowercase/uppercase pair the same variable.

Shell maps/records are native runtime
values, not portable exported arrays. Child processes use scalar exports or CLI
queries. The old 256-entry COLOR/FG/BG maps are no longer allocated at startup;
their explicit utility functions remain callable for compatibility.

```sh
dots env                         # resolved Dots values and provenance
dots env DOTS_THEME_DEFAULT      # one undecorated value
dots env --json                  # versioned values/source records
theme current                   # selected full theme ID
theme color blue hex            # selected resolved palette value
```

`dots env` reports configuration and published state, not arbitrary variables in
the parent shell. It does not enumerate the whole environment, read secrets, or
pretend to inspect parent-local arrays. JSON has `version: 1` and a `values`
object whose entries contain `value` and `source` strings.

Interactive Zsh registers both `CLICOLOR` and `ZSHCOMP` under `shells/zsh/interactive.zsh` in `dots env --json`.

In a terminal, `dots env` groups the current theme, settings and paths with shared
Dots colors. Boolean settings retain `0`/`1` alongside disabled/enabled labels;
each value includes its source. Short rows align, while long values and narrow
terminals use stacked fields and wrapped complete paths. Human path fields abbreviate
the home directory as `~` and its descendants as `~/…` (using native separators on
Windows); unrelated path prefixes remain absolute. Display-only control
characters are escaped. Non-ASCII widths are conservatively budgeted without a
new runtime dependency; byte-oriented locales may show escaped Unicode.

Use `dots --color=none env` for the same human layout without styling, or
`dots --color=always env` to force colored human output when redirected. Automatic
color honors `NO_COLOR` and the destination terminal. An ordinary unforced pipe
retains the original `NAME=value [source]` lines. Scalar and JSON queries bypass
all decoration and preserve their exact values. The view uses the terminal palette
and does not load a theme or change shell settings.

## Theme state and native adapters

Selection precedence is DOTS_THEME_SELECTION, the published generation, then
DOTS_THEME_DEFAULT. Selection changes remain journaled; changing themes does not
rewrite config.env. Repository `.default`/`.theme` files and `$HOME/.theme` are
no longer selection inputs. The approved legacy repository files have been removed;
`$HOME/.theme` is left untouched. See the [cleanup record](../plans/shell-environment.md#approved-cleanup).

Publication includes `shell.tsv`, a data-only snapshot of identity, native colors,
roles and color formats. Fish, Nushell, Xonsh and PowerShell read this snapshot;
Bash/Zsh retain their generated sourceable initialization and FSH/Gum integration.
All adapters read the published `ls_colors` artifact alongside their palette.
Vivid runs during publication rather than shell startup for new generations. After upgrading from an older generation, run `theme refresh` to
publish the new snapshot. Missing or malformed snapshots retain previous colors;
a fresh native shell remains usable without theme colors until publication.

Native Windows PowerShell initialization needs no Bash. Profile environment preparation uses Python on a cold load; warm loads use the prepared native adapter.
The [native PowerShell adapter](powershell.md) now provides the CLI and Windows theme publication through Python; warm initialization uses native prepared code and never translates WSL paths.
PowerShell completion uses native readers without Bash. Native
PowerShell and the normal Xonsh launcher must be verified where those runtimes
are available; Termux evidence does not establish Windows support.

## Verification

`python3 -B tools/test_shell_environment.py -v` uses temporary home, config,
state and cache roots and sources only the public library adapters. It checks
literal settings, reload failure, diagnostics, native palette data and the
integration-only boundary. Existing shell-init, theme publication, dispatcher
and completion tests cover their respective contracts. Run focused cases
sequentially on Termux rather than concurrent full suites.

The personal PowerShell profile defaults `BLASTOFF_HOME` to `DOTCONFIG/blastoff` when unset. This is a personal tool setting, outside the shared Dots settings schema; an explicit override is preserved. Starship and Blastoff continue to honor `STARSHIP_CONFIG`. See [PowerShell startup](shell-init.md#powershell-profile).

## Shared profile environment

Application defaults now live in `lib/dots/shell/environment.json`, overlaid by
active literal profile definitions. `dots env` includes these defaults and
exported hook evidence, with private-value redaction. See the authoritative
[profile/environment contract](profiles.md).

## Retired Ruby environment

`DOTRUBY` and `RUBYCOMP` are removed from the environment registry and completion. Initialization/reload unsets inherited values and removes their provenance records. Profile definitions cannot redeclare them. Only the obsolete `ruby/completion` entry under the current checkout, previous `DOTS_PROFILE_CHECKOUT`, or default `~/dots` is removed from PATH, including a trailing slash. Unrelated Ruby paths remain. This applies to Bash, Zsh, Fish, PowerShell, Nushell and Xonsh adapters; a child CLI cannot alter an already-running parent shell. Open a new shell or reload Dots initialization to apply the cleanup. `config/ruby` is independent and remains supported.

## Global less mouse support

The shared application environment defaults `LESS` to `--mouse`, enabling mouse clicking and vertical scrolling in ordinary less readers. Bash, Zsh, Fish, Nushell, Xonsh and PowerShell receive this through the existing environment adapters. Initialization and reload prepend `--mouse` to inherited options when no `--mouse` or `--MOUSE` option is present, preserving options such as batpipe's `-R` and custom prompts. Repeated initialization does not duplicate the mouse option. A different profile declaration for `LESS` uses ordinary environment precedence instead of this mouse default. Dots popup readers already pass `--mouse` directly.

The managed `dots:less` resource links [config/less/lesskey](../config/less/lesskey) to `${XDG_CONFIG_HOME:-$HOME/.config}/lesskey` on Termux/Linux/WSL and `${HOME}/_lesskey` on native Windows. Install this resource with `dots files link dots:less` (or `dots.ps1 files link dots:less`). It belongs to the file catalog, outside generated theme snapshots. Less 702+ reads it whenever a reader opens, so mouse support also works with stale tmux environments or launchers that do not initialize Dots. No shell or tmux restart is needed after linking; reopen the reader.

The lesskey file adds a space after inherited `LESS` options so a final long flag such as `--mouse` ends cleanly. It then adds ` to terminate a possible string argument before setting `--emouse=vmove,click`. If a final prompt, search pattern or filename needs exact trailing whitespace, end it with ` in `LESS` itself. This explicit setting avoids the less 702+ behavior where repeated `--mouse` options toggle mouse reporting off. Reverse scrolling from `--MOUSE` remains effective. The installed file enables vertical scrolling, dragging and clicks even when an inherited environment disables them; pass `less --emouse=- FILE` for a per-command opt-out. An explicit `LESSKEYIN` or `LESSNOCONFIG` can bypass the managed file. Dots popup readers keep their isolated configuration and explicit mouse option. The syntax and version boundary follow the upstream [lesskey manual](https://github.com/gwsw/less/blob/master/lesskey.nro.VER) and [less 702 release notes](https://greenwoodsoftware.com/less/news.702.html).

Earlier less versions ignore the guarded setting and retain the shared shell default; open a new shell or reload Dots initialization (`rl` in the personal Zsh configuration), then reopen less. Mouse interaction requires a less build and terminal that support mouse reporting; it was verified locally with Termux less 710. Native Linux/WSL and Windows terminal acceptance remains pending.

## Global less colors

Dots styles less's standout text with the current theme's `foreground` on `lighter_background`, at normal weight. This includes the bottom-left prompt, ordinary search highlights and messages using that style. The standard `LESS_TERMCAP_so` and `LESS_TERMCAP_se` exports apply to less and child programs using it; prompt wording, pager selection, `LESSOPEN` and other options remain under their existing owners. The shared `LESS` default is described above. Explicit less color options can override terminal capabilities.

Bash, Zsh, Fish, Nushell and Xonsh update these exports at initialization and existing theme-refresh boundaries. The PowerShell adapter supplies the same behavior on POSIX. No less invocation or new external process runs on an ordinary prompt. Shell snapshots retain the needed colors even with `DOTS_INIT_COLORS=0`; older snapshots without `lighter_background` use the normal theme background. Missing or invalid colors retain an existing valid style; a fresh shell keeps stock styling.

Explicit `LESS_TERMCAP_so`/`LESS_TERMCAP_se` values, including empty values, and the corresponding `LESS_TERMINFO_smso`/`LESS_TERMINFO_rmso` overrides take precedence. Dots exports the internal `_DOTS_LESS_STYLE` ownership marker so nested shells can refresh inherited Dots colors. A changed pair is treated as user-owned and left intact. `DOTS_COLOR=never`, automatic mode with nonempty `NO_COLOR` or a dumb terminal, and `DOTS_INIT_THEME=0` remove only the Dots-owned pair. `DOTS_COLOR=always` takes precedence over `NO_COLOR`. Reload shell configuration after changing these controls.

Dots popup readers resolve the same colors from the current published palette before opening less, including background tmux launches with an older environment. They retain explicit overrides and their existing secure reader configuration. Reopen the popup to see current colors; for ordinary commands, start a new shell or use the shell's existing reload command (`rl` in the personal Zsh configuration). Already running readers retain their launch environment.

Exact RGB styling requires a termcap-based less and a truecolor terminal, supported locally on Termux and applicable to Linux/WSL. Native Windows less uses a console rendering path without the equivalent RGB terminal override; it retains stock colors. The native PowerShell implementation does not invoke Bash or WSL. No application destinations, system-wide files or package settings change.

## Shared tool paths

Bash, Zsh, Fish, Nushell, Xonsh and PowerShell add the existing mise user shims directory during environment initialization. This makes mise-managed commands available to scripts as well as interactive shells. Checkout and profile commands take priority, followed by mise shims and then inherited tools. Full interactive mise activation can put the selected tool version ahead of its shim.

Dots uses `MISE_SHIMS_DIR` first, then a literal global mise `[settings]` value for `shims_dir`, then `MISE_DATA_DIR/shims`. The default is `mise/shims` under `XDG_DATA_HOME`, normally `~/.local/share/mise/shims` on Termux, Linux and WSL or `%LOCALAPPDATA%\mise\shims` on Windows. Python 3.11+ reads global mise configuration with its standard TOML parser. On Python 3.9 or 3.10, set `MISE_SHIMS_DIR` explicitly if the interpreter lacks a TOML reader. Open a fresh Dots shell after installing your first mise tool. Use `Get-Command <tool>` in PowerShell or `command -v <tool>` in Bash and Zsh to see which executable wins.

The backend checks the current environment for existing Go, Cargo and Bun bin directories (including a custom `BUN_INSTALL`), `~/bin`, `~/.local/bin`, FZF, .NET tools and the supported Ruby gem bin directory. It preserves inherited entry order and removes duplicate additions across native adapters. A profile can still set `GOBIN` or `CARGO_HOME` to its own location. Environment inspection reports the corresponding tool paths through `dots env`. [Interactive tool hooks and profile overrides](shell-init.md#installed-startup-and-first-use)

## Generated profile namespaces

`profile_environment.py` owns `DOTFONTS` (`<checkout>/fonts`), `PROFILE*`, every `DOTS<PROFILE>*` prefix, optional aliases and native profile maps. `PROFILE` selects the active leaf; `SHELLS` and `DOCS` retain shared meanings. Standard directory values remain available when absent, and other visible immediate directories add keys. No inactive paths enter PATH. Profile application templates can reference these generated names but cannot define them. See [names, maps, aliases and compatibility](profiles.md#generated-profile-paths).

Bash/Zsh and Fish/PowerShell caches include all profile manifests and shallow directory inventories. Successful reloads replace generated maps and remove stale aliases; failed preparation retains the prior environment. Nu and Xonsh use the same model as inert data. PowerShell keeps its built-in `$PROFILE`, using `$env:PROFILE` for the scalar and `$DotsProfile` for the map.
