"""Per-client agent rows. Keep pane titles in memory and escape all display data."""
import importlib.util
from pathlib import Path
import re
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'lib/dots'))
import codex_quota as quota
from codex_title import ACTIVITY_FRAMES, configured_items, parse_title
from harness_indicators import MAX_AGENTS, MODES, activity_layers, marker_roles, slice_glyph
from progress_preferences import spinner_frames
from status_styles import cells, divider, edge_style, glyph, literal, read_preferences, style, style_fields

_spec = importlib.util.spec_from_file_location('codex_status', HERE / 'codex-status.py')
status = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(status)

BADGES = {'codex': 'R', 'claude': '', 'pi': 'Pi', 'copilot': '', 'gemini': '✦'}
RODS = spinner_frames('counting-rods')
TOKEN_ICONS = {'total-input-tokens': ('input', '↑'), 'total-output-tokens': ('output', '↓')}
EFFORT = {'low': ('L', '󰰎', 'brightblack'), 'medium': ('m', '󰰑', 'brightblack'),
          'high': ('H', '', 'yellow'), 'xhigh': ('X', '󰅙', 'colour208'),
          'persistent': ('P', '󰰙', 'colour208,bold'), 'max': ('M', '󰰐', 'red'),
          'ultra': ('U', '󰰨', 'brightred,bold')}
EXTRAS = ('app-name', 'project-name', 'current-dir', 'git-branch', 'codex-version',
          'thread-credits', 'estimated-thread-cost', 'fast-mode', 'daybreak', 'thread-id')


def compact_model(value):
    """Separate only a recognisable version. Preserve unfamiliar model identifiers."""
    match = re.fullmatch(r'(?i)gpt[- ](\d+(?:\.\d+)*)(?:[- ]([a-z][\w-]*))?', value)
    if match:
        name = match[2] or 'GPT'
        return name[:1].upper() + name[1:], match[1]
    match = re.fullmatch(r'(.+?)[ -](\d+\.\d+(?:\.\d+)*)', value)
    return match.groups() if match else (value, '')


def has_tokens(value):
    # The title parser accepts unsigned decimals with optional units, including 0.01M and 0.0K.
    return re.search('[1-9]', value) is not None


def progress_snapshot(threads):
    from todo_progress import read_progress
    return read_progress(threads)


def fraction(value):
    if isinstance(value, str) and re.fullmatch(r'[0-9]{1,9}/[0-9]{1,9}', value):
        done, total = map(int, value.split('/'))
        if total and done <= total:
            return done, total


def task_counts(agents, focused, read):
    """Read once for verified Codex threads. Keep title-only counts pane-local."""
    threads = set()
    native = {}
    current = None
    for row in agents:
        if row['harness'] != 'codex':
            continue
        key = row.get('thread')
        if key and status.UUID.fullmatch(key):
            threads.add(key)
        else:
            key = row['pane']
        if row is focused:
            current = key
        steps = fraction(row['fields'].get('task-progress'))
        if steps and (key not in native or row is focused):
            native[key] = steps
    snapshot = {}
    if threads and read:
        try:
            snapshot = read(threads)
        except (ImportError, OSError, ValueError):
            pass  # A missing private index must not hide the rest of the footer.
    reporting = {}
    for key in threads | native.keys():
        data = snapshot.get(key, {}) if key in threads else {}
        todo = fraction(data.get('todo'))
        steps = native.get(key) or fraction(data.get('steps'))
        if not todo and not steps and data.get('goal') in ('0/1', '1/1'):
            todo = fraction(data['goal'])
        if todo or steps:
            reporting[key] = todo, steps
    selected = reporting.get(current)
    if not reporting or (selected and len(reporting) == 1):
        return selected, None
    # An equal pair collapses only after summing each source independently.
    def total(group):
        values = [value for value in group if value]
        return tuple(map(sum, zip(*values))) if values else None
    return selected, tuple(total(group) for group in zip(*reporting.values()))


def context_meter(used):
    # Differentiate empty/full endpoints and keep a one-cell footprint.
    return '□' if used == 0 else '█' if used == 100 else '▏▎▍▌▋▊▉'[max(0, min(6, int(used / 12.5 + .5) - 1))]


def clip(text, width):
    """Clip styled, escaped text without cutting a style, escaped hash or wide cell."""
    if cells(text) <= width:
        return text
    if width < 1:
        return ''
    out = []
    for token in re.findall(r'##|#\[[^]]*\]|.', text):
        width -= cells(token)
        if width < 1:
            break
        out.append(token)
    return ''.join(out) + '…#[default]'


def state_style(row, prefs):
    """Follow the selected window marker's priority without borrowing its background."""
    state = row.get('state')
    indicators = prefs.get('options', {}).get('indicators', {})
    editor = None
    if row.get('question'):
        layers = ['question']
    elif row.get('attention'):
        if row.get('plan_ready'):
            layers = ['finished', 'plan_ready']
        else:
            layers = ['finished' if row.get('alert_type') == 'finished' else 'attention']
    elif row.get('editor') in MODES and indicators.get('editor', {}).get('enabled', True):
        editor = row['editor']
        layers = ['open']
    elif state in ('working', 'waiting'):
        layers = activity_layers(row, indicators)
    else:
        layers = ['open', 'plan_idle'] if row.get('plan') else ['open']
    first = layers[0]
    base = {'open':'default', 'working':'cyan,bold', 'waiting':'cyan',
            'question':'brightred,bold', 'finished':'brightgreen,bold',
            'attention':'brightred,bold'}[first]
    result = '#[fg=' + base + ']'
    roles = marker_roles(layers, row['harness'])
    if editor:
        roles += ('indicators.editor.' + editor,)
    for role in roles:
        result = style(role, result, prefs, fields=('fg', 'bold', 'dim', 'italic'))
    return result


class PlanWatch:
    """Keep verified targets and the current layout only until the next inventory."""
    def __init__(self):
        self.targets = []
        self.previous = {}
        self.redraw = None

    @property
    def active(self):
        return {key[0] for key, (flag, _) in self.previous.items() if flag}

    def sample(self, socket, candidates, client=None):
        keys = ('pane', 'window', 'pid', 'tty', 'owner', 'state', 'thread', 'title_id', 'editor_token')
        self.targets = [{key: row.get(key) for key in keys}
                        for row in candidates if row.get('owner')]
        seen = set()
        signals = status.plan_signals(socket, None, candidates, enabled=True, idle_footer=True,
                                      footers=seen, client=client)
        now = time.monotonic()
        latest = {}
        for row in candidates:
            pane = row['pane']
            key = (pane, row['window'], row['pid'], row.get('owner'), row.get('thread'),
                   row.get('title_id'), row.get('editor_token'))
            if pane in seen:
                latest[key] = (signals.get(pane) == 'plan', now)
            elif key in self.previous and now - self.previous[key][1] < 1.5:
                # A failed probe is not evidence that Plan mode ended.
                latest[key] = self.previous[key]
                if latest[key][0]:
                    signals[pane] = 'plan'
        self.previous = latest
        return signals

    def changed(self, socket, client=None):
        if not all(status.same_owner(row) for row in self.targets):
            return None  # Rebuild the inventory before displaying any cached fields.
        before = self.active
        try:
            self.sample(socket, self.targets, client)
        except status.StaleFooter:
            return None
        return self.active != before


def focused_style(focused, agents, prefs, socket, watch=None, *, active=None):
    """Use the window's winning marker color while keeping the selected pane's data."""
    if focused['harness'] != 'codex' or not focused.get('window') or not status.topology:
        return state_style(focused, prefs)
    panes = [dict(row, attention=row.get('attention', False)) for row in agents
             if row.get('window') == focused['window'] and row['state'] != 'unknown']
    settings = prefs.get('options', {}).get('indicators', {})
    # Probe the selected window only, using the same bounded footer check as the tab.
    busy = any(row['state'] != 'idle' for row in panes)
    candidates = [r for r in panes if r['harness'] == 'codex' and not r.get('editor')
                  and (not busy or r['state'] != 'idle')]
    if socket and candidates:
        enabled = settings.get('plan', {}).get('enabled', True)
        signals = ((watch or PlanWatch()).sample(socket, candidates[:status.MAX_PLAN_PANES]) if enabled else {})
        active = {pane for pane, signal in signals.items() if signal == 'plan'}
    if active is not None:
        for row in candidates:
            row['plan'] = row['pane'] in active
    if not settings.get('editor', {}).get('enabled', True):
        for row in panes:
            row.pop('editor', None)
    return state_style(max(panes, key=status.topology.pane_rank, default=focused), prefs)


def usage(prefs, provider):
    """Use the shared weekly cache and its existing background reservation."""
    opts = quota.options_for(prefs)
    if not opts['enabled']:
        return None, False
    if provider == 'claude':
        return quota.slice_reading(provider, prefs), False
    if provider == 'codex':
        tool = quota.provider()
        if tool:
            return quota.snapshot(tool, opts)
    return None, False


class Rows:
    def __init__(self, prefs, width):
        self.prefs = prefs
        self.options = prefs.get('options', {}).get('agents', {})
        self.fmt = prefs.get('formatting', {}).get('agents', {})
        self.before = literal(self.fmt.get('before', '▏'))
        self.after = literal(self.fmt.get('after', '▕'))
        self.space = literal(self.fmt.get('spacer', ' '))
        self.width = max(0, width - cells(self.before + self.after))
        self.base = style('agents', prefs=prefs, fill=True)
        separator = self.fmt.get('separator', '▕▏')
        paired = separator.startswith('▕') and separator.endswith('▏')
        middle = divider('agents.separator', separator[1:-1] if paired else separator, prefs, '#[fg=brightblack]')
        # The overflow line may have a different background from the focused row.
        self.separators = tuple(self.edge(role, '▕') + middle + self.edge(role, '▏')
                                if paired else middle for role in ('current', 'sessions'))
        self.model_separator = self.field('model_separator', self.fmt.get('model_separator', ' · '),
                                         style('codex_usage.git_separator', '#[fg=brightblack]', prefs))
        self.readings = {}

    def edge(self, role, text):
        color = edge_style(text, self.prefs, 'agents', 'agents.' + role)
        return color + text + '#[default]' if color else text

    def show(self, key, default=True):
        if key == 'weekly-limit' and not self.options.get('usage', True):
            return False
        setting = self.options.get('fields', {}).get(key.replace('-', '_'), 'auto')
        return setting == 'show' or (setting == 'auto' and default)

    def field(self, key, value, base=''):
        if not value:
            return ''
        role = 'agents.' + key.replace('-', '_')
        return style(role, base, self.prefs) + literal(value) + '#[default]'

    def icon(self, key, fallback):
        return glyph('agents.' + key, fallback, self.prefs)

    def linked(self, *parts):
        return self.space.join(filter(None, parts))

    def numbered(self, name, fallback, number):
        icon = self.icon(name + 's', fallback)
        child = name == 'subagent'
        count = self.field(name + '_count', str(number),
                           '#[fg=brightblue,bold]' if child else '#[fg=default,bold]')
        if not icon:
            return count
        # A Nerd Font glyph can extend into the next cell. Paint the first
        # blank with it, before resetting the style, without widening the row.
        space = self.fmt.get('spacer', ' ')
        padding = space[:1] if space.startswith((' ', '\u00a0')) else ''
        glyph_style = '#[fg=blue,nobold]' if child else '#[nobold]'
        return self.field(name + 's', icon + padding, glyph_style) + literal(space[len(padding):]) + count

    def percentage(self, key, text, value, base):
        """Apply the context field's weight only to the number and percent sign."""
        role = 'agents.' + key.replace('-', '_')
        fields = style_fields(role, self.prefs)
        color = style(role, base, self.prefs, fields=fields.keys() - {'bold'})
        before, _, after = text.rpartition(value)
        weight = '#[bold]' if fields.get('bold', True) else '#[nobold]'
        return (color + literal(before) + weight + value + '#[default]' +
                (color + literal(after) + '#[default]' if after else ''))

    def level_style(self, level):
        return style('codex_usage.' + level, '#[fg=' + quota.COLORS[level] + ']', self.prefs)

    def budget_color(self, remaining):
        level, _ = quota.layout(remaining, self.prefs)
        return self.level_style(level)

    def context_style(self, used):
        base = ''
        if self.options.get('context_color') != 'fixed':
            # Share the theme colors, but measure quarters of context consumed.
            level = ('good', 'medium', 'low', 'critical')[min(used // 25, 3)]
            base = self.level_style(level)
        return style('agents.context', base, self.prefs)

    def reading(self, row):
        provider = row['harness']
        title = row['fields'].get('weekly-limit')
        if title:
            return int(title[:-1]), False
        if provider not in self.readings:
            self.readings[provider] = usage(self.prefs, provider)
        return self.readings[provider]

    def limit(self, row):
        if not self.show('weekly-limit'):
            return ''
        value, stale = self.reading(row)
        if value is None:
            return ''
        text = slice_glyph(value) + ' ' + str(int(value)) + '%' + ('~' if stale else '')
        return self.field('weekly-limit', text, style('agents.usage', self.budget_color(value), self.prefs))

    def badge(self, row, overall=False):
        if not self.options.get('harness', True):
            return ''
        name = row['harness']
        if overall:
            base = self.budget_color(self.reading(row)[0] if self.show('weekly-limit') else None)
        else:
            base = row['marker_style']
        return self.field('harness', self.icon(name, BADGES.get(name, name)), base)

    def tasks(self, counts, available, native=''):
        """Use short labels before moving a whole two-count group to the next row."""
        todo, steps = counts
        icon = self.icon('tasks', '󰄬')
        def block(text):
            text = ' '.join(filter(None, (icon, text)))
            return self.field('task-progress', text, '#[fg=green]')
        if todo and steps and todo != steps:
            full = block('Todo %d/%d · Steps %d/%d' % (*todo, *steps))
            return full if cells(full) <= available else block('T %d/%d · S %d/%d' % (*todo, *steps))
        if native:
            return self.field('task-progress', native)
        return block('%d/%d' % (todo or steps))

    def reasoning(self, value):
        level = value.lower().replace('very high', 'xhigh').replace('extra high', 'xhigh')
        if level not in EFFORT:
            return self.field('reasoning', value)
        letter, icon, color = EFFORT[level]
        mode = self.options.get('reasoning_format', 'labels')
        if mode == 'icons':
            value = self.icon('reasoning.' + level, icon)
        elif mode == 'letters':
            value = self.fmt.get('reasoning', {}).get(level, letter)
        elif mode == 'labels':
            value = 'persist' if level == 'persistent' else level
        return self.field('reasoning.' + level, value, style('agents.reasoning', '#[fg=' + color + ']', self.prefs))

    def context(self, fields, compactions):
        shown = self.options.get('context_value', 'used')
        labels = []
        for kind in ('remaining', 'used'):
            key = 'context-' + kind
            if not self.show(key, shown == kind):
                continue
            other = 'context-' + ('used' if kind == 'remaining' else 'remaining')
            if key not in fields and other not in fields:
                continue
            pct = int(fields[key][:-1]) if key in fields else 100 - int(fields[other][:-1])
            if kind == 'used' and pct == 0:
                continue
            used = pct if kind == 'used' else 100 - pct
            filled = used if self.options.get('context_meter', 'used') == 'used' else 100 - used
            mode = self.options.get('context_label', 'counting-rods')
            label = ''
            if mode == 'counting-rods' and RODS:
                label = RODS[max(0, filled - 1) // 20]
            elif mode != 'none':
                label = (context_meter(filled) if mode == 'dynamic' else
                         'ctx' if mode == 'compact' else self.icon('context', ''))
            value = f'{pct}%'
            labels.append(self.percentage(key, (label + ' ' if label else '') + value, value, self.context_style(used)))
        if compactions and self.options.get('compactions', True):
            labels.append(self.numbered('compaction', '', compactions))
        return self.linked(*labels)

    def model(self, fields):
        model = effort = ''
        if self.show('model-with-reasoning') or 'model-with-reasoning' not in fields:
            if self.show('model') and fields.get('model'):
                text = fields['model']
                name, version = compact_model(text) if self.options.get('model_format', 'compact') == 'compact' else (text, '')
                model = self.linked(self.field('model', name, '#[fg=yellow]'),
                                    self.field('version', version, '#[fg=yellow,bold]'))
            if self.show('reasoning') and fields.get('reasoning'):
                effort = self.reasoning(fields['reasoning'])
        if 'model-with-reasoning' in fields:
            model = style('agents.model_with_reasoning', '', self.prefs) + model if model else ''
        return self.model_separator.join(filter(None, (model, effort)))

    def compact(self, row):
        fields = row['fields']
        base = row['marker_style']
        activity = (self.field('activity', fields.get('activity'), base)
                    if self.show('activity') and not row.get('moved_spinner') else '')
        state = fields.get('run-state')
        if not state and row['state'] != 'unknown':
            state = 'Thinking' if row.get('thinking') else row['state'].capitalize()
        yield 'activity', self.linked(activity, self.field('run-state', state, base) if self.show('run-state') else '')
        if row.get('progress'):
            yield 'tasks', row['progress']
        if fields.get('five-hour-limit') and self.show('five-hour-limit', False):
            value = fields['five-hour-limit']
            yield 'five-hour-limit', self.field('five-hour-limit', '5h ' + value, self.budget_color(int(value[:-1])))
        yield 'weekly-limit', self.limit(row)
        if self.show('used-tokens'):
            yield 'used-tokens', self.field('used-tokens', fields.get('used-tokens'))
        tokens = []
        for name, (icon, fallback) in TOKEN_ICONS.items():
            value = fields.get(name, '')
            if self.show(name) and has_tokens(value):
                tokens.append(self.field(name, self.icon(icon, fallback) + value))
        yield 'tokens', self.linked(*tokens)
        yield 'context', self.context(fields, row.get('compactions'))
        yield 'model', self.model(fields)
        for name in ('thread', 'thread-title'):
            value = fields.get(name)
            if value and self.show(name, not status.UUID.fullmatch(value)):
                yield 'thread', self.field(name, value)
                break
        for key in EXTRAS:
            if self.show(key, False) and key in fields:
                yield key, self.field(key, row['raw'][key])

    def original(self, row, header, summary):
        # The activity glyph has a single space on each side.
        items = [(key, text) for key, text in row['raw'].items()
                 if self.show(key) and not (key == 'activity' and row.get('moved_spinner'))]
        progress = row.get('progress')
        if not fraction(row['fields'].get('task-progress')):
            items = [(key, text) for key, text in items if key != 'task-progress']
            if progress:
                pos = next((i + 1 for i, (key, _) in enumerate(items) if key == 'run-state'), None)
                if pos is None:
                    pos = next((i for i, (key, _) in enumerate(items) if key in (
                        'five-hour-limit', 'weekly-limit', 'used-tokens', *TOKEN_ICONS)), len(items))
                items.insert(pos, ('task-progress', ''))
        text, rest, previous = header, '', ''
        for key, value in items:
            if key in TOKEN_ICONS and not has_tokens(row['fields'][key]):
                continue
            separator = self.separators[0] if not previous else (
                ' ' if 'activity' in (previous, key) else self.field('separator', ' | '))
            base = ''
            if key in ('activity', 'run-state'):
                base = row['marker_style']
            elif key in ('context-remaining', 'context-used'):
                pct = int(row['fields'][key][:-1])
                if key == 'context-used' and pct == 0:
                    continue
                base = self.context_style(pct if key == 'context-used' else 100 - pct)
            elif key in ('weekly-limit', 'five-hour-limit'):
                base = self.budget_color(int(row['fields'][key][:-1]))
            elif key == 'reasoning':
                level = value.lower().replace('extra high', 'xhigh').replace('very high', 'xhigh')
                if level in EFFORT:
                    base = style('agents.reasoning.' + level, '#[fg=' + EFFORT[level][2] + ']', self.prefs)
            if key == 'task-progress':
                if not progress:
                    continue
                if not rest:
                    available = self.width - cells(text + separator if text else '')
                    block = self.tasks(progress, available, value)
                    if cells(block) <= available:
                        text += (separator if text else '') + block
                        previous = key
                        continue
                prefix = (summary + self.separators[1] if summary else '') + (rest + separator if rest else '')
                available = self.width - cells(prefix)
                block = self.tasks(progress, available, value)
                if cells(block) > available:
                    continue
                rest += (separator if rest else '') + block
                if cells(block) == available:
                    break  # An ellipsis for a later field would truncate the count.
                previous = key
                continue
            block = (self.percentage(key, value, row['fields'][key], base)
                     if key in ('context-remaining', 'context-used') else self.field(key, value, base))
            if rest:
                rest += separator + block
            elif text and cells(text + separator + block) > self.width:
                rest = block
            else:
                text += (separator if text else '') + block
            previous = key
        return text, rest

    def header(self, owner, agents, *, overall=False):
        badge = self.badge(owner, overall=overall)
        if owner['harness'] != 'codex':
            return self.linked(badge, self.counts([r for r in agents if r['harness'] != 'codex']))
        sources = [r for r in agents if r['harness'] == 'codex'] if overall else [owner]
        children = ''
        if self.options.get('counts', True):
            # The worker counts distinct active children per parent. A resumed
            # parent can appear in multiple panes, even after pane deduplication.
            parents = {}
            for row in sources:
                thread, n = row.get('thread'), row.get('subagents')
                if thread and status.UUID.fullmatch(thread) and type(n) is int and 0 < n <= MAX_AGENTS:
                    parents[thread] = n
            if parents:
                children = self.numbered('subagent', '', sum(parents.values()))
        spinner = ''
        if self.show('activity') and (badge or children):
            for row in sources:
                frame = row['fields'].get('activity')
                if frame and frame in ACTIVITY_FRAMES and row['state'] == 'working':
                    if overall:
                        enabled = self.prefs.get('options', {}).get('indicators', {}).get('plan', {}).get('enabled', True)
                        base = state_style(row if enabled else dict(row, plan=False), self.prefs)
                    else:
                        base = row['marker_style']
                    spinner = self.field('activity', frame, base)
                    if not overall:
                        row['moved_spinner'] = True
                    break
        return self.linked(badge, spinner, children)

    def counts(self, agents):
        if len(agents) < 2 or not self.options.get('counts', True):
            return ''
        active = sum(row['state'] == 'working' for row in agents)
        total = self.field('total', str(len(agents)), '#[fg=default,bold]')
        if not active:
            return total
        return (self.field('running', str(active), '#[fg=cyan,bold]') +
                self.field('slash', '/', '#[fg=brightblack,nobold]') + total)

    def place(self, current, summary, blocks, overflow):
        """Flow whole groups left to right. Only a thread name may end in an ellipsis."""
        lines = [current, summary]
        blocks = [(key, text) for key, text in blocks if text]
        # Give the lower line useful content even with a minimal title. Keep
        # the quota with totals unless a narrow client needs another break.
        split = None
        if overflow and not summary:
            split = next((key for key, _ in blocks if key in ('context', 'model', 'thread')), 'weekly-limit')
        index = 0
        previous = ''
        for key, block in blocks:
            usage = key in ('used-tokens', 'tokens') and previous in ('weekly-limit', 'used-tokens')
            joiner = self.space if usage else self.separators[index]
            if key == 'tasks':
                counts = block
                block = self.tasks(counts, self.width - cells(lines[index] + joiner if lines[index] else ''))
            candidate = joiner.join(filter(None, (lines[index], block)))
            if not index and overflow and lines[0] and (key == split or cells(candidate) > self.width):
                index = 1
                if key == 'tasks':
                    block = self.tasks(counts, self.width - cells(summary + self.separators[1] if summary else ''))
                candidate = self.separators[1].join(filter(None, (summary, block)))
            if cells(candidate) <= self.width or (key == 'thread' and
                    cells(candidate) - cells(block) + 4 <= self.width):
                lines[index] = candidate
                previous = key
        return lines

    def line(self, role, text):
        if not text:
            return ''
        # Only the shared style fills unused columns. Field resets inside
        # the padded sections restore this row's own background.
        base = style('agents.' + role, self.base, self.prefs)
        return (base + '#[push-default]' + self.edge(role, self.before) + clip(text, self.width) +
                self.edge(role, self.after) + '#[pop-default]#[default]')

    def render(self, inventory, session, items, compactions=None, *, socket=None, watch=None, progress=None):
        if not self.options.get('enabled', True) or self.width < 2:
            return '', ''
        unique = {}
        focused = None
        for pane in inventory:
            if not pane['harness']:
                continue
            if pane['pane'] not in unique:
                title = pane['title'] if pane['harness'] == 'codex' else ''
                fields = parse_title(title, items)
                raw = parse_title(title, items, raw=True)
                unique[pane['pane']] = dict(pane, fields=fields, raw=raw)
                unique[pane['pane']].pop('title', None)
                unique[pane['pane']].pop('cwd', None)
            if pane['session'] == session and pane['focused'] and self.options.get('current', True):
                focused = unique[pane['pane']]
        if not unique:
            return '', ''
        agents = list(unique.values())
        totals = None
        if self.show('task-progress'):
            visible = agents if self.options.get('sessions', True) else ([focused] if focused else [])
            selected, totals = task_counts(visible, focused, progress)
            if focused:
                focused['progress'] = selected
        if focused:
            focused['marker_style'] = focused_style(focused, agents, self.prefs, socket, watch)
            if watch and watch.targets:
                def redraw(active):
                    focused['marker_style'] = focused_style(focused, agents, self.prefs, None, active=active)
                    return self.layout(agents, focused, totals)
                watch.redraw = redraw
        return self.layout(agents, focused, totals, compactions)

    def layout(self, agents, focused, totals, compactions=None):
        show_sessions = self.options.get('sessions', True)
        primary = next((r for r in agents if r['harness'] == 'codex'), focused or agents[0])
        # Move the badge and counts as one unit. A different focused harness
        # keeps its own identity while Codex stays in the server summary.
        on_top = focused and (focused['harness'] == primary['harness'] or not show_sessions)
        current = ''
        summary = ''
        if on_top:
            current = self.header(focused, agents)
        elif focused:
            current = self.badge(focused)
        if show_sessions:
            if not on_top:
                summary = self.header(primary, agents, overall=True)
            limit = ''
            if not on_top or (self.options.get('preset') == 'codex' and 'weekly-limit' not in focused['raw']):
                limit = self.limit(primary)
            if totals:
                available = self.width - cells(summary + self.separators[1] if summary else '')
                tasks = self.tasks(totals, available - cells(self.separators[1] + limit if limit else ''))
                if cells(tasks) <= available:
                    summary = self.separators[1].join(filter(None, (summary, tasks)))
            if limit:
                candidate = self.separators[1].join(filter(None, (summary, limit)))
                if cells(candidate) <= self.width:
                    summary = candidate
        overflow = show_sessions and self.options.get('overflow', True)
        if focused:
            if self.options.get('preset') == 'codex' and focused['raw']:
                current, rest = self.original(focused, current, summary)
                if rest and overflow and cells(summary) < self.width:
                    summary = self.separators[1].join(filter(None, (summary, rest)))
            else:
                if self.options.get('compactions', True) and compactions and focused['harness'] == 'codex':
                    thread = focused['thread'] or focused['fields'].get('thread-id')
                    if thread:
                        focused['compactions'] = compactions(thread)
                current, summary = self.place(current, summary, self.compact(focused), overflow)
        return self.line('current', current), self.line('sessions', summary)


def client_rows(socket, session, width, watch=None):
    prefs = read_preferences()
    opts = prefs.get('options', {}).get('agents', {})
    if not opts.get('enabled', True) or not (opts.get('current', True) or opts.get('sessions', True)):
        return '', ''
    inventory = status.agent_inventory(socket)
    if not any(pane['harness'] for pane in inventory):
        return '', ''
    items = configured_items() if any(pane['harness'] == 'codex' for pane in inventory) else ()
    count = None
    if opts.get('compactions', True) and (HERE / 'codex_compactions.py').is_file():
        from codex_compactions import count
    return Rows(prefs, width).render(inventory, session, items, count, socket=socket, watch=watch,
                                     progress=progress_snapshot)
