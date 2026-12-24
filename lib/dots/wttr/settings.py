"""Weather-only access to the same native TOML and reviewed edits as Dots Config."""
import json
import os
import sys

from files.catalog import Presentation
from interaction import SelectionEnded, terminal
from wttr.conditions import MAPS
from wttr.configuration import ROOT, constraints
from wttr.metadata import CONFIG_ACTIONS, CONFIG_OPTIONS, spellings

PREFIX = 'apps.wttr.'
TABLES = tuple(PREFIX + name for name in (*MAPS, 'temperature_scale'))


def help_view():
    from help_adapters import HelpView
    ui = HelpView(prog='wttr', commands=('config', 'set', *CONFIG_ACTIONS))
    ui.heading('Weather configuration')
    ui.detail('Usage', 'wttr config [list|ls|--list|get [KEY]|set [KEY [VALUE]]]')
    ui.detail('Aliases', 'wttr --config [ACTION] or wttr set [KEY [VALUE]]')
    ui.detail('File', 'Use -C PATH or --config=PATH to select a file for a weather report.')
    ui.detail('List', 'Preview temperature bands and weather icons with their colors. Pipe for individual keys.')
    ui.detail('Get', 'Print the saved value. Omit the key to choose it in FZF.')
    ui.detail('Zsh', 'With fzf-tab, type wttr config get icons followed by a space and Tab to search conditions.')
    ui.detail('Set', 'Omit the value to review a change in FZF. An explicit value saves directly.')
    ui.detail('Example', 'wttr set unit_icon unicode')
    ui.heading('Options')
    for flag, value, description in CONFIG_OPTIONS:
        ui.detail(', '.join(spellings(flag)) + (' ' + value if value else ''), description)


def parse(argv):
    from wttr.cli import parser
    options = parser(CONFIG_OPTIONS, 'wttr config')
    options.add_argument('--list', action='store_true')
    args = options.parse_intermixed_args(argv)
    for name in ('color', 'icons'):
        if getattr(args, name):
            os.environ['DOTS_' + name.upper()] = getattr(args, name)
    operands = args.positional
    if args.list:
        operands.insert(0, '--list')
    args.action = None
    if operands:
        args.action = CONFIG_ACTIONS.get(operands.pop(0))
        if args.action is None:
            raise ValueError('choose wttr config list, get or set')
    if len(operands) > {None: 0, 'list': 0, 'get': 1, 'set': 2}[args.action]:
        raise ValueError('too many arguments for wttr config ' + args.action)
    args.key = operands[0] if operands else None
    args.value = operands[1] if len(operands) == 2 else None
    if (args.json_value or args.dry_run) and args.value is None:
        raise ValueError('--json-value and --dry-run require wttr config set KEY VALUE')
    return args


def keys(native):
    # Keep common scalar settings before the condition-code maps.
    return sorted((key for key in native.keys() if key not in TABLES),
                  key=lambda key: (key.count('.') + key.count('['), key))


def print_value(value):
    print(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))


def browse(action, key, selected, context):
    import config_menu as menu
    from picker_style import fit
    if action is None:
        action = menu.select('wttr', [('list', 'List'), ('get', 'Get'), ('set', 'Set')], context)
        if action is None:
            return 0
    if action == 'list':
        return menu.run_action([sys.executable, '-B', str(ROOT/'lib/dots/wttr/cli.py'), 'config', 'list'],
                               kind='output', context=context, title='Weather settings')
    inventory = menu.WeatherInventory(ROOT, selected)
    if key is None:
        choices = []
        for owner in keys(inventory.native):
            value = inventory.native.resolve(owner)['value']
            name = owner.removeprefix(PREFIX)
            choices.append((owner, name + ' · ' + fit(menu.display(owner, value), 40)))
        key = menu.select('wttr·' + action, choices, context)
        if key is None:
            return 0
    row = inventory.row(key)
    if action == 'set':
        # Unconstrained fields hand off to the shared text prompt after FZF closes.
        if not row.constraints or (row.constraints.get('type') == 'string' and
                                   not row.constraints.get('choices') and not menu.icon_editor(row)):
            if menu.select('wttr·' + key.removeprefix(PREFIX), [('edit', 'Edit value'), ('cancel', 'Cancel')],
                           context, menu.details(row)) != 'edit':
                return 0
        notice = menu.edit(inventory, row, context)
        if notice:
            Presentation().detail('Result', notice)
    else:
        print_value(row.value)
    return 0


def direct(args, key, selected):
    from config_wttr import Native, NativePlan
    plan = NativePlan(ROOT, selected) if args.action == 'set' else None
    native = plan.native if plan else Native(ROOT, selected)
    result = dict(schema=1, profile=selected['current'], path=str(native.original))
    if args.action == 'get':
        resolved = native.resolve(key)
        result.update(key=args.key, source=resolved['source'], value=resolved['value'])
        if not args.json:
            print_value(result['value'])
            return 0
    elif plan:
        value = args.value
        spec = constraints(key)
        if spec.get('type') == 'string' and not spec.get('choices') and not args.json_value:
            # Accept completion's quoted string tokens, and keep plain text such
            # as a numeric location or a single digit icon literal.
            if not (value.startswith('"') and value.endswith('"')):
                value = json.dumps(value)
        plan.edit(key, value, json_value=args.json_value)
        result.update(status='preview', items=[dict(item, key=args.key) for item in plan.items])
        if not args.dry_run:
            applied = plan.apply('set')
            result.update(status=applied['status'], transaction=applied.get('id'))
        if not args.json:
            from config_cli import render
            render(result)
            return 0
    else:
        captured = os.environ.get('DOTS_MENU_CAPTURE') == '1'
        tables = not args.json and (sys.stdout.isatty() or captured)
        result['config'] = {owner.removeprefix(PREFIX): native.resolve(owner)['value']
                            for owner in keys(native) if not tables or not owner.startswith(TABLES)}
        if not args.json:
            from config_cli import render_value
            from resources import wrap
            ui = Presentation(force_human=True, minimum_width=1) if tables else Presentation()
            if captured:
                # Leave space for the FZF reader's list gutters after capture.
                ui.width = max(1, ui.width - 4)
            for title in wrap('Weather settings', ui.width):
                ui.heading(title)
            ui.resource_detail('File', native.original)
            for name, value in result['config'].items():
                if value is not None:
                    render_value(ui, name, value)
            if tables:
                from wttr.settings_table import render_tables
                render_tables(ui, native)
            return 0
    print(json.dumps(result))
    return 0


def main(argv):
    args = parse(argv)
    if args.help:
        help_view()
        return 0
    from profile_config import context as profile_context
    selected = profile_context(ROOT)
    key = PREFIX + args.key if args.key is not None else None
    if key in TABLES:
        raise ValueError('choose an individual weather setting')
    guided = (args.action is None or (args.action == 'get' and key is None)
              or (args.action == 'set' and args.value is None))
    if guided and not args.json:
        inherited = os.name != 'nt' and os.environ.get('DOTS_MENU_CONTEXT')
        if (terminal() or inherited) and os.environ.get('TERM') != 'dumb':
            from config_menu import TmuxContext, browser_available
            context = (TmuxContext.from_environment() if os.name != 'nt' and
                       (inherited or os.environ.get('TMUX')) else None)
            if browser_available(context):
                try:
                    return browse(args.action, key, selected, context)
                except SelectionEnded as ended:
                    return ended.status
                except (KeyboardInterrupt, EOFError):
                    return 130
            if args.action is None:
                Presentation(sys.stderr).detail('Config', 'FZF unavailable, listing weather settings')
    if args.action == 'get' and key is None:
        raise ValueError('supply a setting key or use wttr config get in a terminal with FZF')
    if args.action == 'set' and args.value is None:
        raise ValueError('supply KEY VALUE or use wttr config set in a terminal with FZF')
    return direct(args, key, selected)
