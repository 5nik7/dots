"""Human Config listing; structured/scalar and redirected reports stay separate."""
import copy
import json
import re
from dataclasses import dataclass
from typing import Optional

from config_list_colors import ListColors
from resources import cells
from style_config import ATTRS


TMUX_CODEX_ICONS = frozenset('status.' + state for state in
    ('open', 'unnamed', 'working', 'thinking', 'plan', 'plan_idle', 'waiting', 'question', 'question_suffix', 'plan_ready', 'check', 'edit'))


ENV_REFERENCE = re.compile(
    r'\$(?:\{(?:[A-Za-z_][A-Za-z0-9_]*|APP_CONFIG:[a-z][a-z0-9-]*)\}|[A-Za-z_][A-Za-z0-9_]*)'
)


@dataclass(frozen=True)
class Glyph:
    text: str
    code: str
    annotation: str


@dataclass(frozen=True)
class StyleRecord:
    text: str
    code: str
    children: dict
    annotation: str = ''


@dataclass(frozen=True)
class FileMapping:
    source: str
    target: Optional[str]


@dataclass(frozen=True)
class AnnotatedValue:
    value: object
    annotation: str
    text_override: Optional[str] = None
    item_codes: tuple = ()

    @property
    def text(self):
        return scalar(self.value) if self.text_override is None else self.text_override


def scalar(value):
    if value is True:return 'yes'
    if value is False:return 'no'
    if value is None:return 'not set'
    if value=='':return '(empty)'
    if isinstance(value,(list,dict)):return json.dumps(value,ensure_ascii=False)
    return str(value)


def sample_spans(ui, value, colors):
    if isinstance(value, FileMapping):
        path = colors.codes['path'] if colors else None
        muted = colors.codes['null'] if colors else None
        spans = [(value.source + ' ', path), ('→', muted),
                 (' ' + (value.target or 'unmapped'), path if value.target else muted)]
    elif isinstance(value, (Glyph, StyleRecord)):
        spans = [(value.text or '(empty)', value.code)]
    else:
        annotated = isinstance(value, AnnotatedValue)
        raw = value.value if annotated else value
        text = value.text if annotated else scalar(raw)
        spans = list(colors.spans(raw, text, value.item_codes if annotated else ())) if colors else [(text, None)]
    if isinstance(value, (Glyph, StyleRecord, AnnotatedValue)) and value.annotation:
        spans.append(('  ' + ui.path(value.annotation), '90'))
    if not colors or all('$' not in text for text, _ in spans):
        return spans
    accent = colors.codes['reference']
    highlighted = []
    for text, code in spans:
        start = 0
        for match in ENV_REFERENCE.finditer(text):
            if start < match.start():
                highlighted.append((text[start:match.start()], code))
            highlighted.append((match.group(), accent))
            start = match.end()
        if start < len(text):
            highlighted.append((text[start:], code))
    return highlighted


def style_label(value, names=None):
    if not isinstance(value,dict):return 'default' if value is None or value=='' else str(value)
    parts=[]
    for key,item in value.items():
        if names and key in ('fg', 'bg', 'sp') and isinstance(item, str):
            item = names.get(item.lower(), item)
        parts.append(key if item is True else key+':false' if item is False else key+':'+('null' if item is None else str(item)))
    return ','.join(parts) or 'default'


def compact_styles(values, styles, path=(), *, resolver=None):
    from config_list_styles import ListStyleResolver
    from style_catalog import split
    if resolver is None:
        from config_fallbacks import Fallbacks
        resolver = ListStyleResolver(styles, Fallbacks(styles, {}))
    result={}
    for key,value in values.items():
        if not isinstance(value,dict):result[key]=value;continue
        fields={name:value[name] for name in ('fg','bg','sp',*ATTRS) if name in value and not isinstance(value[name],dict)}
        children=compact_styles({name:item for name,item in value.items() if name not in fields}, styles,
                                (*path,key), resolver=resolver)
        if fields:
            app, role = split('.'.join((*path,key)))
            result[key] = resolver.record(role, fields, children, app=app)
        else:result[key]=children
    return result


def icon_sample(styles,key,glyph,tmux_options=None,*,published=None,menu_formatting=None,weather=None):
    from config_namespace import public_key
    from style_catalog import icon_preset_label, split, supported
    from config_icon_samples import menu_entry
    app,role=split(key)
    app=app or 'cli'
    if app=='cli' and role=='navigation.codex':role='applications.codex'
    roles=['ui.foreground','icons.'+role];state=''
    doc={'fg':'foreground'}
    entry=menu_entry(role) if app=='cli' else None
    native=published.effective(role) if published and app=='cli' and not entry else None
    if native:
        return Glyph(glyph, native.code, native.annotation)
    if app=='cli' and (role.startswith('menu.') or entry):
        # Match menus.entry_spans: the shared menu icon style, then a
        # role-specific override. ui.foreground is not this consumer's color.
        roles=['menu.icon']+(['icons.'+role] if not entry or entry[1] else [])
        doc={}
        if entry:state='menu'
    elif app=='cli' and role in ('status.error','status.success','status.warning','status.info'):
        roles=[role if role!='status.info' else 'ui.label','icons.'+role]
        state='file status' if role=='status.info' else ''
    elif app=='cli' and role=='navigation.project':
        roles=['ui.accent','icons.'+role];doc['bold']=True;state='session browser, noncurrent project'
    elif app=='cli' and role.startswith('weather.') and role.split('.')[1] in ('humidity','precip','sunrise','sunset'):
        name=role.split('.')[1]
        configured=(weather or {}).get('icon_colors',{})
        rows=weather_icons({'icons':{name:glyph},'icon_colors':configured},styles)
        sample=rows[0][1][name]
        annotation='wttr.colors.icon_colors.'+name if name in configured else sample.annotation
        return Glyph(glyph,sample.code,annotation+' (wttr fallback glyph)')
    elif app=='tmux' or app=='cli' and role in ('status.working','status.waiting','git.stashed','navigation.separator'):
        app='tmux'
        # These glyphs have component styles, rather than colors.icons.*. Use
        # the declared clock/battery state and an explicit active-state sample
        # for session/window glyphs; no live tmux or provider reads are needed.
        if role.startswith('clock.'):
            state=role.split('.')[1]
            roles=['ui.foreground',*(['daylight.'+state] if state in ('day','night') else []),'clock.icon']
            doc['bold']=True;state=''
        elif role.startswith('battery.'):
            roles=['ui.foreground',role,'battery.icon',role+'.icon']
        elif role=='codex_usage':
            roles=['codex_usage']
            if not styles.style('codex_usage',app='tmux').get('fg'):
                roles.append('codex_usage.good')
            roles.append('codex_usage.icon')
            doc['bold']=True;state='good quota'
        elif role=='window.default':
            roles=['ui.foreground','window.active','window.icon','window.active.icon'];state='active'
        elif role=='session.default' or role.startswith('hosts.') or role=='git.repository':
            roles=['ui.foreground','session','session.active'];state='active'
            if (tmux_options or {}).get('session',{}).get('repository_color'):
                roles+=['session.repository']
                if role.startswith('hosts.'):roles.append(role)
            roles+=['session.icon','session.active.icon']
        elif role in ('agents.subagents', 'agents.compactions'):
            roles=['ui.foreground',role]
            state='agent footer'
        elif role.startswith('harness.'):
            from config_list_styles import tmux_indicator_roles
            if glyph == 'slice' and supported('icons', key):
                glyph = icon_preset_label(role, glyph)
            roles=['ui.foreground',*tmux_indicator_roles('open',harness=role.split('.')[1])]
            state='harness preset, current window'
        elif role.startswith('editor.') or role == 'status.edit':
            from config_list_styles import tmux_indicator_roles
            mode = 'normal' if role == 'status.edit' else role.split('.')[1]
            roles = ['ui.foreground', *tmux_indicator_roles('open'), 'indicators.editor.' + mode]
            state = 'Codex editor, ' + mode
        elif role == 'status.check':
            from config_list_styles import tmux_indicator_roles
            roles = ['ui.foreground', *tmux_indicator_roles('finished')]
            doc.update(fg='bright_green',bold=True)
            state = 'finished'
        elif role in TMUX_CODEX_ICONS:
            from config_list_styles import tmux_indicator_roles
            name = {'status.question_suffix':'question', 'status.unnamed':'open'}.get(role, role.split('.')[1])
            roles=['ui.foreground',*tmux_indicator_roles(name)]
            if role in ('status.working','status.thinking','status.plan','status.plan_ready'):
                doc['bold']=True
            state='current window' if name=='open' else 'tmux indicator'
        elif role=='git.stashed':
            return Glyph(glyph,'0;'+styles.sgr_fields({'fg':'cyan'}),'cyan (Gitmux stash)')
        elif role=='navigation.separator':
            # The template consumes the two color tokens only.
            fields=styles.style('ui.separator',{'fg':'background','bg':'darker_background'},app='tmux')
            colors={field:fields[field] for field in ('fg','bg')}
            sources=[]
            for field in colors:
                declarations=styles.resolve('colors','ui.separator.'+field,'tmux')['declarations']
                sources.append(public_key(declarations[-1]['key'],type_first=True) if declarations else colors[field])
            code='0;'+styles.sgr_fields(colors) if glyph else ''
            return Glyph(glyph,code,', '.join(sources)+' (tmux status separator)')
    sources={}
    for name in roles:
        doc=styles.style(name,doc,app=app)
        for field in ('fg','bg'):
            resolved=styles.resolve('colors',name+'.'+field,app)
            if name!='ui.foreground' and resolved['declarations']:
                if doc.get(field) is None:sources.pop(field,None)
                else:sources[field]=public_key(resolved['declarations'][-1]['key'], type_first=True)
    if entry:
        overrides=(menu_formatting or {}).get('entries',{}).get(entry[0],{}).get('icon',{})
        for field,value in overrides.items():
            if value is None:continue
            doc[field]=value
            if field in ('fg','bg'):
                sources[field]='colors.menu.entries['+json.dumps(entry[0])+'].icon.'+field
    annotation=', '.join(sources.values())
    if state:annotation+=(' ' if annotation else '')+'('+state+')'
    return Glyph(glyph,'0;'+styles.sgr_fields({key:value for key,value in doc.items() if value is not None}),
                 annotation)


def listed_icon(styles, key, glyph, tmux_options=None, **kwargs):
    sample = icon_sample(styles, key, glyph, tmux_options, **kwargs)
    if key.startswith('apps.tmux.') and (key.removeprefix('apps.tmux.') in TMUX_CODEX_ICONS
                                         or key.startswith('apps.tmux.harness.')):
        resolved = styles.resolve('icons', key)
        if resolved['declarations']:
            source = resolved['declarations'][-1]['key']
            from config_namespace import public_key
            origin = ('inherited from ' if source != 'icons.' + key else '') + public_key(source, type_first=True)
            annotation = [sample.annotation, origin]
            if tmux_options:
                from config_list_styles import marker_example
                example = marker_example(styles, tmux_options, key, configured=glyph)
                if example:
                    annotation.append('window example ' + example)
            return Glyph(sample.text, sample.code, ' · '.join(filter(None, annotation)))
    return sample


def icon_tree(values,styles,path=(),tmux_options=None,**kwargs):
    result={}
    for key,value in values.items():
        name='.'.join((*path,key))
        if isinstance(value,dict):result[key]=icon_tree(value,styles,(*path,key),tmux_options,**kwargs)
        else:result[key]=listed_icon(styles,name,value,tmux_options,**kwargs)
    return result


def weather_icons(weather,styles):
    from config_namespace import public_key
    from config_values import name
    from wttr.styling import Colors,DETAIL_COLORS
    native=Colors();native.palette=styles.palette
    result=[]
    for group,color_group,label in (('icons','icon_colors','wttr'),('night_icons','night_icon_colors','wttr night')):
        rows={}
        for key,glyph in weather.get(group,{}).items():
            source=None;code=None
            if key in weather.get(color_group,{}):shade=weather[color_group][key]
            elif key in DETAIL_COLORS and group=='icons':
                if key in ('sunrise','sunset'):
                    resolved=styles.resolve('colors','daylight.'+key+'.fg','wttr')
                    if resolved['declarations']:
                        source=public_key(resolved['declarations'][-1]['key'], type_first=True)
                        shade=styles.style('daylight.'+key,app='wttr')['fg']
                        code=styles.sgr_fields({'fg':shade})
                    else:shade=DETAIL_COLORS[key]
                else:shade=DETAIL_COLORS[key]
            else:
                target=key if key in weather.get('icon_colors',{}) else 'unknown'
                shade=weather.get('icon_colors',{}).get(target,'default')
                if target in weather.get('icon_colors',{}):source=name(('wttr','colors','icon_colors',target))
            rows[key]=Glyph(glyph,'0;'+(code or native.sgr(shade) or '39'),source or style_label(shade))
        if rows:result.append((label,rows))
    return result


def tree(ui,values,depth=0,colors=None):
    """Indent structural children; align siblings without flattening their keys."""
    if ui.color and colors is None:
        from style_config import current
        colors = ListColors(current())
    indent=ui.detail_indent+2*depth
    labels=[str(key) for key,value in values.items() if not isinstance(value,dict)]
    from row_layout import width
    configured=width(ui.formatting.get('label_width',0),ui.width,indent=indent,gap=ui.formatting.get('label_gap',1))
    label_width=max([0,*[cells(label)+2 for label in labels]]) if ui._config_tree_auto_columns else configured
    for key,value in values.items():
        label='‒ '+str(key)
        if isinstance(value,dict):
            ui.detail_spans(label,[],indent=indent,label_width=0)
            if value:tree(ui,value,depth+1,colors)
            else:ui.detail_spans('‒', [('No configured values','90')],indent=indent+2,label_width=0)
        else:
            ui.detail_spans(label,sample_spans(ui,value,colors),indent=indent,label_width=label_width)
            if isinstance(value,StyleRecord) and value.children:tree(ui,value.children,depth+1,colors)


@dataclass
class TreeGroup:
    # Ordered pairs also keep mappings with the same ID under separate owners.
    rows: list


def file_fields(rows):
    return [(row['id'], FileMapping(row['source'], row.get('target'))) for row in rows]


def classic_file_rows(ui, fields, colors):
    for key, value in fields:
        if ui.human:
            ui.detail_spans(key, sample_spans(ui, value, colors))
        else:
            ui.detail(key, f"{value.source} → {value.target or 'unmapped'}")


class ConfigTree:
    def __init__(self, ui, result, profile):
        from git_output import GitView
        self.ui = ui
        self.frame = GitView(ui, 'default')
        fields = [('Profile', profile)]
        if 'app' in result:
            fields.insert(0, ('Application', [(result['app'], None)]))
        path = result.get('path')
        if path:
            source = ui.path(path)
            spans = ui.resource_spans(path, source) if ui.color or ui.icons else [(source, None)]
            fields.append(('Source', spans))
        ui.heading('Dots config')
        self.frame.fields_box_spans(fields, gutter=self.frame.vertical)

    def rows(self, entries, ancestors='', *, colors=None, top=False, empty='No configured values', work=None):
        from row_layout import width
        ui, frame = self.ui, self.frame
        # Retain the nearest open ancestry when deep keys exceed the pane.
        levels = max(1, (ui.width - 18) // 2)
        limit = 2 * levels
        if len(ancestors) > limit:
            ancestors = '… ' + ancestors[-limit:][2:]
        if not entries:
            ui._spans([(empty, '90')], [(ancestors + frame.end + ' ', frame.guide)],
                      continuation_prefix=[(ancestors + '  ', frame.guide)])
            return
        indent = cells(ancestors) + 2
        gap = ui.formatting.get('label_gap', 1)
        configured = width(ui.formatting.get('label_width', 0), ui.width, indent=indent, gap=gap)
        label_width = configured
        if ui._config_tree_auto_columns:
            label_width = max((cells(ui.clean(key)) for key, value in entries
                               if not isinstance(value, (dict, TreeGroup))), default=0)
        for index, (key, value) in enumerate(entries):
            if work is not None:
                work.update('Format ' + key.lower(), index, len(entries))
            last = index == len(entries) - 1
            first = ancestors + (frame.end if last else frame.fork) + ' '
            continuation = '  ' if last else frame.vertical + ' '
            following = ancestors + continuation
            children = None
            if isinstance(value, (dict, TreeGroup)):
                children = list(value.items()) if isinstance(value, dict) else value.rows
                ui._spans([(str(key), '1;96' if top else '94')], [(first, frame.guide)],
                          continuation_prefix=[(following, frame.guide)])
            else:
                ui.detail_spans(str(key), sample_spans(ui, value, colors), indent=0, label_width=label_width,
                                guides=([(first, frame.guide)], [(following, frame.guide)]))
                if isinstance(value, StyleRecord) and value.children:
                    children = list(value.children.items())
            if children is not None:
                self.rows(children, ancestors + continuation, colors=colors)


def profile_spans(ui, name, alias, *, label_color=False):
    from git_output import foreground_only
    from style_config import code as style_code

    def bold_foreground(code):
        return '0;1;' + foreground_only(style_code(code)) if ui.color else None

    spans = [(name, bold_foreground('94') if label_color else '1')]
    if alias:
        spans.extend([(' ', None), ('(' + alias + ')', bold_foreground('95'))])
    return spans


def listing(ui,result,*,view='tree',profile_alias=None,work=None):
    # Samples are keyed by configuration identity, not glyph identity: the same
    # glyph may occur in multiple roles with different colors. Suppress only the
    # shared renderer's automatic glyph substitution for this report.
    missing=object();previous=getattr(ui,'_icon_paints',missing)
    ui._icon_paints={}
    try:
        if 'app' not in result:
            profile_alias = profile_alias or result['config'].get('profile', {}).get('alias')
        profile = profile_spans(ui, result['profile'], profile_alias,
                                label_color=view == 'classic' and 'app' not in result)
        box = ConfigTree(ui, result, profile) if view == 'tree' else None
        if 'app' in result:
            app_listing(ui, result, box, profile, work)
        else:
            _listing(ui,result,box,profile,work)
    finally:
        if previous is missing:del ui._icon_paints
        else:ui._icon_paints=previous


def listing_styles(root, profile):
    from profile_config import context
    from style_config import Styles
    active = context(root)
    defaults = profile == 'defaults'
    selected = active if defaults or profile == active['current'] else context(root, profile)
    palette = {} if defaults or selected['layers'] != active['layers'] else None
    return Styles(root, selected, defaults=defaults, palette=palette)


def app_listing(ui, result, box, profile, work):
    """Render the app projection without materializing a second global report."""
    app = result['app']
    if not box:
        ui.heading('Dots config')
        ui.detail('Application', app)
        if ui.human:
            ui.detail_spans('Profile', profile)
        else:
            ui.detail('Profile', result['profile'])
        ui.resource_detail('‒', result['path'], label_width=1)
    groups = result['config']
    if not groups:
        if box:
            box.rows([], empty='No matching app fields')
        else:
            ui.detail('Fields', 'No matching app fields')
        return
    colors = None
    if ui.human or box:
        from config_values import Controls
        from profile_config import checkout
        from config_fallbacks import Fallbacks
        from config_list_styles import ListStyleResolver
        root = checkout()
        styles = listing_styles(root, result['profile'])
        colors = ListColors(styles) if ui.color else None
        controls = Controls(root, styles.selected, defaults=styles.defaults)
        list_columns(ui, controls)
        menu = controls.values.get('formatting', {}).get('apps', {}).get('menu', {})
        fallbacks = Fallbacks(styles, controls.catalog_values() if app == 'nvim' else controls.values)
        resolver = ListStyleResolver(styles, fallbacks, menu)
        groups = dict(groups)
        if 'icon' in groups:
            groups['icon'] = icon_sample(styles, 'applications.' + app, groups['icon'], menu_formatting=menu)
        for kind in ('colors', 'color_groups', 'icons'):
            if kind in groups:
                groups[kind] = app_visual(styles, fallbacks, app, kind, groups[kind], menu, resolver=resolver)
        if 'settings' in groups:
            groups['settings'] = fallbacks.tree(groups['settings'], ('apps', app))
        if 'formatting' in groups:
            groups['formatting'] = fallbacks.tree(groups['formatting'], ('formatting', 'apps', app))
    else:
        ui._config_tree_auto_columns = True
    if box:
        box.rows([(kind, TreeGroup(file_fields(value)) if kind == 'files' else value)
                  for kind, value in groups.items()], colors=colors, top=True, work=work)
        return
    for index, (kind, value) in enumerate(groups.items()):
        if work is not None:
            work.update('Format ' + kind, index, len(groups))
        if kind == 'files':
            ui.emit()
            ui.heading('Files')
            classic_file_rows(ui, file_fields(value), colors)
        else:
            tree(ui, {kind: value}, colors=colors)


def app_visual(styles, fallbacks, app, kind, values, menu, *, resolver, weather=None):
    """Use each field's actual visual or native owner, keeping literal map keys."""
    from config_keys import internal
    from config_namespace import direct_owner
    from config_values import name, parts
    from style_catalog import ATTRIBUTES, split

    def owner(path):
        key = name((kind, app, *path)) if kind == 'colors' else name(('apps', app, kind, *path))
        return internal(direct_owner(key) or key)

    def sample(path, value):
        if not isinstance(value, dict):
            key = owner(path)
            if key.startswith('icons.') and value is not None:
                renderer, role = split(key[6:])
                published = resolver.published if renderer in (None, 'cli') and role.startswith(('files.', 'git.', 'hosts.')) else None
                return listed_icon(styles, key[6:], value, tmux_options=fallbacks.config.get('apps', {}).get('tmux'),
                                   menu_formatting=menu, published=published)
            return fallbacks.leaf(parts(key), value)
        fields = {}
        children = {}
        for field, item in value.items():
            if kind in ('colors', 'color_groups') and field in ('fg', 'bg', 'sp', *ATTRIBUTES) and not isinstance(item, dict) and not (
                    app == 'fzf' and not path):
                fields[field] = item
            else:
                children[field] = sample((*path, field), item)
        if not fields:
            return children
        first = next(iter(fields))
        physical = owner((*path, first))
        visible = {field: val for field, val in fields.items() if val is not None}
        if physical.startswith('colors.'):
            embedded, role = split(physical[7:].rsplit('.', 1)[0])
            return resolver.record(role, fields, children, app=embedded)
        if physical.startswith('formatting.apps.menu.entries'):
            entry, part = path[-2:]
            effective = styles.style('menu.' + part, app='cli')
            if part == 'icon':
                from config_icon_samples import menu_icon_roles
                role = menu_icon_roles().get(entry)
                if role:
                    effective.update(styles.style('icons.' + role, app='cli'))
            visible = {**effective, **visible}
        if app == 'wttr':
            from wttr.styling import Colors
            native = Colors()
            native.palette = styles.palette
            code = native.sgr(visible) if visible else ''
        else:
            code = styles.sgr_fields(visible)
        label = 'caller color' if app == 'menu' else 'runtime color'
        if visible:
            label = style_label(visible, fallbacks.names)
        return StyleRecord(label, '0;' + (code or '39'), children)

    if app == 'wttr' and kind == 'icons' and (weather or fallbacks.active and (styles.root/'config/wttr/config.toml').is_file()):
        configured = {}
        if fallbacks.active and (styles.root/'config/wttr/config.toml').is_file():
            from config_wttr import Native
            configured.update(Native(styles.root, styles.selected).values)
        configured.update(weather or {})
        configured['icons'] = {key: glyph for key, glyph in values.items() if key != 'night_icons'}
        if 'night_icons' in values:
            configured['night_icons'] = values['night_icons']
        rows = dict(weather_icons(configured, styles))
        return {**rows.get('wttr', {}), **({'night_icons': rows['wttr night']} if 'wttr night' in rows else {})}
    return sample((), values)


def list_columns(ui, controls):
    try: columns = controls.resolve('formatting.apps.cli.label_width')
    except ValueError: columns = {}
    # The stock detail width is too short for settings names. Align siblings
    # by default while preserving explicit shared/profile column preferences.
    ui._config_tree_auto_columns = (not ui.formatting or ui.formatting.get('label_width') == 10 and
                                    columns.get('value') == 10 and columns.get('source') == str(controls.root/'default/config.json'))


def _listing(ui,result,box,profile,work):
    from config_values import Controls
    from profile_config import checkout, schema
    from config_fallbacks import Fallbacks
    from config_list_styles import ListStyleResolver
    from config_keys import FEATURES, IDENTITY_APPS
    from style_catalog import APPS
    root = checkout()
    styles = listing_styles(root, result['profile'])
    controls = Controls(root, styles.selected, defaults=styles.defaults)
    groups = result['config']
    native_icons = 'nvim' in groups.get('icons', {})
    fallbacks = Fallbacks(styles, controls.catalog_values() if native_icons else controls.values)
    menu = controls.values.get('formatting', {}).get('apps', {}).get('menu', {})
    resolver = ListStyleResolver(styles, fallbacks, menu)
    applications = set(controls.values.get('apps', {})) | set(APPS) | IDENTITY_APPS | set(FEATURES)
    colors = ListColors(styles) if ui.color else None
    list_columns(ui, controls)
    if not box:
        ui.heading('Dots config')
        ui.detail_spans('Profile', profile, label_width=0)
        ui.resource_detail('‒', result['path'], label_width=1)
    requested = set(result.get('categories', ()))
    if 'apps' in requested:
        requested.update(('settings', 'icon', 'icons', 'colors', 'formatting'))
    if 'icons' in requested:
        requested.add('icon')
    if 'colors' in requested:
        requested.add('color_groups')
    sections = []
    for index, group in enumerate(('files', 'profile', 'settings', 'environment', 'icon', 'icons', 'color_groups', 'colors', 'formatting')):
        if group not in groups or requested and group not in requested:
            continue
        if work is not None and not box:
            work.update('Format ' + group, index, len(groups))
        entries = groups[group]
        title = group.replace('_', ' ').capitalize()
        if not box:
            ui.emit()
            ui.heading(ui.indentation(ui.detail_indent) + title)
        if group == 'files' and isinstance(entries, list):
            fields = file_fields(entries)
            if box:
                sections.append((title, TreeGroup(fields)))
            else:
                classic_file_rows(ui, fields, colors)
            continue
        if group == 'files':
            entries = {owner + '(' + str(len(items)) + ')': 'dots config get files.' + owner
                       for owner, items in entries.items()}
        elif group == 'icon':
            entries = {app: icon_sample(styles, 'applications.' + app, glyph, menu_formatting=menu)
                       for app, glyph in entries.items()}
        elif group in ('icons', 'colors', 'color_groups'):
            shared = {key: value for key, value in entries.items() if key not in applications}
            decorated = (compact_styles(shared, styles, resolver=resolver) if group != 'icons' else
                         icon_tree(shared, styles, tmux_options=controls.values.get('apps', {}).get('tmux'),
                                   published=resolver.published, menu_formatting=menu))
            for app, values in entries.items():
                if app in applications:
                    decorated[app] = app_visual(styles, fallbacks, app, group, values, menu, resolver=resolver,
                                                weather=groups.get('colors', {}).get('wttr') if app == 'wttr' else None)
            entries = decorated
        elif group in ('settings', 'formatting'):
            rendered = {}
            for key, value in entries.items():
                if key in applications:
                    path = ('apps', key) if group == 'settings' else ('formatting', 'apps', key)
                    rendered[key] = fallbacks.tree(value, path) if isinstance(value, dict) else value
                elif colors and group == 'settings' and schema().get(key, (None,))[0] == 'bool' and value in ('0', '1'):
                    rendered[key] = AnnotatedValue(value == '1', '', value)
                else:
                    rendered[key] = value
            entries = rendered
        if box:
            sections.append((title, TreeGroup(list(entries.items()))))
        else:
            tree(ui, entries, colors=colors)
    if box:
        box.rows(sections, top=True, colors=colors, work=work)
