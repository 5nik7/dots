# Repository Guidelines

## Project Structure & Module Organization

The bundled `profiles/termux` directory contains Android/Termux dotfiles, shell utilities and application settings.

Use [dots-termux](../../.codex/skills/dots-termux/SKILL.md) for Termux session titles and Android app integration. The [Termux guide](../../docs/termux.md) covers the host, API, GUI, Widget, Tasker and Float with read-only checks. Establish Android package, command and permission evidence separately. The profile's `config/termux` directory may be the live `~/.termux` target. Keep local automation, logs and credentials out of tracked files.

- `bin/` — Termux sessions, Android status, clipboard, location and X11 helpers.
- `config/`: application settings; `config/fastfetch/` and `config/termux/`: terminal properties, colors, and font assets.
- `system/`, `profile.json`, and `shells/<shell>/local.<ext>`: system metadata, profile configuration and personal shell hooks.

## Build, Test, and Development Commands

Run these local checks from `profiles/termux`. The [parent testing guide](../../agents/guides/testing.md) covers cross-component checks from the Dots root.

- Check shell syntax with `bash -n bin/termux-geo`, `sh -n bin/cpy` or `zsh -n shells/zsh/local.zsh`.
- Check session discovery and attachment with `python3 -B tests/test_termux_sessions.py` and `python3 -B tests/test_termux_bar.py`.
- Inspect terminal colors manually with `bash scripts/test_true_color.sh` or `bash scripts/test_24_bit_color.sh`.
- Run `git diff --check` before review.

## Coding Style & Naming Conventions

Follow `.editorconfig` with UTF-8, LF endings, final newlines and two-space indentation by default. Neovim's `stylua.toml` specifies two spaces and a 120-column width. Preserve supported commands and interpreter shebangs. Update callers and mappings when consolidating internal scripts. Keep application-specific changes within their configuration directory. Quote shell path expansions and preserve Termux-specific paths where required.

## Security & Configuration

Review account and host configuration changes for credentials and machine-specific data. Preserve unrelated staged changes, back up live configuration before applying edits, and exclude generated caches and local state.

## Dots Integration

`profile.json` owns Termux resource metadata consumed by the Dots catalog.
Tracking changes metadata only and must not install files. The parent's theme adapter
connects generated colors to `~/.termux/colors.properties` with a backup journal;
source termux settings remain here. Do not commit machine-specific connectors.

The parent now also implements bounded add/link/remove and recovery through one Python transaction engine. `.dots/file-locations.json` declares Termux discovery/import mappings; it does not initialize private repositories. Preserve per-file defaults, explicit directory ownership and the archived pre-import Git history. Use the parent isolated file-operation tests for integration.

## Bundled profile ownership

This directory is now a Dots platform profile, not an independent Androidots or Windots checkout. Follow the root [agent guide](../../AGENTS.md). Catalog source IDs are `termux` and `windows`; legacy IDs are recognized internally for receipt recovery, while CLI selectors require the canonical names. Use the root managed-file transactions for installation and retain the optional Rainmeter submodule boundary on Windows. See [profiles](../../docs/profiles.md).

Profile mappings contain implementation fields and one target; platform eligibility belongs in the root core registry. Generated paths, aliases and native maps belong in the shared backend, not profile `.env` files. Keep application environment declarations separate.
