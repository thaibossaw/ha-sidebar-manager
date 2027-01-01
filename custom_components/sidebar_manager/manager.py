"""Sidebar profiles, written to the native per-user sidebar settings."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
import logging
from typing import Any
import uuid

from homeassistant.auth import EVENT_USER_ADDED, EVENT_USER_REMOVED
from homeassistant.auth.models import User
from homeassistant.components.frontend import DATA_PANELS, storage as frontend_storage
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.const import EVENT_PANELS_UPDATED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import (
    FALLBACK_PANEL,
    FIXED_PANELS,
    NEW_ITEMS_DISABLE,
    NEW_ITEMS_ENABLE,
    PANEL_URL_PATH,
    STORAGE_KEY,
    STORAGE_VERSION,
    USER_DATA_CORE,
    USER_DATA_SIDEBAR,
)
from .panels import PanelFilter

_LOGGER = logging.getLogger(__name__)


# Users can store any JSON in their frontend settings, so check what is read.
def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def _default_panel(data: dict[str, Any]) -> str | None:
    value = _mapping(data.get(USER_DATA_CORE)).get("default_panel")
    return value if isinstance(value, str) else None


class ProfileError(Exception):
    """A profile operation was rejected."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class SidebarStore(Store[dict[str, Any]]):
    """Integration store, with migration from earlier versions."""

    async def _async_migrate_func(
        self, old_major_version: int, old_minor_version: int, old_data: dict[str, Any]
    ) -> dict[str, Any]:
        if old_major_version == 1:
            old_data = await self._async_migrate_v1(old_data)
        elif old_major_version != 2:
            raise NotImplementedError
        # v2 profiles hid items. Locked users couldn't show them again, so
        # those become disabled; unlocked users keep them hidden themselves.
        for profile in (old_data.get("profiles") or {}).values():
            hidden = list(profile.pop("hidden_panels", []))
            order = profile["panel_order"]
            # Every listed panel must stay known, so it doesn't count as new
            profile["panel_order"] = order + [p for p in hidden if p not in order]
            profile["disabled_panels"] = hidden if profile["lock"] else []
            profile["new_items"] = (
                NEW_ITEMS_DISABLE
                if profile.get("new_items") == "hide"
                else NEW_ITEMS_ENABLE
            )
        return old_data

    async def _async_migrate_v1(self, old_data: dict[str, Any]) -> dict[str, Any]:
        """Turn the 0.1.0 per-user layouts into v2 profiles."""
        # v1: {"locked": {user_id: {"sidebar": {...}, "default_panel": ...}}}
        # Every locked user becomes a locked profile named after them.
        profiles: dict[str, dict[str, Any]] = {}
        assignments: dict[str, str] = {}
        for user_id, config in (old_data.get("locked") or {}).items():
            user = await self.hass.auth.async_get_user(user_id)
            if user is None or user.system_generated:
                continue
            sidebar = config.get("sidebar") or {}
            profile_id = uuid.uuid4().hex
            profiles[profile_id] = {
                "name": user.name or user_id,
                "panel_order": list(sidebar.get("panelOrder") or []),
                "hidden_panels": list(sidebar.get("hiddenPanels") or []),
                "default_panel": config.get("default_panel"),
                "lock": True,
                "new_items": "show",
                "is_default": False,
            }
            assignments[user_id] = profile_id
        return {"profiles": profiles, "assignments": assignments}


class SidebarManager:
    """Manage sidebar profiles and apply them to Home Assistant users.

    Each user gets their assigned profile, or the default profile if they
    have none. A profile decides two things:

    - which panels are available, by filtering the user's panel list;
    - the item order and default dashboard, by writing the same per-user
      frontend storage the native sidebar editor uses. Users of locked
      profiles get these re-applied whenever they change them.

    Which items are hidden is always left to the user, and so is the default
    dashboard if the profile sets none.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store = SidebarStore(hass, STORAGE_VERSION, STORAGE_KEY)
        self.profiles: dict[str, dict[str, Any]] = {}
        # user_id -> profile_id
        self.assignments: dict[str, str] = {}
        self.panel_filter = PanelFilter(hass, self._disabled_panels)
        self._system_store: Any = None
        self._watchers: dict[str, Callable[[], None]] = {}
        self._user_locks: dict[str, asyncio.Lock] = {}
        self._op_lock = asyncio.Lock()
        self._listeners: list[Callable[[], None]] = []

    # ---- lifecycle ---------------------------------------------------------

    async def async_load(self) -> None:
        """Load profiles, re-apply them to every user and start listening."""
        data = await self._store.async_load() or {}
        self.profiles = data.get("profiles", {})
        self.assignments = data.get("assignments", {})

        users = await self._async_users()
        valid = {user.id for user in users}
        stale = [
            user_id
            for user_id, profile_id in self.assignments.items()
            if user_id not in valid or profile_id not in self.profiles
        ]
        for user_id in stale:
            self.assignments.pop(user_id)
        if stale:
            await self._async_save()

        # Not available before Home Assistant had a system default dashboard
        if system_store := getattr(frontend_storage, "async_system_store", None):
            self._system_store = await system_store(self.hass)

        bus = self.hass.bus
        self._listeners = [
            bus.async_listen(EVENT_USER_ADDED, self._handle_user_added),
            bus.async_listen(EVENT_USER_REMOVED, self._handle_user_removed),
        ]
        self.panel_filter.async_install()

        async with self._op_lock:
            for user in users:
                if (profile := self._effective_profile(user.id)) is None:
                    continue
                await self._async_for_user(
                    user.id,
                    self._async_write(user.id, profile)
                    if profile["lock"]
                    else self._async_check_default(user.id, profile),
                )
            await self._async_sync_watchers(users)
        self._async_refresh_panels()

    @callback
    def async_unload(self) -> None:
        """Stop listening to events and user stores."""
        for unsub in self._listeners:
            unsub()
        self._listeners.clear()
        for unsub in self._watchers.values():
            unsub()
        self._watchers.clear()
        self.panel_filter.async_uninstall()
        self._async_refresh_panels()

    async def _async_save(self) -> None:
        await self._store.async_save(
            {"profiles": self.profiles, "assignments": self.assignments}
        )

    # ---- queries -----------------------------------------------------------

    @property
    def default_profile_id(self) -> str | None:
        """Return the id of the default profile, if any."""
        return next(
            (pid for pid, profile in self.profiles.items() if profile["is_default"]),
            None,
        )

    def _effective_profile_id(self, user_id: str) -> str | None:
        if (profile_id := self.assignments.get(user_id)) in self.profiles:
            return profile_id
        return self.default_profile_id

    def _effective_profile(self, user_id: str) -> dict[str, Any] | None:
        if (profile_id := self._effective_profile_id(user_id)) is None:
            return None
        return self.profiles[profile_id]

    async def _async_users(self) -> list[User]:
        return [
            user
            for user in await self.hass.auth.async_get_users()
            if not user.system_generated
        ]

    async def async_get_state(self) -> dict[str, Any]:
        """Return profiles, assignments and each user's effective profile."""
        users = []
        for user in await self._async_users():
            assigned = self.assignments.get(user.id)
            effective = self._effective_profile_id(user.id)
            if assigned is not None:
                source = "assigned"
            elif effective is not None:
                source = "default"
            else:
                source = "none"
            users.append(
                {
                    "id": user.id,
                    "name": user.name,
                    "is_admin": user.is_admin,
                    "is_active": user.is_active,
                    "profile_id": assigned,
                    "effective_profile_id": effective,
                    "source": source,
                }
            )
        return {
            "profiles": {pid: dict(p) for pid, p in self.profiles.items()},
            "assignments": dict(self.assignments),
            "default_profile_id": self.default_profile_id,
            "users": users,
        }

    # ---- changes -----------------------------------------------------------

    async def async_save_profile(
        self,
        profile_id: str | None,
        profile: dict[str, Any],
        user_ids: list[str] | None = None,
        add_users: list[str] | None = None,
        remove_users: list[str] | None = None,
    ) -> str:
        """Create or update a profile and apply it to its users.

        With user_ids, those users are assigned to the profile (moving them
        from any other profile) and its other users are unassigned.

        add_users and remove_users change the current members instead: added
        users are assigned to the profile, and removed users are unassigned
        only if they are still in it.
        """
        is_new = profile_id is None
        if profile_id is None:
            profile_id = uuid.uuid4().hex

        def mutate() -> None:
            if not is_new:
                self._require_profile(profile_id)
            if profile["is_default"]:
                for other in self.profiles.values():
                    other["is_default"] = False
            self.profiles[profile_id] = profile
            if user_ids is not None:
                for user_id, assigned in list(self.assignments.items()):
                    if assigned == profile_id and user_id not in user_ids:
                        del self.assignments[user_id]
                for user_id in user_ids:
                    self.assignments[user_id] = profile_id
            for user_id in remove_users or []:
                if self.assignments.get(user_id) == profile_id:
                    del self.assignments[user_id]
            for user_id in add_users or []:
                self.assignments[user_id] = profile_id

        await self._async_change(mutate, changed_profile=profile_id)
        return profile_id

    async def async_delete_profile(self, profile_id: str) -> None:
        """Delete a profile; its users fall back to the default profile."""

        def mutate() -> None:
            if self._require_profile(profile_id)["is_default"]:
                raise ProfileError(
                    "profile_is_default",
                    "The default profile can't be deleted: unset it as default first",
                )
            del self.profiles[profile_id]
            for user_id, assigned in list(self.assignments.items()):
                if assigned == profile_id:
                    del self.assignments[user_id]

        await self._async_change(mutate)

    async def async_assign(self, user_id: str, profile_id: str | None) -> None:
        """Assign a user to a profile, or remove their assignment."""

        def mutate() -> None:
            if profile_id is not None:
                self._require_profile(profile_id)
            if profile_id is None:
                self.assignments.pop(user_id, None)
            else:
                self.assignments[user_id] = profile_id

        await self._async_change(mutate, force_user=user_id)

    def _require_profile(self, profile_id: str) -> dict[str, Any]:
        """Return a profile, or reject the change if it doesn't exist."""
        if (profile := self.profiles.get(profile_id)) is None:
            raise ProfileError("profile_not_found", f"Unknown profile {profile_id}")
        return profile

    async def _async_change(
        self,
        mutate: Callable[[], None],
        changed_profile: str | None = None,
        force_user: str | None = None,
    ) -> None:
        """Apply a change and update every user whose layout it affects.

        mutate runs under the lock, so it must make its checks itself, and
        raise before changing anything.

        A user whose effective profile changed, or whose profile was edited,
        gets the new layout. A user left without a profile gets Home
        Assistant's default sidebar back.
        """
        async with self._op_lock:
            users = await self._async_users()
            before = {user.id: self._effective_profile_id(user.id) for user in users}
            # Saving a profile replaces it, so note its default dashboard first
            defaults = {
                user.id: profile.get("default_panel")
                for user in users
                if (profile := self._effective_profile(user.id)) is not None
            }
            mutate()
            await self._async_save()
            for user in users:
                old = before[user.id]
                new = self._effective_profile_id(user.id)
                if new is not None:
                    if new != old or new == changed_profile or user.id == force_user:
                        await self._async_for_user(
                            user.id,
                            self._async_write(
                                user.id, self.profiles[new], defaults.get(user.id)
                            ),
                        )
                elif old is not None or user.id == force_user:
                    await self._async_for_user(
                        user.id, self._async_reset(user.id, defaults.get(user.id))
                    )
            await self._async_sync_watchers(users)
        self._async_refresh_panels()

    # ---- panel availability ------------------------------------------------

    @callback
    def _async_refresh_panels(self) -> None:
        """Make open sessions fetch their panel list again."""
        self.hass.bus.async_fire(EVENT_PANELS_UPDATED)

    def _essential_panels(
        self, profile: dict[str, Any], lovelace_configured: bool
    ) -> set[str]:
        """Return the panels a profile can never disable."""
        default = profile.get("default_panel")
        if not default and self._system_store is not None:
            default = _default_panel(self._system_store.data)
        # Same fallback as the frontend's getDefaultPanelUrlPath
        if not default or (default == "lovelace" and not lovelace_configured):
            default = FALLBACK_PANEL
        return {default, PANEL_URL_PATH, *FIXED_PANELS}

    def _is_disabled(self, profile: dict[str, Any], url_path: str) -> bool:
        """Return whether a profile disables a sidebar panel."""
        if url_path in profile["disabled_panels"]:
            return True
        return (
            profile["new_items"] == NEW_ITEMS_DISABLE
            and url_path not in profile["panel_order"]
        )

    def _disabled_panels(self, user_id: str, panels: dict[str, Any]) -> set[str]:
        """Return the panels to leave out of a user's panel list."""
        if (profile := self._effective_profile(user_id)) is None:
            return set()
        lovelace = panels.get("lovelace") or {}
        essential = self._essential_panels(profile, bool(lovelace.get("config")))
        return {
            url_path
            for url_path, panel in panels.items()
            # Pages that never appear in the sidebar are left alone
            if panel.get("title")
            and panel.get("show_in_sidebar", True)
            and url_path not in essential
            and self._is_disabled(profile, url_path)
        }

    # ---- user store --------------------------------------------------------

    async def _async_for_user(
        self, user_id: str, update: Coroutine[Any, Any, None]
    ) -> None:
        """Run a user's update, so that a failure doesn't stop the others."""
        try:
            await update
        except Exception:
            _LOGGER.exception("Could not update the sidebar of user %s", user_id)

    def _user_lock(self, user_id: str) -> asyncio.Lock:
        return self._user_locks.setdefault(user_id, asyncio.Lock())

    def _order(self, profile: dict[str, Any], user_order: list[str]) -> list[str]:
        """Return a profile's item order, merged with a user's current one."""
        panels = self.hass.data.get(DATA_PANELS, {})
        known = set(profile["panel_order"]) | set(profile["disabled_panels"])
        order = [
            url_path
            for url_path in profile["panel_order"]
            # Listing a hidden-by-default panel would show it
            if url_path in user_order
            or getattr(panels.get(url_path), "sidebar_default_visible", True)
        ]
        return order + [p for p in user_order if p not in known]

    async def _async_write(
        self,
        user_id: str,
        profile: dict[str, Any],
        previous_default: str | None = None,
    ) -> None:
        """Write a profile's order and default dashboard to a user store.

        previous_default is the dashboard set by the profile the user had
        before this change, if any.
        """
        async with self._user_lock(user_id):
            store = await async_user_store(self.hass, user_id)
            current = store.data.get(USER_DATA_SIDEBAR)
            sidebar = _mapping(current)
            order = self._order(profile, _strings(sidebar.get("panelOrder")))
            if current is None or sidebar.get("panelOrder") != order:
                await store.async_set_item(
                    USER_DATA_SIDEBAR,
                    {
                        "panelOrder": order,
                        "hiddenPanels": _strings(sidebar.get("hiddenPanels")),
                    },
                )
            if default_panel := profile.get("default_panel"):
                await self._async_set_default(store, default_panel)
                return
            # The user chooses, but doesn't keep one that a profile chose
            await self._async_clear_default(store, previous_default)
            await self._async_replace_disabled_default(store, profile)

    async def _async_check_default(
        self, user_id: str, profile: dict[str, Any]
    ) -> None:
        """Replace a user's default dashboard if the profile disables it."""
        async with self._user_lock(user_id):
            store = await async_user_store(self.hass, user_id)
            await self._async_replace_disabled_default(store, profile)

    async def _async_replace_disabled_default(
        self, store: Any, profile: dict[str, Any]
    ) -> None:
        default = _default_panel(store.data)
        if not default:
            return
        panels = self.hass.data.get(DATA_PANELS, {})
        # Pages that never appear in the sidebar are never disabled
        if (panel := panels.get(default)) is not None:
            info = panel.to_response()
            if not info.get("title") or not info.get("show_in_sidebar", True):
                return
        lovelace = getattr(panels.get("lovelace"), "config", None)
        if default not in self._essential_panels(
            profile, bool(lovelace)
        ) and self._is_disabled(profile, default):
            await self._async_set_default(store, profile.get("default_panel"))

    async def _async_clear_default(self, store: Any, default_panel: str | None) -> None:
        """Clear a user's default dashboard if it is the given one."""
        if default_panel and _default_panel(store.data) == default_panel:
            await self._async_set_default(store, None)

    async def _async_set_default(self, store: Any, default_panel: str | None) -> None:
        """Set or clear the default dashboard in a user store."""
        core = dict(_mapping(store.data.get(USER_DATA_CORE)))
        if core.get("default_panel") == default_panel:
            return
        if default_panel:
            core["default_panel"] = default_panel
        else:
            core.pop("default_panel", None)
        await store.async_set_item(USER_DATA_CORE, core)

    async def _async_reset(self, user_id: str, previous_default: str | None) -> None:
        """Restore the default order, keeping hidden items.

        The default dashboard is cleared only if the lost profile chose it.
        """
        async with self._user_lock(user_id):
            store = await async_user_store(self.hass, user_id)
            if (current := store.data.get(USER_DATA_SIDEBAR)) is not None:
                hidden = _strings(_mapping(current).get("hiddenPanels"))
                sidebar = (
                    {"panelOrder": [], "hiddenPanels": hidden} if hidden else None
                )
                if sidebar != current:
                    await store.async_set_item(USER_DATA_SIDEBAR, sidebar)
            await self._async_clear_default(store, previous_default)

    # ---- lock enforcement --------------------------------------------------

    async def _async_sync_watchers(self, users: list[User]) -> None:
        """Watch the store of every user whose effective profile is locked."""
        wanted = {
            user.id
            for user in users
            if (profile := self._effective_profile(user.id)) is not None
            and profile["lock"]
        }
        for user_id in set(self._watchers) - wanted:
            self._unwatch(user_id)
        for user_id in wanted - set(self._watchers):
            await self._async_for_user(user_id, self._async_watch(user_id))

    async def _async_watch(self, user_id: str) -> None:
        store = await async_user_store(self.hass, user_id)

        @callback
        def _changed() -> None:
            self.hass.async_create_task(self._async_enforce(user_id))

        self._watchers[user_id] = store.async_subscribe(None, _changed)

    def _unwatch(self, user_id: str) -> None:
        if (unsub := self._watchers.pop(user_id, None)) is not None:
            unsub()

    async def _async_enforce(self, user_id: str) -> None:
        profile = self._effective_profile(user_id)
        if profile is not None and profile["lock"]:
            await self._async_write(user_id, profile)

    # ---- events ------------------------------------------------------------

    @callback
    def _handle_user_added(self, event: Event) -> None:
        self.hass.async_create_task(self._async_user_added(event.data["user_id"]))

    async def _async_user_added(self, user_id: str) -> None:
        user = await self.hass.auth.async_get_user(user_id)
        if user is None or user.system_generated:
            return
        async with self._op_lock:
            if (profile := self._effective_profile(user_id)) is not None:
                await self._async_for_user(
                    user_id, self._async_write(user_id, profile)
                )
                if profile["lock"] and user_id not in self._watchers:
                    await self._async_for_user(user_id, self._async_watch(user_id))

    @callback
    def _handle_user_removed(self, event: Event) -> None:
        self.hass.async_create_task(self._async_user_removed(event.data["user_id"]))

    async def _async_user_removed(self, user_id: str) -> None:
        async with self._op_lock:
            self._unwatch(user_id)
            self._user_locks.pop(user_id, None)
            if self.assignments.pop(user_id, None) is not None:
                await self._async_save()
