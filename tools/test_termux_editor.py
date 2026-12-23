"""Private Neovim UIs, real tmux panes and a simulated Termux app PTY."""
import os
from pathlib import Path
import re
import select
import shutil
import signal
import sys
import time
import unittest

import test_codex_editor as fixtures

ROOT = Path(__file__).resolve().parents[1]
NVIM = fixtures.NVIM
HELPER = fixtures.CONFIG/'lua/util/termux_editor.lua'


@unittest.skipUnless(NVIM and HELPER.is_file() and Path('/proc/self/stat').exists(),
                     'needs the optional Neovim configuration and local PTYs')
class TermuxEditor(unittest.TestCase):
    launch = fixtures.Editor.launch
    mode = fixtures.Editor.signal

    def setUp(self):
        fixtures.Editor.setUp(self)
        os.environ.update(TEST_CONFIG=str(fixtures.CONFIG), TEST_READY=str(self.home/'ready'),
                          TERMUX_APP__PID=str(os.getpid()), TERMUX_VERSION='fixture')

    def marker(self, pane, expected):
        end = time.monotonic()+4
        while True:
            current = self.view.tmux('display-message','-p','-t',pane,'#{@dots-drawer-editor}')
            if current == expected or (expected.startswith(':') and current.endswith(expected)):
                return current
            self.assertLess(time.monotonic(),end,(expected,current))
            time.sleep(.04)

    def test_draft_uses_verified_tui_owner_and_only_basename(self):
        self.view.server()
        draft = Path(os.environ['CODEX_HOME'])/'editor'
        pane, _, _ = self.launch('codex',draft)
        pid = self.mode(pane,':normal').split(':')[0]
        start = fixtures.status.parse_stat(Path(f'/proc/{pid}/stat').read_bytes())['starttime']
        self.marker(pane,f'{pid}:{start}:d:' + b'.tmp-test.md'.hex())
        self.view.tmux('send-keys','-t',pane,'i','PRIVATE')
        self.mode(pane,f'{pid}:insert')
        self.marker(pane,f'{pid}:{start}:d:' + b'.tmp-test.md'.hex())
        self.view.tmux('send-keys','-t',pane,'Escape',':qa!','Enter')
        self.marker(pane,'')
        self.mode(pane,'')

    def test_buffer_changes_and_guarded_exit(self):
        self.view.server()
        directory = self.home/'editor space ü'
        pane, _, parent = self.launch('ordinary',directory)
        path = directory/'.tmp-test.md'
        marker = self.marker(pane,':f:'+str(path).encode().hex())
        pid, start, *_ = marker.split(':')
        process = fixtures.status.parse_stat(Path(f'/proc/{pid}/stat').read_bytes())
        self.assertEqual((process['ppid'],str(process['starttime'])),(parent,start))
        self.mode(pane,'')
        self.view.tmux('select-pane','-t',pane,'-T','inner')
        def edit(*commands):
            for command in commands:
                self.view.tmux('send-keys','-t',pane,':'+command,'Enter')
        edit('enew')
        self.marker(pane,f'{pid}:{start}:f:')
        edit('edit next.md','file renamed.md')
        self.marker(pane,f'{pid}:{start}:f:'+str(self.home/'renamed.md').encode().hex())
        edit('setlocal buftype=nofile')
        self.marker(pane,f'{pid}:{start}:f:')
        self.assertEqual(self.view.tmux('display-message','-p','-t',pane,'#{pane_title}'),'inner')
        replacement = f'{pid}:1:f:'
        self.view.tmux('set-option','-p','-t',pane,'@dots-drawer-editor',replacement)
        edit('qa!')
        stop = time.monotonic()+4
        while not (self.home/str(parent)).exists():
            self.assertLess(time.monotonic(),stop)
            time.sleep(.03)
        self.marker(pane,replacement)

    def plain(self, *, disabled=False, ssh=False):
        import pty
        shell = self.view.tools['bash']
        if not shell:
            self.skipTest('needs Bash')
        repo = self.home/'fixture checkout'
        shutil.copytree(ROOT/'lib/dots',repo/'lib/dots',ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(ROOT/'default',repo/'default')
        profile = repo/'profiles/termux'
        profile.mkdir(parents=True)
        (profile/'profile.json').write_text('{"schema":1,"id":"termux"}')
        if disabled:
            (profile/'config.json').write_text('{"schema":3,"termux":{"settings":{"title":{"enabled":false}}}}')
        (self.home/'python3').symlink_to(sys.executable)
        (self.home/'dots/.git').mkdir(parents=True)
        (self.home/'dots/docs').mkdir()
        init = self.home/'init.lua'
        init.write_text('vim.opt.runtimepath:prepend(vim.env.TEST_CONFIG)\nrequire("config.autocmds")\n')
        env = dict(os.environ, DOTS=str(repo), SHELL=shell, PREFIX=str(self.home/'prefix/usr'))
        if ssh:
            env['SSH_TTY']='/dev/pts/1'
        pid, fd = pty.fork()
        if not pid:
            os.chdir(self.home)
            os.execve(shell,[shell,'--norc','-c','"$@"; exit $?','shell',NVIM,'-n','-i','NONE',
                             '--noplugin','-u',str(init),'-c','lua vim.fn.writefile({"ok"}, vim.env.TEST_READY)'],env)
        def finish():
            os.close(fd)
            if not os.waitpid(pid,os.WNOHANG)[0]:
                os.kill(pid,signal.SIGHUP)
                os.waitpid(pid,0)
        self.addCleanup(finish)
        return fd

    def expect(self, fd, title, command=''):
        if command:
            os.write(fd,(':'+command+'\r').encode())
        end, output = time.monotonic()+8, b''
        while time.monotonic()<end:
            if select.select([fd],[],[],.1)[0]:
                try:
                    data = os.read(fd,65536)
                except OSError:
                    break
                if not data:
                    break
                output += data
                if title and title.encode() in re.findall(rb'\033\][02];([^\a\033]*)',output):
                    return
            if not title and (self.home/'ready').exists() and time.monotonic()>end-5:
                self.assertNotRegex(output,rb'\033\][02];')
                return
        self.fail((title,output[-600:]))

    def test_plain_titles_switch_and_restore(self):
        fd = self.plain()
        self.expect(fd,'~ · nvim')
        self.expect(fd,'dots · nvim · docs/test.md','edit dots/docs/test.md')
        self.expect(fd,'nvim · ~/%{2+2}.md',"""lua vim.cmd.edit(vim.fn.fnameescape("%{2+2}.md"))""")
        self.expect(fd,'~ · Bash','qa!')

    def test_plain_ssh_exclusion(self):
        self.expect(self.plain(ssh=True),None)

    def test_plain_disabled(self):
        self.expect(self.plain(disabled=True),None)

    def test_plain_foreign_session(self):
        os.environ['TERMUX_APP__PID'] = '1'
        self.expect(self.plain(),None)


if __name__ == '__main__':
    unittest.main()
