#!/usr/bin/env python3
"""Preference migration/import acceptance; exclusively owned roots and stores."""
import copy
import json
import os
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch
import test_profile_config as fixtures
from profile_config import context, settings
from config_values import Controls
from config_cli import ControlPlan
from config_transfer import TransferPlan
from style_config import Styles
from transactions import Store
from preference_files import controls


class Preferences(unittest.TestCase):
    def setUp(self):
        fixtures.ProfileConfig.setUp(self)
        shutil.copytree(fixtures.ROOT/'default',self.root/'default')
        # These fixtures exercise older installations after the repository defaults migrate.
        from preference_files import unified_values, partition, encode_style
        from style_config import encode
        directory=self.root/'default'
        path=directory/'config.json'
        document=json.loads(path.read_text())
        if document['schema'] in (2, 3):
            typed, styles=unified_values(document)
            pieces=partition(typed)
            from preference_files import unified_document, stored_styles
            path.write_text(json.dumps({**unified_document(pieces['config.json'], {}), 'layout':'split'}))
            for group, values in styles.items():
                target=directory/(group+'.toml')
                target.write_text(encode_style(target, pieces[target.name], encode(stored_styles(group, values))))
        self.environ=patch.dict(os.environ,self.env,clear=True)
        self.environ.start();self.addCleanup(self.environ.stop)

    def cli(self,*args,**kwargs):
        return fixtures.ProfileConfig.run_config(self,*args,profile_scope=False,native=kwargs.pop('native',os.name=='nt'),**kwargs)

    def legacy_preferences(self):
        doc=json.loads(self.path.read_text())
        doc.update(settings={'DOTS_INIT_COLORS':'0'},apps={'cli':{'logo_gradient':'installer'},'fzf':{'colors':{'prompt':'accent','fg+':'blue'}},'bak':{'store':'~/private backups'},'fonts':{'menu_descriptions':False}},formatting={'apps':{'cli':{'indent':3}}},colors={'apps':{'menu':{'popup':{'border':{'fg':'blue'}}}}})
        doc['environment']={'FOO':'literal'}
        self.path.write_text(json.dumps(doc));return doc

    def test_layout_equivalence_undo_repeat_and_literal_toml(self):
        old=self.legacy_preferences();scope=context(self.root)
        before=Controls(self.root,scope).values
        plan=TransferPlan(self.root,scope,all_profiles=True)
        self.assertFalse((self.home/'state').exists())
        saved=plan.apply('migrate-layout')
        self.assertEqual(Controls(self.root).values,before)
        self.assertEqual(json.loads(self.path.read_text()),{k:v for k,v in old.items() if k not in ('settings','apps','formatting','colors')})
        self.assertEqual(settings(self.root)['DOTS_INIT_COLORS']['value'],'0')
        self.assertEqual(Controls(self.root).resolve('apps.fzf.colors["fg+"]')['value'],'blue')
        self.assertEqual(controls(self.path.parent/'colors.toml')['apps.fzf.colors.prompt'],'accent')
        import tomllib
        for filename in ('colors.toml','icons.toml'):
            path=self.root/'default'/filename;tomllib.loads(path.read_text())
        self.assertEqual(TransferPlan(self.root,context(self.root),all_profiles=True).operations,[])
        store=Store(self.home/'state/dots');ops,guards,catalogs=store.inverse(saved['id'])
        store.apply('undo',ops,guards,retain=True,catalogs=catalogs)
        self.assertEqual(json.loads(self.path.read_text()),old)

    def test_unified_cli_exact_bytes_sparse_scopes_and_repeat(self):
        doc = self.legacy_preferences()
        doc['apps']['fonts']['preview'] = {'enabled': False}
        manifest = self.path.parent/'profile.json'
        manifest.write_bytes(json.dumps(doc, indent=3).replace('\n', '\r\n').encode())
        config = manifest.parent/'config.json'
        config.write_bytes(b'\xef\xbb\xbf{"schema": 1, "apps": {"fzf": {"preview": ""}}}\r\n')
        icons = manifest.parent/'icons.toml'
        icons.write_bytes(b'# personal settings\r\n[status]\r\nok = ""\r\n')
        colors = manifest.parent/'colors.toml'
        typed_key = json.dumps('apps.nvim.highlights["@comment.todo"].bold')
        colors.write_text('[ui.heading]\nfg="blue" # personal selection\n[controls]\n'+typed_key+' = false\n')
        original = {f: f.read_bytes() for f in (manifest, config, icons, colors)}
        preview = json.loads(self.cli('migrate','--layout','unified','--profile',self.platform,'--json').stdout)
        self.assertEqual(preview['status'], 'preview')
        self.assertEqual({f:f.read_bytes() for f in original}, original)
        self.assertFalse((self.home/'state').exists())
        result = json.loads(self.cli('migrate','--layout=unified','--profile',self.platform,'--apply','--yes','--json').stdout)
        stored = json.loads(config.read_text())
        self.assertEqual(stored['schema'], 3)
        self.assertEqual(stored['fzf']['settings']['preview'], '')
        self.assertIs(stored['nvim']['colors']['@comment.todo']['bold'], False)
        self.assertEqual(stored['icons']['status']['ok'], '')
        self.assertNotIn('environment', stored)
        self.assertEqual(json.loads(manifest.read_text())['environment'], doc['environment'])
        self.assertFalse(icons.exists() or colors.exists())
        self.assertEqual(json.loads(self.cli('migrate','--layout','unified','--profile',self.platform,
                                            '--apply','--yes','--json').stdout)['status'], 'unchanged')
        store = Store(self.home/'state/dots')
        ops, guards, catalogs = store.inverse(result['transaction'])
        store.apply('undo', ops, guards, retain=True, catalogs=catalogs)
        self.assertEqual({f:f.read_bytes() for f in original}, original)

    def test_unified_conflicts_stale_plan_and_different_layer_precedence(self):
        from config_migration import UnifiedLayoutPlan
        source = self.path.parent/'icons.toml'
        source.write_text('[navigation]\ncodex="old"\n[applications]\ncodex="new"\n')
        with self.assertRaisesRegex(ValueError, 'conflicting configuration aliases'):
            UnifiedLayoutPlan(self.root,context(self.root))
        before = source.read_bytes()
        blocked = self.cli('migrate','--layout','unified','--all-profiles','--apply','--yes','--json',code=1)
        details = json.loads(blocked.stdout)
        self.assertEqual(details['status'], 'blocked')
        self.assertIn('applications.codex', details['problems'][0]['reason'])
        self.assertEqual(source.read_bytes(),before)
        self.assertFalse((self.home/'state').exists())
        source.write_text('[applications]\ncodex="new"\n')
        shared = UnifiedLayoutPlan(self.root,context(self.root), defaults=True)
        shared.apply()
        plan = UnifiedLayoutPlan(self.root,context(self.root))
        self.assertTrue(plan.operations)
        source.write_text('[applications]\ncodex="changed"\n')
        with self.assertRaises((ValueError, RuntimeError)):
            plan.apply()
        self.assertEqual(json.loads((self.root/'default/config.json').read_text())['schema'],3)
        self.assertFalse((self.path.parent/'config.json').exists())

    def test_unified_mixed_legacy_sidecars_require_review_and_exact_undo_on_failure(self):
        from config_migration import UnifiedLayoutPlan
        from transactions import digest
        import transactions
        self.legacy_preferences()
        path = self.path.parent/'icons.toml'
        path.write_text('# original comment\n[status]\nok="A"\n')
        unified = UnifiedLayoutPlan(self.root, context(self.root))
        originals = {f: digest(f) for f in map(Path, unified.guards)}
        original_rename = transactions.os.rename
        failed = []
        def fail_once(source, dest):
            if Path(dest) == self.path and '.dots-new-' in str(source) and not failed:
                failed.append(True)
                raise OSError('unified publication failure')
            return original_rename(source, dest)
        with patch.object(transactions.os,'rename',side_effect=fail_once):
            with self.assertRaisesRegex(OSError,'unified publication failure'):
                unified.apply()
        self.assertTrue(failed)
        self.assertEqual(originals, {f: digest(f) for f in originals})
        unified.apply()
        path.write_text('# unrelated newer declaration\n[status]\nwaiting="Z"\n')
        with self.assertRaisesRegex(ValueError,'reconciliation'):
            UnifiedLayoutPlan(self.root, context(self.root))

    def test_optional_layout_value_completion_on_both_controllers(self):
        import subprocess
        import sys
        for native in (False, True):
            def choices(*words):
                words = ('config', 'migrate', *words)
                dispatch = ([sys.executable,'-B',str(self.root/'lib/dots/cli.py'),'__complete'] if native else
                            [str(self.root/'bin/dots'),'__complete','bash',str(len(words)),'--','dots'])
                run = subprocess.run([*dispatch,*words], env=self.env,
                                     check=True, text=True, capture_output=True)
                return [line.split('\t')[1] for line in run.stdout.splitlines()]
            self.assertIn('unified', choices('--layout','u'))
            self.assertIn('--layout=unified', choices('--layout=u'))
            self.assertIn('--all-profiles', choices('--layout','--all'))
            self.assertIn('--json', choices('--layout','--all-profiles','--j'))

    def test_mixed_layout_import_both_directions_portable_declarations_only(self):
        target = 'windows' if self.platform != 'windows' else 'linux'
        other = self.root/'profiles'/target
        defaults = self.root/'default/config.json'
        defaults_before = defaults.read_bytes()
        self.legacy_preferences()
        (self.path.parent/'icons.toml').write_text('[applications]\ncodex=""\n')
        (other/'config.json').write_text('{"schema":2,"apps":{"bak":{"settings":{"mode":"copy"}}}}')
        for source, dest in ((self.platform,target),(target,self.platform)):
            with self.subTest(source=source):
                scope = context(self.root,dest)
                initial = TransferPlan(self.root,scope,source=source)
                initial.apply()
                self.assertFalse(Controls(self.root,scope).resolve('apps.fonts.menu_descriptions')['value'])
                self.assertEqual(Styles(self.root,scope).resolve('icons','applications.codex')['value'],'')
                self.assertEqual(TransferPlan(self.root,scope,source=source).operations, [])
                if dest == target:
                    self.assertEqual(settings(self.root,scope),{})
                    document=json.loads((other/'config.json').read_text())
                    self.assertEqual(document['bak']['settings'],{'mode':'copy'})
                    self.assertNotIn('environment',document)
                    self.assertNotIn('settings',document)
                    self.assertEqual(document['codex']['icon'],'')
                    self.assertFalse((other/'icons.toml').exists())
        self.assertEqual(defaults.read_bytes(),defaults_before)

    def test_split_identity_keys_keep_comments_and_translate_only_color_references(self):
        from config_migration import KeyPlan, LayoutReviewError
        directory = self.path.parent
        icons = directory/'icons.toml'
        colors = directory/'colors.toml'
        icons.write_text('# glyphs\n[applications] # category\nnvim="shared" # keep name\n'
                         '[apps.cli.applications]\nnvim=""\n'
                         '[apps.nvim.identity]\nicon="shared" # intermediate\n'
                         '[apps.nvim]\nicon="shared" # canonical\n')
        old = 'colors.icons.applications.nvim.fg'
        new = 'nvim.colors.fg'
        colors.write_text('[icons.applications.nvim]\nfg = "blue"\n[ui.heading]\nfg = "' + old +
                          '" # shared ref\n[controls] # native\n"apps.fzf.colors.fg" = "' + old + ':bold" # attributes\n')
        before = {p:p.read_bytes() for p in (icons,colors)}
        selected = context(self.root)
        KeyPlan(self.root, selected).apply()
        self.assertIn('[nvim]\n# category\nicon="shared" # keep name', icons.read_text())
        self.assertIn('[cli.icons]\nnvim=""', icons.read_text())
        self.assertEqual(icons.read_text().count('[nvim]'), 1)
        self.assertIn('# intermediate', icons.read_text())
        self.assertIn('# canonical', icons.read_text())
        self.assertIn('fg = "' + new + '" # shared ref', colors.read_text())
        self.assertIn('[controls] # native', colors.read_text())
        self.assertIn(new + ':bold" # attributes', colors.read_text())
        self.assertEqual(Styles(self.root, selected).icon('applications.nvim', app='cli'), '')
        self.assertEqual(KeyPlan(self.root, selected).operations, [])
        for path, original in before.items():
            path.write_bytes(original)
        icons.write_text(icons.read_text().replace('"shared" # intermediate', '"unequal" # intermediate'))
        original = icons.read_bytes()
        with self.assertRaises(LayoutReviewError) as blocked:
            KeyPlan(self.root, selected)
        self.assertEqual(blocked.exception.problems[0]['path'], str(icons))
        self.assertIn('apps.nvim.icon', blocked.exception.problems[0]['reason'])
        self.assertEqual(icons.read_bytes(), original)
        self.assertEqual(colors.read_bytes(), before[colors])

    def test_split_diagnostic_sign_fields_merge_and_conflicts_name_both_sources(self):
        from config_migration import KeyPlan, LayoutReviewError
        colors = self.path.parent/'colors.toml'
        icon_key = 'apps.nvim.icon_styles["diagnostics.Error"].fg'
        highlight = 'apps.nvim.highlights.diagnosticsignerror'
        original = ('[controls]\n' + json.dumps(icon_key) + ' = "red" # glyph\n'
                    + json.dumps(highlight + '.fg') + ' = "red" # original highlight\n'
                    + json.dumps(highlight + '.bold') + ' = false\n'
                    + '"apps.nvim.icon_styles" = {} # old placeholder\n')
        colors.write_text(original)
        selected = context(self.root)
        saved = KeyPlan(self.root, selected).apply()
        self.assertEqual(colors.read_text(), '[controls]\n"nvim.colors.DiagnosticSignError.fg" = "red" # glyph\n'
                         '# original highlight\n"nvim.colors.DiagnosticSignError.bold" = false\n'
                         '"nvim.colors" = {} # old placeholder\n')
        self.assertEqual(KeyPlan(self.root, selected).operations, [])
        store = Store(self.home/'state/dots')
        ops, guards, catalogs = store.inverse(saved['id'])
        store.apply('undo', ops, guards, retain=True, catalogs=catalogs)
        self.assertEqual(colors.read_text(), original)
        colors.write_text(original.replace('"red" # glyph', '"blue" # glyph'))
        with self.assertRaises(LayoutReviewError) as blocked:
            KeyPlan(self.root, selected)
        for key in (icon_key, highlight + '.fg'):
            self.assertIn(key, str(blocked.exception))
        self.assertEqual(blocked.exception.problems[0]['path'], str(colors))

    def test_default_explicit_profile_settings_and_typed_colors(self):
        self.cli('set','formatting.cli.indent','5','--no-refresh')
        self.assertEqual(json.loads((self.root/'default/config.json').read_text())['cli']['formatting']['indent'],5)
        self.cli('set','formatting.cli.indent','1','--profile',self.platform,'--no-refresh')
        self.assertEqual(Controls(self.root).resolve('formatting.apps.cli.indent')['value'],1)
        self.cli('set','DOTS_INIT_COLORS','0')
        self.assertEqual(settings(self.root)['DOTS_INIT_COLORS']['source'],str(self.root/'default/config.json'))
        self.cli('set','colors.menu.popup.border.fg','blue','--no-refresh')
        self.assertEqual(controls(self.root/'default/colors.toml')['colors.apps.menu.popup.border.fg'],'blue')
        self.cli('set','nvim.icons["diagnostics.Error"]','雪','--no-refresh')
        self.assertEqual(controls(self.root/'default/icons.toml')['apps.nvim.icons["diagnostics.Error"]'],'雪')
        self.assertNotIn('apps',json.loads(self.path.read_text()))
        self.assertEqual(self.cli('get','colors.menu.popup.border.fg').stdout,'blue\n')
        self.cli('unset','colors.menu.popup.border.fg','--no-refresh')
        self.assertIsNone(controls(self.root/'default/colors.toml')['colors.apps.menu.popup.border.fg'])

    def test_import_merge_exclusions_and_idempotence(self):
        self.legacy_preferences()
        (self.path.parent/'colors.toml').write_text('[ui.heading]\nfg="yellow"\n')
        target='windows' if self.platform!='windows' else 'linux'
        p=self.root/'profiles'/target/'config.json'
        p.write_text(json.dumps({'schema':1,'apps':{'cli':{'logo_gradient':'classic'},'bak':{'mode':'copy'}},'formatting':{'apps':{'cli':{'label_gap':4}}}}))
        before=json.loads((p.parent/'profile.json').read_text())
        self.cli('migrate','--keys','--all-profiles','--apply','--yes','--json')
        self.cli('import',self.platform,'--profile',target,'--json',native=True)
        result=json.loads(self.cli('import',self.platform,'--profile',target,'--apply','--yes','--json').stdout)
        self.assertEqual(result['status'],'complete')
        c=Controls(self.root,context(self.root,target))
        self.assertEqual(c.resolve('apps.cli.logo_gradient')['value'],'installer')
        self.assertEqual(c.resolve('apps.bak.mode')['value'],'copy')
        self.assertFalse(c.resolve('apps.fonts.menu_descriptions')['value'])
        self.assertEqual(c.resolve('apps.bak.store')['value'],'~/.bakstore')
        self.assertEqual(c.resolve('formatting.apps.cli.label_gap')['value'],4)
        self.assertEqual(settings(self.root,context(self.root,target)),{})
        after=json.loads((p.parent/'profile.json').read_text())
        self.assertEqual({k:v for k,v in before.items() if k!='settings'},after)
        self.assertEqual(TransferPlan(self.root,context(self.root,target),source=self.platform).operations,[])

    def test_check_validates_separated_shell_settings(self):
        self.cli('check','--json')
        path=self.path.parent/'config.json'
        path.write_text(json.dumps({'schema':1,'settings':{'DOTS_INIT_COLORS':'invalid'}}))
        failed=self.cli('check','--json',code=1)
        self.assertIn('invalid Dots setting: DOTS_INIT_COLORS',failed.stderr)
        self.assertFalse((self.home/'state').exists())

    def test_stale_plan_refuses_and_promotion_preserves_effective_appearance(self):
        old=self.legacy_preferences();scope=context(self.root)
        plan=TransferPlan(self.root,scope,all_profiles=True)
        self.path.write_text(self.path.read_text()+'\n')
        with self.assertRaises((ValueError,RuntimeError)):plan.apply()
        self.assertEqual(json.loads(self.path.read_text()),old)
        before=Controls(self.root).values
        plan=TransferPlan(self.root,context(self.root),source=self.platform,defaults=True,promote=True)
        plan.apply('promote')
        self.assertEqual(Controls(self.root).values,before)
        self.assertEqual(Controls(self.root).resolve('apps.cli.logo_gradient')['source'],str(self.root/'default/config.json'))
        self.assertEqual(Controls(self.root).resolve('apps.bak.store')['value'],'~/private backups')
        self.assertEqual(settings(self.root)['DOTS_INIT_COLORS']['value'],'0')

    def test_failed_layout_publication_rolls_back_every_preference_file(self):
        from transactions import digest
        import transactions
        self.legacy_preferences()
        before=Controls(self.root).values
        plan=TransferPlan(self.root,context(self.root),all_profiles=True)
        originals={path:digest(Path(path)) for path in plan.guards}
        rename=transactions.os.rename;failed=[]
        def fail(source,destination):
            if Path(destination)==self.path and '.dots-new-' in str(source) and not failed:
                # Inject after earlier preference files have been published.
                failed.append(True)
                raise OSError('injected preference publication failure')
            return rename(source,destination)
        with patch.object(transactions.os,'rename',side_effect=fail):
            with self.assertRaisesRegex(OSError,'injected preference'):plan.apply('migrate-layout')
        self.assertTrue(failed)
        self.assertEqual({path:digest(Path(path)) for path in originals},originals)
        self.assertEqual(Controls(self.root).values,before)


    def test_import_review_cancel_and_source_validation(self):
        from config_transfer import review
        from config_menu import select
        self.legacy_preferences()
        target='windows' if self.platform!='windows' else 'linux'
        plan=TransferPlan(self.root,context(self.root,target),source=self.platform)
        with patch('config_menu.select',return_value='cancel') as choose:
            self.assertFalse(review(plan))
            self.assertEqual(choose.call_args.args[1],[('cancel','Cancel'),('save','Save')])
        self.assertFalse((self.home/'state').exists())
        invalid=self.path.parent/'config.json'
        invalid.write_text(json.dumps({'schema':1,'formatting':{'apps':{'unknown':{'indent':2}}}}))
        with self.assertRaises(ValueError):TransferPlan(self.root,context(self.root,target),source=self.platform)


    def test_browser_destinations_and_style_write_preserves_typed(self):
        from config_menu import Inventory,Draft
        self.cli('migrate','--layout','--all-profiles','--apply','--yes','--json')
        inventory=Inventory(self.root,'defaults',no_refresh=True)
        self.assertEqual(inventory.find('colors.menu.popup.border.fg').destination,str(self.root/'default/colors.toml'))
        draft=Draft(inventory,inventory.find('settings.DOTS_INIT_COLORS')).prepare('0')
        draft.plan.apply('set')
        self.assertEqual(settings(self.root)['DOTS_INIT_COLORS']['value'],'0')
        typed=controls(self.root/'default/colors.toml')
        self.cli('set','colors.ui.heading.fg','green','--no-refresh')
        self.assertEqual(controls(self.root/'default/colors.toml'),typed)


if __name__=='__main__':unittest.main()
