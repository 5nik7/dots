"""Offline Termux akg catalogs shared by pkgs and direct shell completion.

akg 0.6 shares dpkg status with APT but writes its own uncompressed indexes.
No subprocesses, network requests, cache creation or native dry runs here.
"""
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit

from .common import Error, Package, clean, remaining


_PREFIX = '/data/data/com.termux/files/usr'
_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9+_.-]{0,127}')
_VERSION = re.compile(r'[A-Za-z0-9][A-Za-z0-9+._:~-]{0,255}')
_MAX_BYTES = 32 * 1024 * 1024
_REFRESH = 'Missing or invalid akg package index. Run pkgs refresh to update it.'


def _termux_prefix():
    # ZLE's special PREFIX shadows the exported path during completion.
    return os.environ.get('PREFIX') or os.environ.get('TERMUX__PREFIX') or _PREFIX


def _part_key(part):
    # dpkg compares non-digits with ~ before the end marker, then letters,
    # then punctuation. Each numeric run sorts by value, ignoring zeroes.
    key = []
    for item in re.findall(r'[0-9]+|.', part):
        if item.isdigit():
            key.extend((0, int(item)))
        else:
            key.append(-1 if item == '~' else ord(item) + (0 if item.isalpha() else 256))
    if not part or not part[-1].isdigit():
        key.extend((0, 0))  # an absent final numeric run compares as zero
    key.append(0)
    return tuple(key)


def version_key(version):
    """Comparable Debian epoch, upstream version and final revision."""
    version = version.strip()
    epoch, sep, rest = version.partition(':')
    if sep and epoch.isdigit():
        version = rest
        epoch = int(epoch)
    else:
        epoch = 0
    upstream, sep, revision = version.rpartition('-')
    return epoch, _part_key(upstream if sep else version), _part_key(revision if sep else '')


def _arch(name):
    name = name.strip().lower()
    if name in ('arm64', 'aarch64_be', 'armv8', 'armv8a'):
        return 'aarch64'
    if name in ('armv7l', 'armv8l', 'armv7', 'armhf', 'armel'):
        return 'arm'
    if name in ('amd64', 'x64'):
        return 'x86_64'
    if name in ('i386', 'i586', 'i486', 'x86'):
        return 'i686'
    return name


def _read(path, limit=_MAX_BYTES):
    remaining()
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
        raise ValueError
    with path.open('rb') as file:
        data = file.read(limit + 1)
    if len(data) > limit:
        raise ValueError
    return data.decode('utf-8').replace('\r\n', '\n')


def _label(text):
    # Prevent direction overrides, terminal escapes and record separators.
    return re.sub(r'[\u2028-\u202e\u2066-\u2069]', ' ', clean(text[:1024])) if isinstance(text, str) else ''


def _homepage(url):
    if (not isinstance(url, str) or not url or len(url) > 2048 or
            re.search(r'[\s\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\\]', url)):
        return ''
    try:
        parts = urlsplit(url)
        if parts.scheme in ('https', 'http') and parts.hostname and parts.username is None:
            return url
    except ValueError:
        pass
    return ''


def _records(text, prefix=''):
    # Only the first line of each field is used, matching akg's summaries.
    if text.count('\n\n') > 65536:
        raise ValueError
    for block in text.split('\n\n'):
        if not block.strip():
            continue
        # Most indexes start each stanza with "Package: NAME". On each
        # keystroke skip the other stanzas before splitting all their fields.
        if (prefix and block.startswith('Package: ') and not block[9:10].isspace()
                and not block.startswith(prefix, 9)):
            continue
        if len(block) > 512 * 1024:
            raise ValueError
        fields = {}
        for line in block.split('\n'):
            if not line or line[0].isspace():
                continue
            key, sep, value = line.partition(':')
            key = key.lower()
            if not sep or key in fields:
                raise ValueError
            fields[key] = value.strip()
        if not _NAME.fullmatch(fields.get('package', '')):
            raise ValueError
        if fields['package'].startswith(prefix):
            yield fields


def _package(fields, repo, summary):
    version = fields.get('version', '')
    if not _VERSION.fullmatch(version):
        raise ValueError
    row = Package(fields['package'], version, _label(fields.get('description', '')), repo=repo)
    if summary:
        return row
    row.details = {key.title(): _label(fields[key])
                   for key in ('architecture', 'section', 'depends', 'maintainer') if fields.get(key)}
    if fields.get('installed-size', '').isdigit():
        row.details['Installed size'] = fields['installed-size'][:20] + ' KiB'
    row.url = _homepage(fields.get('homepage'))
    return row


def installed(*, summary=False, prefix=''):
    """Read bare dpkg identities, including the source and hold evidence."""
    # AKG_ROOT is prepended to the dpkg path, never to repository lists.
    root = os.environ.get('AKG_ROOT', '').rstrip('/')
    status = Path(root + _termux_prefix()) / 'var/lib/dpkg/status'
    rows = []
    try:
        for fields in _records(_read(status), prefix):
            state = fields.get('status', '').split()
            if len(state) != 3:
                raise ValueError
            if state[2] != 'installed':
                continue
            row = _package(fields, 'akgur' if fields.get('akg-source') == 'akgur' else '', summary)
            row.installed, row.installed_version = True, row.version
            if state[0] == 'hold':
                row.details['Hold'] = 'yes'
            rows.append(row)
    except (OSError, ValueError) as exc:
        raise Error('Missing or invalid akg dpkg status database.') from exc
    return rows


def _akgur(path, arch, prefix, summary):
    try:
        index = json.loads(_read(path))
    except FileNotFoundError:
        return
    if (not isinstance(index, dict) or type(index.get('version')) is not int or index['version'] != 1
            or not isinstance(index.get('packages'), dict)):
        raise ValueError
    for name, entry in index['packages'].items():
        if not (name.startswith(prefix) or ('akgur/' + name).startswith(prefix)):
            continue
        if not _NAME.fullmatch(name) or not isinstance(entry, dict) or entry.get('yanked'):
            continue
        version, builds = entry.get('version'), entry.get('arch')
        if (not isinstance(version, str) or not re.fullmatch(r'[0-9][A-Za-z0-9+.:~-]{0,63}', version)
                or not isinstance(builds, dict)):
            continue
        target = next((key for key in builds if _arch(key) == arch and
                       arch in ('aarch64', 'arm', 'x86_64', 'i686')), 'all')
        build = builds.get(target)
        if not isinstance(build, dict):
            continue
        url, digest, size = build.get('url'), build.get('sha256'), build.get('size')
        # Match akg's artifact eligibility. A download URL is never a homepage.
        if (not isinstance(url, str) or len(url) >= 600 or not url.startswith('https://github.com/')
                or '/releases/download/' not in url or not _homepage(url)
                or not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest)
                or type(size) is not int or not 0 < size <= 200 * 1024 * 1024):
            continue
        row = Package('akgur/' + name, version, _label(entry.get('description')), repo='akgur')
        if not summary:
            row.url = _homepage(entry.get('homepage'))
            row.details['Architecture'] = _label(target)
            deps = entry.get('depends')
            if isinstance(deps, list):
                row.details['Depends'] = _label(', '.join(_label(d) for d in deps[:64] if isinstance(d, str)))
        yield row


def _repo(url):
    url = url.strip().rstrip('/')
    return url if url.startswith(('https://', 'http://')) else 'https://' + url


def _indexes(base, repos, arch, prefix, summary):
    directory = base / ('lists-custom' if repos else 'lists')
    sources = {_repo(r) for r in repos}
    total = 0
    for path in sorted(directory.glob('*_Packages')):
        # The sidecar describes the original compressed download, not a
        # digest of this decompressed file. Only use its second line (URI).
        try:
            meta = _read(path.with_name(path.name + '.meta'), 8192).splitlines()
        except FileNotFoundError:
            meta = []
        source = meta[1].strip().rstrip('/') if len(meta) > 1 else ''
        if sources and source not in sources:
            continue
        label = ''
        if _homepage(source):
            parts = urlsplit(source)
            label = _label(parts.path.rsplit('/', 1)[-1] or parts.hostname)
        total += path.stat().st_size
        if total > 2 * _MAX_BYTES:
            raise ValueError
        for fields in _records(_read(path), prefix):
            if _arch(fields.get('architecture', '')) in ('', 'all', arch):
                yield _package(fields, label, summary)
    if not total:
        raise Error(_REFRESH)


def available(*, repos=(), summary=False, prefix=''):
    """List cached package versions, newest first per exact source identity.

    Completion can match either a bare or qualified package prefix and
    skip the full details needed by previews and package reports.
    """
    base = Path(_termux_prefix()) / 'var/lib/akg'
    arch = _arch(os.environ.get('AKG_ARCH') or (os.uname().machine if hasattr(os, 'uname') else ''))
    try:
        # A qualified request can only match the community catalog. Avoid
        # reading all of Termux's lists just to check one source or pin.
        rows = [] if prefix.startswith('akgur/') else list(_indexes(base, repos, arch, prefix, summary))
        if not rows and not prefix:
            raise Error(_REFRESH)
        if not repos and 'AKG_NO_AKGUR' not in os.environ:
            rows.extend(_akgur(base / 'akgur/index.json', arch, prefix, summary))
    except (OSError, ValueError, RecursionError) as exc:
        raise Error(_REFRESH) from exc
    # Most names occur once. Only parse versions when a choice is needed.
    groups = {}
    for row in rows:
        groups.setdefault(row.name, []).append(row)
    rows.clear()
    for name in sorted(groups):
        group = groups[name]
        if len(group) > 1:
            group.sort(key=lambda p: version_key(p.version), reverse=True)
        rows.extend(group)
    return rows


def best(*, repos=()):
    """Select one newest candidate per name, keeping akgur/NAME distinct."""
    result = {}
    for row in available(repos=repos):
        result.setdefault(row.name, row)
    return result
