"""Profile configuration browser; selection is separate from reviewed writes."""
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, replace
import copy
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import textwrap

from config_cli import Plan, StylePlan, ControlPlan, SettingsPlan, Presentation, digest
from profile_config import context as profile_context, schema
from profiles import available, public_report
from style_config import Styles, APPS, ANSI, ALIASES, ATTRS, current
from interaction import RichSelector, SelectionEnded, SelectionEvent, rich_fzf_available, terminal
from menu_tmux import TmuxContext, request_file, read_request, write_request
from menus import Entry, Menu, choose, dots_argv, run_action
from menu_input import prompt
from resources import clean, cells
from picker_style import fit, picker_colors, named_styles

from config_color_names import key_value, palette_names
from config_namespace import public_key
from config_sections import CATEGORIES, SHARED_CATEGORIES
HELP = ('List and Get inspect configuration; Set edits reviewed values.\n'
        'Get and Set choose a category before selecting an option.\n'
        'Enter: style fields / details / actions   Alt-F: filter / sort\n'
        'Alt-G: category   Alt-A: all leaf fields   Alt-S: profile / shared defaults\n'
        'Alt-N in Set: add environment declaration   F1: help\n'
        'Esc: back / close   Ctrl-C: cancel   Alt-P: preview   Alt-J/K: scroll preview\n\n'
        'Edit reviews the saved value, proposed value and destination before Save.\n'
        'Reset removes this profile override and shows the inherited value.\n'
        'Each save retains a transaction and an undo command.\n'
        'Environment references remain literal; sensitive values are redacted.\n'
        'Shared defaults support colors, icons, formatting and apps; overrides are optional.\n'
        'File actions use the existing workflow for the active profile only.\n'
        'Visual saves refresh affected active consumers; the selected theme is preserved.\n'
        'Refresh retries activation or applies direct visual-file edits.')


def preview_paths(value, ui):
    """Shorten display values without resolving links or changing action data."""
    if isinstance(value, str):
        return ui.path(value) if Path(value).is_absolute() else value
    if isinstance(value, list): return [preview_paths(item, ui) for item in value]
    if isinstance(value, dict): return {key: preview_paths(item, ui) for key, item in value.items()}
    return value


def display(key, value, *, ui=None, names=None):
    if key.startswith('environment.') and value is not None:
        name = key[len('environment.'):]
        value = public_report({'environment': {name: value}})['environment'][name]
    if names:
        value = key_value(names, key, value)
    if ui is not None: value = preview_paths(value, ui)
    if value is None: return 'null'
    if value == '': return '(empty)'
    if type(value) is bool: return 'true' if value else 'false'
    return clean(json.dumps(value,ensure_ascii=False) if isinstance(value,(dict,list)) else str(value))


@dataclass(frozen=True)
class Row:
    key: str
    value: object
    source: str
    destination: str
    description: str = ''
    local: bool = False
    kind: str = 'text'
    mapping: object = None
    explanation: object = None
    constraints: object = None
    visual_key: str = ''
    display_group: str = ''
    environment_key: str = ''
    inherited_from: str = ''
    marker_example: str = ''

    @property
    def group(self): return self.display_group or self.key.split('.', 1)[0]

    @property
    def owner_group(self):
        from config_keys import internal
        return internal(self.visual_key or self.key).split('.',1)[0]

    @property
    def style_parts(self):
        from config_keys import internal
        return internal(self.visual_key or self.key).split('.', 1)


class GuardedInventory:
    def check(self):
        if any(digest(Path(path)) != before for path, before in self.guards.items()):
            raise ValueError('Configuration changed; reopen the row and review again')


class WeatherInventory(GuardedInventory):
    """The active TOML is the entire editable scope of the weather picker."""
    defaults = False
    no_refresh = False
    styles = None
    names = None

    def __init__(self, root, selected):
        from config_wttr import Native
        self.root, self.selected, self.scope = root, selected, selected['current']
        self.native = Native(root, selected, guarded=True)
        self.guards = self.native.guards

    def row(self, key):
        from wttr.configuration import constraints
        value = self.native.resolve(key)['value']
        path = str(self.native.original)
        return Row(key, value, path, path, 'Native wttr TOML; next invocation, no profile inheritance',
                   True, 'native', constraints=constraints(key))


class Inventory(GuardedInventory):
    def __init__(self, root, scope, *, no_refresh=False, highlights=None):
        self.root, self.scope = Path(root), scope
        self.no_refresh = no_refresh
        self.defaults = scope == 'defaults'
        selected = profile_context(self.root, None if self.defaults else scope)
        paths = [self.root/'default'/file for file in ('icons.toml', 'colors.toml', 'config.json')]
        for layer in selected['layers']:
            paths += [Path(layer['root'])/file for file in ('profile.json', 'config.json', 'icons.toml', 'colors.toml')]
        self.guards = {str(path): digest(path) for path in paths}
        # Resolve again inside the guard interval, including inheritance.
        self.selected = profile_context(self.root, None if self.defaults else scope)
        self.styles = Styles(self.root, self.selected, defaults=self.defaults)
        from config_values import Controls,parts,lookup,MISSING,constraints,activation
        self.controls=Controls(self.root,self.selected,defaults=self.defaults)
        self.highlights = highlights
        if highlights == 'simple':
            from nvim_color_groups import simple_native_groups
            visible = simple_native_groups(self.controls.values.get('apps', {}).get('nvim', {}))
        self.rows = []
        from preference_files import appearance_file, uses_unified
        destination_root=self.root/'default' if self.defaults else Path(self.selected['layers'][-1]['root'])
        unified = uses_unified(destination_root, self.root)
        from markdown_viewer import availability
        for key in self.controls.keys():
            if key in ('formatting','apps'):continue
            if highlights == 'simple' and key.startswith(('apps.nvim.highlights.', 'apps.nvim.highlights[')) and parts(key)[3] not in visible:
                continue
            if highlights == 'all' and key.startswith('apps.nvim.color_groups.'):
                continue
            resolved=self.controls.resolve(key)
            inherited_from = resolved.get('inherited_from', '')
            local = bool(resolved['source']) and Path(resolved['source']).parent == destination_root and not inherited_from
            destination = str(destination_root / ('config.json' if unified else appearance_file(key)))
            self.rows.append(Row(key,resolved['value'],resolved['source'] or 'Not configured',destination,
                                 'Markdown renderer; next document view; available: ' + availability() if key=='apps.cli.markdown_viewer' else
                                 'Root usage logo gradient; next invocation, no theme refresh' if key=='apps.cli.logo_gradient' else
                                 'Root help tagline; empty hides the line; next invocation, no theme refresh' if key=='apps.cli.tagline' else
                                 'Shared terminal progress mode; next invocation, no theme refresh' if key=='apps.cli.progress' else
                                 'Shared progress animation. The nerd-font preset requires a compatible font.' if key=='apps.cli.spinner' else
                                 'Shared progress bar. Use default for individual bar icons or nerd-font for shaped ends.' if key=='apps.cli.progress_bar' else
                                 'Git terminal/popup view; explicit flags override; next invocation' if key=='apps.git.view' else
                                 'Popup appearance; reopen the popup to apply' if key.startswith('apps.menu.popup.') else
                                 'Fonts display; next invocation or reopened popup, no font activation' if key.startswith('apps.fonts.') else
                                 'Theme table spacing on next invocation' if key.startswith('formatting.apps.theme.') else
                                 'Wiki display; next invocation or reopened popup, no theme refresh' if key.startswith(('apps.wiki.','formatting.apps.wiki.')) else
                                 ' · '.join(activation(key)),local,'json',
                                 constraints=constraints(self.controls.defaults,key), inherited_from=inherited_from))
        if not self.defaults and not self.selected.get('override') and self.selected['current']==profile_context(self.root)['current'] and (self.root/'config/wttr/config.toml').is_file() and sys.version_info>=(3,11):
            weather = WeatherInventory(self.root, self.selected)
            self.guards.update(weather.guards)
            self.rows.extend(weather.row(key) for key in weather.native.keys())
        if not self.defaults and not self.selected.get('override') and self.selected['current']==profile_context(self.root)['current'] and (self.root/'plugins/pkgs').is_dir():
            from config_pkgs import Native, constraints as pkgs_constraints
            native=Native(self.root,self.selected,guarded=True);self.guards.update(native.guards)
            for key in native.keys():
                result=native.resolve(key)
                self.rows.append(Row(key,result['value'],str(native.original),str(native.original),
                                     'Native pkgs JSON; next invocation, no profile inheritance',True,'pkgs',constraints=pkgs_constraints(key)))
        if not self.defaults and not self.selected.get('override') and self.selected['current']==profile_context(self.root)['current'] and (self.root/'config/tmux/codex-alerts.toml').is_file() and sys.version_info>=(3,11):
            from config_codex import Native, constraints as toast_constraints
            native=Native(self.root,self.selected,guarded=True);self.guards.update(native.guards)
            for key in native.keys():
                result=native.resolve(key)
                inherited=result.get('inherited_from')
                self.rows.append(Row(key,result['value'],result['source'],str(native.original),
                                     result['activation']+'; native TOML, no profile inheritance',
                                     not inherited and result['source']==str(native.original),'codex',
                                     constraints=toast_constraints(key),inherited_from=inherited or ''))
        from config_completion import owner_value_spec, setting_value_spec
        from profile_config import settings as preference_settings
        definitions = {**schema(), 'files.backup': ('boolean', False, 'Back up occupied managed file destinations')}
        declared=preference_settings(self.root,self.selected,defaults=self.defaults)
        for key,(kind,default,description) in definitions.items():
            row=declared.get(key,dict(value=default,source='Built-in default'))
            target=str(destination_root/'config.json')
            self.rows.append(Row('settings.'+key,row['value'],row['source'],target,description,row['source']!='Built-in default' and Path(row['source']).parent==destination_root,kind,constraints=setting_value_spec(kind)))
        if not self.defaults:
            destination = str(Path(self.selected['layers'][-1]['root'])/'profile.json')
            leaf = self.selected['layers'][-1]
            if not self.selected.get('override'):
                self.rows.append(Row('profile.alias', leaf.get('alias'), destination if leaf.get('alias') else 'Canonical profile name only',
                                     destination, 'Additional variable prefix and map; does not replace the canonical name', 'alias' in leaf))
            declared_env = {}
            for layer in self.selected['layers']:
                source = str(Path(layer['root'])/'profile.json')
                declared_env.update((key, (value, source)) for key, value in layer.get('environment', {}).items())
            for key, (value, source) in declared_env.items():
                kind, _, description = definitions.get(key, ('text', None, 'Literal environment declaration'))
                path = 'environment.' + key
                self.rows.append(Row(path, value, source, destination, description, source == destination, kind,
                                     constraints=owner_value_spec(self.root, path, self.controls.defaults), environment_key=path))
            from config_namespace import environment_rows
            for variable, (value, source) in environment_rows(self.root,self.selected,runtime=True).items():
                if variable not in declared_env:
                    observed = source.startswith('runtime')
                    self.rows.append(Row('environment.'+variable, value, source, 'Runtime environment' if observed else destination,
                                         'Runtime export' if observed else 'Application environment default',
                                         kind='observed' if observed else 'text', environment_key='environment.'+variable))
            from profile_config import file_rows
            for identity, layer, item in file_rows(self.root, self.selected):
                source = str(Path(layer['root']) / 'profile.json')
                self.rows.append(Row('files.'+identity, item['source'], source, destination,
                                     'Managed file mapping · '+identity, source == destination,
                                     'mapping', dict(item, owner=identity.split(':', 1)[0])))
        from config_refresh import active, read_json
        from files.file_platform import state_root
        try:
            generation = active(state_root())
            self.published = read_json(generation/'preferences.json') if generation else {}
        except (OSError, ValueError): self.published = {}
        self.active_profile = profile_context(self.root)['current']
        self.names = palette_names(self.styles) if not self.defaults and self.selected['current'] == self.active_profile else {}
        from style_catalog import known_keys,constraints as visual_constraints
        from config_keys import style_spelling
        for group in self.styles.values:
            destination = str(self.styles.path(group))
            for key in sorted({style_spelling(group,key) for key in known_keys(group,self.styles)}):
                resolved=self.styles.resolve(group,key)
                value,source=resolved['value'],resolved['source'] or 'Not configured'
                kind = 'boolean' if group == 'colors' and key.rsplit('.', 1)[-1] in ATTRS else 'color' if group == 'colors' else 'text'
                self.rows.append(Row(group+'.'+key, value, source, destination,
                                     'Visual preference · '+group, source == destination, kind, constraints=visual_constraints(group,key), visual_key=group+'.'+key))
        from config_keys import canonical, description, public_value
        self.rows=list({canonical(row.key):replace(row,key=canonical(row.key),value=public_value(row.key,row.value),
                         description=description(row.key)+'; '+row.description) for row in self.rows}.values())
        self.rows.sort(key=lambda row: (CATEGORIES.index(row.group), row.key))
        from config_namespace import Namespace
        self.namespace = Namespace((row.key for row in self.rows),
                                   files=((row.key[6:], row.mapping) for row in self.rows if row.mapping))
        self.check()

    def find(self, key):
        from config_keys import canonical
        key=canonical(self.namespace.owner(key))
        row = next((row for row in self.rows if row.key == key), None)
        return self.describe(row) if row else None

    def describe(self, row):
        key = row.visual_key or row.key
        if 'apps.tmux.' in key:
            from config_list_styles import marker_example
            styles = self.styles
            if self.defaults or self.selected['current'] != self.active_profile:
                styles = styles.without_published_palette()
            example = marker_example(styles, self.controls.values['apps']['tmux'], key)
            if example:
                row = replace(row, marker_example=example)
        if not row.visual_key:
            return row
        from config_refresh import explain
        bindings = explain(row.visual_key, _style=self.styles, _published=self.published,
                           _active=self.active_profile, defaults=self.defaults)['consumers']
        return replace(row, explanation=bindings)

    def app_row(self, row, app):
        group, name = row.style_parts
        name = re.sub(r'^apps\.[^.]+\.', '', name)
        key = group+'.apps.'+app+'.'+name
        existing = self.find(key)
        if existing: return existing
        base = self.find(group+'.'+name)
        return replace(base or row, key=key, local=False)


class Draft:
    """Keep one guarded baseline across input, validation and review."""
    def __init__(self, inventory, row):
        inventory.check()
        self.inventory, self.row = inventory, row
        from config_keys import internal
        group=internal(row.key).split('.',1)[0]
        if row.kind=='native':
            from config_wttr import NativePlan
            self.base=NativePlan(inventory.root,inventory.selected)
        elif row.kind=='pkgs':
            from config_pkgs import NativePlan
            self.base=NativePlan(inventory.root,inventory.selected)
        elif row.kind=='codex':
            from config_codex import NativePlan
            self.base=NativePlan(inventory.root,inventory.selected)
        else:
            self.base = (StylePlan(inventory.root, inventory.selected, group, inventory.defaults)
                         if group in ('colors', 'icons') else ControlPlan(inventory.root,inventory.selected,inventory.defaults)
                         if group in ('formatting','apps') else SettingsPlan(inventory.root,inventory.selected,inventory.defaults)
                         if group=='settings' else Plan(inventory.root, inventory.selected))
        inventory.check()
        self.base.guards.update(inventory.guards)

    def prepare(self, value=None, reset=False):
        plan = copy.deepcopy(self.base)
        name = self.row.key.split('.', 1)[1]
        if isinstance(plan, StylePlan):
            group, name = self.row.style_parts
            plan.edit(name, value, unset=reset)
            styles = Styles(self.inventory.root, self.inventory.selected, defaults=self.inventory.defaults,
                            replacements=plan.replacements)
            proposed = styles.resolve(group, name)['value']
        elif self.row.kind=='native':
            from config_values import lookup,parts
            from wttr.configuration import validate
            plan.edit(self.row.key,value,unset=reset)
            proposed=lookup(validate(copy.deepcopy(plan.data)),parts(self.row.key)[2:])
        elif self.row.kind in ('pkgs','codex'):
            from config_values import lookup,parts
            plan.edit(self.row.key,value,unset=reset)
            proposed=lookup(plan.effective,parts(self.row.key)[2:])
        elif isinstance(plan,ControlPlan):
            from config_keys import internal
            from config_values import Controls, lookup, parts
            plan.edit(self.row.key,value,unset=reset)
            path = parts(internal(self.row.key))
            if self.inventory.defaults and path[:3] != ('apps', 'nvim', 'color_groups'):
                proposed = lookup(plan.data, path)
            else:
                candidate = Controls(self.inventory.root, self.inventory.selected, defaults=self.inventory.defaults,
                                     replacements=plan.replacements)
                proposed = candidate.resolve(self.row.key)['value']
        elif isinstance(plan,SettingsPlan):
            from profile_config import settings as preference_settings
            plan.edit(self.row.key,value,unset=reset)
            resolved=preference_settings(self.inventory.root,self.inventory.selected,defaults=self.inventory.defaults,replacements=plan.replacements)
            proposed=resolved.get(name,{}).get('value',schema().get(name,('',False,''))[1])
        else:
            plan.edit(self.row.key, value, unset=reset)
            plan.finish()
            values = {}
            if self.row.group == 'settings':
                values.update({key: default for key, (_, default, _) in schema().items()})
                values['files.backup'] = False
            for layer in self.inventory.selected['layers'][:-1]: values.update(layer.get(self.row.group, {}))
            values.update(plan.data.get(self.row.group, {}))
            proposed = plan.data.get('alias') if self.row.group == 'profile' else values.get(name)
        from config_keys import public_value
        self.plan, self.proposed, self.reset = plan, public_value(self.row.key, proposed), reset
        return self

    def review(self):
        from config_refresh import preview_save
        from config_keys import internal
        from config_values import activation
        visual = isinstance(self.plan, (StylePlan,ControlPlan))
        key = internal(self.row.key)
        effect = preview_save(self.inventory.root, self.plan) if visual and not self.inventory.no_refresh else None
        ui = Presentation(terminal=True)
        saved = display(self.row.key, self.row.value, ui=ui, names=self.inventory.names)
        proposed = display(self.row.key, self.proposed, ui=ui, names=self.inventory.names)
        if saved == proposed and self.row.value != self.proposed:
            # Distinguish a literal RGB from a reference that follows theme changes.
            raw_saved = display(self.row.key, self.row.value, ui=ui)
            raw_proposed = display(self.row.key, self.proposed, ui=ui)
            if saved != raw_saved:
                saved += ' (' + raw_saved + ')'
            if proposed != raw_proposed:
                proposed += ' (' + raw_proposed + ')'
        return page('Reset override' if self.reset else 'Save configuration', [
            ('Key', public_key(self.row.key)), ('Saved', saved),
            ('After reset' if self.reset else 'Proposed', proposed),
            ('Destination', str(self.plan.path)),
            ('Effect', ('Restore the alert setting default' if self.reset and self.row.kind=='codex' else 'Restore the shipped color group' if self.reset and self.inventory.defaults else 'Remove this profile override' if self.reset else 'Save this value') +
             ('; automatic refresh disabled' if visual and self.inventory.no_refresh else
              '; '+__import__('codex_toast').ACTIVATION if self.row.kind=='codex' else
              '; '+effect['reason'] if key.startswith('apps.yazi.tab_bar.') and effect else
              '; next Fonts invocation or popup' if key.startswith('apps.fonts.') else
              '; '+activation(key)[1] if key.startswith('apps.todo.') else
              '; next dots files list invocation' if key == 'apps.files' or key.startswith('apps.files.') else
              '; next dots config list invocation' if key == 'apps.config.list_view' else
              '; next invocation; no theme refresh' if key in ('apps.cli.tagline','apps.cli.progress','apps.cli.spinner','apps.cli.progress_bar','apps.git.view') or key.startswith(('colors.apps.cli.help.','colors.apps.cli.progress.','icons.progress.bar.','icons.apps.cli.progress.bar.','icons.git.status.','icons.apps.cli.git.status.','colors.apps.pkgs.','colors.theme.','icons.theme.','formatting.apps.theme.')) else
              '; next popup' if key.startswith('apps.menu.popup.') else '; refresh: '+(', '.join(effect['consumers']) or 'no active change') if effect else '')),
            ('Recovery', 'Retained transaction; undo command shown after saving')], ui=ui)

    def save(self):
        self.inventory.check()
        from config_refresh import effective, after_save
        before = effective(self.inventory.root) if isinstance(self.plan, (StylePlan,ControlPlan)) and not self.inventory.no_refresh else None
        result = self.plan.apply('unset' if self.reset else 'set')
        current.cache_clear()
        from config_values import current as controls_current
        controls_current.cache_clear()
        if before is not None: result['refresh'] = after_save(self.inventory.root, before)
        return result


def page(title, details, *, width=80, ui=None):
    stream = io.StringIO()
    out = Presentation(stream, terminal=True)
    out.width = max(1, width)
    if ui: out.color, out.icons = ui.color, ui.icons
    from config_values import value
    out.formatting=value('formatting.apps.menu',{})
    out.detail_indent=out.formatting.get('indent',0)+out.formatting.get('padding',1)
    out.heading(title)
    for label, value in details:
        text = clean(str(preview_paths(value, out)))
        if label in ('Source','Destination','Profile file','Edit destination','Winning source','Target') and isinstance(value, str) and Path(value).is_absolute():
            out.resource_detail(label, value)
        else:
            out.detail(label, text)
    return stream.getvalue()


def details(row, *, width=80, ui=None, names=None):
    ui = ui or Presentation(terminal=True)
    fields = [('Key', public_key(row.key)), ('Saved', display(row.key, row.value, ui=ui, names=names)),
              ('Source', row.source), ('Destination', row.destination), ('Description', row.description)]
    if row.marker_example:
        fields.append(('Window example', row.marker_example))
    if row.inherited_from:
        fields.append(('Inherited from', row.inherited_from))
    from config_values import constraint_details
    fields += constraint_details(preview_paths(row.constraints or {}, ui))
    for binding in row.explanation or []:
        fields += [('Consumer', binding['app'] or 'none'), ('Effective', display(row.key, binding['value'], ui=ui, names=names)),
                   ('Winning source', binding['source'] or 'Not configured'), ('Refresh', binding['refresh'])]
        if 'resolved_color' in binding:fields.append(('Resolved color',binding['resolved_color']))
        if 'fallback' in binding:fields.append(('Fallback',binding['fallback']))
    if row.group in ('settings','environment'):
        override = os.environ.get(row.key.split('.', 1)[1])
        if override is not None and (row.group == 'environment' or override):
            value = '[redacted]' if display(row.key,row.value) == '[redacted]' else display(row.key,override,ui=ui)
            fields.append(('Environment override', value+' (not saved)'))
    if row.mapping:
        fields = [('Key', public_key(row.key)), ('Profile file', row.source), ('Edit destination', row.destination)]
        fields += [(key.title(), row.mapping[key]) for key in ('owner', 'source', 'target', 'targets', 'strategy', 'platforms', 'replaces')
                   if key in row.mapping]
    return page('Config · '+public_key(row.key), fields, width=width, ui=ui)


def preview_transport(path):
    command = ('& $env:DOTS_CONFIG_PYTHON -B $env:DOTS_CONFIG_MENU preview $env:DOTS_CONFIG_PREVIEW {1}'
               if os.name == 'nt' else '"$DOTS_CONFIG_PYTHON" -B "$DOTS_CONFIG_MENU" preview "$DOTS_CONFIG_PREVIEW" {1}')
    return command, '', dict(DOTS_CONFIG_PYTHON=sys.executable, DOTS_CONFIG_MENU=str(Path(__file__).resolve()),
                            DOTS_CONFIG_PREVIEW=str(path))


def select(title, items, context=None, review=None):
    with request_file(dict(schema=1, previews=[review]*len(items))) if review else nullcontext() as path:
        try:
            if review:
                from files.picker import fzf_colors
                from progress import permanent_output
                ui = Presentation(terminal=True)
                columns, lines = context.verify() if context else shutil.get_terminal_size((80,24))
                width, height = max(1, columns-2), max(1, lines-2)
                from menu_popup import dimensions, preferences
                width,height=dimensions(preferences(),(width,height),(columns,lines))
                header='Enter: choose  Esc: cancel\nAlt-P: preview  Alt-J/K: scroll'
                if height < 12: header='Enter: choose  Esc: cancel'
                if height < 9: header=''
                # Leave the complete action list above the preview, accounting
                # for the popup/preview frames, prompt and FZF separators.
                budget=height-len(header.splitlines())-len(items)-7
                with permanent_output(), context.selector_environment() if context else nullcontext(None) as environment:
                    result = RichSelector(backend='fzf').fzf('config·'+title.lower(), [label for _,label in items], False,
                        preview_transport(path), ui.color, ui.icons, picker_colors(fzf_colors(ui)),
                        popup=f'center,{width},{height}' if context else False, height=height,
                        preview_position='down', preview_lines=max(1,budget), preview_wrap=True,
                        popup_resolved=context is not None, info='inline-right',
                        bindings=('start:hide-preview',) if budget<1 else (),
                        environment=environment, navigation={}, header=header)
                return items[result[0]][0]
            selected = choose(Menu('config:'+title, title, tuple(Entry(key, label) for key, label in items)),
                              mode='browse', context=context, navigation={}, compact=not bool(review),
                              prompt='config·'+title.lower(), header='Enter: choose  Esc: back  Ctrl-C: cancel',
                              preview=preview_transport(path) if path else None)
            return selected.id if selected else None
        except SelectionEvent:
            return None


def show(text, *, title, context):
    return select(title, [('back','Back')], context, text)


def in_color_branch(key, branch):
    return (branch in ('colors', 'colors.nvim') and key.startswith('color_groups.nvim.') or
            branch == 'nvim.colors' and key.startswith('nvim.color_groups.'))


def tree_rows(inventory, branch='', search=False, query=''):
    """Show editable endpoints; expand style records only when selected."""
    from config_completion import prefixes
    from config_keys import under
    from config_values import STYLE_FIELDS
    fields=STYLE_FIELDS | set(ATTRS)
    groups={}
    category = branch.partition('.')[0]
    rows = inventory.rows
    if branch == 'apps':
        rows = [row for row in rows if inventory.namespace.locations.get(row.key)]
        rows = [replace(row, key=public_key(row.key)) for row in rows]
        branch = ''
    elif branch and category not in CATEGORIES or not branch and query or '.' in branch:
        rows = [replace(row, key=inventory.namespace.query_key(row.key, branch or query)) for row in rows]
    else:
        rows = [replace(row, key=inventory.namespace.view_key(row.key, category)) for row in rows]
    if category == 'icons':
        rows = [replace(row, display_group=category) if row.owner_group == 'icons' else row for row in rows]
    if category == 'colors':
        rows = [replace(row, display_group='colors') if row.key.startswith('color_groups.nvim.') else row for row in rows]
    if search and not branch:
        unique = {row.key: row for row in rows}
        return [unique[key] for key in sorted(unique)]
    paths = [(row, prefixes(row.key)) for row in rows]
    for row, chain in paths:
        if len(chain)>1 and row.key[len(chain[-2])+1:] in fields and (
                row.owner_group=='colors' or inventory.namespace.owner(row.key).startswith((
                    'colors.', 'apps.nvim.color_groups.', 'apps.nvim.highlights.', 'apps.nvim.highlights[', 'apps.wttr.icon_colors', 'apps.wttr.night_icon_colors'))):
            groups.setdefault(chain[-2],[]).append(row)
    result={}
    for row, chain in paths:
        if branch and not (under(row.key,branch) or in_color_branch(row.key,branch)):
            if branch not in ('icons', 'colors') or row.owner_group != branch or not row.visual_key:
                continue
        key=next((key for key in reversed(chain) if key != branch and (not branch or under(key, branch) or in_color_branch(key,branch)) and key in groups),None) if not search else None
        if key:
            if key in result:continue
            children=groups[key]
            sources={child.source for child in children if child.value is not None}
            destinations={child.destination for child in children}
            result[key]=Row(key,{child.key[len(key)+1:]:child.value for child in children},
                            next(iter(sources)) if len(sources)==1 else 'Multiple sources; inspect fields' if sources else 'Not configured',
                            next(iter(destinations)) if len(destinations)==1 else 'Multiple destinations; inspect fields',
                            'Enter to inspect or edit individual style fields',
                            any(child.local for child in children),kind='branch',display_group=children[0].display_group)
        else:result[row.key]=row
    return [result[key] for key in sorted(result)]


def filter_choices(inventory,category,frame):
    from config_completion import prefixes
    categories=SHARED_CATEGORIES if inventory.defaults else CATEGORIES
    choices=[('category:'+name,'All categories' if name=='all' else name.title()) for name in categories]
    if category!='all':
        prefix=frame.get('filter_prefix') or category
        groups={}
        for row in tree_rows(inventory,category):
            chain=prefixes(row.key)
            if prefix not in chain[:-1]:continue
            child=chain[chain.index(prefix)+1]
            if child!=row.key:groups[child]=groups.get(child,0)+1
        choices += [('filter:'+key,key+' ('+str(count)+')') for key,count in sorted(groups.items())]
        if prefix!=category:choices.append(('filter:'+category,'All '+category))
    choices += [('sort:key','Sort: key A–Z'),('sort:reverse','Sort: key Z–A'),('sort:local','Sort: local overrides first')]
    if category in ('all', 'apps', 'colors'):
        choices += [('highlights:simple','Neovim · shared and custom highlights'),('highlights:all','Neovim · all native highlights')]
    return choices


PREVIEW_PAGE_ROWS = 128


@contextmanager
def preview_request(rows, **options):
    """Keep large catalogs within the private transport limit and read one page per selection."""
    if len(rows) <= PREVIEW_PAGE_ROWS:
        with request_file(dict(schema=1, rows=rows, **options)) as path:
            yield path
        return
    with request_file(dict(schema=1, row_count=len(rows), **options)) as path:
        for start in range(0, len(rows), PREVIEW_PAGE_ROWS):
            page = path.with_name(f'rows-{start // PREVIEW_PAGE_ROWS}.json')
            write_request(page, dict(schema=1, rows=rows[start:start + PREVIEW_PAGE_ROWS]))
        yield path


def pick(inventory, category, frame, context):
    from files.picker import fzf_colors
    from progress import permanent_output
    ui = Presentation(terminal=True)
    columns, lines = context.verify() if context else shutil.get_terminal_size((80, 24))
    width, height = max(1, columns-2), max(1, lines-2)
    from config_values import value
    from row_layout import width as column_width,pad
    from menu_popup import dimensions as popup_dimensions,preferences
    width,height=popup_dimensions(preferences(),(width,height),(columns,lines))
    ui.width=max(1,width-6) if context else max(1,columns-6)
    formatting=value('formatting.apps.menu',{})
    indent=min(formatting.get('indent',0)+formatting.get('padding',1),max(0,ui.width-8))
    gap=min(formatting.get('label_gap',1),max(0,ui.width-indent-8))
    key_width=column_width(formatting.get('label_width',0),ui.width,indent=indent,gap=gap)
    branch=frame.get('branch', '' if category=='all' else category)
    rows=tree_rows(inventory,branch,frame.get('search_all',False),frame.get('query',''))
    from config_keys import under
    if frame.get('filter_prefix'):
        target = frame['filter_prefix']
        rows=[row for row in rows if under(row.key,target) or in_color_branch(row.key,target) or
              target in ('icons','colors') and row.visual_key and row.owner_group == target]
    order=frame.get('sort','key')
    rows.sort(key=lambda row:((not row.local) if order=='local' else False,row.key),reverse=order=='reverse')
    styles = named_styles(ui)
    preferences_for_labels = current() if ui.color else None
    origins = {kind: ui.paint(' · '+kind, styles['muted'], preferences=preferences_for_labels, icon_styles=False)
               for kind in ('local', 'inherited', 'default')}
    labels = []
    snapshots = []
    for row in rows:
        origin = 'local' if row.local else 'inherited' if row.source != 'Built-in default' else 'default'
        # Keep the complete searchable key in FZF, with bounded values and sources.
        multiline = key_width and cells(row.key)>key_width
        key = pad(row.key,key_width,formatting.get('alignment','left')) if key_width and not multiline else row.key
        painted_key = ui.paint(key, styles['blue'], preferences=preferences_for_labels, icon_styles=False)
        prefix = ' '*indent + painted_key + ('\n'+' '*(indent+key_width+gap) if multiline else ' '*gap)
        # Redaction follows the environment owner in both app-first and type-first views.
        owner = row.environment_key or row.key
        labels.append(prefix+fit(display(owner, row.value, ui=ui, names=inventory.names), max(8, ui.width//3))+origins[origin])
        if owner.startswith('environment.'):
            row = replace(row, value=display(owner, row.value))
        record = vars(inventory.describe(row)).copy()
        record.pop('visual_key')
        record.pop('environment_key')
        if record['explanation']:
            fields = ('app', 'value', 'source', 'refresh', 'resolved_color', 'fallback')
            record['explanation'] = [{key: binding[key] for key in fields if key in binding}
                                     for binding in record['explanation']]
        snapshots.append(record)
    notice = '\n'.join(textwrap.wrap(clean(frame.get('notice', '')), max(1,width-4)))
    if not rows: notice = 'No options in this category'+('\n'+notice if notice else '')
    mode = frame.get('mode', 'set')
    navigation = {'esc':'back', 'f1':'help', 'alt-g':'category', 'alt-s':'scope', 'alt-f':'filter', 'alt-a':'search'}
    if mode == 'set': navigation['alt-n'] = 'new'
    with preview_request(snapshots, names=inventory.names, width=max(1,width-4), color=ui.color, icons=ui.icons) as path:
        with permanent_output(), context.selector_environment() if context else nullcontext(None) as environment:
            try:
                result = RichSelector(backend='fzf').fzf('config·'+mode+'·'+inventory.scope+'·'+(frame.get('filter_prefix') or branch or 'all')+('·fields' if frame.get('search_all') else ''), labels, False,
                    preview_transport(path), ui.color, ui.icons, picker_colors(fzf_colors(ui)),
                    popup=f'center,{width},{height}' if context else False, height=height,
                    preview_position='down', preview_lines=max(3, min(8, lines//3)), preview_wrap=True,
                    query=frame.get('query', ''), environment=environment, info='inline-right', hscroll=False, wrap=True,
                    sort=False,
                    header='Enter: open  Alt-F: filter/sort\nAlt-G: category  Alt-A: fields\nAlt-S: scope  '+('Alt-N: env  ' if mode == 'set' else '')+'F1: help'+
                        ('\n'+notice if notice else ''),
                    navigation=frame, navigation_keys=navigation, event_selection=True,
                    focus_index=next((i for i, row in enumerate(rows) if row.key == frame.get('selected')), None))
            except SelectionEvent as event:
                if event.index is not None: frame['selected'] = rows[event.index].key
                raise
    selected = rows[result[0]]
    frame['selected'] = selected.key
    return inventory.describe(selected)


def choice_label(key, value, styles):
    """Keep presets literal on insertion and preview them without loading a provider."""
    label = display(key, value)
    if key == 'apps.wttr.unit_icon':
        from wttr.configuration import UNIT_ICONS
        return label + ' · ' + ' / '.join(UNIT_ICONS[value])
    if key.startswith('apps.tmux.') and key.endswith('.digits'):
        from harness_indicators import WHOLE_NUMERALS, numeral_text
        if value in WHOLE_NUMERALS:
            samples = WHOLE_NUMERALS[value]
            return f'{label} · {" ".join(samples)}  (1–{len(samples)})'
        return label + ' · ' + numeral_text(1234567890, value)
    if styles and key.startswith('apps.tmux.indicators.') and key.endswith('.icon_mode'):
        from harness_indicators import MODES
        def icon(role):
            return styles.icon(role, app='tmux') or '(empty)'
        if value == 'harness':
            from style_catalog import icon_preset_label
            sample = 'Codex · ' + icon_preset_label('harness.codex', icon('harness.codex'))
        elif value == 'thread':
            sample = icon('status.open') + ' named · ' + icon('status.unnamed') + ' unnamed'
        elif value == 'modes':
            sample = ' '.join(icon('editor.' + mode) for mode in MODES)
        elif value == 'suffix':
            role = 'question_suffix' if key.endswith('.question.icon_mode') else 'waiting'
            sample = 'Harness + ' + icon('status.' + role)
        else:
            sample = icon('status.' + ('waiting' if value == 'wait' else value))
        return clean(label + ' · ' + sample)
    return label


def icon_editor(row):
    return row.owner_group == 'icons' or row.key.startswith((
        'apps.nvim.icons.', 'apps.wttr.icons[', 'apps.wttr.icons.',
        'apps.wttr.night_icons[', 'apps.wttr.night_icons.'))


def input_value(row, initial, context, *, root=None, profile=None, styles=None):
    spec = row.constraints or {}
    if icon_editor(row):
        from style_catalog import icon_preset_label
        presets = [(v, icon_preset_label(row.key, v)) for v in spec.get('presets', ())]
        value=select('Icon', presets+[('search','Search Nerd Fonts'),('custom','Literal text (empty hides icon)')],context)
        if value is None:return None
        if value=='search':
            from fonts.browser import select_icon
            return select_icon(context)
        if value!='custom':return value
        return prompt(initial,'Edit '+public_key(row.key),context,back=True)
    if row.kind=='color' or spec.get('type')=='color':
        from config_completion import value_candidates
        from profile_config import checkout
        items=[('custom','Custom color…')]+[(value,value+' · '+resolved) for value,resolved in value_candidates(root or checkout(),public_key(row.key),profile=profile)]
        value=select('Color',items,context)
        if value!='custom':return value
        return prompt(initial,'Edit '+public_key(row.key),context,back=True)
    offered = [*spec.get('choices', []), *spec.get('examples', [])]
    if offered:
        items = [(value if isinstance(value,str) and row.kind not in ('json','native','pkgs','codex') else json.dumps(value), choice_label(row.key,value,styles)) for value in offered]
        if spec.get('syntax'): items.append(('__custom__', 'Custom value…'))
        value = select(public_key(row.key), items, context)
        if value != '__custom__': return value
        return prompt(initial, 'Edit '+public_key(row.key), context, back=True)
    choices = {'bool': [('1','Enabled (1)'), ('0','Disabled (0)')],
               'boolean': [('true','true'), ('false','false')],
               'style': [(value,value) for value in ('auto','always','never')],
               'suggestions': [(value,value) for value in ('deja','autosuggestions','none')]}
    if row.kind in choices:return select(public_key(row.key),choices[row.kind],context)
    return prompt(initial, 'Edit '+public_key(row.key), context, back=True)


def edit(inventory, row, context, *, reset=False):
    draft = Draft(inventory, row)
    # Never send a hidden legacy literal to a text editor or preview transport.
    spec = row.constraints or {}
    literal = row.kind == 'native' and spec.get('type') == 'string' and not spec.get('choices')
    initial = json.dumps(row.value,ensure_ascii=False) if not literal and row.kind in ('json','native','pkgs','codex') else str(row.value) if row.value is not None else ''
    if display(row.key, row.value) == '[redacted]': initial = ''
    while True:
        try:
            if display(row.key, initial) == '[redacted]': initial = ''
            value = None if reset else input_value(row, initial, context,root=inventory.root,profile=None if inventory.defaults else inventory.scope,styles=inventory.styles)
            if not reset and value is None: return ''
            initial = value
            draft.prepare(json.dumps(value) if literal and not reset else value, reset)
        except SelectionEvent:
            return ''
        except ValueError as error:
            inventory.check()
            show(page('Invalid value', [('Reason', str(error)), ('Action', 'Edit again or Escape to cancel')]),
                      title='config·invalid', context=context)
            if reset: return ''
            continue
        if select('Review change', [('cancel','Cancel'), ('save','Save')], context, draft.review()) != 'save': return ''
        result = draft.save()
        notice = ('Saved · undo: dots files undo '+result['id']) if result.get('id') else 'Unchanged'
        if result.get('refresh'): notice += ' · visuals: '+result['refresh']['status']
        return notice


def file_action(root, scope, row, action, context, new_id=None):
    active = profile_context(root)
    if not active['layers'] or scope != active['layers'][-1]['id']:
        if action != 'mapping' or scope == 'defaults':
            raise ValueError('Select the active profile to browse files or rename IDs')
        route = ('files','edit',row.key[len('files.'):], '--profile', scope)
        return run_action(dots_argv(route, root=root), kind='terminal', context=context, title='Config files')
    routes = {'mapping': ('files','edit',row.key[len('files.'):]), 'browse': ('files','browse'),
              'rename': ('files','edit',row.key[len('files.'):], '--id', new_id)}
    return run_action(dots_argv(routes[action], root=root), kind='terminal', context=context, title='Config files')


def actions(inventory, row, context):
    while True:
        items = [('details','Details')]
        if row.kind == 'observed':
            pass
        elif row.mapping:
            items.append(('mapping','Edit mapping with dots files'))
            active = profile_context(inventory.root)
            if active['layers'] and inventory.scope == active['layers'][-1]['id']:
                items += [('rename','Rename ID'), ('browse','Browse managed files')]
        else:
            from style_catalog import supported
            if row.owner_group not in ('icons','colors') or supported(*row.style_parts):
                items.insert(0, ('edit','Edit value'))
            if row.local and (not inventory.defaults or row.key.startswith('apps.nvim.color_groups.')):
                items.insert(1, ('reset','Reset override'))
            if row.owner_group in ('icons','colors') and not row.key.startswith(('colors.apps.theme.','icons.apps.theme.','colors.apps.todo.','colors.apps.fonts.','colors.apps.wiki.','colors.apps.menu.')):
                items.append(('app','Application override'))
        action = select(public_key(row.key), items, context)
        if action is None: return ''
        if action == 'details':
            show(details(row, names=inventory.names), title='Details', context=context)
        elif action in ('mapping','browse','rename'):
            new_id = None
            if action == 'rename':
                try: new_id = prompt(row.mapping['id'], 'New file ID', context, back=True)
                except SelectionEvent: continue
                if new_id is None: continue
                inventory.check()
            code = file_action(inventory.root, inventory.scope, row, action, context, new_id)
            return 'File workflow finished'+(' · status '+str(code) if code else '')
        elif action == 'app':
            group, role = row.style_parts
            role = re.sub(r'^apps\.[^.]+\.', '', role)
            app = select('Application', [(name,name) for name in APPS if supported(group, 'apps.'+name+'.'+role)], context)
            if app: return actions(inventory, inventory.app_row(row, app), context)
        else:
            return edit(inventory, row, context, reset=action == 'reset')


def browser_available(context):
    if not rich_fzf_available(): return False
    if context:
        result = subprocess.run(['fzf','--help'], capture_output=True, timeout=5)
        return result.returncode == 0 and b'--popup' in result.stdout
    return True


def browse(root, selected, args):
    try:
        return _browse(root, selected, args)
    except SelectionEnded as ended:
        return ended.status
    except (KeyboardInterrupt, EOFError):
        return 130


def _browse(root, selected, args):
    # Called only after JSON/help/noninteractive dispatch has been resolved.
    context = (TmuxContext.capture(client=args.client) if args.client else
               TmuxContext.from_environment() if os.environ.get('TMUX') or os.environ.get('DOTS_MENU_CONTEXT') else None)
    if not terminal() and context is None: raise ValueError('config browsing requires a terminal')
    if not browser_available(context):
        if args.action == 'set' and getattr(args,'key',None) is not None:
            raise ValueError('interactive config editing requires FZF/popup support; supply an explicit value')
        from config_cli import main
        ui = Presentation(sys.stderr)
        ui.detail('Config', 'FZF or popup support unavailable; listing configuration')
        return main(['list', '--highlights', getattr(args, 'highlights', 'simple'),
                     *(['--defaults'] if args.defaults else ['--profile', selected['layers'][-1]['id']])])
    scope = 'defaults' if args.defaults else selected['layers'][-1]['id']
    no_refresh = getattr(args,'no_refresh',False)
    if args.action == 'set' and getattr(args,'key',None) is not None:
        inventory = Inventory(root,scope,no_refresh=no_refresh)
        key = 'settings.'+args.key if args.key.startswith('DOTS_') else args.key
        row = inventory.find(key)
        if row is None and not inventory.defaults and re.fullmatch(r'environment\.[A-Z][A-Z0-9_]*',key):
            row = Row(key,None,'Not set',str(Path(selected['layers'][-1]['root'])/'profile.json'),'Literal environment declaration')
        if row is None: raise ValueError('unknown or noneditable configuration key: '+args.key)
        if row.kind == 'observed': raise ValueError('runtime environment inspection is read-only')
        if row.mapping: return file_action(root,scope,row,'mapping',context)
        if row.owner_group in ('icons','colors'):
            from style_catalog import supported
            if not supported(*row.style_parts): raise ValueError('unsupported visual consumer or field: '+key)
        notice = edit(inventory,row,context)
        if notice:
            ui=Presentation();ui.heading('Dots config');ui.detail('Result',notice)
        return 0
    mode = args.action if args.action in ('get','set') else None
    highlights = getattr(args, 'highlights', 'simple')
    category, frames, branch = None, {}, None
    while True:
        if mode is None:
            mode = select('Config', [('list','List'), ('get','Get'), ('set','Set'), ('import','Import appearance'), ('refresh','Refresh active visuals')], context)
            if mode is None: return 0
            if mode == 'import':
                from config_transfer import TransferPlan,review
                source=select('Import from profile',([('defaults','Shared defaults')] if scope!='defaults' else [])+[(r['id'],r['id']) for r in available(root, named=True) if r['id']!=scope],context)
                if source:
                    target=profile_context(root,None if scope=='defaults' else scope)
                    plan=TransferPlan(root,target,source=source,defaults=scope=='defaults')
                    if review(plan,context):plan.apply()
                mode=None
                continue
            if mode == 'refresh':
                from config_refresh import refresh
                review = page('Refresh active visuals', [('Effect', 'Publish current visual preferences and notify verified consumers'), ('Theme', 'Preserve current palette and identity')])
                if select('Review refresh', [('cancel','Cancel'),('apply','Refresh')], context, review) == 'apply':
                    result = refresh(root)
                    show(page('Visual refresh', [('Result', result['status']), ('Retry', 'dots config refresh')]), title='Refresh', context=context)
                mode = None
                continue
            category = 'all' if mode == 'list' else None
            branch=None
        if category is None:
            categories = SHARED_CATEGORIES if scope == 'defaults' else CATEGORIES
            category = select('Category', [(name,name.title()) for name in categories], context)
            if category is None:
                mode = None
                continue
        if branch is None:branch='' if category=='all' else category
        frame = frames.setdefault((mode, scope, category,branch), dict(query=args.query or '', mode=mode,branch=branch,search_all=bool(args.query)))
        try:
            inventory = Inventory(root, scope, no_refresh=no_refresh, highlights=highlights)
            try:
                row = pick(inventory, category, frame, context)
                if row.kind=='branch':
                    branch=row.key
                    continue
                # Refresh before opening actions; review always uses a guarded snapshot.
                inventory = Inventory(root, scope, no_refresh=no_refresh, highlights=highlights)
                row = inventory.find(row.key)
                if row and mode == 'set': frame['notice'] = actions(inventory, row, context)
                elif row: show(details(row, names=inventory.names), title='Details', context=context)
                else: frame['notice'] = 'Option changed; list refreshed'
            except SelectionEvent as event:
                if event.action == 'back':
                    if frame.get('search_all'):
                        frame['search_all']=False;frame['query']=''
                    elif branch and branch!=category:
                        branch='' if category=='all' else category
                    else:
                        if mode == 'list':mode=None
                        category=None;branch=None
                elif event.action=='search':
                    frame['search_all']=not frame.get('search_all',False);frame['query']=''
                elif event.action=='filter':
                    chosen=select('Filter / sort',filter_choices(inventory,category,frame),context)
                    if chosen:
                        action,_,choice=chosen.partition(':')
                        if action=='category':category=choice
                        if action=='highlights':highlights=choice
                        branch='' if category=='all' else category
                        target=frames.setdefault((mode,scope,category,branch),dict(query='',mode=mode,branch=branch))
                        if action=='category':target['filter_prefix']=None
                        elif action=='filter':target['filter_prefix']=None if choice==category else choice
                        elif action=='sort':target['sort']=choice
                if event.action == 'help': show(HELP, title='Help', context=context)
                elif event.action == 'category':
                    categories = SHARED_CATEGORIES if scope == 'defaults' else CATEGORIES
                    category = select('Category', [(name,name.title()) for name in categories], context) or category
                    branch=None
                elif event.action == 'scope':
                    choices = [(item['id'],item['id']) for item in available(root, named=True)] + [('defaults','Shared defaults')]
                    scope = select('Scope', choices, context) or scope
                    if scope == 'defaults' and category not in ('all','colors','icons','formatting','apps'): category = 'all'
                elif event.action == 'new' and mode == 'set':
                    if inventory.defaults:
                        frame['notice'] = 'Select a profile to add an environment declaration'
                        continue
                    try:
                        name = prompt('', 'Environment name (UPPER_CASE)', context, back=True)
                    except SelectionEvent:
                        continue
                    if not re.fullmatch('[A-Z][A-Z0-9_]*', name): raise ValueError('Use an uppercase environment variable name')
                    row = inventory.find('environment.'+name) or Row('environment.'+name, None, 'Not set',
                        str(Path(inventory.selected['layers'][-1]['root'])/'profile.json'), 'Literal environment declaration')
                    frame['notice'] = edit(inventory, row, context)
                    frame['selected'] = row.key
        except (ValueError, OSError) as error:
            review = page('Config', [('Error', str(error)), ('Action', 'Reload and review again, or Escape to close')])
            if select('Error', [('reload','Reload')], context, review) is None: return 0
            frame['notice'] = 'Configuration reloaded; review again before saving'
        except SelectionEnded as ended:
            return ended.status
        except (KeyboardInterrupt, EOFError):
            return 130


def preview(path, token):
    path = Path(path)
    data = read_request(path)
    if not token.isdecimal(): raise ValueError('invalid preview selection')
    index = int(token)
    if 'row_count' in data:
        if not 0 <= index < data['row_count']: raise ValueError('invalid preview selection')
        page, index = divmod(index, PREVIEW_PAGE_ROWS)
        data['rows'] = read_request(path.with_name(f'rows-{page}.json'))['rows']
    rows = data.get('rows', data.get('previews', []))
    if not 0 <= index < len(rows): raise ValueError('invalid preview selection')
    if 'rows' in data:
        ui = Presentation(terminal=True)
        ui.color, ui.icons = data['color'], data['icons']
        print(details(Row(**rows[index]), width=data['width'], ui=ui, names=data.get('names')), end='')
    else:
        print(rows[index], end='')


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == 'preview': preview(sys.argv[2], sys.argv[3])
    else: raise SystemExit(2)
