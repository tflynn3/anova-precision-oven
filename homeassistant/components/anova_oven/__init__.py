"""The Anova Precision Oven integration."""

from __future__ import annotations

import asyncio
import logging

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import aiohttp_client
import homeassistant.helpers.config_validation as cv

from .api import AnovaOvenApi, AnovaOvenAuthError, AnovaOvenConnectionError
from .const import (
    CONF_REFRESH_TOKEN,
    DEFAULT_FAN_SPEED,
    DEFAULT_STEAM_PERCENTAGE,
    DOMAIN,
    MAX_TEMP_CELSIUS,
    MIN_TEMP_CELSIUS,
    PLATFORMS,
    SERVICE_START_COOK,
    SERVICE_STOP_COOK,
)
from .coordinator import AnovaOvenCoordinator
from .models import AnovaOvenConfigEntry, AnovaOvenData

_LOGGER = logging.getLogger(__name__)

# Service schemas
SERVICE_START_COOK_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
        vol.Required("temperature"): vol.All(
            vol.Coerce(float), vol.Range(min=MIN_TEMP_CELSIUS, max=MAX_TEMP_CELSIUS)
        ),
        vol.Optional("steam_percentage", default=DEFAULT_STEAM_PERCENTAGE): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=100)
        ),
        vol.Optional("fan_speed", default=DEFAULT_FAN_SPEED): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=100)
        ),
        vol.Optional("timer_seconds", default=0): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=86400)
        ),
        vol.Optional("probe_target_temperature"): vol.All(
            vol.Coerce(float), vol.Range(min=MIN_TEMP_CELSIUS, max=MAX_TEMP_CELSIUS)
        ),
    }
)

SERVICE_STOP_COOK_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
    }
)


async def async_setup_entry(hass: HomeAssistant, entry: AnovaOvenConfigEntry) -> bool:
    """Set up Anova Precision Oven from a config entry."""
    session = aiohttp_client.async_get_clientsession(hass)
    api = AnovaOvenApi(session, entry.data[CONF_REFRESH_TOKEN])

    # Authenticate
    try:
        await api.authenticate()
    except AnovaOvenAuthError as err:
        _LOGGER.error("Authentication failed: %s", err)
        entry.async_start_reauth(hass)
        return False
    except AnovaOvenConnectionError as err:
        raise ConfigEntryNotReady(f"Failed to connect: {err}") from err

    # Connect to WebSocket
    try:
        await api.connect()
    except AnovaOvenConnectionError as err:
        raise ConfigEntryNotReady(f"Failed to connect to WebSocket: {err}") from err

    # Wait for device discovery (WebSocket should push device state shortly after connecting)
    await asyncio.sleep(3)

    if not api.devices:
        await api.disconnect()
        raise ConfigEntryNotReady("No devices found on the account")

    # Create coordinators for each device
    coordinators: list[AnovaOvenCoordinator] = []
    for device_id, initial_state in api.devices.items():
        coordinator = AnovaOvenCoordinator(
            hass, api, device_id, initial_state=initial_state
        )
        coordinators.append(coordinator)

    # Store runtime data
    entry.runtime_data = AnovaOvenData(api=api, coordinators=coordinators)

    # Set up platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register services
    await _async_setup_services(hass)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: AnovaOvenConfigEntry) -> bool:
    """Unload a config entry."""
    # Unload platforms
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        # Disconnect from WebSocket
        await entry.runtime_data.api.disconnect()

        # Clean up coordinators
        for coordinator in entry.runtime_data.coordinators:
            await coordinator.async_shutdown()

    return unload_ok


async def _async_setup_services(hass: HomeAssistant) -> None:
    """Set up services for the Anova Precision Oven integration."""

    async def handle_start_cook(call: ServiceCall) -> None:
        """Handle the start_cook service call."""
        device_id = call.data["device_id"]
        temperature = call.data["temperature"]
        steam_percentage = call.data.get("steam_percentage", DEFAULT_STEAM_PERCENTAGE)
        fan_speed = call.data.get("fan_speed", DEFAULT_FAN_SPEED)
        timer_seconds = call.data.get("timer_seconds", 0)
        probe_target = call.data.get("probe_target_temperature")

        # Find the right API instance
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            if hasattr(entry, "runtime_data") and entry.runtime_data:
                data: AnovaOvenData = entry.runtime_data
                if device_id in data.api.devices:
                    await data.api.start_cook(
                        device_id=device_id,
                        temperature=temperature,
                        steam_percentage=steam_percentage,
                        fan_speed=fan_speed,
                        timer_seconds=timer_seconds,
                        probe_target_temperature=probe_target,
                    )
                    return

        _LOGGER.error("Device %s not found", device_id)

    async def handle_stop_cook(call: ServiceCall) -> None:
        """Handle the stop_cook service call."""
        device_id = call.data["device_id"]

        # Find the right API instance
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            if hasattr(entry, "runtime_data") and entry.runtime_data:
                data: AnovaOvenData = entry.runtime_data
                if device_id in data.api.devices:
                    await data.api.stop_cook(device_id)
                    return

        _LOGGER.error("Device %s not found", device_id)

    # Only register services if not already registered
    if not hass.services.has_service(DOMAIN, SERVICE_START_COOK):
        hass.services.async_register(
            DOMAIN,
            SERVICE_START_COOK,
            handle_start_cook,
            schema=SERVICE_START_COOK_SCHEMA,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_STOP_COOK):
        hass.services.async_register(
            DOMAIN,
            SERVICE_STOP_COOK,
            handle_stop_cook,
            schema=SERVICE_STOP_COOK_SCHEMA,
        )
