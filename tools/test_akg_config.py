#!/usr/bin/env python3
"""Termux frontend selection through the shared native pkgs Config adapter."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import test_pkgs_integration as fixtures


class AkgConfig(unittest.TestCase):
    setUp = fixtures.PackageIntegration.setUp
    write = fixtures.PackageIntegration.write
    call = fixtures.PackageIntegration.call
    config_fixture = fixtures.PackageIntegration.config_fixture

    def test_native_cli_completion_and_popup(self):
        self.config_fixture()
        self.env.update(PATH=str(self.repo/'bin'), PREFIX=str(self.home/'usr'), TERMUX__PREFIX=str(self.home/'usr'),
                        TERMUX_VERSION='fixture', TERMUX_APP_PACKAGE_MANAGER='apt')
        key = 'pkgs.termux_frontend'
        path = Path(self.env['XDG_CONFIG_HOME'])/'pkgs/config.json'
        path.parent.mkdir(parents=True)
        initial = {'policies': {'npm': {'skip': ['foo']}}, 'preview': 'bottom:30%'}
        path.write_text(json.dumps(initial))
        command = [sys.executable, '-B', self.repo/'lib/dots/cli.py', 'config']

        def read(*args, code=0):
            return self.call([*command, *args], code=code)[0]

        self.assertEqual(read('get', key), b'auto\n')
        result = json.loads(read('explain', key, '--json'))
        self.assertEqual(result['constraints']['choices'], ['auto', 'pkg', 'akg'])
        self.assertEqual(result['constraints']['default'], 'auto')
        self.assertEqual(result['activation'], 'next invocation')
        read('set', key, 'alg', '--json', code=1)
        read('set', key, 'akg', '--dry-run', '--json')
        self.assertEqual(json.loads(path.read_text()), initial)
        self.assertIn('transaction', json.loads(read('set', key, 'pkg', '--json')))
        self.assertEqual(read('get', key), b'pkg\n')
        with patch.dict(os.environ, self.env, clear=True):
            from config_completion import value_candidates
            from config_menu import Inventory, Draft
            from profile_config import context
            from pkgs_lib.common import config
            self.assertEqual([v for v, _ in value_candidates(self.repo, key)], ['auto', 'pkg', 'akg'])
            inventory = Inventory(self.repo, context(self.repo)['current'])
            row = inventory.find(key)
            self.assertEqual((row.kind, row.value), ('pkgs', 'pkg'))
            Draft(inventory, row).prepare('akg').save()
            self.assertEqual(config()['termux_frontend'], 'akg')
        self.assertEqual(read('get', key), b'akg\n')
        read('get', 'apps.' + key, code=1)  # Only public keys are accepted by the CLI.
        self.assertEqual(json.loads(path.read_text()), dict(initial, termux_frontend='akg'))
        read('unset', key, '--json')
        self.assertEqual(read('get', key), b'auto\n')
        self.assertEqual(json.loads(path.read_text()), initial)


if __name__ == '__main__':
    unittest.main()
