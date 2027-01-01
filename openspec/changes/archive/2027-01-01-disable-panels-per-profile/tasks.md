# Tasks

## 1. Data model and API

- [x] 1.1 Move storage to version 3 with `disabled_panels` and `enable`/`disable`, migrating from 1 and 2; verify with migration tests for locked and unlocked profiles
- [x] 1.2 Change `profile/save` to `disabled_panels` and the new `new_items` values, and update existing tests; verify the CRUD and validation tests pass

## 2. Panel filtering

- [x] 2.1 Wrap `get_panels` to filter by effective profile, restoring on unload and failing open; verify with tests for restricted user, unaffected user, unload and non-sidebar pages
- [x] 2.2 Protect essential items and apply `new_items`; verify with tests for a disabled default, an admin who disables everything, and panels added later
- [x] 2.3 Fire `panels_updated` on profile and assignment changes and load/unload; verify a subscribed test client receives it
- [x] 2.4 Add admin-only `sidebar_manager/panels`; verify it returns disabled panels to an admin and rejects non-admins

## 3. Layout writing

- [x] 3.1 Replace full writes with the merge in design.md, including reset; verify tests that hidden items survive save, assign and unassign, and hidden-by-default panels stay hidden
- [x] 3.2 Limit Lock and startup writes to order and default, startup to locked users; verify tests for reorder, hide while locked, and unlocked user across reload
- [x] 3.3 Remove the `panels_updated` write path and clear disabled user defaults; verify a test reproducing issue #2 leaves settings unchanged

## 4. Profile editor and documentation

- [x] 4.1 Change the editor to enable/disable using `sidebar_manager/panels`, with essential items not untickable and English and Italian text; verify in the dev environment
- [x] 4.2 Update the README (features, rules, upgrading, API, and the security note); verify each statement against the specs

## 5. Integration check

- [x] 5.1 Run `pytest`, then in the dev environment as `guest` confirm disabled items are missing from sidebar and editor, changes apply live, hiding survives a save and restart, and a disabled page's URL does not break the app
