"""Per-client agent rows. Keep pane titles in memory and escape all display data."""
import importlib.util
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'lib/dots'))
import codex_quota as quota
from codex_title import configured_items, parse_title
from harness_indicators import MODES, slice_glyph
from status_styles import cells, divider, edge_style, glyph, literal, read_preferences, style

_spec = importlib.util.spec_from_file_location('codex_status', HERE / 'codex-status.py')
status = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(status)

BADGES = {'codex': 'R', 'claude': '', 'pi': 'Pi', 'copilot': '', 'gemini': '✦'}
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
        layers = [state]
        if state == 'working' and row.get('thinking'):
            layers.append('thinking')
        if row.get('plan'):
            layers.append('plan')
    else:
        layers = ['open', 'plan_idle'] if row.get('plan') else ['open']
    first = layers[0]
    base = {'open':'default', 'working':'cyan,bold', 'waiting':'cyan',
            'question':'brightred,bold', 'finished':'brightgreen,bold',
            'attention':'brightred,bold'}[first]
    result = '#[fg=' + base + ']'
    if first in ('attention', 'finished'):
        roles = ['window.attention']
        if first == 'finished':
            roles.extend('window.' + name for name in layers)
    else:
        roles = ['status.' + first, 'icons.status.' + first]
        if first == 'open':
            roles.append('indicators.open.active')
    roles.extend('indicators.' + name for name in layers)
    roles.extend('harness.' + row['harness'] + '.' + name for name in layers)
    if editor:
        roles.append('indicators.editor.' + editor)
    for role in roles:
        result = style(role, result, prefs, fields=('fg', 'bold', 'dim', 'italic'))
    return result


def focused_style(focused, agents, prefs, socket):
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
        signals = status.plan_signals(socket, None, candidates[:status.MAX_PLAN_PANES],
                                      enabled=settings.get('plan', {}).get('enabled', True), idle_footer=True)
        for row in candidates:
            row['plan'] = signals.get(row['pane']) == 'plan'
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
        if not self.options.get('usage', True) or not self.show('weekly-limit'):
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
            show = self.options.get('usage', True) and self.show('weekly-limit')
            base = self.budget_color(self.reading(row)[0] if show else None)
        else:
            base = row['marker_style']
        return self.field('harness', self.icon(name, BADGES.get(name, name)), base)

    def tasks(self, text):
        return self.field('task-progress', ' '.join(filter(None, (self.icon('tasks', '󰄬'), text))), '#[fg=green]')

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
            label = {'dynamic': context_meter(filled), 'icon': self.icon('context', ''),
                     'compact': 'ctx', 'none': ''}[self.options.get('context_label', 'icon')]
            labels.append(self.field(key, ' '.join(filter(None, (label, str(pct) + '%'))), self.context_style(used)))
        if compactions and self.options.get('compactions', True):
            icon = self.field('compactions', self.icon('compactions', '󰑐'))
            count = self.field('compaction_count', str(compactions), style('agents.compactions', '#[bold]', self.prefs))
            labels.append(self.linked(icon, count))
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
        activity = self.field('activity', fields.get('activity'), base) if self.show('activity') else ''
        state = fields.get('run-state')
        if not state and row['state'] != 'unknown':
            state = 'Thinking' if row.get('thinking') else row['state'].capitalize()
        yield 'activity', self.linked(activity, self.field('run-state', state, base) if self.show('run-state') else '')
        if fields.get('task-progress') and self.show('task-progress'):
            yield 'tasks', self.tasks(fields['task-progress'])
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

    def original(self, row, header):
        # The activity glyph has a single space on each side.
        items = [(key, text) for key, text in row['raw'].items() if self.show(key)]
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
            block = self.field(key, value, base)
            if rest:
                rest += separator + block
            elif text and cells(text + separator + block) > self.width:
                rest = block
            else:
                text += (separator if text else '') + block
            previous = key
        return text, rest

    def counts(self, agents):
        if len(agents) < 2 or not self.options.get('counts', True):
            return ''
        active = sum(row['state'] == 'working' for row in agents)
        total = self.field('total', str(len(agents)), '#[fg=default,bold]')
        if not active:
            return total
        return (self.field('running', str(active), '#[fg=cyan,bold]') +
                self.field('slash', '/', '#[fg=brightblack,nobold]') + total)

    def aggregate_tasks(self, agents, focused):
        if not self.show('task-progress'):
            return ''
        reporting = [row for row in agents if 'task-progress' in row['fields']]
        if not reporting or reporting == [focused]:
            return ''
        tasks = [row['fields']['task-progress'].split('/') for row in reporting]
        return self.tasks('/'.join(str(sum(map(int, col))) for col in zip(*tasks)))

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
            candidate = joiner.join(filter(None, (lines[index], block)))
            if not index and overflow and lines[0] and (key == split or cells(candidate) > self.width):
                index = 1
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

    def render(self, inventory, session, items, compactions=None, *, socket=None):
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
            if pane['session'] == session and pane['focused'] and self.options.get('current', True):
                focused = unique[pane['pane']]
        if not unique:
            return '', ''
        agents = list(unique.values())
        show_sessions = self.options.get('sessions', True)
        primary = next((r for r in agents if r['harness'] == 'codex'), focused or agents[0])
        if focused:
            focused['marker_style'] = focused_style(focused, agents, self.prefs, socket)
        # Move the badge and counts as one unit. A different focused harness
        # keeps its own identity while Codex stays in the server summary.
        on_top = focused and (focused['harness'] == primary['harness'] or not show_sessions)
        current = self.badge(focused) if focused else ''
        summary = ''
        if on_top:
            current = self.linked(current, self.counts(agents))
        if show_sessions:
            if not on_top:
                summary = self.linked(self.badge(primary, overall=True), self.counts(agents))
            tasks = self.aggregate_tasks(agents, focused)
            limit = ''
            if not on_top or (self.options.get('preset') == 'codex' and 'weekly-limit' not in focused['raw']):
                limit = self.limit(primary)
            summary = self.separators[1].join(filter(None, (summary, tasks, limit)))
        overflow = show_sessions and self.options.get('overflow', True)
        if focused:
            if self.options.get('preset') == 'codex' and focused['raw']:
                current, rest = self.original(focused, current)
                if rest and overflow:
                    summary = self.separators[1].join(filter(None, (summary, rest)))
            else:
                if self.options.get('compactions', True) and compactions and focused['harness'] == 'codex':
                    thread = focused['thread'] or focused['fields'].get('thread-id')
                    if thread:
                        focused['compactions'] = compactions(thread)
                current, summary = self.place(current, summary, self.compact(focused), overflow)
        return self.line('current', current), self.line('sessions', summary)


def client_rows(socket, session, width):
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
    return Rows(prefs, width).render(inventory, session, items, count, socket=socket)
