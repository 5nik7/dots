"""Shared todo command boundary; presentation and interaction stay optional."""
import json
import os
from pathlib import Path
import subprocess
import sys

from todo_commands import OPTIONS, SYNC_COMMANDS, option_names, parser
from todo_core import Goals, scope, SCHEMA
from interaction import SelectionEnded, terminal, gum_confirm
from resources import clean
from todo_brief import brief


def markdown(selected, goals):
    lines = ['# Goals: ' + clean(selected['root'] or 'global'), '']
    for goal in goals:
        lines += ['## ' + clean(goal['title']), '',
                  'ID: `' + goal['id'] + '`',
                  'Status: ' + goal['status'] + ' | Priority: ' + goal['priority'] +
                  (' | Due: ' + goal['due'] if goal['due'] else '')]
        if goal.get('alias'):
            lines.append('Alias: `' + goal['alias'] + '`')
        if goal['parent']:
            lines.append('Parent: `' + goal['parent'] + '`')
        if goal['removed']:
            lines.append('Removed: ' + goal['removed'])
        if goal['tags']:
            lines.append('Tags: ' + ', '.join(clean(t) for t in goal['tags']))
        if goal['notes']:
            lines += ['', *[clean(line) for line in goal['notes'].splitlines()]]
        if goal['acceptance']:
            lines += ['', 'Acceptance criteria:', '', *['- ' + clean(item) for item in goal['acceptance']]]
        lines.append('')
    if not goals:
        lines += ['No matching goals.', '']
    return '\n'.join(lines)


def render(selected, goals, *, detailed=False, listing=False, all_goals=None, list_type=None):
    from files.catalog import Presentation
    from todo_presentation import summary, detail
    from picker_style import named_styles
    from todo_presentation import configure
    ui = configure(Presentation(detail_indent=2))
    styles = named_styles(ui)
    ui.heading(('Goal' if detailed and len(goals) == 1 else 'Goals') + ' · ' + (Path(selected['root']).name if selected['root'] else 'global'))
    if selected['root']:
        ui.resource_detail('Project', selected['root'], label_width=0 if listing else 10)
    if not detailed or len(goals) != 1:
        ui.detail_spans('Goals', [(str(len(goals)), None)], label_width=0 if listing else 10)
    if not goals:
        ui.detail_spans('', [('No matching goals. Use add to create one.', None)], label_width=0, label_gap=0)
    from config_values import value
    from todo_tree import tree
    view=tree(goals,all_goals or goals) if listing and (list_type or value('formatting.apps.todo.list_type','tree'))=='tree' else [(g,0,False) for g in goals]
    base_indent=ui.detail_indent
    for index, (goal,depth,context) in enumerate(view):
        ui.detail_indent=base_indent+min(128,depth*ui.formatting.get('level_indent',2))
        if detailed:
            ui.emit()
            detail(ui, goal, goals=all_goals or goals, styles=styles)
        else:
            if listing and index:
                for _ in range(ui.formatting.get('row_gap',1)):ui.emit()
            summary(ui, goal, styles, stacked=listing, context=context, child=bool(depth))


def export(goals):
    """Keep the version-2 goal API stable. The labels report exposes the mapping."""
    return [{k: v for k, v in goal.items() if k != 'label'} for goal in goals]


def render_labels(result):
    from files.catalog import Presentation
    from picker_style import named_styles
    from todo_presentation import configure, field, state, status_style
    ui = configure(Presentation(detail_indent=2))
    styles = named_styles(ui)
    ui.heading('Todo labels')
    ui.resource_detail('Scope', result['scope']['root'] or 'global')
    ui.detail('Goals', str(len(result['labels'])))
    ui.detail('Assignments', str(result['pending']))
    repairs = set(result['tag_repairs'])
    for row in result['labels']:
        ui.emit()
        origin = row['source'] + (' · repair tag' if row['id'] in repairs else '')
        spans = [(row['label'], field('alias', fallback=styles['accent'])),
                 (' · ', styles['muted']), (state(row), status_style(row, styles)),
                 (' · ' + origin, styles['muted'])]
        ui.detail_spans('', spans, label_width=0, label_gap=0)
        ui.detail_spans('', [(row['title'], field('title', fallback=styles['emphasis']))], label_width=0, label_gap=0)
        ui.detail_spans('', [(row['id'], field('id', fallback='94'))], label_width=0, label_gap=0)
    ui.emit()
    ui.detail('Result', result['status'])
    if result['transaction']:
        ui.detail('Transaction', result['transaction'])
    if result['status'] == 'planned':
        ui.detail('Review', result['review'])
        ui.detail('Correct', 'Repeat --set FULL_UUID=LABEL for each correction.')
        ui.detail('Save', 'Repeat the reviewed options with --yes --expect ' + result['review'])


def confirm_remove(goal, recursive=False):
    if not terminal():
        raise ValueError('removal requires --yes when not interactive')
    title = 'Remove ' + clean(goal['title']) + (' and its subtree?' if recursive else '?')
    answer = gum_confirm(title, 'Remove')
    if answer is None:
        print(title, file=sys.stderr)
        answer = input('Remove? [y/N] ').strip().casefold() in ('y', 'yes')
    if not answer:
        raise SelectionEnded(130)


def field_changes(args):
    return dict(title=args.title, label=args.label, alias=args.alias, notes=args.notes, priority=args.priority, tags=args.tag,
                due=args.due, acceptance=args.accept, status=args.status,
                parent=args.parent, clear=args.clear, recursive=args.recursive)


def run(argv=None, *, standalone=False, expected=None):
    command = parser(standalone)
    args = command.parse_args(argv)
    allowed = option_names(args.action or '', standalone)
    for name in OPTIONS:
        if name == 'title' and args.action == 'add':
            continue  # The creation title is positional, not --title.
        value = getattr(args, name.replace('-', '_'))
        if value is not None and value is not False and name not in allowed:
            command.error('--' + name + ' is not supported by ' + str(args.action))
    if getattr(args, 'global') and args.project:
        command.error('--global and --project are mutually exclusive')
    if args.json and args.markdown:
        command.error('--json and --markdown are mutually exclusive')
    if args.editor and args.no_editor:
        command.error('--editor and --no-editor are mutually exclusive')
    if args.editor or args.no_editor:
        if args.json or args.dry_run or args.markdown or args.print:
            command.error('editor options require interactive input')
        if args.action is None and (not terminal() or os.environ.get('TERM') == 'dumb'):
            command.error('editor options require an interactive Todo browser')
    if args.action == 'sync' and isinstance(args.status, str):
        command.error('sync --status does not take a goal status')
    for name in ('color', 'icons'):
        value = getattr(args, name)
        if value:
            os.environ['DOTS_' + name.upper()] = 'never' if value == 'none' else value
    selected = scope(standalone=standalone, project=args.project, global_=getattr(args, 'global'))
    if args.action in SYNC_COMMANDS:
        from todo_sync_cli import execute
        return execute(selected, args, standalone=standalone)
    if args.action == 'path':
        print(selected['path'])
        return 0
    store = Goals(selected)
    action = args.action
    if action == 'labels':
        if args.yes and args.dry_run:
            command.error('labels accepts either --dry-run or --yes')
        result = store.labels(args.set or (), apply=args.yes, expect=args.expect)
        if args.json:
            print(json.dumps(result, ensure_ascii=True))
        else:
            render_labels(result)
        return 0
    if action == 'plan':
        from todo_plan import launch
        return launch(store, store.find(args.id, False), new=args.new, dry_run=args.dry_run)
    if action in (None, 'browse') and not (args.json or args.markdown or args.print):
        if action == 'browse' or (terminal() and os.environ.get('TERM') != 'dumb'):
            from todo_menu import browse, Handoff
            result = browse(selected, args)
            return result.code if isinstance(result, Handoff) else result
    action = action or 'list'
    if action in ('list', 'browse', 'next'):
        goals = store.selected(args)
        if action == 'next':
            goals = [g for g in goals if not g['removed'] and g['status'] in ('open', 'doing')
                     and not any(not c['removed'] and c['status'] != 'done' for c in store.descendants(g['id']))][:1]
    elif action in ('show', 'brief'):
        goal = store.find(args.id)
        if action == 'brief':
            print(brief(store, goal), end='')
            return 0
        goals = [goal, *store.descendants(goal['id'])]
    else:
        changes = field_changes(args)
        if action == 'note':
            note = args.text
            if note is not None and (args.editor or args.no_editor):
                command.error('omit TEXT when choosing a note editor')
            if note is None:
                if args.json or args.dry_run or not terminal():
                    command.error('note requires TEXT when noninteractive or using --json/--dry-run')
                store.find(args.id, False)
                from todo_input import new_note
                note = new_note(args)
                if note is None:
                    return 0
            changes['note'] = note
        if action == 'add' and args.title is None:
            if args.json or args.dry_run or not terminal():
                command.error('add requires TITLE when noninteractive or using --json/--dry-run')
            from todo_input import prompt
            changes['title'] = prompt('', 'New goal title')
        if action == 'edit':
            supplied = args.clear or any(v is not None for k, v in changes.items() if k not in ('recursive', 'clear'))
            if supplied and (args.field or args.editor or args.no_editor):
                command.error('omit replacement values and --clear when choosing an interactive field or editor')
            if not supplied:
                if args.json or args.dry_run or not terminal():
                    command.error('edit requires field options when noninteractive or using --json/--dry-run')
                from todo_input import use_editor
                from todo_menu import edit_fields
                changes = edit_fields(store.find(args.id, False), None, field=args.field, editor=use_editor(args))
                if changes is None:
                    raise SelectionEnded(130)
                if not changes:
                    return 0
        if action == 'remove' and not args.yes and not args.dry_run:
            if args.json:
                command.error('--json removal requires --yes or --dry-run')
            confirm_remove(store.find(args.id, False), args.recursive)
        result = store.mutate(action, args.id, dry_run=args.dry_run, expected=expected, **changes)
        if args.json:
            result['goals'] = export(result['goals'])
            print(json.dumps(result, ensure_ascii=True))
        else:
            render(selected, result['goals'])
            from files.catalog import Presentation
            ui = Presentation(detail_indent=2)
            ui.detail('Result', 'No changes made (dry run)' if result['status'] == 'planned' else result['status'])
            if result['transaction']: ui.detail('Transaction', result['transaction'])
        return 0
    if args.json:
        print(json.dumps(dict(schema=SCHEMA, scope=selected, goals=export(goals)), ensure_ascii=True))
    elif args.markdown:
        print(markdown(selected, goals), end='')
    else:
        render(selected, goals, detailed=action == 'show', listing=action in ('list', 'browse'),all_goals=store.goals,list_type=args.list_type)
    return 0


def main(argv=None, *, standalone=False):
    try:
        return run(argv, standalone=standalone)
    except SelectionEnded as error:
        return error.status
    except (KeyboardInterrupt, EOFError):
        return 130
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print('todo: ' + clean(str(error)), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
