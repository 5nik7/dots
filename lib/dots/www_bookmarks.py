"""Checkout-local HTTPS bookmarks, shared by www, its picker and completion."""
from dataclasses import dataclass
from functools import lru_cache
import argparse
import io
import json
import os
import stat

from files.catalog import Presentation
from files.file_platform import open_nofollow, state_root
from files.transactions import Store, digest, parents_safe
from help_adapters import HelpArgumentParser
from interaction import SelectionEnded, SelectionEvent, terminal
from menu_tmux import TmuxContext
from menus import Entry, Menu, choose
from profile_config import checkout
from profiles import directory, resolve
from www_icons import bookmark_icon, checked_icon


MAX_BYTES = 4 * 1024 * 1024
PICK_TARGET = object()


@dataclass(frozen=True)
class Bookmark:
    url: str
    name: str = ''
    icon: str = ''

    def document(self):
        entry = {'name': self.name, 'url': self.url} if self.name else {'url': self.url}
        if self.icon:
            entry['icon'] = self.icon
        return entry


def checked_name(value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError('bookmark name must be nonempty printable text')
    return value


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate field in bookmark catalog')
        result[key] = value
    return result


def read_bookmarks(path, normalize_url, *, guarded):
    parents_safe(path)
    try:
        fd = open_nofollow(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0))
    except FileNotFoundError:
        return [], None
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            raise ValueError('bookmark catalog must be a bounded regular file')
        # Obtain the guard before reading through the path used for publication.
        # Recheck descriptor identity as well, in case open raced a replacement.
        before = digest(path) if guarded else None
        if guarded and not os.path.samestat(info, path.stat()):
            raise ValueError('bookmark catalog changed while reading')
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or guarded and digest(path) != before:
        raise ValueError('bookmark catalog grew or changed while reading')
    document = json.loads(data.decode('utf-8'), object_pairs_hook=unique_fields)
    if (not isinstance(document, dict) or set(document) != {'schema', 'bookmarks'}
            or type(document['schema']) is not int or document['schema'] != 1
            or not isinstance(document['bookmarks'], list)):
        raise ValueError('expected a schema-1 bookmark catalog: ' + str(path))
    rows = []
    urls = set()
    names = set()
    for entry in document['bookmarks']:
        if not isinstance(entry, dict) or 'url' not in entry or entry.keys() - {'url', 'name', 'icon'}:
            raise ValueError('invalid bookmark fields in ' + str(path))
        url = entry['url']
        if not isinstance(url, str) or normalize_url(url) != url:
            raise ValueError('stored bookmark must have a normalized HTTPS URL')
        name = checked_name(entry['name']) if 'name' in entry else ''
        if url in urls or url in names or name and (name in names or name in urls):
            raise ValueError('duplicate bookmark URL or name in ' + str(path))
        urls.add(url)
        if name:
            names.add(name)
        rows.append(Bookmark(url, name, checked_icon(entry.get('icon', ''))))
    return rows, before


class Catalog:
    def __init__(self, root, scope, normalize_url, *, guarded=False):
        self.paths = {}
        if scope != 'profile':
            self.paths['global'] = root / 'bookmarks.json'
        if scope != 'global':
            active = resolve(root)['current']
            self.paths['profile'] = directory(root, active) / 'bookmarks.json'
        self.rows = {}
        self.guards = {}
        for owner, path in self.paths.items():
            self.rows[owner], before = read_bookmarks(path, normalize_url, guarded=guarded)
            if guarded:
                self.guards[str(path)] = before

    def ordered(self):
        rows = [(owner, row) for owner, bookmarks in self.rows.items() for row in bookmarks]
        return sorted(rows, key=lambda item: ((item[1].name or item[1].url).casefold(), item[1].url, item[0]))

    def find(self, value, normalize_url):
        try:
            url = normalize_url(value)
        except ValueError:
            url = None
        matches = []
        for owner, rows in self.rows.items():
            row = next((r for r in rows if value and value in (r.name, r.url)), None)
            if row is None and url:
                row = next((r for r in rows if r.url == url), None)
            if row is not None:
                matches.append((owner, row))
        if not matches:
            raise ValueError('no saved bookmark matches that name or URL')
        if len(matches) > 1:
            raise ValueError('bookmark matches both scopes; select --global or --profile')
        return matches[0]

    def save(self, owner, bookmark, *, previous=None):
        rows = self.rows[owner]
        if previous == bookmark or previous is None and bookmark in rows:
            if previous and any(digest(path) != before for path, before in self.guards.items()):
                raise ValueError('bookmark catalog changed after preview; repeat the edit')
            return None
        keys = {bookmark.url, bookmark.name} - {''}
        if any(keys.intersection((row.name, row.url)) for row in rows if row != previous):
            raise ValueError('bookmark URL or name already exists in this scope')
        if previous is None:
            return self.write(owner, [*rows, bookmark], 'add')
        return self.write(owner, [bookmark if row == previous else row for row in rows], 'edit')

    def write(self, owner, rows, action):
        path = self.paths[owner]
        if not path.parent.is_dir():
            raise ValueError('bookmark directory is unavailable: ' + str(path.parent))
        doc = {'schema': 1, 'bookmarks': [row.document() for row in rows]}
        payload = json.dumps(doc, indent=2, ensure_ascii=False) + '\n'
        if len(payload.encode('utf-8')) > MAX_BYTES:
            raise ValueError('bookmark catalog exceeds its size limit')
        catalogs = [p for p in self.paths.values() if p.parent.is_dir()]
        result = Store(state_root()).apply('www-bookmarks-' + action,
            [{'path': str(path), 'text': payload}], self.guards, retain=True, catalogs=catalogs)
        return result['id']


def candidates(root, scope=None, *, include_icons=False):
    """Read only the requested catalogs. Blank names denote URL-only bookmarks."""
    from www_cli import normalize_url
    catalog = Catalog(checkout(root), scope, normalize_url)
    if include_icons:
        return tuple((row.name, row.url, owner, row.icon) for owner, row in catalog.ordered())
    return tuple((row.name, row.url, owner) for owner, row in catalog.ordered())


def parser(edit=False):
    if edit:
        result = HelpArgumentParser(prog='www bookmarks edit', allow_abbrev=False,
            description='Edit a saved bookmark by name or URL, or choose one with FZF.',
            epilog='Supply fields to change only those values. With no fields, edit the current values interactively.')
        result.set_defaults(edit=PICK_TARGET, add=None, open=None, remove=None, pick=False)
    else:
        result = HelpArgumentParser(prog='www bookmarks', allow_abbrev=False,
            description='Save, edit and open HTTPS bookmarks from the checkout and active profile.',
            epilog='Use www bookmarks edit --help for editing. For option-shaped names use --open=--help or --edit=--help.')
        actions = result.add_mutually_exclusive_group()
        actions.add_argument('-a', '--add', '--save', metavar='URL', help='Save an HTTPS address (global by default)')
        actions.add_argument('-e', '--edit', metavar='NAME_OR_URL', nargs='?', const=PICK_TARGET, help='Edit a bookmark by name, URL or picker')
        actions.add_argument('-r', '--remove', metavar='NAME_OR_URL', help='Remove a saved bookmark')
        actions.add_argument('-o', '--open', metavar='NAME_OR_URL', help='Open a saved bookmark')
        actions.add_argument('--pick', action='store_true', help='Choose a bookmark with FZF')
    result.add_argument('target', metavar='NAME_OR_URL', nargs='?', help='Saved bookmark to edit' if edit else argparse.SUPPRESS)
    result.add_argument('--url', metavar='URL', help='Change the bookmark’s HTTPS address')
    result.add_argument('--name', metavar='NAME', help='Set the bookmark name (empty clears it on edit)')
    result.add_argument('--icon', metavar='GLYPH', help='Set a custom icon (empty restores the automatic icon)')
    scope = result.add_mutually_exclusive_group()
    scope.add_argument('--global', dest='scope', action='store_const', const='global', help='Use checkout bookmarks')
    scope.add_argument('--profile', dest='scope', action='store_const', const='profile', help='Use active-profile bookmarks')
    placement = result.add_mutually_exclusive_group()
    placement.add_argument('--popup', action='store_true', help='Use the originating tmux client’s popup')
    placement.add_argument('--inline', action='store_true', help='Use the current terminal for FZF')
    return result


@lru_cache(maxsize=1)
def reserved_flags():
    return frozenset(parser()._option_string_actions) | {'--'}


def option_shaped_name(value):
    return value.startswith('-') and value.partition('=')[0] in reserved_flags()


def bookmark_action_index(words):
    index = 0
    while index < len(words) and words[index] in ('--global', '--profile', '--popup', '--inline'):
        index += 1
    return index


def literal_names(argv, *, edit_verb=False):
    # Bind literal option values, including completed labels such as -draft.
    # Keep the edit target separate so interspersed flags and -- remain usable.
    value_flags = {'--url', '--name', '--icon', '-o', '--open', '-r', '--remove', '-e', '--edit', '-a', '--add', '--save'}
    result = []
    targets = []
    editing = edit_verb
    index = 0
    while index < len(argv):
        word = argv[index]
        index += 1
        if word == '--':
            return [*result, '--', *targets, *argv[index:]]
        if word.partition('=')[0] in ('-e', '--edit'):
            editing = True
        if word in value_flags and index < len(argv) and not option_shaped_name(argv[index]):
            result.append(word + '=' + argv[index])
            index += 1
        elif editing and not option_shaped_name(word):
            targets.append(word)
        else:
            result.append(word)
    return [*result, '--', *targets] if targets else result


def picker_context(args, *, editing=False):
    inherited = os.name != 'nt' and bool(os.environ.get('DOTS_MENU_CONTEXT'))
    has_terminal = terminal() and os.environ.get('TERM') != 'dumb'
    interactive = args.pick or args.inline or args.popup or inherited or has_terminal
    context = None
    if interactive and not args.inline and os.name != 'nt' and (inherited or os.environ.get('TMUX')):
        context = TmuxContext.from_environment()
    if args.popup and context is None:
        raise ValueError('--popup requires an originating tmux client; use --inline in this terminal')
    if editing and context is None and not has_terminal:
        raise ValueError('interactive bookmark editing requires a terminal; supply a target and --url, --name or --icon')
    return interactive, context


def select_bookmark(catalog, interactive, context, *, editing=False):
    from style_config import current
    styles = current()
    rows = catalog.ordered()
    entries = {}
    for owner, row in rows:
        identity = owner + ':' + (row.name or row.url)
        role, glyph = bookmark_icon(row.url, custom=row.icon, styles=styles)
        description = owner + (' · ' + row.url if row.name else '')
        entries[identity] = (Entry(identity, row.name or row.url, description, icon=glyph, icon_role=role), (owner, row))
    if editing and not rows:
        raise ValueError('no saved bookmarks to edit in the selected scope; save one with --add URL')
    menu = Menu('www:bookmarks', 'Edit bookmark' if editing else 'Bookmarks', tuple(entry for entry, _ in entries.values()))
    selection = choose(menu, mode='browse' if interactive else 'print', context=context,
                       prompt='www·bookmarks·edit' if editing else 'www·bookmarks',
                       header='Enter: edit  Esc: cancel' if editing else None,
                       list_shortcuts=False, preserve_row_styles=True)
    if editing and selection is None:
        raise ValueError('bookmark selection requires FZF; specify a saved name or URL to edit')
    return entries[selection.id][1] if selection else None


def receipt(ui, title, owner, row, transaction):
    ui.heading(title)
    ui.detail('Scope', owner)
    if row.name:
        ui.detail('Name', row.name)
    if ui.icons:
        from style_config import current
        styles = current()
        role, glyph = bookmark_icon(row.url, custom=row.icon, styles=styles)
        code = styles.sgr('icons.' + role, app='cli') if styles else '39'
        spans = [(glyph + ' ', code)] if glyph else []
        ui.detail_spans('URL', [*spans, (row.url, None)])
    else:
        ui.detail('URL', row.url)
    if transaction:
        ui.detail('Undo', 'dots files undo ' + transaction)


def edit_bookmark(catalog, args, normalize_url, *, prompt_fields, context):
    if args.edit is PICK_TARGET:
        owner, previous = select_bookmark(catalog, True, context, editing=True)
    else:
        owner, previous = catalog.find(args.edit, normalize_url)

    def field(value, current, title):
        if prompt_fields:
            from menu_input import prompt
            value = prompt(current, title, context, back=True)
            if value is None:
                raise SelectionEnded(130)
        return current if value is None else value

    url = normalize_url(field(args.url, previous.url, 'Bookmark URL (HTTPS)'))
    name = field(args.name, previous.name, 'Bookmark name (optional)')
    if name:
        checked_name(name)
    icon = checked_icon(field(args.icon, previous.icon, 'Bookmark icon (blank for automatic)'))
    row = Bookmark(url, name, icon)
    transaction = catalog.save(owner, row, previous=previous)
    return 'Bookmark updated' if transaction else 'Bookmark unchanged', owner, row, transaction


def run_edit(args, normalize_url, *, prompt_fields):
    interactive = args.edit is PICK_TARGET or prompt_fields
    context = picker_context(args, editing=True)[1] if interactive else None
    if interactive:
        from menu_pager import page_text
    try:
        catalog = Catalog(checkout(), args.scope, normalize_url, guarded=True)
        report = edit_bookmark(catalog, args, normalize_url, prompt_fields=prompt_fields, context=context)
    except SelectionEnded as end:
        return end.status
    except (SelectionEvent, EOFError, KeyboardInterrupt):
        return 130
    except (ValueError, OSError) as error:
        if not interactive:
            raise
        page_text('Edit bookmark\n' + Presentation.clean(error), title='Edit bookmark', code=2, context=context)
        return 2
    if interactive:
        output = io.StringIO()
        receipt(Presentation(output, terminal=True), *report)
        page_text(output.getvalue(), title='Edit bookmark', context=context)
    else:
        receipt(Presentation(), *report)
    return 0


def main(argv, *, open_url, normalize_url):
    words = list(argv)
    prefix = bookmark_action_index(words)
    edit_verb = words[prefix:prefix + 1] == ['edit']
    if edit_verb:
        words.pop(prefix)
    grammar = parser(edit=edit_verb)
    args = grammar.parse_args(literal_names(words, edit_verb=edit_verb))
    if args.target is not None:
        if args.edit is not PICK_TARGET:
            grammar.error('use edit with a single bookmark name or URL')
        args.edit = args.target
    editing = args.edit is not None
    saving = args.add is not None
    removing = args.remove is not None
    placement = args.inline or args.popup
    if args.url is not None and not editing:
        grammar.error('--url requires edit')
    if (args.name is not None or args.icon is not None) and not (saving or editing):
        grammar.error('--name and --icon require --add or edit')
    if editing:
        prompt_fields = args.url is None and args.name is None and args.icon is None
        if placement and not prompt_fields and args.edit is not PICK_TARGET:
            grammar.error('--inline and --popup require a picker or interactive editing')
        return run_edit(args, normalize_url, prompt_fields=prompt_fields)
    if placement and (saving or removing or args.open is not None):
        grammar.error('--inline and --popup apply only to the bookmark picker or interactive editing')
    scope = (args.scope or 'global') if saving else args.scope
    catalog = Catalog(checkout(), scope, normalize_url, guarded=saving or removing)
    if saving:
        row = Bookmark(normalize_url(args.add), checked_name(args.name) if args.name is not None else '',
                       checked_icon(args.icon or ''))
        owner = scope
        transaction = catalog.save(owner, row)
        title = 'Bookmark saved' if transaction else 'Bookmark unchanged'
    elif removing or args.open is not None:
        owner, row = catalog.find(args.remove if removing else args.open, normalize_url)
        if not removing:
            return open_url(row.url)
        transaction = catalog.write(owner, [r for r in catalog.rows[owner] if r != row], 'remove')
        title = 'Bookmark removed'
    else:
        try:
            selection = select_bookmark(catalog, *picker_context(args))
        except SelectionEnded as end:
            return end.status
        return open_url(selection[1].url) if selection else 0
    receipt(Presentation(), title, owner, row, transaction)
    return 0
