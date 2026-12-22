"""Parse Zsh's on-disk representation without evaluating or rewriting commands."""
from collections import Counter
from dataclasses import dataclass, field
import re
import unicodedata


LABELS = {
    'duplicate': 'Exact duplicate',
    'trailing': 'Trailing whitespace',
    'blank': 'Blank or controls only',
    'escape': 'Escape character',
    'invisible': 'Invisible character',
    'symbol': 'Symbols only',
    'control': 'Embedded control',
    'punctuation': 'Unusual punctuation',
    'paste': 'Possible pasted escape',
    'glyph': 'Standalone Unicode',
}
MANUAL = {'control', 'punctuation', 'paste', 'glyph'}
HEADER = re.compile(rb': [0-9]+:-?[0-9]+;')
BOUNDARY = re.compile(rb'(?<!\\)\n')
META = re.compile(rb'\x83(.)', re.DOTALL)
PADDING = re.compile(rb'\\ +\Z')
CONTROLS = re.compile(r'[\x00-\x08\x0b-\x1f\x7f-\x9f]')
PUNCTUATION = re.compile(r'[\u2010-\u2015\u2018-\u201f\u2212\uff01-\uff5e]')


@dataclass(frozen=True, repr=False)
class Entry:
    raw: bytes
    text: str


def _unmeta(match):
    value = match[1][0] ^ 0x20
    if not 0x83 <= value <= 0xa2:
        raise ValueError('Invalid Zsh escape pair')
    return bytes((value,))


def _parse(raw):
    body = raw[:-1].replace(b'\\\n', b'\n')
    if PADDING.search(body):
        body = body[:-1]
    if body.startswith(b':'):
        header = HEADER.match(body)
        if not header:
            raise ValueError('Unrecognized history header')
        body = body[header.end():]
    elif body.startswith(b'\\:'):
        body = body[1:]
    if b'\0' in body or body.endswith(b'\x83'):
        raise ValueError('Damaged Zsh record')
    return Entry(raw, META.sub(_unmeta, body).decode('utf-8'))


def _reason(text):
    if re.fullmatch(r'[\x00-\x20\x7f]*', text):
        return 'blank'
    if '\x1b' in text:
        return 'escape'
    if not text.isascii() and any(unicodedata.category(c) == 'Cf' or
                                  (ord(c) > 127 and c.isspace()) for c in text):
        return 'invisible'
    if all(c in ' \t' or unicodedata.category(c)[0] in 'PS' or
           unicodedata.category(c) == 'Co' for c in text):
        return 'symbol'
    if CONTROLS.search(text):
        return 'control'
    if '^[[' in text or re.search(r'\[20[01]~', text):
        return 'paste'
    if PUNCTUATION.search(text):
        return 'punctuation'
    if not text.isascii() and all(not c.isascii() or c.isspace() for c in text):
        return 'glyph'
    return None


@dataclass
class Analysis:
    entries: list = field(repr=False)
    reasons: dict
    selected: set

    def render(self, selected):
        if not set(selected) <= self.reasons.keys():
            raise ValueError('Invalid history selection')
        return b''.join(e.raw for n, e in enumerate(self.entries, 1) if n not in selected)

    def summary(self):
        count = len(self.entries)
        return dict(schema=1, entries=count, selected=len(self.selected),
                    remaining=count-len(self.selected), candidates=len(self.reasons),
                    multiline=sum('\n' in e.text for e in self.entries),
                    unicode=sum(not e.text.isascii() for e in self.entries),
                    reasons=dict(Counter(self.reasons.values())))


def analyze(data, ignore_trailing_whitespace=False):
    entries = []
    offset = 0
    for boundary in BOUNDARY.finditer(data):
        try:
            entries.append(_parse(data[offset:boundary.end()]))
        except ValueError:
            raise ValueError(f'Cannot safely decode Zsh history record {len(entries)+1}') from None
        offset = boundary.end()
    if offset != len(data):
        raise ValueError(f'Incomplete Zsh history record {len(entries)+1}')
    reasons, selected = {}, set()
    exact, trimmed = set(), set()
    for index in range(len(entries), 0, -1):
        text = entries[index-1].text
        reason = 'duplicate' if text in exact else _reason(text)
        exact.add(text)
        if ignore_trailing_whitespace and '\n' not in text:
            key = text.rstrip(' \t')
            if key and not key.endswith('\\'):
                if key in trimmed and reason != 'duplicate':
                    reason = 'trailing'
                trimmed.add(key)
        if reason:
            reasons[index] = reason
            if reason not in MANUAL:
                selected.add(index)
    return Analysis(entries, reasons, selected)
