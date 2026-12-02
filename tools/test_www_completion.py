"""WWW completion through native and POSIX adapters in a temporary checkout."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_profile_config as fixtures


class WwwCompletion(unittest.TestCase):
    def setUp(self):
        fixtures.ProfileConfig.setUp(self)
        for route in ('dots-www', 'dots-www-bookmarks', 'dots-www-bookmarks-edit'):
            shutil.copy2(fixtures.ROOT/'bin'/route, self.root/'bin'/route)
        self.url = 'https://unique.example/guide?a=one&b=two'
        self.name = "Docs 雪's"
        self.catalog = self.root/'bookmarks.json'
        self.catalog.write_text(json.dumps({'schema': 1, 'bookmarks': [
            {'name': self.name, 'url': self.url}]}))
        self.profile_url = 'https://second.example/'
        self.path.with_name('bookmarks.json').write_text(json.dumps({'schema': 1, 'bookmarks': [
            {'name': 'Second', 'url': self.profile_url}]}))
        self.env.update(TERM='xterm-256color', DOTS_COLOR='always', DOTS_ICONS='always',
                        PATH=str(self.root/'bin') + os.pathsep + self.env['PATH'])

    def output(self, arguments):
        result = subprocess.run(arguments, cwd=self.home, env=self.env, capture_output=True,
                                text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        self.assertNotIn('\x1b', result.stdout)
        return result.stdout

    def test_grammar_and_scoped_values(self):
        from www_completion import records
        cases = [
            (['--open=h'], {'--open='+self.url, '--open='+self.profile_url}),
            (['--search', ''], set()),
            (['bookmarks', '--profile', '--open', ''], {self.profile_url, 'Second'}),
            (['bookmarks', '--global', '--remove=Docs'], {'--remove='+self.name}),
            (['bookmarks', '--save', ''], set()),
            (['bookmarks', '--save', self.url, '--n'], {'--name'}),
            (['bookmarks', '--pick', '--'], {'--inline', '--popup', '--help', '--global', '--profile'}),
            (['bookmarks', 'ed'], {'edit'}),
            (['bookmarks', '--profile', 'ed'], {'edit'}),
            (['bookmarks', '--inline', '--profile', 'edit', 'Se'], {'Second'}),
            (['bookmarks', 'edit', '--profile', 'Se'], {'Second'}),
            (['bookmarks', '--profile', '--edit', 'https'], {self.profile_url}),
            (['bookmarks', '--edit', '--profile', 'https'], {self.profile_url}),
            (['bookmarks', '--global', '-e=Do'], {'-e='+self.name}),
            (['bookmarks', 'edit', self.name, '--name=', '--'],
             {'--global', '--profile', '--url', '--icon', '--help'}),
            (['bookmarks', 'edit', '--inline', '--icon=', 'Se'], set()),
            (['bookmarks', '--save', self.url, '--i'], {'--icon'}),
            (['bookmarks', '--save', self.url, '--url'], set()),
            (['bookmarks', '--edit', '--i'], {'--icon', '--inline'}),
            (['bookmarks', '--open', 'ed'], set()),
            (['bookmarks', '--name', 'ed'], set()),
        ]
        with patch.dict(os.environ, self.env, clear=True):
            for words, expected in cases:
                with self.subTest(words=words):
                    self.assertEqual({row[1] for row in records(self.root, words)}, expected)
        self.assertFalse(Path(self.env['XDG_STATE_HOME']).exists())

    def test_edit_and_glyph_values_in_all_shells_are_read_only(self):
        self.catalog.write_text(json.dumps({'schema': 1, 'bookmarks': [
            {'name': self.name, 'url': self.url, 'icon': '★'}]}))
        cache = Path(self.env['XDG_CACHE_HOME'])/'dots/fonts/catalog.json'
        cache.parent.mkdir(parents=True)
        cache.write_text(json.dumps({'schema': 1, 'families': {}, 'glyph_version': 'fixture',
            'glyphs': {'fixture': [{'glyph': '\ue001', 'name': 'fixture-gear',
                                    'codepoint': 'U+E001', 'collection': 'test'}]}}))
        inputs = (self.catalog, self.path.with_name('bookmarks.json'), cache)
        before = [path.read_bytes() for path in inputs]
        shells = ['powershell', 'nu', 'xonsh']
        if os.name != 'nt':
            shells += ['bash', 'fish', 'zsh']
        cases = (
            (['www', 'bookmarks', '--global', 'edit', 'Docs'], self.name),
            (['dots', 'www', 'bookmarks', '--profile', '--edit=Sec'], '--edit=Second'),
            (['www', 'bookmarks', '--global', '-e', 'https'], self.url),
            (['dots', 'www', 'bookmarks', 'edit', self.name, '--icon=fixture-gear'], '--icon=\ue001'),
            (['www', 'bookmarks', '--add', self.url, '--icon', 'fixture-gear'], '\ue001'),
        )
        for shell in shells:
            for words, expected in cases:
                with self.subTest(shell=shell, words=words):
                    if shell in ('powershell', 'nu', 'xonsh'):
                        cmd = [sys.executable, '-B', str(self.root/'lib/dots/native_completion.py'),
                               '--complete', shell, *words]
                        values = [row['value'] for row in json.loads(self.output(cmd))]
                    else:
                        cmd = [str(self.root/'bin/dots'), '__complete', shell, str(len(words)-1), '--', *words]
                        rows = [line.split('\t') for line in self.output(cmd).splitlines()]
                        self.assertTrue(all(len(row) == 3 for row in rows))
                        values = [row[1] for row in rows]
                    self.assertEqual(values, [expected])
        self.assertEqual([path.read_bytes() for path in inputs], before)
        self.assertFalse(Path(self.env['XDG_STATE_HOME']).exists())

    @unittest.skipIf(os.name == 'nt', 'Zsh completion dispatcher')
    def test_only_private_fzf_projection_adds_bookmark_glyphs(self):
        url = 'https://github.com/example/project'
        self.catalog.write_text(json.dumps({'schema': 1, 'bookmarks': [{'name': 'Project', 'url': url}]}))
        for cmd in (['www'], ['dots', 'www']):
            for tail in ([''], ['bookmarks', '--open', ''], ['bookmarks', '--remove=']):
                with self.subTest(cmd=cmd, tail=tail):
                    words = [*cmd, *tail]
                    base = [str(self.root/'bin/dots'), '__complete', 'zsh', str(len(words)-1)]
                    raw = self.output([*base, '--', *words]).splitlines()
                    typed = self.output([*base, '--display-types', '--', *words]).splitlines()
                    icons = self.output([*base, '--display-types', '--bookmark-icons', '--', *words]).splitlines()
                    self.assertEqual(['\t'.join(line.split('\t')[:3]) for line in icons], raw)
                    self.assertEqual(['\t'.join(line.split('\t')[:4]) for line in icons], typed)
                    decorated = {parts[1]: parts[4] for line in icons if len(parts := line.split('\t')) == 5}
                    lead = '--remove=' if tail[-1] == '--remove=' else ''
                    self.assertEqual(decorated[lead+url], '󰊤')
                    self.assertEqual(decorated[lead+self.profile_url], '󰖟')
                    if tail[0] == 'bookmarks':
                        self.assertEqual(decorated[lead+'Project'], '󰊤')
                    self.assertNotIn('bookmarks', decorated)
                    self.assertNotIn('--open', decorated)
        self.path.with_name('icons.toml').write_text('[www]\ngithub = "SITE"\nbookmark = ""\n')
        base = [str(self.root/'bin/dots'), '__complete', 'zsh', '2', '--display-types']
        tail = ['--', 'www', '--open', '']
        raw = self.output([*base, *tail])
        visual = self.output([*base, '--bookmark-icons', *tail])
        self.assertEqual(visual.replace('\tvalue\tSITE\n', '\tvalue\n'), raw)
        self.assertIn('Project (global)\tvalue\tSITE\n', visual)
        self.assertNotIn('󰖟', visual)

    @unittest.skipIf(os.name == 'nt', 'Zsh completion dispatcher')
    def test_edit_target_icons_follow_the_selected_scope(self):
        for path, url, glyph in ((self.catalog, self.url, '★'),
                (self.path.with_name('bookmarks.json'), self.profile_url, '⚙')):
            path.write_text(json.dumps({'schema': 1, 'bookmarks': [{'name': 'Shared', 'url': url, 'icon': glyph}]}))
        for scope, expected in (([], '󰖟'), (['--global'], '★'), (['--profile'], '⚙')):
            words = ['dots', 'www', 'bookmarks', 'edit', *scope, 'Sha']
            base = [str(self.root/'bin/dots'), '__complete', 'zsh', str(len(words)-1), '--display-types']
            typed = self.output([*base, '--', *words])
            displayed = self.output([*base, '--bookmark-icons', '--', *words])
            self.assertEqual(displayed, typed.rstrip('\n') + '\t' + expected + '\n')
            self.assertTrue(typed.startswith('candidate\tShared\t'))
        self.path.with_name('bookmarks.json').write_text(json.dumps({'schema': 1, 'bookmarks': [
            {'name': 'Shared', 'url': self.profile_url, 'icon': '★'}]}))
        words = ['www', 'bookmarks', '--edit=Sha']
        output = self.output([str(self.root/'bin/dots'), '__complete', 'zsh', '2', '--display-types',
                              '--bookmark-icons', '--', *words])
        self.assertTrue(output.endswith('\tvalue\t★\n'))

    def test_six_shells_and_typed_records(self):
        for name in (['www'], ['dots', 'www']):
            line = [*name, '']
            shells = ('powershell', 'nu', 'xonsh') if os.name == 'nt' else ('bash', 'zsh', 'fish', 'powershell', 'nu', 'xonsh')
            for shell in shells:
                with self.subTest(name=name, shell=shell):
                    if shell in ('bash', 'zsh', 'fish'):
                        args = [str(self.root/'bin/dots'), '__complete', shell, str(len(line)-1)]
                        rows = self.output([*args, '--', *line]).splitlines()
                        values = {row.split('\t')[1] for row in rows}
                        if shell == 'zsh':
                            typed = self.output([*args, '--display-types', '--', *line]).splitlines()
                            self.assertEqual([row.rsplit('\t', 1)[0] for row in typed], rows)
                            self.assertIn('candidate\tbookmarks\tManage saved bookmarks\tcommand', typed)
                            self.assertIn(f"candidate\t{self.url}\t{self.name} (global)\tvalue", typed)
                    else:
                        bridge = self.root/'lib/dots/native_completion.py'
                        rows = json.loads(self.output([sys.executable, '-B', str(bridge), '--complete', shell, *line]))
                        values = {row['value'] for row in rows}
                    self.assertTrue({'bookmarks', '--help', '-o', '-s', ':', self.url, self.profile_url} <= values)
        self.assertFalse(Path(self.env['XDG_STATE_HOME']).exists())

    def test_option_shaped_names_and_attached_lookup(self):
        self.catalog.write_text(json.dumps({'schema': 1, 'bookmarks': [
            {'name': '-draft', 'url': self.url}, {'name': '--help', 'url': 'https://help.example/'},
            {'name': '-draft=value', 'url': 'https://other.example/'},
            {'name': 'edit', 'url': 'https://edit.example/'}]}))
        bridge = [sys.executable, '-B', str(self.root/'lib/dots/native_completion.py'), '--complete', 'powershell']
        for option in ('--open', '--remove'):
            named_edit = json.loads(self.output([*bridge, 'www', 'bookmarks', '--global', option, 'ed']))
            self.assertEqual([row['value'] for row in named_edit], ['edit'])
            detached = json.loads(self.output([*bridge, 'www', 'bookmarks', '--global', option, '-']))
            self.assertEqual({row['value'] for row in detached}, {'-draft', '-draft=value'})
            attached = json.loads(self.output([*bridge, 'www', 'bookmarks', '--global', option+'=--']))
            self.assertEqual([row['value'] for row in attached], [option+'=--help'])
        for action in ('edit', '--edit', '-e'):
            literal = json.loads(self.output([*bridge, 'www', 'bookmarks', action, '--', '--he']))
            self.assertEqual([row['value'] for row in literal], ['--help'])
            equal_name = json.loads(self.output([*bridge, 'www', 'bookmarks', action, '-draft=']))
            self.assertEqual([row['value'] for row in equal_name], ['-draft=value'])
            after_scope = json.loads(self.output([*bridge, 'www', 'bookmarks', action, '--global', '-dra']))
            self.assertEqual({row['value'] for row in after_scope}, {'-draft', '-draft=value'})

    @unittest.skipUnless(os.name == 'nt', 'native Windows PowerShell 5.1/7 editor acceptance')
    def test_powershell_edits_literal_names_and_urls(self):
        from test_native_completion import POWERSHELL_ENGINES
        shutil.copy2(fixtures.ROOT/'bin/dots.ps1', self.root/'bin/dots.ps1')
        (self.root/'bin/www.ps1').write_text("throw 'utility executed during Tab'\n")
        code = r'''
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
. (Join-Path $env:DOTS 'lib/dots/completion/powershell')
$rows = foreach ($line in @('www --open https://uni', 'dots.ps1 www bookmarks --open Docs')) {
    $matches = @((TabExpansion2 $line $line.Length).CompletionMatches)
    if ($matches.Count -ne 1) { throw "Expected one match for $line" }
    # Parse the inserted argument literally, without executing the command.
    $ast = [System.Management.Automation.Language.Parser]::ParseInput(('www ' + $matches[0].CompletionText), [ref]$null, [ref]$null)
    $ast.EndBlock.Statements[0].PipelineElements[0].CommandElements[1].SafeGetValue()
}
ConvertTo-Json -Compress -InputObject @($rows)
'''
        for engine in POWERSHELL_ENGINES:
            with self.subTest(engine=engine):
                self.assertTrue(engine and Path(engine).is_file(), 'required PowerShell engine unavailable')
                encoded = base64.b64encode(code.encode('utf-16-le')).decode()
                result = subprocess.run([engine, '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                    env=dict(self.env, USERPROFILE=str(self.home), APPDATA=str(self.home/'Roaming'),
                             LOCALAPPDATA=str(self.home/'Local'), TEMP=str(self.home), TMP=str(self.home),
                             POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off'),
                    cwd=self.home, capture_output=True, text=True, encoding='utf-8', timeout=40)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), [self.url, self.name])

    @unittest.skipIf(os.name == 'nt', 'requires native Bash/Fish PTYs')
    def test_shell_editor_inserts_one_literal_url(self):
        from bash_dots_pty import Terminal
        launcher = self.root/'bin/www'
        launcher.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "$HOME/args"\nprintf "ARG_CAPTURED\\n"\n')
        launcher.chmod(0o755)
        for shell in ('bash', 'fish'):
            binary = shutil.which(shell)
            if not binary:
                continue
            terminal = Terminal(binary, self.env, self.home)
            try:
                terminal.send('source "$DOTS/lib/dots/completion/'+shell+'"; printf "INIT%s\\n" DONE\r')
                terminal.wait(b'INITDONE\r\n')
                for partial in ('https://uni', 'https://unique.example/guide?a=', '--open=https://uni'):
                    with self.subTest(shell=shell, partial=partial):
                        lead = 'www ' if partial.startswith('--') else 'www --open '
                        terminal.send(lead + partial + '\t')
                        terminal.wait(b'two')
                        terminal.send('\r')
                        terminal.wait(b'ARG_CAPTURED\r\n')
                        args = (self.home/'args').read_text().splitlines()
                        self.assertEqual(args, ['--open='+self.url] if partial.startswith('--') else ['--open', self.url])
            finally:
                terminal.close()

    @unittest.skipIf(os.name == 'nt', 'requires native Nu/Xonsh PTYs')
    def test_data_shell_editors_insert_literal_query_and_name(self):
        from bench_shell_readiness import interactive_fixture, wait_for_output
        from zsh_interactive import Session
        for shell in ('nu', 'xonsh'):
            if not shutil.which(shell):
                continue
            with self.subTest(shell=shell), interactive_fixture(fixtures.ROOT, shell, installed=False) as prepared:
                env, home, argv, _ = prepared
                repo = Path(env['DOTS'])
                shutil.copy2(self.catalog, repo/'bookmarks.json')
                launcher = repo/'bin/www'
                launcher.write_text(f'#!{sys.executable}\nimport json, os, sys\nfrom pathlib import Path\n'
                                    '(Path(os.environ["HOME"])/"args").write_text(json.dumps(sys.argv[1:]))\n'
                                    'print("WEB_CAPTURED")\n')
                launcher.chmod(0o755)
                session = Session(env, home, argv=argv)
                try:
                    prompt = b'\x1b[?2004h' if shell == 'xonsh' else b'\x1b]133;B'
                    if shell == 'xonsh':
                        wait_for_output(session, prompt, timeout=15)
                        session.send('\x15')
                    ready = "print ('INIT' + 'DONE')" if shell == 'nu' else "print('INIT'+'DONE')"
                    session.send(ready + '\r')
                    output = wait_for_output(session, b'INITDONE', timeout=15)
                    if prompt not in output.split(b'INITDONE', 1)[1]:
                        wait_for_output(session, prompt, timeout=15)
                    for typed, marker, expected in [
                            ('www --open https://uni', b'b=two', ['--open', self.url]),
                            ('www bookmarks --open Docs', '雪'.encode(), ['bookmarks', '--open', self.name])]:
                        session.send(typed+'\t')
                        wait_for_output(session, marker, timeout=12)
                        session.send('\r')
                        output = wait_for_output(session, b'WEB_CAPTURED', timeout=12)
                        self.assertEqual(json.loads((home/'args').read_text()), expected)
                        if prompt not in output.split(b'WEB_CAPTURED', 1)[1]:
                            wait_for_output(session, prompt, timeout=12)
                finally:
                    session.send('exit\r')
                    try:
                        session.process.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        pass
                    session.close()


if __name__ == '__main__':
    unittest.main()
