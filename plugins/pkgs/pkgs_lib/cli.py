"""User interface. Exact names, picker queries, and transactions stay distinct."""
from .common import human_message
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
from . import VERSION
from .common import Error, Package, Cache, config, clean, validate_names, which, budget, phase, diagnostics, diagnostic, ROOT
from .detect import MANAGERS, default_manager, available, termux
from .backends import Backend
from .catalog import inventory, key, EvidenceCache, invalidate_evidence
from .ui import colored, render, pick, session, enrich
from .completion import COMMANDS, generated, manage, complete, preflight
from .fzf import details as fzf_details

from .grammar import DESCRIPTION, parser


def report(data, as_json, color):
    if as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                title = item.get('manager') or item.get('shell') or ''
                print(colored(title, 'title', color))
                for k, v in item.items():
                    if k not in ('manager', 'shell'):
                        print('  ' + k + ': ' + clean(v))
            else:
                print(clean(item))
    else:
        for k, v in data.items():
            print(colored(k + ': ', 'label', color) + clean(json.dumps(v) if isinstance(v, (dict, list)) else v))


def choose_manager(args, cfg):
    name = args.manager or cfg['manager']
    if name == 'auto':
        name = default_manager()
        if name == 'pacman' and not termux() and args.query:
            name = next((m for m in ('paru', 'yay') if available(m)), name)
    if name not in MANAGERS or not available(name):
        raise Error(f'Manager {name!r} is unavailable. Run pkgs managers.')
    if args.global_scope and name != 'npm':
        raise Error('--global is supported only with --manager npm.')
    if getattr(args, 'scope', None) and name != 'winget': raise Error('--scope requires --manager winget')
    if name == 'winget':
        from .scopes import make
        return make(name, getattr(args, 'scope', None))
    return Backend(name, args.global_scope)


def execute(backend, action, names, args, cfg):
    from .workflows import execute as run
    return run(backend, action, names, args, cfg)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    with diagnostics('--debug' in args or os.environ.get('PKGS_DEBUG') == '1',
                     quiet=bool(args and args[0] in ('__complete', '__session')) or
                           any(flag in args for flag in ('--raw','--json','--dry-run'))):
        return _main(args)


def _main(argv=None):
    ui = None
    report_options = None
    argv = sys.argv[1:] if argv is None else argv
    try:
        if argv and argv[0] == '__session':
            return session(*argv[1:])
        if argv and argv[0] == '__complete':
            # Zsh reserves PREFIX during completion. Restore it only in this
            # completion subprocess, before querying the active database.
            if not os.environ.get('PREFIX') and os.environ.get('TERMUX__PREFIX'):
                os.environ['PREFIX'] = os.environ['TERMUX__PREFIX']
            split = argv.index('--') if '--' in argv else len(argv)
            fuzzy = '--pick' in argv[:split]
            display_types = '--display-types' in argv[:split] and not fuzzy
            try:
                candidates = complete(argv[split+1:], config(), fuzzy, display_types=display_types)
                for row in candidates:
                    print(row[0] if fuzzy else '\t'.join(row))
            except (Error, ValueError) as e:
                # No diagnostics in completion candidate output; only interactive pickers report failures.
                if fuzzy: print('pkgs: ' + str(e), file=sys.stderr)
                else: diagnostic(str(e))
                return 1
            return 0
        # Accept completion SHELL --install as a spelling of the action.
        if 'completion' in argv:
            argv = ['install' if a == '--install' else a for a in argv]
        p = parser(argv)
        args = p.parse_intermixed_args(argv)
        if not args.command or args.command == 'help':
            p.print_help()
            return 0
        if args.command in ('list', 'managers', 'doctor'):
            from . import reports
            report_options = dict(explicit=args.color, data=args.json)
        cfg = config()
        cfg['debug'] = args.debug
        cfg['_explicit_color'] = args.color
        cfg['_manager'] = args.manager
        cfg['_quiet_progress'] = args.dry_run or args.json
        if args.raw: cfg['output'] = 'raw'
        if args.scope and args.manager != 'winget': raise Error('--scope requires --manager winget')
        if args.list_upgrades and args.command != 'upgrade': raise Error('--list requires upgrade')
        if args.output and args.command != 'export': raise Error('--output requires export')
        if args.update and args.command != 'export': raise Error('--update requires export')
        if (args.include_dependencies or args.pin_versions) and args.command != 'export':
            raise Error('inventory and pin flags require export')
        if args.directory and args.command != 'completion':
            raise Error('--directory applies only to completion management.')
        if args.color: cfg['color'] = args.color
        if args.preview: cfg['preview'] = args.preview
        command = 'uninstall' if args.command == 'remove' else args.command
        if command == 'format':
            if args.names or args.json or args.dry_run: raise Error('format accepts stdin, --manager, --raw and color options')
            from .streams import filter_stdin
            return filter_stdin(cfg)
        if command in ('export','manifest','restore'):
            from .manifests import cli
            return cli(args, cfg)
        if command == 'cleanup':
            from .cleanup import cli as cleanup
            return cleanup(args, cfg)
        if command == 'upgrade' and args.list_upgrades:
            from .outdated import cli as outdated
            return outdated(args, cfg)
        if command == 'upgrade' and not args.names and args.manager is None:
            if args.json or args.query or args.global_scope:
                raise Error('bulk upgrade does not accept --json, --query or --global; use --manager for an explicit scope')
            from .workflows import upgrade
            return upgrade(args, cfg)
        if command in ('list', 'managers', 'doctor'):
            report_options['fallback'] = cfg['color']
            ui = reports.report(**report_options)
            cfg['color'] = reports.color_mode(args.color, cfg['color'])
        if args.json and command not in ('list', 'info', 'managers', 'doctor', 'completion'):
            raise Error('--json is available for list, info, managers, doctor, and completion status.')
        if command == 'completion':
            if not 1 <= len(args.names) <= 2:
                raise Error('Usage: pkgs completion SHELL [install|update|status|uninstall]')
            if os.name == 'nt' and len(args.names) > 1 and args.names[1] != 'status':
                raise Error('Native PowerShell completion is provided by dots init powershell; standalone Bash/Zsh/Fish completion management requires POSIX')
            shell = args.names[0].lower()
            if shell not in ('bash', 'zsh', 'fish'): raise Error('Shell must be bash, zsh, or fish.')
            if len(args.names) == 1:
                print(generated(shell), end='')
            else:
                if args.json and args.names[1] != 'status': raise Error('--json is supported for completion status.')
                if args.dry_run and args.names[1] != 'status':
                    if args.names[1] not in ('install', 'update', 'uninstall'):
                        raise Error('Unknown completion action.')
                    plan = preflight(shell, args.names[1], args.directory)
                    report({'shell': shell, 'file': str(plan['dest']), 'status': 'dry-run; no files changed'}, False, cfg['color'])
                else:
                    report(manage(shell, args.names[1], args.directory), args.json, cfg['color'])
            return 0
        if command == 'managers':
            rows = [{'manager': m, 'scope': Backend(m, args.global_scope and m == 'npm').scope,
                     'catalog': 'installed Go build metadata' if m == 'go' else 'query + cached candidates' if m in ('npm', 'gem', 'paru', 'yay', 'winget') else
                                'exact-name lookup + cached candidates' if m in ('pip', 'uv-tool') else 'local repository catalog',
                     'actions': 'install, info, upgrade, list, export, restore' if m == 'go' else 'install, uninstall, info, upgrade, list, search, export, restore'} for m in MANAGERS if available(m)]
            if ui:
                reports.managers(ui, rows)
            else:
                report(rows, args.json, cfg['color'])
            return 0
        if command == 'doctor':
            try:
                with budget(45), phase('Detecting backend'):
                    detected = default_manager()
            except Error as e:
                detected = str(e)
            data = {'version': VERSION, 'environment': 'Termux' if termux() else sys.platform,
                    'default_manager': detected, 'configured_manager': cfg['manager'],
                    'python': sys.executable, 'fzf': fzf_details(),
                    'launcher': str(ROOT / 'pkgs'), 'pkgs_on_path': which('pkgs') or 'missing',
                    'command_shadowed': bool(which('pkgs') and Path(which('pkgs')).resolve() not in {(ROOT / 'pkgs').resolve(), (ROOT.parent.parent / 'bin/pkgs').resolve()}),
                    'cwd': str(Path.cwd()), 'virtual_env': os.environ.get('VIRTUAL_ENV', 'none'),
                    'completions': [] if os.name == 'nt' else [manage(s, 'status') for s in ('bash', 'zsh', 'fish')]}
            if not args.json and detected == 'apt' and termux():
                from .termux_apt import selected
                try:
                    data['termux_frontend'] = 'akg' if selected(Backend('apt'), cfg) else 'pkg' if which('pkg') else 'apt'
                except Error as error:
                    data['termux_frontend'] = str(error)
            if os.name == 'nt':
                from .winget import bridge
                try: data['winget_module'] = bridge('capabilities')['module']
                except (Error, ValueError) as error: data['winget_module'] = str(error)
                data['native_completion'] = 'dots init powershell'
            if ui:
                reports.doctor(ui, data)
            else:
                report(data, args.json, cfg['color'])
            return 0
        if command == 'cache':
            if args.names != ['clear']: raise Error('Usage: pkgs cache clear')
            directory = Path(os.environ.get('XDG_CACHE_HOME', Path.home() / '.cache')) / 'pkgs'
            for file in directory.glob('*.json'):
                # Only hashed catalog filenames belong to us.
                if len(file.stem) == 24 and all(c in '0123456789abcdef' for c in file.stem): file.unlink()
            human_message('Package inventory cache cleared.','success')
            return 0
        if command == 'search' and args.names:
            if args.query: raise Error('Use a positional query or --query, not both.')
            args.query = ' '.join(args.names)
            args.names = []
        elif args.query and args.names:
            raise Error('Use exact names or --query, not both.')
        if command in ('list', 'refresh') and args.names:
            raise Error(f'{command} does not accept package names.')
        if command == 'info' and not args.names: raise Error('Usage: pkgs info NAME ...')
        if args.query and command not in ('install', 'uninstall', 'search', 'list'):
            raise Error('--query applies to install, uninstall, search, and list.')
        preparation_started = time.monotonic()
        with budget(45), phase('Detecting backend'):
            backend = choose_manager(args, cfg)
        if backend.name == 'go' and command in ('uninstall','refresh','search'):
            raise Error('Go supports installed inventory, info, install and upgrade; no registry search or removal')
        if command == 'info':
            from .termux_apt import catalog
            akg = backend.name == 'apt' and catalog(backend, cfg)
            names = validate_names(args.names, backend.name, allow_akgur=akg)
            with budget(45), phase('Reading installed packages'):
                installed = {key(p.name, backend.name): p for p in backend.installed()}
            rows = []
            metadata_failed = False
            for n in names:
                package = installed.get(key(n, backend.name), Package(n))
                if akg and n.startswith('akgur/'):
                    origin = installed.get(n.removeprefix('akgur/'))
                    if origin and origin.repo == 'akgur':
                        package.installed, package.installed_version = True, origin.installed_version
                package, notice = enrich(package, backend, cfg)
                if notice:
                    package.details['Notice'] = notice
                    metadata_failed |= notice.startswith('Metadata unavailable:')
                rows.append(package)
            if args.json: print(json.dumps([asdict(p) for p in rows], indent=2))
            else: print('\n\n'.join(render(p, backend, cfg['color']) for p in rows))
            return 1 if metadata_failed else 0
        if command in ('upgrade', 'refresh') or (command in ('install', 'uninstall') and args.names):
            return execute(backend, command, args.names, args, cfg)
        installed_only = args.installed or command == 'uninstall'
        with budget(max(0, 45 - (time.monotonic() - preparation_started))):
            rows = inventory(backend, cfg, args.query if command != 'uninstall' else '',
                             installed_only=installed_only)
        if command == 'list':
            if args.query:
                rows = [p for p in rows if args.query.lower() in (p.name + ' ' + p.description).lower()]
            if cfg.get('external_detection'):
                EvidenceCache(backend, cfg).apply(rows)
            if args.json: print(json.dumps([asdict(p) for p in rows], indent=2))
            elif ui:
                reports.packages(ui, rows, backend, installed=args.installed)
            else:
                for item in rows:
                    markers = ('[i]' if item.installed else '   ') + ('[e]' if item.external else '   ')
                    print(colored(markers, 'good' if item.installed else 'warn', cfg['color']) + ' ' + colored(item.name, 'title', cfg['color']) + ' ' + clean(item.version) + '  ' + clean(item.description))
            return 0
        selected = pick(rows, backend, cfg, args.query, command=command, installed_only=installed_only)
        if not selected: return 0
        if command == 'search':
            metadata_failed = False
            for item in selected:
                item, notice = enrich(item, backend, cfg)
                print(render(item, backend, cfg['color'], message=notice))
                metadata_failed |= notice.startswith('Metadata unavailable:')
            return 1 if metadata_failed else 0
        return execute(backend, command, [p.name for p in selected], args, cfg)
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:
        return 0
    except (Error, OSError, ValueError, KeyError, IndexError) as e:
        error_ui = reports.report(**report_options, stream=sys.stderr) if report_options else None
        if str(e).startswith('Usage:'):
            from help_adapters import usage_message
            from plugin_presentation import color_mode
            mode = color_mode(args.color, cfg['color'])
            enabled = not (args.json or args.raw or args.dry_run) and (mode == 'always' or
                       (mode == 'auto' and sys.stderr.isatty() and os.environ.get('TERM', 'dumb') != 'dumb'
                        and not os.environ.get('NO_COLOR')))
            print('pkgs: ' + usage_message(str(e), prog='pkgs', commands=(
                'info', 'cleanup', 'completion', ('cache', 'clear')),
                stream=sys.stderr, color=enabled), file=sys.stderr)
        elif error_ui:
            error_ui.text('pkgs: ' + str(e), 'error')
        else:
            print('pkgs: ' + str(e), file=sys.stderr)
        return 1
