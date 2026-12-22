#!/usr/bin/env python3
"""Isolated regression checks for the public Zsh configuration (no downloads)."""
import os
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
ZSH = shutil.which('zsh')


class ZshTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dots-zsh-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / 'repo space ü'
        for name in ('shells/zsh', 'shells/shared', 'bin', 'themes'):
            if name.startswith('shells/'):
                shutil.copytree(REPO / name, self.repo / name)
            else:
                (self.repo / name).mkdir(parents=True, exist_ok=True)
        for name in ('bin/lib/common.sh', 'bin/dots', 'shells/environment.sh'):
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / name, self.repo / name)
        shutil.copytree(REPO / 'lib/dots/shell', self.repo / 'lib/dots/shell')
        self.env = {'HOME': str(self.root), 'ZDOTDIR': str(self.root),
                    'DOTS': str(self.repo), 'XDG_CACHE_HOME': str(self.root / 'cache'),
                    'XDG_CONFIG_HOME': str(self.root / 'config'),
                    'XDG_DATA_HOME': str(self.root / 'data'),
                    'XDG_STATE_HOME': str(self.root / 'state'), 'TMPDIR': str(self.root),
                    'TERM': 'xterm-256color', 'PATH': str(Path(ZSH).parent) + ':/usr/bin:/bin'}
        if os.environ.get('LD_PRELOAD'):
            self.env['LD_PRELOAD'] = os.environ['LD_PRELOAD']

    def shell(self, text, check=True):
        p = subprocess.run([ZSH, '-dfc', text], env=self.env, cwd=self.root,
                           text=True, capture_output=True, timeout=30)
        if check:
            self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        return p

    def test_paths_preserve_precedence_literal_names_and_missing(self):
        for name in ('first', 'space ü', '-dash', 'literal[1]'):
            (self.root / name).mkdir()
        self.shell('''source "$DOTS/bin/lib/common.sh"
path=("$HOME/first" "$HOME/space ü")
prepath "$HOME/space ü"
[[ $path[1] == "$HOME/first" ]] || exit 1
prepath "$HOME/literal[1]"
extpath "$HOME/-dash"
[[ $path[1] == "$HOME/literal[1]" && $path[-1] == "$HOME/-dash" ]] || exit 2
before=$PATH
prepath "$HOME/missing" && exit 3
[[ $PATH == $before ]] || exit 4
''')

    def test_options_preserve_caller_scope_and_shared_history(self):
        prior = self.root / 'cache/dots/startup/zsh-termux-termux/previous/bundle'
        prior.parent.mkdir(parents=True)
        prior.write_text('setopt_if_exists() { if [[ "${options[$1]+1}" ]]; then setopt "$1"; fi }\n')
        self.shell('''source "$XDG_CACHE_HOME/dots/startup/zsh-termux-termux/previous/bundle"
for choice in off on; do
  if [[ $choice == on ]]; then setopt localoptions; else unsetopt localoptions; fi
  setopt incappendhistory incappendhistorytime
  source "$DOTS/shells/zsh/options.zsh"
  [[ $options[localoptions] == $choice && -o sharehistory && -o histsavenodups &&
     ! -o incappendhistory && ! -o incappendhistorytime ]] || exit 1
  (( ! ${+functions[setopt_if_exists]} && ! ${+_dots_zsh_option} )) || exit 2
done
setopt_if_exists() { print personal; }
source "$DOTS/shells/zsh/options.zsh"
[[ $(setopt_if_exists) == personal ]]''')

    def test_fzf_generator_and_personal_source_can_retry(self):
        executable = self.root / 'fzf'
        executable.write_text('#!' + ZSH + '\nprint -r -- "FZF_LOADED=yes"\n[[ -f "$HOME/allow" ]]\n')
        executable.chmod(0o700)
        self.shell('''path=("$HOME" $path)
source "$DOTS/shells/shared/fzf-bindings.sh"
[[ -z ${_DOTS_FZF_READY:-}${FZF_LOADED:-} ]] || exit 1
: > "$HOME/allow"
source "$DOTS/shells/shared/fzf-bindings.sh"
[[ $_DOTS_FZF_READY == 1 && $FZF_LOADED == yes ]] || exit 2
unset _DOTS_FZF_READY
print -r -- 'return 1' > "$HOME/.fzf.zsh"
source "$DOTS/shells/shared/fzf-bindings.sh"
[[ -z ${_DOTS_FZF_READY:-} ]] || exit 3
print -r -- 'FZF_LOADED=personal' >| "$HOME/.fzf.zsh"
source "$DOTS/shells/shared/fzf-bindings.sh"
[[ $_DOTS_FZF_READY == 1 && $FZF_LOADED == personal ]]''')

    def test_zinit_missing_never_fetches_during_startup_or_reload(self):
        git = self.root / 'git'
        git.write_text('#!' + ZSH + '\nprint attempt >> "$HOME/attempts"\nexit 1\n')
        git.chmod(0o700)
        self.shell('''path=("$HOME" $path)
DOTS_ZSH_SUGGESTIONS=none
for invocation in 1 2; do
  _DOTS_STARTUP_MODE=full source "$DOTS/shells/zsh/plugins.zsh"
  _dots_completion_plugins
  _dots_plugin_setup
  _dots_widget_plugins
  [[ -z ${_DOTS_PLUGIN_PATHS_READY:-} && ! -e "$HOME/attempts" ]] || exit 1
  [[ -n ${_DOTS_PLUGINS_MISSING[zdharma-continuum/zinit]} ]] || exit 2
done
''')

    def test_completion_dump_loads_literal_bracket_function_in_fresh_shell(self):
        providers = self.root / 'completions'
        providers.mkdir()
        (providers / '_uu-[').write_text('#compdef uu-[\nreturn 0\n')
        setup = '''fpath=("$HOME/completions" $fpath)
source "$DOTS/lib/dots/shell/completion.zsh"
(( ${+functions[_setup]} && ${+functions[_complete]} )) || exit 1
[[ ${_comps[uu-\\[]:-} == '_uu-[' ]] || exit 2
autoload +X _setup _complete || exit 3
[[ -o glob && -o badpattern ]] || exit 4
'''
        for attempt in range(3):
            p = self.shell(setup)
            self.assertEqual(p.stderr, '')
            if attempt == 0:
                # Reproduce a dump written before the repair existed.
                dump = next((self.root / 'cache').rglob('zcompdump'))
                dump.write_text(dump.read_text().replace('\nnoglob autoload -Uz ',
                                                        '\nautoload -Uz '))

    def test_platform_context_and_distribution_are_separate(self):
        (self.root / 'os-release').write_text('NAME="Ubuntu Linux"\nID=ubuntu\n')
        for osname, kernel, expected in [('linux-gnu', '6.1-linux', 'linux:false:ubuntu'),
                                         ('linux-gnu', '6.1-microsoft-standard-WSL2', 'wsl:true:ubuntu'),
                                         ('msys', 'unused', 'windows:false:windows')]:
            (self.root / 'kernel').write_text(kernel + '\n')
            p = self.shell(f'''source "$DOTS/lib/dots/shell/platform.bash"
_dots_detect_platform {osname} "$HOME/os-release" "$HOME/kernel" "$HOME/missing"
print -r -- "$DOTS_PLATFORM:$is_wsl:$distro"
''')
            self.assertEqual(p.stdout.strip(), expected)
        self.shell('''TERMUX_VERSION=fixture TERMUX__PREFIX="$HOME/fixture/usr"
source "$DOTS/lib/dots/shell/platform.bash"
[[ $DOTS_PLATFORM == termux && $is_termux == true && $distro == termux ]]
''')

    def test_color_arrays_without_legacy_globals(self):
        self.shell('''source "$DOTS/bin/lib/common.sh"
build_color_arrays
(( ${#FG} == 256 && ${#BG} == 256 && ${#COLOR} == 256 )) || exit 1
for i in {0..255}; do
  [[ $FG[$i] == $'\\e'"[38;5;${i}m" ]] || exit 2
  [[ $BG[$i] == $'\\e'"[48;5;${i}m" ]] || exit 3
  [[ $COLOR[$i] == $'\\e'"[38;5;${i}mcolor $i" ]] || exit 4
done
[[ ! ${BOLD+x} && ! ${RED+x} && ! ${RST+x} ]] || exit 5
build_color_arrays
(( ${#FG} == 256 && ${#BG} == 256 && ${#COLOR} == 256 ))
''')

    def generator(self, content):
        p = self.root / 'generator'
        p.write_text('#!' + ZSH + '\n' + content)
        p.chmod(0o700)
        return p

    def test_generated_cache_reuses_and_invalidates_arguments(self):
        self.generator('print run >> "$HOME/count"\nprint -r -- "typeset -g fixture_value=${1:-one}"\n')
        self.shell('''source "$DOTS/lib/dots/shell/cache.zsh"
_dots_source_generated test "$HOME/generator" one
[[ $fixture_value == one ]] || exit 1
_dots_source_generated test "$HOME/generator" one
[[ $(<"$HOME/count") == run ]] || exit 2
_dots_source_generated test "$HOME/generator" two
[[ $fixture_value == two ]] || exit 3
[[ $(<"$HOME/count") == $'run\\nrun' ]] || exit 4
''')

    def test_failed_generator_does_not_publish_or_evaluate_partial_output(self):
        self.generator('print "typeset -g should_not_exist=yes"\nexit 1\n')
        self.shell('''source "$DOTS/lib/dots/shell/cache.zsh"
_dots_source_generated test "$HOME/generator" && exit 1
[[ -z ${should_not_exist:-} ]] || exit 2
files=("$XDG_CACHE_HOME"/dots/zsh/**/*(N.))
(( ${#files} == 0 ))
''')

    def test_cache_reader_keeps_its_generation_when_another_shell_replaces_it(self):
        self.generator('print -r -- "typeset -g fixture_value=$1"\n')
        self.shell('''source "$DOTS/lib/dots/shell/cache.zsh"
_dots_generated_template test "$HOME/generator" first || exit 1
first=$REPLY
( _dots_source_generated test "$HOME/generator" second ) || exit 2
eval "$first"
[[ $fixture_value == first ]] || exit 3
cache="$XDG_CACHE_HOME/dots/zsh/linux-$ZSH_VERSION/test.zsh"
print -r -- 'typeset -g UNTRUSTED=yes' >> "$cache"
chmod 666 "$cache"
_dots_source_generated test "$HOME/generator" second
[[ -z ${UNTRUSTED:-} && $fixture_value == second ]] || exit 4
''')

    def test_cache_executable_replacement_and_unwritable_location(self):
        self.generator('print "typeset -g fixture_value=one"\n')
        self.shell('source "$DOTS/lib/dots/shell/cache.zsh"; _dots_source_generated test "$HOME/generator"')
        self.generator('print "typeset -g fixture_value=replaced"\n')
        self.shell('''source "$DOTS/lib/dots/shell/cache.zsh"
_dots_source_generated test "$HOME/generator"
[[ $fixture_value == replaced ]] || exit 1
print blocked > "$HOME/blocked"
XDG_CACHE_HOME="$HOME/blocked/child"
_dots_source_generated test "$HOME/generator"
[[ $fixture_value == replaced ]]
''')

    def test_noninteractive_startup_has_no_external_command_dependency(self):
        self.shell('''path=()
source "$DOTS/shells/zsh/zshenv"
[[ -n $DOTS_PLATFORM && -n $distro && -n ${functions[is_wsl]} ]]
''')

    def test_early_zshenv_prepares_once_and_preserves_login_and_independent_rc(self):
        from bench_shell_readiness import interactive_fixture
        with interactive_fixture(REPO, 'zsh', installed=True) as (env, home, argv, _):
            repo = Path(env['DOTS'])
            python = Path(env['PATH'])/'python3'
            actual = python.resolve()
            python.unlink()
            python.write_text('#!' + shutil.which('sh') + '\nprintf "%s\\n" "$2" >> "$HOME/python.calls"\nexec "$REAL_PYTHON" "$@"\n')
            python.chmod(0o700)
            env['REAL_PYTHON'] = str(actual)
            shims = home/'mise shims'
            inherited = home/'parent profile bin'
            for directory in (shims, inherited):
                directory.mkdir()
            env.update(MISE_SHIMS_DIR=str(shims), DOTS_PROFILE_PATHS=str(inherited),
                       PATH=env['PATH'] + ':' + str(inherited) + ':' + str(shims) + '/')
            calls = home/'python.calls'
            def run(flags, code):
                result = subprocess.run([argv[0], flags, code], env=env, cwd=home,
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout.strip()
            early = 'print -r -- "${dots_options[DOTS_INIT_COMMANDS]}|${functions[is_wsl]:+yes}|${functions[_dots_compinit]:-quiet}|$DOTBIN"'
            self.assertEqual(run('-dc', early), '1|yes|quiet|' + str(repo/'bin'))
            early_paths = run('-dc', 'print -r -- "$PATH"').split(':')
            self.assertEqual([path.rstrip('/') for path in early_paths].count(str(shims)), 1)
            self.assertLess(early_paths.index(str(inherited)), early_paths.index(str(shims)))
            self.assertLess(early_paths.index(str(shims)), early_paths.index(str(python.parent)))
            self.assertFalse(any(path.startswith(str(repo/'profiles') + '/') for path in early_paths))
            self.assertEqual(calls.read_text().splitlines(), [str(repo/'lib/dots/startup.py')])
            selector, = (Path(env['XDG_CACHE_HOME'])/'dots/startup').glob('zsh-*/current')
            def modules():
                manifest = selector.parent/selector.read_text().strip()/'manifest.json'
                return json.loads(manifest.read_text())['modules']
            self.assertNotIn('shells/zsh/interactive.zsh', modules())
            early_generation = selector.read_text().strip()
            calls.write_text('')
            self.assertEqual(run('-dlc', early), '1|yes|quiet|' + str(repo/'bin'))
            self.assertEqual(calls.read_text(), '')
            (home/'.zprofile').write_text('print -r -- "${dots_options[DOTS_INIT_COMMANDS]}" > "$HOME/early"\n'
                                          'export DOTS_INIT_COMMANDS=0\n')
            self.assertEqual(run('-dlic', 'print -r -- "${dots_options[DOTS_INIT_COMMANDS]}|${dot[root]}|${_DOTS_COMPINIT_READY}"'),
                             '0|' + str(repo) + '|1')
            self.assertEqual((home/'early').read_text(), '1\n')
            self.assertNotIn('profile_config.py', calls.read_text())
            self.assertEqual(calls.read_text().splitlines().count(str(repo/'lib/dots/startup.py')), 1)
            self.assertIn('shells/zsh/interactive.zsh', modules())
            full_generation = selector.read_text()
            # A script which already saw the early pointer may acquire the
            # compiler lock after an interactive shell has upgraded it.
            subprocess.run([str(actual), '-B', str(repo/'lib/dots/startup.py'), '--shell', 'zsh',
                            '--cache', str(selector.parent), '--early', '--observed', early_generation],
                           cwd=home, env=env, capture_output=True, text=True, check=True, timeout=30)
            self.assertEqual(selector.read_text(), full_generation)
            calls.write_text('')
            self.assertEqual(run('-dc', early), '1|yes|quiet|' + str(repo/'bin'))
            self.assertNotIn('startup.py', calls.read_text())
            (home/'.zshrc').unlink()
            (home/'.zshrc').write_text('INDEPENDENT_RC=$DOTBIN\n')
            self.assertEqual(run('-dic', 'print -r -- "$INDEPENDENT_RC"'), str(repo/'bin'))
            platform = run('-dc', 'print -r -- "$DOTS_PLATFORM"')
            selected = repo/'profiles'/platform/'config.json'
            selected.write_text(json.dumps(dict(schema=2, settings=dict(DOTS_INIT_COMMANDS='0'))))
            self.assertEqual(run('-dc', early), '0|yes|quiet|' + str(repo/'bin'))
            selected.unlink()
            self.assertEqual(run('-dc', early), '1|yes|quiet|' + str(repo/'bin'))
            self.assertEqual(calls.read_text().splitlines().count(str(repo/'lib/dots/startup.py')), 2)

            calls.write_text('')
            (home/'.zshrc').unlink()
            (home/'.zshrc').symlink_to(repo/'shells/zsh/zshrc')
            env['XDG_CACHE_HOME'] = str(home/'fresh-login-cache')
            self.assertEqual(run('-dlic', 'print -r -- "${dots_options[DOTS_INIT_COMMANDS]}|${_DOTS_COMPINIT_READY}"'), '0|1')
            self.assertEqual(calls.read_text().splitlines().count(str(repo/'lib/dots/startup.py')), 1)
            blocked = home/'ordinary-file'
            blocked.write_text('keep\n')
            env['XDG_CACHE_HOME'] = str(blocked/'cache')
            self.assertEqual(run('-dc', early), '1|yes|quiet|' + str(repo/'bin'))
            self.assertEqual(blocked.read_text(), 'keep\n')

    def test_shellmod_uses_running_shell_and_corrected_alias(self):
        self.shell('''source "$DOTS/bin/lib/common.sh"
SHELL=/bin/bash
# Minimal prerequisites, with optional tool probes absent.
has() { return 1; }
typeset -A dot shells
shellmod aliases
[[ $aliases[ll] == 'ls -la' && $aliases[rl] == rlp ]] || exit 1
shellmod fzf || exit 2
[[ $_PREVIEW_ == _dots-fzf-preview ]] || exit 3
DOTS_ZSH_SUGGESTIONS=none
shellmod plugins
[[ $_DOTS_SUGGESTION_ENGINE == none && ${_DOTS_PLUGINS_MISSING[Aloxaf/fzf-tab]:-} == 1 ]]
''')

    def test_invalid_generated_syntax_is_not_evaluated(self):
        self.generator('print "typeset -g should_not_exist=yes; if"\n')
        self.shell('''source "$DOTS/lib/dots/shell/cache.zsh"
_dots_source_generated test "$HOME/generator" && exit 1
[[ -z ${should_not_exist:-} ]]
''')

    def test_vivid_cache_tracks_theme_and_file_changes(self):
        exe = self.root / 'vivid'
        exe.write_text('#!' + ZSH + '\nprint run >> "$HOME/vivid.calls"\nprint -r -- "colors:$2"\n')
        exe.chmod(0o700)
        self.shell('''path=("$HOME" $path)
source "$DOTS/lib/dots/shell/cache.zsh"
_dots_vivid_colors mocha
[[ $REPLY == colors:mocha ]] || exit 1
_dots_vivid_colors mocha
[[ $(<"$HOME/vivid.calls") == run ]] || exit 2
mkdir -p "$XDG_CONFIG_HOME/vivid/themes"
print changed > "$XDG_CONFIG_HOME/vivid/themes/mocha.yml"
_dots_vivid_colors mocha
[[ $(<"$HOME/vivid.calls") == $'run\\nrun' ]] || exit 3
_dots_vivid_colors latte
[[ $REPLY == colors:latte ]]
''')

    def test_cache_does_not_replace_standard_file_commands(self):
        self.shell('''source "$DOTS/lib/dots/shell/cache.zsh"
(( ! ${+builtins[rm]} && ! ${+builtins[mv]} && ! ${+builtins[mkdir]} ))
''')

    def test_nvm_default_and_integration_readiness(self):
        nvm = self.root / '.nvm'
        nvm.mkdir()
        (nvm / 'nvm.sh').write_text('typeset -g NVM_FIXTURE_READY=yes\n')
        self.shell('''source "$DOTS/bin/lib/common.sh"
has() { return 1; }
source "$DOTS/lib/dots/shell/tools.zsh"
[[ $NVM_DIR == "$HOME/.nvm" && $NVM_FIXTURE_READY == yes ]]
''')

    def test_tool_activation_ignores_failed_output_and_retries(self):
        self.shell('''source "$DOTS/bin/lib/common.sh"
has() { [[ $1 == mise ]]; }
mise() { print -r -- 'export RAN_PARTIAL=yes'; return 3; }
source "$DOTS/lib/dots/shell/tools.zsh"
[[ -z ${RAN_PARTIAL:-} && -z ${_DOTS_TOOL_READY[mise]:-} ]] || exit 1
mise() { print -r -- 'export ACTIVATED=yes'; }
source "$DOTS/lib/dots/shell/tools.zsh"
[[ $ACTIVATED == yes && ${_DOTS_TOOL_READY[mise]:-} == 1 ]] || exit 2
''')

    def test_first_pip_and_usage_completion_preserve_shell_providers(self):
        self.shell('''source "$DOTS/bin/lib/common.sh"
source "$DOTS/lib/dots/shell/cache.zsh"
has() { [[ $1 == usage ]]; }
pip() { print -r -- 'function __pip() { PIP_FIXTURE=ready; }'; }
usage() { print -r -- 'typeset -g USAGE_FIXTURE=ready'; }
source "$DOTS/lib/dots/shell/tools.zsh"
[[ -z ${PIP_FIXTURE:-}${USAGE_FIXTURE:-} ]] || exit 1
_dots_zsh_pip_completion || exit 2
_dots_zsh_usage_completion || exit 3
[[ $PIP_FIXTURE == ready && $USAGE_FIXTURE == ready ]] || exit 4
cached=("$XDG_CACHE_HOME"/dots/zsh/*/{pip,usage}.zsh(N))
(( ! $#cached )) || exit 5
''')

    def test_uv_script_and_function_shims_never_persist_session_values(self):
        directory = self.root/'commands'
        directory.mkdir()
        shim = directory/'uv'
        shim.write_text('#!' + ZSH + '\nprint -r -- "typeset -g UV_FIXTURE=$SESSION_FIXTURE"\n')
        shim.chmod(0o700)
        self.shell('''source "$DOTS/lib/dots/shell/cache.zsh"
path=("$HOME/commands" $path)
export SESSION_FIXTURE=from_script
_dots_source_generated uv uv generate-shell-completion zsh
[[ $UV_FIXTURE == from_script ]] || exit 1
uv() { print -r -- 'typeset -g UV_FIXTURE=from_function'; }
_dots_source_generated uv uv generate-shell-completion zsh
[[ $UV_FIXTURE == from_function ]] || exit 2
cached=("$XDG_CACHE_HOME"/dots/zsh/*/uv.zsh(N))
(( ! $#cached ))
''')

    def test_startup_without_optional_tools_or_plugins(self):
        from zsh_fixture import fixture, run
        root, repo, env = fixture(plugins=False)
        self.addCleanup(shutil.rmtree, root)
        relocated = root / '- dotfiles ü'
        repo.rename(relocated)
        repo = relocated
        env['DOTS'] = str(repo)
        for name in ('zshenv', 'zshrc'):
            link = Path(env['HOME']) / ('.' + name)
            link.unlink()
            link.symlink_to(repo / 'shells/zsh' / name)
        minimal = root / 'minimal-bin'
        minimal.mkdir()
        # Python and stat prepare a cold checkout. Leave every optional
        # generator and plugin manager out of the executable search path.
        for name in ('bash', 'zsh', 'python3', 'stat', 'mkdir', 'rm', 'mv'):
            exe = shutil.which(name)
            (minimal / name).symlink_to(exe)
        env.update(PATH=str(minimal), DOTS_INIT_THEME='0')
        for name in ('batpipe', 'batman'):
            (repo / 'scripts' / name).unlink()
        (Path(env['HOME']) / '.fzf.zsh').unlink()
        p = run(env, '''[[ $aliases[ll] == 'ls -la' ]] || exit 1
[[ -n ${functions[reload-completions]} && -n ${functions[is_termux]} ]] || exit 2
[[ ${_DOTS_COMPINIT_READY:-} == 1 ]] || exit 3
''')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn('command not found', p.stderr)

    def installed_plugin_stubs(self):
        for name in ['zsh-users---zsh-completions', 'Aloxaf---fzf-tab',
                     'zdharma-continuum---fast-syntax-highlighting',
                     'zsh-users---zsh-autosuggestions', 'Giammarco-Ferranti---deja',
                     'zsh-users---zsh-history-substring-search']:
            plugin = self.root / 'data/zinit/plugins' / name
            plugin.mkdir(parents=True, exist_ok=True)
            (plugin / (name.split('---')[1] + '.plugin.zsh')).touch()

    def suggestion_shell(self, code):
        self.installed_plugin_stubs()
        return self.shell('''_DOTS_STARTUP_MODE=full source "$DOTS/shells/zsh/plugins.zsh"
typeset -a loaded ice
zinit() {
  case $1 in
    light) loaded+=("$2");;
    ice) ice=("${@:2}");;
  esac
}
''' + code)

    def test_autosuggestions_override_and_reload_do_not_mix_engines(self):
        self.suggestion_shell('''DOTS_ZSH_SUGGESTIONS=autosuggestions
_dots_widget_plugins
DOTS_ZSH_SUGGESTIONS=deja
_dots_widget_plugins
[[ $_DOTS_SUGGESTION_ENGINE == autosuggestions ]] || exit 1
[[ ${#loaded} == 4 && $loaded[3] == zsh-users/zsh-autosuggestions ]] || exit 2
(( ${#ice} == 0 ))
''')

    def test_deja_default_selected_once_with_tab_and_style_defaults(self):
        exe = self.root / 'deja'
        exe.write_text('#!' + ZSH + '\\nexit 99\\n')
        exe.chmod(0o700)
        self.suggestion_shell('''path=("$HOME" $path)
unset DOTS_ZSH_SUGGESTIONS
ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=#123456'
_dots_widget_plugins
DOTS_ZSH_SUGGESTIONS=autosuggestions
_dots_widget_plugins
[[ $_DOTS_SUGGESTION_ENGINE == deja ]] || exit 1
[[ ${#loaded} == 4 && $loaded[3] == Giammarco-Ferranti/deja ]] || exit 2
[[ $DEJA_CYCLE_KEY == '' && $DEJA_HIGHLIGHT_STYLE == 'fg=#123456' ]] || exit 3
[[ "${(j: :)ice}" == 'lucid depth=1 pickdeja.plugin.zsh' ]]
''')

    def test_deja_missing_and_invalid_selection_fall_back(self):
        for value in ('deja', 'invalid', ''):
            with self.subTest(value=value):
                p = self.suggestion_shell(f'''path=()
DOTS_ZSH_SUGGESTIONS='{value}'
_dots_suggestion_plugin
[[ $_DOTS_SUGGESTION_ENGINE == autosuggestions ]] || exit 1
[[ $loaded == zsh-users/zsh-autosuggestions ]]
''')
                self.assertIn('using zsh-autosuggestions', p.stderr)

    def test_deja_preserves_explicit_keys_and_style(self):
        exe = self.root / 'deja'
        exe.write_text('#!' + ZSH + '\\nexit 99\\n')
        exe.chmod(0o700)
        for style in ('', 'fg=cyan'):
            self.suggestion_shell(f'''path=("$HOME" $path)
DOTS_ZSH_SUGGESTIONS=deja
DEJA_CYCLE_KEY='^N'
DEJA_HIGHLIGHT_STYLE='{style}'
_dots_suggestion_plugin
[[ $DEJA_CYCLE_KEY == '^N' && $DEJA_HIGHLIGHT_STYLE == '{style}' ]]
''')

    def test_suggestion_load_failure_can_retry(self):
        self.suggestion_shell('''DOTS_ZSH_SUGGESTIONS=autosuggestions
zinit() { return 1; }
_dots_suggestion_plugin && exit 1
[[ -z ${_DOTS_SUGGESTION_ENGINE:-} ]] || exit 2
zinit() { return 0; }
_dots_suggestion_plugin
[[ $_DOTS_SUGGESTION_ENGINE == autosuggestions ]]
''')

    def binary_shell(self, code, executable=True):
        self.installed_plugin_stubs()
        (self.root / "data/zinit/plugins/dots-deja-binary").mkdir(exist_ok=True)
        directory = self.root / 'release space ü'
        directory.mkdir(exist_ok=True)
        binary = directory / 'deja'
        binary.write_text('#!' + ZSH + '\n[[ $1 == --version ]]\n')
        binary.chmod(0o700 if executable else 0o600)
        return self.shell('''_DOTS_STARTUP_MODE=full source "$DOTS/shells/zsh/plugins.zsh"
DOTS_PLATFORM=wsl
MACHTYPE=x86_64
typeset -a ice loaded release_ice
integer downloads=0
zinit() {
  case $1 in
    ice) ice=("${@:2}");;
    light)
      if (( ${ice[(Ie)id-asdots-deja-binary]} )); then
        release_ice=("${ice[@]}")
        ice=()
        (( downloads += 1 ))
        path=("$HOME/release space ü" $path)
        (( ${fail_download:-0} )) && return 1
      else
        loaded+=("$2")
      fi
      ice=()
      ;;
  esac
  return 0
}
''' + code)

    def test_deja_activates_cached_binary_before_plugin_and_reload_is_quiet(self):
        p = self.binary_shell('''_dots_suggestion_plugin
[[ $_DOTS_SUGGESTION_ENGINE == deja && $downloads == 1 ]] || exit 1
[[ $loaded == Giammarco-Ferranti/deja ]] || exit 2
before=$PATH
_dots_suggestion_plugin
[[ $downloads == 1 && $PATH == $before ]] || exit 3
''')
        self.assertEqual(p.stdout + p.stderr, '')

    def test_deja_binary_release_architecture_selection(self):
        for platform in ('linux', 'wsl'):
            for arch, release in (('x86_64', 'amd64'), ('aarch64', 'arm64')):
                with self.subTest(platform=platform, arch=arch):
                    self.binary_shell(f'''DOTS_PLATFORM={platform}
MACHTYPE={arch}
_dots_deja_binary || exit 1
[[ $downloads == 1 && $release_ice == *bpickdeja_*_linux_{release}.tar.gz* ]]
''')

    def test_deja_download_failure_restores_path_and_locks_fallback(self):
        p = self.binary_shell('''fail_download=1
before=$PATH
_dots_suggestion_plugin
[[ $_DOTS_SUGGESTION_ENGINE == autosuggestions && $downloads == 1 ]] || exit 1
[[ $loaded == zsh-users/zsh-autosuggestions && $PATH == $before ]] || exit 2
(( ! $+commands[deja] )) || exit 3
_dots_suggestion_plugin
[[ $downloads == 1 ]]
''')
        self.assertIn('Zinit could not install Deja', p.stderr)

    def test_deja_unusable_release_falls_back(self):
        for executable in (True, False):
            with self.subTest(executable=executable):
                p = self.binary_shell('''if [[ -x "$HOME/release space ü/deja" ]]; then
  print -r -- '#!'$commands[zsh]$'\nexit 1' > "$HOME/release space ü/deja"
fi
before=$PATH
_dots_suggestion_plugin
[[ $_DOTS_SUGGESTION_ENGINE == autosuggestions && $PATH == $before ]]
''', executable=executable)
                self.assertIn('cannot run', p.stderr)

    def test_deja_no_download_for_overrides_platforms_or_architectures(self):
        for setting in ('DOTS_ZSH_SUGGESTIONS=none',
                        'DOTS_ZSH_SUGGESTIONS=autosuggestions',
                        'DOTS_ZSH_SUGGESTIONS=invalid',
                        'DOTS_PLATFORM=termux', 'DOTS_PLATFORM=msys',
                        'MACHTYPE=riscv64'):
            with self.subTest(setting=setting):
                self.binary_shell(setting + '''
_dots_suggestion_plugin
[[ $downloads == 0 && $_DOTS_SUGGESTION_ENGINE != deja ]]
''')

    def test_deja_existing_binary_avoids_install_and_probe(self):
        # A user's binary is trusted as before; even --version is not launched.
        self.binary_shell('''print -r -- '#!'$commands[zsh]$'\nexit 99' > "$HOME/release space ü/deja"
path=("$HOME/release space ü" $path)
_dots_suggestion_plugin
[[ $_DOTS_SUGGESTION_ENGINE == deja && $downloads == 0 ]]
''')

    def test_deja_real_zinit_uses_cached_release_without_downloading(self):
        manager = Path(os.environ['HOME']) / '.local/share/zinit/zinit.git'
        if not (manager / 'zinit.zsh').is_file():
            self.skipTest('public Zinit checkout unavailable')
        shutil.copytree(manager, self.root / 'manager',
                        ignore=shutil.ignore_patterns('.git', '*.zwc'))
        binary = self.root / 'deja'
        binary.write_text('#!' + ZSH + '\n[[ $1 == --version ]]\n')
        binary.chmod(0o700)
        cached = self.root / 'zinit space ü/plugins/dots-deja-binary'
        cached.mkdir(parents=True)
        shutil.copy2(binary, cached / 'deja')
        plugin = self.root / 'zinit space ü/plugins/Giammarco-Ferranti---deja'
        plugin.mkdir(parents=True)
        (plugin / 'deja.plugin.zsh').write_text('typeset -g plugin_sourced=yes\n')
        setup = '''typeset -gA ZINIT
ZINIT[HOME_DIR]="$HOME/zinit space ü"
source "$HOME/manager/zinit.zsh"
source "$HOME/manager/zinit-install.zsh"
_DOTS_STARTUP_MODE=full source "$DOTS/shells/zsh/plugins.zsh"
DOTS_PLATFORM=wsl
MACHTYPE=x86_64
.zinit-download-file-stdout() {
  print -r -- "$1" >> "$HOME/requests"
  return 97
}
_dots_suggestion_plugin || exit 1
[[ $_DOTS_SUGGESTION_ENGINE == deja && $plugin_sourced == yes ]] || exit 5
[[ $commands[deja] == "$ZINIT[PLUGINS_DIR]/dots-deja-binary/deja" ]] || exit 2
before=$PATH
_dots_deja_binary || exit 3
[[ $PATH == $before ]] || exit 4
'''
        self.shell(setup)
        self.assertFalse((self.root / 'requests').exists())
        self.shell(setup)
        self.assertFalse((self.root / 'requests').exists())

    def test_plugin_paths_keep_prefix_and_appended_provider_order(self):
        self.shell('''_DOTS_STARTUP_MODE=full source "$DOTS/shells/zsh/plugins.zsh"
typeset -U fpath
fpath=(core system)
_dots_plugin_setup() { fpath=(cache manager $fpath); }
_dots_load_plugin() { fpath+=(provider); }
_dots_completion_plugins
before="${(j.:.)fpath}"
fpath=(core $fpath)
_dots_completion_plugins
[[ "${(j.:.)fpath}" == "$before" ]]
''')

    def test_theme_switch_and_repeat_preserve_palette_and_fzf_options(self):
        shutil.copytree(REPO / 'lib/dots', self.repo / 'lib/dots', dirs_exist_ok=True)
        for command in (REPO / 'bin').glob('dots-theme*'):
            shutil.copy2(command, self.repo / 'bin' / command.name)
        shutil.copytree(REPO / 'themes/catppuccin/flavors', self.repo / 'themes/catppuccin/flavors')
        shutil.copy2(REPO / 'themes/catppuccin/theme.toml', self.repo / 'themes/catppuccin/theme.toml')
        (self.repo/'default').mkdir()
        for name in ('config.json', 'file-colors.toml', 'colors.toml', 'icons.toml'):
            source = REPO/'default'/name
            if source.is_file(): shutil.copy2(source, self.repo/'default'/name)
        src = self.repo / 'themes/catppuccin/src'
        src.mkdir(parents=True)
        (src / 'fzf.zsh').write_text('FZF_DEFAULT_OPTS+=" --color=$FLAVOR"\n')
        self.shell('''source "$DOTS/bin/lib/common.sh"
typeset -A themes
themes[root]="$DOTS/themes"
source "$DOTS/lib/dots/themes/shell.bash"
source "$DOTS/shells/shared/fzf.sh"
_dots_vivid_colors() { REPLY="colors:$1"; }
ok() { :; }
set_theme
[[ $catppuccin_flavor == mocha && $LS_COLORS == colors:catppuccin-mocha ]] || exit 1
before=$FZF_DEFAULT_OPTS
set_theme
[[ $FZF_DEFAULT_OPTS == $before ]] || exit 2
set_theme catppuccin-latte
[[ $catppuccin_flavor == latte && $LS_COLORS == colors:catppuccin-latte ]] || exit 3
[[ $FZF_DEFAULT_OPTS != *--color=mocha* && $FZF_DEFAULT_OPTS != *--color=latte* && $FZF_DEFAULT_OPTS == *${dots_roles[accent]}* && $FZF_DEFAULT_OPTS != $before ]]
''')

    def test_syntax(self):
        files = list((self.repo / 'shells/zsh').rglob('*.zsh'))
        files += [self.repo / 'shells/zsh/zshenv', self.repo / 'shells/zsh/zshrc',
                  self.repo / 'bin/lib/common.sh']
        for file in files:
            p = subprocess.run([ZSH, '-dfn', str(file)], env=self.env, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, str(file) + p.stderr)


if __name__ == '__main__':
    unittest.main()
