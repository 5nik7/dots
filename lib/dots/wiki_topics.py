"""Ephemeral topic records over canonical documentation; no persistent index."""
from collections import Counter
import re
import unicodedata
from urllib.parse import quote


def headings(text):
    counts, stack, rows = {}, [], []
    fence = None
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', line)
        if marker:
            run, tail = marker.groups()
            if fence is None:
                fence = (run[0], len(run))
            elif run[0] == fence[0] and len(run) >= fence[1] and not tail.strip():
                fence = None
            continue
        if fence:
            continue
        match = re.match(r'^ {0,3}(#{1,6})[ \t]+(.+?)\s*$', line)
        if not match:
            continue
        level = len(match[1])
        title = re.sub(r'(?:^|[ \t]+)#+$', '', match[2])
        value = re.sub(r'<[^>]+>', '', title).lower()
        value = re.sub(r'\[([^]]+)\]\([^)]*\)', r'\1', value)
        slug = ''.join(c for c in value if c in '-_ ' or unicodedata.category(c)[0] in ('L', 'N', 'M')).replace(' ', '-')
        anchor = slug
        while anchor in counts:
            counts[slug] += 1
            anchor = f'{slug}-{counts[slug]}'
        counts[anchor] = 0
        plain = re.sub(r'\[([^]]+)\]\([^)]*\)', r'\1', re.sub(r'<[^>]+>', '', title))
        plain = plain.replace('`', '').replace('**', '')
        if rows:
            rows[-1]['own_end'] = index
        while stack and stack[-1]['level'] >= level:
            stack.pop()['end'] = index
        row = dict(index=index, level=level, heading=plain, anchor=anchor,
                   end=len(lines), own_end=len(lines))
        stack.append(row)
        row['breadcrumb'] = ' / '.join(item['heading'] for item in stack)
        row['relative_breadcrumb'] = ' / '.join(item['heading'] for item in stack if item['level'] > 1)
        rows.append(row)
    return rows


def section_headings(text):
    return [row for row in headings(text) if row['level'] > 1]


def select_section(text, page, selector):
    rows = section_headings(text)
    matches = [row for row in rows if '#' + row['anchor'] == selector]
    if not matches:
        matches = [row for row in rows if row['heading'].casefold() == selector.casefold()]
    if not matches:
        raise ValueError(f'unknown wiki heading on {page}: {selector}')
    if len(matches) > 1:
        anchors = ', '.join('#' + row['anchor'] for row in matches)
        raise ValueError(f'ambiguous wiki heading on {page}: {selector}; use one of {anchors}')
    row = matches[0]
    return ''.join(text.splitlines(keepends=True)[row['index']:row['end']])


def section_candidates(text):
    rows = section_headings(text)
    counts = Counter(row['heading'].casefold() for row in rows)
    candidates = []
    for row in rows:
        title = row['heading']
        if not title or counts[title.casefold()] > 1 or title.startswith(('-', '#')) or not title.isprintable():
            value = '#' + row['anchor']
        else:
            value = title
        context = row['relative_breadcrumb'] if value != title else ''
        description = ''.join(c if c.isprintable() else ' ' for c in context)
        candidates.append((value, description))
    return candidates


def snapshot(root):
    from wiki import Reader, manifest
    from wiki_commands import markdown
    reader = Reader(root)
    spec = manifest(reader)
    pages, records = {}, []
    for page in spec['pages']:
        text = (reader.read(page['source']).decode() if page.get('source') else markdown(reader))
        pages[page['id']] = text
        lines = text.splitlines(keepends=True)
        rows = headings(text)
        # A page record covers its introduction, not every descendant's body.
        intro_end = next((h['index'] for h in rows if h['level'] > 1), len(lines))
        base = dict(page=page['id'], title=page['title'], section=page['section'])
        url = spec['web_url'].rstrip('/') + '/' + quote(page['id'], safe='-_')
        records.append(dict(base, heading='', breadcrumb=page['title'], anchor='', line=1,
                            url=url, content=''.join(lines[:intro_end])))
        for heading in rows:
            if heading['level'] == 1:
                continue
            # Matching only a section's own text avoids parent/child duplicate hits.
            records.append(dict(base, **{k: heading[k] for k in ('heading', 'breadcrumb', 'relative_breadcrumb', 'anchor')},
                                line=heading['index'] + 1, url=url + '#' + quote(heading['anchor'], safe='-_'),
                                content=''.join(lines[heading['index']:heading['end']]),
                                match_content=''.join(lines[heading['index']:heading['own_end']])))
    return pages, records


def search(records, query):
    terms = query.casefold().split()
    if not terms:
        raise ValueError('topic query must contain text')
    phrase = ' '.join(terms)
    ranked = []
    for order, row in enumerate(records):
        title = row['title'].casefold()
        heading = row['breadcrumb'].casefold()
        body = row.get('match_content', row['content'])
        haystack = title + '\n' + heading + '\n' + body.casefold()
        if not all(term in haystack for term in terms):
            continue
        rank = (0 if phrase in title or phrase in heading else
                1 if all(term in title + ' ' + heading for term in terms) else 2)
        excerpt = next((line.strip() for line in body.splitlines()
                        if line.strip() and not line.lstrip().startswith(('#', '```', '~~~'))
                        and any(term in line.casefold() for term in terms)), row['heading'] or row['title'])
        item = {k: row[k] for k in ('page', 'title', 'section', 'heading', 'breadcrumb', 'anchor', 'line', 'url')}
        item['text'] = excerpt[:240] + ('…' if len(excerpt) > 240 else '')
        ranked.append((rank, order, item))
    return [item for _, _, item in sorted(ranked, key=lambda value: value[:2])]


def section_text(row):
    return '# ' + row['title'] + '\n\n' + row['breadcrumb'] + '\n\n' + row['content'].rstrip() + '\n'
