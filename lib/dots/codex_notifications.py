"""Data-only alert types, native settings and backwards-compatible key names."""
import codex_toast
import codex_vibration

TYPES = ('regular', 'finished', 'plan_ready')
FOREGROUNDS = {'finished': 'bright_green', 'plan_ready': 'yellow'}
GROUPS = {'toast': codex_toast, 'vibrate': codex_vibration}
LEGACY_KEYS = tuple(key for schema in GROUPS.values() for key in schema.KEYS)
KEYS = tuple('apps.codex.alerts.' + kind + '.' + group + '.' + field
             for kind in TYPES for group, schema in GROUPS.items() for field in schema.FIELDS)


def canonical(key):
    for group in GROUPS:
        prefix='apps.codex.'+group
        if key==prefix or key.startswith(prefix+'.'):
            return key.replace('apps.codex.', 'apps.codex.alerts.regular.', 1)
    return key


def split(key):
    key = canonical(key)
    if key not in KEYS:
        raise ValueError('unknown Codex alert configuration key: ' + key)
    return tuple(key.split('.')[3:])


def options(termux, kind='regular'):
    if kind not in TYPES:
        raise ValueError('unknown Codex alert type')
    source = termux if kind == 'regular' else termux.get(kind, {})
    if not isinstance(source, dict):
        raise ValueError('invalid ' + kind + ' notification settings')
    source = dict(source)
    if kind in FOREGROUNDS:
        source.setdefault('toast_foreground', FOREGROUNDS[kind])
    if kind == 'plan_ready':
        # Overlay only the validated toast and vibration fields. Private
        # delivery policy (enabled, focus, etc.) belongs to the root table.
        source = {**options(termux, 'finished'), **source}
    result = dict(termux)
    for schema in GROUPS.values():
        result.update({schema.FIELDS[key]: value for key, value in schema.values(source).items()})
    return result


def values(termux):
    alerts = {}
    for kind in TYPES:
        settings = options(termux, kind)
        alerts[kind] = {group: schema.values(settings) for group, schema in GROUPS.items()}
    # Existing JSON paths retain their values; there is only one native store.
    return dict(alerts['regular'], alerts=alerts)


def constraints(key):
    try:
        kind, group, field = split(key)
    except ValueError:
        return {}
    result = GROUPS[group].constraints('apps.codex.' + group + '.' + field)
    if kind in FOREGROUNDS and group == 'toast' and field == 'fg':
        result = dict(result, default=FOREGROUNDS[kind])
    elif kind == 'plan_ready':
        result.pop('default', None)
        result['inherits'] = f'codex.alerts.finished.{group}.{field}'
        result['syntax'] = ' · '.join(filter(None, (result.get('syntax'), 'Reset inherits ' + result['inherits'])))
    return result
