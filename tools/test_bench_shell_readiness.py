"""The paired benchmark must compare equivalent tools and isolated state."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


@unittest.skipIf(os.name == 'nt', 'POSIX PTY readiness harness')
class ReadinessFixture(unittest.TestCase):
    def test_migration_compares_standalone_with_linked_using_the_same_tools(self):
        import bench_shell_readiness as bench
        layouts = []

        def observe(shell, prepared, *, command_latency, reload):
            env, home, _, _ = prepared
            repo = Path(env['DOTS'])
            self.assertTrue(command_latency and reload)
            self.assertIn('STARSHIP_CONFIG', env)
            self.assertTrue(repo.is_relative_to(home))
            for platform in ('termux', 'linux'):
                hook = repo/'profiles'/platform/'shells/init.fish'
                self.assertIn('dots_shell_tools all', hook.read_text())
            entry = Path(env['XDG_CONFIG_HOME'])/'fish/config.fish'
            self.assertTrue(entry.is_file())
            layouts.append(entry.is_symlink())
            return {'input_ms': 1, 'reload_ms': 1}

        args = ['bench', '--baseline', str(bench.ROOT), '--layout', 'migration', '--samples', '1',
                '--cold-samples', '1', '--shell', 'fish', '--with-tools', '--enable-native-tools',
                '--reload', '--command-latency']
        with patch.object(sys, 'argv', args), patch.object(bench, 'measure', observe), \
                patch.object(bench, 'executable', lambda name: sys.executable if name == 'fish' else None), \
                redirect_stdout(io.StringIO()):
            bench.main()
        self.assertEqual(layouts, [False, True, False, True])

    def test_mutable_shell_data_is_excluded(self):
        from bench_shell_readiness import copy_tree
        with tempfile.TemporaryDirectory() as name:
            source, target = Path(name)/'before', Path(name)/'copy'
            source.mkdir()
            for item in ('history.txt', 'history.sqlite3', 'history.sqlite3-wal', 'fish_variables',
                         'config.fish', 'pkgs.fish.pkgs-backup-1'):
                (source/item).write_text('fixture')
            copy_tree(source, target, source, target)
            self.assertEqual(list(target.iterdir()), [target/'config.fish'])


if __name__ == '__main__':
    unittest.main()
