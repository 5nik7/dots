"""Named profile acceptance on native Windows and POSIX in isolated user roots."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_profile_config as fixtures
from profile_config import directory as resource_directory
from profile_environment import Model
from profile_manage import Plan
from profile_overrides import directory, selector, split
from profiles import resolve
from native_environment import document
from files.file_platform import state_root
from files.transactions import Store, digest

ROOT = fixtures.ROOT


class Overrides(unittest.TestCase):
    def setUp(self):
        fixtures.ProfileConfig.setUp(self)
        self.env.pop('DOTS_PROFILE_OVERRIDE', None)
        environ = patch.dict(os.environ, self.env, clear=True)
        environ.start()
        self.addCleanup(environ.stop)
        self.identity = self.platform + '@work'
        self.override = directory(self.root, self.identity)
        self.selector = selector(self.root, self.platform)
        for file in ROOT.glob('bin/dots-profile*'):
            shutil.copy2(file, self.root/'bin'/file.name)
        sources = self.root/'.dots/sources.json'
        sources.write_text(json.dumps(dict(json.loads(sources.read_text()), schema=2)))
        (self.root/'.dots/files.json').write_text(json.dumps(dict(schema=3, resources=[], renames={})))
        for path in self.root.glob('profiles/*/profile.json'):
            mapping = {k:v for k,v in self.resource.items() if k != 'platforms'}
            mapping['source'] = '${DOTS}/config/app'
            row = dict(schema=1, id=path.parent.name, files=[mapping],
                       environment={'EXAMPLE': 'base'}, settings={'DOTS_INIT_ALIASES': '1'})
            path.write_text(json.dumps(row))
        self.before = digest(self.path)

    def command(self, *args, code=0, env=None, bash=False):
        prefix = [shutil.which('bash'), str(self.root/'bin/dots')] if bash else [sys.executable, '-B', str(self.root/'lib/dots/cli.py')]
        result = subprocess.run([*prefix, *args], env=env or self.env, capture_output=True, text=True,
                                encoding='utf-8', timeout=45, stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout

    def run_json(self, *args, **options):
        return json.loads(self.command(*args, '--json', **options))

    def create(self):
        return self.run_json('profile', 'create', self.identity, '--description', 'Team café', '--yes')

    def activate(self):
        return self.run_json('profile', 'activate', self.identity, '--yes')

    def test_lifecycle_precedence_and_structure(self):
        preview = self.run_json('profile','create',self.identity,'--dry-run')
        self.assertEqual(preview['status'],'preview')
        self.assertFalse(self.override.exists())
        self.assertFalse(state_root().exists())
        self.assertEqual(self.create()['status'], 'complete')
        self.assertFalse(self.selector.exists())
        self.assertEqual(self.run_json('profile','show',self.identity)['override_layer']['description'], 'Team café')
        self.assertEqual(self.run_json('profile','edit',self.identity,'--description','Team','--yes')['status'],'complete')
        self.assertEqual(self.run_json('profile','edit',self.identity,'--description','Team','--yes')['status'],'unchanged')
        for key, value in [('DOTS_INIT_ALIASES','0'),('environment.EXAMPLE','${PROFILECONFIGS}/named')]:
            self.run_json('config','set',key,value,'--profile',self.identity)
        self.assertEqual(self.command('config','get','DOTS_INIT_ALIASES').strip(),'1')
        self.assertEqual(self.command('config','get','DOTS_INIT_ALIASES','--profile',self.identity).strip(),'0')
        before = document(self.root, self.env)
        self.assertEqual(self.run_json('profile','activate',self.identity,'--dry-run')['status'],'preview')
        self.assertFalse(self.selector.exists())
        self.assertTrue(self.activate()['reload_required'])
        self.assertEqual(self.activate()['status'], 'unchanged')
        self.assertEqual(self.selector.read_text().strip(), self.identity)
        self.assertEqual(self.command('config','get','DOTS_INIT_ALIASES').strip(),'0')
        self.assertEqual(self.command('config','get','DOTS_INIT_ALIASES','--profile',self.platform).strip(),'1')
        after = document(self.root, self.env)
        self.assertEqual(after['exports']['DOTS_PROFILE_OVERRIDE'], self.identity)
        self.assertEqual(after['exports']['EXAMPLE'], str(self.path.parent/'config')+'/named')
        self.assertEqual(document(self.root, dict(self.env, EXAMPLE='user'))['exports']['EXAMPLE'], 'user')
        self.assertEqual(after['maps'],before['maps'])
        for key in ('PROFILE','PROFILEBIN','PATH','DOTS_PROFILE','DOTS_PROFILE_BIN_PATHS','DOTS_PROFILE_PATHS','DOTS_PROFILE_LAYERS'):
            self.assertEqual(after['exports'][key],before['exports'][key], key)
        self.assertEqual(resource_directory(self.root), self.path.parent)
        self.assertEqual(digest(self.path),self.before)
        shown = self.run_json('profile','show')
        self.assertEqual((shown['current'],shown['override']), (self.platform,self.identity))
        self.assertTrue(shown['reload_required'])
        self.assertFalse(self.run_json('profile','show',env=dict(self.env,DOTS_PROFILE_OVERRIDE=self.identity))['reload_required'])
        self.assertEqual(self.run_json('profile','layers')['rows'][-1]['id'],self.identity)
        self.assertTrue(any(r['id']==self.identity for r in self.run_json('profile','list','--active')['profiles']))
        self.assertEqual(self.run_json('profile','check')['checks'][0]['status'],'passed')
        self.assertEqual(self.run_json('profile','deactivate','--yes')['status'],'complete')
        self.assertFalse(self.selector.exists())
        self.assertEqual(self.run_json('profile','deactivate','--yes')['status'],'unchanged')
        self.assertIn('DOTS_PROFILE_OVERRIDE',document(self.root,dict(self.env,DOTS_PROFILE_OVERRIDE=self.identity))['unset'])
        self.assertEqual(self.command('config','get','DOTS_INIT_ALIASES').strip(),'1')

    def test_edit_mapping_in_named_scope_and_rename(self):
        self.create()
        self.run_json('files','edit','dots:app','--profile',self.identity,'--target','${CONFIG}/other','--yes')
        self.assertEqual(digest(self.path), self.before)
        row = self.run_json('profile','files',self.identity)['rows'][0]
        self.assertEqual((row['layer'],row['target']), (self.identity, '${CONFIG}/other'))
        self.assertEqual(self.run_json('profile','files')['rows'][0]['target'],'${CONFIG}/app')
        self.activate()
        self.run_json('files','edit','dots:app','--id','renamed','--yes')
        self.assertEqual(self.run_json('profile','files')['rows'][0]['id'],'dots:renamed')
        self.assertEqual(self.run_json('profile','files',self.platform)['rows'][0]['id'],'dots:renamed')

    def test_malformed_names_stale_selection_and_safety(self):
        for name in ('windows','windows@','linux/example@work','windows@../escape','wsl@con','linux@a.b','termux@a/b','windows@Work','linux@'+'a'*49):
            with self.subTest(name=name), self.assertRaises(ValueError): split(name)
        self.create()
        with self.assertRaises(ValueError): Plan(self.root,'create',self.identity)
        with self.assertRaises(ValueError): Plan(self.root,'edit',self.identity,'line\nbreak')
        other = 'linux' if self.platform != 'linux' else 'windows'
        Plan(self.root,'create',other+'@away').apply()
        with self.assertRaisesRegex(ValueError,'detected platform'): Plan(self.root,'activate',other+'@away')
        for key in ('environment.API_TOKEN','environment.DOTS_PROFILE_OVERRIDE','environment.DOTFONTS','profile.alias'):
            self.command('config','set',key,'bad','--profile',self.identity,code=1)
        self.activate()
        self.assertIsNone(resolve(self.root/'elsewhere').get('override'))
        (self.override/'profile.json').unlink()
        with self.assertRaisesRegex(ValueError,'stale selection'): resolve(self.root)
        self.run_json('profile','deactivate','--yes')
        self.assertFalse(self.selector.exists())

    def test_invalid_selector_recovery_and_protected_inputs(self):
        from files.catalog import Catalog
        self.create()
        self.selector.parent.mkdir(parents=True)
        self.selector.write_text('../invalid')
        with self.assertRaisesRegex(ValueError, 'invalid profile selector'): resolve(self.root)
        self.run_json('profile', 'deactivate', '--yes')
        self.assertFalse(self.selector.exists())
        catalog = Catalog(self.root, self.platform)
        for path in ('${PROFILE}/.overrides/work/profile.json', '${DOTS}/profiles/'+self.platform+'/.overrides/work'):
            with self.assertRaises(ValueError): catalog.resolve_source(path)
        link = self.path.parent/'alias'
        link.symlink_to(self.override, target_is_directory=True)
        with self.assertRaises(ValueError): catalog.resolve_source('${PROFILE}/alias/profile.json')
        sibling = self.path.parent/'.overrides'/'other'
        sibling.symlink_to(self.override, target_is_directory=True)
        with self.assertRaises(ValueError): Plan(self.root,'edit',self.platform+'@other','new')

    def test_guard_drift_undo_and_rollback(self):
        import files.transactions as transactions
        original = os.rename
        def fail(source, destination):
            if Path(destination) == self.override/'profile.json' and '.dots-new-' in str(source):
                raise OSError('interrupted second publication')
            return original(source, destination)
        with patch.object(transactions.os,'rename',side_effect=fail), self.assertRaises(OSError):
            Plan(self.root,'create',self.identity).apply()
        self.assertFalse((self.override/'config.json').exists())
        self.assertEqual(Store(state_root()).records()[-1]['status'],'rolled-back')
        self.create()
        plan = Plan(self.root, 'activate', self.identity)
        config = self.override/'config.json'
        config.write_text(config.read_text()+'\n')
        with self.assertRaisesRegex(ValueError,'changed after preview'): plan.apply()
        self.assertFalse(self.selector.exists())
        entry = self.activate()
        store=Store(state_root())
        ops, guards, catalogs = store.inverse(entry['transaction'])
        store.apply('undo',ops,guards,retain=True,catalogs=catalogs)
        self.assertFalse(self.selector.exists())
        entry = self.activate()
        self.selector.write_text(self.platform+'@other\n')
        with self.assertRaisesRegex(ValueError,'drift'): store.inverse(entry['transaction'])

    def test_completion_and_bash_adapter(self):
        self.create()
        for parts in [('profile','activate'),('profile','edit'),('config','set','--profile'),('files','edit','--profile')]:
            with self.subTest(parts=parts):
                self.assertIn(self.identity,self.command('__complete',*parts,self.platform+'@'))
        if os.name == 'posix':
            self.assertEqual(self.run_json('profile','activate',self.identity,'--yes',bash=True)['status'],'complete')
            self.assertEqual(self.run_json('profile','show',bash=True)['override'], self.identity)
            self.assertIn(self.identity,self.command('__complete','bash','3','--','dots','profile','activate',self.platform+'@',bash=True))
            (self.override/'profile.json').unlink()
            self.assertEqual(self.run_json('profile','deactivate','--yes',bash=True)['status'],'complete')
            self.assertFalse(self.selector.exists())

    def test_guided_editor_and_cancellation(self):
        from profile_manage import main
        from menus import dots_argv
        from interaction import SelectionEnded
        self.create()
        before = digest(self.override/'profile.json')
        for field, route in (
                ('Settings and preferences', ['config', 'browse']),
                ('Environment', ['config', 'browse', '--query', 'environment']),
                ('File mappings', ['files', 'edit', '--pick'])):
            with self.subTest(field=field), patch('profile_manage.terminal', return_value=True), \
                    patch('files.picker.choice', side_effect=[self.identity, field]), \
                    patch('menus.run_action', return_value=7) as handoff:
                self.assertEqual(main(['edit', '--pick']), 7)
                handoff.assert_called_once_with(dots_argv([*route, '--profile', self.identity], root=self.root))
        with patch('profile_manage.terminal', return_value=True), \
                patch('files.picker.choice', side_effect=['Back', SelectionEnded(130)]):
            self.assertEqual(main(['edit', self.identity]), 0)
            self.assertEqual(main(['activate', '--pick']), 130)
        with patch('profile_manage.terminal', return_value=True), \
                patch('files.picker.choice', return_value='Description'), \
                patch('builtins.input', return_value='Office'), \
                patch('profile_manage.render'), patch('profile_manage.gum_confirm', return_value=False):
            self.assertEqual(main(['edit', self.identity]), 0)
        self.assertEqual(digest(self.override/'profile.json'), before)
        self.assertFalse(self.selector.exists())

    @unittest.skipUnless(os.name == 'posix' and shutil.which('bash'), 'requires native Bash')
    def test_posix_startup_selection_and_edits(self):
        from public_fixture import copy_public_tree
        for part in ('bash', 'zsh', 'shared'):
            copy_public_tree(ROOT/'shells'/part, self.root/'shells'/part, repo=ROOT, fixture=self.root)
        shutil.copy2(ROOT/'shells/environment.sh', self.root/'shells/environment.sh')
        self.create()
        shells = ['bash'] + (['zsh'] if shutil.which('zsh') else [])

        def probe(example, selected=''):
            for shell in shells:
                args = ['--noprofile', '--norc'] if shell == 'bash' else ['-f']
                script = ('source "$DOTS/lib/dots/shell/init.'+shell+'" || exit 1\n'
                          'printf "%s|%s|%s|%s" "$DOTS_PROFILE" "$DOTS_PROFILE_OVERRIDE" "$EXAMPLE" "$PROFILE"')
                result = subprocess.run([shutil.which(shell), *args, '-c', script], env=dict(self.env,
                    DOTS_PROFILE_OVERRIDE='stale', ZDOTDIR=str(self.home)), cwd=self.home, timeout=30,
                    stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, '|'.join([self.platform, selected, example, str(self.path.parent)]),
                                 shell + ': ' + result.stderr)

        probe('base')
        self.run_json('config', 'set', 'environment.EXAMPLE', 'named', '--profile', self.identity)
        self.activate()
        probe('named', self.identity)
        probe('named', self.identity)
        self.run_json('config', 'set', 'environment.EXAMPLE', 'updated', '--profile', self.identity)
        probe('updated', self.identity)
        self.run_json('profile', 'deactivate', '--yes')
        probe('base')

    def test_native_adapter_invalidates_across_selection_and_edits(self):
        from native_completion import environment
        from native_startup import prepare
        from test_powershell_init import PWSH
        self.create()
        cache = self.home/'cache/dots/startup/environment.ps1'
        self.run_json('config','set','DOTS_INIT_ALIASES','0','--profile',self.identity)
        self.run_json('config','set','environment.EXAMPLE','named','--profile',self.identity)
        def prepare_cache():
            prepare(self.root,'powershell',cache)

        def probe(expected):
            if not PWSH: return
            script = """
$ErrorActionPreference='Stop'
$original = $PROFILE
$ok = . $env:ADAPTER
if ($PROFILE -cne $original) { throw 'Changed PowerShell profile' }
if (-not $ok) { 'miss' } else {
    if (Get-Module Dots) { throw 'Eager module' }
    "$env:DOTS_PROFILE|$env:DOTS_PROFILE_OVERRIDE|$($global:DotsProfileSettings.DOTS_INIT_ALIASES)|$env:EXAMPLE"
}
"""
            env = dict(self.env, ADAPTER=str(cache), PSModuleAnalysisCachePath=str(self.home/'modules.cache'),
                       PSModulePath=str(self.home/'modules'), DOTS_PROFILE_OVERRIDE='stale')
            result = subprocess.run([PWSH,'-NoProfile','-NonInteractive','-Command',script], env=env,
                                    capture_output=True, text=True, timeout=30, cwd=self.home)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout.strip(),expected)

        prepare_cache()
        probe(self.platform+'||1|base')
        self.activate()
        probe('miss')
        prepare_cache()
        probe(self.platform+'|'+self.identity+'|0|named')
        native=environment(self.root,self.env)
        self.assertEqual(native['settings']['values']['DOTS_INIT_ALIASES'],'0')
        self.assertEqual(native['exports']['DOTS_PROFILE_OVERRIDE'],self.identity)
        self.assertNotIn(str(self.override/'shells'),native['shell_paths']['profile_shells'])
        self.run_json('config','unset','DOTS_INIT_ALIASES','--profile',self.identity)
        probe('miss')
        prepare_cache()
        probe(self.platform+'|'+self.identity+'|1|named')
        self.run_json('profile','deactivate','--yes')
        probe('miss')
        prepare_cache()
        probe(self.platform+'||1|base')

    def test_active_guard_and_recreate_after_undo(self):
        def undo(identity):
            store=Store(state_root())
            ops, guards, catalogs=store.inverse(identity)
            return store.apply('undo',ops,guards,retain=True,catalogs=catalogs)
        entry=self.create()
        self.activate()
        with self.assertRaisesRegex(ValueError,'deactivate'): undo(entry['transaction'])
        self.run_json('profile','deactivate','--yes')
        change=self.run_json('config','set','DOTS_INIT_ALIASES','0','--profile',self.identity)
        undo(change['transaction'])
        undo(entry['transaction'])
        self.assertFalse((self.override/'profile.json').exists())
        self.create()
        path=self.override/'profile.json'
        before=json.dumps(json.loads(path.read_text(encoding='utf-8')),ensure_ascii=True).encode()+b'\r\n'
        path.write_bytes(before)
        changed=Plan(self.root,'edit',self.identity,'office').apply()
        undo(changed['id'])
        self.assertEqual(path.read_bytes(),before)

    def test_reserved_keys_alias_collision_and_redaction(self):
        from environment import inspect
        from profile_overrides import definition, FIXED_ENV, verify_selection
        self.create()
        base = dict(schema=1, id=self.identity)
        for key in FIXED_ENV:
            with self.subTest(key=key), self.assertRaises(ValueError):
                definition(self.root,self.identity,dict(base,environment={key:'bad'}))
        self.run_json('config','set','environment.OFFICE','staff','--profile',self.identity)
        self.command('config','set','profile.alias','OFFICE','--profile',self.platform,code=1)
        self.run_json('config','set','profile.alias','PERSONAL','--profile',self.platform)
        self.command('config','set','environment.PERSONAL','bad','--profile',self.identity,code=1)
        self.assertEqual(self.command('config','get','profile.alias','--profile',self.identity).strip(),'PERSONAL')
        self.assertEqual(self.run_json('config','get','profile','--profile',self.identity)['value']['alias'],'PERSONAL')
        self.assertEqual(Path(self.command('config','path','profile.alias','--profile',self.identity).strip()),self.path)
        for key, value in [('PRIMARY','${API_TOKEN}'),('MIDDLE','${PRIMARY}'),('COPIED','${MIDDLE}')]:
            self.run_json('config','set','environment.'+key,value,'--profile',self.identity)
        before = resolve(self.root)
        self.activate()
        with self.assertRaisesRegex(ValueError,'selection changed'): verify_selection(before)
        sentinel='should-never-appear'
        with patch.dict(os.environ, API_TOKEN=sentinel):
            report = inspect(self.root)
            self.assertNotIn(sentinel,json.dumps(report))
            self.assertEqual(report['values']['COPIED']['value'],'[redacted]')
            self.assertEqual(document(self.root)['exports']['COPIED'],sentinel)

    def test_inherits_detected_distro(self):
        from profile_views import selected
        from platform_info import detect
        distro = self.root/'profiles/linux/distros/example'
        distro.mkdir(parents=True)
        (distro/'profile.json').write_text(json.dumps(dict(schema=1,id='linux/example',environment={'EXTRA':'distro'})))
        Plan(self.root, 'create', 'linux@special').apply()
        facts = dict(detect(), platform='linux', distro='example',family=[])
        with patch('profile_views.detect',return_value=facts):
            profile = selected(self.root,'linux@special')
        self.assertEqual(profile['current'],'linux/example')
        self.assertEqual(profile['override_layer']['source_root'],str(distro))
        self.assertEqual(Model(self.root,profile).scalars['PROFILE'],str(distro))
        self.assertEqual(document(self.root, self.env, profile)['exports']['EXTRA'],'distro')


if __name__ == '__main__': unittest.main()
