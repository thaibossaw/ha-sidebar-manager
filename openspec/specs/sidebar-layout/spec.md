# sidebar-layout Specification

## Purpose

Defines when a profile changes a user's sidebar order and default dashboard, and guarantees that hiding items stays the user's own choice.

## Requirements

### Requirement: Hiding is user-managed
The system MUST NOT add to or remove from the items a user has hidden.

#### Scenario: Profile saved
- **WHEN** a user has hidden an item and their profile is saved
- **THEN** the item stays hidden

#### Scenario: Disabled item
- **WHEN** a user hid an item, it is disabled and then enabled again, and the user has not changed item visibility in between
- **THEN** the item is still hidden

### Requirement: Profile changes write order and default
Saving a profile, assigning a user, or a change of a user's effective profile SHALL set the user's item order and default dashboard from the profile.

#### Scenario: Assignment
- **WHEN** a user is assigned to a profile
- **THEN** their items follow the profile's order and their default dashboard is the profile's

#### Scenario: Hidden-by-default panel
- **WHEN** the profile's order includes a panel Home Assistant hides by default and the user has not shown it
- **THEN** the panel stays hidden

### Requirement: Lock enforces order and default only
For a locked profile, a user's change to item order or default dashboard SHALL be reverted. Hiding and showing items MUST still work.

#### Scenario: Reorder while locked
- **WHEN** a locked user reorders items
- **THEN** the profile's order is restored

#### Scenario: Hide while locked
- **WHEN** a locked user hides an item
- **THEN** the item stays hidden

### Requirement: Restart rewrites only locked users
At startup the system SHALL re-apply order and default dashboard to users of locked profiles only.

#### Scenario: Unlocked user
- **WHEN** an unlocked user has reordered items and Home Assistant restarts
- **THEN** their order and default dashboard are unchanged

#### Scenario: Locked user
- **WHEN** a locked user's order differs from the profile at startup
- **THEN** the profile's order is restored

### Requirement: Panel changes do not write user settings
Adding, removing or updating panels MUST NOT change any user's sidebar settings.

#### Scenario: Dashboard added
- **WHEN** a dashboard is added after an unlocked user customised their sidebar
- **THEN** their order, hidden items and default dashboard are unchanged

### Requirement: Losing a profile resets order and default
A user who no longer has an effective profile SHALL get Home Assistant's default order and default dashboard, keeping their hidden items.

#### Scenario: Unassigned
- **WHEN** a user with hidden items is unassigned and there is no default profile
- **THEN** order and default dashboard are reset and the items stay hidden
