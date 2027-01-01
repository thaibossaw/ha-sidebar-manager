# Tasks

## 1. Script loading and dashboard type

- [x] 1.1 Add `frontend/sidebar-manager-menu.js` with the strategy, its `customStrategies` entry (en/it) and a placeholder card; register it with `add_extra_js_url` on setup and remove it on unload. Verify with tests in `tests/test_init.py` that the URL is present after setup and gone after unload.
- [x] 1.2 In the local Home Assistant (2026.12 or later), add two menus from "Add dashboard". Verify the type is listed under Community dashboards and both render the placeholder after a cold load and after a hard reload.

## 2. Automatic menu

- [x] 2.1 Implement hidden item selection and ordering from the sidebar's rules. Verify as a non-admin that a user-hidden and a default-hidden item are listed in the expected order, and that disabled, admin-only, default dashboard, fixed and current dashboard items are not.
- [x] 2.2 Render rows with the native list elements and sidebar styles, plus the empty message. Verify side by side with the sidebar in light and dark themes, a theme with a dark sidebar, a narrow screen and Italian, and that selecting a row navigates without reloading and leaves the item hidden.
- [x] 2.3 Subscribe to sidebar user data and re-render only on relevant changes. Verify that showing an item from a second session and disabling an item in a profile both update an open menu.

## 3. Picked menu and settings editor

- [x] 3.1 Implement the picked mode in the card, with its empty message. Verify with a hand-written strategy config that items show in the configured order, and that disabled, admin-only, missing and current dashboard entries are left out.
- [x] 3.2 Add the settings editor with the toggle and reorderable item list. Verify from a cold load that picking, reordering and saving survive a reload, that toggling keeps the picked items, that items disabled for the admin are offered, that a missing item is not dropped on save, and that the menu still works after "Take control".

## 4. Documentation and minimum version

- [x] 4.1 Set `homeassistant` to `2026.12.0` in `hacs.json` and update the README's Requirements section. Verify no other mention of 2025.6 as the minimum remains outside the changelog and archive.
- [x] 4.2 Document menus in the README: adding and configuring one, both modes, enabling menus in profiles that disable new items, and deleting them before uninstalling. Verify the steps by following them as written.

## 5. Integration check

- [x] 5.1 Run `pytest` and verify all tests pass, then unload the integration and verify the sidebar and other dashboards still work after a reload.
