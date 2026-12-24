"""Journaled, bounded native object replacement for dots files.

No automatic force, pruning, or live-root defaults in this engine. Callers supply
validated paths. Recovery payloads are independent of optional retained backups.
"""
import contextlib
from datetime import datetime, timezone
import hashlib
import json
import os
import sys
from pathlib import Path
import shutil
import stat
import uuid

from catalog import MAX_CATALOG_BYTES, atomic_json, read_json
from file_platform import (sync_dir, lock, open_nofollow, check_object, copy_file, publish_new_file,
                           prepare_text, native_staging_suffix, WINDOWS_EXECUTABLE_SUFFIXES)


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from progress import tracked, report, sequence


class DestinationOccupied(ValueError):
    """A create-only transaction lost its destination name."""


def registry_changes(operation, state):
    """Pair a journaled registry value with its bounded native adapter."""
    if 'font_registry' in operation:
        import font_registry
        spec = operation['font_registry']
        if isinstance(spec,dict) and spec.get('scope') == 'system' and Path(state) != font_registry.machine_state():
            raise ValueError('machine font registrations require the machine transaction store')
        yield 'font_registry', spec, font_registry
    if 'console_face' in operation:
        import console_font_registry
        yield 'console_face', operation['console_face'], console_font_registry


def exists(path):
    return os.path.lexists(path)


def private_directory(path, mode=0o700):
    """Create state directories durably without widening existing permissions."""
    path = Path(path)
    parents_safe(path / 'placeholder')
    missing = []
    for parent in (path, *path.parents):
        if parent.exists():
            break
        missing.append(parent)
    for parent in reversed(missing):
        try:
            parent.mkdir(mode=mode)
        except FileExistsError:
            parents_safe(parent / 'placeholder')
        sync_dir(parent.parent)


def parents_safe(path):
    for parent in Path(path).parents:
        check_object(parent)
        if parent.is_symlink():
            raise ValueError(f"symlinked parent requires manual review: {parent}")
        if exists(parent) and not parent.is_dir():
            raise ValueError(f"parent is not a directory: {parent}")


def digest(path):
    """Hash object identity/content, without following symlinks or special files."""
    path = Path(path)
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    h = hashlib.sha256()
    def visit(p, rel):
        check_object(p)
        st = p.lstat()
        h.update(os.fsencode(rel) + b'\0' + str(stat.S_IMODE(st.st_mode)).encode() + b'\0')
        if stat.S_ISLNK(st.st_mode):
            h.update(b'L' + os.fsencode(os.readlink(p)))
        elif stat.S_ISREG(st.st_mode):
            h.update(b'F')
            fd = open_nofollow(p, os.O_RDONLY)
            with os.fdopen(fd, 'rb') as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raise ValueError('source type changed')
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(block)
        elif stat.S_ISDIR(st.st_mode):
            h.update(b'D')
            for child in sorted(p.iterdir()):
                visit(child, rel + '/' + child.name)
        else:
            raise ValueError(f"unsupported special file: {p}")
        h.update(b'\0')
    visit(path, '.')
    return h.hexdigest()


def copy_object(source, dest):
    source, dest = Path(source), Path(dest)
    before = digest(source)
    if before is None:
        raise ValueError('copy source disappeared')
    if exists(dest):
        raise ValueError('copy destination already exists')
    if source.is_symlink():
        dest.symlink_to(os.readlink(source), target_is_directory=source.is_dir() or bool(getattr(source.lstat(), 'st_file_attributes', 0) & 0x10))
    elif source.is_dir():
        shutil.copytree(source, dest, symlinks=True, copy_function=copy_file)
    else:
        copy_file(source, dest)
    if digest(dest) != before or digest(source) != before:
        raise ValueError('copy verification failed or source changed')
    sync_directories(dest)


def sync_directories(path):
    # File payloads were already flushed through the writable copy handle.
    if path.is_symlink():
        return
    if path.is_dir():
        for child in path.iterdir():
            sync_directories(child)
        sync_dir(path)


def discard(path):
    if not exists(path):
        return
    if Path(path).is_dir() and not Path(path).is_symlink():
        def readonly_retry(function, name, error):
            item = Path(name)
            check_object(item)
            info = item.lstat()
            if (not isinstance(error[1], PermissionError) or not stat.S_ISREG(info.st_mode)
                    or item.is_symlink() or not getattr(info, 'st_file_attributes', 0) & 1):
                raise error[1]
            # Only an already-authorized discarded object is changed here;
            # retained recovery copies keep the original read-only attribute.
            os.chmod(item, info.st_mode | stat.S_IWRITE)
            function(name)
        shutil.rmtree(path, onerror=readonly_retry if os.name == 'nt' else None)
    else:
        Path(path).unlink()


class Store:
    recovery_command = 'dots files recover'
    private_records = False

    def __init__(self, state, observer=None, *, directory_mode=0o700):
        self.state = Path(state)
        self.directory_mode = directory_mode
        self.root = self.state / 'files' / 'transactions'
        self.backups = self.state / 'backups'
        self.observer = observer

    def notify(self, label, source=None, target=None, **details):
        if self.observer is not None:
            try:
                self.observer(label, source, target, **details)
            except Exception:
                # Observers are optional; they cannot change transaction outcomes.
                pass

    @staticmethod
    def _read_record(path):
        # Store-owned journals and backup manifests can include complete operation
        # lists and older inline snapshots larger than the Files catalog limit.
        return read_json(path, max_bytes=None)

    def backup_records(self):
        return [self._read_record(path) for path in sorted(self.backups.glob('*.json'))]

    def load_backup(self, identity):
        if not identity or len(identity) != 32 or any(c not in '0123456789abcdef' for c in identity):
            raise ValueError('invalid backup ID')
        return self._read_record(self.backups / (identity + '.json'))

    def _journal_paths(self):
        return self.root.glob('*/journal.json')

    @tracked('Reading transaction history')
    def records(self):
        return sorted((self._read_record(path) for path in self._journal_paths()),
                      key=lambda row: row.get('created', row['id']))

    @tracked('Checking unfinished transactions')
    def _require_finished(self):
        pending = []
        for path in self._journal_paths():
            record = self._read_record(path)
            identity = record['id']
            if record['status'] in ('applying', 'rolling-back', 'recovery-required', 'preparing'):
                pending.append((record.get('created', identity), identity, record.get('action','')))
            # Release large operation lists before decoding the next journal.
            del record
        if pending:
            _, identity, action = min(pending)
            command = self.recovery_command + ' ' + identity
            if action.startswith('fonts-system-'):
                raise ValueError(f'unfinished machine font transaction: in an Administrator PowerShell with '
                                 f'XDG_STATE_HOME set to {self.state.parent}, run {command}')
            raise ValueError('unfinished transaction: run ' + command)

    def load(self, identity):
        if not identity or any(c not in '0123456789abcdef' for c in identity) or len(identity) != 32:
            raise ValueError('invalid transaction or backup ID')
        return self._read_record(self.root / identity / 'journal.json')

    def payload(self, identity, index, phase, entry=None):
        """Resolve a journal payload, including original unsuffixed journals."""
        if phase not in ('before', 'after') or not isinstance(index, int) or index < 0:
            raise ValueError('invalid transaction payload selector')
        if not identity or any(c not in '0123456789abcdef' for c in identity) or len(identity) != 32:
            raise ValueError('invalid transaction or backup ID')
        if entry is None:
            entry = self.load(identity)['operations'][index]
        suffix = entry.get('payload_suffix', '')
        if suffix not in ('', *WINDOWS_EXECUTABLE_SUFFIXES):
            raise ValueError('invalid transaction payload suffix')
        return self.root / identity / (str(index) + '-' + phase + suffix)

    @contextlib.contextmanager
    def locked(self, catalogs=(), *, blocking=False):
        parents_safe(self.root / 'placeholder')
        private_directory(self.root, self.directory_mode)
        handles = []
        try:
            paths = [self.root.parent / '.lock'] + sorted(set(Path(p).with_suffix('.lock') for p in catalogs))
            for path in paths:
                parents_safe(path)
                fd = open_nofollow(path, os.O_RDWR | os.O_CREAT, 0o600)
                handle = os.fdopen(fd, 'a')
                handles.append(handle)
                lock(handle, blocking=blocking)
            yield
        finally:
            for handle in reversed(handles):
                handle.close()

    def save(self, doc):
        atomic_json(self.root / doc['id'] / 'journal.json', doc, private=self.private_records)

    def replace_private(self, entry, expected):
        """Publish an existing private regular file without a missing-name window."""
        path = Path(entry['path'])
        parents_safe(path)
        prepared = entry['after'] if expected == entry['before'] else entry['before']
        if digest(entry['temp']) != prepared:
            raise ValueError('private staging file changed before replacement')
        if digest(path) != expected:
            raise ValueError('private file changed before replacement')
        os.replace(entry['temp'], path)
        sync_dir(path.parent)

    @contextlib.contextmanager
    def publication_locked(self, operations, enabled=True):
        paths = {str(self.state / 'installation.json'), str(self.state / 'current/theme'),
                 str(self.state / 'themes/current'), str(self.state / 'themes/commands/current')}
        if not enabled or not any(op['path'] in paths for op in operations):
            yield
            return
        with contextlib.ExitStack() as stack:
            for path in (self.state / 'themes/commands/lock', self.state / 'themes/lock'):
                parents_safe(path)
                private_directory(path.parent)
                handle = stack.enter_context(os.fdopen(open_nofollow(path, os.O_RDWR | os.O_CREAT), 'a'))
                lock(handle)
            yield

    @tracked('Checking file operation inputs')
    def apply(self, action, operations, guards, retain=False, catalogs=(), identity=None, publication_locked=False):
        """Operations are {path, source|link|data|text|private_bytes|delete} with preview guards."""
        with sequence('File transaction', 4) as stages, contextlib.ExitStack() as progress_stack:
            if not operations:
                return {'schema': 1, 'status': 'unchanged', 'operations': []}
            identities = [os.path.normcase(os.path.abspath(op['path'])) for op in operations]
            if len(identities) != len(set(identities)):
                raise ValueError('duplicate or case-colliding operation targets')
            new_files = {op['path'] for op in operations if op.get('create_only')}
            if any('source' not in op or not Path(op['source']).is_file() or Path(op['source']).is_symlink()
                   or guards.get(op['path'], False) is not None for op in operations if op.get('create_only')):
                raise ValueError('create-only publication requires a regular file and an absent destination guard')

            def before_digest(path):
                if str(path) in new_files:
                    if exists(path):
                        raise DestinationOccupied('output already exists: ' + str(path))
                    return None
                return digest(path)

            registrations = [change for op in operations for change in registry_changes(op, self.state)]
            for _, spec, adapter in registrations:
                adapter.verify(spec)
            if len({(kind, spec['name'].casefold()) for kind, spec, _ in registrations}) != len(registrations):
                raise ValueError('duplicate registry operation targets')
            with self.publication_locked(operations, enabled=not publication_locked), self.locked(catalogs, blocking=bool(new_files)):
                self._require_finished()
                for path, expected in guards.items():
                    parents_safe(path)
                    if before_digest(path) != expected:
                        raise ValueError(f'changed after preview: {path}')
                identity = identity or uuid.uuid4().hex
                if len(identity) != 32 or any(c not in '0123456789abcdef' for c in identity):
                    raise ValueError('invalid transaction identity')
                directory = self.root / identity
                directory.mkdir(mode=self.directory_mode)
                sync_dir(self.root)
                doc = {'schema': 1, 'id': identity, 'action': action, 'status': 'preparing',
                       'created': datetime.now(timezone.utc).isoformat(), 'guards': guards,
                       'retain_backup': retain, 'catalogs': list(map(str, catalogs)), 'operations': [], 'created_parents': []}
                self.save(doc)
                try:
                    with stages.step('Prepare files') as preparation:
                        preparation.update('Preparing files', 0, len(operations))
                        for i, op in enumerate(operations):
                            path = Path(op['path'])
                            parents_safe(path)
                            before = before_digest(path)
                            if str(path) not in guards or guards[str(path)] != before:
                                raise ValueError('operation is missing a verified preview guard')
                            entry = {'path': str(path), 'before': before, 'after': None, 'phase': 'prepared',
                                     'old': str(path.with_name(path.name + '.dots-' + identity + native_staging_suffix(path))),
                                     'temp': str(path.with_name(path.name + '.dots-new-' + identity + native_staging_suffix(path)))}
                            if str(path) in new_files:
                                entry['create_only'] = True
                            if native_staging_suffix(path):
                                entry['payload_suffix'] = native_staging_suffix(path)
                            for kind, spec, _ in registry_changes(op, self.state):
                                entry[kind] = spec
                            if exists(entry['old']) or exists(entry['temp']):
                                raise ValueError('transaction sibling already exists')
                            if 'private_bytes' in op:
                                if (set(op) != {'path', 'private_bytes'} or not retain or not self.private_records
                                        or os.name != 'posix' or path.is_symlink() or not path.is_file()
                                        or stat.S_IMODE(path.stat().st_mode) != 0o600):
                                    raise ValueError('private replacement requires a retained owner-only file')
                                # Journal both payload slots before copying any sensitive bytes.
                                content = op['private_bytes']
                                entry.update(private=True, size=len(content),
                                             sha256=hashlib.sha256(content).hexdigest())
                                doc['operations'].append(entry)
                                self.save(doc)
                            if before is not None:
                                copy_object(path, self.payload(identity, i, 'before', entry))
                                if path.is_symlink():
                                    entry['before_link'] = os.readlink(path)
                                    entry['before_directory'] = path.is_dir() or bool(getattr(path.lstat(), 'st_file_attributes', 0) & 0x10)
                                elif 'data' in op:
                                    entry['before_data'] = read_json(path, (1,2,3))
                            after = self.payload(identity, i, 'after', entry)
                            if 'private_bytes' in op:
                                with os.fdopen(open_nofollow(after, os.O_WRONLY | os.O_CREAT | os.O_EXCL), 'wb') as f:
                                    f.write(content)
                                    f.flush()
                                    os.fsync(f.fileno())
                            elif 'source' in op:
                                copy_object(op['source'], after)
                            elif 'link' in op:
                                try:
                                    after.symlink_to(op['link'], target_is_directory=op.get('directory', Path(op['link']).is_dir()))
                                except OSError as error:
                                    if os.name == 'nt' and getattr(error, 'winerror', None) == 1314:
                                        raise ValueError('Windows refused symbolic-link creation. Enable link capability yourself or explicitly select a supported copy strategy; Dots will not elevate or silently copy.') from error
                                    raise
                            elif 'text' in op:
                                prepare_text(after, op['text'], path)
                            elif 'data' in op:
                                atomic_json(after, op['data'])
                                if path.exists():
                                    os.chmod(after, stat.S_IMODE(path.stat().st_mode))
                            entry['after'] = digest(after)
                            if not entry.get('private'):
                                doc['operations'].append(entry)
                            self.save(doc)
                            if before is not None:
                                self.notify('Recovery copy', path, self.payload(identity, i, 'before', entry),
                                            reason='temporary until transaction finalization')
                            preparation.update('Preparing files', i + 1, len(operations))
                    with stages.step('Verify prepared files'):
                        report('Verifying prepared files')
                        # All copies and metadata are ready before the first live replacement.
                        for path, expected in guards.items():
                            if before_digest(path) != expected:
                                raise ValueError(f'changed during preflight: {path}')
                        doc['status'] = 'applying'
                        for _, spec, adapter in registrations:
                            adapter.verify(spec)
                        self.save(doc)
                    with stages.step('Apply files') as application:
                        application.update('Applying files', 0, len(doc['operations']))
                        for i, entry in enumerate(doc['operations']):
                            path = Path(entry['path'])
                            missing = []
                            for parent in path.parents:
                                if parent.exists():
                                    break
                                missing.append(parent)
                            for parent in reversed(missing):
                                creation = {'path': str(parent), 'created': False}
                                doc['created_parents'].append(creation)
                                self.save(doc)
                                parent.mkdir(mode=0o700)
                                creation['created'] = True
                                self.save(doc)
                                sync_dir(parent.parent)
                            parents_safe(path)
                            if before_digest(path) != entry['before']:
                                raise ValueError(f'changed before replacement: {path}')
                            if entry['after'] is not None:
                                copy_object(self.payload(identity, i, 'after', entry), entry['temp'])
                            if entry.get('private'):
                                staged = os.lstat(entry['temp'])
                                entry['published_file'] = [staged.st_dev, staged.st_ino]
                            entry['phase'] = 'replacing'
                            self.save(doc)
                            if entry.get('private'):
                                self.replace_private(entry, entry['before'])
                            elif entry.get('create_only'):
                                try:
                                    publish_new_file(entry['temp'], path)
                                except FileExistsError as error:
                                    raise DestinationOccupied('output already exists: ' + str(path)) from error
                                sync_dir(path.parent)
                            else:
                                if exists(path):
                                    os.rename(path, entry['old'])
                                    sync_dir(path.parent)
                                if entry['after'] is not None:
                                    os.rename(entry['temp'], path)
                                    sync_dir(path.parent)
                            for _, spec, adapter in registry_changes(entry, self.state):
                                adapter.apply(spec)
                            entry['phase'] = 'done'
                            self.save(doc)
                            op = operations[i]
                            if entry.get('private'):
                                self.notify('Updated', path)
                            elif 'link' in op:
                                source = op['link'] if os.path.isabs(op['link']) else os.path.abspath(path.parent / op['link'])
                                if op.get('verify_link') and (digest(path) != entry['after'] or not path.exists()):
                                    raise ValueError('installed link did not resolve to its prepared source: '+str(path))
                                self.notify('Linked', source, path, target_kind='symlink')
                            elif 'source' in op:
                                self.notify('Restored' if action in ('uninstall', 'undo', 'backups-restore') else 'Copied',
                                            op['source'], path)
                            else:
                                self.notify('Removed' if entry['after'] is None else 'Updated', path,
                                            reason='metadata' if 'data' in op else '')
                            application.update('Applying files', i + 1, len(doc['operations']))
                    progress_stack.enter_context(stages.step('Finalize file transaction'))
                    report('Finalizing file transaction')
                    if retain:
                        parents_safe(self.backups / identity)
                        private_directory(self.backups, self.directory_mode)
                        atomic_json(self.backups / (identity + '.json'), {'schema': 1, 'id': identity,
                                    'transaction': identity, 'created': doc['created'], 'action': action, 'objects': [e for e in doc['operations'] if e['before'] is not None]},
                                    private=self.private_records)
                    doc['status'] = 'complete'
                    self.save(doc)
                except BaseException:
                    try:
                        self.rollback(doc)
                    except BaseException:
                        doc['status'] = 'recovery-required'
                        self.save(doc)
                    raise
                self.cleanup(doc)
                if retain:
                    for i, entry in enumerate(doc['operations']):
                        if entry['before'] is not None:
                            self.notify('Backup kept', self.payload(identity, i, 'before', entry), reason='backup ID ' + identity)
                return doc

    def cleanup(self, doc):
        # An application may still hold the renamed original open. Never discard
        # newly written data, even after the replacement itself succeeded.
        for entry in doc['operations']:
            if exists(entry['old']) and digest(entry['old']) != entry['before']:
                doc['status'] = 'recovery-required'
                self.save(doc)
                raise ValueError('retired object changed; preserve and review: ' + entry['old'])
        for entry in doc['operations']:
            for key, expected in [('old', entry['before']), ('temp', entry['after'])]:
                if exists(entry[key]) and (digest(entry[key]) == expected or (key == 'temp' and doc['status'] == 'rolled-back' and digest(entry[key]) == entry['before'])):
                    discard(entry[key])
        directory = self.root / doc['id']
        if doc['status'] in ('complete', 'rolled-back'):
            for i, entry in enumerate(doc['operations']):
                discard(self.payload(doc['id'], i, 'after', entry))
                if not doc['retain_backup'] or doc['status'] == 'rolled-back':
                    discard(self.payload(doc['id'], i, 'before', entry))
                    if entry['before'] is not None:
                        self.notify('Cleaned', self.payload(doc['id'], i, 'before', entry), reason='temporary recovery copy removed')
        if doc['status'] == 'rolled-back':
            backup = self.backups / (doc['id'] + '.json')
            if exists(backup):
                backup.unlink()

    @tracked('Rolling back files')
    def rollback(self, doc):
        with sequence('File recovery', 2, recovery=True) as phases:
            doc['status'] = 'rolling-back'
            self.save(doc)
            directory = self.root / doc['id']
            with phases.step('Restore files') as recovery:
                recovery.update('Rolling back files', 0, len(doc['operations']))
                for completed, i in enumerate(reversed(range(len(doc['operations'])))):
                    recovery.update('Rolling back files', completed, len(doc['operations']))
                    entry = doc['operations'][i]
                    path = Path(entry['path'])
                    parents_safe(path)
                    if exists(entry['old']) and digest(entry['old']) != entry['before']:
                        raise ValueError('retired object changed; manual recovery required: ' + entry['old'])
                    if entry['phase'] == 'prepared':
                        continue
                    if entry.get('create_only') and entry['phase'] == 'replacing' and exists(entry['temp']):
                        # The staging name survives a failed no-replace. Only the
                        # hard-link fallback can leave both names for our file.
                        if not exists(path) or not os.path.samestat(os.lstat(entry['temp']), os.lstat(path)):
                            continue
                    current = digest(path)
                    for _, spec, adapter in registry_changes(entry, self.state):
                        adapter.rollback(spec)
                    if current == entry['before']:
                        entry['phase'] = 'rolled-back'
                        self.save(doc)
                        continue
                    if current not in (None, entry['after']):
                        raise ValueError(f'drift blocks recovery: {path}')
                    if entry['before'] is not None:
                        payload = self.payload(doc['id'], i, 'before', entry)
                        if digest(payload) != entry['before']:
                            raise ValueError('recovery payload failed verification')
                        # Restore through a sibling, never by overwriting live contents.
                        if exists(entry['temp']):
                            if digest(entry['temp']) not in (entry['after'], entry['before']):
                                raise ValueError('changed transaction temporary file')
                            discard(entry['temp'])
                        copy_object(payload, entry['temp'])
                        if digest(entry['temp']) != entry['before']:
                            raise ValueError('recovery copy changed during verification')
                    if entry.get('private'):
                        self.replace_private(entry, current)
                    else:
                        discard(path)
                        if entry['before'] is not None:
                            os.rename(entry['temp'], path)
                        sync_dir(path.parent)
                    entry['phase'] = 'rolled-back'
                    self.save(doc)
                    self.notify('Rolled back', path, reason='original restored' if entry['before'] is not None else 'created object removed')
            with phases.step('Finalize recovery'):
                report('Finalizing file recovery')
                for parent in reversed(doc['created_parents']):
                    if not parent['created']:
                        continue
                    try:
                        Path(parent['path']).rmdir()
                    except OSError:
                        pass
                doc['status'] = 'rolled-back'
                self.save(doc)
                self.cleanup(doc)

    @tracked('Recovering files')
    def recover(self, identity):
        doc = self.load(identity)
        with self.publication_locked(doc['operations']), self.locked(doc['catalogs']):
            doc = self.load(identity)
            if doc['status'] not in ('preparing', 'applying', 'rolling-back', 'recovery-required'):
                raise ValueError('transaction does not need recovery')
            self.rollback(doc)
        return doc

    @tracked('Verifying undo inputs')
    def inverse(self, identity):
        doc = self.load(identity)
        if doc['status'] != 'complete':
            raise ValueError('only a completed transaction can be undone')
        operations, guards = [], {}
        for i in reversed(range(len(doc['operations']))):
            entry = doc['operations'][i]
            if digest(entry['path']) != entry['after']:
                raise ValueError('drift blocks undo: ' + entry['path'])
            op = {'path': entry['path']}
            for kind, spec, adapter in registry_changes(entry, self.state):
                inverse = dict(spec, before=spec['after'], after=spec['before'])
                adapter.verify(inverse)
                op[kind] = inverse
            if entry['before'] is not None:
                source = self.payload(identity, i, 'before', entry)
                if 'before_link' in entry:
                    op['link'] = entry['before_link']
                    op['directory'] = entry.get('before_directory', Path(entry['before_link']).is_dir())
                # A legacy JSON write could grow past the catalog read limit.
                # Replaying another data operation would fail on that new file.
                elif 'before_data' in entry and not (
                        doc.get('retain_backup') and Path(entry['path']).lstat().st_size > MAX_CATALOG_BYTES):
                    op['data'] = entry['before_data']
                elif exists(source):
                    if digest(source) != entry['before']:
                        raise ValueError('undo payload failed verification')
                    op['source'] = str(source)
                    guards[str(source)] = entry['before']
                else:
                    reusable = next((path for path, expected in doc.get('guards', {}).items()
                                     if expected == entry['before'] and digest(path) == expected), None)
                    if not reusable:
                        reusable = next((e['path'] for e in doc['operations']
                                         if e['after'] == entry['before'] and digest(e['path']) == entry['before']), None)
                    if not reusable:
                        raise ValueError('original content unavailable; no retained backup')
                    op['source'] = reusable
                    guards[reusable] = entry['before']
            else:
                op['delete'] = True
            operations.append(op)
            guards[entry['path']] = entry['after']
        if doc.get('action') == 'profile-create':
            from profile_overrides import guard_removal
            guard_removal(operations, guards, self.state)
        return operations, guards, doc['catalogs']
