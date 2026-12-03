# Theme plugins

Dots runs the active profile's selected integrations after successful theme publication.
Ordinary themes and Anodize themes use the same publisher and plugin runner.
The four bundled profiles select Pywal. Newly discovered user hooks require explicit enablement.

```bash
dots theme plugins
dots theme plugins list
dots theme plugins doctor
dots theme plugins enable gtk
dots theme plugins enable qt6ct
dots theme plugins run
dots theme plugins run gtk
dots theme plugins disable gtk
```

Enable and disable change selection only. Enabling a user hook is approval to run
that trusted file with your privileges on future publication or explicit runs.
Review its contents first. Disabling stops future execution: it neither deletes
generated files nor restores previous application settings. A named disabled
plugin cannot run; enable it explicitly first.

`list`, `doctor [NAME]`, and `run [NAME]` accept `--json`. Their stdout is one
schema-1 object with `action` and `plugins`; per-plugin records contain `name` and
either discovery fields (`origin`, `file`, `enabled`, `availability`, `problems`)
or run fields (`status`, `detail`, and an exit code when a child ran). Successful
managed writes also report a transaction ID. Diagnostics and bounded hook output
go to stderr. Human views use Dots presentation and delayed progress; set
`DOTS_PROGRESS=never` to suppress animation. No Gum/FZF dependency is required.

Doctor inspects hook syntax, publication data, dependencies and app write plans;
it does not execute hooks, create state, or recover transactions. Missing optional
apps are availability warnings; malformed selections, ambiguous names, syntax
errors and unsafe/drifted managed targets return failure. Custom hook dependencies
cannot be inferred: the hook must check its own requirements.

## Selection and discovery

- Selection: `theme-plugins.json` beside the active profile manifest.
- Custom hooks: `hooks/theme-set.d/` inside the resolved profile.
- Bundled scripts: `lib/dots/themes/plugins/` in the Dots source checkout.
- Execution lock and app ownership receipts:
  `${XDG_STATE_HOME:-$HOME/.local/state}/dots/theme-plugins/`.

Selection/hook readers retain legacy user-config fallback until [configuration migration](profiles.md#migrate-existing-configuration). Enable/disable saves into the active profile. The selection file is schema 1 with an `enabled` object mapping logical names to
`bundled/FILENAME` or `user/FILENAME`. Prefer enable/disable over hand editing.
Those commands serialize updates and atomically publish the file. Scripts are
never renamed, copied, or deleted by selection changes.

Name custom hooks `NUMBER-name.sh` on Termux, Linux and WSL, or `NUMBER-name.ps1`
on native Windows. The name begins with a lowercase letter and continues with
lowercase letters, digits or hyphens. Use just the name in CLI commands.
Order is numeric prefix, then filename (so `2-early.sh`
precedes `10-later.sh`). Files need read permission, not executable permission.
Hooks and their parent directories must not be symlinks; special files are refused.
Roots may contain spaces or Unicode, but must be absolute and exclude controls.

Duplicate logical names, including collisions with bundled plugins, are errors.
An enabled file that disappears is reported, not forgotten. Disable it before
renaming; a different filename does not inherit approval. Editing an already
enabled trusted file keeps it enabled. This is a trusted-file convention, not
protection against a malicious user concurrently replacing their own files.

Downloaded themes are **data only**. Dots never discovers hooks in a theme source,
theme download, or generation, and never executes `colors.toml` or template code.

## Publication and failures

New generations run enabled plugins once after the publisher has committed its
palette, pointer and existing fixed connectors. This includes `dots theme set`
and `anodize apply`. An unchanged set/apply remains a no-op. Explicit
`dots theme refresh` retries plugins even when the generation is unchanged.

No hook runs during a failed publication, preview, dry-run, listing, doctor,
help, completion, or Anodize create/edit/save/export. Existing Fish/FZF, tmux,
Kitty, Termux, btop, bat and Yazi paths retain their existing owners.

Refresh and manual runs read the committed generation through the `current/theme`
link in the Dots state directory. On Termux, Linux and WSL, the path is
`${XDG_STATE_HOME:-$HOME/.local/state}/dots/current/theme`. On native Windows
the default is `%LOCALAPPDATA%\dots\current\theme`. The runner accepts the Windows extended-length
spelling of the link target and verifies that it names a generation directly under
`themes/generations` before running hooks. The publisher's nonblocking lock pins
the generation during execution. Manual runs acquire it before the plugin lock.
On Termux, Linux and WSL, automatic hook runs retain the publisher lock after commit.
Enable/disable acquire only the plugin lock. Conflicting mutations fail with
retry guidance rather than waiting. Read-only Dots commands remain lock-free.

Each custom hook runs in a separate noninteractive Bash or PowerShell process
with stdin closed, the user's home as its working directory, and no inherited lock descriptors. `BASH_ENV`, `ENV`
and exported Bash functions are removed. Exit 0 means success, 77 means skipped,
and other statuses mean failure. Later hooks still run after an individual
failure. At most 16 KiB of each hook's combined output is retained in memory for
diagnostics; output/environment are not persisted as logs.

Manual run returns 1 if any hook fails (skips succeed). An automatic failure warns
that the theme remains published and points to `dots theme plugins run` or
`dots theme refresh`. Existing reload-failure and explicit wallpaper-failure
semantics remain unchanged. Interrupting a run stops its owned child process
group and releases locks; detached processes are outside that cleanup guarantee.
An interruption can leave hooks unrun or partially applied. Retrying reruns the
selected hooks, including earlier successes; custom hooks should be idempotent.

A recursion marker refuses plugin-triggered theme publication, plugin runs and
enable/disable changes. Hooks may call read-only commands such as
`dots theme current` or `dots theme plugins list`. This guard is not a sandbox:
trusted code could deliberately unset it or bypass Dots entirely.

**Custom hooks run with your privileges.** Arbitrary external effects are not
sandboxed, journaled, or automatically reversible. They run outside the core
publication transaction; Dots never claims theme rollback reverses those effects.
Use a bundled managed adapter for Dots-owned application writes.

## Hook authoring and palette mapping

```bash
# ~/.config/dots/hooks/theme-set.d/30-local-preview.sh
command -v my-local-preview >/dev/null || exit 77
my-local-preview --background "$primary_background" --palette "$DOTS_THEME_PALETTE"
```

Then explicitly enable it with `dots theme plugins enable local-preview`.
Ordinary inherited environment and PATH remain available, except the Bash startup
injection variables above. The runner adds:

| Variable | Meaning |
| --- | --- |
| `DOTS_THEME_ID`, `DOTS_THEME_MODE` | Published identity and `light`/`dark` mode |
| `DOTS_THEME_DIR` | Pinned immutable generation directory; do not write here |
| `DOTS_THEME_PALETTE` | That generation's `palette.json` |
| `DOTS_THEME_CURRENT` | Stable published theme path |
| `DOTS_THEME_PLUGIN` | Logical plugin name |
| `DOTS_THEME_REASON` | `set`, `refresh`, or `manual` |
| `DOTS_THEME_PLUGIN_RUNNING` | Recursion guard; leave it set |

Colors come from the existing normalized `colors` map, not application configs.
The following source-compatible names contain lowercase six-digit hex **without
`#`**:

| Compatibility name | Published normalized color |
| --- | --- |
| `primary_background`, `primary_foreground` | `background`, `foreground` |
| `cursor_color` | `cursor` |
| `selection_background`, `selection_foreground` | Same-named colors |
| `normal_black`, `normal_red`, `normal_green`, `normal_yellow`, `normal_blue`, `normal_magenta`, `normal_cyan`, `normal_white` | `color0` through `color7`, respectively |
| Corresponding `bright_*` names | `color8` through `color15`, respectively |

Each also has an `rgb_` counterpart, such as `rgb_primary_background`, formatted
as decimal `r, g, b` (including spaces). No upstream runtime sourcing is needed.
This compatibility covers color variables, not upstream notification, shade,
installer or Omarchy helper functions.

## Bundled integrations

### GTK 3: `gtk`

Selected because Dots tracks GTK 3 settings using an Oomox theme. Requires
`gtk-launch` and an existing `gtk-3.0` config directory. Copies the generated
named-color CSS to `gtk-3.0/dots-theme.css` and inserts a single marked import in
`gtk.css`, preserving other CSS. Existing font, icon, cursor and theme selection
settings remain intact. Oomox/GTK themes consuming those names can use the palette;
styles hardcoding colors may not. This is GTK 3 support, not a GTK 4/libadwaita
styling guarantee. Restart affected apps as needed; no desktop setting or process
is changed. See [GTK user CSS](https://docs.gtk.org/gtk3/class.CssProvider.html) and
[named colors](https://docs.gtk.org/gtk3/css-overview.html).

### Qt6ct: `qt6ct`

Selected because Dots tracks Qt6ct color schemes. Requires `qt6ct` and an existing
`qt6ct` config directory. Copies the generated scheme to `qt6ct/colors/dots.conf`
and changes only `[Appearance]`'s `custom_palette` and `color_scheme_path` keys.
Other settings/comments remain intact; ambiguous duplicate sections/keys refuse
the operation. The palette includes QPalette roles 0–21, including Accent, and
uses muted foregrounds for disabled controls.

Your desktop session must select Qt6ct (normally `QT_QPA_PLATFORMTHEME=qt6ct`);
doctor reports when that variable is absent. Dots does not change the session or
restart apps. See [QPalette roles](https://doc.qt.io/qt-6/qpalette.html) and the
[Qt6ct reader](https://github.com/trialuser02/qt6ct/blob/master/src/qt6ct-common/qt6ct.cpp).

### Managed-write guarantees

Both adapters render through the existing template system and install **copies**,
not links to the moving current pointer. Disabling therefore leaves app output
fixed. All target changes and ownership receipts use the existing file Store:
complete preflight, digest guards, retained backups, journaled atomic replacement,
reverse rollback, interrupted recovery and drift-aware undo. An identical run
creates no new transaction or app writes.

Unrelated changes outside the managed import/Qt keys survive later runs. Changes
to generated output or managed registration refuse replacement. Unknown generated
files, symlink targets/parents and special files require manual review. Receipts
do not authorize following links back into tracked source directories.

Successful writes report transaction IDs. Use `dots files history`,
`dots files undo ID --dry-run`, and the existing confirmed undo/recover workflows
for deliberate restoration. Disable first if restoration should persist across
future theme publications. Undo compares installed objects and refuses drift;
custom hooks have no corresponding undo guarantee. See [managed files](files.md).

## Provenance and limits

Inspired by the locally inspected Theme Hook Plugin Manager at revision
`d244119418cc8bc02c04abc803f0c6d346bfa0ed`. Its `thpm run` delegates to Omarchy;
Dots owns execution itself. No license grant was found in that reference checkout,
so this implementation and its templates were independently authored without
substantial source copying. See [provenance](../lib/dots/themes/plugins/SOURCE.md).

Bundled updates arrive with normal Dots source updates. Remote plugin installation,
self-update, upstream uninstall behavior and automatic restoration on disable
are not implemented. The bundled GTK and Qt6ct integrations run on Termux, Linux
and WSL. On native Windows the runner supports PowerShell hooks and the bundled
Starship, Pywal and Windows color adapters. Desktop appearance requires separate live acceptance.

### Pywal template export

The bundled `pywal` adapter passes the committed generation's `pywal.json` to the installed `wal` executable on Termux, Linux, WSL, and native Windows. It invokes `wal -n -q -s -t -e -f <absolute-scheme-path>` and suppresses the process's stdout and stderr. These flags skip wallpaper changes, terminal escape-sequence delivery, TTY changes, and desktop reloads. Wal still updates its ordinary template cache, including its cached palette and terminal sequences. [Pywal16 command implementation](https://github.com/eylles/pywal16/blob/master/pywal/__main__.py)

Use `dots theme plugins doctor pywal` to check availability, `dots theme plugins run pywal` to retry an export, and `dots theme plugins disable pywal` to stop future exports. A missing executable is a skip. A failed export leaves the Dots theme published and can leave partial output in Wal's cache. Correct the problem and rerun the plugin. Pywal owns those cache files and regenerates them on the next successful export. When the selected theme is `pywal16-current`, the plugin skips the export to preserve the source palette. [Template paths and import behavior](themes.md#pywal-template-export)

`dots theme files info pywal.json` shows whether the 19 cached colors match the published scheme. For a scripted check, `dots theme files check --app pywal --consumers --json` includes that comparison and the general inventory findings. For a missing or stale custom output, run Wal manually with `-n -s -t -e -f` and the path from `dots theme files path pywal.json` to see Wal's template diagnostics.

### Windows accent and Explorer background

Native Windows supplies two independent plugins. Each runs when selected in the active Windows profile. Preview the target colors and selections with `dots theme refresh --dry-run`. Use `dots theme plugins doctor NAME --json` to inspect an adapter and its requirements.

- `windows-accent` reads the effective system accent for the current Windows user. It selects manual colorization when needed, applies the palette's `accent` and checks the RGB value through Windows. The setter uses a private Windows interface and checks the exact x64 `uxtheme.dll` hash before writing. A Windows update can therefore require a compatibility update in Dots. The adapter changes the color preference independently of the wallpaper and desktop theme file.
- `windows-explorer` uses the palette's `background` for an opaque backdrop via an `explorer.exe` rule in Windhawk Translucent Windows. The mod must already be installed and enabled, and the calling process needs write access to its machine settings. Explorer shares a process with the taskbar. Before keeping the plugin enabled, compare a blank area in ordinary folders in Details and icon views, focused and unfocused. Compare the taskbar with the accent held constant. If either check fails, disable the plugin and restore the previous rule.

For an Explorer trial, run `dots theme plugins enable windows-explorer` followed by `dots theme plugins run windows-explorer`. Each Windows color plugin reports its own transaction directory after a change. Disable the relevant plugin before restoring its receipt, so the next refresh respects your choice. From the Dots source checkout, substitute the directory printed by the matching plugin. The accent receipt retains the previous color preference, automatic colorization setting, accent palette and Desktop Window Manager colors. Restore it with:

```powershell
dots theme plugins disable windows-accent
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\lib\dots\windows_accent.ps1 -Action Restore -StateDirectory 'DIRECTORY_FROM_RUN'
```

To restore the original Windhawk Explorer rule:

```powershell
dots theme plugins disable windows-explorer
python -B .\lib\dots\windows_explorer_colors.py --action restore --state-directory 'DIRECTORY_FROM_RUN'
```

### Starship and Blastoff: `starship`

The bundled adapter requires Starship on PATH and an existing active configuration or saved `dots` theme. It is disabled by default; enable it with `dots theme plugins enable starship`, then run `dots theme refresh` or `dots theme plugins run starship`. Existing plugin discovery/completion includes its name; doctor previews target changes without writing.

`default/themed/blastoff.toml.tpl` produces a palette-only `blastoff.toml` in each publication. Its `palette = 'dots'` selection accompanies `[palettes.dots]`, with exact semantic names such as `accent`, `blue`, `error`, and `muted`. `git_*` names contain resolved Git foregrounds, including configured overrides; this adapter does not apply Git background/attribute fields. The literal template token `{{ git_colors_starship }}` expands those names. Palette values are hex colors or `reset`.

The active target is nonempty `STARSHIP_CONFIG`, otherwise `~/.config/starship.toml`. Saved theme storage is nonempty `BLASTOFF_HOME`, otherwise `~/.config/blastoff`; only `themes/dots.toml` is considered. These are Starship/Blastoff path conventions, independent of XDG_CONFIG_HOME. Missing targets are not created. Each existing file is updated only if its root selection is `palette = 'dots'`; the saved theme remains fresh even while another active palette is selected.

Generated palette entries and existing single-line Git symbol fields are updated. Extra user-defined colors survive; other palettes and unrelated module settings remain intact. Supported input is an explicit `[palettes.dots]` table (including quoted table keys); when no Dots table exists it is appended. Existing inline/dotted-key representations are refused if a change is needed. The updater tokenizes table boundaries outside comments, multiline strings and arrays, validates TOML before/after, and verifies that no unrelated values changed. Matching colors and symbols cause no write.

Configured symlinks are preserved: their physical targets and every traversed link are guarded against drift. The adapter acquires Blastoff's storage and active-file lock directories, never removes someone else's lock, and applies both changed files through the retained-backup file transaction engine. Malformed input, unsafe objects or concurrent edits prevent application; interrupted transactions use `dots files recover`. A hard interruption can leave a Blastoff lock directory for manual inspection. Plugin failure does not roll back the published theme; retry after resolving the reported problem.

The saved personal theme preserves layout and module enablement. Git branch/status symbols come from shared `icons.git.*` preferences, with optional `icons.starship.git.*` overrides; symbols are escaped for native Starship format strings. Unusual multiline symbol definitions are refused before mutation. Language/build styles use blue, cloud/container styles cyan, infrastructure/VCS styles magenta, secondary information muted, and success/warning/error green/yellow/red. Git status components use individual shared roles. All style-bearing built-ins supported by installed Starship 1.26.0 are covered; modules without style controls need no extra settings. The battery preset is commented because this Termux build lacks the battery module. `git_repo_owned` is available in the palette, but no custom ownership-detection command is added to Starship.

Use Blastoff normally to activate the saved theme; its backups/provenance remain authoritative. Later Dots palette writes are external edits and may produce Blastoff's modified/source-changed indicators. The adapter does not forge provenance hashes or overwrite the previous `blastoff` theme. No shell restart is needed; colors appear at the next prompt.
