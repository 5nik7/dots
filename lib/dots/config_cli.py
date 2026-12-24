"""Inspect and edit checkout-local profile configuration."""
import argparse
import copy
import json
import os
from pathlib import Path
import re
import stat
import sys

LIB = Path(__file__).resolve().parent
sys.path.insert(0, str(LIB / 'files'))
from config_namespace import public_key
from profile_overrides import leaf as platform_leaf
from profile_config import checkout, context, directory, legacy_directory, read_env, schema
from profiles import definition, public_report, SENSITIVE
from catalog import Catalog, Presentation, read_json, relative
from transactions import Store, digest, parents_safe, exists
from file_platform import state_root
from style_config import Styles, encode as encode_styles, nested, flatten, validate as validate_styles


def show_window_example(ui, key, root, selected, defaults, controls=None):
    if 'apps.tmux.' not in key:
        return
    from config_list_styles import marker_example
    from config_values import Controls
    controls = controls or Controls(root, selected, defaults=defaults)
    styles = Styles(root, selected, defaults=defaults)
    if defaults or selected['current'] != context(root)['current']:
        styles = styles.without_published_palette()
    example = marker_example(styles, controls.values['apps']['tmux'], key)
    if example:
        ui.detail('Window example', example)


def validate(root, selected, data):
    layer = selected['layers'][-1]
    definition(root, layer['id'], data)
    from profile_environment import Model
    model = Model(root, selected, {layer['id']: data})
    if layer.get('alias') != data.get('alias'):
        from profile_overrides import names
        for identity in names(root): model.validate_environment(definition(root, identity))
    candidate = copy.deepcopy(selected)
    candidate['layers'][-1] = dict(data, root=layer['root'])
    if 'source_root' in layer:
        candidate['layers'][-1]['source_root'] = layer['source_root']
    catalog = Catalog(root, candidate['facts']['platform'], profile=candidate)
    rows = catalog.records()
    if any(row['applicable'] and row['status'] == 'conflict' for row in rows):
        raise ValueError('profile file mappings contain conflicting destinations')
    return catalog


def key_parts(key):
    if key == 'files': return 'files', ''
    if key.startswith('DOTS_'): return 'settings', key
    group, dot, name = key.partition('.')
    if not dot or group not in ('settings', 'environment', 'files', 'profile') or not name:
        raise ValueError('use a Dots setting name or settings.NAME, environment.NAME, files.REPOSITORY or profile.alias')
    if group == 'profile' and name != 'alias': raise ValueError('only profile.alias is editable')
    return group, name


def secret_check(path):
    parents_safe(path)
    mode = path.lstat().st_mode
    if stat.S_ISDIR(mode):
        for child in sorted(path.iterdir()): secret_check(child)
    elif stat.S_ISREG(mode):
        if path.stat().st_size > 4 * 1024 * 1024:
            raise ValueError('configuration exceeds migration size limit: ' + str(path))
        content = path.read_bytes()
        if (SENSITIVE.search(path.name) or re.search(rb'(?i)(BEGIN [A-Z ]*PRIVATE KEY|(?:password|api[_-]?key|access[_-]?token)\s*[=:]\s*["\']?[^\s"\']{4,})', content)):
            raise ValueError('possible credential material; migration refused: ' + str(path))
    else:
        raise ValueError('migration requires regular files and directories: ' + str(path))


class Plan:
    def __init__(self, root, selected):
        if not selected['layers']: raise ValueError('no profile definition in this checkout')
        self.root, self.selected = root, selected
        self.path = Path(selected['layers'][-1]['root']) / 'profile.json'
        self.guards, self.operations, self.items = {}, [], []
        self.guard(self.path)
        self.before = read_json(self.path)
        self.data = copy.deepcopy(self.before)
        catalog = Catalog(root, selected['facts']['platform'], profile=selected)
        from profiles import available
        self.catalogs = [*[Path(row['root'])/'profile.json' for row in available(root)], *catalog.lock_paths()]
        for path in [*catalog.input_paths(), *[Path(row['root'])/'profile.json' for row in available(root)]]: self.guard(path)

    def guard(self, path):
        parents_safe(path)
        self.guards[str(path)] = digest(path)

    def edit(self, key, value=None, unset=False, json_value=False):
        group, name = key_parts(key)
        if group == 'files' and not name:
            if unset:
                if self.selected.get('override'): self.data['files'] = []
                else: self.data.pop('files', None)
            else:
                rows = json.loads(value)
                if not isinstance(rows, list):
                    raise ValueError('files expects a JSON array of mappings')
                self.data['files'] = rows
            self.items.append(dict(action='unset' if unset else 'set', key=key))
            return
        if group == 'files' and isinstance(self.data.get('files'), list):
            # Compatibility for a bulk files.OWNER edit. New manifests always
            # keep the single portable array as their storage contract.
            catalog = Catalog(self.root, self.selected['facts']['platform'], profile=self.selected)
            owner = next((s for s in catalog.sources if s['id'] == name and s['status'] != 'excluded'), None)
            if not owner:
                raise ValueError('unknown mapping owner: ' + name)
            rows = [] if unset else json.loads(value)
            if not isinstance(rows, list):
                raise ValueError('files.' + name + ' expects a JSON array')
            result = [r for r in self.data['files']
                      if catalog.source_owner(catalog.resolve_source(r['source']))['id'] != name]
            for row in rows:
                if not isinstance(row, dict) or not isinstance(row.get('source'), str):
                    raise ValueError('expected a mapping with a source')
                path = (catalog.resolve_source(row['source']) if row['source'].startswith('${') else
                        Path(owner['root']) / relative(row['source']))
                if catalog.source_owner(path)['id'] != name:
                    raise ValueError('source belongs to a different owner')
                result.append(dict(row, source=catalog.source_spec(path)))
            self.data['files'] = result
            self.items.append(dict(action='unset' if unset else 'set', key=key))
            return
        if group == 'profile':
            if self.selected.get('override'): raise ValueError('edit profile aliases on the platform or distro base')
            if unset: self.data.pop(name, None)
            else:
                self.data[name] = json.loads(value) if json_value else value
            self.items.append(dict(action='unset' if unset else 'set', key=key))
            return
        if unset:
            self.data.get(group, {}).pop(name, None)
        else:
            if json_value:
                try: value = json.loads(value)
                except ValueError: raise ValueError('value must be valid JSON') from None
            elif group == 'settings' and name == 'files.backup':
                if value not in ('true', 'false'): raise ValueError('files.backup requires true or false')
                value = value == 'true'
            if group == 'environment' and (SENSITIVE.search(name) or any(SENSITIVE.search(n) for n in re.findall(r'\$\{([^}]+)\}', str(value)))):
                if not isinstance(value, str) or not re.fullmatch(r'\$\{[A-Z][A-Z0-9_]*\}', value):
                    raise ValueError('sensitive environment settings must reference an environment variable')
            self.data.setdefault(group, {})[name] = value
        self.items.append(dict(action='unset' if unset else 'set', key=key))

    def migrate(self):
        legacy = legacy_directory()
        parents_safe(legacy)
        if not exists(legacy): return
        if legacy.is_symlink() or not legacy.is_dir(): raise ValueError('legacy config must be a regular directory')
        # Only configuration is moved. Theme authoring and runtime stores remain local.
        retained = {'themes', 'state', 'cache', 'logs', 'transactions', 'backups'}
        for source in sorted(legacy.iterdir()):
            if source.name in retained: continue
            secret_check(source)
            self.guard(source)
            if source.name in ('config.env', 'files.json'):
                if not source.is_file(): raise ValueError('settings input must be a regular file')
                if source.name == 'config.env': values = read_env(source)
                else:
                    doc = read_json(source)
                    if set(doc) != {'schema', 'backup'} or type(doc['backup']) is not bool:
                        raise ValueError('invalid legacy file preferences')
                    values = {'files.backup': doc['backup']}
                for key, value in values.items():
                    prior = self.data.setdefault('settings', {}).get(key, value)
                    if prior != value: raise ValueError('profile setting conflicts with legacy configuration: ' + key)
                    self.data['settings'][key] = value
                target = self.path
            else:
                target = self.path.parent / source.name
                if source.name in ('profile.json', 'profile.lock', '.dots', '.git'):
                    raise ValueError('reserved profile destination: ' + source.name)
                self.guard(target)
                if exists(target):
                    if digest(target) != digest(source): raise ValueError('migration destination conflicts: ' + str(target))
                else:
                    self.operations.append(dict(path=str(target), source=str(source)))
            self.operations.append(dict(path=str(source), delete=True))
            self.items.append(dict(action='migrate', source=str(source), target=str(target)))

    def finish(self):
        if self.data.get('alias') != self.before.get('alias'):
            from profile_overrides import names, directory as override_directory
            self.named = set(names(self.root))
            for identity in self.named:
                self.guard(override_directory(self.root, identity)/'profile.json')
        validate(self.root, self.selected, self.data)
        if self.data != self.before: self.operations.insert(0, dict(path=str(self.path), data=self.data))
        state = state_root()
        for i, operation in enumerate(self.operations):
            path = Path(operation['path'])
            if path.is_relative_to(state) or state.is_relative_to(path): raise ValueError('configuration overlaps state store')
            for other in self.operations[i+1:]:
                right = Path(other['path'])
                if path.is_relative_to(right) or right.is_relative_to(path): raise ValueError('overlapping configuration operations')
        for path, before in self.guards.items():
            if digest(path) != before: raise ValueError('configuration changed during preview')

    def apply(self, action):
        if hasattr(self, 'named'):
            from profile_overrides import names
            if self.named != set(names(self.root)): raise ValueError('profile inventory changed after preview')
        return Store(state_root()).apply('config-' + action, self.operations, self.guards,
                                        retain=True, catalogs=self.catalogs)


class StylePlan:
    def __init__(self, root, selected, group, defaults=False):
        from preference_files import json_document, preference_guards, style_layers, unified_values
        self.guards = preference_guards(checkout(root), selected, defaults=defaults)
        self.style = Styles(root, selected, defaults=defaults)
        self.group, self.defaults = group, defaults
        self.path = self.style.path(group)
        self.unified = self.path.name == 'config.json'
        self.before = style_layers(self.path.parent, group, strict=True)[0][1]
        self.replacements = {}
        if self.unified:
            raw = json_document(self.path) if self.path.exists() else {'schema': 3}
            self.typed, self.style_values = unified_values(raw, strict=True)
        self.data = dict(self.before)
        self.items, self.operations = [], []

    def edit(self, name, value, unset=False, json_value=False):
        from config_keys import canonical, identity_public, identity_reference, style_spelling
        from style_catalog import canonical as icon_role, split

        def style_name(key):
            key=style_spelling(self.group,key)
            if self.group == 'icons':
                app, role = split(key)
                return ('apps.'+app+'.' if app else '')+icon_role(role)
            return key

        name=style_name(name)
        if not name: raise ValueError('select an individual style option')
        if json_value and not unset:
            try: value = json.loads(value)
            except ValueError: raise ValueError('value must be valid JSON') from None
            if value is None:
                from style_catalog import supported
                if not supported(self.group,name):raise ValueError('unknown configuration key: '+self.group+'.'+name)
                unset=True
        if unset:
            if self.defaults: raise ValueError('shared defaults must remain defined; use set')
            self.data = {key: val for key,val in self.data.items() if style_name(key) != name and not style_name(key).startswith(name+'.')}
        else:
            if not json_value and self.group == 'colors' and name.rsplit('.',1)[-1] not in ('fg','bg') and value in ('true','false'):
                value = value == 'true'
            updates = flatten({name:value}) if isinstance(value,dict) else {name:value}
            if self.group == 'colors':
                updates = {key: identity_reference(value, public=False) for key, value in updates.items()}
            validate_styles(self.group, updates)
            from style_catalog import supported
            if any(not supported(self.group, key) for key in updates):
                raise ValueError("unsupported visual consumer or field; use config explain for existing entries")
            known = self.style.values[self.group]
            for key in updates:
                base = re.sub(r'^apps\.[a-z][a-z0-9_]*\.', '', key)
                role, _, field = base.rpartition('.')
                recognized = base in known or self.group == 'colors' and any(k.startswith(role+'.') for k in known)
                if key not in known and not recognized and not supported(self.group, key):
                    raise ValueError('unknown style option: '+self.group+'.'+key)
            self.data = {key: val for key,val in self.data.items() if style_name(key) not in updates}
            self.data.update(updates)
        from preference_files import unified_document, unified_operation
        if self.unified:
            updated = unified_document(self.typed, {**self.style_values, self.group:self.data})
        else:
            updated = self.data
        self.replacements = {self.path: updated}
        Styles(self.style.root, self.style.selected, defaults=self.defaults, replacements=self.replacements)
        key = self.group + '.' + name
        field = identity_public(key + '.fg')
        public = field.rsplit('.', 1)[0] if field else canonical(key)
        self.items.append(dict(action='unset' if unset else 'set', key=public))
        self.operations = []
        if self.unified and self.data != self.before:
            self.operations=[unified_operation(self.path, updated, sparse=not self.defaults)]
        elif self.data != self.before:
            from preference_files import encode_style, controls, stored_styles
            stored = stored_styles(self.group, self.data)
            self.operations=[dict(path=str(self.path),text=encode_style(self.path,controls(self.path),encode_styles(stored)))]

    def apply(self, action):
        from preference_files import clear_current
        result=Store(state_root()).apply('config-'+action, self.operations, self.guards, retain=True, catalogs=[self.path])
        if self.operations:
            clear_current()
        return result


from preference_files import PreferencePlan, SettingsPlan


class ControlPlan(PreferencePlan):
    def edit(self,key,value=None,unset=False,json_value=False):
        self.check()
        from config_values import parts,assign,validate_value,Controls
        from config_keys import internal,document
        key=internal(key)
        from preference_files import preference_path
        self.path=preference_path(self.directory, key, self.root)
        path=parts(key)
        if not unset:
            if json_value:
                try:value=json.loads(value)
                except ValueError:raise ValueError('value must be valid JSON') from None
            elif isinstance(value,str):
                try:value=json.loads(value)
                except ValueError:pass
        validate_value(self.controls.defaults,path,None if unset else value)
        from config_values import lookup
        from config_values import dynamic,NULL_TYPES
        dynamic_prefix,dynamic_kind=dynamic(path)
        nullable=(path[:3]==('apps','fzf','colors') and len(path)==4 or
                  path[:3]==('apps','nvim','color_groups') or
                  path[:4]==('apps','menu','popup','colors') and len(path)==5 or
                  dynamic_kind in ('icons','highlights','entries') and len(path)>len(dynamic_prefix) and not isinstance(lookup(self.controls.defaults,path),dict) or
                  path[:2]==('apps','nvim') and path[2:3] in (('options',),('diagnostics',)) and path[-1] in NULL_TYPES)
        if self.defaults and (unset or value is None) and lookup(self.controls.defaults,path) is not None and not nullable:
            raise ValueError('shared nonnullable defaults must remain defined; reset a profile override instead')
        assign(self.data,path,value,unset)
        if self.defaults and path[:3] != ('apps', 'nvim', 'color_groups'):
            # Retain the declaration when a nullable default becomes unset.
            if unset or value is None:assign(self.data,path,None);node=self.data
            if unset or value is None:
                for part in path[:-1]:node=node.setdefault(part,{})
                node[path[-1]]=None
        elif not self.defaults:
            from config_values import validate_groups
            validate_groups(self.root,self.data)
        from preference_files import compact
        unchanged = self.data == self.before if self.unified else compact(self.data) == compact(self.before)
        if unchanged:
            self.operations, self.replacements = [], {}
            self.items.append(dict(action='unset' if unset else 'set',key=key))
            return
        self.finish()
        from config_values import lookup
        proposed=self.data if self.defaults else Controls(self.root,self.selected,replacements=self.replacements).values
        from config_values import validate_effective
        styles=Styles(self.root,self.selected,defaults=self.defaults)
        validate_effective(proposed,self.controls.defaults,styles,self.selected['facts']['platform'])
        self.items.append(dict(action='unset' if unset or value is None else 'set',key=key))



def style_value(styles,group,key):
    from style_catalog import supported, known_keys
    from config_keys import style_spelling
    candidates={style_spelling(group,k) for k in known_keys(group,styles)}
    key=style_spelling(group,key)
    if key in candidates:
        return styles.resolve(group,key)['value']
    prefix=key+'.' if key else ''
    children={k[len(prefix):]:styles.resolve(group,k)['value'] for k in candidates if k.startswith(prefix)}
    if not children:raise ValueError('unknown configuration key: '+group+'.'+key)
    return nested(children)


def public_items(items):
    return [dict(item, key=public_key(item['key'])) if 'key' in item else item for item in items]


def print_value(result,key,value,as_json=False,*,spelling=None):
    from config_keys import public_value
    value = public_value(key, value)
    key = spelling or public_key(key)
    if not as_json and sys.stdout.isatty() and (isinstance(value, (list, dict)) or isinstance(value, str) and '#' in value):
        from config_color_names import active_names, key_value
        value = key_value(active_names(result['profile']), key, value)
    if as_json:print(json.dumps(dict(result,key=key,value=value),ensure_ascii=True))
    elif isinstance(value,(dict,list)):render(dict(result,key=key,value=value))
    elif value is None and sys.stdout.isatty():
        ui=Presentation();print(ui.paint('null','90'))
    else:print(value if isinstance(value,str) else json.dumps(value,ensure_ascii=True))


def render_value(ui, name, value, prefix=''):
    if isinstance(value, dict):
        if not value: ui.detail(name, 'No configured values'); return
        if name: ui.heading(name)
        for key,item in value.items(): render_value(ui,key,item,prefix+name+'.' if name else prefix)
    elif isinstance(value,list):
        if value and all(not isinstance(item,(dict,list)) for item in value):
            ui.detail_spans(name, [(', '.join(str(item) for item in value),None)]); return
        if not value: ui.detail(name, 'No entries'); return
        for index,item in enumerate(value):
            ui.emit()
            if isinstance(item,dict) and 'source' in item:
                owner = name if prefix.rstrip('.') == 'files' else name.rsplit('.',1)[-1]
                ui.heading(str(item.get('id',index+1)) if name == 'files' or name.endswith('.files') else owner+':'+str(item.get('id',index+1)))
                for key in ('source','target'):
                    if item.get(key) is not None: ui.resource_detail(key.title(),item[key],display=item[key])
                for key in ('strategy','app','category','platforms','replaces','targets'):
                    if key in item: render_value(ui,key.title(),item[key])
                ui.detail('Enabled',item.get('enabled',True))
            elif isinstance(item,(dict,list)): render_value(ui,str(index+1),item)
            else: ui.detail(name,str(item))
    else:
        text = 'yes' if value is True else 'no' if value is False else 'not set' if value is None else str(value)
        ui.detail_spans(name,[(text,None)],label_width=None if ui.human else min(28,max(10,len(name))))


def render_refresh(ui, result):
    ui.detail('Visual refresh', result['status'])
    if result.get('reason'): ui.detail('Detail', result['reason'])
    if result.get('transaction'): ui.detail('Refresh undo', 'dots files undo '+result['transaction'])
    for row in result.get('consumers', []):
        if isinstance(row, str): ui.detail('Would refresh', row)
        else: ui.detail(row['app'], row['status']+(' · '+row['target'] if row.get('target') else ''))
    if result['status'] in ('failed','pending'): ui.detail('Retry', 'dots config refresh')


def control_query(controls, key):
    """Read composite aliases made from individually relocated preference fields."""
    from config_keys import MOVES, canonical, document, under
    from config_values import lookup, MISSING, parts
    public = canonical(key)
    if not any(under(source, public) and source != public or under(target, public) and target != public
               for source, target in MOVES):
        return controls.resolve(key)
    path = parts(public)
    value = lookup(document(controls.values), path, MISSING)
    if value is MISSING:
        # An app's native aggregate remains readable when all its children have
        # moved to typed views (for example the direct menu.popup shorthand).
        return controls.resolve(key)
    declarations = []
    for source, layer in controls.layers:
        declared = lookup(document(layer), path, MISSING)
        if declared is not MISSING:
            declarations.append(dict(source=str(source), value=declared))
    return dict(value=value, source=declarations[-1]['source'] if declarations else None,
                declarations=declarations)


def full_config(root, selected, *, defaults, categories=(), work=None, highlights='all'):
    """Read the selected global sections and project each preference into one type."""
    from config_namespace import public_field
    from config_values import Controls
    requested = set(categories)
    if 'icons' in requested:
        requested.add('icon')
    application_fields = 'apps' in requested
    preference_groups = {'settings', 'formatting', 'colors', 'icons', 'icon'}
    if not requested:
        requested = preference_groups | {'files', 'profile', 'environment'}
    groups = requested | preference_groups if application_fields else requested
    if 'colors' in groups and highlights == 'simple':
        groups = groups | {'color_groups'}
    if work is not None:
        work.update('Read profile settings and files', 1, 4)
    merged = dict(settings={key:default for key,(_,default,_) in schema().items()},environment={},files={})
    merged['settings']['files.backup']=False
    flat_files = 'files' in groups and not defaults and any(isinstance(i.get('files'), list) for i in selected['layers'])
    for item in selected['layers'] if not defaults else []:
        if 'environment' in groups:
            merged['environment'].update(item.get('environment', {}))
        if 'files' in groups and not flat_files:
            merged['files'].update(item.get('files', {}))
    if flat_files:
        from profile_config import file_rows
        file_items = {identity: row for identity, layer_info, row in file_rows(root, selected)}
        merged['files'] = list(file_items.values())
    if not defaults: merged['profile'] = dict(alias=platform_leaf(selected).get('alias'))
    from profile_config import settings as resolved_settings
    if 'settings' in requested:
        merged['settings'].update({k:v['value'] for k,v in resolved_settings(root,selected,defaults=defaults).items()})
    merged = public_report(merged)
    projected = {key: value for key, value in merged.items() if key in requested}
    if not groups.intersection(preference_groups):
        return projected, None
    controls = Controls(root, selected, defaults=defaults)
    typed = controls.catalog_values() if groups.intersection(('icons', 'colors')) else controls.values
    merged.update(typed)
    merged['apps'] = dict(typed.get('apps', {}))
    if 'nvim' in merged['apps']:
        native = dict(merged['apps']['nvim'])
        if highlights == 'simple' and 'colors' in groups:
            from nvim_color_groups import simple_native_groups
            visible = simple_native_groups(controls.values.get('apps', {}).get('nvim', {}))
            native['highlights'] = {key: value for key, value in native.get('highlights', {}).items() if key in visible}
        else:
            native.pop('color_groups', None)
        merged['apps']['nvim'] = native
    if work is not None:
        work.update('Read application settings', 2, 4)
    active_profile = not defaults and selected['current'] == context(root)['current']
    if active_profile and groups.intersection(('settings', 'colors', 'icons')) and (root/'config/wttr/config.toml').is_file() and sys.version_info>=(3,11):
        from config_wttr import Native
        merged.setdefault('apps',{})['wttr']=Native(root,selected).values
    if active_profile and 'settings' in groups and (root/'plugins/pkgs').is_dir():
        from config_pkgs import Native
        merged.setdefault('apps',{})['pkgs']=Native(root,selected).values
    if active_profile and 'settings' in groups and (root/'config/tmux/codex-alerts.toml').is_file() and sys.version_info>=(3,11):
        from config_codex import Native
        merged.setdefault('apps',{})['codex']=Native(root,selected).values
    if work is not None:
        work.update('Resolve configuration keys', 3, 4)
    from config_values import leaves, name, parts
    from config_keys import public_value
    # Structural records have their own shape, including literal environment
    # names and the file mapping array. Project only preference owners.
    if 'settings' in projected and 'files.backup' in projected['settings']:
        settings = projected['settings']
        settings.setdefault('files', {})['backup'] = settings.pop('files.backup')

    def store(owner, value):
        key = public_key(owner, type_first=True)
        if not key:
            return
        path = parts(key)
        if path[0] not in groups or application_fields and path[0] not in requested and not public_field(owner):
            return
        node = projected
        for segment in path[:-1]:
            node = node.setdefault(segment, {})
        if value == {}:
            node.setdefault(path[-1], {})
        else:
            node[path[-1]] = public_value(owner, value)

    from style_catalog import known_keys, supported
    styles = Styles(root, selected, defaults=defaults) if groups.intersection(('colors', 'icons', 'icon')) else None
    for group in ('colors', 'icons'):
        if group not in groups and not (group == 'icons' and 'icon' in groups):
            continue
        for role in sorted(known_keys(group, styles)):
            if supported(group, role):
                owner = group + '.' + role
                store(owner, styles.resolve(group, role)['value'])
    for group in ('apps', 'formatting'):
        for path, value in leaves(merged.get(group, {})):
            if not path or len(path) == 1 and not value:
                continue
            owner = name((group, *path))
            store(owner, value)
    return projected, controls


def run_listing(result, args, root, selected):
    from io import StringIO
    from progress import configured, eligible, permanent_output, sequence
    from config_namespace import app_config

    categories = getattr(args, 'categories', ())
    result['schema'] = 2

    def collect(work=None):
        controls = None
        if args.app is None:
            result['config'], controls = full_config(root, selected, defaults=args.defaults, categories=categories, work=work,
                                                     highlights=args.highlights)
        else:
            result.update(app=args.app, config=app_config(root, selected, args.app, categories, defaults=args.defaults,
                                                          work=work, highlights=args.highlights))
        if categories:
            result['categories'] = categories
        return controls

    human = not (args.json or args.dry_run or os.environ.get('DOTS_MENU_CAPTURE') == '1')
    with configured(human):
        if not eligible():
            controls = collect()
            return print_listing(result, args, root, selected, controls)
        with StringIO() as output:
            with sequence('List configuration', 2) as phases:
                label = f'Read {args.app} configuration' if args.app else 'Read configuration'
                with phases.step(label) as work:
                    controls = collect(work)
                with phases.step('Format configuration') as work:
                    print_listing(result, args, root, selected, controls, output=output, work=work)
            with permanent_output():
                sys.stdout.write(output.getvalue())
                sys.stdout.flush()
    return 0


def print_listing(result, args, root, selected, controls=None, *, output=None, work=None):
    """Choose presentation only after routing the structured and redirected reports."""
    ui = None if args.json else Presentation(force_human=args.view == 'tree')
    if ui is not None and (ui.human or 'app' in result):
        # Resolve terminal width, color and icons on stdout before buffering.
        if output is not None:
            ui.stream = output
        view = args.view
        if view is None and ui.human:
            from config_values import Controls, lookup
            if controls is None:
                controls = Controls(root, selected, defaults=args.defaults)
            view = lookup(controls.values, ('apps', 'config', 'list_view')) or 'tree'
        from config_view import listing
        alias = selected['layers'][-1].get('alias') if ui.human and not args.defaults else None
        listing(ui, result, view=view or 'classic', profile_alias=alias, work=work)
    else:
        if args.json:
            print(json.dumps(result, ensure_ascii=True))
        else:
            render(result, ui)
    return 0


def render(result, ui=None):
    ui = ui or Presentation()
    ui.heading('Dots config')
    ui.detail('Profile', result['profile'], '94')
    if result.get('path'): ui.resource_detail('File', result['path'])
    if result.get('owners'): ui.detail('Owning fields', str(len(result['owners'])))
    if result.get('source'): ui.detail('Source', result['source'])
    if 'status' in result: ui.detail('Result', result['status'], '92' if result['status'] == 'complete' else '93')
    for row in result.get('items', []):
        ui.detail('Action', row['action'] + (' ' + row['key'] if 'key' in row else ''))
        for key in ('source', 'target'):
            if key in row: ui.resource_detail(key.title(), row[key])
    if 'refresh' in result: render_refresh(ui, result['refresh'])
    for group, entries in result.get('config', {}).items():
        if not entries: continue
        ui.emit(); ui.heading(group.title())
        if group == 'files' and isinstance(entries, list):
            render_value(ui, 'files', entries)
            continue
        for name, value in entries.items():
            if group == 'files': ui.detail(name,str(len(value))+' resources; dots config get files.'+name)
            else: render_value(ui,name,value,group+'.')
    if 'value' in result:
        ui.emit(); render_value(ui,result['key'],result['value'])
    if result.get('transaction'):
        ui.detail('Transaction', result['transaction'])
        ui.detail('Undo', 'dots files undo ' + result['transaction'])


from help_adapters import HelpArgumentParser


class ConfigParser(HelpArgumentParser):
    def error(self, message):
        ui = Presentation(sys.stderr)
        ui.heading('Dots config')
        ui.detail_spans('Error', [(message, '91')])
        ui.detail('Help', 'dots help config')
        raise SystemExit(2)


def main(argv=None):
    parser = ConfigParser(description=__doc__)
    parser.add_argument('action', nargs='?', choices=['browse','list','get','set','unset','path','check','migrate','explain','refresh','import'])
    parser.add_argument('operands', nargs='*')
    parser.add_argument('--profile')
    from style_catalog import APPS
    parser.add_argument('--app', action='append', metavar='APP',
                        help='Select an application for list or a consumer for explain')
    from config_values import CONFIG_LIST_VIEWS
    views = parser.add_mutually_exclusive_group()
    views.add_argument('--view', choices=CONFIG_LIST_VIEWS)
    views.add_argument('--tree', dest='view', action='store_const', const='tree')
    views.add_argument('--classic', dest='view', action='store_const', const='classic')
    highlights = parser.add_mutually_exclusive_group()
    highlights.add_argument('--highlights', choices=('simple', 'all'), help='Select the Neovim highlight inventory')
    highlights.add_argument('--all-highlights', dest='highlights', action='store_const', const='all',
                            help='Show all native Neovim highlights')
    parser.add_argument('--no-refresh', action='store_true')
    parser.add_argument('--query', help='Initial browser search')
    parser.add_argument('--client', help='Initiating tmux client')
    parser.add_argument('--defaults', action='store_true', help='Inspect or edit shared visual, formatting and application defaults')
    for option in ('json','json-value','dry-run','apply','yes'):
        parser.add_argument('--'+option, action='store_true')
    parser.add_argument('--layout', nargs='?', const=True, choices=('unified',),
                        help='Separate legacy preferences, or consolidate them with --layout unified')
    parser.add_argument('--keys', action='store_true', help='Migrate legacy configuration key names')
    parser.add_argument('--all-profiles', action='store_true', help='Migrate every declared profile')
    args = parser.parse_intermixed_args(argv)
    if args.highlights and args.action not in (None, 'list', 'get', 'set', 'browse'):
        parser.error('--highlights and --all-highlights require config list, get, set or browse')
    args.highlights = args.highlights or ('all' if args.json else 'simple')
    if args.view is not None and args.action != 'list':
        parser.error('--view, --tree and --classic require config list')
    apps = args.app or []
    if args.action == 'list' and len(set(apps)) > 1:
        parser.error('select one configuration application per list')
    args.app = apps[-1] if apps else None
    args.key=args.operands[0] if args.operands else None
    args.value=args.operands[1] if len(args.operands)>1 else None
    if args.action=='list':
        from config_sections import list_filters
        try:
            args.app, args.categories = list_filters(args.operands, args.app)
        except ValueError as error:
            parser.error(str(error))
        args.key=args.value=None
    elif len(args.operands)>2:parser.error('too many arguments')
    from config_keys import internal,canonical
    if (args.keys or args.layout or args.all_profiles) and args.action!='migrate':parser.error('--keys/--layout/--all-profiles require migrate')
    if args.all_profiles and (not (args.keys or args.layout) or args.profile):parser.error('--all-profiles requires --keys or --layout and no --profile')
    automatic = args.action is None
    args.action = args.action or 'list'
    guided = args.value is None and (args.action == 'set' or args.action == 'get' and args.key is None)
    if guided:
        from interaction import terminal
        guided = (not (args.json or args.dry_run or args.json_value or args.apply or args.yes)
                  and (terminal() or os.name != 'nt' and os.environ.get('DOTS_MENU_CONTEXT'))
                  and os.environ.get('TERM') != 'dumb')
    if (args.query is not None or args.client) and not (automatic or args.action == 'browse'):
        parser.error('--query and --client require browse')
    if args.dry_run and args.action == 'browse': parser.error('--dry-run requires an explicit config edit')
    if args.action in ('get','set','unset','explain') and not args.key and not guided: parser.error('a key is required')
    if (args.value is not None) != (args.action == 'set') and not guided: parser.error('set requires a value; other actions take no value')
    if args.key and args.action not in ('get','set','unset','path','explain','import'): parser.error('unexpected key')
    if args.apply or args.yes:
        if args.action not in ('migrate','import') or not args.apply or not args.yes: parser.error('migration apply requires --apply --yes')
    if args.json_value and args.action != 'set': parser.error('--json-value requires set')
    if args.app is not None:
        if automatic or args.action not in ('list', 'explain'):
            parser.error('--app requires list or explain')
        if args.action == 'explain' and any(app not in (*APPS, 'termux') for app in apps):
            parser.error('unknown configuration consumer; choose '+', '.join((*APPS, 'termux')))
    if args.no_refresh and args.action not in ('set','unset','migrate','import'): parser.error('--no-refresh requires a preference edit')
    if args.action == 'refresh' and (args.profile or args.defaults): parser.error('refresh uses the active profile')
    if args.defaults and args.profile: parser.error('--defaults and --profile are mutually exclusive')
    if args.defaults and args.action == 'migrate' and (args.layout != 'unified' or args.all_profiles):
        parser.error('--defaults requires migrate --layout unified without --all-profiles')
    root = checkout()
    selected = context(root, args.profile)
    if not selected['layers'] and not args.defaults: raise ValueError('no profile definition in this checkout')
    requested_key = args.key
    if args.action != 'migrate':
        from preference_files import require_current_layout
        require_current_layout(root, selected, defaults=args.defaults)
    if args.action in ('get', 'explain') and args.key in ('icon', 'icons', 'colors', 'settings', 'formatting'):
        mode = args.highlights if args.action == 'get' else 'all'
        config, _ = full_config(root, selected, defaults=args.defaults, categories=(args.key,), highlights=mode)
        if args.key == 'colors' and 'color_groups' in config:
            config['colors']['nvim'] = {'color_groups': config['color_groups']['nvim'], 'colors': config['colors'].get('nvim', {})}
        report = dict(schema=1, profile='defaults' if args.defaults else selected['current'])
        if args.action == 'explain':
            report['constraints'] = dict(type='object')
        print_value(report, args.key, config.get(args.key, {}), args.json)
        return 0
    if args.key and args.action != 'import':
        from config_namespace import resolve_request
        args.key, view = resolve_request(root, selected, args.key, args.action, defaults=args.defaults,
                                         value=args.value, highlights=args.highlights if args.action == 'get' else 'all')
        if view is not None:
            if args.action == 'explain' and not args.json:
                from config_color_names import active_names, key_value
                ui = Presentation()
                names = active_names(view['profile']) if ui.human else {}
                render(dict(view, key=requested_key, value=key_value(names, requested_key, view['value'])), ui)
            else:
                print_value(view, args.key, view['value'], args.json, spelling=requested_key)
            return 0
        args.key = internal(args.key)
    if args.keys and args.layout: parser.error('--keys and --layout are mutually exclusive')
    if args.action=='import' or args.action=='migrate' and args.layout:
        from config_transfer import run
        return run(root,selected,args)
    if args.action=='migrate' and args.keys:
        from config_migration import KeyPlan, LayoutReviewError
        try:
            plan=KeyPlan(root,selected,all_profiles=args.all_profiles)
        except LayoutReviewError as error:
            if not args.json: raise
            print(json.dumps(dict(schema=1, status='blocked', problems=error.problems)))
            return 1
        preview=args.dry_run or not args.apply
        result=dict(schema=1,profile=selected['current'],path=str(root),status='preview',items=plan.items)
        if not preview:
            applied=plan.apply();result.update(status=applied['status'],transaction=applied.get('id'))
        print(json.dumps(result)) if args.json else render(result)
        return 0
    implicit_shared = not args.profile and not args.defaults and args.key != 'files' and not (args.key or '').startswith(('apps.wttr','apps.pkgs','apps.codex','environment.','files.','profile.'))
    from interaction import terminal
    browser_intent=(args.action=='browse' and not args.json) or (automatic and terminal() and not args.json)
    preference_destination=args.action=='path' and (not args.key or args.key=='config.json' or args.key.startswith(('apps.','formatting.','colors','icons','settings.','DOTS_')))
    if implicit_shared and (args.action in ('set','unset') or preference_destination or browser_intent): args.defaults=True
    if guided and args.key is not None:
        from config_menu import browse
        return browse(root, selected, args)
    native_app = next((app for app in ('wttr','pkgs','codex') if args.key == 'apps.'+app or (args.key or '').startswith('apps.'+app+'.')), None)
    native_key = native_app is not None
    if native_key:
        if selected.get('override') and args.profile and args.action in ('set','unset'):
            raise ValueError(native_app+' has no named override file, omit --profile for active native edits')
        if args.defaults:raise ValueError(native_app+' uses its active native file; --defaults does not apply')
        if native_app == 'pkgs':
            from config_pkgs import Native,NativePlan
        elif native_app == 'codex':
            from config_codex import Native,NativePlan
        else:
            from config_wttr import Native,NativePlan
        native=Native(root,selected)
        activation = __import__('codex_toast').ACTIVATION if native_app=='codex' else 'next invocation'
        result=dict(schema=1,profile=selected['current'],path=str(native.original))
        if args.action in ('get','explain'):
            resolved=native.resolve(args.key)
            if args.action == 'explain':
                from importlib import import_module
                constraints=import_module('config_'+native_app).constraints
                result.update(constraints=constraints(args.key), activation=activation)
                if resolved.get('inherited_from'):
                    result['inherited_from']=resolved['inherited_from']
            print_value(dict(result,source=resolved['source']),args.key,resolved['value'],args.json,spelling=requested_key)
            if args.action == 'explain' and not args.json:
                from config_values import constraint_details
                ui=Presentation()
                for label,value in constraint_details(result['constraints']): ui.detail(label,value)
                if resolved.get('inherited_from'):ui.detail('Inherited from',resolved['inherited_from'])
                ui.detail('Source',resolved['source']);ui.detail('Activation',activation)
        elif args.action=='path':print(json.dumps(result) if args.json else native.original)
        elif args.action in ('set','unset'):
            plan=NativePlan(root,selected);plan.edit(args.key,args.value,args.action=='unset',args.json_value)
            result.update(status='preview',items=public_items(plan.items))
            if not args.dry_run:
                applied=plan.apply(args.action);result.update(status=applied['status'],transaction=applied.get('id'))
                result['refresh']=dict(status='complete',reason=activation if native_app=='codex' else native_app+' reads this native file on its next invocation',consumers=[])
            if args.json:print(json.dumps(result))
            else:render(result)
        else:raise ValueError('unsupported native application configuration action')
        return 0
    if not args.json and not args.dry_run and (automatic or args.action == 'browse' or guided):
        from interaction import terminal
        if args.action == 'browse' or guided or terminal() and os.environ.get('TERM') != 'dumb':
            from config_menu import browse
            return browse(root, selected, args)
    if args.action == 'explain' and args.key.split('.',1)[0] in ('formatting','apps'):
        from config_values import Controls, constraints, constraint_details,activation
        controls=Controls(root,selected,defaults=args.defaults)
        resolved=control_query(controls, args.key)
        from config_keys import description, public_value
        resolved['value'] = public_value(args.key, resolved['value'])
        for declaration in resolved['declarations']:
            declaration['value'] = public_value(args.key, declaration['value'])
        spec = constraints(controls.defaults, args.key)
        if not spec and isinstance(resolved['value'], dict):
            spec = dict(type='object')
        result=dict(schema=1,key=requested_key,description=description(args.key),profile='defaults' if args.defaults else selected['current'],
                    constraints=spec,**resolved)
        result['consumer'],result['activation']=activation(args.key)
        from preference_files import preference_path
        directory = Path(selected['layers'][-1]['root']) if args.profile else root/'default'
        result['destination']=str(preference_path(directory, args.key, root))
        if args.key == 'apps.menu' or args.key.startswith('apps.menu.'):
            result['activation'] = 'next popup'
        if args.key == 'apps.fonts' or args.key.startswith('apps.fonts.'):
            result['activation'] = 'next Fonts invocation or popup'
        if args.key == 'apps.wiki' or args.key.startswith('apps.wiki.') or args.key.startswith('formatting.apps.wiki.'):
            result['activation'] = 'next Wiki invocation or popup'
        if args.key == 'apps.setup' or args.key.startswith('apps.setup.'):
            result['activation'] = 'next setup invocation'
        if args.key == 'apps.cli' or args.key.startswith('apps.cli.'):
            result['activation'] = 'next invocation'
        if args.key == 'apps.cli.markdown_viewer':
            from markdown_viewer import availability
            result['activation'] = 'next document view; no theme publication or reload'
            result['available_viewers'] = availability()
        if args.key.startswith('formatting.apps.cli.'):
            result['activation'] = 'next invocation'
        if args.key.startswith('formatting.apps.menu.'):
            result['activation'] = 'next popup'
        if args.key.startswith('apps.fzf'):
            from fzf_config import picker_options
            _,ignored=picker_options(Controls(root,selected,defaults=args.defaults).values['apps'].get('fzf',{}))
            result['picker_ignored']=ignored
        if args.json:print(json.dumps(result,ensure_ascii=True))
        else:
            ui=Presentation();ui.heading('Effective configuration')
            key = public_key(args.key)
            from config_color_names import active_names, key_value
            names = active_names(result['profile']) if ui.human else {}
            render_value(ui,key,key_value(names, key, resolved['value']))
            ui.detail('Purpose',result['description'])
            show_window_example(ui,args.key,root,selected,args.defaults,controls)
            ui.detail('Consumer',result['consumer']);ui.detail('Destination',result['destination'])
            ui.detail('Source',resolved['source'] or 'Not configured')
            if resolved.get('inherited_from'):
                ui.detail('Inherited from', resolved['inherited_from'])
            for label, value in constraint_details(result['constraints']): ui.detail(label, value)
            if result.get('activation'):ui.detail('Activation',result['activation'])
            if result.get('available_viewers'):ui.detail('Available viewers',result['available_viewers'])
            for ignored in result.get('picker_ignored',[]):ui.detail('Picker-owned',ignored)
        return 0
    if args.action == 'explain':
        from config_refresh import explain
        result = explain(args.key, root, selected, args.defaults, args.app)
        if not args.profile:
            from preference_files import preference_path
            for row in result['consumers']:row['destination']=str(preference_path(root/'default', args.key, root))
        result['key'] = requested_key
        for row in result['consumers']:
            if 'canonical_key' in row:
                row['canonical_key'] = public_key(row['canonical_key'])
            for declaration in row['declarations']:
                declaration['key'] = public_key(declaration['key'])
        if args.json: print(json.dumps(result, ensure_ascii=True))
        else:
            ui = Presentation(); ui.heading('Effective configuration'); ui.detail('Key', result['key'])
            from config_color_names import active_names, key_value
            names = active_names(result['profile']) if ui.human else {}
            for row in result['consumers']:
                ui.emit(); ui.detail('Consumer', row['app'] or 'none')
                ui.detail('Purpose', row['description'])
                if row.get('supported'):
                    show_window_example(ui,args.key,root,selected,args.defaults)
                from config_values import constraint_details
                for label,value in constraint_details(row['constraints']):ui.detail(label,value)
                ui.detail('Destination',row['destination'])
                render_value(ui, 'Effective', key_value(names, requested_key, row['value'])); ui.detail('Source', row['source'] or 'Not configured')
                if 'resolved_color' in row:ui.detail('Resolved color',row['resolved_color'])
                if 'fallback' in row:ui.detail('Fallback',row['fallback'])
                ui.detail('Refresh', row['refresh'])
                for declaration in row['declarations']:
                    ui.detail('Declared', declaration['key']+' · '+declaration['source'])
        return 0
    if args.action == 'refresh':
        from config_refresh import refresh
        result = refresh(root, dry=args.dry_run)
        if args.json: print(json.dumps(result, ensure_ascii=True))
        else: render_refresh(Presentation(), result)
        return int(result['status']=='failed' or any(isinstance(row,dict) and row.get('status')=='failed' for row in result.get('consumers',[])))
    layer = selected['layers'][-1] if selected['layers'] else None
    path = root/'default' if args.defaults else Path(layer['root'])/'profile.json'
    result = dict(schema=1, profile='defaults' if args.defaults else layer['id'], path=str(path))
    if args.action == 'list' or args.action == 'browse' and args.json:
        from config_namespace import UnknownConfigApp
        try:
            return run_listing(result, args, root, selected)
        except UnknownConfigApp:
            parser.error('unknown configuration category or application: '+args.app)
    group, _, style_key = (args.key or '').partition('.')
    is_style = group in ('icons','colors')
    is_control = group in ('formatting','apps')
    is_setting = group=='settings' or (args.key or '').startswith('DOTS_')
    if args.defaults and args.action in ('get','set','unset') and not (is_style or is_control or is_setting):
        parser.error('--defaults supports shared settings, application preferences, colors, icons and formatting')
    if args.action == 'get':
        from config_values import Controls, lookup, parts, MISSING, merge
        from config_keys import document
        from preference_files import preference_path
        directory = root/'default' if args.defaults else Path(layer['root'])
        if is_control:
            controls = Controls(root, selected, defaults=args.defaults)
            resolved = control_query(controls, args.key)
            value = resolved['value']
            if resolved['source'] and not resolved['declarations']:
                result['source'] = resolved['source']
            result['path'] = (resolved['declarations'][-1]['source'] if resolved['declarations']
                              else str(preference_path(directory, args.key, root)))
        elif is_style:
            styles = Styles(root, selected, defaults=args.defaults)
            result['path'] = str(styles.path(group))
            # Some typed controls share the public color tree (e.g. menu
            # entries). Their scalar keys already route to the typed owner.
            from style_catalog import supported
            scalar = style_key and (supported(group, style_key) or style_key in styles.values[group])
            if scalar:
                value = styles.resolve(group, style_key)['value']
            else:
                controls = Controls(root, selected, defaults=args.defaults)
                typed = lookup(document(controls.values), parts(canonical(args.key)), MISSING)
                try:
                    value = style_value(styles, group, style_key)
                except ValueError:
                    if typed is MISSING:
                        raise
                    value = typed
                    result['path'] = str(controls.paths[-1])
                if isinstance(value, dict) and isinstance(typed, dict):
                    value = merge(value, typed)
        else:
            group, key = key_parts(args.key)
            if group == 'settings':
                from profile_config import settings as resolved_settings
                row = resolved_settings(root, selected, defaults=args.defaults).get(key)
                if row is None and key not in schema() and key != 'files.backup':
                    raise ValueError('key is not configured in this profile or its parents')
                if row:
                    value, result['path'] = row['value'], row['source']
                else:
                    value = False if key == 'files.backup' else schema()[key][1]
                    result['path'] = str(preference_path(directory, args.key, root))
            elif group == 'profile':
                owner = platform_leaf(selected)
                value = owner.get('alias')
                result['path'] = str(Path(owner['root'])/'profile.json')
            elif group == 'files':
                if any(isinstance(item.get('files'), list) for item in selected['layers']):
                    from profile_config import file_rows
                    files = {identity: row for identity, _, row in file_rows(root, selected)}
                    value = list(files.values()) if not key else files.get(key) or [
                        row for identity, row in files.items() if identity.split(':', 1)[0] == key]
                    if key and not value:
                        raise ValueError('no file mapping matches ' + key)
                else:
                    files = {}
                    for item in selected['layers']:
                        files.update(item.get('files', {}))
                    if key and key not in files:
                        raise ValueError('key is not configured in this profile or its parents')
                    value = files[key] if key else files
            else:
                raise ValueError('unknown configuration key: ' + args.key)
        print_value(result, args.key, value, args.json, spelling=requested_key)
        return 0
    if args.action == 'path':
        if group in ('files','profile','environment') and (args.key in ('environment','files') or '.' in args.key):
            if args.defaults: raise ValueError('structural configuration belongs to a profile')
            owner = platform_leaf(selected) if group == 'profile' else layer
            path=Path(owner['root'])/'profile.json'
        elif not args.key or is_control or is_setting or is_style:
            from preference_files import preference_path
            directory = root/'default' if args.defaults else Path(layer['root'])
            path=preference_path(directory, args.key or '', root)
        elif args.key:
            name = Path(args.key+'.toml' if args.key in ('icons','colors') else args.key)
            if not name.parts or name.is_absolute() or '..' in name.parts or any(ord(c)<32 for c in str(name)): raise ValueError('invalid configuration name')
            path = (root/'default' if args.defaults else legacy_directory() if name.parts[0] == 'themes' else path.parent) / name
        print(json.dumps(dict(result, path=str(path)))) if args.json else print(path)
        return 0
    if args.action in ('set','unset','migrate'):
        before = None
        if (is_style or is_control) and not args.no_refresh and not args.dry_run:
            from config_refresh import effective
            before = effective(root)
        if is_style:
            plan = StylePlan(root, selected, group, args.defaults)
            plan.edit(style_key, args.value, args.action == 'unset', args.json_value)
            result['path'] = str(plan.path)
        elif is_setting:
            plan=SettingsPlan(root,selected,args.defaults)
            plan.edit(args.key,args.value,args.action=='unset',args.json_value)
            result['path']=str(plan.path)
        elif is_control:
            plan=ControlPlan(root,selected,args.defaults)
            plan.edit(args.key,args.value,args.action=='unset',args.json_value)
            result['path']=str(plan.path)
        else:
            if args.action == 'migrate' and selected.get('override'):
                raise ValueError('migrate legacy files to the platform profile using --profile ' + selected['base_current'])
            plan = Plan(root, selected)
            if args.action == 'migrate': plan.migrate()
            else: plan.edit(args.key, args.value, args.action == 'unset', args.json_value)
            plan.finish()
        preview = args.dry_run or (args.action == 'migrate' and not args.apply)
        result.update(status='preview' if preview else 'unchanged', items=public_items(plan.items))
        if preview and (is_style or is_control) and not args.no_refresh:
            from config_refresh import preview_save
            result['refresh'] = preview_save(root, plan)
        if not preview:
            applied = plan.apply(args.action)
            result.update(status=applied['status'], transaction=applied.get('id'))
            if before is not None:
                from style_config import current
                from config_refresh import after_save
                current.cache_clear()
                from config_values import current as controls_current
                controls_current.cache_clear()
                result['refresh'] = after_save(root, before)
    elif args.action == 'check':
        from config_values import Controls, validate_effective
        from profile_config import settings as resolved_settings
        styles = Styles(root, selected, defaults=args.defaults)
        controls = Controls(root, selected, defaults=args.defaults)
        if not args.defaults: validate(root, selected, read_json(path))
        resolved_settings(root,selected,defaults=args.defaults)
        validate_effective(controls.values,controls.defaults,styles,selected['facts']['platform'])
        result['status'] = 'valid'
    else:
        raise ValueError('unsupported configuration action: ' + args.action)
    print(json.dumps(result, ensure_ascii=True)) if args.json else render(result)
    return int(result.get('refresh',{}).get('status') == 'failed' or any(isinstance(row,dict) and row.get('status')=='failed' for row in result.get('refresh',{}).get('consumers',[])))


if __name__ == '__main__':
    try: sys.exit(main())
    except (ValueError, OSError, KeyError, TypeError) as error:
        ui = Presentation(sys.stderr)
        ui.emit(ui.paint('dots config: ' + str(error), '91')); sys.exit(1)
    except KeyboardInterrupt: sys.exit(130)
