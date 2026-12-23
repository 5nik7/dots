#!/usr/bin/env python3
"""Exercise sourceable utilities in disposable Bash/Zsh homes, without startup files."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from progress_terminal_fixture import ProgressPane, visible_rows

REPO = Path(__file__).resolve().parents[1]
SHELLS = {name: shutil.which(name) for name in ('bash', 'zsh')}


class CommonTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dots-common-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / 'repo space ü'
        (self.repo / 'bin/lib').mkdir(parents=True)
        (self.repo / 'lib/dots').mkdir(parents=True)
        shutil.copy2(REPO / 'bin/lib/common.sh', self.repo / 'bin/lib/common.sh')
        (self.repo / 'scripts').mkdir()
        shutil.copy2(REPO / 'scripts/dirout', self.repo / 'scripts/dirout')
        for name in ('ui.bash', 'progress.bash', 'progress_render.bash', 'progress_helpers.bash',
                     'spinners.tsv', 'progress_bars.tsv', 'tmux_progress.py'):
            shutil.copy2(REPO / 'lib/dots' / name, self.repo / 'lib/dots' / name)
        self.fake = self.root / 'tools'
        self.fake.mkdir()
        self.env = dict(HOME=str(self.root), DOTS=str(self.repo),
                        ZDOTDIR=str(self.root), TMPDIR=str(self.root),
                        PATH=str(self.fake), TERM='dumb', LC_ALL='C.UTF-8',
                        DOTS_COLOR='never', DOTS_ICONS='never')
        for kind in ('CONFIG', 'DATA', 'STATE', 'CACHE'):
            self.env[f'XDG_{kind}_HOME'] = str(self.root / kind.lower())
        if os.environ.get('LD_PRELOAD'):
            self.env['LD_PRELOAD'] = os.environ['LD_PRELOAD']

    def run_shell(self, shell, script, **env):
        executable = SHELLS[shell]
        if not executable:
            self.skipTest(f'{shell} unavailable')
        flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
        return subprocess.run([executable, *flags, 'source "$DOTS/bin/lib/common.sh"\n' + script],
                              cwd=self.root, env=self.env | env, text=True,
                              capture_output=True, timeout=20)

    def both(self, script, stdout='', stderr='', code=0, **env):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                p = self.run_shell(shell, script, **env)
                self.assertEqual(p.returncode, code, p.stdout + p.stderr)
                self.assertEqual(p.stdout, stdout)
                self.assertEqual(p.stderr, stderr)

    def stub(self, name, body):
        path = self.fake / name
        path.write_text(f'#!{SHELLS["bash"]}\n{body}\n')
        path.chmod(0o755)
        return path

    def test_source_is_quiet_and_needs_no_tools(self):
        self.both('source "$DOTS/bin/lib/common.sh"; typeset -f so >/dev/null', PATH='')

    def test_path_membership_is_literal_and_idempotent(self):
        for name in ('space ü', 'literal[1]*', '-dash'):
            (self.root / name).mkdir()
        (self.root / 'file').touch()
        (self.root / 'broken').symlink_to('absent')
        self.both('''set -eu
PATH="$HOME/space ü"
prepath "$HOME/literal[1]*"
extpath "$HOME/-dash"
expected="$HOME/literal[1]*:$HOME/space ü:$HOME/-dash"
[[ $PATH == "$expected" ]]
prepath "$HOME/-dash"
extpath "$HOME/literal[1]*"
[[ $PATH == "$expected" ]]
for name in missing file broken; do
  if prepath "$HOME/$name"; then exit 10; fi
done
[[ $PATH == "$expected" ]]
if prepath; then exit 11; else [[ $? == 2 ]]; fi
if extpath "$HOME" extra; then exit 12; else [[ $? == 2 ]]; fi
PATH=''; extpath "$HOME/-dash"; [[ $PATH == "$HOME/-dash" ]]
unset PATH; prepath "$HOME/space ü"; [[ $PATH == "$HOME/space ü" ]]
''')

    def test_chcmd_executes_once_with_original_streams_and_status(self):
        self.both('''calls=0
once() { calls=$((calls+1)); printf 'out\n'; printf 'err\n' >&2; return 7; }
chcmd once
rc=$?
[[ $rc == 7 && $calls == 1 ]] || exit 10
if chcmd; then exit 11; else [[ $? == 2 ]]; fi
''', stdout='out\n', stderr='err\n')

    def test_so_keeps_arguments_and_source_effects(self):
        (self.root / 'one ü').write_text('result="${result:-}one"\n')
        (self.root / '-two').write_text('result="${result:-}two"\n')
        (self.root / 'empty').touch()
        self.both('''set -eu
so missing empty 'one ü' -two
[[ $result == onetwo ]]
result=''; so --first missing 'one ü' -two; [[ $result == one ]]
if so missing empty; then exit 12; else [[ $? == 1 ]]; fi
''')

    def test_so_returns_first_source_failure_and_continues(self):
        (self.root / 'bad').write_text('seen=bad; return 7\n')
        (self.root / 'good').write_text('seen="${seen:-}good"\n')
        self.both('''so bad good; rc=$?
[[ $rc == 7 && $seen == badgood ]] || exit 10
seen=''; so --first bad good; rc=$?
[[ $rc == 7 && $seen == bad ]] || exit 11
so --verbose bad; rc=$?; [[ $rc == 7 ]]
''', stderr='[x] source failed (7) | ./bad\n')

    def test_so_uses_checked_relative_file_not_path_shadow(self):
        (self.root / 'load').write_text('seen=local\n')
        (self.fake / 'load').write_text('seen=wrong\n')
        self.both('so load; [[ $seen == local ]]')

    def test_shellmod_uses_running_shell_and_keeps_alias(self):
        shared = self.repo / 'shells/shared'
        shared.mkdir(parents=True)
        (shared / 'aliases.sh').write_text('shared_aliases=yes\n')
        (shared / 'fzf.sh').write_text('override=wrong\n')
        backend = self.repo / 'lib/dots/shell'
        backend.mkdir()
        for shell in SHELLS:
            directory = self.repo / 'shells' / shell
            directory.mkdir(parents=True)
            (directory / f'fixture.{shell}').write_text(f'seen={shell}\n')
            (directory / f'fzf.{shell}').write_text('override=native\n')
            (backend / f'completion.{shell}').write_text(f'completion_source={shell}\n')
            with self.subTest(shell=shell):
                p = self.run_shell(shell, f'''shellmod fixture aliases fzf core/completion
[[ $seen == {shell} && $shared_aliases == yes && $override == native && $completion_source == {shell} ]] || exit 10
alias zieces
''', SHELL='/other/shell')
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn('shellmod', p.stdout)

    def test_checks_any_match_first_and_verbose_alias(self):
        (self.root / 'file').touch()
        (self.root / 'dir').mkdir()
        (self.root / 'broken').symlink_to('absent')
        self.both('''set -e
check missing file
checkdir file dir
if check broken; then exit 10; fi
if checkdir file; then exit 11; fi
check --verbose --first file ignored
check --verboss file
''', stdout='[+] found | file\n[+] found | file\n')

    def test_addir_creates_only_requested_directories_and_is_idempotent(self):
        mkdir = shutil.which('mkdir')
        (self.fake / 'mkdir').symlink_to(mkdir)
        self.both('''set -e
addir 'nested/space ü' --literal
addir 'nested/space ü' --literal
[[ -d 'nested/space ü' && -d --literal ]]
''')
        (self.root / 'file').write_text('keep')
        (self.root / 'broken').symlink_to('missing')
        self.both('addir file broken; [[ $? == 1 ]]',
                  stderr='[x] Not a directory: file\n[x] Not a directory: broken\n')
        self.assertEqual((self.root / 'file').read_text(), 'keep')
        self.assertTrue((self.root / 'broken').is_symlink())

    def test_addir_propagates_mkdir_failure(self):
        self.stub('mkdir', 'exit 9')
        self.both('addir --verbose missing; [[ $? == 9 ]]')
        self.assertFalse((self.root / 'missing').exists())

    def test_plain_filename_and_dirname_match_system_oracles(self):
        paths = ['', '/', '///', 'a', 'a/', 'a//b//', '/a//b/', 'a b/ü', '-dash', 'a/line\nnext']
        import shlex
        args = ' '.join(map(shlex.quote, paths))
        basename = shutil.which('basename')
        dirname = shutil.which('dirname')
        def oracle(command):
            return ''.join(subprocess.check_output([command, '--', p], text=True) for p in paths)
        self.both('filename ' + args, stdout=oracle(basename))
        self.both('dirout -r -- ' + args, stdout=oracle(dirname))

    def test_raw_paths_and_case_conversion_use_no_tools(self):
        self.both('''pathout -r -- '-n' 'space ü' $'line\nnext'
upper '-n' 'a\\b'
lower '-N' 'A\\B'
''', stdout='-n\nspace ü\nline\nnext\n-N A\\B\n-n a\\b\n',
                  PATH='', DOTS_COLOR='always', DOTS_ICONS='always')
        self.both('pathout "$HOME" "$HOME/a" "${HOME}suffix/a"',
                  stdout=f'~\n~/a\n{self.root}suffix/a\n')
        self.both('BLUE=B RST=R; dirout -r -j -c a/b', stdout='a/\n')

    def test_optional_eza_is_guarded_and_failure_falls_back(self):
        self.stub('eza', '''[[ $4 == --color=always && $5 == -- && $6 == '-dash' ]] || exit 20
case $3 in --icons=always) printf 'ICON -dash\n';; *) printf '\\033[31m-dash\\033[0m\n';; esac''')
        self.both('filename -dash; fileicon -dash', stdout='\x1b[31m-dash\x1b[0m\nICON\n')
        self.stub('eza', 'exit 1')
        self.both('filename a/b; fileicon a/b', stdout='b\n\n')

    def dirout_tools(self):
        for name in ('dirname', 'readlink'):
            (self.fake / name).symlink_to(shutil.which(name))

    def test_dirout_shared_policy_and_plain_data_for_both_entry_points(self):
        self.dirout_tools()
        for command in ('dirout', '"$BASH_EXE" "$DOTS/scripts/dirout"'):
            for mode in ('auto', 'never', 'always'):
                with self.subTest(command=command, mode=mode):
                    prefix, reset = ('\x1b[94m', '\x1b[0m') if mode == 'always' else ('', '')
                    env = dict(BASH_EXE=SHELLS['bash'], DOTS_COLOR=mode,
                               BLUE='wrong', RST='wrong', NO_COLOR='1', TERM='dumb')
                    self.both(command + ' -r -j -c a/b "space ü/file"',
                              stdout=f'{prefix}a/{reset}\n{prefix}space ü/{reset}\n', **env)
                    self.both(command + ' -r -j a/b "space ü/file"',
                              stdout='a/\nspace ü/\n', **env)
                    self.both(command + ' "$HOME/file" "$HOME/space ü/file" ./-dash/file',
                              stdout='~\n~/space ü\n./-dash\n', **env)
                    self.both(command, stdout=str(self.root.parent) + '\n', **env)

    def test_dirout_symlinked_script_and_missing_renderer_fallback(self):
        self.dirout_tools()
        (self.root / 'relative link').symlink_to(self.repo.relative_to(self.root) / 'scripts/dirout')
        (self.root / 'linked-dirout').symlink_to('relative link')
        command = '"$BASH_EXE" "$HOME/linked-dirout" -r -c a/b'
        env = dict(BASH_EXE=SHELLS['bash'], DOTS_COLOR='always')
        self.both(command, stdout='\x1b[94ma\x1b[0m\n', **env)
        foreign = self.root / 'foreign'
        (foreign / 'lib/dots').mkdir(parents=True)
        (foreign / 'lib/dots/ui.bash').write_text('printf wrong-renderer\n')
        p = subprocess.run([SHELLS['bash'], str(self.root / 'linked-dirout'), '-r', '-c', 'a/b'],
                           cwd=self.root, env=self.env | env | {'DOTS': str(foreign)},
                           text=True, capture_output=True, timeout=10)
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, '\x1b[94ma\x1b[0m\n', ''))
        (self.repo / 'lib/dots/ui.bash').unlink()
        self.both(command, stdout='a\n', **env)
        self.both('dirout -r -c a/b', stdout='a\n', **env)

    @unittest.skipUnless(os.name == 'posix', 'requires a native Unix PTY')
    def test_dirout_terminal_policy_for_helpers_and_standalone(self):
        import fcntl
        import pty
        import struct
        import termios
        self.dirout_tools()
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
            for command in ('dirout', '"$BASH_EXE" "$DOTS/scripts/dirout"'):
                for columns in (40, 120):
                    for mode, term, no_color, colored in (
                        ('auto', 'xterm-256color', '', True),
                        ('auto', 'xterm-256color', '1', False),
                        ('auto', 'dumb', '', False),
                        ('never', 'xterm-256color', '', False),
                        ('always', 'dumb', '1', True),
                    ):
                        with self.subTest(shell=shell, command=command, columns=columns, mode=mode, term=term, no_color=no_color):
                            master, slave = pty.openpty()
                            try:
                                fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, columns, 0, 0))
                                env = self.env | dict(BASH_EXE=SHELLS['bash'], DOTS_COLOR=mode, TERM=term,
                                                      NO_COLOR=no_color, BLUE='wrong', RST='wrong')
                                code = 'source "$DOTS/bin/lib/common.sh"; ' + command + ' -c -r "space ü/file"'
                                p = subprocess.run([executable, *flags, code], cwd=self.root, env=env,
                                                   stdout=slave, stderr=slave, timeout=10)
                                output = os.read(master, 8192).decode()
                                self.assertEqual(p.returncode, 0, output)
                                expected = '\x1b[94mspace ü\x1b[0m\r\n' if colored else 'space ü\r\n'
                                self.assertEqual(output, expected)
                            finally:
                                os.close(master)
                                os.close(slave)

    def test_messages_use_shared_policy_and_correct_streams(self):
        self.both('ok "done|path"; warn warning; err error',
                  stdout='[+] done | path\n', stderr='[!] warning\n[x] error\n')
        for shell in SHELLS:
            with self.subTest(shell=shell):
                p = self.run_shell(shell, 'ok done; err failed', DOTS_COLOR='always', DOTS_ICONS='always')
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn('\x1b[92m', p.stdout)
                self.assertIn('\x1b[91m', p.stderr)
                self.assertIn('', p.stdout)
                p = self.run_shell(shell, "err $'bad\\e[2J\\nline'", DOTS_COLOR='never')
                self.assertNotIn('\x1b', p.stderr)
                self.assertEqual(len(p.stderr.splitlines()), 1)
        self.both('ok done', stdout='[+] done\n', DOTS_COLOR='auto', DOTS_ICONS='auto', NO_COLOR='1')
        (self.repo / 'lib/dots/ui.bash').unlink()
        self.both('ok done; err failed', stdout='[+] done\n', stderr='[x] failed\n', DOTS_COLOR='always')

    @unittest.skipUnless(os.name == 'posix', 'requires a native Unix PTY')
    def test_terminal_message_policy_at_narrow_and_wide_widths(self):
        import fcntl
        import pty
        import struct
        import termios
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
            for columns in (40, 120):
                for mode, term, no_color, colored, icons in (
                    ('auto', 'xterm-256color', '', True, True),
                    ('auto', 'xterm-256color', '1', False, True),
                    ('auto', 'dumb', '', False, False),
                    ('never', 'xterm-256color', '', False, False),
                    ('always', 'dumb', '1', True, True),
                ):
                    with self.subTest(shell=shell, columns=columns, mode=mode, term=term, no_color=no_color):
                        master, slave = pty.openpty()
                        try:
                            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, columns, 0, 0))
                            env = self.env | dict(DOTS_COLOR=mode, DOTS_ICONS=mode, TERM=term,
                                                  NO_COLOR=no_color, COLUMNS=str(columns))
                            script = 'source "$DOTS/bin/lib/common.sh"; ok "done|space ü/-dash"; warn warning; err failed'
                            p = subprocess.run([executable, *flags, script], cwd=self.root, env=env,
                                               stdout=slave, stderr=slave, timeout=10)
                            output = os.read(master, 8192).decode()
                            self.assertEqual(p.returncode, 0, output)
                            self.assertEqual('\x1b[' in output, colored)
                            self.assertEqual('' in output, icons)
                            self.assertIn('done | space ü/-dash', output)
                            self.assertIn('warning', output)
                            self.assertIn('failed', output)
                        finally:
                            os.close(master)
                            os.close(slave)

    def test_has_accepts_functions_and_checks_every_command(self):
        self.both('''present() { :; }
has present 'printf argument' || exit 10
if has present absent; then exit 11; fi
if has; then exit 12; fi
has -v absent; [[ $? == 1 ]]
''', stderr='[x] absent not found\n')

    def test_installed_status_uses_only_fixture_package_database(self):
        self.stub('dpkg-query', '''[[ $1 == -W && $2 == '-f=${db:Status-Status}' && $3 == -- ]] || exit 10
case $4 in installed|held) printf 'installed';; removed) printf 'config-files';; *) exit 1;; esac''')
        self.both('''is_installed installed || exit 10
is_installed held || exit 14
if is_installed removed; then exit 11; fi
if is_installed missing; then exit 12; fi
if is_installed; then exit 13; else [[ $? == 2 ]]; fi
''')
        self.both('if is_installed installed; then exit 10; fi', PATH='')


    def test_loading_defines_helpers_without_initializing_arrays_or_styles(self):
        self.both('''set -eu
[[ ! ${FG+x} && ! ${BG+x} && ! ${COLOR+x} && ! ${DOTS_UI_RESET+x} ]]
[[ ! ${RED+x} && ! ${SETUP_COLORS_COMPLETE+x} ]]
trap ':' INT
before=$(trap)
source "$DOTS/bin/lib/common.sh"
[[ $(trap) == "$before" ]]
[[ ! ${FG+x} && ! ${DOTS_UI_RESET+x} ]]
for helper in has so color_array fg_array bg_array build_color_arrays setup_colors log_info fmt_title_border \
              spinner run_with_spinner progbar progress_bar run_with_progbar run_with_progress_bar; do
  typeset -f "$helper" >/dev/null
done
if typeset -f _dots_progress_helper >/dev/null; then exit 10; fi
spinner 99999999
run_with_progbar --exec true
if typeset -f _dots_progress_init >/dev/null; then exit 11; fi
''', PATH='')

    def test_arrays_are_exact_global_repeatable_and_do_not_leak_counters(self):
        self.both(r'''set -eu
j=17; i=sentinel; ESC=sentinel
build_color_arrays
for ((n=0; n<256; n++)); do
  [[ ${FG[$n]} == $'\e'"[38;5;${n}m" ]] || exit 10
  [[ ${BG[$n]} == $'\e'"[48;5;${n}m" ]] || exit 11
  [[ ${COLOR[$n]} == $'\e'"[38;5;${n}mcolor $n" ]] || exit 12
done
[[ ${#FG[@]} == 256 && ${#BG[@]} == 256 && ${#COLOR[@]} == 256 ]]
FG[extra]=bad; BG[extra]=bad; COLOR[extra]=bad
build_color_arrays
[[ ${#FG[@]} == 256 && ${#BG[@]} == 256 && ${#COLOR[@]} == 256 ]]
[[ $j == 17 && $i == sentinel && $ESC == sentinel ]]
[[ ! ${_common_index+x} ]]
''', PATH='', DOTS_COLOR='always', DOTS_ICONS='always')

    def test_common_neither_creates_nor_overwrites_legacy_globals(self):
        self.both('''set -eu
build_color_arrays
setup_colors
source "$DOTS/bin/lib/common.sh"
[[ ! ${RED+x} && ! ${BLUE+x} && ! ${BOLD+x} && ! ${RST+x} && ! ${COLORS+x} ]]
RED=red BLUE=blue BOLD=bold RST=reset COLORS=caller
source "$DOTS/bin/lib/common.sh"
build_color_arrays
setup_colors
[[ $RED == red && $BLUE == blue && $BOLD == bold && $RST == reset && $COLORS == caller ]]
''', PATH='')

    def test_compatibility_profile_keeps_color_arrays_explicit(self):
        (self.repo / 'shells').mkdir()
        shutil.copy2(REPO / 'shells/profile', self.repo / 'shells/profile')
        self.both('''set -eu
source "$DOTS/shells/profile"
[[ ! ${FG+x} && ! ${BG+x} && ! ${COLOR+x} ]]
build_color_arrays
[[ ${#FG[@]} == 256 && ${#BG[@]} == 256 && ${#COLOR[@]} == 256 ]]
[[ ! ${RED+x} && ! ${BLUE+x} && ! ${BOLD+x} && ! ${RST+x} && ! ${COLORS+x} ]]
RED=red BLUE=blue BOLD=bold RST=reset COLORS=caller
source "$DOTS/shells/profile"
[[ $RED == red && $BLUE == blue && $BOLD == bold && $RST == reset && $COLORS == caller ]]
''', PATH='')

    def test_logging_and_formatting_share_policy_and_preserve_named_colors(self):
        self.both('''RED=red BLUE=blue BOLD=bold RESET=reset
log_info info; log_success success; log_warning warning; log_error error
fmt_key key; fmt_value value; fmt_cmd cmd; fmt_path path; printf '\n'
fmt_title title; fmt_title_underline underline; fmt_title_border box
[[ $RED == red && $BLUE == blue && $BOLD == bold && $RESET == reset ]]
''', stdout='[i] info\n[+] success\nkeyvaluecmdpath\n title \nunderline\n+-----+\n| box |\n+-----+\n',
                  stderr='[!] warning\n[x] error\n')
        (self.repo / 'lib/dots/ui.bash').unlink()
        self.both('log_info info; fmt_path path', stdout='[i] info\npath', DOTS_COLOR='always')

    def test_spinner_commands_run_once_and_preserve_status_streams_and_traps(self):
        self.both('''trap ':' INT TERM WINCH
before=$(trap)
run_with_spinner 'printf out; printf err >&2; return 7' 1 work
rc=$?
[[ $rc == 7 ]] || exit 10
[[ $(trap) == "$before" ]] || exit 11
run_with_spinner 'printf x >> "$HOME/count"' 19 done 1
if run_with_spinner; then exit 12; else [[ $? == 2 ]]; fi
if spinner invalid; then exit 13; else [[ $? == 2 ]]; fi
spinner 99999999 1 quiet
''', stdout='out[+] Success!\n', stderr='err', DOTS_PROGRESS='never', PATH='')
        self.assertEqual((self.root / 'count').read_text(), 'xx')
        self.both("run_with_spinner 'return 9' 1 failure 1; [[ $? == 9 ]]", stderr='[x] Failed!\n')
        self.stub('--quiet-child', "printf literal")
        self.both('run_with_spinner -- --quiet-child 1 literal', stdout='literal')
        self.both('run_with_spinner --quiet-child "return 7" 19 completion 1; [[ $? == 7 ]]',
                  stderr='[x] Failed!\n')

    def test_progress_help_and_preset_lists(self):
        helpers = ('spinner', 'run_with_spinner', 'progbar', 'progress_bar',
                   'run_with_progbar', 'run_with_progress_bar')
        for shell in SHELLS:
            with self.subTest(shell=shell):
                for helper in helpers:
                    help_text = self.run_shell(shell, f'{helper} --help', COLUMNS='40', PATH='')
                    self.assertEqual((help_text.returncode, help_text.stderr), (0, ''))
                    self.assertIn(helper, help_text.stdout)
                    self.assertIn('--style', help_text.stdout)
                    self.assertIn('--list', help_text.stdout)
                    self.assertEqual('--exec' in help_text.stdout, helper != 'spinner')
                    self.assertTrue(all(len(line) <= 40 for line in help_text.stdout.splitlines()), help_text.stdout)
                rows = [row.split('\t') for row in (self.repo / 'lib/dots/spinners.tsv').read_text().splitlines()]
                for icons in ('never', 'always'):
                    result = self.run_shell(shell, f'spinner --list --icons={icons}', PATH='')
                    self.assertEqual((result.returncode, result.stderr), (0, ''))
                    self.assertEqual([row.split(maxsplit=2) for row in result.stdout.splitlines()],
                                     [row if icons == 'always' else row[:2] for row in rows])

    def test_progress_bar_list_previews_every_preset_to_the_last_safe_cell(self):
        for width in (40, 80, 120):
            for icons in ('never', 'always'):
                with self.subTest(width=width, icons=icons):
                    expected = []
                    for prefix, glyphs in [('0 default ', '[━-]'), ('1 nerd-font ', ''), ('2 ascii ', '[#-]')]:
                        left, full, empty, right = glyphs if icons == 'always' else '[#-]'
                        size = width - len(prefix) - 3
                        filled = size * 2 // 5
                        expected.append(prefix + left + full * filled + empty * (size - filled) + right + '\n')
                    self.both('set -eu; progbar --list; progress_bar list; run_with_progress_bar --list',
                              COLUMNS=str(width), DOTS_ICONS=icons, PATH='', stdout=''.join(expected)*3)
        for shell in SHELLS:
            result = self.run_shell(shell, """source "$DOTS/lib/dots/ui.bash"
_DOTS_STYLE_ICONS[progress.bar.left]=''
_DOTS_STYLE_ICONS[progress.bar.right]=''
_DOTS_STYLE_ICONS[progress.bar.filled]='='
_DOTS_STYLE_COLORS[progress.filled]=35
progress_bar --list --icons always --color always""", COLUMNS='40', PATH='')
            self.assertEqual((result.returncode, result.stderr), (0, ''))
            self.assertIn('\x1b[35m'+'='*11, result.stdout)
            self.assertIn('\x1b[35m', result.stdout)

    def test_counted_bar_exec_preserves_literal_arguments_and_status_when_redirected(self):
        self.both(r'''probe() { printf '<%s>' "$@"; printf child >&2; return 7; }
for helper in progbar progress_bar run_with_progbar run_with_progress_bar; do
  "$helper" -s 1 -m Downloading 350 500 --exec probe 'two words' '--exec' '$(false)'
  [[ $? == 7 ]] || exit 10
  "$helper" --show-result 70 --exec=printf ok
done
''', stdout=('<two words><--exec><$(false)>ok[+] Success!\n')*4, stderr='child'*4, PATH='')

    @unittest.skipUnless(os.name == 'posix', 'requires a native Unix PTY')
    def test_counted_command_prints_measured_bar_before_child_on_termux(self):
        for shell, executable in SHELLS.items():
            if not executable: continue
            with self.subTest(shell=shell):
                output = self.capture_spinner(shell, 'Downloading', dict(TERM='xterm-256color',
                    PREFIX='/example/usr', TERMUX_VERSION='fixture', DOTS_ICONS='always', COLUMNS='40'),
                    expect_frame=False, invocation='probe() { printf CHILD; }; '
                    'progress_bar -s 1 -m Downloading 350 500 --exec probe')
                self.assertEqual(output, 'Downloading ' + ''*14 + ''*7 + ' 70%\r\nCHILDDONE')

    def test_progress_bar_snapshots_presets_config_and_overrides(self):
        for width in (40, 80, 120):
            with self.subTest(width=width):
                half = (width - 7) // 2
                self.both('''set -eu
_DOTS_CLI_PROGRESS_BAR=nerd-font
progbar --icons always 0
progress_bar --style=1 --icons=always 04 08
progbar -s nerd-font --icons always 100
progbar --preset ascii --icons always 50
progbar --mode none 5
progbar --progress=bar --icons never 50
''', COLUMNS=str(width), PATH='', stdout=(
                    '' + '' * (width - 6) + ' 0%\n' +
                    '' + '' * half + '' * (width - 7 - half) + ' 50%\n' +
                    '' + '' * (width - 8) + ' 100%\n' +
                    ('[' + '#' * half + '-' * (width - 7 - half) + '] 50%\n') * 2))
        self.both(r'''progbar --message $'safe\e' --color never --icons never -- 1 4''',
                  COLUMNS='29', PATH='', stdout='safe\\u001b [##---------] 25%\n')
        for shell in SHELLS:
            with self.subTest(shell=shell):
                result = self.run_shell(shell, '''_DOTS_CLI_SPINNER=nerd-font
progbar --mode both --icons always --color always -m Message 50
progbar --mode spinner --icons always 50
printf '%s/%s' "$DOTS_COLOR" "$DOTS_ICONS"''', PATH='', DOTS_PROGRESS='never')
                self.assertEqual((result.returncode, result.stderr), (0, ''))
                self.assertIn('\x1b[96m', result.stdout)
                self.assertIn('Message', result.stdout)
                self.assertTrue(result.stdout.endswith(' 50%\nnever/never'), result.stdout)

    def test_progress_exec_forwards_literal_arguments_and_command_status(self):
        self.both(r'''probe() {
  printf '<%s>' "$@"
  printf 'err' >&2
  return 7
}
trap ':' INT TERM WINCH
before=$(trap)
run_with_progbar --preset=nerd-font --color never --icons never --show-result --exec probe \
  '' '--style' 'two words' '$HOME' '$(printf unsafe)' 'ü'
[[ $? == 7 && $(trap) == "$before" ]] || exit 10
run_with_progress_bar --quiet-child --no-result -- 'printf trusted' 1 saved 1
run_with_progbar --no-result -- 'return 2'
[[ $? == 2 ]] || exit 11
run_with_spinner --show-result -s 20 -m 'message' --exec=printf ':%s' '$(false)'
''', stdout='<><--style><two words><$HOME><$(printf unsafe)><ü>trusted:$(false)[+] Success!\n',
                  stderr='err[x] Failed!\n', PATH='')

    def test_progress_rejects_bad_inputs_before_starting_work(self):
        self.both(r'''set -eu
reject() { if "$@" 2>/dev/null; then exit 30; else [[ $? == 2 ]] || exit 31; fi; }
work() { printf ran > "$HOME/ran"; }
reject run_with_spinner --preset unknown --exec work
reject run_with_progbar --preset 20 work
reject run_with_progbar --mode magic work
reject run_with_spinner --color invalid work
reject run_with_progress_bar --icons bogus work
reject run_with_spinner --exec
reject run_with_spinner --show-result=work
reject run_with_spinner --pid 1 work
reject run_with_progbar work 2 label bogus
reject spinner --exec work
reject spinner 0
reject progbar --pid -1
reject progress_bar --pid=1 10
reject progbar 101
reject progbar --pid 1 --exec work
reject progbar --show-result 10
reject progbar 2 1 --exec work
reject progbar 1 0 --exec work
reject progbar 1 2 --exec
reject progbar 1 2 3 --exec work
reject progbar 'a[$(work)]' 10 --exec work
reject run_with_progbar 101 --exec work
reject progbar 1 0
reject progbar '1+1'
reject progbar 'a[$(work)]'
reject progbar 1 100000000000000000000
[[ ! -e $HOME/ran ]]
progbar --style unknown 100
''', code=2, stderr='progbar received invalid arguments. Try progbar --help.\n', PATH='')

    def test_shared_progress_rows_fill_width_and_resolve_custom_spans_without_tools(self):
        self.both('''set -eu
source "$DOTS/lib/dots/ui.bash"
source "$DOTS/lib/dots/progress_render.bash"
typeset -A _dpr_colors _dpr_symbols
_DOTS_STYLE_ICONS[progress.bar.filled]='='
_DOTS_STYLE_ICONS[progress.bar.empty]='.'
_DOTS_STYLE_ICONS[progress.bar.left]='('
_DOTS_STYLE_ICONS[progress.bar.right]=')'
_DOTS_STYLE_COLORS[progress.filled]='31'
_DOTS_STYLE_COLORS[progress.empty]='32'
_DOTS_STYLE_COLORS[progress.surround]='33'
_DOTS_STYLE_COLORS[progress.percentage]='35'
_dots_progress_init 1 0
for columns in 8 40 80 120; do
  width=$((columns-1))
  _dots_progress_rows "$width" both 0 / 270000 1 3 2 4 'npm - Downloading file'
  [[ ${#_dpr_top_plain} == "$width" ]]
  (( ${#_dpr_bottom_plain} <= width ))
  [[ $_dpr_top == *$'\\e[33m('* && $_dpr_top == *$'\\e[35m27%'* ]]
  if ((columns>=40)); then
    [[ $_dpr_top == *$'\\e[31m='* && $_dpr_top == *$'\\e[32m.'* ]]
    [[ $_dpr_bottom_plain == '/ 2/4 · npm - '* && $_dpr_bottom_plain == *' 33%' ]]
    [[ $_dpr_bottom_plain != *step* && $_dpr_top_plain != *Overall* ]]
    [[ ${#_dpr_bottom_plain} == "$width" ]]
  fi
done
_DOTS_STYLE_ICONS[progress.bar.filled]='━'
_DOTS_STYLE_ICONS[progress.bar.left]=''
_DOTS_STYLE_ICONS[progress.bar.right]=''
_dots_progress_init 0 0
[[ ${_dpr_symbols[filled]} == '#' && ${_dpr_symbols[left]} == '' ]]
_dots_progress_rows 39 both 0 / 500000 1 2 2 4 'work'
[[ ${#_dpr_top_plain} == 39 && $_dpr_top_plain == '#'* && $_dpr_top_plain == *' 50%' ]]
_DOTS_STYLE_ICONS[progress.bar.filled]=$'\\e[31m'
_dots_progress_init 0 0
[[ ${_dpr_symbols[filled]} == '#' ]]
_DOTS_STYLE_ICONS[progress.bar.filled]='&'
_DOTS_STYLE_ICONS[progress.bar.empty]='\\'
_dots_progress_init 0 0
_dots_progress_rows 12 bar 0 / 500000 0 0 0 0 ''
expected='&&&&'
for unused in 1 2 3 4; do expected+='\\'; done
expected+=' 50%'
[[ $_dpr_top_plain == "$expected" ]]
_dots_progress_clean $'wide 界 and e\\u0301 plus \\e[31m'
[[ $REPLY == 'wide \\u754c and e\\u0301 plus \\u001b[31m' ]]
_dots_progress_rows 39 both 0 / 0 1 3 1 1 "$REPLY"
[[ ${#_dpr_bottom_plain} == 39 ]]
''', PATH='')

    def capture_spinner(self, shell, label, settings, *, expect_frame, style=19, frames=1,
                        invocation='run_with_spinner "$3" "$4" "$1"'):
        import errno
        import pty
        from concurrent.futures import ThreadPoolExecutor

        master, slave = pty.openpty()
        release = self.root / 'finish-spinner'
        release.unlink(missing_ok=True)

        def read_output():
            data = bytearray()
            while True:
                try:
                    chunk = os.read(master, 8192)
                except OSError as error:
                    if error.errno == errno.EIO:  # Linux PTY after its last slave closes.
                        break
                    raise
                if not chunk:
                    break
                data.extend(chunk)
                if expect_frame and data.count(b'\x1b8') >= frames and not release.exists():
                    release.touch()
            return visible_rows(bytes(data)).decode()

        command = 'while [[ ! -f $finish ]]; do sleep .03; done' if expect_frame else 'sleep .8'
        script = ('source "$DOTS/bin/lib/common.sh"; finish=$2; ' + invocation + ' && printf DONE')
        flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
        try:
            with ThreadPoolExecutor(max_workers=1) as reader:
                capture = reader.submit(read_output)
                try:
                    result = subprocess.run([SHELLS[shell], *flags, script, 'spinner-fixture',
                                             label, str(release), command, str(style)], cwd=self.root,
                                            env=self.env | settings, stdout=slave, stderr=slave, timeout=10)
                finally:
                    os.close(slave)
                    release.touch()
                output = capture.result(timeout=3)
        finally:
            os.close(master)
        self.assertEqual(result.returncode, 0, output)
        return output

    def test_c_locale_footer_paints_whole_glyphs(self):
        script = r'''source "$DOTS/lib/dots/progress_render.bash"
if [[ $1 == byte ]]; then unsetopt multibyte; fi
marker=━
typeset -A _dpr_symbols _dpr_colors
_dpr_live=1 _dpr_width=39 _dpr_height=24
_dots_progress_init 0 1
_dots_progress_spinner "$DOTS/lib/dots" nerd-font
_dots_progress_rows 39 both 0 "${REPLY:0:1}" 500000 1 2 1 3 Waiting
_dots_progress_footer
printf '%s %d' "$LC_ALL" "${#marker}"
'''
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            for mode in (('auto', 'byte') if shell == 'zsh' else ('auto',)):
                with self.subTest(shell=shell, mode=mode):
                    flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
                    result = subprocess.run([executable, *flags, script, 'fixture', mode],
                                            cwd=self.root, env=self.env | {'LC_ALL': 'C', 'DOTS_ICONS': 'always'},
                                            capture_output=True, check=True, timeout=5)
                    # Decode before the test fixture joins addressed cells so
                    # it cannot hide UTF-8 split by a cursor movement.
                    result.stderr.decode('utf-8')
                    self.assertIn(b'\x1b[39G', result.stderr)
                    self.assertNotIn(b'\x1b[@', result.stderr)
                    text = visible_rows(result.stderr).decode('utf-8')
                    if result.stdout == b'C 1':
                        self.assertIn('━', text)
                        self.assertIn(' 1/3 · Waiting', text)
                    else:
                        self.assertEqual(result.stdout, b'C 3')
                        self.assertTrue(result.stderr.isascii())
                        self.assertIn('[#', text)
                        self.assertIn('| 1/3 - Waiting', text)

    def test_standalone_tmux_helper_matches_shared_implementation(self):
        helper = REPO / 'plugins/git-it/lib/tmux_progress.py'
        if not (helper.parent / 'progress.bash').is_file():
            self.skipTest('standalone git-it checkout unavailable')
        self.assertEqual(helper.read_bytes(), (REPO / 'lib/dots/tmux_progress.py').read_bytes())

    def test_guarded_footer_waits_for_four_terminal_rows(self):
        self.both(r'''source "$DOTS/lib/dots/progress_render.bash"
_dpr_drawn=0 _dpr_width=39 _dpr_color=0 _dpr_top=top _dpr_bottom=bottom
for _dpr_layout in inline bottom; do
  for _dpr_height in 2 3 4; do
    frame=$(_dots_progress_footer 2>&1)
    if (( _dpr_height == 4 )) || [[ $_dpr_layout == bottom && $_dpr_height == 3 ]]; then
      [[ $frame == *top* && $frame == *bottom* ]] || exit 1
    else
      [[ -z $frame ]] || exit 2
    fi
  done
  if [[ $_dpr_layout != bottom ]]; then
    _dpr_height=4
    for _dpr_fresh in 0 1; do
      frame=$(_dots_progress_footer 2>&1)
      if (( _dpr_fresh )); then [[ $frame == $'\eD\r'* ]] || exit 5
      else [[ $frame == $'\eD\eD\r'* ]] || exit 6; fi
    done
    cleanup=$(LINES=1; _dpr_drawn=1; _dots_progress_clear_footer 2>&1; printf end)
    [[ $cleanup == $'\r\nend' ]] || exit 3
    for LINES in 2 3; do
      cleanup=$(_dpr_drawn=1; _dots_progress_clear_footer 2>&1)
      [[ $cleanup == *$'\e[9999M' ]] || exit 4
    done
  fi
done''')

    @unittest.skipUnless(os.name == 'posix', 'requires a native Unix PTY')
    def test_live_bar_runner_and_pid_monitor_use_the_same_presets(self):
        (self.fake / 'sleep').symlink_to(shutil.which('sleep'))
        settings = dict(TERM='xterm-256color', COLUMNS='80')
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            for invocation in (
                'run_with_progbar --quiet-child --icons always -s 1 -m "$1" -- "$3"',
                'quiet() { while [[ ! -f $finish ]]; do sleep .03; done; }; '
                'run_with_progress_bar --mode both --icons=always --style nerd-font --message="$1" --exec quiet',
                '(while [[ ! -f $finish ]]; do sleep .03; done) & job=$!; '
                'progbar --pid="$job" --icons always --preset=nerd-font -m "$1" && wait "$job"',
            ):
                with self.subTest(shell=shell, invocation=invocation):
                    output = self.capture_spinner(shell, 'waiting', settings, expect_frame=True,
                                                  frames=2, invocation=invocation)
                    self.assertIn('waiting ', output)
                    self.assertIn('waiting ', output)
                    self.assertEqual('⠋' in output, '--mode both' in invocation)
                    self.assertTrue(output.endswith('DONE'))

    @unittest.skipUnless(os.name == 'posix', 'requires a native Unix PTY')
    def test_ellipsis_spinner_cycles_by_id_and_name(self):
        (self.fake / 'sleep').symlink_to(shutil.which('sleep'))
        settings = dict(DOTS_PROGRESS='spinner', TERM='xterm-256color', DOTS_ICONS='always')
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            for selector in (21, 'ellipsis'):
                with self.subTest(shell=shell, selector=selector):
                    output = self.capture_spinner(shell, 'working', settings, expect_frame=True,
                                                  style=selector, frames=4)
                    self.assertEqual(re.findall(r'(\.+ *) 1/1', output)[:4], ['.  ', '.. ', '...', '.  '], output)

    @unittest.skipUnless(os.name == 'posix', 'requires a native Unix PTY')
    def test_counting_rods_cycle_by_id_and_name(self):
        (self.fake / 'sleep').symlink_to(shutil.which('sleep'))
        settings = dict(DOTS_PROGRESS='spinner', TERM='xterm-256color', DOTS_ICONS='always')
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            for selector in (22, 'counting-rods'):
                with self.subTest(shell=shell, selector=selector):
                    output = self.capture_spinner(shell, 'working', settings, expect_frame=True,
                                                  style=selector, frames=6)
                    self.assertEqual(''.join(re.findall(r'([𝍠𝍡𝍢𝍣𝍤]) 1/1', output)[:6]), '𝍠𝍡𝍢𝍣𝍤𝍠', output)

    @unittest.skipUnless(os.name == 'posix', 'requires a native Unix PTY')
    def test_nerd_font_style_cycles_and_respects_icon_policy(self):
        (self.fake / 'sleep').symlink_to(shutil.which('sleep'))
        settings = dict(DOTS_PROGRESS='spinner', TERM='xterm-256color', DOTS_ICONS='always')
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            with self.subTest(shell=shell):
                output = self.capture_spinner(shell, 'working', settings, expect_frame=True, style=20, frames=7)
                self.assertEqual(''.join(c for c in output if c in '')[:7], '')
                plain = self.capture_spinner(shell, 'working', dict(settings, DOTS_ICONS='never'),
                                             expect_frame=True, style=20)
                self.assertIn('/ 1/1', plain)
                self.assertNotIn('', plain)

    @unittest.skipUnless(os.name == 'posix', 'requires a native Unix PTY')
    def test_spinner_terminal_animation_and_disabled_fallback(self):
        (self.fake / 'sleep').symlink_to(shutil.which('sleep'))
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            for progress in ('auto', 'never', 'none', 'spinner', 'bar', 'both'):
                with self.subTest(shell=shell, progress=progress):
                    enabled = progress not in ('never', 'none')
                    output = self.capture_spinner(shell, 'working',
                                                  dict(DOTS_PROGRESS=progress, TERM='xterm-256color', COLUMNS='40'),
                                                  expect_frame=enabled)
                    self.assertIn('DONE', output)
                    self.assertEqual('working' in output, enabled)
                    self.assertEqual('[#' in output or '[-' in output, progress in ('auto','bar','both'))
                    self.assertNotRegex(output, r'\x1b\[[0-9;]*m')
                    if enabled:
                        self.assertNotIn('Overall', output)
                        self.assertIn('0%', output)
                        self.assertIn('1/1', output)
                        self.assertNotIn('step 1/1', output)
                    self.assertNotIn('⏳', output)  # Explicit ASCII icons.

    @unittest.skipUnless(os.name == 'posix', 'requires a native Unix PTY')
    def test_spinner_wide_activity_and_legacy_frames_stay_within_terminal(self):
        import re
        import unicodedata
        (self.fake/'sleep').symlink_to(shutil.which('sleep'))
        for shell,executable in SHELLS.items():
            if not executable: continue
            with self.subTest(shell=shell):
                label='wide 界 e\u0301 '+'x'*80
                output=self.capture_spinner(shell,label,dict(DOTS_PROGRESS='both',DOTS_COLOR='always',
                    DOTS_ICONS='always',TERM='xterm-256color',COLUMNS='40'),expect_frame=True)
                self.assertTrue(output.endswith('DONE'),output)
                plain=re.sub(r'\x1b(?:\[[0-?]*[ -/]*[@-~]|[78D])','',output)
                self.assertIn('wide \\u754c e\\u0301',plain)
                self.assertNotIn('⏳',plain); self.assertNotIn('⌛',plain)
                for line in plain.splitlines():
                    cells=sum(0 if unicodedata.combining(c) else
                              2 if unicodedata.east_asian_width(c) in ('W','F') else 1 for c in line)
                    self.assertLess(cells,40,repr(line))

    @unittest.skipUnless(shutil.which('tmux'), 'private tmux terminal unavailable')
    def test_spinner_preserves_child_lines_and_partial_output_across_resize(self):
        for tool in ('sleep', 'stty'):
            (self.fake / tool).symlink_to(shutil.which(tool))
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            with self.subTest(shell=shell):
                advance, finish = (self.root / (shell + suffix) for suffix in ('-advance', '-finish'))
                env = self.env | dict(TERM='xterm-256color', SHELL=executable,
                                      TMUX_TMPDIR=str(self.root), DOTS_PROGRESS='both')
                script = r'''source "$DOTS/bin/lib/common.sh"
unset TMUX TMUX_PANE
for ((i=0;i<32;i++)); do printf 'previous %d\n' "$i"; done
printf 'partial'
child() {
  while [[ ! -e $1 ]]; do sleep .03; done
  printf ' joined\nfirst child line\n'
  printf 'child diagnostic\n' >&2
  printf 'last child line\nunterminated'
  while [[ ! -e $2 ]]; do sleep .03; done
  return 7
}
advance=$1 finish=$2
run_with_spinner 'child "$advance" "$finish"' 1 waiting
printf ' result %d\n' "$?"
sleep 10
'''
                flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
                pane = ProgressPane(self, self.root, env, [executable, *flags, script, 'spinner-fixture',
                                                          str(advance), str(finish)], width=120, height=12)
                try:
                    pane.wait_for(lambda rows: any('waiting' in row for row in rows))
                    pane.resize(40, 24)
                    pane.wait_for(lambda rows: '[' + '-' * 34 + '] 0%' in rows)
                    advance.touch()
                    pane.wait_for(lambda rows: 'unterminated' in rows)
                    pane.resize(80, 12)
                    finish.touch()
                    rows = pane.wait_for(lambda lines: any('result 7' in line for line in lines))
                    self.assertEqual([row for row in rows if row], [f'previous {i}' for i in range(32)] +
                                     ['partial joined', 'first child line', 'child diagnostic',
                                      'last child line', 'unterminated result 7'])
                finally:
                    pane.close()

    @unittest.skipUnless(shutil.which('tmux'), 'private tmux terminal unavailable')
    def test_termux_quiet_child_helpers_animate_across_rotation(self):
        import signal
        for tool in ('sleep', 'stty', 'tmux', 'python3'):
            (self.fake / tool).symlink_to(shutil.which(tool))
        self.stub('quiet-job', 'printf "%s" "$$" > "$HOME/quiet-job.pid"; exec sleep 30')
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            for helper in ('spinner', 'run_with_spinner'):
                with self.subTest(shell=shell, helper=helper):
                    gate = self.root / (shell + helper)
                    env = self.env | dict(TERM='xterm-256color', TERMUX_VERSION='fixture',
                                          PREFIX='/example/usr', DOTS_PROGRESS='both')
                    script = r'''source "$DOTS/bin/lib/common.sh"
gate=$1
quiet() { [[ -t 1 && -t 2 ]] || return 80; while [[ ! -f $gate ]]; do sleep .03; done; return 7; }
printf 'completed\n'
if [[ $2 == spinner ]]; then
  quiet &
  job=$!
  spinner --quiet-child "$job" 19 'Quiet operation'
  wait "$job"; rc=$?
else
  run_with_spinner --quiet-child quiet 19 'Quiet operation'; rc=$?
fi
printf 'result %d\n' "$rc"
if [[ $2 == run_with_spinner ]]; then
  printf '%s' "$$" > "$gate.pid"
  run_with_spinner --quiet-child 'exec quiet-job' 1 'Interrupted operation'
  printf 'interrupted %d\n' "$?"
fi
sleep 10
'''
                    flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
                    pane = ProgressPane(self, self.root, env, [executable, *flags, script, 'fixture',
                                                              str(gate), helper], width=80, height=18)
                    try:
                        pane.require_float(self)
                        for width, height in ((80, 18), (120, 10), (40, 24), (80, 18)):
                            pane.resize(width, height)
                            meter = '[' + '-' * (width - 6) + '] 0%'
                            rows = pane.wait_live(lambda rows: meter in rows and
                                                 any('Quiet operation' in row for row in rows))
                            visible = [row for row in rows if row]
                            self.assertEqual(visible[0], meter)
                            self.assertEqual(len(visible), 2)
                            self.assertEqual(pane.lines()[0], 'completed')
                        gate.touch()
                        rows = pane.wait_for(lambda rows: 'result 7' in rows)
                        self.assertEqual([row for row in rows if row], ['completed', 'result 7'])
                        if helper == 'run_with_spinner':
                            pane.wait_live(lambda rows: any('Interrupted operation' in row for row in rows))
                            child = int((self.root / 'quiet-job.pid').read_text())
                            os.kill(int(gate.with_suffix('.pid').read_text()), signal.SIGTERM)
                            rows = pane.wait_for(lambda rows: 'interrupted 143' in rows)
                            self.assertEqual([row for row in rows if row], ['completed', 'result 7', 'interrupted 143'])
                            with self.assertRaises(ProcessLookupError):
                                os.kill(child, 0)
                    finally:
                        pane.close()

    @unittest.skipUnless(shutil.which('tmux'), 'private tmux terminal unavailable')
    def test_direct_progress_preserves_partial_hook_output_on_the_controlling_tty(self):
        for tool in ('sleep', 'stty'):
            (self.fake / tool).symlink_to(shutil.which(tool))
        env = self.env | dict(TERM='xterm-256color', TERMUX_VERSION='fixture', PREFIX='/example/usr',
                              DOTS_PROGRESS='both', DOTS_PROGRESS_HUMAN='1')
        for surface in ('dots', 'git-it'):
            plugin = REPO / 'plugins/git-it'
            if surface == 'git-it' and not (plugin / 'lib/progress.bash').exists():
                continue
            with self.subTest(surface=surface):
                gate = self.root / surface
                script = r'''unset TMUX TMUX_PANE
gate=$1
printf 'before\n'
hook() { printf 'hook partial' >/dev/tty; sleep .8; : > "$gate.hook"; while [[ ! -f $gate ]]; do sleep .02; done; }
if [[ $2 == dots ]]; then
  source "$DOTS/lib/dots/ui.bash"
  source "$DOTS/lib/dots/progress.bash"
  _dots_progress_fresh_line=1
  dots::progress_external 'External phase'
  hook >/dev/null 2>&1
  dots::progress_start 'Checking result' 1 4
  while [[ ! -f $gate.stop ]]; do sleep .03; done
  dots::progress_stop
else
  source "$3/lib/core.bash"
  source "$3/lib/progress.bash"
  JSON=0 COLOR=never; colors
  progress_fresh_line=1
  progress_run 'External phase' hook
  progress_start 'Checking result' 1 4
  while [[ ! -f $gate.stop ]]; do sleep .03; done
  progress_stop
fi
printf 'done\n'
sleep 10
'''
                pane = ProgressPane(self, self.root, env, [SHELLS['bash'], '-uc', script, 'fixture',
                                                          str(gate), surface, str(plugin)])
                try:
                    rows = pane.wait_for(lambda rows: gate.with_suffix('.hook').exists() and 'hook partial' in rows)
                    self.assertFalse(any('[' in row for row in rows), rows)
                    gate.touch()
                    pane.wait_for(lambda rows: any('Checking result' in row for row in rows))
                    gate.with_suffix('.stop').touch()
                    rows = pane.wait_for(lambda rows: 'done' in rows)
                    expected = ['before', 'External phase', 'hook partial', 'done'] if surface == 'dots' else [
                        'before', 'hook partial', 'done']
                    self.assertEqual(rows[:rows.index('done') + 1], expected)
                finally:
                    pane.close()

    @unittest.skipUnless(shutil.which('tmux'), 'private tmux terminal unavailable')
    def test_termux_keeps_the_cursor_with_uncoordinated_writers(self):
        for tool in ('sleep', 'stty', 'tmux', 'python3'):
            (self.fake / tool).symlink_to(shutil.which(tool))
        helpers = [(shell, helper) for shell in SHELLS for helper in ('spinner', 'run_with_spinner')]
        for shell, helper in [*helpers, ('bash', 'operation')]:
            executable = SHELLS[shell]
            if not executable:
                continue
            with self.subTest(shell=shell, helper=helper):
                gate = self.root / (shell + helper)
                # The fixture uses both forms of native detection, inside tmux.
                env = self.env | dict(TERM='xterm-256color', TERMUX_VERSION='fixture',
                                      PREFIX='/example/usr' if shell == 'zsh' else '/data/data/com.termux/files/usr',
                                      DOTS_PROGRESS='both', DOTS_PROGRESS_HUMAN='1')
                script = r'''source "$DOTS/bin/lib/common.sh"
gate=$1 helper=$2
for ((i=0;i<28;i++)); do printf 'completed %d\n' "$i"; done
work() {
  [[ -t 1 && -t 2 ]] || return 80
  printf partial
  sleep .8
  : > "$gate.ready"
  while [[ ! -f $gate ]]; do sleep .03; done
  printf ' joined\n'
  printf 'child diagnostic\n' >&2
  printf unterminated
  return 7
}
if [[ $helper == run_with_spinner ]]; then
  run_with_spinner work 1 'Uncoordinated writer'
  rc=$?
elif [[ $helper == spinner ]]; then
  work &
  job=$!
  spinner "$job" 1 'Uncoordinated writer'
  if kill -0 "$job" 2>/dev/null; then printf 'spinner returned early\n'; fi
  wait "$job"; rc=$?
else
  source "$DOTS/lib/dots/progress.bash"
  dots::progress_start 'Coordinated phase'
  while [[ ! -e $gate.phase ]]; do sleep .03; done
  dots::progress_run 'Uncoordinated writer' work
  rc=$?
  dots::progress_stop
fi
printf ' result %d\n' "$rc"
sleep 10
'''
                flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
                pane = ProgressPane(self, self.root, env, [executable, *flags, script, 'fixture',
                                                          str(gate), helper], width=120, height=12)
                try:
                    if helper == 'operation':
                        pane.require_float(self)
                        pane.wait_live(lambda rows: any('Coordinated phase' in row for row in rows))
                        gate.with_suffix('.phase').touch()
                    initial = pane.wait_for(lambda rows: gate.with_suffix('.ready').exists() and 'partial' in rows)
                    self.assertFalse(any('Uncoordinated writer' in row for row in initial))
                    pane.resize(40, 24)
                    gate.touch()
                    final = pane.wait_for(lambda rows: 'unterminated result 7' in rows)
                    self.assertEqual([row for row in final if row], [f'completed {i}' for i in range(28)] +
                                     ['partial joined', 'child diagnostic', 'unterminated result 7'])
                finally:
                    pane.close()

    @unittest.skipUnless(os.name == 'posix', 'requires process signals')
    def test_foreground_spinner_signals_restore_traps_and_return_status(self):
        import signal
        import time
        self.stub('job', 'printf "%s" "$$" > "$HOME/child"\nexec ' + shutil.which('sleep') + ' 30')
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            for sig, expected in ((signal.SIGINT, 130), (signal.SIGTERM, 143)):
                with self.subTest(shell=shell, signal=sig):
                    pidfile = self.root / 'child'
                    pidfile.unlink(missing_ok=True)
                    script = '''source "$DOTS/bin/lib/common.sh"
trap 'printf unexpected-signal' INT TERM
trap 'printf caller-exit' EXIT
before=$(trap)
run_with_spinner 'exec job' 1 work
rc=$?
[[ $rc == "$EXPECTED" ]] || exit 10
[[ $(trap) == "$before" ]] || exit 11
printf returned
'''
                    flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
                    p = subprocess.Popen([executable, *flags, script], cwd=self.root,
                                         env=self.env | {'EXPECTED': str(expected)},
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                         text=True, start_new_session=True)
                    try:
                        deadline = time.monotonic() + 5
                        while not (pidfile.exists() and pidfile.read_text()):
                            if time.monotonic() > deadline:
                                self.fail('command did not start')
                            time.sleep(0.02)
                        child = int(pidfile.read_text())
                        os.kill(p.pid, sig)
                        out, err = p.communicate(timeout=5)
                        self.assertEqual(p.returncode, 0, out + err)
                        self.assertEqual(out, 'returnedcaller-exit')
                        with self.assertRaises(ProcessLookupError):
                            os.kill(child, 0)
                    finally:
                        try:
                            os.killpg(p.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        p.communicate(timeout=5)

    @unittest.skipUnless(os.name == 'posix', 'requires process signals')
    def test_spinner_interruption_reaps_owned_command_and_keeps_caller_trap(self):
        import signal
        import time
        self.stub('job', 'exec ' + shutil.which('sleep') + ' 30')
        for shell, executable in SHELLS.items():
            if not executable:
                continue
            with self.subTest(shell=shell):
                ready = self.root / 'ready'
                ready.unlink(missing_ok=True)
                pidfile = self.root / 'child'
                pidfile.unlink(missing_ok=True)
                self.stub('job', 'printf "%s" "$$" > "$HOME/child"\nexec ' + shutil.which('sleep') + ' 30')
                script = '''source "$DOTS/bin/lib/common.sh"
trap 'printf caller-exit' EXIT
run_with_spinner 'exec job' 1 work &
helper=$!
printf '%s' "$helper" > "$HOME/ready"
wait "$helper"; rc=$?
[[ $rc == 143 ]] || exit 10
printf returned
'''
                flags = ['--noprofile', '--norc', '-c'] if shell == 'bash' else ['-dfc']
                p = subprocess.Popen([executable, *flags, script], cwd=self.root, env=self.env,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                     start_new_session=True)
                try:
                    deadline = time.monotonic() + 5
                    while not (ready.exists() and pidfile.exists() and ready.read_text() and pidfile.read_text()):
                        if time.monotonic() > deadline:
                            self.fail('command did not start')
                        time.sleep(0.02)
                    child = int(pidfile.read_text())
                    os.kill(int(ready.read_text()), signal.SIGTERM)
                    out, err = p.communicate(timeout=5)
                    self.assertEqual(p.returncode, 0, out + err)
                    self.assertEqual(out, 'returnedcaller-exit')
                    with self.assertRaises(ProcessLookupError):
                        os.kill(child, 0)
                finally:
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    p.communicate(timeout=5)


if __name__ == '__main__':
    unittest.main()
