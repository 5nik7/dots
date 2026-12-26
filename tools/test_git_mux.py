"""Local fixtures for the portable Git mux contract. No Gitmux or plugin required."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / 'plugins/git-it'
sys.path.insert(0, str(ROOT / 'lib/dots/git'))
import mux
import mux_view as view


class Mux(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='mux-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k
            in (
                'PATH',
                'PREFIX',
                'LD_PRELOAD',
                'LD_LIBRARY_PATH',
                'SystemRoot',
                'SystemDrive',
                'PATHEXT',
                'COMSPEC',
            )
        }
        self.env.update(
            HOME=str(self.home),
            USERPROFILE=str(self.home),
            DOTS=str(ROOT),
            XDG_CONFIG_HOME=str(self.home / 'config'),
            XDG_STATE_HOME=str(self.home / 'state'),
            XDG_CACHE_HOME=str(self.home / 'cache'),
            TMPDIR=str(self.home),
            GIT_CONFIG_NOSYSTEM='1',
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_NAME='Tests',
            GIT_COMMITTER_NAME='Tests',
            GIT_AUTHOR_EMAIL='test@example.invalid',
            GIT_COMMITTER_EMAIL='test@example.invalid',
            GIT_TERMINAL_PROMPT='0',
            GIT_CONFIG_COUNT='2',
            GIT_CONFIG_KEY_0='core.hooksPath',
            GIT_CONFIG_VALUE_0=os.devnull,
            GIT_CONFIG_KEY_1='protocol.file.allow',
            GIT_CONFIG_VALUE_1='always',
        )
        self.repo = self.create('-project ü')
        self.native = [sys.executable, '-B', ROOT / 'lib/dots/cli.py', 'git', 'mux']
        self.direct = [sys.executable, '-B', ROOT / 'lib/dots/git/mux.py']

    def execute(self, cwd, *cmd, code=0):
        r = subprocess.run(
            cmd, cwd=cwd, env=self.env, capture_output=True, text=True, timeout=15, check=False
        )
        self.assertEqual(r.returncode, code, (cmd, r.stdout, r.stderr))
        return r.stdout.rstrip('\n')

    def git(self, root, *args):
        return self.execute(root, 'git', *args)

    def create(self, name):
        repo = self.home / name
        repo.mkdir(parents=True)
        self.git(repo, 'init', '-b', 'main')
        (repo / 'a').write_text('a\n')
        self.git(repo, 'add', 'a')
        self.git(repo, 'commit', '-m', 'initial')
        return repo

    def snapshot(self, repo, *args, code=0):
        return json.loads(self.execute(repo, *self.direct, '--json', *args, code=code))

    def test_routes(self):
        self.git(self.repo, 'remote', 'add', 'origin', 'https://fake:PRIVATE@github.com/example/repo')
        (self.repo / 'a').write_text('b\nc\n')
        (self.repo / '-untracked ü').touch()
        ref = self.execute(self.repo, *self.direct, '--json')
        self.assertNotIn('PRIVATE', ref)
        expected = '󰊤 main !1 ?1 +2-1'
        routes = [self.native]
        if os.name != 'nt':
            routes.append([ROOT / 'bin/dots', 'git', 'mux'])
            if (PLUGIN / '.git').exists():
                routes.extend([[PLUGIN / 'git-it', 'mux'], [ROOT / 'bin/dots', 'git', 'it', 'mux']])
        for cmd in routes:
            self.assertEqual(self.execute(self.repo, *cmd, '--plain'), expected)
            self.assertEqual(self.execute(self.home, *cmd, '-C', self.repo, '--json'), ref)
        self.assertEqual(
            self.execute(self.home, *self.native[:-1], '-C', self.repo, 'mux', '--plain'), expected
        )
        self.assertEqual(self.execute(self.home, *self.direct), '')
        self.assertEqual(self.snapshot(self.home)['repositories'], [])
        for args, code in [
            (('--json', '--plain'), 2),
            (('--width', '0'), 2),
            (('--depth', '-1'), 2),
            (('-C', 'missing'), 3),
            (('--timeout-ms', '0'), 2),
        ]:
            self.execute(self.repo, *self.direct, *args, code=code)
        self.env['GIT_DIR'] = str(self.repo / '.git')
        self.execute(self.home, *self.direct, code=2)

    def test_renames_detached_unborn_and_stash(self):
        self.git(self.repo, 'mv', 'a', 'new name')
        (self.repo / 'new name').write_text('new\n')
        row = self.snapshot(self.repo)['repositories'][0]
        self.assertEqual((row['staged'], row['modified'], row['insertions'], row['deletions']), (1, 1, 1, 1))
        self.git(self.repo, 'stash')
        self.git(self.repo, 'checkout', '--detach')
        row = self.snapshot(self.repo, '--no-stats')['repositories'][0]
        self.assertEqual((row['branch'], row['stashed'], row['insertions']), (None, 1, None))
        self.git(self.repo, 'checkout', '--orphan', 'empty')
        self.assertIn('[no commits yet]', self.execute(self.repo, *self.direct, '--plain'))

    def test_conflict_divergence_deadline_and_worktree(self):
        self.git(self.repo, 'checkout', '-b', 'side')
        (self.repo / 'a').write_text('side\n')
        self.git(self.repo, 'commit', '-am', 'side')
        self.git(self.repo, 'checkout', 'main')
        self.git(self.repo, 'branch', '--set-upstream-to=side')
        (self.repo / 'a').write_text('main\n')
        self.git(self.repo, 'commit', '-am', 'main')
        self.assertIn('⇡1⇣1', self.execute(self.repo, *self.direct, '--plain'))
        wt = self.home / 'new worktree'
        self.git(self.repo, 'worktree', 'add', str(wt), 'side')
        self.assertEqual(self.snapshot(wt)['repositories'][0]['branch'], 'side')
        self.execute(self.repo, 'git', 'merge', 'side', code=1)
        self.assertIn('[merge] ⇡1⇣1 =1', self.execute(self.repo, *self.direct, '--plain'))
        self.assertEqual(self.snapshot(self.repo)['repositories'][0]['conflict'], 1)
        if os.name != 'nt':
            fake = self.home / 'git'
            fake.write_text('#!' + sys.executable + '\nimport time\ntime.sleep(5)\n')
            fake.chmod(0o700)
            self.env['PATH'] = str(self.home) + os.pathsep + self.env['PATH']
            data = self.snapshot(self.repo, '--timeout-ms', '80', code=1)
            self.assertEqual(data['reason'], 'deadline exceeded')

    def test_tree(self):
        parent = self.repo
        middle, leaf, sibling = [self.create(x) for x in ('middle', 'leaf', 'sibling')]

        def add(p, source, name):
            self.git(p, 'submodule', 'add', str(source), name)
            self.git(p, 'commit', '-am', 'child')

        add(middle, leaf, 'inner')
        add(parent, middle, 'plugins/mid')
        add(parent, sibling, 'other')
        active = parent / 'plugins/mid'
        self.git(active, 'submodule', 'update', '--init')
        (active / 'inner/a').write_text('changed')
        (parent / 'other/a').write_text('sibling')
        data = self.snapshot(active)
        self.assertTrue(data['complete'], data)
        self.assertEqual([r['role'] for r in data['repositories']], ['active', 'parent', 'child'])
        self.assertEqual([r['modified'] for r in data['repositories']], [0, 0, 1])
        self.assertEqual(len(data['links']), 2)
        self.assertIn('inner', self.execute(active, *self.direct, '--plain'))
        self.assertNotIn('other', str(data))
        for scope, n in [('children', 2), ('parents', 2), ('current', 1)]:
            self.assertEqual(len(self.snapshot(active, '--scope', scope)['repositories']), n)
        self.assertEqual(len(self.snapshot(active, '--depth', '0')['repositories']), 1)
        self.git(active / 'inner', 'commit', '-am', 'changed link')
        self.assertTrue(self.snapshot(active)['links'][-1]['moved'])
        self.git(active, 'add', 'inner')
        link = self.snapshot(active)['links'][-1]
        self.assertTrue(link['staged'])
        self.assertFalse(link['moved'])
        (active / 'inner').rename(self.home / 'moved')
        self.assertFalse(self.snapshot(active, code=1)['complete'])
        if os.name != 'nt':
            (active / 'inner').symlink_to(self.home / 'moved')
            self.assertIn('unsafe', self.snapshot(active, code=1)['repositories'][-1]['reason'])
        nested = self.create(parent / 'other' / 'unrelated')
        self.assertEqual(len(self.snapshot(nested)['repositories']), 1)

    def test_limits_and_deleted_pointer(self):
        source = self.create('child')
        self.git(self.repo, 'submodule', 'add', str(source), 'module')
        self.git(self.repo, 'commit', '-am', 'add child')
        from unittest.mock import patch

        with patch.dict(os.environ, self.env, clear=True):
            data = mux.snapshot(self.repo, view.options(changes=dict(max_repositories=1)))
        self.assertFalse(data['complete'])
        self.assertEqual(data['reason'], 'repository limit reached')
        self.git(self.repo, 'rm', 'module')
        self.git(self.repo, 'rm', '-f', '.gitmodules')
        data = self.snapshot(self.repo, code=1)
        self.assertTrue(data['links'][0]['staged'])
        self.assertIsNone(data['links'][0]['index'])
        self.assertEqual(data['repositories'][0]['link'], 1)

    @unittest.skipUnless((PLUGIN / '.git').exists() and os.name != 'nt', 'optional git-it')
    def test_helper_delivery(self):
        for src in (ROOT / 'lib/dots/git').glob('mux*.py'):
            self.assertEqual(src.read_bytes(), (PLUGIN / 'lib' / src.name).read_bytes())
        prefix = self.home / 'prefix'
        self.execute(self.home, 'bash', PLUGIN / 'install.sh', '--prefix', prefix)
        self.assertEqual(self.execute(self.repo, prefix / 'bin/git-it', 'mux', '--plain'), 'main')
        self.execute(self.home, 'bash', PLUGIN / 'uninstall.sh', '--prefix', prefix)
        self.assertFalse((prefix / 'lib/git-it/mux.py').exists())

    def test_literal_output(self):
        self.git(self.repo, 'branch', '-m', 'feat-#{@bad}-#(touch${IFS}X)|')
        self.assertIn('##{', self.execute(self.repo, *self.direct))
        expected = self.execute(self.repo, *self.direct, '--json')
        plain = self.execute(self.repo, *self.direct, '--plain')
        for policy in (
            dict(DOTS_COLOR='always', DOTS_ICONS='always'),
            dict(TERM='dumb', NO_COLOR='1', DOTS_COLOR='never'),
        ):
            self.env.update(policy)
            self.assertEqual(self.execute(self.repo, *self.native, '--json'), expected)
            self.assertEqual(self.execute(self.repo, *self.native, '--plain'), plain)
        for width in (1, 4, 7, 20, 40, 80, 120):
            raw = self.execute(self.repo, *self.direct, '--plain', '--width', str(width))
            self.assertLessEqual(view.cells(raw), width)
            self.assertNotIn('\033', raw)
        self.assertEqual(view.safe('a\x1b\n\u2028b'), 'a���b')

    def test_layout_and_metrics(self):
        self.assertEqual(
            view.DEFAULTS, json.loads((ROOT / 'default/config.json').read_bytes())['tmux']['settings']['git']
        )
        row = self.snapshot(self.repo)['repositories'][0]
        data = dict(complete=True, repositories=[row])
        opts = view.options(
            changes=dict(
                hide_clean=False,
                active=dict(layout=['branch', '|', 'remote', 'flags', 'stats']),
                branch_trim='center',
                branch_max_len=5,
                flags_without_count=True,
                swap_divergence=False,
                divergence_space=True,
            )
        )
        self.assertEqual(view.render(data, opts, plain=True), 'main | ✔')
        row.update(
            branch='abcd雪fgh',
            upstream='origin/abc',
            staged=3,
            untracked=2,
            modified=1,
            stashed=5,
            ahead=1,
            behind=2,
            insertions=12,
            deletions=3,
        )
        self.assertEqual(view.render(data, opts, plain=True), 'ab…gh | or…bc ⇣2 ⇡1 + ! ? * +12-3')
        opts['colors'] = {'git.branch': dict(fg='#abcd01', bg='black', underline=True, italic=True)}
        for width in (40, 80, 120):
            styled = view.render(data, opts, width)
            self.assertIn('fg=#abcd01', styled)
            self.assertIn('underscore,italics', styled)
            self.assertNotIn('\033', styled)
            self.assertLessEqual(view.cells(view.render(data, opts, width, plain=True)), width)


if __name__ == '__main__':
    unittest.main()
