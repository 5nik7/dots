"""Named data overrides. Structural profile paths always belong to the platform."""
import hashlib
import os
from pathlib import Path
import re
from files.file_platform import state_root, reparse

NAME = re.compile(r'(windows|termux|linux|wsl)@([a-z][a-z0-9_-]{0,47})\Z')
DEVICE = re.compile(r'(?:aux|con|nul|prn|com[1-9]|lpt[1-9])\Z')
FIXED_ENV = frozenset(('HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'XDG_STATE_HOME',
                       'XDG_CACHE_HOME', 'WSL_DISTRO_NAME', 'WSL_INTEROP', 'TERMUX_VERSION',
                       'TERMUX__PREFIX', 'PREFIX', 'OS'))


def split(identity):
    match = NAME.fullmatch(identity)
    if not match or DEVICE.fullmatch(match[2]):
        raise ValueError('use PLATFORM@NAME with a lowercase letter followed by up to 47 lowercase letters, digits, underscores or hyphens')
    return match.groups()


def directory(root, identity):
    platform, name = split(identity)
    return Path(root)/'profiles'/platform/'.overrides'/name


def selector(root, platform, env=None, *, state=None):
    checkout = os.path.normcase(str(Path(root).resolve()))
    key = hashlib.sha256(os.fsencode(checkout)).hexdigest()
    return (Path(state) if state is not None else state_root(env))/'profiles'/key/platform


def guard_removal(operations, guards, state):
    """Never undo creation underneath the selection, including from another checkout."""
    from files.transactions import digest
    for operation in operations:
        path = Path(operation['path'])
        if path.name != 'profile.json' or not operation.get('delete'): continue
        if path.parents[1].name != '.overrides' or path.parents[3].name != 'profiles':
            raise ValueError('unexpected override path in profile creation journal')
        owner = path.parents[2].name
        identity = owner + '@' + path.parent.name
        split(identity)
        pointer = selector(path.parents[4], owner, state=state)
        guards[str(pointer)] = digest(pointer)
        if saved(pointer, owner) == identity:
            raise ValueError('deactivate ' + identity + ' before undoing its creation')


def check_path(path, anchor):
    # Treat an override as data, even when a symlink would stay in the checkout.
    current = Path(anchor)
    for part in path.relative_to(current).parts:
        current /= part
        if current.is_symlink() or reparse(current):
            raise ValueError('profile overrides cannot traverse a link: ' + str(current))


def saved(path, platform, *, recovery=False):
    if not path.exists() and not path.is_symlink(): return None
    check_path(path, path.parents[2])
    if not path.is_file() or path.stat().st_size > 80:
        raise ValueError('expected a small regular profile selector')
    try:
        identity = path.read_text(encoding='ascii').removesuffix('\n')
        if split(identity)[0] != platform: raise ValueError()
    except ValueError:
        if recovery: return None
        raise ValueError('invalid profile selector, use dots profile deactivate to clear it') from None
    return identity


def names(root, platform=None):
    from profiles import PLATFORMS
    for owner in (platform,) if platform else PLATFORMS:
        base = Path(root)/'profiles'/owner/'.overrides'
        if not base.is_dir(): continue
        check_path(base, root)
        for child in sorted(base.iterdir()):
            identity = owner + '@' + child.name
            if child.is_symlink() or reparse(child): raise ValueError('named profile directory must not be linked')
            if (child/'profile.json').is_file():
                split(identity)
                yield identity


def definition(root, identity, data=None):
    from profiles import manifest, validate_environment, SENSITIVE
    path = directory(root, identity)/'profile.json'
    check_path(path, root)
    if data is None:
        if not path.is_file():
            raise ValueError('unknown named profile: ' + identity + ' (use dots profile deactivate to clear a stale selection)')
        data = manifest(path)
    if (not isinstance(data, dict) or type(data.get('schema')) is not int or data['schema'] != 1 or
            data.get('id') != identity or set(data) - {'schema', 'id', 'description', 'environment', 'files'}):
        raise ValueError('invalid named profile fields: ' + identity)
    description = data.get('description', '')
    if not isinstance(description, str) or len(description) > 240 or any(not c.isprintable() for c in description):
        raise ValueError('profile description must be a single line of up to 240 printable characters')
    if not isinstance(data.get('files', []), list):
        raise ValueError('named profile files must be an array of mappings')
    validate_environment(data)
    for key, value in data.get('environment', {}).items():
        if key.startswith(('PROFILE', 'DOTS')) or key in FIXED_ENV:
            raise ValueError('environment cannot redefine a profile or state path: ' + key)
        if (SENSITIVE.search(key) or any(SENSITIVE.search(n) for n in re.findall(r'\${([^}]+)\}', value))) and not re.fullmatch(r'\${[A-Z][A-Z0-9_]*\}', value):
            raise ValueError('sensitive defaults must reference an environment variable')
    return dict(data, root=str(path.parent))


def attach(root, profile, identity, env=None):
    """Read one selector and at most one manifest. Never scan named profiles."""
    platform = profile['facts']['platform']
    if identity is ...:
        path = selector(root, platform, env)
        profile['_selector'] = str(path)
        identity = saved(path, platform)
    if identity is not None:
        owner, _ = split(identity)
        if owner != platform or not any(layer['id'] == owner for layer in profile['layers']):
            raise ValueError('named profile requires its platform base: ' + owner)
        profile['override'] = identity
        profile['override_layer'] = dict(definition(root, identity), source_root=profile['layers'][-1]['root'])
    return profile


def verify_selection(profile):
    """Check the identity again after the cold compiler has captured its guards."""
    if '_selector' not in profile: return
    current = saved(Path(profile['_selector']), profile['facts']['platform'])
    if current != profile.get('override'):
        raise ValueError('profile selection changed during startup preparation')


def leaf(profile):
    return profile['layers'][-2 if 'base_current' in profile else -1]


def scoped(profile):
    """Append the sparse layer only for preference and file consumers."""
    if not profile.get('override') or 'base_current' in profile: return profile
    return dict(profile, current=profile['override'], base_current=profile['current'],
                layers=[*profile['layers'], profile['override_layer']])


def structural(profile):
    if 'base_current' not in profile: return profile
    result = dict(profile, current=profile['base_current'], layers=profile['layers'][:-1])
    del result['base_current']
    return result


def inputs(profile):
    if '_selector' in profile:
        yield Path(profile['_selector'])
    if profile.get('override'):
        base = Path(profile['override_layer']['root'])
        yield base/'profile.json'
        yield base/'config.json'
