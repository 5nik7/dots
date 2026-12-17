"""Shared package plans and sequential execution, separate from file rollback."""
from .common import human_message
from dataclasses import dataclass, field
from contextlib import contextmanager, nullcontext
import os
import shlex
import sys
from .common import Error, Cache, budget, validate_names
from .catalog import invalidate_evidence
from .detect import SYSTEM, available
from . import policies, scopes, streams, termux_apt


# Invoking these commands (or accepting an install selection) authorizes execution.
UNATTENDED_ACTIONS = frozenset(('install', 'upgrade', 'refresh'))


@dataclass
class Plan:
    backend: object
    action: str
    names: list = field(default_factory=list)
    commands: list = field(default_factory=list)
    skipped: list = field(default_factory=list)
    error: str = ''
    steps: list = field(default_factory=list)
    failed: list = field(default_factory=list)
    completed: list = field(default_factory=list)

    def document(self):
        return dict(manager=self.backend.name, scope=self.backend.scope, action=self.action,
                    packages=self.names, commands=self.commands, skipped=self.skipped, error=self.error)


def _progress(label, cfg, fresh_line):
    if cfg.get('_quiet_progress') or cfg.get('output') == 'raw': return nullcontext()
    try:
        from . import reports  # establishes the shared renderer import path
        from progress import configure
        from .presentation import styles, progress as package_progress
        configure(True)
        colors=styles()
        meter = package_progress(label, colors, fresh_line=fresh_line)
        meter.show_tenths = cfg.get('_upgrade_tenths', False)
        return meter
    except (ImportError, OSError): return nullcontext()


@contextmanager
def progress(label, cfg, *, fresh_line=False):
    with _progress(label, cfg, fresh_line) as meter:
        if meter is not None: meter.update(label)
        yield meter


class _QuietSequence:
    def step(self, label, index=None): return nullcontext()
    def cancel(self): pass


@contextmanager
def work_sequence(label, total, cfg, *, unit='step', fresh_line=False):
    """Keep the package data gates and styles around the shared sequence model."""
    with progress(label, cfg, fresh_line=fresh_line) as meter:
        if meter is None:
            yield _QuietSequence()
        else:
            from progress import sequence
            with sequence(label, total, unit=unit) as work: yield work


def pause(*, fresh_line=False):
    try:
        from . import reports  # shared renderer import path
        from progress import permanent_output
    except ImportError: return nullcontext()
    return permanent_output(fresh_line=fresh_line)


def plan(backend, action, names, cfg, *, yes=False, override=False, bulk=False, preparation=None):
    termux = backend.name == 'apt' and backend.termux
    names = validate_names(names, backend.name, allow_akgur=termux and action in ('install','upgrade'))
    explicit = bool(names)
    skipped = []
    policy = cfg.get('policies', {}).get(backend.name, {})
    backend.automatic_upgrade = action == 'upgrade' and not explicit
    npm_updates = (backend.name == 'npm' and backend.global_scope and backend.automatic_upgrade
                   and not policy.get('upgrade'))
    backend.update_system = (backend.name == 'gem' and backend.automatic_upgrade and
                             cfg.get('upgrade', {}).get('gem_system', True) and
                             'replace' not in policy.get('upgrade', {}))
    with budget(45), progress('Preparing '+action+' · '+backend.name, cfg):
        if termux:
            termux_apt.prepare(backend, action, names, cfg, policy)
            if (action == 'install' and not backend.akg and 'replace' not in policy.get(action, {})
                    and any(n.startswith('akgur/') for n in names)):
                raise Error('AKGUR packages require the akg frontend on Termux.')
        if action == 'uninstall':
            installed = {policies.identity(p.name, backend.name) for p in backend.installed()}
            missing = [n for n in names if policies.identity(n, backend.name) not in installed and not
                       (backend.name == 'apt' and any(i.partition(':')[0] == n for i in installed))]
            if missing: raise Error('Not installed in selected scope: '+', '.join(missing))
        elif action == 'upgrade' and (not names or backend.name == 'go'):
            expand = (backend.name not in SYSTEM or bool(policy.get('skip') or policy.get('packages'))
                      or termux and backend.akg and termux_apt.scoped(backend.akg_state.values(), policy))
            if expand:
                rows = scopes.inventory(backend, owned=backend.name == 'pip' and bulk, npm_updates=npm_updates)
                if termux:
                    backend.akg_state = {p.name.partition(':')[0]: p for p, _, _ in rows}
                if preparation: preparation.credit(1, 3)
                if backend.name == 'go': backend.go_rows = [p for p, _, _ in rows]
                if backend.name == 'go' and names:
                    by_name = {alias: p.name for p, _, _ in rows for alias in (p.name, p.details['binary'])}
                    names = [by_name.get(n, n) for n in names]
                else:
                    names = [p.name for p, _, reason in rows if not reason]
                    skipped += [dict(package=p.name, reason=reason) for p, _, reason in rows if reason]
                if backend.update_system and backend.gem_system_update_disabled():
                    backend.update_system = False
                    skipped.append(dict(package='RubyGems', reason='This RubyGems installation disables self-updates.'))
                if not names and not backend.update_system: return Plan(backend, action, skipped=skipped)
        if action in ('install','upgrade'):
            names, blocked = policies.selected(cfg, backend.name, names, override=override, explicit=explicit)
            skipped += [dict(package=n, reason='skipped by policy') for n in blocked]
            if blocked and not names and not backend.update_system: return Plan(backend, action, skipped=skipped)
        if termux and action == 'upgrade' and names and 'replace' not in policy.get(action, {}):
            names, excluded = termux_apt.split_upgrade(backend, names, policy, explicit=explicit)
            skipped.extend(excluded)
            if not names: return Plan(backend, action, skipped=skipped)
        if npm_updates:
            # Installing an already-current global package replaces its files and
            # invalidates completed-script receipts. Recipes own their semantics.
            from . import outdated
            custom = {n for n, rules in policy.get('packages', {}).items() if rules.get('upgrade')}
            custom.update(getattr(backend, 'pins', {}))
            native = [p for p, _, _ in rows if p.name in names and p.name not in custom]
            with progress('Checking updates · npm', cfg):
                newer = {p['name'] for p in outdated.candidates(backend, native)} if native else set()
            names = [n for n in names if n in custom or n in newer]
            if not names: return Plan(backend, action, skipped=skipped)
        if backend.name == 'go' and action == 'upgrade' and 'replace' not in policy.get(action, {}):
            # Reuse the read-only version comparison from upgrade --list.
            # Replacement recipes own their update/rebuild semantics.
            from . import go_tools, outdated
            replacements = {policies.identity(n, 'go') for n, rules in policy.get('packages', {}).items()
                            if 'replace' in rules.get(action, {})}
            native = go_tools.select([n for n in names if n not in replacements], backend.go_rows)
            with progress('Checking updates · go', cfg):
                # Inventory, candidate selection and the before-snapshot share preparation.
                def checked(done, total):
                    preparation.credit(total + done, 3 * total)
                candidates = outdated.candidates(backend, native, on_checked=checked if preparation else None) if native else []
                newer = {p['name'] for p in candidates}
            names = [n for n in names if n in replacements or n in newer]
            if not names: return Plan(backend, action, skipped=skipped)
        backend.bulk_system = action == 'upgrade' and not explicit and backend.name in SYSTEM
        backend.skipped_targets = [row['package'] for row in skipped]
        steps = policies.pip_upgrade_steps(backend, names, cfg, True) if backend.name == 'pip' and action == 'upgrade' else []
        commands = ([command for _, group in steps for command in group] if steps else
                    policies.commands(backend, action, names, cfg, yes or action in UNATTENDED_ACTIONS))
    return Plan(backend, action, names, commands, skipped, steps=steps)


def display(plan, cfg, *, stream=None):
    stream = stream or sys.stdout
    from .reports import report, skipped
    ui = report(explicit=cfg.get('_explicit_color'), fallback=cfg.get('color','auto'), stream=stream)
    title = plan.action.upper()+' · '+plan.backend.name+' · '+plan.backend.scope
    if ui:
        ui.heading(plan.action.capitalize()+' packages' if plan.action != 'refresh' else 'Refresh repositories')
        ui.field('Manager', plan.backend.name, 'manager')
        if any(argv[0] == 'akg' for argv in plan.commands):
            ui.field('Frontend', 'akg', 'manager')
        ui.field('Scope', plan.backend.scope)
    else: print(title, file=stream)
    for command in plan.commands:
        if ui:
            if ui.ui.width < 80:
                ui.text('Command', 'label')
                ui.text(shlex.join(command), 'identity')
            else: ui.field('Command', shlex.join(command), 'identity')
        else: print('  '+shlex.join(command), file=stream)
    for item in plan.skipped:
        skipped(ui, item, stream=stream)
    if plan.error:
        if ui: ui.field('Failed', plan.error, 'error')
        else: print('  Failed: '+plan.error, file=stream)
    elif not plan.commands:
        if ui: ui.text('No package changes needed.', 'muted')
        else: print('  No package changes needed.', file=stream)
    stream.flush()


def confirm(yes=False):
    if yes: return True
    if os.name == 'nt':
        if not sys.stdin.isatty(): raise Error('Use --yes for an intentional noninteractive transaction.')
        return input('Proceed? [y/N] ').strip().lower() in ('y', 'yes')
    try:
        with open('/dev/tty', 'r') as source, open('/dev/tty', 'w') as target:
            target.write('Proceed? [y/N] '); target.flush()
            return source.readline().strip().lower() in ('y','yes')
    except OSError:
        raise Error('No controlling terminal. Use --yes for an intentional noninteractive transaction.') from None


def apply(plan, cfg, *, data=False):
    if plan.error: return 1
    if not plan.commands: return 0
    output = cfg.get('_upgrade_output')
    try:
        scope = (work_sequence(plan.backend.name+' · '+plan.action, len(plan.commands), cfg)
                 if output else nullcontext(_QuietSequence()))
        with scope as commands:
            if plan.steps: return apply_steps(plan, cfg, data=data, sequence=commands)
            for index, command in enumerate(plan.commands):
                with commands.step(plan.backend.name+' · '+plan.action, index) as work:
                    if hasattr(plan.backend,'revalidate'): plan.backend.revalidate()
                    if getattr(plan.backend, 'akg', False) and command[:2] == ['akg', 'install']:
                        # A before-hook can refresh or remove a reviewed index.
                        termux_apt.check_community(plan.backend, [n.partition('=')[0] for n in command[2:]
                                                                if n.startswith('akgur/')])
                    if output: output.command_work = work
                    bundler_check = output and isinstance(command, policies.RubyGemsSelfUpdate) and plan.backend.termux
                    if bundler_check: output.begin_bundler_validation()
                    rc = streams.run(command, dict(cfg, _manager=plan.backend.name), unattended=plan.action in UNATTENDED_ACTIONS,
                                     env=getattr(plan.backend, 'operation_env', None), data=data)
                    if bundler_check: output.finish_bundler_validation(rc)
                    if rc in (130, 143, -2, -15): commands.cancel()
                if rc: return rc if rc > 0 else 128-rc
        return 0
    finally:
        if output: output.command_work = None
        try:
            Cache(plan.backend.cache_key).clear()
            invalidate_evidence(plan.backend)
        except OSError: pass


def apply_steps(plan, cfg, *, data=False, sequence=None):
    """Continue independent pip targets; never replay a failed recipe or hook."""
    failed = 0
    plan.failed.clear(); plan.completed.clear()
    output = cfg.get('_upgrade_output')
    position = 0
    sequence = sequence or _QuietSequence()
    for names, commands in plan.steps:
        if not names and failed: break  # Manager after-hooks require full success.
        rc = 0
        if output: output.target = names[0] if names else ''
        for offset, command in enumerate(commands):
            if output: output.begin_command()
            try:
                with sequence.step(plan.backend.name+' · '+(names[0] if names else 'hook'), position+offset):
                    if hasattr(plan.backend, 'revalidate'): plan.backend.revalidate()
                    rc = streams.run(command, dict(cfg, _manager=plan.backend.name),
                                     unattended=True, env=getattr(plan.backend, 'operation_env', None), data=data)
                    if rc in (130, 143, -2, -15): sequence.cancel()
            except (Error, OSError, ValueError) as error:
                if not names: raise
                rc = 1
                if output: output.line('error: '+str(error), '\n', sys.stderr)
                else: print('pkgs: '+names[0]+': '+str(error), file=sys.stderr)
            rc = rc if rc >= 0 else 128-rc
            if output: output.end_command(rc)
            if rc in (130, 143): raise KeyboardInterrupt
            if rc: break
        position += len(commands)
        if rc:
            if not names: return rc
            plan.failed.append((names[0], rc))
            if not output: print('pkgs: '+names[0]+' failed (exit '+str(rc)+'); continuing.', file=sys.stderr)
            failed = failed or rc
        else: plan.completed.extend(names)
    return failed


def execute(backend, action, names, args, cfg):
    cfg = dict(cfg, _quiet_progress=args.dry_run or getattr(args,'json',False))
    if action in ('install', 'upgrade', 'uninstall'):
        from . import upgrade_output
        if action == 'upgrade': upgrade_output.header(args, cfg)
        if upgrade_output.enabled(args, cfg):
            cfg['_upgrade_tenths'] = action == 'upgrade'
            def prepare(work):
                return plan(backend, action, names, cfg, yes=args.yes,
                            override=getattr(args,'ignore_skip',False),
                            preparation=work if action == 'upgrade' else None)
            def review(item):
                needs_prompt = action == 'uninstall' and bool(item.commands) and not args.yes
                with pause(fresh_line=not needs_prompt):
                    upgrade_output.heading(cfg, backend, action=action)
                    if needs_prompt:
                        upgrade_output.packages(cfg, 'Manager', [backend.name])
                        upgrade_output.packages(cfg, 'Remove', item.names)
                        return confirm(args.yes)
                return True
            return apply_compact(None, cfg, prepare=prepare, manager=backend.name, review=review)
    item = plan(backend, action, names, cfg, yes=args.yes,
                override=getattr(args,'ignore_skip',False))
    display(item, cfg)
    if args.dry_run:
        human_message('Dry run: no packages changed.','muted')
        return 0
    if not item.commands: return 0
    if action not in UNATTENDED_ACTIONS and not confirm(args.yes):
        human_message('Cancelled; no packages changed.','muted'); return 0
    return apply(item, cfg)


def installed_versions(backend):
    """Bound local summary queries without changing transaction eligibility/status."""
    try:
        with budget(15):
            rows = backend.installed()
            if getattr(backend, 'update_system', False):
                from .common import Package, run
                rows = [*rows, Package('RubyGems', run(['gem', '--version'], env=getattr(backend,'operation_env',None)).strip())]
        versions = {}
        for package in rows:
            if package.details.get('disabled_reason'): continue
            identity = policies.identity(package.name, backend.name)
            version = package.installed_version or package.version
            if not isinstance(version, str) or not version or identity in versions:
                return None
            versions[identity] = (package.name, version)
        return versions
    except (Error, OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def changed_packages(item, before, after):
    if before is None or after is None: return None
    manager = item.backend.name
    selected = {policies.identity(name, manager) for name in item.names}
    if selected and getattr(item.backend,'update_system',False): selected.add('RubyGems')
    skipped = {policies.identity(row['package'], manager) for row in item.skipped}
    def aliases(name):
        return {name, name.partition(':')[0]} if manager == 'apt' else {name}
    return sorted((display for name, (display, version) in after.items()
                   if name in before and version != before[name][1]
                   and (not selected or aliases(name) & selected)
                   and not aliases(name) & skipped), key=str.casefold)


def apply_compact(item, cfg, *, prepare=None, manager=None, review=None):
    from .upgrade_output import Output, STAGES
    manager = item.backend.name if item is not None else manager
    with work_sequence(manager, 3, cfg) as stages:
        with stages.step(manager+' · Preparing') as preparation:
            if prepare is not None: item = prepare(preparation)
            if review is not None and not review(item):
                stages.cancel()
                human_message('Cancelled; no packages changed.','muted')
                return 0
            before = None
            if item.action == 'upgrade' and item.commands and not item.error:
                if preparation: preparation.credit(2, 3)
                with progress(manager+' · Reading installed versions', cfg):
                    before = installed_versions(item.backend)
        with stages.step(manager+' · '+STAGES[item.action]):
            with progress(manager+' · '+STAGES[item.action], cfg) as meter:
                output = Output(manager, cfg, meter, action=item.action)
                if item.error: output.errors.append(item.error)
                try:
                    try: rc = apply(item, dict(cfg, _upgrade_output=output))
                    except (Error, OSError, ValueError) as error:
                        output.errors.insert(0,str(error)); rc = 1
                        output.extra += max(0,len(output.errors)-2)
                        del output.errors[2:]
                finally:
                    output.close()
        with stages.step(manager+' · Finalizing') as finalizing:
            if manager == 'npm' and output.pending:
                rc = output.pending.review(item, cfg, output, rc)
                if finalizing and item.action == 'upgrade': finalizing.credit(1, 3)
            if item.action == 'upgrade' and item.commands and (not rc or item.completed):
                after = None
                if before is not None:
                    with progress(manager+' · Checking updated packages', cfg):
                        after = installed_versions(item.backend)
                    if finalizing: finalizing.credit(2, 3)
                output.updated = changed_packages(item, before, after)
                if rc and output.updated is not None:
                    completed = {policies.identity(name, manager) for name in item.completed}
                    output.updated = [name for name in output.updated if policies.identity(name, manager) in completed]
            output.failed = item.failed
            output.partial_result = bool(rc and item.completed)
            with pause(fresh_line=True):
                output.result(rc, skipped=len(item.skipped), unchanged=not item.commands, names=item.names)
                for row in item.skipped:
                    if row['reason'].startswith('AKGUR '):
                        from .reports import report, skipped
                        skipped(report(explicit=cfg.get('_explicit_color'), fallback=cfg.get('color','auto')), row)
    return rc


def upgrade(args, cfg):
    cfg = dict(cfg, _quiet_progress=args.dry_run or getattr(args, 'json', False))
    from . import upgrade_output
    upgrade_output.header(args, cfg)
    compact = upgrade_output.enabled(args, cfg)
    cfg['_upgrade_tenths'] = compact
    if compact: upgrade_output.heading(cfg)
    entries, failed = [], False
    with progress('Finding upgrade managers', cfg, fresh_line=compact):
        with budget(45): selection = scopes.bulk(cfg)
        with work_sequence('Upgrading packages', len(selection), cfg, unit='manager') as managers:
            for index, (manager, scope) in enumerate(selection):
                with managers.step(manager, index):
                    try:
                        def prepare(work=None):
                            if not available(manager): raise Error('configured manager is unavailable')
                            with budget(45):
                                backend = scopes.make(manager, scope)
                                return plan(backend, 'upgrade', [], cfg, override=args.ignore_skip, bulk=True,
                                            preparation=work)
                        if compact:
                            rc = apply_compact(None, cfg, prepare=prepare, manager=manager)
                            entries.append((manager, 'failed' if rc else 'complete'))
                        else:
                            item = prepare()
                            display(item, cfg)
                            rc = 0 if args.dry_run else apply(item, cfg)
                            entries.append((manager, 'failed' if rc else 'planned' if args.dry_run else 'complete' if item.commands else 'unchanged'))
                        if rc in (130, 143):
                            managers.cancel()
                            return rc
                        failed |= bool(rc)
                    except (Error, OSError, ValueError) as error:
                        with pause(fresh_line=sys.stderr):
                            if compact:
                                output = upgrade_output.Output(manager, cfg)
                                output.errors.append(str(error)); output.result(1)
                            else:
                                from .reports import report
                                error_ui = report(explicit=cfg.get('_explicit_color'), fallback=cfg.get('color','auto'),
                                                  stream=sys.stderr, data=cfg.get('output') == 'raw')
                                if error_ui:
                                    error_ui.row([('pkgs: ', 'error'), (manager, 'manager'),
                                                  (': '+str(error), 'error')], indent=0)
                                else: print('pkgs: '+manager+': '+str(error), file=sys.stderr)
                        entries.append((manager, 'failed')); failed = True
    if compact:
        if not entries: human_message('No supported user-wide managers found.','muted')
        return int(failed)
    from .reports import report
    ui = report(explicit=cfg.get('_explicit_color'), fallback=cfg.get('color','auto'))
    if ui:
        ui.heading('Upgrade summary', len(entries))
        for manager, status in entries:
            ui.ui.detail_spans(manager, [(status, ui.styles['error' if status == 'failed' else 'success'])],
                               label_width=11, label_code=ui.styles['manager'])
    else:
        print('Upgrade summary')
        for manager, status in entries: print('  '+manager+': '+status)
    if not entries: human_message('No supported user-wide managers found.','muted')
    return int(failed)
