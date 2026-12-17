"""Read-only update queries. Never execute transactions or configured recipes."""
import json
from functools import cache
from pathlib import Path
import re
import sys
import tempfile

from .common import Error, budget, clean, query, validate_names
from .detect import SYSTEM, available
from . import policies, scopes, workflows


def fetch(argv, *, allowed=(0,), env=None, cwd=None):
    result = query(argv, env=env, cwd=cwd)
    if result.returncode not in allowed or result.returncode and result.stderr.strip() and not result.stdout.strip():
        raise Error(clean(result.stderr or result.stdout)[-600:] or f'query exited {result.returncode}')
    return result.stdout


def semver(value):
    """Go module versions use SemVer, including pseudo-version prereleases."""
    if not isinstance(value, str): raise Error('invalid Go module version metadata')
    match = re.fullmatch(r'v(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?', value)
    if not match: raise Error('unrecognized Go module version: '+clean(value))
    pre = match[4]
    return (*map(int, match.group(1, 2, 3)), pre is None,
            tuple((0, int(p)) if p.isdigit() else (1, p) for p in (pre or '').split('.')))


def npm_root_label(root):
    folder = Path(root)
    return folder.parent.name+'/'+folder.name if folder.parent.name.startswith('@') else folder.name


def npm_wanted(package, value, *, global_scope, detailed, legacy_root):
    """Resolve the root's dependency edge. None requests its detailed native rows."""
    records = value if isinstance(value, list) else [value]
    fields = ('current', 'wanted', 'latest', 'location', 'dependent')
    if not records or any(not isinstance(row, dict) or
                          not all(isinstance(row.get(k), str) and row[k] for k in fields) or
                          not Path(row['location']).is_absolute() for row in records):
        raise Error('invalid npm update metadata for '+package.name)

    path = package.details.get('npm_path')
    if not isinstance(path, str) or not Path(path).is_absolute():
        raise Error('npm installed path unavailable for '+package.name)
    path = Path(path)
    current = package.installed_version or package.version
    installed = [row for row in records if Path(row['location']) == path]
    if any(row['current'] != current for row in installed):
        raise Error('npm installed version changed for '+package.name)

    root = package.details.get('npm_root')
    if detailed or any('dependedByLocation' in row for row in records):
        if all(isinstance(row.get('dependedByLocation'), str) for row in records):
            direct = [row for row in records if row['dependedByLocation'] == '' or
                      (global_scope and row['dependedByLocation'] == row['dependent'] == 'global')]
        elif detailed and all('dependedByLocation' not in row and row.get('type') in
                              ('dependencies','devDependencies','optionalDependencies','peerDependencies')
                              for row in records):
            label = legacy_root(root)
            direct = [row for row in records if row['dependent'] == label]
            if installed and not direct:
                raise Error('npm did not identify the direct dependency for '+package.name)
        else:
            raise Error('npm dependent location unavailable for '+package.name)
        if any(Path(row['location']) != path for row in direct):
            raise Error('npm installed path changed for '+package.name)
        wanted = {row['wanted'] for row in direct}
        if len(wanted) > 1:
            raise Error('conflicting npm root update metadata for '+package.name)
        return next(iter(wanted), current)

    if not installed:
        return current
    if global_scope and package.details.get('npm_spec') == '*' and isinstance(root, str) and Path(root).is_absolute():
        # For an ordinary global '*' dependency npm resolves wanted and latest
        # with the same range. A matching record at the direct installation
        # remains valid even if another dependent has the root's display name.
        label = npm_root_label(root)
        versions = {row['latest'] for row in records} | {row['wanted'] for row in installed}
        if len(versions) == 1 and any(row['dependent'] == (label or 'global') for row in installed):
            return versions.pop()
    return None


def npm_candidates(backend, packages):
    selected = {p.name: p for p in packages}
    scope = ['--global'] if backend.global_scope else []
    env = getattr(backend, 'operation_env', None)

    @cache
    def legacy_root(root):
        # Older npm long JSON identifies the parent by name only. A single
        # complete local tree can prove that name is unique for the whole batch.
        if not isinstance(root, str) or not Path(root).is_absolute() or not npm_root_label(root):
            raise Error('npm dependency root unavailable')
        label = npm_root_label(root)
        raw = fetch(['npm', 'ls', '--all', '--parseable', *scope, '--depth=Infinity', '--no-json', '--no-long', '--no-link',
                     '--include=prod', '--include=dev', '--include=optional', '--include=peer'], env=env)
        root_path = Path(root)
        paths = {Path(line) for line in raw.splitlines()}
        if root_path not in paths or not all(path.is_absolute() for path in paths):
            raise Error('npm dependency tree unavailable')
        for path in paths - {root_path}:
            try:
                linked_label = npm_root_label(path.resolve(strict=True)) if path.is_symlink() else None
            except (OSError, RuntimeError) as error:
                raise Error('npm linked dependency could not be verified') from error
            if label in (npm_root_label(path), linked_label):
                raise Error('npm cannot distinguish the root from another dependent')
        if not all(p.details.get('npm_path') and Path(p.details['npm_path']) in paths for p in packages):
            raise Error('npm dependency tree changed during lookup')
        return label

    def read(names, *, detailed=False):
        args = ['npm', 'outdated', '--json', *scope, *(['--long'] if detailed else []), '--', *names]
        data = json.loads(fetch(args, allowed=(0, 1), env=env))
        if not isinstance(data, dict) or 'error' in data:
            raise Error('npm outdated failed: '+clean(data)[:600])
        return {name: npm_wanted(selected[name], data[name], global_scope=backend.global_scope,
                                 detailed=detailed, legacy_root=legacy_root) for name in names if name in data}

    wanted = read(selected)
    ambiguous = [name for name, version in wanted.items() if version is None]
    if ambiguous:
        resolved = read(ambiguous, detailed=True)
        if len(resolved) != len(ambiguous):
            raise Error('npm update metadata changed during lookup')
        wanted.update(resolved)
    return wanted


def candidates(backend, installed, *, on_checked=None):
    """Return name/current/candidate records from a manager's native query."""
    manager = backend.name
    rows = []
    current = {p.name: p.installed_version or p.version for p in installed}
    def add(name, old, new):
        if not all(isinstance(v, str) and v for v in (name, old, new)):
            raise Error('incomplete update metadata')
        if old != new: rows.append(dict(name=name, current=old, candidate=new))
    if manager == 'apt' and getattr(backend, 'akg', False):
        from . import akg_index, termux_apt
        index = akg_index.best()
        for p in installed:
            newer = termux_apt.candidate(index, p.name, p)
            if newer and akg_index.version_key(newer.version) > akg_index.version_key(current[p.name]):
                add(newer.name, current[p.name], newer.version)
    elif manager == 'winget':
        for package in installed:
            if package.details.get('update_available'):
                add(package.name, package.installed_version, package.version)
    elif manager == 'npm':
        # Explicit names avoid querying policy-skipped aliases as registry names.
        for name, wanted in npm_candidates(backend, installed).items():
            add(name, current[name], wanted)
    elif manager == 'pip':
        data = json.loads(fetch([sys.executable,'-m','pip','list','--outdated','--format=json','--disable-pip-version-check']))
        for item in data: add(item['name'], item['version'], item['latest_version'])
    elif manager == 'go':
        latest = {}
        # Explicit module queries run outside the user's project and cannot
        # download a toolchain or edit go.mod/go.sum in the working directory.
        with tempfile.TemporaryDirectory(prefix='pkgs-go-query-') as directory:
            for checked, package in enumerate(installed, 1):
                module = package.details.get('module')
                if not module: raise Error('Go module identity unavailable for '+package.name)
                validate_names([module], 'go')
                if module not in latest:
                    data = json.loads(fetch(['go','list','-m','-json',module+'@latest'], cwd=directory,
                                            env={'GOTOOLCHAIN':'local','GOWORK':'off','GO111MODULE':'on','GOFLAGS':''}))
                    if not isinstance(data, dict) or not isinstance(data.get('Version'), str):
                        raise Error('Go update version unavailable for '+module)
                    latest[module] = data['Version']
                version = latest[module]
                if semver(version) > semver(current[package.name]): add(package.name, current[package.name], version)
                if on_checked: on_checked(checked, len(installed))
    else:
        commands = {
            'apt': ['apt','list','--upgradable'],
            'pacman': ['pacman','-Qu'], 'paru': ['paru','-Qu'], 'yay': ['yay','-Qu'],
            'dnf': [backend.bin,'-q','--cacheonly','repoquery','--upgrades','--qf','%{name}.%{arch}\t%{version}-%{release}'],
            'xbps': ['xbps-install','-un'],
            'uv-tool': ['uv','tool','list','--outdated','--color','never','--no-progress'],
            'gem': ['gem','outdated'],
        }
        text = fetch(commands[manager], env=getattr(backend,'operation_env',None),
                     allowed=(0, 1) if manager in ('pacman','paru','yay') else (0,))
        for line in text.splitlines():
            line = line.strip()
            if not line: continue
            if manager == 'apt':
                if line.startswith('Listing...'): continue
                match = re.fullmatch(r'(\S+?)/\S+\s+(\S+)\s+\S+\s+\[upgradable from: (.+)\]', line)
                if not match: raise Error('unrecognized apt update row: '+clean(line))
                add(match[1], match[3], match[2])
            elif manager in ('pacman','paru','yay'):
                match = re.fullmatch(r'(\S+)\s+(\S+)\s+->\s+(\S+)(?:\s+\[ignored\])?', line)
                if not match: raise Error('unrecognized update row: '+clean(line))
                if not line.endswith('[ignored]'): add(*match.groups())
            elif manager == 'dnf':
                name, new = line.split('\t')
                if name in current: add(name, current[name], new)
            elif manager == 'xbps':
                fields = line.split()
                if len(fields) != 6: raise Error('unrecognized XBPS dry-run row: '+clean(line))
                if fields[1] != 'update': continue
                name, _, new = fields[0].rpartition('-')
                if name in current: add(name, current[name], new)
            elif manager == 'uv-tool':
                if line.startswith('- '): continue  # Executable names, not packages.
                match = re.fullmatch(r'(\S+) v(\S+) \[latest: ([^\]]+)\]', line)
                if not match: raise Error('unrecognized uv update row: '+clean(line))
                add(*match.groups())
            elif manager == 'gem':
                match = re.fullmatch(r'(\S+) \((\S+) < (\S+)\)', line)
                if not match: raise Error('unrecognized RubyGems update row: '+clean(line))
                add(*match.groups())
    return rows


def inspect(backend, args, cfg, *, bulk=False):
    from . import termux_apt
    termux = backend.name == 'apt' and backend.termux
    akg = termux and termux_apt.catalog(backend, cfg)
    inventory = scopes.inventory(backend, owned=backend.name == 'pip' and bulk, npm_updates=backend.name == 'npm')
    names = validate_names(args.names, backend.name, allow_akgur=termux)
    selected = {policies.identity(n, backend.name) for n in names}
    identities = lambda p: {policies.identity(p.name, backend.name), p.details.get('binary', '')} | (
        {p.name.partition(':')[0]} if backend.name == 'apt' else set())
    known = set().union(*(identities(p) for p, _, _ in inventory))
    if selected - known: raise Error('Not installed in selected scope: '+', '.join(sorted(selected-known)))
    eligible, skipped = [], []
    skip = {policies.identity(n, backend.name) for n in cfg.get('policies',{}).get(backend.name,{}).get('skip',[])}
    policy = cfg.get('policies', {}).get('apt', {})
    scoped = termux and (selected or skip or policy.get('packages')
                         or akg and termux_apt.scoped((p for p, _, _ in inventory), policy))
    if scoped:
        backend.akg = False  # The planned pkg --only-upgrade reads APT's indexes.
    for package, _, reason in inventory:
        ident = policies.identity(package.name, backend.name)
        if selected and not selected.intersection(identities(package)): continue
        if termux and 'akgur/'+ident in names and package.repo != 'akgur':
            raise Error('Not installed from AKGUR: '+ident)
        if akg and package.details.get('Hold') == 'yes': reason = 'held by dpkg'
        if scoped and package.repo == 'akgur':
            reason = termux_apt.skipped_akgur(ident, selected)
        if ident in skip and not args.ignore_skip: reason = 'skipped by policy'
        if reason: skipped.append(dict(package=package.name, reason=reason))
        else: eligible.append(package)
    rows = candidates(backend, eligible) if eligible else []
    ids = {policies.identity(p.name, backend.name) for p in eligible}
    # APT list may omit the native architecture suffix from dpkg identities.
    if backend.name == 'apt': ids |= {n.partition(':')[0] for n in ids}
    rows = [r for r in rows if policies.identity(r['name'], backend.name) in ids]
    rows.sort(key=lambda p: p['name'].casefold())
    return dict(manager=backend.name, scope=scopes.scope_id(backend), packages=rows,
                skipped=skipped, error='', status='ok')


def display(group, cfg):
    from .reports import report, skipped
    ui = report(explicit=cfg.get('_explicit_color'), fallback=cfg.get('color','auto'))
    manager = group['manager']
    title = manager+' · '+group['scope']
    status = 'unavailable' if group['error'] else str(len(group['packages']))+' upgradable' if group['packages'] else 'up to date'
    if group['skipped']: status += ' · '+str(len(group['skipped']))+' skipped'
    if ui: ui.row([(manager, 'manager'), (' · '+group['scope']+' · ', 'muted'),
                   (status, 'error' if group['error'] else 'value')])
    else: print('  '+title+' · '+status)
    for row in group['packages']:
        value = row['name']+'  '+row['current']+' → '+row['candidate']
        if ui: ui.row([(row['name'],'package'),('  ','value'),(row['current']+' → '+row['candidate'],'version')],indent=4)
        else: print('    '+clean(value))
    for row in group['skipped']:
        if row['reason'].startswith('AKGUR '):
            skipped(ui, row)
    if group['error']:
        if ui: ui.row([(group['error'], 'error')], indent=4)
        else: print('    '+clean(group['error']))


def cli(args, cfg):
    if args.query: raise Error('upgrade --list does not accept --query')
    bulk = args.manager in (None, 'auto') and not args.names
    if bulk and args.global_scope: raise Error('--global requires --manager npm')
    if args.global_scope and args.manager != 'npm': raise Error('--global requires --manager npm')
    if bulk:
        with budget(45): selection = scopes.bulk(cfg)
    else:
        from .cli import choose_manager
        with budget(45): backend = choose_manager(args, cfg)
        selection = [(backend.name, scopes.scope_id(backend))]
    groups = []
    if not args.json:
        from .reports import report
        ui = report(explicit=cfg.get('_explicit_color'), fallback=cfg.get('color','auto'))
        if ui:
            if cfg.get('output') != 'raw': ui.ui.header()
            ui.heading('Upgradable packages')
        else: print('Upgradable packages')
    progress_cfg = dict(cfg, _quiet_progress=args.dry_run or args.json or cfg.get('_quiet_progress', False))
    with workflows.work_sequence('Checking package updates', len(selection), progress_cfg,
                                 unit='manager', fresh_line=not args.json) as managers:
        for index, (manager, scope) in enumerate(selection):
            with managers.step('Checking updates · '+manager, index):
                try:
                    with budget(45), workflows.progress('Checking updates · '+manager, progress_cfg):
                        if not available(manager): raise Error('manager unavailable')
                        backend = scopes.make(manager, scope)
                        group = inspect(backend, args, cfg, bulk=bulk)
                except (Error, OSError, ValueError, KeyError, TypeError) as error:
                    fallback_scope = scope or ('system' if manager in SYSTEM else 'base' if manager == 'pip' else 'tools')
                    group = dict(manager=manager, scope=fallback_scope,
                                 packages=[], skipped=[], error=clean(error)[:600], status='error')
                groups.append(group)
                if not args.json:
                    with workflows.pause(fresh_line=True): display(group, cfg)
    if args.json: print(json.dumps(dict(schema=1, groups=groups), indent=2, ensure_ascii=False))
    elif not groups: print('  No supported managers selected.')
    return int(any(g['error'] for g in groups))
