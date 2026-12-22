#!/usr/bin/env python3
"""Byte-level checks using synthetic Zsh history only."""
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib/dots'))
from zsh_history.records import analyze

ZSH = shutil.which('zsh') if os.name == 'posix' else None


class HistoryRecords(unittest.TestCase):
    def test_empty_and_blank_records_are_distinct(self):
        empty = analyze(b'')
        self.assertEqual(empty.summary()['entries'], 0)
        self.assertEqual(empty.render(empty.selected), b'')
        result = analyze(b'\n \t\n: 1711111111:0;\n\x01\x03 \x7f\n')
        self.assertEqual([entry.text for entry in result.entries], ['', ' \t', '', '\x01\x03 \x7f'])
        self.assertEqual(result.selected, {1, 2, 3, 4})
        self.assertEqual(result.render(result.selected), b'')

    def test_last_copy_by_file_order_and_whole_multiline_records(self):
        old = b': 1777777777:15;echo fixture-only-marker\n'
        block = b"printf 'start\\\n: 1711111111:0;inside\\\n\\\nend'\n"
        middle = b'echo fixture-only-marker\n'
        latest = b': 1711111111:0;echo fixture-only-marker\n'
        retained = b': 1711111112:101;' + block
        records = [old, block, middle, latest, retained]
        raw = b''.join(records)
        result = analyze(raw)
        self.assertEqual([entry.raw for entry in result.entries], records)
        self.assertEqual(result.entries[1].text, "printf 'start\n: 1711111111:0;inside\n\nend'")
        self.assertEqual(result.selected, {1, 2, 3})
        self.assertEqual(result.render(set()), raw)
        self.assertEqual(result.render({2}), old + middle + latest + retained)
        self.assertEqual(result.render(result.selected), latest + retained)
        self.assertFalse(analyze(latest + retained).selected)
        self.assertEqual(set(result.reasons), result.selected)
        summary = result.summary()
        self.assertEqual([summary[k] for k in ('entries', 'multiline', 'unicode', 'selected', 'remaining')],
                         [5, 2, 0, 3, 2])
        self.assertEqual(summary['reasons'], Counter(result.reasons.values()))
        self.assertNotIn('fixture-only-marker', json.dumps(summary))
        self.assertNotIn('fixture-only-marker', repr(result.entries))
        self.assertNotIn('fixture-only-marker', repr(result))

    def test_render_refuses_indices_outside_the_review(self):
        result = analyze(b'echo old\necho keep\necho old\n')
        for invalid in (0, -1, 2, 3, 4):
            with self.subTest(index=invalid), self.assertRaises(ValueError):
                result.render({1, invalid})

    def test_colon_padding_and_literal_backslashes(self):
        raw = (b'\\: 1711111111:0;literal\n'
               b': 1711111112:0;: 1711111111:0;literal\n'
               b': 1711111113:0;\\: literal\n'
               b'cmd\\ \ncmd\\  \ncmd\\   \ncmd\\\t\n'
               b'left\\\\\nright\n')
        result = analyze(raw, ignore_trailing_whitespace=True)
        self.assertEqual([entry.text for entry in result.entries],
                         [': 1711111111:0;literal', ': 1711111111:0;literal', '\\: literal',
                          'cmd\\', 'cmd\\ ', 'cmd\\  ', 'cmd\\\t', 'left\\\nright'])
        self.assertEqual(result.selected, {1})
        self.assertEqual(result.render(result.selected), raw.partition(b'\n')[2])

    def test_optional_trailing_whitespace_only_compares_safe_single_lines(self):
        distinct = (b' cmd\ncmd x\ncmd  x\nCmd\n'
                    b'cmd\\\nnext\ncmd\\\nnext \ncmd\\\nnext\t\n')
        newest = b': 1711111111:0;cmd \t \n'
        raw = b'cmd\ncmd\t\ncmd   \n' + distinct + newest
        self.assertFalse(analyze(raw).selected)
        result = analyze(raw, ignore_trailing_whitespace=True)
        self.assertEqual(result.selected, {1, 2, 3})
        self.assertEqual(set(result.reasons.values()), {'trailing'})
        self.assertEqual(result.render(result.selected), distinct + newest)

    def test_metafied_utf8_and_no_unicode_normalization(self):
        # These are Zsh's stored bytes for a snowman and a globe.
        stored = b'echo \xe2\x83\xb8\x83\xa3 \xf0\x83\xbf\x83\xac\x83\xad\n'
        ordinary = 'echo café\necho cafe\u0301\n'.encode()
        raw_tokyo = 'echo 東京\n'.encode()
        stored_tokyo = b'echo \xe6\x83\xbd\xb1\xe4\xba\xac\n'
        result = analyze(stored + raw_tokyo + ordinary + stored_tokyo + stored)
        self.assertEqual(result.entries[0].text, 'echo ☃ 🌍')
        self.assertEqual(result.entries[4].text, 'echo 東京')
        self.assertEqual(result.summary()['unicode'], 6)
        self.assertEqual(result.selected, {1, 2})
        self.assertEqual(result.render(result.selected), ordinary + stored_tokyo + stored)

    def test_invisible_escape_and_symbol_candidates(self):
        raw = (b'echo \x1b[31mred\x1b[0m\n'                 # ESC
               b'echo x\xc2\x83\x80y\n'                    # metafied NBSP
               b'echo x\xe2\x80\x83\xaby\n'                # metafied zero-width space
               b'echo x\xe2\x80\xa8y\n'                    # Unicode line separator
               b'!? /\\\t.\n'                              # punctuation
               b'\xe2\x82\xac \xee\x82\xb0\t!\n')          # currency + private-use glyph
        result = analyze(raw)
        self.assertEqual(result.selected, set(range(1, 7)))
        self.assertEqual(result.entries[1].text, 'echo x\u00a0y')
        self.assertEqual(result.entries[2].text, 'echo x\u200by')
        self.assertEqual(result.reasons, {1: 'escape', 2: 'invisible', 3: 'invisible',
                                          4: 'invisible', 5: 'symbol', 6: 'symbol'})
        self.assertEqual(result.render(result.selected), b'')

    def test_ambiguous_text_stays_until_selected_manually(self):
        records = ['echo x\x07y', 'echo x\x7fy', 'echo x\ty', 'echo “quoted”',
                   '^[[31mtext^[[0m', 'cmd --flag=value', '42', 'é', '$(echo example)']
        raw = ''.join(item + '\n' for item in records).encode()
        result = analyze(raw)
        self.assertFalse(result.selected)
        self.assertEqual(result.reasons, {1: 'control', 2: 'control', 4: 'punctuation',
                                          5: 'paste', 8: 'glyph'})
        self.assertEqual(result.render(result.selected), raw)
        kept = records[1:3] + records[4:]
        self.assertEqual(result.render({1, 4}), ''.join(item + '\n' for item in kept).encode())

    def test_invalid_structure_rejected_without_echoing_input(self):
        for damaged in (b'incomplete', b'continued\\\n', b'nul\x00byte\n', b'meta\x83\n',
                        b'meta\x83A\n', b'invalid\xff\n', b': 1711111111:bad;cmd\n'):
            with self.subTest(damaged=damaged):
                with self.assertRaises(ValueError) as caught:
                    analyze(b'echo fixture-only-marker\n' + damaged)
                self.assertNotIn('fixture-only-marker', str(caught.exception))


@unittest.skipUnless(ZSH, 'requires POSIX Zsh')
class ZshInteroperability(unittest.TestCase):
    def test_native_write_clean_and_read(self):
        with tempfile.TemporaryDirectory(prefix='dots-zsh-records-') as directory:
            root = Path(directory)
            env = dict(HOME=directory, ZDOTDIR=directory, TMPDIR=directory, PATH=str(root / 'bin'),
                       XDG_CONFIG_HOME=str(root / 'config'), XDG_DATA_HOME=str(root / 'data'),
                       XDG_CACHE_HOME=str(root / 'cache'), XDG_STATE_HOME=str(root / 'state'),
                       HISTFILE=str(root / 'unused'), LC_ALL='C.UTF-8')

            def shell(script, *args):
                setup = 'setopt errexit; unset HISTFILE; HISTSIZE=100; SAVEHIST=100; '
                # Zsh's history writer needs interactive mode. No startup files,
                # input terminal or external commands are needed by this fixture.
                return subprocess.run([ZSH, '-dfic', setup + script, 'zsh', *args],
                                      cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                      check=True, start_new_session=True, timeout=10).stdout

            commands = ['echo repeated', ': 1711111111:0;literal', 'echo ☃ 🌍', 'printf "a\nb"',
                        'echo x\\', 'echo y\\  ', 'echo x\u00a0y', 'echo repeated', 'echo last']
            for option in ('setopt', 'unsetopt'):
                with self.subTest(option=option):
                    shell(option + ' extended_history; for item in "$@"; do print -rs -- "$item"; done; '
                          'fc -W "$HOME/original"', *commands)
                    raw = (root / 'original').read_bytes()
                    result = analyze(raw)
                    self.assertEqual([entry.text for entry in result.entries], commands)
                    self.assertEqual(result.selected, {1, 7})
                    self.assertEqual(result.render(set()), raw)
                    (root / 'cleaned').write_bytes(result.render(result.selected))
                    # Add a sentinel so $history includes the last loaded event.
                    loaded = shell('fc -R "$HOME/cleaned"; print -rs -- sentinel; '
                                   'for (( i=1; i<HISTCMD; ++i )); do print -rN -- "$history[$i]"; done')
                    expected = commands[1:6] + commands[7:]
                    self.assertEqual(loaded, b''.join(item.encode() + b'\0' for item in expected))


if __name__ == '__main__':
    unittest.main()
