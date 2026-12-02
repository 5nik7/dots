"""Explicit, journaled key migration; compatible readers never invoke this."""
import json
import re
from pathlib import Path

from config_keys import document
from style_config import read
from files.transactions import Store, digest, parents_safe
from files.file_platform import state_root


def apply_operations(action, operations, guards, catalogs):
    from preference_files import clear_current
    result = Store(state_root()).apply('config-' + action, operations, guards, retain=True, catalogs=catalogs)
    if operations:
        clear_current()
    return result


def style_text(path, group):
    """Rename individual semantic fields and typed color references, retaining comments."""
    from preference_files import controls, control_reference, split_style_values, style_sections, text
    from style_config import flatten
    import tomllib

    original = text(path)
    raw = read(path)
    after = split_style_values(group, raw, public=True, strict=True)
    typed = controls(path)
    translated = {key: control_reference(key, value, public=True) for key, value in typed.items()}
    if raw == after and typed == translated:
        return original
    targets = {key: next(iter(split_style_values(group, {key: value}, public=True)))
               for key, value in raw.items()}
    tables = {}
    seen = set()
    section = ''
    pending = []
    preamble = []
    suffix = []
    literal = re.compile(r"""^(\s*)([a-z][a-z0-9_]*)(\s*=\s*)("(?:[^"\\]|\\.)*"|'[^']*'|true|false)(.*)$""")

    def keep_notes():
        if pending:
            destination = tables.setdefault(last_table, []) if last_table is not None else preamble
            destination.extend(pending)
            pending.clear()

    last_table = None
    for line in original.splitlines():
        header = re.fullmatch(r'\s*\[([a-z][a-z0-9_.]*)\]\s*(#.*)?', line)
        if header:
            keep_notes()
            section = header[1]
            last_table = None
            if section == 'controls':
                suffix.append(line)
            elif header[2]:
                pending.append(header[2])
            continue
        if section == 'controls':
            stripped = line.lstrip()
            if stripped.startswith('"'):
                key, end = json.JSONDecoder().raw_decode(stripped)
                if typed[key] != translated[key]:
                    start = line.index(stripped) + end
                    match = re.match(r'(\s*=\s*)', line[start:])
                    value_start = start + match.end()
                    _, length = json.JSONDecoder().raw_decode(line[value_start:])
                    line = line[:value_start] + json.dumps(translated[key], ensure_ascii=False) + line[value_start+length:]
            suffix.append(line)
            continue
        match = literal.fullmatch(line)
        if not match:
            pending.append(line)
            continue
        key = section + '.' + match[2] if section else match[2]
        target = targets[key]
        last_table, _, field = target.rpartition('.')
        lines = tables.setdefault(last_table, [])
        lines.extend(pending)
        pending.clear()
        if target in seen:
            if match[5].strip():
                lines.append(match[5].lstrip())
            continue
        seen.add(target)
        value = match[4] if raw[key] == after[target] else json.dumps(after[target], ensure_ascii=False)
        lines.append(match[1] + field + match[3] + value + match[5])
    keep_notes()
    # Remain valid TOML even if a renamed leaf moves into/out of a root table.
    output = [*preamble, *tables.pop('', [])]
    for table, lines in tables.items():
        output.extend(('[' + table + ']', *lines))
    updated = '\n'.join([*output, *suffix]) + '\n'
    if flatten(tomllib.loads(style_sections(updated)[0])) != after:
        raise ValueError('key migration would change style values: ' + str(path))
    return updated


def migrated_unified(data):
    """Change only owned leaves: preserve unrelated sparse and native declarations."""
    import copy
    from config_keys import identity_internal, identity_public, identity_reference
    from config_values import assign, leaves, name, parts
    from preference_files import control_reference, typed_style, unified_values
    unified_values(data, strict=True)
    changed = copy.deepcopy(data)
    for path, value in leaves(data):
        source = name(path)
        if path[:1] in (('icons',), ('colors',)):
            semantic = source
        elif len(path) > 3 and path[0] == 'apps' and path[2] in ('icons','colors'):
            group = path[2]
            app = path[1]
            if typed_style(app, group, path[3:]):
                key = name(('apps', app, *path[3:])) if app == 'nvim' and group == 'colors' else name(path)
                if app == 'menu':
                    key = name(('colors', 'apps', app, *path[3:]))
                new = control_reference(key, value, public=True)
                if new != value:
                    assign(changed, path, new)
                continue
            semantic = identity_internal(source) or name((group, 'apps', app, *path[3:]))
        else:
            semantic = identity_internal(source)
            if not semantic:
                continue
        dest = identity_public(semantic)
        new = identity_reference(value, public=True) if semantic.startswith('colors.') else value
        if dest and dest != source:
            target = parts(dest)
            node = changed
            for length, field in enumerate(target, 1):
                if field not in node:
                    break
                node = node[field]
                if (length < len(target)) != isinstance(node, dict):
                    raise ValueError('cannot move ' + source + ' to ' + dest +
                                     ': incompatible declaration at ' + name(target[:length]))
            assign(changed, path, None, unset=True)
            assign(changed, target, new)
        elif new != value:
            assign(changed, path, new)
    return changed


def shadowed_identity_conflicts(directory):
    """Compare explicit same-layer identities in schema 2 and inactive sidecars."""
    from config_keys import identity_public, identity_reference
    from preference_files import json_document, split_style_values, unified_values
    config = directory/'config.json'
    sidecars = [directory/(group+'.toml') for group in ('icons', 'colors')]
    if not config.exists() or not any(path.exists() for path in sidecars):
        return []
    raw = json_document(config)
    if raw['schema'] != 2:
        return []
    styles = unified_values(raw, strict=True)[1]
    problems = []
    for path in sidecars:
        if not path.exists():
            continue
        group = path.stem
        active = styles[group]
        dormant = split_style_values(group, read(path), public=True, strict=True)
        for internal, origin in active.origins.items():
            public = identity_public(group+'.'+internal)
            if public not in dormant:
                continue
            current = active[internal]
            if group == 'colors':
                current = identity_reference(current)
            if type(current) is not type(dormant[public]) or current != dormant[public]:
                problems.append(dict(path=str(config), reason='conflicting identity ' + public + ': ' +
                                     origin + ' in ' + str(config) + ' and ' + dormant.origins[public] + ' in ' + str(path)))
    return problems


class KeyPlan:
    def __init__(self,root,selected,*,all_profiles=False):
        from profiles import available,directory
        from profile_config import context
        from preference_files import FILES, json_document, text, typed_references
        self.root=Path(root);self.guards={};self.operations=[];self.items=[]
        profiles = [r['id'] for r in available(root)]
        identities=profiles if all_profiles else [selected['current']]
        paths=[self.root/'default/config.json',self.root/'default/colors.toml',self.root/'default/icons.toml'] if all_profiles else []
        for identity in identities:
            profile_root=directory(self.root,identity)
            paths.extend(profile_root/name for name in ('profile.json','config.json','colors.toml','icons.toml'))
        # Shared inputs and inherited profiles are guarded even for a one-profile migration.
        paths=list(dict.fromkeys(paths))
        guard_paths=paths+[self.root/'default'/name for name in ('config.json','colors.toml','icons.toml')]
        scopes = [context(root, identity) for identity in profiles]
        scopes = [scope for scope in scopes if all_profiles or any(layer['id'] in identities for layer in scope['layers'])]
        guard_paths += [Path(layer['root'])/name for scope in scopes for layer in scope['layers']
                        for name in ('profile.json', *FILES)]
        for path in guard_paths:
            parents_safe(path);self.guards[str(path)]=digest(path)
        problems = []
        for path in paths:
            if not path.exists():continue
            if path.is_symlink() or not path.is_file() or path.stat().st_size>4*1024*1024:
                raise ValueError('key migration requires a bounded regular file: '+str(path))
            try:
                before=path.read_text(encoding='utf-8-sig') if path.name == 'profile.json' else text(path)
                if path.suffix=='.json':
                    data=json_document(path) if path.name == 'config.json' else json.loads(before)
                    if path.name == 'config.json' and data.get('schema') == 2:
                        changed=migrated_unified(data)
                    else:
                        changed=typed_references(document(data,strict=True), public=True)
                    if changed==data:continue
                    after=json.dumps(changed,ensure_ascii=False,indent=2)+'\n'
                else:after=style_text(path,path.stem)
            except ValueError as error:
                problems.append(dict(path=str(path), reason=str(error)))
                continue
            if after!=before:
                self.operations.append(dict(path=str(path),text=after))
                self.items.append(dict(action='rename-keys',path=str(path)))
        bad_directories = {Path(item['path']).parent for item in problems}
        for directory in sorted({path.parent for path in paths} - bad_directories):
            problems.extend(shadowed_identity_conflicts(directory))
        if problems:
            raise LayoutReviewError(problems)
        self.catalogs=paths
        # Compare consumer projections across the complete affected inheritance
        # chains before offering a migration. Source names may change; values may not.
        from config_values import Controls
        from style_config import Styles,flatten
        from theme_styles import snapshot
        import tomllib
        from preference_files import style_sections, put
        replacements={Path(op['path']):(json.loads(op['text']) if op['path'].endswith('.json') else flatten(tomllib.loads(style_sections(op['text'])[0]))) for op in self.operations}
        control_replacements={path:data for path,data in replacements.items() if path.suffix=='.json'}
        for op in self.operations:
            path = Path(op['path'])
            if path.suffix == '.toml':
                typed = {}
                for key, value in tomllib.loads(op['text']).get('controls', {}).items():
                    put(typed, key, None if value == {'inherit': True} else value)
                control_replacements[path] = typed
        checks = [(scope, False) for scope in scopes]
        if all_profiles:
            checks.append((selected, True))
        for scope, defaults in checks:
            label = 'defaults' if defaults else scope['current']
            before=Styles(self.root,scope,defaults=defaults)
            palette=dict(colors=before.palette,palette=before.native_palette)
            after=Styles(self.root,scope,defaults=defaults,replacements=replacements,palette=palette)
            old=Controls(self.root,scope,defaults=defaults).values
            new=Controls(self.root,scope,defaults=defaults,replacements=control_replacements).values
            for group in ('colors', 'icons'):
                for key in before.values[group].keys() | after.values[group].keys():
                    if before.resolve(group, key)['value'] != after.resolve(group, key)['value']:
                        raise ValueError('key migration would change ' + group + '.' + key + ' for ' + label)
            if old!=new or snapshot(palette,styles=before,controls=old)['apps']!=snapshot(palette,styles=after,controls=new)['apps']:
                raise ValueError('key migration would change effective configuration for '+label)
        if any(digest(Path(path)) != expected for path, expected in self.guards.items()):
            raise ValueError('configuration changed during preview')

    def apply(self):
        return apply_operations('migrate-keys', self.operations, self.guards, self.catalogs)


def unified_layer(directory, manifest):
    """Combine explicit declarations, requiring agreement at a shared address."""
    from preference_files import GROUPS, controls, put, unified_document, unified_values
    from config_values import name
    from style_config import read as read_styles

    merged = {}
    def merge(target, incoming, path=()):
        for field, value in incoming.items():
            key = (*path, field)
            if field not in target:
                target[field] = value
            elif isinstance(value, dict) and isinstance(target[field], dict):
                merge(target[field], value, key)
            elif type(value) is not type(target[field]) or value != target[field]:
                raise ValueError('conflicting configuration declarations in ' + str(directory) + ': ' + name(key))

    empty_styles = {'colors': {}, 'icons': {}}
    def add_typed(data):
        # Test aliases before document() can replace one of their spellings.
        merge(merged, unified_document(document(data, strict=True), empty_styles))

    from preference_files import json_document
    from copy import deepcopy
    config = json_document(directory/'config.json')
    if config.get('schema') == 2:
        typed, styles = unified_values(config, strict=True)
        merge(merged, unified_document(typed, styles))
    else:
        add_typed(config)
    if manifest is not None:
        add_typed({group: manifest[group] for group in GROUPS if group in manifest})
    # Inline declarations still participate below schema 2. Sibling legacy TOML
    # does not, so an unmerged entry there must be reviewed before removal.
    active = deepcopy(merged) if config['schema'] == 2 else None
    for group in empty_styles:
        path = directory/(group+'.toml')
        typed = {}
        for key, value in controls(path).items():
            put(typed, key, value)
        merge(merged, unified_document(document(typed, strict=True), {**empty_styles, group: read_styles(path)}))
    if active is not None and active != merged:
        raise ValueError('legacy preferences beside unified configuration require explicit reconciliation: ' + str(directory))
    return merged


class LayoutReviewError(ValueError):
    def __init__(self, problems):
        self.problems = problems
        super().__init__('\n'.join(item['path'] + ': ' + item['reason'] for item in problems))


class UnifiedLayoutPlan:
    """Publish each selected scope atomically with its obsolete source removals."""
    def __init__(self, root, selected, *, all_profiles=False, defaults=False):
        from profiles import available
        from profile_config import context, settings
        from preference_files import FILES, GROUPS, text
        from config_values import Controls, validate_effective
        from style_config import Styles

        root = Path(root)
        shared = root/'default'
        self.path = shared if defaults or all_profiles else Path(selected['layers'][-1]['root'])
        self.operations = []
        self.items = []
        self.guards = {}
        replacements = {}
        problems = []
        scopes = [context(root, item['id']) for item in available(root)] if all_profiles or defaults else [selected]
        targets = {shared} if all_profiles or defaults else set()
        if not defaults:
            targets.update(Path(scope['layers'][-1]['root']) for scope in scopes)
        directories = {shared, *(Path(layer['root']) for scope in scopes for layer in scope['layers'])}
        for directory in sorted(directories):
            for filename in (*FILES, *(('profile.json',) if directory != shared else ())):
                path = directory/filename
                parents_safe(path)
                text(path)  # Reject symlinks, nonregular and oversized artifacts.
                self.guards[str(path)] = digest(path)
        for directory in sorted(targets):
            path = directory/'config.json'
            manifest_path = directory/'profile.json'
            manifest = json.loads(text(manifest_path)) if directory != shared else None
            sources = [directory/filename for filename in FILES if self.guards[str(directory/filename)] is not None]
            if not sources and not any(field in (manifest or {}) for field in GROUPS):
                continue
            try:
                unified = unified_layer(directory, manifest)
            except ValueError as error:
                problems.append(dict(path=str(directory), reason=str(error)))
                continue
            replacements[path] = unified
            if path not in sources or json.loads(text(path)) != unified:
                self.write_json(path, unified)
            for source in sources:
                if source != path:
                    self.operations.append(dict(path=str(source), delete=True))
                    self.items.append(dict(action='remove-merged-preferences', path=str(source)))
            if manifest is not None:
                structural = {key: value for key, value in manifest.items() if key not in GROUPS}
                if structural != manifest:
                    replacements[manifest_path] = structural
                    self.write_json(manifest_path, structural)
        if problems:
            raise LayoutReviewError(problems)
        checks = [(scope, False) for scope in scopes]
        if shared in targets:
            checks.append((selected, True))
        for scope, checking_defaults in checks:
            before = Controls(root, scope, defaults=checking_defaults)
            after = Controls(root, scope, defaults=checking_defaults, replacements=replacements)
            old_styles = Styles(root, scope, defaults=checking_defaults)
            new_styles = Styles(root, scope, defaults=checking_defaults, replacements=replacements)
            validate_effective(after.values, after.defaults, new_styles, scope['facts']['platform'])
            def setting_values(replacements=None):
                return {key: record['value'] for key, record in settings(root, scope, defaults=checking_defaults,
                                                                         replacements=replacements).items()}
            if before.values != after.values or setting_values() != setting_values(replacements):
                raise ValueError('unified migration changes effective preferences: ' + scope['current'])
            for group in ('colors', 'icons'):
                for key in old_styles.values[group].keys() | new_styles.values[group].keys():
                    if old_styles.resolve(group, key)['value'] != new_styles.resolve(group, key)['value']:
                        raise ValueError('unified migration changes ' + group + '.' + key + ' for ' + scope['current'])
        if any(digest(Path(path)) != expected for path, expected in self.guards.items()):
            raise ValueError('configuration changed during preview')

    def write_json(self, path, value):
        from preference_files import unified_operation
        # Store retains the original byte payload for text and deletion operations.
        self.operations.append(unified_operation(path, value))
        self.items.append(dict(action='unify-preferences', path=str(path)))

    def apply(self, action='migrate-layout'):
        return apply_operations(action, self.operations, self.guards, [Path(path) for path in self.guards])
