"""Create, edit and select named overrides on top of platform profiles."""
import json
import os
from pathlib import Path
import sys

LIB = Path(__file__).resolve().parent
sys.path.insert(0, str(LIB/'files'))
from files.file_platform import state_root, reparse
from files.transactions import Store, digest, parents_safe
from interaction import SelectionEnded, gum_confirm, terminal
from platform_info import detect
from profile_overrides import check_path, definition, directory, names, saved, selector, split
from profiles import manifest


class Plan:
    def __init__(self, root, action, identity=None, description=None):
        self.root, self.action = root, action
        self.guards, self.operations = {}, []
        self.platform = detect()['platform']
        self.identity = identity
        self.description = description
        if action in ('create', 'edit'):
            self.prepare_definition()
        else:
            self.prepare_selection()

    def guard(self, path):
        parents_safe(path)
        if path.is_symlink() or reparse(path) or (path.exists() and not path.is_file()):
            raise ValueError('expected a regular profile input: ' + str(path))
        if str(path) not in self.guards: self.guards[str(path)] = digest(path)

    def prepare_definition(self):
        platform, _ = split(self.identity)
        from profiles import definition as base
        base_path = self.root/'profiles'/platform/'profile.json'
        self.guard(base_path)
        if not base(self.root, platform): raise ValueError('missing platform base: ' + platform)
        path = directory(self.root, self.identity)/'profile.json'
        check_path(path, self.root)
        self.guard(path)
        self.path = path
        if self.action == 'create':
            if path.exists(): raise ValueError('named profile already exists: ' + self.identity)
            # Undo leaves empty lock files for cooperating writers. Never claim
            # a directory with user contents or a linked lock.
            if path.parent.exists():
                for child in path.parent.iterdir():
                    if (child.name not in ('config.lock','profile.lock','icons.lock','colors.lock')
                            or child.is_symlink() or reparse(child) or not child.is_file() or child.stat().st_size):
                        raise ValueError('refusing to adopt a nonempty override directory')
                    self.guard(child)
            data = dict(schema=1, id=self.identity, environment={}, files=[])
            config = path.with_name('config.json')
            self.guard(config)
            self.operations.append(dict(path=str(config), data={'schema': 3}))
        else:
            definition(self.root, self.identity)
            data = manifest(path)
            if self.description is None: raise ValueError('edit requires --description or an interactive terminal')
            if data.get('description', '') == self.description: return
        if self.description: data['description'] = self.description
        else: data.pop('description', None)
        definition(self.root, self.identity, data)
        # Text operations retain the exact original bytes of hand-edited JSON on undo.
        self.operations.append(dict(path=str(path), text=json.dumps(data, indent=2, ensure_ascii=False)+'\n'))

    def prepare_selection(self):
        self.path = selector(self.root, self.platform)
        self.guard(self.path)
        previous = saved(self.path, self.platform, recovery=self.action == 'deactivate')
        if self.action == 'deactivate':
            self.identity = previous
            if self.path.exists(): self.operations.append(dict(path=str(self.path), delete=True))
            return
        if split(self.identity)[0] != self.platform:
            raise ValueError('activation requires the detected platform: ' + self.platform)
        from profile_views import selected, validate
        from profile_overrides import scoped
        from preference_files import preference_guards
        from files.catalog import Catalog
        context = scoped(selected(self.root, self.identity))
        self.guards.update(preference_guards(self.root, context))
        if (self.root/'.dots/sources.json').is_file():
            for path in Catalog(self.root, self.platform, profile=context).input_paths():
                self.guard(path)
        check = validate(self.root, [self.identity])[0]
        if check['status'] != 'passed': raise ValueError(check['detail'])
        if previous != self.identity:
            self.operations.append(dict(path=str(self.path), text=self.identity + '\n'))

    def report(self):
        result = dict(schema=1, action=self.action, platform=self.platform, profile=self.identity,
                      status='preview' if self.operations else 'unchanged', path=str(self.path),
                      changes=[op['path'] for op in self.operations])
        if self.description is not None: result['description'] = self.description
        if self.action in ('activate', 'deactivate'):
            selected = self.identity if self.action == 'activate' else None
            result['reload_required'] = (os.environ.get('DOTS_PROFILE_OVERRIDE') or None) != selected
        return result

    def apply(self):
        catalogs = [self.root/'.dots/files.json'] if (self.root/'.dots/files.json').is_file() else []
        return Store(state_root()).apply('profile-' + self.action, self.operations, self.guards,
                                         retain=True, catalogs=catalogs)


def render(result, verbose):
    from files.catalog import Presentation
    ui = Presentation()
    ui.heading('Profile ' + result['action'])
    ui.detail('Platform', result['platform'])
    ui.detail('Overrides', result['profile'] or 'None')
    if 'description' in result: ui.detail('Summary', result['description'] or 'Clear description')
    for path in result['changes']: ui.resource_detail('Change', path)
    ui.detail('Status', result['status'])
    if result.get('transaction'): ui.detail('Transaction', result['transaction'])
    if result.get('reload_required'):
        ui.detail('Shell', 'Open a new shell after selection to load the environment')
    if verbose:
        ui.detail('Scope', 'Checkout and native platform' if result['action'] in ('activate','deactivate') else 'Checkout')
        ui.detail('Files', 'No installation or theme publication')


def guided(root, args):
    from files.picker import choice
    from menus import dots_argv, run_action
    if args.action == 'create':
        args.identity = input('Profile (PLATFORM@NAME) ').strip()
        if not args.identity: raise SelectionEnded()
        split(args.identity)
        if args.description is None: args.description = input('Description (optional) ').strip()
    elif not args.identity:
        owner = detect()['platform'] if args.action == 'activate' else None
        options = list(names(root, owner))
        if not options: raise ValueError('no named overrides available, use dots profile create PLATFORM@NAME')
        args.identity = choice('Choose a named profile', options)
    if args.action == 'edit' and args.description is None:
        definition(root, args.identity)
        field = choice('Edit ' + args.identity, ['Description', 'Settings and preferences', 'Environment', 'File mappings', 'Back'])
        if field == 'Back': raise SelectionEnded()
        if field == 'Description':
            args.description = input('New description (empty clears) ').strip()
        else:
            route = ['files', 'edit', '--pick'] if field == 'File mappings' else ['config', 'browse']
            if field == 'Environment': route += ['--query', 'environment']
            return run_action(dots_argv([*route, '--profile', args.identity], root=root))
    return None


def main(argv):
    from help_adapters import HelpArgumentParser
    parser = HelpArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('create', 'edit', 'activate', 'deactivate'))
    parser.add_argument('identity', nargs='?')
    parser.add_argument('--description')
    for name in ('dry-run', 'yes', 'json', 'pick'):
        parser.add_argument('--' + name, action='store_true')
    parser.add_argument('--verbose', '-v', action='store_true')
    args = parser.parse_args(argv)
    if args.action == 'deactivate' and (args.identity or args.pick):
        parser.error('deactivate clears the current selection and takes no ID or --pick')
    if args.action not in ('create', 'edit') and args.description is not None:
        parser.error('--description requires create or edit')
    if args.pick and args.identity: parser.error('supply an ID or --pick')
    if args.json and not (args.yes or args.dry_run): parser.error('--json requires --yes or --dry-run')
    root = Path(os.environ.get('DOTS') or LIB.parents[1]).resolve()
    try:
        if (args.action != 'deactivate' and not args.identity) or (args.action == 'edit' and args.description is None):
            if args.yes or args.json or args.dry_run or not terminal():
                parser.error('supply a named ID and, for edit, --description without interactive input')
            code = guided(root, args)
            if code is not None: return code
        plan = Plan(root, args.action, args.identity, args.description)
        result = plan.report()
        if plan.operations and not args.dry_run:
            if not args.yes:
                if not terminal(): parser.error('use --yes or --dry-run without terminal input/output')
                render(result, args.verbose)
                approved = gum_confirm('Apply these profile changes?')
                if approved is None:
                    approved = input('Apply changes? [y/N] ').lower().strip() in ('y', 'yes')
                if not approved: return 0
            applied = plan.apply()
            result.update(status=applied['status'], transaction=applied.get('id'))
        if args.json: print(json.dumps(result, ensure_ascii=True))
        else: render(result, args.verbose)
        return 0
    except SelectionEnded as exc: return exc.status
    except (EOFError, KeyboardInterrupt): return 130
