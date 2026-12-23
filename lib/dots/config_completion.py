"""Shared, read-only Config branches and typed value candidates."""
import json
from pathlib import Path
import re
import sys


def prefixes(key):
    from config_values import parts,name
    if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*(?:\.[a-z][a-z0-9_]*)*',key):
        path=key.split('.')
        return ['.'.join(path[:i]) for i in range(1,len(path)+1)]
    try:
        path=parts(key)
        return [name(path[:i]) for i in range(1,len(path)+1)]
    except ValueError:
        # Qualified file identities and environment names are literal leaves.
        group,sep,rest=key.partition('.')
        return [group,key] if sep else [key]


def branches(keys, current=''):
    """Return immediate continuations without splitting bracket-quoted keys."""
    result={}
    chains={key:prefixes(key) for key in keys if key.startswith(current)}
    parents={prefix for chain in chains.values() for prefix in chain[:-1]}
    for key,chain in chains.items():
        if not key.startswith(current):continue
        for index,prefix in enumerate(chain):
            if len(prefix)<len(current):continue
            branch=prefix in parents
            suffix=('[' if key[len(prefix):].startswith('[') else '.') if branch else ''
            value=prefix+suffix
            if value.startswith(current):result[value]=branch
            break
    return sorted(result.items())


def key_candidates(root,current='',profile=None):
    from config_namespace import Namespace, check_public_key, field_path, public_key, split
    from config_keys import description
    from profile_config import context
    branch_mode = current.endswith(('..', '.', '['))
    if current.endswith('..'):
        current = current[:-2]
        if current and not current.endswith(('.', '[')):
            current += '.'
    stem = current.rstrip('.[')
    try:
        check_public_key(stem)
    except ValueError:
        return []
    try:
        parsed = split(stem) if stem else ()
    except ValueError:
        parsed = ()
    if len(parsed) >= 3 and parsed[:2] in (('nvim', 'colors'), ('colors', 'nvim')):
        from config_values import name
        from nvim_catalog import highlight_group
        group = highlight_group(parsed[2])
        if group != parsed[2]:
            canonical_stem = name((*parsed[:2], group, *parsed[3:]))
            current = canonical_stem + current[len(stem):]
            stem = canonical_stem
            parsed = split(stem)
    field = field_path(parsed) if parsed else None
    scoped = field[0] if field and field[1] and len(parsed) >= 2 else None
    structural = not parsed or parsed[0] in ('env', 'environment', 'files', 'profile') or (
        field is not None and (field[1] in ('env', 'files') or len(parsed) == 1))
    ns = Namespace.load(root, context(root, profile), structural=structural, app=scoped)
    public = {public_key(k): k for k in sorted(ns.owners) if public_key(k)}
    # Offer every setting once for an empty search. A typed prefix selects its
    # own orientation (including the explicit settings branch and literal maps).
    if current or branch_mode:
        aliases = {alias: owner for alias, owner in ns.forms.items() if alias.startswith(stem)}
        if current and not aliases and scoped:
            # Shared color and icon roles do not need an application scope.
            ns = Namespace.load(root, context(root, profile), structural=False)
            public = {public_key(k): k for k in sorted(ns.owners) if public_key(k)}
            aliases = {alias: owner for alias, owner in ns.forms.items() if alias.startswith(stem)}
        public.update(aliases)
    if branch_mode:
        return [(key, 'Branch' if is_branch else description(public[key]))
                for key, is_branch in branches(public, current)]
    query = current.casefold().split()
    parents = {prefix for key in public for prefix in prefixes(key)[:-1]}
    return [(key, description(public[key])) for key in sorted(public.keys() - parents)
            if all(word in key.casefold() for word in query)
            and not (key.startswith('settings.DOTS_') and key[9:] in public)]


def glyph_candidates(query=''):
    from fonts.model import Library
    from fonts.browser import icon_version
    library=Library()
    version=icon_version(library,None)
    rows=library.catalog.get('glyphs',{}).get(version,[])
    for row in rows:
        label=' '.join(str(row.get(k,'')) for k in ('name','codepoint','collection'))
        glyph=row.get('glyph','')
        if glyph and all(word in (glyph+' '+label).casefold() for word in query.casefold().split()):
            yield glyph,label


def color_candidates(root,profile=None):
    from style_config import Styles,ANSI,ALIASES
    from style_catalog import known_keys,supported
    from config_keys import canonical
    from config_namespace import public_key
    from profile_config import context
    style=Styles(root,context(root,profile))
    result={name:style.color(name) for name in (*ANSI,*ALIASES,'default','reset')}
    for name,color in style.native_palette.items():
        if isinstance(color,str) and color.startswith('#'):result['palette.'+name]=color
    for key in known_keys('colors',style):
        public = canonical('colors.' + key)
        if key.startswith('apps.') or public.startswith('colors.apps.') or not key.endswith(('.fg','.bg')) or not supported('colors',key):continue
        value=style.resolve('colors',key)['value']
        if isinstance(value,str):result[public_key(public)]=style.color(value)
    return sorted((name,str(value)) for name,value in result.items())


def completion_owner(root, key, profile=None):
    from config_namespace import Namespace, check_public_key, direct_owner, needs_namespace
    from profile_config import context
    check_public_key(key)
    direct = direct_owner(key)
    if direct is not None:
        return direct
    if needs_namespace(key, 'get'):
        return Namespace.load(root, context(root, profile), structural=False).owner(key)
    return key


def value_spec(root,key):
    """The same finite choices used by details, editors and completion."""
    return owner_value_spec(root, completion_owner(root,key))


def setting_value_spec(kind):
    if kind == 'boolean':
        return dict(type='boolean',choices=[True,False])
    choices={'bool':['0','1'],'style':['auto','always','never'],
             'suggestions':['deja','autosuggestions','none']}.get(kind,[])
    return dict(type='string',choices=choices)


def owner_value_spec(root, key, defaults=None):
    from config_keys import internal
    from config_values import constraints,read_defaults
    from profile_config import schema
    key = internal(key)
    if key == 'settings.files.backup':
        return setting_value_spec('boolean')
    if key.startswith('settings.') or '.' not in key:
        definition = schema().get(key.removeprefix('settings.'))
        if definition:
            return setting_value_spec(definition[0])
    if key.startswith(('colors.','icons.')):
        from style_catalog import constraints as visual_constraints
        return visual_constraints(*key.split('.',1))
    if key.startswith('apps.pkgs.'):
        from config_pkgs import constraints as native_constraints
        return native_constraints(key)
    if key.startswith('apps.codex.'):
        from codex_notifications import constraints as native_constraints
        return native_constraints(key)
    if key.startswith('apps.wttr.'):
        # Import only the data validator; never the native editor/transaction path.
        from wttr.configuration import constraints as weather_constraints
        return weather_constraints(key)
    return constraints(read_defaults(root) if defaults is None else defaults,key)


def value_candidates(root,key,current='',profile=None):
    from config_keys import internal
    try:
        key = internal(completion_owner(root, key, profile))
    except ValueError:
        return []
    try:spec=owner_value_spec(root,key)
    except (OSError,ValueError):spec={}
    color=spec.get('type')=='color'
    icon=key.startswith('icons.') or key.startswith('apps.nvim.icons.') or key.startswith(('apps.wttr.icons[','apps.wttr.icons.','apps.wttr.night_icons['))
    if color:
        rows=color_candidates(root,profile)
        if key == 'apps.nvim.dashboard.header.color':
            rows = [(value, label) for value, label in rows if value not in ('default', 'reset')]
        if key.startswith('apps.codex.') and '.toast.' in key:
            from codex_toast import validate
            accepted=[]
            for value,label in rows:
                try:validate(key.rsplit('.',1)[1],value)
                except ValueError:continue
                accepted.append((value,label))
            rows=accepted
        if key.startswith('apps.wttr.'):
            from wttr.styling import color as validate_color
            accepted=[]
            for value,label in rows:
                try:validate_color(value)
                except ValueError:continue
                accepted.append((value,label))
            rows=accepted
    elif key == 'apps.wttr.unit_icon':
        from wttr.configuration import UNIT_ICONS
        rows = [(value, ' / '.join(glyphs)) for value, glyphs in UNIT_ICONS.items()]
    elif icon:
        from style_catalog import icon_preset_label
        try:rows=list(glyph_candidates(current))
        except (OSError,ValueError,KeyError):rows=[]
        presets = [(v, icon_preset_label(key, v, completion=True))
                   for v in spec.get('presets', ()) if v.startswith(current)]
        return presets+[row for row in rows if row[0] not in spec.get('presets',())]
    else:rows=[(value if isinstance(value,str) else json.dumps(value),'')
               for value in [*spec.get('choices',[]),*spec.get('examples',[])]]
    return [(v,d) for v,d in rows if v.startswith(current)]


def list_candidates(root, kind, current, positionals, *, app=None, profile=None, defaults=False):
    """Complete list selectors from the chosen scope and the preceding arguments."""
    from config_namespace import Namespace
    from config_sections import CATEGORIES, CATEGORY_ALIASES, category, list_filters
    from profile_config import context

    choosing_app = kind == 'config-list-app'
    try:
        app, _ = list_filters(positionals, None if choosing_app else app)
    except ValueError:
        return []
    rows = []
    categories = CATEGORIES
    if choosing_app or not positionals and app is None:
        try:
            choices = Namespace.app_names(root, context(root, profile), defaults=defaults)
        except (OSError, ValueError, KeyError):
            choices = ()
        for candidate in sorted(choices):
            if (choosing_app and app in (None, candidate) or not choosing_app and category(candidate) is None):
                rows.append((candidate, 'Application'))
    if not choosing_app:
        if app is not None:
            try:
                namespace = Namespace.load(root, context(root, profile), defaults=defaults, app=app,
                                           legacy_files=False)
            except (OSError, ValueError, KeyError):
                return []
            if app not in namespace.apps:
                return []
            categories = ('all', 'apps', *namespace.app_categories(app))
        names = [*categories, *(alias for alias, value in CATEGORY_ALIASES.items() if value in categories)]
        rows = [(name, 'Configuration category') for name in names] + rows
    return [(value, label) for value, label in rows if value.startswith(current)
            and not any(char in value for char in '\t\r\n\0')]


def preview(root, word, words=()):
    """Safe fzf-tab preview: cached data only, without file-command fallbacks."""
    from config_keys import description
    from resources import clean
    value=word.rstrip('.')
    keys=key_candidates(root,word)
    if keys:
        print(clean(description(value)))
        for key,label in keys[:40]:print(clean(key+' · '+label))
        return
    colors=dict(color_candidates(root))
    if value in colors:
        print(clean(value+' · '+colors[value]))
        return
    for glyph,label in glyph_candidates():
        if glyph==value:
            print(clean(glyph+'  '+label))
            return
    print(clean(value))


if __name__=='__main__':
    from profile_config import checkout
    try:
        if sys.argv[1:2]==['preview']:
            preview(checkout(),sys.argv[2],sys.argv[3:])
        else:
            kind = sys.argv[1]
            if kind in ('config-list-filter', 'config-list-app'):
                current, profile, defaults, app, *positionals = sys.argv[2:]
                rows = list_candidates(checkout(), kind, current, positionals, app=app or None,
                                       profile=profile or None, defaults=bool(defaults))
            else:
                key,current,profile=(sys.argv[2:]+['']*3)[:3]
                rows=key_candidates(checkout(),current,profile or None) if kind=='key' else value_candidates(checkout(),key,current,profile or None)
            from resources import clean
            for value,description in rows:
                if not any(c in value for c in '\t\r\n\0'):print('candidate\t'+value+'\t'+clean(description))
    except (OSError,ValueError,KeyError):pass
