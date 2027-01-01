# Design

## Context

Profiles are applied by writing each user's native `sidebar` and `core` frontend data (`manager.py`). See proposal.md for motivation.

Facts about the Home Assistant frontend that constrain the approach (read from 2026.12.4):
- The sidebar and its editor are built from the `get_panels` response. A panel missing from a user's order and hidden lists is still shown, so editing those lists cannot make an item unavailable.
- A panel with `default_visible: false` is shown if it appears in `panelOrder`.
- The editor rewrites `panelOrder` to the visible items on every change, and on hide/show keeps only hidden entries for panels it can see.
- The frontend opens the saved default dashboard even if that panel is missing.
- The profile editor reads `hass.panels`, which is the same filtered list.

## Goals / Non-Goals

**Goals:** per-user availability with live updates; hidden items stay the user's.

**Non-Goals:** access control by URL; DOM patching; remembering hide choices ourselves.

## Decisions

### Filter `get_panels` on the server
Wrap the registered handler: call the original with a connection proxy that removes disabled panels from the result. Install on config entry setup, restore on unload. Spiked on HA 2026.2.3: one user's list filtered, admin's unaffected, `panels_updated` still delivered.
- Alternative, editing user sidebar lists: does not work (see Context).
- Alternative, `frontend/update_panel`: global, not per user.
- Alternative, injected JavaScript: contradicts the no-DOM-patching promise.

Filtering applies only to sidebar panels (have a title and `show_in_sidebar`, judged from the response so admin overrides count). Reimplementing `get_panels` was rejected because the wrapper keeps HA's own admin rules.

After any profile or assignment change, after load and after unload, fire `panels_updated` so clients refetch. The integration's own `panels_updated` listener is removed.

### Data model (storage version 3)
Profile: `name, panel_order, disabled_panels, default_panel, lock, new_items (enable|disable), is_default`. `panel_order` lists every panel known at save time, so "new" means in neither list. Essential items are protected when filtering, not only in the UI, so the API cannot lock anyone out.

### Merge on write
- `hiddenPanels`: always the user's current value.
- `panelOrder`: the profile's order, leaving out `default_visible: false` panels the user does not already have in their order, followed by the user's entries the profile does not know.
- Lock compares the stored order and default with this result, so hiding alone converges without touching `hiddenPanels`.
- Reset: empty `panelOrder`, keep `hiddenPanels`; clear the value entirely if nothing is hidden.

Writing happens on save, assign, effective-profile change, new user, lock enforcement and startup (locked only). At startup, unlocked users are only checked for a default dashboard that is disabled.

### Admin panel list
Add admin-only `sidebar_manager/panels` returning the unfiltered panel responses; the profile editor uses it in place of `hass.panels`.

## Risks / Trade-offs

- [HA changes `get_panels` internals] → Fail open (return the full list) and log an error; tests exercise the real handler.
- [Another integration also wraps it] → On unload restore only if ours is still registered; otherwise ours passes through.
- [Hide choice for a disabled item is lost once the user next hides or shows something] → Accepted; storing it ourselves is not worth it.
- [Frontend features that check for a panel (links to History and similar) change when it is disabled] → Accepted as part of "disabled".
- [New users of a migrated unlocked profile no longer get the old hidden items] → Accepted; hiding is now theirs.
- [A hidden-by-default panel registered after a locked write may surface] → Rare; corrected by the next write.
- [The profile editor does not list Overview (`show_in_sidebar: false`), so a saved order puts it last] → Unchanged from earlier versions; out of scope.

## Migration Plan

Storage migrates on first load (1 → 3 and 2 → 3). Downgrading is not supported: 0.2.x cannot read version 3, so restore a backup to roll back.
