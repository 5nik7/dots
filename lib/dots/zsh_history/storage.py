"""Guard the single Zsh history target and its private Store transactions."""
from contextlib import contextmanager
from dataclasses import dataclass, field
import hashlib
import os
from pathlib import Path
import re
import stat

from files import catalog  # Set up the shared Files controller import path.
from file_platform import lock, open_nofollow, state_root
from transactions import Store, digest, parents_safe, exists
from .records import analyze


PENDING = {'preparing', 'applying', 'rolling-back', 'recovery-required'}
LOCK_MARKER = b'dots-zsh-history-v1\n'


def private_file(path):
    parents_safe(path)
    st = path.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or
            st.st_nlink != 1 or stat.S_IMODE(st.st_mode) != 0o600):
        raise ValueError('Expected a private, user-owned regular file (0600, one link)')
    return st


def identity(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


@dataclass(frozen=True)
class Snapshot:
    signature: tuple
    data: bytes = field(repr=False)


def snapshot(path):
    before = identity(private_file(path))
    with os.fdopen(open_nofollow(path, os.O_RDONLY | os.O_NONBLOCK), 'rb') as handle:
        if identity(os.fstat(handle.fileno())) != before:
            raise ValueError('History changed before reading')
        data = handle.read()
    if identity(private_file(path)) != before or len(data) != before[2]:
        raise ValueError('History changed during inspection')
    return Snapshot(before, data)


@contextmanager
def history_lock(path):
    """Cooperate with Zsh's default .LOCK protocol. Never remove someone else's lock."""
    name = path.with_name(path.name + '.LOCK')
    try:
        fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
        new = True
    except FileExistsError:
        # An interrupted Dots process may have left our marker behind.
        if name.is_symlink() or not name.is_file():
            raise ValueError('Zsh history is busy')
        private_file(name)
        fd = open_nofollow(name, os.O_RDWR | os.O_NONBLOCK)
        new = False
    with os.fdopen(fd, 'r+b', buffering=0) as handle:
        try:
            lock(handle)
        except OSError:
            raise ValueError('Zsh history is busy') from None
        if new:
            handle.write(LOCK_MARKER)
        elif handle.read(len(LOCK_MARKER)+1) != LOCK_MARKER:
            raise ValueError('Zsh history is busy')

        def owned():
            return exists(name) and os.path.samestat(name.lstat(), os.fstat(fd))

        def verify():
            if not owned():
                raise ValueError('Zsh history lock was lost')
            # Zsh can remove an old lock after ten seconds.
            os.utime(fd, None)

        try:
            verify()
            yield verify
        finally:
            if owned():
                name.unlink()


class HistoryStore(Store):
    recovery_command = 'dots zsh history recover'
    private_records = True

    def __init__(self):
        super().__init__(state_root() / 'zsh-history')
        self.path = Path.home() / '.zsh_history'
        if not self.path.is_absolute() or '..' in self.path.parts or '..' in self.state.parts:
            raise ValueError('Expected absolute home and state paths without traversal')
        self._verify_lock = None
        self._check_state()

    def _check_state(self):
        for directory in (self.state, self.root.parent, self.root, self.backups):
            parents_safe(directory / 'entry')
            if directory.exists():
                st = directory.stat()
                if st.st_uid != os.getuid() or st.st_mode & 0o077:
                    raise ValueError('Zsh history state must be private to its owner')
        path = self.root.parent / '.lock'
        if exists(path):
            private_file(path)

    def load(self, key):
        if not re.fullmatch('[0-9a-f]{32}', key):
            raise ValueError('Expected a full 32-character history transaction ID')
        private_file(self.root / key / 'journal.json')
        doc = super().load(key)
        ops = doc['operations']
        if (doc['id'] != key or doc['action'] not in ('clean', 'undo') or doc['catalogs']
                or doc['created_parents'] or not doc['retain_backup']
                or doc['status'] not in PENDING | {'complete', 'rolled-back'}
                or len(ops) != 1 and not (not ops and doc['status'] in PENDING | {'rolled-back'})):
            raise ValueError('Invalid history transaction')
        for op in ops:
            if (op.get('private') is not True or op['path'] != str(self.path)
                    or op['old'] != str(self.path) + '.dots-' + key
                    or op['temp'] != str(self.path) + '.dots-new-' + key
                    or set(op) - {'private', 'path', 'before', 'after', 'phase', 'size', 'sha256',
                                  'old', 'temp', 'published_file'}
                    or not isinstance(op['size'], int) or op['size'] < 0 or not op['before']):
                raise ValueError('Wrong history transaction target or operation')
        return doc

    def transactions(self):
        self._check_state()
        rows = []
        for journal in self._journal_paths():
            doc = self.load(journal.parent.name)
            if doc['status'] != 'rolled-back':
                rows.append({key: doc[key] for key in ('id', 'action', 'status', 'created')})
        return sorted(rows, key=lambda row: row['created'], reverse=True)

    def undo_bytes(self, key, current):
        doc = self.load(key)
        if doc['status'] != 'complete':
            raise ValueError('Only completed history transactions can be undone')
        op = doc['operations'][0]
        original = self.payload(key, 0, 'before', op)
        backup = snapshot(original)
        if digest(original) != op['before'] or identity(private_file(original)) != backup.signature:
            raise ValueError('History backup failed verification')
        size = op['size']
        # An empty publication has no prefix to distinguish an append from
        # a replacement. The same issue arises after undoing a repeated command.
        if (len(current.data) < size
                or (len(current.data) > size and list(current.signature[:2]) != op['published_file'])
                or hashlib.sha256(current.data[:size]).hexdigest() != op['sha256']):
            raise ValueError('History changed beyond verified appends, refusing undo')
        suffix = current.data[size:]
        analyze(suffix)
        return backup.data + suffix, len(suffix)

    @contextmanager
    def writing(self, current):
        self._check_state()
        old_mask = os.umask(0o077)
        try:
            with history_lock(self.path) as verify:
                if snapshot(self.path) != current:
                    raise ValueError('Zsh history changed after review, please review again')
                self._verify_lock = verify
                self._signature = current.signature
                yield
        finally:
            self._verify_lock = None
            os.umask(old_mask)

    def replace_private(self, entry, expected):
        if self._verify_lock is None:
            raise ValueError('Zsh history lock required')
        self._verify_lock()
        st = private_file(self.path)
        if expected == entry['before'] and identity(st) != self._signature:
            raise ValueError('Zsh history changed before publication')
        temp = private_file(Path(entry['temp']))
        if expected == entry['before'] and [temp.st_dev, temp.st_ino] != entry['published_file']:
            raise ValueError('History staging file was replaced')
        super().replace_private(entry, expected)

    def publish(self, action, current, data):
        if current.data == data:
            return None
        with self.writing(current):
            return self.apply(action, [{'path': str(self.path), 'private_bytes': data}],
                              {str(self.path): digest(self.path)}, retain=True)['id']

    def recover_reviewed(self, key, current, reviewed):
        with self.writing(current):
            doc = self.load(key)
            if doc != reviewed or doc['status'] not in PENDING:
                raise ValueError('Recovery transaction changed or already finished')
            for entry in doc['operations']:
                for path in (self.payload(key, 0, 'before', entry), self.payload(key, 0, 'after', entry),
                             Path(entry['temp'])):
                    if exists(path):
                        private_file(path)
                if exists(entry['old']):
                    raise ValueError('Unexpected history recovery sibling')
            self.recover(key)
