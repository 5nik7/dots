"""Check the tmux progress transport against isolated, real tmux servers."""
import os
from pathlib import Path
import shlex
import shutil
import signal
import sys
import tempfile
import time
import unittest

from progress_terminal_fixture import ProgressPane

LIB = Path(__file__).resolve().parents[1] / 'lib/dots'
OWNER = """import os, subprocess, sys, time
from pathlib import Path
import tmux_progress
p = Path(sys.argv[1])
while not (p / 'start').exists(): time.sleep(.015)
if (p / 'other').exists(): os.environ['TMUX_PANE'] = (p / 'other').read_text()
if (p / 'old').exists(): os.environ['PATH'] = str(p) + os.pathsep + os.environ['PATH']
m = tmux_progress.FloatingProgress(sys.stderr)
pipe = None
if (p / 'cli').exists():
    pipe = subprocess.Popen([sys.executable, '-B', tmux_progress.__file__, 'stream', '--rows', '1'],
                            stdin=subprocess.PIPE)
(p / 'writer').write_text(str(os.getpid()))
try:
    while not (p / 'finish').exists():
        width, height = os.get_terminal_size(2)
        row = b'\\033[35m' + b'x' * (width-1) + b'\\033[0m'
        if pipe:
            pipe.stdin.write(row + b'\\n')
            pipe.stdin.flush()
        else:
            m.draw([row, b'activity'], (width,height))
        (p / 'painted').touch()
        time.sleep(.025)
finally:
    if pipe:
        pipe.stdin.close()
        pipe.wait()
    else:
        m.close()
"""
SHELL = """import os, subprocess, sys, time
from pathlib import Path
root = Path(sys.argv[1])
os.write(2, b'Heading\\r\\n\\r\\nPART')
subprocess.run([sys.executable, '-B', '-c', sys.argv[2], str(root)])
os.write(2, b'IAL\\r\\n\\r\\nFinished\\r\\n')
time.sleep(15)
"""


@unittest.skipUnless(shutil.which('tmux'), 'tmux unavailable')
class FloatingPane(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix='dots-progress-pane-')
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        env = {k: os.environ[k] for k in ('PATH', 'LD_LIBRARY_PATH', 'LD_PRELOAD', 'LANG') if k in os.environ}
        env.update(HOME=scratch.name, TMPDIR=scratch.name, TERM='xterm-256color', PYTHONPATH=str(LIB))
        for scope in ('DATA', 'CONFIG', 'CACHE', 'STATE'):
            env['XDG_' + scope + '_HOME'] = scratch.name
        self.pane = ProgressPane(self, self.root, env, [sys.executable, '-B', '-c', SHELL,
                                                      str(self.root), OWNER], width=80, height=14)
        self.source = self.tm('display-message', '-p', '#{pane_id}')
        self.tm('set-option', '-wg', 'remain-on-exit', 'on')
        self.pane.wait_for(lambda rows: 'PART' in rows)

    def tm(self, *args):
        return self.pane.run(*args).stdout.strip()

    def wait(self, fetch):
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            value = fetch()
            if value:
                return value
            time.sleep(.025)
        self.fail('tmux progress failed to settle')

    def floats(self, window=None):
        scope = ['-t', window] if window else ['-a']
        rows = self.tm('list-panes', *scope, '-F', '#{pane_id} #{pane_floating_flag}').splitlines()
        return [row.split()[0] for row in rows if row.endswith(' 1')]

    def require_float(self):
        result = self.pane.run('list-commands', 'new-pane', check=False)
        if '-X x-position' not in result.stdout:
            self.skipTest('tmux has no floating panes')

    def start(self):
        (self.root / 'start').touch()
        self.wait((self.root / 'painted').exists)

    def finished(self):
        self.wait(lambda: 'Finished' in self.tm('capture-pane', '-p', '-t', self.source))
        self.assertEqual(self.tm('capture-pane', '-p', '-S', '-', '-t', self.source).splitlines(),
                         ['Heading', '', 'PARTIAL', '', 'Finished'])
        self.assertEqual(self.floats(), [])

    def test_scope_resize_focus_and_cleanup(self):
        self.require_float()
        other = self.tm('split-window', '-bdh', '-P', '-F', '#{pane_id}', '-t', self.source, 'sleep', '30')
        self.start()
        overlay, = self.floats()
        def matches():
            expected = self.tm('display-message', '-p', '-t', self.source,
                               '#{pane_left} #{pane_bottom} #{pane_width}').split()
            got = self.tm('display-message', '-p', '-t', overlay,
                          '#{pane_left} #{pane_bottom} #{pane_width} #{pane_height}').split()
            body = self.tm('capture-pane', '-p', '-t', overlay).splitlines()
            return got == expected + ['2'] and body == ['x' * (int(expected[-1]) - 1), 'activity']
        self.wait(matches)
        self.assertIn('\033[35m', self.tm('capture-pane', '-ep', '-t', overlay))
        self.pane.resize(40, 23)
        self.wait(matches)
        # A shrink/grow cycle between samples can leave the float clamped
        # while the source is back at its previously sampled dimensions.
        self.tm('resize-pane', '-t', overlay, '-x', '8')
        self.wait(matches)
        self.assertEqual(self.tm('display-message', '-p', '-t', self.source, '#{pane_active}'), '1')
        self.assertEqual(self.tm('capture-pane', '-p', '-t', self.source).splitlines(), ['Heading', '', 'PART'])
        self.tm('select-pane', '-t', other)
        self.tm('resize-pane', '-Z', '-t', other)
        self.wait(lambda: not self.floats())
        self.tm('resize-pane', '-Z', '-t', other)
        self.wait(self.floats)
        (self.root / 'finish').touch()
        self.finished()

    def test_death_of_writer_removes_only_its_pane(self):
        self.require_float()
        self.start()
        self.assertTrue(self.floats())
        os.kill(int((self.root / 'writer').read_text()), signal.SIGKILL)
        self.wait(lambda: not self.floats())
        self.finished()
        self.assertEqual(self.tm('list-panes', '-F', '#{pane_id}'), self.source)

    def test_float_follows_source_to_another_window(self):
        self.require_float()
        original = self.tm('display-message', '-p', '-t', self.source, '#{window_id}')
        self.tm('split-window', '-dh', '-t', self.source, 'sleep', '30')
        self.start()
        previous, = self.floats(original)
        self.tm('break-pane', '-d', '-s', self.source)
        new = self.tm('display-message', '-p', '-t', self.source, '#{window_id}')
        self.assertNotEqual(new, original)
        current, = self.wait(lambda: self.floats(new))
        self.assertNotEqual(previous, current)
        self.assertEqual(self.floats(original), [])
        self.wait(lambda: 'activity' in self.tm('capture-pane', '-p', '-t', current))
        (self.root / 'finish').touch()
        self.finished()

    def test_one_row_stream_closes_on_eof(self):
        self.require_float()
        (self.root / 'cli').touch()
        self.start()
        overlay, = self.wait(self.floats)
        self.wait(lambda: self.tm('capture-pane', '-p', '-t', overlay) == 'x' * 79)
        self.assertEqual(self.tm('display-message', '-p', '-t', overlay, '#{pane_height}'), '1')
        (self.root / 'finish').touch()
        self.finished()

    def test_inherited_wrong_pane_is_quiet(self):
        other = self.tm('split-window', '-dh', '-P', '-F', '#{pane_id}', '-t', self.source, 'sleep', '30')
        (self.root / 'other').write_text(other)
        self.start()
        self.assertFalse(self.floats())
        (self.root / 'finish').touch()
        self.finished()

    def test_unsupported_tmux_preserves_exact_output(self):
        fake = self.root / 'tmux'
        fake.write_text('#!' + shutil.which('sh') + '\nfor arg do [ "$arg" != new-pane ] || '
                        '{ echo "unknown command: new-pane" >&2; exit 1; }; done\n'
                        + 'exec ' + shlex.quote(shutil.which('tmux')) + ' "$@"\n')
        fake.chmod(0o700)
        (self.root / 'old').touch()
        self.start()
        self.assertFalse(self.floats())
        (self.root / 'finish').touch()
        self.finished()

    def test_transient_source_sample_recovers(self):
        self.require_float()
        fake = self.root / 'tmux'
        trigger = shlex.quote(str(self.root / 'fail-once'))
        fake.write_text('#!' + shutil.which('sh') + '\nmode=""\n'
                        + 'if [ -f ' + trigger + ' ]; then mode=$(cat ' + trigger + '); fi\n'
                        + 'for arg do case "$mode:$arg" in sample:*pane_tty*|move:if-shell) '
                        + 'rm -- ' + trigger + '; exit 1;; esac\ndone\n'
                        + 'exec ' + shlex.quote(shutil.which('tmux')) + ' "$@"\n')
        fake.chmod(0o700)
        (self.root / 'old').touch()
        self.start()
        previous, = self.floats()
        # Reposition with stale coordinates, keeping the same owned reader.
        (self.root / 'fail-once').write_text('move')
        self.tm('resize-pane', '-t', previous, '-x', '9')
        self.wait(lambda: not (self.root / 'fail-once').exists())
        self.wait(lambda: self.tm('display-message', '-p', '-t', previous, '#{pane_width}') == '80')
        # A transient failure to verify the source hides the float; a later
        # sample may open a new one. Neither event writes into the source.
        (self.root / 'fail-once').write_text('sample')
        self.wait(lambda: not (self.root / 'fail-once').exists())
        self.wait(lambda: any(pane != previous for pane in self.floats()))
        (self.root / 'finish').touch()
        self.finished()

    def test_failed_reader_setup_removes_retained_pane(self):
        self.require_float()
        fake = self.root / 'tmux'
        failed = self.root / 'failed-reader'
        marker = shlex.quote(str(failed))
        fake.write_text('#!' + shutil.which('sh') + '\nfor arg do\n'
                        + f'    if [ "$arg" = set-option ] && [ ! -f {marker} ]; then\n'
                        + f'        echo "$TMUX_PANE" > {marker}\n        exit 1\n    fi\ndone\n'
                        + 'exec ' + shlex.quote(shutil.which('tmux')) + ' "$@"\n')
        fake.chmod(0o700)
        (self.root / 'old').touch()
        self.start()
        abandoned = failed.read_text().strip()

        def replacement_ready():
            panes = self.floats()
            return (len(panes) == 1 and panes[0] != abandoned and
                    'activity' in self.tm('capture-pane', '-p', '-t', panes[0]))

        self.wait(replacement_ready)
        (self.root / 'finish').touch()
        self.finished()


if __name__ == '__main__':
    unittest.main()
