<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/logo/white/DOTS_white_2048x562.png">
  <source media="(prefers-color-scheme: light)" srcset="media/logo/black/DOTS_black_2048x562.png">
  <img src="media/logo/black/DOTS_black_2048x562.png" alt="dots" width="480">
</picture>

# dots

Manage dotfiles, shells, themes and your development environment through one command family. Dots keeps configuration in the checkout, previews managed changes, and records recovery information.

**[Read the Dots wiki](https://github.com/5nik7/dots/wiki)** · [Installation](https://github.com/5nik7/dots/wiki/Installation) · [Command reference](https://github.com/5nik7/dots/wiki/Command-reference) · [Configuration](https://github.com/5nik7/dots/wiki/Configuration)

Dots provides Bash entry points for Termux, Linux and WSL, and native PowerShell for Windows. Termux is the primary local development target; application capabilities and native verification vary. See [platform support](https://github.com/5nik7/dots/wiki/Platforms) for current limits.

## Get started

Choose one command for your platform. These commands run the remote installer immediately. Review the [installer source](https://github.com/5nik7/dots) first and use a trusted revision. Setup asks before preparing the checkout, installing dependencies and changing managed files.

On Termux, Linux or WSL, use curl.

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

### From a checkout

If you already cloned Dots, run the matching script in its root. The preview makes no changes.

```sh
./install.sh --dry-run
./install.sh
```

```powershell
./install.ps1 -DryRun
./install.ps1
```

The default selection includes the required runtimes and supported shell tools, including Starship. Extra shells, the full package manifest, fonts and Leaf are optional. Review the [installation guide](https://github.com/5nik7/dots/wiki/Installation) for dependencies, offline setup, backups, updates and uninstall.

## First commands

Open a new shell after setup to load the installed shell integration, then explore:

```sh
dots                 # Discover command families
dots menu            # Browse common workflows
dots help files      # Read help for managed files
dots wiki browse     # Read current guides offline
```

The [wiki](https://github.com/5nik7/dots/wiki) contains detailed workflows, configuration options, troubleshooting and platform notes. The [source documentation index](docs/README.md) is available in this checkout too.

## Contributing

Start with [AGENTS.md](AGENTS.md) and the [documentation guide](agents/guides/documentation.md). Canonical documentation lives in this repository; the wiki is generated from it. Preserve existing configuration and unrelated work, and use isolated tests.
