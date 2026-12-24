"""Unified application preferences and compatible split preference files.

The small literal TOML dialect also works on Python 3.9. The reserved [controls]
section stores canonical Config keys; { inherit = true } declares a nullable
control, and {} declares an extensible empty map. No expressions are evaluated.
"""
import copy
from functools import lru_cache
import json
from pathlib import Path
import re

GROUPS = ('settings', 'apps', 'formatting', 'colors')
FILES = ('config.json', 'colors.toml', 'icons.toml')
LIMIT = 2 * 1024 * 1024


def text(path):
    path = Path(path)
    if not path.exists() and not path.is_symlink(): return ''
    if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError('preferences require a bounded regular file: ' + str(path))
    return path.read_text(encoding='utf-8-sig')


def json_document(path):
    return copy.deepcopy(_parsed(text(path)))


@lru_cache(maxsize=16)
def _parsed(raw):
    # A content key notices same-size edits, atomic replacements and newly created
    # inputs. Cached documents stay private so plans can freely edit their copies.
    def unique_fields(pairs):
        values = {}
        for key, value in pairs:
            if key in values and (type(values[key]) is not type(value) or values[key] != value):
                raise ValueError('conflicting duplicate preference field: ' + key)
            values[key] = value
        return values

    data = json.loads(raw, object_pairs_hook=unique_fields) if raw else {'schema': 1}
    schema = data.get('schema') if isinstance(data, dict) else None
    if type(schema) is not int or schema not in (1, 2, 3):
        raise ValueError('invalid preference document')
    if schema in (2, 3) and 'apps' in data:
        shared = {'schema', 'apps', 'settings', 'colors', 'icons'}
        short_groups = {k: v for k, v in data.items() if k not in shared}
        if short_groups or schema == 3:
            # A partially converted file still requires the explicit migration.
            # Compare each overlapping field before either spelling is removed.
            if not isinstance(data['apps'], dict) or 'layout' in short_groups:
                raise ValueError('invalid mixed preference layout')
            legacy = {k: v for k, v in data.items() if k in shared}
            apps = copy.deepcopy(legacy['apps'])
            for app, groups in grouped_document(short_groups)['apps'].items():
                merge_spellings(apps, app, groups, (app,))
            data = {**legacy, 'schema': 2, 'apps': apps}
            schema = 2
    if schema == 3:
        groups = set(data) - {'schema', 'layout'}
        if 'layout' in data and data['layout'] != 'split':
            raise ValueError('unknown preference layout')
        if 'apps' in groups or any(not re.fullmatch(r'[a-z][a-z0-9_-]*', key) for key in groups):
            raise ValueError('invalid schema 3 preference group')
    else:
        groups = GROUPS if schema == 1 else ('settings', 'apps', 'colors', 'icons')
        if set(data) - {'schema', *groups}:
            raise ValueError('invalid preference document')
    if any(not isinstance(data.get(group, {}), dict) for group in groups):
        raise ValueError('preference groups must be objects')
    return data


def control_reference(key, value, *, public):
    """Translate references only in typed color slots, including FZF attribute lists."""
    if not isinstance(value, str) or not ('applications.' in value or '.colors.' in value or value.startswith('colors.')):
        return value
    from config_keys import identity_reference, internal
    from config_values import constraints, parts
    owner = internal(key)
    if parts(owner)[:3] == ('apps', 'fzf', 'colors'):
        return ':'.join(identity_reference(token, public=public) for token in value.split(':'))
    if constraints({}, owner).get('type') == 'color':
        return identity_reference(value, public=public)
    return value


def typed_references(data, *, public):
    """Translate values within supported app controls, leaving other JSON literal."""
    from config_values import leaves, name
    result = data
    for group in ('apps', 'colors', 'formatting'):
        for tail, value in leaves(data.get(group, {})):
            if isinstance(value, str) and ('applications.' in value or '.colors.' in value or value.startswith('colors.')):
                key = name((group, *tail))
                translated = control_reference(key, value, public=public)
                if translated != value:
                    if result is data:
                        result = copy.deepcopy(data)
                    put(result, key, translated)
    return result


class StyleDeclarations(dict):
    """Internal visual fields with the exact identity spelling used by the source."""
    def __init__(self, values=()):
        super().__init__(values)
        self.origins = dict(getattr(values, 'origins', {}))


def private_style_name(group, key):
    """Decode an app-qualified declaration in a split color or icon file."""
    from config_keys import identity_internal
    from config_values import parts, name
    path = parts(key)
    if len(path) >= 2 and path[0] != 'apps' and path[1] in (group, 'icon'):
        identity = identity_internal('apps.' + key)
        if identity:
            return 'apps.' + key
        if path[1] == group and len(path) > 2:
            return name(('apps', path[0], *path[2:]))
    return key


def stored_styles(group, values, *, strict=True):
    from config_namespace import public_key
    from config_keys import identity_internal
    from config_values import name, parts
    result = {}
    for key, value in split_style_values(group, values, public=True, strict=strict).items():
        if identity_internal(key):
            target = public_key(key)
        elif key.startswith('apps.'):
            _, app, *tail = parts(key)
            target = name((app, group, *tail))
        else:
            target = key
        result[target] = value
    return result


def split_style_values(group, values, *, public=False, strict=False):
    """Translate semantic TOML positions independently of native [controls]."""
    from config_keys import identity_internal, identity_public, identity_reference, style_spelling
    result = StyleDeclarations()
    origins = {}
    conflicts = []
    # At equal layer and consumer specificity the newest spelling wins on reads.
    def spelling_order(key):
        old = identity_internal(private_style_name(group, key))
        return 0 if old is None else 2 if identity_public(old) == key else 1

    for key in sorted(values, key=spelling_order):
        physical = private_style_name(group, key)
        internal = identity_internal(physical)
        if internal and internal.partition('.')[0] != group:
            raise ValueError('identity declaration belongs in another preference file: ' + key)
        old = internal or group + '.' + physical
        identity = identity_public(old)
        if public:
            target = identity or style_spelling(group, physical)
        else:
            target = internal.partition('.')[2] if internal else physical
        value = values[key]
        if group == 'colors' and old.rsplit('.', 1)[-1] in ('fg', 'bg'):
            value = identity_reference(value, public=public)
        if strict and target in result and (type(result[target]) is not type(value) or result[target] != value):
            conflicts.append(origins[target] + ' and ' + key + ' -> ' + target)
            continue
        result[target] = value
        origins[target] = key
        if identity:
            result.origins[target] = key if internal else old
    if conflicts:
        raise ValueError('conflicting configuration aliases: ' + ', '.join(conflicts))
    return result


def short_document(document):
    """Move app containers to the root and use the native Neovim group names."""
    shared = {key: value for key, value in document.items() if key not in ('apps', 'schema')}
    result = {'schema': 3, **shared}
    for app, groups in document.get('apps', {}).items():
        if app in ('schema', 'layout', 'settings', 'colors', 'icons', 'apps') or app in result:
            raise ValueError('application collides with a shared preference root: ' + app)
        if 'identity' in groups:
            from config_values import leaves, name
            tail, _ = next(leaves(groups['identity']))
            source = name(('apps', app, 'identity', *tail))
            target = name((tail[1], 'icons', app)) if tail[:1] == ('overrides',) and len(tail) > 1 else app + '.icon'
            raise ValueError(f'unsupported application identity {source} requires reconciliation at {target}')
        if app == 'nvim' and 'colors' in groups:
            colors = dict(groups['colors'])
            native = {'highlights': colors.pop('highlights', {}), 'icon_styles': colors.pop('icon_styles', {})}
            from nvim_catalog import normalize_native
            for group, fields in normalize_native(native).get('highlights', {}).items():
                if group in colors:
                    raise ValueError('Neovim highlight collides with app color: ' + group)
                colors[group] = fields
            groups = {**groups, 'colors': colors}
        result[app] = groups
    return result


def merge_spellings(target, field, value, path):
    """Compare a partially migrated app block against its original spelling."""
    from config_values import name
    if field not in target:
        target[field] = value
    elif isinstance(target[field], dict) and isinstance(value, dict):
        for child, item in value.items():
            merge_spellings(target[field], child, item, (*path, child))
    elif type(target[field]) is not type(value) or target[field] != value:
        key = name(path)
        raise ValueError(f'conflicting configuration aliases: apps.{key} and {key}')


def grouped_document(document):
    """Adapt schema 3 to the field owners used by styles and native consumers."""
    result = {'schema': 2, 'apps': {}}
    for key, groups in document.items():
        if key in ('schema', 'layout'):
            continue
        if key in ('settings', 'colors', 'icons'):
            result[key] = groups
            continue
        if key == 'apps' or not isinstance(groups, dict) or 'identity' in groups:
            raise ValueError('invalid short application preferences: ' + key)
        if key == 'nvim' and 'colors' in groups:
            colors = dict(groups['colors'])
            if 'highlights' in colors or 'icon_styles' in colors:
                raise ValueError('use native highlight names directly under nvim.colors')
            native = {name: colors.pop(name) for name in list(colors) if isinstance(colors[name], dict)}
            groups = {**groups, 'colors': {**colors, 'highlights': native, 'icon_styles': {}}}
        result['apps'][key] = groups
    return result


def unified_document(typed, styles):
    """Encode one layer. Reject conflicting owners before returning a document."""
    from config_keys import document, identity_internal
    from config_namespace import app_field
    from config_values import leaves, name, parts
    from style_catalog import canonical as icon_role, split
    result = {'schema': 2}

    def place(path, value):
        node = result
        for part in path[:-1]:
            node = node.setdefault(part, {})
            if not isinstance(node, dict):
                raise ValueError('overlapping preference keys: ' + name(path))
        key = path[-1]
        if key in node and (type(node[key]) is not type(value) or node[key] != value):
            raise ValueError('conflicting configuration aliases: ' + name(path))
        node[key] = copy.deepcopy(value)

    public = typed_references(document({g: typed[g] for g in GROUPS if typed.get(g)}, strict=True), public=True)
    for path, value in leaves(public):
        if not path:
            continue
        if path[0] == 'settings':
            place(path, value)
        else:
            key = name(path)
            if identity_internal(key):
                raise ValueError('typed preference conflicts with visual configuration: ' + key)
            field = app_field(key)
            if not field:
                if value == {} and path[0] in ('apps', 'formatting'):
                    continue
                raise ValueError('unknown typed preference owner: ' + name(path))
            app, kind, tail = field
            place(('apps', app, kind, *tail), value)
    for group in ('colors', 'icons'):
        for key, value in split_style_values(group, styles.get(group, {}), public=True, strict=True).items():
            if identity_internal(key):
                place(parts(key), value)
                continue
            app, role = split(key)
            relative = parts(icon_role(role) if group == 'icons' else role)
            if app and typed_style(app, group, relative):
                raise ValueError('semantic style overlaps a native control: ' + group + '.' + key)
            place(('apps', app, group, *relative) if app else (group, *relative), value)
    return short_document(result)


def typed_style(app, group, tail):
    """Native map fields and semantic roles can share an app's colors or icons."""
    if app == 'nvim':
        return group == 'icons' or group == 'colors' and tail[:1] in (('highlights',), ('icon_styles',))
    if group != 'colors':
        return False
    if app == 'fzf':
        return len(tail) <= 1
    if app == 'menu':
        from config_keys import MOVES
        from config_values import name
        return tail[:1] == ('entries',) or (tail[:1] == ('popup',) and
            any(public == name(('colors', 'apps', app, *tail)) for _, public in MOVES))
    return False


def unified_values(document, *, strict=False):
    """Decode schema 2 into existing typed values and literal flat style maps."""
    from config_keys import document as translate, identity_internal, MOVES
    from config_namespace import NATIVE_GROUPS
    from config_values import leaves, name, parts, lookup, MISSING
    typed = {'schema': 1}
    styles = {'colors': {}, 'icons': {}}
    if isinstance(document, dict) and document.get('schema') == 3:
        document = grouped_document(document)
    if not isinstance(document, dict) or type(document.get('schema')) is not int or document.get('schema') != 2:
        raise ValueError('expected preference schema 2')
    if set(document) - {'schema', 'settings', 'apps', *styles}:
        raise ValueError('unknown unified preference group')
    if any(not isinstance(value, dict) for key,value in document.items() if key != 'schema'):
        raise ValueError('preference groups must be objects')
    if document.get('settings'):
        typed['settings'] = copy.deepcopy(document['settings'])
    for group in styles:
        if 'apps' in document.get(group, {}):
            raise ValueError('application preferences belong under apps: ' + group)
        for path, value in leaves(document.get(group, {})):
            if path:
                styles[group][name(path)] = value
    for app, groups in document.get('apps', {}).items():
        allowed = {'settings', 'formatting', 'identity', 'icon', *styles}
        if app == 'nvim':
            allowed.add('color_groups')
        if not isinstance(groups, dict) or set(groups) - allowed:
            raise ValueError('unknown application preference group: ' + app)
        for group, values in groups.items():
            if group == 'icon':
                key = name(('apps', app, group))
                if not identity_internal(key) or not isinstance(values, str):
                    raise ValueError('expected an application icon string: ' + key)
                styles['icons'][key] = values
                continue
            if not isinstance(values, dict):
                raise ValueError('application preference groups must be objects: ' + app)
            if group == 'color_groups':
                typed.setdefault('apps', {}).setdefault('nvim', {})['color_groups'] = copy.deepcopy(values)
                continue
            if group == 'identity':
                for tail, value in leaves(values):
                    key = name(('apps', app, group, *tail))
                    owner = identity_internal(key)
                    if not owner:
                        raise ValueError('unknown identity preference: ' + key)
                    styles[owner.partition('.')[0]][key] = value
                continue
            if group in ('settings', 'formatting'):
                if values:
                    if group == 'settings':
                        reserved = {'settings','formatting','colors','icons'} | {k for a,k in NATIVE_GROUPS if a == app}
                        if app == 'nvim':
                            reserved.add('color_groups')
                        if reserved & values.keys():
                            raise ValueError('preference belongs to another application group: ' + app)
                        for tail, _ in leaves(values):
                            key = name(('apps', app, *tail))
                            if identity_internal(key):
                                source = name(('apps', app, group, *tail))
                                raise ValueError('application setting ' + source + ' conflicts with visual configuration ' + key)
                    prefix = ('apps', app) if group == 'settings' else ('formatting', 'apps', app)
                    for old, _ in MOVES:
                        path = parts(old)
                        if path[:len(prefix)] == prefix and lookup(values, path[len(prefix):], MISSING) is not MISSING:
                            raise ValueError('preference belongs to another application group: ' + old)
                    node = typed
                    for part in prefix:
                        node = node.setdefault(part, {})
                    node.update(copy.deepcopy(values))
                continue
            for tail, value in leaves(values):
                if typed_style(app, group, tail):
                    if app == 'menu':
                        path = ('colors', 'apps', app, *tail)
                    elif app == 'nvim' and group == 'colors':
                        path = ('apps', app, *tail)
                    else:
                        path = ('apps', app, group, *tail)
                    put(typed, name(path), value)
                elif tail:
                    key = name(('apps', app, group, *tail))
                    stored = key if identity_internal(key) else name(('apps', app, *tail))
                    if stored in styles[group] and styles[group][stored] != value:
                        raise ValueError('conflicting semantic configuration declarations: ' + key)
                    styles[group][stored] = value
    for group, values in styles.items():
        if strict:
            split_style_values(group, values, public=True, strict=True)
        styles[group] = split_style_values(group, values)
    native = typed.get('apps', {}).get('nvim')
    if native is not None:
        from nvim_catalog import normalize_native
        native = normalize_native(native)
        if not native.get('icon_styles'):
            native.pop('icon_styles', None)
        typed['apps']['nvim'] = native
    return typed_references(translate(typed, public=False, strict=True), public=False), styles


@lru_cache(maxsize=16)
def _decoded(raw):
    return unified_values(_parsed(raw))


def _layer(directory, replacements):
    path = directory/'config.json'
    if path in replacements:
        data = replacements[path]
        if data.get('layout') == 'split':
            return unified_values(data)[0], None
        return (data, unified_values(data) if data.get('schema') in (2, 3) else None)
    raw = text(path)
    data = _parsed(raw)
    if data.get('layout') == 'split':
        return _decoded(raw)[0], None
    return data, _decoded(raw) if data['schema'] in (2, 3) else None


def legacy_inputs(directory):
    if any((directory/f).exists() or (directory/f).is_symlink() for f in FILES[1:]):
        return True
    manifest = text(directory/'profile.json')
    profile = json.loads(manifest) if manifest else {}
    return any(profile.get(group) for group in GROUPS)


def uses_unified(directory, root):
    directory = Path(directory)
    path = directory/'config.json'
    if path.exists() or path.is_symlink():
        data = _parsed(text(path))
        return data['schema'] in (2, 3) and data.get('layout') != 'split'
    if directory == Path(root)/'default' or legacy_inputs(directory):
        return False
    data = _parsed(text(Path(root)/'default'/'config.json'))
    return data['schema'] in (2, 3) and data.get('layout') != 'split'


def preference_path(directory, key, root):
    directory = Path(directory)
    if uses_unified(directory, root):
        return directory/'config.json'
    if key == 'icons' or key.startswith('icons.'):
        return directory/'icons.toml'
    return directory/appearance_file(key)


def style_layers(directory, group, replacements=None, *, strict=False):
    from style_config import read
    directory = Path(directory)
    replacements = replacements or {}
    path = directory/'config.json'
    data, decoded = _layer(directory, replacements)
    if decoded is not None:
        if strict:
            decoded = unified_values(data, strict=True)
        return [(path, StyleDeclarations(decoded[1][group]))]
    path = directory/(group+'.toml')
    values = replacements[path] if path in replacements else read(path)
    if strict:
        split_style_values(group, values, public=True, strict=True)
    return [(path, split_style_values(group, values))]


def style_sections(raw):
    ordinary = []; rows = []; inside = False; seen = False
    for line in raw.splitlines(keepends=True):
        if re.fullmatch(r'\s*\[controls\]\s*(?:#.*)?\n?', line):
            if seen: raise ValueError('duplicate controls table')
            seen = inside = True
            continue
        if line.lstrip().startswith('['): inside = False
        (rows if inside else ordinary).append(line)
    return ''.join(ordinary), ''.join(rows)


def controls(path, *, raw_keys=False):
    from config_values import parts
    result = {}
    origins = {}
    seen = set()
    _, raw = style_sections(text(path))
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith('#'): continue
        try: key, end = json.JSONDecoder().raw_decode(line)
        except ValueError: raise ValueError('typed style keys must be quoted: ' + str(path)) from None
        if not isinstance(key, str) or not line[end:].lstrip().startswith('='):
            raise ValueError('invalid typed style declaration: ' + str(path))
        parts(key)
        raw_value = line[end:].lstrip()[1:].strip()
        if re.fullmatch(r'\{ inherit = true \}\s*(?:#.*)?', raw_value): value = None
        else:
            try: value, end = json.JSONDecoder().raw_decode(raw_value)
            except ValueError: raise ValueError('expected a literal typed style value: ' + str(path)) from None
            if raw_value[end:].strip() and not raw_value[end:].lstrip().startswith('#'):
                raise ValueError('unexpected typed style value suffix')
            if type(value) not in (str, bool, int, dict) or isinstance(value, dict) and value:
                raise ValueError('typed style declarations must be scalar or empty maps')
        source = key
        if source in seen:
            raise ValueError('duplicate typed style key: ' + source)
        seen.add(source)
        owner = private_control(source)
        if appearance_file(owner) != Path(path).name:
            raise ValueError('typed appearance key belongs in another preference file: ' + key)
        if not raw_keys:
            key = owner
            value = stored_control_value(owner, value, public=False)
            if key in result and (type(result[key]) is not type(value) or result[key] != value):
                raise ValueError(f'conflicting typed style declarations: {origins[key]} and {source}')
        origins[key] = source
        result[key] = value
    return result if raw_keys else dict(sorted(result.items(), key=lambda item: len(parts(item[0]))))


def private_control(key):
    from config_namespace import direct_owner
    from config_values import name, parts
    if key.startswith(('apps.nvim.highlights', 'apps.nvim.icon_styles')):
        path = parts(key)
        if path[:3] in (('apps', 'nvim', 'highlights'), ('apps', 'nvim', 'icon_styles')):
            if len(path) == 3:
                return 'apps.nvim.highlights'
            from nvim_catalog import highlight_group, sign_group
            group = sign_group(path[3]) if path[2] == 'icon_styles' else highlight_group(path[3])
            if group is None:
                raise ValueError('unknown Neovim diagnostic icon style: ' + key)
            return name(('apps', 'nvim', 'highlights', group, *path[4:]))
    if key == 'nvim.colors':
        return 'apps.nvim.highlights'
    if key in ('nvim.icons', 'fzf.colors'):
        return 'apps.' + key
    if key.startswith(('apps.', 'colors.apps.', 'formatting.apps.', 'icons.apps.')):
        return key
    return direct_owner(key) or key


def stored_control_value(owner, value, *, public):
    if owner.startswith('apps.nvim.highlights') and owner.endswith('.link') and isinstance(value, str):
        from nvim_catalog import highlight_group
        return highlight_group(value)
    return control_reference(owner, value, public=public)


def require_current_layout(root, selected, *, defaults=False):
    """Give explicit upgrade guidance before operating on retired Config keys."""
    from config_values import lookup, MISSING
    directories = [(Path(root)/'default', {})]
    if not defaults:
        directories.extend((Path(layer['root']), layer) for layer in selected['layers'])
    for directory, layer in directories:
        path = directory/'config.json'
        data = _parsed(text(path))
        legacy_shared = any(lookup(data, key, MISSING) is not MISSING for key in (
            ('icons', 'applications'), ('icons', 'navigation', 'codex'), ('colors', 'icons', 'applications')))
        if ((data['schema'] == 2 or data['schema'] == 1 and any(data.get(k) for k in ('apps','formatting','colors')))
                or any(layer.get(group) for group in ('apps', 'colors', 'formatting'))
                or legacy_shared or data['schema'] != 3 and any((directory/f).is_file() for f in FILES[1:])):
            raise ValueError(f'preferences in {directory} use older keys; preview dots config migrate --keys --all-profiles')


def appearance_file(key):
    from config_keys import canonical, identity_internal
    from config_values import parts
    public=canonical(key) if key else ''
    identity=identity_internal(public)
    if identity:
        return identity.partition('.')[0] + '.toml'
    path=parts(public) if public else ()
    if path[:3]==('apps','nvim','icons'):return 'icons.toml'
    if path[:1]==('colors',) or path[:3] in (('apps','fzf','colors'),('apps','nvim','highlights'),('apps','nvim','icon_styles'),('apps','nvim','color_groups')):
        return 'colors.toml'
    return 'config.json'


def put(doc, key, value):
    from config_values import parts
    node = doc
    for part in parts(key)[:-1]:
        if part in node and not isinstance(node[part], dict): raise ValueError('overlapping preference keys')
        node = node.setdefault(part, {})
    node[parts(key)[-1]] = copy.deepcopy(value)


def overlay(base, other):
    """Declaration merge retaining nulls (unlike effective-value inheritance)."""
    result = copy.deepcopy(base)
    for key, value in other.items():
        result[key] = overlay(result.get(key, {}) if isinstance(result.get(key), dict) else {}, value) if isinstance(value, dict) else copy.deepcopy(value)
    return result


def setting_layers(directory, legacy=None):
    """Shell settings live only in the manifest and JSON owner at each layer."""
    directory = Path(directory)
    path = directory/'config.json'
    data = _parsed(text(path))
    if data['schema'] == 1 and legacy is not None:
        yield directory/'profile.json', legacy.get('settings', {})
    yield path, data.get('settings', {})


def typed_layer(data):
    """Give older inline and split declarations the same native owners as unified data."""
    from config_keys import document
    result = typed_references(document(data, public=False), public=False)
    native = result.get('apps', {}).get('nvim')
    if native is not None and any(key in native for key in ('highlights', 'icon_styles', 'color_groups')):
        from nvim_catalog import normalize_native
        normalized = normalize_native(native)
        if not normalized.get('icon_styles'):
            normalized.pop('icon_styles', None)
        result['apps']['nvim'] = normalized
    return result


def layers(directory, legacy=None, replacements=None):
    directory = Path(directory); replacements = replacements or {}
    result = []
    if legacy is not None:
        path = directory/'profile.json'
        data = replacements.get(path, legacy)
        result.append((path, typed_layer({g: data[g] for g in GROUPS if g in data})))
    path = directory/'config.json'
    data, decoded = _layer(directory, replacements)
    if decoded is not None:
        inputs = [(directory/'profile.json', {})] if legacy is not None else []
        return [*inputs, (path, copy.deepcopy(decoded[0]))]
    data = typed_layer(data)
    if data.get('colors'): raise ValueError('unrecognized typed colors in configuration')
    result.append((path, data))
    for filename in ('colors.toml','icons.toml'):
        path = directory/filename
        values = replacements.get(path)
        # Replacements are complete typed preference documents; Styles uses its
        # own flat replacement map independently.
        if values is None:
            values = {}
            for key, value in controls(path).items(): put(values, key, value)
        result.append((path, typed_layer(values)))
    return result


def combined(directory, legacy=None, replacements=None):
    result = {'schema': 1}
    for _, layer in layers(directory, legacy, replacements):
        result = overlay(result, {g: layer[g] for g in GROUPS if g in layer})
    return result


def partition(data):
    from config_keys import document
    from config_values import leaves, name
    result = {'config.json': {'schema': 1}, 'colors.toml': {}, 'icons.toml': {}}
    public = typed_references(document({g: data[g] for g in GROUPS if g in data}), public=True)
    for path, value in leaves(public):
        if not path: continue
        key = name(path); filename = appearance_file(key)
        if filename == 'config.json': put(result[filename], key, value)
        else: result[filename][key] = value
    return result


def encode_controls(values):
    from config_namespace import public_key
    if not values: return ''
    saved = {}
    for key, value in values.items():
        owner = private_control(key)
        field = public_key(owner)
        item = stored_control_value(owner, value, public=True)
        if field in saved and (type(item) is not type(saved[field]) or item != saved[field]):
            raise ValueError('conflicting typed style declarations for ' + field)
        saved[field] = item
    return '\n[controls]\n' + ''.join(json.dumps(k, ensure_ascii=False) + ' = ' +
        ('{ inherit = true }' if v is None else json.dumps(v, ensure_ascii=False)) + '\n' for k, v in sorted(saved.items()))


def encode_style(path, values, ordinary=None):
    if ordinary is None: ordinary = style_sections(text(path))[0]
    return ordinary.rstrip() + '\n' + encode_controls(values)


def compact(value):
    if not isinstance(value,dict):return value
    result={}
    for key,child in value.items():
        cleaned=compact(child)
        if cleaned!={} or not isinstance(child,dict):result[key]=cleaned
    return result


def unified_operation(path, data, *, sparse=False):
    # Store's literal text operation selects UTF-8 on every platform.
    # Keep the schema marker when deleting it would reactivate legacy overrides.
    if sparse and data == {'schema': 3} and not legacy_inputs(Path(path).parent):
        return dict(path=str(path), delete=True)
    return dict(path=str(path), text=json.dumps(data, ensure_ascii=False, indent=2)+'\n')


def clear_current():
    from config_values import current as controls
    from style_config import current as styles
    styles.cache_clear()
    controls.cache_clear()


def preference_guards(root, selected, defaults=False):
    from files.transactions import digest, parents_safe
    paths = [Path(root)/'default'/name for name in FILES]
    if not defaults:
        if '_selector' in selected: paths.append(Path(selected['_selector']))
        for layer in selected['layers']:
            paths.extend(Path(layer['root'])/name for name in (*FILES, 'profile.json'))
    guards = {}
    for path in paths:
        parents_safe(path)
        guards[str(path)] = digest(path)
    return guards


class PreferencePlan:
    """One retained Store transaction for a scope's preference files."""
    def __init__(self, root, selected, defaults=False):
        from config_values import Controls
        self.root = Path(root); self.selected = selected; self.defaults = defaults
        self.directory = self.root/'default' if defaults else Path(selected['layers'][-1]['root'])
        self.path = self.directory/'config.json'
        self.guards = preference_guards(root, selected, defaults)
        self.controls = Controls(root, selected, defaults=defaults)
        self.legacy = None if defaults else json.loads(text(self.directory/'profile.json'))
        self.unified = uses_unified(self.directory, root)
        self.style_values = {group: {} for group in ('icons', 'colors')}
        if self.unified and self.path.is_file():
            self.style_values = unified_values(json_document(self.path), strict=True)[1]
        self.before = combined(self.directory, self.legacy)
        self.data = copy.deepcopy(self.before)
        self.items = []; self.operations = []; self.replacements = {}

    def check(self):
        from files.transactions import digest
        for path,before in self.guards.items():
            if digest(Path(path))!=before:raise ValueError('configuration changed during preview')

    def finish(self):
        self.check()
        from config_keys import document
        if self.unified:
            path = self.directory/'config.json'
            data = unified_document(self.data, self.style_values)
            self.replacements = {path: data}
            self.operations = []
            previous = json_document(path) if path.exists() else {'schema': 3}
            if data != previous:
                self.operations.append(unified_operation(path, data, sparse=not self.defaults))
            return
        if not self.defaults:
            self.data=compact(self.data)
        pieces = partition(self.data)
        self.operations = []; self.replacements = {}
        # Publish separated declarations before removing their legacy copies.
        for filename in ('colors.toml','icons.toml','config.json'):
            data=pieces[filename]
            path = self.directory/filename
            if filename.endswith('.json'):
                data = {**unified_document(data, {}), 'layout': 'split'}
                self.replacements[path] = data
                if data != json_document(path): self.operations.append(dict(path=str(path), data=data))
            else:
                typed = {}
                for key, value in data.items(): put(typed, key, value)
                self.replacements[path] = document(typed, public=False)
                if data != controls(path): self.operations.append(dict(path=str(path), text=encode_style(path,data)))
        if self.legacy is not None:
            clean = {k:v for k,v in self.legacy.items() if k not in GROUPS}
            self.replacements[self.directory/'profile.json'] = clean
            if clean != self.legacy: self.operations.append(dict(path=str(self.directory/'profile.json'),data=clean))

    def apply(self, action):
        from files.transactions import Store
        from files.file_platform import state_root
        result = Store(state_root()).apply('config-'+action, self.operations, self.guards,
                                           retain=True, catalogs=list(self.replacements))
        if self.operations:
            clear_current()
        return result


class SettingsPlan(PreferencePlan):
    def edit(self, key, value=None, unset=False, json_value=False):
        from profile_config import validate_settings
        self.check()
        name = key[9:] if key.startswith('settings.') else key
        if not unset:
            if json_value: value = json.loads(value)
            elif name=='files.backup' and isinstance(value,str):
                if value not in ('true','false'):raise ValueError('files.backup requires true or false')
                value=value=='true'
            validate_settings({name:value})
        values = self.data.setdefault('settings', {})
        if unset: values.pop(name,None)
        else: values[name] = value
        self.items.append(dict(action='unset' if unset else 'set',key='settings.'+name))
        if compact(self.data)==compact(self.before):
            self.operations, self.replacements = [], {}
            return
        self.finish()
