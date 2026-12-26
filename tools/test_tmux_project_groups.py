#!/usr/bin/env python3
"""Grouped project status rows with real workspace reconciliation and private clients."""
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import time
import unittest
from unittest.mock import patch

import test_config_layout as layout
import test_tmux_workspaces as workspaces
import tmux_workspaces


BLUE = (0, 0, 255)
CYAN = (0, 255, 255)
MUTED = (136, 136, 136)
SELECTION = (101, 67, 33)
BACKGROUND = (17, 34, 51)
DARK_BACKGROUND = (34, 51, 68)
DARKER_BACKGROUND = (1, 2, 3)
LIGHTER_BACKGROUND = (68, 85, 102)


@unittest.skipUnless(workspaces.TMUX and workspaces.BASH and shutil.which('git'),
                     'native tmux, Bash and Git required')
class ProjectGroups(unittest.TestCase):
    repo = workspaces.WorkspacesTest.repo
    wait = workspaces.WorkspacesTest.wait
    viewers = workspaces.WorkspacesTest.viewers

    def setUp(self):
        self.fx = layout.GeneratedStatus('test_layout_and_template_ownership')
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        for name in ('bash', 'sh', 'env', 'sleep', 'tmux', 'git', 'python3'):
            (self.fx.tools / name).symlink_to(shutil.which(name))
        template = self.fx.root / 'empty-git-template'
        template.mkdir()
        self.fx.env.update(PATH=str(self.fx.tools), GIT_CONFIG_NOSYSTEM='1',
                           GIT_TEMPLATE_DIR=str(template))
        env = patch.dict(os.environ, self.fx.env, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.inner, self.base = self.fx.server('projects')
        self.inner('set-option', '-g', 'default-shell', workspaces.BASH)
        self.inner('set-option', '-g', 'default-command', 'sleep 180')
        self.w = workspaces.Workspaces(socket=self.base[-1])
        # Keep real formats and explicit reconciliation, with deterministic
        # provider outputs and no background workspace updates during assertions.
        layout.fixtures.TmuxStatus.write_theme(self.fx)
        self.active_number_fg = (85, 255, 85)
        self.inner('source-file', str(self.fx.write_config(workspace_hooks=False)))
        self.inner('set-option', '-gw', 'automatic-rename', 'off')
        self.inner('set-option', '-g', 'renumber-windows', 'off')
        self.provider_formats = {key: self.inner('show-options', '-gqv', key)
                                 for key in ('@dots-codex-snapshot', '@dots-git-snapshot')}
        for name, value in (('codex-snapshot',''), ('git-snapshot',''), ('remote-icon',''),
                            ('termux-daylight','day'), ('termux-battery','80%'), ('termux-numbers','')):
            self.inner('set-option', '-g', '@dots-' + name, value)

    def publish(self, custom=False, providers=False, *, codex=''):
        path = self.fx.repo / 'default/config.json'
        data = json.loads(path.read_text())
        data['tmux']['icons']['harness']['codex'] = codex
        data['tmux']['settings']['indicators']['subagents']['digits'] = 'superscript'
        if custom:
            data['tmux']['formatting']['main_left'] = ['windows', 'session']
            data['tmux']['settings']['windows']['digits'] = 'subscript'
        path.write_text(json.dumps(data))
        theme = self.fx.write_theme()
        self.inner('source-file', str(theme))
        controls = Path(self.fx.env['XDG_STATE_HOME']) / 'dots/current/theme/tmux-controls.conf'
        self.inner('source-file', str(controls))
        self.active_number_fg = self.fx.active_number_fg
        if providers:
            for key, value in self.provider_formats.items():
                self.inner('set-option', '-g', key, value)
        else:
            self.inner('set-option', '-g', '@dots-remote-icon', '')

    def create(self, directory):
        session = self.w.create(str(directory))
        self.inner('rename-window', '-t', session + ':1', directory.name.replace('#', '##'))
        return session

    def add(self, session, index, directory):
        # Pass the cwd through a literal option so format punctuation in a
        # directory name is not interpreted by new-window -c.
        cwd = str(directory)
        if '#' in cwd:
            self.inner('set-option', '-t', session + ':', '@fixture-cwd', cwd)
            cwd = '#{@fixture-cwd}'
        return self.inner('new-window', '-d', '-P', '-F', '#{window_id}', '-t', f'{session}:{index}',
                          '-n', directory.name.replace('#', '##'), '-c', cwd, 'sleep 180')

    def example(self):
        self.dots = self.repo('dots')
        self.codex = self.repo('codex-termux')
        config = self.dots / 'config'
        config.mkdir()
        session = self.create(self.dots)
        self.agent = self.add(session, 2, self.dots)
        self.add(session, 3, self.codex)
        self.add(session, 4, self.codex)
        self.add(session, 5, config)
        before = self.inventory(session)
        selected = self.display(session, '#{window_id}')
        self.w.reconcile(session=session)
        slots = before.splitlines()
        # Sorting exchanges complete windows while leaving the selected ID and
        # equal-directory order intact. All original panes and PIDs survive.
        self.assertEqual(self.inventory(session).splitlines(), [
            f'{index}/' + slots[old].split('/', 1)[1]
            for index, old in enumerate((2, 3, 0, 1, 4), 1)])
        self.assertEqual(self.display(session, '#{window_id}'), selected)
        return session

    def inventory(self, session):
        return self.inner('list-windows', '-t', session, '-F',
                          '#{window_index}/#{window_id}/#{window_name}/#{pane_id}/#{pane_pid}')

    def snapshot(self, *states):
        flags = '|' + ''.join(self.agent + ':' + state + '|' for state in states)
        self.inner('set-option', '-g', '@dots-codex-snapshot', flags)

    def display(self, session, fmt):
        return self.inner('display-message', '-p', '-t', session + ':', fmt)

    def row(self, outer, expected, active=None, viewer='view0', selected=None):
        def settled(rows):
            return (len(rows) > 1 and self.fx.plain(rows[1]).rstrip() == expected
                    and (not active or self.fx.bold_at(rows[1], active))
                    and (not selected or self.fx.colors_at(rows[1], selected)['fg'] == self.active_number_fg))
        row = self.fx.await_screen(outer, viewer, settled, styled=True)[1]
        # Include the first rendered edge even on a linked or ungrouped window.
        for offset, char in enumerate(expected):
            if char in '▏▕':
                self.assertEqual(self.fx.colors_at(row, expected, offset)['fg'],
                                 DARKER_BACKGROUND if char == '▏' else BACKGROUND,
                                 (viewer, expected, offset))
        return row

    def heading(self, row, name, *, active=False, fg=None, bg=None, edge_bg=None):
        self.assertEqual(self.fx.bold_at(row, name), active, name)
        self.assertFalse(self.fx.dim_at(row, name), name)
        self.assertEqual(self.fx.colors_at(row, name), {
            'fg': fg or (CYAN if active else MUTED),
            'bg': bg or (SELECTION if active else DARK_BACKGROUND)}, name)
        # Each heading owns its edges, including the parent highlight.
        label = '▏' + name + '▕'
        if label in self.fx.plain(row):
            edge_bg = edge_bg or bg or (SELECTION if active else DARK_BACKGROUND)
            for offset in (0, len(label) - 1):
                self.assertEqual(self.fx.colors_at(row, label, offset), {'fg': BACKGROUND if offset else DARKER_BACKGROUND, 'bg': edge_bg})

    def headers(self, row, active):
        for name in ('dots', 'codex-termux'):
            self.heading(row, name, active=active == name)

    def test_default_home_and_duplicate_windows_without_a_project(self):
        home = self.fx.home / 'home'
        home.mkdir()
        session = self.w.create(str(home), identity='12-34', origin='12-34')
        self.inner('set-option', '-w', '-t', session + ':1', 'automatic-rename', 'on')
        self.agent = self.display(session, '#{window_id}')
        outer, _ = self.viewers([session], width=40)
        self.heading(self.row(outer, '▏home▕', 'home'), 'home', active=True, fg=BLUE)
        self.publish()
        self.snapshot('idle')
        # The 40-column badge owns ten cells, including the padded icon.
        self.heading(self.row(outer, '▏home▕▏\u00a0▕', 'home'), 'home', active=True, fg=BLUE)
        outer('resize-window', '-t', 'view0', '-x', '80', '-y', '24')
        row = self.row(outer, '▏home▕▏\u00a0▕', 'home')
        self.heading(row, 'home', active=True, fg=BLUE)
        self.assertEqual(self.fx.colors_at(row, '')['fg'], (204, 221, 238))
        self.inner('set-option', '-g', '@dots-codex-snapshot', '')
        self.add(session, 2, home)
        self.w.reconcile(session=session)
        row = self.row(outer, '▏home▕▏1▕▏2▕', 'home', selected='1')
        self.heading(row, 'home', active=True, fg=BLUE)
        self.assertEqual(self.w.metadata(session)['projects'], [])
        self.assertEqual(self.w.metadata(session)['origin'], '12-34')

    def test_home_and_hidden_directory_order_with_separate_cells(self):
        home = self.fx.home / 'home'
        dots = self.repo('home/dots')
        config = home / '.config'
        config.mkdir()
        session = self.create(dots)
        self.add(session, 2, config)
        self.w.reconcile(session=session)
        outer, _ = self.viewers([session], width=80)
        row = self.row(outer, '▏.config▕▏1▕▏ dots▕▏2▕', 'dots', selected='2')
        self.heading(row, '.config')
        self.heading(row, 'dots', active=True)
        self.inner('select-window', '-t', session + ':1')
        row = self.row(outer, '▏.config▕▏1▕▏ dots▕▏2▕', '.config', selected='1')
        self.heading(row, '.config', active=True, fg=BLUE)
        self.heading(row, 'dots')
        self.add(session, 3, home)
        self.add(session, 4, config)
        self.w.reconcile(session=session)
        self.publish()
        expected = '▏home▕▏1▕▏.config▕▏2▕▏3▕▏ dots▕▏4▕'
        row = self.row(outer, expected, '.config', selected='2')
        self.heading(row, 'home')
        self.heading(row, '.config', active=True, fg=BLUE)
        self.heading(row, 'dots')
        self.inner('select-window', '-t', session + ':1')
        row = self.row(outer, expected, 'home', selected='1')
        self.heading(row, 'home', active=True, fg=BLUE)
        self.heading(row, '.config')

    def test_open_superproject_highlight_requires_a_real_gitlink(self):
        package = self.fx.home / 'com.termux'
        self.enterContext(patch.object(tmux_workspaces, 'TERMUX_ROOT', package))
        home = package / 'files/home'
        dots = self.repo('com.termux/files/home/dots')
        config = dots / 'config'
        nvim = self.repo('com.termux/files/home/dots/config/nvim')
        session = self.create(package)
        for index, path in enumerate((nvim, dots, home, config, dots), 2):
            self.add(session, index, path)
        self.w.reconcile(session=session)
        outer, _ = self.viewers([session], width=120)
        expected = '▏termux▕▏1▕▏home▕▏2▕▏ dots▕▏3▕▏4▕▏config▕▏5▕▏ nvim▕▏6▕'
        row = self.row(outer, expected, 'termux', selected='1')
        self.heading(row, 'termux', active=True, fg=BLUE)
        self.heading(row, 'home')
        self.inner('select-window', '-t', session + ':6')
        row = self.row(outer, expected, 'nvim', selected='6')
        self.heading(row, 'nvim', active=True)
        self.heading(row, 'dots')
        # A nested repository becomes a submodule only once its parent tracks
        # the gitlink. Both repositories are local to this test.
        def git(root, *args):
            return subprocess.check_output(['git', '-C', str(root), *args],
                                           env=self.fx.env, text=True).strip()
        git(nvim, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            'commit', '-q', '--allow-empty', '-m', 'Fixture')
        git(dots, 'update-index', '--add', '--cacheinfo',
            '160000,' + git(nvim, 'rev-parse', 'HEAD') + ',config/nvim')
        self.assertEqual(git(nvim, 'rev-parse', '--show-superproject-working-tree'), str(dots.resolve()))
        self.w.reconcile(session=session)
        expected = expected.replace(' nvim', ' nvim')
        for generated in (False, True):
            if generated:
                self.publish()
            self.inner('select-window', '-t', session + ':2')
            row = self.row(outer, expected, 'home', selected='2')
            self.heading(row, 'home', active=True, fg=BLUE)
            self.heading(row, 'termux')
            self.heading(row, 'dots')
            self.inner('select-window', '-t', session + ':6')
            row = self.row(outer, expected, 'nvim', selected='6')
            self.heading(row, 'nvim', active=True)
            self.heading(row, 'dots', fg=CYAN, bg=LIGHTER_BACKGROUND)
            for name in ('config', 'home', 'termux'):
                self.heading(row, name)

    def test_project_submodule_and_parent_cells(self):
        from profile_config import context
        from style_config import Styles
        import tomllib

        dots = self.repo('dots')
        child = self.repo('dots/git-it')
        def git(root, *args):
            return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()
        git(dots, 'remote', 'add', 'origin', 'https://github.com/example/dots')
        git(child, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            'commit', '-q', '--allow-empty', '-m', 'Fixture')
        git(dots, 'update-index', '--add', '--cacheinfo',
            '160000,' + git(child, 'rev-parse', 'HEAD') + ',git-it')
        session = self.create(dots)
        self.agent = self.display(session, '#{window_id}')
        self.snapshot('idle')
        self.publish()
        self.inner('set', '-g', '@dots-git-snapshot', self.provider_formats['@dots-git-snapshot'])
        self.inner('set', '-g', '@dots-native-git', '#[fg=#cba6f7]main#[default]')
        outer, _ = self.viewers([session], width=40)
        row = self.row(outer, '▏󰊤 dots▕▏\u00a0▕▏main▕', 'dots')
        self.heading(row, 'dots', active=True)
        self.assertTrue(self.fx.bold_at(row, ''))
        self.assertEqual(self.fx.colors_at(row, 'main')['bg'], LIGHTER_BACKGROUND)
        self.inner('respawn-pane', '-k', '-t', session + ':1', '-c', str(child), 'sleep 180')
        self.inner('rename-window', '-t', session + ':1', 'git-it')
        self.w.reconcile(session=session)
        together = '▏󰊤 dots▕▏ git-it▕▏\u00a0▕▏main▕'
        row = self.row(outer, together, 'git-it')
        self.heading(row, 'dots', fg=CYAN, bg=LIGHTER_BACKGROUND)
        self.heading(row, 'git-it', active=True)
        for label, fill in (('▏󰊤 dots▕', LIGHTER_BACKGROUND), ('▏ git-it▕', SELECTION)):
            for offset in (0, len(label) - 1):
                self.assertEqual(self.fx.colors_at(row, label, offset)['bg'], fill)
        first = self.w.option(session, '@dots-workspace-group-before-1')
        self.assertLess(first.index('@dots-project-parent-after'), first.index('#[range=window|1]'))
        self.assertEqual(first.count('#[range=window|'), 1)
        with (self.fx.repo / 'profiles/termux/colors.toml').open('a') as profile:
            profile.write('\n[apps.tmux.windows.project.parent]\nfg="palette.sky"\n')
        theme = workspaces.REPO / 'themes/catppuccin-mocha'
        palette = tomllib.loads((theme / 'palette.toml').read_text())
        selected = context(self.fx.repo, 'termux')
        selected['facts']['platform'] = 'termux'
        def refresh(swatches):
            colors = dict(cyan='#00ffff', selection='#654321', lighter_background='#445566',
                          blue='#0000ff', dark_background='#223344', muted='#888888',
                          light_foreground='#ccddee', dark_foreground='#778899')
            styles = Styles(self.fx.repo, selected, palette=dict(colors=colors, palette=swatches))
            path = self.fx.root / 'cells.conf'
            path.write_text(layout.layout(self.fx.repo, selected, styles))
            self.inner('source-file', str(path))
        refresh({})
        self.heading(self.row(outer, together), 'dots', fg=CYAN, bg=LIGHTER_BACKGROUND)
        refresh(palette)
        sky = (137, 220, 235)
        row = self.fx.await_screen(outer, 'view0', lambda rows: len(rows) > 1
            and self.fx.plain(rows[1]).rstrip() == together
            and self.fx.colors_at(rows[1], 'dots')['fg'] == sky, styled=True)[1]
        self.heading(row, 'dots', fg=sky, bg=LIGHTER_BACKGROUND)
        self.heading(row, 'git-it', active=True)
        self.assertEqual(self.fx.colors_at(row, '󰊤')['fg'], sky)
        self.assertEqual(self.fx.colors_at(row, '')['fg'], CYAN)
        self.inner('set', '-g', '@dots-codex-snapshot', '')
        self.add(session, 2, dots)
        self.add(session, 3, child)
        self.w.reconcile(session=session)
        self.inner('select-window', '-t', session + ':3')
        outer('resize-window', '-t', 'view0', '-x', '80', '-y', '24')
        self.inner('set', '-g', '@dots-native-git', 'main !9 ?3 +123-11')
        row = self.row(outer, '▏󰊤 dots▕▏1▕▏ git-it▕▏2▕▏3▕▏main !9 ?3 +123-11▕',
                       'git-it', selected='3')
        self.heading(row, 'dots', fg=sky, bg=LIGHTER_BACKGROUND)
        self.heading(row, 'git-it', active=True)
        for digit in '12':
            self.assertEqual(self.fx.colors_at(row, '▏' + digit + '▕', 1)['fg'], (119, 136, 153))
            self.assertTrue(self.fx.bold_at(row, digit))
            self.assertFalse(self.fx.dim_at(row, digit))

    def test_single_and_repeated_project_subdirectory(self):
        project = self.repo('dots')
        config = project / 'config'
        config.mkdir()
        session = self.create(config)
        self.publish()
        outer, _ = self.viewers([session], width=40)
        row = self.row(outer, '▏ dots▕▏config▕', 'config')
        self.heading(row, 'dots', active=True)
        self.heading(row, 'config', active=True, fg=BLUE)
        self.add(session, 2, project)
        self.add(session, 3, config)
        self.w.reconcile(session=session)
        expected = '▏ dots▕▏1▕▏config▕▏2▕▏3▕'
        row = self.row(outer, expected, 'config', selected='2')
        self.heading(row, 'dots', active=True)
        self.heading(row, 'config', active=True, fg=BLUE)
        self.inner('select-window', '-t', session + ':1')
        row = self.row(outer, expected, 'dots', selected='1')
        self.heading(row, 'config')
        # Session numbers still distinguish duplicate project sessions.
        # A second subdirectory heading must not repeat the session number.
        self.inner('set-option', '-t', session, '@dots-session-number', '7')
        self.row(outer, '▏7  dots▕▏1▕▏config▕▏2▕▏3▕', 'dots', selected='1')

    def test_manual_order_keeps_separate_runs_and_native_indices(self):
        self.inner('set-option', '-g', '@dots-window-order', 'manual')
        project, other = self.repo('dots'), self.repo('codex-termux')
        session = self.create(project)
        for index, directory in enumerate((project, other, project, project), 2):
            self.add(session, index, directory)
        before = self.inventory(session)
        self.w.reconcile(session=session)
        self.assertEqual(self.inventory(session), before)
        outer, _ = self.viewers([session], width=80)
        self.row(outer, '▏ dots▕▏1▕▏2▕▏ codex-termux▕▏3▕▏ dots▕▏4▕▏5▕', selected='1')

    def test_move_keys_stay_in_the_same_directory_until_manual_order(self):
        home = self.fx.home / 'home'
        project = self.repo('home/.config')
        archive = home / 'archive'
        archive.mkdir()
        session = self.create(home)
        first = self.display(session, '#{window_id}')
        self.add(session, 2, archive)
        self.add(session, 3, project)
        self.w.reconcile(session=session)
        outer, _ = self.viewers([session])
        # The ordinary child still gives home a heading across a project boundary.
        row = self.row(outer, '▏home▕▏1▕▏ .config▕▏2▕▏archive▕▏3▕', 'home', selected='1')
        self.heading(row, 'home', active=True, fg=BLUE)
        second = self.add(session, 4, home)
        self.w.reconcile(session=session)
        self.row(outer, '▏home▕▏1▕▏2▕▏ .config▕▏3▕▏archive▕▏4▕', selected='1')
        # A second key confirms the client processed even a blocked move.
        self.inner('bind-key', '-n', 'F12', 'set-option', '-g', '@fixture-moved', 'done')

        def move(direction, index):
            self.inner('set-option', '-g', '@fixture-moved', 'pending')
            outer('send-keys', '-t', 'view0', 'M-S-' + direction, 'F12')
            self.wait(lambda: self.display(session, '#{@fixture-moved}') == 'done')
            self.assertEqual(self.display(session, '#{window_index}/#{window_id}'), f'{index}/{first}')

        before = self.inventory(session)
        move('Left', 1)  # No wrap to archive.
        self.assertEqual(self.inventory(session), before)
        move('Right', 2)
        self.w.reconcile(session=session)
        swapped = self.inventory(session)
        self.assertTrue(swapped.startswith(f'1/{second}/'))
        move('Right', 2)  # No crossing into .config.
        self.assertEqual(self.inventory(session), swapped)
        move('Left', 1)
        self.assertEqual(self.inventory(session), before)
        self.inner('set-option', '-g', '@dots-window-order', 'manual')
        move('Left', 4)
        self.w.reconcile(session=session)
        self.row(outer, '▏archive▕▏1▕▏home▕▏2▕▏ .config▕▏3▕▏home▕▏4▕', selected='4')

    def test_native_generated_and_custom_rows_select_real_windows(self):
        session = self.example()
        before = self.inventory(session)
        self.snapshot('idle')
        outer, clients = self.viewers([session], width=120)
        for variant in ('native', 'generated', 'custom'):
            with self.subTest(variant=variant):
                if variant != 'native':
                    self.publish(custom=variant == 'custom')
                glyph = '\u00a0'
                digits = '₁₂₃₄₅' if variant == 'custom' else '12345'
                expected = ('▏ codex-termux▕▏1▕▏2▕▏ dots▕▏3▕▏4 ' + glyph + '▕▏config▕▏5▕'
                            ).translate(str.maketrans('12345', digits))
                for width in (56, 66, 80, 120):
                    outer('resize-window', '-t', 'view0', '-x', str(width), '-y', '24')
                    self.wait(lambda: self.inner('display-message', '-p', '-c', clients[0],
                                                 '#{client_width}') == str(width))
                    row = self.row(outer, expected, 'dots')
                    self.headers(row, 'dots')
                    self.assertEqual(self.fx.colors_at(row, glyph)['fg'], (119, 136, 153))
                    self.assertIn(glyph, row)
                for needle, target, active in (('codex-termux', 1, 'codex-termux'),
                                               ('config', 5, 'dots'), (digits[3], 4, 'dots'),
                                               ('dots', 3, 'dots')):
                    # Feed real SGR clicks to the nested tmux client, far enough
                    # apart to avoid double-click actions on adjacent targets.
                    time.sleep(.4)
                    x = expected.index(needle) + 1
                    outer('send-keys', '-t', 'view0', '-l', f'\x1b[<0;{x};2M\x1b[<0;{x};2m')
                    self.wait(lambda: self.display(session, '#{window_index}') == str(target))
                    row = self.row(outer, expected, active, selected=digits[target-1])
                    self.headers(row, active)
                    self.heading(row, 'config', active=target == 5, fg=BLUE if target == 5 else MUTED)
                    if target == 4:
                        self.assertEqual(self.fx.colors_at(row, glyph)['fg'], (204, 221, 238))
                self.assertEqual(self.inventory(session), before)

    def test_alerts_and_scrolling_follow_grouped_index(self):
        session = self.example()
        self.publish()
        outer, _ = self.viewers([session], width=56)
        head = '▏ codex-termux▕▏1▕▏2▕▏ dots▕▏3▕'
        tail = '▏config▕▏5▕'
        for states, label, color in (
                (('idle','attention','finished'), '▏4 󰄴\u00a0▕', (85,255,85)),
                (('idle','attention','finished','plan_ready'), '▏4 󰘥\u00a0▕', (255,255,0)),
                (('question','attention'), '▏4 󰘥\u00a0▕', (255,85,85))):
            self.snapshot(*states)
            expected = head + label + tail
            row = self.fx.await_screen(outer, 'view0', lambda rows: len(rows) > 1
                and self.fx.plain(rows[1]).rstrip() == expected
                and self.fx.colors_at(rows[1], label, 3)['fg'] == color, styled=True)[1]
            self.headers(row, 'dots')
            for offset, char in enumerate(label):
                fg = BACKGROUND if char in '▏▕' and 'plan_ready' not in states else color
                if char == '4':
                    fg = (119, 136, 153)
                    self.assertTrue(self.fx.bold_at(row, label, offset))
                self.assertEqual(self.fx.colors_at(row, label, offset),
                                 {'fg': fg, 'bg': DARKER_BACKGROUND})
        self.snapshot('working', 'plan', 'waiting', 'agents3')
        row = self.row(outer, head + '▏4  ³▕' + tail)
        self.assertEqual(self.fx.colors_at(row, '')['fg'], (221, 102, 204))
        self.assertEqual(self.fx.colors_at(row, '³')['fg'], (85, 85, 255))
        self.assertTrue(self.fx.bold_at(row, '³'))
        outer('resize-window', '-t', 'view0', '-x', '40', '-y', '24')
        for index, label, overflow in ((5, '▏config▕▏5▕', '<'), (1, '▏1▕', '>')):
            self.inner('select-window', '-t', f'{session}:{index}')
            self.fx.await_screen(outer, 'view0', lambda rows: len(rows) > 1 and overflow in rows[1]
                and label in rows[1] and len(rows[1]) <= 40)

    def test_linked_window_uses_each_sessions_index_and_active_pane(self):
        first = self.example()
        second = self.create(self.codex)
        self.inner('link-window', '-d', '-s', self.agent, '-t', second + ':4')
        self.inner('rename-window', '-t', self.agent, 'editor')
        self.w.reconcile(session=first)
        self.snapshot('working')
        outer, _ = self.viewers([first, second])
        self.row(outer, '▏ codex-termux▕▏1▕▏2▕▏ dots▕▏3▕▏4 editor \u00a0▕▏config▕▏5▕', 'dots')
        self.row(outer, '▏ codex-termux▕▏1▕▏ dots▕▏4 editor \u00a0▕', 'codex-termux', 'view1')
        previous = self.inner('display-message', '-p', '-t', self.agent, '#{pane_id}')
        other = self.inner('split-window', '-d', '-P', '-F', '#{pane_id}', '-t', self.agent,
                           '-c', str(self.codex), 'sleep 180')
        self.inner('select-pane', '-t', other)
        # The selected pane changed before the event handler could refresh
        # either session. No window may disappear or inherit a stale heading.
        for session in (first, second):
            self.assertEqual(self.display(session, '#{E:@dots-grouped}'), '0')
        self.row(outer, '▏1 codex-termux▕▏2 codex-termux▕▏3 dots▕▏4 editor \u00a0▕▏5 config▕')
        self.w.reconcile(pane=other)
        self.row(outer, '▏ codex-termux▕▏1▕▏2▕▏3 editor \u00a0▕▏ dots▕▏4▕▏config▕▏5▕', 'dots')
        self.row(outer, '▏ codex-termux▕▏1▕▏4 editor \u00a0▕', 'codex-termux', 'view1')
        self.inner('select-pane', '-t', previous)
        self.w.reconcile(pane=previous)
        self.row(outer, '▏ codex-termux▕▏1▕▏ dots▕▏4 editor \u00a0▕', 'codex-termux', 'view1')

    def test_directory_and_project_heading_colors_follow_selection(self):
        project = self.repo('dots')
        subfolder = project / 'config'
        directory = self.fx.home / 'notes'
        subfolder.mkdir()
        directory.mkdir()
        session = self.create(project)
        self.add(session, 2, directory)
        self.add(session, 3, subfolder)
        self.w.reconcile(session=session)
        outer, _ = self.viewers([session], width=40)
        expected = '▏ dots▕▏1▕▏config▕▏2▕▏notes▕▏3▕'

        def check(active_fg, inactive_fg):
            for index, active in (('2', 'dots'), ('3', 'notes')):
                self.inner('select-window', '-t', session + ':' + index)
                row = self.row(outer, expected, active, selected=index)
                self.heading(row, 'dots', active=active == 'dots')
                self.heading(row, 'config', active=index == '2',
                             fg=active_fg if index == '2' else inactive_fg)
                self.heading(row, 'notes', active=index == '3',
                             fg=active_fg if index == '3' else inactive_fg)

        check(BLUE, MUTED)
        self.publish()
        check(BLUE, MUTED)
        with (self.fx.repo / 'profiles/termux/colors.toml').open('a') as profile:
            profile.write('\n[apps.tmux.windows.directory.active]\nfg="#12ab34"\n'
                          '[apps.tmux.windows.directory.inactive]\nfg="#456789"\n')
        self.publish()
        check((18, 171, 52), (69, 103, 137))

    def test_nonproject_directories_use_unique_suffixes_and_literal_labels(self):
        self.publish()
        left = self.fx.home / 'left/app'
        right = self.fx.home / 'right/app'
        alias = self.fx.home / 'alias/app'
        alias.parent.mkdir()
        # The punctuation sorts ahead of "." in a plain lexical comparison.
        hidden = self.fx.home / '.hidden'
        ordinary = self.fx.home / '!first'
        unusual = self.fx.home / 'café #{@literal},}#[bold]'
        for path in (left, right, hidden, ordinary, unusual):
            path.mkdir(parents=True)
        alias.symlink_to(left, target_is_directory=True)
        session = self.create(left)
        self.add(session, 2, right)
        self.add(session, 3, alias)
        self.add(session, 4, unusual)
        self.add(session, 5, ordinary)
        self.add(session, 6, hidden)
        self.inner('rename-window', '-t', session + ':4', 'review')
        self.inner('set-option', '-g', '@literal', 'EXPANDED')
        self.w.reconcile(session=session)
        self.assertEqual(self.w.metadata(session)['projects'], [])
        outer, _ = self.viewers([session], width=120)
        expected = '▏.hidden▕▏1▕▏!first▕▏2▕▏' + unusual.name + '▕▏3 review▕▏left/app▕▏4▕▏5▕▏right/app▕▏6▕'
        row = self.row(outer, expected, 'left/app')
        self.assertNotIn('EXPANDED', row)
        self.heading(row, 'left/app', active=True, fg=BLUE)
        self.heading(row, 'right/app')
        self.heading(row, 'café')

    def test_one_status_job_supplies_all_grouped_windows_and_quota(self):
        session = self.example()
        self.publish(codex='slice')
        # Link these windows into a second session without attaching a second client.
        ids = self.inner('list-windows', '-t', session, '-F', '#{window_id}').splitlines()
        for index in range(1, len(ids) + 1):
            self.inner('link-window', '-d', '-s', f'{session}:{index}', '-t', f'fixture:{index}')
        snapshot = '|' + ''.join(window + ':working|' for window in ids) + 'codex-client|'
        calls = self.fx.home / 'status-calls'
        self.inner('set-option', '-g', 'status-interval', '60')
        self.inner('set-option', '-g', '@dots-codex-job',
                   '#(echo $$ >> "$HOME/status-calls" && echo "' + snapshot + '")')
        self.inner('set-option', '-g', '@dots-codex-usage-job', ' QUOTA ')
        self.inner('set-option', '-g', '@dots-slice-codex-job',
                   '#(echo $$ >> "$HOME/slice-calls" && echo 󰪡)')
        self.inner('set-option', '-g', '@dots-codex-snapshot', self.provider_formats['@dots-codex-snapshot'])
        outer, _ = self.viewers([session], width=120)
        self.fx.await_screen(outer, 'view0', lambda rows: len(rows) > 1
                             and rows[1].count('󰪡') == len(ids) and 'QUOTA' in rows[1])
        self.assertEqual(len(calls.read_text().splitlines()), 1)
        self.assertEqual(len((self.fx.home / 'slice-calls').read_text().splitlines()), 1)

    def test_lower_row_stays_complete_during_slow_provider_updates(self):
        from test_codex_alerts import alerts
        session = self.example()
        # Use the real commands and controls with delayed, deterministic helpers.
        # Hold all three jobs after the first result until a redraw is observed.
        self.publish(providers=True)
        self.inner('set-option', '-g', '@dots-git-provider', 'gitmux')
        self.inner('set-option', '-g', 'status-interval', '1')
        def snapshot(n):
            return f'|{self.agent}:working|{self.agent}:agents{n}|codex-client|'
        providers = {'codex-status': (snapshot(2), snapshot(3)),
                     'codex-usage': ('Q 72%', 'Q 68%'),
                     'gitmux-status': ('HOST|BRANCH', 'NEXT|OTHER')}
        for helper, (first, second) in providers.items():
            (self.fx.tmux_config / (helper + '.py')).write_text(
                'from pathlib import Path\nimport os, time\n'
                'home = Path.home()\n'
                'if (home / "hold").exists():\n'
                f'    with (home / "{helper}.waiting").open("a") as log:\n'
                '        print(os.environ.get("DOTS_STATUS_REVISION", "-"), file=log)\n'
                '    limit = time.monotonic() + 12\n'
                '    while not (home / "release").exists() and time.monotonic() < limit:\n'
                '        time.sleep(.05)\n'
                f'    print({second!r})\n'
                f'else: print({first!r})\n')
        outer, _ = self.viewers([session], width=120)
        def visible(*pieces):
            return self.fx.await_screen(outer, 'view0', lambda rows: len(rows) > 1
                and all(piece in rows[1] for piece in pieces))[1]
        initial = visible('dots', 'codex-termux', '', '²', 'Q 72%', 'BRANCH')
        self.assertNotIn('HOST', initial)
        (self.fx.home / 'hold').touch()
        try:
            self.wait(lambda: all((self.fx.home / (name + '.waiting')).exists() for name in providers))
            for _ in range(8):
                alerts.refresh([self.base[-1]])
                time.sleep(.05)
                self.assertEqual(outer('capture-pane', '-p', '-e', '-t', 'view0').splitlines()[1], initial)
            revision = self.inner('show-options', '-gqv', '@dots-status-revision')
            self.assertTrue(revision.isdecimal())
            self.wait(lambda: revision in (self.fx.home / 'codex-status.waiting').read_text().splitlines())
            for helper in ('codex-usage', 'gitmux-status'):
                self.assertEqual((self.fx.home / (helper + '.waiting')).read_text().splitlines(), ['-'])
        finally:
            (self.fx.home / 'release').touch()
        visible('dots', 'codex-termux', '', '³', 'Q 68%', 'OTHER')

    def test_grouped_and_flat_render_costs(self):
        # Fixed provider outputs isolate tmux format work. Report timing as
        # evidence rather than relying on a machine-specific deadline.
        self.publish()
        session = self.example()
        self.snapshot('working', 'agents2')
        # Both a plain number and a named inactive window must keep the exact
        # styles of the full label, including the surrounding edges.
        for grouped in (False, True):
            if grouped:
                self.inner('set-option', '-u', '-t', session + ':', '@dots-grouped')
            else:
                self.inner('set-option', '-t', session + ':', '@dots-grouped', '0')
            for index in (1, 2, 5):
                def expand(fmt):
                    return self.inner('display-message', '-p', '-t', f'{session}:{index}', fmt)
                self.assertEqual(expand('#{E:@dots-window-format}'),
                                 expand('#{E:@dots-window-normal-format}'))
        for size in (5, 20):
            if size == 20:
                for index in range(6, 21):
                    self.add(session, index, self.dots if index % 2 else self.codex)
                self.w.backfill_groups(session=session)
            samples = {'flat': [], 'grouped': []}
            # Batch expansions so each timing amortizes the cost of launching
            # a tmux client, particularly on loaded Android hosts.
            query = ['display-message', '-p', '-t', session + ':', '#{E:status-format[1]}']
            batch = (query + [';']) * 4 + query
            for iteration in range(4):
                for mode, timings in samples.items():
                    if mode == 'flat':
                        self.inner('set-option', '-t', session + ':', '@dots-grouped', '0')
                    else:
                        self.inner('set-option', '-u', '-t', session + ':', '@dots-grouped')
                    start = time.perf_counter()
                    output = self.inner(*batch)
                    elapsed = (time.perf_counter() - start) * 1000 / 5
                    if iteration:
                        timings.append(elapsed)
                    rows = output.splitlines()
                    self.assertEqual(len(rows), 5)
                    self.assertEqual(len(set(rows)), 1, (mode, iteration, list(map(len, rows))))
                    row = rows[0]
                    targets = re.findall(r'range=window\|([0-9]+)', row)
                    self.assertEqual(len(targets), size + (3 if mode == 'grouped' else 0),
                                     (mode, iteration, targets, len(row), row[-120:]))
                    self.assertEqual(set(targets), {str(i) for i in range(1, size + 1)})
                    self.assertEqual(row.count(''), 1)
            print(f'{size} windows, median tmux display time (ms)',
                  {name: round(statistics.median(values), 2) for name, values in samples.items()})


if __name__ == '__main__':
    unittest.main()
