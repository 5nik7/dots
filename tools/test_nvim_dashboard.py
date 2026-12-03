#!/usr/bin/env python3
"""Render dashboard preferences in a standalone editor without optional plugins."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from nvim_theme_fixture import install, run
from test_themes import NVIM, REPO
import test_themes

sys.path.insert(0, str(REPO / 'lib/dots'))
from nvim_dashboard import PRESETS, project, validate
from style_config import Styles


class Dashboard(unittest.TestCase):
    run_command = test_themes.Themes.run_command

    def test_gradient_validation(self):
        for gradient in [*PRESETS, ['#112233', 'accent', 'palette.mauve']]:
            validate(('header', 'gradient'), gradient)
        for gradient in [[], ['accent'], 'other', {}, ['red', 3], ['accent', 'reset']]:
            with self.subTest(gradient=gradient), self.assertRaises(ValueError):
                validate(('header', 'gradient'), gradient)
        with self.assertRaises(ValueError):
            validate(('header', 'mode'), 'custom')

    @unittest.skipUnless(NVIM, 'Neovim unavailable')
    def test_standalone_modes_and_refresh(self):
        temporary = tempfile.TemporaryDirectory(prefix='dots editor ü ')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.home = self.root / 'home'
        self.home.mkdir()
        self.env = {key: os.environ[key] for key in ('SystemRoot', 'WINDIR', 'LD_PRELOAD') if key in os.environ}
        launchers = self.root / 'bin'
        launchers.mkdir()
        if os.name == 'posix' and shutil.which('sh'):
            (launchers / 'sh').symlink_to(shutil.which('sh'))
        self.env.update(HOME=str(self.home), PATH=str(launchers), TMPDIR=str(self.root), LOCALAPPDATA=str(self.home / 'local'))
        for kind in ('CONFIG', 'DATA', 'STATE', 'CACHE'):
            self.env['XDG_' + kind + '_HOME'] = str(self.home / kind.lower())
        install(self, with_anodize=False)
        palette = dict(blue='#001020', cyan='#086070', accent='#40c0ff', red='#501000',
                       orange='#ffa040', yellow='#e0bb70')
        styles = Styles(self.root, {'layers': []}, palette=palette)
        def header(mode, gradient, color='accent'):
            native = dict(dashboard=dict(header=dict(mode=mode, gradient=gradient, color=color)))
            project(native, styles)
            return native['dashboard']['header']
        self.env['HEADER_CASES'] = json.dumps([
            header('static', 'cool'), header('static', 'warm'),
            header('static', ['#123456', 'accent']), header('solid', 'spectrum', 'orange'),
            header('animated', 'spectrum'),
        ])
        run(self, r'''
assert(not require("plugins.anodize")[1].enabled)
package.loaded.lazy = { load = function() error("requested an absent local plugin") end }
local bridge = require("util.dots_theme")
bridge.startup()
assert(vim.g.colors_name == "habamax" and not package.loaded.anodize)
-- A partial installation can provide the Lua module while its colorscheme is missing.
package.loaded.anodize = { get_palette = function() return nil end }
bridge.startup()
assert(vim.g.colors_name == "habamax")
package.loaded.anodize = nil
local config = require("util.dots_config")
local gradient = require("util.dashboard_gradient")
local buf = vim.api.nvim_create_buf(false, true)
vim.api.nvim_win_set_buf(0, buf)
local dashboard = { buf = buf, opts = { preset = { header = "A界C" } } }
local real_timer = vim.uv.new_timer
local timers = {}
vim.uv.new_timer = function()
  local t = real_timer()
  timers[#timers + 1] = t
  return t
end
assert(config.dashboard().mode == nil)
local item = gradient.section(dashboard)
assert(#item.text == 3 and timers[1]:is_active(), "missing all Dots files should use the existing animation")
local path = vim.env.XDG_STATE_HOME .. "/dots/current/theme/preferences.json"
vim.fn.mkdir(vim.fn.fnamemodify(path, ":h"), "p")
local cases = vim.json.decode(vim.env.HEADER_CASES)
package.loaded["snacks.dashboard"] = { update = function() item = gradient.section(dashboard) end }
local function publish(header, formatting)
  local doc = { schema = 1, apps = { nvim = { options = { dashboard = { header = header } } } } }
  doc.apps.nvim.formatting = formatting
  vim.fn.writefile({ vim.json.encode(doc) }, path)
  vim.cmd.DotsThemeReload()
end
local function fg(i)
  return vim.api.nvim_get_hl(0, { name = item.text[i].hl, link = false }).fg
end
vim.g.snacks_animate = false
publish(cases[1])
assert(timers[1]:is_closing() and #timers == 1)
assert(fg(1) == 0x001020 and fg(3) == 0x40c0ff)
publish(cases[2])
assert(fg(1) == 0xe0bb70 and fg(3) == 0x501000)
publish(cases[3])
-- The middle glyph starts at display column 2 of 4.
assert(fg(1) == 0x123456 and fg(2) == 0x21638e and fg(3) == 0x40c0ff)
local previous = item.text[1].hl
publish(cases[4])
assert(#item.text == 1 and item.text[1][1] == "A界C" and fg(1) == 0xffa040)
assert(vim.tbl_isempty(vim.api.nvim_get_hl(0, { name = previous, link = false })))
vim.cmd.colorscheme("default")
assert(fg(1) == 0xffa040 and #timers == 1)
publish({ mode = "invalid" })
assert(config.dashboard().mode == "solid" and fg(1) == 0xffa040, "invalid snapshot should keep last valid settings")
for _, layout in ipairs({ 5, { sections = { x = true } }, { sections = { a = { {} } } } }) do
  publish(cases[5], { lualine = layout })
  assert(config.dashboard().mode == "solid", "malformed statusline must keep last valid settings")
end
publish(cases[5])
assert(item.header == dashboard.opts.preset.header and #timers == 1)
vim.g.snacks_animate = true
item = gradient.section(dashboard)
assert(#timers == 2 and timers[2]:is_active())
vim.api.nvim_buf_delete(buf, { force = true })
assert(timers[2]:is_closing())
vim.uv.new_timer = real_timer
''', prelude='''
vim.opt.rtp = { vim.env.NVIM_TEST_CONFIG, vim.env.VIMRUNTIME }
vim.opt.packpath = {}
vim.o.shadafile = "NONE"
''')


if __name__ == '__main__':
    unittest.main()
