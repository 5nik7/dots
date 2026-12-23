"""Small per-thread counters shared by the Todo worker and read-only tmux clients."""
from collections import defaultdict
import json
from pathlib import Path
import re
import time

from todo_index import opened

_UUID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
_MAX_THREADS = 512


def _display(row, now):
    if not isinstance(row, dict):
        return {}
    at, ttl = row.get('at'), row.get('ttl')
    if type(at) is not int or type(ttl) is not int or not 0 < ttl <= 7205 or not 0 <= now - at <= ttl:
        return {}
    result = {}
    for key, limit in (('todo', 10000), ('steps', 256), ('goal', 1)):
        pair = row.get(key)
        if (isinstance(pair, list) and len(pair) == 2 and all(type(v) is int for v in pair)
                and 0 <= pair[0] <= pair[1] <= limit and pair[1]):
            result[key] = f'{pair[0]}/{pair[1]}'
    return result


def read_progress(threads):
    """One bounded snapshot per client refresh. Never open goal files or contact Codex."""
    ids = {key for key in threads if isinstance(key, str) and _UUID.fullmatch(key)}
    if not ids or len(ids) > _MAX_THREADS:
        return {}
    try:
        deadline = time.monotonic() + .025
        with opened(timeout=0) as index:
            if not index.backend or not index.db:
                return {}
            index.db.set_progress_handler(lambda: time.monotonic() > deadline, 250)
            if (index.get('worker', 'status') or {}).get('connected') is not True:
                return {}
            marks = ','.join('?' for _ in ids)
            rows = index.db.execute(
                "SELECT key,data FROM records WHERE backend=? AND kind='progress' "
                f"AND key IN ({marks}) AND length(data)<=256", (index.backend, *ids))
            now = int(time.time())
            result = {}
            for thread, data in rows:
                try:
                    counts = _display(json.loads(data), now)
                except (ValueError, TypeError):
                    continue
                if counts:
                    result[thread] = counts
            return result
    except (OSError, ValueError, TypeError, AttributeError, RecursionError):
        return {}


def _stamp(path):
    try:
        info = path.lstat()
        return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size
    except OSError:
        return None


class ProgressWatch:
    """The worker checks metadata only, once per linked document per tick."""
    def __init__(self):
        self.files = {}

    def track(self, associations):
        from todo_core import state_root
        paths = {Path(scope['path']) for scope, _, _ in associations}
        # Link records are published with an atomic rename, including detach.
        paths.add(state_root() / 'todo/codex')
        self.files = {path: _stamp(path) for path in paths}

    def changed(self):
        return any(_stamp(path) != stamp for path, stamp in self.files.items())


def initial_sources(index, selected):
    """Recheck cached sources on upgrade or reconnect, even below the history watermark."""
    cached = index.keys('steps')
    if selected:
        cached.update(index.keys('progress'))
    for thread, task in index.rows('task'):
        if (task.get('parent') or task.get('archived') or not task.get('available', True)
                or selected and task.get('scope') != selected):
            continue
        if thread in cached or (task.get('goal') or {}).get('status') in ('active', 'complete'):
            yield thread


def _checklist(index, rpc, thread):
    """Historical snapshots remain browsable but never stand in for a new turn."""
    from todo_codex import TransportError
    snapshot = index.get('steps', thread)
    if not snapshot or not snapshot.get('steps'):
        return None
    try:
        turns = rpc.call('thread/turns/list', dict(threadId=thread, itemsView='notLoaded',
                                                  sortDirection='desc', limit=1))['data']
    except TransportError:
        raise
    except ValueError:
        return None
    if len(turns) != 1 or turns[0]['id'] != snapshot['turn']:
        return None
    steps = snapshot['steps']
    return [sum(s['status'] == 'completed' for s in steps), len(steps)]


def _linked_counts(index, task, binding, stores):
    from todo_core import Goals
    from todo_sync import replaced, same_pair, task_matches
    selected, link, record = binding
    if (record['backend'] != index.backend or link.read() != record
            or not task_matches(task, selected, record)
            or (record.get('submission') or {}).get('state') == 'sending'):
        return None
    pair = index.get('pair', task['id'])
    if pair and (not same_pair(pair, record) or replaced(pair, task.get('goal'))
                 or (pair['remote']['status'] and task.get('goal_available') and not task.get('goal'))):
        return None
    if selected['path'] not in stores:
        stores[selected['path']] = Goals(selected)
    store = stores[selected['path']]
    goal = store.find(link.goal, False)
    done, total = store.progress(goal['id'])
    return {'todo': [done, total]} if total else {}


def publish(index, rpc, associations, refreshed, interval, selected=None):
    """Project only recently verified identities. Never copy text into footer records."""
    from todo_codex import TransportError
    bindings = defaultdict(list)
    for binding in associations:
        bindings[binding[2]['thread']].append(binding)
    stores = {}
    now = int(time.time())
    ttl = 2 * interval + 5
    for thread in refreshed:
        if not _UUID.fullmatch(thread):
            continue
        task = index.get('task', thread)
        linked = bindings.get(thread)
        if selected and not linked and task and task.get('scope') != selected:
            continue
        counts = {}
        if (task and task.get('id') == thread and task.get('available', True)
                and not task.get('parent') and not task.get('archived')):
            try:
                if linked:
                    counts = _linked_counts(index, task, linked[0], stores) if len(linked) == 1 else None
                if counts is not None:
                    steps = _checklist(index, rpc, thread)
                    if steps:
                        counts['steps'] = steps
                    goal = task.get('goal')
                    if (not counts and task.get('goal_available') and goal and goal['threadId'] == thread
                            and goal['status'] in ('active', 'complete')):
                        counts['goal'] = [int(goal['status'] == 'complete'), 1]
            except TransportError:
                raise
            except (KeyError, TypeError, OSError, ValueError, IndexError):
                counts = None
        if counts:
            index.put('progress', thread, dict(at=now, ttl=ttl, **counts))
        elif index.get('progress', thread):
            index.delete('progress', thread)
