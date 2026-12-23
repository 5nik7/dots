"""Parse Codex's ordered terminal title as display data, never as pane identity."""
import os
from pathlib import Path
import re
import stat
import tomllib


DEFAULT_ITEMS = ('activity', 'project-name')
RECOMMENDED_ITEMS = (
    'activity', 'model', 'reasoning', 'run-state', 'task-progress',
    'five-hour-limit', 'weekly-limit', 'used-tokens', 'total-input-tokens',
    'total-output-tokens', 'context-remaining', 'context-used', 'thread', 'thread-id',
)
TITLE_ITEMS = (
    'app-name', 'project-name', 'current-dir', 'activity', 'run-state', 'thread',
    'thread-title', 'git-branch', 'context-remaining', 'context-used',
    'five-hour-limit', 'weekly-limit', 'codex-version', 'used-tokens',
    'total-input-tokens', 'total-output-tokens', 'thread-credits',
    'estimated-thread-cost', 'thread-id', 'fast-mode', 'daybreak', 'model',
    'model-with-reasoning', 'reasoning', 'task-progress',
)
_ALIASES = {'spinner': 'activity', 'project': 'project-name', 'status': 'run-state'}


def status_items(fields):
    """Honor explicit Config choices while keeping attention identity last."""
    required = {'activity', 'run-state', 'thread-id'}
    def selected(name):
        return fields.get(name.replace('-', '_'), 'auto')
    values = [name for name in RECOMMENDED_ITEMS[:-1]
              if name in required or selected(name) != 'hide']
    for name in TITLE_ITEMS:
        if name not in RECOMMENDED_ITEMS and selected(name) == 'show':
            values.append(name)
    if 'model-with-reasoning' in values:
        values = [name for name in values if name not in ('model', 'reasoning')]
    if 'thread-title' in values and selected('thread') == 'auto':
        values.remove('thread')
    return [*values, 'thread-id']


_OPTIONAL = {
    'activity', 'thread', 'thread-title', 'git-branch', 'context-remaining',
    'context-used', 'five-hour-limit', 'weekly-limit', 'used-tokens',
    'thread-credits', 'estimated-thread-cost', 'thread-id', 'task-progress',
}
ACTIVITY_FRAMES = '⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'
_ACTIVITY = re.compile(rf'(?<!\S)([{ACTIVITY_FRAMES}]|\[ [!.] \] Action Required)(?!\S)')
_EFFORT = r'(?:default|none|minimal|low|medium|high|very high|extra high|xhigh|persistent|max|ultra)'
_COMBINED = re.compile(rf'(.+?) ({_EFFORT})', re.I)
_PERCENT = r'((?:100|[0-9]{1,2})%)'
_TOKENS = r'([0-9]+(?:\.[0-9]+)?[KMBT]?)'
_STRUCTURED = {
    'app-name': r'codex',
    'activity': _ACTIVITY.pattern,
    'run-state': r'(?:Ready|Starting|Working|Thinking|Waiting(?: for background terminal)?|Action Required)(?:\.*|…)',
    'reasoning': _EFFORT,
    'model-with-reasoning': _COMBINED.pattern,
    'task-progress': r'Tasks ([0-9]+/[0-9]+)',
    'context-remaining': rf'Context {_PERCENT} left',
    'context-used': rf'Context {_PERCENT} used',
    'five-hour-limit': rf'(?:5h|primary) {_PERCENT}(?: left)?',
    'weekly-limit': rf'(?:weekly|secondary) {_PERCENT}(?: left)?',
    'used-tokens': rf'{_TOKENS} used',
    'total-input-tokens': rf'{_TOKENS} in',
    'total-output-tokens': rf'{_TOKENS} out',
    'thread-credits': r'([0-9]+(?:\.[0-9]+)?) credits?',
    'estimated-thread-cost': r'~?\$[0-9]+(?:\.[0-9]+)?',
    'codex-version': r'v?[0-9]+\.[0-9]+\.[0-9]+(?:[-.][\w.-]+)?',
    'thread-id': r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{5}(?:[0-9a-f]{7}|\.\.\.)',
    'daybreak': r'Daybreak (on|off)',
}
_PATTERNS = {key: re.compile(pattern, re.I) for key, pattern in _STRUCTURED.items()}


def _items(values):
    if (not isinstance(values, (tuple, list)) or len(values) > len(TITLE_ITEMS)
            or not all(isinstance(item, str) for item in values)):
        return ()
    names = tuple(_ALIASES.get(item, item) for item in values)
    if len(set(names)) != len(names) or not set(names).issubset(TITLE_ITEMS):
        return ()
    return names


def configured_items(path=None):
    """Read only the user TOML layout, without starting Codex or consulting sessions."""
    if path is None:
        path = Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex') / 'config.toml'
    try:
        flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_NOCTTY', 0)
        with os.fdopen(os.open(path, flags), 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return ()
            data = stream.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            return ()
        tui = tomllib.loads(data.decode('utf-8')).get('tui', {})
        return _items(tui.get('terminal_title', DEFAULT_ITEMS)) if isinstance(tui, dict) else ()
    except FileNotFoundError:
        return DEFAULT_ITEMS
    except (OSError, ValueError, RecursionError):
        return ()


def _match(items, parts):
    # Codex omits unavailable items. Keep the assignment with the most
    # structured matches and omit any free text whose owner is ambiguous.
    states = {0: (0, {})}
    for item in items:
        following = states.copy() if item in _OPTIONAL else {}
        pattern = _PATTERNS.get(item)
        for index, (score, fields) in states.items():
            if index >= len(parts) or (pattern and not pattern.fullmatch(parts[index])):
                continue
            rank = score + int(pattern is not None)
            assigned = {**fields, item: parts[index]}
            best, existing = following.get(index + 1, (-1, {}))
            if rank == best:
                assigned = {k: v for k, v in assigned.items() if existing.get(k) == v}
            if rank >= best:
                following[index + 1] = rank, assigned
        states = following
    return states.get(len(parts), (0, {}))[1]


def parse_title(title, items=None, *, raw=False):
    """Return only recognized fields in source order. The renderer owns tmux escaping."""
    if not isinstance(title, str) or not title or len(title) > 1024 or not title.isprintable():
        return {}
    layout = configured_items() if items is None else _items(items)
    if not layout:
        return {}
    parts = []
    for part in title.split(' | '):
        # The animated item replaces both of its adjacent pipe separators.
        segments = _ACTIVITY.split(part, maxsplit=1) if 'activity' in layout else (part,)
        parts.extend(segment.strip() for segment in segments if segment.strip())
    fields = _match(layout, parts)
    # Codex can use the action marker in place of a separate run state.
    # Keep explicit states and require the marker in the activity slot.
    if not fields and 'activity' in layout and 'run-state' in layout and 'Action Required' in title:
        alternate = _match([item for item in layout if item != 'run-state'], parts)
        if alternate.get('activity') in ('[ ! ] Action Required', '[ . ] Action Required'):
            fields = alternate
    if raw:
        return fields
    for name, value in list(fields.items()):
        if name == 'model-with-reasoning':
            model, effort = _COMBINED.fullmatch(value).groups()
            fields.setdefault('model', model)
            fields.setdefault('reasoning', effort)
        elif name in _PATTERNS and _PATTERNS[name].groups:
            fields[name] = _PATTERNS[name].fullmatch(value)[1]
    return fields


def thread_label(title, items=None):
    """Return only an unambiguous display name from a verified Codex title."""
    fields = parse_title(title, items, raw=True)
    for key in ('thread-title', 'thread'):
        value = fields.get(key)
        if value and not _PATTERNS['thread-id'].search(value):
            return value
    return ''
