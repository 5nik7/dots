"""Private Codex projections. Ordinary goal reads never open this database."""
from contextlib import contextmanager, closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

from todo_core import state_root, parents_safe, open_nofollow
from transactions import private_directory
from file_platform import lock

THREAD = re.compile(r'[a-zA-Z0-9_-]{1,128}')
SENSITIVE = re.compile(
    r'(?i)(?:-----BEGIN [\w ]*PRIVATE KEY|(?:authorization\s*:\s*(?:bearer|basic)|bearer)\s+\S{8,}'
    r'|(?:password|api[_-]?key|access[_-]?token|client[_-]?secret)\s*[:=]\s*["\x27]?[^\s,}]{6,}'
    r'|(?:sk-|gh[pousr]_|github_pat_)[\w-]{16,}|https?://[^ /\n]+:[^ /\n]+@)')


def safe_text(value):
    if not isinstance(value, str) or '\x00' in value or SENSITIVE.search(value):
        raise ValueError('Unsafe text or possible credentials in Todo synchronization data')
    return value


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def directory():
    return state_root() / 'todo' / 'sync'


def _verify(path, folder=False):
    s = path.lstat()
    valid = stat.S_ISDIR(s.st_mode) if folder else stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    if not valid or (os.name != 'nt' and (s.st_uid != os.getuid() or s.st_mode & 0o077)):
        raise ValueError('Unsafe private Todo sync state')


@contextmanager
def _database(root, write):
    if os.name == 'nt':
        from codex_attention_native import Windows
        with Windows().runtime(root, create=write) as db:
            yield db
        return
    path = root / 'events.sqlite3'
    parents_safe(path)
    if write:
        private_directory(root)
    if not root.exists():
        yield None
        return
    _verify(root, True)
    for suffix in ('', '-journal', '-wal', '-shm'):
        candidate = Path(str(path) + suffix)
        if os.path.lexists(candidate):
            _verify(candidate)
            if suffix in ('-wal', '-shm'):
                raise ValueError('Unexpected SQLite sidecar in Todo sync state')
    if write:
        os.close(open_nofollow(path, os.O_RDWR | os.O_CREAT))
    yield path if path.exists() else None


@contextmanager
def exclusive(key):
    """Short private writer lock, independent of the goal document journal."""
    path = directory() / (fingerprint(key) + '.lock')
    parents_safe(path)
    if os.name == 'nt':
        from codex_attention_native import Windows
        with Windows().runtime(path.parent, create=True):
            pass  # Create the protected parent before the first lock file.
    else:
        private_directory(path.parent)
    _verify(path.parent, True)
    if os.path.lexists(path):
        _verify(path)
    with os.fdopen(open_nofollow(path, os.O_RDWR | os.O_CREAT), 'r+b') as stream:
        if not os.fstat(stream.fileno()).st_size:
            stream.write(b'0')
            stream.flush()
        try:
            lock(stream)
        except OSError:
            raise ValueError('Todo sync is busy, retry shortly') from None
        yield


def home():
    return str(Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex').expanduser().resolve())


@contextmanager
def opened(backend=None, *, write=False, timeout=2):
    if write and not backend:
        raise ValueError('A verified Codex backend is required')
    try:
        with _database(directory(), write) as path:
            if path is None:
                yield Index(None, backend)
                return
            # DELETE mode uses normal read locks without creating WAL/SHM on reads.
            uri = path.as_uri() + ('?mode=rwc' if write else '?mode=ro')
            with closing(sqlite3.connect(uri, uri=True, timeout=timeout, isolation_level=None)) as db:
                db.execute('PRAGMA trusted_schema=OFF')
                if db.execute('PRAGMA journal_mode').fetchone()[0] != 'delete':
                    raise ValueError('Unexpected journal mode in Todo sync state')
                version = db.execute('PRAGMA user_version').fetchone()[0]
                if version == 0 and write:
                    db.executescript('''
                        BEGIN IMMEDIATE;
                        CREATE TABLE IF NOT EXISTS records (
                            backend TEXT, kind TEXT, key TEXT, data TEXT,
                            PRIMARY KEY(backend,kind,key));
                        CREATE TABLE IF NOT EXISTS plans (
                            backend TEXT, thread TEXT, turn TEXT, item TEXT, text TEXT,
                            UNIQUE(backend,thread,turn,item));
                        PRAGMA user_version=1;
                        COMMIT;''')
                elif version != 1:
                    raise ValueError('Unsupported Todo sync index version')
                if write:
                    Index(db, '').put('current', home(), dict(backend=backend))
                else:
                    db.execute('BEGIN')
                    if backend is None:
                        backend = (Index(db, '').get('current', home()) or {}).get('backend')
                yield Index(db, backend)
    except sqlite3.Error:
        raise ValueError('Cannot access private Todo sync index, check permissions and retry') from None


class Index:
    def __init__(self, db, backend):
        self.db, self.backend = db, backend

    def get(self, kind, key):
        if self.db is None:
            return None
        row = self.db.execute('SELECT data FROM records WHERE backend=? AND kind=? AND key=?',
                              (self.backend, kind, key)).fetchone()
        return json.loads(row[0]) if row else None

    def rows(self, kind):
        if self.db is None:
            return []
        return [(key, json.loads(data)) for key, data in self.db.execute(
            'SELECT key,data FROM records WHERE backend=? AND kind=?', (self.backend, kind))]

    def keys(self, kind):
        if self.db is None:
            return set()
        return {key for key, in self.db.execute(
            'SELECT key FROM records WHERE backend=? AND kind=?', (self.backend, kind))}

    def put(self, kind, key, value):
        if kind == 'task':
            if not THREAD.fullmatch(key) or key != value['id']:
                raise ValueError('Invalid Codex thread')
            if SENSITIVE.search(value.get('title') or ''):
                value = dict(value, title='', title_hidden=True)
            if SENSITIVE.search((value.get('goal') or {}).get('objective', '')):
                value = dict(value, goal=None, goal_available=False)
        self.db.execute('''INSERT INTO records VALUES(?,?,?,?) ON CONFLICT(backend,kind,key)
            DO UPDATE SET data=excluded.data WHERE data<>excluded.data''',
            (self.backend, kind, key, json.dumps(value, sort_keys=True)))

    def delete(self, kind, key):
        self.db.execute('DELETE FROM records WHERE backend=? AND kind=? AND key=?',
                        (self.backend, kind, key))

    def plan(self, thread, turn, item, text):
        if not THREAD.fullmatch(thread) or not text or len(text) > 1024 * 1024 or SENSITIVE.search(text):
            return False
        return bool(self.db.execute('INSERT OR IGNORE INTO plans VALUES(?,?,?,?,?)',
                    (self.backend, thread, turn, item, safe_text(text))).rowcount)

    def plans(self, thread):
        if self.db is None:
            return []
        return [dict(revision=str(row), turn=turn, item=item, text=text)
                for row, turn, item, text in self.db.execute(
                    'SELECT rowid,turn,item,text FROM plans WHERE backend=? AND thread=? ORDER BY rowid',
                    (self.backend, thread))]

    def steps(self, thread, turn, steps):
        if not THREAD.fullmatch(thread) or not THREAD.fullmatch(turn) or len(steps) > 256:
            return
        if any(not isinstance(s, dict) or not isinstance(s.get('step'), str) or
               len(s['step']) > 4096 or SENSITIVE.search(s['step']) or
               s.get('status') not in ('pending', 'inProgress', 'completed') for s in steps):
            return
        previous = self.get('steps', thread)
        if previous and previous['turn'] > turn and re.fullmatch('[0-9a-f-]{36}', turn):
            return
        snapshot = [dict(step=safe_text(s['step']), status=s['status']) for s in steps]
        if previous and previous['turn'] == turn and previous['steps'] == snapshot:
            return
        self.put('steps', thread, dict(turn=turn, steps=snapshot, updated=int(time.time())))


def cached_threads(selected):
    with opened() as index:
        return [key for key, task in index.rows('task')
                if task.get('scope') == selected and task.get('available', True)
                and not task.get('archived') and not task.get('parent')]
