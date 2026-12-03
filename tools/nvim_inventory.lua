-- Maintenance helper for regenerating the offline catalog from installed plugin sources.
-- Run with nvim --headless -u NONE -i NONE -l tools/nvim_inventory.lua LAZY_ROOT ANODIZE_ROOT CHECKOUT
local lazy, anodize, checkout = unpack(arg)
local function file(plugin, path)
  return table.concat(vim.fn.readfile(lazy .. "/" .. plugin .. "/" .. path), "\n")
end
local function literal(source, field, indent)
  local pad = string.rep(" ", indent)
  local body = assert(source:match("\n" .. pad .. field .. " = ({.-\n" .. pad .. "})"), field)
  -- Only used by this offline developer inventory builder, on reviewed local plugin sources.
  return assert(loadstring("return " .. body))()
end
local function strings(source)
  local result = {}
  for key, value in pairs(source) do
    if type(value) == "string" then
      result[tostring(key)] = value
    elseif type(value) == "table" then
      result[tostring(key)] = strings(value)
    end
  end
  return result
end
vim.opt.rtp:prepend(checkout .. "/config/nvim")
vim.opt.rtp:prepend(anodize)
vim.opt.rtp:prepend(lazy .. "/mini.icons")
local icons = literal(file("LazyVim", "lua/lazyvim/config/init.lua"), "icons", 2)
for key, sign in pairs(icons.dap) do
  icons.dap[key] = type(sign) == "table" and sign[1] or sign
end
local mini = require("mini.icons")
mini.setup({
  file = {
    [".keep"] = { glyph = "󰊢", hl = "MiniIconsGrey" },
    ["devcontainer.json"] = { glyph = "", hl = "MiniIconsAzure" },
  },
  filetype = { dotenv = { glyph = "", hl = "MiniIconsYellow" } },
})
icons.mini = {}
local mini_styles = {}
for _, category in ipairs({ "default", "directory", "extension", "file", "filetype", "lsp", "os" }) do
  icons.mini[category], mini_styles[category] = {}, {}
  for _, key in ipairs(mini.list(category)) do
    local glyph, hl = mini.get(category, key)
    icons.mini[category][key], mini_styles[category][key] = glyph, hl
  end
end
icons.lualine = { debug = "  " }
icons.dashboard = { actions = {} }
local ui = file("LazyVim", "lua/lazyvim/plugins/ui.lua")
  .. file("LazyVim", "lua/lazyvim/plugins/extras/editor/snacks_picker.lua")
for icon, key in ui:gmatch('{%s*icon = "([^"]*)",%s*key = "([^"]*)",%s*desc =') do
  icons.dashboard.actions[key] = icon
end
icons.snacks = {
  picker = strings(literal(file("snacks.nvim", "lua/snacks/picker/config/defaults.lua"), "icons", 2)),
  notifier = strings(literal(file("snacks.nvim", "lua/snacks/notifier.lua"), "icons", 2)),
  input = { icon = " " },
  indent = {
    char = "│",
    scope = "│",
    chunk = { corner_top = "┌", corner_bottom = "└", horizontal = "─", vertical = "│", arrow = ">" },
  },
}
local picker = file("snacks.nvim", "lua/snacks/picker/config/defaults.lua")
icons.snacks.picker.prompt = assert(picker:match('\n  prompt = "([^"]*)"'))
icons.snacks.picker.toggles = {}
for key, value in pairs(literal(picker, "toggles", 2)) do
  icons.snacks.picker.toggles[key] = type(value) == "table" and value.icon or value
end
icons.snacks.profiler = strings(literal(file("snacks.nvim", "lua/snacks/profiler/init.lua"), "icons", 2))
icons.snacks.toggle = strings(literal(file("snacks.nvim", "lua/snacks/toggle.lua"), "icon", 2))
icons.gitsigns = {}
local git = file("LazyVim", "lua/lazyvim/plugins/editor.lua")
for _, section in ipairs({ "signs", "signs_staged" }) do
  icons.gitsigns[section] = {}
  for key, sign in pairs(literal(git, section, 6)) do
    icons.gitsigns[section][key] = sign.text
  end
end
icons.which_key = strings(literal(file("which-key.nvim", "lua/which-key/config.lua"), "icons", 2))
icons.which_key.rules = {}
local rule_source = file("which-key.nvim", "lua/which-key/icons.lua")
local rule_body = assert(rule_source:match("M.rules = ({.-\n})"))
for _, rule in ipairs(assert(loadstring("return " .. rule_body))()) do
  if rule.icon then
    icons.which_key.rules[rule.plugin or rule.pattern] = rule.icon
  end
end
local fillchars = assert(file("LazyVim", "lua/lazyvim/config/options.lua"):match("opt.fillchars = ({.-\n})"))
icons.fillchars = assert(loadstring("return " .. fillchars))()
vim.opt.rtp:prepend(lazy .. "/render-markdown.nvim")
local md = require("render-markdown.settings")
local markdown = {
  bullet = strings(md.bullet.default.icons),
  dash = md.dash.default.icon,
  indent = md.indent.default.icon,
  quote = md.quote.default.icon,
  table_border = strings(md.pipe_table.default.border),
  callout = {},
  link = { custom = {} },
}
for name, value in pairs(md.callout.default) do
  markdown.callout[name] = value.rendered:match("^%S+")
end
for name, value in pairs(md.link.default.custom) do
  markdown.link.custom[name] = value.icon
end
for _, field in ipairs({ "image", "email", "hyperlink" }) do
  markdown.link[field] = md.link.default[field]
end
for _, field in ipairs({ "wiki", "footnote" }) do
  markdown.link[field] = md.link.default[field].icon
end
icons.render_markdown = markdown
icons.trouble = strings(literal(file("trouble.nvim", "lua/trouble/config/init.lua"), "icons", 2))
icons.neotest = strings(literal(file("neotest", "lua/neotest/config/init.lua"), "icons", 2))
icons.grug_far = strings(literal(file("grug-far.nvim", "lua/grug-far/opts.lua"), "icons", 2))
icons.grug_far.fileIconsProvider = nil
icons.lazy = strings(literal(file("lazy.nvim", "lua/lazy/core/config.lua"), "icons", 4))
icons.noice = { cmdline = {}, kinds = dofile(lazy .. "/noice.nvim/lua/noice/config/icons.lua").kinds }
for key, glyph in
  file("noice.nvim", "lua/noice/config/init.lua"):gmatch('\n        ([%w_]+) = { [^\n]-icon = "([^"]*)"')
do
  icons.noice.cmdline[key] = glyph
end
icons.todo = {}
for key, value in pairs(literal(file("todo-comments.nvim", "lua/todo-comments/config.lua"), "keywords", 2)) do
  icons.todo[key] = value.icon
end
local crates = dofile(lazy .. "/crates.nvim/lua/crates/config/init.lua").build({ neoconf = { enabled = false } })
local function crate_icons(values)
  local result = {}
  for key, value in pairs(values) do
    if type(value) == "string" then
      local glyph = value:match("^%s*(%S+)")
      if glyph and glyph:byte() >= 128 then
        result[key] = glyph
      end
    end
  end
  return result
end
icons.crates = {
  text = crate_icons(crates.text),
  popup = { text = crate_icons(crates.popup.text) },
  completion = {
    text = crate_icons(crates.completion.text),
    blink = { kind_icon = crate_icons(crates.completion.blink.kind_icon) },
  },
}
vim.opt.rtp:prepend(lazy .. "/venv-selector.nvim")
local previous_config = package.loaded["venv-selector.config"]
package.loaded["venv-selector.config"] = { user_settings = { options = {} } }
local venv_utils = dofile(lazy .. "/venv-selector.nvim/lua/venv-selector/gui/utils.lua")
local source_names = {
  "cwd",
  "workspace",
  "file",
  "virtualenvs",
  "hatch",
  "poetry",
  "pyenv",
  "anaconda_envs",
  "anaconda_base",
  "miniconda_envs",
  "miniconda_base",
  "pipx",
}
icons.venv_selector = { selected = "✔", picker = { default = vim.NIL } }
for _, key in ipairs(source_names) do
  icons.venv_selector.picker[key] = venv_utils.draw_icons_for_types(key)
end
package.loaded["venv-selector.config"] = previous_config
icons.bufferline = {
  buffer_close_icon = "",
  modified_icon = "●",
  close_icon = "",
  left_trunc_marker = "",
  right_trunc_marker = "",
  indicator = "▎",
}
-- Use a distinct color for every role to recover the declarative mapping, even when
-- the user's actual theme happens to use the same RGB for several different roles.
local model = require("anodize.palette")
local palette, reverse = {}, {}
local names = vim.tbl_keys(model.keys)
table.sort(names)
for i, role in ipairs(names) do
  local rgb = string.format("#%02x%02x%02x", (31 * i) % 256, (17 * i) % 256, (53 * i) % 256)
  palette[role], reverse[rgb] = rgb, role
end
for _, role in ipairs({ "green", "red", "blue" }) do
  for _, percent in ipairs({ 15, 30 }) do
    reverse[model.blend(palette.background, palette[role], percent / 100)] = "mix:background:" .. role .. ":" .. percent
  end
end
reverse[model.blend(palette.foreground, "#000000", 0.15)] = "mix:foreground:#000000:15"
local opts = require("anodize.config").resolve(require("plugins.anodize")[1].opts)
local function highlights(transparent)
  opts.transparent = transparent
  return require("anodize.highlights").build({ colors = palette }, opts)
end
local opaque, mapped = highlights(false), highlights(true)
local output, mocha = {}, {}
local disabled = "^NeoTree|^NvimTree|^Oil|^MiniPick|^MiniFiles"
for name, fields in pairs(mapped) do
  local keep = true
  for prefix in disabled:gmatch("[^|]+") do
    if name:match(prefix) then
      keep = false
    end
  end
  if keep then
    local values = vim.empty_dict()
    for field, value in pairs(fields) do
      if value == "NONE" and opaque[name][field] ~= value then
        value = "$surface"
      end
      values[field] = reverse[value] or value
    end
    output[name] = values
  end
end
local old = package.loaded.anodize
package.loaded.anodize = {
  get_palette = function()
    return { metadata = { theme = "catppuccin", flavor = "mocha" } }
  end,
}
local set_hl, get_hl = vim.api.nvim_set_hl, vim.api.nvim_get_hl
vim.api.nvim_get_hl = function()
  return {}
end
vim.api.nvim_set_hl = function(_, name, style)
  mocha[name] = style
end
require("config.highlights.anodize").after_load()
vim.api.nvim_set_hl, vim.api.nvim_get_hl = set_hl, get_hl
package.loaded.anodize = old
for _, name in ipairs({
  "BufferLineFill",
  "BufferLineBackground",
  "BufferLineBufferSelected",
  "BufferLineBufferVisible",
  "BufferLineModified",
  "BufferLineDiagnostic",
  "lualine_a_normal",
  "lualine_a_insert",
  "lualine_a_visual",
  "lualine_a_replace",
  "lualine_a_command",
  "lualine_a_terminal",
}) do
  output[name] = output[name] or vim.empty_dict()
end
for _, name in ipairs({ "Azure", "Blue", "Cyan", "Green", "Grey", "Orange", "Purple", "Red", "Yellow" }) do
  local hl = "MiniIcons" .. name
  local style = get_hl(0, { name = hl, link = true })
  output[hl] = style.link and { link = style.link } or vim.empty_dict()
end
io.write(vim.json.encode({ icons = icons, mini_styles = mini_styles, highlights = output, mocha = mocha }))
