#!/usr/bin/env python3
"""Native PTY progress contracts. All command roots and homes are disposable."""
import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import shlex
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest

from progress_terminal_fixture import visible_rows
import test_file_operations as file_fixtures
import test_git_operations as git_fixtures

PROJECT = Path(__file__).resolve().parents[1]
LIB = PROJECT / 'lib/dots'
BASH = shutil.which('bash')
ANSI = re.compile(rb'\x1b(?:\[[0-?]*[ -/]*[@-~]|[78D])')
SGR = re.compile(rb'\x1b\[[0-9;]*m')


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dots-progress-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / 'home space ü'
        self.home.mkdir()
        self.env = dict(PATH=os.environ['PATH'], HOME=str(self.home), TERM='xterm-256color',
                        DOTS_COLOR='always', DOTS_ICONS='never', TMPDIR=str(self.root),
                        PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(LIB), DOTS_PROGRESS='auto')
        for kind in ('CONFIG', 'CACHE', 'STATE', 'DATA'):
            self.env['XDG_' + kind + '_HOME'] = str(self.home / kind.lower())
        if os.environ.get('LD_PRELOAD'):
            self.env['LD_PRELOAD'] = os.environ['LD_PRELOAD']

    def bash(self, body):
        return [BASH, '--noprofile', '--norc', '-c',
                'source ' + shlex.quote(str(LIB / 'ui.bash')) + '; source ' +
                shlex.quote(str(LIB / 'progress.bash')) + '; DOTS_PROGRESS_HUMAN=1; ' + body]

    def python(self, body):
        return [sys.executable, '-B', '-c', 'import progress, time, sys, os\nprogress.configure()\n' + body]

    def fixture_env(self, fixture, **settings):
        env = dict(fixture.env, PYTHONPATH=str(LIB), TERM='xterm-256color',
                   DOTS_COLOR='always', DOTS_ICONS='never', DOTS_PROGRESS='auto',
                   TMPDIR=str(fixture.base), PYTHONDONTWRITEBYTECODE='1')
        for kind in ('CONFIG', 'CACHE', 'STATE', 'DATA', 'RUNTIME'):
            env['XDG_' + kind + ('_DIR' if kind == 'RUNTIME' else '_HOME')] = str(fixture.home / ('.' + kind.lower()))
        env.update(settings)
        return env

    def terminal(self, argv, env=None, width=80, interrupt=False):
        pid, fd = pty.fork()
        if not pid:
            os.chdir(self.home)
            os.execve(argv[0], argv, env or self.env)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', 24, width, 0, 0))
        data = b''
        started = time.monotonic()
        sent = False
        ended = False
        try:
            while time.monotonic() - started < 12:
                if interrupt and not sent and b'Waiting' in visible_rows(data):
                    if interrupt == 'term':
                        os.kill(pid, signal.SIGTERM)
                    else:
                        os.write(fd, b'\x03')
                    sent = True
                if select.select([fd], [], [], 0.05)[0]:
                    try:
                        block = os.read(fd, 65536)
                    except OSError:
                        ended = True
                        break
                    if not block:
                        ended = True
                        break
                    data += block
            self.assertTrue(ended, ('PTY/worker did not close', data))
        finally:
            if not ended:
                os.killpg(pid, signal.SIGKILL)
            _, status = os.waitpid(pid, 0)
            os.close(fd)
        return os.waitstatus_to_exitcode(status), visible_rows(data)

    def test_delayed_spinner_and_counted_phases(self):
        commands = [self.bash("dots::progress_start Scanning; sleep 0.65; dots::progress_update Copying 1 3; sleep 0.2; dots::progress_stop; echo done"),
                    self.python("with progress.Progress('Scanning'):\n time.sleep(.65)\n progress.report('Copying',1,3)\n time.sleep(.2)\nprint('done')")]
        for command in commands:
            code, data = self.terminal(command)
            self.assertEqual(code, 0, data)
            self.assertIn(b'Scanning', data)
            self.assertIn(b'33%', data)
            self.assertIn(b'Copying', data)
            self.assertRegex(data, rb'\x1b\[(?:96|1;36)m')
            self.assertTrue(data.endswith(b'done\r\n'), data)

    def test_fast_commands_are_silent(self):
        for command in [self.bash('dots::progress_run Fast true; echo done'),
                        self.python("with progress.Progress('Fast'): pass\nprint('done')")]:
            self.assertEqual(self.terminal(command), (0, b'done\r\n'))

    def test_configured_spinner_cycles_in_both_workers_with_forced_mode(self):
        from test_profile_config import ProfileConfig
        fixture = ProfileConfig()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        shutil.copytree(PROJECT / 'default', fixture.root / 'default')
        env = dict(self.env | fixture.env, TERM='xterm-256color', DOTS_ICONS='always',
                   DOTS_COLOR='never', DOTS_PROGRESS='spinner', LC_ALL='C.UTF-8')
        for preset, cycle in (('nerd-font', list('')), ('ellipsis', ['.  ', '.. ', '...', '.  '])):
            fixture.path.with_name('config.json').write_text(json.dumps({
                'schema': 3, 'cli': {'settings': {'progress': 'bar', 'spinner': preset}}}))
            for command in (self.bash('dots::progress_start Checking; sleep 1.55; dots::progress_stop'),
                            self.python("with progress.Progress('Checking'): time.sleep(1.55)")):
                with self.subTest(command=command[0], preset=preset):
                    code, data = self.terminal(command, env, width=40)
                    self.assertEqual(code, 0, data)
                    frames = re.findall(r'(\.+ *|[-]) Checking', data.decode())
                    self.assertEqual(frames[:len(cycle)], cycle, data)
                    self.assertNotRegex(data, SGR)

    def test_spinner_presets_preserve_braille_ascii_and_bar_only(self):
        sys.path.insert(0, str(LIB))
        from progress import Progress
        from progress_preferences import Appearance, valid_symbol
        meter = Progress('Working', marker_style='96', label_style='94')
        for preset, expected in (('braille', '⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'), ('nerd-font', ''),
                                 ('ellipsis', '. .. ...'), ('counting-rods', '𝍠𝍡𝍢𝍣𝍤')):
            meter.appearance = Appearance(spinner=preset)
            self.assertEqual(meter.appearance.frames, expected)
            for columns in (40, 80, 120):
                meter.mode = 'both'
                frames = expected.split() if preset == 'ellipsis' else list(expected)
                for icons, cycle in ((True, frames), (False, list('|/-\\'))):
                    for frame, glyph in enumerate(cycle + cycle[:1]):
                        self.assertEqual(meter.appearance.spinner(frame, icons), glyph)
                        text, width = meter.lines(frame, columns - 1, False, icons)[1]
                        self.assertTrue(text.startswith(glyph.ljust(max(map(len, cycle))) + ' Working'), text)
                        self.assertLess(width, columns)
                meter.mode = 'bar'
                self.assertTrue(meter.lines(0, columns - 1, False, True)[1][0].startswith('Working'))
        self.assertFalse(valid_symbol('filled', ''))

    def test_every_spinner_name_and_legacy_number_resolves_to_the_same_frames(self):
        sys.path.insert(0, str(LIB))
        from progress_preferences import Appearance, presets
        names = presets('spinner')
        self.assertEqual(list(names), list(map(str, range(23))))
        self.assertEqual(len(set(names.values())), len(names))
        commands = ['source ' + shlex.quote(str(LIB / 'progress_render.bash'))]
        expected = []
        for number, name in names.items():
            frames = Appearance(spinner=name).frames
            self.assertEqual(Appearance(spinner=number).frames, frames)
            for selector in (number, name):
                commands.append(f'_dots_progress_spinner "$1" {shlex.quote(selector)} || exit 1')
                commands.append('printf "%s\\n" "$REPLY"')
                expected.append(frames)
        for shell in ('bash', 'zsh'):
            if not shutil.which(shell): continue
            flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
            result = subprocess.run([shell, *flags, '\n'.join(commands), 'fixture', str(LIB)],
                                    cwd=self.home, env=dict(self.env, LC_ALL='C.UTF-8'),
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual((result.returncode, result.stderr), (0, ''))
            self.assertEqual(result.stdout.splitlines(), expected)

    def test_wide_spinner_prefix_budget_and_live_cell_positions(self):
        from fractions import Fraction
        from progress import Progress
        from progress_preferences import Appearance
        meter = Progress('Checking', marker_style='96', label_style='94')
        meter.appearance = Appearance(spinner='counting-rods')
        self.assertEqual(meter.appearance.spinner_width, 2)
        meter.overall = (Fraction(27,100), 'manager', 1, 4)
        lines = ['source ' + shlex.quote(str(LIB/'progress_render.bash')),
                 'typeset -A _dpr_colors _dpr_symbols _dpr_piece_keys _dpr_piece_wires',
                 '_dots_progress_init 0 1']
        expected = []
        for width in (1, 2, 4, 8, 16, 39, 79, 119):
            for live in (0, 1):
                for mode, total, steps in (('spinner',0,0), ('both',3,4)):
                    meter.mode, meter.state = mode, ('Checking',1,total)
                    meter.step_hint = ('step',2,steps) if steps else None
                    text, used = meter.lines(3, width, False, True, footer=bool(live))[1]
                    self.assertLessEqual(used, width)
                    if width >= 2:
                        self.assertIn('\033[2G\033[D𝍣' if live else '𝍣', text)
                    expected.append(text)
                    lines.extend([f'_dpr_live={live}',
                        f'_dots_progress_rows {width} {mode} 3 𝍠𝍡𝍢𝍣𝍤 270000 1 {total} 2 {steps} Checking',
                        'printf "%s\\n" "$_dpr_bottom"'])
        for name, flags in (('bash',['--noprofile','--norc','-c']), ('zsh',['-dfc'])):
            if not shutil.which(name): continue
            result = subprocess.run([name, *flags, '\n'.join(lines)], env=dict(self.env,LC_ALL='C.UTF-8'),
                                    cwd=self.home, text=True, capture_output=True, timeout=15)
            self.assertEqual((result.returncode, result.stderr), (0, ''))
            self.assertEqual(result.stdout.splitlines(), expected, name)

    def test_nerd_font_bar_caps_and_colors_match_across_renderers(self):
        from fractions import Fraction
        sys.path.insert(0, str(LIB))
        from progress import Progress
        from progress_preferences import Appearance
        meter = Progress('Work', marker_style='96', label_style='94')
        meter.mode = 'bar'
        meter.appearance = appearance = Appearance(progress_bar='nerd-font')
        for count, pattern in [(0, ''), (1, ''), (4, ''), (None, '')]:
            value = None if count is None else Fraction(count, 4)
            self.assertEqual(''.join(t for t, _ in appearance.bar(value, 4, 2, True)), pattern)
        self.assertEqual(''.join(t for t, _ in appearance.bar(Fraction(1, 2), 4, 0, False)), '[##--]')
        commands = ['source ' + shlex.quote(str(LIB / 'progress_render.bash')),
                    'typeset -A _dpr_colors _dpr_symbols', '_DOTS_CLI_PROGRESS_BAR=nerd-font']
        expected = []
        for icons in (False, True):
            for color in (False, True):
                commands.append(f'_dots_progress_init {int(color)} {int(icons)} {shlex.quote(str(LIB))}')
                for width in (7, 39, 79, 119):
                    for count in (0, 1, 4):
                        meter.overall = (Fraction(count, 4), 'step', 1, 1)
                        for total in (0, 4):
                            meter.state = ('Work', count, total)
                            rows = meter.lines(2, width, color, icons)
                            self.assertTrue(all(cells <= width for _, cells in rows))
                            expected.extend(row[0] for row in rows)
                            commands += [f'_dots_progress_rows {width} bar 2 / {count*250000} {count} {total} 0 0 Work',
                                         'printf "%s\\n%s\\n" "$_dpr_top" "$_dpr_bottom"']
        for shell in ('bash', 'zsh'):
            if not shutil.which(shell): continue
            flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
            result = subprocess.run([shell, *flags, '\n'.join(commands)], env=dict(self.env, LC_ALL='C.UTF-8'),
                                    cwd=self.home, text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, '')
            self.assertEqual(result.stdout.splitlines(), expected, shell)

    def test_configured_bar_reaches_forced_bar_mode_in_both_workers(self):
        from test_profile_config import ProfileConfig
        fixture = ProfileConfig()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        shutil.copytree(PROJECT / 'default', fixture.root / 'default')
        fixture.path.with_name('config.json').write_text(json.dumps({
            'schema': 3, 'cli': {'settings': {'progress': 'none', 'progress_bar': 'nerd-font'}}}))
        env = dict(self.env | fixture.env, TERM='xterm-256color', DOTS_ICONS='always',
                   DOTS_COLOR='never', DOTS_PROGRESS='bar', LC_ALL='C.UTF-8')
        for command in (self.bash('dots::progress_start Work; dots::progress_update Work 1 2; sleep 1; dots::progress_stop'),
                        self.python("with progress.Progress('Work'): progress.report('Work',1,2); time.sleep(1)")):
            with self.subTest(command=command[0]):
                code, data = self.terminal(command, env, width=40)
                self.assertEqual(code, 0, data)
                self.assertRegex(data.decode(), r'Work ++ 50%')

    def test_python_bash_and_zsh_rows_match_at_full_and_tiny_widths(self):
        # Exercise the inert renderers directly: no sleeps, configuration reads,
        # native commands or terminal state are needed for layout parity.
        from fractions import Fraction
        sys.path.insert(0, str(LIB))
        import progress
        from progress_preferences import Appearance
        cases, expected = [], []
        for width in (1, 2, 6, 7, 8, 12, 20, 39, 79, 119):
            for mode in ('spinner', 'bar', 'both'):
                for total in (0, 3):
                    for steps in (0, 4):
                        for label in ('', 'work', 'Downloading ' + 'x' * 120):
                            work = progress.Progress(label, marker_style='96', label_style='94')
                            work.appearance = Appearance()
                            work.mode = mode
                            work.overall = (Fraction(27,100), 'manager', 1, 4)
                            work.step_hint = ('step',2,steps) if steps else None
                            work.state = (label,1,total)
                            rows = work.lines(3,width,False,False)
                            expected.extend(row[0] for row in rows)
                            cases.append('_dots_progress_rows ' + ' '.join(map(shlex.quote,
                                map(str,(width,mode,3,'\\',270000,1,total,2,steps,label)))) +
                                '\nprintf "%s\\n%s\\n" "$_dpr_top" "$_dpr_bottom"')
                            self.assertTrue(all(cells <= width for _, cells in rows))
                            if mode != 'spinner' and width >= 7:
                                self.assertEqual(rows[0][1],width)
        script = ('source '+shlex.quote(str(LIB/'progress_render.bash'))+
                  '\ntypeset -A _dpr_colors _dpr_symbols\n_dots_progress_init 0 0\n'+'\n'.join(cases))
        for name in ('bash','zsh'):
            executable = shutil.which(name)
            if not executable: continue
            flags = ['--noprofile','--norc','-c'] if name == 'bash' else ['-dfc']
            result = subprocess.run([executable,*flags,script],env=self.env,cwd=self.home,
                                    text=True,capture_output=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stderr,'')
            self.assertEqual(result.stdout.splitlines(),expected,name)

    def test_configured_symbols_and_empty_color_spans_match_shell_rows(self):
        from fractions import Fraction
        sys.path.insert(0,str(LIB))
        import progress
        from progress_preferences import Appearance
        variants = [dict(filled='=',empty='.',left='(',right=')'),
                    dict(filled='&',empty='\\',left='',right=''),
                    dict(filled='〿',empty='🜁',left='│',right='│')]
        colors = dict(filled='1;31',empty='',surround='33',percentage='38;2;1;2;3')
        expected, cases = [], []
        for symbols in variants:
            for icons in (False,True):
                for color in (False,True):
                    for total in (0,3):
                        work=progress.Progress('Working',marker_style='96',label_style='94')
                        work.appearance=Appearance()
                        work.appearance.symbols=dict(symbols)
                        work.appearance.colors=dict(colors)
                        work.mode='bar'; work.state=('Working',1,total)
                        work.overall=(Fraction(27,100),'manager',1,4)
                        expected.extend(row[0] for row in work.lines(3,39,color,icons))
                        cases += ['_DOTS_STYLE_ICONS[progress.bar.'+key+']='+shlex.quote(value)
                                  for key,value in symbols.items()]
                        cases += ['_DOTS_STYLE_COLORS[progress.'+key+']='+shlex.quote(value)
                                  for key,value in colors.items()]
                        cases += ['_dots_progress_init '+str(int(color))+' '+str(int(icons)),
                                  '_dots_progress_rows 39 bar 3 / 270000 1 '+str(total)+' 0 0 Working',
                                  'printf "%s\\n%s\\n" "$_dpr_top" "$_dpr_bottom"']
        script=('source '+shlex.quote(str(LIB/'progress_render.bash'))+
                '\ntypeset -A _dpr_colors _dpr_symbols _DOTS_STYLE_COLORS _DOTS_STYLE_ICONS\n'+'\n'.join(cases))
        for name in ('bash','zsh'):
            executable=shutil.which(name)
            if not executable: continue
            flags=['--noprofile','--norc','-c'] if name=='bash' else ['-dfc']
            result=subprocess.run([executable,*flags,script],env=dict(self.env,LC_ALL='C.UTF-8'),
                                  cwd=self.home,text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stderr,'')
            self.assertEqual(result.stdout.splitlines(),expected,name)

    def test_explicit_modes_known_and_unknown_totals(self):
        for mode in ('none','spinner','bar','both'):
            for counted in (False,True):
                bash = 'dots::progress_start Working' + (' 1 3' if counted else '') + '; sleep .65; dots::progress_stop; echo done'
                python = "with progress.Progress('Working') as work:\n" + (' work.update("Working",1,3)\n' if counted else '') + " time.sleep(.65)\nprint('done')"
                for command in (self.bash(bash),self.python(python)):
                    code,data=self.terminal(command,dict(self.env,DOTS_PROGRESS=mode,DOTS_COLOR='never'))
                    self.assertEqual(code,0,data)
                    self.assertTrue(data.endswith(b'done\r\n'),data)
                    self.assertEqual(b'Working' in data,mode!='none',data)
                    self.assertEqual(b'33%' in data,counted and mode!='none',data)
                    self.assertEqual(b'[' in ANSI.sub(b'',data),mode in ('bar','both'),data)
                    self.assertEqual(b'%' in data,mode!='none',data)
                    self.assertNotIn(b'Overall',data)

    def test_counted_bars_leave_room_for_activity_on_narrow_terminals(self):
        label = 'npm - Script postinstall'
        commands = [self.bash('dots::progress_start '+shlex.quote(label)+' 0 1; sleep .65; dots::progress_stop'),
                    self.python("with progress.Progress('Working') as work:\n work.update("+repr(label)+",0,1)\n time.sleep(.65)")]
        for command in commands:
            code, data = self.terminal(command, dict(self.env, DOTS_PROGRESS='both', DOTS_COLOR='never'), 40)
            self.assertEqual(code, 0, data)
            self.assertIn(b'npm - Script', data)
            self.assertRegex(ANSI.sub(b'',data), rb'npm - Script[^\r\n]* \[-{8,}\] 0%')
            self.assertIn(b'[', data); self.assertIn(b'0%', data)

    def test_disabled_modes_and_redirection(self):
        commands = [self.bash('dots::progress_run Hidden sleep 0.65; echo done'),
                    self.python("with progress.Progress('Hidden'): time.sleep(.65)\nprint('done')")]
        for command in commands:
            for settings in (dict(DOTS_PROGRESS='never'), dict(DOTS_PROGRESS='invalid'), dict(TERM='dumb')):
                self.assertEqual(self.terminal(command, dict(self.env, **settings)), (0, b'done\r\n'))
            result = subprocess.run(command, env=self.env, cwd=self.home, capture_output=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'done\n', b''))
        # A terminal on stderr alone does not opt a redirected data stream in.
        code, data = self.terminal(self.bash('exec > "$HOME/output"; dots::progress_run Hidden sleep .65; echo data'))
        self.assertEqual((code, data), (0, b''))
        self.assertEqual((self.home / 'output').read_text(), 'data\n')

    def test_policy_and_width(self):
        label = 'Long ' + 'x' * 160 + '\x1b[31m\n-dash ü 界'
        commands = [self.bash('dots::progress_run ' + shlex.quote(label) + ' sleep .65'),
                    self.python('with progress.Progress(' + repr(label) + '): time.sleep(.65)')]
        for command in commands:
            for width in (40, 80, 120):
                code, data = self.terminal(command, dict(self.env, DOTS_COLOR='auto', NO_COLOR='1'), width)
                self.assertEqual(code, 0, data)
                self.assertNotRegex(data, SGR)
                import unicodedata
                lines=ANSI.sub(b'',data).decode().splitlines()
                self.assertTrue(all(sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in ('W','F') else 1 for c in line)<width for line in lines),data)
            self.assertRegex(self.terminal(command, dict(self.env, NO_COLOR='1'))[1], rb'\x1b\[(?:96|1;36)m')
        for command in [self.bash("dots::progress_run $'Bad\\e[31m\\nName' sleep .65"),
                        self.python("with progress.Progress('Bad\\x1b[31m\\nName'): time.sleep(.65)")]:
            _, data = self.terminal(command, dict(self.env, DOTS_COLOR='never'))
            self.assertNotRegex(data, SGR)
            self.assertNotIn(b'\x1b[31m', data)
            self.assertIn(b'Name', data)

    def test_status_and_prompt_suspension(self):
        code, data = self.terminal(self.bash("work() { sleep .65; return 7; }; dots::progress_run Working work; rc=$?; echo result:$rc; exit $rc"))
        self.assertEqual(code, 7, data)
        self.assertTrue(data.endswith(b'result:7\r\n'), data)
        code, data = self.terminal(self.bash("dots::progress_start Inspecting; sleep .65; dots::progress_external Credentials; echo 'Prompt:'; sleep .3; echo done"))
        self.assertEqual(code, 0, data)
        self.assertEqual(data.split(b'Prompt:\r\n')[1], b'done\r\n')

    def test_structured_spans_clip_cells_before_color_and_restore_nested_state(self):
        spans = [('npm · 1:05 · Building · ',None),
                 ('@scope/package-界e\u0301'+'x'*160,'38;2;171;205;18')]
        body = ("with progress.Progress('Initial', marker_style='38;2;1;2;3', label_style='38;2;4;5;6') as p:\n"
                " p.update_spans("+repr(spans)+")\n saved=p.state\n"
                " with progress.Progress('Nested') as nested: nested.update('Inner')\n"
                " assert p.state == saved\n time.sleep(.65)\nprint('done')")
        for width in (40,80,120):
            for mode in ('always','never','auto'):
                code,data=self.terminal(self.python(body),dict(self.env,DOTS_COLOR=mode,NO_COLOR='1'),width)
                self.assertEqual(code,0,data)
                self.assertTrue(data.endswith(b'done\r\n'),data)
                if mode=='always':
                    self.assertIn(b'\x1b[38;2;171;205;18m@scope/',data)
                    self.assertIn(b'\x1b[38;2;1;2;3m',data)
                    self.assertIn(b'\x1b[38;2;4;5;6mnpm',data)
                else: self.assertNotRegex(data,SGR)
                import unicodedata
                for frame in ANSI.sub(b'',data).decode().splitlines():
                    cells=sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in ('W','F') else 1 for c in frame)
                    self.assertLess(cells,width,repr(frame))

    def test_structured_spans_reject_control_injection_and_malformed_observers(self):
        body = """with progress.Progress('Initial') as p:
 p.update_spans([('safe', '38;2;1;2;3')]); saved=p.state
 p.update_spans([('bad',)], total='invalid'); assert p.state == saved
 p.update_spans([('Bad\\x1b[31m\\nName', '\\x1b[2J')])
 time.sleep(.65)
"""
        code,data=self.terminal(self.python(body),dict(self.env,DOTS_COLOR='never'))
        self.assertEqual(code,0,data)
        self.assertNotRegex(data,SGR)
        self.assertNotIn(b'\x1b[2J',data)
        self.assertIn(b'Name',data)
        body="with progress.Progress('') as p:\n p.update_spans([('package','1;33'),(' label',None)])\n time.sleep(.65)"
        code,data=self.terminal(self.python(body))
        self.assertEqual(code,0,data)
        self.assertRegex(data, rb'\x1b\[1;33mpackage\x1b\[0m\x1b\[(?:94|34)m label')

    def test_unicode_markers_and_optional_width_tool(self):
        commands = [self.bash('dots::progress_start Copying 1 3; sleep .65; dots::progress_stop'),
                    self.python("with progress.Progress('Copying'):\n progress.report('Copying',1,3)\n time.sleep(.65)")]
        for command in commands:
            code, data = self.terminal(command, dict(self.env, DOTS_ICONS='always'))
            self.assertEqual(code, 0, data)
            self.assertIn('━'.encode(), data)
        code, data = self.terminal(self.bash("command() { [[ $* != '-v stty' ]] || return 1; builtin command \"$@\"; }; COLUMNS=40; dots::progress_run Copying sleep .65"))
        self.assertEqual(code, 0, data)
        self.assertIn(b'Copying', data)

    def test_interrupt_and_parent_exit_cleanup(self):
        commands = [self.bash("trap 'exit 130' INT; dots::progress_run Waiting sleep 5"),
                    self.python("try:\n with progress.Progress('Waiting'): time.sleep(5)\nexcept KeyboardInterrupt: sys.exit(130)")]
        for command in commands:
            code, data = self.terminal(command, interrupt=True)
            self.assertEqual(code, 130, data)
            self.assertIn(b'Waiting', data)
        code, data = self.terminal(self.bash('dots::progress_start Waiting; sleep .65; exit 9'))
        self.assertEqual(code, 9, data)
        code, data = self.terminal(self.python("with progress.Progress('Waiting'): time.sleep(5)"), interrupt='term')
        self.assertEqual(code, -signal.SIGTERM, data)
        self.assertTrue(data.endswith(b'\x1b8'), data)

    def test_nested_calls_and_renderer_failure(self):
        code, data = self.terminal(self.bash("inner() { sleep .65; }; outer() { dots::progress_run Inner inner; }; dots::progress_run Outer outer; echo done"))
        self.assertEqual(code, 0, data)
        self.assertIn(b'Inner', data)
        code, data = self.terminal(self.bash("dots::progress_start Waiting; sleep .65; kill \"$DOTS_PROGRESS_PID\"; wait \"$DOTS_PROGRESS_PID\"; dots::progress_update Still 1 2; dots::progress_stop; echo done"))
        self.assertEqual(code, 0, data)
        self.assertTrue(data.endswith(b'done\r\n'), data)
        body = """with progress.Progress('Outer') as outer:
 with progress.Progress('Inner') as inner:
  assert inner is outer
  progress.report('Preparing', 0, 2)
  time.sleep(.65)
 assert progress._current is outer
assert progress._current is None
print('done')
"""
        self.assertEqual(self.terminal(self.python(body))[0], 0)

    def test_file_transaction_progress_and_rollback(self):
        for fail in (False, True):
            fixture = file_fixtures.Operations()
            fixture.setUp()
            self.addCleanup(fixture.doCleanups)
            env = self.fixture_env(fixture)
            before = fixture.path.read_bytes()
            # Delay real journal writes in a disposable transaction, then inject
            # failure after replacement to check that reporting cannot own undo.
            body = '''import sys, time
sys.path.insert(0, sys.argv.pop(1))
import manage, transactions
save = transactions.Store.save
failed = False
def slow_save(self, doc):
 global failed
 save(self, doc)
 time.sleep(.12)
 if FAIL and not failed and any(e['phase']=='done' for e in doc['operations']):
  failed = True
  raise ValueError('injected failure')
transactions.Store.save = slow_save
try:
 manage.main()
except ValueError as error:
 print(error, file=sys.stderr)
 sys.exit(1)
'''.replace('FAIL', repr(fail))
            command = [sys.executable, '-B', '-c', body, str(LIB / 'files'), 'add', str(fixture.path), '--yes']
            code, data = self.terminal(command, env)
            self.assertEqual(code, int(fail), data)
            self.assertIn(b'Preparing files', data)
            self.assertIn(b'Applying files', data)
            self.assertRegex(ANSI.sub(b'', data), rb'\d+/\d+')
            if fail:
                self.assertEqual(fixture.path.read_bytes(), before)
                self.assertIn(b'Rolling back files', data)
                self.assertTrue(data.endswith(b'injected failure\r\n'), data)
            else:
                self.assertIn(b'File operation complete', ANSI.sub(b'', data))

    def test_json_and_dry_run_controllers_disable_progress(self):
        fixture = file_fixtures.Operations()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        env = self.fixture_env(fixture, DOTS_ICONS='always')
        # Guard the worker boundary, not output substrings: these paths must
        # never launch animation even with real terminal streams.
        body = '''import sys
sys.path.insert(0, sys.argv.pop(1))
import progress, manage
def forbidden(self):
 raise AssertionError('progress started for data/preview')
progress.threading.Thread.start = forbidden
manage.main()
'''
        for flags in (['--json', '--yes'], ['--dry-run']):
            command = [sys.executable, '-B', '-c', body, str(LIB / 'files'), 'add', str(fixture.path), *flags]
            code, data = self.terminal(command, env)
            self.assertEqual(code, 0, data)

    def test_git_status_progress_and_data_output(self):
        fixture = git_fixtures.GitOperations()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        repo = fixture.repo('status space ü')
        tools = self.root / 'tools'
        tools.mkdir()
        git = tools / 'git'
        git.write_text('#!' + BASH + '\nfor arg; do [[ $arg != status ]] || sleep .7; done\nexec ' +
                       shlex.quote(shutil.which('git')) + ' "$@"\n')
        git.chmod(0o700)
        env = self.fixture_env(fixture, PATH=str(tools) + os.pathsep + self.env['PATH'])
        command = [BASH, str(PROJECT / 'bin/dots'), 'git', 'status', '-C', str(repo)]
        code, data = self.terminal(command, env)
        self.assertEqual(code, 0, data)
        self.assertIn(b'Inspecting repositor', data)
        self.assertIn(b'0%', data)
        self.assertIn(b'1/2', data)  # Repository inspection precedes child discovery.
        self.assertNotIn(b'repo 1/1', data)
        self.assertIn(b'clean', data)
        for settings in (env, dict(env, DOTS_PROGRESS='never')):
            code, data = self.terminal(command + ['--json'], settings)
            self.assertEqual(code, 0, data)
            self.assertNotIn(b'\x1b', data)
            self.assertNotIn(b'Inspecting repositor', data)
            self.assertEqual(len(json.loads(data)['repositories']), 1)

    def test_config_list_progress_clears_before_global_and_app_reports(self):
        from test_config_alignment import Alignment
        fixture = Alignment()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        lib = fixture.root / 'lib/dots'
        # Give the two real phases time to appear in this small checkout,
        # retaining the renderer's normal delay and frame interval.
        with (lib / 'progress.py').open('a') as timing:
            timing.write('''
_enter_step = Work.__enter__
def enter_slow_step(self):
    work = _enter_step(self)
    time.sleep(0.7)
    return work
Work.__enter__ = enter_slow_step
''')
        env = dict(fixture.env, DOTS_PROGRESS='auto', DOTS_COLOR='never', DOTS_ICONS='never')
        commands = (
            [BASH, str(fixture.root / 'bin/dots'), 'config', 'list', 'settings', '--classic'],
            [sys.executable, '-B', str(lib / 'cli.py'), 'config', 'list', 'tmux', 'colors', 'icons', '--tree'],
        )
        for command in commands:
            with self.subTest(command=command):
                code, data = self.terminal(command, env)
                self.assertEqual(code, 0, data)
                before, heading, report = data.partition(b'Dots config\r\n')
                self.assertTrue(heading, data)
                self.assertRegex(before, rb'\[-+\] 0(?:\.0)?%')
                self.assertRegex(before, rb'\[#+-+\] 50(?:\.0)?%')
                self.assertRegex(before, rb'\r[|/\\-] \S')
                self.assertIn(b'Read tmux configuration' if 'tmux' in command else b'Read configuration', before)
                self.assertIn(b'Format configuration', before)
                self.assertRegex(before, rb'\x1b\[9999M(?:\x1b8)?$')
                self.assertNotIn(b'\x1b', report)

                self.assertEqual(self.terminal([*command, '--dry-run'], env), (0, heading + report))
                self.assertEqual(self.terminal(command, dict(env, DOTS_MENU_CAPTURE='1')), (0, heading + report))
                code, terminal_json = self.terminal([*command, '--json'], env)
                self.assertEqual(code, 0, terminal_json)
                piped = subprocess.run([*command, '--json'], env=env, cwd=fixture.home,
                                       capture_output=True, check=True, timeout=12)
                self.assertEqual(piped.stderr, b'')
                self.assertEqual(terminal_json.replace(b'\r\n', b'\n'), piped.stdout)
                self.assertIn('config', json.loads(piped.stdout))

                # A terminal on stderr alone is common when the report is piped.
                redirected = fixture.home / 'list.out'
                code, status = self.terminal([BASH, '-c', 'exec "$@" > "$HOME/list.out"', '_', *command], env)
                self.assertEqual((code, status), (0, b''))
                plain = redirected.read_bytes()
                self.assertIn(b'Dots config', plain)
                self.assertNotIn(b'\x1b', plain)

        fixture.cli('set', 'cli.progress', 'none')
        for command in commands:
            result = self.terminal(command, env)
            self.assertEqual(result[0], 0)
            self.assertNotIn(b'\x1b', result[1])
            self.assertEqual(result, self.terminal([*command, '--dry-run'], env))


if __name__ == '__main__':
    unittest.main()
