"""Headless test driver for the Termux APK installed on this Android device."""
import os
from pathlib import Path
import select
import shutil
import struct
import subprocess
import tempfile
import unittest


class Emulator:
    """Run the installed TerminalEmulator in a new ART VM with test-owned I/O."""

    def __init__(self, root, columns=80, rows=24):
        art = Path('/apex/com.android.art')
        pm = Path('/system/bin/pm')
        bits = struct.calcsize('P') * 8
        vm = art / 'bin' / f'dalvikvm{bits}'
        jvmti = art / ('lib64' if bits == 64 else 'lib') / 'libopenjdkjvmti.so'
        clang, javac = shutil.which('clang'), shutil.which('javac')
        if not all(p.is_file() for p in (vm, pm, jvmti)) or not clang or not javac:
            raise unittest.SkipTest('requires the installed Termux APK, Android ART/JVMTI, clang and JDK headers')
        include = Path(javac).resolve().parents[1] / 'include'
        if not (include / 'jvmti.h').is_file():
            raise unittest.SkipTest('JDK installation has no JVMTI headers')
        packages = subprocess.run([str(pm), 'path', 'com.termux'], capture_output=True,
                                  stdin=subprocess.DEVNULL, text=True, timeout=8)
        apks = [s.removeprefix('package:') for s in packages.stdout.splitlines() if s.startswith('package:')]
        if packages.returncode or not apks or not all(os.access(p, os.R_OK) for p in apks):
            raise unittest.SkipTest('the installed Termux APK is unavailable to this process')

        self.files = tempfile.TemporaryDirectory(prefix='termux-progress-', dir=root)
        work = Path(self.files.name)
        self.errors = tempfile.TemporaryFile(dir=work)
        self.process = None
        try:
            agent = work / 'emulator.so'
            subprocess.run([clang, '-std=c11', '-D_GNU_SOURCE', '-Wall', '-Wextra', '-Werror',
                            '-shared', '-fPIC', f'-I{include}', f'-I{include / "linux"}',
                            str(Path(__file__).with_name('emulator.c')), '-o', str(agent)], check=True)
            env = dict(os.environ, HOME=str(work), TMPDIR=str(work))
            # System ART uses Android's linker and boot image.
            env.pop('LD_LIBRARY_PATH', None)
            env.pop('LD_PRELOAD', None)
            cmd = [str(vm), '-Xnoimage-dex2oat', f'-Xplugin:{jvmti}', '-Xcompiler-option',
                   '--debuggable', f'-Djava.io.tmpdir={work}', f'-agentpath:{agent}',
                   '-cp', os.pathsep.join(apks), 'com.termux.terminal.TerminalEmulator']
            self.process = subprocess.Popen(cmd, env=env, cwd=work, stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE, stderr=self.errors, bufsize=0)
            if self._packet() != b'READY':
                raise RuntimeError('Termux emulator bridge returned an invalid startup response')
            self.reset(columns, rows)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        if self.process:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process.stdout.close()
            self.process = None
        self.errors.close()
        self.files.cleanup()

    def _read(self, size):
        data = bytearray()
        while len(data) < size:
            if not select.select([self.process.stdout], [], [], 12)[0]:
                raise TimeoutError('Termux emulator did not answer')
            block = self.process.stdout.read(size - len(data))
            if not block:
                code = self.process.wait(timeout=3)
                self.errors.seek(0)
                details = self.errors.read(4096).decode(errors='replace')
                if code == 77:
                    raise unittest.SkipTest(f'unsupported installed Termux API: {details}')
                raise RuntimeError(f'Termux emulator exited with status {code}: {details}')
            data.extend(block)
        return bytes(data)

    def _packet(self):
        return self._read(struct.unpack('!I', self._read(4))[0])

    def _send(self, request, payload=b''):
        data = memoryview(request.encode('ascii') + b'\n' + payload)
        while data:
            data = data[self.process.stdin.write(data):]

    def _size(self, command, columns, rows):
        if not (2 <= columns <= 4096 and 2 <= rows <= 4096):
            raise ValueError('the Termux emulator requires at least two rows and columns')
        self._send(f'{command}{columns} {rows}')
        self._packet()
        self.columns, self.rows = columns, rows

    def reset(self, columns, rows):
        self._size('N', columns, rows)

    def resize(self, columns, rows):
        self._size('R', columns, rows)

    def feed(self, wire):
        """Append PTY bytes and collect device replies for an attached client."""
        self._send(f'F{len(wire)}', wire)
        return self._packet()

    def lines(self, history=True):
        """Return right-trimmed rows, including every blank viewport row."""
        self._send(f'L{int(history)}')
        count, = struct.unpack('!I', self._packet())
        return [self._packet().decode('utf-8').rstrip(' ') for _ in range(count)]

    def styles(self, viewport_row):
        """Return (foreground, background, effects) per physical display cell."""
        if not 0 <= viewport_row < self.rows:
            raise ValueError('invalid viewport row')
        self._send(f'S{viewport_row}')
        return list(struct.iter_unpack('!III', self._packet()))
