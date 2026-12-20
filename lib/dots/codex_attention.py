"""Read-only, bounded Codex topology snapshots shared by status and menus."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

TTL = 15
MAX_BYTES = 1048576
ID = re.compile(r'\$[0-9]+\Z')
PANE = re.compile(r'%[0-9]+\Z')
WINDOW = re.compile(r'@[0-9]+\Z')
THREAD = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\Z')
TTY = re.compile(r'pts/[0-9]+\Z')
PRIORITY = {'idle': 0, 'waiting': 1, 'working': 2}


def alert_type(kinds, *, question=False):
    """One alert style per group; a pending question always retains red priority."""
    kinds = set(kinds) - {None, ''}
    if not kinds:
        return None
    if question or 'regular' in kinds:
        return 'regular'
    return 'plan_ready' if 'plan_ready' in kinds else 'finished'


def pane_alert_type(pane):
    """Older readers see Plan completions as ordinary finished attention."""
    if not pane['attention']:
        return None
    if pane.get('plan_ready'):
        return 'plan_ready'
    return pane.get('alert_type') or 'regular'


def display_state(value):
    if value.get('question'):
        return 'question'
    state = value.get('state', 'idle')
    if state == 'working':
        if value.get('plan'):
            return 'plan'
        if value.get('thinking'):
            return 'thinking'
    return state


def pane_rank(pane):
    """Choose a single indicator owner, independent of list-panes order."""
    kind = pane_alert_type(pane)
    state = pane['state']
    if pane.get('question') or kind == 'regular':
        priority = 8
    elif kind == 'plan_ready':
        priority = 7
    elif kind == 'finished':
        priority = 6
    elif pane.get('editor'):
        priority = 5
    elif state != 'idle' and pane.get('plan'):
        priority = 4
    elif state == 'working':
        priority = 2 if pane.get('thinking') else 3
    else:
        priority = int(state == 'waiting')
    return (priority, bool(pane.get('plan')) if state == 'idle' and not priority else False,
            bool(pane.get('active')), -int((pane.get('pane') or '%0')[1:]))


def marker_fields(pane):
    return {k: pane[k] for k in ('state', 'plan', 'thinking', 'question', 'harness',
                                 'background_wait', 'subagents', 'editor', 'todo') if k in pane}


def todo_idle(value):
    """A quiet Todo launch may show a check without claiming a completion."""
    return (value.get('todo') is True and value.get('harness', 'codex') == 'codex'
            and value.get('state') == 'idle'
            and not any(value.get(name) for name in ('editor', 'editor_pid', 'background_wait',
                                                     'subagents', 'question', 'attention', 'thinking')))


def root():
    if os.name == 'nt':
        from files.file_platform import state_root
        return state_root() / 'codex-alerts'
    path = Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / 'dots/codex-alerts'
    if not path.is_absolute():
        raise ValueError('state root must be absolute')
    return path


def socket_key(socket):
    info = Path(socket).stat()
    return hashlib.sha256(f'{socket}:{info.st_dev}:{info.st_ino}'.encode()).hexdigest()


def todo_marker(socket, pane, thread, pid, started):
    """Bind a launcher to one server, pane and thread without exposing the thread in options."""
    digest = hashlib.sha256(f'{socket_key(socket)}:{pane}:{thread}'.encode()).hexdigest()
    return f'{pid}:{started}:{digest}'


def tab_identity(pid, proc=Path('/proc')):
    """Recheck identity without reading argv, environment or terminal contents."""
    path = proc / str(pid)
    if path.stat().st_uid != os.getuid():
        raise ValueError('foreign process')
    with (path / 'stat').open('rb') as stream:
        raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError('oversized process')
    fields = raw[raw.rindex(b')') + 2:].split()
    if (int(raw[:raw.index(b'(')]) != pid or int(fields[3]) != pid
            or int(fields[4]) == 0 or fields[0] in (b'Z', b'X', b'x')):
        raise ValueError('invalid tab leader')
    return int(fields[19])


def load(now=None):
    """Unavailable/old snapshots have no effect on normal status or data APIs."""
    now = time.time() if now is None else now
    try:
        directory = root()
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            return []
        fd = os.open(directory / 'overview.json', os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                return []
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return []
        doc = json.loads(raw)
        if doc['schema'] != 1 or not 0 <= now - doc['time'] <= TTL or len(doc['servers']) > 16:
            return []
        servers = []
        for server in doc['servers']:
            if not 0 <= now - server['updated'] <= TTL:
                continue
            if not isinstance(server['socket'], str) or not Path(server['socket']).is_absolute():
                raise ValueError('invalid socket')
            try:
                if socket_key(server['socket']) != server['key']:
                    continue
            except OSError:
                continue
            if len(server['panes']) > 2048 or len(server['clients']) > 64 or len(server['tabs']) > 256:
                raise ValueError('oversized topology')
            for pane in server['panes']:
                if 'editor' in pane:
                    from harness_indicators import MODES
                    if pane['editor'] not in MODES or pane.get('harness', 'codex') != 'codex':
                        raise ValueError('invalid editor')
                if (not PANE.fullmatch(pane['pane']) or not WINDOW.fullmatch(pane['window'])
                        or pane['state'] not in PRIORITY or type(pane['attention']) is not bool
                        or any(type(pane.get(key, False)) is not bool
                               for key in ('question', 'thinking', 'plan', 'plan_ready', 'active', 'background_wait', 'todo'))
                        or (pane.get('todo') and (pane.get('harness', 'codex') != 'codex' or pane['thread'] == '-'))
                        or pane.get('harness', 'codex') not in ('codex','claude','pi')
                        or type(pane.get('subagents', 0)) is not int or not 0 <= pane.get('subagents', 0) <= 4096
                        or (pane.get('thinking') and pane['state'] == 'idle')
                        or (pane.get('plan_ready') and (not pane['attention'] or pane.get('alert_type') != 'finished'))
                        or pane.get('alert_type') not in (None,'regular','finished')
                        or (pane['thread'] != '-' and not THREAD.fullmatch(pane['thread']))
                        or len(pane['sessions']) > 256):
                    raise ValueError('invalid pane')
                for session in pane['sessions']:
                    if not ID.fullmatch(session['id']) or type(session['created']) is not int:
                        raise ValueError('invalid session')
            for client in server['clients']:
                if not ID.fullmatch(client['session']) or not TTY.fullmatch(client['tty']):
                    raise ValueError('invalid client')
            for tab in server['tabs']:
                if (type(tab['pid']) is not int or tab['pid'] <= 0 or type(tab['started']) is not int
                        or not TTY.fullmatch(tab['tty'])):
                    raise ValueError('invalid tab')
            servers.append(server)
        return servers
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def live_tabs(server, proc=Path('/proc')):
    result = {}
    for tab in server['tabs']:
        try:
            if tab_identity(tab['pid'], proc) == tab['started']:
                result[tab['tty']] = tab
        except (OSError, ValueError, IndexError):
            continue
    return result


def sessions(servers):
    """One stable record per server/session; linked panes do not inflate counts."""
    result = []
    for server in servers:
        groups = {}
        for pane in server['panes']:
            for identity in pane['sessions']:
                record = groups.setdefault(identity['id'], dict(identity, socket=server['socket'],
                    key=server['key'], state='idle', panes=[], attention=0))
                record['panes'].append(pane)
                record['attention'] += int(pane['attention'])
        for record in groups.values():
            record.update(marker_fields(max(record['panes'], key=pane_rank)))
            record['question'] = any(p.get('question',False) for p in record['panes'])
            record['alert_type'] = alert_type((pane_alert_type(p) for p in record['panes']),
                                              question=record['question'])
        result.extend(groups.values())
    return result


def tab_states(servers, proc=Path('/proc'), *, typed=False):
    """Map attached session activity to real tabs, independent of server ancestry."""
    tabs, undisplayed, winners = {}, {}, {}
    for server in servers:
        live = live_tabs(server, proc)
        for session in sessions([server]):
            owners = {c['tty'] for c in server['clients'] if c['session'] == session['id'] and c['tty'] in live}
            if session['attention'] and not owners:
                undisplayed[(server['key'], session['id'])] = session['alert_type']
            for tty in owners:
                tab = live[tty]
                key = (tab['pid'], tab['started'], tty)
                value = tabs.setdefault(key, dict(state='idle', attention=False))
                value['attention'] |= bool(session['attention'])
                if typed:
                    owner = max(session['panes'], key=pane_rank)
                    if key not in winners or pane_rank(owner) > pane_rank(winners[key]):
                        winners[key] = owner
                    value['question'] = value.get('question',False) or session['question']
                    value['alert_type'] = alert_type((value.get('alert_type'),session['alert_type']),question=value['question'])
                else:
                    value['state'] = max(value['state'], *(p['state'] for p in session['panes']), key=PRIORITY.__getitem__)
    for key, owner in winners.items():
        fields = marker_fields(owner)
        fields.pop('question', None)
        tabs[key].update(fields)
    return tabs, (dict(count=len(undisplayed),alert_type=alert_type(undisplayed.values())) if typed else len(undisplayed))
