"""Sensor entities for the Anova Precision Oven."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from .entity import AnovaOvenDescriptionEntity
from .models import AnovaOvenConfigEntry, AnovaOvenState, CookingMode, CookingState


@dataclass(frozen=True, kw_only=True)
class AnovaOvenSensorEntityDescription(SensorEntityDescription):
    """Describes an Anova Precision Oven sensor entity."""

    value_fn: Callable[[AnovaOvenState], StateType]
    available_fn: Callable[[AnovaOvenState], bool] = lambda _: True


SENSOR_DESCRIPTIONS: list[AnovaOvenSensorEntityDescription] = [
    AnovaOvenSensorEntityDescription(
        key="dry_bulb_temperature",
        translation_key="dry_bulb_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda state: state.dry_bulb_temperature,
    ),
    AnovaOvenSensorEntityDescription(
        key="wet_bulb_temperature",
        translation_key="wet_bulb_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda state: state.wet_bulb_temperature,
    ),
    AnovaOvenSensorEntityDescription(
        key="probe_temperature",
        translation_key="probe_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda state: state.probe_temperature,
        available_fn=lambda state: state.probe_temperature is not None,
    ),
    AnovaOvenSensorEntityDescription(
        key="target_temperature",
        translation_key="target_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda state: state.target_temperature,
        available_fn=lambda state: state.cooking_state != CookingState.IDLE,
    ),
    AnovaOvenSensorEntityDescription(
        key="cooking_state",
        translation_key="cooking_state",
        device_class=SensorDeviceClass.ENUM,
        options=[state.value for state in CookingState],
        value_fn=lambda state: state.cooking_state.value,
    ),
    AnovaOvenSensorEntityDescription(
        key="cooking_mode",
        translation_key="cooking_mode",
        device_class=SensorDeviceClass.ENUM,
        options=[mode.value for mode in CookingMode],
        value_fn=lambda state: state.cooking_mode.value,
    ),
    AnovaOvenSensorEntityDescription(
        key="fan_speed",
        translation_key="fan_speed",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda state: state.fan_speed,
    ),
    AnovaOvenSensorEntityDescription(
        key="steam_percentage",
        translation_key="steam_percentage",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda state: state.steam_percentage,
    ),
    AnovaOvenSensorEntityDescription(
        key="timer_remaining",
        translation_key="timer_remaining",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda state: state.timer_remaining_seconds,
        available_fn=lambda state: state.timer_total_seconds > 0,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnovaOvenConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Anova Precision Oven sensor entities."""
    coordinators = entry.runtime_data.coordinators

    entities = [
        AnovaOvenSensor(coordinator, description)
        for coordinator in coordinators
        for description in SENSOR_DESCRIPTIONS
    ]

    async_add_entities(entities)


class AnovaOvenSensor(AnovaOvenDescriptionEntity, SensorEntity):
    """Sensor entity for Anova Precision Oven."""

    entity_description: AnovaOvenSensorEntityDescription

    @property
    def native_value(self) -> StateType:
        """Return the sensor value."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        if not super().available:
            return False
        if self.coordinator.data is None:
            return False
        return self.entity_description.available_fn(self.coordinator.data)
