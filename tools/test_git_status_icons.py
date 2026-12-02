#!/usr/bin/env python3
"""Status-heading icons, Config and both renderers in exclusively owned roots."""
import io
import itertools
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_style_config as fixtures
from files.catalog import Presentation
from git_output import GitView, STATUS_ICONS
from style_config import Styles, current

ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')


class StatusIcons(unittest.TestCase):
    setUp = fixtures.StyleConfig.setUp
    run_config = fixtures.StyleConfig.run_config

    def test_config_roundtrip_reset_and_only_consumed_browser_completion_keys(self):
        from config_menu import Inventory
        from config_icon_samples import PublishedSamples
        from config_view import icon_sample
        from style_catalog import consumers, fields
        for role, glyph in STATUS_ICONS.items():
            key = 'git.status.' + role
            self.assertEqual(self.run_config('get', 'icons.' + key).stdout, glyph + '\n')
            self.assertEqual(consumers('icons', key), ['cli'])
            self.assertEqual(fields('icons.' + key, 'cli'), ())
        result = json.loads(self.run_config('set', 'icons.git.status.modified', 'EDIT', '--json').stdout)
        self.assertEqual(result['refresh']['consumers'], [dict(app='cli', status='next invocation')])
        self.assertEqual(self.run_config('get', 'icons.git.status.modified', native=True).stdout, 'EDIT\n')
        self.assertEqual(self.run_config('get', 'icons.git.modified').stdout, '!\n')
        self.run_config('set', 'icons.git.status.ignored', '')
        self.assertEqual(self.run_config('get', 'icons.git.status.ignored').stdout, '\n')
        for value in ('bad\ntext', '\x1b[31m', 'x' * 65):
            self.run_config('set', 'icons.git.status.modified', value, code=1)
        self.run_config('unset', 'icons.git.status.modified')
        self.assertEqual(self.run_config('get', 'icons.git.status.modified').stdout, '\n')
        explained = json.loads(self.run_config('explain', 'icons.git.status.modified', '--json').stdout)
        self.assertEqual([c['app'] for c in explained['consumers']], ['cli'])
        self.assertEqual(explained['consumers'][0]['refresh'], 'next invocation')
        with patch.dict(os.environ, self.env, clear=True):
            inventory = Inventory(self.root, self.platform)
            self.assertTrue(any(row.key == 'icons.git.status.modified' for row in inventory.rows))
            styles = Styles(self.root)
            sample = icon_sample(styles, 'git.status.modified', '', published=PublishedSamples(styles))
            self.assertIn('Git modified fallback', sample.annotation)
            self.assertEqual(sample.code, '0;' + Presentation().resources.git_style('modified'))
        keys = subprocess.check_output([sys.executable, '-B', str(self.root/'lib/dots/profile_config.py'), '__keys'], env=self.env, text=True)
        self.assertIn('icons.git.status.modified\n', keys)
        self.assertIn('icons.apps.cli.git.status.modified\n', keys)
        for app in ('tmux', 'gitmux', 'starship', 'yazi'):
            self.assertNotIn('icons.apps.' + app + '.git.status.modified\n', keys)
        self.assertNotIn('colors.apps.cli.icons.git.status.modified.fg\n', keys)
        self.assertFalse((Path(self.env['XDG_STATE_HOME'])/'dots/current/theme').exists())

    def test_inherited_custom_empty_icons_and_all_statuses_through_both_renderers(self):
        from profile_config import context
        parent = self.root/'profiles/linux'
        child = parent/'distros/icons'
        child.mkdir(parents=True)
        (child/'profile.json').write_text(json.dumps(dict(schema=1, id='linux/icons', extends=['linux'])))
        (parent/'icons.toml').write_text('[git.status]\nmodified="parent"\ncopied="COPY"\n')
        (child/'icons.toml').write_text('[git.status]\nignored=""\n[apps.cli.git.status]\nmodified="EDIT"\n[navigation]\nedit="EDIT"\n')
        (child/'colors.toml').write_text('[icons.navigation.edit]\nfg="#123456"\n')
        # Mixed states must retain their complete label, with one dominant icon.
        cases = [(' M', 'EDIT', 'unstaged modified'), ('M ', 'EDIT', 'staged modified'),
                 ('MM', 'EDIT', 'staged modified + unstaged modified'),
                 ('A ', '', 'staged added'), (' D', '', 'unstaged deleted'),
                 ('RM', '', 'staged renamed + unstaged modified'), ('C ', 'COPY', 'staged copied'),
                 (' T', '󰑓', 'unstaged type changed'), ('??', '', 'untracked'),
                 ('!!', '', 'ignored'), ('  ', '', 'selected'),
                 ('AM', '', 'staged added + unstaged modified'),
                 ('RD', '', 'staged renamed + unstaged deleted'),
                 ('TM', '󰑓', 'staged type changed + unstaged modified')]
        conflicts = {'DD':'both deleted', 'AU':'added by us', 'UD':'deleted by them',
                     'UA':'added by them', 'DU':'deleted by us', 'AA':'both added', 'UU':'both modified'}
        cases += [(xy, '', 'conflict: ' + label) for xy, label in conflicts.items()]
        files = [dict(xy=xy, path=f'file{index}.txt') for index, (xy, _, _) in enumerate(cases)]
        for file in files: (self.home/file['path']).write_text('fixture')
        shell = '\n'.join(['DOTS_LIB_DIR="$DOTS/lib/dots"', 'source "$DOTS_LIB_DIR/git/ui.bash"',
                          'source "$DOTS_LIB_DIR/git/views.bash"', 'GIT_VIEW=default FULL_PATHS=0',
                          'codes=(' + ' '.join(shlex.quote(f['xy']) for f in files) + ')',
                          'paths=(' + ' '.join(shlex.quote(f['path']) for f in files) + ')',
                          'oldpaths=(' + ' '.join("''" for _ in files) + ')', 'view_status_files "$HOME"'])
        for icons, color, mode in itertools.product(('always', 'never'), ('always', 'never'), ('default', 'verbose')):
            env = dict(self.env, DOTS_PROFILE='linux/icons', DOTS_ICONS=icons, DOTS_COLOR=color,
                       DOTS_MENU_CAPTURE='1', TERM='xterm-256color', COLUMNS='120')
            current.cache_clear()
            with patch.dict(os.environ, env, clear=True):
                # Project the explicitly inspected child into the same
                # literal rows used by compiled startup, without pretending
                # that this host runs that Linux distro profile.
                styles = Styles(self.root, context(self.root, 'linux/icons'))
                rows = ['\t'.join(row) for row in styles.rows()]
                projected = '_DOTS_PROFILE_SETTINGS_CHECKOUT="$DOTS"\n_DOTS_PROFILE_SETTING_ROWS=(' + ' '.join(map(shlex.quote, rows)) + ')\n'
                output = io.StringIO()
                view = GitView(Presentation(output, terminal=True), mode)
                view.file_list(str(self.home), files)
                python_output = output.getvalue()
            result = subprocess.run([shutil.which('bash'), '--noprofile', '--norc', '-c', projected + shell.replace('GIT_VIEW=default', 'GIT_VIEW=' + mode)], env=env,
                                    text=True, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            expected = ['  ' + (glyph + ' ' if glyph and icons == 'always' else '') + ('[' + xy + '] ' if mode == 'verbose' else '') + label + ' (1)'
                        for xy, glyph, label in cases]
            for frontend, text in (('Python', python_output), ('Bash', result.stdout)):
                lines = text.splitlines()
                headings = [ANSI.sub('', line) for line in lines if ANSI.sub('', line).startswith('  ')
                            and ANSI.sub('', line).endswith(' (1)')]
                self.assertEqual(headings, expected, frontend)
                self.assertEqual('\x1b[' in text, color == 'always')
                for file in files:
                    line = next(line for line in ANSI.sub('', text).splitlines() if line.endswith(file['path']))
                    self.assertTrue(line.startswith('  └ '), line)
                if color == 'always':
                    label = ('EDIT ' if icons == 'always' else '') + ('[ M] ' if mode == 'verbose' else '') + 'unstaged modified (1)'
                    self.assertRegex(text, r'\x1b\[[0-9;]+m' + re.escape(label) + r'\x1b\[0m')

    def test_tree_guides_and_wrapped_operation_rows_use_foregrounds_only(self):
        theme = Path(self.env['XDG_STATE_HOME']) / 'dots/current/theme'
        theme.mkdir(parents=True, exist_ok=True)
        theme.joinpath('palette.json').write_text(json.dumps({'colors': {
            'lighter_background': '#123456', 'dark_foreground': '#345678'}}))
        guide = '\x1b[38;2;18;52;86m'
        staged = '1;38;5;173;48;2;31;32;33'
        modified = '4;38;2;10;20;30;48;5;94'
        untracked = '3;38;5;214;48;5;27'
        deleted = '3;91;48;5;90'
        theme.joinpath('git-styles.tsv').write_text(
            f'dots-git-styles\t1\nstaged\t{staged}\nmodified\t{modified}\nuntracked\t{untracked}\ndeleted\t{deleted}\n')
        theme.joinpath('file-styles.tsv').write_text('dots-file-styles\t1\nsuffix\t.py\t38;5;121\tfold\n')
        env = dict(self.env, DOTS_ICONS='never', DOTS_COLOR='always', TERM='xterm-256color', COLUMNS='40')
        names = ['a' * 68 + '.py', 'b.py', 'new.py', 'gone.py']
        for name in names[:-1]: (self.home / name).touch()
        codes = ['M ', 'M ', '??', 'D ']
        box = None
        for mode, changed, expected in [('default', False, '38;5;173'), ('short', True, '38;2;10;20;30')]:
            rows = [dict(path=name, xy=xy, changed=changed) for name, xy in zip(names, codes)]
            with patch.dict(os.environ, env, clear=True):
                current.cache_clear()
                output = io.StringIO()
                view = GitView(Presentation(output, terminal=True), mode, root=self.home)
                view.forest({str(self.home): None, str(self.home / 'child'): str(self.home)})
                view.status(dict(path=str(self.home), branch='main', status='modified', files=rows))
                python = output.getvalue()
            if mode == 'default': box = python
            shell = '\n'.join(['DOTS_LIB_DIR="$DOTS/lib/dots"', 'source "$DOTS_LIB_DIR/git/ui.bash"',
                               'source "$DOTS_LIB_DIR/git/views.bash"', 'FULL_PATHS=0 GIT_VIEW=' + mode,
                               'codes=(' + shlex.join(codes) + ')', 'paths=(' + shlex.join(names) + ')',
                               "oldpaths=('' '' '' '')", 'view_fields_box Plan Preview',
                               'view_status_files "$HOME" ' + str(int(changed))])
            bash = subprocess.run([shutil.which('bash'), '--noprofile', '--norc', '-c', shell],
                                  env=env, text=True, capture_output=True, timeout=20)
            self.assertEqual(bash.returncode, 0, bash.stderr)
            for edge in ('┌', '│', '└'):
                self.assertIn(guide + edge, bash.stdout)
            for output in (python, bash.stdout):
                self.assertIn('\x1b[' + expected + 'm├ ', output)
                self.assertIn('\x1b[' + expected + 'm│', output)
                self.assertIn('\x1b[38;5;214m' + ('├ ' if mode == 'short' else '└ '), output)
                self.assertIn('\x1b[91m└ ', output)
                self.assertIn('\x1b[38;5;121m', output)
                self.assertTrue(all(len(line) <= 40 for line in ANSI.sub('', output).splitlines()))
        self.assertIn(guide + '│┌', box)
        self.assertIn(guide + '│└', box)
        self.assertIn(guide + '││ ', box)
        self.assertIn(guide + '│\x1b[0m', box)
        self.assertIn(guide + '│ \x1b[0m' + '\x1b[38;5;173m├ ', box)
        self.assertNotIn(guide + 'Status', box)

    def test_batch_preview_and_save_apply_without_publishing(self):
        import config_refresh
        from config_cli import StylePlan
        from profile_config import context
        with patch.dict(os.environ, self.env, clear=True):
            before = config_refresh.effective(self.root)
            (self.path.parent/'icons.toml').write_text('[git.status]\nmodified="EDIT"\n[progress.bar]\nfilled="="\n')
            with patch.object(config_refresh, 'refresh', side_effect=AssertionError('theme publication')):
                self.assertEqual(config_refresh.after_save(self.root, before)['consumers'],
                                 [dict(app='cli', status='next invocation')])
            plan = StylePlan(self.root, context(self.root), 'icons', False)
            plan.edit('git.status.copied', 'COPY')
            self.assertIn('no theme publication', config_refresh.preview_save(self.root, plan)['reason'])

    def test_compiled_shell_icons_invalidate_and_warm_without_python(self):
        import test_profiles
        fixture = test_profiles.Profiles()
        fixture.setUp(); self.addCleanup(fixture.doCleanups); fixture.public()
        shutil.copytree(fixtures.ROOT/'default', fixture.root/'default')
        icons = fixture.root/'default/config.json'
        original = icons.read_text()
        for shell in ('bash', 'zsh'):
            if not shutil.which(shell): continue
            code = 'source "$DOTS/lib/dots/shell/init.' + shell + '"; printf "%s" "${_DOTS_STYLE_ICONS[git.status.modified]}"'
            cold = fixture.run_shell(shell, code)
            self.assertEqual(cold.returncode, 0, cold.stderr)
            self.assertEqual(cold.stdout, '')
            doc = json.loads(original);doc['icons']['git']['status']['modified']='EDIT'
            icons.write_text(json.dumps(doc))
            changed = fixture.run_shell(shell, code)
            self.assertEqual(changed.returncode, 0, changed.stderr)
            self.assertEqual(changed.stdout, 'EDIT')
            shims = fixture.home/('status-shims-' + shell)
            shims.mkdir()
            shim = shims/'python3'
            shim.write_text('#!' + shutil.which('sh') + '\nprintf UNEXPECTED_PYTHON >&2\nexit 99\n')
            shim.chmod(0o700)
            warm = fixture.run_shell(shell, code, PATH=str(shims) + os.pathsep + fixture.env['PATH'])
            self.assertEqual(warm.returncode, 0, warm.stderr)
            self.assertEqual(warm.stdout, 'EDIT')
            self.assertNotIn('UNEXPECTED_PYTHON', warm.stderr)
            icons.write_text(original)


if __name__ == '__main__': unittest.main()
