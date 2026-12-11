"""Transient progress for human CLI work; never owns operations or approval."""
from contextlib import ContextDecorator, contextmanager
from functools import wraps
from fractions import Fraction
from cli_preferences import progress_mode
import os
import re
import shutil
import signal
import sys
import threading
import time
import unicodedata

_enabled = False
_current = None
_active_step = None
DELAY = 0.5
INTERVAL = 0.1


def configure(human=True):
    """Controllers must opt in only after excluding data and dry-run modes."""
    global _enabled
    _enabled = bool(human)


@contextmanager
def configured(human):
    """Limit a controller's progress policy to this invocation."""
    previous = _enabled
    configure(human)
    try:
        yield
    finally:
        configure(previous)


def eligible(mode_override=None):
    return (_enabled and os.environ.get('TERM', 'dumb') != 'dumb'
            and sys.stdout.isatty() and sys.stderr.isatty()
            and (mode_override or progress_mode()) in ('spinner','bar','both'))


def terminal_size(stream=None):
    """Prefer the output terminal over inherited COLUMNS and LINES."""
    try:
        return os.get_terminal_size((stream or sys.stderr).fileno())
    except (AttributeError, OSError, ValueError):
        return shutil.get_terminal_size((80, 24))


def terminal_columns(stream=None):
    return max(1, terminal_size(stream).columns)


def _fresh_append(writer, stream):
    """A caller may promise a fresh line only on the terminal it wrote to."""
    if not writer:
        return False
    writer = sys.stdout if writer is True else writer
    try:
        return (writer.isatty() and stream.isatty() and
                os.path.samestat(os.fstat(writer.fileno()), os.fstat(stream.fileno())))
    except (AttributeError, OSError, ValueError):
        return False


def clean(value):
    return ''.join(c if c.isprintable() else repr(c)[1:-1] for c in str(value))


def _cell_width(char):
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ('W', 'F') else 1


def clip(text, width):
    """Bound terminal cells, including combining and wide filename characters."""
    result, used = '', 0
    for char in text:
        cells = _cell_width(char)
        if used + cells > width:
            break
        result += char
        used += cells
    return result, used


def _addressed_row(parts, color, label_style):
    """Paint each styled cell directly, working from right to left."""
    cells = []
    column = 0
    for text, style in parts:
        code = label_style if style is None else style
        for char in text:
            width = _cell_width(char)
            if width:
                column += width
                cells.append([column, width, code, char])
            elif cells:
                cells[-1][3] += char

    output = []
    previous = None
    for end, width, code, glyph in reversed(cells):
        # CHA clamps at the current right margin even if our sampled width
        # is stale. Step back before a wide glyph so it still has two cells.
        output.append(f'\033[{end}G')
        if width == 2:
            output.append('\033[D')
        if color and code != previous:
            output.append('\033[0m')
            if code:
                output.append(f'\033[{code}m')
            previous = code
        output.append(glyph)
    if color:
        output.append('\033[0m')
    return ''.join(output)


class Progress(ContextDecorator):
    """A transient meter. fresh_line=True identifies stdout, or pass the newline's writer."""
    def __init__(self, label, *, marker_style=None, label_style=None, mode_override=None,
                 fresh_line=False):
        if mode_override not in (None, 'none', 'spinner', 'bar', 'both'):
            raise ValueError('invalid progress preview mode')
        self.label = label
        self.marker_style, self.label_style = marker_style, label_style
        self.mode_override = mode_override
        self.appearance = None
        self.owner = False
        self.worker = None
        self.done = threading.Event()
        self.state = (clean(label), 0, 0)
        self.stream = sys.stderr
        self.fresh_line = fresh_line
        self.floating = None
        self.printing = False
        self.awaiting_line = False
        self.footer_visible = False
        self.layout = None
        self.overall = (Fraction(0), 'step', 1, 1)
        self.show_tenths = False
        self.step_hint = None
        self.cancelled = False
        self.previous_term = None
        self.term_handler = None
        self.parent = None
        self.previous_state = None
        self.started = 0.0
        self.mode = 'none'

    def __enter__(self):
        global _current
        if not (eligible(self.mode_override) if self.mode_override is not None else eligible()):
            return self
        if _current is not None:
            self.parent = _current
            self.previous_state = _current.state
            return _current
        self.resolve_styles()
        self.owner = True
        self.mode = self.mode_override or progress_mode()
        self.started = time.monotonic()
        _current = self
        try:
            self.worker = threading.Thread(target=self._run, name='dots-progress', daemon=True)
            self.worker.start()
        except (RuntimeError, OSError):
            self.worker = None
        if threading.current_thread() is threading.main_thread():
            self.previous_term = signal.getsignal(signal.SIGTERM)
            if self.previous_term != signal.SIG_IGN:
                self.term_handler = self._terminate
                signal.signal(signal.SIGTERM, self.term_handler)
        return self

    def resolve_styles(self):
        """Resolve once before the worker, or explicitly for a static preview."""
        if self.appearance is not None: return
        from progress_preferences import Appearance
        try:
            from style_config import current
            styles = current()
            if styles is not None:
                if self.marker_style is None: self.marker_style = styles.code('96')
                if self.label_style is None: self.label_style = styles.code('94')
            self.appearance = Appearance(styles)
        except (ImportError, OSError, ValueError, KeyError, TypeError):
            self.appearance = Appearance()
        if not isinstance(self.marker_style, str) or not re.fullmatch(r'[0-9;]{1,80}', self.marker_style): self.marker_style = '96'
        if not isinstance(self.label_style, str) or not re.fullmatch(r'[0-9;]{1,80}', self.label_style): self.label_style = '94'

    def update(self, label, completed=0, total=0):
        # Reporting is optional: malformed observer data cannot break a mutation.
        try:
            state = (clean(label), max(0, int(completed)), max(0, int(total)))
            # Publish a single immutable snapshot. The worker never needs a lock
            # that a signal handler could interrupt while the main thread owns it.
            self.state = state
        except (ValueError, TypeError, OSError):
            pass

    def update_spans(self, spans, completed=0, total=0):
        """Accept inert text and resolved SGR styles; clip before adding escapes.

        None inherits the ordinary label color. Resolve theme styles in the caller,
        once per operation, rather than querying configuration in the worker.
        """
        try:
            spans = tuple((clean(text), code if isinstance(code, str) and
                           re.fullmatch(r'[0-9]{1,3}(?:;[0-9]{1,3}){0,15}', code) else None)
                          for text, code in spans)
            self.state = (spans, max(0, int(completed)), max(0, int(total)))
        except (ValueError, TypeError, OSError):
            pass

    def credit(self, fraction):
        """Publish monotonic sequence progress; activity counters never call this."""
        if self.cancelled: return
        previous, unit, index, total = self.overall
        self.overall = (max(previous, min(Fraction(1), fraction)), unit, index, total)

    def cancel(self):
        """Freeze the operation when cancellation is returned as ordinary data."""
        self.cancelled = True

    def _clear(self, size=None):
        if self.floating is not None:
            self.floating.close()
            self.floating = None
        if self.footer_visible:
            height = (size or terminal_size(self.stream)).lines
            if self.layout == 'inline':
                if height < 2:
                    # A one-row pane has no accessible guard. A new line keeps
                    # old activity to the right of a short result off that line.
                    self.stream.write('\r\n')
                else:
                    self.stream.write('\r\033[A\033[9999M')
            elif height >= 2:
                # IND makes room below the ordinary output cursor, including
                # when cleanup follows a resize to the bottom of the screen.
                self.stream.write('\033D\033[1A\0337\033[1B\r\033[9999M\0338')
            self.stream.flush()
            self.footer_visible = False

    def lines(self, frame, width, color, icons, *, footer=False):
        """Lay out both rows once for snapshots and the cursor-addressed footer."""
        self.resolve_styles()
        width = max(1, width)
        fraction = self.overall[0]
        label, completed, total = self.state
        completed = min(completed, total) if total else 0
        glyphs, styles = self.appearance.glyphs(icons), self.appearance.colors
        surrounds = len(glyphs['left'] + glyphs['right'])
        spinner = ('⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏' if icons else '|/-\\')[frame % (10 if icons else 4)]

        def bar(value, size):
            if value is None:
                point = frame % (2 * (size - 1)) if size > 1 else 0
                point = min(point, 2 * (size - 1) - point)
                before, filled, after = point, 1, size-point-1
            else:
                before, filled = 0, int(size * value)
                after = size-filled
            return [(glyphs['left'], styles['surround']),
                    (glyphs['empty'] * before, styles['empty']),
                    (glyphs['filled'] * filled, styles['filled']),
                    (glyphs['empty'] * after, styles['empty']),
                    (glyphs['right'], styles['surround'])]

        def bounded(parts, limit):
            result, used = [], 0
            for text, style in parts:
                piece, cells = clip(text, max(0, limit-used))
                if piece: result.append((piece, style))
                used += cells
                if len(piece) < len(text): break
            return result, used

        def paint(parts):
            parts, used = bounded(parts, width)
            if footer:
                return _addressed_row(parts, color, self.label_style), used
            text = '\033[0m' if color else ''
            for piece, style in parts:
                code = self.label_style if style is None else style
                text += ('\033['+code+'m'+piece+'\033[0m') if color and code else piece
            return text, used

        whole, tenth = divmod(int(1000 * fraction), 10)
        percent = f'{whole}.{tenth}%' if self.show_tenths and whole < 100 else f'{whole}%'
        size = width-surrounds-1-len(percent)
        overall = bar(fraction, size)+[(' ', '')] if self.mode in ('bar','both') and size > 0 else []
        overall.append((percent, styles['percentage']))

        prefix = spinner if self.mode in ('spinner','both') else ''
        hint = self.step_hint
        if hint and hint[2]: prefix += (' ' if prefix else '')+f'{hint[1]}/{hint[2]}'
        prefix, prefix_cells = clip(prefix, width)
        suffix = ' '+str(100*completed//total)+'%' if total else ''
        spans = ((label, None),) if isinstance(label, str) else label
        separator = ' · ' if hint and hint[2] else ' ' if prefix else ''
        wants_bar = self.mode == 'bar' or self.mode == 'both' and total
        # Reserve an eight-cell interior before truncating activity. A short
        # activity gives its spare cells to the bar; very narrow rows shrink it.
        reserve = 8+surrounds+1 if wants_bar else 0
        activity, activity_cells = bounded(spans, width-prefix_cells-len(separator)-len(suffix)-reserve)
        current = [(prefix, self.marker_style)]
        if activity_cells:
            current += [(separator, self.marker_style), *activity]
            prefix_cells += len(separator)+activity_cells
        if wants_bar:
            gap = 1 if prefix_cells else 0
            size = width-prefix_cells-gap-len(suffix)-surrounds
            if size > 0:
                if gap: current.append((' ', ''))
                current += bar(Fraction(completed,total) if total else None, size)
        current.append((suffix, styles['percentage']))
        return paint(overall), paint(current)

    def _paint_frame(self, frame, size, color, icons):
        if self.layout is None:
            from platform_info import termux_prefix
            self.layout = 'bottom'
            if os.name == 'posix':
                if os.environ.get('TMUX') or os.environ.get('TMUX_PANE'):
                    self.layout = 'tmux'
                elif termux_prefix(os.environ):
                    self.layout = 'inline'
        minimum_rows = 3 if self.layout == 'bottom' else 4
        if size.lines < minimum_rows or size.columns < 2:
            self._clear(size)
            return
        top, bottom = self.lines(frame, size.columns - 1, color, icons, footer=True)
        if self.layout == 'tmux':
            if self.floating is None:
                from tmux_progress import FloatingProgress
                self.floating = FloatingProgress(self.stream)
            self.floating.draw((top[0].encode('utf-8'), bottom[0].encode('utf-8')), size)
            return
        if self.layout == 'inline':
            # Termux can rotate between bytes of one frame. Keep a blank owned
            # row immediately above the indicator, and fill the lower row first.
            # An already empty append line can be the guard. Otherwise reserve
            # a new line to protect any text to the left of the cursor.
            reserve = ''
            if not self.footer_visible:
                reserve = '\033D' if _fresh_append(self.fresh_line, self.stream) else '\033D\033D'
            display = (reserve + '\r\033[A\033[9999M\033D\033D\r' + bottom[0] +
                       '\r\033[A' + top[0] + '\r')
        else:
            display = ('\033D\033D\033[2A\0337\033[1B\r\033[9999M'
                       '\033[9999B\033[1A\r' + top[0] +
                       '\033[1B\r' + bottom[0] + '\0338')
        self.footer_visible = True
        self.stream.write(display)
        self.stream.flush()

    def _run(self):
        try:
            if self.done.wait(max(0, DELAY - (time.monotonic() - self.started))):
                return
            frame = 0
            while not self.done.is_set():
                mode = os.environ.get('DOTS_COLOR', 'auto')
                color = mode == 'always' or (mode == 'auto' and not os.environ.get('NO_COLOR'))
                icons = os.environ.get('DOTS_ICONS', 'auto') in ('auto', 'always')
                self._paint_frame(frame, terminal_size(self.stream), color, icons)
                frame += 1
                self.done.wait(INTERVAL)
        except (OSError, ValueError):
            pass
        finally:
            try:
                self._clear()
            except (OSError, ValueError):
                pass

    def _stop(self):
        self.done.set()
        if self.worker is not None:
            self.worker.join()

    def _terminate(self, signum, frame):
        self._stop()
        if callable(self.previous_term):
            self.previous_term(signum, frame)
        else:
            signal.signal(signum, self.previous_term)
            os.kill(os.getpid(), signum)

    def __exit__(self, *exc):
        global _current
        if self.owner:
            if not exc or exc[0] is None: self.credit(Fraction(1))
            self._stop()
            if self.term_handler is not None and signal.getsignal(signal.SIGTERM) == self.term_handler:
                signal.signal(signal.SIGTERM, self.previous_term)
            _current = None
        elif self.parent is not None and _current is self.parent:
            self.parent.state = self.previous_state
        return False


class sequence:
    """Equal sibling work within the currently reserved step, without discovery.

    Callers freeze a child count before entering. Only explicit step completion
    or Work.update credits overall progress; report/update are local activity.
    Python indexes are zero based; omitted indexes advance through the sequence.
    """
    def __init__(self, label, total, unit='step', *, recovery=False, fresh_line=False):
        self.label, self.total, self.unit = clean(label), max(0,int(total)), clean(unit)
        self.recovery = recovery
        self.fresh_line = fresh_line
        self.next = 0
        self.context = None

    def __enter__(self):
        self.parent = _active_step
        if self.parent is not None:
            self.meter = self.parent.sequence.meter
            self.base, self.span = self.parent.base, self.parent.span
            self.tracking = self.parent.sequence.tracking and not self.recovery
        else:
            if _current is None:
                self.context = Progress(self.label, fresh_line=self.fresh_line)
                self.meter = self.context.__enter__()
            else: self.meter = _current
            self.base, self.span = Fraction(0), Fraction(1)
            self.tracking = not self.recovery
        self.previous_hint = self.meter.step_hint
        self.root = self.parent is None and not self.recovery
        if self.root:
            self.meter.overall = (self.meter.overall[0], self.unit, min(1,self.total), self.total)
        self.meter.update(self.label)
        return self

    def step(self, label, index=None):
        index = self.next if index is None else index
        self.next = index + 1
        return Work(self, label, index)

    def cancel(self):
        self.meter.cancel()

    def __exit__(self, *exc):
        if (not exc or exc[0] is None) and self.tracking: self.meter.credit(self.base+self.span)
        self.meter.step_hint = self.previous_hint
        if self.context is not None: self.context.__exit__(*exc)
        return False


class Work:
    def __init__(self, parent, label, index):
        self.sequence, self.label, self.index = parent, clean(label), index
        count = max(1,parent.total)
        self.base = parent.base + parent.span * Fraction(min(max(0,index),count),count)
        self.span = parent.span / count

    def __enter__(self):
        global _active_step
        self.previous = _active_step
        self.previous_hint = self.sequence.meter.step_hint
        _active_step = self
        meter = self.sequence.meter
        if self.sequence.root:
            meter.overall = (meter.overall[0],self.sequence.unit,min(self.index+1,self.sequence.total),self.sequence.total)
        meter.step_hint = ('recovery' if self.sequence.recovery else self.sequence.unit,
                           self.index+1,self.sequence.total)
        if self.sequence.tracking: meter.credit(self.base)
        meter.update(self.label)
        return self

    def update(self, label, completed=0, total=0):
        """Measure this entire step, not an opaque command's individual download."""
        self.sequence.meter.update(label,completed,total)
        self.credit(completed, total)

    def credit(self, completed, total):
        """Advance this step while keeping the current activity label and counters."""
        try:
            if int(total)>0 and self.sequence.tracking:
                fraction = Fraction(min(max(0,int(completed)),int(total)),int(total))
                self.sequence.meter.credit(self.base+self.span*fraction)
        except (ValueError,TypeError,ZeroDivisionError): pass

    def __exit__(self, *exc):
        global _active_step
        if (not exc or exc[0] is None) and self.sequence.tracking:
            self.sequence.meter.credit(self.base+self.span)
        self.sequence.meter.step_hint = self.previous_hint
        _active_step = self.previous
        return False


def report(label, completed=0, total=0):
    if _current is not None:
        _current.update(label, completed, total)


@contextmanager
def permanent_output(*, fresh_line=False, resume=True):
    """Pause for output. resume=False waits for a later fresh line on the meter's terminal."""
    current = _current
    if current is None:
        yield
        return
    if current.printing:
        if not resume and current.worker is not None:
            current.awaiting_line = True
        yield
        return
    running = current.worker is not None and current.worker.is_alive()
    if running:
        current._stop()
        if not resume:
            current.awaiting_line = True
    current.printing = True
    try:
        yield
    finally:
        current.printing = False
    # On interruption the exception skips this ordinary-resume path.
    if _current is current and (running or current.awaiting_line):
        if not resume or current.awaiting_line and not _fresh_append(fresh_line, current.stream):
            current.awaiting_line = True
            return
        current.awaiting_line = False
        current.fresh_line = fresh_line
        current.done = threading.Event()
        try:
            current.worker = threading.Thread(target=current._run, name='dots-progress', daemon=True)
            current.worker.start()
        except (RuntimeError, OSError):
            current.worker = None


def tracked(label):
    """Keep the work in the caller; only the renderer runs in a worker."""
    def decorate(function):
        @wraps(function)
        def run(*args, **kwargs):
            if not eligible():
                return function(*args, **kwargs)
            with Progress(label):
                report(label)
                return function(*args, **kwargs)
        return run
    return decorate
