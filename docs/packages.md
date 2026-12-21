# Package workflows

`pkgs` and `dots pkgs` share the bundled core on Termux, Linux, WSL and native Windows.
Windows defaults to WinGet and also supports explicit npm, uv-tool, pip, gem and
Go managers when their native runtimes are available. Dots never launches WSL.
Known npm/RubyGems script launchers run through native Node/Ruby with literal
argument arrays; unknown batch or PowerShell shims are refused. Pip uses the
executing Python interpreter. POSIX system managers remain unavailable natively.
Fixtures verify transport and scope; installing/upgrading real host packages
requires its own acceptance. An unavailable ownership provider cannot authorize
source cleanup, and filesystem undo cannot remove installed packages.

## Upgrade and scope

Short commands share the same options and safety rules:

| Alias | Command |
| --- | --- |
| `in` | `install` |
| `un` | `uninstall` |
| `up` | `upgrade` |
| `xup` | `export --update` |
| `upls` | `upgrade --list` |

```sh
pkgs upgrade --dry-run
pkgs upgrade
pkgs upgrade --manager npm --global
pkgs upgrade --manager apt ripgrep
pkgs upls
pkgs upgrade ls --manager npm --global
pkgs upgrade --list --json
```

`upgrade ls`, `upgrade --list` and `upls` list available upgrades without
installing or running recipes. They use the same automatic manager scopes and
skip/source/ownership exclusions as bulk upgrade; explicit managers retain their
normal scope. The compact report groups names and current → candidate versions
under each manager, with skip counts and separate query failures. `--list NAME`
filters installed names. To upgrade a package literally named `ls`, use
`pkgs upgrade --manager MANAGER -- ls`.

System queries use existing indexes: APT's upgradable list, Arch's `-Qu`, DNF's
cache-only repoquery and XBPS's read-only `-un` simulation. Language queries use
native npm outdated, pip list --outdated, uv tool list --outdated, gem outdated and
Go module-version queries. These can contact registries and update their metadata
caches, but never install packages or edit project manifests. uv requires a
version supporting `tool list --outdated`; unsupported flags/query failures remain
errors while independent managers continue. Native candidates are informational:
holds, dependency resolution, uv tool constraints and custom recipes can change
what an actual upgrade does. npm reports its `wanted` version, not an unrelated
latest release outside the project's range. Go reads module identity from build
metadata and queries outside the project with automatic toolchain downloads off.
Native query contracts: [npm outdated](https://docs.npmjs.com/cli/v12/commands/npm-outdated/),
[uv tool list](https://docs.astral.sh/uv/reference/cli/#uv-tool-list) and
[XBPS dry-run format](https://man.voidlinux.org/xbps-install.1).

Bare `upgrade` authorizes supported user-wide updates without another pkgs prompt, including without a controlling terminal. It selects one system database, global npm, uv tools, pip-owned base-interpreter distributions, user RubyGems and Go tools. Arch prefers the configured available helper, otherwise paru, yay or pacman, and deduplicates that database. Active Python virtual environments and Bundler projects exclude those languages from automatic selection. pip ownership requires `pip inspect` and a system ownership check when that database is available; unknown/system-owned/source installs are skipped. User RubyGems excludes default and system gems. Language inventories do not discover arbitrary project directories.

Explicit `--manager` restricts the operation; named operands retain selected scope. Explicit npm defaults to the current project unless `--global` is used; explicit pip uses pkgs' interpreter and gem uses its active environment. The configured `upgrade.managers` list restricts automatic selection. System operations precede language operations, preserving order within each group.

### Termux package frontend

`pkgs` and `dots pkgs` use the active Termux package database. With APT, the default `auto` prefers an executable [akg](https://github.com/lev73748/akg) on PATH and falls back to `pkg` when absent. `pkgs doctor` shows the frontend. The picker header, package details, live progress and compact results show `akg (apt)` when using akg. The manager stays `apt` in commands, policies, JSON and manifests. Pacman, Linux, WSL and Windows keep their existing routes.

```sh
dots config get pkgs.termux_frontend
dots config set pkgs.termux_frontend pkg
dots config unset pkgs.termux_frontend
pkgs up --manager apt --dry-run
```

Set `akg` to require it for supported operations. A missing required executable produces an error. The next invocation reads the setting. Neither setting installs a package manager. A failed transaction is never retried through another frontend.

| Operation with akg selected | Native behavior |
| --- | --- |
| `pkgs refresh` | `akg update` refreshes akg's own indexes |
| `pkgs install NAME` | `akg install -y NAME` |
| Unrestricted APT upgrade | `akg upgrade -y` includes its own refresh |
| Named or policy-filtered upgrade | `pkg install --only-upgrade` with the eligible names |
| Uninstall | `pkg uninstall` with the normal approval step |

The split protects the requested scope. [akg's upgrade](https://github.com/lev73748/akg/blob/main/src/main.rs) ignores names and its removal command also removes unused dependencies. Active dpkg holds and APT-specific recipe flags keep affected transactions on the APT path. Explicit replacements own their own commands. A scoped upgrade skips installed AKGUR packages and reports them. For a named target it suggests `akg install akgur/NAME` so you can review it separately.

**Community packages can run scripts.** Native akg includes AKGUR. An authorized install or upgrade passes `-y`, which also accepts [akg's script prompt](https://github.com/lev73748/akg/blob/main/src/install.rs#L892-L915). Set `AKG_NO_AKGUR=1` in the environment to exclude that catalog. A bare name normally prefers Termux. Pickers show the repository and qualify community entries as `akgur/NAME`. Use `pkgs install akgur/NAME` to choose one explicitly. Dots checks the local record and refuses conflicting installed origins or two sources for the same target. Use the bare dpkg name for removal.

Search, info, unrestricted `upls` and [akg completion](shell-init.md#termux-akg-completion) use local metadata under `$PREFIX/var/lib/akg`. Run `pkgs refresh` with akg selected to populate missing indexes. Scoped upgrade listings use APT's own upgradable list. Dry-run prints the commands without invoking akg. Installed versions and origins come from dpkg. A Termux APT export keeps `akgur/NAME` through restore. Review conflicting origins before updating a manifest or restoring it. Exact ordinary pins use APT. An AKGUR pin must match the local candidate and cannot require a downgrade.

### Termux pkg mirror checks

When the frontend is `pkg`, automatic APT upgrades use `pkg --check-mirror upgrade --fix-missing -y`. The active database comes from `TERMUX_APP_PACKAGE_MANAGER`, the official helper or local database evidence. A conflicting bulk choice is refused. The native command checks the configured mirror group, selects an available mirror, refreshes indexes and runs its full upgrade. Forced checks can add time and do not benchmark the fastest mirror. `TERMUX_PKG_NO_MIRROR_SELECT` retains its native meaning.

`--fix-missing` allows unavailable archives to be held back; it does not repair missing repository files or guarantee that dependency resolution succeeds. Native errors retain their status. This applies to bare `up` and unnamed `up --manager apt`, including automatic policy-selected targets. When policies split native commands, only the first forces mirror checking. Named upgrades, hooks and replacement recipes retain their existing behavior. Native flags can be overridden through existing recipe flags, for example `--no-fix-missing`. If pkg is absent, the existing direct APT fallback receives `--fix-missing` without claiming mirror selection. Linux/WSL APT is unchanged. Termux pacman retains `pkg upgrade --noconfirm`, without APT-only flags or a standalone database refresh.

Compact Termux APT progress shows `Checking mirrors`, `Updating repositories`, then the normal upgrade/download/install stages as native events arrive. Routine mirror URLs, probe results and index chatter stay hidden; genuine prompts and bounded errors remain visible. `--raw` and ordinary redirected output retain native details, and dry-run only prints planned commands. Updated names still require an observed installed-version change.

When an APT upgrade fails on an unmet dependency, the compact result shows the package, its
required dependency and APT's repair hint when available. If the previous upgrade
failed while unpacking a package, check APT's transaction log for the original
dpkg error before applying the hint. A file already owned by another installed
package can block the same repair. On Termux, the log is
`$PREFIX/var/log/apt/term.log`.

Selected global npm upgrades use `npm install --global -- NAME ...`. This updates
the selected packages without `npm update --global` rechecking unrelated installed
platform-specific aliases, such as Codex's Linux ARM64 companion on Android.
Project-scoped upgrades still use `npm update`. Skip policies and replacement
recipes keep their behavior; ordinary npm batches do not receive `--force`.

Automatic unnamed global npm upgrades first query eligible ordinary targets with bounded `npm outdated --json --global -- NAME ...`, then install only packages whose native wanted version differs from the installed version. Already-current packages are not reinstalled, preserving their script receipts. This applies to bare `up` and unnamed `up --manager npm --global`, including dry-run's read-only checks. Failed queries stop that manager's default installation rather than becoming empty success. Explicit named upgrades and project operations retain their behavior. A nonempty manager upgrade recipe bypasses filtering; per-package recipes and pins stay outside the ordinary query and retain their configured execution.

Native `npm outdated` can report the same package once per dependent. `pkgs up`
and `pkgs upls` use the wanted version for the directly installed package in
the selected scope. Entries reported only for
nested dependencies are omitted. If the ordinary report leaves the direct
dependency unclear, pkgs requests npm's detailed report for the affected names.
With older npm versions, pkgs can consult the locally installed dependency tree
to identify the direct record. Ambiguous or malformed records fail the npm query.

On Linux and WSL, non-root APT, pacman, DNF and XBPS transactions run through sudo. If authentication is required, type the password at sudo's terminal prompt. Progress pauses for authentication and can resume when the package manager reports activity. Arch helpers paru and yay handle their own elevation and can prompt more than once, so progress stays paused while the helper runs. Without a controlling terminal, pkgs invokes sudo with `-n`: an authorized command can run, and a password requirement fails promptly. Termux runs its package manager directly.

Native noninteractive flags are supplied where supported. An authentication denial or another manager failure gives the bulk upgrade a nonzero result, and independent managers continue. Ctrl-C stops the run. Ordinary pip upgrades run one selected package at a time and continue after a failed package; the failure stops that package's remaining recipe. Manager before-hooks must succeed before any packages run, and manager after-hooks run only after full success. A manager-level replacement recipe remains one atomic command sequence, stopping at its first failure. Other managers retain their stop-on-failure recipe behavior. Completed package effects remain; there is no Dots package rollback. Separate pip commands resolve dependencies separately; skip policies are direct-target exclusions, not dependency holds.

Automatic Termux pip upgrades add `--only-binary=:all:` so pip resolves compatible
prebuilt wheels instead of starting native source builds. If a newer release needs
an unavailable binary dependency, pip can retain the compatible installed version;
it is not reported as updated. This covers bare `up` and an unnamed
`up --manager pip`. Named targets, replacement recipes, explicit binary-format
recipe flags and `PIP_NO_BINARY`/`PIP_ONLY_BINARY` retain deliberate native behavior.
Other resolution/network failures remain failures. `upls` lists registry candidates,
which may be newer than the compatible version selected during installation.

Automatic unnamed Termux uv tool upgrades similarly add `--no-build`. uv can retain a compatible installed dependency set when newer native dependencies have no usable wheel, while still accepting compatible newer releases. This covers bare `up` and unnamed `up --manager uv-tool`. Named targets, replacement recipes, explicit build/binary recipe flags and `UV_NO_BUILD`/`UV_NO_BUILD_PACKAGE`/`UV_NO_BINARY`/`UV_NO_BINARY_PACKAGE` override this default. uv retains native tool settings, including local wheel locations and build policy, in each tool receipt; a named pkgs operation does not erase settings already saved by uv. Cached built wheels remain usable. Impossible resolutions and network failures remain nonzero; pkgs does not retry a failed source build or pretend it upgraded. Linux, WSL and native Windows arguments are unchanged. See [uv build policy](https://docs.astral.sh/uv/reference/settings/#no-build) and [saved tool settings](https://docs.astral.sh/uv/concepts/tools/#upgrading-tools).

For an unnamed gem upgrade, pkgs checks whether the selected RubyGems installation disables self-updates. An APT-packaged RubyGems can declare that restriction. In that case pkgs leaves RubyGems upgrades to APT and continues with eligible gems. With an empty gem inventory, the gem row reads `unchanged · 1 skipped`. Use `pkgs up --manager gem --dry-run` to see the reason, “This RubyGems installation disables self-updates.” A run with `--raw` also prints the reason.

Otherwise pkgs runs `gem update --system --no-document` after ordinary gem updates and before manager after-hooks, even with an empty inventory. An inconclusive check leaves the decision to the native command. A failed command retains its exit status. A verified version change appears as `RubyGems` in the Updated field. Set `pkgs.upgrade.gem_system` to false to turn off the built-in step. Named gem upgrades and manager replacement recipes keep their own scope.

On Termux, RubyGems may warn that bundled source files are “not world-readable”
when the installation uses owner-private permissions. A successful built-in
self-update omits these notices from the compact summary and its diagnostic
count. A failed self-update retains bounded warning context. Use `pkgs up --raw`
to see the full native output. The files keep their permissions.

`pkgs refresh` also authorizes its repository metadata refresh without an extra flag or controlling terminal. It supports APT, DNF and XBPS; Arch still requires `upgrade` to synchronize and upgrade together.

An APT “File has unexpected size / Mirror sync in progress” failure means the
downloaded index disagrees with the repository metadata. Compact output identifies
the mirror-sync failure and suggests retrying `pkgs refresh` later, then upgrade.
The command retains the failing exit status and does not disable integrity checks
or silently change repositories. `--raw` retains the full URL and native details.

`pkgs install NAME ...` authorizes installation without `--yes`, including without a controlling terminal. When names are omitted, accepting the install-picker selection authorizes those packages; cancelling installs nothing. Install, upgrade and refresh supply supported native confirmation flags automatically (for example, Termux APT uses `pkg install -y bun`). Native privilege checks, manager protections and custom recipe behavior still apply. Uninstall and restore retain approval prompts; `--yes` approves their intentional noninteractive execution. Dry-run prints plans/skips and executes no mutation commands or recipe hooks, although local inventory queries still run. The upgrade and restore menus review the preview and require an explicit **Run** choice.

## Blocked npm install scripts

After a successful compact global npm install or upgrade, pkgs offers a separate default-no prompt for each package whose install scripts npm reported as blocked. It shows the exact installed package/version, verifies its installed metadata before review and again after approval, then runs `npm rebuild --global --loglevel=info --allow-scripts=NAME -- NAME@VERSION`. The permission applies only to that invocation; the exact rebuild operand selects the reviewed version. This uses npm's [global allow-scripts mechanism](https://docs.npmjs.com/cli/v11/commands/npm-rebuild/). Global inventories can omit the provenance npm needs for version-pinned allow rules, so the permission uses the name while the rebuild target stays exact.

Accepting runs that package's scripts; declining or EOF leaves them blocked and lets other managers continue. `--yes` does not answer this separate prompt. Successful script execution is reported only when npm confirms it; a failed or unconfirmed rebuild keeps a nonzero result. The prompt never saves a user/project approval policy, enables every script or retries a failed package install. Metadata or installed-file drift during review aborts approval. Review rows show package identities, without printing the script commands from npm's warning block.

The prompt requires a terminal and recognized native global install/update commands. Without a terminal, unverified scripts remain blocked and are listed in the compact result. Raw output, ordinary redirects and dry-run never open this prompt. Project installs and recipes with custom prefixes/configuration retain npm's native instructions; use `npm install-scripts ls` / `npm install-scripts approve NAME` within the project when a persistent project policy is intended. Setup/manifest restoration retains its separate execution path.

After verified success, pkgs can remember the installed version, metadata and file
identities. An unchanged installation is shown as `Scripts current` without another
prompt or rebuild. New versions, same-version reinstalls, edited files or missing
build outputs invalidate that evidence. Existing installations with no pkgs receipt
need one reviewed run; package presence alone does not prove scripts ran. Declined,
failed or unconfirmed scripts are never remembered as successful. Large or unstable
trees that cannot be checked within the bounded walk remain eligible for review.
Receipts are finalized only after the whole review/rebuild loop succeeds, with reviewed metadata rechecked and final build outputs included. A later nested dependency rebuild therefore does not invalidate a parent receipt just saved in the same batch. Failed or interrupted batches save no new receipts; declining one package still allows receipts for confirmed successful runs. Metadata/fingerprint/storage failures leave the affected run without a new receipt and produce a short warning. Existing stale receipts may require one reviewed rebuild to establish current evidence.
These receipts do not grant future script permission or change npm configuration.
They live under `${XDG_STATE_HOME:-~/.local/state}/pkgs/npm-scripts` (LOCALAPPDATA on
Windows); removing receipts causes review again.

## Go tools

`pkgs list --manager go --installed` reads build metadata in `GOBIN`, or the first `GOPATH`'s `bin`, without executing binaries or downloading a toolchain. Install takes a full module package path. Upgrade checks native latest-module versions, then runs one `go install PACKAGE@latest` for each newer eligible tool. Current or newer installed versions are left alone, including prerelease builds ahead of the latest stable release. A module shared by several tools is queried once per plan. Checks use the same comparison as `upls`, outside the working project, with toolchain downloads disabled and bounded query time. Unavailable or malformed metadata fails preparation rather than guessing which tools need updates.

Dry-run performs these read-only checks, which may contact the configured Go
proxy, and prints install commands without executing them. Native build flags
remain literal. Explicit manager/package replacement recipes own their update
behavior and bypass the default version check; they can invoke a helper if desired.
`go-global-update` is no longer chosen automatically. Use an explicit `install`
to reinstall a current tool. Version-suffixed native installs follow
[Go's installation semantics](https://go.dev/ref/mod#go-install).

Development builds, replaced modules, source builds, renamed binaries and duplicate identities are visible but skipped. Symlinks and non-Go files are not owned by the adapter. Go supports installed list/info, install, upgrade, export and restore; registry search and removal are unavailable.

## Configuration and recipes

Package behavior comes from `${XDG_CONFIG_HOME:-~/.config}/pkgs/config.json`. Windows uses `%APPDATA%/pkgs/config.json` unless XDG_CONFIG_HOME is set. Changes take effect on the next invocation. The existing `commands` executable-identity map is unchanged.

```json
{
  "upgrade": {"managers": "auto", "gem_system": true},
  "termux_frontend": "auto",
  "output": "auto",
  "policies": {
    "npm": {
      "skip": ["held-package"],
      "install": {"flags": ["--ignore-scripts"]},
      "packages": {
        "my-tool": {
          "upgrade": {
            "before": [["/path/check-tool", "{package}"]],
            "replace": [["/path/update-tool", "{package}"]],
            "after": [["/path/check-tool", "{package}"]]
          }
        }
      }
    }
  }
}
```

`upgrade.managers` accepts `"auto"` or a nonempty unique ordered manager-ID array. `upgrade.gem_system` is a boolean, default true. `output` accepts `auto`, `styled` or `raw`. Manager policies accept `skip`, `install`/`upgrade` recipes and `packages` overrides. Recipes accept `flags`, `before`, `replace` and `after`. Manager wrappers run once, ordinary targets batch, and package-specific recipes run separately. Replacement substitutes for the native command; overlapping manager/package replacements are rejected. Flags combine manager then package values.

Commands are nonempty literal argv arrays, with no implicit shell evaluation. Whole-token `{packages}` expands selected targets; `{package}` works only in package recipes. Name an interpreter/script explicitly for scripts. Recipes are trusted executable configuration and own their side effects, prompts and status. Reading config, completion, export and dry-run never execute them.

Skips match exact identities (Python names normalize case and `-_.`). Direct install/upgrade/restore targets are excluded. Explicitly naming a skipped package errors unless `--ignore-skip` is supplied; automatic selection/restore reports and omits it. Skips are not dependency holds. Arch bulk operations retain `-Syu` and exclude skipped/custom targets, with custom targets handled separately.

```sh
dots config get pkgs.output
dots config set pkgs.termux_frontend auto
dots config set pkgs.upgrade.gem_system false
dots config set pkgs.output styled
dots config set pkgs.upgrade.managers '["apt","npm","go"]'
dots config set pkgs.policies.npm '{"skip":["held-package"]}'
dots config unset pkgs.output
```

Dots Config and its Apps popup edit the same file through guarded Store writes, retained backups and undo, preserving unrelated fields. These native behavior controls do not create profile overrides; inactive-profile/shared-default edits are unavailable. Output colors use the profile-based controls below. Edit per-manager policy objects as JSON so dotted/slashed package names remain literal keys. `config explain` supplies choices and syntax.

For a Termux ARM64 Codex npm installation, a per-package replacement for both
`policies.npm.packages["@openai/codex"].install` and `.upgrade` can use this argv:

```json
{"replace": [["npm", "install", "-g", "--force", "@openai/codex@latest", "@openai/codex-linux-arm64@npm:@openai/codex@linux-arm64"]]}
```

Include `@openai/codex-linux-arm64` in the npm `skip` list: the replacement updates
it alongside the main package, while ordinary npm updates must not treat the
alias as a separately published registry package. Target `@openai/codex` for
explicit install/upgrade. The literal `-g` recipe always targets global npm.
Merge this with existing npm policies through `pkgs.policies.npm`; setting
that key replaces its object. Recipe changes take effect on the next invocation.

## Output colors

Dots-owned package views use `colors.pkgs` through the Config browser and profile color files. Manager names default to bold `accent` and package names to bold `bright_magenta` from the active theme. Fields support foreground (`fg`),
background (`bg`) and shared text attributes. Unset/reset inherits; defaults,
parent profiles and the selected profile resolve field by field. Changes apply on
the next invocation or popup without publishing a theme.

In the Termux label `akg (apt)`, `akg` keeps the manager color and `(apt)` uses the theme’s muted foreground through `colors.pkgs.muted`.

| Roles | Consumer |
| --- | --- |
| `heading`, `label`, `identity`, `count`, `value`, `version` | Help, lists, plans, manifests and reports |
| `package` | Package names in results, inventories, picker rows, previews and progress |
| `manager` | Manager labels in reports, plans, results, diagnostics, help, pickers and progress |
| `success`, `warning`, `error`, `muted`, `skipped` | Statuses, diagnostics, secondary text and skip counts. FZF middle dots and shortcut hints use `muted` and default to the theme's muted foreground. |
| `picker.description` | FZF package descriptions. The default foreground is the theme's `light_foreground`. |
| `progress`, `spinner` | Transient activity text and marker |
| `preview.heading`, `preview.label`, `preview.success`, `preview.warning` | Package information, picker previews and row markers |
| `preview.version` | Version and installed-version fields in the FZF preview. Inherits `version` unless a preview field overrides it. |

```sh
dots config browse --query colors.pkgs
dots config set colors.pkgs.package.fg bright_magenta
dots config set colors.pkgs.picker.description.fg light_foreground
dots config set colors.pkgs.error.fg red
dots config unset colors.pkgs.error.fg
```

The two shortcut lines in the picker header and the shortcuts in the preview footer use `colors.pkgs.muted`. The bundled command and option completion picker uses the same style for Enter/Esc and has no preview. Package previews have a sharp border in the theme's `lighter_background` color. If that color is unavailable, FZF supplies its own preview border color.

Resource paths retain file-type styles. Explicit color modes and `NO_COLOR` still apply. JSON, completion records, raw manager bytes and ordinary redirected data remain undecorated. Native package output is only themed in the owned formatted view.

## Package picker rows

On Termux, Linux and WSL, `pkgs install` and `pkgs in` open FZF with the preview visible and installed packages hidden. Press **Ctrl-X** to toggle the preview and **Alt-I** to show or hide installed packages. Run `pkgs in --installed` to start with only installed packages visible. If you supply an exact package name, the command skips the picker.

Type a package name or start with a query such as `pkgs in --query git`. With FZF 0.60 or newer, a single search term gives extra weight to package names, especially prefixes. For example, `git` favors `git`, `git-lfs` and `libgit2` over a package that only mentions Git in its description. You can still search descriptions. Multi-word searches and FZF operators use FZF's usual matching rules. Older FZF versions and non-extended mode favor earlier matches when scores tie.

The install preview opens below the results by default, even if your shell hides FZF previews. Other package pickers inherit FZF's preview visibility. To start with the preview hidden, use `pkgs in --preview 'bottom:hidden:55%:wrap'`. The `--preview` (`-p`) layout overrides the `preview` setting in the native pkgs configuration. Both can override the default visibility and border style without changing global FZF preferences.

| Command | Example row |
| --- | --- |
| `pkgs in` when ripgrep is available to install | `ripgrep · Fast text search` |
| `pkgs in` after Alt-I, or `pkgs search`, when ripgrep is installed | `ripgrep · [i] · Fast text search` |
| `pkgs un`, `pkgs uninstall` or `pkgs remove` when ripgrep is installed | `ripgrep · Fast text search` |

`[i]` marks a package installed in the selected manager and scope. The uninstall picker lists only installed packages, so it omits that marker. A cached match for an external executable adds `[e]`, including during uninstall. When both markers apply in install or search, they appear together as `[i][e]`. Rows omit empty fields and their separators. An available package with no description or markers shows just its name. Version and repository details appear in the preview.

The same rows, initial filter and install preview apply through `dots pkgs` and the bundled fuzzy package completion. A visible preview can fetch registry metadata for the highlighted package. Accepting a completion only inserts names. Zsh fzf-tab controls its own preview. Turning colors off preserves the row text.

On native Windows, the Gum or numbered install selector also starts with installed packages hidden. Use its show/hide action to change the view, or pass `--installed` to open an installed-only selection.

## Output

In terminals and Dots menu readers at least 30 columns wide, `pkgs` and `dots pkgs` show a five-line PKGS wordmark once above help and upgrade output. This includes bare invocation, subcommand help, `up` and `upgrade` (including `--dry-run`), and the `upls`, `upgrade ls` and `upgrade --list` reports. The wordmark uses the theme's `cyan` color and stays readable in plain text when colors are off.

Narrower views omit the wordmark. Other operations, error messages, `dots help pkgs`, `--raw`, JSON and ordinary redirects keep their existing output.

```sh
pkgs install --manager npm --global typescript
pkgs install --manager npm --global typescript --raw
pkgs upgrade --raw
some-package-command 2>&1 | pkgs format --manager apt
```

`auto` gives actual installs, removals and upgrades a compact terminal/menu view: one heading, transient progress and one result per manager. This includes `in`, `un`, `remove`, `dots pkgs` and accepted picker selections. Commands, repeated download/database/requirement messages and per-package skip lists are omitted. Skips appear as a count; `--dry-run` retains the complete commands, names and reasons. Each manager keeps at most two distinct error details, two warnings and a short fallback tail for unrecognized failures; additional diagnostic lines are counted. Pip upgrades collect diagnostics per command, prioritize errors from failed commands, and show a short `--raw` hint when no useful error detail was emitted. Partial prompts remain visible. A `complete` result means the command succeeded, not that a particular number of packages changed. Independent upgrade managers still continue after failures.

Installs show `Installing` and the current package when a native event identifies
it; otherwise progress stays at the manager/stage level. Native APT/pacman events
identify packages, and WinGet retains the exact requested ID. Individual package
results do not accumulate. Successful installs and removals add a single wrapping
`Installed` or `Removed` field with the requested package names. The names reflect
a successful transaction; already-satisfied installs can also succeed. Summary
rendering does not query inventory or infer changed dependencies or versions.
Failed, cancelled and empty plans do not print a success package list.
For example, a successful Termux install ends with:

```text
Install packages
    Scope       Termux
    apt         complete
    Installed   bun
```

`pkgs uninstall bun`, `pkgs un bun` and `pkgs remove bun` use the same compact
layout with `Removing` progress and a final `Removed` field. Before the existing
removal confirmation, pkgs shows the manager, scope and selected names. Installed
package checks, native prompts and explicit `--yes` handling are unchanged.
`--dry-run` still shows complete commands without removing anything.

Successful `pkgs up` / `pkgs upgrade` adds one wrapping `Updated` field per
manager, listing packages whose installed versions changed. It compares local
inventory before and after the transaction, with a 15-second budget per snapshot.
Named plans list changed selected targets; whole-system plans include changed
installed system packages. Skipped targets and newly added dependencies are
excluded. `Updated none` means no version change was found; `Updated unavailable`
means inventory could not be read reliably. Inventory failure does not prevent
the upgrade or replace its native exit status. Partial pip upgrades list verified
version changes for successful targets and a separate `Failed` field with names
and exit codes. Other failed, cancelled and empty plans do not print an update
list. Raw, ordinary redirected and dry-run modes do not
perform these additional inventory reads.

The ` · N skipped` suffix uses the theme's muted foreground through
`colors.ui.muted` and its CLI override; the preceding status keeps its success or
error color. Plain output retains the same text. Compact npm output hides native
deprecation notices plus the exact native `using --force Recommended protections disabled.` and `.npmrc allow-scripts setting is being ignored because --allow-scripts was passed on the command line` notices. Compact uv-tool upgrades also omit uv’s warning and advice when it falls back from hardlinks to a full copy. These notices do not consume diagnostic counts or failure tails. Other warnings and errors remain visible; `--raw` and ordinary redirected output retain all native notices.

Package names in Installed, Removed, Updated, Failed and script results, and in transient progress, use the `package` style. Labels, punctuation, exit codes and the `none`/`unavailable` placeholders keep their own styles. Plain/NO_COLOR output retains the same text.

Repeated native pip dependency-conflict blocks become one notice per manager:
`pip: dependency conflicts; run python -m pip check`. A successful command can emit these blocks; they do not displace a failed package's actual error. The Failed field and up to two useful failure details remain visible, while independent packages continue. This summarizes existing conflicts; it does not repair or remove installed dependencies.

Compact pip progress shows the current package and resolving, download,
preparation, build and installation stages. With pip 25.1 or newer, native
[raw progress events](https://pip.pypa.io/en/latest/user_guide/#using-pip-from-your-program)
supply actual download bytes and a percentage when the size is known. After
15 seconds without output, `M:SS` shows elapsed silence alongside the last
stage. Silence does not prove a hang, and pkgs does not terminate a slow build.
Only native pip install commands in compact installs/upgrades receive unbuffered Python
output and the raw progress default; explicit `PIP_PROGRESS_BAR` or command-line
progress options remain authoritative. Custom recipes and older pip versions
keep stage/timer reporting from whatever output they provide.

Compact npm installs/upgrades show the last native metadata, cached/fetched package or
install-script event. `M:SS` appears after 15 seconds without output; a
completed fetch is not a percentage for the whole transaction. The compact
runner requests npm's [info log level](https://docs.npmjs.com/cli/v11/using-npm/logging/#loglevel)
only in its child environment. Explicit `npm_config_loglevel` (case insensitive)
and native CLI logging flags retain precedence. Progress labels omit registry
URLs, credentials and script commands. The separate global script-approval rebuild
uses explicit info logging to verify native script completion. Silence never
triggers automatic termination.

Compact Go progress identifies the binary being installed before any native
output arrives, for example `go · Installing · tool`. Download or compiler chatter
does not replace that target with a dependency name. An inactivity timer appears after
15 seconds without output; the native process may still be building. Full package
paths and literal commands remain available in dry-run and raw output.

`styled` explicitly enables the human view, including when redirected. `raw`/`--raw` retains full commands, skip details and native subprocess bytes. Ordinary redirected output in `auto` also retains its existing full output. Compact logs are not persisted; use `--raw` when full output is wanted. Other operations and the stdin formatter retain full formatted messages. Concurrent stdout/stderr draining and actual process exit status are preserved in every mode. Child terminal settings are restored on exit, and formatted terminal newlines return to the left margin even if a child disables newline translation.

Formatting strips terminal controls and uses shared semantic colors. Preparation, installs, removals and upgrades use shared progress controls, suspended while showing prompts. Explicit color, Dots color preferences, native color fallback and independent icons retain their precedence. JSON, completion and exported manifests remain undecorated.

`pkgs up`, `dots pkgs up` and other compact install/remove/upgrade routes follow `cli.progress` (`none`, `spinner`, `bar`, `both`; default `both`). Both launchers use [`cli.spinner` and `cli.progress_bar`](configuration.md#progress-appearance) for the animation and bar presets. `colors.pkgs.spinner` controls the marker style. In a direct Termux session the overall bar and current activity appear below the latest manager result. In tmux they appear in a temporary borderless pane over the bottom of the package report when floating panes are available. Both refit when you rotate the phone. The bar keeps its configured fill, track, brackets and percentage styles, and the activity keeps its spinner, manager and package styles. Completed manager summaries and package lists stay in normal scrollback. Bulk upgrades give each selected manager an equal share, then divide that share among preparation, execution and finalization; returned commands divide the execution share. The overall row contains only its full-width bar and percentage. The current row shows spinner, bare count such as `1/2`, activity, bar and measured percentage. Trailing unit labels such as `· commands` and the word `step` are omitted. Bars use the available width and configurable glyphs/colors; activity truncates first. Different command counts do not change a manager's overall share. Upgrades show tenths of a percent. APT advances the overall bar when it reports its transaction totals, requests each archive, finishes the download phase, and unpacks, configures or removes each package. Direct pacman upgrades advance as each next package starts. Go advances as it checks installed tools for newer versions. Inventory and final verification also have checkpoints.

Individual pip downloads and package counts printed by AUR helpers stay on the activity row. When a manager supplies no measurable events, the overall percentage holds until the next checkpoint. Existing confirmations suspend both rows, and cancellation freezes reached progress. Handled failures count as processed work; final manager status and verified Updated fields remain authoritative. No elapsed-time estimate is used.

Slow terminal exports count inspected managers on stderr while retaining the manifest on stdout. Animation requires both streams to be terminals and is suppressed for raw, JSON, dry-run and ordinary redirected output. Set `dots config set cli.progress bar` for bars alone or `dots config set cli.progress none` to disable progress. `DOTS_PROGRESS` can override the saved setting for one invocation; see [shared progress](presentation.md#operation-progress).

Help and operation previews use shared Dots headings, aligned fields and narrow-terminal wrapping. Bare invocation, `help`, `-h`, `-H` and `--help` share this layout without running package managers. Plain terminal mode keeps the layout; ordinary redirected help retains argparse text. Full formatted APT streams suppress only the exact “apt does not have a stable CLI interface” advisory; other warnings and errors remain visible. Raw forwarding retains every byte, including that advisory.

`format` explicitly filters stdin without requiring a package manager; `--raw` passes bytes unchanged. The subprocess runner preserves actual process status. The filter cannot recover the producer's status from text: use shell pipeline status/`pipefail` when needed. Formatting never starts or approves transactions.

## Editable manifests

```sh
pkgs export --output packages.json
pkgs export --update --dry-run
pkgs export --update
pkgs export --manager npm --global --pin-versions
pkgs manifest packages.json --json
pkgs restore packages.json --dry-run --json
pkgs restore packages.json
```

Export emits JSON to stdout by default. Automatic export inventories all supported user-wide managers independently of `upgrade.managers`; explicit selection retains ordinary manager scope. `--output FILE` uses guarded Store writes, confirms replacement, retains backups, refuses symlink/special-file destinations and avoids rewriting identical output. Partial export returns nonzero with notices in stdout JSON and does not replace a requested output file.

Slow manager discovery/inventory shows delayed progress on terminal stderr, including when stdout is redirected to a file. Each manager has a 45-second read budget; `--debug` includes query timings. Explicit `--json`, `--raw`, dry-run and `DOTS_PROGRESS=never` suppress the human progress lines. APT ownership checks for Python packages are batched after root filtering; missing evidence keeps a package disabled rather than claiming it is safe to restore.

Export prefers explicitly requested roots. `selection` records `explicit`, `inferred` or `all`; hand edits default to `manual`. RubyGems and failed system install-reason queries are labelled inferred. `--include-dependencies` requests the full selected inventory. Non-restorable source/linked/development entries remain with `enabled: false` and a reason. uv tools with source URLs, extras or additional requirements, and ambiguous duplicate installed records, also remain disabled for manual resolution.

The package menu's filename prompts default to `packages.json` in the current
profile root, beside its `profile.json`, regardless of the working directory.
On the base Termux profile this is `profiles/termux/packages.json`; a selected
Linux/WSL distro profile uses its own leaf directory. Escape and Ctrl-C return to
the package menu without exporting. **Update package manifest** uses the same
preview/Run flow as export.

`export --update` merges into that profile file by default; `--output FILE`
selects another destination. It refreshes matching `observed_version` values and
adds newly installed packages/groups, preserving existing pins, enabled states,
reasons, selection evidence, platform restrictions and packages/groups currently
absent. Foreign-platform groups remain unchanged. `--pin-versions` pins only new
records; existing pins remain authoritative. Missing files are created. The
explicit `--update` action authorizes the guarded merge/write without `--yes` or
a controlling terminal, including when `--output` selects another file. Dry-run
prints proposed JSON and the destination without writes. Updates retain stale-input
checks and backups; ordinary snapshot replacement without `--update` still requires
confirmation or `--yes`. An unchanged update does not rewrite
the file. A failed inventory cannot replace it. Bare export still emits JSON to
stdout, and no profile is required when an explicit output path is supplied.

Use `dots git publish --update-packages --dry-run` to preview an update included
in publication, then `dots git publish --update-packages` to run it with the
normal publish confirmation. See [publication boundaries](git.md#package-manifest-before-publication).

```json
{
  "schema": 1,
  "groups": [{
    "manager": "npm", "scope": "global",
    "platforms": ["termux", "linux", "wsl"],
    "packages": [{"name": "typescript", "observed_version": "5.7.3",
                  "pin": null, "selection": "explicit", "enabled": true}]
  }]
}
```

Groups identify manager, scope and optional platforms (default Windows for WinGet, otherwise Termux/Linux/WSL). System exports record the current platform. Scopes are `system` for system managers, `global`/`project` for npm, `base`/`venv` for pip, `user`/`active` for gem `tools` for uv/Go, and `user`/`machine` for WinGet. Project/environment scope is relative to the invocation, without saved machine-specific paths. Duplicate database/scope groups, duplicate identities, malformed/unknown fields and unsupported pins are rejected. The limit is 8 MiB. Manifests contain data, never executable recipes; `manifest` validates without probing managers.

`observed_version` records evidence. Missing unpinned packages use the manager's current default; installed unpinned versions are kept. Exact `pin` requests that version, including a downgrade where supported. Pin adapters are apt, dnf, npm, pip, uv-tool, gem and Go; native availability/protections still apply. `--pin-versions` emits pins for supported adapters and notices for the others, retaining observed versions without pins. Restore verifies state after successful commands and never removes unlisted packages. RubyGems allows coexisting versions: a gem pin requires that version to be installed, without removing other versions or changing Bundler/project resolution.

Restore respects disabled entries, platform filters and skip policies. Missing managers preview as deferred prerequisites. System groups run first, then languages are rediscovered. Missing prerequisites/failed groups produce an incomplete result while independent groups continue. Manifest/config drift after review requires a new preview. `--yes` approves; `--json` emits schema-1 per-group statuses with execution logs on stderr.

## Reviewed source-install cleanup

```sh
pkgs cleanup --dry-run
pkgs cleanup --json
pkgs cleanup
pkgs cleanup path/to/packages.json
```

Cleanup defaults to the active profile's manifest. It reviews disabled entries
whose reason is exactly `source or editable install; retain original source`.
Only current pip-owned source/editable installs in the matching platform and
Python scope can be selected. System-owned packages, missing/changed provenance,
unknown ownership and absent packages remain excluded with a reason. A saved
manifest flag alone never authorizes removal.

The command shows candidates, opens the existing FZF multi-select picker, displays
the selected native uninstall command and asks `Proceed? [y/N]`. Escape, Ctrl-C or
declining confirmation removes nothing. A terminal and FZF are required for
removal; `--yes` cannot bypass this review. `--dry-run` and `--json` only inspect.
Manifest, native config, profile selection and selected package provenance are
rechecked after confirmation. Drift requires a fresh review. pip performs the
uninstall, and pkgs checks that selected packages are absent afterwards; native
failures are reported without claiming success. Original source trees and disabled
manifest records are retained. A later `xup` still preserves those manual records.
Package removal has no Dots filesystem rollback.

The package menu includes **upgradable packages** as a read-only report and
**review source installs for removal** as a terminal action with this same review.

## Optional setup stage

```sh
./install.sh --packages packages.json --dry-run
dots files install --packages packages.json
dots init --setup --packages packages.json --yes
```

Selecting Packages in the setup wizard or with `--component packages` reads the active profile manifest; `--packages FILE` selects an explicit manifest. Setup previews desired selections without invoking managers in dry-run, obtains preparation approval, restores packages, rechecks guards and presents the final managed plan. It never invents bootstrap packages for missing managers. Incomplete restoration prevents configuration writes. Successful packages remain after later failures; file rollback/undo never removes them. Repeat setup retains satisfied packages. `--update` preserves the absolute manifest path across its restart; source updates retain their separate approval.

PowerShell accepts `-Packages FILE`. Native Windows restores WinGet groups through the same preparation stage, stopping at the first failed group. `--with-dependencies` can offer the pinned current-user WinGet module installation; it does not install package managers or alter repository trust. See [installation](installation.md) and [tests](testing.md).

Adapter references: [uv tool constraints](https://docs.astral.sh/uv/concepts/tools/#upgrading-tools), [DNF exact-version installation](https://dnf.readthedocs.io/en/latest/command_ref.html#install-command), [RubyGems commands](https://guides.rubygems.org/command-reference/) and [Go installation](https://go.dev/ref/mod#go-install).

## Native Windows WinGet

Use `--manager winget` with the ordinary search/list/info/install/uninstall/upgrade/refresh/export/manifest/restore workflows. User scope is the default; `--scope machine` is explicit and mutation requires an already elevated shell. Automatic Windows upgrades and export select WinGet user scope. Manifest groups use `manager: "winget"`, `scope: "user"` or `"machine"`, and default to `platforms: ["windows"]`. Exact version pins are supported; unavailable pins fail before installation.

Discovery uses the installed `Microsoft.WinGet.Client` PowerShell module through a fixed JSON bridge. Dots reads the installed user and machine catalogs once each and matches community package IDs across both. Both lookups share the existing 45-second WinGet inventory budget for export and Git publication. If the module lacks the catalog factory, Dots checks individual IDs with scoped `winget list` exit statuses. A failed or truncated catalog query blocks the manifest update. Multiple records, uncorrelated packages and IDs with ambiguous scope stay visible with a disabled reason.

Package IDs are distinct from display names and compared case-insensitively. Mutations pass literal exact IDs, an explicit scope and `--source winget`. Store/private sources, Scoop and Chocolatey are excluded. Source agreements, force/hash bypass, reboot and elevation are not implied. Package acceptance applies only to the explicitly requested install/upgrade. WinGet recipe flags cannot replace the adapter's source/scope contract; existing explicit before/after/replacement recipes remain visible policy commands.

Setup offers `Microsoft.WinGet.Client` version `1.29.380` for CurrentUser when dependency preparation is selected and the module is missing. The NuGet provider and official PSGallery registration must already exist; setup checks the [PowerShellGet minimum NuGet version](https://learn.microsoft.com/en-us/powershell/gallery/powershellget/install-powershellget?view=powershellget-3.x), `2.8.5.201`, before invoking module installation. It never changes repository trust. Missing provider/source agreements require an explicit separate action. Native selection uses shared Gum or a numbered fallback without Bash; standalone Bash/Zsh/Fish completion management remains POSIX-specific. Native PowerShell completion comes from `dots init powershell`; WinGet package candidates are cache-only and never query remote sources during completion.

The [adapter tests](testing.md) use fake managers and structured metadata. Installed-package scope discovery was also verified on native Windows with PowerShell 5.1 and 7. See the [package workflow checks](../plans/pkgs-workflows.md) for the publish dry run. Live install, upgrade and removal acceptance remains pending.
