#!/usr/bin/env python3
"""One tmux server worker for the temporary Git row and active Codex animation."""
import importlib.util
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / 'lib/dots'))
from progress_preferences import Appearance
from widget_cache import Cache


def adapter(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


status = adapter('codex-status')
gitmux = adapter('gitmux-status')
native = adapter('git-native')
display = native.Display()
FRAME = .20
POLL = 1.0
ERRORS = (OSError, ValueError, subprocess.SubprocessError)
FOCUSED = '#{&&:#{window_active},#{pane_active}}'
ROW = ('#{session_id} #{session_attached} #{status} #{?#{==:#{@dots-git-visible},1},1,0} '
       '#{pane_dead} ' + FOCUSED + ' ' + status.DISPLAY_INVENTORY +
       '\t#{?' + FOCUSED + ',' + status.PANE_PATH + ',}')
# Measure the complete list without tmux's hidden overflow arrows. The old
# half-width cap belongs to the external Gitmux provider only.
WINDOWS = '#{W:#{E:@dots-group-window}#{?loop_last_flag,,#{E:window-status-separator}}}'
LEFT = ('#{?#{E:@dots-grouped},#{E:@dots-workspace-groups},'
        '#{E:status-left}#{?#{E:@dots-windows-visible},' + WINDOWS + ',}}')
CLIENT = ('G #{session_id} #{client_pid} #{client_width} #{w:' + LEFT + '} '
          '#{w:#{E:status-right}#{E:@dots-codex-usage}} '
          '#{?#{E:@dots-repo-labelled},1,0}')
INSPECT = ['show-options', '-gv', 'status', ';', 'show-options', '-gq', '@dots-git-row', ';',
           'show-options', '-gq', '@dots-agent-spinner', ';', 'show-options', '-gq', '@dots-codex-frame', ';',
           'show-options','-gq','@dots-git-provider',';',
           'show-options','-gq','@dots-git-placement',';',
           'show-options','-gq','@dots-git-padding',';',
           'list-clients','-f','#{E:@dots-native-enabled}','-F',CLIENT,';',
           'list-panes', '-a', '-f', '#{||:#{session_attached},#{@dots-git-visible}}', '-F', ROW]


def changes(socket, deadline, proc_root=Path('/proc'), drawer=None):
    """Batch global flags, selected directories and activity flags into one read."""
    lines = status.query(socket, deadline, INSPECT + (drawer.inspect if drawer else [])).splitlines()
    base = {b'on': 1, b'2': 2}.get(lines.pop(0) if lines else b'')
    enabled = bool(base and b'@dots-git-provider native' in lines)
    git = enabled or (base and b'@dots-git-row 1' in lines and b'@dots-git-provider off' not in lines)
    mode = next((v for v in ('row','inline') if ('@dots-git-placement '+v).encode() in lines), 'auto')
    padding = next((int(l.split()[1]) for l in lines if re.fullmatch(rb'@dots-git-padding [0-9]+',l)),2)
    clients = {}
    labelled = set()
    if enabled:
        try:
            opts = native.options(native.published())
        except native.ERRORS:
            opts = native.options()
        for line in lines:
            if not re.fullmatch(rb'G \$[0-9]+ [0-9]+ [0-9]+ -?[0-9]+ [0-9]+ [0-9]+',line):
                continue
            _, sid, pid, width, left, right, project = line.decode().split()
            if project == '1':
                labelled.add(sid)
            space = int(width) - int(left) - int(right) - padding
            clients.setdefault(sid, []).append((pid, int(width), max(0, space)))
    spinner = base and b'@dots-agent-spinner 1' in lines
    has_frame = any(line.startswith(b'@dots-codex-frame ') for line in lines)
    sessions, work = {}, {}
    for line in lines:
        if line.startswith((b'@', b'C ', b'G ')):
            continue
        fields, cwd = line.split(b'\t')
        session, attached, actual, owned, dead, focused, activity = fields.split(b' ', 6)
        if not re.fullmatch(rb'\$[0-9]+', session):
            raise ValueError('invalid session')
        if focused == b'1':
            path = os.fsdecode(cwd) if (git and actual != b'off' and attached != b'0'
                                        and dead == b'0' and cwd.startswith(b'/')) else ''
            sessions[session.decode()] = actual, owned == b'1', path
        if spinner and attached != b'0' and dead == b'0':
            (window, pid, state, pane), = status.parse_inventory(activity)
            if state in ('working', 'thinking'):
                work[pane] = dict(window=window, pane=pane, pid=pid, harness='')

    for sid in display.frames.keys()-sessions.keys():
        display.frames.pop(sid,None)
        display.fits.pop(sid,None)
    candidates = set(work)
    records = {}
    if drawer:
        try:
            drawer.prepare(socket, (line for line in lines if line.startswith(b'C ')), work)
        except (IndexError, KeyError, TypeError, *ERRORS):
            drawer.frames.clear()
            drawer.next_frame = float('inf')
            drawer = None
    # Share a single process scan between window and drawer candidates.
    if work:
        try:
            records = status.processes(proc_root, deadline)
            status.agent_owners(socket if drawer else None, deadline, work, records, proc_root)
        except ERRORS:
            work.clear()
    moving = any(pane in candidates and row['harness'] == 'codex' for pane, row in work.items())

    commands, add, repositories, layouts = [], [], {}, {}
    for session, (actual, owned, path) in sessions.items():
        status.remaining(deadline)
        if enabled and session not in clients:
            path = ''
        if path and path not in repositories:
            try:
                repositories[path] = native.observe(path,opts) if enabled else gitmux.repository(path) is not None
            except (OSError, ValueError, RuntimeError):
                repositories[path] = False
        visible = repositories.get(path, False)
        if enabled:
            attached = clients.get(session,[])
            data = repositories.get(path)
            if data and session in labelled:
                # Other sessions may be displaying this same snapshot without
                # a managed project heading. Leave the shared result intact.
                active, *others = data['repositories']
                data = dict(data, repositories=[dict(active, host=None), *others])
            visible = display.place(session,attached,data,opts,mode,owned)
            layouts[session] = attached, data, visible
        elif session in display.frames:
            display.frames.pop(session,None)
            display.fits.pop(session,None)
        if owned and (not visible or actual not in (b'2', b'3')):
            commands.append(['set-option', '-uqt', session, '@dots-git-visible'])
            if actual in (b'2', b'3'):
                commands.append(['set-option', '-ut', session, 'status'])
        elif owned and actual != str(base + 1).encode():
            commands.append(['set-option', '-t', session, 'status', str(base + 1)])
        elif visible and not owned:
            add.append(session)
    protected = set()
    if add:
        # A local status can equal the inherited value. Query only on entry,
        # and let -o guard a concurrent override before claiming ownership.
        local = status.query(socket, deadline, batch(
            ['show-options', '-qt', session, '-F', '#{session_id}', 'status'] for session in add))
        protected = set(local.decode('ascii').splitlines())
        for session in add:
            if session not in protected:
                commands.extend([['set-option', '-ot', session, 'status', str(base + 1)],
                                 ['set-option', '-t', session, '@dots-git-visible', '1']])
    for session, (attached, data, visible) in layouts.items():
        # A local height prevents an extra row. Condense to the actual inline
        # budget even when the user normally prefers a dedicated row.
        commands.extend(display.render(session,attached,data,opts,visible and session not in protected,padding,mode))
    if has_frame and not moving:
        commands.append(['set-option', '-guq', '@dots-codex-frame'])
    if drawer:
        try:
            commands.extend(drawer.update(socket, deadline, work, records))
        except (IndexError, KeyError, TypeError, *ERRORS):
            drawer.frames.clear()
            drawer.next_frame = float('inf')
    return commands, moving


def batch(commands):
    args = []
    for command in commands:
        if args:
            args.append(';')
        args.extend(command)
    return args


def watch(socket):
    info = Path(socket).lstat()
    if not os.path.isabs(socket) or not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
        return
    key = status.socket_key(socket)
    with Cache('bar-control', key).locked():
        appearance = Appearance(spinner='nerd-font')
        drawer = None
        if os.environ.get('TERMUX_VERSION'):
            try:
                from drawer import Drawer
                from termux_title import app_pid
                if app_pid():
                    drawer = Drawer(status)
            except ImportError:
                pass
        frame, moving, next_poll, next_window = 0, False, 0, 0
        while status.socket_key(socket) == key:
            now = time.monotonic()
            deadline = now + status.TIMEOUT
            try:
                commands = []
                if now >= next_poll:
                    commands, moving = changes(socket, deadline, drawer=drawer)
                    next_poll = now + POLL
                # Coalesce close deadlines so the default 400 ms drawer
                # animation can ride every other 200 ms window update.
                if moving and now + .01 >= next_window:
                    commands.append(['set-option', '-g', '@dots-codex-frame', appearance.spinner(frame, True)])
                    frame += 1
                    next_window = now + FRAME
                if drawer:
                    commands.extend(drawer.draw(now))
                if commands and status.socket_key(socket) == key:
                    status.query(socket, deadline, batch(commands))
            except ERRORS:
                display.frames.clear()
                moving = False
                next_poll = now + POLL
                if drawer:
                    drawer.frames.clear()
                    drawer.next_frame = float('inf')
                # A stopped server can leave its socket behind. A deadline
                # alone only tells us tmux was busy, so poll it again.
                try:
                    status.query(socket, time.monotonic() + status.TIMEOUT,
                                 ['display-message', '-p', '#{pid}'])
                except (TimeoutError, subprocess.TimeoutExpired):
                    next_poll = 0
            wake = min(next_poll or now + POLL, next_window if moving else float('inf'),
                       drawer.next_frame if drawer else float('inf'))
            time.sleep(max(.025, wake - time.monotonic()))


if __name__ == '__main__' and os.name == 'posix' and len(sys.argv) == 2:
    try:
        watch(sys.argv[1])
    except ERRORS:
        pass  # A reload can race another owner or a closing server.
