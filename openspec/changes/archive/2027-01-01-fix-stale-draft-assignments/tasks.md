# Tasks

## 1. Backend

- [x] 1.1 Add `add_users` and `remove_users` to `async_save_profile`, with removal limited to current members; verify with new tests in `tests/test_init.py` for kept, added, moved, removed and already-moved users
- [x] 1.2 Add both fields to `profile/save` in `websocket.py`, rejecting mixes with `user_ids`, overlaps and unknown added users; verify with tests for each rejection, checking that nothing changed, and that `pytest` passes including the existing `user_ids` tests
- [x] 1.3 Document the new fields and rules in the README's WebSocket API section; verify it matches the schema

## 2. Panel

- [x] 2.1 Track saved members in loaded, new and duplicated drafts, and send `add_users` / `remove_users` instead of `user_ids`; verify in the dev environment that ticking and unticking save correctly for existing, new and duplicated profiles
- [x] 2.2 Update both member sets in `_assign` for the reassigned user; verify that with an unsaved rename, assigning, unassigning and moving a non-admin user in the Users tab updates the checkbox and survives Save

## 3. Integration check

- [x] 3.1 With a draft open in one tab, change assignments from a second tab, then save the first; verify the second tab's changes survive
