"""Read a rendered Pywal colorscheme as literal data."""
import json
import math
import os
from pathlib import Path
import re
import stat

from file_platform import open_nofollow
from transactions import parents_safe

FIELDS = {'special': ('background', 'foreground', 'cursor'),
          'colors': tuple(f'color{i}' for i in range(16))}
HEX = re.compile(r'#[0-9a-fA-F]{6}')


def cache_directory(env, home):
    wal_home = Path(env.get('HOME') or env.get('USERPROFILE') or home)
    if env.get('PYWAL_CACHE_DIR'):
        directory = Path(env['PYWAL_CACHE_DIR'])
    else:
        directory = Path(env.get('XDG_CACHE_HOME') or wal_home / '.cache') / 'wal'
    # The plugin runs Wal with the user's home as its working directory.
    return wal_home / directory


def scheme_colors(doc):
    """Return the 19 shared colors from a scheme or Wal's exported colors.json."""
    if not isinstance(doc, dict) or 'color' in doc:
        # Wal interprets a top-level 'color' as a different (terminal.sexy) schema.
        raise ValueError('pywal.json must use the Pywal special/colors format')
    colors = {}
    for group, keys in FIELDS.items():
        section = doc.get(group)
        if not isinstance(section, dict) or set(section) != set(keys):
            raise ValueError(f'pywal.json has invalid or missing {group} fields')
        for key in keys:
            value = section[key]
            if not isinstance(value, str) or not HEX.fullmatch(value):
                raise ValueError(f'pywal.json {key} must be a #RRGGBB color')
            colors[key] = value
    return colors


def read_scheme(path):
    parents_safe(path)
    fd = open_nofollow(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0))
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('pywal.json must be a regular file')
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError('pywal.json exceeds 64 KiB')

    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError('pywal.json contains a duplicate field')
        return fields

    try:
        doc = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError('pywal.json must be valid UTF-8 JSON') from error
    scheme_colors(doc)
    for key in ('wallpaper', 'checksum'):
        if key in doc and not isinstance(doc[key], str):
            raise ValueError(f'pywal.json {key} must be a string')
    if 'alpha' in doc:
        # Pywal exports alpha as a numeric string and formats it into templates.
        try:
            valid = isinstance(doc['alpha'], str) and math.isfinite(float(doc['alpha']))
        except ValueError:
            valid = False
        if not valid:
            raise ValueError('pywal.json alpha must be a numeric string')
    return doc
