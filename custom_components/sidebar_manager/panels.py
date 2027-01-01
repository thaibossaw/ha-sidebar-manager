"""Per-user filtering of Home Assistant's panel list.

The sidebar and its editor are built from the get_panels response, and Home
Assistant has no per-user panel visibility, so its handler is wrapped. The
handler registry isn't a public API: if anything here doesn't look as
expected, the full list is returned.
"""

from __future__ import annotations

from collections.abc import Callable
import logging
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

_LOGGER = logging.getLogger(__name__)

COMMAND = "get_panels"

# Given a user id and their panel list, return the url paths to leave out
DisabledPanels = Callable[[str, dict[str, Any]], set[str]]


class _FilteredConnection:
    """A websocket connection that filters the panel list sent through it."""

    def __init__(self, connection: Any, disabled: DisabledPanels) -> None:
        self._connection = connection
        self._disabled = disabled

    def __getattr__(self, name: str) -> Any:
        return getattr(self._connection, name)

    @callback
    def send_message(self, message: Any) -> None:
        try:
            if message.get("success"):
                panels = message["result"]
                disabled = self._disabled(self._connection.user.id, panels)
                message = {
                    **message,
                    "result": {k: v for k, v in panels.items() if k not in disabled},
                }
        except Exception:
            _LOGGER.exception("Can't filter the panel list, sending all panels")
        self._connection.send_message(message)


class PanelFilter:
    """Wrap get_panels while the integration is loaded."""

    def __init__(self, hass: HomeAssistant, disabled: DisabledPanels) -> None:
        self.hass = hass
        self._disabled: DisabledPanels | None = disabled
        self._original: tuple[Any, Any] | None = None
        self._wrapper: Any = None

    @callback
    def async_install(self) -> None:
        """Replace the get_panels handler with a filtering one."""
        registered = self.hass.data.get(websocket_api.DOMAIN, {}).get(COMMAND)
        if registered is None:
            _LOGGER.error("Can't find %s: disabled panels will still show", COMMAND)
            return
        self._original = registered
        handler, schema = registered

        @callback
        def _get_panels(hass: HomeAssistant, connection: Any, msg: dict) -> None:
            if self._disabled is not None:
                connection = _FilteredConnection(connection, self._disabled)
            handler(hass, connection, msg)

        self._wrapper = _get_panels
        websocket_api.async_register_command(self.hass, COMMAND, _get_panels, schema)

    @callback
    def async_uninstall(self) -> None:
        """Restore the original handler."""
        # If something else wrapped ours since, leave it: ours passes through
        self._disabled = None
        if self._original is None:
            return
        handlers = self.hass.data[websocket_api.DOMAIN]
        if handlers[COMMAND][0] is self._wrapper:
            handlers[COMMAND] = self._original


@callback
def async_send_all_panels(
    hass: HomeAssistant, connection: Any, msg_id: int, panel_filter: PanelFilter
) -> None:
    """Answer a request with the unfiltered get_panels result."""
    if panel_filter._original is not None:
        handler = panel_filter._original[0]
    else:
        handler = hass.data[websocket_api.DOMAIN][COMMAND][0]
    handler(hass, connection, {"id": msg_id, "type": COMMAND})
