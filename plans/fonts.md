# Personal font management

## Updating large font catalogs

**Implemented.** Fonts checks the formatted UTF-8 bytes of each catalog and collection against the existing 32 MiB limit before staging a Store text operation. Retained transactions keep the exact original file for undo. Files reads its own large backup records through the journal reader and can undo earlier retained JSON writes that crossed the 4 MiB catalog limit. No history migration or cache deletion is needed.

The isolated Termux reproduction used a synthetic 4,638,159-byte catalog with 2,139 families and 10,995 glyphs. Bash and the native Python controller completed consecutive updates with offline provider fixtures. Both undo operations restored the exact previous bytes. Regression checks covered version and glyph retention, read-only previews, malformed and oversized metadata, interrupted publication, drift, legacy backup inspection and restore. Live provider refresh and native Linux, WSL and Windows PowerShell 5.1/7 remain unverified.

Two presentation tests still use retired `apps.fonts` keys for Config and completion. Both failures reproduced on the original revision `8142546`. Catalog storage changes leave those interfaces alone.

The Fonts and Files owners share this fix. No menu or configuration integration change is needed because storage limits and recovery are internal. The existing commands, six-shell completions, [presentation contract](../docs/presentation.md), Windows destinations and installer choices stay the same. Setup consumes the shared collection plan. No README change is needed because first use and navigation are unchanged.

## All-users installation on native Windows

**Implemented.** Install accepts `--system` with retained personal, directory
or catalog sources, exact versions, variant selection and family batches.
Uninstall and Undo take the same scope. Machine font bytes live in the Windows
Fonts directory, registrations use HKLM, and the machine collection and journal
are shared across accounts. Shared read access allows preview before elevation.
Applying requires an Administrator PowerShell. The default destination remains
the current user's font library on both frontends.

- **Menu update.** Downloaded fonts offers **Install for all Windows users**
  in its destination picker. The reviewed command carries the selected source,
  version and variant. Uninstall and Undo use explicit commands.
- **No configuration integration change needed.** Installation scope is an
  explicit choice for each operation. The existing Fonts renderer and controls
  cover the scope, registry and elevation details.
- **Delivery.** The Fonts owner maintains shared parsing, native dispatch,
  static help and contextual completion. The root README and bootstrap need
  no changes because installation remains an optional action after setup.
- **Acceptance.** Isolated tests exercise a personal and a machine installation
  of the same family, previews without elevation, repeated installs, mixed-style
  batches, directory sources, ownership conflicts, injected failures, undo and
  drift. The Windows ACL fixture uses the actual Windows security APIs in a
  temporary directory. Bash on WSL tests the unsupported-platform diagnostic.
  Live installation from an elevated shell, font visibility in a second account
  and removal while a native application holds the file remain pending.

## Portable font parsing

**Implemented.** Imports, provider downloads, installed-family selection and setup
read standalone TTF and OTF metadata with the Python 3.11+ standard library.
Stored face records keep their content-derived identities, field order and
variable axes. The internal font revision still determines which installed
desktop styles belong together. Invalid table offsets, lengths and names fail
during staging before installation or activation.

The Fonts maintenance owner covers the shared reader on both frontends. The
existing CLI routes, completions, menus, settings, Windows destinations and
renderers already serve these workflows. No configuration integration change
needed because the parser follows the font format. Core ships the reader
with the checkout, so setup requires only Python 3.11+ for font parsing. The root README
needs no change because the documented bootstrap steps stay the same.

The clean-interpreter regression reproduced the original error on WSL2 and native
Windows before the repair. With the repair, Bash, Windows PowerShell 5.1 and
PowerShell 7.7.0-rc.1 imported the shipped Termux TTF, reported its family and
SHA-256, and returned `unchanged` on repeat through the two launchers. Serialized
face data and revision strings matched fontTools for 86 real TTF and 22 real OTF
files in the available checkout. Generated fixtures cover localized names, CFF
outlines, fractional variable axes and invalid files. On WSL2 the shared
installer also restored exact saved bytes in an isolated Termux-profile fixture
with third-party packages disabled.

For the shipped 2,571,596-byte TTF, nine warm read/parse/hash calls on WSL2 with
Python 3.12.3 took a median 1.09 ms with the shared reader and 5.39 ms with the
previous implementation using fontTools 4.69.1.

The Fonts lifecycle, provider, workflow, setup and presentation checks passed on
WSL2. The directory suite used umask `077` for its export-mode assertion and
the browser suite used a UTF-8 locale in its private tmux server. Their failures
under the host defaults also reproduced on the original source. A separate setup
wizard assertion about empty settings likewise fails on the original source.
Native Termux, native Linux, stable PowerShell 7 and visible desktop activation
remain separate acceptance checks.

## Icon picker and standalone nf

**Implemented.** The core installer supplies the `nf` forwarding shim with
six-shell option completion. The Fonts menu now supports ordered Tab marks,
persistent tmux insertion and a fixed first column. The glyph foreground uses
the existing Fonts glyph style with a theme accent fallback. Zsh fzf-tab
replaces an exact `nf` argument from the cached glyph index. The completion
inherits the fzf-tab frontend, options and palette under `:fzf-tab:complete:nf:icons`.
Config's glyph editor still selects one value. The Fonts and shell guides cover both pickers.
The root README's setup and first commands are unaffected.

Termux checks use real FZF at 40, 80 and 120 columns, two private tmux clients
and the normal Zsh fzf-tab startup. Native Windows PowerShell 5.1/7 and desktop
Linux/WSL terminal checks remain pending.

## Fonts output and configuration pass

**Status: Implemented; native desktop visual checks pending.** Owner: `dots-fonts-maintenance`. Review every Fonts
route and nested selector; preserve lifecycle, native destinations and data APIs.

| Surface | Implementation and acceptance |
| --- | --- |
| Root/list/search/browse/installed | Shared human fields, counts and record separation; configurable summary/full lists; redirected reports unchanged |
| Show/versions/current/targets/directories/defaults | Complete fields, semantic statuses, resource paths and shared width/indent/alignment; provenance visibility affects human details only |
| Update/download/import/export/install/uninstall/upgrade/rollback/pin/unpin/set/use/remove/undo/copy/migrate/restore | Same renderer for review/result, with all planned operations retained; no approval or transaction changes |
| Root/catalog/installed/downloaded/set/source/action/version/variant/face/target/destination/restore selectors | Shared menu spans, icons and configurable descriptions; stable selection IDs and literal action arguments |
| Catalog and glyph previews | Numeric inert snapshots, actual pane-width rendering, optional sample rendering and configurable preview geometry/wrapping; no network or mutations |
| Help/errors/getnf/chnf | Shared styles/layout for human help and diagnostics; compatibility list and exact glyph/path/data contracts retained |

Menu assessment: **update** all Fonts selectors and add Configuration navigation
to the main Fonts popup, catalog/glyph shortcut and launcher Fonts group. Reuse
`dots config browse` for guarded preference editing; no new command route.
Configuration assessment: **add** typed `apps.fonts` display/preview controls and
consumed nullable `colors.fonts.*` styles plus a font icon; **update** consumers
to respect existing CLI/menu formatting, per-entry styles and popup preferences.
Settings inherit defaults → profile parents → active profile. Activation is the
next Fonts invocation/popup; saving these controls never publishes a theme or
sets a font. No separate font-layout or popup-size settings duplicate shared ones.

Sequence: defaults/validation/discovery → shared human renderer → selectors and
previews → isolated configuration/rendering/interaction tests → canonical docs
and wiki. Acceptance includes 40/80/120 columns, color/icons independent, nullable
reset, next-invocation behavior, optional preview tools absent, cancellation,
exact redirected/JSON/path/glyph output, static metadata and both shell dispatch
surfaces. Native Windows/PowerShell and desktop visual acceptance remain pending;
Termux private-client fixtures do not establish those results.

Verification for this pass: all 30 static route help views and generated adapters
checked; Fonts lifecycle 21, directories 13 and application workflows 18 passed.
The workflow menu assertion was updated for described entries and rerun. New
presentation/configuration suite: 10 passed. Private Fonts browsers: 7 passed,
including configured 40/80/120-column layouts and exact originating-client glyph
actions. Shared menus: 18 passed; six focused launcher/static/native handoff checks
passed. Config values 13, styles 7, alignment 9, popup 20 and refresh/live 11 passed.
Five representative redirected reports match the pre-change renderer byte for
byte. Source syntax, generated metadata, Markdown links and whitespace pass.

Performance review caught repeated preference resolution per catalog row. Passing
render-local snapshots through the shared span/painter APIs reduced the measured
1,000-row preparation from 1.553 s plain to 0.168 s plain / 0.519 s with colors
and icons in an owned Termux fixture. No persistent cache or startup work was
added. Metadata previews now render on selection at the actual pane width.
The read-only configuration scanner's Fonts candidates were reviewed against
consumers: storage/app-native rules and provider safety bounds remain with their
existing owners; only display preferences are exposed by this pass.
Local wiki preview/build/check completed; build transaction
`cbc5ee9030de4f44b30083c2513b50f9`, healthy export, no publication. The final
configured-browser check also covers shared `fit` geometry with previews disabled.

**Status: Implemented; native desktop and live activation acceptance pending.** Implements the approved fonts plan for Todo
`1420613a8fb94c28a526104af9eba164`, plus its directory/version follow-up `2ad86387e0e74b998275dd3803aea3f4`.

## Contract

Equivalent `dots fonts` and standalone `fonts` frontends use one Python controller.
Manage per-user fonts on Termux, Linux, WSL and native Windows. Official Nerd Fonts
releases and the Google Fonts repository supply fonts, licenses and exact revisions.
Explicit Update refreshes catalogs; ordinary browsing is offline. Downloads retain
versions separately from installation. Pins prevent upgrades; rollback selects an
exact retained version. One version of a family/variant is registered at a time.
Active Termux-only selections also upgrade/roll back without desktop registration.

Install all styles of a selected Nerd Font/Mono/Propo variant. Set changes explicitly
selected Termux, Kitty, WezTerm, Windows Terminal or VS Code editor/terminal targets.
Preserve sizes, fallback families and unrelated settings. Managed sources retain
ownership; copied targets require receipts and drift checks. Termux uses its local
font.ttf and reloads after commit unless --no-reload is given. Other applications
retain their normal reload behavior. WSL never changes Windows host settings.

Use shared file transactions, retained backups, complete preflight and drift-aware
undo. Extend that engine narrowly for per-user Windows font registrations. Review
mutations interactively; scripted changes require --yes. Dry runs leave no persistent writes.
Imported legacy fonts are copied, preserving originals and unknown provenance.
getnf/chnf become shared-controller compatibility wrappers with documented flags.

Menu assessment: **add** Fonts to the launcher for repeated selection, with font
management and icon search. Keep path, recovery and data interfaces direct.
Use shared FZF/tmux ownership, readers, presentation and cancellation. Actual font
samples use optional ImageMagick/Chafa; absent renderers show labeled metadata.
Icon Enter/Alt-Y copies and closes; Alt-I inserts literally into the verified
originating tmux pane without Enter; Alt-P prints. Outside tmux use copy/print.
No global bindings, privileged installs, font patching or custom variable axes.

## Work packages

1. Catalogs and versioned library: official providers, selective downloads,
   validation, licenses, provenance, imports and offline reads.
2. Installation and recovery (depends on 1): native adapters, pins, upgrade,
   rollback, uninstall, removal and shared-engine undo.
3. App connectors (depends on 2): bounded configuration edits, ownership,
   explicit destinations and post-commit reload reporting.
4. Compatibility (depends on 1–3): import legacy fonts and wrap getnf/chnf.
5. Font popup (depends on 1–3): browse, query retention, details, preview and
   reviewed actions. Icon popup depends on 1's versioned glyph metadata.
6. Acceptance/docs (depends on all): command/completion parity, isolation,
   presentation, canonical references and generated wiki.

## Acceptance

Test provider failures, rate limits, invalid archives/fonts, interrupted downloads,
unknown versions and offline reads. Test collisions, pins, missing upgrade faces,
registration failures, rollback, drift, idempotence and stale plans. Test each app
with comments, fallback settings, links/copies and ambiguous/dynamic declarations.
Use test-owned home/config/state/cache/data/repository roots and private tmux clients.
Check Bash/native controllers, Bash/Zsh/Fish/PowerShell completion, exact data,
40/80/120-column presentation, missing optional tools and cancelled/stale actions.
Follow the [presentation gate](../docs/presentation.md#acceptance-gate).

Run focused font checks plus affected command, native-controller, file-platform,
transaction, profile and menu suites sequentially. Run docs/whitespace checks and
wiki preview/build/check. Record native Linux/WSL/Windows checks as pending unless
actually observed. A real Termux font activation/reload/restoration check requires
separate live authorization; fixtures cannot establish visible device activation.

## Evidence

### Windows terminal font selection

Implemented `--target all-terminals` with the existing Fonts controller,
reviewed transactions and Set picker. Configuration review found no additional
control needed because saved application choices already belong in `fonts.json`.
The selector and static option completions expose the group. The installer
consumes the individual saved file targets. The root README still covers the
same first commands and installation workflow.

Native Windows Set for JetBrainsMono Nerd Font retained 16 existing styles
and configured seven targets. Both Windows Terminal editions resolved the face
for all 19 listed profiles. Fresh Git Bash and MSYS2 mintty processes
reported reading their respective configured files. WezTerm and VS Code
settings were verified on disk. Mintty and classic Console used the Win32 name
`JetBrainsMono NF` from the same TTF. A newly created classic Console reported
that face as its effective default. A second Set preview had zero operations. Visual glyph
rendering in the individual terminal windows remains a separate check.

### Downloaded-font launcher repair

The Downloaded fonts action keeps `fonts browse` in its command route and `--downloaded` in its fixed options. Previously the availability check incorrectly included the flag in the executable name, disabling a working browser. Menu assessment: **update** the existing action mapping; keep its identity, order, popup context and literal handoff. Configuration assessment: **no configuration integration change needed**; command availability is an implementation check, and existing menu styling/placement controls remain unchanged. Primary owner: `dots-fonts-maintenance`, with shared launcher behavior under `dots-menu-authoring`. Both Bash and native Windows argument construction share this mapping; native Windows visual execution remains a separate acceptance check.

Verified on 2026-10-31: the new regression reproduced the false unavailable state before the fix. Six focused launcher checks now pass, covering static availability without provider execution, Bash/native argument construction, literal popup handoff and cancellation, genuine missing-adapter refusal, metadata dispatch and private 40/80/120-column clients. The live downloaded inventory read succeeded, and the corrected static entry reports available on both platform branches. Generated font adapters, 1,232 relative Markdown links and whitespace checks pass. No font downloads or activation were performed for this repair.

### Installed fonts and application defaults follow-up

Same-selection repair: explicitly configured targets are synchronized even when their old target record is identical. This backfills profile retention and preferences for pre-update selections while leaving matching active font bytes untouched. The isolated regression checks preview, exact retained face/version, unchanged active-file inode/mtime, repeat no-op and transactional undo. Menu assessment: no menu change; existing Set actions use the corrected shared controller on both frontends.

Repair verification on 2026-10-30: all 18 workflow cases passed. At the user's explicit request, the existing JetBrainsMono Nerd Font Regular v3.5.1 Termux selection was reconciled through Set transaction `fd1a2c5c3f15467c929978e33e388d5f`. The profile now retains its single TTF and OFL.txt and records the exact default in fonts.json. Stored/active/preference SHA256 values match; the active font's inode, modification time and bytes are unchanged. Reload was skipped. This is live metadata/retention evidence, not a visible device-font reload test.

**Implemented; verified in isolated Termux fixtures, with native desktop acceptance pending.** Agreed goals: inventory/partial retention `843b750136864c10a973e119aa4f4b9b`; action menu/transfers `66ce98cf1b284eae86600b89a8a945f2` (depends on inventory); app retention/preferences/Restore `db437e53aa064cc3b585103cd8701bae` (depends on both).

Plain interactive fonts opens an action menu; direct browse/query and existing JSON/plain interfaces remain available. Menu assessment: update the main Fonts menu and launcher with installed, Set, downloaded, defaults and Restore workflows. Copy/Migrate and batch install belong in selection actions; recovery remains a direct reviewed command. Installed discovery is explicit, bounded and never part of startup/help/completion.

Copy preserves originals. Migrate adopts proven user-owned installations with receipts/backups and preserves lookup paths using POSIX links or native Windows copies/registrations. System/package-owned or uncertain sources are copy-only. Transfers preflight the whole selection and skip identical content. Extend partial version retention additively, preserving existing files, provenance and history.

Set/use --target retain one TTF for Termux and the chosen family variant's styles for desktop apps in the active profile fonts directory. Preserve the prior custom Termux font on first replacement. Missing selected catalog versions download before mutation. Store exact app choices in profiles/<active-profile>/fonts.json; explicit Restore uses them without upgrading or running during startup. Missing app configs retain existing managed/explicit-config requirements. Store, native registration, app config, preference and inventory writes share one transaction.

Acceptance covers independent stores, partial/full expansion, batch conflicts, ownership, installed-source drift, exact restore, missing imports/download failures, rollback, idempotence and multi-app updates. Use owned roots and private tmux at 40/80/120 columns; maintain Bash/native PowerShell metadata/completion/data parity. Update canonical docs and wiki. Native desktop/device activation remains a separate acceptance check; no live activation, commit or publication is included in implementation verification.

Follow-up verification on 2026-10-30:

- Original fonts: 21 passed; installed/app workflows: 17 passed; directory lifecycle: 13 passed; private tmux/FZF: 6 passed, including the new action menu at 40/80/120 columns, client isolation and cancellation. Workflow cases include partial expansion, original Termux preservation, desktop variant styles, exact-face inference, batch conflicts/no-ops, copied/migrated ownership, migration undo/cache refresh, exact Restore after absent remote state, missing local imports, failed downloads, Windows registration adapters and rollback after preference-write failure.
- Bash CLI: 24 passed; shared native controller: 16 passed and one unavailable-runtime skip; launcher: 21 passed; local completion: 6 passed. Total focused and affected suites: **124 passed, 1 skipped**. Windows registration fixtures use test-owned paths and registry substitutes, not a native Windows session.
- Generated adapters, Python/Bash syntax, 246-command metadata validation, whitespace checks and 1,105 relative Markdown links in 143 files passed. Source documentation and the local generated wiki are synchronized; wiki transaction `cf2e85aaf6704ba4ac13a183870c23c2` passed the export check. No publication occurred.
- Logs: `/data/data/com.termux/files/usr/tmp/dots-font-workflow-checks-kxpvgrjj`. No startup/discovery path was extended; installed-font discovery remains explicit. Tests now own the Dots checkout as well as HOME/XDG roots, including any profile preferences and retained payloads. No live fonts, app settings, reloads, commits or pushes were changed. The native/device checks listed below remain pending.

### Directory follow-up

Todo `2ad86387e0e74b998275dd3803aea3f4`: **Implemented and verified in isolated Termux fixtures; native desktop acceptance pending.**
The user selected storage-only directory installs, with explicit use/set activation.
Add backend-owned DOTFONTS, plus `--directory` accepting a backend font variable
or its absolute path. Keep the default user library unchanged. `directories` lists
destinations; the existing browser gains a directory chooser and preserves scope.
Menu assessment: update the font browser for repeated destination/version selection and add the read-only directory report to its launcher submenu; keep recovery commands direct.

Use the existing collection journal, with a separate inventory for each normalized
destination and payloads under its `.dots-fonts/library` directory. Retain version
records after explicit uninstall, including provenance/checksums and availability.
Directory update/upgrade stores new versions without activation. Explicit use copies
the selected payload into the user library and registers it; set applies named app
targets (Termux-only Set need not register desktop fonts). Store, user-library and
activation changes share one transaction; origin references expose active selections
per directory. Removing a directory copy never removes an activated user copy.

Test separate directories, exact versions, history after uninstall/reinstall,
activation origins, dry runs, stale manifests/collections/payloads, rollback and
idempotence. Verify Bash/native controllers and all generated shell environments,
completion, private popup handoff, source docs and wiki. Native desktop/PowerShell
and live font activation remain separate acceptance checks. Preserve unrelated
work, including existing deletions beneath the repository fonts directory.

Directory follow-up verification on 2026-10-30:

- Corrected the shared variable to **DOTFONTS** at the user's request. The backend exports it as `<checkout>/fonts`; literal directory selection and completion use the same model. No alias for the earlier spelling is emitted.
- Directory lifecycle: 13 passed; original font suite: 21 passed; private tmux/FZF browser suite: 5 passed, including Alt-D and 40/80/120-column rendering. Backend: 14 passed, including the corrected variable, override refusal, native exports, checkout switching and reload.
- Across these and profile config/profiles, shell environment/init, Bash/native CLI, launcher and local completion suites: **168 passed, 19 skipped**. Skips retain existing unavailable-runtime/optional-fixture boundaries. Directory Windows lifecycle uses owned POSIX destinations and mocked registrations on Termux; the existing font suite separately exercises Windows-path registration validation.
- Generated font adapters and syntax checks passed; static metadata validated 241 commands. Relative Markdown checks validated 1,105 links in 143 files; whitespace checks passed. The local wiki was rebuilt and checked, with final transaction `ee6b8d6f8abf43258b530fc0c257e0e5`. No publication occurred.
- Startup comparison used disposable public fixtures and the pre-follow-up backend. The first 20 alternating warm samples measured Bash 62.182/67.778 ms and Zsh 298.949/324.166 ms (before/after). A 40-sample repeat measured Bash 76.933/60.416 ms and Zsh 330.967/329.033 ms. The direction did not reproduce; device/load variation limits conclusions. Warm initialization still passed with Python removed from fixture PATH. Single cold observations ranged 650.831–1,096.315 ms for Bash and 961.781–1,515.716 ms for Zsh; these are not cold-start guarantees. The backend change adds one scalar without new startup discovery or cache inputs.
- Evidence: `/data/data/com.termux/files/usr/tmp/dots-font-directory-checks-u34771rf` contains suite logs and both timing runs. No live font installation, app activation, shell reload, commit or push was performed. Native PowerShell 5.1/7 and visible Linux/WSL/Windows/Termux activation remain pending as described below.

### Original font feature evidence

Recorded on 2026-10-30 in Termux, with owned HOME/XDG roots and private tmux clients:

- `tools/test_fonts.py`: 21 passed. Includes provider/archive/license fixtures,
  imports, idempotence, pins, active Termux upgrade/rollback, drift, shared registry
  rollback, managed links/copies, CRLF/comments/fallback preservation, literal Lua
  refusal, legacy flags, optional dependency failures and exact data output.
- `tools/test_fonts_browser.py`: 4 passed. Actual FZF/tmux at 40/80/120 columns;
  exact-client isolation, Esc, Enter/Alt-Y copy through a test clipboard, Alt-P
  exact print, and Alt-I literal insertion without Enter in a test shell.
- Actual ImageMagick/Chafa rendered the synthetic font. fontTools 4.68.0 was loaded
  from a temporary test dependency directory; no global package installation.
- Direct HTTPS smoke checks loaded 2,138 official families and 10,995 glyphs.
  Google `ofl/abel` at commit `6157dfaa640ca5738b4d1a7070fe389c3036d7fc` validated
  one face plus OFL.txt. Nerd Fonts v3.5.1 ProggyClean validated nine faces,
  Licence.txt and Mono/Nerd/Propo variants. Downloads stayed in temporary roots;
  the smoke process bypassed the environment's package proxy. Runtime requests
  retain normal configured proxy behavior. A separate request through this
  execution environment's configured proxy failed; no proxy settings were changed.
- File-platform: 5 passed; shared file operations: 22 passed. Installation:
  27/28 passed, including the new standalone fonts install/repeat/restore case.
  Adapter suite: 5 passed, 5 native-platform skips. Bash CLI: 24 passed; shared
  native controller: 16 passed, 1 unavailable-runtime skip. Launcher: 21 passed;
  local completion: 6 passed. Native PowerShell was not available on this host.
- Wiki generation: 18 passed. Wiki Git workflows: 9/10 passed. Relative Markdown
  links, generated fonts adapter checks, static command metadata, Python/shell
  syntax and whitespace checks pass. Canonical font docs and wiki mapping were
  added; the local wiki was rebuilt and checked, without publication.

Broader failures were preserved and reported: the WSL full-checkout installer
republishes theme pointers on its second apply (also reproduced alone; its existing
bundled-only test documents that baseline exception). The wiki Git all-mode fixture
is blocked by push host/namespace ownership for its disposable remotes. Neither
failure identifies a fonts path, and neither policy was weakened to pass tests.

Pending acceptance: actual PowerShell 5.1/7, native Windows HKCU/font visibility,
locked-file recovery, Windows Terminal/VS Code/WezTerm and native Linux/WSL desktop
rendering. A visible Termux font activation/reload/restoration test still requires
live authorization. Mocked registry and private-terminal evidence do not establish
those results. No live fonts, commits or remote publication were changed. Todo progress for the selected follow-up is tracked separately through the Todo CLI.
