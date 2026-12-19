"""Plan linked shell entries and migrate older standalone installations."""
import os
from pathlib import Path

from managed_destination import points_to
from transactions import exists, parents_safe


ENTRIES = {
    'bash': 'bash/.bashrc', 'zsh': 'zsh/zshrc', 'fish': 'fish/config.fish',
    'nushell': 'nushell/config.nu', 'xonsh': 'xonsh/.xonshrc', 'powershell': 'powershell/profile.ps1',
}
STANDALONE = {'rc.sh', 'config.fish', 'config.nu', 'profile.ps1', 'rc.xsh'}
STARTUP_FILES = {*ENTRIES.values(), 'bash/.bash_profile', 'zsh/zshenv', 'profile',
                 *('bootstrap/' + name for name in STANDALONE)}
MUTABLE = {'fish': ('fish_variables', 'fish_plugins'), 'nushell': ('history.txt', 'history.sqlite3')}
# These files are read from the checkout, never from the user's config directory.
INTERNAL = {
    'fish': {'init.fish'},
    'nushell': {'init.nu', 'environment.nu', 'interactive.nu',
                *(f'catppuccin_{flavor}.nu' for flavor in ('frappe', 'latte', 'macchiato', 'mocha'))},
}


def bootstrap_data():
    return Path(os.environ.get('HOME') or Path.home()) / '.local/share/dots/bootstrap'


def startup_file(installation, row):
    if row['category'] != 'shell':
        return False
    source, shells = Path(row['source']), installation.root/'shells'
    return source.is_relative_to(shells) and source.relative_to(shells).as_posix() in STARTUP_FILES


def standalone_helper(installation, identity, source):
    """Keep explicit legacy copy mappings and their independent cold path usable."""
    data = bootstrap_data()
    helpers = installation.root / 'lib/dots/shell/bootstrap'
    helper = 'locate.ps1' if installation.platform == 'windows' or source.name == 'profile.ps1' else 'locate.sh'
    for name in (helper, 'checkout'):
        if name not in installation.bootstrap_outputs:
            installation.bootstrap_outputs.add(name)
            if name == 'checkout':
                installation.add('dots:shell-bootstrap:checkout', data/name, text=str(installation.root) + '\n')
            else:
                installation.add('dots:shell-bootstrap:' + name, data/name, source=helpers/name)
    if source.name == 'config.nu':
        from bootstrap_snippet import installed_nu_entry
        installation.guard(helpers/'entry.nu')
        installation.add(identity, data/'entry.nu', text=installed_nu_entry(installation.root))
    return helper


def verified_bridge(installation, identity, family, target):
    """Only an installed parent and its matching rc authorize this translation."""
    parent = target.parent
    bridge = bootstrap_data()/family
    destination = bridge/target.name
    installation.guard(parent)
    owner = installation.entries.get(str(parent), {})
    rc = installation.entries.get(str(destination), {})
    if (target.name != Path(ENTRIES[family]).name or owner.get('id') != identity or
            rc.get('id') != identity or owner.get('after') != installation.guards[str(parent)] or
            not points_to(parent, bridge) or bridge.is_symlink() or not bridge.is_dir()):
        return None
    parents_safe(destination)
    return destination


def repair_destination(installation, row, target):
    """Resolve just the two canonical rc links, never arbitrary bridge children."""
    family = row['app']
    if (family in MUTABLE and row['id'] == 'dots:' + family and row['category'] == 'shell'
            and row['strategy'] == 'link' and Path(row['source']) == installation.root/'shells'/ENTRIES[family]
            and target.parent.is_symlink()):
        destination = verified_bridge(installation, row['id'], family, target)
        if destination and not installation.entries[str(destination)].get('shell_bootstrap'):
            return destination
    return target


def copy_state(installation, identity, source, destination):
    # Copying one file from an active SQLite database could lose recent history.
    if source.name == 'history.sqlite3':
        for db in (source, destination):
            for suffix in ('-wal', '-shm', '-journal'):
                sidecar = db.with_name(db.name + suffix)
                installation.guard(sidecar)
                if installation.guards[str(sidecar)] is not None:
                    installation.item(identity, 'conflict', db, reason='close Nushell before migrating its history database')
                    return
    installation.add(identity, destination, source=source)


def config_destination(installation, identity, family, target, *, linked):
    """Never install a child through a link, especially back into the checkout."""
    legacy = installation.root/'shells'/family
    parent = target.parent
    parents_safe(parent)
    if not parent.is_symlink():
        if family == 'fish':
            # Fish reads universal variables before the rc. Preserve local versions.
            for member in MUTABLE[family]:
                original, destination = legacy/member, parent/member
                if original.is_file() and not exists(destination):
                    installation.add(identity, destination, source=original)
            themes = parent/'themes'
            if not themes.is_symlink() and (not exists(themes) or themes.is_dir()):
                for theme in sorted((legacy/'themes').glob('*.theme')):
                    if not exists(themes/theme.name):
                        installation.add(identity, themes/theme.name, link=theme)
        return target

    bridge = bootstrap_data()/family
    installation.guard(parent)
    owned = installation.entries.get(str(parent), {})
    if (points_to(parent, legacy) and owned.get('id', identity) == identity
            and target.name == Path(ENTRIES[family]).name):
        if exists(bridge) or installation.no_backup:
            reason = 'bootstrap directory is already occupied' if exists(bridge) else 'shell directory migration requires a backup'
            installation.item(identity, 'conflict', bridge, reason=reason)
            return None
        parents_safe(bridge)
        installation.guards[str(bridge)] = None
        # Copy mutable data once into the private directory. Never rewrite a
        # checkout's history, universal variables, or unrelated user assets.
        installation.guard(legacy)
        for member in sorted(legacy.iterdir()):
            if member.name == target.name or member.name in INTERNAL[family]:
                continue
            if member.name in MUTABLE[family] and not member.is_symlink() and member.is_file():
                copy_state(installation, identity, member, bridge/member.name)
            else:
                installation.add(identity, bridge/member.name, link=member, directory=member.is_dir())
    elif not verified_bridge(installation, identity, family, target):
        installation.item(identity, 'conflict', parent, reason='unrecognized shell configuration directory link')
        return None
    elif linked:
        # Earlier bridges sent shell writes back into the checkout. Detach
        # only unchanged links the installer itself put there.
        for name in MUTABLE[family]:
            source, destination = legacy/name, bridge/name
            entry = installation.entries.get(str(destination), {})
            if (entry.get('id') == identity and points_to(destination, source)
                    and not source.is_symlink() and source.is_file()):
                installation.guard(destination)
                if installation.guards[str(destination)] == entry['after']:
                    copy_state(installation, identity, source, destination)
    installation.shell_targets.update((str(parent), str(bridge/target.name)))
    return bridge/target.name


def bootstrap_entry(installation, row, source, target):
    shells = installation.root / 'shells'
    identity, family = row['id'], row['app']
    standalone = row['strategy'] == 'copy' and source.parent == shells/'bootstrap' and source.name in STANDALONE
    linked = row['strategy'] == 'link' and family in ENTRIES and source == shells/ENTRIES[family]
    if not (standalone or linked):
        return False
    if not source.is_file():
        installation.item(identity, 'conflict', source, reason='shell entry must be a regular file')
        return True
    parent = target.parent
    if family in MUTABLE:
        target = config_destination(installation, identity, family, target, linked=linked)
        if target is None:
            return True
    key = str(target)
    installation.guard(target)
    owned = installation.entries.get(key)
    if owned and owned['id'] != identity:
        installation.item(identity, 'conflict', target, reason='shell destination belongs to another resource')
        return True
    if owned and installation.no_backup and installation.guards[key] != owned['after'] and exists(target):
        installation.item(identity, 'conflict', target, reason='changed shell entry requires a backup')
        return True
    if standalone:
        helper = standalone_helper(installation, identity, source)
        installation.add(identity, target, source=source)
        if key in installation.entries:
            installation.entries[key]['shell_bootstrap'] = helper
    else:
        installation.add(identity, target, link=source)
        if owned and 'desired' in owned:
            owned.pop('shell_bootstrap', None)
    # The bridge rc must already be installed before switching its parent.
    if target.parent != parent and points_to(parent, shells/family):
        installation.add(identity, parent, link=target.parent, directory=True, managed=True)
    return True


def retire_bootstrap(installation):
    """Remove only unchanged, installer-created helpers after the last migration."""
    before, entries = installation.receipt['entries'], installation.entries
    migrated = {entry['shell_bootstrap'] for path, entry in before.items()
                if entry.get('shell_bootstrap') and path in entries and not entries[path].get('shell_bootstrap')}
    if not migrated:
        return
    remaining = {entry['shell_bootstrap'] for entry in entries.values() if entry.get('shell_bootstrap')}
    data = bootstrap_data()
    retired = {'dots:shell-bootstrap:' + name: data/name for name in ('locate.sh', 'locate.ps1')
               if name in migrated - remaining}
    if not remaining:
        retired['dots:shell-bootstrap:checkout'] = data/'checkout'
    if any(old.get('shell_bootstrap') and old['id'] == 'dots:nushell' for old in before.values()) and not any(
            row.get('shell_bootstrap') and row['id'] == 'dots:nushell' for row in entries.values()):
        retired['dots:nushell'] = data/'entry.nu'
    for identity, path in retired.items():
        key = str(path)
        entry = entries.get(key)
        if not entry or entry['id'] != identity or entry['before'] is not None or not entry.get('after'):
            continue
        installation.guard(path)
        if installation.guards[key] != entry['after']:
            installation.item(identity, 'preserved', path, reason='bootstrap helper changed after installation')
            continue
        installation.shell_targets.add(key)
        installation.operations.append(dict(path=key, delete=True))
        installation.item(identity, 'remove', path, reason='no remaining standalone shell uses this helper')
        del entries[key]


def bootstrap_retention(installation, selected):
    """Keep the entire entry usable if uninstall must preserve a customization."""
    entries = installation.entries
    retained = set()
    data = bootstrap_data()
    for path, rc in entries.items():
        helper = rc.get('shell_bootstrap')
        family = Path(path).parent
        bridge = family.parent == data and family.name in MUTABLE and Path(path).name == Path(ENTRIES[family.name]).name
        if not helper and not bridge:
            continue
        owner = rc['id']
        dependencies = ('dots:shell-bootstrap:' + helper, 'dots:shell-bootstrap:checkout') if helper else ()
        if selected is not None and owner not in selected:
            retained.update(dependencies)
            continue
        installation.guard(path)
        changed = installation.guards[path] != rc['after']
        if bridge and family.is_dir():
            installation.guard(family)
            changed |= any(str(child) not in entries for child in family.iterdir())
            for member, entry in entries.items():
                if entry['id'] == owner:
                    installation.guard(member)
                    changed |= installation.guards[member] != entry['after']
        if changed:
            retained.update((owner, *dependencies))
    return retained


def unused_helpers(entries, selected):
    users = [entry for entry in entries.values() if entry.get('shell_bootstrap')]
    if not any(entry['id'] in selected for entry in users):
        return set()
    remaining = {entry['shell_bootstrap'] for entry in users if entry['id'] not in selected}
    names = {entry['shell_bootstrap'] for entry in users} - remaining
    if not remaining:
        names.add('checkout')
    return {'dots:shell-bootstrap:' + name for name in names}


def warm_startup(installation):
    """Prepare derivable caches after publication without sourcing an rc or user code."""
    import shutil
    import subprocess
    import sys
    from platform_info import detect
    from catalog import Presentation

    root = installation.root
    cache = Path(os.environ.get('XDG_CACHE_HOME') or (
        Path(os.environ['LOCALAPPDATA'])/'cache' if installation.platform == 'windows' and os.environ.get('LOCALAPPDATA')
        else Path.home()/'.cache'))/'dots/startup'
    env = dict(os.environ, DOTS=str(root))
    for key in ('BASH_ENV', 'ENV', 'ZDOTDIR', 'DOTS_BUILD_SHELL_VERSION'):
        env.pop(key, None)
    sources = {item.get('source') for item in installation.items
               if item.get('target') in installation.shell_targets}
    for family, relative in ENTRIES.items():
        if family in ('xonsh', 'nushell') or str(root/'shells'/relative) not in sources:
            continue
        engine = shutil.which('pwsh' if family == 'powershell' else family)
        if family == 'powershell' and not engine:
            engine = shutil.which('powershell')
        if not engine:
            continue
        child = dict(env)
        def run(argv):
            return subprocess.run(argv, env=child, stdin=subprocess.DEVNULL, capture_output=True,
                                  check=True, text=True, timeout=20).stdout
        try:
            if family in ('bash', 'zsh'):
                if installation.platform == 'windows':
                    continue
                version = (['--noprofile', '--norc', '-c', 'printf %s "$BASH_VERSION"'] if family == 'bash'
                           else ['-dfc', 'print -nr -- "$ZSH_VERSION"'])
                child['DOTS_BUILD_SHELL_VERSION'] = run([engine, *version])
                target = cache/(family+'-'+installation.platform+'-'+detect()['distro'])
                run([sys.executable, '-B', root/'lib/dots/startup.py', '--shell', family, '--cache', target])
            else:
                target = cache/('environment.fish' if family == 'fish' else 'environment.ps1')
                run([sys.executable, '-B', root/'lib/dots/native_startup.py', family, target])
        except (OSError, subprocess.SubprocessError, ValueError):
            Presentation(sys.stderr).detail(family, 'Cache unavailable. Startup will retry.')
