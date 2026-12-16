#!/usr/bin/env python3
"""Preview or install the Dots Pi and Claude Code observers for tmux."""
import argparse
import json
import os
from pathlib import Path
import shlex
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'lib/dots/files'), str(ROOT / 'lib/dots')]
from app_paths import connector_directory
from file_platform import state_root
from transactions import Store, digest, parents_safe

ACTION = 'harness-notifications-setup'
# A narrow PreToolUse matcher avoids intercepting unrelated tool starts.
HOOKS = {'SessionStart': '', 'UserPromptSubmit': '', 'PreToolUse': 'AskUserQuestion',
         'PermissionRequest': '', 'PostToolUse': '', 'PostToolUseFailure': '',
         'PermissionDenied': '', 'Elicitation': '', 'ElicitationResult': '',
         'SubagentStart': '', 'SubagentStop': '', 'Stop': '', 'StopFailure': '',
         'Interrupt': '', 'SessionEnd': ''}


def unique(pairs):
    doc = dict(pairs)
    if len(doc) != len(pairs):
        raise ValueError('duplicate setting')
    return doc


def merge(original, bridge):
    config = json.loads(original, object_pairs_hook=unique) if original is not None else {}
    if not isinstance(config, dict) or not isinstance(config.setdefault('hooks', {}), dict):
        raise ValueError('invalid Claude settings')
    command = shlex.join([sys.executable, '-B', str(bridge), 'claude'])
    changed = False
    for name, matcher in HOOKS.items():
        groups = config['hooks'].setdefault(name, [])
        if not isinstance(groups, list):
            raise ValueError('invalid hook groups')
        desired = {'hooks': [{'type': 'command', 'command': command, 'timeout': 4}]}
        if matcher:
            desired['matcher'] = matcher
        present = False
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get('hooks'), list):
                raise ValueError('invalid hook group')
            for handler in group['hooks']:
                if not isinstance(handler, dict):
                    raise ValueError('invalid hook handler')
                if handler.get('type') == 'command' and handler.get('command') == command:
                    if group != desired or present:
                        raise ValueError('changed or duplicate observer')
                    present = True
        if not present:
            groups.append(desired)
            changed = True
    if not changed:
        return original
    return json.dumps(config, indent=2, ensure_ascii=False, allow_nan=False) + '\n'


def plan(repo=ROOT):
    source = Path(repo).resolve() / 'config/tmux'
    bridge, extension = source / 'harness_events.py', source / 'dots-pi.ts'
    settings = connector_directory('claude-code', 'linux') / 'settings.json'
    link = connector_directory('pi', 'linux') / 'extensions/dots-pi.ts'
    for path in (settings, link):
        parents_safe(path)
    if settings.is_symlink() or (settings.exists() and
            (not settings.is_file() or settings.stat().st_size > 1048576 or settings.stat().st_uid != os.getuid())):
        raise ValueError('unsupported Claude settings')
    if (link.is_symlink() or link.exists()) and not (link.is_symlink() and link.resolve() == extension):
        raise ValueError('occupied Pi extension')
    sources = (bridge, extension, source / 'codex-alerts.py', source / 'codex-status.py', source / 'codex-alerts.toml')
    if not all(path.is_file() for path in sources):
        raise ValueError('observer source missing')
    guards = {str(path): digest(path) for path in (settings, link, *sources)}
    if guards[str(link)] is not None and (not link.is_symlink() or link.resolve() != extension):
        raise ValueError('destination changed during preview')
    original = None
    if guards[str(settings)] is not None:
        with os.fdopen(os.open(settings, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                raise ValueError('unsupported Claude settings')
            raw = stream.read(1048577)
        if len(raw) > 1048576:
            raise ValueError('oversized Claude settings')
        original = raw.decode('utf-8')
    desired = merge(original, bridge)
    operations = []
    if original != desired:
        operations.append(dict(path=str(settings), text=desired))
    if not link.is_symlink():
        operations.append(dict(path=str(link), link=str(extension)))
    return operations, guards


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='apply the guarded preview with retained recovery')
    parser.add_argument('--dry-run', action='store_true', help='preview even when --apply is present')
    parser.add_argument('--undo', metavar='TRANSACTION', help='preview or apply undo of an observer setup')
    args = parser.parse_args()
    if os.name == 'nt':
        parser.exit(2, 'The tmux observers require POSIX and procfs.\n')
    try:
        store = Store(state_root())
        if args.undo:
            if store.load(args.undo)['action'] != ACTION:
                raise ValueError('not an observer setup')
            operations, guards, catalogs = store.inverse(args.undo)
        else:
            operations, guards = plan()
            catalogs = ()
        apply = args.apply and not args.dry_run
        print(json.dumps(dict(action='undo' if args.undo else 'setup', apply=apply,
                              changes=[op['path'] for op in operations])))
        if apply:
            previous = os.umask(0o077)
            try:
                result = store.apply('harness-notifications-undo' if args.undo else ACTION,
                                     operations, guards, retain=True, catalogs=catalogs)
            finally:
                os.umask(previous)
            print(json.dumps({k: result[k] for k in ('id', 'status') if k in result}))
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError, RecursionError):
        parser.exit(2, 'Setup refused. Check the Claude settings, Pi extension path and transaction history.\n')


if __name__ == '__main__':
    main()
