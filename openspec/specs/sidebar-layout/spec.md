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
Saving a profile, assigning a user, or a change of a user's effective profile SHALL set the user's item order from the profile, and their default dashboard if the profile sets one. If it sets none, the user's own choice MUST be kept unless the profile disables it; a default that their previous profile settings had set SHALL be cleared.

#### Scenario: Assignment
- **WHEN** a user is assigned to a profile
- **THEN** their items follow the profile's order and, if the profile sets a default dashboard, theirs is the profile's

#### Scenario: Profile without a default
- **WHEN** a user has chosen a default dashboard and a profile that sets none is saved or assigned to them
- **THEN** their default dashboard is unchanged

#### Scenario: Profile stops setting a default
- **WHEN** a profile stops setting the default dashboard a user still has from it
- **THEN** the user's default dashboard is cleared

#### Scenario: Hidden-by-default panel
- **WHEN** the profile's order includes a panel Home Assistant hides by default and the user has not shown it
- **THEN** the panel stays hidden

### Requirement: Lock enforces order and default only
For a locked profile, a user's change to item order, or to a default dashboard the profile sets, SHALL be reverted. Hiding and showing items MUST still work.

#### Scenario: Reorder while locked
- **WHEN** a locked user reorders items
- **THEN** the profile's order is restored

#### Scenario: Own default while locked
- **WHEN** the locked profile sets no default dashboard and the user chooses one
- **THEN** the user's choice is kept, including after a restart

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

### Requirement: One user cannot block the others
A failure to read or update one user's settings MUST be logged and MUST NOT stop other users' updates or the integration's startup. A stored value of an unexpected type SHALL be treated as not set.

#### Scenario: Malformed setting
- **WHEN** a user has stored a value that is not a sidebar setting and their profile is saved or Home Assistant restarts
- **THEN** the integration loads and every user gets their profile

#### Scenario: Update fails
- **WHEN** one user's settings cannot be written
- **THEN** the error is logged and the other users are updated

### Requirement: Panel changes do not write user settings
Adding, removing or updating panels MUST NOT change any user's sidebar settings.

#### Scenario: Dashboard added
- **WHEN** a dashboard is added after an unlocked user customised their sidebar
- **THEN** their order, hidden items and default dashboard are unchanged

### Requirement: Losing a profile resets order and default
A user who no longer has an effective profile SHALL get Home Assistant's default order, keeping their hidden items. Their default dashboard SHALL be cleared only if it is the one the lost profile set.

#### Scenario: Unassigned
- **WHEN** a user with hidden items is unassigned and there is no default profile
- **THEN** order is reset and the items stay hidden

#### Scenario: Own default kept
- **WHEN** a user chose a default dashboard other than their profile's and loses the profile
- **THEN** their choice is kept
