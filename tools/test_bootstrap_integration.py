"""Bootstrap receipt/backup integration, wholly within disposable roots."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import test_installation as fixture
from install import Installation
from backup_catalog import BackupPlan


class BootstrapIntegration(unittest.TestCase):
    setUp = fixture.InstallationTests.setUp
    write = fixture.InstallationTests.write
    receipt = fixture.InstallationTests.receipt

    def test_drift_backup_first_baseline_and_uninstall(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text('original')
        with patch.dict(os.environ, self.env):
            first = Installation(self.repo); first.plan_install(['files']); first.apply('install')
            baseline = self.receipt()['entries'][str(self.target)]['backup_id']
            self.target.unlink(); self.target.write_text('edited')
            second = Installation(self.repo); second.plan_install(['files'])
            self.assertFalse(second.blocked)
            second.apply('install')
            backups = BackupPlan()
            self.assertEqual(len(backups.records()), 2)
            self.assertEqual(self.receipt()['entries'][str(self.target)]['backup_id'], baseline)
            with self.assertRaisesRegex(ValueError, 'required for uninstall'): backups.delete([baseline])
            repeat = Installation(self.repo); repeat.plan_install(['files'])
            self.assertEqual(repeat.apply('install')['status'], 'unchanged')
            remove = Installation(self.repo); remove.plan_uninstall(['files']); remove.apply('uninstall')
            self.assertEqual(self.target.read_text(), 'original')
            self.assertEqual({Path(r['path']).read_text() for r in BackupPlan().records()}, {'original','edited'})

    def test_restore_baseline_releases_only_its_receipt(self):
        self.target.parent.mkdir(parents=True); self.target.write_text('before')
        with patch.dict(os.environ, self.env):
            plan = Installation(self.repo); plan.plan_install(['core','files']); plan.apply('install')
            record = self.receipt()['entries'][str(self.target)]
            restore = BackupPlan(); restore.restore(record['backup_id']); restore.apply('restore')
            self.assertEqual(self.target.read_text(), 'before')
            self.assertNotIn(str(self.target), self.receipt()['entries'])
            launcher = 'dots.ps1' if os.name == 'nt' else 'dots'
            self.assertIn(str(self.home/'.local/bin'/launcher), self.receipt()['entries'])

    def test_opt_out_keeps_prior_baseline_and_reports_new_discard(self):
        self.target.parent.mkdir(parents=True); self.target.write_text('original')
        with patch.dict(os.environ, self.env):
            first = Installation(self.repo); first.plan_install(['files']); first.apply('install')
            self.target.unlink(); self.target.write_text('new edit')
            change = Installation(self.repo); change.no_backup=True; change.plan_install(['files']); change.apply('install')
            self.assertEqual(len(BackupPlan().records()),1)
            remove = Installation(self.repo); remove.plan_uninstall(['files']); remove.apply('uninstall')
            self.assertEqual(self.target.read_text(),'original')
            change = Installation(self.repo); change.no_backup=True; change.plan_install(['files']); change.apply('install')
            self.assertTrue(self.receipt()['entries'][str(self.target)]['discarded_original'])
            remove = Installation(self.repo); remove.plan_uninstall(['files'])
            self.assertIn('deliberately discarded', remove.items[0]['reason'])
            remove.apply('uninstall'); self.assertFalse(self.target.exists())

    def test_old_user_launchers_are_recoverable(self):
        (self.home/'bin').mkdir(); old=self.home/'bin/bak'; old.write_text('old utility')
        with patch.dict(os.environ,self.env):
            setup=Installation(self.repo); setup.plan_install(['core']); setup.apply('install')
            self.assertFalse(old.exists())
            remove=Installation(self.repo); remove.plan_uninstall(); remove.apply('uninstall')
            self.assertEqual(old.read_text(),'old utility')

    @unittest.skipUnless(os.name == 'nt', 'native Windows profile and module destinations')
    def test_mapping_changes_keep_each_powershell_destination(self):
        from mappings import MappingPlan, arguments
        module = self.repo/'shells/powershell/Modules/Dots'
        module.mkdir(parents=True)
        (module/'Dots.psm1').write_text('# module')
        paths = [self.home/'Documents 雪'/folder/'profile.ps1' for folder in ('PowerShell', 'WindowsPowerShell')]
        modules = [p.parent/'Modules/Dots' for p in paths]
        env = dict(self.env, DOTS_POWERSHELL_PROFILE=str(paths[0]),
                   DOTS_POWERSHELL_PROFILES=json.dumps([dict(path=str(p)) for p in [*paths, paths[0]]]))
        identity = 'dots:powershell-module'
        sources = json.loads((self.repo/'.dots/sources.json').read_text())
        self.write('.dots/sources.json', dict(sources, schema=2))
        self.write('.dots/files.json', dict(schema=3, resources=[dict(id=identity, platforms=['windows'])], renames={}))
        row = dict(id='powershell-module', source='${DOTS}/shells/powershell/Modules/Dots',
                   target='${POWERSHELL_MODULES}/Dots', strategy='directory-link', app='powershell', category='shell')
        for name in sources['sources'][0]['platforms']:
            (self.repo/'profiles'/name).mkdir(parents=True)
            self.write('profiles/'+name+'/profile.json', dict(schema=1, id=name, files=[row] if name == 'windows' else []))
        with patch.dict(os.environ, env, clear=True):
            install = Installation(self.repo)
            install.plan_install(['files'], [identity])
            install.apply('install')
            edit = MappingPlan()
            edit.edit(arguments(['edit', identity, '--apply'])[1])
            edit.finish()
            self.assertEqual(edit.apply('edit')['status'], 'unchanged')
            self.assertEqual({Path(r['target']) for r in edit.rows}, set(modules))
            rename = MappingPlan()
            rename.edit(arguments(['edit', identity, '--id', 'palette'])[1])
            rename.finish()
            rename.apply('edit')
            renamed = 'dots:palette'
            repeated = Installation(self.repo)
            repeated.plan_install(['files'], [renamed])
            self.assertEqual(repeated.apply('install')['status'], 'unchanged')
            self.assertEqual({Path(r['target']) for r in repeated.items if r['id'] == renamed}, set(modules))
            other = self.repo/'config/palette'
            other.mkdir()
            (other/'Dots.psm1').write_text('# alternate module')
            replace = MappingPlan()
            replace.edit(arguments(['edit', renamed, '--source', 'config/palette', '--apply'])[1])
            replace.finish()
            replace.apply('edit')
            self.assertEqual([path.resolve() for path in modules], [other, other])
            for restore in (False, True):
                plan = MappingPlan()
                plan.stash([renamed], restore=restore)
                plan.finish()
                plan.apply('stash')
                self.assertEqual({Path(r['target']) for r in plan.rows}, set(modules))
                for path in modules:
                    self.assertEqual(path.is_symlink(), restore)
                    self.assertEqual(self.receipt()['entries'][str(path)]['after'] is not None, restore)
            modules[1].unlink()
            modules[1].write_text('drifted')
            with self.assertRaisesRegex(ValueError, 'installer-owned target changed'):
                MappingPlan().stash([renamed])
            self.assertTrue(modules[0].is_symlink())
            self.assertEqual(modules[1].read_text(), 'drifted')

    def test_installed_powershell_all_hosts_destinations(self):
        source=self.repo/'shells/powershell/profile.ps1'; source.parent.mkdir(parents=True); source.write_text('# fixture')
        module = source.parent/'Modules/Dots'
        module.mkdir(parents=True)
        (module/'Dots.psm1').write_text('# fixture module')
        self.write('.dots/files.json', dict(schema=1, repository='dots', resources=[dict(
            id='powershell-profile',source='shells/powershell/profile.ps1',target='${POWERSHELL_PROFILE}',
            strategy='link',app='powershell',category='shell',platforms=['windows']), dict(
            id='powershell-module',source='shells/powershell/Modules/Dots',target='${POWERSHELL_MODULES}/Dots',
            strategy='directory-link',app='powershell',category='shell',platforms=['windows'])]))
        paths=[self.home/'redirected Documents 雪'/p/'profile.ps1' for p in ('PowerShell','WindowsPowerShell')]
        modules = [p.parent/'Modules/Dots' for p in paths]
        # Stable and Preview can return the same all-hosts path.
        records = [dict(path=str(p),version='7') for p in [*paths, paths[0]]]
        env=dict(self.env,DOTS_POWERSHELL_PROFILE=str(paths[0]), DOTS_POWERSHELL_PROFILES=json.dumps(records))
        with patch.dict(os.environ,env,clear=True), patch('install.platform',return_value='windows'):
            plan=Installation(self.repo); plan.plan_install(['files'])
            self.assertEqual({op['path'] for op in plan.operations},set(map(str,[*paths,*modules])))
            self.assertEqual(len(plan.operations),4)
            self.assertFalse(paths[0].parent.exists())
            self.assertEqual(plan.shell_targets, set(map(str, paths)))
            with patch.dict(os.environ,DOTS_POWERSHELL_PROFILES=json.dumps([{'path':'relative/profile.ps1'}])):
                with self.assertRaisesRegex(ValueError, 'all-hosts'):
                    Installation(self.repo).plan_install(['files'], ['dots:powershell-module'])
            selected = ['dots:powershell-module']
            # Discover all engines even if the launching engine had no path.
            os.environ.pop('DOTS_POWERSHELL_PROFILE')
            modules[0].parent.mkdir(parents=True)
            modules[0].symlink_to(module, target_is_directory=True)
            modules[1].mkdir(parents=True)
            previous = modules[1]/'previous.psm1'
            previous.write_bytes(b'user module')
            install=Installation(self.repo); install.plan_install(['files'],selected)
            self.assertFalse(install.shell_targets)
            self.assertFalse(any(str(p) in install.entries for p in paths))
            self.assertNotIn(str(modules[0]), install.entries)
            self.assertEqual(install.entries[str(modules[1])]['id'], selected[0])
            self.assertEqual(install.apply('install')['status'],'complete')
            self.assertTrue(all(p.is_symlink() and p.resolve() == module for p in modules))
            repeat=Installation(self.repo); repeat.plan_install(['files'],selected)
            self.assertEqual(repeat.apply('install')['status'],'unchanged')
            remove=Installation(self.repo); remove.plan_uninstall(['files'],selected)
            remove.apply('uninstall')
            self.assertTrue(modules[0].is_symlink())
            self.assertEqual(previous.read_bytes(), b'user module')
            self.assertFalse(any(p.exists() for p in paths))

    def test_secondary_module_destination_checks_unselected_owners(self):
        module = self.repo/'shells/powershell/Modules/Dots'
        module.mkdir(parents=True)
        (module/'Dots.psm1').write_text('# fixture')
        paths = [self.home/'Documents'/folder/'profile.ps1' for folder in ('PowerShell', 'WindowsPowerShell')]
        secondary = paths[1].parent/'Modules/Dots'
        env = dict(self.env, DOTS_POWERSHELL_PROFILE=str(paths[0]),
                   DOTS_POWERSHELL_PROFILES=json.dumps([dict(path=str(p)) for p in paths]))
        with patch.dict(os.environ, env, clear=True), patch('install.platform',return_value='windows'):
            for suffix in ('', '/other.ps1'):
                self.write('.dots/files.json', dict(schema=1, repository='dots', resources=[dict(
                    id='powershell-module',source='shells/powershell/Modules/Dots',target='${POWERSHELL_MODULES}/Dots',
                    strategy='directory-link',app='powershell',category='shell',platforms=['windows']), dict(
                    id='other',source='shells/powershell/Modules/Dots/Dots.psm1',
                    target='${HOME}/Documents/WindowsPowerShell/Modules/Dots'+suffix,
                    strategy='link',app='fixture',category='shell',platforms=['windows'])]))
                for selected, expected in (('dots:powershell-module', secondary),
                                           ('dots:other', secondary/suffix.lstrip('/'))):
                    plan = Installation(self.repo)
                    plan.plan_install(['files'], [selected])
                    self.assertTrue(plan.blocked)
                    self.assertEqual([Path(r['target']) for r in plan.items if r['status'] == 'conflict'], [expected])
                    self.assertFalse(secondary.exists())

    def test_starship_default_link_and_palette_preserve_layout(self):
        default=self.repo/'config/blastoff/themes/dots.toml'; default.parent.mkdir(parents=True)
        default.write_text('palette="dots"\nformat="custom"\n[palettes.dots]\nred="#000000"\n')
        generation=self.home/'generation';generation.mkdir();(generation/'blastoff.toml').write_text('palette="dots"\n[palettes.dots]\nred="#ff0000"\n')
        env=dict(self.env,STARSHIP_CONFIG=str(self.home/'custom starship.toml'),BLASTOFF_HOME=str(default.parent.parent))
        sys.path.insert(0,str(fixture.ROOT/'lib/dots/themes'))
        from setup_starship import plan as starship
        with patch.dict(os.environ,env):
            setup=Installation(self.repo); setup.components={'blastoff'}; setup.review_replacements=True; setup.theme_payload=generation
            starship(setup);setup.apply('install')
            active=Path(env['STARSHIP_CONFIG'])
            self.assertTrue(active.is_symlink()); self.assertEqual(active.resolve(),default)
            self.assertIn('format="custom"',default.read_text());self.assertIn('#ff0000',default.read_text())
            repeat=Installation(self.repo);repeat.components={'blastoff'};repeat.theme_payload=generation
            starship(repeat);self.assertEqual(repeat.apply('install')['status'],'unchanged')


if __name__=='__main__':unittest.main()
