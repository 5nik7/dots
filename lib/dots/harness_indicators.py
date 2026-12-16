"""Literal marker preferences shared by the tmux compiler and Termux tab strip."""
import re

GENERIC = ''
OVERHANGING_ICONS = ''
HARNESSES = {'codex': 'Codex', 'claude': 'Claude Code', 'pi': 'Pi'}
PRESETS = {'codex': (GENERIC, ''), 'claude': (GENERIC, ''), 'pi': (GENERIC, '󰏿', 'Pi')}
MODES = ('normal', 'insert', 'visual', 'replace', 'command', 'terminal')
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
}
MAX_AGENTS = 4096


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


def count_text(options, count):
    if type(count) is not int or not 1 <= count <= MAX_AGENTS or not options.get('enabled', True):
        return ''
    digits = DIGITS.get(options.get('digits', 'decimal'), DIGITS['decimal'])
    number = str(count).translate(str.maketrans(DIGITS['decimal'], digits))
    return number.join(template_parts(options.get('format', 'none')))


def marker_text(harness, layers, suffix, indicators, icons):
    """Resolve literal text before tmux parses anything. Off hides identity only."""
    identity = icons.get('harness.' + harness, GENERIC)
    def override(name, fallback):
        text = indicators.get(name, {}).get('text')
        if text is not None:
            return text
        return icons.get('status.' + name, fallback) if name != 'attention' else fallback

    if hidden(identity):
        identity = ''
    else:
        primary = 'open' if layers[0] == 'open' else 'working'
        if identity == GENERIC:
            identity = override(primary, identity)
        elif indicators.get(primary, {}).get('text') is not None:
            identity = indicators[primary]['text']
        for layer in layers:
            if layer in ('thinking', 'plan', 'plan_idle', 'attention', 'plan_ready'):
                identity = override(layer, identity)
            elif layer == 'finished':
                identity = override('attention', identity)
    trailing = override(suffix, '' if suffix == 'question' else '') if suffix else ''
    identity = pad_icons(identity)
    marker = identity + (marker_gap(identity) + pad_icons(trailing) if trailing else '')
    # tmux can repaint trailing spaces in the next style when focus changes.
    # A nonbreaking space keeps this cell in the same text run as the icon.
    return re.sub(rf'(?<=[{OVERHANGING_ICONS}]) \Z', '\u00a0', marker)
