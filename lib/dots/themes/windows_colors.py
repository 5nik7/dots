"""Native personalisation consumers for the Windows theme plugins."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

from transactions import parents_safe

LIB = Path(__file__).resolve().parent.parent
ROLES = {'windows-accent': 'accent', 'windows-explorer': 'background'}


def target(name, palette):
    color = palette['colors'].get(ROLES[name])
    if not isinstance(color, str) or not re.fullmatch('#[0-9a-fA-F]{6}', color):
        raise ValueError('invalid published ' + ROLES[name] + ' color')
    return color.upper()


def invoke(name, action, state, color=None):
    directory = state / 'theme-plugins' / name
    if name == 'windows-accent':
        powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        args = [str(powershell), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                '-File', str(LIB / 'windows_accent.ps1'), '-Action', action]
        if action == 'apply':
            directory = directory / uuid.uuid4().hex
            args.extend(['-StateDirectory', str(directory), '-Color', color])
    else:
        args = [sys.executable, '-B', str(LIB / 'windows_explorer_colors.py'),
                '--action', action, '--state-directory', str(directory)]
        if color:
            args.extend(['--color', color])
    parents_safe(directory / 'receipt')
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    try:
        report = json.loads(result.stdout)
    except (UnicodeError, ValueError):
        message = (result.stderr or result.stdout).decode(errors='replace').strip()
        raise ValueError(message or name + ' returned an invalid result') from None
    if not isinstance(report, dict):
        raise ValueError(name + ' returned an invalid result')
    if result.returncode:
        raise ValueError(report.get('error') or report.get('detail') or name + ' failed')
    return report, directory


def apply(name, state, palette):
    color = target(name, palette)
    report, directory = invoke(name, 'apply', state, color)
    changed = report.get('changed')
    if not isinstance(changed, bool):
        raise ValueError(name + ' failed to confirm application')
    result = {'status': 'success', 'detail': ('Applied ' if changed else 'Unchanged ') + color}
    if changed:
        result['transaction'] = str(directory)
    return result


def inspect(row, state, palette):
    name = row['name']
    row['checks'].append('Target color: ' + target(name, palette))
    report, _ = invoke(name, 'inspect', state)
    if report.get('color'):
        row['checks'].append('Current color: ' + report['color'])
    if report.get('writable') is False:
        row.update(availability='unavailable', detail='Windhawk settings are read-only for this account')
    if report.get('supported') is False:
        row.update(availability='unavailable', detail=report.get('detail') or 'Unavailable on this Windows build')
