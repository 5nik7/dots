#!/usr/bin/env python3
"""Native theme command adapter over the shared palette and transaction engines."""
import argparse
import contextlib
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
import bat_cache

from palette_native import Themes, LIB, FORMATS, ID, metric, regular, styles
from catalog import Presentation, atomic_json
from events import OperationOutput
from file_platform import lock, open_nofollow, sync_dir, link_target_matches
from transactions import Store, digest, exists, parents_safe, private_directory
from interaction import RichSelector, Selector, SelectionEnded
from progress import Progress, configure, permanent_output, sequence
from command_names import allocate


def preview(themes, identity, view='colors', *, redirected=False):
    from palette_views import emit
    palette = themes.load(identity, native_only=view == 'native')
    if redirected and view == 'colors' and not (sys.stdout.isatty() or os.environ.get('FZF_PREVIEW_COLUMNS')
            or os.environ.get('DOTS_MENU_CAPTURE') or os.environ.get('DOTS_COLOR') == 'always'
            or os.environ.get('DOTS_ICONS') == 'always'):
        print(identity + ' (' + palette['mode'] + ')')
        for key, value in sorted({**palette['colors'], 'mode': palette['mode']}.items()):
            print(key + '\t' + value)
    else:
        emit([(palette, themes.directory(identity))], view)


def shell_init(palette, shell, generation=None):
    from file_platform import state_root
    import shlex
    active = str(state_root() / 'current/theme')
    from color_formats import quote, shell_rows, fish_rows, check_name
    colors = {**palette['palette'], **palette['colors']}
    for name in colors:
        check_name(name)
    if len({key.casefold() for key in colors}) != len(colors):
        raise ValueError('ambiguous PowerShell color names')
    if shell == 'powershell':
        lines = ["$env:DOTS_THEME_ID = '" + palette['id'] + "'", "$env:THEME = '" + active.replace("'", "''") + "'", "$env:DOTS_THEME_FAMILY = '" + palette['theme'] + "'", "$env:FLAVOR = '" + palette['flavor'] + "'"]
        directory = Themes().family_directory(palette)
        lines.extend(["$env:THEMEDIR = '" + str(directory).replace("'", "''") + "'",
                      "$env:THEMESRC = Join-Path $env:THEMEDIR 'src'"])
        generation = generation or Path(active)
        path = "'" + str(generation).replace("'", "''") + "'"
        # A session-only palette can differ from the published application theme.
        lines.extend(["if ([IO.File]::Exists((Join-Path " + path + " 'id')) -and",
                      "    [IO.File]::ReadAllText((Join-Path " + path + " 'id')).Trim() -ceq $env:DOTS_THEME_ID) {",
                      '    & {', (LIB.parent / 'shell/bat-cache.ps1').read_text(encoding='utf-8'),
                      '    } ' + path, '}'])
        for key, data in (('dots_palette', palette['palette']), ('dots_roles', palette['roles'])):
            lines.append('$global:' + key + ' = @{')
            lines += ["  '" + k + "' = '" + v + "'" for k, v in data.items()]
            lines.append('}')
        lines.append('$global:dots_colors = @{}')
        lines.append("if (-not (Get-Variable dots_options -ErrorAction SilentlyContinue) -or $dots_options.DOTS_INIT_COLORS -ne '0') {")
        lines.append('$global:dots_colors = @{')
        for name, value in colors.items():
            lines.append("  '" + name + "' = @{")
            for format in FORMATS:
                result = metric(value, format)
                expression = quote(result, powershell=True)
                lines.append("    '" + format + "' = " + expression)
            lines.append('  }')
        lines.extend(['}', '}'])
        return '\n'.join(lines) + '\n'
    if shell == 'fish':
        value = active.replace('\\', '\\\\').replace("'", "\\'")
        lines = ['set -gx DOTS_THEME_ID ' + palette['id'], "set -gx THEME '" + value + "'", 'set -gx DOTS_THEME_FAMILY ' + palette['theme'], 'set -gx FLAVOR ' + palette['flavor']]
        for key, value in palette['palette'].items(): lines.append("set -g dots_color_" + key + " '" + value + "'")
        for key, value in palette['roles'].items(): lines.append("set -g dots_role_" + key + " '" + value + "'")
        lines.extend(fish_rows(colors))
        return '\n'.join(lines) + '\n'
    if shell not in ('bash', 'zsh'): raise ValueError('unknown initialization shell')
    lines = ['export DOTS_THEME_ID=' + palette['id'], 'export THEME=' + shlex.quote(active), 'export DOTS_THEME_FAMILY=' + palette['theme'] + ' FLAVOR=' + palette['flavor']]
    for name, values in (('dots_palette', palette['palette']), ('dots_roles', palette['roles'])):
        lines.append('declare -gA ' + name + '=(' + ' '.join('[' + key + ']=' + shlex.quote(value) for key, value in values.items()) + ')')
    lines.extend((LIB / 'color-cleanup.sh').read_text().splitlines())
    if palette['theme'] == 'catppuccin':
        lines.append('declare -ga catppuccin_palette=(' + ' '.join(palette['palette']) + ')')
        lines.append('declare -g catppuccin_flavor=' + palette['flavor'])
        themes = Themes()
        variants = themes.families().get('catppuccin', {})
        for flavor in ('mocha', 'macchiato', 'frappe', 'latte'):
            if flavor in variants:
                native = themes.load(variants[flavor], native_only=True)['palette']
                for name, value in native.items():
                    lines.extend(shell_rows(flavor + '_' + name, value, shell))
    lines.append('if [[ ${dots_options[DOTS_INIT_COLORS]:-1} == 1 ]]; then')
    for name, value in colors.items():
        lines.extend(shell_rows(name, value, shell))
    lines.extend(['declare -ga _DOTS_THEME_COLOR_NAMES=(' + ' '.join(colors) + ')', 'fi'])
    return '\n'.join(lines) + '\n'


def connectors(themes):
    import connector_paths
    from catalog import platform
    selected = platform()
    catalog = connector_paths.profile_catalog(themes.checkout, selected)
    rows, guards = connector_paths.plan(themes.checkout, selected, catalog=catalog)
    # A missing fragment directory still permits direct settings sync. An
    # explicitly disabled Windows Terminal connector does not.
    themes.wt_configured = any(row.app == 'windows-terminal' and row.supported for row in rows)
    themes.connector_catalogs = catalog.lock_paths() if connector_paths.uses_profile(catalog) else []
    themes.connector_guards = guards
    themes.connector_rows = [r for r in rows if r.eligible]
    return [(r.target, r.artifact) for r in themes.connector_rows]


def generated_commands(themes, out, verbose=False):
    directory = out / 'commands'
    (directory / 'bin').mkdir(parents=True)
    mapping, skipped = allocate(set(themes.families()) | set(themes.ids()),
                                themes.state / 'themes/commands/current/bin')
    events = OperationOutput(verbose)
    for name, target in mapping.items():
        ps = "& (Join-Path $env:DOTS 'bin/dots.ps1') theme '" + target + "' @args\nexit $LASTEXITCODE\n"
        (directory / 'bin' / (name + '.ps1')).write_text(ps, encoding='utf-8')
        bash = '#!/usr/bin/env bash\nexec "${DOTS:?}/bin/dots" theme ' + target + ' "$@"\n'
        path = directory / 'bin' / name
        path.write_text(bash); path.chmod(0o755)
        if name != target: events('Generated', reason=name + ' forwards to theme ' + target)
    if skipped:
        with permanent_output():
            ui = Presentation(sys.stderr)
            for name in skipped:
                ui.detail('Skipped', 'theme shortcut: ' + name, '33')
                ui.detail('Occupied', name + ', ' + name + '-theme')
                ui.detail('Use', 'theme ' + name)
    (directory / 'names').write_text(''.join(name + '\n' for name in mapping), encoding='utf-8')
    (directory / 'map.tsv').write_text(''.join(name + '\t' + target + '\n' for name, target in mapping.items()), encoding='utf-8')
    fingerprint = hashlib.sha256(json.dumps(themes.families(), sort_keys=True).encode())
    for path in sorted((directory / 'bin').iterdir()): fingerprint.update(path.read_bytes())
    for name in ('names', 'map.tsv'): fingerprint.update((directory / name).read_bytes())
    (directory / 'fingerprint').write_text(fingerprint.hexdigest() + '\n')
    files = {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.rglob('*') if p.is_file()}
    (directory / 'manifest.json').write_text(json.dumps(files))


def generation_complete(themes, directory, bat_inputs=None):
    required = {'id','selection','fingerprint','palette.json','shell.tsv','init.ps1','init.zsh','init.fish',
                'colors.json','colors.lua','ls_colors','file-styles.tsv','git-styles.tsv',
                'yazi/flavor.toml','yazi/tmtheme.xml'}
    required.update(themes.template_paths())
    if bat_inputs and bat_inputs.executable:
        for name in ('syntaxes.bin', 'themes.bin'):
            asset = directory / 'bat-cache' / name
            if not asset.is_file() or asset.is_symlink() or not asset.stat().st_size:
                return False
    return all((directory / name).is_file() and not (directory / name).is_symlink() for name in required)


def validate_pointers(themes):
    """Refuse unrelated state and modified generated commands before publication."""
    token = themes.state / 'themes/current'
    active = themes.state / 'current/theme'
    commands = themes.state / 'themes/commands/current'
    for path in (token, active, commands): parents_safe(path)
    if exists(token):
        value = regular(token).decode().strip()
        if not re.fullmatch(r'g\.[a-zA-Z0-9]+', value): raise ValueError('invalid theme generation')
    if exists(active):
        if not active.is_symlink(): raise ValueError('unmanaged active theme pointer')
        target = active.resolve()
        if target.parent != themes.state / 'themes/generations' or not target.name.startswith('g.'):
            raise ValueError('unmanaged active theme pointer')
        if target.is_symlink() or not target.is_dir() or not (target / 'status').is_file():
            raise ValueError('unrecognized active theme generation')
    if exists(commands):
        if not commands.is_symlink(): raise ValueError('unmanaged command pointer')
        target = commands.resolve()
        separate = target.parent == themes.state / 'themes/commands/generations' and re.fullmatch(r'g\.[a-zA-Z0-9]+', target.name)
        bundled = target.name == 'commands' and target.parent.parent == themes.state / 'themes/generations' and re.fullmatch(r'g\.[a-zA-Z0-9]+', target.parent.name)
        if not (separate or bundled): raise ValueError('unmanaged command pointer')
        manifest = json.loads(regular(target / 'manifest.json'))
        actual = {str(p.relative_to(target)): hashlib.sha256(regular(p)).hexdigest()
                  for p in target.rglob('*') if p.is_file() and p != target / 'manifest.json'}
        if actual != manifest: raise ValueError('generated command drift; preserve and review')


def commands_refresh(themes, verbose=False, *, announce=True):
    validate_pointers(themes)
    pointer = themes.state / 'themes/commands/current'
    parents_safe(pointer)
    before = digest(pointer)
    with tempfile.TemporaryDirectory(prefix='dots-theme-commands-') as tmp:
        out = Path(tmp)
        generated_commands(themes, out, verbose)
        stage = out / 'commands'
        if pointer.is_symlink():
            old = pointer.resolve()
            if not old.is_relative_to(themes.state / 'themes'):
                raise ValueError('unmanaged command pointer')
            manifest_path = old / 'manifest.json'
            if manifest_path.is_file():
                manifest = json.loads(regular(manifest_path))
                actual = {str(p.relative_to(old)): hashlib.sha256(regular(p)).hexdigest() for p in old.rglob('*') if p.is_file() and p != manifest_path}
                if actual != manifest: raise ValueError('generated command drift; preserve and review')
                if (regular(old / 'fingerprint') == regular(stage / 'fingerprint')
                        and actual == json.loads(regular(stage / 'manifest.json'))):
                    OperationOutput(verbose)('Unchanged', pointer, reason='generated commands match'); return
            else: raise ValueError('command generation lacks a native ownership manifest')
        elif exists(pointer): raise ValueError('unmanaged command pointer')
        generation = themes.state / 'themes/commands/generations' / ('g.' + uuid.uuid4().hex)
        Store(themes.state, OperationOutput(verbose)).apply('theme-commands',
            [dict(path=str(generation), source=str(stage)), dict(path=str(pointer), link=str(generation), directory=True)],
            {str(pointer):before, str(generation):None}, retain=True)
    if announce: Presentation().emit('  Theme commands refreshed')


def sync_windows_terminal(themes, identity, *, dry=False, generation=None):
    if os.name != 'nt' or not getattr(themes, 'wt_configured', True):
        return
    from themes.wt_settings import SCHEME_ARTIFACT, THEME_ARTIFACT, discover_settings, sync_settings, terminal_inputs
    paths = discover_settings()
    if not paths:
        return
    guards = {}
    if generation is None:
        if not dry:
            raise ValueError('an active generation is required to sync Windows Terminal')
        scheme_text = themes.render_template(identity, SCHEME_ARTIFACT)
        theme_text = themes.render_template(identity, THEME_ARTIFACT)
    else:
        from managed_destination import points_to
        active = themes.state / 'current/theme'
        artifact = generation / SCHEME_ARTIFACT
        companion = generation / THEME_ARTIFACT
        guards = {str(path): digest(path) for path in (active, artifact, companion)}
        if not points_to(active, generation):
            raise ValueError('active theme changed before syncing Windows Terminal')
        scheme_text = regular(artifact).decode('utf-8')
        theme_text = (regular(companion).decode('utf-8') if guards[str(companion)] is not None
                      else themes.render_template(identity, THEME_ARTIFACT))
    scheme, theme = terminal_inputs(scheme_text, theme_text)
    results = sync_settings(scheme, theme=theme, paths=paths, dry_run=dry,
                            state=themes.state, guards=guards)
    with permanent_output():
        ui = Presentation()
        for result in results:
            status = result['status']
            if status == 'error':
                continue
            label = {'would-update': 'Would update', 'updated': 'Updated', 'unchanged': 'Unchanged'}[status]
            ui.resource_detail(label, result['path'])
            if 'transaction' in result:
                ui.detail('Transaction', result['transaction'])
    errors = [row['path'] + ': ' + row['error'] for row in results if row['status'] == 'error']
    if errors:
        raise ValueError('Windows Terminal settings sync failed:\n' + '\n'.join(errors))


def publication(themes, identity, dry=False, verbose=False, refresh=False):
    with sequence('Theme publication', 4) as stages:
        with stages.step('Prepare theme publication'):
            if os.environ.get('DOTS_THEME_PLUGIN_RUNNING'): raise ValueError('recursive theme publication from a plugin is refused')
            ui, events = Presentation(), OperationOutput(verbose)
            if dry and os.name == 'nt':
                from plugins import selection
                from windows_colors import ROLES, target
                _, selected = selection(themes.config.parent)
                palette = themes.load(identity)
                for name in ROLES:
                    enabled = 'enabled' if name in selected['enabled'] else 'disabled'
                    ui.detail(name, target(name, palette) + ' (' + enabled + ')')
            validate_pointers(themes)
            active, token = themes.state / 'current/theme', themes.state / 'themes/current'
            parents_safe(active); parents_safe(token)
            for path in (themes.state / 'themes/generations').glob('*/status'):
                if regular(path).decode().strip() == 'prepared': raise ValueError('legacy interrupted theme publication requires recovery before native publication')
            import connector_paths
            from managed_destination import points_to
            links = connectors(themes)
            # Capture every live input before rendering or any writes to managed state.
            targets = [active, token, themes.state / 'themes/commands/current', *connector_paths.targets(themes.connector_rows)]
            guards = dict(getattr(themes, 'connector_guards', {}))
            split = {row.target for row in themes.connector_rows if row.split_directory}
            for path in targets:
                parents_safe(path)
                if path.is_dir() and not path.is_symlink() and path not in split:
                    raise ValueError('cannot replace a real theme connector directory: ' + str(path))
                before = digest(path)
                if guards.setdefault(str(path), before) != before:
                    raise ValueError('theme connector changed after preview: ' + str(path))
            bat_inputs = bat_cache.inputs()
            fingerprint = themes.publication_fingerprint(identity, bat_inputs)
            if token.is_file() and not token.is_symlink():
                current = token.read_text().strip()
                if not re.fullmatch(r'g\.[a-zA-Z0-9]+', current): raise ValueError('invalid theme generation')
                prior = themes.state / 'themes/generations' / current
                if (prior / 'fingerprint').is_file() and (prior / 'id').is_file() and regular(prior / 'fingerprint').decode().strip() == fingerprint and regular(prior / 'id').decode().strip() == identity:
                    if generation_complete(themes, prior, bat_inputs) and active.is_symlink() and active.resolve() == prior and all(points_to(p, active / artifact) and (prior / artifact).exists() for p, artifact in links):
                        if not dry: commands_refresh(themes, verbose, announce=False)
                        events('Unchanged', prior, reason='theme and connectors match')
                        with permanent_output(): ui.emit('  Theme unchanged: ' + identity)
                        try:
                            sync_windows_terminal(themes, identity, dry=dry, generation=prior)
                        finally:
                            if refresh and not dry: reload_apps(themes, events)
                        return current
            if dry:
                themes.load(identity)
                ui.heading('Theme preview')
                ui.detail('Select', identity)
                events('Would publish', target=active)
                for target, artifact in links:
                    ui.resource_detail('Connect', target)
                    events('Would link', active / artifact, target)
                sync_windows_terminal(themes, identity, dry=True)
                ui.emit('  Preview only; no changes made')
                return None
        name = 'g.' + uuid.uuid4().hex
        destination = themes.state / 'themes/generations' / name
        guards[str(destination)] = None
        with tempfile.TemporaryDirectory(prefix='dots-theme-') as tmp:
            out = Path(tmp)
            with stages.step('Render application themes'):
                palette = themes.render(identity, out, build_cache=True, bat_inputs=bat_inputs)
                for shell in ('powershell', 'zsh', 'fish'):
                    suffix = 'ps1' if shell == 'powershell' else shell
                    encoding = 'utf-8-sig' if shell == 'powershell' else 'utf-8'
                    (out / ('init.' + suffix)).write_text(shell_init(palette, shell, destination), encoding=encoding)
                generated_commands(themes, out, verbose)
                (out / 'status').write_bytes(b'committed\n')
                if themes.publication_fingerprint(identity) != fingerprint: raise ValueError('theme inputs changed during preparation')
            operations = [dict(path=str(destination), source=str(out))]
            connector_paths.validate_artifacts(themes.connector_rows, out)
            with tempfile.TemporaryDirectory(prefix='dots-theme-links-') as staging:
                operations += [dict(path=str(themes.state / 'themes/commands/current'), link=str(destination / 'commands'), directory=True),
                               dict(path=str(token), text=name + '\n'), dict(path=str(active), link=str(destination), directory=True)]
                # Directory watchers can read a connector as soon as it appears.
                # Publish the complete generation before notifying those consumers.
                operations.extend(connector_paths.operations(themes.connector_rows, active, Path(staging), guards, themes.checkout))
                store = Store(themes.state, events)
                with stages.step('Publish theme'):
                    result = store.apply('theme-set', operations, guards, retain=True, catalogs=themes.connector_catalogs)
            with permanent_output():
                ui.heading('Theme selected: ' + identity)
                ui.detail('Transaction', result['id'])
        with stages.step('Refresh theme consumers'):
            try:
                sync_windows_terminal(themes, identity, generation=destination)
            finally:
                reload_apps(themes, events)
        return name


def reload_apps(themes, events):
    with sequence('Refresh theme consumers', 2) as stages:
        active = themes.state / 'current/theme'
        commands = []
        if os.name != 'nt':
            if os.environ.get('TERMUX_VERSION') and (Path(os.environ.get('HOME') or Path.home()) / '.termux').is_dir() and shutil.which('termux-reload-settings'): commands.append(['termux-reload-settings'])
            if os.environ.get('TMUX') and shutil.which('tmux'): commands.append(['tmux', 'source-file', str(active / 'tmux.conf')])
            if os.environ.get('KITTY_LISTEN_ON') and shutil.which('kitty'): commands.append(['kitty', '@', '--to', os.environ['KITTY_LISTEN_ON'], 'set-colors', '--all', '--configured', str(active / 'kitty.conf')])
        if shutil.which('ya'): commands.append(['ya', 'pub-to', '0', 'dots-theme-changed', '--str', str(themes.state)])
        with stages.step('Reload applications'):
            failed = False
            with sequence('Reload applications', len(commands), unit='app') as apps:
                for command in commands:
                    with apps.step(command[0]):
                        try:
                            with Progress('Reloading ' + command[0]): result = subprocess.run(command, capture_output=True, timeout=15)
                            if result.returncode: raise ValueError('reload failed')
                            events('Reloaded', reason=command[0])
                        except (OSError, ValueError, subprocess.TimeoutExpired):
                            if command[0] == 'ya':
                                events('Skipped', reason='Yazi notification unavailable')
                            else:
                                failed = True; events('Failed', reason=command[0] + ' reload; theme remains published')
        if failed: raise ValueError('application reload failed; theme remains published; retry dots theme refresh')
        with stages.step('Run selected theme plugins'):
            import plugins
            _, selected = plugins.selection(themes.config.parent)
            if selected['enabled'] and plugins.main(['run'], reason='set'):
                raise ValueError('theme plugin failed; theme remains published; retry dots theme plugins run')


def backgrounds(themes, action, args, preflight=False, identity=None):
    identity = identity or themes.current()
    from profile_config import config_path
    personal = themes.config / 'backgrounds' / identity
    roots = {themes.directory(identity) / 'backgrounds', personal,
             config_path(Path('backgrounds') / identity, themes.checkout)}
    files = sorted(set(p for base in roots
                       for p in base.glob('*') if p.is_file() and not p.is_symlink() and p.suffix.lower() in ('.png','.jpg','.jpeg','.webp','.bmp')))
    record, current = themes.state / 'backgrounds' / identity, themes.state / 'background-current'
    if action in ('list', 'current'):
        if args: raise ValueError('unexpected background argument')
        if action == 'list':
            for p in files: print(p)
        elif current.is_file(): print(regular(current).decode().strip())
        return
    locked = False
    if action == 'set':
        if len(args) not in (1, 2) or (len(args) == 2 and args[1] != '--lock-screen'): raise ValueError('Usage: bg set FILE [--lock-screen]')
        path = Path(args[0]).expanduser().resolve(); locked = len(args) == 2
    else:
        if args or not files: raise ValueError('no theme backgrounds or unexpected arguments')
        previous = regular(record).decode().strip() if record.is_file() else ''
        index = next((i for i, p in enumerate(files) if str(p) == previous), 0)
        if action == 'next': index = (index + 1) % len(files) if previous else 0
        elif action == 'switcher':
            from picker_native import choose
            index = choose(themes, files=files)
        elif action != 'select': raise ValueError('unknown background action')
        path = files[index]
    if not path.is_file() or path.suffix.lower() not in ('.png','.jpg','.jpeg','.webp','.bmp'): raise ValueError('background must be an existing image')
    if os.name == 'nt':
        command = [sys.executable, '-B', str(LIB / 'wallpaper.py'), str(path)]
        if locked:
            from wallpaper import lock_screen_supported
            if not lock_screen_supported(): raise ValueError('native Windows lock-screen API unavailable')
    elif os.environ.get('TERMUX_VERSION'):
        command = ['termux-wallpaper', '-f', str(path)] + (['-l'] if locked else [])
    elif locked: raise ValueError('lock-screen wallpaper requires Termux or native Windows')
    elif os.environ.get('WSL_DISTRO_NAME') or os.environ.get('WSL_INTEROP'): raise ValueError('WSL wallpaper changes are unavailable')
    elif os.environ.get('WAYLAND_DISPLAY'): command = ['swww', 'img', str(path)]
    elif os.environ.get('DISPLAY'): command = ['feh', '--no-fehbg', '--bg-fill', str(path)]
    else: raise ValueError('no supported wallpaper session')
    if not shutil.which(command[0]): raise ValueError('wallpaper adapter unavailable')
    if preflight: return str(path)
    with sequence('Apply wallpaper', 3) as phases:
        parents_safe(record)
        private_directory(record.parent)
        with os.fdopen(open_nofollow(record.parent / 'lock', os.O_RDWR | os.O_CREAT), 'a') as handle:
            lock(handle)
            with phases.step('Prepare wallpaper journal'):
                guards = {str(p): digest(p) for p in (record, current)}
                journal = record.parent / ('action.' + uuid.uuid4().hex + '.json')
                doc = dict(schema=1, status='prepared', path=str(path), lock_screen=locked)
                atomic_json(journal, doc)
            try:
                with phases.step('Apply wallpaper'):
                    if os.name == 'nt' and locked:
                        # Own the native child here: an outer Python timeout must
                        # not orphan a still-running PowerShell image setter.
                        from wallpaper import lock_screen_request
                        applied = lock_screen_request(path).get('applied') is True
                    else:
                        applied = subprocess.run(command, capture_output=True, timeout=15).returncode == 0
                if not applied: raise ValueError('wallpaper failed; external effects may require inspection')
                with phases.step('Record wallpaper result'):
                    if not locked:
                        Store(themes.state).apply('theme-background', [dict(path=str(p), text=str(path) + '\n') for p in (record,current)], guards, retain=True)
                    doc['status'] = 'committed'; atomic_json(journal, doc)
            except BaseException:
                doc['status'] = 'failed'; atomic_json(journal, doc); raise
    Presentation().resource_detail('Background applied', path)


def family(themes, name, args):
    families = themes.families()
    powershell = os.name == 'nt' or bool(os.environ.get('DOTS_POWERSHELL'))
    explicit = False
    if name not in families:
        palette = themes.load(name, native_only=True); name, flavor = palette['theme'], palette['flavor']
    else: flavor = None
    if not args or any(arg in ('help','-h','--help') for arg in args):
        from help_adapters import HelpView
        for arg in args:
            if arg.startswith('--color='):
                mode = arg.partition('=')[2]
                if mode == 'none': mode = 'never'
                if mode not in ('always','never','auto'): raise ValueError('invalid decoration mode')
                os.environ['DOTS_COLOR'] = mode
        selected = themes.load(themes.pick(name, flavor), native_only=True)
        ui = HelpView(prog='dots theme ' + name, commands=('show', 'set', 'init'), palette=selected)
        ui.heading('Theme palette: ' + name)
        ui.detail('Usage', 'dots theme ' + name + ' [FLAVOR] [show|set|init|COLOR [FORMAT]]')
        ui.detail('Flavors', list(families.get(name, {})), value_kind='argument')
        ui.detail('Formats', FORMATS, value_kind='argument')
        ui.help_row('Options', '--flavor, --color NAME, --format, --raw (assignments), --array (JSON), --all, --native, --styles, --syntax, --completion',
                    kind='heading', value_kind='option')
        ui.detail('Activate', 'set [--dry-run] [--background] [--verbose]', value_kind='command')
        return
    action, color, fmt, view, output, all_flavors = 'show', '', '', 'colors', '', False
    flags = []
    args = [part for arg in args for part in (arg.split('=', 1) if arg.startswith(('--flavor=', '--format=', '--completion=')) else [arg])]
    while args:
        token = args.pop(0)
        if token.startswith(('--color=', '--icons=')):
            key, mode = token[2:].split('=', 1)
            if key == 'color' and mode == 'none': mode = 'never'
            if mode not in ('always', 'never', 'auto'): raise ValueError('invalid decoration mode')
            os.environ['DOTS_' + key.upper()] = mode
        elif token in ('-r','--raw','-a','--array'):
            if output: raise ValueError('choose one export mode')
            output = 'raw' if token in ('-r','--raw') else 'array'
        elif token in ('--native','--styles','--syntax'):
            if view != 'colors': raise ValueError('choose one view')
            view = token[2:]
        elif token == '--all': all_flavors = True
        elif token in ('--dry-run','--background','-v','--verbose'): flags.append(token)
        elif token == 'color': pass
        elif token in ('show','set','init','--init'): action = token.lstrip('-')
        elif token in ('--completion','completion'):
            if len(args) != 1 or args[0] not in ('bash', 'zsh', 'fish', 'powershell'): raise ValueError('expected a completion shell')
            print((LIB.parent / 'completion' / args[0]).read_text(), end=''); return
        elif token in ('-f','--flavor','-c','--color','-F','--format'):
            if not args:
                if token in ('-c','--color'):
                    if output: raise ValueError('choose one export mode')
                    output = 'names'
                    break
                values = sorted(families.get(name, {})) if token in ('-f','--flavor') else FORMATS
                print('\n'.join(values)); return
            value = args.pop(0)
            if not value: raise ValueError('empty value for ' + token)
            if token in ('-f','--flavor'): flavor = value
            elif token in ('-F','--format'): fmt = value
            else: color, explicit = value, True
        elif token in families.get(name, {}): flavor = token
        elif token.startswith('-') or (color and fmt): raise ValueError('invalid palette argument: ' + token)
        elif not color: color = token
        else: fmt = token
    if not all_flavors and not flavor and len(families[name]) > 1:
        from palette_native import literal
        for base in (themes.root, themes.user):
            path = base / name / 'theme.toml'
            if path.exists():
                flavor = literal(path, 'metadata').get('default_flavor', flavor)
        if not flavor: raise ValueError('choose a flavor for ' + name)
    identities = [families[name][key] for key in sorted(families[name])] if all_flavors else [themes.pick(name, flavor)]
    if action != 'show':
        if all_flavors or output or color or fmt or view != 'colors': raise ValueError('invalid activation/export options')
        if action == 'set': main(['set', identities[0], *flags])
        else: print(shell_init(themes.load(identities[0]), 'powershell' if powershell else 'bash'), end='')
        return
    if flags: raise ValueError('operation flags require set')
    from palette_views import emit
    emit([(themes.load(i, native_only=view == 'native'), themes.directory(i)) for i in identities],
         view, fmt, color, output, all_flavors, powershell=powershell, explicit=explicit)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    action = args.pop(0) if args else 'summary'
    if action == 'files':
        from inspection import main as inspect_files
        return inspect_files(args)
    themes = Themes()
    verbose = any(a in ('-v','--verbose') for a in args)
    if action in ('set','refresh','switcher'):
        args = [a for a in args if a not in ('-v','--verbose')]
    if action in ('summary','show'):
        views = [a for a in args if a in ('--native', '--styles', '--syntax')]
        args = [a for a in args if a not in views]
        if len(args) > 1 or len(views) > 1: raise ValueError('choose at most one theme ID and one view')
        preview(themes, args[0] if args else themes.current(), views[0][2:] if views else 'colors',
                redirected=action == 'show')
    elif action == 'list':
        if not args: values = themes.ids()
        elif args == ['--families']: values = sorted(k for k,v in themes.families().items() if list(v) != ['default'])
        elif len(args) == 2 and args[0] == '--flavors': values = sorted(themes.families().get(args[1], {}))
        elif len(args) == 1 and args[0].startswith('--flavors='): values = sorted(themes.families().get(args[0].split('=',1)[1], {}))
        else: raise ValueError('invalid list options')
        print('\n'.join(values))
    elif action == 'current':
        if args: raise ValueError('current takes no arguments')
        print(themes.current())
    elif action == 'dir':
        if len(args)>1: raise ValueError('dir accepts at most one ID')
        print(themes.directory(args[0] if args else themes.current()))
    elif action == 'color':
        from help_adapters import HelpArgumentParser
        parser = HelpArgumentParser()
        parser.add_argument('name'); parser.add_argument('format', nargs='?', default='hex', choices=FORMATS)
        parser.add_argument('--theme'); parser.add_argument('--native', action='store_true')
        options = parser.parse_args(args); palette = themes.load(options.theme or themes.current(), native_only=options.native)
        colors = palette['palette'] if options.native else {**palette['palette'], **palette['colors'], 'mode':palette['mode']}
        if options.name not in colors: raise ValueError('unknown color')
        print(colors[options.name] if options.name == 'mode' else metric(colors[options.name], options.format))
    elif action == 'init':
        from help_adapters import HelpArgumentParser
        parser = HelpArgumentParser(); parser.add_argument('--shell', default='powershell' if os.name == 'nt' or os.environ.get('DOTS_POWERSHELL') else 'zsh', choices=['powershell','bash','zsh','fish'])
        options = parser.parse_args(args); print(shell_init(themes.load(themes.current()), options.shell), end='')
    elif action in ('set','refresh'):
        from help_adapters import HelpArgumentParser
        parser = HelpArgumentParser()
        if action == 'set': parser.add_argument('identity')
        else: parser.add_argument('--commands-only', action='store_true')
        parser.add_argument('--dry-run', action='store_true'); parser.add_argument('--background', action='store_true')
        options = parser.parse_args(args)
        if action == 'refresh' and options.commands_only:
            if options.dry_run or options.background: raise ValueError('--commands-only does not accept publication options')
            commands_refresh(themes, verbose)
            return 0
        identity = options.identity if action == 'set' else themes.current()
        configure(not options.dry_run)
        wallpaper = backgrounds(themes, 'select', [], preflight=True, identity=identity) if options.background else None
        publication(themes, identity, options.dry_run, verbose, refresh=action == 'refresh')
        if action == 'refresh' and not options.dry_run and (os.name == 'nt' or os.environ.get('PSModulePath')):
            from powershell_palette import prewarm
            prewarm(themes.checkout)
        if wallpaper and not options.dry_run: backgrounds(themes, 'set', [wallpaper], identity=identity)
    elif action == 'switcher':
        if args: raise ValueError('unexpected switcher options')
        from picker_native import choose
        ids = themes.ids()
        while True:
            identity = ids[choose(themes, identities=ids)]
            view = 'colors'
            while True:
                preview(themes, identity, view)
                answer = Selector().pick('choose', 'Theme action', ['Cancel','Back','Apply','Colors','Styles','Syntax'], 'Cancel')
                if answer in ('Colors', 'Styles', 'Syntax'):
                    view = answer.lower()
                    continue
                if answer == 'Apply': publication(themes, identity, verbose=verbose)
                break
            if answer != 'Back': break
    elif action == 'bg':
        if not args: raise ValueError('choose bg list|current|set|next|select|switcher')
        backgrounds(themes, args[0], args[1:])
    elif action in ('install','update','remove'):
        from theme_source import source_operation
        source_operation(themes, action, args)
    else: family(themes, action, args)
    return 0


if __name__ == '__main__':
    try: sys.exit(main())
    except SelectionEnded as ended: sys.exit(ended.status)
    except (OSError, ValueError) as error:
        from help_adapters import usage_message
        message = str(error)
        prog = 'bg' if message.startswith('Usage: bg ') else 'theme'
        print('dots theme: ' + usage_message(message, prog=prog, commands=('set', 'install'), stream=sys.stderr), file=sys.stderr); sys.exit(1)
    except KeyboardInterrupt: sys.exit(130)
