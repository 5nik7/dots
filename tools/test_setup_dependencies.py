"""Shell defaults, verified payloads, ordering and rollback in disposable homes."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import test_installation as fixtures
sys.path.insert(0, str(fixtures.ROOT/'plugins/pkgs'))
from install import Installation
import setup_dependencies as providers
import setup_download as releases
from setup_stages import Preparation


class Dependencies(unittest.TestCase):
    setUp = fixtures.InstallationTests.setUp
    write = fixtures.InstallationTests.write

    def prepare(self, system='linux', enabled=True, offline=False, shells=True):
        env = patch.dict(os.environ, self.env)
        env.start()
        self.addCleanup(env.stop)
        installation = Installation(self.repo)
        installation.platform = system
        installation.shell_targets = {str(self.home/'config.fish')} if shells else set()
        args = SimpleNamespace(component=['files'], package_document=None, with_dependencies=enabled,
                               json=True, offline=offline, yes=True)
        stage = Preparation(installation, args)
        self.addCleanup(stage.close)
        return stage

    def test_reviewed_default_sets(self):
        for system, manager in [('termux','apt'), ('linux','apt'), ('wsl','dnf'), ('windows','winget')]:
            stage = self.prepare(system)
            with patch.object(providers, 'manager_for', return_value=manager), patch('shutil.which', return_value=None), \
                    patch('subprocess.run', side_effect=AssertionError('manager execution during dry run')):
                stage.select_tools()
                rows = stage.preview()[0]['requirements']
            self.assertEqual({r['tool'] for r in rows}, set(providers.SHELL_TOOLS) |
                             ({'tmux'} if system != 'windows' else set()))
            self.assertTrue(all(not r['required'] for r in rows))
            if system == 'termux':
                self.assertFalse(any(r['upstream'] for r in rows))
            self.assertNotIn('zsh', str(rows))
        stage = self.prepare(shells=False)
        stage.select_tools()
        self.assertEqual(stage.preview(), [])

    def test_offline_or_disabled_no_probes_required_blocks(self):
        for enabled, offline in [(True,True), (False,False)]:
            stage = self.prepare(enabled=enabled,offline=offline)
            with patch.object(providers,'manager_for',return_value='apt'), patch('shutil.which',return_value=None), \
                    patch.object(providers,'available',side_effect=AssertionError), patch.object(releases,'fetch',side_effect=AssertionError):
                stage.select_tools()
                stage.run()
                self.assertTrue(all(r['status']=='native-fallback' for r in stage.outcomes))
                self.assertFalse(stage.record.exists())
                stage.required = ['go']
                stage.select_tools()
                with self.assertRaisesRegex(ValueError, 'missing prerequisites: go'):
                    stage.run()
                self.assertFalse(stage.installation.receipt_path.exists())

    def test_repository_availability_uses_only_requested_candidates(self):
        result = SimpleNamespace(returncode=0, stdout='bat:\n  Installed: (none)\n  Candidate: 1\n'
                                 'other:\n  Candidate: 1\nstarship:\n  Candidate: (none)\n')
        with patch('subprocess.run',return_value=result) as run:
            self.assertEqual(providers.available('apt',['bat','starship']), {'bat'})
            run.assert_called_once()
        self.assertEqual(providers.mappings('apt','linux',[])['fd'],'fd-find')
        self.assertEqual(providers.mappings('apt','termux',[])['fd'],'fd')

    def test_one_batch_and_native_renamed_executable(self):
        stage = self.prepare()
        installed = {'fdfind'}
        def which(tool):
            if tool in ('fd','starship','bat','batcat') and tool not in installed:
                return None
            return str(self.home/tool)
        with patch.object(providers,'manager_for',return_value='apt'), patch('shutil.which',side_effect=which), \
                patch.object(providers,'refresh_native'), \
                patch.object(providers,'available',side_effect=lambda m,n: n), \
                patch.object(stage,'packages_stage',side_effect=lambda *args: installed.update(['starship','bat'])) as apply:
            stage.select_tools()
            stage.run()
            self.assertEqual(apply.call_args.args[0]['groups'][0]['packages'],[{'name':'bat'}, {'name':'starship'}])
            self.assertEqual(stage.payloads,[('fd',self.home/'.local/bin/fd',dict(link=str(self.home/'fdfind')))])
        self.assertFalse((self.home/'.local/bin').exists())

    def test_policy_exclusion_prevents_fallback(self):
        stage = self.prepare()
        stage.manager = 'apt'
        stage.missing = [dict(tool='bat',package='bat',required=False,upstream='sharkdp/bat')]
        with patch('pkgs_lib.common.config',return_value={'policies':{'apt':{'skip':['bat']}}}), \
                patch.object(stage, 'fallback', side_effect=AssertionError), patch('shutil.which',return_value=None):
            stage.run()
        self.assertEqual(stage.outcomes[-1]['reason'], 'skipped by package policy')

    def test_release_review_checksum_and_archive_paths(self):
        stage = self.prepare()
        archive = io.BytesIO()
        with zipfile.ZipFile(archive,'w') as stream:
            stream.writestr('bin/starship',b'payload')
            stream.writestr('../../escape',b'bad')
        data = archive.getvalue()
        file = 'starship-x86_64-unknown-linux-musl.zip'
        url = 'https://github.com/starship/starship/releases/download/v1.2.3/'+file
        release = dict(tag_name='v1.2.3', assets=[dict(name=file,browser_download_url=url,size=len(data),
            digest='sha256:'+hashlib.sha256(data).hexdigest())])
        row = dict(tool='starship',upstream='starship/starship')
        with patch('platform.machine',return_value='x86_64'), patch.object(releases,'fetch',return_value=json.dumps(release).encode()) as fetch, \
                patch('install.approve',return_value=False) as prompt:
            self.assertIsNone(releases.candidate('starship','termux'))
            self.assertEqual(stage.fallback(row),'download declined')
            self.assertIn(url, prompt.call_args.args[1])
            fetch.assert_called_once()
            asset = releases.candidate('starship','linux')
            fetch.return_value = b'X'+data[1:]
            with self.assertRaisesRegex(ValueError,'checksum mismatch'):
                releases.stage(asset, self.home)
            fetch.side_effect = [json.dumps(release).encode(),data]
            prompt.return_value = True
            self.assertEqual(stage.fallback(row),'verified upstream download')
            stage.finish(stage.installation)
        self.assertFalse((self.home/'.local/bin/starship').exists())
        self.assertEqual(Path(stage.payloads[0][2]['source']).read_bytes(),b'payload')
        self.assertFalse((self.home/'escape').exists())

    def test_order_and_rollback_on_dangling_link(self):
        stage = self.prepare()
        inst = stage.installation
        rc = self.home/'.bashrc'
        inst.shell_targets.add(str(rc))
        rc.write_text('original')
        inst.add('dots:bashrc',rc,link=self.source)
        inst.add('theme:connector',self.home/'connector',link=self.home/'missing')
        inst.add('theme:active',self.home/'current',link=self.source)
        inst.add('dots:blastoff:palette',self.home/'generated',text='palette')
        with self.assertRaisesRegex(ValueError,'did not resolve'):
            inst.apply('install')
        paths = [Path(op['path']).name for op in inst.operations[:4]]
        self.assertEqual(paths,['generated','current','connector','.bashrc'])
        self.assertEqual(inst.entries[str(rc)]['index'],3)
        self.assertEqual(rc.read_text(),'original')
        self.assertFalse((self.home/'current').is_symlink())
        self.assertFalse((self.home/'generated').exists())
        self.assertFalse(inst.receipt_path.exists())


if __name__ == '__main__':
    unittest.main()
