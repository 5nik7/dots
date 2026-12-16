#!/usr/bin/env python3
"""Observation-only Pi and Claude Code adapters for the tmux attention worker."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'lib/dots'))
import codex_attention as attention

MAX_STATE = 32768
MAX_INPUT = 262144
MAX_AGENTS = 256
MAX_PANES = 128
INACTIVE = (b'T', b't', b'Z', b'X', b'x')
NAMES = {'pi': (b'pi', b'node', b'node-MainThread', b'pi-MainThread'), 'claude': (b'claude',)}
PANE = re.compile(r'%[0-9]{1,15}\Z')
TOKEN = re.compile(r'[a-zA-Z0-9_.:-]{1,192}\Z')
PI_EVENTS = {'session', 'start', 'question', 'permission', 'answered', 'ready', 'dismissed',
             'complete', 'interrupted', 'end', 'update'}
CLAUDE_EVENTS = {'SessionStart': 'session', 'UserPromptSubmit': 'start', 'Stop': 'complete',
                 'Interrupt': 'interrupted', 'StopFailure': 'interrupted', 'SessionEnd': 'end',
                 'SubagentStart': 'spawn', 'SubagentStop': 'join', 'Elicitation': 'question',
                 'ElicitationResult': 'answered', 'PostToolUse': 'answered',
                 'PostToolUseFailure': 'answered', 'PermissionDenied': 'answered'}


def opaque(value):
    if not isinstance(value, str) or not TOKEN.fullmatch(value):
        raise ValueError('invalid identity')
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def private(path, directory=False):
    info = path.lstat()
    if not ((stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)
            and info.st_uid == os.getuid() and not info.st_mode & 0o077):
        raise ValueError('invalid private state')


def folder(create=False):
    root = attention.root()
    for path in (root, root / 'harness'):
        if create:
            path.mkdir(mode=0o700, exist_ok=True, parents=True)
        private(path, directory=True)
    return root / 'harness'


def read_state(path):
    private(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        raw = stream.read(MAX_STATE + 1)
    if len(raw) > MAX_STATE:
        raise ValueError('oversized state')
    doc = json.loads(raw)
    if not isinstance(doc, dict) or doc.get('schema') != 1:
        raise ValueError('invalid state')
    return doc


def write_state(path, doc):
    raw = json.dumps(doc, separators=(',', ':')).encode()
    if len(raw) > MAX_STATE:
        raise ValueError('oversized state')
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def foreground(identity, parent, records):
    """Require the original foreground process and the same pane's PTY."""
    owner = records.get(identity['pid'])
    shell = records.get(parent)
    if not (owner and shell and owner['name'] in NAMES[identity['harness']]
            and owner['state'] not in INACTIVE and shell['state'] not in INACTIVE
            and owner['tty'] == shell['tty'] == identity['tty'] != 0
            and owner['group'] == shell['foreground'] == owner['foreground'] > 0
            and owner.get('starttime') == identity['starttime'] > 0):
        return False
    # A shared process group or reused PTY alone is insufficient.
    current = owner
    for _ in range(32):
        if current['pid'] == parent:
            return True
        current = records.get(current['ppid'])
        if not current:
            break
    return False


def panes(socket, panes, records, *, deadline=None):
    """Read existing metadata only. Preserve inventory IDs and linked memberships."""
    result = []
    try:
        directory = folder()
        key = attention.socket_key(socket)
    except (OSError, ValueError):
        return []
    for i, row in enumerate(panes):
        if i >= MAX_PANES or (deadline is not None and time.monotonic() >= deadline - .025):
            break
        try:
            pane = row['pane']
            if not PANE.fullmatch(pane):
                continue
            doc = read_state(directory / f'{key}-{pane}.json')
            if (doc['socket'] != key or doc['pane'] != pane or doc['parent'] != row['pid']
                    or doc['harness'] not in ('claude', 'pi')
                    or str(uuid.UUID(doc['thread'])) != doc['thread']
                    or doc['state'] not in ('working', 'waiting', 'idle')
                    or type(doc['plan']) is not bool or type(doc['plan_ready']) is not bool
                    or not isinstance(doc['agents'], list) or len(doc['agents']) > MAX_AGENTS
                    or not foreground(doc, row['pid'], records)):
                continue
            result.append(dict(row, thread=doc['thread'], harness=doc['harness'], state=doc['state'],
                               plan=doc['plan'], plan_ready=doc['plan_ready'], thinking=False,
                               subagents=len(doc['agents']), background_wait=False))
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
            continue
    return result


def interactive(proc, owner, harness, data):
    """Check the harness's input and output devices, never argv or TTY bytes."""
    for descriptor in ('0', '1'):
        info = (proc / str(owner['pid']) / 'fd' / descriptor).stat()
        if not stat.S_ISCHR(info.st_mode) or info.st_rdev != owner['tty']:
            return False
    if harness == 'pi':
        return data.get('mode') == 'tui'
    if data.get('hook_event_name') == 'SessionStart' and data.get('source') not in (
            'startup', 'resume', 'clear', 'compact', 'fork'):
        return False
    return os.environ.get('CLAUDE_CODE_ENTRYPOINT', 'cli') == 'cli'


def identify(harness, payload, status, proc=Path('/proc')):
    socket, _, _ = os.environ['TMUX'].rsplit(',', 2)
    pane = os.environ['TMUX_PANE']
    if not os.path.isabs(socket) or not PANE.fullmatch(pane):
        raise ValueError('invalid pane')
    key = attention.socket_key(socket)
    raw = status.query(socket, time.monotonic() + .6,
                       ['display-message', '-p', '-t', pane, '-F', '#{pane_id} #{pane_pid} #{pane_dead}'])
    actual, parent, dead = raw.decode('ascii').split()
    if actual != pane or dead != '0' or not parent.isdecimal() or int(parent) <= 0:
        raise ValueError('pane changed')
    parent = int(parent)
    pid, owner, records = os.getppid(), None, {}
    for _ in range(32):
        path = proc / str(pid)
        if pid <= 1 or path.stat().st_uid != os.getuid():
            raise ValueError('invalid owner')
        with (path / 'stat').open('rb') as stream:
            record = status.parse_stat(stream.read(status.MAX_STAT + 1))
        if record['pid'] != pid:
            raise ValueError('process changed')
        records[pid] = record
        if not owner:
            if harness == 'pi':
                if pid != payload.get('pid') or payload.get('mode') != 'tui':
                    raise ValueError('invalid Pi caller')
                owner = record
            elif record['name'] in NAMES[harness]:
                owner = record
        if pid == parent:
            break
        pid = record['ppid']
    if not owner or not interactive(proc, owner, harness, payload):
        raise ValueError('no interactive client')
    identity = dict(socket=key, pane=pane, parent=parent, harness=harness,
                    pid=owner['pid'], starttime=owner['starttime'], tty=owner['tty'])
    if not foreground(identity, parent, records) or attention.socket_key(socket) != key:
        raise ValueError('foreground changed')
    # Session IDs never leave the adapter. Even two clients resuming the same
    # session receive different identities in different windows.
    seed = [key, pane, harness, owner['pid'], owner['starttime'], opaque(payload['session_id'])]
    identity['thread'] = str(uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(seed)))
    return socket, identity


def action(harness, data):
    if harness == 'pi':
        event = data.get('event')
        return event if event in PI_EVENTS else None
    event = data.get('hook_event_name')
    if data.get('agent_id') and event not in ('SubagentStart', 'SubagentStop'):
        return None  # A child cannot finish or replace the parent session.
    tool = data.get('tool_name')
    if event == 'PreToolUse':
        return 'question' if tool == 'AskUserQuestion' else None
    if event == 'PermissionRequest':
        return {'ExitPlanMode': 'ready', 'AskUserQuestion': 'question'}.get(tool, 'permission')
    return CLAUDE_EVENTS.get(event)


def transition(previous, identity, data):
    """Return new private state and normalized events without any user content."""
    harness = identity['harness']
    event = action(harness, data)
    if not event:
        return previous, []
    same = previous and all(previous.get(k) == v for k, v in identity.items())
    if not same and event not in ('session', 'start'):
        return previous, []
    doc = dict(previous) if same else dict(identity, schema=1, state='idle', plan=False, plan_ready=False,
                                         agents=[], turn='', prompt='', request='', tool='', stopped=False)
    events = []
    def send(name, **extras):
        events.append(dict(session_id=doc['thread'], turn_id=doc['turn'], __harness=harness,
                           hook_event_name=name, **extras))
    if event == 'end':
        send('SessionEnd')
        return None, events
    if event in ('spawn', 'join'):
        agents = set(doc['agents'])
        agent = opaque(data['agent_id'])
        if event == 'join':
            agents.discard(agent)
        elif len(agents) < MAX_AGENTS:
            agents.add(agent)
        doc['agents'] = sorted(agents)
        return doc, events
    turn = opaque(data['prompt_id']) if data.get('prompt_id') else None
    if event == 'start':
        if turn and doc['turn'] == turn:
            return doc, []
        doc.update(turn=turn or uuid.uuid4().hex, state='working', prompt='', request='', tool='',
                   plan_ready=False, stopped=False)
        send('UserPromptSubmit')
    elif event not in ('session', 'update') and (
            not doc['turn'] or doc['stopped'] or (turn and turn != doc['turn'])):
        return doc, []
    if harness == 'pi':
        if type(data.get('plan')) is bool:
            doc['plan'] = data['plan']
        agents = data.get('agents')
        if isinstance(agents, list) and len(agents) <= MAX_AGENTS:
            doc['agents'] = sorted({opaque(item) for item in agents})
    elif isinstance(data.get('permission_mode'), str):
        doc['plan'] = data['permission_mode'] == 'plan'

    tool = opaque(data['tool_name']) if data.get('tool_name') else ''
    if event in ('question', 'permission', 'ready'):
        if doc['prompt']:
            return doc, events
        doc.update(prompt=event, request=uuid.uuid4().hex, tool=tool)
        if event == 'ready':
            doc.update(state='idle', plan=True, plan_ready=True)
            send('', type='agent-turn-complete', __plan_ready=True)
        else:
            doc['state'] = 'waiting'
            if event == 'question':
                send('PreToolUse', tool_name='request_user_input', tool_use_id=doc['request'])
            else:
                send('PermissionRequest', tool_name='harness_permission', tool_input={'id': doc['request']})
    elif event in ('answered', 'dismissed'):
        if not doc['prompt'] or doc['tool'] != tool:
            return doc, events
        if doc['plan_ready']:
            send('PlanDismissed')
            if harness == 'claude' and data.get('hook_event_name') == 'PostToolUse':
                doc['plan'] = False
        elif doc['prompt'] == 'question':
            send('PostToolUse', tool_name='request_user_input', tool_use_id=doc['request'])
        else:
            send('PostToolUse', tool_name='harness_permission', tool_input={'id': doc['request']})
        doc.update(state='idle' if event == 'dismissed' else 'working',
                   plan_ready=False, prompt='', request='', tool='')
    elif event in ('complete', 'interrupted'):
        doc.update(state='idle', plan_ready=False, prompt='', request='', tool='', stopped=True)
        if event == 'complete':
            send('', type='agent-turn-complete', __plan_ready=False)
        else:
            send('Interrupt')
    return doc, events


def observe(worker, socket, identity, data):
    import fcntl
    directory = folder(create=True)
    key = identity['socket'] + '-' + identity['pane']
    path = directory / (key + '.json')
    with os.fdopen(os.open(directory / (key + '.lock'), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), 'r+b') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            previous = read_state(path)
        except FileNotFoundError:
            previous = None
        doc, events = transition(previous, identity, data)
        if doc == previous and not events:
            return
        if doc is None:
            path.unlink(missing_ok=True)
        else:
            write_state(path, doc)
        if events:
            prefs = worker.preferences()
            for event in events:
                worker.record(event, prefs)
        elif hasattr(worker, 'wake_workers'):
            worker.wake_workers()
    # Redraw only existing attached clients. Never switch or acknowledge a pane.
    try:
        deadline = time.monotonic() + .25
        clients = worker.status.query(socket, deadline, ['list-clients', '-F', '#{client_tty}'])
        for tty in clients.decode('ascii').splitlines()[:16]:
            if re.fullmatch(r'/dev/pts/[0-9]+', tty):
                worker.status.query(socket, deadline, ['refresh-client', '-S', '-t', tty])
    except (OSError, ValueError, subprocess.SubprocessError):
        pass


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ('claude', 'pi') or not os.environ.get('TMUX_PANE'):
        return
    raw = sys.stdin.buffer.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        return
    data = json.loads(raw)
    harness = sys.argv[1]
    if not isinstance(data, dict) or not action(harness, data):
        return
    spec = importlib.util.spec_from_file_location('dots_alert_worker', HERE / 'codex-alerts.py')
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    socket, identity = identify(harness, data, worker.status)
    observe(worker, socket, identity, data)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        # Observation must never change a host decision or print hook data.
        pass
