"""Data-only, rebuildable index for named PowerShell palettes.

Only setup and an explicit theme refresh call refresh(). The private native
controller emits a single in-memory batch and never warms a cache on a read.
"""
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

LIB = Path(__file__).resolve().parent
sys.path.insert(0, str(LIB / 'themes'))
from palette_native import ID, Themes
from pywal_scheme import cache_directory
from transactions import parents_safe, private_directory
from file_platform import check_object


def cache_path():
    home = Path(os.environ.get('HOME') or os.environ.get('USERPROFILE') or Path.home())
    base = Path(os.environ.get('XDG_CACHE_HOME') or (
        Path(os.environ.get('LOCALAPPDATA', home / 'AppData/Local')) / 'cache'
        if os.name == 'nt' else home / '.cache'))
    if not base.is_absolute():
        raise ValueError('cache root must be absolute')
    return base / 'dots/powershell/palettes-v1.json'


def stamp(path):
    """Match System.IO.File.GetLastWriteTimeUtc(path).Ticks without rounding."""
    try:
        # Windows reports the reparse entry, Unix the dereferenced file.
        # Theme data readers reject symlink files, and canonical palettes
        # are watched directly even when a legacy name points at them.
        info = path.lstat() if os.name == 'nt' else path.stat()
        return info.st_mtime_ns // 100 + 621355968000000000
    except (FileNotFoundError, NotADirectoryError):
        return 504911232000000000  # .NET's missing-file sentinel (1601 UTC).


def encode(data):
    return json.dumps(data, ensure_ascii=True, separators=(',', ':'))


def index(root):
    source = Themes(checkout=root)
    root = source.checkout
    wal = cache_directory(os.environ, Path.home())
    roots = {'w': wal, 'b': source.root, 'u': source.user, 'c': root}
    common = {'b': stamp(source.root), 'u': stamp(source.user)}
    # Adding the first colors.toml inside an existing directory does not
    # change its parent. Only ID listing and misses need these extra probes.
    catalog = {key + '/' + path.name: stamp(path)
               for key in ('b', 'u') for path in sorted(roots[key].glob('*'))
               if ID.fullmatch(path.name) and path.is_dir() and not path.is_symlink()}
    for name in ('powershell_palette.py', 'themes/palette_native.py', 'themes/pywal_scheme.py'):
        common['c/lib/dots/' + name] = stamp(root / 'lib/dots' / name)
    entries = {}
    for identity in source.ids():
        inputs = {}

        def observe(path):
            for key, base in roots.items():
                if path.is_relative_to(base):
                    label = key + '/' + path.relative_to(base).as_posix()
                    if label not in inputs:
                        inputs[label] = stamp(path)
                    return
            raise ValueError('palette input outside theme roots')

        try:
            # Keep nested JSON opaque until a caller asks for this palette.
            document = source.load(identity, observe=observe)
            entries[identity] = dict(inputs=inputs, data=encode(document))
        except (ValueError, OSError, KeyError, TypeError, RecursionError) as error:
            # Missing dynamic data or one malformed user theme must not take
            # down unrelated palettes. Do not serialize untrusted error text.
            reason = 'Invalid or unavailable theme data'
            if str(error).startswith('duplicate bundled and user theme:'):
                reason = 'Duplicate bundled and user theme'
            elif identity == 'pywal16-current':
                reason = 'Missing or invalid Pywal colors.json'
            entries[identity] = dict(inputs=inputs, error=reason)
    return dict(schema=1, roots={k: str(v) for k, v in roots.items()},
                inputs=common, catalog=catalog, entries=entries)


def refresh(root):
    """Atomically publish one disposable cache file, keeping unchanged bytes."""
    target = cache_path()
    data = (encode(index(root)) + '\n').encode('ascii')
    if len(data) > 16 * 1024 * 1024:
        raise ValueError('PowerShell palette cache is too large')
    parents_safe(target)
    private_directory(target.parent)
    if os.path.lexists(target):
        check_object(target)
        if not stat.S_ISREG(target.lstat().st_mode):
            raise ValueError('expected a regular PowerShell palette cache')
        if target.stat().st_size == len(data) and target.read_bytes() == data:
            return target
    fd, name = tempfile.mkstemp(prefix='.palettes-', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, target)
    finally:
        Path(name).unlink(missing_ok=True)
    return target


def prewarm(root):
    """An optional index failure must never turn a completed apply into a failure."""
    try:
        refresh(root)
    except (OSError, ValueError):
        print('dots: PowerShell palette cache unavailable. Named themes will resolve on demand.',
              file=sys.stderr)
        return False
    return True


if __name__ == '__main__':
    if sys.argv[1:] != ['index']:
        raise ValueError('expected PowerShell palette index request')
    print(encode(index(os.environ.get('DOTS') or LIB.parents[1])))
