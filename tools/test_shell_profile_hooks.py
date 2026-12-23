"""Exercise ordered profile-local code in the normal native prompt."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import unittest

if os.name != 'nt':
    from bench_shell_readiness import interactive_fixture, ROOT, wait_for_output
    from test_shell_init import executable
    from zsh_interactive import Session


def record(shell, stage):
    if shell == 'nu':
        return f'"{stage}\\n" | save --append ($nu.home-dir | path join stages)\n'
    if shell == 'xonsh':
        return f'with open($HOME + "/stages", "a") as _stage: _stage.write("{stage}\\n")\n'
    return f'echo {stage} >> "$HOME/stages"\n'


@unittest.skipIf(os.name == 'nt', 'Native Windows hooks are exercised by test_powershell_init.py')
class ProfileHooks(unittest.TestCase):
    def test_plain_termux_title_updates_are_scoped_to_real_prompt_changes(self):
        for shell in ('bash', 'zsh', 'fish'):
            if not executable(shell):
                continue
            with self.subTest(shell=shell), interactive_fixture(ROOT, shell, installed=False) as prepared:
                env, home, argv, _ = prepared
                env.update(TERMUX_VERSION='fixture', TERMUX_APP__PID=str(os.getpid()))
                env['PREFIX'] = env['TERMUX__PREFIX'] = str(home/'prefix/usr')
                repo = Path(env['DOTS'])
                (repo/'lib/dots/termux_title.py').write_text("""\
import os, pathlib, sys
assert os.isatty(0) and os.getppid() == os.getsid(0)
with (pathlib.Path.home()/'calls').open('a') as output:
    print(*sys.argv[1:], file=output)
for name, label in [('prompt', sys.argv[-1]), ('python3', 'python3')]:
    print(name, 'tab-' + label + '-' + pathlib.Path.cwd().name, sep='\\t')
print('true\\tbad\\x1b]2;injection')
""")
                manual = repo / 'bin/termux-title'
                manual.write_text(f'#!{executable("sh")}\nprintf "\\033]2;manual\\007"\n')
                manual.chmod(0o700)
                session = Session(env, home, argv=argv)

                def titles(command=None):
                    if command:
                        session.send(command + '\r')
                    data = wait_for_output(session, b'\x1b[?2004h')
                    return [v.decode() for v in re.findall(rb'\x1b\][02];([^\x1b\x07]*)', data)]

                try:
                    self.assertEqual(titles(), [f'tab-{shell}-home'])
                    self.assertEqual(titles('termux-title --text manual'), ['manual'])
                    self.assertEqual(titles('true'), [])
                    self.assertEqual(titles('false'), [])
                    idle = f'tab-{shell}-readiness-directory'
                    self.assertEqual(titles('cd readiness-directory'), [idle])
                    # Plain Bash has no preexec API. Do not install a DEBUG trap.
                    programs = [] if shell == 'bash' else ['tab-python3-readiness-directory', idle]
                    self.assertEqual(titles('python3 --version private-value'), programs)
                    self.assertEqual(titles('set -gx SSH_TTY fixture' if shell == 'fish' else 'export SSH_TTY=fixture'), [])
                    self.assertEqual(titles('cd ..'), [])
                    self.assertEqual((home/'calls').read_text().splitlines(), [f'--shell {shell}'] * 2)
                    session.send('exit\r')
                    session.process.wait(timeout=10)
                finally:
                    session.close()

    def test_termux_title_respects_existing_fish_owner(self):
        if not executable('fish'):
            self.skipTest('Fish unavailable')
        with interactive_fixture(ROOT, 'fish', installed=False) as (env, home, argv, _):
            env.update(TERMUX_VERSION='fixture', TERMUX_APP__PID=str(os.getpid()))
            env['PREFIX'] = env['TERMUX__PREFIX'] = str(home/'prefix/usr')
            repo = Path(env['DOTS'])
            local = repo/'profiles/termux/shells/fish/local.fish'
            local.parent.mkdir(parents=True)
            local.write_text('function fish_title; echo personal-title; end\n')
            (repo/'lib/dots/termux_title.py').write_text('import pathlib; (pathlib.Path.home()/"called").touch()\n')
            session = Session(env, home, argv=argv)
            try:
                data = wait_for_output(session, b'\x1b[?2004h')
                self.assertIn(b'personal-title', data)
                self.assertFalse((home/'called').exists())
                session.send('exit\r')
                session.process.wait(timeout=10)
            finally:
                session.close()

    def test_bash_zsh_runtime_repair_is_interactive_and_bounded(self):
        for shell in ('bash', 'zsh'):
            if not executable(shell):
                continue
            with self.subTest(shell=shell), interactive_fixture(ROOT, shell, installed=False) as prepared:
                env, home, argv, _ = prepared
                commands = Path(env['PATH'].split(os.pathsep)[0])
                python = commands/'python3'
                runtime = python.resolve()
                python.unlink()
                repo = Path(env['DOTS'])
                installer = repo/'install.sh'
                installer.write_text(
                    'printf "%s\\n" "$*" >> "$HOME/attempts"\n'
                    '[ "$1" = --runtime-only ] && [ "$#" -eq 1 ] || exit 2\n'
                    '[ -z "$DECLINE" ] || exit 130\n'
                    'ln -s "$RUNTIME" "$COMMANDS/python3"\n')
                (commands/'ln').symlink_to(executable('ln'))
                env.update(RUNTIME=str(runtime), COMMANDS=str(commands))
                attempts = home/'attempts'
                # An interactive flag without a controlling terminal must not prompt.
                run = subprocess.run([*argv, '-c', 'true'], env=env, cwd=home, stdin=subprocess.DEVNULL,
                                     text=True, capture_output=True, timeout=20)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertFalse(attempts.exists())
                # Also exclude interactive -c running under a terminal emulator.
                session = Session(env, home, argv=[*argv, '-c', 'true'])
                try:
                    self.assertEqual(session.process.wait(timeout=10), 0)
                    self.assertFalse(attempts.exists())
                finally:
                    session.close()
                for decline in (True, False):
                    session = Session(dict(env, DECLINE='yes' if decline else ''), home, argv=argv)
                    try:
                        if decline:
                            session.send('source "$HOME/.' + shell + 'rc"\r')
                        session.send('printf "READY_%s\\n" "${DOTS_PROFILE:-minimal}"\r')
                        session.wait(b'READY_minimal' if decline else b'READY_', timeout=20)
                        if not decline:
                            session.send('test -n "$DOTS_PROFILE" && printf "PROFILE_%s\\n" ok\r')
                            session.wait(b'PROFILE_ok', timeout=15)
                        self.assertEqual(attempts.read_text().splitlines(), ['--runtime-only'] * (1 if decline else 2))
                    finally:
                        session.send('exit\r')
                        session.process.wait(timeout=10)
                        session.close()
                # Bad preferences must use the config error path, never the installer.
                env['DOTS_INIT_ALIASES'] = 'invalid'
                session = Session(env, home, argv=argv)
                try:
                    session.wait(b'invalid override DOTS_INIT_ALIASES', timeout=10)
                    session.send('exit\r')
                    session.process.wait(timeout=10)
                    self.assertEqual(attempts.read_text().splitlines(), ['--runtime-only'] * 2)
                finally:
                    session.close()

    def test_native_profile_layers_keep_home_overrides_and_personal_prompt(self):
        for shell in ('bash', 'zsh'):
            if not executable(shell):
                continue
            with self.subTest(shell=shell), interactive_fixture(ROOT, shell, installed=False) as prepared:
                env, home, argv, _ = prepared
                env['PREFIX'] = env['TERMUX__PREFIX'] = str(home/'prefix')
                env['WSL_DISTRO_NAME'] = 'profile-order-fixture'
                for profile in ('linux', 'wsl'):
                    directory = Path(env['DOTS'])/'profiles'/profile/'shells'
                    (directory/shell).mkdir(parents=True)
                    (directory/f'init.{shell}').write_text(record(shell, 'early-' + profile) + "PS1='my custom prompt'\n")
                    (directory/shell/f'local.{shell}').write_text(record(shell, 'rc-' + profile) +
                        f'export FROM_{profile.upper()}=active\n')
                    (directory/f'local.{shell}').write_text(record(shell, 'late-' + profile))
                (home/('.bash_aliases' if shell == 'bash' else '.zshrc.local')).write_text(record(shell, 'private'))
                tools = home/'.local/bin'
                tools.mkdir(parents=True)
                starship = tools/'starship'
                starship.write_text(f'#!{executable("sh")}\nprintf "%s\\n" "$*" >> "$HOME/starship.calls"\n')
                starship.chmod(0o700)
                checks = ('rlp >/dev/null || exit 1\n'
                          '[[ $PS1 == "my custom prompt" ]] || exit 2\n'
                          '[[ :$PATH: == *":$HOME/.local/bin:"* ]] || exit 3\n'
                          '[[ $DOTS_ENV_HOOKS == *FROM_LINUX:profile-linux:1:set* ]] || exit 4\n'
                          '[[ $DOTS_ENV_HOOKS == *FROM_WSL:profile-wsl:1:set* ]] || exit 5\n')
                run = subprocess.run([*argv, '-c', checks], cwd=home, env=env,
                                     capture_output=True, text=True, timeout=45)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertFalse((home/'starship.calls').exists())
                self.assertEqual((home/'stages').read_text().splitlines(),
                    ['early-linux', 'early-wsl', 'rc-linux', 'rc-wsl', 'private', 'late-linux', 'late-wsl'] * 2)

    def test_termux_login_dotnet_tools_and_warm_reload(self):
        for shell in ('bash', 'zsh'):
            if not executable(shell):
                continue
            with self.subTest(shell=shell), interactive_fixture(ROOT, shell, installed=True) as prepared:
                env, home, argv, _ = prepared
                prefix = home/'prefix/usr'
                snippets = prefix/'etc/profile.d'
                snippets.mkdir(parents=True)
                env.update(PREFIX=str(prefix), TERMUX__PREFIX=str(prefix), TERMUX_VERSION='fixture')
                tools = home/'.dotnet/tools'
                before, after = home/'.dotnet/tools-other', home/'after package'
                before.mkdir(parents=True)
                after.mkdir()
                commands = Path(env['PATH'])
                (commands/'ln').symlink_to(executable('ln'))
                env['PATH'] += os.pathsep + str(before)
                package = snippets/'dotnet.sh'
                package_text = '''export DOTNET_ROOT="$PREFIX/lib/dotnet"
export DOTNET_BUNDLE_EXTRACT_BASE_DIR="$XDG_CACHE_HOME/dotnet_bundle_extract"
export PATH="$PATH:$HOME/.dotnet/tools"
printf 'sourced\\n' >> "$HOME/package-runs"
'''
                package.write_text(package_text)
                # Model Termux's global login order without reading the host's
                # /etc/profile. Its Bash path also sources the user's rc.
                (prefix/'etc/profile').write_text('''. "$PREFIX/etc/profile.d/dotnet.sh"
export PATH="$PATH:$HOME/after package"
if [ -n "${BASH_VERSION:-}" ]; then . "$HOME/.bashrc"; fi
''')
                if shell == 'bash':
                    shutil.copy2(ROOT/'shells/bash/.bash_profile', home/'.bash_profile')
                    flags = ['--noprofile', '--norc', '--login', '-ic']
                    login = '. "$PREFIX/etc/profile"; . "$HOME/.bash_profile"; '
                else:
                    (home/'.zprofile').write_text('. "$PREFIX/etc/profile"\n')
                    flags, login = ['-dlic'], ''
                mise = commands/'mise'
                mise.write_text(f'#!{executable("sh")}\n' + '''[ "$1" = activate ] || exit 1
printf '%s\\n' "$PATH" > "$HOME/mise-input"
printf '%s\\n' 'export __MISE_ORIG_PATH="$PATH"'
''')
                mise.chmod(0o700)
                (home/'snapshot.py').write_text(
                    'import json, os, sys\n'
                    'print(json.dumps([sys.argv[1], os.getenv("DOTS_PLATFORM"), os.getenv("DOTNET_ROOT"),\n'
                    '                  os.getenv("DOTNET_BUNDLE_EXTRACT_BASE_DIR"), os.get_exec_path(), sys.argv[2]]))\n')
                exercise = home/'exercise'
                exercise.write_text('''snapshot() {
    python3 "$HOME/snapshot.py" "$1" "$(command -v fixture-dotnet-tool)" >> "$HOME/observed"
}
snapshot login
if [ -z "${PREINSTALLED:-}" ]; then
    fixture_tools="$HOME/.dotnet/tools"
    mkdir "$fixture_tools"
    rlp >/dev/null && snapshot empty || exit 1
    mkdir "$fixture_tools/.store"
    printf 'touch "$HOME/executed"\\n' > "$fixture_tools/.store/real-tool"
    chmod +x "$fixture_tools/.store/real-tool"
    touch "$fixture_tools/readme"
    ln -s "$HOME/missing" "$fixture_tools/dangling"
    rlp >/dev/null && snapshot metadata || exit 1
    ln -s .store/real-tool "$fixture_tools/fixture-dotnet-tool"
    rlp >/dev/null && snapshot installed || exit 1
    rlp >/dev/null && snapshot repeated || exit 1
    rm "$fixture_tools/fixture-dotnet-tool"
    rlp >/dev/null && snapshot removed || exit 1
fi
''')
                tool = tools/'fixture-dotnet-tool'
                for preinstalled in (False, True):
                    if preinstalled:
                        tool.symlink_to('.store/real-tool')
                        env['PREINSTALLED'] = '1'
                        # The package also appends its own spelling at login.
                        env['PATH'] += os.pathsep + str(tools) + '/'
                    observed = home/'observed'
                    observed.write_text('')
                    proc = subprocess.run([argv[0], *flags, login + '. "$HOME/exercise"'],
                                          cwd=home, env=env, capture_output=True, text=True, timeout=45)
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    rows = [json.loads(line) for line in observed.read_text().splitlines()]
                    self.assertEqual([row[0] for row in rows], ['login'] if preinstalled else
                                     ['login', 'empty', 'metadata', 'installed', 'repeated', 'removed'])
                    for stage, platform, dotnet_root, cache, entries, found in rows:
                        with self.subTest(stage=stage, preinstalled=preinstalled):
                            self.assertEqual((platform, dotnet_root, cache),
                                             ('termux', str(prefix/'lib/dotnet'),
                                              str(Path(env['XDG_CACHE_HOME'])/'dotnet_bundle_extract')))
                            present = preinstalled or stage in ('installed', 'repeated')
                            self.assertEqual(sum(Path(p) == tools for p in entries), int(present))
                            self.assertEqual(Path(found) if found else None, tool if present else None)
                            self.assertEqual([p for p in entries if p in (str(before), str(after))],
                                             [str(before), str(after)])
                            if preinstalled:
                                self.assertLess(entries.index(str(before)), entries.index(str(tools) + '/'))
                                self.assertLess(entries.index(str(tools) + '/'), entries.index(str(after)))
                    captured = (home/'mise-input').read_text().strip().split(os.pathsep)
                    self.assertEqual(sum(Path(p) == tools for p in captured), int(preinstalled))
                    self.assertEqual((home/'package-runs').read_text().splitlines(),
                                     ['sourced'] * (1 + int(preinstalled)))
                    self.assertFalse((home/'executed').exists())
                    self.assertEqual(package.read_text(), package_text)

    def test_zsh_shipped_defaults_once_on_fresh_migrated_and_personal_homes(self):
        if not executable('zsh'):
            self.skipTest('Zsh unavailable')
        for profile in ('termux', 'wsl'):
            with self.subTest(profile=profile), interactive_fixture(ROOT, 'zsh', installed=True) as prepared:
                env, home, argv, _ = prepared
                prefix = str(home/('prefix/usr' if profile == 'termux' else 'prefix'))
                env.update(PREFIX=prefix, TERMUX__PREFIX=prefix, TERMUX_VERSION='test', USER='tester')
                if profile == 'wsl':
                    env['WSL_DISTRO_NAME'] = 'fixture'
                repo = Path(env['DOTS'])
                directory = Path('profiles')/profile/'shells'
                (repo/directory/'zsh').mkdir(parents=True)
                defaults = repo/directory/'zsh/local.zsh'
                shutil.copy2(ROOT/directory/'zsh/local.zsh', defaults)
                with defaults.open('a') as hook:
                    hook.write('\nprint -r -- profile >> "$HOME/stages"\n')
                (repo/directory/'local.zsh').write_text('print -r -- late >> "$HOME/stages"\n')
                (home/'.fzf.zsh').write_text('print -r -- fzf >> "$HOME/stages"\n')
                zinit = Path(env['XDG_DATA_HOME'])/'zinit/zinit.git'
                zinit.mkdir(parents=True)
                for plugin in ('Aloxaf/fzf-tab', 'jeffreytse/zsh-vi-mode', 'kutsan/zsh-system-clipboard'):
                    checkout = zinit.parent/'plugins'/plugin.replace('/', '---')
                    checkout.mkdir(parents=True)
                    (checkout/(plugin.split('/')[1] + '.plugin.zsh')).touch()
                (zinit/'zinit.zsh').write_text('''zinit() {
  if [[ $1 == light ]]; then print -r -- "$2" >> "$HOME/stages"; fi
  return 0
}
''')
                commands = Path(env['PATH'].split(os.pathsep)[0])
                (commands/'perl').symlink_to(executable('sh'))
                for tool in ('vfox', 'bob'):
                    shim = commands/tool
                    command = f'print -r -- {tool} >> "$HOME/stages"'
                    shim.write_text(f"#!{executable('sh')}\nprintf '%s\\n' '{command}'\n")
                    shim.chmod(0o700)
                perl = str(home/'perl5') if profile == 'termux' else '/home/njen/perl5'
                env.update(PERL5LIB=f'{perl}/lib/perl5:other::{perl}/lib/perl5',
                           PERL_LOCAL_LIB_ROOT=f'other:{perl}:{perl}')
                local = home/'.zshrc.local'
                for setup in ('fresh', 'migrated', 'personal'):
                    stages = home/'stages'
                    stages.write_text('')
                    if setup == 'migrated':
                        local.symlink_to(defaults)
                    elif setup == 'personal':
                        local.unlink()
                        local.write_text('print -r -- private >> "$HOME/stages"\nalias edit=personal-editor\n')
                    code = '''rlp >/dev/null || exit 1
print -r -- "$PERL5LIB" "$PERL_LOCAL_LIB_ROOT" "$aliases[edit]"
[[ -o sharehistory && ${+functions[setopt_if_exists]} == 0 ]]
'''
                    run = subprocess.run([argv[0], '-dic', code], cwd=home, env=env,
                                         capture_output=True, text=True, timeout=45)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stdout.strip(), f'{perl}/lib/perl5:other: {perl}:other ' +
                                     ('personal-editor' if setup == 'personal' else '$EDITOR'))
                    loaded = stages.read_text().splitlines()
                    self.assertEqual(loaded.count('profile'), 2)
                    self.assertEqual(loaded.count('private'), 2 if setup == 'personal' else 0)
                    self.assertEqual(loaded.count('late'), 2)
                    self.assertEqual(loaded.count('fzf'), 1)
                    self.assertLess(loaded.index('profile'), loaded.index('fzf'))
                    if setup == 'personal':
                        self.assertLess(loaded.index('profile'), loaded.index('private'))
                        self.assertLess(loaded.index('private'), loaded.index('fzf'))
                    self.assertLess(loaded.index('fzf'), loaded.index('Aloxaf/fzf-tab'))
                    self.assertLess(loaded.index('Aloxaf/fzf-tab'), loaded.index('late'))
                    for plugin in ('jeffreytse/zsh-vi-mode', 'kutsan/zsh-system-clipboard'):
                        self.assertEqual(loaded.count(plugin), int(profile == 'termux'))
                        if profile == 'termux':
                            self.assertLess(loaded.index(plugin), loaded.index('fzf'))
                    for tool in ('vfox', 'bob'):
                        self.assertEqual(loaded.count(tool), int(profile == 'wsl'))
                    self.assertFalse((home/'1').exists())

                if profile == 'termux':
                    from bench_shell_readiness import measure
                    measure('zsh', prepared)
                    self.assertFalse((home/'1').exists())
                    self.assertFalse((home/'readiness-directory/1').exists())

    def test_first_input_observes_parent_then_active_configuration(self):
        for shell in ('bash', 'zsh', 'fish', 'nu', 'xonsh'):
            if not executable(shell):
                continue
            for installed in ((True, False) if shell == 'nu' else (True,)):
                with self.subTest(shell=shell, installed=installed):
                    self.check(shell, installed)

    def check(self, shell, installed):
        with interactive_fixture(ROOT, shell, installed=installed) as (env, home, argv, _):
            env['PREFIX'] = env['TERMUX__PREFIX'] = str(home/'prefix')
            env['WSL_DISTRO_NAME'] = 'profile-order-fixture'
            repo = Path(env['DOTS'])
            ext = 'xsh' if shell == 'xonsh' else shell
            family = 'nushell' if shell == 'nu' else shell
            # Check real shared preferences from the first profile rc. No
            # instrumentation of optional intermediate modules is required.
            shared = record(shell, 'shared')
            if shell == 'fish':
                shared = 'functions -q d; and ' + shared
            elif shell == 'xonsh':
                shared = "if 'y' in aliases:\n    " + shared
            elif shell == 'nu':
                shared = "if $env.config.table.mode == 'thin' { " + shared.rstrip() + ' }\n'
            else:
                shared = 'alias ff >/dev/null 2>&1 && ' + shared
            for profile in ('linux', 'wsl'):
                directory = repo/'profiles'/profile/'shells'
                (directory/family).mkdir(parents=True)
                for phase in ('init', 'local'):
                    (directory/f'{phase}.{ext}').write_text(record(shell, f'{phase}-{profile}'))
                (directory/family/f'local.{ext}').write_text(
                    (shared if profile == 'linux' else '') + record(shell, f'rc-{profile}'))
            first = str(home/'bin [α]') + '/'
            alias = home/'linked bin'
            Path(first).mkdir()
            alias.symlink_to(first, target_is_directory=True)
            (home/'relative-bin').mkdir()
            (home/'plain-file').touch()
            (home/'broken-link').symlink_to(home/'missing-bin')
            entries = [first, 'missing-bin', 'relative-bin', first.rstrip('/'), str(alias),
                       'plain-file', 'broken-link', 'relative-bin', './relative-bin', first]
            env['FIXTURE_ENTRIES'] = os.pathsep.join(entries)
            prepend = {
                'fish': 'set -gx PATH (string split : -- "$FIXTURE_ENTRIES") $PATH',
                'nu': '$env.PATH = (($env.FIXTURE_ENTRIES | split row (char esep)) ++ $env.PATH)',
                'xonsh': "$PATH = $FIXTURE_ENTRIES.split(':') + list($PATH)",
            }.get(shell, 'export PATH="$FIXTURE_ENTRIES:$PATH"')
            with (repo/'profiles/wsl/shells'/f'local.{ext}').open('a') as late_hook:
                late_hook.write(prepend + '\n')
            (home/'inspect-path.py').write_text(
                'import json, os\nfrom pathlib import Path\n'
                'Path("observed-path").write_text(json.dumps(os.environ["PATH"].split(os.pathsep)))\n'
                'print("COMPLETE_" + os.environ["DOTS_PLATFORM"])\n')
            session = Session(env, home, argv=argv)
            try:
                if shell == 'xonsh':
                    wait_for_output(session, b'\x1b[?2004h')
                # The resulting value cannot be present in terminal input echo.
                session.send('python3 inspect-path.py\r')
                wait_for_output(session, b'COMPLETE_wsl')
                self.assertEqual((home/'stages').read_text().splitlines(),
                                 ['init-linux', 'init-wsl', 'shared', 'rc-linux', 'rc-wsl', 'local-linux', 'local-wsl'])
                observed = json.loads((home/'observed-path').read_text())
                self.assertEqual([entry for entry in observed if entry in entries],
                                 [first, 'relative-bin', str(alias), './relative-bin'])
            finally:
                session.send('exit\r')
                try:
                    session.process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
                session.close()


if __name__ == '__main__':
    unittest.main()
