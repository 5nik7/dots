"""Native Git widget. The server controller reads state, only workers call Git."""

import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / 'lib/dots/git'))
from mux import Unavailable, check_environment, locate, snapshot
from mux_tree import relatives
from mux_view import cells, options, published, render
from widget_cache import Cache, age, read

del sys.path[:2]

ERRORS = (OSError, ValueError, RuntimeError, Unavailable, KeyError, TypeError, AttributeError, IndexError)
UNKNOWN = ' ?'


def identity(root, gitdir, opts):
    """One key for subdirectories of a worktree, distinct across linked worktrees."""

    def stamp(path):
        info = path.stat()
        return info.st_dev, info.st_ino

    return [
        str(root),
        stamp(root),
        str(gitdir),
        stamp(gitdir),
        read(gitdir / 'HEAD', 4096).hex(),
        {
            k: opts[k]
            for k in (
                'scope',
                'depth',
                'max_repositories',
                'host_enabled',
                'active',
                'parent',
                'child',
                'overrides',
                'timeout_ms',
                'refresh_seconds',
                'relatives_seconds',
            )
        },
    ]


def worker(token, kind, directory):
    check_environment()
    opts = options(published())
    root, gitdir = locate(directory)
    key = identity(root, gitdir, opts)
    active = kind == 'mux-active'
    interval = opts['refresh_seconds' if active else 'relatives_seconds']

    def produce(old):
        try:
            if active:
                data = snapshot(root, opts, active_only=True)
                current = data['repositories'][0]
                if current.get('host_unavailable') and age(old.get('host_time')) <= opts['max_stale_seconds']:
                    current['host'] = old['repositories'][0].get('host')
                    data['host_time'] = old['host_time']
                elif not current.get('host_unavailable'):
                    data['host_time'] = time.time()
            else:
                # The ancestor walk only needs the active identity and HEAD.
                row = Cache('mux-active', key).read()['value']['repositories'][0]
                data = dict(repositories=[dict(row)], links=[], complete=True)
                relatives(data, root, time.monotonic() + opts['timeout_ms'] / 1000, opts)
            if identity(*locate(root), opts) != key:
                raise ValueError('worktree changed')
            return data, interval
        except ERRORS as exc:
            raise ValueError('Git unavailable') from exc

    Cache(kind, key).work(token, produce, interval, retry=interval)


def request(kind, root, key, opts):
    cache = Cache(kind, key)
    row = cache.read()

    # Reserve from launch time so worker duration does not add an extra poll.
    def due(record):
        return time.time() >= record.get('next_at', 0) or (
            record.get('lease', 0) == 0
            and record.get('requested', 0)
            and time.time()
            >= record['requested'] + opts['refresh_seconds' if kind == 'mux-active' else 'relatives_seconds']
        )

    if due(row) and time.time() >= row.get('lease', 0):
        cache.schedule(__file__, [kind, str(root)], timeout=opts['timeout_ms'] / 1000, due=due)
    return row


def observe(path, opts):
    """Return None only for a confirmed non-worktree."""
    try:
        found = locate(path)
        if not found:
            return None
        root, gitdir = found
        key = identity(root, gitdir, opts)
        active = request('mux-active', root, key, opts)
        if age(active.get('updated')) > opts['max_stale_seconds']:
            return {}
        result = active['value']
        row = result['repositories'][0]
        if row['path'] != str(root):
            return {}
        result['stale'] = active.get('failed', False)
        if (opts['depth'] and opts['scope'] != 'current') or opts['overrides']:
            tree = request('mux-tree', root, key, opts)
            if age(tree.get('updated')) <= opts['max_stale_seconds']:
                data = tree['value']
                base, *related = data['repositories']
                if base['path'] == row['path'] and base['oid'] == row['oid']:
                    for k in ('project', 'relative_path', 'link', 'pointer_changed'):
                        if k in base:
                            row[k] = base[k]
                    result['repositories'].extend(related)
                    result['complete'] = data['complete'] and not tree.get('failed')
                    return result
            result['complete'] = False
            result['repositories'].append(dict(role='child', availability='pending'))
        return result
    except ERRORS:
        return {}


def line(data, opts, width=None, plain=False, *, section='widget', related=True):
    if data is None:
        return ''
    try:
        if data:
            return render(data, opts, width, plain, section=section, related=related)
    except ERRORS:
        pass
    return UNKNOWN[:width] if section != 'status' else ''


def separate(mode, owned, length, budget, consecutive):
    if mode != 'auto':
        return mode == 'row', 0
    if not owned:
        return length > budget, 0
    # A close fit gets one more poll to settle. Never leave a permanently
    # empty row when the branch and all metrics just fit.
    stable = consecutive + 1 if length <= budget else 0
    return stable < (2 if length + 4 <= budget else 3), stable


class Display:
    """tmux height is per session. Content and display budgets are per client."""

    def __init__(self):
        self.frames = {}
        self.fits = {}

    def place(self, session, clients, data, opts, mode, owned):
        natural = cells(line(data, opts, plain=True, related=False))
        budget = min((c[2] for c in clients), default=0)
        separate_row, self.fits[session] = separate(mode, owned, natural, budget, self.fits.get(session, 0))
        if not natural or not clients:
            separate_row = False
            self.fits.pop(session, None)
        return separate_row

    def render(self, session, clients, data, opts, separate_row, padding, mode='auto'):
        old = self.frames.get(session, {})
        values = {'@dots-native-git': '', '@dots-native-extra': ''}
        split = separate_row and mode == 'auto'
        if split:
            branch = cells(line(data, opts, plain=True, section='identity'))
            natural = cells(line(data, opts, plain=True, related=False))
        for pid, width, space in clients if data is not None else []:
            available = max(1, width - padding)
            inline = extra = ''
            if not separate_row or (split and natural <= space):
                inline = line(data, opts, max(1, space))
            elif split and 0 < branch <= space:
                inline = line(data, opts, section='identity')
                extra = line(data, opts, available, section='status')
            else:
                extra = line(data, opts, available)
            # Only numeric client IDs enter format expressions. Raw repository
            # text is a separate option and never evaluated as a format.
            for slot, prefix, text in (('@dots-native-git', '@dots-mux-', inline),
                                       ('@dots-native-extra', '@dots-mux-extra-', extra)):
                if text:
                    name = prefix + pid
                    values[name] = text
                    values[slot] += '#{?#{==:#{client_pid},' + pid + '},#{' + name + '},}'
        commands = [
            ['set-option', '-t', session, name, value]
            for name, value in values.items()
            if old.get(name) != value
        ]
        commands.extend(['set-option', '-uqt', session, k] for k in old.keys() - values.keys())
        self.frames[session] = values
        return commands


if __name__ == '__main__' and len(sys.argv) == 5 and sys.argv[1] == '--_worker':
    try:
        worker(*sys.argv[2:])
    except ERRORS:
        sys.exit(1)
