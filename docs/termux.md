# Termux sessions and Android add-ons

Use [session titles](#session-titles) to identify a terminal in the Termux drawer. Use [tmux sessions and status](tmux.md) for the workspace inside it. The [Termux profile](../profiles/termux/README.md) owns Android-specific helpers and settings. The [dots-termux skill](../.codex/skills/dots-termux/SKILL.md) guides agents through checks on this installation or another device.

## Session titles

Android supplies the [drawer number and manual name](https://github.com/termux/termux-app/blob/v0.119.0-beta.3/app/src/main/java/com/termux/app/terminal/TermuxSessionsListViewController.java#L69-L80). Long-press a row to give it a persistent name. The dynamic title appears below it. With the default activity layout, the same tab can show these titles as you work.

```text
[1] dots · codex · Ready · Audit tmux indicators and settings
[1] dots · ⠋ codex · Working · Audit tmux indicators and settings
[1] dots · codex · Ready · Audit tmux indicators and settings | nvim · basename.md
[1] dots · nvim · docs/basename.md
[1] nvim · ~/dirname/basename.md
[1] ~ · nvim
```

Preview with either entry point. The title text excludes the Android number.

```sh
dots termux title
termux-title --json
```

Use `dots termux title --text Build` to pin a temporary label or `--clear` to hide it. Use `--apply` to return to the computed title. These actions target the calling terminal. A new directory, selected pane or recognized application can replace a temporary label. If several clients are looking at the calling tmux pane, manual changes are refused. No command selects a tab by its drawer number.

### Activity and animation

Both [direct and wrapped tmux clients](tmux.md#termux-drawer) follow the selected pane in their own tab. Dots uses the nearest configured project or Git root and falls back to the folder name. The default activity view adds the foreground application and a verified agent state when available. Codex can show `Ready`, `Planning`, `Working`, `Thinking`, `Waiting`, `Approval`, `Question` or `Plan ready`. The status bar and inner pane title keep their own formatting. [Plain shell hooks](shell-init.md#termux-drawer-titles) can show programs and directories without polling for agent state.

For verified Codex panes, Dots reads the name from `thread-title` or an unambiguous `thread` in the [configured title](tmux.md#agent-rows). Missing names stay blank. The spinner precedes the application only during work or thinking. The default **adaptive** setting advances every 400 ms with one verified live tab. Multiple tabs or an uncertain count give a steady activity frame.

The Dots Neovim configuration follows the active file when you switch buffers or windows, rename a file or change directories. Paths start at the file's nearest configured project or Git root. Outside a project, home paths start with `~/` and other paths are absolute. A dashboard or unnamed buffer shows the current folder or project and `nvim`. A verified Codex Ctrl+G editor keeps the thread label and adds only the editor and basename after ` | `. In a plain shell, Codex keeps the application label and a direct Neovim launch can show its active file.

**Background tabs also show thread and file names.** Termux can [show a long toast for each background title change](https://github.com/termux/termux-app/blob/v0.119.0-beta.3/app/src/main/java/com/termux/app/terminal/TermuxTerminalSessionActivityClient.java#L125-L135) while the app is visible. The shell cannot reliably tell which drawer row Android is displaying. Turn off `termux.title.thread_title` or `termux.title.file` to hide either detail. Choose `always` only if repeated toasts are acceptable, or `static` to keep a steady frame. [Codex warning toasts](configuration.md#codex-warning-toast) are separate.

### Customize the drawer

Open `dots config browse --query termux.title` for the [title controls](configuration.md#termux-drawer-titles). Android draws the drawer with its own typeface. The optional `R` glyph can look different from the tmux badge. To preview that label or a slower spinner, run

```sh
dots config set icons.termux.title.codex 'R' --profile termux --dry-run
dots config set termux.title.spinner.interval_ms 800 --profile termux --dry-run
```

Omit `--dry-run` to save. Use `dots config unset icons.termux.title.codex --profile termux` to inherit the Codex label again. For a first deployment, the tmux server needs the updated configuration and bar worker. A wrapped attachment also needs the updated launcher. A fresh plain shell loads the new hooks. Once loaded, the worker checks settings on its ordinary poll and a plain shell updates on directory changes. Saving a preference never restarts a session.

## Choose the Android integration

| Goal | Use | Check first |
| --- | --- | --- |
| Identify a terminal or count live tabs | [Termux](#termux) | App process and terminal ownership |
| Show a toast, vibrate or request a device reading | [Termux:API](#termuxapi) | Companion app, shell client and permission for the operation |
| Build a native Android interface for a command | [Termux:GUI](#termuxgui) | Android plugin and matching language binding |
| Launch a script from the home screen | [Termux:Widget](#termuxwidget) | Script location, resolved path, access and widget refresh |
| Trigger a command from an automation | [Termux:Tasker](#termuxtasker) | Host app permission, allowed executable and execution mode |
| Use a floating terminal over another app | [Termux:Float](#termuxfloat) | Float overlay access and its own settings |

### Termux

The [Termux app](https://github.com/termux/termux-app/tree/v0.119.0-beta.3#installation) owns the terminal emulator. Keep the host and add-on APKs from a compatible signing source. Installing command packages in the shell cannot repair an Android signing mismatch. A change of APK source can require uninstallation and data recovery. Keep it separate from diagnosis.

From the Dots checkout, run `profiles/termux/bin/termux-sessions --count` for live terminals under the inherited app process. The [session reporter](../profiles/termux/README.md#termux-session-reporting) uses process ancestry and terminal ownership. An exited session retained in the drawer can make its visible numbering differ from the live list. A long-running tmux server can also have stale app context. Check from a current app shell before treating a mismatch as a missing session.

The [profile manifest](../profiles/termux/profile.json) maps `config/termux` as a directory. Inspect `dots files list --repo termux --platform termux` and the real path of `~/.termux` before changing properties. A profile source edit can affect the live directory. Keep private scripts and generated files out of tracked sources. Use [managed files](files.md) for installation and recovery.

### Termux:API

The [Android receiver](https://github.com/termux/termux-api/tree/v0.54.1#how-api-calls-are-made-through-the-termux-api-helper-binary) works with command wrappers from the separate `termux-api` package. Look up the specific command such as `termux-toast`. The internal helper may live outside `PATH`. If a wrapper exists but a request stalls, check the companion APK and the relevant Android permission. An authorized interactive check can reveal a pending system prompt.

For [Codex warning toasts](configuration.md#codex-warning-toast), distinguish message content from the [short duration flag](https://github.com/termux/termux-api/blob/v0.54.1/app/src/main/java/com/termux/api/apis/ToastAPI.java#L23-L42). Check [attention routing](themes.md#codex-attention-notifications) before testing delivery. A command returning successfully does not prove that Android displayed the alert.

[Device status](../profiles/termux/docs/termux-status.md) and [location lookup](../profiles/termux/docs/termux-geo.md) have separate permission, cache and refresh behavior. A refresh can query private data, open Android settings or contact a geocoding provider. Skip refreshes during an inventory.

### Termux:GUI

[Termux:GUI](https://github.com/termux/termux-gui/blob/0.1.6/README.md#L7-L17) supplies native Android windows and controls for command-line programs. Check the binding used by the program, such as Python `termuxgui`, Bash or C. The `termux-gui-package` collection supplies ready-made tools such as `termux-gui-dialog`. If a window works in the foreground but fails from a background job, check **Display over other apps** for Termux:GUI. Displaying a window is a separate device test.

### Termux:Widget

Use [Widget's script directories](https://github.com/termux/termux-widget/blob/v0.15.0/README.md#L48-L82) according to how the script should run.

- `~/.shortcuts/` opens a foreground terminal for interactive work.
- `~/.shortcuts/tasks/` runs in the background. Use a noninteractive command here.
- `~/.shortcuts/icons/NAME.png` supplies the icon for a script named `NAME`, including its extension.

For a missing entry, check visibility, parent directory read and traversal permissions, and the canonical script path. Widget rejects broken links and paths that resolve outside `~/.shortcuts` or `~/.termux`. A link into a Dots checkout can therefore fail. When adding a launcher, prefer a small regular wrapper inside the allowed directory that invokes one known executable by its full path. Review the wrapper and install it explicitly. Use Widget's **Refresh** action after changes. [Dynamic launcher shortcuts](https://github.com/termux/termux-widget/blob/v0.15.0/README.md#L90-L100) have their own directory and creation step.

### Termux:Tasker

[Tasker integration](https://github.com/termux/termux-tasker/blob/v0.9.0/README.md#L52-L68) needs a plugin host such as Tasker with the `com.termux.permission.RUN_COMMAND` permission. A simple script name resolves under `~/.termux/tasker/`. An absolute executable outside that directory requires `allow-external-apps=true`, which expands what authorized apps can run. Check the existing setting and host trust before considering changes.

For automation that parses output, use a background command, enable waiting for results and set a positive timeout. [Tasker variables](https://github.com/termux/termux-tasker/blob/v0.9.0/README.md#L151-L177) distinguish command exit status (`%result`) from plugin errors (`%err`, `%errmsg`). Background execution keeps `%stdout` and `%stderr` separate. A foreground terminal returns a combined transcript that can include prompts. Avoid collecting private transcripts for routine troubleshooting.

### Termux:Float

Float is a separate terminal app with package ID `com.termux.window`. If the floating terminal does not appear, check Float's [overlay permission](https://github.com/termux/termux-float/blob/v0.17.0/app/src/main/AndroidManifest.xml#L8). Check [Float's supported properties](https://github.com/termux/termux-float/blob/v0.17.0/README.md#L43-L50) in `~/.termux/termux.float.properties`, including cursor style, transcript rows, working directory and key handling. A main Termux property can have no equivalent there. Verify Float behavior in its own window.

## Read-only checks

These examples run in a Termux Bash shell. They query installed software and selected settings without invoking device APIs or showing UI. A timeout, Android visibility restriction or unavailable tool means the corresponding check is inconclusive. Keep raw package paths and unrelated application data out of reports.

```bash
printf 'Termux %s (%s)\n' "${TERMUX_VERSION:-unknown}" "${TERMUX_APP__APK_RELEASE:-unknown}"
getprop ro.build.version.release
getprop ro.build.version.sdk
if [[ ${TERMUX__USER_ID:-} =~ ^[0-9]+$ ]]; then
  timeout 5 pm list packages --user "$TERMUX__USER_ID" -e --show-versioncode com.termux |
    grep -E '^package:com\.termux(\.(api|gui|widget|tasker|window))?([[:space:]]|$)'
fi
```

`-e` limits the list to enabled packages. Remove it to check for a disabled installation. If the numeric Android user is unavailable, check **Settings → Apps** for the intended user. To check the Tasker host, query `net.dinglisch.android.taskerm` separately. For a readable APK and an installed `aapt`, the following prints the version name for one package.

```bash
if [[ ${TERMUX__USER_ID:-} =~ ^[0-9]+$ ]] && command -v aapt >/dev/null; then
  apk=$(timeout 5 pm path --user "$TERMUX__USER_ID" com.termux.api |
    sed -n 's/^package://p' | head -n 1)
  if [[ -f $apk && -r $apk ]]; then
    timeout 5 aapt dump badging "$apk" |
      sed -n "s/^package: .*versionName='\([^']*\)'.*/\1/p"
  fi
fi
```

Check the shell side independently. On an APT installation, `ii` in the package output indicates an installed package. The Python query reads distribution metadata without opening a GUI.

```bash
command -v termux-toast termux-vibrate termux-gui-dialog
timeout 5 dpkg-query -W -f='${Package} ${db:Status-Abbrev} ${Version}\n' \
  termux-tools termux-api termux-gui-bash termux-gui-c termux-gui-package termux-gui-pm
timeout 5 python3 -B -c 'import importlib.metadata as m; print(m.version("termuxgui"))'
readlink -f "$HOME/.termux"
grep -E '^[[:space:]]*allow-external-apps[[:space:]]*=' "$HOME/.termux/termux.properties"
```

Avoid bare `termux-info` in an audit. On the inspected build it attempts to copy a report to the clipboard and show a toast. If a full diagnostic is needed, use `termux-info --no-set-clipboard` and redact environment, repository and device details before sharing.

## Device snapshot

The 2026-12-23 audit observed Android 15 (SDK 35). Android reported all six packages enabled for the current user. These versions describe one installation. Recheck the device before relying on them.

| App | Android package | APK version | Version code |
| --- | --- | --- | --- |
| Termux | `com.termux` | 0.119.0-beta.3 | 1022 |
| Termux:API | `com.termux.api` | 0.54.1 | 1004 |
| Termux:GUI | `com.termux.gui` | 0.1.6 | 7 |
| Termux:Widget | `com.termux.widget` | 0.15.0 | 1001 |
| Termux:Tasker | `com.termux.tasker` | 0.9.0 | 1002 |
| Termux:Float | `com.termux.window` | 0.17.0 | 1001 |

The host reported `F_DROID`. The shell had `termux-api` 0.60.1, Python `termuxgui` 0.1.6, `termux-gui-bash` 0.1.2-1, `termux-gui-c` 0.1.3-9, `termux-gui-package` 0.1.6-4 and `termux-gui-pm` 1.0.0-4. The [profile package manifest](../profiles/termux/packages.json) lists the shell packages and binding separately from Android installation.

The live `~/.termux` linked to the profile. The Float properties file was empty. Widget's script directories held no launchers. The Tasker host was visible, `allow-external-apps` was enabled and `~/.termux/tasker` was absent. This inventory did not verify permission grants, configured automations, launcher binding, API delivery or visible UI.
