# Proposal

## Why

Profiles currently control visibility by hiding items, which takes away the user's own choice (when locked) and requires rewriting users' sidebar settings, which overwrites unlocked users' changes (issue #2). Admins should control which items are available, and users should decide which of those to hide.

## What Changes

- **BREAKING**: A profile no longer hides items. It enables or disables them. A disabled item is absent from the user's sidebar and sidebar editor. Its URL is not protected.
- Hiding becomes entirely user-managed: saving or assigning a profile keeps what the user has hidden.
- Profiles still set item order and default dashboard. Lock enforces those two only.
- **BREAKING**: "New items: show/hide" becomes "enable/disable".
- Restarting no longer rewrites unlocked users' sidebars.
- Losing a profile resets order and default dashboard but keeps hidden items.
- Panels being added or removed no longer writes to anyone's settings, which fixes issue #2.
- **BREAKING**: WebSocket `profile/save` takes `disabled_panels` instead of `hidden_panels`, and `new_items` takes `enable`/`disable`.
- Existing profiles are migrated: locked profiles' hidden items become disabled; unlocked profiles' items are all enabled.

## Capabilities

### New Capabilities
- `panel-availability`: which sidebar items each user can see at all, including new items and migration of existing profiles.
- `sidebar-layout`: when a profile writes a user's order and default dashboard, what Lock enforces, and what stays user-managed.

### Modified Capabilities
- `profile-assignments`: a user removed from their last profile keeps their hidden items.

## Impact

- `manager.py`, `websocket.py`, `const.py`, `__init__.py`, the profile editor JavaScript, tests and README.
- Storage version 2 to 3.
- Relies on wrapping Home Assistant's `get_panels` WebSocket handler, which is not a public API.
