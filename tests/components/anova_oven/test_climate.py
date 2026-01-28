"""Test Anova Precision Oven climate entity."""

from unittest.mock import MagicMock

from homeassistant.components.anova_oven.models import CookingState
from homeassistant.components.climate import (
    ATTR_HVAC_ACTION,
    ATTR_HVAC_MODE,
    ATTR_TEMPERATURE,
    DOMAIN as CLIMATE_DOMAIN,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_TEMPERATURE,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant

from . import MOCK_DEVICE_ID
from .conftest import create_mock_oven_state

from tests.common import MockConfigEntry


async def test_climate_entity_idle(
    hass: HomeAssistant,
    mock_anova_oven_api: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test climate entity when oven is idle."""
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get("climate.anova_precision_oven")
    assert state is not None
    assert state.state == HVACMode.OFF
    assert state.attributes[ATTR_HVAC_ACTION] == HVACAction.OFF
    # Target temperature should still be available even when idle (shows slider in UI)
    assert ATTR_TEMPERATURE in state.attributes
    assert state.attributes[ATTR_TEMPERATURE] == 180.0  # Default last target temp


async def test_climate_entity_cooking(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test climate entity when oven is cooking."""
    cooking_state = create_mock_oven_state(
        cooking_state=CookingState.COOKING,
        dry_bulb_temp=175.0,
        target_temp=180.0,
    )
    cooking_state.top_element_on = True

    with MagicMock() as mock_api_class:
        from unittest.mock import AsyncMock, patch

        with patch(
            "homeassistant.components.anova_oven.AnovaOvenApi",
            autospec=True,
        ) as mock_api_class:
            mock_api = MagicMock()
            mock_api.authenticate = AsyncMock()
            mock_api.connect = AsyncMock()
            mock_api.disconnect = AsyncMock()
            mock_api.devices = {MOCK_DEVICE_ID: cooking_state}
            mock_api.add_state_callback = MagicMock()
            mock_api.remove_state_callback = MagicMock()
            mock_api_class.return_value = mock_api

            await hass.config_entries.async_setup(mock_config_entry.entry_id)
            await hass.async_block_till_done()

            state = hass.states.get("climate.anova_precision_oven")
            assert state is not None
            assert state.state == HVACMode.HEAT
            assert state.attributes[ATTR_HVAC_ACTION] == HVACAction.HEATING
            assert state.attributes[ATTR_TEMPERATURE] == 180.0


async def test_climate_set_temperature(
    hass: HomeAssistant,
    mock_anova_oven_api: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test setting temperature on climate entity."""
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_TEMPERATURE,
        {
            ATTR_ENTITY_ID: "climate.anova_precision_oven",
            ATTR_TEMPERATURE: 200.0,
        },
        blocking=True,
    )

    # Should start a cook since oven is idle
    mock_anova_oven_api.start_cook.assert_called_once()
    call_args = mock_anova_oven_api.start_cook.call_args
    assert call_args.kwargs["temperature"] == 200.0


async def test_climate_turn_off(
    hass: HomeAssistant,
    mock_anova_oven_api: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test turning off climate entity."""
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_HVAC_MODE,
        {
            ATTR_ENTITY_ID: "climate.anova_precision_oven",
            ATTR_HVAC_MODE: HVACMode.OFF,
        },
        blocking=True,
    )

    mock_anova_oven_api.stop_cook.assert_called_once()
