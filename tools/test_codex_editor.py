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
