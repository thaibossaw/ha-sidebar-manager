# Sidebar Manager for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![Validate](https://github.com/guidobonuzzi/ha-sidebar-manager/actions/workflows/validate.yml/badge.svg)](https://github.com/guidobonuzzi/ha-sidebar-manager/actions/workflows/validate.yml)

Manage the sidebar of **every** Home Assistant user from one admin-only panel, with no YAML involved.

Home Assistant lets each user reorder and hide their own sidebar items, but an administrator can't set them for anyone else. Sidebar Manager fills that gap.

## Features

- **Profiles** (e.g. *Family*, *Guests*, *Tablet*): set the order of the sidebar and which items are available, then assign users to the profile.
- **Default dashboard** per profile, or leave it to each user.
- **Disabled items** don't appear in the user's sidebar or in their sidebar editor. Which of the other items to hide is up to each user.
- **Lock**: if a user reorders their sidebar, or changes a default dashboard set by the profile, it's reset to their profile.
- **New items**: dashboards and panels added later can be enabled (shown at the bottom) or disabled.
- **Default profile** for every user without a profile, including users created later.
- Changes reach the user's open sessions on every device immediately.
- **Menu dashboards**: named lists of sidebar items, showing each user's hidden items or the ones you pick.
- UI in English and Italian.

## How it works

Since Home Assistant 2025.6, each user's sidebar settings are stored server-side in their profile. That's the same data the built-in *"Change the order and hide items from the sidebar"* editor writes. Sidebar Manager writes each profile's order there. To disable items, it filters the list of panels Home Assistant sends to each user. So:

- the sidebar is rendered by Home Assistant itself: no DOM patching and no CSS hacks;
- nothing breaks if you uninstall it: users keep their last order and hidden items, and every item is available again.

Filtering the panel list relies on a Home Assistant internal. If a future release changes it, all items are shown and an error is logged.

> **This is not a security feature.** Disabling an item removes it from the sidebar but is not access control. To restrict access, make dashboards *admin only* and give users non-admin accounts.

## Installation

### HACS (recommended)

1. HACS → ⋮ → *Custom repositories* → add `https://github.com/guidobonuzzi/ha-sidebar-manager` as **Integration**.
2. Install **Sidebar Manager** and restart Home Assistant.
3. *Settings → Devices & services → Add integration → Sidebar Manager*.

### Manual

Copy `custom_components/sidebar_manager` into your `config/custom_components/` folder, restart, then add the integration.

## Usage

Open **Sidebar Manager** in the sidebar (admins only).

### Profiles tab

1. Click **New** (or **Duplicate** an existing profile), give it a name and optionally pick its default dashboard.
2. Drag the items or use the arrows to reorder them. Untick an item to disable it.
3. Optionally set **Lock**, **New items** (enabled/disabled) and **Default profile**.
4. Under **Users**, tick the users who get this profile. Ticking a user who is in another profile moves them.
5. Click **Save**: it applies to all its users right away.

**Delete** asks for a second click. The default profile can't be deleted until you untick *Default profile* and save.

### Users tab

Pick a profile for each user, or *None (Home Assistant default)*. The change applies immediately, and the table shows when a user gets the default profile.

### Menu dashboards

A menu is a dashboard that lists sidebar items, with rows that look like the sidebar's. Selecting a row opens the item.

1. *Settings → Dashboards → Add dashboard*, then pick **Sidebar menu** under *Community dashboards*. If it isn't there, reload the browser page.
2. Give it a name and icon: that's its entry in the sidebar. Add as many menus as you like.
3. To configure it, open the menu and click the pencil.

- With **Include hidden items** on (the default), each viewer sees the items they have hidden, including those Home Assistant hides by default, in their sidebar order. The default dashboard isn't listed.
- With it off, you pick the **Items** and drag them into order. Everyone sees the same list, whether or not they've hidden those items.

A menu only lists what the viewer can use: items that are admin only or disabled by their profile are left out. Only admins can add or configure menus.

A menu is itself a new sidebar item, so profiles with **New items: disabled** disable it until you enable it there and save.

Delete your menu dashboards before uninstalling Sidebar Manager, or they will show an error.

### Rules

- A user has at most one profile. Users without one get the **default profile**, if there is one.
- When a user loses their profile (unassigned, or their profile is deleted), they get the default profile. If there's none, every item is available again and Home Assistant's default order is restored, and the default dashboard too if the profile had set it.
- Unticking *Default profile* has the same effect on the users who were getting it as their default.
- **Hiding is the user's choice.** Profiles never hide or unhide anything. One limit: if a user hides an item, it's then disabled, and they hide or show something else, Home Assistant forgets the first choice.
- Saving a profile or assigning a user sets their order and default dashboard.
- With the default dashboard left to the **user's choice**, profiles don't change what the user picked, unless the profile disables it. A dashboard that a profile had set is cleared when the profile stops setting it.
- **Lock** is applied after the fact: a change to the order, or to a default dashboard set by the profile, is reverted as soon as it's saved. It also applies after a restart; users of unlocked profiles keep their own order.
- **New items: disabled** treats every panel that wasn't listed when the profile was saved as new, and disables it for that profile's users.
- The default dashboard and **Sidebar Manager** can't be disabled. With *User's choice*, the protected dashboard is the system default one (or *Home*). To disable a dashboard, pick another default for the profile.
- System users (e.g. Supervisor, add-ons) are always ignored.

The fixed bottom items (Settings, Notifications, Profile) can't be changed, same as with the built-in editor. Items marked *admin only* are never shown to non-admin users, whatever you choose.

## Requirements

Home Assistant **2026.12** or newer.

## Upgrading from 0.2.x

Profiles now disable items instead of hiding them, and are migrated automatically:

- **Locked** profiles: hidden items become disabled.
- **Unlocked** profiles: every item is enabled. Users keep what they had hidden, and can now show it. Users added to the profile later don't get those items hidden.

The stored data can't be read by 0.2.x again, so restore a backup if you need to go back.

## Upgrading from 0.1.0

0.1.0 stored a layout per user and kept only the *locked* ones. On first start, 0.2.0 and later migrate its data automatically: every user who had a locked layout gets a locked profile named after them, with the same layout and default dashboard, and is assigned to it. Users who had an unlocked layout keep it in their own settings and get no profile.

The `sidebar_manager/get`, `save` and `reset` WebSocket commands were removed: see below.

The integration uses Home Assistant's internal frontend user-data storage (`frontend.storage`). If a future Home Assistant release changes it, please open an issue.

## WebSocket API

Every command requires an admin user.

| Command | Fields | Result |
|---|---|---|
| `sidebar_manager/profiles` | | `profiles`, `assignments`, `default_profile_id`, `users` (with `profile_id`, `effective_profile_id` and `source`: `assigned` / `default` / `none`) |
| `sidebar_manager/panels` | | Every panel, including ones disabled for you |
| `sidebar_manager/profile/save` | `profile_id?`, `name`, `panel_order`, `disabled_panels?`, `default_panel?`, `lock?`, `new_items?` (`enable`/`disable`), `is_default?`, `user_ids?`, `add_users?`, `remove_users?` | `{"profile_id": ...}` |
| `sidebar_manager/profile/delete` | `profile_id` | |
| `sidebar_manager/assign` | `user_id`, `profile_id` (`null` to remove) | |

`profile/save` creates a profile when `profile_id` is missing, otherwise it replaces it (omitted optional fields take their defaults). With `user_ids`, exactly those users are assigned to the profile. To change the members without overwriting assignments made since you read them, use `add_users` and `remove_users` instead: added users are assigned to the profile (moving them from any other), removed users are unassigned only if they are still in it, and everyone else stays as they are. Neither can be combined with `user_ids`, and a user can't be in both (`invalid_users`). `panel_order` should list every sidebar panel, because with `new_items: disable` any panel not in `panel_order` or `disabled_panels` is treated as new.

## Development

### Local Home Assistant

This uses the shared `ha-dev-env` Docker setup, expected in a folder next to this repository (set `HA_DEV_ENV` if it is elsewhere).

```sh
cp .env.example .env
docker compose up -d       # then open http://localhost:8124
docker compose logs -f
docker compose restart     # after changing Python
docker compose down        # add -v to also delete the database
```

On the first visit, complete onboarding, then add **Sidebar Manager** under *Settings → Devices & services*. After changing the panel's JavaScript, hard-reload the browser.

### Tests

Tests run against the latest stable Home Assistant, in Linux (or WSL or a container) with the Python version that release supports, currently 3.14. Use a virtual environment.

```bash
pip install -r requirements_test.txt
pytest
```

## License

MIT
