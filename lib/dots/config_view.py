"""Human Config listing; structured/scalar and redirected reports stay separate."""
import copy
import json
import re
from dataclasses import dataclass
from typing import Optional

from config_list_colors import ListColors
from resources import cells
from style_config import ATTRS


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


def style_label(value):
    if not isinstance(value,dict):return 'default' if value is None or value=='' else str(value)
    parts=[]
    for key,item in value.items():
        parts.append(key if item is True else key+':false' if item is False else key+':'+('null' if item is None else str(item)))
    return ','.join(parts) or 'default'


def compact_styles(values,styles,path=(),_help=None):
    _help={} if _help is None else _help
    result={}
    for key,value in values.items():
        if not isinstance(value,dict):result[key]=value;continue
        fields={name:value[name] for name in ('fg','bg','sp',*ATTRS) if name in value and not isinstance(value[name],dict)}
        children=compact_styles({name:item for name,item in value.items() if name not in fields},styles,(*path,key),_help)
        if fields:
            # Resolve saved symbolic/missing-palette references through the same
            # inheritance path as consumers, while displaying the saved names.
            effective=styles.style('.'.join((*path,key)),fields)
            if (*path,key)[:3]==('apps','cli','help') and len((*path,key))==4:
                if 'styles' not in _help:
                    from help_presentation import HelpStyles
                    _help['styles']=HelpStyles(styles=styles)
                effective=_help['styles'].style(key)
            code=styles.sgr_fields({name:item for name,item in effective.items() if item is not None})
            label=style_label(fields);annotation=''
            if '.'.join((*path,key)).startswith('apps.menu.popup') and any(v is None for v in fields.values()):
                label=style_label({k:'inherited' if v is None else v for k,v in fields.items()})
                annotation='lib/dots/interaction.py (caller/FZF palette)'
            result[key]=StyleRecord(label,'0;'+code,children,annotation)
        else:result[key]=children
    return result


def icon_sample(styles,key,glyph,tmux_options=None,*,published=None,menu_formatting=None,weather=None):
    from config_keys import canonical
    from style_catalog import split
    from config_icon_samples import menu_entry
    app,role=split(key)
    app=app or 'cli'
    if app=='cli' and role=='navigation.codex':role='applications.codex'
    roles=['ui.foreground','icons.'+role];state=''
    doc={'fg':'foreground'}
    entry=menu_entry(role) if app=='cli' else None
    fields=styles.style('icons.'+role,app='cli') if role.startswith(('files.','hosts.')) or role=='git.branch' else {}
    native=published.sample(role,fields=tuple(k for k in ('fg','bg') if fields.get(k) is None)) if published and app=='cli' and not entry else None
    if native:
        # Presentation.paint inserts CLI icon overrides into the native span;
        # a background-only override retains its file/identity foreground.
        code='0;'+native[0]
        annotations=[native[1]] if native[1] else []
        if fields:
            code+=';'+styles.sgr_fields({k:v for k,v in fields.items() if v is not None})
            for field in ('fg','bg'):
                resolved=styles.resolve('colors','icons.'+role+'.'+field,'cli')
                if fields.get(field) is not None and resolved['declarations']:
                    annotations.append(canonical(resolved['declarations'][-1]['key']))
        return Glyph(glyph,code,', '.join(annotations))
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
        annotation='apps.wttr.icon_colors.'+name if name in configured else sample.annotation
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
            roles=['codex_usage','codex_usage.good','codex_usage.icon']
            doc['bold']=True;state='good quota'
        elif role=='window.default':
            roles=['ui.foreground','window.active','window.icon','window.active.icon'];state='active'
        elif role=='session.default' or role.startswith('hosts.') or role=='git.repository':
            roles=['ui.foreground','session','session.active'];state='active'
            if (tmux_options or {}).get('session',{}).get('repository_color'):
                roles+=['session.repository']
                if role.startswith('hosts.'):roles.append(role)
            roles+=['session.icon','session.active.icon']
        elif role in ('status.open','status.working','status.waiting','status.question'):
            roles=['ui.foreground',role,'icons.'+role,'indicators.'+role.split('.')[1]]
            state='tmux indicator'
        elif role=='git.stashed':
            # Gitmux consumes only the generated foreground token here.
            color=styles.style('ui.muted',app='tmux').get('fg','muted')
            source=styles.resolve('colors','ui.muted.fg','tmux')
            return Glyph(glyph,'0;'+styles.sgr_fields({'fg':color}),
                         (canonical(source['declarations'][-1]['key']) if source['declarations'] else 'muted')+' (Gitmux)')
        elif role=='navigation.separator':
            color=styles.style('ui.separator',app='tmux').get('fg','muted')
            source=styles.resolve('colors','ui.separator.fg','tmux')
            return Glyph(glyph,'0;'+styles.sgr_fields({'fg':color,'bg':'dark_background'}),
                         (canonical(source['declarations'][-1]['key']) if source['declarations'] else 'muted')+', dark_background (tmux status separator)')
    sources={}
    for name in roles:
        doc=styles.style(name,doc,app=app)
        for field in ('fg','bg'):
            resolved=styles.resolve('colors',name+'.'+field,app)
            if name!='ui.foreground' and resolved['declarations']:
                if doc.get(field) is None:sources.pop(field,None)
                else:sources[field]=canonical(resolved['declarations'][-1]['key'])
    if entry:
        overrides=(menu_formatting or {}).get('entries',{}).get(entry[0],{}).get('icon',{})
        for field,value in overrides.items():
            if value is None:continue
            doc[field]=value
            if field in ('fg','bg'):
                sources[field]='formatting.apps.menu.entries['+json.dumps(entry[0])+'].icon.'+field
    annotation=', '.join(sources.values())
    if state:annotation+=(' ' if annotation else '')+'('+state+')'
    return Glyph(glyph,'0;'+styles.sgr_fields({key:value for key,value in doc.items() if value is not None}),
                 annotation)


def listed_icon(styles, key, glyph, tmux_options=None, **kwargs):
    sample = icon_sample(styles, key, glyph, tmux_options, **kwargs)
    if key in ('apps.tmux.status.open', 'apps.tmux.status.working', 'apps.tmux.status.waiting', 'apps.tmux.status.question'):
        resolved = styles.resolve('icons', key)
        if resolved['declarations']:
            source = resolved['declarations'][-1]['key']
            origin = ('inherited from ' if source != 'icons.' + key else '') + source
            return Glyph(sample.text, sample.code, '; '.join(filter(None, (sample.annotation, origin))))
    return sample


def icon_tree(values,styles,path=(),tmux_options=None,**kwargs):
    result={}
    for key,value in values.items():
        name='.'.join((*path,key))
        if isinstance(value,dict):result[key]=icon_tree(value,styles,(*path,key),tmux_options,**kwargs)
        else:result[key]=listed_icon(styles,name,value,tmux_options,**kwargs)
    return result


def weather_icons(weather,styles):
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
                        source=resolved['declarations'][-1]['key']
                        shade=styles.style('daylight.'+key,app='wttr')['fg']
                        code=styles.sgr_fields({'fg':shade})
                    else:shade=DETAIL_COLORS[key]
                else:shade=DETAIL_COLORS[key]
            else:
                target=key if key in weather.get('icon_colors',{}) else 'unknown'
                shade=weather.get('icon_colors',{}).get(target,'default')
                if target in weather.get('icon_colors',{}):source=name(('apps','wttr','icon_colors',target))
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
            style = None
            if ui.color or ui.icons:
                _, glyph, style = ui.resources.describe(path)
                source = (glyph + ' ' if ui.icons and glyph else '') + source
            fields.append(('Source', [(source, style)]))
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
            profile_alias = result['config'].get('profile', {}).get('alias')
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
        from profile_config import checkout, context
        from style_config import Styles
        from config_fallbacks import Fallbacks
        root = checkout()
        defaults = result['profile'] == 'defaults'
        selected = context(root, None if defaults else result['profile'])
        styles = Styles(root, selected, defaults=defaults)
        colors = ListColors(styles) if ui.color else None
        controls = Controls(root, selected, defaults=defaults)
        list_columns(ui, controls)
        menu = controls.values.get('formatting', {}).get('apps', {}).get('menu', {})
        fallbacks = Fallbacks(styles, controls.values)
        groups = dict(groups)
        if 'icon' in groups:
            groups['icon'] = icon_sample(styles, 'applications.' + app, groups['icon'], menu_formatting=menu)
        for kind in ('colors', 'icons'):
            if kind in groups:
                groups[kind] = app_visual(styles, fallbacks, app, kind, groups[kind], menu)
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


def app_visual(styles, fallbacks, app, kind, values, menu):
    """Use each field's actual visual or native owner, keeping literal map keys."""
    from config_keys import internal
    from config_namespace import direct_owner
    from config_values import name, parts
    from style_catalog import ATTRIBUTES
    published = None

    def owner(path):
        key = name(('apps', app, kind, *path))
        return internal(direct_owner(key) or key)

    def sample(path, value):
        nonlocal published
        if not isinstance(value, dict):
            key = owner(path)
            if key.startswith('icons.') and value is not None:
                from style_catalog import split
                renderer, role = split(key[6:])
                if not published and fallbacks.active and renderer in (None, 'cli') and role.startswith(('files.', 'git.', 'hosts.')):
                    from config_icon_samples import PublishedSamples
                    published = PublishedSamples(styles)
                return listed_icon(styles, key[6:], value, tmux_options=fallbacks.config.get('apps', {}).get('tmux'),
                                   menu_formatting=menu, published=published)
            return fallbacks.leaf(parts(key), value)
        fields = {}
        children = {}
        for field, item in value.items():
            if kind == 'colors' and field in ('fg', 'bg', 'sp', *ATTRIBUTES) and not isinstance(item, dict) and not (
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
            effective = styles.style(physical[7:].rsplit('.', 1)[0], visible)
            code = styles.sgr_fields({k: v for k, v in effective.items() if v is not None})
        elif app == 'wttr':
            from wttr.styling import Colors
            native = Colors()
            native.palette = styles.palette
            code = native.sgr(visible) if visible else ''
        else:
            code = styles.sgr_fields(visible)
        return StyleRecord(style_label(visible) if visible else 'not set', '0;' + (code or '39'), children)

    if app == 'wttr' and kind == 'icons' and fallbacks.active and (styles.root/'config/wttr/config.toml').is_file():
        from config_wttr import Native
        native = Native(styles.root, styles.selected)
        rows = dict(weather_icons(native.values, styles))
        return {**rows.get('wttr', {}), **({'night_icons': rows['wttr night']} if 'wttr night' in rows else {})}
    return sample((), values)


def list_columns(ui, controls):
    try: columns = controls.resolve('formatting.apps.cli.label_width')
    except ValueError: columns = {}
    # The stock detail width is too short for settings names. Align siblings
    # by default while preserving explicit shared/profile column preferences.
    ui._config_tree_auto_columns = (not ui.formatting or ui.formatting.get('label_width') == 10 and
                                    columns.get('value') == 10 and columns.get('source') == str(controls.root/'default/config.json'))


def identity_samples(apps, styles, menu_formatting):
    """Yield a rendered field together with its canonical address and parent."""
    from config_keys import identity_public, identity_internal
    from config_values import lookup
    seen = set()
    for group, declarations in styles.values.items():
        for role in declarations:
            key = identity_public(group + '.' + role)
            if not key or '.identity.' in key:
                continue
            address = key.rsplit('.', 1)[0] if group == 'colors' else key
            if address in seen:
                continue
            seen.add(address)
            path = address.split('.')[1:]
            record = lookup(apps, path[:-1], {})
            field = path[-1]
            if field not in record:
                continue
            value = record[field]
            if group == 'icons':
                glyph = value.text if isinstance(value, Glyph) else value
                sample = icon_sample(styles, role, glyph, menu_formatting=menu_formatting)
            else:
                fields = {name: val for name, val in value.items() if identity_internal(address + '.' + name)}
                children = {name: val for name, val in value.items() if name not in fields}
                effective = styles.style(role.rsplit('.', 1)[0])
                sample = StyleRecord(style_label(fields), '0;' + styles.sgr_fields(effective), children)
            yield record, field, group, address, sample


def _listing(ui,result,box,profile,work):
    from config_keys import identity_public, identity_internal
    config=copy.deepcopy(result['config'])
    def hide_legacy(record, path):
        for field, value in list(record.items()):
            key = path + '.' + field
            if isinstance(value, dict):
                if value:
                    hide_legacy(value, key)
                    if not value:
                        del record[field]
            elif identity_public(key) or (identity_internal(key) and identity_public(identity_internal(key)) != key):
                del record[field]
    for group in ('icons', 'colors'):
        hide_legacy(config.get(group, {}), group)
    for app, prefs in config.get('apps', {}).items():
        if 'identity' in prefs:
            hide_legacy(prefs['identity'], 'apps.' + app + '.identity')
            if not prefs['identity']:
                del prefs['identity']
    codex=config.get('apps',{}).get('codex',{})
    if 'alerts' in codex:
        codex.pop('toast',None);codex.pop('vibrate',None)
    from config_values import current
    controls=current()
    from style_config import Styles
    from profile_config import context
    defaults=result['profile']=='defaults'
    styles=Styles(controls.root,context(controls.root,None if defaults else result['profile']),defaults=defaults)
    value_colors = ListColors(styles) if ui.color else None
    # Expose the supported per-tmux activity controls without materializing
    # overrides or expanding the declared-value JSON/redirected interfaces.
    if 'icons' in config:
        activity=config['icons'].setdefault('apps',{}).setdefault('tmux',{}).setdefault('status',{})
        for state in ('open','working','waiting','question'):
            activity[state]=styles.icon('status.'+state,app='tmux')
    from config_fallbacks import Fallbacks
    fallbacks=Fallbacks(styles,config)
    list_columns(ui, controls)
    if not box:
        ui.heading('Dots config')
        ui.detail_spans('Profile',profile,label_width=0)
        ui.resource_detail('‒',result['path'],label_width=1)
    categories=result.get('categories') or ('files','settings','environment','icons','colors','formatting','apps')
    menu_formatting = dict(config.get('formatting', {}).get('apps', {}).get('menu', {}))
    entries = config.get('colors', {}).get('apps', {}).get('menu', {}).get('entries')
    if entries is not None:
        menu_formatting['entries'] = entries
    category_identities = {'icons': {}, 'colors': {}}
    if 'apps' not in categories:
        for _, _, group, key, sample in identity_samples(config.get('apps', {}), styles, menu_formatting):
            category_identities[group][key] = sample
    weather=config.get('apps',{}).get('wttr',{})
    weather_config=copy.deepcopy(weather)
    weather_rows=weather_icons(weather,styles)
    from config_icon_samples import PublishedSamples
    # A different profile/defaults report must not borrow the active profile's
    # published file rules. Native samples explicitly identify publication.
    active=context(controls.root)
    published=PublishedSamples(styles) if not defaults and styles.selected['layers']==active['layers'] else None
    for name,color_name,label in (('icons','icon_colors','wttr'),('night_icons','night_icon_colors','wttr night')):
        icons=weather.pop(name,{})
        colors=weather.pop(color_name,{})
        # Keep standalone native color overrides visible even without a glyph.
        remaining={key:value for key,value in colors.items() if key not in icons}
        if remaining:weather[color_name]=remaining
    sections = []
    for index, group in enumerate(categories):
        if work is not None and not box:
            work.update('Format ' + group, index, len(categories))
        entries=config.get(group,{})
        if not entries and not category_identities.get(group) and not (group=='icons' and weather_rows):continue
        if not box:
            ui.emit();ui.heading(ui.indentation(ui.detail_indent)+group.title())
        if group=='files' and isinstance(entries,list):
            fields = file_fields(entries)
            if box:
                sections.append((group.title(), TreeGroup(fields)))
            else:
                classic_file_rows(ui, fields, value_colors)
            continue
        if group=='files':entries={owner+'('+str(len(items))+')':'dots config get files.'+owner for owner,items in entries.items()}
        elif group=='settings' and value_colors:
            # Shell booleans are stored as literal 0/1 strings in profiles.
            from profile_config import schema
            for key, (kind, _, _) in schema().items():
                if kind == 'bool' and entries.get(key) in ('0', '1'):
                    literal = entries[key]
                    entries[key] = AnnotatedValue(literal == '1', '', literal)
        elif group=='colors':entries=compact_styles(entries,styles)
        elif group=='icons':entries=icon_tree(entries,styles,tmux_options=config.get('apps',{}).get('tmux',{}),
                published=published,menu_formatting=menu_formatting,weather=weather_config)
        elif group in ('apps','formatting'):
            entries=fallbacks.tree(entries,(group,))
            if group == 'apps':
                for record, field, _, _, sample in identity_samples(entries, styles, menu_formatting):
                    record[field] = sample
        if box:
            fields = list(entries.items())
            fields.extend(category_identities.get(group, {}).items())
            if group == 'icons':
                for label, values in weather_rows:
                    source = 'apps.wttr.' + ('night_icons' if label.endswith('night') else 'icons')
                    fields.append((label, StyleRecord(source, '90', values)))
            sections.append((group.title(), TreeGroup(fields)))
            continue
        tree(ui,entries,colors=value_colors)
        if category_identities.get(group):
            tree(ui, category_identities[group], colors=value_colors)
        if group=='icons':
            for label,values in weather_rows:
                ui.detail_spans('‒ '+label,[('apps.wttr.'+('night_icons' if label.endswith('night') else 'icons'),'90')],label_width=0)
                tree(ui,values,1,value_colors)
    if box:
        box.rows(sections, top=True, colors=value_colors, work=work)
