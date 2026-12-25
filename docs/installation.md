# Checkout installation

Native Windows bootstrap captures diagnostics without unsupported stream
redirection and probes links through a literal Python stdin program. Source
update restarts wait for the native child and preserve its argument boundaries
and exit status. Installer link comparisons normalize only recognized Windows
drive/UNC substitution prefixes from `readlink`; guards and historical digests
retain their original representation. Executable backup/preparation filenames
retain their native suffix so Windows mode-bit synthesis does not cause a false
content-change refusal. See [current native verification](../plans/overkill-parity.md).

Setup includes the standalone `todo` command (`todo.ps1` on native Windows) and the catalog-managed `dots:todo-skill`, `dots:todo-planning-skill` and `dots:todo-maintenance-skill` resources. They use the existing backup, receipt, idempotence and uninstall rules. Project and global goal documents are user data, remain outside the installation receipt, and survive uninstall. See [todo](todo.md) for scopes and the separate goal transaction history.

Use the [one-command installer](#fresh-machine-bootstrap) on a fresh system or to recover a deleted checkout. From a clone, run the root script. It reuses that checkout even when invoked by path from another working directory.

```sh
./install.sh --dry-run
./install.sh
./install.sh --update --yes
./install.sh --with-source nvim
./uninstall.sh --dry-run
./uninstall.sh
```

Once Dots is available, `dots init --setup` and `dots files install` run the same installer. `dots files uninstall` restores installer-owned paths. Plain `dots init [shell]` still emits shell code without installing anything. An interactive personal rc can offer a [focused runtime repair](shell-init.md#installed-startup-and-first-use). Open a new shell after setup to load the installed startup files and PATH integration.

PowerShell provides native parameters and a native adapter:

```powershell
./install.ps1 -DryRun
./install.ps1 -Yes
./install.ps1 -Update -Yes
./install.ps1 -WithSource nvim,windows
./uninstall.ps1 -DryRun
./uninstall.ps1
```

The file controllers require Python 3.9+. Setup with theme or font preparation requires Python 3.11+. POSIX setup additionally requires Bash 4.4+ and the existing publisher utilities. Updating or acquiring external sources requires Git; selecting bundled Termux/Windows resources does not. Native Windows invokes Python directly and prepares themes without Bash. Universal and bundled Windows catalogs map app-specific Windows paths; ambiguous and unsupported destinations remain unmapped. See [native PowerShell](powershell.md) for the app inventory, requirements and pending native acceptance.

## Windows PowerShell module and Bat

To add just the [Dots module](powershell.md#dots-powershell-module) from the
checkout, inspect the targets first, then apply the same selection.

```powershell
./install.ps1 -Component files -Resource dots:powershell-module -Offline -NoDependencies -DryRun
./install.ps1 -Component files -Resource dots:powershell-module -Offline -NoDependencies -Yes
```

Setup asks installed engines for their current-user profile paths with profiles
disabled. It links `Modules/Dots` once per distinct directory, backs up approved
replacements, and records links for undo and uninstall. On a typical PC,
PowerShell 7 stable and preview share `Documents/PowerShell/Modules` and 5.1
uses `Documents/WindowsPowerShell/Modules`. Custom Documents locations come from
the engines. The independent Catppuccin installation stays separate.

Scoop can set `BAT_CONFIG_DIR` to its `apps/bat/current` package junction.
On Windows the managed Bat directory defaults to `%APPDATA%/bat`. Set
`DOTS_APP_BAT_CONFIG` to choose a managed destination explicitly. A custom
`BAT_CONFIG_DIR` also works when no managed destination override is set.
Package paths and the checkout's own `config/bat` cannot become managed
replacements. The shell honors a custom `BAT_CONFIG_DIR` and `BAT_CONFIG_PATH`
and replaces Scoop's package default and the matching derived `bat.conf` path
for that process. Setup leaves Scoop and registry variables untouched.

## Options and output

Install/uninstall accept `-v`/`--verbose`, `--dry-run`, `--yes`, `--json`, `--color=auto|always|never`, `--icons=auto|always|never`, and `--help`. Install additionally accepts `--update`, repeatable `--with-source termux|windows|nvim`, and optional `--packages FILE` for the [package-first stage](packages.md#optional-setup-stage). The PowerShell equivalents are `-Verbose`, `-DryRun`, `-Yes`, `-Json`, `-Color`, `-Icons`, `-Update`, `-WithSource`, and `-Packages FILE`. Remaining arguments allow the long-option forms as well.

A terminal invocation opens the shared setup wizard by default. It clears the visible screen once (preserving scrollback), shows `logo.txt` with the available semantic palette gradient, and offers component and individual file/package/font choices. Preparation and final managed publication have separate reviews. `--yes` approves that plan without prompting; nonterminal execution otherwise refuses mutation. Dry-run creates no directories, locks, caches, journals or capability probes, and performs no downloads or fetches. Link capability is therefore verified during approved preparation, before live replacement.

Human views use the shared semantic colors, full wrapped paths and explicit statuses. The PowerShell bridge enables terminal presentation when its host advertises virtual-terminal support and no TERM override is set. Delayed spinners and counted phases follow the [presentation contract](presentation.md#operation-progress), including `DOTS_PROGRESS=never`. Git runs with visible stderr so credentials and diagnostics retain the terminal. JSON, dry-run, redirected output and shell-code generation never animate. `--json` produces a schema-1 result containing `action`, `status`, `items`, and, for file setup, `platform` and a completed `transaction` ID when applicable. Diagnostics remain on stderr. Items distinguish planned actions, unchanged/skipped resources, installed/restored targets and preserved drift. Exit 0 means complete/unchanged/cancelled, 1 means failed/blocked/incomplete, and 2 means invalid arguments.

`./install.sh --verbose`, `dots files install -v`, and `dots init --setup -v` show live file actions, recovery copies, retained backup locations/IDs, and unchanged/skipped reasons alongside existing progress. Uninstall supports the same option, as do `./install.ps1 -Verbose` and `./uninstall.ps1 -Verbose`. Verbosity survives `--update` restarting setup. JSON suppresses the extra trace; dry-run uses planned-action labels. See [verbose output](presentation.md#verbose-operations).

## Component selection and preferences

The wizard shows `Profile    termux (~/dots/profiles/termux)`: a blue label, bold yellow active profile ID, and parenthesized directory in dim terminal foreground. It abbreviates the directory's home prefix as `~` and wraps long values without dropping the path. Its introductory instruction uses shared green styling and the Setup preferences heading uses shared cyan styling; disabled color retains the same text.

Core setup also delivers the [standalone Codex quota command](tmux.md#codex-weekly-quota). Its optional provider is supplied by the user.

The default components are `core`, `files`, `themes`, `anodize`, `blastoff` and `pkgs`. Setup includes `git-it` when its public submodule is already initialized on POSIX. Additional shells, `packages`, `fonts` and `leaf` require explicit selection through an appropriate package manifest or component. Repeated `--component NAME` replaces defaults; repeated `--resource ID` implies Files and narrows it to enabled applicable catalog IDs without changing their link/copy strategy. Excluding an installed component does not remove it. Use selective uninstall to restore its owned paths.

`--interactive` explicitly requests the wizard; it conflicts with `--yes`, `--json` and `--dry-run`. `--non-interactive` skips it and requires `--yes` to write. Help, dry-run, JSON and redirected output never show the wizard, clear the screen or display branding. `--no-clear` and `--no-logo` disable those entry effects. Optional Gum uses the shared selector; numbered selection remains available.

Packages reads the active profile's `packages.json`; `--packages FILE` selects a different manifest and implies Packages. Fonts reads the active profile's `fonts.json`; `--fonts FILE` implies Fonts and repeated `--font-target TARGET` narrows its saved selections. Missing profile documents mean an empty selection. The wizard also offers retained font faces. It does not reload applications.

Save choices is unchecked initially. `--save-choices` (or that wizard toggle) saves successful component/resource/dependency choices through `setup`, packages through the active profile manifest, and font preferences through Fonts. Run-only selections do not replace those documents. `setup.logo`, `clear_screen`, `components`, `resources` and `dependencies` activate on the next setup invocation; `resources: []` means all applicable files. Shared semantic styles and progress settings remain authoritative.

Native PowerShell exposes `-Interactive`, `-NonInteractive`, `-Component NAME,...`, `-Resource ID,...`, `-WithDependencies`, `-NoDependencies`, `-SaveChoices`, `-NoClear`, `-NoLogo`, `-Fonts FILE` and `-FontTarget TARGET,...`. Install and Uninstall actions under the Files menu open these same terminal workflows without implicit approval.

## Preparation and final publication

Setup checks the selected configuration and ownership before package activity. The wizard includes dependencies by default. `--no-dependencies` reports missing tools without installing them. `--with-dependencies` overrides a saved opt-out. A required prerequisite blocks its component if unavailable. For example, Anodize needs a Go compiler meeting its checked-in `go.mod` minimum. Upgrade an older compiler or deselect Anodize before continuing. Leaf needs Rust, Cargo and Clippy. Some platforms require manual toolchain setup.

Selecting shell startup resources also selects Git, Starship, fzf, zoxide, eza, bat, ripgrep, fd, Yazi, direnv, mise, Atuin and Television, plus tmux on POSIX. Blastoff selects Starship. Only missing tools are candidates. This selection does not restore the full profile package manifest or change your login shell. Existing manager policies apply. When the native package uses `batcat` or `fdfind`, setup can link the expected name in `~/.local/bin`.

After approval, setup probes supported native managers for available packages. For a missing optional package on Linux, WSL or Windows it can offer a matching official release asset for the native architecture. Review the source, SHA-256, size and destination. The verified executable is staged for the final transaction under `~/.local/bin`. Termux uses native packages only. An unavailable provider leaves a reported gap and the shell's built-in behavior. An invalid checksum stops preparation. `--offline` skips optional acquisition and refuses selected online operations. Use `--dry-run` before `--yes`, which authorizes the selected preparation and publication without further prompts.

After preparation approval, setup processes prerequisites, selected packages, Leaf and Anodize builds, inactive theme generation, the saved Starship palette and staged font payloads. It replans after package changes. The transaction publishes prepared data and theme pointers before dependent links, switches rc entries after prerequisites, verifies changed links and writes its receipt last. Changed shell installations can prewarm startup caches without running personal hooks. It stops at the first failure. Completed package/module/build effects remain; they are never undone by file rollback. Stage records live in `state/dots/setup-runs/` and their writes have Store journals. The final review shows the exact combined file/theme/Leaf/font/preference writes. `--yes` approves the declared preparation and publication stages in batch mode. Changed input guards or conflicting writes stop publication.

Leaf uses the [pinned source and patch](leaf-build.md), owned cache storage and locked Rust tests, Clippy, release compilation and consumer checks. Only a verified artifact is published to the user command directory. Installer integration has isolated fixture coverage; the outstanding real Termux build and consumer checks are [tracked separately](../plans/installer-update.md#deferred-real-leaf-verification). Fonts uses exact saved versions/hashes/faces and its existing native registration planner. Font libraries and registrations remain after installer removal; installer-owned app font settings are restored when unchanged.

An expected `.termux` directory symlink is resolved only when it matches the enabled effective catalog mapping. Child writes use the physical managed source with guards for the lexical link and catalog. Older lexical child receipts retain their original backup references when reconciled. Foreign, broken, changed and nested directory links remain protected. The earlier `symlinked parent requires manual review: .../.termux` error came from the general parent-link guard, which could not recognize this specific managed mapping.

### Missing Anodize executable on Windows

If Windows reports an error on a name such as `1-after.exe`, look for the
destination name and transaction status in the setup error. The number
identifies the operation in that transaction. A `rolled-back` status means
the managed changes were reversed. Packages installed during preparation
can remain. Check Windows Security → Virus & threat protection → Protection
history for the reported paths and time. A missing file alone cannot tell
you why it disappeared.

Windows setup checks for a verified build record matching the current
Anodize sources. If the executable is missing from that cache, a default
install lists `dots:anodize:engine` as `skipped` and continues with the other
components. An existing engine and its ownership record stay in place.
An explicit component list, a saved list, a changed wizard selection or
`-SaveChoices` that includes Anodize yields a conflict before preparation.
The installer leaves the verification record and security settings alone.
The normal first build with no prior record is unchanged.

To continue, clear Anodize in the Components menu or preview the other
Windows defaults from PowerShell. Review the listed backups and dependency
preparation before applying.

```powershell
$components = 'core', 'files', 'themes', 'blastoff', 'pkgs'
.\install.ps1 -Component $components -DryRun
.\install.ps1 -Component $components
```

These commands do not save a new component list. For an unfinished
transaction, follow [Restore and recovery](#restore-and-recovery) first.

## Declared ownership

The existing [file catalog](files.md) is the installation inventory. Missing optional sources, missing resource files and unmapped targets are reported as skipped. No inference from `.gitignore` or arbitrary symlinks is used to choose installation targets. Catalog ownership conflicts, directory copy preferences and unsafe parent paths block installation. Reviewed foreign leaf destinations are backed up before replacement. An explicit `strategy: "copy"` installs a regular file through the same receipts and retained backups; there is no silent link fallback.

Setup links mapped configurations by default and creates their missing parents. Reviewed installation can replace edited files, directories and foreign links after retaining their current objects. Repeating an unchanged install is a no-op. Existing regular files/directories receive verified retained backups before replacement. A validated selection made through the normal theme publisher can be reconciled explicitly by setup; reviewed edited destinations retain both their edited content and the first uninstall baseline. Correct pre-existing links remain unchanged and are not claimed by the installer. Sources stay editable in the checkout. The managed command entry lives in the user's `.local/bin`; existing shell integration adds the checkout's command paths to PATH. Core setup does not edit the Windows registry or system PATH. The optional Fonts component uses its existing transactional current-user font registrations.

Catalog omissions found in the audit are now explicit: Fish, Nushell, Zsh's login profile, Ruby dotfiles, Blastoff, Git prompt configuration and Starship's file-level destination. Internal completion, palette and Rofi links are relative to their containing directories. Generated connectors are listed alongside other mappings in each platform’s `profile.json`; btop's `dots.theme` is now generated and ignored alongside the existing connectors.

On each platform, setup prepares the selected theme (or `DOTS_THEME_DEFAULT`) using the normal renderer and command generator. It publishes pointers and eligible profile connectors through the file transaction, without app reloads, wallpaper changes or theme hooks. Required connector parents are created. Claude Code, Codex and Pi connect when their themes directories already exist. Immutable generated payloads remain in state for recovery; no pruning is automatic.

If Yazi’s `flavors/dots.yazi` is a real directory from the earlier two-link setup, preview its migration with `dots files install --component files --resource theme:yazi --dry-run`. Setup checks both child links and preserves their original uninstall backups when converting them to one directory link. Conversion requires a retained backup and stops if you supply `--no-backup`. Additional files or changed links require review. A correct pre-existing directory link keeps its ownership.

Fresh checkouts retain `config/fsh` through tracked documentation. Setup links it to `${XDG_CONFIG_HOME:-$HOME/.config}/fsh` and creates its ignored `dots.ini` connector; installing the FSH plugin is not a prerequisite for rendering. Stashed catalog resources remain excluded.

Setup checks generated output completeness as well as input fingerprints. Missing or nonregular required palette, shell, template or connector artifacts cause a new generation to be prepared. A missing managed active pointer is also repaired. The preview names the first incomplete path; dry-run performs no repairs. Existing generations are retained, and failed preparation or publication preserves the prior pointers and installation receipt through the existing rollback mechanism. Foreign pointers and unsafe state still require inspection rather than automatic replacement.

After pulling a repair, run `./install.sh --dry-run`, then `./install.sh` (or `dots init --setup`) and open a new shell. `dots theme refresh` repairs incomplete generated theme data; checkout setup also installs missing catalog links. Plain `dots init` does neither.

Older Vivid releases use [scalar compatibility mode](file-colors.md#vivid-compatibility) during preparation, avoiding the `Color value should be a string` panic from generated font-style lists. Setup displays the compatibility notice once on stderr, including with `--json` (plain diagnostics, unchanged JSON stdout). Failed custom templates identify their source and Vivid version and still block publication without changing the installation receipt. Dry-run does not render themes or execute Vivid version/generation probes.

## Update and optional sources

Ordinary install is local. `--update` requires a clean attached checkout with an explicit upstream and a fast-forward history. It fetches that branch without recursive submodule downloads, refuses changed submodule topology, and never stashes, resets, cleans, rebases or pushes. Initialized applicable public sources advance only to the parent repository's recorded commits; local changes or commits that would be abandoned are refused.

Missing public sources are initialized only with `--with-source`. Secrets and unrelated nested submodules are never initialized. Source updates and file installation are separate observable stages: the updated implementation is loaded and a fresh configuration plan is presented after updating. Without `--yes`, both stages require their own approval. If setup then fails, the completed Git update remains. Dry-run of a source operation reports the source stage using local information; it cannot predict the post-fetch configuration plan.

## Restore and recovery

The installation record is `${XDG_STATE_HOME:-$HOME/.local/state}/dots/installation.json` on POSIX, or `%LOCALAPPDATA%/dots/installation.json` on Windows unless `XDG_STATE_HOME` is set. It is written in the same transaction as the target changes. The first installation baseline and retained backup references survive later reconciliation. Text receipts use the same UTF-8/LF preparation and preserved target permissions as publication, so theme reconciliation remains restorable across different process umasks. A second checkout cannot silently take over the same installation record.

Uninstall restores unchanged installer-owned targets to their pre-install objects, removes links created where no target existed, and prunes only empty installer-created directories. Changed targets are preserved and reported as incomplete. Source edits made through a managed link remain in the checkout. Pre-existing matching links, source repositories, catalogs, generated payloads and recovery records are retained. Uninstall is distinct from `dots files remove`, which still materializes a config copy and removes its catalog entry.

Older installations can report `duplicate logical/physical installation ownership` for Git's `dots-theme.gitconfig`. This can happen when setup installed the connector in the original Git directory, replaced the directory with a checkout link, and later installed the connector in the checkout. Run `dots files install --dry-run` to preview reconciliation. Setup checks the mapping, installation history, live connector and backed-up directory before offering the repair. An approved run records which connector belongs to each location. Removing only the directory mapping restores the Git directory and retains ownership of its connector. Removing only the connector leaves the directory backup intact. After both are uninstalled, the user's Git files are back in place and both setup-created connectors have been removed. If the evidence disagrees, setup reports the conflict for review.

Use `dots files history`, `dots files recover ID`, `dots files undo ID`, and `dots bak list` for transaction inspection and recovery. The native adapter exposes these as `dots.ps1 files ...`. An interrupted file transaction blocks new installation until recovered. POSIX durability uses flushed files and directories; native Windows flushes files and journals but does not claim POSIX directory-fsync or power-loss guarantees. Windows symbolic-link privilege is required; copying, elevation, Developer Mode changes and reparse-point traversal are never automatic.

`dots files check` (also `dots.ps1 files check`) can remove approved catalog entries
whose source paths are absent. This metadata-only cleanup preserves installation
receipts and target objects; it does not uninstall or restore anything. See
[missing-source checks](files.md#check-missing-sources) for review and dry-run options.

## Validation

`python3 -B tools/test_file_platform.py` covers native file flushing, read-only backup metadata, flush-error refusal before replacement, permission-sensitive undo and text preparation under different POSIX umasks. This suite runs in both Linux and Windows installation CI. Machine-local `config/bat/themes/Dots.tmTheme` is ignored rather than shipped as an absolute link; the fresh-checkout test continues to reject escaping links.

`python3 -B tools/test_installation.py` owns all home/config/state/cache roots and local Git remotes. It covers backup/restore, no-op reconciliation, drift, crash recovery, theme preparation, updates and optional-source boundaries. `python3 -B tools/test_installation_adapters.py` covers entry points and native adapter boundaries. On Windows use `python -B`. Linux/Windows CI runs these tests; Windows positive link cases explicitly skip when the runner lacks link capability. Native Termux evidence, Windows CI results and owner-run WSL verification must be reported separately.

## Bundled platform sources

Androidots and Windots are bundled under `profiles/termux` and `profiles/windows`.
Their catalog IDs and legacy `--with-source` selections remain compatible, but
source acquisition no longer fetches either repository. Application installation
still uses managed-file previews, backups and receipts. See
[migration compatibility](profiles.md#androidots-and-windots-migration).

## Bundled application setup

The same root setup scripts and `dots files install/uninstall` manage Anodize, Blastoff and pkgs. Their public scripts inside the bundled directories delegate to this combined lifecycle. The installation receipt includes standalone launchers, POSIX Bash/Zsh completion files and manuals; Fish completion is part of the managed Fish configuration. Native Windows installs PowerShell launchers and uses Dots' native completion adapter. Missing declared payload files block the complete plan.

No old standalone installer runs. Removal leaves packages installed. Explicit `--packages FILE` restores the declared packages before configuration. A failed package phase prevents configuration writes; completed package changes survive later failure or file rollback. Missing managers are reported, never silently bootstrapped. Native Windows supports the opt-in WinGet workflow through an existing manager, with exact community-source IDs, user scope by default and explicit machine scope; Microsoft.WinGet.Client preparation requires explicit dependency approval. Native Windows PowerShell 5.1/7 runtime acceptance remains pending. Reviewed foreign command links and regular files are backed up; replacements retain their first-install baseline. Uninstall preserves application data and drift while restoring unchanged owned targets. See [destinations and migration](bundled-applications.md#one-installation-and-removal).

On Termux, Linux and WSL, normal setup also includes the optional git-it component when its submodule is initialized. Preview acquisition for a fresh checkout with `dots files install --with-source git-it --component git-it --dry-run`. See [git-it setup and ownership](plugins.md#git-it).

## Previous application installations

Combined setup installs Anodize, Blastoff and pkgs from `plugins/`. Protected legacy links can be reconciled with `dots files migrate-apps`, which previews by default and applies only with `--yes`. This bounded operation installs application assets without reinstalling other configurations or publishing themes. Backups and original baselines remain available to normal uninstall/undo. See [supported migration layouts](plugins.md#legacy-application-migration).

## Complete command manual

Core setup installs the generated `man/dots.1` as `dots:manual`. Termux uses the detected native prefix's `share/man/man1/dots.1`; Linux and WSL use `~/.local/share/man/man1/dots.1`. Read it with `man dots`; viewers with a custom manual search path may need that directory added explicitly, or can read the repository artifact directly (`mandoc man/dots.1`, or `man -l man/dots.1` with man-db).

The manual is linked by default through the same installer receipt as the command. Existing files and reviewed foreign leaf links are backed up, and correct preexisting links remain unowned. Core-only removal includes an installer-owned manual, restores its original target, and refuses post-install drift. A missing/nonregular manual in a declared `man` directory blocks setup; older/minimal checkouts without that directory remain compatible. Native Windows creates no POSIX manual link and uses the generated wiki command reference. No system package or shell search-path setting is changed. Configuration/menu review: no additional integration is needed beyond existing core selection and preview.


## Shell startup files

The Files component links the normal rc to its tracked source under `shells/`. Preview a single entry with `dots files install --component files --resource dots:bashrc --dry-run`. The [shell guide](shell-init.md#installed-startup-and-first-use) explains login files, profile-local preferences and private overrides.

Setup backs up existing rc files and keeps the original uninstall baseline when replacing a previous standalone copy. A previous whole-directory Fish or Nushell link to this checkout is migrated through a private configuration directory. The new rc links directly to its tracked source. History and Fish universal variables remain private files there. The original checkout data stays intact. A changed bridge is preserved at uninstall. An unrelated parent link blocks migration. Unchanged, installer-created standalone helpers are removed only when their last consumer migrates.

## Fresh-machine bootstrap

Choose one of these commands in a terminal. Streaming executes the remote script before its own reviews. Inspect the script or use a reviewed checkout if you need to verify it first.

```sh
curl -fsSL https://raw.githubusercontent.com/5nik7/dots/main/install.sh | sh
```

Or use Wget.

```sh
wget -qO- https://raw.githubusercontent.com/5nik7/dots/main/install.sh | sh
```

On Windows, run this from a console.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/5nik7/dots/main/install.ps1 | iex"
```

The root `install.sh` and `install.ps1` are standalone. `bootstrap.sh` and `bootstrap.ps1` remain compatible download names. The POSIX stream reads review answers from the controlling terminal. For automation, use an explicit preview and pass `--yes` to a reviewed script when ready. A machine without the runtime can preview acquisition before the full file plan becomes available.

Defaults are public `https://github.com/5nik7/dots.git`, ref `main`, destination
`~/dots` (or the current valid checkout). Override `--source`, `--ref`, or
`--destination` explicitly. A valid existing checkout is reused without a fetch,
reset or update. Fresh acquisition records the commit, uses owned staging and
never replaces an occupied destination or initializes submodules.

Prerequisites are separately reviewed. POSIX uses a supported existing package
manager. Windows prefers WinGet and otherwise offers official, verified Git and
Python installers. The baseline is Python 3.11+ and a compatible native shell.
Anodize selection tests and builds the engine against its checked-in `go.mod` in
owned storage before managed publication. External package changes remain if
later setup fails or is cancelled. `--offline` refuses network preparation;
`--dry-run` acquires nothing. Missing Python can trigger bootstrap delegation.

Both native `install.ps1` and `bootstrap.ps1` disable Python Manager automatic
installation and temporarily remove `PYLAUNCHER_ALLOW_INSTALL` and
`PYLAUNCHER_ALWAYS_INSTALL` while discovering an existing runtime. For legacy
launchers, setting either variable to `0` still enables acquisition. Discovery
restores all three caller values on success or failure; this guard does not
change the separately approved prerequisite preparation step.

Windows bootstrap probes link capability after approval. It can explicitly offer
Developer Mode with the operating system's administrator prompt. `--yes` alone
does not approve this setting: separate interactive approval or
`--developer-mode` is required. Shell configuration never changes the login shell.
Setup discovers each installed PowerShell engine’s all-hosts profile and links the shared `shells/powershell/profile.ps1` there, retaining host-specific profiles. Native scripts
and shared controllers remain the architecture, with portable navigation, Git,
listing, editor and backup helpers and no eager whole-command module import.

Dots `bin`, `scripts`, and generated theme commands lead shell PATH. Selected old
user `~/bin` launchers are reviewed and backed up; package installations and
optional libraries are retained. Core installs `bak` and `dots-link`. Existing Git
mappings include the guarded `gitplatform` companion.

Fresh theme fallback is Catppuccin Mocha; repeats retain the selected theme.
Theme preparation generates family/full-ID POSIX and PowerShell shortcuts.
Blastoff setup prepares the saved theme's Dots palette and links the active
Starship path directly to the selected saved theme (default `dots`). Nonempty
`STARSHIP_CONFIG` selects the destination; otherwise it is
`~/.config/starship.toml`. An existing saved-theme link retains its selection. On Termux, the Files mapping and Blastoff can select the same active file. Combined setup records that link once under its Files mapping, so uninstall can restore its original target.

New setup backups share [the backup catalog](backups.md). `--no-backup`
(`-NoBackup` in `install.ps1`) explicitly discards newly replaced originals,
keeps temporary rollback protection, and preserves older uninstall baselines.
Uninstall reports when a deliberately discarded original cannot be recreated.
Old transaction receipts remain readable.
