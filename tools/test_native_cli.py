#!/usr/bin/env python3
"""Native command contracts; all writes are confined to temporary fixture roots."""
import base64
import importlib.util
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'lib/dots'
sys.path.insert(0, str(LIB))
from command_metadata import catalog, roots, resolve


class NativeCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='dots native ü ')
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.home, self.repo = self.base / 'home', self.base / 'repo'
        self.home.mkdir(); self.repo.mkdir()
        self.env = dict(os.environ)
        # Real generated shortcuts are user state, not fixture PATH inputs.
        self.env['PATH'] = os.pathsep.join(p for p in self.env.get('PATH', '').split(os.pathsep)
                                            if '/dots/themes/commands/' not in p.replace('\\', '/').lower())
        for key in list(self.env):
            if key.startswith(('DOTS_', 'GIT_', 'BAT_')) or key in ('TMUX','KITTY_LISTEN_ON','WAYLAND_DISPLAY','DISPLAY','DOTHEMES','THEMES','TERMUX_VERSION','EZA_CONFIG_DIR','TELEVISION_CONFIG','TELEVISION_DATA','YAZI_CONFIG_HOME'): self.env.pop(key)
        self.env.pop('WT_SETTINGS_DIR', None)
        self.env.update(DOTS=str(self.repo), HOME=str(self.home), USERPROFILE=str(self.home),
                        SCOOP=str(self.home/'scoop'),
                        XDG_CONFIG_HOME=str(self.home/'config'), XDG_STATE_HOME=str(self.home/'state'),
                        XDG_CACHE_HOME=str(self.home/'cache'), XDG_DATA_HOME=str(self.home/'data'),
                        PYWAL_CACHE_DIR=str(self.home/'cache/wal'),
                        APPDATA=str(self.home/'Roaming'), LOCALAPPDATA=str(self.home/'Local'),
                        CODEX_HOME=str(self.home/'codex'), CLAUDE_CONFIG_DIR=str(self.home/'.claude'), PI_CODING_AGENT_DIR=str(self.home/'pi'),
                        BAT_CONFIG_DIR=str(self.home/'config/bat'),
                        DOTS_COLOR='never', DOTS_ICONS='never', DOTS_PROGRESS='never',
                        PYTHONUTF8='1', PYTHONIOENCODING='utf-8',
                        GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
        engine_cache = self.base / 'powershell-cache'
        engine_cache.mkdir()
        self.env.update(PSModuleAnalysisCachePath=str(engine_cache / 'ModuleAnalysisCache'),
                        POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off')
        shutil.copytree(LIB, self.repo / 'lib/dots', ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(ROOT / 'plugins', self.repo / 'plugins', ignore=shutil.ignore_patterns('__pycache__', '.build'))
        shutil.copytree(ROOT / 'bin', self.repo / 'bin', symlinks=True)
        (self.repo / '.dots').mkdir()
        all_platforms = ['termux','linux','wsl','windows']
        (self.repo / '.dots/sources.json').write_text(json.dumps(dict(schema=1, sources=[dict(id='dots',path='.',roots=['config'],platforms=all_platforms)])))
        (self.repo / 'config').mkdir()
        (self.repo / 'config/example ü.txt').write_text('fixture\n')
        (self.repo / '.dots/files.json').write_text(json.dumps(dict(schema=1,repository='dots',resources=[dict(id='example',source='config/example ü.txt',target='${CONFIG}/example ü.txt',app='example',category='config',platforms=all_platforms,strategy='link')])) )

    def command(self, *args, expected=0):
        result = subprocess.run([sys.executable,'-B',str(self.repo/'lib/dots/cli.py'),*args], env=self.env,
                                text=True, encoding='utf-8', capture_output=True, timeout=60)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def test_windows_location_route(self):
        self.assertIn('location', self.command('commands').stdout)
        help_text = self.command('help', 'location').stdout
        for flag in ('--cached', '--refresh', '--json'):
            self.assertIn(flag, help_text)
            self.assertIn(flag, self.command('__complete', 'location', flag[:-1]).stdout)
        # Exercise dispatch and argument forwarding without reading a real location.
        (self.repo/'lib/dots/windows_location.py').write_text(
            'import json, sys\nprint(json.dumps(sys.argv[1:]))\n', encoding='utf-8')
        self.assertEqual(json.loads(self.command('location', '--cached', '--json').stdout),
                         ['--cached', '--json'])

    def root_help_fixture(self):
        headers = {
            'samples': '# dots:summary=Manage samples\n# dots:option=--flavor||choice:mocha,latte|Palette flavor',
            'samples-deep': '# dots:summary=Deeper group',
            'samples-deep-leaf': '# dots:summary=Descendant detail',
            'implicit-one': '# dots:summary=First descendant',
            'implicit-two': '# dots:summary=Second descendant',
            'secret-leaf': '# dots:hidden=true',
            'masked': '# dots:hidden=true\n# dots:summary=Private summary',
            'masked-visible': '# dots:summary=Visible descendant',
        }
        for name, header in headers.items():
            (self.repo / 'bin' / ('dots-' + name + '.ps1')).write_text(
                header + '\nthrow "Help executed an extension"\n', encoding='utf-8')

    def assert_root_help(self, output):
        for name, summary in [('samples', 'Manage samples'), ('implicit', 'Command group'),
                              ('masked', 'Command group')]:
            self.assertEqual(len(re.findall(r'^ +'+name+r' +'+summary+'$', output, re.M)), 1)
        for text in ('samples deep', 'implicit one', 'implicit two', 'secret leaf',
                     'Private summary', 'Visible descendant', 'theme files browse'):
            self.assertNotIn(text, output)
        self.assertNotRegex(output, r'(?m)^ +secret(?: +|$)')
        self.assertIn('Use dots help COMMAND for details; dots commands for all commands.',
                      ' '.join(output.split()))

    def test_root_help_projects_groups_without_filtering_discovery(self):
        self.root_help_fixture()
        inventory = self.command('commands').stdout
        completion = self.command('__complete', 'samples', '').stdout
        detail = self.command('help', 'samples').stdout
        outputs = [self.command(*args).stdout for args in ((), ('help',), ('-h',), ('--help',))]
        self.assertTrue(all(output == outputs[0] for output in outputs))
        self.assert_root_help(outputs[0])
        self.assertIn('samples deep leaf', detail)
        self.assertIn('implicit one', self.command('help', 'implicit').stdout)
        self.assertIn('samples deep leaf', inventory)
        self.assertEqual(self.command('commands').stdout, inventory)
        self.assertEqual(self.command('help', 'samples').stdout, detail)
        self.assertEqual(self.command('__complete', 'samples', '').stdout, completion)
        self.assertIn('candidate\tleaf\tDescendant detail',
                      self.command('__complete', 'samples', 'deep', '').stdout)
        self.assertIn('candidate\tmocha\t', self.command('__complete', 'samples', '--flavor', 'm').stdout)
        self.assert_read_only_home()

    def test_root_help_keeps_descendant_validation(self):
        self.root_help_fixture()
        path = self.repo / 'bin/dots-samples-deep-leaf.ps1'
        path.write_text('# dots:unknown=invalid\nthrow "Executed"\n')
        self.command('--help', expected=1)
        self.command('commands', '--check', expected=1)
        path.write_text('# dots:summary=Descendant detail\nthrow "Executed"\n')
        other = self.repo / 'local/bin' / path.name
        other.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, other)
        self.command('--help', expected=1)
        self.command('commands', '--check', expected=1)

    def test_root_help_without_external_commands(self):
        from cli import help_view
        import contextlib
        import io
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), patch.dict(os.environ, self.env, clear=True):
            self.assertEqual(help_view([], []), 0)
        output = stream.getvalue()
        for name in ('help', 'commands', 'completion', 'init'):
            self.assertRegex(output, r'(?m)^ +' + name + r' +')
        self.assertNotIn('Command group', output)
        self.assertEqual(output.count('Use dots help COMMAND'), 1)

    def test_help_roles_tagline_and_native_root_metadata(self):
        default = self.repo / 'default'
        default.mkdir()
        controls = default / 'config.json'
        document = dict(schema=1, apps=dict(cli=dict(tagline='Native fixture ü $(literal)')))
        controls.write_text(json.dumps(document))
        colors = dict(executable='#112233', command='#223344', subcommand='#334455',
                      option='#445566', argument='#556677', tagline='#99aabb')
        (default / 'colors.toml').write_text('\n'.join(
            '[apps.cli.help.' + role + ']\nfg = "' + value + '"\n' for role, value in colors.items()))
        self.root_help_fixture()
        root = self.command('--color=always', 'help').stdout
        for role, token in [('executable', 'dots'), ('command', 'COMMAND'), ('option', 'OPTIONS'), ('argument', 'ARGS')]:
            value = colors[role][1:]
            rgb = ';'.join(str(int(value[i:i+2], 16)) for i in (0, 2, 4))
            self.assertIn('\x1b[0;38;2;' + rgb + 'm' + token + '\x1b[0m', root)
        visible = re.sub(r'\x1b\[[0-9;]*m', '', root)
        self.assertIn(document['apps']['cli']['tagline'], visible)
        self.assertIn('dots [OPTIONS] COMMAND [ARGS...]', visible)
        self.assertIn('Global options (before the command)', visible)
        self.assertIn('--command-dir DIRECTORY', visible)
        self.assertIn('--color=auto|always|never', visible)
        child = self.command('--color=always', 'help', 'samples', 'deep').stdout
        self.assertIn('\x1b[0;38;2;34;51;68msamples\x1b[0m', child)
        self.assertIn('\x1b[0;38;2;51;68;85mdeep\x1b[0m', child)
        document['apps']['cli']['tagline'] = ''
        controls.write_text(json.dumps(document))
        empty = self.command('help').stdout
        self.assertTrue(empty.startswith('Usage\n'))
        self.assertNotIn('Manage your dotfiles', empty)
        self.assert_read_only_home()

    def test_native_builtin_usage_error_preserves_stderr_and_status(self):
        examples = [
            (('commands', 'unexpected'), 'dots commands [--check]'),
            (('completion',), 'dots completion bash|zsh|fish|powershell'),
            (('init', '--bootstrap'), 'dots init --bootstrap bash|zsh|fish|powershell|nu|xonsh'),
            (('init', 'auto'), 'dots init SHELL | --setup [OPTIONS]'),
        ]
        for arguments, usage in examples:
            with self.subTest(arguments=arguments):
                plain = self.command('--color=never', *arguments, expected=1)
                colored = self.command('--color=always', *arguments, expected=1)
                self.assertEqual(plain.stdout, '')
                self.assertEqual(colored.stdout, '')
                self.assertEqual(plain.stderr, 'dots: Usage: ' + usage + '\n')
                self.assertEqual(re.sub(r'\x1b\[[0-9;]*m', '', colored.stderr), plain.stderr)
                self.assertIn('\x1b[0;36mdots\x1b[0m', colored.stderr)
                self.assertIn('\x1b[0;34m' + arguments[0] + '\x1b[0m', colored.stderr)

    def test_native_powershell_root_help_without_python(self):
        requested = os.environ.get('DOTS_TEST_POWERSHELL')
        names = [requested] if requested else (['powershell', 'pwsh'] if os.name == 'nt' else ['pwsh'])
        engines = [shutil.which(name) for name in names]
        if requested and not all(engines):
            self.fail('required PowerShell engine unavailable: ' + requested)
        if not any(engines):
            self.skipTest('PowerShell unavailable; native root-help acceptance remains pending')
        self.root_help_fixture()
        (self.repo / 'bin/dots-samples.ps1').write_text('# dots:summary=Manage samples\n# dots:usage={deep,other} [NAME]\nthrow "Executed"\n')
        (self.repo / 'bin/dots-samples-other.ps1').write_text('# dots:summary=Other sample\nthrow "Executed"\n')
        empty_path = self.base / 'no tools'
        empty_path.mkdir()
        env = dict(self.env, PATH=str(empty_path), COLUMNS='80')
        for engine in filter(None, engines):
            def run(*args, width='80'):
                result = subprocess.run([engine, '-NoLogo', '-NoProfile', '-File',
                                         str(self.repo / 'bin/dots.ps1'), *args],
                                        env=dict(env, COLUMNS=width), capture_output=True,
                                        text=True, encoding='utf-8', timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stderr, '')
                return result.stdout
            with self.subTest(engine=engine):
                outputs = [run(*args) for args in ((), ('help',), ('-h',), ('--help',))]
                self.assertTrue(all(output == outputs[0] for output in outputs))
                self.assert_root_help(outputs[0])
                self.assertIn('Manage your dotfiles and more...', outputs[0])
                self.assertIn('dots [OPTIONS] COMMAND [ARGS...]', outputs[0])
                self.assertIn('Global options (before the command)', outputs[0])
                colored = run('--color=always', 'help')
                self.assertIn('\x1b[36mdots\x1b[0m', colored)
                self.assertIn('\x1b[33mOPTIONS\x1b[0m', colored)
                for width in ('40', '120'):
                    output = run('--help', width=width)
                    self.assert_root_help(output)
                    footer = output[output.index('Use dots help COMMAND'):]
                    self.assertTrue(all(len(line) <= int(width) for line in footer.splitlines()))
                self.assertIn('samples deep leaf', run('help', 'samples'))
                detail = run('--color=always', 'help', 'samples')
                self.assertIn('\x1b[35mdeep\x1b[0m', detail)
                self.assertIn('\x1b[35mother\x1b[0m', detail)
                self.assertIn('implicit one', run('help', 'implicit'))
        self.assert_read_only_home()

    def test_native_powershell_help_preferences(self):
        requested = os.environ.get('DOTS_TEST_POWERSHELL')
        names = [requested] if requested else (['powershell', 'pwsh'] if os.name == 'nt' else ['pwsh'])
        engines = [shutil.which(name) for name in names]
        if requested and not all(engines):
            self.fail('required PowerShell engine unavailable: ' + requested)
        if not any(engines):
            self.skipTest('PowerShell unavailable; native configured-help acceptance remains pending')
        default = self.repo / 'default'; default.mkdir()
        controls = default / 'config.json'
        document = dict(schema=1, apps=dict(cli=dict(tagline='Native configured ü $(literal)')))
        controls.write_text(json.dumps(document))
        (default / 'colors.toml').write_text('[apps.cli.help.executable]\nfg = "#112233"\n')
        env = dict(self.env, PATH=str(Path(sys.executable).parent) + os.pathsep + self.env['PATH'])
        for engine in filter(None, engines):
            with self.subTest(engine=engine):
                result = subprocess.run([engine, '-NoLogo', '-NoProfile', '-File',
                                         str(self.repo / 'bin/dots.ps1'), '--color=always', 'help'],
                                        env=env, capture_output=True, text=True, encoding='utf-8', timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stderr, '')
                visible = re.sub(r'\x1b\[[0-9;]*m', '', result.stdout)
                self.assertIn(document['apps']['cli']['tagline'], visible)
                self.assertIn('\x1b[0;38;2;17;34;51mdots\x1b[0m', result.stdout)
                self.assertIn('dots [OPTIONS] COMMAND [ARGS...]', visible)
        self.assert_read_only_home()

    def test_all_metadata_and_targeted_resolution(self):
        rows = catalog(roots(self.repo))
        self.assertGreaterEqual(len(rows), 84)
        for name in rows:
            stem, path, count = resolve(roots(self.repo), name.split('-') + ['--json'])
            self.assertEqual(stem, name)
            self.assertEqual(count, len(name.split('-')))
        self.command('commands','--check')
        self.assertFalse(list(self.home.iterdir()))

    def test_file_routes_and_completion(self):
        doc = json.loads(self.command('files','list','--json').stdout)
        self.assertEqual(doc['resources'][0]['id'],'dots:example')
        self.assertIn('--pick', self.command('__complete','files','link','--p').stdout)
        self.assertIn('dots:example',self.command('__complete','files','link','dots:').stdout)
        self.assertIn('--verbose',self.command('__complete','init','--setup','--v').stdout)
        bootstrap = self.command('__complete', 'init', '--bootstrap', '').stdout.splitlines()
        self.assertEqual({line.split('\t')[1] for line in bootstrap},
                         {'bash', 'zsh', 'fish', 'powershell', 'nu', 'xonsh'})
        self.command('files','link','dots:example','--dry-run','--json')
        self.assertIn('--yes', self.command('__complete','files','repair','--y').stdout)
        self.assertIn('dots:example', self.command('__complete','files','repair','dots:').stdout)
        self.assertEqual(json.loads(self.command('files','repair','--dry-run','--json').stdout)['action'], 'repair')
        self.assertFalse(list(self.home.iterdir()))

    def test_repeated_tab_stays_in_files_list_context(self):
        for words, value, role in (([''], 'files', 'command'),
                                   (['files', ''], 'backups', 'command'),
                                   (['files', 'list', ''], '--json', 'option'),
                                   (['fonts', ''], 'list', 'command'),
                                   (['todo', ''], 'list', 'command')):
            with self.subTest(words=words):
                plain = self.command('__complete', *words).stdout.splitlines()
                typed = [line.split('\t') for line in
                         self.command('__complete', '--display-types', *words).stdout.splitlines()]
                self.assertEqual(plain, ['\t'.join(row[:3]) for row in typed])
                candidates = [row for row in typed if row[0] == 'candidate']
                self.assertEqual(len(candidates), len({row[1] for row in candidates}))
                self.assertEqual([row[-1] for row in candidates if row[1] == value], [role])
                if 'list' in words:
                    self.assertTrue(all(row[1].startswith('-') for row in candidates))
        self.assertEqual(self.command('__complete', 'files', 'list', '--', '').stdout, '')

    def test_singular_families_metadata_and_completion(self):
        rows=catalog(roots(self.repo))
        self.assertFalse(any(name=='themes' or name.startswith('themes-') or name=='profiles' or name.startswith('profiles-') for name in rows))
        for route in ('theme-list','theme-plugins-list','theme-install','profile-list','profile-check'):
            self.assertIn(route,rows)
            self.command('help',*route.split('-'))
        for family in ('themes','profiles'):
            self.command(family,expected=1)
            self.command('help',family,expected=1)
        self.assertNotIn('candidate\tthemes\t',self.command('__complete','them').stdout)
        self.assertNotIn('candidate\tprofiles\t',self.command('__complete','prof').stdout)
        self.assertIn('--all',self.command('__complete','profile','check','--a').stdout)
        self.assertIn('--id',self.command('__complete','files','edit','--i').stdout)

    def test_profile_collection_frontend_equivalence(self):
        for identity in ('termux','linux','wsl','windows'):
            path=self.repo/'profiles'/identity/'profile.json';path.parent.mkdir(parents=True)
            path.write_text(json.dumps(dict(schema=1,id=identity)))
        routes=[('profile','list','--platform','windows','--json'),
                ('profile','check','--all','--json'),('profile','check','--json')]
        for route in routes:
            result=self.command(*route)
            if os.name!='nt':
                bash=subprocess.run([shutil.which('bash'),str(self.repo/'bin/dots'),*route],env=self.env,
                                    capture_output=True,text=True,timeout=30)
                self.assertEqual(bash.returncode,0,bash.stderr)
                self.assertEqual(json.loads(bash.stdout),json.loads(result.stdout))
        self.assertEqual(len(json.loads(self.command('profile','check','--all','--json').stdout)['checks']),4)
        self.assertEqual(len(json.loads(self.command('profile','check','--json').stdout)['checks']),1)

    def test_literal_argument_bridge(self):
        spec = importlib.util.spec_from_file_location('dots_native_test', LIB/'native.py')
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        values = ['', '-leading', 'a "quoted" value', "single'quote", 'ü', '$(touch no)', 'a&b|c;d', 'C:\\a b\\']
        encoded = base64.b64encode(json.dumps(values).encode()).decode()
        previous = sys.argv
        try:
            for controller in ('cli', 'fonts'):
                with patch.object(module.runpy,'run_path') as run:
                    module.main([controller,encoded])
                    self.assertEqual(sys.argv[1:],values)
                    self.assertEqual(run.call_count,1)
            for invalid in ('{}', '[1]', '["\\u0000"]'):
                with self.assertRaises(ValueError): module.main(['cli',base64.b64encode(invalid.encode()).decode()])
        finally: sys.argv = previous

    def test_windows_path_validation(self):
        sys.path.insert(0,str(LIB/'files'))
        from file_platform import validate_windows_path
        for path in ('C:\\Users\\a b\\config.txt', 'D:\\日本語\\file'):
            validate_windows_path(path)
        for path in ('C:relative','C:\\Users\\NUL','C:\\file:stream','C:\\dir.\\file','\\\\wsl.localhost\\Ubuntu\\home\\file'):
            with self.assertRaises(ValueError, msg=path): validate_windows_path(path)

    def test_executable_extension_preserves_literal_argv_and_status(self):
        import cli
        probe = self.repo / 'local/bin/dots-probe.exe'
        probe.parent.mkdir(parents=True, exist_ok=True)
        probe.write_bytes(b'owned nonexecuted native executable fixture')
        probe.chmod(0o700)
        cases = [[], [''], ['one'], ['-leading-dash'],
                 ['', 'a "quoted" value', "single'quote", 'ü', '$(throw 1)', 'a&b|c;d', 'C:\\a b\\']]
        with patch.dict(os.environ, self.env, clear=True):
            for values in cases:
                with self.subTest(values=values), patch.object(cli.subprocess, 'call', return_value=7) as execute:
                    self.assertEqual(cli.main(['probe', *values]), 7)
                    execute.assert_called_once_with([str(probe), *values])

    def test_native_theme_data_matches_bash(self):
        if not shutil.which('bash') or os.name == 'nt': self.skipTest('Bash comparison requires POSIX')
        sys.path.insert(0,str(LIB/'themes'))
        from palette_native import Themes
        with patch.dict(os.environ,dict(self.env,DOTS=str(ROOT)),clear=True):
            themes = Themes()
            for identity in themes.ids():
                if identity == 'pywal16-current': continue
                result = subprocess.run(['bash',str(LIB/'themes/colors-query.bash'),identity],env=dict(self.env,DOTS=str(ROOT)),text=True,capture_output=True,timeout=15)
                self.assertEqual(result.returncode,0,result.stderr)
                expected = json.loads(result.stdout)
                actual = themes.load(identity)
                self.assertEqual(actual,expected,identity)

    def test_windows_app_paths_and_ambiguous_variants(self):
        sys.path.insert(0, str(LIB / 'files'))
        from app_paths import config_directory
        with patch.dict(os.environ, self.env, clear=True):
            self.assertEqual(config_directory('yazi'), self.home / 'Roaming/yazi/config')
            self.assertEqual(config_directory('eza'), self.home / 'Roaming/eza')
            with patch.dict(os.environ, EZA_CONFIG_DIR=str(self.home / 'custom eza')):
                self.assertEqual(config_directory('eza'), self.home / 'custom eza')
            self.assertEqual(config_directory('glaze-wm'), self.home / '.glzr/glazewm')
            self.assertIsNone(config_directory('wt'))
            unpackaged = self.home / 'Local/Microsoft/Windows Terminal'
            (unpackaged / 'Fragments/Dots').mkdir(parents=True)
            self.assertIsNone(config_directory('wt'))
            stable = self.home / 'Local/Packages/Microsoft.WindowsTerminal_8wekyb3d8bbwe/LocalState'
            stable.mkdir(parents=True)
            self.assertEqual(config_directory('wt'), stable)
            preview = self.home / 'Local/Packages/Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe/LocalState'
            preview.mkdir(parents=True)
            self.assertIsNone(config_directory('wt'))
            with patch.dict(os.environ, DOTS_APP_WT_CONFIG=str(stable)):
                self.assertEqual(config_directory('wt'), stable)
            self.assertIsNone(config_directory('filepilot'))

    def test_native_shortcut_collision_publication_and_drift(self):
        from types import SimpleNamespace
        sys.path.insert(0, str(LIB / 'themes'))
        import theme_cli
        commands = self.home/'state/dots/themes/commands/current'
        themes = SimpleNamespace(state=self.home/'state/dots', families=lambda: {'fixturepalette': {'default': 'fixturepalette'}}, ids=lambda: ['fixturepalette'])
        external = self.base/'external'; external.mkdir()
        program = external/('FIXTUREPALETTE.EXE' if os.name == 'nt' else 'fixturepalette')
        program.write_text('do not execute\n'); program.chmod(0o700)
        env = dict(self.env, PATH=str(external) + os.pathsep + str(commands/'bin') + os.pathsep + self.env['PATH'])
        with patch.dict(os.environ, env, clear=True):
            theme_cli.commands_refresh(themes)
            self.assertEqual((commands/'names').read_text(), 'fixturepalette-theme\n')
            self.assertEqual((commands/'map.tsv').read_text(), 'fixturepalette-theme\tfixturepalette\n')
            self.assertIn("theme 'fixturepalette' @args", (commands/'bin/fixturepalette-theme.ps1').read_text())
            self.assertIn('theme fixturepalette "$@"', (commands/'bin/fixturepalette-theme').read_text())
            prior = commands.resolve()
            theme_cli.commands_refresh(themes)
            self.assertEqual(commands.resolve(), prior)
            other = external/('fixturepalette-theme.ps1' if os.name == 'nt' else 'fixturepalette-theme')
            other.write_text('do not execute\n'); other.chmod(0o700)
            theme_cli.commands_refresh(themes)
            self.assertEqual((commands/'names').read_text(), '')
            self.assertFalse((commands/'bin/fixturepalette-theme.ps1').exists())
            program.unlink(); other.unlink()
            theme_cli.commands_refresh(themes)
            self.assertEqual((commands/'names').read_text(), 'fixturepalette\n')
            mapping = commands/'map.tsv'; mapping.write_text('fixturepalette\tunowned\n')
            with self.assertRaisesRegex(ValueError, 'drift'): theme_cli.commands_refresh(themes)

    def test_native_unchanged_refresh_reconciles_command_collisions(self):
        sys.path.insert(0, str(LIB / 'themes'))
        from palette_native import Themes
        import theme_cli
        external = self.base/'external'; external.mkdir()
        env = dict(self.env, DOTS=str(ROOT), PATH=str(external) + os.pathsep + self.env['PATH'])
        with patch.dict(os.environ, env, clear=True), patch.object(theme_cli, 'reload_apps'):
            themes = Themes()
            first = theme_cli.publication(themes, 'catppuccin-mocha')
            commands = themes.state/'themes/commands/current'
            old = commands.resolve()
            program = external/('CATPPUCCIN.EXE' if os.name == 'nt' else 'catppuccin')
            program.write_text('do not execute\n'); program.chmod(0o700)
            self.assertEqual(theme_cli.publication(themes, 'catppuccin-mocha', dry=True), first)
            self.assertEqual(commands.resolve(), old)
            self.assertEqual(theme_cli.publication(themes, 'catppuccin-mocha', refresh=True), first)
            self.assertIn('catppuccin-theme\tcatppuccin\n', (commands/'map.tsv').read_text())
            self.assertFalse((commands/'bin/catppuccin.ps1').exists())
            self.assertEqual((themes.state/'current/theme').resolve().name, first)

    @unittest.skipUnless(os.name == 'nt', 'native Windows Terminal publication')
    def test_theme_set_and_refresh_sync_terminal_settings(self):
        sys.path.insert(0, str(LIB / 'themes'))
        from palette_native import Themes
        import theme_cli
        target = self.home / 'Local/Microsoft/Windows Terminal/settings.json'
        target.parent.mkdir(parents=True)
        original = '{"profiles":{"defaults":{"colorScheme":"wal"}}}'
        target.write_text(original)
        with patch.dict(os.environ, dict(self.env, DOTS=str(ROOT)), clear=True), patch.object(theme_cli, 'reload_apps'):
            themes = Themes()
            identity = 'catppuccin-mocha'
            theme_cli.publication(themes, identity, dry=True)
            self.assertEqual(target.read_text(), original)
            theme_cli.publication(themes, identity)
            applied = target.read_bytes()
            generation = (themes.state/'current/theme').resolve()
            expected_palette = json.loads((generation/'windows-terminal.json').read_text())
            companion = generation/'windows-terminal-theme.json'
            expected_theme = json.loads(companion.read_text())
            self.assertEqual(json.loads(applied), {**json.loads(original), **expected_palette, **expected_theme})
            self.assertEqual(expected_theme['theme'], 'dots')
            target.write_text(original)
            theme_cli.publication(themes, identity, dry=True, refresh=True)
            self.assertEqual(target.read_text(), original)
            theme_cli.publication(themes, identity, refresh=True)
            self.assertEqual(target.read_bytes(), applied)
            # A bounded sync can target the active generation from before UI themes.
            companion.unlink()
            target.write_text(original)
            theme_cli.sync_windows_terminal(themes, identity, generation=generation)
            self.assertEqual(target.read_bytes(), applied)
            self.assertFalse(companion.exists())

    @unittest.skipUnless(os.name == 'nt', 'requires native Windows symlink targets')
    def test_windows_color_plugins_use_published_palette(self):
        shutil.copytree(ROOT / 'themes/nord', self.repo / 'themes/nord')
        shutil.copytree(ROOT / 'default', self.repo / 'default')
        # Replace both desktop backends before any invocation, including doctor.
        lib = self.repo / 'lib/dots'
        (lib / 'windows_accent.ps1').write_text(
            "param($Action,$StateDirectory,$Color)\n"
            "$file = Join-Path $env:HOME accent.txt\n"
            "$current = if (Test-Path $file) { [IO.File]::ReadAllText($file) }\n"
            "$changed = $Action -eq 'apply' -and $current -ne $Color\n"
            "if ($changed) { [IO.File]::WriteAllText($file,$Color) }\n"
            "@{color=$current;changed=$changed} | ConvertTo-Json -Compress\n")
        (lib / 'windows_explorer_colors.py').write_text(
            "import json, os, sys\nfrom pathlib import Path\n"
            "if 'apply' in sys.argv:\n"
            "    Path(os.environ['HOME'], 'explorer.txt').write_text(sys.argv[-1])\n"
            "print(json.dumps({'changed': True, 'writable': True}))\n")
        for name in ('windows-accent', 'windows-explorer'):
            self.command('theme', 'plugins', 'enable', name)
        preview = self.command('theme', 'set', 'nord', '--dry-run').stdout
        self.assertIn('windows-accent', preview)
        self.assertIn('windows-explorer', preview)
        self.assertFalse((self.home / 'accent.txt').exists())
        self.assertFalse((self.home / 'explorer.txt').exists())
        self.command('theme', 'set', 'nord')
        palette = json.loads((self.home / 'state/dots/current/theme/palette.json').read_text())
        for file, role in [('accent.txt', 'accent'), ('explorer.txt', 'background')]:
            self.assertEqual((self.home / file).read_text(), palette['colors'][role].upper())
        self.command('theme', 'plugins', 'disable', 'windows-explorer')
        (self.home / 'explorer.txt').unlink()
        self.assertIn('Unchanged ' + palette['colors']['accent'].upper(),
                      self.command('theme', 'refresh').stdout)
        self.assertFalse((self.home / 'explorer.txt').exists())

    @unittest.skipUnless(os.name == 'nt', 'requires native Windows symlink targets')
    def test_powershell_refresh_runs_plugin_on_unchanged_generation(self):
        shutil.copytree(ROOT / 'themes/nord', self.repo / 'themes/nord')
        shutil.copytree(ROOT / 'default', self.repo / 'default')
        tools = self.home / 'wal tools'
        tools.mkdir()
        env = dict(self.env, PATH=os.pathsep.join([str(tools), str(Path(sys.executable).parent)]),
                   DOTS_TEST_PYTHON=sys.executable)
        (tools / 'wal.cmd').write_bytes(b'@"%DOTS_TEST_PYTHON%" "%~dp0record.py" %*\r\n')
        wal_args = self.home / 'wal-args.json'
        (tools / 'record.py').write_text(
            'import json, os, sys\nfrom pathlib import Path\n'
            'Path(os.environ["HOME"], "wal-args.json").write_text(json.dumps(sys.argv[1:]))\n'
            'print("raw-wal-output")\n', encoding='utf-8')
        config = self.home / 'config/dots'
        hook = config / 'hooks/theme-set.d/10-probe.ps1'
        hook.parent.mkdir(parents=True)
        marker = self.home / 'plugin-generation'
        hook.write_text("[IO.File]::WriteAllText((Join-Path $env:HOME 'plugin-generation'), $env:DOTS_THEME_DIR)")
        state = self.home / 'state/dots'
        active = state / 'current/theme'
        requested = os.environ.get('DOTS_TEST_POWERSHELL')
        engines = {name: shutil.which(name) for name in ([requested] if requested else ('powershell', 'pwsh'))}
        if requested:
            self.assertTrue(engines[requested], 'requested PowerShell engine unavailable: ' + requested)
        primary = next((engine for engine in engines.values() if engine), None)
        if not primary:
            self.skipTest('PowerShell unavailable')

        def invoke(engine, *args, expected=0):
            result = subprocess.run([engine, '-NoProfile', '-NonInteractive', '-ExecutionPolicy',
                                     'Bypass', '-File', str(self.repo / 'bin/dots.ps1'), *args],
                                    cwd=self.repo, env=env, capture_output=True, text=True,
                                    encoding='utf-8', timeout=60)
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
            return result

        invoke(primary, 'theme', 'set', 'nord')
        generation = active.resolve(strict=True)
        invoke(primary, 'theme', 'plugins', 'enable', 'probe')
        invoke(primary, 'theme', 'plugins', 'enable', 'pywal')
        for name, engine in engines.items():
            with self.subTest(engine=name):
                if not engine:
                    self.skipTest(name + ' unavailable')
                result = invoke(engine, 'theme', 'refresh', '--verbose')
                self.assertIn('Theme unchanged: nord', result.stdout)
                self.assertEqual(active.resolve(strict=True), generation)
                self.assertEqual(Path(marker.read_text(encoding='utf-8')), generation)
                args = json.loads(wal_args.read_text())
                self.assertEqual(args[:-1], ['-n', '-q', '-s', '-t', '-e', '-f'])
                self.assertTrue(Path(args[-1]).samefile(generation / 'pywal.json'))
                self.assertNotIn('raw-wal-output', result.stdout + result.stderr)
                marker.unlink()
                wal_args.unlink()

        foreign = self.home / 'foreign' / generation.name
        shutil.copytree(generation, foreign)
        active.unlink()
        active.symlink_to(foreign, target_is_directory=True)
        result = invoke(primary, 'theme', 'plugins', 'run', expected=1)
        self.assertIn('invalid published theme pointer', result.stderr)
        self.assertFalse(marker.exists())
        self.assertFalse(wal_args.exists())

    def test_native_empty_legacy_commands_upgrade_even_with_same_fingerprint(self):
        import hashlib
        from types import SimpleNamespace
        sys.path.insert(0, str(LIB / 'themes'))
        import theme_cli
        themes = SimpleNamespace(state=self.home/'state/dots', families=lambda: {}, ids=lambda: [])
        with patch.dict(os.environ, self.env, clear=True):
            theme_cli.commands_refresh(themes)
            pointer = themes.state/'themes/commands/current'
            old = pointer.resolve()
            # Empty v1 generations used the same hash but lacked a map.
            (old/'map.tsv').unlink()
            (old/'names').write_text('\n')
            manifest = {str(p.relative_to(old)): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in old.rglob('*') if p.is_file() and p.name != 'manifest.json'}
            (old/'manifest.json').write_text(json.dumps(manifest))
            theme_cli.commands_refresh(themes)
            self.assertNotEqual(pointer.resolve(), old)
            self.assertEqual((pointer/'map.tsv').read_text(), '')
            current = pointer.resolve()
            theme_cli.commands_refresh(themes)
            self.assertEqual(pointer.resolve(), current)

    def test_native_publication_undo_idempotence_and_drift(self):
        sys.path.insert(0, str(LIB / 'themes'))
        from palette_native import Themes
        import theme_cli
        from transactions import Store
        eza = self.home / 'eza ü/theme.yml'
        eza.parent.mkdir(); eza.write_text('original eza theme\n')
        self.env['EZA_CONFIG_DIR'] = str(eza.parent)
        with patch.dict(os.environ, dict(self.env, DOTS=str(ROOT)), clear=True), patch.object(theme_cli, 'reload_apps') as reload:
            themes = Themes()
            identity = 'catppuccin-mocha'
            theme_cli.publication(themes, identity, dry=True)
            self.assertFalse(themes.state.exists())
            first = theme_cli.publication(themes, identity)
            palette = themes.load(identity)
            snapshot = (themes.state / 'current/theme/shell.tsv').read_text()
            for name in ('foreground', 'background', 'lighter_background'):
                self.assertIn(name + '\thex\t' + palette['colors'][name] + '\n', snapshot)
                self.assertIn("'" + name + "' = @{", theme_cli.shell_init(palette, 'powershell'))
            self.assertTrue(eza.is_symlink())
            self.assertIn('colourful: true', eza.read_text())
            records = Store(themes.state).records()
            self.assertEqual(len(records), 1)
            self.assertEqual(theme_cli.publication(themes, identity), first)
            self.assertEqual(len(Store(themes.state).records()), 1)
            reload.assert_called_once()
            wrapper = themes.state / 'themes/commands/current/bin/catppuccin.ps1'
            original = wrapper.read_bytes()
            wrapper.write_text('changed')
            with self.assertRaisesRegex(ValueError, 'drift'):
                theme_cli.publication(themes, identity)
            wrapper.write_bytes(original)
            store = Store(themes.state)
            operations, guards, _ = store.inverse(records[0]['id'])
            store.apply('test-undo', operations, guards, retain=True)
            self.assertFalse((themes.state / 'current/theme').exists())
            self.assertEqual(eza.read_text(), 'original eza theme\n')
            self.assertFalse(eza.is_symlink())

    def test_native_publication_rolls_back_after_live_replacement(self):
        sys.path.insert(0, str(LIB / 'themes'))
        import theme_cli
        from palette_native import Themes
        from transactions import Store
        eza = self.home / 'eza/theme.yml'
        eza.parent.mkdir(); eza.write_text('original eza theme\n')
        self.env['EZA_CONFIG_DIR'] = str(eza.parent)
        save = Store.save
        injected = []
        def fail_after_generation(store, doc):
            save(store, doc)
            if doc['status'] == 'applying' and eza.is_symlink() and not injected:
                injected.append(True)
                raise OSError('fixture interruption after replacement')
        with patch.dict(os.environ, dict(self.env, DOTS=str(ROOT)), clear=True), patch.object(theme_cli, 'reload_apps'):
            themes = Themes()
            with patch.object(Store, 'save', fail_after_generation), self.assertRaisesRegex(OSError, 'fixture interruption'):
                theme_cli.publication(themes, 'catppuccin-mocha')
            self.assertTrue(injected)
            self.assertEqual(eza.read_text(), 'original eza theme\n')
            self.assertFalse(eza.is_symlink())
            self.assertFalse((themes.state / 'current/theme').exists())
            self.assertFalse((themes.state / 'themes/current').exists())
            self.assertTrue(all(r['status'] == 'rolled-back' for r in Store(themes.state).records()))
            theme_cli.publication(themes, 'catppuccin-mocha')
            self.assertTrue((themes.state / 'current/theme').is_symlink())

    def test_native_environment_and_palette_completion(self):
        shutil.copytree(ROOT / 'themes/catppuccin', self.repo / 'themes/catppuccin')
        for flavor in ('mocha', 'latte', 'frappe', 'macchiato'):
            shutil.copytree(ROOT / ('themes/catppuccin-' + flavor), self.repo / ('themes/catppuccin-' + flavor))
        self.assertIn('candidate\tmocha\t', self.command('__complete','theme','catppuccin','--flavor','').stdout)
        self.assertIn('candidate\tred\t', self.command('__complete','theme','catppuccin','mocha','--color','').stdout)
        self.assertIn('candidate\tansi-24bit\t', self.command('__complete','theme','color','red','').stdout)
        native = json.loads(self.command('env', '--json').stdout)
        if shutil.which('bash') and os.name != 'nt':
            result = subprocess.run(['bash',str(self.repo / 'bin/dots-env'),'--json'],env=self.env,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(native,json.loads(result.stdout))
        result = self.command('--color=always','theme','catppuccin','mocha','red','hex')
        self.assertEqual(result.stdout.strip(), '#f38ba8')
        self.assertNotIn('\x1b', result.stdout)

    def test_native_setup_inspection_is_read_only(self):
        env = dict(self.env, DOTS=str(ROOT))
        result = subprocess.run([sys.executable, '-B', str(LIB / 'themes/setup.py'), 'inspect'],
                                env=env, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertEqual(len(result.stdout.split(b'\0')), 5)
        result = subprocess.run([sys.executable, '-B', str(LIB / 'themes/setup.py'), 'inspect-wt'],
                                env=env, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        scheme = json.loads(result.stdout.split(b'\0')[4])
        self.assertEqual(scheme['name'], 'Dots')
        self.assertRegex(scheme['background'], '^#[0-9a-fA-F]{6}$')
        theme = json.loads(result.stdout.split(b'\0')[5])
        self.assertEqual(theme['name'], 'dots')
        self.assertEqual(theme['tab']['background'], 'terminalBackground')
        self.assertFalse(list(self.home.iterdir()))

    def test_native_setup_preparation_flushes_without_publication(self):
        env = dict(self.env, DOTS=str(ROOT))
        command = [sys.executable, '-B', str(LIB / 'themes/setup.py')]
        inspection = subprocess.run([*command, 'inspect'], env=env, capture_output=True, timeout=30)
        self.assertEqual(inspection.returncode, 0, inspection.stderr.decode())
        fingerprint = inspection.stdout.decode().split('\0')[1]
        prepared = subprocess.run([*command, 'prepare', fingerprint], env=env,
                                  capture_output=True, timeout=60)
        self.assertEqual(prepared.returncode, 0, prepared.stderr.decode())
        generation = Path(prepared.stdout.decode().split('\0')[0])
        state = self.home / 'state/dots'
        self.assertEqual(generation.parent, state / 'themes/generations')
        self.assertEqual((generation / 'status').read_bytes(), b'committed\n')
        self.assertTrue((generation / 'palette.json').is_file())
        for name in ('themes/current', 'current/theme', 'themes/commands/current'):
            self.assertFalse(os.path.lexists(state / name), name)

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable')
    def test_native_theme_source_lifecycle_preserves_local_changes(self):
        sys.path.insert(0, str(LIB / 'themes'))
        from palette_native import Themes
        from theme_source import source_operation
        from transactions import Store
        source = self.base / 'upstream theme'
        source.mkdir()
        shutil.copyfile(ROOT / 'themes/catppuccin-mocha/colors.toml', source / 'colors.toml')
        env = dict(self.env, DOTS_TEST_LOCAL_GIT='always',
                   GIT_AUTHOR_NAME='Fixture', GIT_AUTHOR_EMAIL='fixture@example.invalid',
                   GIT_COMMITTER_NAME='Fixture', GIT_COMMITTER_EMAIL='fixture@example.invalid')
        def git(*args):
            result = subprocess.run(['git', '-C', str(source), *args], env=env,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
        git('init', '--quiet'); git('add', '.'); git('commit', '--quiet', '-m', 'fixture')
        with patch.dict(os.environ, env, clear=True):
            themes = Themes()
            source_operation(themes, 'install', [str(source), '--name', 'fixture-import'])
            target = themes.user / 'fixture-import'
            self.assertEqual(themes.load('fixture-import')['id'], 'fixture-import')
            self.assertFalse((themes.state / 'current/theme').exists())
            (source / 'README.md').write_text('upstream update\n')
            git('add', '.'); git('commit', '--quiet', '-m', 'update')
            source_operation(themes, 'update', ['fixture-import'])
            self.assertEqual((target / 'README.md').read_text(), 'upstream update\n')
            (target / 'README.md').write_text('local edit\n')
            for action in ('update', 'remove'):
                with self.assertRaisesRegex(ValueError, 'local changes'):
                    source_operation(themes, action, ['fixture-import'])
            (target / 'README.md').write_text('upstream update\n')
            source_operation(themes, 'remove', ['fixture-import'])
            self.assertFalse(target.exists())
            self.assertEqual(len(Store(themes.state).records()), 3)

    def assert_read_only_home(self):
        # PowerShell's runtime can write its startup profile even with -NoProfile.
        # Permit only its known files and ancestors, never arbitrary cache writes.
        roots = [self.home / name for name in ('cache/powershell',
                 'Local/Microsoft/Windows/PowerShell', 'Local/Microsoft/PowerShell',
                 'AppData/Local/Microsoft/Windows/PowerShell',
                 'AppData/Local/Microsoft/PowerShell')]
        # Native engines also create these empty known-folder roots from
        # USERPROFILE, independently of APPDATA/LOCALAPPDATA overrides.
        empty_roots = {self.home / 'AppData/Roaming'}
        for path in self.home.rglob('*'):
            self.assertFalse(path.is_symlink(), str(path))
            if path.is_dir():
                self.assertTrue(path in empty_roots or
                                any(path == root or path in root.parents for root in roots), str(path))
            else:
                self.assertIn(path.parent, roots, str(path))
                self.assertRegex(path.name, r'^StartupProfileData-(?:NonInteractive|Interactive)$')
        for path in (self.base / 'powershell-cache').iterdir():
            self.assertFalse(path.is_symlink(), str(path))
            self.assertTrue(path.is_file(), str(path))
            self.assertRegex(path.name, r'^ModuleAnalysisCache(?:-[0-9a-fA-F]+)?$')

    def test_read_only_home_rejects_unrelated_cache_writes(self):
        startup = self.home / 'cache/powershell/StartupProfileData-NonInteractive'
        startup.parent.mkdir(parents=True)
        startup.write_bytes(b'engine fixture')
        self.assert_read_only_home()
        unexpected = startup.parent / 'dots'
        unexpected.mkdir()
        with self.assertRaises(AssertionError):
            self.assert_read_only_home()
        unexpected.rmdir()
        unexpected = self.home / 'state'
        unexpected.mkdir()
        with self.assertRaises(AssertionError):
            self.assert_read_only_home()

    def test_native_standalone_fonts_help(self):
        requested = os.environ.get('DOTS_TEST_POWERSHELL')
        names = [requested] if requested else (['powershell', 'pwsh'] if os.name == 'nt' else ['pwsh'])
        engines = [engine for name in names if (engine := shutil.which(name))]
        if not engines:
            self.skipTest('requested native PowerShell unavailable')
        for engine in engines:
            for arguments in (['--help'], ['install', '--help']):
                with self.subTest(engine=engine, arguments=arguments):
                    result = subprocess.run([engine, '-NoLogo', '-NoProfile', '-File',
                        str(self.repo / 'bin/fonts.ps1'), *arguments], env=self.env,
                        capture_output=True, text=True, encoding='utf-8', timeout=30)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertFalse(result.stderr)
                    self.assertIn('fonts', result.stdout)
        self.assertFalse((self.home / 'state/dots').exists())

    def test_native_powershell_engines(self):
        requested = os.environ.get('DOTS_TEST_POWERSHELL')
        names = [requested] if requested else (['powershell','pwsh'] if os.name == 'nt' else ['pwsh'])
        engines = [shutil.which(name) for name in names]
        if requested and not all(engines): self.fail('required PowerShell engine unavailable: ' + requested)
        if not any(engines): self.skipTest('PowerShell unavailable; native acceptance remains pending')
        for engine in filter(None,engines):
            with self.subTest(engine=engine):
                code = "$files = @(Get-ChildItem -LiteralPath $env:DOTS -Recurse -Filter '*.ps1'); "
                code += "$files += @(Get-Item -LiteralPath (Join-Path $env:DOTS 'lib/dots/completion/powershell')); "
                code += "foreach ($file in $files) { $tokens = $null; $errors = $null; "
                code += "[void][System.Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$tokens, [ref]$errors); "
                code += "if ($errors.Count) { $errors | Out-String | Write-Error; exit 1 } }"
                result = subprocess.run([engine, '-NoLogo', '-NoProfile', '-EncodedCommand',
                                         base64.b64encode(code.encode('utf-16-le')).decode()],
                                        env=self.env, capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                for args in (['--help'],['files','list','--json'],['files','link','dots:example','--dry-run','--json'],['files','repair','--dry-run','--json'],['completion','powershell']):
                    result=subprocess.run([engine,'-NoLogo','-NoProfile','-File',str(self.repo/'bin/dots.ps1'),*args],env=self.env,capture_output=True,text=True,timeout=30)
                    self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                    if '--json' in args: json.loads(result.stdout)
                self.assert_read_only_home()
                probe = self.repo / 'local/bin/dots-probe.ps1'
                probe.parent.mkdir(parents=True, exist_ok=True)
                probe.write_text('# dots:summary=Literal argument fixture\n[Console]::WriteLine((ConvertTo-Json -InputObject @($args) -Compress))\nexit 7\n', encoding='utf-8')
                cases = [[], [''], ['one'], ['-leading-dash'],
                         ['', 'a "quoted" value', "single'quote", 'ü', '$(throw 1)', 'a&b|c;d', 'C:\\a b\\', '--', '-dash']]
                code = "$values = ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:DOTS_NATIVE_TEST_VALUES))); if ($null -eq $values) { $values = @() } else { $values = [string[]]$values }; & $env:DOTS_NATIVE_TEST_ADAPTER probe @values; exit $LASTEXITCODE"
                for values in cases:
                    env = dict(self.env, DOTS_NATIVE_TEST_VALUES=base64.b64encode(json.dumps(values).encode()).decode(),
                               DOTS_NATIVE_TEST_ADAPTER=str(self.repo / 'bin/dots.ps1'))
                    result = subprocess.run([engine, '-NoLogo', '-NoProfile', '-EncodedCommand', base64.b64encode(code.encode('utf-16-le')).decode()],
                                            env=env, capture_output=True, encoding='utf-8', timeout=30)
                    self.assertEqual(result.returncode, 7, result.stdout + result.stderr)
                    self.assertEqual(json.loads(result.stdout), values)


if __name__ == '__main__': unittest.main()
