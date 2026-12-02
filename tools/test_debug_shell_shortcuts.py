#!/usr/bin/env python3
"""Check native command inspection and shortcut ownership in disposable shells."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib/dots'))
from debug.fixtures import fixture


class DebugShellShortcuts(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.repo, self.env, self.base = stack.enter_context(fixture(ROOT))
        self.env['PATH'] = str(self.repo / 'bin') + os.pathsep + self.env['PATH']
        self.route = self.repo / 'bin/dots-debug-path'
        shutil.copy2(ROOT / 'bin/dots-debug-path', self.route)
        self.source = self.base / 'source ü file'
        self.source.write_text('sibling() { echo unrelated; }\nfound() { echo requested; }\n')
        self.env['SOURCE_FILE'] = str(self.source)
        if os.name != 'nt':
            dots = self.repo / 'bin/dots'
            dots.write_text('#!' + sys.executable + '''
import json, os, sys
keys = ('NAME', 'FILE', 'LINE', 'SHELL', 'STDIN')
fields = {k: os.getenv('DOTS_DEBUG_FUNCTION_' + k, '') for k in (*keys, 'AUTOLOAD')}
alias = {k: os.getenv('DOTS_DEBUG_ALIAS_' + k, '') for k in keys}
body = sys.stdin.read() if fields['STDIN'] or alias['STDIN'] else ''
print(json.dumps(dict(fields, alias=alias, args=sys.argv[1:], body=body)))
''')

    def shell(self, shell, code):
        flags = ['-df', '-c'] if shell == 'zsh' else ['--noprofile', '--norc', '-O', 'expand_aliases', '-c']
        setup = '''
source "$DOTS/bin/lib/common.sh"
source "$DOTS/lib/dots/shell/keys.bash"
source "$DOTS/shells/shared/functions.sh"
source "$DOTS/shells/shared/aliases.sh"
source "$SOURCE_FILE"
'''
        # -c is parsed before Zsh has read the aliases. Parse the test input
        # after initialization, as a user entering a second command would.
        result = subprocess.run([shutil.which(shell), *flags, setup + 'eval "$TEST_COMMANDS"'],
                                cwd=self.base, env=dict(self.env, TEST_COMMANDS=code),
                                capture_output=True, text=True, timeout=10, input='')
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    @unittest.skipIf(os.name == 'nt', 'requires native Bash/Zsh')
    def test_capture_and_alias_arguments(self):
        for shell in ('bash', 'zsh'):
            if not shutil.which(shell):
                continue
            with self.subTest(shell=shell):
                lines = self.shell(shell, '''
path query
pth query
whch found
whch --source found
whch -e found
dots --color=never debug command --all -- missing
dots debug command -- route found
inline_fn() { echo inline-only; }
whch -s inline_fn
''').splitlines()
                path, pth, found, source, edit, missing, legacy, inline = map(json.loads, lines)
                self.assertEqual(path['args'], ['debug', 'path', '-s', 'query'])
                self.assertEqual(pth, path)
                self.assertEqual(found['args'], ['debug', 'command', '--all', 'found'])
                for row in (found, source, edit):
                    self.assertEqual(row['NAME'], 'found')
                    self.assertEqual(row['FILE'], str(self.source))
                self.assertFalse(found['STDIN'] or edit['STDIN'])
                self.assertIn('requested', source['body'])
                self.assertNotIn('unrelated', source['body'])
                self.assertIn('inline-only', inline['body'])
                self.assertFalse(inline['FILE'] or missing['NAME'] or legacy['NAME'])

    @unittest.skipIf(os.name == 'nt', 'requires native Bash/Zsh')
    def test_alias_capture_precedence_and_literal_lookup(self):
        for shell in ('bash', 'zsh'):
            if not shutil.which(shell):
                continue
            with self.subTest(shell=shell):
                self.env.update(DOTS_DEBUG_ALIAS_NAME='previous', DOTS_DEBUG_ALIAS_FILE='/inherited',
                                DOTS_DEBUG_ALIAS_LINE='77', DOTS_DEBUG_ALIAS_STDIN='inherited')
                rows = self.shell(shell, '''
alias found='printf "$(touch "$HOME/ran")" | cat
echo next-line'
alias -- '-dash=touch "$HOME/ran"'
alias local='touch "$HOME/ran"'
whch found
dots debug command --source found
whch -e found
whch -s -- -dash
whch -s local
whch -s 'found*'
whch -s 'unknown=touch "$HOME/ran"'
if builtin alias -- unknown >/dev/null 2>&1; then exit 17; fi
if [[ -n ${ZSH_VERSION:-} ]]; then builtin unsetopt aliases; else builtin shopt -u expand_aliases; fi
dots debug command --source found
printf '%s\n' "$DOTS_DEBUG_ALIAS_NAME"
''').splitlines()
                listed, source, edit, dash, local, wildcard, assignment, disabled = map(json.loads, rows[:-1])
                self.assertEqual(rows[-1], 'previous')
                for row in (listed, source, edit):
                    self.assertEqual(row['NAME'], 'found')
                    self.assertEqual(row['alias']['NAME'], 'found')
                    self.assertEqual(row['alias']['SHELL'], shell)
                    self.assertFalse(row['alias']['FILE'] or row['alias']['LINE'])
                for row in (listed, edit, wildcard, assignment):
                    self.assertFalse(row['alias']['STDIN'] or row['body'])
                self.assertFalse(wildcard['alias']['NAME'] or assignment['alias']['NAME'])
                self.assertTrue(source['body'].startswith('alias found='))
                self.assertIn('$HOME/ran', source['body'])
                self.assertIn('next-line', source['body'])
                self.assertNotIn('requested', source['body'])
                self.assertFalse(source['STDIN'])
                self.assertEqual(dash['alias']['NAME'], '-dash')
                self.assertEqual(local['alias']['NAME'], 'local')
                self.assertEqual(disabled['alias']['NAME'], '')
                self.assertIn('requested', disabled['body'])
                self.assertFalse((Path(self.env['HOME'])/'ran').exists())

    @unittest.skipUnless(shutil.which('zsh') and os.name != 'nt', 'requires Zsh')
    def test_zsh_global_disabled_suffix_and_slash_aliases(self):
        global_alias, disabled, suffix, slash = map(json.loads, self.shell('zsh', '''
alias -g DotsGlobal='| touch "$HOME/ran"'
alias -s dotsuffix='touch "$HOME/ran"'
alias './dots-command=touch "$HOME/ran"'
whch -s 'DotsGlobal'
builtin disable -a 'DotsGlobal'
whch -s 'DotsGlobal'
whch -s dotsuffix
whch -s './dots-command'
''').splitlines())
        self.assertIn('alias -g DotsGlobal=', global_alias['body'])
        self.assertFalse(disabled['alias']['NAME'] or suffix['alias']['NAME'])
        self.assertEqual(slash['alias']['NAME'], './dots-command')
        self.assertFalse((Path(self.env['HOME'])/'ran').exists())

    @unittest.skipIf(os.name == 'nt', 'requires native Bash/Zsh')
    def test_older_or_missing_route_keeps_original_path_formatter(self):
        self.route.write_text('#!/bin/sh\n# old route\nexit 0\n')
        for shell in ('bash', 'zsh'):
            if shutil.which(shell):
                output = self.shell(shell, 'pth\n')
                self.assertEqual(output, self.shell(shell, 'p:\n'))
        self.route.unlink()
        if shutil.which('zsh'):
            code = '''
typeset -A zsh
zsh[profile_local]="$SOURCE_FILE"
DOTS_PLATFORM=termux
source "$DOTS/shells/shared/aliases.sh"
spath() { printf 'legacy'; }
eval 'pth'
'''
            self.assertEqual(self.shell('zsh', code), 'legacy')

    @unittest.skipIf(os.name == 'nt', 'requires native Bash/Zsh')
    def test_shadowing_or_disabled_executable_keeps_path_fallback(self):
        shadow = self.base / 'other bin'
        shadow.mkdir()
        other = shadow / 'dots'
        other.write_text('#!' + shutil.which('sh') + '\nexit 49\n')
        other.chmod(0o700)
        self.env['PATH'] = str(shadow) + os.pathsep + self.env['PATH']
        for shell in ('bash', 'zsh'):
            if shutil.which(shell):
                self.assertEqual(self.shell(shell, 'pth'), self.shell(shell, 'p:'))
        other.unlink()
        self.route.chmod(0o600)
        for shell in ('bash', 'zsh'):
            if shutil.which(shell):
                self.assertEqual(self.shell(shell, 'pth'), self.shell(shell, 'p:'))

    @unittest.skipIf(os.name == 'nt', 'requires native Bash/Zsh')
    def test_relative_source_after_cd_keeps_definition_without_an_edit_target(self):
        (self.base / 'relative.sh').write_text('relative_fn() { echo ORIGINAL; }\n')
        other = self.base / 'elsewhere'
        other.mkdir()
        (other / 'relative.sh').write_text('relative_fn() { echo WRONG; }\n')
        for shell in ('bash', 'zsh'):
            if shutil.which(shell):
                code = '''
source ./relative.sh
builtin cd elsewhere
whch --edit relative_fn
whch --source relative_fn
'''
                edit, source = map(json.loads, self.shell(shell, code).splitlines())
                self.assertEqual(edit['NAME'], 'relative_fn')
                self.assertEqual(edit['FILE'], '')
                self.assertIn('ORIGINAL', source['body'])

    @unittest.skipUnless(shutil.which('zsh') and os.name != 'nt', 'requires Zsh')
    def test_autoload_lookup_without_execution(self):
        path = self.base / 'deferred'
        path.write_text('echo invoked > "$HOME/ran"\n')
        rows = self.shell('zsh', '''
fpath=("$PWD" "${fpath[@]}")
autoload -Uz deferred
whch -s deferred
print -r -- "${functions_source[deferred]}"
''').splitlines()
        self.assertEqual(json.loads(rows[0])['FILE'], str(path))
        self.assertEqual(json.loads(rows[0])['AUTOLOAD'], '1')
        self.assertEqual(rows[1], '')
        self.assertFalse((self.base / 'home/ran').exists())

    @unittest.skipUnless(shutil.which('pwsh') or shutil.which('powershell'), 'requires PowerShell')
    def test_powershell_caller_function_and_shortcuts(self):
        entry = self.repo / 'lib/dots/files/entry.ps1'
        entry.write_text('''
function Invoke-DotsFiles {
    param($Root, $Controller, $CliArguments, $Presentation, $PythonCommand, $InputText)
    @{args=$CliArguments; name=$env:DOTS_DEBUG_FUNCTION_NAME; file=$env:DOTS_DEBUG_FUNCTION_FILE;
      aliasName=$env:DOTS_DEBUG_ALIAS_NAME; aliasFile=$env:DOTS_DEBUG_ALIAS_FILE;
      aliasStdin=$env:DOTS_DEBUG_ALIAS_STDIN; body=$InputText; stdin=$env:DOTS_DEBUG_FUNCTION_STDIN} | ConvertTo-Json -Compress
    $script:DotsFilesExitCode = 0
}
''')
        client = self.base / 'client.ps1'
        client.write_text("""
. (Join-Path $env:DOTS 'shells/powershell/helpers.ps1')
function dots { & (Join-Path $env:DOTS 'bin/dots.ps1') @args }
function found { 'requested' }
function sibling { 'unrelated' }
$env:DOTS_DEBUG_FUNCTION_NAME = 'previous'
whch found
whch -s found
whch -e found
pth query
Set-Alias -Name found -Value 'touch "$HOME/ran"; ''quoted'''
Set-Alias -Name dots -Value sibling
$env:DOTS_DEBUG_ALIAS_FILE = 'inherited'
whch found
whch --source FOUND
whch --edit found
whch --source 'fou*'
if ($env:DOTS_DEBUG_ALIAS_FILE -ne 'inherited') { exit 10 }
if ($env:DOTS_DEBUG_FUNCTION_NAME -ne 'previous') { exit 9 }
""", encoding='utf-8-sig')
        ps = shutil.which('pwsh') or shutil.which('powershell')
        result = subprocess.run([ps, '-NoLogo', '-NoProfile', '-NonInteractive', '-File', str(client)],
                                env=self.env, cwd=self.base, text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        found, source, edit, path, listed, alias_source, alias_edit, wildcard = map(json.loads, result.stdout.splitlines())
        self.assertEqual(found['args'], ['debug', 'command', '--all', 'found'])
        self.assertEqual(found['file'], str(client))
        self.assertEqual(found['name'], 'found')
        self.assertFalse(found['stdin'] or edit['stdin'])
        self.assertIn('requested', source['body'])
        self.assertNotIn('unrelated', source['body'])
        self.assertEqual(path['args'], ['debug', 'path', '-s', 'query'])
        self.assertEqual(listed['aliasName'], 'found')
        self.assertEqual(listed['name'], 'found')
        self.assertEqual(alias_source['aliasName'], 'FOUND')
        self.assertEqual(alias_source['body'], """Set-Alias -Name 'found' -Value 'touch "$HOME/ran"; ''quoted'''""")
        self.assertFalse(alias_source['stdin'] or wildcard['aliasName'])
        self.assertFalse(listed['aliasStdin'] or alias_edit['aliasStdin'] or alias_edit['aliasFile'])
        self.assertFalse((Path(self.env['HOME'])/'ran').exists())

    @unittest.skipUnless(os.name == 'nt', 'native Windows PowerShell PATH resolution')
    def test_native_windows_whch_and_command_list_the_complete_path(self):
        home = Path(self.env['HOME'])
        first, missing, empty, last = (home/name for name in ('first bin', 'missing bin', 'empty bin', 'last bin'))
        empty.mkdir()
        name = 'dots-fixture-command'
        for directory in (first, last):
            directory.mkdir()
            (directory/(name + '.cmd')).write_text('@echo off\necho invoked>"%USERPROFILE%\\invoked"\n')
        shutil.copy2(ROOT/'bin/dots-debug-command', self.repo/'bin/dots-debug-command')
        directories = [first, missing, empty, last, *map(Path, self.env['PATH'].split(os.pathsep))]
        expected = []
        for directory in directories:
            path = directory/(name + '.cmd') if directory in (first, last) else directory
            expected.append(str(Path('~')/path.relative_to(home)) if path.is_relative_to(home) else str(path))
        env = dict(self.env, PATH=os.pathsep.join(map(str, directories)), PATHEXT='.EXE;.COM;.BAT;.CMD',
                   DOTS_COLOR='never', TEST_NAME=name)
        script = '''
. (Join-Path $env:DOTS 'shells/powershell/helpers.ps1')
function dots { & (Join-Path $env:DOTS 'bin/dots.ps1') @args }
@{shortcut=@(whch $env:TEST_NAME); direct=@(dots debug command --all $env:TEST_NAME)} | ConvertTo-Json -Compress
'''
        engines = [exe for exe in ('powershell', 'pwsh') if shutil.which(exe)]
        if not engines:
            self.skipTest('native Windows PowerShell engines unavailable')
        for engine in engines:
            with self.subTest(engine=engine):
                result = subprocess.run([shutil.which(engine), '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', script],
                                        cwd=self.base, env=env, text=True, capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), dict(shortcut=expected, direct=expected))
                self.assertFalse((home/'invoked').exists())


if __name__ == '__main__':
    unittest.main()
