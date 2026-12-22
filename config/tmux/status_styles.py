"""Literal component rendering from the published snapshot, with no refresh."""
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import stat
import unicodedata

ATTRS={'bold':'bold','dim':'dim','italic':'italics','underline':'underscore','reverse':'reverse','strikethrough':'strikethrough'}
COLOR=re.compile(r'(?:#[0-9a-fA-F]{6}|default|(?:bright_?)?(?:black|red|green|yellow|blue|magenta|cyan|white)|foreground|background|muted)\Z')


def read_preferences():
    """Read a fresh snapshot, distinguishing missing defaults from invalid data."""
    base = (os.environ.get('LOCALAPPDATA') or Path.home()/'AppData/Local') if os.name == 'nt' else Path.home()/'.local/state'
    path = Path(os.environ.get('XDG_STATE_HOME') or base)/'dots/current/theme/preferences.json'
    try:
        info = path.lstat()
    except FileNotFoundError:
        return {}
    if not stat.S_ISREG(info.st_mode) or info.st_size > 4*1024*1024:
        raise ValueError('unsafe tmux preferences')
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema') != 1:
        raise ValueError('unsupported tmux preferences')
    return data.get('apps', {}).get('tmux', {})


@lru_cache(maxsize=1)
def preferences():
    try:
        return read_preferences()
    except (OSError, ValueError, AttributeError, RecursionError):
        return {}


def plain_text(value):
    return ''.join(c for c in str(value) if ord(c)>=32 and not 127<=ord(c)<160)


def literal(value):
    return plain_text(value).replace('#','##')


def cells(value):
    value=re.sub(r'##|#\[[^]]*\]',lambda match:'#' if match[0]=='##' else '',value)
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in ('W','F') else 1 for c in value)


def style_fields(role, prefs):
    fields = prefs.get('colors', {}).get(role, {})
    return {field: value for field, value in fields.items()
            if (field in ('fg', 'bg') and isinstance(value, str) and COLOR.fullmatch(value))
            or (field in ATTRS and type(value) is bool)}


def tmux_color(value):
    return {'foreground':'default','background':'default','muted':'brightblack'}.get(value,value.replace('bright_','bright'))


def edge_color(value, fallback):
    if isinstance(value, str) and COLOR.fullmatch(value):
        color = tmux_color(value)
        if color != 'default':
            return color
    return fallback


def edge_style(text, prefs, *roles, background=None, alert_base=None):
    """Paint the theme background over the section's own background."""
    if text not in ('▏', '▕'):
        return ''
    fg = edge_color(prefs.get('background'), '')
    if alert_base is not None:
        # Typed alerts and overflow badges already carry their own background.
        return alert_base + (f'#[fg={fg}]' if fg else '')
    for role in reversed(roles):
        value = style_fields(role, prefs).get('bg')
        if value:
            background = value
            break
    bg = edge_color(background, fg or 'black')
    return f'#[fg={fg or bg},bg={bg},nobold,nodim,noreverse,nounderscore]'


def divider(role, text, prefs, base=''):
    """Isolate each divider from the adjacent labels and overflow markers."""
    if not text:
        return ''
    color = style(role, style('ui.separator', base, prefs), prefs)
    return '#[default]' + color + literal(text) + '#[default]'


def surrounds(component, state, base, prefs, *roles, background=None):
    """Draw the same normal and typed alert edges on session and tab labels."""
    fmt = format_for(component, prefs)
    alert = state in ('alert', 'finished', 'plan_ready')
    if alert:
        fmt = fmt.get('alert', {})
    spans = [component + '.surround']
    if state == 'plan_ready':
        spans.append(component + '.finished.surround')
    spans.append(component + '.' + state + '.surround')
    def edge(side, default):
        text = fmt.get(side, default)
        if not text:
            return ''
        # A pending implementation choice extends its label color to both edges.
        result = base
        if text == default and state != 'plan_ready':
            result = edge_style(text, prefs, *roles, *spans, background=background,
                                alert_base=base if alert else None) or base
        for role in spans:
            result = style(role, result, prefs)
        return '#[default]' + result + literal(text) + '#[default]'
    return edge('before', '▏'), edge('after', '▕')


def alert_badge(component, kind, text, base, prefs, width):
    """Keep the warning visible even when configured surrounds cannot fit."""
    state = kind if kind in ('finished', 'plan_ready') else 'alert'
    before, after = surrounds(component, state, base, prefs)
    if cells(before + text + after) > width:
        text = '!'
        if cells(before + text + after) > width:
            before = after = ''
    return before + base + text + '#[default]' + after


def style(role,base='',prefs=None,*,fields=None,fill=False):
    prefs=preferences() if prefs is None else prefs
    values=[]
    for field, value in style_fields(role, prefs).items():
        if fields is not None and field not in fields:
            continue
        if field in ('fg','bg'):
            value=tmux_color(value)
            if fill and field=='bg':
                values.append('fill='+value)
            values.append(field+'='+value)
        else:
            values.append(('' if value else 'no')+ATTRS[field])
    return base+('#['+','.join(values)+']' if values else '')


def span(role,text,base='',prefs=None):
    return '#[default]'+style(role,base,prefs)+literal(text)+'#[default]'+base


def format_for(component,prefs=None):
    return (preferences() if prefs is None else prefs).get('formatting',{}).get(component,{})


def glyph(role,fallback,prefs=None):
    return (preferences() if prefs is None else prefs).get('icons',{}).get(role,fallback)
