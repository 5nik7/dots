# Shared shell utilities

## Web links and bookmarks

`www` and `dots www` accept the same arguments. Use `www -h` or `www bookmarks --help` for usage.

```sh
www example.com/docs
www --open 'https://example.org/docs?q=one&lang=en#examples'
www "random string"
www --search example.com
www --search -- git --help
www
```

A dotted hostname gains `https://`. Explicit addresses must use HTTPS and omit embedded login credentials. Quote URLs containing shell punctuation. Ordinary words become a Google search. Use `-o` / `--open` to require an address and `-s` / `--search` to search for literal text, even a domain name. The older search spellings `:`, `-q`, `--query`, `-g` and `--google` still work.

With no arguments, `www` checks the current directory for a Git repository. It opens the fetch URL for `origin`, then the branch's tracking remote if origin is absent, then the first remaining remote by name. SSH remotes open at the corresponding HTTPS address. An unsupported remote produces an error. Outside a repository, with no remote, or without Git, it opens `https://google.com`. The old `WWW` environment variable is no longer consulted.

In `dots menu`, choose **www**, then **open current repository or Google** to use the same shortcut from the launcher's working directory. Choose **open URL** to enter an HTTPS address or dotted hostname, or **search Google** to enter search text. Enter the text directly in the prompt, including spaces or punctuation. To return to the submenu, press Escape in the Gum prompt. At the plain prompt, enter `/cancel` or press Ctrl-C. The **bookmarks** choice opens saved links and **help** shows usage.

Choose **www → add bookmark** in `dots menu` to save a link in `$DOTS/bookmarks.json`. Enter an HTTPS URL or a dotted hostname such as `example.com`, which becomes `https://example.com`. After the address passes validation, you can enter a name and an icon. Leave the name blank to display the URL and the icon blank to use the site default. Cancelling a prompt leaves the catalog untouched. After a new entry is saved, the result shows the confirmation and the `dots files undo` command.

```sh
www bookmarks --open dots
www bookmarks --add https://docs.python.org/3/ --name Python --icon ''
www bookmarks edit Python --url https://docs.python.org/3/tutorial/
www bookmarks -e Python --name 'Python tutorial' --icon=
www bookmarks --profile --save https://termux.dev --name Termux
dots www bookmarks
www bookmarks --inline
www bookmarks --profile --remove Termux
```

`--add` (also `-a` or `--save`) saves in `$DOTS/bookmarks.json`. Supply `--profile` to save in the active Dots profile's `bookmarks.json`. Open, edit or remove an entry by its exact name or URL. Use `--global` or `--profile` when both scopes match. Repeating the same save preserves the entry. A conflicting name or URL in the same file produces an error. Each change prints its `dots files undo` command. [Bookmark file format](specification.md#web-bookmarks)

For a guided edit, run `www bookmarks edit` or choose **www → edit bookmark** in `dots menu`. Pick the saved entry, then edit its prefilled URL, name and icon. When the plain prompt shows `/keep`, enter it to retain the displayed value. Supplying a target, as in `www bookmarks edit Python`, skips the picker.

For scripts, use `edit TARGET` or `--edit TARGET` (`-e TARGET`) with any combination of `--url`, `--name` and `--icon`. Omitted fields keep their values. Use `--name=` to clear the name and `--icon=` to return to automatic icons. Edits validate the new URL and save all changes together in the selected bookmark's original scope.

For a bookmark named after an option, attach the name with `=`. For example, save it with `--name=--help` and open it with `--open=--help`.

The root **bookmarks** shortcut in `dots menu` opens the picker directly. From the shell, run `www bookmarks` or `www bookmarks --pick` to find an entry by name or URL. Each row identifies its scope. Enter opens the selected entry and Escape cancels. Under tmux the picker uses the invoking client's popup. Use `--inline` for the regular terminal picker or `--popup` to require a tmux popup. The default command prints the bookmarks when redirected or when FZF is unavailable.

Bookmark rows and change confirmations show the bookmark's custom icon when set. Otherwise, the first matching URL rule supplies its Nerd Font icon. Hostname rules include subdomains.

| Icon | URL match | Setting |
| --- | --- | --- |
| 󰊤 | `github` anywhere in the URL, in any letter case | `icons.www.github` |
|  | `gitlab.com` | `icons.www.gitlab` |
|  | `bitbucket.org` | `icons.www.bitbucket` |
|  | `youtube.com` or `youtu.be` | `icons.www.youtube` |
|  | `wikipedia.org` | `icons.www.wikipedia` |
|  | `stackoverflow.com` | `icons.www.stackoverflow` |
|  | `reddit.com` or `redd.it` | `icons.www.reddit` |
|  | `termux.dev` or `termux.com` | `icons.www.termux` |
| 󰖟 | All other URLs | `icons.www.bookmark` |

Use `dots config browse --query icons.www` to customize these defaults, or set `DOTS_ICONS=never` to hide the icons. Existing bookmarks use the current settings on display.

After `www `, `dots www `, or `--open `, Tab offers saved URLs for insertion. With Dots completion styling enabled, Zsh’s fzf-tab picker shows the effective glyph beside each saved link. Bookmark open, edit and remove offer names and URLs from the selected scope. After `--icon`, completion can also offer glyphs from the local Nerd Font catalog. [Browser openers by platform](platforms.md#browser-opening)

## Native Windows standalone adapters

The existing standalone names `linked`, `lnkd`, `cpwd`, `pathout`, `dirout`,
`isdir`, `isfile`, `fzcmd`, `fzenv`, `fzfd`, `fzfig`, `fzg`, `fzopt`, `fzpyfig`,
`fzrg`, `fzrg3`, `cht`, `httpGet` and `www` have native `scripts/*.ps1` adapters.
They use Python and native providers without Bash or WSL. The existing scripts
directory supplies standalone discovery. Contextual
completion uses inert metadata and retains each platform's actual options.
These source adapters do not install optional executables or activate clipboard,
network, browser, editor or notification workflows during startup/help/completion.
Native provider execution requires `.exe`/`.com`; command-shell wrappers such as
`code.cmd` need their native executable selected through the existing
`EDITOR`/`VISUAL` setting. Arguments are not reinterpreted through `cmd.exe`.

`linked` inspects the deepest link/junction in a path and retains scalar,
format-string, JSON and explicit Bash/Zsh array output. Generated shell text is
data, never evaluated. `lnkd` lists linked components in the current path.
`cpwd` copies the current directory without appending a newline through the
existing clipboard provider. Native path formatting and predicates preserve
literal/empty arguments and status codes; `--` ends native path options.
The older POSIX standalone `pathout` supports `-r`, while the sourceable shell
helper and native adapter also support `--raw` and `--`.

Native pickers use numeric identities, inert preview snapshots and literal
provider/editor arguments. Esc cancels before an action. `fzfd` switches file
and directory snapshots with Ctrl-T. `fzg` treats the first query word as the
ripgrep pattern and the remainder as a fuzzy filter. Ctrl-R refreshes ripgrep
results in `fzg`, `fzrg` and `fzrg3`; `fzrg` also offers Alt-Enter to filter the
current results. Refresh is explicit in this native adapter. FIGlet previews
use a native renderer; `fzfig -p` accepts one literal executable argv after
selection, not shell pipeline syntax. `fzenv` redacts sensitive values.

Native `fzopt` updates only the caller's `FZF_DEFAULT_OPTS`; `dump` prints it.
Explicit `write-rc` writes inert option text to `~/.fzfrc` using a retained Store
transaction, reports its recovery identity and leaves unchanged second writes
alone. It does not edit or activate a shell profile. Existing FZF options remain
the configuration owner; no new preference store is introduced.

Native `cht` supports queries, one stdin line with `--read`, its query shell and explicit mode/id/hush
settings. Literal `CHTSH_URL`, `CHTSH_QUERY_OPTIONS` and `CHTSH_CURL_OPTIONS`
assignments can be read; shell expressions require a native environment override
and are never sourced. Explicit local settings writes use retained transactions.
The `id` command is an explicit identity display/create boundary. Standalone
installation, self-update, stealth selection monitoring and persistent native
line editing/history remain unsupported
native operations; use the existing reviewed installation/update owners for
source delivery. `httpGet` selects an available native HTTP client.

Owned tests cover native invocation and substituted providers. Real clipboard,
browser/editor launches and 40/80/120-column visible picker acceptance remain
separate gates; source availability is not desktop acceptance.

**Implemented.** Source `bin/lib/common.sh` from Bash or Zsh to define the shared helpers. Loading uses shell builtins and does not run optional tools or load presentation code. These are shell functions, separate from the `dots` command routes. Case conversion requires Bash 4 or newer; global associative array builders require Bash 4.2 or newer. `bin/util` has been removed without a forwarding file. Bash startup retains the exported `UTIL` variable, pointing to common.

## System clipboard commands

`cpy` and `pst` are standalone executable scripts on the initialized Dots PATH. They use the detected execution platform, independently of the selected profile or inherited `DOTS` variable. The shared scripts take precedence over profile bins; the Termux entries forward to the same implementation instead of copying package-owned scripts. Existing correct `~/.local/bin` links need no replacement.

```sh
cpy "some text"
printf 'text with no final newline' | cpy
cpy < file.txt
cpy -- -literal-text
pst
pst > clipboard.txt
```

`cpy [--] [TEXT...]` copies arguments joined by single spaces, or reads stdin to EOF when no text is supplied. Arguments take precedence over stdin; an explicit empty string or empty stdin clears the text clipboard. A filename argument is literal text; input redirection reads a file. No newline is added, backslashes and shell metacharacters remain literal after the calling shell parses them, and stdout stays empty on success. `pst` accepts no text arguments and writes clipboard bytes without decoration or added newlines. Both accept `-h`/`--help` without accessing the clipboard. Use `--` before text beginning with a dash. Exit statuses are 0 for success, 2 for usage errors, 1 for provider/stream failures, and 130 for interruption.

| Execution platform | Provider order |
| --- | --- |
| Termux | Installed `termux-clipboard-set` / `termux-clipboard-get`; requires `termux-api` and a compatible Termux:API Android app |
| Linux | `wl-copy` / `wl-paste --no-newline` with `WAYLAND_DISPLAY`; otherwise an available X11 session (`DISPLAY`) with `xclip` then `xsel`, using the clipboard selection |
| Windows | Native `pwsh`, then `powershell`, then `win32yank.exe` |
| WSL | Windows `pwsh.exe`, then `powershell.exe`, then `win32yank.exe`; requires Windows interop |

Selection skips missing executables. Linux may use X11 when Wayland's tool is missing and an X11 session is available. An executed provider's failure or eight-second timeout is reported rather than retried against another clipboard. No package is installed automatically, clipboard text is persisted only when explicitly recorded through [clipboard history](clipboard.md), and provider stderr is suppressed to keep text out of diagnostics. This interface transfers text, not images or files. Providers may impose their own text-format limitations.

Native PowerShell uses `scripts/cpy.ps1` and `scripts/pst.ps1`; existing profile functions forward to them. Both share the Python controller without Bash. A single pipeline string is preserved, multiple strings are joined with the native newline separator, and explicit text arguments take precedence. `pst` emits a single string with embedded/trailing newlines preserved in the object pipeline; PowerShell itself controls display and file-redirection encoding/newlines. For example, `$text | cpy` and `$text = pst` transfer text without line splitting. Native arguments and pipeline content travel as UTF-8 JSON on stdin rather than interpolated shell code or command-line payloads.

Python 3 is required by these adapters. Their [focused checks](testing.md#system-clipboard-commands) use fake providers; actual Android and Linux/WSL/Windows desktop clipboard acceptance is tracked separately. Copying is an explicit clipboard operation, outside managed-file journals.

## Paths and commands

- `prepath DIRECTORY` and `extpath DIRECTORY` prepend or append one existing directory. Membership is literal, existing entries keep their order, and repeated additions do nothing. An empty or unset PATH gains no empty entry. Missing directories return 1; missing, empty or extra arguments return 2.
- `has [-v] COMMAND...` checks every command with `command -v`, including functions and builtins. It accepts the existing `"command arguments"` shorthand by checking the first space-delimited word. No arguments or an unavailable command returns 1; verbose diagnostics go to stderr.
- `chcmd COMMAND [ARG...]` invokes the command exactly once, retaining its output, side effects and status. No command returns 2. This fixes the old double execution of successful commands.
- `shell` prints the basename of the configured `$SHELL`. `shellmod` selects the running interpreter independently.
- `upper [TEXT...]` and `lower [TEXT...]` join arguments with the shell's `$*` convention and convert case with builtins. Literal backslashes and leading dashes are preserved; locale controls character conversion.
- `is_installed PACKAGE` uses optional `dpkg-query` to require the actual package state `installed`, including held packages. Residual configuration alone does not count as installed. It returns 1 when the tool/package is unavailable or the status differs, and 2 for invalid arguments. It never installs or changes packages and is not a cross-platform package-manager adapter.

## Loading and checking files

`so FILE...` sources readable, nonempty regular files, preserving separate arguments and source side effects in the current shell. Relative filenames are sourced from the current directory without a PATH search. `shellmod NAME...` sources readable modules from `$DOTS/shells/bash/NAME.bash` or `$DOTS/shells/zsh/NAME.zsh`, falling back to `$HOME/dots` if DOTS is unset or empty. Empty module files are allowed. `zieces` remains an alias for `shellmod`.

When the shell-specific module is absent, `shellmod aliases`, `shellmod functions` and `shellmod fzf` load the corresponding files from `shells/shared/`. The names `integrations/fzf`, `integrations/tools` and `platforms/detect` select the shared FZF bindings, native tool activation and platform detector. The existing `core/completion` and Zsh `core/cache` names load the backend in `lib/dots/shell/`. Use `shellmod plugins` in Zsh to load the configured widgets.

`check PATH...` succeeds if any path exists; `checkdir PATH...` requires any directory. Broken symlinks do not match. All four helpers accept `-v`/`--verbose` (and the legacy `--verboss`), `-1`/`--first`, and `--` before literal names. A nonempty `buggin` value other than `0` enables verbose output. `--first` stops at the first matching candidate, including a file whose source returns failure.

No matches returns 1. Source helpers otherwise return the first nonzero source status, continuing through later candidates unless `--first` was requested. Missing optional files do not change success when another candidate loads. Sourced scripts should return an explicit nonzero status to report failure; normal shell rules apply to sources evaluated in a conditional. Verbose output reports each found, missing, sourced or failed candidate without invoking display tools.

`addir [-v|--verbose|--verboss] [--] DIRECTORY...` creates missing directories with `mkdir -p --`. Existing directories succeed without mutation; regular files and broken symlinks are refused. It continues through requested paths and returns a failure if any creation or refusal fails. No arguments prints usage to stderr and returns 2. Quiet calls do no display work. This is an ordinary shell helper, not a managed-file installation operation.

## Output helpers

`err`, `warn` and `ok` render one message per argument. They lazily use the shared [presentation renderer](presentation.md), including `DOTS_COLOR`, `DOTS_ICONS`, `NO_COLOR` and terminal detection. Warnings/errors use stderr; success uses stdout. Pipes become readable separators, and terminal controls in messages are escaped. A standalone copy without `lib/dots/ui.bash` falls back to plain ASCII markers. The removed `box` utility is no longer required.

`pathout [-r|--raw] [--] PATH...` emits one path per argument. Normally a literal HOME prefix becomes `~`; raw output retains the exact input. `dirout [-r|--raw] [-j|--join] [-c|--color] [--] PATH...` computes directory names with builtins, defaulting to the current directory's parent when no path is provided. `-j` appends a slash; explicit `-c` requests shared blue/reset styling, honoring `DOTS_COLOR`, `NO_COLOR` and terminal detection. Without `-c`, presentation settings never decorate path output. `-r` only disables home abbreviation and may be combined with `-c`. Caller BLUE/RST values are ignored and left untouched. The standalone `scripts/dirout` applies the same styling policy and preserves its path behavior; it locates the renderer relative to its resolved script location and falls back to plain output when unavailable.

`filename PATH...` emits basenames in argument order, optionally colored by eza when available, with a plain builtin fallback when eza is absent or fails. `fileicon PATH...` extracts optional eza icons and emits an empty line if eza is absent or fails. These two helpers are for explicit display; checks and source operations do not call them. Use `pathout --raw` for literal path data.

See [utility verification](testing.md#shared-shell-utilities) for isolated tests, benchmarks and platform limits.

## Color arrays and retired globals

Source common and call `build_color_arrays` to initialize the global associative arrays `COLOR`, `FG`, and `BG`. The individual builders `color_array`, `fg_array`, and `bg_array` rebuild only their corresponding array. Every array has keys 0 through 255; repeated construction replaces its contents without leaking loop counters. FG contains `ESC[38;5;Nm`, BG contains `ESC[48;5;Nm`, and COLOR contains `ESC[38;5;Nmcolor N`, where ESC is the literal escape byte and N is the key. These are raw color values, independent of `DOTS_COLOR`, icons, and terminal detection.

`bin/colors.env` has been removed. Startup no longer allocates COLOR/FG/BG;
call their utility builders explicitly when needed. Named colors and rst/RST
belong to the [Dots shell environment](shell-environment.md), which derives them
from the current theme. Merely sourcing common does not initialize colors,
launch tools, change traps, or print output.

## Logging, formatting and spinners

`setup_colors [FD]` initializes shared renderer values lazily; it does not overwrite or make named shell colors readonly. `log_info`, `log_success`, `log_warning`, and `log_error` use the shared message policy. Warnings/errors go to stderr, and information/success go to stdout. `fmt_key`, `fmt_value`, `fmt_cmd`, and `fmt_path` print inline values; `fmt_title`, `fmt_title_underline`, and `fmt_title_border` print title lines. All have plain fallbacks and escape embedded terminal controls.

### Spinners and progress bars

Dots interactive Bash and Zsh sessions load these functions from `bin/lib/common.sh`.
In a script, source that file first. Use the [Debug previews](debug.md#preview-spinner-and-bar-presets)
to compare animations without starting a job.

```sh
dots debug progress
spinner --list
progbar --list
progbar --style nerd-font --message Packing 3 5
progress_bar -s 1 -m Downloading 350 500 --exec sleep 10
run_with_spinner --quiet-child -s 20 -m Waiting --exec sleep 2
run_with_spinner --quiet-child -s ellipsis -m Waiting --exec sleep 2
run_with_progress_bar --quiet-child -s nerd-font --show-result --exec sleep 2
```

| Helper | What it does |
| --- | --- |
| `spinner [OPTIONS] PID [STYLE [MESSAGE]]` | Monitor an existing process. The default is style 1, Braille. |
| `progbar [OPTIONS] VALUE [TOTAL]` | Print one measured row to stdout. The total defaults to 100. |
| `progbar [OPTIONS] VALUE [TOTAL] --exec COMMAND [ARG ...]` | Show the measured bar before running the command and return its status. |
| `progbar [OPTIONS] --pid PID` | Monitor a process with an indeterminate bar. |
| `run_with_spinner [OPTIONS] --exec COMMAND [ARG ...]` | Run literal arguments and return the child status. The default is style 0, ASCII. |
| `run_with_progbar [OPTIONS] --exec COMMAND [ARG ...]` | Run literal arguments with an indeterminate bar. |

`progress_bar` and `run_with_progress_bar` are the long forms of `progbar` and
`run_with_progbar`. A PID must be positive. Supply counts as up to nine decimal
digits each, with a positive total and a value between zero and the total.
All four bar helpers accept `--exec` with or without counts. Put the counts
immediately before `--exec`. In the example above, 350 of 500 means 70%.
The helper prints that row once to stderr before the command starts, leaving
the terminal to the child. The measurement stays fixed throughout the ten
seconds. Redirecting either stream suppresses the runner’s display and keeps
the child output intact. With no count, a moving band shows ongoing work.

`progbar list` (also `progbar --list`) draws every preset at 40% using the selected colors and
icon policy. The samples extend to the last safe cell of the terminal.
Use `progbar --list --icons always` to keep the glyphs when piping the list.

Put display options before operands. Bash and Zsh complete the options, preset names
and numbers, and executable names after `--exec`. Zsh uses your existing FZF-tab settings when enabled.

| Option | Effect |
| --- | --- |
| `-s`, `--style`, `--preset` | Select by ID or name. `nerd-font` is spinner 20 and bar 1. |
| `-m`, `--message` | Set the activity label. |
| `--color`, `--icons` | Choose `auto`, `always` or `never` independently for this display. |
| `--mode`, `--progress` | Choose `auto`, `none`, `spinner`, `bar` or `both`. |
| `--quiet-child` | Allow animation on Termux when the child leaves the terminal silent and the cursor starts on a fresh line. This flag does not redirect output. |
| `--show-result`, `--no-result` | Enable or disable the runner's final success or failure message. |
| `--list`, `-h`, `--help` | List the helper's presets or show usage without starting work. |

Both runners also accept `[--] COMMAND [STYLE [MESSAGE [SHOW_RESULT]]]`.
This form evaluates **one trusted shell string** once in a child shell.
Use `--` before a string beginning with a dash. Set `SHOW_RESULT` to `1` to
request a result message. Use `--exec` for filenames, user input and other
literal arguments. Arguments after `--exec` belong to the command.

The bar helpers use [`cli.progress_bar`](configuration.md#progress-appearance)
unless you select a style. Spinner styles 0–20 keep their original numbers.
Style 19 uses Braille to keep the hourglass animation within one cell.
Style 21 (`ellipsis`) cycles through `.`, `..` and `...` using ASCII periods.
It reserves three columns so the count and message stay aligned.
Style 22 (`counting-rods`) cycles through `𝍠 𝍡 𝍢 𝍣 𝍤`, reserving two cells per frame.
`cli.spinner` selects the animation for shared Dots commands. In automatic
mode the bar helpers show a bar and the spinner helpers follow the configured
progress mode. A disabled mode suppresses the display. `DOTS_PROGRESS` and
an explicit mode can override the configured mode.

Live animation starts on stderr after 500 ms when both streams are terminals
and `TERM` supports cursor movement. Termux leaves the terminal to the child
unless you pass `--quiet-child`. In tmux, eligible animations use a temporary
floating pane when supported. Other desktop terminals use the bottom meter.
The cursor remains visible. Completion or interruption clears the live rows
and restores the caller's signal traps. Runners reap the command and renderer
they started. Detached descendants remain the command's responsibility.
Invalid arguments return 2, interruption returns 130 and termination returns 143.
