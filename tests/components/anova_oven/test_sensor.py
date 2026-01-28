"""Test Anova Precision Oven sensor entities."""

from unittest.mock import MagicMock

from homeassistant.core import HomeAssistant

from tests.common import MockConfigEntry


async def test_sensor_entities_created(
    hass: HomeAssistant,
    mock_anova_oven_api: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test sensor entities are created."""
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    # The sensors should be created. Entity IDs are generated based on device name + translation key
    # Check that at least one sensor entity exists for this device
    states = hass.states.async_all("sensor")
    anova_sensors = [s for s in states if "anova" in s.entity_id.lower()]

    # We expect 9 sensor entities to be created
    assert len(anova_sensors) == 9


async def test_sensor_values(
    hass: HomeAssistant,
    mock_anova_oven_api: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test sensor values are correct."""
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    # Get all sensor states
    states = hass.states.async_all("sensor")
    anova_sensors = {s.entity_id: s for s in states if "anova" in s.entity_id.lower()}

    # Find temperature sensors by checking their values
    temp_sensors = [s for s in anova_sensors.values() if s.state in ("25.0", "22.0")]
    assert len(temp_sensors) >= 2  # dry and wet bulb

    # Find the cooking state sensor (enum with value "idle")
    enum_sensors = [
        s
        for s in anova_sensors.values()
        if s.state == "idle" and s.attributes.get("device_class") == "enum"
    ]
    assert len(enum_sensors) >= 1
