# Proposal

## Why

Saving a profile sends the editor's full member list, which can be stale, so Save silently undoes assignments made after the draft was opened ([issue #1](https://github.com/guidobonuzzi/ha-sidebar-manager/issues/1)). Reproduced in the dev environment: a Users tab assignment is removed, and an unassignment or move is reverted. The same happens with changes made from another browser tab or by another admin.

## What Changes

- `sidebar_manager/profile/save` gains optional `add_users` and `remove_users`, which change membership relative to what is stored.
- `user_ids` keeps its current meaning for other API clients. A request that mixes it with the new fields is rejected.
- The panel sends only the membership changes made in the editor instead of the full list.
- A change made in the Users tab also updates the checkboxes of a draft with unsaved changes.

Out of scope: live refresh of the panel when another session changes data, and conflict handling for other profile fields (still last save wins).

## Capabilities

### New Capabilities
- `profile-assignments`: how saving a profile changes which users are assigned to it, without overwriting changes made elsewhere.

### Modified Capabilities

None. There are no existing specs.

## Impact

- `custom_components/sidebar_manager/websocket.py`, `manager.py`: new optional fields (not breaking).
- `custom_components/sidebar_manager/frontend/sidebar-manager-panel.js`: draft tracking and save message.
- `tests/test_init.py`, `README.md`.
- Versioning, the changelog and the release are handled manually, outside this change.
