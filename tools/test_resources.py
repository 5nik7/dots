#!/usr/bin/env python3
"""Resource styling and Bash/Python parity in disposable roots; no live themes."""
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
LIB = REPO / 'lib/dots'
sys.path.insert(0, str(LIB))
from resources import Resources, suffix_rows, wrap, cells
sys.path.insert(0, str(LIB / 'files'))
from catalog import Presentation
spec = importlib.util.spec_from_file_location('filecolors', LIB / 'themes/file-colors.py')
fc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fc)
BASH = shutil.which('bash')
if os.name != 'nt':
    import fcntl
    import pty
    import termios


@unittest.skipUnless(BASH and os.name != 'nt', 'POSIX Bash resource acceptance')
class ResourcesTests(unittest.TestCase):
    def setUp(self):
        from style_config import current
        current.cache_clear()
        self.addCleanup(current.cache_clear)
        self.tmp = tempfile.TemporaryDirectory(prefix='dots-resources-')
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / 'home space ü'
        self.home.mkdir()
        self.root = Path(self.tmp.name) / 'checkout'
        (self.root / 'default').mkdir(parents=True)
        (self.root / 'lib').symlink_to(REPO / 'lib', target_is_directory=True)
        (self.root / 'bin').mkdir()
        for command in ('dots', 'dots-git', 'dots-git-status'):
            shutil.copy2(REPO / 'bin' / command, self.root / 'bin' / command)
        # The exact-span assertions use a fixed terminal palette and column layout.
        preferences = {
            'schema': 2, 'colors': {'ui': {'label': {'fg': 'blue'}, 'accent': {'fg': 'magenta'}}},
            'apps': {'cli': {'formatting': {'indent': 4, 'label_width': 10, 'label_gap': 1, 'alignment': 'left'}}},
        }
        (self.root / 'default/config.json').write_text(json.dumps(preferences))
        self.theme = self.home / 'state/dots/current/theme'
        self.theme.mkdir(parents=True)
        self.env = dict(PATH=os.environ['PATH'], HOME=str(self.home), TERM='xterm-256color',
                        DOTS_COLOR='always', DOTS_ICONS='always', DOTS=str(self.root),
                        XDG_STATE_HOME=str(self.home / 'state'), XDG_CONFIG_HOME=str(self.home / 'config'),
                        XDG_DATA_HOME=str(self.home / 'data'), XDG_CACHE_HOME=str(self.home / 'cache'))
        if os.environ.get('LD_PRELOAD'):
            self.env['LD_PRELOAD'] = os.environ['LD_PRELOAD']
        environment = patch.dict(os.environ, self.env, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        self.doc = dict(schema=1, colors={}, styles=dict(
            type=dict(file={'fg':'#123456'}, dir={'fg':'#654321'}, symlink={'fg':'#112233'},
                      broken_symlink={'fg':'#ff0000'}, executable={'fg':'#00ff00'}),
            extension={'.special': {'fg':'#aabbcc'}},
            mime={'image/*': {'fg':'#998877'}, 'text/*': {'fg':'#123123'}}),
            provenance={'mime': {'image/*': {'fg':'custom'}, 'text/*': {'fg':str(self.root/'default/file-colors.toml')}}},
            ls_colors='di=34:*.txt=33:*.png=32:',
            ls_rules=fc.parse_ls('di=34:*.txt=33:*.png=32:'))
        with patch.object(fc, 'ROOT', self.root), patch.object(sys, 'path', sys.path.copy()):
            fc.write_snapshot(self.doc, self.theme)

    def bash(self, path, kind='', mime='', **settings):
        env = dict(self.env, **settings)
        p = subprocess.run([BASH, '--noprofile', '--norc', '-c',
            'source "$DOTS/lib/dots/ui.bash"; dots::resource "$1" "$1" "$2" "$3"; printf "%s\\0%s" "$DOTS_RESOURCE_STYLE" "$DOTS_RESOURCE_TEXT"',
            'test', str(path), kind, mime], env=env, text=True, capture_output=True, timeout=10)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout.split('\0')

    def test_sparse_cli_glyph_styles_preserve_file_attributes_and_filename(self):
        from style_config import current
        base = '1;2;4;38;5;33;48;5;18'
        (self.theme/'file-styles.tsv').write_text(f'dots-file-styles\t1\ntype\tfile\t{base}\t-\n')
        preferences = self.root/'default/config.json'
        doc = json.loads(preferences.read_text())
        doc['icons'] = {'files': {'file': 'F', 'python': 'F'}}
        for extra, expected_fg in (({}, 33), ({'fg': '#abcdef'}, '#abcdef')):
            with self.subTest(extra=extra):
                doc['apps']['cli']['colors'] = {'icons': {'files': {
                    'file': {'bold': False, **extra}, 'python': {'fg': '#ff00ff'}}}}
                preferences.write_text(json.dumps(doc))
                current.cache_clear()
                ui = Presentation(terminal=True)
                for path, fields in (
                        ('F', {'bold': False, 'dim': True, 'underline': True, 'fg': expected_fg, 'bg': 18}),
                        ('F test.py', {'bold': True, 'dim': True, 'underline': True, 'fg': '#ff00ff', 'bg': 18})):
                    painted = ui.resource(path, kind='file')
                    segments = re.fullmatch(
                        r'\x1b\[([0-9;]+)mF\x1b\[0m\x1b\[([0-9;]+)m ' + re.escape(path) + r'\x1b\[0m', painted)
                    self.assertIsNotNone(segments, repr(painted))
                    glyph, filename = segments.groups()
                    self.assertEqual(fc.parse_sgr(glyph), fields)
                    self.assertEqual(filename, base)
                ui.stream = io.StringIO()
                ui.resource_detail('File', 'F test.py', display='scripts/F test.py', kind='file', path_components=True)
                self.assertIn(f'\x1b[{base}mF test.py\x1b[0m', ui.stream.getvalue())
                self.assertEqual(ui.resources.describe('example.zzz', 'file'), ('file', 'F', base))

    def test_path_spans_keep_windows_separators_and_posix_backslash_names(self):
        with patch.dict(os.environ, self.env, clear=True):
            ui = Presentation(io.StringIO(), terminal=True)
            directory, _ = ui.resources.match_style('', kind='dir')
            with patch.object(ui.resources, 'describe_with_role', return_value=('file', 'icon', '32', None)):
                with patch('catalog.os.name', 'nt'):
                    spans = ui.path_spans('unused', 'C:\\bin\\tool.py')
                    self.assertEqual(spans[-2:], [('C:\\bin\\',directory), ('tool.py','32')])
                with patch('catalog.os.name', 'posix'):
                    spans = ui.path_spans('unused', 'bin/literal\\name.py')
                    self.assertEqual(spans[-2:], [('bin/',directory), ('literal\\name.py','32')])

    def test_git_identities_cache_and_style_boundaries(self):
        from git_identity import Identities
        repository = self.home / 'repo'
        repository.mkdir()
        def facts(path, *args):
            if args[0] == 'rev-parse': return str(repository)
            if args[0] == 'symbolic-ref': return 'main'
            if args[0] == 'config': return 'origin'
            if args[0] == 'remote': return 'https://user:secret@github.com/mine/repo.git'
            return ''
        with patch.dict(os.environ, self.env, clear=True), patch.object(Identities, 'read', side_effect=facts) as read:
            stream = io.StringIO(); ui = Presentation(stream)
            for _ in range(4): ui.repository_detail('Repository', repository, 'repo', '35')
            self.assertEqual(read.call_count, 4)  # One local host resolution per root.
            self.assertIn('\x1b[35m󰊤 repo\x1b[0m', stream.getvalue())
            self.assertNotIn('secret', stream.getvalue())
            ui.icons = False
            self.assertEqual(ui.repository_label(repository, 'repo'), 'repo')
            self.assertEqual(read.call_count, 4)
            self.assertEqual(ui.branch_label('main'), 'main')
            ui.icons = True
            self.assertEqual(ui.branch_label('main'), 'main')
            self.assertEqual(ui.branch_label('origin/main'), 'origin/main')
            self.assertEqual(ui.branch_label('detached abc123'), 'detached abc123')
            self.assertEqual(ui.branch_label(None), 'unavailable')
        with patch.dict(os.environ, self.env, clear=True), patch('git_identity.shutil.which', return_value=None):
            self.assertEqual(Presentation(io.StringIO()).repository_label(repository, 'repo'), ' repo')

    def test_detail_spans_wrap_before_paint_and_sanitize(self):
        with patch.dict(os.environ,self.env,clear=True):
            for width in (40,80,120):
                stream=io.StringIO();ui=Presentation(stream);ui.width=width
                ui.detail_spans('Weather',[('雲 weather ' * 8,'38;2;1;2;3'),('72°F', '32'),('\x1b[31m injected', None)])
                text=stream.getvalue()
                plain=re.sub(r'\x1b\[[0-9;]*m','',text)
                self.assertTrue(all(cells(line)<=width for line in plain.splitlines()))
                self.assertIn('72°F',plain)
                self.assertIn(r'\x1b[31m',plain)
                self.assertNotIn('\x1b[31m',text)
                self.assertIn('\x1b[38;2;1;2;3m',text)
                ui.color=False;stream.seek(0);stream.truncate()
                ui.detail_spans('Plain',[('12', '31'),(' / ', None),('20', '32')])
                self.assertEqual(stream.getvalue(),'    Plain      12 / 20\n')
                ui.detail_spans('Empty',[('', None)])
                stream.seek(0);stream.truncate()
                ui.detail_spans('Now', [('53°F', '31')])
                self.assertEqual(stream.getvalue(), '    Now        53°F\n')

    def test_span_continuation_gutters(self):
        with patch.dict(os.environ, self.env, clear=True):
            for width in (40, 80, 120):
                stream = io.StringIO(); ui = Presentation(stream); ui.width = width
                value = 'long 雲 path with spaces ' * 12
                ui._spans([(value, '35')], '├── ', '2', continuation_prefix='│   ')
                text = stream.getvalue()
                plain = re.sub(r'\x1b\[[0-9;]*m', '', text).splitlines()
                self.assertTrue(plain[0].startswith('├── '))
                self.assertTrue(all(line.startswith('│   ') for line in plain[1:]))
                self.assertTrue(all(cells(line) <= width for line in plain))
                self.assertEqual(''.join(line[4:] for line in plain), value)
                self.assertIn('\x1b[2m│   \x1b[0m', text)
                self.assertIn('\x1b[35m', text)

    def test_detail_label_color_is_optional_and_preserves_layout(self):
        with patch.dict(os.environ,self.env,clear=True):
            for width in (40,80,120):
                outputs=[]
                for options,code in [({},'34'),({'label_code':'1;35'},'1;35')]:
                    stream=io.StringIO();ui=Presentation(stream);ui.width=width
                    ui.detail_spans('Alias', [('Long value 界 ' * 12, '1;95')], **options)
                    text=stream.getvalue()
                    self.assertTrue(text.startswith('\x1b['+code+'m    Alias      \x1b[0m'))
                    plain=re.sub(r'\x1b\[[0-9;]*m','',text)
                    self.assertTrue(all(cells(line)<=width for line in plain.splitlines()))
                    outputs.append(plain)
                self.assertEqual(*outputs)
                stream=io.StringIO();ui=Presentation(stream);ui.width=width;ui.color=False
                ui.detail_spans('Alias', [('Long value 界 ' * 12, '1;95')], label_code='1;35')
                self.assertEqual(stream.getvalue(),outputs[0])

    def test_custom_detail_spacing_and_heading_spans(self):
        with patch.dict(os.environ,self.env,clear=True):
            for width in (40,80,120):
                stream=io.StringIO();ui=Presentation(stream);ui.width=width
                ui.detail_spans('雲', [('long value ' * 12, '32')], label_width=12, label_gap=3)
                plain=re.sub(r'\x1b\[[0-9;]*m','',stream.getvalue())
                self.assertTrue(plain.startswith('    雲'+' '*13+'long value'))
                self.assertTrue(all(cells(line)<=width for line in plain.splitlines()))
                self.assertTrue(all(line.startswith(' '*19) for line in plain.splitlines()[1:]))
                stream.seek(0);stream.truncate()
                ui.detail_spans('Keys', [('界 café ' * 12, '35')], label_width=11, indent=0)
                plain=re.sub(r'\x1b\[[0-9;]*m','',stream.getvalue())
                self.assertTrue(plain.startswith('Keys'+' '*8+'界 café'))
                self.assertTrue(all(cells(line)<=width for line in plain.splitlines()))
                self.assertTrue(all(line.startswith(' '*12) for line in plain.splitlines()[1:]))
                stream.seek(0);stream.truncate()
                ui.heading_spans([('Weather — ', '1;96'), (' ', '35'), ('雲 town ' * 20, '1;96'), ('\x1b[31m', None)])
                text=stream.getvalue();plain=re.sub(r'\x1b\[[0-9;]*m','',text)
                self.assertTrue(all(cells(line)<=width for line in plain.splitlines()))
                self.assertIn('\x1b[35m \x1b[0m',text)
                self.assertIn(r'\x1b[31m',plain)

    def test_detail_indent_and_resource_label_width_are_opt_in(self):
        with patch.dict(os.environ,self.env,clear=True):
            for width in (40,80,120):
                for indent in (None,2):
                    stream=io.StringIO()
                    ui=Presentation(stream,**({} if indent is None else dict(detail_indent=indent)))
                    ui.width=width;ui.color=False;ui.icons=False
                    prefix=' '*(4 if indent is None else indent)
                    ui.detail('Label','value')
                    ui.detail_spans('Label',[('value','35')])
                    ui.resource_detail('Label',None,display='value')
                    self.assertEqual(stream.getvalue(),(prefix+'Label      value\n')*3)
                    stream.seek(0);stream.truncate()
                    for label_code in (None,'1;35'):
                        ui.resource_detail('Project',None,display='a long path 界 '*8,label_code=label_code,label_width=0)
                    plain=stream.getvalue()
                    self.assertTrue(plain.startswith(prefix+'Project a long path'))
                    self.assertTrue(all(cells(line)<=width for line in plain.splitlines()))
                    stream.seek(0);stream.truncate()
                    ui.detail_spans('',[('flush left',None)],label_width=0,label_gap=0,indent=0)
                    self.assertEqual(stream.getvalue(),'flush left\n')

    def test_published_rules_and_native_kind_parity(self):
        paths = [('file.special','file',''), ('file.png','file','image/png'),
                 ('file.txt','file','text/plain'), ('file.zz','file','text/plain'),
                 ('directory','dir',''), ('absent','missing','')]
        (self.home / 'directory').mkdir()
        for name, kind, mime in paths:
            path = self.home / name
            if kind == 'file': path.write_text('fixture')
            _, icon, code = Resources(self.theme).describe(path, mime=mime)
            style, text = self.bash(path, mime=mime)
            self.assertEqual(style, '\x1b[' + code + 'm')
            self.assertEqual(text, icon + ' ' + str(path))
        # Explicit extension > custom MIME > published suffix > default MIME.
        self.assertEqual(Resources(self.theme).describe(self.home/'file.special', mime='image/png')[2], '0;38;2;170;187;204')
        self.assertEqual(Resources(self.theme).describe(self.home/'file.png')[2], '0;38;2;153;136;119')
        self.assertEqual(Resources(self.theme).describe(self.home/'file.txt')[2], '33')

    def test_links_executable_and_planned_directory(self):
        regular = self.home/'run'; regular.write_text('fixture'); regular.chmod(0o700)
        for name, target in [('link', regular), ('broken', self.home/'no-target')]:
            (self.home/name).symlink_to(target)
        for name in ('link','broken','run'):
            path = self.home/name
            kind, icon, code = Resources(self.theme).describe(path)
            self.assertEqual(self.bash(path), ['\x1b['+code+'m', icon+' '+str(path)])
        self.assertEqual(self.bash(self.home/'planned', kind='dir')[0], '\x1b[0;38;2;101;67;33m')

    def test_old_absent_and_malformed_snapshots(self):
        path = self.home/'item.txt'
        for content in ('', 'dots-file-styles\t99\n', 'dots-file-styles\t1\ntype\tdir\t\x1b[31m\t-\n'):
            (self.theme/'file-styles.tsv').write_text(content)
            self.assertEqual(self.bash(path)[0], '\x1b[33m')
            self.assertEqual(Resources(self.theme).describe(path)[2], '33')
        (self.theme/'ls_colors').unlink()
        self.assertEqual(self.bash(path)[0], '\x1b[95m')
        self.assertEqual(Resources(self.theme).describe(path)[2], '95')

    def test_legacy_case_groups_and_disabled_executable_style(self):
        (self.theme/'file-styles.tsv').unlink()
        (self.theme/'ls_colors').write_text('*.aB=31:*.Ab=32:*.AB=32:ex=0:*.special=33:')
        for suffix in ('.ab','.aB','.Ab','.AB'):
            path = self.home/('item'+suffix)
            self.assertEqual(self.bash(path)[0], '\x1b['+Resources(self.theme).describe(path)[2]+'m')
        path=self.home/'run.special'; path.write_text('fixture'); path.chmod(0o700)
        self.assertEqual(self.bash(path)[0], '\x1b[33m')
        self.assertEqual(Resources(self.theme).describe(path)[2], '33')

    def test_literal_suffixes_case_collisions_and_injection(self):
        entries = [('.a','31'),('.A','32'),('.a','33'),('.b','34'),('.B','34')]
        rows = suffix_rows(entries, 'extension')
        (self.theme/'file-styles.tsv').write_text('dots-file-styles\t1\n'+''.join('\t'.join(row)+'\n' for row in rows))
        for name in ('item.a','item.A','item.b','item.B','$(touch forbidden).a'):
            path = self.home/name
            self.assertEqual(self.bash(path)[0], '\x1b['+Resources(self.theme).describe(path)[2]+'m')
        self.assertFalse((self.home/'forbidden').exists())
        path = self.home/'bad\x1b[31m\nname'
        style, text = self.bash(path)
        self.assertNotIn('\x1b', text)
        self.assertNotIn('\n', text)

    def test_color_and_icons_independent_and_plain_data(self):
        path = self.home/'x.png'
        self.assertEqual(self.bash(path, DOTS_COLOR='never')[0], '')
        self.assertTrue(self.bash(path, DOTS_COLOR='never')[1].startswith('󰈟 '))
        self.assertEqual(self.bash(path, DOTS_ICONS='never')[1], str(path))
        self.assertEqual(self.bash(path, DOTS_COLOR='auto', DOTS_ICONS='auto', NO_COLOR='1'), ['', str(path)])
        self.assertNotEqual(self.bash(path, NO_COLOR='1')[0], '')

    def test_python_details_wrap_without_losing_paths(self):
        path = self.home/('long ü  name '*12+'.png')
        with patch.dict(os.environ, self.env, clear=True):
            for width in (40,80,120):
                stream=io.StringIO(); ui=Presentation(stream); ui.width=width
                ui.resource_detail('Source', path)
                plain=re.sub(r'\x1b\[[0-9;]*m','',stream.getvalue())
                self.assertTrue(all(cells(line)<=width for line in plain.splitlines()))
                joined=''.join(line[15:] for line in plain.splitlines())
                self.assertEqual(joined, '󰈟 '+ui.path(path))
        self.assertEqual(''.join(wrap('wide 界  é end', 7)), 'wide 界  é end')

    def test_theme_panels_do_not_read_active_styles(self):
        spec=importlib.util.spec_from_file_location('themeview',LIB/'themes/presentation.py')
        mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        with patch.dict(os.environ,self.env,clear=True), patch.object(Resources,'rows',new_callable=unittest.mock.PropertyMock,side_effect=AssertionError('active styles read')):
            view=mod.ColorView({'foreground':'#ffffff','background':'#000000'})
            value=view.resource(self.home/'file.png')
            self.assertTrue(value.startswith('󰈟 '))
            self.assertNotIn('\x1b',value)

    def test_native_terminal_resource_rows(self):
        path = self.home / ('long 界 directory ' * 7 + 'item.png')
        for width in (40, 80, 120):
            with self.subTest(width=width):
                master, slave = pty.openpty()
                try:
                    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, width, 0, 0))
                    result = subprocess.run([BASH, '--noprofile', '--norc', '-c',
                        'source "$DOTS/lib/dots/ui.bash"; dots::style; '
                        '_DOTS_FORMATTING=([indent]=4 [label_width]=10 [label_gap]=1 [alignment]=left); '
                        'dots::resource_row Target "$1" "$1" file',
                        'test', str(path)], env=dict(self.env, COLUMNS=str(width)),
                        stdout=slave, stderr=slave, timeout=10)
                    os.close(slave); slave = None
                    output = b''
                    while True:
                        try: chunk = os.read(master, 65536)
                        except OSError: break
                        if not chunk: break
                        output += chunk
                    self.assertEqual(result.returncode, 0, output)
                    plain = re.sub(r'\x1b\[[0-9;]*m', '', output.decode()).replace('\r\n', '\n')
                    self.assertTrue(all(cells(line) <= width for line in plain.splitlines()), plain)
                    lines = plain.splitlines()
                    self.assertTrue(lines[0].startswith('    Target     '))
                    indent = 15
                    self.assertEqual(''.join(line[indent:] for line in lines), '󰈟 ' + str(path))
                finally:
                    os.close(master)
                    if slave is not None: os.close(slave)

    def test_plain_resource_does_not_read_styles(self):
        with patch.dict(os.environ, dict(self.env, DOTS_COLOR='never', DOTS_ICONS='never'), clear=True):
            with patch.object(Resources, 'describe', side_effect=AssertionError('styles read')):
                ui = Presentation(io.StringIO())
                self.assertEqual(ui.resource(self.home/'file'), '~/file')

    @unittest.skipUnless(shutil.which('git'), 'Git unavailable')
    def test_git_file_rows_and_undecorated_json(self):
        repo = self.home/'repository'
        repo.mkdir()
        env = dict(self.env, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
        subprocess.run(['git','init','--initial-branch=main',str(repo)], env=env,
                       check=True, capture_output=True)
        (repo/'sample.png').write_text('fixture')
        cmd = [BASH, str(self.root/'bin/dots'), 'git', 'status', '-C', str(repo)]
        human = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(human.returncode, 0, human.stderr)
        self.assertIn('\x1b[0;38;2;153;136;119m', human.stdout)
        lines = re.sub(r'\x1b\[[0-9;]*m', '', human.stdout).splitlines()
        self.assertIn('└ 󰈟 sample.png', lines)
        raw = subprocess.run(cmd+['--json'], env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(raw.returncode, 0, raw.stderr)
        self.assertNotIn('\x1b', raw.stdout + raw.stderr)
        self.assertEqual(json.loads(raw.stdout)['repositories'][0]['files'][0]['path'], 'sample.png')

if __name__ == '__main__': unittest.main()
