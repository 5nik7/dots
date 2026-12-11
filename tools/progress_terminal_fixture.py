"""Observe progress and scrollback in a test-owned terminal."""
import os
import re
from contextlib import ExitStack
from pathlib import Path
import secrets
import shutil
import subprocess
import time


class ProgressPane:
    def __init__(self, case, root, env, command, *, width=80, height=12):
        self.socket = str(Path(root) / (secrets.token_hex(4) + '.sock'))
        self.env = dict(env, TMUX_TMPDIR=str(root), SHELL=shutil.which('bash'))
        self.program = shutil.which('tmux')
        case.addCleanup(self.run, 'kill-server', check=False)
        self.run('new-session', '-d', '-s', 'progress', '-x', str(width), '-y', str(height),
                 *map(str, command))

    def run(self, *args, check=True):
        return subprocess.run([self.program, '-S', self.socket, '-f', os.devnull, *args],
                              env=self.env, capture_output=True, text=True, check=check, timeout=5)

    def resize(self, width, height):
        self.run('resize-window', '-t', 'progress:0', '-x', str(width), '-y', str(height))

    def lines(self, *, join_wrapped=False):
        options = ['-J'] if join_wrapped else []
        return self.run('capture-pane', '-p', *options, '-S', '-', '-t', 'progress:0.0').stdout.splitlines()

    def require_float(self, case):
        command = self.run('list-commands', 'new-pane', check=False)
        if '-X x-position' not in command.stdout or '-Y y-position' not in command.stdout:
            case.skipTest('tmux floating panes unavailable')

    def live_lines(self):
        panes = self.run('list-panes', '-t', 'progress:0', '-F',
                         '#{pane_id} #{pane_floating_flag}').stdout.splitlines()
        for entry in panes:
            target, _, floating = entry.partition(' ')
            if floating == '1':
                # The command can finish between listing and capturing its meter.
                return self.run('capture-pane', '-p', '-t', target, check=False).stdout.splitlines()
        return []

    def wait_live(self, predicate):
        return self._wait(self.live_lines, predicate)

    def wait_for(self, predicate):
        return self._wait(self.lines, predicate)

    def _wait(self, capture, predicate):
        deadline = time.monotonic() + 8
        while True:
            lines = capture()
            if predicate(lines):
                return lines
            if time.monotonic() >= deadline:
                raise AssertionError('Unexpected terminal including scrollback:\n' + '\n'.join(lines))
            time.sleep(.04)

    def close(self):
        self.run('kill-server', check=False)


class EmulatedCommand:
    """Run a real command in a private PTY and display its bytes on the test emulator."""

    def __init__(self, screen, command, cwd, env, columns, rows):
        self.screen = screen
        with ExitStack() as resources:
            master, slave = os.openpty()
            self.master = master
            resources.callback(os.close, master)
            with os.fdopen(slave, 'rb', buffering=0) as tty:
                self.screen.reset(columns, rows)
                self.resize(columns, rows)
                self.child = subprocess.Popen(command, stdin=tty, stdout=tty, stderr=tty,
                                              env=env, cwd=cwd, start_new_session=True)
            resources.callback(self.stop)
            self.cleanup = resources.pop_all()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cleanup.close()

    def stop(self):
        import signal
        if self.child.poll() is None:
            try:
                os.killpg(self.child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        self.child.wait()

    def resize(self, columns, rows):
        import fcntl
        import struct
        import termios
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack('HHHH', rows, columns, 0, 0))
        self.screen.resize(columns, rows)

    def read(self):
        import errno
        import select
        if not select.select([self.master], [], [], 5)[0]:
            raise AssertionError(f'no terminal output: {self.screen.lines()}')
        try:
            return os.read(self.master, 65536)
        except OSError as error:
            if error.errno != errno.EIO:
                raise
            return b''

    def wait_for(self, matches):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            rows = self.screen.lines(history=False)
            if matches(rows):
                return rows
            wire = self.read()
            if not wire:
                break
            self.screen.feed(wire)
        raise AssertionError(self.screen.lines())

    def rotate_during_frame(self, columns, rows):
        # Wait for a fresh frame even when a PTY read split the control sequence.
        marker = b'\r\x1b[A\x1b[9999M'
        pending = bytearray()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            wire = self.read()
            if not wire:
                break
            pending.extend(wire)
            start = pending.find(marker)
            if start >= 0:
                cut = start + 4  # Termux processes the cursor-up before the resize.
                self.screen.feed(pending[:cut])
                self.resize(columns, rows)
                self.screen.feed(pending[cut:])
                return
        raise AssertionError('no live frame before rotation')

    def finish(self):
        while wire := self.read():
            self.screen.feed(wire)
        return self.child.wait(timeout=5)


# Decode just the addressed glyphs for PTY tests that inspect activity labels.
# The installed-emulator tests independently check the actual cells and styles.
_SGR = rb'\x1b\[[0-9;]*m'
_COLUMN = rb'\x1b\[[0-9]+G(?:\x1b\[1?D)?'
_STYLES = rb'(?:' + _SGR + rb')*'
_ROW = re.compile(rb'(?:' + _STYLES + _COLUMN + _STYLES + rb'[^\r\n\x1b]+)+' + _STYLES)
_TOKEN = re.compile(rb'(' + _SGR + rb')|\x1b\[([0-9]+)G(\x1b\[1?D)?|([^\x1b\r\n]+)')


def visible_rows(data):
    """Read the addressed cells in column order, leaving other output untouched."""
    def restore(row):
        cells = {}
        column = 1
        style = b''
        for part in _TOKEN.finditer(row[0]):
            if part[1]:
                style = b'' if part[1] in (b'\x1b[0m', b'\x1b[m') else part[1]
            elif part[2]:
                column = int(part[2]) - bool(part[3])
            else:
                cells[column] = (style, part[4])
        result = bytearray()
        previous = b''
        for column in sorted(cells):
            style, group = cells[column]
            if style != previous:
                if previous:
                    result.extend(b'\x1b[0m')
                result.extend(style)
                previous = style
            result.extend(group)
        if previous:
            result.extend(b'\x1b[0m')
        return bytes(result) + b'\r'  # Separate a painted row from the restored cursor.
    return _ROW.sub(restore, data)
