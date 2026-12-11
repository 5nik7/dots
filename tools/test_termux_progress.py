#!/usr/bin/env python3
"""Replay production progress bytes and resizes in the locally installed Termux APK."""
import io
import os
from fractions import Fraction
from pathlib import Path
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from progress_terminal_fixture import ProgressPane
from termux_progress import Emulator

PROJECT = Path(__file__).resolve().parents[1]
LIB = PROJECT / 'lib/dots'
sys.path.insert(0, str(LIB))
from progress import Progress
from progress_preferences import Appearance

HEADINGS = [f'Keep {n:02d}' for n in range(28)] + ['Upgrade packages']
BODY = ('\r\n'.join(HEADINGS) + '\r\n').encode()


def python_frames(width, height, *, wide=False):
    meter = Progress('apt', marker_style='36', label_style='37')
    meter.appearance = Appearance()
    meter.appearance.colors.update(filled='32', empty='33', surround='35', percentage='34')
    meter.mode = 'both'
    meter.show_tenths = True
    meter.step_hint = ('manager', 1, 1)
    meter.credit(Fraction(59, 1000))
    label = 'Downloading' if not wide else 'Downloading 界e\u0301 ' * 12
    meter.update_spans([('apt', '31'), (' · ', '37'), (label, '38;2;91;147;205')])
    size = os.terminal_size((width, height))
    result = []
    for frame in (0, 1):
        meter.stream = io.StringIO()
        meter._paint_frame(frame, size, True, True)
        result.append(meter.stream.getvalue().encode())
    meter.stream = io.StringIO()
    meter._clear(size)
    return (*result, meter.stream.getvalue().encode())


def shell_frames(shell, env, width, height):
    # Drive the same row writer and frame lifecycle as progress.bash and
    # common.sh. Returning NUL-separated byte streams keeps the SGR intact.
    script = r"""
source "$1/progress_render.bash"
typeset -A _dpr_symbols _dpr_colors _DOTS_STYLE_COLORS
_DOTS_STYLE_COLORS[progress.filled]=32
_DOTS_STYLE_COLORS[progress.empty]=33
_DOTS_STYLE_COLORS[progress.surround]=35
_DOTS_STYLE_COLORS[progress.percentage]=34
_dpr_drawn=0 _dpr_live=1 _dpr_width=$((COLUMNS-1)) _dpr_height=$LINES
_dots_progress_init 1 1
for frame in 0 1; do
    _dots_progress_rows "$_dpr_width" both "$frame" '⠋' 59000 1 4 1 1 'Downloading'
    _dots_progress_footer
    printf '\0' >&2
done
_dots_progress_clear_footer
"""
    proc = subprocess.run([shell, '-c', script, shell, str(LIB)], stdin=subprocess.DEVNULL,
                          env=dict(env, COLUMNS=str(width), LINES=str(height)), capture_output=True,
                          check=True, timeout=5)
    return proc.stderr.split(b'\0')


def git_frames(env, width, height):
    import pty
    import termios
    plugin = PROJECT / 'plugins/git-it'
    if not (plugin / 'lib/progress.bash').is_file():
        raise unittest.SkipTest('standalone git-it is not checked out')
    script = r"""
source "$1/lib/core.bash"
source "$1/lib/progress.bash"
JSON=0 COLOR=always
colors
ui_prepare
UI_COLORS[progress.filled]=32 UI_COLORS[progress.empty]=33
UI_COLORS[progress.surround]=35 UI_COLORS[progress.percentage]=34
progress_start 'Downloading' 1 4
IFS= read -r -t 12 _
progress_stop
"""
    master, slave = pty.openpty()
    try:
        termios.tcsetwinsize(slave, (height, width))
        with subprocess.Popen(['bash', '--noprofile', '--norc', '-c', script, 'bash', str(plugin)],
                              stdout=slave, stderr=slave, stdin=subprocess.PIPE, env=env) as child:
            data = bytearray()
            stopping = False
            deadline = time.monotonic() + 12
            while child.poll() is None or select.select([master], [], [], 0)[0]:
                if time.monotonic() > deadline:
                    child.kill()
                    raise TimeoutError('git-it progress fixture did not finish')
                if select.select([master], [], [], .04)[0]:
                    data.extend(os.read(master, 65536))
                    # At the third header, two full paints have arrived. Stop
                    # on observed output even when the phone is heavily loaded.
                    if not stopping and data.count(b'\r\x1b[A\x1b[9999M\x1bD') >= 3:
                        child.stdin.write(b'\n')
                        child.stdin.flush()
                        stopping = True
            if child.returncode:
                raise AssertionError(data.decode(errors='replace'))
    finally:
        os.close(slave)
        os.close(master)
    # Keep actual first and later frames distinct, including the one-time
    # reservation and the worker's complete EXIT cleanup.
    pinned = b'\x1b[9999B' if b'\x1b[9999M\x1bD\x1b[9999B' in data else b''
    marker = b'\r\x1b[A\x1b[9999M\x1bD' + pinned + b'\r'
    rows = bytes(data).split(marker)
    if len(rows) < 3:
        raise AssertionError(f'expected multiple git-it frames, received {data!r}')
    clear = b'\r\x1b[A\x1b[9999M'
    if not rows[-1].endswith(clear):
        raise AssertionError('git-it worker left its footer visible')
    return rows[0] + marker + rows[1], marker + rows[2].removesuffix(clear), clear


def play_attached(root, steps, renderer):
    """Play test-controlled production frames in the real tmux pane process."""
    import tty
    tty.setraw(0)
    (root / 'ready').touch()
    def emit(raw):
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
    for n in range(steps + 1):
        os.read(0, 1)
        if 0 < n < steps:
            # Wait for the parent to resize the client between two pieces of
            # the previous frame. Include cuts inside CSI and multi-byte text.
            cut = (4, len(frame)//2, 8, len(frame)-1)[(n-1) % 4]
            emit(frame[:cut])
            (root/f'{n}.partial').touch()
            os.read(0, 1)
            emit(frame[cut:])
        if n == steps:
            emit(stop + b'Finished\r\n')
        else:
            # tmux can report the new pane width to a control client before
            # the child sees TIOCGWINSZ. Await the next fresh sample after
            # explicitly exercising the stale in-flight frame above.
            expected = tuple(map(int, (root/f'{n}.size').read_text().split()))
            deadline = time.monotonic() + 5
            while (size := os.get_terminal_size(1)) != expected:
                if time.monotonic() > deadline:
                    raise RuntimeError(f'pane geometry remained {size}, expected {expected}')
                time.sleep(.01)
            if renderer == 'git-it':
                start, frame, stop = git_frames(os.environ, *size)
            else:
                start, frame, stop = python_frames(*size, wide=True)
            emit(BODY + start if n == 0 else frame)
        (root/f'{n}.sent').touch()
    os.read(0, 1)


class OnDeviceProgress(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix='dots-art-progress-')
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.emu = Emulator(self.root)
        self.addCleanup(self.emu.close)
        environment = patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        for key in ('TMUX', 'TMUX_PANE'):
            os.environ.pop(key, None)
        self.env = {key: os.environ[key] for key in ('PATH', 'PREFIX', 'TERMUX__PREFIX',
                    'TERMUX_VERSION', 'LD_PRELOAD', 'LD_LIBRARY_PATH') if key in os.environ}
        self.env.update(HOME=str(self.root), TMPDIR=str(self.root), TERM='xterm-256color',
                        LANG='C.UTF-8', DOTS_PROGRESS='both', DOTS_COLOR='always', DOTS_ICONS='always')
        for name in ('CONFIG', 'DATA', 'STATE', 'CACHE'):
            self.env[f'XDG_{name}_HOME'] = str(self.root / name.lower())

    def nonblank(self):
        return [line for line in self.emu.lines() if line]

    def verify(self, render, name):
        cache = {}
        def frames(size):
            if size not in cache:
                cache[size] = render(*size)
            return cache[size]
        for before, after in (((136, 16), (133, 16)), ((120, 9), (40, 24)),
                              ((40, 24), (120, 9)), ((80, 24), (80, 10))):
            start, old, _ = frames(before)
            _, fresh, stop = frames(after)
            # Establish exact text and colors independently at the new size.
            self.emu.reset(*after)
            self.emu.feed(BODY + frames(after)[0] + fresh)
            visible = self.nonblank()
            self.assertEqual(visible[:len(HEADINGS)], HEADINGS)
            active = visible[len(HEADINGS):]
            self.assertEqual(len(active), 1 if name == 'git-it' else 2)
            bar = active[0]
            self.assertEqual(len(bar), after[0] - 1)
            self.assertIn('Downloading', active[-1])
            viewport = self.emu.lines(history=False)
            stored = self.emu.styles(viewport.index(bar))
            check_cells = [(0, bar.index(char), index) for char, index in
                           (('[', 5), ('━', 2), ('-', 3), (']', 5), ('%', 4))]
            for _, col, index in check_cells:
                self.assertEqual(stored[col][0], index, (name, col, bar))
            if name.startswith('python'):
                self.assertTrue(bar.endswith('5.9%'), bar)
                activity = active[-1]
                self.assertIn('1/1 · apt · Downloading', activity)
                styles = self.emu.styles(viewport.index(activity))
                self.assertEqual(styles[activity.index('apt')][0], 1)
                self.assertEqual(styles[activity.index('Downloading')][0], 0xff5b93cd)
                check_cells += [(1, activity.index('apt'), 1),
                                (1, activity.index('Downloading'), 0xff5b93cd)]
                if name == 'python-wide':
                    self.assertIn('界e\u0301', activity)

            # A footer which starts after partial output (including the exact
            # right margin) must preserve every character through teardown.
            for partial in (b'KEEPME', b'P' * before[0]):
                self.emu.reset(*before)
                middle = len(old) // 2
                self.emu.feed(partial + start + old[:middle])
                self.emu.resize(*after)
                self.emu.feed(old[middle:] + fresh + stop + b'Finished\r\n')
                lines = self.nonblank()
                self.assertEqual(lines[-1], 'Finished')
                self.assertEqual(''.join(lines[:-1]), partial.decode())
            # Resize inside a control sequence, a UTF-8 glyph, and at both
            # ends and interior of a paint. The final snapshot includes history.
            glyph = '━'.encode()
            cuts = {0, 1, 4, 8, 10, len(old)//3, len(old)//2, len(old)-1, len(old)}
            if glyph in old:
                cuts.add(old.index(glyph)+1)
            samples = [(start, cut, old) for cut in sorted(cuts)]
            # Also rotate while reserving space for the very first frame.
            samples += [(b'', cut, start) for cut in (0, 1, 2, 3, 4, 6)]
            for prior, cut, interrupted in samples:
                with self.subTest(renderer=name, before=before, after=after, cut=cut, first=not prior):
                    self.emu.reset(*before)
                    self.emu.feed(BODY + prior + interrupted[:cut])
                    self.emu.resize(*after)
                    self.emu.feed(interrupted[cut:] + fresh)
                    self.assertEqual(self.nonblank(), HEADINGS + active)
                    screen = self.emu.lines(history=False)
                    styles = [self.emu.styles(screen.index(row)) for row in active]
                    self.assertEqual([styles[row][col][0] for row,col,fg in check_cells],
                                     [fg for row,col,fg in check_cells])
                    self.emu.feed(stop + b'  apt         complete\r\n')
                    self.assertEqual(self.nonblank(), HEADINGS + ['  apt         complete'])

    def test_python_package_status_and_wide_activity(self):
        for wide in (False, True):
            self.verify(lambda w,h: python_frames(w,h,wide=wide), 'python-wide' if wide else 'python')

    def test_bash_and_zsh_owned_rows(self):
        for shell in ('bash', 'zsh'):
            if executable := shutil.which(shell):
                self.verify(lambda w,h: shell_frames(executable, self.env, w, h), shell)

    def test_standalone_git_it(self):
        self.verify(lambda w,h: git_frames(self.env, w, h), 'git-it')

    def test_standalone_follows_generic_terminal_bottom(self):
        generic = dict(self.env)
        for key in ('PREFIX', 'TERMUX__PREFIX', 'TERMUX_VERSION', 'TMUX', 'TMUX_PANE'):
            generic.pop(key, None)
        start, _, stop = git_frames(generic, 80, 12)
        self.emu.reset(80, 12)
        self.emu.feed(b'Report\r\n' + start)
        viewport = self.emu.lines(history=False)
        self.assertEqual(viewport[0], 'Report')
        self.assertTrue(viewport[-1].endswith('1/4 25%'))
        self.emu.feed(stop + b'Finished\r\n')
        self.assertEqual(self.nonblank(), ['Report', 'Finished'])

    def test_standalone_teardown_preserves_prior_text_at_two_rows(self):
        plugin = PROJECT / 'plugins/git-it'
        start, _, _ = git_frames(self.env, 80, 12)
        # The installed Termux core accepts a minimum height of two.
        rows = 2
        self.emu.reset(80, 12)
        self.emu.feed(BODY + start)
        self.emu.resize(40, rows)
        # Shutdown samples the new geometry even when there was no
        # intervening animation tick. An upward erase would reach a result.
        proc = subprocess.run(['bash', '-c', 'source "$1/lib/progress.bash"; '
                               'PROGRESS_DRAWN=1; progress_clear_footer', 'bash', str(plugin)],
                              capture_output=True, env=dict(self.env, LINES=str(rows)), check=True)
        self.emu.feed(proc.stderr + b'Finished\r\n')
        surviving = self.nonblank()
        self.assertEqual(surviving[:len(HEADINGS)], HEADINGS)
        self.assertEqual(surviving[-1], 'Finished')

    @unittest.skipUnless(shutil.which('tmux'), 'private tmux client required')
    def test_attached_tmux_client_round_trips_through_installed_emulator(self):
        self.replay_attached('python')

    @unittest.skipUnless(shutil.which('tmux'), 'private tmux client required')
    def test_attached_git_it_client_round_trips_through_installed_emulator(self):
        if not (PROJECT / 'plugins/git-it/lib/progress.bash').is_file():
            self.skipTest('standalone git-it is not checked out')
        self.replay_attached('git-it')

    def replay_attached(self, renderer):
        import pty
        import termios
        sizes = ((40, 24), (120, 24), (40, 24), (120, 9), (80, 18), (40, 22), (133, 16))
        player = 'from test_termux_progress import play_attached; import sys; from pathlib import Path; ' \
                 'play_attached(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3])'
        env = dict(self.env, PYTHONPATH=str(Path(__file__).parent))
        pane = ProgressPane(self, self.root, env, [sys.executable, '-B', '-c', player, str(self.root),
                            str(len(sizes)), renderer], width=sizes[0][0], height=sizes[0][1])
        pane.run('set-option', '-g', 'status', 'off')
        self.emu.reset(*sizes[0])
        client, master = pty.fork()
        if not client:
            termios.tcsetwinsize(0, sizes[0][::-1])
            os.execve(pane.program, [pane.program, '-S', pane.socket, '-f', os.devnull,
                                     'attach-session', '-t', 'progress'], pane.env)
        replies = []
        def pump():
            if select.select([master], [], [], .03)[0]:
                output = os.read(master, 65536)
                if not output:
                    self.fail('tmux client exited during the test')
                response = self.emu.feed(output)
                if response:
                    replies.append(response)
                    os.write(master, response)

        def wait(check):
            deadline = time.monotonic() + 6
            while not check():
                if time.monotonic() >= deadline:
                    viewport = self.emu.lines(history=False)
                    server = pane.run('capture-pane', '-p', '-t', 'progress:0.0').stdout.splitlines()
                    sampled = {p.stem: p.read_text() for p in self.root.glob('*.size')}
                    self.fail(f'tmux did not settle. Requested {sampled}. Client {viewport!r}. Pane {server!r}')
                pump()

        try:
            wait(lambda: (self.root/'ready').exists() and bool(replies))
            for n, (cols, rows) in enumerate((*sizes, sizes[-1])):
                if 0 < n < len(sizes):
                    os.write(master, b'x')
                    wait(lambda: (self.root/f'{n}.partial').exists())
                    pump()
                (self.root/f'{n}.size').write_text(f'{cols} {rows}')
                termios.tcsetwinsize(master, (rows, cols))
                self.emu.resize(cols, rows)
                wait(lambda: pane.run('display-message', '-p', '-t', 'progress:0.0',
                     '#{pane_width}x#{pane_height}').stdout.strip() == f'{cols}x{rows}')
                os.write(master, b'x')
                wait(lambda: (self.root/f'{n}.sent').exists())
                seen = '25%' if renderer == 'git-it' else '5.9%'
                if n == len(sizes):
                    seen = 'Finished'
                def consistent():
                    server = pane.run('capture-pane', '-p', '-t', 'progress:0.0').stdout.splitlines()
                    viewport = self.emu.lines(history=False)
                    return any(seen in line for line in viewport) and viewport == server
                wait(consistent)
                complete = [line for line in pane.lines() if line]
                if n == len(sizes):
                    self.assertEqual(complete, HEADINGS + ['Finished'])
                elif renderer == 'git-it':
                    self.assertEqual(complete[:-1], HEADINGS)
                    bar = self.emu.lines(history=False)[-1]
                    self.assertTrue(bar.endswith('1/4 25%'), bar)
                    styles = self.emu.styles(rows - 1)
                    self.assertEqual(styles[bar.index('[')][0], 5)
                    self.assertEqual(styles[bar.index('%')][0], 4)
                else:
                    self.assertEqual(complete[:-2], HEADINGS)
                    # Progress under tmux belongs to the physical bottom.
                    self.assertEqual(self.emu.lines(history=False)[-2:], complete[-2:])
                    self.assertTrue(complete[-2].endswith('5.9%'))
                    self.assertIn('1/1 · apt · Downloading', complete[-1])
                    top = self.emu.styles(rows - 2)
                    bottom = self.emu.styles(rows - 1)
                    self.assertEqual(top[0][0], 5)
                    self.assertEqual(top[complete[-2].index('%')][0], 4)
                    self.assertEqual(bottom[complete[-1].index('apt')][0], 1)
            self.assertTrue(replies, 'no device replies were returned to the tmux client')
        finally:
            os.close(master)
            try:
                os.kill(client, signal.SIGTERM)
            except ProcessLookupError:
                pass
            os.waitpid(client, 0)


if __name__ == '__main__':
    unittest.main()
