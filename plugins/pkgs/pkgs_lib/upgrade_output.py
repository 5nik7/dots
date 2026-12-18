"""Compact human package transactions; subprocess status remains authoritative."""
from collections import deque
from contextlib import contextmanager, ExitStack
import re
import sys
import time
from urllib.parse import unquote, urlsplit

from . import streams
from .common import AKG_LABEL


PROMPT = re.compile(r'(?:(?:password|passphrase)(?: for [^\r\n]*)?\s*:\s*$|\[[yn]/[yn]\]|\[default=[^\]]+\]\s*\?\s*$|'
                    r'(?:continue|proceed|confirm|choice|enter|choose|press).*[:?]\s*$)', re.I)
ROUTINE = re.compile(r'^(?:\(?Reading |Building dependency|Calculating |Get:|Hit:|Ign:|Fetched |'
                     r'Collecting |Downloading |Using cached |Requirement already |'
                     r'Resolved |Prepared |Installed |Nothing to upgrade|\s*\d+%)')
ERROR = re.compile(r'^(?:npm (?:error|ERR!)\s*|E:\s*|dpkg(?:-deb)?:\s*(?:fatal )?error\b[: ]*|(?:error|fatal|failed)\b[: ]*)', re.I)
WARNING = re.compile(r'^(?:npm (?:warn|WARN)\s*|W:\s*|warning\b[: ]*|warn\b[: ]*)', re.I)
APT_DEPENDENCY = re.compile(r'^[a-z0-9][a-z0-9.+-]*(?::[a-z0-9-]+)?\s*:\s+'
                            r'(?:Depends|Pre-?Depends|Breaks|Conflicts):\s+\S')
AKG_STEP = re.compile(r'\[(\d{1,9})/(\d{1,9})\]\s+(Unpack|Configure|Trigger|Remove|Purge)'
                      r'\s+([a-zA-Z0-9][a-zA-Z0-9+.:_~-]*)')
AKG_PHASES = {'Unpack': 'Unpacking', 'Configure': 'Configuring', 'Trigger': 'Running triggers',
              'Remove': 'Removing', 'Purge': 'Purging'}
AKG_SCRIPTS = 'These akgur packages run scripts on install or removal:'
AKG_SCRIPT_ROW = re.compile(r'[\w+.:~-]+ \((?:preinst|postinst|prerm|postrm)(?:, (?:preinst|postinst|prerm|postrm))*\)')
STAGES = {'install': 'Installing', 'upgrade': 'Upgrading', 'uninstall': 'Removing'}
NPM_NOTICES = re.compile(r'^npm warn (?:using --force Recommended protections disabled\.|'
                        r'install-scripts \.npmrc allow-scripts setting is being ignored because '
                        r'--allow-scripts was passed on the command line)$', re.I)
UV_HARDLINK_NOTICE = (
    'warning: Failed to hardlink files; falling back to full copy. This may lead to degraded performance.',
    'If the cache and target directories are on different filesystems, hardlinking may not be supported.',
    'If this is intentional, set `export UV_LINK_MODE=copy` or use `--link-mode=copy` to suppress this warning.',
)
BUNDLER_PERMISSION = re.compile(
    r'WARNING:  (?:MIT\.txt|bundler\.gemspec|exe/bundler?|lib/bundler\.rb|'
    r'lib/(?:bundler|rubygems)/(?:\.?[\w-][\w.+-]*/)*\.?[\w-][\w.+-]*) is not world-readable')
GEMSPEC_HELP = 'WARNING:  See https://guides.rubygems.org/specification-reference/ for help'
PIP_CONFLICT = ("pip's dependency resolver does not currently take into account all the packages "
                'that are installed. This behaviour is the source of the following dependency conflicts.')
PIP_CONFLICT_ROW = re.compile(r'^\S+ \S+ requires .+, (?:which is not installed\.|'
                              r'but you have .+ which is incompatible\.)$')
PACKAGE_FIELDS = {'Installed', 'Removed', 'Updated', 'Failed', 'Remove',
                  'Scripts', 'Scripts ran', 'Scripts blocked', 'Scripts current'}


def package_color(cfg):
    from .presentation import styles
    return styles()['package']


def enabled(args, cfg):
    return not args.dry_run and not getattr(args, 'json', False) and streams.styled(cfg, sys.stdout)


def renderer(cfg, stream):
    from .reports import report
    return report(explicit=cfg.get('_explicit_color'), fallback=cfg.get('color', 'auto'), stream=stream)


def header(args, cfg):
    """Print once before progress, including detailed dry runs."""
    if cfg.get('output') == 'raw' or getattr(args, 'json', False): return
    ui = renderer(cfg, sys.stdout)
    if ui: ui.ui.header()


def heading(cfg, backend=None, *, action='upgrade'):
    title = action.capitalize()+' packages'
    ui = renderer(cfg, sys.stdout)
    if ui:
        ui.heading(title)
        if backend is not None: ui.field('Scope', backend.scope)
    else:
        print(title)
        if backend is not None: print('  Scope: '+backend.scope)
    sys.stdout.flush()


def packages(cfg, label, names, *, placeholder=False):
    """Show selected identities once, without inventory queries or log parsing."""
    names = tuple(dict.fromkeys(names))
    value = ', '.join(names)
    if not value: return
    ui = renderer(cfg, sys.stdout)
    if ui and label in PACKAGE_FIELDS:
        spans = []
        for name in names:
            if spans: spans.append((', ', None))
            identity, separator, status = name.partition(' (exit ') if label == 'Failed' else (name, '', '')
            spans.append((identity, ui.styles['muted'] if placeholder else package_color(cfg)))
            if separator: spans.append((separator+status, None))
        ui.ui.detail_spans(label, spans, label_width=11)
    elif ui: ui.field(label, value, 'manager' if label == 'Manager' else 'identity')
    else: print('  '+label+': '+value)
    sys.stdout.flush()


class AptPackageProgress:
    """Measure archive requests and dpkg operations against APT's transaction plan."""
    def __init__(self):
        self.total = 0
        self.archive_count = 0
        self.archives = set()
        self.operations = set()

    def observe(self, text, work):
        if not self.total:
            summary = (re.fullmatch(r'(\d{1,9}) upgraded, (\d{1,9}) newly installed, (\d{1,9}) to remove and \d+ not upgraded\.?', text)
                       or re.fullmatch(r'Upgrading: (\d{1,9}), Installing: (\d{1,9}), Removing: (\d{1,9}), Not Upgrading: \d+', text))
            if summary:
                upgraded, installed, removed = map(int, summary.groups())
                self.archive_count = upgraded + installed
                # Count archive requests, unpack/configure/remove operations,
                # and three checkpoints: plan, available archives, command exit.
                self.total = 3 * self.archive_count + removed + 3
                work.credit(1, self.total)
            return
        request = re.match(r'^Get:(\d{1,9})\s', text)
        if request and len(self.archives) < self.archive_count:
            self.archives.add(request[1])
            work.credit(1 + len(self.archives), self.total)
            return
        archives_ready = self.archive_count + 2
        if re.match(r'^Fetched \d', text):
            work.credit(archives_ready, self.total)
            return
        event = re.match(r'^(Unpacking|Setting up|Removing) ([a-z0-9][a-z0-9+.:~-]*) \(', text)
        if event and archives_ready + len(self.operations) < self.total - 1:
            self.operations.add(event.groups())
            work.credit(archives_ready + len(self.operations), self.total)


class Output:
    """Keep bounded diagnostics and a failure tail, without storing full logs."""
    def __init__(self, manager, cfg, progress=None, *, action='upgrade'):
        self.manager, self.cfg, self.progress = manager, cfg, progress
        self.action = action
        self.default_stage = STAGES[action]
        self.errors, self.warnings = [], []
        self.tail = deque(maxlen=3)
        self.extra = 0
        self.pause = None
        self.authentication_pause = None
        self.mirror_sync = False
        self.uv_notice_advice = {}
        self.bundler_validation = None
        self.updated = None
        self.failed, self.partial_result, self.target = [], False, ''
        if manager == 'npm' and action in ('install', 'upgrade'):
            from .npm_scripts import Pending
            self.pending = Pending()
        else: self.pending = None
        self.stage, self.package = self.default_stage, ''
        self.transferred, self.total = 0, 0
        self.last_activity = time.monotonic()
        self.partial_seen = ''
        from .presentation import styles
        self.styles = styles()
        self.package_style = self.styles['package']
        self.conflicts = False
        self.conflict_rows = False
        self.pip_steps = False
        self.command_active = False
        self.success_extra = 0
        self.native_done, self.native_total = 0, 0
        self.command_work = None
        self.apt_packages = None
        self.count_pacman = False
        self.apt_program = ''
        self.apt_phase = ''
        self.akg = False
        self.akg_label = None
        self.apt_dependency = ''
        self.apt_extra_dependencies = 0

    def begin_bundler_validation(self):
        self.bundler_validation = BundlerValidation()

    def finish_bundler_validation(self, rc):
        if not rc:
            self.bundler_validation = None
            self.tail.clear()  # A later recipe failure has its own native output.

    def begin_command(self):
        """Collect pip diagnostics until the command's real exit status is known."""
        if self.manager != 'pip': return
        self.pip_steps = self.command_active = True
        self.command_errors, self.command_warnings = [], []
        self.command_extra = 0
        self.conflict_rows = False
        self.tail.clear()

    def end_command(self, rc):
        if not self.command_active: return
        rows = self.command_errors if rc else self.command_errors+self.command_warnings
        target = self.errors if rc else self.warnings
        extra = self.command_extra
        for value in rows:
            if value in target: continue
            if len(target) < 2: target.append(value)
            else: extra += 1
        if rc: self.extra += extra
        else: self.success_extra += extra
        self.command_active = self.conflict_rows = False

    def begin(self, command=None):
        self.stage, self.package = self.default_stage, self.target
        self.uv_notice_advice.clear()
        argv = command or []
        if argv and argv[0].rsplit('/', 1)[-1] == 'sudo':
            argv = argv[2:] if argv[1:2] in (['-n'], ['--non-interactive']) else argv[1:]
        program = re.split(r'[/\\]', argv[0])[-1] if argv else ''
        self.akg = self.manager == 'apt' and program == 'akg'
        if self.akg:
            self.akg_label = [(text, self.styles[role] if role else None) for text, role in AKG_LABEL]
        counted = self.command_work is not None and self.action == 'upgrade'
        self.apt_program = (program if self.manager == 'apt' and self.action == 'upgrade'
                            and program in ('apt', 'apt-get', 'pkg') else '')
        self.apt_packages = AptPackageProgress() if counted and self.apt_program else None
        self.count_pacman = counted and self.manager == 'pacman' and program in ('pacman', 'pkg')
        self.apt_phase = 'repositories' if self.apt_program == 'pkg' else ''
        self.apt_dependency = ''
        self.apt_extra_dependencies = 0
        if self.pending: self.pending.begin(command)
        self.transferred, self.total = 0, 0
        self.native_done, self.native_total = 0, 0
        self.last_activity = time.monotonic()
        self.partial_seen = ''
        if self.manager == 'go' and command and command[:2] == ['go', 'install']:
            target = command[-1].partition('@')[0]
            if re.fullmatch(r'[A-Za-z0-9_.~+/-]+', target):
                self.package = re.sub(r'/v[2-9][0-9]*$', '', target).rsplit('/', 1)[-1]
                self.stage = 'Installing'
        if (self.manager == 'winget' and command and
                re.split(r'[/\\]', command[0])[-1].lower() in ('winget', 'winget.exe') and '--id' in command):
            index = command.index('--id')+1
            if index < len(command) and re.fullmatch(r'[A-Za-z0-9_.+-]+', command[index]):
                self.package = command[index]
        self.tick()

    def pip_stage(self, text):
        """Use native events; never infer bytes or assume a silent build is hung."""
        if self.manager != 'pip': return False
        transferred = re.fullmatch(r'Progress ([0-9]{1,20}) of ([0-9]{1,20})', text)
        if transferred:
            self.stage = 'Downloading'
            self.transferred, self.total = map(int, transferred.groups())
            return True
        package = re.match(r'(?:Collecting|Requirement already satisfied:)\s+([A-Za-z0-9_.-]+)', text)
        if package:
            self.package = package[1]; self.stage = 'Resolving'
        elif text.startswith(('Downloading ', 'Resuming download ')):
            token = text.split()[1 if text.startswith('Downloading ') else 2]
            # Display the filename only, never URL credentials or query strings.
            try: name = urlsplit(token).path.rsplit('/', 1)[-1]
            except ValueError: return False
            if re.fullmatch(r'[A-Za-z0-9_.+-]+', name):
                self.package = re.split(r'-(?=\d)', name, maxsplit=1)[0]
            self.stage = 'Downloading'
        elif text.startswith('Installing build dependencies'): self.stage = 'Build dependencies'
        elif text.startswith(('Getting requirements to build', 'Preparing metadata')): self.stage = 'Preparing'
        elif text.startswith(('Building wheel', 'Running setup.py')):
            self.stage = 'Building'
            match = re.search(r'(?:Building wheel for|Running setup.py.*for)\s+([A-Za-z0-9_.-]+)', text)
            if match: self.package = match[1]
        elif text.startswith(('Installing collected packages', 'Successfully installed')): self.stage = 'Installing'; self.package = ''
        elif 'Retrying' in text: self.stage = 'Retrying'
        elif text.startswith('INFO: pip is '): self.stage = 'Resolving'
        else: return False
        self.transferred, self.total = 0, 0
        return True

    def apt_stage(self, text):
        """Observe pkg's native phases without exposing its mirror probe list."""
        if self.apt_program != 'pkg': return False
        if text in ('Checking availability of current mirror:', 'Testing the available mirrors:'):
            self.apt_phase, self.stage = 'mirrors', 'Checking mirrors'
        elif self.apt_phase == 'mirrors' and (
                text.startswith(('Picking mirror: ', '[*] ')) or
                text.startswith('No mirror or mirror group selected.')):
            self.stage = 'Checking mirrors'
        elif (re.match(r'^(?:[0-9]+ packages? can be upgraded\.|All packages are up to date\.)', text) or
              text.startswith(('Calculating upgrade', 'The following packages', 'Upgrading:', 'Summary:'))):
            self.apt_phase, self.stage = 'upgrade', 'Upgrading'
        elif self.apt_phase in ('mirrors', 'repositories') and text.startswith(
                ('Hit:', 'Get:', 'Ign:', 'Fetched ', 'Reading package lists')):
            self.apt_phase, self.stage = 'repositories', 'Updating repositories'
        else: return False
        self.package = ''
        return True

    def partial(self, text):
        text = streams.ESCAPES.sub('', text).strip()
        if text and text != self.partial_seen and (self.apt_stage(text) or self.pip_stage(text)):
            self.partial_seen = text
            self.last_activity = time.monotonic()
            self.tick()

    def akg_stage(self, text):
        """akg emits a one-based step as each operation starts on captured stderr."""
        step = AKG_STEP.fullmatch(text)
        if step:
            index, total = int(step[1]), int(step[2])
            if not 1 <= index <= total: return False
            self.stage, self.package = AKG_PHASES[step[3]], step[4]
            self.native_done, self.native_total = index - 1, total
            if self.command_work is not None and self.action == 'upgrade' and step[3] in ('Unpack', 'Configure'):
                # Leave command completion to the runner, including any triggers.
                done = self.native_done + (total if step[3] == 'Configure' else 0)
                self.command_work.credit(done, 2 * total + 1)
            return True
        if text.startswith('akg: updating '):
            self.stage = 'Updating repositories'
        elif text.startswith('Need to download '):
            self.stage = 'Downloading'
        elif re.fullmatch(r'\d+ package\(s\):', text):
            self.stage = 'Preparing packages'
        else: return False
        self.package = ''
        self.native_done, self.native_total = 0, 0
        return True

    def akg_line(self, text, ending):
        """Preserve source and script notices even on successful unattended runs."""
        text = streams.akg_message(text)
        if ending and self.akg_stage(text):
            self.tick()
            return ''
        if text.startswith('fail '):
            # A single failed index can still mean a successful native command.
            return 'W: Repository refresh failed: ' + text[5:]
        if text.startswith('akg: ') and 'and in akgur: using ' in text:
            return 'W: ' + text[5:]
        if text == AKG_SCRIPTS or AKG_SCRIPT_ROW.fullmatch(text) or text.endswith('  (unused dependency/dependent)'):
            from .workflows import pause
            with pause():
                ui = renderer(self.cfg, sys.stderr)
                if ui: ui.text(text, 'warning')
                else: print(text, file=sys.stderr, flush=True)
            return ''
        return text

    def npm_stage(self, text):
        """Summarize native events without displaying URLs or script commands."""
        if self.manager != 'npm': return False
        identity = r'(?:@[A-Za-z0-9_.~-]+/)?[A-Za-z0-9_.~-]+'
        script = re.match(r'npm (?:info|notice) run ('+identity+r')@\S+ (preinstall|install|postinstall|prepare)(?:\s|$)', text)
        if script:
            self.package = script[1]
            self.stage = 'Script '+script[2]
            if re.search(r'\{\s*code:\s*0,', text[script.end():]): self.stage = 'Script finished'
            return True
        if not text.startswith('npm http '): return False
        self.package = ''
        if re.search(r'\battempt \d+ failed\b', text): self.stage = 'Retrying'; return True
        match = re.search(r'https?://\S+', text)
        self.stage = 'Fetching'
        if not match: return True
        try: path = unquote(urlsplit(match[0]).path)
        except ValueError: return True
        if '/security/audits/' in path: self.stage = 'Auditing'; return True
        archive = '/-/' in path or path.endswith(('.tgz', '.tar.gz'))
        self.stage = 'Cached' if text.startswith('npm http cache ') else 'Fetched' if archive else 'Metadata'
        status = re.match(r'npm http fetch \S+ ([0-9]{3})\b', text)
        if status and int(status[1]) >= 400: self.stage = 'Fetch failed'
        parts = path.split('/-/')[0].strip('/').split('/')
        name = '/'.join(parts[-2:]) if len(parts)>1 and parts[-2].startswith('@') else parts[-1]
        if archive and '/-/' not in path:
            name = re.split(r'-(?=\d)', name, maxsplit=1)[0]
            name = re.sub(r'\.(?:tgz|tar\.gz)$', '', name)
        if re.fullmatch(identity, name): self.package = name
        return True

    def native_stage(self, text):
        """Identify packages only from known native transaction events."""
        match = None
        if self.manager == 'apt':
            verb = 'Removing' if self.action == 'uninstall' else '(?:Unpacking|Setting up)'
            match = re.match(verb+r' ([a-z0-9][a-z0-9+.:~-]*)\s+\(', text)
        elif self.manager in ('pacman', 'paru', 'yay'):
            verb = 'removing' if self.action == 'uninstall' else '(?:installing|upgrading)'
            counted = re.match(r'\(\s*(\d{1,9})/(\d{1,9})\) '+verb+r' ([A-Za-z0-9@_+.-]+)(?:\.\.\.|\s|$)', text)
            if counted:
                index, total = int(counted[1]), int(counted[2])
                self.native_done, self.native_total = (index - 1, total) if 1 <= index <= total else (0, 0)
                if self.count_pacman and self.native_total:
                    self.command_work.credit(self.native_done, self.native_total)
                self.package = counted[3].removesuffix('...')
                self.stage = 'Removing' if self.action == 'uninstall' else 'Installing'
                return True
        elif self.manager == 'pip' and self.action == 'uninstall':
            match = re.match(r'Found existing installation: ([A-Za-z0-9_.-]+)\s', text)
        if not match: return False
        self.package = match[1].removesuffix('...')
        self.stage = 'Removing' if self.action == 'uninstall' else 'Installing'
        return True

    def tick(self, now=None):
        if self.progress is None or self.pause is not None: return
        now = time.monotonic() if now is None else now
        quiet = max(0, int(now-self.last_activity))
        label = ' · '
        if quiet >= 15 and self.manager in ('pip', 'npm', 'go'): label += f'{quiet//60}:{quiet%60:02d} · '
        if self.stage == 'Downloading' and (self.total or self.transferred):
            def amount(size):
                return f'{size/1048576:.1f}MiB' if size >= 1048576 else f'{size/1024:.0f}KiB'
            if self.total:
                label += 'Downloading '+amount(self.transferred)+'/'+amount(self.total)
            else: label += 'Downloaded '+amount(self.transferred)
        else: label += self.stage
        spans = list(self.akg_label) if self.akg else [(self.manager, self.styles['manager'])]
        spans.append((label, self.styles['progress']))
        if self.package: spans += [(' · ', self.styles['progress']), (self.package, self.package_style)]
        if self.stage == 'Downloading' and self.total:
            completed, total = min(self.transferred, self.total), self.total
        elif self.native_total:
            completed, total = self.native_done, self.native_total
        else:
            completed, total = 0, 0
        self.progress.update_spans(spans, completed, total)

    @contextmanager
    def authenticating(self):
        from .workflows import pause
        with ExitStack() as held:
            held.enter_context(pause())
            self.authentication_pause = held
            try:
                yield
            finally:
                self.authentication_pause = None

    def prompt(self, text, stream, ending=''):
        # Stop transient progress until the command finishes so it cannot obscure input.
        if self.pause is None:
            if self.authentication_pause is not None:
                # The native auth pause already owns the stopped renderer.
                # Keep that pause for subsequent prompts in the same workflow.
                self.pause = self.authentication_pause.pop_all()
            else:
                from .workflows import pause
                self.pause = pause()
                self.pause.__enter__()
        ui = renderer(self.cfg, stream)
        if ui and ending: ui.text(text, 'warning')
        elif ui: ui.prompt(text)
        else: stream.write(text+ending); stream.flush()

    def close(self):
        if self.pause is not None:
            self.pause.__exit__(None, None, None)
            self.pause = None

    def line(self, text, ending, stream):
        text = text.strip()
        if not text: return
        self.last_activity = time.monotonic()
        self.partial_seen = ''
        if self.akg:
            text = self.akg_line(text, ending)
            if not text: return
        if self.pending and self.pending.observe(text): return
        if ending and self.apt_packages and self.command_work is not None:
            self.apt_packages.observe(text, self.command_work)
        if ending and self.bundler_validation and stream is sys.stderr and self.bundler_validation.observe(text):
            return
        if ending and self.manager == 'npm' and re.match(r'^npm warn deprecated\b', text, re.I):
            return  # Available in raw output; never inflate diagnostic counts/tails.
        if ending and self.manager == 'npm' and NPM_NOTICES.fullmatch(text): return
        if ending and self.manager == 'uv-tool' and self.action == 'upgrade':
            # The last advice line is also used by other uv warnings.
            advice = self.uv_notice_advice.pop(stream, ())
            if text == UV_HARDLINK_NOTICE[0]:
                self.uv_notice_advice[stream] = UV_HARDLINK_NOTICE[1:]
                return
            if advice and text == advice[0]:
                if len(advice) > 1:
                    self.uv_notice_advice[stream] = advice[1:]
                return
        if ending and self.manager == 'pip':
            if text.removeprefix('ERROR: ') == PIP_CONFLICT:
                self.conflicts = self.conflict_rows = True
                return
            if self.conflict_rows and PIP_CONFLICT_ROW.fullmatch(text): return
            self.conflict_rows = False
        if self.manager == 'apt' and ('File has unexpected size' in text or 'Mirror sync in progress' in text):
            self.mirror_sync = True
        if not PROMPT.search(text) and self.apt_stage(text):
            self.tick()
            return
        if not ending or PROMPT.search(text):
            self.prompt(text, stream, ending)
            return
        if self.apt_program and APT_DEPENDENCY.match(text):
            # The package relation and APT's final error can arrive on different pipes.
            if not self.apt_dependency: self.apt_dependency = text
            elif self.apt_dependency != text: self.apt_extra_dependencies += 1
            return
        # Don't repeat akg's index warnings or successful probes as failure context.
        if not self.akg or not (WARNING.match(text) or text.startswith('ok ')):
            if not self.tail or self.tail[-1] != text: self.tail.append(text)
        event = self.pip_stage(text) or self.npm_stage(text) or self.native_stage(text)
        if event: self.tick()
        error, warning = ERROR.match(text), WARNING.match(text)
        if error or warning:
            value = text[(error or warning).end():].strip() or text
            if self.target: value = self.target+': '+value
            # npm repeats its code and advice around the useful registry diagnostic.
            if re.fullmatch(r'(?:code )?E?\d+', value) or value.startswith(('Note that you can also install', 'A complete log of this run')):
                return
            rows = ((self.command_errors if error else self.command_warnings) if self.command_active
                    else self.errors if error else self.warnings)
            if value not in rows:
                if error and self.apt_program and value.startswith('Unmet dependencies.'):
                    rows.insert(0, value)
                    if len(rows) > 2:
                        rows.pop()
                        self.extra += 1
                elif len(rows) < 2: rows.append(value)
                elif self.command_active: self.command_extra += 1
                else: self.extra += 1
        elif self.progress is not None and not event:
            if self.akg or self.manager in ('pip', 'npm', 'go', 'winget') or self.apt_phase in ('mirrors', 'repositories'):
                self.tick(); return
            self.package = ''
            self.stage = ('Removing' if self.action == 'uninstall' else
                     'Downloading' if re.search(r'^(?:Get:|Downloading|Fetching)', text) else
                     'Installing' if re.search(r'^(?:Unpacking|Setting up|Installing|Successfully)', text) else
                     'Checking' if ROUTINE.match(text) else self.default_stage)
            self.tick()

    def result(self, rc, *, skipped=0, unchanged=False, names=()):
        self.close()
        status = 'failed (exit '+str(rc)+')' if rc else 'unchanged' if unchanged else 'complete'
        suffix = ' · '+str(skipped)+' skipped' if skipped else ''
        ui = renderer(self.cfg, sys.stdout)
        if ui:
            role = 'error' if rc else 'muted' if unchanged else 'success'
            ui.ui.detail_spans(self.akg_label or self.manager, [(status, ui.styles[role]), (suffix, ui.styles['skipped'])],
                               label_width=11, label_code=ui.styles['manager'])
        else:
            label = ''.join(text for text, _ in self.akg_label) if self.akg_label else self.manager
            print('  '+label+': '+status+suffix)
        sys.stdout.flush()
        if not rc and not unchanged and self.action in ('install', 'uninstall'):
            packages(self.cfg, 'Installed' if self.action == 'install' else 'Removed', names)
        if (not rc or self.partial_result) and not unchanged and self.action == 'upgrade':
            packages(self.cfg, 'Updated', self.updated if self.updated else
                     ['unavailable' if self.updated is None else 'none'], placeholder=not self.updated)
        if self.failed:
            packages(self.cfg, 'Failed', [name+' (exit '+str(code)+')' for name, code in self.failed])
        if self.pending: self.pending.result(self.cfg)
        fallback = (['--raw shows full failure output.'] if self.pip_steps else list(self.tail)[-2:]) if rc else []
        warnings = list(self.warnings)
        extra = self.extra + (self.success_extra if not rc else 0)
        details = self.errors or fallback
        if rc and self.apt_dependency:
            details = [self.apt_dependency, *self.errors[:1]]
            extra += self.apt_extra_dependencies + max(0, len(self.errors)-1)
        messages = [(s, 'error') for s in details]
        if rc and self.bundler_validation:
            restored = [sample for sample in self.bundler_validation.samples if sample not in warnings][:2-len(warnings)]
            warnings.extend(restored)
            extra += self.bundler_validation.count - len(restored)
        if not (rc and self.pip_steps): messages += [(s, 'warning') for s in warnings]
        if self.conflicts:
            messages.append(('dependency conflicts; run python -m pip check', 'warning'))
        if rc and self.mirror_sync:
            retry = 'pkgs upgrade' if self.action == 'upgrade' else 'retry the '+self.action
            messages = [('Repository metadata is inconsistent (mirror sync). Retry pkgs refresh later, then '+retry+'.', 'error')]
        error_ui = renderer(self.cfg, sys.stderr)
        for message, role in messages:
            if error_ui: error_ui.row([(self.manager, 'manager'), (': ', 'value'), (message, role)])
            else: print('  '+self.manager+': '+message, file=sys.stderr)
        if extra:
            text = self.manager+': '+str(extra)+' more diagnostic lines; --raw shows full output.'
            if error_ui: error_ui.row([(self.manager, 'manager'), (text[len(self.manager):], 'muted')])
            else: print('  '+text, file=sys.stderr)


class BundlerValidation:
    """Hold only enough Termux Bundler packaging notices for a failed self-update."""
    def __init__(self):
        self.samples = []
        self.count = 0
        self.permissions = False
        self.other_warning = False

    def observe(self, text):
        if BUNDLER_PERMISSION.fullmatch(text):
            self.permissions = True
        elif text == GEMSPEC_HELP:
            standalone = self.permissions and not self.other_warning
            self.permissions = self.other_warning = False
            if not standalone: return False
        else:
            if WARNING.match(text) or ERROR.match(text): self.other_warning = True
            self.permissions = False
            return False
        self.count += 1
        message = text.removeprefix('WARNING:  ')
        if len(self.samples) < 2 and message not in self.samples: self.samples.append(message)
        return True
