"""Foregrounds for literal values in the human Config list."""
import json
import re

from style_config import ALIASES, ANSI, current


HEX = re.compile(r'#[0-9a-fA-F]{6}\Z')
SCALAR_KINDS = {bool: 'boolean', int: 'integer', float: 'float', type(None): 'null'}
PATH_PREFIX = re.compile(r'^(?:[/\\]|[A-Za-z]:[/\\]|(?:~|\.{1,2})[/\\])')
RELATIVE_PATH = re.compile(r'^(?:[\w.-]+|\$\w+|\$\{(?:\w+|APP_CONFIG:[a-z][a-z0-9-]*)\})[/\\](?![/\\])')
JSON_STRING = r'"(?:\\.|[^"\\])*"'
JSON_TOKEN = re.compile(
    rf'(?P<key>{JSON_STRING})(?=\s*:)|(?P<string>{JSON_STRING})|'
    r'(?P<number>-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)|'
    r'(?P<boolean>true|false)|(?P<null>null)|(?P<other>\s+|.)'
)


class ListColors:
    def __init__(self, styles):
        self.styles = styles
        self.names = set(ANSI) | set(ALIASES) | set(styles.palette)
        self.codes = {}
        # The report uses the viewer's CLI colors. Swatches below use the
        # inspected profile, even when it differs from the active profile.
        cli_styles = current() or styles
        for kind, role, fallback in (('null', 'ui.muted', 'muted'),
                                     ('key', 'ui.label', 'blue'),
                                     ('reference', 'ui.accent', 'accent')):
            fields = cli_styles.style(role, {'fg': fallback}, app='cli')
            self.codes[kind] = '0;' + cli_styles.sgr_color(fields.get('fg') or fallback)
        # Dots publishes terminal white as color7. Without a theme, use the
        # same indexed orange as the Dots pickers so floats still differ from integers.
        for kind, name, fallback in (('boolean', 'color7', ANSI['white']),
                                     ('integer', 'yellow', ANSI['yellow']),
                                     ('float', 'orange', '38;5;208'),
                                     ('string', 'green', ANSI['green']),
                                     ('path', 'blue', ANSI['blue']),
                                     ('array', 'magenta', ANSI['magenta'])):
            swatch = styles.palette.get(name)
            themed = isinstance(swatch, str) and HEX.fullmatch(swatch)
            self.codes[kind] = '0;' + (styles.sgr_color(swatch) if themed else str(fallback))
        self.codes['object'] = self.codes['reference']

    def string_code(self, value):
        if (value in self.names or HEX.fullmatch(value) or
                value.startswith('palette.') and value[8:] in self.styles.native_palette):
            return '0;' + self.styles.sgr_color(value)
        if value in self.styles.native_palette:
            return '0;' + self.styles.sgr_color('palette.' + value)
        if value.startswith(('colors.', 'apps.')) and value.endswith(('.fg', '.bg')):
            from config_keys import identity_reference
            reference = identity_reference(value, public=False)
            if reference.startswith('colors.') and isinstance(self.styles.resolve('colors', reference[7:])['value'], str):
                return '0;' + self.styles.sgr_color(reference)
        if value in ('~', '.', '..') or PATH_PREFIX.match(value) or RELATIVE_PATH.match(value):
            return self.codes['path']
        return self.codes['string']

    def json_spans(self, text):
        """Tokenize validated JSON without changing whitespace, quotes or escapes."""
        parents = []
        for token in JSON_TOKEN.finditer(text):
            literal = token.group()
            kind = token.lastgroup
            if kind == 'string':
                yield literal, self.string_code(json.loads(literal))
                continue
            if kind == 'number':
                kind = 'float' if any(c in literal for c in '.eE') else 'integer'
            elif kind == 'other':
                if literal in ('[', '{'):
                    parents.append('array' if literal == '[' else 'object')
                kind = parents[-1] if parents else 'string'
                if literal in (']', '}'):
                    parents.pop()
            yield literal, self.codes[kind]

    def spans(self, value, text, item_codes=()):
        if item_codes and isinstance(value, list):
            yield '[', self.codes['array']
            for index, item in enumerate(value):
                if index:
                    yield ', ', self.codes['array']
                yield json.dumps(item, ensure_ascii=False), item_codes[index]
            yield ']', self.codes['array']
        elif isinstance(value, (list, dict)):
            yield from self.json_spans(text)
        elif isinstance(value, str):
            if value.lstrip().startswith(('[', '{')):
                try:
                    json.loads(value)
                except (ValueError, RecursionError):
                    pass
                else:
                    yield from self.json_spans(text)
                    return
            yield text, self.string_code(value)
        else:
            yield text, self.codes[SCALAR_KINDS.get(type(value), 'string')]
