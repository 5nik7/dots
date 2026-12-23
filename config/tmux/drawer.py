"""One Termux drawer title per verified tmux attachment, driven by bar-control."""
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess

from agent_client_identity import original_tty
from codex_title import configured_items, thread_label
from progress_preferences import Appearance
from tmux_workspaces import literal
import termux_title as title


PREFIX = 'dots-drawer-'
KEY = '@dots-drawer-'
CLIENT = '#{client_pid}-#{client_created}'
HOLD = '#{E:##{@dots-drawer-hold-' + CLIENT + '#}}'
VALUE = '#{E:##{@dots-drawer-' + CLIENT + '#}}'
SAFE = '#{?#{m/r:[[:cntrl:]],#{%s}},,#{%s}}'
EDITOR = '#{?#{m/r:^[0-9]+:[0-9]+:[fd]:[0-9a-f]*$,#{@dots-drawer-editor}},#{@dots-drawer-editor},-}'
BUFFER = re.compile(r'([1-9][0-9]{0,8}):([0-9]{1,20}):([fd]):([0-9a-f]{0,8192})')
FIELDS = ('C ' + CLIENT + ' #{client_tty} #{session_id} #{window_id} #{pane_id} #{pane_pid}\t'
          + '\t'.join(SAFE % (key, key) for key in ('pane_current_command', 'pane_current_path', 'window_name', 'session_name'))
          + '\t' + HOLD + '\t' + VALUE)
LIST = ['list-clients', '-f', '#{&&:#{==:#{client_control_mode},0},#{==:#{pane_dead},0}}', '-F']
HEADER = re.compile(r'C (([0-9]+)-[0-9]+) (/dev/pts/[0-9]+) (\$[0-9]+) (@[0-9]+) (%[0-9]+) ([1-9][0-9]*)')


def clients(socket, lines):
    app = title.app_pid()
    for line in lines:
        try:
            fields, program, cwd, window, workspace, hold, value, *signal = os.fsdecode(line).split('\t')
            client, pid, tty, session, win, pane, leader = HEADER.fullmatch(fields).groups()
            def belongs(owner, terminal):
                return title.tab_for(owner, terminal, app)
            wrapped = original_tty(socket, pid, tty, verify=belongs)
            if not wrapped and not belongs(int(pid), tty):
                continue
            # Bind literal overrides to a context without saving its path.
            scope = hashlib.sha256(os.fsencode(f'{session}:{win}:{pane}:{cwd}')).hexdigest()[:16]
            yield dict(key=client, pane=pane, pid=int(leader), window=win, name=window, workspace=workspace, cwd=cwd,
                       program=program, scope=scope, hold=hold, value=value, signal=signal,
                       prefix=PREFIX if wrapped else '')
        except (AttributeError, *title.ERRORS):
            continue


def foreground(row):
    """Android tmux can report the shell even while another process owns the PTY."""
    try:
        parent = (Path('/proc')/str(row['pid'])/'stat').read_bytes().rsplit(b')', 1)[1].split()
        group = int(parent[5])
        if group > 0:
            _, sid, tty, name = title.proc(group)
            if sid == int(parent[3]) and tty == int(parent[4]) and tty:
                row['foreground'] = group, tty
                return name
    except title.ERRORS:
        pass
    return row['program']


def editor_file(status, row, token, agent):
    """Bind the transient file signal to the foreground TUI, including PID reuse."""
    embedded = agent.get('editor_pid')
    match = BUFFER.fullmatch(token)
    if not match or not row.get('foreground'):
        return ''
    pid, start, kind, encoded = match.groups()
    if embedded:
        if kind != 'd' or pid != embedded:
            return ''
    elif kind != 'f' or agent.get('harness'):
        return ''
    group, tty = row['foreground']
    if not status.same_owner(dict(owner=(int(pid), int(start), group, b'nvim'), tty=tty)):
        return ''
    try:
        path = bytes.fromhex(encoded).decode('utf-8')
    except ValueError:
        return ''
    if '\0' in path or (embedded and '/' in path) or (not embedded and not path.startswith('/')):
        return ''
    return path


def change(key, value=None):
    if value is None:
        return ['set-option', '-guq', KEY + key]
    return ['set-option', '-gq', KEY + key, literal(value or ' ')]


def command(options, action, text):
    """The requesting process must belong to exactly one visible local attachment."""
    socket, _, _ = os.environ['TMUX'].rsplit(',', 2)
    info = Path(socket).lstat()
    if not os.path.isabs(socket) or not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
        raise ValueError('invalid tmux socket')

    def tmux(*args):
        return subprocess.run(['tmux', '-S', socket, *args], timeout=2, capture_output=True,
                              stdin=subprocess.DEVNULL, check=True).stdout

    rows = [row for row in clients(socket, tmux(*LIST, FIELDS).splitlines())
            if row['pane'] == os.environ.get('TMUX_PANE')]
    if len(rows) != 1:
        raise ValueError('expected one verified Termux client showing this pane')
    row, pid = rows[0], os.getpid()
    shell = Path(os.environ.get('SHELL', 'sh')).name
    for _ in range(64):
        parent, _, _, name = title.proc(pid)
        if name in ('bash', 'zsh', 'fish', 'sh'):
            shell = name
        if pid == row['pid']:
            break
        if parent <= 1:
            raise ValueError('request outside this tmux pane')
        pid = parent
    else:
        raise ValueError('cannot identify the calling pane')
    if text is None:
        folder = row['workspace'] if options['preset'] == 'workspace' else title.project(os.getcwd())
        text = title.render(options, folder, shell, window=row['name'])
    if action != 'preview':
        if KEY.encode() not in tmux('show-options', '-gv', 'set-titles-string'):
            raise ValueError('load the updated Dots tmux configuration first')
        hold = None if action == 'apply' else row['scope'] + ':' + text
        tmux(*change('hold-' + row['key'], hold), ';', *change(row['key'], row['prefix'] + text))
    return text


def stamp(paths):
    def metadata(path):
        try:
            info = Path(path).lstat()
            return info.st_ino, info.st_mtime_ns, info.st_size
        except FileNotFoundError:
            return None
    return tuple(map(metadata, paths))


def single_tab(records):
    app = title.app_pid()
    return bool(app and records and sum(
        r['ppid'] == app and r['pid'] == r['sid'] and bool(r['tty']) and r['state'] not in (b'Z', b'X', b'x')
        for r in records.values()) == 1)


class Drawer:
    def __init__(self, status):
        self.status = status
        self.inspect = [';', *LIST, '\t'.join((FIELDS, status.THREAD, status.ACTIVITY, EDITOR))]
        self.paths, self.previous, self.projects = [], set(), {}
        self.rows, self.frames = [], {}
        self.layout = None
        self.next_frame, self.index = float('inf'), -1

    def title_items(self):
        """Only reparse the Codex layout when its source changes."""
        path = Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex') / 'config.toml'
        try:
            info = path.stat()
        except FileNotFoundError:
            info = None
        except OSError:
            return ()
        version = (path, info and (info.st_dev, info.st_ino, info.st_ctime_ns, info.st_size))
        if version != self.layout:
            self.items = configured_items(path)
            self.layout = version
        return self.items

    def prepare(self, socket, lines, work):
        if not self.paths or stamp(self.paths) != self.stamp:
            self.options, self.paths = title.preferences()
            self.stamp = stamp(self.paths)
            self.projects.clear()
            self.frames.clear()
            self.spinner = Appearance(spinner=self.options['spinner']['preset'])
        self.rows = list(clients(socket, lines))
        for row in self.rows:
            if not self.options['enabled']:
                continue
            row['program'] = foreground(row)
            if self.options['preset'] in ('workspace', 'project'):
                continue
            thread, activity, row['buffer'] = row.pop('signal')
            (window, pid, state, pane, _, _, blocked, mode), = self.status.parse_inventory(activity.encode())
            if (pane, pid, window) != (row['pane'], row['pid'], row['window']):
                continue
            if (thread != '-' or state != 'idle' or mode != '-' or row['program'].encode() in self.status.AGENT_NAMES
                    or row['program'] in ('node', 'node-MainThread', 'codex-termux')):
                work[pane] = dict(window=window, pane=pane, pid=pid, harness='', tty=0, blocked=blocked,
                                  thread=thread if self.status.UUID.fullmatch(thread) else '',
                                  state='working' if state == 'thinking' else state, thinking=state == 'thinking')

    def update(self, socket, deadline, work, records):
        verified = {row['pane']: work[row['pane']] for row in self.rows
                    if row['pane'] in work and work[row['pane']]['harness'] == 'codex'}
        options = self.options
        activity = options['enabled'] and options['preset'] == 'activity'
        if verified and activity:
            self.status._agent_titles(socket, deadline, verified, records)
            if options['thread_title']:
                items = self.title_items()
                for agent in verified.values():
                    agent['topic'] = thread_label(agent.get('title', ''), items)
            if options['state']:
                for pane, signal in self.status.plan_signals(socket, deadline, list(verified.values()),
                                                            enabled=True, idle_footer=True).items():
                    verified[pane][signal] = True
        commands = []
        active = {row['key'] for row in self.rows}
        for key in self.previous - active:
            commands.extend([change(key), change('hold-' + key)])
        self.previous = active
        spin = options['spinner']
        animate = spin['mode'] == 'always' or (spin['mode'] == 'adaptive' and single_tab(records))
        previous, self.frames = self.frames, {}
        projects = {}
        for row in self.rows:
            key, pane = row['key'], row['pane']
            agent = work.get(pane) or {}
            program = agent.get('harness') or row.get('program', '')
            if row['hold']:
                scope, _, held = row['hold'].partition(':')
                if scope == row['scope'] and program in ('bash', 'fish', 'zsh', 'sh', 'python', 'python3', ''):
                    expected = row['prefix'] + held or ' '
                    if row['value'] != expected:
                        commands.append(change(key, expected))
                    continue
                commands.append(change('hold-' + key))
            if not options['enabled']:
                if row['value']:
                    commands.append(change(key))
                continue
            if activity:
                row['thread'] = agent.get('topic', '')
                token = row.pop('buffer', '-')
                if agent.get('editor_pid') or program == 'nvim':
                    row['editor'] = editor_file(self.status, row, token, agent) if options['file'] else ''
            path = row['cwd']
            if path and path not in projects and options['project'] and options['preset'] not in ('application', 'workspace'):
                projects[path] = self.projects.get(path) or title.project(path)
            folder = row['workspace'] if options['preset'] == 'workspace' else projects.get(path, '')
            state = title.state_label(agent) if agent.get('harness') else ''
            moving = (spin['enabled'] and options['state'] and options['preset'] == 'activity'
                      and state in ('Working', 'Thinking'))
            # Reuse only the currently displayed file, after checking the
            # foreground identity again. A config change clears prior frames.
            if program == 'nvim' and row.get('editor') and key in previous:
                old, old_folder = previous[key][:2]
                if (folder == old_folder and row['editor'] == old.get('editor')
                        and row['value'] == old['value'] and old.get('drawn')):
                    row['drawn'] = True
            self.frames[key] = (row, folder, program, state, moving, moving and animate)
        self.projects = projects
        if not any(frame[-1] for frame in self.frames.values()):
            self.next_frame, self.index = float('inf'), -1
        elif self.next_frame == float('inf'):
            self.next_frame = 0
        return commands

    def draw(self, now):
        commands = []
        tick = now >= self.next_frame
        if tick:
            self.next_frame = now + self.options['spinner']['interval_ms'] / 1000
            self.index += 1
        for key, (row, folder, program, state, moving, animate) in self.frames.items():
            if row.get('drawn') and not (tick and animate):
                continue
            frame = self.spinner.spinner(self.index if animate else 0, True) if moving else ''
            text = title.render(self.options, folder, program, state, frame, row['name'],
                                thread=row.get('thread', ''), editor=row.get('editor'))
            row['drawn'] = True
            value = row['prefix'] + text or ' '
            if row['value'] != value:
                commands.append(change(key, value))
                row['value'] = value
        return commands
