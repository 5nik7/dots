"""Canonical public configuration paths and bounded legacy translations.

Native adapters keep their own vocabulary. These translations are data only;
they are also used by migration, discovery and the existing consumer readers.
"""
import copy
import re
from functools import lru_cache
from keys.model import APPS as KEY_APPS

FEATURES = ('theme', 'todo', 'fonts', 'wiki', 'menu', 'pkgs', 'clipboard')
MOVES = (
    ('apps.menu.popup.colors.preview-border', 'colors.apps.menu.popup.preview.border.fg'),
    ('apps.menu.popup.colors.preview-label', 'colors.apps.menu.popup.preview.label.fg'),
    ('apps.menu.popup.colors.preview-fg', 'colors.apps.menu.popup.preview.fg'),
    ('apps.menu.popup.colors.preview-bg', 'colors.apps.menu.popup.preview.bg'),
    ('apps.menu.popup.colors.border', 'colors.apps.menu.popup.border.fg'),
    ('apps.menu.popup.colors.label', 'colors.apps.menu.popup.label.fg'),
    ('apps.menu.popup.colors.fg', 'colors.apps.menu.popup.body.fg'),
    ('apps.menu.popup.colors.bg', 'colors.apps.menu.popup.body.bg'),
    ('formatting.apps.menu.entries', 'colors.apps.menu.entries'),
    *((f'apps.menu.popup.{field}', f'formatting.apps.menu.popup.{field}')
      for field in ('position', 'width', 'height', 'border')),
    *((f'apps.fonts.preview.{field}', f'formatting.apps.fonts.preview.{field}')
      for field in ('position', 'size', 'wrap')),
)


def under(key, prefix):
    return key == prefix or key.startswith(prefix+'.') or key.startswith(prefix+'[')


# The depicted app and the consumer drawing its glyph are independent.
# Match only complete semantic role names, never literal native map keys.
_ID = r'[a-z][a-z0-9_]*'
_FIELD = r'fg|bg|bold|dim|italic|underline|reverse|strikethrough'
_OLD_ICON = re.compile(rf'icons\.(?:apps\.({_ID})\.)?(?:applications\.({_ID})|(navigation\.codex))')
_OLD_COLOR = re.compile(rf'colors\.(?:apps\.({_ID})\.)?icons\.applications\.({_ID})\.({_FIELD})')
_IDENTITY = re.compile(rf'apps\.({_ID})\.identity(?:\.overrides\.({_ID}))?\.(icon|colors\.({_FIELD}))')
# The finite Dots application glyph vocabulary. Other names in native icon
# maps and application color tables retain their existing owners.
IDENTITY_APPS = frozenset(('all', *KEY_APPS))
_DIRECT_ICON = re.compile(rf'apps\.({_ID})\.icon')
_DIRECT_COLOR = re.compile(rf'apps\.({_ID})\.colors\.(icon\.)?({_FIELD})')
_RENDER_ICON = re.compile(rf'apps\.(cli|tmux)\.icons\.({_ID})')
_RENDER_COLOR = re.compile(rf'apps\.cli\.colors\.icons\.({_ID})\.({_FIELD})')


@lru_cache(maxsize=8192)
def identity_legacy(key):
    """Earlier app-first spelling, retained for explicit reads and old data."""
    if key.startswith('icons.'):
        match = _OLD_ICON.fullmatch(key)
        if not match:
            return None
        consumer, app, _ = match.groups()
        app = app or 'codex'
        leaf = 'icon'
    elif key.startswith('colors.'):
        match = _OLD_COLOR.fullmatch(key)
        if not match:
            return None
        consumer, app, field = match.groups()
        leaf = 'colors.' + field
    else:
        return None
    override = '.overrides.' + consumer if consumer else ''
    return 'apps.' + app + '.identity' + override + '.' + leaf


@lru_cache(maxsize=8192)
def identity_public(key):
    legacy = identity_legacy(key)
    if not legacy:
        return None
    app, consumer, leaf, field = _IDENTITY.fullmatch(legacy).groups()
    if app not in IDENTITY_APPS:
        return legacy
    if not consumer:
        return 'apps.' + app + '.' + ('colors.icon.' + field if app == 'fzf' and field else leaf)
    if consumer == 'cli':
        return 'apps.cli.' + ('colors.icons.' + app + '.' + field if field else 'icons.' + app)
    if consumer == 'tmux' and app == 'codex' and not field:
        return 'apps.tmux.icons.codex'
    return legacy


@lru_cache(maxsize=8192)
def identity_internal(key):
    """The visual consumer key backing a public identity leaf."""
    match = _IDENTITY.fullmatch(key)
    if match:
        app, consumer, leaf, field = match.groups()
        prefix = 'apps.' + consumer + '.' if consumer else ''
        if leaf == 'icon':
            return 'icons.' + prefix + 'applications.' + app
        return 'colors.' + prefix + 'icons.applications.' + app + '.' + field
    if not key.startswith('apps.'):
        return None
    match = _DIRECT_ICON.fullmatch(key)
    if match and match[1] in IDENTITY_APPS:
        return 'icons.applications.' + match[1]
    match = _DIRECT_COLOR.fullmatch(key)
    if match and match[1] in IDENTITY_APPS and bool(match[2]) == (match[1] == 'fzf'):
        return 'colors.icons.applications.' + match[1] + '.' + match[3]
    match = _RENDER_ICON.fullmatch(key)
    if match and match[2] in IDENTITY_APPS and (match[1] == 'cli' or match[2] == 'codex'):
        return 'icons.apps.' + match[1] + '.applications.' + match[2]
    match = _RENDER_COLOR.fullmatch(key)
    if match and match[1] in IDENTITY_APPS:
        return 'colors.apps.cli.icons.applications.' + match[1] + '.' + match[2]
    return None


def identity_reference(value, *, public=True):
    """Translate only references to a shared identity foreground/background."""
    if isinstance(value, str) and value.endswith(('.fg', '.bg')):
        key = value
        if value.startswith('colors.'):
            _, app, *tail = value.split('.')
            if app in IDENTITY_APPS:
                key = 'apps.' + app + '.colors.' + '.'.join(tail)
        elif not value.startswith('apps.'):
            key = 'apps.' + value
        old = identity_internal(key) or value
        if old.startswith('colors.icons.applications.'):
            short = identity_public(old)
            return short.removeprefix('apps.') if public and short else old
    return value


def public_value(key, value):
    """Present a scalar reference only when the owning field accepts a color."""
    if not isinstance(value, str) or 'applications.' not in value and '.identity.' not in value:
        return value
    owner = internal(key)
    if owner.startswith('colors.') and owner.endswith(('.fg', '.bg')):
        return identity_reference(value)
    if owner.startswith(('apps.', 'formatting.')):
        from preference_files import control_reference
        return control_reference(owner, value, public=True)
    return value


@lru_cache(maxsize=8192)
def canonical(key):
    identity = identity_public(identity_internal(key) or key)
    if identity:
        return identity
    if key.startswith('apps.codex.'):
        for group in ('toast', 'vibrate'):
            prefix = 'apps.codex.' + group
            if under(key, prefix):
                return 'apps.codex.alerts.regular.' + key[11:]
    if key.startswith(('apps.menu.', 'apps.fonts.', 'formatting.apps.menu.')):
        for old, new in MOVES:
            if under(key, old):
                return new + key[len(old):]
    if key in ('icons.theme.swatch', 'icons.apps.cli.theme.swatch'):
        return 'icons.apps.theme.swatch'
    if key.startswith('colors.'):
        role = key.removeprefix('colors.apps.cli.') if key.startswith('colors.apps.cli.') else key[7:]
        if role.split('.', 1)[0].split('[', 1)[0] in FEATURES:
            return 'colors.apps.' + role
        for old, new in (('colors.apps.tmux.window.attention', 'colors.apps.tmux.windows.alert'),
                         ('colors.apps.tmux.window', 'colors.apps.tmux.windows')):
            if under(key, old):
                return new + key[len(old):]
    return key


@lru_cache(maxsize=8192)
def internal(key):
    """Resolve a public path to the existing owning controller's vocabulary."""
    identity = identity_internal(key)
    if identity:
        return identity
    if key.startswith(('colors.apps.menu.', 'formatting.apps.menu.', 'formatting.apps.fonts.')):
        for old, new in MOVES:
            if under(key, new):
                return old + key[len(new):]
    if key == 'icons.apps.theme.swatch':
        return 'icons.theme.swatch'
    if key.startswith('colors.apps.'):
        role = key[12:]
        if role.split('.', 1)[0].split('[', 1)[0] in FEATURES:
            return 'colors.' + role
        for new, old in (('colors.apps.tmux.windows.alert', 'colors.apps.tmux.window.attention'),
                         ('colors.apps.tmux.windows', 'colors.apps.tmux.window')):
            if under(key, new):
                return old + key[len(new):]
    return key


def style_names(group, key):
    """Low-to-high specificity spellings of one visual field."""
    if identity_public(group + '.' + key):
        return [key]
    public=canonical(group+'.'+key)
    old=internal(public).partition('.')[2]
    if group=='colors' and old.split('.')[0] in FEATURES:
        return list(dict.fromkeys((old, 'apps.cli.'+old, public.partition('.')[2])))
    return list(dict.fromkeys((old, public.partition('.')[2])))


def document(data, *, public=True, strict=False):
    """Translate typed fields, retaining unrelated data and literal map keys."""
    from config_values import parts, name
    result=copy.deepcopy(data)
    def remove(path):
        nodes=[result]
        for part in path[:-1]:
            if not isinstance(nodes[-1],dict) or part not in nodes[-1]:return
            nodes.append(nodes[-1][part])
        nodes[-1].pop(path[-1],None)
        for index in range(len(path)-2,-1,-1):
            if nodes[index+1]:break
            nodes[index].pop(path[index],None)
    def place(path,value,source):
        node=result
        for index,part in enumerate(path[:-1],1):
            node=node.setdefault(part,{})
            if not isinstance(node,dict):
                raise ValueError(f'conflicting configuration aliases: {source} and {name(path[:index])}')
        if strict and path[-1] in node and (type(node[path[-1]]) is not type(value) or node[path[-1]]!=value):
            raise ValueError(f'conflicting configuration aliases: {source} and {name(path)}')
        node[path[-1]]=copy.deepcopy(value)
    def lookup(path):
        node=result
        for part in path:
            if not isinstance(node,dict) or part not in node:return False,None
            node=node[part]
        return True,node
    for old,new in MOVES:
        source,target=(old,new) if public else (new,old)
        found,value=lookup(parts(source))
        if found:
            # Canonical input wins when both spellings occur on a read.
            if public and not strict and lookup(parts(target))[0]:remove(parts(source));continue
            remove(parts(source));place(parts(target),value,source)
    return result


def public_styles(group, values, *, strict=False):
    result={}
    # General legacy declarations precede explicit legacy app overrides, then
    # canonical declarations. Conflicting migrations still require resolution.
    ordered=sorted(values, key=lambda k:(canonical(group+'.'+k)==group+'.'+k, k.startswith('apps.')))
    for key in ordered:
        target=style_spelling(group, key)
        if strict and target in result and result[target]!=values[key]:
            raise ValueError('conflicting configuration aliases: '+group+'.'+target)
        result[target]=values[key]
    return result


def style_spelling(group, key):
    """Canonical spelling within a legacy group-shaped visual projection."""
    if identity_public(group + '.' + key):
        return key
    return canonical(group + '.' + key).partition('.')[2]


def description(key):
    key=canonical(key)
    if key.startswith('apps.todo.'):
        return {
            'sync.interval_seconds': 'Seconds between Todo synchronization cycles',
            'sync.history': 'Include historical Codex threads when synchronizing',
            'show_archived': 'Include archived threads in the Codex browser by default',
            'show_steps': 'Show Codex plan steps in Todo',
            'show_agents': 'Show Codex subagents in Todo',
            'use_editor': 'Open interactive Todo field edits and new notes in $EDITOR',
        }.get(key.removeprefix('apps.todo.'), 'Todo and Codex synchronization')
    if key.startswith('icons.apps.termux.title.'):
        return 'Termux drawer label for ' + key.split('.')[-1] + ' (Android system font)'
    if key.startswith('apps.termux.title.'):
        return {'enabled':'Automatically update Termux drawer titles',
                'preset':'Show activity, project, application or workspace and window',
                'project':'Include the project or current folder',
                'application':'Include the foreground application',
                'state':'Show verified agent activity in the activity preset',
                'thread_title':'Show the Codex thread name, including in background title toasts',
                'file':'Show the active Neovim file, including in background title toasts',
                'embedded_separator':'Separate the Codex title from its Ctrl+G editor',
                'separator':'Literal text between title sections',
                'max_chars':'Maximum title length excluding the Android tab number',
                'spinner.enabled':'Show a spinner during verified work',
                'spinner.mode':'Adaptive animates with one live tab. Always can trigger background toasts.',
                'spinner.preset':'Shared spinner style used only in the Termux drawer',
                'spinner.interval_ms':'Minimum milliseconds between drawer frames'}.get(key[18:], 'Termux drawer titles')
    if key.startswith('apps.tmux.git.'):
        return {'placement':'Inline, dedicated row or automatic overflow',
                'provider':'Git status provider for the active pane',
                'scope':'Registered parents and descendants to inspect',
                'overrides':'Style registered paths in a specific outermost checkout',
                'layout':'Ordered Git status fields and literal separators',
                'relatives_seconds':'Seconds between related worktree checks',
                'refresh_seconds':'Seconds between active worktree checks',
                'max_stale_seconds':'Retain the last successful Git reading for this many seconds',
                'timeout_ms':'Deadline per Git worker in milliseconds'}.get(key.split('.')[-1], 'Native Git status in tmux')
    if key == 'apps.tmux.git_row':
        return 'Move Git to a separate left-aligned row in worktrees'
    if key == 'apps.tmux.session.repository_icon':
        return 'Show the repository or submodule icon before a workspace name, or the host before an ungrouped Git branch'
    if key == 'apps.tmux.session.repository_color':
        return 'Apply repository and host colors to eligible session labels and enabled Git host icons'
    if key == 'apps.tmux.codex_usage.enabled':
        return 'Enable the numeric status widget. A visible agent footer hides it for that client even without usage. Footer and slice have separate switches'
    if key == 'colors.apps.tmux.codex_usage.fg':
        return 'Override all quota thresholds. Icon and text colors still win. Reset to follow thresholds'
    if key == 'apps.tmux.agents.fields.weekly_limit':
        return 'Weekly title or cached quota in either preset. Requires agents.usage. Five-hour limits are independent'
    if key == 'apps.tmux.agents.fields.activity':
        return 'Show Codex title activity. Its spinner moves beside the footer badge. The window spinner is separate'
    if key.startswith('apps.tmux.agents.fields.'):
        return 'Codex terminal title field ' + key.rsplit('.', 1)[-1].replace('_','-') + ' (auto follows the preset)'
    if key.startswith('apps.tmux.agents.'):
        return {'enabled':'Reserve agent status rows using the Dots client on next attachment',
                'current':'Show details for the focused agent on the first row',
                'sessions':'Show all verified agents on this tmux server',
                'overflow':'Continue focused details on the sessions row when space permits',
                'preset':'Use compact fields or preserve the original Codex title',
                'spinner':'Animate Codex window activity when a frame is available. Explicit Plan, Thinking or Working text wins, then the spinner, then the icon or slice',
                'context_color':'Change context color at 25%, 50% and 75% used or use a fixed style',
                'context_meter':'Fill the dynamic context meter with used or remaining capacity',
                'context_label':'Choose five counting rods (𝍠𝍡𝍢𝍣𝍤), the dynamic block meter, a static icon, ctx or no label',
                'context_value':'Show positive context usage or the percentage remaining',
                'model_format':'Separate the model name and version or keep the full identifier',
                'reasoning_format':'Show reasoning as a short label, icon, letter or full title text',
                'harness':'Show the agent identity badge',
                'counts':'Show running children for the focused Codex thread or the Codex summary. Other harnesses retain session totals',
                'usage':'Allow weekly quota in both footer presets unless weekly_limit is hidden. Independent of the numeric widget and harness slice',
                'compactions':'Show observed Codex thread compactions in the compact preset'}.get(key.rsplit('.',1)[-1], 'Agent status rows')
    if key == 'apps.tmux.tabs.digits':
        return 'Numeral style for Termux tab numbers on the upper row'
    if key == 'apps.tmux.session.digits':
        return 'Numeral style for tmux session numbers on the lower row'
    if key == 'apps.tmux.windows.digits':
        return 'Numeral style for tmux window numbers'
    if key == 'apps.tmux.windows.order':
        return 'Order windows by directory hierarchy or keep their manual tmux order'
    if key == 'colors.apps.tmux.agents.bg':
        return 'Fill unused space on both agent rows'
    if key == 'icons.apps.tmux.agents.subagents':
        return 'Icon before the running Codex subagent count in the footer. Empty hides just the icon'
    if key == 'icons.apps.tmux.agents.compactions':
        return 'Icon before the observed compaction count. Empty hides just the icon'
    if key in ('colors.apps.tmux.agents.context_used.bold', 'colors.apps.tmux.agents.context_remaining.bold'):
        return 'Bold the context percentage including the percent sign'
    if key in ('colors.apps.tmux.agents.subagent_count.fg','colors.apps.tmux.agents.subagent_count.bold'):
        return 'Style Codex counts in the footer, windows and Termux tabs. Explicit indicator foreground overrides the shared color'
    if key.startswith('colors.apps.tmux.agents.'):
        role = key.split('.')[4]
        if role in ('running', 'slash', 'total'):
            return 'Style the ' + role + ' part of the non-Codex session count'
        if role in ('compactions', 'compaction_count', 'subagents', 'subagent_count'):
            label = {'subagents':'running subagent icon', 'subagent_count':'running subagent number',
                     'compactions':'compaction icon', 'compaction_count':'compaction number'}[role]
            return 'Style the footer ' + label + ' independently'
    if key in ('colors.apps.tmux.agents.current.bg', 'colors.apps.tmux.agents.sessions.bg'):
        return 'Background behind agent sections and their padding'
    if key == 'colors.apps.tmux.windows.project.parent.fg':
        return 'Parent icon and name when a submodule is selected. Use palette.sky for a theme swatch with cyan fallback'
    if key == 'colors.apps.tmux.git.child.name.fg':
        return 'Submodule icon and name in Git status. Use palette.sapphire for Catppuccin with cyan fallback'
    if key == 'colors.apps.tmux.windows.submodule.active.fg':
        return 'Selected submodule icon and name'
    if key == 'colors.apps.tmux.windows.project.active.fg':
        return 'Selected project or repository icon and name'
    if key == 'colors.apps.tmux.indicators.open.fg':
        return 'Override the idle harness foreground in both current and inactive windows'
    if key in ('colors.apps.tmux.indicators.open.active.fg', 'colors.apps.tmux.indicators.open.inactive.fg'):
        state = 'current' if key.endswith('.active.fg') else 'inactive'
        return 'Idle harness foreground in '+state+' windows when no shared override is set'
    if key == 'icons.apps.tmux.status.todo':
        return 'Automatic Todo window name. The idle check uses icons.tmux.status.check'
    if key == 'icons.apps.tmux.status.unnamed':
        return 'Idle Codex window when the terminal title has no thread name'
    if key == 'apps.tmux.indicators.plan.enabled':
        return 'Recognize Plan mode and implementation prompts in foreground Codex panes'
    if key.startswith('apps.tmux.indicators.'):
        if key.endswith(('.working.text','.thinking.text','.plan.text')):
            return 'Explicit Plan, Thinking then Working text precedes animation and icon presets. Empty hides the glyph. Reset to inherit'
        if key.endswith(('.copy.text','.prefix.text','.zoom.text')):
            return 'Literal mode label. Empty text or a disabled indicator hides the box and its spacing'
        label = {'copy.enabled':'Show the Copy indicator while a pane is in mode',
                 'prefix.enabled':'Show the Prefix indicator while a prefix is active',
                 'zoom.enabled':'Show the Zoom indicator for a zoomed window',
                 'attention.text':'Override the regular attention marker only',
                 'finished.text':'Override the green completion marker only',
                 'editor.enabled':'Follow Neovim modes during Codex prompt editing',
                 'open.icon_mode':'Show whether an idle Codex window has a thread name or keep the harness icon',
                 'editor.icon_mode':'Use mode icons, a single edit icon or the harness with mode colors',
                 'finished.icon_mode':'Icon during a green completion alert',
                 'todo_idle.icon_mode':'Independent of thread mode for verified idle Todo windows, including Plan mode',
                 'question.icon_mode':'Replace the harness, keep it or append a question mark while input is pending',
                 'plan_ready.icon_mode':'Icon when a completed plan awaits an implementation decision',
                 'waiting.icon_mode':'Keep the harness, replace it or append the background wait icon',
                 'finished.seconds':'Seconds to show completion in an already selected window',
                 'subagents.enabled':'Show the number of running subagents when positive',
                 'subagents.format':'Running subagent label. A star inserts the count and none shows the number alone',
                 'subagents.digits':'Numeral style for running subagents'}.get(key.removeprefix('apps.tmux.indicators.'))
        if label:return label
    if key == 'apps.config.list_view':
        return 'Default layout for dots config list'
    if key == 'apps.files.list_view':
        return 'Default level of detail in dots files list'
    if key == 'apps.files.group_by_status':
        return 'Group dots files list entries by their catalog status'
    if key.startswith('apps.yazi.tab_bar.'):
        purpose = {
            'hide_in_tmux': 'Hide the Yazi header inside tmux',
            'only_with_multiple_tabs': 'Show the Yazi header only while two or more tabs are open',
            'labels': 'Choose when tab numbers include their directory or custom name',
            'width': 'Maximum width of a numbered tab label in terminal cells',
        }.get(key.rsplit('.', 1)[-1])
        if purpose:
            return purpose
    if key.startswith(('colors.apps.', 'icons.apps.', 'formatting.apps.')):
        _,_,app,*tail=key.split('.')
    elif key.startswith('apps.'):
        _,app,*tail=key.split('.')
    else:
        app='shared';tail=key.split('.')
    field=tail[-1] if tail else ''
    meanings={'fg':'foreground color','bg':'background color','before':'literal text before the component',
              'after':'literal text after the component','spacer':'space or separator between components',
              'bold':'bold text','dim':'dim text','underline':'underlined text','italic':'italic text',
              'reverse':'reverse foreground/background','strikethrough':'struck-through text'}
    return ' · '.join(part for part in (app,'.'.join(tail[:-1]),meanings.get(field,field.replace('_',' '))) if part)
