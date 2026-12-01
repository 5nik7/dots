"""Explorer rule journal regression checks with an in-memory Windhawk registry."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib/dots"))
import windows_explorer_colors as explorer


class MemoryRegistry:
    REG_SZ, REG_DWORD = 1, 4
    fail = None

    def QueryInfoKey(self, key):
        return 0, len(key), 0

    def QueryValueEx(self, key, name):
        if name not in key:
            raise FileNotFoundError(name)
        value = key[name]
        return value, self.REG_DWORD if isinstance(value, int) else self.REG_SZ

    def EnumValue(self, key, index):
        name = list(key)[index]
        return name, *self.QueryValueEx(key, name)

    def SetValueEx(self, key, name, reserved, kind, value):
        if name == self.fail:
            self.fail = None
            raise PermissionError("simulated denied write")
        key[name] = value

    def DeleteValue(self, key, name):
        del key[name]


class ExplorerColors(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.receipt = Path(self.temp.name) / "registry.json"
        self.registry = MemoryRegistry()
        self.enterContext(patch.object(explorer, "winreg", self.registry, create=True))
        self.enterContext(patch.dict(os.environ, {"SystemRoot": r"C:\Windows"}))
        self.mod = {}
        self.settings = {explorer.RENDER: 1, explorer.ACCENT: 0, "RuledPrograms[0].target": "mspaint.exe"}
        self.prefix = "RuledPrograms[1]."

    def change(self, action, color=None):
        return explorer.change(action, color, self.receipt, self.mod, self.settings)

    def test_multiple_publications_restore_original_rule(self):
        self.settings.update({self.prefix + "target": "explorer.exe", self.prefix + explorer.RENDER: 1,
                              self.prefix + explorer.EFFECT: "none", self.prefix + "unrelated": 42})
        baseline = self.settings.copy()
        self.assertTrue(self.change("apply", "#af0022")["changed"])
        self.assertFalse(self.change("apply", "#af0022")["changed"])
        self.change("apply", "#5566ff")
        self.assertEqual(self.settings[self.prefix + explorer.BACKGROUND], "FF5566FF")
        self.change("restore")
        self.assertEqual(self.settings, baseline)
        self.assertFalse(self.receipt.exists())

    def test_partial_write_rolls_back_and_retries(self):
        baseline = self.settings.copy()
        self.registry.fail = self.prefix + explorer.EFFECT
        with self.assertRaises(PermissionError):
            self.change("apply", "#123456")
        self.assertEqual(self.settings, baseline)
        self.change("apply", "#123456")
        self.change("restore")
        self.assertEqual(self.settings, baseline)

    def test_interrupted_first_apply_recovers_on_next_apply(self):
        baseline = self.settings.copy()
        original = self.registry.SetValueEx

        def interrupt(key, name, reserved, kind, value):
            if name == self.prefix + explorer.EFFECT:
                raise KeyboardInterrupt
            original(key, name, reserved, kind, value)

        with patch.object(self.registry, "SetValueEx", interrupt), self.assertRaises(KeyboardInterrupt):
            self.change("apply", "#123456")
        self.assertTrue(self.receipt.exists())
        self.change("apply", "#abcdef")
        self.assertEqual(self.settings[self.prefix + explorer.RENDER], baseline[explorer.RENDER])
        self.assertEqual(self.settings[self.prefix + explorer.ACCENT], baseline[explorer.ACCENT])
        self.change("restore")
        self.assertEqual(self.settings, baseline)

    def test_drift_and_later_rules_are_retained(self):
        self.change("apply", "#010203")
        self.settings[self.prefix + explorer.BACKGROUND] = "FFFEDCBA"
        with self.assertRaisesRegex(ValueError, "outside Dots"):
            self.change("restore")
        self.settings[self.prefix + explorer.BACKGROUND] = "FF010203"
        self.settings["RuledPrograms[2].target"] = "notepad.exe"
        with self.assertRaisesRegex(ValueError, "Additional"):
            self.change("restore")
        self.assertTrue(self.receipt.exists())


if __name__ == "__main__":
    unittest.main()
