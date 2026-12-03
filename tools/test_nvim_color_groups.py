#!/usr/bin/env python3
"""Check curated highlight families against the shipped inventory and personal Lua."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib/dots'))
from nvim_catalog import catalog
from nvim_color_groups import FAMILIES, PROTECTED, simple_native_groups


class ColorFamilies(unittest.TestCase):
    def test_membership_and_symbolic_defaults(self):
        inventory = catalog()
        native = inventory['highlights']
        owners = {}
        for family, members in FAMILIES.items():
            with self.subTest(family=family):
                self.assertGreater(len(members), 1)
                for member in members:
                    self.assertIn(member, native)
                    self.assertNotIn(member, PROTECTED)
                    self.assertNotIn(member, owners)
                    owners[member] = family
                for variant in ({}, inventory['mocha']):
                    # Compare symbolic roles (including $surface and mixes). Even two
                    # fields with the same RGB in an actual palette may differ here.
                    resolved = []
                    for member in members:
                        seen = set()
                        name = member
                        while True:
                            self.assertNotIn(name, seen)
                            seen.add(name)
                            style = {**native[name], **variant.get(name, {})}
                            if 'link' not in style:
                                break
                            self.assertEqual(set(style), {'link'})
                            name = style['link']
                        self.assertTrue(style, member)
                        resolved.append(style)
                    for member, style in zip(members, resolved):
                        self.assertEqual(style, resolved[0], member)

        # No unrelated syntax, status, dashboard or icon can inherit a family
        # assignment through a native link, including a multi-step chain.
        for name, style in native.items():
            parent = style.get('link')
            if parent in owners:
                self.assertEqual(owners.get(name), owners[parent], f'{name} links to {parent}')

    def test_family_boundaries(self):
        members = set().union(*FAMILIES.values())
        self.assertLessEqual(PROTECTED, catalog()['highlights'].keys())
        self.assertLessEqual(catalog()['mocha'].keys(), PROTECTED)
        self.assertLessEqual({k for k in catalog()['highlights'] if k.startswith('SnacksDashboard')}, PROTECTED)
        self.assertIn('SnacksPickerBorder', FAMILIES['borders'])
        self.assertIn('SnacksInputTitle', FAMILIES['titles'])
        self.assertTrue({'FloatBorder', 'FloatTitle', 'TelescopeBorder'} <= PROTECTED)
        self.assertIn('@function.method', FAMILIES['functions'])
        self.assertIn('DiagnosticSignError', FAMILIES['diagnostic_error'])
        self.assertTrue({'Function', 'MiniIconsAzure', 'DiagnosticError', 'MiniIconsRed'}.isdisjoint(members))
        self.assertTrue({'DiagnosticVirtualTextError', 'GitSignsAdd', 'SnacksIndentScope'} <= PROTECTED)
        self.assertNotIn('BlinkCmpDocSeparator', FAMILIES['borders'])

    def test_explicit_native_fields_remain_discoverable(self):
        custom = {'highlights': {
            'SnacksDashboardIcon': {'fg': 'blue'}, '@function.call': {'bold': False},
            'CustomPlugin': {'link': 'WarningMsg'}, 'borders': {'fg': 'red'},
            'NoSetting': {'fg': None}, 'Empty': {},
        }}
        self.assertEqual(simple_native_groups({}), PROTECTED)
        self.assertEqual(simple_native_groups(custom), PROTECTED | {'@function.call', 'CustomPlugin', 'borders'})

    @unittest.skipUnless(shutil.which('nvim'), 'requires Neovim to read personal color callbacks')
    def test_shipped_personal_callbacks_are_protected(self):
        # Track writes even if the personally assigned value matches the upstream
        # value. A diff between before and after would miss those assignments.
        script = """
local root = arg[1]
vim.opt.rtp = { root .. "/config/nvim", vim.env.VIMRUNTIME }
local inventory = vim.json.decode(table.concat(vim.fn.readfile(root .. "/lib/dots/nvim_inventory.json"), "\\n"))
local highlights, originals, touched = {}, {}, {}
for name, fields in pairs(inventory.highlights) do
  highlights[name] = setmetatable({ link = fields.link }, {
    __newindex = function(_, _, _) touched[name] = true end,
  })
  originals[name] = highlights[name]
end
local palette = setmetatable({}, { __index = function() return "#aabbcc" end })
local personal = require("config.highlights.anodize")
personal.configure(highlights, palette)
for name, style in pairs(highlights) do
  if style ~= originals[name] then touched[name] = true end
end
package.loaded["anodize"] = { get_palette = function() return { colors = palette } end }
local bufferline, source = {}, {}
for name in pairs(inventory.highlights) do
  if name:find("^BufferLine") then
    local key = name:sub(11):gsub("(%l)(%u)", "%1_%2"):lower()
    bufferline[key], source[key] = {}, name
  end
end
for key, style in pairs(personal.bufferline({ highlights = bufferline })) do
  if next(style) then touched[source[key]] = true end
end
package.loaded["catppuccin"] = { options = { flavour = "mocha" } }
package.loaded["catppuccin.palettes"] = { get_palette = function() return palette end }
for name in pairs(require("config.highlights.catppuccin")(palette)) do
  if inventory.highlights[name] then touched[name] = true end
end
io.write(vim.json.encode(vim.tbl_keys(touched)))
"""
        with tempfile.TemporaryDirectory(prefix='dots nvim family ü ') as temp:
            test_root = Path(temp)
            script_path = test_root / 'personal.lua'
            script_path.write_text(script, encoding='utf-8')
            env = {**os.environ, 'HOME': temp, 'USERPROFILE': temp,
                   **{f'XDG_{field}_HOME': str(test_root / field.lower())
                      for field in ('CONFIG', 'DATA', 'STATE', 'CACHE')}}
            run = subprocess.run([shutil.which('nvim'), '--headless', '-u', 'NONE', '-i', 'NONE',
                                  '--noplugin', '-l', str(script_path), str(ROOT)],
                                 check=True, capture_output=True, text=True, cwd=temp, env=env, timeout=15)
        self.assertLessEqual(set(json.loads(run.stdout)), PROTECTED)


if __name__ == '__main__':
    unittest.main()
