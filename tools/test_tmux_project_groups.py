#!/usr/bin/env python3
"""Grouped project status rows with real workspace reconciliation and private clients."""
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import time
import unittest
from unittest.mock import patch

import test_config_layout as layout
import test_tmux_workspaces as workspaces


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
        self.inner('source-file', str(self.fx.write_config(workspace_hooks=False)))
        self.inner('set-option', '-gw', 'automatic-rename', 'off')
        self.inner('set-option', '-g', 'renumber-windows', 'off')
        self.provider_formats = {key: self.inner('show-options', '-gqv', key)
                                 for key in ('@dots-codex-snapshot', '@dots-git-snapshot')}
        for name, value in (('codex-snapshot',''), ('git-snapshot',''), ('remote-icon',''),
                            ('termux-daylight','day'), ('termux-battery','80%'), ('termux-numbers','')):
            self.inner('set-option', '-g', '@dots-' + name, value)

    def publish(self, custom=False, providers=False):
        path = self.fx.repo / 'default/config.json'
        data = json.loads(path.read_text())
        data['tmux']['icons']['harness']['codex'] = ''
        data['tmux']['settings']['indicators']['subagents']['digits'] = 'superscript'
        if custom:
            data['tmux']['formatting']['main_left'] = ['windows', 'session']
            data['tmux']['settings']['windows']['digits'] = 'subscript'
        path.write_text(json.dumps(data))
        theme = self.fx.write_theme()
        self.inner('source-file', str(theme))
        controls = Path(self.fx.env['XDG_STATE_HOME']) / 'dots/current/theme/tmux-controls.conf'
        self.inner('source-file', str(controls))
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
        self.w.reconcile(session=session)
        self.assertEqual(self.inventory(session), before)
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
                    and (not selected or self.fx.colors_at(rows[1], selected)['fg'] == (85, 255, 85)))
        return self.fx.await_screen(outer, viewer, settled, styled=True)[1]

    def headers(self, row, active):
        for name in ('dots', 'codex-termux'):
            self.assertEqual(self.fx.bold_at(row, name), active == name)
            self.assertFalse(self.fx.dim_at(row, name))
            self.assertEqual(self.fx.colors_at(row, name), {
                'fg': (170, 187, 204), 'bg': (101, 67, 33) if active == name else (68, 85, 102)})

    def test_native_generated_and_custom_rows_select_real_windows(self):
        session = self.example()
        before = self.inventory(session)
        self.snapshot('idle')
        outer, clients = self.viewers([session], width=120)
        for variant in ('native', 'generated', 'custom'):
            with self.subTest(variant=variant):
                if variant != 'native':
                    self.publish(custom=variant == 'custom')
                glyph = '' if variant == 'native' else '\u00a0'
                digits = '₁₂₃₄₅' if variant == 'custom' else '12345'
                expected = (' dots │ 1 │ 2 ' + glyph + ' │ 5 config │ codex-termux │ 3 │ 4'
                            ).translate(str.maketrans('12345', digits))
                for width in (56, 66, 80, 120):
                    outer('resize-window', '-t', 'view0', '-x', str(width), '-y', '24')
                    self.wait(lambda: self.inner('display-message', '-p', '-c', clients[0],
                                                 '#{client_width}') == str(width))
                    row = self.row(outer, expected, 'dots')
                    self.headers(row, 'dots')
                    self.assertEqual(self.fx.colors_at(row, glyph)['fg'], (119, 136, 153))
                    self.assertIn(glyph, row)
                for needle, target, active in (('codex-termux', 3, 'codex-termux'),
                                               ('config', 5, 'dots'), (digits[1], 2, 'dots'),
                                               ('dots', 1, 'dots')):
                    # Feed real SGR clicks to the nested tmux client, far enough
                    # apart to avoid double-click actions on adjacent targets.
                    time.sleep(.4)
                    x = expected.index(needle) + 1
                    outer('send-keys', '-t', 'view0', '-l', f'\x1b[<0;{x};2M\x1b[<0;{x};2m')
                    self.wait(lambda: self.display(session, '#{window_index}') == str(target))
                    row = self.row(outer, expected, active, selected=digits[target-1])
                    self.headers(row, active)
                    if target == 2:
                        self.assertEqual(self.fx.colors_at(row, glyph)['fg'], (204, 221, 238))
                self.assertEqual(self.inventory(session), before)

    def test_alerts_and_scrolling_follow_grouped_index(self):
        session = self.example()
        self.publish()
        outer, _ = self.viewers([session], width=56)
        tail = '│ 5 config │ codex-termux │ 3 │ 4'
        for states, label, color in (
                (('idle','attention','finished'), '[2 \u00a0]', (85,255,85)),
                (('idle','attention','finished','plan_ready'), '[2 \u00a0]', (255,255,0)),
                (('question','attention'), '[2  ]', (255,85,85))):
            self.snapshot(*states)
            expected = ' dots │ 1 │' + label + tail
            row = self.fx.await_screen(outer, 'view0', lambda rows: len(rows) > 1
                and self.fx.plain(rows[1]).rstrip() == expected
                and self.fx.colors_at(rows[1], '[')['fg'] == color, styled=True)[1]
            self.headers(row, 'dots')
            for cell in ('[', '2', '', ']'):
                self.assertEqual(self.fx.colors_at(row, cell)['fg'], color)
        self.snapshot('working', 'plan', 'waiting', 'agents3')
        row = self.row(outer, ' dots │ 1 │ 2   ³ ' + tail)
        for cell in ('', '', '³'):
            self.assertEqual(self.fx.colors_at(row, cell)['fg'], (221, 102, 204))
        outer('resize-window', '-t', 'view0', '-x', '40', '-y', '24')
        for index, label, overflow in ((4, ' 4', '<'), (2, ' 2   ³', '>')):
            self.inner('select-window', '-t', f'{session}:{index}')
            self.fx.await_screen(outer, 'view0', lambda rows: len(rows) > 1 and overflow in rows[1]
                and label in rows[1] and len(rows[1]) <= 40)

    def test_linked_window_uses_each_sessions_index_and_active_pane(self):
        first = self.example()
        second = self.create(self.codex)
        self.inner('link-window', '-d', '-s', first + ':2', '-t', second + ':4')
        self.inner('rename-window', '-t', first + ':2', 'editor')
        self.w.reconcile(session=first)
        self.snapshot('working')
        outer, _ = self.viewers([first, second])
        self.row(outer, ' dots │ 1 │ 2 editor  │ 5 config │ codex-termux │ 3 │ 4', 'dots')
        self.row(outer, ' codex-termux │ 1 │ dots │ 4 editor ', 'codex-termux', 'view1')
        previous = self.inner('display-message', '-p', '-t', first + ':2', '#{pane_id}')
        other = self.inner('split-window', '-d', '-P', '-F', '#{pane_id}', '-t', first + ':2',
                           '-c', str(self.codex), 'sleep 180')
        self.inner('select-pane', '-t', other)
        # The selected pane changed before the event handler could refresh
        # either session. No window may disappear or inherit a stale heading.
        for session in (first, second):
            self.assertEqual(self.display(session, '#{E:@dots-grouped}'), '0')
        self.row(outer, ' 1 dots │ 2 editor  │ 3 codex-termux │ 4 codex-termux │ 5 config')
        self.w.reconcile(pane=other)
        self.row(outer, ' dots │ 1 │ 5 config │ codex-termux │ 2 editor  │ 3 │ 4', 'dots')
        self.assertEqual(self.display(second, '#{E:@dots-grouped}'), '0')
        self.inner('select-pane', '-t', previous)
        self.w.reconcile(pane=previous)
        self.row(outer, ' codex-termux │ 1 │ dots │ 4 editor ', 'codex-termux', 'view1')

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
        expected = ' dots │ 1 │ 3 config │ notes │ 2'

        def check(active_fg, inactive_fg):
            for index, active in (('3', 'dots'), ('2', 'notes')):
                self.inner('select-window', '-t', session + ':' + index)
                row = self.row(outer, expected, active, selected=index)
                for name, fg in (('dots', (170, 187, 204)),
                                 ('notes', active_fg if active == 'notes' else inactive_fg)):
                    self.assertEqual(self.fx.bold_at(row, name), active == name)
                    self.assertFalse(self.fx.dim_at(row, name))
                    self.assertEqual(self.fx.colors_at(row, name), {
                        'fg': fg, 'bg': (101, 67, 33) if active == name else (68, 85, 102)})

        blue = (0, 0, 255)
        check(blue, blue)
        self.publish()
        check(blue, blue)
        with (self.fx.repo / 'profiles/termux/colors.toml').open('a') as profile:
            profile.write('\n[apps.tmux.windows.directory.active]\nfg="#12ab34"\n'
                          '[apps.tmux.windows.directory.inactive]\nfg="#456789"\n')
        self.publish()
        check((18, 171, 52), (69, 103, 137))

    def test_nonproject_directories_use_unique_suffixes_and_literal_labels(self):
        self.publish()
        left = self.fx.home / 'left/app'
        right = self.fx.home / 'right/app'
        unusual = self.fx.home / 'café #{@literal},}#[bold]'
        for path in (left, right, unusual):
            path.mkdir(parents=True)
        session = self.create(left)
        self.add(session, 2, right)
        self.add(session, 3, left)
        self.add(session, 4, unusual)
        self.inner('rename-window', '-t', session + ':4', 'review')
        self.inner('set-option', '-g', '@literal', 'EXPANDED')
        self.w.reconcile(session=session)
        self.assertEqual(self.w.metadata(session)['projects'], [])
        outer, _ = self.viewers([session], width=120)
        expected = ' left/app │ 1 │ 3 │ right/app │ 2 │ ' + unusual.name + ' │ 4 review'
        row = self.row(outer, expected, 'left/app')
        self.assertNotIn('EXPANDED', row)
        self.assertFalse(self.fx.bold_at(row, 'café'))
        for name in ('left/app', 'right/app', 'café'):
            self.assertEqual(self.fx.colors_at(row, name)['fg'], (0, 0, 255))

    def test_one_status_job_supplies_all_grouped_windows_and_quota(self):
        session = self.example()
        self.publish()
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
        self.inner('set-option', '-g', '@dots-codex-snapshot', self.provider_formats['@dots-codex-snapshot'])
        outer, _ = self.viewers([session], width=120)
        self.fx.await_screen(outer, 'view0', lambda rows: len(rows) > 1
                             and rows[1].count('') == len(ids) and 'QUOTA' in rows[1])
        self.assertEqual(len(calls.read_text().splitlines()), 1)

    def test_lower_row_stays_complete_during_slow_provider_updates(self):
        from test_codex_alerts import alerts
        session = self.example()
        # Use the real commands and controls with delayed, deterministic helpers.
        # Hold all three jobs after the first result until a redraw is observed.
        self.publish(providers=True)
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
        initial = visible('dots', 'codex-termux', '', '²', 'Q 72%', 'HOST BRANCH')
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
        visible('dots', 'codex-termux', '', '³', 'Q 68%', 'NEXT OTHER')

    def test_grouped_and_flat_render_costs(self):
        # Fixed provider outputs isolate tmux format work. Report timing as
        # evidence rather than relying on a machine-specific deadline.
        self.publish()
        session = self.example()
        self.snapshot('working', 'agents2')
        # A plain number has the same exact styles, including the surrounding
        # spaces, as the full window label. Compare both before measuring.
        for index in (3, 4):
            def expand(fmt):
                return self.inner('display-message', '-p', '-t', f'{session}:{index}', fmt)
            self.assertEqual(expand('#{E:@dots-window-format}'),
                             expand('#{E:@dots-window-style} #{E:@dots-window-styled-label} #[default]'))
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
                    self.assertEqual(len(targets), size + (2 if mode == 'grouped' else 0),
                                     (mode, iteration, targets, len(row), row[-120:]))
                    self.assertEqual(set(targets), {str(i) for i in range(1, size + 1)})
                    self.assertEqual(row.count(''), 1)
            print(f'{size} windows, median tmux display time (ms)',
                  {name: round(statistics.median(values), 2) for name, values in samples.items()})


if __name__ == '__main__':
    unittest.main()
