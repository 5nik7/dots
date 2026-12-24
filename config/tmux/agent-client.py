#!/usr/bin/env python3
"""Give one attached client bottom rows without placing panes in its workspace."""
import json
import os
from contextlib import suppress
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

# The private server provides a real PTY, terminal emulation, input forwarding
# and resize handling. Its sole pane is the ordinary workspace tmux client.
DISPLAY = """\
set -g status off
set -g status-position bottom
set -g status-style default
set -g status-format[0] '#{@row0}'
set -g status-format[1] '#{@row1}'
set -g status-interval 0
set -g prefix None
set -g prefix2 None
unbind-key -a -T root
set -g mouse off
set -g history-limit 0
# Relay OSC 52 from the workspace client. Limit the display's extra copy to
# the latest selection and disable clipboard queries where supported.
set -s set-clipboard on
set -s buffer-limit 1
set -sq get-clipboard off
set -g destroy-unattached on
set -g default-terminal tmux-256color
set -s focus-events on
set -s escape-time 10
set -s extended-keys on
set -sq extended-keys-format csi-u
set -gq allow-passthrough on
"""
CLIENT = '#{client_pid} #{client_tty} #{session_id} #{client_width} #{window_id} #{pane_id}'
ERRORS = (OSError, ValueError, subprocess.SubprocessError)


def run(command, *args, data=None):
    return subprocess.run([*command, *args], input=data, stdin=subprocess.DEVNULL if data is None else None,
                          capture_output=True, text=True, timeout=1.5, check=True).stdout.rstrip('\n')


def workspace(args):
    """Resolve the existing server once. All later queries name this exact socket."""
    if (len(args) < 4 or args[-3:-1] != ['attach-session', '-t'] or not os.isatty(0)
            or os.environ.get('TMUX') or os.environ.get('TERM') in ('', 'dumb', None)):
        return None
    tmux = shutil.which(args[0])
    if not tmux:
        return None
    flags = args[1:-3]
    while flags and flags[0] in ('-u', '-N'):
        flags = flags[1:]
    if flags and not (len(flags) == 2 and flags[0] == '-S'):
        return None
    socket = (flags[1] if flags and Path(flags[1]).is_absolute() else
              run([tmux, '-N', *flags], 'display-message', '-p', '#{socket_path}'))
    if not Path(socket).is_absolute() or not Path(socket).is_socket():
        return None
    return [tmux, '-N', '-S', socket]


def inside(root):
    """Keep the inner attach result separate from the outer client's [exited]."""
    if os.environ.get('TMUX', '').rsplit(',', 2)[0] != str(root / 's'):
        return 1
    args = json.loads((root / 'attach').read_text())
    env = {k: v for k, v in os.environ.items() if k not in ('TMUX', 'TMUX_PANE')}
    with subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        (root / 'pending').write_text(f'{process.pid} {os.ttyname(0)}')
        (root / 'pending').rename(root / 'client')
        out, err = process.communicate()
    (root / 'out').write_bytes(out)
    (root / 'err').write_bytes(err)
    (root / 'result').write_text(str(process.returncode))
    return 0


def current(command, pid, tty):
    for line in run(command, 'list-clients', '-F', CLIENT).splitlines():
        fields = line.split()
        if len(fields) == 6 and fields[:2] == [pid, tty] and re.fullmatch(r'\$[0-9]+', fields[2]):
            return fields[2:]
    return None


def paint(display, rows):
    # The formats expand inert option values exactly once. Pass data over stdin
    # so neither titles nor usage readings appear in process arguments.
    commands = []
    for index, value in enumerate((*rows, '', '')[:2]):
        quoted = value.replace("'", "'\\''")
        commands.append(f"set -g @row{index} '{quoted}'")
    commands.append('set -g status ' + ('off', 'on', '2')[len(rows)])
    run(display, 'source-file', '-', data='\n'.join(commands) + '\n')


def read_rows(server, pid, tty, focus, watch, *, redraw=False):
    # Allow three top rows and at least four application rows on a short screen.
    limit = max(0, min(2, os.get_terminal_size(0).lines - 7))
    if not limit:
        return ()
    session, width, _, _ = focus
    try:
        # Load optional providers only after the client has fully attached.
        from agent_rows import client_rows
        values = watch.redraw(watch.active) if redraw else client_rows(server[-1], session, int(width), watch)
        rows = tuple(value for value in values if value and len(value) <= 16384
                     and not re.search(r'[\x00-\x1f\x7f-\x9f]', value))[:limit]
    except Exception:
        # A provider failure must not interrupt the PTY or retain private text.
        return ()
    # The application can switch sessions, windows or panes during a slow read.
    return rows if rows and current(server, pid, tty) == focus else ()


def observe(outer, root, display, server):
    from agent_client_identity import register

    socket = server[-1]
    identity = Path(socket).stat()
    client = root / 'client'
    while not client.exists():
        try:
            return outer.wait(.04)
        except subprocess.TimeoutExpired:
            pass
    pid, tty = client.read_text().split()
    if not pid.isdecimal() or not re.fullmatch(r'/dev/pts/[0-9]+', tty):
        return
    from agent_rows import PlanWatch
    watch, last_focus = PlanWatch(), None
    option = '@dots-agent-client-' + pid
    previous, marked = (), False
    record = None
    try:
        while outer.poll() is None:
            try:
                if not Path(socket).exists() or not os.path.samestat(identity, Path(socket).stat()):
                    if previous:
                        paint(display, ())
                    return
                try:
                    focus = current(server, pid, tty)
                    if focus and record is None:
                        record = register(socket, pid, tty)
                    if focus != last_focus:
                        watch, last_focus = PlanWatch(), focus
                    watch.targets.clear()
                    watch.redraw = None
                    rows = read_rows(server, pid, tty, focus, watch) if focus else ()
                except ERRORS:
                    rows = ()
                if previous != rows:
                    paint(display, rows)
                    previous = rows
                if marked != bool(rows):
                    if rows:
                        run(server, 'set', '-g', option, tty)
                    else:
                        run(server, 'set', '-gu', option)
                    marked = bool(rows)
            except ERRORS:
                # A missed reading must never terminate the interactive client.
                pass
            # Repaint Plan changes without running the inventory, quota or
            # compaction providers again. Never reuse rows after focus changes.
            deadline = time.monotonic() + .7
            tick = time.monotonic()
            while True:
                tick = min(tick + .15, deadline) if previous and watch.targets else deadline
                try:
                    return outer.wait(max(0, tick - time.monotonic()))
                except subprocess.TimeoutExpired:
                    pass
                if time.monotonic() >= deadline:
                    break
                try:
                    if not os.path.samestat(identity, Path(socket).stat()):
                        break
                    changed = watch.changed(socket, (CLIENT, (pid, tty, *last_focus)))
                    if changed is None:
                        break
                    if changed:
                        rows = read_rows(server, pid, tty, last_focus, watch, redraw=True)
                        if not rows:
                            break
                        if rows != previous:
                            paint(display, rows)
                            previous = rows
                    if time.monotonic() >= tick + .15:
                        tick = time.monotonic()
                except ERRORS:
                    break
    finally:
        with suppress(*ERRORS):
            if record:
                record.unlink(missing_ok=True)
        with suppress(*ERRORS):
            if marked and os.path.samestat(identity, Path(socket).stat()) and run(server, 'show', '-gqv', option) == tty:
                run(server, 'set', '-gu', option)


def attach(args, server, root):
    display = [server[0], '-N', '-S', str(root / 's')]
    config = root / 'config'
    display_config = DISPLAY
    if os.environ.get('TERMUX_VERSION'):
        # The private pane is the workspace client. Forward only the marked
        # title it received for this attachment, never an application title.
        display_config += ("set -g set-titles on\n"
                           "set -g set-titles-string '#{?#{m:dots-drawer-*,#{pane_title}},"
                           "#{s/^dots-drawer-//:pane_title},}'\n")
    config.write_text(display_config)
    inner = [*server, *(['-u'] if '-u' in args[1:-3] else []), *args[-3:]]
    (root / 'attach').write_text(json.dumps(inner))
    # The intermediate process only collects the exit status and streams. It
    # needs neither site initialization nor modules from the working directory.
    command = [server[0], '-S', display[-1], '-f', str(config), 'new-session', '-s', 'view',
               sys.executable, '-I', '-S', '-B', str(Path(__file__).resolve()), '--inside', str(root)]
    outer = subprocess.Popen(command, stdout=subprocess.DEVNULL)
    try:
        with suppress(ImportError, *ERRORS):
            observe(outer, root, display, server)
        outer.wait()
    finally:
        if outer.poll() is None:
            outer.terminate()
            outer.wait()
    if not (root / 'result').exists():
        return 1
    sys.stdout.buffer.write((root / 'out').read_bytes())
    sys.stderr.buffer.write((root / 'err').read_bytes())
    return int((root / 'result').read_text())


def main(args):
    if len(args) == 2 and args[0] == '--inside':
        return inside(Path(args[1]))
    if not args:
        return 2
    try:
        from status_styles import read_preferences
        opts = read_preferences().get('options', {}).get('agents', {})
        if not opts.get('enabled', True) or not (opts.get('current', True) or opts.get('sessions', True)):
            os.execvp(args[0], args)
        server = workspace(args)
    except (ImportError, AttributeError, RecursionError, *ERRORS):
        server = None
    if not server:
        os.execvp(args[0], args)

    def stop(signum, _frame):
        raise SystemExit(128 + signum)

    for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop)
    try:
        with tempfile.TemporaryDirectory(prefix='dots-ai-') as directory:
            if len(os.fsencode(directory)) <= 104:
                return attach(args, server, Path(directory))
        os.execvp(args[0], args)
    except ERRORS:
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
