#!/usr/bin/env python3
"""Real native Tab insertion, with disposable shells and cached glyph data."""
import json
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
import test_config_alignment as fixtures

FZF_TAB=Path(os.environ.get('DOTS_TEST_FZF_TAB') or Path.home()/'.local/share/zinit/plugins/Aloxaf---fzf-tab')


class Completion(unittest.TestCase):
    setUp=fixtures.Alignment.setUp

    def test_list_app_names_are_scoped_and_broad_completion_skips_native_stores(self):
        from config_completion import list_candidates
        profile = json.loads(self.path.read_text())
        profile['files'] = {'dots': [dict(self.resource, app='fixture-app')]}
        self.path.write_text(json.dumps(profile))
        def rows(kind='config-list-filter', positionals=(), **options):
            return dict(list_candidates(self.root, kind, '', positionals, **options))
        with patch('config_pkgs.Native', side_effect=AssertionError('opened package settings')), \
             patch('config_wttr.Native', side_effect=AssertionError('opened weather settings')), \
             patch('environment.inspect', side_effect=AssertionError('executed environment inspection')):
            first = rows()
            self.assertEqual(first['files'], 'Configuration category')
            self.assertEqual(first['fixture-app'], 'Application')
            self.assertNotIn('fixture-app', rows(defaults=True))
            self.assertEqual(rows('config-list-app')['files'], 'Application')
            self.assertEqual(rows('config-list-app')['all'], 'Application')
            self.assertNotIn('tmux', rows(positionals=('colors',)))
            self.assertEqual(set(rows(app='fixture-app')), {'all', 'apps', 'files'})

    def test_list_completion_app_flags_and_categories_across_frontends(self):
        def records(shell, *tail):
            words = ['config', 'list', *tail]
            if shell == 'native':
                cmd = [sys.executable, '-B', str(self.root/'lib/dots/cli.py'), '__complete', *words]
            else:
                typed = ['--display-types'] if shell == 'zsh' else []
                cmd = [str(self.root/'bin/dots'), '__complete', shell, str(len(words)), *typed, '--', 'dots', *words]
            out = subprocess.run(cmd, env=self.env, text=True, capture_output=True, check=True, timeout=30)
            rows = [line.split('\t') for line in out.stdout.splitlines()]
            self.assertEqual(out.stderr, '')
            if shell == 'zsh':
                self.assertTrue(all(row[3] == 'value' for row in rows))
            return {row[1]: row[2] for row in rows}
        for shell in ('bash', 'zsh', 'fish', 'nu', 'xonsh', 'native'):
            with self.subTest(shell=shell):
                self.assertEqual(records(shell, '--app=fil'), {'--app=files': 'Application'})
                self.assertEqual(set(records(shell, 'nvim', 'colors', '--highlights', '')), {'simple', 'all'})
        for shell in ('bash', 'native'):
            with self.subTest(shell=shell):
                self.assertEqual(records(shell, '--profile', self.platform, 'tmu'), {'tmux': 'Application'})
                self.assertEqual(records(shell, 'icons', '--app', 'tm'), {'tmux': 'Application'})
                expected = {'colors': 'Configuration category', 'color': 'Configuration category'}
                self.assertEqual(records(shell, 'tmux', 'icons', 'co'), expected)
                self.assertEqual(records(shell, 'icon', '--app', 'tmux', 'co'), expected)

    def test_agent_footer_spinner_and_theme_block_choices_across_frontends(self):
        from native_completion import complete
        for shell in ('bash', 'zsh', 'fish', 'nu', 'xonsh', 'powershell'):
            for key, prefix, expected in (('cli.spinner','counting-', 'counting-rods'),
                                          ('theme.icons.swatch','▕█','▕█▏'),
                                          ('theme.icons.swatch','▐██','▐██▌'),
                                          ('theme.icons.swatch','solid-', 'solid-2'),
                                          ('theme.icons.swatch','inset-', 'inset-solid'),
                                          ('tmux.agents.context_label', 'counting-', 'counting-rods'),
                                          ('icons.tmux.agents.compactions','',''),
                                          ('icons.tmux.agents.subagents','','')):
                words = ['dots','config','set', key, prefix]
                with self.subTest(shell=shell, key=key):
                    if shell in ('nu','xonsh','powershell'):
                        values = [r['value'] for r in complete(self.root, shell, words)]
                    else:
                        result = subprocess.run([str(self.root/'bin/dots'), '__complete', shell,
                                                 str(len(words)-1), '--', *words],
                                                env=self.env, text=True, capture_output=True, check=True, timeout=30)
                        values = [line.split('\t')[1] for line in result.stdout.splitlines()]
                    self.assertEqual(values, [expected])

    def test_list_app_selector_native_tab(self):
        for shell in ('bash', 'zsh', 'fish'):
            if shutil.which(shell):
                with self.subTest(shell=shell):
                    self.assertEqual(self.capture(shell, 'dots config list --app=fil\t'),
                                     'dots config list --app=files ')

    def test_list_view_native_tab(self):
        for shell in ('bash', 'zsh', 'fish'):
            if shutil.which(shell):
                with self.subTest(shell=shell):
                    self.assertEqual(self.capture(shell, 'dots config list tmux --view cla\t'),
                                     'dots config list tmux --view classic ')

    def test_typed_key_candidates_match_full_inventory(self):
        from config_completion import key_candidates

        profile = json.loads(self.path.read_text())
        profile['environment'] = {'FZF_OPTION': 'fixture'}
        self.path.write_text(json.dumps(profile))
        queries = ('fzf.colors.', 'colors.fzf.',
                   'fzf.settings.preview_w', 'icons.git.', 'colors.git.', 'colors.ui.',
                   'settings.files.', 'fzf.env.', 'wttr.colors.icon_colors[',
                   'colors.menu.', 'icon.f', 'preview_win')
        # Disable recognition of complete app/type prefixes for the reference.
        # Both inventories must produce the same insertion text, labels and order.
        with patch('config_namespace.field_path', return_value=None):
            full = {query: key_candidates(self.root, query) for query in queries}
        for query, expected in full.items():
            with self.subTest(query=query):
                self.assertTrue(expected)
                self.assertEqual(key_candidates(self.root, query), expected)
        self.assertEqual(set(dict(full['settings.files.'])),
                         {'settings.files.backup', 'settings.files.list_view', 'settings.files.group_by_status'})

    def test_typed_key_candidates_skip_unrelated_native_stores_and_keep_substring_fallback(self):
        from config_completion import key_candidates

        with patch('config_pkgs.Native', side_effect=AssertionError('opened unrelated pkgs configuration')):
            with patch('config_wttr.Native', side_effect=AssertionError('opened unrelated wttr configuration')):
                for query in ('fzf.colors.', 'colors.fzf.'):
                    with self.subTest(query=query):
                        rows = dict(key_candidates(self.root, query))
                        self.assertIn(query + 'ui.', rows)
                        self.assertIn(query + 'border', rows)
            self.assertIn('wttr.settings.units', dict(key_candidates(self.root, 'wttr.settings.unit')))

        embedded = 'apps.nvim.highlights["fzf.colors.custom"]'
        with patch('profile_config.keys', return_value=[embedded]):
            self.assertEqual([key for key, _ in key_candidates(self.root, 'fzf.colors.custom')], ['nvim.colors["fzf.colors.custom"]'])

    def test_markdown_viewer_choice_native_tab(self):
        for shell in ('bash','zsh','fish'):
            if not shutil.which(shell):continue
            with self.subTest(shell=shell):
                self.assertEqual(self.capture(shell,'dots config set cli.markdown_viewer lea\t'),
                                 'dots config set cli.markdown_viewer leaf ')

    def capture(self,shell,text):
        import pty
        path=self.home/('buffer-'+shell)
        if path.exists():path.unlink()
        env=dict(self.env,CAPTURE=str(path),TERM='xterm-256color',PS1='START> ',fish_history='')
        commands={
            'bash':r'''source "$DOTS/lib/dots/completion/bash"; cap() { printf '%s' "$READLINE_LINE" > "$CAPTURE"; }; bind -x '"\C-g":cap'; PS1='READY> ' ''',
            'zsh':r'''autoload -Uz compinit; compinit -D; source "$DOTS/lib/dots/completion/zsh"; cap() { print -rn -- "$BUFFER" > "$CAPTURE"; }; zle -N cap; bindkey '^G' cap; PROMPT='READY> ' ''',
            'fish':r'''source "$DOTS/lib/dots/completion/fish"; function cap; commandline --current-buffer > "$CAPTURE"; end; bind \cg cap; function fish_prompt; printf 'READY> '; end''',
        }
        argv={'bash':['bash','--noprofile','--norc','-i'],'zsh':['zsh','-f'],'fish':['fish','--no-config','-i']}[shell]
        pid,fd=pty.fork()
        if pid==0:os.execve(shutil.which(shell),argv,env)
        def drain_until(predicate,seconds=15):
            output=b'';deadline=time.monotonic()+seconds
            while time.monotonic()<deadline:
                if select.select([fd],[],[],.1)[0]:
                    try:output+=os.read(fd,65536)
                    except OSError:break
                if predicate(output):return output
            self.fail('shell did not finish: '+repr(output[-1000:]))
        try:
            # Use a command to establish readiness on all three native shells.
            os.write(fd,(commands[shell]+'\n').encode())
            drain_until(lambda out:out.count(b'READY>')>=2)
            os.write(fd,text.encode());time.sleep(2)
            os.write(fd,b'\x07')
            drain_until(lambda _:path.exists())
            return path.read_text().rstrip('\n')
        finally:
            try:os.kill(pid,signal.SIGKILL)
            except ProcessLookupError:pass
            os.close(fd);os.waitpid(pid,0)

    def test_app_and_type_alias_native_tab(self):
        for shell in ('bash','zsh','fish'):
            if not shutil.which(shell):continue
            for typed, expected in (('fzf.settings.preview_w', 'fzf.settings.preview_window '),
                                    ('tmux.indicators.copy.enabled fal', 'tmux.indicators.copy.enabled false '),
                                    ('tmux.indicators.finished.te', 'tmux.indicators.finished.text '),
                                    ('tmux.tabs.digits sans-h', 'tmux.tabs.digits sans-heavy '),
                                    ('tmux.indicators.editor.icon_mode mod', 'tmux.indicators.editor.icon_mode modes '),
                                    ('icons.tmux.harness.codex sli', 'icons.tmux.harness.codex slice '),
                                    ('settings.git.view sho', 'settings.git.view short ')):
                with self.subTest(shell=shell, typed=typed):
                    self.assertEqual(self.capture(shell,'dots config set '+typed+'\t'), 'dots config set '+expected)

    def test_data_shells_receive_typed_alias_and_value(self):
        from native_completion import complete
        for shell in ('nu','xonsh','powershell'):
            for words, expected in ((['config','set','fzf.settings.preview_w'],'fzf.settings.preview_window'),
                                    (['config','get','colors.fzf.ui.cursor.f'],'colors.fzf.ui.cursor.fg'),
                                    (['config','list','--app=fil'],'--app=files'),
                                    (['config','list','tmux','--view=c'],'--view=classic'),
                                    (['config','list','--view','tr'],'tree'),
                                    (['config','list','tmux','--cl'],'--classic'),
                                    (['config','list','icons','--tr'],'--tree'),
                                    (['config','set','config.list_view','cla'],'classic'),
                                    (['config','set','cli.spinner','ner'],'nerd-font'),
                                    (['config','set','cli.progress_bar','ner'],'nerd-font'),
                                    (['config','set','settings.tmux.session.digits','rom'],'roman'),
                                    (['config','set','tmux.indicators.editor.icon_mode','mod'],'modes'),
                                    (['config','set','tmux.icons.harness.claude','sli'],'slice'),
                                    (['config','set','tmux.indicators.zoom.enabled','fal'],'false'),
                                    (['config','set','tmux.indicators.finished.te'],'tmux.indicators.finished.text'),
                                    (['config','set','tmux.icons.harness.pi',''],''),
                                    (['config','set','settings.git.view','sho'],'short')):
                with self.subTest(shell=shell, words=words):
                    rows=complete(self.root,shell,['dots',*words])
                    self.assertEqual([row['value'] for row in rows],[expected])

    def test_branch_and_leaf_native_tab(self):
        for shell in ('bash','zsh','fish'):
            if not shutil.which(shell):continue
            with self.subTest(shell=shell):
                branch=self.capture(shell,'dots config set formatting.fonts..\t')
                self.assertEqual(branch,'dots config set formatting.fonts.preview.')
                leaf=self.capture(shell,'dots config set formatting.menu.popup.bor\t')
                self.assertEqual(leaf,'dots config set formatting.menu.popup.border ')

    def test_cached_glyph_search_inserts_only_the_glyph(self):
        cache=Path(self.env['XDG_CACHE_HOME'])/'dots/fonts/catalog.json';cache.parent.mkdir(parents=True)
        cache.write_text(json.dumps(dict(schema=1,families={},glyph_version='fixture',glyphs={'fixture':[
            dict(name='fixture-battery',glyph='\ue000',codepoint='U+E000',collection='test')]})))
        for shell in ('bash','zsh','fish'):
            if not shutil.which(shell):continue
            with self.subTest(shell=shell):
                text=self.capture(shell,'dots config set icons.git.branch fixture-batt\t')
                self.assertEqual(text,'dots config set icons.git.branch \ue000 ')
        self.assertFalse((Path(self.env['XDG_STATE_HOME'])/'dots/fonts/collection.json').exists())

    def test_full_keys_and_allowed_values_native_tab(self):
        for shell in ('bash','zsh','fish'):
            if not shutil.which(shell):continue
            for typed,expected in (
                    ('dots config set DOTS_INIT_COMPLETION\t','dots config set DOTS_INIT_COMPLETION '),
                    ('dots config set profile..\t','dots config set profile.alias '),
                    ('dots config set DOTS_COLOR nev\t','dots config set DOTS_COLOR never '),
                    ('dots config set cli.spinner ner\t','dots config set cli.spinner nerd-font '),
                    ('dots config set cli.progress_bar ner\t','dots config set cli.progress_bar nerd-font '),
                    ('dots config set colors.todo.field.alias.value.bold tru\t','dots config set colors.todo.field.alias.value.bold true '),
                    ('dots config set wttr.units met\t','dots config set wttr.units metric ')):
                with self.subTest(shell=shell,typed=typed):self.assertEqual(self.capture(shell,typed),expected)

    @unittest.skipUnless(shutil.which('fish'),'Fish unavailable')
    def test_fish_branch_scope_and_value_position(self):
        for typed,expected in (
                ('dots config set profile..\t','dots config set profile.alias '),
                ('dots --color=never config set --profile windows profile..\t','dots --color=never config set --profile windows profile.alias '),
                ('dots config set icons.git.branch literal..\t','dots config set icons.git.branch literal..')):
            with self.subTest(typed=typed):self.assertEqual(self.capture('fish',typed),expected)

    @unittest.skipUnless(shutil.which('zsh') and shutil.which('fzf') and (FZF_TAB/'fzf-tab.plugin.zsh').is_file(),'Zsh fzf-tab unavailable')
    def test_real_fzf_tab_branches_values_and_glyphs_use_config_preview(self):
        import shlex,re
        from bash_dots_pty import Terminal
        plugin=self.home/'fzf-tab';shutil.copytree(FZF_TAB,plugin,ignore=shutil.ignore_patterns('.git'))
        cache=Path(self.env['XDG_CACHE_HOME'])/'dots/fonts/catalog.json';cache.parent.mkdir(parents=True)
        cache.write_text(json.dumps(dict(schema=1,families={},glyph_version='fixture',glyphs={'fixture':[
            dict(name='fixture-battery',glyph='\ue000',codepoint='U+E000',collection='test'),
            dict(name='fixture-clock',glyph='\ue001',codepoint='U+E001',collection='test')]})))
        preview=self.home/'preview';preview.write_text('#!/bin/sh\ntouch "$HOME/generic-preview-called"\n');preview.chmod(0o755)
        cases=[('echo nf',"'fixture-clock",'echo \ue001'),
               ('printf pre nf post'+'\x02'*5,"'fixture-battery",'printf pre \ue000 post'),
               ('echo nf',None,'echo nf'),
               ('dots config set ..',"'colors.",'dots config set colors.'),
               ('dots config set colors..',"'colors.icons.",'dots config set colors.icons.'),
               ('dots config set colors.icons.',"'colors.icons.git.",'dots config set colors.icons.git.'),
               ('dots --color=never config set --profile windows ..',None,'dots --color=never config set --profile windows ..'),
               ('dots config set ',"'icons.navigation.new !colors !cli",'dots config set icons.navigation.new '),
               ('dots config set DOTS_COLOR ',"'never",'dots config set DOTS_COLOR never '),
               ('dots config set tmux.indicators.subagents.digits ',"'tally",'dots config set tmux.indicators.subagents.digits tally '),
               ('dots config set icons.tmux.harness.codex ',"'slice",'dots config set icons.tmux.harness.codex slice '),
               ('dots config set colors.todo.field.alias.value.bold ',"'false",'dots config set colors.todo.field.alias.value.bold false '),
               ('dots config set colors.todo.field.alias.value.fg ',"'colors.daylight.day.fg",'dots config set colors.todo.field.alias.value.fg colors.daylight.day.fg '),
               ('dots config set icons.git.branch ',"'fixture-battery",'dots config set icons.git.branch \ue000 ')]
        for typed,query,expected in cases:
            target=self.home/'fzf-buffer';target.unlink(missing_ok=True)
            terminal=Terminal(shutil.which('zsh'),dict(self.env,TERM='xterm-256color',_PREVIEW_=str(preview)),self.home)
            try:
                # As in capture(), avoid reloading a dump with unquoted system
                # completion names such as Termux's _uu-[ in later shells.
                setup='autoload -Uz compinit; compinit -D; source "$DOTS/lib/dots/completion/zsh"; source '+shlex.quote(str(plugin/'fzf-tab.plugin.zsh'))
                setup+='; source '+shlex.quote(str(Path(__file__).resolve().parents[1]/'shells/zsh/completions.zsh'))
                setup+='; record_fzf() { printf "%s\\0" "$@" > "$HOME/fzf-args"; command fzf "$@"; }; zstyle ":fzf-tab:complete:__dots_preview_fallback__:" fzf-command record_fzf'
                setup+='; PROMPT="READY> "; dots() { print BAD > "$HOME/command-executed"; }; cap() { print -rn -- "$BUFFER" > "$HOME/fzf-buffer"; }; zle -N cap; bindkey "^X" cap; print INIT"I"ALIZED\r'
                terminal.send(setup);terminal.wait(b'INITIALIZED\r\n')
                terminal.send(typed+'\t');terminal.wait(b'\x1b[?1000h',timeout=40)
                if typed.endswith('.'):
                    arguments=(self.home/'fzf-args').read_bytes().decode().split('\0')
                    queries=[arg.split('=',1)[1] for arg in arguments if arg.startswith('--query=')]
                    if '--query' in arguments:queries.append(arguments[arguments.index('--query')+1])
                    if '-q' in arguments:queries.append(arguments[arguments.index('-q')+1])
                    self.assertEqual(queries[-1:],[""],arguments)
                if query is None:terminal.send('\x1b')
                else:
                    start=len(terminal.output);terminal.send('\x15'+query)
                    deadline=time.monotonic()+8
                    while True:
                        visible=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',terminal.output[start:].decode(errors='replace'))
                        if re.search(r'\b1/\d+',visible):break
                        self.assertLess(time.monotonic(),deadline,terminal.output[-1600:])
                        if select.select([terminal.master],[],[],.05)[0]:terminal.output.extend(os.read(terminal.master,65536))
                    terminal.send('\r')
                time.sleep(.3);terminal.send('\x18')
                deadline=time.monotonic()+8
                while not target.exists():
                    self.assertLess(time.monotonic(),deadline,terminal.output[-1600:]);time.sleep(.05)
                self.assertEqual(target.read_text(),expected)
                self.assertFalse((self.home/'command-executed').exists())
                self.assertFalse((self.home/'generic-preview-called').exists())
            except AssertionError as error:
                raise AssertionError(f'fzf-tab input {typed!r}: {error}') from error
            finally:terminal.close()


if __name__=='__main__':unittest.main()
