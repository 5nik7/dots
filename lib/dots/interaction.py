"""Lazy optional interaction bridge shared by Python command controllers."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import re


def terminal():
    return all(stream.isatty() for stream in (sys.stdin, sys.stdout, sys.stderr))


def native_shell():
    return os.environ.get('DOTS_POWERSHELL') or shutil.which('pwsh') or shutil.which('powershell')


def rich_fzf_available():
    if not shutil.which('fzf'):
        return False
    if os.name != 'nt':
        return bool(shutil.which('bash'))
    if not native_shell():
        return False
    # Keep the existing capability floor for native PowerShell previews.
    try:
        return b'--with-shell' in subprocess.run(['fzf', '--help'], capture_output=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


def selection_requested(parser, args, operands, supported=True):
    """Validate explicit selection before inventory reads or any terminal UI."""
    explicit = getattr(args, 'pick', False)
    if explicit:
        if not supported:
            parser.error('--pick is not supported by this action')
        if getattr(args, 'yes', False) or getattr(args, 'json', False):
            parser.error('--pick cannot be combined with --yes or --json')
        if not terminal():
            parser.error('--pick requires terminal input and output')
        if getattr(args, 'directory_link', False):
            parser.error('--directory-link requires explicit directory paths without --pick')
        if operands and args.action != 'add':
            parser.error('--pick cannot be combined with resource IDs')
        if getattr(args, 'new', False):
            parser.error('--pick selects existing resources; use --new without --pick')
    auto = (supported and not operands and not getattr(args, 'new', False)
            and not getattr(args, 'scan', False)
            and not any(getattr(args, name, False) for name in ('yes', 'json', 'dry_run'))
            and terminal())
    if auto and getattr(args, 'directory_link', False):
        parser.error('--directory-link requires explicit directory paths')
    return explicit or auto


class SelectionEnded(Exception):
    def __init__(self, status=0):
        self.status = status


class SelectionEvent(Exception):
    """Opt-in menu navigation; ordinary pickers retain their cancellation contract."""
    def __init__(self, action, index=None, query='', *, indices=()):
        self.action = action
        self.index = index
        self.query = query
        self.indices = indices


class Selector:
    def __init__(self, backend=None, stream=None):
        self.stream = stream if stream is not None else sys.stdout
        self.bridge = Path(__file__).with_name('interactive-select.bash')
        if os.name == 'nt':
            self.backend = backend or ('gum' if shutil.which('gum') else 'fzf' if shutil.which('fzf') else 'plain')
        else:
            self.backend = backend if backend is not None else self.run('detect')
        if self.backend not in ('gum', 'fzf', 'plain'):
            raise ValueError('unknown interactive backend')

    def run(self, *args):
        sys.stdout.flush()
        sys.stderr.flush()
        # The bridge keeps its result pipe separate from its terminal UI.
        result = subprocess.run(['bash', str(self.bridge), *args],
                                stdout=subprocess.PIPE, stderr=self.stream, text=True)
        if result.returncode:
            raise SelectionEnded(130 if result.returncode in (-2, 130) else 1)
        return result.stdout.rstrip('\n')

    def pick(self, kind, header, choices, initial=''):
        result = self.native_pick(kind, header, choices, initial) if os.name == 'nt' else self.run(self.backend, kind, header, initial, *choices)
        if result not in choices:
            raise ValueError('selector returned an unknown choice')
        return result

    def native_pick(self, kind, header, choices, initial):
        if not terminal():
            raise ValueError('selection requires terminal input and output')
        if self.backend == 'plain' or (self.backend == 'fzf' and kind == 'choose'):
            print(header, file=self.stream)
            for number, choice in enumerate(choices, 1):
                print(f'  {number}) {choice}', file=self.stream)
            answer = input('Number [1]: ').strip() or '1'
            if answer == '\x1b':
                raise SelectionEnded(130)
            if not answer.isdecimal() or not 1 <= int(answer) <= len(choices):
                raise ValueError('invalid selection')
            return choices[int(answer) - 1]
        env = dict(os.environ, FZF_DEFAULT_OPTS='', FZF_DEFAULT_OPTS_FILE='')
        from resources import Resources, read_data
        mode = env.get('DOTS_COLOR', 'auto')
        colored = mode == 'always' or (mode == 'auto' and terminal() and not env.get('NO_COLOR'))
        if colored:
            env.pop('NO_COLOR', None)
            env.update(CLICOLOR='1', CLICOLOR_FORCE='1', FORCE_COLOR='1')
            for line in read_data(Resources().root / 'gum_env.sh').splitlines():
                match = re.fullmatch(r"export ((?:GUM_[A-Z_]+|FOREGROUND|BACKGROUND|BORDER_FOREGROUND|BORDER_BACKGROUND))='(#[a-fA-F0-9]{6})'", line)
                if match: env[match[1]] = match[2]
        else: env.update(NO_COLOR='1', CLICOLOR='0', CLICOLOR_FORCE='0', FORCE_COLOR='0')
        if env.get('DOTS_ICONS') == 'never':
            env.update(GUM_CHOOSE_CURSOR='>', GUM_FILTER_INDICATOR='>',
                       GUM_FILTER_SELECTED_PREFIX='* ', GUM_FILTER_UNSELECTED_PREFIX='  ')
        if self.backend == 'gum':
            flags = ['gum', 'filter' if kind == 'filter' else 'choose', '--header=' + header]
            if kind == 'choose' and initial:
                flags += ['--selected=' + initial]
        else:
            flags = ['fzf', '--no-multi', '--header=' + header, '--bind=esc:abort,ctrl-c:abort']
            if not colored: flags += ['--color=bw']
            if env.get('DOTS_ICONS') == 'never': flags += ['--no-unicode']
        result = subprocess.run(flags, input=('\n'.join(choices) + '\n').encode('utf-8'),
                                stdout=subprocess.PIPE, stderr=self.stream, env=env)
        if result.returncode:
            raise SelectionEnded(130 if result.returncode in (-2, 130) else 1)
        return result.stdout.decode('utf-8').rstrip('\r\n')


class RichSelector:
    """Scoped FZF-first, token-based selection; never approves an operation."""
    def __init__(self, backend=None):
        if backend is not None:
            if backend not in ('fzf', 'gum', 'plain'):
                raise ValueError('unknown interactive backend')
            self.backend = backend
            return
        if (os.name == 'nt' or os.environ.get('TERM', 'dumb') != 'dumb') and rich_fzf_available():
            self.backend = 'fzf'
        elif (os.name == 'nt' or os.environ.get('TERM', 'dumb') != 'dumb') and shutil.which('gum') and (os.name == 'nt' or shutil.which('bash')):
            self.backend = 'gum'
        else:
            self.backend = 'plain'

    def pick(self, title, labels, multi=False, preview=None, color=False, icons=False, colors='', include_cancel=True):
        from progress import permanent_output
        if not terminal():
            raise ValueError('selection requires terminal input and output; supply explicit operands')
        if not labels:
            return []
        with permanent_output():
            if self.backend == 'fzf':
                return self.fzf(title, labels, multi, preview, color, icons, colors)
            return self.fallback(title, labels, multi, include_cancel=include_cancel)

    def fzf(self, title, labels, multi, preview, color, icons, colors, popup=False, query='',
            height=None, preview_size=55, header=None, environment=None,
            info=None, bindings=(), initial_indices=None, navigation=None,
            navigation_keys=None, hscroll=True, preview_position=None, event_selection=False,
            focus_index=None, preview_lines=None, preview_wrap=False, wrap=False,
            disabled=False, header_row=None, popup_resolved=False, sort=None, freeze_left=False,
            preview_frame=True):
        # Optional bindings are trusted controller code, never selected labels.
        indices = range(len(labels)) if initial_indices is None else list(initial_indices)
        if initial_indices is not None and (any(type(i) is not int or not 0 <= i < len(labels) for i in indices)
                                            or len(set(indices)) != len(indices)):
            raise ValueError('invalid initial selector identities')
        from config_values import value
        from fzf_config import picker_options
        import menu_popup
        appearance = menu_popup.preferences()
        size = menu_popup.viewport(environment)
        preferences,_=picker_options(value('apps.fzf',{}))
        flags = ['fzf', '--layout=reverse', '--cycle', *preferences, '--read0', '--print0', '--ansi', '--delimiter=\t',
                 '--with-nth=2..', '--no-height',
                 '--multi' if multi else '--no-multi', '--prompt=' + title + ': ',
                 '--bind=esc:abort,ctrl-c:abort', '--header=Enter: review  Esc: cancel']
        flags += ['--border=' + menu_popup.border(appearance)]
        if disabled:flags+=['--disabled','--no-sort']
        if sort is not None:flags+=['--sort' if sort else '--no-sort']
        if header_row is not None:flags+=['--header-lines=1']
        keys = 'Enter: review  Esc: cancel'
        events = {'esc': 'back', 'f1': 'help'} if navigation_keys is None else navigation_keys
        if (navigation_keys is not None or event_selection) and navigation is None:
            raise ValueError('menu navigation keys require navigation state')
        if navigation is not None:
            if (not isinstance(navigation, dict) or (multi and not event_selection) or not isinstance(events, dict) or not events
                    or any(not isinstance(key, str) or not re.fullmatch(r'[a-z0-9-]+', key)
                           or key in ('enter', 'ctrl-c') or not isinstance(action, str) or not action
                           for key, action in events.items())):
                raise ValueError('invalid menu navigation state')
            flags.remove('--bind=esc:abort,ctrl-c:abort')
            flags += ['--bind=ctrl-c:abort,enter:accept-non-empty' + (',esc:abort' if 'esc' not in events else ''),
                      '--print-query', '--expect=' + ','.join(events)]
        if freeze_left:
            flags += ['--freeze-left=1', '--tabstop=2']
        elif not hscroll:
            flags += ['--no-hscroll']
        if wrap:
            flags += ['--wrap', '--wrap-sign=']
        if preview_position not in (None, 'down', 'right'):
            raise ValueError('invalid preview position')
        if preview_lines is not None and (type(preview_lines) is not int or preview_lines < 1):
            raise ValueError('invalid preview height')
        if type(preview_wrap) is not bool:
            raise ValueError('invalid preview wrapping')
        if query:
            flags += ['--query=' + query]
        if info is not None:
            flags += ['--info=' + info]
        if multi:
            flags += ['--bind=tab:toggle+down,btab:toggle+up,ctrl-a:select-all,ctrl-d:deselect-all']
            keys += '\nTab: mark  Shift-Tab: mark/up\nCtrl-A: all matches  Ctrl-D: clear'
        if preview:
            # Preview commands contain only environment references and a numeric token.
            flags += ['--preview=' + preview[0],
                      '--preview-window=' + (preview_position or ('down' if size[0] < 100 else 'right')) + ','
                      + (str(preview_lines) if preview_lines is not None else str(preview_size) + '%')
                      + (',wrap' if preview_wrap else '')
                      + ('' if preview_frame else ',noinfo,border-none'),
                      '--bind=alt-p:toggle-preview,alt-j:preview-down,alt-k:preview-up']
            if preview[1]:
                flags += ['--bind=alt-c:execute-silent(' + preview[1] + ')+refresh-preview']
                keys += '\nAlt-C: change preview view'
            keys += '\nAlt-P: pane  Alt-J/K: scroll'
        # Trusted caller bindings may override built-in preview keys.
        flags += ['--bind=' + binding for binding in bindings]
        flags = [f for f in flags if not f.startswith('--header=')] + ['--header=' + (keys if header is None else header)]
        automatic = menu_popup.automatic_size(popup) if popup else (size[0], height or size[1])
        content = (menu_popup.content_size(labels if header_row is None else [header_row, *labels],
                    title, keys if header is None else header, size,
                    appearance if popup else dict(appearance, width='auto'), wrap, automatic)
                   if not popup_resolved and not preview and 'fit' in (appearance.get('width'), appearance.get('height')) else None)
        if popup:
            # Shared row renderers can resolve geometry before percentage columns.
            # Keep that measured size; applying fit again would move the columns.
            geometry = menu_popup.geometry(popup, dict(appearance,width='auto',height='auto') if popup_resolved else appearance,
                                           size=size, content=content)
            flags += ['--popup', geometry]
            visible_height = menu_popup.extent(menu_popup.automatic_size(geometry)[1], size[1])
        elif height is not None or appearance.get('height', 'auto') != 'auto':
            if appearance.get('height', 'auto') != 'auto':
                height = menu_popup.dimensions(appearance, (size[0], height or size[1]), size, content)[1]
            flags += ['--height=' + str(height)]
            visible_height = menu_popup.extent(height, size[1])
        else: visible_height = size[1]
        if preview and preview_lines is not None and appearance.get('height', 'auto') != 'auto':
            # Reserve selectable rows and chrome when a caller's preview was
            # sized before the user's popup-height override was applied.
            budget = max(1, visible_height - len((keys if header is None else header).splitlines()) - 7)
            flags = [re.sub(r'^(--preview-window=down,)\d+', lambda m: m[1]+str(min(preview_lines,budget)), f)
                     if f.startswith('--preview-window=down,') else f for f in flags]
        if not color:
            flags += ['--color=bw']
        else:
            colors = ','.join(part for part in (colors, menu_popup.colors(appearance)) if part)
            if colors: flags += ['--color=' + colors]
        if not icons:
            flags += ['--no-unicode']
        env = dict(os.environ)
        if environment:
            env.update(environment)
        env.update(FZF_DEFAULT_OPTS='', FZF_DEFAULT_OPTS_FILE='',
                   FZF_DEFAULT_COMMAND='', BASH_ENV='', ENV='')
        if os.name != 'nt':
            env['SHELL'] = shutil.which('bash')
        if color:
            env.pop('NO_COLOR', None)
            env.update(CLICOLOR='1', CLICOLOR_FORCE='1', FORCE_COLOR='1')
        else:
            env.update(NO_COLOR='1', CLICOLOR='0', CLICOLOR_FORCE='0', FORCE_COLOR='0')
        if preview:
            env.update(preview[2])
        if environment is not None:
            # A scoped terminal adapter must also survive preview environment
            # overlays. Keep ordinary callers' existing defaults unchanged.
            env.update(environment)
            env.update(FZF_DEFAULT_OPTS='', FZF_DEFAULT_OPTS_FILE='',
                       FZF_DEFAULT_COMMAND='', BASH_ENV='', ENV='')
        if os.name == 'nt':
            # FZF splits --with-shell on whitespace. SHELL takes the literal
            # executable path and selects FZF's profile-free PowerShell invocation.
            env['SHELL'] = native_shell()
        sys.stdout.flush()
        sys.stderr.flush()
        # Display text is inert; only the first field is an identity. NUL framing
        # preserves trusted multiline layout without changing selection tokens.
        data = b''.join((str(i) + '\t' + labels[i] + '\0').encode() for i in indices)
        if header_row is not None:data=(str(header_row)+'\0').encode()+data
        if focus_index is not None:
            if type(focus_index) is not int or focus_index not in indices:
                raise ValueError('invalid focused selector identity')
            order = list(indices)
            if query and not disabled:
                # Ask FZF's own matcher for the restored query's ordering. A
                # numeric position in the unfiltered list would focus the wrong
                # resource after fuzzy sorting. This filter has no UI/actions.
                result = subprocess.run(['fzf', '--read0', '--print0', '--ansi',
                    '--delimiter=\t', '--with-nth=2..', '--filter=' + query],
                    input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=5)
                if result.returncode not in (0, 1):
                    raise ValueError('could not restore menu selection')
                order = []
                for record in result.stdout.split(b'\0'):
                    if not record:
                        continue
                    token = record.partition(b'\t')[0]
                    if not re.fullmatch(rb'0|[1-9][0-9]*', token) or int(token) not in indices:
                        raise ValueError('invalid restored menu identity')
                    order.append(int(token))
            if focus_index in order:
                flags += ['--bind=load:pos(' + str(order.index(focus_index) + 1) + ')']
        result = subprocess.run(flags, input=data, stdout=subprocess.PIPE, stderr=sys.stderr, env=env)
        records = result.stdout.split(b'\0')
        event = None
        if navigation is not None and result.returncode in (0, 1):
            encoded_events = {key.encode(): action for key, action in events.items()}
            if len(records) < 3 or records[1] not in (b'', *encoded_events):
                raise ValueError('invalid menu navigation result')
            navigation['query'] = records[0].decode('utf-8')
            key, records = records[1], records[2:]
            if key:
                event = encoded_events[key]
                if not event_selection:
                    raise SelectionEvent(event)
        if result.returncode and event is None:
            if result.returncode in (-2, 130):
                raise SelectionEnded(130)
            raise ValueError('Interactive selector failed; no selection was accepted.')
        selected = []
        for line in records:
            if not line:
                continue
            token = line.partition(b'\t')[0]
            if not re.fullmatch(rb'0|[1-9][0-9]*', token) or int(token) >= len(labels):
                raise ValueError('selector returned an unknown resource')
            index = int(token)
            if index not in selected:
                selected.append(index)
        if not multi and len(selected) != 1:
            if selected:
                raise ValueError('selector returned multiple resources')
        if event is not None:
            raise SelectionEvent(event, selected[0] if selected else None, navigation['query'], indices=selected)
        if not selected:
            raise SelectionEnded(130)
        return selected

    def fallback(self, title, labels, multi, include_cancel=True):
        # Index prefixes disambiguate even identical sanitized display labels.
        labels = [re.sub(r'\x1b\[[0-9;]*m', '', label) for label in labels]
        selected = []
        while True:
            # Controllers with explicit Back/Cancel entries can keep their
            # first entry as the default. Escape/Ctrl-C still abort normally.
            choices = ['Cancel'] if include_cancel else []
            if multi and selected:
                choices.append('Review selected')
            mapping = {}
            for i, label in enumerate(labels):
                if i not in selected:
                    name = str(i + 1) + ': ' + label
                    choices.append(name)
                    mapping[name] = i
            if self.backend == 'gum':
                choice = Selector('gum').pick('filter', title, choices)
            elif os.name != 'nt' and shutil.which('bash'):
                choice = Selector('plain').pick('choose', title, choices, choices[0])
            else:
                print(title)
                for i, label in enumerate(choices, 1):
                    print(f'  {i}) {label}')
                answer = input('Number [1]: ').strip() or '1'
                if answer == '\x1b':
                    raise SelectionEnded(130)
                if not answer.isdecimal() or not 1 <= int(answer) <= len(choices):
                    raise ValueError('invalid selection')
                choice = choices[int(answer) - 1]
            if choice == 'Cancel':
                raise SelectionEnded(130)
            if choice == 'Review selected':
                return selected
            selected.append(mapping[choice])
            if not multi:
                return selected


def gum_confirm(header, action='Apply', cancel='Cancel'):
    """Return approval, or None when the caller should use its existing prompt.

    Capability checks happen only here, after caller-specific JSON/yes/dry-run
    handling. A failed or interrupted selector never falls through to a prompt.
    """
    if ((os.name != 'nt' and os.environ.get('TERM', 'dumb') == 'dumb')
            or not all(stream.isatty() for stream in (sys.stdin, sys.stdout, sys.stderr))
            or (os.name != 'nt' and not shutil.which('bash')) or not shutil.which('gum')):
        return None
    try:
        return Selector('gum', sys.stderr).pick(
            'choose', header, [cancel, action], cancel) == action
    except SelectionEnded as exc:
        if exc.status == 130:
            raise KeyboardInterrupt from None
        raise ValueError('confirmation selector failed; no approval received') from None
