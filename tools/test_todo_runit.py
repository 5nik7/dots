#!/usr/bin/env python3
"""Opt-in Termux runit lifecycle with a private runsvdir and an owned WebSocket."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib/dots'))
from platform_info import termux_prefix


@unittest.skipUnless(os.environ.get('DOTS_TEST_TODO_RUNIT') == '1' and termux_prefix(os.environ),
                     'opt-in Termux runit fixture')
class PrivateRunit(unittest.TestCase):
    def test_background_import_hook_refresh_and_removal(self):
        from websockets.sync.server import serve
        with tempfile.TemporaryDirectory(prefix='todo runit ü ') as temp, ExitStack() as cleanup:
            home = Path(temp)
            root = home / 'project'
            service_dir = home / 'sv'
            commands = home / 'commands'
            token_dir = home / '.local/share/codex-remote'
            for directory in (root, service_dir, commands, token_dir, home / 'config/dots', home / 'tmp'):
                directory.mkdir(mode=0o700, parents=True)
            (token_dir / 'token').write_text('a'*64)
            (token_dir / 'token').chmod(0o600)
            (home / 'config/dots/projects.json').write_text(json.dumps(dict(schema=1, projects=[str(root)])))
            worker = home / 'state/dots/todo/runit/dots-todo-sync'
            env = {k: v for k, v in os.environ.items() if k in ('PREFIX', 'TERMUX__PREFIX', 'TERMUX_VERSION', 'LD_PRELOAD')}
            env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(home / 'codex'),
                       PATH=str(commands) + os.pathsep + str(Path(termux_prefix(env)) / 'bin'),
                       XDG_CONFIG_HOME=str(home / 'config'), XDG_STATE_HOME=str(home / 'state'),
                       XDG_CACHE_HOME=str(home / 'cache'), XDG_DATA_HOME=str(home / 'data'),
                       SVDIR=str(service_dir), TMPDIR=str(home / 'tmp'), DOTS_PROGRESS='never')
            thread = '018f2bfb-d810-7791-bf7d-000000000001'
            task = dict(id=thread, cwd=str(root), name='Fixture task', updatedAt=10, status=dict(type='idle'))
            calls = []
            def handle(ws):
                for raw in ws:
                    message = json.loads(raw)
                    if 'id' not in message:
                        continue
                    method = message['method']
                    calls.append(method)
                    if method == 'initialize':
                        data = {}
                    elif method == 'thread/list':
                        data = dict(data=[] if message['params']['archived'] else [task])
                    elif method == 'thread/items/list':
                        data = dict(data=[])
                    elif method == 'thread/goal/get':
                        data = dict(goal=None)
                    else:
                        raise AssertionError(method)
                    ws.send(json.dumps(dict(id=message['id'], result=data)))
            server = serve(handle, '127.0.0.1', 0)
            cleanup.callback(server.shutdown)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            stub = commands / 'codex-termux'
            stub.write_text('#!' + sys.executable + '\nprint("runit_port=' + str(server.socket.getsockname()[1]) + '")\n')
            stub.chmod(0o700)
            self.assertEqual(shutil.which('codex-termux', path=env['PATH']), str(stub))
            log = cleanup.enter_context((home / 'worker.log').open('w+'))
            supervisor = subprocess.Popen(['runsvdir', str(service_dir)], env=env, cwd=root,
                                          stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
            def stop():
                if (worker / 'supervise/ok').exists():
                    subprocess.run(['sv', '-w', '4', 'force-stop', str(worker)], env=env, cwd=root,
                                   capture_output=True, timeout=8)
                if supervisor.poll() is None:
                    os.killpg(supervisor.pid, signal.SIGTERM)
                    supervisor.wait(timeout=6)
            cleanup.callback(stop)
            def todo(*args):
                result = subprocess.run([str(ROOT / 'bin/todo'), *args, '--json'], cwd=root, env=env,
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr + (home / 'worker.log').read_text()[-1000:])
                return json.loads(result.stdout)
            def wait_for_title(title):
                deadline = time.monotonic() + 12
                while time.monotonic() < deadline:
                    if [t['title'] for t in todo('codex')['tasks']] == [title]:
                        return
                    time.sleep(.25)
                self.fail('No background update. Calls ' + str(calls) + (home / 'worker.log').read_text()[-1000:])
            def wait_for_progress(fraction):
                # Use the footer reader in its own process with only the fixture's
                # state. No forced sync or hook should be needed before the 30s poll.
                read = ('import json,sys; from todo_progress import read_progress; '
                        'print(json.dumps(read_progress([sys.argv[1]])))')
                deadline = time.monotonic() + 8
                expected = {thread: {'todo': fraction}} if fraction else {}
                matched = False
                while True:
                    data = subprocess.check_output([sys.executable, '-B', '-c', read, thread],
                                                   env=dict(env, PYTHONPATH=str(ROOT / 'lib/dots')),
                                                   cwd=root, timeout=5)
                    progress = json.loads(data)
                    # An empty result can also mean SQLite is temporarily busy.
                    # Require consecutive empty samples after detaching.
                    if progress == expected and (expected or matched):
                        return
                    matched = progress == expected
                    if time.monotonic() >= deadline:
                        self.fail(f'Expected {expected}, received {progress}. ' +
                                  (home / 'worker.log').read_text()[-1000:])
                    time.sleep(.2)
            preview = todo('service', 'enable', '--dry-run')
            self.assertEqual(preview['backend'], 'runit')
            self.assertTrue(all(Path(path).is_relative_to(home) for path in preview['changes']))
            self.assertFalse(list(service_dir.iterdir()))
            self.assertTrue(todo('service', 'enable', '--yes')['enabled'])
            self.assertEqual((service_dir / 'dots-todo-sync').resolve(), worker)
            wait_for_title('Fixture task')
            self.assertTrue(todo('service', 'status')['running'])
            hooks = home / 'codex/hooks.json'
            command = json.loads(hooks.read_text())['hooks']['Stop'][0]['hooks'][0]['command']
            task.update(name='After hook', updatedAt=11)
            subprocess.run(['sh', '-c', command], env=env, cwd=root, text=True, check=True, timeout=5,
                           input=json.dumps(dict(hook_event_name='Stop', session_id=thread)))
            wait_for_title('After hook')
            self.assertFalse((root / '.dots').exists())
            project = ('--project', str(root))
            parent = todo(*project, 'add', 'After hook')['goals'][0]['id']
            child = todo(*project, 'add', 'First', '--parent', parent)['goals'][0]['id']
            todo(*project, 'add', 'Second', '--parent', parent)
            linked = todo(*project, 'link', parent, '--thread', thread, '--yes')
            self.assertEqual((linked['goal'], linked['thread']), (parent, thread))
            wait_for_progress('0/2')
            todo(*project, 'done', child)
            wait_for_progress('1/2')
            todo(*project, 'unlink', parent, '--yes')
            wait_for_progress(None)
            self.assertTrue(todo('sync', '--status')['worker']['connected'])
            self.assertFalse(todo('service', 'disable', '--yes')['enabled'])
            self.assertFalse(todo('service', 'status')['running'])
            self.assertFalse(todo('service', 'uninstall', '--yes')['installed'])
            self.assertFalse(list(service_dir.iterdir()))
            self.assertFalse(hooks.exists())
            self.assertEqual(todo('sync', '--status')['tasks'], 1)


if __name__ == '__main__':
    unittest.main()
