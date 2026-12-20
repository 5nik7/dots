#!/usr/bin/env python3
"""Isolated Ctrl+G mode bridge checks. No plugin initialization or real drafts."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

import test_codex_plan_signals as fixtures
from test_codex_alerts import alerts, fixture_preferences

status = fixtures.status
NVIM = shutil.which('nvim')
SH = shutil.which('sh')
CONFIG = fixtures.ROOT / 'config/nvim'
HELPER = CONFIG / 'lua/util/codex_editor.lua'


class Editor(unittest.TestCase):
    def setUp(self):
        self.view = fixtures.Signals()
        self.view.setUp()
        self.addCleanup(self.view.doCleanups)
        self.home = self.view.home
        if SH and os.name == 'posix':
            (self.home / 'sh').symlink_to(SH)  # The Termux Neovim launcher uses env sh.

    def test_editor_identity_and_foreground_validation(self):
        records = {pid: dict(pid=pid, ppid=pid-1, name=name, state=b'S', group=11, tty=5, foreground=11)
                   for pid, name in ((10, b'zsh'), (11, b'codex'), (12, b'nvim'))}
        panes = status.parse_inventory(b'@9 %2 10 0 0 0 1 0 0 12:normal\n')
        with patch.object(status, 'plan_signals') as probe:
            self.assertEqual(status.render(panes, records, socket='fixture'),
                             '|@9:idle|@9:editing12|@9:editor_normal|')
            probe.assert_not_called()
        for change in ({'state': b'T'}, {'ppid': 10}, {'ppid': 1234}, {'tty': 6}, {'group': 40},
                       {'foreground': 15}, {'name': b'vim'}):
            with self.subTest(change=change):
                changed = dict(records)
                changed[12] = dict(records[12], **change)
                self.assertEqual(status.render(panes, changed), '|@9:idle|')
        for value in (b'12:shell', b'12:normal|@1:finished', b'0:normal', b'12:normal\nPRIVATE'):
            with self.assertRaises(ValueError):
                status.parse_inventory(b'@9 %2 10 0 0 0 1 0 0 ' + value + b'\n')
        # A surviving pane option after a crash or editor exit is inert.
        del records[12]
        self.assertEqual(status.render(panes, records), '|@9:idle|')
        records[11]['name'] = b'node'
        self.assertEqual(status.render(panes, records), '')

    def test_disabled_editor_changes_priority_without_reading_the_draft(self):
        records = {pid: dict(name=b'codex', state=b'S', tty=pid, group=pid, foreground=pid)
                   for pid in (10, 20)}
        records[11] = dict(records[10], name=b'nvim', ppid=10)
        panes = status.parse_inventory(b'@1 %1 10 0 0 0 0 0 0 11:insert\n@1 %2 20 1 0 1 1 0 0 -\n')
        path = self.home / 'state/dots/current/theme/preferences.json'
        path.parent.mkdir(parents=True)
        for enabled, expected in (('true', '|@1:idle|@1:editing11|@1:editor_insert|'),
                                  ('false', '|@1:working|@1:thinking|')):
            path.write_text('{"schema":1,"apps":{"tmux":{"options":{"indicators":{"editor":{"enabled":'
                            + enabled + '}}}}}}')
            with patch.object(status, 'plan_signals', return_value={}) as probe:
                self.assertEqual(status.render(panes, records, socket='fixture'), expected)
                self.assertEqual([p['pane'] for p in probe.call_args.args[2]], ['%2'])

    def test_todo_launch_ownership_and_idle_guards(self):
        socket = self.view.socket
        Path(socket).touch()
        marker = status.topology.todo_marker(socket, '%1', fixtures.THREAD, 11, 123)
        records = {pid: dict(pid=pid, ppid=pid-1, name=name, state=b'S', group=11,
                             starttime=123, tty=5, foreground=11)
                   for pid, name in ((10, b'zsh'), (11, b'python'), (12, b'wrapper'),
                                     (13, b'codex'), (14, b'nvim'))}

        def render(thread=fixtures.THREAD, *, changes=None, saved=None, editor='-', pane='%1'):
            raw = f'@1 {pane} 10 0 0 0 1 0 0 {editor} {marker} 0 {thread}\n'.encode()
            data = {pid: dict(row, **(changes or {}).get(pid, {})) for pid, row in records.items()}
            with patch.object(status, 'plan_signals', return_value={}):
                return status.render(status.parse_inventory(raw), data, socket=socket,
                                     overview={('@1', pane): saved} if saved else None)

        self.assertEqual(render(), '|@1:idle|@1:todo|@1:todo_idle|')
        for change in ({11: dict(starttime=124)}, {11: dict(state=b'T')}, {11: dict(tty=7)},
                       {11: dict(ppid=1)}, {12: dict(ppid=10)}, {13: dict(foreground=4)}):
            self.assertEqual(render(changes=change), '|@1:idle|', change)
        self.assertEqual(render(pane='%2'), '|@1:idle|')
        self.assertEqual(render('-'), '|@1:idle|')
        self.assertEqual(render(fixtures.THREAD[:-1] + '2'), '|@1:idle|')
        clipped = fixtures.THREAD[:29] + '...'
        self.assertEqual(render(clipped), '|@1:idle|')
        self.assertEqual(render(clipped, saved=dict(todo=True, thread=fixtures.THREAD)), render())
        for saved in (dict(subagents=2), dict(question=True), dict(attention=True, alert_type='finished')):
            self.assertNotIn('todo_idle', render(saved=saved))
        self.assertNotIn('todo_idle', render(editor='14:visual'))
        with patch.object(status, 'indicator_enabled', return_value=False):
            self.assertEqual(render(editor='14:visual'), '|@1:idle|@1:todo|')
        Path(socket).rename(self.home / 'replaced')
        Path(socket).touch()
        self.assertEqual(render(), '|@1:idle|')

    @unittest.skipUnless(sys.platform in ('android', 'linux'), 'requires Linux process names')
    def test_private_todo_launch_and_worker_observations(self):
        self.view.server()
        script = self.home / 'launch.py'
        script.write_text('''import os, sys, subprocess, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from todo_plan import pane_marker
home = Path.home()
with pane_marker(sys.argv[2], sys.argv[3] or None):
    child = subprocess.Popen([sys.executable, '-B', '-c',
        'import ctypes, time; ctypes.CDLL(None).prctl(15,b"codex",0,0,0);time.sleep(30)'])
    (home / "client").write_text(str(child.pid))
    while not (home / "exit").exists(): time.sleep(.02)
    child.terminate()
    child.wait()
(home / "closed").touch()
time.sleep(10)
''')
        label = '󰄬 #{pane_id}, ü;'
        pane, window, pid = self.view.tmux(
            'new-window', '-d', '-P', '-F', '#{pane_id} #{window_id} #{pane_pid}',
            '-n', label.replace('#', '##')[:-1] + r'\;', sys.executable, '-B', str(script),
            str(fixtures.ROOT / 'lib/dots'), fixtures.THREAD, label[:-1] + r'\;').split()
        deadline = time.monotonic() + 6
        while True:
            self.assertLess(time.monotonic(), deadline, 'private Todo client did not start')
            client = self.home / 'client'
            if client.exists() and client.stat().st_size:
                child = int(client.read_text())
                records = {p: status.parse_stat(Path(f'/proc/{p}/stat').read_bytes()) for p in (int(pid), child)}
                if records[child]['name'] == b'codex':
                    break
            time.sleep(.02)
        self.view.tmux('select-pane', '-t', pane, '-T', 'PRIVATE | Ready | ' + fixtures.THREAD)

        def tokens():
            raw = self.view.tmux('display-message', '-p', '-t', pane, status.VIEW_INVENTORY)
            self.assertNotIn('PRIVATE', raw)
            self.assertNotIn('ü', raw)
            with patch.object(status, 'plan_signals', return_value={}):
                return status.render(status.parse_inventory(raw.encode()), records, socket=self.view.socket)

        self.assertEqual(tokens(), f'|{window}:idle|{window}:todo|{window}:todo_label|{window}:todo_idle|')
        self.view.tmux('rename-window', '-t', window, 'PRIVATE rename')
        self.assertNotIn('todo_label', tokens())
        self.assertIn('todo_idle', tokens())
        with patch.object(alerts.status, 'processes', return_value=records), \
                patch.object(alerts, 'preferences', return_value=fixture_preferences()):
            observed = alerts.snapshot(self.view.socket)
        self.assertTrue(observed[0]['todo'])

        def snapshot(socket, deadline, topology):
            topology['clients'] = []
            return observed

        with patch.object(alerts, 'snapshot', side_effect=snapshot), \
                patch.object(alerts, 'termux_tabs', return_value=[]), patch.object(alerts, 'refresh') as refresh, \
                patch.object(alerts, 'notify_device') as send, patch.object(alerts.status, 'plan_enabled', return_value=False):
            for mode in ('normal', 'visual', 'replace', 'command', 'insert', 'terminal'):
                observed[0]['editor'] = mode
                alerts.tick(self.view.socket, fixture_preferences())
                saved = status.topology.load()[0]['panes'][0]
                self.assertTrue(saved['todo'])
                self.assertEqual(status.topology.marker_fields(saved)['editor'], mode)
                self.assertNotIn('todo_marker', saved)
                self.assertFalse(status.topology.todo_idle(saved))
                self.assertEqual(refresh.call_args.args[0], [self.view.socket] if mode == 'normal' else [])
            with patch.object(alerts.status, 'indicator_enabled', return_value=False):
                alerts.tick(self.view.socket, fixture_preferences())
                self.assertNotIn('editor', status.topology.load()[0]['panes'][0])
            send.assert_not_called()
        self.view.tmux('select-pane', '-t', pane, '-T', 'PRIVATE | Ready | ' + fixtures.THREAD[:-1] + '2')
        self.assertNotIn('todo', tokens())
        (self.home / 'exit').touch()
        deadline = time.monotonic() + 3
        while not (self.home / 'closed').exists():
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.02)
        for key in ('@dots-codex-todo', '@dots-codex-todo-label'):
            self.assertEqual(self.view.tmux('display-message', '-p', '-t', pane, '#{' + key + '}'), '')

    @unittest.skipUnless(NVIM and HELPER.is_file(), 'requires Neovim and its optional Dots configuration')
    def test_mode_groups(self):
        source = self.home / 'modes.lua'
        source.write_text(r'''
local mode = dofile(vim.env.TEST_HELPER).mode
for group, codes in pairs({
  normal = { "n", "no", "nov", "noV", "no\22", "niI", "niR", "niV", "nt", "ntT", "!", "other" },
  insert = { "i", "ic", "ix" },
  visual = { "v", "vs", "V", "Vs", "\22", "\22s", "s", "S", "\19" },
  replace = { "R", "Rc", "Rx", "Rv", "Rvc", "Rvx", "r" },
  command = { "c", "cv", "ce", "rm", "r?" },
  terminal = { "t" },
}) do
  for _, code in ipairs(codes) do assert(mode(code) == group, code) end
end
''')
        result = subprocess.run([NVIM, '--headless', '-u', 'NONE', '-i', 'NONE', '-n', '-l', str(source)],
                                cwd=self.home, env=dict(os.environ, TEST_HELPER=str(HELPER)),
                                capture_output=True, timeout=6)
        self.assertEqual(result.returncode, 0, result.stderr.decode())

    def launch(self, parent, directory):
        script = self.home / 'fake-client.py'
        script.write_text('''import ctypes, os, pathlib, subprocess, sys, time
assert ctypes.CDLL(None).prctl(15, sys.argv[1].encode(), 0, 0, 0) == 0
subprocess.run(sys.argv[2:], check=True)
pathlib.Path(os.environ['TEST_READY']).with_name(str(os.getpid())).touch()
time.sleep(20)
''')
        directory.mkdir(parents=True, exist_ok=True)
        draft = directory / '.tmp-test.md'
        # Empty path only. Use a private minimal init and never start LazyVim.
        init = self.home / 'init.lua'
        init.write_text('vim.opt.runtimepath:prepend(vim.env.TEST_CONFIG)\nrequire("config.autocmds")\n')
        pane, window, pid = self.view.tmux('new-window', '-d', '-P', '-F', '#{pane_id} #{window_id} #{pane_pid}',
                                          sys.executable, '-B', str(script), parent,
                                          NVIM, '-u', str(init), '-i', 'NONE', '-n', '--noplugin',
                                          '-c', 'lua vim.fn.writefile({"ok"}, vim.env.TEST_READY)', str(draft)).split()
        ready = self.home / 'ready'
        end = time.monotonic() + 4
        while not ready.exists():
            self.assertLess(time.monotonic(), end, 'private Neovim did not initialize')
            time.sleep(.03)
        ready.unlink()
        return pane, window, int(pid)

    def signal(self, pane, expect):
        end = time.monotonic() + 2
        while True:
            marker = self.view.tmux('display-message', '-p', '-t', pane, '#{@dots-codex-editor}')
            if marker == expect or (expect.startswith(':') and marker.endswith(expect)):
                return marker
            self.assertLess(time.monotonic(), end, (expect, marker))
            time.sleep(.03)

    @unittest.skipUnless(NVIM and HELPER.is_file() and sys.platform in ('android', 'linux'),
                         'requires Dots Neovim and Linux process names')
    def test_private_draft_and_unrelated_editors(self):
        os.environ.update(TEST_CONFIG=str(CONFIG), TEST_READY=str(self.home / 'ready'))
        self.view.server()
        directory = Path(os.environ['CODEX_HOME']) / 'editor'
        pane, window, pid = self.launch('codex', directory)
        marker = self.signal(pane, ':normal')
        child = int(marker.split(':')[0])
        def revision():
            return self.view.tmux('show-options', '-gqv', '@dots-status-revision')
        entered = revision()
        self.assertTrue(entered.isdecimal())
        # Inspect only these two processes started by this private fixture.
        records = {p: status.parse_stat(Path(f'/proc/{p}/stat').read_bytes()) for p in (pid, child)}
        self.assertEqual(records[child]['ppid'], pid)
        self.assertEqual(records[child]['name'], b'nvim')

        def check(mode):
            self.signal(pane, f'{child}:{mode}')
            self.assertEqual(revision(), entered)
            rows = status.inventory(self.view.socket, time.monotonic() + 1, status.VIEW_INVENTORY)
            rendered = status.render(rows, records)
            self.assertEqual(rendered, f'|{window}:idle|{window}:editing{child}|{window}:editor_{mode}|')

        check('normal')
        self.assertEqual(self.view.tmux('display-message', '-p', '-t', pane, '#{window_active}'), '0')
        self.view.tmux('send-keys', '-t', pane, 'i')
        check('insert')
        self.view.tmux('select-window', '-t', window)
        for key, mode in (('v', 'visual'), ('R', 'replace'), (':', 'command')):
            self.view.tmux('send-keys', '-t', pane, 'Escape', key)
            check(mode)
        self.view.tmux('send-keys', '-t', pane, 'Escape', ':qa!', 'Enter')
        self.signal(pane, '')
        self.assertNotEqual(revision(), entered)
        pane, _, owner = self.launch('codex', directory)
        self.signal(pane, ':normal')
        self.view.tmux('set-option', '-p', '-t', pane, '@dots-codex-editor', '1:terminal')
        self.view.tmux('send-keys', '-t', pane, 'Z', 'Q')
        end = time.monotonic() + 3
        while not (self.home / str(owner)).exists():
            self.assertLess(time.monotonic(), end)
            time.sleep(.02)
        # Exit cleanup must leave a replacement editor's signal alone.
        self.signal(pane, '1:terminal')
        for name, folder in (('ordinary', directory), ('codex', self.home / 'other/editor')):
            other, _, _ = self.launch(name, folder)
            self.signal(other, '')
        # Reduce an invalid pane option inside tmux rather than returning its value.
        self.view.tmux('set-option', '-p', '-t', pane, '@dots-codex-editor', '123:normal|PRIVATE')
        raw = self.view.tmux('display-message', '-p', '-t', pane, status.VIEW_INVENTORY)
        self.assertTrue(raw.endswith(' -'), raw)


if __name__ == '__main__':
    unittest.main()
