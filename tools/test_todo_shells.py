#!/usr/bin/env python3
"""Actual shell completion insertion and native adapter checks in owned roots."""
import json
import io
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

from test_menus import MenuFixture, ROOT

PLUGIN = Path(os.environ.get('DOTS_TEST_FZF_TAB') or Path.home()/'.local/share/zinit/plugins/Aloxaf---fzf-tab')
ENGINE = os.environ.get('DOTS_TEST_POWERSHELL')


class TodoShells(MenuFixture):
    def setUp(self):
        super().setUp()
        self.repo = Path(self.env['DOTS'])
        shutil.copytree(ROOT/'lib/dots', self.repo/'lib/dots', ignore=shutil.ignore_patterns('__pycache__'))
        (self.repo/'bin').mkdir()
        for name in ['dots','dots.ps1','todo','todo.ps1',*[p.name for p in (ROOT/'bin').glob('dots-todo*')]]:
            shutil.copy2(ROOT/'bin'/name,self.repo/'bin'/name)
        self.env['PATH'] = str(self.repo/'bin')+os.pathsep+self.env['PATH']
        os.environ['PATH'] = self.env['PATH']
        from todo_core import Goals, scope
        self.goal = Goals(scope()).mutate('add',title='Completion café',alias='dots-goal',
                                          label='coffee-run',tags=['unique-tag'])['goals'][0]
        # The standalone command runs outside Dots: explicitly register the owned home.
        config=self.home/'config/dots';config.mkdir(parents=True,exist_ok=True)
        (config/'projects.json').write_text(json.dumps(dict(schema=1,projects=[str(self.home)])))
        self.other = Goals(scope(standalone=True,project=self.home)).mutate('add',title='Other project',
                                                                           alias='project-goal')['goals'][0]

    def test_labels_prefixes_and_scoped_statuses(self):
        from native_completion import complete as native, mark_editor_quoting
        from todo_core import Goals, scope
        store = Goals(scope())
        done = store.mutate('add', title='Closed goal', label='closed', alias='dead')['goals'][0]
        Goals(scope()).mutate('done', done['id'])
        gone = Goals(scope()).mutate('add', title='Removed goal', label='deleted')['goals'][0]
        Goals(scope()).mutate('remove', gone['id'])
        before = store.path.read_bytes()
        for shell in ('powershell', 'nu', 'xonsh'):
            def values(*words):
                return [r['value'] for r in native(self.repo, shell, list(words))]
            with self.subTest(shell=shell):
                self.assertEqual(values('todo', '--project', str(self.home), 'note', ''), ['other-project'])
                self.assertEqual(values('dots', 'todo', 'note', ''), ['coffee-run', 'closed'])
                self.assertEqual(values('dots', 'todo', 'show', ''), ['coffee-run', 'closed', 'deleted'])
                self.assertEqual(values('dots', 'todo', 'restore', ''), ['deleted'])
                self.assertEqual(values('dots', 'todo', 'add', '--parent='), ['--parent=coffee-run'])
                self.assertEqual(values('dots', 'todo', 'add', '--parent', 'dots-'), ['dots-goal'])
                self.assertEqual(values('dots', 'todo', 'show', '@de'), ['@dead'])
                words = ['dots', 'todo', 'show', '@de']
                matches = native(self.repo, shell, words)
                mark_editor_quoting(words, matches)
                self.assertTrue(matches[0]['quote'])
                self.assertEqual(values('dots', 'todo', 'note', 'cof'), ['coffee-run'])
                self.assertEqual(values('dots', 'todo', 'show', gone['id'][:8]), [gone['id']])
                self.assertEqual(values('dots', 'todo', 'edit', 'coffee-run', '--lab'), ['--label'])
                self.assertEqual(values('dots', 'todo', 'edit', 'coffee-run', '--edi'), ['--editor'])
                self.assertEqual(values('todo', 'note', 'coffee-run', '--no-ed'), ['--no-editor'])
                self.assertEqual(values('todo', 'edit', 'coffee-run', '--field', 'n'), ['notes'])
                self.assertEqual(values('dots', 'todo', 'edit', 'coffee-run', '--field=ac'), ['--field=acceptance'])
                self.assertNotIn('notes', values('todo', 'conflicts', 'coffee-run', '--field', ''))
                self.assertEqual(values('dots', 'todo', 'labels', '--set', ''), [])
        self.assertEqual(before, store.path.read_bytes())

    def test_unlabeled_selectors_check_hidden_goals_without_writing(self):
        from todo_completion import complete
        from todo_core import Goals, scope
        store = Goals(scope())
        old = dict(self.goal, alias=None, id='123456789a' + '0' * 22)
        old.pop('label')
        hidden = dict(old, id='123456789b' + '0' * 22, removed=old['created'])
        alias = dict(old, id='12345678aa' + '0' * 22, alias='dead')
        store.path.write_text(json.dumps(dict(schema=2, goals=[old, hidden, alias])))
        before = store.path.read_bytes()
        def values(*words):
            with redirect_stdout(io.StringIO()) as out:
                complete(words)
            return [row.split('\t')[1] for row in out.getvalue().splitlines()]
        self.assertEqual(values('note', ''), ['123456789a', '@dead'])
        self.assertEqual(values('restore', ''), ['123456789b'])
        self.assertEqual(values('show', '123456789'), [old['id'], hidden['id']])
        self.assertEqual(values('labels', '--set', ''), [g['id'] + '=' for g in (old, alias, hidden)])
        self.assertEqual(values('labels', '--set=' + old['id']), ['--set=' + old['id'] + '='])
        self.assertEqual(values('labels', '--set', old['id'] + '='), [])
        self.assertEqual(before, store.path.read_bytes())

    def test_sync_routes_metadata_scope_and_lazy_dispatch(self):
        from command_metadata import read
        from todo_cli import run
        from todo_commands import SYNC_COMMANDS, header, option_names
        from todo_core import scope
        arguments = {
            'codex': ['--thread', 'fixture-thread', '--plan-text', 'Plan ü $()\nTwo lines'],
            'link': ['project-goal', '--thread', 'fixture-thread', '--replace'],
            'unlink': ['project-goal'], 'run': ['project-goal', '--objective', 'Check', '--save'],
            'pause': ['project-goal'], 'sync': ['--status'],
            'conflicts': ['project-goal', '--resolve', 'merge', '--field', 'title', '--value', 'Merged'],
            'service': ['status'],
        }
        self.assertEqual(arguments.keys(), SYNC_COMMANDS.keys())
        def capture(selected, args, *, standalone):
            return selected, args, standalone
        with patch.dict(sys.modules, todo_sync_cli=SimpleNamespace(execute=capture)):
            for action, tail in arguments.items():
                adapter = self.repo/'bin'/('dots-todo-' + action)
                self.assertEqual(adapter.read_text(), header(action))
                self.assertEqual([row[0][2:] for row in read(adapter)['option']], list(option_names(action, False)))
                for auto in (True, False):
                    prefix = ['--project', str(self.home)] if auto else []
                    selected, args, mode = run([*prefix, action, *tail, '--dry-run', '--json'], standalone=auto)
                    self.assertEqual(mode, auto)
                    self.assertEqual(selected, scope(standalone=True, project=self.home) if auto else scope())
                    self.assertTrue(args.dry_run and args.json)
                    if action == 'sync': self.assertIs(args.status, True)
                    if action == 'service': self.assertEqual(args.service_action, 'status')
                    if action == 'codex': self.assertEqual(args.plan_text, tail[-1])
            with redirect_stderr(io.StringIO()):
                for argv in (['link', 'goal'], ['service', 'invalid'], ['codex', '--all-projects'],
                             ['--status', 'open', 'sync'], ['conflicts', '--resolve', 'invalid']):
                    with self.assertRaises(SystemExit) as error: run(argv)
                    self.assertEqual(error.exception.code, 2)
        with patch.dict(sys.modules, todo_sync_cli=None, todo_index=None), redirect_stdout(io.StringIO()):
            self.assertEqual(run(['list', '--status', 'open', '--json']), 0)
            with self.assertRaises(SystemExit) as help_exit: run(['codex', '--help'])
            self.assertEqual(help_exit.exception.code, 0)

    def test_sync_completion_filters_cached_ids_and_preserves_roles(self):
        from native_completion import complete as native
        from todo_completion import complete
        from todo_core import scope
        from todo_index import directory, opened
        project = scope(standalone=True, project=self.home)
        def rows(*words, standalone=False):
            with redirect_stdout(io.StringIO()) as out:
                complete(words, standalone=standalone, display_types=True)
            return [line.split('\t') for line in out.getvalue().splitlines()]
        self.assertEqual(rows('link', 'dots-goal', '--thread', ''), [])
        self.assertFalse(directory().exists())
        with opened('fixture', write=True) as index:
            for name, selected in (('dots-id', scope()), ('project-id', project), ('old-id', project)):
                index.put('task', name, dict(id=name, title='Private text', archived=name=='old-id', scope=selected))
        before = {p: p.read_bytes() for p in directory().iterdir() if p.is_file()}
        with patch.dict(sys.modules, todo_codex=None, todo_sync_cli=None):
            self.assertEqual(rows('codex', '--thread='), [['candidate','--thread=dots-id','','value']])
            self.assertEqual(rows('codex', '--thread', 'dots-id', ''), [])
            self.assertEqual(rows('codex', '--all-p'), [])
            self.assertEqual(rows('codex', '--all-p', standalone=True)[0][1], '--all-projects')
            self.assertEqual(rows('sync', '--status', '--hist')[0][1::2], ['--history','option'])
            self.assertEqual(rows('service', 'fore')[0][1::2], ['foreground','value'])
            self.assertEqual(rows('conflicts', '--resolve=m')[0][1], '--resolve=merge')
            self.assertEqual(rows('lin')[0][1::2], ['link','command'])
            for shell in ('powershell','nu','xonsh'):
                for words, wanted in ((['dots','todo','link','dots-goal','--thread',''], 'dots-id'),
                                      (['todo','--project',str(self.home),'codex','--thread',''], 'project-id'),
                                      (['todo','service','fore'], 'foreground'),
                                      (['dots','todo','pause','dots-'], 'dots-goal')):
                    self.assertEqual([r['value'] for r in native(self.repo, shell, words)], [wanted])
        self.assertEqual(before, {p: p.read_bytes() for p in directory().iterdir() if p.is_file()})

    @unittest.skipIf(os.name=='nt','POSIX interactive shell acceptance')
    def test_real_tab_bash_zsh_fish_and_scope(self):
        from bash_dots_pty import Terminal
        for shell in ('bash','zsh','fish'):
            executable=shutil.which(shell)
            if not executable: continue
            with self.subTest(shell=shell):
                term=Terminal(executable,self.env,self.home)
                try:
                    init='autoload -Uz compinit; compinit -D; ' if shell=='zsh' else ''
                    term.send(init+'source "$DOTS/lib/dots/completion/'+shell+'"; printf "INITIALIZED\\n"\r')
                    term.wait(b'INITIALIZED\r\n')
                    for prefix,goal in [('dots todo',self.goal),('todo',self.other)]:
                        term.send(prefix+' show '+goal['label'][:3]+'\t')
                        term.wait(goal['label'][3:].encode())
                        term.send(' --json\r')
                        term.wait(b'"goals":')
                        term.send(prefix+' show '+goal['id'][:7]+'\t')
                        term.wait(goal['id'][7:].encode())
                        term.send(' --json\r')
                        term.wait(b'"goals":')
                        term.send(prefix+' note '+goal['alias'][:3]+'\t')
                        term.wait(goal['alias'][3:].encode())
                        term.send(' "Appended from '+shell+'" --json\r')
                        term.wait(b'"action": "note"')
                        project_tag=goal['tags'][-1]
                        term.send(prefix+' list --tag '+project_tag[:2]+'\t')
                        term.wait(project_tag[2:].encode())
                        term.send(' --json\r')
                        term.wait(b'"tags":')
                    term.send('todo list --priority h\t')
                    term.wait(b'high')
                    # Clear the editor without racing a signal and a fresh prompt.
                    term.send('\x15dots todo conflicts --resolve m\t')
                    term.wait(b'erge')
                    term.send('\x15todo service fore\t')
                    term.wait(b'ground')
                    term.send('\x03')
                finally:term.close()

    @unittest.skipIf(os.name=='nt','POSIX Zsh/FZF-tab acceptance')
    def test_zsh_fzf_tab_goal_description_and_insertion(self):
        if not shutil.which('zsh') or not shutil.which('fzf') or not (PLUGIN/'fzf-tab.plugin.zsh').is_file():
            self.skipTest('Zsh/FZF-tab source unavailable')
        from bash_dots_pty import Terminal
        plugin=self.base/'fzf-tab'
        shutil.copytree(PLUGIN,plugin,ignore=shutil.ignore_patterns('.git'))
        from todo_core import Goals, scope
        Goals(scope()).mutate('add', title='Second completion goal', alias='second-goal')
        term=Terminal(shutil.which('zsh'),self.env,self.home)
        try:
            term.send('autoload -Uz compinit; compinit -D; source "$DOTS/lib/dots/completion/zsh"; source '+
                shlex.quote(str(plugin/'fzf-tab.plugin.zsh'))+'; printf "INITIALIZED\\n"\r')
            term.wait(b'INITIALIZED\r\n')
            term.send('dots todo show \t')
            term.wait(b'Completion')
            term.send('Completion\r')
            term.wait(self.goal['label'].encode())
            term.send(' --json\r')
            term.wait(b'"goals":')
        finally:term.close()

    def test_native_powershell_entry_and_completion(self):
        engines=[ENGINE] if ENGINE else [name for name in ('powershell','pwsh') if shutil.which(name)]
        if not engines:self.skipTest('native PowerShell engine unavailable')
        for engine in engines:
            if not shutil.which(engine):self.fail('requested PowerShell engine unavailable: '+engine)
            script=self.base/'check.ps1'
            script.write_text('''$ErrorActionPreference = 'Stop'
. ([scriptblock]::Create([IO.File]::ReadAllText((Join-Path $env:DOTS 'lib/dots/completion/powershell'))))
$line = 'todo show '
$result = [System.Management.Automation.CommandCompletion]::CompleteInput($line, $line.Length, $null)
$result.CompletionMatches | ForEach-Object { $_.CompletionText }
# An unquoted leading @ requests variable completion before the command completer.
$line = "todo show '@pro'"
[System.Management.Automation.CommandCompletion]::CompleteInput($line, $line.Length, $null).CompletionMatches | ForEach-Object { $_.CompletionText }
$line = 'dots todo conflicts --resolve mer'
[System.Management.Automation.CommandCompletion]::CompleteInput($line, $line.Length, $null).CompletionMatches | ForEach-Object { $_.CompletionText }
& (Join-Path $env:DOTS 'bin/todo.ps1') show $env:TODO_TEST_ID --json
''')
            env=dict(self.env,TODO_TEST_ID=self.other['alias'],PSModuleAnalysisCachePath=str(self.home/'ps-cache'),
                     POWERSHELL_TELEMETRY_OPTOUT='1',POWERSHELL_UPDATECHECK='Off')
            result=subprocess.run([engine,'-NoLogo','-NoProfile','-File',str(script)],cwd=self.home,env=env,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn(self.other['label'], result.stdout.splitlines())
            self.assertIn("'@" + self.other['alias'] + "'", result.stdout.splitlines())
            self.assertIn(self.other['id'],result.stdout)
            self.assertIn('merge', result.stdout)
            self.assertNotIn(self.goal['id'],result.stdout)


if __name__=='__main__':unittest.main()
