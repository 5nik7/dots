"""Complete www using static route headers and the read-only bookmark inventory."""
import os
import sys

from command_metadata import read
from completion_records import candidate_record, requested
from profile_config import checkout


def option_rows(root, route):
    options = read(root / 'bin' / route)['option']
    return {word: description for long, short, _, description in options
            for word in (long, short) if word}


def saved(root, scope, include_names, *, prefix='', literal=False, bookmark_icons=None):
    from www_bookmarks import candidates, option_shaped_name

    result = {}
    try:
        for name, url, owner, icon in candidates(root, scope, include_icons=True):
            values = [(url, f'{name} ({owner})' if name else owner)]
            if include_names and name and (prefix or literal or not option_shaped_name(name)):
                values.append((name, f'{url} ({owner})'))
            for value, label in values:
                value = prefix + value
                result.setdefault(value, []).append(label)
                if bookmark_icons is not None:
                    previous = bookmark_icons.setdefault(value, (url, icon))
                    if previous != (url, icon):
                        # Only display an override shared by every scoped match.
                        bookmark_icons[value] = (url if previous[0] == url else '',
                                                 icon if previous[1] == icon else '')
    except (OSError, ValueError):
        return []
    return [(value, ', '.join(labels), 'value') for value, labels in result.items()]


BOOKMARK_ACTIONS = {
    '-a': 'add', '--add': 'add', '--save': 'add', '-o': 'open', '--open': 'open',
    '-r': 'remove', '--remove': 'remove', '-e': 'edit', '--edit': 'edit', '--pick': 'pick',
}
DISPLAY = ('--inline', '--popup')
SCOPES = ('--profile', '--global')
HELP = ('-h', '--help')
FIELDS = ('--name', '--url', '--icon')


def glyph_choices(query, prefix):
    from config_completion import glyph_candidates
    from resources import clean
    try:
        return [(prefix + glyph, clean(label), 'glyph') for glyph, label in glyph_candidates(query)
                if isinstance(glyph, str) and len(glyph) == 1 and clean(glyph) == glyph]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def bookmark_choices(root, before, current, bookmark_icons):
    from www_bookmarks import bookmark_action_index, option_shaped_name
    index = bookmark_action_index(before)
    verb = before[index:index+1] == ['edit']
    route = 'dots-www-bookmarks-edit' if verb else 'dots-www-bookmarks'
    action = 'edit' if verb else None
    pending = scope = display = None
    fields = set()
    target = literal = False

    def available(flag):
        if flag in BOOKMARK_ACTIONS:
            choice = BOOKMARK_ACTIONS[flag]
            return (action is None and (not display or choice in ('edit', 'pick'))
                    and (not fields or choice == 'edit' or choice == 'add' and '--url' not in fields))
        if flag in SCOPES:
            return scope is None
        if flag in DISPLAY:
            return display is None and action in (None, 'pick', 'edit') and not (target and fields)
        if flag in FIELDS:
            return (flag not in fields and not (target and display)
                    and (action in (None, 'edit') or action == 'add' and flag != '--url'))
        return flag in HELP

    arguments = before[:index] + before[index+1:] if verb else before
    for word in arguments:
        if pending == 'edit' and option_shaped_name(word):
            pending = None   # The edit flag accepts an optional target.
        if pending:
            if option_shaped_name(word):
                return []
            if pending == 'edit':
                target = True
            pending = None
            continue
        if not literal and action == 'edit' and word == '--':
            literal = True
            continue
        flag, equal, _ = word.partition('=')
        if not literal and flag.startswith('-') and available(flag):
            if equal and (flag in SCOPES or flag in DISPLAY or flag in HELP or flag == '--pick'):
                return []
            if flag in BOOKMARK_ACTIONS:
                action = BOOKMARK_ACTIONS[flag]
                target = action == 'edit' and bool(equal)
                pending = action if action != 'pick' and not equal else None
            elif flag in SCOPES:
                scope = flag[2:]
            elif flag in DISPLAY:
                display = flag
            elif flag in FIELDS:
                fields.add(flag)
                pending = None if equal else flag
            else:
                return []   # Completed help exits.
        elif action == 'edit' and not target and (literal or not option_shaped_name(word)):
            target = True
        else:
            return []

    if pending == '--icon':
        return glyph_choices(current, '')
    if pending and pending != 'edit':
        if pending in ('open', 'remove'):
            return saved(root, scope, True, bookmark_icons=bookmark_icons)
        return []
    if not literal and '=' in current and option_shaped_name(current):
        flag, _, query = current.partition('=')
        if not available(flag):
            return []
        if flag == '--icon':
            return glyph_choices(query, flag + '=')
        if BOOKMARK_ACTIONS.get(flag) in ('open', 'remove', 'edit'):
            return saved(root, scope, True, prefix=flag+'=', bookmark_icons=bookmark_icons)
        return []
    choices = []
    if not literal:
        if index == len(before) and not current.startswith('-'):
            summary = read(root / 'bin/dots-www-bookmarks-edit')['summary']
            choices.append(('edit', summary, 'command'))
        choices.extend((flag, label, 'option') for flag, label in option_rows(root, route).items() if available(flag))
    if action == 'edit' and not target and not (display and fields):
        choices.extend(saved(root, scope, True, literal=literal, bookmark_icons=bookmark_icons))
    return choices


def records(root, words, *, display_types=False, bookmark_icons=None):
    current = words[-1] if words else ''
    before = list(words[:-1])
    if before[:1] == ['bookmarks']:
        choices = bookmark_choices(root, before[1:], current, bookmark_icons)
    elif before in (['-o'], ['--open'], ['--'], ['-o', '--'], ['--open', '--']):
        choices = saved(root, None, False, bookmark_icons=bookmark_icons) if not current.startswith('-') else []
    elif before:
        choices = []
    elif current.startswith('--open='):
        choices = saved(root, None, False, prefix='--open=', bookmark_icons=bookmark_icons)
    elif current.startswith('-'):
        choices = [(flag, label, 'option') for flag, label in option_rows(root, 'dots-www').items()]
    else:
        choices = [('bookmarks', 'Manage saved bookmarks', 'command'), (':', 'Search Google', 'option')]
        if not current:
            choices.extend((flag, label, 'option') for flag, label in option_rows(root, 'dots-www').items())
        if 'https://'.startswith(current) or current.startswith('https://'):
            choices.extend(saved(root, None, False, bookmark_icons=bookmark_icons))
    return [candidate_record(value, label, 'value' if role == 'glyph' else role, display_types=display_types)
            for value, label, role in choices if (role == 'glyph' or value.startswith(current))
            and not any(ord(c) < 32 or 127 <= ord(c) < 160 for c in value + label)]


def complete(root, words, *, display_types=False):
    bookmark_icons = {} if display_types and os.environ.get('_DOTS_FZF_BOOKMARK_ICONS') == '1' else None
    rows = records(root, words, display_types=display_types, bookmark_icons=bookmark_icons)
    if bookmark_icons and rows:
        from resources import clean
        from style_config import current
        from www_icons import bookmark_icon
        styles = current()
    for record in rows:
        if bookmark_icons and record[1] in bookmark_icons and record[3] == 'value':
            url, icon = bookmark_icons[record[1]]
            _, glyph = bookmark_icon(url, custom=icon, styles=styles)
            if glyph and clean(glyph) == glyph:
                record += (glyph,)
        print('\t'.join(record))


if __name__ == '__main__':
    complete(checkout(), sys.argv[1:], display_types=requested())
