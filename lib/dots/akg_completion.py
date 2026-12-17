"""Offline completion of Termux akg 0.6, including aliases absent from its help."""
from pathlib import Path
import sys

from completion_records import candidate_record, requested
from platform_info import detect

# The upstream parser lives in lev73748/akg's src/main.rs. Completion never
# probes it. The first spelling is the canonical command or option.
COMMANDS = {
    'update upd': 'Refresh repository and akgur indexes',
    'install i add': 'Install packages, archives or URLs',
    'reinstall rei': 'Reinstall packages',
    'upgrade up upg full-upgrade': 'Refresh indexes and upgrade all packages',
    'uninstall remove rm un del': 'Remove packages and unused dependencies',
    'purge': 'Remove packages, configuration and unused dependencies',
    'autoremove': 'Remove unused dependencies',
    'fix-broken fix repair': 'Repair interrupted installations',
    'search se': 'Search package names and descriptions',
    'show sh info inf': 'Show package details',
    'files f': 'List files belonging to installed packages',
    'list list-all': 'List available packages',
    'list-installed list-i': 'List installed packages',
    'pack': 'Build a .akg archive from a directory with Akg.toml',
    'clean': 'Delete cached package archives',
    'bench': 'Benchmark mirrors and choose a default',
    'add-repo addrepo': 'Add repositories from links or a file',
    'repo-choice repo-choise choose-repo': 'Choose a default repository',
    'help': 'Show help',
}
INSTALL = ('install', 'reinstall')
CHANGES = (*INSTALL, 'upgrade')
REMOVE = ('uninstall', 'purge')
TRANSACTIONS = (*CHANGES, *REMOVE, 'autoremove', 'fix-broken')
CATALOG = (*CHANGES, 'search', 'show', 'list', 'update', 'fix-broken')
PACKAGE_COMMANDS = (*INSTALL, *REMOVE, 'files', 'show', 'search')
OPTIONS = {
    '--help -h': ('Show help', None),
    '--version -V': ('Print version', None),
    '--yes -y': ('Assume yes', (*TRANSACTIONS, 'bench', 'add-repo', 'repo-choice')),
    '--jobs -j': ('Set parallel downloads', CHANGES),
    '--file -f': ('Install a .deb or .akg path or URL', INSTALL),
    '--repo -r': ('Use a repository URL or archive link', CATALOG),
    '--suite': ('Select a repository suite', CATALOG),
    '--comp --component': ('Select a repository component', CATALOG),
    '--no-verify': ('Skip repository signature verification', CATALOG),
    '--skip-hash': ('Skip akgur hash verification after confirmation', CHANGES),
    '--download-only': ('Download archives without installing', CHANGES),
    '--dry-run': ('Display the package plan', TRANSACTIONS),
    '--no-scripts': ('Skip maintainer scripts', TRANSACTIONS),
    '--no-triggers': ('Skip triggers', CHANGES),
    '--force-overwrite': ('Allow overwriting files of other packages', CHANGES),
    '--output -o': ('Write the archive to a file', ('pack',)),
}
VALUE_OPTIONS = ('--jobs', '--file', '--repo', '--suite', '--comp', '--output')
FLAGS = {flag: names.split()[0] for names in OPTIONS for flag in names.split()}
ACTIONS = {name: names.split()[0] for names in COMMANDS for name in names.split()}


def context(words):
    command, pending = '', ''
    used, options, repos = set(), set(), []
    for word in words:
        if pending:
            if pending == '--repo':
                repos.append(word)
            pending = ''
        elif word.startswith('-'):
            flag, equal, value = word.partition('=')
            option = FLAGS.get(flag)
            if not option or option in ('--help', '--version'):
                return None
            options.add(option)
            if option in VALUE_OPTIONS:
                if not equal:
                    pending = option
                elif option == '--repo':
                    repos.append(value)
        elif not command:
            command = ACTIONS.get(word)
            if not command or command == 'help':
                return None
        else:
            used.add(word.partition('=')[0])
    return command, pending, used, options, [r for r in repos if not r.endswith(('.deb', '.akg'))]


def packages(command, repos, prefix, *, summary=True):
    """Read only already downloaded metadata. A missing catalog still allows removal."""
    plugin = Path(__file__).resolve().parents[2] / 'plugins/pkgs'
    if not (plugin / 'pkgs_lib/akg_index.py').is_file():
        return
    sys.path.insert(0, str(plugin))
    try:
        from pkgs_lib import akg_index
        from pkgs_lib.common import Error
    finally:
        sys.path.pop(0)
    name_prefix = prefix.partition('=')[0]
    try:
        installed = {p.name: p for p in akg_index.installed(
            summary=summary, prefix=name_prefix.removeprefix('akgur/'))}
    except Error:
        installed = {}
    if command in (*REMOVE, 'files'):
        for name, pkg in sorted(installed.items()):
            if name.startswith(prefix):
                yield name, pkg, pkg.version, 'installed'
        return
    try:
        available = akg_index.available(repos=repos, summary=summary, prefix=name_prefix)
    except Error:
        return
    if command == 'search':
        # A bare search term can match both catalogs. Prefer the repository
        # description when a name exists in both.
        available.sort(key=lambda pkg: pkg.name.startswith('akgur/'))
    pinned = '=' in prefix and command in INSTALL
    seen = set()
    for pkg in available:
        name = pkg.name.removeprefix('akgur/')
        akgur = name != pkg.name
        value = name if command == 'search' else pkg.name
        if pinned:
            value += '=' + pkg.version
        if command in INSTALL and value.endswith(('.deb', '.akg')):
            continue  # akg parses these as local paths, even with akgur/.
        if value in seen or not value.startswith(prefix):
            continue
        local = installed.get(name)
        if command == 'reinstall' and not local:
            continue
        version = local.version if local and (local.repo == 'akgur') == akgur else ''
        seen.add(value)
        yield value, pkg, version, 'akgur' if akgur else 'termux'


def clean(text):
    return ' '.join(''.join(c if c.isprintable() else ' ' for c in text).split())


def complete(words, *, display_types=False, groups=False):
    if not words or detect()['platform'] != 'termux':
        return
    state = context(words[:-1])
    if state is None:
        return
    command, pending, used, options, repos = state
    current, lead = words[-1], ''
    if not pending and current.startswith('--') and '=' in current:
        flag, _, current = current.partition('=')
        pending = FLAGS.get(flag)
        if pending not in VALUE_OPTIONS:
            return
        lead = flag + '='

    def emit(value, description, role='value', group=''):
        if not value.startswith(current) or not value.isprintable():
            return
        row = candidate_record(lead + value, description, role, display_types=display_types)
        if groups and group:
            row += (group,)
        print('\t'.join(row))

    def archives():
        from native_completion import path_candidates
        for path in path_candidates('file', '', current):
            value = path['value']
            if value.endswith(('/', '.deb', '.akg')) and not value.startswith('-'):
                emit(value, path['description'], group='archive')

    if pending:
        if pending == '--file':
            archives()
        elif pending == '--output' and command == 'pack':
            print('file\t' + lead + '\t')
        elif pending == '--jobs':
            for count in ('1', '2', '4', '8'):
                emit(count, 'Parallel downloads')
        elif pending == '--suite':
            emit('stable', 'Default repository suite')
        elif pending == '--comp':
            emit('main', 'Default repository component')
        return
    if not current or current.startswith('-'):
        for spellings, (description, commands) in OPTIONS.items():
            canonical = spellings.split()[0]
            if commands and (command and command not in commands or canonical == '--output' and command != 'pack'):
                continue
            if canonical in options and canonical not in ('--file', '--repo'):
                continue
            for option in spellings.split():
                emit(option, description, 'option')
        if current:
            return
    if not command:
        for spellings, description in COMMANDS.items():
            action, *aliases = spellings.split()
            if '--file' in options and action not in INSTALL:
                continue
            if repos and action in ('add-repo', 'repo-choice'):
                continue
            emit(action, description, 'command')
            for alias in aliases:
                emit(alias, f'{action} · {description}', 'command')
    elif command == 'pack' and not used:
        print('directory\t\t')
    elif command == 'add-repo':
        print('file\t\t')
    elif command in PACKAGE_COMMANDS:
        if command in INSTALL and current and not current.startswith('akgur/') and '=' not in current:
            archives()
            if '/' in current:
                return
        for value, pkg, installed, group in packages(command, repos, current):
            if value.partition('=')[0] in used:
                continue
            description = clean(pkg.description) or clean(pkg.version)
            emit(value, ('[i] ' if installed else '') + description, group=group)


def preview(value, words):
    state = context(words)
    if not state or detect()['platform'] != 'termux':
        return
    command, pending, _, _, repos = state
    if pending or command not in PACKAGE_COMMANDS or value.startswith('-'):
        return
    for candidate, pkg, installed, _ in packages(command, repos, value, summary=False):
        if candidate != value:
            continue
        print(clean(pkg.name), clean(pkg.version))
        print('Source     ', clean(pkg.repo) or 'Termux')
        print('Installed  ', clean(installed) or 'No')
        for field in ('Architecture', 'Section', 'Installed size', 'Depends'):
            if pkg.details.get(field):
                print(field.ljust(11), clean(pkg.details[field]))
        if pkg.description:
            print('\n' + clean(pkg.description))
        break


if __name__ == '__main__':
    if sys.argv[1] == 'preview':
        preview(sys.argv[2], sys.argv[3:])
    else:
        complete(sys.argv[2:], display_types=requested(), groups=sys.argv[1] == 'groups')
