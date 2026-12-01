"""Automatic global npm upgrades avoid reinstalls; explicit recipes keep control."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import test_workflows as fixtures
from pkgs_lib import outdated, workflows
from pkgs_lib.backends import Backend
from pkgs_lib.common import Error, Package


class NpmUpdates(unittest.TestCase):
    setUp = fixtures.Workflows.setUp

    def rows(self, *names):
        return [(Package(name, '1.0.0'), 'global', '') for name in names]

    def test_only_native_candidates_are_installed_and_current_is_empty(self):
        rows = self.rows('current', 'newer', 'held')
        rows += [(Package('source', '1.0.0'), 'global', 'source install')]
        cfg = dict(self.cfg, policies={'npm': {'skip': ['held']}})
        for candidates, expected in (([{'name': 'newer'}], ['newer']), ([], [])):
            with self.subTest(candidates=candidates), patch.object(workflows.scopes, 'inventory', return_value=rows), \
                 patch.object(outdated, 'candidates', return_value=candidates) as query:
                item = workflows.plan(Backend('npm', True), 'upgrade', [], cfg)
            self.assertEqual([p.name for p in query.call_args.args[1]], ['current', 'newer'])
            self.assertEqual(item.names, expected)
            self.assertEqual(item.commands, [['npm', 'install', '--global', '--', *expected]] if expected else [])
            self.assertEqual({p['package'] for p in item.skipped}, {'source', 'held'})

    def test_explicit_project_and_install_paths_do_not_filter(self):
        for action, names, global_scope in (('upgrade', ['current'], True), ('upgrade', [], False),
                                             ('install', ['current'], True)):
            with self.subTest(action=action, names=names, global_scope=global_scope), \
                 patch.object(workflows.scopes, 'inventory', return_value=self.rows('current')), \
                 patch.object(outdated, 'candidates') as query:
                item = workflows.plan(Backend('npm', global_scope), action, names, self.cfg)
            query.assert_not_called()
            self.assertTrue(item.commands)

    def test_manager_recipes_bypass_filtering(self):
        for recipe in ({'flags': ['--force']}, {'before': [['fixture', 'before']]},
                       {'after': [['fixture', 'after']]}, {'replace': [['fixture', '{packages}']]}):
            cfg = dict(self.cfg, policies={'npm': {'upgrade': recipe}})
            with self.subTest(recipe=recipe), patch.object(workflows.scopes, 'inventory', return_value=self.rows('current')), \
                 patch.object(outdated, 'candidates') as query:
                item = workflows.plan(Backend('npm', True), 'upgrade', [], cfg)
            query.assert_not_called()
            self.assertEqual(item.names, ['current'])
            self.assertTrue(item.commands)

    def test_package_recipes_are_not_queried_or_filtered(self):
        rules = {'forced': {'upgrade': {'flags': ['--force']}},
                 'hooked': {'upgrade': {'before': [['fixture', 'before']], 'after': [['fixture', 'after']]}},
                 'replaced': {'upgrade': {'replace': [['fixture', '{package}']]}}}
        cfg = dict(self.cfg, policies={'npm': {'packages': rules}})
        for ordinary in ([], ['current']):
            with self.subTest(ordinary=ordinary), \
                 patch.object(workflows.scopes, 'inventory', return_value=self.rows(*ordinary, *rules)), \
                 patch.object(outdated, 'candidates', return_value=[]) as query:
                item = workflows.plan(Backend('npm', True), 'upgrade', [], cfg)
            self.assertEqual(query.call_count, bool(ordinary))
            if ordinary: self.assertEqual([p.name for p in query.call_args.args[1]], ordinary)
            self.assertEqual(item.names, list(rules))
            self.assertEqual(item.commands, [['npm', 'install', '--global', '--force', '--', 'forced'],
                                            ['fixture', 'before'], ['npm', 'install', '--global', '--', 'hooked'],
                                            ['fixture', 'after'], ['fixture', 'replaced']])

    def test_failed_query_cannot_fall_back_to_reinstallation(self):
        with patch.object(workflows.scopes, 'inventory', return_value=self.rows('current')), \
             patch.object(outdated, 'candidates', side_effect=Error('fixture query failed')), \
             patch.object(Backend, 'transaction') as transaction:
            with self.assertRaisesRegex(Error, 'fixture query failed'):
                workflows.plan(Backend('npm', True), 'upgrade', [], self.cfg)
        transaction.assert_not_called()

    def npm_package(self, name='tool', spec='*'):
        root = self.home/'global prefix'/'lib'
        return Package(name, '1.0.0', details={'npm_root': str(root),
                       'npm_path': str(root/'node_modules'/name), 'npm_spec': spec})

    def edge(self, package, parent, wanted, **fields):
        return {'current': package.version, 'wanted': wanted, 'latest': '2.0.0',
                'dependent': parent, 'location': package.details['npm_path'], **fields}

    def test_global_shared_copy_collapses_matching_edges_without_another_query(self):
        package = self.npm_package('sharp')
        data = {'sharp': [self.edge(package, parent, '2.0.0') for parent in ('colorthief', 'colorthief-cli', 'lib')]}
        with patch.object(outdated, 'fetch', return_value=json.dumps(data)) as fetch:
            self.assertEqual(outdated.candidates(Backend('npm', True), [package]),
                             [dict(name='sharp', current='1.0.0', candidate='2.0.0')])
        self.assertEqual(fetch.call_count, 1)

    def test_different_physical_copy_is_ignored_even_as_a_single_object(self):
        package = self.npm_package('sharp')
        nested = Path(package.details['npm_root'])/'node_modules/parent/node_modules/sharp'
        data = {'sharp': self.edge(package, 'parent', '2.0.0', location=str(nested))}
        with patch.object(outdated, 'fetch', return_value=json.dumps(data)) as fetch:
            self.assertEqual(outdated.candidates(Backend('npm', True), [package]), [])
        self.assertEqual(fetch.call_count, 1)

    def test_disagreeing_global_wildcard_edges_require_native_root_evidence(self):
        package = self.npm_package()
        root = self.edge(package, 'lib', '2.0.0')
        other = self.edge(package, 'parent', '1.1.0')
        short = {'tool': [root, other]}
        detailed = {'tool': [dict(other, dependedByLocation='node_modules/parent'),
                             dict(root, dependedByLocation='')]}
        with patch.object(outdated, 'fetch', side_effect=map(json.dumps, [short, detailed])) as fetch:
            self.assertEqual(outdated.candidates(Backend('npm', True), [package]),
                             [dict(name='tool', current='1.0.0', candidate='2.0.0')])
        self.assertEqual(fetch.call_count, 2)
        for bad in (short, {}, {'error': {'code': 'ENOTCACHED'}}):
            with self.subTest(bad=bad), patch.object(outdated, 'fetch', side_effect=map(json.dumps, [short, bad])):
                with self.assertRaises(Error): outdated.candidates(Backend('npm', True), [package])

    def test_legacy_long_rows_use_one_local_parent_name_check(self):
        packages = [self.npm_package(name, spec='^1') for name in ('a','b')]
        short = {p.name:self.edge(p, 'lib', '1.1.0') for p in packages}
        long = {k:dict(edge, type='dependencies') for k, edge in short.items()}
        tree = '\n'.join([packages[0].details['npm_root'], *(p.details['npm_path'] for p in packages)])
        with patch.object(outdated, 'fetch', side_effect=[json.dumps(short),json.dumps(long),tree]) as fetch:
            rows = outdated.candidates(Backend('npm'), packages)
        self.assertEqual([r['candidate'] for r in rows], ['1.1.0','1.1.0'])
        self.assertEqual(fetch.call_count, 3)
        self.assertEqual(fetch.call_args.args[0][:4], ['npm','ls','--all','--parseable'])
        linked = self.home/'link'
        target = self.home/'other'/'lib'
        target.mkdir(parents=True)
        linked.symlink_to(target, target_is_directory=True)
        collision = Path(packages[0].details['npm_path'])/'node_modules/lib'
        for problem in (collision, linked):
            with patch.object(outdated,'fetch',side_effect=[json.dumps(short),json.dumps(long),tree+'\n'+str(problem)]):
                with self.assertRaisesRegex(Error, 'distinguish'): outdated.candidates(Backend('npm'), packages)

    def test_invalid_inventory_shapes_fail_normally(self):
        for data in ([], {'dependencies':[]}, {'dependencies':{'tool':None}}, {'_dependencies':7}):
            with patch('pkgs_lib.backends.run', return_value=json.dumps(data)):
                with self.assertRaises(Error): Backend('npm',True).installed(npm_updates=True)

    def test_ambiguous_shared_paths_use_one_detailed_query_and_root_wanted(self):
        # A dependency can share the root's name and the direct package's path.
        a, b = self.npm_package('a', '^1'), self.npm_package('b', '^1')
        direct = self.edge(a, 'lib', '1.1.0')
        nested = self.edge(a, 'lib', '2.0.0')
        other = self.edge(b, 'lib', '2.0.0')
        short = {'a': [nested, direct], 'b': other}
        long = {'a': [dict(nested, dependedByLocation='node_modules/lib'), dict(direct, dependedByLocation='')],
                'b': dict(other, dependedByLocation='node_modules/lib')}
        for global_scope in (True, False):
            with patch.object(outdated, 'fetch', side_effect=map(json.dumps, [short, long])) as fetch:
                self.assertEqual(outdated.candidates(Backend('npm', global_scope), [a, b]),
                                 [dict(name='a', current='1.0.0', candidate='1.1.0')])
            self.assertEqual(fetch.call_args_list[-1].args[0][-4:], ['--long', '--', 'a', 'b'])
            self.assertEqual(fetch.call_count, 2)

    def test_native_query_targets_wanted_version_and_rejects_invalid_metadata(self):
        backend = Backend('npm', True); backend.operation_env = {'fixture': 'environment'}
        package = self.npm_package(spec='^1')
        edge = self.edge(package, 'lib', '1.1.0', dependedByLocation='')
        data = {'tool': edge}
        with patch.object(outdated, 'fetch', return_value=json.dumps(data)) as fetch:
            self.assertEqual(outdated.candidates(backend, [package]),
                             [{'name': 'tool', 'current': '1.0.0', 'candidate': '1.1.0'}])
        fetch.assert_called_once_with(['npm', 'outdated', '--json', '--global', '--', 'tool'],
                                      allowed=(0, 1), env=backend.operation_env)
        for value in ([], {'error': {}}, {'tool': None}, {'tool': []}, {'tool': {}}, {'tool': [edge, None]},
                      {'tool': {**edge, 'wanted': 7}}, {'tool': {**edge, 'current': '9.0.0'}},
                      {'tool': {**edge, 'location': '/unexpected'}},
                      {'tool': [edge, {**edge, 'wanted': '1.2.0'}]}):
            with self.subTest(value=value), patch.object(outdated, 'fetch', return_value=json.dumps(value)):
                with self.assertRaises(Error): outdated.candidates(backend, [package])


if __name__ == '__main__': unittest.main()
