#!/usr/bin/env python3
"""Todo name generation and validation using only in-memory inputs."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib/dots'))
from todo_labels import label_for, validate_label


class TodoLabels(unittest.TestCase):
    def test_title_defaults(self):
        for title, expected in [
                ('Improve shell startup', 'shell-startup'),
                ('Fix tmux status bar', 'tmux-status-bar'),
                ('Update project documentation', 'project-documentation'),
                ('Add weather widget', 'weather-widget'),
                ('Rework Todo completion', 'todo-completion'),
                ('Add a widget for the menu and its preview', 'widget-menu-preview'),
                ('Shell: fix startup', 'shell-fix-startup'),
                ('Install completion providers', 'install-completion')]:
            with self.subTest(title=title):
                self.assertEqual(label_for(title), expected)

    def test_accents_boundaries_and_fallbacks(self):
        for title, expected in [
                ('Fix CAFÉ / déjà-vu', 'cafe-deja-vu'),
                ('Fix CAFE\u0301 / de\u0301ja\u0300-vu', 'cafe-deja-vu'),
                ('One界TWO', 'one-two'),
                ('Add １２３', 'goal-123'),
                ('DEADBEEF', 'goal-deadbeef'),
                ('🌱 世界', 'goal'),
                ('--$()\n\t', 'goal'),
                ('--find\n$(touch FILE)', 'find-touch-file')]:
            with self.subTest(title=title):
                self.assertEqual(label_for(title), expected)
                self.assertEqual(validate_label(expected), expected)

    def test_explicit_labels_are_preserved_or_rejected(self):
        for label in ('z', 'shell-startup', 'my_tool.v2', 'a' * 63 + 'x'):
            self.assertEqual(validate_label(label), label)
        for label in (None, 12, False, '', 'Upper', 'bad.', 'a' * 65, 'dead', 'a1b2',
                      '12th', '@abc', '-arg', 'café', 'two words', 'line\n', 'a\0b', 'a;ls'):
            with self.subTest(label=label), self.assertRaises(ValueError):
                validate_label(label)

    def test_first_free_suffix_and_read_only_reservations(self):
        reserved = {'tmux-status-bar', 'tmux-status-bar-3'}
        self.assertEqual(label_for('Fix tmux status bar', reserved), 'tmux-status-bar-2')
        self.assertEqual(reserved, {'tmux-status-bar', 'tmux-status-bar-3'})
        reserved.add('tmux-status-bar-2')
        self.assertEqual(label_for('Fix tmux status bar', iter(reserved)), 'tmux-status-bar-4')
        self.assertEqual(label_for('🌱', {'goal'}), 'goal-2')

    def test_suffixed_label_stays_within_limit(self):
        for title in ('x' * 256, 'a' * 256, 'y' * 21 + ' zz', '0' * 256):
            with self.subTest(title=title):
                base = label_for(title)
                self.assertEqual(len(base), 24)
                validate_label(base)
                reserved = {base}
                for number in range(2, 102):
                    label = label_for(title, reserved)
                    self.assertLessEqual(len(label), 24)
                    self.assertNotIn('--', label)
                    self.assertTrue(label.endswith('-' + str(number)))
                    validate_label(label)
                    reserved.add(label)

    def test_maximum_duplicate_batch_uses_linear_probes(self):
        class Reservations(set):
            probes = 0

            def __contains__(self, value):
                self.probes += 1
                return super().__contains__(value)

        reserved, counters = Reservations(), {}
        for _ in range(10000):
            reserved.add(label_for('Fix shell', reserved, next_suffix=counters))
        self.assertEqual(len(reserved), 10000)
        self.assertIn('shell-10000', reserved)
        self.assertLessEqual(reserved.probes, 20000)


if __name__ == '__main__':
    unittest.main()
