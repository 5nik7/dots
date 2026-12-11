#!/usr/bin/env python3
"""Manifest publication uses fake inventories and disposable local Git remotes."""
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
import unittest
from unittest.mock import patch

import test_git_operations as fixture
ROOT = fixture.PROJECT
sys.path.insert(0, str(ROOT/'lib/dots'))
sys.path.insert(0, str(ROOT/'plugins/pkgs'))


class WinGetPublishPackages(unittest.TestCase):
    def test_bulk_inventory_prepares_manifest_and_failed_inventory_preserves_it(self):
        from package_publish import Stage
        from pkgs_lib import manifests, winget

        def package(name, matches):
            return dict(id=name, name=name, source='winget', installed_version='1.0', version='2.0',
                        update_available=True, scope_matches=matches)

        rows = [package(f'Example.Tool{i}', ['user']) for i in range(150)]
        rows += [package('Other.Scope', ['machine']), package('Both.Scopes', ['machine', 'user']),
                 package('Missing.Scope', []), package('Duplicate.Scope', ['user', 'user'])]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            profile = root/'profiles/windows'
            profile.mkdir(parents=True)
            (profile/'profile.json').write_text('{"schema":1,"id":"windows"}')
            path = profile/'packages.json'
            original = json.dumps(dict(schema=1, groups=[dict(manager='winget', scope='user',
                packages=[dict(name='Example.Tool0', enabled=False, pin='0.9')])]))
            path.write_text(original)
            with patch.dict(os.environ, dict(HOME=temporary, USERPROFILE=temporary, XDG_CONFIG_HOME=temporary)), \
                 patch('profiles.detect', return_value=dict(platform='windows')), \
                 patch.object(manifests, 'platform', return_value='windows'), \
                 patch.object(manifests.scopes, 'bulk', return_value=[('winget', None)]), \
                 patch.object(manifests, 'available', return_value=True), patch.object(winget, 'which', return_value=None), \
                 patch.object(winget, 'query', side_effect=AssertionError('unexpected per-package scope probe')), \
                 patch.object(winget, 'bridge', return_value={'packages': rows}) as bridge:
                stage = Stage(root, quiet=True)
                bridge.assert_called_once_with('installed')
                self.assertEqual(stage.path, path)
                group, = json.loads(stage.content)['groups']
                packages = {p['name']: p for p in group['packages']}
                self.assertEqual(group['scope'], 'user')
                self.assertEqual(len(packages), 153)
                self.assertTrue(packages['Example.Tool149']['enabled'])
                self.assertFalse(packages['Example.Tool0']['enabled'])
                self.assertEqual(packages['Example.Tool0']['pin'], '0.9')
                self.assertEqual(packages['Example.Tool0']['observed_version'], '1.0')
                self.assertNotIn('Other.Scope', packages)
                for name in ('Both.Scopes', 'Missing.Scope', 'Duplicate.Scope'):
                    self.assertFalse(packages[name]['enabled'])
                    self.assertIn('ambiguous', packages[name]['reason'])
                bridge.side_effect = winget.Error('incomplete machine catalog')
                with self.assertRaisesRegex(ValueError, 'manifest update is incomplete.*incomplete machine catalog'):
                    Stage(root, quiet=True)
                self.assertEqual(path.read_text(), original)


@unittest.skipIf(os.name == 'nt', 'requires POSIX inventory and local SSH fixtures')
class PublishPackages(unittest.TestCase):
    setUp = fixture.GitOperations.setUp
    run_cmd = fixture.GitOperations.run_cmd
    git = fixture.GitOperations.git
    repo = fixture.GitOperations.repo
    remote_repo = fixture.GitOperations.remote_repo
    owned_remote = fixture.GitOperations.owned_remote

    def prepare(self, name):
        _, remote, repo = self.remote_repo(name)
        self.owned_remote(repo, remote)
        profile = repo/'profiles/termux';profile.mkdir(parents=True)
        (profile/'profile.json').write_text(json.dumps({'schema':1,'id':'termux'}))
        path = profile/'packages.json'
        path.write_text(json.dumps({'schema':1,'groups':[{'manager':'npm','scope':'global',
            'packages':[{'name':'hello','pin':'1','observed_version':'1','selection':'manual'},
                        {'name':'keep','enabled':False,'reason':'my choice'}, {'name':'absent'}]}]}))
        self.git(repo,'add','profiles');self.git(repo,'commit','-m','profile fixture')
        self.git(repo,'push','origin','HEAD:refs/heads/main')
        binaries=self.base/(name+'-bin');binaries.mkdir()
        # No host package-manager executables are exposed to the command.
        for command in ('bash','git','python3','uname','readlink','dirname','tr','cat','sed','sort','mkdir','rmdir','rm','sha256sum','date','find','wc','stat','pwd'):
            executable=shutil.which(command)
            if executable:(binaries/command).symlink_to(executable)
        git_exec=Path(self.git(repo,'--exec-path'))
        for command in ('git-upload-pack','git-receive-pack'):(binaries/command).symlink_to(git_exec/command)
        modules=self.base/(name+'-modules');modules.mkdir();(modules/'pip.py').write_text('raise SystemExit(1)\n')
        npm=binaries/'npm'
        npm.write_text('#!'+sys.executable+'\n'+'''import json,os,sys
from pathlib import Path
a=sys.argv[1:]
with open(os.environ['FIXTURE_QUERIES'],'a') as f:f.write(json.dumps(a)+'\\n')
if a!=['ls','--depth=0','--json','--global']:raise SystemExit(91)
if os.environ.get('FIXTURE_FAIL'):
 print(json.dumps({'error':'fixture inventory failure'}));raise SystemExit(1)
print(json.dumps({'dependencies':{'hello':{'version':'2'},'new':{'version':'3'}}}))
''');npm.chmod(0o755)
        env=dict(self.env,DOTS=str(repo),PREFIX=str(self.base/'usr'),TERMUX_VERSION='fixture',
                 TERMUX__PREFIX='',TERMUX_APP_PACKAGE_MANAGER='',PATH=str(binaries),PYTHONPATH=str(modules),
                 VIRTUAL_ENV='',BUNDLE_GEMFILE='',FIXTURE_QUERIES=str(self.base/(name+'-queries')))
        return repo,remote,path,env

    def publish(self, repo, env, *args, frontend='native', ok=True):
        command=([sys.executable,'-B',str(ROOT/'lib/dots/git/cli.py'),'publish'] if frontend=='native' else
                 [shutil.which('bash'),str(ROOT/'bin/dots-git-publish')])
        return self.run_cmd([*command,'-C',str(repo),'--config',str(self.config),'--no-wiki','--update-packages',*args],env=env,ok=ok)

    def test_terminal_publication_spacing_does_not_grow_with_selected_files(self):
        from progress_terminal_fixture import EmulatedCommand
        from termios import ECHO, ECHONL, TCSANOW, tcgetattr, tcsetattr
        from termux_progress import Emulator

        # Keep eligibility and static phase reporting identical in both runs.
        # Only the paint is suppressed in the reference run. The stop counter
        # also catches a pause for a buffered file even if no frame won the race.
        instrument = """
import atexit, json, os, sys
from pathlib import Path
if Path(sys.argv[0]) == Path(os.environ['PUBLISH_CONTROLLER']):
    import progress
    counts = {'stops': 0, 'paints': 0}
    stop, paint = progress.Progress._stop, progress.Progress._paint_frame
    def observe_stop(meter):
        counts['stops'] += 1
        return stop(meter)
    def observe_paint(meter, *args):
        counts['paints'] += 1
        if not os.environ.get('SUPPRESS_PAINT'):
            return paint(meter, *args)
    progress.Progress._stop = observe_stop
    progress.Progress._paint_frame = observe_paint
    progress.DELAY = 0
    atexit.register(lambda: Path(os.environ['PUBLISH_COUNTS']).write_text(json.dumps(counts)))
"""
        def transcript(screen, argv, repo, env, *, baseline, cancel=False):
            run_env = dict(env, SUPPRESS_PAINT='1' if baseline else '')
            with EmulatedCommand(screen, argv, repo, run_env, 100, 18) as command:
                screen.feed(b'BEGIN\r\n')
                if cancel:
                    mode = tcgetattr(command.master)
                    mode[3] &= ~(ECHO | ECHONL)
                    tcsetattr(command.master, TCSANOW, mode)
                    command.wait_for(lambda rows: any('[y/N]' in row for row in rows))
                    os.write(command.master, b'n\n')
                self.assertEqual(command.finish(), 0, screen.lines())
                screen.feed(b'END\r\n')
            rows = screen.lines()
            rows = rows[rows.index('BEGIN'):rows.index('END') + 1]
            # The default commit message includes the current UTC minute.
            return [re.sub(r'\d{4}-\d\d-\d\d \d\d:\d\d UTC', 'YYYY-MM-DD HH:MM UTC', r) for r in rows]

        stop_counts = []
        with Emulator(self.base) as screen:
            for count in (0, 1, 24):
                with self.subTest(selected=count):
                    repo, remote, _, env = self.prepare(f'spacing-{count}')
                    initial_head = self.git(repo, 'rev-parse', 'HEAD')
                    config = Path(env['XDG_CONFIG_HOME'])/'dots/git.conf'
                    config.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(self.config, config)
                    for index in range(count):
                        (repo/f'selected-file-{index:02d}').write_text('fixture change\n')
                    seed = self.base/f'seed-{count}'
                    seed.mkdir()
                    for source in (repo, remote):
                        shutil.copytree(source, seed/source.name, symlinks=True)
                    modules = Path(env['PYTHONPATH'])
                    (modules/'sitecustomize.py').write_text(instrument)
                    record = self.base/f'counts-{count}.json'
                    env.update(PYTHONPATH=os.pathsep.join([str(modules), str(ROOT/'lib/dots')]),
                               TERM='xterm-256color', DOTS_PROFILE='termux', DOTS_PROGRESS='both',
                               DOTS_PROFILE_CHECKOUT=str(repo), DOTS_PROFILE_BIN_PATHS=str(ROOT/'bin'),
                               PUBLISH_CONTROLLER=str(ROOT/'lib/dots/git/cli.py'), PUBLISH_COUNTS=str(record))
                    argv = [shutil.which('bash'), str(ROOT/'bin/dots'), 'git', 'publish',
                            '--all', '--yes', '--update-packages']
                    if count == 1:
                        # A real hook can bypass Git's captured stdio. Leave
                        # its output unterminated in both reference and live runs.
                        hooks = self.base/'partial-hooks'
                        hooks.mkdir()
                        hook = hooks/'pre-commit'
                        hook.write_text('#!' + sys.executable + '\n'
                                        'with open("/dev/tty", "w") as tty: tty.write("PARTIAL-HOOK")\n')
                        hook.chmod(0o755)
                        env['GIT_CONFIG_VALUE_2'] = str(hooks)
                        # The private PTY is already in a new session. Claim it as
                        # the controlling terminal to make /dev/tty the fixture.
                        argv = [sys.executable, '-c',
                                'import fcntl,os,sys,termios; fcntl.ioctl(0,termios.TIOCSCTTY,0); '
                                'os.execv(sys.argv[1],sys.argv[1:])', *argv]
                    transcripts = []
                    for baseline in (True, False):
                        if not baseline:
                            # Restore identical disposable input and absolute paths
                            # so widths, heading wraps and displayed URLs match.
                            for source in (repo, remote):
                                source.rename(seed/('completed-' + source.name))
                                (seed/source.name).rename(source)
                        transcripts.append(transcript(screen, argv, repo, env, baseline=baseline))
                        counts = json.loads(record.read_text())
                        self.assertGreater(counts['paints'], 0)
                        head = self.git(repo, 'rev-parse', 'HEAD')
                        self.assertNotEqual(head, initial_head)
                        self.assertEqual(head, self.git(remote, 'rev-parse', 'main'))
                        if not baseline: stop_counts.append(counts['stops'])
                    self.assertEqual(*transcripts)
                    text = '\n'.join(transcripts[1])
                    for phase in ('Fetching upstream', 'Committing selected changes', 'Pushing selected changes'):
                        self.assertIn(phase, text)
                    if count == 1:
                        self.assertEqual(text.count('PARTIAL-HOOK'), 1)
                    self.assertEqual(text.count('selected-file-'), count)
                    self.assertEqual(text.count('profiles/termux/packages.json'), 1)
                    self.assertIn('Complete', text)
                    if count == 0:
                        # With local input echo disabled, the confirmation answer
                        # need not advance the cursor past the prompt.
                        (repo/'cancelled-file').write_text('fixture change\n')
                        head = self.git(repo, 'rev-parse', 'HEAD')
                        confirm = [arg for arg in argv if arg != '--yes']
                        cancelled = [transcript(screen, confirm, repo, env, baseline=baseline, cancel=True)
                                     for baseline in (True, False)]
                        self.assertEqual(*cancelled)
                        self.assertIn('Publish the selected changes? [y/N]', '\n'.join(cancelled[1]))
                        self.assertIn('nothing committed or pushed', '\n'.join(cancelled[1]))
                        self.assertEqual(self.git(remote, 'rev-parse', 'main'), head)
        self.assertEqual(len(stop_counts), 3)
        self.assertEqual(len(set(stop_counts)), 1, stop_counts)

    def test_preview_pure_then_publish_preserves_edits_and_unrelated_files_both_frontends(self):
        for frontend in ('native','bash'):
            repo,remote,path,env=self.prepare(frontend)
            env.update(DOTS_COLOR='always',DOTS_ICONS='always')
            (repo/'staged').write_text('include');self.git(repo,'add','staged')
            (repo/'unrelated').write_text('leave unstaged')
            before=path.read_bytes();index=(repo/'.git/index').read_bytes();refs=self.git(repo,'show-ref')
            preview=json.loads(self.publish(repo,env,'--dry-run','--json',frontend=frontend).stdout)
            self.assertTrue(preview['complete']);self.assertTrue(preview['dry_run'])
            self.assertEqual(path.read_bytes(),before);self.assertEqual((repo/'.git/index').read_bytes(),index)
            self.assertEqual(self.git(repo,'show-ref'),refs);self.assertFalse((repo/'.git/git-it.lock').exists())
            result=json.loads(self.publish(repo,env,'--yes','--json',frontend=frontend).stdout)
            self.assertTrue(result['complete'])
            stored=json.loads(self.git(remote,'show','main:profiles/termux/packages.json'))
            packages={p['name']:p for p in stored['groups'][0]['packages']}
            self.assertEqual(packages['hello']['observed_version'],'2');self.assertEqual(packages['hello']['pin'],'1')
            self.assertEqual(packages['hello']['selection'],'manual');self.assertFalse(packages['keep']['enabled'])
            self.assertEqual(packages['keep']['reason'],'my choice');self.assertIn('absent',packages);self.assertIn('new',packages)
            committed=self.git(remote,'ls-tree','--name-only','main').splitlines()
            self.assertIn('staged',committed);self.assertNotIn('unrelated',committed)
            self.assertEqual((repo/'unrelated').read_text(),'leave unstaged')
            self.assertEqual(self.git(repo,'rev-parse','HEAD'),self.git(remote,'rev-parse','main'))
            before=self.git(repo,'rev-parse','HEAD');stamp=path.stat().st_mtime_ns
            self.publish(repo,env,'--yes','--json',frontend=frontend)
            self.assertEqual(self.git(repo,'rev-parse','HEAD'),before);self.assertEqual(path.stat().st_mtime_ns,stamp)

    def test_failed_export_and_partial_staging_stop_before_publication(self):
        repo,remote,path,env=self.prepare('failure')
        head=self.git(repo,'rev-parse','HEAD');before=path.read_bytes();index=(repo/'.git/index').read_bytes()
        failed=json.loads(self.publish(repo,dict(env,FIXTURE_FAIL='1'),'--yes','--json',ok=False).stdout)
        self.assertFalse(failed['complete']);self.assertIn('inventory failure',str(failed['events']))
        self.assertEqual(path.read_bytes(),before);self.assertEqual((repo/'.git/index').read_bytes(),index)
        self.assertEqual(self.git(remote,'rev-parse','main'),head)
        data=json.loads(path.read_text());data['groups'][0]['packages'][0]['pin']='4';path.write_text(json.dumps(data))
        self.git(repo,'add','profiles/termux/packages.json')
        data['groups'][0]['packages'][0]['pin']='5';path.write_text(json.dumps(data));before=path.read_bytes()
        index=(repo/'.git/index').read_bytes()
        failed=json.loads(self.publish(repo,env,'--yes','--json',ok=False).stdout)
        self.assertFalse(failed['complete']);self.assertIn('partially staged',str(failed['events']))
        self.assertEqual(path.read_bytes(),before);self.assertEqual((repo/'.git/index').read_bytes(),index)
        self.assertEqual(self.git(repo,'rev-parse','HEAD'),head)

    def test_human_review_lists_manifest_once(self):
        repo,remote,path,env=self.prepare('human-review')
        # The manifest has both an already selected edit and a package export event.
        document=json.loads(path.read_text());document['groups'][0]['packages'][0]['reason']='keep this edit'
        path.write_text(json.dumps(document));self.git(repo,'add','profiles/termux/packages.json')
        for mode in ('default', 'short', 'verbose'):
            preview=self.publish(repo,env,'--dry-run','--view',mode).stdout
            self.assertEqual(preview.count('profiles/termux/packages.json'),1,preview)
            self.assertIn('[M ] (1)' if mode == 'short' else 'staged modified (1)',preview)
            self.assertIn('Refresh and include',preview)
        output=self.publish(repo,env,'--yes','--view','default').stdout
        self.assertEqual(output.count('profiles/termux/packages.json'),1,output)
        self.assertIn('published',output)

    def test_missing_manifest_is_created_and_ignored_manifest_is_refused(self):
        repo,remote,path,env=self.prepare('new-manifest')
        self.git(repo,'rm','profiles/termux/packages.json');self.git(repo,'commit','-m','remove fixture manifest')
        self.git(repo,'push','origin','HEAD:refs/heads/main')
        (repo/'.gitignore').write_text('profiles/termux/packages.json\n')
        head=self.git(repo,'rev-parse','HEAD')
        failed=json.loads(self.publish(repo,env,'--yes','--json',ok=False).stdout)
        self.assertFalse(failed['complete']);self.assertIn('ignored',str(failed['events']));self.assertFalse(path.exists())
        (repo/'.gitignore').unlink()
        self.publish(repo,env,'--yes','--json')
        self.assertTrue(path.is_file());self.assertNotEqual(self.git(repo,'rev-parse','HEAD'),head)

    def test_cancel_and_manifest_drift_preserve_source_and_index(self):
        from wiki_git import core
        module=core()
        for change in (False,True):
            repo,remote,path,env=self.prepare('drift' if change else 'cancel')
            head=self.git(repo,'rev-parse','HEAD');index=(repo/'.git/index').read_bytes();before=path.read_bytes()
            def confirm(*args):
                if change:path.write_text(json.dumps({'schema':1,'groups':[]}))
                return change
            with patch.dict(os.environ,env,clear=True),patch.object(sys,'argv',['git','publish','-C',str(repo),'--config',str(self.config),'--no-wiki','--update-packages']), \
                 patch.object(module.sys.stdin,'isatty',return_value=True),patch.object(module,'gum_confirm',side_effect=confirm),redirect_stdout(io.StringIO()):
                self.assertEqual(module.main(),int(change))
            self.assertEqual(self.git(repo,'rev-parse','HEAD'),head);self.assertEqual((repo/'.git/index').read_bytes(),index)
            self.assertEqual(path.read_bytes(),json.dumps({'schema':1,'groups':[]}).encode() if change else before)
            self.assertFalse((repo/'.git/git-it.lock').exists())

    def test_invalid_publish_scopes(self):
        for command in ('sync','submodules-publish'):
            result=self.run_cmd([sys.executable,'-B',str(ROOT/'lib/dots/git/cli.py'),command,'--update-packages'],ok=False)
            self.assertEqual(result.returncode,2);self.assertIn('requires root git publish',result.stderr)


if __name__=='__main__':unittest.main()
