"""Managed tmux workspace identities and event-driven project reconciliation.

Private adapter shared by the launcher, session picker and shell/tmux hooks.
Observation is separate from reconciliation; status rendering never mutates.
"""
from contextlib import contextmanager
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unicodedata
import uuid


PREFIX = '@dots-workspace-'
IDENTITY = re.compile(r'(?:[0-9]+-[0-9]+|[0-9a-f]{12})\Z')
SESSION = re.compile(r'\$[0-9]+\Z')

from profile_config import config_path


def literal(value):
    value = str(value)
    return value[:-1] + r'\;' if value.endswith(';') else value


def display_name(root):
    name = Path(root).name or 'project'
    return ''.join('?' if unicodedata.category(c).startswith('C') else c for c in name)


def group_labels(locations):
    """Use just enough of each canonical path to distinguish equal basenames."""
    paths = {path: path.parts for path in locations}
    for path, parts in paths.items():
        for depth in range(1, len(parts) + 1):
            if not any(other != path and tail[-depth:] == parts[-depth:]
                       for other, tail in paths.items()):
                break
        label = str(Path(*parts[-depth:]))
        yield ''.join('?' if unicodedata.category(c).startswith('C') else c for c in label)


def group_options(projects, windows):
    """Build session-local display data. Only numeric IDs enter executable formats."""
    groups = {}
    signature = []
    for index, window, pane, location in sorted(windows):
        groups.setdefault(location, []).append((index, window))
        signature.append(f'{index}/{window}/{pane}|')
    if len(groups) < 2:
        return {}
    separator = '#{E:window-status-separator}'
    formats, names = [], []
    options = {}
    roots = set(projects)
    for number, (location, label) in enumerate(zip(groups, group_labels(groups))):
        members = groups[location]
        kind = 'project' if str(location) in roots else 'directory'
        title = PREFIX + 'group-label-' + str(number)
        base = PREFIX + 'group-base-' + str(number)
        options[title] = label
        options[base] = label.rsplit('/', 1)[-1] or '/'
        ids = '|'.join(window for _, window in members)
        match = '#{m:*|#{window_id}|*,|' + ids + '|}'
        names.append('#{?' + match + ',#{' + base + '},}')
        formats.append(
            '#[range=window|' + str(members[0][0]) + ']'
            '#{?' + match + ',#{E:@dots-' + kind + '-active-style},#{E:@dots-' + kind + '-inactive-style}}'
            ' #{q/h:' + title + '} #[norange default]'
            '#{W:#{?' + match + ',' + separator + '#{E:@dots-group-window},}}')
    options[PREFIX + 'group-name'] = ''.join(names)
    options[PREFIX + 'groups'] = separator.join(formats)
    options[PREFIX + 'group-signature'] = ''.join(signature)
    return options


def name_prefix(label):
    return re.sub(r'[.:\x00-\x1f\x7f]', '-', label).strip() or 'project'


def configured_projects(config=None):
    roots = [Path(os.environ.get('DOTS') or Path(__file__).resolve().parents[2])]
    config = Path(config) if config is not None else config_path('projects.json')
    if config.exists():
        data = json.loads(config.read_text())
        if (not isinstance(data, dict) or type(data.get('schema')) is not int or data['schema'] != 1
                or set(data) - {'schema', 'roots', 'projects'}):
            raise ValueError('invalid project configuration')
        for key in ('roots', 'projects'):
            values = data.get(key, [])
            if not isinstance(values, list):
                raise ValueError('invalid project configuration')
            for value in values:
                if not isinstance(value, str) or '\0' in value or not Path(value).expanduser().is_absolute():
                    raise ValueError('invalid configured project path')
                if key == 'projects':
                    roots.append(Path(value).expanduser())
    return tuple(root.resolve() for root in roots if root.is_dir())


def project_root(directory, configured=None, timeout=1):
    """Deepest explicit project or Git worktree root; never scan directories."""
    path = Path(directory).resolve()
    if not path.is_dir():
        raise ValueError('workspace directory is unavailable')
    candidates = [root for root in (configured_projects() if configured is None else configured)
                  if path == root or root in path.parents]
    git = shutil.which('git')
    if git:
        env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        env.update(GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0', LC_ALL='C')
        result = subprocess.run([git, '-C', str(path), 'rev-parse', '--show-toplevel'],
                                env=env, capture_output=True, text=True, timeout=timeout)
        if result.returncode == 0:
            root = Path(result.stdout.removesuffix('\n')).resolve()
            if root.is_dir() and (root == path or root in path.parents):
                candidates.append(root)
        elif not result.stderr.startswith('fatal: not a git repository'):
            raise ValueError('workspace Git root could not be observed')
    elif any((parent / '.git').exists() for parent in (path, *path.parents)):
        raise ValueError('Git is unavailable for this workspace')
    return max(candidates, key=lambda root: len(root.parts)) if candidates else None


class Workspaces:
    def __init__(self, executable=None, socket=None):
        self.deadline = None
        self.executable = executable or shutil.which('tmux')
        inherited = os.environ.get('TMUX', '').rsplit(',', 2)
        self.socket = socket or (inherited[0] if len(inherited) == 3 else None)
        if not self.executable or os.name == 'nt':
            raise ValueError('tmux workspaces are unavailable')
        self.base = [self.executable, '-u', '-N'] + (['-S', self.socket] if self.socket else [])
        identity = self.read('display-message', '-p', '#{pid}\n#{socket_path}').split('\n', 1)
        if len(identity) != 2 or not identity[0].isdecimal():
            raise ValueError('invalid tmux server identity')
        self.pid, self.socket = int(identity[0]), identity[1].removesuffix('\n')
        self.base = [self.executable, '-u', '-N', '-S', self.socket]

    def raw(self, args):
        result = subprocess.run([*self.base, *args], capture_output=True, text=True, timeout=self.remaining(5))
        if result.returncode:
            raise ValueError('tmux workspace operation failed: ' + result.stderr.strip())
        return result.stdout

    def remaining(self, maximum):
        remaining = maximum if self.deadline is None else min(maximum, self.deadline - time.monotonic())
        if remaining <= 0:
            raise ValueError('workspace update timed out')
        return remaining

    @contextmanager
    def bounded(self, seconds=3):
        previous, self.deadline = self.deadline, time.monotonic() + seconds
        try:
            yield
        finally:
            self.deadline = previous

    def read(self, *args):
        return self.raw([literal(arg) for arg in args])

    def batch(self, commands):
        arguments = []
        for command in commands:
            if arguments:
                arguments.append(';')
            arguments.extend(literal(arg) for arg in command)
        if arguments:
            self.raw(arguments)

    @contextmanager
    def locked(self):
        import fcntl
        runtime = os.environ.get('XDG_RUNTIME_DIR') or os.environ.get('TMPDIR') or tempfile.gettempdir()
        directory = Path(runtime) / f'dots-tmux-workspaces-{os.getuid()}'
        directory.mkdir(mode=0o700, exist_ok=True)
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('unsafe workspace lock directory')
        key = hashlib.sha256(f'{self.socket}:{self.pid}'.encode()).hexdigest()
        fd = os.open(directory / key, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ValueError('unsafe workspace lock')
            # Queue time must not consume the later observation/work budget.
            deadline = time.monotonic() + self.remaining(15)
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise ValueError('workspace update is busy')
                    time.sleep(.02)
            if self.read('display-message', '-p', '#{pid}').strip() != str(self.pid):
                raise ValueError('tmux server changed')
            yield
        finally:
            os.close(fd)

    def sessions(self):
        rows = self.read('list-sessions', '-F', '#{session_id}\t#{session_created}').splitlines()
        values = []
        for row in rows:
            ident, created = row.split('\t')
            if not SESSION.fullmatch(ident) or not created.isdecimal():
                raise ValueError('invalid session inventory')
            values.append((ident, int(created)))
        return [ident for ident, _ in sorted(values, key=lambda value: (value[1], int(value[0][1:])))]

    def option(self, session, option):
        return self.read('show-options', '-qv', '-t', session + ':', option).removesuffix('\n')

    def name(self, session):
        return self.read('display-message', '-p', '-t', session + ':', '#{session_name}').removesuffix('\n')

    def metadata(self, session):
        value = self.option(session, PREFIX + 'data')
        if not value:
            return None
        data = json.loads(value)
        if (not isinstance(data, dict) or type(data.get('schema')) is not int or data['schema'] != 1
                or not isinstance(data.get('id'), str) or not IDENTITY.fullmatch(data['id'])
                or not isinstance(data.get('expected'), str) or type(data.get('auto')) is not bool
                or not isinstance(data.get('projects'), list)
                or any(not isinstance(p, str) or not Path(p).is_absolute() for p in data['projects'])
                or (data.get('origin') is not None and
                    (not isinstance(data['origin'], str) or not re.fullmatch(r'[0-9]+-[0-9]+', data['origin'])))):
            raise ValueError('invalid workspace metadata')
        repository=data.get('repository',{})
        if (not isinstance(repository,dict) or set(repository)-{'name','host'} or
                any(not isinstance(value,str) or len(value)>4096 or any(ord(c)<32 or 127<=ord(c)<160 for c in value) for value in repository.values())):
            raise ValueError('invalid workspace repository metadata')
        return data

    def store(self, session, data, label=None, rename=None, group_changes=()):
        commands = [['set-option', '-t', session + ':', PREFIX + 'data', json.dumps(data, ensure_ascii=True)],
                    ['set-option', '-t', session + ':', PREFIX + 'auto', '1' if data['auto'] else '0'],
                    ['set-option', '-t', session + ':', PREFIX + 'project-count', str(len(data['projects']))],
                    ['set-option', '-t', session + ':', PREFIX + 'expected', data['expected']]]
        repository=data.get('repository',{})
        commands.extend(['set-option','-t',session+':',PREFIX+'repository-'+key,repository.get(key,'')] for key in ('name','host'))
        if label is not None:
            commands.append(['set-option', '-t', session + ':', PREFIX + 'label', label])
        commands.extend(group_changes)
        if rename is not None:
            commands.append(['rename-session', '-t', session, '--', rename.replace('#', '##')])
        self.batch(commands)

    def register(self, session, identity=None, origin=None):
        identity = identity or uuid.uuid4().hex[:12]
        if not IDENTITY.fullmatch(identity):
            raise ValueError('invalid workspace identity')
        data = dict(schema=1, id=identity, origin=origin, auto=True,
                    expected=self.name(session), projects=[])
        self.store(session, data)
        return data

    def renumber(self):
        from menu_projects import discover, number_group
        sessions = self.sessions()
        projects = discover()
        groups = {}
        for session in sessions:
            record = SimpleNamespace(id=session, name=self.name(session))
            groups.setdefault(number_group(self, record, projects), []).append(session)
        # Observe every group and previous value before changing any numbers.
        commands = []
        for members in groups.values():
            for index, session in enumerate(members, 1):
                number = str(index) if len(members) > 1 else ''
                if self.option(session, '@dots-session-number') != number:
                    commands.append(['set-option', '-t', session + ':', '@dots-session-number', number])
        self.batch(commands)

    def refresh_numbers(self):
        # A bad unrelated observation must not abort creation or a completed
        # project reconciliation. Explicit `numbers` still reports the error.
        try:
            with self.bounded(15):
                self.renumber()
        except (ValueError, OSError, subprocess.SubprocessError):
            print('dots: session numbers retained after an incomplete group inventory', file=sys.stderr)

    def observe(self, session, configured):
        """All live panes determine identity. Only the active pane places a window."""
        panes = self.read('list-panes', '-s', '-t', session, '-F',
                          '#{window_index}\t#{window_id}\t#{pane_id}\t#{pane_active}\t#{pane_dead}')
        projects = set()
        locations = {}
        windows = []
        for row in panes.splitlines():
            if not re.fullmatch(r'[0-9]+\t@[0-9]+\t%[0-9]+\t[01]\t[01]', row):
                raise ValueError('invalid pane inventory')
            index, window, pane, active, dead = row.split('\t')
            if dead == '1':
                continue
            directory = self.read('display-message', '-p', '-t', pane, '#{pane_current_path}').removesuffix('\n')
            if directory not in locations:
                root = project_root(directory, configured, timeout=self.remaining(1))
                if root is not None:
                    projects.add(str(root))
                locations[directory] = root or Path(directory).resolve()
            if active == '1':
                windows.append((int(index), window, pane, locations[directory]))
        return sorted(projects), windows

    def group_changes(self, session, desired):
        """Diff only owned, session-local options. Keep unchanged prompts write-free."""
        target = session + ':'
        listed = self.read('show-options', '-q', '-t', target)
        keys = re.findall(r'^@dots-workspace-group(?:s|-name|-signature|-(?:label|base)-[0-9]+) ',
                          listed, re.MULTILINE)
        current = {}
        if keys:
            keys = [key.rstrip() for key in keys]
            # Values contain no control characters. Read raw strings rather than
            # trying to decode the quoting used in the option listing.
            fields = '\t'.join('#{' + key + '}' for key in keys)
            raw = self.read('display-message', '-p', '-t', target, fields).removesuffix('\n')
            current = dict(zip(keys, raw.split('\t')))
        changes = [['set-option', '-qu', '-t', target, key] for key in current if key not in desired]
        changes.extend(['set-option', '-t', target, key, value]
                       for key, value in desired.items() if current.get(key) != value)
        return changes

    def backfill_groups(self, session=None):
        """Refresh display metadata alone, without adopting, renaming or renumbering."""
        with self.locked(), self.bounded(15):
            sessions = self.sessions()
            if session is not None and session not in sessions:
                raise ValueError('workspace session is unavailable')
            configured = configured_projects()
            commands = []
            for target in [session] if session else sessions:
                data = self.metadata(target)
                if data is None:
                    continue
                desired = {}
                if data['auto'] and data['expected'] == self.name(target):
                    projects, windows = self.observe(target, configured)
                    desired = group_options(projects, windows)
                commands.extend(self.group_changes(target, desired))
            self.batch(commands)

    def reconcile_one(self, session, configured):
        data = self.metadata(session)
        if data is None:
            return True  # Unmanaged picker associations can follow pane paths.
        actual = self.name(session)
        renamed = actual != data['expected']
        if renamed:
            data['auto'] = False
            data['expected'] = actual
        projects, windows = self.observe(session, configured)
        changes = self.group_changes(session, group_options(projects, windows) if data['auto'] else {})
        label = '' if not projects else display_name(projects[0]) if len(projects) == 1 else 'multi'
        expected = name_prefix(label or 'termux') + '-' + data['id'] if data['auto'] else actual
        if (not renamed and projects == data.get('projects') and 'repository' in data and expected == actual
                and self.option(session, PREFIX + 'label') == label
                and self.option(session, PREFIX + 'project-count') == str(len(projects))):
            self.batch(changes)
            return False
        # A collision with an unrelated manual name must never merge workspaces.
        if expected != actual and any(self.name(other) == expected for other in self.sessions() if other != session):
            raise ValueError('workspace name is occupied by another session')
        repository={}
        if len(projects)==1:
            repository['name']=display_name(projects[0])
            # Event-time local metadata only. Status rendering reads this cache.
            from git_identity import url_host
            try:
                env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
                result=subprocess.run(['git','-C',projects[0],'config','--no-includes','--get','remote.origin.url'],
                    env=dict(env,GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0'),capture_output=True,text=True,timeout=self.remaining(.25))
                host=url_host(result.stdout.strip()) if result.returncode==0 and len(result.stdout)<4096 else ''
                repository['host']=host.split('.')[0] if host in ('github.com','gitlab.com','bitbucket.org') else ''
            except (OSError,subprocess.SubprocessError):pass
        data.update(projects=projects, expected=expected,repository=repository)
        self.store(session, data, label, expected if expected != actual else None, changes)
        return True

    def reconcile(self, pane=None, adopt=False, session=None):
        with self.locked(), self.bounded(15 if adopt else 3):
            sessions = self.sessions()
            if session is not None:
                if not SESSION.fullmatch(session) or (adopt and session not in sessions):
                    raise ValueError('workspace session is unavailable')
                # window-unlinked also fires for the last link of a closing
                # session. Its queued hook must not open a pager on a survivor.
                if session not in sessions:
                    return
            if adopt:
                for target in ([session] if session else sessions):
                    if self.metadata(target) is None and self.option(target, '@dots-termux-default') == '1':
                        match = re.fullmatch(r'termux-([0-9]+-[0-9]+)', self.name(target))
                        if match:
                            self.register(target, match[1], match[1])
            targets = sessions
            if pane:
                if not re.fullmatch(r'%[0-9]+', pane):
                    raise ValueError('invalid originating pane')
                window = self.read('display-message', '-p', '-t', pane, '#{window_id}').strip()
                rows = self.read('list-windows', '-a', '-F', '#{session_id}\t#{window_id}').splitlines()
                targets = {row.split('\t')[0] for row in rows if row.split('\t')[1] == window}
            elif session:
                # Include sessions sharing a live window, including after a pane exits.
                rows = [row.split('\t') for row in self.read('list-windows', '-a', '-F',
                        '#{session_id}\t#{window_id}').splitlines()]
                windows = {window for owner, window in rows if owner == session}
                targets = {owner for owner, window in rows if window in windows} | {session}
            configured = configured_projects()
            changed = adopt
            for session in targets:
                changed = self.reconcile_one(session, configured) or changed
            if changed:
                self.refresh_numbers()

    def create(self, directory, identity=None, origin=None):
        if not Path(directory).is_dir():
            raise ValueError('workspace directory is unavailable')
        with self.locked(), self.bounded(15):
            identity = identity or uuid.uuid4().hex[:12]
            if not IDENTITY.fullmatch(identity):
                raise ValueError('invalid workspace identity')
            if origin:
                matches = [s for s in self.sessions() if (self.metadata(s) or {}).get('origin') == origin]
                if len(matches) > 1:
                    raise ValueError('multiple workspaces claim this Termux identity')
                if matches:
                    return matches[0]
            root = project_root(directory)
            label = display_name(root) if root else 'termux'
            name = name_prefix(label) + '-' + identity
            session = self.read('new-session', '-d', '-P', '-F', '#{session_id}', '-s', name.replace('#', '##'),
                                '-c', str(directory).replace('#', '##')).strip()
            if not SESSION.fullmatch(session):
                raise ValueError('created workspace could not be identified')
            self.register(session, identity, origin)
            if origin:
                self.read('set-option', '-t', session + ':', '@dots-termux-default', '1')
            self.reconcile_one(session, configured_projects())
            self.refresh_numbers()
            return session


def main(argv=None):
    parser = argparse.ArgumentParser(description='Internal tmux workspace event adapter')
    parser.add_argument('action', choices=('reconcile', 'numbers', 'groups', 'create', 'adopt'))
    parser.add_argument('--socket')
    parser.add_argument('--pane')
    parser.add_argument('--session')
    parser.add_argument('--client')
    args = parser.parse_args(argv)
    try:
        server = Workspaces(socket=args.socket)
        if args.action == 'numbers':
            with server.locked(), server.bounded(15):
                server.renumber()
        elif args.action == 'groups':
            server.backfill_groups(args.session)
        elif args.action in ('reconcile', 'adopt'):
            server.reconcile(args.pane, args.action == 'adopt', args.session)
        else:
            from menu_tmux import TmuxContext
            context = TmuxContext.capture(client=args.client, pane=args.pane)
            if context.socket != server.socket:
                raise ValueError('originating server changed')
            directory = server.read('display-message', '-p', '-t', context.pane,
                                    '#{pane_current_path}').removesuffix('\n')
            ident = server.create(directory)
            context.verify()
            server.read('switch-client', '-c', context.client, '-t', ident)
        return 0
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print('dots: ' + str(error), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
