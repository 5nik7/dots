"""Read-only resource presentation. No theme resolution, content reads or subprocesses."""
import fnmatch
import os
from pathlib import Path
import re
import stat
import unicodedata

LIMIT = 2 * 1024 * 1024
SGR = re.compile(r'[0-9;]{1,128}\Z')
CORE = dict(fi='file', di='dir', ln='symlink', or_='broken_symlink', mi='missing',
            ex='executable', pi='fifo', so='socket', bd='block_device', cd='character_device')
CORE['or'] = CORE.pop('or_')
DEFAULTS = dict(file='95', dir='1;94', symlink='96', broken_symlink='91',
                missing='95', executable='92', fifo='93', socket='95',
                block_device='93', character_device='93')


def clean(value):
    return ''.join(c if c.isprintable() or unicodedata.category(c) == 'Co'
                   else repr(c)[1:-1] for c in str(value))


def cells(value):
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in value)


def wrap(value, width):
    """Wrap inert text, preserving every character, including spaces in paths."""
    part, used = '', 0
    for c in value:
        size = cells(c)
        if used + size > width and part:
            boundary = max(part.rfind('/'), part.rfind(' ')) + 1
            if boundary and cells(part[:boundary]) >= width // 2:
                yield part[:boundary]
                part = part[boundary:]
                used = cells(part)
            else:
                yield part
                part, used = '', 0
        part += c
        used += size
    yield part


def wrap_spans(spans, width):
    """Yield each wrapped line of clean text and its original style spans."""
    index, offset = 0, 0
    for line in wrap(''.join(text for text, _ in spans), width):
        pieces = []
        remaining = len(line)
        while remaining:
            text, style = spans[index]
            count = min(remaining, len(text) - offset)
            if count:
                pieces.append((text[offset:offset + count], style))
            remaining -= count
            offset += count
            if offset == len(text):
                index += 1
                offset = 0
        yield line, pieces


def read_data(path):
    try:
        # Refuse FIFOs/devices and symlinked payloads; generation directories may be links.
        if not stat.S_ISREG(path.lstat().st_mode) or path.stat().st_size > LIMIT:
            return ''
        with path.open(encoding='utf-8') as stream:
            return stream.read(LIMIT + 1)
    except (OSError, UnicodeError):
        return ''


def suffix_rows(entries, group):
    """GNU suffix case-collision rules, shared with file-colors.py's matcher."""
    groups, ordered = {}, []
    for key, code in reversed(entries):
        entry = dict(key=key, code=code)
        groups.setdefault(key.lower(), []).append(entry)
        ordered.append(entry)
    for items in groups.values():
        for i, item in enumerate(items):
            if item.get('shadowed'):
                continue
            folded = False
            for older in items[i+1:]:
                if older.get('shadowed'):
                    continue
                if item['key'] == older['key'] or folded:
                    older['shadowed'] = True
                elif item['code'] == older['code']:
                    older['shadowed'], folded = True, True
                else:
                    item['exact'] = older['exact'] = True
    return [(group, e['key'], e['code'] or '0', 'exact' if e.get('exact') else 'fold')
            for e in ordered if not e.get('shadowed')]


def legacy_rows(text):
    types, suffixes = {}, []
    # Escaped legacy entries have no portable Bash fallback; ignore them safely.
    for item in text.strip().split(':'):
        key, sep, code = item.partition('=')
        if not sep or '\\' in key or '^' in key or not SGR.fullmatch(code):
            continue
        if key in CORE:
            types[CORE[key]] = code
        elif key.startswith('*'):
            suffixes.append((key[1:], code))
    return [('type', k, v, '-') for k, v in types.items()] + suffix_rows(suffixes, 'suffix')


class Resources:
    def __init__(self, root=None):
        state = os.environ.get('XDG_STATE_HOME')
        if not state and os.name == 'nt':
            state = os.environ.get('LOCALAPPDATA')
        self.root = Path(root or Path(state or Path.home() / '.local/state') / 'dots/current/theme')
        self._rows = None
        self._icons = None
        self._icon_roles = {}

    def git_style(self, role, *, published=True):
        return self.match_git_style(role, published=published)[0]

    def match_git_style(self, role, *, published=True):
        """Return the resolved Git SGR and whether a published row supplied it."""
        defaults = dict(repo='1;95', repo_owned='1;93', branch='95', untracked='95',
                        modified='93', behind='93', detached='93', missing='93', staged='92',
                        added='92', clean='92', ahead='92', deleted='91', blocked='91',
                        conflict='1;91', renamed='96', copied='96', ignored='2;90')
        if not published:
            return defaults.get(role, '94'), False
        if not hasattr(self, '_git_styles'):
            self._git_styles = {}
            lines = read_data(self.root / 'git-styles.tsv').splitlines()
            if lines and lines[0] == 'dots-git-styles\t1':
                for line in lines[1:]:
                    fields = line.split('\t')
                    if (len(fields) != 2 or not re.fullmatch(r'[a-z][a-z0-9_]*', fields[0])
                            or not SGR.fullmatch(fields[1]) or fields[0] in self._git_styles):
                        self._git_styles = {}; break
                    self._git_styles[fields[0]] = fields[1]
        return self._git_styles.get(role, defaults.get(role, '94')), role in self._git_styles

    @property
    def rows(self):
        if self._rows is None:
            data = read_data(self.root / 'file-styles.tsv').splitlines()
            rows = []
            if data and data[0] == 'dots-file-styles\t1':
                for line in data[1:]:
                    parts = line.split('\t')
                    if (len(parts) != 4 or parts[0] not in ('type', 'extension', 'mime', 'suffix', 'default_mime')
                            or not parts[1] or not SGR.fullmatch(parts[2])
                            or parts[3] not in ('-', 'exact', 'fold')
                            or any(ord(c) < 32 or ord(c) == 127 for c in parts[1])):
                        rows = []
                        break
                    if parts[0] == 'type' and not re.fullmatch(r'[a-z][a-z0-9_]*', parts[1]):
                        rows = []
                        break
                    rows.append(tuple(parts))
            self._rows = rows or legacy_rows(read_data(self.root / 'ls_colors'))
        return self._rows

    @property
    def icons(self):
        if self._icons is None:
            from style_config import icon
            self._icons = []
            for line in read_data(Path(__file__).with_suffix('.tsv')).splitlines():
                fields = line.split('\t')
                if line.startswith('#'): continue
                if len(fields) == 5:
                    group, key, token, mime, fallback = fields
                    self._icons.append((group, key, icon(token, fallback), mime))
                    self._icon_roles[group, key] = token
                elif len(fields) == 4: self._icons.append(tuple(fields))
        return self._icons

    def describe(self, path, kind=None, mime=None, styled=True):
        return self.describe_with_role(path, kind, mime, styled)[:3]

    def describe_with_role(self, path, kind=None, mime=None, styled=True):
        """Also identify the matched icon slot when a renderer styles the glyph."""
        p = Path(path)
        inferred_kind = not kind
        if not kind:
            try:
                mode = p.lstat().st_mode
                kind = ('broken_symlink' if not p.exists() else 'symlink') if stat.S_ISLNK(mode) else (
                    'dir' if stat.S_ISDIR(mode) else 'fifo' if stat.S_ISFIFO(mode) else
                    'socket' if stat.S_ISSOCK(mode) else 'block_device' if stat.S_ISBLK(mode) else
                    'character_device' if stat.S_ISCHR(mode) else 'executable' if mode & 0o111 else 'file')
            except OSError:
                kind = 'missing'
        rows = self.rows if styled else []
        types = {row[1]: row[2] for row in rows if row[0] == 'type'}
        if inferred_kind and types.get(kind) in ('0', '00'):
            if kind == 'executable':
                kind = 'file'
            elif kind == 'broken_symlink':
                kind = 'symlink'
        icon, guessed, match = '', '', None
        for group, key, value, inferred in self.icons:
            if group == 'kind' and key == kind:
                icon, match = value, (group, key)
        # Missing/planned files can still be identified by their name.
        if kind in ('file', 'missing'):
            for group, key, value, inferred in self.icons:
                if group == 'name' and p.name == key or group == 'suffix' and p.name.lower().endswith(key.lower()):
                    icon, guessed, match = value, inferred, (group, key)
                    break
            mime = mime or guessed
            if mime and not guessed:
                for group, key, value, _ in self.icons:
                    if group == 'mime' and fnmatch.fnmatchcase(mime, key):
                        icon, match = value, (group, key)
                        break
        code, _ = self.match_style(p.name, kind, mime, rows=rows)
        return kind, icon, code, self._icon_roles.get(match)

    def match_style(self, name, kind='file', mime=None, *, rows=None):
        """Return the published style and matching rule for inert path metadata."""
        rows = self.rows if rows is None else rows
        source = next((row[:2] for row in rows if row[:2] == ('type', kind)), None)
        code = next((row[2] for row in reversed(rows) if row[:2] == ('type', kind)), DEFAULTS.get(kind, '95'))
        if kind in ('file', 'missing'):
            for group, key, value, case in rows:
                if group in ('extension', 'suffix'):
                    if (name if case == 'exact' else name.lower()).endswith(key if case == 'exact' else key.lower()):
                        code, source = value, (group, key)
                        break
                elif group in ('mime', 'default_mime') and mime and fnmatch.fnmatchcase(mime, key):
                    code, source = value, (group, key)
                    break
        return code, source
