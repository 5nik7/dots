"""Literal Tab candidates for the Bash and Zsh progress functions."""
import sys

from completion_records import candidate_record, requested
from progress_preferences import presets


OPTIONS = {
    '-h': 'Show usage', '--help': 'Show usage', '--list': 'List presets',
    '-s': 'Select a preset', '--style': 'Select a preset', '--preset': 'Select a preset',
    '-m': 'Set the activity label', '--message': 'Set the activity label',
    '--color': 'Set color output', '--icons': 'Set icon output',
    '--mode': 'Choose a progress display', '--progress': 'Choose a progress display',
    '--quiet-child': 'Allow live progress for a silent command',
}
RUNNER = {
    '--exec': 'Run literal arguments without shell evaluation',
    '--show-result': 'Print the final status', '--no-result': 'Omit the final status',
}
STYLES = ('-s', '--style', '--preset')
OUTPUT = ('--color', '--icons')
TAKES_VALUE = (*STYLES, *OUTPUT, '-m', '--message', '--mode', '--progress', '--pid', '--exec')


def complete(name, words):
    runner = name.startswith('run_with_')
    kind = 'spinner' if name.endswith('spinner') else 'progbar'
    options = OPTIONS.copy()
    if runner or kind == 'progbar':
        options.update(RUNNER)
    if kind == 'progbar' and not runner:
        options['--pid'] = 'Monitor a running process'
        if len(words) == 1 and 'list'.startswith(words[0]):
            yield 'candidate', 'list', 'Preview all progress bars', 'command'
        elif len(words) > 1 and words[0] == 'list':
            words = ['--list', *words[1:]]

    # Consume option arguments before looking for counts. A numeric label
    # or a label that looks like --exec must stay opaque.
    current = words[-1]
    expected = lead = ''
    counts = positional = 0
    for index, token in enumerate(words[:-1]):
        if expected == '--exec':
            return
        if expected:
            expected = ''
            continue
        if kind == 'progbar' and '--exec' in options and token.isascii() and token.isdecimal():
            counts += 1
            if counts > 2:
                return
            options = {'--exec': RUNNER['--exec']}
            continue
        if not counts and (token == '--' or not token.startswith('-')):
            positional = len(words) - 1 - index - (token == '--')
            break
        flag, equals, _ = token.partition('=')
        if flag not in options:
            return
        if flag in ('-h', '--help', '--list'):
            options = {key: OPTIONS[key] for key in OUTPUT}
        elif flag == '--pid':
            options = OPTIONS
        elif flag in ('--show-result', '--no-result'):
            options.pop('--pid', None)
        if flag in TAKES_VALUE and not equals:
            expected = flag
        elif flag == '--exec':
            return
    else:
        if not expected and current.startswith('--') and '=' in current:
            expected = current.partition('=')[0]
            if expected not in options or expected not in TAKES_VALUE:
                return
            lead = expected + '='
        elif not expected:
            for flag, description in options.items():
                if flag.startswith(current):
                    yield 'candidate', flag, description, 'option'
            return

    if positional:
        if positional == 1 and (runner or kind == 'spinner'):
            expected = '--style'
        elif positional == 3 and runner:
            expected = 'result'
        else:
            return
    if expected in STYLES:
        choices = {}
        for number, preset in presets(kind).items():
            choices[preset] = 'Style ' + number
            choices[number] = preset
    elif expected in OUTPUT:
        choices = {'auto': 'Follow terminal policy', 'always': 'Force on', 'never': 'Force off'}
    elif expected in ('--mode', '--progress'):
        choices = {'auto': 'Follow settings', 'none': 'Hide progress', 'spinner': 'Spinner only',
                   'bar': 'Bar only', 'both': 'Spinner and bar'}
    elif expected == 'result':
        choices = {'0': 'Omit the final status', '1': 'Print the final status'}
    elif expected == '--exec':
        prefix = current[len(lead):]
        if '/' in prefix:
            yield 'file', lead, '', ''
            return
        from debug.completion import command_names
        for command, description in command_names(prefix):
            yield 'candidate', lead + command, description, 'command'
        return
    else:
        return
    for value, description in choices.items():
        if (lead + value).startswith(current):
            yield 'candidate', lead + value, description, 'value'


if __name__ == '__main__':
    for kind, value, description, role in complete(sys.argv[1], sys.argv[2:]):
        row = (candidate_record(value, description, role, display_types=requested())
               if kind == 'candidate' else (kind, value, description))
        print('\t'.join(row))
