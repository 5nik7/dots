#!/usr/bin/env python3
"""Read-only akg integration in disposable Termux roots and real native shells."""
import json
import os
import shutil
import subprocess
import sys
import unittest

import test_completion_colors as colors
import test_shell_init as shell


class AkgCompletion(unittest.TestCase):
    dots = shell.InitTests.dots
    generated = shell.InitTests.generated
    shell = shell.InitTests.shell

    def setUp(self):
        shell.InitTests.setUp(self)
        shutil.copytree(shell.REPO/'plugins/pkgs/pkgs_lib', self.repo/'plugins/pkgs/pkgs_lib',
                        ignore=shutil.ignore_patterns('__pycache__'))
        prefix = self.home/'test prefix/com.termux/files/usr'
        self.env.update(PREFIX=str(prefix), TERMUX__PREFIX=str(prefix), TERMUX_VERSION='test',
                        DOTS_INIT_THEME='0', DOTS_INIT_COMPLETION='1', DOTS_TERMUX_AUTOSTART='0')
        self.status = prefix/'var/lib/dpkg/status'
        self.catalog = prefix/'var/lib/akg/lists/main_Packages'
        self.akgur = prefix/'var/lib/akg/akgur/index.json'
        for path in self.status, self.catalog, self.akgur:
            path.parent.mkdir(parents=True)
        self.status.write_text(
            'Package: foo\nVersion: 1\nStatus: install ok installed\nDescription: Original\n\n'
            'Package: other\nVersion: 2\nStatus: install ok installed\nAkg-Source: akgur\n\n'
            'Package: removed\nVersion: 3\nStatus: deinstall ok config-files\n')
        self.catalog.write_text(
            'Package: foo\nVersion: 1\n\nPackage: foo\nVersion: 1:2\nDescription: NeedleWord only\n'
            'Architecture: all\n\nPackage: foobar\nVersion: 3\nDescription: a\tb\x1b[31m\n')
        build = dict(url='https://github.com/a/b/releases/download/v1/foo.akg', sha256='1'*64, size=100)
        package = dict(version='2', description='Community tool', arch={'all': build})
        self.akgur.write_text(json.dumps(dict(version=1, packages={'foo': package, 'other': package})))
        for name in ('akg', 'apt', 'pkg', 'dpkg', 'apt-cache', 'dpkg-query', 'curl'):
            exe = self.repo/'bin'/name
            exe.write_text('#!/bin/sh\necho "$0" >> "$HOME/called"\nexit 91\n')
            exe.chmod(0o700)
        self.addCleanup(lambda: self.assertFalse((self.home/'called').exists()))

    def rows(self, *words, typed=False, groups=False, env=None):
        flags = ['--display-types'] if typed else []
        if groups:
            flags.append('--akg-groups')
        result = self.dots('__complete', 'zsh', str(len(words)), *flags, '--', 'akg', *words, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        self.assertNotIn('\x1b', result.stdout)
        return [row.split('\t') for row in result.stdout.splitlines()]

    def names(self, *words):
        return [row[1] for row in self.rows(*words) if row[0] == 'candidate']

    def test_commands_aliases_and_option_values(self):
        root = self.rows('', typed=True)
        self.assertTrue({'upd', 'full-upgrade', 'un', 'del', 'repair', 'inf', 'list-i', 'addrepo',
                         'repo-choise', 'choose-repo'} <= {row[1] for row in root if row[3] == 'command'})
        self.assertTrue(all(len(row) == 4 for row in root))
        self.assertEqual(self.names('i', '--component='), ['--component=main'])
        self.assertEqual(self.names('--suite', 'st'), ['stable'])
        self.assertIn('4', self.names('i', '-j', ''))
        self.assertEqual(self.names('-j', '2', 'i', '--j'), [])
        self.assertIn('--file', self.names('-f', 'foo.deb', 'i', '--f'))
        self.assertIn('--repo', self.names('-r', 'example.org', 'i', '--r'))
        self.assertEqual(self.names('up', 'fo'), [])
        self.assertEqual(self.names('rm', '--dry'), ['--dry-run'])
        self.assertEqual(self.names('rm', '--download'), [])
        self.assertEqual(self.names('-r', 'example.org', 'repo-'), [])
        self.assertEqual(self.names('pack', '--ou'), ['--output'])
        self.assertEqual(self.rows('pack', '--output='), [['file', '--output=', '']])
        self.assertEqual(self.rows('pack', 'dir'), [['directory', '', '']])
        self.assertEqual(self.rows('addrepo', 'source'), [['file', '', '']])
        self.assertEqual(self.rows('--help', ''), [])
        self.assertFalse(self.rows('i', 'fo', env=dict(self.env, PREFIX='', TERMUX__PREFIX='', TERMUX_VERSION='')))

    def test_local_sources_and_protocol(self):
        before = {p: p.stat().st_mtime_ns for p in self.home.rglob('*')}
        self.assertEqual(self.names('-j', '4', 'i', 'foo='), ['foo=1:2', 'foo=1'])
        self.assertEqual(self.names('info', 'akgur/fo'), ['akgur/foo'])
        self.assertEqual(self.names('rei', 'foo'), ['foo'])
        self.assertEqual(self.names('se', 'other'), ['other'])
        self.assertIn(['candidate', 'foo', '[i] NeedleWord only'], self.rows('se', 'foo'))
        self.assertEqual(self.names('i', 'foo=1', 'foo'), ['foobar'])
        self.assertEqual(self.names('f', 'oth'), ['other'])
        self.assertEqual(self.names('rm', 'oth'), ['other'])
        self.assertEqual(self.names('purge', 'removed'), [])
        self.assertEqual(self.names('-r', 'example.org', 'show', 'fo'), [])
        raw = self.rows('i', 'fo')
        self.assertIn(['candidate', 'foo', '[i] NeedleWord only'], raw)
        # During completion ZLE hides the exported Termux PREFIX.
        self.assertEqual(raw, self.rows('i', 'fo', env={k:v for k,v in self.env.items() if k != 'PREFIX'}))
        typed = self.rows('i', 'fo', typed=True)
        self.assertEqual(typed, [row+['value'] for row in raw])
        self.assertEqual(self.rows('i', 'fo', typed=True, groups=True), [row+['termux'] for row in typed])
        self.assertEqual({p: p.stat().st_mtime_ns for p in self.home.rglob('*')}, before)
        self.catalog.write_text('invalid')
        self.assertFalse(self.names('i', 'fo'))
        self.assertEqual(self.names('rm', 'fo'), ['foo'])
        self.status.unlink()
        self.assertEqual(self.names('un', 'fo'), [])
        self.assertEqual(self.names('upd'), ['update', 'upd'])

    def test_archives_native_bridge_and_literal_insertion(self):
        file = 'file ü $(touch called).deb'
        for name in file, 'file.akg', 'file.txt':
            (self.home/name).touch()
        (self.home/'files').mkdir()
        self.assertEqual(set(self.names('add', './fi')), {'./' + file, './file.akg', './files/'})
        self.assertEqual(self.names('--file=file ü'), ['--file=' + file])
        for native in ('nu', 'xonsh', 'powershell'):
            result = subprocess.run([sys.executable, '-B', self.repo/'lib/dots/native_completion.py',
                                     '--complete-editor', native, 'akg', '-f', 'file ü'],
                                    env=self.env, cwd=self.home, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), [dict(value=file, description='File', quote=True)])

    def check_shell(self, name, suffix, setup=''):
        hook = self.generated(name)
        result = self.shell(name, setup + '\n' + hook + '\n' + hook + '\n' + suffix, interactive=name != 'powershell')
        self.assertIn('foobar', result.stdout, result.stderr)

    def test_bash(self):
        self.check_shell('bash', r'''
complete -p akg | grep -q _dots_complete_bash || exit 2
COMP_LINE='akg i fo'; COMP_POINT=${#COMP_LINE}; _dots_complete_bash akg fo
printf '%s\n' "${COMPREPLY[@]}"
COMP_LINE='akg i foo=1:'; COMP_POINT=${#COMP_LINE}; _dots_complete_bash akg ''
[[ ${COMPREPLY[0]} == 2 ]] || exit 3
''')

    def test_fish(self):
        self.check_shell('fish', "complete -C 'akg i fo'")

    def test_zsh(self):
        self.check_shell('zsh', r'''
_dots_shell_prompt
[[ $_comps[akg] == _dots ]] || exit 2
compadd() { print -rl -- "${matches[@]}"; }
words=(akg i fo); CURRENT=3; _dots
''', 'autoload -Uz compinit; compinit -i -D')

    def test_nu(self):
        self.check_shell('nu', 'do $env.config.completions.external.completer [akg i fo] | to json')

    def test_xonsh(self):
        self.check_shell('xonsh', '''
from types import SimpleNamespace
context = SimpleNamespace(arg_index=2, command='akg', args=[SimpleNamespace(value='akg'),
    SimpleNamespace(value='i')], prefix='fo', raw_prefix='fo')
print(__xonsh__.completers['dots'](SimpleNamespace(command=context)))
''')

    def test_powershell(self):
        self.check_shell('powershell', "[System.Management.Automation.CommandCompletion]::CompleteInput('akg i fo',8,$null).CompletionMatches.CompletionText")

    terminal = colors.CompletionColors.terminal
    command = colors.CompletionColors.command
    drain = colors.CompletionColors.drain
    finish = colors.CompletionColors.finish
    await_buffer = colors.CompletionColors.await_buffer
    filtered_menu = colors.CompletionColors.filtered_menu

    @unittest.skipUnless(shutil.which('zsh') and shutil.which('fzf') and
                         (colors.FZF_TAB/'fzf-tab.plugin.zsh').exists(), 'Zsh/fzf-tab unavailable')
    def test_zle_grouping_search_preview_and_insertion(self):
        self.env.update(DOTS_PLATFORM='termux', DOTS_COLOR='always', TERM='xterm-256color',
                        TMPPREFIX=str(self.home/'zsh'), FZF_DEFAULT_OPTS_FILE=os.devnull,
                        FZF_DEFAULT_OPTS='--bind=ctrl-x:toggle-preview --preview-window=down,45%,hidden,wrap')
        for width in (40, 80, 120):
            with self.subTest(width=width):
                terminal = self.terminal(width, adapter=False)
                try:
                    self.command(terminal, 'source "$DOTS/shells/zsh/completions.zsh"')
                    terminal.send('akg i \t')
                    terminal.wait(b'\x1b[?1000h')
                    self.drain(terminal)
                    data = (self.home/'menu-data').read_bytes()
                    for term in (b'NeedleWord', b'akgur packages', b'Termux packages', b'[i]'):
                        self.assertIn(term, data)
                    self.assertNotIn(b'foo', self.filtered_menu('NeedleWord').stdout)
                    self.assertIn(b'foo', self.filtered_menu('foo').stdout)
                    reload = (self.home/'group-command').read_text().strip()
                    self.assertIn('switch-group.zsh', reload)
                    for offset, heading in ((1, b'akgur packages'), (-1, b'Termux packages')):
                        switched = subprocess.run(['zsh', '-dfc', reload+' '+str(offset)], env=self.env,
                                                  cwd=self.home, capture_output=True, timeout=10)
                        self.assertEqual(switched.returncode, 0, switched.stderr)
                        self.assertIn(b'\x1b[0;1;36m'+heading, switched.stdout)
                    terminal.send('\x15foobar')
                    self.drain(terminal, .5)
                    terminal.send('\x18')
                    terminal.wait(b'Installed', timeout=10)
                    self.finish(terminal, 'foobar', 'akg i foobar ')
                    terminal.send('\x03')
                    self.drain(terminal)
                    terminal.send('akg i \t')
                    terminal.wait(b'\x1b[?1000h')
                    self.drain(terminal)
                    terminal.send('>')
                    self.drain(terminal, .5)
                    self.finish(terminal, 'akgur/other', 'akg i akgur/other ')
                finally:
                    terminal.close()


if __name__ == '__main__':
    unittest.main()
