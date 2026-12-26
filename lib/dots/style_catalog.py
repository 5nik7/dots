"""Supported visual bindings, shared by editing, discovery and publication."""
from functools import lru_cache
from pathlib import Path

APPS = ('cli', 'tmux', 'yazi', 'fzf', 'gum', 'starship', 'gitmux', 'nvim', 'wttr', 'completion')
# The Termux drawer reads labels directly. It has no generated theme connector.
TITLE_LABELS = {'codex': 'codex', 'claude': 'Claude', 'pi': 'Pi', 'nvim': 'nvim', 'yazi': 'Yazi'}
ATTRIBUTES = ('bold', 'dim', 'italic', 'underline', 'reverse', 'strikethrough')
ALIASES = {'navigation.codex': 'applications.codex'}
TODO = ('status.open', 'status.doing', 'status.blocked', 'status.done', 'status.removed',
        'priority.high', 'priority.normal', 'priority.low')
TODO_FIELDS=('id','alias','title','notes','tags','status','priority','due','parent','acceptance','subgoal_id','subgoal_title','subgoals','created','updated','completed','removed')
FONTS = ('heading','label','identity','version','source','face','glyph')
HELP = ('executable','command','subcommand','option','argument','heading','description','punctuation','tagline')
CLIPBOARD = ('heading','label','identity','text','source','timestamp','pinned','error')
THEME = ('title','border','name','value','label')
# Config values in picker order. The index starts the row-colored span.
# Multi-glyph presets end with a shadow stroke.
# None paints two background cells instead of a foreground glyph.
THEME_SWATCHES = {
    '●': ('Default', 0),
    '▕░▏': ('Framed shade', 1),
    '▕█▏': ('Framed solid', 1),
    '▐█▌': ('Thick frame', 1),
    '▐██▌': ('Wide thick frame', 1),
    '▐▌': ('Split', 0),
    'solid-2': ('Solid 2 space', None),
    '󰚍': ('Solid', 0),
    'inset-solid': ('Inset solid', 1),
    '': ('Square', 0),
    '󰘷': ('Shadow', 0),
    '󱓻': ('Rounded square', 0),
    '󰿦': ('Texture box', 0),
    '󰔌': ('Texture', 0),
    '': ('Big dot', 0),
    '󰝥': ('Circle', 0),
}
WIKI = ('heading','label','page','section','snippet','url')
PKGS = ('heading','label','identity','manager','package','version','value','count','muted','skipped',
        'success','warning','error','progress','spinner','picker.description','preview.heading','preview.label',
        'preview.success','preview.warning','preview.version')
TMUX = ('window.active', 'window.inactive', 'window.attention', 'pane.active_border', 'pane.inactive_border')


def canonical(name):
    return ALIASES.get(name, name)


@lru_cache(maxsize=1)
def icon_roles():
    # The shipped defaults declare the public icon vocabulary; profile-only
    # unknown entries remain readable without becoming advertised controls.
    from preference_files import style_layers
    layers = style_layers(Path(__file__).resolve().parents[2]/'default', 'icons')
    return {'theme.swatch'} | {canonical(name) for _, values in layers for name in values if not name.startswith('apps.')}


def split(name):
    if name.startswith('apps.'):
        _, app, name = name.split('.', 2)
        return app, name
    return None, name


@lru_cache(maxsize=8192)
def fields(role, app):
    """Only fields actually consumed by each native adapter are editable."""
    if app == 'completion':
        from completion_preferences import ROLES
        return ('fg', 'bg', *ATTRIBUTES) if role in ROLES else ()
    if app == 'cli':
        if role in ('progress.'+name for name in ('filled','empty','surround','percentage')): return ('fg','bg',*ATTRIBUTES)
        if role in ('help.'+name for name in HELP): return ('fg','bg',*ATTRIBUTES)
        if role == 'icons.theme.swatch': return ()
        if role in ('theme.'+name for name in THEME): return ('fg','bg',*ATTRIBUTES)
        if role in ('pkgs.'+name for name in PKGS): return ('fg','bg',*ATTRIBUTES)
        if role in ('clipboard.'+name for name in CLIPBOARD): return ('fg','bg',*ATTRIBUTES)
        if role in ('wiki.'+name for name in WIKI): return ('fg','bg',*ATTRIBUTES)
        if role in ('fonts.'+name for name in FONTS): return ('fg','bg',*ATTRIBUTES)
        if role.startswith('icons.') and role[6:] in icon_roles() and not role.startswith(('icons.progress.bar.', 'icons.git.status.')):return ('fg','bg',*ATTRIBUTES)
        if role in ('menu.icon','menu.label','menu.description','menu.shortcut','menu.state') or role in ('todo.field.'+name+'.'+kind for name in TODO_FIELDS for kind in ('label','value')):
            return ('fg','bg',*ATTRIBUTES)
        if role in ('ui.border', 'ui.cursor', 'ui.match', 'ui.separator'): return ()
        if role in ('ui.foreground','ui.muted','ui.accent','ui.heading','ui.label','status.error','status.success','status.warning') or role in ['todo.'+x for x in TODO]:
            return ('fg', 'bg', *ATTRIBUTES)
    if app == 'wttr':
        return ('fg',) if role in ('daylight.sunrise','daylight.sunset') else ()
    if app == 'tmux':
        from tmux_controls import ROLES,FOREGROUNDS
        if role in FOREGROUNDS:return ('fg',)
        if role=='git':return ('bg',)
        if role in ROLES or role=='session':return ('fg','bg',*ATTRIBUTES)
        if role in ('daylight.day','daylight.night','battery.critical','battery.low','battery.normal','battery.charging','battery.unknown'):return ('fg',)
        if role in ('status.working','status.waiting') or role.startswith(('icons.status.working','icons.status.waiting')):return ('fg','bg',*ATTRIBUTES)
        if role in TMUX:
            return ('fg',) if role.startswith('pane.') else ('fg', 'bg')
        return {'ui.foreground': ('fg',), 'ui.muted': ('fg',), 'ui.accent': ('fg',),
                'ui.selection': ('bg',), 'ui.border': ('fg',),
                'ui.separator': ('fg', 'bg'), 'status.warning': ('fg',)}.get(role, ())
    if app == 'yazi': return ('fg',) if role == 'ui.accent' else ()
    if app == 'fzf':
        return {'ui.selection': ('bg',), 'ui.accent': ('fg',), 'ui.muted': ('fg',),
                'ui.heading': ('fg',), 'status.warning': ('fg',), 'status.info': ('fg',),
                'ui.border': ('fg',), 'ui.cursor': ('fg',), 'ui.match': ('fg',),
                'ui.separator': ('fg',)}.get(role, ())
    if app == 'gum':
        return {'ui.foreground': ('fg',), 'ui.accent': ('fg',), 'ui.selection': ('bg',),
                'ui.muted': ('fg',), 'ui.border': ('fg',), 'ui.cursor': ('fg',),
                'ui.match': ('fg',)}.get(role, ())
    return ()


@lru_cache(maxsize=8192)
def consumers(group, name):
    from config_keys import internal
    name=internal(group+'.'+name).partition('.')[2]
    app, base = split(name)
    base = canonical(base)
    if group == 'icons':
        if app == 'termux' and base.removeprefix('title.') in TITLE_LABELS and base.startswith('title.'):
            return ['termux']
        from tmux_controls import ICONS
        if app=='tmux' and base in ICONS:return ['tmux']
        if base not in icon_roles(): return []
        apps = [] if base in ('menu.profiles','menu.themes') else ['cli']
        if base.startswith('files.'): apps += ['yazi']
        if (base.startswith('git.') and not base.startswith('git.status.') and
                base not in ('git.submodule', 'git.submodule_github', 'git.wiki')):
            apps += ['yazi', 'gitmux', 'starship']
        if base.startswith('hosts.') or base in ('git.repository','applications.codex', 'status.working', 'status.waiting', 'status.todo', 'navigation.separator'):
            apps += ['tmux']
    else:
        role, _, field = base.rpartition('.')
        apps = [consumer for consumer in APPS if field in fields(role, consumer)]
    return [a for a in APPS if a in apps and (not app or a == app)]


def supported(group, name):
    return bool(consumers(group, name))


SUBAGENT_ICONS = {'': 'Hierarchy', '': 'Agent', '󰚩': 'Robot', '': 'Team'}
COMPACTION_ICONS = {'': 'Restart', '󰦛': 'Restore', '': 'Font Awesome refresh',
                    '': 'Codicon refresh', '': 'Weather refresh', '󰑐': 'Material refresh'}
AGENT_ICONS = {'subagents': SUBAGENT_ICONS, 'compactions': COMPACTION_ICONS}


def swatch_glyphs(value):
    """Plain display cells for the named blocks and literal glyphs."""
    # Nerd Font solid can extend into the cell to its right.
    return {'solid-2': '  ', 'inset-solid': '█󰚍 ▌'}.get(value, value)


def swatch_padding(value):
    """Trailing cells included in the block itself, before the configured gap."""
    return 1 if len(value) == 1 or value in ('▐█▌', '▐██▌', 'inset-solid') else 0


def icon_preset_label(key, value, *, completion=False):
    """Keep the inserted preset literal and show a static example in human views."""
    if key.endswith('theme.swatch') and value in THEME_SWATCHES:
        label, sample = THEME_SWATCHES[value]
        example = '██' if sample is None else swatch_glyphs(value) + ' ' * swatch_padding(value)
        return label if completion else f'{example} · {label}'
    if 'termux.title.' in key:
        kind = 'Text label' if value.isascii() else 'Android drawer glyph'
        return kind if completion else f'{value} · {kind}'
    name = key.rsplit('.', 1)[-1]
    if key.endswith('agents.' + name) and value in AGENT_ICONS.get(name, {}):
        label = AGENT_ICONS[name][value]
        return label if completion else f'{value} 2 · {label}'
    if value == 'slice':
        pi = key.endswith('.pi')
        if completion:
            return 'Pi fallback only' if pi else 'Weekly quota remaining'
        from harness_indicators import slice_glyph
        note = 'Pi fallback only · ' if pi else ''
        return f'slice · {note}{slice_glyph(50)} 50% example'
    if value == 'off':
        return 'Hide harness icon' if completion else 'Off · hide harness icon'
    return 'Harness icon' if completion else value


def constraints(group,name):
    parent, _, label = name.rpartition('.')
    if group == 'icons' and name in ('theme.swatch', 'apps.theme.swatch', 'apps.cli.theme.swatch'):
        return dict(type='string', presets=list(THEME_SWATCHES),
                    syntax='Choose a color block or enter literal text. Empty hides the block.')
    if group == 'icons' and parent == 'apps.termux.title' and label in TITLE_LABELS:
        presets = {'codex':['codex', 'R', 'Codex', ''], 'nvim':['nvim', 'Neovim']}.get(label, [TITLE_LABELS[label], label])
        return dict(type='string', presets=presets, examples=presets,
                    syntax='Short Android drawer label. Empty hides this application label.')
    if group == 'icons' and parent == 'apps.tmux.agents' and label in AGENT_ICONS:
        presets = list(AGENT_ICONS[label])
        return dict(type='string', presets=presets, examples=presets,
                    syntax=f'Choose a footer {label[:-1]} icon or enter literal text. Empty hides only the icon.')
    if group == 'icons' and name.startswith('apps.tmux.harness.'):
        from harness_indicators import PRESETS, SLICE_FALLBACK
        harness = name.removeprefix('apps.tmux.harness.')
        values = [*PRESETS.get(harness, ()), 'off']
        syntax = 'Choose a harness glyph or enter literal text. Off, none, null or empty hides only the icon.'
        if harness == 'codex':
            syntax += ' Thread mode uses named and unnamed idle icons for the default and slice presets. Activity text or a running spinner can hide the slice.'
        if 'slice' in values:
            fallback = SLICE_FALLBACK[harness]
            syntax += (f' The slice preset shows only {fallback} because Pi has no weekly quota source.'
                       if harness == 'pi' else
                       f' The slice preset shows weekly quota remaining, or {fallback} when unavailable.')
        return dict(type='string', presets=values, examples=values, syntax=syntax)
    if group=='icons' and split(name)[1].startswith('progress.bar.'):
        part=name.rsplit('.',1)[-1]
        examples={'filled':['━','─','═','█','#','='], 'empty':['-','░','·',' '],
                  'left':['[','(','│',''], 'right':[']',')','│','']}
        return dict(type='string', examples=examples.get(part,[]),
                    syntax='One printable single-cell glyph'+('; empty hides the surround' if part in ('left','right') else '')+'; reset inherits')
    if group=='icons':return dict(type='string',syntax='Up to 64 printable characters; empty hides the icon; reset inherits')
    if name.rsplit('.',1)[-1] in ATTRIBUTES:return dict(type='boolean',choices=[True,False],syntax='Reset a profile override to inherit')
    return dict(type='color',syntax='Semantic role, #RRGGBB, palette.NAME or shared .fg/.bg configuration reference; reset inherits')


def known_keys(group, styles, *, app=None):
    """Enumerate all bindings or only sources that can project into an app view."""
    from config_keys import FEATURES
    # These paths own the depicted application's identity and shared role names.
    shared = (app, f'applications.{app}', f'icons.applications.{app}')
    shared_prefixes = (f'{app}.', f'icons.applications.{app}.')

    def shared_with_app(key):
        return key in shared or key.startswith(shared_prefixes) or app == 'codex' and key == 'navigation.codex'

    result=set(styles.values[group])
    from tmux_controls import ROLES,ICONS,FOREGROUNDS
    if group=='icons':result.update('apps.tmux.'+key for key in ICONS)
    else:
        result.update('apps.tmux.'+role+'.'+field for role in ROLES for field in ('fg','bg',*ATTRIBUTES))
        result.update('apps.tmux.'+role+'.fg' for role in FOREGROUNDS)
        result.add('apps.tmux.git.bg')
    if group=='icons':bases=icon_roles()
    else:
        roles=({split(key)[1].rsplit('.',1)[0] for key in result}|{'icons.'+key for key in icon_roles()}|
               {'todo.field.'+name+'.'+kind for name in TODO_FIELDS for kind in ('label','value')}|
               {'fonts.'+name for name in FONTS}|
               {'help.'+name for name in HELP}|
               {'clipboard.'+name for name in CLIPBOARD}|
               {'wiki.'+name for name in WIKI}|
               {'theme.'+name for name in THEME}|
               {'pkgs.'+name for name in PKGS}|
               {'menu.'+name for name in ('icon','label','description','shortcut','state')})
        declared = {key.rsplit('.',1)[0] for key in styles.values['colors'] if not key.startswith('apps.')}
        roles = {role for role in roles if role not in ROLES | FOREGROUNDS or role in declared or role in TMUX}
        bases = {role + '.' + field for role in roles
                 for consumer in (APPS if app is None or shared_with_app(role) else (app,))
                 for field in fields(role, consumer)}
    # Help/progress are CLI-owned surfaces; expose their app namespace, not a second
    # global set of controls alongside it.
    from completion_preferences import ROLES as COMPLETION_ROLES
    result.update(key for key in bases if not key.startswith(('help.','progress.')) and key.split('.')[0] not in COMPLETION_ROLES)
    if app is not None:
        prefix = 'apps.' + app + '.'
        # CLI stores several shared command color families under their legacy CLI spelling.
        legacy = 'apps.cli.' + app + '.' if group == 'colors' and app in FEATURES else None
        result = {key for key in result if key.startswith(prefix) or shared_with_app(key)
                  or legacy and key.startswith(legacy)}
        for key in bases:
            if group == 'colors':
                role, _, field = key.rpartition('.')
                if field in fields(role, app):
                    result.add(prefix + key)
            elif app in consumers(group, key):
                result.add(prefix + key)
        return result
    for key in bases:
        result.update('apps.'+consumer+'.'+key for consumer in consumers(group,key))
    return result
