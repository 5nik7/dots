#!/usr/bin/env python3
"""Opt-in native Codex handoff using an owned home and a localhost model fixture.

DOTS_TEST_CODEX_NATIVE=1 python3 -B tools/test_todo_codex_native.py
Never connects to the user's Codex server, account, hooks or conversations.
"""
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

if os.name != 'nt':
    import fcntl
    import pty
    import termios

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'lib/dots'))
from todo_codex import RPC
from todo_plan import Link, prepare
from todo_core import Goals, scope
from todo_discovery import discover, events, load_task
from todo_index import opened


class ModelFixture(BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *args): pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.calls.append(request)
        arguments = json.dumps(dict(questions=[dict(id='fixture', header='Fixture',
            question='Fixture planning question?', options=[dict(label='Yes', description='Finish the fixture.'),
            dict(label='No', description='Stop the fixture.')])]))
        item = dict(type='function_call', id='fc_fixture', call_id='call_fixture',
                    name='request_user_input', arguments=arguments, status='completed')
        if len(self.server.calls) > 1:
            text = ('<proposed_plan>\n# Fixture implementation\n\n'
                    'Save the agreed goal tree, implement it and verify acceptance.\n</proposed_plan>'
                    if len(self.server.calls) == 2 else 'Fixture implementation accepted.')
            item = dict(type='message', role='assistant', id='msg_fixture', status='completed',
                        content=[dict(type='output_text', text=text, annotations=[])])
        response = dict(id='resp_fixture', object='response', status='completed', output=[item],
                        usage=dict(input_tokens=1, output_tokens=1, total_tokens=2))
        events = [dict(type='response.created', response=dict(response, status='in_progress', output=[])),
                  dict(type='response.output_item.added', output_index=0, item=item),
                  dict(type='response.output_item.done', output_index=0, item=item),
                  dict(type='response.completed', response=response)]
        data = ''.join('data: ' + json.dumps(event) + '\n\n' for event in events).encode()
        self.send_response(200); self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)


@unittest.skipUnless(os.environ.get('DOTS_TEST_CODEX_NATIVE') == '1' and os.name != 'nt',
                     'opt-in isolated native Codex/PTY test')
class NativeCodex(unittest.TestCase):
    def test_early_question_plan_restored_and_implementation_transition(self):
        from websockets.sync.client import connect
        wrapper = shutil.which('codex-termux')
        codex = shutil.which('codex')
        if not (wrapper or codex): self.skipTest('Codex unavailable')
        prefix = [wrapper, '--wrapper-no-config', '--wrapper-no-update', 'run'] if wrapper else [codex]
        with tempfile.TemporaryDirectory(prefix='dots codex native ü ') as temporary, ExitStack() as cleanup:
            base = Path(temporary)
            home, project = base/'home', base/'project'; home.mkdir(); project.mkdir()
            env = {k: v for k, v in os.environ.items() if k in ('PATH','PREFIX','LD_PRELOAD','SystemRoot','WINDIR')}
            (base/'tmp').mkdir()
            env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(home/'codex'), DOTS=str(project),
                XDG_CONFIG_HOME=str(home/'config'), XDG_STATE_HOME=str(home/'state'),
                XDG_DATA_HOME=str(home/'data'), XDG_CACHE_HOME=str(home/'cache'),
                TMPDIR=str(base/'tmp'), TERM='xterm-256color', CODEX_TERMUX_AUTH_NOTICE='off',
                CODEX_TERMUX_AUTO_UPDATE='off', NO_PROXY='127.0.0.1,localhost')
            Path(env['CODEX_HOME']).mkdir()
            model = ThreadingHTTPServer(('127.0.0.1', 0), ModelFixture); model.calls = []
            threading.Thread(target=model.serve_forever, daemon=True).start()
            cleanup.callback(model.server_close); cleanup.callback(model.shutdown)
            config = ('model = "gpt-6.1-sol"\nmodel_provider = "fixture"\n'
                'model_reasoning_effort = "high"\nplan_mode_reasoning_effort = "xhigh"\n'
                'approval_policy = "never"\nsandbox_mode = "read-only"\n'
                '[features]\ngoals = true\n'
                '[model_providers.fixture]\nname = "Fixture"\nwire_api = "responses"\n'
                'base_url = "http://127.0.0.1:' + str(model.server_port) + '/v1"\n'
                '[projects.' + json.dumps(str(project)) + ']\ntrust_level = "trusted"\n')
            (Path(env['CODEX_HOME'])/'config.toml').write_text(config)
            with socket.socket() as reserved:
                reserved.bind(('127.0.0.1', 0)); port = reserved.getsockname()[1]
            url = 'ws://127.0.0.1:' + str(port)
            log = (base/'server.log').open('w+')
            server = subprocess.Popen([*prefix, 'app-server', '--listen', url], cwd=project, env=env,
                stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
            def stop():
                if server.poll() is None:
                    os.killpg(server.pid, signal.SIGTERM)
                    try: server.wait(timeout=5)
                    except subprocess.TimeoutExpired: os.killpg(server.pid, signal.SIGKILL); server.wait()
                log.close()
            cleanup.callback(stop)
            connection = None
            for _ in range(100):
                try:
                    connector = connect(url, proxy=None, open_timeout=.2, close_timeout=1)
                    connection = connector.__enter__(); break
                except Exception:
                    if server.poll() is not None: break
                    time.sleep(.1)
            if connection is None:
                log.flush(); log.seek(0)
                self.fail('owned Codex server did not start: ' + log.read()[-4000:])
            pending = threading.Event()
            def receive():
                raw = connection.recv()
                message = json.loads(raw)
                if message.get('method') == 'item/tool/requestUserInput': pending.set()
                return raw
            rpc = RPC(connection.send, receive, lambda: connector.__exit__(None, None, None))
            cleanup.callback(rpc.close)
            with patch.dict(os.environ, env, clear=True):
                selected = scope(); goal = Goals(selected).mutate('add', title='Native planning fixture')['goals'][0]
                link = Link(selected, goal['id'])
                backend = type('Backend', (), dict(identity='fixture-native'))()
                with link.locked(): record = prepare(Goals(selected), goal, link, backend, rpc)
                goal_bytes = Path(selected['path']).read_bytes()
            self.assertTrue(pending.wait(20), 'Codex did not produce the fixture question; model calls=' + str(len(model.calls)))
            self.assertEqual(rpc.call('thread/read', dict(threadId=record['thread']))['thread']['name'], '[project] Native planning fixture')
            master, slave = pty.openpty()
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 30, 120, 0, 0))
            def session():
                os.setsid(); fcntl.ioctl(slave, termios.TIOCSCTTY, 0)
            client = subprocess.Popen([*prefix, '--remote', url, '--cd', str(project), 'resume', record['thread']],
                stdin=slave, stdout=slave, stderr=slave, cwd=project, env=env, preexec_fn=session)
            os.close(slave)
            output = bytearray()
            def wait_for(phrase, seconds=20):
                deadline = time.monotonic() + seconds
                visible = ''
                while time.monotonic() < deadline:
                    if not select.select([master], [], [], .1)[0]:
                        continue
                    try: chunk = os.read(master, 65536)
                    except OSError: break
                    if not chunk: break
                    output.extend(chunk)
                    if b'\x1b[6n' in chunk: os.write(master, b'\x1b[1;1R')
                    # Codex can render a space by moving the cursor and split a
                    # phrase across multiple style changes or terminal writes.
                    visible = re.sub(r'\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)', '', output.decode(errors='replace'))
                    visible = re.sub(r'\x1b\[[0-?]*[ -/]*m', '', visible)
                    visible = ' '.join(re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', ' ', visible).split())
                    if phrase in visible: return visible
                self.fail(f'Missing {phrase!r} in PTY output {visible[-1000:]}')
            try:
                self.assertIn('Fixture planning question?', wait_for('to submit answer'))
                restored = rpc.call('thread/resume', dict(threadId=record['thread'], excludeTurns=True))
                self.assertEqual(restored['collaborationMode']['mode'], 'plan')
                self.assertEqual(restored['collaborationMode']['settings']['reasoning_effort'], 'xhigh')
                time.sleep(.5)
                os.write(master, b'\r')
                wait_for('Implement this plan?')
                self.assertEqual(Path(selected['path']).read_bytes(), goal_bytes)
                time.sleep(.3)
                os.write(master, b'\r')  # Normal TUI implementation action.
                wait_for('accepted.')
                self.assertEqual(len(model.calls), 3)
                self.assertIn('Implement the plan.', json.dumps(model.calls[-1]['input']))
                resumed = rpc.call('thread/resume', dict(threadId=record['thread'], excludeTurns=True))
                self.assertEqual(resumed['collaborationMode']['mode'], 'default')
                # Verify passive discovery and goal reads on this owned server only.
                thread = record['thread']
                observer = cleanup.enter_context(connect(url, proxy=None, open_timeout=2, close_timeout=1))
                passive = RPC(observer.send, observer.recv, observer.close)
                cleanup.callback(passive.close)
                rpc.call('thread/goal/set', dict(threadId=thread, objective='Fixture goal',
                                                status='paused', origin='automatic'))
                with patch.dict(os.environ, env, clear=True), opened(backend.identity, write=True) as index:
                    result = discover(passive, index)
                    task = index.get('task', thread)
                    self.assertIsNotNone(task, result)
                    verified = load_task(passive, index, thread)
                    self.assertEqual(verified['id'], thread)
                    self.assertEqual(verified['goal']['objective'], 'Fixture goal')
                    self.assertTrue(task['goal_available'], result)
                    self.assertEqual(task['goal']['status'], 'paused')
                    self.assertEqual(task['goal']['objective'], 'Fixture goal')
                    self.assertTrue(task['plans_available'], result)
                    self.assertEqual(result['plans'], 1)
                    self.assertIn('# Fixture implementation', index.plans(thread)[0]['text'])
                    from todo_worker import resolve_steps
                    turn = index.plans(thread)[0]['turn']
                    index.put('hook', turn, dict(session=verified['session'], received=time.time(),
                                                 steps=[dict(step='Verify handoff', status='completed')]))
                    resolve_steps(index, passive)
                    self.assertEqual(index.get('steps', thread)['turn'], turn)
                    from todo_progress import publish, read_progress
                    index.put('worker', 'status', dict(connected=True))
                    publish(index, passive, [], {thread}, 30)
                    self.assertEqual(read_progress([thread]), {})  # The implementation turn superseded Plan.
                    latest = passive.call('thread/turns/list', dict(threadId=thread, itemsView='notLoaded',
                                                                   limit=1, sortDirection='desc'))['data'][0]
                    self.assertNotEqual(latest['id'], turn)
                    index.steps(thread, latest['id'], [dict(step='Check', status='completed')])
                    publish(index, passive, [], {thread}, 30)
                    self.assertEqual(read_progress([thread]), {thread: {'steps': '1/1'}})
                    self.assertIn(thread, events(rpc, index))
                    rpc.call('thread/goal/clear', dict(threadId=thread, origin='automatic'))
                    discover(passive, index, changed=[thread])
                    self.assertIsNone(index.get('task', thread)['goal'])
                    self.assertEqual(len(index.plans(thread)), 1)
                    # Exercise the actual handoff after the TUI has left Plan Mode.
                    from todo_sync import control, reconcile
                    result = control(index, passive, Goals(selected), goal, save=True)
                    self.assertEqual(result['status'], 'paused')
                    self.assertFalse(link.read()['planning'])
                    self.assertEqual(load_task(rpc, index, thread)['goal']['objective'], goal['title'])
                    self.assertEqual(len(model.calls), 3)
                    self.assertEqual(Path(selected['path']).read_bytes(), goal_bytes)
                    # Only the test controller performs these edits. Neither a
                    # model nor a human has access to a real account here.
                    pair = index.get('pair', thread)
                    index.put('pair', thread, dict(pair, objective='Updated paused objective'))
                    self.assertEqual(reconcile(index, passive, selected, link, link.read()), 'updated')
                    paused = load_task(rpc, index, thread)['goal']
                    self.assertEqual((paused['objective'], paused['status']), ('Updated paused objective', 'paused'))
                    Goals(selected).mutate('edit', goal['id'], title='Renamed locally')
                    self.assertEqual(reconcile(index, passive, selected, link, link.read()), 'updated')
                    self.assertEqual(load_task(rpc, index, thread)['title'], '[project] Renamed locally')
                    rpc.call('thread/name/set', dict(threadId=thread, name='Remote edit'))
                    rpc.call('thread/goal/set', dict(threadId=thread, status='complete', origin='automatic'))
                    load_task(passive, index, thread)
                    self.assertEqual(reconcile(index, passive, selected, link, link.read()), 'updated')
                    local = Goals(selected).find(goal['id'])
                    self.assertEqual((local['title'], local['status']), ('Remote edit', 'done'))
                    self.assertEqual(len(model.calls), 3)
            finally:
                if client.poll() is None:
                    os.killpg(client.pid, signal.SIGTERM)
                    try: client.wait(timeout=5)
                    except subprocess.TimeoutExpired: os.killpg(client.pid, signal.SIGKILL); client.wait()
                os.close(master)


if __name__ == '__main__': unittest.main()
