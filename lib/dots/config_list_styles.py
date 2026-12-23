"""Resolve representative terminal styles for the human Config list."""
from dataclasses import dataclass
from functools import cached_property
import json
import re
from types import SimpleNamespace

from style_catalog import APPS, fields as catalog_fields
from style_config import ATTRS
from terminal_style import display_sgr


def indicator_layers(state):
    return {'thinking': ('working', 'thinking'), 'plan': ('working', 'plan'),
            'plan_idle': ('open', 'plan_idle'), 'plan_ready': ('finished', 'plan_ready'),
            'todo_idle': ('open',), 'unnamed': ('open',)}.get(state, (state,))


def tmux_indicator_roles(state, *, focus='active', harness='codex'):
    """Match the marker layers used by the tmux window renderer."""
    layers = indicator_layers(state)
    from harness_indicators import marker_roles
    return marker_roles(layers, harness, focus=focus)


def tmux_marker_sample(styles, options, state, *, focus='active', harness='codex'):
    """Model one window offline. Never probe a terminal, account or usage cache."""
    from harness_indicators import SLICE_FALLBACK, marker_choice, slice_glyph, working_layer
    from tmux_controls import ICONS
    from config_view import Glyph
    layers = indicator_layers(state)
    settings = options.get('indicators', {})
    thread = settings.get('open', {}).get('icon_mode') == 'thread'
    named = state != 'unnamed' if thread and layers[0] == 'open' else None
    suffix = state if state in ('question', 'waiting') else None
    icons = {key: value for key in ICONS | {'status.working', 'status.waiting'}
             if (value := styles.icon(key, None, app='tmux')) is not None}
    (marker, source), (tail, tail_source) = marker_choice(
        harness, layers, suffix, settings, icons, named=named, todo_idle=state == 'todo_idle')
    if (marker != '' and harness == 'codex' and layers[0] == 'working'
            and options.get('agents', {}).get('spinner', True) and working_layer(layers, settings) is None):
        from progress_preferences import Appearance
        source = 'spinner example · fallback ' + ('slice' if marker is None else marker)
        marker = Appearance(spinner='nerd-font').spinner(0, True)
    elif marker is None:
        source += ' · 50% example · fallback ' + SLICE_FALLBACK[harness]
        marker = slice_glyph(50)
    if tail:
        source = source + ' + ' + tail_source if marker else tail_source
        marker = (marker + ' ' if marker else '') + tail
    if not marker:
        source += ' · hidden'
    fields = {'bold': True} if layers[0] in ('working', 'finished', 'attention') else {}
    for role in tmux_indicator_roles(state, focus=focus, harness=harness):
        fields = styles.style(role, fields, app='tmux')
    if fields.get('fg'):
        foreground = fields['fg']
        source += ' · ' + foreground
        if foreground.startswith('colors.'):
            source += ' (' + styles.color(foreground) + ')'
    if harness == 'codex' and state.startswith('plan') and not settings.get('plan', {}).get('enabled', True):
        source += ' · Plan detection disabled'
    return Glyph(marker or '(empty)', '0;' + styles.sgr_fields(fields), source)


def marker_example(styles, options, key, *, configured=None):
    role = key.partition('apps.tmux.')[2]
    parts = role.split('.')
    harness = 'codex'
    if parts[0] == 'harness' and len(parts) >= 2:
        harness = parts[1]
        state = parts[2] if len(parts) > 2 else 'open'
    elif parts[0] in ('indicators', 'status') and len(parts) >= 2:
        state = {'check': 'finished', 'question_suffix': 'question'}.get(parts[1], parts[1])
    elif role == 'agents.spinner':
        state = 'working'
    else:
        return ''
    if state == 'thinking' and harness != 'codex':
        return ''
    if (state not in ('open','unnamed','todo_idle','working','thinking','plan','plan_idle',
                      'plan_ready','waiting','question','finished','attention')
            or harness not in ('codex','claude','pi')):
        return ''
    current = tmux_marker_sample(styles, options, state, harness=harness)
    # Lists already show the configured glyph and its source. Explain only
    # replacements there, keeping both focus examples in the detail view.
    if configured == current.text:
        return ''
    example = current.text + ' · ' + current.annotation
    if configured is None and state in ('open', 'unnamed', 'todo_idle', 'plan_idle'):
        inactive = tmux_marker_sample(styles, options, state, focus='inactive', harness=harness)
        return 'Current ' + example + ' / inactive ' + inactive.text + ' · ' + inactive.annotation
    return example


@dataclass
class Sample:
    fields: dict
    code: str
    context: str = ''
    incomplete: bool = False


class ListStyleResolver:
    def __init__(self, styles, fallbacks, menu=None):
        self.styles = styles if fallbacks.active else styles.without_published_palette()
        self.fallbacks = fallbacks
        self.menu = menu or {}
        self._template_tokens = {}

    @cached_property
    def published(self):
        from config_icon_samples import PublishedSamples
        return PublishedSamples(self.styles, active=self.fallbacks.active)

    @cached_property
    def help(self):
        from help_presentation import HelpStyles
        return HelpStyles(styles=self.styles, controls=SimpleNamespace(values=self.fallbacks.config))

    @cached_property
    def package_styles(self):
        from config_pkgs import core
        if not (self.styles.root / 'plugins/pkgs/pkgs_lib/presentation.py').is_file():
            return {}
        try:
            core(self.styles.root)
            from pkgs_lib.presentation import resolved
        except ImportError:
            return {}
        return resolved(self.styles)

    def sample(self, fields, context='', *, incomplete=False):
        effective = {key: value for key, value in fields.items() if value is not None}
        # tmux and Vivid can choose a terminal palette index independently
        # from the Dots semantic palette. Keep that exact color in the swatch.
        sgr_fields = dict(effective)
        indexed = []
        for key, code in (('fg', '38'), ('bg', '48')):
            token = str(effective.get(key, ''))
            match = re.fullmatch(r'ansi\(([0-9]{1,3})\)|color([0-9]{1,2})', token)
            if match:
                index = int(match[1] or match[2])
                indexed.append(f'{code};5;{index}')
                sgr_fields.pop(key)
        code = ';'.join(('0', self.styles.sgr_fields(sgr_fields), *indexed))
        return Sample(effective, code, context, incomplete)

    def decoded(self, code, configured, context=''):
        fields = display_sgr(code)
        # Keep the user's spelling when it describes exactly the color on screen.
        for key in ('fg', 'bg'):
            token = configured.get(key)
            if isinstance(token, str) and key in fields:
                rendered = display_sgr(self.styles.sgr_color(token, key == 'bg'))
                if key in rendered and fields[key] == rendered[key]:
                    fields[key] = token
        return Sample(fields, code, context)

    def icon(self, role, app, configured):
        from config_icon_samples import menu_entry
        from config_view import icon_sample
        if app == 'cli' and not menu_entry(role) and role.startswith(('files.', 'git.', 'hosts.')):
            native = self.published.effective(role)
            if native:
                return Sample(native.fields, native.code, native.context)
        tmux = self.fallbacks.config.get('apps', {}).get('tmux', {})
        sample = icon_sample(self.styles, 'apps.' + app + '.' + role, '', tmux, menu_formatting=self.menu)
        context = 'menu' if app == 'cli' and menu_entry(role) else ''
        return self.decoded(sample.code, configured, context)

    @cached_property
    def tmux_colors(self):
        from config_icon_samples import tmux_colors
        from resources import Resources
        return tmux_colors(self.styles.root, Resources().root if self.fallbacks.active else None)

    def tmux(self, role, configured):
        from tmux_controls import SPANS, STATES
        parts = role.split('.')
        component, state = parts[0], parts[1] if len(parts) > 1 else ''
        # Only show state-dependent values for a row selecting that state.
        if component == 'battery' and state in ('critical', 'low', 'normal', 'charging', 'unknown'):
            colors = dict(critical='red', low='yellow', normal='green', charging='green', unknown='muted')
            fields = self.styles.style('battery.' + state, {'fg': colors[state]}, app='tmux')
            if len(parts) == 3:
                fields = self.styles.style('battery.' + parts[2], fields, app='tmux')
            return self.sample({**fields, **configured})
        if component == 'daylight' and state in ('day', 'night'):
            return self.sample({'fg': 'yellow' if state == 'day' else 'blue', **configured})
        if component == 'clock':
            fields = {'bold': True, 'bg': self.tmux_colors.get('termux-clock-bg')}
            return self.sample({**fields, **configured}, '' if configured.get('fg') else 'daylight foreground',
                               incomplete=not configured.get('fg'))
        if component == 'indicators' and state in ('copy', 'prefix', 'zoom'):
            key = 'prefix' if state == 'prefix' else 'indicator'
            fields = {part: self.tmux_colors.get(key + '-' + part) for part in ('fg', 'bg')}
            fields = self.styles.style('indicators.' + state, dict(fields, bold=True), app='tmux')
            return self.sample({**fields, **configured})
        if component == 'codex_usage':
            colors = dict(good='green', medium='yellow', low='ansi(208)', critical='red', unknown='color8')
            if not state:
                return self.sample({'bold': True, **configured})
            if state in colors:
                fields = self.styles.style('codex_usage', {'bold': True}, app='tmux')
                foreground = fields.get('fg') or configured.get('fg') or colors[state]
                fields.update(configured, fg=foreground)
                return self.sample(fields)
        if component == 'indicators' and state in ('open', 'working', 'thinking', 'plan', 'plan_idle', 'plan_ready', 'waiting', 'question', 'attention', 'finished'):
            fields = {'bold': True} if state in ('working','thinking','plan','plan_ready') else {}
            focus = parts[2] if role in ('indicators.open.active','indicators.open.inactive') else 'active'
            for name in tmux_indicator_roles(state, focus=focus):
                fields = self.styles.style(name, fields, app='tmux')
            if role == 'indicators.open' and 'fg' not in configured:
                return self.sample(fields, 'current window')
            return self.sample({**fields, **configured}, 'tmux window state' if not fields and not configured else '',
                               incomplete=not fields and not configured)
        if component in ('tabs', 'session', 'window'):
            base = {}
            if component == 'tabs' and state in STATES:
                if state in ('alert', 'finished', 'plan_ready'):
                    fg, bg = 'window-alert-fg', 'window-alert-bg'
                elif state == 'active':
                    fg, bg = 'termux-tab-current-fg', 'termux-current-bg'
                else:
                    fg, bg = 'termux-inactive-fg', 'termux-inactive-bg'
                base = dict(fg='color10' if state == 'finished' else self.tmux_colors.get(fg),
                            bg=self.tmux_colors.get(bg), bold=True)
            if component == 'session':
                multiple = self.fallbacks.config.get('apps', {}).get('tmux', {}).get('session', {}).get('multiple')
                if not multiple and state in ('active', *SPANS, ''):
                    base = dict(fg=self.tmux_colors.get('termux-current-fg'),
                                bg=self.tmux_colors.get('termux-current-bg'), bold=True)
                base = self.styles.style(component, base, app='tmux')
            if state == 'plan_ready':
                base = self.styles.style('window.attention', dict(base, bold=True), app='tmux')
                base = self.styles.style(component + '.finished', base, app='tmux')
                base = self.styles.style(component + '.plan_ready', base, app='tmux')
            if state in (*STATES, 'attention') and len(parts) == 3 and parts[2] in SPANS:
                base = self.styles.style(component + '.' + state, base, app='tmux')
                base = self.styles.style(component + '.' + parts[2], base, app='tmux')
            configured = {**base, **configured}
        return self.sample(configured, '' if configured else 'tmux status at runtime', incomplete=not configured)

    @cached_property
    def todo_codes(self):
        from picker_style import named_styles
        from resources import Resources
        return named_styles(SimpleNamespace(resources=Resources()))

    def cli(self, role, configured):
        head, _, tail = role.partition('.')
        if head in ('ui', 'status'):
            from style_config import ANSI, ROLES
            code = next((code for code, target in ROLES.items() if target == role), None)
            if code:
                default = next(hue for hue, index in ANSI.items() if str(index) == code)
                base = {'fg': default}
                if role == 'ui.heading':
                    base['bold'] = True
                return self.sample({**base, **configured})
        if head == 'help':
            return self.sample(self.help.style(tail))
        if head == 'progress':
            from progress_preferences import fields
            return self.sample(fields(self.styles, tail))
        if head == 'pkgs':
            if tail in self.package_styles:
                return self.decoded(self.package_styles[tail], configured)
            return self.sample(configured, '' if configured else 'pkgs style unavailable', incomplete=not configured)
        if head in ('fonts', 'wiki', 'clipboard'):
            base = {'heading': 'ui.heading', 'label': 'ui.label'}.get(tail, 'ui.foreground')
            if (head == 'fonts' and tail in ('identity', 'version') or
                    head == 'wiki' and tail in ('page', 'url')):
                base = 'ui.accent'
            elif head == 'wiki' and tail in ('section', 'snippet'):
                base = 'ui.heading' if tail == 'section' else 'ui.muted'
            elif head == 'clipboard' and tail == 'error':
                base = 'status.error'
            inherited = self.styles.style(base, app='cli')
            if head == 'clipboard' and configured:
                return self.sample(configured)
            context = 'font details' if role == 'fonts.glyph' else ''
            return self.sample({**inherited, **configured}, context)
        if head == 'todo':
            key = {'status.open': 'bold_bright_green', 'status.doing': 'blue', 'status.blocked': 'yellow',
                   'status.done': 'green', 'status.removed': 'muted', 'priority.high': 'bold_warning',
                   'priority.normal': 'orange', 'priority.low': 'bold_muted'}.get(tail)
            if tail.startswith('field.'):
                field, part = tail[6:].rsplit('.', 1)
                if part == 'label' and field not in ('acceptance', 'notes'):
                    return self.sample(configured or self.styles.style('ui.label', {'fg': 'bright_blue'}, app='cli'))
                if part == 'value':
                    key = {'title': 'emphasis', 'subgoal_title': 'emphasis', 'alias': 'accent',
                           **dict.fromkeys(('notes', 'acceptance', 'tags', 'created', 'updated', 'completed',
                                            'removed', 'subgoals'), 'foreground')}.get(field)
            if key and self.fallbacks.active and not configured:
                return self.decoded(self.todo_codes[key], {})
            if key or tail.startswith('field.'):
                return self.sample(configured, '' if configured else 'Todo field at runtime', incomplete=not configured)
        if head == 'menu':
            return self.sample(configured, '' if configured else 'terminal default')
        return self.sample(configured)

    @cached_property
    def published_bindings(self):
        """Only the active, successfully published template preferences apply."""
        if not self.fallbacks.active:
            return {}
        from resources import Resources, read_data
        try:
            doc = json.loads(read_data(Resources().root / 'preferences.json'))
        except (ValueError, RecursionError):
            return {}
        if isinstance(doc, dict) and doc.get('schema') == 1 and isinstance(doc.get('apps'), dict):
            return doc['apps']
        return {}

    def template_fields(self, app, role, fields):
        """Follow theme_styles.tokens for color slots used by the shipped template."""
        from resources import read_data
        if app not in self._template_tokens:
            template = {'fzf': 'fzf.sh', 'tmux': 'tmux.conf', 'gum': 'gum_env.sh', 'yazi': 'yazi.toml'}[app]
            source = read_data(self.styles.root / 'default/themed' / (template + '.tpl'))
            self._template_tokens[app] = set(re.findall(r'\{\{\s*([a-zA-Z0-9_]+)\s*\}\}', source))
        tokens = self._template_tokens[app]
        fields = dict(fields)
        context = ''
        for field in ('fg', 'bg'):
            if app + '_' + role.replace('.', '_') + '_' + field not in tokens:
                continue
            value = fields.get(field)
            if value is None:
                row = self.published_bindings
                for key in (app, 'colors', role, field):
                    row = row.get(key) if isinstance(row, dict) else None
                if not isinstance(row, str) or not (re.fullmatch(r'#[a-fA-F0-9]{6}', row) or row in ('default', 'reset')):
                    context = 'theme token unset'
                    continue
                value = row
                if not context:
                    context = 'published theme'
            if value in ('default', 'reset'):
                if app == 'tmux':
                    value = 'default'
                elif self.fallbacks.active and not self.styles.palette.get('foreground'):
                    value = '#ffffff'
                else:
                    value = 'foreground'
            elif self.fallbacks.active and self.styles.palette:
                # The native renderer accepts concrete RGB only. A configured
                # ANSI name absent from this palette takes its foreground.
                resolved = self.styles.color(value)
                if not re.fullmatch(r'#[a-fA-F0-9]{6}', resolved):
                    value = 'foreground' if self.styles.palette.get('foreground') else '#ffffff'
            fields[field] = value
        return fields, context

    def for_app(self, role, provided, app):
        configured = {**provided, **self.styles.style(role, app=app)}
        supported = catalog_fields(role, app)
        if supported:
            configured = {key: value for key, value in configured.items() if key in supported}
        if role.startswith('icons.') and app in ('cli', 'tmux'):
            return self.icon(role[6:], app, configured)
        if app == 'cli':
            return self.cli(role, configured)
        if app in ('fzf', 'gum', 'yazi', 'tmux'):
            configured, context = self.template_fields(app, role, configured)
            if app == 'tmux':
                result = self.tmux(role, configured)
                if context and (not result.context or result.context == 'tmux status at runtime'):
                    result.context = context
                    result.incomplete = context == 'theme token unset'
                return result
            return self.sample(configured, context or ('' if configured else app + ' at runtime'),
                               incomplete=context == 'theme token unset' or not configured)
        if app == 'completion':
            from completion_preferences import DEFAULTS
            if role in DEFAULTS:
                return self.sample({'fg': DEFAULTS[role], 'bold': role == 'heading', **configured})
        if app == 'wttr' and role in ('daylight.sunrise', 'daylight.sunset'):
            from wttr.styling import DETAIL_COLORS
            return self.sample({'fg': DETAIL_COLORS[role.split('.')[1]], **configured})
        return self.sample(configured, '' if configured else app + ' at runtime', incomplete=not configured)

    def shared_sample(self, samples, declarations):
        """Compare the style drawn on screen; provenance can differ for equal colors."""
        def terminal_value(key, state):
            if key not in ('fg', 'bg'):
                return state.get(key, False)
            value = state.get(key, 'reset')
            if isinstance(value, str) and re.fullmatch(r'color[0-9]+', value):
                rgb = self.styles.palette.get(value)
                if isinstance(rgb, str) and re.fullmatch(r'#[a-fA-F0-9]{6}', rgb):
                    return rgb.lower()
            return value

        rendered = [display_sgr(sample.code) for sample in samples]
        declared = display_sgr(self.sample(declarations).code)
        common = {}
        varies = False
        keys = dict.fromkeys(key for sample in samples for key in sample.fields)
        for key in keys:
            states = [terminal_value(key, fields) for fields in rendered]
            if not all(state == states[0] for state in states):
                varies = True
                continue
            if any(sample.incomplete and key not in sample.fields for sample in samples):
                continue
            # Preserve a declared reference only if every consumer renders it.
            if key in declarations and terminal_value(key, declared) == states[0]:
                common[key] = declarations[key]
            elif all(sample.fields.get(key) == samples[0].fields.get(key) for sample in samples):
                common[key] = samples[0].fields.get(key)
            else:
                common[key] = states[0]

        uncertainty = {sample.context if sample.incomplete else '' for sample in samples}
        if varies or len(uncertainty) > 1:
            return self.sample(common, 'varies by app', incomplete=True)
        context = samples[0].context if all(sample.context == samples[0].context for sample in samples) else ''
        if all(fields == rendered[0] for fields in rendered):
            return Sample(common, samples[0].code, context, samples[0].incomplete)
        return self.sample(common, context, incomplete=samples[0].incomplete)

    def record(self, role, fields, children, *, app=None):
        from config_view import StyleRecord, style_label
        declarations = {key: value for key, value in fields.items() if value is not None}
        candidates = [app] if app else [candidate for candidate in APPS if catalog_fields(role, candidate)]
        if not candidates:
            sample = self.sample(declarations, '' if declarations else 'runtime style', incomplete=not declarations)
        elif len(candidates) == 1:
            sample = self.for_app(role, declarations, candidates[0])
        else:
            samples = [self.for_app(role, declarations, candidate) for candidate in candidates]
            sample = self.shared_sample(samples, declarations)
        visible = {}
        for key in dict.fromkeys(('fg', 'bg', 'sp', *ATTRS, *sample.fields)):
            value = sample.fields.get(key)
            if value is None or value in ('reset', 'default') and key not in declarations:
                continue
            if value is False and declarations.get(key) is not False and not any(
                    self.styles.resolve('colors', role + '.' + key, candidate)['value'] is False
                    for candidate in candidates):
                continue
            visible[key] = value
        for key, value in declarations.items():
            if value is False and key not in sample.fields and sample.context != 'varies by app':
                visible[key] = False
        context = sample.context
        if visible:
            text = style_label(visible, self.fallbacks.names)
        elif sample.incomplete:
            text, context = context or 'runtime style', ''
        else:
            text = 'terminal default'
        annotation = '(' + context + ')' if context and context != text else ''
        return StyleRecord(text, sample.code, children, annotation)
