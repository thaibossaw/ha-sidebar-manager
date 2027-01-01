# Spec Delta

## MODIFIED Requirements

### Requirement: Removal applies only to current members
A user in `remove_users` SHALL be unassigned only if they are assigned to the saved profile at the time of the save.

#### Scenario: Current member removed
- **WHEN** `remove_users` names a user assigned to the saved profile
- **THEN** the user becomes unassigned and gets the default profile, or, if there is none, Home Assistant's default order and default dashboard with their hidden items kept

#### Scenario: User already moved away
- **WHEN** `remove_users` names a user who is now assigned to another profile
- **THEN** the user stays assigned to that other profile
