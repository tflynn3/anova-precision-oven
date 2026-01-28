"""Climate entity for the Anova Precision Oven."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    DEFAULT_FAN_SPEED,
    DEFAULT_STEAM_PERCENTAGE,
    MAX_TEMP_CELSIUS,
    MIN_TEMP_CELSIUS,
)
from .coordinator import AnovaOvenCoordinator
from .entity import AnovaOvenEntity
from .models import AnovaOvenConfigEntry, CookingState

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnovaOvenConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Anova Precision Oven climate entities."""
    coordinators = entry.runtime_data.coordinators

    entities = [AnovaOvenClimate(coordinator) for coordinator in coordinators]
    async_add_entities(entities)


class AnovaOvenClimate(AnovaOvenEntity, ClimateEntity):
    """Climate entity for Anova Precision Oven temperature control."""

    _attr_name = None  # Use device name
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_min_temp = MIN_TEMP_CELSIUS
    _attr_max_temp = MAX_TEMP_CELSIUS
    _attr_target_temperature_step = 1.0
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, coordinator: AnovaOvenCoordinator) -> None:
        """Initialize the climate entity."""
        super().__init__(coordinator)
        # Store last temperature for when turning on
        self._last_target_temp: float = 180.0  # Default cooking temperature

    @property
    def current_temperature(self) -> float | None:
        """Return the current temperature."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.dry_bulb_temperature

    @property
    def target_temperature(self) -> float | None:
        """Return the target temperature.

        Always returns a value (never None) so the temperature slider is shown
        in the UI even when the oven is idle.
        """
        if self.coordinator.data is None:
            return self._last_target_temp
        if self.coordinator.data.cooking_state == CookingState.IDLE:
            return self._last_target_temp
        # Update last target temp when cooking
        temp = self.coordinator.data.target_temperature
        if temp is not None and temp > 0:
            self._last_target_temp = temp
        return temp

    @property
    def hvac_mode(self) -> HVACMode:
        """Return the current HVAC mode."""
        if self.coordinator.data is None:
            return HVACMode.OFF
        if self.coordinator.data.cooking_state == CookingState.IDLE:
            return HVACMode.OFF
        return HVACMode.HEAT

    @property
    def hvac_action(self) -> HVACAction | None:
        """Return the current HVAC action."""
        if self.coordinator.data is None:
            return None

        state = self.coordinator.data.cooking_state
        if state == CookingState.IDLE:
            return HVACAction.OFF
        if state == CookingState.PREHEATING:
            return HVACAction.PREHEATING
        if state in (CookingState.COOKING, CookingState.DONE):
            # Check if any heating element is on
            if (
                self.coordinator.data.top_element_on
                or self.coordinator.data.bottom_element_on
                or self.coordinator.data.rear_element_on
            ):
                return HVACAction.HEATING
            return HVACAction.IDLE
        if state == CookingState.PAUSED:
            return HVACAction.IDLE
        return HVACAction.IDLE

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set the HVAC mode."""
        _LOGGER.debug(
            "Setting HVAC mode to %s (WebSocket connected: %s)",
            hvac_mode,
            self.coordinator.api.is_connected,
        )
        try:
            if hvac_mode == HVACMode.OFF:
                await self.coordinator.api.stop_cook(self.coordinator.device_id)
            elif hvac_mode == HVACMode.HEAT:
                # Start cooking at the last known temperature
                _LOGGER.debug(
                    "Starting cook at %.1f°C for device %s",
                    self._last_target_temp,
                    self.coordinator.device_id,
                )
                await self.coordinator.api.start_cook(
                    device_id=self.coordinator.device_id,
                    temperature=self._last_target_temp,
                    steam_percentage=DEFAULT_STEAM_PERCENTAGE,
                    fan_speed=DEFAULT_FAN_SPEED,
                )
        except Exception as err:
            _LOGGER.error("Failed to set HVAC mode to %s: %s", hvac_mode, err)
            raise

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the target temperature."""
        temperature = kwargs.get("temperature")
        if temperature is None:
            return

        self._last_target_temp = temperature
        _LOGGER.debug(
            "Setting temperature to %.1f°C (WebSocket connected: %s)",
            temperature,
            self.coordinator.api.is_connected,
        )

        try:
            # If oven is currently cooking, update the temperature
            if (
                self.coordinator.data
                and self.coordinator.data.cooking_state != CookingState.IDLE
            ):
                await self.coordinator.api.set_temperature(
                    self.coordinator.device_id, temperature
                )
            else:
                # If oven is off, start cooking at this temperature
                await self.coordinator.api.start_cook(
                    device_id=self.coordinator.device_id,
                    temperature=temperature,
                    steam_percentage=DEFAULT_STEAM_PERCENTAGE,
                    fan_speed=DEFAULT_FAN_SPEED,
                )
        except Exception as err:
            _LOGGER.error("Failed to set temperature to %.1f°C: %s", temperature, err)
            raise

    async def async_turn_on(self) -> None:
        """Turn on the oven."""
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self) -> None:
        """Turn off the oven."""
        await self.async_set_hvac_mode(HVACMode.OFF)
