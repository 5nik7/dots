"""Bounded streaming presentation; the runner owns status, never the formatter."""
import codecs
from contextlib import ExitStack
import os
import queue
import re
import signal
import subprocess
import sys
import threading
from .common import clean

ESCAPES = re.compile(r'\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-_])')
APT_SCRIPT_WARNING = 'WARNING: apt does not have a stable CLI interface. Use with caution in scripts.'
AKG_URL = re.compile(r'\bhttps?://\S+', re.I)


def akg_message(text):
    """Keep repository diagnostics useful without printing credentials or query strings."""
    return AKG_URL.sub(lambda m: '<URL>:' if m[0].endswith(':') else '<URL>', text)


# Only recognizable manager output can end the pause for a direct sudo command.
# sudo/PAM may emit notices or retry authentication before starting the manager.
SYSTEM_ACTIVITY = {
    'apt': (('apt', 'apt-get'), re.compile(
        r'^(?:Reading package lists|Building dependency tree|Calculating upgrade|(?:Get|Hit):\d+ |Unpacking |Setting up )')),
    'pacman': (('pacman',), re.compile(
        r'^(?::: (?:Synchronizing package databases|Starting full system upgrade|Processing package changes)|\(\s*\d+/\d+\) )')),
    'dnf': (('dnf', 'dnf5'), re.compile(
        r'^(?:Updating and loading repositories|Repositories loaded\.|Dependencies resolved\.|Downloading Packages:|Running transaction|Upgrading:|Installing:)')),
    'xbps': (('xbps-install', 'xbps-remove'), re.compile(
        r'^(?:\[\*\] Updating repository|Transaction (?:starts|successfully finished)|\S+: (?:updating to|unpacking|installing|removing) )')),
}


def styled(cfg, stream):
    return cfg.get('output') != 'raw' and (cfg.get('output') == 'styled' or stream.isatty() or
                                           os.environ.get('DOTS_MENU_CAPTURE') == '1')


class Formatter:
    def __init__(self, stream, cfg, observer=None, *, resume_progress=None, program=None):
        self.stream, self.pending = stream, ''
        self.observer = observer
        self.resume_progress = resume_progress
        self.after_cr = False
        self.manager = cfg.get('_manager')
        self.akg = self.manager == 'apt' and program == 'akg'
        self.truncated = False
        self.decoder = codecs.getincrementaldecoder('utf-8')('replace')
        self.ui = None
        if styled(cfg, stream):
            try:
                from .reports import report
                self.ui = report(explicit=cfg.get('_explicit_color'), fallback=cfg.get('color','auto'), stream=stream)
            except (ImportError, OSError, ValueError): pass

    def emit(self, text, ending=''):
        text = re.sub(r'[\x00-\x08\x0b-\x1f\x7f-\x9f]', '', ESCAPES.sub('', text)).replace('\t', '    ')
        if (self.resume_progress and ending and self.observer.pause is None
                and SYSTEM_ACTIVITY[self.manager][1].match(text)):
            self.resume_progress()
            self.resume_progress = None
        if self.manager in (None, 'auto', 'apt') and text == APT_SCRIPT_WARNING: return
        if self.observer is not None:
            self.observer.line(text, ending, self.stream)
            return
        if self.akg:
            text = akg_message(text)
        role = ('error' if re.search(r'^(?:E:|ERR\b|error\b|fatal\b|failed\b)', text, re.I) else
                'warning' if re.search(r'^(?:W:|warn|skip)', text, re.I) else
                'success' if re.search(r'^(?:success|complete|installed\b|up.to.date)', text, re.I) else 'value')
        if self.akg:
            if text.lstrip().startswith('fail '): role = 'warning'
            elif text.lstrip().startswith('ok '): role = 'success'
            elif text.startswith('akg: updating '): role = 'identity'
            elif text == 'akg: all repositories failed': role = 'error'
        markers = {'apt': r'^(?:Get:|Hit:|Unpacking |Setting up )', 'pacman': r'^(?:::|\(\d+/\d+\))',
                   'paru': r'^(?:::|\(\d+/\d+\))', 'yay': r'^(?:::|\(\d+/\d+\))',
                   'npm': r'^(?:added |changed |removed |npm )', 'pip': r'^(?:Collecting |Downloading |Installing |Requirement )',
                   'uv-tool': r'^(?:Resolved |Prepared |Installed |Updated )', 'go': r'^(?:go: |Upgrading |Binary\s)',
                   'gem': r'^(?:Fetching |Building |Successfully )', 'dnf': r'^(?:Upgrading:|Installing:|Downloading )',
                   'xbps': r'^(?:Updating |Installing |Unpacking )'}
        if role == 'value' and any(re.search(pattern,text) for name,pattern in markers.items() if self.manager in (None,'auto',name)):
            role = 'identity'
        if self.ui and (role != 'value' or self.ui.styles[role] != '0;39'):
            text = self.ui.ui.paint(text, self.ui.styles[role])
        # A child may disable ONLCR on the controlling terminal while it runs.
        self.stream.write(text + ('\r\n' if ending == '\n' and self.stream.isatty() else ending))
        self.stream.flush()

    def feed(self, chunk, final=False):
        decoded = self.decoder.decode(chunk, final=final)
        if self.truncated:
            # Never print an unrecognizable URL suffix after a long akg line.
            end = re.search(r'[\r\n]', decoded)
            if not end: return
            decoded = decoded[end.end():]
            self.truncated = False
        if decoded:
            if self.after_cr and decoded.startswith('\n'): decoded = decoded[1:]
            self.after_cr = False
        self.pending += decoded
        while True:
            found = re.search(r'[\r\n]', self.pending)
            if not found: break
            line, self.pending = self.pending[:found.start()], self.pending[found.end():]
            if found.group() == '\r':
                if self.pending.startswith('\n'): self.pending = self.pending[1:]
                elif not self.pending: self.after_cr = True
            self.emit(line, '\n')
        if final:
            self.pending = re.sub(r'\x1b(?:\[[0-?]*[ -/]*|\][^\x07]*)?$', '', self.pending)
        if len(self.pending) > 8192 or final: self.flush_partial(final=final)

    def flush_partial(self, final=False):
        # Do not emit an incomplete terminal escape sequence.
        if not final and self.manager in (None, 'auto', 'apt') and APT_SCRIPT_WARNING.startswith(self.pending): return
        if self.akg and not final and len(self.pending) > 8192:
            self.truncated = True
            self.emit(self.pending[:8192] + '…', '\n')
            self.pending = ''
            return
        if (self.observer is not None or self.akg) and not final and len(self.pending) <= 8192:
            from .upgrade_output import PROMPT
            if self.observer is not None: self.observer.partial(self.pending)
            if not PROMPT.search(akg_message(self.pending) if self.akg else self.pending): return
        if self.pending and '\x1b' not in ESCAPES.sub('', self.pending):
            self.emit(self.pending, '\n' if self.observer is not None and (final or len(self.pending)>8192) else '')
            self.pending = ''
        elif len(self.pending) > 8192:
            self.emit(self.pending.replace('\x1b', ''))
            self.pending = ''


def filter_stdin(cfg):
    source = getattr(sys.stdin, 'buffer', sys.stdin)
    target = getattr(sys.stdout, 'buffer', sys.stdout)
    formatter = Formatter(sys.stdout, cfg)
    while True:
        chunk = source.read1(4096) if hasattr(source, 'read1') else source.read(4096)
        if not chunk: break
        if isinstance(chunk, str): chunk = chunk.encode()
        if cfg.get('output') == 'raw':
            try: target.write(chunk)
            except TypeError: target.write(chunk.decode('utf-8', 'replace'))
            target.flush()
        else: formatter.feed(chunk); formatter.flush_partial()
    if cfg.get('output') != 'raw': formatter.feed(b'', final=True)
    return 0


def pip_progress_environment(command, environment):
    """Only the native interpreter's pip install receives compact byte events."""
    if command[:4] != [sys.executable, '-m', 'pip', 'install']: return
    environment.setdefault('PYTHONUNBUFFERED', '1')
    if 'PIP_PROGRESS_BAR' in environment: return
    from importlib import metadata
    try:
        match = re.match(r'^(\d+)\.(\d+)', metadata.version('pip'))
        if match and tuple(map(int, match.groups())) >= (25, 1): environment['PIP_PROGRESS_BAR'] = 'raw'
    except (metadata.PackageNotFoundError, ValueError, OSError): pass


def npm_progress_environment(command, environment):
    """Request native activity only inside the compact transaction observer."""
    if os.path.basename(command[0]).lower() not in ('npm', 'npm.cmd', 'npm.exe'): return
    if any(key.lower() == 'npm_config_loglevel' for key in environment): return
    # Native CLI flags take precedence; do not rewrite literal recipe argv.
    environment['npm_config_loglevel'] = 'info'


def run(command, cfg, *, unattended=False, env=None, data=False):
    command = list(command)
    if os.name == 'nt':
        tty = sys.stdin if sys.stdin.isatty() else None
    else:
        try: tty = open('/dev/tty', 'r')
        except OSError: tty = None
    terminal_state = None
    if tty is not None and os.name != 'nt':
        try:
            import termios
            try: terminal_state = termios.tcgetattr(tty)
            except termios.error: pass
        except (ImportError, OSError): pass
    program = os.path.basename(command[0]) if os.name == 'posix' else None
    sudo = program == 'sudo'
    if sudo and tty is None and command[1:2] not in (['-n'], ['--non-interactive']):
        command.insert(1, '-n')
    stdin = tty if tty else subprocess.DEVNULL
    stdout = sys.stderr if data else sys.stdout
    environment = dict(os.environ, **(env or {}))
    capture = styled(cfg, stdout) or styled(cfg, sys.stderr)
    observer = cfg.get('_upgrade_output') if capture else None
    proc = None
    stopped = threading.Event()
    isolated = tty is None and os.name != 'nt'
    authentication = ExitStack()
    try:
        resume_progress = None
        if tty is not None and capture and program in ('sudo', 'paru', 'yay'):
            # Native password conversations use /dev/tty outside the captured
            # pipes. Stop the renderer before the first possible prompt.
            from .workflows import pause
            authentication.enter_context(observer.authenticating() if observer is not None else pause())
            manager = cfg.get('_manager')
            if (sudo and observer is not None and manager in SYSTEM_ACTIVITY and len(command) > 1
                    and os.path.basename(command[1]) in SYSTEM_ACTIVITY[manager][0]):
                resume_progress = authentication.close
            # AUR helpers may authenticate repeatedly between their own stages.
        if capture: environment.update(LC_ALL='C', NO_COLOR='1')
        if observer is not None:
            pip_progress_environment(command, environment)
            npm_progress_environment(command, environment)
            observer.begin(command)
        from .native_process import argv
        proc = subprocess.Popen(argv(command, environment), stdin=stdin, stdout=subprocess.PIPE if capture else stdout,
                                stderr=subprocess.PIPE if capture else sys.stderr, env=environment,
                                start_new_session=isolated)
        if not capture: return proc.wait()
        events = queue.Queue(maxsize=64)
        def put(event):
            while not stopped.is_set():
                try: events.put(event, timeout=0.1); return
                except queue.Full: pass
        def pump(index, pipe):
            try:
                while not stopped.is_set():
                    chunk = pipe.read1(4096)
                    if not chunk: break
                    put((index, chunk))
            finally:
                pipe.close()
                put((index, None))
        workers = [threading.Thread(target=pump, args=(i, pipe), daemon=True)
                   for i, pipe in enumerate((proc.stdout, proc.stderr))]
        for worker in workers: worker.start()
        formatters = [Formatter(stream, cfg, observer, resume_progress=resume_progress, program=program)
                      for stream in (stdout, sys.stderr)]
        finished = 0
        while finished < 2:
            try: index, chunk = events.get(timeout=0.1)
            except queue.Empty:
                for formatter in formatters: formatter.flush_partial()
                if observer is not None: observer.tick()
                continue
            if chunk is None:
                formatters[index].feed(b'', final=True)
                finished += 1
            else: formatters[index].feed(chunk)
        return proc.wait()
    except BaseException:
        stopped.set()
        if proc:
            try:
                if isolated: os.killpg(proc.pid, signal.SIGINT)
                elif proc.poll() is None:
                    if os.name == 'nt': proc.terminate()
                    else: proc.send_signal(signal.SIGINT)
                try: proc.wait(timeout=2)
                except subprocess.TimeoutExpired: pass
                if isolated: os.killpg(proc.pid, signal.SIGKILL)
                elif proc.poll() is None: proc.kill()
            except ProcessLookupError: pass
            proc.wait()
        raise
    finally:
        stopped.set()
        if tty:
            if terminal_state is not None:
                try: termios.tcsetattr(tty, termios.TCSANOW, terminal_state)
                except (OSError, termios.error): pass
            if tty is not sys.stdin: tty.close()
        authentication.__exit__(*sys.exc_info())
