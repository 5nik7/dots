"""Trusted, on-demand todo completion. Never execute extensions or write state."""
import os
import subprocess
import sys
from todo_commands import COMMANDS, OPTIONS, option, option_names
from completion_records import candidate_record, requested


def _short_ids(goals):
    # Neighbours in UUID order cover all collisions, including filtered goals.
    ids = sorted(g['id'] for g in goals)
    lengths = dict.fromkeys(ids, 9)
    for first, second in zip(ids, ids[1:]):
        length = 1 + len(os.path.commonprefix((first, second)))
        lengths[first] = max(lengths[first], length)
        lengths[second] = max(lengths[second], length)
    return {key: key[:length] for key, length in lengths.items()}


def _selectors(goals, action, pending, current):
    from todo_core import alias_selector
    short = None
    groups = {'active': [], 'completed': [], 'removed': []}
    for goal in goals:
        group = 'removed' if goal['removed'] else 'completed' if goal['status'] == 'done' else 'active'
        if pending == 'set':
            if goal.get('label'):
                continue
            choices = (goal['id'] + '=',)
        else:
            if action == 'restore' and not goal['removed']:
                continue
            if goal['removed'] and action not in ('restore', 'show', 'brief'):
                continue
            if pending == 'parent' and group != 'active':
                continue
            alias = goal['alias']
            if alias:
                alias = '@' + alias if current.startswith('@') else alias_selector(alias)
            label = goal.get('label')
            if current:
                # Keep overlapping alias, label and UUID prefixes selectable.
                choices = dict.fromkeys((label, alias, goal['id']))
            else:
                if not (label or alias) and short is None:
                    short = _short_ids(goals)
                choices = (label or alias or short[goal['id']],)
        for value in choices:
            if value and value.startswith(current):
                groups[group].append((value, goal, group))
    for matches in groups.values():
        yield from matches


def complete(words, standalone=False, *, display_types=False, goal_rows=''):
    current = words[-1] if words else ''
    previous = words[:-1]
    action, pending, positionals, values, literal = '', None, [], {}, False
    for word in previous:
        if pending:
            values[pending] = word
            pending = None
        elif not literal and word == '--':
            literal = True
        elif not literal and word.startswith('--'):
            name, equal, value = word[2:].partition('=')
            if name not in OPTIONS:
                return
            if option(action, name)[0] == 'flag':
                values[name] = True
            elif equal:
                values[name] = value
            else:
                pending = name
        elif not action and word in COMMANDS and word:
            action = word
        else:
            positionals.append(word)
    lead = ''
    if current.startswith('--') and '=' in current:
        pending, _, current = current[2:].partition('=')
        lead = '--' + pending + '='
    def emit(value, description='', role='value', group=''):
        from resources import clean
        if value.startswith(current) and not any(c in value for c in '\t\r\n\0'):
            row = candidate_record(lead + value, clean(description), role, display_types=display_types)
            print('\t'.join(row + (group,) if group else row))
    names = option_names(action, standalone)
    if pending:
        if pending not in names or pending == 'set' and '=' in current:
            return
        kind = option(action, pending)[0]
        if kind.startswith('choice:'):
            for value in kind[7:].split(','): emit(value)
            return
        if kind == 'directory':
            print('directory\t' + lead + '\t')
            return
        if pending not in ('thread', 'set') and kind not in ('todo-id', 'todo-tag'):
            return
    elif current.startswith('-') and not literal:
        for name in names:
            if standalone or name not in ('project', 'global'):
                if action == 'codex' and name == 'thread' and positionals:
                    continue
                emit('--' + name, option(action, name)[1], 'option')
        emit('--help', 'Show help', 'option')
        return
    elif not action:
        for name, row in COMMANDS.items():
            if name: emit(name, row[0], 'command')
        return
    elif COMMANDS[action][1] and not positionals:
        kind = COMMANDS[action][1][1]
        if kind.startswith('choice:'):
            for value in kind[7:].split(','): emit(value)
            return
        if kind != 'todo-id' or action == 'codex' and 'thread' in values:
            return
    else:
        return
    from todo_core import Goals, scope
    if values.get('global') and values.get('project'):
        return
    selected = scope(standalone=standalone, project=values.get('project'), global_=bool(values.get('global')))
    if pending == 'thread':
        from todo_index import cached_threads
        for thread in cached_threads(selected):
            emit(thread)
        return
    store = Goals(selected)
    if kind == 'todo-tag':
        for tag in sorted({tag for g in store.goals if not g['removed'] for tag in g['tags']}): emit(tag)
        return
    glyphs = {}
    if display_types and goal_rows and (values.get('icons') == 'always'
                                       or goal_rows == 'icons' and values.get('icons') != 'never'):
        from style_config import icon
        glyphs = {False: icon('status.todo_incomplete', '󰄱'), True: icon('status.todo_complete', '󰄵')}
    for value, goal, group in _selectors(store.goals, action, pending, current):
        description = goal['title'] + ' · ' + ('removed' if goal['removed'] else goal['status'])
        if display_types and goal_rows:
            glyph = glyphs.get(goal['status'] == 'done')
            row = (glyph + ' ' if glyph else '') + description + ' · ' + value
            emit(value, row, group=group)
        else:
            emit(value, description)


if __name__ == '__main__':
    try:
        complete(sys.argv[2:], standalone=sys.argv[1] == 'standalone', display_types=requested(),
                 goal_rows=os.environ.get('_DOTS_COMPLETION_TODO_ROWS', ''))
    except (ValueError, OSError, subprocess.SubprocessError):
        pass
