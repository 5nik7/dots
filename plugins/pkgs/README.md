# pkgs 0.1.1

> **Bundled in Dots.** Use the [combined Dots installation](../../docs/bundled-applications.md) and the root `install.sh`/`uninstall.sh` (or PowerShell equivalents). This directory's public lifecycle scripts delegate to that installer. The standalone installation/release instructions and evidence below describe the imported release; they do not describe the current Dots lifecycle. Both `pkgs …` and `dots pkgs …` use this bundled application.

A fuzzy package browser and package-manager frontend for **Termux and Linux**.
Browse packages with fzf, inspect their metadata, and install or remove selections
through your chosen manager. Human-readable, colorized output is the default;
use `--json` for supported structured reports.

pkgs uses a Bash launcher and a Python standard-library core, with no pip
dependencies. On Termux APT it prefers installed `akg` by default.

[Quick start](#quick-start) · [Installation](#installation) ·
[Commands](#commands) · [Picker](#picker-and-preview) ·
[Managers](#supported-managers-and-scope) · [Completion](#completion) ·
[Configuration](#configuration) · [Troubleshooting](#troubleshooting) ·
[Upgrade and uninstall](#upgrade-and-uninstall) · [Validation](#validation-and-platform-limits)

## Quick start

Bundled shortcuts: `in` → install, `un` → uninstall, `up` → upgrade,
`xup` → export --update, `upls` → upgrade --list. `upgrade ls` is also read-only.
The update report shows current → candidate versions per manager, with skips and
query failures. `cleanup [FILE]` defaults to the current profile manifest and
requires preview, FZF selection and confirmation for eligible disabled pip source
installs. `cleanup --dry-run`/`--json` inspect only; `--yes` cannot bypass review.
See [package workflows](../../docs/packages.md) for scopes, queries and recipes.

See [Termux package frontend](../../docs/packages.md#termux-package-frontend) for scope and source rules. `dots config set pkgs.termux_frontend pkg` opts out. With akg selected, refresh, installs and unrestricted upgrades use akg. Community packages can run scripts. To choose a community candidate use `pkgs install akgur/NAME`. To exclude that catalog set `AKG_NO_AKGUR=1`. Named and filtered upgrades and removals use pkg. Automatic bulk upgrades on the pkg path keep `pkg --check-mirror upgrade --fix-missing -y`. Native errors retain their status.

When an APT upgrade fails on an unmet dependency, the compact result shows the package and its
required dependency alongside APT's repair hint when available.

Requirements: Bash 4+, Python 3.9+, and an installed supported package manager.
Interactive pickers also require fzf 0.48+. Native completions target Bash 4+,
Zsh 5.8+, and Fish 3.6+.

From the root of a checkout or extracted source directory:

```sh
./pkgs --help
./pkgs search editor
./pkgs install --query editor --dry-run
```

`search` opens a read-only picker; Enter prints details for your selections.
The install example lets you select packages and prints the planned transaction
without running it. Remove `--dry-run` when ready to install; accepting the picker
selection authorizes installation without an extra confirmation flag.

Use `./pkgs` to run this checkout directly. After installation, use `pkgs` when
the installation's `bin` directory is on PATH. Examples below use that installed
command; substitute `./pkgs` when working from the checkout.

## Installation

The installer does not fetch dependencies or install packages through a manager.
pkgs uses the first fzf on PATH, falling back to `~/.fzf/bin/fzf` for existing
source installations. `pkgs doctor` reports the resolved executable and version.

From the source directory, preview installation before applying it:

```sh
./install.sh --dry-run
./install.sh
```

The default application prefix is `~/.local`. Installation creates the command
at `~/.local/bin/pkgs`, the application under `~/.local/lib/pkgs`, and a man page
under `~/.local/share/man/man1`. It also installs completions for shells found on
PATH. **The installer does not add the command to PATH.** Ensure your shell
includes the chosen prefix's `bin` directory, or use the absolute launcher path.
Use `man pkgs` when your man-page search path includes the prefix's `share/man`.

All completion destinations are checked before installation. If a destination
cannot be determined reliably, installation stops with override instructions.
For Zsh, run the following from your actual Zsh session to supply its live
completion search path for these invocations:

```zsh
FPATH="$FPATH" ./install.sh --dry-run
FPATH="$FPATH" ./install.sh
```

You can choose completion directories explicitly or install the application
without completion setup:

```sh
# Termux example: use only if this directory is already in Zsh's fpath.
./install.sh --completion-dir "zsh=$PREFIX/share/zsh/site-functions"

# Application-only installation; --prefix can select another location.
./install.sh --prefix "$HOME/.local" --no-completions
```

Repeat `--completion-dir SHELL=DIR` for multiple shells. Bash and Zsh setup is
file-only: it adds no startup blocks, source statements, or completion search
paths. Fish uses a managed `conf.d` integration. Follow the printed one-time
activation instructions and the [shell setup guidance](#completion) below.

## Commands

| Command | Result |
|---|---|
| `pkgs` | Usage, without starting fzf |
| `pkgs help`, `pkgs -h`, `pkgs -H`, `pkgs --help` | Usage |
| `pkgs --version`, `pkgs -V` | Version |
| `pkgs install` | Multi-select installation picker |
| `pkgs install --query editor` | Search and pick |
| `pkgs install git ripgrep` | Install exactly those names |
| `pkgs uninstall` | Picker containing installed packages only |
| `pkgs uninstall git` | Remove an installed package |
| `pkgs remove git` | Alias for uninstall |
| `pkgs search editor` | Read-only picker; Enter shows details |
| `pkgs list` | Readable available/installed inventory |
| `pkgs list --installed` | Installed packages |
| `pkgs list --json` | Structured inventory |
| `pkgs info git` | Formatted package details |
| `pkgs upgrade` | Unattended upgrades across supported user-wide managers |
| `pkgs format [--manager NAME]` | Format stdin; `--raw` preserves bytes |
| `pkgs export [--output FILE]` | Export editable installed-package JSON |
| `pkgs export --update [--output FILE]` | Update a manifest without another approval flag, preserving edits and backups; default to the current profile root |
| `pkgs manifest FILE` | Inspect/validate without manager queries |
| `pkgs restore FILE` | Restore missing packages and requested pins |
| `pkgs refresh` | Refresh APT/DNF/XBPS repository metadata |
| `pkgs managers` | Detected managers, scope and catalog capabilities |
| `pkgs doctor` | Environment, Python, fzf, and completion diagnostics |
| `pkgs cache clear` | Clear pkgs catalogs only |

Options can go before or after the subcommand. Human-readable output is the
default. JSON is opt-in for `list`, `info`, `managers`, `doctor`, and
`completion SHELL status`, `manifest` and `restore`; export always emits JSON data.

**Exact names and queries are separate.** `install git` installs `git`;
`install --query git` opens a picker. Name arguments are validated and passed as
separate subprocess arguments, never interpolated into shell commands.
Ordinary name operands exclude URLs/local paths and arbitrary backend options; Go additionally supports module versions. Use manifest pins for exact versions and native policy recipes for custom flags/commands. The [current Dots package guide](../../docs/packages.md) defines these contracts; 0.1.1 remains the imported release identifier.

Transaction previews print the selected scope and commands. Install, upgrade and refresh
authorize execution without `--yes`, including without a controlling terminal,
and supply supported native confirmation flags automatically. For install,
supplying package names or accepting a picker selection authorizes those packages;
cancelling the picker installs nothing. Remove and restore still ask
`Proceed? [y/N]`; `--yes` approves these operations and supplies supported native
confirmation flags. Privilege checks, manager protections and custom recipe
behavior still apply. `--dry-run` prints the transaction
without running it, although preparation and previews may still query metadata.

On Linux and WSL, enter your password at sudo's own terminal prompt when a
system transaction requires it. Progress pauses for authentication. Detached
commands use noninteractive sudo and fail promptly if a password is required.

Human installs, removals and upgrades show one result per manager with transient progress, short
failure/warning details and a count of skipped packages. Full commands, routine
manager chatter and per-package skips are hidden; `--raw` streams them in full,
and `--dry-run` retains the full plan. Ordinary redirected output remains full.
Results follow process status, and prompts remain visible. The runner restores
child terminal settings before returning to the shell.
Successful installs and removals add one wrapping Installed/Removed field with
the requested package names. Failed, cancelled and empty plans omit that field;
already-satisfied installs may also succeed. Removals show manager, scope and
targets before the existing confirmation. This also covers `un` and `remove`.
Successful upgrades add an Updated field from bounded local before/after version
snapshots, omitting unchanged/skipped packages and newly added dependencies.
No changes reports Updated none; an inventory failure reports Updated unavailable
without blocking the transaction or changing its exit status. These reads apply
only to compact upgrades. The skipped suffix uses the theme's muted foreground.
Manager labels default to bold theme `accent` and package names to bold theme `bright_magenta` across package views. Customize them through `colors.pkgs.manager` and `colors.pkgs.package`.
Compact npm output hides deprecations and the two routine force/allow-scripts
notices described in [package output](../../docs/packages.md#output). Compact uv-tool upgrades also hide the hardlink-to-copy performance notice. Other warnings/errors
remain visible; raw and ordinary redirected output retain all notices.
Ordinary pip upgrades run per package, continue after failures and report Failed
targets alongside verified Updated names. Package recipes stop on their own
failure; manager hooks and replacement recipes retain their boundaries. Failed
commands' errors take priority over earlier successful-command diagnostics. Native
dependency-conflict blocks become one notice to run `python -m pip check`;
installed dependencies are not repaired automatically. Automatic Termux pip and uv-tool upgrades
use compatible wheels (`--only-binary=:all:` and `--no-build` respectively), while
explicit native build/binary controls, targets and recipes retain native behavior.
uv keeps its saved tool settings; unavailable compatible resolutions remain failures.
Automatic gem upgrades skip the RubyGems self-update when the selected installation disables it, as APT-packaged RubyGems can. Eligible gems still upgrade. Use `--dry-run` to see the reason, or set `pkgs.upgrade.gem_system` to false to turn off the built-in self-update. See [upgrade scope and overrides](../../docs/packages.md#upgrade-and-scope).
On Termux, successful self-updates omit
Bundler's private-file readability notices from the compact summary. Use
`--raw` to see the native warnings.
Compact global npm installs/upgrades offer default-no approval for blocked scripts,
one exact installed package/version at a time. Approval uses a temporary
name-specific allow flag with an exact rebuild target; --yes never supplies it,
and no npm policy is saved. Verified script runs are remembered only for unchanged
installed trees; changed versions/files or reinstalls require review again.
Receipts are saved after the full successful review/rebuild batch, so later nested dependency builds do not invalidate a parent's newly saved receipt.
Unverified scripts without a terminal or declined approval remain blocked.
Project/custom-scope and raw commands retain native instructions. See
[script approval](../../docs/packages.md#blocked-npm-install-scripts).
Installs show the current package when known, with `Installing` as the fallback
stage; individual package result rows do not accumulate. This also applies to
`in`, `dots pkgs` and accepted install-picker selections.
Pip progress includes the package, native download bytes (pip 25.1+), build stages
and elapsed silence after 15 seconds without output. Silence does not end a build.
Global npm upgrades use targeted installs so unrelated platform-specific aliases
do not block ordinary packages; project upgrades retain native update semantics.
Automatic unnamed global upgrades query the wanted version of each eligible
direct package. When npm lists several dependents, the update report and
automatic upgrade use the direct dependency record. Failed version queries stop
default installation. Explicit targets and custom recipes retain their execution
semantics. See [upgrade scope](../../docs/packages.md#upgrade-and-scope).
Compact npm progress shows metadata, fetched packages and install-script stages,
plus elapsed silence. Native logging flags/environment override its info default;
registry URLs and script commands stay out of the progress line.
Go uses native `go install PACKAGE@latest` for tools with newer module versions,
leaving current/newer builds alone. It shows the binary being installed even while
Go is silent. Dry-run checks versions without installing; explicit replacement
recipes retain their behavior. The helper is never selected automatically.

In terminals and Dots menu readers at least 30 columns wide, help and upgrade output start with the five-line PKGS wordmark. This includes subcommand help, `up --dry-run`, `upls`, `upgrade ls` and `upgrade --list`. The wordmark uses the theme's `cyan` color and appears in plain text when colors are off. Narrower views, ordinary redirects, `--raw` and JSON omit it.

Terminal help uses [configurable Dots syntax roles](../../docs/presentation.md#help-syntax-and-tagline). Operation previews use the shared Dots layout and colors,
with wrapped plain output when color is disabled. Formatted APT output omits
the exact unstable-CLI advisory; other warnings remain visible and `--raw`
retains all bytes. Slow exports report their current manager on terminal stderr
while stdout remains JSON. Python roots are filtered before batched APT
ownership queries. See [package output and export](../../docs/packages.md#output).

`pkgs up` and `dots pkgs up` use the shared `cli.progress` preference, defaulting
to `both`. The two live rows refit to the terminal width when you rotate the
phone. They follow the latest result in direct Termux. In tmux, a temporary floating
pane shows progress at the bottom of the report when available. Configured
progress and package colors apply to the live rows. Completed summaries stay in normal scrollback.
An overall bar tracks equal manager shares and their preparation,
execution and finalization steps. It shows tenths of a percent and advances as
APT processes packages, direct pacman transactions move between packages, and
Go checks tools for updates. A second row shows the current step, spinner
and measured download/transaction progress. The overall row has only a full-width
bar and percentage; the current row uses a bare count such as `1/2`. Bars expand
to the available width and have configurable glyphs and colors; transient activity
truncates first. See [progress appearance](../../docs/configuration.md#progress-appearance). Downloads never complete an enclosing
opaque command, and progress does not estimate time remaining. Final results
determine success. Export counts inspected managers. Raw, JSON, dry-run and
ordinary redirected output remain free of animation.
Use `dots config set cli.progress bar` or `none` to select bars alone or
disable progress; `spinner` and `both` are also available.

## Picker and preview

The FZF install picker (`install`, `in`) opens with the preview visible and installed packages hidden, including in bundled fuzzy package completion. Press Ctrl-X to hide the preview or Alt-I to show installed packages. Use `pkgs in --installed` to open an installed-only picker. Native Windows offers a show/hide action in its Gum or numbered install selector. Exact-name installs bypass the picker.

Type `git` or run `pkgs search git` to favor package names while keeping description matches available. FZF 0.60+ gives extra weight to names and prefixes for simple package queries. Older versions and non-extended mode favor earlier matches on ties. See [package picker rows](../../docs/packages.md#package-picker-rows).

Search and install with installed packages visible show rows such as `ripgrep · [i] · Fast text search`. The uninstall picker (`uninstall`, `un`, `remove`) lists only installed packages and shows `ripgrep · Fast text search`. Both layouts show `[e]` when cached external evidence is available. Descriptions default to the theme's `light_foreground` through `colors.pkgs.picker.description.fg`. Middle dots and shortcut hints use `colors.pkgs.muted`, which defaults to the theme's muted foreground. Missing fields and their separators disappear, so a row can consist of just the package name. The preview shows version and repository details.

| Key | Action |
|---|---|
| Tab / Shift-Tab | Toggle selection and move down/up |
| Enter | Accept selected packages, or the highlighted package |
| Ctrl-X | Hide/show preview |
| Alt-I | Hide/show manager-installed packages |
| Alt-O | Open the highlighted package's HTTP(S) homepage |
| Esc / Ctrl-C | Cancel without changing packages |

The preview appears below the results and shows available versions, description,
manager/scope, external commands, package details, and links. Text wraps to the
preview width; absent fields are omitted and terminal control characters are
stripped from metadata. Registry previews may fetch metadata.

Package previews have a sharp border in the theme's `lighter_background` color. If that color is unavailable, the border inherits its color from FZF. Install shows the preview even when your shell hides it by default. Other package pickers inherit FZF's preview visibility.

Use `--preview 'right:55%:wrap'` for a wide terminal or `--preview 'bottom:hidden:55%:wrap'` to start hidden. The `--preview` (`-p`) layout takes precedence over the `preview` setting in `config.json`. Both can override the default visibility and border style. The preview does not require bat or change `BAT_THEME`.

The `list`, `managers` and `doctor` reports use [Dots presentation](../../docs/presentation.md#application-reports) in terminals and popup readers. They share semantic headings/statuses, wrapped resource paths and independent `DOTS_ICONS` settings; doctor expands nested FZF/completion details into sections. Report color precedence is explicit `--color`, then `DOTS_COLOR`, then this application's configured `color`, then `auto`. Ordinary redirected formats and JSON remain unchanged. Package subprocesses use styled streams in terminals/menu readers, raw bytes on ordinary redirection, and explicit `--raw` passthrough; see [output](../../docs/packages.md#output).

`--color auto` respects `NO_COLOR`; `--color never` disables pkgs colors;
`--color always` explicitly enables them. Other FZF colors and compatible
`FZF_DEFAULT_OPTS` / `FZF_DEFAULT_OPTS_FILE` preferences remain inherited.
pkgs controls the picker layout, selection keys, preview, and returned records;
see [troubleshooting](#troubleshooting) for incompatible defaults.

URLs open only when you press Alt-O. In Termux, pkgs prefers `termux-open-url`,
then `termux-open`; elsewhere it uses an available platform URL handler.
The URL is passed as a single argument, and results or errors appear in the
preview. A missing homepage produces a notice.

### Markers and external commands

| Marker | Meaning |
|---|---|
| `[i]` | Installed in the selected manager and scope |
| `[e]` | Related executable found outside the selected system database's ownership |
| `[i][e]` | Installed package plus an unowned executable copy |
| No marker | No applicable marker for this picker view |

Installed state is read fresh. External-command checks happen lazily in previews,
without scanning ownership for the entire catalog. Initial rows and `list` use
valid cached evidence; new evidence appears in the preview and on later picker
opens. The preview checks for current external evidence even when the row has no marker.

For example, pkgs can detect `~/.fzf/bin/fzf` even when APT does not own it.
The preview identifies paths, ownership, and whether an association comes from
a known mapping such as `ripgrep` → `rg` or a same-name candidate. Same-name
matches do not prove package identity, and failed ownership queries do not
produce external markers.

This is a best-effort check for system-manager inventories, not a complete
inventory of source builds, aliases, functions, libraries, or containers.
**Uninstall candidates always come from the selected manager's installed
database.** Detecting a source-built executable never makes it a removal target.

## Supported managers and scope

| Manager | Inventory/search | Scope and transactions |
|---|---|---|
| APT | Local apt-cache or Termux akg indexes and dpkg status | System, sudo when non-root outside Termux |
| pacman | Local synchronized database | System; sudo when non-root outside Termux |
| paru / yay | Repo catalog; queried AUR search | Helper handles privileges |
| DNF 4/5 | Cached repoquery + rpm | System; sudo when non-root outside Termux |
| XBPS | Local repository metadata + installed database | System; sudo when non-root outside Termux |
| npm | Explicit registry search + cached candidates | Current project unless `--global` |
| uv-tool | Exact PyPI name lookup + cached candidates | uv isolated tool environments |
| pip | Exact PyPI name lookup + cached candidates | Python interpreter running pkgs |
| gem | Explicit remote search + cached candidates | Active RubyGems environment; user scope in bulk upgrades |
| go | Installed binary build metadata | GOBIN/first GOPATH bin; install/upgrade, no registry search or removal |

Termux is detected before Linux distribution detection. Its configured package
backend, official setup helper, and database paths are checked. The selected frontend
uses the matching repository metadata and shared installed state. No sudo is added in
Termux. Pacman-backed pkg gets `--noconfirm`, not APT's `-y`, when requested.
Termux's native pkg removal can remove dependencies; read the transaction
summary produced by your installed backend.

Outside Termux, ID and ID_LIKE in /etc/os-release select the default and the
required tools are verified. APT, Arch derivatives, Fedora/RHEL derivatives,
and Void are supported. Explicit `--manager` overrides detection. On Arch with
a query, auto selection prefers paru then yay when present. Pick
`--manager pacman` to keep the operation in official repositories.

```sh
pkgs install --manager npm --global --query typescript
pkgs uninstall --manager npm --global
pkgs install --manager uv-tool ruff
pkgs install --manager pip --query requests
pkgs list --manager pip --installed
pkgs install --manager gem --query rake
```

There is no full-registry listing for npm, RubyGems, or PyPI. Start with
`--query`, or pass exact names. Python queries are exact-name metadata lookups,
not a replacement for the retired pip search service. The resulting candidates
are cached for subsequent pickers/completion. AUR searches also need a query;
without one, previously cached candidates or repository packages are shown.

System catalogs use local metadata. Refresh repository metadata first if it
is absent. DNF 4 may require its repoquery plugin. Use `pkgs upgrade` with
pacman rather than refreshing its sync database separately. Bulk pip upgrades
require ownership evidence; pkgs does not bypass externally managed Python protections or use
sudo for language managers. Activating a venv changes the Python resolved by
the launcher, and therefore the pip environment. Check `pkgs doctor`.

## Completion

`pkgs <Tab>` completes commands and options. `pkgs install <Tab>` offers available
candidates; `pkgs uninstall <Tab>` offers only installed packages. Selecting
packages inserts quoted names and excludes names already entered.
**Completion never runs package transactions or registry searches.** Candidates
come from local catalogs and caches; previews inside a fuzzy picker may fetch
registry metadata, and Alt-O opens a URL only on your keypress.

Zsh labels commands, options and values separately, so Dots completion colors
apply to standalone `pkgs` as well as `dots pkgs`. Package names and descriptions
remain literal; the display adapter owns colors. Ordinary completion records
retain their undecorated format, including in Bash and Fish.

### Bash

```bash
pkgs completion bash install
pkgs completion bash status
```

Bash uses an explicit `--directory DIR`, the recorded destination, or an installed
bash-completion loader's user autoload convention:
`$BASH_COMPLETION_USER_DIR/completions`, otherwise
`${XDG_DATA_HOME:-$HOME/.local/share}/bash-completion/completions`.
Multiple user directories are checked in order. Without a recognized loader,
automatic setup fails; an explicit directory permits file-only installation
with an activation warning.

With bash-completion loaded, a new session can autoload the file. To register it
in the current session, source the completion file at the printed destination.
Finding a loader does not prove the current shell has loaded it. pkgs uses a
command-specific completion function and preserves global Readline bindings.

### Zsh

Run from your Zsh session:

```zsh
FPATH="$FPATH" pkgs completion zsh install
FPATH="$FPATH" pkgs completion zsh status
```

Zsh chooses an explicit `--directory DIR`, its recorded managed destination, or
the first writable absolute directory in caller-supplied `FPATH`. An earlier
conflicting `_pkgs` is reported. No inactive fallback directory is assumed.
pkgs cannot inspect its parent shell's live arrays and does not launch
interactive shells or source startup files to guess them.

Verify that the destination is in `$fpath`, then use your normal completion
reload or run this once in the current shell:

```zsh
autoload -Uz compinit
compinit
autoload -Uz _pkgs
compdef _pkgs pkgs
```

With fzf-tab, pkgs supplies native descriptions and leaves that plugin's preview
and keys under your control. Without fzf-tab, package completion invokes the
bundled fzf picker directly. The bundled preview and Alt-O binding apply to that
picker, not to fzf-tab's own UI.

### Fish

```fish
pkgs completion fish install
pkgs completion fish status
```

Follow the printed activation instructions. With the default configuration
location, run `source ~/.config/fish/conf.d/pkgs.fish`, then return to the prompt;
adjust the path when using `XDG_CONFIG_HOME`.

Fish installs a Tab dispatcher for pkgs and retains the previous binding's
commands for other input. Integration is reapplied at the next prompt after
sourcing. Rebinding keys later requires `__pkgs_bind_tab` again.

### Completion management and preferences

```sh
pkgs completion bash                 # Print the generated script
pkgs completion zsh update           # Update the recorded destination
pkgs completion zsh status --json
pkgs completion zsh uninstall
```

Shell names are case-insensitive, and `completion ZSH --install` is an alias
for `completion zsh install`. The completion command accepts `--directory DIR`;
the main installer accepts repeatable `--completion-dir SHELL=DIR` overrides.
Status separates file content/version, destination discovery, loader evidence,
and activation. A child process cannot verify or activate its parent's live
completion state.

Managed paths and hashes are recorded in
`${XDG_STATE_HOME:-$HOME/.local/state}/pkgs/completions.json`. Retain that state
location when changing data/configuration directories so update and uninstall
can find earlier destinations. Repeated completion installation makes no content
changes or extra backups when current. Foreign files, edited completions, and
completion symlinks are not overwritten.

Set `PKGS_FUZZY_TAB=0` to use native completion only:

```sh
export PKGS_FUZZY_TAB=0               # Bash or Zsh
```

For Fish, use `set -gx PKGS_FUZZY_TAB 0`; an existing dispatcher falls back to its
prior binding. Native candidate generation has a 1.5-second local-query budget.
Failed or slow queries return no candidates and a nonzero helper status;
`PKGS_DEBUG=1` adds stderr diagnostics. Uninstall completion never falls back
to stale candidates.

## Configuration

The native JSON also owns `upgrade.managers`, `output` and `policies`. The Dots
Config CLI/popup edits these controls with guards and undo. See [configuration and
recipes](../../docs/packages.md#configuration-and-recipes) and `config.example.json`.


Optional file: `${XDG_CONFIG_HOME:-$HOME/.config}/pkgs/config.json`.
Copy [config.example.json](config.example.json) there and edit it. There are no
mandatory config files.

```json
{
  "manager": "auto",
  "preview": "bottom:55%:wrap",
  "color": "auto",
  "cache_seconds": 300,
  "external_detection": true,
  "commands": {"fzf": ["fzf"], "ripgrep": ["rg"]}
}
```

Command mappings merge with defaults. CLI flags override configuration. Cached
catalogs live in `${XDG_CACHE_HOME:-$HOME/.cache}/pkgs`; installed state is read
fresh, and attempted transactions invalidate that scope's catalog and external
evidence. `external_detection: false` disables optional evidence checks.

## Troubleshooting

| Symptom | What to check |
|---|---|
| `pkgs` is missing or runs an older copy | Run `./pkgs doctor` from the checkout. In Zsh, use `whence -a pkgs fzf`; in Bash, use `type -a pkgs fzf`; in Fish, use `type -a pkgs fzf`. Check the chosen prefix's `bin` directory on PATH. |
| Completion file exists but Tab does not work | Run `pkgs completion SHELL status` with your shell name to inspect the destination and activation evidence. Follow the shell-specific setup above; file installation alone does not activate a running shell. |
| fzf reports an error or behaves unexpectedly | Inspect `FZF_DEFAULT_OPTS` and `FZF_DEFAULT_OPTS_FILE`. Output-transforming options such as `--accept-nth`, `--print`, and `--filter` are rejected; custom accept/reload bindings are incompatible. |
| Catalogs are missing or queries fail | Run `pkgs managers` and `pkgs doctor`. Check local repository metadata and registry connectivity where applicable; use the selected manager's supported refresh/upgrade flow. |
| Preparation or previews are slow | Run `pkgs --debug install --dry-run` for phase timings on stderr. Query failures are reported separately from empty results and cancellation. |

To isolate fzf defaults for one invocation from Bash or Zsh:

```sh
env -u FZF_DEFAULT_OPTS -u FZF_DEFAULT_OPTS_FILE ./pkgs install --query fzf --dry-run --debug
```

Preparation has a 45-second read-only query budget, previews five seconds, and
ownership queries at most three seconds within the preview budget. Slow
foreground work prints a delayed stderr progress notice. Interactive package
transactions retain their native prompts and have no artificial timeout.
Picker helpers run in a controlled noninteractive Bash child without sourcing
your interactive startup configuration.

See [testing and device acceptance](docs/TESTING.md) for detailed diagnostics
and isolated checks.

## Upgrade and uninstall

From a newer source checkout or extracted release, run `./install.sh` with
the same prefix and any required completion context or overrides. Completion
content updates along with the application. Previous installations are kept beside
`lib/pkgs` as timestamped backups; remove those backups manually when no longer
needed. Startup backups are also retained for recovery.

When upgrading from 0.1.0, exact generated Bash/Zsh startup blocks are removed
with backups of the resolved startup-file targets. Symlinks, permissions, and
surrounding bytes are preserved. Edited, duplicate, or malformed blocks require
manual review and prevent that shell's migration. Only exact known legacy
completion files are retired after their replacements are published; unrelated
files are retained with notices. Migration respects `ZDOTDIR` and recorded
paths. Fish retains its managed startup block and binding behavior.

```sh
./uninstall.sh --dry-run
./uninstall.sh
# Supply the same --prefix used for installation when nondefault.
```

Uninstall removes only the managed application, its links and tracked shell
integration. User configuration, caches, and backups are retained. Reload your
shell afterward. `--no-completions` also applies to uninstall if you deliberately
want to retain shell integration for another installation.

## Validation and platform limits

Run the automated suite and shell syntax checks from the source directory:

```sh
python3 -m unittest discover -s tests -v
bash -n pkgs install.sh uninstall.sh completions/pkgs.bash
zsh -n completions/pkgs.zsh
fish -n completions/pkgs.fish
```

Tests mock package-manager transactions and install/reinstall/uninstall the
application only in temporary locations. They cover backend behavior,
completion, migration, and paths containing spaces. Real-fzf PTY tests use
fixture package metadata and skip when fzf is unavailable.

The checked-in [0.1.1 validation record](docs/VALIDATION.json), dated
**2026-10-13**, reports 85 passing tests on native Android/Termux with Python
3.14, Bash 5.3.20, Zsh 5.9.2, Fish 4.9.3, and source-built fzf 0.74.5.
It records shell syntax and isolated completion checks, real-fzf PTY behavior,
and separate read-only Termux APT queries. No host package transactions ran.
These are historical results, not a claim that every environment is tested.

Live Zsh/fzf-tab configuration, Fish interactive bindings, URL handlers, older
fzf binaries, and other Linux devices still need acceptance testing. Fixture
coverage is not real-device coverage. Native Windows/PowerShell and Homebrew
adapters are outside this release.

See [testing and device acceptance](docs/TESTING.md) for procedures,
[backend references](docs/SOURCES.md) for sources, and the
[changelog](CHANGELOG.md) for release changes. The [man page](docs/pkgs.1)
provides the command reference.

## Dots native Windows adapter

The bundled Dots revision adds WinGet community workflows through Microsoft.WinGet.Client, exact IDs, `--scope user|machine`, export/restore and exact pins. User scope is the default. Native pickers use shared Gum or numbered selection; PowerShell completion is supplied by Dots. See [current package contracts](../../docs/packages.md#native-windows-winget); older standalone release/platform records above are historical. Native Windows runtime acceptance is pending.
