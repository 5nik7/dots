"""Synthetic Codex terminal titles, without a live Codex client or tmux server."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib/dots'))
from codex_title import DEFAULT_ITEMS, RECOMMENDED_ITEMS, TITLE_ITEMS, configured_items, parse_title, thread_label

THREAD = '11111111-2222-4333-a444-555555555555'
CLIPPED = THREAD[:29] + '...'


class Titles(unittest.TestCase):
    def test_native_layout_and_activity_separators(self):
        self.assertEqual(parse_title('project', DEFAULT_ITEMS), {'project-name': 'project'})
        self.assertEqual(parse_title('⠹ project', ('spinner', 'project')),
                         {'activity': '⠹', 'project-name': 'project'})
        self.assertEqual(parse_title('codex ⠹ my project | Working | ' + CLIPPED,
                                     ('app-name', 'activity', 'project-name', 'status', 'thread-id')),
                         {'app-name': 'codex', 'activity': '⠹', 'project-name': 'my project',
                          'run-state': 'Working', 'thread-id': CLIPPED})
        self.assertEqual(parse_title('Ready | ' + THREAD, ('run-state', 'thread-id'))['thread-id'], THREAD)

    def test_active_and_idle_omissions(self):
        title = ('⠋ GPT-6.3-Astra | high | Working | Tasks 1/3 | 5h 69% left | weekly 52% left | '
                 '20.1K used | 17.5K in | 2.63K out | Context 97% left | Context 3% used | '
                 'Fixture test | ' + CLIPPED)
        data = parse_title(title, RECOMMENDED_ITEMS)
        self.assertEqual(list(data), list(RECOMMENDED_ITEMS))
        self.assertEqual(list(data.values()), ['⠋', 'GPT-6.3-Astra', 'high', 'Working', '1/3', '69%',
                                               '52%', '20.1K', '17.5K', '2.63K', '97%', '3%', 'Fixture test', CLIPPED])
        raw = parse_title(title, RECOMMENDED_ITEMS, raw=True)
        self.assertEqual(raw['context-used'], 'Context 3% used')
        self.assertEqual(raw['used-tokens'], '20.1K used')
        self.assertEqual(raw['task-progress'], 'Tasks 1/3')
        idle = 'GPT-6.3-Astra | default | Ready | 0 in | 0 out | ' + CLIPPED
        self.assertEqual(parse_title(idle, RECOMMENDED_ITEMS),
                         {'model': 'GPT-6.3-Astra', 'reasoning': 'default', 'run-state': 'Ready',
                          'total-input-tokens': '0', 'total-output-tokens': '0', 'thread-id': CLIPPED})

    def test_action_activity_can_replace_run_state(self):
        tail = ('GPT-6.3-Astra | high | weekly 53% left | 2.2M used | 2.1M in | 1.1K out | '
                'Context 38% left | Context 62% used | Fixture test | ' + CLIPPED)
        for activity in ('[ ! ] Action Required', '[ . ] Action Required'):
            text = activity + ' | ' + tail
            fields = parse_title(text, RECOMMENDED_ITEMS)
            self.assertEqual(fields, {'activity': activity, 'model': 'GPT-6.3-Astra', 'reasoning': 'high',
                                      'weekly-limit': '53%', 'used-tokens': '2.2M', 'total-input-tokens': '2.1M',
                                      'total-output-tokens': '1.1K', 'context-remaining': '38%', 'context-used': '62%',
                                      'thread': 'Fixture test', 'thread-id': CLIPPED})
            self.assertEqual(thread_label(text, RECOMMENDED_ITEMS), 'Fixture test')
            explicit = text.replace('high |', 'high | Waiting |')
            self.assertEqual(parse_title(explicit, RECOMMENDED_ITEMS)['run-state'], 'Waiting')
        for prefix in ('', '⠋ ', '[ ? ] Action Required | '):
            self.assertFalse(parse_title(prefix + tail, RECOMMENDED_ITEMS))
        self.assertFalse(parse_title('[ ! ] Action Required | main', ['model', 'run-state', 'thread']))

    def test_thread_label_requires_an_unambiguous_name(self):
        layout = ('run-state', 'thread', 'thread-title', 'thread-id')
        self.assertEqual(thread_label('Ready | Older | New #W | ' + CLIPPED, layout), 'New #W')
        self.assertEqual(thread_label('Ready | Ambiguous | ' + THREAD, layout), '')
        self.assertEqual(thread_label('Ready | ' + THREAD, layout), '')
        self.assertEqual(thread_label('Ready | main', ('run-state', 'git-branch', 'thread')), '')
        for key in ('thread', 'thread-title'):
            for invalid in (THREAD, CLIPPED, CLIPPED.upper(), 'bad\nname', 'bad\u202e', 'bad\x07', '', None):
                self.assertEqual(thread_label(invalid, [key]), '')
            self.assertEqual(thread_label('Review 雪', [key]), 'Review 雪')

    def test_title_fields_and_effort(self):
        from codex_title import status_items
        self.assertEqual(status_items({}), list(RECOMMENDED_ITEMS))
        choices = status_items(dict(thread_id='hide', activity='hide', run_state='hide',
                                    project_name='show', thread_title='show', model_with_reasoning='show'))
        self.assertEqual(choices[-1], 'thread-id')
        self.assertTrue({'activity','run-state','project-name','thread-title','model-with-reasoning'} <= set(choices))
        self.assertFalse({'thread','model','reasoning'} & set(choices))
        parts = ('codex', 'work', '~/work', '⠋', 'Thinking', 'Fix renderer', 'Fix renderer', 'feat/test',
                 'Context 81% left', 'Context 19% used', '5h 8% left', 'weekly 90% left', '0.179.0',
                 '45K used', '33K in', '12K out', '5.2 credits', '~$1.82', THREAD, 'Standard',
                 'Daybreak off', 'Astra 6.3', 'Astra 6.3 high', 'high', 'Tasks 2/6')
        self.assertEqual(parse_title(' | '.join(parts), TITLE_ITEMS, raw=True),
                         dict(zip(TITLE_ITEMS, parts, strict=True)))
        for effort in ('low', 'medium', 'high', 'xhigh', 'extra high', 'persistent', 'max', 'ultra'):
            title = 'GPT-6.3-Astra ' + effort
            self.assertEqual(parse_title(title, ['model-with-reasoning']),
                             {'model-with-reasoning': title, 'model': 'GPT-6.3-Astra', 'reasoning': effort})
            self.assertEqual(parse_title(title, ['model-with-reasoning'], raw=True),
                             {'model-with-reasoning': title})

    def test_reject_controls_size_invalid_and_ambiguous_fields(self):
        for title in ('bad\nname', 'bad\x1b[31m', 'bad\u202e', 'x'*1025, None):
            self.assertFalse(parse_title(title, ['thread']))
        self.assertFalse(parse_title('Context 200% used', ['context-used']))
        self.assertFalse(parse_title(THREAD[:28]+'...', ['thread-id']))
        self.assertFalse(parse_title('ready | ready | extra', ['project-name', 'run-state']))
        self.assertEqual(parse_title('Ready | main | ' + CLIPPED,
                                     ['run-state', 'git-branch', 'thread', 'thread-id']),
                         {'run-state': 'Ready', 'thread-id': CLIPPED})

    def test_configured_items_are_bounded_and_read_only(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, CODEX_HOME=folder):
            path = Path(folder)/'config.toml'
            self.assertEqual(configured_items(), DEFAULT_ITEMS)
            self.assertFalse(path.exists())
            for value in ('broken [', 'tui.terminal_title = ["unknown"]',
                          'tui.terminal_title = []', 'tui = 7', 'tui.terminal_title = ["model", "model"]',
                          '#' + 'x'*1048576):
                path.write_text(value)
                self.assertEqual(configured_items(path), ())
            content = '[tui]\nterminal_title = ' + json.dumps(['status', 'project', 'thread-id'])
            path.write_text(content)
            self.assertEqual(parse_title('Waiting | 雪 | ' + CLIPPED),
                             {'run-state': 'Waiting', 'project-name': '雪', 'thread-id': CLIPPED})
            self.assertEqual(thread_label('Waiting | 雪 | ' + CLIPPED), '')
            self.assertEqual(path.read_text(), content)


if __name__ == '__main__':
    unittest.main()
