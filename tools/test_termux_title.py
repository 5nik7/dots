"""Termux titles in a disposable checkout, private sockets and simulated app PTYs."""
import json
import os
from pathlib import Path
import re
import runpy
import select
import shlex
import shutil
import signal
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

import test_profile_config as fixtures
import termux_title as title

ROOT = fixtures.ROOT
TMUX = shutil.which('tmux')
BASH = shutil.which('bash')
bars = runpy.run_path(str(ROOT/'config/tmux/bar-control.py'))
import drawer


class Titles(unittest.TestCase):
    def setUp(self):
        fixture = fixtures.ProfileConfig()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.home, self.root = fixture.home, fixture.root
        self.env = fixture.env
        self.run_config = fixture.run_config
        self.env.update(SHELL=BASH or 'bash', LANG='C.UTF-8', TMPDIR=str(self.home), TERM='xterm-256color',
                        PYTHONDONTWRITEBYTECODE='1', TERMUX_APP__PID=str(os.getpid()))
        self.profile = fixture.path.with_name('config.json')
        self.profile.write_text('{"schema":3}')
        shutil.copytree(ROOT/'default', self.root/'default')
        for file in ['bin/dots-termux-title', 'bin/dots.ps1', 'profiles/termux/bin/termux-title']:
            (self.root/file).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT/file, self.root/file)
        self.folder = self.home/'dots'
        (self.folder/'.git').mkdir(parents=True)
        for context in [patch.dict(os.environ, self.env, clear=True), patch.object(title, 'ROOT', self.root)]:
            context.start()
            self.addCleanup(context.stop)

    def test_render(self):
        opt = title.preferences()[0]
        self.assertEqual(opt, title.full_preferences()[0])
        self.assertEqual(title.render(opt, 'dots', 'codex', 'Working', '⠋'), 'dots · ⠋ codex · Working')
        self.assertEqual(title.render(opt, 'dots', 'codex', 'Ready'), 'dots · codex · Ready')
        self.assertEqual(title.render(opt, 'dots', 'nvim'), 'dots · nvim')
        self.assertEqual(title.render(dict(opt, preset='workspace'), 'dots', 'nvim', window='2'), 'dots · 2')
        self.assertEqual(title.render(dict(opt, preset='application'), 'dots', 'yazi'), 'Yazi')
        self.assertEqual(title.render(dict(opt, preset='project'), 'dots', 'nvim'), 'dots')
        for field, expected in [('question','Question'), ('blocked','Approval'), ('plan_ready','Plan ready'),
                                ('plan','Planning'), ('thinking','Thinking')]:
            self.assertEqual(title.state_label({field: True, 'state': 'working' if field=='thinking' else 'idle'}), expected)
        self.assertEqual(title.state_label(dict(state='waiting')), 'Waiting')
        self.assertEqual(title.clean('a\n\r\x07\x1b\x9c\u202e b'), 'a b')
        self.assertEqual(len(title.render(opt, '界'*120, 'codex', 'Thinking', '⠋')), 96)

    def test_drawer_details_and_shortening(self):
        opt = title.preferences()[0]
        topic = 'Audit tmux indicators and settings'
        for state in ('Ready', 'Working', 'Thinking', 'Planning', 'Approval', 'Question', 'Waiting'):
            spinner = '⠋ ' if state in ('Working','Thinking') else ''
            self.assertEqual(title.render(opt,'dots','codex',state,'⠋',thread=topic),
                             f'dots · {spinner}codex · {state} · {topic}')
        def draft(options):
            return title.render(options,'dots','codex','Ready',thread=topic,editor='basename.md')
        self.assertEqual(draft(opt), 'dots · codex · Ready · ' + topic + ' | nvim · basename.md')
        self.assertEqual(draft(dict(opt, file=False, thread_title=False)), 'dots · codex · Ready | nvim')
        self.assertEqual(draft(dict(opt, state=False, embedded_separator=' / ')),
                         'dots · codex · ' + topic + ' / nvim · basename.md')
        self.assertEqual(draft(dict(opt, max_chars=50)), 'dots · codex · Ready · Audit… | nvim · basename.md')
        for n in range(12, 97):
            self.assertLessEqual(len(draft(dict(opt, max_chars=n))), n)
        self.assertEqual(title.render(opt,'~','nvim',editor=''), '~ · nvim')
        self.assertEqual(title.render(opt,'~','nvim',editor=str(self.folder/'docs/file.md')),
                         'dots · nvim · docs/file.md')
        other = self.folder/'nested'
        (other/'.git').mkdir(parents=True)
        self.assertEqual(title.render(opt,'dots','nvim',editor=str(other/'src/test.py')),
                         'nested · nvim · src/test.py')
        file = str(self.home/'dirname/basename.md')
        self.assertEqual(title.render(opt,'dots','nvim',editor=file), 'nvim · ~/dirname/basename.md')
        self.assertEqual(title.render(dict(opt,file=False),'dots','nvim',editor=file), 'dots · nvim')
        self.assertTrue(title.render(dict(opt,max_chars=20),'~','nvim',editor=file).endswith('basename.md'))
        self.assertEqual(title.render(dict(opt,max_chars=18),'~','nvim',editor=file), 'nvim · basename.md')
        self.assertEqual(title.render(opt,'dots','codex','Ready',thread='a\x07\nb'), 'dots · codex · Ready · a b')

    def test_config(self):
        from config_menu import Inventory
        from config_completion import value_candidates
        key = 'icons.termux.title.codex'
        self.assertEqual(self.run_config('get', key).stdout, 'codex\n')
        menu = Inventory(self.root, self.profile.parent.name)
        self.assertIn('Codex', menu.find(key).constraints['presets'])
        self.assertIn('R', menu.find(key).constraints['presets'])
        for field in ('thread_title', 'file'):
            self.assertEqual(self.run_config('get', 'termux.title.'+field).stdout, 'true\n')
            self.run_config('set', 'termux.title.'+field, 'false', '--no-refresh')
            self.assertFalse(title.preferences()[0][field])
        self.assertEqual([x[0] for x in value_candidates(self.root, 'termux.title.spinner.mode')],
                         ['adaptive', 'always', 'static'])
        for key_, value in [('termux.title.max_chars', '11'), ('termux.title.spinner.interval_ms','50'),
                            ('termux.title.spinner.preset', 'invalid'), ('termux.title.separator','\x07'),
                            ('termux.title.embedded_separator','\n')]:
            self.run_config('set', key_, value, '--dry-run', code=1)
        saved = json.loads(self.run_config('set', key, 'Codex', '--json').stdout)
        self.assertEqual([c['app'] for c in saved['refresh']['consumers']], ['termux'])
        self.run_config('set', 'termux.title.spinner.mode', 'static', '--no-refresh')
        self.run_config('set', 'termux.title.embedded_separator', ' / ', '--no-refresh')
        opt = title.preferences()[0]
        self.assertEqual(opt['embedded_separator'], ' / ')
        self.assertEqual(opt, title.full_preferences()[0])
        self.assertEqual(opt['labels']['codex'], 'Codex')
        self.assertEqual(opt['spinner']['mode'], 'static')
        self.run_config('unset', key, '--no-refresh')
        self.assertEqual(title.preferences()[0]['labels']['codex'], 'codex')

    @unittest.skipUnless(BASH, 'Bash required')
    def test_completion(self):
        from native_completion import complete
        for shell in ('nu','xonsh','powershell','bash','zsh','fish'):
            for words, expected in [(['dots','termux','title','--ap'],'--apply'),
                                    (['termux-title','--cl'],'--clear'),
                                    (['dots','config','set','termux.title.spinner.mode','adap'],'adaptive')]:
                with self.subTest(shell=shell, words=words):
                    if shell in ('nu','xonsh','powershell'):
                        values = [r['value'] for r in complete(self.root,shell,words)]
                    else:
                        out = subprocess.check_output([BASH, self.root/'bin/dots','__complete',shell,
                                                       str(len(words)-1),'--',*words],cwd=self.home,timeout=15)
                        values = [line.split('\t')[1] for line in out.decode().splitlines()]
                    self.assertEqual(values,[expected])

    @unittest.skipUnless(BASH, 'Bash required')
    def test_routes(self):
        routes = [[BASH, self.root/'bin/dots', 'termux', 'title'],
                  [sys.executable, self.root/'lib/dots/cli.py', 'termux', 'title'],
                  [sys.executable, self.root/'profiles/termux/bin/termux-title']]
        if shutil.which('pwsh'):
            routes.append(['pwsh', '-NoProfile', '-File', self.root/'bin/dots.ps1', 'termux', 'title'])
        for route in routes:
            for flags, code in [([], 0), (['--text','literal #W'], 1)]:
                result = subprocess.run([*route,*flags,'--json'], cwd=self.folder, stdin=subprocess.DEVNULL,
                                        capture_output=True, timeout=25)
                self.assertEqual(result.returncode, code, (route, result.stderr))
                data = json.loads(result.stdout)
                self.assertNotIn(b'\033',result.stdout)
                if not flags:
                    self.assertEqual(data, dict(action='preview',schema=1,title='dots · Bash',enabled=True))
                else:
                    self.assertIn('verified', data['error'])
        for width in [40,80,120]:
            result = subprocess.check_output([*routes[0]], env=dict(self.env, COLUMNS=str(width)), cwd=self.folder)
            self.assertEqual(result.decode(), 'dots · Bash\n')

    @unittest.skipUnless(BASH and Path('/proc/self/stat').exists(),'local PTY required')
    def test_plain_terminal(self):
        import pty
        result = self.home/'result'
        self.env.update(TERMUX_VERSION='fixture')
        direct = [sys.executable,'-B',str(self.root/'profiles/termux/bin/termux-title')]
        dots = [BASH,str(self.root/'bin/dots'),'termux','title']
        commands = [direct, [*dots,'--text','Build\x07\n\x1b2'], [*direct,'--clear'], [*dots,'--apply']]
        script = ' && '.join(shlex.join([*args,'--json'])+' >> '+shlex.quote(str(result)) for args in commands)
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.folder)
            os.execve(BASH,[BASH,'--norc','-c',script],self.env)
        self.addCleanup(os.close,fd)
        out = b''
        while select.select([fd],[],[],10)[0]:
            try:
                data = os.read(fd,65536)
            except OSError:
                break
            if not data:
                break
            out += data
        else:
            os.kill(pid,signal.SIGHUP)
        self.assertEqual(os.waitpid(pid,0)[1],0,out)
        self.assertEqual(out,'\033]2;Build 2\a\033]2;\a\033]2;dots · Bash\a'.encode())
        self.assertEqual([json.loads(row)['title'] for row in result.read_bytes().splitlines()],
                         ['dots · Bash','Build 2','','dots · Bash'])

    def attach(self, wrapped=False, session='lab'):
        import pty
        args = [TMUX,'-S',self.socket,'attach-session','-t',session]
        if wrapped:
            args[:0] = [sys.executable,'-B',str(ROOT/'config/tmux/agent-client.py')]
        pid, fd = pty.fork()
        if not pid:
            os.chdir(self.folder)
            os.execve(args[0],args,self.env)
        def finish():
            os.close(fd)
            if not os.waitpid(pid,os.WNOHANG)[0]:
                os.kill(pid,signal.SIGHUP)
                os.waitpid(pid,0)
        self.addCleanup(finish)
        return fd

    def start(self):
        self.socket = str(self.home/'s')
        self.env.update(TERMUX_VERSION='fixture', TMUX_TMPDIR=str(self.home))
        os.environ.update(self.env)
        self.cmd = [TMUX,'-S',self.socket]
        self.tmux = lambda *args: subprocess.check_output([*self.cmd,*args],cwd=self.folder,timeout=5).decode().strip()
        source = (ROOT/'config/tmux/tmux.conf').read_text()
        config = self.home/'test.conf'
        config.write_text("set -g status off\n"+source[source.index('set -g set-titles on'):source.index('# Theme\n',source.index('set -g set-titles on'))])
        self.tmux('-f',str(config),'new-session','-d','-s','lab',BASH,'--norc','--noprofile')
        self.addCleanup(subprocess.run,[*self.cmd,'kill-server'],capture_output=True,timeout=3)
        self.drawer = drawer.Drawer(bars['status'])

    def poll(self):
        now = time.monotonic()
        updates, _ = bars['changes'](self.socket,now+4,drawer=self.drawer)
        updates.extend(self.drawer.draw(now))
        if updates:
            self.tmux(*bars['batch'](updates))
        return updates

    def expect(self, fd, expected, timeout=8):
        end = time.monotonic()+timeout
        out = b''
        while time.monotonic()<end:
            self.poll()
            if select.select([fd],[],[],.15)[0]:
                out += os.read(fd,65536)
            if expected in [x.decode() for x in re.findall(rb'\033\][02];([^\a\033]*)',out)]:
                return
        self.fail((expected,out[-500:],self.tmux(*drawer.LIST,drawer.FIELDS),self.drawer.rows))

    @unittest.skipUnless(TMUX and BASH and Path('/proc/self/stat').exists(),'local tmux PTY required')
    def test_private_worker(self):
        self.start()
        worker_dir = self.root/'config/tmux'
        shutil.copytree(ROOT/'config/tmux',worker_dir)
        script = shlex.join([sys.executable,'-B','-c',
            'import ctypes,time;ctypes.CDLL(None).prctl(15,b"codex",0,0,0);time.sleep(60)'])
        self.tmux('new-window','-t','lab:','-c',str(self.folder),'exec '+script)
        self.tmux('select-pane','-t','lab','-T','private | Thinking')
        fd = self.attach(True)
        worker = subprocess.Popen([sys.executable,'-B',worker_dir/'bar-control.py',self.socket],
                                  env=self.env,cwd=self.folder,stdin=subprocess.DEVNULL)
        def stop():
            worker.terminate()
            worker.wait(timeout=3)
        self.addCleanup(stop)
        def capture(until):
            end = time.monotonic()+10
            out = b''
            while time.monotonic()<end:
                self.assertIsNone(worker.poll())
                if select.select([fd],[],[],.15)[0]:
                    out += os.read(fd,65536)
                    values = re.findall(rb'\033\][02];([^\a\033]*)',out)
                    if until([v.decode() for v in values]):
                        return
            self.fail(out[-500:])
        capture(lambda values: len({v for v in values if v.startswith('dots · ') and v.endswith(' codex · Thinking')})>=2)
        self.profile.write_text('{"schema":3,"termux":{"icons":{"title":{"codex":"Codex"}},'
                                '"settings":{"title":{"spinner":{"enabled":false}}}}}')
        capture(lambda values: 'dots · Codex · Thinking' in values)

    @unittest.skipUnless(TMUX and BASH and Path('/proc/self/stat').exists(),'local tmux PTY required')
    def test_private_clients(self):
        self.start()
        fd = self.attach()
        self.expect(fd,'dots · Bash')
        self.assertEqual(self.poll(),[])
        self.tmux('new-session','-d','-s','other','-c',str(self.home),BASH,'--norc','--noprofile')
        second = self.attach(True,'other')
        self.expect(second,'~ · Bash')
        self.assertEqual(len(self.drawer.rows),2)
        self.assertTrue(any(r['prefix'] for r in self.drawer.rows))
        self.assertEqual(self.tmux('display-message','-p','-t','lab','#{session_name}'),'lab')
        self.assertEqual(self.poll(),[])
        self.profile.write_text('{"schema":3,"termux":{"settings":{"title":{"enabled":false}}}}')
        self.poll()
        self.assertFalse(self.drawer.frames)
        self.assertTrue(all(not self.tmux('show-options','-gqv', drawer.KEY+key) for key in self.drawer.previous))

    @unittest.skipUnless(TMUX and BASH and Path('/proc/self/stat').exists(),'local tmux PTY required')
    def test_private_manual_title(self):
        self.start()
        (self.root/'config/tmux').mkdir()
        for name in ('drawer.py','agent_client_identity.py'):
            shutil.copy2(ROOT/'config/tmux'/name, self.root/'config/tmux'/name)
        fd = self.attach()
        self.expect(fd,'dots · Bash')
        result = self.home/'output'
        def execute(*args):
            command = shlex.join([BASH,str(self.root/'bin/dots'),'termux','title','--json',*args])
            output = result.with_suffix('.'+str(time.monotonic_ns()))
            os.write(fd,(command+' > '+shlex.quote(str(output))+'\n').encode())
            deadline = time.monotonic()+10
            while time.monotonic() < deadline:
                if output.exists() and output.stat().st_size:
                    return json.loads(output.read_bytes())
                time.sleep(.1)
            self.fail('title command did not return')
        self.assertEqual(execute()['title'],'dots · Bash')
        text = 'Build #W #{pane_title} ;'
        self.assertEqual(execute('--text',text)['title'],text)
        self.expect(fd,text)
        self.assertEqual(self.poll(),[])
        self.assertEqual(execute('--clear')['title'],'')
        self.expect(fd,'')
        self.assertEqual(self.poll(),[])
        self.assertEqual(execute('--text','0')['title'],'0')
        self.expect(fd,'0')
        self.assertEqual(execute('--apply')['title'],'dots · Bash')
        self.expect(fd,'dots · Bash')
        self.attach()
        end = time.monotonic()+5
        while time.monotonic() < end and len(self.tmux('list-clients').splitlines()) < 2:
            time.sleep(.1)
        self.assertIn('one verified',execute('--text','ambiguous')['error'])

    @unittest.skipUnless(TMUX and BASH and Path('/proc/self/stat').exists(),'local tmux PTY required')
    def test_private_activity(self):
        self.start()
        fd = self.attach()
        self.expect(fd,'dots · Bash')
        for name in ['nvim','codex']:
            script = shlex.join([sys.executable,'-B','-c',
                'import ctypes,time;ctypes.CDLL(None).prctl(15,b"'+name+'",0,0,0);time.sleep(60)'])
            self.tmux('new-window','-t','lab:','-c',str(self.folder),'exec '+script)
            self.tmux('select-pane','-t','lab','-T','private | Working')
            if name=='nvim':
                self.expect(fd,'dots · nvim')
                pid = self.tmux('display-message','-p','-t','lab','#{pane_pid}')
                start = bars['status'].parse_stat(Path(f'/proc/{pid}/stat').read_bytes())['starttime']
                filename = str(self.folder/'docs/test.md').encode().hex()
                for token, expected in [(f'{pid}:{start}:f:{filename}', 'dots · nvim · docs/test.md'),
                                        (f'{pid}:{start-1}:f:{filename}', 'dots · nvim')]:
                    self.tmux('set-option','-p','-t','lab','@dots-drawer-editor',token)
                    self.expect(fd,expected)
                    with patch.object(title, 'file_label', side_effect=AssertionError('unchanged file')):
                        self.assertEqual(self.poll(), [])
        self.expect(fd,'dots · ⠋ codex · Working')
        self.expect(fd,'dots · ⠙ codex · Working')
        self.assertEqual(self.tmux('display-message','-p','-t','lab','#{pane_title}'),'private | Working')
        self.tmux('new-session','-d','-s','other',BASH,'--norc','--noprofile')
        second = self.attach(False,'other')
        self.expect(second,'dots · Bash')
        self.assertEqual(self.drawer.next_frame,float('inf'))
        self.assertEqual(self.poll(),[])
        self.tmux('select-pane','-t','lab','-T','private | Ready')
        self.expect(fd,'dots · codex · Ready')

    @unittest.skipUnless(TMUX and BASH and Path('/proc/self/stat').exists(),'local tmux PTY required')
    def test_verified_thread_and_prompt_edit(self):
        home = self.home/'.codex'
        home.mkdir(exist_ok=True)
        os.environ['CODEX_HOME'] = str(home)
        (home/'config.toml').write_text('[tui]\nterminal_title=["activity","run-state","thread","thread-id"]\n')
        self.start()
        # Both processes own the foreground group. Leave the pane markers
        # behind on exit to prove stale metadata alone cannot expose a path.
        script = shlex.join([sys.executable,'-B','-c',
            'import ctypes,os,time\n'
            'rename=ctypes.CDLL(None).prctl\n'
            'rename(15,b"codex",0,0,0)\n'
            'if not os.fork():\n'
            ' rename(15,b"nvim",0,0,0)\n'
            ' open("child","w").write(str(os.getpid()))\n'
            ' while not os.path.exists("done"): time.sleep(.05)\n'
            'else:\n'
            ' os.wait()\n'
            ' time.sleep(60)'])
        self.tmux('new-window','-t','lab:','-c',str(self.folder),'exec '+script)
        topic = 'Audit #W #{pane_title}'
        thread = '01982312-1234-7777-abcd-0123456789ab'
        title_text = f'Ready | {topic} | {thread}'
        # select-pane -T expands its format once when setting the fixture.
        self.tmux('select-pane','-t','lab','-T',title_text.replace('#','##'))
        self.assertEqual(self.tmux('display-message','-p','-t','lab','#{pane_title}'),title_text)
        fd = self.attach(True)
        self.expect(fd,'dots · codex · Ready · ' + topic)
        with patch.object(drawer,'configured_items',side_effect=AssertionError('unchanged title layout')):
            self.assertEqual(self.poll(), [])
        (home/'config.toml').write_text('[tui]\nterminal_title=["activity","run-state","project-name","thread-id"]\n')
        self.expect(fd,'dots · codex · Ready')
        (home/'config.toml').write_text('[tui]\nterminal_title=["activity","run-state","thread-title","thread-id"]\n')
        self.expect(fd,'dots · codex · Ready · ' + topic)
        pid = (self.folder/'child').read_text()
        start = bars['status'].parse_stat(Path(f'/proc/{pid}/stat').read_bytes())['starttime']
        def publish(kind, path):
            token = f'{pid}:{start}:{kind}:' + path.encode().hex()
            self.tmux('set-option','-p','-t','lab','@dots-drawer-editor',token)
        publish('d','draft.md')
        self.assertEqual(self.poll(), [])
        self.tmux('set-option','-p','-t','lab','@dots-codex-editor',pid+':insert')
        self.expect(fd,'dots · codex · Ready · ' + topic + ' | nvim · draft.md')
        publish('d','/private/path/draft.md')
        self.expect(fd,'dots · codex · Ready · ' + topic + ' | nvim')
        publish('f','/private/path/draft.md')
        self.assertEqual(self.poll(), [])
        publish('d','renamed.md')
        self.expect(fd,'dots · codex · Ready · ' + topic + ' | nvim · renamed.md')
        (self.folder/'done').touch()
        self.expect(fd,'dots · codex · Ready · ' + topic)
        action = f'[ ! ] Action Required | {topic} | {thread[:29]}...'
        self.tmux('select-pane','-t','lab','-T',action.replace('#','##'))
        self.expect(fd,'dots · codex · Approval · ' + topic)
        self.profile.write_text('{"schema":3,"termux":{"settings":{"title":{"thread_title":false}}}}')
        self.expect(fd,'dots · codex · Approval')

if __name__=='__main__':
    unittest.main()
