# Neovim (nvim) with Dots

The optional `config/nvim` submodule contains a personal LazyVim configuration. Dots records an exact configuration commit; the editor repository owns its plugins, language tooling and keymaps. This guide explains the Dots integration. The [Neovim repository](https://github.com/5nik7/nvim) owns the full editor handbook and platform requirements.

## Inspect and set up safely

```sh
git submodule status -- config/nvim
dots files list --repo nvim
./install.sh --with-source nvim --dry-run
```

The setup preview reports the optional source and applicable mappings. Explicitly applying setup with `--with-source nvim` can acquire that public source; ordinary documentation lookup never initializes it. To retrieve only the source, use `git submodule update --init -- config/nvim` after reviewing the checkout. Retrieval alone does not install plugins or activate the configuration.

Before activation, inspect `:echo stdpath('config')` and `:echo stdpath('data')` in your existing editor and preserve its configuration. Conventional destinations are `~/.config/nvim` on Termux/Linux/WSL and `%LOCALAPPDATA%\nvim` on native Windows, subject to XDG settings and `NVIM_APPNAME`. Keep Windows and WSL installations separate. Follow [installation and recovery](installation.md) and the editor's [installation instructions](https://github.com/5nik7/nvim#install-as-the-default-config).

First startup can download lazy.nvim and plugins. The current editor configuration requires Neovim 0.11.2+ with LuaJIT and Git 2.19+. Termux uses native PATH executables and disables Mason downloads; desktop platforms use supported Mason integrations. Missing language tools are skipped. Installing prerequisites or running the real editor is an explicit action, not a documentation test.

## Find the configuration owner

| Location inside `config/nvim` | Purpose |
| --- | --- |
| `init.lua`, `lua/config/lazy.lua` | Startup and LazyVim imports |
| `lua/config/` | Options, keymaps and autocommands |
| `lua/plugins/` | Plugin specifications and overrides |
| `lua/util/` | Shared helpers and UI assets |
| `lazyvim.json` | Enabled extras and installation metadata |
| `config/highlights/anodize.lua` | Personal Anodize highlight overrides |

Changes to these files belong to the Neovim repository. Dots profile preferences and generated JSON belong to Dots; the separate local Anodize.nvim plugin owns palette reading and reload APIs.

## Nvim themes and Dots configuration

Dots publishes palette data through the stable `dots/current/theme` state link. The local Anodize.nvim plugin, normally at `~/repos/Anodize.nvim` or `ANODIZE_NVIM_DIR`, reads the validated data. It refreshes on state changes, focus or `:DotsThemeReload`; generic imported palettes do not execute downloaded Lua.

```sh
dots theme current
dots theme files
dots config explain nvim
dots config get 'nvim.colors["@variable.member"].fg'
```

## Neovim colors, icons and dashboard

```sh
dots config list nvim colors icons
dots config list nvim colors --all-highlights
dots config get color_groups.nvim.borders.fg
dots config set nvim.color_groups.borders.fg accent
dots config unset nvim.color_groups.borders.fg
dots config get nvim.colors.Normal.fg
dots config set 'colors.nvim["@variable.member"].fg' accent
dots config get icons.nvim.diagnostics.Error
dots config set nvim.dashboard.header.mode static
dots config set nvim.dashboard.header.gradient cool
dots config set nvim.dashboard.header.gradient '["blue","accent","#ff6688"]' --json-value
dots config set nvim.dashboard.header.mode solid
dots config set nvim.dashboard.header.color accent
```

Use native highlight names under `nvim.colors` or `colors.nvim`. Quote a name containing dots as one bracket segment. A diagnostic sign uses one group such as `DiagnosticSignError`. The catalog includes the shipped editor surfaces, syntax, Tree-sitter, LSP, diagnostic and plugin groups. `nvim.icons` and `icons.nvim` include the shipped plugin UI and MiniIcons file, filetype, extension and directory glyphs. `nvim.icon` is the glyph Dots uses for the application. Get returns a known native default when available. A field chosen by a running colorscheme can return null. List and Explain identify the source. Only explicit overrides are applied to the editor.

The simple view shows shared color controls and individually customized highlights. For example, `nvim.color_groups.borders.fg` sets the foreground of 18 linked borders including `SnacksPickerBorder` and `TelescopePromptBorder`. The seven picker and input titles have their own `titles` control. Other groups cover separators, indent guides, Git changes, diagnostics and syntax. Membership follows the highlight's purpose and shipped style across palettes. The app-first and type-first spellings share a single preference.

Hand-styled highlights such as `FloatBorder`, `TelescopeBorder`, and all ten `SnacksDashboard*` groups stay individual. A native field set explicitly, such as `nvim.colors.SnacksPickerBorder.fg`, takes precedence over its shared setting and appears in the simple view. Unsetting the individual field restores inheritance. Unsetting the shared field restores the colorscheme’s behavior wherever no individual setting applies.

An explicit native `link` takes precedence over the whole family style. If an existing native record has both `link` and `fg`, Config can read the saved foreground, while Neovim renders the linked target’s style. Unset the explicit link to use the individual foreground.

Use `--all-highlights` or `--highlights all` to see the complete native inventory in List, aggregate Get, or the Get/Set picker. Exact keys work in both modes. In the Config browser, Alt-F opens the filter menu where you can switch inventories. JSON defaults to the full inventory. Add `--highlights simple --json` to request shared controls and individual customizations together.

Plugin settings include Crates status and completion icons, VenvSelect picker icons and completion kinds shared with Blink. Pi defines its spinner frames internally. Blink also defines its newline and truncation markers internally. Those glyphs have no upstream configuration option.

The header mode accepts `animated` (default), `static`, or `solid`. Both gradient modes accept the named presets `spectrum`, `cool`, and `warm`, or a JSON array of 2–256 color stops. Spectrum uses info, hint, warning, error and accent. Cool uses blue, cyan and accent. Warm uses yellow, orange and red. The global animation preference applies to motion. The banner always retains its display width.

Published preferences refresh on focus or `:DotsThemeReload`. Plugins that construct their icon tables during setup pick up their new options on the next editor launch. With missing preferences, the shipped editor settings apply. A malformed refresh retains the last valid snapshot. With missing Anodize, the editor uses built-in `habamax` and lualine uses its automatic theme.

## Keybindings and troubleshooting

Run `:DotsKeys` inside Neovim to inspect effective global and buffer-local mappings. `dots keys` provides the wider application reference; configured and live observations are labeled separately. Language or buffer mappings may only exist after their plugin loads.

Use `:checkhealth`, `:Lazy` and `:messages` to diagnose the editor. Restart after installing missing external tools so availability checks run again. If a Dots preference seems absent, inspect `dots config explain KEY`, the published theme and the local Anodize.nvim path before changing editor files. Preserve explicit custom highlight and theme choices.

## Update the optional source

Review and preserve local Neovim changes before updating. `git submodule update --init -- config/nvim` checks out Dots' recorded revision; an explicit `git submodule update --remote --checkout -- config/nvim` instead follows its configured branch. Review that change with `git diff --submodule=log -- config/nvim`. Source commits belong to the Neovim repository and must be published before a dependent Dots reference is published. None of these actions is automatic.
