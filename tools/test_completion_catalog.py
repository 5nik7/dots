#!/usr/bin/env python3
"""Audit every first-party route from live static metadata in an owned checkout.

No command actions, plugin backends, user configuration or package managers run.
The private typed projection must round-trip to the ordinary literal protocol.
"""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import unittest

import test_completion_colors as fixtures
from command_metadata import BUILTINS, catalog, read


@unittest.skipUnless(os.name != 'nt' and shutil.which('bash'), 'requires a native POSIX Bash fixture; Windows bash.exe may be WSL interop')
class CompletionCatalog(unittest.TestCase):
    setUp = fixtures.CompletionColors.setUp

    def test_wiki_heading_records_follow_page_and_flags(self):
        shutil.copy2(fixtures.ROOT/'.dots/wiki.json', self.root/'.dots/wiki.json')
        (self.root/'docs').mkdir()
        (self.root/'docs/neovim.md').write_text(
            '# Neovim\n## Inspect and set up safely\n### Setup\n## Other\n### Setup\n', encoding='utf-8')
        expected = [('Inspect and set up safely', ''), ('#setup', 'Inspect and set up safely / Setup'),
                    ('Other', ''), ('#setup-1', 'Other / Setup')]
        for tail, choices in ((['Neovim', '--source', ''], expected), (['--source', 'Neovim', 'In'], expected[:1]),
                              (['Neovim', ''], []), (['--source', 'Unknown', ''], [])):
            words = ['dots', 'wiki', 'show', *tail]
            for shell in ('bash', 'fish', 'zsh'):
                with self.subTest(shell=shell, tail=tail):
                    cmd = [str(self.root/'bin/dots'), '__complete', shell, str(len(words)-1)]
                    typed = ['--display-types'] if shell == 'zsh' else []
                    result = subprocess.run([*cmd, *typed, '--', *words], env=self.env, cwd=self.home,
                                            capture_output=True, text=True, timeout=15, check=True)
                    role = '\tvalue' if typed else ''
                    self.assertEqual(result.stdout, ''.join(f'candidate\t{v}\t{d}{role}\n' for v, d in choices))

    def debug_environment(self, *directories):
        search = [*directories, self.root/'bin', Path(shutil.which('bash')).resolve().parent,
                  Path(sys.executable).resolve().parent]
        return dict(self.env, PATH=os.pathsep.join(map(str, dict.fromkeys(search))))

    def test_debug_lookup_operands_and_shortcuts(self):
        folder = self.home/'bin space'
        folder.mkdir()
        name = 'owned-雪 [tool]'
        target = folder/name
        target.write_text('#!/bin/sh\ntouch "$HOME/command-was-run"\n')
        target.chmod(0o755)
        (folder/'owned-alias').symlink_to(target)
        (folder/'owned-not-executable').write_text('source')
        env = dict(self.debug_environment(folder), _DOTS_DEBUG_FUNCTION_NAMES='owned-function\nowned-alias',
                   _DOTS_DEBUG_ALIAS_NAMES='owned-alias')
        for shell in ('bash', 'zsh', 'fish'):
            for words in (['whch', 'owned-'], ['whch', '-e', 'owned-'],
                          ['dots-debug-command', '-s', 'owned-'], ['dots', 'debug', 'command', '-a', 'owned-']):
                options = ['--display-types'] if shell == 'zsh' else []
                result = subprocess.run([str(self.root/'bin/dots'), '__complete', shell, str(len(words)-1),
                                         *options, '--', *words], env=env, cwd=self.home, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                rows = [line.split('\t') for line in result.stdout.splitlines()]
                self.assertEqual([(row[1], row[2]) for row in rows],
                                 [('owned-alias', 'Shell alias'), ('owned-function', 'Shell function'),
                                  (name, 'PATH executable')], words)
                if options: self.assertEqual({row[3] for row in rows}, {'command'})
            words = ['pth', '~/bin']
            result = subprocess.run([str(self.root/'bin/dots'), '__complete', shell, '1', '--', *words],
                                    env=env, cwd=self.home, capture_output=True, text=True, check=True)
            self.assertIn('candidate\t~/bin space\t', result.stdout)
        self.assertFalse((self.home/'command-was-run').exists())

    def test_debug_completers_see_parent_shell_bindings(self):
        scripts = {
            'bash': """source "$DOTS/lib/dots/completion/bash"
                shopt -s expand_aliases
                only_in_debug_shell() { touch "$HOME/called"; }
                alias only_in_debug_alias='touch "$HOME/called"'
                COMP_WORDS=(whch only_in_debug); COMP_CWORD=1
                _dots_complete_bash
                printf '%s\\n' "${COMPREPLY[@]}" """,
            'zsh': """compdef() { :; }; source "$DOTS/lib/dots/completion/zsh"
                only_in_debug_shell() { touch "$HOME/called"; }
                alias -g only_in_debug_alias='touch "$HOME/called"'
                compadd() { print -rl -- "${candidates[@]}"; }
                words=(whch only_in_debug); CURRENT=2; _dots""",
            'fish': """source "$DOTS/lib/dots/completion/fish"
                function only_in_debug_shell; touch "$HOME/called"; end
                alias only_in_debug_alias 'touch "$HOME/called"'
                complete -C 'whch only_in_debug'""",
        }
        for shell, script in scripts.items():
            if not shutil.which(shell): continue
            flags = {'bash':['--norc'], 'zsh':['-df'], 'fish':['--no-config']}[shell]
            result = subprocess.run([shutil.which(shell), *flags, '-c', script], env=self.debug_environment(),
                                    cwd=self.home, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('only_in_debug_shell', result.stdout, shell + result.stderr)
            self.assertIn('only_in_debug_alias', result.stdout, shell + result.stderr)
        self.assertFalse((self.home/'called').exists())

    def test_progress_functions_presets_and_literal_arguments(self):
        sentinel = self.root/'bin/progress-test-child'
        sentinel.write_text('#!/bin/sh\ntouch "$HOME/child-was-run"\n')
        sentinel.chmod(0o755)
        def records(*words):
            base = [str(self.root/'bin/dots'), '__complete', 'zsh', str(len(words)-1)]
            result = subprocess.run([*base, '--display-types', '--', *words], env=self.debug_environment(),
                                    cwd=self.home, capture_output=True, text=True, timeout=15, check=True)
            self.assertEqual(result.stderr, '')
            self.assertNotIn('\x1b', result.stdout)
            return [line.split('\t') for line in result.stdout.splitlines()]

        for name in ('spinner', 'run_with_spinner', 'progbar', 'progress_bar',
                     'run_with_progbar', 'run_with_progress_bar'):
            with self.subTest(name=name):
                flags = {row[1] for row in records(name, '--') if row[3] == 'option'}
                self.assertTrue({'--style', '--preset', '--icons', '--color', '--mode', '--list'} <= flags)
                self.assertEqual('--pid' in flags, name in ('progbar', 'progress_bar'))
                self.assertEqual({'--exec', '--show-result', '--no-result'} <= flags, name != 'spinner')
                self.assertEqual(records(name, '-m', '--exec', '--style', 'nerd'),
                                 [['candidate', 'nerd-font', 'Style ' + ('20' if name.endswith('spinner') else '1'), 'value']])
        self.assertEqual(records('progress_bar', '--color=al'), [['candidate', '--color=always', 'Force on', 'value']])
        self.assertEqual([row[1] for row in records('progbar', '--list', '--')], ['--color', '--icons'])
        self.assertEqual(records('progbar', 'li'), [['candidate', 'list', 'Preview all progress bars', 'command']])
        self.assertEqual([row[1] for row in records('progress_bar', 'list', '--')], ['--color', '--icons'])
        self.assertEqual([row[1] for row in records('spinner', '--list', '--icons', '')], ['auto', 'always', 'never'])
        self.assertEqual([row[1] for row in records('spinner', '--progress', 'b')], ['bar', 'both'])
        self.assertEqual(records('spinner', '123', '20'), [['candidate', '20', 'nerd-font', 'value']])
        self.assertEqual(records('spinner', '123', '21'), [['candidate', '21', 'ellipsis', 'value']])
        self.assertEqual(records('spinner', '123', '22'), [['candidate', '22', 'counting-rods', 'value']])
        self.assertEqual(records('run_with_spinner', '-s', 'ell'), [['candidate', 'ellipsis', 'Style 21', 'value']])
        self.assertEqual([row[1] for row in records('run_with_progbar', '--', '--quiet-child', 'nerd')], ['nerd-font'])
        self.assertEqual([row[1] for row in records('run_with_spinner', 'true', '0', 'Label', '')], ['0', '1'])
        self.assertEqual(records('run_with_progbar', '--exec', 'progress-test-'),
                         [['candidate', sentinel.name, 'PATH executable', 'command']])
        self.assertEqual(records('run_with_spinner', '--exec=./prog'), [['file', '--exec=', '']])
        for name in ('progbar', 'progress_bar', 'run_with_progbar', 'run_with_progress_bar'):
            with self.subTest(name=name):
                line = (name, '-s', '1', '-m', 'Downloading', '350', '500')
                self.assertEqual([row[1] for row in records(*line, '--')], ['--exec'])
                self.assertEqual(records(*line, '--exec', 'progress-test-'),
                                 [['candidate', sentinel.name, 'PATH executable', 'command']])
        self.assertEqual([row[1] for row in records('progbar', '25', '')], ['--exec'])
        self.assertEqual(records('progress_bar', '--show-result', '25', '--exec=progress-test-'),
                         [['candidate', '--exec=' + sentinel.name, 'PATH executable', 'command']])
        self.assertEqual(records('run_with_progbar', '25', '500', '--exec', './prog'), [['file', '', '']])
        self.assertEqual(records('progbar', '--exec=./prog'), [['file', '--exec=', '']])
        self.assertEqual(records('run_with_progbar', '--', '25', 'nerd'),
                         [['candidate', 'nerd-font', 'Style 1', 'value']])
        for words in (('spinner', '--message', '--'), ('progbar', '--pid', ''),
                      ('progbar', '--pid', '123', '--ex'), ('progbar', '25', '--style', ''),
                      ('progbar', '25', '100', '--exec', sentinel.name, '--'),
                      ('run_with_progress_bar', '25', '--exec=' + sentinel.name, '--'),
                      ('run_with_spinner', '--exec', sentinel.name, '--')):
            self.assertEqual(records(*words), [])
        self.assertFalse((self.home/'child-was-run').exists())

    def test_bash_progress_helper_registration_and_tab(self):
        from bash_dots_pty import Terminal
        terminal = Terminal(shutil.which('bash'), self.debug_environment(), self.home)
        try:
            terminal.send(r'''source "$DOTS/lib/dots/completion/bash"; PS1='READY> '
for name in spinner run_with_spinner progbar progress_bar run_with_progbar run_with_progress_bar; do
  [[ $(complete -p "$name") == *' -F _dots_complete_bash '* ]] || exit 2
done
spinner() { printf 'VALUE(%s)\n' "$2"; }
run_with_progbar() { printf 'VALUE(%s)\n' "${!#}"; }
progress_bar() { printf 'VALUE(%s)\n' "${!#}"; }
printf 'INIT%s\n' IALIZED
''')
            terminal.wait(b'INITIALIZED\r\n')
            for start, expected in (('spinner 123 ner', 'nerd-font'),
                                    ('run_with_progbar --preset=ner', '--preset=nerd-font'),
                                    ('run_with_progbar --show-r', '--show-result'),
                                    ('progress_bar -s 1 -m Downloading 350 500 --ex', '--exec'),
                                    ('run_with_progbar 35 --exec=dots-debug-progb', '--exec=dots-debug-progbar')):
                terminal.send(start+'\t\r')
                terminal.wait(f'VALUE({expected})\r\n'.encode())
        finally:
            terminal.close()

    def test_all_routes_options_and_static_choices(self):
        # Match an initialized shell's pre-resolved command roots. Profiles in
        # this fixture have no extra bins; do not parse the same profile for
        # every one of the catalog's queries.
        self.env.update(DOTS_PROFILE_CHECKOUT=str(self.root), DOTS_PROFILE_BIN_PATHS='')
        rows = catalog([self.root/'bin'])
        for name in BUILTINS:
            rows[name] = read(self.root/'lib/dots/metadata'/f'{name}.meta')
        bundled = json.loads((self.root/'lib/dots/metadata/bundled-apps.json').read_text())
        self.assertFalse(set(bundled)-set(rows), 'Bundled routes need dispatcher metadata')
        # Replace action bodies with sentinels while retaining authoritative
        # headers. Completion may read metadata, never execute these actions.
        for source in (self.root/'bin').glob('dots-*'):
            lines = source.read_text().splitlines(keepends=True)
            header = []
            for line in lines:
                if line.strip() and not line.startswith('#'): break
                header.append(line)
            source.write_text(''.join(header)+'\necho EXECUTED_COMMAND >&2\nexit 97\n')
        prefixes = {()}
        for stem in rows:
            route = tuple(stem.split('-'))
            prefixes.update(route[:i] for i in range(1, len(route)+1))
        cases = {}
        for route in sorted(prefixes):
            children = {key[len(route)] for stem, row in rows.items()
                        if not row['hidden'] and len(key := tuple(stem.split('-'))) > len(route)
                        and key[:len(route)] == route}
            cases[(*route, '')] = ('children', children)
            cases[(*route, '--')] = ('options', set())
        for stem, row in rows.items():
            route = tuple(stem.split('-'))
            for long, short, kind, _ in row['option']:
                if kind.startswith('choice:'):
                    # init's installation options are gated by explicit setup;
                    # querying __complete never invokes that action.
                    context = (*route, '--setup') if stem == 'init' and long != '--bootstrap' else route
                    cases[(*context, long, '')] = ('values', set(kind[7:].split(',')))
            # Later positionals may require data-dependent earlier arguments;
            # the first finite argument is independently observable here.
            for position, kind, _ in row['argument']:
                if position == '1' and kind.startswith('choice:'):
                    children = cases[(*route, '')][1]
                    expected = {value: b'value' for value in kind[7:].split(',')}
                    expected.update({value: b'command' for value in children})
                    cases[(*route, '')] = ('mixed', expected)
        cases[('init','--setup','--')] = ('options', set())
        selected = tuple(shlex.split(os.environ.get('DOTS_TEST_COMPLETION_PREFIX','')))
        if selected:
            cases = {tail: expected for tail, expected in cases.items() if tail[:len(selected)] == selected}
            self.assertTrue(cases, 'No completion contexts match the requested prefix')
            print('\nFiltered completion prefix: '+shlex.join(selected),flush=True)
        total = 0
        for tail, (kind, expected) in cases.items():
            with self.subTest(command=('dots', *tail)):
                words = ['dots', *tail]
                base = [str(self.root/'bin/dots'), '__complete', 'zsh', str(len(words)-1)]
                results = []
                for extra in ([], ['--display-types']):
                    result = subprocess.run([*base, *extra, '--', *words], env=self.env,
                                            cwd=self.home, capture_output=True, timeout=15)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertNotIn(b'EXECUTED_COMMAND', result.stderr)
                    self.assertNotIn(b'\x1b', result.stdout)
                    results.append(result.stdout)
                records = [line.split(b'\t') for line in results[1].splitlines()]
                self.assertEqual(b''.join(b'\t'.join(row[:3])+b'\n' for row in records), results[0])
                candidates = {}
                for record in records:
                    if record[0] == b'candidate':
                        self.assertEqual(len(record), 4, record)
                        self.assertIn(record[3], (b'command', b'option', b'value'), record)
                        candidates[record[1].decode()] = record[3]
                    else:
                        self.assertIn(record[0], (b'file', b'directory'), record)
                        self.assertEqual(len(record), 3, record)
                if kind == 'options':
                    self.assertTrue(all(role == b'option' for role in candidates.values()), candidates)
                else:
                    for value in expected:
                        self.assertIn(value, candidates)
                        role = expected[value] if kind == 'mixed' else b'command' if kind == 'children' else b'value'
                        self.assertEqual(candidates[value], role)
                total += 1
                if total % 100 == 0:
                    print(f'\nChecked {total}/{len(cases)} contexts',flush=True)
        print(f'\nCatalog: {len(rows)} routes, {len(prefixes)} prefixes; checked {total} completion contexts'
              + (' (filtered).' if selected else ' (complete).'), flush=True)


if __name__ == '__main__':
    unittest.main()
