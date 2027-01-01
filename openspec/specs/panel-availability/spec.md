# panel-availability Specification

## Purpose

Controls which sidebar items are available to each user, so admins can limit what users see while users still choose what to hide.

## Requirements

### Requirement: Disabled items are unavailable
A panel disabled in a user's effective profile MUST be absent from that user's sidebar and sidebar editor. Other users, and users without a profile, MUST NOT be affected. Access by URL need not be prevented.

#### Scenario: Disabled item
- **WHEN** a user's profile disables a panel
- **THEN** it appears neither in their sidebar nor in their sidebar editor, and other users still see it

#### Scenario: Enabled again
- **WHEN** the admin enables a previously disabled panel and saves
- **THEN** the user can see and hide it

### Requirement: Changes reach open sessions
A change to the items available to a user SHALL apply to their open sessions without a page reload.

#### Scenario: Profile saved
- **WHEN** an admin disables a panel while an affected user has Home Assistant open
- **THEN** the panel disappears from that session

#### Scenario: Integration unloaded
- **WHEN** the integration is unloaded
- **THEN** all panels become available again

### Requirement: Essential items cannot be disabled
The profile's default dashboard (or, if it sets none, the system default dashboard), Sidebar Manager, Settings and the user's Profile page MUST remain available regardless of what the profile stores.

#### Scenario: Default listed as disabled
- **WHEN** a profile is saved with its default dashboard in `disabled_panels`
- **THEN** the dashboard stays available to its users

#### Scenario: Admin restricts their own profile
- **WHEN** an admin's profile lists every panel as disabled
- **THEN** the admin can still open Sidebar Manager and Settings

### Requirement: A user's default dashboard stays reachable
A user MUST NOT be left with their own default dashboard set to a disabled panel.

#### Scenario: Own default becomes disabled
- **WHEN** a user's chosen default dashboard is disabled by a profile change
- **THEN** it is replaced by the profile's default dashboard, or cleared if the profile sets none

### Requirement: New items follow the profile setting
A profile SHALL have a new-items setting of `enable` or `disable`, applied to sidebar panels that were neither ordered nor disabled when the profile was last saved.

#### Scenario: Disable new items
- **WHEN** a panel is added and the profile's setting is `disable`
- **THEN** it is unavailable to the profile's users

#### Scenario: Enable new items
- **WHEN** a panel is added and the profile's setting is `enable`
- **THEN** it is available to the profile's users

#### Scenario: Non-sidebar pages
- **WHEN** the setting is `disable` and a page that never appears in the sidebar exists
- **THEN** that page remains available

### Requirement: The profile editor lists every item
An admin SHALL be able to enable or disable any non-essential sidebar panel, including panels disabled for that admin.

#### Scenario: Editing while restricted
- **WHEN** an admin whose own profile disables a panel edits any profile
- **THEN** the panel is listed and can be enabled or disabled

### Requirement: Existing profiles are migrated
Upgrading SHALL keep profiles and assignments. Hidden items of a locked profile MUST become disabled items. Items of an unlocked profile MUST all be enabled. `show` and `hide` MUST become `enable` and `disable`.

#### Scenario: Locked profile
- **WHEN** a locked profile that hides a panel is migrated
- **THEN** the panel is disabled for its users

#### Scenario: Unlocked profile
- **WHEN** an unlocked profile that hides a panel is migrated
- **THEN** the panel is enabled, and remains hidden for users who already had it hidden
