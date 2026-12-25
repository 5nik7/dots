"""Explicit Codex actions and offline Todo task views shared by native frontends."""
from contextlib import contextmanager
import json
import subprocess
import sys
import uuid

from interaction import terminal
from resources import clean
from todo_core import Goals
from todo_index import THREAD, opened, safe_text
from todo_plan import Link, pane_marker
from todo_sync import (bind, check_objective, control, import_task, links, reconcile,
                       same_pair, task_matches, unlink)
from todo_worker import setting, synchronize


def catalog(index, selected, *, archived=False, all_projects=False, query='', agents=True):
    bindings = {r['thread']: r for _, _, r in links(index.backend)} if index.backend else {}
    rows = []
    for thread, task in index.rows('task'):
        binding = bindings.get(thread)
        if not all_projects and not in_scope(task, binding, selected):
            continue
        if task.get('archived') and not archived or (task.get('parent') and not agents):
            continue
        if query and not all(t in (task['title'] + ' ' + thread).casefold() for t in query.casefold().split()):
            continue
        rows.append(dict(id=thread, goal_id=binding['goal'] if binding else None,
                         title=task['title'], scope=task['scope'], parent=task.get('parent'),
                         status=task['status'], archived=task['archived'], updated=task['updated'],
                         goal_status=(task.get('goal') or {}).get('status'), available=task.get('available', True),
                         goal_available=task.get('goal_available'), plans_available=task.get('plans_available')))
    rows.sort(key=lambda row: (-row['updated'], row['id']))
    if not agents:
        return rows
    children, seen, ordered = {}, set(), []
    ids = {r['id'] for r in rows}
    for row in rows:
        children.setdefault(row['parent'], []).append(row)
    for root in [r for r in rows if r['parent'] not in ids] + rows:
        queue = [root]
        while queue:
            row = queue.pop()
            if row['id'] not in seen:
                seen.add(row['id'])
                ordered.append(row)
                queue.extend(reversed(children.get(row['id'], [])))
    return ordered


def in_scope(task, binding, selected):
    if binding:
        return binding['scope'] == selected['path']
    return task['scope'] == selected


def details(index, selected, thread, *, all_projects=False):
    task = index.get('task', thread)
    if not task:
        raise ValueError('Thread not indexed. Run todo sync or link the exact thread.')
    binding = next((r for _, _, r in links(index.backend) if r['thread'] == thread), None)
    if not all_projects and not in_scope(task, binding, selected):
        raise ValueError('Thread outside selected scope')
    pair = index.get('pair', thread)
    if not binding or not same_pair(pair, binding):
        pair = {}
    return dict(task=task, goal_id=binding['goal'] if binding else None,
                planning=bool(binding and binding.get('planning')), objective=pair.get('objective'),
                conflicts=pair.get('conflicts', {}), pending=pair.get('pending'),
                steps=index.get('steps', thread), plans=index.plans(thread),
                selected_revision=(index.get('selection', thread) or {}).get('revision'))


def conflicts(index, selected, goal_id=None):
    result = []
    if index.backend:
        for _, link, record in links(index.backend, selected):
            if goal_id and link.goal != goal_id:
                continue
            pair = index.get('pair', record['thread'])
            if same_pair(pair, record):
                result.extend(dict(thread=record['thread'], goal=link.goal, field=field, **data)
                              for field, data in pair['conflicts'].items())
    return result


def goal_labels(selected):
    """Resolve exact links in one explicit scope, leaving stale links readable."""
    from todo_presentation import identity
    if selected is None:
        return {}
    try:
        return {g['id']: identity(g) for g in Goals(selected).goals if g.get('label') or g.get('alias')}
    except (OSError, ValueError):
        # The private index is still useful when the project is offline.
        return {}


def render(result, stream=None, *, selected=None):
    from files.catalog import Presentation
    from todo_presentation import configure, field
    from picker_style import named_styles
    ui = configure(Presentation(stream, detail_indent=2))
    styles = named_styles(ui)
    ui.heading('Todo · ' + result['action'].replace('-', ' ').title())
    labels = None

    def detail(label, value):
        if value is not None:
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False)
            for i, line in enumerate(str(value).splitlines()):
                ui.detail(label if i == 0 else '', clean(line))

    def linked_goal(key, goal_id):
        nonlocal labels
        if not goal_id:
            return
        if labels is None:
            labels = goal_labels(selected) if not result.get('all_projects') else {}
        if goal_id in labels:
            ui.detail_spans(key, [(labels[goal_id], field('alias', fallback=styles['accent']))])
            key += ' UUID'
        detail(key, goal_id)

    def fields(item):
        for key, value in item.items():
            if key == 'goal':
                linked_goal('Goal', value)
            elif key not in ('schema', 'action'):
                detail(key.replace('_', ' ').title(), value)

    def row(task):
        name = task['title'] or '(untitled)'
        status = task.get('goal_status') or task['status']
        if task.get('archived'):
            status = 'archived · ' + status
        prefix = '  ↳ ' if task.get('parent') else ''
        ui.detail_spans('', [(prefix + clean(name), field('title', fallback=styles['emphasis'])),
                             (' · ' + clean(status), styles['muted'])], label_width=0, label_gap=0)
        detail('Thread', task['id'])
        linked_goal('Todo', task.get('goal_id'))

    if 'tasks' in result and isinstance(result['tasks'], list):
        if not result['tasks']:
            ui.detail('Tasks', 'No matching Codex tasks. Use todo sync to refresh.')
        for task in result['tasks']:
            if result.get('all_projects'):
                detail('Project', (task['scope'] or {}).get('root') or ('global' if task['scope'] else 'unresolved'))
            row(task)
    elif 'task' in result:
        task = result['task']
        row(dict(task, goal_id=result.get('goal_id')))
        detail('Directory', task['cwd'])
        if not task.get('goal_available'):
            detail('Goal', 'Unavailable · any saved snapshot may be stale')
        for key, value in (task.get('goal') or {}).items():
            if key != 'threadId':
                detail(key, value)
        if result.get('objective') != (task.get('goal') or {}).get('objective'):
            detail('Todo objective', result.get('objective'))
        if result.get('planning'):
            detail('Planning', 'Waiting for save or implementation')
        detail('Pending', result.get('pending'))
        if result['conflicts']:
            detail('Conflicts', ', '.join(result['conflicts']))
        if setting('show_steps', True):
            snapshot = result.get('steps')
            if snapshot:
                for i, step in enumerate(snapshot['steps'], 1):
                    detail('Step ' + str(i), step['status'] + ' · ' + step['step'])
            else:
                detail('Steps', 'No recorded checklist')
        if not task['plans_available']:
            detail('History', 'Plan history incomplete')
        for plan in result['plans']:
            marker = ' (selected)' if result.get('selected_revision') == plan['revision'] else ''
            ui.heading('Plan ' + plan['revision'] + marker)
            detail('', plan['text'])
    elif 'conflicts' in result and isinstance(result['conflicts'], list):
        if not result['conflicts']:
            detail('Conflicts', 'None')
        for item in result['conflicts']:
            fields(item)
    else:
        fields(result)


@contextmanager
def live():
    from todo_codex import Backend
    backend = Backend()
    with backend.connect(passive=True) as rpc, opened(backend.identity, write=True) as index:
        yield index, rpc


def _linked(store, identity):
    goal = store.find(identity)
    record = Link(store.scope, goal['id']).read()
    if not record:
        raise ValueError('No linked Codex thread. Use todo link or todo plan.')
    return goal, record


def _view(selected, args, thread):
    with opened() as index:
        if thread:
            if not THREAD.fullmatch(thread):
                raise ValueError('Invalid Codex thread ID')
            return details(index, selected, thread, all_projects=args.all_projects)
        return dict(tasks=catalog(index, selected, archived=args.archived or
                                  (not args.json and setting('show_archived', False)),
                                  all_projects=args.all_projects, query=args.query,
                                  agents=args.json or setting('show_agents', True)), all_projects=args.all_projects)


def edit_private(index, store, thread, args):
    detail = details(index, store.scope, thread)
    task = detail['task']
    if task['archived'] or task.get('parent') or task.get('available') is False:
        raise ValueError('Choose a current top-level task for edits')
    if args.plan_text is not None:
        text = safe_text(args.plan_text)
        item = uuid.uuid4().hex
        if not text.strip() or not index.plan(thread, 'todo', item, text):
            raise ValueError('Plan must be nonempty and at most 1 MiB')
        revision = next(p['revision'] for p in index.plans(thread) if p['turn'] == 'todo' and p['item'] == item)
    elif args.revision:
        revision = args.revision
        if not any(p['revision'] == revision for p in detail['plans']):
            raise ValueError('No such revision for this thread')
    elif args.objective is not None:
        if not detail['goal_id']:
            raise ValueError('Link the task to a Todo before setting an objective')
        goal, record = _linked(store, detail['goal_id'])
        link = Link(store.scope, goal['id'])
        with link.locked():
            pair = index.get('pair', thread)
            if (link.read() != record or record['thread'] != thread or not same_pair(pair, record)
                    or goal['removed'] or record['backend'] != index.backend):
                raise ValueError('Synchronize the current link first')
            pair['objective'] = check_objective(args.objective)
            index.put('pair', thread, pair)
        return dict(status='pending sync', thread=thread)
    else:
        raise ValueError('Select a plan revision or objective')
    index.put('selection', thread, dict(revision=revision))
    return dict(status='selected', thread=thread, revision=revision)


def perform(selected, args, *, standalone):
    from todo_discovery import load_task
    action = args.action
    if action == 'service':
        from todo_service import manage
        if args.service_action == 'foreground':
            if args.json:
                raise ValueError('Foreground supervision requires a terminal command without --json')
            if args.dry_run:
                return dict(status='planned', backend='foreground')
            from todo_worker import foreground
            return foreground()
        return manage(args.service_action, dry_run=args.dry_run, yes=args.yes)
    if action == 'sync':
        if args.status and args.history:
            raise ValueError('Use --history separately from --status')
        if args.status or args.dry_run:
            from todo_service import hooks_enabled
            with opened() as index:
                return dict(status='planned' if args.dry_run else 'snapshot', history=args.history,
                            enabled=hooks_enabled(),
                            tasks=len(index.rows('task')), conflicts=len(conflicts(index, selected)),
                            worker=index.get('worker', 'status') or dict(connected=False))
        with live() as (index, rpc):
            return synchronize(rpc, index, selected=selected, history=args.history)
    if action == 'conflicts' and not args.resolve:
        if args.field or args.value is not None:
            raise ValueError('Use --resolve when choosing a conflict field')
        goal_id = Goals(selected).find(args.id)['id'] if args.id else None
        with opened() as index:
            return dict(conflicts=conflicts(index, selected, goal_id))
    thread = args.thread
    goal = record = None
    if action == 'codex':
        if thread and args.id:
            raise ValueError('Choose a Todo ID or --thread')
        if args.id:
            goal, record = _linked(Goals(selected), args.id)
            thread = record['thread']
            with opened() as index:
                if record['backend'] != index.backend:
                    raise ValueError('Link is outside the current Codex index. Check the backend and sync.')
        edits = sum([args.save, args.open, args.promote is not None, args.plan_text is not None,
                     args.revision is not None, args.objective is not None])
        if not edits:
            if thread and (args.query or args.archived):
                raise ValueError('Use list filters without a thread ID')
            return _view(selected, args, thread)
        if edits != 1 or args.all_projects or args.archived or args.query or not thread:
            raise ValueError('Choose one action and one task in its own scope')
        detail = _view(selected, args, thread)
        if args.open:
            if args.dry_run:
                return dict(status='planned', thread=thread)
            if args.json or not terminal():
                raise ValueError('Opening Codex requires an interactive terminal')
            return open_thread(selected, thread)
    store = Goals(selected)
    if action == 'link':
        goal = store.find(args.id, False)
    elif action != 'codex':
        goal, record = _linked(store, args.id)
        thread = record['thread']
    if not thread or not THREAD.fullmatch(thread):
        raise ValueError('Invalid Codex thread ID')
    if action == 'conflicts':
        if not args.id or not args.field or ((args.resolve == 'merge') != (args.value is not None)):
            raise ValueError('Supply an ID, --field and --resolve. Only merge accepts --value.')
        with opened() as index:
            pair = index.get('pair', thread)
            observed = (pair or {}).get('conflicts', {}).get(args.field)
            if not same_pair(pair, record) or not observed:
                raise ValueError('No matching conflict')
    if args.dry_run:
        operation = action
        if action == 'codex':
            operation = next(name.replace('_', '-') for name in
                             ('save', 'promote', 'plan_text', 'revision', 'objective')
                             if getattr(args, name) not in (None, False))
        elif action == 'run':
            operation = 'save paused' if args.save else 'activate (can consume usage)'
        elif action == 'link' and args.replace:
            operation = 'replace link'
        elif action == 'conflicts':
            operation = 'resolve ' + args.field + ' with ' + args.resolve
        return dict(status='planned', goal=goal['id'] if goal else None, thread=thread,
                    operation=operation, scope=selected)
    if not args.yes:
        raise ValueError('Review with --dry-run and supply --yes to apply')
    if action == 'unlink':
        unlink(selected, goal, record)
        return dict(status='unlinked', goal=goal['id'], thread=thread)
    if action == 'codex' and not (args.save or args.promote is not None):
        with opened() as reader:
            backend = reader.backend
        with opened(backend, write=True) as index:
            return edit_private(index, store, thread, args)
    with live() as (index, rpc):
        if record and record['backend'] != index.backend:
            raise ValueError('The selected link belongs to another Codex backend')
        if action in ('run', 'pause'):
            if goal['removed']:
                raise ValueError('Cannot run a removed goal')
            return control(index, rpc, store, goal, expected=record, pause=action == 'pause', save=args.save,
                           requested=args.objective)
        task = load_task(rpc, index, thread)
        if action == 'link':
            linked = bind(index, selected, store, goal, task, replace=args.replace)
            return dict(status='linked', goal=goal['id'], thread=linked['thread'])
        if action == 'codex':
            if detail['task']['title'] != task['title'] or detail['steps'] != index.get('steps', thread):
                raise ValueError('Task changed before promotion')
            return import_task(index, store, task, step=args.promote)
        state = reconcile(index, rpc, selected, Link(selected, goal['id']), record,
                          resolve=(args.field, args.resolve, args.value, observed))
        pair = index.get('pair', thread)
        if state not in ('updated', 'conflict') or not same_pair(pair, record) or args.field in pair['conflicts']:
            raise ValueError('Conflict remains unresolved. Check task status and refresh.')
        return dict(status=state, thread=thread, goal=goal['id'])


def open_thread(selected, thread, *, popup_label=None, ready=None):
    from todo_codex import Backend
    from todo_discovery import load_task
    backend = Backend()
    with backend.connect(passive=True) as rpc, opened(backend.identity, write=True) as index:
        task = load_task(rpc, index, thread)
        record = next((r for _, _, r in links(index.backend, selected) if r['thread'] == thread), None)
        if not task_matches(task, selected, record):
            raise ValueError('Cannot open a thread from another scope')
    if ready:
        ready.touch(mode=0o600, exist_ok=False)
    with pane_marker(thread, popup_label):
        return subprocess.call(backend.argv(thread, task['cwd']), cwd=task['cwd'], env=backend.environment)


def execute(selected, args, *, standalone):
    result = perform(selected, args, standalone=standalone)
    if isinstance(result, int):
        return result
    result = {'schema': 1, 'action': args.action, **result}
    if args.json:
        print(json.dumps(result, ensure_ascii=True))
    else:
        render(result, selected=None if getattr(args, 'all_projects', False) else selected)
    return int(bool(result.get('links', {}).get('failed') or result.get('links', {}).get('ambiguous')))
