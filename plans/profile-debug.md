# Profile inspection and debug toolkit

**Status: Implemented; native desktop acceptance pending.**

Implement the approved read-only profile routes and `dots debug` toolkit. Reuse
shared resolvers, metadata and presentation; keep machine output undecorated.
Bare startup diagnostics explain the declared sequence. `--live` explicitly runs
normal startup and its side effects; implementation testing uses only disposable
public fixtures. Source and phase events contain no command arguments, values or
private contents. Native Windows uses PowerShell adapters without Bash.

Acceptance covers profile selection/inheritance/validation, PATH and dispatch
resolution, cache changes, secret sentinels, timing attribution, nested and repeated
sources, failure/interruption/timeouts, command and completion parity, and human
views at 40/80/120 columns. Measure disabled startup instrumentation sequentially.
Preserve existing migrations and unrelated edits. No activation, package changes,
profile management, automatic repair, commit or push is part of this work.

Native Windows PowerShell 5.1/7 process ownership, normal profile-chain execution,
and terminal acceptance remain pending when unavailable. Linux/WSL fixtures are
not native execution evidence. Instrumented startup uses redirected streams and
excludes prompt rendering; terminal-dependent startup can differ.


## Termux verification (2026-10-24)

- New diagnostic suite: 14 passed, one unavailable PowerShell engine skipped.
  Includes owned 40/80/120-column PTYs, color/plain output, Unicode and escaped
  controls; nested/repeated sources, early exit, timeout and interruption; JSON
  and raw-path boundaries; Bash and native completion and dispatch.
- Existing suites: 13 profile tests, 9 environment tests, 24 dispatcher tests,
  and 13 native-controller tests passed (one native-engine skip). Three focused
  Bash/Zsh environment and reload checks also passed.
- Curated runtime suites (`dots debug test`): all four passed in owned fixtures.
- Both command validators recognize 116 routes. Focused shell syntax/ShellCheck,
  changed Python syntax, whitespace and relative Markdown links pass.
- No live startup was executed. Native Windows PowerShell 5.1/7, desktop Linux,
  WSL and actual light/dark terminal acceptance remain separate pending checks.

## Disabled instrumentation measurement

See also the [compact PATH and command inspection checks](#compact-path-and-command-inspection) for shortcut startup measurements.

`python3 -B tools/bench_debug_startup.py` compares the same public fixture with
instrumentation calls removed against disabled instrumentation. It is a controlled
comparison, not a reconstruction of all historical checkout changes. Seven warm
samples run sequentially in alternating order; optional plugins are absent.

| Native shell | Calls removed | Tracing disabled |
| --- | ---: | ---: |
| Bash | 168.242 ms | 169.202 ms |
| Zsh | 110.845 ms | 112.928 ms |

Inactive markers use a native no-op function; they open no channel and start no
tracing process. Enabled traces include measurement overhead and must not be
presented as uninstrumented startup benchmarks. Native desktop timings are pending.

## Compact PATH and command inspection

**Implemented.** The debug family owns the short PATH view, shell alias and function lookup, source display and editor handoff. `whch NAME` and `dots debug command --all NAME` use the same ordered directory list as `dots debug path -s`. They dim directories without a matching executable, append the basename at each match and show an active alias or function above the list. Alias lookup uses the live binding. Source shows its declaration, editing requires a known defining file, and completions carry names alone. The existing
palette supplies blue, red, foreground and bright green, so no configuration
integration change is needed. The Debug menu already provides PATH inspection.
The added modes take a typed name and use the calling shell's aliases and functions.
Keep these as direct commands. Existing command and shell assets reach the
installer through their current checkout paths. The root README's first
commands and installation instructions already cover this workflow's entry
point. [Command behavior](../docs/debug.md#short-path-listings-and-command-sources)

Termux checks compared the full output of `whch` and `dots debug command --all` in Bash, Zsh, Fish, Nushell and Xonsh. The fixture includes two executable matches, an existing directory without a match and a missing directory. Terminal checks at 40/80/120 columns verified directory colors and the first and later matching basenames. Other checks covered script and function source, editor arguments, conditional shortcuts,
contextual completion and previous data interfaces. Native Windows PowerShell
5.1/7, native Linux and WSL acceptance remain pending. Windows uses its
existing app destinations.

Alias acceptance on Termux covers alias/function/executable precedence, literal
declarations, file-backed Nushell editing, and a warning when the shell has no
defining file. Zsh's interactive completion test invokes the actual `whch`
alias through ZLE and fzf-tab and checks the inserted name.

The complete completion catalog passed 1,161 contexts. Shell syntax checks
and focused ShellCheck passed. A whole-file ShellCheck run on the Bash
completion core was stopped for memory use. The native-controller suite
passed in a separate public checkout after its theme publication test
encountered catalog lock contention in the shared checkout. Verification
also updated the synthetic startup test bundle to declare its empty mise
guard. Regenerating the manual picked up earlier Fonts and Windows Location
metadata alongside the debug options.

Three paired warm runs in isolated PTYs compared the pre-change checkout
(`b5d76e3`) with the updated shell integrations. Each shell accepted its
first input, a second command, and directory completion.

| Shell | First input before / after (ms) | Next command before / after (ms) |
|---|---:|---:|
| Bash | 460 / 431 | 0.88 / 0.83 |
| Zsh | 428 / 230 | 4.94 / 5.47 |
| Fish | 263 / 224 | 24.67 / 27.97 |
| Nushell | 792 / 788 | 34.60 / 17.93 |
| Xonsh | 1764 / 1941 | 8.93 / 7.09 |

Other tests were running on the device. Cold Bash first-input medians were
1512 / 2683 ms with overlapping ranges. In a separate seven-pair compiler
check, Bash child CPU was 984 / 991 ms and Zsh was 993 / 1144 ms. These
measurements describe this fixture and host load.
