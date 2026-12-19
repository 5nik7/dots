"""Reviewed binary fallback for shell tools with published release digests."""
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import platform
import re
import tarfile
import urllib.parse
import urllib.request
import zipfile


# Only native targets with predictable archives. Android is not GNU/Linux.
RELEASES = {
    'starship': ('starship/starship', 'starship-{target}'),
    'zoxide': ('ajeetdsouza/zoxide', 'zoxide-{version}-{target}'),
    'yazi': ('sxyazi/yazi', 'yazi-{target}'),
    'bat': ('sharkdp/bat', 'bat-v{version}-{target}'),
    'fd': ('sharkdp/fd', 'fd-v{version}-{target}'),
    'rg': ('BurntSushi/ripgrep', 'ripgrep-{version}-{target}'),
    'fzf': ('junegunn/fzf', 'fzf-{version}-{os}_{cpu}'),
    'atuin': ('atuinsh/atuin', 'atuin-{target}'),
    'mise': ('jdx/mise', 'mise-v{version}-{os}-{cpu}'),
    'tv': ('alexpasmantier/television', 'tv-{version}-{target}'),
    'eza': ('eza-community/eza', 'eza_{target}'),
    'direnv': ('direnv/direnv', 'direnv.{os}-{cpu}'),
}
MAX_SIZE = 96 * 1024 * 1024


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        location = urllib.parse.urlsplit(newurl)
        if location.scheme != 'https' or location.netloc not in (
                'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com'):
            raise ValueError('untrusted release redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit):
    with urllib.request.build_opener(ReleaseRedirect).open(url, timeout=12) as response:
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError('oversized release response')
        return body


def candidate(tool, system):
    arch = {'amd64': 'x86_64', 'x86_64': 'x86_64', 'arm64': 'aarch64', 'aarch64': 'aarch64'}.get(platform.machine().lower())
    if not arch or system not in ('linux', 'wsl', 'windows') or tool not in RELEASES:
        return None
    repo, pattern = RELEASES[tool]
    data = json.loads(fetch('https://api.github.com/repos/'+repo+'/releases/latest', 2*1024*1024))
    tag = data.get('tag_name', '')
    if not re.fullmatch(r'v?\d+(?:\.\d+){1,3}', tag):
        return None
    windows = system == 'windows'
    targets = ['pc-windows-msvc'] if windows else ['unknown-linux-musl', 'unknown-linux-gnu']
    for target in targets:
        name = pattern.format(target=arch+'-'+target, version=tag.lstrip('v'),
                              os='windows' if windows else 'linux', cpu='amd64' if arch == 'x86_64' else 'arm64')
        extensions = (['.exe'] if windows else ['']) if tool == 'direnv' else ['.zip', '.tar.gz']
        for asset in data.get('assets', []):
            filename = asset['name']
            if filename not in [name+ext for ext in extensions]:
                continue
            url = 'https://github.com/'+repo+'/releases/download/'+tag+'/'+filename
            digest = asset.get('digest') or ''
            if (asset.get('browser_download_url') == url and 0 < asset['size'] <= MAX_SIZE
                    and re.fullmatch('sha256:[0-9a-f]{64}', digest)):
                return dict(tool=tool, url=url, sha256=digest[7:], size=asset['size'],
                            executable=tool+('.exe' if windows else ''))
    return None


def stage(asset, directory):
    raw = fetch(asset['url'], asset['size'])
    if len(raw) != asset['size'] or hashlib.sha256(raw).hexdigest() != asset['sha256']:
        raise ValueError('upstream size or checksum mismatch for '+asset['tool'])
    name = asset['executable']
    # Read one regular member as bytes. Never extract archive paths or metadata.
    if asset['url'].endswith('.zip'):
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = [f for f in archive.infolist() if PurePosixPath(f.filename).name == name]
            if len(members) != 1 or members[0].file_size > MAX_SIZE or (members[0].external_attr >> 28) not in (0, 8):
                raise ValueError('invalid executable in release archive')
            raw = archive.read(members[0])
    elif asset['url'].endswith('.tar.gz'):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as compressed:
            raw = compressed.read(MAX_SIZE + 1)
        if len(raw) > MAX_SIZE:
            raise ValueError('oversized release archive')
        with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as archive:
            members = []
            for index, member in enumerate(archive):
                if index >= 4096:
                    raise ValueError('too many release archive members')
                if PurePosixPath(member.name).name == name:
                    members.append(member)
            if len(members) != 1 or not members[0].isreg() or members[0].size > MAX_SIZE:
                raise ValueError('invalid executable in release archive')
            raw = archive.extractfile(members[0]).read(MAX_SIZE+1)
    if not raw or len(raw) > MAX_SIZE:
        raise ValueError('invalid executable size')
    path = Path(directory)/name
    with path.open('xb') as output:
        output.write(raw)
    path.chmod(0o755)
    return path
