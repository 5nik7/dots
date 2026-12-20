"""Actual fzf in a pseudo-terminal, with fake metadata and no transactions."""
import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from unittest.mock import patch

from test_pkgs import Isolated
from pkgs_lib import fzf, ui
from pkgs_lib.common import Package, which
from pkgs_lib.backends import Backend

REAL_FZF = which('fzf')


@unittest.skipUnless(REAL_FZF, 'real fzf unavailable')
class RealPicker(Isolated):
    def exercise(self, keys, slow=False, options_file=False, toggles=False, width=140, command='search',
                 installed_only=False, reveal_all_installed=False, completion=False,
                 inherited_hidden=False, open_preview=False, query='', candidates=None):
        fakebin = self.home/'bin';fakebin.mkdir(exist_ok=True)
        meta = fakebin/'apt-cache'
        pidfile = self.home/'metadata.pid'
        meta.write_text('#!'+sys.executable+'\nimport os,time\n'
                        'from pathlib import Path\n'
                        f'Path({str(pidfile)!r}).write_text(str(os.getpid()))\n'
                        + ('time.sleep(30)\n' if slow else '')
                        + 'print("Package: alpha\\nDescription: fixture metadata\\nHomepage: https://example.org")\n')
        meta.chmod(0o755)
        hook=self.home/'bad-startup';hook.write_text('sleep 30\n')
        opts='--color=fg:7 --layout=reverse --expect=enter --preview-window=right:50%:border-left'
        if inherited_hidden:
            opts += ':hidden'
        optsfile=self.home/'fzf-options';optsfile.write_text(opts)
        started=time.monotonic();pid,fd=pty.fork()
        if pid==0:
            try:
                fcntl.ioctl(1,termios.TIOCSWINSZ,struct.pack('HHHH',40,width,0,0))
                os.environ['PATH']=str(fakebin)+':'+os.environ['PATH']
                os.environ['TERM']='xterm-256color'
                os.environ['BASH_ENV']=str(hook)
                os.environ['FZF_DEFAULT_OPTS']=opts if not options_file else ''
                os.environ['FZF_DEFAULT_OPTS_FILE']=str(optsfile) if options_file else ''
                tempfile.tempdir=str(self.home)
                self.cfg['external_detection']=False
                original=ui.which
                with patch('pkgs_lib.ui.which',side_effect=lambda name:REAL_FZF if name=='fzf' else original(name)):
                    rows = [Package('alpha', description='needle-marker',
                                    installed=command == 'uninstall' or installed_only or reveal_all_installed),
                            Package('beta', description='test tool', installed=True)]
                    if command == 'install' and not reveal_all_installed:
                        rows.reverse()
                    selected = ui.pick(candidates or rows, Backend('apt'), self.cfg, query, command=command,
                                       installed_only=installed_only, completion=completion)
                print('PICK_RESULT='+json.dumps([p.name for p in selected]),flush=True)
                os._exit(0)
            except BaseException as e:
                print('PICK_ERROR='+repr(e),flush=True);os._exit(1)
        data=b'';sent=False;cancelled=None;status=None;ready=None;toggled=False;toggle_time=0
        before_reveal = before_open = None
        try:
            while time.monotonic()-started<10:
                if select.select([fd],[],[],.05)[0]:
                    try: chunk = os.read(fd,65536)
                    except OSError: break
                    data += chunk
                    if b'\x1b[6n' in chunk:
                        os.write(fd, b'\x1b[1;1R')
                if reveal_all_installed and not toggled and b'Alt-I show/hide installed' in data:
                    before_reveal = data
                    os.write(fd, b'\x1bi')
                    toggled = True
                if ready is None and b'needle-marker' in data:
                    ready = time.monotonic() - started
                    if open_preview:
                        before_open = data
                        os.write(fd, b'\x18')  # Ctrl-X
                if not sent and ready is not None and pidfile.exists() and (slow or b'fixture metadata' in data):
                    if toggles and not toggled:
                        os.write(fd,b'\x18\x1bi');toggled=True;toggle_time=time.monotonic()
                    elif not toggles or (list(self.home.glob('pkgs-*/hidden')) and time.monotonic()-toggle_time>.2):
                        os.write(fd,keys);sent=True;cancelled=time.monotonic()
                ended,st=os.waitpid(pid,os.WNOHANG)
                if ended:status=st;break
            if status is None:
                ended,st=os.waitpid(pid,os.WNOHANG)
                if ended:status=st
                else:
                    os.kill(pid,signal.SIGKILL);status=os.waitpid(pid,0)[1]
        finally:
            os.close(fd)
        self.assertEqual(os.waitstatus_to_exitcode(status),0,data[-1500:].decode(errors='replace'))
        if reveal_all_installed:
            self.assertIsNotNone(before_reveal)
            self.assertNotIn(b'needle-marker', before_reveal)
            self.assertNotIn(b'test tool', before_reveal)
        self.assertIsNotNone(ready)
        if open_preview:
            for corner in '┌╭':
                self.assertNotIn(corner.encode(), before_open)
            self.assertNotIn(b'fixture metadata', before_open)
        self.assertTrue(sent, data[-1500:].decode(errors='replace'))
        self.assertLess(time.monotonic()-cancelled,2)
        self.assertFalse(list(self.home.glob('pkgs-*')))
        if pidfile.exists():
            child=int(pidfile.read_text())
            stat=Path('/proc')/str(child)/'stat'
            limit=time.monotonic()+1
            while stat.exists() and stat.read_text().split()[2]!='Z' and time.monotonic()<limit:
                time.sleep(.02)
            self.assertTrue(not stat.exists() or stat.read_text().split()[2]=='Z','metadata child survived picker exit')
        return data

    def assert_preview_corners(self, data, corners='┌┐└┘'):
        for corner in corners:
            self.assertTrue(corner.encode() in data, f'missing preview corner {corner}')

    def test_selection_real_protocol_and_preview(self):
        data=self.exercise(b'\t\t\r')
        self.assertIn(b'PICK_RESULT=["alpha", "beta"]',data)

    def test_package_names_beat_short_descriptions(self):
        for command, query, keys in (('install', '', b'git\r'), ('uninstall', 'git', b'\r')):
            with self.subTest(command=command):
                installed = command == 'uninstall'
                rows = [Package('a', description='git', installed=installed),
                        Package('git-lfs', description='large files', installed=installed),
                        Package('git', description='needle-marker distributed version control', installed=installed)]
                data = self.exercise(keys, command=command, query=query, candidates=rows)
                self.assertIn(b'PICK_RESULT=["git"]', data)

    def test_name_substring_and_description_fallback(self):
        if fzf._version_pair(fzf.details(REAL_FZF)['version']) < (0, 60):
            self.skipTest('requires fzf field templates')
        rows = [Package('a', description='git needle-marker'), Package('libgit2')]
        data = self.exercise(b'\r', command='install', completion=True, query='git', candidates=rows)
        self.assertIn(b'PICK_RESULT=["libgit2"]', data)
        self.cfg['color'] = 'never'
        data = self.exercise(b'git\r', candidates=rows)
        self.assertIn(b'PICK_RESULT=["libgit2"]', data)
        data = self.exercise(b'\t\x15needle\t\r', query='git', candidates=rows)
        self.assertIn(b'PICK_RESULT=["libgit2", "a"]', data)

    def test_rows_at_terminal_widths(self):
        for width in (40, 80, 120):
            for command, expected in (('search', 'beta · [i] · test tool'), ('uninstall', 'beta · test tool')):
                with self.subTest(width=width, command=command):
                    data = self.exercise(b'\r', width=width, command=command)
                    self.assert_preview_corners(data)
                    plain = re.sub(rb'\x1b\[[0-9;]*m', b'', data)
                    self.assertIn(expected.encode(), plain.replace(fzf.NAME_END.encode(), b''))
                    self.assertIn(b'PICK_RESULT=["alpha"]', data)

    def test_install_opens_preview_despite_inherited_hidden(self):
        for width in (40, 80, 120):
            with self.subTest(width=width):
                data = self.exercise(b'\r', width=width, command='install', inherited_hidden=True)
                self.assert_preview_corners(data)
                self.assertIn(b'PICK_RESULT=["alpha"]', data)
                self.assertNotIn(b'test tool', data)
        data = self.exercise(b'\r', command='install', completion=True, options_file=True, inherited_hidden=True)
        self.assert_preview_corners(data)
        self.assertIn(b'Enter insert names', data)
        self.assertIn(b'PICK_RESULT=["alpha"]', data)

    def test_ctrl_x_opens_initially_hidden_previews(self):
        for command in ('search', 'uninstall'):
            with self.subTest(command=command):
                data = self.exercise(b'\r', command=command, inherited_hidden=True, open_preview=True)
                self.assert_preview_corners(data)
                self.assertIn(b'PICK_RESULT=["alpha"]', data)
        self.cfg['preview'] = 'bottom:hidden:55%:wrap:border-rounded'
        data = self.exercise(b'\r', command='install', open_preview=True)
        self.assert_preview_corners(data, '╭╮╰╯')
        self.assertIn(b'PICK_RESULT=["alpha"]', data)

    def test_install_reveals_all_installed(self):
        revealed = self.exercise(b'\r', width=40, command='install', reveal_all_installed=True)
        self.assertIn(b'PICK_RESULT=["alpha"]', revealed)
        explicit = self.exercise(b'\r', command='install', installed_only=True, inherited_hidden=True)
        self.assertIn(b'PICK_RESULT=["beta"]', explicit)

    def test_escape_with_options_file(self):
        self.assertIn(b'PICK_RESULT=[]',self.exercise(b'\x1b',options_file=True))

    def test_ctrl_c_during_slow_preview(self):
        self.assertIn(b'PICK_RESULT=[]',self.exercise(b'\x03',slow=True))

    def test_installed_and_preview_toggles(self):
        self.assertIn(b'PICK_RESULT=["alpha"]',self.exercise(b'\t\r',toggles=True))
