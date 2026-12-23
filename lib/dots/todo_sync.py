"""Reconcile one exact Todo link at a time. Thread events never grant execution."""
import json
import os
from pathlib import Path
import re
import stat
import time
import uuid

from todo_core import Goals, scope, state_root, parents_safe, open_nofollow
from todo_index import exclusive, fingerprint, opened, safe_text
from todo_plan import Link, thread_name
from todo_discovery import read_goal

TO_TODO = dict(active='doing', paused='open', blocked='blocked', usageLimited='blocked',
               budgetLimited='blocked', complete='done')
TO_CODEX = dict(open='paused', blocked='blocked', done='complete')
FIELDS = ('title', 'objective', 'status')


def links(backend, selected=None):
    """Read the original bounded receipts, including pre-sync associations."""
    root = state_root() / 'todo/codex'
    parents_safe(root / 'link')
    if not root.exists():
        return
    info = root.stat()
    if os.name != 'nt' and (info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise ValueError('Unsafe Todo link directory')
    for path in root.glob('*.json'):
        if not re.fullmatch('[0-9a-f]{64}', path.stem):
            continue
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 16384 or
                os.name != 'nt' and (info.st_uid != os.getuid() or info.st_mode & 0o077)):
            raise ValueError('Unsafe Todo link file')
        with os.fdopen(open_nofollow(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0)), 'rb') as f:
            data = json.loads(f.read(16385))
        if not isinstance(data, dict) or not isinstance(data.get('scope'), str):
            raise ValueError('Invalid Todo association')
        if data.get('backend') != backend or data.get('unlinked'):
            continue
        if selected and data['scope'] != selected['path']:
            continue
        target = Path(data['scope'])
        if not isinstance(data.get('goal'), str) or not re.fullmatch('[0-9a-f]{32}', data['goal']):
            raise ValueError('Invalid Todo link identity')
        if target == state_root() / 'todo/global.json':
            chosen = scope(standalone=True, global_=True)
        elif (target.is_absolute() and target.name == 'todo.json' and target.parent.name == '.dots'
              and target.parent.parent.is_dir()):
            chosen = scope(standalone=True, project=target.parent.parent)
        else:
            continue
        link = Link(chosen, data['goal'])
        if chosen['path'] != data['scope'] or link.path != path:
            raise ValueError('Todo link scope changed')
        if link.read() == data:
            yield chosen, link, data


def task_matches(task, selected, record=None):
    if not task or task.get('parent') or task.get('available') is False or task.get('archived'):
        return False
    if record:
        return (record['thread'] == task['id'] and record['scope'] == selected['path']
                and Path(task['cwd']).resolve() == Path(record['cwd']).resolve())
    return task.get('scope') == selected


def objective(goal):
    value = '\n'.join([goal['title'], *['- ' + item for item in goal['acceptance']]])
    return check_objective(value)


def check_objective(value):
    if not value or not value.strip() or len(value) > 4000:
        raise ValueError('Supply --objective with a nonempty objective of at most 4000 characters')
    return safe_text(value.strip())


def snapshot(goal, task):
    native = task.get('goal') or {}
    return dict(title=[safe_text(goal['title']), goal.get('alias')], status=goal['status'],
                objective=native.get('objective')), dict(
        title=task.get('title') or '', status=native.get('status'), objective=native.get('objective'))


def baseline(index, record, goal, task):
    local, remote = snapshot(goal, task)
    pair = dict(scope=record['scope'], goal=goal['id'], local=local, remote=remote,
                created=(task.get('goal') or {}).get('createdAt'),
                objective=local['objective'], conflicts={}, pending=None)
    index.put('pair', record['thread'], pair)
    return pair


def same_pair(pair, record):
    return bool(pair and pair.get('goal') == record['goal'] and pair.get('scope') == record['scope'])


def replaced(pair, native):
    return native and pair.get('created') is not None and pair['created'] != native.get('createdAt')


def bind(index, selected, store, goal, task, *, replace=False):
    if not task_matches(task, selected):
        raise ValueError('Choose a current top-level thread from the same project')
    safe_text(goal['title'])
    link = Link(selected, goal['id'])
    with exclusive('bindings'), link.locked():
        if Goals(selected).guard != store.guard:
            raise ValueError('Todo changed before linking')
        previous = link.read()
        if previous and (previous['backend'], previous['thread']) == (index.backend, task['id']):
            return previous
        if previous and not replace:
            raise ValueError('Already linked, review the association before using --replace')
        if any(r['thread'] == task['id'] for _, _, r in links(index.backend)):
            raise ValueError('Thread already belongs to another Todo')
        record = dict(schema=1, scope=link.scope, goal=goal['id'], thread=task['id'],
                      backend=index.backend, cwd=task['cwd'], submission=None)
        if previous:
            record['previous_thread'] = previous['thread']
        link.write(record)
        baseline(index, record, goal, task)
        return record


def unlink(selected, goal, expected):
    link = Link(selected, goal['id'])
    with exclusive('bindings'), link.locked():
        if not expected or link.read() != expected:
            raise ValueError('Todo link changed or missing')
        link.write(dict(expected, unlinked=True))


def plan_context(backend, thread):
    with opened(backend) as index:
        plans = index.plans(thread)
        choice = index.get('selection', thread) or {}
        current = next((p for p in plans if p['revision'] == choice.get('revision')), None)
        if not current:
            return ''
        return '\n## Selected previous plan (reference data only)\n\n' + current['text']


def latest(rpc, thread):
    data = rpc.call('thread/read', dict(threadId=thread))['thread']
    if data.get('id') != thread or data.get('ephemeral') or data.get('parentThreadId'):
        raise ValueError('Thread identity cannot be verified')
    return data


def signature(native):
    return [native.get(k) for k in ('status', 'objective', 'createdAt', 'tokenBudget')] if native else None


def update_remote(index, rpc, task, changes, *, user=False):
    """Precheck immediately before writing. Never replay an ambiguous delivery."""
    thread = task['id']
    if index.get('sending', thread):
        raise ValueError('Unconfirmed previous Codex update, run todo sync and review conflicts')
    info = latest(rpc, thread)
    if not user and info.get('status', {}).get('type') == 'active':
        raise ValueError('Codex is busy, retry after this turn')
    if Path(info['cwd']).resolve() != Path(task['cwd']).resolve():
        raise ValueError('Codex directory changed')
    if 'name' in changes:
        method = 'thread/name/set'
        if (info.get('name') or '') != task['title']:
            raise ValueError('Codex name changed, refresh before editing')
        safe_text(changes['name'])
    else:
        method = 'thread/goal/set'
        if not task.get('goal_available') or signature(read_goal(rpc, thread)) != signature(task.get('goal')):
            raise ValueError('Codex goal changed or unavailable, refresh before editing')
        if 'objective' in changes:
            check_objective(changes['objective'])
        if not task.get('goal') and changes.get('status') not in ('paused', 'active'):
            raise ValueError('Creating a goal requires an explicit initial status')
        if not user and 'objective' in changes and (task.get('goal') or {}).get('status') == 'active':
            raise ValueError('Changing an active objective requires review')
        if not user and changes.get('status') == 'active':
            raise ValueError('Starting Codex requires an explicit Run')
    index.put('sending', thread, dict(changes=changes, time=int(time.time())))
    params = dict(threadId=thread, **changes)
    if 'name' not in changes:
        params['origin'] = 'user' if user else 'automatic'
    rpc.call(method, params)
    if 'name' in changes:
        actual = latest(rpc, thread).get('name')
        if actual != changes['name']:
            raise ValueError('Codex did not confirm the thread name')
        task['title'] = actual
    else:
        native = read_goal(rpc, thread)
        if not native or any(native.get(k) != v for k, v in changes.items()):
            raise ValueError('Codex did not confirm the requested goal')
        task['goal'] = native
    index.put('task', thread, task)
    index.delete('sending', thread)


def change_goal(store, goal, **fields):
    """Shared CLI mutation engine, including the normal digest guard and journal."""
    result = Goals(store.scope).mutate('edit', goal['id'], expected=store.guard, **fields)
    return result['transaction']


def local_title(selected, goal, name):
    prefix = thread_name(selected, dict(goal, title=''))
    title = name.removeprefix(prefix)
    if not title.strip() or len(title) > 256 or any(ord(c) < 32 for c in title):
        raise ValueError('Codex title needs manual review')
    return safe_text(title)


def remaining(store, goal):
    return any(not g['removed'] and g['status'] != 'done' for g in store.descendants(goal['id']))


def reconcile(index, rpc, selected, link, expected, *, resolve=None):
    """Merge each field against its own last confirmed local and remote values."""
    thread = expected['thread']
    with link.locked():
        task = index.get('task', thread)
        if (link.read() != expected or expected['backend'] != index.backend
                or not task_matches(task, selected, expected)):
            return 'unavailable'
        store = Goals(selected)
        goal = store.find(link.goal)
        pair = index.get('pair', thread)
        if goal['removed'] or (expected.get('submission') or {}).get('state') == 'sending':
            return 'suspended'
        if not same_pair(pair, expected):
            baseline(index, expected, goal, task)
            return 'baseline'
        if expected.get('planning') or task.get('status') == 'active':
            return 'busy'
        native = task.get('goal') or {}
        if task.get('goal_available') and replaced(pair, native):
            pair['pending'] = 'Native goal replaced. Review the new goal before unlinking and relinking.'
            index.put('pair', thread, pair)
            return 'suspended'
        local, remote = snapshot(goal, task)
        local['objective'] = pair['objective']
        receipt = index.get('sending', thread)
        conflicts = pair['conflicts']
        if receipt:
            if 'name' not in receipt['changes'] and not task.get('goal_available'):
                return 'unavailable'
            for key, wanted in receipt['changes'].items():
                field = 'title' if key == 'name' else key
                if remote[field] != wanted:
                    conflicts[field] = dict(todo=local[field], codex=remote[field], reason='unconfirmed')
            index.put('pair', thread, pair)
            index.delete('sending', thread)
        if resolve:
            field, source, value, observed = resolve
            if (observed != conflicts.get(field) or not observed or
                    (observed['todo'], observed['codex']) != (local[field], remote[field])):
                raise ValueError('Conflict changed, refresh and review again')
        if task.get('goal_available') and not native and pair['remote']['status']:
            pair['pending'] = 'Native goal cleared. Unlink or explicitly save again.'
            index.put('pair', thread, pair)
            return 'suspended'
        pair['pending'] = None
        changes = {}
        accepted = []
        for field in FIELDS:
            if field != 'title' and (not task.get('goal_available') or not native):
                continue
            if field == 'title' and task.get('title_hidden'):
                continue
            ours, theirs = local[field], remote[field]
            left, right = ours != pair['local'][field], theirs != pair['remote'][field]
            if not left and not right and field not in conflicts:
                continue
            if field == 'title':
                proposed = thread_name(selected, goal)
                equivalent = proposed == theirs or ours[0] == theirs
            elif field == 'status':
                proposed = TO_CODEX.get(ours)
                equivalent = TO_TODO.get(theirs) == ours
            else:
                proposed, equivalent = ours, ours == theirs
            review = resolve and field == resolve[0]
            def conflict(reason):
                conflicts[field] = dict(todo=ours, codex=theirs, reason=reason)
            if resolve and not review:
                continue
            if review:
                source, value = resolve[1:3]
                if source == 'merge':
                    if field == 'status':
                        raise ValueError('Choose Todo or Codex for status')
                    proposed = check_objective(value)
                    if field == 'title':
                        changes['title'] = local_title(selected, goal, proposed)
                        proposed = thread_name(selected, dict(goal, title=changes['title']))
                    else:
                        pair['objective'] = proposed
                left, right = source != 'codex', source == 'codex'
            elif equivalent:
                left = right = False
            elif field == 'status' and left and not right and ours == 'doing':
                conflict('Use Run to activate a goal')
                continue
            elif (left and right) or field in conflicts:
                conflict('both sides changed')
                continue
            elif field == 'status' and ours == 'done' and right:
                conflict('completed Todo would reopen')
                continue
            elif field == 'objective' and left and native.get('status') == 'active':
                conflict('active objective needs review')
                continue
            if right:
                if field == 'status':
                    status = TO_TODO[theirs]
                    if status == 'done' and 'objective' in conflicts:
                        pair['pending'] = 'Review conflicting objectives before completing'
                        continue
                    if status == 'done' and remaining(store, goal):
                        pair['pending'] = 'Waiting for unfinished subgoals'
                        continue
                    changes['status'] = status
                elif field == 'title':
                    try:
                        changes['title'] = local_title(selected, goal, theirs)
                    except ValueError:
                        conflict('title requires review')
                        continue
                else:
                    pair['objective'] = theirs
            if left:
                if not proposed:
                    conflict('Use Run to activate a goal')
                    continue
                if Goals(selected).guard != store.guard:
                    raise ValueError('Todo changed during reconciliation')
                update_remote(index, rpc, task, {'name' if field == 'title' else field: proposed},
                              user=bool(review))
            accepted.append(field)
        if changes:
            if not task.get('goal_available') and 'status' in changes:
                raise ValueError('Codex goal unavailable')
            if 'status' in changes and signature(read_goal(rpc, thread)) != signature(task['goal']):
                raise ValueError('Codex status changed')
            if 'title' in changes and not (resolve and resolve[1] == 'merge'):
                if latest(rpc, thread).get('name') != task['title']:
                    raise ValueError('Codex name changed')
            pair['transaction'] = change_goal(store, goal, **changes)
            # Record only our own confirmed changes. A concurrent edit after
            # commit must still differ from this baseline on the next pass.
            goal = dict(goal, **changes)
        local, remote = snapshot(goal, task)
        local['objective'] = pair['objective']
        for field in accepted:
            pair['local'][field], pair['remote'][field] = local[field], remote[field]
            conflicts.pop(field, None)
        if native and task.get('goal_available'):
            pair['created'] = native.get('createdAt')
        index.put('pair', thread, pair)
        return 'conflict' if conflicts else 'pending' if pair['pending'] else 'updated' if accepted else 'unchanged'


def control(index, rpc, store, goal, *, pause=False, save=False, requested=None, expected=None):
    """An explicit Run is the sole path here that can start autonomous work."""
    from todo_discovery import load_task
    if goal['removed']:
        raise ValueError('Restore the removed Todo first')
    link = Link(store.scope, goal['id'])
    with link.locked():
        record = link.read()
        if not record or record['backend'] != index.backend:
            raise ValueError('Link the goal to a thread on this backend first')
        if expected is not None and record != expected:
            raise ValueError('Todo link changed during handoff')
        if (record.get('submission') or {}).get('state') == 'sending':
            raise ValueError('Review the interrupted planning submission before running')
        thread = record['thread']
        task = load_task(rpc, index, thread)
        if not task_matches(task, store.scope, record) or not task['goal_available']:
            raise ValueError('The linked task or native goals are unavailable')
        native = task.get('goal')
        pair = index.get('pair', thread)
        if not same_pair(pair, record):
            pair = baseline(index, record, goal, task)
        if replaced(pair, native):
            raise ValueError('Native goal replaced. Review and relink before controlling it.')
        if not pause:
            if goal['status'] == 'done':
                raise ValueError('Reopen the completed Todo before running')
            # A local "start" cannot grant execution. Explicit Run can confirm
            # this one pending transition while preserving all other conflicts.
            pending_run = (not save and native and goal['status'] == 'doing'
                           and pair['remote']['status'] == native['status']
                           and pair['conflicts'] == {'status': dict(
                               todo='doing', codex=native['status'], reason='Use Run to activate a goal')})
            if pair['conflicts'] and not pending_run:
                raise ValueError('Resolve conflicts before running')
            if native and native['status'] == 'complete':
                raise ValueError('Completed Codex goal. Review and clear it in Codex before reuse.')
            if native and native['objective'] != pair['remote']['objective']:
                raise ValueError('Native objective changed. Synchronize before running.')
            if native and native['status'] == 'active' and save:
                raise ValueError('Pause the active goal before a save-only handoff')
            if record.get('planning') or not native or (not save and native['status'] != 'active'):
                # Explicit handoff only. A passive observer never resumes a thread.
                resumed = rpc.call('thread/resume', dict(threadId=thread, excludeTurns=True))
                if (resumed.get('thread', {}).get('id') != thread or
                        resumed.get('collaborationMode', {}).get('mode') != 'default'):
                    raise ValueError('Leave Codex Plan Mode before saving or running')
        elif not native or native['status'] == 'complete':
            raise ValueError('No unfinished native goal to pause')
        target = 'paused' if pause or save else 'active'
        params = dict(status=target)
        if not pause:
            desired = check_objective(requested) if requested is not None else pair['objective'] or objective(goal)
            if native and native['objective'] != desired:
                raise ValueError('Edit the linked objective through todo codex and synchronize first')
            if not native:
                params['objective'] = desired
        if Goals(store.scope).guard != store.guard:
            raise ValueError('Todo changed before handoff')
        if not native or native['status'] != target:
            update_remote(index, rpc, task, params, user=True)
        if record.get('planning'):
            record['planning'] = False
            link.write(record)
        status = 'doing' if target == 'active' else 'open'
        transaction = None
        if not save and goal['status'] != status and goal['status'] != 'done':
            transaction = change_goal(store, goal, status=status)
        pair['remote']['status'] = target
        pair['local']['status'] = status if not save and goal['status'] != 'done' else goal['status']
        if not pause:
            pair['objective'] = pair['remote']['objective'] = pair['local']['objective'] = task['goal']['objective']
            pair['created'] = task['goal'].get('createdAt')
        pair['pending'] = None
        pair['conflicts'].pop('status', None)
        index.put('pair', thread, pair)
        return dict(thread=thread, goal=goal['id'], status=target, transaction=transaction)


def import_task(index, store, task, *, step=None):
    """Promote only an explicitly selected title. Never copy conversation bodies."""
    thread = task['id']
    if not task_matches(task, store.scope):
        raise ValueError('Select a current task in this project')
    binding = next((r for _, _, r in links(index.backend) if r['thread'] == thread), None)
    parent = None
    if step is not None:
        if not binding or binding['scope'] != store.scope['path']:
            raise ValueError('Link the task to its project goal before promoting a step')
        parent = store.find(binding['goal'], False)
        if parent['status'] == 'done':
            raise ValueError('Reopen the parent before adding a subgoal')
        snapshot = index.get('steps', thread) or {}
        steps = snapshot.get('steps', [])
        if not step.isdecimal() or not 1 <= int(step) <= len(steps):
            raise ValueError('Choose a numbered checklist step')
        title = steps[int(step) - 1]['step']
        if sum(s['step'] == title for s in steps) > 1:
            raise ValueError('Step is ambiguous. Add the subgoal manually.')
        key = fingerprint([thread, parent['id'], snapshot['turn'], title])
    elif binding:
        if binding['scope'] != store.scope['path']:
            raise ValueError('Task belongs to a different Todo scope')
        return dict(goal=binding['goal'], thread=thread, status='unchanged')
    else:
        title = task['title']
        key = fingerprint([thread, store.scope['path']])
    if not safe_text(title).strip() or len(title) > 256:
        raise ValueError('Choose a shorter title in Codex or link an existing Todo')
    with exclusive(['promote', key]):
        prior = index.get('promotion', key)
        if prior:
            if prior.get('status') == 'sending':
                raise ValueError('Uncertain promotion. Inspect saved goals before linking manually.')
            if not parent:
                raise ValueError('Previously imported. Relink the existing Todo instead.')
            store.find(prior['goal'])
            return dict(prior, status='unchanged')
        if Goals(store.scope).guard != store.guard:
            raise ValueError('Todo changed before promotion')
        Goals(store.scope).mutate('add', title=title, parent=parent['id'] if parent else None,
                                  priority=parent['priority'] if parent else 'normal', dry_run=True)
        index.put('promotion', key, dict(status='sending'))
        # The selected store itself carries a digest guard, including an absent target.
        result = store.mutate('add', title=title, parent=parent['id'] if parent else None,
                              priority=parent['priority'] if parent else 'normal')
        goal = result['goals'][0]
        receipt = dict(status='complete', goal=goal['id'], thread=thread, transaction=result['transaction'])
        index.put('promotion', key, receipt)
        if not parent:
            fresh = Goals(store.scope)
            bind(index, store.scope, fresh, fresh.find(goal['id'], False), task)
        return receipt
