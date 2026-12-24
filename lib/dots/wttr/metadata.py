"""One static option vocabulary for help, parser and completion. No providers."""
DETAIL_ICONS = dict(sunrise_icon='', sunset_icon='󰖚', humidity_icon='', precip_icon='', location_icon='')
FIELDS = ('location', 'attribution', 'condition', 'code', 'icon', 'temperature', 'unit', 'feels_like',
          'humidity', 'wind', 'wind_unit', 'wind_direction', 'precipitation', 'precipitation_unit',
          'sunrise', 'sunset', 'daylight', 'age', 'stale', 'stale_marker',
          'wind_icon', 'sunrise_icon', 'sunset_icon', 'humidity_icon', 'precip_icon', 'location_icon')
OPTIONS = [
    ('--location', 'LOCATION', 'Override configured location or automatic city'),
    ('--current', None, 'Show current conditions only'),
    ('--days', '1|2|3', 'Number of forecast days (default: 3)'),
    ('--hourly', None, 'Include three-hourly forecast rows'),
    ('--units', 'us|metric', 'Temperature, wind and precipitation units'),
    ('--language', 'CODE', 'Weather description language (default: en)'),
    ('--widget', None, 'Print a compact cached widget; refresh in background'),
    ('--format', 'TEMPLATE', 'Widget template with fields and style directives'),
    ('--get', 'FIELD', 'Print one field; also: wttr get FIELD'),
    ('--fields', None, 'List available template and scalar fields'),
    ('--json', None, 'Print the original wttr.in j1 object'),
    ('--daylight', None, 'Print day, night or unknown; refresh in background'),
    ('--refresh', None, 'Refresh now, overriding freshness and cooldown'),
    ('--cached', None, 'Read only; never spawn, locate, lock or write'),
    ('--allow-stale', None, 'Allow marked weather up to max_stale age'),
    ('--config', 'PATH', 'Use a TOML file, or open Config when first and followed by an action or nothing'),
    ('--timeout', 'SECONDS', 'Total refresh deadline (1–60 seconds)'),
    ('--color', 'auto|always|never', 'Human and widget output colors'),
    ('--icons', 'auto|always|never', 'Weather icons (widget auto uses icons)'),
    ('--verbose', None, 'Show cache provenance and age in human output'),
    ('--help', None, 'Show usage without querying providers'),
    ('--version', None, 'Print version'),
]
SHORT_FLAGS = {
    '--help': '-h', '--version': '-V', '--verbose': '-v', '--format': '-f',
    '--json': '-j', '--fields': '-F', '--get': '-g', '--location': '-l',
    '--current': '-c', '--days': '-d', '--hourly': '-H', '--units': '-u',
    '--language': '-L', '--widget': '-w', '--refresh': '-r', '--config': '-C',
    '--timeout': '-t',
}

BROWSE_OPTIONS = [row for row in OPTIONS if row[0] in {
    '--location', '--days', '--units', '--language', '--config', '--timeout',
    '--color', '--icons', '--verbose', '--help',
}] + [('--query', 'TEXT', 'Initial browser search'),
      ('--client', 'CLIENT', 'Exact initiating tmux client')]


def spellings(flag):
    return (SHORT_FLAGS[flag], flag) if flag in SHORT_FLAGS else (flag,)


CONFIG_ACTIONS = {'list': 'list', 'ls': 'list', '--list': 'list', 'get': 'get', 'set': 'set'}
CONFIG_OPTIONS = [
    ('--json', None, 'Print structured weather configuration data'),
    ('--json-value', None, 'Parse the supplied value as JSON'),
    ('--dry-run', None, 'Preview the edit without saving'),
    *[row for row in OPTIONS if row[0] in ('--color', '--icons', '--help')],
]


def config_route(words):
    """Disambiguate the leading settings alias from --config PATH."""
    if not words:
        return False
    if words[0] != '--config':
        return words[0] in ('config', 'set')
    return (len(words) == 1 or words[1] in CONFIG_ACTIONS or
            words[1].partition('=')[0] in {s for flag, _, _ in CONFIG_OPTIONS for s in spellings(flag)})


SHELLS = ('bash', 'zsh', 'fish', 'powershell')
STOCK_FLAG_DESCRIPTIONS = {
    'm': 'Metric (SI) units',
    'u': 'US customary units',
    'M': 'Wind speed in meters per second',
    '0': 'Current weather only',
    '1': 'Current weather and today forecast',
    '2': 'Current weather, today and tomorrow forecasts',
    'A': 'Ignore User-Agent and force ANSI terminal output',
    'd': 'Restrict output to standard console font glyphs',
    'F': 'Hide the Follow line',
    'n': 'Narrow view with only day and night',
    'q': 'Quiet: hide the Weather report heading',
    'Q': 'Superquiet: hide heading and city name',
    'T': 'Disable terminal sequences and colors',
}
STOCK_FLAGS = ''.join(STOCK_FLAG_DESCRIPTIONS)
STOCK_ROUTES = (':help', ':bash.function', ':translation')
STOCK_DESCRIPTIONS = {**STOCK_FLAG_DESCRIPTIONS,
    'format=': 'Upstream format preset or percent template',
    'moon': 'Current Moon phase',
    'moon@': 'Moon phase for YYYY-MM-DD',
    ':help': 'Show upstream usage',
    ':bash.function': 'Show the recommended Bash function',
    ':translation': 'Show translation and contributor information',
}
STOCK_WORDS = tuple(STOCK_DESCRIPTIONS)
COMPLETION_OPTIONS = [('--all', None, 'Generate/install all shells'),
                      ('--install', None, 'Install with backup and a Dots transaction'),
                      ('--dir', 'DIRECTORY', 'Override destination directory for one shell')]
