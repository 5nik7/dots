"""Exercise both Termux frontends with isolated indexes and recording executables."""
import json
import os
import sys
import unittest
from unittest.mock import patch

import test_workflows as fixtures
from pkgs_lib import catalog, completion, manifests, outdated, policies, ui, workflows
from pkgs_lib.backends import Backend
from pkgs_lib.common import Error


class AkgBackend(unittest.TestCase):
    invoke = fixtures.Workflows.invoke
    args = fixtures.Workflows.args

    def setUp(self):
        fixtures.Workflows.setUp(self)
        prefix = self.home/'usr'
        os.environ.update(TERMUX_VERSION='fixture', TERMUX_APP_PACKAGE_MANAGER='apt',
                          TERMUX__PREFIX=str(prefix), PREFIX=str(prefix), AKG_ARCH='aarch64')
        self.status = prefix/'var/lib/dpkg/status'
        self.status.parent.mkdir(parents=True)
        self.index = prefix/'var/lib/akg/lists/demo_Packages'
        self.index.parent.mkdir(parents=True)
        self.akgur = prefix/'var/lib/akg/akgur/index.json'
        self.akgur.parent.mkdir()
        self.status.write_text(
            'Package: git\nVersion: 1.2\nStatus: install ok installed\n\n'
            'Package: edge\nVersion: 2\nStatus: install ok installed\nAkg-Source: akgur\n\n')
        self.index.write_text(
            'Package: git\nArchitecture: all\nVersion: 1.10\nDescription: History\n\n'
            'Package: edge\nVersion: 9\nDescription: Termux variant\n\n'
            'Package: cli\nVersion: 1:1.0\nDescription: A tool\n\n')
        self.index.with_suffix('.meta').write_text('digest\nhttps://example.org/main\n')
        build = dict(url='https://github.com/test/tools/releases/download/v3/edge.akg',
                     size=8, sha256='a'*64)
        pkg = dict(version='3', arch={'all': build}, description='Community package')
        self.akgur.write_text(json.dumps(dict(version=1, packages=dict(edge=pkg, cli=pkg, git=pkg))))
        self.calls = self.home/'calls.jsonl'
        for tool in ('akg','apt','apt-cache','dpkg-query','apt-mark','pkg','pacman'):
            path = self.bin/tool
            path.write_text('#!'+sys.executable+'\n'+"""import json,os,sys
from pathlib import Path
tool=Path(sys.argv[0]).name
if tool=='dpkg-query' and sys.argv[1]=='-W':
    for item in (Path(os.environ['PREFIX'])/'var/lib/dpkg/status').read_text().strip().split('\\n\\n'):
        data=dict(line.split(': ',1) for line in item.splitlines())
        print('\\t'.join([data['Package'],data['Version'],'installed','test',data.get('Akg-Source',''),data['Status'].split()[0]]))
elif tool=='apt-mark' and sys.argv[1]=='showmanual':
    print('git\\nedge')
elif tool=='apt' and sys.argv[1:]==['list','--upgradable']:
    print('git/main 1.6 arm64 [upgradable from: 1.2]')
    print('edge/main 9 arm64 [upgradable from: 2]')
elif tool in ('akg','pkg','apt'):
    with open(os.environ['TEST_CALLS'],'a') as f: f.write(json.dumps([tool,*sys.argv[1:]])+'\\n')
    print('native output')
    sys.exit(int(os.environ.get('TEST_FAIL','0')))
else: raise SystemExit('unexpected invocation '+tool)
""")
            path.chmod(0o755)

    def plan(self, action='upgrade', names=(), **cfg):
        return workflows.plan(Backend('apt'), action, list(names), dict(self.cfg, **cfg))

    def test_auto_and_forced_modes(self):
        self.assertEqual(self.plan().commands, [['akg', 'upgrade', '-y']])
        self.assertEqual(self.plan('install', ['cli']).commands, [['akg','install','-y','cli']])
        self.assertEqual(self.plan('refresh').commands, [['akg','update']])
        self.assertEqual(self.plan(termux_frontend='pkg').commands,
                         [['pkg','--check-mirror','upgrade','--fix-missing','-y']])
        self.assertEqual(self.plan('uninstall', ['git']).commands, [['pkg','uninstall','git']])
        self.assertEqual(self.plan(names=['git']).commands, [['pkg','install','--only-upgrade','-y','git']])
        self.assertFalse(self.calls.exists())
        (self.bin/'akg').chmod(0o600)
        self.assertEqual(self.plan().commands[0][0], 'pkg')
        with self.assertRaisesRegex(Error, 'unavailable'):
            self.plan(termux_frontend='akg')
        for invalid in ('alg', False, 1, [], None):
            with self.assertRaisesRegex(Error, 'termux_frontend'):
                policies.validate({'termux_frontend':invalid})

    def test_active_database_and_platform(self):
        with patch.dict(os.environ, TERMUX_APP_PACKAGE_MANAGER='pacman'):
            with self.assertRaisesRegex(Error, 'pacman'): self.plan()
            self.assertEqual(workflows.plan(Backend('pacman'), 'upgrade', [], self.cfg).commands,
                             [['pkg','upgrade','--noconfirm']])
        with patch.dict(os.environ, AKG_ROOT='/somewhere'):
            with self.assertRaisesRegex(Error, 'AKG_ROOT'): self.plan()
        with patch('pkgs_lib.backends.termux', return_value=False), patch('os.geteuid', return_value=0):
            self.assertEqual(self.plan(termux_frontend='akg').commands, [['apt','upgrade','-y','--']])
            with self.assertRaises(Error): self.plan('install', ['akgur/cli'])

    def test_policy_scope_and_holds(self):
        filtered = self.plan(policies={'apt': {'skip': ['cli']}})
        self.assertEqual(filtered.commands, [['pkg','--check-mirror','install','--only-upgrade','--fix-missing','-y','git']])
        self.assertEqual(filtered.skipped[0]['package'], 'edge')
        item = self.plan(names=['edge'])
        self.assertFalse(item.commands)
        self.assertIn('akg install akgur/edge', item.skipped[0]['reason'])
        self.assertEqual(self.plan(names=['edge'], termux_frontend='pkg').skipped, item.skipped)
        self.assertEqual(self.plan('install', ['cli'], policies={'apt':{'install':{'flags':['--reinstall']}}}).commands,
                         [['pkg','install','-y','cli','--reinstall']])
        self.assertEqual(self.plan(policies={'apt':{'upgrade':{'replace':[['custom']]}}}).commands, [['custom']])
        self.status.write_text(self.status.read_text().replace('install ok', 'hold ok', 1))
        self.assertFalse(self.plan().commands)
        self.assertEqual(len(self.plan().skipped), 2)

    def test_akgur_qualification_and_guardrails(self):
        self.assertEqual(self.plan('install', ['akgur/cli']).commands, [['akg','install','-y','akgur/cli']])
        for targets in (['cli','akgur/cli'], ['akgur/nothing'], ['akgur/git'], ['edge'], ['x.deb'],
                        ['foo.akg'], ['akgur/../cli'], ['-f'], ['akgur/-y'], ['a=b']):
            with self.subTest(targets=targets), self.assertRaises(Error): self.plan('install', targets)
        with self.assertRaisesRegex(Error, 'Skipped by policy'):
            self.plan('install', ['akgur/cli'], policies={'apt':{'skip':['cli']}})
        with patch.dict(os.environ, AKG_NO_AKGUR='1'):
            with self.assertRaisesRegex(Error, 'disabled'): self.plan('install', ['akgur/cli'])
            self.assertNotIn('edge', self.plan().commands[0])
        self.assertFalse(self.calls.exists())

    def test_akgur_catalog_changed_after_review(self):
        item = self.plan('install', ['akgur/cli'])
        self.akgur.unlink()
        with self.assertRaisesRegex(Error, 'unavailable'):
            workflows.apply(item, self.cfg)
        self.assertFalse(self.calls.exists())

    def test_offline_catalog_and_candidates(self):
        backend = Backend('apt')
        self.cfg['external_detection'] = False
        rows = {p.name:p for p in catalog.inventory(backend, self.cfg)}
        self.assertTrue(rows['git'].installed)
        self.assertTrue(rows['akgur/edge'].installed)
        self.assertFalse(rows['edge'].installed)
        self.assertEqual(rows['akgur/cli'].repo, 'akgur')
        for key, label in [('cli', 'main'), ('akgur/cli', 'AKGUR')]:
            rendered = ui.row(rows[key], 0, lambda text, _:text, show_installed_marker=True, show_source=True)
            self.assertIn('\t· '+label+' · ', rendered)
        p, notice = ui.enrich(rows['akgur/cli'], backend, self.cfg)
        self.assertEqual((p.description, notice), ('Community package',''))
        self.assertEqual(completion.complete(['install','akgur/c'], self.cfg), [('akgur/cli','Community package')])
        self.assertEqual([r[0] for r in completion.complete(['un',''], self.cfg)], ['edge','git'])
        group = outdated.inspect(backend, self.args('upls'), self.cfg)
        self.assertEqual([(r['name'],r['candidate']) for r in group['packages']], [('akgur/edge','3'),('git','1.10')])
        with patch.dict(os.environ, AKG_NO_AKGUR='1'):
            group = outdated.inspect(backend,self.args('upls'),self.cfg)
            self.assertEqual([r['candidate'] for r in group['packages']], ['1.6'])
            self.assertEqual(group['skipped'][0]['package'], 'edge')
            items = catalog.inventory(backend, self.cfg)
            self.assertEqual([p.name for p in items if 'edge' in p.name], ['akgur/edge', 'edge'])
        self.index.write_text('Package: git\nVersion: 1.0\n\n')
        self.assertEqual([r['name'] for r in outdated.inspect(backend,self.args('upls'),self.cfg)['packages']], ['akgur/edge'])
        self.index.unlink()
        with self.assertRaisesRegex(Error,'pkgs refresh'): catalog.inventory(backend,self.cfg)
        self.assertFalse(self.calls.exists())

    def test_source_drift_requires_manifest_review(self):
        fresh, _ = manifests.export(self.args('export','--manager','apt'), self.cfg)
        previous = manifests.validate(fresh)
        group = previous['groups'][0]
        row = next(p for p in group['packages'] if p['name'] == 'akgur/edge')
        row.update(name='edge', pin='1')
        with self.assertRaisesRegex(Error,'different source'):
            manifests.prepare_group(group,self.cfg)
        with self.assertRaisesRegex(Error,'source changed'):
            manifests.merge(previous, fresh)
        row['enabled'] = False
        merged = manifests.merge(previous, fresh)
        saved = next(p for p in merged['groups'][0]['packages'] if p['name'] == 'edge')
        self.assertFalse(saved['enabled'])
        self.assertEqual(saved['pin'], '1')

    def test_installed_picker_and_zle_preserve_sources(self):
        # An installed-only install selection must retain its source. Removal
        # continues to use the unqualified dpkg name.
        backend = Backend('apt')
        installed = catalog.inventory(backend, self.cfg, installed_only=True)
        self.cfg.update(external_detection=False, color='never')
        with patch.object(ui, 'which', return_value='fzf'), \
                patch.object(ui, 'invocation', return_value=(['fzf'], {})), \
                patch.object(ui.subprocess, 'run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = '0\tignored\n'
            result = ui.pick(installed, backend, self.cfg, command='install', installed_only=True)
            self.assertEqual(result[0].name, 'akgur/edge')
            self.assertEqual(installed[0].name, 'edge')
        with patch.dict(os.environ):
            os.environ.pop('PREFIX')
            result = self.invoke('__complete','--','install','akgur/c')
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,'akgur/cli\tCommunity package\n')
        self.assertFalse(self.calls.exists())

    def test_skipped_akgur_is_visible_without_executing_any_manager(self):
        for options in (['--dry-run'], ['--raw'], []):
            with patch.dict(os.environ, DOTS_MENU_CAPTURE='1', COLUMNS='40'):
                result = self.invoke('up','edge',*options)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertIn('akg install akgur/edge', result.stdout+result.stderr)
        result = self.invoke('up','--list','--json','--manager','apt','edge')
        group = json.loads(result.stdout)['groups'][0]
        self.assertEqual(group['packages'], [])
        self.assertIn('akg install akgur/edge', group['skipped'][0]['reason'])
        self.assertFalse(self.calls.exists())

    def test_export_restore_sources_and_pins(self):
        doc, failed = manifests.export(self.args('export','--manager','apt'), self.cfg)
        self.assertFalse(failed)
        group = doc['groups'][0]
        self.assertEqual(group['platforms'], ['termux'])
        self.assertEqual({p['name'] for p in group['packages']}, {'git','akgur/edge'})
        self.assertFalse(manifests.prepare_group(group,self.cfg)['plan'].commands)
        group['packages'].append(dict(name='akgur/cli',pin='3'))
        group = manifests.validate(doc)['groups'][0]
        self.assertEqual(manifests.prepare_group(group,self.cfg)['plan'].commands,
                         [['akg','install','-y','akgur/cli=3']])
        group['packages'][-1]['pin'] = '2'
        with self.assertRaisesRegex(Error,'pin'): manifests.prepare_group(group,self.cfg)
        group['packages'][-1].update(name='git', pin=None)
        with self.assertRaisesRegex(Error,'duplicate'): manifests.validate(dict(schema=1,groups=[group]))
        group['packages'].pop()
        group['platforms'] = ['linux']
        with self.assertRaisesRegex(Error,'Invalid package'): manifests.validate(dict(schema=1,groups=[group]))
        self.assertFalse(self.calls.exists())

    def test_failure_and_interrupt_never_retry(self):
        for rc in (42, 130):
            with patch.dict(os.environ, TEST_FAIL=str(rc)):
                result = self.invoke('in', 'cli', '--raw')
            self.assertEqual(result.returncode, rc, result.stderr)
            self.assertIn('native output', result.stdout)
        self.assertEqual(self.calls.read_text().splitlines(), [json.dumps(['akg','install','-y','cli'])]*2)


if __name__ == '__main__':
    unittest.main()
