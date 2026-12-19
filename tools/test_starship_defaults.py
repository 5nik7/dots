#!/usr/bin/env python3
"""Owned-home default-path and explicit override checks; never load live profiles."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

import test_shell_init as fixtures
REPO = fixtures.REPO


class Defaults(unittest.TestCase):
    setUp = fixtures.InitTests.setUp
    shell = fixtures.InitTests.shell

    def check_shell(self, name):
        scripts = {
            'bash': 'source "$DOTS/shells/environment.sh"; source "$DOTS/shells/environment.sh"; printf "VALUE<%s>" "${STARSHIP_CONFIG-}"',
            'zsh': 'source "$DOTS/shells/environment.sh"; source "$DOTS/shells/environment.sh"; printf "VALUE<%s>" "${STARSHIP_CONFIG-}"',
            'fish': 'source "$DOTS/shells/fish/config.fish"; source "$DOTS/shells/fish/config.fish"; echo "VALUE<$STARSHIP_CONFIG>"',
            'powershell': '. "$env:DOTS/lib/dots/shell/init.ps1"; . "$env:DOTS/lib/dots/shell/init.ps1"; Write-Output "VALUE<$env:STARSHIP_CONFIG>"',
            'xonsh': 'source @($DOTS + "/shells/xonsh/.xonshrc")\nsource @($DOTS + "/shells/xonsh/.xonshrc")\nprint("VALUE<" + __xonsh__.env.get("STARSHIP_CONFIG", "") + ">")',
        }
        if name == 'nu':
            path = json.dumps(str(self.repo/'shells/nushell/config.nu'), ensure_ascii=False)
            scripts[name] = 'source '+path+'; source '+path+'; print ($"VALUE<($env.STARSHIP_CONFIG? | default \'\')>")'
        for value in (None, str(self.repo/'config/starship/starship.toml'),
                      str(self.home/'.dots/configs/starship/starship.toml'), str(self.home/'custom override.toml')):
            expected = value or ''
            with self.subTest(shell=name, value=value):
                self.env.pop('STARSHIP_CONFIG', None)
                if value is not None: self.env['STARSHIP_CONFIG'] = value
                self.assertIn('VALUE<'+expected+'>', self.shell(name, scripts[name]).stdout)

    def test_bash(self): self.check_shell('bash')
    def test_zsh(self): self.check_shell('zsh')
    def test_fish(self): self.check_shell('fish')
    def test_nushell(self): self.check_shell('nu')
    def test_xonsh(self): self.check_shell('xonsh')
    def test_powershell(self): self.check_shell('powershell')

    def test_catalog_uses_home_for_active_blastoff_theme(self):
        doc = json.loads((REPO/'.dots/file-locations.json').read_text())
        row = next(r for r in doc['locations'] if r['id'] == 'windows-starship')
        self.assertEqual(row['target'], '${HOME}/.config/starship.toml')
        import sys
        sys.path.insert(0,str(REPO/"lib/dots/files"))
        from setup_starship import active_path
        from unittest.mock import patch
        with patch.dict('os.environ', {'HOME': str(self.home), 'STARSHIP_CONFIG': ''}):
            self.assertEqual(active_path(), self.home/'.config/starship.toml')

    def test_clink_cleanup_with_stubbed_windows_environment(self):
        if not shutil.which('lua'): self.skipTest('Lua unavailable')
        source = REPO/'profiles/windows/config/clink/starship.lua'
        script = '''local values = {STARSHIP_CONFIG=arg[2], USERPROFILE="C:/Users/njen"}
os.getenv=function(name) return values[name] end
os.setenv=function(name,value) values[name]=value end
io.popen=function() return {read=function() return "" end} end
dofile(arg[1])
print("VALUE<" .. (values.STARSHIP_CONFIG or "") .. ">")
'''
        fixture = self.root/'clink-test.lua'; fixture.write_text(script)
        for value, expected in [('C:\\Users\\njen\\dots\\configs\\starship\\starship.toml', ''),
                                ('/config/starship/starship.toml', '/config/starship/starship.toml'),
                                ('C:/custom/starship.toml', 'C:/custom/starship.toml')]:
            result = subprocess.run([shutil.which('lua'),str(fixture),str(source),value],env=self.env,
                                    capture_output=True,text=True,check=True)
            self.assertEqual(result.stdout.strip(), 'VALUE<'+expected+'>')


if __name__ == '__main__': unittest.main()
