"""Order native window links in one locked automatic tmux workspace."""
import re


# Compare the same numeric inventory again *inside* tmux immediately before
# the swap batch. No path, window title or session name enters the commands.
_STATE = (
    '#{pid}/#{session_id}/#{session_grouped}/#{==:#{@dots-workspace-auto},1}/'
    '#{==:#{session_name},#{@dots-workspace-expected}}/'
    '#{==:#{@dots-window-order},hierarchy}/'
    '#{base-index}/#{renumber-windows}/#{window_id}|'
    '#{W:#{window_index}/#{window_id}/#{pane_id}/'
    '#{pane_dead}#{window_bell_flag}#{window_activity_flag}#{window_silence_flag}|}'
)


def path_key(directory):
    """Parents precede children. Hidden siblings precede ordinary siblings."""
    return tuple((not part.startswith('.'), part.casefold(), part) for part in directory.parts)


def _swaps(slots, current, desired, active):
    positions = {window: index for index, window in zip(slots, current)}
    links = dict(zip(slots, current))
    # swap-window exchanges the contents of two slots. -d selects the
    # destination, so move the active window first and never touch it again.
    for dest, window in sorted(zip(slots, desired), key=lambda pair: pair[1] != active):
        source = positions[window]
        if source != dest:
            displaced = links[dest]
            positions[window], positions[displaced] = dest, source
            links[dest], links[source] = window, displaced
            yield source, dest, window == active


def reorder(server, session, windows) -> bool | None:
    """Return whether links changed, or None to retry after native alerts clear."""
    if not windows or not re.fullmatch(r'\$[0-9]+', session):
        return False
    rows = sorted(windows, key=lambda row: row[0])
    slots = [row[0] for row in rows]
    current = [row[1] for row in rows]
    if len(set(current)) != len(rows) or len(set(slots)) != len(rows):
        return False

    result = server.read('display-message', '-p', '-t', session + ':',
                         _STATE + '\n#{W:#{pane_current_path}\n}')
    state, _, paths = result.partition('\n')
    if (paths.removesuffix('\n').splitlines() != [str(row[3]) for row in rows]
            or not re.fullmatch(r'[0-9/@%$|]+', state)):
        return False
    head, *links = state.removesuffix('|').split('|')
    prefix = f'{server.pid}/{session}/0/1/1/1/'
    if not head.startswith(prefix) or len(links) != len(rows):
        return False
    base, renumber, active = head[len(prefix):].split('/')
    if active not in current:
        return False
    desired = [row[1] for row in sorted(rows, key=lambda row: path_key(row[3]))]
    if any(not link.startswith(f'{index}/{window}/{pane}/0')
           for (index, window, pane, _), link in zip(rows, links)):
        return False
    # Native alerts belong to the slot. Defer any swap that could move a
    # bell, activity or silence flag onto an unrelated window.
    if any(have != want and not link.endswith('/0000') for have, want, link in zip(current, desired, links)):
        return None

    commands = []
    for source, dest, select in _swaps(slots, current, desired, active):
        flag = ' -d' if select else ''
        commands.append(f'swap-window{flag} -s {session}:{source} -t {session}:{dest}')
    if renumber == '1' and slots != list(range(int(base), int(base) + len(slots))):
        commands.append(f'move-window -r -t {session}')
    if not commands:
        return False

    # after-swap-window may run in another session's context. Suppress just
    # our own reconciliation hook globally for this synchronous command list.
    # The outer command clears the guard even if an inner swap fails.
    commands.insert(0, 'set-option -g @dots-workspace-ordering 1')
    # session-window-changed runs later, after that guard is gone. Consume
    # the pending retry before the focus-preserving swap queues another job.
    commands.append(f'set-option -qu -t {session}: @dots-workspace-order-pending')
    commands.append('display-message -p dots-ordered')
    output = server.raw(['if-shell', '-F', '-t', session + ':',
                         '#{==:' + _STATE + ',' + state + '}', ' ; '.join(commands),
                         ';', 'if-shell', '-F', '#{==:#{pid}/#{@dots-workspace-ordering},'
                         + str(server.pid) + '/1}', 'set-option -gqu @dots-workspace-ordering'])
    return 'dots-ordered' in output.splitlines()
