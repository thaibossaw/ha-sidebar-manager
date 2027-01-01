# Proposal

## Why

Keeping the sidebar short means hiding items, which then take a URL or the sidebar editor to reach, and Home Assistant offers no way to group items. Named menu pages give both a place, each one tap from the sidebar.

## What Changes

- A new dashboard type, "Sidebar menu", offered under Community dashboards in "Add dashboard". An admin can create several, each with its own name and icon.
- With "Include hidden items" on (the default), a menu lists the viewer's hidden items automatically.
- With it off, the menu lists the entries the admin picked, in the admin's order, for every viewer.
- The list looks like the native sidebar and updates as items are hidden, shown, enabled or disabled.
- A settings editor on the dashboard for the toggle and the entries.
- **BREAKING**: The minimum Home Assistant version rises from 2025.6 to 2026.12 for the whole integration.

Out of scope: menus that expand inside the sidebar, personal menus made by non-admins, and entries that are not sidebar items (dashboard views, settings pages, external links).

## Capabilities

### New Capabilities
- `sidebar-menu-dashboard`: the dashboard type that shows a menu of sidebar items, automatic or hand-picked.

### Modified Capabilities

None.

## Impact

- A new script in `custom_components/sidebar_manager/frontend/`, loaded on every frontend page while the integration is loaded.
- `__init__.py`, `const.py`, `hacs.json`, README and tests.
- No new WebSocket commands, integration storage or user setting writes. Menu settings live in each dashboard's own configuration.
- Relies on Home Assistant frontend internals: its list and form elements and the sidebar's visibility, ordering and title rules.
