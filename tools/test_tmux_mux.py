"""Exercise native Git status through private attached tmux clients without Gitmux."""

import os
import runpy
import shlex
import time
import unittest
from unittest.mock import patch

import test_git_mux as cli
import test_tmux_status as tm

ROOT = cli.ROOT


class Snapshots(unittest.TestCase):
    def test_render_resize_schedule_and_expiry(self):
        work = cli.Mux('test_routes')
        work.setUp()
        self.addCleanup(work.doCleanups)
        adapter = runpy.run_path(str(ROOT / 'config/tmux/git-native.py'))
        opts = adapter['options']()
        repo = work.repo.resolve()
        display = adapter['Display']()
        Cache = adapter['Cache']
        with patch.dict(os.environ, work.env, clear=True):
            key = adapter['identity'](repo, repo / '.git', opts)
            active = Cache('mux-active', key)
            tree = Cache('mux-tree', key)
            active.prepare()
            row = cli.mux.snapshot(repo, opts, active_only=True)
            now = time.time()

            def save(cache, seconds, failed=False):
                cache.write(
                    dict(
                        value=row,
                        updated=now - seconds,
                        failed=failed,
                        requested=now - seconds,
                        next_at=now + 100,
                    )
                )

            save(active, 0)
            save(tree, 0)
            with (
                patch('subprocess.Popen', side_effect=AssertionError('unexpected subprocess')),
                patch.object(Cache, 'schedule', autospec=True) as start,
            ):
                with patch('time.time', return_value=now + 0.1):
                    for width in (40, 80, 120, 40):
                        data = adapter['observe'](repo, opts)
                        self.assertTrue(data['complete'])
                        clients = [('20', width, 10)]
                        separate = display.place('$1', clients, data, opts, 'auto', False)
                        display.render('$1', clients, data, opts, separate, 2)
                    start.assert_not_called()
                with patch('time.time', return_value=now + 1.2):
                    adapter['observe'](repo, opts)
                    self.assertEqual([c.args[2][0] for c in start.call_args_list], ['mux-active'])
                start.reset_mock()
                with patch('time.time', return_value=now + 5.1):
                    adapter['observe'](repo, opts)
                    self.assertEqual([c.args[2][0] for c in start.call_args_list], ['mux-active', 'mux-tree'])
                save(active, 2, True)
                save(tree, 31)
                plain = lambda: adapter['line'](adapter['observe'](repo, opts), opts, plain=True)
                self.assertIn('~…1', plain())
                save(active, 31, True)
                self.assertEqual(plain(), ' ?')
                self.assertEqual(adapter['line'](adapter['observe'](work.home, opts), opts), '')
        self.assertEqual(adapter['separate']('auto', True, 10, 13, 1), (True, 2))
        self.assertEqual(adapter['separate']('auto', True, 10, 13, 2), (False, 3))
        self.assertEqual(adapter['separate']('auto', True, 10, 14, 0), (True, 1))
        self.assertEqual(adapter['separate']('auto', True, 10, 14, 1), (False, 2))


def attach(fixture, repo, width=120):
    inner, command = fixture.server('mux-inner')
    outer, _ = fixture.server('mux-view', termux=False)
    fixture.write_theme()
    config = fixture.write_config(workspace_hooks=False)
    with config.open('a') as out:
        out.write('\nset -g @dots-git-provider native\n')
    (fixture.tmux_config / 'bar-control.py').symlink_to(ROOT / 'config/tmux/bar-control.py')
    inner('source-file', str(config))
    inner('respawn-pane', '-k', '-c', str(repo), 'sleep 240')
    inner('set-option', '-gw', 'automatic-rename', 'off')
    inner('rename-window', 'fixture')
    outer('set-option', '-g', 'status', 'off')
    outer('set-option', '-g', 'default-terminal', 'tmux-256color')
    join = shlex.join(['env', '-u', 'TMUX', '-u', 'TMUX_PANE', *command, 'attach-session', '-t', 'fixture'])
    outer('new-session', '-d', '-s', 'view', '-x', str(width), '-y', '24', join)
    deadline = time.monotonic() + 6
    while not inner('list-clients', '-F', '#{client_pid}'):
        if time.monotonic() > deadline:
            raise AssertionError('private attachment unavailable')
        time.sleep(0.05)
    fixture.await_screen(outer, 'view', lambda rows: any('main' in r for r in rows[:3]), timeout=14)
    return inner, outer, join


@unittest.skipUnless(tm.TMUX and os.name == 'posix', 'tmux required')
class Native(unittest.TestCase):
    def setUp(self):
        self.fixture = tm.TmuxStatus('test_layout_and_template_ownership')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.work = cli.Mux('test_routes')
        self.work.setUp()
        self.addCleanup(self.work.doCleanups)
        self.repo = self.work.repo
        self.fixture.env.update({k: v for k, v in self.work.env.items() if k.startswith('GIT_')})
        self.work.git(self.repo, 'remote', 'add', 'origin', 'https://github.com/test/project')
        self.inner, self.outer, self.join = attach(self.fixture, self.repo, 40)

    def await_rows(self, index, text, target='view'):
        rows = self.fixture.await_screen(
            self.outer,
            target,
            lambda rs: len(rs) > index and text in rs[index] and sum(text in r for r in rs[:3]) == 1,
            timeout=12,
        )
        return self.fixture.plain(rows[index])

    def test_adapt_and_return(self):
        self.assertIn('󰊤', self.await_rows(1, 'main'))
        (self.repo / 'a').write_text('changed\n' * 123)
        for i in range(15):
            (self.repo / f'file{i}').touch()
        self.assertIn('?15', self.await_rows(1, '+123-1'))
        # A growing label first displaces the metrics, then the branch.
        self.inner('rename-window', 'long-window-name')
        self.assertIn('?15', self.await_rows(2, '+123-1'))
        self.assertIn('main', self.await_rows(1, 'long-window-name'))
        self.work.git(self.repo, 'branch', '-m', 'long-branch-name')
        self.assertIn('+123-1', self.await_rows(2, 'long-branch-name'))
        self.work.git(self.repo, 'branch', '-m', 'main')
        self.outer('resize-window', '-t', 'view', '-x', '80', '-y', '24')
        self.await_rows(1, '+123-1')
        self.outer('resize-window', '-t', 'view', '-x', '120', '-y', '24')
        self.await_rows(1, '+123-1')
        self.outer('new-session', '-d', '-s', 'second', '-x', '40', '-y', '24', self.join)
        self.await_rows(2, '+123-1', 'second')
        self.await_rows(1, '+123-1')
        for i in range(15):
            (self.repo / f'file{i}').unlink()
        (self.repo / 'a').write_text('a\n')
        self.await_rows(1, 'main')
        self.await_rows(1, 'main', 'second')
        self.inner('respawn-pane', '-k', '-c', str(self.fixture.home), 'sleep 50')
        self.fixture.await_screen(self.outer, 'view', lambda rs: all('main' not in r for r in rs[:3]))

    def test_active_workspace_and_submodule_resize(self):
        import sys
        with patch.object(sys, 'path', [str(ROOT / 'lib/dots'), *sys.path]):
            from tmux_workspaces import Workspaces

        source = self.work.create('source')
        self.work.git(self.repo, 'submodule', 'add', str(source), 'git-it')
        self.work.git(self.repo, 'commit', '-am', 'add child')
        child = self.repo / 'git-it'
        self.inner('respawn-pane', '-k', '-c', str(child), 'sleep 120')
        self.inner('rename-window', 'git-it')
        self.inner('set', '-g', '@dots-codex-snapshot', '|@0:idle|')
        self.inner('set', '-g', '@dots-codex-usage', '')
        with patch.dict(os.environ, self.fixture.env, clear=True):
            workspace = Workspaces(socket=self.inner('display-message', '-p', '#{socket_path}'))
            workspace.register('$0')
            workspace.reconcile(session='$0')
        project = f'▏󰊤 {self.repo.name}▕▏ git-it▕▏\u00a0▕'
        self.await_rows(1, project + '▏main')
        (child / 'a').write_text('changed\n' * 123)
        for index in range(3):
            (child / str(index)).touch()
        self.await_rows(2, '▏!1 ?3 +123-1')
        self.await_rows(1, project + '▏main▕')
        self.outer('resize-window', '-t', 'view', '-x', '80', '-y', '24')
        self.await_rows(1, project + '▏main !1 ?3 +123-1 · ↑ ' + self.repo.name)
        self.inner('set', '-g', '@dots-codex-usage', 'Q' * 51)
        self.await_rows(2, '▏main !1 ?3 +123-1')
        self.inner('set', '-g', '@dots-codex-usage', '')
        self.await_rows(1, project + '▏main !1 ?3 +123-1')

    def test_literal_and_forced_placement(self):
        self.inner('set', '-g', '@dots-git-placement', 'row')
        self.await_rows(2, 'main')
        self.inner('set', '-g', '@bad', 'EXPANDED')
        self.work.git(self.repo, 'branch', '-m', 'x-#{@bad}')
        text = self.await_rows(2, 'x-#{@bad}')
        self.assertNotIn('EXPANDED', text)
        self.inner('set', '-g', '@dots-git-placement', 'inline')
        self.await_rows(1, 'x-#{@bad}')
        self.inner('set', '-g', '@dots-git-snapshot', '|OVERRIDE')
        self.assertNotIn('x-#{@bad}', self.await_rows(1, 'OVERRIDE'))

    def test_manual_height_and_disabled_component(self):
        self.inner('set-option', '-t', 'fixture', 'status', '2')
        self.inner('set-option', '-g', '@dots-git-placement', 'row')
        (self.repo / 'a').write_text('new\n' * 1234)
        self.await_rows(1, '!1')
        self.assertEqual(self.inner('show', '-qvt', 'fixture', 'status'), '2')
        self.assertEqual(self.inner('show', '-qvt', 'fixture', '@dots-git-visible'), '')
        self.inner('set-option', '-ut', 'fixture', 'status')
        self.await_rows(2, '+1234-1')
        self.inner('set-option', '-g', '@dots-git-provider', 'off')
        self.fixture.await_screen(self.outer, 'view', lambda rs: all('main' not in r for r in rs[:3]))
        self.inner('set-option', '-g', '@dots-git-provider', 'native')
        self.await_rows(2, '+1234-1')

    def test_related_changes_and_separate_client_budgets(self):
        source = self.work.create('source')
        self.work.git(self.repo, 'submodule', 'add', str(source), 'nested')
        self.work.git(self.repo, 'commit', '-am', 'nested')
        (self.repo / 'nested/a').write_text('changed\n')
        self.outer('new-session', '-d', '-s', 'wide', '-x', '120', '-y', '24', self.join)
        self.await_rows(1, 'nested', 'wide')
        for i in range(3):
            (self.repo / f'untracked-{i}').touch()
        self.work.git(self.repo / 'nested', 'branch', '-m', 'long-nested-branch-name')
        (self.repo / 'nested/extra').touch()
        wide = self.await_rows(1, ' nested !1 ?1', 'wide')
        self.assertNotIn('long-nested', wide)
        self.assertEqual(wide.count(''), 1)
        # The shorter child fits even at 40 cells. Force real pressure on
        # just this client to check that it can still collapse independently.
        self.await_rows(1, '?3 ·  nested !1 ?1')
        self.outer('resize-window', '-t', 'view', '-x', '32', '-y', '24')
        self.await_rows(1, '?3 …1')
        self.await_rows(1, '?3 ·  nested !1 ?1', 'wide')
        self.outer('resize-window', '-t', 'view', '-x', '40', '-y', '24')
        self.inner('respawn-pane', '-k', '-c', str(self.repo / 'nested'), 'sleep 90')
        self.await_rows(1, self.repo.name, 'wide')
        self.await_rows(1, 'long-nested')
        self.assertIn('!1', self.await_rows(2, self.repo.name))


if __name__ == '__main__':
    unittest.main()
