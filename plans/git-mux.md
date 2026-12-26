# Native Git mux

**Implemented.** The Git family owner is `dots-git-maintenance`.
The [Git commands](../docs/git.md#git-status-for-tmux) render a fresh,
local snapshot from the caller's directory. A shared Python implementation
ships in Dots and in the independently installable git-it plugin. Source
parity is checked whenever the optional plugin is present.

## Decisions

- Dots and git-it expose one escaped tmux segment, plain text or
  [schema-1 JSON](../docs/specification.md#git-mux-snapshot). File counts,
  parent pointers and child worktrees are distinct. Follow verified parents
  and registered descendants of the active checkout without siblings or
  associated Wiki checkouts. Report partial coverage and skip unsafe edges.
- The [tmux controller](../docs/tmux.md#status-rows) prioritizes the active
  worktree at one second. Relatives refresh every five seconds. Only bounded workers call Git for status. Workspace reconciliation resolves
  heading symbols and verified direct parents outside the redraw path. Retain failed readings for at most
  30 seconds and expire host metadata independently.
- The narrowest attached client determines session height. Use each
  client’s actual window, quota and indicator widths. Keep the active branch
  after the window cells. Move the metrics first, then the branch. Related
  details use spare space. Collapse after two polls with four spare cells
  or three polls for closer fits.
- Put the provider icon before the project, each index and marker after its
  heading, and the parent in a separate cell even without a window. Preserve
  native click ranges and attached session numbering. Use bold dark foreground
  for unfocused numbers. Keep child metrics visible while hiding the child
  branch until focus moves there. Use Catppuccin sky for the parent heading
  and sapphire for the child label in Git status, with cyan fallbacks.
  Preserve explicit placement, manual heights and hidden components.
- **Update Config** through the existing [browser](../docs/configuration.md#tmux-git-status).
  Profile settings and semantic styles control roles, metrics and exact local
  path overrides. **No Git menu or popup change** is needed for a status
  formatter. Gitmux remains an explicit option for existing YAML users.

## Termux measurements

The [paired benchmark](../docs/testing.md#native-git-status) ran with Git
2.98.0, Gitmux 0.11.5, Python 3.14 and tmux 3.8a. Both workers included
host selection and the full path from reserving a fresh worker through
reading its result. Measurements in milliseconds use 30 warm samples per
provider and fixture in alternating order after three initial runs.

| Fixture | Native first | Gitmux worker first | Native median / p95 | Gitmux worker median / p95 | Traced Git starts, native / legacy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Clean | 374 | 487 | 371 / 529 | 578 / 954 | 3 / 7 |
| Modified | 323 | 580 | 371 / 473 | 533 / 686 | 4 / 7 |
| Modified and 3000 untracked files | 373 | 530 | 472 / 1079 | 578 / 1834 | 4 / 7 |

The native default passed the refresh and visibility gates. Three consecutive
edits in an attached private client reached the screen in a median of
1.93 s with native and 10.06 s with the previous widget. The respective
maxima were 3.04 s and 10.29 s. These small visibility samples describe
this device. Worker deadlines and system load affect individual results.

Bare Gitmux was faster on its own, at 91, 90 and 103 ms median for the
three fixtures. Fresh full-scope Dots calls took 688, 687 and 756 ms,
and standalone git-it calls took 492, 474 and 506 ms. Adding a registered
child to the large fixture gave 1597 ms median for a fresh Dots call.
Redraws and resizes reuse typed snapshots without launching Git.

## Delivery and verification

- Verify all three paths, static metadata and completion choices on Bash,
  Zsh, Fish, PowerShell, Nushell and Xonsh. Check the plugin's three shipped
  completions, standalone manual, installation, upgrade and removal in an
  owned prefix. No bootstrap build is required. Existing Dots checkout and
  tmux directory links supply the helpers. Native Windows has no new app
  destination.
- Apply the [presentation gate](../docs/presentation.md#acceptance-gate)
  to human output. Test raw and plain data separately, published and reset
  controls, literal Git names, 40/80/120 columns, two private clients,
  detached or hidden sessions and the explicit external provider.
- Maintain canonical guides, generated manual, local Wiki and git-it README.
  The root README remains unchanged because setup and navigation are unchanged.
- Termux and isolated controller checks are local evidence. Pending native
  checks are Bash and attached tmux on desktop Linux and WSL, and
  `dots.ps1 git mux` help, completion, JSON, timeouts and Unicode paths on
  PowerShell 5.1 and 7. The optional Bash plugin and tmux consumer have no
  native Windows runtime.

## Acceptance evidence

The isolated Termux run passed all eight CLI cases, six native widget
cases, five controller cases, 21 Config layout cases and 23 shared widget
cases. The 14 external-provider cases include a focused rerun of the legacy
job test after splitting the shell job from the provider selector. The
published Config test exercises the consumer before and after reset.
Plugin fixtures cover an absent plugin, relocated and installed copies,
explicit selection, upgrades and removal. The six completion providers
returned scope choices and the installed plugin adapters completed
`--scope p` to `parents`.

Dots help uses the existing metadata renderer. The default mux output is
tmux format data. A plain preview such as `󰊤 main !1 ?2 +45-4` is a
single unstyled line. JSON and plain output remained stable with decoration
forced and with `NO_COLOR` and `TERM=dumb`. Tests include empty text outside
Git, merge conflicts, divergence, unavailable children, expiry, recovery,
long names, leading dashes, Unicode and escaped controls. Read-only status
has no mutation preview or confirmation. Private captures verified the
active branch, host, hidden row, resizing and overflow indications.

The command catalog, generated manual, relative file links and full local
Wiki check passed. Regeneration also picked up existing theme and Todo
metadata changes in the manual. No installation or reload of a live
consumer is part of this change.
