"""Literal profile configuration shared by commands, catalogs and native adapters."""
import json
import os
from pathlib import Path
import re
import sys

LIB = Path(__file__).resolve().parent
SETTING_PATTERNS = {'bool': r'[01]', 'style': r'auto|always|never',
                    'suggestions': r'deja|autosuggestions|none',
                    'id': r'[a-z][a-z0-9_]*(?:-[a-z0-9_]+)*'}


def checkout(root=None):
    return Path(root or os.environ.get('DOTS') or LIB.parents[1]).resolve()


def schema(root=None):
    lib = LIB if root is None else Path(root) / 'lib/dots'
    return {key: (kind, default, description) for key, kind, default, description in
            (line.split('\t', 3) for line in (lib / 'shell/settings.tsv').read_text().splitlines())}


def validate_settings(values, *, kinds=None):
    if not isinstance(values, dict):
        raise ValueError('profile settings must be an object')
    if not values: return
    if kinds is None: kinds = schema()
    for key, value in values.items():
        if key == 'files.backup':
            if type(value) is not bool: raise ValueError('files.backup must be a boolean')
        elif key not in kinds or not isinstance(value, str) or not re.fullmatch(SETTING_PATTERNS[kinds[key][0]], value):
            raise ValueError('invalid Dots setting: ' + key)


def context(root=None, identity=None):
    from profiles import resolve
    from profile_overrides import scoped
    if identity is not None:
        from profile_views import selected
        return scoped(selected(checkout(root), identity))
    return scoped(resolve(checkout(root)))


def legacy_directory():
    from files.file_platform import config_root
    return config_root() / 'dots'


def directory(root=None, identity=None):
    from profile_overrides import structural
    selected = structural(context(root, identity))
    return Path(selected['layers'][-1]['root']) if selected['layers'] else legacy_directory()


def config_path(name, root=None, *, write=False):
    """Resolve the most specific existing input; never relocate themes or state."""
    relative = Path(name)
    if relative.is_absolute() or '..' in relative.parts or not relative.parts:
        raise ValueError('invalid configuration name')
    if relative.parts[0] == 'themes':
        return legacy_directory() / relative
    from profiles import resolve
    selected = resolve(checkout(root), override=None)
    if write and selected['layers']:
        return Path(selected['layers'][-1]['root']) / relative
    for layer in reversed(selected['layers']):
        path = Path(layer['root']) / relative
        if path.exists() or path.is_symlink(): return path
    legacy = legacy_directory() / relative
    if relative == Path('theme-plugins.json') and not (legacy.exists() or legacy.is_symlink()):
        for layer in reversed(selected['layers']):
            fallback = Path(layer['root']) / 'theme-plugins.default.json'
            if fallback.exists() or fallback.is_symlink(): return fallback
    return legacy


def configured_projects(config=None):
    roots = [Path(os.environ.get('DOTS') or Path(__file__).resolve().parents[2])]
    config = Path(config) if config is not None else config_path('projects.json')
    if config.exists():
        data = json.loads(config.read_text())
        if (not isinstance(data, dict) or type(data.get('schema')) is not int or data['schema'] != 1
                or set(data) - {'schema', 'roots', 'projects'}):
            raise ValueError('invalid project configuration')
        for key in ('roots', 'projects'):
            values = data.get(key, [])
            if not isinstance(values, list):
                raise ValueError('invalid project configuration')
            for value in values:
                if not isinstance(value, str) or '\0' in value or not Path(value).expanduser().is_absolute():
                    raise ValueError('invalid configured project path')
                if key == 'projects':
                    roots.append(Path(value).expanduser())
    return tuple(root.resolve() for root in roots if root.is_dir())


def settings(root=None, selected=None, *, defaults=False, replacements=None, kinds=None):
    from preference_files import layers, setting_layers
    from profile_overrides import scoped
    root = checkout(root)
    result = {}
    scopes = [(root/'default', None)]
    if not defaults:
        scopes.extend((Path(layer['root']), layer) for layer in scoped(selected or context(root))['layers'])
    if replacements:
        inputs = ((path, data.get('settings', {})) for directory, layer in scopes
                  for path, data in layers(directory, layer, replacements))
    else:
        inputs = (row for directory, layer in scopes for row in setting_layers(directory, layer))
    for path, values in inputs:
        if values and kinds is None: kinds = schema()
        validate_settings(values, kinds=kinds)
        result.update({key: dict(value=value, source=str(path)) for key,value in values.items()})
    return result


def read_env(path, *, kinds=None):
    """Compatibility settings input; no shell evaluation and no value diagnostics."""
    values = {}
    if not path.exists(): return values
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        line = line.strip()
        if not line or line.startswith('#'): continue
        key, sep, value = line.partition('=')
        key, value = key.strip(), value.strip()
        if not sep or key in values: raise ValueError('invalid or repeated Dots setting')
        if len(value) >= 2 and value[0] in "\"'" and value[-1] == value[0]: value = value[1:-1]
        values[key] = value
    validate_settings(values, kinds=kinds)
    return values


def file_rows(root, selected):
    """Yield effective mappings with their qualified ID and declaring profile."""
    from profile_overrides import scoped
    selected = scoped(selected)
    if any(isinstance(layer.get('files'), list) for layer in selected['layers']):
        from files.catalog import Catalog
        catalog = Catalog(checkout(root), selected['facts']['platform'], profile=selected)
        owners = {s['id']: s for s in catalog.sources}
        effective = {}
        for layer in selected['layers']:
            declarations = layer.get('files', {})
            if isinstance(declarations, list):
                checked = {}
                pairs = ((row, *catalog.source_location(row['source'], layer, checked))
                         for row in declarations)
            else:
                groups = catalog.layer_groups(layer)
                # Legacy groups replace the owner's entire ordered array.
                effective = {k: v for k, v in effective.items() if k[0] not in groups}
                pairs = ((row, Path(owners[owner]['root']) / row['source'], owners[owner])
                         for owner, rows in groups.items() for row in rows)
            for row, path, source in pairs:
                # Overriding a qualified ID keeps its original position.
                effective[source['id'], row['id']] = row, path, layer
        for key, (row, path, layer) in effective.items():
            spec = row['source']
            if not isinstance(layer['files'], list) or (spec.startswith('${PROFILE}/') and
                                                      layer['id'] != selected['current']):
                # The effective list must remain portable if saved into the leaf.
                spec = catalog.source_spec(path)
            yield ':'.join(key), layer, dict(row, source=spec)
        return
    groups = {}
    for layer in selected['layers']:
        groups.update({owner: (layer, rows) for owner, rows in layer.get('files', {}).items()})
    for owner, (layer, rows) in groups.items():
        for row in rows:
            yield owner + ':' + row['id'], layer, row


def keys(root=None, identity=None, *, defaults=False, app=None, native=True):
    result = set(schema()) | {'settings.files.backup', 'profile.alias'}
    selected = context(root, identity or None)
    if selected.get('override'): result.discard('profile.alias')
    for layer in [] if defaults else selected['layers']:
        for group in ('settings', 'environment'):
            result.update(group + '.' + key for key in layer.get(group, {}))
        if isinstance(layer.get('files'), dict):
            result.update('files.' + owner for owner in layer['files'])
    result.add('files')
    from style_config import Styles, APPS
    from style_catalog import supported,known_keys
    from config_keys import canonical, identity_public
    styles=Styles(root,selected,defaults=defaults)
    for group in styles.values:
        result.add(group)
        for key in known_keys(group,styles,app=app):
            if not supported(group, key): continue
            physical = group + '.' + key
            path = (identity_public(physical) or physical).split('.')
            result.update('.'.join(path[:i]) for i in range(1,len(path)+1))
    from config_values import Controls
    result.update(Controls(root,selected,defaults=defaults).keys(nvim=app in (None, 'nvim')))
    if native and app in (None, 'wttr') and not defaults and sys.version_info>=(3,11) and (checkout(root)/'config/wttr/config.toml').is_file() and selected['current']==context(root)['current']:
        from config_wttr import Native
        try: result.update(Native(checkout(root),selected).keys())
        except (OSError,ValueError): pass  # Invalid optional weather input cannot hide core config keys.
    if native and app in (None, 'pkgs') and not defaults:
        try:
            from config_pkgs import Native
            result.update(Native(root or checkout(), selected).keys())
        except (OSError, ValueError, ImportError):
            pass
    if native and app in (None, 'codex') and not defaults and sys.version_info>=(3,11) and (checkout(root)/'config/tmux/codex-alerts.toml').is_file() and selected['current']==context(root)['current']:
        from codex_notifications import KEYS
        result.update(KEYS)
    return sorted({canonical(key) for key in result})


def formatting_rows(root=None, selected=None, *, controls=None):
    from config_values import Controls
    controls=controls if controls is not None else Controls(root,selected)
    values=controls.values.get('formatting',{}).get('apps',{}).get('cli',{})
    return [('__format.'+key,str(value),'formatting') for key,value in values.items()
            if key in ('indent','label_width','label_gap','alignment','indent_style','tab_width')]


def help_rows(root=None, selected=None, *, styles=None, controls=None):
    """Project help preferences once as inert literal records for shell adapters."""
    from help_presentation import HelpStyles
    return HelpStyles(root,selected=selected,styles=styles,controls=controls).rows()


def main(args):
    if args and args[0] == '__keys':
        for key in keys(identity=args[1] if len(args) > 1 else None): print(key)
        return
    if args == ['__settings']:
        selected = context()
        print('__path\t' + str(directory()) + '\tprofile')
        for key, row in settings(selected=selected).items():
            if key != 'files.backup': print(key + '\t' + row['value'] + '\t' + row['source'])
        from style_config import Styles
        from config_values import Controls
        styles=Styles(selected=selected)
        controls=Controls(selected=selected)
        for row in styles.rows(): print('\t'.join(row))
        for row in formatting_rows(selected=selected,controls=controls): print('\t'.join(row))
        for row in help_rows(selected=selected,styles=styles,controls=controls): print('\t'.join(row))
        from completion_preferences import rows as completion_rows
        for row in completion_rows(styles=styles,controls=controls): print('\t'.join(row))
        from cli_preferences import rows
        for row in rows(controls): print('\t'.join(row))
    elif args == ['__style-inputs']:
        from style_config import Styles
        from config_values import Controls
        from theme_styles import NVIM_INPUTS
        for path in [*Styles().paths, *Controls().paths, *NVIM_INPUTS, LIB/'preference_files.py', LIB/'style_config.py', LIB/'theme_styles.py', LIB/'style_catalog.py', LIB/'config_values.py',LIB/'config_keys.py',LIB/'keys'/'model.py',LIB/'tmux_config.py',LIB/'tmux_controls.py',checkout()/'config/tmux/tmux.conf', checkout()/'default/config.json', LIB/'resources.tsv', checkout()/'config/gitmux/gitmux.conf']:
            if path.is_file(): print(path)
    elif len(args) >= 2 and args[0] == '__paths':
        for name in args[1:]: print(config_path(name))
    elif len(args) == 2 and args[0] == '__path':
        print(config_path(args[1]))
    elif args == ['__settings-json']:
        selected = context()
        path = Path(selected['layers'][-1]['root']) / 'config.json' if selected['layers'] else legacy_directory() / 'config.env'
        print(json.dumps(dict(settings=settings(selected=selected), path=str(path)), ensure_ascii=True))
    else:
        raise ValueError('invalid internal configuration query')


if __name__ == '__main__':
    try: main(sys.argv[1:])
    except (OSError, ValueError) as error:
        print('dots config: ' + str(error), file=sys.stderr); sys.exit(1)
