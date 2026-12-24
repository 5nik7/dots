#!/usr/bin/env python3
"""Journaled resource stashing and source/target mapping edits."""
from identities import validate_cli
import argparse
import copy
import json
import os
from pathlib import Path
import sys

from catalog import Catalog, ID, PLATFORMS, Presentation, platform, relative, read_json
from events import OperationOutput
from install import Installation
from manage import Manager
from transactions import digest, exists, parents_safe
from managed_destination import physical, points_to, theme_artifact, yazi_migration_reason
from interaction import SelectionEnded, gum_confirm
from progress import Progress, configure, sequence, permanent_output


def target_spec(catalog, value):
    if value.startswith('${'):
        catalog.target(value)
        return value
    path = Path(os.path.abspath(os.path.expanduser(value)))
    roots = []
    for token in ('CONFIG', 'BIN', 'TERMUX', 'PREFIX', 'APPDATA', 'LOCALAPPDATA', 'NVIM_CONFIG', 'HOME'):
        base = catalog.target('${' + token + '}')
        if base and path.is_relative_to(Path(base)):
            roots.append((len(Path(base).parts), token, Path(base)))
    if getattr(catalog, 'flat', False):
        # Include configured native app roots outside HOME. Generic roots win
        # an exact tie (for instance when an app defaults to HOME itself).
        apps = {'APP_CONFIG:claude-code', 'APP_CONFIG:codex', 'APP_CONFIG:pi', 'APP_CONFIG:leaf', 'APP_CONFIG:television',
                'APP_CONFIG:eza', 'APP_CONFIG:windows-terminal'}
        for rows in catalog.effective.values():
            for row in rows.values():
                template = row.get('target') or ''
                if template.startswith('${APP_CONFIG:'):
                    apps.add(template[2:template.index('}')])
        for token in sorted(apps):
            try:
                base = catalog.target('${' + token + '}')
            except (ValueError, OSError):
                # An unusable optional app root cannot describe this absolute operand.
                continue
            if base and path.is_relative_to(Path(base)):
                roots.append((len(Path(base).parts), token, Path(base)))
    if not roots:
        raise ValueError('target must be within a supported destination root or use a destination template')
    _, token, base = max(roots, key=lambda item: item[0])
    suffix = path.relative_to(base).as_posix()
    return '${' + token + '}' + ('/' + suffix if suffix != '.' else '')


def matching(path, source):
    return path.is_symlink() and path.resolve() == Path(source).resolve()


class MappingPlan:
    def __init__(self, backup=False, selected_platform=None, profile=None):
        self.manager = Manager()
        self.root = self.manager.root
        self.install = Installation(self.root)
        self.catalog = self.manager.catalog
        self.backup = backup
        self.documents = {}
        self.paths = {}
        self.rows = []
        self.live = False
        self.overrides = {}
        self.renamed = False
        self.receipt_changed = False
        self.profile_paths = None
        self.expand_targets = None
        self.install.guard(self.root / '.dots/sources.json')
        from profile_config import context
        if profile and not self.catalog.registry: raise ValueError('--profile requires a files registry')
        selected = context(self.root, profile or selected_platform) if (profile or selected_platform) and self.catalog.registry else self.catalog.profile
        self.catalog = Catalog(self.root, selected_platform or selected['facts']['platform'], profile=selected)
        for path in self.catalog.input_paths():
            self.install.guard(path)
        for owner in self.catalog.sources:
            if owner['status'] == 'excluded':
                continue
            path = self.catalog.base_path(owner)
            self.install.guard(path)
            if owner['status'] == 'available':
                self.paths[owner['id']] = path
                self.documents[owner['id']] = copy.deepcopy(self.catalog.manifest(owner))
        self.original = copy.deepcopy(self.documents)
        self.original_rows = self.catalog.records()
        self.verify()

    def bind_native_targets(self, identities):
        """Defer engine discovery until a multi-host resource is selected for live changes."""
        if self.catalog.platform == 'windows' and set(identities).intersection(self.install.powershell_targets(self.catalog)):
            self.expand_targets = self.install.powershell_destinations
            self.original_rows = self.catalog.records(expand_targets=self.expand_targets)

    def verify(self):
        if self.profile_paths is not None:
            from profiles import available
            if self.profile_paths != {Path(row['root'])/'profile.json' for row in available(self.root, named=True)}:
                raise ValueError('profile inventory changed after preview; review again')
        for path, before in self.install.guards.items():
            parents_safe(path)
            if digest(path) != before:
                raise ValueError('changed after preview: ' + path)

    def record(self, identity):
        row = next((r for r in self.original_rows if r['id'] == identity), None)
        if row is None:
            raise ValueError(('resource needs a mapping in the selected profile: ' if self.catalog.registry and identity in self.catalog.registry.entries else 'resource not found: ') + identity)
        return row

    def raw(self, identity):
        owner, name = identity.split(':', 1)
        return next(r for r in self.documents[owner]['resources'] if r['id'] == name)

    def source(self, owner, rel, strategy, require=True):
        path = Path(next(s['root'] for s in self.catalog.sources if s['id'] == owner)) / relative(rel)
        if owner == 'theme':
            artifact = theme_artifact(path, self.catalog.theme_root, self.install.guards, required=require)
            if strategy == 'copy' or artifact is not None and artifact.is_dir() != (strategy == 'directory-link'):
                raise ValueError('generated source requires a matching file or directory link strategy')
            return path
        parents_safe(path)
        for other in self.catalog.sources:
            child = Path(other['root'])
            root = Path(next(s['root'] for s in self.catalog.sources if s['id'] == owner))
            if child != root and child.is_relative_to(root) and path.is_relative_to(child):
                raise ValueError('select the source in its owning repository')
        self.install.guard(path)
        if require and (not path.exists() or path.is_symlink() or not (path.is_file() or path.is_dir())):
            raise ValueError('source must be an existing regular file or owned directory')
        if path.is_dir() and strategy != 'directory-link':
            raise ValueError('whole directories require --strategy directory-link')
        if require and not path.is_dir() and strategy == 'directory-link':
            raise ValueError('directory-link requires a directory source')
        return path

    def operation(self, path, **fields):
        path = str(path)
        if any(op['path'] == path for op in self.install.operations):
            raise ValueError('overlapping operation: ' + path)
        self.install.guard(path)
        self.install.operations.append(dict(path=path, **fields))

    def unlink(self, row, strict=False):
        if not row['target'] or not row['applicable']:
            return 'No applicable destination'
        logical = Path(row['target'])
        target = physical(logical, self.original_rows, self.install.guards) if row['repository'] == 'theme' else logical
        source = Path(row['source'])
        if target == source or source.is_relative_to(target) or target.is_relative_to(source):
            raise ValueError('source and target overlap')
        self.install.guard(target)
        owned = self.install.entries.get(str(target))
        if owned and self.install.guards[str(target)] != owned['after']:
            raise ValueError('installer-owned target changed: ' + str(target))
        correct = points_to if row['repository'] == 'theme' else matching
        if correct(target, row['source']):
            for other in self.candidate():
                if other['id'] == row['id'] or not other['enabled'] or not other['applicable'] or not other['target']:
                    continue
                claimed = Path(other['target'])
                if (claimed == logical or claimed.is_relative_to(logical) or
                        (other['strategy'] == 'directory-link' and logical.is_relative_to(claimed) and row['repository'] != 'theme')):
                    raise ValueError('link is still claimed by another enabled resource: ' + other['id'])
            self.operation(target, delete=True)
            self.live = True
            # Keep the first-install baseline, including original backup pointers.
            if owned:
                owned['after'] = None
            return 'Remove matching link; keep repository source'
        if exists(target):
            if strict:
                raise ValueError('old target is not the recorded source link: ' + str(target))
            return 'Preserve unrelated target; disable future installation'
        return 'Target absent; disable future installation'

    def link(self, row, old=None):
        if not row['enabled']:
            raise ValueError('resource is stashed; restore it before live apply')
        if not row['applicable'] or not row['target']:
            raise ValueError('live apply requires an applicable mapped resource')
        if row['status'] in ('conflict', 'replaced'):
            raise ValueError('resource has conflicting or replaced target ownership: ' + row['id'])
        if row['strategy'] == 'copy':
            raise ValueError('live copy installation is not supported; use a link strategy')
        source = self.source(row['repository'], self.raw(row['id'])['source'], row['strategy'])
        target = (physical(row['target'], self.candidate(), self.install.guards)
                  if row['repository'] == 'theme' else Path(row['target']))
        if reason := yazi_migration_reason(row, target, self.install.entries, self.install.guards):
            raise ValueError(reason)
        if target == source or source.is_relative_to(target) or target.is_relative_to(source):
            raise ValueError('source and target overlap')
        self.install.guard(target)
        correct = points_to if row['repository'] == 'theme' else matching
        known_old = bool(old and old['target'] == row['target'] and correct(target, old['source']))
        owned = self.install.entries.get(str(target))
        if owned and self.install.guards[str(target)] != owned['after']:
            raise ValueError('installer-owned target changed: ' + str(target))
        if target.is_symlink() and not correct(target, source) and not known_old:
            raise ValueError('unrelated link is protected: ' + str(target))
        if exists(target) and not target.is_symlink() and not self.backup:
            raise ValueError('occupied target requires --backup: ' + str(target))
        from git_platform import plan as plan_git_platform
        start = len(self.install.items)
        plan_git_platform(self.install, row)
        self.rows.extend(self.install.items[start:])
        self.install.add(row['id'], target, link=source, directory=source.is_dir(), managed=known_old)
        if self.install.blocked:
            raise ValueError('installation plan contains conflicts')
        self.live = self.live or bool(self.install.operations)

    def retire_receipts(self, identity, keep=()):
        """Retire verified owned links left by metadata-only mapping edits."""
        for path, entry in list(self.install.entries.items()):
            if entry['id'] != identity or Path(path) in keep or any(op['path'] == path for op in self.install.operations):
                continue
            self.install.guard(path)
            if self.install.guards[path] != entry['after']:
                raise ValueError('installer-owned historical target changed: ' + path)
            if entry['after'] is None:
                continue
            target = Path(path)
            if not target.is_symlink():
                raise ValueError('historical destination is not a link: ' + path)
            for row in self.candidate():
                source = Path(row['source'])
                if source == target or source.is_relative_to(target):
                    raise ValueError('historical target overlaps a repository source')
                if row['id'] == identity or not row['enabled'] or not row['applicable'] or not row['target']:
                    continue
                claimed = Path(row['target'])
                if claimed == target or claimed.is_relative_to(target) or (row['strategy'] == 'directory-link' and target.is_relative_to(claimed)):
                    raise ValueError('historical target is claimed by another resource: ' + row['id'])
            self.operation(path, delete=True)
            entry['after'] = None
            self.live = True
            self.rows.append(dict(id=identity, status='unlink', target=path,
                                  reason='Remove verified historical installation link; retain original baseline'))

    def stash(self, identities, restore=False):
        ids = list(dict.fromkeys(identities))
        self.bind_native_targets(ids)
        for identity in ids:
            self.record(identity)
            self.raw(identity)['enabled'] = restore
        if restore:
            for selected in PLATFORMS:
                if any(r['id'] in ids and r['applicable'] and r['status'] == 'conflict' for r in self.candidate(selected)):
                    raise ValueError('restored mapping conflicts on ' + selected)
        candidate = self.candidate()
        for identity in ids:
            before = self.record(identity)
            self.source(before['repository'], self.raw(identity)['source'], before['strategy'], require=restore)
            targets = candidate if restore else self.original_rows
            for row in targets:
                if row['id'] != identity:
                    continue
                if restore:
                    self.link(row)
                    reason = 'Enable and link resource'
                else:
                    # Do not remove a link still claimed by another enabled resource.
                    other = [r for r in candidate if r['enabled'] and r['applicable'] and r['target'] == row['target']]
                    if other and row['target'] and matching(Path(row['target']), row['source']):
                        raise ValueError('target is still claimed by another enabled resource')
                    reason = self.unlink(row)
                self.rows.append(dict(id=identity, status='restore' if restore else 'stash',
                                      source=row['source'], target=row['target'], reason=reason))
            if not restore and before['strategy'] != 'copy':
                self.retire_receipts(identity)

    def candidate(self, selected_platform=None):
        selected = selected_platform or self.catalog.platform
        if self.catalog.registry and selected != self.catalog.platform:
            from registry import Registry
            candidate = Catalog(self.root, selected, overrides=self.overrides)
            candidate.registry = Registry(self.catalog.registry.update(self.documents), candidate.identity_sources)
            return candidate.records()
        return Catalog(self.root, selected, self.documents, profile=self.catalog.profile,
                       overrides=self.overrides).records(expand_targets=self.expand_targets if selected == 'windows' else None)

    def rename(self, identity, name):
        if not ID.fullmatch(name): raise ValueError('new ID must be a local resource ID')
        owner, old = identity.split(':', 1)
        new = owner + ':' + name
        if not self.catalog.registry: raise ValueError('file ID rename requires a core registry')
        registry = self.catalog.registry
        if identity not in registry.entries:
            from registry import Registry
            current = self.record(identity)
            registry = Registry(registry.update({owner: {'resources': [dict(id=old, platforms=current['platforms'])]}}),
                                self.catalog.identity_sources)
        registry = registry.renamed(identity, new)
        if identity == new: return identity
        from profiles import available
        profiles = available(self.root, named=True)
        self.profile_paths = {Path(row['root'])/'profile.json' for row in profiles}
        self.overrides[self.catalog.registry_path] = registry
        changed_profiles = []
        for profile in profiles:
            if '@' in profile['id']:
                from profile_views import selected
                profile = selected(self.root, profile['id'])['override_layer']
            path = Path(profile['root'])/'profile.json'
            self.install.guard(path)
            data = read_json(path)
            before = copy.deepcopy(data)
            files = data.get('files', {})
            if isinstance(files, list):
                rows = ((self.catalog.source_owner(self.catalog.resolve_source(row['source'], profile))['id'], row)
                        for row in files)
            else:
                rows = ((repository, row) for repository, items in files.items() for row in items)
            for repository, row in rows:
                if repository == owner and row['id'] == name:
                    raise ValueError('resource ID exists in profile ' + profile['id'] + ': ' + new)
                if repository == owner and row['id'] == old: row['id'] = name
                if 'replaces' in row:
                    row['replaces'] = [new if value == identity else value for value in row['replaces']]
            if before != data:
                self.overrides[path] = data
                changed_profiles.append(profile['id'])
        self.catalog = Catalog(self.root, self.catalog.platform, profile=self.catalog.profile,
                               overrides=self.overrides)
        for repository, doc in self.documents.items():
            for row in doc['resources']:
                if repository == owner and row['id'] == old: row['id'] = name
                if 'replaces' in row:
                    row['replaces'] = [new if value == identity else value for value in row['replaces']]
        # Identity-only changes preserve explicit inherited definitions. Only
        # subsequent mapping edits may materialize the selected leaf override.
        self.original = copy.deepcopy(self.documents)
        for entry in self.install.entries.values():
            if entry['id'] == identity:
                entry['id'] = new
                self.receipt_changed = True
        self.renamed = True
        self.rows.append(dict(id=new, old_id=identity, new_id=new, status='rename',
            profiles=changed_profiles, metadata=[str(path) for path in self.overrides],
            receipt=str(self.install.receipt_path) if self.receipt_changed else None,
            source=None, target=None,
            reason='Rename identity across profiles; retain historical IDs and installation baselines'))
        return new

    def edit(self, args):
        if args.id is not None and not ID.fullmatch(args.id):
            raise ValueError('new ID must be a local resource ID')
        if args.category is not None and not ID.fullmatch(args.category):
            raise ValueError('category must be a local identifier')
        mapping_changes = any((args.source, args.target, args.strategy, args.platforms, args.apply))
        rooted = args.source and (args.source.startswith('${') or Path(args.source).is_absolute())
        if rooted:
            path = self.catalog.resolve_source(args.source) if args.source.startswith('${') else Path(args.source)
            owner = self.catalog.source_owner(path)
            if args.new and args.repo is None: args.repo = owner['id']
            expected = args.repo if args.new else args.values[0].partition(':')[0]
            if expected != owner['id']:
                raise ValueError('source belongs to a different owner: ' + owner['id'])
            args.source = path.relative_to(owner['root']).as_posix()
        if args.apply:
            if self.catalog.profile['current'] != self.manager.catalog.profile['current'] or self.catalog.platform != self.manager.catalog.platform:
                raise ValueError('--apply cannot reconcile another platform')
            self.bind_native_targets([f'{args.repo}:{args.id}' if args.new else args.values[0]])
        if args.new:
            if not args.repo or args.repo not in self.documents:
                raise ValueError('new mappings require an available --repo')
            if not all(getattr(args, key) for key in ('id', 'source', 'app', 'category', 'target')):
                raise ValueError('new mappings require --id, --source, --target, --app and --category')
            if any(r['id'] == args.id for r in self.documents[args.repo]['resources']):
                raise ValueError('resource ID exists; edit it without --new')
            owner = next(s for s in self.catalog.sources if s['id'] == args.repo)
            raw = dict(id=args.id, source=args.source, target=None, app=args.app, category=args.category,
                       strategy=args.strategy or 'link', platforms=args.platforms or (self.catalog.registry.entries.get(args.repo+':'+args.id, owner['platforms']) if self.catalog.registry else owner['platforms']))
            self.documents[args.repo]['resources'].append(raw)
            identity = args.repo + ':' + args.id
            before = None
        else:
            identity = args.values[0]
            if args.id and not mapping_changes and args.category is None:
                self.rename(identity, args.id)
                return
            before = self.record(identity)
            if args.id:
                identity = self.rename(identity, args.id)
                before = dict(before, id=identity)
            raw = self.raw(identity)
        owner_id = identity.split(':', 1)[0]
        if args.category is not None:
            raw['category'] = args.category
        if args.source:
            raw['source'] = relative(args.source).as_posix()
        if args.strategy:
            raw['strategy'] = args.strategy
        if args.target:
            spec = target_spec(self.catalog, args.target)
            if args.platform and not self.catalog.registry:
                raw.setdefault('targets', {})[args.platform] = spec
            else:
                raw['target'] = spec
        if args.platforms: raw['platforms'] = args.platforms
        if args.new or mapping_changes or args.category is None:
            self.source(owner_id, raw['source'], raw['strategy'])
        # Validate effective claims for every platform affected by shared fields.
        for selected in PLATFORMS:
            if any(r['id'] == identity and r['enabled'] and r['applicable'] and r['status'] == 'conflict'
                   for r in self.candidate(selected)):
                raise ValueError('mapping conflicts on ' + selected + ': ' + identity)
        targets = [r for r in self.candidate() if r['id'] == identity]
        if not targets:
            raise ValueError('resource needs a mapping in the selected profile: ' + identity)
        prior = {} if args.new else {r['target']: dict(r, id=identity) for r in self.original_rows if r['id'] == args.values[0]}
        if args.apply:
            if not all(row['enabled'] for row in targets):
                raise ValueError('resource is stashed; restore it before --apply')
            keep = {Path(row['target']) for row in targets if row['target']}
            for old in prior.values():
                if old['target'] and Path(old['target']) not in keep:
                    reason = self.unlink(old, strict=True)
                    if len(prior) > 1:
                        self.rows.append(dict(id=identity, status='unlink', target=old['target'], reason=reason))
            # Keep every current engine destination when retiring obsolete links.
            self.retire_receipts(identity, keep=keep)
        for after in targets:
            previous = prior.get(after['target'], before)
            if args.apply:
                self.link(after, previous)
            self.rows.append(dict(id=identity, status='edit-and-link' if args.apply else 'edit',
                                  source=after['source'], target=after['target'],
                                  profile=self.catalog.profile['current'], platforms=after['platforms'],
                                  old_platforms=previous['platforms'] if previous else None,
                                  old_source=previous['source'] if previous else None,
                                  old_target=previous['target'] if previous else None,
                                  reason='Reconcile live links' if args.apply else 'Metadata only; existing links remain unchanged'))
            if args.category is not None:
                self.rows[-1].update(category=after['category'], old_category=previous['category'] if previous else None)

    def finish(self):
        documents = {owner: doc for owner, doc in self.documents.items() if doc != self.original[owner]}
        catalogs = []
        updates = {str(path): dict(path=str(path), data=data) for path, data in self.overrides.items()}
        updates.update({op['path']: op for op in self.catalog.updates(documents)})
        if self.renamed:
            from profiles import available
            from profile_views import selected
            candidate_inputs = {Path(op['path']): op['data'] for op in updates.values()}
            for profile in available(self.root, named=True):
                context = selected(self.root, profile['id'])
                candidate = Catalog(self.root, context['facts']['platform'], profile=context, overrides=candidate_inputs)
                if any(row['applicable'] and row['status'] == 'conflict' for row in candidate.records()):
                    raise ValueError('mapping conflicts in profile: ' + profile['id'])
        for operation in updates.values():
            path = operation.pop('path')
            self.operation(path, **operation)
            catalogs.append(path)
        operations = self.install.operations
        for i, op in enumerate(operations):
            path = Path(op['path'])
            if path == self.install.state or path.is_relative_to(self.install.state) or self.install.state.is_relative_to(path):
                raise ValueError('operation overlaps state store')
            for other in operations[i+1:]:
                right = Path(other['path'])
                if path.is_relative_to(right) or right.is_relative_to(path):
                    raise ValueError('overlapping operation paths')
        self.verify()
        self.catalogs = [*self.catalog.lock_paths(), *catalogs]

    def apply(self, action):
        self.verify()
        return self.install.apply(action, catalogs=self.catalogs, write_receipt=self.live or self.receipt_changed,
                                  retain=self.live or self.backup or self.renamed)


def terminal():
    return all(s.isatty() for s in (sys.stdin, sys.stdout, sys.stderr))


@permanent_output()
def pick(title, choices):
    if not terminal():
        raise ValueError('selection requires a terminal; supply explicit IDs/options')
    from picker import choice
    return choice(title, choices)


@permanent_output()
def prompt(label, default=None):
    if not terminal():
        raise ValueError('missing ' + label + '; supply explicit options without a terminal')
    ui = Presentation()
    ui.detail(label, default or 'required')
    value = input('Value (Enter keeps displayed value): ').strip()
    ui.emit()
    return value or default


def arguments(argv=None):
    from help_adapters import HelpArgumentParser
    p = HelpArgumentParser(description=__doc__)
    p.add_argument('-v', '--verbose', action='store_true')
    p.add_argument('--pick', action='store_true')
    p.add_argument('action', choices=['stash', 'edit'])
    p.add_argument('values', nargs='*')
    for flag in ('restore', 'new', 'apply', 'yes', 'dry-run', 'json'):
        p.add_argument('--' + flag, action='store_true')
    for flag in ('repo', 'id', 'source', 'target', 'app', 'category'):
        p.add_argument('--' + flag)
    p.add_argument('--strategy', choices=['link', 'directory-link', 'copy'])
    scope = p.add_mutually_exclusive_group()
    scope.add_argument('--platform', choices=sorted(PLATFORMS))
    scope.add_argument('--profile')
    p.add_argument('--platforms', nargs='+', choices=sorted(PLATFORMS))
    group = p.add_mutually_exclusive_group()
    group.add_argument('--backup', action='store_true', default=None)
    group.add_argument('--no-backup', dest='backup', action='store_false')
    args = p.parse_args(argv)
    validate_cli(args, p)
    if args.json and not (args.yes or args.dry_run):
        p.error('--json requires --yes or --dry-run')
    if args.action == 'stash' and any((args.profile, args.new, args.apply, args.repo, args.id, args.source, args.target, args.app, args.category, args.strategy, args.platform, args.platforms)):
        p.error('mapping options require edit')
    if args.action == 'edit':
        if args.restore or len(args.values) > 1 or (args.new and args.values):
            p.error('edit takes one resource or --new; --restore belongs to stash')
        if not args.new and (args.repo or args.app):
            p.error('--repo and --app require --new')
    return p, args


@permanent_output()
def render(doc, final=False):
    ui = Presentation()
    ui.heading('Files ' + doc['action'] + ' — ' + doc['status'])
    ui.detail('Resources', len({row['id'] for row in doc['items']}), '96')
    if not final:
        for row in doc['items']:
            ui.emit()
            ui.detail('Resource', row['id'], '1;94')
            if row.get('old_id'): ui.detail('Old ID', row['old_id'])
            if 'profiles' in row: ui.detail('Profiles', row['profiles'])
            for path in row.get('metadata', []): ui.resource_detail('Metadata', path)
            if row.get('receipt'): ui.resource_detail('Receipt', row['receipt'])
            if 'profile' in row: ui.detail('Profile', row['profile'])
            if row.get('old_category') and row['old_category'] != row.get('category'):
                ui.detail('Old category', row['old_category'])
            if 'category' in row: ui.detail('Category', row['category'])
            if row.get('old_platforms') and row['old_platforms'] != row.get('platforms'): ui.detail('Old platforms', ', '.join(row['old_platforms']))
            if 'platforms' in row: ui.detail('Platforms', ', '.join(row['platforms']))
            for key, label in (('old_source','Old source'), ('old_target','Old target'), ('source','Source'), ('target','Target')):
                if row.get(key):
                    ui.resource_detail(label, row[key])
            ui.detail('Action', row['reason'], '93')
        ui.detail('Recovery', 'Live changes retain installation baselines; occupied replacements require backup approval.')
    if doc.get('transaction'):
        ui.detail('Transaction', doc['transaction'])
        ui.detail('Undo', 'dots files undo ' + doc['transaction'])
    if doc['status'] in ('preview', 'cancelled', 'unchanged'):
        ui.emit('  No changes made.')


def main(argv=None):
    p, args = arguments(argv)
    from interaction import selection_requested as requested
    picking = requested(p, args, args.values)
    if args.pick and args.dry_run and args.action == 'edit' and not any((args.id, args.source, args.target, args.category, args.strategy, args.platforms)):
        p.error('--pick --dry-run edit requires explicit --id, --source, --target, --category, --strategy or --platforms')
    configure(not args.json and not args.dry_run)
    with Progress('Loading file mappings'):
        plan = MappingPlan(args.backup if args.backup is not None else Manager().backup_default(), args.platform, args.profile)
    output = OperationOutput.for_args(args)
    plan.install.store.observer = output
    interactive = not (args.json or args.yes or args.dry_run)
    if picking:
        from picker import select
        rows = plan.original_rows
        if args.action == 'stash':
            rows = [r for r in rows if r['enabled'] != args.restore]
        selected = select(rows, 'restore' if args.restore else args.action,
                          multi=args.action == 'stash', new=args.action == 'edit' and interactive and bool(plan.documents),
                          owners=plan.catalog.sources)
        if not selected:
            return 0
        if selected[0]['id'] == '__new__':
            args.new = True
        else:
            args.values = [r['id'] for r in selected]
    if not args.values and not args.new:
        p.error('supply resource IDs or explicit --new options')
    if args.action == 'edit' and interactive:
        if args.new:
            if not args.repo and not args.source:
                args.repo = pick('Owning repository', ['Cancel'] + list(plan.documents))
                if args.repo == 'Cancel': return 0
            for field in ('id', 'source', 'target', 'app', 'category'):
                if not getattr(args, field): setattr(args, field, prompt(field.title()))
            if not args.strategy:
                args.strategy = pick('Link strategy', ['link', 'directory-link', 'copy'])
        elif not any((args.id, args.source, args.target, args.category, args.strategy, args.platforms)):
            row = plan.raw(args.values[0])
            name = prompt('ID', row['id'])
            if name != row['id']: args.id = name
            args.source = prompt('Source', plan.record(args.values[0]).get('source_spec', row['source']))
            args.target = prompt('Target', row.get('targets', {}).get(args.platform, row.get('target')) if args.platform else row.get('target'))
            args.strategy = pick('Link strategy', [row['strategy']] + [s for s in ('link', 'directory-link', 'copy') if s != row['strategy']])
    with sequence('File mappings', 2) as phases:
        with phases.step('Plan file mappings'):
            if args.action == 'stash':
                plan.stash(args.values, args.restore)
            else:
                plan.edit(args)
            plan.finish()
        output.plan(plan.rows, args.dry_run)
        doc = dict(schema=1, action='restore' if args.restore else args.action, status='preview', dry_run=args.dry_run, items=plan.rows)
        if args.dry_run:
            print(json.dumps(doc, ensure_ascii=True)) if args.json else render(doc)
            return 0
        if not args.json:
            render(doc)
        if not plan.install.operations:
            doc['status'] = 'unchanged'
            for row in plan.rows:
                output('Unchanged', row.get('target') or row.get('source'),
                       reason=row['id'] + ': mapping and live state already match')
        else:
            if not args.yes:
                if not terminal(): p.error('use --yes or --dry-run without terminal input/output')
                approved = gum_confirm('Apply these file mapping changes?')
                if approved is None:
                    approved = prompt('Apply these changes? [y/N]', 'n').lower() in ('y', 'yes')
                if not approved:
                    phases.cancel()
                    doc['status'] = 'cancelled'
                    render(doc, True)
                    return 0
            with phases.step('Apply file mappings'):
                result = plan.apply(doc['action'])
            doc.update(status=result['status'], transaction=result.get('id'))
        print(json.dumps(doc, ensure_ascii=True)) if args.json else render(doc, True)
        return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        ui = Presentation(sys.stderr)
        ui.emit(ui.paint('Interrupted; if apply started, inspect dots files history for recovery status.', '93'))
        sys.exit(130)
    except SelectionEnded as end:
        sys.exit(end.status)
    except (OSError, ValueError, KeyError, TypeError) as error:
        ui = Presentation(sys.stderr)
        ui.emit(ui.paint('dots files: ' + str(error), '91'))
        sys.exit(1)
