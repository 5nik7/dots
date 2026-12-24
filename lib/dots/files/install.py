#!/usr/bin/env python3
"""Checkout installation: catalog plans, retained baselines and native adapters."""
import argparse
from contextlib import ExitStack, contextmanager
import copy
import errno
from functools import cached_property
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
from collections import Counter

if sys.version_info < (3, 9):
    raise SystemExit('dots setup requires Python 3.9 or newer')

from catalog import Catalog, Presentation, platform, read_json
from events import OperationOutput
from file_platform import (lock, open_nofollow, state_root, prepare_text, native_link_text,
                           link_target_matches, native_staging_suffix, validate_windows_path)
from transactions import Store, digest, exists, parents_safe, private_directory, copy_object

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from interaction import gum_confirm
from progress import Progress, configure, sequence, permanent_output

from identities import canonical, current_source
from setup_components import DEFAULTS, component
from managed_destination import physical, points_to, yazi_flavor_directory
from backup_catalog import created_setup_parent, original_payload, setup_journal
from plugin_paths import git_environment, recorded_submodule, submodule_initialized, submodule_worktree

PUBLIC_SOURCES = ('termux', 'windows', 'nvim', 'git-it')
POWERSHELL_MODULE = 'dots:powershell-module'
POWERSHELL_TARGETS = {
    'dots:powershell-profile': '${POWERSHELL_PROFILE}',
    POWERSHELL_MODULE: '${POWERSHELL_MODULES}/Dots',
}


@contextmanager
def locked_file(path):
    parents_safe(path)
    private_directory(path.parent)
    with os.fdopen(open_nofollow(path, os.O_RDWR | os.O_CREAT), 'a') as handle:
        lock(handle)
        yield


@permanent_output()
def approve(args, label='Apply this plan?'):
    if args.yes:
        return True
    if args.json or getattr(args, 'non_interactive', False) or not sys.stdin.isatty():
        raise ValueError('noninteractive installation requires --yes or --dry-run')
    choice = None if args.json else gum_confirm(label)
    if choice is not None:
        return choice
    print(label + ' [y/N] ', end='', file=sys.stderr, flush=True)
    return sys.stdin.readline().strip().lower() in ('y', 'yes')


@permanent_output()
def display(doc, args, final=False):
    if args.json:
        if final or args.dry_run:
            print(json.dumps(doc, ensure_ascii=True))
        return
    ui = Presentation()
    ui.heading('Dots ' + doc['action'] + ' — ' + doc['status'])
    counts = Counter(row['status'] for row in doc.get('items', []))
    ui.emit('  ' + ui.paint(', '.join(str(count) + ' ' + status.replace('-', ' ') for status, count in sorted(counts.items())) or 'No matching changes.', '96'))
    for row in doc.get('items', []):
        if final:
            continue
        ui.emit()
        ui.emit('  ' + ui.paint(row['id'], '1;94') + '  ' + ui.status(row['status']))
        for field in ('source', 'target', 'root', 'ref', 'pin', 'reason'):
            if row.get(field):
                is_path = field in ('source', 'target', 'root')
                if is_path:
                    intended = 'dir' if field == 'root' else None
                    if field == 'target' and row['status'] == 'create' and not os.path.lexists(row[field]):
                        intended = 'symlink' if row.get('source') and row.get('strategy') != 'copy' else 'file'
                    ui.resource_detail(field.title(), row[field], kind=intended)
                else:
                    ui.detail(field.title(), row[field])
    if doc.get('transaction'):
        ui.detail('Transaction', doc['transaction'])
    ui.emit('\n  ' + ('No changes made.' if args.dry_run else doc.get('message', 'Retained backups protect replaced configurations.')))


class Installation:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.platform = platform()
        from platform_info import detect
        context = detect()
        if context['platform'] == 'windows' and context['runtime'] != 'native':
            raise ValueError('Windows setup requires native Windows Python; MSYS/Cygwin supports inspection only')
        self.state = state_root()
        self.store = Store(self.state)
        self.receipt_path = self.state / 'installation.json'
        parents_safe(self.receipt_path)
        receipt_before = digest(self.receipt_path)
        self.receipt = read_json(self.receipt_path) if exists(self.receipt_path) else {
            'schema': 1, 'root': str(self.root), 'platform': self.platform,
            'entries': {}, 'transactions': []}
        if self.receipt.get('root') != str(self.root) or self.receipt.get('platform') != self.platform:
            raise ValueError('another checkout owns this installation; uninstall it before changing checkouts')
        if not isinstance(self.receipt.get('entries'), dict) or not isinstance(self.receipt.get('transactions'), list):
            raise ValueError('invalid installation record')
        if digest(self.receipt_path) != receipt_before:
            raise ValueError('installation record changed while reading; retry the preview')
        self.guards = {str(self.receipt_path): receipt_before}
        self.operations = []
        self.items = []
        self.theme_notice = ''
        self.entries = copy.deepcopy(self.receipt['entries'])
        from identities import registry
        registry_path = self.root / '.dots/files.json'
        registry_before = digest(registry_path)
        identities = registry(self.root)
        self.powershell_module = identities.resolve(POWERSHELL_MODULE) if identities else POWERSHELL_MODULE
        if identities:
            if digest(registry_path) != registry_before:
                raise ValueError('registry changed while reading installation identities; retry the preview')
            self.guards[str(registry_path)] = registry_before
        for entry in self.entries.values():
            entry['id'] = identities.resolve(entry['id']) if identities else canonical(entry['id'])
        self.theme = None
        self.theme_environment = {}
        self.theme_prepared = False
        self.wt_inputs = None
        self.connector_rows = []
        self.components = None
        self.resources = None
        self.catalog_records = []
        self.bootstrap_outputs = set()
        self.receipt_changed = False
        self.blocked = False
        self.transaction = uuid.uuid4().hex
        self.backup_plan = None
        self.no_backup = False
        self.review_replacements = False
        for record in self.store.records():
            if record['status'] in ('preparing', 'applying', 'rolling-back', 'recovery-required'):
                raise ValueError('unfinished transaction: run dots files recover ' + record['id'])

    def item(self, identity, status, target=None, source=None, reason=None, strategy=None):
        row = dict(id=identity, status=status)
        row.update({k: str(v) for k, v in dict(target=target, source=source, reason=reason, strategy=strategy).items() if v is not None})
        self.items.append(row)
        if status == 'conflict':
            self.blocked = True

    def guard(self, path):
        path = str(path)
        parents_safe(path)
        self.guards.setdefault(path, digest(path))

    def publication_error(self, error):
        """Map opaque Windows payload names back to the journaled application."""
        if self.platform != 'windows' or not isinstance(error, OSError):
            return str(error)
        candidates = [Path(os.fsdecode(name)) for name in (error.filename, error.filename2)
                      if isinstance(name, (str, bytes, os.PathLike))]
        payloads = {p for p in candidates if p.parent == self.store.root/self.transaction
                    and p.suffix.lower() == '.exe'}
        if not payloads:
            return str(error)
        try:
            journal = self.store.load(self.transaction)
            for index, entry in enumerate(journal['operations']):
                if self.store.payload(self.transaction, index, 'after', entry) not in payloads:
                    continue
                name = Path(entry['path']).name
                detail = f'Windows could not stage {name}. Transaction {self.transaction} ({journal["status"]}).'
                if error.errno in (errno.EINVAL, errno.ENOENT, errno.EACCES) or getattr(error, 'winerror', None) in (225, 226):
                    detail += ' Check Windows Security protection history for a possible quarantine.'
                if name == 'anodize-engine.exe':
                    detail += ' Deselect Anodize to continue with the other components.'
                return detail+' '+str(error)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass  # Never obscure the original failure with a diagnostic read.
        return str(error)

    def merge_plan(self, operations, guards, *, label):
        """Compose owner-produced operations without weakening their guards."""
        for path, expected in guards.items():
            if path in self.guards and self.guards[path] != expected:
                raise ValueError('conflicting preview guards: ' + path)
            self.guards[path] = expected
        for operation in operations:
            previous = next((op for op in self.operations if op['path'] == operation['path']), None)
            if previous is not None:
                if previous != operation:
                    raise ValueError('conflicting setup writes: ' + operation['path'])
                continue
            if 'data' in operation:
                path = Path(operation['path'])
                if path.is_file() and not path.is_symlink() and read_json(path) == operation['data']:
                    continue
            self.operations.append(operation)
            self.item(label, 'create' if guards.get(operation['path']) is None else 'replace-with-backup', operation['path'])

    def add(self, identity, path, *, link=None, text=None, source=None, directory=False, managed=False, yazi_pair=False):
        path = Path(path)
        self.guard(path)
        key = str(path)
        if any(op['path'] == key for op in self.operations):
            raise ValueError('duplicate installation target: ' + key)
        owned = self.entries.get(key)
        if not owned and key in getattr(self, 'legacy_verified', set()):
            managed = True
        current = self.guards[key]
        same = link is not None and (points_to(path, link) if identity.startswith('theme:')
                                     else link_target_matches(path, link))
        if source is not None:
            source = Path(source)
            if source.is_symlink() or not source.is_file():
                raise ValueError('copy strategy requires a regular file source')
            self.guard(source)
            same = not path.is_symlink() and current == self.guards[str(source)]
        if text is not None:
            same = path.is_file() and not path.is_symlink() and path.read_text(encoding='utf-8') == text
        if owned and current != owned['after'] and not managed and not self.review_replacements:
            self.item(identity, 'conflict', path, reason='installer-owned target changed; preserve and review it')
            return
        if same:
            self.item(identity, 'unchanged', path, link or source, strategy='copy' if source is not None else None)
            return
        if path.is_symlink() and not owned and not managed:
            # A matching relative link predating setup is observed, never owned.
            if link is not None and not identity.startswith('theme:') and path.resolve() == Path(link).resolve():
                self.item(identity, 'unchanged', path, link)
                return
            if not self.review_replacements:
                self.item(identity, 'conflict', path, reason='unrelated link is protected; inspect dots files migrate-apps for a legacy application installation')
                return
        if link is not None and path.is_dir() and path.resolve() == Path(link).resolve():
            raise ValueError('source and target overlap: ' + key)
        op = dict(path=key)
        if yazi_pair:
            op['yazi_pair'] = True
        elif link is not None:
            op.update(link=str(link), directory=directory)
        elif source is not None:
            op['source'] = str(source)
        else:
            op['text'] = text
        self.operations.append(op)
        if not owned:
            owned = dict(id=identity, before=current, backup=self.transaction,
                         index=len(self.operations)-1)
            self.entries[key] = owned
        self.retain_destination(path, owned)
        owned['desired'] = {k: v for k, v in op.items() if k != 'path'}
        self.item(identity, 'replace-with-backup' if current is not None else 'create', path, link or source,
                  reason='copy regular file' if source is not None else None,
                  strategy='copy' if source is not None else None)

    def retain_destination(self, path, owned):
        """Keep a user-visible snapshot while preserving the first baseline."""
        if self.guards[str(path)] is None or self.state == path or self.state in path.parents:
            return
        if self.no_backup:
            if owned['backup'] == self.transaction:
                owned.update(before=None, discarded_original=True)
            return
        if self.backup_plan is None:
            from backup_catalog import BackupPlan
            from config_values import Controls
            controls = Controls(self.root)
            preferences = controls.values.get('apps', {}).get('bak', {})
            self.backup_plan = BackupPlan(self.state, preferences.get('store', '~/.bakstore'),
                                          preferences.get('location', 'store'), identity=self.transaction)
            for item in controls.paths:
                self.backup_plan.guard(item)
        record = self.backup_plan.snapshot(path, origin='install')
        if owned['backup'] == self.transaction:
            owned['backup_id'] = record['id']
        self.items.append(dict(id='backup:'+record['id'], status='retain', source=str(path),
                               target=record['path'], reason='original uninstall baseline' if owned.get('backup_id') == record['id'] else 'current edited destination'))

    def retire(self, identity, path):
        """Retire a caller-verified legacy object, retaining its original baseline."""
        path = Path(path)
        key = str(path)
        self.guard(path)
        if not exists(path):
            return
        if key in self.entries:
            self.item(identity, 'conflict', path, reason='legacy artifact already has Dots ownership')
            return
        self.entries[key] = dict(id=identity, before=self.guards[key], backup=self.transaction,
                                 index=len(self.operations))
        self.operations.append(dict(path=key, delete=True))
        self.retain_destination(path, self.entries[key])
        self.item(identity, 'remove', path, reason='verified legacy artifact; retain recovery copy')

    def plan_core_manual(self, home):
        if 'core' not in self.components or self.platform == 'windows':
            return
        source = self.root / 'man/dots.1'
        # Older/minimal source fixtures need not contain the new manual directory.
        if not source.parent.exists():
            return
        if not source.is_file() or source.is_symlink():
            self.item('dots:manual', 'conflict', source, reason='generated dots manual is missing or nonregular')
            return
        self.guard(source)
        if self.platform == 'termux':
            value = os.environ.get('TERMUX__PREFIX') or os.environ.get('PREFIX', '')
            prefix = Path(value)
            if not value or not prefix.is_absolute() or '..' in prefix.parts or prefix == Path(prefix.anchor):
                raise ValueError('Termux manual requires an absolute native prefix')
            destination = prefix / 'share/man/man1/dots.1'
        else:
            destination = home / '.local/share/man/man1/dots.1'
        self.add('dots:manual', destination, link=source)

    def plan_submodule_app(self, home, data, name, definition):
        source = self.root / 'plugins' / name
        if self.platform not in definition['platforms']:
            self.item('dots:' + name, 'skipped', reason='requires Bash on Termux, Linux or WSL')
            return
        if not submodule_initialized(source):
            occupied = (source.is_symlink() or source.exists() and
                        (not source.is_dir() or any(source.iterdir())))
            self.item('dots:' + name, 'conflict', source,
                      reason=('optional source destination is occupied' if occupied else
                              'initialize the recorded submodule with --with-source ' + name))
            return
        destinations = [
            ('command', definition['runtime'], home/'.local/bin'/name),
            ('manual', definition['manual'], home/'.local/share/man/man1'/(name + '.1')),
            ('completion:bash', definition['completions']['bash'], data/'bash-completion/completions'/name),
            ('completion:zsh', definition['completions']['zsh'], data/'zsh/site-functions'/('_' + name)),
            ('completion:fish', definition['completions']['fish'], data/'fish/vendor_completions.d'/(name + '.fish')),
        ]
        for role, relative, target in destinations:
            asset = source / relative
            identity = 'dots:' + name + ':' + role
            if not asset.is_file() or asset.is_symlink() or (role == 'command' and not os.access(asset, os.X_OK)):
                self.item(identity, 'conflict', asset, reason='plugin asset is missing or invalid')
                continue
            self.guard(asset)
            owned = self.entries.get(str(target))
            if ((owned and owned['id'] != identity) or
                    (not owned and exists(target) and not points_to(target, asset))):
                self.item(identity, 'conflict', target, reason='destination belongs to a separate installation')
                continue
            self.add(identity, target, link=asset)

    def plan_bundled_apps(self, home):
        # Minimal controller fixtures may omit bundled apps. A declared bundle
        # must be complete; missing runtime assets block the whole transaction.
        manifest = self.root / 'plugins/manifest.json'
        if not manifest.is_file():
            if (self.root / 'plugins').exists():
                raise ValueError('application plugin manifest is missing')
            return
        self.guard(manifest)
        data = Path(os.environ.get('XDG_DATA_HOME') or home / '.local/share')
        from plugin_paths import definitions
        for name, definition in definitions(self.root).items():
            if self.components is not None and name not in self.components:
                continue
            source = self.root / 'plugins' / name
            if definition.get('source', {}).get('submodule'):
                # Legacy application migration only manages the original bundles.
                if self.components is not None:
                    self.plan_submodule_app(home, data, name, definition)
                continue
            manual = definition['manual']
            required = [source / definition['runtime'], source / manual,
                        *(source / value for value in definition['completions'].values()),
                        self.root / 'bin' / name, self.root / 'bin' / (name + '.ps1')]
            if name == 'anodize':
                required.extend([self.root/'bin/patina', self.root/'bin/patina.ps1',
                                 self.root/'bin/dots-anodize-patina', self.root/'bin/dots-patina',
                                 source/'completion/_patina'])
            missing = next((path for path in required if not path.is_file()), None)
            if missing:
                self.item('dots:' + name, 'conflict', missing, reason='bundled application is incomplete')
                continue
            for path in required:
                self.guard(path)
            if name == 'anodize':
                if self.platform == 'windows':
                    shim = str(self.root/'bin/patina.ps1').replace("'", "''")
                    self.add('dots:anodize:patina:command', home/'.local/bin/patina.ps1',
                             text="& '" + shim + "' @args\nexit $LASTEXITCODE\n")
                else:
                    self.add('dots:anodize:patina:command', home/'.local/bin/patina', link=self.root/'bin/patina')
                    self.add('dots:anodize:patina:bash', data/'bash-completion/completions/patina', link=source/'completion/bash')
                    self.add('dots:anodize:patina:zsh', data/'zsh/site-functions/_patina', link=source/'completion/_patina')
            if self.platform == 'windows':
                quoted = str(self.root / 'bin' / (name + '.ps1')).replace("'", "''")
                self.add('dots:' + name + ':command', home / '.local/bin' / (name + '.ps1'),
                         text="& '" + quoted + "' @args\nexit $LASTEXITCODE\n")
            else:
                self.add('dots:' + name + ':command', home / '.local/bin' / name,
                         link=self.root / 'bin' / name)
                for shell, relative in (
                    ('bash', 'bash-completion/completions/' + name),
                    ('zsh', 'zsh/site-functions/_' + name),
                ):
                    self.add('dots:' + name + ':completion:' + shell, data / relative,
                             link=source / definition['completions'][shell])
                self.add('dots:' + name + ':manual', home / '.local/share/man/man1' / (name + '.1'),
                         link=source / manual)

    def plan_old_launchers(self, home):
        # Only conventional per-user launchers, never system package prefixes
        # or the optional applications' libraries/registrations.
        names = [name for name in ('anodize', 'blastoff', 'pkgs') if name in self.components]
        if 'core' in self.components: names.append('bak')
        for name in names:
            for suffix in ('', '.ps1') if self.platform == 'windows' else ('',):
                path = home/'bin'/(name+suffix)
                if not exists(path) or path.is_dir(): continue
                self.guard(path)
                if hasattr(os, 'getuid') and path.lstat().st_uid != os.getuid():
                    self.item('legacy:'+name, 'preserved', path, reason='not owned by this user')
                    continue
                resolved = path.resolve()
                if resolved == (self.root/'bin'/(name+suffix)).resolve(): continue
                if any(part.lower() in ('pipx', '.cargo', 'scoop', 'chocolatey') for part in resolved.parts):
                    self.item('legacy:'+name, 'preserved', path, reason='package-managed launcher; Dots PATH takes precedence')
                    continue
                if str(path) not in self.entries:
                    self.retire('dots:'+name+':legacy-command', path)

    def theme_bridge(self, mode, fingerprint=None):
        cmd = ([sys.executable, '-B', str(self.root / 'lib/dots/themes/setup.py'), mode]
               if self.platform == 'windows' else ['bash', str(self.root / 'lib/dots/themes/setup.bash'), mode])
        if fingerprint:
            cmd.append(fingerprint)
        result = subprocess.run(cmd, env=dict(os.environ, DOTS=str(self.root), DOTS_PROGRESS='never',
                                             DOTS_COLOR='never', DOTS_ICONS='never', **self.theme_environment),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode:
            raise ValueError('theme preparation failed: ' + result.stderr.decode(errors='replace').strip())
        return result.stdout.decode().split('\0')[:-1]

    def verify_receipt_operation(self, path, entry):
        """Bind a historical ownership claim to its completed Store operation."""
        journal = setup_journal(self.store, entry.get('backup'), self.guards)
        index = entry.get('index')
        if type(index) is int and 0 <= index < len(journal['operations']):
            operation = journal['operations'][index]
            if (operation['path'] == str(path) and operation['phase'] == 'done'
                    and all(operation[field] == entry[field] for field in ('before', 'after'))):
                return
        raise ValueError('installation receipt does not match original transaction: ' + str(path))

    def reconcile_mapped_connector(self, old, path, records, planned, pending):
        """Retain the child captured in the old directory independently of the live link."""
        logical, physical_entry = self.entries[str(old)], self.entries[str(path)]
        parent = old.parent
        parent_entry = self.entries.get(str(parent))
        conflict = 'duplicate logical/physical installation ownership: ' + str(old)
        active = [r for r in records if r['enabled'] and r['applicable'] and
                  r['status'] not in ('replaced', 'conflict', 'source-missing', 'source-broken-link')]
        connectors = [r for r in active if r['target'] == str(old) and r['repository'] == 'theme'
                      and r['strategy'] == 'link' and r['id'] == logical['id']]
        directories = [r for r in active if r['target'] == str(parent) and r['strategy'] == 'directory-link'
                       and r['source'] == str(path.parent)]
        if len(connectors) != 1 or len(directories) != 1 or old.name != path.name:
            raise ValueError(conflict)
        identity = connectors[0]['id']
        for entry in (logical, physical_entry):
            if (entry['id'] != identity or entry['before'] is not None or entry.get('discarded_original')
                    or entry.get('backup_id') or entry.get('catalog_ids', [identity]) != [identity]
                    or entry.get('component', 'themes') != 'themes'):
                raise ValueError(conflict)
        self.guard(path)
        if (not logical['after'] or self.guards[str(path)] != logical['after']
                or physical_entry['after'] != logical['after'] or not points_to(path, connectors[0]['source'])):
            raise ValueError(conflict)
        history = self.receipt['transactions']
        lineage = [logical['backup'], physical_entry['backup']]
        if parent.is_symlink():
            if (not parent_entry or parent_entry['id'] != directories[0]['id']
                    or self.guards[str(parent)] != parent_entry['after'] or not parent_entry['before']):
                raise ValueError(conflict)
            self.verify_receipt_operation(parent, parent_entry)
            saved = Path(original_payload(parent_entry, parent, self.state, self.guards))
            if saved.is_symlink() or not saved.is_dir():
                raise ValueError(conflict)
            child = saved / old.name
            lineage.insert(1, parent_entry['backup'])
            children = parent_entry.setdefault('mapped_children', {})
        elif str(parent) in planned and not parent_entry and not self.no_backup:
            # Reinstalling a directory after parent-only uninstall captures the
            # independently owned logical child in a fresh directory backup.
            child = old
            children = pending.setdefault(str(parent), {})
        else:
            raise ValueError(conflict)
        if [t for t in history if t in lineage] != lineage or len(set(lineage)) != len(lineage):
            raise ValueError(conflict)
        self.guard(child)
        if self.guards[str(child)] != logical['after'] or old.name in children:
            raise ValueError(conflict)
        self.verify_receipt_operation(old, logical)
        self.verify_receipt_operation(path, physical_entry)
        logical['catalog_ids'] = [identity]
        physical_entry['catalog_ids'] = [identity]
        children[old.name] = self.entries.pop(str(old))
        self.receipt_changed = True
        self.item(identity, 'reconcile', old, path, reason='retain original connector ownership with the directory backup')

    def reconcile_destinations(self, records, planned=()):
        """Retain original recovery pointers when a directory mapping moved a child."""
        flavors = {Path(r['target']) for r in records if yazi_flavor_directory(r)}
        flavor_paths = {}
        if any(Path(key).parent in flavors or e['id'] in ('theme:yazi-flavor', 'theme:yazi-syntax')
               for key, e in self.entries.items()):
            for logical in flavors:
                actual = physical(logical, records, self.guards, planned=planned)
                flavor_paths.update({logical: actual, actual: actual})
        pending = {}
        for key, entry in list(self.entries.items()):
            old = Path(key)
            if old.parent in flavor_paths:
                # Translate the old flavor directory itself through the app mapping.
                # Its new directory-link declaration must never redirect a child into a generation.
                parent = flavor_paths[old.parent]
                if parent.is_symlink():
                    raise ValueError('old child installation receipt underneath a linked Yazi flavor; preserve and review: ' + key)
                path = parent / old.name
                parents_safe(path)
            else:
                path = physical(key, records, self.guards, planned=planned)
            if str(path) == key:
                continue
            if str(path) in self.entries:
                self.reconcile_mapped_connector(old, path, records, planned, pending)
                continue
            if digest(path) != entry['after']:
                raise ValueError('mapped installer-owned target changed; preserve and review: ' + key)
            entry['logical_path'] = key
            self.entries[str(path)] = self.entries.pop(key)
            self.receipt_changed = True
        return pending

    @staticmethod
    def powershell_targets(catalog):
        if not catalog.registry:
            return POWERSHELL_TARGETS
        return {catalog.registry.resolve(key): spec for key, spec in POWERSHELL_TARGETS.items()}

    @cached_property
    def powershell_profiles(self):
        """Reuse setup's probe or ask the same adapter once for a live mapping edit."""
        payload = os.environ.get('DOTS_POWERSHELL_PROFILES')
        if not payload:
            engine = os.environ.get('DOTS_POWERSHELL')
            if os.name != 'nt' or not engine:
                raise ValueError('use native PowerShell to reconcile all-hosts destinations')
            # Store app process paths can be inaccessible to unpackaged Python.
            # Start discovery through the registered application execution alias.
            if Path(engine).parent.parent.name.lower() == 'windowsapps':
                alias = 'pwsh-preview.exe' if 'preview' in Path(engine).parent.name.lower() else 'pwsh.exe'
                engine = shutil.which(alias) or shutil.which('powershell.exe') or engine
            helper = Path(__file__).with_name('powershell_profiles.ps1')
            self.guard(helper)
            command = ("$ErrorActionPreference = 'Stop'; [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false); "
                       ". '" + str(helper).replace("'", "''") + "'; Get-DotsPowerShellProfiles")
            try:
                payload = subprocess.run([engine, '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', command],
                                         stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8-sig',
                                         check=True, timeout=60).stdout
            except (OSError, subprocess.SubprocessError) as error:
                raise ValueError('native PowerShell profile discovery failed') from error
        profiles = json.loads(payload)
        if not isinstance(profiles, list) or not profiles:
            raise ValueError('invalid native PowerShell profile discovery')
        paths = {}
        for record in profiles:
            target = record.get('path') if isinstance(record, dict) else None
            if (not isinstance(target, str) or not Path(target).is_absolute()
                    or Path(target).name.lower() != 'profile.ps1' or '..' in Path(target).parts
                    or any(ord(c) < 32 for c in target)):
                raise ValueError('invalid native all-hosts profile destination')
            paths.setdefault(os.path.normcase(os.path.normpath(target)), target)
        return tuple(paths.values())

    def powershell_destinations(self, catalog, records):
        """Bind each canonical template to every installed engine's actual Documents folder."""
        templates = self.powershell_targets(catalog)
        expanded = []
        for row in records:
            spec = templates.get(row['id'])
            if not spec or row['target_spec'] != spec or not row['enabled'] or not row['applicable']:
                expanded.append(row)
                continue
            for profile in self.powershell_profiles:
                target = catalog.target(spec, powershell_profile=profile)
                bound = dict(row, target=target)
                if target != row['target']:
                    bound['status'] = catalog.observe(bound)
                expanded.append(bound)
        return expanded

    def plan_install(self, components=None, resources=None, *, defer_theme=False):
        self.review_replacements = True
        self.shell_targets = set()
        self.components = set(DEFAULTS if components is None else components)
        if components is None and (self.platform == 'windows' or not submodule_initialized(self.root/'plugins/git-it')):
            self.components.discard('git-it')
        self.resources = None if resources is None else set(resources)
        catalog = Catalog(self.root, self.platform)
        for path in catalog.input_paths():
            self.guard(path)
        for source in catalog.sources:
            if source['status'] == 'excluded':
                continue
            if self.platform in source['platforms'] and source['status'] != 'available':
                self.item(source['id'], 'skipped', reason='optional source unavailable; select --with-source ' + source['id'])
        if self.platform == 'windows' and 'files' in self.components and (
                os.environ.get('DOTS_POWERSHELL_PROFILES') or os.environ.get('DOTS_POWERSHELL')):
            observed = catalog.records(expand_targets=self.powershell_destinations)
        else:
            observed = catalog.records()
        self.catalog_records = observed
        for row in observed:
            if row['applicable'] and not row['enabled']:
                self.item(row['id'], 'skipped', row['target'], reason='stashed')
        records = [r for r in observed if r['enabled'] and r['applicable'] and r['status'] != 'replaced']
        selected = [r for r in records if r.get('repository') != 'theme' and 'files' in self.components
                    and (self.resources is None or r['id'] in self.resources)]
        if self.resources is not None:
            missing = self.resources - {r['id'] for r in selected} - {
                r['id'] for r in records if r.get('repository') == 'theme'}
            if missing:
                raise ValueError('setup resource is not enabled/applicable: ' + ', '.join(sorted(missing)))
        planned = {r['target'] for r in selected if r['strategy'] == 'directory-link'}
        mapped_children = self.reconcile_destinations(observed, planned)
        # Render against the selected source even before its destination link
        # exists. This keeps compiled syntax inputs stable across first/repeat
        # setup and includes the real custom syntaxes on the first build.
        bat = next((r for r in records if r['app'] == 'bat' and r['strategy'] == 'directory-link'
                    and r['target'] and (r in selected or Path(r['target']).resolve() == Path(r['source']))), None)
        if bat:
            from app_paths import is_scoop_bat_directory
            native = os.environ.get('BAT_CONFIG_DIR')
            if not native or self.platform == 'windows' and (
                    is_scoop_bat_directory(native) or Path(native) == Path(bat['target'])):
                self.theme_environment['BAT_CONFIG_DIR'] = bat['source']
        if not defer_theme and 'themes' in self.components and (self.root / 'lib/dots/themes' / ('setup.py' if self.platform == 'windows' else 'setup.bash')).is_file():
            wt_paths = []
            if self.platform == 'windows' and (self.resources is None or 'theme:windows-terminal' in self.resources):
                from themes.wt_settings import discover_settings
                if not any(r['id'] == 'theme:windows-terminal' and not r['enabled'] for r in observed):
                    wt_paths = discover_settings()
            with Progress('Inspecting theme inputs'):
                inspection = self.theme_bridge('inspect-wt' if wt_paths else 'inspect')
                identity, fingerprint, current, incomplete = inspection[:4]
            if wt_paths:
                scheme, theme = self.wt_inputs = (json.loads(inspection[4]), json.loads(inspection[5]))
                self.plan_wt_settings(wt_paths, scheme, selected, theme=theme)
            self.theme = dict(id=identity, fingerprint=fingerprint, generation=current,
                              incomplete=incomplete)
            themes = self.state / 'themes'
            for p in (themes / 'current', self.state / 'current/theme', themes / 'commands/current'):
                self.guard(p)
            for folder in (themes / 'generations', themes / 'commands/generations'):
                if folder.exists():
                    for status in folder.glob('*/status'):
                        if status.read_text().strip() == 'prepared':
                            raise ValueError('unfinished theme publication; recover with dots theme refresh first')
        requested_theme = (self.resources or set()) & {r['id'] for r in records if r.get('repository') == 'theme'}
        if self.theme or requested_theme and not defer_theme:
            from themes import connector_paths
            from managed_destination import theme_artifact
            planned_targets = [Path(r['target']) for r in selected if r['target'] and r['status'] not in
                               ('unmapped', 'unsupported-platform', 'source-missing', 'source-broken-link', 'conflict')]
            links, guards = connector_paths.plan(self.root, self.platform, catalog=catalog, records=observed,
                                                  planned=planned, planned_targets=planned_targets)
            self.merge_plan([], guards, label='theme profile')
            self.connector_rows = [r for r in links if r.eligible and (r.identity in requested_theme if requested_theme else self.theme)]
            if not connector_paths.uses_profile(catalog) and self.platform == 'termux':
                target = str(Path(os.environ['HOME']) / '.termux/colors.properties')
                selected = [r for r in selected if r['target'] != target]
                if any(not r['enabled'] and r['target'] == target for r in observed):
                    self.connector_rows = [r for r in self.connector_rows if str(r.logical) != target]
            if not self.theme:
                for row in self.connector_rows:
                    active = self.state / 'current/theme'
                    artifact = theme_artifact(active / row.artifact, active, self.guards)
                    if not (artifact.is_dir() if row.directory else artifact.is_file()):
                        raise ValueError('published theme artifact does not match its link strategy: ' + row.artifact)
            for row in links:
                if not row.eligible and self.resources and row.identity in self.resources:
                    self.item(row.identity, 'skipped', row.logical, reason='application destination unavailable')
        from setup_shells import bootstrap_entry, retire_bootstrap, startup_file
        from setup_starship import catalog_active
        for row in selected:
            shell_entry = startup_file(self, row)
            if row['status'] in ('unmapped', 'unsupported-platform', 'source-missing', 'source-broken-link'):
                required = row['status'].startswith('source-') and (self.resources is not None or shell_entry)
                self.item(row['id'], 'conflict' if required else 'skipped', row['target'], reason=row['status'])
                continue
            if row['status'] == 'conflict':
                self.item(row['id'], 'conflict', row['target'], reason='catalog ownership conflict')
                continue
            source, target = Path(row['source']), Path(row['target'])
            if source.is_symlink():
                self.item(row['id'], 'conflict', target, reason='source must be a regular file or owned directory')
                continue
            if target == source or target in source.parents or source in target.parents:
                raise ValueError('overlapping source and target: ' + str(target))
            self.guard(source)
            if shell_entry:
                self.shell_targets.add(str(target))
            if bootstrap_entry(self, row, source, target):
                continue
            if catalog_active(self, row, selected, source, target):
                continue
            if row['strategy'] == 'copy':
                if not source.is_file():
                    self.item(row['id'], 'conflict', target, reason='copy strategy requires a regular file source')
                    continue
                self.add(row['id'], target, source=source)
                continue
            from git_platform import plan as plan_git_platform
            plan_git_platform(self, row)
            # Link identity is the installed object; later source edits remain
            # editable. During this apply, sources are bound to the preview.
            self.add(row['id'], target, link=source, directory=source.is_dir())
            if str(target) in mapped_children:
                self.entries[str(target)]['mapped_children'] = mapped_children.pop(str(target))
        retire_bootstrap(self)
        if mapped_children:
            raise ValueError('cannot retain connector ownership without installing its directory')
        home = Path(os.environ.get('HOME') or Path.home())
        launcher = 'dots.ps1' if self.platform == 'windows' else 'dots'
        if 'core' not in self.components:
            pass
        elif self.platform == 'windows':
            quoted = str(self.root / 'bin/dots.ps1').replace("'", "''")
            self.add('dots:command', home / '.local/bin' / launcher,
                     text="& '" + quoted + "' @args\nexit $LASTEXITCODE\n")
        else:
            self.add('dots:command', home / '.local/bin' / launcher, link=self.root / 'bin' / launcher)
        self.plan_core_manual(home)
        self.plan_bundled_apps(home)
        self.plan_old_launchers(home)
        todo = self.root / 'bin' / ('todo.ps1' if self.platform == 'windows' else 'todo')
        if 'core' in self.components and todo.is_file():
            self.guard(todo)
            if self.platform == 'windows':
                quoted = str(todo).replace("'", "''")
                self.add('dots:todo:command', home / '.local/bin/todo.ps1',
                         text="& '" + quoted + "' @args\nexit $LASTEXITCODE\n")
            else:
                self.add('dots:todo:command', home / '.local/bin/todo', link=todo)
        fonts = self.root / 'bin' / ('fonts.ps1' if self.platform == 'windows' else 'fonts')
        if 'core' in self.components and fonts.is_file():
            self.guard(fonts)
            if self.platform == 'windows':
                quoted = str(fonts).replace("'", "''")
                self.add('dots:fonts:command', home / '.local/bin/fonts.ps1',
                         text="& '" + quoted + "' @args\nexit $LASTEXITCODE\n")
            else:
                self.add('dots:fonts:command', home / '.local/bin/fonts', link=fonts)
        if 'core' in self.components:
            for name in ('nf', 'bak', 'codex-usage', 'dots-link'):
                filename = name + ('.ps1' if self.platform == 'windows' else '')
                source = self.root / ('scripts' if name == 'codex-usage' or filename == 'dots-link.ps1' else 'bin') / filename
                if not source.is_file(): continue
                self.guard(source)
                if self.platform == 'windows':
                    self.add('dots:'+name+':command', home/'.local/bin'/filename,
                             text="& '"+str(source).replace("'", "''")+"' @args\nexit $LASTEXITCODE\n")
                else:
                    self.add('dots:'+name+':command', home/'.local/bin'/filename, link=source)
        converted = set()
        for row in self.connector_rows:
            path, artifact = row.target, row.artifact
            desired = self.state / 'current/theme' / artifact
            if row.split_directory:
                if self.no_backup:
                    raise ValueError('migrating a split Yazi flavor requires a retained recovery backup')
                self.guard(path)
                connector_paths.consolidate_yazi_receipt(row, self.entries, self.state/'current/theme', self.guards)
            if row.legacy_parent:
                parent = path.parent
                if parent not in converted:
                    pair = {r.target.name for r in self.connector_rows if r.legacy_parent and r.target.parent == parent}
                    if pair != set(connector_paths.YAZI_FILES):
                        raise ValueError('select both Yazi flavor resources to migrate the old directory link')
                    self.add('theme:yazi', parent, managed=True, yazi_pair=True)
                    self.entries[str(parent)]['catalog_ids'] = sorted(
                        r.identity for r in self.connector_rows if r.legacy_parent and r.target.parent == parent)
                    converted.add(parent)
                continue
            old = native_link_text(os.readlink(path)) if path.is_symlink() else ''
            suffix = Path('dots/current/theme') / artifact
            managed = bool(old) and Path(old).parts[-len(suffix.parts):] == suffix.parts
            if managed and self.platform == 'windows':
                try:
                    validate_windows_path(old)
                except ValueError:
                    managed = False
            self.add(row.identity, path, link=desired, directory=row.directory, managed=managed)
            entry = self.entries.get(str(path))
            if catalog.flat and entry:
                # Older Leaf receipts include the artifact after a second colon.
                # Keep their first backup and uninstall baseline at the same path.
                if row.app == 'leaf' and entry['id'] == 'theme:leaf:' + artifact:
                    entry['id'] = row.identity
                    self.receipt_changed = True
                if entry['id'] == row.identity and entry.get('catalog_ids') != [row.identity]:
                    entry['catalog_ids'] = [row.identity]
                    self.receipt_changed = True
        if self.theme:
            generation = self.state / 'themes/generations' / self.theme['generation']
            stored = generation / 'fingerprint'
            self.theme['refresh'] = (bool(self.theme['incomplete']) or not stored.is_file()
                                     or stored.read_text().strip() != self.theme['fingerprint'])
            self.theme['refresh'] |= not (self.state / 'themes/commands/current').is_symlink()
            self.item('theme:' + self.theme['id'], 'prepare' if self.theme['refresh'] else 'unchanged',
                      target=self.theme['incomplete'] or None,
                      reason='rebuild incomplete theme data or restore its publication pointer' if self.theme['incomplete'] else
                             'publish generated theme data without app reloads or hooks')
            if self.theme['refresh']:
                for identity, path in (('selection', self.state/'themes/current'),
                                       ('active', self.state/'current/theme'),
                                       ('commands', self.state/'themes/commands/current')):
                    owned = self.entries.get(str(path))
                    drift = owned and self.guards[str(path)] != owned['after']
                    self.item('theme:' + identity, 'prepare', path,
                              reason='reconcile the validated current theme selection; retain original baseline' if drift else 'publish prepared generation; retain previous pointer for restoration')
        elif 'themes' in self.components:
            self.item('themes', 'prepare' if defer_theme else 'skipped', reason='prepare after prerequisites' if defer_theme else 'theme preparation adapter is unavailable')

    def restore_yazi_directory(self, path, entry):
        """Build a single directory replacement from the retired child receipts."""
        from themes.connector_paths import YAZI_FILES
        children, unowned, mode = entry['yazi_children'], entry['yazi_unowned'], entry['yazi_mode']
        if (not isinstance(children, dict) or not children or not isinstance(unowned, dict)
                or set(children) & set(unowned) or set(children) | set(unowned) != set(YAZI_FILES)
                or type(mode) is not int or not 0 <= mode <= 0o7777):
            raise ValueError('invalid retained Yazi flavor directory baseline: ' + str(path))
        active = self.state / 'current/theme/yazi'
        if not points_to(path, active):
            raise ValueError('retained Yazi flavor destination points elsewhere: ' + str(path))
        for name, spelling in unowned.items():
            if not isinstance(spelling, str) or Path(os.path.abspath(path / native_link_text(spelling))) != active / name:
                raise ValueError('invalid retained Yazi flavor link: ' + str(path / name))
        payloads = {name: original_payload(child, path/name, self.state, self.guards)
                    for name, child in children.items()}
        if not unowned and not any(payloads.values()):
            roots = (path, entry.get('logical_path', path))
            if created_setup_parent(self.state, children.values(), roots, self.guards):
                return {'delete': True}
        return {'yazi_restore': dict(payloads=payloads, links=unowned, mode=mode)}

    def plan_uninstall(self, components=None, resources=None):
        self.components = None if components is None else set(components)
        self.resources = None if resources is None else set(resources)
        from setup_shells import bootstrap_retention, unused_helpers
        retain_bootstrap = bootstrap_retention(self, self.resources) if self.components is None or 'files' in self.components else set()
        if self.resources is not None:
            self.resources.update(unused_helpers(self.entries, self.resources))
        retired = (self.resources or set()) & {'theme:yazi-flavor', 'theme:yazi-syntax'}
        if retired:
            recorded = {identity for entry in self.entries.values()
                        for identity in entry.get('catalog_ids', (entry['id'],))}
            if retired - recorded:
                raise ValueError('retired Yazi file has no separate uninstall receipt: ' +
                                 ', '.join(sorted(retired - recorded)))
        # Old receipts can name a child through a subsequently installed
        # catalog directory link. Only load catalog inputs for this bounded case.
        if any(any(p.is_symlink() for p in Path(key).parents) for key in self.entries):
            catalog = Catalog(self.root, self.platform)
            for path in catalog.input_paths():
                self.guard(path)
            self.reconcile_destinations(catalog.records())
        retained_files = any(component(e['id']) == 'files' and
                             (self.components is not None and 'files' not in self.components
                              or self.resources is not None and e['id'] not in self.resources)
                             for e in self.entries.values())
        if self.components is not None and 'themes' in self.components and retained_files:
            raise ValueError('theme removal would break retained managed files; include those files or retain themes')
        mapped_restores = []
        drifted = set()
        for path, entry in list(self.entries.items())[::-1]:
            owner = entry.get('component', component(entry['id']))
            catalog_ids = entry.get('catalog_ids', (entry['id'],) if entry['id'] in retired else ())
            requested_connector = (owner == 'themes' and self.resources
                                   and self.resources.intersection(catalog_ids))
            if requested_connector and not self.resources.issuperset(catalog_ids):
                raise ValueError('select all resources sharing this retained baseline: ' + ', '.join(catalog_ids))
            if self.components is not None and owner not in self.components and not requested_connector:
                continue
            if owner == 'files' and self.resources is not None and entry['id'] not in self.resources:
                continue
            if entry['id'] in retain_bootstrap:
                self.item(entry['id'], 'preserved', path, reason='required by a retained shell configuration')
                continue
            self.guard(path)
            if self.guards[path] != entry['after']:
                drifted.add(path)
                self.item(entry['id'], 'preserved', path, reason='target changed after installation')
                continue
            op = dict(path=path)
            if 'yazi_children' in entry:
                op.update(self.restore_yazi_directory(Path(path), entry))
            elif entry['before'] is None:
                op['delete'] = True
            else:
                op['source'] = original_payload(entry, path, self.state, self.guards)
            if 'mapped_children' in entry:
                mapped_restores.append((op, entry['mapped_children']))
            self.operations.append(op)
            del self.entries[path]
            self.item(entry['id'], 'remove' if op.get('delete') else 'restore', path,
                      reason='original was deliberately discarded with --no-backup' if entry.get('discarded_original') else None)
        for op, children in mapped_restores:
            self.restore_mapped_children(op, children, drifted)

    def restore_mapped_children(self, op, children, drifted):
        parent = Path(op['path'])
        source = Path(op['source']) if 'source' in op else None
        if (not isinstance(children, dict) or not children or not parent.is_symlink()
                or source is None or source.is_symlink() or not source.is_dir()):
            raise ValueError('invalid retained directory mapping baseline: ' + str(parent))
        checkout_directory = parent.resolve()
        for name, child in children.items():
            relative = Path(name)
            if (relative.anchor or len(relative.parts) != 1 or relative.name != name or name == '..'
                    or not isinstance(child, dict) or child.get('before', False) is not None):
                raise ValueError('invalid retained mapped child: ' + str(name))
            saved = source / relative
            parents_safe(saved)
            if not saved.is_symlink() or not child.get('after') or digest(saved) != child['after']:
                raise ValueError('original directory contains a different mapped child: ' + str(saved))
            logical = str(parent / relative)
            self.verify_receipt_operation(logical, child)
            target = str(checkout_directory / relative)
            physical_entry = self.entries.get(target)
            if physical_entry is not None and target not in drifted:
                if logical in self.entries or physical_entry['id'] != child['id']:
                    raise ValueError('ambiguous restored child ownership: ' + logical)
                # The directory backup already contains this managed object.
                self.entries[logical] = child
            else:
                op.setdefault('omit_mapped_children', []).append(name)

    def plan_wt_settings(self, paths, scheme, selected, *, theme=None):
        from themes.wt_settings import plan_settings_file
        label = 'theme:windows-terminal'
        for path in paths:
            whole_file = next((row for row in selected if row['app'] == 'wt' and row['target']
                               and Path(row['target']) == path), None)
            if str(path) in self.entries or (whole_file and self.resources is not None):
                self.item(label, 'skipped', path, reason='setup manages this complete settings file')
                continue
            if whole_file:
                selected.remove(whole_file)
            try:
                before, operation = plan_settings_file(path, scheme, theme)
            except (OSError, ValueError) as error:
                self.item(label, 'skipped', path, reason=str(error))
                continue
            self.merge_plan([operation] if operation else [], {str(path): before}, label=label)
            if operation is None:
                self.item(label, 'unchanged', path)

    def prepare_theme(self):
        if self.theme_prepared or not self.theme or not self.theme['refresh']:
            return
        self.store.notify('Preparing', reason='theme rendering and cache generation')
        with Progress('Preparing theme generation'):
            values = self.theme_bridge('prepare', self.theme['fingerprint'])
        self.theme_prepared = True
        self.theme_notice = values[2] if len(values) > 2 else ''
        generation = Path(values[0])
        self.theme_payload = generation
        base = self.state / 'themes'
        if generation.parent != base / 'generations' or not generation.name.startswith('g.'):
            raise ValueError('invalid prepared theme generation')
        self.store.notify('Prepared', generation, reason='inactive theme generation', kind='dir')
        displayed = len(self.items)
        status = generation / 'status'
        self.guard(status)
        if status.is_symlink() or status.read_bytes() not in (b'staged\n', b'committed\n'):
            raise ValueError('invalid prepared theme publication status')
        if status.read_bytes() == b'staged\n':
            # POSIX rendering stages an inactive payload. Commit it in the same
            # transaction as the active pointer, with reversal on failed setup.
            self.operations.append(dict(path=str(status), text='committed\n'))
        self.add('theme:selection', base / 'current', text=generation.name + '\n', managed=True)
        self.add('theme:active', self.state / 'current/theme', link=generation, directory=True, managed=True)
        if len(values) > 1 and values[1]:
            self.add('theme:commands', base / 'commands/current', link=values[1], directory=True, managed=True)
        else:
            for row in self.items:
                if row['id'] == 'theme:commands' and row['status'] == 'prepare':
                    row['status'] = 'unchanged'
        self.items[displayed:] = [row for row in self.items[displayed:] if row['status'] == 'conflict']
        # Inactive immutable payloads are retained. The Store owns publication;
        # the theme publisher must not try to recover this independent journal.

    def prepare(self):
        if not self.theme: return
        with ExitStack() as stack:
            for path in (self.state/'themes/commands/lock', self.state/'themes/lock'):
                stack.enter_context(locked_file(path))
            from setup_stages import verify
            verify(self.guards)
            self.prepare_theme()

    def order_publication(self):
        # Keep relative order within each group, including the rc before a
        # migrated directory switch and cleanup after its last consumer.
        def priority(operation):
            path = operation['path']
            if path in getattr(self, 'shell_targets', ()):
                return 4
            identity = self.entries.get(path, {}).get('id', '')
            if identity in ('theme:selection', 'theme:active', 'theme:commands'):
                return 1
            if identity.startswith('theme:') or 'yazi_pair' in operation:
                return 3
            if 'link' in operation:
                return 2
            return 0

        self.operations.sort(key=priority)
        for index, operation in enumerate(self.operations):
            entry = self.entries.get(operation['path'])
            if entry and 'link' in operation:
                operation['verify_link'] = True
            if entry and entry.get('backup') == self.transaction:
                entry['index'] = index

    def apply(self, action, catalogs=(), write_receipt=True, retain=True):
        with ExitStack() as stack:
            if any(e['id'].startswith('dots:blastoff:') for e in [*self.entries.values(), *self.receipt['entries'].values()]):
                from setup_starship import coordinated_lock
                stack.enter_context(coordinated_lock())
            if self.theme or any(e['id'].startswith('theme:') for e in self.receipt['entries'].values()):
                for path in (self.state/'themes/commands/lock', self.state/'themes/lock'):
                    stack.enter_context(locked_file(path))
            for path, expected in self.guards.items():
                if digest(path) != expected:
                    raise ValueError('changed after preview: ' + path)
            if action == 'install':
                self.prepare_theme()
            if action == 'install' and self.theme:
                from themes.connector_paths import validate_artifacts
                generation = getattr(self, 'theme_payload', self.state/'themes/generations'/self.theme['generation'])
                validate_artifacts(self.connector_rows, generation)
                if self.wt_inputs is not None:
                    from themes.wt_settings import SCHEME_ARTIFACT, THEME_ARTIFACT, terminal_inputs
                    scheme_path, theme_path = generation / SCHEME_ARTIFACT, generation / THEME_ARTIFACT
                    for artifact in (scheme_path, theme_path):
                        self.guard(artifact)
                        if artifact.is_symlink() or not artifact.is_file():
                            raise ValueError('invalid Windows Terminal theme artifact: ' + str(artifact))
                    if terminal_inputs(scheme_path.read_text(encoding='utf-8'),
                                       theme_path.read_text(encoding='utf-8')) != self.wt_inputs:
                        raise ValueError('Windows Terminal theme changed after preview')
            if self.blocked:
                raise ValueError('installation plan contains conflicts')
            if not self.operations and not self.receipt_changed:
                return {'status': 'unchanged'}
            if action == 'install':
                self.order_publication()
            # Compute link identity using temporary payloads in owned state only,
            # after approval. No live target is touched during preparation.
            private_directory(self.state / 'setup-staging')
            import tempfile
            tmp = stack.enter_context(tempfile.TemporaryDirectory(dir=self.state / 'setup-staging'))
            for index, op in enumerate(self.operations):
                if 'omit_mapped_children' in op:
                    directory = Path(tmp) / ('mapped-original-' + str(index))
                    copy_object(op['source'], directory)
                    if directory.is_symlink() or digest(directory) != self.guards[op['source']]:
                        raise ValueError('original directory changed during restoration: ' + op['source'])
                    mode = directory.stat().st_mode & 0o7777
                    directory.chmod(mode | 0o700)
                    for name in op.pop('omit_mapped_children'):
                        (directory / name).unlink()
                    directory.chmod(mode)
                    op['source'] = str(directory)
                elif op.pop('yazi_pair', False):
                    from themes.connector_paths import populate_yazi
                    pair = Path(tmp) / ('yazi-' + str(index))
                    populate_yazi(pair, self.state / 'current/theme')
                    op['source'] = str(pair)
                elif 'yazi_restore' in op:
                    prior = op.pop('yazi_restore')
                    directory = Path(tmp) / ('yazi-original-' + str(index))
                    directory.mkdir(mode=0o700)
                    for name, payload in prior['payloads'].items():
                        if payload is not None:
                            copy_object(payload, directory / name)
                    for name, spelling in prior['links'].items():
                        (directory / name).symlink_to(spelling)
                    directory.chmod(prior['mode'])
                    op['source'] = str(directory)
            for index, op in enumerate(self.operations):
                if op['path'] not in self.entries:
                    continue
                prepared = Path(tmp) / (str(index) + native_staging_suffix(op['path']))
                if 'link' in op:
                    try:
                        prepared.symlink_to(op['link'], target_is_directory=op.get('directory', False))
                    except OSError as error:
                        raise ValueError('symbolic links unavailable; enable link capability explicitly before retrying') from error
                elif 'text' in op:
                    prepare_text(prepared, op['text'], op['path'])
                elif 'source' in op:
                    copy_object(op['source'], prepared)
                self.entries[op['path']]['after'] = digest(prepared)
                self.entries[op['path']].pop('desired', None)
            receipt = dict(self.receipt, entries=self.entries,
                           transactions=self.receipt['transactions'] + [self.transaction])
            if self.backup_plan:
                self.merge_plan(self.backup_plan.finish(), self.backup_plan.guards, label='retained backups')
            if write_receipt:
                self.operations.append(dict(path=str(self.receipt_path), data=receipt))
            with Progress('Applying ' + action):
                result = self.store.apply(action, self.operations, self.guards, retain=retain and not self.no_backup,
                                          catalogs=catalogs, identity=self.transaction,
                                          publication_locked=bool(self.theme or any(e['id'].startswith('theme:') for e in self.receipt['entries'].values())))
            return result

    def prune_empty_parents(self):
        candidates = set()
        for identity in self.receipt['transactions']:
            for row in self.store.load(identity).get('created_parents', []):
                path = Path(row['path'])
                if row['created'] and path != self.state and self.state not in path.parents:
                    candidates.add(path)
        for path in sorted(candidates, key=lambda p: len(p.parts), reverse=True):
            if any(parent.is_symlink() for parent in path.parents):
                continue
            parents_safe(path)
            if path.is_dir() and not path.is_symlink() and not any(path.iterdir()):
                self.store.apply('uninstall-empty-directory', [dict(path=str(path), delete=True)],
                                 {str(path): digest(path)}, retain=True)


def git(root, *args, local=True):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True,
                            env=git_environment(local=local))
    if result.returncode:
        raise ValueError('Git operation failed: ' + result.stderr.strip())
    return result.stdout.rstrip('\r\n')


def protect_ignored(root, target):
    ignored = git(root, 'ls-files', '--others', '--ignored', '--exclude-standard', '-z').split('\0')
    incoming = set(git(root, 'ls-tree', '-r', '--name-only', '-z', target).split('\0'))
    claimed = incoming | {p.as_posix() for name in incoming if name for p in Path(name).parents}
    for name in filter(None, ignored):
        path = Path(name)
        if name in claimed or any(p.as_posix() in incoming for p in path.parents):
            raise ValueError('update would replace ignored local content: ' + name)


def source_state(root, path, pin):
    if submodule_worktree(root, path, pin):
        if git(path, '-c', 'core.fsmonitor=false', 'status', '--porcelain', '--untracked-files=normal'):
            raise ValueError('optional source has local changes: ' + str(path))
        return True
    if exists(path) and (path.is_symlink() or not path.is_dir() or any(path.iterdir())):
        raise ValueError('optional source destination is occupied: ' + str(path))
    return False


def source_plan(root, args):
    if not args.update and not args.with_source:
        return []
    catalog = Catalog(root, platform())
    bundled = {row['id'] for row in catalog.sources if row.get('bundled')}
    if (args.update or set(args.with_source) - bundled) and not shutil.which('git'):
        raise ValueError('Git is required to update or acquire sources')
    result = []
    if args.update:
        if git(root, '-c', 'core.fsmonitor=false', 'status', '--porcelain', '--untracked-files=normal'):
            raise ValueError('update requires a clean checkout; preserve local changes before retrying')
        branch = git(root, 'symbolic-ref', '--quiet', '--short', 'HEAD')
        remote = git(root, 'config', 'branch.' + branch + '.remote')
        ref = git(root, 'config', 'branch.' + branch + '.merge')
        if not ref.startswith('refs/heads/') or remote.startswith('-'):
            raise ValueError('update requires an explicit branch upstream')
        result.append(dict(id='dots', root=str(root), status='fast-forward', remote=remote, ref=ref,
                           head=git(root, 'rev-parse', 'HEAD')))
    for source in catalog.sources:
        if source['id'] not in PUBLIC_SOURCES or platform() not in source['platforms']:
            continue
        if source.get('bundled'):
            if source['id'] in args.with_source:
                result.append(dict(id=source['id'], root=source['root'], status='bundled'))
            continue
        path = Path(source['root'])
        initialized = (path / '.git').exists()
        if source['id'] not in args.with_source and not (args.update and initialized):
            continue
        pin = recorded_submodule(root, source['path'])
        initialized = source_state(root, path, pin)
        result.append(dict(id=source['id'], root=str(path), path=source['path'],
                           status='recorded-commit', pin=pin, initialized=initialized))
    selected = {r['id'] for r in result}
    if set(args.with_source) - selected:
        raise ValueError('requested source is unavailable or not applicable to this platform')
    return result


def update_sources(root, rows):
    for row in rows:
        if row.get('status') == 'bundled': continue
        path = Path(row['root'])
        if row['id'] == 'dots':
            gitdir = Path(git(root, 'rev-parse', '--absolute-git-dir'))
            with locked_file(gitdir / 'dots-setup.lock'):
                if git(root, 'rev-parse', 'HEAD') != row['head'] or git(root, 'status', '--porcelain'):
                    raise ValueError('repository changed after preview')
                fetch = ['git', '-C', str(root), '-c', 'submodule.recurse=false', 'fetch',
                         '--no-recurse-submodules', '--no-tags', '--refmap=', row['remote'], row['ref']]
                if subprocess.run(fetch, stdout=sys.stderr, env=git_environment()).returncode:
                    raise ValueError('fetch failed; setup was not applied')
                target = git(root, 'rev-parse', 'FETCH_HEAD')
                git(root, 'merge-base', '--is-ancestor', 'HEAD', target)
                if git(root, 'diff', '--name-only', 'HEAD', target, '--', '.gitmodules'):
                    raise ValueError('submodule topology changed; review and update manually')
                if git(root, 'rev-parse', 'HEAD') != row['head'] or git(root, 'status', '--porcelain'):
                    raise ValueError('repository changed during fetch')
                protect_ignored(root, target)
                git(root, '-c', 'submodule.recurse=false', 'merge', '--ff-only', '--no-overwrite-ignore', target, local=False)
        else:
            pin = row['pin']
            if (recorded_submodule(root, row['path']) != pin or
                    source_state(root, path, pin) != row['initialized']):
                raise ValueError('optional source changed after preview: ' + row['id'])
            if row['initialized']:
                # Never abandon local commits when moving to the parent's pin.
                known = subprocess.run(['git','-C',str(path),'cat-file','-e',pin+'^{commit}'],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=git_environment(local=True)).returncode == 0
                if not known:
                    if subprocess.run(['git','-C',str(path),'fetch','--no-recurse-submodules','--no-tags','origin',pin], stdout=sys.stderr, env=git_environment()).returncode:
                        raise ValueError('cannot fetch recorded source commit: ' + row['id'])
                git(path, 'merge-base', '--is-ancestor', 'HEAD', pin)
                protect_ignored(path, pin)
            if recorded_submodule(root, row['path']) != pin:
                raise ValueError('recorded gitlink changed during source preparation: ' + row['id'])
            command = ['git', '-C', str(root), '-c', 'submodule.recurse=false',
                       'submodule', 'update', '--init', '--checkout', '--', row['path']]
            if subprocess.run(command, stdout=sys.stderr, env=git_environment()).returncode:
                raise ValueError('optional source update failed: ' + row['id'])
            if git(path, 'rev-parse', 'HEAD') != pin:
                raise ValueError('optional source did not reach the reviewed gitlink: ' + row['id'])


def main(argv=None):
    from help_adapters import HelpArgumentParser
    parser = HelpArgumentParser(prog='dots files', add_help=False,
                                    description='Install or restore catalogued Dots configurations with retained backups.',
                                    epilog='Setup is also available through dots init --setup and the root install/uninstall shell and PowerShell scripts.')
    parser.add_argument('-h', '--help', action='store_true', help='show setup help')
    parser.add_argument('action', choices=('install', 'uninstall', 'migrate-apps'))
    parser.add_argument('--dry-run', action='store_true', help='preview without writes or network access')
    parser.add_argument('-v', '--verbose', action='store_true', help='show actions, backups and unchanged/skipped reasons')
    parser.add_argument('--yes', action='store_true', help='approve the displayed plan without prompting')
    parser.add_argument('--no-backup', action='store_true', help='replace without retaining new backups; keep existing uninstall baselines')
    parser.add_argument('--offline', action='store_true', help='refuse network preparation; use already available inputs')
    parser.add_argument('--json', action='store_true', help='emit a schema-1 result')
    parser.add_argument('--update', action='store_true', help='fast-forward the clean checkout before planning setup')
    parser.add_argument('--with-source', action='append', default=[], type=current_source, choices=PUBLIC_SOURCES)
    parser.add_argument('--packages', metavar='FILE', help='restore declared packages before configuration setup')
    parser.add_argument('--color', choices=('auto', 'always', 'never'))
    parser.add_argument('--icons', choices=('auto', 'always', 'never'))
    import setup_wizard
    setup_wizard.arguments(parser)
    raw = list(sys.argv[1:] if argv is None else argv)
    if '--help' in raw or '-h' in raw:
        for key in ('color', 'icons'):
            option = next((s.split('=', 1)[1] for s in raw if s.startswith('--' + key + '=')), None)
            if option in ('auto', 'always', 'never'):
                os.environ['DOTS_' + key.upper()] = option
        ui = Presentation()
        ui.heading('Dots setup')
        ui.emit(parser.format_help())
        return 0
    args = parser.parse_args(raw)
    if args.offline and (args.update or args.with_source):
        parser.error('--offline cannot update or acquire sources')
    if args.action != 'install' and (args.update or args.with_source or args.packages or args.fonts
                                    or args.font_target or args.with_dependencies is not None or args.save_choices or args.no_backup or args.offline):
        parser.error('source, package, font, dependency, backup, offline and saved-choice options require install')
    if args.action == 'migrate-apps' and any((args.interactive,args.non_interactive,args.component is not None,args.resource is not None,args.no_clear,args.no_logo)):
        parser.error('wizard and component selection options require install or uninstall')
    if args.interactive and (args.yes or args.json or args.dry_run):
        parser.error('--interactive cannot be combined with --yes, --json or --dry-run')
    if args.interactive and not setup_wizard.terminal():
        parser.error('--interactive requires terminal input and output')
    for key in ('color', 'icons'):
        if getattr(args, key):
            os.environ['DOTS_' + key.upper()] = getattr(args, key)
    configure(not args.json and not args.dry_run)
    root = Path(os.environ.get('DOTS') or Path(__file__).resolve().parents[3]).resolve()
    rows = source_plan(root, args)
    if rows:
        source_doc = dict(schema=1, action='source update', status='preview', items=rows,
                          message='Configuration setup is planned after source changes; Git updates are retained if setup fails.')
        display(source_doc, args)
        if args.dry_run:
            return 0
        if not approve(args, 'Update these sources, then plan configuration setup?'):
            display(dict(source_doc, status='cancelled', items=[]), args, True)
            return 0
        if len(rows) > 1 and rows[0].get('id') == 'dots':
            parent, remaining = rows[0], rows[1:]
            update_sources(root, [parent])
            if git(root, 'rev-parse', 'HEAD') != parent['head']:
                # A successful parent fast-forward can intentionally change a
                # child pin. Review newly resolved pins instead of using stale
                # rows, retaining the original selection of optional sources.
                selection = copy.copy(args)
                selection.update = False
                selection.with_source = [row['id'] for row in remaining]
                current = source_plan(root, selection)
                if current != remaining:
                    source_doc.update(items=current, message='The updated checkout records new source revisions.')
                    display(source_doc, args)
                    if not approve(args, 'Update these sources to the new revisions?'):
                        display(dict(source_doc, status='cancelled', message='Parent update retained.'), args, True)
                        return 0
                remaining = current
            update_sources(root, remaining)
        else:
            update_sources(root, rows)
        # Load the newly checked-out implementation before planning file writes.
        forwarded = []
        skip = False
        for word in raw:
            if skip:
                skip = False
                continue
            if word == '--with-source':
                skip = True
            elif word != '--update' and not word.startswith('--with-source='):
                forwarded.append(word)
        command = [sys.executable, '-B', str(root / 'lib/dots/files/install.py'), *forwarded]
        if os.name == 'nt':
            # Windows execv does not preserve argv quoting. Wait for the fresh
            # controller so callers receive its streams and exact exit status.
            return subprocess.call(command)
        os.execv(sys.executable, command)
    installation = Installation(root)
    installation.no_backup = args.no_backup
    if args.action != 'migrate-apps':
        setup_wizard.defaults(root, installation, args)
        interactive = (args.interactive or not any((args.non_interactive, args.yes, args.json, args.dry_run))
                       and setup_wizard.terminal())
        if interactive:
            try:
                setup_wizard.run(root, installation, args)
            except setup_wizard.SelectionEnded as error:
                if error.status not in (0, 130):
                    raise ValueError('setup selector failed; no approval received') from error
                display(dict(action=args.action, status='cancelled', items=[], message='No changes made.'), args, True)
                return error.status
        setup_wizard.selected_inputs(installation, args)
    with ExitStack() as cleanup:
        return process_selection(root, installation, args, cleanup)


def process_selection(root, installation, args, cleanup):
    with sequence('File '+args.action, 4) as phases:
        import setup_wizard
        preparation = None
        if args.action == 'install':
            from setup_stages import Preparation
            preparation = Preparation(installation, args)
            cleanup.callback(preparation.close)
        output = OperationOutput.for_args(args)
        installation.store.observer = output
        with phases.step('Plan '+args.action):
            if args.action == 'install':
                preparation.plan_install(installation, defer_theme=preparation.deferred_theme)
                preparation.select_tools()
                setup_wizard.save_plan(root, installation, args)
            elif args.action == 'migrate-apps':
                from app_migration import plan
                plan(installation)
            else:
                installation.plan_uninstall(args.component, args.resource)
                from setup_fonts import uninstall as uninstall_fonts
                uninstall_fonts(installation)
        doc = dict(schema=1, action=args.action, status='blocked' if installation.blocked else 'preview',
                   platform=installation.platform, items=installation.items)
        if args.action != 'migrate-apps':
            doc['components'] = args.component
        if preparation:
            doc['preparation'] = preparation.preview()
            if 'packages' in args.component:
                doc['packages'] = dict(schema=1,status='preview',groups=[dict(manager=g['manager'],scope=g['scope'],
                    status='deferred',reason='manager inspection follows preparation approval',plan=None,
                    desired=g['packages']) for g in preparation.packages['groups']])
            with permanent_output():
                if not args.json:
                    ui = Presentation()
                    for row in doc['preparation']:
                        ui.detail('Preparation', row['stage'])
                        if row.get('detail'):
                            ui.detail('Details', row['detail'])
                        if row['stage'] == 'dependencies':
                            ui.detail('Manager', (row.get('manager') or 'unavailable') if row['enabled'] else 'report only')
                        for requirement in row.get('requirements', []):
                            detail = requirement['package'] or requirement['reason']
                            if requirement.get('upstream'):
                                detail += ' / verified release from '+requirement['upstream']+' if available'
                            ui.detail('Required' if requirement['required'] else 'Optional', requirement['tool']+' — '+detail)
                        if row['stage'] == 'packages':
                            for group in row['manifest']['groups']:
                                targets = [p['name']+('='+p['pin'] if p['pin'] else '') for p in group['packages'] if p['enabled']]
                                ui.detail(group['manager']+' / '+group['scope'], ', '.join(targets) or 'no enabled packages')
        display(doc, args, final=args.action == 'migrate-apps' and not args.yes)
        output.plan(installation.items, args.dry_run)
        if args.dry_run or (args.action == 'migrate-apps' and not args.yes):
            return int(installation.blocked)
        if installation.blocked:
            if args.json:
                display(doc, args, True)
            raise ValueError('resolve the displayed conflicts before applying setup')
        with phases.step('Prepare setup components'), sequence('Prepare setup components', 3) as preparation_steps:
            if preparation and doc['preparation']:
                if not approve(args, 'Prepare these components before the final managed-change review?'):
                    display(dict(doc, status='cancelled', items=[], message='No changes made.'), args, True)
                    phases.cancel()
                    return 0
                try:
                    with preparation_steps.step('Acquire selected components'):
                        preparation.run()
                except Exception as error:
                    doc.update(preparation.results)
                    with permanent_output(): Presentation(sys.stderr).emit('dots setup: '+Presentation.clean(str(error)))
                    display(dict(doc,status='incomplete',stages=preparation.outcomes,
                        preparation_record=str(preparation.record) if preparation.record.exists() else None,
                        message='Preparation stopped; configuration was not applied. Completed preparation effects remain.'),args,True)
                    phases.cancel()
                    return 1
                doc.update(preparation.results)
                try:
                    with preparation_steps.step('Prepare managed payloads'):
                        if preparation.deferred_theme or preparation.results or preparation.payloads:
                            previous_guards = installation.guards
                            transaction = installation.transaction
                            installation = Installation(root)
                            installation.transaction = transaction
                            installation.no_backup = args.no_backup
                            installation.guards.update(previous_guards)
                            installation.store.observer = output
                            preparation.theme_tools(installation)
                            preparation.plan_install(installation)
                            setup_wizard.save_plan(root, installation, args)
                            preparation.installation = installation
                        installation.prepare()
                    # Optional planners attach their verified payloads to this one final plan.
                    with preparation_steps.step('Finalize selected payloads'):
                        preparation.finish(installation)
                except Exception as error:
                    preparation.save_outcome('managed-payloads','failed',reason=str(error))
                    with permanent_output(): Presentation(sys.stderr).emit('dots setup: '+Presentation.clean(str(error)))
                    display(dict(doc,status='incomplete',stages=preparation.outcomes,
                        preparation_record=str(preparation.record),
                        message='Payload preparation stopped; configuration was not applied. Completed preparation effects remain.'),args,True)
                    phases.cancel()
                    return 1
                doc['items'] = installation.items
                doc['stages'] = preparation.outcomes
                doc['preparation_record'] = str(preparation.record) if preparation.record.exists() else None
                display(dict(doc, message='Final managed changes; completed preparation effects remain if cancelled.'), args)
                if installation.blocked: raise ValueError('resolve conflicts in the final managed plan')
        if not approve(args, 'Apply these managed changes?'):
            display(dict(doc, status='cancelled', items=[], message='Managed changes cancelled; completed preparation effects remain.'), args, True)
            phases.cancel()
            return 0
        try:
            with phases.step('Apply managed changes'):
                result = installation.apply(args.action)
        except (OSError, ValueError) as error:
            if preparation and preparation.outcomes:
                reason = installation.publication_error(error)
                try:
                    preparation.save_outcome('publication', 'failed', reason=reason)
                except (OSError, ValueError) as record_error:
                    reason += ' Could not save the preparation outcome. '+str(record_error)
                raise ValueError('Managed setup failed. Completed preparation effects remain. '+reason) from error
            raise
        with phases.step('Finalize setup'):
            with permanent_output():
                if installation.theme_notice:
                    ui = Presentation(sys.stderr)
                    if args.json:
                        ui.color = ui.icons = False
                    ui.emit(ui.paint('Vivid compatibility mode', '93'))
                    ui.detail('Detail', installation.theme_notice)
            if (args.action == 'install' and installation.shell_targets and result.get('id')
                    and (root/'lib/dots/startup.py').is_file()):
                from setup_shells import warm_startup
                warm_startup(installation)
            if (args.action == 'install' and installation.platform == 'windows'
                    and any(row.get('id') == installation.powershell_module and row['status'] != 'preserved'
                            for row in installation.items)):
                from powershell_palette import prewarm
                prewarm(root)
            if args.action == 'uninstall':
                installation.prune_empty_parents()
            incomplete = any(x['status'] == 'preserved' for x in installation.items)
            completed = {'create':'linked', 'replace-with-backup':'linked', 'restore':'restored', 'remove':'removed',
                         'prepare':'published', 'reconcile':'reconciled'}
            final_items = [dict(row, status=completed.get(row['status'], row['status'])) for row in installation.items]
            display(dict(doc, status='incomplete' if incomplete else result['status'],
                         transaction=result.get('id'), items=final_items,
                         message='Changed targets were preserved.' if incomplete else 'Completed. Recovery records and retained backups remain available.'), args, True)
            return int(incomplete)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('Interrupted; inspect dots files history before retrying.', file=sys.stderr)
        sys.exit(130)
    except (OSError, ValueError, KeyError, TypeError) as error:
        ui = Presentation(sys.stderr)
        ui.emit(ui.paint('dots setup: ' + str(error), '91'))
        sys.exit(1)
