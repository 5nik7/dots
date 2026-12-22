"""Managed tmux workspace identities and event-driven project reconciliation.

Private adapter shared by the launcher, session picker and shell/tmux hooks.
Observation is separate from reconciliation; status rendering never mutates.
"""
from contextlib import contextmanager
import argparse
import hashlib
from itertools import groupby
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
TERMUX_ROOT = Path('/data/data/com.termux')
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
    paths = {path: (*path.parts[:-1], 'termux') if path == TERMUX_ROOT else path.parts
             for path in locations}
    for path, parts in paths.items():
        for depth in range(1, len(parts) + 1):
            if not any(other != path and tail[-depth:] == parts[-depth:]
                       for other, tail in paths.items()):
                break
        label = 'termux' if path == TERMUX_ROOT else str(Path(*parts[-depth:]))
        yield ''.join('?' if unicodedata.category(c).startswith('C') else c for c in label)


def group_options(windows, roots, parents, *, edges=True):
    """Build one native window loop. Paths live in literal data options only."""
    if not windows:
        return {}
    windows = sorted(windows)
    if len(windows) == 1:
        _, _, pane, cwd = windows[0]
        root = roots[cwd]
        return {PREFIX + 'solo-pane': pane,
                PREFIX + 'solo-label': next(group_labels([root or cwd])),
                PREFIX + 'solo-base': display_name(cwd),
                PREFIX + 'solo-kind': 'project' if root else 'directory',
                PREFIX + 'solo-child': '1' if root and root != cwd else '0'}

    # Keep a manual or temporarily unsortable session in native order. Start a
    # fresh run when the same project or directory occurs again after a gap.
    members = {}
    children = {}
    ordinary_parents = set()
    for _, window, _, cwd in windows:
        root = roots[cwd]
        ordinary_parents.update(path for path in cwd.parents if path in roots and roots[path] == root)
        if root:
            if root != cwd:
                members.setdefault(root, []).append(window)
            if root in parents:
                children.setdefault(parents[root], []).append(window)
        members.setdefault(cwd, []).append(window)

    options = {}
    titles = {}
    for i, (path, label) in enumerate(zip(members, group_labels(members))):
        key = PREFIX + 'group-label-' + str(i)
        options[key] = label
        titles[path] = '#{q/h:' + key + '}'

    def selected(ids):
        # Inside W: the ordinary window_id identifies the member being drawn.
        # Use the active branch of a nested loop only for shared headings.
        return '#{m:*|#{W:,#{window_id}}|*,|' + '|'.join(ids) + '|}'

    def styled(path, title=None):
        kind = 'project' if roots.get(path, path) == path else 'directory'
        active = 'window_active' if len(members[path]) == 1 else selected(members[path])
        def render(state):
            option = '#{E:@dots-' + kind + '-' + state
            if title is None:
                return option + '-style}'
            if not edges:  # Keep legacy servers readable until their visual refresh.
                return option + '-style} ' + title + ' '
            return option + '-before}' + title + option + '-after}'
        inactive = render('inactive')
        if path in children and kind == 'project':
            inactive = '#{?' + selected(children[path]) + ',' + render('parent') + ',' + inactive + '}'
        return '#{?' + active + ',' + render('active') + ',' + inactive + '}'

    # A single project retains its session number even when several of
    # its subdirectories also have headings.
    locations = {roots[cwd] or cwd for _, _, _, cwd in windows}
    separator = '#{E:window-status-separator}'

    def heading(path, index):
        number = ''
        if len(locations) == 1 and index == windows[0][0] and path in locations:
            number = ('#{?#{&&:#{e|<:#{@dots-workspace-project-count},2},'
                      '#{!=:#{E:@dots-session-visible-number},}},#{E:@dots-session-visible-number} ,}')
        return ('#[range=window|' + str(index) + ']' + styled(path, number + titles[path])
                + '#[norange default]' + separator)

    # Group keys are numeric and scoped to this session. The outer signature
    # protects against stale indices after a link, close or active pane change.
    for root, block in groupby(windows, lambda row: roots[row[3]]):
        rows = list(block)
        first = rows[0][0]
        project_heading = root and any(row[3] != root for row in rows)
        if project_heading:
            options[PREFIX + 'group-before-' + str(first)] = heading(root, first)
        for cwd, run in groupby(rows, lambda row: row[3]):
            same = list(run)
            start = same[0][0]
            key = PREFIX + 'group-before-' + str(start)
            for index, _, _, _ in same:
                options[PREFIX + 'group-base-' + str(index)] = display_name(cwd)
            if project_heading and cwd == root:
                continue
            header = heading(cwd, start)
            if len(same) > 1 or cwd in ordinary_parents:
                options[key] = options.get(key, '') + header
            else:
                # A custom window name needs its own place next to the location.
                options[key] = options.get(key, '') + '#{?#{E:@dots-location-default},,' + header + '}'
                options[PREFIX + 'group-inline-' + str(start)] = titles[cwd]
                options[PREFIX + 'group-style-' + str(start)] = styled(cwd)
    # Restrict the two manual swap keys to neighbours at the same location.
    # The signature also protects these keys while a pane move is pending.
    for direction, delta in (('left', -1), ('right', 1)):
        allowed = [window for i, (_, window, _, cwd) in enumerate(windows)
                   if cwd == windows[(i + delta) % len(windows)][3]]
        options[PREFIX + 'group-' + direction] = '|' + '|'.join(allowed) + '|'
    options[PREFIX + 'group-signature'] = ''.join(f'{i}/{w}/{p}|' for i, w, p, _ in windows)
    options[PREFIX + 'group-name'] = '#{E:##{@dots-workspace-group-base-#{window_index}#}}'
    options[PREFIX + 'groups'] = ('#{W:#{E:##{E:@dots-workspace-group-before-#{window_index}#}}'
                                  '#{E:@dots-group-window}#{?loop_last_flag,,#{E:window-status-separator}}}')
    return options


def name_prefix(label):
    return re.sub(r'[.:\x00-\x1f\x7f]', '-', label).strip() or 'project'


def project_panes(server, session):
    """Read IDs and working directories together, before short-lived panes exit."""
    # Match only the floating reader launched by tmux_progress.FloatingProgress.
    # Keep user floats, including on servers without pane_floating_flag.
    reader = '#{m:* -I -S -B */tmux_progress.py* read *dots-progress-*,#{pane_start_command}}'
    skip = '#{?pane_dead,1,#{?pane_floating_flag,' + reader + ',0}}'
    # A literal newline in a path must not create an extra inventory record.
    # Only unusual paths need a separate, unframed query by exact pane ID.
    path = '#{?#{m/r:[[:cntrl:]],#{pane_current_path}},-,#{pane_current_path}}'
    rows = server.read('list-panes', '-s', '-t', session, '-F',
                       '#{window_index}\t#{window_id}\t#{pane_id}\t#{pane_active}\t' + skip + '\t' + path)
    for row in rows.removesuffix('\n').split('\n'):
        match = re.fullmatch(r'([0-9]+)\t(@[0-9]+)\t(%[0-9]+)\t([01])\t([01])\t(.*)', row)
        if not match:
            raise ValueError('invalid pane inventory')
        index, window, pane, active, ignored, directory = match.groups()
        if ignored == '1':
            continue
        if directory == '-':
            directory = server.read('display-message', '-p', '-t', pane, '#{pane_current_path}').removesuffix('\n')
        yield int(index), window, pane, active == '1', directory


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


def project_root(directory, configured=None, timeout=1, *, parents=None):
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
        command = [git, '-C', str(path), 'rev-parse', '--show-toplevel']
        if parents is not None:
            command.append('--show-superproject-working-tree')
        result = subprocess.run(command,
                                env=env, capture_output=True, text=True, timeout=timeout)
        if result.returncode == 0:
            lines = result.stdout.removesuffix('\n').split('\n')
            if len(lines) > (2 if parents is not None else 1) or not all(Path(x).is_absolute() for x in lines):
                raise ValueError('invalid workspace Git root')
            root = Path(lines[0]).resolve()
            if root.is_dir() and (root == path or root in path.parents):
                candidates.append(root)
                if len(lines) == 2:
                    parent = Path(lines[1]).resolve()
                    if parent in root.parents:
                        parents[root] = parent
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

    def session_inventory(self):
        """Read attachments and old labels together, once per session in creation order."""
        fmt = '#{session_id}\t#{session_created}\t#{session_attached}\t#{@dots-session-number}'
        values = []
        for row in self.read('list-sessions', '-F', fmt).splitlines():
            ident, created, attached, number = row.split('\t')
            if not SESSION.fullmatch(ident) or not created.isdecimal() or not attached.isdecimal():
                raise ValueError('invalid session inventory')
            values.append((ident, int(created), int(attached), number))
        values.sort(key=lambda row: (row[1], int(row[0][1:])))
        return {ident: (attached, number) for ident, _, attached, number in values}

    def sessions(self):
        return list(self.session_inventory())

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
        inventory = self.session_inventory()
        attached = [session for session, (clients, _) in inventory.items() if clients]
        numbers = dict.fromkeys(inventory, '')
        # With just one attached workspace no project discovery is needed.
        if len(attached) > 1:
            from menu_projects import discover, number_group
            projects = discover()
            groups = {}
            for session in attached:
                record = SimpleNamespace(id=session, name=self.name(session))
                groups.setdefault(number_group(self, record, projects), []).append(session)
            for members in groups.values():
                if len(members) > 1:
                    numbers.update((session, str(i)) for i, session in enumerate(members, 1))
        # Clear stale numbers on detached sessions and singletons in the same batch.
        self.batch([['set-option', '-t', session + ':', '@dots-session-number', number]
                    for session, number in numbers.items() if inventory[session][1] != number])

    def refresh_numbers(self):
        # A bad unrelated observation must not abort creation or a completed
        # project reconciliation. Explicit `numbers` still reports the error.
        try:
            with self.bounded(15):
                self.renumber()
        except (ValueError, OSError, subprocess.SubprocessError):
            print('dots: session numbers retained after an incomplete group inventory', file=sys.stderr)

    def observe(self, session, configured):
        """Only the active project pane places a window."""
        projects = set()
        roots, parents = {}, {}
        windows = []
        for index, window, pane, active, directory in project_panes(self, session):
            if not Path(directory).is_absolute():
                raise ValueError('workspace pane directory is unavailable')
            cwd = Path(directory).resolve()
            if cwd not in roots:
                root = project_root(cwd, configured, timeout=self.remaining(1), parents=parents)
                if root is not None:
                    projects.add(str(root))
                roots[cwd] = root
            if active:
                windows.append((index, window, pane, cwd))
        return sorted(projects), windows, roots, parents

    def arrange(self, session, observation):
        """Order the live links before publishing labels for their final slots."""
        from tmux_window_order import reorder
        _, windows, roots, parents = observation
        layout = self.read('display-message', '-p', '-t', session + ':',
                           '#{@dots-window-order}\t#{?@dots-project-active-before,1,0}')
        order, _, edges = layout.rstrip('\n').partition('\t')
        if not order:
            return []  # An older or unmanaged renderer has no hierarchy support.
        ordered = order == 'hierarchy' and len(windows) > 1 and reorder(self, session, windows)
        if ordered:
            # Re-read the native indices. A stale or incomplete permutation must
            # never be used as the source of click targets or session labels.
            by_id = {(window, pane): cwd for _, window, pane, cwd in windows}
            current = self.read('list-windows', '-t', session, '-F',
                                '#{window_index} #{window_id} #{pane_id}')
            rows = [row.split() for row in current.splitlines()]
            if len(rows) != len(windows) or any(len(row) != 3 or not row[0].isdecimal()
                    or tuple(row[1:]) not in by_id for row in rows):
                raise ValueError('workspace changed during ordering')
            windows = [(int(i), w, p, by_id[w, p]) for i, w, p in rows]
        desired = group_options(windows, roots, parents, edges=edges == '1')
        if ordered is None:
            desired[PREFIX + 'order-pending'] = '1'
        return self.group_changes(session, desired)

    def group_changes(self, session, desired, *, preserve_pending=False):
        """Diff only owned, session-local options. Keep unchanged prompts write-free."""
        target = session + ':'
        listed = self.read('show-options', '-q', '-t', target)
        keys = re.findall(r'^@dots-workspace-(?:order-pending|solo-(?:pane|label|base|child|kind)|'
                          r'group(?:s|-name|-signature|-left|-right|-(?:label|base|before|inline|style)-[0-9]+)) ',
                          listed, re.MULTILINE)
        current = {}
        if keys:
            keys = [key.rstrip() for key in keys]
            # Values contain no control characters. Read raw strings rather than
            # trying to decode the quoting used in the option listing.
            fields = '\t'.join('#{' + key + '}' for key in keys)
            raw = self.read('display-message', '-p', '-t', target, fields).removesuffix('\n')
            current = dict(zip(keys, raw.split('\t')))
        if preserve_pending:
            current.pop(PREFIX + 'order-pending', None)
        changes = [['set-option', '-qu', '-t', target, key] for key in current if key not in desired]
        changes.extend(['set-option', '-t', target, key, value]
                       for key, value in desired.items() if current.get(key) != value)
        return changes

    def backfill_groups(self, session=None, *, labels_only=False):
        """Refresh cached groups, keeping pending swaps on a visual-only upgrade."""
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
                if data['auto'] and data['expected'] == self.name(target):
                    observation = self.observe(target, configured)
                    if labels_only:
                        desired = group_options(*observation[1:])
                        commands.extend(self.group_changes(target, desired, preserve_pending=True))
                    else:
                        commands.extend(self.arrange(target, observation))
                elif not labels_only:
                    commands.extend(self.group_changes(target, {}))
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
        observation = self.observe(session, configured)
        projects = observation[0]
        label = '' if not projects else display_name(projects[0]) if len(projects) == 1 else 'multi'
        expected = name_prefix(label or 'termux') + '-' + data['id'] if data['auto'] else actual
        if expected != actual and any(self.name(other) == expected for other in self.sessions() if other != session):
            raise ValueError('workspace name is occupied by another session')
        changes = self.arrange(session, observation) if data['auto'] else self.group_changes(session, {})
        if (not renamed and projects == data.get('projects') and 'repository' in data and expected == actual
                and self.option(session, PREFIX + 'label') == label
                and self.option(session, PREFIX + 'project-count') == str(len(projects))):
            self.batch(changes)
            return False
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
