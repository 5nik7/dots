"""Codex app-server transport for Todo launches and passive discovery."""
from collections import deque
from contextlib import contextmanager
import json
import os
from pathlib import Path
import queue
import re
import shutil
import stat
import subprocess
import threading

from platform_info import detect


class CapabilityError(ValueError):
    """A disabled feature or unsupported RPC, distinct from a missing record."""


class TransportError(ValueError):
    """A disconnected or unresponsive app-server."""


class RPC:
    def __init__(self, send, receive, close):
        self.send, self.receive, self.shutdown = send, receive, close
        self.serial = threading.Lock()
        self.pending = None
        self.notifications = deque(maxlen=64)
        self.overflow = False
        self.event_lock = threading.Lock()
        self.sequence = 0
        self.closed = False
        self.reader = threading.Thread(target=self.drain, daemon=True)
        self.reader.start()
        self.call('initialize', dict(clientInfo=dict(name='dots_todo', title='Dots Todo', version='1'),
                                    capabilities=dict(experimentalApi=True)))
        try:
            self.send(json.dumps(dict(method='initialized')))
        except Exception:
            raise TransportError('Codex connection failed during initialization') from None

    def take_events(self):
        with self.event_lock:
            events, overflow = list(self.notifications), self.overflow
            self.notifications.clear()
            self.overflow = False
        return events, overflow

    def drain(self):
        try:
            while not self.closed:
                raw = self.receive()
                if not raw or len(raw) > 16 * 1024 * 1024:
                    break
                message = json.loads(raw)
                if not isinstance(message, dict):
                    break
                if 'id' not in message:
                    # Keep only allowlisted metadata. The TUI alone owns server requests.
                    from todo_discovery import notification
                    event = notification(message)
                    if event:
                        with self.event_lock:
                            if len(self.notifications) == self.notifications.maxlen:
                                self.overflow = True
                            self.notifications.append(event)
                elif 'method' not in message:
                    pending = self.pending
                    if pending and type(message['id']) is int and message['id'] == pending[0]:
                        try:
                            pending[1].put_nowait(message)
                        except queue.Full:
                            pass  # Ignore a duplicate response for this already answered request.
                del raw, message
        except Exception:
            pass  # Transport errors can contain authentication headers: never expose them.
        finally:
            self.closed = True
            pending = self.pending
            if pending:
                try:
                    pending[1].put_nowait(None)
                except queue.Full:
                    pass

    def call(self, method, params=None):
        with self.serial:
            self.sequence += 1
            replies = queue.Queue(maxsize=1)
            self.pending = (self.sequence, replies)
            try:
                if self.closed:
                    raise TransportError('Codex connection closed')
                try:
                    self.send(json.dumps(dict(id=self.sequence, method=method, params=params or {})))
                except Exception:
                    raise TransportError('Could not send Codex request ' + method) from None
                response = replies.get(timeout=15)
                if response is None:
                    raise TransportError('Codex disconnected during ' + method)
            except queue.Empty:
                raise TransportError('Codex timed out during ' + method) from None
            finally:
                self.pending = None
        if 'error' in response:
            error = response['error']
            if isinstance(error, dict):
                if error.get('code') == -32601:
                    raise CapabilityError('Codex does not support ' + method)
                if method.startswith('thread/goal/') and error.get('message') == 'goals feature is disabled':
                    raise CapabilityError('Codex thread goals are disabled')
            raise ValueError('Codex rejected ' + method + '; check server capabilities and the linked thread')
        if not isinstance(response.get('result'), dict):
            raise ValueError('Codex returned an invalid ' + method + ' response')
        return response['result']

    def close(self):
        self.closed = True
        self.shutdown()
        self.reader.join(timeout=2)


def private_token(directory):
    from transactions import parents_safe
    parents_safe(directory / 'token')
    info = directory.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise ValueError('Codex runit token directory must be private and owned by this user')
    fd = os.open(directory / 'token', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'r', encoding='ascii') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
                info.st_mode & 0o077 or info.st_size not in (64, 65)):
            raise ValueError('Codex runit token must be a private regular file')
        token = stream.read(66).strip()
    if not re.fullmatch('[a-f0-9]{64}', token):
        raise ValueError('Codex runit token is invalid')
    return token


class Backend:
    def __init__(self):
        self.termux = detect()['platform'] == 'termux'
        self.environment = dict(os.environ)
        for key in ('CODEX_HOME', 'CODEX_TERMUX_CONFIG'):
            if self.environment.get(key):
                self.environment[key] = str(Path(self.environment[key]).expanduser().resolve())
        self.executable = shutil.which('codex-termux' if self.termux else 'codex')
        if not self.executable:
            raise ValueError(('codex-termux' if self.termux else 'Codex') + ' is unavailable')
        self.port = None
        if self.termux:
            result = subprocess.run([self.executable, '--wrapper-no-update', '--wrapper-output', 'raw',
                'manage', 'config', 'show'], capture_output=True, timeout=5, env=self.environment)
            if result.returncode or len(result.stdout) > 16384:
                raise ValueError('Cannot read codex-termux connection settings')
            settings = dict(line.split('=', 1) for line in result.stdout.decode().splitlines()
                            if '=' in line and not line.startswith('#'))
            value = settings.get('runit_port', '')
            if not value.isdecimal() or not 1 <= int(value) <= 65535:
                raise ValueError('codex-termux returned an invalid runit port')
            self.port = int(value)
            self.environment['CODEX_TERMUX_RUNIT_PORT'] = str(self.port)
        home = Path(self.environment.get('CODEX_HOME') or Path.home() / '.codex').resolve()
        self.identity = ('termux-runit:' + str(self.port) if self.termux else 'local-daemon') + ':' + str(home)

    def argv(self, thread, cwd):
        prefix = ([self.executable, '--wrapper-no-update', 'connect', '--chatgpt', '--backend', 'runit', '--']
                  if self.termux else [self.executable])
        return [*prefix, '--cd', cwd, 'resume', thread]

    @contextmanager
    def connect(self, *, passive=False):
        if self.termux:
            try:
                from websockets.sync.client import connect
            except ImportError:
                raise ValueError('Todo Codex integration requires Python websockets; see docs/todo.md') from None
            try:
                token = private_token(Path.home() / '.local/share/codex-remote')
                connector = connect('ws://127.0.0.1:' + str(self.port), proxy=None,
                    additional_headers={'Authorization': 'Bearer ' + token},
                    open_timeout=5, close_timeout=2, max_size=16 * 1024 * 1024)
                connection = connector.__enter__()
            except Exception:
                raise ValueError('Codex runit connection failed; check codex-termux manage server status --backend runit') from None
            close = lambda: connector.__exit__(None, None, None)
            send, receive = connection.send, connection.recv
        else:
            try:
                if not passive:
                    subprocess.run([self.executable, 'app-server', 'daemon', 'start'], check=True,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
                        env=self.environment)
                process = subprocess.Popen([self.executable, 'app-server', 'proxy'], stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf-8',
                    env=self.environment)
            except (OSError, subprocess.SubprocessError):
                raise TransportError('Codex local daemon unavailable; check the native Codex installation') from None
            def send(value):
                process.stdin.write(value + '\n')
                process.stdin.flush()
            receive = lambda: process.stdout.readline(16 * 1024 * 1024 + 1)
            def close():
                if process.poll() is None:
                    process.terminate()
                    try: process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.kill(); process.wait()
                process.stdin.close(); process.stdout.close()
        rpc = None
        try:
            rpc = RPC(send, receive, close)
            yield rpc
        finally:
            rpc.close() if rpc else close()
