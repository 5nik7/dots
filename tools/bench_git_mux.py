"""Compare fresh local Git providers and edit-to-visible times in owned fixtures."""

import argparse
import json
import math
import os
import runpy
import statistics
import subprocess
import sys
import time
from unittest.mock import patch

from test_gitmux import GITMUX, ROOT, Gitmux


def sample(values):
    return dict(
        n=len(values),
        median=round(statistics.median(values), 2),
        p95=round(sorted(values)[math.ceil(len(values) * 0.95) - 1], 2),
    )


def widget(case, adapter):
    """Time a real single-flight worker through reading its rendered result."""
    sys.path.insert(0, str(adapter))
    from widget_cache import CHILDREN, Cache

    native = runpy.run_path(str(adapter / 'git-native.py'))
    legacy = runpy.run_path(str(adapter / 'gitmux-status.py'))
    root = case.repo.resolve()
    info = case.config.stat()
    legacy_key = [
        legacy['repository'](root),
        [str(case.config.resolve()), info.st_mtime_ns, info.st_size],
        True,
    ]
    opts = native['options']()
    key = native['identity'](root, root / '.git', opts)

    def measure(kind, env):
        with patch.dict(os.environ, env, clear=True):
            cache = Cache('mux-active', key) if kind == 'native' else Cache('git', legacy_key)
            cache.prepare()
            cache.write({})
            start = time.perf_counter()
            if kind == 'native':
                native['request']('mux-active', root, key, opts)
            else:
                legacy['cached_status'](root)
            child = CHILDREN.pop()
            assert child.wait(timeout=8) == 0
            if kind == 'native':
                row = native['line'](cache.read()['value'], opts, 80)
            else:
                row = legacy['display_row'](root)
            duration = (time.perf_counter() - start) * 1000
            assert 'main' in row and '󰊤' in row, row
            return duration

    return measure


def run(args):
    case = Gitmux('test_actual_states_and_compact_options')
    case.setUp()
    case.env['DOTS'] = str(ROOT)
    try:
        case.git('remote', 'add', 'origin', 'https://github.com/example/bench.git')
        tools = case.fixture.tools
        (tools / 'git-it').symlink_to(ROOT / 'plugins/git-it/git-it')
        adapter = ROOT / 'config/tmux'
        legacy = [
            sys.executable,
            '-B',
            '-c',
            'import runpy,sys;sys.path.insert(0,sys.argv[1]);print(runpy.run_path(sys.argv[1]+"/gitmux-status.py")["status"](".",True))',
            str(adapter),
        ]
        commands = {'bare': [GITMUX, '-cfg', str(case.config), '.'], 'legacy': legacy}
        if args.native:
            # The deployed adapter uses a worker, not the short direct diagnostic.
            commands.pop('legacy')
            measure_widget = widget(case, adapter)
            commands.update(
                native='native',
                legacy_worker='legacy',
                dots=[str(ROOT / 'bin/dots'), 'git', 'mux'],
                standalone=['git-it', 'mux'],
            )

        def measure(command, env):
            if isinstance(command, str):
                return measure_widget(command, env)
            start = time.perf_counter()
            raw = subprocess.check_output(command, cwd=case.repo, env=env, timeout=8).decode()
            elapsed = (time.perf_counter() - start) * 1000
            assert 'main' in raw and (command == commands['bare'] or '󰊤' in raw), raw
            return elapsed

        for state in ('clean', 'dirty', 'large'):
            if state == 'dirty':
                (case.repo / 'tracked').write_text('modified\n')
            if state == 'large':
                for i in range(3000):
                    (case.repo / f'file{i}').touch()
            timings = {name: [] for name in commands}
            for index in range(args.runs + 3):
                for name in list(commands)[:: 1 if index % 2 else -1]:
                    timings[name].append(measure(commands[name], case.env))
            for name, values in timings.items():
                trace = case.root / 'trace'
                trace.write_text('')
                measure(commands[name], dict(case.env, GIT_TRACE2_EVENT=str(trace)))
                starts = sum(json.loads(line)['event'] == 'start' for line in trace.read_text().splitlines())
                print(
                    state,
                    name,
                    'first_ms',
                    round(values[0], 2),
                    'traced_git_starts',
                    starts,
                    'warm_ms',
                    sample(values[3:]),
                    flush=True,
                )
        if args.edits:
            if args.native:
                from test_tmux_mux import attach

                case.inner, case.outer, _ = attach(case.fixture, case.repo)
            else:
                case.view(workspace_hooks=False)
            case.inner('set-option', '-g', 'status-interval', '5')
            times = []
            for i in range(args.edits):
                start = time.monotonic()
                (case.repo / 'tracked').write_text('edited\n' * (i + 3))
                case.fixture.await_screen(
                    case.outer, 'view', lambda rows: any(f'+{i + 3}-1' in row for row in rows[:3]), timeout=24
                )
                times.append((time.monotonic() - start) * 1000)
                print('visible_ms', sample(times), flush=True)
        if args.native:
            case.git('init', '-b', 'main', str(case.root / 'child'))
            child = case.root / 'child'
            case.git('-C', str(child), 'commit', '--allow-empty', '-m', 'leaf')
            case.git('-c', 'protocol.file.allow=always', 'submodule', 'add', str(child), 'nested')
            case.git('commit', '-m', 'nested')
            (case.repo / 'nested' / 'new').touch()
            print('nested dots_ms', sample([measure(commands['dots'], case.env) for _ in range(args.runs)]))
    finally:
        case.doCleanups()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=int, default=30)
    parser.add_argument('--edits', type=int, default=3)
    parser.add_argument('--native', action='store_true')
    run(parser.parse_args())
