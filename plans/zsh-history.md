# Zsh history maintenance

**Status — Implemented.** On-demand review covers the current user's
`~/.zsh_history` under `dots zsh history`. Top-level history is reserved and
Cleanup history already describes deletion receipts. The shell integration
skill owns this family. No standalone aliases, scheduled jobs or other stores.

## Design and acceptance

- Parse Zsh's mixed record formats as bytes. Compare decoded logical commands,
  keep the last copy, offer a trailing-space pass, and preserve every retained
  byte. Preselect blanks, escape codes, invisible characters and symbols.
  Keep ambiguous punctuation and control text available for manual review.
- Provide read-only totals, schema-1 JSON, a masked picker with explicit
  one-entry reveal, and separate default-Cancel approval. Add the reviewer to
  the Cleanup submenu. Use existing CLI and menu appearance controls, including
  spacing, icons, colors and placement. **No configuration integration change
  needed** because selection and whitespace policy are per review.
- Use a private Store, a Zsh lock, guarded atomic replacement and retained
  owner-only backups. Test busy locks, changed snapshots, interrupted writes,
  rollback, recovery, repeated runs and undo with verified appended records.
- Preserve sharing and omit duplicates during rewrites. Measure startup and
  first use in owned fixtures. Never run the cleaner on personal data for tests.
- Deliver Bash and native PowerShell routing, static help, six-shell completion
  and a native Windows capability refusal. Leave PSReadLine, WSL destinations
  and other suggestion databases alone. Verify the command catalog, masks,
  data under forced decoration, light/dark and plain help, summary, empty,
  approval, cancellation and failure at 40/80/120 columns.
- Document the command, shell options, safety, platform and testing contracts.
  Check relative links and regenerate the local Wiki. Core checkout delivery
  already includes shell resources and first-party commands. No installer or
  root README change is needed for an optional maintenance command.

## Verification on 2026-12-22

- Synthetic Zsh round trips covered plain, extended, multiline and metafied
  entries. Two PTYs sharing a history demonstrated stale review refusal and
  later writes from both shells. The storage suite covers partial staging,
  lost locks, rechecked staging bytes, backup corruption, atomic rollback
  and undo after appends, including an empty publication. Native hardlink
  creation was unavailable, so the link-count refusal also has a simulated test.
- Real FZF reveal, group toggle, remasking and cancellation passed. Plain
  approval, interruption recovery, rollback and undo passed in private PTYs.
  Checked 40/80/120-column views, forced decoration, plain text and JSON.
  The six-shell completion providers and all 1,191 catalog contexts passed.
  Bash dispatch, Files, Zsh, menu launcher and native completion suites passed
  with platform-specific skips. The interactive Zsh fixture now includes the
  public Anodize controller and completion target required by its existing probe.
- Termux PowerShell handled help and both JSON reports. Two broader
  native CLI tests also fail on unchanged HEAD. The Termux launcher needs
  `dotnet` on PATH for the empty-PATH help test, and the external PowerShell
  extension probe selects the .NET host as its shell. An absolute runtime
  launcher passed the help case. Neither issue required changing history dispatch.
- Termux fixtures and simulated Windows refusal leave native Linux, WSL and
  Windows PowerShell 5.1/7 checks pending. No personal history was cleaned,
  no shell was reloaded and no Wiki changes were published.

### Timing and repeatability

The initial separate ten-sample startup runs varied from 2.813 s to 4.105 s
warm. Repeated comparisons used two otherwise identical copies of the public
fixture with old and new Zsh options, one warm-up each, then four alternating
samples per setting. Median input-ready time was 3.955 s before and 3.851 s
after. First-command medians were 347 ms and 323 ms. Warm `zsh -dic` medians
were 3.305 s and 3.218 s. These small samples show no consistent slowdown
and are not a speedup claim.

A synthetic 23,967-entry case took under one second to analyze and render on
this host. Both the default and optional comparisons left zero preselected
entries on a second pass. The private PTY test waits for the changed FZF
selection count before accepting, avoiding input during redraw.
