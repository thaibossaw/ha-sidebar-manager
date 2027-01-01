"""Tests for Sidebar Manager."""
import asyncio
from typing import Any
from unittest.mock import patch

from homeassistant.components import frontend
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.const import EVENT_PANELS_UPDATED
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry, MockUser, async_capture_events

from custom_components.sidebar_manager.const import (
    DOMAIN,
    MENU_URL,
    PANEL_URL_PATH,
    STORAGE_KEY,
)
from custom_components.sidebar_manager.manager import ProfileError

ORDER = ["map", "lovelace", "energy"]
DISABLED = ["energy"]
# A user with no sidebar settings yet, once a profile is applied
LAYOUT = {"panelOrder": ORDER, "hiddenPanels": []}


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _ws(client, type_: str, **fields: Any) -> dict:
    await client.send_json_auto_id({"type": f"{DOMAIN}/{type_}", **fields})
    return await client.receive_json()


async def _save(client, **fields: Any) -> str:
    fields.setdefault("name", "Family")
    fields.setdefault("panel_order", ORDER)
    fields.setdefault("disabled_panels", DISABLED)
    res = await _ws(client, "profile/save", **fields)
    assert res["success"], res
    return res["result"]["profile_id"]


def _sidebar(*order: str) -> dict:
    """A user's settings with an order and nothing hidden.

    Panels a profile doesn't list stay at the end of the user's order.
    """
    return {"panelOrder": list(order), "hiddenPanels": []}


async def _assign(client, user_id: str, profile_id: str | None) -> None:
    res = await _ws(client, "assign", user_id=user_id, profile_id=profile_id)
    assert res["success"], res


async def _state(client) -> dict:
    res = await _ws(client, "profiles")
    assert res["success"], res
    return res["result"]


def _user_state(state: dict, user_id: str) -> dict:
    return next(u for u in state["users"] if u["id"] == user_id)


async def test_config_flow(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "http", {})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert PANEL_URL_PATH in hass.data[DATA_PANELS]
    assert hass.data[DATA_PANELS][PANEL_URL_PATH].require_admin


async def test_menu_script_loaded_with_integration(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    urls = hass.data[frontend.DATA_EXTRA_MODULE_URL]
    assert MENU_URL in urls.urls

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert MENU_URL not in urls.urls

    assert await hass.config_entries.async_setup(entry.entry_id)
    assert MENU_URL in urls.urls


async def test_profile_crud(hass: HomeAssistant, hass_ws_client) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)

    pid = await _save(client, name=" Family ", default_panel="map", lock=True, new_items="disable")
    state = await _state(client)
    assert state["profiles"] == {
        pid: {
            "name": "Family",
            "panel_order": LAYOUT["panelOrder"],
            "disabled_panels": DISABLED,
            "default_panel": "map",
            "lock": True,
            "new_items": "disable",
            "is_default": False,
        }
    }
    assert state["default_profile_id"] is None

    assert await _save(client, profile_id=pid, name="Guests", panel_order=["map"], disabled_panels=[]) == pid
    profile = (await _state(client))["profiles"][pid]
    assert profile["name"] == "Guests"
    assert profile["panel_order"] == ["map"]
    assert profile["lock"] is False

    res = await _ws(client, "profile/save", profile_id="nope", name="X", panel_order=[], disabled_panels=[])
    assert res["error"]["code"] == "profile_not_found"
    res = await _ws(client, "profile/save", name="  ", panel_order=[], disabled_panels=[])
    assert res["error"]["code"] == "invalid_name"
    res = await _ws(client, "profile/save", name="X", panel_order=[], disabled_panels=[], new_items="maybe")
    assert not res["success"]

    assert (await _ws(client, "profile/delete", profile_id=pid))["success"]
    assert (await _state(client))["profiles"] == {}
    res = await _ws(client, "profile/delete", profile_id=pid)
    assert res["error"]["code"] == "profile_not_found"


async def test_assign_writes_user_store(hass: HomeAssistant, hass_ws_client, hass_read_only_user) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)
    uid = hass_read_only_user.id
    pid = await _save(client, default_panel="map")

    await _assign(client, uid, pid)
    store = await async_user_store(hass, uid)
    assert store.data["sidebar"] == LAYOUT
    assert store.data["core"]["default_panel"] == "map"

    state = await _state(client)
    assert state["assignments"] == {uid: pid}
    assert _user_state(state, uid) | {"name": None} == {
        "id": uid, "name": None, "is_admin": False, "is_active": True,
        "profile_id": pid, "effective_profile_id": pid, "source": "assigned",
    }

    res = await _ws(client, "assign", user_id=uid, profile_id="nope")
    assert res["error"]["code"] == "profile_not_found"
    res = await _ws(client, "assign", user_id="nope", profile_id=pid)
    assert res["error"]["code"] == "user_not_found"


async def test_save_with_user_ids_moves_users(hass: HomeAssistant, hass_ws_client, hass_admin_user, hass_read_only_user) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)
    admin, ro = hass_admin_user.id, hass_read_only_user.id
    a = await _save(client, name="A", user_ids=[admin, ro])
    b = await _save(client, name="B", panel_order=["lovelace"], disabled_panels=[], user_ids=[ro])

    assert (await _state(client))["assignments"] == {admin: a, ro: b}
    assert (await async_user_store(hass, ro)).data["sidebar"] == _sidebar("lovelace", "map", "energy")

    # unticking a user in the profile editor unassigns them
    await _save(client, profile_id=a, name="A", user_ids=[])
    assert (await _state(client))["assignments"] == {ro: b}
    assert (await async_user_store(hass, admin)).data["sidebar"] is None

    res = await _ws(client, "profile/save", name="C", panel_order=[], disabled_panels=[], user_ids=["nope"])
    assert res["error"]["code"] == "user_not_found"


async def test_save_with_add_and_remove_users(hass: HomeAssistant, hass_ws_client, hass_admin_user, hass_read_only_user) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)
    admin, ro = hass_admin_user.id, hass_read_only_user.id
    a = await _save(client, name="A", add_users=[admin])

    # a member assigned elsewhere since the profile was read is kept
    await _assign(client, ro, a)
    await _save(client, profile_id=a, name="A", add_users=[], remove_users=[])
    assert (await _state(client))["assignments"] == {admin: a, ro: a}

    # adding moves a user from another profile
    b = await _save(client, name="B", panel_order=["lovelace"], disabled_panels=[], add_users=[ro])
    assert (await _state(client))["assignments"] == {admin: a, ro: b}

    # removing a user who has moved away leaves them where they are
    await _save(client, profile_id=a, name="A", remove_users=[ro])
    assert (await _state(client))["assignments"] == {admin: a, ro: b}

    # removing a current member resets their sidebar when there's no default
    await _save(client, profile_id=b, name="B", remove_users=[ro, "deleted-user"])
    assert (await _state(client))["assignments"] == {admin: a}
    assert (await async_user_store(hass, ro)).data["sidebar"] is None

    # ... and gives them the default profile when there is one
    default = await _save(client, name="Default", panel_order=["energy"], disabled_panels=[], is_default=True)
    await _save(client, profile_id=a, name="A", remove_users=[admin])
    assert _user_state(await _state(client), admin)["effective_profile_id"] == default
    assert (await async_user_store(hass, admin)).data["sidebar"] == _sidebar("energy", "map", "lovelace")


async def test_save_rejects_invalid_user_changes(hass: HomeAssistant, hass_ws_client, hass_admin_user, hass_read_only_user) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)
    admin, ro = hass_admin_user.id, hass_read_only_user.id
    a = await _save(client, name="A", user_ids=[admin])
    before = await _state(client)

    for fields, code in (
        ({"user_ids": [ro], "add_users": []}, "invalid_users"),
        ({"user_ids": [], "remove_users": [admin]}, "invalid_users"),
        ({"add_users": [ro], "remove_users": [ro]}, "invalid_users"),
        ({"add_users": [ro, "nope"], "remove_users": [admin]}, "user_not_found"),
    ):
        res = await _ws(client, "profile/save", profile_id=a, name="Changed", panel_order=[], disabled_panels=[], **fields)
        assert res["error"]["code"] == code, fields
        assert await _state(client) == before, fields


async def test_profile_update_applies_to_all_users(hass: HomeAssistant, hass_ws_client, hass_admin_user, hass_read_only_user) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)
    users = [hass_admin_user.id, hass_read_only_user.id]
    pid = await _save(client, user_ids=users)

    new = _sidebar("history", "map", "lovelace", "energy")
    await _save(client, profile_id=pid, panel_order=["history", "map"], disabled_panels=[], default_panel="history", user_ids=users)
    for uid in users:
        store = await async_user_store(hass, uid)
        assert store.data["sidebar"] == new
        assert store.data["core"]["default_panel"] == "history"


async def test_unassign_applies_default_or_reset(hass: HomeAssistant, hass_ws_client, hass_admin_user, hass_read_only_user) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)
    uid = hass_read_only_user.id
    store = await async_user_store(hass, uid)
    pid = await _save(client, default_panel="map")

    # no default profile: Home Assistant's default sidebar
    await _assign(client, uid, pid)
    await _assign(client, uid, None)
    assert store.data["sidebar"] is None
    assert "default_panel" not in store.data["core"]
    assert _user_state(await _state(client), uid)["source"] == "none"

    # with a default profile: the default profile
    default = _sidebar("lovelace")
    did = await _save(client, name="Default", panel_order=["lovelace"], disabled_panels=[], is_default=True)
    assert store.data["sidebar"] == default  # unassigned users get it right away
    assert (await async_user_store(hass, hass_admin_user.id)).data["sidebar"] == default
    await _assign(client, uid, pid)
    assert store.data["sidebar"] == _sidebar(*ORDER)
    await _assign(client, uid, None)
    default = _sidebar("lovelace", "map", "energy")
    assert store.data["sidebar"] == default
    assert "default_panel" not in store.data["core"]
    user = _user_state(await _state(client), uid)
    assert (user["profile_id"], user["effective_profile_id"], user["source"]) == (None, did, "default")

    # unsetting the default flag leaves its users without a profile
    await _save(client, profile_id=did, name="Default", panel_order=["lovelace"], disabled_panels=[], is_default=False)
    assert store.data["sidebar"] is None


async def test_single_default_profile(hass: HomeAssistant, hass_ws_client) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)
    a = await _save(client, name="A", is_default=True)
    b = await _save(client, name="B", is_default=True)
    state = await _state(client)
    assert state["default_profile_id"] == b
    assert state["profiles"][a]["is_default"] is False


async def test_delete_profile(hass: HomeAssistant, hass_ws_client, hass_read_only_user) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)
    uid = hass_read_only_user.id
    store = await async_user_store(hass, uid)
    pid = await _save(client, user_ids=[uid])
    assert store.data["sidebar"] == LAYOUT

    assert (await _ws(client, "profile/delete", profile_id=pid))["success"]
    assert store.data["sidebar"] is None
    assert (await _state(client))["assignments"] == {}

    # users of a deleted profile get the default one
    did = await _save(client, name="Default", panel_order=["map"], disabled_panels=[], is_default=True)
    pid = await _save(client, user_ids=[uid])
    assert (await _ws(client, "profile/delete", profile_id=pid))["success"]
    assert store.data["sidebar"] == _sidebar("map", "lovelace", "energy")

    # the default profile can't be deleted
    res = await _ws(client, "profile/delete", profile_id=did)
    assert res["error"]["code"] == "profile_is_default"


async def test_default_profile_new_and_removed_users(hass: HomeAssistant, hass_ws_client) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)
    await _save(client, is_default=True, lock=True)

    user = await hass.auth.async_create_user("Newcomer")
    await hass.async_block_till_done()
    store = await async_user_store(hass, user.id)
    assert store.data["sidebar"] == LAYOUT
    # the default profile's lock applies to them too
    await store.async_set_item("sidebar", {"panelOrder": [], "hiddenPanels": []})
    await hass.async_block_till_done()
    assert store.data["sidebar"] == LAYOUT

    system = await hass.auth.async_create_system_user("Robot")
    await hass.async_block_till_done()
    assert "sidebar" not in (await async_user_store(hass, system.id)).data
    assert system.id not in {u["id"] for u in (await _state(client))["users"]}

    pid = await _save(client, name="Other", user_ids=[user.id])
    assert (await _state(client))["assignments"] == {user.id: pid}
    await hass.auth.async_remove_user(user)
    await hass.async_block_till_done()
    assert (await _state(client))["assignments"] == {}


async def test_lock_enforced_after_reload(hass: HomeAssistant, hass_ws_client, hass_read_only_user) -> None:
    entry = await _setup(hass)
    client = await hass_ws_client(hass)
    uid = hass_read_only_user.id
    pid = await _save(client, lock=True, user_ids=[uid])

    store = await async_user_store(hass, uid)
    # the user edits their own sidebar from the profile page
    await store.async_set_item("sidebar", {"panelOrder": [], "hiddenPanels": ["map"]})
    await hass.async_block_till_done()
    assert store.data["sidebar"] == {"panelOrder": ORDER, "hiddenPanels": ["map"]}

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await store.async_set_item("sidebar", {"panelOrder": [], "hiddenPanels": []})
    await hass.async_block_till_done()
    assert store.data["sidebar"] == LAYOUT

    # unlocking stops enforcement
    await _save(client, profile_id=pid, lock=False, user_ids=[uid])
    await store.async_set_item("sidebar", {"panelOrder": [], "hiddenPanels": ["map"]})
    await hass.async_block_till_done()
    assert store.data["sidebar"] == {"panelOrder": [], "hiddenPanels": ["map"]}


async def test_startup_reapplies_profiles(hass: HomeAssistant, hass_storage, hass_read_only_user) -> None:
    uid = hass_read_only_user.id
    hass_storage[STORAGE_KEY] = {
        "version": 2, "minor_version": 1, "key": STORAGE_KEY,
        "data": {
            "profiles": {"p1": {
                "name": "Family", "panel_order": ORDER, "hidden_panels": ["energy"],
                "default_panel": None, "lock": True, "new_items": "show", "is_default": False,
            }},
            "assignments": {uid: "p1", "ghost": "p1"},
        },
    }
    store = await async_user_store(hass, uid)
    await store.async_set_item("sidebar", {"panelOrder": [], "hiddenPanels": []})

    await _setup(hass)
    assert store.data["sidebar"] == LAYOUT
    assert hass.data[DOMAIN].assignments == {uid: "p1"}


async def test_migration_from_v1(hass: HomeAssistant, hass_ws_client, hass_storage, hass_read_only_user) -> None:
    uid = hass_read_only_user.id
    old = {"panelOrder": ["map", "lovelace"], "hiddenPanels": ["history"]}
    hass_storage[STORAGE_KEY] = {
        "version": 1, "minor_version": 1, "key": STORAGE_KEY,
        "data": {"locked": {
            uid: {"sidebar": old, "default_panel": "map"},
            "deleted-user": {"sidebar": old, "default_panel": None},
        }},
    }
    await _setup(hass)
    client = await hass_ws_client(hass)

    state = await _state(client)
    (pid, profile), = state["profiles"].items()
    assert profile == {
        "name": hass_read_only_user.name, "panel_order": ["map", "lovelace", "history"],
        "disabled_panels": ["history"], "default_panel": "map", "lock": True,
        "new_items": "enable", "is_default": False,
    }
    assert state["assignments"] == {uid: pid}
    assert hass_storage[STORAGE_KEY]["version"] == 3

    store = await async_user_store(hass, uid)
    new = {"panelOrder": ["map", "lovelace", "history"], "hiddenPanels": []}
    assert store.data["sidebar"] == new
    await store.async_set_item("sidebar", {"panelOrder": [], "hiddenPanels": []})
    await hass.async_block_till_done()
    assert store.data["sidebar"] == new


async def test_non_admin_rejected(hass: HomeAssistant, hass_ws_client, hass_admin_user, hass_read_only_access_token) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    for type_, fields in [
        ("profiles", {}),
        ("profile/save", {"name": "X", "panel_order": [], "disabled_panels": []}),
        ("profile/delete", {"profile_id": "x"}),
        ("assign", {"user_id": hass_admin_user.id, "profile_id": None}),
    ]:
        res = await _ws(client, type_, **fields)
        assert not res["success"]
        assert res["error"]["code"] == "unauthorized"


async def test_live_update_subscription(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user) -> None:
    """A user's open session receives the new sidebar immediately."""
    await _setup(hass)
    user_ws = await hass_ws_client(hass, hass_read_only_access_token)
    await user_ws.send_json_auto_id({"type": "frontend/subscribe_user_data", "key": "sidebar"})
    await user_ws.receive_json()  # initial event
    await user_ws.receive_json()  # result

    admin = await hass_ws_client(hass)
    pid = await _save(admin)
    await _assign(admin, hass_read_only_user.id, pid)
    event = await user_ws.receive_json()
    assert event["event"]["value"] == LAYOUT


async def test_unload(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert PANEL_URL_PATH not in hass.data[DATA_PANELS]
    assert DOMAIN not in hass.data


PANELS = ("a", "b", "c")


def _panel(hass: HomeAssistant, path: str, **kwargs: Any) -> None:
    kwargs.setdefault("sidebar_title", path)
    frontend.async_register_built_in_panel(hass, "iframe", frontend_url_path=path, **kwargs)


async def _get_panels(client) -> dict:
    await client.send_json_auto_id({"type": "get_panels"})
    return (await client.receive_json())["result"]


async def _restricted(hass, hass_ws_client, token):
    """Set up with panels a, b and c, and return admin and user clients."""
    entry = await _setup(hass)
    for path in PANELS:
        _panel(hass, path)
    return entry, await hass_ws_client(hass), await hass_ws_client(hass, token)


async def test_disabled_panels_filtered(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user) -> None:
    entry, admin, user = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    _panel(hass, "untitled", sidebar_title=None)
    uid = hass_read_only_user.id
    before = set(await _get_panels(user))

    pid = await _save(admin, panel_order=list(PANELS), disabled_panels=["a", "untitled"], user_ids=[uid])
    assert set(await _get_panels(user)) == before - {"a"}
    assert set(await _get_panels(admin)) >= set(PANELS)

    await _save(admin, profile_id=pid, panel_order=list(PANELS), disabled_panels=[], user_ids=[uid])
    assert set(await _get_panels(user)) == before

    await _save(admin, profile_id=pid, panel_order=list(PANELS), disabled_panels=["a"], user_ids=[uid])
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert set(await _get_panels(user)) >= set(PANELS)


async def test_essential_panels_kept(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_admin_user) -> None:
    _, admin, _ = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    everything = list(hass.data[DATA_PANELS])
    await _save(admin, panel_order=everything, disabled_panels=everything, default_panel="b", user_ids=[hass_admin_user.id])
    panels = await _get_panels(admin)
    assert {"b", PANEL_URL_PATH} <= set(panels)
    assert not {"a", "c"} & set(panels)


async def test_new_items(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user) -> None:
    _, admin, user = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    uid = hass_read_only_user.id
    pid = await _save(admin, panel_order=list(PANELS), disabled_panels=[], new_items="disable", user_ids=[uid])
    _panel(hass, "new")
    assert "new" not in await _get_panels(user)
    assert "a" in await _get_panels(user)
    await _save(admin, profile_id=pid, panel_order=list(PANELS), disabled_panels=[], new_items="enable", user_ids=[uid])
    assert "new" in await _get_panels(user)


async def test_panels_updated_on_changes(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token) -> None:
    entry = await _setup(hass)
    admin = await hass_ws_client(hass)
    events = async_capture_events(hass, EVENT_PANELS_UPDATED)
    pid = await _save(admin)
    assert len(events) == 1
    await _ws(admin, "profile/delete", profile_id=pid)
    assert len(events) == 2
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(events) > 3  # unload and load each refresh too


async def test_all_panels_for_admin(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_admin_user) -> None:
    _, admin, user = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    await _save(admin, panel_order=list(PANELS), disabled_panels=["a"], user_ids=[hass_admin_user.id])
    assert "a" not in await _get_panels(admin)
    res = await _ws(admin, "panels")
    assert set(PANELS) <= set(res["result"])
    assert (await _ws(user, "panels"))["error"]["code"] == "unauthorized"


async def test_hidden_items_are_the_users(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user) -> None:
    _, admin, _ = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    _panel(hass, "quiet", sidebar_default_visible=False)
    _panel(hass, "shown", sidebar_default_visible=False)
    uid = hass_read_only_user.id
    store = await async_user_store(hass, uid)
    await store.async_set_item("sidebar", {"panelOrder": ["shown"], "hiddenPanels": ["b"]})
    order = ["a", "quiet", "shown", "b", "c"]

    pid = await _save(admin, panel_order=order, disabled_panels=[], user_ids=[uid])
    assert store.data["sidebar"] == {"panelOrder": ["a", "shown", "b", "c"], "hiddenPanels": ["b"]}
    await _save(admin, profile_id=pid, panel_order=order, disabled_panels=["b"], user_ids=[uid])
    assert store.data["sidebar"]["hiddenPanels"] == ["b"]

    await _assign(admin, uid, None)
    assert store.data["sidebar"] == {"panelOrder": [], "hiddenPanels": ["b"]}
    await _assign(admin, uid, pid)
    assert store.data["sidebar"]["hiddenPanels"] == ["b"]


async def test_lock_covers_order_and_default(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user) -> None:
    _, admin, _ = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    uid = hass_read_only_user.id
    await _save(admin, panel_order=list(PANELS), disabled_panels=[], default_panel="a", lock=True, user_ids=[uid])
    store = await async_user_store(hass, uid)

    # the native editor drops hidden items from the order
    await store.async_set_item("sidebar", {"panelOrder": ["c", "a"], "hiddenPanels": ["b"]})
    await hass.async_block_till_done()
    assert store.data["sidebar"] == {"panelOrder": list(PANELS), "hiddenPanels": ["b"]}

    await store.async_set_item("core", {"default_panel": "c"})
    await hass.async_block_till_done()
    assert store.data["core"]["default_panel"] == "a"

    # a panel newer than the profile keeps its place at the end
    _panel(hass, "new", sidebar_default_visible=False)
    await store.async_set_item("sidebar", {"panelOrder": ["new", "a", "b", "c"], "hiddenPanels": []})
    await hass.async_block_till_done()
    assert store.data["sidebar"]["panelOrder"] == ["a", "b", "c", "new"]


async def test_unlocked_user_survives_reload(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user) -> None:
    entry, admin, _ = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    uid = hass_read_only_user.id
    await _save(admin, panel_order=list(PANELS), disabled_panels=["a"], user_ids=[uid])
    store = await async_user_store(hass, uid)
    mine = {"panelOrder": ["c", "b"], "hiddenPanels": []}
    await store.async_set_item("sidebar", mine)
    await store.async_set_item("core", {"default_panel": "c"})

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert store.data["sidebar"] == mine
    assert store.data["core"]["default_panel"] == "c"

    # ... but a default that the profile disables is cleared
    await store.async_set_item("core", {"default_panel": "a"})
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert "default_panel" not in store.data["core"]


async def test_panel_changes_write_nothing(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user) -> None:
    """Issue #2."""
    _, admin, _ = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    uid = hass_read_only_user.id
    await _save(admin, panel_order=list(PANELS), disabled_panels=[], default_panel="a", new_items="disable", user_ids=[uid])
    store = await async_user_store(hass, uid)
    mine = {"panelOrder": ["c", "b", "a"], "hiddenPanels": ["b"]}
    await store.async_set_item("sidebar", mine)
    await store.async_set_item("core", {"default_panel": "c"})

    _panel(hass, "new")
    frontend.async_remove_panel(hass, "a")
    await hass.async_block_till_done()
    assert store.data["sidebar"] == mine
    assert store.data["core"]["default_panel"] == "c"


async def test_migration_from_v2_unlocked(hass: HomeAssistant, hass_ws_client, hass_storage) -> None:
    hass_storage[STORAGE_KEY] = {
        "version": 2, "minor_version": 1, "key": STORAGE_KEY,
        "data": {"profiles": {"p1": {
            "name": "Family", "panel_order": ["map"], "hidden_panels": ["energy"],
            "default_panel": None, "lock": False, "new_items": "hide", "is_default": False,
        }}, "assignments": {}},
    }
    await _setup(hass)
    profile = (await _state(await hass_ws_client(hass)))["profiles"]["p1"]
    assert profile["panel_order"] == ["map", "energy"]
    assert profile["disabled_panels"] == []
    assert profile["new_items"] == "disable"


async def test_open_session_told_to_refetch(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user) -> None:
    _, admin, user = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    await user.send_json_auto_id({"type": "subscribe_events", "event_type": EVENT_PANELS_UPDATED})
    assert (await user.receive_json())["success"]
    await _save(admin, user_ids=[hass_read_only_user.id])
    assert (await user.receive_json())["event"]["event_type"] == EVENT_PANELS_UPDATED


async def test_filter_fails_open(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user) -> None:
    _, admin, user = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    await _save(admin, panel_order=list(PANELS), disabled_panels=["a"], user_ids=[hass_read_only_user.id])
    with patch.object(hass.data[DOMAIN], "_essential_panels", side_effect=KeyError):
        assert "a" in await _get_panels(user)
    assert "a" not in await _get_panels(user)


@pytest.mark.parametrize(
    ("first", "then", "code"),
    [
        ("delete", "assign", "profile_not_found"),
        ("delete", "save", "profile_not_found"),
        ("delete", "delete", "profile_not_found"),
        ("make_default", "delete", "profile_is_default"),
    ],
)
async def test_checks_use_state_at_time_of_change(hass: HomeAssistant, hass_ws_client, hass_read_only_user, first: str, then: str, code: str) -> None:
    """A change queued behind another is checked against its result."""
    await _setup(hass)
    client = await hass_ws_client(hass)
    pid = await _save(client)
    manager = hass.data[DOMAIN]
    profile = dict(manager.profiles[pid])
    changes = {
        "delete": lambda: manager.async_delete_profile(pid),
        "assign": lambda: manager.async_assign(hass_read_only_user.id, pid),
        "save": lambda: manager.async_save_profile(pid, dict(profile)),
        "make_default": lambda: manager.async_save_profile(pid, {**profile, "is_default": True}),
    }

    async with manager._op_lock:
        tasks = [hass.async_create_task(changes[name]()) for name in (first, then)]
        await asyncio.sleep(0)
    results = await asyncio.gather(*tasks, return_exceptions=True)

    assert not isinstance(results[0], Exception), results[0]
    assert isinstance(results[1], ProfileError) and results[1].code == code, results[1]
    assert (pid in manager.profiles) == (first != "delete")
    assert manager.assignments == {}


@pytest.mark.parametrize("lock", [False, True])
async def test_own_default_is_the_users(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user, lock) -> None:
    """Issue #5: a profile without a default leaves the user's alone."""
    entry, admin, _ = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    uid = hass_read_only_user.id
    store = await async_user_store(hass, uid)
    await store.async_set_item("core", {"default_panel": "c"})
    fields = {"panel_order": list(PANELS), "disabled_panels": [], "lock": lock}

    async def _check(expected: str | None) -> None:
        await hass.async_block_till_done()
        assert store.data["core"].get("default_panel") == expected

    pid = await _save(admin, user_ids=[uid], **fields)
    await _check("c")
    await store.async_set_item("core", {"default_panel": "b"})
    await _check("b")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await _check("b")
    await _save(admin, profile_id=pid, **fields)
    await _check("b")
    await _assign(admin, uid, None)
    await _check("b")
    await _assign(admin, uid, pid)
    await _check("b")
    await _ws(admin, "profile/delete", profile_id=pid)
    await _check("b")

    # a profile's own default is applied, and goes when the profile drops it
    pid = await _save(admin, default_panel="a", user_ids=[uid], **fields)
    await _check("a")
    await _save(admin, profile_id=pid, **fields)
    await _check(None)

    # ... or when the user loses the profile
    await _save(admin, profile_id=pid, default_panel="a", **fields)
    await _assign(admin, uid, None)
    await _check(None)

    # a choice the profile disables is still cleared
    await store.async_set_item("core", {"default_panel": "c"})
    await _save(admin, profile_id=pid, user_ids=[uid], **{**fields, "disabled_panels": ["c"]})
    await _check(None)


async def test_default_outside_sidebar_kept(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user) -> None:
    """Pages the profile editor can't list don't count as new items."""
    _, admin, _ = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    frontend.async_register_built_in_panel(
        hass, "iframe", frontend_url_path="overview", sidebar_title="Overview", show_in_sidebar=False
    )
    uid = hass_read_only_user.id
    store = await async_user_store(hass, uid)
    await store.async_set_item("core", {"default_panel": "overview"})
    await _save(admin, panel_order=list(PANELS), disabled_panels=[], new_items="disable", user_ids=[uid])
    assert store.data["core"]["default_panel"] == "overview"


def _add_users(hass: HomeAssistant) -> list[str]:
    return [MockUser(name=n).add_to_hass(hass).id for n in ("u1", "u2", "u3")]


@pytest.mark.parametrize("lock", [False, True])
@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("sidebar", "junk"),
        ("sidebar", {"panelOrder": 5, "hiddenPanels": "b"}),
        ("sidebar", {"panelOrder": [{}], "hiddenPanels": [[]]}),
        ("core", "junk"),
        ("core", {"default_panel": ["a"]}),
    ],
)
async def test_malformed_user_data(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, hass_read_only_user, key, value, lock) -> None:
    """Issue #9: users can store anything in their own settings."""
    entry, admin, user = await _restricted(hass, hass_ws_client, hass_read_only_access_token)
    uids = [hass_read_only_user.id, *_add_users(hass)]

    async def _send_junk() -> None:
        await user.send_json_auto_id({"type": "frontend/set_user_data", "key": key, "value": value})
        assert (await user.receive_json())["success"]
        await hass.async_block_till_done()

    async def _check_others() -> None:
        for uid in uids[1:]:
            data = (await async_user_store(hass, uid)).data
            assert data["sidebar"]["panelOrder"] == ["a", "b", "c"]

    await _send_junk()
    pid = await _save(admin, panel_order=list(PANELS), disabled_panels=[], lock=lock, user_ids=uids)
    await _check_others()
    await _send_junk()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await _check_others()
    await _assign(admin, uids[0], None)
    await _ws(admin, "profile/delete", profile_id=pid)


async def test_failed_write_spares_others(hass: HomeAssistant, hass_ws_client, caplog) -> None:
    entry = await _setup(hass)
    admin = await hass_ws_client(hass)
    uids = _add_users(hass)
    broken = await async_user_store(hass, uids[1])
    events = async_capture_events(hass, EVENT_PANELS_UPDATED)

    with patch.object(broken, "async_set_item", side_effect=OSError("boom")):
        await _save(admin, panel_order=ORDER, disabled_panels=[], lock=True, user_ids=uids)
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    assert f"Could not update the sidebar of user {uids[1]}" in caplog.text
    assert events
    for uid in (uids[0], uids[2]):
        store = await async_user_store(hass, uid)
        assert store.data["sidebar"] == LAYOUT
        # the lock is watching
        await store.async_set_item("sidebar", _sidebar("energy", "map", "lovelace"))
        await hass.async_block_till_done()
        assert store.data["sidebar"] == LAYOUT
