# Spec Delta

## Purpose

Lets admins add named menu dashboards that list sidebar items, either each viewer's hidden items or a hand-picked set.

## ADDED Requirements

### Requirement: Menu dashboards can be added
While the integration is loaded, Home Assistant's "Add dashboard" dialog SHALL offer a sidebar menu dashboard that works without further configuration. Each one SHALL keep its own name, icon and settings.

#### Scenario: Adding a menu
- **WHEN** an admin picks the sidebar menu under Community dashboards
- **THEN** a dashboard is created with "Include hidden items" on

#### Scenario: Several menus
- **WHEN** an admin creates two menus with different names and settings
- **THEN** each appears under its own name and shows its own entries

### Requirement: Admins configure a menu
A menu's settings SHALL offer an "Include hidden items" toggle and, when it is off, let the admin choose sidebar items and arrange them. The choices SHALL include items disabled for that admin. Fixed bottom items and pages that never appear in the sidebar MUST NOT be offered.

#### Scenario: Saving a picked menu
- **WHEN** an admin turns the toggle off, picks items, arranges them and saves
- **THEN** the menu shows those items in that order, including after a reload

#### Scenario: Toggling back and forth
- **WHEN** an admin turns the toggle on, saves, and later turns it off
- **THEN** the previously picked items are still there

### Requirement: An automatic menu shows the viewer's hidden items
With "Include hidden items" on, a menu SHALL list exactly the available items that the viewer's sidebar leaves out because they are hidden, including items hidden by default that the viewer has not shown. The default dashboard MUST NOT be listed.

#### Scenario: Hidden by the user
- **WHEN** a user has hidden an available item
- **THEN** it is listed for that user and not for users who have not hidden it

#### Scenario: Hidden by default
- **WHEN** an item is hidden by default and the user has never shown it
- **THEN** it is listed

### Requirement: An automatic menu follows sidebar order
An automatic menu SHALL order its entries as the viewer's sidebar would order those items.

#### Scenario: Partly ordered
- **WHEN** some hidden items have a place in the user's sidebar order and others do not
- **THEN** those with a place come first in that order, and the rest follow in Home Assistant's default order

### Requirement: A picked menu shows the chosen items
With "Include hidden items" off, a menu SHALL list the chosen items in the chosen order for every viewer, whether or not the viewer has hidden them.

#### Scenario: Visible item picked
- **WHEN** a picked item is also shown in the viewer's sidebar
- **THEN** it is listed in the menu too

### Requirement: Menus list only available items
A menu MUST NOT list an item that does not exist, is not available to the viewer, or is the menu being viewed. A missing chosen item SHALL stay in the menu's settings.

#### Scenario: Disabled item
- **WHEN** a viewer's profile disables a chosen or hidden item
- **THEN** it is not listed for that viewer

#### Scenario: Admin-only item
- **WHEN** a non-admin views a menu that includes an admin-only item
- **THEN** it is not listed

#### Scenario: Removed and restored
- **WHEN** a chosen item is removed and later returns
- **THEN** it reappears in the menu at its place

### Requirement: Rows match the native sidebar
Each row SHALL show the item's icon and title as the expanded native sidebar does and follow the theme's sidebar colors.

#### Scenario: Translated title
- **WHEN** the user's language is not English and a built-in item is listed
- **THEN** its row shows the same title the sidebar would

### Requirement: Selecting a row opens the item
Selecting a row SHALL open that item without a full page reload and MUST NOT change any sidebar setting.

#### Scenario: Opening a hidden item
- **WHEN** a user selects a hidden item's row
- **THEN** the item opens and remains hidden

### Requirement: An open menu stays current
An open menu SHALL reflect changes to hidden items, order, availability and default dashboard without a page reload.

#### Scenario: Item shown again
- **WHEN** the user shows an item listed in an automatic menu, in this or another session
- **THEN** it leaves the list

#### Scenario: Item disabled
- **WHEN** an admin disables a listed item while the menu is open
- **THEN** it leaves the list

### Requirement: An empty menu says so
A menu with nothing to list SHALL say why instead of appearing blank.

#### Scenario: No hidden items
- **WHEN** a user with no hidden items opens an automatic menu
- **THEN** a message says there are no hidden items

#### Scenario: Nothing picked
- **WHEN** a picked menu has no items available to the viewer
- **THEN** a message says the menu is empty
