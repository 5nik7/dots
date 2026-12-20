"""ANSI preview, safe fzf records, file-backed filtering and URL actions."""
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import textwrap
import urllib.parse
from .common import AKG_LABEL, ROOT, Package, Error, clean, atomic, which, budget, phase, diagnostics, diagnostic, run
from .backends import Backend
from .catalog import external, EvidenceCache
from .fzf import invocation, PROTOCOL
from .detect import termux

PREVIEW_ROLES = {'title': 'package', 'heading': 'preview.heading', 'good': 'preview.success',
                 'warn': 'preview.warning', 'dim': 'muted', 'label': 'preview.label'}
PALETTE = {'package': '1;95', 'manager': '1;34', 'picker.description': '39', 'picker.muted': '90', 'muted': '2',
           'preview.heading': '1;36', 'preview.success': '32', 'preview.warning': '33',
           'preview.label': '36'}


def _color_enabled(mode, *, picker):
    # FZF displays these spans on its terminal even when stdout carries a selection.
    return mode == 'always' or (mode == 'auto' and 'NO_COLOR' not in os.environ and (picker or sys.stdout.isatty()))


def colorizer(mode, preview=False):
    if not _color_enabled(mode, picker=preview):
        return lambda text, kind: str(text)
    try:
        from .presentation import styles
        palette = styles()
    except ImportError:
        # Retained source-only installations have no shared Dots modules.
        palette = PALETTE

    def paint(text, kind):
        code = palette.get(PREVIEW_ROLES.get(kind, kind), '0')
        return '\x1b[' + code + 'm' + str(text) + '\x1b[0m'
    return paint


def colored(text, kind, mode='auto', preview=False):
    return colorizer(mode, preview)(text, kind)


def picker_colors(mode, *, preview):
    """Preserve inherited FZF colors outside the package preview frame."""
    if not _color_enabled(mode, picker=True):
        return ['--color=bw']
    if not preview:
        return []
    try:
        from .presentation import preview_border
    except ImportError:
        return []
    border = preview_border()
    return ['--color=preview-border:' + border] if border else []


def manager_label(backend, paint):
    if not getattr(backend, 'akg', False):
        return paint(backend.name, 'manager')
    return ''.join(paint(text, role) if role else text for text, role in AKG_LABEL)


def render(p, backend, color='auto', preview=False, message=''):
    try:
        width = max(16, min(120, int(os.environ.get('FZF_PREVIEW_COLUMNS', '80')) - 2))
    except ValueError:
        width = 78
    out = []
    c = colorizer(color, preview)
    def wrap(value, indent=''):
        for para in str(value).splitlines() or ['']:
            out.extend(c(line,'value') for line in (textwrap.wrap(clean(para), width=width, initial_indent=indent,
                                     subsequent_indent=indent) or ['']))
    def heading(s): out.extend(['', c(s.upper(), 'heading')])
    def field(label, value, kind=None):
        if value in ('', None): return
        prefix = label + ': '
        stacked = len(prefix) + 12 >= width
        if kind == 'manager' and getattr(backend, 'akg', False):
            # Keep the two styled parts together, even in a stacked preview.
            lead = c(label + ':', 'label') + '\n  ' if stacked else c(prefix, 'label')
            out.append(lead + manager_label(backend, c))
        elif stacked:
            out.append(c(label + ':', 'label'))
            wrap(value, '  ')
        else:
            lines = textwrap.wrap(clean(value), width=max(10, width-len(prefix))) or ['']
            out.append(c(prefix, 'label') + (c(lines[0], kind or 'value')))
            out.extend(' ' * len(prefix) + c(l,kind or 'value') for l in lines[1:])
    out.append(c(clean(p.name), 'title'))
    out.append(c('─' * min(width, 44), 'dim'))
    field('Manager', backend.name, 'manager')
    field('Scope', backend.scope)
    field('Status', 'Installed [i]' if p.installed else 'Not installed', 'good' if p.installed else 'dim')
    version_role = 'preview.version' if preview else 'version'
    field('Version', p.version, version_role)
    field('Installed', p.installed_version, version_role)
    field('Repository', p.repo)
    heading('Description')
    wrap(p.description or 'No description supplied by this package source.')
    if p.external:
        heading('External commands [e]')
        for e in p.external:
            field(e['command'], e['path'], 'warn')
            if e.get('resolved') != e['path']:
                field('Resolves to', e.get('resolved'))
            wrap(e['match'] + '; ' + e['position'] + '; ' + e['ownership'])
        wrap('An executable match is evidence, not proof that the repository package is installed.')
    if p.details:
        heading('Package details')
        for k, v in p.details.items():
            field(clean(k), v)
    heading('Links')
    wrap(p.url if valid_url(p.url) else 'No HTTP(S) homepage supplied.')
    if message:
        heading('Notice')
        wrap(message)
    if preview:
        out.extend(['', c('Alt-O open URL · Ctrl-X preview', 'picker.muted')])
    return '\n'.join(out)


def valid_url(url):
    try:
        parsed = urllib.parse.urlsplit(url)
        return parsed.scheme in ('https', 'http') and bool(parsed.hostname) and not re.search(r'[\x00-\x20\x7f]', url)
    except (ValueError, TypeError):
        return False


def opener(url):
    if not valid_url(url):
        raise Error('No valid HTTP(S) homepage available for this package.')
    if termux():
        for exe in ('termux-open-url', 'termux-open'):
            if which(exe):
                return [which(exe), url]
    if sys.platform == 'darwin' and which('open'):
        return [which('open'), url]
    if which('wslview'):
        return [which('wslview'), url]
    if which('xdg-open'):
        return [which('xdg-open'), url]
    if which('gio'):
        return [which('gio'), 'open', url]
    raise Error('No supported URL opener found (termux-open-url, termux-open, open, wslview, xdg-open, gio).')


def row(p, index, paint, *, show_installed_marker, show_source=False):
    record = str(index) + '\t' + paint(clean(p.name), 'title')
    fields = []
    markers = ''
    if show_installed_marker and p.installed:
        markers += paint('[i]', 'good')
    if p.external:
        markers += paint('[e]', 'warn')
    if markers:
        fields.append(markers)
    if show_source or p.repo == 'akgur':
        fields.append(paint('AKGUR' if p.repo == 'akgur' else clean(p.repo) or 'Termux', 'manager'))
    description = clean(p.description or '')
    if description:
        fields.append(paint(description, 'picker.description'))
    if fields:
        record += '\t' + paint('· ', 'picker.muted') + paint(' · ', 'picker.muted').join(fields)
    return record


def pick(rows, backend, cfg, query='', completion=False, *, command=None, installed_only=False):
    install = command == 'install'
    if os.name == 'nt':
        return native_pick(rows, backend, cfg, query, install=install, installed_only=installed_only)
    if installed_only and install and backend.name == 'apt' and backend.termux:
        from .termux_apt import catalog
        if catalog(backend, cfg):
            rows = [replace(p, name='akgur/'+p.name.partition(':')[0]) if p.repo == 'akgur' else p
                    for p in rows]
    fzf = which('fzf')
    if not fzf:
        raise Error('fzf is required for the picker. Install fzf or add ~/.fzf/bin to PATH.')
    if not rows:
        if backend.remote_inventory:
            raise Error('No cached candidates. Use install --query NAME (pip/uv: exact name), or supply exact package names.')
        diagnostic('No packages in the selected manager/scope.', warning=True)
        return []
    with phase('Preparing picker rows'):
        if cfg.get('external_detection'):
            EvidenceCache(backend, cfg).apply(rows)
    args, env = invocation(fzf, packages=True)
    with tempfile.TemporaryDirectory(prefix='pkgs-') as tmp:
        root = Path(tmp)
        state = {'backend': backend.name, 'global': backend.global_scope, 'cfg': cfg,
                 'akg': getattr(backend, 'akg', False),
                 'packages': [asdict(p) for p in rows]}
        atomic(root / 'state.json', json.dumps(state))
        paint = colorizer(cfg['color'], preview=True)
        records = [row(p, i, paint, show_installed_marker=command != 'uninstall', show_source=state['akg'])
                   for i, p in enumerate(rows)]
        atomic(root / 'all', '\n'.join(records) + '\n')
        hidden_rows = [record for record, p in zip(records, rows) if not p.installed]
        atomic(root / 'hide', '\n'.join(hidden_rows) + ('\n' if hidden_rows else ''))
        initial = root / 'all'
        if install and not installed_only:
            (root / 'hidden').touch()
            initial = root / 'hide'
        env.update(PKGS_SESSION=tmp, PKGS_MAIN=str(ROOT / 'main.py'), PKGS_PYTHON=sys.executable)
        helper = 'exec "$PKGS_PYTHON" "$PKGS_MAIN" __session '
        binds = ['ctrl-x:toggle-preview', 'alt-i:reload(' + helper + 'toggle)',
                 'alt-o:execute-silent(' + helper + 'open {1})+refresh-preview',
                 'tab:toggle+down', 'shift-tab:toggle+up']
        action = 'insert names' if completion else 'accept'
        header = '\n'.join((
            manager_label(backend, paint) + ' · ' + backend.scope,
            paint('Alt-I show/hide installed · Tab select · Ctrl-X preview · Alt-O URL', 'picker.muted'),
            paint(f'Enter {action} · Esc cancel · [e] cached; highlight for current evidence', 'picker.muted'),
        ))
        # FZF merges layout tokens in order. An explicit pkgs layout wins over
        # these defaults, which in turn override inherited hidden/one-sided frames.
        window = ('nohidden:' if install else '') + 'border-sharp:' + cfg['preview']
        args += ['--ansi', '--multi', '--cycle', '+e', '--no-hscroll',
                '--delimiter=\t', '--preview=' + helper + 'preview {1}',
                '--preview-window=' + window, '--query=' + query,
                '--header=' + header, '--bind=' + ','.join(binds)]
        args += picker_colors(cfg['color'], preview=True)
        args += PROTOCOL
        with initial.open() as stream:
            diagnostic('Launching fzf: ' + fzf)
            proc = subprocess.run(args, stdin=stream, stdout=subprocess.PIPE, text=True, env=env)
        if proc.returncode in (1, 130):
            return []
        if proc.returncode:
            raise Error(f'fzf exited {proc.returncode}')
        selected = []
        for line in proc.stdout.splitlines():
            if not line: continue
            ident = line.partition('\t')[0]
            if not ident.isdigit() or int(ident) >= len(rows):
                raise Error('Unexpected fzf output. Check output-changing FZF_DEFAULT_OPTS.')
            p = rows[int(ident)]
            if p.name not in [x.name for x in selected]:
                selected.append(p)
        return selected


def native_pick(rows, backend, cfg, query='', *, install=False, installed_only=False):
    """Native shared selector; no POSIX preview shell is required on Windows."""
    sys.path.insert(0,str(ROOT.parent.parent/'lib/dots'))
    from interaction import Selector, SelectionEnded
    selector = Selector('gum' if which('gum') else 'plain')
    rows = [p for p in rows if query.casefold() in (p.name+' '+p.description).casefold()]
    toggle_installed = install and any(p.installed for p in rows)
    hidden = install and not installed_only
    selected = set()
    try:
        while True:
            labels = {str(i+1)+'. ['+('x' if i in selected else ' ')+'] '+clean(p.name)+
                (' — '+p.details['disabled_reason'] if p.details.get('disabled_reason') else ''):i
                for i,p in enumerate(rows) if not (hidden and p.installed)}
            actions = ['Accept selection','Details','Clear selection','Cancel']
            toggle = 'Show installed packages' if hidden else 'Hide installed packages'
            if toggle_installed:
                actions.append(toggle)
            choice = selector.pick('filter',backend.scope,[*actions,*labels])
            if choice == toggle:
                hidden = not hidden
                if hidden:
                    selected = {i for i in selected if not rows[i].installed}
                continue
            if choice == 'Cancel': return []
            if choice == 'Accept selection': return [p for i,p in enumerate(rows) if i in selected]
            if choice == 'Clear selection': selected.clear();continue
            if choice == 'Details':
                value = selector.pick('filter','Package details',['Back',*labels])
                if value != 'Back':
                    package = rows[labels[value]]
                    value, notice = (package, '') if package.details.get('disabled_reason') else enrich(package,backend,cfg)
                    print(render(value,backend,cfg['color'],message=notice))
                continue
            index = labels[choice]
            if rows[index].details.get('disabled_reason'):
                print(clean(rows[index].details['disabled_reason']),file=sys.stderr)
            elif index in selected: selected.remove(index)
            else: selected.add(index)
    except SelectionEnded as error:
        if error.status in (0,130): return []
        raise Error('native package selector failed') from error


def session(action, ident=None):
    root = Path(os.environ['PKGS_SESSION'])
    if action == 'toggle':
        flag = root / 'hidden'
        if flag.exists():
            flag.unlink()
            source = 'all'
        else:
            flag.touch()
            source = 'hide'
        print((root / source).read_text(), end='')
        return 0
    data = json.loads((root / 'state.json').read_text())
    if action not in ('preview', 'open') or ident is None or not ident.isdigit():
        raise Error('Invalid preview action or identifier.')
    index = int(ident)
    p = Package(**data['packages'][index])
    backend = Backend(data['backend'], data['global'])
    if data.get('akg'):
        backend.akg = True
        backend.cache_key += '|akg'
    detail_file = root / ('detail-' + str(index) + '.json')
    message_file = root / ('message-' + str(index))
    message = message_file.read_text() if message_file.exists() else ''
    cfg = data['cfg']
    if action == 'preview':
        print(render(p, backend, cfg['color'], True, 'Loading metadata and external evidence…'), flush=True)
    with diagnostics(cfg.get('debug', False), quiet=True):
        if detail_file.exists():
            saved = json.loads(detail_file.read_text())
            p = Package(**saved['package'])
            message = saved.get('notice', '') or message
        else:
            with budget(5):
                p, notice = enrich(p, backend, cfg)
            message = notice or message
            atomic(detail_file, json.dumps({'package': asdict(p), 'notice': notice}))
    if action == 'open':
        try:
            run(opener(p.url), timeout=5)
            message = 'Opened package homepage.'
        except (Error, OSError) as e:
            message = str(e)
        atomic(message_file, message)
        return 0
    # fzf supports clearing a streamed preview; this escape is our own control,
    # never untrusted metadata. Basic information was visible throughout the wait.
    print('\x1b[2J' + render(p, backend, cfg['color'], True, message), flush=True)
    return 0


def enrich(p, backend, cfg):
    """Bounded optional enrichment, also used after accepting search results."""
    notices = []
    with budget(5):
        try:
            with phase('Reading package metadata'):
                p = backend.info(p)
        except (Error, OSError, ValueError) as e:
            notices.append('Metadata unavailable: ' + str(e))
        try:
            p = external(p, backend, cfg, cache=EvidenceCache(backend, cfg))
        except (Error, OSError) as e:
            notices.append('External evidence unavailable: ' + str(e))
    return p, '; '.join(notices)
