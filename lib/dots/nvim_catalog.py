"""Offline discovery of native Neovim preferences, separate from published overrides."""
import copy
from functools import lru_cache
import json
import re
from pathlib import Path


@lru_cache(maxsize=1)
def catalog():
    return json.loads(Path(__file__).with_name('nvim_inventory.json').read_text(encoding='utf-8'))


@lru_cache(maxsize=1)
def _group_names():
    return {key.casefold(): key for key in catalog()['highlights']}


def highlight_group(name):
    return _group_names().get(name.casefold(), name.casefold())


def sign_group(name):
    return {'diagnostics.' + severity: 'DiagnosticSign' + severity
            for severity in ('Error', 'Warn', 'Hint', 'Info')}.get(name)


def normalize_native(native):
    """Combine matching declarations in a layer before applying profile precedence."""
    if not isinstance(native, dict):
        raise ValueError('Neovim preferences require an object')
    if 'color_groups' in native:
        from config_values import validate_value
        validate_value({}, ('apps', 'nvim', 'color_groups'), native['color_groups'])
    if not native.get('icon_styles') and not native.get('highlights'):
        return copy.deepcopy(native)
    result = copy.deepcopy(native)
    groups = {}
    origins = {}
    for source in ('highlights', 'icon_styles'):
        entries = native.get(source, {})
        if not isinstance(entries, dict):
            raise ValueError('expected an object in nvim.' + source)
        for key, fields in entries.items():
            if not isinstance(fields, dict):
                raise ValueError('expected a Neovim highlight style for ' + key)
            if source == 'icon_styles':
                group = sign_group(key)
                if not group:
                    raise ValueError('unknown Neovim icon style: ' + key)
            else:
                group = highlight_group(key)
            saved = groups.setdefault(group, {})
            for field, value in fields.items():
                if field == 'link' and isinstance(value, str):
                    value = highlight_group(value)
                slot = group, field
                origin = f'nvim.{source}[{json.dumps(key)}].{field}'
                if field in saved and (type(saved[field]) != type(value) or saved[field] != value):
                    raise ValueError(f'conflicting Neovim preferences: {origins[slot]} and {origin}')
                saved[field] = value
                origins[slot] = origin
    if 'icon_styles' in result:
        result['icon_styles'] = {}
    result['highlights'] = groups
    return result


LAZY_ICON_GROUPS = frozenset(('ft', 'kinds', 'dap', 'misc', 'git', 'diagnostics'))


def known_icon(path):
    from config_values import lookup, MISSING
    icons = catalog()['icons']
    if path[0] not in icons or path[0] in LAZY_ICON_GROUPS:
        return True
    if lookup(icons, path, MISSING) is not MISSING:
        return True
    return len(path) == 3 and (
        path[0] == 'mini' and path[1] in icons['mini'] and path[1] != 'default'
        or path[:2] in (('dashboard', 'actions'), ('venv_selector', 'picker'))
    )


def validate_icon(path, value):
    """Only real glyph slots from plugin options may receive a value."""
    from config_values import lookup, MISSING
    icons = catalog()['icons']
    provider = path[0]
    if provider not in icons:
        return  # Existing third-party LazyVim icon namespaces remain extensible.
    current = lookup(icons, path, MISSING)
    if current is MISSING:
        if not known_icon(path):
            raise ValueError('unknown Neovim icon slot: ' + '.'.join(path))
        if provider not in LAZY_ICON_GROUPS and not isinstance(value, str):
            raise ValueError('Neovim icons require a glyph string')
        return
    if isinstance(current, dict) != isinstance(value, dict):
        raise ValueError('Neovim icon groups require objects and glyphs require strings')
    if provider == 'fillchars' and isinstance(value, str) and len(value) != 1:
        raise ValueError('Neovim fillchars require a single display character')


def _shade(value, palette):
    if not isinstance(value, str):
        return value
    if value.startswith('mix:'):
        _, first, second, percent = value.split(':')
        a, b = palette.get(first), second if second.startswith('#') else palette.get(second)
        if not all(isinstance(v, str) and re.fullmatch('#[0-9a-fA-F]{6}', v) for v in (a, b)):
            return None
        amount = int(percent) / 100
        return '#' + ''.join(f'{int(int(a[i:i+2],16)*(1-amount) + int(b[i:i+2],16)*amount + 0.5):02x}'
                             for i in (1, 3, 5))
    return palette.get(value, value)


@lru_cache(maxsize=1)
def member_families():
    from nvim_color_groups import FAMILIES
    return {name: family for family, members in FAMILIES.items() for name in members}


def inherited_field(native, group, field):
    """Find the saved owner of a native field inherited through a family or a link."""
    families = native.get('color_groups') or {}
    highlights = native.get('highlights') or {}
    if field == 'link' or not (families or highlights):
        return None
    seen = set()
    while group and group not in seen:
        seen.add(group)
        direct = highlights.get(group) or {}
        if direct.get(field) is not None:
            return 'highlights', group, field
        family = member_families().get(group)
        if not direct.get('link') and (families.get(family) or {}).get(field) is not None:
            return 'color_groups', family, field
        group = direct.get('link') or catalog()['highlights'].get(group, {}).get('link')
    return None


def grouped_highlights(native):
    """Expand saved family fields only. A native field or explicit link takes priority."""
    from nvim_color_groups import FAMILIES
    individual = {}
    for name, style in (native.get('highlights') or {}).items():
        fields = {key: value for key, value in (style or {}).items() if value is not None}
        if fields:
            individual[name] = fields
    changes = dict(individual)
    links = {}
    for family, fields in (native.get('color_groups') or {}).items():
        fields = {k: v for k, v in (fields or {}).items() if v is not None}
        if not fields:
            continue
        for name in FAMILIES[family]:
            direct = individual.get(name, {})
            if not direct.get('link'):
                changes[name] = {**fields, **direct}
        # Retain a native link when its target already supplies every family field.
        # The runtime verifies the original link in the actual colorscheme.
        for name in FAMILIES[family]:
            target = catalog()['highlights'][name].get('link')
            if (not individual.get(name) and target in FAMILIES[family]
                    and not changes[target].get('link')
                    and all(changes[target].get(k) == v for k, v in fields.items())):
                links[name] = target
    return changes, links


def defaults(native, palette=None):
    """Catalog view only. Unconfigured groups must retain native links at runtime."""
    from config_values import merge
    from nvim_color_groups import FAMILIES
    info = catalog()
    colors = (palette or {}).get('colors', {})
    mocha = (palette or {}).get('id') == 'catppuccin-mocha' or (
        (palette or {}).get('theme') == 'catppuccin' and (palette or {}).get('flavor') == 'mocha')
    transparent = native.get('theme', {}).get('transparent', True)
    groups = {}
    for name, style in info['highlights'].items():
        values = {}
        for field, value in style.items():
            if value == '$surface':
                value = 'NONE' if transparent else 'background'
            if mocha:
                value = info['mocha'].get(name, {}).get(field, value)
            values[field] = _shade(value, colors)
        groups[name] = values
    def resolved(definitions, name):
        fields = {}
        seen = set()
        while name in definitions and name not in seen:
            seen.add(name)
            definition = definitions[name]
            for field, value in definition.items():
                if field != 'link' and value is not None:
                    fields.setdefault(field, value)
            name = definition.get('link')
        return fields

    # A family's shipped default is independent of individual native edits.
    families = {family: {'fg': None, 'bg': None, **resolved(groups, members[0])}
                for family, members in FAMILIES.items()}
    families = merge(families, native.get('color_groups') or {})
    changes_by_group, links = grouped_highlights(native)
    definitions = dict(groups)
    for name, fields in changes_by_group.items():
        if fields and name not in links:
            # Materializing a native link preserves the current, configured target's
            # other attributes. Retain its ancestry while computing those fields.
            definitions[name] = fields if fields.get('link') else {**groups.get(name, {}), **fields}
    effective = {}
    for name, definition in definitions.items():
        fields = {'fg': None, 'bg': None, **resolved(definitions, name)}
        changes = changes_by_group.get(name, {})
        if definition.get('link') and (not changes or changes.get('link') or name in links):
            fields['link'] = definition['link']
        effective[name] = fields
    return {'icons': merge(info['icons'], provider_icons(native.get('icons', {}))),
            'highlights': effective, 'color_groups': families}


def mini_highlight(category, name):
    return catalog().get('mini_styles', {}).get(category, {}).get(name)


def provider_icons(overrides):
    """Use a shared symbol kind or severity in consumers that ship its same glyph."""
    from config_values import lookup
    icons = copy.deepcopy(overrides)
    shipped = catalog()['icons']
    for path, shared in ((('snacks', 'picker'), 'kinds'), (('snacks', 'picker'), 'diagnostics'),
                         (('trouble',), 'kinds')):
        baseline = lookup(shipped, (*path, shared), {})
        for key, glyph in overrides.get(shared, {}).items():
            if key in baseline and shipped[shared].get(key) == baseline[key]:
                target = icons
                for part in (*path, shared):
                    target = target.setdefault(part, {})
                target.setdefault(key, glyph)
    return icons


def project_icons(native):
    """Lua plugins treat icon arrays atomically; preserve every untouched frame."""
    if not native.get('icons'):
        return
    icons = native['icons'] = provider_icons(native['icons'])
    for provider, key in (('lazy', 'list'), ('neotest', 'running_animated'),
                          ('render_markdown', 'bullet'), ('render_markdown', 'table_border')):
        values = icons.get(provider, {}).get(key)
        if values:
            icons[provider][key] = {**catalog()['icons'][provider][key], **values}
