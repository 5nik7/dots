"""Bounded counts of completed compactions observed by the Codex hook."""
from contextlib import closing
import os
import sqlite3
import stat
import time

from codex_attention import THREAD, root

MAX_THREADS = 512


def observe(payload, database):
    """One PostCompact is one completed compaction. A turn may have several."""
    thread = payload.get('session_id')
    if (os.name == 'nt' or payload.get('hook_event_name') != 'PostCompact'
            or payload.get('trigger') not in ('manual', 'auto')
            or payload.get('agent_id') is not None or payload.get('__harness', 'codex') != 'codex'
            or not isinstance(thread, str) or not THREAD.fullmatch(thread)):
        return
    with database() as db:
        db.execute('CREATE TABLE IF NOT EXISTS compactions (thread TEXT PRIMARY KEY, total INTEGER NOT NULL)')
        # Replacing the row moves it to the most recently observed end.
        db.execute('''INSERT OR REPLACE INTO compactions (thread, total)
                      VALUES (?, COALESCE((SELECT total FROM compactions WHERE thread=?), 0) + 1)''',
                   (thread, thread))
        db.execute('''DELETE FROM compactions WHERE rowid IN
                      (SELECT rowid FROM compactions ORDER BY rowid DESC LIMIT -1 OFFSET ?)''',
                   (MAX_THREADS,))


def count(thread):
    """Read a known count without creating the database, a journal or a lock file."""
    if os.name == 'nt' or not isinstance(thread, str):
        return None
    clipped = len(thread) == 32 and thread.endswith('...')
    if not THREAD.fullmatch(thread[:-3] + '0000000' if clipped else thread):
        return None
    try:
        directory = root()
        path = directory / 'events.sqlite3'
        for candidate, kind in ((directory, stat.S_ISDIR), (path, stat.S_ISREG)):
            info = candidate.lstat()
            if not kind(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                return None
        # Immutable readers do not replay journals. Skip an active writer or
        # nonstandard WAL store instead of returning an inconsistent count.
        journals = [path.with_name(path.name + suffix) for suffix in ('-journal', '-wal')]
        if info.st_nlink != 1 or any(file.exists() for file in journals):
            return None
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True, timeout=0)) as db:
            deadline = time.monotonic() + .025
            db.set_progress_handler(lambda: time.monotonic() >= deadline, 500)
            if clipped:
                # Stopped and acknowledged threads also make a prefix ambiguous.
                pattern = thread[:-3] + '*'
                rows = db.execute('''SELECT thread FROM compactions WHERE thread GLOB ?
                                     UNION SELECT thread FROM turns WHERE thread GLOB ?
                                     UNION SELECT thread FROM events WHERE thread GLOB ? LIMIT 2''',
                                  (pattern, pattern, pattern)).fetchall()
                if len(rows) != 1 or not THREAD.fullmatch(rows[0][0]):
                    return None
                thread = rows[0][0]
            row = db.execute('SELECT total FROM compactions WHERE thread=?', (thread,)).fetchone()
        after = path.lstat()
        if (after.st_ino != info.st_ino or after.st_mtime_ns != info.st_mtime_ns
                or any(file.exists() for file in journals)):
            return None
        return row[0] if row and type(row[0]) is int and row[0] > 0 else None
    except (OSError, ValueError, TypeError, sqlite3.Error):
        return None
