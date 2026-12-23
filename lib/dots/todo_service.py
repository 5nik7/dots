"""Explicit, user-owned Todo sync registration and Codex hook lifecycle."""
import base64
import json
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

from platform_info import detect, termux_prefix
from todo_core import Store, digest, parents_safe, open_nofollow, state_root, config_root


NAME = 'dots-todo-sync'
WORKER = Path(__file__).resolve().with_name('todo_worker.py')
EVENTS = ('SessionStart', 'UserPromptSubmit', 'PostToolUse', 'Stop', 'Interrupt')
LIMIT = 1024 * 1024


def _read(path):
    parents_safe(path)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT or
            os.name != 'nt' and (info.st_uid != os.getuid() or info.st_mode & 0o022)):
        raise ValueError('Unsafe Todo service file: ' + str(path))
    with os.fdopen(open_nofollow(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0)), 'rb') as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError('Todo service input changed while opening')
        data = stream.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError('Oversized Todo service file')
        return data.decode('utf-8')


def _object(text):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError('Duplicate configuration key')
        return obj
    try:
        data = json.loads(text, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise ValueError('Invalid Todo service receipt or hook configuration') from None
    if not isinstance(data, dict):
        raise ValueError('Expected a configuration object')
    return data


def _receipt():
    return state_root() / 'todo/sync-service.json'


def hooks_enabled():
    """The hook path never contacts a service manager or initializes state."""
    try:
        data = _object(_read(_receipt()) or '{}')
        return (data.get('owner') == NAME and data.get('schema') == 1 and
                data.get('worker') == str(WORKER) and data.get('enabled') is True)
    except (OSError, ValueError):
        return False


def _settings():
    values = {}
    for key in ('CODEX_HOME', 'CODEX_TERMUX_CONFIG', 'CODEX_TERMUX_DATA_DIR',
                'XDG_STATE_HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME'):
        if os.environ.get(key):
            value = Path(os.environ[key]).expanduser()
            if not value.is_absolute() or '..' in value.parts:
                raise ValueError(key + ' must be an absolute path')
            values[key] = str(value)
    port = os.environ.get('CODEX_TERMUX_RUNIT_PORT')
    if port:
        if not port.isdecimal() or not 1 <= int(port) <= 65535:
            raise ValueError('Invalid Termux runit port')
        values['CODEX_TERMUX_RUNIT_PORT'] = str(int(port))
    return values


def _hook_groups(command):
    return {event: dict(hooks=[dict(type='command', command=command, timeout=3)],
                       **({'matcher': '^update_plan$'} if event == 'PostToolUse' else {}))
            for event in EVENTS}


def _hooks(original, command, installed, remove):
    doc = _object(original) if original is not None else {}
    table = doc.setdefault('hooks', {})
    if not isinstance(table, dict):
        raise ValueError('Invalid Codex hook groups')
    required = _hook_groups(command)
    for event, groups in list(table.items()):
        if not isinstance(groups, list):
            raise ValueError('Invalid Codex hook group')
        matches = []
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get('hooks'), list):
                raise ValueError('Invalid Codex hook group')
            for handler in group['hooks']:
                if not isinstance(handler, dict):
                    raise ValueError('Invalid Codex hook handler')
                if command in (handler.get('command'), handler.get('commandWindows')):
                    matches.append(group)
        if matches and (not installed or event not in required or matches != [required[event]]):
            raise ValueError('Unowned, duplicate or modified Todo hook. Review hooks.json.')
    for event, group in required.items():
        groups = table.setdefault(event, [])
        if installed:
            if group not in groups:
                raise ValueError('Todo hook changed or missing. Review hooks.json.')
            if remove:
                groups.remove(group)
                if not groups:
                    del table[event]
        else:
            groups.append(group)
    if installed and not remove:
        return original
    text = json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    if len(text.encode()) > LIMIT:
        raise ValueError('Codex hook configuration too large')
    return text


def _run(argv, *, env=None, check=True):
    try:
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                                env=env, timeout=12)
    except (OSError, subprocess.SubprocessError):
        raise ValueError('Todo service manager unavailable or timed out') from None
    if check and result.returncode:
        raise ValueError('Todo service manager refused the operation')
    return result.returncode, result.stdout.decode('utf-8', errors='replace').strip()


def _unit(argv, settings):
    def quote(value):
        return '"' + value.replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%') + '"'
    env = ''.join('Environment=' + quote(k + '=' + v) + '\n' for k, v in settings.items())
    command = ' '.join(quote(v.replace('$', '$$')) for v in argv)
    return ('[Unit]\nDescription=Dots Todo sync\n[Service]\n' + env +
            'ExecStart=' + command + '\nRestart=on-failure\nRestartSec=5\n')


def _encoded(script):
    return base64.b64encode(script.encode('utf-16-le')).decode('ascii')


def _powershell(argv, settings):
    def quote(value):
        return "'" + value.replace("'", "''") + "'"
    script = ''.join('$env:' + k + '=' + quote(v) + '\n' for k, v in settings.items())
    script += '& ' + ' '.join(map(quote, argv)) + '\nexit $LASTEXITCODE'
    return '-NoProfile -NonInteractive -EncodedCommand ' + _encoded(script)


# Task Scheduler's COM API works with inbox PowerShell 5.1. Use a per-SID
# logon trigger, interactive token and least privilege. Never update by name alone.
_TASK = r"""
$ErrorActionPreference='Stop'
$p = ConvertFrom-Json $env:DOTS_TODO_TASK
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
function Get-AccountSid([string]$identity) {
    if ($identity -match '^S-1-') { return $identity }
    return ([Security.Principal.NTAccount]::new($identity)).Translate([Security.Principal.SecurityIdentifier]).Value
}
$name = 'dots-todo-sync-' + $sid
$scheduler = New-Object -ComObject Schedule.Service
$scheduler.Connect()
$folder = $scheduler.GetFolder('\')
$task = $null
try { $task = $folder.GetTask($name) } catch {
    if ($_.Exception.HResult -ne -2147024894) { throw }
}
if ($task) {
    $d = $task.Definition
    if ($d.RegistrationInfo.Description -cne 'Dots Todo sync' -or
        (Get-AccountSid $d.Principal.UserId) -ne $sid -or $d.Principal.RunLevel -ne 0 -or
        $d.Principal.LogonType -ne 3 -or $d.Actions.Count -ne 1 -or
        $d.Actions.Item(1).Type -ne 0 -or $d.Actions.Item(1).Path -ne $p.exe -or
        $d.Actions.Item(1).Arguments -cne $p.args -or $d.Actions.Item(1).WorkingDirectory -or
        $d.Triggers.Count -ne 1 -or $d.Triggers.Item(1).Type -ne 9 -or
        (Get-AccountSid ($d.Triggers.Item(1).UserId)) -ne $sid) { throw 'task changed' }
}
if ($p.op -eq 'status') {
    if (!$task) { 'absent' } else { "$([int]$d.Triggers.Item(1).Enabled) $([int]($task.State -eq 4))" }
    exit 0
}
if ($p.op -eq 'create') {
    if ($task) { throw 'task exists' }
    $d = $scheduler.NewTask(0)
    $d.RegistrationInfo.Description = 'Dots Todo sync'
    $d.Principal.UserId = $sid
    $d.Principal.LogonType = 3
    $d.Principal.RunLevel = 0
    $d.Settings.ExecutionTimeLimit = 'PT0S'
    $d.Settings.RestartInterval = 'PT1M'
    $d.Settings.RestartCount = 3
    $d.Settings.DisallowStartIfOnBatteries = $false
    $d.Settings.StopIfGoingOnBatteries = $false
    $trigger = $d.Triggers.Create(9)
    $trigger.UserId = $sid
    $action = $d.Actions.Create(0)
    $action.Path = $p.exe
    $action.Arguments = $p.args
    $task = $folder.RegisterTaskDefinition($name,$d,2,$sid,$null,3)
} elseif (!$task) { throw 'task missing' }
if (($p.op -in 'disable','stop','uninstall') -and ($task.State -in 2,4)) { $task.Stop(0) }
if ($p.op -in 'enable','disable') {
    $d.Triggers.Item(1).Enabled = ($p.op -eq 'enable')
    $task = $folder.RegisterTaskDefinition($name,$d,4,$sid,$null,3)
}
if ($p.op -in 'create','enable','start') {
    try { $null = $task.Run($null) } catch {
        if ($p.op -eq 'create') { $folder.DeleteTask($name,0) }
        throw
    }
}
if ($p.op -eq 'uninstall') { $folder.DeleteTask($name,0) }
"""


class Manager:
    def __init__(self, platform, argv, settings):
        self.platform = platform
        self.running = None
        self.backend = 'foreground'
        self.files = {}
        self.registration = self.link = self.down = None
        self.argv = argv
        self.settings = settings
        if platform == 'termux':
            prefix = Path(termux_prefix(os.environ))
            root = Path(os.environ.get('SVDIR') or prefix / 'var/service')
            self.exe = shutil.which('sv')
            if not self.exe or not root.is_dir():
                return
            if not root.is_absolute() or not prefix.is_absolute() or '..' in root.parts:
                raise ValueError('Invalid Termux service root')
            self.backend = 'runit'
            self.directory = state_root() / 'todo/runit' / NAME
            self.down = self.directory / 'down'
            self.registration, self.link = root / NAME, self.directory
            shell = str(prefix / 'bin/sh')
            if any(c.isspace() for c in shell):
                raise ValueError('Invalid runit interpreter path')
            env = ''.join('export ' + key + '=' + shlex.quote(v) + '\n' for key, v in settings.items())
            self.files[self.directory / 'run'] = '#!' + shell + '\n' + env + 'exec ' + shlex.join(argv) + '\n'
        elif platform in ('linux', 'wsl'):
            self.exe = shutil.which('systemctl')
            if not self.exe:
                return
            self.unit = config_root() / 'systemd/user' / (NAME + '.service')
            code, result = _run([self.exe, '--user', 'show', self.unit.name,
                                 '--property=LoadState,ActiveState,FragmentPath,DropInPaths'], check=False)
            state = dict(line.split('=', 1) for line in result.splitlines() if '=' in line)
            if code and 'LoadState' not in state:
                return
            if (state.get('DropInPaths') or state.get('FragmentPath') not in (None, '', str(self.unit))
                    or state.get('LoadState') not in ('loaded', 'not-found')):
                raise ValueError('Conflicting Todo systemd service or drop-in')
            self.backend = 'systemd'
            self.running = state.get('ActiveState') in ('active', 'activating', 'reloading')
            self.files[self.unit] = _unit(argv, settings)
            self.registration = self.unit.parent / 'default.target.wants' / self.unit.name
            self.link = self.unit
        elif platform == 'windows':
            self.exe = shutil.which('powershell.exe')
            if self.exe:
                self.backend = 'task-scheduler'

    def task(self, op):
        spec = dict(op=op, exe=self.exe, args=_powershell(self.argv, self.settings))
        return _run([self.exe, '-NoProfile', '-NonInteractive', '-EncodedCommand', _encoded(_TASK)],
                    env=dict(os.environ, DOTS_TODO_TASK=json.dumps(spec)))[1]

    def check_runit(self):
        # runsv executes adjacent finish/log helpers without consulting the run
        # script. Only runsv's own status directory may survive an uninstall.
        parents_safe(self.directory / 'run')
        parents_safe(self.registration)
        if not self.directory.exists():
            return
        status = self.directory / 'supervise'
        for path in (self.directory, status):
            if not os.path.lexists(path):
                continue
            info = path.lstat()
            if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o022):
                raise ValueError('Unsafe Todo runit service directory')
        if any(p.name not in ('run', 'down', 'supervise') for p in self.directory.iterdir()):
            raise ValueError('Unowned file in the Todo runit service directory')
        if status.exists():
            for path in status.iterdir():
                try:
                    info = path.lstat()
                except FileNotFoundError:
                    continue  # runsv publishes transient status snapshots here.
                expected = stat.S_ISFIFO if path.name in ('control', 'ok') else stat.S_ISREG
                if (not expected(info.st_mode) or info.st_nlink != 1 or
                        info.st_uid != os.getuid() or info.st_mode & 0o022):
                    raise ValueError('Unsafe Todo runit supervision state')

    def probe(self, installed, enabled):
        if self.backend == 'systemd' and not installed and self.running:
            raise ValueError('Unowned Todo systemd service is active')
        if self.backend == 'task-scheduler':
            state = self.task('status')
            if installed and state in ('0 0', '0 1', '1 0', '1 1') and bool(int(state[0])) == enabled:
                self.running = bool(int(state[2]))
            elif installed or state != 'absent':
                raise ValueError('Conflicting or missing Todo scheduled task')
        if self.backend == 'runit':
            self.check_runit()
        if self.backend == 'runit' and installed:
            code, result = _run([self.exe, 'status', str(self.directory)], check=False)
            if not code and result.startswith(('run:', 'down:')):
                self.running = result.startswith('run:')

    def control(self, action, installed):
        if self.backend == 'task-scheduler':
            self.task('create' if not installed else action)
        elif self.backend == 'systemd':
            if action in ('enable', 'disable', 'uninstall'):
                _run([self.exe, '--user', 'daemon-reload'])
            if action != 'uninstall':
                _run([self.exe, '--user', 'start' if action in ('enable', 'start') else 'stop', self.unit.name])
        elif self.backend == 'runit' and action != 'uninstall':
            if not installed:
                # runsvdir discovers the newly published link on its next scan.
                until = time.monotonic() + 6
                while not (self.directory / 'supervise/ok').exists() and time.monotonic() < until:
                    time.sleep(.1)
            _run([self.exe, '-w', '5', 'start' if action in ('enable', 'start') else 'stop', str(self.directory)])


class Changes:
    """Collect guarded files only. Runtime control is reported separately."""
    def __init__(self):
        self.guards = {}
        self.ops = []

    def read(self, path):
        text = _read(path)
        self.guards[str(path)] = digest(path)
        if text != _read(path):
            raise ValueError('Todo service inputs changed during inspection')
        return text

    def file(self, path, old, new):
        if self.read(path) != old:
            raise ValueError('Conflicting or modified Todo service file: ' + str(path))
        if old != new:
            self.ops.append(dict(path=str(path), **({'delete': True} if new is None else {'text': new})))

    def link(self, path, target, old, new):
        parents_safe(path)
        def verify():
            if ((old and (not path.is_symlink() or os.readlink(path) != str(target))) or
                    (not old and os.path.lexists(path))):
                raise ValueError('Conflicting or modified Todo service registration: ' + str(path))
        verify()
        self.guards[str(path)] = digest(path)
        verify()
        if old != new:
            if new:
                self.ops.append(dict(path=str(path), link=str(target)))
            else:
                self.ops.insert(0, dict(path=str(path), delete=True))

    def apply(self, store, action, identity):
        previous = os.umask(0o077)
        try:
            with tempfile.TemporaryDirectory(prefix='dots-todo-') as temp:
                for op in self.ops:
                    if Path(op['path']).name == 'run' and 'text' in op:
                        # Store's source operation preserves the executable bit.
                        source = Path(temp) / 'run'
                        source.write_text(op.pop('text'), encoding='utf-8', newline='\n')
                        source.chmod(0o700)
                        op['source'] = str(source)
                        self.guards[str(source)] = digest(source)
                return store.apply('todo-service-' + action, self.ops, self.guards,
                                   identity=identity, retain=True).get('id')
        finally:
            os.umask(previous)


def _original_hooks(store, identity, path, merged):
    """Restore exact prior bytes when no other hook has changed since setup."""
    first = store.load(identity)
    if first['action'] != 'todo-service-enable' or first['status'] != 'complete':
        raise ValueError('Todo hook setup record is missing')
    for i, entry in enumerate(first['operations']):
        if entry['path'] != str(path):
            continue
        if digest(path) == entry['after']:
            if entry['before'] is None:
                return None
            before = store.payload(identity, i, 'before', entry)
            if digest(before) != entry['before']:
                raise ValueError('Todo hook recovery data changed')
            return _read(before)
        return merged
    raise ValueError('Todo hook file does not match the setup record')


def _restore_running(manager, installed, enabled):
    """Reconcile the owned manager after a failed operation, without recreating a task."""
    if manager.backend == 'systemd':
        _run([manager.exe, '--user', 'daemon-reload'])
    if not installed:
        return
    current = Manager(manager.platform, manager.argv, manager.settings)
    if current.backend != manager.backend or current.registration != manager.registration:
        raise ValueError('Todo service manager changed during recovery')
    if current.backend == 'task-scheduler':
        state = current.task('status')
        if state not in ('0 0', '0 1', '1 0', '1 1'):
            raise ValueError('Missing Todo scheduled task during recovery')
        if bool(int(state[0])) != enabled:
            current.control('enable' if enabled else 'disable', True)
    current.probe(True, enabled)
    if manager.running is not None and current.running != manager.running:
        current.control('start' if manager.running else 'stop', True)


def manage(action, *, dry_run=False, yes=False):
    if action not in ('enable', 'disable', 'start', 'stop', 'status', 'uninstall'):
        raise ValueError('Unknown Todo service action')
    if action != 'status' and not (yes or dry_run):
        raise ValueError('Todo service changes require --yes or --dry-run')
    platform = detect()['platform']
    settings = _settings()
    hooks = Path(settings.get('CODEX_HOME', Path.home() / '.codex')) / 'hooks.json'
    argv = [os.path.abspath(sys.executable), '-B', str(WORKER)]
    if any(ord(c) < 32 for word in [*argv, *settings.values()] for c in word):
        raise ValueError('Unsupported control character in Todo service settings')
    manager = Manager(platform, argv, settings)
    if platform == 'windows':
        command = 'powershell.exe ' + _powershell(argv + ['hook'], settings)
    else:
        # Codex can launch hooks with a different environment than the manager.
        assignments = ''.join(k + '=' + shlex.quote(v) + ' ' for k, v in settings.items())
        command = assignments + shlex.join(argv + ['hook'])
    store = Store(state_root())
    changes = Changes()
    raw = changes.read(_receipt())
    installed = raw is not None
    previous = _object(raw) if installed else {}
    enabled = previous.get('enabled', False)
    identity = uuid.uuid4().hex
    receipt = dict(schema=1, owner=NAME, worker=str(WORKER), python=argv[0], platform=platform,
                   backend=manager.backend, hooks=str(hooks), settings=settings,
                   registration=str(manager.registration) if manager.registration else None,
                   setup=previous.get('setup', identity), enabled=enabled)
    if installed and (previous != receipt or type(enabled) is not bool or
                      not isinstance(receipt['setup'], str) or len(receipt['setup']) != 32 or
                      any(c not in '0123456789abcdef' for c in receipt['setup'])):
        raise ValueError('Todo service ownership, environment or backend changed. Review the installation.')
    if action in ('start', 'stop') and manager.backend == 'foreground':
        raise ValueError('Background supervision unavailable. Use todo service foreground.')
    if action in ('start', 'stop') and not installed:
        raise ValueError('Enable the Todo service first')
    result = dict(schema=1, action=action, platform=platform, backend=manager.backend,
                  installed=installed, enabled=enabled, running=None, changes=[], transaction=None,
                  dry_run=dry_run, status='unchanged', hook_trust='review /hooks')
    if manager.backend == 'foreground':
        result['guidance'] = 'Use todo service foreground for synchronization.'
    if not installed and action != 'enable':
        return result
    manager.probe(installed, enabled)
    keep = action != 'uninstall'
    enable = action == 'enable' or (enabled and action not in ('disable', 'uninstall'))
    if action in ('start', 'enable'):
        changes.guards[str(WORKER)] = digest(WORKER)
        if WORKER.is_symlink() or not WORKER.is_file():
            raise ValueError('Missing Todo sync worker')
    original = changes.read(hooks)
    merged = _hooks(original, command, installed, not keep)
    if not keep:
        merged = _original_hooks(store, receipt['setup'], hooks, merged)
    if merged != original:
        changes.ops.append(dict(path=str(hooks), **({'delete': True} if merged is None else {'text': merged})))
    for path, content in manager.files.items():
        changes.file(path, content if installed else None, content if keep else None)
        if installed and manager.backend == 'runit' and stat.S_IMODE(path.stat().st_mode) != 0o700:
            raise ValueError('Todo runit script permissions changed')
    if manager.down:
        # These siblings can change the service's behavior between preview and
        # publication. Include their expected absence in the Store preflight.
        for name in ('finish', 'log'):
            changes.guards[str(manager.directory / name)] = None
        changes.file(manager.down, '' if installed and not enabled else None, '' if keep and not enable else None)
    receipt['enabled'] = enable
    changes.file(_receipt(), raw, json.dumps(receipt, sort_keys=True) + '\n' if keep else None)
    if manager.registration:
        is_runit = manager.backend == 'runit'
        changes.link(manager.registration, manager.link, installed if is_runit else enabled,
                     keep if is_runit else enable)
    result.update(running=manager.running, changes=[op['path'] for op in changes.ops])
    if action == 'status':
        return result
    running = action in ('enable', 'start')
    control = manager.backend != 'foreground' and (manager.running != running or
                                                  action == 'uninstall' or enabled != enable)
    if not changes.ops and not control:
        return result
    result.update(installed=keep, enabled=enable, running=running if manager.backend != 'foreground' else None,
                  status='planned' if dry_run else 'complete')
    if dry_run:
        return result
    stopped = not keep and manager.running is not False and manager.backend in ('systemd', 'runit')
    if stopped:
        manager.control('stop', True)
    if changes.ops:
        try:
            result['transaction'] = changes.apply(store, action, identity)
        except (ValueError, OSError):
            if stopped and manager.running and all(digest(Path(p)) == want for p, want in changes.guards.items()):
                _restore_running(manager, installed, enabled)
            raise
    if control:
        try:
            manager.control(action, installed)
        except ValueError as error:
            if not result['transaction']:
                raise
            ops, guards, catalogs = store.inverse(identity)
            store.apply('todo-service-rollback', ops, guards, retain=True, catalogs=catalogs)
            try:
                _restore_running(manager, installed, enabled)
            except (OSError, ValueError):
                raise ValueError('Todo service files were rolled back. Runtime recovery failed. '
                                 'Inspect the service manager before retrying.') from error
            raise ValueError('Todo service control failed. File changes were rolled back. '
                             'Check the service manager for runtime state.') from error
    return result

