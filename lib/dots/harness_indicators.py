"""Literal marker preferences shared by the tmux compiler and Termux tab strip."""
import re

GENERIC = ''
CODEX_GENERIC = ''
SLICES = '󰝦󰪞󰪟󰪠󰪡󰪢󰪣󰪤󰪥'
SLICE_FALLBACK = {'codex': '', 'claude': '', 'pi': 'Pi'}
EDITOR_GLYPHS = {'normal': '󰰔', 'insert': '󰰅', 'visual': '󰰬',
                 'replace': '󰰠', 'command': '󰯳', 'terminal': '󰰦'}
MODES = tuple(EDITOR_GLYPHS)
OVERHANGING_ICONS = '󰄴󰘥󰣕' + SLICES + ''.join(EDITOR_GLYPHS.values())
HARNESSES = {'codex': 'Codex', 'claude': 'Claude Code', 'pi': 'Pi'}
PRESETS = {'codex': (CODEX_GENERIC, GENERIC, '', 'slice'), 'claude': (GENERIC, '', 'slice'),
           'pi': (GENERIC, '󰏿', 'Pi', 'slice')}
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


def marker_parts(harness, layers, suffix, indicators, icons, *, editor=None, todo_idle=False, named=None):
    """Return the optional slice provider and a complete, padded fallback marker.

    Only the leading identity glyph is dynamic. A literal state override or
    suffix can itself say 'slice' without triggering a usage lookup.
    """
    generic = CODEX_GENERIC if harness == 'codex' else GENERIC
    identity = icons.get('harness.' + harness, generic)
    if identity == 'slice':
        identity = SLICE_FALLBACK['pi'] if harness == 'pi' else None
    def override(name, fallback, role=None):
        text = indicators.get(name, {}).get('text')
        if text is not None:
            return text
        return icons.get('status.' + (role or name), fallback) if name != 'attention' else fallback

    if hidden(identity):
        identity = ''
    else:
        primary = 'open' if layers[0] == 'open' else 'working'
        if named is not None and harness == 'codex' and identity in (generic, None):
            identity = override('open', generic, 'open' if named else 'unnamed')
        elif indicators.get(primary, {}).get('text') is not None:
            identity = indicators[primary]['text']
        elif identity == generic:
            # The shared working dot is filled and the thread dot is hollow.
            # A custom status glyph still replaces a harness's own dot.
            default = CODEX_GENERIC if primary == 'open' else GENERIC
            glyph = icons.get('status.' + primary, default)
            if glyph != default:
                identity = glyph
        for layer in layers:
            if layer in ('thinking', 'plan', 'plan_idle', 'attention'):
                identity = override(layer, identity)

    # Replace just the identity. A hidden harness can still show a triggered
    # alert and a replacement never asks for the underlying quota slice.
    trailing = ''
    if suffix:
        mode = indicators.get(suffix, {}).get('icon_mode')
        if mode in (None, 'suffix'):
            # Older snapshots used status.question for a trailing symbol.
            role = 'question_suffix' if mode and suffix == 'question' else suffix
            trailing = override(suffix, '' if suffix == 'question' else '', role)
        elif mode == 'harness':
            text = indicators[suffix].get('text')
            if text is not None:
                identity = text
        else:
            identity = override(suffix, '󰘥' if suffix == 'question' else '')
    elif layers[0] == 'finished':
        mode = indicators.get(layers[-1], {}).get('icon_mode')
        if mode == 'check':
            identity = icons.get('status.check', '󰄴')
        elif mode == 'question':
            identity = icons.get('status.question', '󰘥')
        identity = override('attention', identity)
        if layers[-1] == 'plan_ready':
            identity = override('plan_ready', identity)
    elif editor in MODES:
        mode = indicators.get('editor', {}).get('icon_mode')
        if mode == 'modes':
            identity = icons.get('editor.' + editor, EDITOR_GLYPHS[editor])
        elif mode == 'edit':
            identity = icons.get('status.edit', '󰣕')
    elif todo_idle and indicators.get('todo_idle', {}).get('icon_mode') == 'check':
        identity = icons.get('status.check', '󰄴')
    provider = harness if identity is None else None
    identity = pad_icons(SLICE_FALLBACK[harness] if provider else identity)
    marker = identity + (marker_gap(identity) + pad_icons(trailing) if trailing else '')
    # tmux can repaint trailing spaces in the next style when focus changes.
    # A nonbreaking space keeps this cell in the same text run as the icon.
    return provider, re.sub(rf'(?<=[{OVERHANGING_ICONS}]) \Z', '\u00a0', marker)
