"""DataUpdateCoordinator for the Anova Precision Oven."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import AnovaOvenApi
from .const import DOMAIN
from .models import AnovaOvenState

_LOGGER = logging.getLogger(__name__)


class AnovaOvenCoordinator(DataUpdateCoordinator[AnovaOvenState | None]):
    """Coordinator for managing Anova Precision Oven data.

    This coordinator uses a push-based pattern via WebSocket.
    The API client pushes state updates to the coordinator via callback.
    """

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        api: AnovaOvenApi,
        device_id: str,
        initial_state: AnovaOvenState | None = None,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{device_id}",
            # No update_interval - we use push-based updates from WebSocket
        )
        self.api = api
        self.device_id = device_id
        self.data = initial_state

        # Set up the callback to receive state updates from the API
        self._state_callback = self._handle_state_update
        api.add_state_callback(self._state_callback)

        # Device info for entities
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name="Anova Precision Oven",
            manufacturer="Anova",
            model="Precision Oven",
            sw_version=initial_state.firmware_version if initial_state else None,
        )

    @callback
    def _handle_state_update(self, device_id: str, state: AnovaOvenState) -> None:
        """Handle a state update from the API."""
        if device_id != self.device_id:
            return

        # Update device info if firmware version changed
        if state.firmware_version and (
            self.data is None or self.data.firmware_version != state.firmware_version
        ):
            self.device_info = DeviceInfo(
                identifiers={(DOMAIN, device_id)},
                name="Anova Precision Oven",
                manufacturer="Anova",
                model="Precision Oven",
                sw_version=state.firmware_version,
            )

        # Push the new data to all listeners
        self.async_set_updated_data(state)

    async def async_shutdown(self) -> None:
        """Clean up the coordinator."""
        self.api.remove_state_callback(self._state_callback)
        await super().async_shutdown()

    async def _async_update_data(self) -> AnovaOvenState | None:
        """Fetch data from the API.

        This method is called by the coordinator when a refresh is requested.
        Since we use push-based updates, we just return the current state.
        """
        # Return the current state from the API's device cache
        return self.api.devices.get(self.device_id)
