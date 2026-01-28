"""Common fixtures for Anova Precision Oven tests."""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant.components.anova_oven.const import CONF_REFRESH_TOKEN, DOMAIN
from homeassistant.components.anova_oven.models import (
    AnovaOvenState,
    CookingMode,
    CookingState,
)
from homeassistant.core import HomeAssistant

from . import CONF_INPUT, MOCK_DEVICE_ID

from tests.common import MockConfigEntry


def create_mock_oven_state(
    device_id: str = MOCK_DEVICE_ID,
    dry_bulb_temp: float = 25.0,
    wet_bulb_temp: float = 22.0,
    target_temp: float = 180.0,
    cooking_state: CookingState = CookingState.IDLE,
    cooking_mode: CookingMode = CookingMode.IDLE,
) -> AnovaOvenState:
    """Create a mock oven state for testing."""
    return AnovaOvenState(
        device_id=device_id,
        firmware_version="1.0.0",
        dry_bulb_temperature=dry_bulb_temp,
        wet_bulb_temperature=wet_bulb_temp,
        probe_temperature=None,
        target_temperature=target_temp,
        probe_target_temperature=None,
        door_open=False,
        lamp_on=False,
        cooking_state=cooking_state,
        cooking_mode=cooking_mode,
        fan_speed=100,
        steam_percentage=0,
        timer_total_seconds=0,
        timer_remaining_seconds=0,
        top_element_on=False,
        bottom_element_on=False,
        rear_element_on=False,
        water_tank_empty=False,
    )


@pytest.fixture
def mock_anova_oven_api() -> Generator[MagicMock]:
    """Mock the AnovaOvenApi class."""
    with (
        patch(
            "homeassistant.components.anova_oven.AnovaOvenApi",
            autospec=True,
        ) as mock_api_class,
        patch(
            "homeassistant.components.anova_oven.config_flow.AnovaOvenApi",
            autospec=True,
        ) as mock_config_flow_api_class,
    ):
        mock_api = MagicMock()
        mock_api.authenticate = AsyncMock()
        mock_api.connect = AsyncMock()
        mock_api.disconnect = AsyncMock()
        mock_api.start_cook = AsyncMock()
        mock_api.stop_cook = AsyncMock()
        mock_api.set_temperature = AsyncMock()
        mock_api.set_lamp = AsyncMock()
        mock_api.refresh_token = CONF_INPUT[CONF_REFRESH_TOKEN]
        mock_api.is_connected = True

        # Set up devices
        mock_state = create_mock_oven_state()
        mock_api.devices = {MOCK_DEVICE_ID: mock_state}

        mock_api_class.return_value = mock_api
        mock_config_flow_api_class.return_value = mock_api

        yield mock_api


@pytest.fixture
def mock_anova_oven_api_no_devices() -> Generator[MagicMock]:
    """Mock the AnovaOvenApi class with no devices."""
    with (
        patch(
            "homeassistant.components.anova_oven.AnovaOvenApi",
            autospec=True,
        ) as mock_api_class,
        patch(
            "homeassistant.components.anova_oven.config_flow.AnovaOvenApi",
            autospec=True,
        ) as mock_config_flow_api_class,
    ):
        mock_api = MagicMock()
        mock_api.authenticate = AsyncMock()
        mock_api.connect = AsyncMock()
        mock_api.disconnect = AsyncMock()
        mock_api.refresh_token = CONF_INPUT[CONF_REFRESH_TOKEN]
        mock_api.is_connected = True
        mock_api.devices = {}

        mock_api_class.return_value = mock_api
        mock_config_flow_api_class.return_value = mock_api

        yield mock_api


@pytest.fixture
def mock_anova_oven_api_auth_error() -> Generator[MagicMock]:
    """Mock the AnovaOvenApi class with auth error."""
    with patch(
        "homeassistant.components.anova_oven.config_flow.AnovaOvenApi",
        autospec=True,
    ) as mock_api_class:
        from homeassistant.components.anova_oven.api import AnovaOvenAuthError

        mock_api = MagicMock()
        mock_api.authenticate = AsyncMock(
            side_effect=AnovaOvenAuthError("Invalid token")
        )
        mock_api.refresh_token = CONF_INPUT[CONF_REFRESH_TOKEN]

        mock_api_class.return_value = mock_api

        yield mock_api


@pytest.fixture
def mock_config_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Create a mock config entry for Anova Oven."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_REFRESH_TOKEN: CONF_INPUT[CONF_REFRESH_TOKEN]},
        unique_id=MOCK_DEVICE_ID,
    )
    entry.add_to_hass(hass)
    return entry
