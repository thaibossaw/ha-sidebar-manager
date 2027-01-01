# Design

## Context

See proposal.md - Why. The draft in `sidebar-manager-panel.js` copies the profile's members into `draft.users` when it is built. `_assign` does not rebuild a dirty draft, and the panel reloads data only after its own actions. `SidebarManager` applies every change inside `_op_lock`.

## Goals / Non-Goals

**Goals:**
- Membership changes are resolved on the server, against current assignments.

**Non-Goals:**
- Live updates or subscriptions for the panel.
- Versioning or conflict detection for profile fields.

## Decisions

**Send changes, resolve them in the backend.** `async_save_profile` takes optional added and removed users and applies them in its existing `mutate` step, under `_op_lock`.
- Alternative: patch `draft.users` after `_assign`. Smaller, but does not cover other sessions.
- Alternative: reload and merge in the panel before saving. Leaves a gap between the reload and the save.

**Add fields instead of replacing `user_ids`.** `user_ids` is documented in the README, so other clients may use it. Mixing the two styles is rejected because the result would be ambiguous. Presence counts, even for an empty list.

**Validate only `add_users` against existing users.** Removing a user who no longer exists is harmless and should not block a save.

**The draft keeps a saved-members set.** Alongside `draft.users`, store the members as they were when the draft was built. On save, `add_users = users - saved` and `remove_users = saved - users`. New and duplicated drafts start with both sets empty.

**Users tab changes update both sets.** For the reassigned user, add to both if the target is the draft's profile, otherwise delete from both. That user then counts as unchanged in the draft, so the Users tab action wins. A clean draft is still rebuilt as today.

## Risks / Trade-offs

- [Checkboxes do not show other sessions' changes until the panel reloads] → Saving no longer undoes them. Live refresh is a separate change.
- [A browser with the old script still sends `user_ids`] → The script URL only changes with the version, which is bumped manually at release; until then, hard-reload the browser.
- [No JavaScript test setup] → Panel behavior is checked by hand in the dev environment.
