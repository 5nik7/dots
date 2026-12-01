"""Apply a bounded Explorer process rule for Windhawk Translucent Windows."""
import argparse
import json
import os
from pathlib import Path, PureWindowsPath
import re
import sys
import time
from contextlib import ExitStack

if os.name == "nt":
    import winreg

sys.path.insert(0, str(Path(__file__).resolve().parent / "files"))
from catalog import atomic_json
from transactions import private_directory, parents_safe
from file_platform import lock, open_nofollow


MOD = r"SOFTWARE\Windhawk\Engine\Mods\translucent-windows"
BACKGROUND = "BackgroundEffects.AccentBlurBehind"
EFFECT = "BackgroundEffects.type"
RENDER = "RenderingMod.ThemeBackground"
ACCENT = "RenderingMod.AccentColorControls"
# Publish a new rule's target last so partially written rules stay inactive.
FIELDS = (BACKGROUND, EFFECT, RENDER, ACCENT, "target")


def read(key, name):
    try:
        value, kind = winreg.QueryValueEx(key, name)
    except FileNotFoundError:
        return None
    if kind not in (winreg.REG_SZ, winreg.REG_DWORD):
        raise ValueError(f"Unsupported registry type for {name}")
    return value


def rule_names(settings):
    names = {}
    for index in range(winreg.QueryInfoKey(settings)[1]):
        name, _, _ = winreg.EnumValue(settings, index)
        match = re.fullmatch(r"RuledPrograms\[(\d+)\]\.(.+)", name, re.I)
        if match:
            names.setdefault(int(match[1]), set()).add(match[2].casefold())
    return names


def locate(settings, names):
    explorer = str(PureWindowsPath(os.environ["SystemRoot"]) / "explorer.exe").casefold()
    for i in range(len(names)):
        raw = read(settings, f"RuledPrograms[{i}].target")
        if not isinstance(raw, str) or not raw:
            raise ValueError("Windhawk has an incomplete process rule")
        target = raw.replace("/", "\\").rstrip("\\").casefold()
        if target in ("explorer.exe", explorer):
            return i
        if explorer.startswith(target + "\\"):
            raise ValueError("An existing directory-wide Windhawk rule covers Explorer")
    return len(names)


def snapshot(settings, index):
    return {field: read(settings, f"RuledPrograms[{index}].{field}") for field in FIELDS}


def validate(values):
    if set(values) != set(FIELDS):
        raise ValueError("Invalid Explorer color receipt fields")
    for field, value in values.items():
        expected = int if field in (RENDER, ACCENT) else str
        if value is not None and type(value) is not expected:
            raise ValueError(f"Invalid Explorer setting type for {field}")
    return values


def write_rule(settings, index, before, after):
    order = FIELDS if after["target"] else reversed(FIELDS)
    for field in order:
        name = f"RuledPrograms[{index}].{field}"
        if read(settings, name) != before[field]:
            raise ValueError(f"Windhawk rule changed during update: {name}")
        value = after[field]
        if value == before[field]:
            continue
        if value is None:
            winreg.DeleteValue(settings, name)
        else:
            kind = winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ
            winreg.SetValueEx(settings, name, 0, kind, value)


def notify(mod):
    previous = read(mod, "SettingsChangeTime")
    stamp = int(time.time()) & 0xffffffff
    if stamp == previous:
        stamp = (stamp + 1) & 0xffffffff
    winreg.SetValueEx(mod, "SettingsChangeTime", 0, winreg.REG_DWORD, stamp)


def change(action, color, receipt, mod, settings):
    names = rule_names(settings)
    try:
        fd = open_nofollow(receipt, os.O_RDONLY)
    except FileNotFoundError:
        saved = None
    else:
        with os.fdopen(fd, encoding="utf-8") as stream:
            saved = json.load(stream)
        if not isinstance(saved, dict) or not saved:
            raise ValueError("Invalid Explorer color receipt")
    if action == "restore" and not saved:
        return {"changed": False}
    if saved:
        index = saved["index"]
        if type(index) is not int or index < 0 or saved.get("version") != 1:
            raise ValueError("Invalid Explorer color receipt")
        baseline = validate(saved["original"])
        previous = validate(saved["before"])
        intended = validate(saved["after"])
        allowed_targets = {"explorer.exe", str(PureWindowsPath(os.environ["SystemRoot"]) / "explorer.exe").casefold()}
        targets = {str(PureWindowsPath(values["target"])).casefold()
                   for values in (previous, intended, baseline) if values["target"] is not None}
        if not targets <= allowed_targets:
            raise ValueError("Receipt does not describe an Explorer process rule")
        current = validate(snapshot(settings, index))
        if any(v not in (previous[k], intended[k]) for k, v in current.items()):
            raise ValueError("Explorer rule changed outside Dots; retained for review")
        if baseline["target"] is None and (any(i > index for i in names) or
                names.get(index, set()) - {f.casefold() for f in FIELDS}):
            raise ValueError("Additional Windhawk settings depend on the managed rule; retained for review")
        if current["target"] and locate(settings, names) != index:
            raise ValueError("Another Explorer rule takes precedence")
        if not current["target"] and locate(settings, {i for i in names if i < index}) != index:
            raise ValueError("Windhawk rule ordering changed")
        if saved.get("pending"):
            # Restore the prior complete state before replaying an interrupted request.
            write_rule(settings, index, current, previous)
            notify(mod)
            current = previous
            saved.update(before=current, after=current, pending=False)
            atomic_json(receipt, saved)
    else:
        index = locate(settings, names)
        current = baseline = validate(snapshot(settings, index))

    desired = dict(baseline)
    if action == "apply":
        desired = dict(current)
        if not current["target"]:
            for field in (RENDER, ACCENT):
                desired[field] = read(settings, field)
                if desired[field] is None:
                    raise ValueError(f"Missing Windhawk setting {field}")
            desired["target"] = "explorer.exe"
        if not desired[RENDER]:
            raise ValueError("Explorer custom theme rendering is disabled")
        desired.update({EFFECT: "acrylicblur", BACKGROUND: "FF" + color[1:].upper()})
    if desired == current:
        if action == "restore" and saved:
            receipt.unlink()
        return {"changed": False}

    journal = dict(version=1, index=index, original=baseline, before=current, after=desired, pending=True)
    atomic_json(receipt, journal)
    try:
        write_rule(settings, index, current, desired)
        notify(mod)
        if snapshot(settings, index) != desired:
            raise ValueError("Windhawk settings changed before verification")
    except (ValueError, OSError):
        partial = snapshot(settings, index)
        if all(v in (current[k], desired[k]) for k, v in partial.items()):
            write_rule(settings, index, partial, current)
            notify(mod)
            atomic_json(receipt, dict(journal, after=current, pending=False))
        raise
    if action == "restore":
        receipt.unlink()
    else:
        atomic_json(receipt, dict(journal, before=desired, pending=False))
    return {"changed": True, "rule_index": index}


def run(action, folder, color):
    if os.name != "nt":
        raise ValueError("Explorer colors require native Windows")
    if action == "apply" and not re.fullmatch(r"#[0-9a-fA-F]{6}", color or ""):
        raise ValueError("Expected a #RRGGBB background")
    receipt = folder / "explorer-colors.json"
    if action == "restore" and not receipt.exists():
        return {"changed": False}
    with ExitStack() as stack:
        access = winreg.KEY_QUERY_VALUE | winreg.KEY_WOW64_64KEY
        def open_key(path, write=False):
            return stack.enter_context(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0,
                access | (winreg.KEY_SET_VALUE if write else 0)))
        try:
            mod = open_key(MOD)
        except FileNotFoundError:
            if action == "inspect":
                return {"supported": False, "detail": "Windhawk Translucent Windows is not installed"}
            raise ValueError("Windhawk Translucent Windows is not installed") from None
        if read(mod, "Disabled") and action != "restore":
            if action == "inspect":
                return {"supported": False, "detail": "Windhawk Translucent Windows is disabled"}
            raise ValueError("Windhawk Translucent Windows is disabled")
        settings = open_key(MOD + r"\Settings")
        try:
            mod = open_key(MOD, True)
            settings = open_key(MOD + r"\Settings", True)
            writable = True
        except PermissionError:
            writable = False
        if action == "inspect":
            index = locate(settings, rule_names(settings))
            return dict(changed=False, writable=writable, rule_index=index,
                        current=snapshot(settings, index), managed=receipt.is_file())
        if not writable:
            raise PermissionError("Windhawk machine settings are read-only for this process")
        private_directory(folder)
        parents_safe(receipt)
        if receipt.is_symlink():
            raise ValueError("Symlinked Explorer receipt")
        fd = open_nofollow(folder / "explorer-colors.lock", os.O_CREAT | os.O_RDWR)
        handle = stack.enter_context(os.fdopen(fd, "r+b"))
        lock(handle)
        return change(action, color, receipt, mod, settings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--action", choices=("inspect", "apply", "restore"), required=True)
    parser.add_argument("--state-directory", type=Path, required=True)
    parser.add_argument("--color")
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.action, args.state_directory.absolute(), args.color)))
    except (KeyError, OSError, ValueError, TypeError) as exc:
        print(json.dumps({"changed": False, "error": str(exc)}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
