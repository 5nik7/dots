#!/usr/bin/env python3
"""Preparation ordering, stale guards and dry-run boundaries in owned roots."""
from contextlib import redirect_stdout
import errno
import io
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

import test_installation as fixtures
sys.path.insert(0,str(fixtures.ROOT/'plugins/pkgs'))
from install import Installation, main
from setup_stages import Preparation
from setup_anodize import Build
from transactions import digest
from pkgs_lib import manifests


class SetupStages(unittest.TestCase):
    setUp=fixtures.InstallationTests.setUp
    write=fixtures.InstallationTests.write

    def args(self):
        return SimpleNamespace(component=['packages'],packages=None,with_dependencies=False,json=True,
            package_document=dict(schema=1,groups=[dict(manager='npm',scope='global',packages=[dict(name='fixture')])]))

    def engine(self):
        installation = Installation(self.repo)
        installation.platform = 'windows'
        source = self.repo/'plugins/anodize/engine'
        source.mkdir(parents=True)
        self.write('plugins/manifest.json', dict(schema=1,plugins={}))
        (source/'go.mod').write_text('module fixture\ngo 1.24.0\n')
        build = Build(installation)
        build.cache.mkdir(parents=True)
        return installation, build

    def test_missing_verified_windows_build_excludes_only_implicit_selections(self):
        with patch.dict(os.environ, self.env, clear=True), patch.object(Build, 'toolchain', side_effect=AssertionError):
            installation, build = self.engine()
            self.assertFalse(build.missing_verified_engine())
            original = dict(schema=1, source=build.identity, binary='a'*64, toolchain='fixture')
            build.record.write_text(json.dumps(original))
            for implicit, save, expected in ((True,False,'skipped'), (False,False,'conflict'), (True,True,'conflict')):
                args = SimpleNamespace(component=['files','anodize'], package_document=None,
                    implicit_components=implicit, save_choices=save, resource=None)
                stage = Preparation(installation, args)
                self.assertIsNone(stage.anodize)
                self.assertNotIn('go',stage.required)
                self.assertEqual(stage.preview(),[])
                self.assertEqual('anodize' in args.component, expected == 'conflict')
                for _ in range(2):
                    planned = Installation(self.repo)
                    with patch.object(planned,'plan_install') as plan:
                        stage.plan_install(planned)
                    plan.assert_called_once_with(args.component,None,defer_theme=False)
                    self.assertEqual(planned.items[0]['status'],expected)
                    self.assertEqual(planned.blocked,expected=='conflict')
            with self.assertRaisesRegex(ValueError,'previously verified'):
                build.prepare()
            self.assertEqual(json.loads(build.record.read_text()),original)
            self.assertFalse(build.binary.exists())
            (build.source/'modes.json').write_text('{}')
            self.assertFalse(Build(installation).missing_verified_engine())
            installation.platform='linux'
            self.assertFalse(build.missing_verified_engine())

    def test_missing_build_does_not_disown_previously_installed_engine(self):
        with patch.dict(os.environ,self.env,clear=True):
            original, build = self.engine()
            payload = self.base/'previous.exe'
            payload.write_bytes(b'previous inert build')
            original.add('dots:anodize:engine', build.destination, source=payload)
            original.apply('install')
            build.record.write_text(json.dumps(dict(schema=1, source=build.identity,
                                      binary='a'*64, toolchain='fixture')))
            installation = Installation(self.repo)
            installation.platform = 'windows'
            args = SimpleNamespace(component=['files','anodize'], resource=['dots:example'],
                                   implicit_components=True, package_document=None)
            stage = Preparation(installation, args)
            stage.plan_install(installation)
            self.assertFalse(installation.blocked)
            installation.apply('install')
            entries = Installation(self.repo).receipt['entries']
            self.assertEqual(entries[str(build.destination)], original.entries[str(build.destination)])
            self.assertEqual(build.destination.read_bytes(), payload.read_bytes())
            self.assertTrue(self.target.is_symlink())
            self.assertFalse(build.binary.exists())

    def test_missing_engine_with_invalid_record_or_cache_link_is_refused(self):
        with patch.dict(os.environ,self.env,clear=True):
            _, build = self.engine()
            build.record.write_text(json.dumps(dict(schema=1, source='wrong', binary='a'*64, toolchain='test')))
            with self.assertRaisesRegex(ValueError,'verification record'):
                build.missing_verified_engine()
            build.record.write_bytes(b' '*4097)
            with self.assertRaisesRegex(ValueError,'invalid catalog'):
                build.missing_verified_engine()
            build.record.unlink()
            build.record.symlink_to(self.source)
            with self.assertRaisesRegex(ValueError,'regular files'):
                build.missing_verified_engine()

    def test_engine_disappearance_or_change_stops_publication(self):
        with patch.dict(os.environ,self.env,clear=True):
            installation,build = self.engine()
            build.binary.write_bytes(b'inert fixture')
            build.record.write_text(json.dumps(dict(schema=1, source=build.identity,
                                      binary=digest(build.binary), toolchain='fixture')))
            with patch.object(build,'toolchain',return_value=('never-used','fixture')), \
                    patch('setup_anodize.subprocess.run',side_effect=AssertionError):
                self.assertTrue(build.prepare()['reused'])
            build.binary.unlink()
            with self.assertRaisesRegex(ValueError,'possible quarantine'):
                build.publish(installation)
            build.binary.write_bytes(b'changed data')
            with self.assertRaisesRegex(ValueError,'changed after verification'):
                build.publish(installation)
            self.assertFalse(build.destination.exists())

    @unittest.skipUnless(os.name == 'nt','native Windows executable staging')
    def test_windows_staged_executable_failure_identifies_target_after_rollback(self):
        import transactions
        with patch.dict(os.environ,self.env,clear=True):
            installation=Installation(self.repo)
            other=self.home/'other'
            other.write_text('before')
            source=self.base/'prepared.exe'
            source.write_bytes(b'inert data')
            target=self.home/'anodize-engine.exe'
            target.write_bytes(b'previous')
            operations=[dict(path=str(other),text='after'),dict(path=str(target),source=str(source))]
            payload=installation.store.root/installation.transaction/'1-after.exe'
            copy=transactions.copy_object
            def simulate_loss(src,dst):
                if Path(src)==payload:
                    raise OSError(errno.EINVAL,'Invalid argument',str(src))
                return copy(src,dst)
            with patch.object(transactions,'copy_object',side_effect=simulate_loss), self.assertRaises(OSError) as error:
                installation.store.apply('install', operations,
                    {str(p):digest(p) for p in (other,target,source)},identity=installation.transaction)
            reason=installation.publication_error(error.exception)
            for token in ('anodize-engine.exe','rolled-back',installation.transaction,'possible quarantine'):
                self.assertIn(token,reason)
            self.assertEqual(other.read_text(),'before')
            self.assertEqual(target.read_bytes(),b'previous')
            unrelated=OSError(errno.EINVAL,'Invalid argument',str(self.home/payload.name))
            self.assertEqual(installation.publication_error(unrelated),str(unrelated))
            other_path=OSError(errno.EINVAL,'Invalid argument',str(source),None,str(payload))
            self.assertIn('anodize-engine.exe',installation.publication_error(other_path))
            full=OSError(errno.ENOSPC,'No space',str(payload))
            self.assertNotIn('quarantine',installation.publication_error(full))

    def test_publication_failure_survives_unavailable_outcome_journal(self):
        path=self.base/'packages.json'
        path.write_text(json.dumps(self.args().package_document))
        def prepared(stage):
            stage.outcomes.append(dict(stage='packages',status='complete'))
        with patch.dict(os.environ,self.env,clear=True), patch.object(Preparation,'run',prepared), \
                patch.object(Installation,'apply',side_effect=OSError('original staging error')), \
                patch.object(Preparation,'save_outcome',side_effect=ValueError('unfinished transaction')):
            with self.assertRaisesRegex(ValueError, 'original staging error.*unfinished transaction'):
                main(['install','--component','packages','--packages',str(path),'--yes','--json'])

    def test_dry_run_never_queries_managers_or_prepares_payloads(self):
        path=self.base/'packages.json';path.write_text(json.dumps(self.args().package_document))
        out=io.StringIO()
        with patch.dict(os.environ,self.env),redirect_stdout(out),patch('pkgs_lib.manifests.prepare',side_effect=AssertionError('manager probe')):
            self.assertEqual(main(['install','--component','packages','--packages',str(path),'--dry-run','--json']),0)
        self.assertEqual(json.loads(out.getvalue())['preparation'][0]['stage'],'packages')
        self.assertFalse((self.home/'.state').exists())
        self.assertFalse((self.home/'.cache').exists())

    def test_fonts_preflight_reports_unsupported_python(self):
        with patch.dict(os.environ, self.env):
            installation = Installation(self.repo)
            args = SimpleNamespace(component=['fonts'], package_document=None)
            with patch('setup_stages.sys.version_info', (3, 10)):
                with self.assertRaisesRegex(ValueError, 'font setup requires Python 3.11'):
                    Preparation(installation, args)
            self.assertFalse(installation.state.exists())

    def test_first_failure_retains_record_and_stops_later_preparation(self):
        with patch.dict(os.environ,self.env):
            installation=Installation(self.repo);stage=Preparation(installation,self.args())
            stage.leaf=Mock()
            fake=Mock();fake.apply.return_value=dict(schema=1,status='incomplete',groups=[])
            with patch('package_setup.Stage',return_value=fake),self.assertRaisesRegex(ValueError,'incomplete'):
                stage.run()
            stage.leaf.prepare.assert_not_called()
            self.assertFalse(installation.receipt_path.exists())
            self.assertEqual(json.loads(stage.record.read_text())['stages'][-1]['status'],'failed')

    def test_stale_inputs_stop_before_external_stage(self):
        with patch.dict(os.environ,self.env):
            installation=Installation(self.repo);installation.guard(self.source)
            stage=Preparation(installation,self.args());self.source.write_text('changed')
            with patch('package_setup.Stage') as backend,self.assertRaisesRegex(ValueError,'changed after preview'):
                stage.run()
            backend.assert_not_called();self.assertFalse(stage.record.exists())

    def test_satisfied_packages_do_not_create_preparation_records(self):
        with patch.dict(os.environ,self.env):
            installation=Installation(self.repo);stage=Preparation(installation,self.args())
            fake=Mock();fake.apply.return_value=dict(schema=1,status='complete',groups=[dict(status='unchanged')])
            with patch('package_setup.Stage',return_value=fake), patch('setup_dependencies.refresh_native'):
                stage.run()
            self.assertEqual(stage.outcomes[0]['status'],'complete')
            self.assertFalse(stage.record.exists());self.assertFalse(installation.state.exists())

    def test_manifest_stop_on_first_group_failure(self):
        document=dict(schema=1,groups=[dict(manager='npm',scope='global',packages=[dict(name='one')]),
                                      dict(manager='pip',scope='base',packages=[dict(name='two')])])
        def failed(group,cfg,**kwargs):return dict(group=group,status='deferred',reason='fixture missing manager',plan=None)
        with patch('pkgs_lib.manifests.prepare_group',side_effect=failed) as prepare:
            result=manifests.apply(document,{},stop_on_failure=True)
        self.assertEqual(prepare.call_count,1);self.assertEqual(result['status'],'incomplete')


if __name__=='__main__':unittest.main(verbosity=2)
