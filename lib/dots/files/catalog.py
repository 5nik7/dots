#!/usr/bin/env python3
"""Versioned file metadata and read-only filesystem observation for dots."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from progress import configure, tracked
from resources import Resources, wrap as resource_wrap, wrap_spans, cells as resource_cells
from file_platform import permissions, sync_dir, open_nofollow, lock as lock_file
from interaction import SelectionEnded
from identities import canonical, document as canonical_document, validate_cli

ID = re.compile(r"^[a-z][a-z0-9_-]*$")
PLATFORMS = {"termux", "linux", "wsl", "windows"}
MAX_CATALOG_BYTES = 4 * 1024 * 1024


class ResourceStyle(str):
    """A numeric style for an identified resource glyph or path span."""


class Presentation:
    """Python rendering of the same terminal/color/icon policy as ui.bash."""
    def __init__(self, stream=None, *, terminal=None, detail_indent=None, force_human=False, minimum_width=24):
        self.stream = stream if stream is not None else sys.stdout
        terminal = (self.stream.isatty() if terminal is None else terminal) and os.environ.get("TERM", "dumb") != "dumb"
        mode, icons = os.environ.get("DOTS_COLOR", "auto"), os.environ.get("DOTS_ICONS", "auto")
        self.color = mode == "always" or (mode == "auto" and terminal and not os.environ.get("NO_COLOR"))
        self.icons = icons == "always" or (icons == "auto" and terminal)
        self.human = force_human or self.stream.isatty() or terminal or mode == "always" or icons == "always"
        self.width = max(minimum_width, shutil.get_terminal_size((80, 24)).columns)
        from config_values import value
        self.formatting=value('formatting.apps.cli',{}) if self.human else {}
        self.detail_indent = self.formatting.get('indent',4) if detail_indent is None else detail_indent
        self.resources = Resources()

    def indentation(self,count):
        if self.formatting.get('indent_style')=='tabs':
            width=max(1,self.formatting.get('tab_width',4))
            # Expand at the configured tab stops for accurate wrapping in FZF/TTY.
            return ('\t'*(count//width)+' '*(count%width)).expandtabs(width)
        return ' '*count

    def icon_paint(self,name,fallback,code=None):
        from style_config import current
        prefs=current()
        fields=prefs.style('icons.'+name,app='cli') if prefs else {}
        return self.paint(self.icon(name,fallback),prefs.sgr('icons.'+name,app='cli') if fields else code or '39')

    def branch_label(self, value, detached=False):
        text = str(value or 'unavailable')
        if self.icons and value and not detached and not text.startswith('detached '):
            from git_identity import BRANCH
            return self.icon('git.branch', BRANCH) + text
        return text

    def repository_label(self, path, label, host=...):
        if not self.icons:
            return str(label)
        from git_identity import Identities, host_icon
        if host is ...:
            if not hasattr(self, '_git_identities'):
                self._git_identities = Identities()
            host = self._git_identities.host(path)
        return host_icon(host) + ' ' + str(label)

    def repository_detail(self, label, path, value, code='94', host=...):
        self.detail_spans(label, [(self.repository_label(path, value, host), code)])

    def repository_roots(self, sources):
        self._repository_roots = {row['id']: row['root'] for row in sources}

    def owner_label(self, value):
        return self.repository_label(getattr(self, '_repository_roots', {}).get(value), value)

    @staticmethod
    def clean(value):
        # Show path controls literally; never let a discovered filename issue ANSI.
        return "".join(c if c.isprintable() or unicodedata.category(c) == "Co" else repr(c)[1:-1] for c in str(value))

    def icon(self, name, fallback):
        from style_config import icon
        return icon(name, fallback)

    def paint(self, value, code, *, preferences=None, icon_styles=True):
        from style_config import code as style_code, current
        if isinstance(code, ResourceStyle):
            icon_styles = False
        if self.color: code = preferences.code(code) if preferences is not None else style_code(code)
        value = self.clean(value)
        # Apply independent icon styles only where a configured glyph occurs as
        # its own display token. Plain strings/data never carry embedded ANSI.
        if self.color and self.icons and icon_styles:
            prefs=preferences if preferences is not None else current()
            if prefs:
                if not hasattr(self,'_icon_paints'):
                    if not hasattr(prefs,'_icon_paints'):
                        from style_catalog import split
                        prefs._icon_paints={}
                        roles={base[6:].rsplit('.',1)[0] for key in prefs.values['colors']
                               for app,base in [split(key)] if app in (None,'cli') and base.startswith('icons.')}
                        for role in roles:
                            fields=prefs.style('icons.'+role,app='cli');glyph=prefs.icon(role,app='cli')
                            if fields and glyph:prefs._icon_paints[glyph]=prefs.sgr_fields(fields)
                    self._icon_paints=prefs._icon_paints
                if self._icon_paints:
                    pattern=r'(?<!\S)('+ '|'.join(re.escape(k) for k in sorted(self._icon_paints,key=len,reverse=True))+r')(?=\s|$)'
                    value=re.sub(pattern,lambda m:'\033['+self._icon_paints[m[1]]+'m'+m[1]+'\033['+str(code)+'m',value)
        return f"\033[{code}m{value}\033[0m" if self.color else value

    def paint_guide(self, value, foreground):
        """A structural prefix already has its final foreground and no icon style."""
        value = self.clean(value)
        return f"\033[{foreground}m{value}\033[0m" if self.color and foreground and value.strip() else value

    def emit(self, value=""):
        print(value, file=self.stream)

    def heading(self, title):
        self.emit(self.paint(title, "1;96"))

    def path(self, value):
        if value is None:
            return "not mapped"
        home = str(os.environ.get("HOME") or Path.home()).rstrip("/\\")
        value = str(value)
        return "~" + value[len(home):] if home and (value == home or os.path.normcase(value).startswith(os.path.normcase(home + os.sep))) else value

    def detail(self, label, value, code=None):
        text = ", ".join(map(str, value)) if isinstance(value, list) else "yes" if value is True else "no" if value is False else "not mapped" if value is None else str(value)
        if self.human:
            if text: return self.detail_spans(label, [(text, code)])
            self.emit(self.paint(self.indentation(self.detail_indent)+self.clean(label), '94'))
            return
        label = self.clean(label)
        width=self.formatting.get('label_width',10);gap=self.formatting.get('label_gap',1)
        alignment={'left':'<','right':'>','center':'^'}[self.formatting.get('alignment','left')]
        prefix = self.indentation(self.detail_indent) + format(label,alignment+str(width))+' '*gap
        # Wrap display lines without losing the full path, including on phones.
        lines = textwrap.wrap(self.clean(text), width=max(8, self.width-len(prefix)), break_on_hyphens=False, replace_whitespace=False) or [""]
        self.emit(self.paint(prefix, "94") + (self.paint(lines[0], code) if code else lines[0]))
        for line in lines[1:]:
            self.emit(" " * len(prefix) + (self.paint(line, code) if code else line))

    def resource(self, path, display=None, kind=None, mime=None, code=None):
        text = self.clean(self.path(path) if display is None else display)
        if path is None or not self.human or not (self.color or self.icons):
            return text
        spans = self.resource_spans(path, text, kind=kind, mime=mime, code=code)
        return ''.join(self.paint(piece, style) for piece, style in spans)

    def heading_spans(self, spans):
        """Render a heading with independently styled, inert text spans."""
        self._spans(spans)

    def detail_spans(self, label, spans, *, label_width=None, label_gap=None, indent=None, label_code='94', guides=None):
        """Align a plain or multi-style field label, optionally inside tree guides."""
        parts = label if isinstance(label, list) else None
        label = ''.join(self.clean(text) for text, _ in parts) if parts is not None else self.clean(label)
        label_width=self.formatting.get('label_width',10) if label_width is None else label_width
        label_gap=self.formatting.get('label_gap',1) if label_gap is None else label_gap
        indent = self.detail_indent if indent is None else indent
        if self.human or guides:
            from row_layout import width, pad
            options = {'guides': guides} if guides else {}
            guide_width = max(sum(resource_cells(part) for part, _ in guide) for guide in guides) if guides else 0
            available = self.width - guide_width
            indent = min(indent, max(0,available-8))
            label_gap = min(label_gap, max(0,available-indent-8))
            label_width = width(label_width,self.width,indent=indent+guide_width,gap=label_gap)
            if ((label_width and resource_cells(label)>label_width) or
                    resource_cells(label)+indent+label_gap>available-8):
                self._spans(parts or [(label,label_code)],self.indentation(indent),**options)
                if guides:
                    options['guides'] = (guides[1], guides[1])
                self._spans(spans,' '*(indent+label_width+label_gap),**options)
            else:
                prefix=self.indentation(indent)+pad(label,label_width,self.formatting.get('alignment','left'))+' '*label_gap
                if parts and label:
                    left, _, right = prefix.partition(label)
                    prefix = [(left, None), *parts, (right, None)]
                self._spans(spans,prefix,label_code,**options)
            return
        padding=max(0,label_width-resource_cells(label));align=self.formatting.get('alignment','left')
        left=padding if align=='right' else padding//2 if align=='center' else 0
        prefix = self.indentation(indent)+' '*left+label+' '*(padding-left+label_gap)
        self._spans(spans, prefix, label_code)

    def _spans(self, spans, prefix='', prefix_code=None, *, continuation_prefix=None, icon_styles=True, guides=None):
        """Wrap inert text first, then color independently styled value spans."""
        # Keep existing paint overrides compatible unless the caller explicitly
        # owns the entire span style (including any repeated UI glyph).
        paint_options = {} if icon_styles else {'icon_styles': False}
        spans = [(self.clean(text), code) for text, code in spans if str(text)]
        def margin(value, code):
            # A tree can have two guide colors on the same physical line.
            if isinstance(value, list):
                text = ''.join(self.clean(part) for part, _ in value)
                return resource_cells(text), ''.join(self.paint_guide(part, fg) for part, fg in value)
            value = self.clean(value)
            return resource_cells(value), self.paint(value, code, **paint_options) if code else value

        first_width, first = margin(prefix, prefix_code)
        if continuation_prefix is None:
            next_width, following = first_width, ' ' * first_width
        else:
            next_width, following = margin(continuation_prefix, prefix_code)
        if guides:
            lead_width, lead = margin(guides[0], None)
            tail_width, tail = margin(guides[1], None)
            first_width, first = first_width + lead_width, lead + first
            next_width, following = next_width + tail_width, tail + following
        width = max(1, self.width - max(first_width, next_width))
        for number, (_, pieces) in enumerate(wrap_spans(spans, width)):
            line = following if number else first
            for piece, code in pieces:
                line += self.paint(piece, code, **paint_options) if code else piece
            self.emit(line)

    def resource_spans(self, path, display, *, kind=None, mime=None, code=None, icon=True, components=False):
        """Keep the selected file icon and the path in their own terminal styles."""
        _, glyph, resolved, role = self.resources.describe_with_role(path, kind, mime)
        file_style = ResourceStyle(code or resolved)
        text = str(display)
        prefix = []
        if icon and self.icons:
            fields = {}
            if self.color and role and glyph:
                from style_config import current
                prefs = current()
                if prefs:
                    fields = prefs.style('icons.' + role, app='cli')
            if fields:
                from terminal_style import overlay_sgr
                glyph_style = ResourceStyle(overlay_sgr(prefs.code(file_style), fields, prefs))
                if not components:
                    return [(glyph, glyph_style), (' ' + text, file_style)]
                prefix = [(glyph, glyph_style), (' ', file_style)]
            else:
                if not components:
                    return [(glyph + ' ' + text, file_style)]
                prefix = [(glyph + ' ', file_style)]
        if not components:
            return [(text, file_style)]
        boundary = max(text.rfind('/'), text.rfind('\\') if os.name == 'nt' else -1) + 1
        directory, _ = self.resources.match_style('', kind='dir')
        return prefix + [(text[:boundary], ResourceStyle(directory)), (text[boundary:], file_style)]

    def path_spans(self, path, display, *, kind=None, mime=None, code=None, icon=True):
        """Directory prefixes keep the directory style, including missing paths."""
        return self.resource_spans(path, display, kind=kind, mime=mime, code=code, icon=icon, components=True)

    def resource_detail(self, label, path, display=None, kind=None, mime=None, code=None, label_code=None, *, label_width=None, path_components=False, previous=None, listed=False):
        text = self.clean(self.path(path) if display is None else display)
        if (path_components and path is not None and self.human and (self.color or self.icons) and
                ('/' in text or os.name == 'nt' and '\\' in text or previous)):
            spans = self.path_spans(path, text, kind=kind, mime=mime, code=code)
            if previous:
                spans = spans[:-2] + self.path_spans(*previous, icon=False) + [(' → ', '2')] + spans[-2:]
            if listed: return self._spans(spans, prefix='      ')
            return self.detail_spans(label, spans, label_width=label_width,
                                     label_code='94' if label_code is None else label_code)
        if previous: text = self.clean(previous[1]) + ' → ' + text
        style = code
        spans = [(text, style)]
        if path is not None and self.human and (self.color or self.icons):
            spans = self.resource_spans(path, text, kind=kind, mime=mime, code=code)
        if listed: return self._spans(spans, prefix='      ')
        if self.human:
            return self.detail_spans(label,spans,label_width=label_width,
                                     label_code='94' if label_code is None else label_code)
        if label_width is None: label_width=10
        indent = ' ' * self.detail_indent
        padded_label = f'{self.clean(label):<{label_width}}'
        prefix = indent + padded_label + ' '
        colored_prefix = self.paint(prefix, '94') if label_code is None else indent + self.paint(padded_label, label_code) + ' '
        for i, part in enumerate(resource_wrap(text, max(8, self.width-len(prefix)))):
            self.emit((colored_prefix if i == 0 else ' ' * len(prefix)) +
                      (self.paint(part, style) if style else part))

    def operation_row(self, label, source=None, target=None, reason='', kind=None, target_kind=None):
        """Wrap an action with independently styled filesystem resource spans."""
        ui = self
        code = '92'
        if label in ('Failed', 'Conflict'):
            code = '91'
        elif label in ('Unchanged', 'Skipped', 'Excluded', 'Cleaned'):
            code = '90'
        elif label in ('Preserved', 'Recovery copy', 'Rolled back'):
            code = '93'
        elif label.startswith('Would ') or label == 'Preparing':
            code = '94'
        spans = [(ui.clean(label), code), ('  ', None)]
        for index, (path, intended) in enumerate(((source, kind), (target, target_kind))):
            if path is None:
                continue
            if index and source is not None:
                spans.append((' -> ', None))
            text = ui.clean(ui.path(path))
            if ui.human and (ui.color or ui.icons):
                spans.extend(ui.resource_spans(path, text, kind=intended))
            else:
                spans.append((text, None))
        if reason:
            spans.append(((' — ' if source is not None else '') + ui.clean(reason), '90'))
        # Use shared path-aware wrapping on inert text, then restore span styles.
        # Every character survives; ANSI sequences are never sliced or measured.
        index, offset = 0, 0
        for number, part in enumerate(resource_wrap(''.join(text for text, _ in spans), ui.width - 7)):
            line = '  ' if number == 0 else '      '
            remaining = len(part)
            while remaining:
                text, style = spans[index]
                count = min(remaining, len(text) - offset)
                piece = text[offset:offset + count]
                line += ui.paint(piece, style) if style else piece
                remaining -= count
                offset += count
                if offset == len(text):
                    index += 1
                    offset = 0
            ui.emit(line)

    def status(self, status):
        if status in ("linked", "available", "tracked", "managed", "restored", "removed", "published", "unchanged"):
            code, icon = "92", self.icon("status.success", "") if self.icons else "[+]"
        elif status in ("candidate", "existing-source", "create", "prepare", "restore", "remove", "remove-mapping",
                        "register-existing-link", "register-and-link"):
            code, icon = "94", self.icon("status.info", "󰋽") if self.icons else "[i]"
        elif status in ("conflict", "broken-link", "source-broken-link", "source-missing", "unavailable", "linked-elsewhere"):
            code, icon = "91", self.icon("status.error", "") if self.icons else "[x]"
        elif status in ("replaced", "excluded", "inactive-platform", "stashed"):
            code, icon = "90", self.icon("status.info", "󰋽") if self.icons else "[i]"
        else:
            code, icon = "93", self.icon("status.warning", "") if self.icons else "[!]"
        return self.paint(f"{icon} {status.replace('-', ' ')}", code)

    def render(self, action, rows, platform, repository=None, *, details=False):
        titles = {"sources": "File sources", "list": "Files", "locate": "Located files", "discover": "Discovered files", "show": "File details", "track": "Tracked file"}
        self.heading(titles[action])
        noun = ("repository" if len(rows) == 1 else "repositories") if action == "sources" else ("resource" if len(rows) == 1 else "resources")
        self.emit(self.paint(f"  {len(rows)} {noun} / {platform}", "90"))
        if not rows:
            self.emit("\n  No matching resources." if action != "sources" else "\n  No matching repositories.")
            return
        for row in rows:
            self.emit()
            identity = row["id"] if action != "track" else f"{repository}:{row['id']}"
            if action == 'sources':
                identity = self.repository_label(row['root'], identity)
            identity = self.clean(identity)
            status = row.get("status", "tracked")
            if len(identity) + len(status) + 10 <= self.width:
                width = min(34, max(len(identity), self.width-32))
                self.emit("  " + self.paint(f"{identity:<{width}}", "1;94") + "  " + self.status(status))
            else:
                self.emit("  " + self.paint(identity, "1;94"))
                self.emit("    " + self.status(status))
            if action == "sources":
                self.repository_detail("Root", row["root"], self.path(row["root"]))
                self.detail("Platforms", row["platforms"])
            else:
                self.resource_detail("Source", row.get("source"))
                self.resource_detail("Target", row.get("target"))
                if row.get('registration_status'):
                    self.detail('Registration', row['registration_status'])
                    self.detail('Strategy', row.get('strategy'))
                    if row.get('reason'):
                        self.detail('Reason', row['reason'])
                if details or action in ("show", "track"):
                    if 'enabled' in row:
                        self.detail('Enabled', row['enabled'])
                    for key, label in (("app", "App"), ("category", "Category"), ("repository", "Repository"), ("platforms", "Platforms"), ("applicable", "Applicable"), ("tracked", "Tracked"), ("strategy", "Strategy"), ("source_spec", "Source spec"), ("target_spec", "Target spec"), ("replaces", "Replaces"), ("replaced_by", "Replaced by"), ("conflicts", "Conflicts"), ("replacement_unavailable", "Unavailable replacement")):
                        if key in row:
                            if key == 'repository':
                                self.detail_spans(label, [(self.owner_label(row[key]), '94')])
                            else:
                                self.detail(label, row[key])
        if action == "track":
            if rows and rows[0].get('transaction'):
                self.detail('Transaction', rows[0]['transaction'])
                self.detail('Undo', 'dots files undo '+rows[0]['transaction'])
            self.emit("\n  Catalog metadata saved; no files installed.")


def unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path, schemas=(1,), *, max_bytes=MAX_CATALOG_BYTES):
    if path.is_symlink() or not path.is_file() or (max_bytes is not None and path.stat().st_size > max_bytes):
        raise ValueError(f"invalid catalog file: {path}")
    result = json.loads(path.read_text(), object_pairs_hook=unique_json_object)
    if not isinstance(result, dict) or type(result.get("schema")) is not int or result.get("schema") not in schemas:
        raise ValueError(f"unsupported catalog schema: {path}")
    return result


def relative(value):
    if not isinstance(value, str) or not value or any(ord(c) < 32 for c in value):
        raise ValueError("invalid relative path")
    p = Path(value)
    if p.anchor or ".." in p.parts or (os.name == 'nt' and any(':' in part for part in p.parts)):
        raise ValueError(f"source path must stay in its repository: {value}")
    return p


def platform():
    from platform_info import detect
    return detect()['platform']


def atomic_json(path, data, *, private=False):
    fd, name = tempfile.mkstemp(prefix=".files-", dir=path.parent)
    try:
        if not private:
            permissions(fd, path)
        with os.fdopen(fd, "w") as out:
            json.dump(data, out, indent=2, ensure_ascii=False)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
        sync_dir(path.parent)
    finally:
        if os.path.exists(name):
            os.unlink(name)


from profile_files import ProfileFiles, augmented_sources


class Catalog(ProfileFiles):
    flat = False

    def __init__(self, root, selected, manifests=None, profile=None, overrides=None, *, _names_only=False):
        self._names_only = _names_only
        self.root = root.resolve()
        self.overrides = overrides or {}
        self.manifests = manifests or {}
        if (self.root / ".dots").is_symlink():
            raise ValueError("catalog directory must not be a symlink")
        self.platform = selected
        self.sources = []
        seen = set()
        composition = read_json(self.root / '.dots/sources.json', (1,2))
        source_rows = composition.get('sources', [])
        self.registry_path = self.root / '.dots/files.json'
        self.registry = None
        from profiles import resolve
        from platform_info import detect
        facts = detect()
        native = facts['platform'] == selected
        if not native:
            facts = dict(facts, platform=selected, distro=selected, family=[])
        from profile_overrides import scoped
        self.profile = scoped(profile or resolve(self.root, facts, env=os.environ if native else None))
        if self.overrides:
            self.profile = dict(self.profile, layers=[
                dict(self.overrides.get(Path(layer['root'])/'profile.json', layer), root=layer['root'],
                     **({'source_root': layer['source_root']} if 'source_root' in layer else {}))
                for layer in self.profile['layers']])
        self.flat = any(isinstance(layer.get('files'), list) for layer in self.profile['layers'])
        known_paths = {(self.root / row['path']).resolve() for row in source_rows}
        if self.flat:
            source_rows = augmented_sources(self.root, source_rows)
            known_paths.update((self.root / row['path']).resolve() for row in source_rows if 'path' in row)
        self.identity_sources = source_rows if self.flat else augmented_sources(self.root, source_rows)
        if self.registry_path.is_file():
            registry_doc = self.read_document(self.registry_path, (1,2,3))
            if registry_doc.get('schema') in (2,3):
                from registry import Registry
                self.registry = Registry(registry_doc, self.identity_sources)
        if composition.get('schema') == 2 and self.registry is None:
            raise ValueError('core files registry is required: .dots/files.json (schema 2 or 3)')
        for layer in self.profile['layers']:
            if 'source_root' in layer: continue
            path = Path(layer['root'])
            if path.resolve() not in known_paths and (path / '.dots/files.json').is_file():
                doc = read_json(path / '.dots/files.json')
                source_rows.append(dict(id=doc.get('repository'), path=str(path.relative_to(self.root)), platforms=[selected], roots=['config','bin','scripts','shells'], bundled=True, profile=layer['id']))
        for row in source_rows:
            row = dict(row, id=canonical(row['id']))
            if not ID.fullmatch(row["id"]) or row["id"] in seen:
                raise ValueError("duplicate or invalid repository ID")
            seen.add(row["id"])
            if row.get('virtual'):
                if row['id'] != 'theme' or 'path' in row:
                    raise ValueError('invalid virtual source')
                self.sources.append(dict(row, root=str(self.theme_root), status='available'))
                continue
            path = self.root / relative(row["path"])
            if not path.resolve().is_relative_to(self.root):
                raise ValueError("repository escapes dots root")
            row = dict(row, root=str(path), status="available")
            if row.get("excluded"):
                row["status"] = "excluded"
            elif not path.is_dir() or (self.registry is None and self.override(row['id']) is None and not self.base_path(row).is_file()):
                row["status"] = "unavailable"
                if row['id'] == 'dots' and path == self.root and self.profile['layers']:
                    raise ValueError('active profile requires a files.dots declaration')
            self.sources.append(row)
        self.load_layers()

    def read_document(self, path, schemas=(1,)):
        path = Path(path)
        import copy
        return copy.deepcopy(self.overrides[path]) if path in self.overrides else read_json(path, schemas)

    def override(self, identity):
        if hasattr(self, 'effective'):
            return list(self.effective[identity].values()) if identity in self.effective else None
        for layer in reversed(self.profile['layers']):
            files = layer.get('files', {})
            if isinstance(files, dict) and identity in files: return files[identity]
        return None

    def base_path(self, source):
        if source.get('virtual'):
            return self.registry_path
        path = Path(source['root'])
        manifest = path / 'profile.json'
        if manifest.is_file():
            data = read_json(manifest)
            if isinstance(data.get('files'), list) or source['id'] in data.get('files', {}): return manifest
        return path / '.dots/files.json'

    def input_paths(self):
        from profiles import available
        from profile_overrides import inputs
        return list(dict.fromkeys([self.root / '.dots/sources.json', *inputs(self.profile),
            *([self.registry_path, *[Path(row['root'])/'profile.json' for row in available(self.root)]] if self.registry else []),
            *[self.base_path(s) for s in self.sources if s['status'] != 'excluded'],
            *[Path(r['root']) / 'profile.json' for r in self.profile['layers']]]))

    def lock_paths(self):
        # Serialize cross-profile validation even when eligibility is unchanged.
        return [str(self.registry_path)] if self.registry else []

    def updates(self, documents, *, update_registry=True):
        """Serialize catalog edits into one active profile or legacy source catalogs."""
        if not documents: return []
        if self.registry and not self.profile['layers']: raise ValueError('file mapping edits require a profile manifest')
        if self.profile['layers']:
            path = Path(self.profile['layers'][-1]['root']) / 'profile.json'
            data = self.read_document(path)
            operations = []
            if self.registry:
                from registry import implementation
                if update_registry:
                    registry = self.registry.update(documents)
                    if registry != read_json(self.registry_path, (1,2,3)):
                        operations.append(dict(path=str(self.registry_path), data=registry))
            if self.flat and isinstance(data.get('files', []), list):
                self.flat_updates(data, documents)
            else:
                for owner, doc in documents.items():
                    data.setdefault('files', {})[owner] = ([implementation(row,self.platform) for row in doc['resources']]
                                                          if self.registry else doc['resources'])
            if data != read_json(path): operations.append(dict(path=str(path), data=data))
            return operations
        return [dict(path=str(self.base_path(next(s for s in self.sources if s['id'] == owner))), data=doc)
                for owner, doc in documents.items()]

    def applicable(self, platforms):
        if not isinstance(platforms, list) or not platforms or not set(platforms) <= PLATFORMS:
            raise ValueError("invalid platforms")
        return self.platform in platforms

    def manifest(self, source):
        if not source.get("virtual") and (Path(source["root"]) / ".dots").is_symlink():
            raise ValueError("catalog directory must not be a symlink")
        doc = self.manifests.get(source['id'])
        if doc is None:
            rows = self.override(source['id'])
            if rows is not None:
                if self.registry and any('platforms' in row or 'targets' in row for row in rows):
                    raise ValueError('profile mappings use one target; platforms belong in the core registry')
                doc = dict(schema=1, repository=source['id'], resources=rows)
            elif self.registry and (self.flat or self.applicable(source['platforms'])):
                # A registry identity alone never supplies an installation.
                doc = dict(schema=1, repository=source['id'], resources=[])
            else:
                path = self.base_path(source)
                doc = read_json(path) if path.is_file() and (not self.registry or path.name == 'profile.json') else dict(schema=1,repository=source['id'],resources=[])
                if path.name == 'profile.json':
                    files = doc.get('files', {})
                    rows = files.get(source['id'], []) if isinstance(files, dict) else []
                    doc = dict(schema=1, repository=source['id'], resources=rows)
        if canonical(doc.get("repository")) != canonical(source["id"]) or not isinstance(doc.get("resources"), list):
            raise ValueError("catalog repository identity mismatch")
        doc = canonical_document(doc)
        if self.registry:
            def declared_platforms(name):
                layer = self.mapping_layers.get((source['id'], name), {})
                return source['platforms'] if isinstance(layer.get('files'), list) else None
            doc = dict(doc, resources=self.registry.join(source['id'], doc['resources'],
                       candidate=source['id'] in self.manifests,
                       fallback=declared_platforms if self.flat else None))
        seen = set()
        for row in doc["resources"]:
            if not isinstance(row, dict):
                raise ValueError('resource must be an object')
            if not ID.fullmatch(row.get("id", "")) or row["id"] in seen:
                raise ValueError("duplicate or invalid resource ID")
            seen.add(row["id"])
            if type(row.get('enabled', True)) is not bool:
                raise ValueError('enabled must be a boolean')
            rel = relative(row["source"])
            if self.flat and source['id'] in self.manifests:
                path = Path(source['root']) / rel
                spec = self.source_spec(path, self.mapping_layers.get((source['id'], row['id'])))
                resolved = self.resolve_source(spec, self.mapping_layers.get((source['id'], row['id'])))
                if self.source_owner(resolved)['id'] != source['id']:
                    raise ValueError('source must be declared in its owning repository')
            self.applicable(row["platforms"])
            if row.get("strategy") not in ("link", "directory-link", "copy"):
                raise ValueError("invalid file strategy")
            if source.get('virtual') and row['strategy'] not in ('link', 'directory-link'):
                raise ValueError('generated theme artifacts require a link strategy')
            if self.flat and not source.get('virtual') and row['strategy'] == 'directory-link':
                directory = Path(source['root']) / rel
                if any(owner['id'] != source['id'] and root.is_relative_to(directory)
                       for root, owner in self.owner_roots):
                    raise ValueError('managed source directory includes another repository: ' + str(directory))
            for field in ("app", "category"):
                if not ID.fullmatch(row.get(field, "")):
                    raise ValueError(f"invalid {field}")
            if row.get("target") is not None:
                self.target(row["target"])
            if not isinstance(row.get('targets', {}), dict):
                raise ValueError('targets must be a platform-to-target object')
            for platform_name, target in row.get('targets', {}).items():
                if platform_name not in PLATFORMS:
                    raise ValueError('invalid target platform')
                if target is not None:
                    self.target(target)
            for key in row.get("replaces", []):
                if not re.fullmatch(r"[a-z][a-z0-9_-]*:[a-z][a-z0-9_-]*", key):
                    raise ValueError("invalid replacement ID")
        return doc

    def target(self, value, *, powershell_profile=None):
        if not isinstance(value, str) or any(ord(c) < 32 for c in value):
            raise ValueError("invalid target")
        application = re.fullmatch(r'\$\{APP_CONFIG:([a-z][a-z0-9-]*)\}(?:/(.*))?', value)
        if application:
            from app_paths import config_directory
            suffix = relative(application[2]) if application[2] else Path('.')
            if application[1] in ('eza', 'television', 'leaf', 'claude-code', 'codex', 'pi', 'windows-terminal', 'yazi', 'wezterm'):
                from app_paths import connector_directory
                base = connector_directory(application[1], self.platform)
            elif self.platform == 'windows':
                base = config_directory(application[1], checkout=self.root)
            else:
                return None
            if base is None:
                return None
            if not base.is_absolute():
                raise ValueError('app configuration root must be absolute')
            return str(base / suffix)
        home = os.environ.get("HOME") or (str(Path.home()) if os.name == 'nt' else '')
        tokens = {"HOME": home, "CONFIG": os.environ.get("XDG_CONFIG_HOME") or home + "/.config",
                  "BIN": home + "/.local/bin", "TERMUX": home + "/.termux"}
        tokens.update(APPDATA=os.environ.get('APPDATA', home + '/AppData/Roaming'),
                      LOCALAPPDATA=os.environ.get('LOCALAPPDATA', home + '/AppData/Local'),
                      NVIM_CONFIG=os.environ.get('XDG_CONFIG_HOME') or os.environ.get('LOCALAPPDATA', home + '/AppData/Local'),
                      POWERSHELL_PROFILE=(os.environ.get('DOTS_POWERSHELL_PROFILE', '') if powershell_profile is None
                                          else powershell_profile))
        match = re.fullmatch(r"\$\{(HOME|CONFIG|BIN|TERMUX|PREFIX|APPDATA|LOCALAPPDATA|NVIM_CONFIG|POWERSHELL_PROFILE|POWERSHELL_MODULES)\}(?:/(.*))?", value)
        if not match:
            raise ValueError("target must start with a supported destination token")
        if match[1] == 'POWERSHELL_PROFILE' and match[2]:
            raise ValueError('POWERSHELL_PROFILE names a file, not a directory')
        suffix = relative(match[2]) if match[2] else Path(".")
        if match[1] == 'POWERSHELL_MODULES':
            if not suffix.parts:
                raise ValueError('POWERSHELL_MODULES requires a module name')
            if self.platform != 'windows' or not tokens['POWERSHELL_PROFILE']:
                return None
            profile = Path(tokens['POWERSHELL_PROFILE'])
            if not profile.is_absolute() or profile.name.lower() != 'profile.ps1' or '..' in profile.parts:
                raise ValueError('invalid native all-hosts profile destination')
            return str(profile.parent / 'Modules' / suffix)
        if match[1] == 'PREFIX':
            from file_platform import termux_prefix
            prefix = termux_prefix(self.platform)
            return str(prefix / suffix) if prefix is not None else None
        base = tokens[match[1]]
        if match[1] in ('APPDATA', 'LOCALAPPDATA', 'NVIM_CONFIG', 'POWERSHELL_PROFILE') and self.platform != 'windows':
            return None
        if match[1] == 'POWERSHELL_PROFILE' and not base:
            return None
        if not home or not Path(base).is_absolute():
            raise ValueError("absolute HOME and target roots required")
        if match[1] == "TERMUX" and self.platform != "termux":
            return None
        return str(Path(base) / suffix)

    @tracked('Inspecting file catalog')
    def records(self, *, include_inactive=False, expand_targets=None):
        if getattr(self, '_names_only', False):
            raise ValueError('name completion does not observe resources')
        result = []
        self._generation_observed = False
        for source in self.sources:
            if source["status"] != "available":
                continue
            for item in self.manifest(source)["resources"]:
                row = dict(item)
                inherited_linux = self.platform == 'wsl' and source.get('profile', '').split('/')[0] == 'linux'
                if inherited_linux and 'linux' in row['platforms']:
                    row['platforms'] = list(dict.fromkeys([*row['platforms'], 'wsl']))
                row.setdefault('enabled', True)
                row.update(id=source["id"] + ":" + item["id"], repository=source["id"], tracked=True)
                row["source"] = str(Path(source["root"]) / item["source"])
                if self.flat:
                    key = source['id'], item['id']
                    stored = self.source_templates.get(key) if source['id'] not in self.manifests else None
                    row['source_spec'] = stored or self.source_spec(row['source'], self.mapping_layers.get(key))
                row["target_spec"] = item.get('targets', {}).get(self.platform, item.get('targets', {}).get('linux', item.get('target')) if inherited_linux else item.get('target'))
                row["target"] = self.target(row['target_spec']) if row['target_spec'] else None
                row["applicable"] = self.applicable(row["platforms"]) and self.applicable(source["platforms"])
                row["status"] = self.observe(row)
                result.append(row)
        # Setup may bind one resource to multiple native engine destinations.
        # Check all of those against the full catalog, even for a selective apply.
        if expand_targets:
            result = expand_targets(self, result)
        by_id = {r["id"]: r for r in result}
        claims = {}
        for row in result:
            if row['enabled'] and row["applicable"] and row["target"]:
                # Normalize parent aliases but preserve final link identity.
                target = Path(row["target"])
                key = os.path.normcase(str(target.parent.resolve() / target.name))
                claims.setdefault(key, []).append(row)
        for rows in claims.values():
            if len(rows) < 2:
                continue
            winners = [r for r in rows if set(r.get("replaces", [])) >= {x["id"] for x in rows if x != r}]
            if len(winners) == 1:
                for row in rows:
                    if row is not winners[0]:
                        row["status"] = "replaced"
                        row["replaced_by"] = winners[0]["id"]
            else:
                for row in rows:
                    row["status"] = "conflict"
                    row["conflicts"] = sorted(x["id"] for x in rows if x != row)
        for row in result:
            if any(x not in by_id or not by_id[x]['enabled'] for x in row.get("replaces", [])):
                row["replacement_unavailable"] = True
        # Directory ownership conflicts with nested targets, even if the
        # directory is already linked into the source repository.
        active = [r for r in result if r['enabled'] and r["applicable"] and r["target"] and r["status"] != "replaced"]
        directories = {}
        for row in active:
            if row["strategy"] == "directory-link":
                directories.setdefault(Path(row["target"]), []).append(row)
        for child in active:
            for parent in Path(child["target"]).parents:
                for owner in directories.get(parent, []):
                    if child['repository'] == 'theme' and owner['repository'] != 'theme' and owner['status'] != 'conflict':
                        # Exact managed directory ownership is revalidated before a child write.
                        continue
                    for row, other in ((owner, child), (child, owner)):
                        row["status"] = "conflict"
                        row["conflicts"] = sorted(set(row.get("conflicts", [])) | {other["id"]})
        if include_inactive and self.flat:
            self.inactive_records(result)
        return result

    def inactive_records(self, result):
        """Add inspection-only rows without granting the active profile a mapping."""
        from profiles import available
        from profile_views import selected
        seen = {row['id'] for row in result}
        for layer in available(self.root, named=True):
            if layer['id'] == self.profile['current']:
                continue
            context = selected(self.root, layer['id'])
            other = Catalog(self.root, context['facts']['platform'], profile=context)
            other.observe = lambda row: 'unobserved'
            for row in other.records():
                if row['id'] in seen or not row['applicable']:
                    continue
                seen.add(row['id'])
                result.append(dict(row, applicable=False, status='inactive-platform', mapping_profile=layer['id']))

    def observe(self, row):
        if not row.get('enabled', True):
            return 'stashed'
        src = Path(row["source"])
        theme = row.get('repository') == 'theme'
        if theme:
            from managed_destination import published_generation
            from transactions import parents_safe
            if not self._generation_observed:
                try:
                    self._observed_generation = published_generation(self.theme_root, required=False)
                except (OSError, ValueError):
                    self._observed_generation = None
                self._generation_observed = True
            if self._observed_generation is None:
                return 'theme-unavailable'
            physical = self._observed_generation / src.relative_to(self.theme_root)
            try:
                parents_safe(physical)
                expected_kind = physical.is_dir if row['strategy'] == 'directory-link' else physical.is_file
                if physical.is_symlink() or not expected_kind():
                    return 'theme-unavailable'
            except (OSError, ValueError):
                return 'theme-unavailable'
        if not src.exists():
            return "source-broken-link" if src.is_symlink() else "source-missing"
        if not row["applicable"]:
            return "inactive-platform"
        if not row["target_spec"]:
            return "unmapped"
        if row["target"] is None:
            return "unsupported-platform"
        target = Path(row["target"])
        if target.is_symlink():
            if not target.exists():
                return "broken-link"
            if theme:
                from managed_destination import points_to
                return 'linked' if points_to(target, src) else 'linked-elsewhere'
            return "linked" if target.resolve() == src.resolve() else "linked-elsewhere"
        if not target.exists():
            return "missing"
        return "existing-directory" if target.is_dir() else "existing-file"

    @tracked('Discovering files')
    def discover(self, enrich=True, tolerate_unavailable=False):
        tracked = self.records()
        covered = [(Path(r["source"]), r["strategy"] == "directory-link") for r in tracked]
        result = []
        for source in self.sources:
            if source["status"] != "available" or source.get("virtual"):
                continue
            root = Path(source["root"])
            child_roots = {Path(x["root"]) for x in self.sources if x != source and Path(x["root"]).is_relative_to(root)}
            # Git supplies exclusions without executing hooks or traversing submodules.
            try:
                git = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                                     capture_output=True, check=True)
            except (FileNotFoundError, subprocess.CalledProcessError):
                if not tolerate_unavailable:
                    raise ValueError('repository discovery requires Git and an accessible checkout: ' + str(root))
                continue
            candidates = set(os.fsdecode(x) for x in git.stdout.split(b"\0") if x)
            scopes = [relative(x) for x in source.get("roots", [])]
            for rel in sorted(candidates):
                path = root / rel
                if not any(Path(rel).is_relative_to(s) for s in scopes):
                    continue
                if any(path == c or path.is_relative_to(c) for c in child_roots):
                    continue
                # Parent directory links include the temporary configs alias.
                if any(p.is_symlink() for p in path.parents if p != root and p.is_relative_to(root)):
                    continue
                if not path.exists() and not path.is_symlink():
                    continue
                if path.is_dir() and ((path / ".git").exists() or (path / ".git").is_file()):
                    continue
                if any(path == p or directory and path.is_relative_to(p) for p, directory in covered):
                    continue
                parts = Path(rel).parts
                result.append(dict(id=source["id"] + ":" + rel, source=str(path), target=None,
                                   repository=source["id"], app=parts[1] if parts[0]=="config" and len(parts)>1 else parts[0],
                                   category="config" if parts[0] in ("config", "termux") else "script",
                                   platforms=source["platforms"], applicable=self.applicable(source["platforms"]),
                                   status="discovered", tracked=False))
        if enrich:
            from manage import Manager
            from registration import Registration
            manager = Manager(self)
            rows = Registration(manager).repository(result, manager.system())
            return [dict(row, registration_status=row['status'], status='discovered',
                         tracked=False, applicable=self.applicable(row.get('platforms', [self.platform])))
                    for row in rows]
        return result

    @tracked('Tracking file metadata')
    def track(self, args):
        path = None
        if self.flat and (args.value.startswith('${') or Path(args.value).expanduser().is_absolute()):
            path = (self.resolve_source(args.value) if args.value.startswith('${')
                    else Path(args.value).expanduser())
            owner = self.source_owner(path)
            if args.repo and owner['id'] != args.repo:
                raise ValueError('--repo does not match the source owner')
            args.repo = owner['id']
        source = next((s for s in self.sources if s["id"] == args.repo), None)
        if not source or source["status"] != "available":
            raise ValueError("select a rooted source or an available repository with --repo")
        root = Path(source["root"])
        self.manifest(source)
        rel = path.relative_to(root) if path is not None else relative(args.value)
        path = root / rel
        if self.flat:
            self.resolve_source(self.source_spec(path))
        source_guards = {}
        if source.get('virtual'):
            from managed_destination import theme_artifact
            theme_artifact(path, self.theme_root, source_guards)
        if not path.exists() and not path.is_symlink():
            raise ValueError("source does not exist")
        if path != root and not path.parent.resolve().is_relative_to(root.resolve()):
            raise ValueError("source parent escapes repository")
        for child in self.sources:
            c = Path(child["root"])
            if c != root and c.is_relative_to(root) and (path == c or path.is_relative_to(c)):
                raise ValueError("track this source in its owning repository")
        if not args.id or not args.app or not args.category:
            raise ValueError("track requires --id, --app and --category")
        if path.is_dir() and args.strategy != "directory-link":
            raise ValueError("whole directories require --strategy directory-link")
        row = dict(id=args.id, source=rel.as_posix(), app=args.app, category=args.category,
                   platforms=args.platforms or (self.registry.entries.get(source["id"]+":"+args.id, source["platforms"]) if self.registry else source["platforms"]), target=args.target, strategy=args.strategy)
        if args.replaces:
            row["replaces"] = args.replaces
        if self.registry:
            from transactions import Store, digest, parents_safe
            from file_platform import state_root
            guards = dict(source_guards)
            for guarded in self.input_paths():
                parents_safe(guarded); guards[str(guarded)] = digest(guarded)
            fresh = Catalog(self.root, self.platform)
            doc = fresh.manifest(source)
            old = next((item for item in doc['resources'] if item['id'] == args.id), None)
            if old:
                row = dict(old, **row)
                if not args.platforms: row['platforms'] = old['platforms']
            if old == row: return row
            if old and not args.update: raise ValueError('record exists; use --update to change its metadata')
            updated = dict(doc, resources=sorted([item for item in doc['resources'] if item['id'] != args.id]+[row],key=lambda item:item['id']))
            Catalog(self.root, self.platform, {source['id']: updated}, profile=fresh.profile).records()
            operations = fresh.updates({source['id']: updated})
            result = Store(state_root()).apply('track',operations,guards,retain=True,catalogs=[*fresh.lock_paths(), *[op['path'] for op in operations]])
            return dict(row, transaction=result.get('id'))
        file = (Path(self.profile['layers'][-1]['root']) / 'profile.json'
                if self.profile['layers'] else self.base_path(source))
        lock = file.with_suffix(".lock")
        fd = open_nofollow(lock, os.O_RDWR | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a") as handle:
            lock_file(handle, blocking=True)
            fresh = Catalog(self.root, self.platform)
            doc = fresh.manifest(source)
            old = next((x for x in doc["resources"] if x["id"] == args.id), None)
            if old:
                # Tracking updates must not silently resume stashed resources or
                # erase platform-specific mappings and extension metadata.
                row = dict(old, **row)
            if old == row:
                return row
            if old and not args.update:
                raise ValueError("record exists; use --update to change its metadata")
            updated = dict(doc, resources=sorted([x for x in doc["resources"] if x["id"] != args.id] + [row], key=lambda r:r["id"]))
            # Validate candidate using the same reader before replacing the catalog.
            if not ID.fullmatch(args.id) or not ID.fullmatch(args.app) or not ID.fullmatch(args.category):
                raise ValueError("invalid resource identifiers")
            self.applicable(row["platforms"])
            if args.target:
                self.target(args.target)
            if args.replaces and any(not re.fullmatch(r"[a-z][a-z0-9_-]*:[a-z][a-z0-9_-]*", x) for x in args.replaces):
                raise ValueError("invalid replacement ID")
            for operation in fresh.updates({source['id']: updated}):
                atomic_json(Path(operation['path']), operation['data'])
        return row


def completion_ids(root, kind, selected_platform=None, include_inactive=False, repository=None):
    """Read mapping names and filters without probing targets, artifacts or imports."""
    from profiles import available
    from profile_views import selected as profile_context
    if kind not in ('file-resource', 'file-resource-or-path', 'file-repository', 'file-app', 'file-category'):
        raise ValueError('unknown file completion type')
    if selected_platform and selected_platform not in PLATFORMS:
        raise ValueError('unknown completion platform')
    platform_name = selected_platform or platform()
    context = (profile_context(root, selected_platform) if selected_platform and
               (root/'profiles'/selected_platform/'profile.json').is_file() else None)
    catalog = Catalog(root, platform_name, profile=context, _names_only=True)
    if kind == 'file-repository':
        return [s['id'] for s in catalog.sources if include_inactive or
                s['status'] == 'available' and catalog.applicable(s['platforms'])]
    names = set()
    field = {'file-app': 'app', 'file-category': 'category'}.get(kind)
    def collect(reader):
        for owner in reader.sources:
            if field and repository and owner['id'] != repository:
                continue
            if owner['status'] != 'available' or not include_inactive and not reader.applicable(owner['platforms']):
                continue
            rows = reader.effective.get(owner['id'])
            if rows is not None:
                mappings = rows.values()
            elif reader.registry:
                continue
            else:
                path = reader.base_path(owner)
                if not path.is_file() or path.name == 'profile.json':
                    continue
                mappings = read_json(path).get('resources', [])
            for row in mappings:
                name = row.get('id')
                if not isinstance(name, str) or not ID.fullmatch(name):
                    continue
                identity = owner['id'] + ':' + name
                if reader.registry and reader.registry.resolve(identity) != identity:
                    continue
                platforms = (reader.registry.entries.get(identity, owner['platforms']) if reader.registry
                             else row.get('platforms', owner['platforms']))
                if include_inactive or reader.applicable(platforms):
                    value = row.get(field) if field else identity
                    if isinstance(value, str) and value and value.isprintable():
                        names.add(value)
    collect(catalog)
    if include_inactive and catalog.flat:
        for layer in available(root, named=True):
            if layer['id'] != catalog.profile['current']:
                context = profile_context(root, layer['id'])
                collect(Catalog(root, context['facts']['platform'], profile=context, _names_only=True))
    return sorted(names)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['__complete']:
        if len(argv) not in (4, 5) or argv[3] not in ('0', '1'):
            raise ValueError('invalid file completion arguments')
        root = Path(os.environ.get('DOTS') or Path(__file__).resolve().parents[3])
        for name in completion_ids(root, argv[1], argv[2], argv[3] == '1', argv[4] if len(argv) == 5 else None):
            print(name)
        return 0
    from help_adapters import HelpArgumentParser
    parser = HelpArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["sources", "discover", "list", "locate", "show", "source", "target", "track"])
    parser.add_argument("value", nargs="?")
    parser.add_argument("--repo")
    parser.add_argument("--app")
    parser.add_argument("--category")
    parser.add_argument("--status")
    parser.add_argument("--platform", choices=sorted(PLATFORMS), default=platform())
    parser.add_argument("--all-platforms", action="store_true")
    parser.add_argument("--sort", choices=["id", "app", "repository", "source", "status"])
    parser.set_defaults(view=None)
    if argv[:1] == ['list']:
        from cli_preferences import VIEWS
        views = parser.add_mutually_exclusive_group()
        views.add_argument('--view', choices=VIEWS)
        views.add_argument('-s', '--short', dest='view', action='store_const', const='short')
        views.add_argument('--default', dest='view', action='store_const', const='default')
        views.add_argument('-v', '--verbose', dest='view', action='store_const', const='verbose')
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--pick", action="store_true")
    parser.add_argument("--id")
    parser.add_argument("--target")
    parser.add_argument("--platforms", nargs="+", choices=sorted(PLATFORMS))
    parser.add_argument("--strategy", choices=["link", "copy", "directory-link"], default="link")
    parser.add_argument("--replaces", action="append")
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args(argv)
    validate_cli(args, parser)
    from interaction import selection_requested as requested
    picking = requested(parser, args, [args.value] if args.value else [], args.action == 'show')
    configure(not args.json and args.action not in ('source', 'target'))
    cat = Catalog(Path(os.environ.get("DOTS") or Path(__file__).resolve().parents[3]), args.platform)
    if picking:
        from picker import select
        candidates = [r for r in cat.records(include_inactive=args.all_platforms) if args.all_platforms or r['applicable']]
        for option, field in ((args.repo, "repository"), (args.app, "app"), (args.category, "category"), (args.status, "status")):
            if option:
                candidates = [r for r in candidates if r.get(field) == option]
        chosen = select(candidates, 'show', owners=cat.sources)
        if not chosen:
            return 0
        args.value = chosen[0]['id']
    if args.action in ("locate", "show", "source", "target", "track") and not args.value:
        parser.error("this action requires a query, resource ID, or source")
    if args.action in ("sources", "list", "discover") and args.value:
        parser.error("this action takes options only")
    if args.action == "sources":
        rows = [s for s in cat.sources if not args.repo or s["id"] == args.repo]
    elif args.action == "track":
        rows = [cat.track(args)]
    else:
        rows = cat.discover() if args.action == "discover" else cat.records(include_inactive=args.all_platforms)
        if args.action == "locate":
            rows += cat.discover()
            q = args.value.casefold()
            rows = [r for r in rows if any(q in str(r.get(k, "")).casefold() for k in ("id", "source", "target", "app"))]
        if args.action in ("show", "source", "target"):
            rows = [r for r in rows if r["id"] == args.value]
            if len(rows) != 1:
                raise ValueError("resource needs a mapping in the selected profile" if cat.registry and args.value in cat.registry.entries else "resource ID not found")
        else:
            rows = [r for r in rows if args.all_platforms or r["applicable"]]
        for option, field in ((args.repo, "repository"), (args.app, "app"), (args.category, "category"), (args.status, "status")):
            if option:
                rows = [r for r in rows if r.get(field) == option]
        if args.action in ("show", "source", "target") and len(rows) != 1:
            raise ValueError("resource does not match the requested filters")
        rows.sort(key=lambda r:(str(r.get(args.sort or "id", "")), r["id"]))
    if args.json:
        print(json.dumps(dict(schema=1, platform=args.platform, resources=rows if args.action!="sources" else [], sources=rows if args.action=="sources" else cat.sources), ensure_ascii=False))
        return 0
    if args.action in ("source", "target"):
        value = rows[0].get(args.action)
        if value is None:
            raise ValueError("resource has no resolved target")
        print(value)
        return 0
    list_report = args.action == 'list' and (args.view is not None or os.environ.get('DOTS_MENU_CAPTURE') == '1')
    ui = Presentation(force_human=list_report, minimum_width=1 if args.action == 'list' else 24)
    if ui.human:
        ui.repository_roots(cat.sources)
        if args.action == 'list':
            from config_values import Controls
            from list_view import render_list
            try:
                preferences = Controls(cat.root, cat.profile).values.get('apps', {}).get('files', {})
            except (OSError, ValueError):
                # The catalog is still readable if optional display settings are broken.
                preferences = {}
            if not isinstance(preferences, dict):
                preferences = {}
            saved_view = preferences.get('list_view')
            view = args.view or (saved_view if saved_view in VIEWS else 'short')
            render_list(ui, rows, view, args.platform, args.repo,
                        group_by_status=args.sort is None and preferences.get('group_by_status', True))
        else:
            ui.render(args.action, rows, args.platform, args.repo)
    elif args.action == "show":
        for key, value in rows[0].items():
            print(f"{key}: {value}")
    elif args.action == "sources":
        for row in rows:
            print("\t".join((row["id"], row["status"], row["root"], ",".join(row["platforms"]))))
    else:
        for r in rows:
            print("\t".join(str(r.get(k, "")) for k in ("id", "status", "source", "target")))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SelectionEnded as end:
        sys.exit(end.status)
    except (KeyboardInterrupt, EOFError):
        sys.exit(130)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        ui = Presentation(sys.stderr)
        ui.emit(ui.paint(f"dots files: {exc}", "91"))
        sys.exit(1)
