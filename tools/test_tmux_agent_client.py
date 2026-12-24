#!/usr/bin/env python3
"""Exercise the two-edge client on private tmux servers with synthetic rows."""
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import select
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
TMUX = shutil.which('tmux')
BASH = shutil.which('bash')


@unittest.skipUnless(TMUX and BASH and Path('/proc/self/stat').exists(), 'needs tmux and Linux PTYs')
class AgentClientTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='db-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / 'repo ü'
        self.lib = self.repo / 'config/tmux'
        self.lib.mkdir(parents=True)
        for name in ('agent-client.py', 'agent_client_identity.py', 'status_styles.py', 'termux-status.py'):
            shutil.copyfile(ROOT / 'config/tmux' / name, self.lib / name)
        self.env = {k: os.environ[k] for k in ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'PREFIX') if k in os.environ}
        tools = self.root / 'bin'
        tools.mkdir()
        for name in ('tmux', 'bash', 'cat', 'sleep'):
            (tools / name).symlink_to(shutil.which(name))
        self.env.update(HOME=str(self.root), PATH=str(tools), SHELL=BASH, TERM='xterm-256color',
                        TMPDIR=str(self.root), TMUX_TMPDIR=str(self.root), LANG='C.UTF-8')
        for key in ('CONFIG', 'CACHE', 'STATE', 'DATA'):
            self.env[f'XDG_{key}_HOME'] = str(self.root / key.lower())
        self.socket = self.root / 'work'
        self.rows = self.root / 'rows'
        self.rows.write_text('both')
        (self.lib / 'agent_rows.py').write_text("""\
from pathlib import Path
class PlanWatch:
    def __init__(self):
        self.targets = []
def client_rows(socket, session, width, watch=None):
    mode = (Path.home() / 'rows').read_text()
    if mode == 'broken':
        raise RuntimeError('fixture provider unavailable')
    focus = f"#[default]#[fg=#ff0000,bold]AI {session} {width} ##{{pane_id}} 50% x'y"
    other = "##(echo unsafe > marker) summary"
    return (focus if mode in ('both', 'current') else '',
            other if mode in ('both', 'sessions') else '')
""")
        self.addCleanup(self.close)
        self.tm('new-session', '-d', '-s', 'work', '-x', '80', '-y', '24', 'cat')
        self.tm('set', '-g', 'status-position', 'top', ';', 'set', '-g', 'status', '3',
                ';', 'set', '-g', 'status-format[0]', 'CLOCK',
                ';', 'set', '-g', 'status-format[1]', '#[range=window|0]FIRST #[range=window|1]SECOND#[norange]',
                ';', 'set', '-g', 'status-format[2]', 'GIT',
                ';', 'set', '-g', 'mouse', 'on',
                ';', 'set', '-g', 'prefix', 'C-Space', ';', 'set', '-g', 'prefix2', 'C-b')

    def tm(self, *args, screen=False, check=True):
        socket = self.root / 'view' if screen else self.socket
        return subprocess.run([TMUX, '-S', socket, '-f', '/dev/null', *args], env=self.env, cwd=self.root,
                              text=True, capture_output=True, timeout=4, check=check).stdout.rstrip('\n')

    def tm_bytes(self, socket, *args):
        # Clipboard comparisons must preserve line endings, including a final newline.
        return subprocess.check_output([TMUX, '-N', '-S', socket, *args], env=self.env, cwd=self.root, timeout=4)

    def close(self):
        self.tm('kill-server', check=False)
        self.tm('kill-server', screen=True, check=False)
        for private in self.root.glob('dots-ai-*/s'):
            subprocess.run([TMUX, '-N', '-S', private, 'kill-server'], env=self.env, cwd=self.root,
                           capture_output=True, timeout=4)

    def wait(self, check):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            if check():
                return
            time.sleep(.06)
        self.fail('Timed out waiting for private client. ' + self.tm('capture-pane', '-p', screen=True, check=False))

    def screen(self):
        return self.tm('capture-pane', '-p', '-t', 'view:', screen=True).split('\n')

    def client(self):
        return self.tm('list-clients', '-F', '#{client_pid} #{client_tty} #{client_width} #{client_height}')

    def start(self, *, explicit=True):
        # The real launcher collects stdout through a pipe, including [exited].
        runner = self.root / 'runner.py'
        runner.write_text("""\
import subprocess, sys
from pathlib import Path
p = subprocess.Popen(sys.argv[1:], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
Path('pid').write_text(str(p.pid))
out, err = p.communicate()
Path('out').write_bytes(out)
Path('err').write_bytes(err)
Path('rc').write_text(str(p.returncode))
""")
        command = [sys.executable, '-B', str(self.lib / 'agent-client.py'), TMUX]
        if explicit:
            command += ['-u', '-N', '-S', str(self.socket)]
        else:
            # Stand in for the default server without ever querying a real default socket.
            stub = self.root / 'named-tmux'
            stub.write_text(f'#!{BASH}\nexec "{TMUX}" -S "{self.socket}" "$@"\n')
            stub.chmod(0o700)
            command[-1] = str(stub)
        self.tm('new-session', '-d', '-s', 'view', '-x', '80', '-y', '24',
                BASH, '--noprofile', '--norc', '-c', 'unset TMUX TMUX_PANE; "$@"; sleep 90', 'fixture',
                sys.executable, '-B', str(runner), *command, 'attach-session', '-t', '$0', screen=True)
        self.tm('set', '-g', 'status', 'off', screen=True)
        self.wait(lambda: self.client() and self.screen()[0] == 'CLOCK')
        return self.client().split()[:2]

    def done(self, status, output):
        self.wait(lambda: (self.root / 'rc').exists())
        self.assertEqual((self.root / 'err').read_bytes(), b'')
        self.assertEqual((self.root / 'out').read_bytes(), output)
        self.assertEqual(int((self.root / 'rc').read_text()), status)
        self.assertFalse(list(self.root.glob('dots-ai-*')))
        self.assertFalse(list(self.root.glob('cache/dots/tmux/agent-clients/*.json')))

    @contextmanager
    def terminal(self, width, term, wrapped):
        # Capture the final terminal stream. An extra tmux server can consume OSC 52.
        import termios
        command = [TMUX, '-u', '-N', '-S', self.socket, 'attach-session', '-t', 'work']
        if wrapped:
            command = [sys.executable, '-B', self.lib / 'agent-client.py', *command]
        master, slave = os.openpty()
        try:
            termios.tcsetwinsize(slave, (23, width))
            process = subprocess.Popen(command, cwd=self.root, env=dict(self.env, TERM=term),
                                       stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
            try:
                self.wait(lambda: self.client().endswith(f' {width} {21 if wrapped else 23}'))
                yield master
                os.write(master, b'\x02d')
                self.assertEqual(process.wait(timeout=8), 0)
                self.assertFalse(self.client())
                self.assertFalse(list(self.root.glob('dots-ai-*')))
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=3)
        finally:
            os.close(slave)
            os.close(master)

    def clipboard_requests(self, fd, marker):
        output = bytearray()
        deadline = time.monotonic() + 8
        while marker not in output:
            if time.monotonic() >= deadline:
                self.fail(f'Missing terminal marker {marker!r}: {output[-400:]!r}')
            if select.select([fd], [], [], .1)[0]:
                output.extend(os.read(fd, 65536))
        payloads = re.findall(rb'\x1b\]52;[^;]*;([^\x07\x1b]*)(?:\x07|\x1b\\)', output)
        return [base64.b64decode(data, validate=True) for data in payloads if data != b'?']

    def test_visual_yank(self):
        # Only load the shipped copy settings, never the live config or its hooks.
        for line in (ROOT / 'config/tmux/tmux.conf').read_text().splitlines():
            if line.startswith(('bind -N "Begin selection"', 'bind -N "Copy selection"',
                                'setw -g mode-keys', 'set -g set-clipboard', 'set -as terminal-features')):
                self.tm(*shlex.split(line))
        first = "café $(echo literal) '#'"
        multiline = (first + '\nYANK').encode()
        cases = [(False, 50, 'xterm-256color')]
        cases.extend((True, width, 'xterm-256color') for width in (50, 40, 80, 120))
        cases.append((True, 50, 'linux'))  # The Linux console has no Ms clipboard capability.
        for wrapped, width, term in cases:
            with self.subTest(wrapped=wrapped, width=width, term=term):
                self.tm('respawn-pane', '-k', BASH, '--noprofile', '--norc', '-c',
                        'printf "%s\\nYANK" "$1"; exec cat', 'fixture', first)
                with self.terminal(width, term, wrapped) as fd:
                    self.assertEqual(self.clipboard_requests(fd, b'YANK'), [])
                    before = self.tm('list-buffers', '-F', '#{buffer_name}').splitlines()
                    for keys, action, marker, expected in (
                            (b'k0vjlll', b'y', b'ONE', multiline),
                            (b'0vl', b'q', b'TWO', multiline),
                            (b'0vlll', b'y', b'THREE', b'YANK')):
                        os.write(fd, b'\x02[' + keys)
                        self.wait(lambda: self.tm('display', '-p', '#{selection_present}') == '1')
                        # Wait for the pane to echo the marker after copy mode exits.
                        os.write(fd, action + marker)
                        requests = self.clipboard_requests(fd, marker)
                        self.assertEqual(self.tm('display', '-p', '#{pane_in_mode}'), '0')
                        self.assertEqual(self.tm_bytes(self.socket, 'save-buffer', '-'), expected)
                        self.assertEqual(requests, [expected] if action == b'y' and term != 'linux' else [])
                    after = self.tm('list-buffers', '-F', '#{buffer_name}').splitlines()
                    self.assertEqual(after[2:], before)
                    self.assertEqual(self.tm_bytes(self.socket, 'save-buffer', '-b', after[1], '-'), multiline)
                    os.write(fd, b'\x02]')
                    self.wait(lambda: 'THREEYANK' in self.tm('capture-pane', '-p'))
                    if wrapped:
                        display, = self.root.glob('dots-ai-*/s')
                        self.assertEqual(self.tm_bytes(display, 'list-buffers', '-F', '#{buffer_size}'), b'4\n')
                        self.assertEqual(self.tm_bytes(display, 'save-buffer', '-'), b'YANK')
                        self.assertIn(self.tm_bytes(display, 'show', '-sqv', 'get-clipboard'), (b'', b'off\n'))

    def test_pty_rows_resize_focus_copy_mode_mouse_and_detach(self):
        self.tm('split-window', '-dh', 'cat')
        self.tm('new-window', '-d', '-n', 'two', 'cat')
        before = self.tm('list-panes', '-F', '#{pane_id} #{pane_pid} #{pane_tty} #{pane_active}')
        pid, tty = self.start()
        marker = '@dots-agent-client-' + pid
        for width in (40, 80, 120):
            self.tm('resize-window', '-x', str(width), '-y', '24', screen=True)
            self.wait(lambda: self.client().endswith(f' {width} 22')
                      and self.screen()[-2:] == [f"AI $0 {width} #{{pane_id}} 50% x'y", '#(echo unsafe > marker) summary'])
            self.assertEqual(self.screen()[:3], ['CLOCK', 'FIRST SECOND', 'GIT'])
            self.assertEqual(self.tm('show', '-gqv', marker), tty)
            self.assertEqual(self.tm('list-panes', '-F', '#{pane_id} #{pane_pid} #{pane_tty} #{pane_active}'), before)
        self.assertFalse((self.root / 'marker').exists())
        self.tm('send-keys', '-l', 'hello', screen=True)
        self.tm('send-keys', 'Enter', 'C-Space', 'z', screen=True)
        self.wait(lambda: 'hello' in self.tm('capture-pane', '-p')
                  and self.tm('display', '-p', '#{window_zoomed_flag}') == '1')
        self.tm('send-keys', 'C-b', '[', screen=True)
        self.wait(lambda: self.tm('display', '-p', '#{pane_in_mode}') == '1')
        self.rows.write_text('sessions')
        self.wait(lambda: self.client().endswith(' 120 23') and self.screen()[-1].endswith('summary'))
        self.assertEqual(self.tm('display', '-p', '#{window_zoomed_flag} #{pane_in_mode}'), '1 1')
        self.tm('send-keys', 'q', 'C-b', 'z', screen=True)
        self.wait(lambda: self.tm('display', '-p', '#{window_zoomed_flag} #{pane_in_mode}') == '0 0')
        self.tm('send-keys', '-l', '\033[<0;8;2M\033[<0;8;2m', screen=True)
        self.wait(lambda: self.tm('display', '-p', '#{window_index}') == '1')
        self.rows.write_text('hidden')
        self.wait(lambda: self.client().endswith(' 120 24') and not self.tm('show', '-gqv', marker))
        self.tm('send-keys', 'C-b', 'd', screen=True)
        self.done(0, b'[detached (from session work)]\n')
        self.assertFalse(self.client())

    def test_default_attach_original_tty_stale_mapping_and_normal_exit(self):
        pid, tty = self.start(explicit=False)
        self.wait(lambda: self.client().endswith(' 80 22'))
        physical = self.tm('display', '-p', '#{pane_tty}', screen=True)
        self.assertNotEqual(tty, physical)
        # Use a fake Termux tab list and reader dependencies in the copied checkout.
        (self.lib / 'style_preferences.py').write_text('glyph = None\n')
        (self.lib / 'codex_attention.py').write_text('')
        shutil.copyfile(ROOT / 'lib/dots/harness_indicators.py', self.lib / 'harness_indicators.py')
        script = self.repo / 'profiles/termux/bin/termux-sessions'
        script.parent.mkdir(parents=True)
        snapshot = {'count': 1, 'sessions': [{'tty': physical.removeprefix('/dev/'), 'pid': 123}]}
        script.write_text(f'print({json.dumps(snapshot)!r})\n')

        def highlighted(socket, client_pid):
            result = subprocess.run([sys.executable, '-B', self.lib / 'termux-status.py',
                                     f'--tty={tty}', f'--client-pid={client_pid}', f'--socket={socket}',
                                     'black', 'blue', 'green', 'white'], env=self.env, cwd=self.root,
                                    check=True, capture_output=True, text=True, timeout=5)
            return 'list=focus' in result.stdout

        self.assertTrue(highlighted(self.socket, pid))
        self.assertFalse(highlighted(self.root / 'view', pid))
        self.assertFalse(highlighted(self.socket, 0))
        record = self.root / 'cache/dots/tmux/agent-clients' / f'{pid}.json'
        self.assertEqual(record.stat().st_mode & 0o777, 0o600)
        data = json.loads(record.read_text())
        data['client'][2] += 1
        record.write_text(json.dumps(data))
        self.assertFalse(highlighted(self.socket, pid))
        self.tm('kill-session', '-t', 'work')
        self.done(0, b'[exited]\n')

    def test_interrupt_keeps_workspace_and_unsets_marker(self):
        pid, tty = self.start()
        self.wait(lambda: self.tm('show', '-gqv', '@dots-agent-client-' + pid) == tty)
        os.kill(int((self.root / 'pid').read_text()), signal.SIGTERM)
        self.done(143, b'')
        self.wait(lambda: not self.client())
        self.assertFalse(self.tm('show', '-gqv', '@dots-agent-client-' + pid))
        self.assertEqual(self.tm('display', '-p', '#{window_panes}'), '1')

    def test_two_clients_switch_sessions_and_hide_stale_or_unfitting_rows(self):
        pid, tty = self.start()
        self.wait(lambda: self.screen()[-2].startswith('AI $0 80 '))
        self.tm('new-session', '-d', '-s', 'other', 'cat')
        self.tm('new-session', '-d', '-s', 'second', '-x', '40', '-y', '24',
                BASH, '--noprofile', '--norc', '-c', 'unset TMUX TMUX_PANE; exec "$@"', 'fixture',
                sys.executable, '-B', str(self.lib / 'agent-client.py'), TMUX,
                '-S', str(self.socket), 'attach-session', '-t', 'other', screen=True)

        def second():
            return self.tm('capture-pane', '-p', '-t', 'second:', screen=True)

        self.wait(lambda: 'AI $1 40 ' in second())
        self.assertTrue(self.screen()[-2].startswith('AI $0 80 '))
        self.tm('switch-client', '-c', tty, '-t', 'other')
        self.wait(lambda: self.screen()[-2].startswith('AI $1 80 '))
        self.assertIn('AI $1 40 ', second())
        self.tm('resize-window', '-t', 'view:', '-x', '80', '-y', '7', screen=True)
        self.wait(lambda: not self.tm('show', '-gqv', '@dots-agent-client-' + pid))
        self.assertNotIn('AI ', '\n'.join(self.screen()))
        self.assertIn('AI $1 40 ', second())
        self.tm('resize-window', '-t', 'view:', '-x', '80', '-y', '24', screen=True)
        self.wait(lambda: self.screen()[-2].startswith('AI $1 80 '))
        self.rows.write_text('broken')
        self.wait(lambda: 'AI ' not in second() and 'AI ' not in '\n'.join(self.screen()))
        self.rows.write_text('current')
        self.wait(lambda: self.screen()[-1].startswith('AI $1 80 '))
        self.tm('send-keys', '-t', 'second:', 'C-b', 'd', screen=True)
        self.wait(lambda: len(list(self.root.glob('dots-ai-*'))) == 1)
        self.tm('send-keys', '-t', 'view:', 'C-b', 'd', screen=True)
        self.done(0, b'[detached (from session other)]\n')

    def test_disabled_profile_uses_unwrapped_client(self):
        prefs = self.root / 'state/dots/current/theme/preferences.json'
        prefs.parent.mkdir(parents=True)
        prefs.write_text(json.dumps({'schema': 1, 'apps': {'tmux': {'options': {'agents': {'enabled': False}}}}}))
        _, tty = self.start()
        self.assertEqual(tty, self.tm('display', '-p', '#{pane_tty}', screen=True))
        self.assertTrue(self.client().endswith(' 80 24'))
        self.tm('send-keys', 'C-b', 'd', screen=True)
        self.done(0, b'[detached (from session work)]\n')


if __name__ == '__main__':
    unittest.main()
