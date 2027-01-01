"""Constants for Sidebar Manager."""

from typing import Final

DOMAIN: Final = "sidebar_manager"
VERSION: Final = "0.2.1"

PANEL_URL_PATH: Final = "sidebar-manager"
PANEL_COMPONENT: Final = "sidebar-manager-panel"
PANEL_TITLE: Final = "Sidebar Manager"
PANEL_ICON: Final = "mdi:menu-open"

STATIC_URL: Final = "/sidebar_manager_static"
# The menu dashboard, loaded on every page
MENU_URL: Final = f"{STATIC_URL}/sidebar-manager-menu.js?v={VERSION}"

STORAGE_KEY: Final = DOMAIN
STORAGE_VERSION: Final = 3

# Keys of the frontend user data written by the native sidebar editor
USER_DATA_SIDEBAR: Final = "sidebar"
USER_DATA_CORE: Final = "core"

# Sidebar items the native editor can't reorder or hide
FIXED_PANELS: Final = frozenset({"profile", "config", "notfound"})

NEW_ITEMS_ENABLE: Final = "enable"
NEW_ITEMS_DISABLE: Final = "disable"

# Home Assistant's default dashboard when none is set
FALLBACK_PANEL: Final = "home"
