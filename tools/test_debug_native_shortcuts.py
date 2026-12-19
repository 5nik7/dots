#!/usr/bin/env python3
"""Run command inspection through native POSIX shell adapters in disposable homes."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'lib/dots'))
from debug.fixtures import fixture


@unittest.skipIf(os.name == 'nt', 'POSIX dispatcher fixture')
class NativeShortcuts(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.repo, self.env, self.base = stack.enter_context(fixture(ROOT))
        self.home = Path(self.env['HOME'])
        empty = self.home/'empty bin'
        empty.mkdir()
        shadow = self.home/'shadow bin'
        shadow.mkdir()
        support = self.home/'support'
        support.symlink_to(self.env['PATH'], target_is_directory=True)
        directories = [empty, self.repo/'bin', self.home/'missing bin', shadow, support]
        self.directories = ['~/' + str(path.relative_to(self.home)) for path in directories]
        self.env.update(PATH=os.pathsep.join(map(str, directories)),
                        XONTRIBS_AUTOLOAD_DISABLED='*', XONSH_DATA_DIR=str(self.home/'xonsh-data'),
                        XONSH_CACHE_DIR=str(self.home/'xonsh-cache'), PYTHONDONTWRITEBYTECODE='1')
        for name in ('dots', 'dots-debug-path', 'dots-debug-command'):
            target = self.repo/'bin'/name
            shutil.copy2(ROOT/'bin'/name, target)
            target.write_text('#!' + shutil.which('bash') + '\n' + target.read_text().split('\n', 1)[1])
        self.listing = self.directories.copy()
        for index in (1, 3):
            target = directories[index]/'probe-cmd'
            target.write_text('#!' + shutil.which('sh') + '\ntouch "$HOME/invoked"\n')
            target.chmod(0o700)
            self.listing[index] += '/probe-cmd'

    def invoke(self, shell, code, warning=None, interactive=False):
        exe = shutil.which(shell)
        if not exe:
            self.skipTest(shell + ' unavailable')
        flags = {'bash': ['--noprofile', '--norc', '-O', 'expand_aliases'], 'zsh': ['-df'],
                 'fish': ['--no-config'], 'nu': ['--no-config-file'], 'xonsh': ['--no-rc']}[shell]
        if interactive:
            flags.append('-i')
        result = subprocess.run([exe, *flags, '-c', code], env=self.env, cwd=self.home,
                                text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 1 if warning else 0, result.stderr + result.stdout)
        if warning:
            self.assertIn(warning, result.stderr)
        else:
            self.assertEqual(result.stderr, '')
        self.assertFalse((self.home/'invoked').exists())
        return result.stdout

    def test_bash_zsh_and_fish_command_listing(self):
        for shell in ('bash', 'zsh', 'fish'):
            with self.subTest(shell=shell):
                setup = ('source "$DOTS/lib/dots/shell/debug-command.fish"' if shell == 'fish' else '''
source "$DOTS/bin/lib/common.sh"
source "$DOTS/lib/dots/shell/keys.bash"
source "$DOTS/shells/shared/functions.sh"
source "$DOTS/shells/shared/aliases.sh"
''')
                result = self.invoke(shell, setup + "\neval 'whch probe-cmd'\ndots debug command --all probe-cmd")
                self.assertEqual(result.splitlines(), self.listing + self.listing)

    def test_nu_selection_pipelines_and_legacy_path(self):
        definitions = self.home/'user commands.nu'
        definitions.write_text('def probe-cmd [] { echo "chosen function" }\ndef other [] { echo "sibling" }')
        setup = ('$env.dots_options = {DOTS_INIT_ALIASES: "1"}; source ' + json.dumps(str(self.repo/'lib/dots/shell/debug-command.nu')) +
                 '; source ' + json.dumps(str(self.repo/'lib/dots/shell/aliases.nu')) +
                 '; source ' + json.dumps(str(definitions)) + '; ')
        result = self.invoke('nu', setup + '''{
            hits: (whch probe-cmd | lines),
            direct: (dots debug command --all probe-cmd | lines),
            definition: (dots --color=never debug command -s probe-cmd),
            paths: (pth bin | lines),
            native_path: ('test/file' | path basename)
        } | to json --raw''')
        record = json.loads(result)
        self.assertEqual(record['hits'], ['~/user commands.nu', *self.listing])
        self.assertEqual(record['direct'], record['hits'])
        self.assertIn('chosen function', record['definition'])
        self.assertNotIn('sibling', record['definition'])
        self.assertEqual(record['paths'], self.directories)
        self.assertEqual(record['native_path'], 'file')
        (self.repo/'bin/dots-debug-path').write_text('# older route\n')
        self.assertEqual(self.invoke('nu', setup + 'pth').splitlines(), self.env['PATH'].split(os.pathsep))

    def test_fish_alias_and_inert_completion(self):
        directory = self.home/'autoload'
        directory.mkdir()
        (directory/'probe-danger.fish').write_text('echo touched > "$HOME/invoked"\nfunction probe-danger; end\n')
        source = self.home/'interactions.fish'
        source.write_text('alias probe-cmd \'touch "$HOME/invoked"\'\n'
                          'function probe-authored --description "alias probe-authored false"; echo authored; end\n'
                          "function 'probe-control\nprobe-injected'; end\n")
        setup = ('set -gp fish_function_path "$HOME/autoload"\n'
                 'source "$DOTS/lib/dots/shell/debug-command.fish"\nsource "$HOME/interactions.fish"\n')
        rows = self.invoke('fish', setup + 'whch probe-cmd\ndots debug command -a probe-cmd').splitlines()
        self.assertEqual(rows, ['probe-cmd (shell alias)', *self.listing] * 2)
        self.assertEqual(self.invoke('fish', setup + 'whch -s probe-cmd').strip(), """alias probe-cmd 'touch "$HOME/invoked"'""")
        self.invoke('fish', setup + 'whch -e probe-cmd', warning='No source file is available for alias probe-cmd')
        self.assertEqual(self.invoke('fish', setup + 'whch probe-authored').splitlines()[0], '~/interactions.fish')
        rows = self.invoke('fish', setup + 'source "$DOTS/lib/dots/completion/fish"\ncomplete -C "whch probe-"')
        self.assertIn('probe-cmd\tShell alias', rows)
        self.assertIn('probe-authored\tShell function', rows)
        self.assertIn('probe-danger\tShell function', rows)
        self.assertNotIn('probe-injected', rows)

    def test_nu_alias_declarations_and_files(self):
        definitions = self.home/'aliases with spaces.nu'
        text = 'alias probe-cmd = ^touch ($env.HOME | path join invoked)'
        definitions.write_text(text + '\n')
        decoy = self.home/'source'
        decoy.write_text('A file named source is not the owner of a prompt alias.\n')
        editor = self.repo/'bin/fixture-editor'
        editor.write_text('#!' + shutil.which('sh') + '\nprintf "%s\\n" "$@"\n')
        editor.chmod(0o700)
        self.env['VISUAL'] = 'fixture-editor'
        setup = ('$env.dots_options = {DOTS_INIT_ALIASES: "1"}; source ' + json.dumps(str(self.repo/'lib/dots/shell/debug-command.nu')) +
                 '; source ' + json.dumps(str(self.repo/'lib/dots/shell/aliases.nu')) +
                 '; source ' + json.dumps(str(definitions)) + '; alias "probe/slash" = ^touch invoked; ')
        record = json.loads(self.invoke('nu', setup + '''{
            hits: (whch probe-cmd | lines), direct: (dots debug command --all probe-cmd | lines),
            declaration: (whch --source probe-cmd | str trim), edit: (whch -e probe-cmd | str trim),
            prompt: (whch "probe/slash" | lines)
        } | to json --raw'''))
        self.assertEqual(record['hits'], ['probe-cmd (shell alias)  ~/aliases with spaces.nu', *self.listing])
        self.assertEqual(record['direct'], record['hits'])
        self.assertEqual(record['declaration'], text)
        self.assertEqual(record['edit'], str(definitions))
        self.assertEqual(record['prompt'], ['probe/slash (shell alias)', *self.directories])
        self.invoke('nu', setup + 'whch -e "probe/slash"', warning='No source file is available for alias probe/slash')
        self.env.update(DOTS_INIT_COMPLETION='1', DOTS_INIT_THEME='0')
        init = 'source ' + json.dumps(str(self.repo/'lib/dots/shell/init.nu')) + '; '
        alias = 'alias probe-visible = ^touch invoked; '
        self.assertEqual(self.invoke('nu', init + alias + 'whch probe-visible | lines | first',
                                     interactive=True).strip(), 'probe-visible (shell alias)')
        rows = json.loads(self.invoke('nu', init + alias +
            'alias "probe-two words" = ^touch invoked; '
            'do $env.config.completions.external.completer [dots debug command --all probe-] | to json --raw',
            interactive=True))
        self.assertIn(('probe-visible', 'Shell alias'), [(row['value'], row['description']) for row in rows])
        self.assertIn(('"probe-two words"', 'Shell alias'), [(row['value'], row['description']) for row in rows])

    def test_fish_aliases_shadowing_lookup_builtins(self):
        setup = '''builtin source "$DOTS/lib/dots/shell/debug-command.fish"
builtin source "$DOTS/lib/dots/completion/fish"
for name in printf functions contains count source
    alias "$name" 'builtin echo invoked > "$HOME/invoked"'
    whch --source "$name"
    builtin complete -C "whch $name"
    builtin functions --erase -- "$name"
end'''
        rows = self.invoke('fish', setup).splitlines()
        for name in ('printf', 'functions', 'contains', 'count', 'source'):
            self.assertIn(f"""alias {name} 'builtin echo invoked > "$HOME/invoked"'""", rows)
            self.assertIn(name + '\tShell alias', rows)

    def test_xonsh_selected_source_and_inert_aliases(self):
        definitions = self.home/'user commands.xsh'
        definitions.write_text(
            "from pathlib import Path\nimport sys\nsys.path.insert(0,str(Path($DOTS)/'lib/dots'))\n"
            "from shell.xonsh_debug import register\nregister(__xonsh__, Path($DOTS))\n"
            "def chosen(args):\n    print('chosen function')\naliases['probe-cmd'] = chosen\n"
            "@aliases.return_command\ndef trap(args):\n    Path('executed').touch()\n    return ['true']\n"
            "aliases['trap'] = trap\n")
        setup = 'source ' + json.dumps(str(definitions)) + '\n'
        result = self.invoke('xonsh', setup + """import json
hits = $(whch probe-cmd).splitlines()
direct = $(dots debug command --all probe-cmd).splitlines()
definition = $(dots --color=never debug command -s probe-cmd)
paths = $(pth bin).splitlines()
trap = $(whch trap).splitlines()
print(json.dumps([hits,direct,definition,paths,trap]))""")
        hits, direct, definition, paths, trap = json.loads(result)
        self.assertEqual(hits, ['~/user commands.xsh', *self.listing])
        self.assertEqual(direct, hits)
        self.assertIn('chosen function', definition)
        self.assertNotIn('trap', definition)
        self.assertEqual(paths, self.directories)
        self.assertEqual(trap, ['~/user commands.xsh', *self.directories])
        self.assertFalse((self.home/'executed').exists())
        (self.repo/'bin/dots-debug-path').write_text('# older route\n')
        self.assertEqual(self.invoke('xonsh', setup + 'pth').splitlines(), self.env['PATH'].split(os.pathsep))

    def test_xonsh_list_and_exec_aliases(self):
        definitions = self.home/'alias fixtures.xsh'
        definitions.write_text(
            "from pathlib import Path\nimport sys\nsys.path.insert(0, str(Path($DOTS)/'lib/dots'))\n"
            "from shell.xonsh_debug import register\nregister(__xonsh__, Path($DOTS))\n"
            "aliases['probe-cmd'] = ['touch', 'invoked']\n"
            "aliases['probe-visible'] = ['touch', 'invoked']\n"
            "aliases['probe/slash'] = 'echo $(touch invoked)'\n"
            "aliases['probe-control' + chr(10) + 'probe-injected'] = ['true']\n")
        setup = 'source ' + json.dumps(str(definitions)) + '\n'
        result = self.invoke('xonsh', setup + """import json
print(json.dumps([$(whch probe-cmd).splitlines(), $(dots debug command --all probe-cmd).splitlines(),
    $(whch --source probe-cmd).strip(), $(whch -s probe/slash).strip()]))""")
        hits, direct, words, code = json.loads(result)
        self.assertEqual(hits, ['probe-cmd (shell alias)', *self.listing])
        self.assertEqual(direct, hits)
        self.assertEqual(words, "aliases['probe-cmd'] = ['touch', 'invoked']")
        self.assertEqual(code, "aliases['probe/slash'] = 'echo $(touch invoked)'")
        self.invoke('xonsh', setup + 'whch -e probe-cmd', warning='No source file is available for alias probe-cmd')
        result = self.invoke('xonsh', setup + """from types import SimpleNamespace
from xonsh.events import events
from shell.xonsh_integration import register_interactive
__xonsh__.ctx['dots_options'] = dict(DOTS_INIT_COLORS='0', DOTS_INIT_THEME='0', DOTS_INIT_COMPLETION='1')
register_interactive(__xonsh__, events, Path($DOTS), Path($HOME), ['dots', 'whch'])
ctx = SimpleNamespace(command='whch', args=[SimpleNamespace(value='whch')], arg_index=1, prefix='probe-')
print(sorted(__xonsh__.completers['dots'](SimpleNamespace(command=ctx))))""")
        self.assertIn('probe-visible', result)
        self.assertNotIn('probe-injected', result)
        result = self.invoke('xonsh', setup + """aliases['dots'] = 'echo $(touch invoked)'
whch dots
whch --source dots""")
        self.assertEqual(result.splitlines()[0], 'dots (shell alias)')
        self.assertIn("aliases['dots'] = 'echo $(touch invoked)'", result)


if __name__ == '__main__':
    unittest.main()
