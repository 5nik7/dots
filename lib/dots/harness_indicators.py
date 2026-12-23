"""Literal marker preferences shared by the tmux compiler and Termux tab strip."""
import re

GENERIC = ''
CODEX_GENERIC = ''
HOLLOW = ''
SLICES = '󰝦󰪞󰪟󰪠󰪡󰪢󰪣󰪤󰪥'
SLICE_FALLBACK = {'codex': CODEX_GENERIC, 'claude': '', 'pi': 'Pi'}
EDITOR_GLYPHS = {'normal': '󰰔', 'insert': '󰰅', 'visual': '󰰬',
                 'replace': '󰰠', 'command': '󰯳', 'terminal': '󰰦'}
MODES = tuple(EDITOR_GLYPHS)
OVERHANGING_ICONS = '󰄴󰘥󰣕' + SLICES + ''.join(EDITOR_GLYPHS.values())
HARNESSES = {'codex': 'Codex', 'claude': 'Claude Code', 'pi': 'Pi'}
PRESETS = {'codex': (CODEX_GENERIC, HOLLOW, GENERIC, 'slice'),
           'claude': (GENERIC, HOLLOW, '', 'slice'),
           'pi': (GENERIC, HOLLOW, '󰏿', 'Pi', 'slice')}
FORMATS = ('none', 'a*', 'a:*', 'sa*', 'sa:*', ' *')
DIGITS = {
    'decimal': '0123456789',
    'superscript': '⁰¹²³⁴⁵⁶⁷⁸⁹',
    'subscript': '₀₁₂₃₄₅₆₇₈₉',
    'md-numeric': '󰬹󰬺󰬻󰬼󰬽󰬾󰬿󰭀󰭁󰭂',
    'md-numeric-box': '󰎡󰎤󰎧󰎪󰎭󰎱󰎳󰎶󰎹󰎼',
    'md-numeric-box-multiple': '󰼎󰼏󰼐󰼑󰼒󰼓󰼔󰼕󰼖󰼗',
    'md-numeric-box-multiple-outline': '󰎢󰎥󰎨󰎫󰎲󰎯󰎴󰎷󰎺󰎽',
    'md-numeric-box-outline': '󰎣󰎦󰎩󰎬󰎮󰎰󰎵󰎸󰎻󰎾',
    'md-numeric-circle': '󰲞󰲠󰲢󰲤󰲦󰲨󰲪󰲬󰲮󰲰',
    'md-numeric-circle-outline': '󰲟󰲡󰲣󰲥󰲧󰲩󰲫󰲭󰲯󰲱',
    'mono': '𝟶𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿',
    'sans': '𝟢𝟣𝟤𝟥𝟦𝟧𝟨𝟩𝟪𝟫',
    'sans-heavy': '𝟬𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵',
    'serif': '𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗',
    'wide': '０１２３４５６７８９',
}
WHOLE_NUMERALS = {
    'roman': '󱂈󱂉󱂊󱂋󱂌󱂍󱂎󱂏󱂐󱂑',
    'tally': '󱪼󱪽󱪾󱪿󱫀',
}
NUMERAL_STYLES = (*DIGITS, *WHOLE_NUMERALS)
MAX_AGENTS = 4096


def slice_glyph(percent):
    """Round remaining quota to eighths, reserving empty and full for exact readings."""
    if type(percent) not in (int, float) or not 0 <= percent <= 100:
        return ''
    if percent == 0 or percent == 100:
        return SLICES[0 if percent == 0 else -1]
    return SLICES[max(1, min(7, int(percent / 12.5 + .5)))]


def pad_icons(text):
    """Keep a blank cell in the same style as each overhanging Nerd Font icon."""
    return re.sub(rf'([{OVERHANGING_ICONS}])(?![ \u00a0])', r'\1 ', text)


def marker_gap(marker):
    return ' ' if marker and not marker.endswith((' ', '\u00a0')) else ''


def hidden(value):
    return isinstance(value, str) and value.lower() in ('', 'none', 'off', 'null')


def template_parts(template):
    """Each gap between literal parts represents the count, even for multiple stars."""
    if hidden(template) or not isinstance(template, str) or len(template) > 64:
        return ['', '']
    parts = ['']
    for token in re.findall(r"'\*'|.", template):
        if token == '*':
            parts.append('')
        else:
            parts[-1] += '*' if token == "'*'" else token
    if len(parts) == 1:
        if not parts[0].endswith(' '):
            parts[0] += ' '
        parts.append('')
    return [pad_icons(part) for part in parts]


def numeral_mapping(digits, *, count=False):
    """Share replacements and Nerd Font overhang padding with tmux formats."""
    if digits == 'decimal' or not isinstance(digits, str):
        return {}
    if digits in WHOLE_NUMERALS:
        return {str(i): glyph+'\u00a0' for i, glyph in enumerate(WHOLE_NUMERALS[digits], 1)}
    # Preserve the compact boxed and circled counts used in existing templates.
    padding = '\u00a0' if not count and digits.startswith(('md-numeric-box', 'md-numeric-circle')) else ''
    return {str(i): glyph+padding for i, glyph in enumerate(DIGITS.get(digits, ''))}


def numeral_text(value, digits, *, count=False):
    text = str(value)
    mapping = numeral_mapping(digits, count=count)
    if not mapping:
        return text
    if digits in WHOLE_NUMERALS:
        return mapping.get(text, text)
    return text.translate(str.maketrans(mapping))


def count_text(options, count):
    if type(count) is not int or not 1 <= count <= MAX_AGENTS or not options.get('enabled', True):
        return ''
    number = numeral_text(count, options.get('digits', 'decimal'), count=True)
    return number.join(template_parts(options.get('format', 'none')))


def working_layer(layers, indicators):
    """Explicit activity text, including an empty string, precedes animation."""
    if layers[0] == 'working':
        for layer in reversed(layers):
            text = indicators.get(layer, {}).get('text')
            if text is not None:
                return layer
    return None


def replacement_wait(indicators):
    wait = indicators.get('waiting', {})
    mode = wait.get('icon_mode')
    return mode == 'wait' or (mode == 'harness' and wait.get('text') is not None)


def activity_layers(row, indicators):
    """Share the foreground activity and verified wait styling across adapters."""
    waiting = row.get('state') == 'waiting' or (row.get('background_wait') and replacement_wait(indicators))
    layers = ['waiting' if waiting else 'working']
    if not waiting and row.get('thinking'):
        layers.append('thinking')
    if row.get('plan'):
        layers.append('plan')
    return layers


def marker_roles(layers, harness, *, focus='active'):
    """Window style precedence for the footer and offline Config samples."""
    base = layers[0]
    if base in ('attention', 'finished'):
        roles = ('window.attention',)
        if base == 'finished':
            roles += tuple('window.' + layer for layer in layers)
    else:
        roles = ('status.' + base, 'icons.status.' + base)
        if base == 'open':
            roles += ('indicators.open.' + focus,)
    return (*roles, *('indicators.' + layer for layer in layers),
            *('harness.' + harness + '.' + layer for layer in layers))


def marker_parts(harness, layers, suffix, indicators, icons, **kwargs):
    provider, head, tail = marker_segments(harness, layers, suffix, indicators, icons, **kwargs)
    return provider, head + tail


def marker_choice(harness, layers, suffix, indicators, icons, *, editor=None, todo_idle=False, named=None):
    """Select the literal identity and suffix, retaining their origins for Config.

    Only a harness preset can select a dynamic identity (None). A text override
    or a suffix can itself say 'slice' without triggering a usage lookup.
    """
    def icon(role, fallback):
        return icons.get(role, fallback), 'icons.tmux.' + role

    def override(name, fallback, role=None):
        text = indicators.get(name, {}).get('text')
        if text is not None:
            return text, 'tmux.indicators.' + name + '.text'
        key = 'status.' + (role or name)
        return icon(key, '') if name != 'attention' and key in icons else fallback

    generic = CODEX_GENERIC if harness == 'codex' else GENERIC
    identity, origin = icon('harness.' + harness, generic)
    if identity == 'slice':
        identity = SLICE_FALLBACK['pi'] if harness == 'pi' else None
    choice = identity, origin
    if hidden(identity):
        choice = '', origin
    elif not todo_idle and layers[0] not in ('finished', 'waiting'):
        primary = 'open' if layers[0] == 'open' else 'working'
        custom = working_layer(layers, indicators)
        if named is not None and harness == 'codex' and identity in (generic, None):
            choice = override('open', (generic, origin), 'open' if named else 'unnamed')
        elif custom is not None:
            choice = override(custom, choice)
        elif indicators.get(primary, {}).get('text') is not None:
            choice = override(primary, choice)
        elif identity == generic:
            # A shipped status default leaves the harness identity intact.
            default = CODEX_GENERIC if primary == 'open' else GENERIC
            candidate = icon('status.' + primary, default)
            if candidate[0] != default:
                choice = candidate
        if custom is None:
            for layer in layers:
                if layer in ('thinking', 'plan', 'plan_idle', 'attention'):
                    choice = override(layer, choice)

    # A hidden harness can still show a triggered symbol.
    trailing = '', ''
    if suffix:
        mode = indicators.get(suffix, {}).get('icon_mode')
        if mode in (None, 'suffix'):
            # Older snapshots used status.question for a trailing symbol.
            role = 'question_suffix' if mode and suffix == 'question' else suffix
            trailing = override(suffix, ('' if suffix == 'question' else '', ''), role)
        elif mode == 'harness':
            if indicators[suffix].get('text') is not None:
                choice = override(suffix, choice)
        else:
            choice = override(suffix, ('󰘥' if suffix == 'question' else '', ''))
    elif layers[0] == 'finished':
        mode = indicators.get(layers[-1], {}).get('icon_mode')
        if mode == 'check':
            choice = icon('status.check', '󰄴')
        elif mode == 'question':
            choice = icon('status.question', '󰘥')
        choice = override(layers[-1], choice)
    elif editor in MODES:
        mode = indicators.get('editor', {}).get('icon_mode')
        if mode == 'modes':
            choice = icon('editor.' + editor, EDITOR_GLYPHS[editor])
        elif mode == 'edit':
            choice = icon('status.edit', '󰣕')
    elif todo_idle and indicators.get('todo_idle', {}).get('icon_mode') == 'check':
        choice = icon('status.check', '󰄴')
    return choice, trailing


def marker_segments(harness, layers, suffix, indicators, icons, **kwargs):
    """Return a slice provider, padded identity and separately stylable wait suffix."""
    (identity, _), (trailing, _) = marker_choice(harness, layers, suffix, indicators, icons, **kwargs)
    provider = harness if identity is None else None
    identity = pad_icons(SLICE_FALLBACK[harness] if provider else identity)
    if trailing:
        identity += marker_gap(identity)
        trailing = pad_icons(trailing)
    split = suffix == 'waiting' and layers[0] == 'working' and trailing
    marker = identity + trailing
    # tmux can repaint trailing spaces in the next style when focus changes.
    # A nonbreaking space keeps this cell in the same text run as the icon.
    marker = re.sub(rf'(?<=[{OVERHANGING_ICONS}]) \Z', '\u00a0', marker)
    if split:
        return provider, identity, marker[len(identity):]
    return provider, marker, ''
