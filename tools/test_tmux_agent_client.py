#!/usr/bin/env python3
"""Exercise the two-edge client on private tmux servers with synthetic rows."""
import json
import os
from pathlib import Path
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
        self.fail('Timed out waiting for private client. ' + self.tm('capture-pane', '-p', screen=True))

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
