"""Trusted, on-demand todo completion. Never execute extensions or write state."""
import subprocess
import sys
from todo_commands import COMMANDS, OPTIONS, option, option_names
from completion_records import candidate_record, requested


def complete(words, standalone=False, *, display_types=False):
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
    def emit(value, description='', role='value'):
        from resources import clean
        if value.startswith(current) and not any(c in value for c in '\t\r\n\0'):
            print('\t'.join(candidate_record(lead + value, clean(description), role, display_types=display_types)))
    names = option_names(action, standalone)
    if pending:
        if pending not in names:
            return
        kind = option(action, pending)[0]
        if kind.startswith('choice:'):
            for value in kind[7:].split(','): emit(value)
            return
        if kind == 'directory':
            print('directory\t' + lead + '\t')
            return
        if pending != 'thread' and kind not in ('todo-id', 'todo-tag'):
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
    from todo_core import Goals, scope, alias_selector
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
    else:
        for goal in store.goals:
            if action == 'restore' and not goal['removed']:
                continue
            if (action not in ('restore', 'show', 'brief') or pending == 'parent') and goal['removed']:
                continue
            alias = goal['alias']
            candidate = ('@' + alias if current.startswith('@') else alias_selector(alias)) if alias else None
            value = candidate if candidate and candidate.startswith(current) else goal['id']
            emit(value, goal['title'] + ' · ' + ('removed' if goal['removed'] else goal['status']))


if __name__ == '__main__':
    try:
        complete(sys.argv[2:], standalone=sys.argv[1] == 'standalone', display_types=requested())
    except (ValueError, OSError, subprocess.SubprocessError):
        pass
