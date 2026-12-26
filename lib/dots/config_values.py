"""Typed literal application/formatting preferences; no publication on reads."""
import copy
from functools import lru_cache
import json
import os
from pathlib import Path
import re

IDENTIFIER = re.compile(r'[A-Za-z_][A-Za-z0-9_-]*')
DOTTED_IDENTIFIERS = re.compile(IDENTIFIER.pattern + r'(?:\.' + IDENTIFIER.pattern + r')*')
MISSING = object()
GROUPS = ('formatting', 'apps')
YAZI_TAB_LABELS = ('auto', 'name', 'number')
CONFIG_LIST_VIEWS = ('tree', 'classic')
INDICATOR_MODES = {
    'open': ('thread', 'harness'),
    'finished': ('check', 'harness'),
    'todo_idle': ('check', 'harness'),
    'question': ('question', 'harness', 'suffix'),
    'plan_ready': ('question', 'harness'),
    'waiting': ('wait', 'harness', 'suffix'),
    'editor': ('modes', 'edit', 'harness'),
}
ENUMS = {'list_type': ('tree', 'regular'), 'indent_style': ('spaces', 'tabs'),
         'list_view': ('short', 'default', 'verbose'),
         'alignment': ('left', 'right', 'center'), 'position': ('top', 'bottom'),
         'signcolumn': ('auto', 'yes', 'no', 'number')}
DYNAMIC = {('apps','fzf','bindings'): 'string', ('apps','nvim','highlights'): 'highlights',
           ('apps','nvim','color_groups'): 'highlights',
           ('apps','nvim','icons'): 'icons', ('apps','nvim','icon_styles'): 'highlights',
           ('formatting','apps','menu','entries'): 'entries'}
STYLE_FIELDS = {'fg','bg','sp','bold','italic','underline','undercurl','strikethrough','reverse','blend','link'}
MENU_FIELDS={'fg','bg','bold','dim','italic','underline','strikethrough','reverse'}
NULL_TYPES = {'number':False,'relativenumber':False,'expandtab':False,'list':False,
              'padding_left':0,'padding_right':0,'main_row':0,'termux_row':0,
              'shiftwidth':0,'tabstop':0,'softtabstop':0,'scrolloff':0,'sidescrolloff':0,
              'mouse':'','signcolumn':'','listchars':'','virtual_text':False,'signs':False,
              'underline':False,'update_in_insert':False,'severity_sort':False}


def parts(key):
    """Dot identifiers and JSON-quoted bracket keys; never evaluate input."""
    if not isinstance(key, str) or not key:
        raise ValueError('empty configuration key')
    return _parse_parts(key)


@lru_cache(maxsize=8192)
def _parse_parts(key):
    if DOTTED_IDENTIFIERS.fullmatch(key):
        return tuple(key.split('.'))
    out=[]; pos=0
    while pos < len(key):
        if key[pos] == '[' and out:
            try: value, end = json.JSONDecoder().raw_decode(key[pos+1:])
            except ValueError: raise ValueError('invalid quoted configuration key') from None
            pos += end+1
            if not isinstance(value,str) or not value or pos >= len(key) or key[pos] != ']': raise ValueError('invalid quoted configuration key')
            pos += 1
        else:
            match=IDENTIFIER.match(key,pos)
            if not match: raise ValueError('invalid configuration key')
            value=match.group();pos=match.end()
        if any(ord(c)<32 or ord(c)==127 for c in value): raise ValueError('invalid configuration key')
        out.append(value)
        if pos == len(key): break
        if key[pos] == '.':
            pos += 1
            if pos == len(key) or key[pos] == '[': raise ValueError('invalid configuration key')
        elif key[pos] != '[': raise ValueError('invalid configuration key')
    return tuple(out)


def name(path):
    result=''
    for part in path:
        result += ('.' if result else '')+part if IDENTIFIER.fullmatch(part) else '['+json.dumps(part,ensure_ascii=False)+']'
    return result


def lookup(doc, path, default=None):
    for part in path:
        if not isinstance(doc,dict) or part not in doc:return default
        doc=doc[part]
    return doc


def merge(base, overlay):
    result=copy.deepcopy(base)
    for key,value in overlay.items():
        if value is None:continue
        result[key]=merge(result.get(key,{}) if isinstance(result.get(key),dict) else {},value) if isinstance(value,dict) else copy.deepcopy(value)
    return result


def assign(doc,path,value,unset=False):
    node=doc
    parents=[]
    for part in path[:-1]:
        if part not in node:
            if unset or value is None:return
            node[part]={}
        if not isinstance(node[part],dict):raise ValueError('configuration path overlaps a scalar')
        parents.append((node,part))
        node=node[part]
    if unset or value is None:
        if path[-1] not in node:return
        del node[path[-1]]
        for parent,key in reversed(parents):
            if parent[key]:break
            del parent[key]
    else:node[path[-1]]=value


def read_defaults(root):
    from preference_files import combined
    data=combined(Path(root)/'default')
    return {g:data.get(g,{}) for g in GROUPS}


def dynamic(path):
    return next(((prefix,kind) for prefix,kind in DYNAMIC.items() if path[:len(prefix)]==prefix), ((),None))


def recognized(defaults,path):
    if path[:3] == ('apps', 'nvim', 'color_groups'):
        from nvim_color_groups import FAMILIES
        return len(path) == 3 or path[3] in FAMILIES and (
            len(path) == 4 or len(path) == 5 and path[4] in STYLE_FIELDS and path[4] != 'link')
    if path[:3]==('apps','nvim','icon_styles') and len(path)>3 and path[3] not in ('diagnostics.Error','diagnostics.Warn','diagnostics.Info','diagnostics.Hint'):return False
    if lookup(defaults,path,MISSING) is not MISSING:return True
    prefix,kind=dynamic(path)
    if not kind or len(path)<=len(prefix):return False
    rest=path[len(prefix):]
    if kind=='string':return len(rest)==1
    if kind == 'icons':
        from nvim_catalog import known_icon
        return len(rest) <= 6 and known_icon(rest)
    if kind=='highlights':return len(rest)==1 or len(rest)==2 and rest[1] in STYLE_FIELDS
    if kind=='entries':return len(rest)==1 or len(rest)==2 and rest[1] in ('icon','label','description','shortcut','state') or len(rest)==3 and rest[1] in ('icon','label','description','shortcut','state') and rest[2] in MENU_FIELDS
    return False


def style(value):
    if not isinstance(value,dict) or set(value)-STYLE_FIELDS:raise ValueError('invalid native style fields')
    for field,v in value.items():
        if v is None:continue
        if field in ('fg','bg','sp'):
            from style_config import validate
            if v != 'NONE':validate('colors',{'ui.foreground.'+('bg' if field=='bg' else 'fg'):v})
        elif field=='link':
            if not isinstance(v,str) or not re.fullmatch(r'[@A-Za-z_][\w.@:-]*',v):raise ValueError('invalid highlight link')
        elif field=='blend':
            if type(v) is not int or not 0<=v<=100:raise ValueError('blend must be 0..100')
        elif type(v) is not bool:raise ValueError('style attributes require booleans')


TITLE = ('apps', 'termux', 'title')
TITLE_BOUNDS = {'max_chars': (12, 128), 'interval_ms': (200, 4000)}


def enum_choices(path):
    if path[:3] == ('apps','tmux','git'):
        from git.mux_view import ENUMS as mux_choices
        return mux_choices.get(path[-1], ())
    if path[:3] == TITLE:
        if path[3:] == ('spinner', 'preset'):
            from cli_preferences import preset_choices
            return preset_choices('spinner')
        return {'preset': ('activity', 'project', 'application', 'workspace'),
                'mode': ('adaptive', 'always', 'static')}.get(path[-1], ())
    if path in (('apps', 'cli', 'spinner'), ('apps', 'cli', 'progress_bar')):
        from cli_preferences import preset_choices
        return preset_choices(path[-1])
    if path == ('apps', 'tmux', 'windows', 'order'):
        return ('hierarchy', 'manual')
    if path[:3] == ('apps', 'tmux', 'agents'):
        if len(path) == 5 and path[3] == 'fields':
            return ('auto', 'show', 'hide')
        return {'preset': ('compact', 'codex'), 'model_format': ('compact', 'full'),
                'reasoning_format': ('labels', 'icons', 'letters', 'full'),
                'context_label': ('counting-rods', 'dynamic', 'icon', 'compact', 'none'),
                'context_value': ('remaining', 'used'),
                'context_meter': ('used', 'remaining'),
                'context_color': ('dynamic', 'fixed')}.get(path[-1], ())
    if path[:2] == ('apps', 'tmux'):
        if path[2:] in (('tabs','digits'), ('session','digits'), ('windows','digits'),
                        ('indicators','subagents','digits')):
            from harness_indicators import NUMERAL_STYLES
            return NUMERAL_STYLES
        if len(path) == 5 and path[2] == 'indicators' and path[4] == 'icon_mode':
            return INDICATOR_MODES.get(path[3], ())
    if path == ('apps', 'config', 'list_view'):
        return CONFIG_LIST_VIEWS
    return ENUMS.get(path[-1], ())


def validate_value(defaults,path,value):
    if not recognized(defaults,path):raise ValueError('unknown configuration key: '+name(path))
    if value is None:return
    if path[:3] == ('apps','tmux','git'):
        from git.mux_view import validate
        for field in reversed(path[3:]):
            value = {field:value}
        validate(value)
        return
    if path[:3] == TITLE:
        if path[-1] in TITLE_BOUNDS:
            low, high = TITLE_BOUNDS[path[-1]]
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f'{path[-1]} requires an integer from {low} to {high}')
        if path[-1] in ('separator', 'embedded_separator') and (not isinstance(value, str) or len(value) > 12 or not all(c.isprintable() for c in value)):
            raise ValueError('title separator requires up to 12 printable characters')
    if path[:3] == ('apps', 'nvim', 'color_groups'):
        if len(path) == 5:
            style({path[-1]: value})
            return
        if not isinstance(value, dict):
            raise ValueError('Neovim color groups require a style object')
        for key, item in value.items():
            validate_value(defaults, (*path, key), item)
        return
    if path[:3] == ('apps', 'nvim', 'icons') and len(path) > 3:
        from nvim_catalog import validate_icon
        validate_icon(path[3:], value)
    if path[:4] == ('apps', 'nvim', 'dashboard', 'header') and len(path) == 5:
        from nvim_dashboard import validate
        validate(path[3:], value)
        return
    if path[:3] == ('apps', 'fzf', 'previewers') and len(path) == 4:
        from fzf_config import validate_previewers
        validate_previewers(path[-1], value)
        return
    if path == ('apps', 'yazi', 'tab_bar', 'labels'):
        if value not in YAZI_TAB_LABELS:
            raise ValueError('Yazi tab labels require ' + ', '.join(YAZI_TAB_LABELS))
        return
    if path in (('apps','cli','progress'), ('apps','git','view')):
        from cli_preferences import PROGRESS_MODES, VIEWS
        allowed = PROGRESS_MODES if path[-1] == 'progress' else VIEWS
        if not isinstance(value,str) or value not in allowed:
            raise ValueError(name(path)+' requires '+', '.join(allowed))
        return
    if path == ('apps','cleanup','checkpoint_min_age_days'):
        if type(value) is not int or not 0 <= value <= 36500:
            raise ValueError('cleanup checkpoint_min_age_days requires an integer 0..36500')
        return
    if path == ('apps', 'todo', 'sync', 'interval_seconds'):
        if type(value) is not int or not 5 <= value <= 3600:
            raise ValueError('todo.sync.interval_seconds requires an integer 5..3600')
        return
    if path[:2]==('apps','clipboard'):
        bounds={'max_entries':(1,10000),'max_age_days':(1,3650),'max_entry_bytes':(1,1048576),
                'poll_seconds':(1,10),'preview_lines':(1,40),'list_limit':(1,10000)}
        if len(path)==3 and path[-1] in bounds:
            low,high=bounds[path[-1]]
            if type(value) is not int or not low<=value<=high:raise ValueError('clipboard '+path[-1]+' requires integer '+str(low)+'..'+str(high))
            return
        if path[-1]=='exclude_patterns':
            if not isinstance(value,list) or len(value)>100 or any(not isinstance(v,str) or len(v)>512 or '\0' in v for v in value):raise ValueError('clipboard exclusions require up to 100 bounded glob patterns')
            return
    if path[:2]==('apps','tmux'):
        if path[2:]==('indicators','finished','seconds'):
            if type(value) is not int or not 1<=value<=60:
                raise ValueError('finished indicator duration must be 1..60 seconds')
            return
        if path[2:]==('indicators','subagents','format'):
            if not isinstance(value,str) or len(value)>64 or any(ord(c)<32 or 127<=ord(c)<160 for c in value):
                raise ValueError('subagent format requires up to 64 printable characters')
            return
        if path[2:3]==('codex_usage',):
            bounds={'refresh_seconds':(15,3600),'timeout_seconds':(1,60),
                    'max_stale_seconds':(15,86400),'green_at':(0,100),
                    'yellow_at':(0,100),'orange_at':(0,100)}
            if path[-1] in bounds:
                low,high=bounds[path[-1]]
                if type(value) is not int or not low<=value<=high:
                    raise ValueError('Codex quota '+path[-1]+' requires integer '+str(low)+'..'+str(high))
                return
        bounds={'location_refresh_seconds':(3600,86400),'sun_times_max_stale_seconds':(86400,604800)}
        if path[2:3]==('clock',) and path[-1] in bounds:
            low,high=bounds[path[-1]]
            if type(value) is not int or not low<=value<=high:raise ValueError('clock '+path[-1]+' requires integer '+str(low)+'..'+str(high))
            return
        choices={('clock','icon_mode'):('none','fixed','daylight'),('session','name_source'):('workspace','session','repository')}
        if path[2:] in choices:
            if value not in choices[path[2:]]:raise ValueError('invalid tmux choice: '+name(path))
            return
        if path[2:3]==('battery',) and path[-1] in ('critical','low'):
            if type(value) is not int or not 0<=value<=100:raise ValueError('battery threshold requires integer 0..100')
            return
    if path == ('apps','cli','markdown_viewer'):
        from markdown_viewer import CHOICES
        if not isinstance(value,str) or value not in CHOICES:
            raise ValueError('invalid Markdown viewer; allowed: ' + ', '.join(CHOICES))
        return
    if path in (('apps','wiki','list_details'), ('apps','wiki','reader')):
        allowed = ('summary','full') if path[-1]=='list_details' else ('auto','plain')
        if not isinstance(value,str) or value not in allowed:raise ValueError('invalid wiki '+path[-1]+'; allowed: '+', '.join(allowed))
        return
    if len(path) == 4 and path[:3] == ('formatting','apps','theme'):
        if type(value) is not int or not 0 <= value <= 4: raise ValueError('theme spacing requires an integer 0..4')
        return
    if path == ('formatting','apps','wiki','row_gap'):
        if type(value) is not int or not 0<=value<=4:raise ValueError('wiki row_gap requires an integer 0..4')
        return
    if path in (('apps','fonts','list_details'),('apps','fonts','preview','position')):
        allowed=('summary','full') if path[-1]=='list_details' else ('down','right')
        if not isinstance(value,str) or value not in allowed:raise ValueError('invalid font '+path[-1]+'; allowed: '+', '.join(allowed))
        return
    if path==('apps','fonts','preview','size'):
        if type(value) is not int or not 10<=value<=80:raise ValueError('font preview size requires an integer percentage 10..80')
        return
    if path == ('apps','cli','logo_gradient'):
        if value not in ('classic','installer'):raise ValueError('logo_gradient requires classic or installer')
        return
    if path == ('apps','cli','tagline'):
        if not isinstance(value,str) or len(value)>32768 or any(not char.isprintable() for char in value):
            raise ValueError('tagline requires a printable single-line string; empty hides the line')
        return
    if path in (('apps','bak','mode'), ('apps','bak','location')):
        allowed = ('move','copy') if path[-1] == 'mode' else ('store','adjacent')
        if value not in allowed: raise ValueError('backup '+path[-1]+' requires '+', '.join(allowed))
        return
    if path == ('apps','bak','store'):
        from pathlib import PureWindowsPath
        if (not isinstance(value,str) or not value or any(ord(c)<32 or ord(c)==127 for c in value)
                or not (value.startswith(('~/','~\\')) or Path(value).is_absolute() or PureWindowsPath(value).is_absolute())):
            raise ValueError('backup store requires an absolute or home-relative path')
        return
    if path == ('apps','setup','components'):
        from files.setup_components import COMPONENTS
        if not isinstance(value,list) or any(not isinstance(v,str) or v not in COMPONENTS for v in value) or len(set(value))!=len(value):
            raise ValueError('setup components require unique supported names')
    if path == ('apps','setup','resources'):
        if not isinstance(value,list) or any(not isinstance(v,str) or not re.fullmatch(r'[a-zA-Z0-9_-]+:[a-zA-Z0-9_.:-]+',v) for v in value) or len(set(value))!=len(value):
            raise ValueError('setup resources require unique qualified catalog IDs; [] means all applicable resources')
    if path[:2]==('formatting','apps') and len(path)==4 and path[2] in ('cli','menu') and path[-1]=='label_width':
        from row_layout import valid_width
        if not valid_width(value):raise ValueError('label_width requires integer 0..4096 or 1%..100%; zero uses spacing only')
        return
    if path[:3]==('apps','menu','popup') and len(path)==4 and path[-1] in ('width','height'):
        from menu_popup import valid_size
        if not valid_size(value):raise ValueError('popup size requires auto, fit, fill, 1%..100%, or an integer 1..10000')
        return
    if path[:3]==('apps','menu','popup') and len(path)==4 and path[-1] in ('position','border'):
        from menu_popup import POSITIONS,BORDERS
        allowed = POSITIONS if path[-1]=='position' else BORDERS
        if not isinstance(value,str) or value not in allowed:
            raise ValueError('invalid popup '+path[-1]+'; allowed: '+', '.join(allowed))
        return
    if path[:4]==('apps','menu','popup','colors') and len(path)==5:
        from fzf_config import validate_color,ATTRS
        if not isinstance(value,str) or ':' in value or value in ATTRS:raise ValueError('popup colors require one color')
        validate_color(value);return
    if path[:4]==('formatting','apps','nvim','lualine') and len(path)==6 and path[4]=='sections':
        if not isinstance(value,list) or any(v not in ('mode','root','diagnostics','filetype','path','symbols','profiler','debug','diff','progress','location') for v in value) or len(set(value))!=len(value):raise ValueError('lualine sections require unique named components')
    if path[:3]==('formatting','apps','tmux') and len(path)==4:
        if path[-1] in ('main_row','termux_row') and (type(value) is not int or value not in (0,1)):raise ValueError('tmux rows must be 0 or 1')
        if path[-1]=='rows' and (type(value) is not int or value not in (0,1,2)):raise ValueError('tmux rows must be auto (0), 1 or 2')
        if path[-1] in ('main_left','main_right','termux_left','termux_right'):
            if not isinstance(value,list) or any(v not in ('session','windows','git','indicators','clock','tabs','battery','codex_usage') for v in value) or len(set(value))!=len(value):raise ValueError('tmux sections require unique named components')
    if path[:4]==('formatting','apps','tmux','codex_usage') and path[-1]=='width':
        if type(value) is not int or not 0<=value<=20:raise ValueError('Codex quota width requires integer 0..20')
        return
    if path[:3]==('apps','fzf','colors') and len(path)==4:
        from fzf_config import validate_color
        if path[-1]=='nth':
            from fzf_config import ATTRS
            if not isinstance(value,str) or any(token not in ATTRS for token in value.split(':')):raise ValueError('FZF nth accepts attributes only')
        validate_color(value);return
    prefix,kind=dynamic(path)
    if isinstance(value,dict):
        if not isinstance(lookup(defaults,path,{}),dict) and kind not in ('highlights','entries','icons'):
            raise ValueError('invalid object for '+name(path))
        if kind=='highlights' and len(path)==len(prefix)+1:
            if not re.fullmatch(r'[@A-Za-z_][\w.@:-]*',path[-1]):raise ValueError('invalid native highlight key')
            style(value);return
        if kind=='entries' and len(path)==len(prefix)+2:
            if set(value)-{'fg','bg','bold','dim','italic','underline','strikethrough','reverse'}:raise ValueError('unsupported popup style field')
            for field,v in value.items():
                if v is not None:
                    from style_config import validate
                    validate('colors',{'ui.foreground.'+field:v})
            return
        for key,v in value.items():
            if not isinstance(key,str) or not key or any(ord(c)<32 or ord(c)==127 for c in key):raise ValueError('invalid configuration map key')
            validate_value(defaults,(*path,key),v)
        return
    if kind=='highlights' and len(path)==len(prefix)+2:style({path[-1]:value});return
    if kind=='entries' and len(path)==len(prefix)+3:
        from style_config import validate
        validate('colors',{'ui.foreground.'+path[-1]:value});return
    default=lookup(defaults,path,MISSING)
    if default is MISSING and kind in ('icons','string'):default=''
    if default is None:default=NULL_TYPES.get(path[-1],'')
    if type(value) is not type(default):raise ValueError('invalid type for '+name(path))
    if isinstance(value,str) and (any(ord(c)<32 or ord(c)==127 for c in value) or len(value)>32768):raise ValueError('invalid literal configuration value')
    choices = enum_choices(path)
    if choices and value not in choices:raise ValueError('invalid '+path[-1]+'; allowed: '+', '.join(choices))
    if type(value) is int and not 0<=value<=4096:raise ValueError('formatting integer must be 0..4096')
    if isinstance(value,list) and (len(value)>256 or any(not isinstance(v,str) or any(ord(c)<32 or ord(c)==127 for c in v) or len(v)>32768 for v in value)):raise ValueError('option lists require bounded literal strings')
    if kind=='icons' and (not isinstance(value,str) or len(value)>64 or any(ord(c)<32 for c in value)):raise ValueError('icons require short printable strings')


def validate_groups(root,data,defaults=None):
    from config_keys import document
    data=document(data,public=False)
    if data.get('colors'):
        raise ValueError('inline profile colors support only popup and menu entries; put semantic styles in schema 2 config.json or legacy colors.toml')
    defaults=read_defaults(root) if defaults is None else defaults
    for group in GROUPS:
        values=data.get(group,{})
        if not isinstance(values,dict):raise ValueError(group+' must be an object')
        validate_value(defaults,(group,),values)


def constraints(defaults, key):
    from config_keys import internal
    key=internal(key)
    if key.startswith('apps.tmux.git.'):
        from git.mux_view import BOUNDS
        field = key.split('.')[-1]
        if field in BOUNDS:
            lo, hi = BOUNDS[field]
            return dict(type='integer', syntax=f'Integer {lo}..{hi}')
        if field == 'overrides':
            return dict(type='array', syntax='Objects with absolute root, registered relative path and optional icon, layout, fg, bg and attributes')
        if field == 'layout':
            return dict(type='array', syntax='Ordered host, name, branch, remote-branch, divergence, remote, flags, stats or literal text')
    if key.startswith('apps.termux.title.'):
        field = key.split('.')[-1]
        if field in TITLE_BOUNDS:
            low, high = TITLE_BOUNDS[field]
            return dict(type='integer', syntax=f'Integer {low}..{high}')
        if field in ('separator', 'embedded_separator'):
            return dict(type='string', syntax='Up to 12 printable characters, including spaces')
    if key.startswith('apps.nvim.dashboard.header.'):
        from nvim_dashboard import constraints as header_constraints
        return header_constraints(parts(key)[-1])
    if key == 'apps.yazi.tab_bar.labels':
        return dict(type='string', choices=list(YAZI_TAB_LABELS))
    if key == 'apps.yazi.tab_bar.width':
        return dict(type='integer', syntax='Maximum label width in cells, 0..4096. Values 0..2 show only the tab number.')
    if key == 'apps.cli.markdown_viewer':
        from markdown_viewer import CHOICES, PRIORITY
        return dict(type='string', choices=list(CHOICES),
                    syntax='Auto: ' + ' > '.join(PRIORITY) + '; next document view; no theme publication or reload')
    if key.startswith('apps.fzf.previewers.'):
        from fzf_config import PREVIEWERS, preview_constraints
        kind = key.removeprefix('apps.fzf.previewers.')
        if kind in PREVIEWERS:
            return dict(preview_constraints(kind), examples=[lookup(defaults, parts(key)), []])
    if key in ('apps.cli.progress', 'apps.git.view'):
        from cli_preferences import PROGRESS_MODES, VIEWS
        return dict(type='string',choices=list(PROGRESS_MODES if key.endswith('progress') else VIEWS),
                    syntax='Next invocation; no theme publication or application reload')
    if key == 'apps.cleanup.checkpoint_min_age_days':
        return dict(type='integer', examples=[7,30,90], syntax='Minimum checkpoint age in days, 0..36500; next cleanup invocation')
    if key == 'apps.todo.sync.interval_seconds':
        return dict(type='integer', examples=[5, 30, 60, 3600], syntax='Integer 5..3600 seconds')
    if key=='apps.tmux.indicators.subagents.format':
        from harness_indicators import FORMATS
        return dict(type='string', choices=list(FORMATS),
                    syntax="none shows just the count. * inserts it, '*' prints an asterisk. Plain labels append the count.")
    if key=='apps.tmux.indicators.finished.seconds':
        return dict(type='integer',syntax='Selected window flash duration in seconds, 1..60')
    choices={'apps.tmux.clock.icon_mode':['none','fixed','daylight'],'apps.tmux.session.name_source':['workspace','session','repository']}
    if key in choices:return dict(type='string',choices=choices[key])
    if key in ('apps.tmux.clock.location_refresh_seconds','apps.tmux.clock.sun_times_max_stale_seconds'):
        bounds=(3600,86400) if key.endswith('location_refresh_seconds') else (86400,604800)
        return dict(type='integer',syntax='Seconds '+str(bounds[0])+'..'+str(bounds[1]))
    if key in ('apps.tmux.battery.critical','apps.tmux.battery.low'):return dict(type='integer',syntax='Integer 0..100; null retains provider threshold')
    if key.startswith('apps.tmux.codex_usage.'):
        bounds={'refresh_seconds':(15,3600),'timeout_seconds':(1,60),
                'max_stale_seconds':(15,86400),'green_at':(0,100),
                'yellow_at':(0,100),'orange_at':(0,100)}
        field=key.rsplit('.',1)[-1]
        if field in bounds:
            low,high=bounds[field]
            return dict(type='integer',syntax='Integer '+str(low)+'..'+str(high)+
                        ('; percentage lower bound; orange < yellow < green' if field.endswith('_at') else ' seconds'))
    if key=='formatting.apps.tmux.codex_usage.width':return dict(type='integer',syntax='Integer 0..20 cells; zero uses natural width')
    """Describe validated typed controls for explain, editing and completion."""
    path = parts(key)
    if not recognized(defaults, path): return {}
    default = lookup(defaults, path)
    if path in (('apps','wiki','list_details'), ('apps','wiki','reader')):
        return dict(type='string',choices=['summary','full'] if path[-1]=='list_details' else ['auto','plain'])
    if len(path) == 4 and path[:3] == ('formatting','apps','theme'):
        return dict(type='integer',examples=[0,1,2],syntax='Integer 0..4 terminal cells')
    if path == ('formatting','apps','wiki','row_gap'):
        return dict(type='integer',examples=[0,1,2],syntax='Integer 0..4 blank lines between Wiki records')
    if path[:2]==('apps','clipboard'):
        bounds={'max_entries':(1,10000),'max_age_days':(1,3650),'max_entry_bytes':(1,1048576),
                'poll_seconds':(1,10),'preview_lines':(1,40),'list_limit':(1,10000)}
        if path[-1] in bounds:
            low,high=bounds[path[-1]]
            return dict(type='integer',syntax='Integer '+str(low)+'..'+str(high),examples=[lookup(defaults,path)])
        if path[-1]=='exclude_patterns':return dict(type='array',syntax='Up to 100 case-sensitive text glob patterns',examples=[[],['*password*']])
    if path in (('apps','fonts','list_details'),('apps','fonts','preview','position')):
        return dict(type='string',choices=['summary','full'] if path[-1]=='list_details' else ['down','right'])
    if path==('apps','fonts','preview','size'):
        return dict(type='integer',examples=[25,33,50],syntax='Integer 10..80 percent of the picker height or width')
    if path == ('apps','cli','logo_gradient'):
        return dict(type='string', choices=['classic','installer'], syntax='Classic vertical blue/cyan or installer horizontal hint/info/accent')
    if path == ('apps','cli','tagline'):
        return dict(type='string',syntax='Printable single-line root help tagline; empty hides the line; null resets to inherited text; next invocation')
    if path in (('apps','bak','mode'), ('apps','bak','location')):
        return dict(type='string', choices=['move','copy'] if path[-1]=='mode' else ['store','adjacent'])
    if path == ('apps','bak','store'):
        return dict(type='string', syntax='Absolute or home-relative backup directory; applied on the next invocation')
    if path == ('apps','setup','components'):
        from files.setup_components import COMPONENTS
        return dict(type='array', examples=[list(COMPONENTS[:6]), ['core']], syntax='Unique component names: '+', '.join(COMPONENTS))
    if path == ('apps','setup','resources'):
        return dict(type='array', examples=[[], ['dots:git']], syntax='Qualified catalog IDs; [] selects all applicable enabled files')
    if path[:2]==('formatting','apps') and len(path)==4 and path[2] in ('cli','menu') and path[-1]=='label_width':
        return dict(type='column-width', examples=['25%','40%','50%',16,24,0],
                    syntax='Integer 0..4096 cells or 1%..100% of the terminal/popup width; 0 uses label_gap only')
    prefix, kind = dynamic(path)
    if path == prefix:
        return dict(type='object')
    if kind in ('highlights', 'entries'):
        field_depth = len(prefix) + (2 if kind=='highlights' else 3)
        if len(path) < field_depth: return dict(type='object')
        if path[-1] in ('fg', 'bg', 'sp'):
            return dict(type='color', examples=['accent', '#89b4fa', 'palette.blue', 'colors.daylight.day.fg'], syntax='Semantic role, palette.NAME, shared .fg/.bg configuration reference or #RRGGBB'+('; NONE is also accepted' if kind=='highlights' else ''))
        if path[-1] == 'link': return dict(type='string')
        if path[-1] == 'blend': return dict(type='integer', syntax='Integer 0..100')
        return dict(type='boolean', choices=[True,False])
    if kind in ('icons', 'string'): return dict(type='string')
    if path[:3] == ('apps', 'menu', 'popup') and len(path) == 4:
        from menu_popup import POSITIONS, BORDERS, SIZES, SIZE_PRESETS
        if path[-1] in ('position', 'border'):
            return dict(type='string', choices=list(POSITIONS if path[-1]=='position' else BORDERS))
        if path[-1] in ('width', 'height'):
            return dict(type='size', choices=list(SIZES), examples=[*SIZE_PRESETS, 80 if path[-1]=='width' else 24],
                        syntax='auto: controller layout; fit: known content (90% cap); fill: full client; 1%..100%; integer 1..10000 '+('columns' if path[-1]=='width' else 'rows'))
    if path[:4] == ('apps', 'menu', 'popup', 'colors') and len(path) == 5:
        return dict(type='color', examples=['accent', '#89b4fa', 'default', 'palette.blue', 'colors.daylight.day.fg'], syntax='Semantic role, palette.NAME, shared .fg/.bg configuration reference, #RRGGBB, or quoted terminal color index 0..255')
    if path[:3] == ('formatting', 'apps', 'tmux') and path[-1] in ('main_row', 'termux_row', 'rows'):
        return dict(type='integer', choices=[0, 1, 2] if path[-1]=='rows' else [0, 1])
    choices = enum_choices(path)
    if choices and lookup(defaults,path,MISSING) is not MISSING:
        return dict(type='string', choices=list(choices))
    if default is None: default = NULL_TYPES.get(path[-1], '')
    if type(default) is bool: return dict(type='boolean', choices=[True, False])
    if type(default) is int: return dict(type='integer', syntax='Integer 0..4096')
    return dict(type={str:'string', list:'array', dict:'object'}.get(type(default), 'value'))


def constraint_details(spec):
    def literal(value): return value if isinstance(value,str) else json.dumps(value)
    rows = [('Type', spec['type'])] if spec else []
    if spec.get('choices'): rows.append(('Allowed', ', '.join(literal(v) for v in spec['choices'])))
    if spec.get('syntax'): rows.append(('Format', spec['syntax']))
    if spec.get('examples'): rows.append(('Examples', ', '.join(literal(v) for v in spec['examples'])))
    return rows


def activation(key):
    from config_keys import internal
    path=parts(internal(key))
    if path[:3] == ('apps', 'todo', 'sync'):
        return 'todo', 'next Todo invocation or sync cycle'
    if path[:3] == TITLE:
        return 'termux', 'next title update or new shell, no theme refresh'
    if path[:3] == ('apps', 'fzf', 'previewers'):
        return 'fzf', 'next preview'
    if path[:3] == ('apps', 'tmux', 'agents') and path[-1] != 'spinner':
        return 'tmux', 'visual publication and next wrapped client poll or Dots attachment'
    app=path[1] if path[0]=='apps' else path[2] if path[:2]==('formatting','apps') else ''
    return (app, {'tmux':'visual publication; verified tmux servers receive owned controls',
                  'yazi':'next Yazi launch',
                  'completion':'next Zsh prompt and completion',
                  'nvim':'visual publication; Neovim refreshes on focus',
                  'fzf':'visual publication; existing shells follow on the next prompt',
                  'menu':'next popup', 'fonts':'next Fonts invocation or popup',
                  'wiki':'next Wiki invocation or popup', 'clipboard':'next invocation or watcher poll'}.get(app,'next invocation'))


def candidates(root, key):
    if key.startswith('apps.codex.'):
        from codex_notifications import constraints as native_constraints
        spec=native_constraints(key)
        return [str(v) if isinstance(v,str) else json.dumps(v) for v in [*spec.get('choices', []), *spec.get('examples', [])]]
    if key.startswith('apps.pkgs.'):
        from config_pkgs import constraints as native_constraints
        spec = native_constraints(key)
        return [str(v) if isinstance(v,str) else json.dumps(v) for v in [*spec.get('choices', []), *spec.get('examples', [])]]
    try: spec = constraints(read_defaults(root), key)
    except (OSError, ValueError): return []
    return [str(v) if isinstance(v,str) else json.dumps(v) for v in [*spec.get('choices', []), *spec.get('examples', [])]]


def validate_effective(values, defaults, styles, platform):
    """Cross-field and color-reference checks shared by edits and imports."""
    from config_keys import identity_reference
    for path,value in leaves(values):
        if path[:1] not in (('apps',),('formatting',)):continue
        if path == ('apps', 'nvim', 'dashboard', 'header', 'gradient') and isinstance(value, list):
            colors = value
        elif isinstance(value,str) and (path[:3]==('apps','fzf','colors') or constraints(defaults,name(path)).get('type')=='color'):
            colors = value.split(':')
        else:
            continue
        for token in colors:
            if identity_reference(token, public=False).startswith('colors.'):styles.color(token)
    from tmux_config import validate_layout
    validate_layout(lookup(values,('formatting','apps','tmux'),{}),platform)
    battery=lookup(values,('apps','tmux','battery'),{})
    if battery.get('critical') is not None and battery.get('low') is not None and battery['critical']>=battery['low']:
        raise ValueError('critical battery threshold must be below low')
    quota=lookup(values,('apps','tmux','codex_usage'),{})
    if quota.get('max_stale_seconds',300)<quota.get('refresh_seconds',90):
        raise ValueError('Codex quota maximum stale age must be at least its refresh interval')
    if not quota.get('orange_at',10)<quota.get('yellow_at',25)<quota.get('green_at',50):
        raise ValueError('Codex quota thresholds require orange_at < yellow_at < green_at')


def leaves(doc,path=()):
    if isinstance(doc,dict) and doc:
        for key,value in doc.items():yield from leaves(value,(*path,key))
    else:yield path,doc


class Controls:
    def __init__(self,root=None,selected=None,*,defaults=False,replacements=None):
        from profile_config import checkout,context
        from preference_files import layers, combined
        self.root=checkout(root)
        self.defaults_only = defaults
        default_document=combined(self.root/'default', replacements=replacements)
        self.defaults={g:default_document.get(g,{}) for g in GROUPS}
        from profile_overrides import scoped
        self.selected=scoped(selected) if selected is not None else context(self.root)
        self.paths=[];self.layers=[];self.values=copy.deepcopy(self.defaults)
        inputs=layers(self.root/'default', replacements=replacements)
        for layer in [] if defaults else self.selected['layers']:
            inputs.extend(layers(Path(layer['root']), layer, replacements))
        for path,data in inputs:
            self.paths.append(path)
            if path.parent != self.root/'default': validate_groups(self.root,data,self.defaults)
            values={g:data.get(g,{}) for g in GROUPS}
            self.layers.append((path,values));self.values=merge(self.values,values)

    @property
    def nvim_view(self):
        if not hasattr(self, '_nvim_view'):
            from nvim_catalog import defaults
            import stat
            from files.file_platform import state_root
            from profile_config import context
            palette = {}
            if not self.defaults_only and self.selected['layers'] == context(self.root)['layers']:
                try:
                    p = state_root()/'current/theme/palette.json'
                    metadata = p.lstat()
                    if stat.S_ISREG(metadata.st_mode) and metadata.st_size <= 2 * 1024 * 1024:
                        candidate = json.loads(p.read_text(encoding='utf-8'))
                        if isinstance(candidate, dict) and isinstance(candidate.get('colors'), dict):
                            palette = candidate
                except (OSError, ValueError):
                    pass
            native = self.values.get('apps', {}).get('nvim', {})
            self._nvim_view = {**native, **defaults(native, palette)}
            self._nvim_view.pop('icon_styles', None)
        return self._nvim_view

    def catalog_values(self):
        return {**self.values, 'apps': {**self.values.get('apps', {}), 'nvim': self.nvim_view}}

    def resolve(self,key):
        from config_keys import internal
        key=internal(key)
        path=parts(key)
        if not recognized(self.defaults,path):raise ValueError('unknown configuration key: '+key)
        declarations=[]
        for source,doc in self.layers:
            value=lookup(doc,path,MISSING)
            if value is not MISSING and value is not None:declarations.append(dict(value=value,source=str(source)))
        native = path[:2] == ('apps', 'nvim') and path[2:3] in (('icons',), ('highlights',), ('color_groups',), ())
        value = lookup(self.nvim_view, path[2:]) if native else lookup(self.values, path)
        source = declarations[-1]['source'] if declarations else None
        if not source and len(path) == 5 and path[:3] == ('apps', 'nvim', 'highlights'):
            from nvim_catalog import inherited_field
            from config_namespace import public_key
            origin = inherited_field(self.values.get('apps', {}).get('nvim', {}), *path[3:])
            if origin and origin != path[2:]:
                owner = name((*path[:2], *origin))
                return dict(self.resolve(owner), value=value, inherited_from=public_key(owner))
        if native and not source:
            if value is not None:
                source = 'Neovim shipped defaults'
            elif path[2:3] in (('highlights',), ('color_groups',)):
                source = 'Neovim colorscheme at runtime'
        return dict(value=value, source=source, declarations=declarations)

    def keys(self, *, nvim=True):
        values = self.catalog_values() if nvim else self.values
        return sorted({name(path) for path, _ in leaves(values)} | set(GROUPS))


@lru_cache(maxsize=1)
def _current(root,state):
    from profile_config import context
    return Controls(root,context(root))


def current():
    from profile_config import checkout
    from files.file_platform import state_root
    return _current(str(checkout()),str(state_root()))


current.cache_clear=_current.cache_clear


def value(key,default=None):
    try:result=current().resolve(key)['value']
    except (OSError,ValueError):return default
    return default if result is None else result


if __name__ == '__main__':
    import sys
    from profile_config import checkout
    if len(sys.argv) == 3 and sys.argv[1] == '__values':
        try:
            for candidate in candidates(checkout(),sys.argv[2]): print(candidate)
        except (OSError, ValueError): sys.exit(1)
    else: sys.exit(2)
