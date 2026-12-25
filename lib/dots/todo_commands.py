"""Single static definition for todo help, parsers, adapters and completion."""
OPTIONS = {
    'global': ('flag', 'Use global goals (standalone todo only)'),
    'project': ('directory', 'Use this project directory (standalone todo only)'),
    'json': ('flag', 'Print versioned JSON without interaction'),
    'markdown': ('flag', 'Export readable Markdown'),
    'print': ('flag', 'Print goals without browsing'),
    'client': ('string', 'Exact invoking tmux client for the popup'),
    'query': ('string', 'Match words in goal text, tags and acceptance criteria'),
    'list-type': ('choice:tree,regular', 'Human list layout; tree includes read-only ancestors'),
    'status': ('choice:open,doing,blocked,done', 'Goal status'),
    'priority': ('choice:high,normal,low', 'Goal priority'),
    'tag': ('todo-tag', 'Goal tag; repeat to filter or set tags; project tag is retained'),
    'due': ('string', 'Due date in YYYY-MM-DD format'),
    'overdue': ('flag', 'Only unfinished goals due before today'),
    'all': ('flag', 'Include completed goals'),
    'removed': ('flag', 'Select removed goals'),
    'title': ('string', 'Replacement goal title'),
    'alias': ('string', 'Explicit unique alias for this goal'),
    'label': ('string', 'Set a unique label (defaults to a short name from the title on add)'),
    'set': ('string', 'Correct a proposed label with FULL_UUID=LABEL, repeatable'),
    'expect': ('string', 'Require the exact review token from a previous labels preview'),
    'notes': ('string', 'Goal notes'),
    'editor': ('flag', 'Use $EDITOR for interactive field edits and new notes'),
    'no-editor': ('flag', 'Use built-in prompts even when todo.use_editor is enabled'),
    'accept': ('string', 'Acceptance criterion; repeat for several'),
    'parent': ('todo-id', 'Parent label, alias or UUID for a new subgoal'),
    'clear': ('choice:notes,due,tags,acceptance,alias', 'Clear a field; repeat for several; clearing tags retains the project tag'),
    'dry-run': ('flag', 'Preview without changing storage'),
    'yes': ('flag', 'Confirm removal without prompting'),
    'recursive': ('flag', 'Remove or restore the complete subtree'),
    'new': ('flag', 'Create a new linked Codex thread; retain the previous conversation'),
    'thread': ('string', 'Exact Codex thread ID'),
    'all-projects': ('flag', 'Include other projects in the Codex browser'),
    'archived': ('flag', 'Include archived threads'),
    'objective': ('string', 'Set the Codex goal objective'),
    'plan-text': ('string', 'Save the supplied plan text'),
    'revision': ('string', 'Select a saved plan revision'),
    'promote': ('string', 'Promote a selected Codex item to a Todo goal'),
    'open': ('flag', 'Open the selected Codex thread'),
    'save': ('flag', 'Save without starting work'),
    'replace': ('flag', 'Replace an existing thread association'),
    'history': ('flag', 'Include historical Codex threads'),
    'resolve': ('choice:todo,codex,merge', 'Choose the source for a conflict resolution'),
    'field': ('choice:title,objective,status', 'Select the conflicting field'),
    'value': ('string', 'Supply the merged field value'),
    'color': ('choice:auto,always,never,none', 'Color mode'),
    'icons': ('choice:auto,always,never', 'Icon mode'),
}
SCOPE = ('global', 'project', 'color', 'icons')
OUTPUT = ('json',)
FILTERS = ('query', 'status', 'priority', 'tag', 'overdue', 'all', 'removed')
EDIT = ('label', 'alias', 'notes', 'priority', 'tag', 'due', 'accept')
EDIT_FIELDS = ('title', 'label', 'alias', 'notes', 'status', 'priority', 'tags', 'due', 'acceptance')
INPUT = ('editor', 'no-editor')
BROWSE = (*FILTERS, 'list-type', *INPUT, 'print', 'json', 'markdown', 'client')
MUTATE = ('dry-run', 'json')
CONFIRM = (*MUTATE, 'yes')
SERVICE_ACTIONS = ('enable', 'disable', 'start', 'stop', 'status', 'uninstall', 'foreground')
SYNC_COMMANDS = {
    'codex': ('Browse Codex threads, goals and plans', ('id', 'todo-id'),
              ('thread', 'all-projects', 'archived', 'query', 'objective', 'plan-text',
               'revision', 'promote', 'open', 'save', *CONFIRM)),
    'link': ('Link a Todo goal to a Codex thread', ('id', 'todo-id'), ('thread', 'replace', *CONFIRM)),
    'unlink': ('Detach the Codex thread without deleting it', ('id', 'todo-id'), CONFIRM),
    'run': ('Start or resume the linked Codex goal', ('id', 'todo-id'), ('objective', 'save', *CONFIRM)),
    'pause': ('Pause the linked Codex goal', ('id', 'todo-id'), CONFIRM),
    'sync': ('Reconcile Todo and Codex', None, ('history', 'status', *MUTATE)),
    'conflicts': ('Review or resolve synchronization conflicts', ('id', 'todo-id'),
                  ('resolve', 'field', 'value', *CONFIRM)),
    'service': ('Manage the Todo synchronization service',
                ('service_action', 'choice:' + ','.join(SERVICE_ACTIONS)), CONFIRM),
}
# summary, positional name/type (optional), option names
COMMANDS = {
    '': ('Browse goals for the Dots project', None, BROWSE),
    'add': ('Create a goal or subgoal', ('title', 'string'), (*EDIT, 'parent', *MUTATE)),
    'labels': ('Review or save missing labels for all goals in this scope', None, ('set', 'expect', *CONFIRM)),
    'list': ('Query and list goals', None, (*FILTERS, 'list-type', 'json', 'markdown')),
    'show': ('Show a goal and its subgoals', ('id', 'todo-id'), ('json', 'markdown')),
    'edit': ('Edit goal fields', ('id', 'todo-id'), ('field', *INPUT, 'title', *EDIT, 'status', 'clear', *MUTATE)),
    'note': ('Append details to goal notes', ('id', 'todo-id'), (*INPUT, *MUTATE)),
    'start': ('Mark a goal in progress', ('id', 'todo-id'), MUTATE),
    'done': ('Complete a goal', ('id', 'todo-id'), MUTATE),
    'reopen': ('Reopen a completed or blocked goal', ('id', 'todo-id'), MUTATE),
    'remove': ('Reversibly remove a goal', ('id', 'todo-id'), ('recursive', 'yes', *MUTATE)),
    'restore': ('Restore a removed goal', ('id', 'todo-id'), ('recursive', *MUTATE)),
    'next': ('Show the highest-ranked actionable goal', None, (*FILTERS, 'json')),
    'brief': ('Print a read-only /plan brief for the goal and its subtree', ('id', 'todo-id'), ()),
    'plan': ('Open the goal and its subtree in Codex Plan Mode', ('id', 'todo-id'), ('new', 'dry-run')),
    **SYNC_COMMANDS,
    'browse': ('Browse goals in the shared popup', None, BROWSE),
    'path': ('Print the selected goal storage path', None, ()),
}
REPEAT = ('tag', 'accept', 'clear', 'set')


def option(action, name):
    if action == 'edit' and name == 'field':
        return 'choice:' + ','.join(EDIT_FIELDS), 'Open one field directly, for example --field notes --editor'
    if action == 'sync' and name == 'status':
        return 'flag', 'Show synchronization status without applying changes'
    if (action in SYNC_COMMANDS or action == 'labels') and name == 'yes':
        return 'flag', 'Confirm the requested change without prompting'
    if action == 'codex' and name == 'query':
        return 'string', 'Search the Codex browser'
    return OPTIONS[name]


def option_names(action, standalone):
    names = (*SCOPE, *COMMANDS[action][2])
    if not standalone and action in SYNC_COMMANDS:
        return tuple(name for name in names if name not in ('global', 'project', 'all-projects'))
    return names


def usage(action):
    if action == 'note': return 'LABEL [TEXT] [OPTIONS]'
    if action == 'codex': return '[LABEL | --thread THREAD] [OPTIONS]'
    if action == 'conflicts': return '[LABEL] [OPTIONS]'
    if action == 'link': return 'LABEL --thread THREAD [OPTIONS]'
    if action == 'service': return '{' + ', '.join(SERVICE_ACTIONS) + '} [OPTIONS]'
    positional = COMMANDS[action][1]
    return (('[TITLE]' if action == 'add' else 'LABEL') + ' ' if positional else '[COMMAND] ' if not action else '') + '[OPTIONS]'


def parser(standalone=False):
    import argparse
    import sys

    class HelpAction(argparse.Action):
        def __call__(self, selected, namespace, values, option_string=None):
            import os
            for name in ('color', 'icons'):
                value = getattr(namespace, name, None)
                if value:
                    os.environ['DOTS_' + name.upper()] = 'never' if value == 'none' else value
            selected.print_help()
            selected.exit()

    from help_adapters import HelpArgumentParser

    class HelpParser(HelpArgumentParser):
        def __init__(self, *args, **kwargs):
            if sys.version_info >= (3, 14): kwargs['color'] = False
            super().__init__(*args, add_help=False, **kwargs)
            self.add_argument('-h', '--help', action=HelpAction, nargs=0, help='Show help')

        def print_help(self, file=None):
            from help_adapters import HelpView
            ui = HelpView(file, detail_indent=2, prog=self.prog,
                          commands=next((tuple(a.choices) for a in self._actions if isinstance(a, argparse._SubParsersAction)), ()))
            ui.heading(self.prog)
            ui.text(self.description, indent=2)
            ui.detail('Usage', self.usage % {'prog': self.prog})
            if 'LABEL' in self.usage or '[COMMAND]' in self.usage:
                ui.detail('Selector', 'Use a saved label, alias, UUID or unique UUID prefix.')
            for item in self._actions:
                if isinstance(item, argparse._SubParsersAction):
                    ui.heading('Commands')
                    for action, child in item.choices.items():
                        ui.detail(action, child.description)
                elif item.option_strings:
                    label = ', '.join(item.option_strings)
                    if item.nargs != 0:
                        label += {'label': ' LABEL', 'set': ' FULL_UUID=LABEL', 'expect': ' TOKEN', 'field': ' FIELD'}.get(item.dest, ' VALUE')
                    ui.detail(label, item.help)

    root = HelpParser(prog='todo' if standalone else 'dots todo',
        description='Project goals with reversible updates. Bare invocation opens a popup in a terminal.')

    def populate(target, action):
        summary, positional, _ = COMMANDS[action]
        target.description = 'Browse goals for the current project or global scope' if standalone and not action else summary
        target.usage = '%(prog)s ' + usage(action)
        for name in option_names(action, standalone):
            kind, description = option(action, name)
            kwargs = dict(help=description, default=argparse.SUPPRESS)
            if action == 'link' and name == 'thread':
                kwargs['required'] = True
            if kind == 'flag':
                kwargs['action'] = 'store_true'
            elif name in REPEAT:
                kwargs['action'] = 'append'
            if kind.startswith('choice:'):
                kwargs['choices'] = kind[7:].split(',')
            target.add_argument('--' + name, **kwargs)
        if positional:
            kwargs = {'nargs': '?'} if action in ('add', 'codex', 'conflicts') else {}
            if positional[1].startswith('choice:'):
                kwargs['choices'] = positional[1][7:].split(',')
            target.add_argument(positional[0], **kwargs)
        if action == 'note':
            target.add_argument('text', nargs='?', help='Text to append; omitted text prompts interactively')
    populate(root, '')
    children = root.add_subparsers(dest='action', metavar='COMMAND', prog=root.prog)
    for action, (summary, _, _) in COMMANDS.items():
        if action:
            populate(children.add_parser(action, help=summary), action)
    root.set_defaults(**{name.replace('-', '_'): False if kind == 'flag' else None
                         for name, (kind, _) in OPTIONS.items()})
    root.set_defaults(action=None, id=None, title=None, text=None)
    return root


def header(action):
    summary, positional, _ = COMMANDS[action]
    route = 'dots todo' + (' ' + action if action else '')
    lines = ['#!/usr/bin/env bash', '# Generated by tools/generate_todo_commands.py.',
             '# dots:summary=' + summary, '# dots:usage=' + usage(action)]
    if positional:
        label = {'title': 'Goal title', 'service_action': 'Service action'}.get(positional[0], 'Goal label, alias, UUID or unique prefix')
        lines.append('# dots:argument=1|' + positional[1] + '|' + label)
    if action == 'note':
        lines.append('# dots:argument=2|string|Text to append')
    for name in option_names(action, standalone=False):
        kind, description = option(action, name)
        lines.append('# dots:option=--' + name + '||' + kind + '|' + description)
    lines.append('# dots:example=' + route + (' "A new goal"' if action == 'add' else ' add "A new goal"' if not action else ' --help'))
    lines += ['DOTS=${DOTS:-$(cd -- "${BASH_SOURCE[0]%/*}/.." && pwd -P)}',
              'exec python3 -B "$DOTS/lib/dots/todo_cli.py" ' + ('"' + action + '" ' if action else '') + '"$@"']
    return '\n'.join(lines) + '\n'
