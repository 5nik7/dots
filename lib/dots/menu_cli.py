"""Curated Dots family menus with explicit navigation and terminal ownership."""
import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
import sys

from command_metadata import read
from interaction import SelectionEnded, SelectionEvent, terminal
from menus import Entry, Menu, add_arguments, choose, dots_argv, run_action, review_output, show_message
from menu_tmux import TmuxContext
from resources import clean
from style_config import icon as style_icon


@dataclass(frozen=True)
class Action:
    id: str
    label: str
    route: tuple
    options: tuple = ()
    kind: str = 'output'
    icon: str = '󰈔'
    tool: str = ''
    submenu: str = ''
    prompt: str = ''


def group(name, icon, *, route=None, tool=''):
    return Action(name, name, route or (name,), kind='submenu', icon=icon, tool=tool, submenu=name)


def help_action(family=''):
    if family == 'anodize':
        return Action('help', 'help', ('anodize',),
                      ('--logo=text', '--logo-layout=horizontal', '--help'), icon='󰋖')
    route = ('menu', 'tmux') if family == 'tmux' else tuple(family.split('/')) if family else ()
    return Action('help', 'help', ('help', *route), icon='󰋖')


def leaves(family, names):
    return tuple(Action(name, name, (*family.split('/'), name)) for name in names.split())


BOOKMARK_PICKER = Action('bookmarks', 'bookmarks', ('www', 'bookmarks'), ('--pick',),
                         kind='popup', icon='󰃀')
ADD_BOOKMARK = Action('add-bookmark', 'add bookmark', ('www', 'bookmarks'), ('--add',),
                      icon='󰃂', prompt='Bookmark URL (HTTPS)')
EDIT_BOOKMARK = Action('edit-bookmark', 'edit bookmark', ('www', 'bookmarks', 'edit'),
                       kind='popup', icon='󰏫')

ACTIONS = (
    Action('projects', 'projects', ('menu', 'projects'), kind='terminal', icon='󰉋'),
    Action('wttr', 'weather', ('wttr', 'browse'), kind='popup', icon=''),
    Action('todo', 'todo', ('todo', 'browse'), kind='popup', icon='󰄬'),
    Action('bak', 'backups', ('bak', 'browse'), kind='terminal', icon='󰁯'),
    BOOKMARK_PICKER,
    group('www', '󰖟'),
    Action('config', 'config', ('config', 'browse'), kind='popup', icon='󰒓'),
    group('clipboard', '󰅌'),
    group('cleanup', '󰃢'),
    group('fonts', '󰛖'),
    Action('keys', 'keys', ('keys',), ('--browse',), 'popup', '󰌆'),
    group('tmux', '', route=('menu', 'tmux'), tool='tmux'),
    group('files', '󰉋'), group('git', '', tool='git'), group('theme', '󰏘'),
    group('anodize', '󰏘'), group('blastoff', '󱓞'), group('pkgs', '󰏖'),
    group('debug', '󰃤'), group('profile', '󰀵'),
    group('wiki', '󰈙'),
    Action('env', 'env', ('env',), icon='󰒓'),
)
FAMILIES = {
    'www': (
        Action('current', 'open current repository or Google', ('www',), kind='terminal', icon='󰖟'),
        Action('open', 'open URL', ('www',), ('--open',), kind='terminal', icon='󰌷', prompt='Open HTTPS URL'),
        Action('search', 'search Google', ('www',), ('--search',), kind='terminal', icon='󰍉', prompt='Search Google'),
        BOOKMARK_PICKER,
        ADD_BOOKMARK,
        EDIT_BOOKMARK,
    ),
    'cleanup': (Action('run', 'review ordinary cleanup', ('cleanup', 'run'), kind='terminal'),
                Action('scan', 'scan cleanup candidates', ('cleanup', 'scan')),
                Action('groups', 'cleanup groups', ('cleanup', 'groups')),
                Action('checkpoints', 'review old checkpoints', ('cleanup', 'run'),
                       ('--group','project-checkpoints','--group','sensitive-checkpoints','--group','unclassified-checkpoints'), kind='terminal'),
                Action('history', 'cleanup history', ('cleanup', 'history')),
                Action('zsh-history', 'review Zsh history', ('zsh', 'history', 'clean'), kind='terminal'),
                Action('report', 'latest report', ('cleanup', 'report')),
                Action('configuration', 'configuration', ('config','browse'), ('--query','cleanup'), kind='popup')),
    'clipboard': (Action('browse','history',('clipboard','browse'),kind='popup'),
                  Action('status','capture status',('clipboard','status')),
                  Action('capture','save current clipboard',('clipboard','capture'),kind='terminal'),
                  Action('pause','pause capture',('clipboard','pause'),kind='terminal'),
                  Action('resume','resume capture',('clipboard','resume'),kind='terminal'),
                  Action('configuration','configuration',('config','browse'),('--query','clipboard'),kind='popup')),
    'fonts': (Action('installed', 'installed fonts', ('fonts', 'installed'), kind='popup'),
              Action('set', 'set application font', ('fonts', 'set'), kind='popup'),
              Action('downloaded', 'downloaded fonts', ('fonts', 'browse'), ('--downloaded',), kind='popup'),
              Action('browse', 'browse fonts', ('fonts', 'browse'), kind='popup'),
              Action('icons', 'icon search', ('fonts', 'icons'), kind='popup'),
              Action('current', 'current fonts', ('fonts', 'current')),
              Action('defaults', 'saved font defaults', ('fonts', 'defaults')),
              Action('restore', 'restore saved font defaults', ('fonts', 'restore'), kind='terminal'),
              Action('directories', 'font directories', ('fonts', 'directories')),
              Action('targets', 'application targets', ('fonts', 'targets')),
              Action('configuration', 'font configuration', ('config', 'browse'), ('--query','fonts'), kind='popup')),
    'blastoff': (
        Action('pick', 'choose theme', ('blastoff', 'pick'), kind='terminal'),
        Action('current', 'current theme', ('blastoff', 'current')),
        Action('list', 'themes', ('blastoff', 'theme', 'list')),
        Action('edit', 'edit active configuration', ('blastoff', 'theme', 'edit'), kind='terminal'),
        Action('save', 'save active theme', ('blastoff', 'theme', 'save'), kind='terminal'),
        Action('modules', 'browse modules', ('blastoff', 'module', 'show'), kind='terminal'),
        Action('backups', 'backups', ('blastoff', 'backup', 'list')),
        Action('doctor', 'doctor', ('blastoff', 'doctor')),
    ),
    'pkgs': (
        *tuple(Action(name, name, ('pkgs', name), kind='terminal')
               for name in ('search', 'install', 'uninstall')),
        Action('list', 'installed packages', ('pkgs', 'list'), ('--installed',)),
        Action('upgrade', 'upgrade user-wide packages', ('pkgs','upgrade'), kind='package'),
        Action('upgradable', 'upgradable packages', ('pkgs','upgrade'), ('--list',)),
        Action('cleanup', 'review source installs for removal', ('pkgs','cleanup'), kind='terminal'),
        Action('refresh', 'refresh', ('pkgs','refresh'), kind='terminal'),
        Action('export', 'export packages', ('pkgs','export'), kind='package'),
        Action('update-manifest', 'update package manifest', ('pkgs','export'), ('--update',), kind='package'),
        Action('manifest', 'inspect package manifest', ('pkgs','manifest'), kind='package'),
        Action('restore', 'restore package manifest', ('pkgs','restore'), kind='package'),
        Action('configuration', 'package configuration', ('config','browse'), ('--query','pkgs'), kind='popup'),
        *leaves('pkgs', 'managers doctor'),
    ),
    'tmux': (
        Action('sessions', 'sessions', ('menu', 'tmux', 'sessions'), kind='session', icon='', tool='tmux'),
        Action('keys', 'keys', ('menu', 'tmux', 'keys'), ('--browse',), 'popup', '󰌆', 'tmux'),
    ),
    'files': (Action('browse', 'browse', ('files', 'browse'), kind='terminal', icon='󰉋'),
              Action('install', 'review and install components', ('files', 'install'), kind='terminal'),
              Action('backups', 'manage retained backups', ('bak', 'browse'), kind='terminal'),
              Action('uninstall', 'uninstall components', ('files', 'uninstall'), kind='terminal'),
              Action('add', 'add', ('files', 'add'), kind='terminal', icon='󰉋'),
              Action('find', 'find unregistered links', ('files', 'find'), kind='terminal'),
              Action('relink', 'relink profile files', ('files', 'relink'), ('-i',), kind='terminal'),
              Action('prune', 'prune stale mappings', ('files', 'prune'), ('-i',), kind='terminal'),
              Action('sync', 'sync profile files', ('files', 'sync'), ('-i',), kind='terminal'),
              *leaves('files', 'list history sources')),
    'git': (*leaves('git', 'status info'),
            Action('submodules', 'submodules', ('git', 'submodules'), kind='submenu', submenu='git/submodules', icon=''),
            Action('wiki', 'wiki', ('git', 'wiki'), kind='submenu', submenu='git/wiki', icon='󰈙'),
            Action('publish', 'publish', ('git', 'publish'), ('--all',), kind='terminal', icon=''),
            Action('sync', 'sync', ('git', 'sync'), kind='sync', icon='')),
    'git/submodules': (Action('list', 'list', ('git', 'submodules')),
                       *leaves('git/submodules', 'info status')),
    'git/wiki': (*leaves('git/wiki', 'status info'),
                 Action('publish', 'publish', ('git', 'wiki', 'publish'), ('--all',), kind='terminal', icon=''),
                 Action('sync', 'sync', ('git', 'wiki', 'sync'), kind='sync', icon='')),
    'theme': (Action('show', 'colors', ('theme', 'colors')),
              Action('styles', 'styles', ('theme', 'colors'), options=('styles',)),
              Action('syntax', 'syntax', ('theme', 'colors'), options=('syntax',)),
              Action('list', 'list', ('theme', 'list')),
              Action('switcher', 'switcher', ('theme', 'switcher'), kind='terminal', icon='󰏘'),
              Action('files', 'files', ('theme', 'files', 'browse'), kind='terminal', icon='󰈔'),
              Action('backgrounds', 'backgrounds', ('theme', 'bg', 'switcher'), kind='terminal', icon='󰸉'),
              Action('plugins', 'plugins', ('theme', 'plugins'), kind='submenu', submenu='theme/plugins')),
    'theme/plugins': leaves('theme/plugins', 'list doctor'),
    'anodize': (*tuple(Action(name, name, ('anodize', name),
                       ('--interactive', '--logo=text', '--logo-layout=base') if name in ('preview', 'extract') else ('--interactive',),
                       'document' if name in ('preview', 'extract') else 'terminal', '󰏘')
                       for name in ('create', 'extract', 'patina', 'edit', 'preview', 'apply')),
                Action('list', 'list', ('anodize', 'list'))),
    'debug': (*leaves('debug', 'check startup path cache'),
              Action('demos', 'Output demos', ('debug', 'demo'), kind='submenu', submenu='debug/demo', icon='󰃤')),
    'debug/demo': (
        *tuple(Action(name, name + ' animation', ('debug', 'demo'), (name,), kind='terminal')
               for name in ('progress', 'spinner')),
        Action('progress-presets', 'all spinners and progress bars', ('debug', 'progress'), kind='terminal'),
        Action('spinner-presets', 'spinner presets', ('debug', 'spinner'), kind='terminal'),
        Action('progbar-presets', 'progress bar presets', ('debug', 'progbar'), kind='terminal'),
        *tuple(Action('sample-help' if name == 'help' else name, name + ' snapshot', ('debug', 'demo'), (name, '--static'))
               for name in ('pkgs', 'git', 'files', 'messages', 'help', 'all')),
        Action('progress-static', 'progress snapshot', ('debug', 'demo'), ('progress', '--static')),
        Action('spinner-static', 'spinner snapshot', ('debug', 'demo'), ('spinner', '--static')),
    ),
    'profile': (*leaves('profile', 'show list paths layers files commands env check'),
                Action('check-all', 'check all', ('profile','check'), ('--all',)),
                Action('create', 'create overrides', ('profile','create'), ('--pick',), kind='terminal'),
                Action('edit', 'edit overrides', ('profile','edit'), ('--pick',), kind='terminal'),
                Action('activate', 'activate overrides', ('profile','activate'), ('--pick',), kind='terminal'),
                Action('deactivate', 'deactivate overrides', ('profile','deactivate'), kind='terminal')),
    'wiki': (Action('browse', 'browse', ('wiki', 'browse'), kind='popup', icon='󰈙'),
             Action('search', 'search topics', ('wiki', 'browse'), kind='wiki-search', icon='󰈙'),
             *leaves('wiki', 'list check'),
             Action('markdown-viewer', 'markdown viewer', ('config', 'set'), ('cli.markdown_viewer',), kind='popup'),
             Action('configuration', 'wiki configuration', ('config', 'browse'), ('--query','wiki'), kind='popup')),
}


def actions(family=''):
    return (*FAMILIES[family], help_action(family)) if family else ACTIONS


def entry(root, action, *, windows=None):
    windows = os.name == 'nt' if windows is None else windows
    reason = ''
    path = (root / 'lib/dots/metadata/help.meta' if action.route[0] == 'help'
            else root / 'bin' / ('dots-' + '-'.join(action.route)))
    description = 'Browse ' + action.label + ' workflows' if action.submenu else action.label
    if path.is_file():
        description = read(path)['summary'] or description
    elif not action.submenu:
        reason = 'Command is missing from this checkout'
    tool = action.tool or ('git' if action.route[0] == 'git' else '')
    if windows and tool == 'tmux':
        reason = 'Tmux menus are unavailable on native Windows'
    elif windows and action.route[0] == 'zsh':
        reason = 'Zsh history maintenance requires Termux, Linux or WSL'
    elif windows and action.route[0] == 'pkgs' and not action.submenu and action.id != 'manifest' and not shutil.which('winget.exe'):
        reason = 'WinGet is unavailable; install Windows App Installer explicitly'
    elif tool and not shutil.which(tool):
        reason = tool + ' is unavailable'
    if action.route[0] in ('theme', 'anodize') and sys.version_info < (3, 11):
        reason = 'Theme commands require Python 3.11 or newer'
    if action.route[0] == 'wttr' and sys.version_info < (3, 11):
        reason = 'Weather commands require Python 3.11 or newer'
    key = {'wttr':'weather.title', 'todo':'status.todo', 'config':'files.configuration', 'keys':'navigation.keys', 'tmux':'navigation.session', 'files':'files.directory', 'git':'git.repository', 'wiki':'menu.wiki', 'help':'navigation.help', 'edit-bookmark':'navigation.edit'}.get(action.id, 'menu.'+action.id)
    if action.route[0] == 'wiki': key = 'menu.wiki'
    return Entry(action.id, action.label, description, not reason, reason, style_icon(key, action.icon),key)


def launcher(root, *, family='', windows=None, interactive=False):
    choices = actions(family)
    if interactive and not family:
        choices = sorted(choices, key=lambda action: action.label.casefold())
    return Menu('dots' + (':' + family if family else ''),
                'dots / ' + family.replace('/', ' / ') if family else 'Dots menu',
                tuple(entry(root, a, windows=windows) for a in choices))


def invoke(root, action, context):
    """Return True for session navigation, or a typed Todo terminal/output handoff."""
    current = entry(root, action)
    if not current.available:
        show_message(current.reason, context=context, title=action.label, code=2)
        return False
    if action.id == 'todo' and action.route == ('todo', 'browse'):
        from todo_commands import parser
        from todo_core import scope
        from todo_menu import browse, Handoff
        outcome = browse(scope(), parser().parse_args(['browse']), context=context)
        if isinstance(outcome, Handoff):
            return outcome
        return False
    if action.kind == 'session':
        from menu_sessions import browse
        outcome = browse(context)
        if outcome.message:
            show_message(outcome.message, context=context, title='Tmux sessions', code=outcome.code)
        if outcome.selected and outcome.code == 0:
            return True
        if outcome.code not in (0, 130):
            show_message('Session attachment failed.', context=context, title='Tmux sessions', code=outcome.code)
        return False
    kind = action.kind
    if kind == 'wiki-search':
        from menu_input import prompt
        query = prompt('', 'Search documentation topics', context, back=True)
        if not query or not query.strip(): return False
        run_action(dots_argv(['wiki', 'browse', '--query=' + query], root=root),
                   kind='popup', context=context, title='Wiki topics')
        return False
    if kind == 'package':
        from menu_input import prompt
        sys.path.insert(0, str(root/'plugins/pkgs'))
        from pkgs_lib.manifests import guards, default_path
        from pkgs_lib.common import Error as PackageError
        route = [*action.route, *action.options]
        filename = None
        if action.id != 'upgrade':
            filename = prompt(str(default_path(root)), 'Package manifest file', context, back=True)
            if not filename: return False
            route += ['--output', filename] if action.route[-1] == 'export' else [filename]
        if action.id == 'manifest':
            run_action(dots_argv(route, root=root), kind='output', context=context, title='Package manifest')
            return False
        check = guards(filename)
        result = review_output(dots_argv([*route, '--dry-run'], root=root), context=context, title='Preview: '+action.label)
        if result.code or not result.reviewed: return False
        selected = choose(Menu('pkgs-confirm', 'Run '+action.label+'?', (
            Entry('cancel','Cancel'), Entry('apply','Run'))), mode='browse', context=context, compact=True)
        if selected is None or selected.id == 'cancel': return False
        if selected.id != 'apply': raise ValueError('invalid package confirmation')
        try: check()
        except PackageError as error: raise ValueError(str(error)) from None
        run_action(dots_argv([*route, '--yes'], root=root), kind='terminal', context=context, title=action.label)
        return False
    if kind == 'sync':
        result = review_output(dots_argv([*action.route, '--dry-run'], root=root),
                               context=context, title='Preview: dots ' + ' '.join(action.route))
        if result.code or not result.reviewed:
            return False
        confirmation = Menu('git-sync-confirm', 'Sync repositories?', (
            Entry('cancel', 'Cancel'), Entry('sync', 'Sync')))
        selected = choose(confirmation, mode='browse', context=context, compact=True,
                          prompt='dots·' + '·'.join(action.route))
        if selected is None or selected.id == 'cancel':
            return False
        if selected.id != 'sync':
            raise ValueError('invalid sync confirmation')
        kind = 'terminal'
    arguments = [*action.route, *action.options]
    if action.prompt:
        from menu_input import prompt
        try:
            value = prompt('', action.prompt, context, back=True)
            if value is None:
                return False
            if action == ADD_BOOKMARK:
                from www_cli import normalize_url
                arguments.append(normalize_url(value))
                name = prompt('', 'Bookmark name (optional)', context, back=True)
                if name is None:
                    return False
                if name.strip():
                    arguments.append('--name=' + name)
                icon = prompt('', 'Bookmark icon (blank for automatic)', context, back=True)
                if icon is None:
                    return False
                if icon.strip():
                    arguments.append('--icon=' + icon)
            elif value.strip():
                arguments.extend(['--', value])
            else:
                return False
        except (EOFError, KeyboardInterrupt):
            return False
    code = run_action(dots_argv(arguments, root=root), kind=kind,
                      context=context, title='dots ' + ' '.join(action.route))
    if action == EDIT_BOOKMARK and code == 2:
        # The interactive editor already displayed its validation failure in the
        # invoking client. The launcher still reports failures to start the child.
        return False
    # Output readers and hosted terminal failures already display their status.
    if code not in (0, 130) and (kind == 'popup' or context is None and kind in ('terminal', 'document')):
        show_message('The workflow failed.', context=context, title=action.label, code=code)
    return False


def run(args):
    root = Path(os.environ.get('DOTS') or Path(__file__).resolve().parents[2])
    if not root.is_absolute():
        raise ValueError('menu checkout root must be absolute')
    interactive = args.menu_mode == 'browse' or (args.menu_mode == 'auto' and terminal() and os.environ.get('TERM') != 'dumb')
    if not interactive:
        choose(launcher(root, family=getattr(args, 'family', '')), mode=args.menu_mode, query=args.query)
        return 0
    context = None
    if os.name != 'nt' and os.environ.get('DOTS_MENU_CONTEXT'):
        context = TmuxContext.from_environment()
        if args.client and args.client != context.client:
            raise ValueError('requested tmux client differs from the inherited menu context')
    elif os.name != 'nt' and os.environ.get('TMUX'):
        context = TmuxContext.capture(client=args.client)
    elif args.client:
        raise ValueError('--client requires an inherited tmux server and pane')
    stack = [dict(family=getattr(args, 'family', ''), query=args.query)]
    while stack:
        frame = stack[-1]
        family = frame['family']
        try:
            selected = choose(launcher(root, family=family, interactive=True), mode='browse', query=frame['query'],
                              context=context, compact=True, navigation=frame, preserve_row_styles=True,
                              prompt='dots' + ('·' + family.replace('/', '·') if family else ''))
        except SelectionEvent as event:
            if event.action == 'back':
                stack.pop()
                if not stack:
                    return 130
                continue
            action = help_action(family)
        else:
            if selected is None:  # Missing-tool fallback printed a useful listing.
                return 0
            action = next(a for a in actions(family) if a.id == selected.id)
            if action.submenu and selected.available:
                stack.append(dict(family=action.submenu, query=''))
                continue
        try:
            outcome = invoke(root, action, context)
            if outcome:
                if action.id == 'todo':
                    from todo_menu import Handoff
                    if isinstance(outcome, Handoff): return outcome.code
                return 0
        except (SelectionEnded, SelectionEvent):
            continue  # A delegated browser was canceled, not the launcher.
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            # Stale contexts also fail message hosting, leaving main to report
            # the failure rather than choosing a different client implicitly.
            show_message(clean(str(error)), context=context, title=action.label, code=2)
    return 0


def main(argv=None):
    from help_adapters import HelpArgumentParser
    parser = HelpArgumentParser(prog='dots menu', description='Browse Dots command families')
    add_arguments(parser)
    parser.add_argument('family', nargs='?', choices=('blastoff', 'pkgs'),
                        help='Open an application family directly')
    parser.add_argument('--client', help='Exact invoking tmux client (requires an inherited server and pane)')
    args = parser.parse_args(argv)
    args.family = args.family or ''
    try:
        return run(args)
    except SelectionEnded as error:
        return error.status
    except KeyboardInterrupt:
        return 130
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print('dots menu: ' + clean(str(error)), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
