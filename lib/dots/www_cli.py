#!/usr/bin/env python3
"""Resolve literal web addresses, searches and local Git remotes for the native browser."""
import ipaddress
import os
import re
import shutil
import subprocess
import sys
from urllib.parse import urlencode, urlsplit

from git_remote import parse_remote
from platform_info import detect
from utility_runtime import ToolExit

HOME_PAGE = 'https://google.com'
SEARCH_FLAGS = (':', '-q', '--query', '-s', '--search', '-g', '--google')
SCHEME = re.compile(r'^[a-zA-Z][a-zA-Z0-9.+-]*:')
LABEL = re.compile(r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\Z')
WSL_OPEN = (
    "$ErrorActionPreference = 'Stop'; "
    "[Console]::InputEncoding = New-Object Text.UTF8Encoding($false); "
    "Start-Process -FilePath ([Console]::In.ReadToEnd())"
)


def _authority(value):
    return re.split(r'[/#?]', value, maxsplit=1)[0]


def _looks_like_url(value):
    value = value.lstrip()
    scheme = SCHEME.match(value)
    if scheme and (not value[scheme.end():].startswith(' ') or
                   scheme.group().lower() in ('http:', 'https:', 'ftp:', 'file:', 'ssh:')):
        return True
    if value.lower().startswith(('//', 'www.')) or re.match(r'^\[[a-fA-F0-9:]*:', value):
        return True
    authority = _authority(value)
    return bool(re.match(r'^[^\s./]+\.[^\s/]+$', authority))


def normalize_url(value):
    """Require an HTTPS address or an unambiguous bare hostname, without userinfo."""
    if (not value or any(c.isspace() or not c.isprintable() for c in value)
            or '\\' in value or value.startswith('//')):
        raise ValueError('expected an HTTPS web address')
    bare = not value.lower().startswith('https://')
    if bare:
        authority = _authority(value)
        if SCHEME.match(value) and not re.fullmatch(r'[^/:]+\.[^/:]+:[0-9]+', authority):
            raise ValueError('only HTTPS web addresses can be opened')
        if '.' not in authority and not authority.startswith('['):
            raise ValueError('expected an HTTPS web address or a dotted hostname')
        value = 'https://' + value
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        if not host or '@' in parsed.netloc or parsed.netloc.endswith(':'):
            raise ValueError
        # Accessing port validates its range as well as its spelling.
        _ = parsed.port
        if parsed.netloc.startswith('['):
            if not re.fullmatch(r'\[[^\]]+\](?::[0-9]+)?', parsed.netloc):
                raise ValueError
            ipaddress.IPv6Address(host)
        else:
            labels = host.removesuffix('.').encode('idna').decode('ascii').split('.')
            if len('.'.join(labels)) > 253 or not all(LABEL.fullmatch(label) for label in labels):
                raise ValueError
            if bare and len(labels) < 2:
                raise ValueError
    except (ValueError, UnicodeError):
        raise ValueError('expected a valid HTTPS host and port without credentials') from None
    return 'https://' + value[len('https://'):]


def remote_url(address):
    """Strip clone credentials and SSH transport details before browser launch."""
    if (not address or any(not c.isprintable() for c in address)
            or re.match(r'^[A-Za-z]:[/\\]', address)):
        raise ValueError('Git remote has no supported HTTPS web address')
    fields = parse_remote(address, {})
    url = fields['https_url'].rstrip('/').removesuffix('.git')
    if not url:
        raise ValueError('Git remote requires an HTTPS or SSH web address')
    return normalize_url(url)


def repository_url():
    """Read only local Git configuration in the caller's working directory."""
    git = shutil.which('git')
    if not git:
        return HOME_PAGE
    env = dict(os.environ, GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0')
    for key in ('GIT_DIR', 'GIT_COMMON_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE'):
        env.pop(key, None)

    def read(*arguments, required=True):
        result = subprocess.run([git, *arguments], env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if result.returncode:
            if required:
                raise ToolExit(1, 'could not read the local Git remote')
            return ''
        return os.fsdecode(result.stdout).rstrip('\r\n')

    if not read('rev-parse', '--git-dir', required=False):
        return HOME_PAGE
    names = read('remote').splitlines()
    if not names:
        return HOME_PAGE
    if 'origin' in names:
        name = 'origin'
    else:
        branch = read('symbolic-ref', '--quiet', '--short', 'HEAD', required=False)
        tracking = read('config', '--get', 'branch.' + branch + '.remote', required=False) if branch else ''
        name = tracking if tracking in names else sorted(names)[0]
    return remote_url(read('remote', 'get-url', '--', name))


def search_url(words):
    query = ' '.join(words)
    return 'https://www.google.com/search?' + urlencode({'q': query}) if query else HOME_PAGE


def browser_url(arguments):
    if not arguments:
        return repository_url()
    words = list(arguments)
    flag, equal, attached = words[0].partition('=')
    mode = ''
    if flag in SEARCH_FLAGS or flag in ('-o', '--open'):
        mode = 'open' if flag in ('-o', '--open') else 'search'
        words = ([attached] if equal else []) + words[1:]
    elif words[0].startswith('-') and words[0] != '--':
        raise ValueError('unknown option (use -- before literal text)')
    literal = bool(words and words[0] == '--')
    if literal:
        words = words[1:]
    if not literal and any(word.partition('=')[0] in (*SEARCH_FLAGS[1:], '-o', '--open') for word in words):
        raise ValueError('choose one open or search mode (use -- before literal text)')
    if mode == 'open':
        if len(words) != 1:
            raise ValueError('--open requires exactly one URL')
        return normalize_url(words[0])
    if mode == 'search':
        return search_url(words)
    if not words:
        return repository_url()
    value = ' '.join(words)
    if _looks_like_url(value):
        return normalize_url(value)
    return search_url(words)


def open_url(url):
    url = normalize_url(url)
    platform = detect()['platform']
    if platform == 'windows':
        start = getattr(os, 'startfile', None)
        if start is None:
            raise ToolExit(1, 'the Windows default browser opener is unavailable')
        try:
            start(url)
        except (NotImplementedError, OSError):
            raise ToolExit(1, 'Windows could not open the default browser') from None
        return 0
    if platform == 'wsl':
        executable = shutil.which('powershell.exe') or shutil.which('pwsh.exe')
        if not executable:
            raise ToolExit(1, 'WSL requires Windows PowerShell interop to open a browser')
        command = [executable, '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', WSL_OPEN]
        stdin = url.encode('utf-8')
    else:
        provider = 'termux-open-url' if platform == 'termux' else 'xdg-open'
        executable = shutil.which(provider)
        if not executable:
            raise ToolExit(1, provider + ' is unavailable')
        command, stdin = [executable, url], None
    try:
        result = subprocess.run(command, input=stdin, stdin=subprocess.DEVNULL if stdin is None else None,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        raise ToolExit(1, 'could not start the browser opener') from None
    if result.returncode:
        raise ToolExit(1, 'browser opener failed (exit ' + str(result.returncode) + ')')
    return 0


def show_help():
    from help_adapters import HelpArgumentParser
    parser = HelpArgumentParser(prog='www', usage='www [URL | TEXT... | --open URL | --search [TEXT...] | bookmarks [OPTIONS]]',
        description='Open a secure URL or search Google. With no arguments, open the local Git remote or Google.')
    parser.add_argument('-o', '--open', metavar='URL', help='open an HTTPS URL or dotted hostname')
    parser.add_argument('-s', '--search', '-q', '--query', '-g', '--google', metavar='TEXT', nargs='*',
                        help='search Google for literal text (the : shortcut also searches)')
    parser.add_argument('bookmarks', nargs='?', help='save, edit, remove, open or pick a bookmark')
    parser.print_help()


def main(argv=None):
    words = list(sys.argv[1:] if argv is None else argv)
    try:
        if words[:1] == ['bookmarks']:
            from www_bookmarks import main as bookmarks
            return bookmarks(words[1:], open_url=open_url, normalize_url=normalize_url)
        flags = words[:words.index('--')] if '--' in words else words
        if any(flag in ('-h', '--help') for flag in flags):
            show_help()
            return 0
        return open_url(browser_url(words))
    except (ToolExit, ValueError, OSError) as error:
        from files.catalog import Presentation
        ui = Presentation(sys.stderr)
        if ui.human:
            ui.heading('WWW')
            ui.detail('Error', str(error), '91')
        else:
            ui.emit('www: ' + ui.clean(error))
        return error.code if isinstance(error, ToolExit) else (2 if isinstance(error, ValueError) else 1)
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
