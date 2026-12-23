"""Render plain Termux drawer labels from selected, verified display fields."""
import json
import os
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
ERRORS = (OSError, ValueError, KeyError, IndexError, TypeError, RecursionError)
PROGRAMS = {'bash': 'Bash', 'zsh': 'Zsh', 'fish': 'Fish', 'sh': 'Shell',
            'vim': 'Vim', 'vi': 'Vi', 'ssh': 'SSH', 'python': 'Python',
            'python3': 'Python', 'node': 'Node', 'tmux': 'tmux'}
ALIASES = {'codex-termux': 'codex', 'pi-MainThread': 'pi', 'termux-bar': 'tmux', 't': 'tmux'}


def clean(value):
    # Android treats the title as plain text. In particular, no BEL, ST, ESC,
    # bidi controls, or line breaks can flow into the terminal or tmux.
    return ' '.join(''.join(c if c.isprintable() or unicodedata.category(c) == 'Co'
                           else ' ' for c in value).split())


def clip(text, limit):
    if len(text) <= limit:
        return text
    end = limit - 1
    while end and unicodedata.combining(text[end]):
        end -= 1
    return text[:end].rstrip() + '…'


def preferences():
    """Project just the drawer settings on the prompt path. Retain split-file support."""
    from config_values import merge, validate_value, TITLE
    from preference_files import FILES, json_document, legacy_inputs
    from profile_config import context
    from style_catalog import TITLE_LABELS
    selected = context(ROOT)
    paths, options, labels = [], {}, {}
    for directory in [ROOT/'default', *(Path(layer['root']) for layer in selected['layers'])]:
        paths.extend(directory/file for file in (*FILES, 'profile.json', 'projects.json'))
        data = json_document(directory/'config.json')
        if data == {'schema': 1} and directory != ROOT/'default' and not legacy_inputs(directory):
            continue
        if data['schema'] != 3 or data.get('layout') == 'split':
            return full_preferences()
        section = data.get('termux', {})
        try:
            settings = section.get('settings', {}).get('title', {})
            icons = section.get('icons', {}).get('title', {})
            options = merge(options, settings)
            labels = merge(labels, icons)
        except AttributeError:
            raise ValueError('invalid Termux title preferences') from None
        if directory == ROOT/'default':
            defaults = {'apps': {'termux': {'title': options}}}
    validate_value(defaults, TITLE, options)
    if set(labels) != set(TITLE_LABELS) or any(not isinstance(v, str) or len(v) > 64 for v in labels.values()):
        raise ValueError('invalid Termux title labels')
    return dict(options, labels=labels), paths


def full_preferences():
    from config_values import Controls, validate_value, TITLE
    from style_config import Styles
    from style_catalog import TITLE_LABELS
    controls = Controls(ROOT)
    options = controls.values['apps']['termux']['title']
    validate_value(controls.defaults, TITLE, options)
    styles = Styles(ROOT, controls.selected)
    labels = {name: styles.icon('title.' + name, fallback, app='termux')
              for name, fallback in TITLE_LABELS.items()}
    return dict(options, labels=labels), tuple(dict.fromkeys([*controls.paths, *styles.paths]))


def project_root(path):
    from profile_config import configured_projects
    try:
        roots = configured_projects()
    except ERRORS:
        roots = ()
    # Also handles linked worktrees without invoking Git.
    return next((parent for parent in (path, *path.parents)
                 if parent in roots or (parent/'.git').exists()), None)


def project(cwd):
    path = Path(cwd).resolve()
    path = project_root(path) or path
    return '~' if path == Path.home() else clean(path.name) or '/'


def file_label(filename):
    """Use the open file's project, even if Neovim started elsewhere."""
    file = Path(filename)
    directory = file.parent.resolve()
    file = directory / file.name
    root = project_root(directory)
    if root:
        return ('~' if root == Path.home() else clean(root.name) or '/',
                clean(str(file.relative_to(root))))
    if file.is_relative_to(Path.home()):
        return '', clean('~/' + str(file.relative_to(Path.home())))
    return '', clean(str(file))


def state_label(row):
    if row.get('question'):
        return 'Question'
    if row.get('plan_ready'):
        return 'Plan ready'
    if row.get('blocked'):
        return 'Approval'
    if row.get('state') == 'waiting':
        return 'Waiting'
    if row.get('state') == 'working':
        return 'Thinking' if row.get('thinking') else 'Working'
    if row.get('plan'):
        return 'Planning'
    return 'Ready' if row.get('state') == 'idle' else ''


def render(options, folder, program, state='', frame='', window='', *, thread='', editor=None):
    preset = options['preset']
    name = ALIASES.get(program, program)
    app = options['labels'].get(name, PROGRAMS.get(name, name))
    label = clean(folder) if options['project'] and preset != 'application' else ''
    field = clean(app) if options['application'] and preset != 'project' else ''
    if preset == 'workspace' and window and options['application']:
        field = clean(window)
    detail = topic = embedded = filename = ''
    if preset == 'activity':
        if options['state']:
            detail = clean(state)
            if frame and options['spinner']['enabled'] and state in ('Working', 'Thinking'):
                field = (clean(frame) + ' ' + field).strip()
        if name == 'codex':
            if options['thread_title']:
                topic = clean(thread)
            if editor is not None and options['application']:
                embedded = clean(options['labels']['nvim'])
                if options['file'] and editor:
                    filename = clean(Path(editor).name)
        elif name == 'nvim' and editor and options['file']:
            root, filename = file_label(editor)
            label = root if options['project'] else ''
    sep = options['separator']
    limit = options['max_chars']

    def joined():
        main = sep.join(filter(None, (label, field, detail, topic)))
        tail = sep.join(filter(None, (embedded, filename)))
        gap = options['embedded_separator'] if embedded else sep
        return gap.join(filter(None, (main, tail)))

    # Preserve application and state. Spend the remaining space on the
    # filename before the project and on the thread last.
    text = joined()
    if topic and len(text) > limit:
        available = limit - len(text) + len(topic)
        topic = clip(topic, available) if available > 1 else ''
        text = joined()
    if label and len(text) > limit:
        available = limit - len(text) + len(label)
        label = clip(label, available) if available > 1 else ''
        text = joined()
    if filename and len(text) > limit:
        available = limit - len(text) + len(filename)
        basename = filename.rsplit('/', 1)[-1]
        if available == len(basename):
            filename = basename
        elif available > 1:
            filename = '…' + filename[-(available-1):]
        else:
            filename = ''
        text = joined()
    return clip(text, limit)


def app_pid():
    if os.name == 'nt' or not os.environ.get('TERMUX_VERSION'):
        return None
    value = os.environ.get('TERMUX_APP__PID', '')
    if any(os.environ.get(k) for k in ('SSH_TTY', 'SSH_CONNECTION', 'SSH_CLIENT')):
        return None
    return int(value) if re.fullmatch('[1-9][0-9]{0,8}', value) else None


def proc(pid):
    path = Path('/proc') / str(pid)
    if path.stat().st_uid != os.getuid():
        raise ValueError('foreign terminal')
    raw = (path / 'stat').read_bytes()
    end = raw.rindex(b')')
    fields = raw[end + 2:].split()
    return (int(fields[1]), int(fields[3]), int(fields[4]) & 0xffffffff,
            raw[raw.index(b'(')+1:end].decode(errors='replace'))


def tab_for(pid, tty, app):
    """Prove this process descends from a live terminal leader of this app."""
    if not app or not re.fullmatch('/dev/pts/[0-9]+', tty):
        return None
    device = os.stat(tty).st_rdev
    for _ in range(64):
        if pid <= 1:
            break
        parent, sid, actual, name = proc(pid)
        if actual != device:
            break
        if parent == app:
            return pid if sid == pid else None
        pid = parent
    return None


def plain_session():
    if os.environ.get('TMUX') or not app_pid() or not os.isatty(0):
        return False
    return bool(tab_for(os.getpid(), os.ttyname(0), app_pid()))


def shell_title(shell):
    """Send inert key/title rows once per directory, never collect command lines."""
    if shell not in ('bash', 'zsh', 'fish') or not plain_session():
        return
    options, _ = preferences()
    if not options['enabled']:
        return
    folder = project(os.getcwd()) if options['project'] and options['preset'] != 'application' else ''
    print('prompt', render(options, folder, shell), sep='\t')
    if options['application'] and options['preset'] != 'project':
        for program in ('nvim', 'vim', 'vi', 'yazi', 'codex', 'codex-termux', 'pi', 'claude',
                        'ssh', 'top', 'htop', 'btop', 'less', 'fzf', 'tmux', 'termux-bar',
                        't', 'python', 'python3', 'node', 'man'):
            print(program, render(options, folder, program), sep='\t')


def main(argv, prog='dots termux title'):
    import argparse
    import subprocess
    parser = argparse.ArgumentParser(prog=prog, allow_abbrev=False,
        description='Preview the Termux drawer title. Android supplies its own tab number.')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--apply', action='store_true', help='set the computed title')
    group.add_argument('--text', help='temporarily set a literal title')
    group.add_argument('--clear', action='store_true', help='temporarily clear the title')
    parser.add_argument('--json', action='store_true', help='print the result as JSON')
    args = parser.parse_args(argv)
    action = 'text' if args.text is not None else 'clear' if args.clear else 'apply' if args.apply else 'preview'
    if args.text is not None and (not clean(args.text) or len(args.text) > 4096):
        parser.error('--text requires nonempty text of up to 4096 characters')
    try:
        options, _ = preferences()
        title = None if args.text is None else clip(clean(args.text), options['max_chars'])
        if args.clear:
            title = ''
        if os.environ.get('TMUX') and app_pid():
            sys.path.insert(0, str(ROOT / 'config/tmux'))
            from drawer import command
            title = command(options, action, title)
        else:
            if title is None:
                shell = Path(os.environ.get('SHELL', 'sh')).name
                title = render(options, project(os.getcwd()), shell)
            if action != 'preview':
                if not plain_session():
                    raise ValueError('a verified local Termux terminal is required')
                with open('/dev/tty', 'wb', buffering=0) as terminal:
                    terminal.write(b'\033]2;' + title.encode('utf-8') + b'\007')
        if args.json:
            print(json.dumps(dict(schema=1, action=action, title=title, enabled=options['enabled']),
                             ensure_ascii=False))
        elif action == 'preview':
            print(title)
        return 0
    except (subprocess.SubprocessError, *ERRORS) as exc:
        reason = str(exc) if type(exc) is ValueError else 'cannot resolve the active terminal or title settings'
        if args.json:
            print(json.dumps(dict(schema=1, action=action, error=reason)))
        else:
            print(f'{prog}: {reason}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--shell':
        try:
            shell_title(*sys.argv[2:])
        except ERRORS:
            pass
    else:
        raise SystemExit(main(sys.argv[1:]))
