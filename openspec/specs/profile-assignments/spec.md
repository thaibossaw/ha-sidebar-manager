# profile-assignments Specification

## Purpose

Controls how saving a sidebar profile changes which users are assigned to it, so that assignments made elsewhere are not lost.

## Requirements

### Requirement: Incremental membership changes
`sidebar_manager/profile/save` SHALL accept optional `add_users` and `remove_users` lists. It MUST assign each added user to the saved profile and leave users named in neither list as they are.

#### Scenario: Member assigned elsewhere is kept
- **WHEN** a user is assigned to a profile and that profile is then saved with `add_users` and `remove_users` that do not name the user
- **THEN** the user stays assigned to the profile

#### Scenario: Added user is moved
- **WHEN** a profile is saved with `add_users` naming a user assigned to another profile
- **THEN** the user is assigned to the saved profile

#### Scenario: Unknown added user
- **WHEN** `add_users` names a user that does not exist
- **THEN** the request fails with `user_not_found` and nothing is changed

### Requirement: Removal applies only to current members
A user in `remove_users` SHALL be unassigned only if they are assigned to the saved profile at the time of the save.

#### Scenario: Current member removed
- **WHEN** `remove_users` names a user assigned to the saved profile
- **THEN** the user becomes unassigned and gets the default profile, or, if there is none, Home Assistant's default order with their hidden items kept, and the removed profile's default dashboard is cleared

#### Scenario: User already moved away
- **WHEN** `remove_users` names a user who is now assigned to another profile
- **THEN** the user stays assigned to that other profile

### Requirement: Full member list remains supported
A save with `user_ids` SHALL make exactly those users the profile's members. A request that combines `user_ids` with `add_users` or `remove_users`, or names a user in both `add_users` and `remove_users`, MUST be rejected without changing anything.

#### Scenario: Full list
- **WHEN** a profile is saved with only `user_ids`
- **THEN** those users are assigned to it and its other members are unassigned

#### Scenario: Conflicting fields
- **WHEN** a request combines `user_ids` with `add_users` or `remove_users`, or names the same user in `add_users` and `remove_users`
- **THEN** the request fails and no profile or assignment changes

### Requirement: Panel saves only the editor's membership changes
Saving from the profile editor SHALL change membership only for users whose checkbox the admin changed in that draft. Other users' assignments MUST be preserved, including changes made since the draft was opened.

#### Scenario: Changed in another session
- **WHEN** a draft is open, another session assigns, unassigns or moves a user whose checkbox the admin did not change, and the admin saves
- **THEN** the other session's change is preserved

#### Scenario: Ticked user moved elsewhere
- **WHEN** the admin ticks a user in a draft, another session then assigns that user to a different profile, and the admin saves
- **THEN** the user is assigned to the saved profile

### Requirement: Users tab changes update the open draft
After a successful assignment change in the Users tab, the open draft's checkbox for that user SHALL show the new assignment, replacing any unsaved tick for that user. Other unsaved edits MUST be kept.

#### Scenario: Assigned while a draft has unsaved changes
- **WHEN** profile A has an unsaved rename and the admin assigns a user to A in the Users tab
- **THEN** the user is shown ticked in the draft, and after Save the user is still assigned and the rename is saved

#### Scenario: Unassigned or moved away while a draft has unsaved changes
- **WHEN** a draft of profile A has unsaved changes and the admin unassigns a member of A, or moves them to profile B, in the Users tab
- **THEN** the user is shown unticked, and saving A does not assign them to A again
