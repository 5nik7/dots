"""Todo's private task browser. Selector labels never become commands."""
from io import StringIO

from interaction import SelectionEvent
from menu_input import prompt
from menu_pager import page_text
from menus import Entry, Menu, choose
from resources import clean
from todo_commands import parser
from todo_core import Goals
from todo_index import opened
from todo_menu import select
from todo_presentation import identity
from todo_sync_cli import catalog, details, conflicts, perform, render, goal_labels
from todo_worker import setting


def show(result, context, selected):
    stream = StringIO()
    render(result, stream, selected=selected)
    page_text(stream.getvalue(), title='Todo · Codex', context=context)


def confirm(label, context):
    return select(label, [('cancel', 'Cancel'), ('ok', 'Confirm')], context) == 'ok'


def review_conflicts(selected, context):
    with opened() as index:
        items = conflicts(index, selected)
    if not items:
        show(dict(action='conflicts', conflicts=[]), context, selected)
        return
    labels = goal_labels(selected)
    key = select('Conflicts', [(str(i), labels.get(r['goal'], r['goal'][:8]) + ' · ' + r['field'])
                               for i, r in enumerate(items)], context)
    if key is None:
        return
    item = items[int(key)]
    show(dict(action='conflicts', conflicts=[item]), context, selected)
    choices = [('cancel', 'Cancel'), ('todo', 'Keep Todo'), ('codex', 'Keep Codex')]
    if item['field'] != 'status':
        choices.append(('merge', 'Merge'))
    source = select('Choose value', choices, context)
    if not source or source == 'cancel':
        return
    argv = ['conflicts', item['goal'], '--resolve', source, '--field', item['field'], '--yes']
    if source == 'merge':
        argv.append('--value=' + prompt('', 'Merged ' + item['field'], context, multiline=True))
    with opened() as index:
        if item not in conflicts(index, selected):
            raise ValueError('Conflict changed. Review again.')
    invoke(selected, context, argv)


def invoke(selected, context, argv):
    args = parser().parse_args(argv)
    result = perform(selected, args, standalone=False)
    show(dict(action=args.action, **result), context, selected)


def task_actions(selected, context, thread, target):
    from todo_plan import window
    store = Goals(selected)
    with opened() as index:
        data = details(index, selected, thread)
    task, goal_id = data['task'], data['goal_id']
    choices = [('view', 'Details and progress'), ('plans', 'Plans')]
    if not task.get('parent') and not task['archived'] and task.get('available', True):
        choices += [('open', 'Open in Codex'), ('revise', 'New plan revision')]
        if goal_id:
            choices += [('run', 'Run goal'), ('pause', 'Pause goal'), ('save', 'Save paused goal'),
                        ('objective', 'Edit objective'), ('unlink', 'Unlink')]
            if data['steps'] and data['steps']['steps'] and setting('show_steps', True):
                choices.append(('promote', 'Promote checklist step'))
        else:
            choices += [('import', 'Save as Todo'), ('link', 'Link to existing Todo')]
    choice = select('Codex task', choices, context)
    if choice == 'view':
        show(dict(action='codex', **data), context, selected)
        return
    if choice == 'open':
        if context:
            return window(store, None, context, thread=thread)
        from todo_sync_cli import open_thread
        return open_thread(selected, thread)
    if not choice:
        return
    argv = ['codex', '--thread', thread]
    if choice == 'plans':
        plans = data['plans']
        if not plans:
            show(dict(action='codex', **data), context, selected)
            return
        key = select('Plan revision', [(str(i), 'Plan ' + p['revision'] +
                      (' · selected' if data['selected_revision'] == p['revision'] else ''))
                      for i, p in enumerate(plans)], context)
        if key is None:
            return
        plan = plans[int(key)]
        from markdown_viewer import page
        page(plan['text'], title='Plan ' + plan['revision'], context=context)
        if task.get('parent') or task['archived'] or task.get('available') is False:
            return
        argv += ['--revision', plan['revision']]
    elif choice == 'revise':
        argv.append('--plan-text=' + prompt('', 'New plan revision', context, multiline=True))
    elif choice == 'objective':
        argv.append('--objective=' + prompt(data['objective'] or '', 'Objective', context, multiline=True))
    elif choice == 'promote':
        key = select('Promote step', [(str(i), clean(s['step'])) for i, s in enumerate(
            data['steps']['steps'], 1)], context)
        if key is None:
            return
        argv += ['--promote', key]
    elif choice == 'link':
        goals = [g for g in store.goals if not g['removed']]
        if target:
            goal_id = target['id']
        else:
            goal_id = select('Link Todo', [(g['id'], clean(g['title']) + ' · ' + identity(g))
                                          for g in goals], context)
        if not goal_id:
            return
        argv = ['link', goal_id, '--thread', thread]
    elif choice == 'import':
        argv.append('--save')
    elif choice == 'save':
        argv = ['run', goal_id, '--save']
    else:
        argv = [choice, goal_id]
    label = 'Select this plan' if choice == 'plans' else dict(choices)[choice]
    if choice == 'run':
        label = 'Run now (consumes usage)'
    if choice == 'link':
        goal = store.find(goal_id)
        label += ' · ' + identity(goal) + ' · ' + clean(goal['title'])
    if not confirm(label + ' · ' + clean(task['title'] or thread), context):
        return
    with opened() as index:
        current = details(index, selected, thread)
    if (Goals(selected).guard != store.guard or any(current[k] != data[k] for k in
            ('goal_id', 'steps', 'plans', 'objective', 'selected_revision')) or
            current['task']['title'] != task['title']):
        raise ValueError('Selection changed. Review the task again.')
    invoke(selected, context, [*argv, '--yes'])


def browse_tasks(selected, context, target=None):
    archived = setting('show_archived', False)
    view, focus, frame = 'tasks', None, {}
    while True:
        with opened() as index:
            rows = catalog(index, selected, archived=archived, agents=setting('show_agents', True))
            if view == 'plans':
                rows = [t for t in rows if index.plans(t['id'])]
            if view == 'goals':
                rows = [t for t in rows if t['goal_id'] or t['goal_status']]
        entries = [Entry(k, v) for k, v in (
            ('tasks', 'Tasks'), ('plans', 'Plans'), ('goals', 'Goals'),
            ('archived', 'Hide archived' if archived else 'Include archived'),
            ('conflicts', 'Conflicts'), ('status', 'Sync status'), ('sync', 'Sync now'))]
        offset = len(entries)
        labels = goal_labels(selected) if any(t['goal_id'] for t in rows) else {}
        for i, task in enumerate(rows):
            title = ('  ↳ ' if task['parent'] else '') + clean(task['title'] or task['id'])
            status = 'archived' if task['archived'] else task['goal_status'] or task['status']
            label = labels.get(task['goal_id'])
            entries.append(Entry('task-' + str(i), title + ' · ' + clean(status) + (' · ' + label if label else '')))
        try:
            choice = choose(Menu('todo:tasks', 'Codex · ' + view, tuple(entries)), mode='browse',
                            context=context, navigation=frame, compact=True, query=frame.get('query', ''),
                            header='Enter: open  Esc: back',
                            focus_index=next((i + offset for i, t in enumerate(rows) if t['id'] == focus),
                                             offset if rows else None))
        except SelectionEvent:
            return
        if not choice:
            return
        key = choice.id
        if key.startswith('task-'):
            focus = rows[int(key[5:])]['id']
            code = task_actions(selected, context, focus, target)
            if code is not None:
                return code
        elif key == 'archived':
            archived = not archived
        elif key == 'conflicts':
            review_conflicts(selected, context)
        elif key == 'status':
            invoke(selected, context, ['sync', '--status'])
        elif key == 'sync':
            if confirm('Reconcile linked goals in this scope', context):
                invoke(selected, context, ['sync'])
        else:
            view = key
