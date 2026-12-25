"""Deterministic Todo labels. No storage or shell dependencies."""
import re
import unicodedata


ALIAS = re.compile(r'[a-z][a-z0-9._-]{0,63}')
_HEX = re.compile(r'[0-9a-f]+')
_LIMIT = 24
_INTRO = frozenset('add build change create fix implement improve make refactor remove rework update'.split())
_FILLER = frozenset('a an and at by for from in its of on or the to with'.split())


def reusable_alias(alias):
    """An already validated alias can double as a label if it works unprefixed."""
    return bool(alias) and not alias.endswith('.') and not _HEX.fullmatch(alias)


def validate_label(value):
    """Explicit labels must work as bare selectors in each shell."""
    if not isinstance(value, str) or not ALIAS.fullmatch(value) or value.endswith('.'):
        raise ValueError('label must start with a lowercase letter and contain 1–64 lowercase '
                         'letters, digits, dots, underscores or hyphens, with no trailing dot')
    if _HEX.fullmatch(value):
        raise ValueError('label would be read as a UUID prefix. Include a hyphen or a letter from g to z')
    return value


def _stem(title):
    folded = unicodedata.normalize('NFKD', title).casefold()
    plain = ''.join(c for c in folded if not unicodedata.combining(c))
    words = [w for w in re.findall('[a-z0-9]+', plain) if w not in _FILLER]
    if len(words) > 1 and words[0] in _INTRO:
        words = words[1:]
    if not words:
        return 'goal'
    label = words[0][:_LIMIT]
    for word in words[1:3]:
        if len(label) + 1 + len(word) > _LIMIT:
            break
        label += '-' + word
    if label[0].isdigit() or _HEX.fullmatch(label):
        label = ('goal-' + label)[:_LIMIT].rstrip('-')
    return label


def label_for(title, reserved=(), *, next_suffix=None):
    """Pick a free label. For a batch, share next_suffix while growing reserved."""
    base = _stem(title)
    if not isinstance(reserved, (set, frozenset, dict)):
        reserved = set(reserved)
    if base not in reserved:
        return base
    number = next_suffix.get(base, 2) if next_suffix is not None else 2
    while True:
        suffix = '-' + str(number)
        candidate = base[:_LIMIT - len(suffix)].rstrip('-') + suffix
        if candidate not in reserved:
            if next_suffix is not None:
                next_suffix[base] = number + 1
            return candidate
        number += 1
