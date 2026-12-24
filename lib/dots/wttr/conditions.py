"""Shared weather artwork and public descriptions for settings and completion."""
import re

from resources import clean
from wttr.metadata import DETAIL_ICONS

DETAILS = {
    'unknown': 'unknown condition',
    'location': 'weather location',
    'sunrise': 'sunrise time',
    'sunset': 'sunset time',
    'humidity': 'relative humidity',
    'precip': 'precipitation',
    'wind': 'wind direction (example)',
}
MAPS = ('icons', 'night_icons', 'icon_colors', 'night_icon_colors')


def artwork(cfg, group, key):
    """Resolve a preview from the same active pairs as the report, without weather data."""
    from wttr.styling import DETAIL_COLORS, condition, detail_color
    if key not in DETAIL_COLORS:
        return condition(key, cfg, night=group.startswith('night_'))
    if key == 'wind':
        glyph = '↘'  # Example downwind arrow for a northwesterly wind.
    elif key in cfg['icons']:
        glyph = cfg['icons'][key]
    else:
        from style_config import icon
        glyph = icon('weather.' + key, DETAIL_ICONS[key + '_icon'])
    return glyph, detail_color(key, cfg)


# The checkout documents codes on single-line glyph assignments. Only accept
# a comment after a closed TOML string, since a glyph can itself contain '#'.
_SECTION = re.compile(r'\[\s*(icons|night_icons)\s*\]\s*(?:#.*)?')
_ENTRY = re.compile(
    r'''(["']?)([0-9]{3})\1\s*=\s*(?:"(?:\\.|[^"\\])*"|'[^']*')\s*#\s*(.+)'''
)


class ConditionLabels:
    def __init__(self, native):
        self.day = {}
        self.night = {}
        group = None
        for line in native.defaults_text.split('\n'):
            line = line.strip()
            if line.startswith('['):
                header = _SECTION.fullmatch(line)
                group = header[1] if header else None
            elif group and (entry := _ENTRY.fullmatch(line)):
                code, label = entry[2], clean(entry[3])
                if code in native.defaults[group] and label:
                    target = self.night if group == 'night_icons' else self.day
                    target[code] = label

    def get(self, group, code):
        if code in DETAILS:
            return DETAILS[code]
        if group.startswith('night_') and code in self.night:
            return self.night[code]
        return self.day.get(code, 'condition ' + code)
