# Design

## Context

- `panels.py` filters `get_panels`, so `hass.panels` in the browser already lacks disabled items. Home Assistant itself leaves out admin-only items for non-admins.
- Hidden items and order are in the user's `sidebar` frontend data, readable by that user through `frontend/subscribe_user_data`.
- The admin-only `sidebar_manager/panels` command returns every panel, including ones disabled for the caller.
- The integration's only script is the admin panel, loaded when that panel is opened. There is no build step.
- Target is Home Assistant 2026.12 and later (frontend 20261125).

## Goals / Non-Goals

**Goals:**
- Work entirely in the browser, and show menus to admins and non-admins.

**Non-Goals:**
- Changing the native sidebar or its DOM.
- Unhiding items from a menu.
- Mixing hidden items and picked entries in one menu.
- Support for older Home Assistant versions.

## Decisions

**Dashboard strategy plus a card.** The script defines `ll-strategy-dashboard-sidebar-menu` (type `custom:sidebar-menu`) and registers it in `window.customStrategies`. It generates one `panel` view holding one menu card, and passes its settings into the card. Empty `registryDependencies`, because the card updates itself. Passing the settings means a menu still works after "Take control".
- Alternative, sub-menus inside the sidebar: means replacing its main list from a script. Rejected by the user in favor of this.
- Alternative, have the strategy generate built-in button or tile cards: does not look like the sidebar.

**Settings are `{include_hidden, items}`** in the strategy config. `include_hidden` defaults to true, so creation needs no dialog (`configRequired` unset). `items` is an ordered list of `url_path` and is kept while the toggle is on. Name and icon are the dashboard's own.

**Editor through `getConfigElement`.** The dashboard's edit button opens Home Assistant's strategy editor dialog, which hosts it. It uses `ha-form` with a boolean selector and a multiple, reorderable select selector, so no picker is written by hand. Options come from `sidebar_manager/panels`, filtered like the profile editor's list. A saved path with no panel stays in the options, marked missing, so that saving does not drop it.

**Load through `frontend.add_extra_js_url`.** Added in `async_setup_entry` and removed in `async_unload_entry`, with `?v=VERSION`. It goes in its own file so the admin panel script is not loaded on every page. Asking users to add a dashboard resource by hand was rejected.

**Reimplement the sidebar's rules.** `computePanels`, the sorter, the default dashboard lookup and the title rule are not exported, so the card copies them from `ha-sidebar.ts` and `data/panel.ts`. An automatic menu inverts the filter and also excludes the default dashboard. The sidebar's legacy `localStorage` fallback for unset user data is copied too. Both modes exclude `hass.panelUrl` and paths absent from `hass.panels`.

**Reuse `ha-list-nav` and `ha-list-item-button`.** The sidebar already registers them. Row styles are copied from the expanded sidebar, using its `--sidebar-*` theme variables, on a card with the sidebar background so the colors stay legible.

**Update sources.** An automatic menu subscribes to the `sidebar` user data while connected. The card re-renders when `hass.panels`, the localize function, `hass.userData` or `hass.systemData` change, and ignores other `hass` updates.

**Card and editor text** follows the panel script's en/it pattern.

## Risks / Trade-offs

- [Frontend internals change] → Keep the copied rules in one file with a note of their source, and check them when raising the target version.
- [`ha-form` or the reorderable selector is not loaded when the editor opens] → Verify on a cold load before building further on it.
- [A script loaded by URL can define elements before the frontend is ready, showing "custom element doesn't exist"] → Check a cold load and a hard reload.
- [Sessions open during install or upgrade lack the script] → A page reload fixes it.
- [Uninstalling leaves menu dashboards showing an error] → Document that they should be deleted.
- [A profile with "New items: disabled" disables a new menu] → Document it.
- [No JavaScript test setup] → Python tests cover registration; behavior is checked by hand.

## Migration Plan

No data migration. Rolling back means installing the previous version and deleting any menu dashboards.
