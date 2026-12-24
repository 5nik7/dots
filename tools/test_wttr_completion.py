#!/usr/bin/env python3
"""Weather Config Tab completion with isolated shell homes and native TOML."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
from contextlib import redirect_stdout

import test_config_alignment as fixtures

ROOT = fixtures.fixtures.ROOT
FZF_TAB = Path(os.environ.get('DOTS_TEST_FZF_TAB') or Path.home()/'.local/share/zinit/plugins/Aloxaf---fzf-tab')
PRESETS = ['default', 'nerdfont', 'unicode']
PLACE = "Saint John's $(touch marker) *"
TEMPLATE = '{icon} {temperature}{unit} # {wind}'


class WeatherCompletion(unittest.TestCase):
    def setUp(self):
        fixtures.Alignment.setUp(self)
        self.config = self.root/'config/wttr/config.toml'
        self.config.write_text('default_location = ' + json.dumps(PLACE) + '\nwidget = ' + json.dumps(TEMPLATE)
                               + '\n[icons]\n"113" = "X" # sunny / clear\n[icon_colors]\n"113" = "yellow"\n')
        for file in [ROOT/'bin/dots.ps1', *ROOT.glob('bin/dots-wttr*')]:
            shutil.copy2(file, self.root/'bin')
        for command in ('wttr', 'termux-geo', 'curl'):
            stub = self.root/'bin'/command
            stub.write_text('#!/bin/sh\ntouch "$HOME/provider-called"\nexit 1\n')
            stub.chmod(0o755)
        self.env.update(USERPROFILE=str(self.home), APPDATA=str(self.home/'roaming'),
                        LOCALAPPDATA=str(self.home/'local'))

    def tearDown(self):
        for marker in ('marker', 'provider-called'):
            self.assertFalse((self.home/marker).exists())

    def rows(self, *words):
        from wttr.config_complete import complete
        stream = io.StringIO()
        with redirect_stdout(stream):
            complete(self.root, words, display_types=True)
        self.assertNotIn('\x1b', stream.getvalue())
        return [line.split('\t') for line in stream.getvalue().splitlines()]

    def values(self, *words):
        return [row[1] for row in self.rows(*words) if row[0] == 'candidate']

    def test_actions_scope_choices_and_safe_omissions(self):
        self.assertEqual(self.values('config', ''), ['list', 'ls', '--list', 'get', 'set'])
        self.assertEqual(self.rows('--config', '')[0][0], 'file')
        for action in ('ls', 'list', '--list'):
            self.assertIn('--json', self.values('config', action, ''))
            self.assertNotIn('--dry-run', self.values('config', action, ''))
        self.assertEqual(self.values('config', 'set', '--color', 'a'), ['auto', 'always'])
        self.assertEqual(self.values('set', '--icons=n'), ['--icons=never'])
        keys = self.values('config', 'get', '')
        self.assertIn('unit_icon', keys)
        self.assertIn('icon_colors["113"].fg', keys)
        self.assertNotIn('DOTS_COLOR', keys)
        self.assertNotIn('units', self.values('config', 'get', 'units', ''))
        self.assertIn('temperature_scale.', self.values('set', '..'))
        self.assertIn('temperature_scale.unit', self.values('set', 'temperature_scale..'))
        self.assertEqual(self.values('set', 'icon_colors['), ['icon_colors["113"].'])
        self.assertEqual(self.values('set', 'icon_colors["113"].bold', ''), ['true', 'false'])
        self.assertIn('red', self.values('set', 'icon_colors["113"].fg', 'r'))
        self.assertEqual(self.values('set', 'units', ''), ['us', 'metric'])
        self.assertEqual(self.values('set', 'unit_icon', ''), PRESETS)
        self.assertIn('℉', self.rows('set', 'unit_icon', 'uni')[0][2])
        self.assertEqual(self.values('set', '--json-value', 'unit_icon', ''), [json.dumps(v) for v in PRESETS])
        self.assertEqual(self.values('set', 'default_location', ''), [PLACE, '""'])
        self.assertEqual(self.values('set', 'widget', ''), [TEMPLATE, '{icon} {temperature}{unit}{stale_marker}'])
        self.assertFalse(self.values('set', 'DOTS_COLOR', ''))
        self.config.write_text('malformed native file')
        self.assertFalse(self.values('set', 'unit_icon', ''))
        self.assertEqual(self.values('config', 'g'), ['get'])

    def command(self, *args):
        result = subprocess.run(args, env=self.env, cwd=self.home, timeout=90, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        return result.stdout.splitlines()

    def test_dispatchers_and_native_bridge(self):
        from native_completion import complete, mark_editor_quoting
        for prefix in (['wttr'], ['dots', 'wttr']):
            for route in (['set'], ['config', 'set'], ['--config', 'set']):
                words = [*prefix, *route, 'unit_icon', '']
                rows = self.command(self.root/'bin/dots', '__complete', 'zsh', str(len(words)-1),
                                    '--display-types', '--', *words)
                self.assertEqual([row.split('\t')[1] for row in rows], PRESETS)
                self.assertTrue(all(row.endswith('\tvalue') for row in rows))
                for shell in ('nu', 'xonsh', 'powershell'):
                    self.assertEqual([row['value'] for row in complete(self.root, shell, words)], PRESETS)
            for shell in ('nu', 'xonsh'):
                words = [*prefix, 'config', 'set', 'default_location', '']
                rows = complete(self.root, shell, words)
                mark_editor_quoting(words, rows)
                self.assertEqual(rows[0]['value'], PLACE)
                self.assertTrue(rows[0]['quote'])
        check = '''import sys
sys.path.insert(0,sys.argv[1])
from wttr.config_complete import complete
from profile_config import checkout
complete(checkout(), ['config', 'get', 'unit_icon'])
complete(checkout(), ['config', 'get', 'icons..'], display_types=True, icon_mode='color')
assert not set(sys.modules).intersection({'core','wttr.core','wttr.cli','files.transactions','config_menu'})
'''
        self.assertTrue(self.command(sys.executable, '-B', '-c', check, self.root/'lib/dots'))

    @unittest.skipUnless(os.name == 'posix', 'POSIX completion registration')
    def test_shared_hooks_fill_only_missing_weather_bindings(self):
        if shutil.which('bash'):
            script = r'''source "$DOTS/lib/dots/completion/bash"
complete -p wttr | grep -q _dots_complete_bash || exit 1
COMP_LINE='wttr set unit_icon '; COMP_POINT=${#COMP_LINE}
_dots_complete_bash wttr ''
printf '%s\n' "${COMPREPLY[@]}"
complete -F _custom_weather wttr
source "$DOTS/lib/dots/completion/bash"
complete -p wttr | grep -q _custom_weather'''
            self.assertEqual(self.command('bash', '--noprofile', '--norc', '-c', script), PRESETS)
        if shutil.which('zsh'):
            script = r'''autoload -Uz compinit; compinit -D
unset '_comps[wttr]'
source "$DOTS/lib/dots/completion/zsh"
[[ $_comps[wttr] == _dots ]] || exit 1
compdef _custom_weather wttr
source "$DOTS/lib/dots/completion/zsh"
[[ $_comps[wttr] == _custom_weather ]]'''
            self.command('zsh', '-dfc', script)

    @unittest.skipUnless(shutil.which('fish'), 'Fish unavailable')
    def test_fish_shared_weather_completion(self):
        script = '''source "$DOTS/lib/dots/completion/fish"
source "$argv[1]"
complete -C "$argv[2]"'''
        shell = ['fish', '--no-config', '-c', script, ROOT/'shells/fish/completions/wttr.fish']
        for prefix in ('wttr', 'dots wttr'):
            for route in ('set', 'config set', '--config set'):
                with self.subTest(prefix=prefix, route=route):
                    rows = self.command(*shell, f'{prefix} {route} unit_icon ')
                    self.assertEqual([row.split('\t')[0] for row in rows], PRESETS)
            rows = self.command(*shell, f'{prefix} config get unit_i')
            self.assertEqual(rows[0].split('\t')[0], 'unit_icon')

    def test_standalone_shells_without_loaded_dots_completions(self):
        if shutil.which('bash'):
            import shlex
            code = r'''source "$1"; shift; COMP_WORDS=(wttr "$@"); COMP_CWORD=$#; _wttr; printf '%s\n' "${COMPREPLY[@]}"'''
            shell = ['bash', '--noprofile', '--norc', '-c', code, 'test', ROOT/'shells/bash/completions/wttr.bash']
            self.assertEqual(self.command(*shell, 'set', 'unit_icon', ''), PRESETS)
            self.assertEqual(self.command(*shell, '--config', 'get', 'unit_i'), ['unit_icon'])
            self.assertEqual(shlex.split(self.command(*shell, 'config', 'get', 'icons[')[0]), ['icons["113"]'])
            self.assertIn('temperature', self.command(*shell, 'get', 'temp'))
        if shutil.which('fish'):
            code = 'source "$argv[1]"; complete -C "$argv[2]"'
            shell = ['fish', '--no-config', '-c', code, ROOT/'shells/fish/completions/wttr.fish']
            self.assertEqual([line.split('\t')[0] for line in self.command(*shell, 'wttr config set unit_icon ')], PRESETS)
            self.assertEqual(self.command(*shell, 'wttr --config get unit_i')[0].split('\t')[0], 'unit_icon')
            self.assertIn('icons["113"]\tsunny / clear', self.command(*shell, 'wttr config get icons['))
        if shutil.which('pwsh'):
            script = ". '" + str(ROOT/'shells/powershell/completions/wttr.ps1').replace("'", "''") + "'\n"
            script += """foreach ($line in @('wttr --config set unit_icon ', 'wttr config get unit_i', 'wttr set default_location Saint')) {
    (TabExpansion2 $line $line.Length).CompletionMatches.CompletionText
}
$line = 'wttr config get icons['
(TabExpansion2 $line $line.Length).CompletionMatches.ToolTip
$line = 'wttr --config get icon_colors['
$matches = (TabExpansion2 $line $line.Length).CompletionMatches
$matches.ToolTip
$matches.ResultType"""
            self.assertEqual(self.command('pwsh', '-NoProfile', '-NonInteractive', '-Command', script),
                             [*PRESETS, 'unit_icon', "'" + PLACE.replace("'", "''") + "'",
                              'sunny / clear', 'sunny / clear', 'Namespace'])

    @unittest.skipUnless(os.name == 'posix' and shutil.which('zsh') and shutil.which('fzf') and
                         (FZF_TAB/'fzf-tab.plugin.zsh').is_file(), 'Zsh FZF-tab unavailable')
    def test_fzf_tab_insertion_and_cancel(self):
        self.config.write_text('default_location = ' + json.dumps(PLACE) + '''
[icons]
"113" = "" # sunny / clear
"116" = "Y|Z" # partly cloudy
"119" = "" # cloudy
[icon_colors]
"113" = "yellow"
"116" = "yellow"
"119" = 146
[night_icons]
"113" = "☾" # clear night
"116" = "☁" # partly cloudy night
[night_icon_colors]
"113" = "blue"
"116" = "blue"
''')
        self.env.update(DOTS_ICONS='always')
        import fcntl
        import re
        import shlex
        import struct
        import termios
        from bash_dots_pty import Terminal
        plugin = self.home/'fzf-tab'
        shutil.copytree(FZF_TAB, plugin, ignore=shutil.ignore_patterns('.git'))
        shell = Terminal(shutil.which('zsh'), self.env, self.home)
        capture = self.home/'buffer'
        try:
            setup = 'fpath=(' + shlex.quote(str(ROOT/'shells/zsh/completions')) + ' $fpath); autoload -Uz compinit; compinit -D'
            setup += '; source "$DOTS/lib/dots/completion/zsh"; source "$HOME/fzf-tab/fzf-tab.plugin.zsh"'
            setup += '; source ' + shlex.quote(str(ROOT/'shells/zsh/completions.zsh'))
            setup += '; record_fzf() { printf "%s\\0" "$@" > "$HOME/fzf-args"; cat > "$HOME/fzf-input"; command fzf "$@" < "$HOME/fzf-input" }; zstyle ":fzf-tab:*" fzf-command record_fzf'
            setup += '; PROMPT="READY> "; cap() { print -rn -- "$BUFFER" > "$HOME/buffer"; BUFFER="" }; zle -N cap; bindkey "^X" cap; print INIT"I"ALIZED\r'
            shell.send(setup)
            shell.wait(b'INITIALIZED\r\n')
            for width, typed, query, expected in [(40, 'wttr config get icons ', 'sunny', 'icons["113"]'),
                                                  (80, 'dots wttr --config set icons ', '116', 'icons["116"]'),
                                                  (120, 'wttr set night_icons ', 'clear night', 'night_icons["113"]'),
                                                  (80, 'wttr --config get icon_colors ', 'sunny', 'icon_colors["113"].'),
                                                  (40, 'dots wttr config set night_icon_colors ', '116', 'night_icon_colors["116"].'),
                                                  (80, 'wttr --icons never config get icons ', None, ''),
                                                  (80, 'dots wttr --color never config get icons ', '119', 'icons["119"]'),
                                                  (80, 'wttr config get icons..', 'sunny', 'icons["113"]'),
                                                  (40, 'wttr config ', 'get', 'get '),
                                                  (80, 'wttr --config get ', 'unit_icon', 'unit_icon '),
                                                  (120, 'dots wttr config set ', 'unit_icon', 'unit_icon '),
                                                  (80, 'wttr set ..', 'temperature_scale.', 'temperature_scale.'),
                                                  (40, 'wttr set unit_icon ', 'nerdfont', 'nerdfont '),
                                                  (80, 'dots wttr --config set unit_icon ', 'unicode', 'unicode '),
                                                  (120, 'wttr set default_location ', 'Saint', PLACE),
                                                  (80, 'wttr config set unit_icon ', None, '')]:
                with self.subTest(typed=typed):
                    fcntl.ioctl(shell.master, termios.TIOCSWINSZ, struct.pack('HHHH', 30, width, 0, 0))
                    capture.unlink(missing_ok=True)
                    shell.send(typed+'\t')
                    shell.wait(b'\x1b[?1000h', timeout=40)
                    arguments = (self.home/'fzf-args').read_text().split('\0')
                    rows = (self.home/'fzf-input').read_bytes().splitlines()
                    if typed.split()[-1] in ('icons', 'night_icons', 'icon_colors', 'night_icon_colors'):
                        self.assertIn(typed.split()[-1].encode(), rows[0], rows[:2])
                        self.assertEqual('󰅂'.encode() in rows[0], '--icons never' not in typed)
                        self.assertIn('--no-multi', arguments)
                        night = typed.split()[-1].startswith('night_')
                        fields = next(row.split(b'\0') for row in rows if b'113' in row.split(b'\0')[0])
                        visible = re.sub(rb'\x1b\[[0-9;]*m', b'', fields[0]).decode()
                        sample, condition = ('☾', 'clear night') if night else ('', 'sunny / clear')
                        self.assertNotIn(sample.encode(), fields[1])
                        if '--icons never' in typed:
                            self.assertIn('-- ' + condition, visible)
                            self.assertNotIn(sample, visible)
                        else:
                            self.assertIn('-- ' + sample + '  ' + condition, visible)
                            if not night:
                                self.assertIn(b'Y|Z', b''.join(row.split(b'\0')[0] for row in rows))
                                cloudy = next(row.split(b'\0')[0] for row in rows if b'119' in row.split(b'\0')[0])
                                if '--color never' in typed:
                                    self.assertIn(''.encode(), cloudy)
                                    self.assertNotIn(b'38;5;146', cloudy)
                                else:
                                    self.assertRegex(cloudy.decode(),
                                                     r'\x1b\[0;38;5;146m\x1b\[0m  \x1b\[0;[0-9;]+mcloudy')
                    if typed.endswith('config set '):
                        self.assertTrue(any(b'sunny / clear' in row.split(b'\0')[0] for row in rows))
                    if typed.endswith('unit_icon '):
                        self.assertFalse(any('℉'.encode() in row.split(b'\0')[0] for row in rows))
                    if query:
                        shell.send("\x15'" + query)
                        shell.wait(b'1/', timeout=10)
                        shell.send('\r')
                    else:
                        shell.send('\x1b')
                    shell.wait(b'\x1b[?1000l')
                    shell.send('\x18')
                    deadline = time.monotonic() + 5
                    while not capture.exists() and time.monotonic() < deadline:
                        time.sleep(.05)
                    self.assertTrue(any('wttr/config_complete.py' in arg for arg in arguments))
                    if '["' in expected:
                        self.assertEqual(shlex.split(capture.read_text()), [*typed.split()[:-1], expected])
                        self.assertEqual(capture.read_text().endswith(' '), not expected.endswith('.'))
                    elif expected == PLACE:
                        self.assertEqual(shlex.split(capture.read_text()), [*typed.split(), PLACE])
                    else:
                        self.assertEqual(capture.read_text(), typed.removesuffix('..') + expected)
            # Continue from a completed color branch into a field and its value.
            capture.unlink(missing_ok=True)
            shell.send('wttr set icon_colors ')
            for query in ('sunny', 'bold', 'true'):
                shell.send('\t')
                shell.wait(b'\x1b[?1000h', timeout=40)
                shell.send("\x15'" + query)
                shell.wait(b'1/', timeout=10)
                shell.send('\r')
                shell.wait(b'\x1b[?1000l')
            shell.send('\x18')
            deadline = time.monotonic() + 5
            while not capture.exists() and time.monotonic() < deadline:
                time.sleep(.05)
            self.assertEqual(shlex.split(capture.read_text()), ['wttr', 'set', 'icon_colors["113"].bold', 'true'])
        finally:
            shell.close()


@unittest.skipUnless(os.name == 'posix', 'POSIX shell startup fixture')
class WeatherShellHooks(unittest.TestCase):
    """Exercise the installed data shells' actual registered completers."""
    def check_hook(self, shell, query):
        from test_shell_init import InitTests
        fixture = InitTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.env.update(DOTS_INIT_THEME='0', DOTS_INIT_COMPLETION='1', DOTS_TERMUX_AUTOSTART='0')
        path = fixture.repo/'config/wttr/config.toml'
        path.parent.mkdir(parents=True)
        path.write_text('units = "us"\n', encoding='utf-8')
        result = fixture.shell(shell, fixture.generated(shell) + '\n' + query, interactive=True)
        for preset in PRESETS:
            self.assertIn(preset, result.stdout, result.stderr)
        self.assertFalse((fixture.home/'cache/wttr').exists())

    def test_nu_registered_completer(self):
        self.check_hook('nu', '''do $env.config.completions.external.completer [wttr set unit_icon ""] | get value | to json''')

    def test_xonsh_registered_completer(self):
        self.check_hook('xonsh', '''
from types import SimpleNamespace
args = [SimpleNamespace(value=v) for v in ('dots', 'wttr', '--config', 'set', 'unit_icon')]
context = SimpleNamespace(arg_index=len(args), command='dots', args=args, prefix='', raw_prefix='')
print(__xonsh__.completers['dots'](SimpleNamespace(command=context)))
''')


if __name__ == '__main__':
    unittest.main()
