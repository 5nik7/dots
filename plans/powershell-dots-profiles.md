# PowerShell startup, palettes and named profiles

**Implemented on 2026-12-24.** PowerShell keeps its prompt, shortcuts and tool
activation. Cache reads tolerate Windows sharing failures. Setup separates
Scoop's Bat package from managed configuration. The [Dots module](../docs/powershell.md#dots-powershell-module)
replaces the optional Catppuccin source. [Named overrides](../docs/profiles.md#named-overrides)
preserve the platform profile and its resource paths.

## Ownership and delivery

- The shell, files and theme maintainers own the generated startup cache, safe
  Windows destinations, managed module links and inert palette index. PowerShell
  5.1 and 7 discover Dots on demand. Measure profile startup before and after
  under the same fixtures, aiming for a 25% warm improvement per engine. Check
  first use, tool activation, all packaged palettes, user themes and Catppuccin
  compatibility before retiring the submodule. Preserve its Git objects and
  the separate Documents checkout. Use the transaction journal for live links.
- The profile family (`dots-profile-maintenance`) owns `create`, `edit`,
  `activate` and `deactivate`. Use static metadata, existing discovery and
  shared Python controllers for Bash and native PowerShell. Check route
  collisions, help, redirected JSON, diagnostics, completion on Bash, Zsh,
  Fish, PowerShell, Nushell and Xonsh, and the generated manual. Use shared
  headings, semantic colors, plain fallbacks and existing prompt adapters.
- **Update configuration integration.** Reuse typed settings, environment and
  flat mapping validation in a sparse checkout layer above platform and distro
  values. Keep explicit environment overrides. Reuse existing layout, color,
  icon, spacing, style and placement controls. No new appearance settings.
- **Update the profile menu.** Use stable literal IDs and the same preview,
  confirmation, cancellation and Back behavior for direct and guided routes.
  Hand off settings and files to their existing editors. Keep popup ownership
  in the shared menu. Module commands use the same operations and need no
  separate menu. Startup and Bat destination fixes add no new control.
- **Update installation.** Map the module into the native user module directories
  and prewarm palettes after apply. Selection alone installs no files, packages
  or themes. No README change needed because the initial setup commands and
  navigation are unchanged. Update canonical guides and rebuild the local wiki.

## Safety and acceptance

Use temporary homes and state roots, including paths with spaces and Unicode.
Verify strict names, secret handling, inherited settings and files, unchanged
profile paths, native state separation, stale selection recovery, idempotence,
drift checks, rollback and undo. Preview must write nothing. A selector is
local to the checkout and platform. Guard shell caches for selection changes
and data edits. Exercise Windows and WSL separately. Native Linux and Termux
checks remain pending until run on those systems. Preserve unrelated changes.
Only the requested module links and disposable caches are in scope for live setup.

## Windows setup follow-up

**In progress.** Windows Defender removed a verified Anodize executable and its
transaction copy during a later install. Check the failed journal against every
original target. Keep the quarantined files unavailable. Distinguish a clean
first build from a missing executable with an intact verification record for
the selected sources. Skip that optional component in an implicit Windows
plan, preserve its receipt entries, and refuse explicit requests before other
preparation effects. Identify failed executable payloads by transaction and
destination, with recovery status. Never retry a blocked executable.

No configuration integration change needed. The existing component selector,
saved choices and shared human output controls cover this case. Keep the
current setup menu, commands, completions and popup routes. The root adapters
share the controller. Test missing payloads, receipt retention, dry-run purity,
replanning and rollback with disposable data on Windows and POSIX. Use native
Windows previews only on the affected host. Document the exception in the
installation guide. The quick start and README navigation stay the same.

## Acceptance record

- Full Windows previews through Desktop, Core and Preview reported the managed
  Bat directory and both installed module links unchanged. Applied only
  `dots:powershell-module` through the installer after its two-target preview.
  Preserved the separate Documents checkout. Git retains the former submodule
  objects at the recorded gitlink. No packages, registry settings, theme or
  profile selection were changed on the host.
- Reproduced access denial, read/write sharing failures and concurrent refresh
  in isolated roots. The original live failure was transient or already gone on
  inspection. The rebuilt cache passed its SHA-256 check. All three installed
  engines read the profile without errors and left the Dots module unloaded.
  Console checks covered Starship, zoxide, shortcuts, PSReadLine and Vi keys.
  The installed mise reported its trust warning and a Desktop directory-hook
  warning. Repeated hook checks used an isolated provider. No trust was granted.
- All 14 module cases passed per engine. They cover color methods, both exports,
  output, autoload, custom and dynamic palettes and management commands. Verified
  the original four flavors and 104 colors against the independent checkout.
  On the host, all 34 available palettes loaded with PATH empty. The remaining
  dynamic ID requires a Pywal export. An owned fixture exercised that input.
- Profile overrides passed 11 cases per Windows engine and all 12 in WSL Ubuntu.
  A second end-to-end module run used the checkout's Windows definition and
  registry in a disposable tree. All three PowerShell engines retained the
  base manifest byte for byte and exposed all 50 mappings after activation.
  The POSIX case sources Bash and Zsh across activation, edits and deactivation.
  The dispatcher validated 350 external commands and the static completion
  audit covered 1,261 contexts. WSL also passed the profile, file mapping,
  rename, menu launcher and wiki suites. The broader config run had nine
  failing methods reproduced on the unchanged baseline across menu, alignment,
  layout and completion. These include tmux hook and glyph quoting differences.
  Separate native Linux, Termux, Fish, Nu and Xonsh checks remain pending.
- Regenerated the manual from static metadata, including earlier route changes
  missing from the checked-in reference. Validated relative documentation links
  and rebuilt the local wiki after preview. The wiki check found no drift.
  No publication was requested.

## Performance measurements

Ten fresh redirected processes per engine after the initial sample, with
prepared fixture caches, no Python on PATH and a fixed editor. The lean run
excludes PSReadLine and optional tools. Compare against `fa45c31b` with the
same harness. These times measure the copied profile body in milliseconds.

| Engine | Before | After | Reduction |
| --- | ---: | ---: | ---: |
| Windows PowerShell 5.1.26100.10248 | 1514.48 | 438.96 | 71.0% |
| PowerShell 7.7.1 | 622.52 | 327.36 | 47.4% |
| PowerShell 7.7.0-rc.1 | 649.29 | 345.22 | 46.8% |

A second serial comparison used `tools/bench_powershell_profile.py --starship`.
Both snapshots ran the same harness and the installed Starship executable
with a disposable configuration and stubbed job discovery. Each of the ten
warm samples per snapshot rendered the prompt once and used the prepared
environment. Times in milliseconds start at entry to the copied profile and
end at the first rendered prompt. The wall time columns also include process
launch, reporting and exit. These redirected checks exclude real desktop
rendering, user integrations, zoxide and mise.

| Engine | Before | After | Wall before | Wall after |
| --- | ---: | ---: | ---: | ---: |
| 5.1 | 1761.29 | 512.83 | 2076.45 | 829.65 |
| 7.7.1 | 825.68 | 500.09 | 1214.78 | 882.98 |
| 7 Preview | 852.52 | 493.65 | 1235.94 | 864.11 |

Palette medians in milliseconds across five fresh processes with a warm index
in an owned path containing spaces and Unicode. Each process used a direct
manifest import, then timed the first Mocha lookup and 200 repeated calls.
PowerShell's module search by name is outside the import measurement.

| Engine | Import | First Mocha | Named lookup | Published lookup | Held color Hex() |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5.1 | 57.58 | 163.04 | 0.818 | 0.369 | 0.00306 |
| 7.7.1 | 68.73 | 98.85 | 0.458 | 0.350 | 0.00249 |
| 7 Preview | 71.17 | 104.52 | 0.437 | 0.312 | 0.00245 |
