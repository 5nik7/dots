"""Associate a wrapped tmux client with the original Termux tab while both are live."""
import json
import os
from pathlib import Path
import re
import stat
import tempfile


def _record(pid):
    cache = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache')
    return cache / 'dots' / 'tmux' / 'agent-clients' / f'{int(pid)}.json'


def _process(pid, tty):
    proc = Path('/proc') / str(int(pid))
    if (not re.fullmatch(r'/dev/pts/[0-9]+', tty) or proc.stat().st_uid != os.getuid()
            or not (proc / 'fd/0').samefile(tty)):
        raise ValueError('invalid terminal identity')
    return [int(pid), tty, int((proc / 'stat').read_bytes().rsplit(b')', 1)[1].split()[19])]


def _identity(socket, pid, tty, owner, original):
    info = Path(socket).stat()
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
        raise ValueError('invalid tmux socket')
    return dict(socket=[socket, info.st_dev, info.st_ino],
                client=_process(pid, tty), owner=_process(owner, original))


def register(socket, pid, tty):
    """The launcher keeps the outer terminal open throughout the attachment."""
    record = _record(pid)
    record.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = record.parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('invalid client identity directory')
    value = _identity(socket, pid, tty, os.getpid(), os.ttyname(0))
    with tempfile.NamedTemporaryFile(dir=record.parent, mode='w', delete=False) as f:
        json.dump(value, f)
    try:
        os.replace(f.name, record)
    finally:
        Path(f.name).unlink(missing_ok=True)
    return record


def original_tty(socket, pid, tty, *, verify=None):
    """Fail closed on socket, process, terminal or ownership changes."""
    try:
        record = _record(pid)
        info = record.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077 or info.st_size > 1024):
            return ''
        data = json.loads(record.read_bytes())
        owner, original, _ = data['owner']
        if data == _identity(socket, pid, tty, owner, original) and (verify is None or verify(owner, original)):
            return original
    except (OSError, ValueError, TypeError, IndexError, KeyError, RecursionError):
        pass
    return ''
