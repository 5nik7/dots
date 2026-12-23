"""Read only public app-server metadata and completed plans into a private Todo index."""
import os
from pathlib import Path
import subprocess
import time

from todo_codex import CapabilityError, TransportError
from todo_core import scope
from todo_index import THREAD, SENSITIVE


SOURCES = ('cli', 'vscode', 'exec', 'appServer', 'subAgent', 'subAgentReview',
           'subAgentCompact', 'subAgentThreadSpawn', 'subAgentOther', 'unknown')
LIFECYCLE = ('thread/started', 'thread/status/changed', 'thread/name/updated',
             'thread/archived', 'thread/unarchived', 'thread/closed', 'thread/deleted',
             'thread/reverted', 'thread/goal/updated', 'thread/goal/cleared',
             'turn/started', 'turn/completed')
MAX_PLAN = 1024 * 1024
MAX_ITEM_PAGES = 16
MAX_THREAD_PAGES = 100


def _id(value):
    return isinstance(value, str) and THREAD.fullmatch(value)


def _text(value, limit):
    return isinstance(value, str) and len(value) <= limit and '\0' not in value


def _plan(item):
    return (isinstance(item, dict) and item.get('type') == 'plan' and _id(item.get('id'))
            and _text(item.get('text'), MAX_PLAN) and item['text'].strip() and not SENSITIVE.search(item['text']))


def notification(message):
    """Filter on the reader thread, before queueing. Never keep whole notifications."""
    params, method = message.get('params'), message.get('method')
    if not isinstance(params, dict):
        return
    thread = params.get('threadId')
    if method == 'thread/started' and isinstance(params.get('thread'), dict):
        thread = params['thread'].get('id')
    if not _id(thread):
        return
    if method in LIFECYCLE:
        return dict(thread=thread, method=method)
    turn = params.get('turnId')
    if not _id(turn):
        return
    if method == 'item/completed':
        item = params.get('item')
        if _plan(item):
            return dict(thread=thread, turn=turn, item=item['id'], text=item['text'])
        if isinstance(item, dict) and item.get('type') == 'plan':
            return dict(thread=thread, gap=True)
    elif method == 'turn/plan/updated':
        steps = params.get('plan')
        if (isinstance(steps, list) and len(steps) <= 256 and
                all(isinstance(s, dict) and _text(s.get('step'), 4096) and not SENSITIVE.search(s['step'])
                    and s.get('status') in ('pending', 'inProgress', 'completed') for s in steps)
                and sum(len(s['step']) for s in steps) <= MAX_PLAN):
            return dict(thread=thread, turn=turn,
                        steps=[dict(step=s['step'], status=s['status']) for s in steps])
        return dict(thread=thread, gap=True)


def events(rpc, index):
    """Nonblocking notification drain. Unknown threads need discovery first."""
    changed = set()
    if not hasattr(rpc, 'take_events'):
        return changed
    queued, overflow = rpc.take_events()
    for event in queued:
        thread = event['thread']
        changed.add(thread)
        task = index.get('task', thread)
        if not task:
            overflow |= 'steps' in event or 'gap' in event
            continue
        if 'steps' in event:
            index.steps(thread, event['turn'], event['steps'])
        elif 'text' in event:
            index.plan(thread, event['turn'], event['item'], event['text'])
        elif event.get('gap'):
            overflow = True
        elif event.get('method') in ('thread/archived', 'thread/unarchived'):
            index.put('task', thread, dict(task, archived=event['method'] == 'thread/archived'))
    if overflow:
        index.put('discovery', 'missed', {'events': True})
    return changed


def _page(rpc, method, params):
    page = rpc.call(method, params)
    data, cursor = page.get('data'), page.get('nextCursor')
    if (not isinstance(data, list) or len(data) > params['limit'] or
            (cursor is not None and (not cursor or not _text(cursor, 8192)))):
        raise ValueError('Codex returned an invalid page for ' + method)
    return data, cursor


def _history(rpc, index, thread, full, counts, after=None):
    """Read oldest first, or newest first to stop at the recent-only cutoff."""
    key = ('items/' if after is None else 'recent/') + thread
    saved = index.get('discovery', key) or {}
    cursor = None if full else saved.get('cursor')
    seen = set()
    valid = not (cursor and saved.get('gap'))
    for _ in range(MAX_ITEM_PAGES):
        plans = []
        seen.add(cursor)
        try:
            page, next_cursor = _page(rpc, 'thread/items/list', dict(
                threadId=thread, cursor=cursor, sortDirection='asc' if after is None else 'desc', limit=32))
        except TransportError:
            raise
        except ValueError:
            # A stale cursor after a revert is recoverable by a fresh scan.
            if cursor:
                index.delete('discovery', key)
            return False
        for entry in page:
            if not isinstance(entry, dict) or not isinstance(entry.get('item'), dict):
                valid = False
                continue
            item = entry['item']
            if after is not None:
                completed = entry.get('completedAtMs')
                if type(completed) is int and completed < after:
                    next_cursor = None
                    break
                if type(completed) is not int:
                    if item.get('type') == 'plan':
                        valid = False
                    continue
            if item.get('type') != 'plan':
                continue
            if (not _plan(item) or not _id(entry.get('turnId')) or
                    ('completedAtMs' in entry and entry['completedAtMs'] is None and
                     entry.get('startedAtMs') is not None)):
                valid = False
                continue
            plans.append((entry['turnId'], item['id'], item['text']))
        # Commit each bounded page before advancing the durable cursor.
        for plan in plans if after is None else reversed(plans):
            if index.plan(thread, *plan):
                counts['plans'] += 1
        if next_cursor is None:
            if after is None:
                index.put('discovery', key, dict(cursor=cursor, gap=not valid))
            else:
                index.delete('discovery', key)
            return valid
        if next_cursor in seen:
            index.delete('discovery', key)
            return False
        cursor = next_cursor
        index.put('discovery', key, dict(cursor=cursor, pending=True, gap=not valid))
    return False


def read_goal(rpc, thread):
    result = rpc.call('thread/goal/get', dict(threadId=thread))
    goal = result.get('goal')
    if 'goal' in result and goal is None:
        return None
    if (not isinstance(goal, dict) or goal.get('threadId') != thread
            or not _text(goal.get('objective'), 4000) or not goal['objective'].strip()
            or SENSITIVE.search(goal['objective'])
            or goal.get('status') not in ('active', 'paused', 'blocked', 'complete',
                                          'usageLimited', 'budgetLimited')):
        raise ValueError('Invalid Codex goal response')
    fields = ('tokenBudget', 'timeUsedSeconds', 'tokensUsed', 'createdAt', 'updatedAt')
    if any(goal.get(key) is not None and type(goal[key]) is not int for key in fields):
        raise ValueError('Invalid Codex goal usage')
    return {key: goal[key] for key in ('threadId', 'objective', 'status', *fields) if key in goal}


def _task(raw, archived, scopes):
    cwd = raw.get('cwd')
    if (not _text(cwd, 32768) or not os.path.isabs(cwd) or SENSITIVE.search(cwd)
            or raw.get('ephemeral')):
        raise ValueError('Invalid Codex task directory')
    if cwd not in scopes:
        try:
            scopes[cwd] = scope(standalone=True, cwd=Path(cwd))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            scopes[cwd] = None
    session, parent = raw.get('sessionId') or raw['id'], raw.get('parentThreadId')
    title = raw.get('name') or ''
    status = raw.get('status')
    if (not _text(title, 4096) or not _id(session) or parent is not None and not _id(parent)
            or not isinstance(status, dict) or status.get('type') not in
            ('active', 'idle', 'notLoaded', 'systemError') or type(raw.get('updatedAt')) is not int):
        raise ValueError('Invalid Codex task metadata')
    return dict(id=raw['id'], title=title, cwd=cwd, scope=scopes[cwd], session=session, parent=parent,
                archived=archived, status=status['type'], updated=raw['updatedAt'], available=True)


def _threads(rpc, archived, cursor=None, thread=None):
    params = dict(archived=archived, limit=50, sortKey='updated_at', sortDirection='desc',
                  modelProviders=[], sourceKinds=list(SOURCES), cursor=cursor, useStateDbOnly=True)
    if thread:
        params.update(includedThreadIds=[thread], limit=1)
    return _page(rpc, 'thread/list', params)


def load_task(rpc, index, thread):
    """Verify one active top-level task by ID before binding or starting work."""
    if not _id(thread):
        raise ValueError('Invalid Codex thread ID')
    data, cursor = _threads(rpc, False, thread=thread)
    if (cursor or len(data) != 1 or not isinstance(data[0], dict) or
            data[0].get('id') != thread or data[0].get('archived')):
        raise ValueError('Current Codex thread is missing or archived')
    task = _task(data[0], False, {})
    if task['parent'] or not task['scope'] or SENSITIVE.search(task['title']):
        raise ValueError('Cannot verify this Codex thread for Todo')
    old = index.get('task', thread) or {}
    task['plans_available'] = old.get('plans_available', False)
    try:
        task.update(goal=read_goal(rpc, thread), goal_available=True)
    except TransportError:
        raise
    except ValueError:
        task.update(goal=old.get('goal'), goal_available=False)
    index.put('task', thread, task)
    return task


def discover(rpc, index, *, history=False, changed=(), include_history=True, progress=(), refreshed=None):
    """Scan both lists without resuming threads, starting turns or loading transcript files."""
    counts = dict(tasks=0, plans=0, gaps=0)
    if index.get('discovery', 'missed'):
        counts['gaps'] += 1
        index.delete('discovery', 'missed')
    force = {key for key in changed if _id(key)}
    after = None
    start = index.get('discovery', 'start')
    if include_history and start:
        # Revisit even unchanged tasks that had only recent plans indexed.
        for key in ('active', 'archived'):
            index.put('discovery', key, dict(backfill=True))
        for key, _ in index.rows('discovery'):
            if key == 'recent' or key.startswith('recent/'):
                index.delete('discovery', key)
        index.delete('discovery', 'start')
    if not include_history:
        if not start:
            start = dict(ms=int(time.time() * 1000))
            index.put('discovery', 'start', start)
        after = start['ms']
    prefix = 'items/' if include_history else 'recent/'
    force.update(key[len(prefix):] for key, row in index.rows('discovery')
                 if key.startswith(prefix) and row.get('pending'))
    progress_only = {key for key in progress if _id(key)} - force
    force.update(progress_only)
    scopes = {}
    goals_enabled = True

    def refresh(raw, archived, full):
        nonlocal goals_enabled
        thread = raw['id']
        if refreshed is not None:
            refreshed.add(thread)
        old = index.get('task', thread) or {}
        try:
            task = _task(raw, archived, scopes)
        except ValueError:
            unavailable(thread)
            return
        task.update(goal_available=False, goal=old.get('goal'))
        if goals_enabled:
            try:
                task.update(goal=read_goal(rpc, thread), goal_available=True)
            except TransportError:
                raise
            except CapabilityError:
                goals_enabled = False
            except ValueError:
                pass
        if after is not None and task['updated'] < after // 1000:
            task['plans_available'] = False
        elif (thread in progress_only and not full and not start and not backfill and old.get('plans_available')
              and all(task[field] == old.get(field) for field in ('updated', 'archived', 'status', 'title'))):
            # A local subgoal edit needs current membership and goal, not another
            # item history fetch. Notifications and pending page reads take priority.
            task['plans_available'] = True
        else:
            task['plans_available'] = _history(rpc, index, thread, full, counts, after)
        if not (task['scope'] and task['plans_available'] and task['goal_available']):
            counts['gaps'] += 1
        index.put('task', thread, task)
        counts['tasks'] += 1

    def unavailable(thread):
        if refreshed is not None:
            refreshed.add(thread)
        counts['gaps'] += 1
        old = index.get('task', thread)
        if old:
            index.put('task', thread, dict(old, available=False, goal_available=False, plans_available=False))

    for archived, key in ((False, 'active'), (True, 'archived')):
        if not include_history:
            if archived:
                continue
            key = 'recent'
        checkpoint = index.get('discovery', key) or {}
        backfill = checkpoint.get('backfill', False)
        since = 0 if history else checkpoint.get('since', 0)
        cursor = None if history else checkpoint.get('cursor')
        latest = checkpoint.get('latest', since) if cursor else since
        seen = set()
        for _ in range(MAX_THREAD_PAGES):
            seen.add(cursor)
            try:
                data, next_cursor = _threads(rpc, archived, cursor)
            except TransportError:
                raise
            except ValueError:
                if cursor:
                    index.delete('discovery', key)
                raise
            past = False
            for raw in data:
                if not isinstance(raw, dict) or not _id(raw.get('id')):
                    counts['gaps'] += 1
                    continue
                thread = raw['id']
                updated = raw.get('updatedAt')
                if type(updated) is not int or not isinstance(raw.get('status'), dict):
                    unavailable(thread)
                    continue
                latest = max(latest, updated)
                past |= updated < since
                old = index.get('task', thread)
                if (history or backfill or thread in force or not old or old['updated'] != updated or
                        old['archived'] != archived or old.get('title') != (raw.get('name') or '')
                        or old.get('status') != raw['status'].get('type')
                        or not old.get('available', True)):
                    refresh(raw, archived, history)
                    force.discard(thread)
            if not next_cursor or past:
                index.put('discovery', key, dict(since=latest))
                break
            if next_cursor in seen:
                index.delete('discovery', key)
                counts['gaps'] += 1
                break
            cursor = next_cursor
            index.put('discovery', key, dict(since=since, cursor=cursor, latest=latest, backfill=backfill))
        else:
            counts['gaps'] += 1

    # A thread can move from active to archived without advancing updatedAt.
    # thread/read has no archive flag. Recheck membership by ID, including
    # links beyond the incremental watermark and interrupted history reads.
    for thread in sorted(force):
        try:
            for archived in ((False, True) if include_history else (False,)):
                data, cursor = _threads(rpc, archived, thread=thread)
                if not data and cursor is None:
                    continue
                if cursor or len(data) != 1 or not isinstance(data[0], dict) or data[0].get('id') != thread:
                    raise ValueError('Invalid Codex thread selection')
                refresh(data[0], archived, history)
                break
            else:
                unavailable(thread)
        except TransportError:
            raise
        except ValueError:
            unavailable(thread)
    return counts
