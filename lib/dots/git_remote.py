"""Parse local Git remote addresses for display and HTTPS browser links."""
import os
import re
from urllib.parse import quote_from_bytes


def parse_remote(url, aliases):
    """Remove credentials and helper payloads before projecting any public field."""
    url = re.split(r'[?#]', url, maxsplit=1)[0]
    safe, protocol, path, host, https = url, 'local', url, '', ''
    uri = re.match(r'^([a-zA-Z][a-zA-Z0-9+.-]*)://([^/]*)(?:/(.*))?$', url, re.S)
    helper = re.match(r'^([a-zA-Z][a-zA-Z0-9+.-]*)::', url)
    scp = re.match(r'^(?:[^/@:]+@)?(\[[\da-fA-F:.]+\]|[^/:@]+):([^:].*)$', url, re.S)
    valid_authority = False
    authority_pattern = r'(?:[a-zA-Z0-9._-]+|\[[0-9a-fA-F:.]+\])(?::[0-9]+)?'
    if uri:
        protocol = uri[1].lower()
        authority = uri[2].rsplit('@', 1)[-1]
        valid_authority = re.fullmatch(authority_pattern, authority) is not None
        path = uri[3] or ''
        safe = f'{protocol}://{authority}/{path}'
        host = authority.partition(']')[0] + ']' if authority.startswith('[') else authority.partition(':')[0]
    elif helper:
        safe, protocol, path = helper[0], helper[1].lower(), ''
    elif scp and not (os.name == 'nt' and os.path.splitdrive(url)[0]):
        host, path, protocol = scp[1], scp[2], 'ssh'
        valid_authority = re.fullmatch(authority_pattern, host) is not None
        safe = f'{host}:{path}'
    host = aliases.get(host.lower(), host.lower()).lower()
    path = path.lstrip('/').rstrip('/')
    if valid_authority and host and path and not any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        if protocol == 'https':
            https = safe
        elif protocol == 'ssh' and re.fullmatch(r'[\w.-]+|\[[\da-fA-F:.]+\]', host, re.ASCII):
            chunks = re.split(r'(%[\da-fA-F]{2})', path) if uri else [path]
            encoded = ''.join(chunk if i % 2 else quote_from_bytes(os.fsencode(chunk), safe="/!$&'()*+,;=:@")
                              for i, chunk in enumerate(chunks))
            https = f'https://{host}/{encoded}'
    owner, _, repo = path.rpartition('/')
    return dict(protocol=protocol, host=host, owner=owner, repo=repo.removesuffix('.git'), url=safe, https_url=https)
