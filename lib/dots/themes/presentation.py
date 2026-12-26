#!/usr/bin/env python3
"""Bounded theme-colored human panels; data interfaces never call this renderer."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import textwrap
import unicodedata

SGR = re.compile(r'\x1b\[[0-9;:]*m')


def clean(text, keep_sgr=False):
    def printable(part):
        return ''.join(c for c in part if c in '\n\t' or ord(c) >= 32 and not 127 <= ord(c) < 160)
    parts, start = [], 0
    for match in SGR.finditer(text):
        parts.append(printable(text[start:match.start()]))
        if keep_sgr:
            parts.append(match[0])
        start = match.end()
    parts.append(printable(text[start:]))
    return ''.join(parts)


def has_color(text):
    for match in SGR.finditer(text):
        fields = match[0][2:-1].split(';')
        index = 0
        while index < len(fields):
            field = fields[index].split(':')
            code = int(field[0] or 0)
            if 30 <= code <= 37 or 40 <= code <= 47 or 90 <= code <= 97 or 100 <= code <= 107:
                return True
            if code in (38, 48, 58):
                args = field[1:] if len(field) > 1 else fields[index + 1:]
                if args and args[0] in ('2', '5'):
                    if code in (38, 48):
                        return True
                    # Underline-color payload is not a foreground/background code.
                    if len(field) == 1:
                        index += 4 if args[0] == '2' else 2
            index += 1
    return False


def print_authored_logo(logo, indent=''):
    # Keep cross-line SGR state intact, isolating the whole block from the help.
    print('\x1b[0m' + '\n'.join(indent + line for line in logo.rstrip('\n').split('\n')) + '\x1b[0m')


def width(text):
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in SGR.sub('', text))


def escape(color, bg=False):
    return '\x1b[%s;2;%d;%d;%dm' % ('48' if bg else '38', *(int(color[i:i+2], 16) for i in (1, 3, 5)))


def luminance(color):
    channels = [int(color[i:i+2], 16) / 255 for i in (1,3,5)]
    return sum((c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) * w for c,w in zip(channels,(.2126,.7152,.0722)))


def readable(color, bg, fallback):
    a,b = sorted((luminance(color), luminance(bg)))
    return color if (b + .05) / (a + .05) >= 4.5 else fallback


def color_enabled():
    mode = os.environ.get('DOTS_COLOR', 'auto')
    return mode == 'always' or mode == 'auto' and sys.stdout.isatty() and os.environ.get('TERM', 'dumb') != 'dumb' and not os.environ.get('NO_COLOR')


def display(value):
    """One inert table cell; data APIs never pass through this function."""
    return clean(str(value)).replace('\n', '\\n').replace('\t', '\\t')


class ColorView:
    """Shared palette/style tables, sized in terminal cells, with plain fallbacks."""

    def __init__(self, colors=None, preview=False):
        colors = colors or {}
        self.colors = colors
        self.columns = max(12, min(120, shutil.get_terminal_size((80, 24)).columns))
        self.lines = 0
        self.pane_height = 0
        if preview and os.environ.get('FZF_PREVIEW_COLUMNS', '').isdigit():
            self.columns = max(8, min(1000, int(os.environ['FZF_PREVIEW_COLUMNS'])))
            height = os.environ.get('FZF_PREVIEW_LINES', '')
            self.pane_height = min(1000, int(height)) if height.isdecimal() else 0
        self.available = self.columns - 4
        self.base = self.accent = self.normal = self.reset = ''
        fg, bg = colors.get('foreground'), colors.get('background')
        if color_enabled() and all(isinstance(c, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', c) for c in (fg, bg)):
            if not preview:
                fg = readable(fg, bg, '#000000' if luminance(bg) > .179 else '#ffffff')
            self.base = escape(bg, True)
            self.normal = escape(fg)
            self.accent = escape(readable(colors.get('accent', fg), bg, fg))
            self.reset = '\x1b[0m'

    def line(self, text='', heading=False, indent=0, *, wrap=True):
        # Wrap by visible cells, including wide/combining Unicode and SGR swatches.
        prefix = self.base + (self.accent + '\x1b[1m' if heading and self.base else self.normal)
        room = max(1, self.available - indent)
        parts, part, cells = [], '', 0
        for token in re.findall(r'\x1b\[[0-9;:]*m|[^\x1b]', text):
            size = width(token)
            if wrap and cells + size > room and cells:
                parts.append(part); part, cells = '', 0
            part += token; cells += size
        parts.append(part)
        for part in parts:
            content = ' ' * indent + part
            padding = ' ' * max(0, self.available - width(content)) if self.base else ''
            print(prefix + '  ' + content + padding + ('  ' if self.base else '') + self.reset)
            self.lines += 1

    def fill(self):
        while self.lines < self.pane_height:
            self.line()

    def title(self, title, source=None):
        self.line(display(title), heading=True)
        if source:
            self.line('Source: ' + display(source))

    def paint(self, text, role):
        """An addressed-palette span, restoring this panel's foreground."""
        color = self.colors.get(role)
        text = display(text)
        if self.base and isinstance(color, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', color):
            return escape(color) + text + self.normal
        return text

    def artwork(self, logo):
        lines = [display(line) for line in logo]
        if self.base and lines:
            from text_gradient import gradient
            lines = gradient(lines, self.colors, regions=getattr(logo, 'regions', ()), restore=self.normal)
        for line in lines:
            self.line(line, wrap=False)

    def section(self, title, count):
        self.line()
        self.line(f'{title} ({count})', heading=True)

    def color(self, value):
        if value is None:
            return 'unset'
        label = f'index {value}' if isinstance(value, int) else display(value)
        code = ''
        if self.base:
            if isinstance(value, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', value):
                code = escape(value, True)
            elif isinstance(value, int) and 0 <= value <= 255:
                code = f'\x1b[48;5;{value}m'
        return code + '  ' + self.base + self.normal + ' ' + label if code else label

    def table(self, headers, rows):
        if not rows:
            self.line('No entries.')
            return
        sizes = [max(width(row[i]) for row in [headers, *rows]) for i in range(len(headers))]
        if sum(sizes) + 2 * (len(sizes) - 1) <= self.available:
            for row in [headers, *rows]:
                text = '  '.join(cell + ' ' * (size - width(cell)) for cell, size in zip(row, sizes)).rstrip()
                self.line(text, heading=row is headers)
        else:
            for row in rows:
                self.line(row[0], heading=True)
                for name, value in zip(headers[1:], row[1:]):
                    self.line(name + ': ' + value, indent=2)

    def palette(self, colors, native=False):
        terminal = {f'color{i}' for i in range(16)}
        groups = [('Native colors', sorted(colors))] if native else [
            ('Named colors', sorted(k for k, v in colors.items() if isinstance(v, str) and k not in terminal)),
            ('Terminal colors', [f'color{i}' for i in range(16) if f'color{i}' in colors])]
        for title, keys in groups:
            self.section(title, len(keys))
            self.table(['Name', 'Color'], [[display(k), self.color(colors[k])] for k in keys])

    def styles(self, title, entries, sequences=None):
        # Lists preserve parser suffix priority, including duplicate rules.
        self.section(title, len(entries))
        rows = []
        for index, (key, style) in enumerate(entries):
            attrs = ', '.join(display(k) + ('=false' if v is False else '')
                              for k, v in sorted(style.items()) if k not in ('fg', 'bg')) or 'none'
            rows.append([display(key), self.color(style.get('fg')), self.color(style.get('bg')), attrs])
            if sequences is not None:
                rows[-1].append(display(sequences[index]) or '(empty)')
        self.table(['Name', 'Foreground', 'Background', 'Attributes'] + (['Sequence'] if sequences is not None else []), rows)

    def fields(self, fields):
        for key, value in fields:
            path_field = key.lower() in ('path', 'source', 'target', 'file', 'directory', 'rule source')
            self.line(display(key) + ': ' + (self.resource(value) if path_field and str(value).startswith('/') else display(value)))

    def resource(self, path):
        # Paths inside a palette panel retain that panel's foreground/background.
        # Only the icon is shared; never read the active palette for these views.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from resources import Resources
        mode = os.environ.get('DOTS_ICONS', 'auto')
        enabled = mode == 'always' or (mode == 'auto' and sys.stdout.isatty() and os.environ.get('TERM', 'dumb') != 'dumb')
        if not enabled:
            return display(path)
        if not hasattr(self, '_resources'):
            self._resources = Resources()
        _, icon, _ = self._resources.describe(path, styled=False)
        return icon + ' ' + display(path)


STYLE_TITLES = {'type': 'File types', 'mime': 'MIME rules', 'extension': 'Extension rules', 'git': 'Git styles'}


def syntax_sample(view, colors):
    """Fixed inert sample, using the default bat theme's token roles."""
    view.line()
    view.line('Syntax preview', heading=True)
    def row(*tokens):
        text = ''
        for role, value in tokens:
            color = colors.get(role, colors['foreground'])
            text += (escape(color) if view.base else '') + value
        view.line(text + view.normal)
    row(('muted', '# A small theme preview'))
    row(('bright_yellow', 'def '), ('bright_blue', 'greet'), ('foreground', '(name):'))
    row(('foreground', '    count = '), ('yellow', '3'))
    row(('foreground', '    message = '), ('bright_green', '"Hello, "'), ('foreground', ' + name'))
    row(('foreground', '    '), ('bright_yellow', 'return '), ('foreground', 'message, count'))
    view.line()
    row(('green', 'Success  '), ('warning', 'Warning  '), ('error', 'Error  '), ('info', 'Info'))


def render_preview(identity, colors, mode='', palette=True, logo=(), *, view=None, fill=True):
    view = view if view is not None else ColorView(colors, preview=True)
    view.artwork(logo)
    view.title(display(identity) + (' (' + display(mode) + ')' if mode else ''))
    syntax_sample(view, colors)
    if palette:
        view.palette(colors)
    if fill:
        view.fill()
    return view


def wrap_cells(text, limit):
    part, size = '', 0
    for ch in text:
        n = width(ch)
        if size and size + n > limit:
            yield part
            part, size = '', 0
        part += ch
        size += n
    yield part


def table_swatch(prefs, preview):
    """The picker advances from the effective preference without changing it."""
    from style_catalog import THEME_SWATCHES
    mode = os.environ.get('DOTS_ICONS', 'auto')
    if mode != 'always' and not (mode == 'auto' and sys.stdout.isatty() and os.environ.get('TERM', 'dumb') != 'dumb'):
        return '', '', ''
    glyph = display(prefs.icon('theme.swatch', app='cli') or '')
    step = os.environ.get('_DOTS_THEME_BLOCK_STEP', '')
    if not preview or not step.isdecimal() or len(step) > 10:
        return glyph, '', ''
    choices = list(THEME_SWATCHES)
    if glyph not in THEME_SWATCHES:
        choices.insert(0, glyph)
    index = (choices.index(glyph) + int(step)) % len(choices)
    glyph = choices[index]
    name = THEME_SWATCHES[glyph][0] if glyph in THEME_SWATCHES else ('Custom' if glyph else 'Hidden')
    return glyph, name, f'{index + 1}/{len(choices)} · '


def render_report(palette, directory, title, action, group, fmt):
    from color_formats import metric
    from config_values import Controls
    from style_catalog import THEME_SWATCHES, swatch_glyphs, swatch_padding
    from style_config import Styles
    if action == 'styles':
        from palette_native import styles
        return render_colors(styles().resolve(palette, directory), 'Configured sources', 'styles', preview=True)
    view = ColorView(palette['colors'], preview=True)
    # A sparse native palette can still show true swatches on terminal defaults.
    if action == 'native' and color_enabled() and not view.base:
        view.base, view.reset = '\x1b[49m', '\x1b[0m'
    if action == 'syntax':
        view.title(display(title))
        syntax_sample(view, view.colors)
        view.fill()
        return

    controls = Controls()
    settings = controls.values['formatting']['apps']['theme']
    prefs = Styles(selected=controls.selected, palette=palette)
    codes = {key: '\x1b[' + prefs.sgr('theme.' + key, app='cli') + 'm'
             for key in ('title', 'label', 'border', 'name', 'value')} if view.base else {}
    def paint(role, text):
        if not view.base:
            return text
        return (escape(role) if role.startswith('#') else codes[role]) + text + view.reset + view.base

    choice, block_name, position = table_swatch(prefs, view.pane_height)
    preset = THEME_SWATCHES.get(choice)
    glyph = swatch_glyphs(choice)
    indent, padding = settings['indent'], settings['cell_padding']
    gap = swatch_padding(choice) + settings['swatch_gap'] if glyph else 0
    cells = [(key, hexval, metric(hexval, fmt).replace('\x1b', r'\e')) for _, key, hexval in group]
    label = 'Hex' if fmt == 'hex' else fmt.upper()
    # Keep room for "accent", its hex value and three borders before padding.
    if view.columns < 16 + indent + 4 * padding + width(glyph) + gap:
        indent = padding = 0
    if width(glyph) + gap > view.columns - 7:
        glyph, gap = '', 0
    offset = width(glyph) + gap
    room = view.columns - 3 - indent - padding * 4
    left = max([5] + [offset + width(key) for key, _, _ in cells])
    right = max([width(label)] + [width(value) for _, _, value in cells])
    # The title can use the space occupied by the padded column divider.
    title = display(title)
    divider_width = 1 + 2 * padding
    left = max(left, min(room, width(title) - divider_width) - right)
    if left + right > room:
        right = min(right, max(room // 2, room - left))
        left = room - right
    if offset >= left:
        glyph, offset = '', 0
    space = ' ' * padding
    prefix = ' ' * indent + view.base
    border = codes.get('border', '')
    edge = paint('border', '│')
    shade = view.colors.get('darker_background')
    shadow = escape(shade) if view.base and shade else '\x1b[39m'
    backing = escape(shade, bg=True) if choice == 'inset-solid' and view.base and shade else ''

    def block(value):
        if not view.base or len(glyph) == 1 or not preset:
            return paint(value, glyph)
        start = preset[1]
        if start is None:
            return escape(value, bg=True) + glyph + view.reset + view.base
        before = shadow + glyph[:start] if start else ''
        center = backing + escape(value) + glyph[start:-1]
        if backing:
            center += view.base
        return before + center + shadow + glyph[-1] + view.reset + view.base

    def line(*fields):
        body = ''.join(edge + space + field + space for field in fields)
        print(prefix + body + border + '│' + view.reset)

    def rule(chars):
        a, b, c = chars
        bar = a + '─' * (left + 2 * padding) + b + '─' * (right + 2 * padding) + c
        print(prefix + border + bar + view.reset)

    def row(key, value, swatch=''):
        from itertools import zip_longest
        lead = offset if swatch else 0
        for index, (name, val) in enumerate(zip_longest(wrap_cells(key, max(1, left-lead)),
                                                       wrap_cells(value, right), fillvalue='')):
            icon = block(swatch) + ' ' * gap if lead and not index else ' ' * lead
            a = icon + paint('name' if swatch else 'label', name) + ' ' * (left - lead - width(name))
            b = paint('value' if swatch else 'label', val) + ' ' * (right - width(val))
            line(a, b)

    rule('┌─┐')
    span = left + divider_width + right
    block_label = position + block_name if width(position + block_name) <= span else block_name
    for role, text in (('title', title), ('label', block_label)):
        if not text:
            continue
        for part in wrap_cells(text, span):
            line(paint(role, part) + ' ' * (span - width(part)))
    rule('├┬┤')
    row('Color', label)
    rule('├┼┤')
    for key, hexval, value in cells:
        row(key, value, hexval)
    rule('└┴┘')


def render_colors(doc, source, action=None, result=None, context=None, preview=False):
    view = ColorView(doc['colors'], preview=preview)
    view.title(f"{doc['id']} ({doc['mode']})", source)
    if action == 'styles':
        for group, title in STYLE_TITLES.items():
            if group in doc['styles']:
                view.styles(title, sorted(doc['styles'][group].items()))
            elif group == 'git':
                view.line('Git styles unavailable; run theme refresh to publish them.')
    elif action in STYLE_TITLES and not context:
        view.styles(STYLE_TITLES[action], sorted(result.items()))
    else:
        if context:
            view.fields(context.items())
        if result.get('group'):
            view.fields([('Group', result['group'])])
        view.styles('Style', [(result['key'], result['style'])])
        source = result.get('source', {})
        if isinstance(source, dict):
            view.section('Rule sources', len(source))
            view.table(['Field', 'Source'], [[display(k), view.resource(v)] for k, v in sorted(source.items())])
        elif source:
            view.fields([('Rule source', source)])
    view.fill()


def render_parsed(result, colors=None):
    view = ColorView(colors)
    view.title('LS_COLORS')
    for title, entries in [('Filesystem rules', list(result['types'].values())), ('Suffix rules', result['suffixes'])]:
        view.styles(title, [(entry['key'], entry['style']) for entry in entries], [entry['sequence'] for entry in entries])
    view.section('Invalid entries', len(result['invalid']))
    if result['invalid']:
        for error in result['invalid']:
            view.line(display(error))
    else:
        view.line('None.')


def main():
    p = argparse.ArgumentParser(); p.add_argument('--theme', required=True); p.add_argument('--logo'); p.add_argument('--palette', action='store_true')
    p.add_argument('--help-prog')
    args = p.parse_args()
    colored = color_enabled()
    text = sys.stdin.read()
    logo = ''
    if args.logo and not Path(args.logo).is_symlink():
        try: logo = clean(Path(args.logo).read_text()[:65536], keep_sgr=True)
        except OSError: pass
    authored = has_color(logo)
    palette = None
    if colored:
        try:
            if os.name == 'nt':
                from palette_native import Themes
                palette = Themes().load(args.theme)['colors']
            else:
                bridge = Path(__file__).with_name('colors-query.bash')
                result = subprocess.run(['bash',str(bridge),args.theme],capture_output=True,text=True,timeout=15)
                if result.returncode: raise ValueError(result.stderr.strip())
                palette = json.loads(result.stdout)['colors']
        except (ValueError,OSError,subprocess.TimeoutExpired) as e:
            print('dots theme: palette unavailable; showing plain output: ' + str(e), file=sys.stderr)
    if not palette:
        if logo:
            if colored and authored: print_authored_logo(logo)
            else: print(clean(logo).rstrip())
        if args.help_prog:
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            from help_presentation import colorize_help
            print(colorize_help(clean(text).rstrip(), prog=args.help_prog, commands=('show', 'set', 'init'), color=colored))
        else: print(clean(text).rstrip())
        return
    fg, bg = palette['foreground'], palette['background']
    fg = readable(fg,bg,'#000000' if luminance(bg) > .179 else '#ffffff')
    accent = readable(palette['accent'],bg,fg)
    muted = readable(palette['muted'],bg,fg)
    try: columns = max(12,min(120,shutil.get_terminal_size((80,24)).columns))
    except ValueError: columns=80
    panel = max(10,columns-2)
    body = clean(text).splitlines()
    lines = []
    if logo and max(map(width,logo.splitlines()),default=0) <= panel-4:
        if authored: print_authored_logo(logo, indent='  ')
        else: lines.extend((line,'logo', None) for line in clean(logo).rstrip().splitlines())
        lines.append(('', 'body', None))
    help_styles = None
    if args.help_prog:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from help_presentation import HelpStyles, syntax_spans
        help_styles = HelpStyles(palette=palette)
    help_section = ''
    for index,line in enumerate(body):
        kind = 'heading' if index == 0 or line.endswith(':') else 'body'
        spans = None
        if help_styles is not None:
            stripped = line.strip()
            if kind == 'heading':
                help_section = stripped.lower().rstrip(':')
                spans = [(line, 'heading')]
            elif stripped.startswith(('Usage:', 'Formats:')):
                lead, content = line.split(':', 1)
                spans = [(lead+':', 'heading'), *syntax_spans(content, prog=args.help_prog,
                          kind='syntax' if stripped.startswith('Usage:') else 'argument', commands=('show','set','init'))]
            elif help_section in ('actions', 'options'):
                match_row = re.match(r'(\s*)(.*?)(\s{2,})(\S.*)', line)
                if match_row:
                    before, label, gap, description = match_row.groups()
                    label_spans = syntax_spans(label, prog=args.help_prog,
                                               kind='option' if label.startswith('-') else 'command', commands=('show','set','init'))
                    if help_section == 'actions':
                        label_spans = [(value, 'command' if value in ('show','set','init') else 'punctuation' if value=='/' else role)
                                       for value,role in label_spans]
                    spans = [(before, 'description'), *label_spans,
                             (gap, 'description'), *syntax_spans(description, prog=args.help_prog, kind='description')]
                else:
                    spans = syntax_spans(line, prog=args.help_prog, kind='option' if help_section=='options' else 'command',
                                         commands=('show','set','init'))
            else:
                spans = syntax_spans(line, prog=args.help_prog,
                                     kind='syntax' if help_section=='examples' else 'argument' if help_section in ('flavors','formats') else 'description',
                                     commands=('show','set','init'))
        parts = textwrap.wrap(line, width=max(8,(panel-4)//(2 if any(width(c)>1 for c in line) else 1)), replace_whitespace=False, drop_whitespace=True, break_long_words=False, break_on_hyphens=False)
        offset = 0
        for part in [part for part in parts if part.strip()] or ['']:
            part_spans = None
            if spans is not None:
                start = line.find(part, offset)
                stop = start+len(part)
                part_spans = []
                position = 0
                for value, role in spans:
                    end = position+len(value)
                    if end>start and position<stop:
                        part_spans.append((value[max(0,start-position):min(len(value),stop-position)],role))
                    position = end
                offset = stop
            lines.append((part,kind,part_spans))
    base = escape(bg,True)
    for line,kind,spans in lines:
        # Long IDs remain whole, even if they exceed the nominal panel width.
        color = accent if kind in ('heading','logo') else muted if line.startswith('  #') else fg
        prefix = base + escape(color) + ('\x1b[1m' if kind == 'heading' else '')
        match = re.search(r'#[0-9a-fA-F]{6}',line) if args.palette else None
        if match:
            prefix += escape(match[0],True) + '  ' + base + escape(color) + ' '
        padding = max(0,panel-width(line)-4-(3 if match else 0))
        if help_styles is not None and spans is not None:
            normal = '\x1b[0m'+base+escape(fg)
            styled = ''.join(normal+'\x1b['+help_styles.code(role).removeprefix('0;')+'m'+value+normal
                             if value and not value.isspace() else value for value,role in spans)
            print(base+escape(fg)+'  '+styled+' '*padding+'  '+'\x1b[0m')
        else:
            print(prefix + '  ' + line + ' '*padding + '  ' + '\x1b[0m')


if __name__ == '__main__': main()
