"""Invoke the public .ln adapter in available, isolated native shells."""
import json
import os
from pathlib import Path
import shutil
import unittest
import test_shell_init as fixture
REPO = fixture.REPO


class LinkAliases(unittest.TestCase):
    setUp=fixture.InitTests.setUp
    shell=fixture.InitTests.shell
    dots=fixture.InitTests.dots
    generated=fixture.InitTests.generated

    def check(self, shell):
        shutil.copy2(REPO/'bin/dots-link',self.repo/'bin/dots-link')
        (self.repo/'scripts').mkdir(exist_ok=True)
        shutil.copy2(REPO/'scripts/dots-link.ps1',self.repo/'scripts/dots-link.ps1')
        source=self.home/'snow 雪';source.write_text('link me')
        target=self.home/'target'
        self.env.update(DOTS_LINK_SOURCE=str(source),DOTS_LINK_TARGET=str(target),DOTS_INIT_THEME='0')
        tail={
            'bash':'\n.ln "$DOTS_LINK_SOURCE" "$DOTS_LINK_TARGET" --json\n',
            # zsh parses the complete -c input before the sourced hook defines
            # aliases. Eval models the next interactive input line.
            'zsh':'\neval \'.ln "$DOTS_LINK_SOURCE" "$DOTS_LINK_TARGET" --json\'\n',
            'fish':'\n.ln "$DOTS_LINK_SOURCE" "$DOTS_LINK_TARGET" --json\n',
            'nu':'\n.ln $env.DOTS_LINK_SOURCE $env.DOTS_LINK_TARGET --json\n',
            'xonsh':'\n.ln $DOTS_LINK_SOURCE $DOTS_LINK_TARGET --json\n',
            'powershell':'\n.ln $env:DOTS_LINK_SOURCE $env:DOTS_LINK_TARGET --json\n'}[shell]
        result=self.shell(shell,self.generated(shell)+tail,interactive=shell in ('bash','zsh'))
        self.assertEqual(json.loads(result.stdout)['items'][-1]['target'],str(target))
        self.assertTrue(target.is_symlink());self.assertEqual(target.read_text(),'link me')
    def test_fish_shortcut_switch_preserves_user_functions(self):
        fixture.InitTests.minimal_tools(self)
        self.shell('fish', """
set -g dots_shell_tools
source "$DOTS/shells/fish/config.fish"
functions -q .d .ds rlp .ln pth whch; or exit 42
function .d; echo mine; end
set -gx DOTS_INIT_ALIASES 0
source "$DOTS/shells/fish/config.fish"
for name in .ds rlp .ln pth whch
    functions -q $name; and exit 43
end
test (.d) = mine; and functions -q dots; or exit 44
set -gx DOTS_INIT_ALIASES 1
set -gx DOTS_INIT_COMMANDS 0
source "$DOTS/shells/fish/config.fish"
functions -q .ln; and exit 45
functions -q .ds whch; or exit 46
test (.d) = mine
""", interactive=True)

    def test_xonsh_shortcut_switch_preserves_user_aliases(self):
        fixture.InitTests.minimal_tools(self)
        self.shell('xonsh', """
dots_shell_tools = []
source @($DOTS + '/shells/xonsh/.xonshrc')
keys = ['.d','.ds','rlp','.ln','path','pth','whch']
assert all(k in aliases for k in keys)
aliases['.d'] = ['mine']
$DOTS_INIT_ALIASES = '0'
source @($DOTS + '/shells/xonsh/.xonshrc')
assert [k for k in keys if k in aliases] == ['.d']
assert aliases['.d'] == ['mine'] and 'dots' in aliases
$DOTS_INIT_ALIASES = '1'
$DOTS_INIT_COMMANDS = '0'
source @($DOTS + '/shells/xonsh/.xonshrc')
assert aliases['.d'] == ['mine'] and 'whch' in aliases and '.ln' not in aliases
""", interactive=True)

    def test_bash(self):self.check('bash')
    def test_zsh(self):self.check('zsh')
    def test_fish(self):self.check('fish')
    def test_nu(self):self.check('nu')
    def test_xonsh(self):self.check('xonsh')
    def test_powershell(self):self.check('powershell')


if __name__=='__main__':unittest.main()
