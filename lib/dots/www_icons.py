"""Select a configurable bookmark glyph without fetching page metadata."""
import unicodedata
from urllib.parse import urlsplit


WEB = ('www.bookmark', '󰖟')
GITHUB = ('www.github', '󰊤')
YOUTUBE = ('www.youtube', '')
REDDIT = ('www.reddit', '')
TERMUX = ('www.termux', '')
SITES = {
    'bitbucket.org': ('www.bitbucket', ''),
    'gitlab.com': ('www.gitlab', ''),
    'youtube.com': YOUTUBE,
    'youtu.be': YOUTUBE,
    'wikipedia.org': ('www.wikipedia', ''),
    'stackoverflow.com': ('www.stackoverflow', ''),
    'reddit.com': REDDIT,
    'redd.it': REDDIT,
    'termux.com': TERMUX,
    'termux.dev': TERMUX,
}


def checked_icon(value):
    """Allow visible literal text (including private-use font glyphs) or an empty reset."""
    from resources import clean
    if (not isinstance(value, str) or len(value) > 64 or clean(value) != value
            or value and not any(not c.isspace() and not unicodedata.category(c).startswith('M') for c in value)):
        raise ValueError('bookmark icon must be visible printable text of up to 64 characters, or empty for automatic')
    return value


def bookmark_icon(url, *, custom='', styles=...):
    """Return the role and effective glyph; pass one Styles instance for a list."""
    if 'github' in url.casefold():
        role, glyph = GITHUB
    else:
        host = (urlsplit(url).hostname or '').removesuffix('.')
        # Every registered site here has a two-label domain. Subdomains match
        # on DNS label boundaries, regardless of the URL path, query or port.
        domain = '.'.join(host.rsplit('.', 2)[-2:])
        role, glyph = SITES.get(domain, WEB)
    if custom:
        return role, checked_icon(custom)
    if styles is ...:
        from style_config import current
        styles = current()
    return role, styles.icon(role, glyph, app='cli') if styles is not None else glyph
