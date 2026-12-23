"""Completion data for weather settings. Never run the weather command or editor."""
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wttr.metadata import CONFIG_ACTIONS, CONFIG_OPTIONS, spellings

PREFIX = 'apps.wttr.'
ACTION_LABELS = {'list': 'List weather settings', 'get': 'Inspect a weather setting',
                 'set': 'Edit a weather setting'}
OPTIONS = {name: (choices, label) for flag, choices, label in CONFIG_OPTIONS
           for name in spellings(flag)}


def keys(native, current):
    from config_completion import branches, prefixes
    from config_keys import description
    names = [key.removeprefix(PREFIX) for key in native.keys()]
    if current.endswith(('.', '[')):
        starts = [current]
        if current.endswith('..'):
            parent = current[:-2]
            starts = [parent + '.', parent + '['] if parent else ['']
        for start in starts:
            for key, branch in branches(names, start):
                yield key, 'Branch' if branch else description(PREFIX + key)
        return
    parents = {parent for key in names for parent in prefixes(key)[:-1]}
    query = current.casefold().split()
    for key in names:
        if key not in parents and all(word in key.casefold() for word in query):
            yield key, description(PREFIX + key)


def value_token(value, json_value):
    # The native editor tries JSON before literal text. Protect strings that
    # would otherwise become numbers, booleans or null. Empty text needs a token.
    if isinstance(value, str) and value and not json_value and not value.startswith('-'):
        try:
            json.loads(value)
        except ValueError:
            return value
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def values(root, native, key, current, json_value):
    from config_completion import value_candidates
    from config_values import lookup, parts
    from wttr.configuration import constraints, UNIT_ICONS, validate
    owner = PREFIX + key
    if owner not in native.keys():
        return
    spec = constraints(owner)
    choices = spec.get('choices', ())
    if choices:
        for choice in choices:
            token = value_token(choice, json_value)
            if token.startswith(current):
                yield token, ' / '.join(UNIT_ICONS[choice]) if key == 'unit_icon' else ''
        return
    # Keep free-form settings editable, including the saved location and
    # widget template. Only read the requested native field.
    path = parts(key)
    default = lookup(validate({}), path, lookup(native.defaults, path))
    seen = set()
    for value, label in ((native.resolve(owner)['value'], 'Current value'),
                         (default, 'Default value')):
        if value is not None:
            token = value_token(value, json_value)
            if token not in seen and token.startswith(current):
                seen.add(token)
                yield token, label
    if spec.get('type') == 'color' or path[0] in ('icons', 'night_icons'):
        from config_namespace import public_key
        for value, label in value_candidates(root, public_key(owner), '' if json_value else current):
            token = value_token(value, json_value)
            if token not in seen and (not json_value or token.startswith(current)):
                yield token, label


def candidates(root, words):
    current = words[-1]
    action = 'set' if words[0] == 'set' else None
    positionals = []
    waiting = None
    literal = json_value = False
    for word in words[1:-1]:
        if waiting:
            waiting = None
        elif not literal and word == '--':
            literal = True
        elif not action and word in CONFIG_ACTIONS:
            action = CONFIG_ACTIONS[word]
        elif not literal and word.startswith('-'):
            flag, sep, _ = word.partition('=')
            if flag not in OPTIONS:
                return
            if not sep:
                waiting = OPTIONS[flag][0]
            json_value |= flag == '--json-value'
        else:
            positionals.append(word)
    flag, sep, prefix = current.partition('=')
    if not literal and sep and flag in OPTIONS and OPTIONS[flag][0]:
        waiting = OPTIONS[flag][0]
    else:
        flag, prefix = '', current
    if waiting:
        for value in waiting.split('|'):
            if value.startswith(prefix):
                yield (flag + '=' if flag else '') + value, '', 'value'
        return
    if not action:
        for name, verb in CONFIG_ACTIONS.items():
            if name.startswith(current):
                yield name, ACTION_LABELS[verb], 'option' if name.startswith('-') else 'command'
    key = action in ('get', 'set') and not positionals
    value = action == 'set' and len(positionals) == 1
    if not literal and (current.startswith('-') or (action and not key and not value)):
        for name, (_, label) in OPTIONS.items():
            if action != 'set' and name in ('--dry-run', '--json-value'):
                continue
            if name.startswith(current):
                yield name, label, 'option'
        return
    if key or value:
        from config_wttr import Native
        native = Native(root)
        rows = keys(native, current) if key else values(root, native, positionals[0], current, json_value)
        for token, label in rows:
            yield token, label, 'value'


def complete(root, words, *, display_types=False):
    if len(words) < 2:
        return
    if len(words) == 2 and words[0] == '--config':
        print('file\t\t')
    from resources import clean
    try:
        for value, label, role in candidates(root, words):
            if value and clean(value) == value:
                print('candidate', value, clean(label), *([role] if display_types else []), sep='\t')
    except (OSError, ValueError, KeyError):
        # A malformed optional TOML file must not break the shell.
        return


def preview(root, word):
    """Preview descriptions, never current settings or arbitrary filesystem paths."""
    from resources import clean
    from wttr.configuration import UNIT_ICONS, constraints
    print(clean(word))
    if word in CONFIG_ACTIONS:
        print(ACTION_LABELS[CONFIG_ACTIONS[word]])
    elif word in OPTIONS:
        print(OPTIONS[word][1])
    elif word in UNIT_ICONS:
        print(' / '.join(UNIT_ICONS[word]))
    else:
        from config_wttr import Native
        from config_keys import description
        from itertools import islice
        try:
            native = Native(root)
            if word.endswith(('.', '[')):
                for key, label in islice(keys(native, word), 40):
                    print(clean(key + ' · ' + label))
            elif PREFIX + word in native.keys():
                print(clean(description(PREFIX + word)))
                for value in constraints(PREFIX + word).get('choices', ()):
                    print(value_token(value, False), *UNIT_ICONS.get(value, ()))
        except (OSError, ValueError, KeyError):
            pass


if __name__ == '__main__':
    from profile_config import checkout
    args = sys.argv[1:]
    typed = args[:1] == ['--display-types']
    if typed:
        args = args[1:]
    if len(args) == 2 and args[0] == 'preview':
        preview(checkout(), args[1])
    elif args[:1] == ['--']:
        complete(checkout(), args[1:], display_types=typed)
    else:
        sys.exit(2)
