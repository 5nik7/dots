# Dots Documentation

- [Cleanup](cleanup.md): reviewed Termux cleanup, risk groups and cumulative reports.


The live CLI combines Bash and native PowerShell entry points with shared Python controllers. These references describe current commands, configuration ownership, managed operations, platform limits and Anodize palette authoring.

## Start Here

- [Dots core](core.md) — choose a workflow and understand source, configuration and state.
- [Configuration](configuration.md) — inspect values, precedence, edits and activation.
- [Environment](shell-environment.md) — distinguish settings, application variables and generated paths.
- [Neovim](neovim.md) — optional editor source, themes, controls and troubleshooting.
- [Termux](termux.md) — session titles, Android add-ons and read-only device checks.
- [Tmux](tmux.md) — sessions, status and key reference.

- [Git operations](git.md) and [managed files](files.md) — implemented bounded workflows.
- [Personal fonts](fonts.md) — versioned downloads, app selections and glyph browsing.
- [Package workflows](packages.md) — user-wide upgrades, Go tools, native policies, output formatting and editable setup manifests.

- [`principles.md`](principles.md) — priorities and engineering invariants.
- [`architecture.md`](architecture.md) — system boundaries, execution flow, and target repository shape.
- [`commands.md`](commands.md) — implemented CLI vocabulary and external command model.
- [`presentation.md`](presentation.md) — required human output style, color/icon policy, data-interface boundaries and acceptance gate for new or changed commands.
- [`specification.md`](specification.md) — implemented theme, catalog, shell and installation schemas.
- [`safety.md`](safety.md) — plan, apply, backup, transaction, rollback, undo, and secret handling.
- [`platforms.md`](platforms.md) — Termux, Linux, WSL, and Windows behavior.
- [`testing.md`](testing.md) — isolation, test layers, safety cases, and performance measurement.
- [`decisions/`](decisions/) — architectural decision records.

Active sequencing and acceptance criteria live under [`../plans/`](../plans/).

Agents and contributors must begin with [`../AGENTS.md`](../AGENTS.md), then read the applicable task guide under [`../agents/guides/`](../agents/guides/).

## Document Roles

| Location | Audience | Purpose |
| --- | --- | --- |
| `AGENTS.md` | Agents and contributors | Project-wide operating contract and guide routing |
| `agents/guides/` | Agents and contributors | Procedures for a particular kind of change |
| `docs/` | Users, contributors and maintainers | Canonical user guides and durable architecture/behavior references; mapped sources generate the wiki |
| `plans/` | Contributors and maintainers | Active scope, sequence, acceptance criteria, and open questions |
| `README.md` | New users and contributors | Compact introduction, essential setup, first commands and documentation navigation |

The [root README policy](../agents/guides/documentation.md#root-readme-policy) defines when that entry page needs an update. Detailed feature documentation belongs in the topic guides; a user-visible change does not automatically need a README addition.

## Status Labels

- **Implemented** means the behavior exists and has been verified.
- **Proposed** means it is the preferred direction but may change before implementation.
- **Draft** means important details or validation are still missing.
- **Deprecated** means the behavior remains temporarily for compatibility.

When implementation changes a documented behavior, update the authoritative document in the same change. When a proposed design becomes real, replace its status label and remove stale caveats.

- [Anodize](anodize.md) — implemented palette authoring, recipe, CLI and publication boundaries.

- [Wiki](wiki.md) — canonical source projection, navigation and associated Git workflow.

- [Blastoff and pkgs](bundled-applications.md) — bundled applications, command forms and combined installation.

- [Application plugins](plugins.md): portable layout, legacy migration and application menus.
