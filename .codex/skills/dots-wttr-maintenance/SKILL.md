---
name: dots-wttr-maintenance
description: Maintain Dots wttr weather reports, cache/provider behavior, widgets, browser and the native Windows dots location route. Android location providers and terminal notification behavior retain their own owners.
---

# Dots Weather Maintenance

Keep table and completion labels in sync through `wttr/conditions.py`. Only checkout icon comments supply descriptions. Use active values for glyphs and styles. Keep the flat redirected list and JSON stable. When changing Zsh weather completion, verify searchable condition text, literal insertion after a map and a space, cancellation and ordinary name-only searches outside weather.

Use `wttr/settings.py` for native settings routes, `wttr/config_complete.py` for weather-only candidates and the shared Config adapter for guarded TOML edits. Keep `get FIELD` and `--config PATH` compatible. Limit current and default free-text suggestions to explicit setting values. Preserve ordinary scalar units when changing the display presets. Run the [weather settings checks](../../../docs/testing.md#wttr-and-daylight-clock) in isolated homes.

Read [weather behavior](../../../docs/wttr.md) and the [weather plan](../../../plans/wttr.md). `lib/dots/wttr/commands.py` owns grammar, `core.py` owns custom JSON/provider/cache behavior, `stock.py` owns curl passthrough, and styling/browser/completion remain separate. Standalone and Dots forms share the controller; keep stock bytes, upstream JSON and scalar fields undecorated.

Preserve explicit location, configured default, and then the platform city provider on Termux or Windows; no implicit IP fallback or direct Android-provider access. Config selection remains explicit file, platform user configuration, then checkout default. Normal foreground refresh may acquire location through the helper; widget/format/daylight paths use its cached-location surface even during refresh. The explicitly enabled tmux solar worker is a scoped exception: while attached it may quietly acquire through `termux-geo --json`, retaining schedules independently of weather freshness; ordinary CLI/cache-only paths keep the preceding boundary. Keep deadlines, cooldowns, stale-data bounds and unavailable states honest; do not leak provider stderr or coordinates into diagnostics.

On native Windows, `dots location` owns the on-demand city lookup and its per-user cache. Keep discovery, shell startup and cache-only consumers provider-free. Verify dispatch through both native PowerShell engines and fixture weather requests through both wttr entry points.

Opening/filtering/previewing the browser reads caches without provider calls, locks or refresh workers. Reports and explicit Refresh use the documented refresh policy. Session location/units changes do not save configuration. Fallback to an ordinary report can refresh data and must retain that report's status. Preserve exact-client popup ownership, single report capture, cancellation and query/session state.

Follow [command maintenance](../dots-command-maintenance/SKILL.md) for config/menu review and [dots-config](../dots-config/SKILL.md) for Dots integration. Native weather options and condition artwork keep their owners; shared detail icons/styles use the established visual bindings. Use [menu authoring](../dots-menu-authoring/SKILL.md) for browser changes. Tmux widgets must escape literals and restore incoming colors/attributes.

Run `tools/test_wttr.py`, `tools/test_wttr_browser.py` and `python3 -B tools/generate_wttr_commands.py --check`; add `tools/test_tmux_widgets.py` and affected tmux/Android adapter checks for clock changes. Fixtures own roots and mock geo/HTTP/curl; do not use live weather, coordinates, permissions or the user's tmux server. Cover cache failures/recovery, provider-free previews/help, literal locations, raw/stock compatibility and narrow-terminal views. Report native Windows limits and finish through [documentation maintenance](../dots-documentation-maintenance/SKILL.md).

Configuration coverage includes foreground/background, nullable icon styles, labels/values, indentation/tab stops, spacing, alignment and native placement where useful. Follow [dots-config](../dots-config/SKILL.md) for typed controls and consumer verification; use [dots-config-audit](../dots-config-audit/SKILL.md) for requested broad discovery. Preserve native ownership and data output, and record a reason for controls deliberately left unchanged.
