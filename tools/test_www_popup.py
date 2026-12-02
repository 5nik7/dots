#!/usr/bin/env python3
"""Drive the bookmarks picker in two private tmux clients with an inert opener."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
import time
import unittest

from test_menus import NativeMenuFixture
from menu_tmux import TmuxContext, request_file


class BookmarkPopup(NativeMenuFixture):
    def test_inline_edit_cancel_keeps_bookmark_and_skips_receipt(self):
        checkout = Path(self.env['DOTS'])
        checkout.mkdir()
        catalog = checkout / 'bookmarks.json'
        original = {'name': 'Almanac', 'url': 'https://inline.example.org/docs', 'icon': '★'}
        before = json.dumps({'schema': 1, 'bookmarks': [original]}).encode()
        catalog.write_bytes(before)
        result = self.home / 'result'
        worker = """import sys
from pathlib import Path
from www_cli import main
Path(sys.argv[1]).write_text(str(main(['bookmarks', 'edit', '--inline'])))
"""
        pane = self.control('new-window', '-P', '-F', '#{pane_id}', '-t', 'fixture',
                            sys.executable, '-B', '-c', worker, str(result)).strip()
        self.receive(self.first[1], b'Almanac')
        self.control('send-keys', '-t', pane, 'Enter')
        self.receive(self.first[1], b'HTTPS')
        pane_text = self.control('capture-pane', '-p', '-t', pane)
        self.assertIn('Bookmark URL', pane_text)
        self.assertIn(original['url'], pane_text)
        self.control('send-keys', '-t', pane, 'C-c')
        deadline = time.monotonic() + 5
        while not result.exists() and time.monotonic() < deadline:
            time.sleep(.05)
        self.assertEqual(result.read_text(), '130')
        self.assertEqual(catalog.read_bytes(), before)
        self.assertFalse((self.home/'state/dots/backups').exists())

    def test_inline_uses_the_invoking_terminal_inside_tmux(self):
        checkout = Path(self.env['DOTS'])
        checkout.mkdir()
        url = 'https://inline.example.org/docs'
        (checkout / 'bookmarks.json').write_text(json.dumps({
            'schema': 1, 'bookmarks': [{'name': 'Almanac', 'url': url, 'icon': '★'}],
        }), encoding='utf-8')
        receipt = self.home / 'opened'
        worker = """import sys
from pathlib import Path
from www_bookmarks import main
from www_cli import normalize_url
def record(url):
    Path(sys.argv[1]).write_text(url, encoding='utf-8')
    return 0
raise SystemExit(main(['--inline'], open_url=record, normalize_url=normalize_url))
"""
        self.control('set-environment', '-t', 'fixture', 'DOTS_ICONS', 'always')
        pane = self.control('new-window', '-P', '-F', '#{pane_id}', '-t', 'fixture',
                            sys.executable, '-B', '-c', worker, str(receipt)).strip()
        self.receive(self.first[1], b'Almanac')
        row, = (line for line in self.control('capture-pane', '-p', '-t', pane).splitlines()
                if 'Almanac' in line)
        self.assertIn('★', row)
        self.assertNotIn('󰖟', row)
        self.assertFalse(receipt.exists())
        self.control('send-keys', '-t', pane, 'Enter')
        deadline = time.monotonic() + 5
        while not receipt.exists() and time.monotonic() < deadline:
            time.sleep(.05)
        self.assertEqual(receipt.read_text(encoding='utf-8'), url)

    def test_select_and_cancel_on_invoking_client(self):
        checkout = Path(self.env['DOTS'])
        checkout.mkdir()
        url = 'https://example.org/nimbus?ref=GiThUb&y=2'
        (checkout / 'bookmarks.json').write_text(json.dumps({
            'schema': 1, 'bookmarks': [
                {'name': 'Orchid', 'url': 'https://example.org/orchid'},
                {'name': 'Cloud', 'url': url},
            ],
        }), encoding='utf-8')
        context = TmuxContext.capture(client=self.first[2])
        worker = """from www_bookmarks import main
from www_cli import normalize_url
def record(url):
    print(url)
    return 0
raise SystemExit(main(['--popup'], open_url=record, normalize_url=normalize_url))
"""
        with request_file(dict(schema=1, context=asdict(context))) as request:
            for width in (40, 80, 120):
                with self.subTest(width=width):
                    self.fcntl.ioctl(self.first[1], self.termios.TIOCSWINSZ,
                                     self.struct.pack('HHHH', 24, width, 0, 0))
                    deadline = time.monotonic() + 3
                    while context.verify() != (width, 24) and time.monotonic() < deadline:
                        time.sleep(.05)
                    self.assertEqual(context.verify(), (width, 24))
                    for select in (True, False):
                        self.drain(self.first[1])
                        self.drain(self.second[1])
                        policy = 'always' if select else 'never'
                        process = self.worker(worker, DOTS_MENU_CONTEXT=str(request), DOTS_ICONS=policy)
                        self.receive(self.first[1], b'Orchid')
                        self.control('refresh-client', '-t', self.first[2])
                        frame = self.receive(self.first[1], b'Orchid')
                        for glyph in ('󰊤', '󰖟'):
                            self.assertEqual(glyph.encode() in frame, select, (width, policy, glyph))
                        self.assertNotIn(b'Orchid', self.drain(self.second[1]))
                        if select:
                            os.write(self.first[1], b'nimbus')
                            self.receive(self.first[1], b'nimbus')
                        os.write(self.first[1], b'\r' if select else b'\x1b')
                        output, error = process.communicate(timeout=15)
                        self.assertEqual(process.returncode, 0 if select else 130, error)
                        self.assertEqual(output.strip(), url if select else '')


if __name__ == '__main__':
    unittest.main()
