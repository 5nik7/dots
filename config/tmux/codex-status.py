#!/usr/bin/env python3
"""Report foreground agent windows and independent local Codex client presence."""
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


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / 'lib/dots'))
try:
    import codex_attention as topology
except ImportError:
    topology = None  # Legacy standalone installs still show foreground activity.


TIMEOUT = 1.0
MAX_INVENTORY = 131072
MAX_PANES = 2048
MAX_PROCESSES = 8192
MAX_STAT = 4096
MAX_ROLE_BYTES = 16384
MAX_PLAN_PANES = 32
PLAN_TIMEOUT = .20
# Global CLI options whose separate value must never be mistaken for a subcommand.
VALUE_OPTIONS = frozenset(b'-c --config --enable --disable --remote --remote-auth-token-env '
                          b'-i --image -m --model --local-provider -p --profile -s --sandbox '
                          b'-C --cd --add-dir -a --ask-for-approval'.split())
# Bare prompts and session commands (including exec and review) are clients.
NONCLIENT_COMMANDS = frozenset(b'app-server app-server-proxy exec-server mcp-server remote-control '
                               b'login logout mcp plugin completion update doctor sandbox debug '
                               b'apply a queue archive delete migrate-rollouts migrate-nfs-db '
                               b'unarchive features help'.split())
ACTION_PATTERN = '[[] [!.] []] Action Required'
WAIT_PATTERN = 'Waiting([.]*|…)'


# The window-marker command emits flags only. Full titles stay local to
# a separate query restricted to verified foreground Codex panes.
def title_match(pattern):
    return '#{m/r:(^|[|] *)' + pattern + '( *[|]|$),#{pane_title}}'


def inventory_format(wait):
    return ('#{window_id} #{pane_id} #{pane_pid} ' + title_match('(Working|Thinking)([.]*|…)')
            + ' ' + title_match('(' + wait + '|' + ACTION_PATTERN + ')'))


THINKING = title_match('Thinking([.]*|…)')
INVENTORY = inventory_format(WAIT_PATTERN)
EXTENDED_INVENTORY = INVENTORY + ' ' + THINKING
BACKGROUND_WAIT = title_match(WAIT_PATTERN)
ACTION_REQUIRED = title_match(ACTION_PATTERN)
EDITOR_MODES = 'normal|insert|visual|replace|command|terminal'
EDITOR = '[1-9][0-9]*:(' + EDITOR_MODES + ')'
EDITOR_FIELD = '#{?#{m/r:^' + EDITOR + '$,#{@dots-codex-editor}},#{@dots-codex-editor},-}'
# Accept only a UUID or Codex's exact 29-character clip as the final title field.
UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
SHORT_UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{5}[.]{3}')
TMUX_UUID = '-'.join('[0-9a-f]' * count for count in (8, 4, 4, 4, 12))
TMUX_SHORT_UUID = '-'.join('[0-9a-f]' * count for count in (8, 4, 4, 4, 5)) + '[.][.][.]'
TMUX_IDENTITY = '(' + TMUX_UUID + '|' + TMUX_SHORT_UUID + ')'
THREAD = ('#{?#{m/r:(^|[|] *)' + TMUX_IDENTITY + ' *$,#{pane_title}},'
          '#{s/^.*' + TMUX_IDENTITY + ' *$/\\1/:pane_title},-}')
TODO = '[1-9][0-9]*:[1-9][0-9]*:[0-9a-f]+'
TODO_GUARD = '#{&&:#{@dots-codex-todo},#{m/r:^' + TODO + '$,#{@dots-codex-todo}}}'
TODO_FIELD = '#{?' + TODO_GUARD + ', #{@dots-codex-todo},}'
# Compare the automatic label in tmux. Never export a window name to the scanner.
TODO_VIEW = ('#{?' + TODO_GUARD + ', #{@dots-codex-todo} '
             '#{==:#{@dots-codex-todo-label},#{@dots-codex-todo}:#{window_name}} ' + THREAD + ',}')
# The longer label is a display state only. Keep the alert worker's input
# and acknowledgement signals independent of this descriptive title.
DISPLAY_WAIT = 'Waiting( for background terminal)?([.]*|…)'
DISPLAY_INVENTORY = inventory_format(DISPLAY_WAIT) + ' ' + THINKING
ACTIVITY = ' '.join((DISPLAY_INVENTORY, '#{pane_active}',
                     title_match(DISPLAY_WAIT), ACTION_REQUIRED, EDITOR_FIELD))
VIEW_INVENTORY = ACTIVITY + TODO_VIEW
ROW = re.compile(r'(@[0-9]+) (%[0-9]+) ([1-9][0-9]*) ([01]) ([01])(?: ([01])'
                 r'(?: ([01]) ([01]) ([01]) (-|[1-9][0-9]*:(?:' + EDITOR_MODES + '))'
                 r'(?: (' + TODO + ') ([01]) (' + UUID.pattern + '|' + SHORT_UUID.pattern + r'|-))?)?)?\Z')
STATE_PRIORITY = {'idle': 0, 'waiting': 1, 'thinking': 2, 'working': 3}

# tmux C/r returns only the first matching visible row (one-based), or zero.
# Codex renders a compact footer at narrow widths and a separate selection
# view for the implementation prompt. Keep all text on the tmux side.
# The context percentage is space-aligned or separated by a middle dot.
# #{a:37} avoids display-message treating the percent as a time format.
PLAN_FOOTER = ('#{C/r:^  ( +|.*(  |… | · ))?Plan mode( [(](⇧tab|shift[+]tab) to cycle[)])?'
               '( · IDE context)?(( +| · )[0-9]+#{a:37} context left)?$}')
# Idle Codex can leave blank rows below the composer in a background window.
# Its footer sits three rows below the visible input cursor. Compare in tmux
# because cursor_y is zero-based and C/r returns a one-based row.
PLAN_AT_PROMPT = '#{&&:#{cursor_flag},#{==:#{e|+:#{cursor_y},4},' + PLAN_FOOTER + '}}'
PLAN_CHOOSER = ('#{C/r:^  Implement this plan[?]$} '
                '#{C/r:^(› |  )1[.] Yes, implement this plan( +|$)} '
                '#{C/r:^(› |  )3[.] No, stay in Plan mode( +|$)}')


def remaining(deadline):
    value = deadline - time.monotonic()
    if value <= 0:
        raise TimeoutError('status deadline')
    return value


def inventory(socket, deadline, fmt=INVENTORY, parser=None):
    raw = query(socket, deadline, ['list-panes', '-a', '-f', '#{==:#{pane_dead},0}', '-F', fmt])
    return (parser or parse_inventory)(raw)


def query(socket, deadline, args):
    remaining(deadline)
    process = subprocess.Popen(['tmux', '-S', socket, *args],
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
        return bytes(output)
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
        (window, pane, pid, working, waiting, thinking, active, background, blocked, editor,
         todo, label, thread) = match.groups()
        # Only a background terminal can wait while the harness keeps working.
        # The older inventory lacks that distinction, so retain its precedence.
        state = ('waiting' if waiting == '1' and not (working == background == '1' and blocked == '0')
                 else 'thinking' if thinking == working == '1'
                 else 'working' if working == '1' else 'idle')
        record = (window, int(pid), state)
        if thinking is not None:
            record += (pane,)
        if active is not None:
            record += (active == '1', background == '1' and blocked != '1', blocked == '1', editor)
        if todo:
            record += (todo, label == '1', thread)
        if pane in panes and panes[pane] != record:
            raise ValueError('conflicting pane')
        panes[pane] = record  # Linked windows may repeat identical panes.
    return list(panes.values())


def read_preferences():
    """A long-lived worker must see each newly published preference."""
    from status_styles import read_preferences as read
    return read()


def indicator_enabled(name):
    try:
        options = read_preferences().get('options', {})
        return options.get('indicators', {}).get(name, {}).get('enabled', True) is True
    except (ImportError, AttributeError, OSError, ValueError, RecursionError):
        return False


def plan_enabled():
    return indicator_enabled('plan')


class StaleFooter(RuntimeError):
    """The attached client or its pane changed since the last inventory."""


def plan_signals(socket, deadline, detected, *, enabled=None, idle_footer=False, observed=None,
                 footers=None, client=None):
    """Probe only panes already confirmed by the foreground process check."""
    if not detected or len(detected) > MAX_PLAN_PANES:
        return {}
    if not (plan_enabled() if enabled is None else enabled):
        return {}
    args, requested = [], {}
    for row in detected:
        pane, window, pid = row['pane'], row['window'], row['pid']
        check_prompt = idle_footer and row['state'] == 'idle'
        check_footer = row['state'] in ('working', 'thinking', 'waiting') or check_prompt
        thread = row.get('thread', '')
        check_chooser = footers is None and isinstance(thread, str) and bool(UUID.fullmatch(thread))
        if not check_footer and not check_chooser:
            continue
        if not (re.fullmatch('%[0-9]+', pane) and re.fullmatch('@[0-9]+', window)
                and type(pid) is int and pid > 0):
            return {}
        # Recheck the pane before searching. The worker resolves clipped IDs
        # uniquely first. Confirm its thread again in this same tmux frame.
        guard = ('#{==:#{pane_id} #{window_id} #{pane_pid} #{pane_dead},'
                 + '#{a:37}' + f'{pane[1:]} {window} {pid} 0' + '}')
        mismatch = ''
        if footers is not None and row.get('title_id'):
            # A resume or editor change can leave both the pane and PID intact.
            token, marker = row['title_id'], row['editor_token']
            if (not (token == '-' or UUID.fullmatch(token) or SHORT_UUID.fullmatch(token))
                    or not (marker == '-' or re.fullmatch(EDITOR, marker))):
                raise StaleFooter
            same = '#{==:' + THREAD + ' ' + EDITOR_FIELD + ',' + token + ' ' + marker + '}'
            guard = '#{&&:' + guard + ',' + same + '}'
            mismatch = '0'
        footer = PLAN_FOOTER if check_footer else '0'
        chooser = '0 0 0' if observed is None else '0 0 0 0'
        if check_chooser:
            expected = thread[:29] + '[.][.][.]' if row.get('thread_clipped') else thread
            identity = '#{m/r:(^|[|] *)' + expected + ' *$,#{pane_title}}'
            probe = PLAN_CHOOSER if observed is None else PLAN_CHOOSER + ' 1'
            chooser = '#{?' + identity + ',' + probe + ',' + chooser + '}'
        prompt = PLAN_AT_PROMPT if check_prompt else '0'
        fmt = '#{?' + guard + ',#{pane_id} #{pane_height} ' + footer + ' ' + prompt + ' ' + chooser + ',' + mismatch + '}'
        requested[pane] = (check_footer, check_prompt, check_chooser)
        if args:
            args.append(';')
        args.extend(['display-message', '-p', '-t', pane, '-F', fmt])
    if not args:
        return {}
    if client:
        args.extend([';', 'list-clients', '-F', client[0]])
    try:
        end = time.monotonic() + PLAN_TIMEOUT
        raw = query(socket, min(deadline - .025, end) if deadline is not None else end, args)
        signals, sampled, inspected = {}, set(), set()
        lines = raw.decode('ascii').splitlines()
        if client:
            if ' '.join(client[1]) not in lines:
                raise StaleFooter
            lines = [line for line in lines if line.startswith('%') or line == '0']
        for line in lines:
            if not line:
                continue
            if line == '0' and footers is not None:
                raise StaleFooter
            pane, *numbers = line.split()
            if pane not in requested or not all(value.isdecimal() for value in numbers):
                return {}
            check_footer, check_prompt, check_chooser = requested.pop(pane)
            if observed is not None and (len(numbers) != 7 or numbers[-1] not in ('0', '1')):
                return {}
            matched = observed is None or numbers.pop() == '1'
            height, footer, prompt, title, first, last = map(int, numbers)
            if check_footer and height > 0 and 0 <= footer <= height and prompt in (0, 1):
                inspected.add(pane)
            ready = (check_chooser and matched and 0 < title < first < last <= height
                     and height - title <= 17 and first - title <= 4 and last - first >= 2 and height - last <= 5)
            # An incomplete chooser may be repainting. Only a fully matching
            # chooser or a known absence can resolve a pending Plan choice.
            if ready or (check_chooser and matched and height > 0 and title == first == last == 0):
                sampled.add(pane)
            if ready:
                signals[pane] = 'plan_ready'
            elif (check_footer and 0 < footer <= height
                  and (height - footer <= 2 or (check_prompt and prompt == 1))):
                signals[pane] = 'plan'
        if observed is not None:
            observed.update(sampled)
        if footers is not None:
            footers.update(inspected)
        return signals
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}  # An unavailable optional probe cannot erase ordinary activity.


def parse_stat(raw):
    if len(raw) > MAX_STAT:
        raise ValueError('oversized process record')
    opening, closing = raw.index(b'('), raw.rindex(b')')
    fields = raw[closing + 1:].split()
    # comm can contain spaces, parentheses and newlines. No argv or environment.
    return dict(pid=int(raw[:opening]), name=raw[opening + 1:closing],
                state=fields[0], ppid=int(fields[1]), group=int(fields[2]), sid=int(fields[3]), tty=int(fields[4]),
                starttime=int(fields[19]) if len(fields) > 19 else None,
                foreground=int(fields[5]))


def processes(proc_root, deadline):
    if not hasattr(os, 'getuid'):
        raise OSError('procfs unsupported')
    uid, records, count = os.getuid(), {}, 0
    # Use the directory entries directly. Creating Path instances per PID
    # adds work to every inventory, including the alert worker's.
    with os.scandir(proc_root) as entries:
        for directory in entries:
            remaining(deadline)
            if not directory.name.isascii() or not directory.name.isdecimal():
                continue
            try:
                if directory.stat().st_uid != uid:
                    continue
                count += 1
                if count > MAX_PROCESSES:
                    raise ValueError('too many processes')
                with open(os.path.join(directory.path, 'stat'), 'rb') as stream:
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


INACTIVE = (b'T', b't', b'Z', b'X', b'x')


def editor_identity(marker, records, foreground):
    """Accept only a foreground Neovim child of this pane's Codex process."""
    if not isinstance(marker, str) or marker == '-' or len(marker) > 20 or not re.fullmatch(EDITOR, marker):
        return {}
    pid, mode = marker.split(':')
    process = records.get(int(pid))
    if (not process or process['name'] != b'nvim' or process['state'] in INACTIVE
            or (process['group'], process['tty']) != foreground
            or process['foreground'] != process['group']):
        return {}
    parent = records.get(process.get('ppid'))
    if (not parent or parent['name'] != b'codex' or parent['state'] in INACTIVE
            or (parent['group'], parent['tty']) != foreground
            or parent['foreground'] != parent['group']):
        return {}
    return dict(editor=mode, editor_pid=pid)


def todo_identity(socket, row, records, thread):
    """Verify one Todo launcher and its foreground Codex descendant in the existing inventory."""
    marker = row.get('todo_marker')
    if (not marker or topology is None or not socket or not UUID.fullmatch(thread)
            or not re.fullmatch('[1-9][0-9]{0,9}:[1-9][0-9]{0,19}:[0-9a-f]{64}', marker)):
        return False
    pid, started, _ = marker.split(':')
    pid, started = int(pid), int(started)
    launcher, pane = records.get(pid), records.get(row['pid'])
    if (not launcher or not pane or launcher['state'] in INACTIVE or launcher.get('starttime') != started
            or launcher['tty'] != pane['tty'] or not pane['tty'] or launcher['foreground'] != pane['foreground']):
        return False
    try:
        if marker != topology.todo_marker(socket, row['pane'], thread, pid, started):
            return False
    except OSError:
        return False

    def descends(child, ancestor):
        for _ in range(32):
            if child == ancestor:
                return True
            parent = records.get(child, {}).get('ppid')
            if not parent:
                break
            child = parent
        return False

    return descends(pid, row['pid']) and any(
        client != pid and process['name'] == b'codex' and process['state'] not in INACTIVE
        and process['tty'] == pane['tty'] and process['group'] == pane['foreground'] == process['foreground']
        and descends(client, pid) for client, process in records.items())


def external_panes(socket, rows, records, deadline):
    """Only the optional adapter can attest a Claude or Pi foreground process."""
    if not (HERE / 'harness_events.py').is_file():
        return []
    try:
        from harness_events import panes
        return panes(socket, rows, records, deadline=deadline)
    except (ImportError, OSError, TypeError, ValueError, KeyError, AttributeError):
        return []


def foreground_panes(panes, records, socket, deadline):
    foreground = {(record['group'], record['tty']) for record in records.values()
                  if record['name'] == b'codex' and record['state'] not in INACTIVE
                  and record['tty'] != 0 and record['group'] > 0}
    detected, other = [], []
    for window, pid, state, *identity in panes:
        parent = records.get(pid)
        if parent is None or parent['state'] in INACTIVE:
            continue
        pane = identity[0] if identity else ''
        row = dict(window=window, pid=pid, pane=pane, active=False, attention=False)
        key = parent['foreground'], parent['tty']
        if len(identity) > 1:
            row['active'] = identity[1]
        if key not in foreground:
            if socket and pane:
                other.append(row)
            continue
        row.update(harness='codex', thinking=state == 'thinking',
                   state='working' if state == 'thinking' else state)
        if len(identity) > 1:
            row['background_wait'], row['blocked'], marker = identity[2:5]
            row.update(editor_identity(marker, records, key))
        if len(identity) > 5:
            row['todo_marker'], row['todo_label'], row['todo_thread'] = identity[5:]
        detected.append(row)
    if other:
        detected.extend(external_panes(socket, other, records, deadline))
    return detected


def activity_tokens(row):
    """Only fixed flags, validated identities and bounded decimal counts leave the helper."""
    state = row['state']
    if state == 'waiting' and (row.get('blocked') or row.get('background_wait') is False):
        state = 'blocked'
    yield state
    if row.get('named'):
        yield 'named'
    if state == 'working' and row.get('thinking'):
        yield 'thinking'
    if row.get('plan'):
        yield 'plan'
    if row.get('background_wait') and state == 'working':
        yield 'waiting'
    if row['harness'] in ('pi', 'claude'):
        yield row['harness']
    if row.get('editor'):
        yield 'editing' + row['editor_pid']
        yield 'editor_' + row['editor']
    count = row.get('subagents')
    if type(count) is int and 0 < count <= 4096:
        yield 'agents' + str(count)
    if row.get('attention'):
        yield 'attention'
        if row.get('alert_type') == 'finished' and not row.get('question'):
            yield 'finished'
            if row.get('plan_ready'):
                yield 'plan_ready'
    if row.get('question'):
        yield 'question'
    if row.get('todo'):
        yield 'todo'
        if row.get('todo_label'):
            yield 'todo_label'
        if topology.todo_idle(row):
            yield 'todo_idle'


def render(panes, records, *, socket=None, deadline=None, overview=None):
    detected = foreground_panes(panes, records, socket, deadline)
    # Reserve the bounded probe for active work first. Idle footer checks
    # cannot displace another pane's work or read Neovim's screen.
    codex = [row for row in detected if row['harness'] == 'codex' and row['pane'] and not row.get('editor')]
    busy = {row['window'] for row in detected if row['state'] != 'idle'}
    candidates = [row for row in codex if row['state'] == 'working']
    candidates.extend(row for row in codex if row['state'] == 'waiting' and 'background_wait' in row)
    candidates.extend(row for row in codex if row['window'] not in busy)
    signals = (plan_signals(socket, deadline, candidates[:MAX_PLAN_PANES], idle_footer=True)
               if socket and candidates else {})
    editors = [row for row in detected if row.get('editor')]
    if editors and not indicator_enabled('editor'):
        for row in editors:
            del row['editor']
    windows = {}
    for row in detected:
        window, pane = row['window'], row['pane']
        if row['harness'] == 'codex':
            row['plan'] = signals.get(pane) == 'plan'
        # Resolve every field against the same foreground pane. The worker
        # supplies attention and counts, never a stale title or editor mode.
        saved = (overview or {}).get((window, pane))
        if row.get('todo_marker'):
            thread = row['todo_thread']
            # Only the worker can resolve a clipped ID against known event collisions.
            if (SHORT_UUID.fullmatch(thread) and saved and saved.get('todo')
                    and saved['thread'].startswith(thread[:-3])):
                thread = saved['thread']
            row['todo'] = todo_identity(socket, row, records, thread)
        if (saved and saved.get('harness', 'codex') == row['harness']
                and (row['harness'] == 'codex' or row['thread'] == saved['thread'])):
            for field in ('question', 'attention', 'alert_type', 'plan_ready', 'subagents'):
                if field in saved:
                    row[field] = saved[field]
        if topology is not None:
            rank = topology.pane_rank(row)
        else:
            rank = (bool(row.get('editor')), STATE_PRIORITY[row['state']], row.get('plan', False),
                    not row.get('thinking'), row['active'])
        if window not in windows or rank > windows[window][0]:
            windows[window] = rank, row
    if socket:
        idle = {row['pane']: row for _, row in windows.values()
                if row['harness'] == 'codex' and row['state'] == 'idle' and row['pane']
                and not (row.get('editor') or row.get('attention') or row.get('question'))}
        if idle:
            _mark_named_threads(socket, deadline, idle)
    tokens = [window + ':' + token
              for window in sorted(windows, key=lambda value: int(value[1:]))
              for token in activity_tokens(windows[window][1])]
    return '|' + '|'.join(tokens) + '|' if tokens else ''


def overview_for(socket):
    if topology is not None and Path(socket).is_absolute():
        for server in topology.load():
            if server['socket'] == socket:
                return {(row['window'], row['pane']): row for row in server['panes']}
    return None


# The in-process bars need session membership even for ordinary shell panes.
# Reject control characters in paths in tmux so a path cannot inject another row.
PANE_PATH = '#{?#{m/r:[[:cntrl:]],#{pane_current_path}},,#{pane_current_path}}'
AGENT_LAYOUT = ('#{session_id} #{session_attached} #{window_id} #{window_active} '
                '#{window_width} #{window_height} #{pane_id} #{pane_active} #{pane_pid}\t' + PANE_PATH)
LAYOUT_ROW = re.compile(rb'(\$[0-9]+) ([0-9]+) (@[0-9]+) ([01]) ([0-9]+) ([0-9]+) '
                        rb'(%[0-9]+) ([01]) ([1-9][0-9]*)\t(/[^\x00-\x1f\x7f]*)?')
AGENT_NAMES = {b'codex': 'codex', b'claude': 'claude', b'pi': 'pi', b'pi-MainThread': 'pi',
               b'copilot': 'copilot', b'gemini': 'gemini'}
NODE_SCRIPTS = {b'/@google/gemini-cli/dist/index.js': 'gemini', b'/@google/gemini-cli/bundle/gemini.js': 'gemini',
                b'/@github/copilot/index.js': 'copilot', b'/@anthropic-ai/claude-code/cli.js': 'claude',
                b'/@earendil-works/pi-coding-agent/dist/cli.js': 'pi',
                b'/@mariozechner/pi-coding-agent/dist/cli.js': 'pi'}


def _agent_layout(raw):
    memberships, panes = {}, {}
    for line in raw.splitlines():
        match = LAYOUT_ROW.fullmatch(line)
        if not match or len(memberships) >= MAX_PANES:
            raise ValueError('invalid pane layout')
        session, attached, window, selected, width, height, pane, active, pid, cwd = match.groups()
        session, window, pane = session.decode(), window.decode(), pane.decode()
        if pane in panes and (panes[pane]['window'], panes[pane]['pid']) != (window, int(pid)):
            raise ValueError('conflicting pane')
        panes[pane] = dict(window=window, pane=pane, pid=int(pid), harness='', state='unknown',
                           thinking=False, subagents=None, thread='', title='', tty=0)
        memberships[session, pane] = dict(session=session, session_attached=int(attached),
                                          window_width=int(width), window_height=int(height),
                                          active=active == b'1', focused=selected == active == b'1',
                                          cwd=os.fsdecode(cwd or b''))
    return panes, memberships


def _agent_name(process, proc_root):
    """Inspect only candidate entry points. Never forward command lines or prompts."""
    name = process['name']
    if name in AGENT_NAMES and name != b'codex':
        return AGENT_NAMES[name]
    if name not in (b'codex', b'node', b'node-MainThread'):
        return ''
    try:
        with (proc_root / str(process['pid']) / 'cmdline').open('rb') as stream:
            if os.fstat(stream.fileno()).st_uid != os.getuid():
                return ''
            raw = stream.read(MAX_ROLE_BYTES + 1)
    except OSError:
        return ''
    executable, _, arguments = raw.partition(b'\0')
    if name == b'codex':
        # A named wrapper can own the TTY. Exclude a known service or helper.
        if executable.rsplit(b'/', 1)[-1] == b'codex' and not client_invocation(raw):
            return ''
        return 'codex'
    script, end, _ = arguments.partition(b'\0')
    if not end or not script.startswith(b'/'):
        return ''
    entry = script.rsplit(b'/', 1)[-1]
    if entry == b'codex' and not client_invocation(arguments):
        return ''
    return AGENT_NAMES.get(entry) or next(
        (agent for suffix, agent in NODE_SCRIPTS.items() if script.endswith(suffix)), '')


def agent_owners(socket, deadline, panes, records, proc_root):
    """Index one same-user procfs pass by foreground group and controlling TTY."""
    groups = {}
    for proc in records.values():
        if ((proc['name'] in AGENT_NAMES or proc['name'] in (b'node', b'node-MainThread'))
                and proc['tty'] and proc['group'] == proc['foreground'] > 0 and proc['state'] not in INACTIVE):
            groups.setdefault((proc['group'], proc['tty']), []).append(proc)
    # Prefer attested Pi / Claude lifecycle data, including opaque session IDs.
    if socket:
        for row in external_panes(socket, panes.values(), records, deadline):
            panes[row['pane']].update(row, tty=records[row['pid']]['tty'])
    for row in panes.values():
        remaining(deadline)
        parent = records.get(row['pid'])
        if row['harness'] or not parent or parent['state'] in INACTIVE:
            continue
        for proc in groups.get((parent['foreground'], parent['tty']), ()):
            current = proc
            for _ in range(32):
                if current['pid'] == parent['pid']:
                    agent = _agent_name(proc, proc_root)
                    if agent:
                        row.update(harness=agent, tty=parent['tty'])
                        if agent == 'codex' and socket:
                            row['owner'] = (proc['pid'], proc['starttime'], proc['group'], proc['name'])
                    break
                current = records.get(current['ppid'])
                if not current:
                    break
            if row['harness']:
                break


def same_owner(row, proc_root=Path('/proc')):
    """Revalidate the last verified foreground client without enumerating procfs."""
    pid, started, group, name = row['owner']
    if started is None:
        return False
    try:
        path = proc_root / str(pid)
        if path.stat().st_uid != os.getuid():
            return False
        with (path / 'stat').open('rb') as stream:
            proc = parse_stat(stream.read(MAX_STAT + 1))
        return (proc['pid'] == pid and proc['starttime'] == started and proc['name'] == name
                and proc['group'] == proc['foreground'] == group and proc['tty'] == row['tty']
                and proc['state'] not in INACTIVE)
    except (OSError, ValueError, IndexError):
        return False


def _verified_titles(socket, deadline, codex):
    """One filtered query, restricted to verified, still-live Codex pane identities."""
    targets = '|'.join(f"{row['pane']} {row['window']} {row['pid']}" for row in codex.values())
    guard = '#{m/r:^(' + targets + ') 0$,#{pane_id} #{window_id} #{pane_pid} #{pane_dead}}'
    fmt = ACTIVITY + '\t#{?#{m/r:[[:cntrl:]],#{pane_title}},,#{pane_title}}'
    raw = query(socket, deadline, ['list-panes', '-a', '-f', guard, '-F', fmt])
    for line in raw.splitlines():
        fields, title = line.split(b'\t')
        activity, = parse_inventory(fields)
        window, pid, _, pane = activity[:4]
        row = codex.get(pane)
        if not row or (window, pid) != (row['window'], row['pid']):
            raise ValueError('unexpected pane')
        yield row, activity, title.decode('utf-8', 'replace')


def _mark_named_threads(socket, deadline, idle):
    """Only an unambiguous name in the winning pane's title counts."""
    try:
        from codex_title import configured_items, parse_title
        items = configured_items()
        if not ('thread' in items or 'thread-title' in items):
            return
        end = time.monotonic() + .2
        if deadline is not None:
            end = min(end, deadline - .025)
        for row, activity, text in _verified_titles(socket, end, idle):
            if activity[2] == 'idle':
                fields = parse_title(text, items, raw=True)
                row['named'] = bool(fields.get('thread') or fields.get('thread-title'))
    except (ImportError, OSError, ValueError, subprocess.SubprocessError):
        pass  # A missing title must not clear the window's existing status.


def _agent_titles(socket, deadline, codex, records):
    overview = overview_for(socket) or {}
    for row, activity, text in _verified_titles(socket, deadline, codex):
        window, pid, state, pane, _, waiting, blocked, marker = activity
        identity = text.rsplit('|', 1)[-1].strip()
        row['title_id'] = identity if UUID.fullmatch(identity) or SHORT_UUID.fullmatch(identity) else '-'
        row['editor_token'] = marker
        saved = overview.get((window, pane), {})
        thread = saved.get('thread', '')
        if (SHORT_UUID.fullmatch(identity) and saved.get('harness', 'codex') == 'codex'
                and UUID.fullmatch(thread) and thread.startswith(identity[:-3])):
            identity = thread  # Only the worker resolves an unambiguous clipped identity.
        row.update(title=text, thread=identity if UUID.fullmatch(identity) else '',
                   thinking=state == 'thinking', state='working' if state == 'thinking' else state,
                   background_wait=waiting, blocked=blocked)
        row.update(editor_identity(marker, records, (records[pid]['foreground'], row['tty'])))
        if row['thread'] and row['thread'] == thread and saved.get('harness', 'codex') == 'codex':
            for field in ('subagents', 'question', 'attention', 'alert_type', 'plan_ready', 'plan'):
                if field in saved:
                    row[field] = saved[field]


def agent_inventory(socket, proc_root=Path('/proc')):
    """Return ephemeral per-session pane rows. Never serialize or log titles or paths.

    Focus denotes the session's selected pane, including for detached sessions.
    A linked pane appears once per session. Count distinct panes by pane ID.
    """
    try:
        deadline = time.monotonic() + TIMEOUT
        panes, memberships = inventory(socket, deadline, AGENT_LAYOUT, _agent_layout)
        if not panes:
            return []
        records = processes(proc_root, deadline)
        agent_owners(socket, deadline, panes, records, proc_root)
        codex = {pane: row for pane, row in panes.items() if row['harness'] == 'codex'}
        if codex:
            _agent_titles(socket, deadline, codex, records)
        remaining(deadline)
        return [dict(panes[pane], **membership) for (_, pane), membership in memberships.items()]
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return []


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
        tokens = result.strip('|').split('|')
        windows = {token.partition(':')[0] for token in tokens if token}
        # Window-only snapshots predate harness identities and cannot safely
        # attribute an old Codex alert to a newly foreground Pi/Claude pane.
        windows.difference_update(token.partition(':')[0] for token in tokens
                                  if token.endswith((':pi', ':claude')))
        alerted = {window for window in doc['windows'] if isinstance(window,str) and window in windows}
        questions = {window for window in doc.get('questions',[]) if isinstance(window,str) and window in windows}
        types = doc.get('alert_types',{})
        if not isinstance(types,dict):return ''
        finished = {window for window in alerted - questions if types.get(window) == 'finished'}
        ready = doc.get('plan_ready', [])
        return (''.join(window+':attention|' for window in sorted(alerted))
                + ''.join(window+':finished|' for window in sorted(finished))
                + ''.join(window+':plan_ready|' for window in sorted(finished)
                          if isinstance(ready, list) and window in ready)
                + ''.join(window+':question|' for window in sorted(questions)))
    except (OSError, ValueError, KeyError, TypeError):
        return ''


def status(socket, proc_root=Path('/proc')):
    try:
        deadline = time.monotonic() + TIMEOUT
        panes = inventory(socket, deadline, VIEW_INVENTORY)
        records = processes(proc_root, deadline)
        overview = overview_for(socket) if panes else None
        result = render(panes, records, socket=socket, deadline=deadline, overview=overview)
        remaining(deadline)
        if result and overview is None:
            result += attention(socket, result)
        if has_client(records, proc_root, deadline):
            result = (result or '|') + 'codex-client|'
        return result
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return ''


if __name__ == '__main__':
    # A newline clears tmux's previous successful value after failure or exit.
    print(status(sys.argv[1]) if len(sys.argv) == 2 else '')
