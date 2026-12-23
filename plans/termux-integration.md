# Termux integration

**Implemented.** Dots Todo `955fc3556bfc4aaeb01b2fbbbb9f20a1` tracks the [Termux guide](../docs/termux.md), agent discovery, title commands and settings, terminal adapters, alert wording and verification.

## Delivery decisions

### Indicator and title refinements

**Implemented.** Dots Todo `db28ca8385ec402292ee3dbe8f511c40` tracks [shared Codex counts and context values](tmux-status-and-sessions.md#codex-counts-and-context), verified thread titles and the active Neovim buffer. The activity layout keeps the spinner before lowercase `codex` only during work or thinking. Ordinary Neovim shows a project-relative file, a home-relative path or an absolute path. A verified Ctrl+G editor adds a basename after a pipe. Both detail switches default on for all tabs.

**Update Config and the existing Config menu** for defaults, previews, and independent visibility. Keep both title entry points and their data grammar. Existing discovery, six completion providers, shell links and the Neovim configuration deliver the changes. No additional menu, bootstrap step, Windows destination or introduction change is needed. Use isolated Neovim and direct and wrapped tmux clients, including 40/80/120 columns, to verify colors, identity, foreground changes and bounded work. Refresh only with a tmux-only preview. Preserve workers and sessions.

**Verification.** The eleven drawer tests passed with Bash, PowerShell 7 in Termux, the shared controller, standalone command, six completion providers, profile overrides, reset and unchanged JSON. Seven parser cases verified optional run state, explicit and ambiguous names, ID rejection and hostile input. Private sockets checked literal names through the wrapper, adaptive frames, multiple clients, stale signals and editor exit. Isolated Neovim 0.13 tests covered ordinary files, renames, buffers, Ctrl+G and prompt restoration. The editor, Plan signal, view and worker suites passed all 59 tests.

**Performance and rollout.** Five batches of 1,000 synthetic draws with a moving Codex tab and an unchanged editor took a median 84 µs per frame and 5.9 µs for an unchanged draw, excluding tmux I/O. No frame ran process discovery, file lookup or a Codex configuration read. Repeated polls reuse the verified file display and the title layout until their inputs change. The local Wiki was rebuilt and checked. The live Config preview named ten consumers, so publication was skipped. Workers, sessions and attachments were left running. New worker, client and Neovim code loads at their next normal starts. Theme defaults need a later scoped or separately authorized publication.

### Base integration

- Give `dots termux title` and the Termux profile executable `termux-title` one controller. Preview by default. Require a verified local terminal for explicit changes. Use the existing shell, private display and native bar lifecycles. Retain tmux identity, drawer numbering and manual Android names.
- **Add Config controls** for activity, labels, width, separators and adaptive animation. Read resolved profile settings without publishing a new palette. **Update the Config menu** through its shared descriptors. The single title command needs no additional picker. Keep Android typography and placement under Android control.
- **Update alert preferences** for compact or detailed text. Keep delivery policy, hooks and worker activation independent of the menu.
- **Update the Termux profile** with a managed Codex skill link, plus local agent discovery. The existing profile bin path and shell links deliver the launcher and hooks. No bootstrap package, general installer, Windows destination or root README change is needed because initial setup and navigation stay the same.

## Acceptance and remaining device checks

- The nine title tests covered Bash, the native controller, PowerShell 7 on Termux, the profile executable, all six completion providers, profile overrides and reset, plain text and JSON at 40/80/120 columns, literal input, PTYs, private direct and wrapped tmux clients and a running private bar worker. The Termux command catalog passed. A separate existing Fish check for `whch` parent functions still fails. Native Fish title completion worked for both routes.
- The default advances a frame every 400 ms during verified work with one live tab. Private tests checked multiple frames, a steady multi-tab indicator, no repeated writes for unchanged titles, manual overrides, no pane title changes and a live settings update. The existing worker shares its process scan and schedules frames between polls. No extra daemon is needed.
- Plain shells cache program labels per directory. In local isolated Bash, Zsh and Fish samples, unchanged commands took 1–23 ms and directory changes took about 310–520 ms including the helper. Earlier full preference loads took about two seconds under load. Bash uses an existing preexec hook when present. The usual tmux path skips the plain-shell adapter.
- Alert tests used Android stand-ins. The skill passed validation, and a disposable checkout covered link backup, repeat and undo. The requested managed Codex link was installed and its repeat preview was unchanged. The local Wiki was rebuilt and verified.
- Actual Android glyphs, background title toasts and notification delivery remain device checks. Running sessions and workers were left alone. Native Windows PowerShell 5.1/7, Linux and WSL still need native preview and unsupported-write checks. Only Termux has an Android drawer target.
