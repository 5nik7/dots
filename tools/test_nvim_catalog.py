#!/usr/bin/env python3
"""Offline native Neovim discovery and the actual Lazy plugin option callbacks."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib/dots'))
from config_values import merge, validate_value
from nvim_catalog import catalog, defaults, grouped_highlights, normalize_native, project_icons
from test_themes import NVIM


class Inventory(unittest.TestCase):
    def test_color_group_storage_and_partial_native_precedence(self):
        from config_namespace import direct_owner, public_key
        from preference_files import controls, encode_controls, partition, unified_document, unified_values
        family = 'apps.nvim.color_groups.borders.fg'
        self.assertEqual(direct_owner('color_groups.nvim.borders.fg'), family)
        self.assertEqual(public_key(family), 'nvim.color_groups.borders.fg')
        native = {
            'color_groups': {'borders': {'fg': 'accent', 'bold': False}, 'separators': {'italic': True}},
            'highlights': {'SnacksPickerBorder': {'bold': True, 'fg': None}, 'FloatBorder': {'bg': '#123456'},
                           'WhichKeyBorder': {'link': 'Comment'}, 'borders': {'fg': 'red'}},
        }
        typed = {'apps': {'nvim': native}}
        document = unified_document(typed, {})
        self.assertEqual(document['nvim']['color_groups'], native['color_groups'])
        self.assertEqual(document['nvim']['colors'], native['highlights'])
        self.assertEqual(unified_values(document)[0]['apps']['nvim'], native)
        separate = partition(typed)['colors.toml']
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'colors.toml'
            path.write_text(encode_controls(separate), encoding='utf-8')
            self.assertEqual(controls(path), separate)
        for key in ('made_up.fg', 'borders.link'):
            with self.assertRaises(ValueError):
                validate_value({}, ('apps', 'nvim', 'color_groups', *key.split('.')), 'accent')
        view = defaults(native)
        self.assertEqual(view['highlights']['SnacksPickerBorder'], {'fg': 'accent', 'bg': '#123456', 'bold': True})
        self.assertEqual(grouped_highlights(native)[0]['WhichKeyBorder'], {'link': 'Comment'})
        self.assertEqual(view['highlights']['WhichKeyBorder']['link'], 'Comment')
        self.assertEqual(view['highlights']['WhichKeyBorder']['fg'], view['highlights']['Comment']['fg'])
        self.assertEqual(view['highlights']['VertSplit']['link'], 'WinSeparator')
        self.assertTrue(view['highlights']['VertSplit']['italic'])
        self.assertEqual(view['highlights']['borders']['fg'], 'red')
        self.assertEqual(view['highlights']['SnacksDashboardTitle'], defaults({})['highlights']['SnacksDashboardTitle'])

    @unittest.skipUnless(NVIM, 'Neovim unavailable')
    def test_family_edges_restore_in_native_editor(self):
        native = {'color_groups': {'borders': {'fg': '#445566'}, 'separators': {'italic': True}},
                  'highlights': {'FloatBorder': {'bg': '#123456'}, 'BaseCustom': {'bold': True}}}
        highlights, links = grouped_highlights(native)
        with tempfile.TemporaryDirectory(prefix='dots nvim groups ü ') as tmp:
            root = Path(tmp)
            env = {**os.environ, 'HOME': tmp, 'USERPROFILE': tmp, 'XDG_CONFIG_HOME': tmp + '/config',
                   'XDG_DATA_HOME': tmp + '/data', 'XDG_STATE_HOME': tmp + '/state', 'XDG_CACHE_HOME': tmp + '/cache',
                   'DOTS_NVIM_TEST_RUNTIME': str(ROOT / 'config/nvim')}
            prefs = root / 'state/dots/current/theme/preferences.json'
            prefs.parent.mkdir(parents=True)
            prefs.write_text(json.dumps({'schema': 1, 'apps': {'nvim': {'options': {
                'highlights': highlights, 'color_group_links': links}}}}), encoding='utf-8')
            script = root / 'check.lua'
            script.write_text(r"""
vim.opt.rtp = {vim.env.DOTS_NVIM_TEST_RUNTIME, vim.env.VIMRUNTIME}
local function set(name, fields) vim.api.nvim_set_hl(0, name, fields) end
local function get(name, link) return vim.api.nvim_get_hl(0, { name = name, link = link or false }) end
set("BaseCustom", { fg = "#789abc", bg = "#456789" })
set("Intermediate", { link = "BaseCustom" })
set("FloatBorder", { link = "Intermediate" })
set("SnacksPickerBorder", { link = "FloatBorder" })
set("WinSeparator", { fg = "#111111" })
set("VertSplit", { link = "WinSeparator" })
set("MsgSeparator", { link = "BaseCustom" })
local config = require("util.dots_config")
local path = vim.env.XDG_STATE_HOME .. "/dots/current/theme/preferences.json"
local published = vim.fn.readfile(path)
assert(vim.fn.delete(path) == 0)
config.highlights()
assert(get("SnacksPickerBorder", true).link == "FloatBorder")
vim.fn.writefile(published, path)
config.install()
config.highlights()
local border = get("SnacksPickerBorder")
assert(border.fg == 0x445566 and border.bg == 0x123456 and border.bold, vim.inspect(border))
assert(get("VertSplit", true).link == "WinSeparator" and get("VertSplit").italic)
assert(get("MsgSeparator", true).link == nil and get("MsgSeparator").bold and get("MsgSeparator").italic)
set("BaseCustom", { fg = "#789abc", bg = "#112233" })
set("FloatBorder", { link = "Intermediate" })
set("SnacksPickerBorder", { link = "FloatBorder" })
set("WinSeparator", { fg = "#111111" })
set("MsgSeparator", { link = "BaseCustom" })
vim.api.nvim_exec_autocmds("ColorScheme", { pattern = "fixture" })
assert(vim.wait(500, function() return get("SnacksPickerBorder").fg == 0x445566 end))
assert(get("SnacksPickerBorder").bg == 0x123456)
assert(vim.fn.delete(path) == 0)
config.highlights()
assert(get("SnacksPickerBorder").fg == 0x445566)
vim.fn.writefile({vim.json.encode({ schema = 1, apps = { nvim = { options = {} } } })}, path)
config.highlights()
assert(get("SnacksPickerBorder", true).link == "FloatBorder")
assert(get("FloatBorder", true).link == "Intermediate")
assert(get("MsgSeparator", true).link == "BaseCustom")
assert(get("SnacksPickerBorder").bg == 0x112233 and not get("SnacksPickerBorder").bold)
""", encoding='utf-8')
            result = subprocess.run([NVIM, '--headless', '-u', 'NONE', '-i', 'NONE', '--noplugin', '-l', str(script)],
                                    env=env, cwd=root, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_native_defaults_and_alias_conflicts(self):
        palette = {'colors': {'blue': '#0088ff', 'foreground': '#eeeeee', 'background': '#101010'}}
        resolved = defaults({'theme': {'transparent': False}}, palette)
        self.assertEqual(resolved['highlights']['Normal']['fg'], '#eeeeee')
        self.assertEqual(resolved['highlights']['Normal']['bg'], '#101010')
        self.assertEqual(resolved['highlights']['DiffText']['bg'], '#0b3458')
        self.assertEqual(resolved['highlights']['NormalNC']['fg'], '#cacaca')
        linked = defaults({'highlights': {'Normal': {'link': 'Comment'}, 'Comment': {'fg': '#123456'}}}, palette)
        self.assertEqual(linked['highlights']['Normal']['fg'], '#123456')
        self.assertIsNone(linked['highlights']['Normal']['bg'])
        self.assertEqual(resolved['icons']['ft']['markdown.gh'], ' ')
        self.assertGreater(len(resolved['icons']['mini']['filetype']), 900)
        old = {'highlights': {'diagnosticsignerror': {'italic': False}},
               'icon_styles': {'diagnostics.Error': {'fg': 'warning'}}}
        canonical = normalize_native(old)
        self.assertEqual(canonical['highlights'], {'DiagnosticSignError': {'italic': False, 'fg': 'warning'}})
        self.assertEqual(old['icon_styles']['diagnostics.Error']['fg'], 'warning')
        old['highlights']['diagnosticsignerror']['fg'] = 'error'
        with self.assertRaisesRegex(ValueError, 'conflicting Neovim preferences'):
            normalize_native(old)
        for path, value in [(('mini', 'default', 'unknown'), '?'), (('mini', 'filetype', 'test'), {}),
                            (('snacks', 'input', 'enabled'), 'x'), (('fillchars', 'foldopen'), 'AB')]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                validate_value({}, ('apps', 'nvim', 'icons', *path), value)

    def test_custom_groups_share_one_owner_across_layers(self):
        parent = normalize_native({'highlights': {'FooCustom': {'fg': '#123456', 'bold': True}}})
        profile = normalize_native({'highlights': {'fooCustom': {'fg': '#abcdef'}, 'Other': {'link': 'FOOCUSTOM'}}})
        merged = merge(parent, profile)['highlights']
        self.assertEqual(merged, {'foocustom': {'fg': '#abcdef', 'bold': True}, 'other': {'link': 'foocustom'}})
        del profile['highlights']['foocustom']['fg']
        self.assertEqual(merge(parent, profile)['highlights']['foocustom']['fg'], '#123456')
        with self.assertRaisesRegex(ValueError, 'FooCustom.*foocustom'):
            normalize_native({'highlights': {'FooCustom': {'fg': 'accent'}, 'foocustom': {'fg': 'warning'}}})

    @unittest.skipUnless(NVIM, 'Neovim unavailable')
    def test_plugin_bindings_without_dots_or_plugins(self):
        selected = {
            'dap': {'Stopped': 'S'},
            'kinds': {'Method': 'M'},
            'mini': {'file': {'devcontainer.json': '!'}},
            'fillchars': {'foldclose': '>'},
            'snacks': {'indent': {'scope': '&', 'chunk': {'arrow': '+'}}, 'picker': {'files': {'file': 'F'}}},
            'dashboard': {'actions': {'f': ''}},
            'gitsigns': {'signs': {'add': 'A'}, 'signs_staged': {'delete': '-'}},
            'lazy': {'list': {'2': 'L'}},
            'neotest': {'running_animated': {'3': 'N'}},
            'noice': {'cmdline': {'cmdline': ':'}},
            'bufferline': {'indicator': '|'},
            'todo': {'FIX': '!'},
            'venv_selector': {'selected': 'S', 'picker': {'poetry': 'P'}},
            'crates': {'text': {'version': '%'}, 'popup': {'text': {'title': 'T'}}},
            'render_markdown': {'table_border': {'2': '*'}, 'callout': {'note': '?'}},
            'which_key': {'rules': {'find': '%'}},
        }
        native = {'icons': selected}
        project_icons(native)
        with tempfile.TemporaryDirectory(prefix='dots nvim icons ü ') as tmp:
            root = Path(tmp)
            env = {**os.environ, 'HOME': tmp, 'USERPROFILE': tmp, 'XDG_CONFIG_HOME': tmp + '/config',
                   'XDG_DATA_HOME': tmp + '/data', 'XDG_STATE_HOME': tmp + '/state', 'XDG_CACHE_HOME': tmp + '/cache',
                   'DOTS_NVIM_TEST_RUNTIME': str(ROOT / 'config/nvim')}
            prefs = root / 'state/dots/current/theme/preferences.json'
            prefs.parent.mkdir(parents=True)
            prefs.write_text(json.dumps({'schema': 1, 'apps': {'nvim': {'options': native}}}), encoding='utf-8')
            script = root / 'provider test.lua'
            script.write_text(r"""
vim.opt.rtp = {vim.env.DOTS_NVIM_TEST_RUNTIME, vim.env.VIMRUNTIME}
local config = require("util.dots_config")
_G.LazyVim = {config={icons={dap={Stopped={"old","DiagnosticWarn","DapStoppedLine"}}}}}
config.options()
assert(vim.deep_equal(LazyVim.config.icons.dap.Stopped, {"S","DiagnosticWarn","DapStoppedLine"}))
assert(LazyVim.config.icons.mini == nil and vim.opt.fillchars:get().foldclose == ">")
assert(config.lazy_icons().list[2]=="L" and config.lazy_icons().list[1]=="●")
local options = {
  ["folke/snacks.nvim"]={dashboard={preset={keys={{key="f", action="find", icon="F"}}}}},
  ["nvim-mini/mini.icons"]={file={["devcontainer.json"]={hl="MiniIconsAzure"}}},
}
package.loaded["render-markdown.settings"] = {callout={default={note={rendered="! Note"}}}}
package.loaded["which-key.icons"] = {rules={{pattern="find", icon="F", color="green"}}}
package.loaded["crates.config"] = {build=function()
  return {text={version="   %s"}, popup={text={title=" %s"}}}
end}
for _, plugin in ipairs(require("config.icon_providers")) do
  local name = plugin[1]
  options[name] = options[name] or {}
  plugin.opts(nil,options[name])
end
local snacks=options["folke/snacks.nvim"]
assert(snacks.indent.scope.char=="&" and snacks.indent.chunk.char.arrow=="+")
assert(snacks.picker.icons.files.file=="F" and snacks.dashboard.preset.keys[1].icon=="")
assert(snacks.picker.icons.kinds.Method=="M" and options["folke/trouble.nvim"].icons.kinds.Method=="M")
assert(snacks.dashboard.preset.keys[1].action=="find")
assert(vim.deep_equal(options["nvim-mini/mini.icons"].file["devcontainer.json"], {glyph="!",hl="MiniIconsAzure"}))
assert(options["lewis6991/gitsigns.nvim"].signs.add.text=="A")
assert(options["nvim-neotest/neotest"].icons.running_animated[3]=="N")
assert(#options["nvim-neotest/neotest"].icons.running_animated==8)
assert(options["folke/noice.nvim"].cmdline.format.cmdline.icon==":")
assert(options["akinsho/bufferline.nvim"].options.indicator.icon=="|")
assert(options["folke/todo-comments.nvim"].keywords.FIX.icon=="!")
local venv=options["linux-cultist/venv-selector.nvim"].options
assert(venv.selected_venv_marker_icon=="S" and venv.picker_icons.poetry=="P")
local crates=options["Saecki/crates.nvim"]
assert(crates.text.version:format("1.2.3")=="  % 1.2.3" and crates.popup.text.title:format("regex")=="T regex")
local md=options["MeanderingProgrammer/render-markdown.nvim"]
assert(md.callout.note.rendered=="? Note" and md.pipe_table.border[1]=="┌" and md.pipe_table.border[2]=="*")
assert(options["folke/which-key.nvim"].icons.rules[1].color=="green")
assert(options["folke/which-key.nvim"].icons.rules[1].icon=="%")
""", encoding='utf-8')
            result = subprocess.run([NVIM, '--headless', '-u', 'NONE', '-i', 'NONE', '--noplugin', '-l', str(script)],
                                    env=env, cwd=root, capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
