#!/usr/bin/env python3
"""Report foreground Codex windows and local Codex client presence."""
import os
import hashlib
import json
from pathlib import Path
import re
import selectors
import signal
import subprocess
import sys
import time


TIMEOUT = 1.0
MAX_INVENTORY = 131072
MAX_PANES = 2048
MAX_PROCESSES = 8192
MAX_STAT = 4096
MAX_ROLE_BYTES = 16384
# Global CLI options whose separate value must never be mistaken for a subcommand.
VALUE_OPTIONS = frozenset(b'-c --config --enable --disable --remote --remote-auth-token-env '
                          b'-i --image -m --model --local-provider -p --profile -s --sandbox '
                          b'-C --cd --add-dir -a --ask-for-approval'.split())
# Bare prompts and session commands (including exec and review) are clients.
NONCLIENT_COMMANDS = frozenset(b'app-server app-server-proxy exec-server mcp-server remote-control '
                               b'login logout mcp plugin completion update doctor sandbox debug '
                               b'apply a queue archive delete migrate-rollouts migrate-nfs-db '
                               b'unarchive features help'.split())
# Reduce untrusted titles to flags inside tmux; never transport their text.
INVENTORY = ('#{window_id} #{pane_id} #{pane_pid} '
             '#{m/r:(^|[|] *)Working([.]*|…)( *[|]|$),#{pane_title}} '
             '#{m/r:(^|[|] *)(Waiting([.]*|…)|[[] [!.] []] Action Required)( *[|]|$),#{pane_title}}')
ROW = re.compile(r'(@[0-9]+) (%[0-9]+) ([1-9][0-9]*) ([01]) ([01])\Z')
STATE_PRIORITY = {'idle': 0, 'waiting': 1, 'working': 2}


def remaining(deadline):
    value = deadline - time.monotonic()
    if value <= 0:
        raise TimeoutError('status deadline')
    return value


def inventory(socket, deadline, fmt=INVENTORY, parser=None):
    process = subprocess.Popen(['tmux', '-S', socket, 'list-panes', '-a',
                                '-f', '#{==:#{pane_dead},0}', '-F', fmt],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        output = bytearray()
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while True:
                if not selector.select(remaining(deadline)):
                    continue
                chunk = os.read(process.stdout.fileno(), 4096)
                if not chunk:
                    break
                output.extend(chunk)
                if len(output) > MAX_INVENTORY:
                    raise ValueError('oversized inventory')
        if process.wait(timeout=remaining(deadline)):
            raise ValueError('inventory unavailable')
        return (parser or parse_inventory)(bytes(output))
    finally:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        process.stdout.close()


def parse_inventory(raw):
    if len(raw) > MAX_INVENTORY:
        raise ValueError('oversized inventory')
    rows = raw.decode('ascii').splitlines()
    if len(rows) > MAX_PANES:
        raise ValueError('too many panes')
    panes = {}
    for row in rows:
        match = ROW.fullmatch(row)
        if not match:
            raise ValueError('invalid inventory')
        window, pane, pid, working, waiting = match.groups()
        # A blocked pane can retain a Working field; explicit waiting wins here.
        state = 'waiting' if waiting == '1' else 'working' if working == '1' else 'idle'
        record = (window, int(pid), state)
        if pane in panes and panes[pane] != record:
            raise ValueError('conflicting pane')
        panes[pane] = record  # Linked windows may repeat identical panes.
    return list(panes.values())


def parse_stat(raw):
    if len(raw) > MAX_STAT:
        raise ValueError('oversized process record')
    opening, closing = raw.index(b'('), raw.rindex(b')')
    fields = raw[closing + 1:].split()
    # comm can contain spaces, parentheses and newlines. No argv or environment.
    return dict(pid=int(raw[:opening]), name=raw[opening + 1:closing],
                state=fields[0], group=int(fields[2]), tty=int(fields[4]),
                foreground=int(fields[5]))


def processes(proc_root, deadline):
    if not hasattr(os, 'getuid'):
        raise OSError('procfs unsupported')
    uid, records, count = os.getuid(), {}, 0
    for directory in proc_root.iterdir():
        remaining(deadline)
        if not directory.name.isascii() or not directory.name.isdecimal():
            continue
        try:
            if directory.stat().st_uid != uid:
                continue
            count += 1
            if count > MAX_PROCESSES:
                raise ValueError('too many processes')
            with (directory / 'stat').open('rb') as stream:
                record = parse_stat(stream.read(MAX_STAT + 1))
            if record['pid'] != int(directory.name):
                raise ValueError('process identity changed')
            records[record['pid']] = record
        except (FileNotFoundError, ProcessLookupError):
            continue  # Normal exit races; all other failures clear the snapshot.
    remaining(deadline)
    return records


def client_invocation(raw):
    """Classify only the primary CLI operation; option values and prompts are private."""
    complete = len(raw) <= MAX_ROLE_BYTES and raw.endswith(b'\0')
    fields = raw[:MAX_ROLE_BYTES].split(b'\0')
    tail = fields.pop()
    arguments = iter(fields)
    if next(arguments, b'').rsplit(b'/', 1)[-1] != b'codex':
        return False
    for argument in arguments:
        if argument in VALUE_OPTIONS:
            if next(arguments, None) is None:
                return False
        elif argument in (b'-h', b'--help', b'-V', b'--version') or argument.startswith(b'--codex-run-as-'):
            return False
        elif argument == b'--':
            return True
        elif not argument.startswith(b'-') or argument == b'-':
            return argument not in NONCLIENT_COMMANDS
    if len(raw) > MAX_ROLE_BYTES and tail and not tail.startswith(b'-'):
        # A long initial prompt is still a client once it cannot be a subcommand.
        return not any(command.startswith(tail) for command in NONCLIENT_COMMANDS)
    return complete


def has_client(records, proc_root, deadline):
    uid = os.getuid()
    for record in records.values():
        if record['name'] != b'codex' or record['state'] in (b'Z', b'X', b'x'):
            continue
        if time.monotonic() >= deadline:
            break
        try:
            with (proc_root / str(record['pid']) / 'cmdline').open('rb') as stream:
                if os.fstat(stream.fileno()).st_uid != uid:
                    continue  # The PID may have been reused since the stat inventory.
                if client_invocation(stream.read(MAX_ROLE_BYTES + 1)):
                    return time.monotonic() < deadline
        except OSError:
            continue  # Exited or unreadable candidates cannot establish presence.
    return False


def render(panes, records):
    inactive = (b'T', b't', b'Z', b'X', b'x')
    foreground = {(record['group'], record['tty']) for record in records.values()
                  if record['name'] == b'codex' and record['state'] not in inactive
                  and record['tty'] != 0 and record['group'] > 0}
    windows = {}
    for window, pid, state in panes:
        parent = records.get(pid)
        if (parent is None or parent['state'] in inactive
                or (parent['foreground'], parent['tty']) not in foreground):
            continue
        # Across separate panes, any actual Working pane wins over waiting.
        windows[window] = max(windows.get(window, 'idle'), state, key=STATE_PRIORITY.__getitem__)
    tokens = [window + ':' + windows[window]
              for window in sorted(windows, key=lambda value: int(value[1:]))]
    return '|' + '|'.join(tokens) + '|' if tokens else ''


def alert_root():
    if os.name == 'nt':
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'lib/dots'))
        from codex_attention import root
        return root()
    root = Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / 'dots/codex-alerts'
    if not root.is_absolute():
        raise ValueError('state root must be absolute')
    return root


def socket_key(socket):
    # A replaced server at the same pathname must not inherit old attention.
    info = Path(socket).stat()
    return hashlib.sha256(f'{socket}:{info.st_dev}:{info.st_ino}'.encode()).hexdigest()


def attention(socket, result):
    """Read only a small worker snapshot; never start workers or send alerts."""
    try:
        path = alert_root() / (socket_key(socket) + '.json')
        with path.open('rb') as stream:
            raw = stream.read(32769)
        if len(raw) > 32768:
            return ''
        doc = json.loads(raw)
        if not 0 <= time.time() - doc['time'] <= 15:
            return ''
        windows = {token.split(':')[0] for token in result.split('|') if token}
        alerted = {window for window in doc['windows'] if isinstance(window,str) and window in windows}
        questions = {window for window in doc.get('questions',[]) if isinstance(window,str) and window in windows}
        types = doc.get('alert_types',{})
        if not isinstance(types,dict):return ''
        return (''.join(window+':attention|' for window in sorted(alerted))
                + ''.join(window+':finished|' for window in sorted(alerted-questions) if types.get(window)=='finished')
                + ''.join(window+':question|' for window in sorted(questions)))
    except (OSError, ValueError, KeyError, TypeError):
        return ''


def status(socket, proc_root=Path('/proc')):
    try:
        deadline = time.monotonic() + TIMEOUT
        panes = inventory(socket, deadline)
        records = processes(proc_root, deadline)
        result = render(panes, records)
        remaining(deadline)
        if result:
            result += attention(socket, result)
        if has_client(records, proc_root, deadline):
            result = (result or '|') + 'codex-client|'
        return result
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return ''


if __name__ == '__main__':
    # A newline clears tmux's previous successful value after failure or exit.
    print(status(sys.argv[1]) if len(sys.argv) == 2 else '')
