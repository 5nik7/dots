"""Termux's optional akg frontend shares APT's database, but not its indexes."""
import os
from pathlib import Path

from .common import Error, which
from .detect import default_manager
from platform_info import termux_prefix


def selected(backend, cfg):
    """Resolve lazily, after manager selection. Never invoke akg as a probe."""
    if backend.name != 'apt' or not backend.termux or os.name == 'nt' or not termux_prefix(os.environ):
        return False
    mode = cfg.get('termux_frontend', 'auto')
    if mode == 'pkg':
        return False
    if not which('akg'):
        if mode == 'akg':
            raise Error('akg is unavailable on PATH. Set pkgs.termux_frontend to auto or pkg.')
        return False
    active = default_manager()
    if active != 'apt':
        raise Error(f'Termux pkg uses {active}, but this operation selected apt.')
    prefix = Path(os.environ.get('PREFIX', ''))
    admin = prefix/'var/lib/dpkg'
    # Native akg can target another root without redirecting dpkg-query.
    if (not prefix.is_absolute() or prefix != Path(termux_prefix(os.environ)) or
            os.environ.get('AKG_ROOT', '').rstrip('/') or
            Path(os.environ.get('DPKG_ADMINDIR') or admin) != admin or os.environ.get('DPKG_ROOT', '').rstrip('/')):
        raise Error('akg requires the active Termux PREFIX and dpkg database. Check AKG_ROOT and DPKG_ROOT.')
    return True


def catalog(backend, cfg):
    backend.akg = selected(backend, cfg)
    if backend.akg and not backend.cache_key.endswith('|akg'):
        backend.cache_key += '|akg'
    return backend.akg


def prepare(backend, action, names, cfg, policy):
    """Decide scope before splitting recipes. Only unrestricted upgrade may use akg upgrade."""
    backend.akg = False
    backend.akg_state = None
    if action == 'uninstall' or 'replace' in policy.get(action, {}):
        return
    backend.akg = selected(backend, cfg)
    if not backend.akg or action == 'refresh':
        return
    from . import akg_index
    state = {p.name: p for p in akg_index.installed(summary=True)}
    backend.akg_state = state
    backend.akg_holds = any(p.details.get('Hold') == 'yes' for p in state.values())
    if action == 'install':
        if len(set(n.removeprefix('akgur/') for n in names)) != len(names):
            raise Error('Choose one source per package. Both Termux and AKGUR were selected for the same name.')
        if any(n.endswith(('.akg', '.deb')) for n in names):
            raise Error('akg treats .akg and .deb names as files. Use an exact repository package name.')
        qualified = [n for n in names if n.startswith('akgur/')]
        for name in names:
            current = state.get(name.partition(':')[0])
            if current and current.repo == 'akgur':
                raise Error(f'{name} is installed from AKGUR. Use akgur/{current.name} to keep that source.')
        check_community(backend, qualified)


def check_community(backend, names):
    """akg 0.6 can select the Termux package if a forced record disappears."""
    if not names: return
    if 'AKG_NO_AKGUR' in os.environ:
        raise Error('AKGUR is disabled by AKG_NO_AKGUR.')
    from . import akg_index
    index = {p.name: p for p in akg_index.available(prefix='akgur/', summary=True)}
    for name in names:
        if name not in index:
            raise Error(f'{name} is unavailable in the local AKGUR index. Run pkgs refresh.')
        current = backend.akg_state.get(name.removeprefix('akgur/'))
        if current and current.repo != 'akgur':
            raise Error(f'{name} conflicts with the installed Termux package. Review the source change separately.')
        pin = getattr(backend, 'pins', {}).get(name)
        if pin and (index[name].version != pin or pin.endswith(('.deb', '.akg')) or
                    current and akg_index.version_key(pin) < akg_index.version_key(current.version)):
            raise Error(f'{name}: exact AKGUR pin unavailable or would require a downgrade.')


def scoped(installed, policy):
    """The native bulk verb discards operands, including policy exclusions."""
    return bool(policy.get('upgrade', {}).get('flags')) or any(
        p.details.get('Hold') == 'yes' or ('AKG_NO_AKGUR' in os.environ and p.repo == 'akgur')
        for p in installed)


def skipped_akgur(base, explicit):
    reason = 'AKGUR package excluded from scoped pkg upgrade'
    if explicit: reason += f'. Use akg install akgur/{base}'
    return reason


def split_upgrade(backend, names, policy, *, explicit):
    state = backend.akg_state
    if state is None:
        if not which('dpkg-query'): return names, []
        state = {p.name.partition(':')[0]: p for p in backend.installed()}
    replacements = {n.removeprefix('akgur/') for n, rules in policy.get('packages', {}).items()
                    if 'replace' in rules.get('upgrade', {})}
    keep, skipped = [], []
    for name in names:
        base = name.removeprefix('akgur/').partition(':')[0]
        current = state.get(base)
        if base in replacements:
            keep.append(name)
        elif name.startswith('akgur/') and (not current or current.repo != 'akgur'):
            raise Error('Not installed from AKGUR: '+base)
        elif current and current.repo == 'akgur':
            skipped.append(dict(package=name, reason=skipped_akgur(base, explicit)))
        elif backend.akg and current and current.details.get('Hold') == 'yes':
            skipped.append(dict(package=name, reason='held by dpkg'))
        else:
            keep.append(name)
    return keep, skipped


def transaction(backend, action, names, yes, flags):
    if action == 'refresh':
        return ['akg', 'update']
    if (flags or backend.akg_holds or action == 'upgrade' and names or
            any(':' in n.partition('=')[0] or '=' in n and not n.startswith('akgur/') for n in names)):
        if any(n.startswith('akgur/') for n in names):
            raise Error('AKGUR targets cannot use APT flags, architecture suffixes or an active dpkg hold.')
        return backend.transaction(action, names, yes)
    if action not in ('install', 'upgrade'):
        raise Error('Unsupported akg transaction')
    return ['akg', action, *(['-y'] if yes else []), *names]


def candidate(index, name, installed=None):
    """Match native source priority, retaining an installed AKGUR origin."""
    base = name.partition(':')[0]
    if name.startswith('akgur/') or installed and installed.repo == 'akgur':
        return index.get(base if base.startswith('akgur/') else 'akgur/'+base)
    return index.get(base) or index.get('akgur/'+base)
