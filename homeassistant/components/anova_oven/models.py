"""Dataclass models for the Anova Precision Oven integration."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry

if TYPE_CHECKING:
    from .api import AnovaOvenApi
    from .coordinator import AnovaOvenCoordinator


class CookingMode(StrEnum):
    """Cooking modes for the Anova Precision Oven."""

    IDLE = "idle"
    DRY = "dry"
    STEAM = "steam"
    SOUS_VIDE = "sous_vide"
    COMBO = "combo"


class CookingState(StrEnum):
    """Cooking states for the Anova Precision Oven."""

    IDLE = "idle"
    PREHEATING = "preheating"
    COOKING = "cooking"
    DONE = "done"
    PAUSED = "paused"


class HeatingElement(StrEnum):
    """Heating elements in the oven."""

    TOP = "top"
    BOTTOM = "bottom"
    REAR = "rear"


@dataclass
class AnovaOvenStage:
    """Represents a single cooking stage."""

    temperature: float  # Target temperature in Celsius
    steam_percentage: int  # 0-100
    fan_speed: int  # 0-100
    heating_elements: list[HeatingElement] = field(default_factory=list)
    timer_seconds: int = 0  # 0 means no timer
    probe_target_temperature: float | None = None


@dataclass
class AnovaOvenState:
    """State of an Anova Precision Oven."""

    device_id: str
    firmware_version: str = ""

    # Current temperatures
    dry_bulb_temperature: float = 0.0
    wet_bulb_temperature: float = 0.0
    probe_temperature: float | None = None

    # Target temperatures
    target_temperature: float = 0.0
    probe_target_temperature: float | None = None

    # Oven state
    door_open: bool = False
    lamp_on: bool = False
    cooking_state: CookingState = CookingState.IDLE
    cooking_mode: CookingMode = CookingMode.IDLE

    # Cooking parameters
    fan_speed: int = 0  # 0-100
    steam_percentage: int = 0  # 0-100

    # Timer
    timer_total_seconds: int = 0
    timer_remaining_seconds: int = 0

    # Heating elements
    top_element_on: bool = False
    bottom_element_on: bool = False
    rear_element_on: bool = False

    # Water tank
    water_tank_empty: bool = False

    # Raw data for debugging
    raw_data: dict | None = None

    @classmethod
    def from_websocket_event(cls, device_id: str, data: dict) -> AnovaOvenState:
        """Create state from a WebSocket EVENT_APO_STATE message."""
        state = data.get("state", {})
        nodes = state.get("nodes", {})

        # Temperature readings - APO uses "temperatureBulbs" not "temperatureProbes"
        temp_bulbs = nodes.get("temperatureBulbs", {})
        dry_bulb = temp_bulbs.get("dry", {}).get("current", {}).get("celsius", 0.0)
        wet_bulb = temp_bulbs.get("wet", {}).get("current", {}).get("celsius", 0.0)

        # Probe temperature (may not be connected)
        probe_node = nodes.get("temperatureProbe", {})
        probe_temp = None
        if probe_node.get("connected", False):
            probe_temp = probe_node.get("current", {}).get("celsius")

        # Door and lamp
        door_open = nodes.get("door", {}).get("open", False)
        lamp_on = nodes.get("lamp", {}).get("on", False)

        # Water tank
        water_tank = nodes.get("waterTank", {})
        water_tank_empty = water_tank.get("empty", False)

        # Cooking state - APO uses state.state.mode
        state_node = state.get("state", {})
        mode_str = state_node.get("mode", "idle").lower()

        # Map mode to cooking state
        if mode_str == "idle":
            cooking_state = CookingState.IDLE
        elif mode_str == "cook":
            cooking_state = CookingState.COOKING
        elif mode_str == "preheat":
            cooking_state = CookingState.PREHEATING
        elif mode_str == "done":
            cooking_state = CookingState.DONE
        elif mode_str == "paused":
            cooking_state = CookingState.PAUSED
        else:
            cooking_state = CookingState.IDLE

        # Target temp is in temperatureBulbs.dry.setpoint
        target_temp = temp_bulbs.get("dry", {}).get("setpoint", {}).get("celsius", 0.0)

        # Steam and fan from nodes
        steam_gen = nodes.get("steamGenerators", {})
        steam_mode = steam_gen.get("mode", "off")
        # Calculate steam percentage from mode
        if steam_mode == "off":
            steam_pct = 0
        elif steam_mode == "steam-generator-mode-steam-bake":
            steam_pct = 50  # Combo mode
        elif steam_mode == "steam-generator-mode-full-steam":
            steam_pct = 100
        else:
            steam_pct = 0

        fan_node = nodes.get("fan", {})
        fan_spd = fan_node.get("speed", 0)

        # Cooking mode based on temperatureBulbs mode and steam
        temp_bulbs_mode = temp_bulbs.get("mode", "dry")
        if cooking_state == CookingState.IDLE:
            cooking_mode = CookingMode.IDLE
        elif temp_bulbs_mode == "wet" or steam_pct == 100:
            cooking_mode = CookingMode.STEAM
        elif steam_pct > 0:
            cooking_mode = CookingMode.COMBO
        else:
            cooking_mode = CookingMode.DRY

        # Timer - from timer node
        timer_node = nodes.get("timer", {})
        timer_total = timer_node.get("initial", 0)
        timer_remaining = timer_node.get("current", 0)

        # Heating elements
        heater_nodes = nodes.get("heatingElements", {})
        top_on = heater_nodes.get("top", {}).get("on", False)
        bottom_on = heater_nodes.get("bottom", {}).get("on", False)
        rear_on = heater_nodes.get("rear", {}).get("on", False)

        # Probe target temperature - from temperatureProbe setpoint
        probe_target = (
            probe_node.get("setpoint", {}).get("celsius") if probe_node else None
        )

        return cls(
            device_id=device_id,
            firmware_version=state.get("firmwareVersion", ""),
            dry_bulb_temperature=dry_bulb,
            wet_bulb_temperature=wet_bulb,
            probe_temperature=probe_temp,
            target_temperature=target_temp,
            probe_target_temperature=probe_target,
            door_open=door_open,
            lamp_on=lamp_on,
            cooking_state=cooking_state,
            cooking_mode=cooking_mode,
            fan_speed=fan_spd,
            steam_percentage=steam_pct,
            timer_total_seconds=timer_total,
            timer_remaining_seconds=timer_remaining,
            top_element_on=top_on,
            bottom_element_on=bottom_on,
            rear_element_on=rear_on,
            water_tank_empty=water_tank_empty,
            raw_data=data,
        )


type AnovaOvenConfigEntry = ConfigEntry[AnovaOvenData]


@dataclass
class AnovaOvenData:
    """Runtime data for the Anova Precision Oven integration."""

    api: AnovaOvenApi
    coordinators: list[AnovaOvenCoordinator]
