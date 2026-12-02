"""Category and application selectors for Config list."""
CATEGORIES = ('all','icons','colors','formatting','apps','files','profile','settings','environment')
CATEGORY_ALIASES = {'env': 'environment', 'icon': 'icons', 'color': 'colors'}

SHARED_CATEGORIES = tuple(group for group in CATEGORIES if group not in ('files', 'profile', 'environment'))


def category(value):
    value = value.casefold()
    value = CATEGORY_ALIASES.get(value, value)
    return value if value in CATEGORIES else None


def list_filters(values, app=None):
    """A leading category retains its global meaning, including files and all."""
    if values and category(values[0]) is None:
        positional, *values = values
        if app is not None and positional != app:
            raise ValueError('select one configuration application per list')
        app = positional
    return app, categories(values)


def categories(values):
    result=[]
    for raw in values:
        value = category(raw)
        if value is None:
            raise ValueError('unknown configuration category: '+raw+'; choose '+', '.join(CATEGORIES))
        if value not in result:result.append(value)
    return [] if 'all' in result else result
