#!/usr/bin/env python3
"""Disposable native setup, updater and restore acceptance tests."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from public_fixture import private_shell_input
from vivid_fixture import install_vivid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'lib/dots/files'))
from install import Installation
from file_platform import link_target_matches
from transactions import Store, digest


class InstallationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='dots setup ü ')
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.home = self.base/'home'
        self.repo = self.base/'checkout'
        self.home.mkdir()
        for name in ('.dots', 'bin', 'config/example'):
            (self.repo/name).mkdir(parents=True)
        (self.repo/'bin/dots').write_text('#!/bin/sh\nexit 0\n')
        (self.repo/'bin/dots.ps1').write_text('exit 0\n')
        self.source = self.repo/'config/example/settings'
        self.source.write_text('repository settings\n')
        self.target = self.home/'.config/example/settings'
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                        DOTS=str(self.repo), XDG_CONFIG_HOME=str(self.home/'.config'),
                        XDG_STATE_HOME=str(self.home/'.state'), LOCALAPPDATA=str(self.home/'Local'),
                        APPDATA=str(self.home/'Roaming'), DOTS_COLOR='never', DOTS_ICONS='never',
                        TERM='dumb', PYTHONDONTWRITEBYTECODE='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0')
        self.env.update(CODEX_HOME=str(self.home/'.codex'), CLAUDE_CONFIG_DIR=str(self.home/'.claude'), PI_CODING_AGENT_DIR=str(self.home/'.pi/agent'),
                        XDG_CACHE_HOME=str(self.home/'.cache'), XDG_DATA_HOME=str(self.home/'.data'))
        self.env['SCOOP'] = str(self.home/'scoop')
        for key in ('BAT_CONFIG_DIR', 'BAT_CONFIG_PATH', 'DOTS_APP_BAT_CONFIG', 'DOTS_POWERSHELL_PROFILE',
                    'DOTS_POWERSHELL_PROFILES', 'DOTS_POWERSHELL', 'DOTS_PROFILE_CHECKOUT', 'SCOOP_GLOBAL',
                    'EZA_CONFIG_DIR', 'DOTS_APP_EZA_CONFIG', 'TELEVISION_CONFIG', 'DOTS_APP_TELEVISION_CONFIG', 'DOTS_APP_LEAF_CONFIG',
                    'WT_SETTINGS_DIR', 'DOTS_APP_WT_CONFIG'):
            self.env.pop(key, None)
        self.write('.dots/sources.json', {'schema':1,'sources':[dict(id='dots',path='.',roots=['config','bin'],platforms=['termux','linux','wsl','windows'])]})
        self.write('.dots/files.json', {'schema':1,'repository':'dots','resources':[dict(id='example',source='config/example/settings',target='${CONFIG}/example/settings',strategy='link',app='example',category='config',platforms=['termux','linux','wsl','windows'])]})
        # Native Windows positive cases require explicit link capability.
        if os.name == 'nt':
            probe = self.base/'probe'
            try:
                probe.symlink_to(self.source)
                probe.unlink()
            except OSError:
                self.skipTest('native Windows symbolic links unavailable; refusal tested separately')

    def write(self, name, data):
        (self.repo/name).write_text(json.dumps(data))

    def cli(self, *args, ok=True):
        # This shared fixture also drives BundledApps, Git and package tests.
        # Local Git and fake manifest providers need their explicit stages,
        # but never the host package manager or shell tool downloader.
        if args[0] == 'install':
            local_provider = any(flag in args for flag in ('--update', '--with-source', '--packages'))
            args = (*args, '--no-dependencies' if local_provider else '--offline')
        result = subprocess.run([sys.executable,'-B',str(ROOT/'lib/dots/files/install.py'),*args],env=self.env,
                                input='',capture_output=True,text=True,timeout=90)
        if ok:
            self.assertEqual(result.returncode,0,result.stderr+'\n'+result.stdout)
        else:
            self.assertNotEqual(result.returncode,0,result.stdout)
        return result

    def receipt(self):
        return json.loads((self.home/'.state/dots/installation.json').read_text())

    @unittest.skipUnless(os.name == 'nt', 'native Windows junctions')
    def test_scoop_bat_package_is_never_a_managed_destination(self):
        import _winapi
        source = self.repo/'config/bat'
        source.mkdir()
        (source/'bat.conf').write_text('--paging=never\n')
        self.write('.dots/files.json', dict(schema=1, repository='dots', resources=[dict(
            id='bat', app='bat', category='config', source='config/bat',
            target='${APP_CONFIG:bat}', strategy='directory-link', platforms=['windows'])]))
        managed = Path(self.env['APPDATA'])/'bat'
        package = self.home/'scoop/apps/bat/0.27.0'
        package.mkdir(parents=True)
        original = package/'config'
        original.write_bytes(b'owned by the package manager')
        current = package.parent/'current'
        _winapi.CreateJunction(str(package), str(current))
        before = os.readlink(current)
        env = dict(self.env, BAT_CONFIG_DIR=str(current), BAT_CONFIG_PATH=str(current/'bat.conf'))
        with mock.patch.dict(os.environ, env, clear=True):
            fresh = Installation(self.repo)
            fresh.plan_install(['files'])
            self.assertEqual([op['path'] for op in fresh.operations], [str(managed)])
            self.assertNotIn(str(current), fresh.guards)
            self.assertEqual(fresh.theme_environment['BAT_CONFIG_DIR'], str(source))
            self.assertFalse(managed.parent.exists())
            self.assertEqual(fresh.apply('install')['status'], 'complete')
            self.assertTrue(managed.is_symlink())
            self.assertEqual(managed.resolve(), source)
            repeat = Installation(self.repo)
            repeat.plan_install(['files'])
            self.assertEqual(repeat.apply('install')['status'], 'unchanged')
            remove = Installation(self.repo)
            remove.plan_uninstall(['files'])
            remove.apply('uninstall')
            self.assertFalse(os.path.lexists(managed))

            # An existing matching AppData link remains unowned, even if an older
            # profile exported the checkout source or Scoop changed the variable.
            managed.parent.mkdir(parents=True, exist_ok=True)
            managed.symlink_to(source, target_is_directory=True)
            for inherited in (str(current), str(source), str(managed), ''):
                with mock.patch.dict(os.environ, BAT_CONFIG_DIR=inherited):
                    existing = Installation(self.repo)
                    existing.plan_install(['files'])
                    self.assertEqual(existing.apply('install')['status'], 'unchanged')
                    self.assertNotIn(str(managed), existing.entries)
            with mock.patch.dict(os.environ, DOTS_APP_BAT_CONFIG=str(current)):
                with self.assertRaisesRegex(ValueError, 'Scoop'):
                    Installation(self.repo).plan_install(['files'])
            custom = self.home/'custom bat ü'
            for key in ('BAT_CONFIG_DIR', 'DOTS_APP_BAT_CONFIG'):
                with mock.patch.dict(os.environ, {key: str(custom)}):
                    plan = Installation(self.repo)
                    plan.plan_install(['files'], ['dots:bat'])
                    self.assertEqual([op['path'] for op in plan.operations], [str(custom)])
                    self.assertEqual(plan.theme_environment['BAT_CONFIG_DIR'], str(source))
                    plan.apply('install')
                    self.assertTrue(link_target_matches(custom, source))
                    remove = Installation(self.repo)
                    remove.plan_uninstall(['files'], ['dots:bat'])
                    remove.apply('uninstall')
                    self.assertFalse(os.path.lexists(custom))
            unrelated = self.home/'another junction'
            _winapi.CreateJunction(str(package), str(unrelated))
            for key in ('BAT_CONFIG_DIR', 'DOTS_APP_BAT_CONFIG'):
                with mock.patch.dict(os.environ, {key: str(unrelated)}):
                    with self.assertRaisesRegex(ValueError, 'unsupported reparse point'):
                        Installation(self.repo).plan_install(['files'])
        self.assertEqual(os.readlink(current), before)
        self.assertEqual(original.read_bytes(), b'owned by the package manager')
        self.assertTrue(managed.is_symlink())

    def test_windows_terminal_setup_merges_user_files_in_the_setup_journal(self):
        settings = self.home/'wt/settings.json'
        settings.parent.mkdir()
        original = b'\xef\xbb\xbf{\r\n  // keep\r\n  "schemes": [],\r\n}'
        settings.write_bytes(original)
        invalid = self.home/'preview/settings.json'
        invalid.parent.mkdir()
        invalid.write_bytes(b'{"schemes":null}')
        scheme = {'name': 'Dots', 'red': '#abcdef'}
        theme = json.loads((ROOT/'default/themed/windows-terminal-theme.json.tpl').read_text())['themes'][0]
        whole_file = {'app': 'wt', 'target': str(settings)}
        with mock.patch.dict(os.environ, self.env, clear=True):
            installation = Installation(self.repo)
            selected = [whole_file]
            installation.plan_wt_settings([invalid, settings], scheme, selected, theme=theme)
            self.assertEqual(selected, [])
            self.assertEqual(settings.read_bytes(), original)
            self.assertEqual(installation.items[0]['status'], 'skipped')
            result = installation.apply('install')
            self.assertIn(b'// keep\r\n', settings.read_bytes())
            self.assertIn(b'#abcdef', settings.read_bytes())
            from fonts.config import json_tree
            document = json_tree(settings.read_bytes().decode('utf-8-sig')).value
            self.assertEqual(document['theme'], 'dots')
            self.assertEqual(document['themes'], [theme])
            self.assertNotIn(str(settings), self.receipt()['entries'])
            self.assertEqual(invalid.read_bytes(), b'{"schemes":null}')
            self.assertEqual(installation.store.load(result['id'])['operations'][0]['path'], str(settings))
            repeated = Installation(self.repo)
            repeated.plan_wt_settings([settings], scheme, [], theme=theme)
            self.assertEqual(repeated.items[0]['status'], 'unchanged')
            repeated.resources = {'windows:wt', 'theme:windows-terminal'}
            selected = [whole_file]
            repeated.plan_wt_settings([settings], scheme, selected)
            self.assertEqual(selected, [whole_file])
            self.assertEqual(repeated.items[-1]['status'], 'skipped')

    def legacy_git_receipts(self):
        """Recreate the two connector syncs separated by a directory-link repair."""
        from catalog import platform
        scope = mock.patch.dict(os.environ, self.env, clear=True)
        scope.start()
        self.addCleanup(scope.stop)
        profile = platform()
        self.write('.dots/files.json', dict(schema=3, resources=[], renames={}))
        (self.repo/'profiles'/profile).mkdir(parents=True)
        self.write(f'profiles/{profile}/profile.json', dict(schema=1, id=profile, files=[
            dict(id='git', app='git', category='config', strategy='directory-link',
                 source='${DOTS}/config/git', target='${CONFIG}/git'),
            dict(id='git', app='git', category='theme', strategy='link',
                 source='${THEME}/gitconfig', target='${CONFIG}/git/dots-theme.gitconfig')]))
        self.live_git = self.home/'.config/git'
        self.source_git = self.repo/'config/git'
        self.live_git.mkdir(parents=True)
        self.source_git.mkdir()
        (self.live_git/'personal').write_text('preserve this')
        legacy = Installation(self.repo)
        artifact = legacy.state/'current/theme/gitconfig'
        artifact.parent.mkdir(parents=True)
        artifact.write_text('theme')
        self.logical_child = self.live_git/'dots-theme.gitconfig'
        self.physical_child = self.source_git/self.logical_child.name
        legacy.add('theme:git', self.logical_child, link=artifact)
        legacy.apply('sync')
        parent = Installation(self.repo)
        parent.add('dots:git', self.live_git, link=self.source_git, directory=True)
        parent.apply('repair')
        physical = Installation(self.repo)
        physical.add('theme:git', self.physical_child, link=artifact)
        physical.apply('sync')

    def reconcile_git(self):
        preview = Installation(self.repo)
        preview.plan_install({'files'}, {'dots:git'})
        return preview

    def git_directory_baseline(self):
        from backup_catalog import original_payload
        install = Installation(self.repo)
        entry = install.entries[str(self.live_git)]
        return Path(original_payload(entry, self.live_git, install.state, {}))

    def test_git_duplicate_preview_apply_undo_and_uninstall(self):
        self.legacy_git_receipts()
        legacy = self.receipt()
        baseline = self.git_directory_baseline()
        original = digest(baseline)
        plan = json.loads(self.cli('install', '--component', 'files', '--resource', 'dots:git',
                                   '--dry-run', '--json').stdout)
        self.assertEqual(plan['status'], 'preview')
        rows = [item for item in plan['items'] if item['status'] == 'reconcile']
        self.assertEqual([(row['id'], row['target'], row['source']) for row in rows],
                         [('theme:git', str(self.logical_child), str(self.physical_child))])
        self.assertEqual(self.receipt(), legacy)
        preview = self.reconcile_git()
        self.assertEqual(self.receipt(), legacy)
        self.assertTrue(self.logical_child.is_symlink())
        result = preview.apply('install')
        entries = self.receipt()['entries']
        self.assertNotIn(str(self.logical_child), entries)
        self.assertIn(str(self.physical_child), entries)
        self.assertEqual(self.reconcile_git().apply('install')['status'], 'unchanged')
        store = Store(preview.state)
        operations, guards, catalogs = store.inverse(result['id'])
        store.apply('undo', operations, guards, catalogs=catalogs, retain=True)
        self.assertEqual(self.receipt(), legacy)
        full = Installation(self.repo)
        full.plan_uninstall()
        full.apply('uninstall')
        self.assert_git_restored()
        self.assertEqual(digest(baseline), original)

    def assert_git_restored(self):
        self.assertFalse(self.live_git.is_symlink())
        self.assertEqual((self.live_git/'personal').read_text(), 'preserve this')
        self.assertFalse(os.path.lexists(self.logical_child))
        self.assertFalse(os.path.lexists(self.physical_child))
        self.assertFalse(self.receipt()['entries'])

    def remove_git_resources(self, first, second):
        self.legacy_git_receipts()
        self.remove_git_resource(first)
        if first == 'dots:git':
            self.assertFalse(self.live_git.is_symlink())
            self.assertTrue(self.logical_child.is_symlink())
            self.assertTrue(self.physical_child.is_symlink())
        else:
            self.assertTrue(self.live_git.is_symlink())
            self.assertFalse(os.path.lexists(self.physical_child))
        self.remove_git_resource(second)
        self.assert_git_restored()

    def remove_git_resource(self, resource):
        removal = Installation(self.repo)
        removal.plan_uninstall({'files'}, {resource})
        removal.apply('uninstall')

    def test_git_duplicate_remove_connector_first(self):
        self.remove_git_resources('theme:git', 'dots:git')

    def test_git_duplicate_remove_directory_first(self):
        self.remove_git_resources('dots:git', 'theme:git')

    def test_git_duplicate_remove_then_reinstall_directory(self):
        self.legacy_git_receipts()
        self.remove_git_resource('dots:git')
        self.assertFalse(self.live_git.is_symlink())
        self.assertTrue(self.logical_child.is_symlink())
        self.reconcile_git().apply('install')
        self.assertTrue(self.live_git.is_symlink())
        full = Installation(self.repo)
        full.plan_uninstall()
        full.apply('uninstall')
        self.assert_git_restored()

    def test_git_duplicate_rejects_mismatched_identity_and_drift(self):
        self.legacy_git_receipts()
        path = Installation(self.repo).receipt_path
        saved = path.read_bytes()
        invalid = self.receipt()
        invalid['entries'][str(self.logical_child)]['id'] = 'theme:other'
        path.write_text(json.dumps(invalid))
        with self.assertRaises(ValueError):
            self.reconcile_git()
        self.assertEqual(self.receipt(), invalid)
        invalid = json.loads(saved)
        invalid['entries'][str(self.logical_child)]['index'] += 1
        path.write_text(json.dumps(invalid))
        with self.assertRaises(ValueError):
            self.reconcile_git()
        self.assertEqual(self.receipt(), invalid)
        path.write_bytes(saved)
        self.physical_child.unlink()
        self.physical_child.write_text('user change')
        with self.assertRaises(ValueError):
            self.reconcile_git()
        self.assertEqual(path.read_bytes(), saved)
        self.assertEqual(self.logical_child.read_text(), 'user change')

    def test_git_duplicate_live_drift_after_preview_blocks_apply(self):
        self.legacy_git_receipts()
        preview = self.reconcile_git()
        saved = preview.receipt_path.read_bytes()
        self.physical_child.unlink()
        self.physical_child.write_text('edited between preview and apply')
        with self.assertRaisesRegex(ValueError, 'changed after preview'):
            preview.apply('install')
        self.assertEqual(preview.receipt_path.read_bytes(), saved)
        self.assertEqual(self.logical_child.read_text(), 'edited between preview and apply')

    def test_git_duplicate_uninstall_preserves_later_checkout_edit(self):
        self.legacy_git_receipts()
        self.reconcile_git().apply('install')
        self.physical_child.unlink()
        self.physical_child.write_text('personal checkout edit')
        full = Installation(self.repo)
        full.plan_uninstall()
        full.apply('uninstall')
        self.assertFalse(self.live_git.is_symlink())
        self.assertFalse(os.path.lexists(self.logical_child))
        self.assertEqual(self.physical_child.read_text(), 'personal checkout edit')
        self.assertEqual(set(self.receipt()['entries']), {str(self.physical_child)})

    def test_git_duplicate_refuses_tampered_backup_and_redirected_parent(self):
        self.legacy_git_receipts()
        path = Installation(self.repo).receipt_path
        receipt = path.read_bytes()
        baseline = self.git_directory_baseline()
        elsewhere = self.home/'unrelated'
        elsewhere.mkdir()
        self.live_git.unlink()
        self.live_git.symlink_to(elsewhere, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.reconcile_git()
        self.assertEqual(self.live_git.resolve(), elsewhere)
        self.assertEqual(list(elsewhere.iterdir()), [])
        self.live_git.unlink()
        self.live_git.symlink_to(self.source_git, target_is_directory=True)
        (baseline/self.logical_child.name).unlink()
        with self.assertRaises(ValueError):
            self.reconcile_git()
        self.assertEqual(path.read_bytes(), receipt)
        self.assertTrue(self.logical_child.is_symlink())

    def test_git_duplicate_full_uninstall_rollback(self):
        self.legacy_git_receipts()
        full = Installation(self.repo)
        saved = full.receipt_path.read_bytes()
        baseline = self.git_directory_baseline()
        original = digest(baseline)
        full.plan_uninstall()
        save = full.store.save

        def fail_after_directory_restore(doc):
            save(doc)
            if doc['status'] == 'applying' and any(
                op['path'] == str(self.live_git) and op['phase'] == 'done' for op in doc['operations']
            ):
                raise OSError('injected directory restore failure')

        with mock.patch.object(full.store, 'save', side_effect=fail_after_directory_restore):
            with self.assertRaisesRegex(OSError, 'injected directory restore failure'):
                full.apply('uninstall')
        self.assertTrue(self.live_git.is_symlink())
        self.assertTrue(self.physical_child.is_symlink())
        self.assertEqual(full.receipt_path.read_bytes(), saved)
        self.assertEqual(digest(baseline), original)

    def starship_profile(self, *, unrelated=False):
        from catalog import platform
        self.env['STARSHIP_CONFIG'] = str(self.home/'.config/starship.toml')
        self.env['BLASTOFF_HOME'] = str(self.home/'.config/blastoff')
        env = mock.patch.dict(os.environ, self.env, clear=True)
        env.start()
        self.addCleanup(env.stop)
        selected = platform()
        folder = self.repo/'profiles'/selected
        folder.mkdir(parents=True)
        self.write('.dots/files.json', dict(schema=3, resources=[], renames={}))
        rows = [dict(id='dots-toml', app='blastoff', category='config', strategy='link',
                     source='${DOTS}/config/example/settings' if unrelated else '${DOTS}/config/blastoff/themes/dots.toml',
                     target='${CONFIG}/starship.toml'),
                dict(id='blastoff', app='blastoff', category='config', strategy='directory-link',
                     source='${DOTS}/config/blastoff', target='${CONFIG}/blastoff')]
        self.write(f'profiles/{selected}/profile.json', dict(schema=1, id=selected, files=rows))
        saved = self.repo/'config/blastoff/themes/dots.toml'
        saved.parent.mkdir(parents=True)
        saved.write_text('palette = "dots"\n[palettes.dots]\nred = "#ff0000"\n')
        module = self.repo/'lib/dots/themes/starship.py'
        module.parent.mkdir(parents=True)
        shutil.copy2(ROOT/'lib/dots/themes/starship.py', module)
        self.generation = self.base/'rendered'
        self.generation.mkdir()
        (self.generation/'blastoff.toml').write_text('[palettes.dots]\nred = "#ff0000"\n')
        active = Path(self.env['STARSHIP_CONFIG'])
        active.parent.mkdir(parents=True)
        return 'dots:dots-toml', active, saved

    def test_blastoff_and_files_share_starship_link_and_uninstall_baseline(self):
        from setup_starship import plan
        identity, active, saved = self.starship_profile()
        active.write_text('# previous Starship config\n')
        installation = Installation(self.repo)
        installation.plan_install(['files', 'blastoff'])
        installation.theme_payload = self.generation
        plan(installation)
        writes = [op for op in installation.operations if op['path'] == str(active)]
        self.assertEqual([row['link'] for row in writes], [str(saved)])
        self.assertEqual(installation.entries[str(active)]['id'], identity)
        installation.apply('install')
        self.assertEqual(active.resolve(), saved)
        repeated = Installation(self.repo)
        repeated.plan_install(['files', 'blastoff'])
        repeated.theme_payload = self.generation
        plan(repeated)
        self.assertFalse(any(op['path'] == str(active) for op in repeated.operations))
        removal = Installation(self.repo)
        removal.plan_uninstall(['files'], [identity])
        removal.apply('uninstall')
        self.assertEqual(active.read_text(), '# previous Starship config\n')

    def test_combined_starship_setup_keeps_selected_saved_theme(self):
        from setup_starship import plan
        identity, active, default = self.starship_profile()
        chosen = default.with_name('custom.toml')
        chosen.write_text('palette = "dots"\n[palettes.dots]\nred = "#00ff00"\n')
        active.symlink_to(chosen)
        installation = Installation(self.repo)
        installation.plan_install(['files', 'blastoff'])
        installation.theme_payload = self.generation
        plan(installation)
        self.assertFalse(any(op['path'] == str(active) for op in installation.operations))
        self.assertIn('#ff0000', next(op['text'] for op in installation.operations if op['path'] == str(chosen)))
        files = Installation(self.repo)
        files.plan_install(['files'], [identity])
        self.assertEqual(next(op['link'] for op in files.operations if op['path'] == str(active)), str(default))

    def test_starship_setup_rejects_unrelated_catalog_target(self):
        self.starship_profile(unrelated=True)
        with self.assertRaisesRegex(ValueError, 'Blastoff active destination conflicts'):
            Installation(self.repo).plan_install(['files', 'blastoff'])

    def yazi_profile(self):
        scoped = mock.patch.dict(os.environ, self.env, clear=True)
        scoped.start()
        self.addCleanup(scoped.stop)
        from catalog import platform
        selected = platform()
        self.write('.dots/files.json', dict(schema=3, resources=[], renames={}))
        profiles = self.repo/'profiles'/selected
        profiles.mkdir(parents=True)
        rows = [dict(id='yazi', app='yazi', category='config', strategy='directory-link',
                     source='${DOTS}/config/yazi', target='${CONFIG}/yazi'),
                dict(id='yazi', app='yazi', category='theme', strategy='directory-link',
                     source='${THEME}/yazi', target='${CONFIG}/yazi/flavors/dots.yazi')]
        self.write('profiles/'+selected+'/profile.json', dict(schema=1, id=selected, files=rows))
        self.state = Installation(self.repo).state
        self.active = self.state/'current/theme'
        generation = self.state/'themes/generations/g.check'
        (generation/'yazi').mkdir(parents=True)
        for name in ('flavor.toml','tmtheme.xml'):
            (generation/'yazi'/name).write_text('published '+name)
        (generation/'status').write_text('committed\n')
        (self.state/'themes/current').write_text(generation.name+'\n')
        self.active.parent.mkdir()
        self.active.symlink_to(generation,target_is_directory=True)
        config = self.repo/'config/yazi'
        (config/'flavors').mkdir(parents=True)
        self.flavor = config/'flavors/dots.yazi'
        live = self.home/'.config/yazi'
        live.parent.mkdir()
        live.symlink_to(config, target_is_directory=True)
        self.logical_flavor = live/'flavors/dots.yazi'

    @unittest.skipUnless(os.name == 'nt', 'native Windows Clink connector')
    def test_clink_themes_directory_to_file_link(self):
        from managed_destination import points_to
        clink = self.home / 'Local/clink'
        self.env.update(CLINK_PROFILE=str(clink), DOTS_APP_CLINK_CONFIG=str(clink))
        with mock.patch.dict(os.environ, self.env, clear=True):
            self.write('.dots/files.json', dict(schema=3, resources=[], renames={}))
            profile = self.repo / 'profiles/windows'
            reference = profile / 'config/clink/themes'
            reference.mkdir(parents=True)
            (reference / 'Original.clinktheme').write_text('reference')
            row = next(r for r in json.loads((ROOT/'profiles/windows/profile.json').read_text())['files']
                       if r['source'] == '${THEME}/dots.clinktheme')
            self.write('profiles/windows/profile.json', dict(schema=1, id='windows', files=[row]))
            install = Installation(self.repo)
            generation = install.state / 'themes/generations/g.fixture'
            generation.mkdir(parents=True)
            (generation/'status').write_text('committed\n')
            (generation/'dots.clinktheme').write_text('[set]\ncolor.cmd=bold\n')
            (install.state/'themes/current').write_text(generation.name + '\n')
            active = install.state / 'current/theme'
            active.parent.mkdir()
            active.symlink_to(generation, target_is_directory=True)
            directory = clink / 'themes'
            target = directory / 'dots.clinktheme'
            install.add('windows:clink-themes', directory, link=reference, directory=True)
            install.apply('install')
            with self.assertRaisesRegex(ValueError, 'old themes directory link'):
                Installation(self.repo).plan_install({'files'}, {'theme:clink'})
            self.assertFalse((reference/target.name).exists())
            retire = Installation(self.repo)
            retire.plan_uninstall({'files'}, {'windows:clink-themes'})
            retire.apply('uninstall')
            self.assertFalse(os.path.lexists(directory))
            first = Installation(self.repo)
            first.plan_install({'files'}, {'theme:clink'})
            result = first.apply('install')
            self.assertFalse(directory.is_symlink())
            self.assertTrue(points_to(target, active/'dots.clinktheme'))
            (directory/'Personal.clinktheme').write_text('personal')
            repeat = Installation(self.repo)
            repeat.plan_install({'files'}, {'theme:clink'})
            self.assertFalse(repeat.operations)
            ops, guards, catalogs = first.store.inverse(result['id'])
            first.store.apply('undo', ops, guards, catalogs=catalogs, retain=True)
            self.assertFalse(os.path.lexists(target))
            self.assertEqual((directory/'Personal.clinktheme').read_text(), 'personal')
            self.assertEqual((reference/'Original.clinktheme').read_text(), 'reference')

    def yazi_action(self, action):
        preview = Installation(self.repo)
        getattr(preview, 'plan_'+action)({'files'}, {'theme:yazi'})
        return preview.apply(action)

    def shell_mappings(self, *, standalone=()):
        """A public checkout with both the old copied entries and the linked replacements."""
        from catalog import platform
        profile = platform()
        sources = json.loads((self.repo/'.dots/sources.json').read_text())
        sources['schema'] = 2
        if 'shells' not in sources['sources'][0]['roots']:
            sources['sources'][0]['roots'].append('shells')
            self.write('.dots/sources.json', sources)
            self.write('.dots/files.json', dict(schema=3, resources=[], renames={}))
            (self.repo/'profiles'/profile).mkdir(parents=True)
            for relative in ('shells/bootstrap', 'lib/dots/shell/bootstrap'):
                shutil.copytree(ROOT/relative, self.repo/relative)
        rows = []
        for resource, family, name, old, target in (
                ('bashrc', 'bash', '.bashrc', 'rc.sh', '${HOME}/.bashrc'),
                ('zshrc', 'zsh', 'zshrc', 'rc.sh', '${HOME}/.zshrc'),
                ('xonshrc', 'xonsh', '.xonshrc', 'rc.xsh', '${HOME}/.xonshrc'),
                ('fish', 'fish', 'config.fish', 'config.fish', '${CONFIG}/fish/config.fish'),
                ('nushell', 'nushell', 'config.nu', 'config.nu', '${CONFIG}/nushell/config.nu')):
            canonical = self.repo/'shells'/family/name
            if not canonical.parent.exists():
                canonical.parent.mkdir()
                canonical.write_text('# personal ' + family + '\n')
            copy = resource in standalone
            source = 'bootstrap/' + old if copy else family + '/' + name
            rows.append(dict(id=resource, app=family, category='shell', strategy='copy' if copy else 'link',
                             source='${DOTS}/shells/' + source, target=target))
        self.write('profiles/'+profile+'/profile.json', dict(schema=1, id=profile, files=rows))

    def shell_plan(self, *resources, action='install', no_backup=False):
        plan = Installation(self.repo)
        plan.no_backup = no_backup
        getattr(plan, 'plan_' + action)({'files'}, {'dots:' + name for name in resources} or None)
        return plan

    def test_linked_shells_migrate_standalone_copies_and_reviewed_drift(self):
        with mock.patch.dict(os.environ, self.env, clear=True):
            names = ('bashrc', 'zshrc', 'xonshrc')
            self.shell_mappings(standalone=names)
            for name in names:
                (self.home/('.' + name)).write_text('original ' + name)
            self.shell_plan(*names).apply('install')
            first = self.receipt()
            data = self.home/'.local/share/dots/bootstrap'
            locator = data/('locate.ps1' if os.name == 'nt' else 'locate.sh')
            rc = self.home/'.bashrc'
            rc.unlink()
            rc.symlink_to(self.repo/'shells/bootstrap/rc.sh')
            (self.home/'.zshrc').write_text('edited old rc')
            self.shell_mappings()
            self.assertTrue(self.shell_plan('zshrc', no_backup=True).blocked)
            one = self.shell_plan('bashrc')
            self.assertEqual([op['path'] for op in one.operations], [str(rc)])
            one.apply('install')
            self.assertTrue(link_target_matches(rc, self.repo/'shells/bash/.bashrc'))
            self.assertTrue(locator.is_file())
            self.assertTrue((data/'checkout').is_file())
            before = self.receipt()
            other = self.shell_plan('zshrc', 'xonshrc')
            result = other.apply('install')
            self.assertFalse(locator.exists())
            self.assertFalse((data/'checkout').exists())
            for name in names:
                key = str(self.home/('.' + name))
                current = self.receipt()['entries'][key]
                self.assertNotIn('shell_bootstrap', current)
                self.assertEqual(current['backup_id'], first['entries'][key]['backup_id'])
                self.assertTrue(Path(key).is_symlink())
            from backup_catalog import BackupPlan
            self.assertIn('edited old rc', {Path(r['path']).read_text() for r in BackupPlan().records()
                                            if not Path(r['path']).is_symlink()})
            self.assertEqual(self.shell_plan(*names).operations, [])
            ops, guards, catalogs = other.store.inverse(result['id'])
            other.store.apply('undo', ops, guards, catalogs=catalogs, retain=True)
            self.assertEqual(self.receipt(), before)
            self.assertEqual((self.home/'.zshrc').read_text(), 'edited old rc')
            self.assertTrue(locator.is_file())
            self.shell_plan(*names).apply('install')
            self.shell_plan(*names, action='uninstall').apply('uninstall')
            for name in names:
                self.assertEqual((self.home/('.' + name)).read_text(), 'original ' + name)

    def test_shell_links_preserve_private_bridge_state_and_original_parents(self):
        with mock.patch.dict(os.environ, self.env, clear=True):
            self.shell_mappings()
            data = self.home/'.local/share/dots/bootstrap'
            config = self.home/'.config'
            config.mkdir()
            paths = (('fish', 'config.fish', 'fish_variables'), ('nushell', 'config.nu', 'history.txt'))
            internal = {'fish': ('init.fish',),
                        'nushell': ('init.nu', 'environment.nu', 'interactive.nu', 'catppuccin_mocha.nu')}
            for family, name, state in paths:
                original = self.repo/'shells'/family
                (original/state).write_text('fixture mutable data')
                (original/'custom').write_text('preserve me')
                (original/('functions' if family == 'fish' else 'autoload')).mkdir()
                for helper in internal[family]:
                    (original/helper).write_text('loaded from checkout')
                (config/family).symlink_to(original, target_is_directory=True)
            before = digest(self.repo)
            self.assertTrue(self.shell_plan('fish', no_backup=True).blocked)
            plan = self.shell_plan('fish', 'nushell')
            self.assertFalse(plan.blocked)
            self.assertNotIn('fixture mutable data', json.dumps(plan.items))
            self.assertFalse(data.exists())
            for family, name, state in paths:
                self.assertTrue({str(config/family/name), str(config/family), str(data/family/name)}
                                <= plan.shell_targets)
                targets = [op['path'] for op in plan.operations]
                self.assertLess(targets.index(str(data/family/name)), targets.index(str(config/family)))
            plan.apply('install')
            self.assertEqual(digest(self.repo), before)
            for family, name, state in paths:
                self.assertEqual((config/family).resolve(), data/family)
                self.assertTrue(link_target_matches(config/family/name, self.repo/'shells'/family/name))
                self.assertFalse((config/family/state).is_symlink())
                self.assertEqual((config/family/state).read_text(), 'fixture mutable data')
                self.assertEqual((config/family/'custom').read_text(), 'preserve me')
                self.assertTrue((config/family/('functions' if family == 'fish' else 'autoload')).is_symlink())
                for helper in internal[family]:
                    self.assertFalse(os.path.lexists(config/family/helper))
                (config/family/state).write_text('created later')
            self.assertEqual(self.shell_plan('fish', 'nushell').operations, [])
            self.assertEqual(self.shell_plan('fish', 'nushell', action='uninstall').operations, [])
            self.assertEqual(digest(self.repo), before)
            for family, _, state in paths:
                (config/family/state).write_text('fixture mutable data')
            self.shell_plan('fish', 'nushell', action='uninstall').apply('uninstall')
            for family, _, state in paths:
                self.assertEqual((config/family).resolve(), self.repo/'shells'/family)
                self.assertEqual((config/family/state).read_text(), 'fixture mutable data')
            self.assertEqual(digest(self.repo), before)

    def test_shell_links_migrate_an_existing_standalone_bridge_and_protect_foreign_parents(self):
        with mock.patch.dict(os.environ, self.env, clear=True):
            self.shell_mappings(standalone=['nushell'])
            dest = self.home/'.config/nushell'
            dest.parent.mkdir()
            dest.symlink_to(self.repo/'shells/nushell', target_is_directory=True)
            self.shell_plan('nushell').apply('install')
            before = self.receipt()['entries'][str(dest)]
            bridge = dest.resolve()
            self.assertTrue((bridge.parent/'entry.nu').is_file())
            # The first bridge implementation linked even mutable history.
            history = self.repo/'shells/nushell/history.txt'
            history.write_text('fixture history')
            original = Installation(self.repo)
            original.add('dots:nushell', bridge/'history.txt', link=history)
            original.apply('install')
            self.shell_mappings()
            plan = self.shell_plan('nushell')
            self.assertNotIn(str(dest), [op['path'] for op in plan.operations])
            plan.apply('install')
            self.assertFalse((bridge.parent/'entry.nu').exists())
            self.assertEqual(self.receipt()['entries'][str(dest)], before)
            self.assertTrue(link_target_matches(dest/'config.nu', self.repo/'shells/nushell/config.nu'))
            self.assertFalse((dest/'history.txt').is_symlink())
            self.assertEqual((dest/'history.txt').read_text(), 'fixture history')
            (dest/'history.txt').write_text('new private history')
            self.assertEqual(self.shell_plan('nushell').operations, [])
            self.assertEqual(self.shell_plan('nushell', action='uninstall').operations, [])
            self.assertEqual(history.read_text(), 'fixture history')
            dest.unlink()
            dest.symlink_to(self.repo/'config', target_is_directory=True)
            self.assertTrue(self.shell_plan('nushell').blocked)
            self.assertFalse((self.repo/'config/config.nu').exists())

    def test_shell_bridge_rechecks_private_state_and_rolls_back_the_parent_switch(self):
        with mock.patch.dict(os.environ, self.env, clear=True):
            self.shell_mappings()
            source = self.repo/'shells/nushell'
            parent = self.home/'.config/nushell'
            parent.parent.mkdir()
            parent.symlink_to(source, target_is_directory=True)
            history = source/'history.sqlite3'
            history.write_bytes(b'fixture')
            wal = source/'history.sqlite3-wal'
            wal.touch()
            self.assertTrue(self.shell_plan('nushell').blocked)
            wal.unlink()
            stale = self.shell_plan('nushell')
            history.write_bytes(b'new fixture data')
            with self.assertRaisesRegex(ValueError, 'changed after preview'):
                stale.apply('install')
            self.assertEqual(parent.resolve(), source)

            plan = self.shell_plan('nushell')
            save = plan.store.save
            def interrupt(doc):
                save(doc)
                if doc['status'] == 'applying' and any(
                        op['path'] == str(parent) and op['phase'] == 'done' for op in doc['operations']):
                    raise OSError('injected parent switch failure')
            with mock.patch.object(plan.store, 'save', side_effect=interrupt):
                with self.assertRaisesRegex(OSError, 'injected parent switch failure'):
                    plan.apply('install')
            self.assertEqual(parent.resolve(), source)
            self.assertEqual(history.read_bytes(), b'new fixture data')
            self.assertFalse((self.home/'.local/share/dots/bootstrap/nushell').exists())
            self.assertFalse(plan.receipt_path.exists())

    def test_setup_blocks_missing_shell_or_explicit_source_and_skips_other_absent_files(self):
        with mock.patch.dict(os.environ, self.env, clear=True):
            self.source.unlink()
            self.assertFalse(self.shell_plan().blocked)
            self.assertTrue(self.shell_plan('example').blocked)
            self.shell_mappings()
            source = self.repo/'shells/zsh/zshrc'
            source.unlink()
            self.assertTrue(self.shell_plan().blocked)
            self.assertFalse(self.shell_plan('fish').blocked)
            source.symlink_to('missing')
            self.assertTrue(self.shell_plan().blocked)
            self.assertFalse((self.home/'.state').exists())

    def test_durable_shell_rc_migrates_legacy_directory_and_undoes(self):
        from catalog import platform
        with mock.patch.dict(os.environ, self.env, clear=True):
            profile = platform()
            sources = json.loads((self.repo/'.dots/sources.json').read_text())
            sources['schema'] = 2
            sources['sources'][0]['roots'].append('shells')
            self.write('.dots/sources.json', sources)
            self.write('.dots/files.json', dict(schema=3, resources=[], renames={}))
            (self.repo/'profiles'/profile).mkdir(parents=True)
            self.write('profiles/'+profile+'/profile.json', dict(schema=1, id=profile, files=[
                dict(id='fish', app='fish', category='shell', strategy='copy',
                     source='${DOTS}/shells/bootstrap/config.fish', target='${CONFIG}/fish/config.fish')]))
            shutil.copytree(ROOT/'shells/bootstrap', self.repo/'shells/bootstrap')
            shutil.copytree(ROOT/'lib/dots/shell/bootstrap', self.repo/'lib/dots/shell/bootstrap')
            legacy = self.repo/'shells/fish'
            legacy.mkdir()
            (legacy/'fish_variables').write_text('fixture variable')
            (legacy/'fish_plugins').write_text('fixture plugin')
            (legacy/'existing').write_text('private customization')
            (legacy/'config.fish').write_text('original rc')
            dest = self.home/'.config/fish'
            dest.parent.mkdir(exist_ok=True)
            dest.symlink_to(legacy, target_is_directory=True)
            def plan(action):
                setup = Installation(self.repo)
                getattr(setup, 'plan_'+action)({'files'}, {'dots:fish'})
                return setup
            first = plan('install')
            self.assertFalse(first.blocked)
            self.assertEqual(dest.resolve(), legacy)
            first.apply('install')
            self.assertFalse((dest/'config.fish').is_symlink())
            self.assertEqual((dest/'existing').read_text(), 'private customization')
            self.assertEqual((legacy/'config.fish').read_text(), 'original rc')
            self.assertEqual(plan('install').operations, [])
            # A local addition keeps the directory and its checkout locator usable.
            (dest/'private.fish').write_text('echo custom')
            self.assertEqual(plan('uninstall').operations, [])
            (dest/'private.fish').unlink()
            original = (dest/'config.fish').read_bytes()
            (dest/'config.fish').write_text('# edited startup')
            self.assertEqual(plan('uninstall').operations, [])
            (dest/'config.fish').write_bytes(original)
            plan('uninstall').apply('uninstall')
            self.assertEqual(dest.resolve(), legacy)
            self.assertFalse((self.home/'.local/share/dots/bootstrap/locate.sh').exists())
            # Foreign linked directories cannot redirect writes into the user's sources.
            dest.unlink()
            dest.symlink_to(self.repo/'config', target_is_directory=True)
            self.assertTrue(plan('install').blocked)
            dest.unlink()
            dest.mkdir()
            rc = dest/'config.fish'
            rc.symlink_to(legacy/'config.fish')
            (dest/'fish_variables').write_text('existing user variables')
            plan('install').apply('install')
            self.assertFalse(rc.is_symlink())
            self.assertEqual((dest/'fish_variables').read_text(), 'existing user variables')
            self.assertEqual((dest/'fish_plugins').read_text(), 'fixture plugin')
            self.assertEqual(plan('install').operations, [])
            plan('uninstall').apply('uninstall')
            self.assertTrue(rc.is_symlink())
            self.assertFalse((dest/'fish_plugins').exists())

    def test_yazi_migrate_child_receipts_and_restore_original_payloads(self):
        self.yazi_profile()
        from backup_catalog import BackupPlan
        self.flavor.mkdir(mode=0o750)
        original_mode = self.flavor.stat().st_mode & 0o777
        flavor, syntax = self.flavor/'flavor.toml', self.flavor/'tmtheme.xml'
        flavor.write_text('my original flavor')
        legacy = Installation(self.repo)
        legacy.add('theme:yazi-flavor', flavor, link=self.active/'yazi/flavor.toml')
        legacy.add('theme:yazi-syntax', syntax, link=self.active/'yazi/tmtheme.xml')
        legacy.apply('install')
        # Real old receipts may spell a child via its app directory link.
        doc = self.receipt()
        doc['entries'][str(self.logical_flavor/flavor.name)] = doc['entries'].pop(str(flavor))
        legacy.receipt_path.write_text(json.dumps(doc))
        before = digest(self.flavor)
        first_id = doc['entries'][str(self.logical_flavor/flavor.name)]['backup_id']
        result = self.yazi_action('install')
        self.assertTrue(link_target_matches(self.flavor, self.active/'yazi'))
        self.assertEqual(set(self.receipt()['entries']), {str(self.flavor)})
        with self.assertRaisesRegex(ValueError, 'no separate uninstall receipt'):
            Installation(self.repo).plan_uninstall({'files','themes'}, {'theme:yazi-flavor'})
        self.assertIn(first_id, BackupPlan(self.state).protected())
        with self.assertRaisesRegex(ValueError, 'required for uninstall'):
            BackupPlan(self.state).delete([first_id])
        self.assertEqual(self.yazi_action('install')['status'], 'unchanged')
        store = Store(self.state)
        inverse, guards, catalogs = store.inverse(result['id'])
        store.apply('undo', inverse, guards, catalogs=catalogs, retain=True)
        self.assertEqual(digest(self.flavor), before)
        self.assertEqual(self.receipt(), doc)
        self.yazi_action('install')
        self.yazi_action('uninstall')
        self.assertFalse(self.flavor.is_symlink())
        self.assertEqual(self.flavor.stat().st_mode & 0o777, original_mode)
        self.assertEqual(flavor.read_text(), 'my original flavor')
        self.assertFalse(syntax.exists())
        self.assertNotIn(first_id, BackupPlan(self.state).protected())
        self.assertFalse(self.receipt()['entries'])

    def test_yazi_partially_owned_split_restores_relative_unowned_link(self):
        self.yazi_profile()
        self.flavor.mkdir()
        foreign = self.flavor/'tmtheme.xml'
        spelling = os.path.relpath(self.active/'yazi/tmtheme.xml', self.flavor)
        foreign.symlink_to(spelling)
        owner = Installation(self.repo)
        owner.add('theme:yazi-flavor', self.flavor/'flavor.toml', link=self.active/'yazi/flavor.toml')
        owner.apply('install')
        self.yazi_action('install')
        self.yazi_action('uninstall')
        self.assertEqual(list(self.flavor.iterdir()), [foreign])
        self.assertEqual(os.readlink(foreign), spelling)

    def test_yazi_setup_created_split_is_removed_and_observed_link_stays_unowned(self):
        self.yazi_profile()
        legacy = Installation(self.repo)
        for name, identity in [('flavor.toml','theme:yazi-flavor'), ('tmtheme.xml','theme:yazi-syntax')]:
            legacy.add(identity, self.flavor/name, link=self.active/'yazi'/name)
        legacy.apply('install')
        receipt = legacy.receipt_path.read_bytes()
        damaged = json.loads(receipt)
        damaged['entries'][str(self.flavor/'tmtheme.xml')]['backup'] = '0'*32
        legacy.receipt_path.write_text(json.dumps(damaged))
        with self.assertRaisesRegex(ValueError, 'original setup transaction is missing'):
            self.yazi_action('install')
        self.assertFalse(self.flavor.is_symlink())
        legacy.receipt_path.write_bytes(receipt)
        self.yazi_action('install')
        self.yazi_action('uninstall')
        self.assertFalse(os.path.lexists(self.flavor))
        self.flavor.symlink_to(os.path.relpath(self.active/'yazi', self.flavor.parent), target_is_directory=True)
        self.assertEqual(self.yazi_action('install')['status'], 'unchanged')
        self.assertFalse(self.receipt()['entries'])
        self.assertEqual(self.yazi_action('uninstall')['status'], 'unchanged')
        self.assertTrue(self.flavor.is_symlink())

    def test_yazi_unowned_split_and_previous_grouped_parent_restore_first_baseline(self):
        self.yazi_profile()
        self.flavor.mkdir()
        for name in ('flavor.toml','tmtheme.xml'):
            (self.flavor/name).symlink_to(self.active/'yazi'/name)
        before = digest(self.flavor)
        self.yazi_action('install')
        self.yazi_action('uninstall')
        self.assertEqual(digest(self.flavor), before)
        for child in self.flavor.iterdir():
            child.unlink()
        self.flavor.rmdir()
        self.flavor.symlink_to(self.active/'yazi', target_is_directory=True)
        legacy = Installation(self.repo)
        legacy.add('theme:yazi', self.flavor, managed=True, yazi_pair=True)
        legacy.entries[str(self.flavor)]['catalog_ids'] = ['theme:yazi-flavor', 'theme:yazi-syntax']
        legacy.apply('install')
        oldest = self.receipt()['entries'][str(self.flavor)]
        self.yazi_action('install')
        now = self.receipt()['entries'][str(self.flavor)]
        self.assertEqual([now[k] for k in ('before','backup','index','backup_id')],
                         [oldest[k] for k in ('before','backup','index','backup_id')])
        self.assertEqual(now['catalog_ids'], ['theme:yazi'])
        self.yazi_action('uninstall')
        self.assertTrue(link_target_matches(self.flavor, self.active/'yazi'))

    def test_yazi_refuses_unexpected_files_and_missing_first_backup(self):
        self.yazi_profile()
        self.flavor.mkdir()
        flavor = self.flavor/'flavor.toml'
        flavor.write_text('original')
        syntax = self.flavor/'tmtheme.xml'
        syntax.symlink_to(self.active/'yazi/tmtheme.xml')
        legacy = Installation(self.repo)
        legacy.add('theme:yazi-flavor', flavor, link=self.active/'yazi/flavor.toml')
        legacy.apply('install')
        before = self.receipt()
        extra = self.flavor/'README'
        extra.write_text('local edits')
        with self.assertRaisesRegex(ValueError, 'preserve and review'):
            self.yazi_action('install')
        self.assertEqual(extra.read_text(), 'local edits')
        extra.unlink()
        syntax.unlink()
        syntax.write_text('edited syntax')
        with self.assertRaisesRegex(ValueError, 'preserve and review'):
            self.yazi_action('install')
        self.assertEqual(syntax.read_text(), 'edited syntax')
        syntax.unlink()
        syntax.symlink_to(self.active/'yazi/tmtheme.xml')
        from backup_catalog import BackupPlan
        catalog = BackupPlan(self.state)
        payload = catalog.verified_payload(catalog.entry(before['entries'][str(flavor)]['backup_id']))
        payload.write_text('damaged backup')
        with self.assertRaisesRegex(ValueError, 'backup is missing or changed'):
            self.yazi_action('install')
        self.assertEqual(self.receipt(), before)
        self.assertFalse(self.flavor.is_symlink())

    @unittest.skipUnless(os.name == 'nt', 'native Windows restart argv and status')
    def test_source_restart_preserves_literal_arguments_and_child_status(self):
        entry = self.repo/'lib/dots/files/install.py'
        entry.parent.mkdir(parents=True)
        entry.write_text('import json,sys\nprint(json.dumps(sys.argv[1:]))\nprint("child diagnostic",file=sys.stderr)\nsys.exit(47)\n')
        arguments = ['install','--update','--with-source','nvim','--with-source=windows',
                     '--yes','--json','--resource','literal "雪"', '--resource','', '--resource=-dash']
        code = '''
import sys
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
import install
with patch.object(install, 'source_plan', return_value=[{}]), patch.object(install, 'update_sources'):
    sys.exit(install.main(sys.argv[2:]))
'''
        result = subprocess.run([sys.executable,'-B','-c',code,str(ROOT/'lib/dots/files'),*arguments],
                                env=self.env,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode, 47, result.stderr)
        self.assertEqual(json.loads(result.stdout), ['install','--yes','--json','--resource',
            'literal "雪"','--resource','','--resource=-dash'])
        self.assertIn('child diagnostic', result.stderr)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_dry_run_and_idempotent_install_restore(self):
        before = list(self.home.rglob('*'))
        plan = json.loads(self.cli('install','--dry-run','--json').stdout)
        self.assertEqual(plan['status'],'preview')
        self.assertEqual(list(self.home.rglob('*')),before)
        self.cli('install','--yes')
        self.assertTrue(self.target.is_symlink())
        first = self.receipt()
        self.assertEqual(json.loads(self.cli('install','--yes','--json').stdout)['status'],'unchanged')
        self.assertEqual(first,self.receipt())
        self.cli('uninstall','--yes')
        self.assertFalse(self.target.exists())
        self.assertFalse((self.home/'.config').exists())
        self.assertTrue(self.source.exists())
        self.assertFalse(self.receipt()['entries'])

    def test_fonts_command_install_and_restore(self):
        for name in ('fonts', 'fonts.ps1', 'nf', 'nf.ps1'):
            shutil.copy2(ROOT/'bin'/name, self.repo/'bin'/name)
        with mock.patch.dict(os.environ, self.env), mock.patch('install.platform', return_value='windows'):
            native = Installation(self.repo)
            native.plan_install()
            for name in ('fonts.ps1','nf.ps1'):
                operation = next(op for op in native.operations if Path(op['path']).name == name)
                self.assertIn(str(self.repo/'bin'/name).replace("'", "''"), operation['text'])
                self.assertNotIn('bash', operation['text'])
        commands = [self.home/'.local/bin'/(name + ('.ps1' if os.name=='nt' else '')) for name in ('fonts','nf')]
        commands[0].parent.mkdir(parents=True)
        for command in commands:command.write_text('Previous ' + command.name)
        self.cli('install', '--yes', '--component','core')
        if os.name != 'nt':
            for command in commands:self.assertEqual(command.resolve(),self.repo/'bin'/command.name)
        self.assertEqual(json.loads(self.cli('install','--yes','--json','--component','core').stdout)['status'],'unchanged')
        self.cli('uninstall','--yes','--component','core')
        for command in commands:self.assertEqual(command.read_text(),'Previous ' + command.name)

    def test_codex_usage_core_launcher_lifecycle(self):
        (self.repo/'scripts').mkdir()
        for name in ('codex-usage', 'codex-usage.ps1'):
            shutil.copy2(ROOT/'scripts'/name, self.repo/'scripts'/name)
        with mock.patch.dict(os.environ, self.env), mock.patch('install.platform', return_value='windows'):
            native = Installation(self.repo)
            native.plan_install(components=['core'])
            launcher = next(op for op in native.operations if Path(op['path']).name == 'codex-usage.ps1')
            self.assertIn(str(self.repo/'scripts/codex-usage.ps1').replace("'", "''"), launcher['text'])
        name = 'codex-usage.ps1' if os.name == 'nt' else 'codex-usage'
        target = self.home/'.local/bin'/name
        self.cli('install', '--component', 'core', '--yes')
        self.assertTrue(target.is_file())
        if os.name != 'nt':
            self.assertEqual(target.resolve(), self.repo/'scripts'/name)
        self.assertEqual(json.loads(self.cli('install', '--component', 'core', '--yes', '--json').stdout)['status'], 'unchanged')
        self.cli('uninstall', '--component', 'core', '--yes')
        self.assertFalse(target.exists())

    @unittest.skipIf(os.name == 'nt', 'Termux profile uses POSIX directory links')
    def test_termux_skill_preview_install_repeat_and_undo(self):
        profile = json.loads((ROOT/'profiles/termux/profile.json').read_text())
        skill = next(row for row in profile['files'] if row['id'] == 'termux-skill')
        sources = json.loads((ROOT/'.dots/sources.json').read_text())
        self.write('.dots/sources.json', dict(schema=sources['schema'], sources=[
            src for src in sources['sources'] if src['id'] == 'dots']))
        self.write('.dots/files.json', dict(schema=3, resources=[], renames={}))
        (self.repo/'profiles/termux').mkdir(parents=True)
        self.write('profiles/termux/profile.json', dict(schema=1, id='termux', files=[skill]))
        source = self.repo/'.codex/skills/dots-termux'
        shutil.copytree(ROOT/'.codex/skills/dots-termux', source)
        prefix = self.base/'prefix/usr'
        prefix.mkdir(parents=True)
        self.env.update(PREFIX=str(prefix), TERMUX__PREFIX=str(prefix), TERMUX_VERSION='fixture')
        target = self.home/'.codex/skills/dots-termux'
        sibling = target.with_name('personal')
        sibling.mkdir(parents=True)
        (sibling/'SKILL.md').write_text('unrelated')
        options = ('install', '--component', 'files', '--resource', 'dots:termux-skill', '--json')
        for occupied in (False, True):
            with self.subTest(occupied=occupied):
                if occupied:
                    target.mkdir()
                    (target/'SKILL.md').write_text('original skill')
                before = digest(self.home)
                preview = json.loads(self.cli(*options, '--dry-run').stdout)
                self.assertEqual(preview['status'], 'preview')
                row = next(r for r in preview['items'] if r['id'] == 'dots:termux-skill')
                self.assertEqual(row['status'], 'replace-with-backup' if occupied else 'create')
                self.assertEqual(row['target'], str(target))
                self.assertEqual(digest(self.home), before)
                result = json.loads(self.cli(*options, '--yes').stdout)
                self.assertTrue(target.is_symlink())
                self.assertEqual(target.resolve(), source)
                self.assertTrue((target/'SKILL.md').is_file())
                entries = self.receipt()['entries']
                self.assertEqual(set(entries), {str(target)})
                if occupied:
                    self.assertIn('backup_id', entries[str(target)])
                self.assertEqual(json.loads(self.cli(*options, '--yes').stdout)['status'], 'unchanged')
                store = Store(self.home/'.state/dots')
                ops, guards, catalogs = store.inverse(result['transaction'])
                store.apply('undo', ops, guards, retain=True, catalogs=catalogs)
                self.assertFalse(target.is_symlink())
                self.assertEqual(target.exists(), occupied)
                if occupied:
                    self.assertEqual((target/'SKILL.md').read_text(), 'original skill')
                self.assertEqual((sibling/'SKILL.md').read_text(), 'unrelated')
                self.assertTrue((source/'SKILL.md').is_file())

    def test_todo_command_and_skill_lifecycle(self):
        from profile_config import file_rows
        from profile_views import selected
        for name in ('todo', 'todo.ps1'):
            shutil.copy2(ROOT/'bin'/name, self.repo/'bin'/name)
        names = {'todo-skill': 'dots-todo', 'todo-planning-skill': 'dots-todo-planning',
                 'todo-maintenance-skill': 'dots-todo-maintenance'}
        definitions = []
        for platform in ('termux', 'linux', 'wsl', 'windows'):
            with mock.patch.dict(os.environ, self.env, clear=True):
                declarations = file_rows(ROOT, selected(ROOT, platform))
                resources = [dict(r, source=r['source'].removeprefix('${DOTS}/')) for _, _, r in declarations
                             if r['id'] in names and r['source'].startswith('${DOTS}/')]
            self.assertEqual({r['id'] for r in resources}, set(names))
            if definitions: self.assertEqual(resources, definitions)
            definitions = resources
        registry = {row['id']:row['platforms'] for row in json.loads((ROOT/'.dots/files.json').read_text())['resources']}
        definitions = [dict(row,platforms=registry['dots:'+row['id']]) for row in definitions]
        for name in names.values():
            shutil.copytree(ROOT/'.codex/skills'/name, self.repo/'.codex/skills'/name)
        sources = json.loads((self.repo/'.dots/sources.json').read_text())
        sources['sources'][0]['roots'].extend('.codex/skills/' + name for name in names.values())
        self.write('.dots/sources.json', sources)
        catalog = json.loads((self.repo/'.dots/files.json').read_text())
        catalog['resources'].extend(definitions)
        self.write('.dots/files.json', catalog)
        project_goals = self.repo/'.dots/todo.json'
        project_goals.write_text('{"schema": 1, "goals": []}\n')
        global_goals = self.home/'.state/dots/todo/global.json'
        global_goals.parent.mkdir(parents=True)
        global_goals.write_text('{"schema": 1, "goals": []}\n')
        with mock.patch.dict(os.environ, self.env), mock.patch('install.platform', return_value='windows'):
            native = Installation(self.repo)
            native.plan_install()
            operation = next(op for op in native.operations if Path(op['path']).name == 'todo.ps1')
            self.assertIn(str(self.repo/'bin/todo.ps1').replace("'", "''"), operation['text'])
            self.assertNotIn('bash', operation['text'])
            for name in names.values():
                self.assertTrue(any(Path(op['path']).name == name for op in native.operations))
        name = 'todo.ps1' if os.name == 'nt' else 'todo'
        command = self.home/'.local/bin'/name
        command.parent.mkdir(parents=True)
        command.write_text('Original command\n')
        original = self.home/'.codex/skills/dots-todo-planning'
        original.mkdir(parents=True)
        (original/'SKILL.md').write_text('Original planning skill\n')
        before = list(self.home.rglob('*'))
        self.cli('install', '--dry-run', '--json')
        self.assertEqual(before, list(self.home.rglob('*')))
        self.cli('install', '--yes')
        for name in names.values():
            self.assertEqual((self.home/'.codex/skills'/name).resolve(), self.repo/'.codex/skills'/name)
        if os.name != 'nt': self.assertEqual(command.resolve(), self.repo/'bin/todo')
        self.assertEqual(json.loads(self.cli('install', '--yes', '--json').stdout)['status'], 'unchanged')
        self.cli('uninstall', '--yes')
        self.assertEqual(command.read_text(), 'Original command\n')
        for name in names.values():
            if name != 'dots-todo-planning': self.assertFalse((self.home/'.codex/skills'/name).exists())
            self.assertTrue((self.repo/'.codex/skills'/name).exists())
        self.assertFalse(original.is_symlink())
        self.assertEqual((original/'SKILL.md').read_text(), 'Original planning skill\n')
        self.assertEqual(project_goals.read_text(), '{"schema": 1, "goals": []}\n')
        self.assertEqual(global_goals.read_text(), '{"schema": 1, "goals": []}\n')

    def test_backup_survives_reconciliation(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text('before installation')
        self.cli('install','--yes')
        first = self.receipt()['entries'][str(self.target)]
        self.source.write_text('updated repository')
        self.cli('install','--yes')
        self.assertEqual(first,self.receipt()['entries'][str(self.target)])
        self.cli('uninstall','--yes')
        self.assertEqual(self.target.read_text(),'before installation')
        self.assertEqual(self.source.read_text(),'updated repository')

    def test_preserves_preexisting_matching_link_and_user_drift(self):
        self.target.parent.mkdir(parents=True)
        self.target.symlink_to(self.source)
        self.cli('install','--yes')
        self.assertNotIn(str(self.target),self.receipt()['entries'])
        self.cli('uninstall','--yes')
        self.assertTrue(self.target.is_symlink())
        self.target.unlink()
        self.cli('install','--yes')
        self.target.unlink()
        self.target.write_text('user replacement')
        result=json.loads(self.cli('uninstall','--yes','--json',ok=False).stdout)
        self.assertEqual(result['status'],'incomplete')
        self.assertEqual(self.target.read_text(),'user replacement')
        self.assertIn(str(self.target),self.receipt()['entries'])

    def test_reviewed_foreign_link_is_backed_up_and_restored(self):
        self.target.parent.mkdir(parents=True)
        missing = self.home/'missing'
        self.target.symlink_to(missing)
        original_link = os.readlink(self.target)
        self.cli('install','--yes')
        self.assertEqual(self.target.resolve(), self.source)
        entry = self.receipt()['entries'][str(self.target)]
        self.assertIn('backup_id', entry)
        self.cli('uninstall','--yes')
        self.assertEqual(os.readlink(self.target), original_link)

    def test_catalog_drift_after_preview(self):
        with mock.patch.dict(os.environ,self.env,clear=True):
            install=Installation(self.repo)
            install.plan_install()
            self.write('.dots/files.json',dict(schema=1,repository='dots',resources=[]))
            with self.assertRaisesRegex(ValueError,'changed after preview'):
                install.apply('install')
        self.assertFalse(self.target.exists())

    def test_failure_rolls_back_links_and_receipt(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text('original')
        with mock.patch.dict(os.environ,self.env,clear=True):
            install=Installation(self.repo)
            install.plan_install()
            save=install.store.save
            failed=False
            def fail(doc):
                nonlocal failed
                save(doc)
                if not failed and doc['status']=='applying' and any(e['phase']=='done' for e in doc['operations']):
                    failed=True
                    raise OSError('injected failure')
            with mock.patch.object(install.store,'save',side_effect=fail):
                with self.assertRaisesRegex(OSError,'injected failure'):
                    install.apply('install')
        self.assertEqual(self.target.read_text(),'original')
        self.assertFalse((self.home/'.state/dots/installation.json').exists())

    def test_undo_install_restores_receipt(self):
        result=json.loads(self.cli('install','--yes','--json').stdout)
        store=Store(self.home/'.state/dots')
        ops,guards,catalogs=store.inverse(result['transaction'])
        store.apply('undo',ops,guards,retain=True,catalogs=catalogs)
        self.assertFalse(self.target.exists())
        self.assertFalse((self.home/'.state/dots/installation.json').exists())

    def test_declined_noninteractive_and_bad_options(self):
        self.cli('install',ok=False)
        self.cli('uninstall','--update',ok=False)
        self.assertFalse((self.home/'.state').exists())

    def git(self, root, *args):
        result=subprocess.run(['git','-C',str(root),*args],env=self.env,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        return result.stdout.strip()

    def git_fixture(self):
        # The updated child controller must have its full dependency closure.
        # Omit publishers so this fixture cannot activate application themes.
        shutil.copytree(ROOT/'lib/dots', self.repo/'lib/dots',
                        ignore=shutil.ignore_patterns('setup.bash','setup.py','__pycache__','*.pyc'))
        self.git(self.repo,'init','--initial-branch=main')
        self.git(self.repo,'config','user.email','fixture@example.invalid')
        self.git(self.repo,'config','user.name','Fixture')
        self.git(self.repo,'add','.')
        self.git(self.repo,'commit','-m','Initial fixture')
        remote=self.base/'remote.git'
        self.git(self.base,'clone','--bare',str(self.repo),str(remote))
        self.git(self.repo,'remote','add','origin',str(remote))
        self.git(self.repo,'fetch','origin')
        self.git(self.repo,'branch','--set-upstream-to=origin/main')
        author=self.base/'author'
        self.git(self.base,'clone',str(remote),str(author))
        self.git(author,'config','user.email','fixture@example.invalid')
        self.git(author,'config','user.name','Fixture')
        return author

    def test_update_fast_forward_and_original_backup(self):
        author=self.git_fixture()
        self.target.parent.mkdir(parents=True)
        self.target.write_text('pre-install')
        self.cli('install','--yes')
        (author/'config/example/settings').write_text('remote update')
        self.git(author,'add','.')
        self.git(author,'commit','-m','Update fixture')
        self.git(author,'push','origin','HEAD:refs/heads/main')
        oldhead=self.git(self.repo,'rev-parse','HEAD')
        oldfetch=(self.repo/'.git/FETCH_HEAD').read_bytes()
        self.cli('install','--update','--dry-run')
        self.assertEqual(oldfetch,(self.repo/'.git/FETCH_HEAD').read_bytes())
        self.assertEqual(oldhead,self.git(self.repo,'rev-parse','HEAD'))
        result=self.cli('install','--update','--yes','--verbose')
        self.assertIn('Unchanged',result.stderr)  # Survives the updated Python process.
        self.assertEqual(self.target.read_text(),'remote update')
        self.cli('uninstall','--yes')
        self.assertEqual(self.target.read_text(),'pre-install')

    def test_update_dirty_and_diverged_refused(self):
        author=self.git_fixture()
        self.source.write_text('dirty')
        self.cli('install','--update','--yes',ok=False)
        self.assertEqual(self.source.read_text(),'dirty')
        self.git(self.repo,'add','.')
        self.git(self.repo,'commit','-m','Local branch')
        (author/'remote-only').write_text('remote')
        self.git(author,'add','.')
        self.git(author,'commit','-m','Diverge')
        self.git(author,'push','origin','HEAD:refs/heads/main')
        head=self.git(self.repo,'rev-parse','HEAD')
        self.cli('install','--update','--yes',ok=False)
        self.assertEqual(head,self.git(self.repo,'rev-parse','HEAD'))
        self.assertFalse(self.target.exists())

    def test_update_preserves_ignored_content(self):
        (self.repo/'.gitignore').write_text('private-file\n')
        author=self.git_fixture()
        (self.repo/'private-file').write_text('local content')
        (author/'private-file').write_text('remote content')
        self.git(author,'add','--force','private-file')
        self.git(author,'commit','-m','Add formerly ignored path')
        self.git(author,'push','origin','HEAD:refs/heads/main')
        head=self.git(self.repo,'rev-parse','HEAD')
        self.cli('install','--update','--yes',ok=False)
        self.assertEqual((self.repo/'private-file').read_text(),'local content')
        self.assertEqual(head,self.git(self.repo,'rev-parse','HEAD'))

    def test_source_drift_after_preview(self):
        with mock.patch.dict(os.environ,self.env,clear=True):
            install=Installation(self.repo)
            install.plan_install()
            self.source.write_text('changed')
            with self.assertRaisesRegex(ValueError,'changed after preview'):
                install.apply('install')
        self.assertFalse(self.target.exists())

    def test_interrupted_transaction_recovers_before_retry(self):
        code = '''
import os,sys
sys.path.insert(0,sys.argv[1])
from install import Installation
p=Installation(os.environ['DOTS']);p.plan_install()
save=p.store.save
def crash(doc):
    save(doc)
    if doc['status']=='applying' and any(e['phase']=='done' for e in doc['operations']):
        os._exit(17)
p.store.save=crash
p.apply('install')
'''
        result=subprocess.run([sys.executable,'-B','-c',code,str(ROOT/'lib/dots/files')],env=self.env,capture_output=True,text=True)
        self.assertEqual(result.returncode,17,result.stderr)
        self.cli('install','--yes',ok=False)
        store=Store(self.home/'.state/dots')
        doc=store.records()[0]
        store.recover(doc['id'])
        self.assertFalse(self.target.exists())
        self.cli('install','--yes')
        self.assertTrue(self.target.is_symlink())

    def test_link_capability_refusal_preserves_existing_config(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text('before')
        with mock.patch.dict(os.environ,self.env,clear=True):
            install=Installation(self.repo)
            install.plan_install()
            with mock.patch.object(Path,'symlink_to',side_effect=OSError('link privilege unavailable')):
                with self.assertRaisesRegex(ValueError,'symbolic links unavailable'):
                    install.apply('install')
        self.assertEqual(self.target.read_text(),'before')
        self.assertFalse((self.home/'.state/dots/installation.json').exists())

    def test_optional_source_download_is_explicit_and_nonrecursive(self):
        if not shutil.which('git'):
            self.skipTest('Git unavailable')
        author=self.git_fixture()
        child=self.base/'child'
        child.mkdir()
        self.git(child,'init','--initial-branch=main')
        self.git(child,'config','user.email','fixture@example.invalid')
        self.git(child,'config','user.name','Fixture')
        (child/'.dots').mkdir()
        (child/'settings').write_text('optional config')
        (child/'.dots/files.json').write_text(json.dumps(dict(schema=1,repository='nvim',resources=[dict(id='optional',app='nvim',category='config',source='settings',target='${CONFIG}/optional',strategy='link',platforms=['termux','linux','wsl','windows'])])))
        self.git(child,'add','.')
        self.git(child,'commit','-m','Optional fixture')
        nested=self.base/'nested source'
        nested.mkdir()
        self.git(nested,'init','--initial-branch=main')
        self.git(nested,'config','user.email','fixture@example.invalid')
        self.git(nested,'config','user.name','Fixture')
        (nested/'sentinel').write_text('nested source must stay uninitialized')
        self.git(nested,'add','.')
        self.git(nested,'commit','-m','Nested fixture')
        self.git(child,'-c','protocol.file.allow=always','submodule','add',str(nested),'nested')
        self.git(child,'commit','-am','Record nested fixture')
        self.git(self.repo,'-c','protocol.file.allow=always','submodule','add',str(child),'optional')
        sources=json.loads((self.repo/'.dots/sources.json').read_text())
        sources['sources'].append(dict(id='nvim',path='optional',platforms=['termux','linux','wsl','windows'],roots=['.']))
        self.write('.dots/sources.json',sources)
        self.git(self.repo,'add','.')
        self.git(self.repo,'commit','-m','Record optional source')
        pin=self.git(self.repo,'rev-parse','HEAD:optional')
        # A fresh clone has no cached optional checkout. Advancing its source
        # proves acquisition uses the parent's pin rather than the remote tip.
        fresh=self.base/'fresh checkout space 雪'
        self.git(self.base,'clone',str(self.repo),str(fresh))
        self.repo=fresh
        self.env['DOTS']=str(fresh)
        self.source=fresh/'config/example/settings'
        self.assertFalse((fresh/'.git/modules/optional').exists())
        (child/'settings').write_text('unrecorded upstream change')
        self.git(child,'commit','-am','Advance optional upstream')
        self.assertNotEqual(self.git(child,'rev-parse','HEAD'),pin)
        self.cli('install','--yes')
        self.assertFalse((self.repo/'optional/.git').exists())
        self.cli('install','--with-source','nvim','--dry-run')
        self.assertFalse((self.repo/'optional/.git').exists())
        # Local fixture transport is enabled for this test only.
        self.env['GIT_ALLOW_PROTOCOL']='file'
        self.cli('install','--with-source','nvim','--yes')
        self.assertEqual((self.home/'.config/optional').read_text(),'optional config')
        self.assertEqual(self.git(self.repo/'optional','rev-parse','HEAD'),pin)
        self.assertFalse((self.repo/'optional/nested/.git').exists())
        self.assertFalse((self.repo/'optional/nested/sentinel').exists())

    def theme_fixture(self):
        for name in ('lib', 'themes', 'default'):
            shutil.copytree(ROOT/name, self.repo/name, symlinks=True)
        (self.repo/'config/fsh').mkdir()
        shutil.copy2(ROOT/'config/fsh/README.md', self.repo/'config/fsh/README.md')
        doc=json.loads((self.repo/'.dots/files.json').read_text())
        doc['resources'].append(dict(id='fsh',source='config/fsh',target='${CONFIG}/fsh',strategy='directory-link',app='fsh',category='config',platforms=['termux','linux','wsl']))
        self.write('.dots/files.json',doc)

    def test_eza_setup_respects_destination_and_restore(self):
        self.theme_fixture()
        source = self.repo / 'config/eza'
        source.mkdir()
        (source / 'reference.yml').write_text('colourful: true\n')
        doc = json.loads((self.repo / '.dots/files.json').read_text())
        doc['resources'].append(dict(id='eza', source='config/eza',
            target='${APP_CONFIG:eza}' if os.name == 'nt' else '${CONFIG}/eza',
            strategy='directory-link', app='eza', category='config',
            platforms=['termux','linux','wsl','windows']))
        self.write('.dots/files.json', doc)
        if os.name != 'nt':
            self.env['EZA_CONFIG_DIR'] = str(self.home / 'other eza')
            preview = self.cli('install', '--dry-run', '--json').stdout
            self.assertNotIn(str(source / 'theme.yml'), preview)
            self.env.pop('EZA_CONFIG_DIR')
        self.cli('install', '--yes')
        target = source / 'theme.yml'
        self.assertTrue(target.is_symlink())
        self.assertIn('colourful: true', target.read_text())
        self.cli('uninstall', '--yes')
        self.assertFalse(target.is_symlink())
        self.assertEqual((source / 'reference.yml').read_text(), 'colourful: true\n')

    def test_leaf_setup_two_connectors_and_restore(self):
        self.theme_fixture()
        source = self.repo / 'config/leaf'
        source.mkdir()
        (source / 'config.toml').write_text('theme = "themes/dots.toml"\n')
        doc = json.loads((self.repo / '.dots/files.json').read_text())
        doc['resources'].append(dict(id='leaf', source='config/leaf',
            target='${APP_CONFIG:leaf}' if os.name == 'nt' else '${CONFIG}/leaf',
            strategy='directory-link', app='leaf', category='config',
            platforms=['termux','linux','wsl','windows']))
        self.write('.dots/files.json', doc)
        self.env['DOTS_APP_LEAF_CONFIG'] = str(self.home / 'other leaf')
        preview = self.cli('install', '--dry-run', '--json').stdout
        if os.name != 'nt':
            self.assertNotIn(str(source / 'themes/dots.toml'), preview)
        self.env.pop('DOTS_APP_LEAF_CONFIG')
        self.cli('install', '--yes')
        ui = source / 'themes/dots.toml'
        syntax = source / 'themes/dots.tmTheme'
        self.assertTrue(ui.is_symlink())
        self.assertTrue(syntax.is_symlink())
        self.assertIn('syntax = "dots.tmTheme"', ui.read_text())
        self.assertIn('<plist', syntax.read_text())
        self.assertEqual(json.loads(self.cli('install','--yes','--json').stdout)['status'], 'unchanged')
        self.cli('uninstall', '--yes')
        self.assertFalse(ui.is_symlink())
        self.assertFalse(syntax.is_symlink())
        self.assertEqual((source / 'config.toml').read_text(), 'theme = "themes/dots.toml"\n')

    @unittest.skipIf(os.name == 'nt', 'POSIX theme publication')
    def test_legacy_vivid_setup_notice_json_and_repeat(self):
        self.theme_fixture()
        install_vivid(self.repo/'bin')
        self.env['PATH'] = str(self.repo/'bin') + os.pathsep + self.env['PATH']
        self.env['DOTS_COLOR'] = self.env['DOTS_ICONS'] = 'always'
        preview = self.cli('install', '--dry-run', '--json')
        self.assertEqual(json.loads(preview.stdout)['status'], 'preview')
        self.assertNotIn('compatibility mode', preview.stderr)
        self.assertFalse((self.home/'.state').exists())
        result = self.cli('install', '--yes', '--json')
        self.assertEqual(json.loads(result.stdout)['status'], 'complete')
        self.assertEqual(result.stderr.count('Vivid compatibility mode'), 1)
        self.assertNotIn('\x1b', result.stderr + result.stdout)
        active = self.home/'.state/dots/current/theme'
        self.assertEqual((self.home/'.config/fsh/dots.ini').resolve(), active.resolve()/'fsh.ini')
        self.assertTrue((active/'fsh.ini').is_file())
        doc = json.loads((active/'colors.json').read_text())
        for kind in ('tw', 'ow'):
            style = doc['ls_rules']['types'][kind]['style']
            self.assertTrue(style['bold'] and style['underline'])
        receipt = self.receipt()
        repeated = self.cli('install', '--yes', '--json')
        self.assertEqual(json.loads(repeated.stdout)['status'], 'unchanged')
        self.assertNotIn('compatibility mode', repeated.stderr)
        self.assertEqual(self.receipt(), receipt)

    @unittest.skipIf(os.name == 'nt', 'POSIX theme publication')
    def test_legacy_vivid_setup_human_notice_and_custom_failure(self):
        self.theme_fixture()
        install_vivid(self.repo/'bin')
        self.env['PATH'] = str(self.repo/'bin') + os.pathsep + self.env['PATH']
        self.env['DOTS_COLOR'] = 'always'
        result = self.cli('install', '--yes')
        self.assertEqual(result.stderr.count('Vivid compatibility mode'), 1)
        self.assertRegex(result.stderr, r'\x1b\[[0-9;]+mVivid compatibility mode\x1b\[0m')
        active = self.home/'.state/dots/current/theme'
        previous = active.resolve(); receipt = self.receipt()
        template = self.home/'.config/dots/themed/vivid.yml.tpl'
        template.parent.mkdir(parents=True)
        theme = json.loads((active/'vivid.yml').read_text())
        theme['archives']['font-style'] = ['bold', 'underline']
        template.write_text(json.dumps(theme, indent=2))
        result = self.cli('install', '--yes', ok=False)
        self.assertIn(str(template), result.stderr)
        self.assertIn('Vivid 0.9.0', result.stderr)
        self.assertEqual(active.resolve(), previous)
        self.assertEqual(self.receipt(), receipt)

    @unittest.skipIf(os.name == 'nt', 'POSIX fresh-checkout publication')
    @unittest.skipUnless(shutil.which('git'), 'Git required to enumerate tracked sources')
    def test_fresh_checkout_wsl_setup_connectors_check_and_restore(self):
        self.full_checkout_lifecycle()

    @unittest.skipIf(os.name == 'nt', 'POSIX complete-checkout lifecycle')
    def test_full_checkout_bundled_install_repeat_and_restore(self):
        self.full_checkout_lifecycle(bundled_only=True)

    @unittest.skipIf(os.name == 'nt', 'POSIX Termux-profile full-checkout lifecycle')
    @unittest.skipUnless(shutil.which('git'), 'Git required to enumerate tracked sources')
    def test_fresh_checkout_termux_setup_connectors_check_and_restore(self):
        # A non-Android POSIX host is explicitly a profile simulation. Native
        # Termux acceptance must run this same case on the phone independently.
        self.full_checkout_lifecycle(profile='termux')

    def full_checkout_lifecycle(self, bundled_only=False, profile='wsl'):
        self.assertIn(profile, ('wsl', 'termux'))
        # Copy only versioned public inputs, never ignored connectors or local
        # submodule contents. Include this change's new source files before commit.
        names=set(subprocess.check_output(['git','-C',str(ROOT),'ls-files','--cached','--others','--exclude-standard','-z','--',
            '.dots','.codex/skills/dots-termux','.codex/skills/dots-todo','.codex/skills/dots-todo-planning',
            '.codex/skills/dots-todo-maintenance','bin','lib','plugins','default','themes','config','shells','ruby',
            'install.sh','uninstall.sh']).decode().rstrip('\0').split('\0'))
        # Profile implementations and visual inputs accompany the core registry.
        for filename in ('profile.json','config.json','colors.toml','icons.toml'):
            names.update(str(p.relative_to(ROOT)) for p in (ROOT/'profiles').glob('*/'+filename))
        names.update(('config/fsh/README.md','default/themed/eza.yml.tpl','default/themed/television.toml.tpl','default/themed/leaf.toml.tpl','lib/dots/themes/generation.bash',
                      'lib/dots/files/events.py', 'lib/dots/verbose.bash', 'lib/dots/files/app_paths.py'))
        names.update(str(p.relative_to(ROOT)) for p in (ROOT/'lib/dots/metadata').glob('*.meta'))
        external_termux_links = {'profiles/termux/config/termux/colors.properties',
                                'profiles/termux/config/termux/shell'}
        if profile == 'termux':
            names.update(subprocess.check_output(['git','-C',str(ROOT),'ls-files','-z','--',
                'profiles/termux/config','man']).decode().rstrip('\0').split('\0'))
        shutil.rmtree(self.repo)
        self.repo.mkdir()
        for name in sorted(names):
            source=ROOT/name
            if private_shell_input(source):
                continue
            if source.is_dir() and not source.is_symlink():
                continue  # An uninitialized optional submodule is not a source.
            if not source.exists() and not source.is_symlink():
                continue
            target=self.repo/name
            target.parent.mkdir(parents=True,exist_ok=True)
            if source.is_symlink():
                link=os.readlink(source)
                if name in external_termux_links and os.path.isabs(link):
                    continue  # Never follow the shipped phone-local links.
                self.assertFalse(os.path.isabs(link),name)
                self.assertTrue(Path(os.path.abspath(target.parent/link)).is_relative_to(self.repo),name)
                target.symlink_to(link)
            else:
                shutil.copy2(source,target)
        termux_version = self.env.get('TERMUX_VERSION') or 'fixture'
        self.env={k:v for k,v in self.env.items() if k in (
            'PATH','TERMUX__PREFIX','LD_PRELOAD','LD_LIBRARY_PATH','TMPDIR','TMP','TEMP','HOME','USERPROFILE',
            'DOTS','XDG_CONFIG_HOME','XDG_STATE_HOME','XDG_DATA_HOME','XDG_CACHE_HOME',
            'XDG_RUNTIME_DIR','LANG','LC_ALL','LC_CTYPE','PYTHONNOUSERSITE','PYTHONUTF8','PYTHONIOENCODING',
            'CODEX_HOME','CLAUDE_CONFIG_DIR','PI_CODING_AGENT_DIR','GIT_CONFIG_GLOBAL','GIT_CONFIG_NOSYSTEM',
            'GIT_TERMINAL_PROMPT','GIT_EXEC_PATH','DOTS_COLOR','DOTS_ICONS','TERM','PYTHONDONTWRITEBYTECODE')}
        # On Android, both fixtures need the shebang adapter. A private prefix
        # keeps it available without forcing platform detection to choose Termux.
        if profile == 'termux' or self.env.get('TERMUX__PREFIX'):
            prefix = self.base/'prefix/usr'
            bindir = prefix/'bin'
            bindir.mkdir(parents=True)
            # Termux's shebang redirection must find native env/interpreters
            # beneath the owned prefix, without exposing its real package tree.
            for name in ('env', 'sh', 'bash', 'python', 'python3'):
                native = sys.executable if name in ('python', 'python3') else shutil.which(name, path=self.env['PATH'])
                self.assertTrue(native, 'required native runtime: '+name)
                (bindir/name).symlink_to(native)
            self.env['TERMUX__PREFIX'] = str(prefix)
            self.env['PATH'] = str(bindir)+os.pathsep+self.env['PATH']
        if profile == 'termux':
            self.env.update(PREFIX=str(prefix), TERMUX_VERSION=termux_version)
        else:
            self.env['WSL_DISTRO_NAME']='Fixture'
        self.env['DOTS_PROGRESS']='never'
        from platform_info import detect
        self.assertEqual(detect(env=self.env)['platform'], profile,
                         'the selected profile must match the owned prefix/runtime fixture')
        templates=self.base/'git-templates'; templates.mkdir()
        hooks=self.base/'git-hooks'; hooks.mkdir()
        build_tmp=self.base/'build-tmp'; build_tmp.mkdir()
        self.env.update(GIT_ALLOW_PROTOCOL='file', GIT_TEMPLATE_DIR=str(templates),
                        GIT_CONFIG_COUNT='5', GIT_CONFIG_KEY_0='core.hooksPath', GIT_CONFIG_VALUE_0=str(hooks),
                        GIT_CONFIG_KEY_1='commit.gpgsign', GIT_CONFIG_VALUE_1='false',
                        GIT_CONFIG_KEY_2='tag.gpgsign', GIT_CONFIG_VALUE_2='false',
                        GIT_CONFIG_KEY_3='gc.auto', GIT_CONFIG_VALUE_3='0',
                        GIT_CONFIG_KEY_4='maintenance.auto', GIT_CONFIG_VALUE_4='false',
                        GOENV='off', GOWORK='off', GOTOOLCHAIN='local', GOPROXY='off', GOSUMDB='off',
                        GOVCS='*:off', CGO_ENABLED='0', GOTMPDIR=str(build_tmp))
        legacy_bin = self.base/'legacy-bin'
        legacy_bin.mkdir()
        install_vivid(legacy_bin)
        self.env['PATH'] = str(legacy_bin) + os.pathsep + self.env['PATH']
        self.assertEqual(list((self.repo/'config/fsh').iterdir()),[self.repo/'config/fsh/README.md'])
        def snapshot(root):
            result = {}
            for path in root.rglob('*'):
                info = path.lstat()
                content = ('link', os.readlink(path)) if path.is_symlink() else (
                    ('directory',) if path.is_dir() else ('file', path.read_bytes()))
                result[str(path.relative_to(root))] = (info.st_mode, content)
            return result
        originals = {}
        if profile == 'termux':
            originals = {
                self.home/'.termux/colors.properties': b'# Original owned terminal colors\nbackground=#010203\n',
                self.home/'.termux/preserved-note': b'Original owned terminal directory\n',
                prefix/'share/figlet/dots.flf': b'Original owned Figlet font\n',
                prefix/'share/figlet/dots-mixed.flf': b'Original owned mixed Figlet font\n',
                prefix/'share/man/man1/dots.1': b'Original owned manual\n',
            }
            for path, data in originals.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            before_home, before_prefix = snapshot(self.home), snapshot(prefix)
            termux_source = self.repo/'profiles/termux/config/termux'
            self.assertTrue(termux_source.is_dir())
            self.assertFalse(os.path.lexists(termux_source/'colors.properties'))
            self.assertFalse(os.path.lexists(termux_source/'shell'))
            (termux_source/'colors.properties').write_bytes(b'# Owned source color baseline\nbackground=#040506\n')
            before_source = snapshot(self.repo)
        def run(script,*args):
            preparation=['--offline'] if script == 'install.sh' else []
            result=subprocess.run(['sh',str(self.repo/script),*args,*preparation,'--json'],env=self.env,
                                  capture_output=True,text=True,timeout=600)
            self.assertEqual(result.returncode,0,result.stderr + result.stdout)
            self.assertNotIn('\x1b',result.stdout)
            doc = json.loads(result.stdout)
            # Refuse a bad preview before any subsequent apply is launched.
            for row in doc['items']:
                if row.get('target'):
                    target = Path(row['target'])
                    self.assertTrue(target.is_absolute() and target.is_relative_to(self.base)
                                    and target.resolve().is_relative_to(self.base), row)
            return doc
        preview=run('install.sh','--dry-run')
        self.assertEqual(preview['platform'],profile)
        if profile == 'termux':
            self.assertEqual(snapshot(self.home), before_home)
            self.assertEqual(snapshot(prefix), before_prefix)
            self.assertEqual(snapshot(self.repo), before_source)
            mapping = next(r for r in preview['items'] if r['id']=='termux:termux')
            self.assertEqual(Path(mapping['target']), self.home/'.termux')
            self.assertEqual(set(preview['components']), {'core','files','themes','anodize','blastoff','pkgs'})
        else:
            self.assertEqual(list(self.home.iterdir()),[])
        fsh=next(row for row in preview['items'] if row['id']=='dots:fsh')
        self.assertEqual(fsh['status'],'create')
        # Go telemetry is controlled by a file, not a GOTELEMETRY env override.
        # Seed it only after the no-write preview assertion and before compilation.
        telemetry=self.home/'.config/go/telemetry'
        telemetry.mkdir(parents=True)
        (telemetry/'mode').write_text('off\n', encoding='utf-8')
        result=run('install.sh','--yes')
        active=self.home/'.state/dots/current/theme'
        first_receipt = self.receipt()
        self.assertEqual((self.home/'.local/bin/patina').resolve(), self.repo/'bin/patina')
        if profile == 'termux':
            self.assertEqual((self.home/'.termux').resolve(), termux_source)
            self.assertTrue((termux_source/'colors.properties').is_symlink())
            self.assertEqual((self.home/'.termux/colors.properties').resolve(), (active/'termux.properties').resolve())
            self.assertIn(str(termux_source/'colors.properties'), first_receipt['entries'])
            self.assertNotIn(str(self.home/'.termux/colors.properties'), first_receipt['entries'])
            for name in ('dots', 'dots-mixed'):
                self.assertEqual((prefix/('share/figlet/'+name+'.flf')).resolve(),
                                 self.repo/('config/figlet/'+name+'.flf'))
            self.assertEqual((prefix/'share/man/man1/dots.1').resolve(), self.repo/'man/dots.1')
            binary = self.repo/'plugins/anodize/engine/.build/anodize-engine'
            self.assertTrue(binary.is_file())
            self.assertTrue(os.access(binary, os.X_OK))
            for target in first_receipt['entries']:
                self.assertTrue(Path(target).is_relative_to(self.base)
                                and Path(target).resolve().is_relative_to(self.base), target)
        self.assertTrue((self.home/'.config/fsh').is_symlink())
        self.assertTrue((self.home/'.config/fsh/dots.ini').is_file())
        manifest = json.loads((self.repo/'profiles'/profile/'profile.json').read_text())
        for mapping in manifest['files']:
            if not mapping['source'].startswith('${THEME}/'):
                continue
            artifact = mapping['source'].removeprefix('${THEME}/')
            row = next((r for r in result['items'] if r['id'] == 'theme:'+mapping['id']), None)
            if row and row['status'] != 'skipped':
                self.assertTrue(Path(row['target']).is_symlink(), mapping['id'])
                self.assertTrue(Path(row['target']).exists(), mapping['id'])
                self.assertTrue((active/artifact).exists(), mapping['id'])
        for template in (self.repo/'default/themed').glob('*.tpl'):
            self.assertTrue((active/template.name[:-4]).is_file(),template.name)
        self.assertFalse((self.repo/'config/btop/themes/dots.theme').exists())  # Stashed.
        self.assertFalse((self.repo/'config/nvim/.git').exists())
        check=subprocess.run([sys.executable,'-B',str(self.repo/'lib/dots/files/check.py'),
                              '--dry-run','--json','--app','fsh'],env=self.env,capture_output=True,text=True)
        self.assertEqual(check.returncode,0,check.stderr)
        self.assertNotIn('"eligible": true',check.stdout)
        self.assertIn('dots:fsh',check.stdout)
        repeated = run('install.sh','--yes')
        changes = [row for row in repeated['items'] if row['status'] not in ('unchanged', 'skipped')]
        if bundled_only:
            # Keep the strict whole-theme check above. Its baseline fingerprint
            # failure must not prevent verifying the new applications' removal.
            self.assertTrue(all(row['id'].startswith('theme:') for row in changes), changes)
            for app in ('blastoff', 'pkgs'):
                assets = [row for row in repeated['items'] if row['id'].startswith('dots:'+app+':')]
                self.assertGreaterEqual(len(assets), 4)
                self.assertTrue(all(row['status'] == 'unchanged' for row in assets), assets)
        else:
            self.assertEqual(repeated['status'], 'unchanged', json.dumps(changes, indent=2))
        if profile == 'termux':
            self.assertEqual(self.receipt(), first_receipt)
            for app in ('blastoff', 'pkgs'):
                assets = [row for row in repeated['items'] if row['id'].startswith('dots:'+app+':')]
                self.assertGreaterEqual(len(assets), 4)
                self.assertTrue(all(row['status']=='unchanged' for row in assets), assets)
        run('uninstall.sh','--yes')
        if profile == 'termux':
            self.assertFalse(self.receipt()['entries'])
            self.assertFalse((self.home/'.termux').is_symlink())
            for path, data in originals.items():
                self.assertFalse(path.is_symlink(), str(path))
                self.assertEqual(path.read_bytes(), data)
            self.assertEqual(snapshot(prefix), before_prefix)
            self.assertEqual(snapshot(self.repo), before_source)
            self.assertFalse(active.exists())
        self.assertFalse((self.home/'.config/fsh').is_symlink())
        self.assertFalse((self.repo/'config/fsh/dots.ini').is_symlink())
        self.assertTrue((self.repo/'config/fsh/README.md').is_file())
        for app in ('blastoff', 'pkgs'):
            self.assertFalse((self.home/'.local/bin'/app).exists())
            self.assertTrue((self.repo/'bin'/app).is_file())

    @unittest.skipIf(os.name == 'nt', 'POSIX theme publication')
    def test_theme_output_and_pointer_repair_retains_baseline(self):
        self.theme_fixture()
        self.cli('install','--yes')
        active=self.home/'.state/dots/current/theme'
        initial=active.resolve()
        baseline=self.receipt()['entries'][str(active)]['before']
        for relative in ('fsh.ini', 'colors.json', 'yazi/tmtheme.xml'):
            with self.subTest(artifact=relative):
                old=active.resolve()
                (old/relative).unlink()
                preview=json.loads(self.cli('install','--dry-run','--json').stdout)
                row=next(r for r in preview['items'] if r['id']=='theme:catppuccin-mocha')
                self.assertEqual(row['status'],'prepare')
                self.assertIn(relative,row['target'])
                self.assertEqual(active.resolve(),old)
                self.assertFalse((old/relative).exists())
                self.cli('install','--yes')
                self.assertNotEqual(active.resolve(),old)
                self.assertTrue((active/relative).is_file())
        active.unlink()
        self.cli('install','--yes')
        self.assertTrue(active.is_symlink())
        self.assertEqual(self.receipt()['entries'][str(active)]['before'],baseline)
        self.assertEqual(json.loads(self.cli('install','--yes','--json').stdout)['status'],'unchanged')
        self.cli('uninstall','--yes')
        self.assertFalse(active.exists())
        self.assertTrue(initial.is_dir())
        self.assertFalse((self.home/'.config/fsh').is_symlink())
        self.assertFalse((self.repo/'config/fsh/dots.ini').is_symlink())
        self.assertTrue((self.repo/'config/fsh/README.md').is_file())

    @unittest.skipIf(os.name == 'nt', 'POSIX theme publication')
    def test_failed_theme_repair_does_not_publish_or_change_receipt(self):
        self.theme_fixture()
        self.cli('install','--yes')
        active=self.home/'.state/dots/current/theme'
        old=active.resolve(); receipt=self.receipt()
        (old/'fsh.ini').unlink()
        (self.repo/'default/themed/fsh.ini.tpl').write_text('{{ unknown_fsh_color }}')
        result=self.cli('install','--yes',ok=False)
        self.assertIn('unknown template color',result.stderr)
        self.assertEqual(active.resolve(),old)
        self.assertEqual(self.receipt(),receipt)
        self.assertFalse((old/'fsh.ini').exists())

    @unittest.skipIf(os.name == 'nt', 'POSIX theme publication')
    def test_theme_repair_publication_failure_rolls_back(self):
        self.theme_fixture()
        self.cli('install','--yes')
        active=self.home/'.state/dots/current/theme'
        old=active.resolve(); receipt=self.receipt()
        (old/'fsh.ini').unlink()
        with mock.patch.dict(os.environ,self.env,clear=True):
            install=Installation(self.repo)
            install.plan_install()
            save=install.store.save
            failed=False
            def fail(doc):
                nonlocal failed
                save(doc)
                if not failed and doc['status']=='applying' and any(
                        row['path']==str(active) and row['phase']=='done' for row in doc['operations']):
                    failed=True
                    raise OSError('injected theme publication failure')
            with mock.patch.object(install.store,'save',side_effect=fail):
                with self.assertRaisesRegex(OSError,'injected theme publication failure'):
                    install.apply('install')
        self.assertTrue(failed)
        self.assertEqual(active.resolve(),old)
        self.assertEqual(self.receipt(),receipt)
        self.assertFalse((old/'fsh.ini').exists())
        self.cli('install','--yes')
        self.assertTrue((active/'fsh.ini').is_file())

    @unittest.skipIf(os.name == 'nt', 'POSIX theme publication')
    def test_incomplete_preparation_and_foreign_pointer_are_refused(self):
        self.theme_fixture()
        render=self.repo/'lib/dots/themes/render.bash'
        with render.open('a') as stream:
            stream.write("\neval \"$(declare -f dt_render | sed '1s/dt_render/dt_original_render/')\"\n"
                         'dt_render() { dt_original_render "$1" && rm "$1/fsh.ini"; }\n')
        result=self.cli('install','--yes',ok=False)
        self.assertIn('incomplete prepared theme',result.stderr)
        self.assertFalse(self.target.exists())
        self.assertFalse((self.home/'.state/dots/installation.json').exists())
        shutil.copy2(ROOT/'lib/dots/themes/render.bash',render)
        self.cli('install','--yes')
        active=self.home/'.state/dots/current/theme'
        active.unlink(); active.symlink_to(self.home)
        result=self.cli('install','--yes',ok=False)
        self.assertIn('invalid active theme',result.stderr)
        self.assertEqual(active.readlink(),self.home)

    @unittest.skipIf(os.name == 'nt', 'POSIX theme publication')
    def test_real_theme_install_repeat_and_restore(self):
        for mask in (0o22, 0o77):
            with self.subTest(umask=oct(mask)):
                previous = os.umask(mask)
                fixture = type(self)()
                try:
                    fixture.setUp()
                    fixture.check_real_theme_install_repeat_and_restore()
                finally:
                    fixture.doCleanups()
                    os.umask(previous)

    def check_real_theme_install_repeat_and_restore(self):
        shutil.copytree(ROOT/'lib',self.repo/'lib',symlinks=True)
        shutil.copytree(ROOT/'themes',self.repo/'themes',symlinks=True)
        shutil.copytree(ROOT/'default',self.repo/'default',symlinks=True)
        (self.repo/'config/kitty').mkdir()
        (self.repo/'config/kitty/kitty.conf').write_text('include dots-theme.conf\n')
        doc=json.loads((self.repo/'.dots/files.json').read_text())
        doc['resources'].append(dict(id='kitty',source='config/kitty',target='${CONFIG}/kitty',strategy='directory-link',app='kitty',category='config',platforms=['termux','linux','wsl']))
        self.write('.dots/files.json',doc)
        self.cli('install','--dry-run')
        self.assertFalse((self.home/'.state').exists())
        self.cli('install','--yes')
        active=self.home/'.state/dots/current/theme'
        connector=self.repo/'config/kitty/dots-theme.conf'
        self.assertTrue(active.is_symlink())
        self.assertTrue(connector.is_file())
        self.assertIn('background',connector.read_text())
        receipt=self.receipt()
        self.assertEqual(json.loads(self.cli('install','--yes','--json').stdout)['status'],'unchanged')
        self.assertEqual(receipt,self.receipt())
        # Normal publication remains compatible with setup-owned generations.
        # Suppress external app effects explicitly, including on Termux hosts.
        script='''DT_LIB="$DOTS/lib/dots/themes"
source "$DT_LIB/core.bash"
source "$DT_LIB/views.bash"
source "$DT_LIB/state.bash"
dt_apps_reload() { :; }
dt_plugins_after_publish() { :; }
dt_set rose-pine-dawn
'''
        switched=subprocess.run(['bash','-c',script],env=self.env,capture_output=True,text=True)
        self.assertEqual(switched.returncode,0,switched.stderr)
        template=self.repo/'lib/dots/themes/setup.bash'
        template.write_text(template.read_text()+'\n# Updated checkout fixture\n')
        self.cli('install','--yes')
        self.assertEqual((active/'id').read_text().strip(),'rose-pine-dawn')
        self.assertEqual(self.receipt()['entries'][str(active)]['before'],receipt['entries'][str(active)]['before'])
        for path, entry in self.receipt()['entries'].items():
            self.assertEqual(digest(path), entry['after'], path)
        self.cli('uninstall','--yes')
        self.assertFalse(active.is_symlink())
        self.assertFalse(connector.is_symlink())
        self.assertTrue((self.repo/'config/kitty/kitty.conf').exists())


if __name__=='__main__':
    unittest.main(verbosity=2)
