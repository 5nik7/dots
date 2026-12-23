#!/usr/bin/env python3
"""Observational Codex event bridge and private tmux attention worker.

Hook stdout stays empty: no approval decisions or model context. Notification
delivery never runs in the read-only status helper. No transcripts are read.
"""
import argparse
import contextlib
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unicodedata

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'lib/dots'))
sys.path.insert(0, str(HERE))
import codex_attention as attention
if (HERE / 'harness_events.py').is_file():
    import harness_events
else:
    harness_events = None
SPEC = importlib.util.spec_from_file_location('codex_status', HERE / 'codex-status.py')
status = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(status)
IDENTITY = status.UUID
SHORT_IDENTITY = status.SHORT_UUID
INVENTORY = (status.EXTENDED_INVENTORY + ' ' + status.THREAD + ' #{session_id} #{session_created} #{pane_active} '
             + status.BACKGROUND_WAIT + ' ' + status.ACTION_REQUIRED + ' ' + status.EDITOR_FIELD + status.TODO_FIELD)
ROW = re.compile(r'(@[0-9]+) (%[0-9]+) ([1-9][0-9]*) ([01]) ([01]) (?:([01]) )?(' +
                 IDENTITY.pattern + '|' + SHORT_IDENTITY.pattern + r'|-)(?: (\$[0-9]+) ([0-9]+)(?: ([01]) ([01]) ([01])'
                 r'(?: (-|[1-9][0-9]*:(?:' + status.EDITOR_MODES + '))(?: (' + status.TODO + r'))?)?)?)?\Z')
MAX_INPUT = 262144
MAX_EVENTS = 4096
EXPIRE = 600  # Unmatched candidates are not replayed when a session opens later.
AGENT_EXPIRE = 1800  # Bound stale counts if a child stops without a final callback.
CHOOSER_GRACE = .3  # Allow the TUI to draw the picker after the completion callback.
PREFIXES = {'choice': 'Codex needs input', 'approval': 'Codex needs approval', 'complete': 'Codex finished'}
HARNESSES = {'codex': 'Codex', 'claude': 'Claude Code', 'pi': 'Pi'}
ANSI = re.compile(r'\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|\[[0-?]*[ -/]*[@-~])')
VIBRATIONS = []  # Finite helpers; reaped on each worker tick, never queue state.


def preferences(document=None):
    if document is None:
        with (HERE / 'codex-alerts.toml').open('rb') as stream:
            doc = tomllib.load(stream)
    else:
        doc=copy.deepcopy(document)
    from codex_notifications import options
    doc['termux'] = options(doc['termux'])
    options(doc['termux'], 'finished')
    options(doc['termux'], 'plan_ready')
    if doc['schema'] != 1 or doc['poll_seconds'] != 5:
        raise ValueError('unsupported preferences')
    for value in (doc['enabled'], doc['unfocused_only'], doc['clear_on_view'],
                  *doc['events'].values(), doc['termux']['enabled'],
                  doc['termux']['force_vibration'], doc['termux']['toast_short']):
        if type(value) is not bool:
            raise ValueError('invalid preference')
    options = doc['termux']
    if options.get('focus_policy', 'conservative') not in ('conservative', 'terminal'):
        raise ValueError('invalid focus policy')
    if (type(options['vibration_ms']) is not int or not 1 <= options['vibration_ms'] <= 10000
            or type(options['excerpt_chars']) is not int or not 40 <= options['excerpt_chars'] <= 1000
            or options['toast_gravity'] not in ('top', 'middle', 'bottom')):
        raise ValueError('invalid notification preference')
    return doc


def codex_home():
    return Path(os.environ.get('CODEX_HOME', Path.home() / '.codex'))


def installation():
    path = codex_home() / 'dots-notifications.json'
    if os.name == 'nt':
        from codex_attention_native import Windows
        raw = Windows().read_private(path, 16384)
    else:
        with path.open('rb') as stream:
            raw = stream.read(16385)
    if len(raw) > 16384:
        raise ValueError('oversized installation record')
    doc = json.loads(raw)
    if (doc.get('schema') != 1 or doc.get('owner') != 'dots-codex-alerts'
            or doc.get('bridge') != str(Path(__file__).resolve())):
        raise ValueError('unowned installation record')
    return doc


def private(path, directory=False):
    info = path.lstat()
    valid = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    if not valid or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('unsafe private runtime path')


@contextlib.contextmanager
def database(read_only=False):
    if read_only and os.name != 'nt':
        raise ValueError('explicit event inspection and acknowledgement require native Windows')
    root = status.alert_root()
    with contextlib.ExitStack() as guard:
        if os.name == 'nt':
            from codex_attention_native import Windows
            path = guard.enter_context(Windows().runtime(root, create=not read_only))
            if path is None:
                yield None
                return
        else:
            path = root / 'events.sqlite3'
            if read_only and not path.exists():
                yield None
                return
            if not read_only:
                root.mkdir(mode=0o700, parents=True, exist_ok=True)
            private(root, True)
            if not read_only:
                fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
                os.close(fd)
            private(path)
        # Windows read snapshots deny writers at the native handle boundary;
        # immutable mode guarantees SQLite does not create recovery sidecars.
        target = path.as_uri() + '?mode=ro&immutable=1' if read_only else path
        db = sqlite3.connect(target, timeout=1, uri=read_only)
        db.row_factory = sqlite3.Row
        guard.callback(db.close)
        if read_only:
            yield db
            return
        db.execute('PRAGMA secure_delete=ON')
        db.execute('PRAGMA temp_store=MEMORY')
        db.executescript('''
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY, thread TEXT, turn TEXT, request TEXT,
                kind TEXT, created REAL, phase TEXT, message TEXT, seen INTEGER DEFAULT 0,
                resolved INTEGER DEFAULT 0, plan_ready INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS turns (thread TEXT PRIMARY KEY, turn TEXT, stopped INTEGER);
            CREATE TABLE IF NOT EXISTS agents (
                parent TEXT, agent TEXT, turn TEXT, active INTEGER, updated REAL,
                confirmed INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(parent,agent,turn));
            CREATE TABLE IF NOT EXISTS sockets (id TEXT PRIMARY KEY, path TEXT, updated REAL);
            CREATE TABLE IF NOT EXISTS panes (
                socket TEXT, pane TEXT, window TEXT, thread TEXT, state TEXT, focused INTEGER,
                PRIMARY KEY(socket,pane));
            CREATE TABLE IF NOT EXISTS topology (socket TEXT PRIMARY KEY, payload TEXT);
        ''')
        db.execute('BEGIN IMMEDIATE')
        try:
            # Serialize upgrades with event claims, retaining existing IDs and acknowledgements.
            columns = {row['name'] for row in db.execute('PRAGMA table_info(events)')}
            for name, spec in (('plan_ready', 'INTEGER NOT NULL DEFAULT 0'), ('selected', 'INTEGER'),
                               ('visited', 'INTEGER DEFAULT 0'), ('expires', 'REAL'),
                               ('chooser_socket', 'TEXT')):
                if name not in columns:
                    db.execute(f'ALTER TABLE events ADD COLUMN {name} {spec}')
            if not any(row['name'] == 'confirmed' for row in db.execute('PRAGMA table_info(agents)')):
                # Older observations inferred starts from tool calls. Those
                # sessions may never have loaded the matching stop hook.
                db.execute('ALTER TABLE agents ADD COLUMN confirmed INTEGER NOT NULL DEFAULT 0')
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise


def excerpt(kind, text, limit):
    text = ANSI.sub('', text if isinstance(text, str) else '')
    text = ''.join(' ' if c.isspace() else c for c in text if c.isspace() or not unicodedata.category(c).startswith('C'))
    text = ' '.join(text.split())
    result = PREFIXES[kind] + (': ' + text if text else '')
    return result if len(result) <= limit else result[:limit - 1].rstrip() + '…'


def approval_key(tool, args):
    # Descriptions are added by the approval path, not the original tool call.
    args = {key: value for key, value in args.items() if key not in ('description', 'justification')}
    return hashlib.sha256(json.dumps([tool, args], sort_keys=True).encode()).hexdigest()


def normalize(payload, prefs):
    if not isinstance(payload, dict):
        raise ValueError('invalid event')
    thread = payload.get('session_id', payload.get('thread-id', ''))
    turn = payload.get('turn_id', payload.get('turn-id', ''))
    if not isinstance(thread, str) or not IDENTITY.fullmatch(thread):
        return None
    if not isinstance(turn, str) or len(turn) > 160:
        return None
    event = payload.get('hook_event_name', '')
    harness = payload.get('__harness', 'codex')
    if harness not in HARNESSES:
        return None
    # A spawned child shares its parent's session ID, but owns its turn ID.
    # Never apply its prompt, tool or lifecycle changes to the parent's turn.
    agent = payload.get('agent_id')
    if harness == 'codex' and (agent is not None or event in ('SubagentStart', 'SubagentStop')):
        if (not isinstance(agent, str) or not IDENTITY.fullmatch(agent) or agent == thread or not turn
                or event not in ('SubagentStart', 'SubagentStop', 'UserPromptSubmit', 'PreToolUse',
                                 'PostToolUse', 'PermissionRequest')):
            return None
        return dict(thread=thread, turn=turn, kind='agent', agent=agent, signal=event)
    tool = payload.get('tool_name', '').split('.')[-1]
    args = payload.get('tool_input') or {}
    if not isinstance(args, dict):
        args = {}
    request = payload.get('tool_use_id', '')
    if not isinstance(request, str) or len(request) > 256:
        return None
    kind, message = '', ''
    plan_ready = False
    if payload.get('type') == 'agent-turn-complete' and turn:
        kind, message = 'complete', payload.get('last-assistant-message', '')
        plan_ready = harness != 'codex' and payload.get('__plan_ready') is True
        if plan_ready:
            request = 'implementation-choice'
    elif harness != 'codex' and event == 'PlanDismissed' and turn:
        kind, request = 'dismiss', 'implementation-choice'
    elif event == 'PreToolUse' and tool in ('request_user_input', 'request_user_input_async') and request:
        kind = 'choice'
        questions = args.get('questions', [])
        if isinstance(questions, list):
            message = ' / '.join(q.get('question', q.get('title', '')) for q in questions
                                 if isinstance(q, dict) and isinstance(q.get('question', q.get('title', '')), str))
    elif event == 'PermissionRequest' and turn:
        kind, message = 'approval', args.get('description', args.get('justification', ''))
        # Approval hooks have no tool_use_id. Hash args only for identity; never store them.
        request = approval_key(tool, args)
    elif event in ('UserPromptSubmit', 'Interrupt', 'SessionEnd'):
        kind = {'UserPromptSubmit': 'start', 'Interrupt': 'interrupt', 'SessionEnd': 'end'}[event]
    elif event == 'PostToolUse' and tool == 'request_user_input' and request:
        kind = 'answered'
    elif event == 'PostToolUse' and tool != 'request_user_input_async':
        kind, request = 'resolved', approval_key(tool, args)
    else:
        return None
    switch = {'choice': 'choices', 'approval': 'approvals', 'complete': 'completion'}.get(kind)
    if switch and not prefs['events'][switch]:
        return None
    identity = hashlib.sha256(json.dumps([thread, turn, 'complete' if kind == 'dismiss' else kind, request]).encode()).hexdigest()
    if switch and harness != 'codex':
        message = PREFIXES[kind].replace('Codex', HARNESSES[harness], 1)
    elif switch:
        message = excerpt(kind, message, prefs['termux']['excerpt_chars'])
    return dict(id=identity, thread=thread, turn=turn, kind=kind, request=request,
                plan_ready=plan_ready, message=message)


def acknowledge(db, clause, values):
    db.execute("UPDATE events SET phase='ack', message='' WHERE " + clause, values)


def receipt_state(thread):
    if os.name == 'nt':
        return None, False
    # Hooks may run in a shared daemon without TMUX_PANE. Consult only registered
    # sockets, with a combined bound, so a focus change before the next tick does
    # not turn an already-viewed event into a new notification.
    with database() as db:
        servers = db.execute('SELECT id,path FROM sockets WHERE updated>? LIMIT 16', (time.time() - 15,)).fetchall()
    deadline = time.monotonic() + 1
    selected = None
    focused = False
    for server in servers:
        try:
            if status.socket_key(server['path']) != server['id']:
                continue
            rows = snapshot(server['path'], deadline, incoming_thread=thread)
            for row in rows:
                if row['thread'] == thread:
                    selected = bool(selected or row.get('selected', row['focused']))
                    focused |= row['focused']
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
    return selected, focused


def focused_at_receipt(thread):
    return receipt_state(thread)[1]


def conservative(prefs):
    return bool(os.environ.get('TERMUX_VERSION')) and prefs['termux'].get('focus_policy', 'conservative') == 'conservative'


def turn_millis(turn):
    """Return the creation timestamp only for canonical UUIDv7 turn IDs."""
    if not isinstance(turn, str) or not IDENTITY.fullmatch(turn) or turn[14] != '7' or turn[19] not in '89ab':
        return None
    return int(turn[:8] + turn[9:13], 16)


def newer_child_turn(db, parent, agent, current, turn, now):
    # Codex can reuse a stopped child without a second start or prompt hook.
    # Require an observed parent and compare timestamps, never UUID random bits.
    started = turn_millis(turn)
    parent_start = turn_millis(current['turn']) if current else None
    if (started is None or parent_start is None or started <= parent_start
            or not 0 <= int(now * 1000) - started < AGENT_EXPIRE * 1000):
        return False
    history = db.execute('SELECT turn FROM agents WHERE parent=? AND agent=? AND confirmed=1',
                         (parent, agent))
    previous = max((ms for (key,) in history if (ms := turn_millis(key)) is not None), default=None)
    return previous is not None and started > previous


def record_agent(db, event, now):
    """Count distinct active children. Retain stops to ignore delayed duplicates."""
    parent, agent, turn = event['thread'], event['agent'], event['turn']
    current = db.execute('SELECT turn,stopped FROM turns WHERE thread=?', (parent,)).fetchone()
    if current and (current['stopped'] or db.execute(
            "SELECT 1 FROM events WHERE thread=? AND turn=? AND kind='complete'",
            (parent, current['turn'])).fetchone()):
        return
    # The activity timeout must not erase a child's registration or stopped
    # turn IDs. The existing row cap evicts the oldest inactive entries first.
    db.execute('UPDATE agents SET active=0 WHERE active=1 AND updated<?', (now - AGENT_EXPIRE,))
    known = db.execute('SELECT active,updated,confirmed FROM agents WHERE parent=? AND agent=? AND turn=?',
                       (parent, agent, turn)).fetchone()
    signal = event['signal']
    active = signal != 'SubagentStop'
    if known and (not known['active'] or (active and known['confirmed'] and now - known['updated'] < 60)):
        return
    if signal == 'UserPromptSubmit':
        # A previously registered child can receive a follow-up turn.
        if not db.execute('SELECT 1 FROM agents WHERE parent=? AND agent=? AND confirmed=1',
                          (parent, agent)).fetchone():
            return
    elif signal not in ('SubagentStart', 'SubagentStop'):
        if known:
            if known['confirmed']:
                db.execute('UPDATE agents SET updated=? WHERE parent=? AND agent=? AND turn=?',
                           (now, parent, agent, turn))
            return
        if signal != 'PostToolUse' or not newer_child_turn(db, parent, agent, current, turn, now):
            return
    if not known and db.execute('SELECT count(*) FROM agents').fetchone()[0] >= MAX_EVENTS:
        db.execute('DELETE FROM agents WHERE rowid=(SELECT rowid FROM agents ORDER BY active,updated LIMIT 1)')
    if active:
        db.execute('UPDATE agents SET active=0 WHERE parent=? AND agent=? AND turn!=?', (parent, agent, turn))
    db.execute('INSERT OR REPLACE INTO agents (parent,agent,turn,active,updated,confirmed) VALUES (?,?,?,?,?,1)',
               (parent, agent, turn, active, now))


def record(payload, prefs):
    event = normalize(payload, prefs)
    if not event or not prefs['enabled']:
        return
    selected = None
    if event['kind'] == 'complete':
        selected, _ = receipt_state(event['thread'])
    viewed = (not conservative(prefs) and prefs['unfocused_only'] and event['kind'] in ('choice', 'approval')
              and focused_at_receipt(event['thread']))
    with database() as db:
        before = db.total_changes
        store_event(db, event, selected, viewed)
        changed = db.total_changes != before
    if changed and os.name != 'nt':
        wake_workers()


def store_event(db, event, selected, viewed):
    thread, turn, kind = event['thread'], event['turn'], event['kind']
    now = time.time()
    if kind == 'agent':
        record_agent(db, event, now)
        return
    if os.name == 'nt':
        # Native mode has no background delivery worker. Retire expired
        # candidates on the next event without making inspection mutate.
        acknowledge(db, "phase!='ack' AND created<?", (time.time() - EXPIRE,))
    if kind == 'start':
        current = db.execute('SELECT turn FROM turns WHERE thread=?', (thread,)).fetchone()
        if current is None or current['turn'] != turn:
            acknowledge(db, 'thread=?', (thread,))
            db.execute('UPDATE events SET resolved=1 WHERE thread=?', (thread,))
            db.execute('UPDATE agents SET active=0 WHERE parent=?', (thread,))
        db.execute('INSERT OR REPLACE INTO turns VALUES (?,?,0)', (thread, turn))
    elif kind in ('end', 'interrupt'):
        current = db.execute('SELECT turn FROM turns WHERE thread=?', (thread,)).fetchone()
        if turn and current and current['turn'] and current['turn'] != turn:
            return
        acknowledge(db, 'thread=?' + (' AND turn=?' if turn else ''), (thread, turn) if turn else (thread,))
        db.execute('INSERT OR REPLACE INTO turns VALUES (?,?,1)', (thread, turn))
        db.execute('UPDATE events SET resolved=1 WHERE thread=?', (thread,))
        db.execute('UPDATE agents SET active=0 WHERE parent=?', (thread,))
    elif kind == 'dismiss':
        # A dismissal can overtake the asynchronous creation callback.
        acknowledge(db, 'id=?', (event['id'],))
        if db.execute('SELECT count(*) FROM events').fetchone()[0] < MAX_EVENTS:
            db.execute("INSERT OR IGNORE INTO events (id,thread,turn,request,kind,created,phase,message,plan_ready) "
                       "VALUES (:id,:thread,:turn,:request,'complete',:created,'ack','',1)", dict(event,created=now))
    elif kind in ('answered', 'resolved'):
        acknowledge(db, 'thread=? AND request=?', (thread, event['request']))
        db.execute('UPDATE events SET resolved=1 WHERE thread=? AND request=?', (thread, event['request']))
    else:
        current = db.execute('SELECT * FROM turns WHERE thread=?', (thread,)).fetchone()
        if current and (current['stopped'] or (current['turn'] and current['turn'] != turn)):
            return  # Late notification from a superseded or interrupted turn.
        if kind in ('choice','approval') and db.execute(
                "SELECT 1 FROM events WHERE thread=? AND turn=? AND kind='complete' AND request!='implementation-choice'",
                (thread,turn)).fetchone():
            return  # A delayed question cannot reopen a completed turn.
        if kind == 'complete':
            if db.execute('SELECT 1 FROM events WHERE id=?', (event['id'],)).fetchone():
                return
            if db.execute('SELECT 1 FROM agents WHERE agent=? AND updated>=?', (thread, now - AGENT_EXPIRE)).fetchone():
                return
            db.execute('UPDATE agents SET active=0 WHERE parent=?', (thread,))
            if not event['plan_ready']:
                acknowledge(db, 'thread=? AND turn=? AND plan_ready=1', (thread, turn))
            acknowledge(db, "thread=? AND turn=? AND kind IN ('choice','approval')", (thread, turn))
            db.execute("UPDATE events SET resolved=1 WHERE thread=? AND turn=? AND kind IN ('choice','approval')", (thread, turn))
        if kind == 'approval':
            previous = db.execute("SELECT id,resolved FROM events WHERE thread=? AND turn=? AND request=? "
                                  "AND kind='approval' ORDER BY created DESC", (thread, turn, event['request'])).fetchall()
            if previous:
                event['id'] = (hashlib.sha256((event['id'] + ':' + str(len(previous))).encode()).hexdigest()
                               if previous[0]['resolved'] else previous[0]['id'])
        db.execute("DELETE FROM events WHERE phase='ack' AND created<?", (now - 7 * 86400,))
        if db.execute('SELECT count(*) FROM events').fetchone()[0] >= MAX_EVENTS:
            return
        db.execute('INSERT OR IGNORE INTO events (id,thread,turn,request,kind,created,phase,message,selected,plan_ready) '
                   'VALUES (:id,:thread,:turn,:request,:kind,:created,:phase,:message,:selected,:plan_ready)',
                   dict(event, created=now, selected=selected, phase='ack' if viewed else 'candidate',
                        message='' if viewed or os.name == 'nt' else event['message']))


def bounded(command, timeout=1):
    """Discard stderr and bound stdout/time, including any surviving child group."""
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
    deadline, output = time.monotonic() + timeout, bytearray()
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while True:
                if not selector.select(status.remaining(deadline)):
                    continue
                chunk = os.read(process.stdout.fileno(), 4096)
                if not chunk:
                    break
                output.extend(chunk)
                if len(output) > status.MAX_INVENTORY:
                    raise ValueError('oversized command response')
        if process.wait(timeout=status.remaining(deadline)):
            raise ValueError('command failed')
        return bytes(output)
    finally:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        process.stdout.close()


def parse_inventory(raw):
    rows = {}
    for line in raw.decode('ascii').splitlines():
        match = ROW.fullmatch(line)
        if not match or len(rows) >= status.MAX_PANES:
            raise ValueError('invalid pane inventory')
        (window, pane, pid, working, waiting, thinking, thread, session, created,
         active, background, blocked, editor, todo) = match.groups()
        background_wait = background == '1' and blocked != '1'
        wait_only = waiting == '1' and not (background_wait and working == '1')
        row = dict(window=window, pane=pane, pid=int(pid), thread=thread,
                   active=active == '1', background_wait=background_wait, editor_marker=editor or '-',
                   thinking=thinking == '1' and working == '1' and not wait_only,
                   state='waiting' if wait_only else 'working' if working == '1' else 'idle')
        if todo:
            row['todo_marker'] = todo
        memberships = rows.get(pane, {}).get('sessions', [])
        if pane in rows and {k: v for k, v in rows[pane].items() if k != 'sessions'} != row:
            raise ValueError('conflicting pane inventory')
        if session and dict(id=session, created=int(created)) not in memberships:
            memberships.append(dict(id=session, created=int(created)))
        row['sessions'] = memberships
        rows[pane] = row
    return list(rows.values())


def known_threads():
    """Read full event identities without creating or migrating runtime state.

    Include acknowledged events and lifecycle records: filtering to deliverable
    events could conceal a prefix collision. None means the inventory is unsafe
    or exceeds the bound, so shortened titles must stay unmatched.
    """
    root = status.alert_root()
    try:
        private(root, True)
        path = root / 'events.sqlite3'
        private(path)
    except FileNotFoundError:
        return set()
    except (OSError, ValueError):
        return None
    try:
        deadline = time.monotonic() + .1
        with contextlib.closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=.1)) as db:
            db.set_progress_handler(lambda: time.monotonic() >= deadline, 1000)
            rows = db.execute('SELECT thread FROM events UNION SELECT thread FROM turns LIMIT ?',
                              (MAX_EVENTS + 1,)).fetchall()
        if len(rows) > MAX_EVENTS or any(not isinstance(r[0], str) or not IDENTITY.fullmatch(r[0]) for r in rows):
            return None
        return {r[0] for r in rows}
    except (OSError, ValueError, sqlite3.Error):
        return None


def resolve_threads(panes, incoming_thread=None):
    if not any(SHORT_IDENTITY.fullmatch(p['thread']) for p in panes):
        return panes
    threads = known_threads()
    if threads is not None and incoming_thread is not None and IDENTITY.fullmatch(incoming_thread):
        # Focus is checked before inserting the first event for a thread.
        threads.add(incoming_thread)
    prefixes = {}
    for thread in threads or ():
        prefix = thread[:29]
        prefixes[prefix] = '-' if prefix in prefixes else thread
    for pane in panes:
        if not SHORT_IDENTITY.fullmatch(pane['thread']):
            continue
        pane['thread_clipped'] = True  # Recheck the same title form in the optional chooser probe.
        pane['thread'] = prefixes.get(pane['thread'][:-3], '-')
    return panes


def snapshot(socket, deadline=None, topology=None, incoming_thread=None):
    deadline = deadline or time.monotonic() + status.TIMEOUT
    panes = status.inventory(socket, deadline, INVENTORY, parse_inventory)
    records = status.processes(Path('/proc'), deadline) if panes else {}
    clients = bounded(['tmux', '-S', socket, 'list-clients', '-F',
                       '#{client_control_mode} #{client_flags} #{pane_id} #{session_id} #{client_tty} #{window_id} #{client_pid}'],
                      timeout=status.remaining(deadline)).decode('ascii').splitlines()
    focused, selected, attached = set(), set(), []
    for line in clients:
        parts = line.split()
        if parts and parts[0] == '1':
            continue  # Control clients can have no tty or selected pane.
        if (len(parts) not in (6, 7) or parts[0] != '0' or not re.fullmatch('%[0-9]+', parts[2])
                or not re.fullmatch('@[0-9]+', parts[5])):
            raise ValueError('invalid client inventory')
        selected.add(parts[5])
        if parts[0] == '0' and 'focused' in parts[1].split(','):
            focused.add(parts[2])
        tty = parts[4].removeprefix('/dev/')
        if len(parts) == 7 and (HERE / 'agent_client_identity.py').is_file():
            from agent_client_identity import original_tty
            tty = original_tty(socket, parts[6], parts[4]).removeprefix('/dev/') or tty
        if parts[0] == '0' and attention.ID.fullmatch(parts[3]) and attention.TTY.fullmatch(tty):
            attached.append(dict(session=parts[3], tty=tty))
    if conservative(preferences()):
        focused.clear()
    if topology is not None:
        topology.update(clients=attached, tabs=[])
    candidates = [(row['window'], row['pid'], row['state'], row['pane']) for row in panes]
    codex = {p['pane'] for p in status.foreground_panes(candidates, records, None, deadline)}
    detected = [dict(row, harness='codex') for row in panes if row['pane'] in codex]
    resolved = resolve_threads(detected, incoming_thread)
    if harness_events is not None:
        external = harness_events.panes(socket, panes, records, deadline=deadline)
        resolved.extend(p for p in external if p['pane'] not in codex)
    for row in resolved:
        row.update(focused=row['pane'] in focused, selected=row['window'] in selected)
        parent = records.get(row['pid'])
        if parent and row['harness'] == 'codex':
            row.update(status.editor_identity(row['editor_marker'], records,
                                              (parent['foreground'], parent['tty'])))
            if status.todo_identity(socket, row, records, row['thread']):
                row['todo'] = True
    status.remaining(deadline)
    return resolved


def termux_tabs():
    if not os.environ.get('TERMUX_VERSION'):
        return []
    script = HERE.parents[1] / 'profiles/termux/bin/termux-sessions'
    try:
        doc = json.loads(bounded([sys.executable, '-B', str(script), '--json'], timeout=2))
        if len(doc['sessions']) > 256:
            return []
        tabs = []
        for tab in doc['sessions']:
            if type(tab['pid']) is not int or not attention.TTY.fullmatch(tab['tty']):
                return []
            tabs.append(dict(pid=tab['pid'], tty=tab['tty'], started=attention.tab_identity(tab['pid'])))
        return tabs
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError):
        return []


def atomic_snapshot(key, windows, now, *, alert_types=None, questions=(), plan_ready=()):
    atomic_document(key, dict(time=now, windows=sorted(windows),
                              alert_types=alert_types or {}, questions=sorted(questions),
                              plan_ready=sorted(plan_ready)))


def atomic_document(key, document):
    root = status.alert_root()
    fd, name = tempfile.mkstemp(prefix='.snapshot-', dir=root)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(document, stream)
        os.replace(name, root / (key + '.json'))
    finally:
        Path(name).unlink(missing_ok=True)


def notification_kind(kind, plan_ready):
    if kind == 'complete':
        return 'plan_ready' if plan_ready else 'finished'
    return 'regular'


def toast_message(event, kind, termux, matches, topology):
    """Format at claim time, after a completed turn can become Plan ready."""
    from codex_notifications import options
    compact = options(termux, kind)['toast_format'] == 'compact'
    location = ''
    harness = None
    for match in matches:
        graph = topology.get(match['socket'], {})
        pane = next((p for p in graph.get('panes', []) if p['pane'] == match['pane']), None)
        if not pane:
            continue
        harness = pane.get('harness', 'codex')
        if compact and harness == 'codex':
            break
        if pane['sessions']:
            sid = pane['sessions'][0]['id']
            location = f"tmux {match['socket'][:6]}:{sid}/{match['window']}/{match['pane']}"
            owners = {c['tty'] for c in graph.get('clients', []) if c['session'] == sid}
            numbers = [str(i) for i, t in enumerate(graph.get('tabs', []), 1) if t['tty'] in owners]
            if numbers:
                location = 'Termux ' + ','.join(numbers) + ' · ' + location
            break
    if compact and harness in (None, 'codex'):
        return 'Codex plan ready' if kind == 'plan_ready' else PREFIXES[event['kind']]
    message = (location + ' · ' if location else '') + event['message']
    limit = termux['excerpt_chars']
    return message if len(message) <= limit else message[:limit - 1].rstrip() + '…'


def flash_seconds():
    try:
        controls = status.read_preferences().get('options', {}).get('indicators', {})
        value = controls.get('finished', {}).get('seconds')
        if type(value) is int and 1 <= value <= 60:
            return value
    except (OSError, ValueError, AttributeError, RecursionError):
        pass
    return 2


def reconcile(db, prefs, now, deliver=True, *, typed=False, observed_socket=None, choosers=None,
              observed=(), selected=(), sampled=None, deadlines=None):
    """All claims and acknowledgements serialize across server workers."""
    db.execute('DELETE FROM panes WHERE socket IN (SELECT id FROM sockets WHERE updated<?)', (now - 15,))
    db.execute('DELETE FROM sockets WHERE updated<?', (now - 15,))
    db.execute('DELETE FROM topology WHERE socket NOT IN (SELECT id FROM sockets)')
    views = list(db.execute('SELECT * FROM panes'))
    topology = {r['socket']: json.loads(r['payload']) for r in db.execute('SELECT * FROM topology')}
    # Topology holds only the last validated sightings per socket. A second
    # client looking at the same thread cannot dismiss someone else's picker.
    chooser_threads = {key: set(graph.pop('choosers', ())) for key, graph in topology.items()}
    notifications = []
    sampled = now if sampled is None else sampled
    duration = None
    acknowledge(db, "phase='alert' AND kind='complete' AND plan_ready=0 AND expires<=?", (now,))
    # seen=2 records a confirmed waiting request, independently of unread phase.
    # Once waiting ends, it cannot reappear during a later request in this turn.
    questions = set()
    for request in db.execute("SELECT * FROM events WHERE kind IN ('choice','approval') AND resolved=0").fetchall():
        matches = [v for v in views if v['thread'] == request['thread']]
        waiting = any(v['state'] == 'waiting' for v in matches)
        if (not prefs['enabled'] or (request['seen'] == 2 and not waiting)
                or (request['seen'] and not matches)
                or (request['seen'] != 2 and now - request['created'] > EXPIRE)):
            db.execute('UPDATE events SET resolved=1 WHERE id=?', (request['id'],))
            acknowledge(db, 'id=?', (request['id'],))
        elif waiting:
            db.execute('UPDATE events SET seen=2 WHERE id=?', (request['id'],))
            questions.add(request['thread'])
    for event in db.execute("SELECT * FROM events WHERE phase!='ack' ORDER BY created,id").fetchall():
        matches = [v for v in views if v['thread'] == event['thread']]
        complete = event['kind'] == 'complete'
        focused = not complete and not conservative(prefs) and any(v['focused'] for v in matches)
        waiting = any(v['state'] == 'waiting' for v in matches)
        if ((focused and (prefs['clear_on_view'] or (event['phase'] == 'candidate' and prefs['unfocused_only'])))
                or (event['seen'] and not matches)
                or (event['phase'] == 'candidate' and now - event['created'] > EXPIRE)
                or (event['phase'] == 'alert' and event['kind'] != 'complete' and not waiting)
                or not prefs['enabled']):
            acknowledge(db, 'id=?', (event['id'],))
            continue
        plan_ready = bool(event['plan_ready'])
        expires = None
        visible = True
        if complete:
            # No worker may claim an event from a cached view of another socket.
            if observed_socket is not None:
                matches = [v for v in matches if v['socket'] == observed_socket]
            if not matches or sampled < event['created']:
                continue
            here = any(v['window'] in selected for v in matches)
            ready = [v for v in matches if v['pane'] in (choosers or ())]
            if event['phase'] == 'alert':
                if plan_ready:
                    # Failed probes and another client's stale observations cannot
                    # dismiss a chooser. Explicit acknowledgement leaves it yellow.
                    elsewhere = next((key for key, threads in chooser_threads.items()
                                      if key != observed_socket and event['thread'] in threads), None)
                    owner = event['chooser_socket']
                    owner_here = owner in (None, observed_socket) or not any(
                        v['thread'] == event['thread'] and v['socket'] == owner for v in views)
                    if not ready and owner_here and all(v['pane'] in observed for v in matches):
                        if elsewhere:
                            db.execute('UPDATE events SET chooser_socket=? WHERE id=?', (elsewhere, event['id']))
                        else:
                            acknowledge(db, 'id=?', (event['id'],))
                    elif deadlines is not None and ready:
                        deadlines.append(now + 1)
                elif here and event['expires'] is None:
                    acknowledge(db, 'id=?', (event['id'],))
                continue
            initially_selected = event['selected'] if event['selected'] is not None else here
            visited = bool(event['visited'] or (here and not initially_selected))
            db.execute('UPDATE events SET selected=?,visited=?,seen=1 WHERE id=?',
                       (initially_selected, visited, event['id']))
            if not deliver:
                continue
            if ready:
                plan_ready = True
                matches = ready
                if deadlines is not None:
                    deadlines.append(now + 1)
            elif not plan_ready and choosers is not None and sampled - event['created'] < CHOOSER_GRACE:
                if deadlines is not None:
                    deadlines.append(event['created'] + CHOOSER_GRACE)
                continue
            if not plan_ready:
                if initially_selected:
                    if duration is None:
                        duration = flash_seconds()
                    expires = now + duration
                else:
                    visible = not visited
        elif event['phase'] == 'candidate' and observed_socket is not None:
            matches = [v for v in matches if v['socket'] == observed_socket and v['state'] == 'waiting']
            if sampled < event['created']:
                continue
        if matches and event['phase'] == 'candidate' and deliver and (complete or waiting):
            # A switch before first publication can consume the visual alert.
            # Its device claim is independent and still made exactly once.
            db.execute("UPDATE events SET phase=?,message='',seen=max(seen,1),plan_ready=?,expires=?,"
                       "chooser_socket=? WHERE id=?",
                       ('alert' if visible else 'ack', plan_ready, expires,
                        observed_socket if plan_ready else None, event['id']))
            kind = notification_kind(event['kind'], plan_ready)
            message = toast_message(event, kind, prefs['termux'], matches, topology)
            notifications.append(dict(message=message, kind=kind) if typed else message)
        elif matches:
            db.execute('UPDATE events SET seen=max(seen,1) WHERE id=?', (event['id'],))
    counts = dict(db.execute('SELECT parent,count(DISTINCT agent) FROM agents '
                             'WHERE confirmed=1 AND active=1 AND updated BETWEEN ? AND ? GROUP BY parent',
                             (now - AGENT_EXPIRE, now)))
    alerted = {}
    for row in db.execute("SELECT thread,kind,plan_ready FROM events WHERE phase='alert'"):
        kind = notification_kind(row['kind'], row['plan_ready'])
        alerted[row['thread']] = attention.alert_type((alerted.get(row['thread']), kind))
    changed, servers = [], []
    for server in db.execute('SELECT * FROM sockets ORDER BY id'):
        local = [v for v in views if v['socket'] == server['id']]
        windows = {v['window'] for v in local if v['thread'] in alerted}
        question_windows = {v['window'] for v in local if v['thread'] in questions and v['state']=='waiting'}
        types = {window: attention.alert_type([alerted.get(v['thread']) for v in local if v['window']==window],
                                             question=window in question_windows) for window in windows}
        ready_windows = {window for window in windows if types[window] == 'plan_ready'}
        types.update(dict.fromkeys(ready_windows, 'finished'))  # Compatibility with older renderers.
        path = status.alert_root() / (server['id'] + '.json')
        try:
            previous = json.loads(path.read_text())
        except (OSError, ValueError, KeyError):
            previous = {}
        atomic_snapshot(server['id'], windows, now, alert_types=types, questions=question_windows,
                        plan_ready=ready_windows)
        if (set(previous.get('windows', [])) != windows or previous.get('alert_types') != types
                or set(previous.get('plan_ready', [])) != ready_windows
                or set(previous.get('questions', [])) != question_windows):
            changed.append(server['path'])
        graph = topology.get(server['id'])
        if graph is not None:
            for pane in graph['panes']:
                pane['attention'] = pane['thread'] in alerted
                pane['question'] = pane['thread'] in questions and (pane['state']=='waiting' or pane.get('background_wait',False))
                if pane.get('harness','codex') == 'codex':
                    pane['subagents'] = counts.get(pane['thread'], 0)
                kind = alerted.get(pane['thread'])
                pane['plan_ready'] = kind == 'plan_ready'
                pane['alert_type'] = 'finished' if pane['plan_ready'] else kind
            servers.append(dict(graph, key=server['id'], socket=server['path'], updated=server['updated']))
    # The aggregate's per-server timestamps prevent another worker from keeping
    # stale observations alive. No excerpts are published to renderers.
    document = dict(schema=1, time=now, servers=servers[:16])
    path = status.alert_root() / 'overview.json'
    try:
        previous = json.loads(path.read_text())['servers']
    except (OSError, ValueError, KeyError):
        previous = []
    def content(items):
        # A mode switch redraws its own pane immediately. Other tabs can read
        # the next snapshot without restarting every server's status jobs.
        return [dict(s, updated=0, panes=[dict(p, editor=True) if p.get('editor') else p
                                        for p in s.get('panes', ())]) for s in items]
    atomic_document('overview', document)
    if content(previous) != content(document['servers']):
        changed = [s['path'] for s in db.execute('SELECT path FROM sockets')]
    return notifications, changed


def colors(prefs, kind='regular'):
    try:
        path = status.alert_root().parent / 'current/theme/palette.json'
        with path.open('rb') as stream:
            data = stream.read(262145)
        if len(data) > 262144:
            raise ValueError('oversized palette')
        palette = json.loads(data)
    except (OSError, ValueError, KeyError, TypeError):
        palette = {}
    from codex_toast import color, background
    from codex_notifications import options as notification_options
    options = notification_options(prefs['termux'], kind)
    return (background(color(options['toast_background'], palette, HERE.parents[1], '#000000'),options.get('toast_background_opacity',100)),
            color(options['toast_foreground'], palette, HERE.parents[1], '#00ff00' if kind=='finished' else '#ffff00'))


def reap_vibrations():
    VIBRATIONS[:]=[process for process in VIBRATIONS if process.poll() is None]


def notify_device(message, prefs, *, wait=False, kind='regular'):
    """Deliver independently; Debug can wait for and report the complete pattern."""
    from codex_vibration import values, run
    from concurrent.futures import ThreadPoolExecutor
    from codex_notifications import options as notification_options
    options = notification_options(prefs['termux'], kind)
    if os.name=='nt' or not os.environ.get('TERMUX_VERSION'):
        return {name:dict(status='unavailable',reason='Termux is required') for name in ('toast','vibrate')}
    if not options['enabled']:
        return {name:dict(status='skipped',reason='Termux alerts are disabled') for name in ('toast','vibrate')}
    settings=values(options)
    reap_vibrations()
    background, foreground = colors(prefs, kind)
    toast=['termux-toast','-b',background,'-c',foreground,'-g',options['toast_gravity']]+(
        ['-s'] if options['toast_short'] else [])+['--',message]
    cancel=threading.Event()
    def attempt(kind):
        if kind=='vibrate' and not settings['count']: return run(settings,bounded)
        command='termux-toast' if kind=='toast' else 'termux-vibrate'
        if not shutil.which(command): return dict(status='unavailable',reason=command+' is not installed')
        try:
            if kind=='toast':
                bounded(toast,timeout=5)
                return dict(status='sent',attempted=1,sent=1)
            if settings['count']==1 or wait:
                return run(settings,bounded,cancel=cancel)
            process=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'vibrate',json.dumps(settings)],
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                start_new_session=True,close_fds=True)
            VIBRATIONS.append(process)
            return dict(status='started',requested=settings['count'])
        except (OSError, ValueError, subprocess.SubprocessError):
            return dict(status='failed',reason=command+' request failed or timed out')
    # Real Android IPC can exceed two seconds. Start both requests together so
    # a slow or repeated vibration does not delay the toast. Only Debug waits
    # for a whole pattern; the normal worker hands repeats to a finite helper.
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs={kind:pool.submit(attempt,kind) for kind in ('toast','vibrate')}
        try: return {kind:job.result() for kind,job in jobs.items()}
        except BaseException:
            cancel.set()
            raise


def tick(socket, prefs, deliver=True, *, deadlines=None, schedule=None):
    reap_vibrations()
    key, sampled = status.socket_key(socket), time.time()
    graph = {}
    deadline = time.monotonic() + status.TIMEOUT
    panes = snapshot(socket, deadline, topology=graph)
    selected = {p['window'] for p in panes if p.get('selected', False)}
    codex = [p for p in panes if p.get('harness', 'codex') == 'codex' and not p.get('editor')]
    enabled = bool(codex) and status.plan_enabled()
    observed = set()
    signals = (status.plan_signals(socket, deadline, codex, enabled=True, idle_footer=True, observed=observed)
               if enabled else {})
    for row in panes:
        if row.get('harness', 'codex') != 'codex':
            observed.add(row['pane'])
            if row.get('plan_ready'):
                signals[row['pane']] = 'plan_ready'
    choosers = {pane for pane, signal in signals.items() if signal == 'plan_ready'} if enabled or observed else None
    graph['tabs'] = termux_tabs()
    graph['choosers'] = [p['thread'] for p in panes if p['pane'] in (choosers or ())]
    show_editor = any(p.get('editor') for p in panes) and status.indicator_enabled('editor')
    graph['panes'] = [dict(pane=p['pane'], window=p['window'], thread=p['thread'],
                           harness=p.get('harness', 'codex'), active=p.get('active', False),
                           subagents=p.get('subagents', 0), thinking=p.get('thinking', False),
                           background_wait=p.get('background_wait', False),
                           plan=p.get('plan', False) or signals.get(p['pane']) in ('plan', 'plan_ready'),
                           state=p['state'], sessions=p['sessions']) for p in panes]
    for source, target in zip(panes, graph['panes']):
        if source.get('editor') and show_editor:
            target['editor'] = source['editor']
        # A hidden editor is still editing, never an idle Todo check.
        if source.get('todo') and (not source.get('editor') or show_editor):
            target['todo'] = True
    with database() as db:
        # A slow inventory must not overwrite a newer selection hook.
        if key != status.socket_key(socket):
            return
        previous = db.execute('SELECT updated FROM sockets WHERE id=?', (key,)).fetchone()
        if previous and previous['updated'] > sampled:
            if deadlines is not None:
                deadlines.append(time.time() + .1)
            return
        db.execute('INSERT OR REPLACE INTO sockets VALUES (?,?,?)', (key, socket, sampled))
        db.execute('DELETE FROM panes WHERE socket=?', (key,))
        db.execute('INSERT OR REPLACE INTO topology VALUES (?,?)', (key, json.dumps(graph)))
        db.executemany('INSERT INTO panes VALUES (?,?,?,?,?,?)',
                       [(key, p['pane'], p['window'], p['thread'],
                         'waiting' if p.get('background_wait') else p['state'], int(p['focused'])) for p in panes])
        notifications, changed = reconcile(db, prefs, time.time(), deliver, typed=True,
                                           observed_socket=key, choosers=choosers, observed=observed,
                                           selected=selected, sampled=sampled, deadlines=deadlines)
        if schedule:
            expiry = next_expiry(db)
    if schedule:
        schedule(expiry)
    refresh(changed)
    for notification in notifications:
        notify_device(notification['message'], prefs, kind=notification['kind'])


def refresh(changed, timeout=1):
    # A forced refresh restarts every #() on every format expansion, even
    # pending reads of the same job. Setting one option schedules a redraw
    # for attached clients. Only the inventory and tab jobs use the revision.
    for server in dict.fromkeys(changed):
        try:
            bounded(['tmux', '-S', server, 'set-option', '-g', '@dots-status-revision',
                     str(time.monotonic_ns())], timeout=timeout)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass


def acknowledge_pane(socket, pane, client=None, thread=None):
    if not attention.PANE.fullmatch(pane or ''):
        raise ValueError('invalid pane')
    if client is not None:
        rows = bounded(['tmux', '-S', socket, 'list-clients', '-F', '#{client_name}\t#{pane_id}']).decode().splitlines()
        if f'{client}\t{pane}' not in rows or any(c in client for c in '\r\n\t'):
            raise ValueError('invoking client changed')
    row = next((p for p in snapshot(socket) if p['pane'] == pane), None)
    if not row or row['thread'] == '-' or (thread is not None and row['thread'] != thread):
        raise ValueError('Codex pane changed or thread identity unavailable')
    with database() as db:
        acknowledge(db, "thread=? AND plan_ready=0 AND (kind!='complete' OR phase='alert')", (row['thread'],))
        db.execute("UPDATE events SET visited=1, selected=0 WHERE thread=? AND phase='candidate' AND kind='complete'",
                   (row['thread'],))
    tick(socket, preferences(), deliver=False)


def pending(now=None):
    """Noncreating metadata snapshot, never event excerpts or tool arguments."""
    now = time.time() if now is None else now
    with database(read_only=True) as db:
        if db is None:
            return []
        return [dict(row) for row in db.execute(
            "SELECT id,thread,kind,created,phase FROM events WHERE phase!='ack' AND created>=? AND created<=? "
            "ORDER BY created,id LIMIT ?", (now - EXPIRE, now, MAX_EVENTS))]


def acknowledge_event(thread, event, now=None):
    """Explicitly acknowledge exactly one observed event, never a whole thread."""
    if not IDENTITY.fullmatch(thread or '') or not re.fullmatch(r'[0-9a-f]{64}', event or ''):
        raise ValueError('invalid exact event identity')
    now = time.time() if now is None else now
    # Check that state exists without creating an empty queue on a typo.
    with database(read_only=True) as db:
        if db is None:
            raise ValueError('attention event is unavailable')
    with database() as db:
        row = db.execute('SELECT thread,created,phase FROM events WHERE id=?', (event,)).fetchone()
        if not row or row['thread'] != thread or not 0 <= now - row['created'] <= EXPIRE:
            raise ValueError('attention event changed or expired')
        if row['phase'] == 'ack':
            return False
        acknowledge(db, 'id=? AND thread=?', (event, thread))
        return True


def next_expiry(db):
    return db.execute("SELECT min(expires) FROM events WHERE phase='alert' AND plan_ready=0").fetchone()[0]


def expire_flashes(prefs):
    """Publish only claims whose own timer elapsed. No pane scan or device calls."""
    now = time.time()
    with database() as db:
        expiry = next_expiry(db)
        if expiry is None or expiry > now:
            return expiry
        _, changed = reconcile(db, prefs, now, deliver=False, observed_socket='')
        pending = next_expiry(db)
    refresh(changed)
    return pending


class FlashTimer:
    """One short-lived timer per worker, independent of polling and Android IPC."""
    def __init__(self):
        self.lock = threading.Lock()
        self.timer = None
        self.closed = False

    def schedule(self, expiry):
        with self.lock:
            if self.closed or expiry is None:
                return
            if self.timer is not None:
                if self.expiry <= expiry:
                    return
                self.timer.cancel()
            self.expiry = expiry
            self.timer = threading.Timer(max(0, expiry - time.time()), self.fire)
            self.timer.daemon = True
            self.timer.start()

    def fire(self):
        with self.lock:
            if self.closed or self.timer is not threading.current_thread():
                return
            self.timer = None
        try:
            installation()
            self.schedule(expire_flashes(preferences()))
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError):
            pass  # The next ordinary worker tick also expires overdue events.

    def close(self):
        with self.lock:
            self.closed = True
            if self.timer is not None:
                self.timer.cancel()


def wake_pipe(path, flags):
    """Use only same-user private FIFOs, including after a worker replacement."""
    expected = path.lstat()
    if not stat.S_ISFIFO(expected.st_mode) or expected.st_uid != os.getuid() or expected.st_mode & 0o077:
        raise ValueError('unsafe wake pipe')
    fd = os.open(path, flags | os.O_NONBLOCK | os.O_NOFOLLOW)
    info = os.fstat(fd)
    if not os.path.samestat(info, expected):
        os.close(fd)
        raise ValueError('unsafe wake pipe')
    return fd


def wake_workers():
    """A single byte requests fresh inventory. Empty or full pipes need no retry."""
    try:
        root = status.alert_root()
        private(root, True)
        for path in root.glob('*.wake'):
            if not re.fullmatch('[a-f0-9]{64}', path.stem):
                continue
            try:
                fd = wake_pipe(path, os.O_WRONLY)
                try:
                    os.write(fd, b'1')
                finally:
                    os.close(fd)
            except (OSError, ValueError):
                continue
    except (OSError, ValueError):
        pass


@contextlib.contextmanager
def worker_wait(key):
    """Fall back to ordinary polling on filesystems without FIFO support."""
    with contextlib.ExitStack() as stack:
        try:
            path = status.alert_root() / (key + '.wake')
            with contextlib.suppress(FileExistsError):
                os.mkfifo(path, 0o600)
            fd = wake_pipe(path, os.O_RDWR)
            stack.callback(os.close, fd)
            selector = stack.enter_context(selectors.DefaultSelector())
            selector.register(fd, selectors.EVENT_READ)
        except (OSError, ValueError):
            yield time.sleep
            return
        def wait(seconds):
            if selector.select(seconds):
                os.read(fd, 65536)
        yield wait


def watch(socket):
    import fcntl  # Unix adapter; Windows imports and pure tests remain usable.
    key = status.socket_key(socket)
    with database():
        pass
    fd = os.open(status.alert_root() / (key + '.lock'), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock, contextlib.ExitStack() as stack:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        wait = stack.enter_context(worker_wait(key))
        schedule = stack.enter_context(contextlib.closing(FlashTimer())).schedule
        while True:
            reap_vibrations()
            deadlines = []
            try:
                installation()
                if status.socket_key(socket) != key:
                    return
                prefs = preferences()
                tick(socket, prefs, deadlines=deadlines, schedule=schedule)
            except FileNotFoundError:
                return
            except (OSError, ValueError, KeyError, TypeError, IndexError, sqlite3.Error, subprocess.SubprocessError):
                # No fabricated completion/notification; the snapshot expires.
                pass
            wait(min(5, max(.025, min(deadlines) - time.time())) if deadlines else 5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['hook', 'notify', 'start', 'watch', 'ack', 'ack-pane', 'vibrate', 'context', 'pending', 'ack-event'])
    parser.add_argument('payload', nargs='?')
    parser.add_argument('--socket')
    parser.add_argument('--pane')
    parser.add_argument('--client')
    parser.add_argument('--thread')
    parser.add_argument('--event')
    args = parser.parse_args()
    if os.name != 'nt':
        os.umask(0o077)
    try:
        if args.mode == 'context':
            if os.name == 'nt':
                from codex_attention_native import context
                document = context()
            else:
                from platform_info import detect
                document = dict(schema=1, platform=detect()['platform'], adapter='tmux',
                                focused=None, reason='Use existing tmux topology and focus policy.')
            print(json.dumps(document))
            return
        if args.mode == 'pending':
            print(json.dumps(dict(schema=1, events=pending(), delivery='none' if os.name == 'nt' else 'existing-platform-policy')))
            return
        if os.name == 'nt' and args.mode not in ('hook', 'notify', 'ack-event'):
            return  # No fabricated tmux/Android consumer on Windows.
        if args.mode=='vibrate':
            if not os.environ.get('TERMUX_VERSION') or not args.payload or len(args.payload)>1024: return
            from codex_vibration import run
            run(json.loads(args.payload),bounded)
            return
        installed = installation()
        prefs = preferences()
        if args.mode == 'ack-event':
            changed = acknowledge_event(args.thread, args.event)
            print(json.dumps(dict(schema=1, changed=changed)))
            return
        if args.mode in ('hook', 'notify'):
            raw = args.payload.encode() if args.mode == 'notify' and args.payload else sys.stdin.buffer.read(MAX_INPUT + 1)
            if len(raw) > MAX_INPUT:
                return
            payload = json.loads(raw)
            if (args.mode == 'hook' and isinstance(payload, dict)
                    and payload.get('hook_event_name') == 'PostCompact'):
                if os.name != 'nt' and prefs['enabled']:
                    try:
                        from codex_compactions import observe
                    except ImportError:
                        return
                    observe(payload, database)
                return
            try:
                record(payload, prefs)
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError):
                pass  # An unavailable queue must not suppress an existing notifier.
            if os.name != 'nt' and args.mode == 'notify' and installed.get('previous_notify'):
                try:
                    bounded([*installed['previous_notify'], raw.decode()], timeout=3)
                except (OSError, ValueError, subprocess.SubprocessError):
                    pass
        elif args.socket and args.mode == 'start':
            subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()), 'watch', '--socket', args.socket],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True, close_fds=True)
        elif args.socket and args.mode == 'watch':
            watch(args.socket)
        elif args.socket and args.mode == 'ack':
            tick(args.socket, prefs, deliver=False)
        elif args.socket and args.mode == 'ack-pane':
            acknowledge_pane(args.socket, args.pane, args.client, args.thread)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, sqlite3.Error, subprocess.SubprocessError):
        if args.mode in ('context', 'pending', 'ack-event'):
            print('Codex attention state unavailable or identity changed.', file=sys.stderr)
            return 1
        pass  # Hooks are observational and never print potentially private input.


if __name__ == '__main__':
    raise SystemExit(main())
