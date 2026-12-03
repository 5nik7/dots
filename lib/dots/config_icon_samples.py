"""Read-only evidence for Config glyph samples outside colors/icons.toml."""
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re

from resources import Resources, read_data
from terminal_style import display_sgr, overlay_sgr


# Representative menu entries, from menu_cli, keys.presentation, wttr.browser
# and menu_sessions. The last flag records whether that entry has icon_role.
MENU_ENTRIES = {
    'files.configuration': ('dots:config', True),
    'files.directory': ('dots:files', True),
    'git.repository': ('dots:git', True),
    'status.todo': ('dots:todo', True),
    'navigation.keys': ('dots:keys', True),
    'navigation.session': ('dots:tmux', True),
    'navigation.help': ('dots:help', True),
    'navigation.back': ('wttr:main:back', True),
    'navigation.refresh': ('wttr:main:refresh', True),
    'navigation.new': ('session-actions:new', False),
    'navigation.edit': ('session-actions:rename', False),
    'navigation.delete': ('session-actions:delete', False),
    'weather.title': ('dots:wttr', True),
    **{'weather.'+role: ('wttr:main:'+entry, True) for role, entry in
       (('daily','daily'), ('hourly','hourly'), ('location','location'), ('units','units'))},
}


def menu_entry(role):
    if role == 'navigation.codex': role = 'applications.codex'
    if role.startswith('applications.'):
        return 'keys:categories:'+role.split('.')[1], True
    return MENU_ENTRIES.get(role)


@lru_cache(maxsize=1)
def menu_icon_roles():
    """Map registered menu entries to the role consumed for their icon."""
    from style_catalog import icon_roles
    result = {}
    for role in sorted(icon_roles()):
        entry = menu_entry(role)
        if entry and entry[1]:
            # Prefer an application's registered identity over a navigation alias.
            result.setdefault(entry[0], role)
    return result


def tmux_colors(root, published=None):
    """Read literal statusline colors, with the active theme loaded after tmux.conf."""
    paths = [root / 'config/tmux/tmux.conf']
    if published is not None:
        paths.append(published / 'tmux.conf')
    assignment = re.compile(r"""^set -g @dots-([a-z0-9-]+) ["']?(#[0-9A-Fa-f]{6}|[a-z0-9]+)["']?$""", re.M)
    terminal = ('black', 'red', 'green', 'yellow', 'blue', 'magenta', 'cyan', 'white')
    colors = {}
    for path in paths:
        for option, value in assignment.findall(read_data(path)):
            base = value.removeprefix('bright')
            if base in terminal:
                index = terminal.index(base) + (8 if value.startswith('bright') else 0)
                value = 'color' + str(index)
            elif match := re.fullmatch(r'colou?r([0-9]{1,3})', value):
                index = int(match[1])
                if index > 255:
                    continue
                value = 'color' + str(index) if index < 16 else f'ansi({index})'
            elif value not in ('default', 'reset') and not value.startswith('#'):
                continue
            colors[option] = value
    return colors


@dataclass(frozen=True)
class ResourceSample:
    fields: dict
    code: str
    context: str
    source: str
    annotation: str


class PublishedSamples:
    """Use the consumer's bounded snapshot, never publish or resolve a theme.

    The table owns filename matching. colors.json supplies actual rule fields;
    Vivid-only suffixes must not be guessed from a coincidentally equal color.
    """
    def __init__(self, styles, root=None, *, active=True):
        self.styles = styles if active else styles.without_published_palette()
        self.resources = Resources(root)
        self.active = active
        self._gitmux = None
        # A publication can switch the current link between reading colors.json
        # and the first lazy filename/Git lookup in the same report.
        if active:
            try:
                self.resources.root = self.resources.root.resolve()
            except (OSError, RuntimeError):
                pass
        try:
            doc = json.loads(read_data(self.resources.root/'colors.json')) if active else {}
            self.doc = doc if isinstance(doc,dict) and doc.get('schema') == 1 else {}
        except ValueError:
            self.doc = {}
        # A stale/malformed optional snapshot must not hide core Config rows.
        for section in ('rules','styles'):
            groups=self.doc.get(section,{})
            if not isinstance(groups,dict) or any(not isinstance(entries,dict) or
                    any(not isinstance(rule,dict) for rule in entries.values()) for entries in groups.values()):
                self.doc={};break
        self.files = {}
        for line in read_data(Path(__file__).with_name('resources.tsv')).splitlines():
            fields = line.split('\t')
            if len(fields) != 5: continue
            group, key, role, mime, _ = fields
            if role in self.files or key in ('missing','broken_symlink'): continue
            if group == 'kind': self.files[role] = (key, key, None)
            elif group in ('name','suffix'):
                self.files[role] = (key, 'file', mime if mime != '-' else None)

    def annotation(self, group, key, fields=('fg','bg')):
        if not fields:return ''
        if group == 'suffix':
            return ('Vivid suffix ' if self.doc else 'LS_COLORS suffix ') + json.dumps(key)
        if group == 'default_mime': group = 'mime'
        rules = self.doc.get('rules',{})
        rule = rules.get(group,{}).get(key)
        if not isinstance(rule,dict): return ''
        sources = []
        for field in fields:
            owner, name, current, seen = group, key, rule, set()
            while field not in current and isinstance(current.get('use'),str) and current['use'] not in seen:
                owner, name = 'type', current['use']; seen.add(name)
                current = rules.get(owner,{}).get(name,{})
            if field in current:
                source = owner+'.'+name if owner in ('type','git') else owner+'['+json.dumps(name)+']'
                sources.append(source+'.'+field)
        return 'file-colors.toml: '+', '.join(sources) if sources else ''

    def _native(self, role, fields, *, fallback):
        if role.startswith('git.status.'):
            key = role.rsplit('.',1)[-1]
            key = {'type_changed':'modified', 'selected':'staged'}.get(key,key)
            code, published = self.resources.match_git_style(key, published=self.active)
            annotation = self.annotation('git',key,fields) if published else ''
            source = (annotation+' (published)' if annotation else
                      ('git-styles.tsv: ' + key if published else 'Git '+key+' fallback'))
            context = 'default status heading, unstaged when applicable'
            return code, context, source, source+'; '+context
        if role in self.files:
            name, kind, mime = self.files[role]
            code, rule = self.resources.match_style(name, kind, mime, rows=None if self.active else ())
            source = self.annotation(*rule) if rule else ''
            if source or fallback:
                annotation = self.annotation(*rule,fields) if rule else ''
                if not source:
                    source = (rule[0]+' '+json.dumps(rule[1])) if rule else kind+' fallback'
                return code, name, source, annotation+' (published; '+name+')' if annotation else ''
        # Branch and host glyphs share their identity's complete Git style.
        # Other Git glyphs are consumed by Gitmux, which uses only its fg.
        if role.startswith('hosts.') or role == 'git.branch':
            key = 'branch' if role == 'git.branch' else 'repo'
            code, published = self.resources.match_git_style(key, published=self.active)
            source = self.annotation('git', key) if published else ''
            if source or fallback:
                annotation = self.annotation('git',key,fields) if published else ''
                context = 'branch' if key == 'branch' else 'repository, not owned'
                source = source or ('git-styles.tsv: ' + key if published else 'Git '+key+' fallback')
                return code, context, source, annotation+' (published; '+context+')' if annotation else ''
        if role in ('git.added','git.ahead','git.behind','git.clean','git.conflict',
                    'git.deleted','git.modified','git.staged','git.untracked'):
            key = role.split('.')[1]
            style = self.doc.get('styles',{}).get('git',{}).get(key,{})
            annotation = self.annotation('git',key,('fg',))
            if isinstance(style.get('fg'),str) and re.fullmatch(r'#[0-9a-fA-F]{6}|reset',style['fg']) and (annotation or fallback):
                # Same generated git_<role> token and fixed Gitmux attributes.
                code = self.styles.sgr_fields(dict(fg=style['fg'],bold=key in ('modified','untracked')))
                return code, 'Gitmux', annotation or 'published Git color', annotation+' (published; Gitmux)' if annotation else ''
            if fallback:
                # Unpublished Gitmux reads literal terminal colors from tmux.conf.
                if self._gitmux is None:
                    self._gitmux = tmux_colors(self.styles.root, self.resources.root if self.active else None)
                option = 'gitmux-' + key
                color = self._gitmux.get(option, 'default')
                if color.startswith('color'):
                    code = '38;5;' + color.removeprefix('color')
                elif color.startswith('ansi('):
                    code = '38;5;' + color.removeprefix('ansi(').removesuffix(')')
                else:
                    code = self.styles.sgr_color(color)
                if key in ('modified','untracked'):
                    code = '1;' + code
                source = 'tmux.conf: @dots-' + option if option in self._gitmux else 'Gitmux terminal default'
                return code, 'Gitmux', source, ''
        return None

    def sample(self, role, fields=('fg','bg')):
        """The original glyph API returns the unmodified source SGR and evidence."""
        native = self._native(role, fields, fallback=False)
        return (native[0], native[3]) if native else None

    def effective(self, role):
        """Return the same resolved file/identity icon style used by CLI output."""
        from config_namespace import public_key
        overrides = {}
        if role.startswith(('files.', 'hosts.')) or role == 'git.branch':
            overrides = {k: v for k, v in self.styles.style('icons.'+role, app='cli').items() if v is not None}
        native = self._native(role, tuple(k for k in ('fg','bg') if k not in overrides), fallback=True)
        if native is None:
            return None
        code, context, source, annotation = native
        if context != 'Gitmux':
            code = self.styles.code(code)
        if role.startswith('files.'):
            code = overlay_sgr(code, overrides, self.styles)
        else:
            # Git's repository/branch glyphs are tokens inside an identity span.
            # The generic renderer emits a sparse SGR over the heading style.
            code = '0;' + code
            if overrides:
                code += ';' + self.styles.sgr_fields(overrides)
        rendered = display_sgr(code)
        fields = {key: value for key, value in rendered.items() if value is not False}
        for key, value in overrides.items():
            if key in ('fg', 'bg') or bool(rendered.get(key)) == value:
                fields[key] = value
        fields = {**{key: fields[key] for key in ('fg', 'bg') if key in fields}, **fields}
        annotations = [annotation] if annotation else []
        for field in ('fg', 'bg'):
            if field in overrides:
                declarations = self.styles.resolve('colors', 'icons.'+role+'.'+field, 'cli')['declarations']
                if declarations:
                    annotations.append(public_key(declarations[-1]['key'], type_first=True))
        return ResourceSample(fields, code, context, source, ', '.join(annotations))
